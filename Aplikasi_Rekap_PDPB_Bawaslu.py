"""
Aplikasi Rekapitulasi PDPB Bawaslu (Konversi Sidalih KPU ke Form A.DPB3 & Dashboard Visual Analitik)
Pengembang: Bawaslu Kabupaten Tojo Una-Una
Tahun: 2026
"""

import os
import sys
import re
import tempfile
import email
import math
import statistics
from app_language import DIVISION_NAME
from data_analysis import linear_fit, quality_checks, has_discrepancies, as_text as analysis_text, sections as analysis_sections
import glob
import json
import copy
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from bs4 import BeautifulSoup
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import matplotlib
if 'PySide6' not in sys.modules and 'PyQt6' not in sys.modules:
    try:
        matplotlib.use('TkAgg')
    except Exception:
        pass
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# ReportLab & python-docx untuk Ekspor Laporan Eksekutif (PDF & Word)
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Table as RLTable, TableStyle, Image as RLImage,
    Spacer, PageBreak, KeepTogether, HRFlowable
)
from reportlab.pdfgen import canvas

import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn


def set_docx_cell_shading(cell, color_hex):
    """Mengatur warna latar belakang sel tabel Word (.docx)."""
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shd)


def set_docx_cell_left_border(cell, color_hex="#0F2C59", sz="36"):
    """Mengatur garis aksen vertikal kiri pada kotak callout Word (.docx)."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(f'''
        <w:tcBorders {nsdecls("w")}>
            <w:top w:val="none"/>
            <w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>
            <w:bottom w:val="none"/>
            <w:right w:val="none"/>
        </w:tcBorders>
    ''')
    tcPr.append(tcBorders)


def set_docx_cell_box_border(cell, color_hex="#CBD5E1", sz="4"):
    """Mengatur garis tepi sel tabel Word (.docx)."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(f'''
        <w:tcBorders {nsdecls("w")}>
            <w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>
            <w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>
            <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>
            <w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color_hex}"/>
        </w:tcBorders>
    ''')
    tcPr.append(tcBorders)


class NumberedCanvas(canvas.Canvas):
    """Canvas PDF dua tahap untuk menghasilkan nomor halaman 'Halaman X dari Y' dan running header/footer."""
    def __init__(self, *args, **kwargs):
        super(NumberedCanvas, self).__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super(NumberedCanvas, self).showPage()
        super(NumberedCanvas, self).save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        # Running Header
        self.setStrokeColor(colors.HexColor('#CBD5E1'))
        self.setLineWidth(0.6)
        self.line(45, 805, 550, 805)
        self.setFont('Helvetica-Bold', 7)
        self.setFillColor(colors.HexColor('#0F2C59'))
        self.drawString(45, 810, 'BAWASLU KABUPATEN TOJO UNA-UNA')
        self.setFont('Helvetica', 7)
        self.setFillColor(colors.HexColor('#64748B'))
        self.drawRightString(550, 810, 'LAPORAN ANALISIS EKSEKUTIF PENGAWASAN PDPB')

        # Running Footer
        self.setStrokeColor(colors.HexColor('#CBD5E1'))
        self.setLineWidth(0.6)
        self.line(45, 42, 550, 42)
        self.setFont('Helvetica', 7)
        self.setFillColor(colors.HexColor('#64748B'))
        now_dt = datetime.now()
        tgl_footer = f"{now_dt.day} {BULAN_INDONESIA.get(now_dt.month, '')} {now_dt.year}"
        self.drawString(45, 32, f'Dokumen Analisis Data PDPB | Dicetak pada tanggal: {tgl_footer}')
        self.drawRightString(550, 32, f'Halaman {self._pageNumber} dari {page_count}')
        self.restoreState()


# Kamus Nama Bulan Indonesia Resmi
BULAN_INDONESIA = {
    1: 'Januari', 2: 'Februari', 3: 'Maret', 4: 'April', 5: 'Mei', 6: 'Juni',
    7: 'Juli', 8: 'Agustus', 9: 'September', 10: 'Oktober', 11: 'November', 12: 'Desember'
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
    import hashlib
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

    tables = soup.find_all('table')
    for t in tables:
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
    data = {key: {} for key in ('aktif','tms','baru_ubah','disabilitas')}
    quality = {'issues': [], 'reported_totals': {}}
    fields = {'aktif': ('tps','lk','pr','total'),
              'baru_ubah': ('baru_lk','baru_pr','ubah_lk','ubah_pr','total_baru','total_ubah')}
    headers = {
        'aktif': [('tps','jumlahtps'),('lk','lakilaki'),('pr','perempuan'),('total','jumlah')],
        'tms': [('meninggal',),('ganda',),('dibawahumur',),('pindahdomisili','pindah'),('wna',),('tni',),('polri',),('tpstidaksesuai','tps'),('tms','totaltms')],
        'baru_ubah': [('barulakilaki','barulk'),('baruperempuan','barupr'),('ubahlakilaki','ubahlk'),('ubahperempuan','ubahpr'),('totalbaru',),('totalubah',)],
        'disabilitas': [('fisik',),('intelektual',),('mental',),('sensorikwicara','wicara'),('sensorikrungu','rungu'),('sensoriknetra','netra')],
    }
    for table in tables_data:
        if not table:
            continue
        header = ' '.join(table[0]).lower()
        key = ('baru_ubah' if 'ubah' in header and 'baru' in header else
               'disabilitas' if 'fisik' in header and 'mental' in header else
               'tms' if 'meninggal' in header and 'ganda' in header else
               'aktif' if 'tps' in header and ('lk' in header or 'laki' in header) else None)
        if not key:
            continue
        count = {'aktif':4,'tms':9,'baru_ubah':6,'disabilitas':6}[key]
        normalized = [re.sub(r'[^a-z0-9]','',value.lower()) for value in table[0][1:]]
        col_indices = []
        for aliases in headers[key]:
            matched_idx = next((idx for idx, value in enumerate(normalized) if value in aliases), None)
            if matched_idx is None:
                break
            col_indices.append(matched_idx)
        if len(col_indices) != count or len(set(col_indices)) != count:
            quality['issues'].append(dict(status='Belum lengkap',region='Wilayah',check='Susunan kolom '+key,
                detail='Judul atau urutan kolom tabel belum dikenali. Tabel tidak dipakai agar angka tidak tertukar.'))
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
                    value = raw_cells[idx].strip().replace('\u00a0','')
                    if not re.fullmatch(r'(?:\d+|\d{1,3}([.,])\d{3}(?:\1\d{3})*)', value):
                        raise ValueError('Ada angka kosong atau format angka tidak dikenali.')
                    values.append(int(value.replace(',','').replace('.','')))
                if name in ('TOTAL', 'JUMLAH', 'JUMLAH TOTAL') or name.startswith(('TOTAL ', 'JUMLAH ')):
                    quality['reported_totals'][key] = values
                    continue
                if name in data[key]:
                    raise ValueError('Nama wilayah muncul lebih dari sekali dalam tabel yang sama.')
                data[key][name] = dict(zip(fields[key],values)) if key in fields else values
                if key == 'disabilitas':
                    data[key][name].append(sum(values))
            except ValueError as exc:
                quality['issues'].append(dict(status='Belum lengkap',region=name or 'Wilayah',
                    check={'aktif':'Pemilih aktif','tms':'TMS','baru_ubah':'Baru dan ubah data','disabilitas':'Disabilitas'}[key], detail=str(exc)))
    data['_quality'] = quality
    return data


def detect_sidalih_period(file_path="", metadata=None):
    """
    Mendeteksi otomatis periode data (Triwulan I/II/III/IV beserta tanggal/revisi spesifik)
    berdasarkan metadata HTML, kop resmi Sidalih, atau nama file.
    """
    if file_path and "Baseline" in file_path:
        return "Baseline TW II (Juni 2026)"

    text_to_search = ""
    if metadata:
        text_to_search += " " + str(metadata.get('tahapan', '')) + " " + str(metadata.get('periode', '')) + " " + str(metadata.get('title', ''))
    if file_path:
        text_to_search += " " + os.path.basename(file_path)

    text_upper = text_to_search.upper()

    # Tahun
    y_m = re.search(r'20\d\d', text_upper)
    year = int(y_m.group(0)) if y_m else 2026

    # Triwulan
    quarter = 0
    if any(k in text_upper for k in ["TRIWULAN 4", "TRIWULAN IV", "TW 4", "TW4", "TW-4", "DESEMBER"]):
        quarter = 4
    elif any(k in text_upper for k in ["TRIWULAN 3", "TRIWULAN III", "TW 3", "TW3", "TW-3", "SEPTEMBER"]):
        quarter = 3
    elif any(k in text_upper for k in ["TRIWULAN 2", "TRIWULAN II", "TW 2", "TW2", "TW-2", "JUNI"]):
        quarter = 2
    elif any(k in text_upper for k in ["TRIWULAN 1", "TRIWULAN I", "TW 1", "TW1", "TW-1", "MARET"]):
        quarter = 1

    months = {'JANUARI': 1, 'FEBRUARI': 2, 'MARET': 3, 'APRIL': 4, 'MEI': 5, 'JUNI': 6,
              'JULI': 7, 'AGUSTUS': 8, 'SEPTEMBER': 9, 'OKTOBER': 10, 'NOVEMBER': 11, 'DESEMBER': 12}
    month = 0
    for m_name, m_num in months.items():
        if m_name in text_upper:
            month = m_num
            break

    if quarter == 0:
        if month in (1, 2, 3): quarter = 1
        elif month in (4, 5, 6): quarter = 2
        elif month in (7, 8, 9): quarter = 3
        elif month in (10, 11, 12): quarter = 4
        else: quarter = 3

    fn_upper = os.path.basename(file_path).upper() if file_path else ""
    d_m = re.search(r'(?<!TW\s)(?<!TRIWULAN\s)\b([1-3]?[0-9])\s+(JANUARI|FEBRUARI|MARET|APRIL|MEI|JUNI|JULI|AGUSTUS|SEPTEMBER|OKTOBER|NOVEMBER|DESEMBER)', fn_upper)
    day = int(d_m.group(1)) if d_m else 0

    q_roman = {1: 'I', 2: 'II', 3: 'III', 4: 'IV'}.get(quarter, 'III')
    q_month_name = {1: 'Maret', 2: 'Juni', 3: 'September', 4: 'Desember'}.get(quarter, 'September')

    if day > 0:
        return f"Triwulan {q_roman} ({day} {q_month_name} {year})"
    else:
        if "KOMISI PEMILIHAN UMUM" in fn_upper:
            return f"Triwulan {q_roman} (Sidalih Akhir {year})"
        return f"Triwulan {q_roman} ({q_month_name} {year})"


def get_period_sort_key(label, file_path=""):
    """Menghasilkan kunci urutan kronologis (tahun, bulan, hari, tie_breaker) untuk repositori timeline."""
    text = (label + " " + file_path).upper()
    if 'BASELINE' in text:
        return (2026, 6, 30, 0)

    y_m = re.search(r'20\d\d', text)
    year = int(y_m.group(0)) if y_m else 2026

    months = {'JANUARI': 1, 'FEBRUARI': 2, 'MARET': 3, 'APRIL': 4, 'MEI': 5, 'JUNI': 6,
              'JULI': 7, 'AGUSTUS': 8, 'SEPTEMBER': 9, 'OKTOBER': 10, 'NOVEMBER': 11, 'DESEMBER': 12,
              'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MEI': 5, 'JUN': 6,
              'JUL': 7, 'AGT': 8, 'SEP': 9, 'OKT': 10, 'NOV': 11, 'DES': 12}
    month = 0
    for m_name, m_num in months.items():
        if m_name in text:
            month = m_num
            break

    if month == 0:
        if 'TRIWULAN 4' in text or 'TRIWULAN IV' in text or 'TW 4' in text: month = 12
        elif 'TRIWULAN 3' in text or 'TRIWULAN III' in text or 'TW 3' in text: month = 9
        elif 'TRIWULAN 2' in text or 'TRIWULAN II' in text or 'TW 2' in text: month = 6
        elif 'TRIWULAN 1' in text or 'TRIWULAN I' in text or 'TW 1' in text: month = 3
        else: month = 9

    d_m = re.search(r'(?<!TW\s)(?<!TRIWULAN\s)\b([1-3]?[0-9])\s+(JANUARI|FEBRUARI|MARET|APRIL|MEI|JUNI|JULI|AGUSTUS|SEPTEMBER|OKTOBER|NOVEMBER|DESEMBER)', text)
    day = int(d_m.group(1)) if d_m else 28

    order_tie = 99 if 'AKHIR' in text else 0
    return (year, month, day, order_tie)


def calculate_ols_regression(x_vals, y_vals):
    """
    Menghitung Ordinary Least Squares (OLS) Linear Regression: y = m*x + c,
    beserta koefisien determinasi R^2 dan standard error of the estimate (s_yx).
    """
    return linear_fit(x_vals, y_vals)


def parse_dataset_summary(file_path):
    """Membaca dan merangkum metrik lengkap satu file Sidalih (.mhtml / .html) atau Snapshot Berkas Revisi (.pdpb / .json) untuk keperluan komparasi dinamis."""
    import hashlib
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
            'title': snapshot.get('label', '')
        }
        data = snapshot.get('extracted_data', {})
        period_lbl = snapshot.get('label', f"Revisi {detect_sidalih_period(file_path, meta)}")
        sort_k = get_period_sort_key(period_lbl, file_path)
    else:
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

    tot_baru = sum(d.get('total_baru', 0) if isinstance(d, dict) else (d[4] if isinstance(d, list) and len(d) > 4 else 0) for d in baru_map.values())
    tot_ubah = sum(d.get('total_ubah', 0) if isinstance(d, dict) else (d[5] if isinstance(d, list) and len(d) > 5 else 0) for d in baru_map.values())

    tot_tms = sum(sum(t[:8]) for t in tms_map.values())
    tot_meninggal = sum(t[0] for t in tms_map.values() if len(t) > 0)
    tot_pindah = sum(t[3] for t in tms_map.values() if len(t) > 3)
    tot_ganda = sum(t[1] for t in tms_map.values() if len(t) > 1)

    tot_disabilitas = sum(sum(d[:6]) for d in dis_map.values())

    per_kec = {}
    region_names = list(dict.fromkeys([
        *aktif_map.keys(), *tms_map.keys(),
        *baru_map.keys(), *dis_map.keys()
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
        t = tms_map.get(kec, [0]*9)
        d = dis_map.get(kec, [0]*7)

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
            'rata_tps': (kpu_val / max(1, tps_val)) if tps_val > 0 else 0
        }
        per_kec[kec]['presence'] = {table: kec in data.get(table,{}) for table in ('aktif','tms','baru_ubah','disabilitas')}
        per_kec[kec]['tms_cats'] = list(t[:8])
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
        'per_kec': per_kec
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
            'aktif': v,
            'lk': 0, 'pr': 0,
            'tps': 0,
            'baru': 0, 'ubah': 0,
            'tms': 0, 'meninggal': 0, 'pindah': 0, 'ganda': 0,
            'disabilitas': 0,
            'dis_list': [0]*7,
            'rata_tps': 0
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
        'per_kec': per_kec
    }


class ModernKPICard(tk.Frame):
    """Widget Kartu Metrik Ringkasan Data."""
    def __init__(self, parent, title, value="0", subtext="", bg_color="#FFFFFF", border_color="#1F497D", text_color="#1F497D"):
        super().__init__(parent, bg=bg_color, highlightbackground=border_color, highlightthickness=2, padx=12, pady=8)
        self.lbl_title = tk.Label(self, text=title.upper(), font=('Arial', 8, 'bold'), fg='#666666', bg=bg_color)
        self.lbl_title.pack(anchor='w')
        self.lbl_value = tk.Label(self, text=value, font=('Arial', 18, 'bold'), fg=text_color, bg=bg_color)
        self.lbl_value.pack(anchor='w', pady=(2, 0))
        self.lbl_subtext = tk.Label(self, text=subtext, font=('Arial', 8), fg='#555555', bg=bg_color)
        self.lbl_subtext.pack(anchor='w')

    def update_card(self, value, subtext=None, text_color=None, border_color=None):
        self.lbl_value.config(text=value)
        if text_color:
            self.lbl_value.config(fg=text_color)
        if border_color:
            self.config(highlightbackground=border_color)
        if subtext is not None:
            self.lbl_subtext.config(text=subtext)


class PDPBConverterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Aplikasi Rekapitulasi & Dashboard PDPB Bawaslu Tojo Una-Una")
        self.root.geometry("1220x820")
        self.root.minsize(1050, 700)

        # Matplotlib Styling untuk tema visual modern
        plt.style.use('fast')
        plt.rcParams['font.sans-serif'] = 'Arial'
        plt.rcParams['font.family'] = 'sans-serif'
        plt.rcParams['font.size'] = 8

        # Style
        self.style = ttk.Style()
        try:
            self.style.theme_use('clam')
        except Exception:
            pass

        self.style.configure('TNotebook.Tab', font=('Arial', 10, 'bold'), padding=[12, 6])
        self.style.configure('Header.TLabel', font=('Arial', 14, 'bold'), foreground='#1F497D')
        self.style.configure('SubHeader.TLabel', font=('Arial', 9, 'italic'), foreground='#555555')
        self.style.configure('Primary.TButton', font=('Arial', 10, 'bold'), foreground='#FFFFFF', background='#1F497D')

        # Data State
        self.current_file = ""
        self.parsed_metadata = {}
        self.extracted_data = {}
        self.pemilih_awal_dict = {kec: val for kec, val in DEFAULT_KECAMATAN}
        self.summary_stats = {}
        self.canvas_dashboard = None

        # State Data Revisi / Koreksi Pasca-Pleno
        self.raw_extracted_data = None
        self.raw_pemilih_awal_dict = None
        self.correction_history = []
        self.is_data_revised = False

        # Data State untuk Komparasi & Prediksi Timeline Multi-Periode
        self.timeline_datasets = []
        self.active_timeline_slice = []
        self.current_time_start_idx = 0
        self.current_time_end_idx = 0
        base_item = synthesize_baseline_summary(self.pemilih_awal_dict, label="Baseline TW II (Juni 2026)")
        self.timeline_datasets.append(base_item)

        self.comp_base_data = None
        self.comp_target_data = None
        self.fig_comp = None
        self.canvas_comp = None

        # Mode Operasional Pengawasan (Non-Tahapan vs Tahapan Pemilu/Pilkada)
        self.is_non_tahapan = True

        self.setup_ui()

        # Inisialisasi awal repositori timeline dan pemindaian folder otomatis
        try:
            self.refresh_timeline_ui()
            self.scan_folder_for_sidalih(notify=False)
            if len(self.timeline_datasets) >= 2:
                self.run_comparison_analysis()
        except Exception as e_init:
            print(f"Inisialisasi timeline repo: {e_init}")

    def is_non_tahapan_mode(self):
        """Memeriksa apakah saat ini berada dalam mode pengawasan Non-Tahapan (tanpa Panwaslu ad-hoc)."""
        combo = getattr(self, 'combo_mode_tahapan', None)
        if combo is not None:
            if hasattr(combo, 'currentText') and combo.currentText():
                return "Non-Tahapan" in combo.currentText()
            if hasattr(combo, 'get') and combo.get():
                return "Non-Tahapan" in combo.get()
        return getattr(self, 'is_non_tahapan', True)

    def setup_ui(self):
        # 1. Header Banner
        header_frame = ttk.Frame(self.root, padding="15 8 15 4")
        header_frame.pack(fill=tk.X)

        title_lbl = ttk.Label(header_frame, text="DASHBOARD & ALAT KERJA PENGAWASAN PDPB (FORM A.DPB3)", style='Header.TLabel')
        title_lbl.pack(anchor='w')
        sub_lbl = ttk.Label(header_frame, text="Sistem Otomasi Pengawasan & Visualisasi Data Sidalih KPU | Bawaslu Kabupaten Tojo Una-Una", style='SubHeader.TLabel')
        sub_lbl.pack(anchor='w')

        ttk.Separator(self.root, orient='horizontal').pack(fill=tk.X, pady=4)

        # 2. Control / Input Box
        ctrl_frame = ttk.LabelFrame(self.root, text="  1. Sumber File Sidalih & Periode Pengawasan  ", padding="10 8")
        ctrl_frame.pack(fill=tk.X, padx=15, pady=4)

        # Baris 1: File Chooser
        f_row = ttk.Frame(ctrl_frame)
        f_row.pack(fill=tk.X, pady=2)

        ttk.Label(f_row, text="File Sidalih / Snapshot (.mhtml / .pdpb):", width=32, font=('Arial', 9, 'bold')).pack(side=tk.LEFT)
        self.file_entry = ttk.Entry(f_row, font=('Arial', 9))
        self.file_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        btn_browse = ttk.Button(f_row, text="Pilih File...", command=self.browse_sidalih_file)
        btn_browse.pack(side=tk.LEFT)

        # Baris 2: Periode, Baseline & Koreksi Pasca-Pleno
        p_row = ttk.Frame(ctrl_frame)
        p_row.pack(fill=tk.X, pady=(4, 2))

        ttk.Label(p_row, text="Periode Penetapan Form A:", width=32, font=('Arial', 9)).pack(side=tk.LEFT)
        self.periode_entry = ttk.Entry(p_row, font=('Arial', 9))
        self.periode_entry.insert(0, "Triwulan III Tahun 2026 (Bulan September 2026)")
        self.periode_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        btn_edit_baseline = ttk.Button(p_row, text="Atur Pemilih Awal...", command=self.open_baseline_editor)
        btn_edit_baseline.pack(side=tk.LEFT, padx=(0, 4))

        btn_koreksi = ttk.Button(p_row, text="✏️ Koreksi Pasca-Pleno...", command=self.open_koreksi_editor)
        btn_koreksi.pack(side=tk.LEFT, padx=4)

        btn_snapshot = ttk.Button(p_row, text="💾 Simpan Snapshot (.pdpb)...", command=self.save_revision_snapshot)
        btn_snapshot.pack(side=tk.LEFT, padx=4)

        # 3. Bottom Action Bar (Packed FIRST with side=BOTTOM so it is NEVER squished by the tabs/canvas!)
        bottom_frame = tk.Frame(self.root, bg='#EAEFF5', padx=15, pady=8, highlightbackground='#CCD6E0', highlightthickness=1)
        bottom_frame.pack(side=tk.BOTTOM, fill=tk.X)

        self.status_lbl = tk.Label(bottom_frame, text="Silakan pilih file Sidalih (.mhtml / .html) untuk memulai.", font=('Arial', 9), bg='#EAEFF5', fg='#333333')
        self.status_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.auto_open_var = tk.BooleanVar(value=True)
        chk_open = ttk.Checkbutton(bottom_frame, text="Buka file Excel otomatis setelah disimpan", variable=self.auto_open_var)
        chk_open.pack(side=tk.RIGHT, padx=15)

        self.btn_export = tk.Button(
            bottom_frame,
            text="  💾  Ekspor Semua Data ke Excel (.xlsx)  ",
            command=self.export_to_excel,
            font=('Arial', 10, 'bold'),
            bg='#D0D0D0',
            fg='#777777',
            activebackground='#0D6535',
            activeforeground='#FFFFFF',
            disabledforeground='#888888',
            relief=tk.RAISED,
            bd=2,
            padx=16,
            pady=7,
            cursor='hand2'
        )
        self.btn_export.pack(side=tk.RIGHT)
        self.btn_export.config(state=tk.DISABLED)

        # 4. Main Display Tabs (Packed AFTER bottom_frame so it expands into remaining area)
        notebook_frame = ttk.Frame(self.root, padding="15 4 15 4")
        notebook_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.notebook = ttk.Notebook(notebook_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # Tab 1: Dashboard Visual & Statistik
        self.tab_dash = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_dash, text="📊 Dashboard Visual & Statistik")
        self.setup_tab_dashboard()

        # Tab 2: Form A Preview
        self.tab_forma = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_forma, text="📑 Form A.DPB3 (Rekap Bawaslu)")
        self.setup_tab_forma()

        # Tab 3: Data TMS Sidalih
        self.tab_tms = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_tms, text="🚫 Data Pemilih Tersaring (TMS)")
        self.setup_tab_tms()

        # Tab 4: Data Disabilitas
        self.tab_disabilitas = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_disabilitas, text="♿ Data Pemilih Disabilitas")
        self.setup_tab_disabilitas()

        # Tab 5: Data Baru & Ubah
        self.tab_baru = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_baru, text="🔄 Pemilih Baru & Ubah Data")
        self.setup_tab_baru()

        # Tab 6: Narasi Saran Perbaikan
        self.tab_narasi = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_narasi, text="📝 Narasi Saran Perbaikan")
        self.setup_tab_narasi()

        # Tab 7: Laporan Analisis Eksekutif
        self.tab_laporan = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_laporan, text="🏛️ Laporan Analisis Eksekutif")
        self.setup_tab_laporan()

        # Tab 8: Komparasi & Analisis Prediktif
        self.tab_komparasi = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_komparasi, text="📈 Komparasi & Prediksi")
        self.setup_tab_komparasi()

    def setup_tab_dashboard(self):
        """Menyiapkan area visualisasi dengan Kartu Metrik dan Chart Canvas."""
        f = self.tab_dash

        # Top Control / Toolbar Frame (Slicer & View Mode)
        toolbar_frame = tk.Frame(f, bg='#EAEFF5', padx=8, pady=5, highlightbackground='#CCD6E0', highlightthickness=1)
        toolbar_frame.pack(fill=tk.X, pady=(0, 6))

        # Slicer Wilayah
        lbl_slicer = tk.Label(toolbar_frame, text="📍 Filter Wilayah (Slicer):", font=('Arial', 9, 'bold'), bg='#EAEFF5', fg='#1F497D')
        lbl_slicer.pack(side=tk.LEFT, padx=(2, 6))

        self.combo_slicer = ttk.Combobox(toolbar_frame, state="readonly", width=27, font=('Arial', 9, 'bold'))
        self.combo_slicer['values'] = ['SEMUA KECAMATAN (KABUPATEN)'] + [k for k, _ in DEFAULT_KECAMATAN]
        self.combo_slicer.current(0)
        self.combo_slicer.bind('<<ComboboxSelected>>', lambda e: self.update_dashboard_view())
        self.combo_slicer.pack(side=tk.LEFT, padx=(0, 16))

        # View Mode
        lbl_view = tk.Label(toolbar_frame, text="📊 Sudut Pandang Analisis:", font=('Arial', 9, 'bold'), bg='#EAEFF5', fg='#1F497D')
        lbl_view.pack(side=tk.LEFT, padx=(0, 6))

        self.combo_view = ttk.Combobox(toolbar_frame, state="readonly", width=34, font=('Arial', 9))
        self.combo_view['values'] = [
            '1. Audit Selisih & Mutasi Pemilih',
            '2. Disabilitas & Kepadatan TPS',
            '3. Pemutakhiran Data & Demografi',
            '4. Tren Pertumbuhan & Proyeksi Prediktif',
            '5. Peringkat Volatilitas & Dinamika Wilayah'
        ]
        self.combo_view.current(0)
        self.combo_view.bind('<<ComboboxSelected>>', lambda e: self.on_dashboard_view_changed())
        self.combo_view.pack(side=tk.LEFT, padx=(0, 8))

        # Kontrol Rentang Timeline untuk Dashboard View 4 & 5
        self.frame_dash_timeline = tk.Frame(toolbar_frame, bg='#EAEFF5')
        lbl_dash_time = tk.Label(self.frame_dash_timeline, text="📅 Timeline:", font=('Arial', 9, 'bold'), bg='#EAEFF5', fg='#1F497D')
        lbl_dash_time.pack(side=tk.LEFT, padx=(4, 2))

        self.combo_dash_time_start = ttk.Combobox(self.frame_dash_timeline, state="readonly", width=20, font=('Arial', 8))
        self.combo_dash_time_start.pack(side=tk.LEFT, padx=2)
        self.combo_dash_time_start.bind('<<ComboboxSelected>>', lambda e: self.on_dash_timeline_changed())

        lbl_dash_sd = tk.Label(self.frame_dash_timeline, text="s/d", font=('Arial', 8, 'bold'), bg='#EAEFF5', fg='#555555')
        lbl_dash_sd.pack(side=tk.LEFT, padx=2)

        self.combo_dash_time_end = ttk.Combobox(self.frame_dash_timeline, state="readonly", width=20, font=('Arial', 8))
        self.combo_dash_time_end.pack(side=tk.LEFT, padx=2)
        self.combo_dash_time_end.bind('<<ComboboxSelected>>', lambda e: self.on_dash_timeline_changed())

        # Action Buttons
        btn_export_png = ttk.Button(toolbar_frame, text="📷 Simpan Gambar (.png)", command=self.export_dashboard_png)
        btn_export_png.pack(side=tk.RIGHT, padx=(4, 2))

        btn_reset = ttk.Button(toolbar_frame, text="🔄 Reset Filter", command=self.reset_dashboard_filters)
        btn_reset.pack(side=tk.RIGHT, padx=4)

        # 6 Modern KPI Cards Container
        cards_frame = tk.Frame(f, bg='#F4F6F9', pady=2)
        cards_frame.pack(fill=tk.X, pady=(0, 6))

        self.kpi_aktif = ModernKPICard(cards_frame, "Total Pemilih Aktif", "0", "Lk: 0 | Pr: 0 (TPS)", bg_color="#FFFFFF", border_color="#1F497D", text_color="#1F497D")
        self.kpi_aktif.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        self.kpi_baru = ModernKPICard(cards_frame, "Pemilih Baru", "0", "Lk: 0 | Pr: 0", bg_color="#FFFFFF", border_color="#2E7D32", text_color="#2E7D32")
        self.kpi_baru.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        self.kpi_tms = ModernKPICard(cards_frame, "Pemilih Tersaring (TMS)", "0", "Pindah / Mati / Ganda", bg_color="#FFFFFF", border_color="#C62828", text_color="#C62828")
        self.kpi_tms.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        self.kpi_disabilitas = ModernKPICard(cards_frame, "Pemilih Disabilitas", "0", "6 Ragam Disabilitas", bg_color="#FFFFFF", border_color="#E65100", text_color="#E65100")
        self.kpi_disabilitas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        self.kpi_ubah = ModernKPICard(cards_frame, "Pemilih Ubah Data", "0", "Lk: 0 | Pr: 0", bg_color="#FFFFFF", border_color="#6A1B9A", text_color="#6A1B9A")
        self.kpi_ubah.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        self.kpi_audit = ModernKPICard(cards_frame, "Status Audit Bawaslu", "Klop", "Selisih vs BA TW2", bg_color="#FFFFFF", border_color="#303F9F", text_color="#303F9F")
        self.kpi_audit.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        # Panel Penjelasan Instrumen & Verdict (Khusus Tampilan 5: Peringkat Volatilitas)
        self.frame_volatility_verdict = tk.Frame(f, bg='#EBF2FA', padx=8, pady=6, highlightbackground='#BCD0E8', highlightthickness=1)

        f_instru = tk.Frame(self.frame_volatility_verdict, bg='#FFFFFF', padx=8, pady=6, highlightbackground='#CBD5E1', highlightthickness=1)
        f_instru.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 4))

        lbl_instru_hdr = tk.Label(f_instru, text="📐 INSTRUMEN PENGUKURAN & DEFINISI KUADRAN", font=('Arial', 8, 'bold'), fg='#0F2C59', bg='#FFFFFF')
        lbl_instru_hdr.pack(anchor='w')

        lbl_instru_f1 = tk.Label(f_instru, text="• Gross Churn Rate (%): (Baru + TMS) / Pemilih Aktif × 100% (Perputaran kotor riil)", font=('Arial', 8), fg='#1E293B', bg='#FFFFFF')
        lbl_instru_f1.pack(anchor='w')
        lbl_instru_f2 = tk.Label(f_instru, text="• Indeks Aktivitas (%): (Baru + TMS + Ubah Data) / Pemilih Aktif × 100% (Beban pemutakhiran total)", font=('Arial', 8), fg='#1E293B', bg='#FFFFFF')
        lbl_instru_f2.pack(anchor='w')
        lbl_instru_f3 = tk.Label(f_instru, text="• 4 Kuadran: Q1 (Ekspansif Dinamis), Q2 (Pembersihan Agresif), Q3 (Erosi Pasif), Q4 (Konsolidasi Stabil)", font=('Arial', 8), fg='#1E293B', bg='#FFFFFF')
        lbl_instru_f3.pack(anchor='w')

        btn_modal_guide = ttk.Button(f_instru, text="ℹ️ Panduan Lengkap Instrumen & Dasar Hukum...", command=self.show_volatility_guidance_modal)
        btn_modal_guide.pack(anchor='w', pady=(3, 0))

        f_verdict = tk.Frame(self.frame_volatility_verdict, bg='#FFFFFF', padx=8, pady=6, highlightbackground='#CBD5E1', highlightthickness=1)
        f_verdict.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 0))

        lbl_verdict_hdr = tk.Label(f_verdict, text="⚖️ VERDICT & ARAHAN OPERASIONAL PENGAWASAN BAWASLU", font=('Arial', 8, 'bold'), fg='#C62828', bg='#FFFFFF')
        lbl_verdict_hdr.pack(anchor='w')

        self.lbl_verdict_headline = tk.Label(f_verdict, text="STATUS: Memuat penilaian wilayah...", font=('Arial', 8, 'bold'), fg='#0F2C59', bg='#FFFFFF')
        self.lbl_verdict_headline.pack(anchor='w', pady=(1, 2))

        self.lbl_verdict_body = tk.Label(f_verdict, text="Pilih wilayah pada filter untuk menampilkan kesimpulan dan rekomendasi audit.", font=('Arial', 8), fg='#334155', bg='#FFFFFF', justify=tk.LEFT, wraplength=460)
        self.lbl_verdict_body.pack(anchor='w')

        # Matplotlib Charts Canvas Container (Scrollable Frame)
        chart_container = ttk.Frame(f)
        chart_container.pack(fill=tk.BOTH, expand=True)
        self.chart_container = chart_container

        self.fig, self.axes = plt.subplots(2, 2, figsize=(11.0, 4.8), dpi=95)
        self.fig.patch.set_facecolor('#F8F9FA')
        self.fig.subplots_adjust(left=0.06, right=0.97, top=0.92, bottom=0.09, wspace=0.28, hspace=0.38)

        self.canvas_dashboard = FigureCanvasTkAgg(self.fig, master=chart_container)
        self.canvas_widget = self.canvas_dashboard.get_tk_widget()
        self.canvas_widget.pack(fill=tk.BOTH, expand=True)

    def setup_tab_forma(self):
        f = self.tab_forma

        # Toolbar Form A
        tb_forma = ttk.Frame(f, padding="6 6")
        tb_forma.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(tb_forma, text="Tabel Rekonsiliasi Form A vs Sidalih KPU", font=('Arial', 9, 'bold')).pack(side=tk.LEFT, padx=(4, 15))

        btn_koreksi_fa = ttk.Button(tb_forma, text="✏️ Koreksi Pasca-Pleno...", command=self.open_koreksi_editor)
        btn_koreksi_fa.pack(side=tk.LEFT, padx=3)

        btn_snapshot_fa = ttk.Button(tb_forma, text="💾 Simpan Snapshot (.pdpb)...", command=self.save_revision_snapshot)
        btn_snapshot_fa.pack(side=tk.LEFT, padx=3)

        btn_reset_fa = ttk.Button(tb_forma, text="🔄 Reset ke Data Asli Sidalih", command=self.reset_to_raw_data)
        btn_reset_fa.pack(side=tk.LEFT, padx=3)

        lbl_hint = ttk.Label(tb_forma, text="*Klik ganda baris kecamatan untuk mengoreksi angka", font=('Arial', 8, 'italic'), foreground='#555555')
        lbl_hint.pack(side=tk.RIGHT, padx=4)

        tree_container = ttk.Frame(f)
        tree_container.pack(fill=tk.BOTH, expand=True)

        cols = ('No', 'Kecamatan', 'Pemilih Awal', 'Meninggal', 'Ganda', 'Pindah', 'Total TMS', 'Pemilih Baru', 'Hasil Form A', 'KPU Aktif', 'Selisih', 'Status')
        self.tree_forma = ttk.Treeview(tree_container, columns=cols, show='headings', height=14)

        col_widths = {
            'No': 45, 'Kecamatan': 140, 'Pemilih Awal': 95, 'Meninggal': 70, 'Ganda': 60,
            'Pindah': 75, 'Total TMS': 80, 'Pemilih Baru': 90, 'Hasil Form A': 100,
            'KPU Aktif': 95, 'Selisih': 65, 'Status': 85
        }

        for c in cols:
            self.tree_forma.heading(c, text=c)
            self.tree_forma.column(c, width=col_widths.get(c, 80), anchor='center' if c in ('No', 'Selisih', 'Status') else ('w' if c == 'Kecamatan' else 'e'))

        sb = ttk.Scrollbar(tree_container, orient='vertical', command=self.tree_forma.yview)
        self.tree_forma.configure(yscrollcommand=sb.set)

        self.tree_forma.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree_forma.tag_configure('match', background='#EAF7EA')
        self.tree_forma.tag_configure('diff', background='#FDEAEA', foreground='#A80000')
        self.tree_forma.tag_configure('total', font=('Arial', 9, 'bold'), background='#E8E8E8')

        def on_forma_double_click(event):
            selected = self.tree_forma.selection()
            if selected:
                item = self.tree_forma.item(selected[0])
                vals = item.get('values', [])
                if len(vals) >= 2 and vals[1] != 'JUMLAH TOTAL':
                    kec_name = vals[1]
                    self.open_koreksi_editor(default_kec=kec_name)

        self.tree_forma.bind('<Double-1>', on_forma_double_click)

    def setup_tab_tms(self):
        f = self.tab_tms
        cols = ('Wilayah', 'Meninggal', 'Ganda', 'Di bawah Umur', 'Pindah Domisili', 'WNA', 'TNI', 'Polri', 'TPS Tdk Sesuai', 'Total TMS')
        self.tree_kpu_tms = ttk.Treeview(f, columns=cols, show='headings', height=14)
        for c in cols:
            self.tree_kpu_tms.heading(c, text=c)
            self.tree_kpu_tms.column(c, width=105, anchor='w' if c == 'Wilayah' else 'e')

        sb = ttk.Scrollbar(f, orient='vertical', command=self.tree_kpu_tms.yview)
        self.tree_kpu_tms.configure(yscrollcommand=sb.set)
        self.tree_kpu_tms.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kpu_tms.tag_configure('total', font=('Arial', 9, 'bold'), background='#E8E8E8')

    def setup_tab_disabilitas(self):
        f = self.tab_disabilitas
        cols = ('Wilayah', 'Fisik', 'Intelektual', 'Mental', 'Sensorik Wicara', 'Sensorik Rungu', 'Sensorik Netra', 'Total Disabilitas')
        self.tree_kpu_disabilitas = ttk.Treeview(f, columns=cols, show='headings', height=14)
        for c in cols:
            self.tree_kpu_disabilitas.heading(c, text=c)
            self.tree_kpu_disabilitas.column(c, width=125, anchor='w' if c == 'Wilayah' else 'e')

        sb = ttk.Scrollbar(f, orient='vertical', command=self.tree_kpu_disabilitas.yview)
        self.tree_kpu_disabilitas.configure(yscrollcommand=sb.set)
        self.tree_kpu_disabilitas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kpu_disabilitas.tag_configure('total', font=('Arial', 9, 'bold'), background='#E8E8E8')

    def setup_tab_baru(self):
        f = self.tab_baru
        cols = ('Wilayah', 'Baru Laki-Laki', 'Baru Perempuan', 'Total Pemilih Baru', 'Ubah Laki-Laki', 'Ubah Perempuan', 'Total Ubah Data')
        self.tree_kpu_baru = ttk.Treeview(f, columns=cols, show='headings', height=14)
        for c in cols:
            self.tree_kpu_baru.heading(c, text=c)
            self.tree_kpu_baru.column(c, width=135, anchor='w' if c == 'Wilayah' else 'e')

        sb = ttk.Scrollbar(f, orient='vertical', command=self.tree_kpu_baru.yview)
        self.tree_kpu_baru.configure(yscrollcommand=sb.set)
        self.tree_kpu_baru.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kpu_baru.tag_configure('total', font=('Arial', 9, 'bold'), background='#E8E8E8')

    def setup_tab_narasi(self):
        f = self.tab_narasi
        top_f = ttk.Frame(f)
        top_f.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(top_f, text="Draf Saran Perbaikan / Catatan Pengawasan Bawaslu (Dapat Disalin):", font=('Arial', 9, 'bold')).pack(side=tk.LEFT)
        btn_copy = ttk.Button(top_f, text="📋 Salin ke Clipboard", command=self.copy_narasi)
        btn_copy.pack(side=tk.RIGHT)

        self.txt_narasi = tk.Text(f, wrap='word', font=('Consolas', 10), padx=8, pady=8)
        sb = ttk.Scrollbar(f, orient='vertical', command=self.txt_narasi.yview)
        self.txt_narasi.configure(yscrollcommand=sb.set)

        self.txt_narasi.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

    def setup_tab_laporan(self):
        f = self.tab_laporan
        top_f = ttk.Frame(f)
        top_f.pack(fill=tk.X, pady=(0, 6))

        title_lbl = ttk.Label(
            top_f,
            text="🏛️ LAPORAN ANALISIS EKSEKUTIF PENGAWASAN DATA PEMILIH (PDPB)",
            font=('Arial', 9, 'bold'),
            foreground='#1F497D'
        )
        title_lbl.pack(side=tk.LEFT)

        btn_docx = ttk.Button(top_f, text="📄 Ekspor Word (.docx)", command=self.export_laporan_docx)
        btn_docx.pack(side=tk.RIGHT, padx=(4, 0))

        btn_pdf = ttk.Button(top_f, text="📑 Ekspor PDF Eksekutif (+Diagram)", command=self.export_laporan_pdf)
        btn_pdf.pack(side=tk.RIGHT, padx=4)

        btn_export = ttk.Button(top_f, text="💾 Simpan Teks (.txt)", command=self.export_laporan_eksekutif)
        btn_export.pack(side=tk.RIGHT, padx=4)

        btn_copy = ttk.Button(top_f, text="📋 Salin Teks", command=self.copy_laporan_eksekutif)
        btn_copy.pack(side=tk.RIGHT, padx=4)

        # Baris Opsi Konteks Pengawasan (Non-Tahapan vs Tahapan Pemilihan)
        cfg_f = tk.Frame(f, bg='#EAEFF5', padx=8, pady=5, highlightbackground='#CCD6E0', highlightthickness=1)
        cfg_f.pack(fill=tk.X, pady=(0, 6))

        lbl_mode = tk.Label(cfg_f, text="⚙️ Konteks Pengawasan:", font=('Arial', 9, 'bold'), bg='#EAEFF5', fg='#1F497D')
        lbl_mode.pack(side=tk.LEFT, padx=(2, 6))

        self.combo_mode_tahapan = ttk.Combobox(cfg_f, state="readonly", width=44, font=('Arial', 9, 'bold'))
        self.combo_mode_tahapan['values'] = [
            "Non-Tahapan (Pemutakhiran Berkelanjutan / Bawaslu Kab)",
            "Tahapan Pemilihan (Melibatkan Panwaslu Kecamatan)"
        ]
        self.combo_mode_tahapan.current(0)
        self.combo_mode_tahapan.bind('<<ComboboxSelected>>', lambda e: self.generate_laporan_eksekutif())
        self.combo_mode_tahapan.pack(side=tk.LEFT, padx=(0, 8))

        lbl_desc_mode = tk.Label(
            cfg_f,
            text="*Mode Non-Tahapan meniadakan narasi Panwaslu ad-hoc dan memusatkan uji petik pada Bawaslu Kab.",
            font=('Arial', 8, 'italic'),
            bg='#EAEFF5',
            fg='#475569'
        )
        lbl_desc_mode.pack(side=tk.LEFT, padx=2)

        btn_refresh_lap = ttk.Button(cfg_f, text="🔄 Perbarui Teks", command=self.generate_laporan_eksekutif)
        btn_refresh_lap.pack(side=tk.RIGHT, padx=2)

        txt_frame = ttk.Frame(f)
        txt_frame.pack(fill=tk.BOTH, expand=True)

        self.txt_laporan = tk.Text(
            txt_frame,
            wrap='word',
            font=('Consolas', 9),
            padx=12,
            pady=12,
            bg='#FCFCFD',
            fg='#1A1A1A',
            relief=tk.SOLID,
            bd=1
        )
        sb = ttk.Scrollbar(txt_frame, orient='vertical', command=self.txt_laporan.yview)
        self.txt_laporan.configure(yscrollcommand=sb.set)

        self.txt_laporan.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.txt_laporan.insert(tk.END, "Silakan pilih dan muat file Sidalih (.mhtml / .html) terlebih dahulu untuk menghasilkan Laporan Analisis Eksekutif otomatis.")

    def setup_tab_komparasi(self):
        f = self.tab_komparasi

        # 1. Pustaka Berkas & Timeline Multi-Periode (Deret Waktu Berkelanjutan)
        ctrl_frame = ttk.LabelFrame(f, text="  1. Pustaka Berkas & Timeline Multi-Periode (Deret Waktu Berkelanjutan)  ", padding="8 6")
        ctrl_frame.pack(fill=tk.X, pady=(0, 6))

        # Baris Tombol Aksi Pustaka
        repo_btn_frame = ttk.Frame(ctrl_frame)
        repo_btn_frame.pack(fill=tk.X, pady=(0, 4))

        ttk.Button(repo_btn_frame, text="➕ Tambah Berkas Periode...", command=self.add_timeline_files_dialog).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(repo_btn_frame, text="📁 Pindai Folder Sidalih", command=lambda: self.scan_folder_for_sidalih(notify=True)).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(repo_btn_frame, text="📑 Muat Ulang Baseline BA", command=self.ensure_baseline_in_timeline).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(repo_btn_frame, text="🗑️ Hapus Periode Terpilih", command=self.remove_selected_timeline_item).pack(side=tk.LEFT, padx=(0, 8))

        lbl_repo_info = ttk.Label(repo_btn_frame, text="*Urutan kronologis diselaraskan secara otomatis oleh sistem", font=('Arial', 8, 'italic'), foreground='#555555')
        lbl_repo_info.pack(side=tk.RIGHT, padx=4)

        # Tabel Ringkasan Timeline Repository
        repo_tree_frame = ttk.Frame(ctrl_frame)
        repo_tree_frame.pack(fill=tk.X, pady=(0, 4))

        repo_cols = ('No', 'Label Periode', 'Total Pemilih', 'Pemilih Baru', 'Pemilih TMS', 'Disabilitas', 'TPS', 'Nama Berkas')
        self.tree_timeline_repo = ttk.Treeview(repo_tree_frame, columns=repo_cols, show='headings', height=3)
        repo_widths = {'No': 35, 'Label Periode': 210, 'Total Pemilih': 95, 'Pemilih Baru': 85, 'Pemilih TMS': 85, 'Disabilitas': 85, 'TPS': 50, 'Nama Berkas': 220}
        for c in repo_cols:
            self.tree_timeline_repo.heading(c, text=c)
            self.tree_timeline_repo.column(c, width=repo_widths.get(c, 80), anchor='center' if c in ('No', 'TPS') else ('w' if c in ('Label Periode', 'Nama Berkas') else 'e'))

        sb_repo_y = ttk.Scrollbar(repo_tree_frame, orient='vertical', command=self.tree_timeline_repo.yview)
        self.tree_timeline_repo.configure(yscrollcommand=sb_repo_y.set)
        self.tree_timeline_repo.pack(side=tk.LEFT, fill=tk.X, expand=True)
        sb_repo_y.pack(side=tk.RIGHT, fill=tk.Y)

        # Baris Rentang Analisis & Eksekusi
        range_frame = ttk.Frame(ctrl_frame)
        range_frame.pack(fill=tk.X, pady=(4, 0))

        ttk.Label(range_frame, text="📅 Rentang Analisis:", font=('Arial', 9, 'bold'), foreground='#1F497D').pack(side=tk.LEFT, padx=(0, 6))

        ttk.Label(range_frame, text="Mulai Periode:", font=('Arial', 9)).pack(side=tk.LEFT, padx=(0, 3))
        self.combo_comp_time_start = ttk.Combobox(range_frame, state="readonly", width=24, font=('Arial', 9))
        self.combo_comp_time_start.pack(side=tk.LEFT, padx=(0, 10))
        self.combo_comp_time_start.bind('<<ComboboxSelected>>', lambda e: self.on_comp_timeline_changed())

        ttk.Label(range_frame, text="Sampai Periode:", font=('Arial', 9)).pack(side=tk.LEFT, padx=(0, 3))
        self.combo_comp_time_end = ttk.Combobox(range_frame, state="readonly", width=24, font=('Arial', 9))
        self.combo_comp_time_end.pack(side=tk.LEFT, padx=(0, 10))
        self.combo_comp_time_end.bind('<<ComboboxSelected>>', lambda e: self.on_comp_timeline_changed())

        ttk.Label(range_frame, text="Pilihan Cepat:", font=('Arial', 9)).pack(side=tk.LEFT, padx=(0, 3))
        self.combo_comp_preset = ttk.Combobox(range_frame, state="readonly", width=18, font=('Arial', 9))
        self.combo_comp_preset['values'] = ['Semua Periode', '2 Periode Terakhir', 'Baseline vs Terkini']
        self.combo_comp_preset.current(0)
        self.combo_comp_preset.bind('<<ComboboxSelected>>', lambda e: self.on_timeline_preset_changed())
        self.combo_comp_preset.pack(side=tk.LEFT, padx=(0, 10))

        btn_run = tk.Button(
            range_frame,
            text="  ⚡  Jalankan Analisis Timeline & Prediktif  ",
            command=self.run_comparison_analysis,
            font=('Arial', 9, 'bold'),
            bg='#1F497D',
            fg='#FFFFFF',
            activebackground='#0D3158',
            activeforeground='#FFFFFF',
            relief=tk.RAISED,
            bd=2,
            padx=14,
            pady=3,
            cursor='hand2'
        )
        btn_run.pack(side=tk.RIGHT)

        # Entri dummy untuk kompatibilitas ke belakang jika ada pemanggilan lama
        self.entry_comp_base = ttk.Entry(ctrl_frame)
        self.entry_comp_target = ttk.Entry(ctrl_frame)

        # 2. Enam Kartu Metrik Delta & Proyeksi
        self.cards_comp_frame = tk.Frame(f, bg='#F4F6F9', pady=2)
        self.cards_comp_frame.pack(fill=tk.X, pady=(0, 6))

        self.kpi_c_aktif = ModernKPICard(self.cards_comp_frame, "Pertumbuhan Bersih", "0", "TW Awal → TW Lanjutan", bg_color="#FFFFFF", border_color="#1F497D", text_color="#1F497D")
        self.kpi_c_aktif.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        self.kpi_c_rate = ModernKPICard(self.cards_comp_frame, "Laju Kuartalan", "0.00%", "Pertumbuhan per Kuartal", bg_color="#FFFFFF", border_color="#0288D1", text_color="#0288D1")
        self.kpi_c_rate.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        self.kpi_c_baru = ModernKPICard(self.cards_comp_frame, "Pemilih Baru", "0", "Penambahan Periode", bg_color="#FFFFFF", border_color="#2E7D32", text_color="#2E7D32")
        self.kpi_c_baru.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        self.kpi_c_tms = ModernKPICard(self.cards_comp_frame, "Pemilih TMS", "0", "Pengurangan Periode", bg_color="#FFFFFF", border_color="#C62828", text_color="#C62828")
        self.kpi_c_tms.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        self.kpi_c_proj = ModernKPICard(self.cards_comp_frame, "Proyeksi Kuartal (T+1)", "0", "Skenario Realistis", bg_color="#FFFFFF", border_color="#6A1B9A", text_color="#6A1B9A")
        self.kpi_c_proj.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        self.kpi_c_tps = ModernKPICard(self.cards_comp_frame, "Titik Kritis TPS", "Aman", "Ambang >500 Pemilih", bg_color="#FFFFFF", border_color="#E65100", text_color="#E65100")
        self.kpi_c_tps.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        # 3. Inner Notebook (Tabel Komparasi, Grafik Proyeksi, Laporan Intelijen)
        self.inner_comp_notebook = ttk.Notebook(f)
        self.inner_comp_notebook.pack(fill=tk.BOTH, expand=True)

        # Sub-tab 1: Tabel Komparasi Wilayah
        self.subtab_comp_table = ttk.Frame(self.inner_comp_notebook, padding=4)
        self.inner_comp_notebook.add(self.subtab_comp_table, text="📊 Tabel Komparasi Wilayah & TPS")
        self.setup_subtab_comp_table()

        # Sub-tab 2: Visualisasi Grafik & Proyeksi Tren
        self.subtab_comp_chart = ttk.Frame(self.inner_comp_notebook, padding=4)
        self.inner_comp_notebook.add(self.subtab_comp_chart, text="🔮 Grafik Komparasi & Proyeksi Tren")
        self.setup_subtab_comp_chart()

        # Sub-tab 3: Peringkat Volatilitas & Dinamika Wilayah
        self.subtab_comp_volatility = ttk.Frame(self.inner_comp_notebook, padding=4)
        self.inner_comp_notebook.add(self.subtab_comp_volatility, text="⚡ Peringkat Volatilitas Wilayah")
        self.setup_subtab_comp_volatility()

        # Sub-tab 4: Laporan Intelijen & Rekomendasi
        self.subtab_comp_narrative = ttk.Frame(self.inner_comp_notebook, padding=4)
        self.inner_comp_notebook.add(self.subtab_comp_narrative, text="📋 Laporan Intelijen & Rekomendasi")
        self.setup_subtab_comp_narrative()

    def setup_subtab_comp_table(self):
        f = self.subtab_comp_table
        cols = (
            'Kecamatan', 'Aktif Basis', 'Aktif Lanjutan', 'Perubahan (±)', 'Laju (%)',
            'Baru Basis', 'Baru Lanjutan', 'TMS Basis', 'TMS Lanjutan',
            'Disabilitas Basis', 'Disabilitas Lanjutan', 'TPS', 'Rata2 TPS Basis', 'Rata2 TPS Lanjutan', 'Status'
        )
        self.tree_comp = ttk.Treeview(f, columns=cols, show='headings', height=14)
        col_w = {
            'Kecamatan': 120, 'Aktif Basis': 85, 'Aktif Lanjutan': 90, 'Perubahan (±)': 85, 'Laju (%)': 65,
            'Baru Basis': 75, 'Baru Lanjutan': 80, 'TMS Basis': 75, 'TMS Lanjutan': 80,
            'Disabilitas Basis': 95, 'Disabilitas Lanjutan': 105, 'TPS': 45,
            'Rata2 TPS Basis': 95, 'Rata2 TPS Lanjutan': 105, 'Status': 95
        }
        for c in cols:
            self.tree_comp.heading(c, text=c)
            self.tree_comp.column(c, width=col_w.get(c, 75), anchor='w' if c == 'Kecamatan' else ('center' if c in ('Laju (%)', 'TPS', 'Status') else 'e'))

        sb_y = ttk.Scrollbar(f, orient='vertical', command=self.tree_comp.yview)
        sb_x = ttk.Scrollbar(f, orient='horizontal', command=self.tree_comp.xview)
        self.tree_comp.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)

        self.tree_comp.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        sb_y.pack(side=tk.RIGHT, fill=tk.Y)
        sb_x.pack(side=tk.BOTTOM, fill=tk.X)

        self.tree_comp.tag_configure('growth', background='#EAF7EA')
        self.tree_comp.tag_configure('decline', background='#FFF2F0')
        self.tree_comp.tag_configure('total', font=('Arial', 9, 'bold'), background='#E8E8E8')

    def setup_subtab_comp_chart(self):
        f = self.subtab_comp_chart
        top_bar = ttk.Frame(f)
        top_bar.pack(fill=tk.X, pady=(0, 4))

        ttk.Label(top_bar, text="Grafik Pertumbuhan Antar-Wilayah & Model Proyeksi 3 Skenario Masa Depan", font=('Arial', 9, 'bold'), foreground='#1F497D').pack(side=tk.LEFT)
        ttk.Button(top_bar, text="📷 Simpan Grafik (.png)", command=self.export_comp_chart_png).pack(side=tk.RIGHT)

        chart_frame = ttk.Frame(f)
        chart_frame.pack(fill=tk.BOTH, expand=True)

        self.fig_comp, self.axes_comp = plt.subplots(1, 2, figsize=(11.0, 4.6), dpi=95)
        self.fig_comp.patch.set_facecolor('#F8F9FA')
        self.fig_comp.subplots_adjust(left=0.07, right=0.96, top=0.90, bottom=0.15, wspace=0.28)

        self.canvas_comp = FigureCanvasTkAgg(self.fig_comp, master=chart_frame)
        self.canvas_comp.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def setup_subtab_comp_volatility(self):
        f = self.subtab_comp_volatility
        top_bar = ttk.Frame(f)
        top_bar.pack(fill=tk.X, pady=(0, 4))

        ttk.Label(
            top_bar,
            text="⚡ Pemeringkatan Volatilitas & Tipologi Dinamika Mutasi Pemilih per Kecamatan",
            font=('Arial', 9, 'bold'), foreground='#1F497D'
        ).pack(side=tk.LEFT)

        btn_export_png = ttk.Button(top_bar, text="📷 Simpan Grafik (.png)", command=self.export_volatility_chart_png)
        btn_export_png.pack(side=tk.RIGHT, padx=(4, 0))

        btn_copy = ttk.Button(top_bar, text="📋 Salin Tabel Volatilitas", command=self.copy_volatility_table)
        btn_copy.pack(side=tk.RIGHT, padx=4)

        # Kontainer Utama: Split Kiri (Tabel Peringkat) & Kanan (Grafik Kuadran)
        paned = ttk.PanedWindow(f, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        # Panel Kiri: Tabel Peringkat Volatilitas
        left_frame = ttk.Frame(paned, padding=2)
        paned.add(left_frame, weight=3)

        cols_v = (
            'Rank', 'Kecamatan', 'Pemilih Aktif', 'Pemilih Baru', 'Pemilih TMS', 'Ubah Data',
            'Mutasi Kotor', 'Volatilitas (%)', 'Net Growth (%)', 'Tipologi Kuadran'
        )
        self.tree_volatility = ttk.Treeview(left_frame, columns=cols_v, show='headings', height=14)
        col_w = {
            'Rank': 45, 'Kecamatan': 120, 'Pemilih Aktif': 85, 'Pemilih Baru': 75,
            'Pemilih TMS': 75, 'Ubah Data': 70, 'Mutasi Kotor': 85, 'Volatilitas (%)': 95,
            'Net Growth (%)': 95, 'Tipologi Kuadran': 130
        }
        for c in cols_v:
            self.tree_volatility.heading(c, text=c)
            self.tree_volatility.column(c, width=col_w.get(c, 80), anchor='center' if c in ('Rank', 'Volatilitas (%)', 'Net Growth (%)') else ('w' if c in ('Kecamatan', 'Tipologi Kuadran') else 'e'))

        sb_vy = ttk.Scrollbar(left_frame, orient='vertical', command=self.tree_volatility.yview)
        self.tree_volatility.configure(yscrollcommand=sb_vy.set)
        self.tree_volatility.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb_vy.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree_volatility.tag_configure('high', background='#FFF0F0')
        self.tree_volatility.tag_configure('medium', background='#FFFBEA')
        self.tree_volatility.tag_configure('low', background='#EAF7EA')
        self.tree_volatility.tag_configure('total', font=('Arial', 9, 'bold'), background='#E8E8E8')

        # Panel Kanan: Grafik Matplotlib (Ranking & Kuadran)
        right_frame = ttk.Frame(paned, padding=2)
        paned.add(right_frame, weight=3)

        self.fig_vol, self.axes_vol = plt.subplots(2, 1, figsize=(6.2, 5.0), dpi=95)
        self.fig_vol.patch.set_facecolor('#F8F9FA')
        self.fig_vol.subplots_adjust(left=0.22, right=0.94, top=0.92, bottom=0.12, hspace=0.45)

        self.canvas_vol = FigureCanvasTkAgg(self.fig_vol, master=right_frame)
        self.canvas_vol.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def export_volatility_chart_png(self):
        if not hasattr(self, 'fig_vol') or not self.fig_vol:
            return
        fn = filedialog.asksaveasfilename(
            title="Simpan Grafik Peringkat Volatilitas sebagai Gambar (PNG)",
            defaultextension=".png",
            filetypes=[("PNG Image", "*.png"), ("JPEG Image", "*.jpg;*.jpeg"), ("PDF Document", "*.pdf")],
            initialfile="Grafik_Peringkat_Volatilitas_Pemilih.png"
        )
        if fn:
            try:
                self.fig_vol.savefig(fn, dpi=200, bbox_inches='tight', facecolor=self.fig_vol.get_facecolor())
                messagebox.showinfo("Sukses", f"Grafik volatilitas berhasil disimpan ke:\n{fn}")
            except Exception as e:
                messagebox.showerror("Error", f"Gagal menyimpan gambar:\n{e}")

    def copy_volatility_table(self):
        if not hasattr(self, 'tree_volatility'):
            return
        rows = []
        rows.append("Peringkat\tKecamatan\tPemilih Aktif\tPemilih Baru\tPemilih TMS\tUbah Data\tMutasi Kotor\tVolatilitas (%)\tNet Growth (%)\tTipologi Kuadran")
        for item in self.tree_volatility.get_children():
            vals = self.tree_volatility.item(item, 'values')
            rows.append("\t".join(str(v) for v in vals))
        text = "\n".join(rows)
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        messagebox.showinfo("Sukses", "Tabel pemeringkatan volatilitas berhasil disalin ke Clipboard!")

    def show_volatility_guidance_modal(self):
        """Menampilkan dialog modal panduan lengkap instrumen volatilitas, formula, tipologi kuadran, dan dasar hukum."""
        win = tk.Toplevel(self.root)
        win.title("Panduan Resmi Instrumen Volatilitas & Tipologi Kerawanan Pemilih - Bawaslu Tona")
        win.geometry("820x620")
        win.transient(self.root)
        win.grab_set()

        hdr_frame = tk.Frame(win, bg='#0F2C59', padx=16, pady=12)
        hdr_frame.pack(fill=tk.X)
        tk.Label(hdr_frame, text="PANDUAN INSTRUMEN PENGAWASAN INDEKS VOLATILITAS PEMILIH", font=('Arial', 11, 'bold'), fg='#FFFFFF', bg='#0F2C59').pack(anchor='w')
        tk.Label(hdr_frame, text=f"Badan Pengawas Pemilihan Umum Kabupaten Tojo Una-Una | {DIVISION_NAME}", font=('Arial', 9), fg='#94A3B8', bg='#0F2C59').pack(anchor='w')

        txt_frame = tk.Frame(win, padx=12, pady=10)
        txt_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(txt_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        txt_info = tk.Text(txt_frame, wrap=tk.WORD, font=('Segoe UI', 10), padx=10, pady=10, yscrollcommand=scrollbar.set, bg='#FAFAFA', fg='#1E293B')
        txt_info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=txt_info.yview)

        guidance_content = """1. LATAR BELAKANG & URGENSI INSTRUMEN VOLATILITAS
----------------------------------------------------------------------------------------------------
Dalam pengawasan pemutakhiran data pemilih, indikator konvensional 'Pertumbuhan Bersih' (Net Growth = Baru - TMS) sering kali menyamarkan dinamika nyata di lapangan.
Contoh: Suatu kecamatan dengan +400 pemilih baru dan -398 pemilih TMS memiliki pertumbuhan bersih hanya +2 pemilih (tampak stagnan di permukaan). Padahal, di wilayah tersebut terjadi perputaran kotor (Gross Churn) sebesar 798 mutasi pemilih yang membawa kerawanan data ganda, pemilih di bawah umur, atau kesalahan pencoretan hak pilih.
Oleh karena itu, instrumen Indeks Volatilitas (Gross Churn Rate) digunakan Bawaslu untuk mendeteksi 'gejolak kependudukan terselubung' yang wajib diprioritaskan dalam uji petik faktual.

2. FORMULA MATEMATIS & INSTRUMEN PENGUKURAN
----------------------------------------------------------------------------------------------------
A. Tingkat Volatilitas Mutasi (Gross Churn Rate %):
   Rumus = [(Pemilih Baru + Pemilih TMS) / Total Pemilih Aktif] x 100%
   Fungsi: Mengukur intensitas perputaran kotor pemilih terhadap total pemilih aktif di wilayah tersebut.

B. Indeks Aktivitas Pemutakhiran (%):
   Rumus = [(Pemilih Baru + Pemilih TMS + Pemilih Ubah Data) / Total Pemilih Aktif] x 100%
   Fungsi: Mengukur beban kerja administratif penyelenggara pemilu (KPU/PPK/PPS) dalam memelihara elemen data kependudukan.

C. Rasio Mutasi (Turnover Inflow/Outflow):
   Rumus = Pemilih Baru / Pemilih TMS
   Fungsi: Jika > 1.0 berarti wilayah bersifat ekspansif (arus masuk lebih besar); jika < 1.0 berarti wilayah menyusut (arus keluar/kematian lebih besar).

3. MATRIKS 4-KUADRAN TIPOLOGI KERAWANAN WILAYAH & VERDICT PENGAWASAN
----------------------------------------------------------------------------------------------------
Metode ini membagi kecamatan berdasarkan Sumbu X (Pertumbuhan Bersih %) dan Sumbu Y (Laju Volatilitas % berbanding median wilayah):

KUADRAN 1 (Q1) - EKSPANSIF DINAMIS (Volatilitas Tinggi, Pertumbuhan Positif)
- Karakteristik: Pertumbuhan pemilih baru jauh lebih deras dibanding TMS.
- Potensi Kerawanan: Pencatatan pemilih ganda, pemilih pemula belum cukup umur (kurang dari 17 tahun dan belum menikah), atau reaktivasi data anomali.
- VERDICT BAWASLU: Lokus utama uji petik faktual door-to-door untuk memverifikasi dokumen KTP-el / KK pemilih baru.

KUADRAN 2 (Q2) - PEMBERSIHAN AGRESIF (Volatilitas Tinggi, Pertumbuhan Negatif)
- Karakteristik: Terjadi pencoretan TMS dalam jumlah sangat masif melebihi pemilih baru.
- Potensi Kerawanan: Risiko hilangnya hak pilih (disenfranchisement) akibat pencoretan TMS meninggal atau pindah keluar tanpa dokumen pendukung autentik.
- VERDICT BAWASLU: Audit investigatif terhadap Berita Acara dan dokumen pendukung TMS guna memastikan pencoretan memiliki dasar hukum yang sah.

KUADRAN 3 (Q3) - EROSI PASIF (Volatilitas Rendah, Pertumbuhan Negatif)
- Karakteristik: Pergerakan mutasi rendah namun data terus menyusut perlahan.
- Potensi Kerawanan: Depopulasi, urbanisasi musiman, atau keengganan warga melaporkan kematian/pindah.
- VERDICT BAWASLU: Pengawasan monitoring dan koordinasi bersama aparat desa/kelurahan untuk pembaruan data kematian yang belum terlaporkan.

KUADRAN 4 (Q4) - KONSOLIDASI STABIL (Volatilitas Rendah, Pertumbuhan Positif)
- Karakteristik: Dinamika kependudukan stabil dengan pertumbuhan alami terkendali.
- Potensi Kerawanan: Rendah / Minim potensi sengketa.
- VERDICT BAWASLU: Pengawasan berkala / reguler sesuai jadwal tahapan standar.

4. DASAR HUKUM REGULASI
----------------------------------------------------------------------------------------------------
1. UU No. 7 Tahun 2017 tentang Pemilihan Umum jo. UU No. 7 Tahun 2023:
   - Pasal 101 huruf a angka 1: Tugas Bawaslu Kabupaten/Kota mengawasi pemutakhiran data pemilih.
   - Pasal 103 huruf b: Wewenang Bawaslu menyampaikan saran perbaikan kepada KPU.
2. Peraturan KPU (PKPU) No. 1 Tahun 2025 tentang Pemutakhiran Data Pemilih Berkelanjutan:
   - Mengatur kewajiban pemutakhiran berkala dan pemeliharaan Sidalih secara akuntabel.
3. Peraturan Bawaslu (Perbawaslu) No. 1 Tahun 2025 tentang Pengawasan Pemutakhiran Data Pemilih Berkelanjutan:
   - Dasar pelaksanaan uji petik, analisis komparasi, dan penerbitan rekomendasi tertulis kepada KPU.
"""
        txt_info.insert(tk.END, guidance_content)
        txt_info.config(state=tk.DISABLED)

        btn_close = ttk.Button(win, text="Tutup Panduan", command=win.destroy)
        btn_close.pack(pady=8)

    def setup_subtab_comp_narrative(self):
        f = self.subtab_comp_narrative
        top_bar = ttk.Frame(f)
        top_bar.pack(fill=tk.X, pady=(0, 4))

        ttk.Label(top_bar, text="Laporan Analisis Komparasi Dinamis & Proyeksi Intelijen Pengawasan:", font=('Arial', 9, 'bold')).pack(side=tk.LEFT)
        btn_export = ttk.Button(top_bar, text="💾 Simpan Laporan (.txt)", command=self.export_comp_narrative)
        btn_export.pack(side=tk.RIGHT, padx=(4, 0))
        btn_copy = ttk.Button(top_bar, text="📋 Salin ke Clipboard", command=self.copy_comp_narrative)
        btn_copy.pack(side=tk.RIGHT, padx=4)

        txt_frame = ttk.Frame(f)
        txt_frame.pack(fill=tk.BOTH, expand=True)

        self.txt_comp = tk.Text(txt_frame, wrap='word', font=('Consolas', 9), padx=10, pady=10, bg='#FCFCFD', fg='#1A1A1A', relief=tk.SOLID, bd=1)
        sb = ttk.Scrollbar(txt_frame, orient='vertical', command=self.txt_comp.yview)
        self.txt_comp.configure(yscrollcommand=sb.set)

        self.txt_comp.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.txt_comp.insert(tk.END, "Pilih dua periode file Sidalih dan klik '⚡ Jalankan Komparasi & Analisis Prediktif' untuk melihat hasil analisis lengkap.")

    def refresh_timeline_ui(self):
        """Memperbarui daftar tabel repositori timeline dan combobox rentang analisis pada Tab 1 & Tab 8."""
        if not hasattr(self, 'tree_timeline_repo') or self.tree_timeline_repo is None:
            return

        # Pastikan diurutkan secara kronologis
        self.timeline_datasets.sort(key=lambda d: d.get('sort_key', (2026, 9, 30, 0)))

        # Update Treeview
        for item in self.tree_timeline_repo.get_children():
            self.tree_timeline_repo.delete(item)

        labels = []
        for idx, d in enumerate(self.timeline_datasets):
            labels.append(d['label'])
            fn_display = os.path.basename(d.get('file', '')) if d.get('file') and "Baseline" not in d.get('file', '') else "(Baseline BA TW Sebelumnya)"
            self.tree_timeline_repo.insert('', tk.END, values=(
                idx + 1,
                d['label'],
                f"{d['total_kpu']:,}",
                f"{d['tot_baru']:,}",
                f"{d['tot_tms']:,}",
                f"{d['tot_disabilitas']:,}",
                d['tot_tps'],
                fn_display
            ))

        # Update Comboboxes
        if labels:
            if hasattr(self, 'combo_comp_time_start'):
                self.combo_comp_time_start['values'] = labels
            if hasattr(self, 'combo_comp_time_end'):
                self.combo_comp_time_end['values'] = labels
            if hasattr(self, 'combo_dash_time_start'):
                self.combo_dash_time_start['values'] = labels
            if hasattr(self, 'combo_dash_time_end'):
                self.combo_dash_time_end['values'] = labels

            s_idx = max(0, min(self.current_time_start_idx, len(labels) - 1))
            e_idx = max(0, min(self.current_time_end_idx, len(labels) - 1))
            if s_idx == e_idx and len(labels) >= 2:
                e_idx = len(labels) - 1

            self.current_time_start_idx = s_idx
            self.current_time_end_idx = e_idx

            if hasattr(self, 'combo_comp_time_start'):
                self.combo_comp_time_start.current(s_idx)
            if hasattr(self, 'combo_comp_time_end'):
                self.combo_comp_time_end.current(e_idx)
            if hasattr(self, 'combo_dash_time_start'):
                self.combo_dash_time_start.current(s_idx)
            if hasattr(self, 'combo_dash_time_end'):
                self.combo_dash_time_end.current(e_idx)

    def add_timeline_files_dialog(self):
        """Membuka dialog file untuk menambahkan satu atau beberapa berkas Sidalih ke repositori timeline."""
        fns = filedialog.askopenfilenames(
            title="Pilih Berkas Sidalih untuk Ditambahkan ke Timeline",
            filetypes=[("File MHTML / HTML", "*.mhtml *.html *.htm"), ("Semua File", "*.*")]
        )
        if fns:
            count = 0
            for fn in fns:
                existing = [d for d in self.timeline_datasets if os.path.abspath(d.get('file', '')) == os.path.abspath(fn)]
                if not existing:
                    try:
                        d = parse_dataset_summary(fn)
                        self.timeline_datasets.append(d)
                        count += 1
                    except Exception as e:
                        print(f"Error parsing {fn}: {e}")
            self.refresh_timeline_ui()
            if count > 0:
                messagebox.showinfo("Sukses", f"Berhasil menambahkan {count} berkas periode ke dalam repositori timeline.")
                self.run_comparison_analysis()
            else:
                messagebox.showinfo("Informasi", "Berkas yang dipilih sudah terdaftar di dalam repositori timeline.")

    def scan_folder_for_sidalih(self, notify=True):
        """Memindai folder kerja secara otomatis untuk mendeteksi semua berkas Sidalih dan memuatnya ke timeline."""
        target_dir = os.path.dirname(self.current_file) if self.current_file and os.path.exists(self.current_file) else os.getcwd()
        found_files = []
        for ext in ('*.mhtml', '*.html', '*.htm', '*.pdpb'):
            found_files.extend(glob.glob(os.path.join(target_dir, ext)))

        added = 0
        for fn in found_files:
            abs_fn = os.path.abspath(fn)
            if not any(os.path.abspath(d.get('file', '')) == abs_fn for d in self.timeline_datasets):
                try:
                    d = parse_dataset_summary(fn)
                    self.timeline_datasets.append(d)
                    added += 1
                except Exception:
                    pass

        self.refresh_timeline_ui()
        if notify:
            if added > 0:
                messagebox.showinfo("Pindai Selesai", f"Ditemukan dan dimuat {added} berkas periode baru dari folder:\n{target_dir}")
                self.run_comparison_analysis()
            else:
                messagebox.showinfo("Pindai Selesai", f"Seluruh berkas Sidalih di folder sudah terdaftar di timeline.")

    def ensure_baseline_in_timeline(self):
        """Memastikan dataset baseline BA TW sebelumnya ada di repositori timeline."""
        has_base = any("Baseline" in d.get('label', '') for d in self.timeline_datasets)
        if not has_base:
            base_item = synthesize_baseline_summary(self.pemilih_awal_dict, label="Baseline TW II (Juni 2026)")
            self.timeline_datasets.insert(0, base_item)
        self.refresh_timeline_ui()
        self.run_comparison_analysis()

    def remove_selected_timeline_item(self):
        """Menghapus item periode yang dipilih dari tabel repositori timeline."""
        sel = self.tree_timeline_repo.selection()
        if not sel:
            messagebox.showwarning("Peringatan", "Silakan pilih periode yang ingin dihapus pada tabel pustaka!")
            return
        vals = self.tree_timeline_repo.item(sel[0], 'values')
        if vals:
            lbl = vals[1]
            if len(self.timeline_datasets) <= 2:
                messagebox.showwarning("Peringatan", "Minimal harus tersisa 2 periode untuk analisis komparasi!")
                return
            self.timeline_datasets = [d for d in self.timeline_datasets if d['label'] != lbl]
            self.refresh_timeline_ui()
            self.run_comparison_analysis()

    def on_timeline_preset_changed(self):
        """Mengubah rentang waktu sesuai pilihan preset cepat."""
        preset = self.combo_comp_preset.get()
        L = len(self.timeline_datasets)
        if L < 2:
            return

        if preset == 'Semua Periode':
            self.current_time_start_idx = 0
            self.current_time_end_idx = L - 1
        elif preset == '2 Periode Terakhir':
            self.current_time_start_idx = max(0, L - 2)
            self.current_time_end_idx = L - 1
        elif preset == 'Baseline vs Terkini':
            self.current_time_start_idx = 0
            self.current_time_end_idx = L - 1

        self.sync_timeline_combos()
        self.run_comparison_analysis()

    def on_comp_timeline_changed(self):
        """Dipanggil saat pengguna memilih rentang Mulai atau Sampai pada Tab Komparasi."""
        self.current_time_start_idx = self.combo_comp_time_start.current()
        self.current_time_end_idx = self.combo_comp_time_end.current()
        self.sync_timeline_combos()
        self.run_comparison_analysis()

    def on_dash_timeline_changed(self):
        """Dipanggil saat pengguna mengubah rentang timeline langsung dari toolbar Dashboard."""
        self.current_time_start_idx = self.combo_dash_time_start.current()
        self.current_time_end_idx = self.combo_dash_time_end.current()
        self.sync_timeline_combos()
        self.update_dashboard_view()

    def on_dashboard_view_changed(self):
        """Mengatur visibilitas toolbar timeline dan panel verdict saat pengguna mengganti sudut pandang Dashboard."""
        selected_view = self.combo_view.get()
        if "4." in selected_view or "5." in selected_view:
            self.frame_dash_timeline.pack(side=tk.LEFT, padx=(4, 6))
        else:
            self.frame_dash_timeline.pack_forget()

        if hasattr(self, 'frame_volatility_verdict') and hasattr(self, 'chart_container'):
            if "5." in selected_view:
                self.frame_volatility_verdict.pack(fill=tk.X, pady=(0, 6), before=self.chart_container)
            else:
                self.frame_volatility_verdict.pack_forget()

        self.update_dashboard_view()

    def sync_timeline_combos(self):
        """Menyelaraskan nilai combobox antara Tab Dashboard dan Tab Komparasi."""
        s = max(0, min(self.current_time_start_idx, len(self.timeline_datasets) - 1))
        e = max(0, min(self.current_time_end_idx, len(self.timeline_datasets) - 1))
        self.current_time_start_idx = s
        self.current_time_end_idx = e

        if hasattr(self, 'combo_comp_time_start') and self.combo_comp_time_start['values']:
            self.combo_comp_time_start.current(s)
        if hasattr(self, 'combo_comp_time_end') and self.combo_comp_time_end['values']:
            self.combo_comp_time_end.current(e)
        if hasattr(self, 'combo_dash_time_start') and self.combo_dash_time_start['values']:
            self.combo_dash_time_start.current(s)
        if hasattr(self, 'combo_dash_time_end') and self.combo_dash_time_end['values']:
            self.combo_dash_time_end.current(e)

    def get_active_timeline_slice(self):
        """Mengambil irisan berkas dataset timeline berdasarkan pilihan rentang Mulai s/d Sampai."""
        if not self.timeline_datasets:
            return []

        idx_start = self.current_time_start_idx
        idx_end = self.current_time_end_idx

        idx_start = max(0, min(idx_start, len(self.timeline_datasets) - 1))
        idx_end = max(0, min(idx_end, len(self.timeline_datasets) - 1))

        if idx_start > idx_end:
            idx_start, idx_end = idx_end, idx_start

        if idx_start == idx_end:
            if len(self.timeline_datasets) >= 2:
                if idx_end < len(self.timeline_datasets) - 1:
                    idx_end += 1
                else:
                    idx_start = max(0, idx_end - 1)
            else:
                return self.timeline_datasets

        return self.timeline_datasets[idx_start : idx_end + 1]

    def browse_comp_file_base(self):
        fn = filedialog.askopenfilename(
            title="Pilih File Periode Basis (Awal)",
            filetypes=[("File MHTML / HTML", "*.mhtml *.html *.htm"), ("Semua File", "*.*")]
        )
        if fn:
            try:
                d = parse_dataset_summary(fn)
                self.timeline_datasets.append(d)
                self.refresh_timeline_ui()
                self.run_comparison_analysis()
            except Exception as e:
                messagebox.showerror("Error", f"Gagal membaca file:\n{e}")

    def browse_comp_file_target(self):
        fn = filedialog.askopenfilename(
            title="Pilih File Periode Pembanding (Lanjutan)",
            filetypes=[("File MHTML / HTML", "*.mhtml *.html *.htm"), ("Semua File", "*.*")]
        )
        if fn:
            try:
                d = parse_dataset_summary(fn)
                self.timeline_datasets.append(d)
                self.refresh_timeline_ui()
                self.run_comparison_analysis()
            except Exception as e:
                messagebox.showerror("Error", f"Gagal membaca file:\n{e}")

    def update_comp_label_base(self):
        pass

    def update_comp_label_target(self):
        pass

    def swap_comp_files(self):
        self.current_time_start_idx, self.current_time_end_idx = self.current_time_end_idx, self.current_time_start_idx
        self.sync_timeline_combos()
        self.run_comparison_analysis()

    def compare_with_baseline(self):
        self.ensure_baseline_in_timeline()
        self.current_time_start_idx = 0
        self.current_time_end_idx = len(self.timeline_datasets) - 1
        self.sync_timeline_combos()
        self.run_comparison_analysis()

    def run_comparison_analysis(self):
        """Menjalankan komparasi mendalam dan regresi linier OLS deret waktu pada rentang periode terpilih."""
        slice_data = self.get_active_timeline_slice()
        if len(slice_data) < 2:
            messagebox.showwarning("Peringatan", "Pustaka data timeline memerlukan minimal 2 periode untuk komparasi dan analisis prediktif!")
            return

        try:
            base_data = slice_data[0]
            target_data = slice_data[-1]
            N = len(slice_data)

            # 1. Kalkulasi Delta & Metrik Komparasi (Start vs End)
            d_aktif = target_data['total_kpu'] - base_data['total_kpu']
            pct_growth = (d_aktif / base_data['total_kpu'] * 100) if base_data['total_kpu'] > 0 else 0
            cqgr = (((target_data['total_kpu'] / base_data['total_kpu']) ** (1.0 / max(1, N - 1))) - 1.0) * 100 if base_data['total_kpu'] > 0 else 0
            d_baru = target_data['tot_baru'] - base_data['tot_baru']
            d_tms = target_data['tot_tms'] - base_data['tot_tms']
            d_dis = target_data['tot_disabilitas'] - base_data['tot_disabilitas']

            # Per-Kecamatan
            deltas_kec = {}
            critical_count = 0
            critical_kec_list = []

            for kec, _ in DEFAULT_KECAMATAN:
                kb = base_data['per_kec'].get(kec, {})
                kt = target_data['per_kec'].get(kec, {})

                a_base = kb.get('aktif', 0)
                a_target = kt.get('aktif', 0)
                delta_k = a_target - a_base
                pct_k = (delta_k / a_base * 100) if a_base > 0 else 0

                b_base = kb.get('baru', 0)
                b_target = kt.get('baru', 0)
                tms_base = kb.get('tms', 0)
                tms_target = kt.get('tms', 0)

                dis_base = kb.get('disabilitas', 0)
                dis_target = kt.get('disabilitas', 0)

                tps_count = kt.get('tps', 0) if kt.get('tps', 0) > 0 else kb.get('tps', 0)
                beban_b = (a_base / max(1, tps_count)) if tps_count > 0 else 0
                beban_t = (a_target / max(1, tps_count)) if tps_count > 0 else 0

                proj_aktif_k = a_target + delta_k
                proj_beban_k = (proj_aktif_k / max(1, tps_count)) if tps_count > 0 else 0
                is_crit = (beban_t >= 500 or proj_beban_k >= 500)
                extra_tps = max(0, math.ceil(proj_aktif_k / 450) - tps_count) if is_crit else 0

                if is_crit:
                    critical_count += 1
                    critical_kec_list.append((kec, beban_t, proj_beban_k, tps_count, extra_tps))

                deltas_kec[kec] = {
                    'aktif_base': a_base, 'aktif_target': a_target, 'delta_aktif': delta_k, 'pct': pct_k,
                    'baru_base': b_base, 'baru_target': b_target, 'tms_base': tms_base, 'tms_target': tms_target,
                    'dis_base': dis_base, 'dis_target': dis_target,
                    'tps': tps_count, 'beban_base': beban_b, 'beban_target': beban_t,
                    'proj_aktif': proj_aktif_k, 'proj_beban': proj_beban_k,
                    'is_critical': is_crit, 'extra_tps': extra_tps
                }

            # 2. Model Regresi Linier OLS Multi-Periode & Proyeksi 3 Skenario
            x_vals = list(range(N))
            y_vals = [d['total_kpu'] for d in slice_data]
            m, c, r2, s_yx = calculate_ols_regression(x_vals, y_vals)

            proj_mod_1 = int(round(m * N + c))
            proj_agr_1 = int(round(m * N + c + max(1.0, abs(m) * 0.4 + s_yx)))
            proj_kons_1 = int(round(m * N + c - max(1.0, abs(m) * 0.4 + s_yx)))

            proj_mod_2 = int(round(m * (N + 1) + c))
            proj_agr_2 = int(round(m * (N + 1) + c + max(2.0, abs(m) * 0.6 + s_yx * 1.4)))
            proj_kons_2 = int(round(m * (N + 1) + c - max(2.0, abs(m) * 0.6 + s_yx * 1.4)))

            # 3. Model Deteksi Anomali Kematian Statistik
            cdr_quarterly = 6.5 / 4.0 / 1000.0
            expected_deaths = int(round(target_data['total_kpu'] * cdr_quarterly))
            actual_deaths = target_data['tot_meninggal']
            death_gap = max(0, expected_deaths - actual_deaths)

            # 4. Update 6 KPI Cards
            b_col_aktif = '#2E7D32' if d_aktif >= 0 else '#C62828'
            self.kpi_c_aktif.update_card(f"{d_aktif:+d}", f"{base_data['total_kpu']:,} → {target_data['total_kpu']:,}", text_color=b_col_aktif, border_color=b_col_aktif)
            self.kpi_c_rate.update_card(f"{cqgr:+.2f}%", f"Laju Kuartalan (CQGR)")
            self.kpi_c_baru.update_card(f"{target_data['tot_baru']:,}", f"Delta vs Basis: {d_baru:+d}")
            self.kpi_c_tms.update_card(f"{target_data['tot_tms']:,}", f"Delta vs Basis: {d_tms:+d}")
            self.kpi_c_proj.update_card(f"{proj_mod_1:,}", f"Kons: {proj_kons_1:,} | Agr: {proj_agr_1:,}")

            tps_status_txt = f"{critical_count} Kecamatan Kritis" if critical_count > 0 else "Kapasitas Aman"
            tps_col = '#C62828' if critical_count > 0 else '#2E7D32'
            self.kpi_c_tps.update_card(tps_status_txt, "Ambang >500 Pemilih/TPS", text_color=tps_col, border_color=tps_col)

            # 5. Render Inner Sub-tabs
            self.render_comp_table(base_data, target_data, deltas_kec, d_aktif, d_baru, d_tms, d_dis)
            self.render_comp_charts(slice_data, deltas_kec, m, c, r2, s_yx,
                                    proj_kons_1, proj_mod_1, proj_agr_1,
                                    proj_kons_2, proj_mod_2, proj_agr_2)
            self.render_comp_volatility(slice_data, deltas_kec, base_data, target_data)
            self.render_comp_narrative(slice_data, base_data, target_data, deltas_kec, d_aktif, pct_growth, cqgr, d_baru, d_tms, d_dis,
                                      m, c, r2, s_yx, proj_kons_1, proj_mod_1, proj_agr_1, proj_kons_2, proj_mod_2, proj_agr_2,
                                      expected_deaths, actual_deaths, death_gap, critical_kec_list)

            # 6. Pindah ke subtab tabel komparasi secara visual
            self.inner_comp_notebook.select(self.subtab_comp_table)

            # 7. Update Dashboard jika sedang menampilkan View 4 atau View 5
            if hasattr(self, 'combo_view') and ("4." in self.combo_view.get() or "5." in self.combo_view.get()):
                self.update_dashboard_view()

        except Exception as e:
            messagebox.showerror("Error", f"Gagal menjalankan analisis komparasi:\n{e}")

    def render_comp_table(self, base, target, deltas_kec, d_aktif, d_baru, d_tms, d_dis):
        for item in self.tree_comp.get_children():
            self.tree_comp.delete(item)

        for kec, _ in DEFAULT_KECAMATAN:
            d = deltas_kec[kec]
            pct_str = f"{d['pct']:+.2f}%" if d['pct'] != 0 else "0.00%"
            status_str = "Tumbuh (+)" if d['delta_aktif'] > 0 else ("Menyusut (-)" if d['delta_aktif'] < 0 else "Tetap")
            tag = 'growth' if d['delta_aktif'] > 0 else ('decline' if d['delta_aktif'] < 0 else '')

            self.tree_comp.insert('', tk.END, values=(
                kec,
                f"{d['aktif_base']:,}",
                f"{d['aktif_target']:,}",
                f"{d['delta_aktif']:+d}",
                pct_str,
                f"{d['baru_base']:,}",
                f"{d['baru_target']:,}",
                f"{d['tms_base']:,}",
                f"{d['tms_target']:,}",
                f"{d['dis_base']:,}",
                f"{d['dis_target']:,}",
                d['tps'],
                f"{d['beban_base']:.1f}",
                f"{d['beban_target']:.1f}",
                status_str
            ), tags=(tag,) if tag else ())

        pct_tot = (d_aktif / base['total_kpu'] * 100) if base['total_kpu'] > 0 else 0
        tot_beban_b = (base['total_kpu'] / max(1, base['tot_tps'])) if base['tot_tps'] > 0 else 0
        tot_beban_t = (target['total_kpu'] / max(1, target['tot_tps'])) if target['tot_tps'] > 0 else 0
        tot_status = "Tumbuh (+)" if d_aktif > 0 else ("Menyusut (-)" if d_aktif < 0 else "Tetap")

        self.tree_comp.insert('', tk.END, values=(
            'JUMLAH TOTAL',
            f"{base['total_kpu']:,}",
            f"{target['total_kpu']:,}",
            f"{d_aktif:+d}",
            f"{pct_tot:+.2f}%",
            f"{base['tot_baru']:,}",
            f"{target['tot_baru']:,}",
            f"{base['tot_tms']:,}",
            f"{target['tot_tms']:,}",
            f"{base['tot_disabilitas']:,}",
            f"{target['tot_disabilitas']:,}",
            target['tot_tps'] if target['tot_tps'] > 0 else base['tot_tps'],
            f"{tot_beban_b:.1f}",
            f"{tot_beban_t:.1f}",
            tot_status
        ), tags=('total',))

    def render_comp_charts(self, slice_data, deltas_kec, m, c, r2, s_yx,
                           proj_kons_1, proj_mod_1, proj_agr_1,
                           proj_kons_2, proj_mod_2, proj_agr_2):
        if not hasattr(self, 'axes_comp') or self.axes_comp is None:
            return

        ax1, ax2 = self.axes_comp
        ax1.clear()
        ax2.clear()

        ax1.set_aspect('auto')
        ax2.set_aspect('auto')

        # Chart 1: Bar Chart Pertumbuhan Bersih per Kecamatan (Start to End)
        sorted_kecs = sorted(deltas_kec.items(), key=lambda x: x[1]['delta_aktif'])
        k_names = [k for k, _ in sorted_kecs]
        k_deltas = [d['delta_aktif'] for _, d in sorted_kecs]
        colors = ['#107C41' if v >= 0 else '#D83B01' for v in k_deltas]

        y_pos = range(len(k_names))
        bars1 = ax1.barh(y_pos, k_deltas, color=colors, alpha=0.88, height=0.62)
        ax1.set_yticks(y_pos)
        ax1.set_yticklabels(k_names, fontsize=7.5)
        ax1.axvline(0, color='#888888', linestyle='-', linewidth=0.8)
        ax1.margins(x=0.22, y=0.04)
        ax1.grid(axis='x', linestyle='--', alpha=0.35)
        ax1.set_facecolor('#FFFFFF')
        ax1.set_title(f"Pertumbuhan Bersih Pemilih per Kecamatan ({slice_data[0]['label']} → {slice_data[-1]['label']})", fontsize=9, fontweight='bold', color='#1F497D', pad=6)

        for bar, val in zip(bars1, k_deltas):
            w = bar.get_width()
            offset = 3 if w >= 0 else -3
            ha_val = 'left' if w >= 0 else 'right'
            ax1.annotate(f"{val:+d}", xy=(w, bar.get_y() + bar.get_height()/2),
                         xytext=(offset, 0), textcoords="offset points",
                         ha=ha_val, va='center', fontsize=7.5, fontweight='bold',
                         color='#107C41' if val >= 0 else '#D83B01')

        # Chart 2: Garis Tren Historis & Proyeksi 3 Skenario Deret Waktu Multi-Periode
        N = len(slice_data)
        hist_x = list(range(N))
        hist_y = [d['total_kpu'] for d in slice_data]
        short_labels = [d['label'].replace("Triwulan ", "TW ").replace(" (September 2026)", " (Sep)").replace(" (Juni 2026)", " (Jun)").replace(" (Desember 2026)", " (Des)").replace(" (Maret 2027)", " (Mar)") for d in slice_data]

        ax2.plot(hist_x, hist_y, color='#1F497D', linewidth=2.4, marker='o', markersize=6, label='Realisasi Historis')

        px = [N - 1, N, N + 1]
        p_mod = [hist_y[-1], proj_mod_1, proj_mod_2]
        p_agr = [hist_y[-1], proj_agr_1, proj_agr_2]
        p_kons = [hist_y[-1], proj_kons_1, proj_kons_2]

        ax2.plot(px, p_mod, color='#0288D1', linewidth=2.0, linestyle='--', marker='o', markersize=5, label=f'Moderat ({proj_mod_1:,})')
        ax2.plot(px, p_agr, color='#2E7D32', linewidth=1.6, linestyle=':', marker='^', markersize=5, label=f'Agresif ({proj_agr_1:,})')
        ax2.plot(px, p_kons, color='#E65100', linewidth=1.6, linestyle=':', marker='v', markersize=5, label=f'Konservatif ({proj_kons_1:,})')
        ax2.fill_between(px, p_kons, p_agr, color='#0288D1', alpha=0.15, label='Rentang Kepercayaan')

        all_x = list(range(N + 2))
        all_lbls = short_labels + ['Proyeksi (T+1)', 'Proyeksi (T+2)']
        ax2.set_xticks(all_x)
        ax2.set_xticklabels(all_lbls, fontsize=7.2, rotation=20, ha='right')
        ax2.margins(x=0.08, y=0.20)
        ax2.grid(axis='both', linestyle='--', alpha=0.35)
        ax2.set_facecolor('#FFFFFF')
        ax2.set_title(f"Tren Deret Waktu & Proyeksi 3 Skenario (Model OLS R²: {r2:.2f})", fontsize=9, fontweight='bold', color='#1F497D', pad=6)

        for i, val in enumerate(hist_y):
            ax2.annotate(f"{val:,}", (i, val), xytext=(0, 6), textcoords="offset points", ha='center', fontsize=7.2, fontweight='bold', color='#1F497D')
        ax2.annotate(f"{proj_mod_1:,}", (N, proj_mod_1), xytext=(0, 6), textcoords="offset points", ha='center', fontsize=7.2, fontweight='bold', color='#0288D1')
        ax2.annotate(f"{proj_mod_2:,}", (N + 1, proj_mod_2), xytext=(0, 6), textcoords="offset points", ha='center', fontsize=7.2, fontweight='bold', color='#0288D1')

        ax2.legend(loc='upper left', fontsize=7.0, framealpha=0.88)

        self.fig_comp.tight_layout()
        self.canvas_comp.draw()

    def render_comp_volatility(self, slice_data, deltas_kec, base, target):
        """Memperbarui tabel dan grafik pemeringkatan volatilitas di Tab 8."""
        if not hasattr(self, 'tree_volatility') or not self.tree_volatility:
            return

        vol_data = self.calculate_volatility_dataset(slice_data)
        if not vol_data:
            return

        for item in self.tree_volatility.get_children():
            self.tree_volatility.delete(item)

        sorted_vol = sorted(vol_data.items(), key=lambda x: x[1]['churn_rate'], reverse=True)

        tot_aktif = sum(d['aktif'] for _, d in sorted_vol)
        tot_baru = sum(d['baru'] for _, d in sorted_vol)
        tot_tms = sum(d['tms'] for _, d in sorted_vol)
        tot_ubah = sum(d['ubah'] for _, d in sorted_vol)
        tot_mutasi = sum(d['gross_mutasi'] for _, d in sorted_vol)
        kab_churn = (tot_mutasi / max(1, tot_aktif)) * 100
        tot_delta = sum(d['delta_aktif'] for _, d in sorted_vol)
        tot_prev = sum(d['aktif_prev'] for _, d in sorted_vol)
        kab_net = (tot_delta / max(1, tot_prev)) * 100

        for rank, (kec, d) in enumerate(sorted_vol, 1):
            tag = 'high' if d['tier_code'] == 'HIGH' else ('medium' if d['tier_code'] == 'MEDIUM' else 'low')
            self.tree_volatility.insert('', tk.END, values=(
                f"#{rank}",
                kec,
                f"{d['aktif']:,}",
                f"{d['baru']:,}",
                f"{d['tms']:,}",
                f"{d['ubah']:,}",
                f"{d['gross_mutasi']:,}",
                f"{d['churn_rate']:.2f}%",
                f"{d['net_growth_pct']:+.2f}%",
                d['quadrant']
            ), tags=(tag,))

        # Row Total
        self.tree_volatility.insert('', tk.END, values=(
            '',
            'KABUPATEN',
            f"{tot_aktif:,}",
            f"{tot_baru:,}",
            f"{tot_tms:,}",
            f"{tot_ubah:,}",
            f"{tot_mutasi:,}",
            f"{kab_churn:.2f}%",
            f"{kab_net:+.2f}%",
            'RERATA DAERAH'
        ), tags=('total',))

        # Render Charts on self.axes_vol
        ax1 = self.axes_vol[0]
        ax2 = self.axes_vol[1]
        ax1.clear()
        ax2.clear()

        # Chart 1: Bar chart peringkat volatilitas (Top to Bottom)
        k_names = [self.get_short_names([k])[0] for k, _ in reversed(sorted_vol)]
        k_rates = [d['churn_rate'] for _, d in reversed(sorted_vol)]
        k_colors = [d['color'] for _, d in reversed(sorted_vol)]

        y_p = range(len(k_names))
        bars = ax1.barh(y_p, k_rates, color=k_colors, alpha=0.88, height=0.62)
        ax1.set_yticks(y_p)
        ax1.set_yticklabels(k_names, fontsize=7.2)
        ax1.axvline(kab_churn, color='#1F497D', linestyle='--', linewidth=1.0, label=f'Rerata Kab ({kab_churn:.2f}%)')
        ax1.margins(x=0.25, y=0.04)
        ax1.grid(axis='x', linestyle='--', alpha=0.35)
        ax1.set_facecolor('#FFFFFF')
        ax1.set_title("Peringkat Laju Volatilitas Mutasi per Kecamatan (% Gross Churn)", fontsize=8.5, fontweight='bold', color='#1F497D', pad=4)
        ax1.legend(loc='lower right', fontsize=6.8, frameon=True)

        for bar, rate, (_, d) in zip(bars, k_rates, reversed(sorted_vol)):
            w = bar.get_width()
            ax1.annotate(f"{rate:.2f}% ({d['gross_mutasi']:,})",
                         xy=(w, bar.get_y() + bar.get_height()/2),
                         xytext=(3, 0), textcoords="offset points",
                         ha='left', va='center', fontsize=6.8, fontweight='bold', color=d['color'])

        # Chart 2: Matriks Kuadran Dinamika Wilayah
        xs = [d['net_growth_pct'] for _, d in sorted_vol]
        ys = [d['churn_rate'] for _, d in sorted_vol]
        sizes = [max(30, min(180, (d['aktif'] / max(1, tot_aktif)) * 400)) for _, d in sorted_vol]
        cols = [d['color'] for _, d in sorted_vol]

        ax2.scatter(xs, ys, s=sizes, c=cols, alpha=0.85, edgecolors='#333333', linewidth=0.8)
        med_y = sorted(ys)[len(ys)//2]
        ax2.axvline(0, color='#888888', linestyle='--', linewidth=0.8)
        ax2.axhline(med_y, color='#888888', linestyle='--', linewidth=0.8)

        for _, d in sorted_vol:
            short_k = self.get_short_names([_])[0]
            ax2.annotate(short_k, (d['net_growth_pct'], d['churn_rate']),
                         xytext=(0, 4), textcoords="offset points",
                         ha='center', fontsize=6.5, fontweight='bold', color='#1F497D')

        ax2.set_xlabel("Laju Pertumbuhan Bersih Net Growth (%)", fontsize=7.2)
        ax2.set_ylabel("Tingkat Volatilitas Mutasi (%)", fontsize=7.2)
        ax2.set_title("Matriks Kuadran Dinamika & Tipologi Kerawanan Pengawasan", fontsize=8.5, fontweight='bold', color='#1F497D', pad=4)
        ax2.grid(True, linestyle='--', alpha=0.35)
        ax2.set_facecolor('#FFFFFF')
        ax2.margins(x=0.15, y=0.15)

        self.fig_vol.tight_layout()
        self.canvas_vol.draw()

    def render_comp_narrative(self, slice_data, base, target, deltas_kec, d_aktif, pct_growth, cqgr, d_baru, d_tms, d_dis,
                              m, c, r2, s_yx, proj_kons_1, proj_mod_1, proj_agr_1, proj_kons_2, proj_mod_2, proj_agr_2,
                              exp_deaths, actual_deaths, death_gap, critical_kec_list):
        lines = []
        def add(line=""):
            lines.append(line)

        add("=" * 100)
        add("             BAWASLU KABUPATEN TOJO UNA-UNA | LAPORAN KOMPARASI & ANALISIS PREDIKTIF")
        add("             PENGAWASAN DATA PEMILIH BERKELANJUTAN (PDPB) & PROYEKSI PERTUMBUHAN")
        add("=" * 100)
        add(f"RENTANG ANALISIS    : {base['label']} s/d {target['label']} ({len(slice_data)} Periode Pengamatan)")
        add(f"LEMBAGA PENGAWAS    : Bawaslu Kabupaten Tojo Una-Una ({DIVISION_NAME})")
        add("FOKUS ANALISIS      : Dinamika Pertumbuhan Wilayah, Deret Waktu, Anomali Kematian, Proyeksi & Beban TPS")
        add("=" * 100)
        add()

        # 1. Ringkasan
        add("1. RINGKASAN HASIL ANALISIS TIMELINE MULTI-PERIODE")
        add("-" * 100)
        add("1.1. Rincian Kronologis Periode Teramati:")
        for idx, d in enumerate(slice_data):
            add(f"     [{idx+1}] {d['label']:<36}: {d['total_kpu']:,} Pemilih | Baru: {d['tot_baru']:,} | TMS: {d['tot_tms']:,}")
        add()
        add(f"1.2. Perubahan Jumlah Pemilih Aktif:")
        add(f"     Terjadi perubahan bersih sebesar {d_aktif:+d} pemilih ({pct_growth:+.2f}%) dari periode {base['label']}")
        add(f"     ({base['total_kpu']:,} pemilih) menuju periode {target['label']} ({target['total_kpu']:,} pemilih).")
        add(f"     Laju pertumbuhan rata-rata per langkah (CQGR) tercatat sebesar {cqgr:+.2f}%.")
        add()
        add(f"1.3. Dinamika Masuk dan Keluar (Inflow vs Outflow Terkini):")
        add(f"     - Pemilih Baru Terdaftar : {target['tot_baru']:,} pemilih (Delta vs Basis: {d_baru:+d})")
        add(f"     - Pemilih Dinyatakan TMS : {target['tot_tms']:,} pemilih (Delta vs Basis: {d_tms:+d})")
        add(f"     - Pemilih Disabilitas    : {target['tot_disabilitas']:,} pemilih (Delta vs Basis: {d_dis:+d})")
        add()

        # 2. Sebaran Wilayah
        growth_ranked = sorted(deltas_kec.items(), key=lambda x: x[1]['delta_aktif'], reverse=True)
        top_growth = [x for x in growth_ranked if x[1]['delta_aktif'] > 0]
        top_decline = [x for x in reversed(growth_ranked) if x[1]['delta_aktif'] < 0]

        add("2. DINAMIKA PERTUMBUHAN & PENYUSUTAN PEMILIH ANTAR-KECAMATAN")
        add("-" * 100)
        add("2.1. Wilayah dengan Penambahan Pemilih Tertinggi (Pusat Pertumbuhan):")
        if top_growth:
            for kec, d in top_growth[:3]:
                add(f"     * {kec:<18}: Penambahan Bersih {d['delta_aktif']:>+3} pemilih ({d['pct']:+.2f}%) | Basis: {d['aktif_base']:,} -> Terkini: {d['aktif_target']:,}")
        else:
            add("     Tidak ada wilayah yang mengalami penambahan pemilih.")
        add()

        add("2.2. Wilayah dengan Penurunan Pemilih Terbesar (Wilayah Penyusutan):")
        if top_decline:
            for kec, d in top_decline[:3]:
                add(f"     * {kec:<18}: Pengurangan Bersih {d['delta_aktif']:>+3} pemilih ({d['pct']:+.2f}%) | Basis: {d['aktif_base']:,} -> Terkini: {d['aktif_target']:,}")
        else:
            add("     Tidak ada wilayah yang mengalami penyusutan pemilih.")
        add()

        # 3. Model Proyeksi
        add("3. MODEL PREDIKSI DERET WAKTU & PROYEKSI PERTUMBUHAN MASA DEPAN")
        add("-" * 100)
        add("3.1. Parameter Model Regresi Linier (Metode Kuadrat Terkecil / OLS):")
        add(f"     - Persamaan Garis Tren : Y = ({m:+.2f}) * X + {c:,.2f}")
        add(f"     - Koefisien Determinasi: R² = {r2:.4f} ({'Korelasi tren sangat kuat' if r2 >= 0.8 else ('Korelasi tren moderat' if r2 >= 0.4 else 'Variasi data fluktuatif')})")
        add(f"     - Standar Error        : ± {s_yx:.2f} pemilih")
        add()
        add("3.2. Proyeksi Pertumbuhan Kuartal T+1 (Periode Mendatang):")
        add(f"     * Skenario Moderat (Paling Realistis) : {proj_mod_1:,} pemilih (estimasi tren OLS)")
        add(f"     * Skenario Konservatif (Batas Bawah)   : {proj_kons_1:,} pemilih")
        add(f"     * Skenario Agresif (Batas Atas)       : {proj_agr_1:,} pemilih")
        add()
        add("3.3. Proyeksi Pertumbuhan Kuartal T+2 (Dua Periode ke Depan):")
        add(f"     * Skenario Moderat (Paling Realistis) : {proj_mod_2:,} pemilih")
        add(f"     * Skenario Konservatif (Batas Bawah)   : {proj_kons_2:,} pemilih")
        add(f"     * Skenario Agresif (Batas Atas)       : {proj_agr_2:,} pemilih")
        add()

        # 4. Anomali Kematian
        add("4. AUDIT ANOMALI DATA KEMATIAN STATISTIK (POTENSI KEMATIAN BELUM TERCATAT)")
        add("-" * 100)
        add(f"4.1. Berdasarkan Angka Kematian Kasar (CDR) BPS (~6.5 per 1.000 jiwa per tahun atau ~1.625 per kuartal),")
        add(f"     ekspektasi jumlah kematian wajar pada populasi {target['total_kpu']:,} pemilih adalah sekitar ~{exp_deaths:,} jiwa per triwulan.")
        add(f"4.2. Realisasi pencoretan TMS Meninggal di Sidalih KPU tercatat sebanyak {actual_deaths:,} pemilih.")
        if death_gap > 40:
            add(f"4.3. [INDIKATOR PERINGATAN]: Terdapat potensi selisih sebanyak ~{death_gap:,} pemilih meninggal yang belum terlapor")
            add("     atau belum memiliki akta kematian dari Disdukcapil (Potensi Kerawanan Pemilih Tidak Memenuhi Syarat).")
        else:
            add("4.3. Pencoretan pemilih meninggal di Sidalih KPU telah mendekati rerata statistik kematian regional.")
        add()

        # 5. Titik Kritis TPS
        add("5. PERINGATAN DINI KEPADATAN TPS & ESTIMASI KEBUTUHAN PENATAAN TPS")
        add("-" * 100)
        pemilu_tps_list = [
            (kec, d['beban_target'], d['tps'], max(0, math.ceil(d['aktif_target'] / 300) - d['tps']))
            for kec, d in deltas_kec.items()
            if d.get('tps', 0) > 0 and d.get('beban_target', 0) > 300
        ]
        if pemilu_tps_list:
            pemilu_names = ", ".join(f"{k} ({b:.1f}/TPS)" for k, b, *_ in sorted(pemilu_tps_list, key=lambda x: x[1], reverse=True))
            tot_p_extra = sum(ex for *_, ex in pemilu_tps_list)
            add(f"Acuan Pemilu (maksimal 300 pemilih/TPS): {len(pemilu_tps_list)} kecamatan melebihi 300 pemilih/TPS: {pemilu_names} (indikasi penataan +{tot_p_extra} TPS).")
        else:
            add("Acuan Pemilu (maksimal 300 pemilih/TPS): seluruh kecamatan berada di bawah 300 pemilih/TPS.")
        if critical_kec_list:
            add(f"Acuan Pilkada (maksimal 500 pemilih/TPS): ditemukan {len(critical_kec_list)} kecamatan yang mendekati atau melampaui 500 pemilih/TPS:")
            for kec, b_curr, b_proj, tps_c, extra in critical_kec_list:
                add(f"     * Kecamatan {kec}:")
                add(f"       - Beban Saat Ini       : {b_curr:.1f} pemilih/TPS ({tps_c} TPS)")
                add(f"       - Proyeksi Beban Kuartal: {b_proj:.1f} pemilih/TPS")
                if extra > 0:
                    add(f"       - Rekomendasi Solusi   : Perlu pemecahan atau penambahan minimal {extra} TPS baru agar beban <450/TPS.")
        else:
            add("Acuan Pilkada (maksimal 500 pemilih/TPS): seluruh kecamatan memiliki beban rata-rata di bawah 500 pemilih per TPS.")
        add()

        # 6. Pemeringkatan Volatilitas & Dinamika Wilayah
        add("6. PEMERINGKATAN INDEKS VOLATILITAS & TIPOLOGI DINAMIKA PERGERAKAN PEMILIH")
        add("-" * 100)
        add("Indeks Volatilitas mengukur intensitas perputaran pemilih (Gross Churn = Pemilih Baru + TMS)")
        add("relatif terhadap populasi pemilih aktif untuk mendeteksi wilayah dengan pergerakan kependudukan")
        add("paling bergejolak yang membutuhkan prioritas pengawasan Bawaslu:")
        add()
        vol_data = self.calculate_volatility_dataset(slice_data)
        if vol_data:
            sorted_vol = sorted(vol_data.items(), key=lambda x: x[1]['churn_rate'], reverse=True)
            add(f"{'No':<4} {'Kecamatan':<20} {'Pemilih':<12} {'Baru':<8} {'TMS':<8} {'Mutasi':<10} {'Volatilitas':<14} {'Net Growth':<12} {'Tipologi Kuadran'}")
            add("-" * 100)
            for r, (kec, d) in enumerate(sorted_vol, 1):
                add(f"{r:<4} {kec:<20} {d['aktif']:<12,d} {d['baru']:<8,d} {d['tms']:<8,d} {d['gross_mutasi']:<10,d} {d['churn_rate']:<13.2f}% {d['net_growth_pct']:<+11.2f}% {d['quadrant']}")
            add("-" * 100)

            top3 = [k for k, _ in sorted_vol[:3]]
            add()
            add("CATATAN STRATEGIS KERAWANAN PENGAWASAN WILAYAH:")
            add(f"* Wilayah Titik Fokus Volatilitas Tinggi: Kecamatan {', '.join(top3)} mencatatkan intensitas")
            add("  perputaran kependudukan tertinggi di Tojo Una-Una. Pengawas Pemilu disarankan memprioritaskan")
            add("  uji petik faktual di wilayah ini guna mengantisipasi kegagalan pencatatan mutasi domisili.")
            q2_kecs = [k for k, d in sorted_vol if d.get('q_code') == 'Q2']
            if q2_kecs:
                add(f"* Kuadran Pembersihan Agresif ({', '.join(q2_kecs)}): Mengalami pencoretan TMS tinggi melebihi")
                add("  penambahan pemilih. Perlu audit berkas guna menjamin keabsahan bukti kematian/pindah.")
            q1_kecs = [k for k, d in sorted_vol if d.get('q_code') == 'Q1']
            if q1_kecs:
                add(f"* Kuadran Ekspansif Dinamis ({', '.join(q1_kecs)}): Mengalami penambahan pemilih baru signifikan.")
                add("  Perlu pencocokan elemen data ganda antar-desa dan penelusuran akurasi batas usia pemula.")
        add()

        # 7. Rekomendasi Pengawasan
        add("7. REKOMENDASI PENGAWASAN STRATEGIS BAWASLU KEPADA KPU")
        add("-" * 100)
        add("1. KPU Kabupaten Tojo Una-Una disarankan melakukan verifikasi faktual terhadap wilayah yang mengalami")
        add("   penyusutan pemilih guna mengantisipasi hilangnya hak pilih warga akibat migrasi yang belum terdata.")
        add(f"2. Mengakselerasi koordinasi lintas lembaga dengan Disdukcapil untuk menelusuri potensi ~{death_gap} kematian")
        add("   yang belum diterbitkan akta kematiannya sebelum penetapan DPT.")
        if critical_kec_list:
            crit_names = ", ".join([k for k, *_ in critical_kec_list])
            add(f"3. Merencanakan kajian restrukturisasi penataan TPS di wilayah padat ({crit_names}) demi kelancaran")
            add("   dan kenyamanan pemilih pada hari pemungutan suara.")
        add("=" * 100)
        add("               DOKUMEN INI DIHASILKAN OTOMATIS OLEH SISTEM ANALISIS PDPB BAWASLU TONA")
        add("=" * 100)

        report_txt = "\n".join(lines)
        self.txt_comp.delete('1.0', tk.END)
        self.txt_comp.insert(tk.END, report_txt)

    def copy_comp_narrative(self):
        text = self.txt_comp.get('1.0', tk.END).strip()
        if not text or "Pilih dua periode" in text:
            messagebox.showwarning("Peringatan", "Belum ada laporan komparasi untuk disalin!")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        messagebox.showinfo("Sukses", "Laporan Komparasi & Prediksi berhasil disalin ke Clipboard!")

    def export_comp_narrative(self):
        text = self.txt_comp.get('1.0', tk.END).strip()
        if not text or "Pilih dua periode" in text:
            messagebox.showwarning("Peringatan", "Belum ada laporan komparasi untuk diekspor!")
            return
        fn = filedialog.asksaveasfilename(
            title="Simpan Laporan Komparasi & Prediksi",
            initialfile="Laporan_Komparasi_dan_Prediksi_PDPB.txt",
            defaultextension=".txt",
            filetypes=[("File Dokumen Teks (*.txt)", "*.txt"), ("File Dokumen Markdown (*.md)", "*.md"), ("Semua File (*.*)", "*.*")]
        )
        if fn:
            try:
                with open(fn, 'w', encoding='utf-8') as f:
                    f.write(text)
                messagebox.showinfo("Sukses", f"Laporan Komparasi & Prediksi berhasil disimpan ke:\n{fn}")
            except Exception as e:
                messagebox.showerror("Error", f"Gagal menyimpan file:\n{e}")

    def export_comp_chart_png(self):
        if not hasattr(self, 'fig_comp') or not self.fig_comp:
            return
        fn = filedialog.asksaveasfilename(
            title="Simpan Grafik Komparasi & Proyeksi sebagai Gambar (PNG)",
            defaultextension=".png",
            filetypes=[("PNG Image", "*.png"), ("JPEG Image", "*.jpg;*.jpeg"), ("PDF Document", "*.pdf")],
            initialfile="Grafik_Komparasi_dan_Proyeksi_PDPB.png"
        )
        if fn:
            try:
                self.fig_comp.savefig(fn, dpi=200, bbox_inches='tight', facecolor=self.fig_comp.get_facecolor())
                messagebox.showinfo("Sukses", f"Grafik komparasi berhasil disimpan ke:\n{fn}")
            except Exception as e:
                messagebox.showerror("Error", f"Gagal menyimpan gambar:\n{e}")

    def browse_sidalih_file(self):
        fn = filedialog.askopenfilename(
            title="Pilih File Sidalih KPU atau Snapshot Revisi",
            filetypes=[
                ("Semua Berkas PDPB & Sidalih", "*.mhtml *.html *.htm *.pdpb *.json"),
                ("Snapshot Berkas Revisi (*.pdpb)", "*.pdpb"),
                ("File MHTML / HTML Sidalih", "*.mhtml *.html *.htm"),
                ("Semua File (*.*)", "*.*")
            ]
        )
        if fn:
            self.load_sidalih_file(fn)

    def load_sidalih_file(self, fn):
        if fn.lower().endswith(('.pdpb', '.json')):
            self.load_revision_snapshot(fn)
            return

        self.current_file = fn
        self.file_entry.delete(0, tk.END)
        self.file_entry.insert(0, fn)

        try:
            meta, tbls = parse_sidalih_file(fn)
            self.parsed_metadata = meta
            self.extracted_data = extract_sidalih_tables(tbls)

            # Simpan data mentah asli Sidalih untuk perbandingan dan rollback
            self.raw_extracted_data = copy.deepcopy(self.extracted_data)
            self.raw_pemilih_awal_dict = copy.deepcopy(self.pemilih_awal_dict)
            self.correction_history = []
            self.is_data_revised = False

            if meta.get('tahapan'):
                self.periode_entry.delete(0, tk.END)
                t_txt = meta['tahapan']
                if 'Triwulan 3' in t_txt or 'TW 3' in t_txt or 'TW3' in t_txt:
                    self.periode_entry.insert(0, "Triwulan III Tahun 2026 (Bulan September 2026)")
                elif 'Triwulan 2' in t_txt or 'TW 2' in t_txt or 'TW2' in t_txt:
                    self.periode_entry.insert(0, "Triwulan II Tahun 2026 (Bulan Juni 2026)")
                elif 'Triwulan 1' in t_txt or 'TW 1' in t_txt or 'TW1' in t_txt:
                    self.periode_entry.insert(0, "Triwulan I Tahun 2026 (Bulan Maret 2026)")
                else:
                    self.periode_entry.insert(0, t_txt)

            self.render_all_tables()
            self.btn_export.config(state=tk.NORMAL, bg='#107C41', fg='#FFFFFF')
            self.status_lbl.config(
                text=f"Berhasil memuat file: {os.path.basename(fn)} | {len(self.extracted_data['aktif'])} Kecamatan terdeteksi.",
                foreground='#006600'
            )

            # Sinkronisasi otomatis ke Pustaka Timeline Multi-Periode
            try:
                parsed_summary = parse_dataset_summary(fn)
                abs_fn = os.path.abspath(fn)
                if not any(os.path.abspath(d.get('file', '')) == abs_fn for d in self.timeline_datasets):
                    self.timeline_datasets.append(parsed_summary)
                self.scan_folder_for_sidalih(notify=False)
                self.refresh_timeline_ui()
            except Exception as ex_sync:
                print(f"Sinkronisasi timeline error: {ex_sync}")
        except Exception as e:
            messagebox.showerror("Error", f"Gagal membaca file Sidalih:\n{e}")
            self.status_lbl.config(text=f"Error saat membaca file: {e}", foreground='#A80000')

    def open_baseline_editor(self):
        """Membuka pop-up dialog untuk mengedit atau mengimpor data Pemilih Awal (TW2)."""
        dlg = tk.Toplevel(self.root)
        dlg.title("Pengaturan Pemilih Awal (TW Sebelumnya)")
        dlg.geometry("450x520")
        dlg.transient(self.root)
        dlg.grab_set()

        top_f = ttk.Frame(dlg, padding="10 5")
        top_f.pack(fill=tk.X)

        ttk.Label(top_f, text="Sesuaikan angka Pemilih Awal (Kolom 3 Form A):", font=('Arial', 9, 'bold')).pack(anchor='w')
        ttk.Label(top_f, text="Default menggunakan Berita Acara TW2 (126.323)", font=('Arial', 8, 'italic')).pack(anchor='w')

        tbl_f = ttk.Frame(dlg, padding="10 5")
        tbl_f.pack(fill=tk.BOTH, expand=True)

        tree = ttk.Treeview(tbl_f, columns=('Kecamatan', 'Pemilih Awal'), show='headings', height=12)
        tree.heading('Kecamatan', text='Nama Kecamatan')
        tree.heading('Pemilih Awal', text='Jumlah Pemilih Awal')
        tree.column('Kecamatan', width=200, anchor='w')
        tree.column('Pemilih Awal', width=150, anchor='e')
        tree.pack(fill=tk.BOTH, expand=True)

        for kec, _ in DEFAULT_KECAMATAN:
            val = self.pemilih_awal_dict.get(kec, 0)
            tree.insert('', tk.END, values=(kec, f"{val:,}"))

        edit_f = ttk.Frame(dlg, padding="10 5")
        edit_f.pack(fill=tk.X)

        ttk.Label(edit_f, text="Ubah Nilai Terpilih:").pack(side=tk.LEFT)
        entry_val = ttk.Entry(edit_f, width=15)
        entry_val.pack(side=tk.LEFT, padx=6)

        def on_tree_select(event):
            selected = tree.selection()
            if selected:
                vals = tree.item(selected[0], 'values')
                entry_val.delete(0, tk.END)
                entry_val.insert(0, vals[1].replace(',', ''))

        tree.bind('<<TreeviewSelect>>', on_tree_select)

        def apply_change():
            selected = tree.selection()
            if selected:
                try:
                    new_val = int(entry_val.get().replace(',', '').strip())
                    kec = tree.item(selected[0], 'values')[0]
                    self.pemilih_awal_dict[kec] = new_val
                    tree.item(selected[0], values=(kec, f"{new_val:,}"))
                except ValueError:
                    messagebox.showwarning("Peringatan", "Harap masukkan angka bulat yang valid!")

        ttk.Button(edit_f, text="Terapkan", command=apply_change).pack(side=tk.LEFT)

        b_f = ttk.Frame(dlg, padding="10 10")
        b_f.pack(fill=tk.X)

        def import_from_excel():
            fn = filedialog.askopenfilename(
                title="Pilih File Excel Form A Sebelumnya",
                filetypes=[("Excel Files", "*.xlsx *.xls")]
            )
            if fn:
                try:
                    wb = openpyxl.load_workbook(fn, data_only=True)
                    ws = wb.active
                    found = False
                    for r in range(1, 35):
                        c2 = ws.cell(row=r, column=2).value
                        c17 = ws.cell(row=r, column=17).value
                        if c2 and str(c2).strip().upper() in self.pemilih_awal_dict:
                            if c17 is not None:
                                self.pemilih_awal_dict[str(c2).strip().upper()] = int(c17)
                                found = True
                    if found:
                        for item in tree.get_children():
                            tree.delete(item)
                        for kec, _ in DEFAULT_KECAMATAN:
                            val = self.pemilih_awal_dict.get(kec, 0)
                            tree.insert('', tk.END, values=(kec, f"{val:,}"))
                        messagebox.showinfo("Sukses", f"Berhasil mengimpor pemilih awal dari file:\n{os.path.basename(fn)}")
                    else:
                        messagebox.showwarning("Info", "Format kolom kecamatan tidak ditemukan di sheet aktif.")
                except Exception as e:
                    messagebox.showerror("Error", f"Gagal membaca file Excel:\n{e}")

        ttk.Button(b_f, text="Import dari Form A Excel...", command=import_from_excel).pack(side=tk.LEFT)

        def save_and_close():
            self.render_all_tables()
            dlg.destroy()

        ttk.Button(b_f, text="Simpan & Tutup", command=save_and_close, style='Primary.TButton').pack(side=tk.RIGHT)

    def open_koreksi_editor(self, default_kec=None):
        """Membuka dialog interaktif untuk mengoreksi angka per kecamatan pasca-pleno KPU."""
        if not self.extracted_data:
            messagebox.showwarning("Peringatan", "Harap muat file Sidalih atau Snapshot terlebih dahulu sebelum melakukan koreksi!")
            return

        if not self.raw_extracted_data:
            self.raw_extracted_data = copy.deepcopy(self.extracted_data)
            self.raw_pemilih_awal_dict = copy.deepcopy(self.pemilih_awal_dict)

        dlg = tk.Toplevel(self.root)
        dlg.title("Modul Koreksi Data Pasca-Pleno (Tindak Lanjut Saran Perbaikan Bawaslu)")
        dlg.geometry("1060x730")
        dlg.minsize(980, 680)
        dlg.transient(self.root)
        dlg.grab_set()

        # Header Frame
        hdr_f = tk.Frame(dlg, bg='#003366', padx=14, pady=10)
        hdr_f.pack(fill=tk.X)
        tk.Label(
            hdr_f, text="✏️ MODUL KOREKSI DATA PASCA-PLENO & TINDAK LANJUT SARAN PERBAIKAN",
            font=('Arial', 12, 'bold'), fg='#FFFFFF', bg='#003366'
        ).pack(anchor='w')
        tk.Label(
            hdr_f,
            text="Gunakan modul ini jika KPU menindaklanjuti Saran Perbaikan Bawaslu atau mengubah angka pada Pleno Rekapitulasi setelah portal Sidalih ditutup.\nSeluruh kalkulasi Form A, analisis statistik, dan grafik akan diperbarui secara otomatis.",
            font=('Arial', 8), fg='#DDEEFF', bg='#003366', justify=tk.LEFT
        ).pack(anchor='w', pady=(2, 0))

        # Kontainer Utama
        main_body = ttk.Frame(dlg, padding="10 8")
        main_body.pack(fill=tk.BOTH, expand=True)

        # Baris Pemilihan Kecamatan
        top_sel_f = ttk.Frame(main_body)
        top_sel_f.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(top_sel_f, text="Pilih Kecamatan:", font=('Arial', 10, 'bold')).pack(side=tk.LEFT, padx=(0, 6))
        kec_names = [k for k, _ in DEFAULT_KECAMATAN]
        selected_kec_var = tk.StringVar()
        cb_kec = ttk.Combobox(top_sel_f, textvariable=selected_kec_var, values=kec_names, state='readonly', width=22, font=('Arial', 10))
        cb_kec.pack(side=tk.LEFT, padx=(0, 15))

        lbl_status_badge = tk.Label(top_sel_f, text="[Data Asli Sidalih]", font=('Arial', 9, 'bold'), fg='#006600', bg='#EAF7EA', padx=8, pady=2, relief=tk.SOLID, bd=1)
        lbl_status_badge.pack(side=tk.LEFT)

        lbl_quick_hint = ttk.Label(top_sel_f, text="*Klik baris pada tabel di bawah untuk berpindah kecamatan dengan cepat", font=('Arial', 8, 'italic'), foreground='#666666')
        lbl_quick_hint.pack(side=tk.RIGHT)

        # Area Editor (Kiri: Form Input dalam Tab, Kanan: Card Rekonsiliasi Real-Time)
        mid_f = ttk.Frame(main_body)
        mid_f.pack(fill=tk.BOTH, expand=True)

        # Kolom Kiri: Notebook Tab Form Input
        nb_input = ttk.Notebook(mid_f)
        nb_input.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

        tab_utama = ttk.Frame(nb_input, padding="10 8")
        tab_tms_dis = ttk.Frame(nb_input, padding="10 8")
        nb_input.add(tab_utama, text="1. Form A & Sidalih Aktif")
        nb_input.add(tab_tms_dis, text="2. Rincian 8 TMS & Disabilitas")

        # --- TAB 1: FORM A & REKAP KPU AKTIF ---
        # Group 1: Pemilih Awal & Sidalih Aktif
        grp_awal = ttk.LabelFrame(tab_utama, text=" Pemilih Awal (TW Lalu) & Sidalih Aktif KPU ", padding="8 6")
        grp_awal.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(grp_awal, text="Pemilih Awal (BA Periode Lalu):", font=('Arial', 9)).grid(row=0, column=0, sticky='w', pady=2)
        ent_c3 = ttk.Entry(grp_awal, width=14, font=('Arial', 9))
        ent_c3.grid(row=0, column=1, sticky='w', padx=(6, 20), pady=2)

        ttk.Label(grp_awal, text="Jumlah TPS:", font=('Arial', 9)).grid(row=0, column=2, sticky='w', pady=2)
        ent_tps = ttk.Entry(grp_awal, width=10, font=('Arial', 9))
        ent_tps.grid(row=0, column=3, sticky='w', padx=(6, 0), pady=2)

        ttk.Label(grp_awal, text="KPU Aktif (Laki-laki / LK):", font=('Arial', 9)).grid(row=1, column=0, sticky='w', pady=2)
        ent_aktif_lk = ttk.Entry(grp_awal, width=14, font=('Arial', 9))
        ent_aktif_lk.grid(row=1, column=1, sticky='w', padx=(6, 20), pady=2)

        ttk.Label(grp_awal, text="KPU Aktif (Perempuan / PR):", font=('Arial', 9)).grid(row=1, column=2, sticky='w', pady=2)
        ent_aktif_pr = ttk.Entry(grp_awal, width=14, font=('Arial', 9))
        ent_aktif_pr.grid(row=1, column=3, sticky='w', padx=(6, 0), pady=2)

        ttk.Label(grp_awal, text="Total KPU Aktif (LK + PR):", font=('Arial', 9, 'bold')).grid(row=2, column=0, sticky='w', pady=2)
        lbl_aktif_total = ttk.Label(grp_awal, text="0", font=('Arial', 9, 'bold'), foreground='#003366')
        lbl_aktif_total.grid(row=2, column=1, sticky='w', padx=6, pady=2)

        # Group 2: Pemilih Baru & Ubah Data
        grp_baru = ttk.LabelFrame(tab_utama, text=" Pemilih Baru & Perbaikan Data (Ubah Data) ", padding="8 6")
        grp_baru.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(grp_baru, text="Pemilih Baru (LK):", font=('Arial', 9)).grid(row=0, column=0, sticky='w', pady=2)
        ent_baru_lk = ttk.Entry(grp_baru, width=14, font=('Arial', 9))
        ent_baru_lk.grid(row=0, column=1, sticky='w', padx=(6, 20), pady=2)

        ttk.Label(grp_baru, text="Pemilih Baru (PR):", font=('Arial', 9)).grid(row=0, column=2, sticky='w', pady=2)
        ent_baru_pr = ttk.Entry(grp_baru, width=14, font=('Arial', 9))
        ent_baru_pr.grid(row=0, column=3, sticky='w', padx=(6, 0), pady=2)

        ttk.Label(grp_baru, text="Total Pemilih Baru:", font=('Arial', 9, 'bold')).grid(row=1, column=0, sticky='w', pady=2)
        lbl_baru_total = ttk.Label(grp_baru, text="0", font=('Arial', 9, 'bold'), foreground='#006600')
        lbl_baru_total.grid(row=1, column=1, sticky='w', padx=6, pady=2)

        ttk.Label(grp_baru, text="Ubah Data (LK):", font=('Arial', 9)).grid(row=2, column=0, sticky='w', pady=2)
        ent_ubah_lk = ttk.Entry(grp_baru, width=14, font=('Arial', 9))
        ent_ubah_lk.grid(row=2, column=1, sticky='w', padx=(6, 20), pady=2)

        ttk.Label(grp_baru, text="Ubah Data (PR):", font=('Arial', 9)).grid(row=2, column=2, sticky='w', pady=2)
        ent_ubah_pr = ttk.Entry(grp_baru, width=14, font=('Arial', 9))
        ent_ubah_pr.grid(row=2, column=3, sticky='w', padx=(6, 0), pady=2)

        ttk.Label(grp_baru, text="Total Ubah Data:", font=('Arial', 9, 'bold')).grid(row=3, column=0, sticky='w', pady=2)
        lbl_ubah_total = ttk.Label(grp_baru, text="0", font=('Arial', 9, 'bold'), foreground='#555555')
        lbl_ubah_total.grid(row=3, column=1, sticky='w', padx=6, pady=2)

        # Group 3: Dasar Berita Acara / Catatan
        grp_catatan = ttk.LabelFrame(tab_utama, text=" Catatan Dasar Koreksi / Nomor Berita Acara ", padding="8 6")
        grp_catatan.pack(fill=tk.X, pady=(0, 2))

        ttk.Label(grp_catatan, text="Keterangan Dasar Perubahan (Saran Perbaikan / BA Pleno):", font=('Arial', 8, 'italic')).pack(anchor='w')
        ent_catatan = ttk.Entry(grp_catatan, font=('Arial', 9))
        ent_catatan.pack(fill=tk.X, pady=2)

        # --- TAB 2: RINCIAN TMS & DISABILITAS ---
        # Group TMS (8 Kategori)
        grp_tms = ttk.LabelFrame(tab_tms_dis, text=" Rincian 8 Kategori Pemilih TMS (Tidak Memenuhi Syarat) ", padding="8 6")
        grp_tms.pack(fill=tk.X, pady=(0, 6))

        tms_field_names = [
            ("Meninggal:", "meninggal"),
            ("Ganda:", "ganda"),
            ("Di Bawah Umur:", "umur"),
            ("Pindah Domisili:", "pindah"),
            ("WNA:", "wna"),
            ("TNI:", "tni"),
            ("Polri:", "polri"),
            ("TPS Tidak Sesuai:", "tps")
        ]
        tms_entries = []
        for i, (label_tms, _) in enumerate(tms_field_names):
            r = i // 2
            c_label = (i % 2) * 2
            c_entry = c_label + 1
            ttk.Label(grp_tms, text=label_tms, font=('Arial', 9)).grid(row=r, column=c_label, sticky='w', pady=2)
            e = ttk.Entry(grp_tms, width=12, font=('Arial', 9))
            e.grid(row=r, column=c_entry, sticky='w', padx=(4, 15), pady=2)
            tms_entries.append(e)

        ttk.Label(grp_tms, text="Total TMS (Semua Kategori):", font=('Arial', 9, 'bold')).grid(row=4, column=0, columnspan=2, sticky='w', pady=4)
        lbl_tms_total = ttk.Label(grp_tms, text="0", font=('Arial', 9, 'bold'), foreground='#A80000')
        lbl_tms_total.grid(row=4, column=2, sticky='w', pady=4)

        # Group Disabilitas (6 Kategori)
        grp_dis = ttk.LabelFrame(tab_tms_dis, text=" Rincian 6 Kategori Pemilih Disabilitas (Opsional) ", padding="8 6")
        grp_dis.pack(fill=tk.X, pady=(0, 2))

        dis_field_names = ["Fisik:", "Intelektual:", "Mental:", "Sensorik Wicara:", "Sensorik Rungu:", "Sensorik Netra:"]
        dis_entries = []
        for i, label_dis in enumerate(dis_field_names):
            r = i // 2
            c_label = (i % 2) * 2
            c_entry = c_label + 1
            ttk.Label(grp_dis, text=label_dis, font=('Arial', 9)).grid(row=r, column=c_label, sticky='w', pady=2)
            e = ttk.Entry(grp_dis, width=12, font=('Arial', 9))
            e.grid(row=r, column=c_entry, sticky='w', padx=(4, 15), pady=2)
            dis_entries.append(e)

        ttk.Label(grp_dis, text="Total Disabilitas:", font=('Arial', 9, 'bold')).grid(row=3, column=0, columnspan=2, sticky='w', pady=4)
        lbl_dis_total = ttk.Label(grp_dis, text="0", font=('Arial', 9, 'bold'), foreground='#003366')
        lbl_dis_total.grid(row=3, column=2, sticky='w', pady=4)

        # --- KOLOM KANAN: CARD REKONSILIASI REAL-TIME & AKSI KECAMATAN ---
        right_card = tk.LabelFrame(mid_f, text=" 📐 Simulasi Rekonsiliasi Form A (Live) ", font=('Arial', 9, 'bold'), padx=10, pady=10, bg='#F8F9FA')
        right_card.pack(side=tk.RIGHT, fill=tk.BOTH, expand=False)
        right_card.config(width=340)

        lbl_live_kec = tk.Label(right_card, text="KECAMATAN", font=('Arial', 11, 'bold'), fg='#003366', bg='#F8F9FA')
        lbl_live_kec.pack(anchor='w', pady=(0, 8))

        f_calc = tk.Frame(right_card, bg='#FFFFFF', relief=tk.SOLID, bd=1, padx=10, pady=8)
        f_calc.pack(fill=tk.X, pady=(0, 10))

        def make_calc_row(parent, lbl_txt, val_txt="", fg_color="#333333", is_bold=False):
            f_r = tk.Frame(parent, bg='#FFFFFF')
            f_r.pack(fill=tk.X, pady=1)
            f_style = ('Arial', 9, 'bold') if is_bold else ('Arial', 9)
            l = tk.Label(f_r, text=lbl_txt, font=f_style, fg=fg_color, bg='#FFFFFF')
            l.pack(side=tk.LEFT)
            v = tk.Label(f_r, text=val_txt, font=f_style, fg=fg_color, bg='#FFFFFF')
            v.pack(side=tk.RIGHT)
            return v

        v_c3 = make_calc_row(f_calc, "(+) Pemilih Awal (TW Lalu):", "0")
        v_tms = make_calc_row(f_calc, "(-) Total TMS:", "0", fg_color="#A80000")
        v_baru = make_calc_row(f_calc, "(+) Total Pemilih Baru:", "0", fg_color="#006600")

        div1 = tk.Frame(f_calc, height=1, bg='#CCCCCC')
        div1.pack(fill=tk.X, pady=4)

        v_forma = make_calc_row(f_calc, "(=) Hasil Form A (Hitungan BA):", "0", fg_color="#003366", is_bold=True)
        v_kpu = make_calc_row(f_calc, "(S) Sidalih KPU Aktif:", "0", fg_color="#333333", is_bold=True)

        div2 = tk.Frame(f_calc, height=1, bg='#CCCCCC')
        div2.pack(fill=tk.X, pady=4)

        v_diff = make_calc_row(f_calc, "(Δ) Selisih (KPU - Form A):", "0", is_bold=True)

        lbl_match_badge = tk.Label(
            right_card, text="KLOP (Sinkron)", font=('Arial', 11, 'bold'),
            fg='#006600', bg='#EAF7EA', padx=10, pady=5, relief=tk.SOLID, bd=1
        )
        lbl_match_badge.pack(fill=tk.X, pady=(0, 10))

        btn_apply_kec = tk.Button(
            right_card, text="✅ Terapkan Koreksi Kecamatan Ini", font=('Arial', 9, 'bold'),
            bg='#003366', fg='#FFFFFF', activebackground='#004080', activeforeground='#FFFFFF',
            relief=tk.RAISED, bd=2, pady=5, cursor='hand2'
        )
        btn_apply_kec.pack(fill=tk.X, pady=(0, 4))

        btn_reset_kec = tk.Button(
            right_card, text="🔄 Reset Kecamatan Ini ke Data Asli", font=('Arial', 8),
            bg='#E8E8E8', fg='#333333', relief=tk.GROOVE, pady=3, cursor='hand2'
        )
        btn_reset_kec.pack(fill=tk.X, pady=(0, 4))

        lbl_save_status = tk.Label(right_card, text="", font=('Arial', 8, 'italic'), fg='#006600', bg='#F8F9FA')
        lbl_save_status.pack(fill=tk.X)

        # Bagian Bawah: Ringkasan Tabel 12 Kecamatan
        bot_frame = ttk.Frame(main_body)
        bot_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 4))

        ttk.Label(bot_frame, text="Status Rekonsiliasi 12 Kecamatan Seluruh Wilayah:", font=('Arial', 9, 'bold')).pack(anchor='w', pady=(0, 2))

        cols_ov = ('No', 'Kecamatan', 'Pemilih Awal', 'Total TMS', 'Total Baru', 'Hasil Form A', 'KPU Aktif', 'Selisih', 'Status Form A', 'Status Revisi')
        tree_ov = ttk.Treeview(bot_frame, columns=cols_ov, show='headings', height=5)

        widths_ov = {
            'No': 35, 'Kecamatan': 130, 'Pemilih Awal': 95, 'Total TMS': 80,
            'Total Baru': 85, 'Hasil Form A': 100, 'KPU Aktif': 95,
            'Selisih': 65, 'Status Form A': 90, 'Status Revisi': 100
        }
        for c in cols_ov:
            tree_ov.heading(c, text=c)
            tree_ov.column(c, width=widths_ov.get(c, 80), anchor='center' if c in ('No', 'Selisih', 'Status Form A', 'Status Revisi') else ('w' if c == 'Kecamatan' else 'e'))

        sb_ov = ttk.Scrollbar(bot_frame, orient='vertical', command=tree_ov.yview)
        tree_ov.configure(yscrollcommand=sb_ov.set)
        tree_ov.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb_ov.pack(side=tk.RIGHT, fill=tk.Y)

        tree_ov.tag_configure('match', background='#FFFFFF')
        tree_ov.tag_configure('diff', background='#FDEAEA', foreground='#A80000')
        tree_ov.tag_configure('revised', background='#EBF3FB')

        # Action Bar Paling Bawah
        bbar = ttk.Frame(dlg, padding="10 8")
        bbar.pack(fill=tk.X)

        btn_save_snap = ttk.Button(bbar, text="💾 Simpan Snapshot Berkas Revisi (.pdpb)...", command=self.save_revision_snapshot)
        btn_save_snap.pack(side=tk.LEFT, padx=(0, 6))

        btn_add_tl = ttk.Button(bbar, text="📈 Daftarkan ke Timeline Komparasi", command=self.register_revision_to_timeline)
        btn_add_tl.pack(side=tk.LEFT, padx=(0, 6))

        def reset_all_in_dlg():
            self.reset_to_raw_data()
            populate_kec_data(selected_kec_var.get())
            refresh_tree_ov()

        btn_reset_all = ttk.Button(bbar, text="🔄 Reset Semua ke Asli Sidalih", command=reset_all_in_dlg)
        btn_reset_all.pack(side=tk.LEFT, padx=(0, 6))

        def close_dialog():
            self.render_all_tables()
            dlg.destroy()

        btn_close = ttk.Button(bbar, text="✅ Selesai & Perbarui Tampilan", command=close_dialog, style='Primary.TButton')
        btn_close.pack(side=tk.RIGHT)

        # Logika Helper Kalkulasi dan Pengisian Form
        def get_clean_int(val, default=0):
            try:
                s = str(val).replace(',', '').strip()
                return int(s) if s else default
            except ValueError:
                return default

        def update_live_calc(event=None):
            kec = selected_kec_var.get()
            lbl_live_kec.config(text=f"KECAMATAN: {kec}")

            c3_val = get_clean_int(ent_c3.get())

            tms_vals = [get_clean_int(e.get()) for e in tms_entries]
            tms_sum = sum(tms_vals)
            lbl_tms_total.config(text=f"{tms_sum:,}")

            b_lk = get_clean_int(ent_baru_lk.get())
            b_pr = get_clean_int(ent_baru_pr.get())
            baru_sum = b_lk + b_pr
            lbl_baru_total.config(text=f"{baru_sum:,}")

            u_lk = get_clean_int(ent_ubah_lk.get())
            u_pr = get_clean_int(ent_ubah_pr.get())
            ubah_sum = u_lk + u_pr
            lbl_ubah_total.config(text=f"{ubah_sum:,}")

            a_lk = get_clean_int(ent_aktif_lk.get())
            a_pr = get_clean_int(ent_aktif_pr.get())
            aktif_sum = a_lk + a_pr
            lbl_aktif_total.config(text=f"{aktif_sum:,}")

            dis_vals = [get_clean_int(e.get()) for e in dis_entries]
            dis_sum = sum(dis_vals)
            lbl_dis_total.config(text=f"{dis_sum:,}")

            hasil_fa = c3_val - tms_sum + baru_sum
            diff = aktif_sum - hasil_fa

            v_c3.config(text=f"{c3_val:,}")
            v_tms.config(text=f"- {tms_sum:,}")
            v_baru.config(text=f"+ {baru_sum:,}")
            v_forma.config(text=f"{hasil_fa:,}")
            v_kpu.config(text=f"{aktif_sum:,}")

            if diff == 0:
                v_diff.config(text="0 (Sinkron)", fg="#006600")
                lbl_match_badge.config(text="KLOP (Sinkron)", fg="#006600", bg="#EAF7EA")
            else:
                v_diff.config(text=f"{diff:+d}", fg="#A80000")
                lbl_match_badge.config(text=f"SELISIH ({diff:+d})", fg="#A80000", bg="#FDEAEA")

        def populate_kec_data(kec):
            if not kec:
                return
            selected_kec_var.set(kec)

            c3_val = self.pemilih_awal_dict.get(kec, 0)
            ent_c3.delete(0, tk.END)
            ent_c3.insert(0, str(c3_val))

            a_info = self.extracted_data.get('aktif', {}).get(kec, {})
            ent_aktif_lk.delete(0, tk.END)
            ent_aktif_lk.insert(0, str(a_info.get('lk', 0)))
            ent_aktif_pr.delete(0, tk.END)
            ent_aktif_pr.insert(0, str(a_info.get('pr', 0)))
            ent_tps.delete(0, tk.END)
            ent_tps.insert(0, str(a_info.get('tps', 0)))

            bu_info = self.extracted_data.get('baru_ubah', {}).get(kec, {})
            ent_baru_lk.delete(0, tk.END)
            ent_baru_lk.insert(0, str(bu_info.get('baru_lk', 0)))
            ent_baru_pr.delete(0, tk.END)
            ent_baru_pr.insert(0, str(bu_info.get('baru_pr', 0)))
            ent_ubah_lk.delete(0, tk.END)
            ent_ubah_lk.insert(0, str(bu_info.get('ubah_lk', 0)))
            ent_ubah_pr.delete(0, tk.END)
            ent_ubah_pr.insert(0, str(bu_info.get('ubah_pr', 0)))

            tms_list = self.extracted_data.get('tms', {}).get(kec, [0]*9)
            for i, ent in enumerate(tms_entries):
                ent.delete(0, tk.END)
                ent.insert(0, str(tms_list[i] if i < len(tms_list) else 0))

            dis_list = self.extracted_data.get('disabilitas', {}).get(kec, [0]*7)
            for i, ent in enumerate(dis_entries):
                ent.delete(0, tk.END)
                ent.insert(0, str(dis_list[i] if i < len(dis_list) else 0))

            ent_catatan.delete(0, tk.END)
            matching_hist = [h for h in self.correction_history if h.get('kecamatan') == kec]
            if matching_hist:
                ent_catatan.insert(0, matching_hist[-1].get('catatan', ''))
                lbl_status_badge.config(text="[Koreksi Pasca-Pleno]", fg="#003366", bg="#DDEEFF")
            else:
                lbl_status_badge.config(text="[Data Asli Sidalih]", fg="#006600", bg="#EAF7EA")

            lbl_save_status.config(text="")
            update_live_calc()

        def refresh_tree_ov():
            for item in tree_ov.get_children():
                tree_ov.delete(item)

            for idx, (kec, default_val) in enumerate(DEFAULT_KECAMATAN, 1):
                c3 = self.pemilih_awal_dict.get(kec, default_val)
                tms_list = self.extracted_data.get('tms', {}).get(kec, [0]*9)
                tms_sum = sum(tms_list[:8])
                bu_info = self.extracted_data.get('baru_ubah', {}).get(kec, {})
                baru_sum = bu_info.get('total_baru', 0)
                ak_info = self.extracted_data.get('aktif', {}).get(kec, {})
                aktif_sum = ak_info.get('total', 0)

                fa_res = c3 - tms_sum + baru_sum
                diff = aktif_sum - fa_res
                status_fa = "Klop" if diff == 0 else f"{diff:+d}"

                is_revised = any(h.get('kecamatan') == kec for h in self.correction_history)
                status_rev = "Dikoreksi" if is_revised else "Asli"

                tag = 'diff' if diff != 0 else ('revised' if is_revised else 'match')
                tree_ov.insert('', tk.END, values=(
                    idx, kec, f"{c3:,}", f"{tms_sum:,}", f"{baru_sum:,}",
                    f"{fa_res:,}", f"{aktif_sum:,}", f"{diff:+d}" if diff != 0 else "0",
                    status_fa, status_rev
                ), tags=(tag,))

        def apply_current_kec():
            kec = selected_kec_var.get()
            if not kec:
                return

            c3_val = get_clean_int(ent_c3.get())
            tps_val = get_clean_int(ent_tps.get())
            a_lk = get_clean_int(ent_aktif_lk.get())
            a_pr = get_clean_int(ent_aktif_pr.get())
            a_tot = a_lk + a_pr

            b_lk = get_clean_int(ent_baru_lk.get())
            b_pr = get_clean_int(ent_baru_pr.get())
            b_tot = b_lk + b_pr
            u_lk = get_clean_int(ent_ubah_lk.get())
            u_pr = get_clean_int(ent_ubah_pr.get())
            u_tot = u_lk + u_pr

            tms_vals = [get_clean_int(e.get()) for e in tms_entries]
            tms_tot = sum(tms_vals)
            tms_full = tms_vals + [tms_tot]

            dis_vals = [get_clean_int(e.get()) for e in dis_entries]
            dis_tot = sum(dis_vals)
            dis_full = dis_vals + [dis_tot]

            catatan = ent_catatan.get().strip() or "Koreksi Pasca-Pleno Rekapitulasi"

            self.pemilih_awal_dict[kec] = c3_val
            self.extracted_data['aktif'][kec] = {'tps': tps_val, 'lk': a_lk, 'pr': a_pr, 'total': a_tot}
            self.extracted_data['baru_ubah'][kec] = {
                'baru_lk': b_lk, 'baru_pr': b_pr, 'ubah_lk': u_lk, 'ubah_pr': u_pr,
                'total_baru': b_tot, 'total_ubah': u_tot
            }
            self.extracted_data['tms'][kec] = tms_full
            self.extracted_data['disabilitas'][kec] = dis_full

            self.correction_history = [h for h in self.correction_history if h.get('kecamatan') != kec]
            self.correction_history.append({
                "timestamp": datetime.now().isoformat(),
                "kecamatan": kec,
                "catatan": catatan,
                "pemilih_awal": c3_val,
                "tms_total": tms_tot,
                "baru_total": b_tot,
                "aktif_total": a_tot,
                "selisih": a_tot - (c3_val - tms_tot + b_tot)
            })
            self.is_data_revised = True

            lbl_status_badge.config(text="[Koreksi Pasca-Pleno]", fg="#003366", bg="#DDEEFF")
            lbl_save_status.config(text=f"✓ Tersimpan untuk {kec}", fg="#006600")
            refresh_tree_ov()
            self.render_all_tables()
            self.status_lbl.config(text=f"Koreksi pasca-pleno diterapkan untuk Kecamatan {kec}.", foreground='#006600')

        btn_apply_kec.config(command=apply_current_kec)

        def reset_current_kec():
            kec = selected_kec_var.get()
            if not kec or not self.raw_extracted_data:
                return

            if kec in self.raw_extracted_data.get('aktif', {}):
                self.extracted_data['aktif'][kec] = copy.deepcopy(self.raw_extracted_data['aktif'][kec])
            if kec in self.raw_extracted_data.get('baru_ubah', {}):
                self.extracted_data['baru_ubah'][kec] = copy.deepcopy(self.raw_extracted_data['baru_ubah'][kec])
            if kec in self.raw_extracted_data.get('tms', {}):
                self.extracted_data['tms'][kec] = copy.deepcopy(self.raw_extracted_data['tms'][kec])
            if kec in self.raw_extracted_data.get('disabilitas', {}):
                self.extracted_data['disabilitas'][kec] = copy.deepcopy(self.raw_extracted_data['disabilitas'][kec])
            if self.raw_pemilih_awal_dict and kec in self.raw_pemilih_awal_dict:
                self.pemilih_awal_dict[kec] = self.raw_pemilih_awal_dict[kec]

            self.correction_history = [h for h in self.correction_history if h.get('kecamatan') != kec]
            if not self.correction_history:
                self.is_data_revised = False

            populate_kec_data(kec)
            refresh_tree_ov()
            self.render_all_tables()
            lbl_save_status.config(text=f"✓ Dikembalikan ke data mentah", fg="#555555")

        btn_reset_kec.config(command=reset_current_kec)

        for e in [ent_c3, ent_tps, ent_aktif_lk, ent_aktif_pr, ent_baru_lk, ent_baru_pr, ent_ubah_lk, ent_ubah_pr] + tms_entries + dis_entries:
            e.bind('<KeyRelease>', update_live_calc)

        cb_kec.bind('<<ComboboxSelected>>', lambda evt: populate_kec_data(selected_kec_var.get()))

        def on_tree_ov_select(event):
            sel = tree_ov.selection()
            if sel:
                item_vals = tree_ov.item(sel[0], 'values')
                if len(item_vals) >= 2:
                    kec_clicked = item_vals[1]
                    populate_kec_data(kec_clicked)

        tree_ov.bind('<<TreeviewSelect>>', on_tree_ov_select)

        target_kec = default_kec if (default_kec and default_kec in kec_names) else kec_names[0]
        populate_kec_data(target_kec)
        refresh_tree_ov()

    def save_revision_snapshot(self, fn=None):
        """Menyimpan data revisi saat ini ke berkas snapshot mandiri (.pdpb / .json)."""
        if not self.extracted_data:
            messagebox.showwarning("Peringatan", "Belum ada data untuk disimpan sebagai snapshot!")
            return
        if not fn:
            periode_str = self.periode_entry.get().strip() if hasattr(self, 'periode_entry') else "TW3_2026"
            safe_p = "".join(c if c.isalnum() else "_" for c in periode_str.split('(')[0].strip())
            default_name = f"PDPB_Snapshot_Revisi_{safe_p}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdpb"
            fn = filedialog.asksaveasfilename(
                title="Simpan Snapshot Berkas Revisi PDPB",
                initialfile=default_name,
                defaultextension=".pdpb",
                filetypes=[("Snapshot PDPB Bawaslu (*.pdpb)", "*.pdpb"), ("File JSON (*.json)", "*.json"), ("Semua File (*.*)", "*.*")]
            )
        if not fn:
            return

        periode = self.periode_entry.get().strip() if hasattr(self, 'periode_entry') else "Triwulan III Tahun 2026"
        snapshot = {
            "version": "2.0",
            "type": "PDPB_REVISION_SNAPSHOT",
            "timestamp": datetime.now().isoformat(),
            "periode": periode,
            "label": f"Revisi Pasca-Pleno {periode.split('(')[0].strip()}",
            "is_data_revised": self.is_data_revised,
            "pemilih_awal_dict": self.pemilih_awal_dict,
            "extracted_data": self.extracted_data,
            "correction_history": self.correction_history,
            "audit_note": f"Snapshot revisi PDPB disimpan pada {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}"
        }
        try:
            with open(fn, 'w', encoding='utf-8') as f:
                json.dump(snapshot, f, indent=2, ensure_ascii=False)

            messagebox.showinfo(
                "Sukses",
                f"Snapshot berkas revisi PDPB berhasil disimpan ke:\n{fn}\n\nBerkas ini dapat dibuka kembali kapan saja secara mandiri tanpa memerlukan akses portal web Sidalih."
            )
            self.status_lbl.config(text=f"Snapshot revisi tersimpan: {os.path.basename(fn)}", foreground='#006600')

            try:
                parsed_summary = parse_dataset_summary(fn)
                abs_fn = os.path.abspath(fn)
                self.timeline_datasets = [d for d in self.timeline_datasets if os.path.abspath(d.get('file', '')) != abs_fn]
                self.timeline_datasets.append(parsed_summary)
                self.timeline_datasets.sort(key=lambda x: x.get('sort_key', (9999, 99)))
                self.refresh_timeline_ui()
            except Exception as ex_sync:
                print(f"Error sinkronisasi snapshot ke timeline: {ex_sync}")
        except Exception as e:
            messagebox.showerror("Error", f"Gagal menyimpan berkas snapshot:\n{e}")

    def load_revision_snapshot(self, fn):
        """Memuat berkas snapshot revisi (.pdpb / .json) ke dalam aplikasi."""
        try:
            with open(fn, 'r', encoding='utf-8') as f:
                snapshot = json.load(f)

            self.current_file = fn
            self.file_entry.delete(0, tk.END)
            self.file_entry.insert(0, fn)

            self.extracted_data = snapshot.get('extracted_data', {})
            self.pemilih_awal_dict = snapshot.get('pemilih_awal_dict', {kec: val for kec, val in DEFAULT_KECAMATAN})
            self.correction_history = snapshot.get('correction_history', [])
            self.is_data_revised = snapshot.get('is_data_revised', True)

            if not self.raw_extracted_data:
                self.raw_extracted_data = copy.deepcopy(self.extracted_data)
                self.raw_pemilih_awal_dict = copy.deepcopy(self.pemilih_awal_dict)

            periode = snapshot.get('periode', '')
            if periode and hasattr(self, 'periode_entry'):
                self.periode_entry.delete(0, tk.END)
                self.periode_entry.insert(0, periode)

            self.render_all_tables()
            self.btn_export.config(state=tk.NORMAL, bg='#107C41', fg='#FFFFFF')
            self.status_lbl.config(
                text=f"Berhasil memuat Snapshot Revisi: {os.path.basename(fn)} | {len(self.extracted_data.get('aktif', {}))} Kecamatan dimuat.",
                foreground='#006600'
            )

            try:
                parsed_summary = parse_dataset_summary(fn)
                abs_fn = os.path.abspath(fn)
                if not any(os.path.abspath(d.get('file', '')) == abs_fn for d in self.timeline_datasets):
                    self.timeline_datasets.append(parsed_summary)
                    self.timeline_datasets.sort(key=lambda x: x.get('sort_key', (9999, 99)))
                self.scan_folder_for_sidalih(notify=False)
                self.refresh_timeline_ui()
            except Exception as ex_sync:
                print(f"Sinkronisasi timeline error: {ex_sync}")
        except Exception as e:
            messagebox.showerror("Error", f"Gagal membaca berkas snapshot PDPB:\n{e}")
            self.status_lbl.config(text=f"Error saat membaca snapshot: {e}", foreground='#A80000')

    def reset_to_raw_data(self):
        """Mengembalikan data yang dimuat ke kondisi asli mentah dari file Sidalih awal."""
        if not self.raw_extracted_data:
            messagebox.showinfo("Info", "Data saat ini sudah merupakan data asli Sidalih.")
            return

        confirm = messagebox.askyesno(
            "Konfirmasi Reset Data",
            "Apakah Anda yakin ingin membatalkan semua koreksi dan mengembalikan seluruh angka ke data mentah Sidalih?"
        )
        if not confirm:
            return

        self.extracted_data = copy.deepcopy(self.raw_extracted_data)
        if self.raw_pemilih_awal_dict:
            self.pemilih_awal_dict = copy.deepcopy(self.raw_pemilih_awal_dict)
        self.is_data_revised = False
        self.correction_history = []
        self.render_all_tables()
        self.status_lbl.config(text="Seluruh data telah di-reset ke angka asli berkas Sidalih.", foreground='#003366')
        messagebox.showinfo("Reset Selesai", "Semua angka telah dikembalikan ke data mentah berkas Sidalih awal.")

    def register_revision_to_timeline(self):
        """Mendaftarkan kondisi data revisi saat ini secara langsung ke timeline komparasi multi-periode."""
        if not self.extracted_data:
            messagebox.showwarning("Peringatan", "Belum ada data untuk didaftarkan ke timeline!")
            return

        periode = self.periode_entry.get().strip() if hasattr(self, 'periode_entry') else "Triwulan III Tahun 2026"
        lbl = f"Pasca-Koreksi {periode.split('(')[0].strip()}"

        total_kpu = sum(d.get('total', 0) for d in self.extracted_data.get('aktif', {}).values())
        tot_lk = sum(d.get('lk', 0) for d in self.extracted_data.get('aktif', {}).values())
        tot_pr = sum(d.get('pr', 0) for d in self.extracted_data.get('aktif', {}).values())
        tot_tps = sum(d.get('tps', 0) for d in self.extracted_data.get('aktif', {}).values())
        tot_baru = sum(d.get('total_baru', 0) for d in self.extracted_data.get('baru_ubah', {}).values())
        tot_ubah = sum(d.get('total_ubah', 0) for d in self.extracted_data.get('baru_ubah', {}).values())
        tot_tms = sum(sum(t[:8]) for t in self.extracted_data.get('tms', {}).values())
        tot_meninggal = sum(t[0] for t in self.extracted_data.get('tms', {}).values() if len(t) > 0)
        tot_pindah = sum(t[3] for t in self.extracted_data.get('tms', {}).values() if len(t) > 3)
        tot_ganda = sum(t[1] for t in self.extracted_data.get('tms', {}).values() if len(t) > 1)
        tot_disabilitas = sum(sum(d[:6]) for d in self.extracted_data.get('disabilitas', {}).values())

        per_kec = {}
        for kec, _ in DEFAULT_KECAMATAN:
            ak = self.extracted_data.get('aktif', {}).get(kec, {})
            tm = self.extracted_data.get('tms', {}).get(kec, [0]*9)
            bu = self.extracted_data.get('baru_ubah', {}).get(kec, {})
            per_kec[kec] = {
                'total_kpu': ak.get('total', 0),
                'lk': ak.get('lk', 0),
                'pr': ak.get('pr', 0),
                'tps': ak.get('tps', 0),
                'total_tms': sum(tm[:8]),
                'meninggal': tm[0] if len(tm) > 0 else 0,
                'ganda': tm[1] if len(tm) > 1 else 0,
                'pindah': tm[3] if len(tm) > 3 else 0,
                'total_baru': bu.get('total_baru', 0),
                'total_ubah': bu.get('total_ubah', 0)
            }

        ref_file = self.current_file or 'Revisi_Pasca_Pleno.pdpb'
        dataset_summary = {
            'file': ref_file,
            'is_baseline': False,
            'label': lbl,
            'tahapan': periode,
            'sort_key': get_period_sort_key(lbl, ref_file),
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
            'data': self.extracted_data
        }

        self.timeline_datasets = [d for d in self.timeline_datasets if d.get('label') != lbl]
        self.timeline_datasets.append(dataset_summary)
        self.timeline_datasets.sort(key=lambda x: x.get('sort_key', (9999, 99)))
        self.refresh_timeline_ui()
        messagebox.showinfo(
            "Sukses",
            f"Data revisi berhasil didaftarkan ke Repositori Timeline sebagai:\n'{lbl}'\n\nAnda dapat langsung membandingkan kondisi 'Sebelum Koreksi' vs 'Sesudah Tindak Lanjut' di Tab 8 Komparasi!"
        )

    def render_all_tables(self):
        """Memperbarui semua tampilan tabel, KPI Cards, grafik Matplotlib, dan analisis."""
        if not self.extracted_data:
            return

        # 1. Clear Trees
        for item in self.tree_forma.get_children():
            self.tree_forma.delete(item)
        for item in self.tree_kpu_tms.get_children():
            self.tree_kpu_tms.delete(item)
        for item in self.tree_kpu_disabilitas.get_children():
            self.tree_kpu_disabilitas.delete(item)
        for item in self.tree_kpu_baru.get_children():
            self.tree_kpu_baru.delete(item)

        # 2. Render Form A & Variables
        tot_c3 = 0
        tot_meninggal = 0
        tot_ganda = 0
        tot_pindah = 0
        tot_tms = 0
        tot_baru = 0
        tot_baru_lk = 0
        tot_baru_pr = 0
        tot_ubah = 0
        tot_ubah_lk = 0
        tot_ubah_pr = 0
        tot_hasil = 0
        tot_kpu = 0
        tot_diff = 0
        tot_tps = 0
        tot_lk = 0
        tot_pr = 0

        discrepancies = []
        kec_names = []
        per_kec = {}

        for idx, (kec, default_val) in enumerate(DEFAULT_KECAMATAN, 1):
            c3 = self.pemilih_awal_dict.get(kec, default_val)

            # TMS
            tms_list = self.extracted_data['tms'].get(kec, [0]*9)
            meninggal = tms_list[0] if len(tms_list) > 0 else 0
            ganda = tms_list[1] if len(tms_list) > 1 else 0
            pindah = tms_list[3] if len(tms_list) > 3 else 0
            tms_val = sum(tms_list[:8])

            # Baru & Ubah
            baru_dict = self.extracted_data['baru_ubah'].get(kec, {})
            b_lk = baru_dict.get('baru_lk', 0)
            b_pr = baru_dict.get('baru_pr', 0)
            baru_val = baru_dict.get('total_baru', 0)
            u_lk = baru_dict.get('ubah_lk', 0)
            u_pr = baru_dict.get('ubah_pr', 0)
            ubah_val = baru_dict.get('total_ubah', 0)

            # Disabilitas
            dis_list = self.extracted_data['disabilitas'].get(kec, [0]*7)

            # KPU Aktif & TPS
            a_dict = self.extracted_data['aktif'].get(kec, {})
            kpu_aktif = a_dict.get('total', 0)
            tps_count = a_dict.get('tps', 0)
            lk_count = a_dict.get('lk', 0)
            pr_count = a_dict.get('pr', 0)

            hasil_form_a = c3 - tms_val + baru_val
            diff = kpu_aktif - hasil_form_a
            status = "Klop" if diff == 0 else f"{diff:+d}"

            tag = 'match' if diff == 0 else 'diff'
            if diff != 0:
                discrepancies.append((kec, diff, c3, kpu_aktif, tms_val, baru_val))

            self.tree_forma.insert('', tk.END, values=(
                idx, kec, f"{c3:,}", f"{meninggal:,}", f"{ganda:,}", f"{pindah:,}",
                f"{tms_val:,}", f"{baru_val:,}", f"{hasil_form_a:,}", f"{kpu_aktif:,}",
                f"{diff:+d}" if diff != 0 else "0", status
            ), tags=(tag,))

            tot_c3 += c3
            tot_meninggal += meninggal
            tot_ganda += ganda
            tot_pindah += pindah
            tot_tms += tms_val
            tot_baru += baru_val
            tot_baru_lk += b_lk
            tot_baru_pr += b_pr
            tot_ubah += ubah_val
            tot_ubah_lk += u_lk
            tot_ubah_pr += u_pr
            tot_hasil += hasil_form_a
            tot_kpu += kpu_aktif
            tot_diff += diff
            tot_tps += tps_count
            tot_lk += lk_count
            tot_pr += pr_count

            kec_names.append(kec)
            per_kec[kec] = {
                'c3': c3,
                'tms_list': tms_list,
                'tms_sum': tms_val,
                'baru_lk': b_lk, 'baru_pr': b_pr, 'total_baru': baru_val,
                'ubah_lk': u_lk, 'ubah_pr': u_pr, 'total_ubah': ubah_val,
                'hasil_form_a': hasil_form_a,
                'total_kpu': kpu_aktif, 'tps': tps_count, 'lk': lk_count, 'pr': pr_count,
                'diff': diff,
                'dis_list': dis_list,
                'net_growth': baru_val - tms_val
            }

        # Total Row Form A
        tot_status = "Sesuai" if not discrepancies else f"{len(discrepancies)} Kec Selisih"
        self.tree_forma.insert('', tk.END, values=(
            '', 'JUMLAH TOTAL', f"{tot_c3:,}", f"{tot_meninggal:,}", f"{tot_ganda:,}",
            f"{tot_pindah:,}", f"{tot_tms:,}", f"{tot_baru:,}", f"{tot_hasil:,}",
            f"{tot_kpu:,}", f"{tot_diff:+d}" if tot_diff != 0 else "0", tot_status
        ), tags=('total',))

        # 3. Render TMS Table
        tot_tms_cats = [0]*9
        for kec, _ in DEFAULT_KECAMATAN:
            t = self.extracted_data['tms'].get(kec, [0]*9)
            row_sum = sum(t[:8])
            self.tree_kpu_tms.insert('', tk.END, values=(
                kec, f"{t[0]:,}", f"{t[1]:,}", f"{t[2]:,}", f"{t[3]:,}",
                f"{t[4]:,}", f"{t[5]:,}", f"{t[6]:,}", f"{t[7]:,}", f"{row_sum:,}"
            ))
            for i in range(8):
                tot_tms_cats[i] += t[i]
            tot_tms_cats[8] += row_sum

        self.tree_kpu_tms.insert('', tk.END, values=(
            'JUMLAH TOTAL', f"{tot_tms_cats[0]:,}", f"{tot_tms_cats[1]:,}", f"{tot_tms_cats[2]:,}",
            f"{tot_tms_cats[3]:,}", f"{tot_tms_cats[4]:,}", f"{tot_tms_cats[5]:,}",
            f"{tot_tms_cats[6]:,}", f"{tot_tms_cats[7]:,}", f"{tot_tms_cats[8]:,}"
        ), tags=('total',))

        # 4. Render Disabilitas Table
        tot_dis_cats = [0]*7
        for kec, _ in DEFAULT_KECAMATAN:
            d = self.extracted_data['disabilitas'].get(kec, [0]*7)
            row_sum = sum(d[:6])
            self.tree_kpu_disabilitas.insert('', tk.END, values=(
                kec, f"{d[0]:,}", f"{d[1]:,}", f"{d[2]:,}", f"{d[3]:,}",
                f"{d[4]:,}", f"{d[5]:,}", f"{row_sum:,}"
            ))
            for i in range(6):
                tot_dis_cats[i] += d[i]
            tot_dis_cats[6] += row_sum

        self.tree_kpu_disabilitas.insert('', tk.END, values=(
            'JUMLAH TOTAL', f"{tot_dis_cats[0]:,}", f"{tot_dis_cats[1]:,}", f"{tot_dis_cats[2]:,}",
            f"{tot_dis_cats[3]:,}", f"{tot_dis_cats[4]:,}", f"{tot_dis_cats[5]:,}", f"{tot_dis_cats[6]:,}"
        ), tags=('total',))

        # 5. Render Baru & Ubah Table
        tot_b_lk = 0; tot_b_pr = 0; tot_b_all = 0
        tot_u_lk = 0; tot_u_pr = 0; tot_u_all = 0
        for kec, _ in DEFAULT_KECAMATAN:
            b = self.extracted_data['baru_ubah'].get(kec, {})
            b_lk = b.get('baru_lk', 0); b_pr = b.get('baru_pr', 0); b_all = b.get('total_baru', 0)
            u_lk = b.get('ubah_lk', 0); u_pr = b.get('ubah_pr', 0); u_all = b.get('total_ubah', 0)
            self.tree_kpu_baru.insert('', tk.END, values=(
                kec, f"{b_lk:,}", f"{b_pr:,}", f"{b_all:,}", f"{u_lk:,}", f"{u_pr:,}", f"{u_all:,}"
            ))
            tot_b_lk += b_lk; tot_b_pr += b_pr; tot_b_all += b_all
            tot_u_lk += u_lk; tot_u_pr += u_pr; tot_u_all += u_all

        self.tree_kpu_baru.insert('', tk.END, values=(
            'JUMLAH TOTAL', f"{tot_b_lk:,}", f"{tot_b_pr:,}", f"{tot_b_all:,}",
            f"{tot_u_lk:,}", f"{tot_u_pr:,}", f"{tot_u_all:,}"
        ), tags=('total',))

        # 6. Save Aggregated Stats
        self.summary_stats = {
            'tot_c3': tot_c3,
            'tot_meninggal': tot_meninggal,
            'tot_ganda': tot_ganda,
            'tot_pindah': tot_pindah,
            'tot_tms': tot_tms,
            'tot_baru': tot_baru,
            'tot_baru_lk': tot_baru_lk,
            'tot_baru_pr': tot_baru_pr,
            'tot_ubah': tot_ubah,
            'tot_ubah_lk': tot_ubah_lk,
            'tot_ubah_pr': tot_ubah_pr,
            'tot_hasil': tot_hasil,
            'tot_kpu': tot_kpu,
            'tot_diff': tot_diff,
            'tot_lk': tot_lk,
            'tot_pr': tot_pr,
            'tot_tps': tot_tps,
            'discrepancies': discrepancies,
            'tot_tms_cats': tot_tms_cats,
            'tot_dis_cats': tot_dis_cats,
            'kec_names': kec_names,
            'per_kec': per_kec,
        }

        # 7. Update Slicer Combobox Values
        cur_sel = self.combo_slicer.get()
        new_vals = ['SEMUA KECAMATAN (KABUPATEN)'] + kec_names
        self.combo_slicer['values'] = new_vals
        if cur_sel in new_vals:
            self.combo_slicer.set(cur_sel)
        else:
            self.combo_slicer.current(0)

        # 8. Update Dashboard Cards & Visuals
        self.update_dashboard_view()

        # 9. Generate Narasi Saran Perbaikan
        self.generate_narasi(tot_c3, tot_tms, tot_baru, tot_hasil, tot_kpu, tot_diff, discrepancies)

        # 10. Generate Laporan Analisis Eksekutif
        self.generate_laporan_eksekutif()

    def reset_dashboard_filters(self):
        """Mereset filter Slicer dan Sudut Pandang kembali ke default Kabupaten."""
        self.combo_slicer.current(0)
        self.combo_view.current(0)
        self.update_dashboard_view()

    def export_dashboard_png(self):
        """Mengekspor gambar grafik dashboard saat ini ke format PNG resolusi tinggi."""
        if not hasattr(self, 'fig') or not self.fig:
            return
        selected_kec = self.combo_slicer.get() if hasattr(self, 'combo_slicer') else "KABUPATEN"
        safe_name = selected_kec.replace(" ", "_").replace("(", "").replace(")", "")
        fn = filedialog.asksaveasfilename(
            title="Simpan Grafik Dashboard sebagai Gambar (PNG)",
            defaultextension=".png",
            filetypes=[("PNG Image", "*.png"), ("JPEG Image", "*.jpg;*.jpeg"), ("PDF Document", "*.pdf")],
            initialfile=f"Dashboard_PDPB_Tojo_Una_Una_{safe_name}.png"
        )
        if fn:
            try:
                self.fig.savefig(fn, dpi=200, bbox_inches='tight', facecolor=self.fig.get_facecolor())
                messagebox.showinfo("Sukses", f"Grafik dashboard berhasil disimpan ke:\n{fn}")
            except Exception as e:
                messagebox.showerror("Error", f"Gagal menyimpan gambar:\n{e}")

    def update_dashboard_view(self):
        """Memperbarui Kartu KPI dan Kanvas Grafik sesuai pilihan Slicer dan Sudut Pandang."""
        if not hasattr(self, 'summary_stats') or not self.summary_stats:
            return

        st = self.summary_stats
        selected_kec = self.combo_slicer.get() if hasattr(self, 'combo_slicer') else "SEMUA KECAMATAN (KABUPATEN)"
        selected_view = self.combo_view.get() if hasattr(self, 'combo_view') else "1. Audit Selisih & Mutasi Pemilih"

        # 1. Update 6 KPI Cards
        if "4." in selected_view:
            slice_data = self.get_active_timeline_slice()
            if len(slice_data) >= 2:
                base_d = slice_data[0]
                target_d = slice_data[-1]
                N = len(slice_data)

                if selected_kec == "SEMUA KECAMATAN (KABUPATEN)":
                    y_pts = [d['total_kpu'] for d in slice_data]
                    d_net = target_d['total_kpu'] - base_d['total_kpu']
                    pct_net = (d_net / base_d['total_kpu'] * 100) if base_d['total_kpu'] > 0 else 0
                    cqgr = (((target_d['total_kpu'] / base_d['total_kpu']) ** (1.0 / max(1, N - 1))) - 1.0) * 100 if base_d['total_kpu'] > 0 else 0
                    m, c, r2, s_yx = calculate_ols_regression(list(range(N)), y_pts)
                    proj_next = int(round(m * N + c))

                    self.kpi_aktif.update_card(
                        f"{target_d['total_kpu']:,}",
                        f"Periode Terkini: {target_d['label']}",
                        text_color="#1F497D", border_color="#1F497D"
                    )
                    b_col = "#2E7D32" if d_net >= 0 else "#C62828"
                    self.kpi_baru.update_card(
                        f"{d_net:+d}",
                        f"Laju Kumulatif: {pct_net:+.2f}% ({base_d['label']} → {target_d['label']})",
                        text_color=b_col, border_color=b_col
                    )
                    self.kpi_tms.update_card(
                        f"{cqgr:+.2f}%",
                        f"Laju Kuartalan Rata-rata (CQGR)",
                        text_color="#0288D1", border_color="#0288D1"
                    )
                    self.kpi_disabilitas.update_card(
                        f"{target_d['tot_baru']:,}",
                        f"Pemilih Baru Masuk ({target_d['label']})",
                        text_color="#2E7D32", border_color="#2E7D32"
                    )
                    self.kpi_ubah.update_card(
                        f"{target_d['tot_tms']:,}",
                        f"Pemilih TMS Dieliminasi ({target_d['label']})",
                        text_color="#C62828", border_color="#C62828"
                    )
                    self.kpi_audit.update_card(
                        f"{proj_next:,}",
                        f"Proyeksi Kuartal T+1 (Regresi OLS R²: {r2:.2f})",
                        text_color="#6A1B9A", border_color="#6A1B9A"
                    )
                else:
                    # Single Kecamatan View 4
                    y_pts = [d['per_kec'].get(selected_kec, {}).get('aktif', 0) for d in slice_data]
                    kb = base_d['per_kec'].get(selected_kec, {})
                    kt = target_d['per_kec'].get(selected_kec, {})
                    a_base = kb.get('aktif', 0)
                    a_targ = kt.get('aktif', 0)
                    d_net = a_targ - a_base
                    pct_net = (d_net / a_base * 100) if a_base > 0 else 0
                    m, c, r2, s_yx = calculate_ols_regression(list(range(N)), y_pts)
                    proj_next = int(round(m * N + c))

                    self.kpi_aktif.update_card(
                        f"{a_targ:,}",
                        f"Pemilih Terkini {selected_kec}",
                        text_color="#1F497D", border_color="#1F497D"
                    )
                    b_col = "#2E7D32" if d_net >= 0 else "#C62828"
                    self.kpi_baru.update_card(
                        f"{d_net:+d}",
                        f"Pertumbuhan Bersih ({pct_net:+.2f}%)",
                        text_color=b_col, border_color=b_col
                    )
                    tps_c = kt.get('tps', 0)
                    beban_t = (a_targ / max(1, tps_c)) if tps_c > 0 else 0
                    t_col = "#C62828" if beban_t >= 480 else "#0288D1"
                    self.kpi_tms.update_card(
                        f"{beban_t:.1f}/TPS",
                        f"Kapasitas Beban ({tps_c} TPS)",
                        text_color=t_col, border_color=t_col
                    )
                    self.kpi_disabilitas.update_card(
                        f"{kt.get('baru', 0):,}",
                        f"Pemilih Baru Masuk",
                        text_color="#2E7D32", border_color="#2E7D32"
                    )
                    self.kpi_ubah.update_card(
                        f"{kt.get('tms', 0):,}",
                        f"Pemilih TMS Dieliminasi",
                        text_color="#C62828", border_color="#C62828"
                    )
                    self.kpi_audit.update_card(
                        f"{proj_next:,}",
                        f"Proyeksi T+1 Kec. {selected_kec} (R²: {r2:.2f})",
                        text_color="#6A1B9A", border_color="#6A1B9A"
                    )
        elif "5." in selected_view:
            # Sudut Pandang 5: Peringkat Volatilitas & Dinamika Mutasi Wilayah
            slice_data = self.get_active_timeline_slice()
            vol_data = self.calculate_volatility_dataset(slice_data if len(slice_data) >= 2 else None)

            if selected_kec == "SEMUA KECAMATAN (KABUPATEN)":
                if vol_data:
                    sorted_vol = sorted(vol_data.items(), key=lambda x: x[1]['churn_rate'], reverse=True)
                    top_k, top_d = sorted_vol[0]
                    tot_aktif = sum(d['aktif'] for _, d in sorted_vol)
                    tot_mutasi = sum(d['gross_mutasi'] for _, d in sorted_vol)
                    tot_aktivitas = sum(d['total_aktivitas'] for _, d in sorted_vol)
                    kab_churn = (tot_mutasi / max(1, tot_aktif)) * 100
                    high_count = sum(1 for _, d in sorted_vol if d['tier_code'] == 'HIGH')
                    tot_baru = sum(d['baru'] for _, d in sorted_vol)
                    tot_tms = sum(d['tms'] for _, d in sorted_vol)
                    turnover_r = tot_baru / max(1, tot_tms)

                    self.kpi_aktif.update_card(
                        f"{top_k}",
                        f"Kec. Ter-Volatil: {top_d['churn_rate']:.2f}% ({top_d['gross_mutasi']:,} mutasi)",
                        text_color="#C62828", border_color="#C62828"
                    )
                    self.kpi_baru.update_card(
                        f"{kab_churn:.2f}%",
                        f"Rerata Volatilitas Kabupaten ({tot_mutasi:,} mutasi kotor)",
                        text_color="#1F497D", border_color="#1F497D"
                    )
                    self.kpi_tms.update_card(
                        f"{tot_aktivitas:,}",
                        f"Total Beban Aktivitas (Baru+TMS+Ubah)",
                        text_color="#6A1B9A", border_color="#6A1B9A"
                    )
                    self.kpi_disabilitas.update_card(
                        f"{high_count} Wilayah",
                        f"Kategori Volatilitas Tinggi / Kritis",
                        text_color="#C62828", border_color="#C62828"
                    )
                    self.kpi_ubah.update_card(
                        f"{turnover_r:.2f}x",
                        f"Rasio Inflow/Outflow ({tot_baru:,} Baru vs {tot_tms:,} TMS)",
                        text_color="#2E7D32" if turnover_r >= 1.0 else "#C62828",
                        border_color="#2E7D32" if turnover_r >= 1.0 else "#C62828"
                    )
                    self.kpi_audit.update_card(
                        f"{top_d['quadrant']}",
                        f"Tipologi Dinamika Wilayah Teratas",
                        text_color="#0288D1", border_color="#0288D1"
                    )

                    if hasattr(self, 'lbl_verdict_headline') and hasattr(self, 'lbl_verdict_body'):
                        top3_str = ", ".join([k for k, _ in sorted_vol[:3]])
                        self.lbl_verdict_headline.config(
                            text=f"STATUS KABUPATEN: Rerata Volatilitas {kab_churn:.2f}% | Titik Rawan Tertinggi: {top3_str}",
                            fg='#0F2C59'
                        )
                        self.lbl_verdict_body.config(
                            text="VERDICT PENGAWASAN BAWASLU:\n"
                                 "• Kuadran 1 (Ekspansif Dinamis): Fokuskan uji petik faktual door-to-door pada pemilih baru & pemula guna mencegah potensi pemilih ganda.\n"
                                 "• Kuadran 2 (Pembersihan Agresif): Audit fisik seluruh surat kematian dan pindah keluar untuk mencegah pencoretan hak pilih tidak sah.\n"
                                 "• Kuadran 4 (Konsolidasi Stabil): Dinamika wilayah stabil terkendali, lakukan pengawasan berkala sesuai tahapan reguler."
                        )
            else:
                # Single Kecamatan
                kd = vol_data.get(selected_kec)
                if kd:
                    sorted_vol = sorted(vol_data.items(), key=lambda x: x[1]['churn_rate'], reverse=True)
                    rank_idx = next((i for i, (k, _) in enumerate(sorted_vol, 1) if k == selected_kec), 1)

                    self.kpi_aktif.update_card(
                        f"Rank #{rank_idx} dari 12",
                        f"Peringkat Volatilitas: {selected_kec}",
                        text_color=kd['color'], border_color=kd['color']
                    )
                    self.kpi_baru.update_card(
                        f"{kd['churn_rate']:.2f}%",
                        f"Tingkat Volatilitas Mutasi Kotor",
                        text_color=kd['color'], border_color=kd['color']
                    )
                    self.kpi_tms.update_card(
                        f"{kd['gross_mutasi']:,}",
                        f"Total Mutasi (Baru: {kd['baru']:,} | TMS: {kd['tms']:,})",
                        text_color="#1F497D", border_color="#1F497D"
                    )
                    self.kpi_disabilitas.update_card(
                        f"{kd['total_aktivitas']:,}",
                        f"Total Aktivitas (Termasuk Ubah: {kd['ubah']:,})",
                        text_color="#6A1B9A", border_color="#6A1B9A"
                    )
                    self.kpi_ubah.update_card(
                        f"{kd['net_growth_pct']:+.2f}%",
                        f"Pertumbuhan Bersih ({kd['delta_aktif']:+d} Pemilih)",
                        text_color="#2E7D32" if kd['delta_aktif'] >= 0 else "#C62828",
                        border_color="#2E7D32" if kd['delta_aktif'] >= 0 else "#C62828"
                    )
                    self.kpi_audit.update_card(
                        f"{kd['quadrant']}",
                        f"{kd['tier']}",
                        text_color=kd['color'], border_color=kd['color']
                    )

                    if hasattr(self, 'lbl_verdict_headline') and hasattr(self, 'lbl_verdict_body'):
                        q_c = kd.get('q_code', 'Q4')
                        q_n = kd.get('quadrant', 'Konsolidasi Stabil')
                        self.lbl_verdict_headline.config(
                            text=f"KECAMATAN {selected_kec} | RANK #{rank_idx} DARI 12 | KUADRAN {q_c}: {q_n.upper()} ({kd['tier']})",
                            fg=kd['color']
                        )
                        if q_c == 'Q1':
                            v_text = (f"VERDICT PENGAWASAN BAWASLU (KUADRAN 1 - EKSPANSIF DINAMIS):\n"
                                      f"Kecamatan {selected_kec} mengalami perputaran kotor sangat tinggi ({kd['churn_rate']:.2f}%) dengan penambahan {kd['baru']:,} pemilih baru. "
                                      f"ARAHAN AUDIT: Prioritaskan uji petik faktual door-to-door terhadap dokumen KTP-el pemilih baru untuk memverifikasi keabsahan umur dan mencegah potensi pemilih ganda.")
                        elif q_c == 'Q2':
                            v_text = (f"VERDICT PENGAWASAN BAWASLU (KUADRAN 2 - PEMBERSIHAN AGRESIF):\n"
                                      f"Kecamatan {selected_kec} mengalami perputaran tinggi didominasi pengurangan {kd['tms']:,} pemilih TMS. "
                                      f"ARAHAN AUDIT: Lakukan audit investigatif terhadap seluruh Surat Keterangan Kematian dan bukti pindah domisili guna menjamin tidak adanya hak pilih yang dicoret tanpa dasar hukum yang sah.")
                        elif q_c == 'Q3':
                            v_text = (f"VERDICT PENGAWASAN BAWASLU (KUADRAN 3 - EROSI PASIF):\n"
                                      f"Kecamatan {selected_kec} mengalami penyusutan pemilih ({kd['net_growth_pct']:+.2f}%) dengan tingkat perputaran rendah ({kd['churn_rate']:.2f}%). "
                                      f"ARAHAN AUDIT: Pantau potensi depopulasi, migrasi musiman, dan telusuri laporan kematian warga yang belum tercatat bersama aparat desa setempat.")
                        else:
                            v_text = (f"VERDICT PENGAWASAN BAWASLU (KUADRAN 4 - KONSOLIDASI STABIL):\n"
                                      f"Kecamatan {selected_kec} berada dalam kondisi demografis stabil ({kd['churn_rate']:.2f}% volatilitas, net {kd['net_growth_pct']:+.2f}%). "
                                      f"ARAHAN AUDIT: Tingkat kerawanan rendah. Lakukan pengawasan rutin dan verifikasi kepatuhan administrasi pleno KPU.")
                        self.lbl_verdict_body.config(text=v_text)
        else:
            # View 1, 2, 3 Single-Dataset Perspective
            if selected_kec == "SEMUA KECAMATAN (KABUPATEN)":
                avg_tps = (st['tot_kpu'] / st['tot_tps']) if st['tot_tps'] > 0 else 0
                self.kpi_aktif.update_card(
                    f"{st['tot_kpu']:,}",
                    f"Lk: {st['tot_lk']:,} | Pr: {st['tot_pr']:,} ({st['tot_tps']} TPS, {avg_tps:.0f}/TPS)",
                    text_color="#1F497D", border_color="#1F497D"
                )
                self.kpi_baru.update_card(
                    f"{st['tot_baru']:,}",
                    f"Lk: {st['tot_baru_lk']:,} | Pr: {st['tot_baru_pr']:,} (Pemilih Masuk)",
                    text_color="#2E7D32", border_color="#2E7D32"
                )
                self.kpi_tms.update_card(
                    f"{st['tot_tms']:,}",
                    f"Pindah: {st['tot_pindah']:,} | Mati: {st['tot_meninggal']:,} | Ganda: {st['tot_ganda']:,}",
                    text_color="#C62828", border_color="#C62828"
                )
                dis_pct = (st['tot_dis_cats'][6] / st['tot_kpu'] * 100) if st['tot_kpu'] > 0 else 0
                self.kpi_disabilitas.update_card(
                    f"{st['tot_dis_cats'][6]:,}",
                    f"Inklusivitas: {dis_pct:.2f}% | Fisik: {st['tot_dis_cats'][0]:,}",
                    text_color="#E65100", border_color="#E65100"
                )
                self.kpi_ubah.update_card(
                    f"{st['tot_ubah']:,}",
                    f"Lk: {st['tot_ubah_lk']:,} | Pr: {st['tot_ubah_pr']:,} (Perbaikan Data)",
                    text_color="#6A1B9A", border_color="#6A1B9A"
                )
                if not has_discrepancies(st):
                    self.kpi_audit.update_card(
                        "KLOP (SINKRON)", "100% Selaras dg BA TW2",
                        text_color="#2E7D32", border_color="#2E7D32"
                    )
                else:
                    self.kpi_audit.update_card(
                        f"SELISIH ({st['tot_diff']:+d})", f"Temuan di {len(st['discrepancies'])} Kecamatan",
                        text_color="#C62828", border_color="#C62828"
                    )
            else:
                # Single Kecamatan
                kd = st['per_kec'].get(selected_kec)
                if kd:
                    avg_tps = (kd['total_kpu'] / kd['tps']) if kd['tps'] > 0 else 0
                    self.kpi_aktif.update_card(
                        f"{kd['total_kpu']:,}",
                        f"Lk: {kd['lk']:,} | Pr: {kd['pr']:,} ({kd['tps']} TPS, {avg_tps:.0f}/TPS)",
                        text_color="#1F497D", border_color="#1F497D"
                    )
                    self.kpi_baru.update_card(
                        f"{kd['total_baru']:,}",
                        f"Lk: {kd['baru_lk']:,} | Pr: {kd['baru_pr']:,}",
                        text_color="#2E7D32", border_color="#2E7D32"
                    )
                    self.kpi_tms.update_card(
                        f"{kd['tms_sum']:,}",
                        f"Pindah: {kd['tms_list'][3]:,} | Mati: {kd['tms_list'][0]:,} | Ganda: {kd['tms_list'][1]:,}",
                        text_color="#C62828", border_color="#C62828"
                    )
                    dis_pct = (kd['dis_list'][6] / kd['total_kpu'] * 100) if kd['total_kpu'] > 0 else 0
                    self.kpi_disabilitas.update_card(
                        f"{kd['dis_list'][6]:,}",
                        f"Inklusivitas: {dis_pct:.2f}% | Fisik: {kd['dis_list'][0]:,}",
                        text_color="#E65100", border_color="#E65100"
                    )
                    self.kpi_ubah.update_card(
                        f"{kd['total_ubah']:,}",
                        f"Lk: {kd['ubah_lk']:,} | Pr: {kd['ubah_pr']:,} (Elemen Data)",
                        text_color="#6A1B9A", border_color="#6A1B9A"
                    )
                    if kd['diff'] == 0:
                        self.kpi_audit.update_card(
                            "KLOP (0)", "BA Form A Klop dg Sidalih",
                            text_color="#2E7D32", border_color="#2E7D32"
                        )
                    else:
                        self.kpi_audit.update_card(
                            f"SELISIH ({kd['diff']:+d})", f"BA: {kd['hasil_form_a']:,} vs KPU: {kd['total_kpu']:,}",
                            text_color="#C62828", border_color="#C62828"
                        )

        # 2. Render Charts
        for ax in self.axes.flat:
            ax.clear()
            ax.set_aspect('auto')

        if "4." in selected_view:
            self.draw_view_prediksi_tren(selected_kec if selected_kec != "SEMUA KECAMATAN (KABUPATEN)" else None)
        elif "5." in selected_view:
            self.draw_view_volatilitas_dinamika(selected_kec if selected_kec != "SEMUA KECAMATAN (KABUPATEN)" else None)
        else:
            if selected_kec != "SEMUA KECAMATAN (KABUPATEN)":
                self.draw_single_kecamatan_view(selected_kec)
            else:
                if "1." in selected_view:
                    self.draw_view_audit_mutasi()
                elif "2." in selected_view:
                    self.draw_view_disabilitas_tps()
                else:
                    self.draw_view_pemutakhiran_demografi()

        try:
            self.fig.tight_layout(pad=2.2, h_pad=2.6, w_pad=2.6)
        except Exception:
            pass
        self.canvas_dashboard.draw()

    def draw_view_prediksi_tren(self, selected_kec=None):
        """Perspektif 4: Kurva Deret Waktu, Proyeksi Prediktif 3 Skenario, Mutasi & Titik Kritis TPS."""
        slice_data = self.get_active_timeline_slice()
        if len(slice_data) < 2:
            ax1 = self.axes[0, 0]
            ax1.text(0.5, 0.5, "Memerlukan minimal 2 periode data pada timeline untuk menampilkan analisis prediktif.", ha='center', va='center', fontsize=9)
            return

        N = len(slice_data)
        x_idx = list(range(N))
        labels = [d['label'] for d in slice_data]
        short_labels = [l.replace("Triwulan ", "TW ").replace(" (September 2026)", " (Sep)").replace(" (Juni 2026)", " (Jun)").replace(" (Desember 2026)", " (Des)").replace(" (Maret 2027)", " (Mar)") for l in labels]

        if selected_kec is None:
            # === KABUPATEN LEVEL ===
            y_vals = [d['total_kpu'] for d in slice_data]
            m, c, r2, s_yx = calculate_ols_regression(x_idx, y_vals)

            proj_mod_1 = int(round(m * N + c))
            proj_agr_1 = int(round(m * N + c + max(1.0, abs(m) * 0.4 + s_yx)))
            proj_kons_1 = int(round(m * N + c - max(1.0, abs(m) * 0.4 + s_yx)))

            proj_mod_2 = int(round(m * (N + 1) + c))
            proj_agr_2 = int(round(m * (N + 1) + c + max(2.0, abs(m) * 0.6 + s_yx * 1.4)))
            proj_kons_2 = int(round(m * (N + 1) + c - max(2.0, abs(m) * 0.6 + s_yx * 1.4)))

            # --- Chart 1: Deret Waktu Historis & 3 Skenario Proyeksi Masa Depan ---
            ax1 = self.axes[0, 0]
            ax1.set_aspect('auto')
            ax1.plot(x_idx, y_vals, color='#1F497D', linewidth=2.4, marker='o', markersize=6, label='Realisasi Historis')

            px = [N - 1, N, N + 1]
            p_mod = [y_vals[-1], proj_mod_1, proj_mod_2]
            p_agr = [y_vals[-1], proj_agr_1, proj_agr_2]
            p_kons = [y_vals[-1], proj_kons_1, proj_kons_2]

            ax1.plot(px, p_mod, color='#0288D1', linewidth=2.0, linestyle='--', marker='o', markersize=5, label=f'Moderat ({proj_mod_1:,})')
            ax1.plot(px, p_agr, color='#2E7D32', linewidth=1.6, linestyle=':', marker='^', markersize=5, label=f'Agresif ({proj_agr_1:,})')
            ax1.plot(px, p_kons, color='#E65100', linewidth=1.6, linestyle=':', marker='v', markersize=5, label=f'Konservatif ({proj_kons_1:,})')
            ax1.fill_between(px, p_kons, p_agr, color='#0288D1', alpha=0.12, label='Rentang Kepercayaan')

            all_x = list(range(N + 2))
            all_lbls = short_labels + ['Proyeksi (T+1)', 'Proyeksi (T+2)']
            ax1.set_xticks(all_x)
            ax1.set_xticklabels(all_lbls, rotation=25, ha='right', fontsize=7.2)
            ax1.set_title(f"Kurva Deret Waktu & Proyeksi 3 Skenario (Model OLS R²: {r2:.2f})", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
            ax1.margins(x=0.06, y=0.20)
            ax1.grid(axis='both', linestyle='--', alpha=0.35)
            ax1.set_facecolor('#FFFFFF')
            ax1.legend(loc='upper left', fontsize=6.8, framealpha=0.88)

            for i, val in enumerate(y_vals):
                ax1.annotate(f"{val:,}", (i, val), xytext=(0, 6), textcoords="offset points", ha='center', fontsize=6.8, fontweight='bold', color='#1F497D')
            ax1.annotate(f"{proj_mod_1:,}", (N, proj_mod_1), xytext=(0, 6), textcoords="offset points", ha='center', fontsize=6.8, fontweight='bold', color='#0288D1')
            ax1.annotate(f"{proj_mod_2:,}", (N + 1, proj_mod_2), xytext=(0, 6), textcoords="offset points", ha='center', fontsize=6.8, fontweight='bold', color='#0288D1')

            # --- Chart 2: Dinamika Mutasi (Baru vs TMS) per Periode ---
            ax2 = self.axes[0, 1]
            ax2.set_aspect('auto')
            baru_list = [d['tot_baru'] for d in slice_data]
            tms_list = [d['tot_tms'] for d in slice_data]
            width = 0.35
            ax2.bar([i - width/2 for i in x_idx], baru_list, width=width, label='Pemilih Baru', color='#107C41', alpha=0.88)
            ax2.bar([i + width/2 for i in x_idx], tms_list, width=width, label='Pemilih TMS', color='#D83B01', alpha=0.88)
            ax2.set_title('Komposisi Mutasi Pemilih: Baru Masuk vs TMS per Periode', fontsize=9, fontweight='bold', color='#1F497D', pad=6)
            ax2.set_xticks(x_idx)
            ax2.set_xticklabels(short_labels, rotation=25, ha='right', fontsize=7.2)
            ax2.margins(x=0.06, y=0.18)
            ax2.grid(axis='y', linestyle='--', alpha=0.35)
            ax2.set_facecolor('#FFFFFF')
            ax2.legend(loc='upper right', fontsize=7, frameon=True)

            # --- Chart 3: Laju Pertumbuhan Bersih per Kecamatan (%) ---
            ax3 = self.axes[1, 0]
            ax3.set_aspect('auto')
            base_d = slice_data[-2]
            targ_d = slice_data[-1]
            kec_deltas = []
            for k, _ in DEFAULT_KECAMATAN:
                ab = base_d['per_kec'].get(k, {}).get('aktif', 0)
                at = targ_d['per_kec'].get(k, {}).get('aktif', 0)
                dk = at - ab
                pk = (dk / ab * 100) if ab > 0 else 0
                kec_deltas.append((k, dk, pk))

            kec_deltas.sort(key=lambda x: x[1])
            k_names = [self.get_short_names([k])[0] for k, _, _ in kec_deltas]
            k_pcts = [p for _, _, p in kec_deltas]
            k_dnums = [d for _, d, _ in kec_deltas]
            c_bar3 = ['#107C41' if d >= 0 else '#D83B01' for d in k_dnums]

            y_p3 = range(len(k_names))
            bars3 = ax3.barh(y_p3, k_pcts, color=c_bar3, alpha=0.88, height=0.60)
            ax3.set_yticks(y_p3)
            ax3.set_yticklabels(k_names, fontsize=7.0)
            ax3.axvline(0, color='#666666', linestyle='--', linewidth=0.8)
            ax3.margins(x=0.25, y=0.04)
            ax3.grid(axis='x', linestyle='--', alpha=0.35)
            ax3.set_facecolor('#FFFFFF')
            ax3.set_title(f"Laju Pertumbuhan Bersih per Kecamatan ({short_labels[0]} → {short_labels[-1]})", fontsize=9, fontweight='bold', color='#1F497D', pad=6)

            for bar, d, p in zip(bars3, k_dnums, k_pcts):
                w = bar.get_width()
                offset = 3 if w >= 0 else -3
                ha_val = 'left' if w >= 0 else 'right'
                ax3.annotate(f"{p:+.2f}% ({d:+d})", xy=(w, bar.get_y() + bar.get_height()/2),
                             xytext=(offset, 0), textcoords="offset points",
                             ha=ha_val, va='center', fontsize=6.5, fontweight='bold',
                             color='#006600' if d >= 0 else '#B71C1C')

            # --- Chart 4: Kepadatan Beban TPS & Titik Kritis ---
            ax4 = self.axes[1, 1]
            ax4.set_aspect('auto')
            k_densities = []
            for k, _ in DEFAULT_KECAMATAN:
                kt = targ_d['per_kec'].get(k, {})
                tps_c = kt.get('tps', 0)
                dens = (kt.get('aktif', 0) / max(1, tps_c)) if tps_c > 0 else 0
                k_densities.append((k, dens, tps_c))

            k_dens_names = [self.get_short_names([k])[0] for k, _, _ in k_densities]
            dens_vals = [d for _, d, _ in k_densities]
            c_dens = ['#C62828' if d >= 480 else ('#ED6C02' if d >= 450 else '#0078D4') for d in dens_vals]

            x_p4 = range(len(k_dens_names))
            bars4 = ax4.bar(x_p4, dens_vals, color=c_dens, width=0.55, alpha=0.88)
            ax4.axhline(500, color='#C62828', linestyle='--', linewidth=1.2, label='Batas Kritis (500/TPS)')
            ax4.set_xticks(x_p4)
            ax4.set_xticklabels(k_dens_names, rotation=35, ha='right', fontsize=7.0)
            ax4.margins(x=0.04, y=0.20)
            ax4.set_title("Kepadatan Beban Pemilih per TPS & Ambang Batas Regulasi", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
            ax4.legend(loc='upper right', fontsize=6.8, frameon=True)
            ax4.grid(axis='y', linestyle='--', alpha=0.35)
            ax4.set_facecolor('#FFFFFF')

            for bar, d in zip(bars4, dens_vals):
                ax4.annotate(f"{d:.0f}", xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                             xytext=(0, 2), textcoords="offset points", ha='center', va='bottom',
                             fontsize=6.5, fontweight='bold', color='#A80000' if d >= 480 else '#1A1A1A')

        else:
            # === SINGLE KECAMATAN LEVEL ===
            y_vals = [d['per_kec'].get(selected_kec, {}).get('aktif', 0) for d in slice_data]
            baru_vals = [d['per_kec'].get(selected_kec, {}).get('baru', 0) for d in slice_data]
            tms_vals = [d['per_kec'].get(selected_kec, {}).get('tms', 0) for d in slice_data]
            tps_vals = [d['per_kec'].get(selected_kec, {}).get('tps', 0) for d in slice_data]
            dis_vals = [d['per_kec'].get(selected_kec, {}).get('disabilitas', 0) for d in slice_data]

            m, c, r2, s_yx = calculate_ols_regression(x_idx, y_vals)
            proj_mod_1 = int(round(m * N + c))
            proj_mod_2 = int(round(m * (N + 1) + c))

            # ax1: Time Series & Projection
            ax1 = self.axes[0, 0]
            ax1.plot(x_idx, y_vals, color='#1F497D', linewidth=2.4, marker='o', markersize=6, label='Realisasi Historis')
            ax1.plot([N - 1, N, N + 1], [y_vals[-1], proj_mod_1, proj_mod_2], color='#0288D1', linewidth=2.0, linestyle='--', marker='o', markersize=5, label=f'Proyeksi OLS ({proj_mod_1:,})')
            ax1.set_xticks(list(range(N + 2)))
            ax1.set_xticklabels(short_labels + ['Proyeksi (T+1)', 'Proyeksi (T+2)'], rotation=25, ha='right', fontsize=7.2)
            ax1.set_title(f"Tren & Proyeksi Pemilih Kec. {selected_kec} (R²: {r2:.2f})", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
            ax1.margins(x=0.06, y=0.20)
            ax1.grid(axis='both', linestyle='--', alpha=0.35)
            ax1.set_facecolor('#FFFFFF')
            ax1.legend(loc='upper left', fontsize=7, framealpha=0.88)
            for i, val in enumerate(y_vals):
                ax1.annotate(f"{val:,}", (i, val), xytext=(0, 5), textcoords="offset points", ha='center', fontsize=7, fontweight='bold')
            ax1.annotate(f"{proj_mod_1:,}", (N, proj_mod_1), xytext=(0, 5), textcoords="offset points", ha='center', fontsize=7, fontweight='bold', color='#0288D1')

            # ax2: Inflow vs Outflow
            ax2 = self.axes[0, 1]
            width = 0.35
            ax2.bar([i - width/2 for i in x_idx], baru_vals, width=width, label='Pemilih Baru', color='#107C41', alpha=0.88)
            ax2.bar([i + width/2 for i in x_idx], tms_vals, width=width, label='Pemilih TMS', color='#D83B01', alpha=0.88)
            ax2.set_xticks(x_idx)
            ax2.set_xticklabels(short_labels, rotation=25, ha='right', fontsize=7.2)
            ax2.set_title(f"Mutasi Pemilih Kec. {selected_kec} per Periode", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
            ax2.margins(x=0.06, y=0.18)
            ax2.grid(axis='y', linestyle='--', alpha=0.35)
            ax2.set_facecolor('#FFFFFF')
            ax2.legend(loc='upper right', fontsize=7, frameon=True)

            # ax3: Pemilih Disabilitas
            ax3 = self.axes[1, 0]
            ax3.plot(x_idx, dis_vals, color='#E65100', linewidth=2.0, marker='s', markersize=6)
            ax3.set_xticks(x_idx)
            ax3.set_xticklabels(short_labels, rotation=25, ha='right', fontsize=7.2)
            ax3.set_title(f"Tren Pemilih Disabilitas Kec. {selected_kec}", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
            ax3.margins(x=0.06, y=0.20)
            ax3.grid(axis='both', linestyle='--', alpha=0.35)
            ax3.set_facecolor('#FFFFFF')
            for i, val in enumerate(dis_vals):
                ax3.annotate(f"{val}", (i, val), xytext=(0, 5), textcoords="offset points", ha='center', fontsize=7, fontweight='bold', color='#E65100')

            # ax4: TPS Load Trajectory
            ax4 = self.axes[1, 1]
            tps_densities = [(y / max(1, t)) if t > 0 else 0 for y, t in zip(y_vals, tps_vals)]
            tps_curr = tps_vals[-1] if tps_vals else 0
            proj_dens = (proj_mod_1 / max(1, tps_curr)) if tps_curr > 0 else 0

            ax4.bar(x_idx, tps_densities, color='#0078D4', width=0.45, alpha=0.88, label='Beban Historis')
            ax4.bar([N], [proj_dens], color='#ED6C02' if proj_dens >= 480 else '#0288D1', width=0.45, alpha=0.88, label='Proyeksi T+1')
            ax4.axhline(500, color='#C62828', linestyle='--', linewidth=1.2, label='Batas Kritis (500/TPS)')
            ax4.set_xticks(list(range(N + 1)))
            ax4.set_xticklabels(short_labels + ['Proyeksi (T+1)'], rotation=25, ha='right', fontsize=7.2)
            ax4.set_title(f"Beban Pemilih per TPS Kec. {selected_kec}", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
            ax4.margins(x=0.06, y=0.20)
            ax4.legend(loc='upper right', fontsize=6.8, frameon=True)
            ax4.grid(axis='y', linestyle='--', alpha=0.35)
            ax4.set_facecolor('#FFFFFF')
            for bar, d in zip(ax4.patches, tps_densities + [proj_dens]):
                ax4.annotate(f"{d:.0f}", xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                             xytext=(0, 2), textcoords="offset points", ha='center', va='bottom',
                             fontsize=6.8, fontweight='bold')

    def get_short_names(self, kec_names):
        """Menyingkat nama kecamatan agar label sumbu horizontal tidak tumpang tindih."""
        return [k.replace('WALEA KEPULAUAN', 'WALKAP').replace('AMPANA ', 'AMP. ').replace('WALEA BESAR', 'WALBES').replace('TOJO ', 'TJ. ') for k in kec_names]

    def draw_view_audit_mutasi(self):
        """Perspektif 1: Audit Selisih, Pertumbuhan Bersih, Komparasi Mutasi, dan Komposisi TMS."""
        st = self.summary_stats
        kec_names = st['kec_names']
        short_names = self.get_short_names(kec_names)
        x = range(len(short_names))

        # --- Chart 1: Diverging Bar Chart Audit Selisih Form A vs Sidalih ---
        ax1 = self.axes[0, 0]
        ax1.set_aspect('auto')
        diffs = [st['per_kec'][k]['diff'] for k in kec_names]
        colors1 = ['#C62828' if d > 0 else ('#107C41' if d == 0 else '#0078D4') for d in diffs]
        bars1 = ax1.bar(x, diffs, color=colors1, width=0.55, alpha=0.88)
        ax1.axhline(0, color='#333333', linewidth=0.8, linestyle='--')
        ax1.set_title(f"Audit Selisih: Sidalih KPU vs Form A Bawaslu (Total: {st['tot_diff']:+d})", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        ax1.set_xticks(x)
        ax1.set_xticklabels(short_names, rotation=35, ha='right', fontsize=7)
        ax1.margins(x=0.04, y=0.20)
        ax1.grid(axis='y', linestyle='--', alpha=0.35)
        ax1.set_facecolor('#FFFFFF')
        for bar, d in zip(bars1, diffs):
            h = bar.get_height()
            txt = f"{d:+d}" if d != 0 else "0 (Klop)"
            y_pos = h + (0.35 if h >= 0 else -0.85)
            va = 'bottom' if h >= 0 else 'top'
            ax1.annotate(txt, xy=(bar.get_x() + bar.get_width()/2, y_pos), ha='center', va=va, fontsize=6.8, fontweight='bold', color='#A80000' if d != 0 else '#006600')

        # --- Chart 2: Net Voter Growth (Pertumbuhan Bersih = Baru - TMS) ---
        ax2 = self.axes[0, 1]
        ax2.set_aspect('auto')
        nets = [st['per_kec'][k]['net_growth'] for k in kec_names]
        colors2 = ['#107C41' if n >= 0 else '#D83B01' for n in nets]
        bars2 = ax2.bar(x, nets, color=colors2, width=0.55, alpha=0.88)
        ax2.axhline(0, color='#333333', linewidth=0.8, linestyle='--')
        ax2.set_title(f"Pertumbuhan Bersih Pemilih (Net Growth: Baru - TMS)", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        ax2.set_xticks(x)
        ax2.set_xticklabels(short_names, rotation=35, ha='right', fontsize=7)
        ax2.margins(x=0.04, y=0.20)
        ax2.grid(axis='y', linestyle='--', alpha=0.35)
        ax2.set_facecolor('#FFFFFF')
        for bar, n in zip(bars2, nets):
            h = bar.get_height()
            y_pos = h + (2.5 if h >= 0 else -6)
            va = 'bottom' if h >= 0 else 'top'
            ax2.annotate(f"{n:+d}", xy=(bar.get_x() + bar.get_width()/2, y_pos), ha='center', va=va, fontsize=6.8, fontweight='bold', color='#006600' if n >= 0 else '#B71C1C')

        # --- Chart 3: Komparasi Mutasi: Pemilih Baru vs TMS ---
        ax3 = self.axes[1, 0]
        ax3.set_aspect('auto')
        width = 0.38
        b_list = [st['per_kec'][k]['total_baru'] for k in kec_names]
        t_list = [st['per_kec'][k]['tms_sum'] for k in kec_names]
        ax3.bar([i - width/2 for i in x], b_list, width=width, label='Pemilih Baru', color='#107C41', alpha=0.88)
        ax3.bar([i + width/2 for i in x], t_list, width=width, label='Pemilih TMS', color='#D83B01', alpha=0.88)
        ax3.set_title('Mutasi Pemilih per Kecamatan (Baru Masuk vs TMS)', fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        ax3.set_xticks(x)
        ax3.set_xticklabels(short_names, rotation=35, ha='right', fontsize=7)
        ax3.margins(x=0.04, y=0.15)
        ax3.legend(loc='upper right', fontsize=7, frameon=True)
        ax3.grid(axis='y', linestyle='--', alpha=0.35)
        ax3.set_facecolor('#FFFFFF')

        # --- Chart 4: Donut Chart Proporsi Kategori TMS ---
        ax4 = self.axes[1, 1]
        ax4.set_aspect('equal')
        tms_cats = st['tot_tms_cats']
        tms_labels = ['Pindah Domisili', 'Meninggal', 'Ganda', 'Lainnya']
        tms_vals = [tms_cats[3], tms_cats[0], tms_cats[1], sum(tms_cats[4:8]) + tms_cats[2]]
        f_lbls = [l for l, v in zip(tms_labels, tms_vals) if v > 0]
        f_vals = [v for v in tms_vals if v > 0]
        f_colors = ['#0078D4', '#E81123', '#FFB900', '#888888'][:len(f_vals)]

        if f_vals:
            wedges, texts, autotexts = ax4.pie(
                f_vals, autopct=lambda p: f'{p:.1f}%' if p > 3 else '',
                colors=f_colors, startangle=140, pctdistance=0.72,
                textprops=dict(color="#FFFFFF", fontsize=7.5, weight='bold')
            )
            centre_circle = plt.Circle((0, 0), 0.52, fc='#FFFFFF')
            ax4.add_artist(centre_circle)
            ax4.text(0, 0, f"Total TMS\n{sum(f_vals):,}", ha='center', va='center', fontsize=7.5, fontweight='bold', color='#1F497D')
            leg_items = [f"{l} ({v:,})" for l, v in zip(f_lbls, f_vals)]
            ax4.legend(wedges, leg_items, loc='center left', bbox_to_anchor=(0.95, 0.5), fontsize=7, frameon=False)
            ax4.set_title(f"Komposisi Alasan Pemilih TMS", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        else:
            ax4.text(0.5, 0.5, 'Tidak ada data TMS', ha='center', va='center')

    def draw_view_disabilitas_tps(self):
        """Perspektif 2: Sebaran Disabilitas per Kecamatan, Akumulasi Ragam, Kepadatan TPS, dan Gender."""
        st = self.summary_stats
        kec_names = st['kec_names']
        short_names = self.get_short_names(kec_names)
        x = range(len(short_names))

        # --- Chart 1: Stacked Bar Chart Distribusi Sebaran Disabilitas 12 Kecamatan ---
        ax1 = self.axes[0, 0]
        ax1.set_aspect('auto')
        width = 0.55
        bottoms = [0]*len(kec_names)
        dis_colors = ['#2E7D32', '#0288D1', '#ED6C02', '#7B1FA2', '#1565C0', '#C2185B']
        dis_labels = ['Fisik', 'Intelek', 'Mental', 'Wicara', 'Rungu', 'Netra']

        for i, (col, lbl) in enumerate(zip(dis_colors, dis_labels)):
            vals = [st['per_kec'][k]['dis_list'][i] for k in kec_names]
            ax1.bar(x, vals, bottom=bottoms, width=width, label=lbl, color=col, alpha=0.88)
            bottoms = [b + v for b, v in zip(bottoms, vals)]

        ax1.set_title('Sebaran Pemilih Disabilitas per Kecamatan (Stacked 6 Ragam)', fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        ax1.set_xticks(x)
        ax1.set_xticklabels(short_names, rotation=35, ha='right', fontsize=7)
        ax1.margins(x=0.04, y=0.15)
        ax1.legend(loc='upper right', fontsize=6.5, ncol=3, frameon=True)
        ax1.grid(axis='y', linestyle='--', alpha=0.35)
        ax1.set_facecolor('#FFFFFF')

        # --- Chart 2: Horizontal Bar Chart Akumulasi Ragam Pemilih Disabilitas ---
        ax2 = self.axes[0, 1]
        ax2.set_aspect('auto')
        all_dis_cats = st['tot_dis_cats'][:6]
        y_pos = range(len(dis_labels))
        bars2 = ax2.barh(y_pos, all_dis_cats, color=dis_colors, alpha=0.88, height=0.55)
        ax2.set_yticks(y_pos)
        ax2.set_yticklabels(dis_labels, fontsize=7.5)
        ax2.margins(x=0.18, y=0.06)
        ax2.set_title(f"Akumulasi Ragam Disabilitas Se-Kabupaten ({st['tot_dis_cats'][6]:,} Pemilih)", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        ax2.grid(axis='x', linestyle='--', alpha=0.35)
        ax2.set_facecolor('#FFFFFF')
        for bar in bars2:
            w = bar.get_width()
            ax2.annotate(f"{w}", xy=(w, bar.get_y() + bar.get_height()/2), xytext=(4, 0), textcoords="offset points", ha='left', va='center', fontsize=7, fontweight='bold')

        # --- Chart 3: Kepadatan Beban Pemilih per TPS per Kecamatan ---
        ax3 = self.axes[1, 0]
        ax3.set_aspect('auto')
        densities = [st['per_kec'][k]['total_kpu'] / max(1, st['per_kec'][k]['tps']) for k in kec_names]
        avg_kab = st['tot_kpu'] / max(1, st['tot_tps'])
        c_density = ['#D83B01' if d > 450 else '#0078D4' for d in densities]
        bars3 = ax3.bar(x, densities, color=c_density, width=0.55, alpha=0.88)
        ax3.axhline(avg_kab, color='#D83B01', linestyle='--', linewidth=1.2, label=f"Rata²: {avg_kab:.0f}/TPS")
        ax3.set_title(f"Kepadatan Beban Pemilih per TPS (Rata-rata: {avg_kab:.0f}/TPS)", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        ax3.set_xticks(x)
        ax3.set_xticklabels(short_names, rotation=35, ha='right', fontsize=7)
        ax3.margins(x=0.04, y=0.18)
        ax3.legend(loc='upper right', fontsize=7, frameon=True)
        ax3.grid(axis='y', linestyle='--', alpha=0.35)
        ax3.set_facecolor('#FFFFFF')
        for bar, d in zip(bars3, densities):
            ax3.annotate(f"{d:.0f}", xy=(bar.get_x() + bar.get_width()/2, bar.get_height()), xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=6.8, fontweight='bold')

        # --- Chart 4: Proporsi Gender Pemilih Aktif ---
        ax4 = self.axes[1, 1]
        ax4.set_aspect('equal')
        tot_lk = st['tot_lk']
        tot_pr = st['tot_pr']
        gender_values = [tot_lk, tot_pr]
        gender_colors = ['#0078D4', '#E3008C']

        if sum(gender_values) > 0:
            wedges, texts, autotexts = ax4.pie(
                gender_values, autopct='%1.1f%%', colors=gender_colors,
                startangle=90, pctdistance=0.72, textprops=dict(color="#FFFFFF", fontsize=7.5, weight='bold')
            )
            centre_circle = plt.Circle((0, 0), 0.52, fc='#FFFFFF')
            ax4.add_artist(centre_circle)
            ax4.text(0, 0, f"Pemilih Aktif\n{tot_lk+tot_pr:,}", ha='center', va='center', fontsize=7.5, fontweight='bold', color='#1F497D')
            g_labels = [f"Laki-Laki ({tot_lk:,})", f"Perempuan ({tot_pr:,})"]
            ax4.legend(wedges, g_labels, loc='center left', bbox_to_anchor=(0.95, 0.5), fontsize=7, frameon=False)
            ax4.set_title(f"Proporsi Gender Pemilih Aktif", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        else:
            ax4.text(0.5, 0.5, 'Tidak ada data pemilih aktif', ha='center', va='center')

    def draw_view_pemutakhiran_demografi(self):
        """Perspektif 3: Pemilih Baru vs Ubah Data, Demografi Gender Ubah Data & Total Aktivitas."""
        st = self.summary_stats
        kec_names = st['kec_names']
        short_names = self.get_short_names(kec_names)
        x = range(len(short_names))

        # --- Chart 1: Pemilih Baru vs Ubah Data per Kecamatan ---
        ax1 = self.axes[0, 0]
        ax1.set_aspect('auto')
        width = 0.38
        b_list = [st['per_kec'][k]['total_baru'] for k in kec_names]
        u_list = [st['per_kec'][k]['total_ubah'] for k in kec_names]
        ax1.bar([i - width/2 for i in x], b_list, width=width, label='Pemilih Baru', color='#107C41', alpha=0.88)
        ax1.bar([i + width/2 for i in x], u_list, width=width, label='Ubah Elemen Data', color='#6A1B9A', alpha=0.88)
        ax1.set_title('Aktivitas Mutasi: Pemilih Baru vs Ubah Elemen Data', fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        ax1.set_xticks(x)
        ax1.set_xticklabels(short_names, rotation=35, ha='right', fontsize=7)
        ax1.margins(x=0.04, y=0.15)
        ax1.legend(loc='upper right', fontsize=7, frameon=True)
        ax1.grid(axis='y', linestyle='--', alpha=0.35)
        ax1.set_facecolor('#FFFFFF')

        # --- Chart 2: Proporsi Gender Pemilih Ubah Elemen Data ---
        ax2 = self.axes[0, 1]
        ax2.set_aspect('equal')
        u_lk = st['tot_ubah_lk']
        u_pr = st['tot_ubah_pr']
        if u_lk + u_pr > 0:
            wedges, texts, autotexts = ax2.pie(
                [u_lk, u_pr], autopct='%1.1f%%', colors=['#1565C0', '#AB47BC'],
                startangle=90, pctdistance=0.72, textprops=dict(color="#FFFFFF", fontsize=7.5, weight='bold')
            )
            centre_circle = plt.Circle((0, 0), 0.52, fc='#FFFFFF')
            ax2.add_artist(centre_circle)
            ax2.text(0, 0, f"Ubah Data\n{u_lk+u_pr:,}", ha='center', va='center', fontsize=7.5, fontweight='bold', color='#1F497D')
            g_labels = [f"Laki-Laki ({u_lk:,})", f"Perempuan ({u_pr:,})"]
            ax2.legend(wedges, g_labels, loc='center left', bbox_to_anchor=(0.95, 0.5), fontsize=7, frameon=False)
            ax2.set_title(f"Proporsi Gender Ubah Elemen Data", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        else:
            ax2.text(0.5, 0.5, 'Tidak ada data ubah data', ha='center', va='center')

        # --- Chart 3: Proporsi Gender Pemilih Baru Masuk ---
        ax3 = self.axes[1, 0]
        ax3.set_aspect('equal')
        b_lk = st['tot_baru_lk']
        b_pr = st['tot_baru_pr']
        if b_lk + b_pr > 0:
            wedges, texts, autotexts = ax3.pie(
                [b_lk, b_pr], autopct='%1.1f%%', colors=['#0078D4', '#E3008C'],
                startangle=90, pctdistance=0.72, textprops=dict(color="#FFFFFF", fontsize=7.5, weight='bold')
            )
            centre_circle = plt.Circle((0, 0), 0.52, fc='#FFFFFF')
            ax3.add_artist(centre_circle)
            ax3.text(0, 0, f"Pemilih Baru\n{b_lk+b_pr:,}", ha='center', va='center', fontsize=7.5, fontweight='bold', color='#1F497D')
            g_labels = [f"Laki-Laki ({b_lk:,})", f"Perempuan ({b_pr:,})"]
            ax3.legend(wedges, g_labels, loc='center left', bbox_to_anchor=(0.95, 0.5), fontsize=7, frameon=False)
            ax3.set_title(f"Proporsi Gender Pemilih Baru", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        else:
            ax3.text(0.5, 0.5, 'Tidak ada data pemilih baru', ha='center', va='center')

        # --- Chart 4: Rekapitulasi Total Volume Pemutakhiran Data ---
        ax4 = self.axes[1, 1]
        ax4.set_aspect('auto')
        v_labels = ['Pemilih Baru', 'Ubah Data', 'Pemilih TMS']
        v_vals = [st['tot_baru'], st['tot_ubah'], st['tot_tms']]
        v_cols = ['#107C41', '#6A1B9A', '#D83B01']
        bars4 = ax4.bar(range(len(v_labels)), v_vals, color=v_cols, width=0.52, alpha=0.88)
        ax4.set_xticks(range(len(v_labels)))
        ax4.set_xticklabels(v_labels, rotation=0, fontsize=7.5)
        ax4.margins(x=0.1, y=0.18)
        ax4.set_title(f"Total Volume Aktivitas Pemutakhiran Data", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        ax4.grid(axis='y', linestyle='--', alpha=0.35)
        ax4.set_facecolor('#FFFFFF')
        for bar in bars4:
            h = bar.get_height()
            ax4.annotate(f"{h:,}", xy=(bar.get_x() + bar.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=7.5, fontweight='bold')

    def draw_single_kecamatan_view(self, kec):
        """Tampilan Deep-Dive khusus untuk satu kecamatan terpilih di Slicer."""
        st = self.summary_stats
        kd = st['per_kec'].get(kec)
        if not kd:
            return

        # --- Chart 1: Donut Chart Komposisi Alasan TMS di Kecamatan Terpilih ---
        ax1 = self.axes[0, 0]
        ax1.set_aspect('equal')
        t = kd['tms_list']
        tms_labels = ['Pindah Domisili', 'Meninggal', 'Ganda', 'Lainnya']
        tms_vals = [t[3], t[0], t[1], sum(t[4:8]) + t[2]]
        f_lbls = [l for l, v in zip(tms_labels, tms_vals) if v > 0]
        f_vals = [v for v in tms_vals if v > 0]
        f_cols = ['#0078D4', '#E81123', '#FFB900', '#888888'][:len(f_vals)]

        if f_vals and sum(f_vals) > 0:
            wedges, texts, autotexts = ax1.pie(
                f_vals, autopct=lambda p: f'{p:.1f}%' if p > 4 else '',
                colors=f_cols, startangle=140, pctdistance=0.72,
                textprops=dict(color="#FFFFFF", fontsize=7.5, weight='bold')
            )
            centre_circle = plt.Circle((0, 0), 0.52, fc='#FFFFFF')
            ax1.add_artist(centre_circle)
            ax1.text(0, 0, f"TMS\n{kd['tms_sum']:,}", ha='center', va='center', fontsize=8.5, fontweight='bold', color='#1F497D')
            leg_items = [f"{l} ({v:,})" for l, v in zip(f_lbls, f_vals)]
            ax1.legend(wedges, leg_items, loc='center left', bbox_to_anchor=(0.95, 0.5), fontsize=7.5, frameon=False)
            ax1.set_title(f"Alasan TMS - Kec. {kec} (Total: {kd['tms_sum']:,})", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        else:
            ax1.text(0.5, 0.5, f"Tidak ada data TMS di Kec. {kec}", ha='center', va='center', fontsize=8)

        # --- Chart 2: Bar Chart Ragam Disabilitas di Kecamatan Terpilih ---
        ax2 = self.axes[0, 1]
        ax2.set_aspect('auto')
        dis_labels = ['Fisik', 'Intelek', 'Mental', 'Wicara', 'Rungu', 'Netra']
        dis_vals = kd['dis_list'][:6]
        dis_colors = ['#2E7D32', '#0288D1', '#ED6C02', '#7B1FA2', '#1565C0', '#C2185B']
        bars2 = ax2.bar(range(len(dis_labels)), dis_vals, color=dis_colors, alpha=0.88, width=0.55)
        ax2.set_xticks(range(len(dis_labels)))
        ax2.set_xticklabels(dis_labels, rotation=0, fontsize=7.5)
        ax2.margins(x=0.08, y=0.18)
        ax2.set_title(f"Ragam Disabilitas - Kec. {kec} (Total: {kd['dis_list'][6]:,})", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        ax2.grid(axis='y', linestyle='--', alpha=0.35)
        ax2.set_facecolor('#FFFFFF')
        for bar in bars2:
            h = bar.get_height()
            ax2.annotate(f"{h}", xy=(bar.get_x() + bar.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=7.5, fontweight='bold')

        # --- Chart 3: Dinamika Mutasi di Kecamatan Terpilih ---
        ax3 = self.axes[1, 0]
        ax3.set_aspect('auto')
        mut_labels = ['Pemilih Baru', 'Ubah Data', 'Pemilih TMS']
        mut_vals = [kd['total_baru'], kd['total_ubah'], kd['tms_sum']]
        mut_cols = ['#107C41', '#6A1B9A', '#D83B01']
        bars3 = ax3.bar(range(len(mut_labels)), mut_vals, color=mut_cols, width=0.50, alpha=0.88)
        ax3.set_xticks(range(len(mut_labels)))
        ax3.set_xticklabels(mut_labels, rotation=0, fontsize=7.5)
        ax3.margins(x=0.1, y=0.18)
        ax3.set_title(f"Dinamika Mutasi - Kec. {kec}", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        ax3.grid(axis='y', linestyle='--', alpha=0.35)
        ax3.set_facecolor('#FFFFFF')
        for bar in bars3:
            h = bar.get_height()
            ax3.annotate(f"{h:,}", xy=(bar.get_x() + bar.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=7.5, fontweight='bold')

        # --- Chart 4: Demografi Gender & Beban TPS di Kecamatan Terpilih ---
        ax4 = self.axes[1, 1]
        ax4.set_aspect('equal')
        lk_val = kd['lk']
        pr_val = kd['pr']
        if lk_val + pr_val > 0:
            wedges, texts, autotexts = ax4.pie(
                [lk_val, pr_val], autopct='%1.1f%%', colors=['#0078D4', '#E3008C'],
                startangle=90, pctdistance=0.72, textprops=dict(color="#FFFFFF", fontsize=7.5, weight='bold')
            )
            centre_circle = plt.Circle((0, 0), 0.52, fc='#FFFFFF')
            ax4.add_artist(centre_circle)
            avg_tps = kd['total_kpu'] / max(1, kd['tps'])
            ax4.text(0, 0, f"{kd['tps']} TPS\n{avg_tps:.0f} Pem/TPS", ha='center', va='center', fontsize=7.5, fontweight='bold', color='#1F497D')
            g_labels = [f"Laki-Laki ({lk_val:,})", f"Perempuan ({pr_val:,})"]
            ax4.legend(wedges, g_labels, loc='center left', bbox_to_anchor=(0.95, 0.5), fontsize=7.5, frameon=False)
            ax4.set_title(f"Gender & TPS - Kec. {kec} ({kd['total_kpu']:,} Pemilih)", fontsize=9, fontweight='bold', color='#1F497D', pad=6)
        else:
            ax4.text(0.5, 0.5, 'Tidak ada data pemilih', ha='center', va='center')

    def _active_profile(self):
        from app_profile import default_profile
        return getattr(self, 'app_profile', None) or default_profile()

    def _active_regions(self):
        st = getattr(self, 'summary_stats', None) or {}
        if st.get('kec_names'):
            return list(st['kec_names'])
        if st.get('per_kec'):
            return list(st['per_kec'].keys())
        ext = getattr(self, 'extracted_data', None) or {}
        if ext.get('aktif'):
            return list(ext['aktif'].keys())
        prof = self._active_profile()
        if prof.expected_regions:
            return list(prof.expected_regions)
        return [k for k, _ in DEFAULT_KECAMATAN]

    def calculate_volatility_dataset(self, slice_data=None):
        """Menghitung metrik volatilitas mutasi kotor, indeks aktivitas pemutakhiran, dan tipologi kuadran wilayah."""
        st = self.summary_stats
        if not st or not st.get('per_kec'):
            return {}

        results = {}
        if slice_data and len(slice_data) >= 2:
            base_d = slice_data[0]
            target_d = slice_data[-1]
            regions = (
                self._active_regions()
                if hasattr(self, '_active_regions')
                else (list(st.get('per_kec', {}).keys()) or [k for k, _ in DEFAULT_KECAMATAN])
            )
            for kec in regions:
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
                    'aktif': aktif_curr,
                    'aktif_prev': aktif_prev,
                    'baru': baru,
                    'tms': tms,
                    'ubah': ubah,
                    'delta_aktif': delta_aktif,
                    'net_growth_pct': net_growth_pct,
                    'gross_mutasi': gross_mutasi,
                    'total_aktivitas': total_aktivitas,
                    'churn_rate': churn_rate,
                    'activity_index': activity_index,
                    'turnover_ratio': turnover_ratio,
                    'tps': kt.get('tps', 0)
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
                    'aktif': aktif_curr,
                    'aktif_prev': c3,
                    'baru': baru,
                    'tms': tms,
                    'ubah': ubah,
                    'delta_aktif': delta_aktif,
                    'net_growth_pct': net_growth_pct,
                    'gross_mutasi': gross_mutasi,
                    'total_aktivitas': total_aktivitas,
                    'churn_rate': churn_rate,
                    'activity_index': activity_index,
                    'turnover_ratio': turnover_ratio,
                    'tps': kd.get('tps', 0)
                }

        if results:
            rates = [d['churn_rate'] for d in results.values()]
            mean_rate = sum(rates) / len(rates)
            median_rate = statistics.median(rates)

            for kec, d in results.items():
                cr = d['churn_rate']
                net_g = d['net_growth_pct']

                if cr == 0:
                    d['tier'] = 'Tidak ada penambahan/pencoretan'
                    d['tier_code'] = 'LOW'
                    d['color'] = '#107C41'
                elif cr >= mean_rate * 1.20:
                    d['tier'] = "Perubahan tinggi"
                    d['tier_code'] = "HIGH"
                    d['color'] = "#C62828"
                elif cr >= mean_rate * 0.75:
                    d['tier'] = "Perubahan sedang"
                    d['tier_code'] = "MEDIUM"
                    d['color'] = "#ED6C02"
                else:
                    d['tier'] = "Perubahan rendah"
                    d['tier_code'] = "LOW"
                    d['color'] = "#107C41"

                if cr > 0 and cr >= median_rate:
                    if net_g >= 0:
                        d['quadrant'] = "Tinggi, bertambah"
                        d['quadrant_desc'] = "Penambahan dan pencoretan relatif tinggi; jumlah bersih tetap atau bertambah. Periksa dokumen pemilih baru."
                        d['q_code'] = "Q1"
                    else:
                        d['quadrant'] = "Tinggi, berkurang"
                        d['quadrant_desc'] = "Penambahan dan pencoretan relatif tinggi; jumlah bersih berkurang. Periksa dasar pencoretan."
                        d['q_code'] = "Q2"
                else:
                    if net_g < 0:
                        d['quadrant'] = "Rendah, berkurang"
                        d['quadrant_desc'] = "Penambahan dan pencoretan relatif rendah; jumlah bersih berkurang. Lakukan pemeriksaan rutin."
                        d['q_code'] = "Q3"
                    else:
                        d['quadrant'] = "Rendah, tetap/bertambah"
                        d['quadrant_desc'] = "Penambahan dan pencoretan relatif rendah; jumlah bersih tetap atau bertambah. Lakukan pemeriksaan rutin."
                        d['q_code'] = "Q4"

        return results

    def draw_view_volatilitas_dinamika(self, selected_kec=None):
        """Perspektif 5: Peringkat Volatilitas Mutasi Pemilih, Matriks Kuadran Dinamika, & Beban Aktivitas Wilayah."""
        slice_data = self.get_active_timeline_slice()
        vol_data = self.calculate_volatility_dataset(slice_data if len(slice_data) >= 2 else None)
        if not vol_data:
            ax1 = self.axes[0, 0]
            ax1.text(0.5, 0.5, "Data belum dimuat untuk kalkulasi volatilitas.", ha='center', va='center', fontsize=9)
            return

        sorted_vol = sorted(vol_data.items(), key=lambda x: x[1]['churn_rate'], reverse=True)
        tot_aktif = sum(d['aktif'] for _, d in sorted_vol)
        tot_mutasi = sum(d['gross_mutasi'] for _, d in sorted_vol)
        kab_churn = (tot_mutasi / max(1, tot_aktif)) * 100

        if selected_kec is None:
            # === KABUPATEN LEVEL: 12 KECAMATAN ===

            # Chart 1: Peringkat Laju Volatilitas Mutasi per Kecamatan (% Gross Churn)
            ax1 = self.axes[0, 0]
            ax1.set_aspect('auto')
            k_names = [self.get_short_names([k])[0] for k, _ in reversed(sorted_vol)]
            k_rates = [d['churn_rate'] for _, d in reversed(sorted_vol)]
            k_cols = [d['color'] for _, d in reversed(sorted_vol)]

            y_pos = range(len(k_names))
            bars1 = ax1.barh(y_pos, k_rates, color=k_cols, alpha=0.88, height=0.62)
            ax1.set_yticks(y_pos)
            ax1.set_yticklabels(k_names, fontsize=7.0)
            ax1.axvline(kab_churn, color='#1F497D', linestyle='--', linewidth=1.0, label=f'Rerata Kab ({kab_churn:.2f}%)')
            ax1.margins(x=0.25, y=0.04)
            ax1.grid(axis='x', linestyle='--', alpha=0.35)
            ax1.set_facecolor('#FFFFFF')
            ax1.set_title("Peringkat Tingkat Volatilitas Mutasi per Kecamatan (% Gross Churn)", fontsize=8.5, fontweight='bold', color='#1F497D', pad=6)
            ax1.legend(loc='lower right', fontsize=6.8, frameon=True)

            for bar, rate, (_, d) in zip(bars1, k_rates, reversed(sorted_vol)):
                w = bar.get_width()
                ax1.annotate(f"{rate:.2f}% ({d['gross_mutasi']:,})",
                             xy=(w, bar.get_y() + bar.get_height()/2),
                             xytext=(3, 0), textcoords="offset points",
                             ha='left', va='center', fontsize=6.5, fontweight='bold', color=d['color'])

            # Chart 2: Matriks Kuadran Dinamika Wilayah (Pertumbuhan vs Volatilitas)
            ax2 = self.axes[0, 1]
            ax2.set_aspect('auto')
            xs = [d['net_growth_pct'] for _, d in sorted_vol]
            ys = [d['churn_rate'] for _, d in sorted_vol]
            sizes = [max(35, min(220, (d['aktif'] / max(1, tot_aktif)) * 500)) for _, d in sorted_vol]
            cols = [d['color'] for _, d in sorted_vol]

            ax2.scatter(xs, ys, s=sizes, c=cols, alpha=0.85, edgecolors='#1A1A1A', linewidth=0.8)
            med_y = sorted(ys)[len(ys)//2]
            ax2.axvline(0, color='#666666', linestyle='--', linewidth=0.8)
            ax2.axhline(med_y, color='#666666', linestyle='--', linewidth=0.8)

            min_x = min(min(xs) - 0.5, -0.6)
            max_x = max(max(xs) + 0.5, 0.6)
            min_y = min(ys) * 0.75
            max_y = max(ys) * 1.18
            ax2.set_xlim(min_x, max_x)
            ax2.set_ylim(min_y, max_y)

            ax2.text(max_x*0.95, max_y*0.96, "Q1: Ekspansif Dinamis", ha='right', va='top', fontsize=6.5, fontweight='bold', color='#2E7D32', alpha=0.75)
            ax2.text(min_x*0.95, max_y*0.96, "Q2: Pembersihan Agresif", ha='left', va='top', fontsize=6.5, fontweight='bold', color='#C62828', alpha=0.75)
            ax2.text(min_x*0.95, min_y*1.08, "Q3: Erosi Pasif", ha='left', va='bottom', fontsize=6.5, fontweight='bold', color='#E65100', alpha=0.75)
            ax2.text(max_x*0.95, min_y*1.08, "Q4: Konsolidasi Stabil", ha='right', va='bottom', fontsize=6.5, fontweight='bold', color='#0288D1', alpha=0.75)

            for _, d in sorted_vol:
                s_name = self.get_short_names([_])[0]
                ax2.annotate(s_name, (d['net_growth_pct'], d['churn_rate']),
                             xytext=(0, 4), textcoords="offset points",
                             ha='center', fontsize=6.5, fontweight='bold', color='#0F2C59')

            ax2.set_xlabel("Laju Pertumbuhan Bersih Net Growth (%)", fontsize=7.2, fontweight='bold', color='#333333')
            ax2.set_ylabel("Tingkat Volatilitas Mutasi (%)", fontsize=7.2, fontweight='bold', color='#333333')
            ax2.set_title("Matriks Kuadran Dinamika & Tipologi Kerawanan Pengawasan", fontsize=8.5, fontweight='bold', color='#1F497D', pad=6)
            ax2.grid(True, linestyle='--', alpha=0.35)
            ax2.set_facecolor('#FFFFFF')

            # Chart 3: Komposisi Beban Mutasi (Baru Masuk vs TMS Keluar vs Ubah Data)
            ax3 = self.axes[1, 0]
            ax3.set_aspect('auto')
            k_names_rev = [self.get_short_names([k])[0] for k, _ in reversed(sorted_vol)]
            baru_v = [d['baru'] for _, d in reversed(sorted_vol)]
            tms_v = [d['tms'] for _, d in reversed(sorted_vol)]
            ubah_v = [d['ubah'] for _, d in reversed(sorted_vol)]

            y_p3 = range(len(k_names_rev))
            ax3.barh(y_p3, baru_v, color='#107C41', alpha=0.88, height=0.62, label='Pemilih Baru')
            ax3.barh(y_p3, tms_v, left=baru_v, color='#D83B01', alpha=0.88, height=0.62, label='Pemilih TMS')
            b_left3 = [b + t for b, t in zip(baru_v, tms_v)]
            ax3.barh(y_p3, ubah_v, left=b_left3, color='#6A1B9A', alpha=0.85, height=0.62, label='Ubah Data')

            ax3.set_yticks(y_p3)
            ax3.set_yticklabels(k_names_rev, fontsize=7.0)
            ax3.margins(x=0.15, y=0.04)
            ax3.grid(axis='x', linestyle='--', alpha=0.35)
            ax3.set_facecolor('#FFFFFF')
            ax3.set_title("Komposisi Beban Mutasi: Baru Masuk vs TMS vs Ubah Data", fontsize=8.5, fontweight='bold', color='#1F497D', pad=6)
            ax3.legend(loc='lower right', fontsize=6.8, frameon=True)

            for i, (tot_act, (_, d)) in enumerate(zip(b_left3, reversed(sorted_vol))):
                tot_w = tot_act + d['ubah']
                ax3.annotate(f"{tot_w:,}", xy=(tot_w, i), xytext=(3, 0), textcoords="offset points",
                             ha='left', va='center', fontsize=6.5, fontweight='bold', color='#333333')

            # Chart 4: Dinamika Tersembunyi: Mutasi Kotor (Gross) vs Selisih Bersih (Net)
            ax4 = self.axes[1, 1]
            ax4.set_aspect('auto')
            k_names_s = [self.get_short_names([k])[0] for k, _ in sorted_vol]
            gross_v = [d['gross_mutasi'] for _, d in sorted_vol]
            net_abs_v = [abs(d['delta_aktif']) for _, d in sorted_vol]

            x_p4 = list(range(len(k_names_s)))
            w4 = 0.38
            ax4.bar([x - w4/2 for x in x_p4], gross_v, width=w4, color='#1F497D', alpha=0.88, label='Mutasi Kotor (Baru+TMS)')
            ax4.bar([x + w4/2 for x in x_p4], net_abs_v, width=w4, color='#0288D1', alpha=0.85, label='Selisih Bersih (|Δ|)')

            ax4.set_xticks(x_p4)
            ax4.set_xticklabels(k_names_s, rotation=35, ha='right', fontsize=7.0)
            ax4.margins(x=0.04, y=0.18)
            ax4.grid(axis='y', linestyle='--', alpha=0.35)
            ax4.set_facecolor('#FFFFFF')
            ax4.set_title("Dinamika Tersembunyi: Mutasi Kotor (Gross Churn) vs Selisih Bersih (|Δ|)", fontsize=8.5, fontweight='bold', color='#1F497D', pad=6)
            ax4.legend(loc='upper right', fontsize=6.8, frameon=True)

            for x, g_val in zip(x_p4, gross_v):
                ax4.annotate(f"{g_val:,}", xy=(x - w4/2, g_val), xytext=(0, 2), textcoords="offset points",
                             ha='center', va='bottom', fontsize=6.0, fontweight='bold', color='#1F497D')

        else:
            # === SINGLE KECAMATAN FOCUS ===
            kd = vol_data.get(selected_kec)
            if not kd:
                return

            rank_idx = next((i for i, (k, _) in enumerate(sorted_vol, 1) if k == selected_kec), 1)

            # Chart 1: Donut Komposisi Beban Aktivitas di Kecamatan Terpilih
            ax1 = self.axes[0, 0]
            ax1.set_aspect('equal')
            act_vals = [kd['baru'], kd['tms'], kd['ubah']]
            act_lbls = ['Pemilih Baru', 'Pemilih TMS', 'Ubah Data']
            act_cols = ['#107C41', '#D83B01', '#6A1B9A']
            f_vals = [v for v in act_vals if v > 0]
            f_lbls = [l for l, v in zip(act_lbls, act_vals) if v > 0]
            f_cols = [c for c, v in zip(act_cols, act_vals) if v > 0]

            if f_vals:
                wedges, texts, autotexts = ax1.pie(
                    f_vals, autopct='%1.1f%%', colors=f_cols, startangle=90, pctdistance=0.72,
                    textprops=dict(color="#FFFFFF", fontsize=7.5, weight='bold')
                )
                centre_circle = plt.Circle((0, 0), 0.52, fc='#FFFFFF')
                ax1.add_artist(centre_circle)
                ax1.text(0, 0, f"Total\n{kd['total_aktivitas']:,}", ha='center', va='center', fontsize=7.5, fontweight='bold', color='#1F497D')
                ax1.legend(wedges, f_lbls, loc='center left', bbox_to_anchor=(0.95, 0.5), fontsize=7.2, frameon=False)
                ax1.set_title(f"Komposisi Aktivitas - Kec. {selected_kec} (Rank #{rank_idx})", fontsize=8.5, fontweight='bold', color='#1F497D', pad=6)

            # Chart 2: Perbandingan Volatilitas Kecamatan vs Rerata Kabupaten
            ax2 = self.axes[0, 1]
            ax2.set_aspect('auto')
            comp_metrics = ['Laju Volatilitas (%)', 'Indeks Aktivitas (%)', 'Pertumbuhan Bersih (%)']
            k_vals = [kd['churn_rate'], kd['activity_index'], kd['net_growth_pct']]
            kab_act = (sum(d['total_aktivitas'] for _, d in sorted_vol) / max(1, tot_aktif)) * 100
            kab_net = (sum(d['delta_aktif'] for _, d in sorted_vol) / max(1, sum(d['aktif_prev'] for _, d in sorted_vol))) * 100
            kab_vals = [kab_churn, kab_act, kab_net]

            x_c = list(range(len(comp_metrics)))
            w_c = 0.35
            ax2.bar([x - w_c/2 for x in x_c], k_vals, width=w_c, color=kd['color'], alpha=0.88, label=f"Kec. {selected_kec}")
            ax2.bar([x + w_c/2 for x in x_c], kab_vals, width=w_c, color='#1F497D', alpha=0.85, label="Rerata Kabupaten")
            ax2.set_xticks(x_c)
            ax2.set_xticklabels(comp_metrics, fontsize=7.2)
            ax2.margins(x=0.1, y=0.20)
            ax2.grid(axis='y', linestyle='--', alpha=0.35)
            ax2.set_facecolor('#FFFFFF')
            ax2.set_title("Benchmarking: Kecamatan vs Rerata Kabupaten", fontsize=8.5, fontweight='bold', color='#1F497D', pad=6)
            ax2.legend(loc='upper right', fontsize=7.0, frameon=True)

            for x, kv in zip(x_c, k_vals):
                ax2.annotate(f"{kv:+.2f}%", xy=(x - w_c/2, kv), xytext=(0, 2), textcoords="offset points",
                             ha='center', va='bottom' if kv >= 0 else 'top', fontsize=6.8, fontweight='bold', color=kd['color'])
            for x, kbv in zip(x_c, kab_vals):
                ax2.annotate(f"{kbv:+.2f}%", xy=(x + w_c/2, kbv), xytext=(0, 2), textcoords="offset points",
                             ha='center', va='bottom' if kbv >= 0 else 'top', fontsize=6.8, fontweight='bold', color='#1F497D')

            # Chart 3: Rasio Alasan Pengurangan TMS di Kecamatan Terpilih
            ax3 = self.axes[1, 0]
            ax3.set_aspect('equal')
            st_kd = self.summary_stats.get('per_kec', {}).get(selected_kec, {})
            t_list = st_kd.get('tms_list', [0]*9)
            tms_labels = ['Pindah', 'Mati', 'Ganda', 'Lainnya']
            tms_vals = [t_list[3], t_list[0], t_list[1], sum(t_list[4:8]) + t_list[2]]
            f_tlbls = [l for l, v in zip(tms_labels, tms_vals) if v > 0]
            f_tvals = [v for v in tms_vals if v > 0]
            f_tcols = ['#0078D4', '#E81123', '#FFB900', '#888888'][:len(f_tvals)]

            if f_tvals:
                wedges, texts, autotexts = ax3.pie(
                    f_tvals, autopct='%1.1f%%', colors=f_tcols, startangle=140, pctdistance=0.72,
                    textprops=dict(color="#FFFFFF", fontsize=7.2, weight='bold')
                )
                centre_c3 = plt.Circle((0, 0), 0.52, fc='#FFFFFF')
                ax3.add_artist(centre_c3)
                ax3.text(0, 0, f"TMS\n{kd['tms']:,}", ha='center', va='center', fontsize=7.5, fontweight='bold', color='#C62828')
                ax3.legend(wedges, f_tlbls, loc='center left', bbox_to_anchor=(0.95, 0.5), fontsize=7.0, frameon=False)
                ax3.set_title(f"Rincian Penyebab TMS - Kec. {selected_kec}", fontsize=8.5, fontweight='bold', color='#1F497D', pad=6)

            # Chart 4: Profil Tipologi Kerawanan & Beban TPS
            ax4 = self.axes[1, 1]
            ax4.set_aspect('auto')
            tps_cnt = kd.get('tps', 0)
            avg_load = (kd['aktif'] / max(1, tps_cnt)) if tps_cnt > 0 else 0

            bars_load = ax4.bar(['Beban Pemilih/TPS'], [avg_load], color='#ED6C02' if avg_load >= 450 else '#0078D4', width=0.4, alpha=0.88)
            ax4.axhline(500, color='#C62828', linestyle='--', linewidth=1.2, label='Batas Regulasi (500/TPS)')
            ax4.set_ylim(0, max(550, avg_load * 1.25))
            ax4.margins(x=0.3)
            ax4.grid(axis='y', linestyle='--', alpha=0.35)
            ax4.set_facecolor('#FFFFFF')
            ax4.set_title(f"Tipologi Kerawanan: {kd['quadrant']}\n(Beban: {avg_load:.1f} Pemilih/TPS pada {tps_cnt} TPS)", fontsize=8.5, fontweight='bold', color='#1F497D', pad=6)
            ax4.legend(loc='upper right', fontsize=7.0, frameon=True)
            for bar in bars_load:
                h = bar.get_height()
                ax4.annotate(f"{h:.1f}", xy=(bar.get_x() + bar.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=7.5, fontweight='bold')

    def generate_narasi(self, tot_c3, tot_tms, tot_baru, tot_hasil, tot_kpu, tot_diff, discrepancies):
        """Membuat teks draf saran perbaikan otomatis berdasarkan temuan selisih."""
        periode = self.periode_entry.get()

        narasi = []
        narasi.append("================================================================================")
        narasi.append("DRAF CATATAN HASIL PENGAWASAN & SARAN PERBAIKAN PDPB")
        narasi.append("BAWASLU KABUPATEN TOJO UNA-UNA")
        narasi.append(f"Tahapan: {periode}")
        narasi.append("================================================================================\n")

        narasi.append("1. FAKTA DATA REKAPITULASI:")
        narasi.append(f"   a. Jumlah Pemilih Awal (Berita Acara TW Sebelumnya)         : {tot_c3:,} pemilih.")
        narasi.append(f"   b. Pemilih Tidak Memenuhi Syarat (TMS) Sidalih              : {tot_tms:,} pemilih.")
        narasi.append(f"   c. Pemilih Baru Sidalih                                     : {tot_baru:,} pemilih.")
        narasi.append(f"   d. Hasil Matematis Form A (Awal - TMS + Baru)               : {tot_hasil:,} pemilih.")
        narasi.append(f"   e. Jumlah Pemilih Aktif pada Dashboard Sidalih KPU          : {tot_kpu:,} pemilih.\n")

        if not discrepancies:
            narasi.append("2. KESIMPULAN PENGAWASAN:")
            narasi.append("   [STATUS: SINKRON / KLOP 100%]")
            narasi.append("   Seluruh angka pergerakan pemilih pada Sidalih KPU telah memenuhi prinsip pembukuan")
            narasi.append("   dan matematika pemutakhiran data secara akurat dan akuntabel.")
        else:
            narasi.append(f"2. TEMUAN KETIDAKSESUAIAN (SELISIH {tot_diff:+d} PEMILIH):")
            narasi.append(f"   Terdapat selisih sebanyak {abs(tot_diff)} pemilih antara hasil pembukuan Berita Acara ({tot_hasil:,})")
            narasi.append(f"   dengan angka pemilih aktif yang ditampilkan pada sistem Sidalih KPU ({tot_kpu:,}).\n")
            narasi.append("   Rincian sebaran kecamatan yang mengalami selisih:")
            for kec, diff, c3, kpu, tms, baru in discrepancies:
                narasi.append(f"   - Kecamatan {kec:<18}: BA Seharusnya {c3-tms+baru:,} | Tercatat KPU {kpu:,} | Selisih {diff:+d}")
            narasi.append("\n3. SARAN PERBAIKAN KEPADA KPU KABUPATEN TOJO UNA-UNA:")
            narasi.append("   a. Melakukan penelusuran identitas (by name by address) terhadap pemilih yang menjadi selisih")
            narasi.append("      pada kecamatan-kecamatan di atas.")
            narasi.append("   b. Memberikan penjelasan tertulis mengenai status data tersebut (apakah berasal dari reaktivasi")
            narasi.append("      data pemilih ubah status, pemilih pindah masuk antar-daerah, atau anomali sistem).")
            narasi.append("   c. Memastikan data telah disinkronkan sebelum Rapat Pleno Terbuka Rekapitulasi PDPB.")

        self.txt_narasi.delete('1.0', tk.END)
        self.txt_narasi.insert(tk.END, '\n'.join(narasi))

    def copy_narasi(self):
        text = self.txt_narasi.get('1.0', tk.END)
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        messagebox.showinfo("Sukses", "Teks narasi berhasil disalin ke Clipboard!")

    def copy_laporan_eksekutif(self):
        text = self.txt_laporan.get('1.0', tk.END).strip()
        if not text or "Silakan pilih dan muat" in text:
            messagebox.showwarning("Peringatan", "Belum ada laporan eksekutif untuk disalin!")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        messagebox.showinfo("Sukses", "Laporan Analisis Eksekutif berhasil disalin ke Clipboard!")

    def export_laporan_eksekutif(self):
        text = self.txt_laporan.get('1.0', tk.END).strip()
        if not text or "Silakan pilih dan muat" in text:
            messagebox.showwarning("Peringatan", "Belum ada laporan eksekutif untuk diekspor!")
            return
        periode_txt = self.periode_entry.get().strip().replace(' ', '_').replace('(', '').replace(')', '')
        default_fn = f"Laporan_Analisis_Eksekutif_PDPB_{periode_txt}.txt"
        fn = filedialog.asksaveasfilename(
            title="Simpan Laporan Analisis Eksekutif",
            initialfile=default_fn,
            defaultextension=".txt",
            filetypes=[("File Dokumen Teks (*.txt)", "*.txt"), ("File Dokumen Markdown (*.md)", "*.md"), ("Semua File (*.*)", "*.*")]
        )
        if fn:
            try:
                with open(fn, 'w', encoding='utf-8') as f:
                    f.write(text)
                messagebox.showinfo("Sukses", f"Laporan Analisis Eksekutif berhasil disimpan ke:\n{fn}")
            except Exception as e:
                messagebox.showerror("Error", f"Gagal menyimpan file:\n{e}")

    def generate_report_diagrams(self, out_dir):
        """Menghasilkan 4 diagram visual resolusi tinggi (250 DPI) untuk disisipkan ke laporan eksekutif PDF & Word."""
        rc_overrides = {
            'font.sans-serif': 'Arial',
            'axes.edgecolor': '#CBD5E1',
            'axes.linewidth': 0.8,
        }
        with plt.rc_context(rc_overrides):
            return self._generate_report_diagrams_inner(out_dir)

    def _generate_report_diagrams_inner(self, out_dir):

        st = self.summary_stats
        prof = self._active_profile()
        per_kec = st.get('per_kec', {})
        kec_names = st.get('kec_names') or self._active_regions()
        tot_tms = st.get('tot_tms', 0)
        tot_tms_cats = st.get('tot_tms_cats', [0]*9)
        tot_dis_cats = st.get('tot_dis_cats', [0]*7)
        tot_disabilitas = tot_dis_cats[6] if len(tot_dis_cats) > 6 else sum(tot_dis_cats[:6])

        paths = {}

        # 1. DIAGRAM 1: Dinamika Mutasi & Komposisi TMS
        fig1, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.0, 3.4), dpi=250, gridspec_kw={'width_ratios': [1.35, 1.0]})
        try:
            fig1.patch.set_facecolor('#FFFFFF')

            y_pos = range(len(kec_names))
            baru_vals = [per_kec[k].get('total_baru', per_kec[k].get('baru', 0)) for k in kec_names]
            tms_vals = [per_kec[k].get('tms_sum', per_kec[k].get('tms', 0)) for k in kec_names]

            bar_h = 0.38
            y_pos_b = [p + bar_h/2 for p in y_pos]
            y_pos_t = [p - bar_h/2 for p in y_pos]

            ax1.barh(y_pos_b, baru_vals, height=bar_h, color='#107C41', label='Pemilih Baru', alpha=0.9)
            ax1.barh(y_pos_t, tms_vals, height=bar_h, color='#D83B01', label='Pemilih TMS', alpha=0.85)
            ax1.set_yticks(y_pos)
            ax1.set_yticklabels(kec_names, fontsize=7.2)
            ax1.set_xlabel("Jumlah Pemilih", fontsize=7.5, fontweight='bold', color='#1E293B')
            ax1.set_title(f"Mutasi Pemilih per {prof.sub_unit_label} (Baru vs TMS)", fontsize=8.5, fontweight='bold', color='#0F2C59', pad=8)
            ax1.grid(axis='x', linestyle='--', alpha=0.35)
            ax1.legend(loc='lower right', fontsize=7.0, framealpha=0.9)
            ax1.set_facecolor('#FAFAFA')

            if tot_tms > 0:
                tms_lbls = ['Meninggal', 'Pindah', 'Ganda', 'Bwh Umur', 'Lainnya']
                m = st.get('tot_meninggal', 0)
                p = st.get('tot_pindah', 0)
                g = st.get('tot_ganda', 0)
                u = tot_tms_cats[2] if len(tot_tms_cats) > 2 else 0
                o = sum(tot_tms_cats[4:8]) if len(tot_tms_cats) > 7 else 0
                vals = [m, p, g, u, o]
                pie_colors = ['#0F2C59', '#1F497D', '#2563EB', '#F59E0B', '#94A3B8']

                p_vals = []
                p_lbls = []
                p_cols = []
                for v, l, c in zip(vals, tms_lbls, pie_colors):
                    if v > 0:
                        p_vals.append(v)
                        p_lbls.append(f"{l}\n({v:,})")
                        p_cols.append(c)

                if p_vals:
                    wedges, texts, autotexts = ax2.pie(
                        p_vals, labels=p_lbls, colors=p_cols, autopct='%1.1f%%',
                        startangle=140, pctdistance=0.72,
                        textprops={'fontsize': 6.8, 'color': '#1E293B'},
                        wedgeprops=dict(width=0.48, edgecolor='#FFFFFF', linewidth=1.5)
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
                key=lambda x: x[1], reverse=True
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

        # 3. DIAGRAM 3: Beban Kepadatan TPS vs Acuan Pemilu 300 & Pilkada 500
        fig3, ax3 = plt.subplots(figsize=(8.0, 3.2), dpi=250)
        try:
            fig3.patch.set_facecolor('#FFFFFF')

            tps_ranked = sorted(
                [(k, v.get('total_kpu', v.get('aktif', 0)), v.get('tps', 0), (v.get('total_kpu', v.get('aktif', 0)) / max(1, v.get('tps', 0)))) for k, v in per_kec.items()],
                key=lambda x: x[3], reverse=True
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
            ax3.set_title("Kepadatan Rata-rata Pemilih per TPS (Acuan Pemilu 300 & Pilkada 500)",
                          fontsize=8.5, fontweight='bold', color='#0F2C59', pad=8)
            ax3.grid(axis='y', linestyle='--', alpha=0.35)
            ax3.set_facecolor('#FAFAFA')

            ax3.axhline(300, color='#2563EB', linestyle='--', linewidth=1.1, label='Acuan Pemilu (300/TPS)')
            ax3.axhline(500, color='#DC2626', linestyle='--', linewidth=1.2, label='Acuan Pilkada (500/TPS)')

            for bar, val, tps in zip(bars, t_dens, t_cnts):
                ax3.annotate(f"{val:.1f}\n({tps} TPS)",
                             xy=(bar.get_x() + bar.get_width()/2, val),
                             xytext=(0, 4), textcoords="offset points",
                             ha='center', va='bottom', fontsize=6.2, fontweight='bold',
                             color='#1E293B')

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

            strict_periods = getattr(self, 'require_consecutive_periods', False)
            t_data = self.timeline_datasets if hasattr(self, 'timeline_datasets') and self.timeline_datasets and (len(self.timeline_datasets) >= 2 or strict_periods) else []
            if not t_data:
                t_data = ([{'label': self.periode_entry.get().strip() if hasattr(self, 'periode_entry') else 'Realisasi Berjalan',
                            'total_kpu': st.get('tot_kpu', 0)}] if strict_periods else [
                    {'label': 'Baseline BA TW II (Juni 2026)', 'total_kpu': st.get('tot_c3', 0)},
                    {'label': self.periode_entry.get().strip() if hasattr(self, 'periode_entry') else 'Realisasi Berjalan', 'total_kpu': st.get('tot_kpu', 0)}
                ])

            N = len(t_data)
            hist_x = list(range(N))
            if strict_periods and all('sort_key' in d for d in t_data):
                quarter_ids = [d['sort_key'][0] * 4 + (d['sort_key'][1] - 1) // 3 for d in t_data]
                hist_x = [q - quarter_ids[0] for q in quarter_ids]
            else:
                quarter_ids = []
            can_project = not strict_periods or (N >= 2 and len(quarter_ids) == N and
                                                 all(b - a == 1 for a, b in zip(quarter_ids, quarter_ids[1:])))
            if strict_periods:
                from data_analysis import forecast
                can_project = forecast(t_data) is not None
            self.report_projection_available = can_project
            hist_y = [d.get('total_kpu', 0) for d in t_data]
            m, c, r2, s_yx = calculate_ols_regression(hist_x, hist_y) if can_project else (0, 0, 0, 0)

            step_growth = hist_y[-1] - hist_y[-2] if N >= 2 else (hist_y[-1] * 0.005)
            proj_mod_1 = int(round(m * N + c))
            proj_mod_2 = int(round(m * (N + 1) + c))
            band = max(abs(step_growth) * 0.5, s_yx * 1.5, 50.0)

            proj_agr_1 = int(round(proj_mod_1 + band))
            proj_kons_1 = int(round(proj_mod_1 - band))
            proj_agr_2 = int(round(proj_mod_2 + band * 1.4))
            proj_kons_2 = int(round(proj_mod_2 - band * 1.4))
            if strict_periods and can_project:
                from data_analysis import projection_scenarios
                proj_kons_1, proj_mod_1, proj_agr_1, proj_kons_2, proj_mod_2, proj_agr_2 = projection_scenarios(m, c, s_yx, N)

            short_lbls = [d['label'].replace("Triwulan ", "TW ").replace(" (September 2026)", " (Sep)").replace(" (Juni 2026)", " (Jun)").replace("Baseline ", "") for d in t_data]
            if strict_periods and quarter_ids:
                actual_labels = dict(zip(quarter_ids, short_lbls))
                short_lbls = [actual_labels.get(q, f"Jeda TW {q % 4 + 1} {q // 4}")
                              for q in range(quarter_ids[0], quarter_ids[-1] + 1)]

            if strict_periods:
                for i in range(N - 1):
                    if hist_x[i + 1] - hist_x[i] == 1:
                        ax4.plot(hist_x[i:i + 2], hist_y[i:i + 2], color='#0F2C59', linewidth=2.4)
                ax4.scatter(hist_x, hist_y, color='#0F2C59', label='Realisasi Historis')
            else:
                ax4.plot(hist_x, hist_y, color='#0F2C59', linewidth=2.4, marker='o', markersize=6, label='Realisasi Historis')

            px = [hist_x[-1], hist_x[-1] + 1, hist_x[-1] + 2]
            p_mod = [hist_y[-1], proj_mod_1, proj_mod_2]
            p_agr = [hist_y[-1], proj_agr_1, proj_agr_2]
            p_kons = [hist_y[-1], proj_kons_1, proj_kons_2]

            if can_project:
                ax4.plot(px, p_mod, color='#0288D1', linewidth=1.8, linestyle='--', marker='o', markersize=5, label=f'Moderat ({proj_mod_1:,})')
                ax4.plot(px, p_agr, color='#107C41', linewidth=1.4, linestyle=':', marker='^', markersize=4.5, label=f'Agresif ({proj_agr_1:,})')
                ax4.plot(px, p_kons, color='#D83B01', linewidth=1.4, linestyle=':', marker='v', markersize=4.5, label=f'Konservatif ({proj_kons_1:,})')
                ax4.fill_between(px, p_kons, p_agr, color='#0288D1', alpha=0.12, label='Rentang Kepercayaan Estimasi')

            all_x = list(range(hist_x[-1] + (3 if can_project else 1)))
            all_lbls = short_lbls + (['Proyeksi (T+1)', 'Proyeksi (T+2)'] if can_project else [])
            ax4.set_xticks(all_x)
            ax4.set_xticklabels(all_lbls, fontsize=7.0, rotation=15, ha='right')
            ax4.set_ylabel("Jumlah Pemilih", fontsize=7.5, fontweight='bold', color='#1E293B')
            ax4.set_title((f"Model Regresi Tren Deret Waktu & Proyeksi Pertumbuhan (Model OLS R²: {r2:.3f})"
                           if can_project else "Tren historis: proyeksi menunggu triwulan berurutan"),
                          fontsize=8.5, fontweight='bold', color='#0F2C59', pad=8)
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

        # 5. DIAGRAM 5: Volatilitas Mutasi & Matriks Kuadran Tipologi Kerawanan
        vol_d = self.calculate_volatility_dataset()
        if vol_d:
            fig5, (ax5_1, ax5_2) = plt.subplots(1, 2, figsize=(8.0, 3.2), dpi=250, gridspec_kw={'width_ratios': [1.15, 1.0]})
            try:
                fig5.patch.set_facecolor('#FFFFFF')

                s_vol = sorted(vol_d.items(), key=lambda x: x[1]['churn_rate'], reverse=True)
                k_names_v = [self.get_short_names([k])[0] for k, _ in reversed(s_vol)]
                k_rates_v = [d['churn_rate'] for _, d in reversed(s_vol)]
                k_cols_v = [d['color'] for _, d in reversed(s_vol)]
                y_pv = range(len(k_names_v))

                tot_act = sum(d['aktif'] for _, d in s_vol)
                tot_mut = sum(d['gross_mutasi'] for _, d in s_vol)
                kab_cr = (tot_mut / max(1, tot_act)) * 100

                # Subplot 1: Peringkat Volatilitas Mutasi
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
                    w_val = b_item.get_width()
                    ax5_1.annotate(f"{r_val:.2f}% ({dv['gross_mutasi']:,})",
                                   xy=(w_val, b_item.get_y() + b_item.get_height()/2),
                                   xytext=(3, 0), textcoords="offset points",
                                   ha='left', va='center', fontsize=6.2, fontweight='bold', color=dv['color'])

                # Subplot 2: Matriks 4-Kuadran Tipologi Kerawanan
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

                ax5_2.text(max_x_v*0.95, max_y_v*0.96, "Q1: Ekspansif Dinamis", ha='right', va='top', fontsize=6.0, fontweight='bold', color='#107C41')
                ax5_2.text(min_x_v*0.95, max_y_v*0.96, "Q2: Pembersihan Agresif", ha='left', va='top', fontsize=6.0, fontweight='bold', color='#C62828')
                ax5_2.text(min_x_v*0.95, min_y_v*1.08, "Q3: Erosi Pasif", ha='left', va='bottom', fontsize=6.0, fontweight='bold', color='#D83B01')
                ax5_2.text(max_x_v*0.95, min_y_v*1.08, "Q4: Konsolidasi Stabil", ha='right', va='bottom', fontsize=6.0, fontweight='bold', color='#0288D1')

                for _, dv in s_vol:
                    s_n = self.get_short_names([_])[0]
                    ax5_2.annotate(s_n, (dv['net_growth_pct'], dv['churn_rate']),
                                   xytext=(0, 3), textcoords="offset points",
                                   ha='center', fontsize=6.0, fontweight='bold', color='#0F2C59')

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

        return paths, (m, c, r2, s_yx, proj_kons_1, proj_mod_1, proj_agr_1, proj_kons_2, proj_mod_2, proj_agr_2)

    def export_laporan_pdf(self):
        """Mengekspor Laporan Analisis Eksekutif ke format PDF dengan diagram visual ala laporan penasehat eksekutif."""
        if not hasattr(self, 'summary_stats') or not self.summary_stats or not self.summary_stats.get('per_kec'):
            messagebox.showwarning("Peringatan", "Silakan pilih dan muat file Sidalih (.mhtml / .html) terlebih dahulu untuk mengekspor Laporan PDF!")
            return

        periode_txt = self.periode_entry.get().strip().replace(' ', '_').replace('(', '').replace(')', '')
        default_fn = f"Laporan_Analisis_Eksekutif_PDPB_{periode_txt}.pdf"
        pdf_path = filedialog.asksaveasfilename(
            title="Simpan Laporan Analisis Eksekutif (PDF)",
            initialfile=default_fn,
            defaultextension=".pdf",
            filetypes=[("Dokumen PDF (*.pdf)", "*.pdf"), ("Semua File (*.*)", "*.*")]
        )
        if not pdf_path:
            return

        temp_dir = tempfile.mkdtemp()
        try:
            chart_paths, proj_metrics = self.generate_report_diagrams(temp_dir)
            periode_str = self.periode_entry.get().strip()

            self._build_reportlab_pdf(pdf_path, chart_paths, proj_metrics, periode_str)

            resp = messagebox.askyesno(
                "Sukses",
                f"Laporan Analisis Eksekutif (PDF) berhasil diekspor dengan diagram visual ke:\n{pdf_path}\n\nApakah Anda ingin langsung membuka file PDF ini sekarang?"
            )
            if resp:
                try:
                    os.startfile(pdf_path)
                except Exception:
                    pass
        except Exception as e:
            messagebox.showerror("Error", f"Gagal mengekspor laporan ke PDF:\n{e}")
        finally:
            try:
                import shutil
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception:
                pass

    def export_laporan_docx(self):
        """Mengekspor Laporan Analisis Eksekutif ke format Microsoft Word (.docx) dengan tabel dan diagram visual asli."""
        if not hasattr(self, 'summary_stats') or not self.summary_stats or not self.summary_stats.get('per_kec'):
            messagebox.showwarning("Peringatan", "Silakan pilih dan muat file Sidalih (.mhtml / .html) terlebih dahulu untuk mengekspor Laporan Word!")
            return

        periode_txt = self.periode_entry.get().strip().replace(' ', '_').replace('(', '').replace(')', '')
        default_fn = f"Laporan_Analisis_Eksekutif_PDPB_{periode_txt}.docx"
        docx_path = filedialog.asksaveasfilename(
            title="Simpan Laporan Analisis Eksekutif (Word .docx)",
            initialfile=default_fn,
            defaultextension=".docx",
            filetypes=[("Dokumen Word (*.docx)", "*.docx"), ("Semua File (*.*)", "*.*")]
        )
        if not docx_path:
            return

        temp_dir = tempfile.mkdtemp()
        try:
            chart_paths, proj_metrics = self.generate_report_diagrams(temp_dir)
            periode_str = self.periode_entry.get().strip()

            self._build_python_docx(docx_path, chart_paths, proj_metrics, periode_str)

            resp = messagebox.askyesno(
                "Sukses",
                f"Laporan Analisis Eksekutif (Word .docx) berhasil diekspor ke:\n{docx_path}\n\nApakah Anda ingin langsung membuka file Word ini sekarang?"
            )
            if resp:
                try:
                    os.startfile(docx_path)
                except Exception:
                    pass
        except Exception as e:
            messagebox.showerror("Error", f"Gagal mengekspor laporan ke Word:\n{e}")
        finally:
            try:
                import shutil
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception:
                pass

    def _build_reportlab_pdf(self, pdf_path, chart_paths, proj_metrics, periode_str):
        st = self.summary_stats
        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            leftMargin=45,
            rightMargin=45,
            topMargin=50,
            bottomMargin=55
        )

        styles = getSampleStyleSheet()

        style_title = ParagraphStyle(
            'DocTitle', parent=styles['Normal'],
            fontName='Helvetica-Bold', fontSize=12, leading=15,
            textColor=colors.HexColor('#0F2C59'), alignment=1, spaceAfter=2
        )
        style_subtitle = ParagraphStyle(
            'DocSubtitle', parent=styles['Normal'],
            fontName='Helvetica-Bold', fontSize=8.5, leading=11,
            textColor=colors.HexColor('#1F497D'), alignment=1, spaceAfter=6
        )
        style_meta_lbl = ParagraphStyle(
            'MetaLbl', parent=styles['Normal'],
            fontName='Helvetica-Bold', fontSize=6.8, leading=8.5, textColor=colors.HexColor('#64748B')
        )
        style_meta_val = ParagraphStyle(
            'MetaVal', parent=styles['Normal'],
            fontName='Helvetica', fontSize=7.0, leading=9, textColor=colors.HexColor('#0F172A')
        )
        style_h1 = ParagraphStyle(
            'Heading1_Custom', parent=styles['Normal'],
            fontName='Helvetica-Bold', fontSize=9.5, leading=12,
            textColor=colors.HexColor('#0F2C59'), spaceBefore=7, spaceAfter=3, keepWithNext=True
        )
        style_body = ParagraphStyle(
            'Body_Custom', parent=styles['Normal'],
            fontName='Helvetica', fontSize=7.5, leading=10.5,
            textColor=colors.HexColor('#1E293B'), alignment=4, spaceAfter=3
        )
        style_bullet = ParagraphStyle(
            'Bullet_Custom', parent=styles['Normal'],
            fontName='Helvetica', fontSize=7.5, leading=10.5,
            textColor=colors.HexColor('#1E293B'), leftIndent=10, firstLineIndent=-6, spaceAfter=1.5
        )
        style_caption = ParagraphStyle(
            'Caption_Custom', parent=styles['Normal'],
            fontName='Helvetica-Oblique', fontSize=6.5, leading=8.5,
            textColor=colors.HexColor('#64748B'), alignment=1, spaceBefore=2, spaceAfter=6
        )
        style_kpi_lbl = ParagraphStyle(
            'KPILbl', parent=styles['Normal'],
            fontName='Helvetica-Bold', fontSize=6.2, leading=7.5, textColor=colors.HexColor('#64748B'), alignment=1
        )
        style_kpi_val = ParagraphStyle(
            'KPIVal', parent=styles['Normal'],
            fontName='Helvetica-Bold', fontSize=12, leading=14, textColor=colors.HexColor('#0F2C59'), alignment=1
        )
        style_kpi_sub = ParagraphStyle(
            'KPISub', parent=styles['Normal'],
            fontName='Helvetica', fontSize=6.2, leading=7.5, textColor=colors.HexColor('#475569'), alignment=1
        )
        style_th = ParagraphStyle(
            'TH_Custom', parent=styles['Normal'],
            fontName='Helvetica-Bold', fontSize=6.5, leading=8, textColor=colors.white, alignment=1
        )
        style_td = ParagraphStyle(
            'TD_Custom', parent=styles['Normal'],
            fontName='Helvetica', fontSize=6.5, leading=8, textColor=colors.HexColor('#1E293B')
        )
        style_td_c = ParagraphStyle(
            'TDC_Custom', parent=styles['Normal'],
            fontName='Helvetica', fontSize=6.5, leading=8, textColor=colors.HexColor('#1E293B'), alignment=1
        )
        style_td_r = ParagraphStyle(
            'TDR_Custom', parent=styles['Normal'],
            fontName='Helvetica', fontSize=6.5, leading=8, textColor=colors.HexColor('#1E293B'), alignment=2
        )
        style_td_tot = ParagraphStyle(
            'TDTot_Custom', parent=styles['Normal'],
            fontName='Helvetica-Bold', fontSize=6.5, leading=8, textColor=colors.HexColor('#0F2C59'), alignment=2
        )
        style_td_tot_c = ParagraphStyle(
            'TDTotC_Custom', parent=styles['Normal'],
            fontName='Helvetica-Bold', fontSize=6.5, leading=8, textColor=colors.HexColor('#0F2C59'), alignment=1
        )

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
        tot_dis_cats = st.get('tot_dis_cats', [0]*7)
        discrepancies = st.get('discrepancies', [])
        per_kec = st.get('per_kec', {})
        kec_names = st.get('kec_names') or self._active_regions()

        pct_lk = (tot_lk / tot_kpu * 100) if tot_kpu > 0 else 0
        pct_pr = (tot_pr / tot_kpu * 100) if tot_kpu > 0 else 0
        net_growth = tot_baru - tot_tms
        pct_growth = (net_growth / tot_c3 * 100) if tot_c3 > 0 else 0
        turnover = tot_baru + tot_tms
        avg_tps = (tot_kpu / tot_tps) if tot_tps > 0 else 0
        tot_disabilitas = tot_dis_cats[6] if len(tot_dis_cats) > 6 else sum(tot_dis_cats[:6])
        dis_prevalence = (tot_disabilitas / tot_kpu * 100) if tot_kpu > 0 else 0

        disc_dict = {kec: diff for kec, diff, *_ in discrepancies}
        klop_kecs = [k for k in kec_names if k not in disc_dict or disc_dict[k] == 0]
        disc_kecs_sorted = sorted([(k, disc_dict[k]) for k in disc_dict if disc_dict[k] != 0], key=lambda x: abs(x[1]), reverse=True)

        m, c, r2, s_yx, proj_kons_1, proj_mod_1, proj_agr_1, proj_kons_2, proj_mod_2, proj_agr_2 = proj_metrics

        story = []

        # 1. Header Banner & Title
        story.append(Paragraph("BAWASLU KABUPATEN TOJO UNA-UNA", style_title))
        story.append(Paragraph("LAPORAN ANALISIS EKSEKUTIF PENGAWASAN DATA PEMILIH BERKELANJUTAN (PDPB)", style_subtitle))
        story.append(Spacer(1, 3))

        audit_status_str = "SINKRON 100% (KLOP)" if not has_discrepancies(st) else f"SELISIH {tot_diff:+d} PEMILIH (PERLU TELUSUR)"
        audit_color = '#107C41' if not has_discrepancies(st) else '#B91C1C'

        is_non_tahapan = self.is_non_tahapan_mode()
        now_dt = datetime.now()
        tgl_cetak_full = format_tanggal_indonesia(now_dt, include_time=True)
        tgl_cetak_date = format_tanggal_indonesia(now_dt, include_time=False)
        konteks_str = "Non-Tahapan (Pemutakhiran Berkelanjutan / Bawaslu Kab)" if is_non_tahapan else "Tahapan Pemilihan (Bawaslu & Panwaslu)"

        meta_data = [
            [Paragraph("PERIODE DATA", style_meta_lbl), Paragraph(f": {periode_str.upper()}", style_meta_val),
             Paragraph("STATUS AUDIT", style_meta_lbl), Paragraph(f": <font color='{audit_color}'><b>{audit_status_str}</b></font>", style_meta_val)],
            [Paragraph("LEMBAGA PENGAWAS", style_meta_lbl), Paragraph(": Bawaslu Kabupaten Tojo Una-Una", style_meta_val),
             Paragraph("DIVISI TEKNIS", style_meta_lbl), Paragraph(": " + DIVISION_NAME.removeprefix("Divisi "), style_meta_val)],
            [Paragraph("SUMBER DATA", style_meta_lbl), Paragraph(": Sidalih KPU & Berita Acara Form A", style_meta_val),
             Paragraph("KLASIFIKASI", style_meta_lbl), Paragraph(": Dokumen Resmi Analisis Pengawasan", style_meta_val)],
            [Paragraph("TANGGAL CETAK", style_meta_lbl), Paragraph(f": Dicetak pada tanggal {tgl_cetak_full}", style_meta_val),
             Paragraph("KONTEKS TAHAPAN", style_meta_lbl), Paragraph(f": {konteks_str}", style_meta_val)]
        ]
        meta_table = RLTable(meta_data, colWidths=[80, 175, 75, 175])
        meta_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 1.5),
            ('TOPPADDING', (0,0), (-1,-1), 1.5),
            ('LEFTPADDING', (0,0), (-1,-1), 4),
            ('RIGHTPADDING', (0,0), (-1,-1), 4),
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
            ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
        ]))
        story.append(meta_table)
        story.append(Spacer(1, 6))

        # 2. Executive Callout Box
        rec_status_narr = "Seluruh 12 kecamatan berstatus <b>SINKRON 100%</b> antara Form A dan Sidalih KPU." if not has_discrepancies(st) else f"Ditemukan selisih <b>{tot_diff:+d} pemilih</b> di {len(disc_kecs_sorted)} kecamatan yang membutuhkan klarifikasi tertulis KPU sebelum pleno."
        callout_text = f"""<b>RINGKASAN EKSEKUTIF & SOROTAN HASIL PENGAWASAN:</b><br/>
• <b>Populasi & Komposisi:</b> Total pemilih aktif terdaftar mencapai <b>{tot_kpu:,} pemilih</b> ({tot_lk:,} Laki-laki / {pct_lk:.1f}% dan {tot_pr:,} Perempuan / {pct_pr:.1f}%), terdistribusi di {len(kec_names)} kecamatan dan {tot_tps:,} TPS dengan rata-rata beban <b>{avg_tps:.1f} pemilih/TPS</b>.<br/>
• <b>Perubahan Bersih:</b> Mengalami pertumbuhan bersih sebesar <b>+{net_growth:,} pemilih (+{pct_growth:.2f}%)</b> dibanding Jumlah Pemilih Awal ({tot_c3:,} pemilih), didorong penambahan {tot_baru:,} pemilih baru serta pengurangan {tot_tms:,} pemilih TMS ({tot_meninggal:,} meninggal dunia).<br/>
• <b>Hasil Rekonsiliasi:</b> {rec_status_narr}<br/>
• <b>Inklusivitas & Aksesibilitas:</b> Terdata sebanyak <b>{tot_disabilitas:,} pemilih disabilitas ({dis_prevalence:.2f}%)</b> dengan ragam terbanyak fisik ({tot_dis_cats[0]:,}) dan mental ({tot_dis_cats[2]:,}) yang memerlukan jaminan TPS aksesibel."""

        callout_tbl = RLTable([[Paragraph(callout_text, style_body)]], colWidths=[505])
        callout_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F1F5F9')),
            ('LINEBEFORE', (0,0), (0,-1), 3.5, colors.HexColor('#0F2C59')),
            ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
            ('TOPPADDING', (0,0), (-1,-1), 5),
            ('BOTTOMPADDING', (0,0), (-1,-1), 5),
            ('LEFTPADDING', (0,0), (-1,-1), 8),
            ('RIGHTPADDING', (0,0), (-1,-1), 8),
        ]))
        story.append(callout_tbl)
        story.append(Spacer(1, 6))

        # 3. 4-Column KPI Metric Cards
        kpi_card1 = [Paragraph("TOTAL PEMILIH AKTIF", style_kpi_lbl), Paragraph(f"{tot_kpu:,}", style_kpi_val), Paragraph(f"{len(kec_names)} Kec | {tot_tps:,} TPS", style_kpi_sub)]
        kpi_card2 = [Paragraph("PERTUMBUHAN BERSIH", style_kpi_lbl), Paragraph(f"{net_growth:+d}", style_kpi_val), Paragraph(f"{pct_growth:+.2f}% vs Pemilih Awal", style_kpi_sub)]
        kpi_card3 = [Paragraph("PEMILIH DISABILITAS", style_kpi_lbl), Paragraph(f"{tot_disabilitas:,}", style_kpi_val), Paragraph(f"{dis_prevalence:.2f}% dari Total DPT", style_kpi_sub)]
        kpi_card4 = [Paragraph("STATUS AUDIT REKONSILIASI", style_kpi_lbl), Paragraph("SINKRON 100%" if not has_discrepancies(st) else f"{tot_diff:+d} SELISIH", style_kpi_val), Paragraph("12/12 Kec Sesuai" if not has_discrepancies(st) else f"{len(disc_kecs_sorted)} Kec Selisih Data", style_kpi_sub)]

        kpi_table = RLTable([[kpi_card1, kpi_card2, kpi_card3, kpi_card4]], colWidths=[126, 126, 126, 127])
        kpi_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
            ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
            ('TOPPADDING', (0,0), (-1,-1), 4),
            ('BOTTOMPADDING', (0,0), (-1,-1), 4),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(kpi_table)
        story.append(Spacer(1, 8))

        # 4. Bagian 1: Dinamika Mutasi & Rekonsiliasi
        story.append(Paragraph("1. GAMBARAN UMUM & DINAMIKA MUTASI PEMILIH", style_h1))
        p1_text = f"""Hasil verifikasi pengawasan menunjukkan pergerakan data pemilih yang sangat dinamis dengan total perputaran (turnover) mencapai {turnover:,} mutasi. Komposisi pemilih aktif terdiri atas {tot_lk:,} orang laki-laki ({pct_lk:.2f}%) dan {tot_pr:,} orang perempuan ({pct_pr:.2f}%). Penambahan pemilih baru tercatat {tot_baru:,} pemilih, sementara pemilih yang dinyatakan TMS sebanyak {tot_tms:,} pemilih dengan faktor dominan kematian ({tot_meninggal:,} jiwa) dan pindah domisili ({tot_pindah:,} jiwa)."""
        story.append(Paragraph(p1_text, style_body))

        if 'mutasi' in chart_paths and os.path.exists(chart_paths['mutasi']):
            story.append(RLImage(chart_paths['mutasi'], width=505, height=214))
            story.append(Paragraph("Gambar 1.1: Pergerakan Mutasi Pemilih Baru vs TMS per Kecamatan dan Komposisi Alasan TMS", style_caption))

        # 5. Bagian 2: Tabel Rekapitulasi 12 Kecamatan
        story.append(PageBreak())
        story.append(Paragraph("2. REKAPITULASI DATA PER KECAMATAN & HASIL REKONSILIASI FORM A", style_h1))
        p2_text = f"""Tabel di bawah menyajikan rekapitulasi lengkap 12 kecamatan di Kabupaten Tojo Una-Una. Hasil komparasi antara Jumlah Pemilih Seharusnya (Hitungan BA Form A) berbanding data riil di aplikasi Sidalih KPU menunjukkan status: <b>{'SINKRON 100%' if not has_discrepancies(st) else f'DITEMUKAN SELISIH {tot_diff:+d} PEMILIH'}</b>."""
        story.append(Paragraph(p2_text, style_body))

        table_headers = [
            Paragraph("No", style_th),
            Paragraph("Kecamatan", style_th),
            Paragraph("Pemilih Awal", style_th),
            Paragraph("TMS (-)", style_th),
            Paragraph("Baru (+)", style_th),
            Paragraph("Seharusnya", style_th),
            Paragraph("Sidalih KPU", style_th),
            Paragraph("Selisih", style_th),
            Paragraph("TPS", style_th),
            Paragraph("Disabilitas", style_th)
        ]
        tbl_rows = [table_headers]

        for idx, kec in enumerate(kec_names, start=1):
            kd = per_kec.get(kec, {})
            c3_val = kd.get('c3', 0)
            tms_val = kd.get('tms_sum', 0)
            baru_val = kd.get('total_baru', 0)
            hasil_ba = kd.get('hasil_form_a', 0)
            kpu_val = kd.get('total_kpu', 0)
            diff_val = kd.get('diff', 0)
            tps_val = kd.get('tps', 0)
            dis_val = kd.get('dis_list', [0]*7)[6] if len(kd.get('dis_list', [])) > 6 else sum(kd.get('dis_list', [])[:6])

            diff_str = f"{diff_val:+d}" if diff_val != 0 else "0"
            diff_color = "#B91C1C" if diff_val != 0 else "#107C41"

            row = [
                Paragraph(str(idx), style_td_c),
                Paragraph(kec, style_td),
                Paragraph(f"{c3_val:,}", style_td_r),
                Paragraph(f"{tms_val:,}", style_td_r),
                Paragraph(f"{baru_val:,}", style_td_r),
                Paragraph(f"{hasil_ba:,}", style_td_r),
                Paragraph(f"{kpu_val:,}", style_td_r),
                Paragraph(f"<font color='{diff_color}'><b>{diff_str}</b></font>", style_td_r),
                Paragraph(f"{tps_val}", style_td_c),
                Paragraph(f"{dis_val:,}", style_td_r)
            ]
            tbl_rows.append(row)

        tot_diff_str = f"{tot_diff:+d}" if tot_diff != 0 else "0"
        tot_diff_col = "#B91C1C" if tot_diff != 0 else "#107C41"
        tbl_rows.append([
            Paragraph("", style_td_tot_c),
            Paragraph("JUMLAH TOTAL", style_td_tot),
            Paragraph(f"{tot_c3:,}", style_td_tot),
            Paragraph(f"{tot_tms:,}", style_td_tot),
            Paragraph(f"{tot_baru:,}", style_td_tot),
            Paragraph(f"{tot_hasil:,}", style_td_tot),
            Paragraph(f"{tot_kpu:,}", style_td_tot),
            Paragraph(f"<font color='{tot_diff_col}'><b>{tot_diff_str}</b></font>", style_td_tot),
            Paragraph(f"{tot_tps:,}", style_td_tot_c),
            Paragraph(f"{tot_disabilitas:,}", style_td_tot)
        ])

        col_w = [18, 92, 48, 36, 36, 52, 52, 40, 26, 45]
        table_kec = RLTable(tbl_rows, colWidths=col_w, repeatRows=1)
        
        t_style = [
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0F2C59')),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 2),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
            ('BOX', (0,0), (-1,-1), 0.6, colors.HexColor('#CBD5E1')),
            ('INNERGRID', (0,0), (-1,-2), 0.4, colors.HexColor('#E2E8F0')),
            ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor('#E2E8F0')),
            ('LINEABOVE', (0,-1), (-1,-1), 1.0, colors.HexColor('#0F2C59')),
        ]
        for r_i in range(1, len(tbl_rows) - 1):
            if r_i % 2 == 0:
                t_style.append(('BACKGROUND', (0, r_i), (-1, r_i), colors.HexColor('#F8FAFC')))
        table_kec.setStyle(TableStyle(t_style))
        story.append(table_kec)
        story.append(Spacer(1, 8))

        # 6. Bagian 3: Disabilitas & Aksesibilitas
        story.append(Paragraph("3. PEMETAAN PEMILIH DISABILITAS & HAK AKSESIBILITAS", style_h1))
        p3_text = f"""Sebanyak {tot_disabilitas:,} pemilih disabilitas ({dis_prevalence:.2f}%) tercatat berhak memperoleh fasilitas kemudahan dalam menggunakan hak pilihnya. Ragam fisik ({tot_dis_cats[0]:,} orang) dan intelektual/mental ({tot_dis_cats[1]+tot_dis_cats[2]:,} orang) memerlukan prioritas tata letak TPS tanpa undakan tangga serta ketersediaan formulir pendampingan pemilih yang siap pakai."""
        story.append(Paragraph(p3_text, style_body))

        if 'disabilitas' in chart_paths and os.path.exists(chart_paths['disabilitas']):
            story.append(RLImage(chart_paths['disabilitas'], width=505, height=202))
            story.append(Paragraph("Gambar 3.1: Distribusi 6 Ragam Disabilitas dan Wilayah Konsentrasi Tertinggi", style_caption))

        # 7. Bagian 4: Analisis Indeks Volatilitas & Tipologi Kerawanan
        story.append(PageBreak())
        story.append(Paragraph("4. ANALISIS INDEKS VOLATILITAS MUTASI & MATRIKS TIPOLOGI KERAWANAN WILAYAH", style_h1))

        vol_dataset = self.calculate_volatility_dataset()
        sorted_vol = sorted(vol_dataset.items(), key=lambda x: x[1]['churn_rate'], reverse=True) if vol_dataset else []
        tot_mut_kab = sum(d['gross_mutasi'] for _, d in sorted_vol)
        kab_churn_rate = (tot_mut_kab / max(1, tot_kpu)) * 100
        top3_kecs = [k for k, _ in sorted_vol[:3]] if sorted_vol else []
        top3_str = ", ".join(top3_kecs) if top3_kecs else "-"

        def _get_verdict_str(q_code):
            if q_code == 'Q1':
                return "Prioritas Uji Petik Pemilih Baru & Ganda"
            elif q_code == 'Q2':
                return "Audit Dokumen TMS & Perlindungan Hak"
            elif q_code == 'Q3':
                return "Pemantauan Depopulasi / Migrasi"
            else:
                return "Stabilitas Optimal (Pengawasan Rutin)"

        p4_vol_text = f"""Indeks Volatilitas mengukur intensitas perputaran pemilih kotor (Gross Churn = Pemilih Baru + TMS) relatif terhadap populasi pemilih aktif: <b>Churn Rate (%) = (Baru + TMS) / Pemilih Aktif × 100%</b>. Instrumen ini dirancang guna mengatasi kelemahan analisis pertumbuhan bersih (Net Growth), di mana arus masuk dan keluar yang seimbang acap kali tersamarkan seolah wilayah tersebut pasif padahal mengalami dinamika administrasi lapangan yang sangat tinggi. Rerata volatilitas Kabupaten Tojo Una-Una tercatat sebesar <b>{kab_churn_rate:.2f}%</b> ({tot_mut_kab:,} mutasi kotor), dengan titik konsentrasi gejolak kependudukan tertinggi berada di Kecamatan <b>{top3_str}</b>."""
        story.append(Paragraph(p4_vol_text, style_body))

        if 'volatilitas' in chart_paths and os.path.exists(chart_paths['volatilitas']):
            story.append(RLImage(chart_paths['volatilitas'], width=505, height=202))
            story.append(Paragraph("Gambar 4.1: Pemeringkatan Laju Volatilitas Mutasi Kotor (% Churn) dan Matriks 4-Kuadran Tipologi Kerawanan Wilayah", style_caption))

        # Tabel Pemeringkatan Volatilitas 12 Kecamatan
        vol_headers = [
            Paragraph("No", style_th),
            Paragraph("Kecamatan", style_th),
            Paragraph("Pemilih", style_th),
            Paragraph("Baru", style_th),
            Paragraph("TMS", style_th),
            Paragraph("Mutasi", style_th),
            Paragraph("Volatilitas", style_th),
            Paragraph("Pertumbuhan", style_th),
            Paragraph("Tipologi Kuadran", style_th),
            Paragraph("Verdict Pengawasan", style_th)
        ]
        vol_tbl_rows = [vol_headers]
        for r_i, (k_name, vd) in enumerate(sorted_vol, 1):
            q_col = "#107C41" if vd['q_code'] == 'Q1' else ("#C62828" if vd['q_code'] == 'Q2' else ("#D83B01" if vd['q_code'] == 'Q3' else "#0288D1"))
            v_row = [
                Paragraph(str(r_i), style_td_c),
                Paragraph(k_name, style_td),
                Paragraph(f"{vd['aktif']:,}", style_td_r),
                Paragraph(f"{vd['baru']:,}", style_td_r),
                Paragraph(f"{vd['tms']:,}", style_td_r),
                Paragraph(f"{vd['gross_mutasi']:,}", style_td_r),
                Paragraph(f"{vd['churn_rate']:.2f}%", style_td_r),
                Paragraph(f"{vd['net_growth_pct']:+.2f}%", style_td_r),
                Paragraph(f"<font color='{q_col}'><b>{vd['q_code']} - {vd['quadrant']}</b></font>", style_td),
                Paragraph(_get_verdict_str(vd['q_code']), style_td)
            ]
            vol_tbl_rows.append(v_row)

        tot_baru_v = sum(d['baru'] for _, d in sorted_vol)
        tot_tms_v = sum(d['tms'] for _, d in sorted_vol)
        tot_net_pct = ((tot_baru_v - tot_tms_v) / max(1, tot_c3)) * 100 if tot_c3 > 0 else 0
        vol_tbl_rows.append([
            Paragraph("", style_td_tot_c),
            Paragraph("KABUPATEN (RERATA)", style_td_tot),
            Paragraph(f"{tot_kpu:,}", style_td_tot),
            Paragraph(f"{tot_baru_v:,}", style_td_tot),
            Paragraph(f"{tot_tms_v:,}", style_td_tot),
            Paragraph(f"{tot_mut_kab:,}", style_td_tot),
            Paragraph(f"{kab_churn_rate:.2f}%", style_td_tot),
            Paragraph(f"{tot_net_pct:+.2f}%", style_td_tot),
            Paragraph("<b>DISTRIBUSI KAB.</b>", style_td_tot_c),
            Paragraph("<b>PRIORITAS AUDIT</b>", style_td_tot_c)
        ])

        col_w_vol = [16, 76, 42, 28, 28, 38, 44, 45, 88, 100]
        table_vol = RLTable(vol_tbl_rows, colWidths=col_w_vol, repeatRows=1)
        t_style_vol = [
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0F2C59')),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 2),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
            ('BOX', (0,0), (-1,-1), 0.6, colors.HexColor('#CBD5E1')),
            ('INNERGRID', (0,0), (-1,-2), 0.4, colors.HexColor('#E2E8F0')),
            ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor('#E2E8F0')),
            ('LINEABOVE', (0,-1), (-1,-1), 1.0, colors.HexColor('#0F2C59')),
        ]
        for r_idx in range(1, len(vol_tbl_rows) - 1):
            if r_idx % 2 == 0:
                t_style_vol.append(('BACKGROUND', (0, r_idx), (-1, r_idx), colors.HexColor('#F8FAFC')))
        table_vol.setStyle(TableStyle(t_style_vol))
        story.append(table_vol)
        story.append(Spacer(1, 6))

        verdict_para = f"""<b>VERDICT STRATEGIS PENGAWASAN BAWASLU:</b> Berdasarkan matriks tipologi di atas, Bawaslu Kabupaten Tojo Una-Una menetapkan status prioritas pengawasan: (1) <b>Kuadran 1 (Ekspansif Dinamis - {top3_str}):</b> Menjadi lokus utama pengawasan uji petik faktual door-to-door terhadap dokumen pendukung pemilih baru dan pemilih pemula guna mencegah potensi pemilih ganda; (2) <b>Kuadran 2 (Pembersihan Agresif):</b> Fokus audit diarahkan pada pembuktian fisik surat keterangan kematian dan mutasi domisili untuk mencegah pembersihan data yang menghilangkan hak pilih secara tidak sah; (3) <b>Kuadran 4 (Konsolidasi Stabil):</b> Mengindikasikan kepatuhan dan stabilitas administrasi wilayah yang optimal."""
        story.append(Paragraph(verdict_para, style_body))

        # 8. Bagian 5: Kepadatan Beban TPS
        story.append(PageBreak())
        story.append(Paragraph("5. EVALUASI KEPADATAN BEBAN TPS VS AMBANG BATAS REGULASI", style_h1))
        p4_text = f"""Acuan batas maksimal pemilih per TPS adalah 300 pemilih untuk Pemilu dan 500 pemilih untuk Pilkada. Di Kabupaten Tojo Una-Una, rata-rata beban mencapai {avg_tps:.1f} pemilih per TPS. Namun demikian, terdapat disparitas beban antarkecamatan yang signifikan antara wilayah perkotaan padat penduduk dan wilayah kepulauan terpencil yang membutuhkan manajemen logistik dan antisipasi antrean yang cermat."""
        story.append(Paragraph(p4_text, style_body))

        if 'tps' in chart_paths and os.path.exists(chart_paths['tps']):
            story.append(RLImage(chart_paths['tps'], width=505, height=202))
            story.append(Paragraph("Gambar 5.1: Kepadatan Rata-rata Pemilih per TPS (Acuan Pemilu 300 & Pilkada 500)", style_caption))

        # 9. Bagian 6: Deret Waktu & Model Proyeksi Prediktif
        story.append(Paragraph("6. TREN DERET WAKTU & MODEL PROYEKSI PREDIKTIF MULTI-PERIODE", style_h1))
        p5_text = (f"""Berdasarkan model regresi linier Ordinary Least Squares (OLS) terhadap deret waktu pemutakhiran data pemilih berkelanjutan (R² = {r2:.3f}, Standard Error = ±{s_yx:.1f}), estimasi jumlah pemilih pada kuartal mendatang (T+1) diproyeksikan berada pada angka <b>{proj_mod_1:,} pemilih</b> (Skenario Moderat). Rentang estimasi berkisar antara {proj_kons_1:,} pemilih (Skenario Konservatif) hingga {proj_agr_1:,} pemilih (Skenario Agresif)."""
                   if getattr(self, 'report_projection_available', True) else
                   "Data triwulan berurutan belum cukup atau terdapat jeda. Proyeksi belum ditampilkan.")
        story.append(Paragraph(p5_text, style_body))

        if 'proyeksi' in chart_paths and os.path.exists(chart_paths['proyeksi']):
            story.append(RLImage(chart_paths['proyeksi'], width=505, height=202))
            story.append(Paragraph("Gambar 6.1: Model Regresi Deret Waktu Historis dan Proyeksi 3 Skenario Masa Depan (OLS)" if getattr(self, 'report_projection_available', True) else "Gambar 6.1: Tren historis dengan jeda triwulan", style_caption))

        # 10. Bagian 7: Rekomendasi Pengawasan & Tanda Tangan
        story.append(Paragraph("7. REKOMENDASI PENGAWASAN STRATEGIS BAWASLU KEPADA KPU", style_h1))
        rec1 = "Mempertahankan akurasi dan sinkronisasi 100% pada tahapan pleno berikutnya." if not has_discrepancies(st) else f"Segera melakukan audit uji petik by name by address terhadap {abs(tot_diff)} pemilih yang menjadi selisih serta memberikan berita acara klarifikasi teknis."
        
        if is_non_tahapan:
            rec5 = f"<b>5. Tindak Lanjut Berbasis Tipologi Wilayah:</b> Bawaslu Kabupaten Tojo Una-Una (melalui Tim Pengawas PDPB) memfokuskan pengawasan uji petik faktual secara intensif di wilayah Kuadran 1 (khususnya {top3_str}) dan Kuadran 2 untuk memastikan akurasi data pemilih baru dan memverifikasi dokumen pendukung pemilih TMS langsung di lapangan."
        else:
            rec5 = f"<b>5. Tindak Lanjut Berbasis Tipologi Wilayah:</b> Menginstruksikan Panwaslu Kecamatan di wilayah Kuadran 1 (khususnya {top3_str}) dan Kuadran 2 untuk melakukan uji petik faktual door-to-door secara intensif guna memastikan akurasi data pemilih baru dan memverifikasi dokumen pendukung TMS."

        recs = [
            f"<b>1. Penelusuran Selisih Data:</b> {rec1}",
            f"<b>2. Akselerasi Akta Kematian:</b> Memperkuat koordinasi lintas lembaga bersama Dinas Kependudukan dan Pencatatan Sipil guna mempercepat penerbitan akta kematian bagi {tot_meninggal:,} pemilih meninggal dunia agar status TMS memiliki kepastian hukum penuh.",
            f"<b>3. Pemenuhan Aksesibilitas TPS:</b> Memastikan pendirian TPS bagi {tot_disabilitas:,} pemilih disabilitas berlokasi di area datar, bebas undakan, serta menyediakan alat bantu braille bagi pemilih disabilitas netra.",
            "<b>4. Penataan Beban TPS:</b> Merencanakan penataan atau pemecahan TPS di kecamatan dengan kepadatan melebihi acuan Pemilu (300 pemilih/TPS) dan mengantisipasi wilayah yang mendekati batas Pilkada (500 pemilih/TPS) guna memperlancar pemungutan suara.",
            rec5
        ]
        for r in recs:
            story.append(Paragraph(r, style_bullet))

        story.append(Spacer(1, 6))

        # Catatan Penafian (Disclaimer) Sesuai Arahan Pimpinan Bawaslu
        disclaimer_p = Paragraph(
            "<b>Catatan:</b> Kami dari Bawaslu Kabupaten Tojo Una-Una, menyadari sepenuhnya bahwa dokumen analisis ini "
            "masih jauh dari kata sempurna dan memiliki banyak keterbatasan, terutama pada ruang lingkup sampel data yang dimiliki. "
            "Karena itu, kami sangat terbuka terhadap masukan, koreksi, maupun fakta-fakta sebenarnya di lapangan. "
            "Harapan kami sebagai pengawas pemilihan umum di Kabupaten Tojo Una-Una agar hak pilih masyarakat tetap terjaga dengan baik.<br/>"
            f"<font color='#64748B'><i>(Dicetak pada tanggal: {tgl_cetak_full})</i></font>",
            ParagraphStyle('DiscBox', parent=styles['Normal'], fontName='Helvetica', fontSize=6.5, leading=8.5, textColor=colors.HexColor('#334155'))
        )
        disc_tbl = RLTable([[disclaimer_p]], colWidths=[505])
        disc_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
            ('LINEBEFORE', (0,0), (0,-1), 2.5, colors.HexColor('#475569')),
            ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
            ('TOPPADDING', (0,0), (-1,-1), 3),
            ('BOTTOMPADDING', (0,0), (-1,-1), 3),
            ('LEFTPADDING', (0,0), (-1,-1), 6),
            ('RIGHTPADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(disc_tbl)
        story.append(Spacer(1, 6))

        sig_tim = "TIM PENGAWAS PEMUTAKHIRAN DATA PEMILIH BERKELANJUTAN (PDPB)" if is_non_tahapan else "TIM PENGAWAS TAHAPAN PEMILIHAN"
        sig_data = [
            [Paragraph("", style_body), Paragraph(f"Ampana, {tgl_cetak_date}<br/><b>BADAN PENGAWAS PEMILIHAN UMUM<br/>KABUPATEN TOJO UNA-UNA</b><br/><br/><br/><br/><u><b>{sig_tim}</b></u><br/>{DIVISION_NAME}", ParagraphStyle('Sig', parent=styles['Normal'], fontName='Helvetica', fontSize=7.2, leading=9.5, alignment=1))]
        ]
        sig_tbl = RLTable(sig_data, colWidths=[280, 225])
        sig_tbl.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ]))
        story.append(KeepTogether([sig_tbl]))

        doc.build(story, canvasmaker=NumberedCanvas)

    def _build_python_docx(self, docx_path, chart_paths, proj_metrics, periode_str):
        st = self.summary_stats
        prof = self._active_profile()
        unit_title = prof.sub_unit_label
        unit_lower = prof.sub_unit_plural
        scope_title = prof.scope_title
        scope_lower = prof.scope_lower
        inst_short = prof.institution_short
        inst_full = prof.institution_full
        div_name = prof.division_name
        doc = docx.Document()

        is_non_tahapan = self.is_non_tahapan_mode()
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
        tot_dis_cats = st.get('tot_dis_cats', [0]*7)
        discrepancies = st.get('discrepancies', [])
        per_kec = st.get('per_kec', {})
        kec_names = st.get('kec_names') or self._active_regions()

        pct_lk = (tot_lk / tot_kpu * 100) if tot_kpu > 0 else 0
        pct_pr = (tot_pr / tot_kpu * 100) if tot_kpu > 0 else 0
        net_growth = tot_baru - tot_tms
        pct_growth = (net_growth / tot_c3 * 100) if tot_c3 > 0 else 0
        turnover = tot_baru + tot_tms
        avg_tps = (tot_kpu / tot_tps) if tot_tps > 0 else 0
        tot_disabilitas = tot_dis_cats[6] if len(tot_dis_cats) > 6 else sum(tot_dis_cats[:6])
        dis_prevalence = (tot_disabilitas / tot_kpu * 100) if tot_kpu > 0 else 0

        disc_dict = {kec: diff for kec, diff, *_ in discrepancies}
        klop_kecs = [k for k in kec_names if k not in disc_dict or disc_dict[k] == 0]
        disc_kecs_sorted = sorted([(k, disc_dict[k]) for k in disc_dict if disc_dict[k] != 0], key=lambda x: abs(x[1]), reverse=True)

        m, c, r2, s_yx, proj_kons_1, proj_mod_1, proj_agr_1, proj_kons_2, proj_mod_2, proj_agr_2 = proj_metrics

        # 1. Header Banner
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

        # Metadata Table
        audit_status_str = "SINKRON 100% (KLOP)" if not has_discrepancies(st) else f"SELISIH {tot_diff:+d} PEMILIH (PERLU TELUSUR)"
        tbl_meta = doc.add_table(rows=4, cols=4)
        tbl_meta.alignment = WD_TABLE_ALIGNMENT.CENTER
        meta_rows = [
            [("PERIODE DATA", True), (f": {periode_str.upper()}", False), ("STATUS AUDIT", True), (f": {audit_status_str}", True)],
            [("LEMBAGA PENGAWAS", True), (f": {inst_short}", False), ("DIVISI TEKNIS", True), (": " + div_name.removeprefix("Divisi "), False)],
            [("SUMBER DATA", True), (": Sidalih KPU & BA Form A", False), ("KLASIFIKASI", True), (": Dokumen Resmi Analisis Pengawasan", False)],
            [("TANGGAL CETAK", True), (f": Dicetak pada tanggal {tgl_cetak_full}", False), ("KONTEKS TAHAPAN", True), (f": {konteks_str}", False)]
        ]
        for r_idx, row_content in enumerate(meta_rows):
            for c_idx, (text, is_bold) in enumerate(row_content):
                cell = tbl_meta.cell(r_idx, c_idx)
                set_docx_cell_shading(cell, "F8FAFC")
                set_docx_cell_box_border(cell, "CBD5E1", sz="4")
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

        # 2. Executive Callout Box
        tbl_callout = doc.add_table(rows=1, cols=1)
        tbl_callout.alignment = WD_TABLE_ALIGNMENT.CENTER
        c_cell = tbl_callout.cell(0, 0)
        set_docx_cell_shading(c_cell, "F1F5F9")
        set_docx_cell_left_border(c_cell, color_hex="0F2C59", sz="36")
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
            f"Inklusivitas: Terdata {tot_disabilitas:,} pemilih disabilitas ({dis_prevalence:.2f}%) dengan ragam terbanyak fisik ({tot_dis_cats[0]:,}) dan mental ({tot_dis_cats[2]:,}) yang memerlukan jaminan TPS aksesibel."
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

        # 3. 4-Column KPI Metric Cards
        tbl_kpi = doc.add_table(rows=1, cols=4)
        tbl_kpi.alignment = WD_TABLE_ALIGNMENT.CENTER
        kpis = [
            ("TOTAL PEMILIH AKTIF", f"{tot_kpu:,}", f"{len(kec_names)} {unit_title} | {tot_tps:,} TPS"),
            ("PERTUMBUHAN BERSIH", f"{net_growth:+d}", f"{pct_growth:+.2f}% vs Pemilih Awal"),
            ("PEMILIH DISABILITAS", f"{tot_disabilitas:,}", f"{dis_prevalence:.2f}% dari Total DPT"),
            ("STATUS REKONSILIASI", "SINKRON 100%" if not has_discrepancies(st) else f"{tot_diff:+d} SELISIH", f"{len(kec_names)}/{len(kec_names)} Wilayah Sesuai" if not has_discrepancies(st) else f"{len(disc_kecs_sorted)} Wilayah Selisih Data")
        ]
        for c_i, (lbl, val, sub) in enumerate(kpis):
            cell = tbl_kpi.cell(0, c_i)
            set_docx_cell_shading(cell, "F8FAFC")
            set_docx_cell_box_border(cell, "CBD5E1", sz="4")
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(1)
            r_lbl = p.add_run(lbl + "\n")
            r_lbl.bold = True
            r_lbl.font.size = Pt(7.5)
            r_lbl.font.color.rgb = RGBColor(100, 116, 139)

            r_val = p.add_run(val + "\n")
            r_val.bold = True
            r_val.font.size = Pt(13)
            r_val.font.color.rgb = RGBColor(15, 44, 89)

            r_sub = p.add_run(sub)
            r_sub.font.size = Pt(7)
            r_sub.font.color.rgb = RGBColor(71, 85, 105)

        doc.add_paragraph().paragraph_format.space_after = Pt(6)

        def add_heading_styled(text, level=1):
            from app_language import plain_language
            text = plain_language(text)
            h = doc.add_paragraph()
            h.paragraph_format.space_before = Pt(10)
            h.paragraph_format.space_after = Pt(3)
            h.paragraph_format.keep_with_next = True
            run = h.add_run(text)
            run.bold = True
            run.font.name = "Arial"
            if level == 1:
                run.font.size = Pt(10.5)
                run.font.color.rgb = RGBColor(15, 44, 89)
            else:
                run.font.size = Pt(9.5)
                run.font.color.rgb = RGBColor(31, 73, 125)

        def add_body_p(text):
            from app_language import plain_language
            text = plain_language(text)
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.line_spacing = 1.15
            run = p.add_run(text)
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

        # 4. Bagian 1
        add_heading_styled("1. GAMBARAN UMUM & DINAMIKA MUTASI PEMILIH", level=1)
        add_body_p(f"Hasil verifikasi pengawasan menunjukkan pergerakan data pemilih yang sangat dinamis dengan total perputaran (turnover) mencapai {turnover:,} mutasi. Komposisi pemilih aktif terdiri atas {tot_lk:,} orang laki-laki ({pct_lk:.2f}%) dan {tot_pr:,} orang perempuan ({pct_pr:.2f}%). Penambahan pemilih baru tercatat {tot_baru:,} pemilih, sementara pemilih yang dinyatakan TMS sebanyak {tot_tms:,} pemilih dengan faktor dominan kematian ({tot_meninggal:,} jiwa) dan pindah domisili ({tot_pindah:,} jiwa).")
        add_img_caption(chart_paths.get('mutasi'), f"Gambar 1.1: Pergerakan Mutasi Pemilih Baru vs TMS per {unit_title} dan Komposisi Alasan TMS")

        # 5. Bagian 2
        doc.add_page_break()
        add_heading_styled(f"2. REKAPITULASI DATA PER {unit_title.upper()} & HASIL REKONSILIASI FORM A", level=1)
        add_body_p(f"Tabel di bawah menyajikan rekapitulasi lengkap {len(kec_names)} {unit_lower} di {prof.institution_line2}. Hasil komparasi antara Jumlah Pemilih Seharusnya (Hitungan BA Form A) berbanding data riil di aplikasi Sidalih KPU menunjukkan status: {'SINKRON 100%' if not has_discrepancies(st) else f'DITEMUKAN SELISIH {tot_diff:+d} PEMILIH'}.")

        tbl_f = doc.add_table(rows=len(kec_names) + 2, cols=10)
        tbl_f.alignment = WD_TABLE_ALIGNMENT.CENTER
        headers = ["No", unit_title, "Pemilih Awal", "TMS (-)", "Baru (+)", "Seharusnya", "Sidalih KPU", "Selisih", "TPS", "Disabilitas"]
        for c_i, h in enumerate(headers):
            cell = tbl_f.cell(0, c_i)
            set_docx_cell_shading(cell, "0F2C59")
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
            c3_val = kd.get('c3', 0)
            tms_val = kd.get('tms_sum', 0)
            baru_val = kd.get('total_baru', 0)
            hasil_ba = kd.get('hasil_form_a', 0)
            kpu_val = kd.get('total_kpu', 0)
            diff_val = kd.get('diff', 0)
            tps_val = kd.get('tps', 0)
            dis_val = kd.get('dis_list', [0]*7)[6] if len(kd.get('dis_list', [])) > 6 else sum(kd.get('dis_list', [])[:6])

            diff_str = f"{diff_val:+d}" if diff_val != 0 else "0"
            row_vals = [str(idx), kec, f"{c3_val:,}", f"{tms_val:,}", f"{baru_val:,}", f"{hasil_ba:,}", f"{kpu_val:,}", diff_str, str(tps_val), f"{dis_val:,}"]

            for c_i, val in enumerate(row_vals):
                cell = tbl_f.cell(idx, c_i)
                if idx % 2 == 0:
                    set_docx_cell_shading(cell, "F8FAFC")
                set_docx_cell_box_border(cell, "E2E8F0", sz="4")
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(1.5)
                p.paragraph_format.space_after = Pt(1.5)
                if c_i in [0, 8]:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                elif c_i == 1:
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                else:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT

                r = p.add_run(val)
                r.font.size = Pt(7.5)
                r.font.name = "Arial"
                if c_i == 7 and diff_val != 0:
                    r.bold = True
                    r.font.color.rgb = RGBColor(185, 28, 28)

        # Total Row
        tot_row_idx = len(kec_names) + 1
        tot_diff_str = f"{tot_diff:+d}" if tot_diff != 0 else "0"
        tot_vals = ["", "JUMLAH TOTAL", f"{tot_c3:,}", f"{tot_tms:,}", f"{tot_baru:,}", f"{tot_hasil:,}", f"{tot_kpu:,}", tot_diff_str, str(tot_tps), f"{tot_disabilitas:,}"]
        for c_i, val in enumerate(tot_vals):
            cell = tbl_f.cell(tot_row_idx, c_i)
            set_docx_cell_shading(cell, "E2E8F0")
            set_docx_cell_box_border(cell, "CBD5E1", sz="6")
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            if c_i in [0, 8]:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif c_i == 1:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT

            r = p.add_run(val)
            r.bold = True
            r.font.size = Pt(7.5)
            r.font.color.rgb = RGBColor(15, 44, 89)

        doc.add_paragraph().paragraph_format.space_after = Pt(6)

        # 6. Bagian 3
        add_heading_styled("3. PEMETAAN PEMILIH DISABILITAS & HAK AKSESIBILITAS", level=1)
        add_body_p(f"Sebanyak {tot_disabilitas:,} pemilih disabilitas ({dis_prevalence:.2f}%) tercatat berhak memperoleh fasilitas kemudahan dalam menggunakan hak pilihnya. Ragam fisik ({tot_dis_cats[0]:,} orang) dan intelektual/mental ({tot_dis_cats[1]+tot_dis_cats[2]:,} orang) memerlukan prioritas tata letak TPS tanpa undakan tangga serta ketersediaan formulir pendampingan pemilih yang siap pakai.")
        add_img_caption(chart_paths.get('disabilitas'), "Gambar 3.1: Distribusi 6 Ragam Disabilitas dan Wilayah Konsentrasi Tertinggi")

        # 7. Bagian 4: Analisis Volatilitas & Tipologi Kerawanan
        doc.add_page_break()
        add_heading_styled("4. ANALISIS INDEKS VOLATILITAS MUTASI & MATRIKS TIPOLOGI KERAWANAN WILAYAH", level=1)

        vol_dataset = self.calculate_volatility_dataset()
        sorted_vol = sorted(vol_dataset.items(), key=lambda x: x[1]['churn_rate'], reverse=True) if vol_dataset else []
        tot_mut_kab = sum(d['gross_mutasi'] for _, d in sorted_vol)
        kab_churn_rate = (tot_mut_kab / max(1, tot_kpu)) * 100
        top3_kecs = [k for k, _ in sorted_vol[:3]] if sorted_vol else []
        top3_str = ", ".join(top3_kecs) if top3_kecs else "-"

        def _get_verdict_str(q_code):
            if q_code == 'Q1':
                return "Prioritas Uji Petik Pemilih Baru & Ganda"
            elif q_code == 'Q2':
                return "Audit Dokumen TMS & Perlindungan Hak"
            elif q_code == 'Q3':
                return "Pemantauan Depopulasi / Migrasi"
            else:
                return "Stabilitas Optimal (Pengawasan Rutin)"

        add_body_p(f"Ada {tot_mut_kab:,} penambahan dan pencoretan, setara dengan {kab_churn_rate:.2f}% dari jumlah pemilih aktif {scope_lower}. Penambahan dan pencoretan dihitung bersama agar perubahan tetap terlihat ketika keduanya saling menutup. {unit_title} dengan persentase tertinggi: {top3_str}. Angka ini membantu memilih wilayah pemeriksaan; keabsahan data tetap perlu diperiksa melalui bukti pendukung.")
        add_img_caption(chart_paths.get('volatilitas'), "Gambar 4.1: Pemeringkatan Laju Volatilitas Mutasi Kotor (% Churn) dan Matriks 4-Kuadran Tipologi Kerawanan Wilayah")

        tbl_v = doc.add_table(rows=len(sorted_vol) + 2, cols=10)
        tbl_v.alignment = WD_TABLE_ALIGNMENT.CENTER
        headers_v = ["No", unit_title, "Pemilih", "Baru", "TMS", "Mutasi", "Volatilitas", "Pertumbuhan", "Tipologi Kuadran", "Verdict Pengawasan"]
        for c_i, h in enumerate(headers_v):
            cell = tbl_v.cell(0, c_i)
            set_docx_cell_shading(cell, "0F2C59")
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
                f"{vd['q_code']} - {vd['quadrant']}", _get_verdict_str(vd['q_code'])
            ]
            for c_i, val in enumerate(row_v):
                cell = tbl_v.cell(r_i, c_i)
                if r_i % 2 == 0:
                    set_docx_cell_shading(cell, "F8FAFC")
                set_docx_cell_box_border(cell, "E2E8F0", sz="4")
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(1.5)
                p.paragraph_format.space_after = Pt(1.5)
                if c_i in [0, 6, 7]:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                elif c_i in [1, 8, 9]:
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                else:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT

                r = p.add_run(val)
                r.font.size = Pt(7.2)
                r.font.name = "Arial"
                if c_i == 8:
                    r.bold = True
                    if vd['q_code'] == 'Q1':
                        r.font.color.rgb = RGBColor(16, 124, 65)
                    elif vd['q_code'] == 'Q2':
                        r.font.color.rgb = RGBColor(198, 40, 40)
                    elif vd['q_code'] == 'Q3':
                        r.font.color.rgb = RGBColor(216, 59, 1)
                    else:
                        r.font.color.rgb = RGBColor(2, 136, 209)

        # Total Row Volatilitas
        tot_row_v_idx = len(sorted_vol) + 1
        tot_baru_v = sum(d['baru'] for _, d in sorted_vol)
        tot_tms_v = sum(d['tms'] for _, d in sorted_vol)
        tot_net_pct = ((tot_baru_v - tot_tms_v) / max(1, tot_c3)) * 100 if tot_c3 > 0 else 0
        tot_v_vals = ["", f"{scope_title.upper()} (RERATA)", f"{tot_kpu:,}", f"{tot_baru_v:,}", f"{tot_tms_v:,}", f"{tot_mut_kab:,}", f"{kab_churn_rate:.2f}%", f"{tot_net_pct:+.2f}%", "DISTRIBUSI WILAYAH", "PRIORITAS AUDIT"]
        for c_i, val in enumerate(tot_v_vals):
            cell = tbl_v.cell(tot_row_v_idx, c_i)
            set_docx_cell_shading(cell, "E2E8F0")
            set_docx_cell_box_border(cell, "CBD5E1", sz="6")
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            if c_i in [0, 6, 7, 8, 9]:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif c_i == 1:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r = p.add_run(val)
            r.bold = True
            r.font.size = Pt(7.2)
            r.font.color.rgb = RGBColor(15, 44, 89)

        doc.add_paragraph().paragraph_format.space_after = Pt(4)
        add_body_p('ARAH PEMERIKSAAN: Periksa sebagian dokumen pemilih baru di wilayah dengan banyak penambahan. Periksa bukti kematian dan perpindahan di wilayah dengan banyak pencoretan. Wilayah dengan perubahan rendah tetap memerlukan pemeriksaan rutin. Kelompok perubahan tidak menetapkan pelanggaran atau membuktikan seluruh data sudah benar.')

        # 8. Bagian 5
        doc.add_page_break()
        add_heading_styled("5. RATA-RATA PEMILIH PER TPS", level=1)
        add_body_p(f"Rata-rata {scope_lower} adalah {avg_tps:.1f} pemilih per TPS. Grafik memakai angka 500 sebagai acuan pemeriksaan aplikasi. Rekap {unit_lower} belum menunjukkan jumlah pemilih di setiap TPS. Periksa rincian TPS dan ketentuan yang berlaku sebelum mengusulkan penataan TPS.")
        add_img_caption(chart_paths.get('tps'), "Gambar 5.1: Kepadatan Rata-rata Pemilih per TPS (Acuan Pemilu 300 & Pilkada 500)")

        # 9. Bagian 6
        add_heading_styled("6. TREN DERET WAKTU & MODEL PROYEKSI PREDIKTIF MULTI-PERIODE", level=1)
        add_body_p(f"Perkiraan sementara untuk triwulan berikutnya adalah {proj_mod_1:,} pemilih. Skenario rendah–tinggi berada pada {proj_kons_1:,}–{proj_agr_1:,} pemilih. Perkiraan mengikuti arah perubahan triwulan yang tersedia. Rentang ini memakai aturan aplikasi, bukan jaminan hasil atau interval kepercayaan statistik." if getattr(self, 'report_projection_available', True) else "Perkiraan belum ditampilkan. Diperlukan sedikitnya dua triwulan berurutan dengan jumlah pemilih yang tersedia.")
        add_img_caption(chart_paths.get('proyeksi'), "Gambar 6.1: Model Regresi Deret Waktu Historis dan Proyeksi 3 Skenario Masa Depan (OLS)" if getattr(self, 'report_projection_available', True) else "Gambar 6.1: Tren historis dengan jeda triwulan")

        # 10. Bagian 7
        add_heading_styled("7. REKOMENDASI PENGAWASAN STRATEGIS BAWASLU KEPADA KPU", level=1)
        rec1 = "Jumlah hasil hitung cocok dengan Sidalih. Tetap periksa kelengkapan dokumen dan keadaan di lapangan." if not has_discrepancies(st) else f"Periksa {unit_lower} yang memiliki selisih. Selisih antarwilayah dapat saling menutup pada jumlah {scope_lower}; telusuri bukti pendukung setiap wilayah."
        
        if is_non_tahapan:
            rec5_doc = f"5. Tindak Lanjut Berbasis Tipologi Wilayah: {inst_short} (melalui Tim Pengawas PDPB) memfokuskan pengawasan uji petik faktual secara intensif di wilayah Kuadran 1 (khususnya {top3_str}) dan Kuadran 2 untuk memastikan akurasi data pemilih baru dan memverifikasi dokumen pendukung pemilih TMS langsung di lapangan."
        else:
            rec5_doc = f"5. Tindak Lanjut Berbasis Tipologi Wilayah: Menginstruksikan {prof.sub_supervisor_label} di wilayah Kuadran 1 (khususnya {top3_str}) dan Kuadran 2 untuk melakukan uji petik faktual door-to-door secara intensif guna memastikan akurasi data pemilih baru dan memverifikasi dokumen pendukung TMS."

        recs = [
            f"1. Penelusuran Selisih Data: {rec1}",
            f"2. Akselerasi Akta Kematian: Memperkuat koordinasi lintas lembaga bersama Dinas Kependudukan dan Pencatatan Sipil guna mempercepat penerbitan akta kematian bagi {tot_meninggal:,} pemilih meninggal dunia agar status TMS memiliki kepastian hukum penuh.",
            f"3. Pemenuhan Aksesibilitas TPS: Memastikan pendirian TPS bagi {tot_disabilitas:,} pemilih disabilitas berlokasi di area datar, bebas undakan, serta menyediakan alat bantu braille bagi pemilih disabilitas netra.",
            f"4. Penataan Beban TPS: Merencanakan penataan atau pemecahan TPS di {unit_lower} dengan kepadatan melebihi acuan Pemilu (300 pemilih/TPS) dan mengantisipasi wilayah yang mendekati batas Pilkada (500 pemilih/TPS) guna memperlancar pemungutan suara.",
            rec5_doc
        ]
        for r in recs:
            p_r = doc.add_paragraph()
            p_r.paragraph_format.left_indent = Inches(0.2)
            p_r.paragraph_format.space_before = Pt(1.5)
            p_r.paragraph_format.space_after = Pt(2.5)
            r_run = p_r.add_run(r)
            r_run.font.size = Pt(8.5)
            r_run.font.name = "Arial"

        # Catatan Penafian (Disclaimer) Sesuai Arahan Pimpinan Bawaslu
        if getattr(self, 'analysis_result', None):
            for part in analysis_sections(self.analysis_result):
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

        # Signature Block
        sig_tim = "TIM PENGAWAS PEMUTAKHIRAN DATA PEMILIH BERKELANJUTAN (PDPB)" if is_non_tahapan else "TIM PENGAWAS TAHAPAN PEMILIHAN"
        p_sig = doc.add_paragraph()
        p_sig.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_sig.paragraph_format.space_before = Pt(14)
        r_sig = p_sig.add_run(f"{prof.signing_city}, {tgl_cetak_date}\nBADAN PENGAWAS PEMILIHAN UMUM\n{prof.institution_line2.upper()}\n\n\n\n{sig_tim}\n{div_name}")
        r_sig.bold = True
        r_sig.font.size = Pt(8)
        r_sig.font.name = "Arial"

        # Keep the institutional note after the signature at the end of the report.
        p_sig._p.addnext(p_disc._p)
        from app_language import plain_language
        # Normalize individual runs so the existing document formatting is preserved.
        paragraphs = list(doc.paragraphs)
        for table in doc.tables:
            paragraphs.extend(paragraph for row in table.rows for cell in row.cells for paragraph in cell.paragraphs)
        for paragraph in paragraphs:
            for run in paragraph.runs:
                run.text = plain_language(run.text)
        doc.save(docx_path)

    def generate_laporan_eksekutif(self):
        """Membuat laporan analisis eksekutif komprehensif, lugas, dan akurat untuk pengawasan PDPB Bawaslu."""
        if not hasattr(self, 'summary_stats') or not self.summary_stats:
            return

        st = self.summary_stats
        prof = self._active_profile()
        unit_title = prof.sub_unit_label
        unit_lower = prof.sub_unit_plural
        scope_lower = prof.scope_lower
        inst_short = prof.institution_short
        periode = self.periode_entry.get().strip()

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
        tot_tms_cats = st.get('tot_tms_cats', [0]*9)
        tot_dis_cats = st.get('tot_dis_cats', [0]*7)
        discrepancies = st.get('discrepancies', [])
        per_kec = st.get('per_kec', {})
        kec_names = st.get('kec_names') or self._active_regions()

        # Kalkulasi Metrik Utama
        pct_lk = (tot_lk / tot_kpu * 100) if tot_kpu > 0 else 0
        pct_pr = (tot_pr / tot_kpu * 100) if tot_kpu > 0 else 0
        net_growth = tot_baru - tot_tms
        pct_growth = (net_growth / tot_c3 * 100) if tot_c3 > 0 else 0
        turnover = tot_baru + tot_tms
        avg_tps = (tot_kpu / tot_tps) if tot_tps > 0 else 0
        tot_disabilitas = tot_dis_cats[6] if len(tot_dis_cats) > 6 else 0
        dis_prevalence = (tot_disabilitas / tot_kpu * 100) if tot_kpu > 0 else 0

        # Urutan Analisis Wilayah Kecamatan
        growth_ranked = sorted(per_kec.items(), key=lambda x: x[1].get('net_growth', 0), reverse=True)
        surplus_hubs = [item for item in growth_ranked if item[1].get('net_growth', 0) > 0]
        deficit_corridors = [item for item in reversed(growth_ranked) if item[1].get('net_growth', 0) < 0]

        tps_load_ranked = sorted(
            [(k, v.get('total_kpu', 0), v.get('tps', 0), (v.get('total_kpu', 0) / max(1, v.get('tps', 0)))) for k, v in per_kec.items()],
            key=lambda x: x[3], reverse=True
        )

        dis_ranked = sorted(
            [(k, v['dis_list'][6] if len(v.get('dis_list', [])) > 6 else sum(v.get('dis_list', [])[:6]),
              ((v['dis_list'][6] if len(v.get('dis_list', [])) > 6 else sum(v.get('dis_list', [])[:6])) / max(1, v.get('total_kpu', 0)) * 100)) for k, v in per_kec.items()],
            key=lambda x: x[1], reverse=True
        )

        disc_dict = {kec: diff for kec, diff, *_ in discrepancies}
        klop_kecs = [k for k in kec_names if k not in disc_dict or disc_dict[k] == 0]
        disc_kecs_sorted = sorted([(k, disc_dict[k]) for k in disc_dict if disc_dict[k] != 0], key=lambda x: abs(x[1]), reverse=True)

        lines = []
        def add(line=""):
            lines.append(line)

        is_non_tahapan = self.is_non_tahapan_mode()
        now_dt = datetime.now()
        tgl_cetak_full = format_tanggal_indonesia(now_dt, include_time=True)
        konteks_str = (
            f"Non-Tahapan (Pemutakhiran Berkelanjutan / {inst_short})"
            if is_non_tahapan
            else f"Tahapan Pemilihan (Melibatkan {prof.sub_supervisor_label})"
        )

        # Header Dokumen Resmi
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

        # Bagian 1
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

        # Bagian 2
        add("2. HASIL PENELUSURAN SELISIH DATA (REKONSILIASI FORM A VS SIDALIH)")
        add("-" * 100)
        add("2.1. Perhitungan Data Pemilih Form A Berbanding Sidalih:")
        add(f"     - Jumlah Pemilih Awal (Berita Acara Lalu) : {tot_c3:>10,} pemilih")
        add(f"     - Pengurangan Pemilih TMS                : -{tot_tms:>9,} pemilih")
        add(f"     - Penambahan Pemilih Baru                : +{tot_baru:>9,} pemilih")
        add(f"     ----------------------------------------------------------")
        add(f"     = Jumlah Pemilih Seharusnya (Hitungan BA):  {tot_hasil:>10,} pemilih")
        add(f"     * Jumlah Pemilih Aktif di Sidalih KPU    :  {tot_kpu:>10,} pemilih")
        add(f"     ----------------------------------------------------------")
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

        # Bagian 3
        add("3. ANALISIS PERGERAKAN PEMILIH (PEMILIH BARU, TMS, DAN UBAH DATA)")
        add("-" * 100)
        add(f"3.1. Rincian Pemilih Tidak Memenuhi Syarat (TMS - Total {tot_tms:,} Pemilih):")
        if tot_tms > 0:
            pct_m = (tot_meninggal / tot_tms * 100)
            pct_p = (tot_pindah / tot_tms * 100)
            pct_g = (tot_ganda / tot_tms * 100)
            pct_u = (tot_tms_cats[2] / tot_tms * 100)
            tms_other = sum(tot_tms_cats[4:8])
            pct_o = (tms_other / tot_tms * 100)
            add(f"     - Meninggal Dunia     : {tot_meninggal:>6,} orang ({pct_m:>5.1f}%) -> Penyebab pengurangan utama")
            add(f"     - Pindah Domisili     : {tot_pindah:>6,} orang ({pct_p:>5.1f}%) -> Pindah keluar wilayah")
            add(f"     - Data Ganda          : {tot_ganda:>6,} orang ({pct_g:>5.1f}%) -> Pembersihan data ganda")
            add(f"     - Di Bawah Umur       : {tot_tms_cats[2]:>6,} orang ({pct_u:>5.1f}%) -> Belum memenuhi syarat umur")
            add(f"     - Kategori Lainnya    : {tms_other:>6,} orang ({pct_o:>5.1f}%) -> TNI/Polri, dicabut hak pilih, dsb.")
        add()
        add("3.2. Wilayah dengan Perubahan Pemilih Paling Signifikan:")
        add("     a. Kecamatan dengan Penambahan Pemilih Tertinggi:")
        for kec, d in surplus_hubs[:3]:
            add(f"        * {kec:<18}: Penambahan Bersih +{d['net_growth']:>3} (Baru: {d['total_baru']:>3} | TMS: {d['tms_sum']:>3})")
        add("     b. Kecamatan dengan Pengurangan Pemilih Terbesar:")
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
            vol_dataset = self.calculate_volatility_dataset()
            if vol_dataset:
                sorted_vol = sorted(vol_dataset.items(), key=lambda x: x[1]['churn_rate'], reverse=True)
                add(f"        {'No':<3} {unit_title:<18} {'Aktif':<8} {'Baru':<6} {'TMS':<6} {'Mutasi':<8} {'Volatilitas':<12} {'Net%':<8} {'Kuadran':<20} {'Verdict'}")
                add("        " + "-" * 105)
                for r, (k_name, vd) in enumerate(sorted_vol, 1):
                    v_short = "Prioritas Baru/Ganda" if vd['q_code'] == 'Q1' else ("Audit Dokumen TMS" if vd['q_code'] == 'Q2' else ("Pantau Depopulasi" if vd['q_code'] == 'Q3' else "Stabilitas Rutin"))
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

        # Bagian 4
        add("4. PEMETAAN PEMILIH DISABILITAS & KEBUTUHAN AKSESIBILITAS")
        add("-" * 100)
        add("4.1. Jumlah dan Jenis Disabilitas:")
        add(f"     Sebanyak {tot_disabilitas:,} pemilih ({dis_prevalence:.2f}% dari total pemilih) tercatat sebagai pemilih")
        add("     disabilitas yang berhak memperoleh fasilitas kemudahan dan aksesibilitas di TPS.")
        add("     Rincian jenis disabilitas:")
        dis_labels = ['Disabilitas Fisik', 'Disabilitas Intelektual', 'Disabilitas Mental', 'Sensorik Wicara', 'Sensorik Rungu', 'Sensorik Netra']
        for idx_d, (label, count) in enumerate(zip(dis_labels, tot_dis_cats[:6])):
            pct_cat = (count / tot_disabilitas * 100) if tot_disabilitas > 0 else 0
            add(f"     - {label:<24}: {count:>5,} orang ({pct_cat:>5.1f}%)")
        add()
        add(f"4.2. {unit_title} dengan Jumlah Pemilih Disabilitas Terbanyak:")
        add(f"     {unit_title} berikut memiliki jumlah pemilih disabilitas terbanyak dan memerlukan perhatian")
        add("     khusus dalam penyiapan sarana TPS yang ramah disabilitas:")
        for kec, count, pct in dis_ranked[:4]:
            add(f"     * {kec:<18}: {count:>4,} orang ({pct:.2f}% dari pemilih {unit_lower})")
        add()

        # Bagian 5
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

        # Bagian 6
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
        add(f"2.1. Memperkuat kerja sama dengan Disdukcapil serta pemerintah desa/kelurahan untuk mempercepat")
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
        # Bagian 5.1+ / Disclaimer
        if is_non_tahapan:
            add(f"5.1. {inst_short} (melalui Tim Pengawas PDPB) memfokuskan pengawasan uji petik faktual")
            add("     secara intensif di wilayah Kuadran 1 dan Kuadran 2 untuk memastikan akurasi data pemilih baru")
            add("     serta memverifikasi dokumen pendukung pemilih TMS secara langsung di lapangan.")
        else:
            add(f"5.1. Menginstruksikan {prof.sub_supervisor_label} di wilayah Kuadran 1 dan Kuadran 2 untuk melakukan uji petik faktual")
            add("     door-to-door secara intensif guna memastikan akurasi data pemilih baru dan memverifikasi dokumen pendukung TMS.")
        add()
        add("=" * 100)
        if getattr(self, 'analysis_result', None):
            add(analysis_text(self.analysis_result))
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

        report_content = '\n'.join(lines)

        self.txt_laporan.delete('1.0', tk.END)
        self.txt_laporan.insert(tk.END, report_content)

    def export_to_excel(self):
        """Mengekspor seluruh data lengkap (Form A, TMS, Baru & Ubah, Disabilitas, Aktif) ke file Excel."""
        if not self.extracted_data:
            messagebox.showwarning("Peringatan", "Belum ada data Sidalih yang dimuat!")
            return

        periode_txt = self.periode_entry.get().strip()
        default_fn = f"Form_A.DPB3_PDPB_Lengkap_{periode_txt.replace(' ', '_').replace('(', '').replace(')', '')}.xlsx"

        out_path = filedialog.asksaveasfilename(
            title="Simpan File Excel Rekapitulasi Lengkap",
            initialfile=default_fn,
            defaultextension=".xlsx",
            filetypes=[("Excel Workbook", "*.xlsx")]
        )
        if not out_path:
            return

        try:
            wb = openpyxl.Workbook()

            # Styles umum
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
                left=Side(style='thin', color='000000'),
                right=Side(style='thin', color='000000'),
                top=Side(style='thin', color='000000'),
                bottom=Side(style='thin', color='000000')
            )
            total_border = Border(
                left=Side(style='thin', color='000000'),
                right=Side(style='thin', color='000000'),
                top=Side(style='thin', color='000000'),
                bottom=Side(style='double', color='000000')
            )
            kpu_thin_border = Border(
                left=Side(style='thin', color='D9D9D9'),
                right=Side(style='thin', color='D9D9D9'),
                top=Side(style='thin', color='D9D9D9'),
                bottom=Side(style='thin', color='D9D9D9')
            )

            # --- SHEET 1: Form A.DPB3 ---
            ws1 = wb.active
            ws1.title = 'Form A.DPB3'
            ws1.views.sheetView[0].showGridLines = True

            ws1['Q2'] = 'Form A.DPB3'
            ws1['Q2'].font = Font(name='Arial', size=10, bold=True)
            ws1['Q2'].alignment = Alignment(horizontal='right')

            prof = self._active_profile()
            regions = self._active_regions()
            unit_title = prof.sub_unit_label
            unit_lower = prof.sub_unit_plural
            default_map = dict(DEFAULT_KECAMATAN) if prof.scope_id == 'kab_tojo_una_una' else {}

            ws1['Q3'] = prof.scope_title if prof.is_provinsi else 'Kabupaten/Kota'
            ws1['Q3'].font = Font(name='Arial', size=10, bold=True)
            ws1['Q3'].alignment = Alignment(horizontal='right')

            titles = [
                (5, 'Alat Kerja Pengawasan Pemutakhiran Data Pemilih Berkelanjutan'),
                (6, 'Metode Pengawasan Langsung'),
                (7, 'Hasil Pengawasan Pemutakhiran Data Pemilih Berkelanjutan')
            ]
            for r, text in titles:
                ws1.merge_cells(start_row=r, start_column=1, end_row=r, end_column=17)
                cell = ws1.cell(row=r, column=1, value=text)
                cell.font = font_title
                cell.alignment = Alignment(horizontal='center', vertical='center')

            if prof.is_provinsi:
                ws1['A9'] = 'Provinsi                     : Sulawesi Tengah'
                ws1['A10'] = f'Cakupan                      : {len(regions)} {unit_title}'
            else:
                ws1['A9'] = f'Nama {prof.scope_title}: {prof.region_name}'
                ws1['A10'] = 'Provinsi                     : Sulawesi Tengah'
            ws1['A9'].font = Font(name='Arial', size=10)
            ws1['A10'].font = Font(name='Arial', size=10)
            ws1['A11'] = f'Periode penetapan PDPB: {periode_txt}'
            ws1['A11'].font = Font(name='Arial', size=10)

            headers_r13 = [
                (1, 1, 'No'),
                (2, 2, f'Nama {unit_title}'),
                (3, 3, 'Jumlah Pemilih'),
                (4, 11, 'Jumlah pemilih yang tidak memenuhi syarat'),
                (12, 16, 'Jumlah pemilih baru'),
                (17, 17, 'Jumlah pemilih hasil pemutakhiran')
            ]
            for start_col, end_col, text in headers_r13:
                if start_col != end_col:
                    ws1.merge_cells(start_row=13, start_column=start_col, end_row=13, end_column=end_col)
                cell = ws1.cell(row=13, column=start_col, value=text)
                cell.font = font_header
                cell.fill = fill_header
                cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

            for c in range(1, 18):
                cell = ws1.cell(row=13, column=c)
                cell.border = thin_border
                cell.fill = fill_header

            for c in range(1, 18):
                cell = ws1.cell(row=14, column=c, value=f'({c})')
                cell.font = font_num_hdr
                cell.fill = fill_header
                cell.alignment = Alignment(horizontal='center', vertical='center')
                cell.border = thin_border

            ws1.row_dimensions[13].height = 36
            ws1.row_dimensions[14].height = 20

            start_row = 15
            tms_src = self.extracted_data.get('tms', {})
            baru_src = self.extracted_data.get('baru_ubah', {}) or self.extracted_data.get('baru', {})
            dis_src = self.extracted_data.get('disabilitas', {})
            aktif_src = self.extracted_data.get('aktif', {})
            for idx, kec in enumerate(regions):
                r = start_row + idx
                c3 = self.pemilih_awal_dict.get(kec, default_map.get(kec, 0))
                tms_list = tms_src.get(kec, [0]*9)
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

            tot_row = start_row + len(regions)
            ws1.merge_cells(start_row=tot_row, start_column=1, end_row=tot_row, end_column=2)
            lbl = ws1.cell(row=tot_row, column=1, value='Jumlah Total')
            lbl.font = font_total
            lbl.alignment = Alignment(horizontal='left', vertical='center')

            for c in range(1, 18):
                cell = ws1.cell(row=tot_row, column=c)
                cell.border = total_border
                cell.font = font_total

            ws1.cell(row=tot_row, column=3, value=f'=SUM(C{start_row}:C{tot_row-1})').number_format = '#,##0'
            ws1.cell(row=tot_row, column=3).alignment = Alignment(horizontal='right')

            for c in range(4, 12):
                col_let = get_column_letter(c)
                cell = ws1.cell(row=tot_row, column=c, value=f'=SUM({col_let}{start_row}:{col_let}{tot_row-1})')
                cell.number_format = '#,##0'
                cell.alignment = Alignment(horizontal='right')

            for c in range(12, 17):
                col_let = get_column_letter(c)
                cell = ws1.cell(row=tot_row, column=c, value=f'=SUM({col_let}{start_row}:{col_let}{tot_row-1})')
                cell.number_format = '#,##0'
                cell.alignment = Alignment(horizontal='right')

            ws1.cell(row=tot_row, column=17, value=f'=SUM(Q{start_row}:Q{tot_row-1})').number_format = '#,##0'
            ws1.cell(row=tot_row, column=17).alignment = Alignment(horizontal='right')
            ws1.row_dimensions[tot_row].height = 22

            # Panduan
            p_start = tot_row + 3
            ws1.cell(row=p_start, column=1, value='Panduan pengisian form').font = Font(name='Arial', size=10, bold=True)
            panduan_items = [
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
                ('Kolom (17)', 'Diisi jumlah pemilih hasil pemutakhiran.')
            ]
            for idx, (k, v) in enumerate(panduan_items):
                curr_r = p_start + 1 + idx
                ws1.cell(row=curr_r, column=1, value=k).font = font_small
                ws1.merge_cells(start_row=curr_r, start_column=2, end_row=curr_r, end_column=7)
                ws1.cell(row=curr_r, column=2, value=v).font = font_small

            col_widths = {
                1: 6, 2: 24, 3: 16, 4: 7, 5: 7, 6: 7, 7: 7, 8: 7, 9: 7, 10: 7, 11: 7,
                12: 8, 13: 7, 14: 7, 15: 7, 16: 7, 17: 18
            }
            for col_idx, width in col_widths.items():
                ws1.column_dimensions[get_column_letter(col_idx)].width = width

            # --- SHEET 2: Data TMS Lengkap ---
            ws_tms = wb.create_sheet(title='Pemilih Tersaring (TMS)')
            ws_tms.views.sheetView[0].showGridLines = True
            ws_tms['A1'] = 'REKAPITULASI JUMLAH PEMILIH TERSARING (TMS) - SIDALIH KPU'
            ws_tms['A1'].font = Font(name='Arial', size=12, bold=True, color='1F497D')
            ws_tms['A2'] = f'Periode: {periode_txt} | Sumber: {os.path.basename(self.current_file)}'
            ws_tms['A2'].font = Font(name='Arial', size=9, italic=True)

            tms_hdrs = ['No', f'Wilayah / {unit_title}', 'Meninggal', 'Ganda', 'Dibawah Umur', 'Pindah Domisili', 'WNA', 'TNI', 'Polri', 'TPS Tdk Sesuai', 'Total TMS']
            for c_idx, h in enumerate(tms_hdrs, 1):
                c = ws_tms.cell(row=4, column=c_idx, value=h)
                c.font = Font(name='Arial', size=9, bold=True, color='FFFFFF')
                c.fill = fill_kpu_hdr
                c.alignment = Alignment(horizontal='center', vertical='center')

            for r_idx, kec in enumerate(regions, 5):
                t = tms_src.get(kec, [0]*9)
                row_vals = [r_idx - 4, kec] + t[:8] + [sum(t[:8])]
                for c_idx, val in enumerate(row_vals, 1):
                    c = ws_tms.cell(row=r_idx, column=c_idx, value=val)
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

            tot_r_tms = 5 + len(regions)
            ws_tms.cell(row=tot_r_tms, column=2, value='Jumlah Total').font = font_total
            ws_tms.cell(row=tot_r_tms, column=2).border = total_border
            ws_tms.cell(row=tot_r_tms, column=1).border = total_border
            for c_idx in range(3, 12):
                col_l = get_column_letter(c_idx)
                c = ws_tms.cell(row=tot_r_tms, column=c_idx, value=f'=SUM({col_l}5:{col_l}{tot_r_tms-1})')
                c.font = font_total
                c.border = total_border
                c.alignment = Alignment(horizontal='right')
                c.number_format = '#,##0'

            for c in range(1, 12):
                ws_tms.column_dimensions[get_column_letter(c)].width = 6 if c == 1 else (22 if c == 2 else 14)

            # --- SHEET 3: Data Disabilitas Lengkap ---
            ws_dis = wb.create_sheet(title='Pemilih Disabilitas')
            ws_dis.views.sheetView[0].showGridLines = True
            ws_dis['A1'] = 'REKAPITULASI JUMLAH PEMILIH DISABILITAS - SIDALIH KPU'
            ws_dis['A1'].font = Font(name='Arial', size=12, bold=True, color='1F497D')
            ws_dis['A2'] = f'Periode: {periode_txt} | Sumber: {os.path.basename(self.current_file)}'
            ws_dis['A2'].font = Font(name='Arial', size=9, italic=True)

            dis_hdrs = ['No', f'Wilayah / {unit_title}', 'Fisik', 'Intelektual', 'Mental', 'Sensorik Wicara', 'Sensorik Rungu', 'Sensorik Netra', 'Total Disabilitas']
            for c_idx, h in enumerate(dis_hdrs, 1):
                c = ws_dis.cell(row=4, column=c_idx, value=h)
                c.font = Font(name='Arial', size=9, bold=True, color='FFFFFF')
                c.fill = fill_kpu_hdr
                c.alignment = Alignment(horizontal='center', vertical='center')

            for r_idx, kec in enumerate(regions, 5):
                d = dis_src.get(kec, [0]*7)
                row_vals = [r_idx - 4, kec] + d[:6] + [sum(d[:6])]
                for c_idx, val in enumerate(row_vals, 1):
                    c = ws_dis.cell(row=r_idx, column=c_idx, value=val)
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

            tot_r_dis = 5 + len(regions)
            ws_dis.cell(row=tot_r_dis, column=2, value='Jumlah Total').font = font_total
            ws_dis.cell(row=tot_r_dis, column=2).border = total_border
            ws_dis.cell(row=tot_r_dis, column=1).border = total_border
            for c_idx in range(3, 10):
                col_l = get_column_letter(c_idx)
                c = ws_dis.cell(row=tot_r_dis, column=c_idx, value=f'=SUM({col_l}5:{col_l}{tot_r_dis-1})')
                c.font = font_total
                c.border = total_border
                c.alignment = Alignment(horizontal='right')
                c.number_format = '#,##0'

            for c in range(1, 10):
                ws_dis.column_dimensions[get_column_letter(c)].width = 6 if c == 1 else (22 if c == 2 else 15)

            # --- SHEET 4: Pemilih Baru & Ubah Data ---
            ws_baru = wb.create_sheet(title='Pemilih Baru & Ubah')
            ws_baru.views.sheetView[0].showGridLines = True
            ws_baru['A1'] = 'REKAPITULASI PEMILIH BARU & UBAH DATA - SIDALIH KPU'
            ws_baru['A1'].font = Font(name='Arial', size=12, bold=True, color='1F497D')
            ws_baru['A2'] = f'Periode: {periode_txt} | Sumber: {os.path.basename(self.current_file)}'
            ws_baru['A2'].font = Font(name='Arial', size=9, italic=True)

            baru_hdrs = ['No', f'Wilayah / {unit_title}', 'Baru Laki-Laki', 'Baru Perempuan', 'Total Pemilih Baru', 'Ubah Laki-Laki', 'Ubah Perempuan', 'Total Ubah Data']
            for c_idx, h in enumerate(baru_hdrs, 1):
                c = ws_baru.cell(row=4, column=c_idx, value=h)
                c.font = Font(name='Arial', size=9, bold=True, color='FFFFFF')
                c.fill = fill_kpu_hdr
                c.alignment = Alignment(horizontal='center', vertical='center')

            for r_idx, kec in enumerate(regions, 5):
                raw_b = baru_src.get(kec, {})
                b = raw_b if isinstance(raw_b, dict) else {}
                row_vals = [r_idx - 4, kec, b.get('baru_lk', 0), b.get('baru_pr', 0), b.get('total_baru', 0), b.get('ubah_lk', 0), b.get('ubah_pr', 0), b.get('total_ubah', 0)]
                for c_idx, val in enumerate(row_vals, 1):
                    c = ws_baru.cell(row=r_idx, column=c_idx, value=val)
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

            tot_r_baru = 5 + len(regions)
            ws_baru.cell(row=tot_r_baru, column=2, value='Jumlah Total').font = font_total
            ws_baru.cell(row=tot_r_baru, column=2).border = total_border
            ws_baru.cell(row=tot_r_baru, column=1).border = total_border
            for c_idx in range(3, 9):
                col_l = get_column_letter(c_idx)
                c = ws_baru.cell(row=tot_r_baru, column=c_idx, value=f'=SUM({col_l}5:{col_l}{tot_r_baru-1})')
                c.font = font_total
                c.border = total_border
                c.alignment = Alignment(horizontal='right')
                c.number_format = '#,##0'

            for c in range(1, 9):
                ws_baru.column_dimensions[get_column_letter(c)].width = 6 if c == 1 else (22 if c == 2 else 16)

            # --- SHEET 5: Pemilih Aktif (TPS & Gender) ---
            ws_aktif = wb.create_sheet(title='Pemilih Aktif')
            ws_aktif.views.sheetView[0].showGridLines = True
            ws_aktif['A1'] = 'REKAPITULASI JUMLAH PEMILIH AKTIF & TPS - SIDALIH KPU'
            ws_aktif['A1'].font = Font(name='Arial', size=12, bold=True, color='1F497D')
            ws_aktif['A2'] = f'Periode: {periode_txt} | Sumber: {os.path.basename(self.current_file)}'
            ws_aktif['A2'].font = Font(name='Arial', size=9, italic=True)

            aktif_hdrs = ['No', f'Wilayah / {unit_title}', 'Jumlah TPS', 'Laki-Laki', 'Perempuan', 'Total Pemilih Aktif']
            for c_idx, h in enumerate(aktif_hdrs, 1):
                c = ws_aktif.cell(row=4, column=c_idx, value=h)
                c.font = Font(name='Arial', size=9, bold=True, color='FFFFFF')
                c.fill = fill_kpu_hdr
                c.alignment = Alignment(horizontal='center', vertical='center')

            for r_idx, kec in enumerate(regions, 5):
                a = aktif_src.get(kec, {})
                row_vals = [r_idx - 4, kec, a.get('tps', 0), a.get('lk', 0), a.get('pr', 0), a.get('total', 0)]
                for c_idx, val in enumerate(row_vals, 1):
                    c = ws_aktif.cell(row=r_idx, column=c_idx, value=val)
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

            tot_r_aktif = 5 + len(regions)
            ws_aktif.cell(row=tot_r_aktif, column=2, value='Jumlah Total').font = font_total
            ws_aktif.cell(row=tot_r_aktif, column=2).border = total_border
            ws_aktif.cell(row=tot_r_aktif, column=1).border = total_border
            for c_idx in range(3, 7):
                col_l = get_column_letter(c_idx)
                c = ws_aktif.cell(row=tot_r_aktif, column=c_idx, value=f'=SUM({col_l}5:{col_l}{tot_r_aktif-1})')
                c.font = font_total
                c.border = total_border
                c.alignment = Alignment(horizontal='right')
                c.number_format = '#,##0'

            for c in range(1, 7):
                ws_aktif.column_dimensions[get_column_letter(c)].width = 6 if c == 1 else (22 if c == 2 else 16)

            # --- SHEET 6: Analisis Audit Bawaslu (Selisih) ---
            ws_audit = wb.create_sheet(title='Analisis Audit & Selisih')
            ws_audit.views.sheetView[0].showGridLines = True
            ws_audit['A1'] = 'ANALISIS AUDIT KOMPARASI FORM A BAWASLU VS SIDALIH KPU'
            ws_audit['A1'].font = Font(name='Arial', size=12, bold=True, color='1F497D')
            ws_audit['A2'] = f'Pemeriksaan Selisih Pergerakan Data Pemilih, Pertumbuhan Bersih & Kepadatan TPS | Periode: {periode_txt}'
            ws_audit['A2'].font = Font(name='Arial', size=9, italic=True)

            audit_hdrs = [
                'No', unit_title, 'Pemilih Awal', 'Total TMS', 'Pemilih Baru',
                'Hasil Form A (BA)', 'Pemilih Aktif KPU', 'Selisih Data', 'Status Audit',
                'Pertumbuhan Bersih (Net)', 'Ubah Elemen Data', 'Jumlah TPS', 'Kepadatan (Pem/TPS)'
            ]
            for c_idx, h in enumerate(audit_hdrs, 1):
                c = ws_audit.cell(row=4, column=c_idx, value=h)
                c.font = Font(name='Arial', size=9, bold=True, color='FFFFFF')
                c.fill = fill_kpu_hdr
                c.alignment = Alignment(horizontal='center', vertical='center')

            for r_idx, kec in enumerate(regions, 5):
                c3 = self.pemilih_awal_dict.get(kec, default_map.get(kec, 0))
                tms_list = tms_src.get(kec, [0]*9)
                tms_sum = sum(tms_list[:8])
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

                row_vals = [
                    r_idx - 4, kec, c3, tms_sum, baru_sum,
                    form_a_res, kpu_act, diff, status_txt,
                    net_growth, ubah_sum, tps_n, density
                ]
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

            tot_r_audit = 5 + len(regions)
            ws_audit.cell(row=tot_r_audit, column=2, value='Jumlah Total').font = font_total
            ws_audit.cell(row=tot_r_audit, column=2).border = total_border
            ws_audit.cell(row=tot_r_audit, column=1).border = total_border

            # SUM for columns 3 to 8
            for c_idx in range(3, 9):
                col_l = get_column_letter(c_idx)
                c = ws_audit.cell(row=tot_r_audit, column=c_idx, value=f'=SUM({col_l}5:{col_l}{tot_r_audit-1})')
                c.font = font_total
                c.border = total_border
                c.alignment = Alignment(horizontal='right')
                c.number_format = '#,##0'

            # Status formula
            ws_audit.cell(row=tot_r_audit, column=9, value=f'=IF(COUNTIF(H5:H{tot_r_audit-1},"<>0")=0,"Klop (Sinkron)","Selisih")')
            ws_audit.cell(row=tot_r_audit, column=9).font = font_total
            ws_audit.cell(row=tot_r_audit, column=9).border = total_border
            ws_audit.cell(row=tot_r_audit, column=9).alignment = Alignment(horizontal='center')

            # SUM for columns 10, 11, 12
            for c_idx in (10, 11, 12):
                col_l = get_column_letter(c_idx)
                c = ws_audit.cell(row=tot_r_audit, column=c_idx, value=f'=SUM({col_l}5:{col_l}{tot_r_audit-1})')
                c.font = font_total
                c.border = total_border
                c.alignment = Alignment(horizontal='right')
                c.number_format = '#,##0'

            # Average density formula for col 13: G(total) / L(total)
            ws_audit.cell(row=tot_r_audit, column=13, value=f'=IF(L{tot_r_audit}>0,G{tot_r_audit}/L{tot_r_audit},0)')
            ws_audit.cell(row=tot_r_audit, column=13).font = font_total
            ws_audit.cell(row=tot_r_audit, column=13).border = total_border
            ws_audit.cell(row=tot_r_audit, column=13).alignment = Alignment(horizontal='right')
            ws_audit.cell(row=tot_r_audit, column=13).number_format = '#,##0.0'

            for c in range(1, 14):
                ws_audit.column_dimensions[get_column_letter(c)].width = 6 if c == 1 else (22 if c == 2 else 17)

            wb.save(out_path)
            self.status_lbl.config(text=f"Berhasil menyimpan file Excel lengkap: {os.path.basename(out_path)}", foreground='#006600')
            messagebox.showinfo("Sukses", f"File Excel Lengkap 6 Sheet berhasil dibuat!\n\nLokasi:\n{out_path}")

            if self.auto_open_var.get():
                try:
                    os.startfile(out_path)
                except Exception:
                    pass

        except Exception as e:
            messagebox.showerror("Error", f"Gagal menyimpan file Excel:\n{e}")
            self.status_lbl.config(text=f"Error saat menyimpan Excel: {e}", foreground='#A80000')


def main():
    root = tk.Tk()
    app = PDPBConverterApp(root)

    local_files = [f for f in os.listdir('.') if f.lower().endswith(('.mhtml', '.html'))]
    if local_files:
        local_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
        app.load_sidalih_file(os.path.abspath(local_files[0]))

    root.mainloop()


if __name__ == '__main__':
    main()
