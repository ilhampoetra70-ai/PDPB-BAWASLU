"""Period sources and independent, versioned final archives for the modern window."""

import copy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from data_analysis import forecast, quality_checks
from app_paths import data_directory, map_library_paths


ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV"}
MONTHS = {"MARET": 1, "JUNI": 2, "SEPTEMBER": 3, "DESEMBER": 4}


def default_library_path():
    return data_directory() / 'period_library.json'


def period_key(year, quarter):
    return f"{int(year):04d}-{int(quarter)}"


def period_label(key):
    year, quarter = map(int, key.split("-"))
    return f"Triwulan {ROMAN[quarter]} Tahun {year}"


def period_from_text(value):
    """Only explicit quarter/year evidence counts; never infer from current year."""
    value = re.sub(r"_+", " ", (value or "").upper())
    years = set(re.findall(r"\b20\d{2}\b", value))
    quarters = set()
    for match in re.finditer(r"\b(?:TRIWULAN|TW)[\s.-]*(IV|III|II|I|[1-4])\b", value):
        token = match.group(1)
        quarters.add({"I": 1, "II": 2, "III": 3, "IV": 4}.get(token, int(token) if token.isdigit() else 0))
    for name, quarter in MONTHS.items():
        if re.search(rf"\b{name}\b", value):
            quarters.add(quarter)
    if len(years) == len(quarters) == 1:
        return period_key(next(iter(years)), next(iter(quarters)))
    return None


_FINGERPRINT_CACHE = {}


def fingerprint(path):
    st = os.stat(path)
    resolved = os.path.normcase(os.path.abspath(path))
    if st.st_size > 65536:
        with open(path, "rb") as stream:
            head = stream.read(1024)
            stream.seek(max(0, st.st_size - 1024))
            tail = stream.read(1024)
        sig = (st.st_mtime_ns, st.st_size, head, tail)
        cached = _FINGERPRINT_CACHE.get(resolved)
        if cached and cached[0] == sig:
            return cached[1]
    else:
        sig = None
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    hexd = digest.hexdigest()
    if sig is not None:
        _FINGERPRINT_CACHE[resolved] = (sig, hexd)
    return hexd


def previous_period(period):
    year, quarter = map(int, period.split('-'))
    return period_key(year - 1, 4) if quarter == 1 else period_key(year, quarter - 1)


def analysis_from_summary(summary, period, source_path='', *, state='Draf', final_id=None, extracted_data=None):
    """Same aggregate shape as parse_dataset_summary, without rereading a source file."""
    year, quarter = map(int, period.split('-'))
    result = {key: summary[key] for key in ('tot_lk', 'tot_pr', 'tot_tps', 'tot_baru', 'tot_ubah',
                                           'tot_tms', 'tot_meninggal', 'tot_pindah', 'tot_ganda')}
    result.update(file=source_path, label=period_label(period) + ' · ' + state,
                  sort_key=[year, quarter * 3, 1, 0], period=period, state=state, final_id=final_id,
                  total_kpu=summary['tot_kpu'], tot_disabilitas=sum(summary['tot_dis_cats'][:6]),
                  metadata={'periode': period_label(period)}, per_kec={})
    for name, row in summary['per_kec'].items():
        tms = row['tms_list']
        result['per_kec'][name] = dict(aktif=row['total_kpu'], lk=row['lk'], pr=row['pr'],
            tps=row['tps'], baru=row['total_baru'], ubah=row['total_ubah'], tms=row['tms_sum'],
            meninggal=tms[0], ganda=tms[1], pindah=tms[3],
            disabilitas=sum(row['dis_list'][:6]), dis_list=copy.deepcopy(row['dis_list']),
            rata_tps=row['total_kpu'] / row['tps'] if row['tps'] else 0)
        result['per_kec'][name].update(awal=row['c3'], tms_cats=copy.deepcopy(tms[:8]),
            presence={table: name in extracted_data.get(table,{}) for table in ('aktif','tms','baru_ubah','disabilitas')}
                     if extracted_data is not None else {})
    return result


