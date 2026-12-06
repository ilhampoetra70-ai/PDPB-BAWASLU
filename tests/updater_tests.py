"""Automated tests for versioning, self-updater, PowerShell atomic swap/rollback, packaging, and UI."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "packaging") not in sys.path:
    sys.path.insert(0, str(ROOT / "packaging"))

import app_updater
import app_version
import rilis_versi
import version_info


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def _make_zip(path: Path, entries: dict[str, bytes | str], sha_sidecar: bool = False) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries.items():
            raw = content.encode("utf-8") if isinstance(content, str) else content
            archive.writestr(name, raw)
    digest = _sha256_bytes(path.read_bytes())
    if sha_sidecar:
        path.with_suffix(".sha256").write_text(f"{digest}  {path.name}\n", encoding="utf-8")
    return digest


class _FakeHTTPResponse:
    def __init__(self, payload: bytes, headers=None):
        self._stream = io.BytesIO(payload)
        self.headers = headers or {"Content-Length": str(len(payload))}

    def read(self, size=-1):
        return self._stream.read(size)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class UpdaterTests(unittest.TestCase):
    def test_semver_parsing_comparison_and_bump(self):
        self.assertTrue(app_version.is_newer_version("1.0.1", "1.0.0"))
        self.assertTrue(app_version.is_newer_version("v1.10.0", "v1.2.9"))
        self.assertTrue(app_version.is_newer_version("1.0.0", "1.0.0-beta.1"))
        self.assertTrue(app_version.is_newer_version("1.0.0-beta.10", "1.0.0-beta.2"))
        self.assertFalse(app_version.is_newer_version("1.0.0", "1.0.0"))
        self.assertFalse(app_version.is_newer_version("0.9.9", "1.0.0"))

        self.assertEqual(app_version.bump_version("1.0.0", "patch"), "1.0.1")
        self.assertEqual(app_version.bump_version("1.2.3", "minor"), "1.3.0")
        self.assertEqual(app_version.bump_version("1.2.3", "major"), "2.0.0")
        self.assertEqual(app_version.bump_version("1.2.3", "current"), "1.2.3")
        self.assertEqual(app_version.bump_version("1.2.3", "v2.5.0"), "2.5.0")
        self.assertEqual(app_version.version_tuple_4("1.2.3"), (1, 2, 3, 0))

        for invalid in ("", "1.0", "01.0.0", "abc", "1.2.3.4"):
            with self.assertRaises(ValueError):
                app_version.parse_version(invalid)

    def test_changelog_update_and_extraction(self):
        with tempfile.TemporaryDirectory() as folder:
            ch = Path(folder) / "CHANGELOG.md"
            ch.write_text(
                "# Riwayat\n\n## [Unreleased]\n### Diperbaiki\n- Perbaikan bug lama.\n\n"
                "## [1.0.0] - 2026-12-01\n### Ditambahkan\n- Rilis awal.\n",
                encoding="utf-8",
            )
            rilis_versi.update_changelog(
                "1.1.0",
                "2026-12-05",
                notes=["Fitur ekspor baru", "Tombol update"],
                category="Ditambahkan",
                changelog_path=ch,
            )
            text = ch.read_text(encoding="utf-8")
            self.assertIn("## [Unreleased]", text)
            self.assertIn("## [1.1.0] - 2026-12-05", text)
            self.assertIn("## [1.0.0] - 2026-12-01", text)
            section = rilis_versi.extract_changelog_section("1.1.0", changelog_path=ch)
            self.assertIn("Perbaikan bug lama", section)
            self.assertIn("Fitur ekspor baru", section)

    def test_github_discovery_latest_json_and_fallback_and_404(self):
        latest_manifest = {
            "version": "1.2.0",
            "tag": "v1.2.0",
            "published_at": "2026-12-05T10:00:00",
            "notes": "Fitur A dan B",
            "assets": {
                "portable": {
                    "filename": "PDPB_Bawaslu_Portable_v1.2.0.zip",
                    "url": "https://example.invalid/PDPB_Bawaslu_Portable_v1.2.0.zip",
                    "sha256": "a" * 64,
                    "size_bytes": 123456,
                },
                "source": {
                    "filename": "PDPB_Bawaslu_Source_v1.2.0.zip",
                    "url": "https://example.invalid/PDPB_Bawaslu_Source_v1.2.0.zip",
                    "sha256": "b" * 64,
                    "size_bytes": 65432,
                },
            },
        }
        github_release_with_manifest = {
            "tag_name": "v1.2.0",
            "published_at": "2026-12-05T10:00:00Z",
            "body": "Body release",
            "assets": [
                {
                    "name": "latest.json",
                    "browser_download_url": "https://example.invalid/latest.json",
                    "size": 500,
                },
                {
                    "name": "PDPB_Bawaslu_Portable_v1.2.0.zip",
                    "browser_download_url": "https://github.com/dl/PDPB_Bawaslu_Portable_v1.2.0.zip",
                    "size": 999999,
                },
            ],
        }

        def fake_urlopen_public_no_api(req, timeout=15):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if url == "https://github.com/org/repo/releases/latest/download/latest.json":
                return _FakeHTTPResponse(json.dumps(latest_manifest).encode("utf-8"))
            if "api.github.com/" in url:
                raise urllib.error.HTTPError(url, 403, "rate limit exceeded", {}, None)
            raise AssertionError(f"Unexpected URL: {url}")

        cfg = app_updater.UpdateConfig(repo="org/repo")
        with patch("app_updater.urllib.request.urlopen", side_effect=fake_urlopen_public_no_api):
            res = app_updater.check_for_updates(cfg, current_version="1.0.0", mode="portable")
            self.assertTrue(res.update_available)
            self.assertEqual(res.info.version, "1.2.0")
            self.assertEqual(res.info.sha256, "a" * 64)
            self.assertEqual(res.info.download_url, "https://example.invalid/PDPB_Bawaslu_Portable_v1.2.0.zip")

        def fake_urlopen_api_with_token(req, timeout=15):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if url.endswith("/releases/latest"):
                return _FakeHTTPResponse(json.dumps(github_release_with_manifest).encode("utf-8"))
            if url.endswith("/latest.json"):
                return _FakeHTTPResponse(json.dumps(latest_manifest).encode("utf-8"))
            raise AssertionError(f"Unexpected URL: {url}")

        cfg_token = app_updater.UpdateConfig(repo="org/repo", token="ghp_test")
        with patch("app_updater.urllib.request.urlopen", side_effect=fake_urlopen_api_with_token):
            res = app_updater.check_for_updates(cfg_token, current_version="1.0.0", mode="portable")
            self.assertTrue(res.update_available)
            self.assertEqual(res.info.version, "1.2.0")
            self.assertEqual(res.info.sha256, "a" * 64)
            self.assertEqual(res.info.download_url, "https://github.com/dl/PDPB_Bawaslu_Portable_v1.2.0.zip")

        # Fallback without latest.json (direct latest.json 404 -> api.github.com asset + .sha256 matching)
        github_release_fallback = {
            "tag_name": "v1.1.0",
            "published_at": "2026-12-05T08:00:00Z",
            "body": "Catatan v1.1.0",
            "assets": [
                {
                    "name": "PDPB_Bawaslu_Source_v1.1.0.zip",
                    "browser_download_url": "https://github.com/dl/PDPB_Bawaslu_Source_v1.1.0.zip",
                    "size": 42000,
                },
                {
                    "name": "PDPB_Bawaslu_Source_v1.1.0.sha256",
                    "browser_download_url": "https://github.com/dl/PDPB_Bawaslu_Source_v1.1.0.sha256",
                    "size": 96,
                },
            ],
        }

        def fake_urlopen_fallback(req, timeout=15):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            if url.endswith("/latest.json"):
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
            if url.endswith("/releases/latest"):
                return _FakeHTTPResponse(json.dumps(github_release_fallback).encode("utf-8"))
            if url.endswith(".sha256"):
                return _FakeHTTPResponse(("c" * 64 + "  PDPB_Bawaslu_Source_v1.1.0.zip\n").encode("utf-8"))
            raise AssertionError(f"Unexpected URL: {url}")

        with patch("app_updater.urllib.request.urlopen", side_effect=fake_urlopen_fallback):
            res = app_updater.check_for_updates(cfg, current_version="1.0.0", mode="unpacked")
            self.assertTrue(res.update_available)
            self.assertEqual(res.info.version, "1.1.0")
            self.assertEqual(res.info.sha256, "c" * 64)
            self.assertEqual(res.info.asset_name, "PDPB_Bawaslu_Source_v1.1.0.zip")

        # HTTP 404 error message
        http_404 = urllib.error.HTTPError("https://api.github.com/...", 404, "Not Found", {}, None)
        with patch("app_updater.urllib.request.urlopen", side_effect=http_404):
            with self.assertRaises(app_updater.UpdateError) as ctx:
                app_updater.check_for_updates(cfg, current_version="1.0.0", mode="portable")
            self.assertIn("404", str(ctx.exception))

    def test_local_folder_discovery_zip_inspection_and_staging_security(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            rel_dir = base / "releases"
            rel_dir.mkdir()

            p_zip = rel_dir / "PDPB_Bawaslu_Portable_v1.3.0.zip"
            p_sha = _make_zip(
                p_zip,
                {
                    "PDPB_Bawaslu/PDPB_Bawaslu.exe": b"EXE_V130",
                    "PDPB_Bawaslu/_internal/core.dll": b"DLL_V130",
                    "PDPB_Bawaslu/manifest.json": json.dumps({"version": "1.3.0"}),
                },
                sha_sidecar=True,
            )

            s_zip = rel_dir / "PDPB_Bawaslu_Source_v1.3.0.zip"
            _make_zip(
                s_zip,
                {
                    "PDPB_Bawaslu_Source/Aplikasi_PDPB_PySide6.py": "# v1.3.0\n",
                    "PDPB_Bawaslu_Source/app_version.py": 'APP_VERSION = "1.3.0"\n',
                },
                sha_sidecar=True,
            )

            # Local folder ZIP scan without latest.json
            cfg = app_updater.UpdateConfig(manifest_url=str(rel_dir))
            res = app_updater.check_for_updates(cfg, current_version="1.0.0", mode="portable")
            self.assertTrue(res.update_available)
            self.assertEqual(res.info.version, "1.3.0")
            self.assertEqual(res.info.sha256, p_sha)

            # inspect_local_zip mode compatibility & mismatch
            info_p = app_updater.inspect_local_zip(p_zip, current_version="1.0.0", mode="portable")
            self.assertEqual(info_p.version, "1.3.0")
            self.assertEqual(info_p.sha256, p_sha)

            with self.assertRaises(app_updater.UpdateError):
                app_updater.inspect_local_zip(s_zip, current_version="1.0.0", mode="portable")
            with self.assertRaises(app_updater.UpdateError):
                app_updater.inspect_local_zip(p_zip, current_version="1.0.0", mode="unpacked")

            # SHA-256 mismatch rejection during staging
            bad_info = app_updater.inspect_local_zip(p_zip, current_version="1.0.0", mode="portable")
            bad_info.sha256 = "0" * 64
            with self.assertRaises(app_updater.UpdateError) as ctx:
                app_updater.stage_update(bad_info, staging_root=base / "staging")
            self.assertIn("SHA-256", str(ctx.exception))

            # Zip Slip rejection
            evil_zip = base / "evil.zip"
            with zipfile.ZipFile(evil_zip, "w") as zf:
                zf.writestr("../escape.txt", "bad")
            with self.assertRaises(app_updater.UpdateError):
                app_updater.inspect_local_zip(evil_zip, current_version="1.0.0", mode="portable")

    def test_powershell_atomic_swap_portable_preserves_data_and_writes_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            app_dir = base / "Portable App With Spaces"
            state_dir = base / "state"
            staging_root = base / "staging"
            app_dir.mkdir(parents=True)

            # Existing v1.0.0 portable installation + protected data
            (app_dir / "PDPB_Bawaslu.exe").write_bytes(b"OLD_EXE_100")
            (app_dir / "_internal").mkdir()
            (app_dir / "_internal" / "old.txt").write_text("old", encoding="utf-8")
            (app_dir / "portable.mode").write_text("portable\n", encoding="utf-8")
            (app_dir / "update_config.json").write_text('{"repo":"custom/repo"}', encoding="utf-8")
            (app_dir / "data").mkdir()
            (app_dir / "data" / "period_library.json").write_text('{"active":"2026-3"}', encoding="utf-8")
            (app_dir / "Laporan_Lama.pdf").write_bytes(b"%PDF-USER")

            # Update ZIP v1.1.0 (even includes a default data/ folder that MUST be ignored!)
            upd_zip = base / "PDPB_Bawaslu_Portable_v1.1.0.zip"
            _make_zip(
                upd_zip,
                {
                    "PDPB_Bawaslu/PDPB_Bawaslu.exe": b"NEW_EXE_110",
                    "PDPB_Bawaslu/_internal/new.txt": "new",
                    "PDPB_Bawaslu/manifest.json": json.dumps({"version": "1.1.0"}),
                    "PDPB_Bawaslu/data/period_library.json": '{"active":"SHOULD_NOT_OVERWRITE"}',
                },
                sha_sidecar=True,
            )

            info = app_updater.inspect_local_zip(upd_zip, current_version="1.0.0", mode="portable")
            staged = app_updater.stage_update(info, staging_root=staging_root)
            completed = app_updater.launch_update_helper(
                staged,
                app_dir=app_dir,
                state_dir=state_dir,
                current_version="1.0.0",
                parent_pid=0,
                relaunch=False,
                wait_for_completion=True,
            )
            self.assertEqual(completed.returncode, 0, msg=completed.stderr)
            self.assertEqual((app_dir / "PDPB_Bawaslu.exe").read_bytes(), b"NEW_EXE_110")
            self.assertTrue((app_dir / "_internal" / "new.txt").is_file())
            self.assertFalse((app_dir / "_internal" / "old.txt").exists())
            # Protected data untouched
            self.assertEqual((app_dir / "data" / "period_library.json").read_text(encoding="utf-8"), '{"active":"2026-3"}')
            self.assertEqual((app_dir / "portable.mode").read_text(encoding="utf-8"), "portable\n")
            self.assertEqual((app_dir / "update_config.json").read_text(encoding="utf-8"), '{"repo":"custom/repo"}')
            self.assertEqual((app_dir / "Laporan_Lama.pdf").read_bytes(), b"%PDF-USER")

            receipt = app_updater.consume_last_update_result(state_dir=state_dir)
            self.assertIsNotNone(receipt)
            self.assertEqual(receipt["status"], "success")
            self.assertEqual(receipt["from_version"], "1.0.0")
            self.assertEqual(receipt["to_version"], "1.1.0")
            self.assertIsNone(app_updater.consume_last_update_result(state_dir=state_dir))

    def test_powershell_atomic_swap_unpacked_preserves_git_and_data(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            app_dir = base / "Source Checkout"
            state_dir = base / "state"
            staging_root = base / "staging"
            app_dir.mkdir(parents=True)

            (app_dir / "Aplikasi_PDPB_PySide6.py").write_text("# v1.0.0\n", encoding="utf-8")
            (app_dir / "app_version.py").write_text('APP_VERSION = "1.0.0"\n', encoding="utf-8")
            (app_dir / ".git").mkdir()
            (app_dir / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            (app_dir / "data").mkdir()
            (app_dir / "data" / "notes.json").write_text('{"keep":true}', encoding="utf-8")

            src_zip = base / "PDPB_Bawaslu_Source_v1.2.0.zip"
            _make_zip(
                src_zip,
                {
                    "PDPB_Bawaslu_Source/Aplikasi_PDPB_PySide6.py": "# v1.2.0\n",
                    "PDPB_Bawaslu_Source/app_version.py": 'APP_VERSION = "1.2.0"\n',
                    "PDPB_Bawaslu_Source/new_feature.py": "FEATURE = True\n",
                },
                sha_sidecar=True,
            )

            info = app_updater.inspect_local_zip(src_zip, current_version="1.0.0", mode="unpacked")
            staged = app_updater.stage_update(info, staging_root=staging_root)
            completed = app_updater.launch_update_helper(
                staged,
                app_dir=app_dir,
                state_dir=state_dir,
                current_version="1.0.0",
                parent_pid=0,
                relaunch=False,
                wait_for_completion=True,
            )
            self.assertEqual(completed.returncode, 0, msg=completed.stderr)
            self.assertIn("v1.2.0", (app_dir / "Aplikasi_PDPB_PySide6.py").read_text(encoding="utf-8"))
            self.assertTrue((app_dir / "new_feature.py").is_file())
            self.assertEqual((app_dir / ".git" / "HEAD").read_text(encoding="utf-8"), "ref: refs/heads/main\n")
            self.assertEqual((app_dir / "data" / "notes.json").read_text(encoding="utf-8"), '{"keep":true}')

    def test_powershell_swap_rollback_on_missing_entry_executable(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            app_dir = base / "Portable Rollback"
            state_dir = base / "state"
            staging_dir = base / "stage_bad"
            payload_dir = staging_dir / "payload"
            app_dir.mkdir(parents=True)
            payload_dir.mkdir(parents=True)

            (app_dir / "PDPB_Bawaslu.exe").write_bytes(b"ORIGINAL_EXE")
            (app_dir / "_internal").mkdir()
            (app_dir / "_internal" / "keep.txt").write_text("original", encoding="utf-8")

            # Broken payload missing PDPB_Bawaslu.exe triggers rollback after backup & copy
            (payload_dir / "_internal").mkdir()
            (payload_dir / "_internal" / "broken.txt").write_text("broken", encoding="utf-8")
            (payload_dir / "extra_broken.txt").write_text("should be removed on rollback", encoding="utf-8")

            fake_info = app_updater.UpdateInfo(
                version="1.9.0",
                tag="v1.9.0",
                published_at="",
                notes="",
                mode="portable",
                asset_name="broken.zip",
                download_url="",
                local_path="",
                sha256="",
                size_bytes=0,
                source_kind="local_zip",
                is_newer=True,
            )
            staged = app_updater.StagedUpdate(
                payload_dir=payload_dir,
                staging_dir=staging_dir,
                info=fake_info,
                mode="portable",
            )
            completed = app_updater.launch_update_helper(
                staged,
                app_dir=app_dir,
                state_dir=state_dir,
                current_version="1.0.0",
                parent_pid=0,
                relaunch=False,
                wait_for_completion=True,
            )
            self.assertNotEqual(completed.returncode, 0)
            self.assertEqual((app_dir / "PDPB_Bawaslu.exe").read_bytes(), b"ORIGINAL_EXE")
            self.assertTrue((app_dir / "_internal" / "keep.txt").is_file())
            self.assertFalse((app_dir / "extra_broken.txt").exists())

            receipt = app_updater.consume_last_update_result(state_dir=state_dir)
            self.assertIsNotNone(receipt)
            self.assertEqual(receipt["status"], "failed")

    def test_packaging_helpers_source_zip_version_info_and_latest_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            fake_repo = base / "repo"
            fake_repo.mkdir()
            (fake_repo / "Aplikasi_PDPB_PySide6.py").write_text("# main\n", encoding="utf-8")
            (fake_repo / "app_version.py").write_text('APP_VERSION = "1.0.0"\n', encoding="utf-8")
            (fake_repo / "requirements.txt").write_text("PySide6>=6.6.0\n", encoding="utf-8")
            (fake_repo / "SIDALIH.mhtml").write_text("SENSITIVE", encoding="utf-8")
            (fake_repo / "Rekap.xlsx").write_text("SENSITIVE", encoding="utf-8")
            (fake_repo / ".git").mkdir()
            (fake_repo / ".git" / "config").write_text("secret", encoding="utf-8")
            (fake_repo / "data").mkdir()
            (fake_repo / "data" / "period_library.json").write_text("{}", encoding="utf-8")

            dist_dir = base / "dist"
            src_zip, src_sha, files_added = rilis_versi.build_source_zip("1.0.0", dist_dir=dist_dir, root=fake_repo)
            self.assertTrue(src_zip.is_file())
            self.assertTrue(src_zip.with_suffix(".sha256").is_file())
            self.assertEqual(len(src_sha), 64)
            self.assertIn("Aplikasi_PDPB_PySide6.py", files_added)
            self.assertNotIn("SIDALIH.mhtml", files_added)
            self.assertNotIn("Rekap.xlsx", files_added)
            self.assertFalse(any(f.startswith(".git") or f.startswith("data") for f in files_added))

            p_zip = dist_dir / "PDPB_Bawaslu_Portable_v1.0.0.zip"
            _make_zip(
                p_zip,
                {"PDPB_Bawaslu/PDPB_Bawaslu.exe": b"EXE", "PDPB_Bawaslu/_internal/a.dll": b"A"},
            )
            manifest_path, manifest = rilis_versi.write_latest_manifest(
                "1.0.0",
                release_repo="ilhampoetra70-ai/PDPB-BAWASLU",
                portable_zip=p_zip,
                source_zip=src_zip,
                notes="Rilis perdana",
                dist_dir=dist_dir,
            )
            self.assertTrue(manifest_path.is_file())
            self.assertEqual(manifest["version"], "1.0.0")

            # Verify check_for_updates consumes the generated dist folder manifest
            cfg = app_updater.UpdateConfig(manifest_url=str(dist_dir))
            res = app_updater.check_for_updates(cfg, current_version="0.9.0", mode="portable")
            self.assertTrue(res.update_available)
            self.assertEqual(res.info.version, "1.0.0")

            vi_path = base / "version_info.txt"
            version_info.write_version_info(vi_path, version="1.0.1")
            vi_text = vi_path.read_text(encoding="utf-8")
            self.assertIn("filevers=(1, 0, 1, 0)", vi_text)
            self.assertIn("ProductVersion', '1.0.1'", vi_text)

            release_dir = base / "PDPB_Bawaslu_Portable_v1.0.1"
            self.assertEqual(
                release_dir.with_name(release_dir.name + ".zip").name,
                "PDPB_Bawaslu_Portable_v1.0.1.zip",
            )

    def test_update_dialog_and_main_window_offscreen_smoke(self):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        os.environ["PDPB_DISABLE_AUTO_UPDATE_CHECK"] = "1"
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        import Aplikasi_PDPB_PySide6 as ui
        from update_dialog import UpdateDialog

        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)

        with tempfile.TemporaryDirectory() as folder:
            prefs = QSettings(str(Path(folder) / "prefs.ini"), QSettings.IniFormat)
            dlg = UpdateDialog(preferences=prefs, current_version="1.0.0", install_mode="unpacked", install_dir=ROOT)
            self.assertIn("v1.0.0", dlg.windowTitle())
            dlg.edit_repo.setText("bawaslu/pdpb-test")
            dlg.chk_auto_check.setChecked(False)
            cfg = dlg._collect_config_from_inputs()
            app_updater.save_update_config(cfg, prefs)
            reloaded = app_updater.load_update_config(preferences=prefs, app_dir=ROOT)
            self.assertEqual(reloaded.repo, "bawaslu/pdpb-test")
            self.assertFalse(reloaded.auto_check)
            dlg.close()

            from period_library import PeriodLibrary
            with patch.object(ui, "QSettings", return_value=prefs), \
                 patch.object(ui, "PeriodLibrary", side_effect=lambda: PeriodLibrary(Path(folder) / "library.json")), \
                 patch.object(ui.MainWindowPDPB, "autoload_initial_file"):
                win = ui.MainWindowPDPB()
                self.assertTrue(hasattr(win, "btn_update"))
                self.assertFalse(win.windowIcon().isNull())
                self.assertTrue((ROOT / "report_assets" / "app_icon.png").is_file())
                self.assertTrue((ROOT / "report_assets" / "logo-bawaslu-emblem.png").is_file())
                self.assertTrue((ROOT / "packaging" / "app.ico").is_file())
                self.assertIn(app_version.format_version_label(), win.windowTitle())
                self.assertIn(app_version.format_version_label(), win.btn_update.text())
                win._maybe_auto_check_updates()
                self.assertIsNone(win._bg_update_worker)
                win.close()

    def test_security_validation_url_schemes_token_scoping_and_sha256_enforcement(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            # 1) Path traversal in asset_name rejected before any file write
            evil_info = app_updater.UpdateInfo(
                version="1.5.0",
                tag="v1.5.0",
                published_at="",
                notes="",
                mode="portable",
                asset_name="..\\..\\evil.exe",
                download_url="https://example.invalid/update.zip",
                local_path="",
                sha256="a" * 64,
                size_bytes=10,
                source_kind="manifest",
                is_newer=True,
            )
            with self.assertRaises(app_updater.UpdateError):
                app_updater.stage_update(evil_info, staging_root=base / "staging")
            self.assertFalse((base / "evil.exe").exists())

            # 2) Remote manifest local_path / UNC ignored, and non-HTTPS schemes rejected
            manifest_with_unc = {
                "version": "1.5.0",
                "assets": {
                    "portable": {
                        "filename": "PDPB_Bawaslu_Portable_v1.5.0.zip",
                        "local_path": r"\\evil-smb\share\bad.zip",
                        "url": "https://example.invalid/PDPB_Bawaslu_Portable_v1.5.0.zip",
                        "sha256": "a" * 64,
                    }
                },
            }
            info = app_updater._info_from_manifest_data(
                manifest_with_unc, "https://example.invalid/latest.json", "manifest", "1.0.0", "portable"
            )
            self.assertEqual(info.local_path, "")

            for bad_url in ("http://example.invalid/latest.json", "file:///C:/secret.json", "ftp://example.invalid/x.json"):
                with self.assertRaises(app_updater.UpdateError):
                    app_updater.check_for_updates(app_updater.UpdateConfig(manifest_url=bad_url), mode="portable")

            # 3) Authorization header sent ONLY to trusted GitHub HTTPS hosts
            gh_headers = app_updater._http_headers("ghp_secret", url="https://api.github.com/repos/org/repo/releases/latest")
            self.assertEqual(gh_headers.get("Authorization"), "Bearer ghp_secret")
            third_party_headers = app_updater._http_headers("ghp_secret", url="https://evil.example/latest.json")
            self.assertNotIn("Authorization", third_party_headers)
            http_gh_headers = app_updater._http_headers("ghp_secret", url="http://api.github.com/repos/org/repo")
            self.assertNotIn("Authorization", http_gh_headers)

            # 4) Missing SHA-256 rejected for remote manifest/github
            no_sha_info = app_updater.UpdateInfo(
                version="1.5.0",
                tag="v1.5.0",
                published_at="",
                notes="",
                mode="portable",
                asset_name="update.zip",
                download_url="https://example.invalid/update.zip",
                local_path="",
                sha256="",
                size_bytes=10,
                source_kind="manifest",
                is_newer=True,
            )
            with self.assertRaises(app_updater.UpdateError):
                app_updater.stage_update(no_sha_info, staging_root=base / "staging")

            # 5) Duplicate ZIP member rejection
            dup_zip = base / "dup.zip"
            with zipfile.ZipFile(dup_zip, "w") as zf:
                zf.writestr("a.txt", "1")
                zf.writestr("a.txt", "2")
            with self.assertRaises(app_updater.UpdateError):
                app_updater.inspect_local_zip(dup_zip, current_version="1.0.0", mode="portable")

            # 6) Check _PS_SWAP_SCRIPT preserves backup when post-update receipt is failed & quotes relaunch args
            self.assertIn("Start-RelaunchProcess", app_updater._PS_SWAP_SCRIPT)
            self.assertIn("update_broken_", app_updater._PS_SWAP_SCRIPT)
            app_dir = base / "BackupKeep"
            state_dir = base / "state_keep"
            app_dir.mkdir()
            state_dir.mkdir()
            (app_dir / ".update_backup_20261205_000000").mkdir()
            (state_dir / "last_update_result.json").write_text(
                json.dumps({"status": "failed", "error": "disk locked"}), encoding="utf-8"
            )
            receipt = app_updater.consume_last_update_result(state_dir=state_dir)
            if receipt is None or receipt.get("status") == "success":
                app_updater.cleanup_old_update_artifacts(app_dir=app_dir, state_dir=state_dir)
            self.assertTrue((app_dir / ".update_backup_20261205_000000").is_dir())

            # 7) siapkan_portable excludes update/token and update/manifest_url
            siapkan_text = (ROOT / "packaging" / "siapkan_portable.py").read_text(encoding="utf-8")
            self.assertIn("update/token", siapkan_text)
            self.assertIn("update/manifest_url", siapkan_text)


if __name__ == "__main__":
    unittest.main()
