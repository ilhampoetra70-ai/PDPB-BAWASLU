# -*- coding: utf-8 -*-
"""
Aplikasi Rekapitulasi & Analisis Pengawasan PDPB Bawaslu Kabupaten Tojo Una-Una
Modern Apple HIG Edition — PySide6 (Qt 6.11+)

Arsitektur berlapis: UI/UX modern (Apple HIG) + core engine kalkulasi, rekonsiliasi,
volatilitas, dan ekspor resmi dari Aplikasi_Rekap_PDPB_Bawaslu.py
"""

import sys
import os
import tempfile
import json
from datetime import datetime

# PySide6
from PySide6.QtCore import Qt, QSize, QThread, Signal, QTimer
from PySide6.QtGui import QFont, QIcon, QColor, QPalette, QFontMetrics
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QTabWidget, QLabel, QPushButton, QComboBox, QLineEdit, QTextEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame, QSplitter,
    QFileDialog, QMessageBox, QGraphicsDropShadowEffect, QScrollArea,
    QDialog, QSizePolicy, QSpacerItem, QStackedWidget
)

# Matplotlib Qt Backend
import matplotlib
matplotlib.use('QtAgg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
import numpy as np

# Core Engine — parser, export, math
import Aplikasi_Rekap_PDPB_Bawaslu as core


# ==============================================================================
# MATPLOTLIB APPLE STYLE CONFIG
# ==============================================================================
def configure_matplotlib_apple_style():
    """Konfigurasi tema Matplotlib agar selaras dengan Apple minimal aesthetic."""
    plt.rcParams.update({
        'font.family':      ['Segoe UI', 'Arial', 'DejaVu Sans'],
        'font.size':        9,
        'axes.facecolor':   '#FFFFFF',
        'figure.facecolor': '#F5F5F7',
        'axes.edgecolor':   '#D1D1D6',
        'axes.linewidth':   0.7,
        'axes.grid':        True,
        'grid.color':       '#F2F2F7',
        'grid.linewidth':   0.7,
        'grid.alpha':       1.0,
        'xtick.color':      '#6E6E73',
        'ytick.color':      '#6E6E73',
        'xtick.labelsize':  7.5,
        'ytick.labelsize':  7.5,
        'text.color':       '#1D1D1F',
        'axes.titlecolor':  '#1D1D1F',
        'axes.titlesize':   10,
        'axes.titleweight': 'semibold',
        'axes.titlepad':    8,
        'axes.labelcolor':  '#6E6E73',
        'axes.labelsize':   8.5,
        'legend.frameon':   True,
        'legend.framealpha': 0.92,
        'legend.edgecolor': '#E5E5EA',
        'legend.fontsize':  8,
        'figure.dpi':       100,
        'patch.linewidth':  0.5,
    })


# ==============================================================================
# APPLE HIG QSS STYLESHEET
# ==============================================================================
APPLE_QSS = """
/* === BASE === */
QMainWindow { background-color: #F5F5F7; color: #1D1D1F; }
QDialog     { background-color: #F5F5F7; color: #1D1D1F; }
QWidget     {
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
    color: #1D1D1F;
    background-color: transparent;
}

/* === HEADER === */
#headerFrame {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #0F2C59, stop:1 #1F497D);
    border: none;
}
#headerTitle    { color: #FFFFFF; font-size: 14px; font-weight: bold; letter-spacing: 0.2px; background: transparent; }
#headerSubtitle { color: rgba(255,255,255,0.60); font-size: 10px; background: transparent; }
#headerVersion  { color: rgba(255,255,255,0.45); font-size: 10px; background: transparent; }

/* === TOP BAR === */
#topBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #D1D1D6;
}

/* === KPI CARDS === */
#kpiCard {
    background-color: #FFFFFF;
    border: 1px solid #E5E5EA;
    border-radius: 12px;
}
#kpiCardTitle { font-size: 10px; font-weight: 600; color: #6E6E73; letter-spacing: 0.4px; background: transparent; text-transform: uppercase; }
#kpiCardValue { font-size: 24px; font-weight: 700; background: transparent; }
#kpiCardSub   { font-size: 10px; color: #8E8E93; background: transparent; }

/* === KPI AREA BG === */
#kpiArea { background-color: #F5F5F7; }

/* === BUTTONS === */
QPushButton {
    background-color: rgba(0,0,0,0.055);
    border: none;
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 500;
    color: #1D1D1F;
    font-size: 12px;
}
QPushButton:hover   { background-color: rgba(0,0,0,0.09); }
QPushButton:pressed { background-color: rgba(0,0,0,0.13); }

QPushButton#btnPrimary { background-color: #0F2C59; color: #FFFFFF; }
QPushButton#btnPrimary:hover { background-color: #1F497D; }
QPushButton#btnPrimary:pressed { background-color: #0A1F3E; }

QPushButton#btnSuccess { background-color: #34C759; color: #FFFFFF; }
QPushButton#btnSuccess:hover { background-color: #2DB54E; }

QPushButton#btnExport { background-color: #1F497D; color: #FFFFFF; }
QPushButton#btnExport:hover { background-color: #2563A8; }

QPushButton#btnDanger { background-color: #FF3B30; color: #FFFFFF; }
QPushButton#btnDanger:hover { background-color: #E0352A; }

QPushButton#btnFlat {
    background-color: transparent;
    border: 1px solid #D1D1D6;
    color: #1D1D1F;
}
QPushButton#btnFlat:hover { background-color: rgba(0,0,0,0.05); }

/* === INPUTS === */
QLineEdit {
    background-color: #FFFFFF;
    border: 1px solid #D1D1D6;
    border-radius: 8px;
    padding: 6px 12px;
    color: #1D1D1F;
    selection-background-color: #0F2C59;
    selection-color: #FFFFFF;
}
QLineEdit:focus { border: 1.5px solid #0F2C59; }
QLineEdit[readOnly="true"] { background-color: #F5F5F7; color: #6E6E73; }

/* === COMBOBOX === */
QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #D1D1D6;
    border-radius: 8px;
    padding: 6px 12px;
    color: #1D1D1F;
    min-height: 22px;
}
QComboBox:focus { border: 1.5px solid #0F2C59; }
QComboBox::drop-down { border: none; width: 18px; }
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #D1D1D6;
    border-radius: 8px;
    selection-background-color: #EEF2FF;
    selection-color: #1D1D1F;
    padding: 2px;
}

/* === TABS — Pill/Segment style === */
QTabWidget::pane {
    border: none;
    background-color: #FFFFFF;
    border-radius: 12px;
    margin-top: -1px;
}
QTabBar {
    background: transparent;
    qproperty-drawBase: 0;
}
QTabBar::tab {
    background-color: transparent;
    border: none;
    border-radius: 6px;
    padding: 5px 16px;
    margin: 3px 2px;
    font-size: 12px;
    font-weight: 500;
    color: #6E6E73;
    min-width: 60px;
}
QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #1D1D1F;
    font-weight: 600;
    border: 1px solid #E5E5EA;
}
QTabBar::tab:hover:!selected {
    background-color: rgba(0,0,0,0.045);
    color: #1D1D1F;
}

/* === TABLES — Borderless Apple Style === */
QTableWidget {
    background-color: #FFFFFF;
    border: none;
    border-radius: 10px;
    gridline-color: #F2F2F7;
    selection-background-color: #EEF2FF;
    selection-color: #1D1D1F;
    alternate-background-color: #FAFAFA;
    font-size: 12px;
}
QTableWidget::item { padding: 4px 10px; border: none; }
QHeaderView::section {
    background-color: #FFFFFF;
    color: #6E6E73;
    font-weight: 600;
    font-size: 11px;
    letter-spacing: 0.3px;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #D1D1D6;
}
QTableWidget QTableCornerButton::section { background-color: #FFFFFF; border: none; border-bottom: 1px solid #D1D1D6; }

/* === SCROLLBARS === */
QScrollBar:vertical { border: none; background: transparent; width: 8px; margin: 4px 2px; }
QScrollBar::handle:vertical { background: #C7C7CC; border-radius: 4px; min-height: 20px; }
QScrollBar::handle:vertical:hover { background: #AEAEB2; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { border: none; background: transparent; height: 8px; margin: 2px 4px; }
QScrollBar::handle:horizontal { background: #C7C7CC; border-radius: 4px; min-width: 20px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* === TEXT EDIT === */
QTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #E5E5EA;
    border-radius: 10px;
    padding: 14px;
    font-family: 'Cascadia Code', 'SF Mono', Consolas, monospace;
    font-size: 11.5px;
    line-height: 1.5;
    color: #1D1D1F;
}

/* === STATUSBAR === */
QStatusBar {
    background-color: #F5F5F7;
    border-top: 1px solid #D1D1D6;
    color: #6E6E73;
    font-size: 11px;
    padding: 3px 16px;
}

/* === DROP ZONE === */
#dropZone {
    background-color: #FAFAFA;
    border: 2px dashed #C7C7CC;
    border-radius: 12px;
}
#dropZone:hover { border-color: #0F2C59; background-color: #EEF2FF; }

/* === SECTION WRAPPER === */
#sectionWrapper { background-color: #F5F5F7; }
#contentCard {
    background-color: #FFFFFF;
    border: 1px solid #E5E5EA;
    border-radius: 12px;
}

/* === BADGE === */
#badgeSuccess { background-color: #34C759; color: #FFFFFF; border-radius: 10px; font-size: 11px; font-weight: 700; padding: 4px 12px; }
#badgeDanger  { background-color: #FF3B30; color: #FFFFFF; border-radius: 10px; font-size: 11px; font-weight: 700; padding: 4px 12px; }
#badgeNeutral { background-color: #8E8E93; color: #FFFFFF; border-radius: 10px; font-size: 11px; font-weight: 700; padding: 4px 12px; }
"""


# ==============================================================================
# COMPONENT: APPLE KPI CARD
# ==============================================================================
class ModernKPICardQt(QFrame):
    """Kartu metrik KPI Apple-style: clean, borderless accent, large number."""

    def __init__(self, title, value="—", subtitle="", dot_color="#0F2C59", parent=None):
        super().__init__(parent)
        self.setObjectName("kpiCard")
        self.setFixedHeight(88)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(14)
        shadow.setColor(QColor(0, 0, 0, 16))
        shadow.setOffset(0, 2)
        self.setGraphicsEffect(shadow)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 8)
        lay.setSpacing(0)

        # Title row: colored dot + label
        row = QHBoxLayout()
        row.setSpacing(5)
        row.setContentsMargins(0, 0, 0, 0)
        dot = QLabel("●")
        dot.setStyleSheet(f"color: {dot_color}; font-size: 7px; background: transparent;")
        dot.setFixedWidth(10)
        self._lbl_title = QLabel(title.upper())
        self._lbl_title.setObjectName("kpiCardTitle")
        row.addWidget(dot)
        row.addWidget(self._lbl_title)
        row.addStretch()
        lay.addLayout(row)

        lay.addSpacing(2)

        self.lbl_value = QLabel(value)
        self.lbl_value.setObjectName("kpiCardValue")
        self.lbl_value.setStyleSheet(f"font-size: 22px; font-weight: 700; color: {dot_color}; background: transparent;")
        lay.addWidget(self.lbl_value)

        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setObjectName("kpiCardSub")
        lay.addWidget(self.lbl_sub)

    def update_metrics(self, value, subtitle=None):
        self.lbl_value.setText(str(value))
        if subtitle is not None:
            self.lbl_sub.setText(str(subtitle))


