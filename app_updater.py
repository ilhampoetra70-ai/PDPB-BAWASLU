"""Self-update discovery, verification, staging, and atomic swap helper."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from app_paths import data_directory, portable_root
from app_version import (
    APP_SLUG,
    APP_VERSION,
    DEFAULT_MANIFEST_URL,
    DEFAULT_UPDATE_REPO,
    is_newer_version,
    normalize_version,
    parse_version,
)

USER_DATA_EXTENSIONS = {
    ".mhtml", ".html", ".htm", ".xlsx", ".xls", ".csv",
    ".pdf", ".docx", ".pdpb", ".log",
}

PORTABLE_PROTECTED_NAMES = {
    "data",
    "portable.mode",
    "update_config.json",
    ".update_backup",
    ".update_staging",
}

UNPACKED_PROTECTED_NAMES = {
    "data",
    ".git",
    "build",
    "dist",
    "audit",
    ".venv",
    "venv",
    "env",
    "sampah",
    "update_config.json",
    ".update_backup",
    ".update_staging",
}

_VERSION_IN_NAME_RE = re.compile(r"v?(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)")
_APP_VERSION_ASSIGN_RE = re.compile(r"""APP_VERSION\s*=\s*['"]([^'"]+)['"]""")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TRUSTED_TOKEN_HOSTS = {"api.github.com", "github.com"}
MAX_METADATA_BYTES = 5 * 1024 * 1024
MAX_DOWNLOAD_BYTES = 512 * 1024 * 1024
MAX_EXTRACT_BYTES = 1536 * 1024 * 1024
MAX_ZIP_MEMBERS = 20000


class UpdateError(RuntimeError):
    """Raised when update discovery, verification, or staging fails."""


@dataclass
class UpdateConfig:
    repo: str = DEFAULT_UPDATE_REPO
    manifest_url: str = DEFAULT_MANIFEST_URL
    token: str = ""
    auto_check: bool = True


@dataclass
class UpdateInfo:
    version: str
    tag: str
    published_at: str
    notes: str
    mode: str
    asset_name: str
    download_url: str
    local_path: str
    sha256: str
    size_bytes: int
    source_kind: str
    is_newer: bool


@dataclass
class UpdateCheckResult:
    current_version: str
    mode: str
    update_available: bool
    info: UpdateInfo | None
    checked_at: str
    source_label: str


@dataclass
class StagedUpdate:
    payload_dir: Path
    staging_dir: Path
    info: UpdateInfo
    mode: str


def detect_install_mode():
    """Return 'portable' for frozen builds or portable-marked roots, else 'unpacked'."""
    if portable_root() is not None or getattr(sys, "frozen", False):
        return "portable"
    return "unpacked"


def app_install_dir():
    """Return the root directory of the running installation."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def updater_state_dir():
    """Return persistent directory for updater receipts and logs."""
    path = data_directory() / "updater"
    path.mkdir(parents=True, exist_ok=True)
    return path


def updater_staging_root():
    """Return writable staging root for downloads and extracted payloads."""
    if portable_root() is not None:
        path = data_directory() / "cache" / "updater"
    else:
        path = updater_state_dir() / "staging"
    path.mkdir(parents=True, exist_ok=True)
    return path


def is_git_checkout(app_dir=None):
    target = Path(app_dir or app_install_dir())
    return (target / ".git").exists()


def git_is_dirty(app_dir=None):
    target = Path(app_dir or app_install_dir())
    if not is_git_checkout(target):
        return False
    try:
        completed = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(target),
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if completed.returncode != 0:
            return False
        return bool(completed.stdout.strip())
    except Exception:
        return False


def _to_bool(value, default=True):
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "ya", "on"}:
        return True
    if text in {"0", "false", "no", "tidak", "off"}:
        return False
    return default


