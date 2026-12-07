"""Build, self-test, and package the Windows Portable Tauri v2 + Python sidecar release."""
import argparse
from datetime import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app_updater  # noqa: E402
from app_version import APP_NAME, APP_VERSION, format_version_label, normalize_version  # noqa: E402
from period_library import PeriodLibrary  # noqa: E402
from tests.fixtures import write_synthetic_sidalih_mhtml  # noqa: E402

ARCHIVE_ROOT = "PDPB_Bawaslu"
LICENSE_PACKAGES = (
    "openpyxl",
    "python-docx",
    "beautifulsoup4",
    "lxml",
    "Pillow",
    "PyInstaller",
)


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _clean_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"):
        env.pop(key, None)
    system = Path(env.get("SystemRoot") or env.get("SYSTEMROOT") or "C:/Windows")
    env["PATH"] = f"{system / 'System32'};{system}"
    env["PYTHONNOUSERSITE"] = "1"
    env["PYTHONUTF8"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    return env


def _build_sidecar() -> Path:
    stage_dist = ROOT / "build" / "tauri-sidecar-stage"
    stage_work = ROOT / "build" / "pyinstaller-sidecar"
    if stage_dist.exists():
        shutil.rmtree(stage_dist, ignore_errors=True)
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--distpath",
        str(stage_dist),
        "--workpath",
        str(stage_work),
        str(ROOT / "PDPB_Sidecar.spec"),
    ]
    completed = subprocess.run(cmd, cwd=str(ROOT), check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"Build PyInstaller PDPB_Sidecar.spec gagal (exit code {completed.returncode}).")
    out_dir = stage_dist / "pdpb-sidecar"
    if not (out_dir / "pdpb-sidecar.exe").is_file() or not (out_dir / "_internal").is_dir():
        raise RuntimeError(f"Output sidecar tidak lengkap di: {out_dir}")
    return out_dir


def _build_tauri_binary() -> Path:
    tauri_dir = ROOT / "tauri-app"
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
    if not (tauri_dir / "node_modules").is_dir():
        res_ci = subprocess.run([npm_cmd, "ci"], cwd=str(tauri_dir), check=False)
        if res_ci.returncode != 0:
            raise RuntimeError(f"npm ci gagal (exit code {res_ci.returncode}).")
    res_build = subprocess.run([npx_cmd, "tauri", "build", "--no-bundle"], cwd=str(tauri_dir), check=False)
    if res_build.returncode != 0:
        raise RuntimeError(f"npx tauri build --no-bundle gagal (exit code {res_build.returncode}).")
    exe_path = tauri_dir / "src-tauri" / "target" / "release" / "rekap-pdpb.exe"
    if not exe_path.is_file():
        raise RuntimeError(f"Binary Tauri tidak ditemukan setelah build: {exe_path}")
    return exe_path


def _collect_licenses(bundle: Path) -> dict[str, str]:
    versions: dict[str, str] = {}
    for name in LICENSE_PACKAGES:
        try:
            dist = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            continue
        versions[name] = dist.version
        for file in dist.files or ():
            if any(word in file.name.lower() for word in ("license", "licence", "copying", "copyright")):
                source = Path(dist.locate_file(file))
                if source.is_file():
                    relative = Path(str(file).replace("..", "_"))
                    if relative.is_absolute():
                        relative = Path(source.name)
                    target = bundle / "licenses" / name / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(source.read_bytes())

    lic_dir = bundle / "licenses"
    lic_dir.mkdir(parents=True, exist_ok=True)
    (lic_dir / "README.txt").write_text(
        "Paket ini menyertakan antarmuka desktop Tauri v2 (Edge WebView2) dan Python sidecar offline.\n"
        "Berkas lisensi pustaka Python pihak ketiga disalin ke subfolder masing-masing di direktori ini.\n",
        encoding="utf-8",
    )
    return versions


