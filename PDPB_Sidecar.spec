# Build slim Python stdio sidecar without PySide6/Matplotlib/QtWebEngine:
#   .venv\Scripts\python.exe -m PyInstaller PDPB_Sidecar.spec
from pathlib import Path
import sys

root = Path(SPECPATH)
sys.path.insert(0, str(root))
sys.path.insert(0, str(root / 'packaging'))
from version_info import write_version_info

version_file = write_version_info(root / 'build/version_info_sidecar.txt')
assets = [
    (str(root / 'fonts'), 'fonts'),
    (str(root / 'report_assets'), 'report_assets'),
]
if (root / 'CHANGELOG.md').is_file():
    assets.append((str(root / 'CHANGELOG.md'), '.'))

a = Analysis(
    [str(root / 'pdpb_sidecar.py')],
    pathex=[str(root)],
    datas=assets,
    hiddenimports=['app_updater', 'saran_docx', 'pdpb_core', 'openpyxl', 'docx', 'bs4', 'lxml', 'PIL.ImageFont'],
    excludes=[
        'PySide6', 'PyQt5', 'PyQt6', 'PySide2', 'qtawesome',
        'matplotlib', 'numpy', 'pandas', 'scipy',
        'tkinter', '_tkinter', 'reportlab', 'pytest', 'IPython',
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='pdpb-sidecar',
    console=True,
    debug=False,
    strip=False,
    upx=False,
    icon=str(root / 'packaging' / 'app.ico'),
    version=str(version_file),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='pdpb-sidecar',
)
