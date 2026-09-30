# -*- coding: utf-8 -*-
"""
Aplikasi Rekapitulasi & Analisis Pengawasan PDPB Bawaslu Kabupaten Tojo Una-Una
Next-Gen Dual Theme Edition — PySide6 (Qt 6.11+)

Mendukung dua mode visual kelas enterprise yang dapat beralih secara instan:
1. Dark Mode (Obsidian Cyber-Violet): Mengadopsi design language dashboard modern SaaS/Web3
   dengan sidebar navigasi kiri vertikal, kartu metrik berikon lingkaran, aksen neon cyan/purple,
   dan visualisasi Matplotlib dark-surface.
2. Light Mode (Apple Studio): Tampilan terang, minimalis, dan elegan dengan permukaan putih bersih.

Arsitektur:
- Left Vertical Sidebar (QStackedWidget page navigation)
- Top Bar dengan Breadcrumb dinamis & Theme Toggle Switch
- 6 Kartu KPI modern dengan Circular Icon Badge & Growth Indicator
- 5 Sudut Pandang Grafik Matplotlib yang adaptif terhadap tema (Dark / Light)
- 4 Tabel Rekapitulasi lengkap (Form A.DPB3, TMS, Baru & Ubah, Disabilitas)
- Studio Saran Perbaikan & Generator Laporan Eksekutif (PDF, Word, Excel)
"""

import sys
import os
import glob
import math
import tempfile
import json
import logging
from datetime import datetime

# PySide6
from PySide6.QtCore import Qt, QSize, QPointF, QMargins
from PySide6.QtGui import (
    QFont, QIcon, QColor, QPainter, QPen, QLinearGradient, QBrush, QPixmap
)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QStackedWidget, QLabel, QPushButton, QComboBox, QLineEdit, QTextEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame, QScrollArea,
    QFileDialog, QMessageBox, QGraphicsDropShadowEffect,
    QDialog, QSizePolicy, QTabWidget, QSplitter
)

# QtCharts (Hardware-Accelerated Native Qt Engine)
try:
    from PySide6.QtCharts import (
        QChart, QChartView, QSplineSeries, QAreaSeries, QPieSeries,
        QBarSeries, QBarSet, QBarCategoryAxis, QValueAxis,
        QHorizontalBarSeries, QStackedBarSeries, QLineSeries, QScatterSeries
    )
    HAS_QTCHARTS = True
except Exception:
    HAS_QTCHARTS = False

# QtAwesome Vector Icons
try:
    import qtawesome as qta
    HAS_QTAWESOME = True
except Exception:
    HAS_QTAWESOME = False


def get_qta_icon(name, color=None):
    """Mengambil QIcon vektor tajam via QtAwesome dengan fallback aman."""
    if HAS_QTAWESOME:
        try:
            if color:
                return qta.icon(name, color=color)
            return qta.icon(name)
        except Exception:
            pass
    return QIcon()

# Matplotlib Qt Backend
import matplotlib
matplotlib.use('QtAgg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
import numpy as np

# Core Engine — parser, export, math
import Aplikasi_Rekap_PDPB_Bawaslu as core


# ==============================================================================
# FONT REGISTRATION (ROBOTO & INTER)
# ==============================================================================
def setup_application_fonts():
    """Mendaftarkan font modern Roboto & Inter ke database font Qt."""
    fonts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
    if os.path.exists(fonts_dir):
        for fn in ['Roboto-Variable.ttf', 'Inter-Variable.ttf']:
            fp = os.path.join(fonts_dir, fn)
            if os.path.exists(fp):
                try:
                    from PySide6.QtGui import QFontDatabase
                    QFontDatabase.addApplicationFont(fp)
                except Exception:
                    pass


# ==============================================================================
# MATPLOTLIB THEME CONFIGURATION (THEME ADAPTIVE)
# ==============================================================================
def configure_matplotlib_theme(dark_mode=True):
    """Konfigurasi tema Matplotlib agar adaptif terhadap tema aktif (Dark / Light)."""
    logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)
    font_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'Roboto-Variable.ttf')
    if os.path.exists(font_path):
        try:
            import matplotlib.font_manager as fm
            fm.fontManager.addfont(font_path)
        except Exception:
            pass

    if dark_mode:
        bg_card   = '#201844'
        fg_text   = '#FFFFFF'
        sub_text  = '#A59AC5'
        grid_col  = '#2D225C'
        edge_col  = '#36286B'
    else:
        bg_card   = '#FFFFFF'
        fg_text   = '#0F2C59'
        sub_text  = '#334155'
        grid_col  = '#F1F5F9'
        edge_col  = '#CBD5E1'

    plt.rcParams.update({
        'font.family':      ['Roboto', 'DejaVu Sans'],
        'font.size':        9,
        'axes.facecolor':   bg_card,
        'figure.facecolor': bg_card,
        'axes.edgecolor':   edge_col,
        'axes.linewidth':   0.8,
        'axes.grid':        True,
        'grid.color':       grid_col,
        'grid.linewidth':   0.8,
        'grid.alpha':       0.9,
        'xtick.color':      sub_text,
        'ytick.color':      sub_text,
        'xtick.labelsize':  8,
        'ytick.labelsize':  8,
        'text.color':       fg_text,
        'axes.titlecolor':  fg_text,
        'axes.titlesize':   10,
        'axes.titleweight': 'bold',
        'axes.titlepad':    8,
        'axes.labelcolor':  sub_text,
        'axes.labelsize':   8.5,
        'legend.frameon':   True,
        'legend.framealpha': 0.95,
        'legend.edgecolor': edge_col,
        'legend.fontsize':  8,
        'figure.dpi':       100,
        'patch.linewidth':  0.6,
    })


# ==============================================================================
# THEME 1: DARK OBSIDIAN VIOLET (CYBER DASHBOARD)
# ==============================================================================
DARK_OBSIDIAN_QSS = """
/* === BASE SURFACES === */
QMainWindow {
    background-color: #110D20;
    color: #F1F5F9;
}

QDialog {
    background-color: #181135;
    color: #F1F5F9;
}

QWidget {
    font-family: 'Roboto', 'Inter', -apple-system, 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
    color: #F1F5F9;
}

/* === SIDEBAR NAVIGATION (LEFT) === */
#sidebar {
    background-color: #181135;
    border-right: 1px solid #281D4E;
}

#brandTitle {
    color: #FFFFFF;
    font-size: 16px;
    font-weight: 800;
    letter-spacing: 0.5px;
}

#brandSubtitle {
    color: #9C8EB9;
    font-size: 11px;
    font-weight: 500;
}

/* Navigation items */
QPushButton.navBtn {
    background-color: transparent;
    border: none;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    color: #9C8EB9;
    font-size: 13px;
    font-weight: 500;
    min-height: 20px;
}

QPushButton.navBtn:hover {
    background-color: #241A47;
    color: #FFFFFF;
}

QPushButton.navBtn:checked, QPushButton.navBtn.navActive {
    background-color: #38246E;
    color: #FFFFFF;
    font-weight: 700;
    border-left: 3px solid #8B5CF6;
}

/* Sidebar profile card */
#sidebarProfile {
    background-color: #201844;
    border: 1px solid #2F225E;
    border-radius: 10px;
    padding: 8px;
}

#profileAvatar {
    background-color: #4C1D95;
    color: #FFFFFF;
    font-weight: 800;
    font-size: 12px;
    border-radius: 16px;
}

#profileName {
    color: #FFFFFF;
    font-size: 12px;
    font-weight: 700;
}

#profileRole {
    color: #9C8EB9;
    font-size: 10px;
}

/* === TOP BAR (HEADER IN MAIN AREA) === */
#topBar {
    background-color: #181135;
    border-bottom: 1px solid #281D4E;
}

#breadcrumbText {
    color: #9C8EB9;
    font-size: 12px;
    font-weight: 500;
}

#breadcrumbCurrent {
    color: #FFFFFF;
    font-size: 13px;
    font-weight: 700;
}

/* Theme toggle button */
#btnThemeToggle {
    background-color: #241A47;
    border: 1px solid #3B2A70;
    border-radius: 8px;
    padding: 6px 14px;
    color: #FBBF24;
    font-weight: 700;
    font-size: 12px;
}

#btnThemeToggle:hover {
    background-color: #2F215A;
    border-color: #4C368C;
}

/* === MAIN CONTENT AREA === */
#mainScrollArea {
    background-color: #110D20;
    border: none;
}

#contentContainer {
    background-color: #110D20;
}

/* === KPI METRIC CARDS === */
#kpiCard {
    background-color: #201844;
    border: 1px solid #2F225E;
    border-radius: 14px;
}

#kpiIconBadge {
    border-radius: 18px;
    font-weight: 800;
    font-size: 13px;
}

#kpiCardTitle {
    font-size: 11px;
    font-weight: 700;
    color: #9C8EB9;
    letter-spacing: 0.5px;
    text-transform: uppercase;
}

#kpiCardValue {
    font-size: 24px;
    font-weight: 800;
    color: #FFFFFF;
}

#kpiCardSub {
    font-size: 11px;
    font-weight: 500;
    color: #9C8EB9;
}

#kpiCardTrend {
    font-size: 11px;
    font-weight: 700;
    border-radius: 4px;
    padding: 2px 6px;
}

/* === DASHBOARD TOOLBAR & FILTER === */
#dashboardToolbar, #laporanToolbar {
    background-color: #201844;
    border: 1px solid #2F225E;
    border-radius: 10px;
}

/* === BUTTONS (SOLID TACTILE WITH GLOW) === */
QPushButton {
    background-color: #201844;
    border: 1px solid #3B2A70;
    border-radius: 7px;
    padding: 6px 14px;
    font-weight: 600;
    color: #F1F5F9;
    font-size: 12px;
    min-height: 24px;
}

QPushButton:hover {
    background-color: #291E54;
    border-color: #4C368C;
}

QPushButton:pressed {
    background-color: #1A1237;
}

QPushButton#btnPrimary {
    background-color: #7C3AED;
    color: #FFFFFF;
    border: 1px solid #6D28D9;
    font-weight: 700;
}

QPushButton#btnPrimary:hover {
    background-color: #8B5CF6;
    border-color: #7C3AED;
}

QPushButton#btnSuccess {
    background-color: #059669;
    color: #FFFFFF;
    border: 1px solid #047857;
    font-weight: 700;
}

QPushButton#btnSuccess:hover {
    background-color: #10B981;
}

QPushButton#btnExport {
    background-color: #4F46E5;
    color: #FFFFFF;
    border: 1px solid #4338CA;
    font-weight: 700;
}

QPushButton#btnExport:hover {
    background-color: #6366F1;
}

QPushButton#btnDanger {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #B91C1C;
    font-weight: 700;
}

QPushButton#btnDanger:hover {
    background-color: #EF4444;
}

QPushButton[class="segmentedBtn"] {
    background-color: #181135;
    color: #A59AC5;
    border: 1px solid #3B2A70;
    border-radius: 6px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 600;
    min-height: 20px;
}

QPushButton[class="segmentedBtn"]:hover {
    background-color: #2D225C;
    color: #FFFFFF;
}

QPushButton[class="segmentedBtn"]:checked {
    background-color: #8B5CF6;
    color: #FFFFFF;
    border: 1px solid #A78BFA;
}

/* === INPUT FIELDS & COMBOBOX === */
QLineEdit {
    background-color: #181135;
    border: 1px solid #3B2A70;
    border-radius: 7px;
    padding: 6px 12px;
    color: #FFFFFF;
    selection-background-color: #7C3AED;
    selection-color: #FFFFFF;
}

QLineEdit:focus {
    border: 1.5px solid #8B5CF6;
}

QLineEdit[readOnly="true"] {
    background-color: #1D153E;
    color: #CBD5E1;
}

QComboBox {
    background-color: #181135;
    border: 1px solid #3B2A70;
    border-radius: 7px;
    padding: 5px 12px;
    color: #FFFFFF;
    min-height: 22px;
    font-weight: 500;
}

QComboBox:focus {
    border: 1.5px solid #8B5CF6;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #281D4E;
}

QComboBox QAbstractItemView {
    background-color: #181135;
    border: 1px solid #3B2A70;
    border-radius: 7px;
    selection-background-color: #38246E;
    selection-color: #FFFFFF;
    padding: 4px;
    color: #FFFFFF;
}

/* === DATA TABLES (DARK CYBER STYLE) === */
QTableWidget {
    background-color: #201844;
    border: 1px solid #2F225E;
    border-radius: 10px;
    gridline-color: #281D4E;
    selection-background-color: #38246E;
    selection-color: #FFFFFF;
    alternate-background-color: #1A133A;
    font-size: 12px;
    color: #F1F5F9;
}

QTableWidget::item {
    padding: 6px 10px;
    border: none;
}

QHeaderView::section {
    background-color: #181135;
    color: #FFFFFF;
    font-weight: 700;
    font-size: 11px;
    letter-spacing: 0.3px;
    padding: 8px 10px;
    border: none;
    border-bottom: 2px solid #3B2A70;
    border-right: 1px solid #281D4E;
}

QTableWidget QTableCornerButton::section {
    background-color: #181135;
    border: none;
    border-bottom: 2px solid #3B2A70;
}

/* === TEXT EDIT (SARAN & LAPORAN) === */
QTextEdit {
    background-color: #181135;
    border: 1px solid #2F225E;
    border-radius: 10px;
    padding: 12px;
    font-family: Consolas, 'Courier New', monospace;
    font-size: 12px;
    line-height: 1.5;
    color: #F1F5F9;
}

/* === SCROLLBARS === */
QScrollBar:vertical {
    border: none;
    background: #181135;
    width: 8px;
    margin: 2px 0px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #3B2A70;
    border-radius: 4px;
    min-height: 25px;
}

QScrollBar::handle:vertical:hover {
    background: #6D28D9;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    border: none;
    background: #181135;
    height: 8px;
    margin: 0px 2px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal {
    background: #3B2A70;
    border-radius: 4px;
    min-width: 25px;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* === TABS (INNER TAB WIDGET) === */
QTabWidget::pane {
    border: 1px solid #281D4E;
    background-color: #181135;
    border-radius: 8px;
    padding: 4px;
}

QTabBar::tab {
    background-color: #201844;
    color: #A59AC5;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
    font-size: 12px;
}

QTabBar::tab:selected {
    background-color: #8B5CF6;
    color: #FFFFFF;
}

QTabBar::tab:hover:!selected {
    background-color: #2D225C;
    color: #F1F5F9;
}

/* === STATUS BAR === */
QStatusBar {
    background-color: #181135;
    border-top: 1px solid #281D4E;
    color: #9C8EB9;
    font-size: 12px;
    font-weight: 500;
    padding: 4px 16px;
}
"""


# ==============================================================================
# THEME 2: LIGHT APPLE STUDIO
# ==============================================================================
LIGHT_APPLE_QSS = """
/* === BASE SURFACES === */
QMainWindow {
    background-color: #F8FAFC;
    color: #0F172A;
}

QDialog {
    background-color: #F8FAFC;
    color: #0F172A;
}

QWidget {
    font-family: 'Roboto', 'Inter', -apple-system, 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
    color: #0F172A;
}

/* === SIDEBAR NAVIGATION (LEFT) === */
#sidebar {
    background-color: #FFFFFF;
    border-right: 1px solid #E2E8F0;
}

#brandTitle {
    color: #0F2C59;
    font-size: 16px;
    font-weight: 800;
    letter-spacing: 0.5px;
}

#brandSubtitle {
    color: #64748B;
    font-size: 11px;
    font-weight: 500;
}

/* Navigation items */
QPushButton.navBtn {
    background-color: transparent;
    border: none;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    color: #475569;
    font-size: 13px;
    font-weight: 600;
    min-height: 20px;
}

QPushButton.navBtn:hover {
    background-color: #F1F5F9;
    color: #0F172A;
}

QPushButton.navBtn:checked, QPushButton.navBtn.navActive {
    background-color: #EEF2FF;
    color: #1E40AF;
    font-weight: 700;
    border-left: 3px solid #2563EB;
}

/* Sidebar profile card */
#sidebarProfile {
    background-color: #F1F5F9;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 8px;
}

#profileAvatar {
    background-color: #0F2C59;
    color: #FFFFFF;
    font-weight: 800;
    font-size: 12px;
    border-radius: 16px;
}

#profileName {
    color: #0F172A;
    font-size: 12px;
    font-weight: 700;
}

#profileRole {
    color: #64748B;
    font-size: 10px;
}

/* === TOP BAR === */
#topBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
}

#breadcrumbText {
    color: #64748B;
    font-size: 12px;
    font-weight: 500;
}

#breadcrumbCurrent {
    color: #0F172A;
    font-size: 13px;
    font-weight: 700;
}

/* Theme toggle button */
#btnThemeToggle {
    background-color: #F1F5F9;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 14px;
    color: #475569;
    font-weight: 700;
    font-size: 12px;
}

#btnThemeToggle:hover {
    background-color: #E2E8F0;
}

/* === MAIN CONTENT AREA === */
#mainScrollArea {
    background-color: #F8FAFC;
    border: none;
}

#contentContainer {
    background-color: #F8FAFC;
}

/* === KPI METRIC CARDS === */
#kpiCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
}

#kpiIconBadge {
    border-radius: 18px;
    font-weight: 800;
    font-size: 13px;
}

#kpiCardTitle {
    font-size: 11px;
    font-weight: 700;
    color: #475569;
    letter-spacing: 0.5px;
    text-transform: uppercase;
}

#kpiCardValue {
    font-size: 24px;
    font-weight: 800;
    color: #0F172A;
}

#kpiCardSub {
    font-size: 11px;
    font-weight: 500;
    color: #64748B;
}

#kpiCardTrend {
    font-size: 11px;
    font-weight: 700;
    border-radius: 4px;
    padding: 2px 6px;
}

/* === DASHBOARD TOOLBAR & FILTER === */
#dashboardToolbar, #laporanToolbar {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}

/* === BUTTONS === */
QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 7px;
    padding: 6px 14px;
    font-weight: 600;
    color: #0F172A;
    font-size: 12px;
    min-height: 24px;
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
    font-weight: 700;
}

QPushButton#btnPrimary:hover {
    background-color: #1E3E62;
}

QPushButton#btnSuccess {
    background-color: #15803D;
    color: #FFFFFF;
    border: 1px solid #166534;
    font-weight: 700;
}

QPushButton#btnSuccess:hover {
    background-color: #166534;
}

QPushButton#btnExport {
    background-color: #1D4ED8;
    color: #FFFFFF;
    border: 1px solid #1E40AF;
    font-weight: 700;
}

QPushButton#btnExport:hover {
    background-color: #1E40AF;
}

QPushButton#btnDanger {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #B91C1C;
    font-weight: 700;
}

QPushButton[class="segmentedBtn"] {
    background-color: #F8FAFC;
    color: #64748B;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 600;
    min-height: 20px;
}

QPushButton[class="segmentedBtn"]:hover {
    background-color: #F1F5F9;
    color: #0F172A;
}

QPushButton[class="segmentedBtn"]:checked {
    background-color: #0F2C59;
    color: #FFFFFF;
    border: 1px solid #0F2C59;
}

/* === INPUT FIELDS & COMBOBOX === */
QLineEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 7px;
    padding: 6px 12px;
    color: #0F172A;
    selection-background-color: #0F2C59;
    selection-color: #FFFFFF;
}

QLineEdit:focus {
    border: 1.5px solid #2563EB;
}

QLineEdit[readOnly="true"] {
    background-color: #F1F5F9;
    color: #475569;
}

QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 7px;
    padding: 5px 12px;
    color: #0F172A;
    min-height: 22px;
    font-weight: 500;
}

QComboBox:focus {
    border: 1.5px solid #2563EB;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #E2E8F0;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 7px;
    selection-background-color: #EEF2FF;
    selection-color: #1E40AF;
    padding: 4px;
    color: #0F172A;
}

/* === DATA TABLES === */
QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    gridline-color: #E2E8F0;
    selection-background-color: #EEF2FF;
    selection-color: #1E40AF;
    alternate-background-color: #F8FAFC;
    font-size: 12px;
    color: #0F172A;
}

QTableWidget::item {
    padding: 6px 10px;
    border: none;
}

QHeaderView::section {
    background-color: #F1F5F9;
    color: #0F172A;
    font-weight: 700;
    font-size: 11px;
    letter-spacing: 0.3px;
    padding: 8px 10px;
    border: none;
    border-bottom: 2px solid #CBD5E1;
    border-right: 1px solid #E2E8F0;
}

QTableWidget QTableCornerButton::section {
    background-color: #F1F5F9;
    border: none;
    border-bottom: 2px solid #CBD5E1;
}

/* === TEXT EDIT === */
QTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    padding: 12px;
    font-family: Consolas, 'Courier New', monospace;
    font-size: 12px;
    line-height: 1.5;
    color: #0F172A;
}

/* === SCROLLBARS === */
QScrollBar:vertical {
    border: none;
    background: #F1F5F9;
    width: 8px;
    margin: 2px 0px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #CBD5E1;
    border-radius: 4px;
    min-height: 25px;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* === TABS (INNER TAB WIDGET) === */
QTabWidget::pane {
    border: 1px solid #E2E8F0;
    background-color: #FFFFFF;
    border-radius: 8px;
    padding: 4px;
}

QTabBar::tab {
    background-color: #F1F5F9;
    color: #64748B;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
    font-size: 12px;
}

QTabBar::tab:selected {
    background-color: #0F2C59;
    color: #FFFFFF;
}

QTabBar::tab:hover:!selected {
    background-color: #E2E8F0;
    color: #0F172A;
}

/* === STATUS BAR === */
QStatusBar {
    background-color: #FFFFFF;
    border-top: 1px solid #E2E8F0;
    color: #475569;
    font-size: 12px;
    font-weight: 500;
    padding: 4px 16px;
}
"""