# ==============================================================================
# COMPONENT: VOLATILITY GUIDANCE DIALOG
# ==============================================================================
class VolatilityGuidanceDialog(QDialog):
    """Dialog modal — panduan instrumen volatilitas, formula, kuadran, dan dasar hukum."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Panduan Instrumen Volatilitas & Tipologi Kerawanan — Bawaslu Tona")
        self.resize(820, 600)
        self.setStyleSheet(APPLE_QSS)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        hdr = QFrame()
        hdr.setObjectName("headerFrame")
        hdr.setFixedHeight(56)
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(20, 0, 20, 0)
        lbl1 = QLabel("PANDUAN INSTRUMEN INDEKS VOLATILITAS PEMILIH")
        lbl1.setObjectName("headerTitle")
        lbl2 = QLabel("Bawaslu Kabupaten Tojo Una-Una")
        lbl2.setObjectName("headerSubtitle")
        vl = QVBoxLayout()
        vl.setSpacing(1)
        vl.addWidget(lbl1)
        vl.addWidget(lbl2)
        hl.addLayout(vl)
        root.addWidget(hdr)

        body = QWidget()
        body.setStyleSheet("background: #F5F5F7;")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(20, 16, 20, 16)
        bl.setSpacing(12)

        txt = QTextEdit()
        txt.setReadOnly(True)
        txt.setFont(QFont("Cascadia Code", 10))
        txt.setPlainText("""1. LATAR BELAKANG & URGENSI INSTRUMEN VOLATILITAS
────────────────────────────────────────────────────────────────────
Indikator konvensional 'Pertumbuhan Bersih' (Net Growth = Baru - TMS) sering kali
menyamarkan dinamika nyata di lapangan. Contoh: Kecamatan dengan +400 pemilih baru
dan -398 TMS memiliki pertumbuhan bersih hanya +2 (tampak stagnan). Namun terjadi
perputaran kotor (Gross Churn) sebesar 798 mutasi — membawa kerawanan data ganda,
pemilih di bawah umur, atau pencoretan hak pilih yang tidak sah.

Instrumen Indeks Volatilitas (Gross Churn Rate) digunakan Bawaslu untuk mendeteksi
'gejolak kependudukan terselubung' yang wajib diprioritaskan dalam uji petik faktual.

2. FORMULA MATEMATIS
────────────────────────────────────────────────────────────────────
A. Tingkat Volatilitas Mutasi (Gross Churn Rate %)
   Rumus  = [(Pemilih Baru + Pemilih TMS) / Total Pemilih Aktif] × 100%
   Fungsi = Mengukur intensitas perputaran kotor pemilih.

B. Indeks Aktivitas Pemutakhiran (%)
   Rumus  = [(Pemilih Baru + TMS + Ubah Data) / Total Pemilih Aktif] × 100%
   Fungsi = Mengukur beban kerja administratif KPU/PPK/PPS.

C. Rasio Mutasi (Turnover Inflow/Outflow)
   Rumus  = Pemilih Baru / Pemilih TMS
   Fungsi = > 1.0 → ekspansif (arus masuk ≥ keluar); < 1.0 → menyusut.

3. MATRIKS 4-KUADRAN & VERDICT PENGAWASAN
────────────────────────────────────────────────────────────────────
Sumbu X = Pertumbuhan Bersih (%)   |   Sumbu Y = Laju Volatilitas (%) vs. Median

Q1 — EKSPANSIF DINAMIS  (Volatilitas Tinggi, Pertumbuhan Positif)
     Kerawanan : Pemilih ganda, pemilih belum cukup umur, reaktivasi anomali.
     Verdict   : Uji petik faktual door-to-door verifikasi KTP-el / KK pemilih baru.

Q2 — PEMBERSIHAN AGRESIF  (Volatilitas Tinggi, Pertumbuhan Negatif)
     Kerawanan : Risiko hilangnya hak pilih (disenfranchisement) tanpa bukti autentik.
     Verdict   : Audit investigatif BA dan dokumen pendukung TMS meninggal/pindah.