def load_update_config(preferences=None, app_dir=None):
    """Load update configuration from defaults, optional update_config.json, and QSettings."""
    config = UpdateConfig()
    root = Path(app_dir or app_install_dir())
    cfg_file = root / "update_config.json"
    if cfg_file.is_file():
        try:
            raw = json.loads(cfg_file.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                if isinstance(raw.get("repo"), str) and raw["repo"].strip():
                    config.repo = raw["repo"].strip()
                if isinstance(raw.get("manifest_url"), str):
                    config.manifest_url = raw["manifest_url"].strip()
                if "auto_check" in raw:
                    config.auto_check = _to_bool(raw.get("auto_check"), config.auto_check)
        except Exception:
            pass

    if preferences is not None:
        repo = preferences.value("update/repo", None)
        if isinstance(repo, str) and repo.strip():
            config.repo = repo.strip()
        manifest_url = preferences.value("update/manifest_url", None)
        if isinstance(manifest_url, str):
            config.manifest_url = manifest_url.strip()
        token = preferences.value("update/token", None)
        if isinstance(token, str):
            config.token = token.strip()
        if preferences.contains("update/auto_check"):
            config.auto_check = _to_bool(preferences.value("update/auto_check"), config.auto_check)
    return config


def save_update_config(config, preferences):
    """Persist update settings into QSettings."""
    if preferences is None:
        return
    preferences.setValue("update/repo", (config.repo or DEFAULT_UPDATE_REPO).strip())
    preferences.setValue("update/manifest_url", (config.manifest_url or "").strip())
    preferences.setValue("update/token", (config.token or "").strip())
    preferences.setValue("update/auto_check", bool(config.auto_check))
    preferences.sync()


def _validate_remote_url(url):
    raw = (url or "").strip()
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise UpdateError(f"URL pembaruan tidak aman atau tidak valid (wajib HTTPS): {raw!r}")
    return raw


def _sanitize_archive_name(name, default):
    raw = (name or "").strip()
    if not raw:
        raw = default
    if "\x00" in raw or "/" in raw or "\\" in raw or ":" in raw or raw in {".", ".."}:
        raise UpdateError(f"Nama berkas paket pembaruan tidak aman: {name!r}")
    safe = Path(raw).name
    if not safe or safe in {".", ".."} or safe != raw:
        raise UpdateError(f"Nama berkas paket pembaruan tidak aman: {name!r}")
    return safe


def _http_headers(token="", url=""):
    parsed = urllib.parse.urlparse((url or "").strip())
    host = (parsed.hostname or "").lower()
    is_gh_api = host == "api.github.com"
    is_gh_asset = is_gh_api and "/releases/assets/" in (parsed.path or "")
    headers = {
        "User-Agent": f"RekapPDPB-Updater/{APP_VERSION}",
        "Accept": (
            "application/octet-stream" if is_gh_asset
            else ("application/vnd.github+json" if is_gh_api else "application/json, */*")
        ),
    }
    if token and token.strip() and parsed.scheme.lower() == "https" and host in _TRUSTED_TOKEN_HOSTS:
        headers["Authorization"] = f"Bearer {token.strip()}"
    return headers


def _http_read_bytes(url, timeout=15, token=""):
    safe_url = _validate_remote_url(url)
    req = urllib.request.Request(safe_url, headers=_http_headers(token, url=safe_url))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(MAX_METADATA_BYTES + 1)
            if len(data) > MAX_METADATA_BYTES:
                raise UpdateError("Respons metadata pembaruan melebihi batas ukuran maksimum (5 MB).")
            return data
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateError(
                "Sumber pembaruan tidak ditemukan (HTTP 404). "
                "Pastikan repositori GitHub bersifat publik atau sudah memiliki Release, "
                "atau masukkan Token GitHub / folder lokal / ZIP offline."
            ) from exc
        if exc.code in (401, 403):
            raise UpdateError(
                f"Akses ditolak oleh server (HTTP {exc.code}). "
                "Periksa Token GitHub atau batas permintaan API."
            ) from exc
        raise UpdateError(f"Gagal mengakses sumber pembaruan (HTTP {exc.code}).") from exc
    except urllib.error.URLError as exc:
        raise UpdateError(f"Tidak dapat terhubung ke server pembaruan: {exc.reason}") from exc
    except TimeoutError as exc:
        raise UpdateError("Koneksi ke server pembaruan habis waktu (timeout).") from exc
    except Exception as exc:
        raise UpdateError(f"Kesalahan jaringan saat memeriksa pembaruan: {exc}") from exc


def _http_read_json(url, timeout=15, token=""):
    raw = _http_read_bytes(url, timeout=timeout, token=token)
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise UpdateError(f"Format JSON pembaruan tidak valid: {exc}") from exc


def _parse_sha256_text(text):
    for token in (text or "").replace("\r", " ").split():
        cleaned = token.strip().lower()
        if len(cleaned) == 64 and all(ch in "0123456789abcdef" for ch in cleaned):
            return cleaned
    return ""


def _sha256_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def _extract_version_from_name(name):
    match = _VERSION_IN_NAME_RE.search(name or "")
    if not match:
        return None
    try:
        return normalize_version(match.group(1))
    except ValueError:
        return None


def _is_http_url(value):
    parsed = urllib.parse.urlparse((value or "").strip())
    return parsed.scheme.lower() in {"http", "https"}


def _resolve_manifest_asset(entry, base_location, source_kind):
    if not isinstance(entry, dict):
        return None
    url = str(entry.get("url") or entry.get("download_url") or "").strip()
    local = str(entry.get("local_path") or entry.get("path") or "").strip()
    asset_name = str(entry.get("filename") or entry.get("asset_name") or "").strip()
    sha256 = str(entry.get("sha256") or "").strip().lower()
    size_bytes = int(entry.get("size_bytes") or entry.get("size") or 0)

    if source_kind in {"manifest", "github"}:
        # Remote manifests must never direct the client to read local/UNC paths.
        local = ""
        if url and not _is_http_url(url) and "://" not in url:
            url = urllib.parse.urljoin(base_location, url)
        elif not url and asset_name:
            safe_rel = _sanitize_archive_name(asset_name, default="update.zip")
            url = urllib.parse.urljoin(base_location, safe_rel)
        url = _validate_remote_url(url)
    else:
        base_dir = Path(base_location)
        if not local:
            candidate = url or asset_name
            if candidate and not _is_http_url(candidate) and "://" not in candidate:
                local = str((base_dir / candidate).resolve())
                url = ""
        elif not Path(local).is_absolute():
            local = str((base_dir / local).resolve())

    if not asset_name:
        if local:
            asset_name = Path(local).name
        elif url:
            asset_name = Path(urllib.parse.urlparse(url).path).name
    asset_name = _sanitize_archive_name(asset_name, default="update.zip")

    return dict(
        asset_name=asset_name,
        download_url=url,
        local_path=local,
        sha256=sha256,
        size_bytes=size_bytes,
    )


def _info_from_manifest_data(data, base_location, source_kind, current_version, mode):
    if not isinstance(data, dict):
        raise UpdateError("Manifest pembaruan tidak berbentuk objek JSON.")
    raw_version = str(data.get("version") or data.get("tag") or "").strip()
    if not raw_version:
        raise UpdateError("Manifest pembaruan tidak mencantumkan nomor versi.")
    version = normalize_version(raw_version)
    tag = str(data.get("tag") or f"v{version}").strip()
    published_at = str(data.get("published_at") or data.get("released_at") or "").strip()
    notes = str(data.get("notes") or data.get("changelog") or "").strip()

    assets = data.get("assets") if isinstance(data.get("assets"), dict) else {}
    asset_key = "portable" if mode == "portable" else "source"
    entry = assets.get(asset_key) or assets.get(mode)
    if entry is None and asset_key == "source":
        entry = assets.get("unpacked")
    if entry is None:
        raise UpdateError(f"Manifest rilis {tag} belum menyediakan paket untuk mode {mode}.")

    resolved = _resolve_manifest_asset(entry, base_location, source_kind)
    if not resolved or (not resolved["download_url"] and not resolved["local_path"]):
        raise UpdateError(f"Alamat unduhan untuk mode {mode} pada manifest {tag} kosong.")

    if resolved["local_path"] and Path(resolved["local_path"]).is_file() and not resolved["size_bytes"]:
        resolved["size_bytes"] = Path(resolved["local_path"]).stat().st_size

    return UpdateInfo(
        version=version,
        tag=tag,
        published_at=published_at,
        notes=notes,
        mode=mode,
        asset_name=resolved["asset_name"],
        download_url=resolved["download_url"],
        local_path=resolved["local_path"],
        sha256=resolved["sha256"],
        size_bytes=resolved["size_bytes"],
        source_kind=source_kind,
        is_newer=is_newer_version(version, current_version),
    )


def _scan_local_folder_for_update(folder, current_version, mode):
    prefix = "PDPB_Bawaslu_Portable_" if mode == "portable" else "PDPB_Bawaslu_Source_"
    candidates = []
    for path in folder.glob(f"{prefix}*.zip"):
        ver = _extract_version_from_name(path.name)
        if ver:
            candidates.append((parse_version(ver), ver, path))
    if not candidates:
        raise UpdateError(
            f"Tidak ditemukan berkas {prefix}v*.zip maupun latest.json di folder:\n{folder}"
        )
    candidates.sort(key=lambda item: item[0], reverse=True)
    _, version, chosen = candidates[0]
    sha_file = chosen.with_suffix(".sha256")
    sha256 = _parse_sha256_text(sha_file.read_text(encoding="utf-8", errors="ignore")) if sha_file.is_file() else ""
    return UpdateInfo(
        version=version,
        tag=f"v{version}",
        published_at=datetime.fromtimestamp(chosen.stat().st_mtime).isoformat(timespec="seconds"),
        notes="",
        mode=mode,
        asset_name=chosen.name,
        download_url="",
        local_path=str(chosen.resolve()),
        sha256=sha256,
        size_bytes=chosen.stat().st_size,
        source_kind="folder",
        is_newer=is_newer_version(version, current_version),
    )


def _check_manifest_location(location, current_version, mode, timeout=15, token=""):
    target = location.strip()
    parsed = urllib.parse.urlparse(target)
    if "://" in target or parsed.scheme.lower() in {"http", "https", "file", "ftp"}:
        _validate_remote_url(target)
        data = _http_read_json(target, timeout=timeout, token=token)
        info = _info_from_manifest_data(data, target, "manifest", current_version, mode)
        return UpdateCheckResult(
            current_version=normalize_version(current_version),
            mode=mode,
            update_available=info.is_newer,
            info=info,
            checked_at=datetime.now().isoformat(timespec="seconds"),
            source_label=target,
        )

    local = Path(target).expanduser()
    if local.is_dir():
        manifest_file = local / "latest.json"
        if manifest_file.is_file():
            data = json.loads(manifest_file.read_text(encoding="utf-8"))
            info = _info_from_manifest_data(data, str(local.resolve()), "folder", current_version, mode)
        else:
            info = _scan_local_folder_for_update(local, current_version, mode)
        return UpdateCheckResult(
            current_version=normalize_version(current_version),
            mode=mode,
            update_available=info.is_newer,
            info=info,
            checked_at=datetime.now().isoformat(timespec="seconds"),
            source_label=str(local),
        )

    if local.is_file():
        data = json.loads(local.read_text(encoding="utf-8"))
        info = _info_from_manifest_data(data, str(local.parent.resolve()), "folder", current_version, mode)
        return UpdateCheckResult(
            current_version=normalize_version(current_version),
            mode=mode,
            update_available=info.is_newer,
            info=info,
            checked_at=datetime.now().isoformat(timespec="seconds"),
            source_label=str(local),
        )

    raise UpdateError(f"Lokasi manifest atau folder pembaruan tidak ditemukan:\n{target}")


def _pick_github_zip_asset(assets, mode):
    zips = [a for a in assets if str(a.get("name", "")).lower().endswith(".zip")]
    if mode == "portable":
        preferred = [a for a in zips if "portable" in a.get("name", "").lower()]
    else:
        preferred = [a for a in zips if "source" in a.get("name", "").lower() or "unpacked" in a.get("name", "").lower()]
    if preferred:
        return preferred[0]
    if mode == "portable" and len(zips) == 1 and "source" not in zips[0].get("name", "").lower():
        return zips[0]
    return None


def _check_github_release(config, current_version, mode, timeout=15):
    repo = (config.repo or "").strip().strip("/")
    if "/" not in repo:
        raise UpdateError(f"Format repositori GitHub harus 'pemilik/repo', bukan {repo!r}.")

    # Prefer rate-limit-free direct download of latest.json on public repos before hitting api.github.com.
    if not (config.token and config.token.strip()):
        direct_url = f"https://github.com/{repo}/releases/latest/download/latest.json"
        try:
            manifest_data = _http_read_json(direct_url, timeout=timeout)
            info = _info_from_manifest_data(manifest_data, direct_url, "github", current_version, mode)
            return UpdateCheckResult(
                current_version=normalize_version(current_version),
                mode=mode,
                update_available=info.is_newer,
                info=info,
                checked_at=datetime.now().isoformat(timespec="seconds"),
                source_label=f"GitHub: {repo}",
            )
        except UpdateError:
            pass

    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    release = _http_read_json(api_url, timeout=timeout, token=config.token)
    if not isinstance(release, dict):
        raise UpdateError("Respons GitHub Releases tidak valid.")

    tag = str(release.get("tag_name") or "").strip()
    assets = release.get("assets") or []
    published_at = str(release.get("published_at") or "").strip()
    notes = str(release.get("body") or "").strip()

    latest_asset = next((a for a in assets if str(a.get("name", "")).lower() == "latest.json"), None)
    latest_asset_url = (
        (latest_asset.get("url") if (config.token and config.token.strip() and latest_asset.get("url")) else latest_asset.get("browser_download_url"))
        if latest_asset else None
    )
    if latest_asset and latest_asset_url:
        try:
            manifest_data = _http_read_json(latest_asset_url, timeout=timeout, token=config.token)
            info = _info_from_manifest_data(
                manifest_data,
                latest_asset_url,
                "github",
                current_version,
                mode,
            )
            if not info.notes and notes:
                info.notes = notes
            if not info.published_at and published_at:
                info.published_at = published_at
            # Prefer matching GitHub asset download_url if present so private repo API/token auth works consistently.
            matched_asset = next((a for a in assets if a.get("name") == info.asset_name), None)
            if matched_asset:
                if config.token and matched_asset.get("url"):
                    info.download_url = matched_asset["url"]
                elif matched_asset.get("browser_download_url"):
                    info.download_url = matched_asset["browser_download_url"]
                info.size_bytes = int(matched_asset.get("size") or info.size_bytes)
            return UpdateCheckResult(
                current_version=normalize_version(current_version),
                mode=mode,
                update_available=info.is_newer,
                info=info,
                checked_at=datetime.now().isoformat(timespec="seconds"),
                source_label=f"GitHub: {repo}",
            )
        except UpdateError:
            pass

    version = _extract_version_from_name(tag)
    if not version:
        raise UpdateError(f"Tag rilis GitHub {tag!r} tidak mengikuti format SemVer (vX.Y.Z).")

    chosen = _pick_github_zip_asset(assets, mode)
    if not chosen:
        raise UpdateError(
            f"Rilis {tag} pada {repo} tidak memiliki arsip ZIP untuk mode {mode}."
        )
    asset_name = str(chosen.get("name") or "")
    download_url = str(
        chosen.get("url") if (config.token and chosen.get("url")) else (chosen.get("browser_download_url") or "")
    )
    if not download_url:
        raise UpdateError(f"Aset {asset_name} pada rilis {tag} tidak memiliki URL unduhan.")

    sha256 = ""
    expected_sha_name = Path(asset_name).with_suffix(".sha256").name.lower()
    sha_asset = next(
        (a for a in assets if str(a.get("name", "")).lower() in {expected_sha_name, f"{asset_name.lower()}.sha256"}),
        None,
    )
    if not sha_asset:
        raise UpdateError(f"Rilis {tag} tidak menyertakan berkas verifikasi SHA-256 untuk {asset_name}.")
    sha_url = sha_asset.get("url") if (config.token and sha_asset.get("url")) else sha_asset.get("browser_download_url")
    if not sha_url:
        raise UpdateError(f"Berkas SHA-256 untuk {asset_name} tidak memiliki URL unduhan.")
    safe_sha_url = _validate_remote_url(sha_url)
    sha_headers = _http_headers(config.token, url=safe_sha_url)
    if safe_sha_url == sha_asset.get("url"):
        sha_headers["Accept"] = "application/octet-stream"
    req = urllib.request.Request(safe_sha_url, headers=sha_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_sha = resp.read(MAX_METADATA_BYTES + 1)
            if len(raw_sha) > MAX_METADATA_BYTES:
                raise UpdateError("Berkas verifikasi SHA-256 terlalu besar.")
            sha256 = _parse_sha256_text(raw_sha.decode("utf-8", errors="ignore"))
    except UpdateError:
        raise
    except Exception as exc:
        raise UpdateError(f"Gagal mengunduh berkas verifikasi SHA-256 untuk {asset_name}: {exc}") from exc
    if not _SHA256_RE.fullmatch(sha256):
        raise UpdateError(f"Format SHA-256 untuk {asset_name} tidak valid.")

    info = UpdateInfo(
        version=version,
        tag=tag or f"v{version}",
        published_at=published_at,
        notes=notes,
        mode=mode,
        asset_name=asset_name,
        download_url=download_url,
        local_path="",
        sha256=sha256,
        size_bytes=int(chosen.get("size") or 0),
        source_kind="github",
        is_newer=is_newer_version(version, current_version),
    )
    return UpdateCheckResult(
        current_version=normalize_version(current_version),
        mode=mode,
        update_available=info.is_newer,
        info=info,
        checked_at=datetime.now().isoformat(timespec="seconds"),
        source_label=f"GitHub: {repo}",
    )


def check_for_updates(config=None, current_version=APP_VERSION, mode=None, timeout=15):
    """Discover whether a newer release is available for the current installation mode."""
    cfg = config or UpdateConfig()
    active_mode = mode or detect_install_mode()
    if cfg.manifest_url and cfg.manifest_url.strip():
        return _check_manifest_location(
            cfg.manifest_url,
            current_version=current_version,
            mode=active_mode,
            timeout=timeout,
            token=cfg.token,
        )
    return _check_github_release(
        cfg,
        current_version=current_version,
        mode=active_mode,
        timeout=timeout,
    )


def _strip_common_zip_prefix(names):
    normalized = [n.replace("\\", "/").strip("/") for n in names if n and not n.endswith("/")]
    if not normalized:
        return []
    first_parts = {item.split("/", 1)[0] for item in normalized if "/" in item}
    if len(first_parts) == 1 and all("/" in item for item in normalized):
        prefix = next(iter(first_parts)) + "/"
        return [item[len(prefix):] for item in normalized]
    return normalized


def _validate_zip_members(archive, target_dir):
    root = Path(target_dir).resolve()
    members = archive.infolist()
    if len(members) > MAX_ZIP_MEMBERS:
        raise UpdateError(f"Arsip pembaruan memiliki terlalu banyak berkas ({len(members)} > {MAX_ZIP_MEMBERS}).")
    seen_names = set()
    total_size = 0
    for member in members:
        rel = member.filename.replace("\\", "/")
        if rel.startswith("/") or (len(rel) >= 2 and rel[1] == ":"):
            raise UpdateError(f"Arsip pembaruan mengandung jalur absolut tidak aman: {member.filename}")
        norm_rel = rel.rstrip("/")
        if norm_rel in seen_names:
            raise UpdateError(f"Arsip pembaruan mengandung entri duplikat: {member.filename}")
        seen_names.add(norm_rel)
        total_size += max(0, int(member.file_size or 0))
        if total_size > MAX_EXTRACT_BYTES:
            raise UpdateError("Ukuran total ekstrak arsip pembaruan melebihi batas maksimum.")
        dest = (root / rel).resolve()
        if dest != root and not dest.is_relative_to(root):
            raise UpdateError(f"Arsip pembaruan mengandung jalur traversal tidak aman: {member.filename}")


def inspect_local_zip(zip_path, current_version=APP_VERSION, mode=None):
    """Inspect a local ZIP package, verify mode compatibility, and extract version metadata."""
    archive_path = Path(zip_path).resolve()
    if not archive_path.is_file():
        raise UpdateError(f"Berkas ZIP tidak ditemukan:\n{archive_path}")

    active_mode = mode or detect_install_mode()
    try:
        with zipfile.ZipFile(archive_path) as archive:
            _validate_zip_members(archive, archive_path.parent / "__zip_check__")
            all_names = [m.filename for m in archive.infolist() if not m.is_dir()]
            rel_names = _strip_common_zip_prefix(all_names)
            rel_set = set(rel_names)
            has_pyside_portable = "PDPB_Bawaslu.exe" in rel_set and any(n.startswith("_internal/") for n in rel_names)
            has_tauri_portable = "rekap-pdpb.exe" in rel_set and (
                "pdpb-sidecar.exe" in rel_set
                or "sidecar/pdpb-sidecar.exe" in rel_set
                or any(n.startswith("_internal/") for n in rel_names)
            )
            has_portable = has_pyside_portable or has_tauri_portable
            has_unpacked = (
                ("Aplikasi_PDPB_PySide6.py" in rel_set or "pdpb_sidecar.py" in rel_set)
                and "app_version.py" in rel_set
            )

            if has_portable and not has_unpacked:
                zip_mode = "portable"
            elif has_unpacked and not has_portable:
                zip_mode = "unpacked"
            elif has_portable:
                zip_mode = "portable"
            else:
                raise UpdateError(
                    "Isi berkas ZIP tidak dikenali sebagai paket pembaruan Rekap PDPB Bawaslu "
                    "(tidak ditemukan berkas aplikasi portable maupun sumber aplikasi)."
                )

            if zip_mode != active_mode:
                raise UpdateError(
                    f"Paket ZIP ini untuk mode '{zip_mode}', sedangkan aplikasi yang berjalan adalah mode '{active_mode}'."
                )

            version = None
            published_at = datetime.fromtimestamp(archive_path.stat().st_mtime).isoformat(timespec="seconds")
            notes = ""

            # 1) Embedded manifest.json
            manifest_member = next(
                (m for m in all_names if m.replace("\\", "/").strip("/").split("/")[-1] == "manifest.json"
                 and len(_strip_common_zip_prefix([m])[0].split("/")) <= 2),
                None,
            )
            for m in all_names:
                stripped = m.replace("\\", "/").strip("/")
                parts = stripped.split("/")
                if stripped == "manifest.json" or (len(parts) == 2 and parts[1] == "manifest.json"):
                    manifest_member = m
                    break
            if manifest_member:
                try:
                    meta = json.loads(archive.read(manifest_member).decode("utf-8"))
                    cand = meta.get("version") or meta.get("release_tag")
                    if cand:
                        version = normalize_version(str(cand))
                    if meta.get("created_at"):
                        published_at = str(meta["created_at"])
                except Exception:
                    pass

            # 2) Embedded app_version.py
            if not version:
                ver_member = next(
                    (m for m in all_names if m.replace("\\", "/").strip("/") in {"app_version.py"}
                     or (len(m.replace("\\", "/").strip("/").split("/")) == 2
                         and m.replace("\\", "/").strip("/").split("/")[1] == "app_version.py")),
                    None,
                )
                if ver_member:
                    try:
                        text = archive.read(ver_member).decode("utf-8", errors="ignore")
                        m_ver = _APP_VERSION_ASSIGN_RE.search(text)
                        if m_ver:
                            version = normalize_version(m_ver.group(1))
                    except Exception:
                        pass

            # 3) Fallback to filename
            if not version:
                version = _extract_version_from_name(archive_path.name)
            if not version:
                raise UpdateError(
                    f"Tidak dapat menentukan nomor versi dari arsip {archive_path.name}."
                )
    except zipfile.BadZipFile as exc:
        raise UpdateError(f"Berkas ZIP rusak atau tidak valid: {exc}") from exc

    sha_file = archive_path.with_suffix(".sha256")
    if not sha_file.is_file():
        alt = Path(str(archive_path) + ".sha256")
        sha_file = alt if alt.is_file() else sha_file
    sha256 = _parse_sha256_text(sha_file.read_text(encoding="utf-8", errors="ignore")) if sha_file.is_file() else ""

    return UpdateInfo(
        version=version,
        tag=f"v{version}",
        published_at=published_at,
        notes=notes,
        mode=active_mode,
        asset_name=archive_path.name,
        download_url="",
        local_path=str(archive_path),
        sha256=sha256,
        size_bytes=archive_path.stat().st_size,
        source_kind="local_zip",
        is_newer=is_newer_version(version, current_version),
    )


def _download_file(url, destination, progress_cb=None, cancel_event=None, token="", timeout=60):
    safe_url = _validate_remote_url(url)
    headers = _http_headers(token, url=safe_url)
    parsed = urllib.parse.urlparse(safe_url)
    if (parsed.hostname or "").lower() == "api.github.com" and "/releases/assets/" in parsed.path:
        headers["Accept"] = "application/octet-stream"
    req = urllib.request.Request(safe_url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            if total > MAX_DOWNLOAD_BYTES:
                raise UpdateError("Ukuran paket pembaruan melebihi batas unduhan maksimum (512 MB).")
            done = 0
            with Path(destination).open("wb") as out:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        raise UpdateError("Pengunduhan dibatalkan oleh pengguna.")
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    done += len(chunk)
                    if done > MAX_DOWNLOAD_BYTES:
                        raise UpdateError("Ukuran unduhan paket pembaruan melebihi batas maksimum (512 MB).")
                    out.write(chunk)
                    if progress_cb:
                        progress_cb("download", done, total)
    except UpdateError:
        raise
    except urllib.error.HTTPError as exc:
        raise UpdateError(f"Gagal mengunduh paket pembaruan (HTTP {exc.code}).") from exc
    except Exception as exc:
        raise UpdateError(f"Gagal mengunduh paket pembaruan: {exc}") from exc


def _unwrap_payload_dir(extracted_dir):
    entries = [p for p in extracted_dir.iterdir() if p.name != "__MACOSX"]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0]
    return extracted_dir


def _validate_payload(payload_dir, mode):
    if mode == "portable":
        has_pyside = (payload_dir / "PDPB_Bawaslu.exe").is_file() and (payload_dir / "_internal").is_dir()
        has_tauri = (payload_dir / "rekap-pdpb.exe").is_file() and (
            (payload_dir / "pdpb-sidecar.exe").is_file()
            or (payload_dir / "sidecar" / "pdpb-sidecar.exe").is_file()
            or (payload_dir / "_internal").is_dir()
        )
        if not (has_pyside or has_tauri):
            raise UpdateError(
                "Paket pembaruan portable tidak lengkap (berkas utama atau folder pendukung tidak ditemukan)."
            )
    else:
        has_entry = (payload_dir / "Aplikasi_PDPB_PySide6.py").is_file() or (payload_dir / "pdpb_sidecar.py").is_file()
        if not has_entry or not (payload_dir / "app_version.py").is_file():
            raise UpdateError(
                "Paket pembaruan unpacked tidak lengkap (berkas utama atau app_version.py tidak ditemukan)."
            )


def stage_update(info, staging_root=None, progress_cb=None, cancel_event=None, token=""):
    """Download/copy, SHA-256 verify, extract, and validate an update package."""
    root = Path(staging_root or updater_staging_root()).resolve()
    root.mkdir(parents=True, exist_ok=True)
    run_dir = (root / f"stage_{info.version}_{int(time.time())}").resolve()
    run_dir.mkdir(parents=True, exist_ok=True)

    archive_name = _sanitize_archive_name(info.asset_name, default=f"update_{info.version}.zip")
    archive_path = (run_dir / archive_name).resolve()
    if not archive_path.is_relative_to(run_dir):
        raise UpdateError(f"Nama berkas paket pembaruan tidak aman: {info.asset_name!r}")

    remote_source = info.source_kind in {"github", "manifest"}
    expected_sha = (info.sha256 or "").strip().lower()
    if remote_source and not _SHA256_RE.fullmatch(expected_sha):
        raise UpdateError("Manifest pembaruan daring wajib menyertakan hash SHA-256 yang valid (64 karakter hex).")

    try:
        if info.local_path and not remote_source:
            src = Path(info.local_path)
            if not src.is_file():
                raise UpdateError(f"Berkas paket lokal tidak ditemukan:\n{src}")
            if progress_cb:
                progress_cb("copy", 0, src.stat().st_size)
            shutil.copy2(src, archive_path)
            if progress_cb:
                sz = archive_path.stat().st_size
                progress_cb("copy", sz, sz)
        elif info.download_url:
            _download_file(
                info.download_url,
                archive_path,
                progress_cb=progress_cb,
                cancel_event=cancel_event,
                token=token,
            )
        else:
            raise UpdateError("Sumber berkas pembaruan tidak memiliki jalur lokal maupun URL unduhan.")

        if cancel_event is not None and cancel_event.is_set():
            raise UpdateError("Pembaruan dibatalkan.")

        if expected_sha:
            if progress_cb:
                progress_cb("verify", 0, 1)
            actual_sha = _sha256_file(archive_path)
            if actual_sha != expected_sha:
                raise UpdateError(
                    "Verifikasi integritas SHA-256 gagal! Berkas mungkin rusak atau berubah saat diunduh.\n"
                    f"Diharapkan: {expected_sha}\nAktual:     {actual_sha}"
                )
            if progress_cb:
                progress_cb("verify", 1, 1)

        extract_dir = run_dir / "extracted"
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive_path) as archive:
            _validate_zip_members(archive, extract_dir)
            members = archive.infolist()
            total_members = max(1, len(members))
            for idx, member in enumerate(members, start=1):
                if cancel_event is not None and cancel_event.is_set():
                    raise UpdateError("Pembaruan dibatalkan saat mengekstrak arsip.")
                archive.extract(member, extract_dir)
                if progress_cb and (idx == total_members or idx % 25 == 0):
                    progress_cb("extract", idx, total_members)

        payload_dir = _unwrap_payload_dir(extract_dir)
        _validate_payload(payload_dir, info.mode)
        return StagedUpdate(payload_dir=payload_dir, staging_dir=run_dir, info=info, mode=info.mode)
    except Exception:
        shutil.rmtree(run_dir, ignore_errors=True)
        raise


def _protected_names_for_mode(mode):
    return PORTABLE_PROTECTED_NAMES if mode == "portable" else UNPACKED_PROTECTED_NAMES


_PS_SWAP_SCRIPT = r'''param([Parameter(Mandatory=$true)][string]$PlanPath)
$ErrorActionPreference = 'Stop'
$plan = Get-Content -LiteralPath $PlanPath -Raw -Encoding UTF8 | ConvertFrom-Json
$logPath = [string]$plan.log_path
$resultPath = [string]$plan.result_path

function Write-UpdateLog([string]$msg) {
    try {
        $line = ("[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg)
        $logDir = Split-Path -Parent $logPath
        if ($logDir -and -not (Test-Path -LiteralPath $logDir)) {
            [System.IO.Directory]::CreateDirectory($logDir) | Out-Null
        }
        Add-Content -LiteralPath $logPath -Value $line -Encoding UTF8
    } catch {}
}

function Write-ResultJson([hashtable]$obj) {
    try {
        $resDir = Split-Path -Parent $resultPath
        if ($resDir -and -not (Test-Path -LiteralPath $resDir)) {
            [System.IO.Directory]::CreateDirectory($resDir) | Out-Null
        }
        $json = $obj | ConvertTo-Json -Depth 5
        [System.IO.File]::WriteAllText($resultPath, $json, [System.Text.UTF8Encoding]::new($false))
    } catch {}
}

function Start-RelaunchProcess([string]$exe, $argsList, [string]$workDir) {
    if (-not $exe) { return }
    if ($argsList -and @($argsList).Count -gt 0) {
        $quotedArgs = @($argsList | ForEach-Object { '"' + (([string]$_) -replace '"', '\"') + '"' }) -join ' '
        Start-Process -FilePath $exe -ArgumentList $quotedArgs -WorkingDirectory $workDir
    } else {
        Start-Process -FilePath $exe -WorkingDirectory $workDir
    }
}

function Is-ProtectedItem([string]$name, $protectedNames, $protectedExts) {
    $lower = $name.ToLowerInvariant()
    if ($protectedNames -contains $lower) { return $true }
    if ($lower.StartsWith('.update_backup_')) { return $true }
    if ($lower.StartsWith('.update_broken_')) { return $true }
    $ext = [System.IO.Path]::GetExtension($lower)
    if ($ext -and ($protectedExts -contains $ext)) { return $true }
    return $false
}

$appDir = [string]$plan.app_dir
$payloadDir = [string]$plan.payload_dir
$stagingDir = [string]$plan.staging_dir
$backupDir = Join-Path $appDir ('.update_backup_' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
$protectedNames = @($plan.protected_names | ForEach-Object { ([string]$_).ToLowerInvariant() })
$protectedExts = @($plan.protected_extensions | ForEach-Object { ([string]$_).ToLowerInvariant() })
$placedItems = New-Object System.Collections.Generic.List[string]
$backedUpItems = New-Object System.Collections.Generic.List[string]

Write-UpdateLog ("Memulai pembaruan {0} -> {1} (mode={2}) pada {3}" -f $plan.from_version, $plan.to_version, $plan.mode, $appDir)

$entryCheck = Join-Path $appDir ([string]$plan.entry_check)

try {
    if ([int]$plan.parent_pid -gt 0) {
        $parentExited = $false
        for ($i = 0; $i -lt 60; $i++) {
            $proc = Get-Process -Id ([int]$plan.parent_pid) -ErrorAction SilentlyContinue
            if (-not $proc) {
                $parentExited = $true
                break
            }
            Start-Sleep -Milliseconds 500
        }
        if (-not $parentExited) {
            throw ("Proses aplikasi utama (PID {0}) masih berjalan setelah 30 detik." -f $plan.parent_pid)
        }
    }

    if (($plan.mode -eq 'portable') -and (Test-Path -LiteralPath $entryCheck)) {
        $unlocked = $false
        for ($i = 0; $i -lt 20; $i++) {
            try {
                $fs = [System.IO.File]::Open($entryCheck, [System.IO.FileMode]::Open, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
                $fs.Close()
                $unlocked = $true
                break
            } catch {
                Start-Sleep -Milliseconds 500
            }
        }
        if (-not $unlocked) {
            throw ("Berkas utama masih terkunci oleh proses lain: {0}" -f $entryCheck)
        }
    }

    [System.IO.Directory]::CreateDirectory($backupDir) | Out-Null
    $payloadChildren = @(Get-ChildItem -LiteralPath $payloadDir -Force)
    $payloadNames = @{}
    foreach ($child in $payloadChildren) {
        if (-not (Is-ProtectedItem $child.Name $protectedNames $protectedExts)) {
            $payloadNames[$child.Name.ToLowerInvariant()] = $true
        }
    }
    $portableCoreNames = @('pdpb_bawaslu.exe', 'rekap-pdpb.exe', 'pdpb-sidecar.exe', 'sidecar', '_internal', 'licenses', 'manifest.json', 'baca_dulu.txt', 'changelog.md')

    foreach ($existing in @(Get-ChildItem -LiteralPath $appDir -Force)) {
        if (Is-ProtectedItem $existing.Name $protectedNames $protectedExts) {
            continue
        }
        $key = $existing.Name.ToLowerInvariant()
        $shouldReplace = $payloadNames.ContainsKey($key)
        if (-not $shouldReplace -and $plan.mode -eq 'portable' -and ($portableCoreNames -contains $key)) {
            $shouldReplace = $true
        }
        if ($shouldReplace) {
            $destBackup = Join-Path $backupDir $existing.Name
            Move-Item -LiteralPath $existing.FullName -Destination $destBackup -Force
            $backedUpItems.Add($existing.Name)
        }
    }
    Write-UpdateLog ("Cadangan dibuat untuk {0} item di {1}" -f $backedUpItems.Count, $backupDir)

    foreach ($item in $payloadChildren) {
        if (Is-ProtectedItem $item.Name $protectedNames $protectedExts) {
            Write-UpdateLog ("Melewati item terlindungi pada payload: {0}" -f $item.Name)
            continue
        }
        $destPath = Join-Path $appDir $item.Name
        $placedItems.Add($item.Name)
        if ($item.PSIsContainer) {
            Copy-Item -LiteralPath $item.FullName -Destination $destPath -Recurse -Force
        } else {
            Copy-Item -LiteralPath $item.FullName -Destination $destPath -Force
        }
    }

    if (-not (Test-Path -LiteralPath $entryCheck)) {
        throw ("Berkas utama tidak ditemukan setelah penyalinan: {0}" -f $entryCheck)
    }

    Write-UpdateLog ("Pembaruan berhasil. Item terpasang: {0}" -f $placedItems.Count)
    Write-ResultJson @{
        status = 'success'
        from_version = [string]$plan.from_version
        to_version = [string]$plan.to_version
        mode = [string]$plan.mode
        updated_at = (Get-Date -Format 'o')
        log_path = $logPath
    }

    try { Remove-Item -LiteralPath $backupDir -Recurse -Force -ErrorAction SilentlyContinue } catch {}
    if ($stagingDir -and (Test-Path -LiteralPath $stagingDir)) {
        try { Remove-Item -LiteralPath $stagingDir -Recurse -Force -ErrorAction SilentlyContinue } catch {}
    }

    if ($plan.relaunch_exe) {
        $workDir = if ($plan.relaunch_cwd) { [string]$plan.relaunch_cwd } else { $appDir }
        Start-RelaunchProcess ([string]$plan.relaunch_exe) $plan.relaunch_args $workDir
    }
    exit 0
}
catch {
    $errMsg = $_.Exception.Message
    Write-UpdateLog ("GAGAL: {0}. Melakukan rollback..." -f $errMsg)
    foreach ($name in $placedItems) {
        $target = Join-Path $appDir $name
        if (Test-Path -LiteralPath $target) {
            try { Remove-Item -LiteralPath $target -Recurse -Force -ErrorAction SilentlyContinue } catch {}
        }
    }
    foreach ($name in $backedUpItems) {
        $src = Join-Path $backupDir $name
        $dst = Join-Path $appDir $name
        if (Test-Path -LiteralPath $src) {
            try {
                if (Test-Path -LiteralPath $dst) {
                    $brokenName = $name + '.update_broken_' + (Get-Date -Format 'yyyyMMddHHmmss')
                    Move-Item -LiteralPath $dst -Destination (Join-Path $appDir $brokenName) -Force
                }
                Move-Item -LiteralPath $src -Destination $dst -Force
            } catch {
                Write-UpdateLog ("PERINGATAN rollback item {0}: {1}" -f $name, $_.Exception.Message)
            }
        }
    }
    Write-ResultJson @{
        status = 'failed'
        from_version = [string]$plan.from_version
        to_version = [string]$plan.to_version
        mode = [string]$plan.mode
        error = $errMsg
        updated_at = (Get-Date -Format 'o')
        log_path = $logPath
    }
    if ($plan.relaunch_exe) {
        try {
            $workDir = if ($plan.relaunch_cwd) { [string]$plan.relaunch_cwd } else { $appDir }
            Start-RelaunchProcess ([string]$plan.relaunch_exe) $plan.relaunch_args $workDir
        } catch {}
    }
    exit 1
}
'''


def _relaunch_command(app_dir, mode, entry_exe=None):
    if mode == "portable":
        exe_name = entry_exe or "PDPB_Bawaslu.exe"
        return str(Path(app_dir) / exe_name), []
    if entry_exe:
        return str(entry_exe), []
    py = Path(sys.executable)
    pythonw = py.with_name("pythonw.exe")
    exe = str(pythonw if pythonw.is_file() else py)
    return exe, [str(Path(app_dir) / "Aplikasi_PDPB_PySide6.py")]


def launch_update_helper(
    staged,
    app_dir=None,
    state_dir=None,
    current_version=APP_VERSION,
    parent_pid=None,
    relaunch=True,
    wait_for_completion=False,
    entry_exe=None,
):
    """Write an out-of-directory PowerShell swap plan and execute it."""
    target_dir = Path(app_dir or app_install_dir()).resolve()
    state = Path(state_dir or updater_state_dir()).resolve()
    state.mkdir(parents=True, exist_ok=True)

    helper_dir = Path(tempfile.mkdtemp(prefix=f"pdpb_updater_{os.getpid()}_"))
    plan_path = helper_dir / "plan.json"
    script_path = helper_dir / "apply_update.ps1"
    result_path = state / "last_update_result.json"
    log_path = state / "updater.log"

    payload_root = Path(staged.payload_dir).resolve()
    if staged.mode == "portable":
        if entry_exe:
            portable_entry = Path(entry_exe).name
        elif (payload_root / "rekap-pdpb.exe").is_file() and not (payload_root / "PDPB_Bawaslu.exe").is_file():
            portable_entry = "rekap-pdpb.exe"
        else:
            portable_entry = "PDPB_Bawaslu.exe"
        entry_check = portable_entry
        relaunch_target = portable_entry
    else:
        entry_check = "Aplikasi_PDPB_PySide6.py" if (payload_root / "Aplikasi_PDPB_PySide6.py").is_file() else "app_version.py"
        relaunch_target = entry_exe

    if relaunch:
        relaunch_exe, relaunch_args = _relaunch_command(target_dir, staged.mode, entry_exe=relaunch_target)
    else:
        relaunch_exe, relaunch_args = "", []

    plan = {
        "mode": staged.mode,
        "app_dir": str(target_dir),
        "payload_dir": str(payload_root),
        "staging_dir": str(Path(staged.staging_dir).resolve()),
        "from_version": normalize_version(current_version),
        "to_version": normalize_version(staged.info.version),
        "parent_pid": int(os.getpid() if parent_pid is None else parent_pid),
        "entry_check": entry_check,
        "protected_names": sorted(_protected_names_for_mode(staged.mode)),
        "protected_extensions": sorted(USER_DATA_EXTENSIONS),
        "result_path": str(result_path),
        "log_path": str(log_path),
        "relaunch_exe": relaunch_exe,
        "relaunch_args": relaunch_args,
        "relaunch_cwd": str(target_dir),
    }

    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    script_path.write_text(_PS_SWAP_SCRIPT, encoding="utf-8")

    cmd = [
        "powershell.exe",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-WindowStyle",
        "Hidden",
        "-File",
        str(script_path),
        "-PlanPath",
        str(plan_path),
    ]
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if wait_for_completion:
        completed = subprocess.run(
            cmd,
            cwd=tempfile.gettempdir(),
            capture_output=True,
            text=True,
            creationflags=creationflags,
            timeout=120,
        )
        return completed
    return subprocess.Popen(
        cmd,
        cwd=tempfile.gettempdir(),
        creationflags=creationflags,
        close_fds=True,
    )


def consume_last_update_result(state_dir=None):
    """Read and remove last_update_result.json if present."""
    state = Path(state_dir or updater_state_dir())
    result_file = state / "last_update_result.json"
    if not result_file.is_file():
        return None
    try:
        data = json.loads(result_file.read_text(encoding="utf-8"))
    except Exception:
        data = None
    try:
        result_file.unlink()
    except OSError:
        pass
    return data if isinstance(data, dict) else None


def cleanup_old_update_artifacts(app_dir=None, state_dir=None):
    """Best-effort cleanup of leftover backup or staging folders after a successful start."""
    target = Path(app_dir or app_install_dir())
    for item in target.glob(".update_backup_*"):
        if item.is_dir():
            shutil.rmtree(item, ignore_errors=True)
    staging = updater_staging_root() if state_dir is None else (Path(state_dir) / "staging")
    if staging.is_dir():
        for item in staging.glob("stage_*"):
            if item.is_dir():
                shutil.rmtree(item, ignore_errors=True)
