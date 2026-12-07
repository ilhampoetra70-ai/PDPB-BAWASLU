mod sidecar;

use serde_json::Value;
use sidecar::SidecarClient;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{mpsc, Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};
use tauri::Manager;

#[cfg(windows)]
use std::os::windows::process::CommandExt;

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x08000000;

struct SidecarState {
    client: Arc<Mutex<Option<SidecarClient>>>,
    child_pid: Arc<AtomicU32>,
}

fn force_kill_pid_tree(pid: u32) {
    if pid == 0 {
        return;
    }
    #[cfg(windows)]
    {
        let pid_str = pid.to_string();
        let _ = Command::new("taskkill")
            .args(["/F", "/T", "/PID", &pid_str])
            .creation_flags(CREATE_NO_WINDOW)
            .status();
    }
    #[cfg(not(windows))]
    {
        let _ = Command::new("kill").args(["-9", &pid.to_string()]).status();
    }
}

fn shutdown_sidecar_now(app_handle: &tauri::AppHandle) {
    if let Some(state) = app_handle.try_state::<SidecarState>() {
        if let Ok(mut guard) = state.client.try_lock() {
            if let Some(mut client) = guard.take() {
                client.shutdown();
            }
            state.child_pid.store(0, Ordering::SeqCst);
        } else {
            let pid = state.child_pid.swap(0, Ordering::SeqCst);
            force_kill_pid_tree(pid);
        }
    }
}

fn close_all_secondary_windows(app_handle: &tauri::AppHandle) {
    if let Some(win) = app_handle.get_webview_window(SIDALIH_WINDOW_LABEL) {
        let _ = win.destroy();
    }
}

#[tauri::command]
fn quit_app(app: tauri::AppHandle) {
    close_all_secondary_windows(&app);
    shutdown_sidecar_now(&app);
    app.exit(0);
}

#[tauri::command]
async fn sidecar_call(
    method: String,
    params: Option<Value>,
    state: tauri::State<'_, SidecarState>,
) -> Result<Value, String> {
    let args = params.unwrap_or_else(|| Value::Object(Default::default()));
    let lock = Arc::clone(&state.client);
    let pid_slot = Arc::clone(&state.child_pid);
    // Run blocking stdio RPC off the UI thread so WebView2 never stalls.
    tauri::async_runtime::spawn_blocking(move || {
        let mut guard = lock
            .lock()
            .map_err(|_| "Kunci sidecar terganggu".to_string())?;
        if guard.is_none() {
            let client = SidecarClient::spawn()?;
            pid_slot.store(client.pid(), Ordering::SeqCst);
            *guard = Some(client);
        }
        let client = guard.as_mut().expect("sidecar initialized");
        let res = client.call(&method, args);
        pid_slot.store(client.pid(), Ordering::SeqCst);
        res
    })
    .await
    .map_err(|e| format!("Tugas sidecar gagal dijalankan: {e}"))?
}

#[tauri::command]
fn open_external_path(path: String) -> Result<(), String> {
    let target = Path::new(&path);
    if !target.exists() {
        return Err(format!("Berkas tidak ditemukan: {path}"));
    }
    #[cfg(windows)]
    {
        Command::new("cmd")
            .args(["/C", "start", "", &path])
            .creation_flags(CREATE_NO_WINDOW)
            .spawn()
            .map_err(|e| format!("Gagal membuka berkas: {e}"))?;
        return Ok(());
    }
    #[cfg(not(windows))]
    {
        Command::new("xdg-open")
            .arg(&path)
            .spawn()
            .map_err(|e| format!("Gagal membuka berkas: {e}"))?;
        Ok(())
    }
}

const SIDALIH_WINDOW_LABEL: &str = "sidalih-browser";
const SIDALIH_BROWSER_ARGS: &str = "--disable-gpu --disable-features=msWebOOUI,msPdfOOUI";
const SIDALIH_SESSION_TTL_SECS: u64 = 24 * 60 * 60;

fn now_unix_secs() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

fn sidalih_base_dir(app: &tauri::AppHandle) -> PathBuf {
    app.path()
        .app_local_data_dir()
        .unwrap_or_else(|_| std::env::temp_dir().join("rekap-pdpb-webview"))
}

fn sidalih_session_dir(app: &tauri::AppHandle) -> PathBuf {
    sidalih_base_dir(app).join("sidalih-webview-session")
}

fn sidalih_session_meta_path(app: &tauri::AppHandle) -> PathBuf {
    sidalih_base_dir(app).join("sidalih-webview-session-meta.txt")
}

fn read_sidalih_session_created_at(app: &tauri::AppHandle) -> Option<u64> {
    let raw = std::fs::read_to_string(sidalih_session_meta_path(app)).ok()?;
    raw.trim().parse::<u64>().ok()
}

