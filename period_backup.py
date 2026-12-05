"""Cadangan portabel: seluruh arsip final dan salinan sumber draf yang masih cocok."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
import uuid
import zipfile

from period_library import PeriodLibrary


def create_backup(library, destination):
    destination = Path(destination).resolve()
    source_map, unavailable = {}, []
    for record in library.records:
        if library.status(record) == 'Siap':
            source_map[record['id']] = 'berkas/' + record['id'] + Path(record['path']).suffix.lower()
        else:
            unavailable.append(record['id'])
    manifest = dict(format='PDPB_BACKUP', version=1,
        created_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
        sources=source_map, unavailable=unavailable, sha256={})
    handle, temporary = tempfile.mkstemp(prefix='.pdpb-backup-', suffix='.zip', dir=destination.parent)
    os.close(handle)
    try:
        with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED) as archive:
            # Read the persisted index; UI changes are saved before this operation.
            payload = library.path.read_bytes()
            manifest['sha256']['library.json'] = hashlib.sha256(payload).hexdigest()
            archive.writestr('library.json', payload)
            for record in library.records:
                member = source_map.get(record['id'])
                if member:
                    payload = Path(record['path']).read_bytes()
                    if hashlib.sha256(payload).hexdigest() != record['sha256']:
                        raise ValueError('Berkas berubah saat dicadangkan. Tinjau sumber lalu ulangi pencadangan.')
                    manifest['sha256'][member] = record['sha256']
                    archive.writestr(member, payload)
            archive.writestr('cadangan.json', json.dumps(manifest, ensure_ascii=False, indent=2))
        inspect_backup(temporary)
        os.replace(temporary, destination)
        return manifest
    finally:
        Path(temporary).unlink(missing_ok=True)


def _read_backup(path):
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len({entry.filename for entry in infos}) != len(infos):
                raise ValueError('Cadangan memiliki nama berkas berulang.')
            if sum(entry.file_size for entry in infos) > 512 * 1024 * 1024:
                raise ValueError('Ukuran isi cadangan melebihi 512 MB.')
            manifest = json.loads(archive.read('cadangan.json'))
            if manifest.get('format') != 'PDPB_BACKUP' or manifest.get('version') != 1:
                raise ValueError('Berkas bukan cadangan PDPB yang dikenal.')
            if not isinstance(manifest.get('created_at'), str):
                raise ValueError('Waktu pembuatan cadangan tidak tersedia.')
            datetime.fromisoformat(manifest['created_at'])
            if not isinstance(manifest.get('sources'), dict) or not isinstance(manifest.get('sha256'), dict):
                raise ValueError('Daftar berkas cadangan tidak valid.')
            payloads = {}
            for member, expected in manifest['sha256'].items():
                if member != 'library.json' and (not member.startswith('berkas/') or
                        Path(member).name != member.removeprefix('berkas/') or '\\' in member):
                    raise ValueError('Nama berkas cadangan tidak valid.')
                payload = archive.read(member)
                if hashlib.sha256(payload).hexdigest() != expected:
                    raise ValueError('Isi cadangan rusak atau berubah: ' + member)
                payloads[member] = payload
            data = json.loads(payloads['library.json'])
            # Use the same index validation as normal startup, without touching the user's library.
            with tempfile.TemporaryDirectory(prefix='pdpb-check-') as folder:
                check = Path(folder) / 'library.json'
                check.write_bytes(payloads['library.json'])
                checked = PeriodLibrary(check)
                ids = {record['id'] for record in checked.records}
                if any(key not in ids or member not in payloads for key, member in manifest['sources'].items()):
                    raise ValueError('Sumber pada cadangan tidak sesuai dengan daftar periode.')
                for record in checked.records:
                    member = manifest['sources'].get(record['id'])
                    if member and hashlib.sha256(payloads[member]).hexdigest() != record['sha256']:
                        raise ValueError('Angka pengenal berkas sumber tidak cocok.')
            return manifest, data, payloads
    except (KeyError, TypeError, json.JSONDecodeError, zipfile.BadZipFile, UnicodeDecodeError) as exc:
        raise ValueError('Cadangan tidak lengkap atau rusak. Pilih cadangan PDPB lain.') from exc


def inspect_backup(path):
    manifest, data, _ = _read_backup(path)
    return dict(created_at=manifest['created_at'], records=len(data['records']),
        periods=len(set(data.get('primary', {})) | set(data.get('finals', {}))),
        finals=sum(len(versions) for versions in data.get('finals', {}).values()),
        sources=len(manifest['sources']), unavailable=len(manifest.get('unavailable', [])))


def restore_backup(path, index_path):
    manifest, data, payloads = _read_backup(path)
    index_path = Path(index_path).resolve()
    index_path.parent.mkdir(parents=True, exist_ok=True)
    restored = index_path.parent / 'sumber_pemulihan' / uuid.uuid4().hex
    restored.mkdir(parents=True)
    created = []
    try:
        for record in data['records']:
            member = manifest['sources'].get(record['id'])
            if member:
                target = restored / Path(member).name
                target.write_bytes(payloads[member])
                created.append(target)
                record.setdefault('original_path', record['path'])
                record['path'] = str(target)
        data.pop('portable_paths', None)
        _replace_index(data, index_path)
        return PeriodLibrary(index_path)
    except Exception:
        for target in created:
            target.unlink(missing_ok=True)
        restored.rmdir()
        raise


def _replace_index(data, index_path):
    # Preserve even an unreadable old index before the user-approved replacement.
    if index_path.exists():
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        preserved = index_path.with_name('sebelum_pemulihan_' + stamp + '.json')
        preserved.write_bytes(index_path.read_bytes())
    fd, temporary = tempfile.mkstemp(prefix='.pdpb-restore-', suffix='.json', dir=index_path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        PeriodLibrary(temporary)
        os.replace(temporary, index_path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def restore_previous(index_path):
    index_path = Path(index_path).resolve()
    previous = index_path.with_name(index_path.stem + '.previous.json')
    if not previous.is_file():
        raise ValueError('Cadangan otomatis belum tersedia.')
    PeriodLibrary(previous)
    _replace_index(json.loads(previous.read_text(encoding='utf-8')), index_path)
    return PeriodLibrary(index_path)
