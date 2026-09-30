# -*- coding: utf-8 -*-
"""
Aplikasi Rekapitulasi & Analisis Pengawasan PDPB Bawaslu Kabupaten Tojo Una-Una
Modern UI Edition powered by PySide6 (Qt 6.11+)

Menggunakan arsitektur berlapis yang mengintegrasikan core engine kalkulasi,
reconciliasi data, analisis volatilitas, dan ekspor resmi dengan antarmuka
desktop modern berstandar enterprise.
"""

import sys
import os
import glob
import tempfile
import json
from datetime import datetime

# PySide6 Imports
from PySide6.QtCore import Qt, QSize, Signal, Slot
from PySide6.QtGui import QFont, QIcon, QColor, QPalette
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QTabWidget, QLabel, QPushButton, QComboBox, QLineEdit, QTextEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame, QSplitter,
    QFileDialog, QMessageBox, QGraphicsDropShadowEffect, QScrollArea,
    QProgressBar, QDialog
)

# Matplotlib Qt Backend
import matplotlib
matplotlib.use('QtAgg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
import numpy as np

# Core Engine Import (Parser, Export Builders, Math Formulas)
import Aplikasi_Rekap_PDPB_Bawaslu as core


# ==============================================================================
# MODERN QSS THEME STYLESHEET (BAWASLU ENTERPRISE PALETTE)
# ==============================================================================
MODERN_QSS = """
QMainWindow {
    background-color: #F8FAFC;
    color: #1E293B;
    font-family: 'Segoe UI', Arial, sans-serif;
}

QWidget {
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
    color: #1E293B;
}

/* Header & Banner */
#headerFrame {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0F2C59, stop:1 #1F497D);
    border-radius: 8px;
    padding: 14px 18px;
    margin-bottom: 6px;
}

#headerTitle {
    color: #FFFFFF;
    font-size: 17px;
    font-weight: bold;
    letter-spacing: 0.5px;
}

#headerSubtitle {
    color: #CBD5E1;
    font-size: 12px;
}

/* Action Bars & Controls */
#controlBar {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 8px 12px;
    margin-bottom: 8px;
}

#toolbarFrame {
    background-color: #F1F5F9;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 10px;
    margin-bottom: 6px;
}

/* Push Buttons */
QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
    color: #1E293B;
}

QPushButton:hover {
    background-color: #F1F5F9;
    border-color: #94A3B8;
}

QPushButton:pressed {
    background-color: #E2E8F0;
}

QPushButton#btnPrimary {
    background-color: #0F2C59;
    color: #FFFFFF;
    border: 1px solid #0F2C59;
}

QPushButton#btnPrimary:hover {
    background-color: #1F497D;
    border-color: #1F497D;
}

QPushButton#btnSuccess {
    background-color: #107C41;
    color: #FFFFFF;
    border: 1px solid #107C41;
}

QPushButton#btnSuccess:hover {
    background-color: #148A49;
}

QPushButton#btnExport {
    background-color: #1F497D;
    color: #FFFFFF;
    border: 1px solid #1F497D;
}

QPushButton#btnExport:hover {
    background-color: #2B64A8;
}

/* Input Fields & Comboboxes */
QLineEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 10px;
    selection-background-color: #1F497D;
}

QLineEdit:focus {
    border: 1.5px solid #1F497D;
}

QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 10px;
    min-height: 20px;
}

QComboBox:focus {
    border: 1.5px solid #1F497D;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #E2E8F0;
}

/* Modern Tab Widget */
QTabWidget::pane {
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    background-color: #FFFFFF;
    top: -1px;
}

QTabBar::tab {
    background-color: #F1F5F9;
    border: 1px solid #E2E8F0;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 14px;
    margin-right: 4px;
    font-weight: 600;
    color: #475569;
}

QTabBar::tab:selected {
    background-color: #FFFFFF;
    border-color: #CBD5E1;
    border-top: 3px solid #0F2C59;
    color: #0F2C59;
}

QTabBar::tab:hover:!selected {
    background-color: #E2E8F0;
    color: #1E293B;
}

/* Modern Table Widget */
QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    gridline-color: #F1F5F9;
    selection-background-color: #E0E7FF;
    selection-color: #1E293B;
}

QHeaderView::section {
    background-color: #0F2C59;
    color: #FFFFFF;
    font-weight: bold;
    padding: 6px;
    border: 1px solid #1F497D;
    font-size: 12px;
}

/* Scrollbars */
QScrollBar:vertical {
    border: none;
    background: #F1F5F9;
    width: 10px;
    margin: 0px;
    border-radius: 5px;
}

QScrollBar::handle:vertical {
    background: #CBD5E1;
    min-height: 25px;
    border-radius: 5px;
}

QScrollBar::handle:vertical:hover {
    background: #94A3B8;
}

/* Text Editors */
QTextEdit {
    background-color: #FCFCFD;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 8px;
    font-family: 'Consolas', monospace;
    font-size: 12px;
    line-height: 1.4;
}

/* Status Bar */
QStatusBar {
    background-color: #F1F5F9;
    border-top: 1px solid #E2E8F0;
    color: #475569;
    font-size: 12px;
}
"""


# ==============================================================================
# MODERN METRIC KPI CARD COMPONENT
# ==============================================================================
class ModernKPICardQt(QFrame):
    """Kartu metrik KPI modern dengan rounded corners, bayangan lembut, dan penekanan angka."""
    def __init__(self, title, value="0", subtitle="", accent_color="#0F2C59", parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-top: 3.5px solid {accent_color};
                border-radius: 8px;
            }}
        """)

        # Drop shadow effect
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(10)
        shadow.setColor(QColor(0, 0, 0, 15))
        shadow.setOffset(0, 2)
        self.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(2)

        self.lbl_title = QLabel(title.upper())
        self.lbl_title.setStyleSheet("font-size: 10px; font-weight: bold; color: #64748B; border: none;")
        layout.addWidget(self.lbl_title)

        self.lbl_value = QLabel(value)
        self.lbl_value.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {accent_color}; border: none;")
        layout.addWidget(self.lbl_value)

        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setStyleSheet("font-size: 11px; color: #475569; border: none;")
        layout.addWidget(self.lbl_sub)

    def update_metrics(self, value, subtitle=None):
        self.lbl_value.setText(str(value))
        if subtitle is not None:
            self.lbl_sub.setText(str(subtitle))


# ==============================================================================
# MODAL DIALOGS: PANDUAN VOLATILITAS & BASELINE EDITOR
# ==============================================================================
class VolatilityGuidanceDialog(QDialog):
    """Dialog modal panduan lengkap instrumen volatilitas, formula, tipologi kuadran, dan dasar hukum."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Panduan Resmi Instrumen Volatilitas & Tipologi Kerawanan Pemilih - Bawaslu Tona")
        self.resize(860, 640)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        hdr = QFrame()
        hdr.setObjectName("headerFrame")
        h_layout = QVBoxLayout(hdr)
        h_layout.setContentsMargins(14, 10, 14, 10)
        lbl1 = QLabel("PANDUAN INSTRUMEN PENGAWASAN INDEKS VOLATILITAS PEMILIH")
        lbl1.setObjectName("headerTitle")
        lbl2 = QLabel("Badan Pengawas Pemilihan Umum Kabupaten Tojo Una-Una | Divisi Pencegahan, Parmas & Humas")
        lbl2.setObjectName("headerSubtitle")
        h_layout.addWidget(lbl1)
        h_layout.addWidget(lbl2)
        layout.addWidget(hdr)

        txt_info = QTextEdit()
        txt_info.setReadOnly(True)
        txt_info.setFont(QFont("Consolas", 10))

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
        txt_info.setPlainText(guidance_content)
        layout.addWidget(txt_info, 1)

        btn_box = QHBoxLayout()
        btn_box.addStretch()
        btn_close = QPushButton("Tutup Panduan")
        btn_close.setObjectName("btnPrimary")
        btn_close.clicked.connect(self.accept)
        btn_box.addWidget(btn_close)
        layout.addLayout(btn_box)