fn cleanup_expired_sidalih_session(app: &tauri::AppHandle) -> bool {
    if app.get_webview_window(SIDALIH_WINDOW_LABEL).is_some() {
        return false;
    }

    let now = now_unix_secs();
    let session_dir = sidalih_session_dir(app);
    let meta_path = sidalih_session_meta_path(app);

    if let Some(created) = read_sidalih_session_created_at(app) {
        if now.saturating_sub(created) >= SIDALIH_SESSION_TTL_SECS {
            let _ = std::fs::remove_dir_all(&session_dir);
            let _ = std::fs::remove_file(&meta_path);
            return true;
        }
        return false;
    }

    if session_dir.is_dir() {
        let modified_secs = std::fs::metadata(&session_dir)
            .and_then(|m| m.modified())
            .ok()
            .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
            .map(|d| d.as_secs())
            .unwrap_or(0);
        if modified_secs == 0 || now.saturating_sub(modified_secs) >= SIDALIH_SESSION_TTL_SECS {
            let _ = std::fs::remove_dir_all(&session_dir);
            let _ = std::fs::remove_file(&meta_path);
            return true;
        }
    }

    false
}

#[tauri::command]
async fn open_sidalih_window(
    app: tauri::AppHandle,
    url: String,
    incognito: bool,
) -> Result<(), String> {
    let trimmed = url.trim();
    if trimmed.is_empty() {
        return Err("Alamat URL portal Sidalih tidak boleh kosong.".to_string());
    }
    let parsed = tauri::Url::parse(trimmed)
        .map_err(|e| format!("Format URL tidak valid ({e}). Gunakan awalan https://"))?;
    if parsed.scheme() != "https" {
        return Err("Hanya URL https:// yang diizinkan untuk jendela Portal Sidalih.".to_string());
    }

    if let Some(win) = app.get_webview_window(SIDALIH_WINDOW_LABEL) {
        win.navigate(parsed)
            .map_err(|e| format!("Gagal mengarahkan jendela Sidalih: {e}"))?;
        let _ = win.show();
        let _ = win.set_focus();
        return Ok(());
    }

    let profile_dir = if incognito {
        sidalih_base_dir(&app).join("sidalih-webview-private")
    } else {
        cleanup_expired_sidalih_session(&app);
        let base_dir = sidalih_base_dir(&app);
        let _ = std::fs::create_dir_all(&base_dir);
        let meta_path = sidalih_session_meta_path(&app);
        if read_sidalih_session_created_at(&app).is_none() {
            let _ = std::fs::write(&meta_path, now_unix_secs().to_string());
        }
        sidalih_session_dir(&app)
    };
    let _ = std::fs::create_dir_all(&profile_dir);

    tauri::WebviewWindowBuilder::new(
        &app,
        SIDALIH_WINDOW_LABEL,
        tauri::WebviewUrl::External(parsed),
    )
    .title("Portal Sidalih KPU — Login & Buka Halaman Rekap")
    .inner_size(1200.0, 820.0)
    .center()
    .data_directory(profile_dir)
    .additional_browser_args(SIDALIH_BROWSER_ARGS)
    .incognito(incognito)
    .build()
    .map_err(|e| format!("Gagal membuka jendela Portal Sidalih: {e}"))?;

    Ok(())
}

#[tauri::command]
async fn get_sidalih_session_status(app: tauri::AppHandle) -> Result<Value, String> {
    cleanup_expired_sidalih_session(&app);
    let session_dir = sidalih_session_dir(&app);
    let now = now_unix_secs();
    if session_dir.is_dir() {
        if let Some(created) = read_sidalih_session_created_at(&app) {
            let expires_at = created.saturating_add(SIDALIH_SESSION_TTL_SECS);
            if expires_at > now {
                return Ok(serde_json::json!({
                    "active": true,
                    "remaining_secs": expires_at - now,
                    "expires_at": expires_at,
                }));
            }
        }
    }
    Ok(serde_json::json!({
        "active": false,
        "remaining_secs": 0,
        "expires_at": Value::Null,
    }))
}

#[tauri::command]
async fn clear_sidalih_session(app: tauri::AppHandle) -> Result<(), String> {
    if let Some(win) = app.get_webview_window(SIDALIH_WINDOW_LABEL) {
        let _ = win.clear_all_browsing_data();
        let _ = win.close();
    }
    let _ = std::fs::remove_file(sidalih_session_meta_path(&app));
    let session_dir = sidalih_session_dir(&app);
    tauri::async_runtime::spawn_blocking(move || {
        for _ in 0..10 {
            if !session_dir.exists() {
                break;
            }
            if std::fs::remove_dir_all(&session_dir).is_ok() {
                break;
            }
            std::thread::sleep(Duration::from_millis(150));
        }
    })
    .await
    .map_err(|e| format!("Gagal membersihkan data sesi Sidalih: {e}"))?;
    Ok(())
}