Q3 — EROSI PASIF  (Volatilitas Rendah, Pertumbuhan Negatif)
     Kerawanan : Depopulasi, urbanisasi musiman, kematian tidak terlaporkan.
     Verdict   : Monitoring + koordinasi aparat desa/kelurahan.

Q4 — KONSOLIDASI STABIL  (Volatilitas Rendah, Pertumbuhan Positif)
     Kerawanan : Rendah / minim potensi sengketa.
     Verdict   : Pengawasan berkala sesuai jadwal tahapan standar.

4. DASAR HUKUM REGULASI
────────────────────────────────────────────────────────────────────
1. UU No. 7 Tahun 2017 jo. UU No. 7 Tahun 2023 tentang Pemilihan Umum
   - Pasal 101 huruf a angka 1: Tugas Bawaslu Kab/Kota mengawasi pemutakhiran data.
   - Pasal 103 huruf b: Wewenang menyampaikan saran perbaikan kepada KPU.

2. PKPU No. 1 Tahun 2025 — Pemutakhiran Data Pemilih Berkelanjutan
   - Kewajiban pemutakhiran berkala dan pemeliharaan Sidalih secara akuntabel.

3. Perbawaslu No. 1 Tahun 2025 — Pengawasan Pemutakhiran Data Pemilih Berkelanjutan
   - Dasar uji petik, analisis komparasi, dan penerbitan rekomendasi tertulis.
