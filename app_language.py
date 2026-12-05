"""Bahasa tampilan dan penulisan angka Indonesia."""
import re

DIVISION_NAME = 'Divisi Hukum, Pencegahan, Partisipasi Masyarakat, dan Hubungan Masyarakat'


def format_angka(value, spec=','):
    return format(value, spec).translate(str.maketrans(',.', '.,'))


def decimal_angka(value, digits=2, signed=False):
    return format_angka(value, ('+' if signed else '') + f',.{digits}f')


def signed_angka(value):
    return format_angka(value, '+,d')


def plain_language(text):
    replacements = {
        'Gross Churn Rate': 'Persentase penambahan dan pencoretan',
        'Gross Mutasi': 'Jumlah penambahan dan pencoretan',
        'Churn Rate': 'Persentase penambahan dan pencoretan',
        'Net Growth': 'Perubahan bersih', 'Inflow': 'Penambahan', 'Outflow': 'Pencoretan',
        'CQGR': 'pertumbuhan rata-rata per triwulan', 'OLS': 'perkiraan garis lurus',
        'Volatilitas': 'Tingkat perubahan', 'volatilitas': 'tingkat perubahan',
        'lokus': 'wilayah', 'Lokus': 'Wilayah', 'tipologi': 'kelompok', 'Tipologi': 'Kelompok',
        'VERDICT': 'ARAH PEMERIKSAAN', 'Verdict': 'Arah pemeriksaan',
        'EKSPANSIF DINAMIS': 'PERUBAHAN TINGGI, JUMLAH BERTAMBAH',
        'PEMBERSIHAN AGRESIF': 'PERUBAHAN TINGGI, JUMLAH BERKURANG',
        'EROSI PASIF': 'PERUBAHAN RENDAH, JUMLAH BERKURANG',
        'KONSOLIDASI STABIL': 'PERUBAHAN RENDAH, JUMLAH TETAP ATAU BERTAMBAH',
        'Baseline': 'Data awal', 'baseline': 'data awal',
        'snapshot': 'salinan data', 'Snapshot': 'Salinan data',
        'rekonsiliasi': 'pencocokan', 'Rekonsiliasi': 'Pencocokan',
        'anomali': 'hal yang perlu diperiksa', 'Anomali': 'Hal yang perlu diperiksa',
        'taktis': 'pemeriksaan', 'TAKTIS': 'PEMERIKSAAN',
        'Komparasi': 'Perbandingan', 'KOMPARASI': 'PERBANDINGAN',
        'deret waktu': 'riwayat antartriwulan', 'Deret Waktu': 'Riwayat Antartriwulan',
        'VOLATILITAS': 'TINGKAT PERUBAHAN', 'TIPOLOGI': 'KELOMPOK',
        'KUADRAN': 'KELOMPOK', 'Kuadran': 'Kelompok', 'kuadran': 'kelompok',
        'Ekspansif Dinamis': 'Perubahan tinggi, jumlah bertambah',
        'Pembersihan Agresif': 'Perubahan tinggi, jumlah berkurang',
        'Erosi Pasif': 'Perubahan rendah, jumlah berkurang',
        'Konsolidasi Stabil': 'Perubahan rendah, jumlah tetap atau bertambah',
        'Stabilitas Optimal (Pengawasan Rutin)': 'Pemeriksaan rutin',
        'Gross Churn': 'Penambahan dan pencoretan', 'Churn': 'Perubahan',
        'SINKRON 100% (KLOP)': 'JUMLAH COCOK', 'SINKRON 100%': 'JUMLAH COCOK',
        'sinkron 100%': 'jumlah cocok', 'Sinkron 100%': 'Jumlah cocok',
        'DATA SINKRON DAN SESUAI 100%': 'JUMLAH HASIL HITUNG COCOK',
        'by name by address': 'berdasarkan nama dan alamat',
        'door-to-door': 'dengan pemeriksaan langsung',
        'mitigasi': 'langkah pencegahan', 'Mitigasi': 'Langkah pencegahan',
        'restrukturisasi': 'penataan ulang',
        'Kapasitas maksimal yang diatur KPU: 500 pemilih/TPS': 'Acuan pemeriksaan aplikasi: rata-rata 500 pemilih/TPS; belum menunjukkan jumlah setiap TPS',
    }
    for old, new in replacements.items():
        text = re.sub(r'(?<!\w)' + re.escape(old) + r'(?!\w)', lambda _: new, text)
    # Normalize existing legacy report output once, without changing paths or source data.
    text = re.sub(r'\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b',
                  lambda match: match[0].translate(str.maketrans(',.', '.,')), text)
    text = re.sub(r'(?<![\d.])\b(\d+)\.(\d{1,2})%', r'\1,\2%', text)
    return text