def _assemble_portable_dir(bundle: Path, tauri_exe: Path, sidecar_dir: Path) -> dict[str, str]:
    if bundle.exists():
        shutil.rmtree(bundle)
    bundle.mkdir(parents=True, exist_ok=True)

    # Keep PDPB_Bawaslu.exe entry point so legacy v1.2.0 portable installations can auto-update 1-click.
    shutil.copy2(tauri_exe, bundle / "PDPB_Bawaslu.exe")
    shutil.copy2(sidecar_dir / "pdpb-sidecar.exe", bundle / "pdpb-sidecar.exe")
    shutil.copytree(sidecar_dir / "_internal", bundle / "_internal")

    (bundle / "portable.mode").write_text("PDPB portable data is stored in ./data\n", encoding="utf-8")

    data_dir = bundle / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    lib = PeriodLibrary(data_dir / "period_library.json")
    lib.save()
    lib.path.with_name("period_library.previous.json").write_bytes(lib.path.read_bytes())

    changelog = ROOT / "CHANGELOG.md"
    if changelog.is_file():
        shutil.copy2(changelog, bundle / "CHANGELOG.md")

    (bundle / "BACA_DULU.txt").write_text(
        f"REKAP PDPB BAWASLU {format_version_label()} (WINDOWS PORTABLE 64-BIT · TAURI v2)\n\n"
        "1. Ekstrak seluruh isi arsip ZIP ke folder yang dapat ditulisi (mis. Dokumen atau drive kerja).\n"
        "2. Klik dua kali PDPB_Bawaslu.exe (tidak memerlukan instalasi Python maupun pustaka tambahan).\n"
        "3. Untuk memindahkan ke komputer lain, tutup aplikasi lalu salin seluruh folder beserta subfolder data/.\n\n"
        "FITUR UTAMA:\n"
        "- Antarmuka Desktop Modern (Edge WebView2) + Python Analysis Sidecar Offline.\n"
        "- Ambil Data dari File Lokal (.mhtml/.html/.pdpb) atau langsung melalui jendela Portal Sidalih (sesi 24 jam).\n"
        "- Input Periode Manual, Perbandingan Antartriwulan, Uji Petik & Skrining, dan Laporan Resmi ASD-STE100.\n"
        "- Ekspor Excel (.xlsx), Word (.docx), Surat Saran Perbaikan (.docx), dan cetak/simpan PDF langsung dari pratinjau.\n\n"
        "PEMBARUAN 1-KLIK (ONLINE & OFFLINE):\n"
        "- Buka menu 'Pembaruan Aplikasi' di bilah navigasi kiri.\n"
        "- Klik 'Periksa Pembaruan' (GitHub Releases) atau 'Pasang dari ZIP Offline'.\n"
        "- Folder data/ dan portable.mode otomatis dipertahankan saat pembaruan berjalan.\n",
        encoding="utf-8",
    )
    return _collect_licenses(bundle)


def _rpc_call(proc: subprocess.Popen[str], req_id: int, method: str, params: dict | None = None) -> dict:
    assert proc.stdin is not None and proc.stdout is not None
    payload = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
    proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
    proc.stdin.flush()
    line = proc.stdout.readline()
    if not line:
        stderr_txt = proc.stderr.read() if proc.stderr else ""
        raise RuntimeError(f"Frozen sidecar berhenti saat RPC '{method}': {stderr_txt}")
    resp = json.loads(line)
    if "error" in resp:
        raise RuntimeError(f"Frozen RPC '{method}' gagal: {resp['error']}")
    return resp["result"]


