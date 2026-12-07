"""1-command version bump, changelog update, portable/source build, and GitHub Release script."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app_version import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_UPDATE_REPO,
    bump_version,
    normalize_version,
)

SOURCE_TOP_FOLDER = "PDPB_Bawaslu_Source"
EXCLUDED_DIRS = {
    ".git",
    "__pycache__",
    "build",
    "dist",
    "audit",
    "data",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "target",
    "SAMPAH",
    "dokumen",
    "humanizer_copywriting",
    ".vscode",
    ".idea",
}
EXCLUDED_EXTENSIONS = {
    ".mhtml",
    ".html",
    ".htm",
    ".xlsx",
    ".xls",
    ".csv",
    ".pdf",
    ".docx",
    ".pdpb",
    ".log",
    ".pyc",
    ".pyo",
    ".tmp",
}
EXCLUDED_DIRS_LOWER = {d.lower() for d in EXCLUDED_DIRS}
SOURCE_INCLUDE_DIRS = {"fonts", "report_assets", "packaging", "tests", "tauri-app"}
SOURCE_INCLUDE_ROOT_FILES = {
    "requirements.txt",
    "requirements-build.txt",
    "CHANGELOG.md",
    "README.md",
    "PDPB_Portable.spec",
    "PDPB_Sidecar.spec",
}


def sha256_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def update_app_version_file(new_version, release_date, version_file=None):
    """Update APP_VERSION and RELEASE_DATE inside app_version.py."""
    target = Path(version_file or (ROOT / "app_version.py"))
    canonical = normalize_version(new_version)
    text = target.read_text(encoding="utf-8")
    text, count_ver = re.subn(
        r'(?m)^APP_VERSION\s*=\s*"[^"]+"',
        f'APP_VERSION = "{canonical}"',
        text,
        count=1,
    )
    text, count_date = re.subn(
        r'(?m)^RELEASE_DATE\s*=\s*"[^"]+"',
        f'RELEASE_DATE = "{release_date}"',
        text,
        count=1,
    )
    if count_ver != 1 or count_date != 1:
        raise RuntimeError(f"Gagal memperbarui APP_VERSION / RELEASE_DATE pada {target}")
    target.write_text(text, encoding="utf-8")

    if version_file is None:
        _sync_tauri_versions(canonical)
    return canonical


def _sync_tauri_versions(canonical):
    """Keep Tauri frontend/Rust manifests aligned with app_version.py on real bumps."""
    pkg_json = ROOT / "tauri-app" / "package.json"
    if pkg_json.is_file():
        data = json.loads(pkg_json.read_text(encoding="utf-8"))
        data["version"] = canonical
        pkg_json.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    tauri_conf = ROOT / "tauri-app" / "src-tauri" / "tauri.conf.json"
    if tauri_conf.is_file():
        conf = json.loads(tauri_conf.read_text(encoding="utf-8"))
        conf["version"] = canonical
        tauri_conf.write_text(json.dumps(conf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    cargo_toml = ROOT / "tauri-app" / "src-tauri" / "Cargo.toml"
    if cargo_toml.is_file():
        cargo_txt = cargo_toml.read_text(encoding="utf-8")
        cargo_txt, _ = re.subn(
            r'(?m)^version\s*=\s*"[^"]+"',
            f'version = "{canonical}"',
            cargo_txt,
            count=1,
        )
        cargo_toml.write_text(cargo_txt, encoding="utf-8")


def update_changelog(new_version, release_date, notes=None, category="Ditambahkan", changelog_path=None):
    """Move [Unreleased] notes and CLI --note bullets into a versioned CHANGELOG.md section."""
    target = Path(changelog_path or (ROOT / "CHANGELOG.md"))
    canonical = normalize_version(new_version)
    if target.is_file():
        content = target.read_text(encoding="utf-8")
    else:
        content = (
            "# Riwayat Perubahan (Changelog)\n\n"
            "## [Unreleased]\n\n"
        )

    unreleased_match = re.search(r"(?m)^## \[Unreleased\]\s*$", content)
    if not unreleased_match:
        content = content.rstrip() + "\n\n## [Unreleased]\n\n"
        unreleased_match = re.search(r"(?m)^## \[Unreleased\]\s*$", content)

    after_unreleased = content[unreleased_match.end():]
    next_heading = re.search(r"(?m)^## \[[^\]]+\]", after_unreleased)
    if next_heading:
        unreleased_body = after_unreleased[:next_heading.start()].strip()
        rest = after_unreleased[next_heading.start():]
    else:
        unreleased_body = after_unreleased.strip()
        rest = ""

    bullets = [f"- {str(n).strip()}" for n in (notes or []) if str(n).strip()]
    existing_ver_re = re.compile(
        rf"(?ms)^## \[{re.escape(canonical)}\][^\n]*\n.*?(?=^## \[|\Z)"
    )
    existing_match = existing_ver_re.search(rest)
    if existing_match and not unreleased_body and not bullets:
        return existing_match.group(0).strip()

    sections = []
    if unreleased_body:
        sections.append(unreleased_body)
    if bullets:
        sections.append(f"### {category}\n" + "\n".join(bullets))
    if not sections:
        sections.append(f"### {category}\n- Pembaruan pemeliharaan dan peningkatan stabilitas.")

    new_section = f"## [{canonical}] - {release_date}\n" + "\n\n".join(sections)

    if existing_match:
        rest = existing_ver_re.sub(new_section + "\n\n", rest, count=1).strip()
    else:
        rest = (new_section + ("\n\n" + rest.strip() if rest.strip() else "")).strip()

    prefix = content[:unreleased_match.end()]
    updated = f"{prefix}\n\n{rest}\n"
    target.write_text(updated, encoding="utf-8")
    return new_section


def extract_changelog_section(version, changelog_path=None):
    """Extract markdown body for a specific version from CHANGELOG.md."""
    target = Path(changelog_path or (ROOT / "CHANGELOG.md"))
    if not target.is_file():
        return ""
    canonical = normalize_version(version)
    content = target.read_text(encoding="utf-8")
    pattern = re.compile(
        rf"(?ms)^## \[{re.escape(canonical)}\][^\n]*\n(.*?)(?=^## \[|\Z)"
    )
    match = pattern.search(content)
    return match.group(1).strip() if match else ""


def _should_include_source_file(rel_path):
    parts = rel_path.parts
    if not parts:
        return False
    if any(part.lower() in EXCLUDED_DIRS_LOWER or part.lower().startswith(".update_") for part in parts):
        return False
    if rel_path.as_posix() == "tauri-app/index.html":
        return True
    if rel_path.suffix.lower() in EXCLUDED_EXTENSIONS:
        return False
    if len(parts) == 1:
        name = parts[0]
        return (
            name.endswith(".py")
            or name.endswith(".bat")
            or name in SOURCE_INCLUDE_ROOT_FILES
        )
    return parts[0] in SOURCE_INCLUDE_DIRS


def build_source_zip(version, dist_dir=None, root=None):
    """Build clean unpacked source ZIP + .sha256 without local data or secrets."""
    repo_root = Path(root or ROOT).resolve()
    out_dir = Path(dist_dir or (repo_root / "dist")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    canonical = normalize_version(version)
    zip_path = out_dir / f"PDPB_Bawaslu_Source_v{canonical}.zip"

    files_added = []
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for item in sorted(repo_root.rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(repo_root)
            if not _should_include_source_file(rel):
                continue
            arcname = f"{SOURCE_TOP_FOLDER}/{rel.as_posix()}"
            archive.write(item, arcname)
            files_added.append(rel.as_posix())

    with zipfile.ZipFile(zip_path) as archive:
        assert archive.testzip() is None

    digest = sha256_file(zip_path)
    zip_path.with_suffix(".sha256").write_text(f"{digest}  {zip_path.name}\n", encoding="utf-8")
    return zip_path, digest, files_added


def write_latest_manifest(
    version,
    release_repo=DEFAULT_UPDATE_REPO,
    portable_zip=None,
    source_zip=None,
    notes="",
    dist_dir=None,
    published_at=None,
):
    """Write dist/latest.json consumable by app_updater.py."""
    canonical = normalize_version(version)
    tag = f"v{canonical}"
    out_dir = Path(dist_dir or (ROOT / "dist")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    base_url = f"https://github.com/{release_repo.strip('/')}/releases/download/{tag}"

    assets = {}
    if portable_zip and Path(portable_zip).is_file():
        p_path = Path(portable_zip)
        assets["portable"] = {
            "filename": p_path.name,
            "url": f"{base_url}/{p_path.name}",
            "sha256": sha256_file(p_path),
            "size_bytes": p_path.stat().st_size,
        }
    if source_zip and Path(source_zip).is_file():
        s_path = Path(source_zip)
        assets["source"] = {
            "filename": s_path.name,
            "url": f"{base_url}/{s_path.name}",
            "sha256": sha256_file(s_path),
            "size_bytes": s_path.stat().st_size,
        }

    manifest = {
        "application": APP_NAME,
        "version": canonical,
        "tag": tag,
        "published_at": published_at or datetime.now().isoformat(timespec="seconds"),
        "notes": notes,
        "assets": assets,
    }
    manifest_path = out_dir / "latest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path, manifest


def _run_cmd(cmd, cwd=ROOT, check=True):
    completed = subprocess.run(cmd, cwd=str(cwd), text=True)
    if check and completed.returncode != 0:
        raise RuntimeError(f"Perintah gagal ({completed.returncode}): {' '.join(cmd)}")
    return completed


def _publish_github_release(version, release_repo, notes, asset_paths, skip_git=False):
    tag = f"v{normalize_version(version)}"
    auth_check = subprocess.run(["gh", "auth", "status"], cwd=str(ROOT), capture_output=True, text=True)
    if auth_check.returncode != 0:
        raise RuntimeError(
            "GitHub CLI (gh) belum login. Jalankan 'gh auth login' terlebih dahulu.\n"
            f"Paket rilis lokal sudah siap di: {ROOT / 'dist'}"
        )

    if not skip_git:
        status = subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT), capture_output=True, text=True)
        if status.stdout.strip():
            _run_cmd(["git", "add", "app_version.py", "CHANGELOG.md"])
            diff_cached = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=str(ROOT))
            if diff_cached.returncode != 0:
                _run_cmd(["git", "commit", "-m", f"chore(release): {tag}"])
        existing_tag = subprocess.run(["git", "tag", "-l", tag], cwd=str(ROOT), capture_output=True, text=True)
        if not existing_tag.stdout.strip():
            _run_cmd(["git", "tag", "-a", tag, "-m", f"Release {tag}"])
        _run_cmd(["git", "push", "origin", "HEAD"])
        _run_cmd(["git", "push", "origin", tag])

    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as tmp:
        tmp.write(notes or f"Rilis {APP_NAME} {tag}")
        notes_file = Path(tmp.name)

    try:
        files_str = [str(p) for p in asset_paths if p and Path(p).is_file()]
        existing_rel = subprocess.run(
            ["gh", "release", "view", tag, "--repo", release_repo],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        if existing_rel.returncode == 0:
            _run_cmd(["gh", "release", "upload", tag, *files_str, "--repo", release_repo, "--clobber"])
        else:
            _run_cmd([
                "gh",
                "release",
                "create",
                tag,
                *files_str,
                "--repo",
                release_repo,
                "--title",
                f"{APP_NAME} {tag}",
                "--notes-file",
                str(notes_file),
            ])
    finally:
        notes_file.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Rilis versi baru Rekap PDPB Bawaslu (bump + changelog + build + release).")
    parser.add_argument(
        "bump",
        help="Jenis kenaikan versi: patch, minor, major, current, atau angka SemVer eksplisit (mis. 1.2.0)",
    )
    parser.add_argument("--note", action="append", default=[], help="Catatan perubahan (dapat diulang)")
    parser.add_argument("--category", default="Ditambahkan", help="Kategori catatan pada CHANGELOG.md")
    parser.add_argument("--release-repo", default=DEFAULT_UPDATE_REPO, help="Repositori GitHub target rilis")
    parser.add_argument("--with-local-data", action="store_true", help="Sertakan arsip data lokal pada paket portable (default: bersih)")
    parser.add_argument("--no-build", action="store_true", help="Lewati build portable EXE (hanya source ZIP & latest.json)")
    parser.add_argument("--engine", choices=["tauri", "pyside6"], default="tauri", help="Target engine paket rilis portable")
    parser.add_argument("--skip-tauri-build", action="store_true", help="Lewati kompilasi ulang Tauri (pakai biner release yang ada)")
    parser.add_argument("--publish", action="store_true", help="Buat tag Git dan unggah rilis ke GitHub Releases via gh")
    parser.add_argument("--skip-git", action="store_true", help="Lewati git commit/tag/push")
    parser.add_argument("--ci-build", action="store_true", help="Mode build CI (tidak mengubah versi/git, langsung build rilis)")
    args = parser.parse_args()

    today = datetime.now().strftime("%Y-%m-%d")
    new_version = APP_VERSION if args.ci_build else bump_version(APP_VERSION, args.bump)
    tag = f"v{new_version}"
    if args.ci_build:
        gh_ref = str(os.environ.get("GITHUB_REF_NAME") or "").strip()
        if gh_ref.startswith("v") and gh_ref != tag:
            raise RuntimeError(f"Tag rilis Git ({gh_ref}) tidak cocok dengan APP_VERSION ({tag}).")

    if not args.ci_build:
        if args.bump.strip().lower() != "current":
            update_app_version_file(new_version, today)
        update_changelog(new_version, today, notes=args.note, category=args.category)

    notes = extract_changelog_section(new_version)
    portable_zip = None
    if not args.no_build:
        exact_zip = ROOT / "dist" / f"PDPB_Bawaslu_Portable_{tag}.zip"
        if exact_zip.is_file():
            exact_zip.unlink()
        build_started_at = datetime.now().timestamp() - 1.0
        if args.engine == "tauri":
            build_args = [
                sys.executable,
                str(ROOT / "packaging" / "rilis_tauri_portable.py"),
                "--tag",
                tag,
            ]
            if args.skip_tauri_build:
                build_args.append("--skip-tauri-build")
        else:
            build_args = ["cmd", "/c", "Build_Portable.bat", "--tag", tag]
            if not args.with_local_data:
                build_args.append("--clean-data")
        _run_cmd(build_args, cwd=ROOT)
        if exact_zip.is_file():
            portable_zip = exact_zip
        else:
            matches = sorted(
                (p for p in (ROOT / "dist").glob(f"PDPB_Bawaslu_Portable_{tag}*.zip") if p.stat().st_mtime >= build_started_at),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            portable_zip = matches[0] if matches else None

    source_zip, source_sha, source_files = build_source_zip(new_version)
    manifest_path, manifest = write_latest_manifest(
        new_version,
        release_repo=args.release_repo,
        portable_zip=portable_zip,
        source_zip=source_zip,
        notes=notes,
    )

    assets = [
        portable_zip,
        portable_zip.with_suffix(".sha256") if portable_zip else None,
        source_zip,
        source_zip.with_suffix(".sha256"),
        manifest_path,
    ]
    if args.publish and not args.ci_build:
        _publish_github_release(new_version, args.release_repo, notes, assets, skip_git=args.skip_git)

    summary = {
        "version": new_version,
        "tag": tag,
        "portable_zip": str(portable_zip) if portable_zip else None,
        "source_zip": str(source_zip),
        "source_files_count": len(source_files),
        "latest_manifest": str(manifest_path),
        "published": bool(args.publish and not args.ci_build),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
