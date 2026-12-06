"""Prepare the pinned, self-contained Windows print engine and static report fonts."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = '70.0'
ENGINE = ROOT/'build/vendor/weasyprint'
EXE_SHA256 = '2d35d8dafe94c28de4ecc4a9bea35119afea962177004062f38bf52ccea8f870'
ZIP_SHA256 = 'ab1151f210b4e6bb7aa7a79e91a67e8ddb760094c107bfda55241b6aaefe7d53'
URL = 'https://github.com/Kozea/WeasyPrint/releases/download/v70.0/weasyprint-windows-onedir.zip'
DICTIONARIES = {'hyph_id_ID.dic', 'hyph_en_US.dic', 'hyph_en_GB.dic'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    if not (ENGINE/'weasyprint.exe').exists():
        cache = ROOT/'build/vendor/download'; cache.mkdir(parents=True, exist_ok=True)
        archive = cache/'weasyprint-70.0.zip'
        if not archive.exists() or digest(archive) != ZIP_SHA256:
            part = cache/'weasyprint-70.0.zip.part'
            part.unlink(missing_ok=True)
            try:
                with urllib.request.urlopen(URL, timeout=60) as resp, part.open('wb') as out:
                    shutil.copyfileobj(resp, out)
                if digest(part) != ZIP_SHA256:
                    raise ValueError('Unduhan WeasyPrint belum lengkap atau berbeda dari rilis resmi.')
                part.replace(archive)
            except Exception:
                part.unlink(missing_ok=True)
                raise
        if digest(archive) != ZIP_SHA256:
            raise ValueError('Unduhan WeasyPrint belum lengkap atau berbeda dari rilis resmi.')
        with zipfile.ZipFile(archive) as bundle:
            for member in bundle.infolist():
                if not (cache/member.filename).resolve().is_relative_to(cache.resolve()):
                    raise ValueError('Alamat berkas mesin cetak tidak valid.')
            bundle.extractall(cache)
        source = cache/'onedir/weasyprint'
        if digest(source/'weasyprint.exe') != EXE_SHA256:
            raise ValueError('Versi mesin cetak tidak sesuai dengan sumber resmi yang diuji.')
        shutil.copytree(source, ENGINE)
    assert digest(ENGINE/'weasyprint.exe') == EXE_SHA256
    dictionaries = ENGINE/'_internal/pyphen/dictionaries'
    for path in dictionaries.glob('*.dic'):
        if path.name not in DICTIONARIES:
            assert path.resolve().is_relative_to(ENGINE.resolve())
            path.unlink()
    assert {p.name for p in dictionaries.glob('*.dic')} == DICTIONARIES
    licenses = ENGINE/'licenses'; licenses.mkdir(exist_ok=True)
    sources = {
        'WeasyPrint.txt':'https://raw.githubusercontent.com/Kozea/WeasyPrint/v70.0/LICENSE',
        'Python.txt':'https://raw.githubusercontent.com/python/cpython/3.14/LICENSE',
        'Pango.txt':'https://raw.githubusercontent.com/GNOME/pango/main/COPYING',
        'GLib.txt':'https://raw.githubusercontent.com/GNOME/glib/main/LICENSES/LGPL-2.1-or-later.txt',
        'HarfBuzz.txt':'https://raw.githubusercontent.com/harfbuzz/harfbuzz/main/COPYING',
        'Fontconfig.txt':'https://raw.githubusercontent.com/fontconfig/fontconfig/main/COPYING',
        'FreeType.txt':'https://raw.githubusercontent.com/freetype/freetype/master/docs/FTL.TXT',
        'FriBidi.txt':'https://raw.githubusercontent.com/fribidi/fribidi/master/COPYING',
        'libffi.txt':'https://raw.githubusercontent.com/libffi/libffi/master/LICENSE',
        'Pyphen.txt':'https://raw.githubusercontent.com/Kozea/Pyphen/main/COPYING.LGPL',
        'Inter-OFL.txt':'https://raw.githubusercontent.com/google/fonts/main/ofl/inter/OFL.txt',
        'Roboto-OFL.txt':'https://raw.githubusercontent.com/google/fonts/main/ofl/roboto/OFL.txt',
    }
    for filename,url in sources.items():
        target = licenses/filename
        if not target.exists() or target.stat().st_size < 100:
            try:
                target.write_bytes(urllib.request.urlopen(url, timeout=30).read())
            except Exception as exc:
                if target.exists():
                    print(f'Peringatan: gagal memperbarui {filename}: {exc}', flush=True)
                else:
                    raise
    # Keep dictionary readmes, which also contain their individual license notices.
    (licenses/'sources.json').write_text(json.dumps(sources, indent=2), encoding='utf-8')
    receipt = dict(engine='WeasyPrint', version=VERSION, source=URL, executable_sha256=EXE_SHA256,
                   dictionaries=sorted(DICTIONARIES), native_sources='https://packages.msys2.org/package/mingw-w64-ucrt-x86_64-pango')
    (ENGINE/'engine.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')

    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont
    fonts = ROOT/'report_assets/fonts'; fonts.mkdir(exist_ok=True)
    for family,filename in [('ReportInter','Inter-Variable.ttf'), ('ReportDisplay','Roboto-Variable.ttf')]:
        for weight in (400,600,700):
            target = fonts/f'{family}-{weight}.ttf'
            if target.exists():
                continue
            font = TTFont(str(ROOT/'fonts'/filename))
            limits = {a.axisTag:weight if a.axisTag=='wght' else a.defaultValue for a in font['fvar'].axes}
            static = instantiateVariableFont(font, limits, inplace=True)
            static.save(target); static.close()
    print('WeasyPrint 70.0 siap; kamus Indonesia/en-US/en-GB; font laporan siap.', flush=True)


if __name__=='__main__':
    prepare()