def verify_frozen_sidecar(bundle: Path) -> dict:
    """Exercise frozen pdpb-sidecar.exe end-to-end without host Python or PYTHONPATH."""
    exe = bundle / "pdpb-sidecar.exe"
    assert exe.is_file(), f"Missing frozen sidecar: {exe}"

    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        test_data = tmp_root / "data"
        sample_mhtml = write_synthetic_sidalih_mhtml(tmp_root / "synthetic_tw3.mhtml")

        proc = subprocess.Popen(
            [str(exe), "--data-dir", str(test_data), "--workspace-dir", str(bundle)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            cwd=str(tempfile.gettempdir()),
            env=_clean_env(),
        )
        try:
            ping = _rpc_call(proc, 1, "ping")
            assert ping["ok"] is True

            state = _rpc_call(
                proc,
                2,
                "import_file",
                {"path": str(sample_mhtml), "period": "2026-3", "revision": "CI Frozen Test", "set_active": True},
            )
            assert state["summary"]["tot_kpu"] == 126542

            for idx, (design, extra) in enumerate(
                [
                    ("editorial", {}),
                    ("formal", {}),
                    ("visual", {}),
                    ("editorial", {"included_sections": ["ringkasan_1_hal"]}),
                ],
                start=3,
            ):
                rep = _rpc_call(proc, idx, "get_report_html", {"design": design, "non_stage": True, **extra})
                assert "126.542" in rep["html"], f"Angka utama hilang pada desain {design}"
                assert "Dicetak pada tanggal" in rep["html"], f"Footer cetak hilang pada desain {design}"

            out_xlsx = tmp_root / "rekap.xlsx"
            out_docx = tmp_root / "laporan.docx"
            out_saran = tmp_root / "saran.docx"
            assert _rpc_call(proc, 10, "export_excel", {"destination": str(out_xlsx)})["ok"]
            assert _rpc_call(proc, 11, "export_docx", {"destination": str(out_docx), "non_stage": True})["ok"]
            assert _rpc_call(proc, 12, "export_saran_docx", {"destination": str(out_saran), "non_stage": True})["ok"]
            assert out_xlsx.is_file() and out_xlsx.stat().st_size > 1000
            assert out_docx.is_file() and out_docx.stat().st_size > 1000
            assert out_saran.is_file() and out_saran.stat().st_size > 1000

            upd = _rpc_call(proc, 13, "get_updater_info", {"consume_receipt": True})
            assert upd["current_version"] == APP_VERSION

            assert proc.stdin is not None
            proc.stdin.close()
            code = proc.wait(timeout=15)
            assert code == 0, f"Sidecar exit code bukan 0: {code}"
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            for pipe in (proc.stdin, proc.stdout, proc.stderr):
                if pipe and not pipe.closed:
                    pipe.close()

    return {
        "frozen": True,
        "python_not_on_path": True,
        "population": 126542,
        "report_designs": ["editorial", "formal", "visual", "ringkasan_1_hal"],
        "exports": ["xlsx", "docx", "saran_docx"],
    }


def main():
    parser = argparse.ArgumentParser(description="Rakit, uji, dan kemas rilis Tauri v2 Portable.")
    parser.add_argument("--tag", default=f"v{APP_VERSION}", help="Label versi rilis (default: vAPP_VERSION)")
    parser.add_argument("--skip-tauri-build", action="store_true", help="Gunakan rekap-pdpb.exe yang sudah dibangun")
    parser.add_argument("--skip-sidecar-build", action="store_true", help="Gunakan output sidecar yang sudah ada")
    parser.add_argument("--dist-dir", default=str(ROOT / "dist"), help="Direktori output ZIP rilis")
    args = parser.parse_args()

    release_tag = args.tag.strip() or f"v{APP_VERSION}"
    dist_dir = Path(args.dist_dir).resolve()
    dist_dir.mkdir(parents=True, exist_ok=True)

    if args.skip_sidecar_build:
        sidecar_dir = ROOT / "build" / "tauri-sidecar-stage" / "pdpb-sidecar"
        if not (sidecar_dir / "pdpb-sidecar.exe").is_file():
            sidecar_dir = _build_sidecar()
    else:
        sidecar_dir = _build_sidecar()

    if args.skip_tauri_build:
        tauri_exe = ROOT / "tauri-app" / "src-tauri" / "target" / "release" / "rekap-pdpb.exe"
        if not tauri_exe.is_file():
            tauri_exe = _build_tauri_binary()
    else:
        tauri_exe = _build_tauri_binary()

    release_dir = dist_dir / f"PDPB_Bawaslu_Portable_{release_tag}"
    versions = _assemble_portable_dir(release_dir, tauri_exe, sidecar_dir)
    verification = verify_frozen_sidecar(release_dir)

    manifest = {
        "application": APP_NAME,
        "version": APP_VERSION,
        "platform": "Windows x64 (Tauri v2 + Python Sidecar)",
        "release_tag": release_tag,
        "created_at": datetime.now().isoformat(),
        "dependencies": versions,
        "verification": verification,
        "files": {
            p.relative_to(release_dir).as_posix(): digest(p)
            for p in sorted(release_dir.rglob("*"))
            if p.is_file() and "data" not in p.relative_to(release_dir).parts[:1]
        },
    }
    (release_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    zip_path = release_dir.with_name(release_dir.name + ".zip")
    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for item in sorted(release_dir.rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(release_dir)
            if rel.parts[:2] in (("data", "cache"), ("data", "logs")):
                continue
            archive.write(item, f"{ARCHIVE_ROOT}/{rel.as_posix()}")

    with zipfile.ZipFile(zip_path) as archive:
        assert archive.testzip() is None

    zip_sha = digest(zip_path)
    zip_path.with_suffix(".sha256").write_text(f"{zip_sha}  {zip_path.name}\n", encoding="utf-8")

    inspected = app_updater.inspect_local_zip(zip_path, current_version="1.2.0", mode="portable")
    assert inspected.version == normalize_version(APP_VERSION), (
        f"Versi hasil inspect ZIP ({inspected.version}) != {APP_VERSION}"
    )

    summary = {
        "release_tag": release_tag,
        "folder": str(release_dir),
        "zip": str(zip_path),
        "zip_bytes": zip_path.stat().st_size,
        "sha256": zip_sha,
        "verified": verification,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