#[tauri::command]
async fn capture_sidalih_window(app: tauri::AppHandle) -> Result<Value, String> {
    let win = app
        .get_webview_window(SIDALIH_WINDOW_LABEL)
        .ok_or_else(|| {
            "Jendela Sidalih belum terbuka. Klik 'Buka Jendela Sidalih' terlebih dahulu.".to_string()
        })?;

    let capture_js = r#"
(function() {
  try {
    var html = document.documentElement ? document.documentElement.outerHTML : '';
    var frames = document.querySelectorAll('iframe');
    var extra = [];
    for (var i = 0; i < frames.length; i++) {
      try {
        var doc = frames[i].contentDocument || (frames[i].contentWindow && frames[i].contentWindow.document);
        if (doc && doc.documentElement) {
          extra.push('<section data-captured-frame="' + i + '">' + doc.documentElement.outerHTML + '</section>');
        }
      } catch (_err) {}
    }
    if (extra.length > 0) {
      html += '\n' + extra.join('\n');
    }
    return {
      url: String(window.location.href || ''),
      title: String(document.title || ''),
      html: String(html || '')
    };
  } catch (err) {
    return { error: String(err) };
  }
})()
"#;

    let (tx, rx) = mpsc::channel::<String>();
    let tx_slot = Mutex::new(Some(tx));
    win.eval_with_callback(capture_js, move |raw| {
        if let Ok(mut guard) = tx_slot.lock() {
            if let Some(sender) = guard.take() {
                let _ = sender.send(raw);
            }
        }
    })
    .map_err(|e| format!("Gagal mengambil konten dari jendela Sidalih: {e}"))?;

    let raw = tauri::async_runtime::spawn_blocking(move || {
        rx.recv_timeout(Duration::from_secs(15))
            .map_err(|_| "Waktu tunggu habis saat mengambil HTML dari jendela Sidalih.".to_string())
    })
    .await
    .map_err(|e| format!("Tugas tangkap halaman gagal: {e}"))??;

    let first: Value = serde_json::from_str(&raw)
        .map_err(|e| format!("Gagal membaca respon halaman WebView: {e}"))?;
    let payload = match first {
        Value::String(inner) => serde_json::from_str::<Value>(&inner)
            .map_err(|e| format!("Gagal mengurai data tangkapan HTML: {e}"))?,
        other => other,
    };

    if let Some(err_msg) = payload.get("error").and_then(|v| v.as_str()) {
        return Err(format!("Skrip tangkap halaman gagal: {err_msg}"));
    }
    if payload
        .get("html")
        .and_then(|v| v.as_str())
        .map(|s| s.trim().is_empty())
        .unwrap_or(true)
    {
        return Err("Konten HTML halaman Sidalih kosong atau belum selesai dimuat.".to_string());
    }

    Ok(payload)
}

#[tauri::command]
async fn close_sidalih_window(app: tauri::AppHandle) -> Result<(), String> {
    if let Some(win) = app.get_webview_window(SIDALIH_WINDOW_LABEL) {
        win.close()
            .map_err(|e| format!("Gagal menutup jendela Sidalih: {e}"))?;
    }
    Ok(())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let initial_client = SidecarClient::spawn().ok();
    let initial_pid = initial_client.as_ref().map(SidecarClient::pid).unwrap_or(0);
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(SidecarState {
            client: Arc::new(Mutex::new(initial_client)),
            child_pid: Arc::new(AtomicU32::new(initial_pid)),
        })
        .on_window_event(|window, event| {
            if window.label() == "main" {
                if let tauri::WindowEvent::CloseRequested { .. } | tauri::WindowEvent::Destroyed =
                    event
                {
                    let app_handle = window.app_handle();
                    close_all_secondary_windows(app_handle);
                    shutdown_sidecar_now(app_handle);
                    app_handle.exit(0);
                }
            }
        })
        .invoke_handler(tauri::generate_handler![
            sidecar_call,
            quit_app,
            open_external_path,
            open_sidalih_window,
            get_sidalih_session_status,
            clear_sidalih_session,
            capture_sidalih_window,
            close_sidalih_window
        ])
        .build(tauri::generate_context!())
        .expect("Gagal membangun aplikasi Rekap PDPB Tauri");

    cleanup_expired_sidalih_session(app.handle());

    app.run(|app_handle, event| {
        if let tauri::RunEvent::ExitRequested { .. } | tauri::RunEvent::Exit = event {
            close_all_secondary_windows(app_handle);
            shutdown_sidecar_now(app_handle);
        }
    });
}