# ==============================================================================
# COMPONENT: MODERN KPI CARD (WITH CIRCULAR ICON BADGE)
# ==============================================================================
class ModernKPICardQt(QFrame):
    """Kartu metrik bergaya modern SaaS: ikon lingkaran, angka besar, tren persentase."""

    def __init__(self, title, value="—", subtitle="", icon_char="fa5s.chart-bar",
                 badge_bg="#3B0764", badge_fg="#E879F9", trend_text="", parent=None):
        super().__init__(parent)
        self.setObjectName("kpiCard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(102)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.badge_bg = badge_bg
        self.badge_fg = badge_fg
        self.icon_name = icon_char

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 7, 12, 7)
        lay.setSpacing(1)

        # Row 1: Circular Icon Badge (left) + Trend Pill (right)
        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        top_row.setContentsMargins(0, 0, 0, 0)

        self.lbl_icon = QLabel()
        self.lbl_icon.setObjectName("kpiIconBadge")
        self.lbl_icon.setFixedSize(28, 28)
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self._render_icon()

        self.lbl_trend = QLabel(trend_text)
        self.lbl_trend.setObjectName("kpiCardTrend")
        self._update_trend_style(trend_text)

        top_row.addWidget(self.lbl_icon)
        top_row.addStretch()
        top_row.addWidget(self.lbl_trend)
        lay.addLayout(top_row)

        # Row 2: Big Value Number
        self.lbl_value = QLabel(value)
        self.lbl_value.setObjectName("kpiCardValue")
        lay.addWidget(self.lbl_value)

        # Row 3: Metric Title
        self.lbl_title = QLabel(title.upper())
        self.lbl_title.setObjectName("kpiCardTitle")
        lay.addWidget(self.lbl_title)

        # Row 4: Subtitle detail
        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setObjectName("kpiCardSub")
        lay.addWidget(self.lbl_sub)

    def _render_icon(self):
        self.lbl_icon.setStyleSheet(f"background-color: {self.badge_bg}; border-radius: 14px;")
        if HAS_QTAWESOME and "." in self.icon_name:
            try:
                pm = qta.icon(self.icon_name, color=self.badge_fg).pixmap(14, 14)
                self.lbl_icon.setPixmap(pm)
                return
            except Exception:
                pass
        self.lbl_icon.setText(self.icon_name)
        self.lbl_icon.setStyleSheet(f"background-color: {self.badge_bg}; color: {self.badge_fg}; border-radius: 14px; font-weight: bold;")

    def _update_trend_style(self, trend_text):
        if not trend_text:
            self.lbl_trend.setVisible(False)
            return

        self.lbl_trend.setVisible(True)
        self.lbl_trend.setText(trend_text)
        if "↑" in trend_text or "+" in trend_text or "100%" in trend_text:
            self.lbl_trend.setStyleSheet("background-color: rgba(16, 185, 129, 0.18); color: #10B981;")
        elif "↓" in trend_text or "-" in trend_text or "SELISIH" in trend_text:
            self.lbl_trend.setStyleSheet("background-color: rgba(239, 68, 68, 0.18); color: #EF4444;")
        else:
            self.lbl_trend.setStyleSheet("background-color: rgba(139, 92, 246, 0.18); color: #8B5CF6;")

    def update_metrics(self, value, subtitle=None, trend_text=None):
        self.lbl_value.setText(str(value))
        if subtitle is not None:
            self.lbl_sub.setText(str(subtitle))
        if trend_text is not None:
            self._update_trend_style(trend_text)


# ==============================================================================
# COMPONENT: VOLATILITY GUIDANCE DIALOG
# ==============================================================================
class VolatilityGuidanceDialog(QDialog):
    """Dialog modal panduan resmi instrumen volatilitas, formula, dan tipologi kuadran."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Panduan Resmi Instrumen Volatilitas & Tipologi Kerawanan — Bawaslu Tona")
        self.resize(840, 620)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        hdr = QFrame()
        hdr.setObjectName("topBar")
        hdr.setAttribute(Qt.WA_StyledBackground, True)
        hdr.setFixedHeight(60)
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(20, 0, 20, 0)

        vl = QVBoxLayout()
        vl.setSpacing(2)
        lbl1 = QLabel("PANDUAN INSTRUMEN INDEKS VOLATILITAS PEMILIH")
        lbl1.setStyleSheet("font-size: 14px; font-weight: 800; color: #FFFFFF;")
        lbl2 = QLabel("Badan Pengawas Pemilihan Umum Kabupaten Tojo Una-Una")
        lbl2.setStyleSheet("font-size: 11px; color: #9C8EB9;")
        vl.addWidget(lbl1)
        vl.addWidget(lbl2)
        hl.addLayout(vl)
        root.addWidget(hdr)

        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(20, 16, 20, 16)
        bl.setSpacing(12)

        txt = QTextEdit()
        txt.setReadOnly(True)
        txt.setFont(QFont("Consolas", 10))
        txt.setPlainText("""1. LATAR BELAKANG & URGENSI INSTRUMEN VOLATILITAS
────────────────────────────────────────────────────────────────────────────────────────
Indikator konvensional 'Pertumbuhan Bersih' (Net Growth = Baru - TMS) sering kali menyamarkan
dinamika nyata di lapangan. Contoh: Kecamatan dengan +400 pemilih baru dan -398 TMS memiliki
pertumbuhan bersih hanya +2 (tampak stagnan di permukaan). Namun sesungguhnya terjadi perputaran
kotor (Gross Churn) sebesar 798 mutasi yang membawa potensi kerawanan data ganda, pemilih di bawah
umur, atau pencoretan hak pilih yang tidak sesuai prosedur.

Oleh karena itu, instrumen Indeks Volatilitas (Gross Churn Rate) digunakan Bawaslu Kabupaten Tojo
Una-Una untuk mendeteksi 'gejolak kependudukan terselubung' yang wajib diprioritaskan dalam uji petik faktual.

2. FORMULA MATEMATIS & INSTRUMEN PENGUKURAN
────────────────────────────────────────────────────────────────────────────────────────
A. Tingkat Volatilitas Mutasi (Gross Churn Rate %):
   Rumus  = [(Pemilih Baru + Pemilih TMS) / Total Pemilih Aktif] × 100%
   Fungsi = Mengukur intensitas perputaran kotor pemilih terhadap total pemilih aktif wilayah.

B. Indeks Aktivitas Pemutakhiran (%):
   Rumus  = [(Pemilih Baru + Pemilih TMS + Pemilih Ubah Data) / Total Pemilih Aktif] × 100%
   Fungsi = Mengukur beban kerja administratif penyelenggara pemilu (KPU/PPK/PPS).

C. Rasio Mutasi (Turnover Inflow/Outflow):
   Rumus  = Pemilih Baru / Pemilih TMS
   Fungsi = Jika > 1.0 berarti ekspansif (arus masuk > keluar); jika < 1.0 berarti wilayah menyusut.

3. MATRIKS 4-KUADRAN TIPOLOGI KERAWANAN WILAYAH & VERDICT PENGAWASAN
────────────────────────────────────────────────────────────────────────────────────────
Sumbu X = Pertumbuhan Bersih (%)   |   Sumbu Y = Laju Volatilitas (%) terhadap Median

KUADRAN 1 (Q1) — EKSPANSIF DINAMIS (Volatilitas Tinggi, Pertumbuhan Positif)
- Karakteristik  : Pertumbuhan pemilih baru jauh lebih deras dibanding TMS.
- Kerawanan      : Potensi pemilih ganda, belum cukup umur, atau reaktivasi anomali.
- VERDICT BAWASLU: Lokus utama uji petik faktual door-to-door dokumen KTP-el / KK pemilih baru.

KUADRAN 2 (Q2) — PEMBERSIHAN AGRESIF (Volatilitas Tinggi, Pertumbuhan Negatif)
- Karakteristik  : Pencoretan TMS berlangsung masif melebihi pemilih baru.
- Kerawanan      : Risiko hilangnya hak pilih (disenfranchisement) tanpa dokumen pendukung autentik.
- VERDICT BAWASLU: Audit investigatif Berita Acara dan dokumen pendukung TMS meninggal/pindah.

KUADRAN 3 (Q3) — EROSI PASIF (Volatilitas Rendah, Pertumbuhan Negatif)
- Karakteristik  : Mutasi rendah namun data terus menyusut perlahan.
- Kerawanan      : Depopulasi, urbanisasi musiman, atau warga enggan melapor kematian/pindah.
- VERDICT BAWASLU: Pengawasan monitoring dan koordinasi bersama aparat desa/kelurahan.

KUADRAN 4 (Q4) — KONSOLIDASI STABIL (Volatilitas Rendah, Pertumbuhan Positif)
- Karakteristik  : Dinamika kependudukan stabil dengan pertumbuhan alami terkendali.
- Kerawanan      : Rendah / minim potensi sengketa.
- VERDICT BAWASLU: Pengawasan berkala sesuai jadwal tahapan standar.

4. DASAR HUKUM REGULASI
────────────────────────────────────────────────────────────────────────────────────────
1. UU No. 7 Tahun 2017 jo. UU No. 7 Tahun 2023 tentang Pemilihan Umum:
   - Pasal 101 huruf a angka 1: Tugas Bawaslu Kab/Kota mengawasi pemutakhiran data pemilih.
   - Pasal 103 huruf b: Wewenang Bawaslu menyampaikan saran perbaikan kepada KPU.
2. Peraturan KPU (PKPU) No. 1 Tahun 2025:
   - Kewajiban pemutakhiran berkala dan pemeliharaan Sidalih secara akuntabel.
3. Peraturan Bawaslu (Perbawaslu) No. 1 Tahun 2025:
   - Dasar pelaksanaan uji petik, analisis komparasi, dan penerbitan rekomendasi tertulis.
