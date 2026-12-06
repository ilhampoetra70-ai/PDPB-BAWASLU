"""Single source of truth for application version and update defaults."""
import re

APP_NAME = "Rekap PDPB Bawaslu"
APP_SLUG = "PDPB_Bawaslu"
APP_VERSION = "1.2.0"
RELEASE_DATE = "2026-12-06"
BUILD_CHANNEL = "stable"
DEFAULT_UPDATE_REPO = "ilhampoetra70-ai/PDPB-BAWASLU"
DEFAULT_MANIFEST_URL = ""

_SEMVER_RE = re.compile(
    r"^\s*v?(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<pre>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?\s*$"
)


def _normalize_prerelease(pre):
    if not pre:
        return ()
    parts = []
    for item in pre.split("."):
        if item.isdigit():
            parts.append((0, int(item), ""))
        else:
            parts.append((1, 0, item))
    return tuple(parts)


def parse_version(text):
    """Parse a SemVer string (with optional leading 'v') into a comparable tuple."""
    if not isinstance(text, str):
        raise ValueError(f"Versi harus berupa teks, bukan {type(text).__name__}")
    match = _SEMVER_RE.match(text)
    if not match:
        raise ValueError(f"Format versi SemVer tidak valid: {text!r}")
    major = int(match.group("major"))
    minor = int(match.group("minor"))
    patch = int(match.group("patch"))
    pre = match.group("pre")
    if pre is None:
        return (major, minor, patch, 1, ())
    return (major, minor, patch, 0, _normalize_prerelease(pre))


def normalize_version(text):
    """Return canonical SemVer string without leading 'v'."""
    match = _SEMVER_RE.match(text or "")
    if not match:
        raise ValueError(f"Format versi SemVer tidak valid: {text!r}")
    base = f"{int(match.group('major'))}.{int(match.group('minor'))}.{int(match.group('patch'))}"
    if match.group("pre"):
        return f"{base}-{match.group('pre')}"
    return base


def is_newer_version(candidate, current=APP_VERSION):
    """Return True if candidate SemVer is strictly newer than current."""
    return parse_version(candidate) > parse_version(current)


def bump_version(current, part):
    """Bump current SemVer by 'patch', 'minor', 'major', 'current', or explicit SemVer."""
    major, minor, patch, _, _ = parse_version(current)
    key = (part or "").strip().lower()
    if key == "current":
        return normalize_version(current)
    if key == "patch":
        return f"{major}.{minor}.{patch + 1}"
    if key == "minor":
        return f"{major}.{minor + 1}.0"
    if key == "major":
        return f"{major + 1}.0.0"
    return normalize_version(part)


def version_tuple_4(version=APP_VERSION):
    """Return 4-part integer tuple (major, minor, patch, 0) for Windows PE version info."""
    major, minor, patch, _, _ = parse_version(version)
    return (major, minor, patch, 0)


def format_version_label(version=APP_VERSION):
    """Format version with leading 'v' for display."""
    return f"v{normalize_version(version)}"