class BaselineEditorDialog(QDialog):
    """Dialog modal untuk mengatur atau mengedit angka Pemilih Awal (TW2 / C3)."""
    def __init__(self, baseline_dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pengaturan Pemilih Awal (Baseline TW Sebelumnya)")
        self.resize(540, 560)
        self.baseline_dict = dict(baseline_dict)
        self.updated_dict = dict(baseline_dict)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        lbl_desc = QLabel("<b>Sesuaikan Angka Pemilih Awal (Kolom 3 Form A.DPB3):</b><br/>Default berpedoman pada Berita Acara Rekapitulasi Triwulan II Tahun 2026 (Total: 126.323 pemilih).")
        lbl_desc.setWordWrap(True)
        layout.addWidget(lbl_desc)

        self.table = QTableWidget(len(core.DEFAULT_KECAMATAN), 3)
        self.table.setHorizontalHeaderLabels(["No", "Nama Kecamatan", "Pemilih Awal (C3)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setAlternatingRowColors(True)

        for i, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            item_no = QTableWidgetItem(str(i + 1))
            item_no.setFlags(item_no.flags() & ~Qt.ItemIsEditable)
            item_no.setTextAlignment(Qt.AlignCenter)

            item_kec = QTableWidgetItem(kec)
            item_kec.setFlags(item_kec.flags() & ~Qt.ItemIsEditable)

            val = self.baseline_dict.get(kec, 0)
            item_val = QTableWidgetItem(str(val))
            item_val.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            self.table.setItem(i, 0, item_no)
            self.table.setItem(i, 1, item_kec)
            self.table.setItem(i, 2, item_val)

        layout.addWidget(self.table, 1)

        btn_layout = QHBoxLayout()
        btn_reset = QPushButton("🔄 Reset ke Standar TW2")
        btn_reset.clicked.connect(self.reset_to_default)
        btn_layout.addWidget(btn_reset)

        btn_layout.addStretch()

        btn_cancel = QPushButton("Batal")
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        btn_save = QPushButton("💾 Terapkan & Hitung Ulang")
        btn_save.setObjectName("btnPrimary")
        btn_save.clicked.connect(self.save_and_apply)
        btn_layout.addWidget(btn_save)

        layout.addLayout(btn_layout)

    def reset_to_default(self):
        for i, (kec, def_val) in enumerate(core.DEFAULT_KECAMATAN):
            self.table.item(i, 2).setText(str(def_val))

    def save_and_apply(self):
        try:
            for i, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
                txt_v = self.table.item(i, 2).text().replace(',', '').strip()
                self.updated_dict[kec] = int(txt_v)
            self.accept()
        except ValueError:
            QMessageBox.warning(self, "Peringatan", "Harap masukkan angka bulat yang valid pada seluruh kecamatan!")


# ==============================================================================
# JENDELA UTAMA APLIKASI PDPB PYSIDE6
# ==============================================================================
class MainWindowPDPB(QMainWindow):
    """Jendela Utama Aplikasi Pengawasan PDPB Bawaslu Tojo Una-Una (PySide6 Edition)."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Aplikasi Pengawasan & Analisis PDPB - Bawaslu Kabupaten Tojo Una-Una (PySide6 Edition)")
        self.resize(1360, 860)
        self.setMinimumSize(1100, 700)

        # Core State Handlers
        self.current_file = ""
        self.parsed_metadata = {}
        self.extracted_data = {}
        self.pemilih_awal_dict = {kec: val for kec, val in core.DEFAULT_KECAMATAN}
        self.summary_stats = {}
        self.timeline_datasets = []
        self.current_time_start_idx = 0
        self.current_time_end_idx = 0

        # Baseline Init
        base_item = core.synthesize_baseline_summary(self.pemilih_awal_dict, label="Baseline TW II (Juni 2026)")
        self.timeline_datasets.append(base_item)

        self.setAcceptDrops(True)
        self.init_ui()
        self.autoload_initial_file()

    def is_non_tahapan_mode(self):
        """Memeriksa apakah saat ini berada dalam mode Non-Tahapan (tanpa Panwaslu)."""
        if hasattr(self, 'combo_mode_tahapan') and self.combo_mode_tahapan:
            return "Non-Tahapan" in self.combo_mode_tahapan.currentText()
        return True

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(14, 12, 14, 10)
        main_layout.setSpacing(8)

        # 1. Header Banner
        header = QFrame()
        header.setObjectName("headerFrame")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(12, 6, 12, 6)

        v_titles = QVBoxLayout()
        lbl_t1 = QLabel("DASHBOARD PENGAWASAN & STUDIO ANALISIS PDPB (FORM A.DPB3)")
        lbl_t1.setObjectName("headerTitle")
        lbl_t2 = QLabel("Badan Pengawas Pemilihan Umum Kabupaten Tojo Una-Una | Divisi Pencegahan, Partisipasi Masyarakat & Humas")
        lbl_t2.setObjectName("headerSubtitle")
        v_titles.addWidget(lbl_t1)
        v_titles.addWidget(lbl_t2)
        h_layout.addLayout(v_titles)

        h_layout.addStretch()

        self.lbl_audit_badge = QLabel("MENUNGGU BERKAS")
        self.lbl_audit_badge.setStyleSheet("""
            background-color: #64748B; color: #FFFFFF; font-weight: bold;
            font-size: 11px; padding: 6px 14px; border-radius: 12px;
        """)
        h_layout.addWidget(self.lbl_audit_badge)
        main_layout.addWidget(header)

        # 2. Control Bar (File, Periode, Koreksi)
        ctrl_bar = QFrame()
        ctrl_bar.setObjectName("controlBar")
        ctrl_layout = QHBoxLayout(ctrl_bar)
        ctrl_layout.setContentsMargins(10, 6, 10, 6)
        ctrl_layout.setSpacing(8)

        ctrl_layout.addWidget(QLabel("<b>File Sidalih / Snapshot:</b>"))
        self.txt_file = QLineEdit()
        self.txt_file.setReadOnly(True)
        self.txt_file.setPlaceholderText("Pilih berkas Sidalih (.mhtml / .html) atau Snapshot (.pdpb)...")
        ctrl_layout.addWidget(self.txt_file, 4)

        btn_browse = QPushButton("📁 Pilih Berkas...")
        btn_browse.setObjectName("btnPrimary")
        btn_browse.clicked.connect(self.browse_file)
        ctrl_layout.addWidget(btn_browse)

        ctrl_layout.addWidget(QLabel("<b>Periode:</b>"))
        self.txt_periode = QLineEdit("Triwulan III Tahun 2026 (Bulan September 2026)")
        ctrl_layout.addWidget(self.txt_periode, 3)

        btn_baseline = QPushButton("⚙️ Pemilih Awal...")
        btn_baseline.clicked.connect(self.open_baseline_dialog)
        ctrl_layout.addWidget(btn_baseline)

        btn_snapshot = QPushButton("💾 Snapshot (.pdpb)...")
        btn_snapshot.clicked.connect(self.save_snapshot_action)
        ctrl_layout.addWidget(btn_snapshot)

        btn_excel_export = QPushButton("📊 Ekspor Excel Lengkap")
        btn_excel_export.setObjectName("btnSuccess")
        btn_excel_export.clicked.connect(self.export_excel_action)
        ctrl_layout.addWidget(btn_excel_export)

        main_layout.addWidget(ctrl_bar)

        # 3. Modern KPI Metric Cards Container (6 Kartu)
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(8)

        self.kpi_aktif = ModernKPICardQt("Total Pemilih Aktif", "0", "Lk: 0 | Pr: 0 (0 TPS)", "#0F2C59")
        self.kpi_baru = ModernKPICardQt("Pemilih Baru", "0", "Lk: 0 | Pr: 0", "#107C41")
        self.kpi_tms = ModernKPICardQt("Pemilih TMS", "0", "Meninggal: 0 | Pindah: 0", "#C62828")
        self.kpi_ubah = ModernKPICardQt("Ubah Elemen Data", "0", "Lk: 0 | Pr: 0", "#ED6C02")
        self.kpi_audit = ModernKPICardQt("Rekonsiliasi BA KPU", "0", "Selisih: 0 Pemilih", "#1F497D")
        self.kpi_dis = ModernKPICardQt("Pemilih Disabilitas", "0", "Prevalensi: 0.00%", "#6A1B9A")

        cards_layout.addWidget(self.kpi_aktif)
        cards_layout.addWidget(self.kpi_baru)
        cards_layout.addWidget(self.kpi_tms)
        cards_layout.addWidget(self.kpi_ubah)
        cards_layout.addWidget(self.kpi_audit)
        cards_layout.addWidget(self.kpi_dis)
        main_layout.addLayout(cards_layout)

        # 4. Central Tab Navigation Widget
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs, 1)

        self.setup_tab_dashboard()
        self.setup_tab_ringkasan()
        self.setup_tab_tms()
        self.setup_tab_baru_ubah()
        self.setup_tab_disabilitas()
        self.setup_tab_narasi()
        self.setup_tab_laporan()

        # 5. Status Bar
        self.statusBar().showMessage("Aplikasi siap. Silakan muat berkas Sidalih.")

    # --------------------------------------------------------------------------
    # TAB 1: DASHBOARD VISUALISASI
    # --------------------------------------------------------------------------
    def setup_tab_dashboard(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Toolbar Frame: Filter Slicer & Sudut Pandang
        tb = QFrame()
        tb.setObjectName("toolbarFrame")
        tb_layout = QHBoxLayout(tb)
        tb_layout.setContentsMargins(6, 4, 6, 4)
        tb_layout.setSpacing(10)

        tb_layout.addWidget(QLabel("<b>📍 Filter Wilayah:</b>"))
        self.combo_slicer = QComboBox()
        self.combo_slicer.addItem("SEMUA KECAMATAN (KABUPATEN)")
        for kec, _ in core.DEFAULT_KECAMATAN:
            self.combo_slicer.addItem(kec)
        self.combo_slicer.currentIndexChanged.connect(self.on_dashboard_param_changed)
        tb_layout.addWidget(self.combo_slicer, 2)

        tb_layout.addWidget(QLabel("<b>📊 Sudut Pandang:</b>"))
        self.combo_view = QComboBox()
        self.combo_view.addItems([
            "1. Audit Selisih & Mutasi Pemilih",
            "2. Disabilitas & Kepadatan TPS",
            "3. Pemutakhiran Data & Demografi",
            "4. Tren Pertumbuhan & Proyeksi Prediktif",
            "5. Peringkat Volatilitas & Dinamika Wilayah"
        ])
        self.combo_view.currentIndexChanged.connect(self.on_dashboard_param_changed)
        tb_layout.addWidget(self.combo_view, 3)

        btn_guidance = QPushButton("📘 Panduan Volatilitas")
        btn_guidance.clicked.connect(self.show_volatility_guidance_dialog)
        tb_layout.addWidget(btn_guidance)

        btn_save_png = QPushButton("📷 Simpan Gambar (.png)")
        btn_save_png.clicked.connect(self.export_dashboard_png)
        tb_layout.addWidget(btn_save_png)

        layout.addWidget(tb)

        # Matplotlib Qt Canvas
        self.fig, self.axes = plt.subplots(2, 2, figsize=(11, 6.5))
        self.fig.patch.set_facecolor('#FFFFFF')
        self.canvas_dash = FigureCanvas(self.fig)
        layout.addWidget(self.canvas_dash, 1)

        self.tabs.addTab(w, "📊 Dashboard Visualisasi")

    # --------------------------------------------------------------------------
    # TAB 2: RINGKASAN & FORM A.DPB3
    # --------------------------------------------------------------------------
    def setup_tab_ringkasan(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        self.table_forma = QTableWidget()
        cols = [
            "No", "Nama Kecamatan", "Pemilih Awal (C3)", "Total TMS", "Total Baru",
            "Hasil BA (3-4+5)", "Sidalih KPU", "Selisih (+/-)", "Jumlah TPS", "Disabilitas"
        ]
        self.table_forma.setColumnCount(len(cols))
        self.table_forma.setHorizontalHeaderLabels(cols)
        self.table_forma.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_forma.setAlternatingRowColors(True)
        layout.addWidget(self.table_forma)

        self.tabs.addTab(w, "📋 Ringkasan & Form A.DPB3")

    # --------------------------------------------------------------------------
    # TAB 3: RINCIAN PEMILIH TMS
    # --------------------------------------------------------------------------
    def setup_tab_tms(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        self.table_tms = QTableWidget()
        cols = [
            "No", "Wilayah / Kecamatan", "Meninggal", "Ganda", "Dibawah Umur",
            "Pindah Domisili", "WNA", "TNI", "Polri", "TPS Tidak Sesuai", "Total TMS"
        ]
        self.table_tms.setColumnCount(len(cols))
        self.table_tms.setHorizontalHeaderLabels(cols)
        self.table_tms.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_tms.setAlternatingRowColors(True)
        layout.addWidget(self.table_tms)

        self.tabs.addTab(w, "❌ Rincian Pemilih TMS")

    # --------------------------------------------------------------------------
    # TAB 4: PEMILIH BARU & UBAH DATA
    # --------------------------------------------------------------------------
    def setup_tab_baru_ubah(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        self.table_baru = QTableWidget()
        cols = ["No", "Wilayah / Kecamatan", "Baru Lk", "Baru Pr", "Total Baru", "Ubah Lk", "Ubah Pr", "Total Ubah"]
        self.table_baru.setColumnCount(len(cols))
        self.table_baru.setHorizontalHeaderLabels(cols)
        self.table_baru.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_baru.setAlternatingRowColors(True)
        layout.addWidget(self.table_baru)

        self.tabs.addTab(w, "➕ Baru & Ubah Data")

    # --------------------------------------------------------------------------
    # TAB 5: RAGAM DISABILITAS
    # --------------------------------------------------------------------------
    def setup_tab_disabilitas(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        self.table_dis = QTableWidget()
        cols = ["No", "Wilayah / Kecamatan", "Fisik", "Intelektual", "Mental", "Wicara", "Rungu", "Netra", "Total Disabilitas"]
        self.table_dis.setColumnCount(len(cols))
        self.table_dis.setHorizontalHeaderLabels(cols)
        self.table_dis.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table_dis.setAlternatingRowColors(True)
        layout.addWidget(self.table_dis)

        self.tabs.addTab(w, "♿ Ragam Disabilitas")

    # --------------------------------------------------------------------------
    # TAB 6: SARAN PERBAIKAN
    # --------------------------------------------------------------------------
    def setup_tab_narasi(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        top_f = QHBoxLayout()
        top_f.addWidget(QLabel("<b>Draf Saran Perbaikan / Catatan Pengawasan Bawaslu (Dapat Disalin):</b>"))
        top_f.addStretch()
        btn_copy = QPushButton("📋 Salin Teks ke Clipboard")
        btn_copy.clicked.connect(self.copy_narasi_action)
        top_f.addWidget(btn_copy)
        layout.addLayout(top_f)

        self.txt_narasi = QTextEdit()
        self.txt_narasi.setReadOnly(True)
        layout.addWidget(self.txt_narasi)

        self.tabs.addTab(w, "📝 Narasi Saran Perbaikan")

    # --------------------------------------------------------------------------
    # TAB 7: LAPORAN ANALISIS EKSEKUTIF
    # --------------------------------------------------------------------------
    def setup_tab_laporan(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)

        # Baris Opsi Konteks Pengawasan (Toggle Mode) & Action Buttons
        opt_f = QFrame()
        opt_f.setObjectName("controlBar")
        opt_layout = QHBoxLayout(opt_f)
        opt_layout.setContentsMargins(8, 6, 8, 6)
        opt_layout.setSpacing(8)

        opt_layout.addWidget(QLabel("<b>⚙️ Konteks Pengawasan:</b>"))
        self.combo_mode_tahapan = QComboBox()
        self.combo_mode_tahapan.addItems([
            "Non-Tahapan (Pemutakhiran Berkelanjutan / Bawaslu Kab)",
            "Tahapan Pemilihan (Melibatkan Panwaslu Kecamatan)"
        ])
        self.combo_mode_tahapan.currentIndexChanged.connect(self.render_laporan_eksekutif)
        opt_layout.addWidget(self.combo_mode_tahapan, 3)

        btn_pdf = QPushButton("📑 Ekspor PDF Eksekutif (+Diagram)")
        btn_pdf.setObjectName("btnExport")
        btn_pdf.clicked.connect(self.export_pdf_action)
        opt_layout.addWidget(btn_pdf)

        btn_docx = QPushButton("📄 Ekspor Word (.docx)")
        btn_docx.setObjectName("btnExport")
        btn_docx.clicked.connect(self.export_docx_action)
        opt_layout.addWidget(btn_docx)

        btn_copy_lap = QPushButton("📋 Salin Laporan")
        btn_copy_lap.clicked.connect(self.copy_laporan_action)
        opt_layout.addWidget(btn_copy_lap)

        layout.addWidget(opt_f)

        self.txt_laporan = QTextEdit()
        self.txt_laporan.setReadOnly(True)
        layout.addWidget(self.txt_laporan, 1)

        self.tabs.addTab(w, "🏛️ Laporan Analisis Eksekutif")

    # --------------------------------------------------------------------------
    # DRAG & DROP & FILE HANDLING
    # --------------------------------------------------------------------------
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if any(u.toLocalFile().lower().endswith(('.mhtml', '.html', '.pdpb', '.json')) for u in urls):
                event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            fn = url.toLocalFile()
            if fn.lower().endswith(('.mhtml', '.html', '.pdpb', '.json')):
                if fn.lower().endswith(('.pdpb', '.json')):
                    self.load_snapshot_file(fn)
                else:
                    self.load_sidalih_file(fn)
                break

    def autoload_initial_file(self):
        """Mendeteksi dan memuat otomatis berkas MHTML / Snapshot di folder kerja."""
        files = [f for f in os.listdir('.') if f.lower().endswith(('.mhtml', '.html', '.pdpb'))]
        if files:
            files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
            chosen = os.path.abspath(files[0])
            if chosen.lower().endswith('.pdpb'):
                self.load_snapshot_file(chosen)
            else:
                self.load_sidalih_file(chosen)

    def browse_file(self):
        fn, _ = QFileDialog.getOpenFileName(
            self, "Pilih Berkas Sidalih atau Snapshot PDPB", "",
            "Semua Berkas Terkait (*.mhtml *.html *.pdpb *.json);;Berkas MHTML Sidalih (*.mhtml *.html);;Snapshot PDPB (*.pdpb *.json);;Semua Berkas (*.*)"
        )
        if fn:
            if fn.lower().endswith(('.pdpb', '.json')):
                self.load_snapshot_file(fn)
            else:
                self.load_sidalih_file(fn)

    def load_snapshot_file(self, fn):
        """Memuat berkas snapshot revisi (.pdpb / .json) ke dalam aplikasi."""
        try:
            with open(fn, 'r', encoding='utf-8') as f:
                snapshot = json.load(f)

            self.current_file = fn
            self.txt_file.setText(os.path.basename(fn))
            self.extracted_data = snapshot.get('extracted_data', {})
            self.pemilih_awal_dict = snapshot.get('pemilih_awal_dict', {kec: val for kec, val in core.DEFAULT_KECAMATAN})
            periode = snapshot.get('periode', '')
            if periode:
                self.txt_periode.setText(periode)

            self.recalculate_all_and_refresh()
            self.statusBar().showMessage(f"Berhasil memuat Snapshot: {os.path.basename(fn)}", 5000)
            QMessageBox.information(
                self, "Sukses",
                f"Snapshot berhasil dimuat:\n{os.path.basename(fn)}\nTotal data: {len(self.extracted_data.get('aktif', {}))} Kecamatan."
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal membaca berkas snapshot PDPB:\n{e}")

    def save_snapshot_action(self):
        """Menyimpan data saat ini ke berkas snapshot mandiri (.pdpb)."""
        if not self.extracted_data:
            QMessageBox.warning(self, "Peringatan", "Belum ada data untuk disimpan sebagai snapshot!")
            return

        periode_str = self.txt_periode.text().strip()
        safe_p = "".join(c if c.isalnum() else "_" for c in periode_str.split('(')[0].strip())
        default_name = f"PDPB_Snapshot_{safe_p}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdpb"

        fn, _ = QFileDialog.getSaveFileName(
            self, "Simpan Snapshot Berkas Revisi PDPB", default_name,
            "Snapshot PDPB Bawaslu (*.pdpb);;File JSON (*.json);;Semua File (*.*)"
        )
        if not fn:
            return

        snapshot = {
            "version": "2.0",
            "type": "PDPB_REVISION_SNAPSHOT",
            "timestamp": datetime.now().isoformat(),
            "periode": periode_str,
            "label": f"Snapshot Pengawasan PDPB {periode_str.split('(')[0].strip()}",
            "is_data_revised": True,
            "pemilih_awal_dict": self.pemilih_awal_dict,
            "extracted_data": self.extracted_data,
            "correction_history": [],
            "audit_note": f"Snapshot PDPB diekspor melalui Aplikasi PySide6 pada {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}"
        }
        try:
            with open(fn, 'w', encoding='utf-8') as f:
                json.dump(snapshot, f, indent=2, ensure_ascii=False)

            QMessageBox.information(
                self, "Sukses",
                f"Snapshot berkas PDPB berhasil disimpan ke:\n{fn}\n\nBerkas ini dapat dibuka kembali kapan saja secara mandiri tanpa memerlukan akses portal web Sidalih."
            )
            self.statusBar().showMessage(f"Snapshot tersimpan: {os.path.basename(fn)}", 5000)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan berkas snapshot:\n{e}")

    def open_baseline_dialog(self):
        """Membuka dialog pengaturan Pemilih Awal (TW2 / C3)."""
        dlg = BaselineEditorDialog(self.pemilih_awal_dict, self)
        if dlg.exec():
            self.pemilih_awal_dict = dlg.updated_dict
            self.recalculate_all_and_refresh()
            self.statusBar().showMessage("Angka Pemilih Awal diperbarui & direkonsiliasi ulang.", 5000)
            QMessageBox.information(
                self, "Berhasil",
                "Angka baseline Pemilih Awal berhasil diperbarui!\nSeluruh kartu metrik, rekonsiliasi Form A, dan laporan telah dihitung ulang."
            )

    def show_volatility_guidance_dialog(self):
        """Menampilkan dialog modal panduan instrumen volatilitas dan 4-kuadran."""
        dlg = VolatilityGuidanceDialog(self)
        dlg.exec()

    def load_sidalih_file(self, file_path):
        try:
            self.current_file = file_path
            self.txt_file.setText(os.path.basename(file_path))
            meta, tables = core.parse_sidalih_file(file_path)
            self.parsed_metadata = meta

            # Extract per kec
            tbl_wil, tbl_tms, tbl_baru, tbl_dis = tables
            extracted = {'aktif': {}, 'tms': {}, 'baru': {}, 'disabilitas': {}}

            for r in tbl_wil[1:-1]:
                extracted['aktif'][r[0]] = {'tps': int(r[1]), 'lk': int(r[2]), 'pr': int(r[3]), 'total': int(r[4])}
            for r in tbl_tms[1:]:
                extracted['tms'][r[0]] = [int(x) for x in r[1:]]
            for r in tbl_baru[1:]:
                extracted['baru'][r[0]] = [int(x) for x in r[1:]]
            for r in tbl_dis[1:]:
                extracted['disabilitas'][r[0]] = [int(x) for x in r[1:]]

            self.extracted_data = extracted
            self.recalculate_all_and_refresh()
            self.statusBar().showMessage(f"Berhasil memuat berkas: {os.path.basename(file_path)}", 5000)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal membaca berkas Sidalih:\n{e}")

    def recalculate_all_and_refresh(self):
        """Menjalankan kalkulasi rekonsiliasi dan merender seluruh kartu KPI, tabel, grafik, dan laporan."""
        ext = self.extracted_data
        if not ext:
            return

        tot_c3 = sum(self.pemilih_awal_dict.values())
        tot_kpu = sum(d.get('total', 0) for d in ext['aktif'].values())
        tot_lk = sum(d.get('lk', 0) for d in ext['aktif'].values())
        tot_pr = sum(d.get('pr', 0) for d in ext['aktif'].values())
        tot_tps = sum(d.get('tps', 0) for d in ext['aktif'].values())

        tot_tms = sum(v[8] for v in ext['tms'].values()) if ext.get('tms') else 0
        tot_baru = sum(v[4] for v in ext['baru'].values()) if ext.get('baru') else 0
        tot_ubah = sum(v[5] for v in ext['baru'].values()) if ext.get('baru') else 0

        tot_hasil = tot_c3 - tot_tms + tot_baru
        tot_diff = tot_kpu - tot_hasil

        tot_meninggal = sum(v[0] for v in ext['tms'].values()) if ext.get('tms') else 0
        tot_ganda = sum(v[1] for v in ext['tms'].values()) if ext.get('tms') else 0
        tot_pindah = sum(v[3] for v in ext['tms'].values()) if ext.get('tms') else 0

        tot_dis_cats = [0] * 7
        for v in ext['disabilitas'].values():
            for i in range(min(6, len(v))):
                tot_dis_cats[i] += v[i]
        tot_disabilitas = sum(tot_dis_cats[:6])
        tot_dis_cats[6] = tot_disabilitas

        # Per Kec summary
        per_kec = {}
        discrepancies = []
        for kec, _ in core.DEFAULT_KECAMATAN:
            c3 = self.pemilih_awal_dict.get(kec, 0)
            a = ext['aktif'].get(kec, {})
            kpu = a.get('total', 0)
            t_row = ext['tms'].get(kec, [0]*9)
            b_row = ext['baru'].get(kec, [0]*6)
            d_row = ext['disabilitas'].get(kec, [0]*6)

            tms_sum = t_row[8] if len(t_row) > 8 else sum(t_row[:8])
            baru = b_row[4] if len(b_row) > 4 else sum(b_row[:2])
            ubah = b_row[5] if len(b_row) > 5 else sum(b_row[2:4])
            diff = kpu - (c3 - tms_sum + baru)

            per_kec[kec] = {
                'c3': c3, 'total_kpu': kpu, 'tms_sum': tms_sum, 'total_baru': baru,
                'total_ubah': ubah, 'diff': diff, 'tps': a.get('tps', 0),
                'lk': a.get('lk', 0), 'pr': a.get('pr', 0), 'dis_list': d_row + [sum(d_row)]
            }
            if diff != 0:
                discrepancies.append((kec, diff, c3, kpu, tms_sum, baru))

        self.summary_stats = {
            'tot_c3': tot_c3, 'tot_kpu': tot_kpu, 'tot_lk': tot_lk, 'tot_pr': tot_pr,
            'tot_tms': tot_tms, 'tot_baru': tot_baru, 'tot_ubah': tot_ubah,
            'tot_hasil': tot_hasil, 'tot_diff': tot_diff, 'tot_tps': tot_tps,
            'tot_meninggal': tot_meninggal, 'tot_ganda': tot_ganda, 'tot_pindah': tot_pindah,
            'tot_dis_cats': tot_dis_cats, 'discrepancies': discrepancies,
            'per_kec': per_kec, 'kec_names': [k for k, _ in core.DEFAULT_KECAMATAN]
        }

        # Update Badges & Cards
        if tot_diff == 0:
            self.lbl_audit_badge.setText("SINKRON 100% (KLOP)")
            self.lbl_audit_badge.setStyleSheet("""
                background-color: #107C41; color: #FFFFFF; font-weight: bold;
                font-size: 11px; padding: 6px 14px; border-radius: 12px;
            """)
        else:
            self.lbl_audit_badge.setText(f"SELISIH {tot_diff:+d} PEMILIH")
            self.lbl_audit_badge.setStyleSheet("""
                background-color: #C62828; color: #FFFFFF; font-weight: bold;
                font-size: 11px; padding: 6px 14px; border-radius: 12px;
            """)

        self.kpi_aktif.update_metrics(f"{tot_kpu:,}", f"Lk: {tot_lk:,} | Pr: {tot_pr:,} ({tot_tps:,} TPS)")
        self.kpi_baru.update_metrics(f"{tot_baru:,}", f"Perubahan Bersih: {tot_baru - tot_tms:+d}")
        self.kpi_tms.update_metrics(f"{tot_tms:,}", f"Meninggal: {tot_meninggal:,} | Pindah: {tot_pindah:,}")
        self.kpi_ubah.update_metrics(f"{tot_ubah:,}", "Elemen Data Termutakhirkan")
        audit_str = "SINKRON 100%" if tot_diff == 0 else f"{tot_diff:+d} Pemilih"
        self.kpi_audit.update_metrics(audit_str, f"BA: {tot_hasil:,} vs Sidalih: {tot_kpu:,}")
        dis_prev = (tot_disabilitas / max(1, tot_kpu)) * 100
        self.kpi_dis.update_metrics(f"{tot_disabilitas:,}", f"Prevalensi: {dis_prev:.2f}% Total Pemilih")

        # Populate Tables & Views
        self.populate_tables()
        self.render_dashboard_charts()
        self.render_narasi_saran()
        self.render_laporan_eksekutif()

    def populate_tables(self):
        """Mengisi data ke dalam seluruh QTableWidget."""
        ext = self.extracted_data
        pk = self.summary_stats['per_kec']

        # 1. Form A
        self.table_forma.setRowCount(len(core.DEFAULT_KECAMATAN))
        for r_i, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            kd = pk[kec]
            vals = [
                str(r_i + 1), kec, f"{kd['c3']:,}", f"{kd['tms_sum']:,}", f"{kd['total_baru']:,}",
                f"{kd['c3'] - kd['tms_sum'] + kd['total_baru']:,}", f"{kd['total_kpu']:,}",
                f"{kd['diff']:+d}" if kd['diff'] != 0 else "0", str(kd['tps']), f"{kd['dis_list'][6]:,}"
            ]
            for c_i, v in enumerate(vals):
                item = QTableWidgetItem(v)
                if c_i in [0, 8]:
                    item.setTextAlignment(Qt.AlignCenter)
                elif c_i == 1:
                    item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                else:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

                if c_i == 7 and kd['diff'] != 0:
                    item.setBackground(QColor('#FFEBEE'))
                    item.setForeground(QColor('#C62828'))
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self.table_forma.setItem(r_i, c_i, item)

        # 2. TMS Table
        self.table_tms.setRowCount(len(core.DEFAULT_KECAMATAN))
        for r_i, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            t_row = ext['tms'].get(kec, [0]*9)
            vals = [str(r_i + 1), kec] + [f"{x:,}" for x in t_row]
            for c_i, v in enumerate(vals):
                item = QTableWidgetItem(v)
                item.setTextAlignment(Qt.AlignCenter if c_i == 0 else (Qt.AlignLeft | Qt.AlignVCenter if c_i == 1 else Qt.AlignRight | Qt.AlignVCenter))
                self.table_tms.setItem(r_i, c_i, item)

        # 3. Baru & Ubah Table
        self.table_baru.setRowCount(len(core.DEFAULT_KECAMATAN))
        for r_i, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            b_row = ext['baru'].get(kec, [0]*6)
            vals = [str(r_i + 1), kec] + [f"{x:,}" for x in b_row]
            for c_i, v in enumerate(vals):
                item = QTableWidgetItem(v)
                item.setTextAlignment(Qt.AlignCenter if c_i == 0 else (Qt.AlignLeft | Qt.AlignVCenter if c_i == 1 else Qt.AlignRight | Qt.AlignVCenter))
                self.table_baru.setItem(r_i, c_i, item)

        # 4. Disabilitas Table
        self.table_dis.setRowCount(len(core.DEFAULT_KECAMATAN))
        for r_i, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            d_row = ext['disabilitas'].get(kec, [0]*6)
            vals = [str(r_i + 1), kec] + [f"{x:,}" for x in d_row] + [f"{sum(d_row):,}"]
            for c_i, v in enumerate(vals):
                item = QTableWidgetItem(v)
                item.setTextAlignment(Qt.AlignCenter if c_i == 0 else (Qt.AlignLeft | Qt.AlignVCenter if c_i == 1 else Qt.AlignRight | Qt.AlignVCenter))
                self.table_dis.setItem(r_i, c_i, item)

    def on_dashboard_param_changed(self):
        self.render_dashboard_charts()

    def render_dashboard_charts(self):
        """Merender grafik Matplotlib pada backend FigureCanvasQTAgg berdasarkan slicer dan sudut pandang."""
        if not self.summary_stats or not self.summary_stats.get('per_kec'):
            return

        for ax in self.axes.flat:
            ax.clear()

        view_idx = self.combo_view.currentIndex()
        sel_kec = self.combo_slicer.currentText()
        is_kab = (sel_kec == "SEMUA KECAMATAN (KABUPATEN)")

        pk = self.summary_stats['per_kec']

        if view_idx == 4:
            # === SUDUT PANDANG 5: VOLATILITAS & KUADRAN DINAMIKA ===
            # Menggunakan engine volatilitas core
            dummy_obj = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            dummy_obj.summary_stats = self.summary_stats
            dummy_obj.timeline_datasets = []
            vol_data = dummy_obj.calculate_volatility_dataset()

            sorted_vol = sorted(vol_data.items(), key=lambda x: x[1]['churn_rate'], reverse=True)

            ax1 = self.axes[0, 0]
            k_names = [k for k, _ in sorted_vol]
            c_rates = [d['churn_rate'] for _, d in sorted_vol]
            colors = [d['color'] for _, d in sorted_vol]

            bars = ax1.barh(k_names[::-1], c_rates[::-1], color=colors[::-1], height=0.65, edgecolor='#475569', linewidth=0.5)
            ax1.set_title("Peringkat Laju Volatilitas Mutasi Pemilih (% Gross Churn)", fontsize=9, fontweight='bold', color='#0F2C59')
            ax1.set_xlabel("% Perputaran Pemilih terhadap Total Aktif", fontsize=8)
            ax1.tick_params(axis='both', labelsize=7.5)
            ax1.grid(True, linestyle='--', alpha=0.4, axis='x')

            # Scatter 4-Kuadran
            ax2 = self.axes[0, 1]
            net_gs = [d['net_growth_pct'] for _, d in sorted_vol]
            median_churn = sorted(c_rates)[len(c_rates)//2]

            ax2.axvline(0, color='#64748B', linestyle='--', linewidth=1)
            ax2.axhline(median_churn, color='#64748B', linestyle='--', linewidth=1)

            for k, d in sorted_vol:
                ax2.scatter(d['net_growth_pct'], d['churn_rate'], color=d['color'], s=60, edgecolors='black', linewidth=0.5, zorder=4)
                ax2.annotate(k, (d['net_growth_pct'], d['churn_rate']), fontsize=7, xytext=(4, 2), textcoords='offset points')

            ax2.set_title(f"Matriks Tipologi Dinamika Pemilih (Median: {median_churn:.2f}%)", fontsize=9, fontweight='bold', color='#0F2C59')
            ax2.set_xlabel("Pertumbuhan Bersih (% Net Growth)", fontsize=8)
            ax2.set_ylabel("Laju Volatilitas (% Churn)", fontsize=8)
            ax2.tick_params(axis='both', labelsize=7.5)
            ax2.grid(True, linestyle='--', alpha=0.3)

            # Ax3: Beban Aktivitas Mutasi
            ax3 = self.axes[1, 0]
            baru_v = [d['baru'] for _, d in sorted_vol]
            tms_v = [d['tms'] for _, d in sorted_vol]
            x_pos = np.arange(len(k_names))
            w_bar = 0.4
            ax3.bar(x_pos - w_bar/2, baru_v, width=w_bar, label='Baru', color='#107C41')
            ax3.bar(x_pos + w_bar/2, tms_v, width=w_bar, label='TMS', color='#C62828')
            ax3.set_xticks(x_pos)
            ax3.set_xticklabels(k_names, rotation=35, ha='right', fontsize=7)
            ax3.set_title("Komposisi Mutasi Masuk (Baru) vs Keluar (TMS)", fontsize=9, fontweight='bold', color='#0F2C59')
            ax3.legend(fontsize=7.5)
            ax3.grid(True, linestyle='--', alpha=0.3, axis='y')

            # Ax4: Summary Box
            ax4 = self.axes[1, 1]
            ax4.axis('off')
            top1_k, top1_d = sorted_vol[0]
            summary_txt = f"""RINGKASAN VOLATILITAS MUTASI:
• Wilayah Paling Dinamis : Kec. {top1_k} ({top1_d['churn_rate']:.2f}%)
• Median Volatilitas    : {median_churn:.2f}%
• Kuadran 1 (Ekspansif) : Pemilih Baru Tinggi (Prioritas Uji Petik Baru)
• Kuadran 2 (Pembersihan): TMS Tinggi Menyusut (Audit Bukti Kematian)
• Kuadran 3 (Erosi)     : Depopulasi Lambat
• Kuadran 4 (Konsolidasi): Pertumbuhan Stabil Terkendali"""
            ax4.text(0.05, 0.5, summary_txt, fontsize=8.5, va='center', family='monospace',
                     bbox=dict(boxstyle='round,pad=0.8', facecolor='#F8FAFC', edgecolor='#CBD5E1'))

        else:
            # === DEFAULT VIEW 1: AUDIT REKONSILIASI & MUTASI ===
            ax1 = self.axes[0, 0]
            kecs = [k for k, _ in core.DEFAULT_KECAMATAN]
            kpu_v = [pk[k]['total_kpu'] for k in kecs]
            ba_v = [pk[k]['c3'] - pk[k]['tms_sum'] + pk[k]['total_baru'] for k in kecs]

            x = np.arange(len(kecs))
            w = 0.38
            ax1.bar(x - w/2, ba_v, width=w, label='BA Form A', color='#0F2C59')
            ax1.bar(x + w/2, kpu_v, width=w, label='Sidalih KPU', color='#107C41')
            ax1.set_xticks(x)
            ax1.set_xticklabels(kecs, rotation=35, ha='right', fontsize=7)
            ax1.set_title("Perbandingan Rekonsiliasi BA vs Sidalih", fontsize=9, fontweight='bold', color='#0F2C59')
            ax1.legend(fontsize=7.5)
            ax1.grid(True, linestyle='--', alpha=0.3, axis='y')

            ax2 = self.axes[0, 1]
            tot_lk = self.summary_stats['tot_lk']
            tot_pr = self.summary_stats['tot_pr']
            ax2.pie([tot_lk, tot_pr], labels=['Laki-laki', 'Perempuan'], autopct='%1.1f%%',
                    colors=['#1F497D', '#E91E63'], startangle=90, textprops={'fontsize': 8})
            ax2.set_title("Proporsi Gender Pemilih Kabupaten", fontsize=9, fontweight='bold', color='#0F2C59')

            ax3 = self.axes[1, 0]
            diffs = [pk[k]['diff'] for k in kecs]
            diff_cols = ['#C62828' if d != 0 else '#107C41' for d in diffs]
            x_k = np.arange(len(kecs))
            ax3.bar(x_k, diffs, color=diff_cols)
            ax3.set_xticks(x_k)
            ax3.set_xticklabels(kecs, rotation=35, ha='right', fontsize=7)
            ax3.axhline(0, color='black', linewidth=0.8)
            ax3.set_title("Sebaran Selisih Pemilih per Kecamatan", fontsize=9, fontweight='bold', color='#0F2C59')
            ax3.grid(True, linestyle='--', alpha=0.3, axis='y')

            ax4 = self.axes[1, 1]
            tot_men = self.summary_stats['tot_meninggal']
            tot_gan = self.summary_stats['tot_ganda']
            tot_pin = self.summary_stats['tot_pindah']
            tot_lain = max(0, self.summary_stats['tot_tms'] - (tot_men + tot_gan + tot_pin))
            ax4.bar(['Meninggal', 'Pindah', 'Ganda', 'Lainnya'], [tot_men, tot_pin, tot_gan, tot_lain],
                    color=['#C62828', '#ED6C02', '#F57C00', '#757575'])
            ax4.set_title("Kategori Utama Pemilih TMS", fontsize=9, fontweight='bold', color='#0F2C59')
            ax4.tick_params(axis='both', labelsize=7.5)
            ax4.grid(True, linestyle='--', alpha=0.3, axis='y')

        self.fig.tight_layout()
        self.canvas_dash.draw()

    def render_narasi_saran(self):
        """Menghasilkan narasi saran perbaikan."""
        tot_diff = self.summary_stats.get('tot_diff', 0)
        tot_hasil = self.summary_stats.get('tot_hasil', 0)
        tot_kpu = self.summary_stats.get('tot_kpu', 0)
        discrepancies = self.summary_stats.get('discrepancies', [])

        lines = [
            "=" * 90,
            "      SARAN PERBAIKAN & REKOMENDASI PENGAWASAN BAWASLU KABUPATEN TOJO UNA-UNA",
            "=" * 90,
            f"Waktu Penarikan Data : {core.format_tanggal_indonesia(include_time=True)}",
            f"Konteks Pengawasan   : {self.combo_mode_tahapan.currentText()}",
            "-" * 90
        ]

        if tot_diff == 0:
            lines.append("1. KESIMPULAN REKONSILIASI: [STATUS SINKRON / KLOP 100%]")
            lines.append("   Seluruh angka pergerakan pemilih pada Sidalih KPU telah memenuhi prinsip pembukuan")
            lines.append("   dan matematika pemutakhiran data secara akurat dan akuntabel.")
        else:
            lines.append(f"1. TEMUAN KETIDAKSESUAIAN (SELISIH {tot_diff:+d} PEMILIH):")
            lines.append(f"   Ditemukan selisih sebanyak {abs(tot_diff)} pemilih antara hasil pembukuan Berita Acara ({tot_hasil:,})")
            lines.append(f"   dengan angka pemilih aktif yang ditampilkan pada sistem Sidalih KPU ({tot_kpu:,}).\n")
            lines.append("   Rincian sebaran kecamatan:")
            for kec, diff, c3, kpu, tms, baru in discrepancies:
                lines.append(f"   - Kecamatan {kec:<18}: BA Seharusnya {c3-tms+baru:,} | Tercatat KPU {kpu:,} | Selisih {diff:+d}")

            lines.append("\n2. SARAN PERBAIKAN KEPADA KPU KABUPATEN TOJO UNA-UNA:")
            lines.append("   a. Melakukan audit by name by address terhadap pemilih yang menjadi selisih di atas.")
            lines.append("   b. Memberikan penjelasan tertulis mengenai status data tersebut dalam Berita Acara Pleno.")
            lines.append("   c. Memastikan data telah disinkronkan sebelum penetapan resmi.")

        self.txt_narasi.setPlainText("\n".join(lines))

    def render_laporan_eksekutif(self):
        """Merender teks Laporan Analisis Eksekutif."""
        if not self.summary_stats:
            return

        dummy_obj = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
        dummy_obj.summary_stats = self.summary_stats
        dummy_obj.timeline_datasets = []

        class DummyEntry:
            def __init__(self, txt): self.txt = txt
            def get(self): return self.txt

        dummy_obj.periode_entry = DummyEntry(self.txt_periode.text().strip())

        class DummyCombo:
            def __init__(self, txt): self.txt = txt
            def get(self): return self.txt

        dummy_obj.combo_mode_tahapan = DummyCombo(self.combo_mode_tahapan.currentText())

        class DummyTxt:
            def __init__(self): self.t = ""
            def delete(self, *a): self.t = ""
            def insert(self, _, text): self.t = text

        dummy_obj.txt_laporan = DummyTxt()
        dummy_obj.generate_laporan_eksekutif()

        self.txt_laporan.setPlainText(dummy_obj.txt_laporan.t)

    # --------------------------------------------------------------------------
    # ACTION SLOTS (EXPORTS & CLIPBOARD)
    # --------------------------------------------------------------------------
    def copy_narasi_action(self):
        txt = self.txt_narasi.toPlainText()
        if txt:
            QApplication.clipboard().setText(txt)
            QMessageBox.information(self, "Sukses", "Narasi saran perbaikan berhasil disalin ke Clipboard!")

    def copy_laporan_action(self):
        txt = self.txt_laporan.toPlainText()
        if txt:
            QApplication.clipboard().setText(txt)
            QMessageBox.information(self, "Sukses", "Teks Laporan Eksekutif berhasil disalin ke Clipboard!")

    def export_dashboard_png(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Gambar Dashboard", "Dashboard_Analisis_PDPB.png", "PNG Image (*.png)")
        if fn:
            self.fig.savefig(fn, dpi=300, bbox_inches='tight')
            QMessageBox.information(self, "Sukses", f"Gambar dashboard berhasil disimpan:\n{fn}")

    def export_pdf_action(self):
        if not self.summary_stats:
            return
        p_txt = self.txt_periode.text().strip().replace(' ', '_').replace('(', '').replace(')', '')
        fn, _ = QFileDialog.getSaveFileName(
            self, "Simpan Laporan Eksekutif PDF", f"Laporan_Analisis_Eksekutif_PDPB_{p_txt}.pdf", "Dokumen PDF (*.pdf)"
        )
        if not fn:
            return

        temp_dir = tempfile.mkdtemp()
        try:
            dummy_obj = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            dummy_obj.summary_stats = self.summary_stats
            dummy_obj.timeline_datasets = []
            dummy_obj.combo_mode_tahapan = self.combo_mode_tahapan

            class DummyEntry:
                def __init__(self, txt): self.txt = txt
                def get(self): return self.txt
            dummy_obj.periode_entry = DummyEntry(self.txt_periode.text().strip())

            chart_paths, proj_metrics = dummy_obj.generate_report_diagrams(temp_dir)
            dummy_obj._build_reportlab_pdf(fn, chart_paths, proj_metrics, self.txt_periode.text().strip())

            reply = QMessageBox.question(
                self, "Sukses",
                f"Laporan PDF Eksekutif berhasil diekspor!\n{fn}\n\nApakah Anda ingin membuka berkas sekarang?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                os.startfile(fn)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal mengekspor PDF:\n{e}")
        finally:
            try:
                import shutil
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception:
                pass

    def export_docx_action(self):
        if not self.summary_stats:
            return
        p_txt = self.txt_periode.text().strip().replace(' ', '_').replace('(', '').replace(')', '')
        fn, _ = QFileDialog.getSaveFileName(
            self, "Simpan Laporan Eksekutif Word (.docx)", f"Laporan_Analisis_Eksekutif_PDPB_{p_txt}.docx", "Dokumen Word (*.docx)"
        )
        if not fn:
            return

        temp_dir = tempfile.mkdtemp()
        try:
            dummy_obj = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            dummy_obj.summary_stats = self.summary_stats
            dummy_obj.timeline_datasets = []
            dummy_obj.combo_mode_tahapan = self.combo_mode_tahapan

            class DummyEntry:
                def __init__(self, txt): self.txt = txt
                def get(self): return self.txt
            dummy_obj.periode_entry = DummyEntry(self.txt_periode.text().strip())

            chart_paths, proj_metrics = dummy_obj.generate_report_diagrams(temp_dir)
            dummy_obj._build_python_docx(fn, chart_paths, proj_metrics, self.txt_periode.text().strip())

            reply = QMessageBox.question(
                self, "Sukses",
                f"Laporan Word (.docx) berhasil diekspor!\n{fn}\n\nApakah Anda ingin membuka berkas sekarang?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                os.startfile(fn)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal mengekspor Word:\n{e}")
        finally:
            try:
                import shutil
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception:
                pass

    def export_excel_action(self):
        if not self.extracted_data:
            return
        p_txt = self.txt_periode.text().strip().replace(' ', '_').replace('(', '').replace(')', '')
        fn, _ = QFileDialog.getSaveFileName(
            self, "Simpan Rekapitulasi Lengkap Excel", f"Form_A.DPB3_Lengkap_{p_txt}.xlsx", "Excel Workbook (*.xlsx)"
        )
        if not fn:
            return

        try:
            dummy_obj = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            dummy_obj.summary_stats = self.summary_stats
            dummy_obj.extracted_data = self.extracted_data
            dummy_obj.pemilih_awal_dict = self.pemilih_awal_dict
            dummy_obj.current_file = self.current_file

            class DummyEntry:
                def __init__(self, txt): self.txt = txt
                def get(self): return self.txt
            dummy_obj.periode_entry = DummyEntry(self.txt_periode.text().strip())

            class DummyCheck:
                def get(self): return False
            dummy_obj.auto_open_var = DummyCheck()

            class DummyLbl:
                def config(self, *a, **kw): pass
            dummy_obj.status_lbl = DummyLbl()

            # Jalankan export_to_excel dengan path terpilih
            # Kita monkey-patch askfilename agar langsung mengembalikan fn
            orig_ask = core.filedialog.asksaveasfilename
            core.filedialog.asksaveasfilename = lambda **kw: fn
            try:
                dummy_obj.export_to_excel()
            finally:
                core.filedialog.asksaveasfilename = orig_ask

            reply = QMessageBox.question(
                self, "Sukses",
                f"File Excel Lengkap berhasil diekspor!\n{fn}\n\nBuka berkas sekarang?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                os.startfile(fn)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal mengekspor Excel:\n{e}")


# ==============================================================================
# MAIN APPLICATION LAUNCHER
# ==============================================================================
def main():
    # High-DPI Scaling Policy
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setStyleSheet(MODERN_QSS)

    window = MainWindowPDPB()
    window.show()

    sys.exit(app.exec())


if __name__ == '__main__':
    main()