""")
        bl.addWidget(txt, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton("Tutup Panduan")
        btn_close.setObjectName("btnPrimary")
        btn_close.setFixedWidth(130)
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
        self.resize(520, 560)
        self.baseline_dict = dict(baseline_dict)
        self.updated_dict   = dict(baseline_dict)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        lbl = QLabel("<b>Sesuaikan Angka Pemilih Awal (Kolom C3 Form A.DPB3):</b><br/>"
                     "<span style='font-size:12px; opacity:0.8;'>Default berpedoman pada BA Rekapitulasi TW II Tahun 2026 (Total: 126.323 pemilih).</span>")
        lbl.setWordWrap(True)
        root.addWidget(lbl)

        self.table = QTableWidget(len(core.DEFAULT_KECAMATAN), 3)
        self.table.setHorizontalHeaderLabels(["No", "Nama Kecamatan", "Pemilih Awal (C3)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(True)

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
        btn_reset = QPushButton("Reset Standar TW2")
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
# JENDELA UTAMA APLIKASI (VERTICAL SIDEBAR + DUAL THEME)
# ==============================================================================
class MainWindowPDPB(QMainWindow):
    """Jendela Utama Dashboard Pengawasan & Studio Analisis PDPB Bawaslu Tojo Una-Una."""

    def __init__(self):
        super().__init__()
        setup_application_fonts()
        self.setWindowTitle("PDPB Bawaslu Tojo Una-Una — Modern Studio Dashboard")
        self.resize(1420, 900)
        self.setMinimumSize(1150, 750)

        # State data & themes
        self.is_dark_mode      = True  # Default to Cyber Obsidian Dark mode as requested
        self.current_file      = ""
        self.parsed_metadata   = {}
        self.extracted_data    = {}
        self.pemilih_awal_dict = {kec: val for kec, val in core.DEFAULT_KECAMATAN}
        self.summary_stats     = {}
        self.timeline_datasets = []
        self.current_time_start_idx = 0
        self.current_time_end_idx   = 0
        self.nav_buttons       = []

        # Native QtChart references
        self.chart_forma_bar   = None
        self.chart_tms_donut   = None
        self.chart_tms_bar     = None
        self.chart_baru_donut  = None
        self.chart_baru_bar    = None
        self.chart_dis_donut   = None
        self.chart_dis_bar     = None
        self.chart_comp_bar    = None
        self.chart_comp_spline = None
        self.chart_vol_qc      = None
        # Baseline entry (TW II)
        base_item = core.synthesize_baseline_summary(self.pemilih_awal_dict, label="Baseline TW II (Juni 2026)")
        self.timeline_datasets.append(base_item)

        self.setAcceptDrops(True)
        self._init_ui()
        self._apply_active_theme()
        self.autoload_initial_file()

    # ──────────────────────────────────────────────────────────────────────────
    # UI INITIALIZATION WITH VERTICAL SIDEBAR
    # ──────────────────────────────────────────────────────────────────────────
    def _init_ui(self):
        central = QWidget()
        central.setObjectName("centralWidget")
        self.setCentralWidget(central)

        main_hlay = QHBoxLayout(central)
        main_hlay.setContentsMargins(0, 0, 0, 0)
        main_hlay.setSpacing(0)

        # 1. Left Sidebar Navigation
        main_hlay.addWidget(self._build_sidebar())

        # 2. Right Workspace (Top Bar + KPI Cards + Stacked Pages)
        right_panel = QWidget()
        right_vlay = QVBoxLayout(right_panel)
        right_vlay.setContentsMargins(0, 0, 0, 0)
        right_vlay.setSpacing(0)

        right_vlay.addWidget(self._build_top_bar())
        right_vlay.addWidget(self._build_kpi_area())

        # Stacked Pages
        self.stacked_pages = QStackedWidget()
        self.stacked_pages.setContentsMargins(18, 10, 18, 14)

        self._setup_page_dashboard()
        self._setup_page_forma()
        self._setup_page_tms()
        self._setup_page_baru_ubah()
        self._setup_page_disabilitas()
        self._setup_page_komparasi()
        self._setup_page_narasi()
        self._setup_page_laporan()

        right_vlay.addWidget(self.stacked_pages, 1)
        main_hlay.addWidget(right_panel, 1)

        self.statusBar().showMessage("Aplikasi siap. Silakan muat berkas Sidalih.")

    # ──────────────────────────────────────────────────────────────────────────
    # 1. LEFT SIDEBAR BUILDER
    # ──────────────────────────────────────────────────────────────────────────
    def _build_sidebar(self):
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setAttribute(Qt.WA_StyledBackground, True)
        sidebar.setFixedWidth(240)

        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(16, 20, 16, 16)
        lay.setSpacing(10)

        # Brand / Logo Header
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)

        diamond_icon = QLabel("◆")
        diamond_icon.setStyleSheet("color: #8B5CF6; font-size: 22px; font-weight: 800;")
        diamond_icon.setFixedWidth(24)

        brand_text_col = QVBoxLayout()
        brand_text_col.setSpacing(1)
        b_title = QLabel("PDPB STUDIO")
        b_title.setObjectName("brandTitle")
        b_sub = QLabel("Bawaslu Tojo Una-Una")
        b_sub.setObjectName("brandSubtitle")
        brand_text_col.addWidget(b_title)
        brand_text_col.addWidget(b_sub)

        brand_row.addWidget(diamond_icon)
        brand_row.addLayout(brand_text_col)
        lay.addLayout(brand_row)

        lay.addSpacing(16)

        # Nav Buttons with crisp vector icons (QtAwesome)
        self.nav_items_data = [
            ("Dashboard",          "fa5s.tachometer-alt", 0),
            ("Form A.DPB3",        "fa5s.table",          1),
            ("Pemilih TMS",        "fa5s.user-slash",     2),
            ("Baru & Ubah",        "fa5s.exchange-alt",   3),
            ("Disabilitas",        "fa5s.wheelchair",     4),
            ("Komparasi & Tren",   "fa5s.chart-line",     5),
            ("Saran Perbaikan",    "fa5s.edit",           6),
            ("Laporan Eksekutif",  "fa5s.file-alt",       7),
        ]

        self.nav_buttons = []
        for label, icon_name, idx in self.nav_items_data:
            btn = QPushButton(f"  {label}")
            btn.setProperty("class", "navBtn")
            btn.setCheckable(True)
            btn.setIcon(get_qta_icon(icon_name, "#A59AC5" if self.is_dark_mode else "#64748B"))
            btn.setIconSize(QSize(16, 16))
            btn.clicked.connect(lambda checked=False, i=idx: self._switch_nav_page(i))
            lay.addWidget(btn)
            self.nav_buttons.append(btn)

        if self.nav_buttons:
            self.nav_buttons[0].setChecked(True)

        lay.addStretch()

        # Tools Section
        btn_baseline = QPushButton("  Pemilih Awal (TW2)")
        btn_baseline.setIcon(get_qta_icon("fa5s.cog", "#A59AC5" if self.is_dark_mode else "#64748B"))
        btn_baseline.setIconSize(QSize(14, 14))
        btn_baseline.clicked.connect(self.open_baseline_dialog)
        lay.addWidget(btn_baseline)

        btn_snap = QPushButton("  Simpan Snapshot (.pdpb)")
        btn_snap.setIcon(get_qta_icon("fa5s.save", "#A59AC5" if self.is_dark_mode else "#64748B"))
        btn_snap.setIconSize(QSize(14, 14))
        btn_snap.clicked.connect(self.save_snapshot_action)
        lay.addWidget(btn_snap)

        lay.addSpacing(6)

        # Bottom Profile Card (JD / BA style)
        prof_card = QFrame()
        prof_card.setObjectName("sidebarProfile")
        prof_card.setAttribute(Qt.WA_StyledBackground, True)
        prof_lay = QHBoxLayout(prof_card)
        prof_lay.setContentsMargins(8, 8, 8, 8)
        prof_lay.setSpacing(10)

        avatar = QLabel("BA")
        avatar.setObjectName("profileAvatar")
        avatar.setFixedSize(32, 32)
        avatar.setAlignment(Qt.AlignCenter)

        p_info = QVBoxLayout()
        p_info.setSpacing(1)
        p_name = QLabel("Bawaslu Tona")
        p_name.setObjectName("profileName")
        p_role = QLabel("Tim Pengawas PDPB")
        p_role.setObjectName("profileRole")
        p_info.addWidget(p_name)
        p_info.addWidget(p_role)

        prof_lay.addWidget(avatar)
        prof_lay.addLayout(p_info)
        lay.addWidget(prof_card)

        return sidebar

    def _update_sidebar_icons(self):
        curr_idx = self.stacked_pages.currentIndex()
        for idx, btn in enumerate(self.nav_buttons):
            if idx < len(self.nav_items_data):
                label, icon_name, _ = self.nav_items_data[idx]
                is_active = (idx == curr_idx)
                if self.is_dark_mode:
                    col = "#FFFFFF" if is_active else "#A59AC5"
                else:
                    col = "#1E40AF" if is_active else "#64748B"
                btn.setIcon(get_qta_icon(icon_name, col))
                btn.setIconSize(QSize(16, 16))

    def _switch_nav_page(self, index):
        self.stacked_pages.setCurrentIndex(index)
        for i, b in enumerate(self.nav_buttons):
            b.setChecked(i == index)

        nav_names = [
            "Dashboard / Overview", "Form A.DPB3 / Rekapitulasi",
            "Pemilih TMS / Rincian 9 Kategori", "Pemilih Baru & Ubah / Mutasi Masuk",
            "Ragam Disabilitas / 6 Kategori", "Komparasi & Tren / Multi-Periode Timeline",
            "Saran Perbaikan / Rekomendasi", "Laporan Analisis Eksekutif / Dokumen Resmi"
        ]
        if 0 <= index < len(nav_names):
            self.lbl_breadcrumb_current.setText(nav_names[index])
        self._update_sidebar_icons()

    def _update_segmented_buttons(self):
        fg_act = "#FFFFFF"
        fg_inact = "#A59AC5" if self.is_dark_mode else "#64748B"

        if hasattr(self, 'stack_forma') and hasattr(self, 'btn_forma_view_tbl'):
            is_tbl = self.stack_forma.currentIndex() == 0
            self.btn_forma_view_tbl.setChecked(is_tbl)
            self.btn_forma_view_chart.setChecked(not is_tbl)
            self.btn_forma_view_tbl.setIcon(get_qta_icon("fa5s.table", fg_act if is_tbl else fg_inact))
            self.btn_forma_view_chart.setIcon(get_qta_icon("fa5s.chart-bar", fg_act if not is_tbl else fg_inact))

        if hasattr(self, 'stack_tms') and hasattr(self, 'btn_tms_view_tbl'):
            is_tbl = self.stack_tms.currentIndex() == 0
            self.btn_tms_view_tbl.setChecked(is_tbl)
            self.btn_tms_view_chart.setChecked(not is_tbl)
            self.btn_tms_view_tbl.setIcon(get_qta_icon("fa5s.table", fg_act if is_tbl else fg_inact))
            self.btn_tms_view_chart.setIcon(get_qta_icon("fa5s.chart-pie", fg_act if not is_tbl else fg_inact))

        if hasattr(self, 'stack_baru') and hasattr(self, 'btn_baru_view_tbl'):
            is_tbl = self.stack_baru.currentIndex() == 0
            self.btn_baru_view_tbl.setChecked(is_tbl)
            self.btn_baru_view_chart.setChecked(not is_tbl)
            self.btn_baru_view_tbl.setIcon(get_qta_icon("fa5s.table", fg_act if is_tbl else fg_inact))
            self.btn_baru_view_chart.setIcon(get_qta_icon("fa5s.exchange-alt", fg_act if not is_tbl else fg_inact))

        if hasattr(self, 'stack_dis') and hasattr(self, 'btn_dis_view_tbl'):
            is_tbl = self.stack_dis.currentIndex() == 0
            self.btn_dis_view_tbl.setChecked(is_tbl)
            self.btn_dis_view_chart.setChecked(not is_tbl)
            self.btn_dis_view_tbl.setIcon(get_qta_icon("fa5s.table", fg_act if is_tbl else fg_inact))
            self.btn_dis_view_chart.setIcon(get_qta_icon("fa5s.wheelchair", fg_act if not is_tbl else fg_inact))

    def _switch_forma_view(self, idx):
        if hasattr(self, 'stack_forma'):
            self.stack_forma.setCurrentIndex(idx)
            self._update_segmented_buttons()

    def _switch_tms_view(self, idx):
        if hasattr(self, 'stack_tms'):
            self.stack_tms.setCurrentIndex(idx)
            self._update_segmented_buttons()

    def _switch_baru_view(self, idx):
        if hasattr(self, 'stack_baru'):
            self.stack_baru.setCurrentIndex(idx)
            self._update_segmented_buttons()

    def _switch_dis_view(self, idx):
        if hasattr(self, 'stack_dis'):
            self.stack_dis.setCurrentIndex(idx)
            self._update_segmented_buttons()

    # ──────────────────────────────────────────────────────────────────────────
    # 2. TOP BAR BUILDER
    # ──────────────────────────────────────────────────────────────────────────
    def _build_top_bar(self):
        bar = QFrame()
        bar.setObjectName("topBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bar.setFixedHeight(60)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(20, 0, 20, 0)
        lay.setSpacing(14)

        # Breadcrumbs
        bc_lay = QVBoxLayout()
        bc_lay.setSpacing(1)
        lbl_bc = QLabel("PDPB Bawaslu Tojo Una-Una")
        lbl_bc.setObjectName("breadcrumbText")
        self.lbl_breadcrumb_current = QLabel("Dashboard / Overview")
        self.lbl_breadcrumb_current.setObjectName("breadcrumbCurrent")
        bc_lay.addWidget(lbl_bc)
        bc_lay.addWidget(self.lbl_breadcrumb_current)
        lay.addLayout(bc_lay)

        lay.addStretch()

        # File indicator & Picker
        self.txt_file = QLineEdit()
        self.txt_file.setReadOnly(True)
        self.txt_file.setPlaceholderText("Pilih atau seret berkas Sidalih (.mhtml)...")
        self.txt_file.setFixedWidth(280)
        self.txt_file.setFixedHeight(34)
        lay.addWidget(self.txt_file)

        btn_browse = QPushButton("  Pilih Berkas...")
        btn_browse.setIcon(get_qta_icon("fa5s.folder-open", "#FFFFFF"))
        btn_browse.setObjectName("btnPrimary")
        btn_browse.setFixedHeight(34)
        btn_browse.clicked.connect(self.browse_file)
        lay.addWidget(btn_browse)

        # Audit Badge
        self.lbl_audit_badge = QLabel("MENUNGGU BERKAS")
        self.lbl_audit_badge.setAutoFillBackground(True)
        self.lbl_audit_badge.setAlignment(Qt.AlignCenter)
        self.lbl_audit_badge.setFixedHeight(32)
        self._apply_badge_style("neutral")
        lay.addWidget(self.lbl_audit_badge)

        # Theme Toggle Button
        self.btn_theme = QPushButton("  Light Mode")
        self.btn_theme.setIcon(get_qta_icon("fa5s.sun", "#FBBF24"))
        self.btn_theme.setObjectName("btnThemeToggle")
        self.btn_theme.setFixedHeight(34)
        self.btn_theme.clicked.connect(self.toggle_theme)
        lay.addWidget(self.btn_theme)

        return bar

    def _apply_badge_style(self, status):
        if status == "success":
            bg = "#059669"
            txt_color = "#FFFFFF"
        elif status == "danger":
            bg = "#DC2626"
            txt_color = "#FFFFFF"
        else:
            bg = "#475569"
            txt_color = "#FFFFFF"

        self.lbl_audit_badge.setStyleSheet(f"""
            background-color: {bg};
            color: {txt_color};
            font-weight: 800;
            font-size: 11px;
            padding: 5px 14px;
            border-radius: 12px;
            border: 1px solid rgba(255, 255, 255, 0.25);
        """)

    def toggle_theme(self):
        self.is_dark_mode = not self.is_dark_mode
        self._apply_active_theme()

    def _apply_active_theme(self):
        app = QApplication.instance()
        if self.is_dark_mode:
            app.setStyleSheet(DARK_OBSIDIAN_QSS)
            self.btn_theme.setText("  Light Mode")
            self.btn_theme.setIcon(get_qta_icon("fa5s.sun", "#FBBF24"))
            configure_matplotlib_theme(dark_mode=True)
        else:
            app.setStyleSheet(LIGHT_APPLE_QSS)
            self.btn_theme.setText("  Dark Mode")
            self.btn_theme.setIcon(get_qta_icon("fa5s.moon", "#475569"))
            configure_matplotlib_theme(dark_mode=False)

        if hasattr(self, '_update_sidebar_icons'):
            self._update_sidebar_icons()
        if hasattr(self, '_update_segmented_buttons'):
            self._update_segmented_buttons()

        # Re-render charts & tables to apply colors
        self._render_dashboard_charts()
        self._render_forma_charts()
        self._render_tms_charts()
        self._render_baru_charts()
        self._render_disabilitas_charts()
        if hasattr(self, 'axes_comp') and self.axes_comp is not None:
            self.run_comparison_analysis()

    # ──────────────────────────────────────────────────────────────────────────
    # 3. KPI CARDS ROW BUILDER
    # ──────────────────────────────────────────────────────────────────────────
    def _build_kpi_area(self):
        area = QWidget()
        area.setFixedHeight(116)
        lay = QHBoxLayout(area)
        lay.setContentsMargins(18, 4, 18, 6)
        lay.setSpacing(10)

        # 6 Cards styled with circular avatar icon badges
        self.kpi_aktif = ModernKPICardQt("Total Pemilih Aktif", "—", "Lk: — | Pr: — (— TPS)", "fa5s.users", "#3B0764", "#C084FC", "Aktif")
        self.kpi_baru  = ModernKPICardQt("Pemilih Baru",        "—", "Mutasi Masuk Periode Ini",  "fa5s.user-plus", "#064E3B", "#34D399", "↑ Baru")
        self.kpi_tms   = ModernKPICardQt("Pemilih TMS",         "—", "Meninggal / Pindah / Ganda", "fa5s.user-minus", "#831843", "#F472B6", "↓ TMS")
        self.kpi_ubah  = ModernKPICardQt("Ubah Elemen Data",    "—", "Pemutakhiran Administrasi",  "fa5s.user-edit", "#78350F", "#FBBF24", "Dinamika")
        self.kpi_audit = ModernKPICardQt("Rekonsiliasi BA–KPU", "—", "BA: — vs Sidalih: —",      "fa5s.balance-scale", "#1E3A8A", "#60A5FA", "100% Klop")
        self.kpi_dis   = ModernKPICardQt("Pemilih Disabilitas", "—", "Prevalensi Inklusi: —",     "fa5s.wheelchair", "#312E81", "#818CF8", "Inklusi")

        for card in [self.kpi_aktif, self.kpi_baru, self.kpi_tms,
                     self.kpi_ubah, self.kpi_audit, self.kpi_dis]:
            lay.addWidget(card)

        return area

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 0: DASHBOARD VISUALISASI
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_dashboard(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Toolbar filter controls
        tb = QWidget()
        tb.setObjectName("dashboardToolbar")
        tb.setAttribute(Qt.WA_StyledBackground, True)
        tb_lay = QHBoxLayout(tb)
        tb_lay.setContentsMargins(12, 8, 12, 8)
        tb_lay.setSpacing(12)

        lbl_view = QLabel("<b>Sudut Pandang Analisis:</b>")
        tb_lay.addWidget(lbl_view)

        self.combo_view = QComboBox()
        self.combo_view.addItems([
            "1. ✨ Cyber Spline & Donut Dashboard (Native QtCharts)",
            "2. ✨ Disparitas Gender per Wilayah (Native QtCharts)",
            "3. ✨ Dinamika Arus Masuk vs Keluar: Baru & TMS (Native QtCharts)",
            "4. ✨ Kepadatan Pemilih per TPS & Kerawanan (Native QtCharts)",
            "5. 📊 Sudut Pandang Matplotlib 4-Panel (Audit Teknis Lengkap)",
        ])
        self.combo_view.currentIndexChanged.connect(self._render_dashboard_charts)
        tb_lay.addWidget(self.combo_view, 3)

        lbl_kec = QLabel("<b>Wilayah:</b>")
        tb_lay.addWidget(lbl_kec)

        self.combo_slicer = QComboBox()
        self.combo_slicer.addItem("Semua Kecamatan (Kabupaten)")
        for kec, _ in core.DEFAULT_KECAMATAN:
            self.combo_slicer.addItem(kec)
        self.combo_slicer.currentIndexChanged.connect(self._render_dashboard_charts)
        tb_lay.addWidget(self.combo_slicer, 2)

        tb_lay.addStretch()

        btn_guidance = QPushButton("📘 Panduan Volatilitas")
        btn_guidance.setFixedHeight(32)
        btn_guidance.clicked.connect(self.show_volatility_guidance_dialog)
        tb_lay.addWidget(btn_guidance)

        btn_png = QPushButton("📷 Simpan Gambar (PNG)")
        btn_png.setFixedHeight(32)
        btn_png.clicked.connect(self.export_dashboard_png)
        tb_lay.addWidget(btn_png)

        lay.addWidget(tb)

        # Stacked Widget for Dashboard Charts: Matplotlib vs Native QtCharts
        self.dash_chart_stack = QStackedWidget()
        self.dash_chart_stack.setFixedHeight(275)

        # Canvas Matplotlib 4-Sudut (Index 0)
        self.fig, self.axes = plt.subplots(2, 2, figsize=(12, 6.5))
        self.canvas_dash = FigureCanvas(self.fig)
        self.canvas_dash.setStyleSheet("border-radius: 12px;")
        self.dash_chart_stack.addWidget(self.canvas_dash)

        # Native QtCharts Cyber Dashboard (Index 1)
        self.widget_qtcharts = QWidget()
        qc_lay = QHBoxLayout(self.widget_qtcharts)
        qc_lay.setContentsMargins(0, 0, 0, 0)
        qc_lay.setSpacing(12)

        self.chart_spline = QChart() if HAS_QTCHARTS else None
        self.chart_donut  = QChart() if HAS_QTCHARTS else None
        if HAS_QTCHARTS:
            self.view_spline = QChartView(self.chart_spline)
            self.view_spline.setRenderHint(QPainter.Antialiasing)
            self.view_spline.setStyleSheet("border-radius: 12px;")
            qc_lay.addWidget(self.view_spline, 6)

            self.view_donut = QChartView(self.chart_donut)
            self.view_donut.setRenderHint(QPainter.Antialiasing)
            self.view_donut.setStyleSheet("border-radius: 12px;")
            qc_lay.addWidget(self.view_donut, 4)
        else:
            lbl_no_qc = QLabel("PySide6.QtCharts belum terpasang.")
            qc_lay.addWidget(lbl_no_qc)

        self.dash_chart_stack.addWidget(self.widget_qtcharts)
        lay.addWidget(self.dash_chart_stack)

        # Executive Summary Table (Like "Recent Transactions" in reference mockup)
        card_dash_table = QFrame()
        card_dash_table.setObjectName("dashboardToolbar")
        card_dash_table.setAttribute(Qt.WA_StyledBackground, True)
        cd_lay = QVBoxLayout(card_dash_table)
        cd_lay.setContentsMargins(14, 8, 14, 8)
        cd_lay.setSpacing(6)

        cd_hdr = QHBoxLayout()
        cd_title = QLabel("<b>📋 Ringkasan Cepat Rekapitulasi Wilayah & Status Audit Pasca-Pleno</b>")
        cd_hdr.addWidget(cd_title)
        cd_hdr.addStretch()
        lbl_hint = QLabel("<i>*Pilih wilayah pada filter toolbar untuk fokus per kecamatan</i>")
        lbl_hint.setObjectName("kpiCardSub")
        cd_hdr.addWidget(lbl_hint)
        cd_lay.addLayout(cd_hdr)

        self.table_dash_summary = QTableWidget()
        self.table_dash_summary.setColumnCount(8)
        self.table_dash_summary.setHorizontalHeaderLabels([
            "No", "Nama Kecamatan", "Pemilih Awal", "Total TMS (-)", "Total Baru (+)",
            "Sidalih KPU", "Jumlah TPS", "Status Rekonsiliasi"
        ])
        self.table_dash_summary.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_dash_summary.setAlternatingRowColors(True)
        self.table_dash_summary.verticalHeader().setVisible(False)
        self.table_dash_summary.setShowGrid(True)
        cd_lay.addWidget(self.table_dash_summary, 1)

        lay.addWidget(card_dash_table, 1)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 1: RINGKASAN FORM A.DPB3
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_forma(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Top export bar
        bar = QWidget()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        lbl = QLabel("<b>Tabel Formulir Model A.DPB3 — Berita Acara Rekapitulasi PDPB</b>")
        bl.addWidget(lbl)
        bl.addStretch()

        # Segmented view switch buttons
        self.btn_forma_view_tbl = QPushButton("  Tabel Form A.DPB3 (Utama)")
        self.btn_forma_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_forma_view_tbl.setCheckable(True)
        self.btn_forma_view_tbl.setChecked(True)
        self.btn_forma_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_forma_view_chart = QPushButton("  Grafik Disparitas (Visual)")
        self.btn_forma_view_chart.setProperty("class", "segmentedBtn")
        self.btn_forma_view_chart.setCheckable(True)
        self.btn_forma_view_chart.setIcon(get_qta_icon("fa5s.chart-bar", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_forma_view_tbl.clicked.connect(lambda: self._switch_forma_view(0))
        self.btn_forma_view_chart.clicked.connect(lambda: self._switch_forma_view(1))

        bl.addWidget(self.btn_forma_view_tbl)
        bl.addWidget(self.btn_forma_view_chart)

        btn_excel = QPushButton("📊 Ekspor Lengkap ke Excel")
        btn_excel.setObjectName("btnSuccess")
        btn_excel.setFixedHeight(30)
        btn_excel.clicked.connect(self.export_excel_action)
        bl.addWidget(btn_excel)
        lay.addWidget(bar)

        # Stacked Container for Table vs Chart
        self.stack_forma = QStackedWidget()

        # View 0: Full-Height Clean Data Table (Default)
        self.table_forma = QTableWidget()
        self.table_forma.setColumnCount(10)
        self.table_forma.setHorizontalHeaderLabels([
            "No", "Nama Kecamatan", "Pemilih Awal (C3)", "Total TMS", "Total Baru",
            "Hasil BA (C3-TMS+Baru)", "Sidalih KPU", "Selisih (+/-)", "Jumlah TPS", "Disabilitas"
        ])
        self.table_forma.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_forma.setAlternatingRowColors(True)
        self.table_forma.verticalHeader().setVisible(False)
        self.table_forma.setShowGrid(True)
        self.stack_forma.addWidget(self.table_forma)

        # View 1: Native QtChart View (Visual Analysis)
        self.widget_forma_chart = QWidget()
        fcl = QVBoxLayout(self.widget_forma_chart)
        fcl.setContentsMargins(0, 0, 0, 0)
        self.chart_forma_bar = QChart() if HAS_QTCHARTS else None
        if HAS_QTCHARTS:
            self.view_forma_bar = QChartView(self.chart_forma_bar)
            self.view_forma_bar.setRenderHint(QPainter.Antialiasing)
            self.view_forma_bar.setStyleSheet("border-radius: 12px;")
            fcl.addWidget(self.view_forma_bar)
        self.stack_forma.addWidget(self.widget_forma_chart)

        lay.addWidget(self.stack_forma, 1)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 2: PEMILIH TMS
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_tms(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Top bar
        bar = QWidget()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        lbl = QLabel("<b>Visualisasi & Rekapitulasi Rincian Pemilih Tidak Memenuhi Syarat (TMS)</b>")
        bl.addWidget(lbl)
        # Segmented view switch buttons
        self.btn_tms_view_tbl = QPushButton("  Tabel Rincian 10 Kategori (Utama)")
        self.btn_tms_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_tms_view_tbl.setCheckable(True)
        self.btn_tms_view_tbl.setChecked(True)
        self.btn_tms_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_tms_view_chart = QPushButton("  Grafik Analisis TMS (Visual)")
        self.btn_tms_view_chart.setProperty("class", "segmentedBtn")
        self.btn_tms_view_chart.setCheckable(True)
        self.btn_tms_view_chart.setIcon(get_qta_icon("fa5s.chart-pie", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_tms_view_tbl.clicked.connect(lambda: self._switch_tms_view(0))
        self.btn_tms_view_chart.clicked.connect(lambda: self._switch_tms_view(1))

        bl.addWidget(self.btn_tms_view_tbl)
        bl.addWidget(self.btn_tms_view_chart)
        lay.addWidget(bar)

        # Stacked Container for Table vs Charts
        self.stack_tms = QStackedWidget()

        # View 0: Full-Height Clean Data Table (Default)
        self.table_tms = QTableWidget()
        self.table_tms.setColumnCount(11)
        self.table_tms.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Meninggal", "Ganda", "Di Bawah Umur",
            "Pindah Domisili", "WNA", "TNI", "Polri", "TPS Tidak Sesuai", "Total TMS"
        ])
        self.table_tms.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_tms.setAlternatingRowColors(True)
        self.table_tms.verticalHeader().setVisible(False)
        self.table_tms.setShowGrid(True)
        self.stack_tms.addWidget(self.table_tms)

        # View 1: Native QtCharts (Donut + Bar)
        self.widget_tms_charts = QWidget()
        tms_c_lay = QHBoxLayout(self.widget_tms_charts)
        tms_c_lay.setContentsMargins(0, 0, 0, 0)
        tms_c_lay.setSpacing(12)

        self.chart_tms_donut = QChart() if HAS_QTCHARTS else None
        self.chart_tms_bar   = QChart() if HAS_QTCHARTS else None
        if HAS_QTCHARTS:
            self.view_tms_donut = QChartView(self.chart_tms_donut)
            self.view_tms_donut.setRenderHint(QPainter.Antialiasing)
            self.view_tms_donut.setStyleSheet("border-radius: 12px;")
            tms_c_lay.addWidget(self.view_tms_donut, 4)

            self.view_tms_bar = QChartView(self.chart_tms_bar)
            self.view_tms_bar.setRenderHint(QPainter.Antialiasing)
            self.view_tms_bar.setStyleSheet("border-radius: 12px;")
            tms_c_lay.addWidget(self.view_tms_bar, 6)

        self.stack_tms.addWidget(self.widget_tms_charts)

        lay.addWidget(self.stack_tms, 1)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 3: BARU & UBAH DATA
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_baru_ubah(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Top bar
        bar = QWidget()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        lbl = QLabel("<b>Visualisasi & Rekapitulasi Pemilih Baru dan Pemutakhiran Data (Ubah)</b>")
        bl.addWidget(lbl)
        # Segmented view switch buttons
        self.btn_baru_view_tbl = QPushButton("  Tabel Mutasi Pemilih (Utama)")
        self.btn_baru_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_baru_view_tbl.setCheckable(True)
        self.btn_baru_view_tbl.setChecked(True)
        self.btn_baru_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_baru_view_chart = QPushButton("  Grafik Komposisi Mutasi (Visual)")
        self.btn_baru_view_chart.setProperty("class", "segmentedBtn")
        self.btn_baru_view_chart.setCheckable(True)
        self.btn_baru_view_chart.setIcon(get_qta_icon("fa5s.exchange-alt", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_baru_view_tbl.clicked.connect(lambda: self._switch_baru_view(0))
        self.btn_baru_view_chart.clicked.connect(lambda: self._switch_baru_view(1))

        bl.addWidget(self.btn_baru_view_tbl)
        bl.addWidget(self.btn_baru_view_chart)
        lay.addWidget(bar)

        # Stacked Container for Table vs Charts
        self.stack_baru = QStackedWidget()

        # View 0: Full-Height Clean Data Table (Default)
        self.table_baru = QTableWidget()
        self.table_baru.setColumnCount(8)
        self.table_baru.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Baru Lk", "Baru Pr", "Total Baru", "Ubah Lk", "Ubah Pr", "Total Ubah"
        ])
        self.table_baru.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_baru.setAlternatingRowColors(True)
        self.table_baru.verticalHeader().setVisible(False)
        self.table_baru.setShowGrid(True)
        self.stack_baru.addWidget(self.table_baru)

        # View 1: Native QtCharts (Donut + Bar)
        self.widget_baru_charts = QWidget()
        baru_c_lay = QHBoxLayout(self.widget_baru_charts)
        baru_c_lay.setContentsMargins(0, 0, 0, 0)
        baru_c_lay.setSpacing(12)

        self.chart_baru_donut = QChart() if HAS_QTCHARTS else None
        self.chart_baru_bar   = QChart() if HAS_QTCHARTS else None
        if HAS_QTCHARTS:
            self.view_baru_donut = QChartView(self.chart_baru_donut)
            self.view_baru_donut.setRenderHint(QPainter.Antialiasing)
            self.view_baru_donut.setStyleSheet("border-radius: 12px;")
            baru_c_lay.addWidget(self.view_baru_donut, 4)

            self.view_baru_bar = QChartView(self.chart_baru_bar)
            self.view_baru_bar.setRenderHint(QPainter.Antialiasing)
            self.view_baru_bar.setStyleSheet("border-radius: 12px;")
            baru_c_lay.addWidget(self.view_baru_bar, 6)

        self.stack_baru.addWidget(self.widget_baru_charts)

        lay.addWidget(self.stack_baru, 1)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 4: RAGAM DISABILITAS
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_disabilitas(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Top bar
        bar = QWidget()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        lbl = QLabel("<b>Visualisasi & Rekapitulasi Ragam Pemilih Disabilitas Terdaftar</b>")
        bl.addWidget(lbl)
        # Segmented view switch buttons
        self.btn_dis_view_tbl = QPushButton("  Tabel 6 Ragam Disabilitas (Utama)")
        self.btn_dis_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_dis_view_tbl.setCheckable(True)
        self.btn_dis_view_tbl.setChecked(True)
        self.btn_dis_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_dis_view_chart = QPushButton("  Grafik Prevalensi Disabilitas (Visual)")
        self.btn_dis_view_chart.setProperty("class", "segmentedBtn")
        self.btn_dis_view_chart.setCheckable(True)
        self.btn_dis_view_chart.setIcon(get_qta_icon("fa5s.wheelchair", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_dis_view_tbl.clicked.connect(lambda: self._switch_dis_view(0))
        self.btn_dis_view_chart.clicked.connect(lambda: self._switch_dis_view(1))

        bl.addWidget(self.btn_dis_view_tbl)
        bl.addWidget(self.btn_dis_view_chart)
        lay.addWidget(bar)

        # Stacked Container for Table vs Charts
        self.stack_dis = QStackedWidget()

        # View 0: Full-Height Clean Data Table (Default)
        self.table_dis = QTableWidget()
        self.table_dis.setColumnCount(9)
        self.table_dis.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Fisik", "Intelektual", "Mental", "Wicara", "Rungu", "Netra", "Total Disabilitas"
        ])
        self.table_dis.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_dis.setAlternatingRowColors(True)
        self.table_dis.verticalHeader().setVisible(False)
        self.table_dis.setShowGrid(True)
        self.stack_dis.addWidget(self.table_dis)

        # View 1: Native QtCharts (Donut + Bar)
        self.widget_dis_charts = QWidget()
        dis_c_lay = QHBoxLayout(self.widget_dis_charts)
        dis_c_lay.setContentsMargins(0, 0, 0, 0)
        dis_c_lay.setSpacing(12)

        self.chart_dis_donut = QChart() if HAS_QTCHARTS else None
        self.chart_dis_bar   = QChart() if HAS_QTCHARTS else None
        if HAS_QTCHARTS:
            self.view_dis_donut = QChartView(self.chart_dis_donut)
            self.view_dis_donut.setRenderHint(QPainter.Antialiasing)
            self.view_dis_donut.setStyleSheet("border-radius: 12px;")
            dis_c_lay.addWidget(self.view_dis_donut, 5)

            self.view_dis_bar = QChartView(self.chart_dis_bar)
            self.view_dis_bar.setRenderHint(QPainter.Antialiasing)
            self.view_dis_bar.setStyleSheet("border-radius: 12px;")
            dis_c_lay.addWidget(self.view_dis_bar, 5)

        self.stack_dis.addWidget(self.widget_dis_charts)

        lay.addWidget(self.stack_dis, 1)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 5: KOMPARASI & TREN (MULTI-PERIODE TIMELINE REPOSITORY & PREDIKSI)
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_komparasi(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # 1. Pustaka Berkas & Timeline Multi-Periode
        repo_card = QFrame()
        repo_card.setObjectName("dashboardToolbar")
        repo_card.setAttribute(Qt.WA_StyledBackground, True)
        rc_lay = QVBoxLayout(repo_card)
        rc_lay.setContentsMargins(12, 6, 12, 6)
        rc_lay.setSpacing(5)

        # Baris Tombol Aksi Pustaka
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        lbl_repo_hdr = QLabel("<b>Pustaka Berkas & Timeline Multi-Periode (Deret Waktu Berkelanjutan)</b>")
        btn_row.addWidget(lbl_repo_hdr)
        btn_row.addStretch()

        self.btn_comp_add = QPushButton("  Tambah Berkas...")
        self.btn_comp_add.setIcon(get_qta_icon("fa5s.plus-circle", "#8B5CF6" if self.is_dark_mode else "#0F2C59"))
        self.btn_comp_add.clicked.connect(self.add_timeline_files_dialog)
        btn_row.addWidget(self.btn_comp_add)

        self.btn_comp_scan = QPushButton("  Pindai Folder Sidalih")
        self.btn_comp_scan.setIcon(get_qta_icon("fa5s.search", "#06B6D4" if self.is_dark_mode else "#0288D1"))
        self.btn_comp_scan.clicked.connect(lambda: self.scan_folder_for_sidalih(notify=True))
        btn_row.addWidget(self.btn_comp_scan)

        self.btn_comp_base = QPushButton("  Muat Ulang Baseline BA")
        self.btn_comp_base.setIcon(get_qta_icon("fa5s.sync-alt", "#10B981" if self.is_dark_mode else "#15803D"))
        self.btn_comp_base.clicked.connect(self.ensure_baseline_in_timeline)
        btn_row.addWidget(self.btn_comp_base)

        self.btn_comp_del = QPushButton("  Hapus Periode")
        self.btn_comp_del.setIcon(get_qta_icon("fa5s.trash-alt", "#F43F5E" if self.is_dark_mode else "#DC2626"))
        self.btn_comp_del.clicked.connect(self.remove_selected_timeline_item)
        btn_row.addWidget(self.btn_comp_del)

        rc_lay.addLayout(btn_row)

        # Tabel Repositori Timeline (8 kolom) - Compact 2-3 baris seperti versi legacy
        self.table_timeline_repo = QTableWidget()
        self.table_timeline_repo.setColumnCount(8)
        self.table_timeline_repo.setHorizontalHeaderLabels([
            "No", "Label Periode", "Total Pemilih", "Pemilih Baru", "Pemilih TMS", "Disabilitas", "TPS", "Nama Berkas"
        ])
        self.table_timeline_repo.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_timeline_repo.horizontalHeader().setSectionResizeMode(7, QHeaderView.Stretch)
        self.table_timeline_repo.verticalHeader().setVisible(False)
        self.table_timeline_repo.setAlternatingRowColors(True)
        self.table_timeline_repo.setFixedHeight(68)
        self.table_timeline_repo.setSelectionBehavior(QTableWidget.SelectRows)
        self.table_timeline_repo.setSelectionMode(QTableWidget.SingleSelection)
        rc_lay.addWidget(self.table_timeline_repo)

        # Baris Rentang Analisis & Eksekusi
        range_row = QHBoxLayout()
        range_row.setSpacing(10)

        lbl_range = QLabel("<b>📅 Rentang Analisis:</b>")
        range_row.addWidget(lbl_range)

        range_row.addWidget(QLabel("Mulai Periode:"))
        self.combo_comp_time_start = QComboBox()
        self.combo_comp_time_start.currentIndexChanged.connect(self.on_comp_timeline_changed)
        range_row.addWidget(self.combo_comp_time_start, 2)

        range_row.addWidget(QLabel("Sampai Periode:"))
        self.combo_comp_time_end = QComboBox()
        self.combo_comp_time_end.currentIndexChanged.connect(self.on_comp_timeline_changed)
        range_row.addWidget(self.combo_comp_time_end, 2)

        range_row.addWidget(QLabel("Pilihan Cepat:"))
        self.combo_comp_preset = QComboBox()
        self.combo_comp_preset.addItems(["Semua Periode", "2 Periode Terakhir", "Baseline vs Terkini"])
        self.combo_comp_preset.currentIndexChanged.connect(self.on_timeline_preset_changed)
        range_row.addWidget(self.combo_comp_preset, 1)

        btn_run = QPushButton("  Jalankan Analisis")
        btn_run.setIcon(get_qta_icon("fa5s.bolt", "#FFFFFF"))
        btn_run.setObjectName("btnPrimary")
        btn_run.setFixedHeight(30)
        btn_run.clicked.connect(self.run_comparison_analysis)
        range_row.addWidget(btn_run)

        rc_lay.addLayout(range_row)
        lay.addWidget(repo_card)

        # 2. Enam Kartu Metrik Delta & Proyeksi (Compact & Elegant)
        cards_widget = QWidget()
        cards_lay = QHBoxLayout(cards_widget)
        cards_lay.setContentsMargins(0, 0, 0, 0)
        cards_lay.setSpacing(8)

        self.kpi_c_aktif = ModernKPICardQt("Pertumbuhan Bersih", "0", "TW Awal → TW Lanjutan", "fa5s.chart-line", "#1E1B4B", "#818CF8", "Net Growth")
        self.kpi_c_rate  = ModernKPICardQt("Laju Kuartalan", "0.00%", "Pertumbuhan CQGR", "fa5s.percentage", "#0C4A6E", "#38BDF8", "CQGR")
        self.kpi_c_baru  = ModernKPICardQt("Pemilih Baru", "0", "Penambahan Periode", "fa5s.user-plus", "#064E3B", "#34D399", "Inflow")
        self.kpi_c_tms   = ModernKPICardQt("Pemilih TMS", "0", "Pengurangan Periode", "fa5s.user-minus", "#831843", "#F472B6", "Outflow")
        self.kpi_c_proj  = ModernKPICardQt("Proyeksi (T+1)", "0", "Skenario Realistis OLS", "fa5s.magic", "#3B0764", "#C084FC", "T+1")
        self.kpi_c_tps   = ModernKPICardQt("Titik Kritis TPS", "Aman", "Ambang >500 Pemilih", "fa5s.exclamation-triangle", "#78350F", "#FBBF24", "Beban TPS")

        for c in [self.kpi_c_aktif, self.kpi_c_rate, self.kpi_c_baru,
                  self.kpi_c_tms, self.kpi_c_proj, self.kpi_c_tps]:
            c.setFixedHeight(94)
            cards_lay.addWidget(c)
        lay.addWidget(cards_widget)

        # 3. Inner Tabs: Tabel, Grafik, Volatilitas, Narasi
        self.inner_comp_tabs = QTabWidget()
        lay.addWidget(self.inner_comp_tabs, 1)

        # Sub-tab 0: Tabel Komparasi Wilayah
        tab_tabel_w = QWidget()
        ttl = QVBoxLayout(tab_tabel_w)
        ttl.setContentsMargins(6, 6, 6, 6)

        self.table_comp = QTableWidget()
        self.table_comp.setColumnCount(15)
        self.table_comp.setHorizontalHeaderLabels([
            "Kecamatan", "Aktif Basis", "Aktif Lanjutan", "Perubahan (±)", "Laju (%)",
            "Baru Basis", "Baru Lanjutan", "TMS Basis", "TMS Lanjutan",
            "Disabilitas Basis", "Disabilitas Lanjutan", "TPS", "Rata2 TPS Basis", "Rata2 TPS Lanjutan", "Status"
        ])
        self.table_comp.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table_comp.verticalHeader().setVisible(False)
        self.table_comp.setAlternatingRowColors(True)
        ttl.addWidget(self.table_comp)
        self.inner_comp_tabs.addTab(tab_tabel_w, get_qta_icon("fa5s.table", "#8B5CF6" if self.is_dark_mode else "#0F2C59"), "Tabel Komparasi Wilayah")

        # Sub-tab 1: Grafik Komparasi & Proyeksi Tren
        tab_grafik_w = QWidget()
        tgl = QVBoxLayout(tab_grafik_w)
        tgl.setContentsMargins(6, 6, 6, 6)
        tgl.setSpacing(6)

        g_top = QHBoxLayout()
        lbl_g_hdr = QLabel("<b>Grafik Pertumbuhan Antar-Wilayah & Model Proyeksi 3 Skenario Masa Depan</b>")
        g_top.addWidget(lbl_g_hdr)
        g_top.addStretch()

        self.combo_comp_engine = QComboBox()
        self.combo_comp_engine.addItems(["✨ Native QtCharts (Cyber)", "📊 Matplotlib (Statistik Lengkap)"])
        self.combo_comp_engine.currentIndexChanged.connect(self._on_comp_engine_changed)
        g_top.addWidget(self.combo_comp_engine)

        btn_g_png = QPushButton("  Simpan Grafik (.png)")
        btn_g_png.setIcon(get_qta_icon("fa5s.camera", "#06B6D4" if self.is_dark_mode else "#0288D1"))
        btn_g_png.clicked.connect(self.export_comp_chart_png)
        g_top.addWidget(btn_g_png)
        tgl.addLayout(g_top)

        # Stacked Widget for Komparasi Charts: Native QtCharts vs Matplotlib
        self.comp_chart_stack = QStackedWidget()

        # Native QtCharts (Index 0)
        self.widget_comp_qtcharts = QWidget()
        cqc_lay = QHBoxLayout(self.widget_comp_qtcharts)
        cqc_lay.setContentsMargins(0, 0, 0, 0)
        cqc_lay.setSpacing(12)

        self.chart_comp_bar    = QChart() if HAS_QTCHARTS else None
        self.chart_comp_spline = QChart() if HAS_QTCHARTS else None
        if HAS_QTCHARTS:
            self.view_comp_bar = QChartView(self.chart_comp_bar)
            self.view_comp_bar.setRenderHint(QPainter.Antialiasing)
            self.view_comp_bar.setStyleSheet("border-radius: 8px;")
            cqc_lay.addWidget(self.view_comp_bar, 5)

            self.view_comp_spline = QChartView(self.chart_comp_spline)
            self.view_comp_spline.setRenderHint(QPainter.Antialiasing)
            self.view_comp_spline.setStyleSheet("border-radius: 8px;")
            cqc_lay.addWidget(self.view_comp_spline, 6)

        self.comp_chart_stack.addWidget(self.widget_comp_qtcharts)

        # Matplotlib Canvas (Index 1)
        self.fig_comp, self.axes_comp = plt.subplots(1, 2, figsize=(11.0, 4.6), dpi=95)
        self.canvas_comp = FigureCanvas(self.fig_comp)
        self.canvas_comp.setStyleSheet("border-radius: 8px;")
        self.comp_chart_stack.addWidget(self.canvas_comp)

        tgl.addWidget(self.comp_chart_stack, 1)
        self.inner_comp_tabs.addTab(tab_grafik_w, get_qta_icon("fa5s.chart-line", "#06B6D4" if self.is_dark_mode else "#0288D1"), "Grafik & Proyeksi Tren")

        # Sub-tab 2: Peringkat Volatilitas
        tab_vol_w = QWidget()
        tvl = QVBoxLayout(tab_vol_w)
        tvl.setContentsMargins(6, 6, 6, 6)
        tvl.setSpacing(6)

        v_top = QHBoxLayout()
        lbl_v_hdr = QLabel("<b>Pemeringkatan Volatilitas & Tipologi Dinamika Mutasi Pemilih per Kecamatan</b>")
        v_top.addWidget(lbl_v_hdr)
        v_top.addStretch()

        self.combo_vol_engine = QComboBox()
        self.combo_vol_engine.addItems(["✨ Native QtCharts (Churn Rate)", "📊 Matplotlib (Matriks 4-Kuadran)"])
        self.combo_vol_engine.currentIndexChanged.connect(self._on_vol_engine_changed)
        v_top.addWidget(self.combo_vol_engine)

        btn_v_copy = QPushButton("  Salin Tabel Volatilitas")
        btn_v_copy.setIcon(get_qta_icon("fa5s.copy", "#8B5CF6" if self.is_dark_mode else "#0F2C59"))
        btn_v_copy.clicked.connect(self.copy_volatility_table)
        v_top.addWidget(btn_v_copy)
        btn_v_png = QPushButton("  Simpan Grafik (.png)")
        btn_v_png.setIcon(get_qta_icon("fa5s.camera", "#06B6D4" if self.is_dark_mode else "#0288D1"))
        btn_v_png.clicked.connect(self.export_volatility_chart_png)
        v_top.addWidget(btn_v_png)
        tvl.addLayout(v_top)

        # Split left table & right canvas
        v_body = QHBoxLayout()
        v_body.setSpacing(10)

        self.table_volatility = QTableWidget()
        self.table_volatility.setColumnCount(10)
        self.table_volatility.setHorizontalHeaderLabels([
            "Rank", "Kecamatan", "Aktif", "Baru", "TMS", "Ubah", "Gross Mutasi", "Churn Rate %", "Net Growth %", "Kuadran"
        ])
        self.table_volatility.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_volatility.verticalHeader().setVisible(False)
        self.table_volatility.setAlternatingRowColors(True)
        v_body.addWidget(self.table_volatility, 5)

        # Stacked Widget for Volatility: Native QtCharts vs Matplotlib
        self.vol_chart_stack = QStackedWidget()

        self.chart_vol_qc = QChart() if HAS_QTCHARTS else None
        if HAS_QTCHARTS:
            self.view_vol_qc = QChartView(self.chart_vol_qc)
            self.view_vol_qc.setRenderHint(QPainter.Antialiasing)
            self.view_vol_qc.setStyleSheet("border-radius: 8px;")
            self.vol_chart_stack.addWidget(self.view_vol_qc)

        self.fig_vol, self.axes_vol = plt.subplots(1, 2, figsize=(9.0, 4.2), dpi=95)
        self.canvas_vol = FigureCanvas(self.fig_vol)
        self.canvas_vol.setStyleSheet("border-radius: 8px;")
        self.vol_chart_stack.addWidget(self.canvas_vol)

        v_body.addWidget(self.vol_chart_stack, 6)

        tvl.addLayout(v_body, 1)
        self.inner_comp_tabs.addTab(tab_vol_w, get_qta_icon("fa5s.bolt", "#F59E0B" if self.is_dark_mode else "#D97706"), "Peringkat Volatilitas")

        # Sub-tab 3: Laporan Intelijen & Rekomendasi
        tab_nar_w = QWidget()
        tnl = QVBoxLayout(tab_nar_w)
        tnl.setContentsMargins(6, 6, 6, 6)
        tnl.setSpacing(6)

        n_top = QHBoxLayout()
        lbl_n_hdr = QLabel("<b>Laporan Intelijen Analisis Komparasi, Deret Waktu, Anomali Kematian & Beban TPS</b>")
        n_top.addWidget(lbl_n_hdr)
        n_top.addStretch()
        btn_n_copy = QPushButton("  Salin Teks Laporan")
        btn_n_copy.setIcon(get_qta_icon("fa5s.copy", "#8B5CF6" if self.is_dark_mode else "#0F2C59"))
        btn_n_copy.clicked.connect(self.copy_comp_narrative)
        n_top.addWidget(btn_n_copy)
        tnl.addLayout(n_top)

        self.txt_comp = QTextEdit()
        self.txt_comp.setReadOnly(True)
        self.txt_comp.setFont(QFont("Consolas", 10))
        tnl.addWidget(self.txt_comp, 1)
        self.inner_comp_tabs.addTab(tab_nar_w, get_qta_icon("fa5s.file-alt", "#10B981" if self.is_dark_mode else "#15803D"), "Laporan Intelijen")

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 6: SARAN PERBAIKAN
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_narasi(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        hdr_row = QHBoxLayout()
        lbl = QLabel("<b>Draf Rekomendasi & Catatan Hasil Pengawasan Bawaslu (Siap Salin):</b>")
        lbl.setStyleSheet("font-size: 13px;")
        hdr_row.addWidget(lbl)
        hdr_row.addStretch()

        btn_copy = QPushButton("📋 Salin Teks ke Clipboard")
        btn_copy.setFixedHeight(32)
        btn_copy.clicked.connect(self.copy_narasi_action)
        hdr_row.addWidget(btn_copy)
        lay.addLayout(hdr_row)

        self.txt_narasi = QTextEdit()
        self.txt_narasi.setReadOnly(True)
        lay.addWidget(self.txt_narasi, 1)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 6: LAPORAN ANALISIS EKSEKUTIF
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_laporan(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # Controls & export row
        opt_f = QWidget()
        opt_f.setObjectName("laporanToolbar")
        opt_f.setAttribute(Qt.WA_StyledBackground, True)
        opt_row = QHBoxLayout(opt_f)
        opt_row.setContentsMargins(12, 8, 12, 8)
        opt_row.setSpacing(10)

        lbl_mode = QLabel("<b>Konteks Pengawasan:</b>")
        opt_row.addWidget(lbl_mode)

        self.combo_mode_tahapan = QComboBox()
        self.combo_mode_tahapan.addItems([
            "Non-Tahapan (Pemutakhiran Berkelanjutan / Bawaslu Kab)",
            "Tahapan Pemilihan (Melibatkan Panwaslu Kecamatan)",
        ])
        self.combo_mode_tahapan.currentIndexChanged.connect(self._render_laporan_eksekutif)
        opt_row.addWidget(self.combo_mode_tahapan, 3)

        opt_row.addStretch()

        btn_pdf = QPushButton("📑 Ekspor PDF (+Diagram)")
        btn_pdf.setObjectName("btnExport")
        btn_pdf.setFixedHeight(32)
        btn_pdf.clicked.connect(self.export_pdf_action)
        opt_row.addWidget(btn_pdf)

        btn_docx = QPushButton("📄 Ekspor Word (.docx)")
        btn_docx.setObjectName("btnExport")
        btn_docx.setFixedHeight(32)
        btn_docx.clicked.connect(self.export_docx_action)
        opt_row.addWidget(btn_docx)

        btn_copy_lap = QPushButton("📋 Salin Laporan")
        btn_copy_lap.setFixedHeight(32)
        btn_copy_lap.clicked.connect(self.copy_laporan_action)
        opt_row.addWidget(btn_copy_lap)

        lay.addWidget(opt_f)

        self.txt_laporan = QTextEdit()
        self.txt_laporan.setReadOnly(True)
        lay.addWidget(self.txt_laporan, 1)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # DRAG & DROP HANDLING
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
    # FILE DATA LOADING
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
                self._load_snapshot_file(fn, notify=True)
            else:
                self._load_sidalih_file(fn)

    def _load_sidalih_file(self, file_path):
        """Memuat berkas MHTML Sidalih dan mensinkronisasikan ke timeline multi-periode."""
        try:
            self.current_file = file_path
            self.txt_file.setText(os.path.basename(file_path))
            meta, tables_raw = core.parse_sidalih_file(file_path)
            self.parsed_metadata = meta
            self.extracted_data = core.extract_sidalih_tables(tables_raw)

            # Sync dataset to multi-period timeline for predictive projection
            try:
                parsed_summary = core.parse_dataset_summary(file_path)
                abs_fn = os.path.abspath(file_path)
                self.timeline_datasets = [d for d in self.timeline_datasets if os.path.abspath(d.get('file', '')) != abs_fn]
                self.timeline_datasets.append(parsed_summary)
                self.timeline_datasets.sort(key=lambda x: x.get('sort_key', (9999, 99)))
            except Exception as e_time:
                print(f"Timeline sync notice: {e_time}")

            self._recalculate_and_refresh()
            self.statusBar().showMessage(f"Berhasil memuat: {os.path.basename(file_path)}", 6000)
        except Exception as e:
            QMessageBox.critical(self, "Error Membaca Berkas", f"Gagal membaca berkas Sidalih:\n{e}")

    def _load_snapshot_file(self, fn, notify=False):
        """Memuat berkas snapshot revisi (.pdpb / .json)."""
        try:
            with open(fn, 'r', encoding='utf-8') as f:
                snap = json.load(f)

            self.current_file = fn
            self.txt_file.setText(os.path.basename(fn))
            self.extracted_data    = snap.get('extracted_data', {})
            self.pemilih_awal_dict = snap.get('pemilih_awal_dict', {kec: val for kec, val in core.DEFAULT_KECAMATAN})

            # Sync to timeline
            try:
                parsed_summary = core.parse_dataset_summary(fn)
                abs_fn = os.path.abspath(fn)
                self.timeline_datasets = [d for d in self.timeline_datasets if os.path.abspath(d.get('file', '')) != abs_fn]
                self.timeline_datasets.append(parsed_summary)
                self.timeline_datasets.sort(key=lambda x: x.get('sort_key', (9999, 99)))
            except Exception as e_time:
                print(f"Timeline snapshot sync notice: {e_time}")

            self._recalculate_and_refresh()
            self.statusBar().showMessage(f"Berhasil memuat Snapshot: {os.path.basename(fn)}", 6000)
            if notify:
                QMessageBox.information(self, "Snapshot Berhasil Dimuat",
                    f"Snapshot berhasil dimuat:\n{os.path.basename(fn)}\nTotal: {len(self.extracted_data.get('aktif', {}))} Kecamatan.")
        except Exception as e:
            if notify:
                QMessageBox.critical(self, "Error", f"Gagal membaca berkas snapshot PDPB:\n{e}")

    def save_snapshot_action(self):
        if not self.extracted_data:
            QMessageBox.warning(self, "Peringatan", "Belum ada data untuk disimpan sebagai snapshot!")
            return

        periode_str = "Triwulan III Tahun 2026 (September 2026)"
        safe_p = "".join(c if c.isalnum() else "_" for c in periode_str.split('(')[0].strip())
        default_name = f"PDPB_Snapshot_{safe_p}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdpb"

        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Snapshot PDPB", default_name,
            "Snapshot PDPB (*.pdpb);;File JSON (*.json);;Semua File (*.*)")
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
            "audit_note": f"Snapshot diekspor via PySide6 pada {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}"
        }
        try:
            with open(fn, 'w', encoding='utf-8') as f:
                json.dump(snap, f, indent=2, ensure_ascii=False)
            QMessageBox.information(self, "Sukses",
                f"Snapshot berhasil disimpan ke:\n{fn}\n\nBerkas ini dapat dibuka kembali kapan saja secara mandiri tanpa memerlukan Sidalih.")
            self.statusBar().showMessage(f"Snapshot tersimpan: {os.path.basename(fn)}", 6000)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan snapshot:\n{e}")

    # ──────────────────────────────────────────────────────────────────────────
    # MODAL DIALOG INVOCATION
    # ──────────────────────────────────────────────────────────────────────────
    def open_baseline_dialog(self):
        dlg = BaselineEditorDialog(self.pemilih_awal_dict, self)
        if dlg.exec():
            self.pemilih_awal_dict = dlg.updated_dict
            base_item = core.synthesize_baseline_summary(self.pemilih_awal_dict, label="Baseline TW II (Juni 2026)")
            if self.timeline_datasets:
                self.timeline_datasets[0] = base_item
            else:
                self.timeline_datasets.append(base_item)
            self._recalculate_and_refresh()
            self.statusBar().showMessage("Angka Pemilih Awal diperbarui & direkonsiliasi ulang.", 6000)

    def show_volatility_guidance_dialog(self):
        dlg = VolatilityGuidanceDialog(self)
        dlg.exec()

    # ──────────────────────────────────────────────────────────────────────────
    # RECALCULATE & REFRESH LOGIC
    # ──────────────────────────────────────────────────────────────────────────
    def _recalculate_and_refresh(self):
        """Menghitung metrik lengkap dan merender seluruh tabel, kartu, grafik, dan laporan."""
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

        # TMS aggregations
        tot_tms       = 0
        tot_meninggal = 0
        tot_ganda     = 0
        tot_pindah    = 0
        tot_tms_cats  = [0] * 9

        for v in tms_data.values():
            row = v if isinstance(v, list) else []
            while len(row) < 9:
                row.append(0)
            tot_meninggal += row[0]; tot_ganda += row[1]; tot_pindah += row[3]
            tms_sum = sum(row[:8])
            tot_tms += tms_sum
            for i in range(9):
                tot_tms_cats[i] += row[i]

        # Baru & Ubah aggregations
        tot_baru    = 0; tot_baru_lk = 0; tot_baru_pr = 0
        tot_ubah    = 0; tot_ubah_lk = 0; tot_ubah_pr = 0

        def _get_baru_row(row):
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

        # Disabilitas aggregations
        tot_dis_cats = [0] * 7
        for v in dis_data.values():
            row = v if isinstance(v, list) else []
            for i in range(min(6, len(row))):
                tot_dis_cats[i] += row[i]
        tot_dis_cats[6] = sum(tot_dis_cats[:6])
        tot_disabilitas = tot_dis_cats[6]

        # Per-kecamatan breakdown
        kec_names     = []
        per_kec       = {}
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

        # Update Badge Style
        if tot_diff == 0:
            self.lbl_audit_badge.setText("SINKRON 100% (KLOP)")
            self._apply_badge_style("success")
        else:
            self.lbl_audit_badge.setText(f"SELISIH {tot_diff:+d} PEMILIH")
            self._apply_badge_style("danger")

        # Update Modern KPI Cards with Trend Indicators
        net_change = tot_baru - tot_tms
        trend_str = f"↑ +{net_change:,}" if net_change >= 0 else f"↓ {net_change:,}"
        dis_pct = (tot_disabilitas / max(1, tot_kpu)) * 100

        self.kpi_aktif.update_metrics(f"{tot_kpu:,}", f"Lk: {tot_lk:,} | Pr: {tot_pr:,} ({tot_tps} TPS)", "100% Aktif")
        self.kpi_baru.update_metrics(f"{tot_baru:,}", "Arus Masuk Pemilih", trend_str)
        self.kpi_tms.update_metrics(f"{tot_tms:,}", f"Meninggal: {tot_meninggal:,} | Pindah: {tot_pindah:,}", "Arus Keluar")
        self.kpi_ubah.update_metrics(f"{tot_ubah:,}", "Elemen Data Termutakhirkan", "Dinamika")
        audit_str = "SINKRON 100%" if tot_diff == 0 else f"{tot_diff:+d} Pemilih"
        self.kpi_audit.update_metrics(audit_str, f"BA: {tot_hasil:,} vs Sidalih: {tot_kpu:,}", "Hasil Audit")
        self.kpi_dis.update_metrics(f"{tot_disabilitas:,}", f"Prevalensi Inklusi: {dis_pct:.2f}%", f"{dis_pct:.2f}%")

        # Populate tables & views
        self._populate_tables()
        self.refresh_timeline_ui()
        self.run_comparison_analysis()
        self._render_dashboard_charts()
        self._render_forma_charts()
        self._render_tms_charts()
        self._render_baru_charts()
        self._render_disabilitas_charts()
        self._render_narasi_saran()
        self._render_laporan_eksekutif()

    # ──────────────────────────────────────────────────────────────────────────
    # POPULATE DATA TABLES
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
                    item.setBackground(QColor('#7F1D1D' if self.is_dark_mode else '#FEE2E2'))
                    item.setForeground(QColor('#FCA5A5' if self.is_dark_mode else '#DC2626'))
                    fnt = item.font(); fnt.setBold(True); item.setFont(fnt)
                self.table_forma.setItem(ri, ci, item)

        self.table_forma.resizeColumnsToContents()
        self.table_forma.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

        # 2. TMS Table
        self.table_tms.setRowCount(len(core.DEFAULT_KECAMATAN))
        for ri, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            t_row = tms_data.get(kec, [0]*9)
            if not isinstance(t_row, list): t_row = [0]*9
            while len(t_row) < 9: t_row.append(0)
            vals = [str(ri+1), kec] + [f"{x:,}" for x in t_row]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*9
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                self.table_tms.setItem(ri, ci, _cell(v, al))

        self.table_tms.resizeColumnsToContents()
        self.table_tms.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

        # 3. Baru & Ubah Table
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

        self.table_baru.resizeColumnsToContents()
        self.table_baru.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

        # 4. Disabilitas Table
        self.table_dis.setRowCount(len(core.DEFAULT_KECAMATAN))
        for ri, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            d_row = dis_data.get(kec, [])
            if not isinstance(d_row, list): d_row = []
            while len(d_row) < 6: d_row.append(0)
            vals = [str(ri+1), kec] + [f"{x:,}" for x in d_row[:6]] + [f"{sum(d_row[:6]):,}"]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*7
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                self.table_dis.setItem(ri, ci, _cell(v, al))

        self.table_dis.resizeColumnsToContents()
        self.table_dis.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

        # Update dashboard summary table
        self._update_dashboard_summary_table()

    def _update_dashboard_summary_table(self):
        """Memperbarui tabel ringkasan eksekutif wilayah di bagian bawah Dashboard."""
        if not hasattr(self, 'table_dash_summary') or not self.summary_stats or not self.summary_stats.get('per_kec'):
            return
        st = self.summary_stats
        pk = st['per_kec']
        self.table_dash_summary.setRowCount(len(core.DEFAULT_KECAMATAN) + 1)
        tot_c3 = 0
        tot_tms = 0
        tot_baru = 0
        tot_kpu = 0
        tot_tps = 0
        tot_diff = 0

        for ri, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            d = pk.get(kec, {})
            c3 = d.get('c3', self.pemilih_awal_dict.get(kec, 0))
            tms = d.get('tms_sum', 0)
            baru = d.get('total_baru', 0)
            kpu = d.get('total_kpu', 0)
            tps = d.get('tps', 0)
            diff = d.get('diff', 0)

            tot_c3 += c3
            tot_tms += tms
            tot_baru += baru
            tot_kpu += kpu
            tot_tps += tps
            tot_diff += diff

            status_str = "✓ SINKRON 100% (KLOP)" if diff == 0 else f"⚠ SELISIH {diff:+d}"
            status_col = "#34D399" if (diff == 0 and self.is_dark_mode) else ("#15803D" if diff == 0 else ("#F87171" if self.is_dark_mode else "#DC2626"))

            vals = [
                str(ri + 1), kec, f"{c3:,}", f"{tms:,}", f"{baru:,}",
                f"{kpu:,}", str(tps), status_str
            ]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*5 + [Qt.AlignCenter]
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                it = QTableWidgetItem(str(v))
                it.setTextAlignment(al)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if ci == 7:
                    it.setForeground(QColor(status_col))
                    fnt = it.font(); fnt.setBold(True); it.setFont(fnt)
                self.table_dash_summary.setItem(ri, ci, it)

        # Row Total
        tot_status = "✓ SINKRON 100% (KLOP)" if tot_diff == 0 else f"⚠ SELISIH {tot_diff:+d}"
        tot_vals = [
            "—", "JUMLAH TOTAL", f"{tot_c3:,}", f"{tot_tms:,}", f"{tot_baru:,}",
            f"{tot_kpu:,}", str(tot_tps), tot_status
        ]
        aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*5 + [Qt.AlignCenter]
        for ci, (v, al) in enumerate(zip(tot_vals, aligns)):
            it = QTableWidgetItem(str(v))
            it.setTextAlignment(al)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            fnt = it.font(); fnt.setBold(True); it.setFont(fnt)
            if ci == 7:
                it.setForeground(QColor("#34D399" if (tot_diff == 0 and self.is_dark_mode) else ("#15803D" if tot_diff == 0 else ("#F87171" if self.is_dark_mode else "#DC2626"))))
            self.table_dash_summary.setItem(len(core.DEFAULT_KECAMATAN), ci, it)

        self.table_dash_summary.resizeColumnsToContents()
        self.table_dash_summary.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

    # ──────────────────────────────────────────────────────────────────────────
    # UNIFIED NATIVE QTCHARTS THEME & ENGINE CONTROLS
    # ──────────────────────────────────────────────────────────────────────────
    def _apply_chart_theme(self, chart, title, fg_col, bg_col, sub_col, grid_col):
        """Menerapkan palet warna, tipografi, dan animasi secara konsisten pada QChart."""
        if not chart:
            return
        chart.setTitle(title)
        chart.setTitleFont(QFont("Roboto", 10, QFont.Bold))
        chart.setTitleBrush(QBrush(fg_col))
        chart.setBackgroundBrush(QBrush(bg_col))
        chart.setAnimationOptions(QChart.NoAnimation)
        chart.setMargins(QMargins(8, 8, 8, 8))
        if chart.legend():
            chart.legend().setLabelColor(fg_col)
            chart.legend().setFont(QFont("Roboto", 8))
        for ax in chart.axes():
            ax.setLabelsColor(sub_col)
            ax.setLabelsFont(QFont("Roboto", 8))
            ax.setGridLineColor(grid_col)
            ax.setTitleBrush(QBrush(sub_col))
            ax.setTitleFont(QFont("Roboto", 8, QFont.Bold))

    def _on_comp_engine_changed(self, idx):
        if hasattr(self, 'comp_chart_stack'):
            self.comp_chart_stack.setCurrentIndex(idx)

    def _on_vol_engine_changed(self, idx):
        if hasattr(self, 'vol_chart_stack'):
            self.vol_chart_stack.setCurrentIndex(idx)

    # ──────────────────────────────────────────────────────────────────────────
    # DASHBOARD CHARTS RENDERING (NATIVE QTCHARTS & MATPLOTLIB)
    # ──────────────────────────────────────────────────────────────────────────
    def _render_dashboard_charts(self):
        if not self.summary_stats.get('per_kec'):
            return

        view_idx = self.combo_view.currentIndex()
        if hasattr(self, 'dash_chart_stack'):
            if view_idx in [0, 1, 2, 3]:
                self.dash_chart_stack.setFixedHeight(275)
                self.dash_chart_stack.setCurrentIndex(1)
                self._render_qtcharts(view_idx)
                self._update_dashboard_summary_table()
                return
            else:
                self.dash_chart_stack.setFixedHeight(380)
                self.dash_chart_stack.setCurrentIndex(0)

        # View 4: Matplotlib 4-Panel Classic View
        for ax in self.axes.flat:
            ax.clear()

        proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
        proxy.summary_stats          = self.summary_stats
        proxy.timeline_datasets      = self.timeline_datasets
        proxy.current_time_start_idx = 0
        proxy.current_time_end_idx   = max(0, len(self.timeline_datasets) - 1)
        proxy.axes                   = self.axes
        proxy.fig                    = self.fig
        proxy.get_active_timeline_slice = lambda: self.timeline_datasets

        selected_kec = self.combo_slicer.currentText()
        if "Semua Kecamatan" in selected_kec or "SEMUA KECAMATAN" in selected_kec:
            selected_kec = None

        try:
            proxy.draw_view_audit_mutasi()
            st = self.summary_stats
            if all(st['per_kec'][k]['diff'] == 0 for k in st.get('kec_names', [])):
                self.axes[0, 0].set_ylim(-1, 1)
                self.axes[0, 0].set_yticks([-1, 0, 1])
        except Exception as e:
            ax = self.axes[0, 0]
            ax.text(0.5, 0.5, f"Catatan visualisasi:\n{e}",
                    ha='center', va='center', fontsize=9, color='#DC2626',
                    transform=ax.transAxes, wrap=True)

        # Apply active theme colors to chart canvas
        bg_card = '#201844' if self.is_dark_mode else '#FFFFFF'
        fg_text = '#FFFFFF' if self.is_dark_mode else '#0F2C59'
        sub_text = '#A59AC5' if self.is_dark_mode else '#334155'
        border_col = '#36286B' if self.is_dark_mode else '#CBD5E1'

        self.fig.patch.set_facecolor(bg_card)
        for ax in self.axes.flat:
            ax.set_facecolor(bg_card)
            ax.tick_params(colors=sub_text, which='both')
            ax.xaxis.label.set_color(sub_text)
            ax.yaxis.label.set_color(sub_text)
            for spine in ax.spines.values():
                spine.set_color(border_col)
            if ax.get_title():
                ax.title.set_color(fg_text)

            for item in list(ax.artists) + list(ax.patches):
                if isinstance(item, plt.Circle):
                    item.set_facecolor(bg_card)
                    item.set_edgecolor(border_col)

            for txt in ax.texts:
                tc = txt.get_color()
                if self.is_dark_mode:
                    if tc in ['#1F497D', '#0F2C59', '#000000', 'black']:
                        txt.set_color('#FFFFFF')
                    elif tc in ['#107C41', '#15803D']:
                        txt.set_color('#34D399')
                    elif tc in ['#C62828', '#DC2626']:
                        txt.set_color('#F87171')
                else:
                    if tc in ['#FFFFFF', 'white']:
                        txt.set_color('#0F2C59')

            leg = ax.get_legend()
            if leg:
                leg.get_frame().set_facecolor('#181135' if self.is_dark_mode else '#FFFFFF')
                leg.get_frame().set_edgecolor(border_col)
                for t in leg.get_texts():
                    t.set_color('#FFFFFF' if self.is_dark_mode else '#0F2C59')

        try:
            self.fig.tight_layout(pad=1.5)
        except Exception:
            pass

        self.canvas_dash.draw()
        self._update_dashboard_summary_table()

    def _render_qtcharts(self, view_idx=0):
        """Merender visualisasi modern berbasis PySide6.QtCharts untuk Dashboard."""
        if not HAS_QTCHARTS or not self.summary_stats.get('per_kec'):
            return

        bg_col = QColor("#201844" if self.is_dark_mode else "#FFFFFF")
        fg_col = QColor("#FFFFFF" if self.is_dark_mode else "#0F2C59")
        sub_col = QColor("#A59AC5" if self.is_dark_mode else "#64748B")
        grid_col = QColor("#2F225E" if self.is_dark_mode else "#E2E8F0")

        self.chart_spline.removeAllSeries()
        for ax in list(self.chart_spline.axes()):
            self.chart_spline.removeAxis(ax)

        self.chart_donut.removeAllSeries()
        for ax in list(self.chart_donut.axes()):
            self.chart_donut.removeAxis(ax)

        tot_lk = sum(d.get('lk', 0) for d in self.extracted_data.get('aktif', {}).values())
        tot_pr = sum(d.get('pr', 0) for d in self.extracted_data.get('aktif', {}).values())
        tot_dis = sum(sum(d[:6]) for d in self.extracted_data.get('disabilitas', {}).values() if isinstance(d, list))

        if view_idx == 0:
            # 1. Cyber Spline Bezier Time-Series + Demografi Donut
            spline = QSplineSeries()
            spline.setName("Total Pemilih")
            spline.setPen(QPen(QColor("#8B5CF6"), 3))

            datasets = self.timeline_datasets if len(self.timeline_datasets) >= 2 else []
            if not datasets and self.summary_stats:
                for i, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
                    val = self.summary_stats['per_kec'].get(kec, {}).get('total_kpu', 0)
                    spline.append(QPointF(i, val))
            else:
                for i, d in enumerate(datasets):
                    spline.append(QPointF(i, d.get('total_kpu', 0)))

            area = QAreaSeries(spline)
            area.setName("Neon Glow Gradient")
            grad = QLinearGradient(QPointF(0, 0), QPointF(0, 1))
            grad.setCoordinateMode(QLinearGradient.ObjectBoundingMode)
            grad.setColorAt(0.0, QColor(139, 92, 246, 140))
            grad.setColorAt(1.0, QColor(139, 92, 246, 0))
            area.setBrush(QBrush(grad))
            area.setPen(QPen(Qt.NoPen))

            self.chart_spline.addSeries(area)
            self.chart_spline.addSeries(spline)
            self.chart_spline.createDefaultAxes()
            self._apply_chart_theme(self.chart_spline, "Tren Pertumbuhan Deret Waktu (Hardware-Accelerated QSplineSeries)", fg_col, bg_col, sub_col, grid_col)

            donut = QPieSeries()
            donut.setHoleSize(0.65)
            s_lk = donut.append(f"Laki-laki ({tot_lk:,})", max(1, tot_lk))
            s_lk.setColor(QColor("#8B5CF6"))
            s_lk.setLabelVisible(False)
            s_lk.setLabelColor(fg_col)

            s_pr = donut.append(f"Perempuan ({tot_pr:,})", max(1, tot_pr))
            s_pr.setColor(QColor("#06B6D4"))
            s_pr.setLabelVisible(False)
            s_pr.setLabelColor(fg_col)

            if tot_dis > 0:
                s_dis = donut.append(f"Disabilitas ({tot_dis:,})", tot_dis)
                s_dis.setColor(QColor("#10B981"))
                s_dis.setLabelVisible(False)
                s_dis.setLabelColor(fg_col)

            self.chart_donut.addSeries(donut)
            self._apply_chart_theme(self.chart_donut, "Proporsi Demografi Pemilih (QPieSeries Donut)", fg_col, bg_col, sub_col, grid_col)

        elif view_idx == 1:
            # 2. Disparitas Gender per Wilayah
            set_lk = QBarSet("Laki-laki")
            set_lk.setColor(QColor("#8B5CF6"))
            set_pr = QBarSet("Perempuan")
            set_pr.setColor(QColor("#06B6D4"))

            categories = []
            max_v = 100
            for kec, _ in core.DEFAULT_KECAMATAN:
                categories.append(kec)
                ak = self.extracted_data.get('aktif', {}).get(kec, {})
                lk_val = ak.get('lk', 0) if isinstance(ak, dict) else 0
                pr_val = ak.get('pr', 0) if isinstance(ak, dict) else 0
                if lk_val == 0 and pr_val == 0:
                    tot = self.summary_stats['per_kec'].get(kec, {}).get('total_kpu', 0)
                    lk_val, pr_val = tot // 2, tot - tot // 2
                set_lk.append(lk_val)
                set_pr.append(pr_val)
                max_v = max(max_v, lk_val, pr_val)

            series = QBarSeries()
            series.append(set_lk)
            series.append(set_pr)
            self.chart_spline.addSeries(series)

            ax_x = QBarCategoryAxis()
            ax_x.append(categories)
            self.chart_spline.addAxis(ax_x, Qt.AlignBottom)
            series.attachAxis(ax_x)

            ax_y = QValueAxis()
            ax_y.setRange(0, max_v * 1.15)
            self.chart_spline.addAxis(ax_y, Qt.AlignLeft)
            series.attachAxis(ax_y)

            self._apply_chart_theme(self.chart_spline, "Disparitas Pemilih Laki-laki vs Perempuan per Wilayah (QBarSeries)", fg_col, bg_col, sub_col, grid_col)

            donut = QPieSeries()
            donut.setHoleSize(0.65)
            sorted_k = sorted(self.summary_stats['per_kec'].items(), key=lambda x: x[1].get('total_kpu', 0), reverse=True)
            top4 = sorted_k[:4]
            rest_val = sum(x[1].get('total_kpu', 0) for x in sorted_k[4:])
            colors = ["#8B5CF6", "#06B6D4", "#10B981", "#F59E0B"]
            for idx, (k_name, k_data) in enumerate(top4):
                val = k_data.get('total_kpu', 0)
                sl = donut.append(f"{k_name} ({val:,})", val)
                sl.setColor(QColor(colors[idx % len(colors)]))
                sl.setLabelVisible(False)
                sl.setLabelColor(fg_col)
            if rest_val > 0:
                sl_r = donut.append(f"8 Wilayah Lain ({rest_val:,})", rest_val)
                sl_r.setColor(QColor("#64748B"))
                sl_r.setLabelVisible(False)
                sl_r.setLabelColor(fg_col)

            self.chart_donut.addSeries(donut)
            self._apply_chart_theme(self.chart_donut, "Konsentrasi Pemilih Terbesar", fg_col, bg_col, sub_col, grid_col)

        elif view_idx == 2:
            # 3. Dinamika Baru vs TMS
            set_b = QBarSet("Pemilih Baru (Inflow)")
            set_b.setColor(QColor("#10B981"))
            set_t = QBarSet("Pemilih TMS (Outflow)")
            set_t.setColor(QColor("#EF4444"))

            categories = []
            max_v = 10
            for kec, _ in core.DEFAULT_KECAMATAN:
                categories.append(kec)
                d = self.summary_stats['per_kec'].get(kec, {})
                b_val = d.get('total_baru', 0)
                t_val = d.get('tms_sum', 0)
                set_b.append(b_val)
                set_t.append(t_val)
                max_v = max(max_v, b_val, t_val)

            series = QBarSeries()
            series.append(set_b)
            series.append(set_t)
            self.chart_spline.addSeries(series)

            ax_x = QBarCategoryAxis()
            ax_x.append(categories)
            self.chart_spline.addAxis(ax_x, Qt.AlignBottom)
            series.attachAxis(ax_x)

            ax_y = QValueAxis()
            ax_y.setRange(0, max_v * 1.25 + 1)
            self.chart_spline.addAxis(ax_y, Qt.AlignLeft)
            series.attachAxis(ax_y)

            self._apply_chart_theme(self.chart_spline, "Dinamika Arus Masuk (Baru) vs Arus Keluar (TMS) per Wilayah", fg_col, bg_col, sub_col, grid_col)

            donut = QPieSeries()
            donut.setHoleSize(0.65)
            tot_b = self.summary_stats.get('tot_baru', 1)
            tot_t = self.summary_stats.get('tot_tms', 1)

            sl_b = donut.append(f"Arus Masuk ({tot_b:,})", max(1, tot_b))
            sl_b.setColor(QColor("#10B981"))
            sl_b.setLabelVisible(False)
            sl_b.setLabelColor(fg_col)

            sl_t = donut.append(f"Arus Keluar ({tot_t:,})", max(1, tot_t))
            sl_t.setColor(QColor("#EF4444"))
            sl_t.setLabelVisible(False)
            sl_t.setLabelColor(fg_col)

            self.chart_donut.addSeries(donut)
            self._apply_chart_theme(self.chart_donut, "Rasio Arus Masuk vs Arus Keluar", fg_col, bg_col, sub_col, grid_col)

        elif view_idx == 3:
            # 4. Beban TPS & Kerawanan
            set_tps = QBarSet("Rata-rata Pemilih per TPS")
            set_tps.setColor(QColor("#F59E0B"))

            categories = []
            max_v = 100
            for kec, _ in core.DEFAULT_KECAMATAN:
                categories.append(kec)
                d = self.summary_stats['per_kec'].get(kec, {})
                tps = max(1, d.get('tps', 1))
                kpu = d.get('total_kpu', 0)
                avg_load = kpu / tps
                set_tps.append(avg_load)
                max_v = max(max_v, avg_load)

            series = QBarSeries()
            series.append(set_tps)
            self.chart_spline.addSeries(series)

            ax_x = QBarCategoryAxis()
            ax_x.append(categories)
            self.chart_spline.addAxis(ax_x, Qt.AlignBottom)
            series.attachAxis(ax_x)

            ax_y = QValueAxis()
            ax_y.setRange(0, max(500, max_v * 1.15))
            self.chart_spline.addAxis(ax_y, Qt.AlignLeft)
            series.attachAxis(ax_y)

            self._apply_chart_theme(self.chart_spline, "Rata-rata Beban Pemilih per TPS per Wilayah (Ambang Batas: 500)", fg_col, bg_col, sub_col, grid_col)

            donut = QPieSeries()
            donut.setHoleSize(0.65)
            cnt_padat = 0
            cnt_normal = 0
            for kec, _ in core.DEFAULT_KECAMATAN:
                d = self.summary_stats['per_kec'].get(kec, {})
                tps = max(1, d.get('tps', 1))
                kpu = d.get('total_kpu', 0)
                if (kpu / tps) >= 400:
                    cnt_padat += 1
                else:
                    cnt_normal += 1

            s_n = donut.append(f"Kecamatan Normal ({cnt_normal})", max(1, cnt_normal))
            s_n.setColor(QColor("#10B981"))
            s_n.setLabelVisible(False)
            s_n.setLabelColor(fg_col)

            if cnt_padat > 0:
                s_p = donut.append(f"Kecamatan Padat >400 ({cnt_padat})", cnt_padat)
                s_p.setColor(QColor("#EF4444"))
                s_p.setLabelVisible(False)
                s_p.setLabelColor(fg_col)

            self.chart_donut.addSeries(donut)
            self._apply_chart_theme(self.chart_donut, "Klasifikasi Beban TPS Wilayah", fg_col, bg_col, sub_col, grid_col)

    def _render_forma_charts(self):
        """Merender visualisasi Form A (Pemilih Aktif L/P per Kecamatan) via QtCharts."""
        if not HAS_QTCHARTS or not self.chart_forma_bar or not self.summary_stats.get('per_kec'):
            return

        bg_col = QColor("#201844" if self.is_dark_mode else "#FFFFFF")
        fg_col = QColor("#FFFFFF" if self.is_dark_mode else "#0F2C59")
        sub_col = QColor("#A59AC5" if self.is_dark_mode else "#64748B")
        grid_col = QColor("#2F225E" if self.is_dark_mode else "#E2E8F0")

        self.chart_forma_bar.removeAllSeries()
        for ax in list(self.chart_forma_bar.axes()):
            self.chart_forma_bar.removeAxis(ax)

        set_lk = QBarSet("Laki-laki")
        set_lk.setColor(QColor("#8B5CF6"))
        set_pr = QBarSet("Perempuan")
        set_pr.setColor(QColor("#06B6D4"))

        categories = []
        max_val = 100
        for kec, _ in core.DEFAULT_KECAMATAN:
            categories.append(kec)
            d = self.summary_stats['per_kec'].get(kec, {})
            aktif_kec = self.extracted_data.get('aktif', {}).get(kec, {})
            lk = aktif_kec.get('lk', 0) if isinstance(aktif_kec, dict) else 0
            pr = aktif_kec.get('pr', 0) if isinstance(aktif_kec, dict) else 0
            if lk == 0 and pr == 0:
                tot = d.get('total_kpu', 0)
                lk = tot // 2
                pr = tot - lk
            set_lk.append(lk)
            set_pr.append(pr)
            max_val = max(max_val, lk, pr)

        series = QBarSeries()
        series.append(set_lk)
        series.append(set_pr)
        self.chart_forma_bar.addSeries(series)

        ax_x = QBarCategoryAxis()
        ax_x.append(categories)
        self.chart_forma_bar.addAxis(ax_x, Qt.AlignBottom)
        series.attachAxis(ax_x)

        ax_y = QValueAxis()
        ax_y.setRange(0, max_val * 1.15)
        ax_y.setLabelFormat("%d")
        self.chart_forma_bar.addAxis(ax_y, Qt.AlignLeft)
        series.attachAxis(ax_y)

        self._apply_chart_theme(self.chart_forma_bar, "Distribusi Pemilih Aktif Berdasarkan Jenis Kelamin per Kecamatan", fg_col, bg_col, sub_col, grid_col)

    def _render_tms_charts(self):
        """Merender visualisasi rincian TMS (Donut 10 Kategori & Bar per Kecamatan) via QtCharts."""
        if not HAS_QTCHARTS or not self.chart_tms_donut or not self.summary_stats.get('per_kec'):
            return

        bg_col = QColor("#201844" if self.is_dark_mode else "#FFFFFF")
        fg_col = QColor("#FFFFFF" if self.is_dark_mode else "#0F2C59")
        sub_col = QColor("#A59AC5" if self.is_dark_mode else "#64748B")
        grid_col = QColor("#2F225E" if self.is_dark_mode else "#E2E8F0")

        # 1. Donut Kategori TMS
        self.chart_tms_donut.removeAllSeries()
        donut = QPieSeries()
        donut.setHoleSize(0.60)

        tms_data = self.extracted_data.get('tms', {})
        tms_headers = [
            "Meninggal", "Ganda", "Di Bawah Umur", "Pindah Domisili",
            "WNA", "TNI", "Polri", "TPS Tidak Sesuai"
        ]
        tms_colors = [
            "#EF4444", "#F59E0B", "#8B5CF6", "#06B6D4",
            "#10B981", "#6366F1", "#EC4899", "#14B8A6"
        ]

        sums = [0] * len(tms_headers)
        for row in tms_data.values():
            if isinstance(row, list):
                for idx in range(min(len(sums), len(row))):
                    sums[idx] += row[idx]

        for label, val, col in zip(tms_headers, sums, tms_colors):
            if val > 0:
                s = donut.append(f"{label} ({val:,})", val)
                s.setColor(QColor(col))
                s.setLabelVisible(False)
                s.setLabelColor(fg_col)

        self.chart_tms_donut.addSeries(donut)
        self._apply_chart_theme(self.chart_tms_donut, "Proporsi Alasan TMS (QPieSeries Donut)", fg_col, bg_col, sub_col, grid_col)

        # 2. Bar Chart TMS per Kecamatan
        self.chart_tms_bar.removeAllSeries()
        for ax in list(self.chart_tms_bar.axes()):
            self.chart_tms_bar.removeAxis(ax)

        set_tms = QBarSet("Total Pemilih TMS")
        set_tms.setColor(QColor("#EF4444"))

        categories = []
        max_val = 10
        for kec, _ in core.DEFAULT_KECAMATAN:
            categories.append(kec)
            t_row = tms_data.get(kec, [0]*9)
            tot_k_tms = sum(t_row[:8]) if isinstance(t_row, list) else 0
            set_tms.append(tot_k_tms)
            max_val = max(max_val, tot_k_tms)

        series = QBarSeries()
        series.append(set_tms)
        self.chart_tms_bar.addSeries(series)

        ax_x = QBarCategoryAxis()
        ax_x.append(categories)
        self.chart_tms_bar.addAxis(ax_x, Qt.AlignBottom)
        series.attachAxis(ax_x)

        ax_y = QValueAxis()
        ax_y.setRange(0, max_val * 1.2 + 1)
        ax_y.setLabelFormat("%d")
        self.chart_tms_bar.addAxis(ax_y, Qt.AlignLeft)
        series.attachAxis(ax_y)

        self._apply_chart_theme(self.chart_tms_bar, "Sebaran Pemilih TMS per Kecamatan (QBarSeries)", fg_col, bg_col, sub_col, grid_col)

    def _render_baru_charts(self):
        """Merender visualisasi Pemilih Baru & Ubah Data via QtCharts."""
        if not HAS_QTCHARTS or not self.chart_baru_donut or not self.summary_stats.get('per_kec'):
            return

        bg_col = QColor("#201844" if self.is_dark_mode else "#FFFFFF")
        fg_col = QColor("#FFFFFF" if self.is_dark_mode else "#0F2C59")
        sub_col = QColor("#A59AC5" if self.is_dark_mode else "#64748B")
        grid_col = QColor("#2F225E" if self.is_dark_mode else "#E2E8F0")

        # 1. Donut Baru vs Ubah
        self.chart_baru_donut.removeAllSeries()
        donut = QPieSeries()
        donut.setHoleSize(0.60)

        baru_dict = self.extracted_data.get('baru_ubah', {}) or self.extracted_data.get('baru', {})
        tot_b_lk = 0
        tot_b_pr = 0
        tot_u_lk = 0
        tot_u_pr = 0
        for row in baru_dict.values():
            if isinstance(row, list) and len(row) >= 6:
                tot_b_lk += row[0]
                tot_b_pr += row[1]
                tot_u_lk += row[3]
                tot_u_pr += row[4]

        if tot_b_lk > 0:
            s1 = donut.append(f"Baru Lk ({tot_b_lk:,})", tot_b_lk)
            s1.setColor(QColor("#10B981"))
            s1.setLabelVisible(False)
            s1.setLabelColor(fg_col)
        if tot_b_pr > 0:
            s2 = donut.append(f"Baru Pr ({tot_b_pr:,})", tot_b_pr)
            s2.setColor(QColor("#34D399"))
            s2.setLabelVisible(False)
            s2.setLabelColor(fg_col)
        if tot_u_lk > 0:
            s3 = donut.append(f"Ubah Lk ({tot_u_lk:,})", tot_u_lk)
            s3.setColor(QColor("#F59E0B"))
            s3.setLabelVisible(False)
            s3.setLabelColor(fg_col)
        if tot_u_pr > 0:
            s4 = donut.append(f"Ubah Pr ({tot_u_pr:,})", tot_u_pr)
            s4.setColor(QColor("#FBBF24"))
            s4.setLabelVisible(False)
            s4.setLabelColor(fg_col)

        self.chart_baru_donut.addSeries(donut)
        self._apply_chart_theme(self.chart_baru_donut, "Proporsi Baru vs Ubah Data", fg_col, bg_col, sub_col, grid_col)

        # 2. Bar Chart Baru vs Ubah per Kecamatan
        self.chart_baru_bar.removeAllSeries()
        for ax in list(self.chart_baru_bar.axes()):
            self.chart_baru_bar.removeAxis(ax)

        set_b = QBarSet("Pemilih Baru")
        set_b.setColor(QColor("#10B981"))
        set_u = QBarSet("Ubah Data")
        set_u.setColor(QColor("#F59E0B"))

        categories = []
        max_val = 10
        for kec, _ in core.DEFAULT_KECAMATAN:
            categories.append(kec)
            b_row = baru_dict.get(kec, [0]*6)
            b_tot = b_row[2] if isinstance(b_row, list) and len(b_row) > 2 else 0
            u_tot = b_row[5] if isinstance(b_row, list) and len(b_row) > 5 else 0
            set_b.append(b_tot)
            set_u.append(u_tot)
            max_val = max(max_val, b_tot, u_tot)

        series = QBarSeries()
        series.append(set_b)
        series.append(set_u)
        self.chart_baru_bar.addSeries(series)

        ax_x = QBarCategoryAxis()
        ax_x.append(categories)
        self.chart_baru_bar.addAxis(ax_x, Qt.AlignBottom)
        series.attachAxis(ax_x)

        ax_y = QValueAxis()
        ax_y.setRange(0, max_val * 1.2 + 1)
        ax_y.setLabelFormat("%d")
        self.chart_baru_bar.addAxis(ax_y, Qt.AlignLeft)
        series.attachAxis(ax_y)

        self._apply_chart_theme(self.chart_baru_bar, "Komparasi Pemilih Baru vs Ubah per Kecamatan", fg_col, bg_col, sub_col, grid_col)

    def _render_disabilitas_charts(self):
        """Merender visualisasi Ragam Disabilitas via QtCharts."""
        if not HAS_QTCHARTS or not self.chart_dis_donut or not self.summary_stats.get('per_kec'):
            return

        bg_col = QColor("#201844" if self.is_dark_mode else "#FFFFFF")
        fg_col = QColor("#FFFFFF" if self.is_dark_mode else "#0F2C59")
        sub_col = QColor("#A59AC5" if self.is_dark_mode else "#64748B")
        grid_col = QColor("#2F225E" if self.is_dark_mode else "#E2E8F0")

        # 1. Donut 6 Ragam Disabilitas
        self.chart_dis_donut.removeAllSeries()
        donut = QPieSeries()
        donut.setHoleSize(0.60)

        dis_labels = ["Fisik", "Intelektual", "Mental", "Wicara", "Rungu", "Netra"]
        dis_colors = ["#8B5CF6", "#EC4899", "#F59E0B", "#06B6D4", "#10B981", "#6366F1"]
        dis_dict = self.extracted_data.get('disabilitas', {})

        sums = [0] * 6
        for row in dis_dict.values():
            if isinstance(row, list):
                for idx in range(min(6, len(row))):
                    sums[idx] += row[idx]

        for label, val, col in zip(dis_labels, sums, dis_colors):
            if val > 0:
                s = donut.append(f"{label} ({val:,})", val)
                s.setColor(QColor(col))
                s.setLabelVisible(False)
                s.setLabelColor(fg_col)

        self.chart_dis_donut.addSeries(donut)
        self._apply_chart_theme(self.chart_dis_donut, "Proporsi 6 Ragam Disabilitas (QPieSeries)", fg_col, bg_col, sub_col, grid_col)

        # 2. Bar Disabilitas per Kecamatan
        self.chart_dis_bar.removeAllSeries()
        for ax in list(self.chart_dis_bar.axes()):
            self.chart_dis_bar.removeAxis(ax)

        set_dis = QBarSet("Total Disabilitas")
        set_dis.setColor(QColor("#8B5CF6"))

        categories = []
        max_val = 10
        for kec, _ in core.DEFAULT_KECAMATAN:
            categories.append(kec)
            d_row = dis_dict.get(kec, [0]*7)
            tot_d = d_row[6] if isinstance(d_row, list) and len(d_row) > 6 else (sum(d_row[:6]) if isinstance(d_row, list) else 0)
            set_dis.append(tot_d)
            max_val = max(max_val, tot_d)

        series = QBarSeries()
        series.append(set_dis)
        self.chart_dis_bar.addSeries(series)

        ax_x = QBarCategoryAxis()
        ax_x.append(categories)
        self.chart_dis_bar.addAxis(ax_x, Qt.AlignBottom)
        series.attachAxis(ax_x)

        ax_y = QValueAxis()
        ax_y.setRange(0, max_val * 1.2 + 1)
        ax_y.setLabelFormat("%d")
        self.chart_dis_bar.addAxis(ax_y, Qt.AlignLeft)
        series.attachAxis(ax_y)

        self._apply_chart_theme(self.chart_dis_bar, "Penyebaran Pemilih Disabilitas per Kecamatan", fg_col, bg_col, sub_col, grid_col)

    # ──────────────────────────────────────────────────────────────────────────
    # TIMELINE REPOSITORY & MULTI-PERIOD COMPARISON METHODS
    # ──────────────────────────────────────────────────────────────────────────
    def refresh_timeline_ui(self):
        """Memperbarui tabel repositori timeline dan combobox pilihan rentang periode."""
        if not hasattr(self, 'table_timeline_repo') or self.table_timeline_repo is None:
            return

        self.timeline_datasets.sort(key=lambda d: d.get('sort_key', (2026, 9, 30, 0)))

        self.table_timeline_repo.setRowCount(len(self.timeline_datasets))
        labels = []
        for idx, d in enumerate(self.timeline_datasets):
            labels.append(d['label'])
            fn_display = os.path.basename(d.get('file', '')) if d.get('file') and "Baseline" not in d.get('file', '') else "(Baseline BA TW Sebelumnya)"
            vals = [
                str(idx + 1), d['label'], f"{d['total_kpu']:,}", f"{d['tot_baru']:,}",
                f"{d['tot_tms']:,}", f"{d['tot_disabilitas']:,}", str(d['tot_tps']), fn_display
            ]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*5 + [Qt.AlignLeft | Qt.AlignVCenter]
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                item = QTableWidgetItem(str(v))
                item.setTextAlignment(al)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.table_timeline_repo.setItem(idx, ci, item)

        self.table_timeline_repo.resizeColumnsToContents()
        self.table_timeline_repo.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_timeline_repo.horizontalHeader().setSectionResizeMode(7, QHeaderView.Stretch)

        # Update comboboxes
        if labels and hasattr(self, 'combo_comp_time_start'):
            self.combo_comp_time_start.blockSignals(True)
            self.combo_comp_time_end.blockSignals(True)

            self.combo_comp_time_start.clear()
            self.combo_comp_time_start.addItems(labels)
            self.combo_comp_time_end.clear()
            self.combo_comp_time_end.addItems(labels)

            s_idx = max(0, min(self.current_time_start_idx, len(labels) - 1))
            e_idx = max(0, min(self.current_time_end_idx, len(labels) - 1))
            if s_idx == e_idx and len(labels) >= 2:
                e_idx = len(labels) - 1

            self.current_time_start_idx = s_idx
            self.current_time_end_idx = e_idx

            self.combo_comp_time_start.setCurrentIndex(s_idx)
            self.combo_comp_time_end.setCurrentIndex(e_idx)

            self.combo_comp_time_start.blockSignals(False)
            self.combo_comp_time_end.blockSignals(False)

    def add_timeline_files_dialog(self):
        fns, _ = QFileDialog.getOpenFileNames(
            self,
            "Pilih Berkas Sidalih / Snapshot untuk Ditambahkan ke Timeline",
            "",
            "File Sidalih / Snapshot (*.mhtml *.html *.htm *.pdpb *.json);;Semua File (*.*)"
        )
        if fns:
            count = 0
            for fn in fns:
                abs_fn = os.path.abspath(fn)
                existing = [d for d in self.timeline_datasets if os.path.abspath(d.get('file', '')) == abs_fn]
                if not existing:
                    try:
                        d = core.parse_dataset_summary(fn)
                        self.timeline_datasets.append(d)
                        count += 1
                    except Exception as e:
                        print(f"Error parsing {fn}: {e}")
            self.refresh_timeline_ui()
            if count > 0:
                QMessageBox.information(self, "Sukses", f"Berhasil menambahkan {count} berkas periode ke dalam repositori timeline.")
                self.run_comparison_analysis()
            else:
                QMessageBox.information(self, "Informasi", "Berkas yang dipilih sudah terdaftar di dalam repositori timeline.")

    def scan_folder_for_sidalih(self, notify=True):
        target_dir = os.path.dirname(self.current_file) if self.current_file and os.path.exists(self.current_file) else os.getcwd()
        found_files = []
        for ext in ('*.mhtml', '*.html', '*.htm', '*.pdpb'):
            found_files.extend(glob.glob(os.path.join(target_dir, ext)))

        added = 0
        for fn in found_files:
            abs_fn = os.path.abspath(fn)
            if not any(os.path.abspath(d.get('file', '')) == abs_fn for d in self.timeline_datasets):
                try:
                    d = core.parse_dataset_summary(fn)
                    self.timeline_datasets.append(d)
                    added += 1
                except Exception:
                    pass

        self.refresh_timeline_ui()
        if notify:
            if added > 0:
                QMessageBox.information(self, "Pindai Selesai", f"Ditemukan dan dimuat {added} berkas periode baru dari folder:\n{target_dir}")
                self.run_comparison_analysis()
            else:
                QMessageBox.information(self, "Pindai Selesai", "Seluruh berkas Sidalih di folder sudah terdaftar di timeline.")

    def ensure_baseline_in_timeline(self):
        has_base = any("Baseline" in d.get('label', '') for d in self.timeline_datasets)
        if not has_base:
            base_item = core.synthesize_baseline_summary(self.pemilih_awal_dict, label="Baseline TW II (Juni 2026)")
            self.timeline_datasets.insert(0, base_item)
        self.refresh_timeline_ui()
        self.run_comparison_analysis()

    def remove_selected_timeline_item(self):
        selected_rows = self.table_timeline_repo.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "Peringatan", "Silakan pilih periode yang ingin dihapus pada tabel pustaka!")
            return
        row = selected_rows[0].row()
        lbl_item = self.table_timeline_repo.item(row, 1)
        if not lbl_item:
            return
        lbl = lbl_item.text()
        if len(self.timeline_datasets) <= 2:
            QMessageBox.warning(self, "Peringatan", "Minimal harus tersisa 2 periode untuk analisis komparasi!")
            return
        self.timeline_datasets = [d for d in self.timeline_datasets if d['label'] != lbl]
        self.refresh_timeline_ui()
        self.run_comparison_analysis()

    def on_timeline_preset_changed(self):
        preset = self.combo_comp_preset.currentText()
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

        self.combo_comp_time_start.blockSignals(True)
        self.combo_comp_time_end.blockSignals(True)
        self.combo_comp_time_start.setCurrentIndex(self.current_time_start_idx)
        self.combo_comp_time_end.setCurrentIndex(self.current_time_end_idx)
        self.combo_comp_time_start.blockSignals(False)
        self.combo_comp_time_end.blockSignals(False)

        self.run_comparison_analysis()

    def on_comp_timeline_changed(self):
        self.current_time_start_idx = self.combo_comp_time_start.currentIndex()
        self.current_time_end_idx = self.combo_comp_time_end.currentIndex()
        self.run_comparison_analysis()

    def get_active_timeline_slice(self):
        if not self.timeline_datasets:
            return []
        s = max(0, min(self.current_time_start_idx, len(self.timeline_datasets) - 1))
        e = max(0, min(self.current_time_end_idx, len(self.timeline_datasets) - 1))
        if s > e:
            s, e = e, s
        if s == e:
            if len(self.timeline_datasets) >= 2:
                if e < len(self.timeline_datasets) - 1:
                    e += 1
                else:
                    s = max(0, e - 1)
            else:
                return self.timeline_datasets
        return self.timeline_datasets[s : e + 1]

    def run_comparison_analysis(self):
        """Menjalankan komparasi mendalam dan regresi linier OLS deret waktu pada rentang periode terpilih."""
        if not hasattr(self, 'table_timeline_repo') or not self.summary_stats:
            return

        slice_data = self.get_active_timeline_slice()
        if len(slice_data) < 2:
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

            for kec, _ in core.DEFAULT_KECAMATAN:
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
            m, c, r2, s_yx = core.calculate_ols_regression(x_vals, y_vals)

            proj_mod_1 = int(round(m * N + c))
            proj_agr_1 = int(round(m * N + c + max(1.0, abs(m) * 0.4 + s_yx)))
            proj_kons_1 = int(round(m * N + c - max(1.0, abs(m) * 0.4 + s_yx)))

            proj_mod_2 = int(round(m * (N + 1) + c))
            proj_agr_2 = int(round(m * (N + 1) + c + max(2.0, abs(m) * 0.6 + s_yx * 1.4)))
            proj_kons_2 = int(round(m * (N + 1) + c - max(2.0, abs(m) * 0.6 + s_yx * 1.4)))

            # 3. Model Deteksi Anomali Kematian Statistik
            cdr_quarterly = 6.5 / 4.0 / 1000.0
            expected_deaths = int(round(target_data['total_kpu'] * cdr_quarterly))
            actual_deaths = 0
            if 'tms_raw' in target_data and target_data['tms_raw']:
                for r in target_data['tms_raw'].values():
                    if isinstance(r, list) and len(r) > 0:
                        actual_deaths += r[0]
            death_gap = expected_deaths - actual_deaths

            # 4. Update 6 KPI Cards Komparasi
            self.kpi_c_aktif.update_metrics(f"{d_aktif:+d}", f"{pct_growth:+.2f}%", f"{pct_growth:+.2f}%")
            self.kpi_c_rate.update_metrics(f"{cqgr:+.2f}%", "Rerata per Periode", "CQGR")
            self.kpi_c_baru.update_metrics(f"{d_baru:+d}", f"Terkini: {target_data['tot_baru']:,}", "Inflow")
            self.kpi_c_tms.update_metrics(f"{d_tms:+d}", f"Terkini: {target_data['tot_tms']:,}", "Outflow")
            self.kpi_c_proj.update_metrics(f"{proj_mod_1:,}", f"Agresif: {proj_agr_1:,} | Kons: {proj_kons_1:,}", "T+1")
            crit_txt = "AMAN" if critical_count == 0 else f"{critical_count} KEC"
            self.kpi_c_tps.update_metrics(crit_txt, f"Ambang >500: {critical_count} Titik", "Kritis" if critical_count > 0 else "Normal")

            # 5. Render Sub-Tampilan
            self.render_comp_table(base_data, target_data, deltas_kec, d_aktif, d_baru, d_tms, d_dis)
            self.render_comp_charts(slice_data, deltas_kec, m, c, r2, s_yx,
                                    proj_kons_1, proj_mod_1, proj_agr_1,
                                    proj_kons_2, proj_mod_2, proj_agr_2)
            self.render_comp_volatility(slice_data, deltas_kec, base_data, target_data)
            self.render_comp_narrative(slice_data, base_data, target_data, deltas_kec, d_aktif, pct_growth, cqgr, d_baru, d_tms, d_dis,
                                      m, c, r2, s_yx, proj_kons_1, proj_mod_1, proj_agr_1, proj_kons_2, proj_mod_2, proj_agr_2,
                                      expected_deaths, actual_deaths, death_gap, critical_kec_list)

        except Exception as e:
            print(f"Error running comparison analysis: {e}")

    def render_comp_table(self, base, target, deltas_kec, d_aktif, d_baru, d_tms, d_dis):
        self.table_comp.setRowCount(len(core.DEFAULT_KECAMATAN) + 1)
        for ri, (kec, _) in enumerate(core.DEFAULT_KECAMATAN):
            d = deltas_kec[kec]
            pct_str = f"{d['pct']:+.2f}%" if d['pct'] != 0 else "0.00%"
            status_str = "Tumbuh (+)" if d['delta_aktif'] > 0 else ("Menyusut (-)" if d['delta_aktif'] < 0 else "Tetap")

            vals = [
                kec, f"{d['aktif_base']:,}", f"{d['aktif_target']:,}", f"{d['delta_aktif']:+d}",
                pct_str, f"{d['baru_base']:,}", f"{d['baru_target']:,}", f"{d['tms_base']:,}",
                f"{d['tms_target']:,}", f"{d['dis_base']:,}", f"{d['dis_target']:,}",
                str(d['tps']), f"{d['beban_base']:.1f}", f"{d['beban_target']:.1f}", status_str
            ]
            aligns = [Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*10 + [Qt.AlignCenter, Qt.AlignRight | Qt.AlignVCenter, Qt.AlignRight | Qt.AlignVCenter, Qt.AlignCenter]
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                item = QTableWidgetItem(str(v))
                item.setTextAlignment(al)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if ci == 3 and d['delta_aktif'] < 0:
                    item.setForeground(QColor('#F87171' if self.is_dark_mode else '#DC2626'))
                elif ci == 3 and d['delta_aktif'] > 0:
                    item.setForeground(QColor('#34D399' if self.is_dark_mode else '#15803D'))
                self.table_comp.setItem(ri, ci, item)

        # Row Total
        pct_tot = (d_aktif / base['total_kpu'] * 100) if base['total_kpu'] > 0 else 0
        tot_beban_b = (base['total_kpu'] / max(1, base['tot_tps'])) if base['tot_tps'] > 0 else 0
        tot_beban_t = (target['total_kpu'] / max(1, target['tot_tps'])) if target['tot_tps'] > 0 else 0
        tot_status = "Tumbuh (+)" if d_aktif > 0 else ("Menyusut (-)" if d_aktif < 0 else "Tetap")

        tot_vals = [
            "JUMLAH TOTAL", f"{base['total_kpu']:,}", f"{target['total_kpu']:,}", f"{d_aktif:+d}",
            f"{pct_tot:+.2f}%", f"{base['tot_baru']:,}", f"{target['tot_baru']:,}", f"{base['tot_tms']:,}",
            f"{target['tot_tms']:,}", f"{base['tot_disabilitas']:,}", f"{target['tot_disabilitas']:,}",
            str(target['tot_tps'] if target['tot_tps'] > 0 else base['tot_tps']),
            f"{tot_beban_b:.1f}", f"{tot_beban_t:.1f}", tot_status
        ]
        aligns = [Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*10 + [Qt.AlignCenter, Qt.AlignRight | Qt.AlignVCenter, Qt.AlignRight | Qt.AlignVCenter, Qt.AlignCenter]
        for ci, (v, al) in enumerate(zip(tot_vals, aligns)):
            item = QTableWidgetItem(str(v))
            item.setTextAlignment(al)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            fnt = item.font(); fnt.setBold(True); item.setFont(fnt)
            self.table_comp.setItem(len(core.DEFAULT_KECAMATAN), ci, item)

        self.table_comp.resizeColumnsToContents()
        self.table_comp.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)

    def render_comp_charts(self, slice_data, deltas_kec, m, c, r2, s_yx,
                           proj_kons_1, proj_mod_1, proj_agr_1,
                           proj_kons_2, proj_mod_2, proj_agr_2):
        if not hasattr(self, 'axes_comp') or self.axes_comp is None:
            return

        ax1, ax2 = self.axes_comp
        ax1.clear()
        ax2.clear()

        bg_card   = '#201844' if self.is_dark_mode else '#FFFFFF'
        fg_text   = '#FFFFFF' if self.is_dark_mode else '#0F2C59'
        sub_text  = '#A59AC5' if self.is_dark_mode else '#334155'
        border_col= '#36286B' if self.is_dark_mode else '#CBD5E1'
        self.fig_comp.patch.set_facecolor(bg_card)

        for ax in (ax1, ax2):
            ax.set_facecolor(bg_card)
            ax.tick_params(colors=sub_text, which='both')
            ax.xaxis.label.set_color(sub_text)
            ax.yaxis.label.set_color(sub_text)
            for spine in ax.spines.values():
                spine.set_color(border_col)

        # Chart 1: Bar Chart Pertumbuhan Bersih per Kecamatan (Start to End)
        sorted_kecs = sorted(deltas_kec.items(), key=lambda x: x[1]['delta_aktif'])
        k_names = [k for k, _ in sorted_kecs]
        k_deltas = [d['delta_aktif'] for _, d in sorted_kecs]
        colors = ['#10B981' if v >= 0 else '#EF4444' for v in k_deltas]

        y_pos = range(len(k_names))
        bars1 = ax1.barh(y_pos, k_deltas, color=colors, alpha=0.88, height=0.62)
        ax1.set_yticks(y_pos)
        ax1.set_yticklabels(k_names, fontsize=7.5, color=sub_text)
        ax1.axvline(0, color=border_col, linestyle='-', linewidth=0.8)
        ax1.margins(x=0.22, y=0.04)
        ax1.grid(axis='x', linestyle='--', alpha=0.35, color=border_col)
        ax1.set_title(f"Pertumbuhan Bersih Pemilih ({slice_data[0]['label']} → {slice_data[-1]['label']})",
                      fontsize=9, fontweight='bold', color=fg_text, pad=6)

        for bar, val in zip(bars1, k_deltas):
            w = bar.get_width()
            offset = 3 if w >= 0 else -3
            ha_val = 'left' if w >= 0 else 'right'
            ax1.annotate(f"{val:+d}", xy=(w, bar.get_y() + bar.get_height()/2),
                         xytext=(offset, 0), textcoords="offset points",
                         ha=ha_val, va='center', fontsize=7.5, fontweight='bold',
                         color='#34D399' if val >= 0 else '#F87171')

        # Chart 2: Garis Tren Historis & Proyeksi 3 Skenario Deret Waktu Multi-Periode
        N = len(slice_data)
        hist_x = list(range(N))
        hist_y = [d['total_kpu'] for d in slice_data]
        short_labels = [d['label'].replace("Triwulan ", "TW ").replace(" (September 2026)", " (Sep)").replace(" (Juni 2026)", " (Jun)").replace(" (Desember 2026)", " (Des)").replace(" (Maret 2027)", " (Mar)") for d in slice_data]

        line_col = '#8B5CF6' if self.is_dark_mode else '#1F497D'
        ax2.plot(hist_x, hist_y, color=line_col, linewidth=2.4, marker='o', markersize=6, label='Realisasi Historis')

        px = [N - 1, N, N + 1]
        p_mod = [hist_y[-1], proj_mod_1, proj_mod_2]
        p_agr = [hist_y[-1], proj_agr_1, proj_agr_2]
        p_kons = [hist_y[-1], proj_kons_1, proj_kons_2]

        ax2.plot(px, p_mod, color='#06B6D4', linewidth=2.0, linestyle='--', marker='o', markersize=5, label=f'Moderat ({proj_mod_1:,})')
        ax2.plot(px, p_agr, color='#10B981', linewidth=1.6, linestyle=':', marker='^', markersize=5, label=f'Agresif ({proj_agr_1:,})')
        ax2.plot(px, p_kons, color='#F59E0B', linewidth=1.6, linestyle=':', marker='v', markersize=5, label=f'Konservatif ({proj_kons_1:,})')
        ax2.fill_between(px, p_kons, p_agr, color='#06B6D4', alpha=0.15, label='Rentang Kepercayaan')

        all_x = list(range(N + 2))
        all_lbls = short_labels + ['Proyeksi (T+1)', 'Proyeksi (T+2)']
        ax2.set_xticks(all_x)
        ax2.set_xticklabels(all_lbls, fontsize=7.2, rotation=20, ha='right', color=sub_text)
        ax2.margins(x=0.08, y=0.20)
        ax2.grid(axis='both', linestyle='--', alpha=0.35, color=border_col)
        ax2.set_title(f"Tren Deret Waktu & Proyeksi 3 Skenario (Model OLS R²: {r2:.2f})", fontsize=9, fontweight='bold', color=fg_text, pad=6)

        for i, val in enumerate(hist_y):
            ax2.annotate(f"{val:,}", (i, val), xytext=(0, 6), textcoords="offset points", ha='center', fontsize=7.2, fontweight='bold', color=line_col)
        ax2.annotate(f"{proj_mod_1:,}", (N, proj_mod_1), xytext=(0, 6), textcoords="offset points", ha='center', fontsize=7.2, fontweight='bold', color='#06B6D4')
        ax2.annotate(f"{proj_mod_2:,}", (N + 1, proj_mod_2), xytext=(0, 6), textcoords="offset points", ha='center', fontsize=7.2, fontweight='bold', color='#06B6D4')

        leg = ax2.legend(loc='upper left', fontsize=7.0, framealpha=0.88)
        if leg:
            leg.get_frame().set_facecolor('#181135' if self.is_dark_mode else '#FFFFFF')
            leg.get_frame().set_edgecolor(border_col)
            for t in leg.get_texts():
                t.set_color(fg_text)

        try:
            self.fig_comp.tight_layout()
        except Exception:
            pass
        self.canvas_comp.draw()

        # Populate Native QtCharts for Komparasi
        if HAS_QTCHARTS and hasattr(self, 'chart_comp_bar') and self.chart_comp_bar:
            self.chart_comp_bar.removeAllSeries()
            for ax in list(self.chart_comp_bar.axes()):
                self.chart_comp_bar.removeAxis(ax)

            sorted_kecs = sorted(deltas_kec.items(), key=lambda x: x[1]['delta_aktif'])
            set_pos = QBarSet("Pertumbuhan Positif (+)")
            set_pos.setColor(QColor("#10B981"))
            set_neg = QBarSet("Pertumbuhan Negatif (-)")
            set_neg.setColor(QColor("#EF4444"))

            categories = []
            max_v = 10
            for k, d in sorted_kecs:
                categories.append(k)
                val = d['delta_aktif']
                max_v = max(max_v, abs(val))
                if val >= 0:
                    set_pos.append(val)
                    set_neg.append(0)
                else:
                    set_pos.append(0)
                    set_neg.append(abs(val))

            series_b = QBarSeries()
            series_b.append(set_pos)
            series_b.append(set_neg)
            self.chart_comp_bar.addSeries(series_b)

            ax_x = QBarCategoryAxis()
            ax_x.append(categories)
            self.chart_comp_bar.addAxis(ax_x, Qt.AlignBottom)
            series_b.attachAxis(ax_x)

            ax_y = QValueAxis()
            ax_y.setRange(0, max_v * 1.25)
            self.chart_comp_bar.addAxis(ax_y, Qt.AlignLeft)
            series_b.attachAxis(ax_y)

            bg_c = QColor("#201844" if self.is_dark_mode else "#FFFFFF")
            fg_c = QColor("#FFFFFF" if self.is_dark_mode else "#0F2C59")
            sub_c = QColor("#A59AC5" if self.is_dark_mode else "#64748B")
            grid_c = QColor("#2F225E" if self.is_dark_mode else "#E2E8F0")

            self._apply_chart_theme(self.chart_comp_bar, f"Pertumbuhan Bersih ({slice_data[0]['label']} → {slice_data[-1]['label']})", fg_c, bg_c, sub_c, grid_c)

        if HAS_QTCHARTS and hasattr(self, 'chart_comp_spline') and self.chart_comp_spline:
            self.chart_comp_spline.removeAllSeries()
            for ax in list(self.chart_comp_spline.axes()):
                self.chart_comp_spline.removeAxis(ax)

            spline_hist = QSplineSeries()
            spline_hist.setName("Realisasi Historis")
            spline_hist.setPen(QPen(QColor("#8B5CF6"), 3))

            for i, d in enumerate(slice_data):
                spline_hist.append(QPointF(i, d.get('total_kpu', 0)))

            area = QAreaSeries(spline_hist)
            area.setName("Area Historis")
            grad = QLinearGradient(QPointF(0, 0), QPointF(0, 1))
            grad.setCoordinateMode(QLinearGradient.ObjectBoundingMode)
            grad.setColorAt(0.0, QColor(139, 92, 246, 120))
            grad.setColorAt(1.0, QColor(139, 92, 246, 0))
            area.setBrush(QBrush(grad))
            area.setPen(QPen(Qt.NoPen))

            self.chart_comp_spline.addSeries(area)
            self.chart_comp_spline.addSeries(spline_hist)

            # Proyeksi Line
            line_proj = QLineSeries()
            line_proj.setName(f"Proyeksi T+1 ({proj_mod_1:,})")
            pen_proj = QPen(QColor("#06B6D4"), 2, Qt.DashLine)
            line_proj.setPen(pen_proj)
            line_proj.append(QPointF(len(slice_data) - 1, slice_data[-1].get('total_kpu', 0)))
            line_proj.append(QPointF(len(slice_data), proj_mod_1))
            self.chart_comp_spline.addSeries(line_proj)

            self.chart_comp_spline.createDefaultAxes()
            bg_c = QColor("#201844" if self.is_dark_mode else "#FFFFFF")
            fg_c = QColor("#FFFFFF" if self.is_dark_mode else "#0F2C59")
            sub_c = QColor("#A59AC5" if self.is_dark_mode else "#64748B")
            grid_c = QColor("#2F225E" if self.is_dark_mode else "#E2E8F0")
            self._apply_chart_theme(self.chart_comp_spline, f"Tren Deret Waktu & Titik Proyeksi T+1 (OLS R²: {r2:.2f})", fg_c, bg_c, sub_c, grid_c)

    def render_comp_volatility(self, slice_data, deltas_kec, base, target):
        """Memperbarui tabel dan grafik pemeringkatan volatilitas."""
        if not hasattr(self, 'table_volatility') or not self.table_volatility:
            return

        proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
        proxy.summary_stats = self.summary_stats
        vol_data = proxy.calculate_volatility_dataset(slice_data)
        if not vol_data:
            return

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

        self.table_volatility.setRowCount(len(sorted_vol) + 1)
        for rank, (kec, d) in enumerate(sorted_vol):
            vals = [
                f"#{rank + 1}", kec, f"{d['aktif']:,}", f"{d['baru']:,}",
                f"{d['tms']:,}", f"{d['ubah']:,}", f"{d['gross_mutasi']:,}",
                f"{d['churn_rate']:.2f}%", f"{d['net_growth_pct']:+.2f}%", d['quadrant']
            ]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*7 + [Qt.AlignCenter]
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                item = QTableWidgetItem(str(v))
                item.setTextAlignment(al)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if ci == 7 and d['tier_code'] == 'HIGH':
                    item.setBackground(QColor('#7F1D1D' if self.is_dark_mode else '#FEE2E2'))
                    item.setForeground(QColor('#FCA5A5' if self.is_dark_mode else '#DC2626'))
                    fnt = item.font(); fnt.setBold(True); item.setFont(fnt)
                self.table_volatility.setItem(rank, ci, item)

        # Row Total
        tot_vals = [
            "—", "KABUPATEN (RERATA)", f"{tot_aktif:,}", f"{tot_baru:,}",
            f"{tot_tms:,}", f"{tot_ubah:,}", f"{tot_mutasi:,}",
            f"{kab_churn:.2f}%", f"{kab_net:+.2f}%", "RERATA DAERAH"
        ]
        aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*7 + [Qt.AlignCenter]
        for ci, (v, al) in enumerate(zip(tot_vals, aligns)):
            item = QTableWidgetItem(str(v))
            item.setTextAlignment(al)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            fnt = item.font(); fnt.setBold(True); item.setFont(fnt)
            self.table_volatility.setItem(len(sorted_vol), ci, item)

        self.table_volatility.resizeColumnsToContents()
        self.table_volatility.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

        # Render Charts on self.axes_vol
        if not hasattr(self, 'axes_vol') or self.axes_vol is None:
            return

        ax1, ax2 = self.axes_vol
        ax1.clear()
        ax2.clear()

        bg_card   = '#201844' if self.is_dark_mode else '#FFFFFF'
        fg_text   = '#FFFFFF' if self.is_dark_mode else '#0F2C59'
        sub_text  = '#A59AC5' if self.is_dark_mode else '#334155'
        border_col= '#36286B' if self.is_dark_mode else '#CBD5E1'
        self.fig_vol.patch.set_facecolor(bg_card)

        for ax in (ax1, ax2):
            ax.set_facecolor(bg_card)
            ax.tick_params(colors=sub_text, which='both')
            ax.xaxis.label.set_color(sub_text)
            ax.yaxis.label.set_color(sub_text)
            for spine in ax.spines.values():
                spine.set_color(border_col)

        # Chart 1: Bar chart peringkat volatilitas
        k_names = [proxy.get_short_names([k])[0] if hasattr(proxy, 'get_short_names') else k[:10] for k, _ in reversed(sorted_vol)]
        k_rates = [d['churn_rate'] for _, d in reversed(sorted_vol)]
        k_colors = [d.get('color', '#8B5CF6') for _, d in reversed(sorted_vol)]

        y_p = range(len(k_names))
        bars = ax1.barh(y_p, k_rates, color=k_colors, alpha=0.88, height=0.62)
        ax1.set_yticks(y_p)
        ax1.set_yticklabels(k_names, fontsize=7.2, color=sub_text)
        ax1.axvline(kab_churn, color='#8B5CF6' if self.is_dark_mode else '#1F497D', linestyle='--', linewidth=1.0, label=f'Rerata ({kab_churn:.2f}%)')
        ax1.margins(x=0.25, y=0.04)
        ax1.grid(axis='x', linestyle='--', alpha=0.35, color=border_col)
        ax1.set_title("Peringkat Laju Volatilitas (% Gross Churn)", fontsize=8.5, fontweight='bold', color=fg_text, pad=4)
        leg1 = ax1.legend(loc='lower right', fontsize=6.8, frameon=True)
        if leg1:
            leg1.get_frame().set_facecolor('#181135' if self.is_dark_mode else '#FFFFFF')
            leg1.get_frame().set_edgecolor(border_col)
            for t in leg1.get_texts(): t.set_color(fg_text)

        for bar, rate, (_, d) in zip(bars, k_rates, reversed(sorted_vol)):
            w = bar.get_width()
            ax1.annotate(f"{rate:.2f}%", xy=(w, bar.get_y() + bar.get_height()/2),
                         xytext=(3, 0), textcoords="offset points",
                         ha='left', va='center', fontsize=6.8, fontweight='bold', color=fg_text)

        # Chart 2: Matriks Kuadran Dinamika Wilayah
        xs = [d['net_growth_pct'] for _, d in sorted_vol]
        ys = [d['churn_rate'] for _, d in sorted_vol]
        sizes = [max(40, min(220, (d['aktif'] / max(1, tot_aktif)) * 500)) for _, d in sorted_vol]
        cols = [d.get('color', '#8B5CF6') for _, d in sorted_vol]

        ax2.scatter(xs, ys, s=sizes, c=cols, alpha=0.85, edgecolors=border_col, linewidth=0.8)
        med_y = sorted(ys)[len(ys)//2] if ys else 0
        ax2.axvline(0, color=border_col, linestyle='--', linewidth=0.8)
        ax2.axhline(med_y, color=border_col, linestyle='--', linewidth=0.8)

        for _, d in sorted_vol:
            short_k = proxy.get_short_names([_])[0] if hasattr(proxy, 'get_short_names') else _[:10]
            ax2.annotate(short_k, (d['net_growth_pct'], d['churn_rate']),
                         xytext=(0, 4), textcoords="offset points",
                         ha='center', fontsize=6.5, fontweight='bold', color=fg_text)

        ax2.set_xlabel("Pertumbuhan Bersih Net Growth (%)", fontsize=7.2, color=sub_text)
        ax2.set_ylabel("Volatilitas Mutasi (%)", fontsize=7.2, color=sub_text)
        ax2.set_title("Matriks Kuadran Tipologi Kerawanan Pengawasan", fontsize=8.5, fontweight='bold', color=fg_text, pad=4)
        ax2.grid(True, linestyle='--', alpha=0.35, color=border_col)
        ax2.margins(x=0.15, y=0.15)

        try:
            self.fig_vol.tight_layout()
        except Exception:
            pass
        self.canvas_vol.draw()

        # Populate Native QtCharts for Volatility
        if HAS_QTCHARTS and hasattr(self, 'chart_vol_qc') and self.chart_vol_qc:
            self.chart_vol_qc.removeAllSeries()
            for ax in list(self.chart_vol_qc.axes()):
                self.chart_vol_qc.removeAxis(ax)

            set_churn = QBarSet("Gross Churn Rate %")
            set_churn.setColor(QColor("#F59E0B"))

            categories = []
            max_v = 5.0
            for rank, (kec, d) in enumerate(sorted_vol):
                categories.append(kec)
                c_val = float(d['churn_rate'])
                set_churn.append(c_val)
                max_v = max(max_v, c_val)

            series_v = QBarSeries()
            series_v.append(set_churn)
            self.chart_vol_qc.addSeries(series_v)

            ax_x = QBarCategoryAxis()
            ax_x.append(categories)
            self.chart_vol_qc.addAxis(ax_x, Qt.AlignBottom)
            series_v.attachAxis(ax_x)

            ax_y = QValueAxis()
            ax_y.setRange(0, max_v * 1.25)
            self.chart_vol_qc.addAxis(ax_y, Qt.AlignLeft)
            series_v.attachAxis(ax_y)

            bg_c = QColor("#201844" if self.is_dark_mode else "#FFFFFF")
            fg_c = QColor("#FFFFFF" if self.is_dark_mode else "#0F2C59")
            sub_c = QColor("#A59AC5" if self.is_dark_mode else "#64748B")
            grid_c = QColor("#2F225E" if self.is_dark_mode else "#E2E8F0")

            self._apply_chart_theme(self.chart_vol_qc, "Peringkat Gross Churn Rate % per Kecamatan (QBarSeries)", fg_c, bg_c, sub_c, grid_c)

    def render_comp_narrative(self, slice_data, base, target, deltas_kec, d_aktif, pct_growth, cqgr, d_baru, d_tms, d_dis,
                              m, c, r2, s_yx, proj_kons_1, proj_mod_1, proj_agr_1, proj_kons_2, proj_mod_2, proj_agr_2,
                              exp_deaths, actual_deaths, death_gap, critical_kec_list):
        tgl = core.format_tanggal_indonesia(include_time=True)
        lines = [
            "=" * 92,
            "             BAWASLU KABUPATEN TOJO UNA-UNA | LAPORAN KOMPARASI & ANALISIS PREDIKTIF",
            "             PENGAWASAN DATA PEMILIH BERKELANJUTAN (PDPB) & PROYEKSI PERTUMBUHAN",
            "=" * 92,
            f"WAKTU PENARIKAN     : {tgl}",
            f"RENTANG ANALISIS    : {base['label']} s/d {target['label']} ({len(slice_data)} Periode Pengamatan)",
            "LEMBAGA PENGAWAS    : Bawaslu Kabupaten Tojo Una-Una (Divisi Pencegahan, Parmas & Humas)",
            "FOKUS ANALISIS      : Dinamika Pertumbuhan Wilayah, Deret Waktu, Anomali Kematian, Proyeksi & Beban TPS",
            "=" * 92,
            "",
            "1. RINGKASAN HASIL ANALISIS TIMELINE MULTI-PERIODE",
            "-" * 92,
            "1.1. Rincian Kronologis Periode Teramati:",
        ]
        for idx, d in enumerate(slice_data):
            lines.append(f"     [{idx+1}] {d['label']:<36}: {d['total_kpu']:,} Pemilih | Baru: {d['tot_baru']:,} | TMS: {d['tot_tms']:,}")
        lines += [
            "",
            "1.2. Perubahan Jumlah Pemilih Aktif:",
            f"     Terjadi perubahan bersih sebesar {d_aktif:+d} pemilih ({pct_growth:+.2f}%) dari periode {base['label']}",
            f"     ({base['total_kpu']:,} pemilih) menuju periode {target['label']} ({target['total_kpu']:,} pemilih).",
            f"     Laju pertumbuhan rata-rata per langkah (CQGR) tercatat sebesar {cqgr:+.2f}%.",
            "",
            "1.3. Dinamika Masuk dan Keluar (Inflow vs Outflow Terkini):",
            f"     - Penambahan Pemilih Baru (Inflow)  : {target['tot_baru']:,} pemilih",
            f"     - Pengurangan Pemilih TMS (Outflow) : {target['tot_tms']:,} pemilih",
            f"     - Perubahan Bersih (Net Growth)     : {target['tot_baru'] - target['tot_tms']:+d} pemilih",
            "",
            "2. MODEL REGRESI LINIER DERET WAKTU (OLS) & PROYEKSI PERTUMBUHAN",
            "-" * 92,
            f"2.1. Parameter Model Matematis: y = {m:+.2f}x + {c:.2f} (Koefisien Determinasi R²: {r2:.4f}, Standard Error: ±{s_yx:.1f})",
            "2.2. Proyeksi Triwulan Berikutnya (T+1):",
            f"     - Skenario Realistis / Moderat (Baseline OLS) : {proj_mod_1:,} pemilih ({proj_mod_1 - target['total_kpu']:+d})",
            f"     - Skenario Agresif (Batas Atas Optimis)        : {proj_agr_1:,} pemilih ({proj_agr_1 - target['total_kpu']:+d})",
            f"     - Skenario Konservatif (Batas Bawah Minimum)   : {proj_kons_1:,} pemilih ({proj_kons_1 - target['total_kpu']:+d})",
            "",
            "2.3. Proyeksi Jangka Menengah (T+2):",
            f"     - Skenario Realistis / Moderat (Baseline OLS) : {proj_mod_2:,} pemilih ({proj_mod_2 - target['total_kpu']:+d})",
            f"     - Skenario Agresif (Batas Atas Optimis)        : {proj_agr_2:,} pemilih ({proj_agr_2 - target['total_kpu']:+d})",
            f"     - Skenario Konservatif (Batas Bawah Minimum)   : {proj_kons_2:,} pemilih ({proj_kons_2 - target['total_kpu']:+d})",
            "",
            "3. ANALISIS ANOMALI KEMATIAN STATISTIK (CDR BENCHMARK)",
            "-" * 92,
            f"3.1. Estimasi Mortalitas Statistik BPS (CDR 6.5 per 1.000 / Kuartal): ~{exp_deaths:,} jiwa",
            f"3.2. Realisasi TMS Meninggal Tercatat Sidalih               : {actual_deaths:,} jiwa",
            f"3.3. Gap / Selisih Pelaporan Kematian Terindikasi           : {death_gap:,} jiwa",
        ]
        if death_gap > 0:
            lines.append("     STATUS: POTENSI UNDER-REPORTING! Terdapat pemilih meninggal dunia yang belum tercoret.")
        else:
            lines.append("     STATUS: PELAPORAN OPTIMAL. TMS meninggal sejalan dengan estimasi mortalitas daerah.")

        lines += [
            "",
            "4. ANALISIS BEBAN & TITIK KRITIS KAPASITAS TPS (>500 PEMILIH)",
            "-" * 92,
        ]
        if critical_kec_list:
            lines.append(f"PERINGATAN: Ditemukan {len(critical_kec_list)} kecamatan dengan beban TPS mendekati/melebihi ambang batas 500 pemilih:")
            for kec, beban_t, proj_beban, tps_cnt, extra_tps in critical_kec_list:
                lines.append(f"  - {kec:<20}: Beban Sekarang {beban_t:.1f}/TPS | Proyeksi {proj_beban:.1f}/TPS | Butuh Tambahan ~{extra_tps} TPS")
        else:
            lines.append("STATUS AMAN: Seluruh TPS berada dalam kapasitas wajar di bawah ambang batas 500 pemilih per TPS.")

        lines += [
            "",
            "5. REKOMENDASI TAKTIS PENGAWASAN BAWASLU KABUPATEN TOJO UNA-UNA",
            "-" * 92,
            "1. Menjadikan kecamatan dengan laju volatilitas mutasi tertinggi sebagai lokus prioritas uji petik.",
            "2. Berkoordinasi intensif dengan Dinas Kependudukan dan Pencatatan Sipil terkait sinkronisasi data kematian (akta kematian).",
            "3. Memberikan atensi khusus terhadap wilayah kepulauan / perairan terkait pemutakhiran elemen data dan pemilih pemula.",
            "4. Menyiapkan mitigasi restrukturisasi TPS di wilayah yang beban TPS-nya mendekati batas maksimal regulasi.",
            "=" * 92,
        ]
        self.txt_comp.setPlainText("\n".join(lines))

    def export_comp_chart_png(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Grafik Komparasi PNG",
                                            f"Grafik_Komparasi_PDPB_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png",
                                            "Portable Network Graphics (*.png)")
        if fn:
            try:
                if hasattr(self, 'comp_chart_stack') and self.comp_chart_stack.currentIndex() == 0 and hasattr(self, 'widget_comp_qtcharts'):
                    pix = self.widget_comp_qtcharts.grab()
                    pix.save(fn, "PNG")
                elif hasattr(self, 'fig_comp'):
                    self.fig_comp.savefig(fn, dpi=300, bbox_inches='tight')
                QMessageBox.information(self, "Sukses", f"Grafik komparasi berhasil disimpan ke:\n{fn}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Gagal menyimpan gambar:\n{e}")

    def export_volatility_chart_png(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Grafik Volatilitas PNG",
                                            f"Grafik_Volatilitas_PDPB_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png",
                                            "Portable Network Graphics (*.png)")
        if fn:
            try:
                if hasattr(self, 'vol_chart_stack') and self.vol_chart_stack.currentIndex() == 0 and hasattr(self, 'view_vol_qc'):
                    pix = self.view_vol_qc.grab()
                    pix.save(fn, "PNG")
                elif hasattr(self, 'fig_vol'):
                    self.fig_vol.savefig(fn, dpi=300, bbox_inches='tight')
                QMessageBox.information(self, "Sukses", f"Grafik volatilitas berhasil disimpan ke:\n{fn}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Gagal menyimpan gambar:\n{e}")

    def copy_volatility_table(self):
        if not hasattr(self, 'table_volatility'):
            return
        lines = []
        headers = [self.table_volatility.horizontalHeaderItem(c).text() for c in range(self.table_volatility.columnCount())]
        lines.append("\t".join(headers))
        for r in range(self.table_volatility.rowCount()):
            row_vals = []
            for c in range(self.table_volatility.columnCount()):
                it = self.table_volatility.item(r, c)
                row_vals.append(it.text() if it else "")
            lines.append("\t".join(row_vals))
        QApplication.clipboard().setText("\n".join(lines))
        self.statusBar().showMessage("Tabel volatilitas berhasil disalin ke clipboard.", 4000)

    def copy_comp_narrative(self):
        if hasattr(self, 'txt_comp'):
            QApplication.clipboard().setText(self.txt_comp.toPlainText())
            self.statusBar().showMessage("Teks laporan intelijen berhasil disalin ke clipboard.", 4000)

    # ──────────────────────────────────────────────────────────────────────────
    # NARASI SARAN & LAPORAN EKSEKUTIF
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
                "   Rincian sebaran kecamatan:",
            ]
            for kec, diff, c3, kpu, tms, baru in discreps:
                lines.append(f"   - {kec:<20}: BA Seharusnya {c3-tms+baru:,} | Sidalih {kpu:,} | Selisih {diff:+d}")

            lines += [
                "\n2. SARAN PERBAIKAN KEPADA KPU KABUPATEN TOJO UNA-UNA:",
                "   a. Melakukan audit by name by address terhadap pemilih yang menjadi sumber selisih.",
                "   b. Memberikan penjelasan tertulis mengenai status data dalam Berita Acara Pleno.",
                "   c. Memastikan data telah disinkronkan sebelum penetapan resmi.",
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

        periode_label = "Triwulan III Tahun 2026 (Bulan September 2026)"
        proxy.periode_entry      = _Entry(periode_label)
        proxy.combo_mode_tahapan = _Combo(self.combo_mode_tahapan.currentText())
        proxy.txt_laporan        = _Txt()
        proxy.generate_laporan_eksekutif()

        self.txt_laporan.setPlainText(proxy.txt_laporan.t)

    # ──────────────────────────────────────────────────────────────────────────
    # ACTION SLOTS (EXPORTS & CLIPBOARD)
    # ──────────────────────────────────────────────────────────────────────────
    def copy_narasi_action(self):
        txt = self.txt_narasi.toPlainText()
        if txt:
            QApplication.clipboard().setText(txt)
            self.statusBar().showMessage("Narasi saran perbaikan berhasil disalin ke Clipboard!", 4000)

    def copy_laporan_action(self):
        txt = self.txt_laporan.toPlainText()
        if txt:
            QApplication.clipboard().setText(txt)
            self.statusBar().showMessage("Teks Laporan Eksekutif berhasil disalin ke Clipboard!", 4000)

    def export_dashboard_png(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Gambar Dashboard", "Dashboard_Analisis_PDPB.png", "PNG (*.png)")
        if fn:
            try:
                if hasattr(self, 'dash_chart_stack') and self.dash_chart_stack.currentIndex() == 1 and hasattr(self, 'widget_qtcharts'):
                    pix = self.widget_qtcharts.grab()
                    pix.save(fn, "PNG")
                else:
                    face = '#201844' if self.is_dark_mode else '#FFFFFF'
                    self.fig.savefig(fn, dpi=300, bbox_inches='tight', facecolor=face)
                QMessageBox.information(self, "Sukses", f"Gambar dashboard berhasil disimpan:\n{fn}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Gagal menyimpan gambar:\n{e}")

    def export_pdf_action(self):
        if not self.summary_stats:
            return
        p_txt = "Triwulan_III_2026"
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Laporan Eksekutif PDF",
            f"Laporan_Analisis_Eksekutif_PDPB_{p_txt}.pdf", "Dokumen PDF (*.pdf)")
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
            proxy.periode_entry = _Entry("Triwulan III Tahun 2026 (September 2026)")

            chart_paths, proj_metrics = proxy.generate_report_diagrams(temp_dir)
            proxy._build_reportlab_pdf(fn, chart_paths, proj_metrics, "Triwulan III Tahun 2026 (September 2026)")

            reply = QMessageBox.question(self, "Sukses",
                f"Laporan PDF Eksekutif berhasil diekspor!\n{fn}\n\nBuka berkas sekarang?",
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                os.startfile(fn)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal mengekspor PDF:\n{e}")
        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    def export_docx_action(self):
        if not self.summary_stats:
            return
        p_txt = "Triwulan_III_2026"
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Laporan Eksekutif Word (.docx)",
            f"Laporan_Analisis_Eksekutif_PDPB_{p_txt}.docx", "Dokumen Word (*.docx)")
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
            proxy.periode_entry = _Entry("Triwulan III Tahun 2026 (September 2026)")

            chart_paths, proj_metrics = proxy.generate_report_diagrams(temp_dir)
            proxy._build_python_docx(fn, chart_paths, proj_metrics, "Triwulan III Tahun 2026 (September 2026)")

            reply = QMessageBox.question(self, "Sukses",
                f"Laporan Word (.docx) berhasil diekspor!\n{fn}\n\nBuka berkas sekarang?",
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                os.startfile(fn)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal mengekspor Word:\n{e}")
        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    def export_excel_action(self):
        if not self.extracted_data:
            return
        p_txt = "Triwulan_III_2026"
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Rekapitulasi Lengkap Excel",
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
            proxy.periode_entry = _Entry("Triwulan III Tahun 2026 (September 2026)")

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
                f"File Excel Lengkap berhasil diekspor!\n{fn}\n\nBuka berkas sekarang?",
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                os.startfile(fn)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal mengekspor Excel:\n{e}")


# ==============================================================================
# MAIN LAUNCHER
# ==============================================================================
def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    setup_application_fonts()
    configure_matplotlib_theme(dark_mode=True)
    app.setStyleSheet(DARK_OBSIDIAN_QSS)

    window = MainWindowPDPB()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
