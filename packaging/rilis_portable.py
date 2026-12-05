"""Verify the frozen app, move it, verify persistence, and create the delivery ZIP."""
import argparse
from datetime import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from siapkan_portable import prepare, ROOT
from period_library import default_library_path
from app_version import APP_NAME, APP_VERSION

ARCHIVE_ROOT = 'PDPB_Bawaslu'

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


def verify(bundle, destination, *, native=False):
    env = os.environ.copy()
    for key in ('PYTHONPATH','PYTHONHOME','VIRTUAL_ENV','QT_PLUGIN_PATH','QT_QPA_PLATFORM_PLUGIN_PATH'):
        env.pop(key,None)
    system = Path(env.get('SystemRoot') or env.get('SYSTEMROOT') or 'C:/Windows')
    env['PATH'] = str(system/'System32')+';'+str(system)
    env['PYTHONNOUSERSITE'] = '1'
    env['QT_QPA_PLATFORM'] = 'windows' if native else 'offscreen'
    startup = subprocess.STARTUPINFO()
    startup.dwFlags = subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    completed = subprocess.run([str(bundle/'PDPB_Bawaslu.exe'),'--self-test',str(destination)],
        cwd=tempfile.gettempdir(),env=env,startupinfo=startup,creationflags=subprocess.CREATE_NO_WINDOW,timeout=240)
    if completed.returncode:
        log = bundle/'data/logs/aplikasi.log'
        raise RuntimeError('Uji paket gagal. '+(log.read_text(encoding='utf-8')[-6000:] if log.exists() else str(completed.returncode)))
    report = json.loads((destination/'hasil.json').read_text(encoding='utf-8'))
    report['qt_platform_tested'] = env['QT_QPA_PLATFORM']
    assert report['passed'] and report['frozen']
    print('PASS',destination.name,report['period'],report['population'],report['exports'],flush=True)
    return report


def licenses(bundle):
    names = ('PySide6','PySide6_Essentials','PySide6_Addons','shiboken6','numpy','matplotlib','beautifulsoup4','openpyxl','python-docx','reportlab','qtawesome','PyInstaller','Pillow','lxml')
    versions = {}
    for name in names:
        distribution = importlib.metadata.distribution(name)
        versions[name] = distribution.version
        for file in distribution.files or ():
            if any(word in file.name.lower() for word in ('license','licence','copying','copyright')):
                source = Path(distribution.locate_file(file))
                if source.is_file():
                    relative = Path(str(file).replace('..','_'))
                    if relative.is_absolute():
                        relative = Path(source.name)
                    target = bundle/'licenses'/name/relative
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(source.read_bytes())
    (bundle/'licenses/README.txt').write_text('Paket ini menyertakan pustaka pihak ketiga. Berkas lisensi yang tersedia pada distribusi sumber disalin ke subfolder masing-masing. PySide6 dan Qt disertakan sebagai DLL terpisah di _internal.\n',encoding='utf-8')
    return versions


def next_release_tag(base_tag):
    tag = base_tag
    counter = 2
    while (ROOT/'dist'/f'PDPB_Bawaslu_Portable_{tag}').exists() or (ROOT/'dist'/f'PDPB_Bawaslu_Portable_{tag}.zip').exists():
        tag = f'{base_tag}_{counter}'
        counter += 1
    return tag


def snapshot_protected_sources(audit):
    protected = {}
    for candidate in (default_library_path(), ROOT/'SIDALIH PASCA PEMUTAKHIRAN.mhtml'):
        if candidate.is_file():
            protected[str(candidate)] = digest(candidate)
    (audit/'data_asli_sha256.json').write_text(json.dumps(protected,ensure_ascii=False,indent=2),encoding='utf-8')
    return protected


