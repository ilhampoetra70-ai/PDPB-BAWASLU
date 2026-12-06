# Build with build/portable-env/Scripts/python.exe -m PyInstaller PDPB_Portable.spec
from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_data_files

root = Path(SPECPATH)
sys.path.insert(0, str(root))
sys.path.insert(0, str(root / 'packaging'))
from version_info import write_version_info

version_file = write_version_info(root / 'build/version_info.txt')
engine = root/'build/vendor/weasyprint'
assert (engine/'engine.json').is_file(), 'Jalankan packaging/siapkan_weasyprint.py lebih dahulu.'
assets = [(str(root/'fonts'),'fonts'),(str(root/'report_assets'),'report_assets'),
          (str(engine),'pdf_engine/weasyprint')]
if (root / 'CHANGELOG.md').is_file():
    assets.append((str(root / 'CHANGELOG.md'), '.'))
assets += collect_data_files('qtawesome')
a = Analysis([str(root/'portable_launcher.py')],pathex=[str(root)],datas=assets,
    hiddenimports=['PySide6.QtPdf','PySide6.QtPdfWidgets','PySide6.QtPrintSupport','supervision_tools','pdpb_core'],
    hooksconfig={'matplotlib':{'backends':['QtAgg']}},
    excludes=['PyQt5','PyQt6','PySide2','IPython','pandas','scipy','pytest','notebook','jupyter','torch','tensorflow',
              'tkinter','_tkinter','reportlab','PySide6.QtCharts',
              'PySide6.QtWebEngineCore','PySide6.QtWebEngineQuick','PySide6.QtWebEngineWidgets',
              'PySide6.QtQml','PySide6.QtQuick','PySide6.QtQuickWidgets'],
    noarchive=False)
def keep_data(entry):
    name = entry[0].replace('\\','/')
    if name.startswith('PySide6/translations/'):
        return Path(name).name in {'qtbase_id.qm','qtbase_id_ID.qm','qtbase_en.qm'}
    return not name.startswith(('PySide6/qml/','PySide6/plugins/qmltooling/'))
a.datas = [entry for entry in a.datas if keep_data(entry)]
assert not any('WebEngine' in entry[0] for entry in a.binaries)
pyz = PYZ(a.pure)
exe = EXE(pyz,a.scripts,[],exclude_binaries=True,name='PDPB_Bawaslu',
    console=False,debug=False,strip=False,upx=False,icon=str(root/'packaging/app.ico'),version=str(version_file))
coll = COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='PDPB_Bawaslu_Portable_WeasyPrint')
