"""Seed a fresh bundle from a verified backup; never overwrite an existing data folder."""
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from period_library import PeriodLibrary, default_library_path, fingerprint
from period_backup import create_backup, restore_backup
from app_version import APP_VERSION, format_version_label


def prepare(bundle, audit, *, clean_data=False):
    bundle, audit = Path(bundle).resolve(), Path(audit).resolve()
    if (bundle/'data').exists():
        raise ValueError('Folder data sudah ada. Gunakan hasil build baru; data tidak ditimpa.')
    assert (bundle/'PDPB_Bawaslu.exe').is_file()
    (bundle/'portable.mode').write_text('PDPB portable data is stored in ./data\n',encoding='utf-8')
    audit.mkdir(parents=True,exist_ok=True)
    if clean_data:
        copied = PeriodLibrary(bundle/'data/period_library.json')
        copied.save()
        copied.path.with_name('period_library.previous.json').write_bytes(copied.path.read_bytes())
        (bundle/'data/preferences.ini').write_text('',encoding='utf-8')
        manifest = dict(sources=[],unavailable=0)
    else:
        source = PeriodLibrary(default_library_path())
        digest = fingerprint(source.path)
        backup = audit/'Cadangan_Sebelum_Portable.zip'
        manifest = create_backup(source,backup)
        copied = restore_backup(backup,bundle/'data/period_library.json')
        for record in copied.records:
            previous = Path(record['path']).resolve()
            if copied.status(record)=='Siap':
                target = copied.path.parent/'sources'/record['sha256'][:16]/Path(record.get('original_path',record['path'])).name
                target.parent.mkdir(parents=True,exist_ok=True)
                if previous != target.resolve():
                    shutil.copy2(previous,target)
                    assert fingerprint(target)==record['sha256']
                    assert previous.is_relative_to((bundle/'data').resolve())
                    previous.unlink()
                record['path'] = str(target.resolve())
        by_id = {record['id']:record for record in copied.records}
        for versions in copied.finals.values():
            for final in versions:
                record = by_id.get(final['source']['record_id'])
                if record and copied.status(record)=='Siap' and record['sha256']==final['source']['sha256']:
                    final['source']['path'] = record['path']
                    final['analysis']['file'] = record['path']
        copied.save()
        copied.path.with_name('period_library.previous.json').write_bytes(copied.path.read_bytes())
        profile_src = source.path.parent / 'profile.json'
        if profile_src.is_file():
            shutil.copy2(profile_src, bundle / 'data' / 'profile.json')
        from PySide6.QtCore import QSettings
        settings = QSettings('BawasluTojoUnaUna','RekapPDPB')
        portable = QSettings(str(bundle/'data/preferences.ini'),QSettings.IniFormat)
        excluded_keys = {'update/token', 'update/manifest_url', 'portable_verification_launches'}
        for key in settings.allKeys():
            if key in excluded_keys or str(key).lower() in excluded_keys:
                continue
            portable.setValue(key,settings.value(key))
        portable.sync()
        assert fingerprint(source.path)==digest
    (bundle/'BACA_DULU.txt').write_text(
        f'REKAP PDPB BAWASLU {format_version_label()} (WINDOWS PORTABLE 64-BIT)\n\n'
        '1. Ekstrak seluruh isi ZIP sebelum menjalankan aplikasi.\n'
        '2. Klik dua kali PDPB_Bawaslu.exe. Python tidak perlu dipasang.\n'
        '3. Untuk pindah komputer, tutup aplikasi lalu salin seluruh folder.\n\n'
        'PEMBARUAN 1-KLIK (ONLINE & OFFLINE):\n'
        '- Buka menu "Pembaruan" di bilah navigasi kiri aplikasi.\n'
        '- Online: klik "Periksa Sekarang", lalu klik "Perbarui & Mulai Ulang" jika ada versi baru.\n'
        '- Offline: klik "Pasang dari ZIP Lokal..." dan pilih berkas ZIP rilis portable terbaru.\n'
        '- Folder data/ dan portable.mode otomatis dipertahankan saat pembaruan.\n\n'
        'Folder data memuat arsip periode, salinan sumber impor, catatan wilayah, dan pengaturan.\n'
        'Salinan arsip saat paket dibuat dapat disertakan; data pada aplikasi asal tetap utuh.\n'
        'Setiap impor baru disalin ke data sehingga ikut saat folder dipindahkan.\n'
        'Gunakan Data & Periode > Cadangkan seluruh periode secara berkala.\n'
        'Saat memperbarui program, simpan folder data dan jangan menimpanya dengan data paket lain.\n\n'
        'Fitur pengawasan: menu Uji Petik & Skrining memuat rancangan sampel, skrining demografi,\n'
        'kepadatan TPS (acuan Pemilu 300 dan Pilkada 500), serta pembuatan Surat Saran (.docx).\n'
        'PDF: Laporan > Desain PDF > Simpan PDF. Tersedia 3 desain (Editorial tenang, Resmi lembaga,\n'
        'Paparan visual) dan preset ringkas Lembar Pleno 1 halaman.\n'
        'Pembuatan PDF bekerja tanpa internet karena komponen cetak sudah ada di dalam paket.\n'
        'Jika ada kendala saat membuka aplikasi, lihat data\\logs\\aplikasi.log.\n'
        'Simpan folder pada lokasi yang dapat ditulis, misalnya Dokumen atau flashdisk.\n',encoding='utf-8')
    result = dict(active=copied.active,records=len(copied.records),finals=sum(len(v) for v in copied.finals.values()),
        copied_sources=len(manifest['sources']),unavailable_sources=manifest['unavailable'],original_library_unchanged=True,
        clean_data=clean_data)
    (audit/'data_paket.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result


if __name__=='__main__':
    args = [arg for arg in sys.argv[1:] if arg != '--clean-data']
    clean = '--clean-data' in sys.argv[1:]
    print(json.dumps(prepare(args[0], args[1], clean_data=clean), ensure_ascii=False))
