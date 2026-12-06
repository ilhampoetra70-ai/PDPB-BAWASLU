# -*- coding: utf-8 -*-
"""
Core engine Rekapitulasi PDPB Bawaslu (tanpa dependensi Tkinter / ReportLab).

Berisi parser berkas Sidalih (.mhtml/.html/.pdpb), kalkulasi volatilitas,
pembuat narasi laporan eksekutif, generator diagram laporan, serta eksportir
Excel (.xlsx) dan Word (.docx) dengan lazy import pustaka berat.
"""

import copy
from datetime import datetime
import email
import hashlib
import json
import os
import re
import statistics

from bs4 import BeautifulSoup

from data_analysis import (
    linear_fit,
    has_discrepancies,
    as_text as analysis_text,
    sections as analysis_sections,
)


BULAN_INDONESIA = {
    1: 'Januari', 2: 'Februari', 3: 'Maret', 4: 'April', 5: 'Mei', 6: 'Juni',
    7: 'Juli', 8: 'Agustus', 9: 'September', 10: 'Oktober', 11: 'November', 12: 'Desember',
}


def format_tanggal_indonesia(dt=None, include_time=True):
    """Memformat datetime objek menjadi string tanggal bahasa Indonesia resmi."""
    if dt is None:
        dt = datetime.now()
    tgl_str = f"{dt.day} {BULAN_INDONESIA.get(dt.month, '')} {dt.year}"
    if include_time:
        return f"{tgl_str}, Pukul {dt.strftime('%H:%M')} WITA"
    return tgl_str


# Default 12 Kecamatan Tojo Una-Una beserta baseline TW2 (126.323)
DEFAULT_KECAMATAN = [
    ('UNA UNA', 6150),
    ('TOGEAN', 7868),
    ('WALEA KEPULAUAN', 3986),
    ('AMPANA TETE', 21424),
    ('AMPANA KOTA', 16342),
    ('ULUBONGKA', 14851),
    ('TOJO BARAT', 9972),
    ('TOJO', 11253),
    ('WALEA BESAR', 3309),
    ('RATOLINDO', 22045),
    ('BATUDAKA', 4372),
    ('TALATAKO', 4751),
]

_SIDALIH_PARSE_CACHE = {}
_DATASET_SUMMARY_CACHE = {}


def parse_sidalih_file(file_path):
    """Membaca dan mem-parsing file MHTML atau HTML dari Sidalih KPU (dengan cache SHA-256)."""
    with open(file_path, 'rb') as f:
        content = f.read()

    digest = hashlib.sha256(content).hexdigest()
    cached = _SIDALIH_PARSE_CACHE.get(digest)
    if cached is not None:
        return copy.deepcopy(cached[0]), copy.deepcopy(cached[1])

    metadata = {'tahapan': '', 'lokasi': ''}
    tables_data = []

    html_content = None
    if file_path.lower().endswith('.mhtml') or b'From: <Saved by Blink>' in content[:200]:
        msg = email.message_from_bytes(content)
        for part in msg.walk():
            if part.get_content_type() == 'text/html':
                html_content = part.get_payload(decode=True)
                break
    if not html_content:
        html_content = content

    soup = BeautifulSoup(html_content, 'html.parser')
    lines = [line.strip() for line in soup.get_text('\n').splitlines() if line.strip()]

    for i, line in enumerate(lines):
        if 'Tahapan yang berlangsung saat ini:' in line:
            clean_t = line.replace('Tahapan yang berlangsung saat ini:', '').strip()
            if clean_t and clean_t != '[]':
                if 'PDPB' in clean_t:
                    clean_t = clean_t[clean_t.find('PDPB'):]
                metadata['tahapan'] = clean_t
        if 'LOKASI:' in line:
            loc = line.split('LOKASI:', 1)[1].strip()
            if not loc and i + 1 < len(lines):
                nxt = lines[i + 1].strip()
                if nxt and nxt.upper() not in {'KEMBALI', 'HOME'} and ':' not in nxt:
                    loc = nxt
            if loc:
                metadata['lokasi'] = loc

    for t in soup.find_all('table'):
        rows = []
        for tr in t.find_all('tr'):
            cells = [td.get_text(strip=True) for td in tr.find_all(['th', 'td'])]
            if cells:
                rows.append(cells)
        if rows:
            tables_data.append(rows)

    if len(_SIDALIH_PARSE_CACHE) > 32:
        _SIDALIH_PARSE_CACHE.clear()
    _SIDALIH_PARSE_CACHE[digest] = (copy.deepcopy(metadata), copy.deepcopy(tables_data))
    return metadata, tables_data


def extract_sidalih_tables(tables_data):
    """Read known table headings; preserve failed rows as explicit quality findings."""
    data = {key: {} for key in ('aktif', 'tms', 'baru_ubah', 'disabilitas')}
    quality = {'issues': [], 'reported_totals': {}}
    fields = {
        'aktif': ('tps', 'lk', 'pr', 'total'),
        'baru_ubah': ('baru_lk', 'baru_pr', 'ubah_lk', 'ubah_pr', 'total_baru', 'total_ubah'),
    }
    headers = {
        'aktif': [('tps', 'jumlahtps'), ('lk', 'lakilaki'), ('pr', 'perempuan'), ('total', 'jumlah')],
        'tms': [
            ('meninggal',), ('ganda',), ('dibawahumur',), ('pindahdomisili', 'pindah'),
            ('wna',), ('tni',), ('polri',), ('tpstidaksesuai', 'tps'), ('tms', 'totaltms'),
        ],
        'baru_ubah': [
            ('barulakilaki', 'barulk'), ('baruperempuan', 'barupr'),
            ('ubahlakilaki', 'ubahlk'), ('ubahperempuan', 'ubahpr'),
            ('totalbaru',), ('totalubah',),
        ],
        'disabilitas': [
            ('fisik',), ('intelektual',), ('mental',),
            ('sensorikwicara', 'wicara'), ('sensorikrungu', 'rungu'), ('sensoriknetra', 'netra'),
        ],
    }
    for table in tables_data:
        if not table:
            continue
        header = ' '.join(table[0]).lower()
        key = (
            'baru_ubah' if 'ubah' in header and 'baru' in header else
            'disabilitas' if 'fisik' in header and 'mental' in header else
            'tms' if 'meninggal' in header and 'ganda' in header else
            'aktif' if 'tps' in header and ('lk' in header or 'laki' in header) else None
        )
        if not key:
            continue
        count = {'aktif': 4, 'tms': 9, 'baru_ubah': 6, 'disabilitas': 6}[key]
        normalized = [re.sub(r'[^a-z0-9]', '', value.lower()) for value in table[0][1:]]
        col_indices = []
        for aliases in headers[key]:
            matched_idx = next((idx for idx, value in enumerate(normalized) if value in aliases), None)
            if matched_idx is None:
                break
            col_indices.append(matched_idx)
        if len(col_indices) != count or len(set(col_indices)) != count:
            quality['issues'].append(dict(
                status='Belum lengkap',
                region='Wilayah',
                check='Susunan kolom ' + key,
                detail='Judul atau urutan kolom tabel belum dikenali. Tabel tidak dipakai agar angka tidak tertukar.',
            ))
            continue
        req_len = max(col_indices) + 1
        for row in table[1:]:
            if not row:
                continue
            name = ' '.join(row[0].strip().upper().split())
            try:
                raw_cells = row[1:]
                if len(raw_cells) < req_len:
                    raise ValueError('Kolom angka belum lengkap.')
                values = []
                for idx in col_indices:
                    value = raw_cells[idx].strip().replace('\u00a0', '')
                    if not re.fullmatch(r'(?:\d+|\d{1,3}([.,])\d{3}(?:\1\d{3})*)', value):
                        raise ValueError('Ada angka kosong atau format angka tidak dikenali.')
                    values.append(int(value.replace(',', '').replace('.', '')))
                if name in ('TOTAL', 'JUMLAH', 'JUMLAH TOTAL') or name.startswith(('TOTAL ', 'JUMLAH ')):
                    quality['reported_totals'][key] = values
                    continue
                if name in data[key]:
                    raise ValueError('Nama wilayah muncul lebih dari sekali dalam tabel yang sama.')
                data[key][name] = dict(zip(fields[key], values)) if key in fields else values
                if key == 'disabilitas':
                    data[key][name].append(sum(values))
            except ValueError as exc:
                quality['issues'].append(dict(
                    status='Belum lengkap',
                    region=name or 'Wilayah',
                    check={'aktif': 'Pemilih aktif', 'tms': 'TMS', 'baru_ubah': 'Baru dan ubah data', 'disabilitas': 'Disabilitas'}[key],
                    detail=str(exc),
                ))
    data['_quality'] = quality
    return data


def detect_sidalih_period(file_path="", metadata=None):
    """Mendeteksi otomatis periode data berdasarkan metadata HTML atau nama file."""
    if file_path and "Baseline" in file_path:
        return "Baseline TW II (Juni 2026)"

    text_to_search = ""
    if metadata:
        text_to_search += " " + str(metadata.get('tahapan', '')) + " " + str(metadata.get('periode', '')) + " " + str(metadata.get('title', ''))
    if file_path:
        text_to_search += " " + os.path.basename(file_path)

    text_upper = text_to_search.upper()
    y_m = re.search(r'20\d\d', text_upper)
    year = int(y_m.group(0)) if y_m else 2026

    quarter = 0
    if any(k in text_upper for k in ["TRIWULAN 4", "TRIWULAN IV", "TW 4", "TW4", "TW-4", "DESEMBER"]):
        quarter = 4
    elif any(k in text_upper for k in ["TRIWULAN 3", "TRIWULAN III", "TW 3", "TW3", "TW-3", "SEPTEMBER"]):
        quarter = 3
    elif any(k in text_upper for k in ["TRIWULAN 2", "TRIWULAN II", "TW 2", "TW2", "TW-2", "JUNI"]):
        quarter = 2
    elif any(k in text_upper for k in ["TRIWULAN 1", "TRIWULAN I", "TW 1", "TW1", "TW-1", "MARET"]):
        quarter = 1

    months = {
        'JANUARI': 1, 'FEBRUARI': 2, 'MARET': 3, 'APRIL': 4, 'MEI': 5, 'JUNI': 6,
        'JULI': 7, 'AGUSTUS': 8, 'SEPTEMBER': 9, 'OKTOBER': 10, 'NOVEMBER': 11, 'DESEMBER': 12,
    }
    month = 0
    for m_name, m_num in months.items():
        if m_name in text_upper:
            month = m_num
            break

    if quarter == 0:
        if month in (1, 2, 3):
            quarter = 1
        elif month in (4, 5, 6):
            quarter = 2
        elif month in (7, 8, 9):
            quarter = 3
        elif month in (10, 11, 12):
            quarter = 4
        else:
            quarter = 3

    fn_upper = os.path.basename(file_path).upper() if file_path else ""
    d_m = re.search(r'(?<!TW\s)(?<!TRIWULAN\s)\b([1-3]?[0-9])\s+(JANUARI|FEBRUARI|MARET|APRIL|MEI|JUNI|JULI|AGUSTUS|SEPTEMBER|OKTOBER|NOVEMBER|DESEMBER)', fn_upper)
    day = int(d_m.group(1)) if d_m else 0

    q_roman = {1: 'I', 2: 'II', 3: 'III', 4: 'IV'}.get(quarter, 'III')
    q_month_name = {1: 'Maret', 2: 'Juni', 3: 'September', 4: 'Desember'}.get(quarter, 'September')

    if day > 0:
        return f"Triwulan {q_roman} ({day} {q_month_name} {year})"
    if "KOMISI PEMILIHAN UMUM" in fn_upper:
        return f"Triwulan {q_roman} (Sidalih Akhir {year})"
    return f"Triwulan {q_roman} ({q_month_name} {year})"


def get_period_sort_key(label, file_path=""):
    """Menghasilkan kunci urutan kronologis (tahun, bulan, hari, tie_breaker)."""
    text = (label + " " + file_path).upper()
    if 'BASELINE' in text:
        return (2026, 6, 30, 0)

    y_m = re.search(r'20\d\d', text)
    year = int(y_m.group(0)) if y_m else 2026

    months = {
        'JANUARI': 1, 'FEBRUARI': 2, 'MARET': 3, 'APRIL': 4, 'MEI': 5, 'JUNI': 6,
        'JULI': 7, 'AGUSTUS': 8, 'SEPTEMBER': 9, 'OKTOBER': 10, 'NOVEMBER': 11, 'DESEMBER': 12,
        'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MEI': 5, 'JUN': 6,
        'JUL': 7, 'AGT': 8, 'SEP': 9, 'OKT': 10, 'NOV': 11, 'DES': 12,
    }
    month = 0
    for m_name, m_num in months.items():
        if m_name in text:
            month = m_num
            break

    if month == 0:
        if 'TRIWULAN 4' in text or 'TRIWULAN IV' in text or 'TW 4' in text:
            month = 12
        elif 'TRIWULAN 3' in text or 'TRIWULAN III' in text or 'TW 3' in text:
            month = 9
        elif 'TRIWULAN 2' in text or 'TRIWULAN II' in text or 'TW 2' in text:
            month = 6
        elif 'TRIWULAN 1' in text or 'TRIWULAN I' in text or 'TW 1' in text:
            month = 3
        else:
            month = 9

    d_m = re.search(r'(?<!TW\s)(?<!TRIWULAN\s)\b([1-3]?[0-9])\s+(JANUARI|FEBRUARI|MARET|APRIL|MEI|JUNI|JULI|AGUSTUS|SEPTEMBER|OKTOBER|NOVEMBER|DESEMBER)', text)
    day = int(d_m.group(1)) if d_m else 28

    order_tie = 99 if 'AKHIR' in text else 0
    return (year, month, day, order_tie)


def calculate_ols_regression(x_vals, y_vals):
    """Menghitung OLS Linear Regression y = m*x + c beserta R^2 dan s_yx."""
    return linear_fit(x_vals, y_vals)