def main():
    parser = argparse.ArgumentParser(description='Verifikasi dan rilis paket portable PDPB Bawaslu.')
    parser.add_argument('--tag', default=f'v{APP_VERSION}', help='Label versi rilis (default: vAPP_VERSION)')
    parser.add_argument('--resume', action='store_true', help='Lanjutkan verifikasi dari folder stage yang ada')
    parser.add_argument('--clean-data', action='store_true', help='Buat folder data kosong tanpa menyalin arsip lokal')
    args = parser.parse_args()

    stage = (ROOT/'build/portable-stage-weasy/PDPB_Bawaslu_Portable_WeasyPrint').resolve()
    assert stage.is_relative_to((ROOT/'build').resolve())
    release_tag = args.tag if args.resume else next_release_tag(args.tag)
    audit = (ROOT/f'audit/weasyprint_portable_{release_tag}').resolve()
    if args.resume:
        assert (audit/'data_paket.json').is_file() and (stage/'portable.mode').is_file()
    else:
        audit.mkdir(parents=True,exist_ok=True)
        snapshot_protected_sources(audit)
        prepare(stage,audit,clean_data=args.clean_data)
    original_preferences = (stage/'data/preferences.ini').read_bytes()
    first = verify(stage,audit/'uji_sebelum_dipindah')
    release = (ROOT/f'dist/PDPB_Bawaslu_Portable_{release_tag}').resolve()
    assert release.is_relative_to((ROOT/'dist').resolve())
    if release.exists():
        raise FileExistsError('Folder rilis sudah ada. Tidak ditimpa: '+str(release))
    release.parent.mkdir(exist_ok=True)
    stage.rename(release)
    second = verify(release,audit/'uji_setelah_dipindah',native=True)
    assert first['final_id']==second['final_id'] and first['population']==second['population']
    assert second['preference_launches']==first['preference_launches']+1
    (release/'data/preferences.ini').write_bytes(original_preferences)
    versions = licenses(release)
    def include(path):
        relative = path.relative_to(release)
        return path.is_file() and relative.parts[:2] not in (('data','cache'),('data','logs'))
    engine = json.loads((release/'_internal/pdf_engine/weasyprint/engine.json').read_text(encoding='utf-8'))
    assert not any('webengine' in p.name.lower() for p in (release/'_internal/PySide6').rglob('*'))
    dictionaries = release/'_internal/pdf_engine/weasyprint/_internal/pyphen/dictionaries'
    assert {p.name for p in dictionaries.glob('*.dic')} == {'hyph_id_ID.dic','hyph_en_US.dic','hyph_en_GB.dic'}
    manifest = dict(application=APP_NAME,version=APP_VERSION,platform='Windows x64',release_tag=release_tag,
        created_at=datetime.now().isoformat(),pdf_engine=engine,
        dependencies=versions,verification=dict(frozen=True,python_not_on_path=True,moved_folder=True,
        clean_data=bool(second.get('clean_data')),
        period=second['period'],population=second['population'],pdf_designs=second['exports'],
        excel=bool(second.get('excel_sheets')),word=bool(second.get('word_bytes')),
        saran_docx=bool(second.get('saran_docx_bytes'))),
        files={str(p.relative_to(release)).replace('\\','/'):digest(p) for p in release.rglob('*') if include(p) and 'data' not in p.relative_to(release).parts[:1]})
    (release/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    target = release.with_name(release.name + '.zip')
    with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for path in release.rglob('*'):
            if include(path):
                archive.write(path,str(Path(ARCHIVE_ROOT)/path.relative_to(release)))
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert all(str(Path(ARCHIVE_ROOT)/name).replace('\\','/') in archive.namelist() for name in manifest['files'])
    protected = json.loads((audit/'data_asli_sha256.json').read_text(encoding='utf-8'))
    assert all(Path(path).is_file() and digest(Path(path))==expected for path,expected in protected.items())
    assert target.stat().st_size > 10_000_000
    prior_zips = sorted((p for p in (ROOT/'dist').glob('PDPB_Bawaslu_Portable_*.zip') if p.resolve() != target.resolve()),
                        key=lambda p: p.stat().st_mtime, reverse=True)
    result = dict(release_tag=release_tag,folder=str(release),zip=str(target),zip_folder=ARCHIVE_ROOT,
        zip_bytes=target.stat().st_size,sha256=digest(target),
        unpacked_bytes=sum(p.stat().st_size for p in release.rglob('*') if include(p)),data_original_unchanged=True,
        before_move=first,after_move=second)
    if prior_zips:
        previous_bytes = prior_zips[0].stat().st_size
        result['previous_zip'] = prior_zips[0].name
        result['previous_zip_bytes'] = previous_bytes
        result['size_delta_bytes'] = target.stat().st_size - previous_bytes
    (audit/'rilis_terverifikasi.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    target.with_suffix('.sha256').write_text(result['sha256']+'  '+target.name+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ('before_move','after_move')},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    main()
