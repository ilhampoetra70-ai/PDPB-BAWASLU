"""Generate PyInstaller Windows VSVersionInfo resource file from app_version.py."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app_version import APP_NAME, APP_VERSION, version_tuple_4


def render_version_info(version=APP_VERSION):
    """Return PyInstaller VSVersionInfo text for the given SemVer string."""
    v4 = version_tuple_4(version)
    v4_str = f"{v4[0]}.{v4[1]}.{v4[2]}.{v4[3]}"
    return (
        "# UTF-8\n"
        "VSVersionInfo(\n"
        "  ffi=FixedFileInfo(\n"
        f"    filevers={v4},\n"
        f"    prodvers={v4},\n"
        "    mask=0x3f,\n"
        "    flags=0x0,\n"
        "    OS=0x40004,\n"
        "    fileType=0x1,\n"
        "    subtype=0x0,\n"
        "    date=(0, 0)\n"
        "  ),\n"
        "  kids=[\n"
        "    StringFileInfo(\n"
        "      [\n"
        "        StringTable(\n"
        "          '040904B0',\n"
        "          [\n"
        f"            StringStruct('CompanyName', {'Bawaslu Provinsi Sulawesi Tengah'!r}),\n"
        f"            StringStruct('FileDescription', {f'{APP_NAME} (Portable Windows)'!r}),\n"
        f"            StringStruct('FileVersion', {v4_str!r}),\n"
        "            StringStruct('InternalName', 'PDPB_Bawaslu'),\n"
        f"            StringStruct('LegalCopyright', {'Bawaslu Provinsi Sulawesi Tengah'!r}),\n"
        "            StringStruct('OriginalFilename', 'PDPB_Bawaslu.exe'),\n"
        f"            StringStruct('ProductName', {APP_NAME!r}),\n"
        f"            StringStruct('ProductVersion', {version!r})\n"
        "          ]\n"
        "        )\n"
        "      ]\n"
        "    ),\n"
        "    VarFileInfo([VarStruct('Translation', [1033, 1200])])\n"
        "  ]\n"
        ")\n"
    )


def write_version_info(output_path=None, version=APP_VERSION):
    """Write VSVersionInfo file to disk and return its Path."""
    target = Path(output_path) if output_path else (ROOT / "build" / "version_info.txt")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_version_info(version=version), encoding="utf-8")
    return target


if __name__ == "__main__":
    out = write_version_info()
    print(f"Generated {out} for version {APP_VERSION}")
