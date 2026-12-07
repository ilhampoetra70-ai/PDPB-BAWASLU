use serde_json::{json, Value};
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};

#[cfg(windows)]
use std::os::windows::process::CommandExt;

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x08000000;

pub struct SidecarClient {
    child: Child,
    stdin: Option<BufWriter<ChildStdin>>,
    stdout: BufReader<ChildStdout>,
    next_id: u64,
}

impl SidecarClient {
    pub fn spawn() -> Result<Self, String> {
        let mut cmd = build_sidecar_command()?;
        cmd.stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit());

        #[cfg(windows)]
        cmd.creation_flags(CREATE_NO_WINDOW);

        let mut child = cmd
            .spawn()
            .map_err(|e| format!("Gagal menjalankan Python sidecar: {e}"))?;
        let stdin = child
            .stdin
            .take()
            .ok_or_else(|| "Stdin Python sidecar tidak tersedia".to_string())?;
        let stdout = child
            .stdout
            .take()
            .ok_or_else(|| "Stdout Python sidecar tidak tersedia".to_string())?;

        Ok(Self {
            child,
            stdin: Some(BufWriter::new(stdin)),
            stdout: BufReader::new(stdout),
            next_id: 0,
        })
    }

    pub fn pid(&self) -> u32 {
        self.child.id()
    }

    fn is_alive(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(None))
    }

    pub fn call(&mut self, method: &str, params: Value) -> Result<Value, String> {
        if !self.is_alive() {
            let fresh = Self::spawn()?;
            *self = fresh;
        }
        match self.send_once(method, params.clone()) {
            Ok(val) => Ok(val),
            Err(first_err) if !self.is_alive() => {
                let fresh = Self::spawn()?;
                *self = fresh;
                self.send_once(method, params)
                    .map_err(|e| format!("{first_err}; retry failed: {e}"))
            }
            Err(err) => Err(err),
        }
    }

    fn send_once(&mut self, method: &str, params: Value) -> Result<Value, String> {
        self.next_id += 1;
        let req_id = self.next_id;
        let payload = json!({
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
            "params": params,
        });
        let writer = self
            .stdin
            .as_mut()
            .ok_or_else(|| "Kanal stdin sidecar sudah ditutup".to_string())?;
        serde_json::to_writer(&mut *writer, &payload)
            .map_err(|e| format!("Gagal menyusun permintaan JSON: {e}"))?;
        writer
            .write_all(b"\n")
            .and_then(|_| writer.flush())
            .map_err(|e| format!("Gagal mengirim perintah ke sidecar: {e}"))?;

        let mut line = String::new();
        loop {
            line.clear();
            let read = self
                .stdout
                .read_line(&mut line)
                .map_err(|e| format!("Gagal membaca respons sidecar: {e}"))?;
            if read == 0 {
                return Err("Python sidecar berhenti sebelum mengirim respons.".to_string());
            }
            let trimmed = line.trim();
            if trimmed.is_empty() {
                continue;
            }
            let resp: Value = serde_json::from_str(trimmed)
                .map_err(|e| format!("Respons JSON sidecar tidak valid: {e}"))?;
            if resp.get("id").and_then(|v| v.as_u64()) != Some(req_id) {
                continue;
            }
            if let Some(err) = resp.get("error") {
                let msg = err
                    .get("message")
                    .and_then(|v| v.as_str())
                    .unwrap_or("Kesalahan pada backend Python");
                return Err(msg.to_string());
            }
            return Ok(resp.get("result").cloned().unwrap_or(Value::Null));
        }
    }

    pub fn shutdown(&mut self) {
        self.stdin.take();
        for _ in 0..10 {
            if matches!(self.child.try_wait(), Ok(Some(_))) {
                return;
            }
            std::thread::sleep(std::time::Duration::from_millis(25));
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

impl Drop for SidecarClient {
    fn drop(&mut self) {
        self.shutdown();
    }
}

fn find_workspace_root() -> Option<PathBuf> {
    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Ok(exe) = std::env::current_exe() {
        let mut cur = exe.parent().map(Path::to_path_buf);
        for _ in 0..6 {
            if let Some(dir) = cur {
                candidates.push(dir.clone());
                cur = dir.parent().map(Path::to_path_buf);
            }
        }
    }
    if let Ok(cwd) = std::env::current_dir() {
        let mut cur = Some(cwd);
        for _ in 0..4 {
            if let Some(dir) = cur {
                candidates.push(dir.clone());
                cur = dir.parent().map(Path::to_path_buf);
            }
        }
    }
    candidates
        .into_iter()
        .find(|dir| dir.join("pdpb_sidecar.py").is_file())
}

fn attach_host_env(cmd: &mut Command) {
    cmd.env("PDPB_HOST_PID", std::process::id().to_string());
    if let Ok(exe) = std::env::current_exe() {
        cmd.env("PDPB_HOST_EXE", &exe);
        if let Some(exe_dir) = exe.parent() {
            if exe_dir.join("portable.mode").is_file() {
                cmd.env("PDPB_HOST_PORTABLE", "1");
            }
        }
    }
}

fn build_sidecar_command() -> Result<Command, String> {
    if let Ok(exe) = std::env::current_exe() {
        if let Some(exe_dir) = exe.parent() {
            for candidate in [
                exe_dir.join("pdpb-sidecar.exe"),
                exe_dir.join("sidecar").join("pdpb-sidecar.exe"),
            ] {
                if candidate.is_file() {
                    let mut cmd = Command::new(&candidate);
                    cmd.current_dir(exe_dir);
                    if (exe_dir.join("portable.mode")).is_file() {
                        cmd.arg("--data-dir").arg(exe_dir.join("data"));
                    }
                    cmd.arg("--workspace-dir").arg(exe_dir);
                    attach_host_env(&mut cmd);
                    return Ok(cmd);
                }
            }
        }
    }

    let root = find_workspace_root().ok_or_else(|| {
        "Tidak menemukan pdpb-sidecar.exe maupun pdpb_sidecar.py di folder aplikasi.".to_string()
    })?;
    let script = root.join("pdpb_sidecar.py");
    let venv_py = root.join(".venv").join("Scripts").join("python.exe");
    let python_exe = if venv_py.is_file() {
        venv_py
    } else {
        PathBuf::from("python")
    };

    let mut cmd = Command::new(python_exe);
    cmd.arg(script)
        .arg("--workspace-dir")
        .arg(&root)
        .current_dir(&root)
        .env("PYTHONUTF8", "1")
        .env("PYTHONUNBUFFERED", "1");
    attach_host_env(&mut cmd);
    Ok(cmd)
}