def parse_dataset_summary(file_path):
    """Membaca dan merangkum metrik satu berkas Sidalih atau snapshot .pdpb/.json."""
    with open(file_path, 'rb') as raw_f:
        file_digest = hashlib.sha256(raw_f.read()).hexdigest()
    cache_key = (os.path.normcase(os.path.abspath(file_path)), file_digest)
    cached_summary = _DATASET_SUMMARY_CACHE.get(cache_key)
    if cached_summary is not None:
        res = copy.deepcopy(cached_summary)
        res['file'] = file_path
        return res

    if file_path.lower().endswith(('.pdpb', '.json')):
        with open(file_path, 'r', encoding='utf-8') as f:
            snapshot = json.load(f)
        meta = {
            'tahapan': snapshot.get('periode', ''),
            'periode': snapshot.get('periode', ''),
            'title': snapshot.get('label', ''),
        }
        data = snapshot.get('extracted_data', {})
        period_lbl = snapshot.get('label', f"Revisi {detect_sidalih_period(file_path, meta)}")
        sort_k = get_period_sort_key(period_lbl, file_path)
    else:
        snapshot = {}
        meta, tbls = parse_sidalih_file(file_path)
        data = extract_sidalih_tables(tbls)
        period_lbl = detect_sidalih_period(file_path, meta)
        sort_k = get_period_sort_key(period_lbl, file_path)

    aktif_map = data.get('aktif', {})
    tms_map = data.get('tms', {})
    baru_map = data.get('baru_ubah', {}) or data.get('baru', {})
    dis_map = data.get('disabilitas', {})

    total_kpu = sum(d.get('total', 0) for d in aktif_map.values() if isinstance(d, dict))
    tot_lk = sum(d.get('lk', 0) for d in aktif_map.values() if isinstance(d, dict))
    tot_pr = sum(d.get('pr', 0) for d in aktif_map.values() if isinstance(d, dict))
    tot_tps = sum(d.get('tps', 0) for d in aktif_map.values() if isinstance(d, dict))

    tot_baru = sum(
        d.get('total_baru', 0) if isinstance(d, dict) else (d[4] if isinstance(d, list) and len(d) > 4 else 0)
        for d in baru_map.values()
    )
    tot_ubah = sum(
        d.get('total_ubah', 0) if isinstance(d, dict) else (d[5] if isinstance(d, list) and len(d) > 5 else 0)
        for d in baru_map.values()
    )

    tot_tms = sum(sum(t[:8]) for t in tms_map.values())
    tot_meninggal = sum(t[0] for t in tms_map.values() if len(t) > 0)
    tot_pindah = sum(t[3] for t in tms_map.values() if len(t) > 3)
    tot_ganda = sum(t[1] for t in tms_map.values() if len(t) > 1)
    tot_disabilitas = sum(sum(d[:6]) for d in dis_map.values())

    per_kec = {}
    region_names = list(dict.fromkeys([
        *aktif_map.keys(), *tms_map.keys(),
        *baru_map.keys(), *dis_map.keys(),
    ])) or [k for k, _ in DEFAULT_KECAMATAN]
    for kec in region_names:
        a = aktif_map.get(kec, {})
        if not isinstance(a, dict):
            a = {}
        raw_b = baru_map.get(kec, {})
        if isinstance(raw_b, dict):
            b = raw_b
        elif isinstance(raw_b, list):
            vals_b = (raw_b + [0] * 6)[:6]
            b = {'total_baru': vals_b[4], 'total_ubah': vals_b[5]}
        else:
            b = {}
        t = tms_map.get(kec, [0] * 9)
        d = dis_map.get(kec, [0] * 7)

        kpu_val = a.get('total', 0)
        tps_val = a.get('tps', 0)
        baru_val = b.get('total_baru', 0)
        ubah_val = b.get('total_ubah', 0)
        tms_val = sum(t[:8])
        dis_val = sum(d[:6])

        per_kec[kec] = {
            'aktif': kpu_val,
            'lk': a.get('lk', 0),
            'pr': a.get('pr', 0),
            'tps': tps_val,
            'baru': baru_val,
            'ubah': ubah_val,
            'tms': tms_val,
            'meninggal': t[0] if len(t) > 0 else 0,
            'pindah': t[3] if len(t) > 3 else 0,
            'ganda': t[1] if len(t) > 1 else 0,
            'disabilitas': dis_val,
            'dis_list': d,
            'rata_tps': (kpu_val / max(1, tps_val)) if tps_val > 0 else 0,
            'presence': {table: kec in data.get(table, {}) for table in ('aktif', 'tms', 'baru_ubah', 'disabilitas')},
            'tms_cats': list(t[:8]),
        }
        if file_path.lower().endswith(('.pdpb', '.json')) and kec in snapshot.get('pemilih_awal_dict', {}):
            per_kec[kec]['awal'] = snapshot['pemilih_awal_dict'][kec]

    result_dict = {
        'file': file_path,
        'label': period_lbl,
        'sort_key': sort_k,
        'metadata': meta,
        'total_kpu': total_kpu,
        'tot_lk': tot_lk,
        'tot_pr': tot_pr,
        'tot_tps': tot_tps,
        'tot_baru': tot_baru,
        'tot_ubah': tot_ubah,
        'tot_tms': tot_tms,
        'tot_meninggal': tot_meninggal,
        'tot_pindah': tot_pindah,
        'tot_ganda': tot_ganda,
        'tot_disabilitas': tot_disabilitas,
        'per_kec': per_kec,
    }
    if len(_DATASET_SUMMARY_CACHE) > 32:
        _DATASET_SUMMARY_CACHE.clear()
    _DATASET_SUMMARY_CACHE[cache_key] = copy.deepcopy(result_dict)
    return result_dict


def synthesize_baseline_summary(pemilih_awal_dict, label="Baseline TW II (Juni 2026)"):
    """Membuat objek dataset sintetis dari data baseline pemilih awal (TW2)."""
    total_val = sum(pemilih_awal_dict.values())
    per_kec = {}
    for kec, default_val in DEFAULT_KECAMATAN:
        v = pemilih_awal_dict.get(kec, default_val)
        per_kec[kec] = {
            'aktif': v, 'lk': 0, 'pr': 0, 'tps': 0,
            'baru': 0, 'ubah': 0, 'tms': 0,
            'meninggal': 0, 'pindah': 0, 'ganda': 0,
            'disabilitas': 0, 'dis_list': [0] * 7, 'rata_tps': 0,
        }
    return {
        'file': "(Baseline Berita Acara)",
        'label': label,
        'sort_key': (2026, 6, 30, 0),
        'metadata': {'tahapan': label},
        'total_kpu': total_val,
        'tot_lk': 0, 'tot_pr': 0, 'tot_tps': 0,
        'tot_baru': 0, 'tot_ubah': 0, 'tot_tms': 0,
        'tot_meninggal': 0, 'tot_pindah': 0, 'tot_ganda': 0,
        'tot_disabilitas': 0,
        'per_kec': per_kec,
    }


def get_short_names(kec_names):
    """Menyingkat nama wilayah agar label sumbu grafik tidak tumpang tindih."""
    return [
        k.replace('WALEA KEPULAUAN', 'WALKAP')
         .replace('AMPANA ', 'AMP. ')
         .replace('WALEA BESAR', 'WALBES')
         .replace('TOJO ', 'TJ. ')
        for k in kec_names
    ]


def _resolve_profile(app_profile=None):
    if app_profile is not None:
        return app_profile
    from app_profile import default_profile
    return default_profile()


def _resolve_regions(summary_stats, app_profile=None, regions=None):
    if regions:
        return list(regions)
    st = summary_stats or {}
    if st.get('kec_names'):
        return list(st['kec_names'])
    if st.get('per_kec'):
        return list(st['per_kec'].keys())
    prof = _resolve_profile(app_profile)
    if prof.expected_regions:
        return list(prof.expected_regions)
    return [k for k, _ in DEFAULT_KECAMATAN]


def calculate_volatility_dataset(summary_stats, slice_data=None, regions=None):
    """Menghitung metrik volatilitas mutasi kotor, indeks aktivitas, dan kuadran kerawanan."""
    st = summary_stats
    if not st or not st.get('per_kec'):
        return {}

    results = {}
    if slice_data and len(slice_data) >= 2:
        base_d = slice_data[0]
        target_d = slice_data[-1]
        active_regions = regions or list(st.get('per_kec', {}).keys()) or [k for k, _ in DEFAULT_KECAMATAN]
        for kec in active_regions:
            kb = base_d['per_kec'].get(kec, {})
            kt = target_d['per_kec'].get(kec, {})
            aktif_curr = kt.get('aktif', 0)
            aktif_prev = kt.get('awal', kb.get('aktif', 0))
            baru = kt.get('baru', 0)
            tms = kt.get('tms', 0)
            ubah = kt.get('ubah', 0)

            delta_aktif = baru - tms
            net_growth_pct = (delta_aktif / max(1, aktif_prev)) * 100
            gross_mutasi = baru + tms
            total_aktivitas = baru + tms + ubah
            churn_rate = (gross_mutasi / max(1, aktif_curr)) * 100
            activity_index = (total_aktivitas / max(1, aktif_curr)) * 100
            turnover_ratio = baru / max(1, tms)

            results[kec] = {
                'aktif': aktif_curr, 'aktif_prev': aktif_prev,
                'baru': baru, 'tms': tms, 'ubah': ubah,
                'delta_aktif': delta_aktif, 'net_growth_pct': net_growth_pct,
                'gross_mutasi': gross_mutasi, 'total_aktivitas': total_aktivitas,
                'churn_rate': churn_rate, 'activity_index': activity_index,
                'turnover_ratio': turnover_ratio, 'tps': kt.get('tps', 0),
            }
    else:
        for kec, kd in st['per_kec'].items():
            aktif_curr = kd.get('total_kpu', kd.get('aktif', 0))
            c3 = kd.get('c3', kd.get('aktif_prev', aktif_curr))
            baru = kd.get('total_baru', kd.get('baru', 0))
            tms = kd.get('tms_sum', kd.get('tms', 0))
            ubah = kd.get('total_ubah', kd.get('ubah', 0))

            delta_aktif = baru - tms
            net_growth_pct = (delta_aktif / max(1, c3)) * 100
            gross_mutasi = baru + tms
            total_aktivitas = baru + tms + ubah
            churn_rate = (gross_mutasi / max(1, aktif_curr)) * 100
            activity_index = (total_aktivitas / max(1, aktif_curr)) * 100
            turnover_ratio = baru / max(1, tms)

            results[kec] = {
                'aktif': aktif_curr, 'aktif_prev': c3,
                'baru': baru, 'tms': tms, 'ubah': ubah,
                'delta_aktif': delta_aktif, 'net_growth_pct': net_growth_pct,
                'gross_mutasi': gross_mutasi, 'total_aktivitas': total_aktivitas,
                'churn_rate': churn_rate, 'activity_index': activity_index,
                'turnover_ratio': turnover_ratio, 'tps': kd.get('tps', 0),
            }

    if results:
        rates = [d['churn_rate'] for d in results.values()]
        mean_rate = sum(rates) / len(rates)
        median_rate = statistics.median(rates)

        for d in results.values():
            cr = d['churn_rate']
            net_g = d['net_growth_pct']
            if cr == 0:
                d['tier'], d['tier_code'], d['color'] = 'Tidak ada penambahan/pencoretan', 'LOW', '#107C41'
            elif cr >= mean_rate * 1.20:
                d['tier'], d['tier_code'], d['color'] = 'Perubahan tinggi', 'HIGH', '#C62828'
            elif cr >= mean_rate * 0.75:
                d['tier'], d['tier_code'], d['color'] = 'Perubahan sedang', 'MEDIUM', '#ED6C02'
            else:
                d['tier'], d['tier_code'], d['color'] = 'Perubahan rendah', 'LOW', '#107C41'

            if cr > 0 and cr >= median_rate:
                if net_g >= 0:
                    d['quadrant'] = 'Tinggi, bertambah'
                    d['quadrant_desc'] = 'Penambahan dan pencoretan relatif tinggi; jumlah bersih tetap atau bertambah. Periksa dokumen pemilih baru.'
                    d['q_code'] = 'Q1'
                else:
                    d['quadrant'] = 'Tinggi, berkurang'
                    d['quadrant_desc'] = 'Penambahan dan pencoretan relatif tinggi; jumlah bersih berkurang. Periksa dasar pencoretan.'
                    d['q_code'] = 'Q2'
            else:
                if net_g < 0:
                    d['quadrant'] = 'Rendah, berkurang'
                    d['quadrant_desc'] = 'Penambahan dan pencoretan relatif rendah; jumlah bersih berkurang. Lakukan pemeriksaan rutin.'
                    d['q_code'] = 'Q3'
                else:
                    d['quadrant'] = 'Rendah, tetap/bertambah'
                    d['quadrant_desc'] = 'Penambahan dan pencoretan relatif rendah; jumlah bersih tetap atau bertambah. Lakukan pemeriksaan rutin.'
                    d['q_code'] = 'Q4'

    return results