class PeriodLibrary:
    def __init__(self, path=None):
        self.path = Path(path or default_library_path())
        self.portable = (self.path.parent.parent/'portable.mode').is_file()
        self.records = []
        self.primary = {}
        self.active = None
        self.baselines = {}
        self.baseline_sources = {}
        self.finals = {}
        self.reopened = {}
        self.forecasts = []
        self.district_notes = {}
        self.scope_id = ""
        self._loaded_version = 2
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data.get('portable_paths'):
                data = map_library_paths(data, self.path.parent)
            if data.get("version") not in (1, 2) or not isinstance(data.get("records"), list):
                raise ValueError("Format pustaka periode tidak dikenal")
            self.records = data["records"]
            self.primary = data.get("primary", {})
            self.active = data.get("active")
            self.baselines = data.get("baselines", {})
            self.baseline_sources = data.get('baseline_sources', {})
            self.finals = data.get('finals', {})
            self.reopened = data.get('reopened', {})
            self.forecasts = data.get('forecasts', [])
            self.district_notes = data.get('district_notes', {})
            self.scope_id = str(data.get('scope_id') or '')
            if not isinstance(self.forecasts, list):
                raise ValueError('Riwayat perkiraan tidak valid.')
            if any(not isinstance(value, dict) for value in (self.primary, self.baselines, self.baseline_sources, self.finals, self.reopened, self.district_notes)):
                raise ValueError('Isi pustaka periode tidak valid.')
            self._loaded_version = data['version']
            ids = set()
            for record in self.records:
                if not isinstance(record, dict) or not all(isinstance(record.get(key), str) for key in ('id', 'path', 'period', 'revision', 'sha256')):
                    raise ValueError('Daftar sumber periode tidak lengkap.')
                if record['id'] in ids or not re.fullmatch(r'20\d{2}-[1-4]', record['period']):
                    raise ValueError('Identitas sumber atau periode tidak valid.')
                ids.add(record['id'])
            for period, versions in self.finals.items():
                if not re.fullmatch(r'20\d{2}-[1-4]', period) or not isinstance(versions, list) or not versions:
                    raise ValueError('Daftar versi final tidak valid.')
                for final in versions:
                    if not isinstance(final, dict) or not all(isinstance(final.get(key), dict) for key in
                            ('source', 'summary', 'analysis', 'extracted_data', 'pemilih_awal_dict')):
                        raise ValueError('Isi arsip final tidak lengkap.')
                    if final.get('period') != period or not isinstance(final.get('id'), str) or not isinstance(final.get('revision'), int):
                        raise ValueError('Identitas arsip final tidak valid.')
                    if not all(key in final['source'] for key in ('record_id', 'path', 'sha256')) or not isinstance(final['summary'].get('per_kec'), dict):
                        raise ValueError('Sumber atau rincian kecamatan pada arsip final tidak lengkap.')
            if any(not isinstance(item, dict) or not isinstance(item.get('origin_period'), str) or
                   not isinstance(item.get('estimates'), list) for item in self.forecasts):
                raise ValueError('Isi riwayat perkiraan tidak lengkap.')

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.portable:
            for record in self.records:
                path = Path(record['path']).resolve()
                if not path.is_relative_to(self.path.parent.resolve()) and self.status(record)=='Siap':
                    record.setdefault('original_path',record['path'])
                    record['path'] = self.store_source(path)
        data = {"version": 2, "records": self.records, "primary": self.primary,
                "active": self.active, "baselines": self.baselines,
                "baseline_sources": self.baseline_sources, "finals": self.finals, "reopened": self.reopened,
                "forecasts": self.forecasts}
        if self.district_notes:
            data["district_notes"] = self.district_notes
        if self.scope_id:
            data["scope_id"] = self.scope_id
        if self.portable:
            data = map_library_paths(data, self.path.parent, encode=True)
            data['portable_paths'] = True
        if self._loaded_version == 1 and self.path.exists():
            backup = self.path.with_name(self.path.stem + '.v1.backup.json')
            if not backup.exists():
                shutil.copy2(self.path, backup)
        fd, tmp = tempfile.mkstemp(prefix="period_library_", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            if self.path.exists():
                old = self.path.read_bytes()
                if old == Path(tmp).read_bytes():
                    return
                try:
                    json.loads(old)  # Never replace the recovery copy with an unreadable index.
                except (json.JSONDecodeError, UnicodeDecodeError):
                    old = None
                if old is not None:
                    backup_path = self.path.with_name(self.path.stem + '.previous.json')
                    backup_tmp = backup_path.with_suffix('.tmp')
                    try:
                        backup_tmp.write_bytes(old)
                        os.replace(backup_tmp, backup_path)
                    finally:
                        backup_tmp.unlink(missing_ok=True)
            os.replace(tmp, self.path)
            self._loaded_version = 2
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def status(self, record):
        path = record.get("path", "")
        if not os.path.isfile(path):
            return "Perlu tautkan ulang"
        try:
            return "Siap" if fingerprint(path) == record.get("sha256") else "Perlu tinjau ulang"
        except OSError:
            return "Perlu tautkan ulang"

    def store_source(self, path):
        """Imports and relinked sources share the same verified portable copy."""
        path = os.path.abspath(path)
        if self.portable:
            digest = fingerprint(path)
            target = self.path.parent/'sources'/digest[:16]/Path(path).name
            target.parent.mkdir(parents=True, exist_ok=True)
            if Path(path).resolve() != target.resolve():
                if not target.is_file() or fingerprint(target) != digest:
                    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
                        temporary = Path(stream.name)
                    try:
                        shutil.copy2(path, temporary)
                        if fingerprint(temporary) != digest:
                            raise ValueError('Berkas berubah saat disalin. Coba impor kembali.')
                        os.replace(temporary, target)
                    finally:
                        temporary.unlink(missing_ok=True)
            path = str(target.resolve())
        return path

    def add(self, path, period, revision):
        original_path = os.path.abspath(path)
        if not re.fullmatch(r'20\d{2}-[1-4]', period):
            raise ValueError('Tahun dan triwulan belum valid.')
        path = self.store_source(original_path)
        same_path = [r for r in self.records if os.path.normcase(r['path']) == os.path.normcase(path)]
        found = next((r for r in same_path if r['period'] == period), None)
        if found:
            return found, False
        if any(not self.record_is_archived(r['id']) for r in same_path):
            raise ValueError('Berkas ini masih dipakai draf periode lain. Simpan berkas triwulan baru dengan nama berbeda.')
        record = {"id": uuid.uuid4().hex, "path": path, "period": period,
                  "revision": revision.strip() or Path(path).stem,
                  "sha256": fingerprint(path),
                  "added_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")}
        if self.portable:
            record['original_path'] = original_path
        self.records.append(record)
        try:
            self.save()
        except Exception:
            self.records.remove(record)
            raise
        return record, True

    def get(self, record_id):
        return next((r for r in self.records if r["id"] == record_id), None)

    def primary_record(self, period):
        return self.get(self.primary.get(period))

    def selected_records(self):
        return [record for period in sorted(self.primary)
                if (record := self.primary_record(period)) and self.status(record) == "Siap"]

    def remove(self, record_id):
        record = self.get(record_id)
        if not record:
            return
        if self.is_final(record['period']) and self.final_snapshot(record['period'])['source']['record_id'] == record_id:
            raise ValueError('Data final terkunci. Buka untuk perbaikan terlebih dahulu.')
        previous_records, previous_primary, previous_active = list(self.records), dict(self.primary), self.active
        self.records.remove(record)
        if self.primary.get(record["period"]) == record_id:
            self.primary.pop(record["period"], None)
            if self.active == record["period"]:
                self.active = None
        try:
            self.save()
        except Exception:
            self.records, self.primary, self.active = previous_records, previous_primary, previous_active
            raise

    def final_snapshot(self, period):
        versions = self.finals.get(period, [])
        return copy.deepcopy(versions[-1]) if versions else None

    def is_final(self, period):
        return bool(self.finals.get(period)) and period not in self.reopened

    def record_is_archived(self, record_id):
        return any(version['source']['record_id'] == record_id for versions in self.finals.values() for version in versions)

    def can_use_final_seed(self, period):
        final = self.final_snapshot(period)
        record = self.primary_record(period)
        return bool(final and (not record or
                    (record['id'] == final['source']['record_id'] and record['sha256'] == final['source']['sha256'])))

    def set_baseline(self, period, values, source=None):
        if self.is_final(period):
            raise ValueError('Pemilih awal data final terkunci. Buka untuk perbaikan terlebih dahulu.')
        old_values = copy.deepcopy(self.baselines)
        old_sources = copy.deepcopy(self.baseline_sources)
        self.baselines[period] = copy.deepcopy(values)
        self.baseline_sources[period] = copy.deepcopy(source or {'kind': 'manual'})
        try:
            self.save()
        except Exception:
            self.baselines, self.baseline_sources = old_values, old_sources
            raise

    def finalize(self, period, extracted_data, baseline, summary, metadata=None, *, note='', source_kind='file'):
        if self.is_final(period):
            raise ValueError('Periode ini sudah final. Buka untuk perbaikan sebelum menetapkan versi baru.')
        record = self.primary_record(period)
        if not record:
            raise ValueError('Pilih sumber utama untuk periode yang akan difinalkan.')
        if source_kind == 'file' and self.status(record) != 'Siap':
            raise ValueError('Berkas sumber berubah atau tidak tersedia. Tinjau ulang sebelum finalisasi.')
        if source_kind != 'file' and not self.can_use_final_seed(period):
            raise ValueError('Arsip final yang menjadi dasar perbaikan tidak tersedia.')
        if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in baseline.values()):
            raise ValueError('Pemilih awal harus berupa angka bulat nol atau positif.')
        if not baseline or sum(baseline.values()) <= 0 or self.baselines.get(period) != baseline:
            raise ValueError('Tetapkan pemilih awal sebelum finalisasi.')
        regions = summary.get('per_kec', {})
        incomplete = [item for item in quality_checks(extracted_data, regions) if item['status'] == 'Belum lengkap']
        if incomplete:
            raise ValueError('Rincian data belum lengkap. Periksa halaman Analisis & Saran sebelum finalisasi.')
        try:
            from app_profile import normalize_region_key
        except ImportError:
            def normalize_region_key(s):
                return "".join(ch for ch in (s or "").upper() if ch.isalnum())

        aktif_map = extracted_data.get('aktif', {})
        aktif_norm = {normalize_region_key(k): v for k, v in aktif_map.items()}
        base_norm = {normalize_region_key(k): v for k, v in baseline.items()}

        if not regions or {normalize_region_key(k) for k in aktif_map} != {normalize_region_key(k) for k in regions}:
            raise ValueError('Data kecamatan belum lengkap. Muat data seluruh kabupaten sebelum finalisasi.')
        if {normalize_region_key(k) for k in baseline} != {normalize_region_key(k) for k in regions}:
            raise ValueError('Rincian pemilih awal tidak sesuai dengan kecamatan yang dimuat.')
        def validate_counts(value):
            if isinstance(value, dict):
                for item in value.values():
                    validate_counts(item)
            elif isinstance(value, list):
                for item in value:
                    validate_counts(item)
            elif isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError('Rincian data harus berupa angka bulat nol atau positif.')
        for key in ('aktif', 'tms', 'baru_ubah', 'disabilitas'):
            validate_counts(extracted_data.get(key, {}))
        if summary.get('tot_kpu', 0) <= 0:
            raise ValueError('Jumlah pemilih belum tersedia untuk difinalkan.')
        for name, row in regions.items():
            for field in ('c3', 'total_kpu', 'total_baru', 'tms_sum', 'total_ubah', 'tps'):
                value = row.get(field)
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ValueError(f'Angka {field} untuk {name} tidak valid.')
            b_val = baseline.get(name, base_norm.get(normalize_region_key(name)))
            a_row = aktif_map.get(name, aktif_norm.get(normalize_region_key(name), {}))
            if b_val != row['c3'] or a_row.get('total') != row['total_kpu']:
                raise ValueError('Angka sumber dan hasil analisis berbeda. Muat ulang sebelum finalisasi.')
        if sum(row['total_kpu'] for row in regions.values()) != summary['tot_kpu']:
            raise ValueError('Jumlah kabupaten tidak sesuai dengan rincian kecamatan.')
        identifier = uuid.uuid4().hex
        snapshot = dict(id=identifier, period=period, revision=len(self.finals.get(period, [])) + 1,
            finalized_at=datetime.now(timezone(timedelta(hours=8))).isoformat(), note=note.strip(),
            source=dict(record_id=record['id'], path=record['path'], sha256=record['sha256'], kind=source_kind,
                        added_at=record.get('added_at')),
            baseline_source=copy.deepcopy(self.baseline_sources.get(period, {'kind': 'manual'})),
            extracted_data=copy.deepcopy(extracted_data), pemilih_awal_dict=copy.deepcopy(baseline),
            summary=copy.deepcopy(summary), parsed_metadata=copy.deepcopy(metadata or {}),
            analysis=analysis_from_summary(summary, period, record['path'], state='Final', final_id=identifier,
                                           extracted_data=extracted_data))
        snapshot['reopened_from'] = copy.deepcopy(self.reopened.get(period))
        had_period = period in self.finals
        old_reopened_entry = self.reopened.get(period)
        prev_forecast_len = len(self.forecasts)
        self.finals.setdefault(period, []).append(snapshot)
        self.reopened.pop(period, None)
        # Only future predictions are recorded. Backdated corrections cannot create a hindsight forecast.
        if not any(key > period for key in self.finals):
            history = [self.finals[key][-1]['analysis'] for key in sorted(self.finals) if key <= period][-8:]
            estimates = forecast(history)
            if estimates:
                self.forecasts.append(dict(origin_period=period,origin_final_id=identifier,
                    origin_revision=snapshot['revision'],created_at=snapshot['finalized_at'],model='linear_v1',
                    basis=[dict(period=item['period'],final_id=item['final_id']) for item in history],
                    last_actual=summary['tot_kpu'],estimates=estimates))
        try:
            self.save()
        except Exception:
            if had_period:
                self.finals[period].pop()
            else:
                self.finals.pop(period, None)
            if old_reopened_entry is not None:
                self.reopened[period] = old_reopened_entry
            else:
                self.reopened.pop(period, None)
            del self.forecasts[prev_forecast_len:]
            raise
        return copy.deepcopy(snapshot)

    def reopen(self, period, reason):
        if not self.is_final(period):
            raise ValueError('Pilih periode yang sudah final.')
        if not reason.strip():
            raise ValueError('Isi alasan membuka perbaikan.')
        self.reopened[period] = dict(reason=reason.strip(), opened_at=datetime.now(timezone(timedelta(hours=8))).isoformat(),
                                     previous_final_id=self.finals[period][-1]['id'])
        try:
            self.save()
        except Exception:
            self.reopened.pop(period, None)
            raise

    def get_district_note(self, period, region):
        entry = self.district_notes.get(period or '', {}).get(region or '')
        if not isinstance(entry, dict):
            return dict(status='Belum diperiksa', note='', ba_ref='', updated_at=None)
        return dict(
            status=entry.get('status', 'Belum diperiksa'),
            note=entry.get('note', ''),
            ba_ref=entry.get('ba_ref', ''),
            updated_at=entry.get('updated_at')
        )

    def set_district_note(self, period, region, status, note='', ba_ref=''):
        self.set_district_notes_bulk(period, {region: (status, note, ba_ref)})

    def set_district_notes_bulk(self, period, notes_map):
        """Simpan seluruh catatan tindak lanjut wilayah pada satu periode dalam satu operasi save."""
        if not period:
            raise ValueError('Periode harus dipilih.')
        if not notes_map:
            return
        old_notes = copy.deepcopy(self.district_notes)
        now_iso = datetime.now(timezone(timedelta(hours=8))).isoformat()
        bucket = self.district_notes.setdefault(period, {})
        for region, payload in notes_map.items():
            if not region:
                raise ValueError('Periode dan kecamatan harus dipilih.')
            if isinstance(payload, dict):
                status = str(payload.get('status', '') or '').strip()
                note = str(payload.get('note', '') or '').strip()
                ba_ref = str(payload.get('ba_ref', '') or '').strip()
            else:
                status, note, ba_ref = (str(x or '').strip() for x in payload)
            if (not status or status == 'Belum diperiksa') and not note and not ba_ref:
                bucket.pop(region, None)
            else:
                bucket[region] = dict(
                    status=status or 'Belum diperiksa',
                    note=note,
                    ba_ref=ba_ref,
                    updated_at=now_iso,
                )
        if not bucket:
            self.district_notes.pop(period, None)
        try:
            self.save()
        except Exception:
            self.district_notes = old_notes
            raise