""")
        bl.addWidget(txt, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton("Tutup")
        btn_close.setObjectName("btnPrimary")
        btn_close.setFixedWidth(100)
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        bl.addLayout(btn_row)

        root.addWidget(body, 1)


# ==============================================================================
# COMPONENT: BASELINE EDITOR DIALOG
# ==============================================================================
class BaselineEditorDialog(QDialog):
    """Dialog modal untuk mengedit angka Pemilih Awal (TW2 / C3) per kecamatan."""

    def __init__(self, baseline_dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pengaturan Pemilih Awal (Baseline TW Sebelumnya)")
        self.resize(500, 540)
        self.setStyleSheet(APPLE_QSS)
        self.baseline_dict = dict(baseline_dict)
        self.updated_dict   = dict(baseline_dict)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        lbl = QLabel("<b>Sesuaikan Angka Pemilih Awal (Kolom C3 Form A.DPB3):</b><br/>"
                     "<span style='color:#6E6E73; font-size:12px;'>Berpedoman pada BA Rekapitulasi TW II 2026 (Total: 126.323 pemilih).</span>")
        lbl.setWordWrap(True)
        root.addWidget(lbl)

        self.table = QTableWidget(len(core.DEFAULT_KECAMATAN), 3)
        self.table.setHorizontalHeaderLabels(["No", "Kecamatan", "Pemilih Awal (C3)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)

        for i, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            it_no  = QTableWidgetItem(str(i + 1))
            it_no.setFlags(it_no.flags() & ~Qt.ItemIsEditable)
            it_no.setTextAlignment(Qt.AlignCenter)

            it_kec = QTableWidgetItem(kec)
            it_kec.setFlags(it_kec.flags() & ~Qt.ItemIsEditable)

            it_val = QTableWidgetItem(str(self.baseline_dict.get(kec, 0)))
            it_val.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            self.table.setItem(i, 0, it_no)
            self.table.setItem(i, 1, it_kec)
            self.table.setItem(i, 2, it_val)

        root.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        btn_reset = QPushButton("Reset ke Standar TW2")
        btn_reset.setObjectName("btnFlat")
        btn_reset.clicked.connect(self.reset_to_default)
        btn_row.addWidget(btn_reset)
        btn_row.addStretch()

        btn_cancel = QPushButton("Batal")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_save = QPushButton("Terapkan & Hitung Ulang")
        btn_save.setObjectName("btnPrimary")
        btn_save.clicked.connect(self.save_and_apply)
        btn_row.addWidget(btn_save)

        root.addLayout(btn_row)

    def reset_to_default(self):
        for i, (kec, def_val) in enumerate(core.DEFAULT_KECAMATAN):
            self.table.item(i, 2).setText(str(def_val))

    def save_and_apply(self):
        try:
            for i, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
                txt = self.table.item(i, 2).text().replace(',', '').strip()
                self.updated_dict[kec] = int(txt)
            self.accept()
        except ValueError:
            QMessageBox.warning(self, "Peringatan", "Harap masukkan angka bulat yang valid pada seluruh kecamatan!")


# ==============================================================================
# JENDELA UTAMA
# ==============================================================================
class MainWindowPDPB(QMainWindow):
    """Dashboard Pengawasan & Studio Analisis PDPB — Bawaslu Tojo Una-Una (PySide6 Apple Edition)."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDPB Bawaslu Tojo Una-Una — Dashboard & Studio Analisis")
        self.resize(1380, 880)
        self.setMinimumSize(1100, 720)

        # State
        self.current_file      = ""
        self.parsed_metadata   = {}
        self.extracted_data    = {}
        self.pemilih_awal_dict = {kec: val for kec, val in core.DEFAULT_KECAMATAN}
        self.summary_stats     = {}
        self.timeline_datasets = []

        # Baseline timeline entry
        base_item = core.synthesize_baseline_summary(self.pemilih_awal_dict, label="Baseline TW II (Juni 2026)")
        self.timeline_datasets.append(base_item)

        self.setAcceptDrops(True)
        self._init_ui()
        self.autoload_initial_file()

    # ──────────────────────────────────────────────────────────────────────────
    # UI CONSTRUCTION
    # ──────────────────────────────────────────────────────────────────────────
    def _init_ui(self):
        central = QWidget()
        central.setStyleSheet("background: #F5F5F7;")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())
        root.addWidget(self._build_top_bar())
        root.addWidget(self._build_kpi_area())

        # Tab area wrapper
        tab_wrap = QWidget()
        tab_wrap.setStyleSheet("background: #F5F5F7;")
        tw_lay = QVBoxLayout(tab_wrap)
        tw_lay.setContentsMargins(16, 8, 16, 14)
        tw_lay.setSpacing(0)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setStyleSheet("QTabWidget::pane { background: #FFFFFF; border-radius: 12px; border: 1px solid #E5E5EA; } ")
        tw_lay.addWidget(self.tabs, 1)
        root.addWidget(tab_wrap, 1)

        self._setup_tab_dashboard()
        self._setup_tab_forma()
        self._setup_tab_tms()
        self._setup_tab_baru_ubah()
        self._setup_tab_disabilitas()
        self._setup_tab_narasi()
        self._setup_tab_laporan()

        self.statusBar().showMessage("Siap — seret berkas Sidalih ke jendela ini atau klik Pilih Berkas.")

    def _build_header(self):
        hdr = QFrame()
        hdr.setObjectName("headerFrame")
        hdr.setFixedHeight(52)
        lay = QHBoxLayout(hdr)
        lay.setContentsMargins(20, 0, 20, 0)

        vlay = QVBoxLayout()
        vlay.setSpacing(1)
        t1 = QLabel("DASHBOARD PENGAWASAN & STUDIO ANALISIS PDPB (FORM A.DPB3)")
        t1.setObjectName("headerTitle")
        t2 = QLabel("Badan Pengawas Pemilihan Umum Kabupaten Tojo Una-Una  ·  Divisi Pencegahan, Parmas & Humas")
        t2.setObjectName("headerSubtitle")
        vlay.addWidget(t1)
        vlay.addWidget(t2)
        lay.addLayout(vlay)
        lay.addStretch()

        # Badge + version
        badge_col = QVBoxLayout()
        badge_col.setSpacing(2)
        badge_col.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self.lbl_audit_badge = QLabel("MENUNGGU BERKAS")
        self.lbl_audit_badge.setObjectName("badgeNeutral")
        self.lbl_audit_badge.setAlignment(Qt.AlignCenter)
        badge_col.addWidget(self.lbl_audit_badge)

        ver = QLabel("PySide6 Edition · 2026")
        ver.setObjectName("headerVersion")
        ver.setAlignment(Qt.AlignRight)
        badge_col.addWidget(ver)
        lay.addLayout(badge_col)

        return hdr

    def _build_top_bar(self):
        bar = QFrame()
        bar.setObjectName("topBar")
        bar.setFixedHeight(54)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.setSpacing(8)

        # File
        lbl_file = QLabel("Berkas:")
        lbl_file.setStyleSheet("font-weight: 600; font-size: 12px; color: #6E6E73;")
        lbl_file.setFixedWidth(44)
        lay.addWidget(lbl_file)

        self.txt_file = QLineEdit()
        self.txt_file.setReadOnly(True)
        self.txt_file.setPlaceholderText("Pilih atau seret berkas Sidalih (.mhtml) / Snapshot (.pdpb)…")
        self.txt_file.setFixedHeight(32)
        lay.addWidget(self.txt_file, 4)

        btn_browse = QPushButton("Pilih Berkas")
        btn_browse.setObjectName("btnPrimary")
        btn_browse.setFixedHeight(32)
        btn_browse.clicked.connect(self.browse_file)
        lay.addWidget(btn_browse)

        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setStyleSheet("color: #D1D1D6;")
        lay.addWidget(sep)

        # Periode
        lbl_per = QLabel("Periode:")
        lbl_per.setStyleSheet("font-weight: 600; font-size: 12px; color: #6E6E73;")
        lbl_per.setFixedWidth(52)
        lay.addWidget(lbl_per)

        self.txt_periode = QLineEdit("Triwulan III Tahun 2026 (Bulan September 2026)")
        self.txt_periode.setFixedHeight(32)
        lay.addWidget(self.txt_periode, 3)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.VLine)
        sep2.setStyleSheet("color: #D1D1D6;")
        lay.addWidget(sep2)

        # Action buttons
        btn_baseline = QPushButton("Pemilih Awal")
        btn_baseline.setFixedHeight(32)
        btn_baseline.clicked.connect(self.open_baseline_dialog)
        lay.addWidget(btn_baseline)

        btn_snap = QPushButton("Simpan Snapshot")
        btn_snap.setFixedHeight(32)
        btn_snap.clicked.connect(self.save_snapshot_action)
        lay.addWidget(btn_snap)

        btn_excel = QPushButton("Ekspor Excel")
        btn_excel.setObjectName("btnSuccess")
        btn_excel.setFixedHeight(32)
        btn_excel.clicked.connect(self.export_excel_action)
        lay.addWidget(btn_excel)

        return bar

    def _build_kpi_area(self):
        area = QWidget()
        area.setObjectName("kpiArea")
        area.setFixedHeight(108)
        lay = QHBoxLayout(area)
        lay.setContentsMargins(16, 10, 16, 10)
        lay.setSpacing(10)

        self.kpi_aktif = ModernKPICardQt("Total Pemilih Aktif",  "—", "Lk: — | Pr: — | — TPS",        "#0F2C59")
        self.kpi_baru  = ModernKPICardQt("Pemilih Baru",         "—", "Bersih: —",                     "#34C759")
        self.kpi_tms   = ModernKPICardQt("Pemilih TMS",          "—", "Meninggal: — | Pindah: —",      "#FF3B30")
        self.kpi_ubah  = ModernKPICardQt("Ubah Elemen Data",     "—", "Elemen Data Termutakhirkan",     "#FF9500")
        self.kpi_audit = ModernKPICardQt("Rekonsiliasi BA–KPU",  "—", "BA: — vs Sidalih: —",           "#1F497D")
        self.kpi_dis   = ModernKPICardQt("Pemilih Disabilitas",  "—", "Prevalensi: —",                 "#AF52DE")

        for card in [self.kpi_aktif, self.kpi_baru, self.kpi_tms,
                     self.kpi_ubah, self.kpi_audit, self.kpi_dis]:
            lay.addWidget(card)

        return area

    # ──────────────────────────────────────────────────────────────────────────
    # TABS
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_tab_dashboard(self):
        w = QWidget()
        w.setStyleSheet("background: #FFFFFF;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)

        # Toolbar (no visible box, just a flat row)
        tb = QWidget()
        tb.setStyleSheet("background: transparent;")
        tb_lay = QHBoxLayout(tb)
        tb_lay.setContentsMargins(0, 0, 0, 0)
        tb_lay.setSpacing(8)

        lbl_view = QLabel("Tampilan:")
        lbl_view.setStyleSheet("font-weight: 600; color: #6E6E73; font-size: 12px;")
        tb_lay.addWidget(lbl_view)

        self.combo_view = QComboBox()
        self.combo_view.addItems([
            "1 · Audit Selisih & Mutasi Pemilih",
            "2 · Distribusi Disabilitas & Kepadatan TPS",
            "3 · Pemutakhiran Data & Demografi",
            "4 · Tren Pertumbuhan & Proyeksi Prediktif",
            "5 · Peringkat Volatilitas & Dinamika Wilayah",
        ])
        self.combo_view.currentIndexChanged.connect(self._render_dashboard_charts)
        tb_lay.addWidget(self.combo_view, 3)

        lbl_kec = QLabel("Wilayah:")
        lbl_kec.setStyleSheet("font-weight: 600; color: #6E6E73; font-size: 12px;")
        tb_lay.addWidget(lbl_kec)

        self.combo_slicer = QComboBox()
        self.combo_slicer.addItem("Semua Kecamatan (Kabupaten)")
        for kec, _ in core.DEFAULT_KECAMATAN:
            self.combo_slicer.addItem(kec)
        self.combo_slicer.currentIndexChanged.connect(self._render_dashboard_charts)
        tb_lay.addWidget(self.combo_slicer, 2)

        tb_lay.addStretch()

        btn_guidance = QPushButton("Panduan Volatilitas")
        btn_guidance.setFixedHeight(30)
        btn_guidance.clicked.connect(self.show_volatility_guidance_dialog)
        tb_lay.addWidget(btn_guidance)

        btn_png = QPushButton("Simpan Gambar")
        btn_png.setObjectName("btnFlat")
        btn_png.setFixedHeight(30)
        btn_png.clicked.connect(self.export_dashboard_png)
        tb_lay.addWidget(btn_png)

        lay.addWidget(tb)

        # Matplotlib canvas
        self.fig, self.axes = plt.subplots(2, 2, figsize=(12, 6.5))
        self.fig.patch.set_facecolor('#FFFFFF')
        self.canvas_dash = FigureCanvas(self.fig)
        self.canvas_dash.setStyleSheet("background: #FFFFFF; border-radius: 8px;")
        lay.addWidget(self.canvas_dash, 1)

        self.tabs.addTab(w, "Dashboard")

    def _setup_tab_forma(self):
        w = QWidget()
        w.setStyleSheet("background: #FFFFFF;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 10, 12, 10)

        self.table_forma = QTableWidget()
        self.table_forma.setColumnCount(10)
        self.table_forma.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Pemilih Awal (C3)", "Total TMS", "Total Baru",
            "Hasil BA (C3-TMS+Baru)", "Sidalih KPU", "Selisih", "Jml TPS", "Disabilitas"
        ])
        self.table_forma.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_forma.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table_forma.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_forma.setAlternatingRowColors(True)
        self.table_forma.verticalHeader().setVisible(False)
        self.table_forma.setShowGrid(False)
        lay.addWidget(self.table_forma)

        self.tabs.addTab(w, "Form A.DPB3")

    def _setup_tab_tms(self):
        w = QWidget()
        w.setStyleSheet("background: #FFFFFF;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 10, 12, 10)

        self.table_tms = QTableWidget()
        self.table_tms.setColumnCount(11)
        self.table_tms.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Meninggal", "Ganda", "Di Bawah Umur",
            "Pindah Domisili", "WNA", "TNI", "Polri", "TPS Tdk Sesuai", "Total TMS"
        ])
        self.table_tms.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_tms.setAlternatingRowColors(True)
        self.table_tms.verticalHeader().setVisible(False)
        self.table_tms.setShowGrid(False)
        lay.addWidget(self.table_tms)

        self.tabs.addTab(w, "TMS")

    def _setup_tab_baru_ubah(self):
        w = QWidget()
        w.setStyleSheet("background: #FFFFFF;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 10, 12, 10)

        self.table_baru = QTableWidget()
        self.table_baru.setColumnCount(8)
        self.table_baru.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Baru Lk", "Baru Pr", "Total Baru", "Ubah Lk", "Ubah Pr", "Total Ubah"
        ])
        self.table_baru.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_baru.setAlternatingRowColors(True)
        self.table_baru.verticalHeader().setVisible(False)
        self.table_baru.setShowGrid(False)
        lay.addWidget(self.table_baru)

        self.tabs.addTab(w, "Baru & Ubah")

    def _setup_tab_disabilitas(self):
        w = QWidget()
        w.setStyleSheet("background: #FFFFFF;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 10, 12, 10)

        self.table_dis = QTableWidget()
        self.table_dis.setColumnCount(9)
        self.table_dis.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Fisik", "Intelektual", "Mental", "Wicara", "Rungu", "Netra", "Total"
        ])
        self.table_dis.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_dis.setAlternatingRowColors(True)
        self.table_dis.verticalHeader().setVisible(False)
        self.table_dis.setShowGrid(False)
        lay.addWidget(self.table_dis)

        self.tabs.addTab(w, "Disabilitas")

    def _setup_tab_narasi(self):
        w = QWidget()
        w.setStyleSheet("background: #FFFFFF;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)

        hdr_row = QHBoxLayout()
        lbl = QLabel("Saran Perbaikan & Catatan Pengawasan")
        lbl.setStyleSheet("font-weight: 600; font-size: 13px;")
        hdr_row.addWidget(lbl)
        hdr_row.addStretch()
        btn_copy = QPushButton("Salin ke Clipboard")
        btn_copy.setFixedHeight(30)
        btn_copy.clicked.connect(self.copy_narasi_action)
        hdr_row.addWidget(btn_copy)
        lay.addLayout(hdr_row)

        self.txt_narasi = QTextEdit()
        self.txt_narasi.setReadOnly(True)
        lay.addWidget(self.txt_narasi, 1)

        self.tabs.addTab(w, "Saran")

    def _setup_tab_laporan(self):
        w = QWidget()
        w.setStyleSheet("background: #FFFFFF;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)

        # Option bar
        opt_row = QHBoxLayout()

        lbl_mode = QLabel("Konteks:")
        lbl_mode.setStyleSheet("font-weight: 600; color: #6E6E73; font-size: 12px;")
        opt_row.addWidget(lbl_mode)

        self.combo_mode_tahapan = QComboBox()
        self.combo_mode_tahapan.addItems([
            "Non-Tahapan (Pemutakhiran Berkelanjutan / Bawaslu Kab)",
            "Tahapan Pemilihan (Melibatkan Panwaslu Kecamatan)",
        ])
        self.combo_mode_tahapan.currentIndexChanged.connect(self._render_laporan_eksekutif)
        opt_row.addWidget(self.combo_mode_tahapan, 3)

        opt_row.addStretch()

        btn_pdf = QPushButton("Ekspor PDF")
        btn_pdf.setObjectName("btnExport")
        btn_pdf.setFixedHeight(30)
        btn_pdf.clicked.connect(self.export_pdf_action)
        opt_row.addWidget(btn_pdf)

        btn_docx = QPushButton("Ekspor Word")
        btn_docx.setObjectName("btnExport")
        btn_docx.setFixedHeight(30)
        btn_docx.clicked.connect(self.export_docx_action)
        opt_row.addWidget(btn_docx)

        btn_copy_lap = QPushButton("Salin")
        btn_copy_lap.setFixedHeight(30)
        btn_copy_lap.clicked.connect(self.copy_laporan_action)
        opt_row.addWidget(btn_copy_lap)

        lay.addLayout(opt_row)

        self.txt_laporan = QTextEdit()
        self.txt_laporan.setReadOnly(True)
        lay.addWidget(self.txt_laporan, 1)

        self.tabs.addTab(w, "Laporan Eksekutif")

    # ──────────────────────────────────────────────────────────────────────────
    # DRAG & DROP
    # ──────────────────────────────────────────────────────────────────────────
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
                    self._load_snapshot_file(fn)
                else:
                    self._load_sidalih_file(fn)
                break

    # ──────────────────────────────────────────────────────────────────────────
    # FILE HANDLING
    # ──────────────────────────────────────────────────────────────────────────
    def autoload_initial_file(self):
        files = [f for f in os.listdir('.') if f.lower().endswith(('.mhtml', '.html', '.pdpb'))]
        if files:
            files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
            chosen = os.path.abspath(files[0])
            if chosen.lower().endswith('.pdpb'):
                self._load_snapshot_file(chosen)
            else:
                self._load_sidalih_file(chosen)

    def browse_file(self):
        fn, _ = QFileDialog.getOpenFileName(
            self, "Pilih Berkas Sidalih atau Snapshot PDPB", "",
            "Semua Berkas Terkait (*.mhtml *.html *.pdpb *.json);;Berkas MHTML Sidalih (*.mhtml *.html);;Snapshot PDPB (*.pdpb *.json);;Semua Berkas (*.*)"
        )
        if fn:
            if fn.lower().endswith(('.pdpb', '.json')):
                self._load_snapshot_file(fn)
            else:
                self._load_sidalih_file(fn)

    def _load_sidalih_file(self, file_path):
        """Memuat berkas MHTML Sidalih menggunakan core engine."""
        try:
            self.current_file = file_path
            self.txt_file.setText(os.path.basename(file_path))
            meta, tables_raw = core.parse_sidalih_file(file_path)
            self.parsed_metadata = meta
            # Use core's extract function — returns {'aktif':..., 'tms':..., 'baru_ubah':..., 'disabilitas':...}
            self.extracted_data = core.extract_sidalih_tables(tables_raw)
            self._recalculate_and_refresh()
            self.statusBar().showMessage(f"Berhasil memuat: {os.path.basename(file_path)}", 6000)
        except Exception as e:
            QMessageBox.critical(self, "Error Membaca Berkas", f"Gagal membaca berkas Sidalih:\n{e}")

    def _load_snapshot_file(self, fn):
        """Memuat berkas snapshot revisi (.pdpb / .json)."""
        try:
            with open(fn, 'r', encoding='utf-8') as f:
                snap = json.load(f)

            self.current_file = fn
            self.txt_file.setText(os.path.basename(fn))
            self.extracted_data    = snap.get('extracted_data', {})
            self.pemilih_awal_dict = snap.get('pemilih_awal_dict', {kec: val for kec, val in core.DEFAULT_KECAMATAN})
            periode = snap.get('periode', '')
            if periode:
                self.txt_periode.setText(periode)

            self._recalculate_and_refresh()
            self.statusBar().showMessage(f"Berhasil memuat Snapshot: {os.path.basename(fn)}", 6000)
            QMessageBox.information(self, "Snapshot Dimuat",
                f"Snapshot berhasil dimuat:\n{os.path.basename(fn)}\nData: {len(self.extracted_data.get('aktif', {}))} Kecamatan.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal membaca berkas snapshot PDPB:\n{e}")

    def save_snapshot_action(self):
        if not self.extracted_data:
            QMessageBox.warning(self, "Peringatan", "Belum ada data untuk disimpan sebagai snapshot!")
            return

        periode_str = self.txt_periode.text().strip()
        safe_p = "".join(c if c.isalnum() else "_" for c in periode_str.split('(')[0].strip())
        default_name = f"PDPB_Snapshot_{safe_p}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdpb"

        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Snapshot PDPB", default_name,
            "Snapshot PDPB (*.pdpb);;JSON (*.json);;Semua File (*.*)")
        if not fn:
            return

        snap = {
            "version": "2.0", "type": "PDPB_REVISION_SNAPSHOT",
            "timestamp": datetime.now().isoformat(),
            "periode": periode_str,
            "label": f"Snapshot Pengawasan PDPB {periode_str.split('(')[0].strip()}",
            "is_data_revised": True,
            "pemilih_awal_dict": self.pemilih_awal_dict,
            "extracted_data": self.extracted_data,
            "correction_history": [],
            "audit_note": f"Diekspor via PySide6 App pada {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}"
        }
        try:
            with open(fn, 'w', encoding='utf-8') as f:
                json.dump(snap, f, indent=2, ensure_ascii=False)
            QMessageBox.information(self, "Sukses",
                f"Snapshot berhasil disimpan:\n{fn}\n\nBerkas ini dapat dibuka kembali secara mandiri tanpa Sidalih.")
            self.statusBar().showMessage(f"Snapshot tersimpan: {os.path.basename(fn)}", 6000)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan snapshot:\n{e}")

    # ──────────────────────────────────────────────────────────────────────────
    # DIALOGS
    # ──────────────────────────────────────────────────────────────────────────
    def open_baseline_dialog(self):
        dlg = BaselineEditorDialog(self.pemilih_awal_dict, self)
        if dlg.exec():
            self.pemilih_awal_dict = dlg.updated_dict
            self._recalculate_and_refresh()
            self.statusBar().showMessage("Angka Pemilih Awal diperbarui & direkonsiliasi ulang.", 6000)

    def show_volatility_guidance_dialog(self):
        dlg = VolatilityGuidanceDialog(self)
        dlg.exec()

    def is_non_tahapan_mode(self):
        if hasattr(self, 'combo_mode_tahapan'):
            return "Non-Tahapan" in self.combo_mode_tahapan.currentText()
        return True

    # ──────────────────────────────────────────────────────────────────────────
    # CORE: RECALCULATE & REFRESH
    # ──────────────────────────────────────────────────────────────────────────
    def _recalculate_and_refresh(self):
        """Rebuild summary_stats yang kompatibel dengan core engine draw methods."""
        ext = self.extracted_data
        if not ext:
            return

        aktif      = ext.get('aktif', {})
        tms_data   = ext.get('tms', {})
        baru_data  = ext.get('baru_ubah', {}) or ext.get('baru', {})
        dis_data   = ext.get('disabilitas', {})

        tot_kpu = sum(d.get('total', 0) for d in aktif.values())
        tot_lk  = sum(d.get('lk', 0)    for d in aktif.values())
        tot_pr  = sum(d.get('pr', 0)    for d in aktif.values())
        tot_tps = sum(d.get('tps', 0)   for d in aktif.values())
        tot_c3  = sum(self.pemilih_awal_dict.values())

        # TMS totals
        tot_tms      = 0
        tot_meninggal = 0
        tot_ganda     = 0
        tot_pindah    = 0
        tot_tms_cats  = [0] * 9

        for v in tms_data.values():
            row = v if isinstance(v, list) else []
            while len(row) < 9:
                row.append(0)
            tot_meninggal += row[0]; tot_ganda += row[1]; tot_pindah += row[3]
            tot_tms_sum = sum(row[:8])
            tot_tms += tot_tms_sum
            for i in range(9):
                tot_tms_cats[i] += row[i]

        # Baru & Ubah
        tot_baru    = 0; tot_baru_lk = 0; tot_baru_pr = 0
        tot_ubah    = 0; tot_ubah_lk = 0; tot_ubah_pr = 0

        def _get_baru_row(row):
            """Normalize baru row — both dict-based (baru_ubah) and list-based (baru)."""
            if isinstance(row, dict):
                return (row.get('baru_lk', 0), row.get('baru_pr', 0),
                        row.get('ubah_lk', 0), row.get('ubah_pr', 0),
                        row.get('total_baru', 0), row.get('total_ubah', 0))
            elif isinstance(row, list):
                while len(row) < 6: row.append(0)
                return row[0], row[1], row[2], row[3], row[4], row[5]
            return 0, 0, 0, 0, 0, 0

        for v in baru_data.values():
            blk, bpr, ulk, upr, tb, tu = _get_baru_row(v)
            tot_baru_lk += blk; tot_baru_pr += bpr
            tot_ubah_lk += ulk; tot_ubah_pr += upr
            tot_baru += tb; tot_ubah += tu

        tot_hasil = tot_c3 - tot_tms + tot_baru
        tot_diff  = tot_kpu - tot_hasil

        # Disabilitas
        tot_dis_cats = [0] * 7
        for v in dis_data.values():
            row = v if isinstance(v, list) else []
            for i in range(min(6, len(row))):
                tot_dis_cats[i] += row[i]
        tot_dis_cats[6] = sum(tot_dis_cats[:6])
        tot_disabilitas = tot_dis_cats[6]

        # Per-kec (kompatibel dengan core draw_view_* yang menggunakan net_growth, tms_list, dsb)
        kec_names   = []
        per_kec     = {}
        discrepancies = []

        for kec, _ in core.DEFAULT_KECAMATAN:
            kec_names.append(kec)
            c3  = self.pemilih_awal_dict.get(kec, 0)
            a   = aktif.get(kec, {})
            kpu = a.get('total', 0)

            # TMS
            t_row = tms_data.get(kec, [])
            if isinstance(t_row, list):
                while len(t_row) < 9: t_row.append(0)
                tms_sum = sum(t_row[:8])
            else:
                t_row = [0]*9; tms_sum = 0

            # Baru
            b_raw = baru_data.get(kec, {})
            blk, bpr, ulk, upr, baru_val, ubah_val = _get_baru_row(b_raw)

            # Disabilitas
            d_row = dis_data.get(kec, [])
            if not isinstance(d_row, list): d_row = []
            while len(d_row) < 7: d_row.append(0)
            if len(d_row) == 6: d_row.append(sum(d_row[:6]))

            hasil_form_a = c3 - tms_sum + baru_val
            diff = kpu - hasil_form_a

            per_kec[kec] = {
                'c3': c3, 'tms_list': t_row, 'tms_sum': tms_sum,
                'baru_lk': blk, 'baru_pr': bpr, 'total_baru': baru_val,
                'ubah_lk': ulk, 'ubah_pr': upr, 'total_ubah': ubah_val,
                'hasil_form_a': hasil_form_a,
                'total_kpu': kpu, 'tps': a.get('tps', 0),
                'lk': a.get('lk', 0), 'pr': a.get('pr', 0),
                'diff': diff, 'dis_list': d_row,
                'net_growth': baru_val - tms_sum,
            }
            if diff != 0:
                discrepancies.append((kec, diff, c3, kpu, tms_sum, baru_val))

        self.summary_stats = {
            'tot_c3': tot_c3, 'tot_kpu': tot_kpu, 'tot_lk': tot_lk, 'tot_pr': tot_pr,
            'tot_tms': tot_tms, 'tot_baru': tot_baru, 'tot_baru_lk': tot_baru_lk, 'tot_baru_pr': tot_baru_pr,
            'tot_ubah': tot_ubah, 'tot_ubah_lk': tot_ubah_lk, 'tot_ubah_pr': tot_ubah_pr,
            'tot_hasil': tot_hasil, 'tot_diff': tot_diff, 'tot_tps': tot_tps,
            'tot_meninggal': tot_meninggal, 'tot_ganda': tot_ganda, 'tot_pindah': tot_pindah,
            'tot_tms_cats': tot_tms_cats, 'tot_dis_cats': tot_dis_cats,
            'discrepancies': discrepancies,
            'per_kec': per_kec, 'kec_names': kec_names,
        }

        # Update badge
        if tot_diff == 0:
            self.lbl_audit_badge.setText("SINKRON 100% ✓")
            self.lbl_audit_badge.setObjectName("badgeSuccess")
        else:
            self.lbl_audit_badge.setText(f"SELISIH {tot_diff:+d}")
            self.lbl_audit_badge.setObjectName("badgeDanger")
        self.lbl_audit_badge.style().unpolish(self.lbl_audit_badge)
        self.lbl_audit_badge.style().polish(self.lbl_audit_badge)

        # Update KPI cards
        self.kpi_aktif.update_metrics(f"{tot_kpu:,}", f"Lk: {tot_lk:,} | Pr: {tot_pr:,} | {tot_tps:,} TPS")
        self.kpi_baru.update_metrics(f"{tot_baru:,}", f"Bersih: {tot_baru - tot_tms:+,d}")
        self.kpi_tms.update_metrics(f"{tot_tms:,}", f"Meninggal: {tot_meninggal:,} | Pindah: {tot_pindah:,}")
        self.kpi_ubah.update_metrics(f"{tot_ubah:,}", "Elemen Data Termutakhirkan")
        audit_str = "SINKRON 100%" if tot_diff == 0 else f"{tot_diff:+d} Pemilih"
        self.kpi_audit.update_metrics(audit_str, f"BA: {tot_hasil:,} vs KPU: {tot_kpu:,}")
        dis_pct = (tot_disabilitas / max(1, tot_kpu)) * 100
        self.kpi_dis.update_metrics(f"{tot_disabilitas:,}", f"Prevalensi: {dis_pct:.2f}%")

        # Refresh views
        self._populate_tables()
        self._render_dashboard_charts()
        self._render_narasi_saran()
        self._render_laporan_eksekutif()

    # ──────────────────────────────────────────────────────────────────────────
    # TABLES
    # ──────────────────────────────────────────────────────────────────────────
    def _populate_tables(self):
        pk  = self.summary_stats['per_kec']
        ext = self.extracted_data
        baru_data = ext.get('baru_ubah', {}) or ext.get('baru', {})
        tms_data  = ext.get('tms', {})
        dis_data  = ext.get('disabilitas', {})

        def _cell(txt, align=Qt.AlignRight | Qt.AlignVCenter):
            item = QTableWidgetItem(str(txt))
            item.setTextAlignment(align)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            return item

        # 1. Form A
        self.table_forma.setRowCount(len(core.DEFAULT_KECAMATAN))
        for ri, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            d = pk[kec]
            vals = [
                str(ri + 1), kec,
                f"{d['c3']:,}", f"{d['tms_sum']:,}", f"{d['total_baru']:,}",
                f"{d['hasil_form_a']:,}", f"{d['total_kpu']:,}",
                f"{d['diff']:+d}" if d['diff'] != 0 else "0",
                str(d['tps']), f"{d['dis_list'][6]:,}" if len(d['dis_list']) > 6 else "0"
            ]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*8
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                item = _cell(v, al)
                if ci == 7 and d['diff'] != 0:
                    item.setBackground(QColor('#FFF3F2'))
                    item.setForeground(QColor('#FF3B30'))
                    fnt = item.font(); fnt.setBold(True); item.setFont(fnt)
                self.table_forma.setItem(ri, ci, item)
        self.table_forma.resizeColumnsToContents()
        self.table_forma.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

        # 2. TMS
        self.table_tms.setRowCount(len(core.DEFAULT_KECAMATAN))
        for ri, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            t_row = tms_data.get(kec, [0]*9)
            if not isinstance(t_row, list): t_row = [0]*9
            while len(t_row) < 9: t_row.append(0)
            vals = [str(ri+1), kec] + [f"{x:,}" for x in t_row]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*9
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                self.table_tms.setItem(ri, ci, _cell(v, al))

        # 3. Baru & Ubah
        self.table_baru.setRowCount(len(core.DEFAULT_KECAMATAN))
        for ri, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            b = baru_data.get(kec, {})
            if isinstance(b, dict):
                row = [b.get('baru_lk',0), b.get('baru_pr',0), b.get('total_baru',0),
                       b.get('ubah_lk',0), b.get('ubah_pr',0), b.get('total_ubah',0)]
            elif isinstance(b, list):
                while len(b) < 6: b.append(0)
                row = b[:6]
            else:
                row = [0]*6
            vals = [str(ri+1), kec] + [f"{x:,}" for x in row]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*6
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                self.table_baru.setItem(ri, ci, _cell(v, al))

        # 4. Disabilitas
        self.table_dis.setRowCount(len(core.DEFAULT_KECAMATAN))
        for ri, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            d_row = dis_data.get(kec, [])
            if not isinstance(d_row, list): d_row = []
            while len(d_row) < 6: d_row.append(0)
            vals = [str(ri+1), kec] + [f"{x:,}" for x in d_row[:6]] + [f"{sum(d_row[:6]):,}"]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*7
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                self.table_dis.setItem(ri, ci, _cell(v, al))

    # ──────────────────────────────────────────────────────────────────────────
    # DASHBOARD CHARTS — delegate to core draw_view_* methods
    # ──────────────────────────────────────────────────────────────────────────
    def _render_dashboard_charts(self):
        if not self.summary_stats.get('per_kec'):
            return

        for ax in self.axes.flat:
            ax.clear()

        # Build a proxy object so core draw_view_* methods can call self.*
        proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
        proxy.summary_stats     = self.summary_stats
        proxy.timeline_datasets = self.timeline_datasets
        proxy.axes              = self.axes
        proxy.fig               = self.fig

        # Provide get_active_timeline_slice — needed by views 4 & 5
        proxy.get_active_timeline_slice = lambda: self.timeline_datasets

        view_idx = self.combo_view.currentIndex()
        selected_kec = self.combo_slicer.currentText()
        if selected_kec == "Semua Kecamatan (Kabupaten)":
            selected_kec = None

        try:
            if view_idx == 0:
                proxy.draw_view_audit_mutasi()
            elif view_idx == 1:
                proxy.draw_view_disabilitas_tps()
            elif view_idx == 2:
                proxy.draw_view_pemutakhiran_demografi()
            elif view_idx == 3:
                proxy.draw_view_prediksi_tren(selected_kec)
            elif view_idx == 4:
                proxy.draw_view_volatilitas_dinamika(selected_kec)
        except Exception as e:
            ax = self.axes[0, 0]
            ax.text(0.5, 0.5, f"Gagal merender tampilan ini:\n{e}",
                    ha='center', va='center', fontsize=9, color='#FF3B30',
                    transform=ax.transAxes, wrap=True)

        # Apple-style figure bg
        self.fig.patch.set_facecolor('#FFFFFF')
        for ax in self.axes.flat:
            ax.set_facecolor('#FFFFFF')

        try:
            self.fig.tight_layout(pad=1.5)
        except Exception:
            pass

        self.canvas_dash.draw()

    # ──────────────────────────────────────────────────────────────────────────
    # NARASI & LAPORAN
    # ──────────────────────────────────────────────────────────────────────────
    def _render_narasi_saran(self):
        st = self.summary_stats
        tot_diff  = st.get('tot_diff', 0)
        tot_hasil = st.get('tot_hasil', 0)
        tot_kpu   = st.get('tot_kpu', 0)
        discreps  = st.get('discrepancies', [])
        tgl       = core.format_tanggal_indonesia(include_time=True)
        mode      = self.combo_mode_tahapan.currentText()

        lines = [
            "=" * 88,
            "      SARAN PERBAIKAN & REKOMENDASI PENGAWASAN BAWASLU KABUPATEN TOJO UNA-UNA",
            "=" * 88,
            f"Waktu Penarikan Data : {tgl}",
            f"Konteks Pengawasan   : {mode}",
            "-" * 88,
        ]

        if tot_diff == 0:
            lines += [
                "1. KESIMPULAN REKONSILIASI: [STATUS SINKRON / KLOP 100%]",
                "   Seluruh angka pergerakan pemilih pada Sidalih KPU telah memenuhi prinsip",
                "   pembukuan dan matematika pemutakhiran data secara akurat dan akuntabel.",
            ]
        else:
            lines += [
                f"1. TEMUAN KETIDAKSESUAIAN (SELISIH {tot_diff:+d} PEMILIH):",
                f"   Ditemukan selisih sebanyak {abs(tot_diff)} pemilih antara hasil BA ({tot_hasil:,})",
                f"   dengan angka pemilih aktif Sidalih KPU ({tot_kpu:,}).\n",
                "   Rincian kecamatan:",
            ]
            for kec, diff, c3, kpu, tms, baru in discreps:
                lines.append(f"   - {kec:<20}: BA Seharusnya {c3-tms+baru:,} | Sidalih {kpu:,} | Selisih {diff:+d}")

            lines += [
                "\n2. SARAN PERBAIKAN KEPADA KPU KABUPATEN TOJO UNA-UNA:",
                "   a. Audit by name by address terhadap pemilih yang menjadi sumber selisih.",
                "   b. Penjelasan tertulis dalam Berita Acara Pleno.",
                "   c. Sinkronisasi data sebelum penetapan resmi.",
            ]

        self.txt_narasi.setPlainText("\n".join(lines))

    def _render_laporan_eksekutif(self):
        if not self.summary_stats:
            return

        proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
        proxy.summary_stats     = self.summary_stats
        proxy.timeline_datasets = self.timeline_datasets

        class _Entry:
            def __init__(self, txt): self.txt = txt
            def get(self): return self.txt

        class _Combo:
            def __init__(self, txt): self.txt = txt
            def get(self): return self.txt

        class _Txt:
            def __init__(self): self.t = ""
            def delete(self, *a): self.t = ""
            def insert(self, _, text): self.t = text

        proxy.periode_entry      = _Entry(self.txt_periode.text().strip())
        proxy.combo_mode_tahapan = _Combo(self.combo_mode_tahapan.currentText())
        proxy.txt_laporan        = _Txt()
        proxy.generate_laporan_eksekutif()

        self.txt_laporan.setPlainText(proxy.txt_laporan.t)

    # ──────────────────────────────────────────────────────────────────────────
    # ACTION SLOTS
    # ──────────────────────────────────────────────────────────────────────────
    def copy_narasi_action(self):
        txt = self.txt_narasi.toPlainText()
        if txt:
            QApplication.clipboard().setText(txt)
            self.statusBar().showMessage("Narasi saran perbaikan disalin ke clipboard.", 3000)

    def copy_laporan_action(self):
        txt = self.txt_laporan.toPlainText()
        if txt:
            QApplication.clipboard().setText(txt)
            self.statusBar().showMessage("Laporan Eksekutif disalin ke clipboard.", 3000)

    def export_dashboard_png(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Gambar Dashboard", "Dashboard_Analisis_PDPB.png", "PNG (*.png)")
        if fn:
            self.fig.savefig(fn, dpi=300, bbox_inches='tight', facecolor='#FFFFFF')
            QMessageBox.information(self, "Sukses", f"Gambar dashboard disimpan:\n{fn}")

    def export_pdf_action(self):
        if not self.summary_stats:
            return
        p_txt = self.txt_periode.text().strip().replace(' ', '_').replace('(', '').replace(')', '')
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Laporan PDF",
            f"Laporan_Analisis_Eksekutif_PDPB_{p_txt}.pdf", "PDF (*.pdf)")
        if not fn:
            return

        temp_dir = tempfile.mkdtemp()
        try:
            proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            proxy.summary_stats     = self.summary_stats
            proxy.timeline_datasets = self.timeline_datasets
            proxy.combo_mode_tahapan = self.combo_mode_tahapan

            class _Entry:
                def __init__(self, txt): self.txt = txt
                def get(self): return self.txt
            proxy.periode_entry = _Entry(self.txt_periode.text().strip())

            chart_paths, proj_metrics = proxy.generate_report_diagrams(temp_dir)
            proxy._build_reportlab_pdf(fn, chart_paths, proj_metrics, self.txt_periode.text().strip())

            reply = QMessageBox.question(self, "Sukses",
                f"Laporan PDF berhasil diekspor!\n{fn}\n\nBuka sekarang?",
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                os.startfile(fn)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal ekspor PDF:\n{e}")
        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    def export_docx_action(self):
        if not self.summary_stats:
            return
        p_txt = self.txt_periode.text().strip().replace(' ', '_').replace('(', '').replace(')', '')
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Laporan Word",
            f"Laporan_Analisis_Eksekutif_PDPB_{p_txt}.docx", "Word Document (*.docx)")
        if not fn:
            return

        temp_dir = tempfile.mkdtemp()
        try:
            proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            proxy.summary_stats     = self.summary_stats
            proxy.timeline_datasets = self.timeline_datasets
            proxy.combo_mode_tahapan = self.combo_mode_tahapan

            class _Entry:
                def __init__(self, txt): self.txt = txt
                def get(self): return self.txt
            proxy.periode_entry = _Entry(self.txt_periode.text().strip())

            chart_paths, proj_metrics = proxy.generate_report_diagrams(temp_dir)
            proxy._build_python_docx(fn, chart_paths, proj_metrics, self.txt_periode.text().strip())

            reply = QMessageBox.question(self, "Sukses",
                f"Laporan Word berhasil diekspor!\n{fn}\n\nBuka sekarang?",
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                os.startfile(fn)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal ekspor Word:\n{e}")
        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    def export_excel_action(self):
        if not self.extracted_data:
            return
        p_txt = self.txt_periode.text().strip().replace(' ', '_').replace('(', '').replace(')', '')
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Excel Lengkap",
            f"Form_A.DPB3_Lengkap_{p_txt}.xlsx", "Excel Workbook (*.xlsx)")
        if not fn:
            return

        try:
            proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            proxy.summary_stats     = self.summary_stats
            proxy.extracted_data    = self.extracted_data
            proxy.pemilih_awal_dict = self.pemilih_awal_dict
            proxy.current_file      = self.current_file

            class _Entry:
                def __init__(self, t): self.t = t
                def get(self): return self.t
            proxy.periode_entry = _Entry(self.txt_periode.text().strip())

            class _Check:
                def get(self): return False
            proxy.auto_open_var = _Check()

            class _Lbl:
                def config(self, *a, **kw): pass
            proxy.status_lbl = _Lbl()

            orig_ask = core.filedialog.asksaveasfilename
            core.filedialog.asksaveasfilename = lambda **kw: fn
            try:
                proxy.export_to_excel()
            finally:
                core.filedialog.asksaveasfilename = orig_ask

            reply = QMessageBox.question(self, "Sukses",
                f"File Excel berhasil diekspor!\n{fn}\n\nBuka sekarang?",
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                os.startfile(fn)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal ekspor Excel:\n{e}")


# ==============================================================================
# LAUNCHER
# ==============================================================================
def main():
    configure_matplotlib_apple_style()

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setStyleSheet(APPLE_QSS)

    # Set app-wide font
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    window = MainWindowPDPB()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