def generate_report_diagrams_files(
    summary_stats,
    out_dir,
    *,
    app_profile=None,
    timeline_datasets=None,
    periode_label="",
    require_consecutive_periods=False,
):
    """Menghasilkan 4-5 diagram PNG resolusi tinggi (250 DPI) untuk laporan Word."""
    import matplotlib.pyplot as plt

    rc_overrides = {
        'font.sans-serif': 'Arial',
        'axes.edgecolor': '#CBD5E1',
        'axes.linewidth': 0.8,
    }
    st = summary_stats
    prof = _resolve_profile(app_profile)
    per_kec = st.get('per_kec', {})
    kec_names = _resolve_regions(st, prof)
    tot_tms = st.get('tot_tms', 0)
    tot_tms_cats = st.get('tot_tms_cats', [0] * 9)
    tot_dis_cats = st.get('tot_dis_cats', [0] * 7)
    tot_disabilitas = tot_dis_cats[6] if len(tot_dis_cats) > 6 else sum(tot_dis_cats[:6])
    paths = {}
    can_project = True

    with plt.rc_context(rc_overrides):
        # 1. DIAGRAM 1: Dinamika Mutasi & Komposisi TMS
        fig1, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.0, 3.4), dpi=250, gridspec_kw={'width_ratios': [1.35, 1.0]})
        try:
            fig1.patch.set_facecolor('#FFFFFF')
            y_pos = range(len(kec_names))
            baru_vals = [per_kec[k].get('total_baru', per_kec[k].get('baru', 0)) for k in kec_names]
            tms_vals = [per_kec[k].get('tms_sum', per_kec[k].get('tms', 0)) for k in kec_names]
            bar_h = 0.38
            ax1.barh([p + bar_h / 2 for p in y_pos], baru_vals, height=bar_h, color='#107C41', label='Pemilih Baru', alpha=0.9)
            ax1.barh([p - bar_h / 2 for p in y_pos], tms_vals, height=bar_h, color='#D83B01', label='Pemilih TMS', alpha=0.85)
            ax1.set_yticks(y_pos)
            ax1.set_yticklabels(kec_names, fontsize=7.2)
            ax1.set_xlabel("Jumlah Pemilih", fontsize=7.5, fontweight='bold', color='#1E293B')
            ax1.set_title(f"Mutasi Pemilih per {prof.sub_unit_label} (Baru vs TMS)", fontsize=8.5, fontweight='bold', color='#0F2C59', pad=8)
            ax1.grid(axis='x', linestyle='--', alpha=0.35)
            ax1.legend(loc='lower right', fontsize=7.0, framealpha=0.9)
            ax1.set_facecolor('#FAFAFA')

            if tot_tms > 0:
                tms_lbls = ['Meninggal', 'Pindah', 'Ganda', 'Bwh Umur', 'Lainnya']
                m_val = st.get('tot_meninggal', 0)
                p_val = st.get('tot_pindah', 0)
                g_val = st.get('tot_ganda', 0)
                u_val = tot_tms_cats[2] if len(tot_tms_cats) > 2 else 0
                o_val = sum(tot_tms_cats[4:8]) if len(tot_tms_cats) > 7 else 0
                vals = [m_val, p_val, g_val, u_val, o_val]
                pie_colors = ['#0F2C59', '#1F497D', '#2563EB', '#F59E0B', '#94A3B8']
                p_vals, p_lbls, p_cols = [], [], []
                for v, l, c in zip(vals, tms_lbls, pie_colors):
                    if v > 0:
                        p_vals.append(v)
                        p_lbls.append(f"{l}\n({v:,})")
                        p_cols.append(c)
                if p_vals:
                    _, _, autotexts = ax2.pie(
                        p_vals, labels=p_lbls, colors=p_cols, autopct='%1.1f%%',
                        startangle=140, pctdistance=0.72,
                        textprops={'fontsize': 6.8, 'color': '#1E293B'},
                        wedgeprops=dict(width=0.48, edgecolor='#FFFFFF', linewidth=1.5),
                    )
                    for autotext in autotexts:
                        autotext.set_color('#FFFFFF')
                        autotext.set_fontweight('bold')
                        autotext.set_fontsize(6.5)
                    ax2.set_title("Komposisi Alasan TMS", fontsize=8.5, fontweight='bold', color='#0F2C59', pad=8)
            else:
                ax2.text(0.5, 0.5, "Tidak ada data TMS", ha='center', va='center')

            fig1.tight_layout()
            p1 = os.path.join(out_dir, 'diagram_mutasi.png')
            fig1.savefig(p1, dpi=250, bbox_inches='tight', facecolor='#FFFFFF')
            paths['mutasi'] = p1
        finally:
            plt.close(fig1)

        # 2. DIAGRAM 2: Ragam Disabilitas & Sebaran Wilayah
        fig2, (ax2_1, ax2_2) = plt.subplots(1, 2, figsize=(8.0, 3.2), dpi=250, gridspec_kw={'width_ratios': [1.1, 1.0]})
        try:
            fig2.patch.set_facecolor('#FFFFFF')
            dis_names = ['Fisik', 'Intelektual', 'Mental', 'Wicara', 'Rungu', 'Netra']
            dis_counts = tot_dis_cats[:6]
            y_pos_dis = range(len(dis_names))
            ax2_1.barh(y_pos_dis, dis_counts, color='#1F497D', height=0.55, alpha=0.9)
            ax2_1.set_yticks(y_pos_dis)
            ax2_1.set_yticklabels(dis_names, fontsize=7.2)
            ax2_1.set_xlabel("Jumlah Pemilih", fontsize=7.5, fontweight='bold', color='#1E293B')
            ax2_1.set_title("Distribusi 6 Ragam Disabilitas", fontsize=8.5, fontweight='bold', color='#0F2C59', pad=8)
            ax2_1.grid(axis='x', linestyle='--', alpha=0.35)
            ax2_1.set_facecolor('#FAFAFA')
            for idx, val in enumerate(dis_counts):
                pct = (val / tot_disabilitas * 100) if tot_disabilitas > 0 else 0
                ax2_1.annotate(f"{val:,} ({pct:.1f}%)", (val, idx), xytext=(4, 0), textcoords="offset points",
                               va='center', fontsize=6.8, fontweight='bold', color='#1F497D')
            ax2_1.margins(x=0.25)

            dis_ranked = sorted(
                [(k, v['dis_list'][6] if len(v.get('dis_list', [])) > 6 else sum(v.get('dis_list', [])[:6])) for k, v in per_kec.items()],
                key=lambda x: x[1], reverse=True,
            )[:5]
            d_top_kecs = [k for k, _ in reversed(dis_ranked)]
            d_top_vals = [v for _, v in reversed(dis_ranked)]
            ax2_2.barh(range(len(d_top_kecs)), d_top_vals, color='#0288D1', height=0.55, alpha=0.88)
            ax2_2.set_yticks(range(len(d_top_kecs)))
            ax2_2.set_yticklabels(d_top_kecs, fontsize=7.2)
            ax2_2.set_xlabel("Jumlah Pemilih Disabilitas", fontsize=7.5, fontweight='bold', color='#1E293B')
            ax2_2.set_title("5 Wilayah Konsentrasi Disabilitas", fontsize=8.5, fontweight='bold', color='#0F2C59', pad=8)
            ax2_2.grid(axis='x', linestyle='--', alpha=0.35)
            ax2_2.set_facecolor('#FAFAFA')
            for idx, val in enumerate(d_top_vals):
                ax2_2.annotate(f"{val:,}", (val, idx), xytext=(4, 0), textcoords="offset points",
                               va='center', fontsize=6.8, fontweight='bold', color='#0288D1')
            ax2_2.margins(x=0.20)
            fig2.tight_layout()
            p2 = os.path.join(out_dir, 'diagram_disabilitas.png')
            fig2.savefig(p2, dpi=250, bbox_inches='tight', facecolor='#FFFFFF')
            paths['disabilitas'] = p2
        finally:
            plt.close(fig2)

        # 3. DIAGRAM 3: Beban Kepadatan TPS
        fig3, ax3 = plt.subplots(figsize=(8.0, 3.2), dpi=250)
        try:
            fig3.patch.set_facecolor('#FFFFFF')
            tps_ranked = sorted(
                [(k, v.get('total_kpu', v.get('aktif', 0)), v.get('tps', 0), (v.get('total_kpu', v.get('aktif', 0)) / max(1, v.get('tps', 0)))) for k, v in per_kec.items()],
                key=lambda x: x[3], reverse=True,
            )
            t_kecs = [k for k, *_ in tps_ranked]
            t_dens = [d for _, _, _, d in tps_ranked]
            t_cnts = [cnt for _, _, cnt, _ in tps_ranked]
            bar_colors = ['#DC2626' if v > 500 else ('#D97706' if v > 300 else '#0F2C59') for v in t_dens]
            x_pos = range(len(t_kecs))
            bars = ax3.bar(x_pos, t_dens, color=bar_colors, width=0.62, alpha=0.9)
            ax3.set_xticks(x_pos)
            ax3.set_xticklabels(t_kecs, fontsize=6.8, rotation=25, ha='right')
            ax3.set_ylabel("Rerata Pemilih / TPS", fontsize=7.5, fontweight='bold', color='#1E293B')
            ax3.set_title("Kepadatan Rata-rata Pemilih per TPS (Acuan Pemilu 300 & Pilkada 500)", fontsize=8.5, fontweight='bold', color='#0F2C59', pad=8)
            ax3.grid(axis='y', linestyle='--', alpha=0.35)
            ax3.set_facecolor('#FAFAFA')
            ax3.axhline(300, color='#2563EB', linestyle='--', linewidth=1.1, label='Acuan Pemilu (300/TPS)')
            ax3.axhline(500, color='#DC2626', linestyle='--', linewidth=1.2, label='Acuan Pilkada (500/TPS)')
            for bar, val, tps in zip(bars, t_dens, t_cnts):
                ax3.annotate(f"{val:.1f}\n({tps} TPS)", xy=(bar.get_x() + bar.get_width() / 2, val),
                             xytext=(0, 4), textcoords="offset points", ha='center', va='bottom',
                             fontsize=6.2, fontweight='bold', color='#1E293B')
            ax3.margins(y=0.22)
            ax3.legend(loc='upper right', fontsize=6.8, framealpha=0.9)
            fig3.tight_layout()
            p3 = os.path.join(out_dir, 'diagram_tps.png')
            fig3.savefig(p3, dpi=250, bbox_inches='tight', facecolor='#FFFFFF')
            paths['tps'] = p3
        finally:
            plt.close(fig3)

        # 4. DIAGRAM 4: Tren Waktu & Proyeksi 3 Skenario
        fig4, ax4 = plt.subplots(figsize=(8.0, 3.2), dpi=250)
        try:
            fig4.patch.set_facecolor('#FFFFFF')
            strict_periods = bool(require_consecutive_periods)
            t_data = list(timeline_datasets) if timeline_datasets and (len(timeline_datasets) >= 2 or strict_periods) else []
            if not t_data:
                lbl_now = (periode_label or '').strip() or 'Realisasi Berjalan'
                t_data = ([{'label': lbl_now, 'total_kpu': st.get('tot_kpu', 0)}] if strict_periods else [
                    {'label': 'Baseline BA TW II (Juni 2026)', 'total_kpu': st.get('tot_c3', 0)},
                    {'label': lbl_now, 'total_kpu': st.get('tot_kpu', 0)},
                ])
            n_pts = len(t_data)
            hist_x = list(range(n_pts))
            if strict_periods and all('sort_key' in d for d in t_data):
                quarter_ids = [d['sort_key'][0] * 4 + (d['sort_key'][1] - 1) // 3 for d in t_data]
                hist_x = [q - quarter_ids[0] for q in quarter_ids]
            else:
                quarter_ids = []
            can_project = not strict_periods or (
                n_pts >= 2 and len(quarter_ids) == n_pts and all(b - a == 1 for a, b in zip(quarter_ids, quarter_ids[1:]))
            )
            if strict_periods:
                from data_analysis import forecast
                can_project = forecast(t_data) is not None
            hist_y = [d.get('total_kpu', 0) for d in t_data]
            m, c, r2, s_yx = calculate_ols_regression(hist_x, hist_y) if can_project else (0, 0, 0, 0)
            step_growth = hist_y[-1] - hist_y[-2] if n_pts >= 2 else (hist_y[-1] * 0.005)
            proj_mod_1 = int(round(m * n_pts + c))
            proj_mod_2 = int(round(m * (n_pts + 1) + c))
            band = max(abs(step_growth) * 0.5, s_yx * 1.5, 50.0)
            proj_agr_1 = int(round(proj_mod_1 + band))
            proj_kons_1 = int(round(proj_mod_1 - band))
            proj_agr_2 = int(round(proj_mod_2 + band * 1.4))
            proj_kons_2 = int(round(proj_mod_2 - band * 1.4))
            if strict_periods and can_project:
                from data_analysis import projection_scenarios
                proj_kons_1, proj_mod_1, proj_agr_1, proj_kons_2, proj_mod_2, proj_agr_2 = projection_scenarios(m, c, s_yx, n_pts)

            short_lbls = [
                d['label'].replace("Triwulan ", "TW ").replace(" (September 2026)", " (Sep)").replace(" (Juni 2026)", " (Jun)").replace("Baseline ", "")
                for d in t_data
            ]
            if strict_periods and quarter_ids:
                actual_labels = dict(zip(quarter_ids, short_lbls))
                short_lbls = [actual_labels.get(q, f"Jeda TW {q % 4 + 1} {q // 4}") for q in range(quarter_ids[0], quarter_ids[-1] + 1)]
            if strict_periods:
                for i in range(n_pts - 1):
                    if hist_x[i + 1] - hist_x[i] == 1:
                        ax4.plot(hist_x[i:i + 2], hist_y[i:i + 2], color='#0F2C59', linewidth=2.4)
                ax4.scatter(hist_x, hist_y, color='#0F2C59', label='Realisasi Historis')
            else:
                ax4.plot(hist_x, hist_y, color='#0F2C59', linewidth=2.4, marker='o', markersize=6, label='Realisasi Historis')

            px = [hist_x[-1], hist_x[-1] + 1, hist_x[-1] + 2]
            if can_project:
                p_mod = [hist_y[-1], proj_mod_1, proj_mod_2]
                p_agr = [hist_y[-1], proj_agr_1, proj_agr_2]
                p_kons = [hist_y[-1], proj_kons_1, proj_kons_2]
                ax4.plot(px, p_mod, color='#0288D1', linewidth=1.8, linestyle='--', marker='o', markersize=5, label=f'Moderat ({proj_mod_1:,})')
                ax4.plot(px, p_agr, color='#107C41', linewidth=1.4, linestyle=':', marker='^', markersize=4.5, label=f'Agresif ({proj_agr_1:,})')
                ax4.plot(px, p_kons, color='#D83B01', linewidth=1.4, linestyle=':', marker='v', markersize=4.5, label=f'Konservatif ({proj_kons_1:,})')
                ax4.fill_between(px, p_kons, p_agr, color='#0288D1', alpha=0.12, label='Rentang Kepercayaan Estimasi')

            all_x = list(range(hist_x[-1] + (3 if can_project else 1)))
            all_lbls = short_lbls + (['Proyeksi (T+1)', 'Proyeksi (T+2)'] if can_project else [])
            ax4.set_xticks(all_x)
            ax4.set_xticklabels(all_lbls, fontsize=7.0, rotation=15, ha='right')
            ax4.set_ylabel("Jumlah Pemilih", fontsize=7.5, fontweight='bold', color='#1E293B')
            ax4.set_title(
                f"Model Regresi Tren Deret Waktu & Proyeksi Pertumbuhan (Model OLS R²: {r2:.3f})"
                if can_project else "Tren historis: proyeksi menunggu triwulan berurutan",
                fontsize=8.5, fontweight='bold', color='#0F2C59', pad=8,
            )
            ax4.grid(axis='both', linestyle='--', alpha=0.35)
            ax4.set_facecolor('#FAFAFA')
            for i, val in enumerate(hist_y):
                ax4.annotate(f"{val:,}", (hist_x[i], val), xytext=(0, 5), textcoords="offset points",
                             ha='center', fontsize=6.8, fontweight='bold', color='#0F2C59')
            if can_project:
                ax4.annotate(f"{proj_mod_1:,}", (px[1], proj_mod_1), xytext=(0, 5), textcoords="offset points",
                             ha='center', fontsize=6.8, fontweight='bold', color='#0288D1')
                ax4.annotate(f"{proj_mod_2:,}", (px[2], proj_mod_2), xytext=(0, 5), textcoords="offset points",
                             ha='center', fontsize=6.8, fontweight='bold', color='#0288D1')
            ax4.margins(x=0.06, y=0.18)
            ax4.legend(loc='upper left', fontsize=6.8, framealpha=0.9)
            fig4.tight_layout()
            p4 = os.path.join(out_dir, 'diagram_proyeksi.png')
            fig4.savefig(p4, dpi=250, bbox_inches='tight', facecolor='#FFFFFF')
            paths['proyeksi'] = p4
        finally:
            plt.close(fig4)

        # 5. DIAGRAM 5: Volatilitas Mutasi & Matriks Kuadran
        vol_d = calculate_volatility_dataset(st)
        if vol_d:
            fig5, (ax5_1, ax5_2) = plt.subplots(1, 2, figsize=(8.0, 3.2), dpi=250, gridspec_kw={'width_ratios': [1.15, 1.0]})
            try:
                fig5.patch.set_facecolor('#FFFFFF')
                s_vol = sorted(vol_d.items(), key=lambda x: x[1]['churn_rate'], reverse=True)
                k_names_v = [get_short_names([k])[0] for k, _ in reversed(s_vol)]
                k_rates_v = [d['churn_rate'] for _, d in reversed(s_vol)]
                k_cols_v = [d['color'] for _, d in reversed(s_vol)]
                y_pv = range(len(k_names_v))
                tot_act = sum(d['aktif'] for _, d in s_vol)
                tot_mut = sum(d['gross_mutasi'] for _, d in s_vol)
                kab_cr = (tot_mut / max(1, tot_act)) * 100
                bars_v = ax5_1.barh(y_pv, k_rates_v, color=k_cols_v, height=0.60, alpha=0.88)
                ax5_1.set_yticks(y_pv)
                ax5_1.set_yticklabels(k_names_v, fontsize=7.0)
                ax5_1.axvline(kab_cr, color='#0F2C59', linestyle='--', linewidth=0.9, label=f'Rerata ({kab_cr:.2f}%)')
                ax5_1.margins(x=0.25, y=0.04)
                ax5_1.grid(axis='x', linestyle='--', alpha=0.35)
                ax5_1.set_facecolor('#FAFAFA')
                ax5_1.set_xlabel("Tingkat Volatilitas Mutasi (% Churn)", fontsize=7.2, fontweight='bold', color='#1E293B')
                ax5_1.set_title("Peringkat Laju Volatilitas Mutasi Kotor (% Churn)", fontsize=8.2, fontweight='bold', color='#0F2C59', pad=6)
                ax5_1.legend(loc='lower right', fontsize=6.5, frameon=True)
                for b_item, r_val, (_, dv) in zip(bars_v, k_rates_v, reversed(s_vol)):
                    ax5_1.annotate(f"{r_val:.2f}% ({dv['gross_mutasi']:,})",
                                   xy=(b_item.get_width(), b_item.get_y() + b_item.get_height() / 2),
                                   xytext=(3, 0), textcoords="offset points", ha='left', va='center',
                                   fontsize=6.2, fontweight='bold', color=dv['color'])

                xs_v = [d['net_growth_pct'] for _, d in s_vol]
                ys_v = [d['churn_rate'] for _, d in s_vol]
                sizes_v = [max(35, min(180, (d['aktif'] / max(1, tot_act)) * 450)) for _, d in s_vol]
                cols_v = [d['color'] for _, d in s_vol]
                ax5_2.scatter(xs_v, ys_v, s=sizes_v, c=cols_v, alpha=0.85, edgecolors='#0F2C59', linewidth=0.7)
                med_y_v = statistics.median(ys_v)
                ax5_2.axvline(0, color='#64748B', linestyle='--', linewidth=0.8)
                ax5_2.axhline(med_y_v, color='#64748B', linestyle='--', linewidth=0.8)
                min_x_v = min(min(xs_v) - 0.4, -0.5)
                max_x_v = max(max(xs_v) + 0.4, 0.5)
                min_y_v = min(ys_v) * 0.75
                max_y_v = max(ys_v) * 1.15
                ax5_2.set_xlim(min_x_v, max_x_v)
                ax5_2.set_ylim(min_y_v, max_y_v)
                ax5_2.text(max_x_v * 0.95, max_y_v * 0.96, "Q1: Ekspansif Dinamis", ha='right', va='top', fontsize=6.0, fontweight='bold', color='#107C41')
                ax5_2.text(min_x_v * 0.95, max_y_v * 0.96, "Q2: Pembersihan Agresif", ha='left', va='top', fontsize=6.0, fontweight='bold', color='#C62828')
                ax5_2.text(min_x_v * 0.95, min_y_v * 1.08, "Q3: Erosi Pasif", ha='left', va='bottom', fontsize=6.0, fontweight='bold', color='#D83B01')
                ax5_2.text(max_x_v * 0.95, min_y_v * 1.08, "Q4: Konsolidasi Stabil", ha='right', va='bottom', fontsize=6.0, fontweight='bold', color='#0288D1')
                for reg_k, dv in s_vol:
                    ax5_2.annotate(get_short_names([reg_k])[0], (dv['net_growth_pct'], dv['churn_rate']),
                                   xytext=(0, 3), textcoords="offset points", ha='center', fontsize=6.0, fontweight='bold', color='#0F2C59')
                ax5_2.set_xlabel("Pertumbuhan Bersih Net Growth (%)", fontsize=7.2, fontweight='bold', color='#1E293B')
                ax5_2.set_ylabel("Volatilitas Mutasi (% Churn)", fontsize=7.2, fontweight='bold', color='#1E293B')
                ax5_2.set_title("Matriks Kuadran Tipologi Kerawanan", fontsize=8.2, fontweight='bold', color='#0F2C59', pad=6)
                ax5_2.grid(True, linestyle='--', alpha=0.35)
                ax5_2.set_facecolor('#FAFAFA')
                fig5.tight_layout()
                p5 = os.path.join(out_dir, 'diagram_volatilitas.png')
                fig5.savefig(p5, dpi=250, bbox_inches='tight', facecolor='#FFFFFF')
                paths['volatilitas'] = p5
            finally:
                plt.close(fig5)

    metrics = (m, c, r2, s_yx, proj_kons_1, proj_mod_1, proj_agr_1, proj_kons_2, proj_mod_2, proj_agr_2)
    return paths, metrics, can_project


def build_python_docx_file(
    docx_path,
    summary_stats,
    chart_paths,
    proj_metrics,
    periode_str,
    *,
    app_profile=None,
    is_non_tahapan=True,
    analysis_result=None,
    report_projection_available=True,
    regions=None,
):
    """Membangun dokumen Laporan Analisis Eksekutif Word (.docx)."""
    import docx
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls
    from app_language import plain_language

    def _cell_shading(cell, color_hex):
        shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
        cell._tc.get_or_add_tcPr().append(shd)

    def _cell_left_border(cell, color_hex="#0F2C59", sz="36"):
        tcPr = cell._tc.get_or_add_tcPr()
        tcBorders = parse_xml(
            f'<w:tcBorders {nsdecls("w")}><w:top w:val="none"/>'
            f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f'<w:bottom w:val="none"/><w:right w:val="none"/></w:tcBorders>'
        )
        tcPr.append(tcBorders)

    def _cell_box_border(cell, color_hex="#CBD5E1", sz="4"):
        tcPr = cell._tc.get_or_add_tcPr()
        tcBorders = parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>'
            f'</w:tcBorders>'
        )
        tcPr.append(tcBorders)

    st = summary_stats
    prof = _resolve_profile(app_profile)
    unit_title = prof.sub_unit_label
    unit_lower = prof.sub_unit_plural
    scope_title = prof.scope_title
    scope_lower = prof.scope_lower
    inst_short = prof.institution_short
    inst_full = prof.institution_full
    div_name = prof.division_name
    doc = docx.Document()

    now_dt = datetime.now()
    tgl_cetak_full = format_tanggal_indonesia(now_dt, include_time=True)
    tgl_cetak_date = format_tanggal_indonesia(now_dt, include_time=False)
    konteks_str = (
        f"Non-Tahapan (Pemutakhiran Berkelanjutan / {inst_short})"
        if is_non_tahapan
        else f"Tahapan Pemilihan ({inst_short} & {prof.sub_supervisor_label})"
    )

    for sec in doc.sections:
        sec.top_margin = Inches(0.7)
        sec.bottom_margin = Inches(0.7)
        sec.left_margin = Inches(0.75)
        sec.right_margin = Inches(0.75)
        p_ft = sec.footer.paragraphs[0]
        p_ft.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_ft = p_ft.add_run(f"Dokumen Analisis Data PDPB | Dicetak pada tanggal: {tgl_cetak_date}")
        r_ft.font.size = Pt(7.5)
        r_ft.font.name = "Arial"
        r_ft.font.color.rgb = RGBColor(100, 116, 139)

    tot_c3 = st.get('tot_c3', 0)
    tot_kpu = st.get('tot_kpu', 0)
    tot_lk = st.get('tot_lk', 0)
    tot_pr = st.get('tot_pr', 0)
    tot_tms = st.get('tot_tms', 0)
    tot_baru = st.get('tot_baru', 0)
    tot_hasil = st.get('tot_hasil', 0)
    tot_diff = st.get('tot_diff', 0)
    tot_tps = st.get('tot_tps', 0)
    tot_meninggal = st.get('tot_meninggal', 0)
    tot_pindah = st.get('tot_pindah', 0)
    tot_dis_cats = st.get('tot_dis_cats', [0] * 7)
    discrepancies = st.get('discrepancies', [])
    per_kec = st.get('per_kec', {})
    kec_names = _resolve_regions(st, prof, regions=regions)

    pct_lk = (tot_lk / tot_kpu * 100) if tot_kpu > 0 else 0
    pct_pr = (tot_pr / tot_kpu * 100) if tot_kpu > 0 else 0
    net_growth = tot_baru - tot_tms
    pct_growth = (net_growth / tot_c3 * 100) if tot_c3 > 0 else 0
    turnover = tot_baru + tot_tms
    avg_tps = (tot_kpu / tot_tps) if tot_tps > 0 else 0
    tot_disabilitas = tot_dis_cats[6] if len(tot_dis_cats) > 6 else sum(tot_dis_cats[:6])
    dis_prevalence = (tot_disabilitas / tot_kpu * 100) if tot_kpu > 0 else 0

    disc_dict = {kec: diff for kec, diff, *_ in discrepancies}
    disc_kecs_sorted = sorted([(k, disc_dict[k]) for k in disc_dict if disc_dict[k] != 0], key=lambda x: abs(x[1]), reverse=True)
    _, _, _, _, proj_kons_1, proj_mod_1, proj_agr_1, _, _, _ = proj_metrics

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_t1 = title_p.add_run(f"{inst_full.upper()}\n")
    r_t1.bold = True
    r_t1.font.size = Pt(13)
    r_t1.font.color.rgb = RGBColor(15, 44, 89)
    r_t2 = title_p.add_run("LAPORAN ANALISIS EKSEKUTIF PENGAWASAN DATA PEMILIH BERKELANJUTAN (PDPB)")
    r_t2.bold = True
    r_t2.font.size = Pt(10)
    r_t2.font.color.rgb = RGBColor(31, 73, 125)

    audit_status_str = "SINKRON 100% (KLOP)" if not has_discrepancies(st) else f"SELISIH {tot_diff:+d} PEMILIH (PERLU TELUSUR)"
    tbl_meta = doc.add_table(rows=4, cols=4)
    tbl_meta.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_rows = [
        [("PERIODE DATA", True), (f": {periode_str.upper()}", False), ("STATUS AUDIT", True), (f": {audit_status_str}", True)],
        [("LEMBAGA PENGAWAS", True), (f": {inst_short}", False), ("DIVISI TEKNIS", True), (": " + div_name.removeprefix("Divisi "), False)],
        [("SUMBER DATA", True), (": Sidalih KPU & BA Form A", False), ("KLASIFIKASI", True), (": Dokumen Resmi Analisis Pengawasan", False)],
        [("TANGGAL CETAK", True), (f": Dicetak pada tanggal {tgl_cetak_full}", False), ("KONTEKS TAHAPAN", True), (f": {konteks_str}", False)],
    ]
    for r_idx, row_content in enumerate(meta_rows):
        for c_idx, (text, is_bold) in enumerate(row_content):
            cell = tbl_meta.cell(r_idx, c_idx)
            _cell_shading(cell, "F8FAFC")
            _cell_box_border(cell, "CBD5E1", sz="4")
            cp = cell.paragraphs[0]
            cp.paragraph_format.space_before = Pt(2)
            cp.paragraph_format.space_after = Pt(2)
            run = cp.add_run(text)
            run.font.size = Pt(8)
            run.font.name = "Arial"
            if is_bold:
                run.bold = True
                if "SELISIH" in text:
                    run.font.color.rgb = RGBColor(185, 28, 28)
                elif "SINKRON" in text:
                    run.font.color.rgb = RGBColor(16, 124, 65)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    tbl_callout = doc.add_table(rows=1, cols=1)
    tbl_callout.alignment = WD_TABLE_ALIGNMENT.CENTER
    c_cell = tbl_callout.cell(0, 0)
    _cell_shading(c_cell, "F1F5F9")
    _cell_left_border(c_cell, color_hex="0F2C59", sz="36")
    cp = c_cell.paragraphs[0]
    cp.paragraph_format.space_before = Pt(4)
    cp.paragraph_format.space_after = Pt(4)
    r_c_hdr = cp.add_run("RINGKASAN EKSEKUTIF & SOROTAN HASIL PENGAWASAN:\n")
    r_c_hdr.bold = True
    r_c_hdr.font.size = Pt(9)
    r_c_hdr.font.color.rgb = RGBColor(15, 44, 89)

    growth_phrase = (
        f"penambahan bersih +{net_growth:,} pemilih (+{pct_growth:.2f}%)"
        if net_growth > 0 else (
            f"penurunan bersih {net_growth:,} pemilih ({pct_growth:.2f}%)"
            if net_growth < 0 else "tidak mengalami perubahan bersih (0 pemilih / 0.00%)"
        )
    )
    bullets = [
        f"Populasi & Komposisi: Total pemilih aktif terdaftar mencapai {tot_kpu:,} pemilih ({tot_lk:,} Lk / {pct_lk:.1f}% dan {tot_pr:,} Pr / {pct_pr:.1f}%), terdistribusi di {len(kec_names)} {unit_lower} dan {tot_tps:,} TPS dengan rata-rata {avg_tps:.1f} pemilih/TPS.",
        f"Perubahan Bersih: Mengalami {growth_phrase} dibanding baseline {tot_c3:,} pemilih, didorong {tot_baru:,} pemilih baru dan {tot_tms:,} pemilih TMS ({tot_meninggal:,} meninggal dunia).",
        f"Hasil Rekonsiliasi: {f'Seluruh {len(kec_names)} {unit_lower} berstatus SINKRON 100% antara Form A dan Sidalih KPU.' if not has_discrepancies(st) else f'Ditemukan selisih netto {tot_diff:+d} pemilih di {len(disc_kecs_sorted)} {unit_lower} yang membutuhkan klarifikasi tertulis KPU sebelum pleno.'}",
        f"Inklusivitas: Terdata {tot_disabilitas:,} pemilih disabilitas ({dis_prevalence:.2f}%) dengan ragam terbanyak fisik ({tot_dis_cats[0]:,}) dan mental ({tot_dis_cats[2]:,}) yang memerlukan jaminan TPS aksesibel.",
    ]
    for b in bullets:
        bp = c_cell.add_paragraph()
        bp.paragraph_format.left_indent = Inches(0.2)
        bp.paragraph_format.space_before = Pt(1)
        bp.paragraph_format.space_after = Pt(2)
        run_b = bp.add_run("• " + b)
        run_b.font.size = Pt(8.5)
        run_b.font.name = "Arial"

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    tbl_kpi = doc.add_table(rows=1, cols=4)
    tbl_kpi.alignment = WD_TABLE_ALIGNMENT.CENTER
    kpis = [
        ("TOTAL PEMILIH AKTIF", f"{tot_kpu:,}", f"{len(kec_names)} {unit_title} | {tot_tps:,} TPS"),
        ("PERTUMBUHAN BERSIH", f"{net_growth:+d}", f"{pct_growth:+.2f}% vs Pemilih Awal"),
        ("PEMILIH DISABILITAS", f"{tot_disabilitas:,}", f"{dis_prevalence:.2f}% dari Total DPT"),
        ("STATUS REKONSILIASI", "SINKRON 100%" if not has_discrepancies(st) else f"{tot_diff:+d} SELISIH", f"{len(kec_names)}/{len(kec_names)} Wilayah Sesuai" if not has_discrepancies(st) else f"{len(disc_kecs_sorted)} Wilayah Selisih Data"),
    ]
    for c_i, (lbl, val, sub) in enumerate(kpis):
        cell = tbl_kpi.cell(0, c_i)
        _cell_shading(cell, "F8FAFC")
        _cell_box_border(cell, "CBD5E1", sz="4")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(1)
        for txt, sz_pt, col_rgb, is_b in (
            (lbl + "\n", 7.5, RGBColor(100, 116, 139), True),
            (val + "\n", 13, RGBColor(15, 44, 89), True),
            (sub, 7, RGBColor(71, 85, 105), False),
        ):
            r = p.add_run(txt)
            r.bold = is_b
            r.font.size = Pt(sz_pt)
            r.font.color.rgb = col_rgb

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    def add_heading_styled(text, level=1):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(10)
        h.paragraph_format.space_after = Pt(3)
        h.paragraph_format.keep_with_next = True
        run = h.add_run(plain_language(text))
        run.bold = True
        run.font.name = "Arial"
        run.font.size = Pt(10.5 if level == 1 else 9.5)
        run.font.color.rgb = RGBColor(15, 44, 89) if level == 1 else RGBColor(31, 73, 125)

    def add_body_p(text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(plain_language(text))
        run.font.size = Pt(9)
        run.font.name = "Arial"
        run.font.color.rgb = RGBColor(30, 41, 59)
        return p

    def add_img_caption(img_path, caption_text):
        if img_path and os.path.exists(img_path):
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_before = Pt(4)
            p_img.paragraph_format.space_after = Pt(2)
            p_img.add_run().add_picture(img_path, width=Inches(6.4))
            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_after = Pt(8)
            r_c = p_cap.add_run(caption_text)
            r_c.italic = True
            r_c.font.size = Pt(8)
            r_c.font.color.rgb = RGBColor(100, 116, 139)

    add_heading_styled("1. GAMBARAN UMUM & DINAMIKA MUTASI PEMILIH", level=1)
    add_body_p(f"Hasil verifikasi pengawasan menunjukkan pergerakan data pemilih yang sangat dinamis dengan total perputaran (turnover) mencapai {turnover:,} mutasi. Komposisi pemilih aktif terdiri atas {tot_lk:,} orang laki-laki ({pct_lk:.2f}%) dan {tot_pr:,} orang perempuan ({pct_pr:.2f}%). Penambahan pemilih baru tercatat {tot_baru:,} pemilih, sementara pemilih yang dinyatakan TMS sebanyak {tot_tms:,} pemilih dengan faktor dominan kematian ({tot_meninggal:,} jiwa) dan pindah domisili ({tot_pindah:,} jiwa).")
    add_img_caption(chart_paths.get('mutasi'), f"Gambar 1.1: Pergerakan Mutasi Pemilih Baru vs TMS per {unit_title} dan Komposisi Alasan TMS")

    doc.add_page_break()
    add_heading_styled(f"2. REKAPITULASI DATA PER {unit_title.upper()} & HASIL REKONSILIASI FORM A", level=1)
    add_body_p(f"Tabel di bawah menyajikan rekapitulasi lengkap {len(kec_names)} {unit_lower} di {prof.institution_line2}. Hasil komparasi antara Jumlah Pemilih Seharusnya (Hitungan BA Form A) berbanding data riil di aplikasi Sidalih KPU menunjukkan status: {'SINKRON 100%' if not has_discrepancies(st) else f'DITEMUKAN SELISIH {tot_diff:+d} PEMILIH'}.")

    tbl_f = doc.add_table(rows=len(kec_names) + 2, cols=10)
    tbl_f.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["No", unit_title, "Pemilih Awal", "TMS (-)", "Baru (+)", "Seharusnya", "Sidalih KPU", "Selisih", "TPS", "Disabilitas"]
    for c_i, h in enumerate(headers):
        cell = tbl_f.cell(0, c_i)
        _cell_shading(cell, "0F2C59")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(7.5)
        r.font.color.rgb = RGBColor(255, 255, 255)

    for idx, kec in enumerate(kec_names, start=1):
        kd = per_kec.get(kec, {})
        diff_val = kd.get('diff', 0)
        dis_val = kd.get('dis_list', [0] * 7)[6] if len(kd.get('dis_list', [])) > 6 else sum(kd.get('dis_list', [])[:6])
        row_vals = [
            str(idx), kec, f"{kd.get('c3', 0):,}", f"{kd.get('tms_sum', 0):,}",
            f"{kd.get('total_baru', 0):,}", f"{kd.get('hasil_form_a', 0):,}",
            f"{kd.get('total_kpu', 0):,}", f"{diff_val:+d}" if diff_val != 0 else "0",
            str(kd.get('tps', 0)), f"{dis_val:,}",
        ]
        for c_i, val in enumerate(row_vals):
            cell = tbl_f.cell(idx, c_i)
            if idx % 2 == 0:
                _cell_shading(cell, "F8FAFC")
            _cell_box_border(cell, "E2E8F0", sz="4")
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(1.5)
            p.paragraph_format.space_after = Pt(1.5)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_i in (0, 8) else (WD_ALIGN_PARAGRAPH.LEFT if c_i == 1 else WD_ALIGN_PARAGRAPH.RIGHT)
            r = p.add_run(val)
            r.font.size = Pt(7.5)
            r.font.name = "Arial"
            if c_i == 7 and diff_val != 0:
                r.bold = True
                r.font.color.rgb = RGBColor(185, 28, 28)

    tot_row_idx = len(kec_names) + 1
    tot_diff_str = f"{tot_diff:+d}" if tot_diff != 0 else "0"
    tot_vals = ["", "JUMLAH TOTAL", f"{tot_c3:,}", f"{tot_tms:,}", f"{tot_baru:,}", f"{tot_hasil:,}", f"{tot_kpu:,}", tot_diff_str, str(tot_tps), f"{tot_disabilitas:,}"]
    for c_i, val in enumerate(tot_vals):
        cell = tbl_f.cell(tot_row_idx, c_i)
        _cell_shading(cell, "E2E8F0")
        _cell_box_border(cell, "CBD5E1", sz="6")
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_i in (0, 8) else WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run(val)
        r.bold = True
        r.font.size = Pt(7.5)
        r.font.color.rgb = RGBColor(15, 44, 89)

    doc.add_paragraph().paragraph_format.space_after = Pt(6)
    add_heading_styled("3. PEMETAAN PEMILIH DISABILITAS & HAK AKSESIBILITAS", level=1)
    add_body_p(f"Sebanyak {tot_disabilitas:,} pemilih disabilitas ({dis_prevalence:.2f}%) tercatat berhak memperoleh fasilitas kemudahan dalam menggunakan hak pilihnya. Ragam fisik ({tot_dis_cats[0]:,} orang) dan intelektual/mental ({tot_dis_cats[1] + tot_dis_cats[2]:,} orang) memerlukan prioritas tata letak TPS tanpa undakan tangga serta ketersediaan formulir pendampingan pemilih yang siap pakai.")
    add_img_caption(chart_paths.get('disabilitas'), "Gambar 3.1: Distribusi 6 Ragam Disabilitas dan Wilayah Konsentrasi Tertinggi")

    doc.add_page_break()
    add_heading_styled("4. ANALISIS INDEKS VOLATILITAS MUTASI & MATRIKS TIPOLOGI KERAWANAN WILAYAH", level=1)

    vol_dataset = calculate_volatility_dataset(st)
    sorted_vol = sorted(vol_dataset.items(), key=lambda x: x[1]['churn_rate'], reverse=True) if vol_dataset else []
    tot_mut_kab = sum(d['gross_mutasi'] for _, d in sorted_vol)
    kab_churn_rate = (tot_mut_kab / max(1, tot_kpu)) * 100
    top3_kecs = [k for k, _ in sorted_vol[:3]] if sorted_vol else []
    top3_str = ", ".join(top3_kecs) if top3_kecs else "-"

    def _get_verdict_str(q_code):
        if q_code == 'Q1':
            return "Prioritas Uji Petik Pemilih Baru & Ganda"
        if q_code == 'Q2':
            return "Audit Dokumen TMS & Perlindungan Hak"
        if q_code == 'Q3':
            return "Pemantauan Depopulasi / Migrasi"
        return "Stabilitas Optimal (Pengawasan Rutin)"

    add_body_p(f"Ada {tot_mut_kab:,} penambahan dan pencoretan, setara dengan {kab_churn_rate:.2f}% dari jumlah pemilih aktif {scope_lower}. Penambahan dan pencoretan dihitung bersama agar perubahan tetap terlihat ketika keduanya saling menutup. {unit_title} dengan persentase tertinggi: {top3_str}. Angka ini membantu memilih wilayah pemeriksaan; keabsahan data tetap perlu diperiksa melalui bukti pendukung.")
    add_img_caption(chart_paths.get('volatilitas'), "Gambar 4.1: Pemeringkatan Laju Volatilitas Mutasi Kotor (% Churn) dan Matriks 4-Kuadran Tipologi Kerawanan Wilayah")

    tbl_v = doc.add_table(rows=len(sorted_vol) + 2, cols=10)
    tbl_v.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers_v = ["No", unit_title, "Pemilih", "Baru", "TMS", "Mutasi", "Volatilitas", "Pertumbuhan", "Tipologi Kuadran", "Verdict Pengawasan"]
    for c_i, h in enumerate(headers_v):
        cell = tbl_v.cell(0, c_i)
        _cell_shading(cell, "0F2C59")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(7.2)
        r.font.color.rgb = RGBColor(255, 255, 255)

    for r_i, (k_name, vd) in enumerate(sorted_vol, 1):
        row_v = [
            str(r_i), k_name, f"{vd['aktif']:,}", f"{vd['baru']:,}", f"{vd['tms']:,}",
            f"{vd['gross_mutasi']:,}", f"{vd['churn_rate']:.2f}%", f"{vd['net_growth_pct']:+.2f}%",
            f"{vd['q_code']} - {vd['quadrant']}", _get_verdict_str(vd['q_code']),
        ]
        for c_i, val in enumerate(row_v):
            cell = tbl_v.cell(r_i, c_i)
            if r_i % 2 == 0:
                _cell_shading(cell, "F8FAFC")
            _cell_box_border(cell, "E2E8F0", sz="4")
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(1.5)
            p.paragraph_format.space_after = Pt(1.5)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_i in (0, 6, 7) else (WD_ALIGN_PARAGRAPH.LEFT if c_i in (1, 8, 9) else WD_ALIGN_PARAGRAPH.RIGHT)
            r = p.add_run(val)
            r.font.size = Pt(7.2)
            r.font.name = "Arial"
            if c_i == 8:
                r.bold = True
                r.font.color.rgb = (
                    RGBColor(16, 124, 65) if vd['q_code'] == 'Q1' else
                    RGBColor(198, 40, 40) if vd['q_code'] == 'Q2' else
                    RGBColor(216, 59, 1) if vd['q_code'] == 'Q3' else RGBColor(2, 136, 209)
                )

    tot_row_v_idx = len(sorted_vol) + 1
    tot_baru_v = sum(d['baru'] for _, d in sorted_vol)
    tot_tms_v = sum(d['tms'] for _, d in sorted_vol)
    tot_net_pct = ((tot_baru_v - tot_tms_v) / max(1, tot_c3)) * 100 if tot_c3 > 0 else 0
    tot_v_vals = ["", f"{scope_title.upper()} (RERATA)", f"{tot_kpu:,}", f"{tot_baru_v:,}", f"{tot_tms_v:,}", f"{tot_mut_kab:,}", f"{kab_churn_rate:.2f}%", f"{tot_net_pct:+.2f}%", "DISTRIBUSI WILAYAH", "PRIORITAS AUDIT"]
    for c_i, val in enumerate(tot_v_vals):
        cell = tbl_v.cell(tot_row_v_idx, c_i)
        _cell_shading(cell, "E2E8F0")
        _cell_box_border(cell, "CBD5E1", sz="6")
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_i in (0, 6, 7, 8, 9) else WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run(val)
        r.bold = True
        r.font.size = Pt(7.2)
        r.font.color.rgb = RGBColor(15, 44, 89)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    add_body_p('ARAH PEMERIKSAAN: Periksa sebagian dokumen pemilih baru di wilayah dengan banyak penambahan. Periksa bukti kematian dan perpindahan di wilayah dengan banyak pencoretan. Wilayah dengan perubahan rendah tetap memerlukan pemeriksaan rutin. Kelompok perubahan tidak menetapkan pelanggaran atau membuktikan seluruh data sudah benar.')

    doc.add_page_break()
    add_heading_styled("5. RATA-RATA PEMILIH PER TPS", level=1)
    add_body_p(f"Rata-rata {scope_lower} adalah {avg_tps:.1f} pemilih per TPS. Grafik memakai angka 500 sebagai acuan pemeriksaan aplikasi. Rekap {unit_lower} belum menunjukkan jumlah pemilih di setiap TPS. Periksa rincian TPS dan ketentuan yang berlaku sebelum mengusulkan penataan TPS.")
    add_img_caption(chart_paths.get('tps'), "Gambar 5.1: Kepadatan Rata-rata Pemilih per TPS (Acuan Pemilu 300 & Pilkada 500)")

    add_heading_styled("6. TREN DERET WAKTU & MODEL PROYEKSI PREDIKTIF MULTI-PERIODE", level=1)
    add_body_p(
        f"Perkiraan sementara untuk triwulan berikutnya adalah {proj_mod_1:,} pemilih. Skenario rendah–tinggi berada pada {proj_kons_1:,}–{proj_agr_1:,} pemilih. Perkiraan mengikuti arah perubahan triwulan yang tersedia. Rentang ini memakai aturan aplikasi, bukan jaminan hasil atau interval kepercayaan statistik."
        if report_projection_available else "Perkiraan belum ditampilkan. Diperlukan sedikitnya dua triwulan berurutan dengan jumlah pemilih yang tersedia."
    )
    add_img_caption(
        chart_paths.get('proyeksi'),
        "Gambar 6.1: Model Regresi Deret Waktu Historis dan Proyeksi 3 Skenario Masa Depan (OLS)"
        if report_projection_available else "Gambar 6.1: Tren historis dengan jeda triwulan",
    )

    add_heading_styled("7. REKOMENDASI PENGAWASAN STRATEGIS BAWASLU KEPADA KPU", level=1)
    rec1 = (
        "Jumlah hasil hitung cocok dengan Sidalih. Tetap periksa kelengkapan dokumen dan keadaan di lapangan."
        if not has_discrepancies(st) else
        f"Periksa {unit_lower} yang memiliki selisih. Selisih antarwilayah dapat saling menutup pada jumlah {scope_lower}; telusuri bukti pendukung setiap wilayah."
    )
    rec5_doc = (
        f"5. Tindak Lanjut Berbasis Tipologi Wilayah: {inst_short} (melalui Tim Pengawas PDPB) memfokuskan pengawasan uji petik faktual secara intensif di wilayah Kuadran 1 (khususnya {top3_str}) dan Kuadran 2 untuk memastikan akurasi data pemilih baru dan memverifikasi dokumen pendukung pemilih TMS langsung di lapangan."
        if is_non_tahapan else
        f"5. Tindak Lanjut Berbasis Tipologi Wilayah: Menginstruksikan {prof.sub_supervisor_label} di wilayah Kuadran 1 (khususnya {top3_str}) dan Kuadran 2 untuk melakukan uji petik faktual door-to-door secara intensif guna memastikan akurasi data pemilih baru dan memverifikasi dokumen pendukung TMS."
    )
    recs = [
        f"1. Penelusuran Selisih Data: {rec1}",
        f"2. Akselerasi Akta Kematian: Memperkuat koordinasi lintas lembaga bersama Dinas Kependudukan dan Pencatatan Sipil guna mempercepat penerbitan akta kematian bagi {tot_meninggal:,} pemilih meninggal dunia agar status TMS memiliki kepastian hukum penuh.",
        f"3. Pemenuhan Aksesibilitas TPS: Memastikan pendirian TPS bagi {tot_disabilitas:,} pemilih disabilitas berlokasi di area datar, bebas undakan, serta menyediakan alat bantu braille bagi pemilih disabilitas netra.",
        f"4. Penataan Beban TPS: Merencanakan penataan atau pemecahan TPS di {unit_lower} dengan kepadatan melebihi acuan Pemilu (300 pemilih/TPS) dan mengantisipasi wilayah yang mendekati batas Pilkada (500 pemilih/TPS) guna memperlancar pemungutan suara.",
        rec5_doc,
    ]
    for r in recs:
        p_r = doc.add_paragraph()
        p_r.paragraph_format.left_indent = Inches(0.2)
        p_r.paragraph_format.space_before = Pt(1.5)
        p_r.paragraph_format.space_after = Pt(2.5)
        r_run = p_r.add_run(r)
        r_run.font.size = Pt(8.5)
        r_run.font.name = "Arial"

    if analysis_result:
        for part in analysis_sections(analysis_result):
            add_heading_styled(part['title'], level=1)
            add_body_p(' | '.join(part['headers']))
            for row in part['rows']:
                add_body_p(' | '.join(str(value) for value in row))
            for text in part['notes']:
                add_body_p(text)

    p_disc = doc.add_paragraph()
    p_disc.paragraph_format.left_indent = Inches(0.2)
    p_disc.paragraph_format.right_indent = Inches(0.2)
    p_disc.paragraph_format.space_before = Pt(8)
    p_disc.paragraph_format.space_after = Pt(8)
    r_dc_lbl = p_disc.add_run("Catatan: ")
    r_dc_lbl.bold = True
    r_dc_lbl.font.size = Pt(8)
    r_dc_lbl.font.name = "Arial"
    r_dc_lbl.font.color.rgb = RGBColor(15, 44, 89)
    r_dc_body = p_disc.add_run(
        f"Kami dari {inst_short}, menyadari sepenuhnya bahwa dokumen analisis ini "
        "masih jauh dari kata sempurna dan memiliki banyak keterbatasan, terutama pada ruang lingkup sampel data yang dimiliki. "
        "Karena itu, kami sangat terbuka terhadap masukan, koreksi, maupun fakta-fakta sebenarnya di lapangan. "
        f"Harapan kami sebagai pengawas pemilihan umum di {prof.institution_line2} agar hak pilih masyarakat tetap terjaga dengan baik.\n"
        f"(Dicetak pada tanggal: {tgl_cetak_full})"
    )
    r_dc_body.italic = True
    r_dc_body.font.size = Pt(8)
    r_dc_body.font.name = "Arial"
    r_dc_body.font.color.rgb = RGBColor(71, 85, 105)

    sig_tim = "TIM PENGAWAS PEMUTAKHIRAN DATA PEMILIH BERKELANJUTAN (PDPB)" if is_non_tahapan else "TIM PENGAWAS TAHAPAN PEMILIHAN"
    p_sig = doc.add_paragraph()
    p_sig.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_sig.paragraph_format.space_before = Pt(14)
    r_sig = p_sig.add_run(f"{prof.signing_city}, {tgl_cetak_date}\nBADAN PENGAWAS PEMILIHAN UMUM\n{prof.institution_line2.upper()}\n\n\n\n{sig_tim}\n{div_name}")
    r_sig.bold = True
    r_sig.font.size = Pt(8)
    r_sig.font.name = "Arial"
    p_sig._p.addnext(p_disc._p)

    paragraphs = list(doc.paragraphs)
    for table in doc.tables:
        paragraphs.extend(paragraph for row in table.rows for cell in row.cells for paragraph in cell.paragraphs)
    for paragraph in paragraphs:
        for run in paragraph.runs:
            run.text = plain_language(run.text)
    doc.save(docx_path)


def generate_laporan_eksekutif_text(
    summary_stats,
    periode_str="",
    *,
    app_profile=None,
    is_non_tahapan=True,
    analysis_result=None,
    regions=None,
):
    """Membangun teks Laporan Analisis Eksekutif komprehensif tanpa dependensi widget GUI."""
    if not summary_stats:
        return ""

    st = summary_stats
    prof = _resolve_profile(app_profile)
    unit_title = prof.sub_unit_label
    unit_lower = prof.sub_unit_plural
    scope_lower = prof.scope_lower
    inst_short = prof.institution_short
    periode = (periode_str or "").strip()

    tot_c3 = st.get('tot_c3', 0)
    tot_kpu = st.get('tot_kpu', 0)
    tot_lk = st.get('tot_lk', 0)
    tot_pr = st.get('tot_pr', 0)
    tot_tms = st.get('tot_tms', 0)
    tot_baru = st.get('tot_baru', 0)
    tot_ubah = st.get('tot_ubah', 0)
    tot_ubah_lk = st.get('tot_ubah_lk', 0)
    tot_ubah_pr = st.get('tot_ubah_pr', 0)
    tot_hasil = st.get('tot_hasil', 0)
    tot_diff = st.get('tot_diff', 0)
    tot_tps = st.get('tot_tps', 0)
    tot_meninggal = st.get('tot_meninggal', 0)
    tot_ganda = st.get('tot_ganda', 0)
    tot_pindah = st.get('tot_pindah', 0)
    tot_tms_cats = st.get('tot_tms_cats', [0] * 9)
    tot_dis_cats = st.get('tot_dis_cats', [0] * 7)
    discrepancies = st.get('discrepancies', [])
    per_kec = st.get('per_kec', {})
    kec_names = _resolve_regions(st, prof, regions=regions)

    pct_lk = (tot_lk / tot_kpu * 100) if tot_kpu > 0 else 0
    pct_pr = (tot_pr / tot_kpu * 100) if tot_kpu > 0 else 0
    net_growth = tot_baru - tot_tms
    pct_growth = (net_growth / tot_c3 * 100) if tot_c3 > 0 else 0
    turnover = tot_baru + tot_tms
    avg_tps = (tot_kpu / tot_tps) if tot_tps > 0 else 0
    tot_disabilitas = tot_dis_cats[6] if len(tot_dis_cats) > 6 else 0
    dis_prevalence = (tot_disabilitas / tot_kpu * 100) if tot_kpu > 0 else 0

    growth_ranked = sorted(per_kec.items(), key=lambda x: x[1].get('net_growth', 0), reverse=True)
    surplus_hubs = [item for item in growth_ranked if item[1].get('net_growth', 0) > 0]
    deficit_corridors = [item for item in reversed(growth_ranked) if item[1].get('net_growth', 0) < 0]
    tps_load_ranked = sorted(
        [(k, v.get('total_kpu', 0), v.get('tps', 0), (v.get('total_kpu', 0) / max(1, v.get('tps', 0)))) for k, v in per_kec.items()],
        key=lambda x: x[3], reverse=True,
    )
    dis_ranked = sorted(
        [(k, v['dis_list'][6] if len(v.get('dis_list', [])) > 6 else sum(v.get('dis_list', [])[:6]),
          ((v['dis_list'][6] if len(v.get('dis_list', [])) > 6 else sum(v.get('dis_list', [])[:6])) / max(1, v.get('total_kpu', 0)) * 100))
         for k, v in per_kec.items()],
        key=lambda x: x[1], reverse=True,
    )
    disc_dict = {kec: diff for kec, diff, *_ in discrepancies}
    klop_kecs = [k for k in kec_names if k not in disc_dict or disc_dict[k] == 0]
    disc_kecs_sorted = sorted([(k, disc_dict[k]) for k in disc_dict if disc_dict[k] != 0], key=lambda x: abs(x[1]), reverse=True)

    lines = []
    def add(line=""):
        lines.append(line)

    tgl_cetak_full = format_tanggal_indonesia(datetime.now(), include_time=True)
    konteks_str = (
        f"Non-Tahapan (Pemutakhiran Berkelanjutan / {inst_short})"
        if is_non_tahapan
        else f"Tahapan Pemilihan (Melibatkan {prof.sub_supervisor_label})"
    )

    add("=" * 100)
    add(f"               {prof.institution_full.upper()} | LAPORAN HASIL ANALISIS PENGAWASAN")
    add("                    DATA PEMILIH BERKELANJUTAN (PDPB) & PENELUSURAN REKONSILIASI")
    add("=" * 100)
    add("KLASIFIKASI DOKUMEN : DOKUMEN RESMI HASIL ANALISIS PENGAWASAN")
    add(f"PERIODE DATA        : {periode.upper()}")
    add(f"TANGGAL CETAK       : Dicetak pada tanggal {tgl_cetak_full}")
    add(f"KONTEKS PENGAWASAN  : {konteks_str}")
    add(f"LEMBAGA PENGAWAS    : {inst_short} ({prof.division_name})")
    add("SUMBER DATA         : Rekapitulasi Sidalih KPU & Berita Acara Form A Periode Sebelumnya")
    add("FOKUS PENGAWASAN    : Rekonsiliasi Data Pemilih, Akurasi Mutasi, Ragam Disabilitas & Kepadatan TPS")
    add("=" * 100)
    add()

    add("1. RINGKASAN EKSEKUTIF & GAMBARAN UMUM DATA")
    add("-" * 100)
    add("1.1. Gambaran Umum Jumlah Pemilih:")
    add(f"     Total pemilih aktif yang terdaftar di {prof.institution_line2} tercatat sebanyak {tot_kpu:,} orang,")
    add(f"     tersebar di {len(kec_names)} {unit_lower} dan {tot_tps:,} TPS. Komposisi jenis kelamin terdiri dari:")
    add(f"     - Pemilih Laki-laki  : {tot_lk:,} orang ({pct_lk:.2f}%)")
    add(f"     - Pemilih Perempuan  : {tot_pr:,} orang ({pct_pr:.2f}%)")
    add("     Proporsi pemilih laki-laki dan perempuan berada dalam kondisi yang seimbang.")
    add()
    add("1.2. Perkembangan Jumlah Pemilih (Perubahan Bersih):")
    if net_growth > 0:
        add(f"     Dibandingkan Jumlah Pemilih Awal pada Berita Acara periode sebelumnya ({tot_c3:,} orang), terdapat penambahan bersih")
        add(f"     sebanyak {net_growth:+,} pemilih ({pct_growth:+.2f}%). Perubahan ini merupakan hasil dari penambahan {tot_baru:,} pemilih")
    elif net_growth < 0:
        add(f"     Dibandingkan Jumlah Pemilih Awal pada Berita Acara periode sebelumnya ({tot_c3:,} orang), terdapat penurunan bersih")
        add(f"     sebanyak {net_growth:+,} pemilih ({pct_growth:+.2f}%). Perubahan ini merupakan hasil dari penambahan {tot_baru:,} pemilih")
    else:
        add(f"     Dibandingkan Jumlah Pemilih Awal pada Berita Acara periode sebelumnya ({tot_c3:,} orang), tidak terdapat perubahan bersih")
        add(f"     (0 pemilih / 0.00%). Perubahan ini merupakan hasil dari penambahan {tot_baru:,} pemilih")
    add(f"     baru dikurangi {tot_tms:,} pemilih yang Tidak Memenuhi Syarat (TMS). Total pergerakan data pemilih yang")
    add(f"     tercatat mencapai {turnover:,} mutasi.")
    add()
    add("1.3. Kesimpulan Hasil Rekonsiliasi Data:")
    if not has_discrepancies(st):
        add("     [STATUS: DATA SINKRON DAN SESUAI 100%]")
        add("     Hasil perhitungan matematis pada Form A (Pemilih Awal - TMS + Baru) sepenuhnya cocok dengan")
        add(f"     jumlah pemilih aktif di aplikasi Sidalih KPU di seluruh {unit_lower} tanpa ada perbedaan.")
    else:
        abs_disc_total = sum(abs(d) for _, d in disc_kecs_sorted)
        if tot_diff != 0:
            add(f"     [PERHATIAN KHUSUS: DITEMUKAN SELISIH SEBANYAK {tot_diff:+d} PEMILIH]")
        else:
            add(f"     [PERHATIAN KHUSUS: DITEMUKAN SELISIH SALING-TUTUP DI {len(disc_kecs_sorted)} {unit_title.upper()} (TOTAL MUTLAK {abs_disc_total:,} PEMILIH)]")
        add(f"     Terdapat perbedaan antara hasil perhitungan matematis Form A ({tot_hasil:,} pemilih) dengan")
        add(f"     angka pemilih aktif yang tercatat di Sidalih KPU ({tot_kpu:,} pemilih).")
        add(f"     Sebanyak {len(disc_kecs_sorted)} dari {len(kec_names)} {unit_lower} mengalami selisih data, sedangkan {len(klop_kecs)} {unit_lower} lainnya")
        add("     sudah berstatus cocok (sinkron). Selisih ini perlu ditelusuri dan diklarifikasi bersama KPU")
        add("     sebelum penetapan dalam Rapat Pleno Terbuka.")
    add()

    add("2. HASIL PENELUSURAN SELISIH DATA (REKONSILIASI FORM A VS SIDALIH)")
    add("-" * 100)
    add("2.1. Perhitungan Data Pemilih Form A Berbanding Sidalih:")
    add(f"     - Jumlah Pemilih Awal (Berita Acara Lalu) : {tot_c3:>10,} pemilih")
    add(f"     - Pengurangan Pemilih TMS                : -{tot_tms:>9,} pemilih")
    add(f"     - Penambahan Pemilih Baru                : +{tot_baru:>9,} pemilih")
    add("     ----------------------------------------------------------")
    add(f"     = Jumlah Pemilih Seharusnya (Hitungan BA):  {tot_hasil:>10,} pemilih")
    add(f"     * Jumlah Pemilih Aktif di Sidalih KPU    :  {tot_kpu:>10,} pemilih")
    add("     ----------------------------------------------------------")
    add(f"     ! Selisih Data (Sidalih - Form A)        :  {tot_diff:>+10,} pemilih")
    add()
    add(f"2.2. Sebaran {unit_title} yang Mengalami Selisih Data:")
    if has_discrepancies(st):
        add(f"     a. {unit_title} yang Mengalami Selisih Data:")
        for kec, diff in disc_kecs_sorted:
            k_data = per_kec[kec]
            add(f"        * {kec:<18}: Tercatat di Sidalih {k_data['total_kpu']:>6,} | Hitungan Form A {k_data['hasil_form_a']:>6,} | Selisih: {diff:>+3} pemilih")
        add()
        add(f"     b. {unit_title} yang Sudah Cocok (Sinkron 100%):")
        for kec in klop_kecs:
            k_data = per_kec[kec]
            add(f"        * {kec:<18}: Tercatat di Sidalih {k_data['total_kpu']:>6,} | Hitungan Form A {k_data['hasil_form_a']:>6,} | Selisih:   0 (Cocok)")
    else:
        add(f"     Seluruh {len(kec_names)} {unit_lower} berada dalam status cocok dan sinkron 100%.")
    add()
    add("2.3. Faktor Teknis Potensi Penyebab Selisih:")
    add("     Berdasarkan alur kerja penginputan data di Sidalih, selisih angka tersebut umumnya dapat")
    add("     disebabkan oleh 3 faktor teknis:")
    add("     1. Pemilih Pindah Masuk dari Luar Daerah: Data pemilih yang masuk dari kabupaten/provinsi lain")
    add("        langsung masuk ke daftar pemilih aktif melalui sistem tanpa tercatat pada kolom penambahan")
    add("        pemilih baru di tingkat lokal.")
    add("     2. Pengaktifan Kembali Status Pemilih (Reaktivasi): Pemilih yang sebelumnya berstatus TMS")
    add("        kemudian diaktifkan kembali tanpa melalui mekanisme pencatatan pemilih baru Form A.")
    add("     3. Keterlambatan Sinkronisasi Sistem: Proses pembaruan data antara komputer operator daerah")
    add("        dan server pusat Sidalih yang belum selesai sempurna pada saat data ditarik.")
    add()

    add("3. ANALISIS PERGERAKAN PEMILIH (PEMILIH BARU, TMS, DAN UBAH DATA)")
    add("-" * 100)
    add(f"3.1. Rincian Pemilih Tidak Memenuhi Syarat (TMS - Total {tot_tms:,} Pemilih):")
    if tot_tms > 0:
        pct_m = tot_meninggal / tot_tms * 100
        pct_p = tot_pindah / tot_tms * 100
        pct_g = tot_ganda / tot_tms * 100
        pct_u = tot_tms_cats[2] / tot_tms * 100
        tms_other = sum(tot_tms_cats[4:8])
        pct_o = tms_other / tot_tms * 100
        add(f"     - Meninggal Dunia     : {tot_meninggal:>6,} orang ({pct_m:>5.1f}%) -> Penyebab pengurangan utama")
        add(f"     - Pindah Domisili     : {tot_pindah:>6,} orang ({pct_p:>5.1f}%) -> Pindah keluar wilayah")
        add(f"     - Data Ganda          : {tot_ganda:>6,} orang ({pct_g:>5.1f}%) -> Pembersihan data ganda")
        add(f"     - Di Bawah Umur       : {tot_tms_cats[2]:>6,} orang ({pct_u:>5.1f}%) -> Belum memenuhi syarat umur")
        add(f"     - Kategori Lainnya    : {tms_other:>6,} orang ({pct_o:>5.1f}%) -> TNI/Polri, dicabut hak pilih, dsb.")
    add()
    add("3.2. Wilayah dengan Perubahan Pemilih Paling Signifikan:")
    add(f"     a. {unit_title} dengan Penambahan Pemilih Tertinggi:")
    for kec, d in surplus_hubs[:3]:
        add(f"        * {kec:<18}: Penambahan Bersih +{d['net_growth']:>3} (Baru: {d['total_baru']:>3} | TMS: {d['tms_sum']:>3})")
    add(f"     b. {unit_title} dengan Pengurangan Pemilih Terbesar:")
    for kec, d in deficit_corridors[:3]:
        add(f"        * {kec:<18}: Pengurangan Bersih {d['net_growth']:>3} (Baru: {d['total_baru']:>3} | TMS: {d['tms_sum']:>3})")
    add()
    add("3.3. Pemilih yang Melakukan Perubahan Elemen Data:")
    add(f"     Tercatat sebanyak {tot_ubah:,} pemilih melakukan perbaikan data identitas kependudukan")
    add(f"     (Laki-laki: {tot_ubah_lk:,} orang, Perempuan: {tot_ubah_pr:,} orang), seperti perbaikan nama, alamat,")
    add("     tanggal lahir, status perkawinan, atau NIK.")
    add()
    add("3.4. Analisis Indeks Volatilitas Mutasi & Tipologi Dinamika Wilayah:")
    add("     a. Penjelasan Instrumen Pengukuran Volatilitas:")
    add("        - Laju Volatilitas (Gross Churn Rate %): (Pemilih Baru + TMS) / Pemilih Aktif x 100%")
    add("          Instrumen ini mengukur perputaran kotor kependudukan guna menyingkap dinamika lapangan")
    add("          yang sering kali tersamarkan oleh selisih pertumbuhan bersih (Net Growth).")
    add("        - Indeks Aktivitas (%): (Baru + TMS + Ubah Data) / Pemilih Aktif x 100%")
    add("          Mengukur beban administratif pemutakhiran data secara menyeluruh.")
    add("        - Matriks 4-Kuadran: Memetakan wilayah ke dalam Q1 (Ekspansif Dinamis), Q2 (Pembersihan Agresif),")
    add("          Q3 (Erosi Pasif), dan Q4 (Konsolidasi Stabil).")
    add()
    add(f"     b. Pemeringkatan Indeks Volatilitas {len(kec_names)} {unit_title}:")
    try:
        vol_dataset = calculate_volatility_dataset(st)
        if vol_dataset:
            sorted_vol = sorted(vol_dataset.items(), key=lambda x: x[1]['churn_rate'], reverse=True)
            add(f"        {'No':<3} {unit_title:<18} {'Aktif':<8} {'Baru':<6} {'TMS':<6} {'Mutasi':<8} {'Volatilitas':<12} {'Net%':<8} {'Kuadran':<20} {'Verdict'}")
            add("        " + "-" * 105)
            for r, (k_name, vd) in enumerate(sorted_vol, 1):
                v_short = (
                    "Prioritas Baru/Ganda" if vd['q_code'] == 'Q1' else
                    ("Audit Dokumen TMS" if vd['q_code'] == 'Q2' else
                     ("Pantau Depopulasi" if vd['q_code'] == 'Q3' else "Stabilitas Rutin"))
                )
                add(f"        {r:<3} {k_name:<18} {vd['aktif']:<8,d} {vd['baru']:<6,d} {vd['tms']:<6,d} {vd['gross_mutasi']:<8,d} {vd['churn_rate']:<11.2f}% {vd['net_growth_pct']:<+7.2f}% {vd['quadrant']:<20} {v_short}")
            add("        " + "-" * 105)
            top3_kecs = [k for k, _ in sorted_vol[:3]]
            add()
            add("     c. Verdict Strategis Pengawasan Bawaslu:")
            add(f"        * Titik Rawan Volatilitas Tertinggi: {unit_title} {', '.join(top3_kecs)}")
            if is_non_tahapan:
                add(f"        * VERDICT: {inst_short} (melalui Tim Pengawas PDPB) memfokuskan")
                add("          uji petik faktual di wilayah Kuadran 1 pada pemilih baru/pemula guna mencegah pemilih ganda,")
                add("          dan wilayah Kuadran 2 untuk memeriksa dokumen autentik kematian/pindah demi melindungi hak pilih.")
            else:
                add(f"        * VERDICT: {inst_short} menginstruksikan {prof.sub_supervisor_label} di wilayah Kuadran 1 untuk memfokuskan")
                add("          uji petik faktual door-to-door pada pemilih baru/pemula guna mencegah pemilih ganda,")
                add("          dan wilayah Kuadran 2 untuk memeriksa dokumen autentik kematian/pindah demi melindungi hak pilih.")
    except Exception:
        pass
    add()

    add("4. PEMETAAN PEMILIH DISABILITAS & KEBUTUHAN AKSESIBILITAS")
    add("-" * 100)
    add("4.1. Jumlah dan Jenis Disabilitas:")
    add(f"     Sebanyak {tot_disabilitas:,} pemilih ({dis_prevalence:.2f}% dari total pemilih) tercatat sebagai pemilih")
    add("     disabilitas yang berhak memperoleh fasilitas kemudahan dan aksesibilitas di TPS.")
    add("     Rincian jenis disabilitas:")
    dis_labels = ['Disabilitas Fisik', 'Disabilitas Intelektual', 'Disabilitas Mental', 'Sensorik Wicara', 'Sensorik Rungu', 'Sensorik Netra']
    for label, count in zip(dis_labels, tot_dis_cats[:6]):
        pct_cat = (count / tot_disabilitas * 100) if tot_disabilitas > 0 else 0
        add(f"     - {label:<24}: {count:>5,} orang ({pct_cat:>5.1f}%)")
    add()
    add(f"4.2. {unit_title} dengan Jumlah Pemilih Disabilitas Terbanyak:")
    add(f"     {unit_title} berikut memiliki jumlah pemilih disabilitas terbanyak dan memerlukan perhatian")
    add("     khusus dalam penyiapan sarana TPS yang ramah disabilitas:")
    for kec, count, pct in dis_ranked[:4]:
        add(f"     * {kec:<18}: {count:>4,} orang ({pct:.2f}% dari pemilih {unit_lower})")
    add()

    add("5. ANALISIS SEBARAN BEBAN PEMILIH PER TPS")
    add("-" * 100)
    add("5.1. Rata-rata Beban Pemilih per TPS:")
    over_pemilu = sum(1 for _, _, _, r in tps_load_ranked if r > 300)
    over_pilkada = sum(1 for _, _, _, r in tps_load_ranked if r > 500)
    add(f"     Total tempat pemungutan suara di {prof.institution_line2} berjumlah {tot_tps:,} TPS dengan")
    add(f"     rata-rata beban {avg_tps:.1f} pemilih per TPS (Acuan maksimal KPU: 300 pemilih/TPS untuk Pemilu dan 500 pemilih/TPS untuk Pilkada).")
    add(f"     Ringkasan kepadatan {unit_lower}: {over_pemilu} {unit_lower} melebihi acuan Pemilu (>300/TPS) dan {over_pilkada} {unit_lower} melebihi acuan Pilkada (>500/TPS).")
    add()
    add(f"5.2. Perbandingan Kepadatan TPS Antar-{unit_title}:")
    add(f"     a. {unit_title} dengan Beban TPS Paling Padat (Perlu Antisipasi Antrean):")
    for kec, k_tot, tps, r in tps_load_ranked[:2]:
        status_risk = "Melebihi Pilkada 500" if r > 500 else ("Melebihi Pemilu 300" if r > 300 else "Di bawah acuan 300")
        add(f"        * {kec:<18}: {r:>5.1f} pemilih/TPS ({tps:>2} TPS, {k_tot:>6,} pemilih) -> [{status_risk}]")
    add(f"     b. {unit_title} dengan Beban TPS Rendah:")
    for kec, k_tot, tps, r in reversed(tps_load_ranked[-3:]):
        add(f"        * {kec:<18}: {r:>5.1f} pemilih/TPS ({tps:>2} TPS, {k_tot:>6,} pemilih)")
    add()

    add("6. REKOMENDASI TINDAK LANJUT PENGAWASAN UNTUK KPU")
    add("-" * 100)
    add(f"Berdasarkan hasil analisis data tersebut, {inst_short} menyampaikan beberapa")
    add(f"poin rekomendasi dan saran perbaikan kepada {prof.partner_kpu}:")
    add()
    add("1. TINDAKAN MENDESAK SEBELUM RAPAT PLENO PENETAPAN")
    if has_discrepancies(st):
        abs_disc_total = sum(abs(d) for _, d in disc_kecs_sorted)
        top_disc_str = ", ".join([f"{k} ({d:+d})" for k, d in disc_kecs_sorted[:2]])
        selisih_desc = f"{abs(tot_diff):,} pemilih" if tot_diff != 0 else f"{abs_disc_total:,} pemilih (saling-tutup)"
        add(f"1.1. Melakukan penelusuran nama dan alamat (by name by address) terhadap {selisih_desc} yang menjadi")
        add(f"     selisih di {len(disc_kecs_sorted)} {unit_lower} (terutama di {top_disc_str}) guna memastikan status dan sumber penambahan data.")
        add("1.2. Memberikan penjelasan tertulis dalam Berita Acara Rekapitulasi mengenai penyebab terjadinya selisih tersebut.")
    else:
        add(f"1.1. Mempertahankan ketelitian pencatatan dan memastikan seluruh data {unit_lower} tetap sinkron hingga penetapan resmi.")
    add()
    add("2. PEMUTAKHIRAN DATA KEMATIAN DAN DATA GANDA")
    pct_m_dyn = (tot_meninggal / tot_tms * 100) if tot_tms > 0 else 0
    add("2.1. Memperkuat kerja sama dengan Disdukcapil serta pemerintah desa/kelurahan untuk mempercepat")
    add(f"     pencoretan pemilih yang meninggal dunia ({tot_meninggal:,} orang / {pct_m_dyn:.1f}% total TMS) berdasarkan")
    add("     bukti surat kematian atau akta kematian.")
    add(f"2.2. Memastikan pemilih yang dicoret karena data ganda ({tot_ganda:,} orang) benar-benar telah diverifikasi,")
    add("     sehingga tidak menghilangkan hak pilih warga yang sah.")
    add()
    add("3. PEMENUHAN FASILITAS DAN AKSESIBILITAS DISABILITAS")
    top_dis_str = ", ".join([k for k, *_ in dis_ranked[:4]]) if dis_ranked else "-"
    add(f"3.1. Memastikan lokasi pendirian TPS bagi {tot_disabilitas:,} pemilih disabilitas (khususnya di {top_dis_str})")
    add("     ditempatkan pada lokasi yang datar, mudah diakses kursi roda, dan tidak bertangga.")
    netra_count = tot_dis_cats[5] if len(tot_dis_cats) > 5 else 0
    add(f"3.2. Memastikan ketersediaan alat bantu coblos braille bagi pemilih sensorik netra ({netra_count:,} orang)")
    add("     serta formulir pendampingan pemilih yang siap digunakan pada hari pemungutan suara.")
    add()
    add("4. EVALUASI DAN PENATAAN BEBAN TPS")
    if tps_load_ranked:
        top_load_kec, _, _, top_load_val = tps_load_ranked[0]
        add(f"4.1. Melakukan evaluasi terhadap jumlah pemilih di TPS yang sangat padat, khususnya di {unit_title} {top_load_kec}")
        add(f"     (rata-rata {top_load_val:.1f} pemilih per TPS), untuk dipertimbangkan pemecahan atau penambahan TPS")
        add("     pada tahapan pemilihan berikutnya agar proses pemungutan suara berjalan lancar dan tertib.")
    add()
    add("5. TINDAK LANJUT BERBASIS TIPOLOGI WILAYAH")
    if is_non_tahapan:
        add(f"5.1. {inst_short} (melalui Tim Pengawas PDPB) memfokuskan pengawasan uji petik faktual")
        add("     secara intensif di wilayah Kuadran 1 dan Kuadran 2 untuk memastikan akurasi data pemilih baru")
        add("     serta memverifikasi dokumen pendukung pemilih TMS secara langsung di lapangan.")
    else:
        add(f"5.1. Menginstruksikan {prof.sub_supervisor_label} di wilayah Kuadran 1 dan Kuadran 2 untuk melakukan uji petik faktual")
        add("     door-to-door secara intensif guna memastikan akurasi data pemilih baru dan memverifikasi dokumen pendukung TMS.")
    add()
    add("=" * 100)
    if analysis_result:
        add(analysis_text(analysis_result))
        add()
    add("CATATAN PENAFIAN (DISCLAIMER):")
    add(f"Catatan: Kami dari {inst_short}, menyadari sepenuhnya bahwa dokumen analisis ini")
    add("masih jauh dari kata sempurna dan memiliki banyak keterbatasan, terutama pada ruang lingkup sampel data")
    add("yang dimiliki. Karena itu, kami sangat terbuka terhadap masukan, koreksi, maupun fakta-fakta sebenarnya")
    add(f"di lapangan. Harapan kami sebagai pengawas pemilihan umum di {prof.institution_line2} agar hak pilih")
    add("masyarakat tetap terjaga dengan baik.")
    add("-" * 100)
    add(f"Dicetak pada tanggal: {tgl_cetak_full}")
    add("=" * 100)
    add(f"               DOKUMEN INI DIHASILKAN OTOMATIS OLEH SISTEM ANALISIS PDPB {inst_short.upper()}")
    add("=" * 100)
    return '\n'.join(lines)


def export_excel_workbook(
    out_path,
    summary_stats,
    extracted_data,
    pemilih_awal_dict,
    periode_str,
    *,
    app_profile=None,
    current_file=None,
    regions=None,
):
    """Mengekspor seluruh data 6 sheet (Form A, TMS, Disabilitas, Baru/Ubah, Aktif, Audit) ke Excel."""
    if not extracted_data:
        raise ValueError("Belum ada data Sidalih yang dimuat!")

    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    font_title = Font(name='Arial', size=11, bold=True)
    font_header = Font(name='Arial', size=10, bold=True)
    font_num_hdr = Font(name='Arial', size=9, italic=True)
    font_data = Font(name='Arial', size=10)
    font_total = Font(name='Arial', size=10, bold=True)
    font_small = Font(name='Arial', size=9)

    fill_header = PatternFill(start_color='E8E8E8', end_color='E8E8E8', fill_type='solid')
    fill_kpu_hdr = PatternFill(start_color='1F497D', end_color='1F497D', fill_type='solid')
    fill_alt = PatternFill(start_color='F2F5F9', end_color='F2F5F9', fill_type='solid')

    thin_border = Border(
        left=Side(style='thin', color='000000'), right=Side(style='thin', color='000000'),
        top=Side(style='thin', color='000000'), bottom=Side(style='thin', color='000000'),
    )
    total_border = Border(
        left=Side(style='thin', color='000000'), right=Side(style='thin', color='000000'),
        top=Side(style='thin', color='000000'), bottom=Side(style='double', color='000000'),
    )
    kpu_thin_border = Border(
        left=Side(style='thin', color='D9D9D9'), right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'), bottom=Side(style='thin', color='D9D9D9'),
    )

    periode_txt = (periode_str or "").strip()
    src_name = os.path.basename(current_file) if current_file else "Berkas Sidalih"
    prof = _resolve_profile(app_profile)
    active_regions = _resolve_regions(summary_stats, prof, regions=regions)
    unit_title = prof.sub_unit_label
    unit_lower = prof.sub_unit_plural
    default_map = dict(DEFAULT_KECAMATAN) if prof.scope_id == 'kab_tojo_una_una' else {}
    awal_map = pemilih_awal_dict or {}

    tms_src = extracted_data.get('tms', {})
    baru_src = extracted_data.get('baru_ubah', {}) or extracted_data.get('baru', {})
    dis_src = extracted_data.get('disabilitas', {})
    aktif_src = extracted_data.get('aktif', {})

    # --- SHEET 1: Form A.DPB3 ---
    ws1 = wb.active
    ws1.title = 'Form A.DPB3'
    ws1.views.sheetView[0].showGridLines = True
    ws1['Q2'] = 'Form A.DPB3'
    ws1['Q2'].font = Font(name='Arial', size=10, bold=True)
    ws1['Q2'].alignment = Alignment(horizontal='right')
    ws1['Q3'] = prof.scope_title if prof.is_provinsi else 'Kabupaten/Kota'
    ws1['Q3'].font = Font(name='Arial', size=10, bold=True)
    ws1['Q3'].alignment = Alignment(horizontal='right')

    for r, text in (
        (5, 'Alat Kerja Pengawasan Pemutakhiran Data Pemilih Berkelanjutan'),
        (6, 'Metode Pengawasan Langsung'),
        (7, 'Hasil Pengawasan Pemutakhiran Data Pemilih Berkelanjutan'),
    ):
        ws1.merge_cells(start_row=r, start_column=1, end_row=r, end_column=17)
        cell = ws1.cell(row=r, column=1, value=text)
        cell.font = font_title
        cell.alignment = Alignment(horizontal='center', vertical='center')

    if prof.is_provinsi:
        ws1['A9'] = 'Provinsi                     : Sulawesi Tengah'
        ws1['A10'] = f'Cakupan                      : {len(active_regions)} {unit_title}'
    else:
        ws1['A9'] = f'Nama {prof.scope_title}: {prof.region_name}'
        ws1['A10'] = 'Provinsi                     : Sulawesi Tengah'
    ws1['A9'].font = Font(name='Arial', size=10)
    ws1['A10'].font = Font(name='Arial', size=10)
    ws1['A11'] = f'Periode penetapan PDPB: {periode_txt}'
    ws1['A11'].font = Font(name='Arial', size=10)

    for start_col, end_col, text in (
        (1, 1, 'No'),
        (2, 2, f'Nama {unit_title}'),
        (3, 3, 'Jumlah Pemilih'),
        (4, 11, 'Jumlah pemilih yang tidak memenuhi syarat'),
        (12, 16, 'Jumlah pemilih baru'),
        (17, 17, 'Jumlah pemilih hasil pemutakhiran'),
    ):
        if start_col != end_col:
            ws1.merge_cells(start_row=13, start_column=start_col, end_row=13, end_column=end_col)
        cell = ws1.cell(row=13, column=start_col, value=text)
        cell.font = font_header
        cell.fill = fill_header
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

    for c in range(1, 18):
        ws1.cell(row=13, column=c).border = thin_border
        ws1.cell(row=13, column=c).fill = fill_header
        c14 = ws1.cell(row=14, column=c, value=f'({c})')
        c14.font = font_num_hdr
        c14.fill = fill_header
        c14.alignment = Alignment(horizontal='center', vertical='center')
        c14.border = thin_border

    ws1.row_dimensions[13].height = 36
    ws1.row_dimensions[14].height = 20

    start_row = 15
    for idx, kec in enumerate(active_regions):
        r = start_row + idx
        c3 = awal_map.get(kec, default_map.get(kec, 0))
        tms_list = tms_src.get(kec, [0] * 9)
        baru_dict = baru_src.get(kec, {})
        tot_baru = baru_dict.get('total_baru', 0) if isinstance(baru_dict, dict) else (baru_dict[4] if isinstance(baru_dict, list) and len(baru_dict) > 4 else 0)

        ws1.cell(row=r, column=1, value=idx + 1).alignment = Alignment(horizontal='center', vertical='center')
        ws1.cell(row=r, column=2, value=kec).alignment = Alignment(horizontal='left', vertical='center')
        cell_c3 = ws1.cell(row=r, column=3, value=c3)
        cell_c3.number_format = '#,##0'
        cell_c3.alignment = Alignment(horizontal='right', vertical='center')

        for t_idx in range(8):
            val = tms_list[t_idx] if t_idx < len(tms_list) else 0
            c_t = ws1.cell(row=r, column=4 + t_idx, value=val)
            c_t.number_format = '#,##0'
            c_t.alignment = Alignment(horizontal='right', vertical='center')

        c_b = ws1.cell(row=r, column=12, value=tot_baru if tot_baru > 0 else None)
        if tot_baru > 0:
            c_b.number_format = '#,##0'
        c_b.alignment = Alignment(horizontal='right', vertical='center')

        c17 = ws1.cell(row=r, column=17, value=f'=C{r}-SUM(D{r}:K{r})+SUM(L{r}:P{r})')
        c17.number_format = '#,##0'
        c17.alignment = Alignment(horizontal='right', vertical='center')

        for c in range(1, 18):
            ws1.cell(row=r, column=c).border = thin_border
            ws1.cell(row=r, column=c).font = font_data
        ws1.row_dimensions[r].height = 20

    tot_row = start_row + len(active_regions)
    ws1.merge_cells(start_row=tot_row, start_column=1, end_row=tot_row, end_column=2)
    lbl = ws1.cell(row=tot_row, column=1, value='Jumlah Total')
    lbl.font = font_total
    lbl.alignment = Alignment(horizontal='left', vertical='center')

    for c in range(1, 18):
        cell = ws1.cell(row=tot_row, column=c)
        cell.border = total_border
        cell.font = font_total
    for c in range(3, 18):
        col_let = get_column_letter(c)
        cell = ws1.cell(row=tot_row, column=c, value=f'=SUM({col_let}{start_row}:{col_let}{tot_row - 1})')
        cell.number_format = '#,##0'
        cell.alignment = Alignment(horizontal='right')
    ws1.row_dimensions[tot_row].height = 22

    p_start = tot_row + 3
    ws1.cell(row=p_start, column=1, value='Panduan pengisian form').font = Font(name='Arial', size=10, bold=True)
    for idx, (k, v) in enumerate([
        ('Kolom (1)', 'Diisi nomor urut;'),
        ('Kolom (2)', f'Diisi nama {unit_lower};'),
        ('Kolom (3)', 'Diisi jumlah pemilih sebelum dimutakhirkan (menggunakan hasil pemutakhiran TW sebelumnya);'),
        ('Kolom (4)', 'Diisi jumlah pemilih tidak memenuhi syarat karena meninggal;'),
        ('Kolom (5)', 'Diisi jumlah pemilih tidak memenuhi syarat karena ganda;'),
        ('Kolom (6)', 'Diisi jumlah pemilih tidak memenuhi syarat karena di bawah umur;'),
        ('Kolom (7)', 'Diisi jumlah pemilih tidak memenuhi syarat karena pindah domisili;'),
        ('Kolom (8)', 'Diisi jumlah pemilih tidak memenuhi syarat karena WNA;'),
        ('Kolom (9)', 'Diisi jumlah pemilih tidak memenuhi syarat karena menjadi prajurit TNI;'),
        ('Kolom (10)', 'Diisi jumlah pemilih tidak memenuhi syarat karena menjadi anggota POLRI;'),
        ('Kolom (11)', 'Diisi jumlah pemilih tidak memenuhi syarat karena TPS tidak sesuai / lainnya;'),
        ('Kolom (12)', 'Diisi jumlah pemilih baru;'),
        ('Kolom (13)-(16)', 'Diisi rincian pemilih baru lainnya (jika ada);'),
        ('Kolom (17)', 'Diisi jumlah pemilih hasil pemutakhiran.'),
    ]):
        curr_r = p_start + 1 + idx
        ws1.cell(row=curr_r, column=1, value=k).font = font_small
        ws1.merge_cells(start_row=curr_r, start_column=2, end_row=curr_r, end_column=7)
        ws1.cell(row=curr_r, column=2, value=v).font = font_small

    for col_idx, width in {1: 6, 2: 24, 3: 16, 4: 7, 5: 7, 6: 7, 7: 7, 8: 7, 9: 7, 10: 7, 11: 7, 12: 8, 13: 7, 14: 7, 15: 7, 16: 7, 17: 18}.items():
        ws1.column_dimensions[get_column_letter(col_idx)].width = width

    def _populate_standard_sheet(sheet_title, banner, headers_list, row_builder, num_cols, col_width_fn):
        ws = wb.create_sheet(title=sheet_title)
        ws.views.sheetView[0].showGridLines = True
        ws['A1'] = banner
        ws['A1'].font = Font(name='Arial', size=12, bold=True, color='1F497D')
        ws['A2'] = f'Periode: {periode_txt} | Sumber: {src_name}'
        ws['A2'].font = Font(name='Arial', size=9, italic=True)
        for c_idx, h in enumerate(headers_list, 1):
            c = ws.cell(row=4, column=c_idx, value=h)
            c.font = Font(name='Arial', size=9, bold=True, color='FFFFFF')
            c.fill = fill_kpu_hdr
            c.alignment = Alignment(horizontal='center', vertical='center')
        for r_idx, kec in enumerate(active_regions, 5):
            for c_idx, val in enumerate(row_builder(r_idx - 4, kec), 1):
                c = ws.cell(row=r_idx, column=c_idx, value=val)
                c.font = font_data
                c.border = kpu_thin_border
                if (r_idx - 4) % 2 == 1:
                    c.fill = fill_alt
                if c_idx == 2:
                    c.alignment = Alignment(horizontal='left')
                elif c_idx == 1:
                    c.alignment = Alignment(horizontal='center')
                else:
                    c.alignment = Alignment(horizontal='right')
                    c.number_format = '#,##0'
        tot_r = 5 + len(active_regions)
        ws.cell(row=tot_r, column=2, value='Jumlah Total').font = font_total
        ws.cell(row=tot_r, column=2).border = total_border
        ws.cell(row=tot_r, column=1).border = total_border
        for c_idx in range(3, num_cols + 1):
            col_l = get_column_letter(c_idx)
            c = ws.cell(row=tot_r, column=c_idx, value=f'=SUM({col_l}5:{col_l}{tot_r - 1})')
            c.font = font_total
            c.border = total_border
            c.alignment = Alignment(horizontal='right')
            c.number_format = '#,##0'
        for c in range(1, num_cols + 1):
            ws.column_dimensions[get_column_letter(c)].width = col_width_fn(c)

    # --- SHEET 2..5 ---
    _populate_standard_sheet(
        'Pemilih Tersaring (TMS)',
        'REKAPITULASI JUMLAH PEMILIH TERSARING (TMS) - SIDALIH KPU',
        ['No', f'Wilayah / {unit_title}', 'Meninggal', 'Ganda', 'Dibawah Umur', 'Pindah Domisili', 'WNA', 'TNI', 'Polri', 'TPS Tdk Sesuai', 'Total TMS'],
        lambda no, kec: [no, kec] + (tms_src.get(kec, [0] * 9))[:8] + [sum((tms_src.get(kec, [0] * 9))[:8])],
        11, lambda c: 6 if c == 1 else (22 if c == 2 else 14),
    )
    _populate_standard_sheet(
        'Pemilih Disabilitas',
        'REKAPITULASI JUMLAH PEMILIH DISABILITAS - SIDALIH KPU',
        ['No', f'Wilayah / {unit_title}', 'Fisik', 'Intelektual', 'Mental', 'Sensorik Wicara', 'Sensorik Rungu', 'Sensorik Netra', 'Total Disabilitas'],
        lambda no, kec: [no, kec] + (dis_src.get(kec, [0] * 7))[:6] + [sum((dis_src.get(kec, [0] * 7))[:6])],
        9, lambda c: 6 if c == 1 else (22 if c == 2 else 15),
    )
    _populate_standard_sheet(
        'Pemilih Baru & Ubah',
        'REKAPITULASI PEMILIH BARU & UBAH DATA - SIDALIH KPU',
        ['No', f'Wilayah / {unit_title}', 'Baru Laki-Laki', 'Baru Perempuan', 'Total Pemilih Baru', 'Ubah Laki-Laki', 'Ubah Perempuan', 'Total Ubah Data'],
        lambda no, kec: (lambda b: [no, kec, b.get('baru_lk', 0), b.get('baru_pr', 0), b.get('total_baru', 0), b.get('ubah_lk', 0), b.get('ubah_pr', 0), b.get('total_ubah', 0)])(baru_src.get(kec, {}) if isinstance(baru_src.get(kec, {}), dict) else {}),
        8, lambda c: 6 if c == 1 else (22 if c == 2 else 16),
    )
    _populate_standard_sheet(
        'Pemilih Aktif',
        'REKAPITULASI JUMLAH PEMILIH AKTIF & TPS - SIDALIH KPU',
        ['No', f'Wilayah / {unit_title}', 'Jumlah TPS', 'Laki-Laki', 'Perempuan', 'Total Pemilih Aktif'],
        lambda no, kec: (lambda a: [no, kec, a.get('tps', 0), a.get('lk', 0), a.get('pr', 0), a.get('total', 0)])(aktif_src.get(kec, {})),
        6, lambda c: 6 if c == 1 else (22 if c == 2 else 16),
    )

    # --- SHEET 6: Analisis Audit & Selisih ---
    ws_audit = wb.create_sheet(title='Analisis Audit & Selisih')
    ws_audit.views.sheetView[0].showGridLines = True
    ws_audit['A1'] = 'ANALISIS AUDIT KOMPARASI FORM A BAWASLU VS SIDALIH KPU'
    ws_audit['A1'].font = Font(name='Arial', size=12, bold=True, color='1F497D')
    ws_audit['A2'] = f'Pemeriksaan Selisih Pergerakan Data Pemilih, Pertumbuhan Bersih & Kepadatan TPS | Periode: {periode_txt}'
    ws_audit['A2'].font = Font(name='Arial', size=9, italic=True)

    audit_hdrs = [
        'No', unit_title, 'Pemilih Awal', 'Total TMS', 'Pemilih Baru',
        'Hasil Form A (BA)', 'Pemilih Aktif KPU', 'Selisih Data', 'Status Audit',
        'Pertumbuhan Bersih (Net)', 'Ubah Elemen Data', 'Jumlah TPS', 'Kepadatan (Pem/TPS)',
    ]
    for c_idx, h in enumerate(audit_hdrs, 1):
        c = ws_audit.cell(row=4, column=c_idx, value=h)
        c.font = Font(name='Arial', size=9, bold=True, color='FFFFFF')
        c.fill = fill_kpu_hdr
        c.alignment = Alignment(horizontal='center', vertical='center')

    for r_idx, kec in enumerate(active_regions, 5):
        c3 = awal_map.get(kec, default_map.get(kec, 0))
        tms_sum = sum((tms_src.get(kec, [0] * 9))[:8])
        baru_dict = baru_src.get(kec, {})
        baru_sum = baru_dict.get('total_baru', 0) if isinstance(baru_dict, dict) else 0
        ubah_sum = baru_dict.get('total_ubah', 0) if isinstance(baru_dict, dict) else 0
        form_a_res = c3 - tms_sum + baru_sum
        a_info = aktif_src.get(kec, {})
        kpu_act = a_info.get('total', 0)
        tps_n = a_info.get('tps', 0)
        density = round(kpu_act / tps_n, 1) if tps_n > 0 else 0
        net_growth = baru_sum - tms_sum
        diff = kpu_act - form_a_res
        status_txt = "Klop (Sinkron)" if diff == 0 else f"Selisih ({diff:+d})"

        row_vals = [r_idx - 4, kec, c3, tms_sum, baru_sum, form_a_res, kpu_act, diff, status_txt, net_growth, ubah_sum, tps_n, density]
        for c_idx, val in enumerate(row_vals, 1):
            c = ws_audit.cell(row=r_idx, column=c_idx, value=val)
            c.font = font_data
            c.border = kpu_thin_border
            if diff != 0 and c_idx in (8, 9):
                c.fill = PatternFill(start_color='FFD2D2', end_color='FFD2D2', fill_type='solid')
                c.font = Font(name='Arial', size=10, bold=True, color='9C0006')
            elif diff == 0 and c_idx in (8, 9):
                c.fill = PatternFill(start_color='C6EFCE', end_color='C6EFCE', fill_type='solid')
                c.font = Font(name='Arial', size=10, color='006100')
            elif (r_idx - 4) % 2 == 1:
                c.fill = fill_alt
            if c_idx == 2:
                c.alignment = Alignment(horizontal='left')
            elif c_idx in (1, 8, 9):
                c.alignment = Alignment(horizontal='center')
            else:
                c.alignment = Alignment(horizontal='right')
                c.number_format = '#,##0' if c_idx != 13 else '#,##0.0'

    tot_r_audit = 5 + len(active_regions)
    ws_audit.cell(row=tot_r_audit, column=2, value='Jumlah Total').font = font_total
    ws_audit.cell(row=tot_r_audit, column=2).border = total_border
    ws_audit.cell(row=tot_r_audit, column=1).border = total_border
    for c_idx in range(3, 9):
        col_l = get_column_letter(c_idx)
        c = ws_audit.cell(row=tot_r_audit, column=c_idx, value=f'=SUM({col_l}5:{col_l}{tot_r_audit - 1})')
        c.font = font_total
        c.border = total_border
        c.alignment = Alignment(horizontal='right')
        c.number_format = '#,##0'
    ws_audit.cell(row=tot_r_audit, column=9, value=f'=IF(COUNTIF(H5:H{tot_r_audit - 1},"<>0")=0,"Klop (Sinkron)","Selisih")')
    ws_audit.cell(row=tot_r_audit, column=9).font = font_total
    ws_audit.cell(row=tot_r_audit, column=9).border = total_border
    ws_audit.cell(row=tot_r_audit, column=9).alignment = Alignment(horizontal='center')
    for c_idx in (10, 11, 12):
        col_l = get_column_letter(c_idx)
        c = ws_audit.cell(row=tot_r_audit, column=c_idx, value=f'=SUM({col_l}5:{col_l}{tot_r_audit - 1})')
        c.font = font_total
        c.border = total_border
        c.alignment = Alignment(horizontal='right')
        c.number_format = '#,##0'
    ws_audit.cell(row=tot_r_audit, column=13, value=f'=IF(L{tot_r_audit}>0,G{tot_r_audit}/L{tot_r_audit},0)')
    ws_audit.cell(row=tot_r_audit, column=13).font = font_total
    ws_audit.cell(row=tot_r_audit, column=13).border = total_border
    ws_audit.cell(row=tot_r_audit, column=13).alignment = Alignment(horizontal='right')
    ws_audit.cell(row=tot_r_audit, column=13).number_format = '#,##0.0'
    for c in range(1, 14):
        ws_audit.column_dimensions[get_column_letter(c)].width = 6 if c == 1 else (22 if c == 2 else 17)

    wb.save(out_path)
    return out_path


class PDPBConverterApp:
    """Fasad ringan agar proxy dan test legacy tetap kompatibel tanpa mengimpor Tkinter."""

    def _active_profile(self):
        return _resolve_profile(getattr(self, 'app_profile', None))

    def _active_regions(self):
        return _resolve_regions(getattr(self, 'summary_stats', None), self._active_profile())

    def is_non_tahapan_mode(self):
        combo = getattr(self, 'combo_mode_tahapan', None)
        if combo is not None:
            if hasattr(combo, 'currentText') and combo.currentText():
                return "Non-Tahapan" in combo.currentText()
            if hasattr(combo, 'get') and combo.get():
                return "Non-Tahapan" in combo.get()
        return getattr(self, 'is_non_tahapan', True)

    def get_short_names(self, kec_names):
        return get_short_names(kec_names)

    def calculate_volatility_dataset(self, slice_data=None):
        regions = self._active_regions() if hasattr(self, '_active_regions') else None
        return calculate_volatility_dataset(getattr(self, 'summary_stats', None), slice_data=slice_data, regions=regions)

    def generate_report_diagrams(self, out_dir):
        periode_lbl = self.periode_entry.get().strip() if hasattr(self, 'periode_entry') else ""
        paths, metrics, can_project = generate_report_diagrams_files(
            self.summary_stats,
            out_dir,
            app_profile=self._active_profile(),
            timeline_datasets=getattr(self, 'timeline_datasets', None),
            periode_label=periode_lbl,
            require_consecutive_periods=getattr(self, 'require_consecutive_periods', False),
        )
        self.report_projection_available = can_project
        return paths, metrics

    def _build_python_docx(self, docx_path, chart_paths, proj_metrics, periode_str):
        return build_python_docx_file(
            docx_path,
            self.summary_stats,
            chart_paths,
            proj_metrics,
            periode_str,
            app_profile=self._active_profile(),
            is_non_tahapan=self.is_non_tahapan_mode(),
            analysis_result=getattr(self, 'analysis_result', None),
            report_projection_available=getattr(self, 'report_projection_available', True),
            regions=self._active_regions(),
        )

    def generate_laporan_eksekutif(self):
        st = getattr(self, 'summary_stats', None)
        if not st:
            return
        periode = self.periode_entry.get().strip() if hasattr(self, 'periode_entry') else ""
        report_content = generate_laporan_eksekutif_text(
            st,
            periode,
            app_profile=self._active_profile(),
            is_non_tahapan=self.is_non_tahapan_mode(),
            analysis_result=getattr(self, 'analysis_result', None),
            regions=self._active_regions(),
        )
        if hasattr(self, 'txt_laporan') and self.txt_laporan is not None:
            self.txt_laporan.delete('1.0', 'end')
            self.txt_laporan.insert('end', report_content)
        return report_content

    def export_to_excel(self, out_path=None):
        if not getattr(self, 'extracted_data', None):
            return None
        periode_txt = self.periode_entry.get().strip() if hasattr(self, 'periode_entry') else ""
        if not out_path:
            raise ValueError("Path tujuan file Excel wajib diberikan.")
        saved = export_excel_workbook(
            out_path,
            getattr(self, 'summary_stats', None),
            self.extracted_data,
            getattr(self, 'pemilih_awal_dict', None),
            periode_txt,
            app_profile=self._active_profile(),
            current_file=getattr(self, 'current_file', None),
            regions=self._active_regions(),
        )
        if hasattr(self, 'status_lbl') and self.status_lbl is not None:
            self.status_lbl.config(
                text=f"Berhasil menyimpan file Excel lengkap: {os.path.basename(str(saved))}",
                foreground='#006600',
            )
        return saved
