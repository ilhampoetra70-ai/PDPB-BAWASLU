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
- Grafik ikhtisar, perbandingan wilayah, dan tren dalam dua tema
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
from PySide6.QtCore import Qt, QSize, QMargins
from PySide6.QtGui import (
    QFont, QIcon, QColor, QPainter, QBrush, QCursor
)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QLabel, QPushButton, QComboBox, QLineEdit, QTextEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame, QScrollArea,
    QFileDialog, QMessageBox, QGraphicsDropShadowEffect,
    QDialog, QSizePolicy, QTabWidget, QToolTip
)

# QtCharts (Hardware-Accelerated Native Qt Engine)
try:
    from PySide6.QtCharts import (
        QChart, QChartView, QBarSeries, QBarSet,
        QBarCategoryAxis, QValueAxis, QCategoryAxis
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
    font-size: 12px;
    font-weight: 700;
    color: #9C8EB9;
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

#segmentedContainer {
    background-color: #181135;
    border: 1px solid #36286B;
    border-radius: 8px;
    padding: 2px;
}

QPushButton[class="segmentedBtn"] {
    background-color: transparent;
    color: #9C8EB9;
    border: none;
    border-radius: 6px;
    padding: 4px 14px;
    font-size: 11px;
    font-weight: 600;
    min-height: 22px;
}

QPushButton[class="segmentedBtn"]:hover {
    background-color: rgba(255, 255, 255, 0.06);
    color: #FFFFFF;
}

QPushButton[class="segmentedBtn"]:checked {
    background-color: #7C3AED;
    color: #FFFFFF;
    font-weight: 700;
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

QTableWidget::item:hover {
    background-color: rgba(139, 92, 246, 0.20);
    color: #FFFFFF;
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

/* === TOOLTIP === */
QToolTip {
    background-color: #1A1333;
    color: #FFFFFF;
    border: 1.5px solid #8B5CF6;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 11px;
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
    font-size: 12px;
    font-weight: 700;
    color: #475569;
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

#segmentedContainer {
    background-color: #F1F5F9;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 2px;
}

QPushButton[class="segmentedBtn"] {
    background-color: transparent;
    color: #64748B;
    border: none;
    border-radius: 6px;
    padding: 4px 14px;
    font-size: 11px;
    font-weight: 600;
    min-height: 22px;
}

QPushButton[class="segmentedBtn"]:hover {
    background-color: rgba(0, 0, 0, 0.04);
    color: #0F172A;
}

QPushButton[class="segmentedBtn"]:checked {
    background-color: #0F2C59;
    color: #FFFFFF;
    font-weight: 700;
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

QTableWidget::item:hover {
    background-color: rgba(15, 44, 89, 0.08);
    color: #0F172A;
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

/* === TOOLTIP === */
QToolTip {
    background-color: #FFFFFF;
    color: #0F2C59;
    border: 1.5px solid #0284C7;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 11px;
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
        self.setFixedHeight(88)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.badge_bg = badge_bg
        self.badge_fg = badge_fg
        self.icon_name = icon_char

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(3)

        # Compact scan order: icon + label, value, one supporting line.
        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        top_row.setContentsMargins(0, 0, 0, 0)

        self.lbl_icon = QLabel()
        self.lbl_icon.setObjectName("kpiIconBadge")
        self.lbl_icon.setFixedSize(28, 28)
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self._render_icon()

        self.lbl_title = QLabel(title)
        self.lbl_title.setObjectName("kpiCardTitle")

        self.lbl_trend = QLabel(trend_text)
        self.lbl_trend.setObjectName("kpiCardTrend")
        self.lbl_trend.setVisible(False)

        top_row.addWidget(self.lbl_icon)
        top_row.addWidget(self.lbl_title)
        top_row.addStretch()
        lay.addLayout(top_row)

        # Row 2: Big Value Number
        self.lbl_value = QLabel(value)
        self.lbl_value.setObjectName("kpiCardValue")
        lay.addWidget(self.lbl_value)

        # One supporting line only.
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
        self.lbl_trend.setVisible(False)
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
                value = int(txt)
                if value < 0:
                    raise ValueError
                self.updated_dict[kec] = value
            self.accept()
        except ValueError:
            QMessageBox.warning(self, "Peringatan", "Harap masukkan angka bulat nol atau positif pada seluruh kecamatan!")


# ==============================================================================
# JENDELA UTAMA APLIKASI (VERTICAL SIDEBAR + DUAL THEME)
# ==============================================================================
class MainWindowPDPB(QMainWindow):
    """Jendela Utama Dashboard Pengawasan & Studio Analisis PDPB Bawaslu Tojo Una-Una."""

    def __init__(self):
        super().__init__()
        setup_application_fonts()
        self.setWindowTitle("Rekap PDPB — Bawaslu Tojo Una-Una")
        self.resize(1420, 900)
        self.setMinimumSize(1150, 750)

        # State data & themes
        self.is_dark_mode      = False
        self.current_file      = ""
        self.parsed_metadata   = {}
        self.extracted_data    = {}
        self.pemilih_awal_dict = {kec: val for kec, val in core.DEFAULT_KECAMATAN}
        self.correction_history = []
        self.is_data_revised   = False
        self.summary_stats     = {}
        self.timeline_datasets = []
        self.current_time_start_idx = 0
        self.current_time_end_idx   = 0
        self.nav_buttons       = []

        # Native QtChart references
        self.chart_forma_bar   = None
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
        sidebar.setFixedWidth(220)

        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(16, 20, 16, 16)
        lay.setSpacing(10)

        # Brand / Logo Header
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)

        diamond_icon = QLabel()
        diamond_icon.setPixmap(get_qta_icon("fa5s.vote-yea", "#2563EB").pixmap(20, 20))
        diamond_icon.setFixedWidth(22)

        brand_text_col = QVBoxLayout()
        brand_text_col.setSpacing(1)
        b_title = QLabel("REKAP PDPB")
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
            ("Komparasi",          "fa5s.chart-line",     5),
            ("Saran Perbaikan",    "fa5s.edit",           6),
            ("Laporan",            "fa5s.file-alt",       7),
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
        btn_baseline = QPushButton("  Atur Pemilih Awal")
        btn_baseline.setIcon(get_qta_icon("fa5s.cog", "#A59AC5" if self.is_dark_mode else "#64748B"))
        btn_baseline.setIconSize(QSize(14, 14))
        btn_baseline.clicked.connect(self.open_baseline_dialog)
        lay.addWidget(btn_baseline)

        btn_snap = QPushButton("  Simpan Snapshot")
        btn_snap.setIcon(get_qta_icon("fa5s.save", "#A59AC5" if self.is_dark_mode else "#64748B"))
        btn_snap.setIconSize(QSize(14, 14))
        btn_snap.clicked.connect(self.save_snapshot_action)
        lay.addWidget(btn_snap)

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
            "Dashboard", "Form A.DPB3", "Pemilih TMS", "Pemilih Baru & Ubah",
            "Pemilih Disabilitas", "Komparasi Periode", "Saran Perbaikan", "Laporan"
        ]
        if 0 <= index < len(nav_names):
            self.lbl_breadcrumb_current.setText(nav_names[index])
        self._update_sidebar_icons()

    def _open_trend_detail(self):
        self._switch_nav_page(5)
        self.inner_comp_tabs.setCurrentIndex(1)
        if self.timeline_datasets:
            self.current_time_start_idx = 0
            self.current_time_end_idx = len(self.timeline_datasets) - 1
            self.combo_comp_time_start.blockSignals(True)
            self.combo_comp_time_end.blockSignals(True)
            self.combo_comp_time_start.setCurrentIndex(0)
            self.combo_comp_time_end.setCurrentIndex(self.current_time_end_idx)
            self.combo_comp_time_start.blockSignals(False)
            self.combo_comp_time_end.blockSignals(False)
            self.run_comparison_analysis()
        self.combo_comp_engine.setCurrentIndex(1)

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
            self.combo_tms_metric.setVisible(idx == 1)
            self._update_segmented_buttons()

    def _switch_baru_view(self, idx):
        if hasattr(self, 'stack_baru'):
            self.stack_baru.setCurrentIndex(idx)
            self._update_segmented_buttons()

    def _switch_dis_view(self, idx):
        if hasattr(self, 'stack_dis'):
            self.stack_dis.setCurrentIndex(idx)
            self.combo_dis_metric.setVisible(idx == 1)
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

        self.lbl_breadcrumb_current = QLabel("Dashboard")
        self.lbl_breadcrumb_current.setObjectName("breadcrumbCurrent")
        lay.addWidget(self.lbl_breadcrumb_current)

        lay.addStretch()

        # File indicator & Picker
        self.txt_file = QLineEdit()
        self.txt_file.setReadOnly(True)
        self.txt_file.setPlaceholderText("Belum ada berkas")
        self.txt_file.setFixedWidth(220)
        self.txt_file.setFixedHeight(34)
        lay.addWidget(self.txt_file)

        btn_browse = QPushButton("  Buka Berkas")
        btn_browse.setIcon(get_qta_icon("fa5s.folder-open", "#FFFFFF"))
        btn_browse.setObjectName("btnPrimary")
        btn_browse.setFixedHeight(34)
        btn_browse.clicked.connect(self.browse_file)
        lay.addWidget(btn_browse)

        # Audit Badge
        self.lbl_audit_badge = QLabel("BELUM ADA DATA")
        self.lbl_audit_badge.setAutoFillBackground(True)
        self.lbl_audit_badge.setAlignment(Qt.AlignCenter)
        self.lbl_audit_badge.setFixedHeight(32)
        self._apply_badge_style("neutral")
        lay.addWidget(self.lbl_audit_badge)

        # Theme Toggle Button
        self.btn_theme = QPushButton("  Gelap")
        self.btn_theme.setIcon(get_qta_icon("fa5s.moon", "#475569"))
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
            self.btn_theme.setText("  Terang")
            self.btn_theme.setIcon(get_qta_icon("fa5s.sun", "#FBBF24"))
            configure_matplotlib_theme(dark_mode=True)
        else:
            app.setStyleSheet(LIGHT_APPLE_QSS)
            self.btn_theme.setText("  Gelap")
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
        if hasattr(self, 'ax_comp_trend'):
            self.run_comparison_analysis()

    # ──────────────────────────────────────────────────────────────────────────
    # 3. KPI CARDS ROW BUILDER
    # ──────────────────────────────────────────────────────────────────────────
    def _build_kpi_area(self):
        area = QWidget()
        area.setFixedHeight(102)
        lay = QHBoxLayout(area)
        lay.setContentsMargins(18, 4, 18, 6)
        lay.setSpacing(10)

        # 6 Cards styled with circular avatar icon badges
        self.kpi_aktif = ModernKPICardQt("Pemilih Aktif", "—", "L: —  •  P: —  •  — TPS", "fa5s.users", "#DBEAFE", "#2563EB")
        self.kpi_baru  = ModernKPICardQt("Pemilih Baru", "—", "Periode ini", "fa5s.user-plus", "#D1FAE5", "#059669")
        self.kpi_tms   = ModernKPICardQt("Pemilih TMS", "—", "Periode ini", "fa5s.user-minus", "#FEE2E2", "#DC2626")
        self.kpi_ubah  = ModernKPICardQt("Ubah Data", "—", "Periode ini", "fa5s.user-edit", "#FEF3C7", "#D97706")
        self.kpi_audit = ModernKPICardQt("Selisih BA–KPU", "—", "BA: —  •  KPU: —", "fa5s.balance-scale", "#E0E7FF", "#4F46E5")
        self.kpi_dis   = ModernKPICardQt("Disabilitas", "—", "—% dari pemilih", "fa5s.wheelchair", "#F3E8FF", "#7C3AED")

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

        tb = QWidget()
        tb.setObjectName("dashboardToolbar")
        tb.setAttribute(Qt.WA_StyledBackground, True)
        tb_lay = QHBoxLayout(tb)
        tb_lay.setContentsMargins(12, 8, 12, 8)
        tb_lay.setSpacing(12)

        self.lbl_dashboard_period = QLabel("Buka berkas untuk melihat ikhtisar")
        tb_lay.addWidget(self.lbl_dashboard_period)
        tb_lay.addStretch()
        btn_flow = QPushButton("  Alur angka")
        btn_flow.setIcon(get_qta_icon("fa5s.project-diagram", "#64748B"))
        btn_flow.setFixedHeight(32)
        btn_flow.clicked.connect(self._show_reconciliation_flow)
        tb_lay.addWidget(btn_flow)
        btn_comp = QPushButton("  Detail tren")
        btn_comp.setFixedHeight(32)
        btn_comp.clicked.connect(self._open_trend_detail)
        tb_lay.addWidget(btn_comp)

        btn_png = QPushButton("  Simpan grafik")
        btn_png.setIcon(get_qta_icon("fa5s.download", "#64748B"))
        btn_png.setFixedHeight(32)
        btn_png.clicked.connect(self.export_dashboard_png)
        tb_lay.addWidget(btn_png)

        lay.addWidget(tb)

        self.lbl_dashboard_audit = QLabel("Status pemeriksaan muncul setelah berkas dibuka.")
        self.lbl_dashboard_audit.setWordWrap(True)
        self.lbl_dashboard_audit.setObjectName("dashboardToolbar")
        self.lbl_dashboard_audit.setStyleSheet("padding: 9px 12px;")
        lay.addWidget(self.lbl_dashboard_audit)

        self.fig_dashboard = plt.figure(figsize=(12, 5.2), dpi=100)
        grid = self.fig_dashboard.add_gridspec(2, 2, width_ratios=(1.3, 1), hspace=0.42)
        self.ax_dashboard_change = self.fig_dashboard.add_subplot(grid[:, 0])
        self.ax_dashboard_reasons = self.fig_dashboard.add_subplot(grid[0, 1])
        self.ax_dashboard_trend = self.fig_dashboard.add_subplot(grid[1, 1])
        self.canvas_dashboard = FigureCanvas(self.fig_dashboard)
        self.canvas_dashboard.setMinimumHeight(440)
        scroll = QScrollArea()
        scroll.setWidget(self.canvas_dashboard)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        lay.addWidget(scroll, 1)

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
        lbl = QLabel("<b>Form A.DPB3</b>")
        bl.addWidget(lbl)
        bl.addStretch()

        # Segmented view switch buttons
        forma_seg_frame = QFrame()
        forma_seg_frame.setObjectName("segmentedContainer")
        forma_seg_lay = QHBoxLayout(forma_seg_frame)
        forma_seg_lay.setContentsMargins(2, 2, 2, 2)
        forma_seg_lay.setSpacing(2)

        self.btn_forma_view_tbl = QPushButton("  Tabel")
        self.btn_forma_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_forma_view_tbl.setCheckable(True)
        self.btn_forma_view_tbl.setChecked(True)
        self.btn_forma_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_forma_view_chart = QPushButton("  Grafik")
        self.btn_forma_view_chart.setProperty("class", "segmentedBtn")
        self.btn_forma_view_chart.setCheckable(True)
        self.btn_forma_view_chart.setIcon(get_qta_icon("fa5s.chart-bar", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_forma_view_tbl.clicked.connect(lambda: self._switch_forma_view(0))
        self.btn_forma_view_chart.clicked.connect(lambda: self._switch_forma_view(1))

        forma_seg_lay.addWidget(self.btn_forma_view_tbl)
        forma_seg_lay.addWidget(self.btn_forma_view_chart)
        bl.addWidget(forma_seg_frame)

        btn_excel = QPushButton("  Ekspor Excel")
        btn_excel.setIcon(get_qta_icon("fa5s.file-excel", "#FFFFFF"))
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

        # View 1: regional comparison with a county-wide gender composition pie.
        self.widget_forma_chart = QWidget()
        fcl = QHBoxLayout(self.widget_forma_chart)
        fcl.setContentsMargins(0, 0, 0, 0)
        fcl.setSpacing(10)
        self.chart_forma_bar = QChart() if HAS_QTCHARTS else None
        if HAS_QTCHARTS:
            self.view_forma_bar = QChartView(self.chart_forma_bar)
            self.view_forma_bar.setRenderHint(QPainter.Antialiasing)
            self.view_forma_bar.setStyleSheet("border-radius: 12px;")
            fcl.addWidget(self.view_forma_bar, 7)

            gender_panel = QWidget()
            gender_layout = QVBoxLayout(gender_panel)
            gender_layout.setContentsMargins(0, 0, 0, 0)
            gender_layout.setSpacing(4)
            self.fig_forma_gender, self.ax_forma_gender = plt.subplots(figsize=(4.5, 5.5), dpi=100)
            self.canvas_forma_gender = FigureCanvas(self.fig_forma_gender)
            gender_layout.addWidget(self.canvas_forma_gender, 1)

            self.lbl_forma_gender_note = QLabel()
            self.lbl_forma_gender_note.setWordWrap(True)
            self.lbl_forma_gender_note.setContentsMargins(8, 0, 4, 2)
            gender_layout.addWidget(self.lbl_forma_gender_note)
            fcl.addWidget(gender_panel, 4)
        self.stack_forma.addWidget(self.widget_forma_chart)

        lay.addWidget(self.stack_forma, 1)
        self._switch_forma_view(1)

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
        lbl = QLabel("<b>Pemilih tidak memenuhi syarat (TMS)</b>")
        bl.addWidget(lbl)
        # Segmented view switch buttons
        tms_seg_frame = QFrame()
        tms_seg_frame.setObjectName("segmentedContainer")
        tms_seg_lay = QHBoxLayout(tms_seg_frame)
        tms_seg_lay.setContentsMargins(2, 2, 2, 2)
        tms_seg_lay.setSpacing(2)

        self.btn_tms_view_tbl = QPushButton("  Tabel")
        self.btn_tms_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_tms_view_tbl.setCheckable(True)
        self.btn_tms_view_tbl.setChecked(True)
        self.btn_tms_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_tms_view_chart = QPushButton("  Grafik")
        self.btn_tms_view_chart.setProperty("class", "segmentedBtn")
        self.btn_tms_view_chart.setCheckable(True)
        self.btn_tms_view_chart.setIcon(get_qta_icon("fa5s.chart-pie", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_tms_view_tbl.clicked.connect(lambda: self._switch_tms_view(0))
        self.btn_tms_view_chart.clicked.connect(lambda: self._switch_tms_view(1))

        tms_seg_lay.addWidget(self.btn_tms_view_tbl)
        tms_seg_lay.addWidget(self.btn_tms_view_chart)

        bl.addStretch()
        bl.addWidget(QLabel("Ukuran"))
        self.combo_tms_metric = QComboBox()
        self.combo_tms_metric.addItems(["Jumlah", "% dari pemilih awal"])
        self.combo_tms_metric.setMinimumWidth(175)
        self.combo_tms_metric.setToolTip("Persentase TMS dihitung terhadap jumlah pemilih awal per kecamatan.")
        self.combo_tms_metric.currentIndexChanged.connect(self._render_tms_charts)
        self.combo_tms_metric.hide()
        bl.addWidget(self.combo_tms_metric)
        bl.addWidget(tms_seg_frame)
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

        # View 1: reasons and regional incidence answer different questions.
        self.widget_tms_charts = QWidget()
        tms_c_lay = QHBoxLayout(self.widget_tms_charts)
        tms_c_lay.setContentsMargins(0, 0, 0, 0)
        tms_c_lay.setSpacing(12)

        self.fig_tms_reason, self.ax_tms_reason = plt.subplots(figsize=(5, 6), dpi=100)
        self.canvas_tms_reason = FigureCanvas(self.fig_tms_reason)
        self.fig_tms_bar, self.ax_tms_bar = plt.subplots(figsize=(7, 6), dpi=100)
        self.canvas_tms_bar = FigureCanvas(self.fig_tms_bar)
        tms_c_lay.addWidget(self.canvas_tms_reason, 4)
        tms_c_lay.addWidget(self.canvas_tms_bar, 6)

        self.stack_tms.addWidget(self.widget_tms_charts)

        lay.addWidget(self.stack_tms, 1)
        self._switch_tms_view(1)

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
        lbl = QLabel("<b>Pemilih baru dan perubahan data</b>")
        bl.addWidget(lbl)
        # Segmented view switch buttons
        baru_seg_frame = QFrame()
        baru_seg_frame.setObjectName("segmentedContainer")
        baru_seg_lay = QHBoxLayout(baru_seg_frame)
        baru_seg_lay.setContentsMargins(2, 2, 2, 2)
        baru_seg_lay.setSpacing(2)

        self.btn_baru_view_tbl = QPushButton("  Tabel")
        self.btn_baru_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_baru_view_tbl.setCheckable(True)
        self.btn_baru_view_tbl.setChecked(True)
        self.btn_baru_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_baru_view_chart = QPushButton("  Grafik")
        self.btn_baru_view_chart.setProperty("class", "segmentedBtn")
        self.btn_baru_view_chart.setCheckable(True)
        self.btn_baru_view_chart.setIcon(get_qta_icon("fa5s.exchange-alt", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_baru_view_tbl.clicked.connect(lambda: self._switch_baru_view(0))
        self.btn_baru_view_chart.clicked.connect(lambda: self._switch_baru_view(1))

        baru_seg_lay.addWidget(self.btn_baru_view_tbl)
        baru_seg_lay.addWidget(self.btn_baru_view_chart)

        bl.addStretch()
        bl.addWidget(baru_seg_frame)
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

        # Regional comparison with a county-wide Baru/Ubah composition pie.
        self.widget_baru_charts = QWidget()
        baru_c_lay = QHBoxLayout(self.widget_baru_charts)
        baru_c_lay.setContentsMargins(0, 0, 0, 0)
        baru_c_lay.setSpacing(10)
        self.fig_baru, self.ax_baru = plt.subplots(figsize=(9, 6), dpi=100)
        self.canvas_baru = FigureCanvas(self.fig_baru)
        baru_c_lay.addWidget(self.canvas_baru, 7)

        baru_pie_panel = QWidget()
        baru_pie_layout = QVBoxLayout(baru_pie_panel)
        baru_pie_layout.setContentsMargins(0, 0, 0, 0)
        baru_pie_layout.setSpacing(4)
        self.fig_baru_pie, self.ax_baru_pie = plt.subplots(figsize=(4.5, 5.5), dpi=100)
        self.canvas_baru_pie = FigureCanvas(self.fig_baru_pie)
        baru_pie_layout.addWidget(self.canvas_baru_pie, 1)
        self.lbl_baru_pie_note = QLabel()
        self.lbl_baru_pie_note.setWordWrap(True)
        self.lbl_baru_pie_note.setContentsMargins(8, 0, 4, 2)
        baru_pie_layout.addWidget(self.lbl_baru_pie_note)
        baru_c_lay.addWidget(baru_pie_panel, 4)

        self.stack_baru.addWidget(self.widget_baru_charts)

        lay.addWidget(self.stack_baru, 1)
        self._switch_baru_view(1)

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
        lbl = QLabel("<b>Pemilih disabilitas</b>")
        bl.addWidget(lbl)
        # Segmented view switch buttons
        dis_seg_frame = QFrame()
        dis_seg_frame.setObjectName("segmentedContainer")
        dis_seg_lay = QHBoxLayout(dis_seg_frame)
        dis_seg_lay.setContentsMargins(2, 2, 2, 2)
        dis_seg_lay.setSpacing(2)

        self.btn_dis_view_tbl = QPushButton("  Tabel")
        self.btn_dis_view_tbl.setProperty("class", "segmentedBtn")
        self.btn_dis_view_tbl.setCheckable(True)
        self.btn_dis_view_tbl.setChecked(True)
        self.btn_dis_view_tbl.setIcon(get_qta_icon("fa5s.table", "#FFFFFF" if self.is_dark_mode else "#0F2C59"))

        self.btn_dis_view_chart = QPushButton("  Grafik")
        self.btn_dis_view_chart.setProperty("class", "segmentedBtn")
        self.btn_dis_view_chart.setCheckable(True)
        self.btn_dis_view_chart.setIcon(get_qta_icon("fa5s.wheelchair", "#A59AC5" if self.is_dark_mode else "#64748B"))

        self.btn_dis_view_tbl.clicked.connect(lambda: self._switch_dis_view(0))
        self.btn_dis_view_chart.clicked.connect(lambda: self._switch_dis_view(1))

        dis_seg_lay.addWidget(self.btn_dis_view_tbl)
        dis_seg_lay.addWidget(self.btn_dis_view_chart)

        bl.addStretch()
        bl.addWidget(QLabel("Ukuran"))
        self.combo_dis_metric = QComboBox()
        self.combo_dis_metric.addItems(["Jumlah", "Per 1.000 pemilih"])
        self.combo_dis_metric.setMinimumWidth(175)
        self.combo_dis_metric.setToolTip("Rasio memakai total pemilih aktif per kecamatan.")
        self.combo_dis_metric.currentIndexChanged.connect(self._render_disabilitas_charts)
        self.combo_dis_metric.hide()
        bl.addWidget(self.combo_dis_metric)
        bl.addWidget(dis_seg_frame)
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

        # View 1: category composition and a normalized regional comparison.
        self.widget_dis_charts = QWidget()
        dis_c_lay = QHBoxLayout(self.widget_dis_charts)
        dis_c_lay.setContentsMargins(0, 0, 0, 0)
        dis_c_lay.setSpacing(12)

        self.fig_dis_types, self.ax_dis_types = plt.subplots(figsize=(5, 6), dpi=100)
        self.canvas_dis_types = FigureCanvas(self.fig_dis_types)
        self.fig_dis_regions, self.ax_dis_regions = plt.subplots(figsize=(7, 6), dpi=100)
        self.canvas_dis_regions = FigureCanvas(self.fig_dis_regions)
        dis_c_lay.addWidget(self.canvas_dis_types, 4)
        dis_c_lay.addWidget(self.canvas_dis_regions, 6)

        self.stack_dis.addWidget(self.widget_dis_charts)

        lay.addWidget(self.stack_dis, 1)
        self._switch_dis_view(1)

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

        lbl_repo_hdr = QLabel("<b>Periode data</b>")
        btn_row.addWidget(lbl_repo_hdr)
        btn_row.addStretch()

        self.btn_comp_add = QPushButton("  Tambah Berkas")
        self.btn_comp_add.setIcon(get_qta_icon("fa5s.plus-circle", "#8B5CF6" if self.is_dark_mode else "#0F2C59"))
        self.btn_comp_add.clicked.connect(self.add_timeline_files_dialog)
        btn_row.addWidget(self.btn_comp_add)

        self.btn_comp_scan = QPushButton("  Pindai Folder")
        self.btn_comp_scan.setIcon(get_qta_icon("fa5s.search", "#06B6D4" if self.is_dark_mode else "#0288D1"))
        self.btn_comp_scan.clicked.connect(lambda: self.scan_folder_for_sidalih(notify=True))
        btn_row.addWidget(self.btn_comp_scan)

        self.btn_comp_base = QPushButton("  Muat Baseline")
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

        lbl_range = QLabel("<b>Rentang</b>")
        range_row.addWidget(lbl_range)

        range_row.addWidget(QLabel("Dari"))
        self.combo_comp_time_start = QComboBox()
        self.combo_comp_time_start.currentIndexChanged.connect(self.on_comp_timeline_changed)
        range_row.addWidget(self.combo_comp_time_start, 2)

        range_row.addWidget(QLabel("Sampai"))
        self.combo_comp_time_end = QComboBox()
        self.combo_comp_time_end.currentIndexChanged.connect(self.on_comp_timeline_changed)
        range_row.addWidget(self.combo_comp_time_end, 2)

        range_row.addWidget(QLabel("Pilihan"))
        self.combo_comp_preset = QComboBox()
        self.combo_comp_preset.addItems(["Semua Periode", "2 Periode Terakhir", "Baseline vs Terkini"])
        self.combo_comp_preset.currentIndexChanged.connect(self.on_timeline_preset_changed)
        range_row.addWidget(self.combo_comp_preset, 1)

        btn_run = QPushButton("  Tampilkan")
        btn_run.setIcon(get_qta_icon("fa5s.bolt", "#FFFFFF"))
        btn_run.setObjectName("btnPrimary")
        btn_run.setFixedHeight(30)
        btn_run.clicked.connect(self.run_comparison_analysis)
        range_row.addWidget(btn_run)

        rc_lay.addLayout(range_row)
        lay.addWidget(repo_card)

        # 2. Enam Kartu Metrik Delta & Proyeksi (Compact & Elegant)
        cards_widget = QWidget()
        self.comp_cards_widget = cards_widget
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
        self.inner_comp_tabs.addTab(tab_tabel_w, get_qta_icon("fa5s.table", "#8B5CF6" if self.is_dark_mode else "#0F2C59"), "Tabel")

        # Sub-tab 1: Grafik Komparasi & Proyeksi Tren
        tab_grafik_w = QWidget()
        tgl = QVBoxLayout(tab_grafik_w)
        tgl.setContentsMargins(6, 6, 6, 6)
        tgl.setSpacing(6)

        g_top = QHBoxLayout()
        lbl_g_hdr = QLabel("<b>Pertumbuhan dan proyeksi</b>")
        g_top.addWidget(lbl_g_hdr)
        self.lbl_comp_projection_basis = QLabel()
        self.lbl_comp_projection_basis.setStyleSheet("color: #64748B; font-size: 9px;")
        g_top.addWidget(self.lbl_comp_projection_basis)
        g_top.addStretch()

        self.combo_comp_engine = QComboBox()
        self.combo_comp_engine.addItems(["Perubahan wilayah", "Tren dan proyeksi"])
        self.combo_comp_engine.currentIndexChanged.connect(self._on_comp_engine_changed)
        g_top.addWidget(self.combo_comp_engine)

        btn_g_png = QPushButton("  Simpan PNG")
        btn_g_png.setIcon(get_qta_icon("fa5s.camera", "#06B6D4" if self.is_dark_mode else "#0288D1"))
        btn_g_png.clicked.connect(self.export_comp_chart_png)
        g_top.addWidget(btn_g_png)
        tgl.addLayout(g_top)

        # Each question gets the full chart area.
        self.comp_chart_stack = QStackedWidget()
        self.fig_comp_growth, self.ax_comp_growth = plt.subplots(figsize=(11, 5.4), dpi=100)
        self.canvas_comp_growth = FigureCanvas(self.fig_comp_growth)
        self.comp_chart_stack.addWidget(self.canvas_comp_growth)
        self.fig_comp, self.ax_comp_trend = plt.subplots(figsize=(11, 5.4), dpi=100)
        self.canvas_comp = FigureCanvas(self.fig_comp)
        self.comp_chart_stack.addWidget(self.canvas_comp)
        self.combo_comp_engine.setCurrentIndex(1)
        self.comp_chart_stack.setCurrentIndex(1)

        tgl.addWidget(self.comp_chart_stack, 1)
        self.inner_comp_tabs.addTab(tab_grafik_w, get_qta_icon("fa5s.chart-line", "#06B6D4" if self.is_dark_mode else "#0288D1"), "Grafik")
        self.inner_comp_tabs.setCurrentIndex(1)

        # Sub-tab 2: Peringkat Volatilitas
        tab_vol_w = QWidget()
        tvl = QVBoxLayout(tab_vol_w)
        tvl.setContentsMargins(6, 6, 6, 6)
        tvl.setSpacing(6)

        v_top = QHBoxLayout()
        lbl_v_hdr = QLabel("<b>Volatilitas per kecamatan</b>")
        v_top.addWidget(lbl_v_hdr)
        v_top.addStretch()

        self.combo_vol_engine = QComboBox()
        self.combo_vol_engine.addItems(["Peringkat", "Matriks risiko"])
        self.combo_vol_engine.currentIndexChanged.connect(self._on_vol_engine_changed)
        v_top.addWidget(self.combo_vol_engine)

        btn_v_copy = QPushButton("  Salin Tabel")
        btn_v_copy.setIcon(get_qta_icon("fa5s.copy", "#8B5CF6" if self.is_dark_mode else "#0F2C59"))
        btn_v_copy.clicked.connect(self.copy_volatility_table)
        v_top.addWidget(btn_v_copy)
        btn_v_png = QPushButton("  Simpan PNG")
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
        v_body.addWidget(self.table_volatility, 4)

        # Full-size ranking and risk matrix are separate views.
        self.vol_chart_stack = QStackedWidget()
        self.fig_vol_rank, self.ax_vol_rank = plt.subplots(figsize=(7, 5), dpi=100)
        self.canvas_vol_rank = FigureCanvas(self.fig_vol_rank)
        self.vol_chart_stack.addWidget(self.canvas_vol_rank)
        self.fig_vol, self.ax_vol_matrix = plt.subplots(figsize=(7, 5), dpi=100)
        self.canvas_vol = FigureCanvas(self.fig_vol)
        self.vol_chart_stack.addWidget(self.canvas_vol)

        v_body.addWidget(self.vol_chart_stack, 7)

        tvl.addLayout(v_body, 1)
        self.inner_comp_tabs.addTab(tab_vol_w, get_qta_icon("fa5s.bolt", "#F59E0B" if self.is_dark_mode else "#D97706"), "Volatilitas")

        # Sub-tab 3: Laporan Intelijen & Rekomendasi
        tab_nar_w = QWidget()
        tnl = QVBoxLayout(tab_nar_w)
        tnl.setContentsMargins(6, 6, 6, 6)
        tnl.setSpacing(6)

        n_top = QHBoxLayout()
        lbl_n_hdr = QLabel("<b>Ringkasan hasil analisis</b>")
        n_top.addWidget(lbl_n_hdr)
        n_top.addStretch()
        btn_n_copy = QPushButton("  Salin Teks")
        btn_n_copy.setIcon(get_qta_icon("fa5s.copy", "#8B5CF6" if self.is_dark_mode else "#0F2C59"))
        btn_n_copy.clicked.connect(self.copy_comp_narrative)
        n_top.addWidget(btn_n_copy)
        tnl.addLayout(n_top)

        self.txt_comp = QTextEdit()
        self.txt_comp.setReadOnly(True)
        self.txt_comp.setFont(QFont("Consolas", 10))
        tnl.addWidget(self.txt_comp, 1)
        self.inner_comp_tabs.addTab(tab_nar_w, get_qta_icon("fa5s.file-alt", "#10B981" if self.is_dark_mode else "#15803D"), "Ringkasan")
        self.inner_comp_tabs.currentChanged.connect(self._on_comp_tab_changed)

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

        quality_panel = QFrame()
        quality_panel.setObjectName("dashboardToolbar")
        quality_panel.setAttribute(Qt.WA_StyledBackground, True)
        quality_lay = QVBoxLayout(quality_panel)
        quality_lay.setContentsMargins(10, 6, 10, 6)
        quality_lay.setSpacing(4)
        quality_head = QHBoxLayout()
        quality_head.addWidget(QLabel("<b>Pemeriksaan data</b>"))
        quality_head.addStretch()
        self.lbl_quality_summary = QLabel("Menunggu data")
        quality_head.addWidget(self.lbl_quality_summary)
        quality_lay.addLayout(quality_head)
        self.table_quality = QTableWidget(0, 4)
        self.table_quality.setHorizontalHeaderLabels(["Status", "Kecamatan", "Pemeriksaan", "Rincian"])
        self.table_quality.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table_quality.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table_quality.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table_quality.verticalHeader().setVisible(False)
        self.table_quality.setAlternatingRowColors(True)
        self.table_quality.setMaximumHeight(156)
        quality_lay.addWidget(self.table_quality)
        lay.addWidget(quality_panel)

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

            if not isinstance(snap, dict):
                raise ValueError("Struktur snapshot harus berupa objek JSON.")
            if snap.get('type') not in (None, 'PDPB_REVISION_SNAPSHOT'):
                raise ValueError("Tipe snapshot tidak dikenali.")

            extracted_data = snap.get('extracted_data', {})
            baseline = snap.get('pemilih_awal_dict', {kec: val for kec, val in core.DEFAULT_KECAMATAN})
            if not isinstance(extracted_data, dict) or not isinstance(extracted_data.get('aktif', {}), dict):
                raise ValueError("Data snapshot tidak memiliki struktur pemilih aktif yang valid.")
            if not isinstance(baseline, dict):
                raise ValueError("Data baseline snapshot tidak valid.")

            for kec, row in extracted_data.get('aktif', {}).items():
                if not isinstance(row, dict):
                    raise ValueError(f"Data pemilih aktif {kec} tidak valid.")
                for field in ('tps', 'lk', 'pr', 'total'):
                    value = row.get(field, 0)
                    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                        raise ValueError(f"Nilai {field} untuk {kec} harus bilangan bulat nol atau positif.")
            for kec, value in baseline.items():
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ValueError(f"Nilai baseline untuk {kec} harus bilangan bulat nol atau positif.")

            previous_state = (
                self.current_file, self.extracted_data, self.pemilih_awal_dict,
                self.correction_history, self.is_data_revised,
            )
            self.current_file = fn
            self.extracted_data = extracted_data
            self.pemilih_awal_dict = baseline
            self.correction_history = snap.get('correction_history', [])
            self.is_data_revised = snap.get('is_data_revised', True)

            try:
                self._recalculate_and_refresh()
            except Exception:
                (
                    self.current_file, self.extracted_data, self.pemilih_awal_dict,
                    self.correction_history, self.is_data_revised,
                ) = previous_state
                self._recalculate_and_refresh()
                raise

            self.txt_file.setText(os.path.basename(fn))

            # Sync to timeline
            try:
                parsed_summary = core.parse_dataset_summary(fn)
                abs_fn = os.path.abspath(fn)
                self.timeline_datasets = [d for d in self.timeline_datasets if os.path.abspath(d.get('file', '')) != abs_fn]
                self.timeline_datasets.append(parsed_summary)
                self.timeline_datasets.sort(key=lambda x: x.get('sort_key', (9999, 99)))
                self._render_dashboard_charts()
            except Exception as e_time:
                print(f"Timeline snapshot sync notice: {e_time}")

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
            "is_data_revised": self.is_data_revised,
            "pemilih_awal_dict": self.pemilih_awal_dict,
            "extracted_data": self.extracted_data,
            "correction_history": self.correction_history,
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
        if not discrepancies:
            self.lbl_audit_badge.setText("DATA SESUAI")
            self._apply_badge_style("success")
        else:
            self.lbl_audit_badge.setText(f"{len(discrepancies)} KEC SELISIH")
            self._apply_badge_style("danger")

        # Update Modern KPI Cards with Trend Indicators
        net_change = tot_baru - tot_tms
        trend_str = f"↑ +{net_change:,}" if net_change >= 0 else f"↓ {net_change:,}"
        dis_pct = (tot_disabilitas / max(1, tot_kpu)) * 100

        self.kpi_aktif.update_metrics(f"{tot_kpu:,}", f"{tot_tps} TPS")
        self.kpi_baru.update_metrics(f"{tot_baru:,}", "Periode ini")
        self.kpi_tms.update_metrics(f"{tot_tms:,}", f"Meninggal {tot_meninggal:,}  •  Pindah {tot_pindah:,}")
        self.kpi_ubah.update_metrics(f"{tot_ubah:,}", "Periode ini")
        audit_str = "Sesuai" if not discrepancies else f"{len(discrepancies)} kecamatan"
        self.kpi_audit.update_metrics(audit_str, f"BA {tot_hasil:,}  •  KPU {tot_kpu:,}")
        self.kpi_dis.update_metrics(f"{tot_disabilitas:,}", f"{dis_pct:.2f}% dari pemilih")

        # Populate tables & views
        self._populate_tables()
        self.refresh_timeline_ui()
        self.run_comparison_analysis()
        self._render_dashboard_charts()
        self._render_forma_charts()
        self._render_tms_charts()
        self._render_baru_charts()
        self._render_disabilitas_charts()
        self._render_data_quality_alerts()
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

    @staticmethod
    def _short_kecamatan_labels(names):
        """Reuse label abbreviations from the reporting engine."""
        return core.PDPBConverterApp.get_short_names(None, names)

    # ──────────────────────────────────────────────────────────────────────────
    # UNIFIED NATIVE QTCHARTS THEME & ENGINE CONTROLS
    # ──────────────────────────────────────────────────────────────────────────
    def _apply_chart_theme(self, chart, title, fg_col, bg_col, sub_col, grid_col):
        """Menerapkan palet warna, tipografi, dan animasi secara konsisten pada QChart."""
        if not chart:
            return
        chart.setTitle(title)
        chart.setTitleFont(QFont("Roboto", 13, QFont.Bold))
        chart.setTitleBrush(QBrush(fg_col))
        chart.setBackgroundBrush(QBrush(bg_col))
        chart.setAnimationOptions(QChart.NoAnimation)
        chart.setMargins(QMargins(4, 4, 4, 4))
        if chart.legend():
            chart.legend().setLabelColor(fg_col)
            chart.legend().setFont(QFont("Roboto", 9))
            chart.legend().setAlignment(Qt.AlignBottom)
            chart.legend().setBackgroundVisible(False)
        for ax in chart.axes():
            ax.setLabelsColor(sub_col)
            ax.setLabelsFont(QFont("Roboto", 10 if isinstance(ax, (QBarCategoryAxis, QCategoryAxis)) else 9))
            ax.setGridLineColor(grid_col)
            ax.setTitleBrush(QBrush(sub_col))
            ax.setTitleFont(QFont("Roboto", 8, QFont.Bold))
            if isinstance(ax, (QBarCategoryAxis, QCategoryAxis)):
                ax.setLabelsAngle(-25)
            elif isinstance(ax, QValueAxis):
                if "%" not in ax.labelFormat():
                    if ax.max() <= 10 and not float(ax.max()).is_integer():
                        ax.setLabelFormat("%.1f")
                    else:
                        ax.setLabelFormat("%d")

    def _on_comp_engine_changed(self, idx):
        if hasattr(self, 'comp_chart_stack'):
            self.comp_chart_stack.setCurrentIndex(idx)

    def _on_comp_tab_changed(self, idx):
        compact = idx != 0
        self.table_timeline_repo.setVisible(not compact)
        self.comp_cards_widget.setVisible(not compact)

    def _on_vol_engine_changed(self, idx):
        if hasattr(self, 'vol_chart_stack'):
            self.vol_chart_stack.setCurrentIndex(idx)

    # ──────────────────────────────────────────────────────────────────────────
    # DASHBOARD OVERVIEW
    # ──────────────────────────────────────────────────────────────────────────
    @staticmethod
    def _projection_ready(datasets):
        """OLS is shown only for four or more distinct, consecutive quarters."""
        if len(datasets) < 4:
            return False
        quarters = []
        for item in datasets:
            key = item.get('sort_key', ())
            regions = item.get('per_kec', {})
            if (len(key) < 2 or not 1 <= key[1] <= 12 or
                    len(regions) < len(core.DEFAULT_KECAMATAN) or
                    any(regions.get(kec, {}).get('aktif', 0) <= 0
                        for kec, _ in core.DEFAULT_KECAMATAN) or
                    sum(row.get('aktif', 0) for row in regions.values()) != item.get('total_kpu')):
                return False
            quarters.append(key[0] * 4 + (key[1] - 1) // 3)
        return len(set(quarters)) == len(quarters) and all(
            b - a == 1 for a, b in zip(quarters, quarters[1:])
        )

    @staticmethod
    def _trend_projection_ready(datasets):
        """Trend scenarios need two valid, distinct, consecutive quarters."""
        if len(datasets) < 2:
            return False
        quarters = []
        for item in datasets:
            key = item.get('sort_key', ())
            if (len(key) < 2 or not 1 <= key[1] <= 12 or
                    item.get('total_kpu', 0) <= 0):
                return False
            quarters.append(key[0] * 4 + (key[1] - 1) // 3)
        return len(set(quarters)) == len(quarters) and all(
            b - a == 1 for a, b in zip(quarters, quarters[1:])
        )

    @staticmethod
    def _projection_scenarios(slope, intercept, residual, count):
        center_1 = slope * count + intercept
        spread_1 = max(1.0, abs(slope) * 0.4 + residual)
        center_2 = slope * (count + 1) + intercept
        spread_2 = max(2.0, abs(slope) * 0.6 + residual * 1.4)
        return (
            int(round(center_1 - spread_1)), int(round(center_1)), int(round(center_1 + spread_1)),
            int(round(center_2 - spread_2)), int(round(center_2)), int(round(center_2 + spread_2)),
        )

    def _dashboard_history(self):
        """Use the latest revision of each quarter for the overview."""
        by_quarter = {}
        current = next((d for d in self.timeline_datasets
                        if d.get('file') and os.path.abspath(d['file']) == os.path.abspath(self.current_file)), None)
        cutoff = current.get('sort_key', ()) if current else ()
        for item in sorted(self.timeline_datasets, key=lambda d: d.get('sort_key', ())):
            key = item.get('sort_key', ())
            if len(key) >= 2 and item.get('total_kpu', 0) > 0 and (not cutoff or key <= cutoff):
                by_quarter[(key[0], (key[1] - 1) // 3 + 1)] = item
        return list(by_quarter.values())[-8:]

    def _render_dashboard_charts(self):
        axes = (self.ax_dashboard_change, self.ax_dashboard_reasons,
                self.ax_dashboard_trend)
        bg = '#201844' if self.is_dark_mode else '#FFFFFF'
        fg = '#FFFFFF' if self.is_dark_mode else '#0F2C59'
        secondary = '#D1C9E8' if self.is_dark_mode else '#475569'
        grid = '#3B315B' if self.is_dark_mode else '#E2E8F0'
        self.fig_dashboard.patch.set_facecolor(bg)
        for ax in axes:
            ax.clear()
            ax.set_facecolor(bg)
            ax.tick_params(axis='both', colors=secondary, labelsize=9)
            ax.grid(axis='x', color=grid, linewidth=0.7)
            ax.set_axisbelow(True)
            for side in ('top', 'right', 'left'):
                ax.spines[side].set_visible(False)
            ax.spines['bottom'].set_color(grid)

        st = self.summary_stats
        if not st.get('per_kec'):
            self.ax_dashboard_change.set_axis_off()
            self.ax_dashboard_change.text(0.5, 0.5, 'Buka berkas Sidalih untuk melihat ikhtisar',
                                          ha='center', va='center', color=secondary,
                                          transform=self.ax_dashboard_change.transAxes)
            for ax in axes[1:]:
                ax.set_axis_off()
            self.canvas_dashboard.draw()
            return

        current = next((d for d in self.timeline_datasets
                        if d.get('file') and os.path.abspath(d['file']) == os.path.abspath(self.current_file)), None)
        period = current.get('label', '') if current else self.parsed_metadata.get('periode', '')
        self.lbl_dashboard_period.setText(period or os.path.basename(self.current_file))
        exceptions = [(k, d['diff']) for k, d in st['per_kec'].items() if d.get('diff')]
        if exceptions:
            names = ', '.join(f'{k} ({v:+,})' for k, v in exceptions[:3])
            more = f' dan {len(exceptions) - 3} lainnya' if len(exceptions) > 3 else ''
            audit_text = f'{len(exceptions)} kecamatan berselisih: {names}{more}. Periksa Form A.DPB3.'
            audit_color = '#F87171' if self.is_dark_mode else '#B91C1C'
        else:
            audit_text = (f'{len(st["per_kec"])}/{len(st["per_kec"])} kecamatan sesuai. '
                          f'Form A {st["tot_hasil"]:,} = Sidalih KPU {st["tot_kpu"]:,}.')
            audit_color = '#34D399' if self.is_dark_mode else '#15803D'
        self.lbl_dashboard_audit.setText(audit_text)
        self.lbl_dashboard_audit.setStyleSheet(
            f'padding: 9px 12px; color: {audit_color}; font-weight: 700;')

        # Two measures answer which kecamatan needs attention this period.
        rows = sorted(st['per_kec'].items(),
                      key=lambda row: max(row[1].get('total_baru', 0), row[1].get('tms_sum', 0)),
                      reverse=True)
        labels = [name for name, _ in rows]
        baru = [d.get('total_baru', 0) for _, d in rows]
        tms = [d.get('tms_sum', 0) for _, d in rows]
        y = np.arange(len(rows))
        ax = self.ax_dashboard_change
        bars_b = ax.barh(y - 0.18, baru, 0.34, color='#059669', label='Baru')
        bars_t = ax.barh(y + 0.18, tms, 0.34, color='#DC2626', label='TMS')
        ax.set_yticks(y, labels=labels)
        ax.invert_yaxis()
        ax.set_xlim(0, max(baru + tms + [1]) * 1.21)
        ax.set_title('Baru dan TMS per kecamatan', loc='left', fontsize=12,
                     fontweight='bold', color=fg, pad=12)
        ax.legend(loc='lower right', frameon=False, labelcolor=fg, fontsize=9)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{value:,.0f}'))
        for bars, values in ((bars_b, baru), (bars_t, tms)):
            for bar, value in zip(bars, values):
                if value:
                    ax.annotate(f'{value:,}', (value, bar.get_y() + bar.get_height() / 2),
                                xytext=(3, 0), textcoords='offset points', va='center',
                                fontsize=8, color=fg)

        # The right chart explains the composition without tiny pie slices.
        reason_names = ['Meninggal', 'Ganda', 'Di bawah umur', 'Pindah domisili',
                        'WNA', 'TNI', 'Polri', 'TPS tidak sesuai']
        reason_rows = sorted(((name, value) for name, value in
                              zip(reason_names, st.get('tot_tms_cats', [])) if value > 0),
                             key=lambda row: row[1], reverse=True)
        ax = self.ax_dashboard_reasons
        ax.set_title('Alasan TMS', loc='left', fontsize=12, fontweight='bold', color=fg, pad=10)
        if reason_rows:
            names, values = zip(*reason_rows)
            bars = ax.barh(names, values, color='#2563EB', height=0.6)
            ax.invert_yaxis()
            ax.set_xlim(0, max(values) * 1.38)
            for bar, value in zip(bars, values):
                ax.annotate(f'{value:,}  ({value / max(1, st["tot_tms"]) * 100:.1f}%)',
                            (value, bar.get_y() + bar.get_height() / 2),
                            xytext=(4, 0), textcoords='offset points', va='center',
                            fontsize=8, color=fg)
        else:
            ax.set_axis_off()
            ax.text(0.5, 0.5, 'Belum ada pemilih TMS', ha='center', va='center',
                    color=secondary, transform=ax.transAxes)

        ax = self.ax_dashboard_trend
        history = self._dashboard_history()
        basis = f' · basis {len(history)} TW' if len(history) >= 2 else ''
        ax.set_title(f'Tren dan proyeksi{basis}', loc='left', fontsize=10.5,
                     fontweight='bold', color=fg, pad=10)
        if len(history) >= 2:
            actual = [d['total_kpu'] for d in history]
            ticks = [f'TW {(d["sort_key"][1] - 1) // 3 + 1}\n{d["sort_key"][0]}' for d in history]
            ax.plot(range(len(actual)), actual, color='#2563EB', marker='o',
                    linewidth=2, label='Aktual')
            if self._trend_projection_ready(history):
                slope, intercept, _, residual = core.calculate_ols_regression(
                    list(range(len(actual))), actual)
                lower_1, moderate_1, upper_1, lower_2, moderate_2, upper_2 = (
                    self._projection_scenarios(slope, intercept, residual, len(actual)))
                projection_x = [len(actual) - 1, len(actual), len(actual) + 1]
                moderate = [actual[-1], moderate_1, moderate_2]
                upper = [actual[-1], upper_1, upper_2]
                lower = [actual[-1], lower_1, lower_2]
                ax.fill_between(projection_x, lower, upper, color='#94A3B8', alpha=0.16,
                                zorder=1)
                ax.plot(projection_x, moderate, color='#7C3AED', linestyle='--', marker='o',
                        linewidth=1.7, markersize=4, label='Moderat', zorder=3)
                ax.plot(projection_x, upper, color='#059669', linestyle=':', marker='^',
                        linewidth=1.7, markersize=4, label='Atas', zorder=3)
                ax.plot(projection_x, lower, color='#DC2626', linestyle=':', marker='v',
                        linewidth=1.7, markersize=4, label='Bawah', zorder=3)
                ticks.extend(['T+1', 'T+2'])
            else:
                ax.text(0.02, 0.06, 'Proyeksi perlu 2 triwulan valid berurutan',
                        transform=ax.transAxes, color=secondary, fontsize=8)
            ax.set_xticks(range(len(ticks)), ticks, fontsize=8)
            ax.legend(loc='upper left', frameon=False, labelcolor=fg, fontsize=8.5, ncol=2)
            ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{value:,.0f}'))
            ax.grid(axis='y', color=grid, linewidth=0.7)
        else:
            ax.set_axis_off()
            ax.text(0.5, 0.5, 'Tren tersedia setelah 2 periode', ha='center', va='center',
                    color=secondary, transform=ax.transAxes)
        self.fig_dashboard.subplots_adjust(left=0.18, right=0.97, top=0.92,
                                           bottom=0.10, wspace=0.65)
        self.canvas_dashboard.draw()

    def _show_reconciliation_flow(self):
        if not self.summary_stats.get('per_kec'):
            QMessageBox.information(self, 'Alur angka', 'Buka berkas Sidalih terlebih dahulu.')
            return
        st = self.summary_stats
        dialog = QDialog(self)
        dialog.setWindowTitle('Alur rekonsiliasi pemilih')
        row = QHBoxLayout(dialog)
        steps = [('Pemilih awal', st['tot_c3']), ('− TMS', st['tot_tms']),
                 ('+ Baru', st['tot_baru']), ('= Form A', st['tot_hasil']),
                 ('Sidalih KPU', st['tot_kpu'])]
        for label, value in steps:
            box = QFrame()
            box.setObjectName('dashboardToolbar')
            column = QVBoxLayout(box)
            caption = QLabel(label)
            number = QLabel(f'{value:,}')
            number.setStyleSheet('font-size: 18px; font-weight: 700;')
            column.addWidget(caption)
            column.addWidget(number)
            row.addWidget(box)
        dialog.resize(850, 120)
        dialog.exec()

    def _render_forma_charts(self):
        """Merender perbandingan L/P per kecamatan dan komposisi total aktif."""
        if not HAS_QTCHARTS or not self.chart_forma_bar or not self.summary_stats.get('per_kec'):
            return
        st = self.summary_stats

        bg_col = QColor("#201844" if self.is_dark_mode else "#FFFFFF")
        fg_col = QColor("#FFFFFF" if self.is_dark_mode else "#0F2C59")
        sub_col = QColor("#A59AC5" if self.is_dark_mode else "#64748B")
        grid_col = QColor("#2F225E" if self.is_dark_mode else "#E2E8F0")

        self.chart_forma_bar.removeAllSeries()
        for ax in list(self.chart_forma_bar.axes()):
            self.chart_forma_bar.removeAxis(ax)

        set_lk = QBarSet("Laki-laki")
        set_lk.setColor(QColor("#7C3AED"))
        set_pr = QBarSet("Perempuan")
        set_pr.setColor(QColor("#06B6D4"))

        categories = []
        max_val = 100
        for kec, _ in core.DEFAULT_KECAMATAN:
            categories.append(self._short_kecamatan_labels([kec])[0])
            aktif_kec = self.extracted_data.get('aktif', {}).get(kec, {})
            lk = aktif_kec.get('lk', 0) if isinstance(aktif_kec, dict) else 0
            pr = aktif_kec.get('pr', 0) if isinstance(aktif_kec, dict) else 0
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

        self._apply_chart_theme(self.chart_forma_bar, "Pemilih aktif menurut jenis kelamin", fg_col, bg_col, sub_col, grid_col)

        total_active = max(0, st.get('tot_kpu', 0))
        total_lk = max(0, st.get('tot_lk', 0))
        total_pr = max(0, st.get('tot_pr', 0))
        gender_total = total_lk + total_pr
        unclassified = max(0, total_active - gender_total)
        pie_total = total_active if total_active >= gender_total else gender_total

        gender_segments = [
            ("Laki-laki", total_lk, "#7C3AED", "#FFFFFF"),
            ("Perempuan", total_pr, "#06B6D4", "#0F172A"),
            ("Belum terinci", unclassified, "#94A3B8", "#0F172A"),
        ]
        small_slices = []
        denominator = pie_total or 1
        ax_gender = self.ax_forma_gender
        ax_gender.clear()
        ax_gender.set_facecolor(bg_col.name())
        self.fig_forma_gender.patch.set_facecolor(bg_col.name())
        ax_gender.set_title("Komposisi pemilih aktif", loc="left", fontsize=12,
                            fontweight="bold", color=fg_col.name(), pad=8)
        visible_segments = [(label, value, color, label_color)
                            for label, value, color, label_color in gender_segments if value > 0]
        if pie_total > 0:
            wedges, _ = ax_gender.pie(
                [value for _, value, _, _ in visible_segments],
                colors=[color for _, _, color, _ in visible_segments],
                startangle=90, counterclock=False, radius=0.96,
                wedgeprops={"linewidth": 1.2, "edgecolor": bg_col.name()})
            for wedge, (label, value, _, label_color) in zip(wedges, visible_segments):
                percentage = value / denominator * 100
                if percentage < 12:
                    small_slices.append(f"{label}: {value:,} ({percentage:.1f}%)")
                    continue
                angle = math.radians((wedge.theta1 + wedge.theta2) / 2)
                label_radius = 0.50
                ax_gender.text(
                    label_radius * math.cos(angle), label_radius * math.sin(angle),
                    f"{label}\nJumlah: {value:,}\nPersentase: {percentage:.1f}%",
                    ha="center", va="center", fontsize=11, fontweight="bold",
                    color=label_color, linespacing=1.25)
        else:
            ax_gender.text(0.5, 0.5, "Belum ada data pemilih aktif", ha="center", va="center",
                           color=fg_col.name(), transform=ax_gender.transAxes, fontsize=10)
        ax_gender.set_aspect("equal")
        ax_gender.set_axis_off()
        self.fig_forma_gender.subplots_adjust(left=0.02, right=0.98, top=0.90, bottom=0.03)
        self.canvas_forma_gender.draw()

        if gender_total > total_active:
            note = (
                "Jumlah rincian L/P melampaui total aktif; persentase memakai jumlah L+P tercatat.")
        elif total_active == 0:
            note = "Belum ada data pemilih aktif."
        else:
            note = ""
        if small_slices:
            note = "Irisan kecil — " + "; ".join(small_slices) + (f". {note}" if note else "")
        self.lbl_forma_gender_note.setText(note)
        self.lbl_forma_gender_note.setStyleSheet(f"color: {sub_col.name()}; font-size: 9pt;")

    def _set_chart_hover(self, canvas, targets):
        """Show the current chart data on hover without reconnecting after redraws."""
        if getattr(canvas, '_hover_text', None) is not None:
            QToolTip.hideText()
        canvas._hover_text = None
        canvas._hover_targets = targets
        if hasattr(canvas, '_hover_cid'):
            return

        canvas.setMouseTracking(True)

        def on_hover(event):
            if getattr(event, 'inaxes', None) is not None:
                for artist, label in reversed(canvas._hover_targets):
                    if artist.axes is event.inaxes and artist.contains(event)[0]:
                        if label != canvas._hover_text or not QToolTip.isVisible():
                            QToolTip.showText(QCursor.pos(), label, canvas)
                            canvas._hover_text = label
                        return
            if canvas._hover_text is not None:
                QToolTip.hideText()
                canvas._hover_text = None

        canvas._hover_cid = canvas.mpl_connect('motion_notify_event', on_hover)
        canvas.mpl_connect('figure_leave_event', on_hover)

    def _render_tms_charts(self):
        if not self.summary_stats.get('per_kec'):
            return
        st = self.summary_stats
        bg = '#201844' if self.is_dark_mode else '#FFFFFF'
        fg = '#FFFFFF' if self.is_dark_mode else '#0F2C59'
        secondary = '#D1C9E8' if self.is_dark_mode else '#475569'
        grid = '#3B315B' if self.is_dark_mode else '#E2E8F0'
        reasons = ['Meninggal', 'Ganda', 'Di bawah umur', 'Pindah domisili',
                   'WNA', 'TNI', 'Polri', 'TPS tidak sesuai']
        reason_colors = {
            'Meninggal': '#C62828', 'Ganda': '#EF6C00',
            'Di bawah umur': '#6A1B9A', 'Pindah domisili': '#1565C0',
            'WNA': '#00838F', 'TNI': '#2E7D32',
            'Polri': '#8D6E00', 'TPS tidak sesuai': '#AD1457',
        }
        rows = sorted(((name, value) for name, value in
                       zip(reasons, st.get('tot_tms_cats', [])) if value > 0),
                      key=lambda row: row[1], reverse=True)
        pie_ax = self.ax_tms_reason
        pie_ax.clear()
        self.fig_tms_reason.patch.set_facecolor(bg)
        pie_ax.set_facecolor(bg)
        pie_ax.set_title('Alasan TMS', loc='left', fontsize=12,
                         fontweight='bold', color=fg, pad=8)
        small_slices = []
        pie_hover_targets = []
        if rows:
            total = sum(value for _, value in rows)
            wedges, category_labels, percentage_labels = pie_ax.pie(
                [value for _, value in rows],
                labels=[f'{name}\n{value:,}' if value / total >= 0.1 else ''
                        for name, value in rows],
                autopct=lambda percentage: f'{percentage:.0f}%' if percentage >= 10 else '',
                colors=[reason_colors[name] for name, _ in rows],
                startangle=90, counterclock=False, radius=0.82,
                labeldistance=1.18, pctdistance=0.62,
                textprops={'color': fg, 'fontsize': 10},
                wedgeprops={'linewidth': 1.2, 'edgecolor': bg})
            pie_hover_targets = [
                (wedge, f'{name}\nJumlah: {value:,} pemilih\n{value / total:.1%} dari seluruh TMS')
                for wedge, (name, value) in zip(wedges, rows)]
            for label in category_labels:
                label.set_fontsize(10)
            for percentage_label, (name, _) in zip(percentage_labels, rows):
                percentage_label.set_fontsize(12)
                percentage_label.set_fontweight('bold')
                percentage_label.set_color('#1F2937' if name == 'Ganda' else '#FFFFFF')
            small_slices = [(wedge, f'{name}: {value:,} ({value / total:.1%})')
                            for wedge, (name, value) in zip(wedges, rows)
                            if value / total < 0.1]
            if small_slices:
                handles, labels = zip(*small_slices)
                pie_ax.legend(handles, labels, loc='upper center',
                              bbox_to_anchor=(0.5, -0.15),
                              ncol=2 if len(small_slices) > 2 else 1,
                              frameon=False, fontsize=10, labelcolor=fg,
                              handlelength=1.8, handleheight=0.8)
        else:
            pie_ax.text(0.5, 0.5, 'Tidak ada pemilih TMS', ha='center', va='center',
                        color=fg, transform=pie_ax.transAxes, fontsize=10)
        pie_ax.set_aspect('equal')
        pie_ax.set_xlim(-1.4, 1.4)
        pie_ax.set_ylim(-1.2, 1.2)
        pie_ax.set_axis_off()
        self.fig_tms_reason.subplots_adjust(left=0.05, right=0.95, top=0.9,
                                            bottom=(0.36 if len(small_slices) > 4 else
                                                    0.29 if len(small_slices) > 2 else
                                                    0.22 if small_slices else 0.05))
        self._set_chart_hover(self.canvas_tms_reason, pie_hover_targets)
        self.canvas_tms_reason.draw()

        show_rate = self.combo_tms_metric.currentIndex() == 1
        chart_rows = []
        for kec, d in st['per_kec'].items():
            baseline = d.get('c3', 0)
            if show_rate and baseline <= 0:
                continue
            counts = list(d.get('tms_list', [])[:len(reasons)])
            counts.extend([0] * (len(reasons) - len(counts)))
            values = [count / baseline * 100 if show_rate else count for count in counts]
            chart_rows.append((kec, values, sum(values), counts, baseline))
        chart_rows.sort(key=lambda row: row[2], reverse=True)
        ax = self.ax_tms_bar
        ax.clear()
        self.fig_tms_bar.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        ax.set_title('Alasan TMS per kecamatan',
                     loc='left', fontsize=12, fontweight='bold', color=fg, pad=10)
        totals = [row[2] for row in chart_rows]
        bar_hover_targets = []
        if chart_rows and any(totals):
            labels = [row[0] for row in chart_rows]
            positions = np.arange(len(chart_rows))
            left = np.zeros(len(chart_rows))
            for index, reason in enumerate(reasons):
                values = np.array([row[1][index] for row in chart_rows])
                if not np.any(values):
                    continue
                bars = ax.barh(positions, values, left=left, color=reason_colors[reason],
                               label=reason, height=0.64)
                for bar, row in zip(bars, chart_rows):
                    count = row[3][index]
                    if count <= 0:
                        continue
                    rate_note = (f'\n{row[1][index]:.2f}% dari {row[4]:,} pemilih awal'
                                 if show_rate else '')
                    bar_hover_targets.append((
                        bar, f'{row[0]} · {reason}\nJumlah: {count:,} pemilih'
                             f'\nTotal TMS: {sum(row[3]):,} pemilih{rate_note}'))
                left += values
            ax.set_yticks(positions)
            ax.set_yticklabels(labels)
            ax.invert_yaxis()
            ax.set_xlim(0, max(totals) * 1.2)
            for position, value in zip(positions, totals):
                label = f'{value:.2f}%' if show_rate else f'{value:,.0f}'
                ax.annotate(label, (value, position),
                            xytext=(4, 0), textcoords='offset points', va='center',
                            fontsize=9, color=fg)
            ax.set_xlabel('% dari pemilih awal' if show_rate else 'Jumlah pemilih',
                          fontsize=9, color=secondary, labelpad=7)
            ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.15), ncol=3,
                      frameon=False, fontsize=9, labelcolor=secondary,
                      handlelength=1.6, columnspacing=1.2)
        else:
            ax.set_axis_off()
            message = ('Pemilih awal belum tersedia' if show_rate and not chart_rows
                       else 'Tidak ada pemilih TMS')
            ax.text(0.5, 0.5, message, ha='center', va='center',
                    color=secondary, transform=ax.transAxes)
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_tms_bar.subplots_adjust(left=0.27, right=0.96, top=0.9, bottom=0.24)
        self._set_chart_hover(self.canvas_tms_bar, bar_hover_targets)
        self.canvas_tms_bar.draw()

    def _render_baru_charts(self):
        if not self.summary_stats.get('per_kec'):
            return
        rows = sorted(self.summary_stats['per_kec'].items(),
                      key=lambda row: max(row[1].get('total_baru', 0),
                                          row[1].get('total_ubah', 0)), reverse=True)
        names = [name for name, _ in rows]
        baru = [d.get('total_baru', 0) for _, d in rows]
        ubah = [d.get('total_ubah', 0) for _, d in rows]
        bg = '#201844' if self.is_dark_mode else '#FFFFFF'
        fg = '#FFFFFF' if self.is_dark_mode else '#0F2C59'
        secondary = '#D1C9E8' if self.is_dark_mode else '#475569'
        grid = '#3B315B' if self.is_dark_mode else '#E2E8F0'

        # Region comparison remains grouped so Baru and Ubah can be compared directly.
        self.fig_baru.patch.set_facecolor(bg)
        y = np.arange(len(rows))
        ax = self.ax_baru
        ax.clear()
        ax.set_facecolor(bg)
        bars_baru = ax.barh(y - 0.18, baru, 0.34, color='#047857', label='Pemilih baru')
        bars_ubah = ax.barh(y + 0.18, ubah, 0.34, color='#B45309', label='Ubah data')
        ax.set_yticks(y, labels=names)
        ax.invert_yaxis()
        ax.set_xlim(0, max(baru + ubah + [1]) * 1.30)
        ax.set_title('Pemilih baru dan ubah data per kecamatan', loc='left',
                     fontsize=12, fontweight='bold', color=fg, pad=10)
        ax.legend(loc='lower right', frameon=False, labelcolor=fg, fontsize=9)
        for bars, values in ((bars_baru, baru), (bars_ubah, ubah)):
            for bar, value in zip(bars, values):
                if value:
                    ax.annotate(f'{value:,}', (value, bar.get_y() + bar.get_height() / 2),
                                xytext=(4, 0), textcoords='offset points', va='center',
                                fontsize=9, color=fg)
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{value:,.0f}'))
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_baru.subplots_adjust(left=0.22, right=0.97, top=0.91, bottom=0.1)
        self.canvas_baru.draw()

        # County-wide pie: how the combined Baru + Ubah total is composed.
        pie_ax = self.ax_baru_pie
        pie_ax.clear()
        pie_ax.set_facecolor(bg)
        self.fig_baru_pie.patch.set_facecolor(bg)
        pie_ax.set_title('Komposisi aktivitas', loc='left', fontsize=12,
                         fontweight='bold', color=fg, pad=8)
        totals = [sum(baru), sum(ubah)]
        segments = [
            ('Pemilih baru', totals[0], '#047857'),
            ('Ubah data', totals[1], '#B45309'),
        ]
        pie_total = sum(totals)
        small_slices = []
        visible_segments = [(label, value, color) for label, value, color in segments if value > 0]
        if pie_total > 0:
            wedges, _ = pie_ax.pie(
                [value for _, value, _ in visible_segments],
                colors=[color for _, _, color in visible_segments],
                startangle=90, counterclock=False, radius=0.96,
                wedgeprops={'linewidth': 1.2, 'edgecolor': bg})
            for wedge, (label, value, _) in zip(wedges, visible_segments):
                percentage = value / pie_total * 100
                if percentage < 12:
                    small_slices.append(f'{label}: {value:,} ({percentage:.1f}%)')
                    continue
                angle = math.radians((wedge.theta1 + wedge.theta2) / 2)
                label_radius = 0.50
                pie_ax.text(
                    label_radius * math.cos(angle), label_radius * math.sin(angle),
                    f'{label}\nJumlah: {value:,}\nPersentase: {percentage:.1f}%',
                    ha='center', va='center', fontsize=11, fontweight='bold',
                    color='#FFFFFF', linespacing=1.25)
        else:
            pie_ax.text(0.5, 0.5, 'Belum ada data Baru & Ubah', ha='center', va='center',
                        color=fg, transform=pie_ax.transAxes, fontsize=10)
        pie_ax.set_aspect('equal')
        pie_ax.set_axis_off()
        self.fig_baru_pie.subplots_adjust(left=0.02, right=0.98, top=0.90, bottom=0.03)
        self.canvas_baru_pie.draw()
        note = 'Persentase dari total pemilih Baru + Ubah.' if pie_total else 'Belum ada data.'
        if small_slices:
            note = 'Irisan kecil — ' + '; '.join(small_slices) + '. ' + note
        self.lbl_baru_pie_note.setText(note)
        self.lbl_baru_pie_note.setStyleSheet(f'color: {secondary}; font-size: 9pt;')

    def _render_disabilitas_charts(self):
        if not self.summary_stats.get('per_kec'):
            return
        st = self.summary_stats
        bg = '#201844' if self.is_dark_mode else '#FFFFFF'
        fg = '#FFFFFF' if self.is_dark_mode else '#0F2C59'
        secondary = '#D1C9E8' if self.is_dark_mode else '#475569'
        grid = '#3B315B' if self.is_dark_mode else '#E2E8F0'
        categories = ['Fisik', 'Intelektual', 'Mental', 'Wicara', 'Rungu', 'Netra']
        category_colors = {
            'Fisik': '#1565C0', 'Intelektual': '#EF6C00', 'Mental': '#2E7D32',
            'Wicara': '#C62828', 'Rungu': '#6A1B9A', 'Netra': '#00838F',
        }
        cat_rows = sorted(((name, count) for name, count in
                           zip(categories, st.get('tot_dis_cats', [])) if count > 0),
                          key=lambda row: row[1], reverse=True)
        pie_ax = self.ax_dis_types
        pie_ax.clear()
        self.fig_dis_types.patch.set_facecolor(bg)
        pie_ax.set_facecolor(bg)
        pie_ax.set_title('Ragam disabilitas', loc='left', fontsize=12,
                         fontweight='bold', color=fg, pad=8)
        pie_hover_targets = []
        if cat_rows:
            values = [count for _, count in cat_rows]
            wedges, category_labels, percentage_labels = pie_ax.pie(
                values,
                labels=[f'{name}\n{count:,}' for name, count in cat_rows],
                autopct=lambda percentage: f'{percentage:.0f}%',
                colors=[category_colors[name] for name, _ in cat_rows],
                startangle=90, counterclock=False, radius=0.80,
                labeldistance=1.18, pctdistance=0.62,
                textprops={'color': fg, 'fontsize': 10},
                wedgeprops={'linewidth': 1.2, 'edgecolor': bg})
            total = sum(values)
            pie_hover_targets = [
                (wedge, f'{name}\nJumlah: {count:,} pemilih\n{count / total:.1%} dari seluruh disabilitas')
                for wedge, (name, count) in zip(wedges, cat_rows)]
            for label in category_labels:
                label.set_fontsize(10)
            for percentage_label, (name, _) in zip(percentage_labels, cat_rows):
                percentage_label.set_fontsize(12)
                percentage_label.set_fontweight('bold')
                percentage_label.set_color('#1F2937' if name == 'Intelektual' else '#FFFFFF')
        else:
            pie_ax.text(0.5, 0.5, 'Tidak ada data disabilitas', ha='center', va='center',
                        color=fg, transform=pie_ax.transAxes, fontsize=10)
        pie_ax.set_aspect('equal')
        pie_ax.set_xlim(-1.45, 1.45)
        pie_ax.set_ylim(-1.25, 1.25)
        pie_ax.set_axis_off()
        self.fig_dis_types.subplots_adjust(left=0.04, right=0.96, top=0.90, bottom=0.05)
        self._set_chart_hover(self.canvas_dis_types, pie_hover_targets)
        self.canvas_dis_types.draw()

        show_rate = self.combo_dis_metric.currentIndex() == 1
        region_rows = []
        for kec, d in st['per_kec'].items():
            counts = list(d.get('dis_list', [])[:len(categories)])
            counts.extend([0] * (len(categories) - len(counts)))
            active = d.get('total_kpu', 0)
            if show_rate and active <= 0:
                continue
            values = [count / active * 1000 if show_rate else count for count in counts]
            region_rows.append((kec, values, sum(values), counts, active))
        region_rows.sort(key=lambda row: row[2], reverse=True)
        ax = self.ax_dis_regions
        ax.clear()
        self.fig_dis_regions.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        ax.set_title('Ragam disabilitas per kecamatan',
                     loc='left', fontsize=12, fontweight='bold', color=fg, pad=10)
        totals = [row[2] for row in region_rows]
        bar_hover_targets = []
        if region_rows and any(totals):
            labels = [row[0] for row in region_rows]
            positions = np.arange(len(region_rows))
            left = np.zeros(len(region_rows))
            for index, category in enumerate(categories):
                values = np.array([row[1][index] for row in region_rows])
                if not np.any(values):
                    continue
                bars = ax.barh(positions, values, left=left, color=category_colors[category],
                               label=category, height=0.64)
                for bar, row in zip(bars, region_rows):
                    count = row[3][index]
                    if count <= 0:
                        continue
                    rate_note = (f'\n{row[1][index]:.2f} per 1.000 dari {row[4]:,} pemilih aktif'
                                 if show_rate else '')
                    bar_hover_targets.append((
                        bar, f'{row[0]} · {category}\nJumlah: {count:,} pemilih'
                             f'\nTotal disabilitas: {sum(row[3]):,} pemilih{rate_note}'))
                left += values
            ax.set_yticks(positions)
            ax.set_yticklabels(labels)
            ax.invert_yaxis()
            max_total = max(totals)
            ax.set_xlim(0, max_total * 1.2)
            for position, value in zip(positions, totals):
                label = f'{value:.2f}' if show_rate else f'{value:,.0f}'
                ax.annotate(label, (value, position),
                            xytext=(4, 0), textcoords='offset points', va='center',
                            fontsize=9, color=fg)
            ax.set_xlabel('Per 1.000 pemilih aktif' if show_rate else 'Jumlah pemilih',
                          fontsize=9, color=secondary, labelpad=7)
            ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.13), ncol=3,
                      frameon=False, fontsize=9, labelcolor=secondary,
                      handlelength=1.6, columnspacing=1.2)
        else:
            ax.set_axis_off()
            message = ('Total pemilih aktif belum tersedia' if show_rate and not region_rows
                       else 'Tidak ada data disabilitas')
            ax.text(0.5, 0.5, message, ha='center', va='center',
                    color=secondary, transform=ax.transAxes)
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_dis_regions.subplots_adjust(left=0.27, right=0.96, top=0.9, bottom=0.22)
        self._set_chart_hover(self.canvas_dis_regions, bar_hover_targets)
        self.canvas_dis_regions.draw()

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
                self._render_dashboard_charts()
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
        if added:
            self._render_dashboard_charts()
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
        self._render_dashboard_charts()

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
        self._render_dashboard_charts()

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
            projection_ready = self._projection_ready(slice_data)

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

                proj_aktif_k = a_target + delta_k if projection_ready else a_target
                proj_beban_k = (proj_aktif_k / max(1, tps_count)) if tps_count > 0 else 0
                is_crit = (beban_t >= 500 or (projection_ready and proj_beban_k >= 500))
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

            (proj_kons_1, proj_mod_1, proj_agr_1,
             proj_kons_2, proj_mod_2, proj_agr_2) = self._projection_scenarios(m, c, s_yx, N)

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
            if self._trend_projection_ready(slice_data):
                projection_label = "Moderat" if projection_ready else f"Indikatif · {N} triwulan"
                self.kpi_c_proj.update_metrics(
                    f"{proj_mod_1:,}", f"Atas: {proj_agr_1:,}  •  Bawah: {proj_kons_1:,}", projection_label)
            else:
                self.kpi_c_proj.update_metrics("—", "Perlu 2 triwulan berurutan", "Belum tersedia")
            crit_txt = "AMAN" if critical_count == 0 else f"{critical_count} KEC"
            self.kpi_c_tps.update_metrics(crit_txt, f"Ambang >500: {critical_count} Titik", "Kritis" if critical_count > 0 else "Normal")

            # 5. Render Sub-Tampilan
            self.render_comp_table(base_data, target_data, deltas_kec, d_aktif, d_baru, d_tms, d_dis)
            self.render_comp_charts(slice_data, deltas_kec,
                                    proj_kons_1, proj_mod_1, proj_agr_1,
                                    proj_kons_2, proj_mod_2, proj_agr_2, projection_ready)
            self.render_comp_volatility(slice_data, deltas_kec, base_data, target_data)
            self.render_comp_narrative(slice_data, base_data, target_data, deltas_kec, d_aktif, pct_growth, cqgr, d_baru, d_tms, d_dis,
                                       m, c, r2, proj_kons_1, proj_mod_1, proj_agr_1,
                                       expected_deaths, actual_deaths, death_gap, critical_kec_list, projection_ready)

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

    def render_comp_charts(self, slice_data, deltas_kec,
                           proj_kons_1, proj_mod_1, proj_agr_1,
                           proj_kons_2, proj_mod_2, proj_agr_2, projection_ready):
        if hasattr(self, 'lbl_comp_projection_basis'):
            is_limited = self._trend_projection_ready(slice_data) and not projection_ready
            self.lbl_comp_projection_basis.setText(
                f'Indikatif · {len(slice_data)} triwulan' if is_limited else '')
        bg = '#201844' if self.is_dark_mode else '#FFFFFF'
        fg = '#FFFFFF' if self.is_dark_mode else '#0F2C59'
        secondary = '#D1C9E8' if self.is_dark_mode else '#475569'
        grid = '#3B315B' if self.is_dark_mode else '#E2E8F0'

        # Regional changes need a zero line so losses retain their sign.
        ax = self.ax_comp_growth
        ax.clear()
        self.fig_comp_growth.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        rows = sorted(deltas_kec.items(), key=lambda row: row[1]['delta_aktif'])
        names = [name for name, _ in rows]
        values = [d['delta_aktif'] for _, d in rows]
        bars = ax.barh(names, values,
                       color=['#059669' if value >= 0 else '#DC2626' for value in values],
                       height=0.65)
        ax.axvline(0, color=secondary, linewidth=1)
        ax.set_title(f'Perubahan pemilih: {slice_data[0]["label"]} → {slice_data[-1]["label"]}',
                     loc='left', fontsize=12, fontweight='bold', color=fg, pad=12)
        extent = max([abs(value) for value in values] + [1])
        ax.set_xlim(-extent * 1.27, extent * 1.27)
        for bar, value in zip(bars, values):
            ax.annotate(f'{value:+,}', (value, bar.get_y() + bar.get_height() / 2),
                        xytext=(4 if value >= 0 else -4, 0), textcoords='offset points',
                        ha='left' if value >= 0 else 'right', va='center', fontsize=9, color=fg)
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{value:+,.0f}'))
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_comp_growth.subplots_adjust(left=0.22, right=0.96, top=0.90, bottom=0.10)
        self.canvas_comp_growth.draw()

        # Actual periods are solid; each scenario continues through two future periods.
        ax = self.ax_comp_trend
        ax.clear()
        self.fig_comp.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        actual = [d['total_kpu'] for d in slice_data]
        labels = [f'TW {(d["sort_key"][1] - 1) // 3 + 1}\n{d["sort_key"][0]}'
                  for d in slice_data]
        ax.plot(range(len(actual)), actual, color='#2563EB', marker='o',
                linewidth=2.5, markersize=6, label='Aktual')
        for index, value in enumerate(actual):
            ax.annotate(f'{value:,}', (index, value), xytext=(0, 8),
                        textcoords='offset points', ha='center', fontsize=9, color=fg)
        if self._trend_projection_ready(slice_data):
            n = len(actual)
            projection_x = [n - 1, n, n + 1]
            moderate = [actual[-1], proj_mod_1, proj_mod_2]
            upper = [actual[-1], proj_agr_1, proj_agr_2]
            lower = [actual[-1], proj_kons_1, proj_kons_2]
            ax.fill_between(projection_x, lower, upper, color='#94A3B8', alpha=0.16,
                            zorder=1)
            ax.plot(projection_x, moderate, color='#7C3AED', linestyle='--', marker='o',
                    linewidth=2, markersize=5, label=f'Moderat · T+1 {proj_mod_1:,}', zorder=3)
            ax.plot(projection_x, upper, color='#059669', linestyle=':', marker='^',
                    linewidth=2, markersize=5, label=f'Atas · T+1 {proj_agr_1:,}', zorder=3)
            ax.plot(projection_x, lower, color='#DC2626', linestyle=':', marker='v',
                    linewidth=2, markersize=5, label=f'Bawah · T+1 {proj_kons_1:,}', zorder=3)
            labels.extend(['T+1', 'T+2'])
            note = (f'Basis {len(actual)} triwulan · rentang skenario, bukan interval kepercayaan'
                    if not projection_ready else
                    'Proyeksi hingga T+2 · rentang skenario, bukan interval kepercayaan')
        else:
            note = 'Proyeksi memerlukan 2 triwulan berurutan dengan data pemilih valid.'
        ax.set_xticks(range(len(labels)), labels, fontsize=9)
        ax.set_xlabel(note, fontsize=9, color=secondary, labelpad=12)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{value:,.0f}'))
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(axis='y', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        ax.legend(loc='upper left', frameon=False, labelcolor=fg, fontsize=8.5, ncol=2)
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_comp.subplots_adjust(left=0.13, right=0.96, top=0.96, bottom=0.20)
        self.canvas_comp.draw()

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
        quadrant_colors = ({
            'Q1': '#FBBF24', 'Q2': '#F87171',
            'Q3': '#C4B5FD', 'Q4': '#34D399',
        } if self.is_dark_mode else {
            'Q1': '#B45309', 'Q2': '#C62828',
            'Q3': '#6D28D9', 'Q4': '#047857',
        })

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
                if ci == 9:
                    item.setForeground(QColor(quadrant_colors[d['q_code']]))
                    item.setToolTip(d['quadrant_desc'])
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

        bg = '#201844' if self.is_dark_mode else '#FFFFFF'
        fg = '#FFFFFF' if self.is_dark_mode else '#0F2C59'
        secondary = '#D1C9E8' if self.is_dark_mode else '#475569'
        grid = '#3B315B' if self.is_dark_mode else '#E2E8F0'

        ax = self.ax_vol_rank
        ax.clear()
        self.fig_vol_rank.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        rank_rows = list(reversed(sorted_vol))
        names = [name for name, _ in rank_rows]
        values = [d['churn_rate'] for _, d in rank_rows]
        bars = ax.barh(names, values, color='#D97706', height=0.65)
        ax.axvline(kab_churn, color='#2563EB', linestyle='--', linewidth=1.5,
                   label=f'Kabupaten {kab_churn:.2f}%')
        ax.set_xlim(0, max(values + [1]) * 1.22)
        ax.set_title('Laju mutasi per kecamatan', loc='left', fontsize=12,
                     fontweight='bold', color=fg, pad=10)
        ax.set_xlabel('(Pemilih baru + TMS) / pemilih aktif', fontsize=9, color=secondary)
        ax.legend(loc='lower right', frameon=False, labelcolor=fg, fontsize=8)
        for bar, value in zip(bars, values):
            ax.annotate(f'{value:.2f}%', (value, bar.get_y() + bar.get_height() / 2),
                        xytext=(4, 0), textcoords='offset points', va='center',
                        color=fg, fontsize=9)
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_vol_rank.subplots_adjust(left=0.27, right=0.96, top=0.9, bottom=0.16)
        self.canvas_vol_rank.draw()

        # The table rank identifies each point; the tooltip carries the full values.
        ax = self.ax_vol_matrix
        ax.clear()
        self.fig_vol.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        xs = [d['net_growth_pct'] for _, d in sorted_vol]
        ys = [d['churn_rate'] for _, d in sorted_vol]
        median_y = sorted(ys)[len(ys) // 2]
        x_limit = max(max(abs(value) for value in xs), 0.1) * 1.22
        y_pad = max((max(ys) - min(ys)) * 0.2, 0.15)
        y_min = max(0, min(ys) - y_pad)
        y_max = max(ys) + y_pad
        ax.set_xlim(-x_limit, x_limit)
        ax.set_ylim(y_min, y_max)
        zone_alpha = 0.12 if self.is_dark_mode else 0.07
        for start, end, bottom, top, code in (
            (-x_limit, 0, median_y, y_max, 'Q2'),
            (0, x_limit, median_y, y_max, 'Q1'),
            (-x_limit, 0, y_min, median_y, 'Q3'),
            (0, x_limit, y_min, median_y, 'Q4'),
        ):
            ax.fill_between([start, end], bottom, top,
                            color=quadrant_colors[code], alpha=zone_alpha, zorder=0)
        zero_line = ax.axvline(0, color=secondary, linestyle='--', linewidth=1.2)
        median_line = ax.axhline(median_y, color=secondary, linestyle='--', linewidth=1.2)
        hover_targets = [
            (zero_line, 'Pertumbuhan 0%\nKiri: pemilih menyusut\nKanan: tetap atau bertambah'),
            (median_line, f'Ambang laju mutasi: {median_y:.2f}%\n'
                          'Pada atau di atas garis: mutasi relatif tinggi antar kecamatan'),
        ]
        for rank, (kec, d) in enumerate(sorted_vol, 1):
            point = ax.scatter([d['net_growth_pct']], [d['churn_rate']], s=230,
                               color=quadrant_colors[d['q_code']], edgecolor=bg,
                               linewidth=1.4, zorder=3)
            ax.annotate(str(rank), (d['net_growth_pct'], d['churn_rate']),
                        ha='center', va='center', fontsize=9, fontweight='bold',
                        color='#FFFFFF' if not self.is_dark_mode else '#1A1333', zorder=4)
            hover_targets.append((
                point, f'#{rank} {kec} · {d["quadrant"]}\n'
                       f'Aktif: {d["aktif_prev"]:,} → {d["aktif"]:,} pemilih\n'
                       f'Perubahan: {d["delta_aktif"]:+,} ({d["net_growth_pct"]:+.2f}%)\n'
                       f'Mutasi: {d["baru"]:,} baru + {d["tms"]:,} TMS = {d["gross_mutasi"]:,}\n'
                       f'Laju mutasi: {d["churn_rate"]:.2f}% dari pemilih aktif'))
        ax.set_title('Matriks risiko per kecamatan', loc='left', fontsize=12,
                     fontweight='bold', color=fg, pad=10)
        ax.set_xlabel('Perubahan pemilih aktif (%)', fontsize=9, color=secondary)
        ax.set_ylabel('Laju mutasi (%)', fontsize=9, color=secondary)
        for x, y, label, alignment, vertical, code in (
            (0.02, 0.96, 'Q2 · Pembersihan agresif', 'left', 'top', 'Q2'),
            (0.98, 0.96, 'Q1 · Ekspansif dinamis', 'right', 'top', 'Q1'),
            (0.02, 0.06, 'Q3 · Erosi pasif', 'left', 'bottom', 'Q3'),
            (0.98, 0.06, 'Q4 · Konsolidasi stabil', 'right', 'bottom', 'Q4'),
        ):
            ax.text(x, y, label, transform=ax.transAxes, ha=alignment, va=vertical,
                    fontsize=9, fontweight='bold', color=quadrant_colors[code])
        ax.annotate(f'Ambang {median_y:.2f}%', (x_limit, median_y),
                    xytext=(-5, 4), textcoords='offset points', ha='right',
                    fontsize=9, color=secondary)
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        for side in ('top', 'right'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        ax.spines['left'].set_color(grid)
        self.fig_vol.subplots_adjust(left=0.17, right=0.96, top=0.92, bottom=0.17)
        self._set_chart_hover(self.canvas_vol, hover_targets)
        self.canvas_vol.draw()

    def render_comp_narrative(self, slice_data, base, target, deltas_kec, d_aktif, pct_growth, cqgr, d_baru, d_tms, d_dis,
                              m, c, r2, proj_kons_1, proj_mod_1, proj_agr_1,
                              exp_deaths, actual_deaths, death_gap, critical_kec_list, projection_ready):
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
        ]
        if projection_ready:
            lines += [
                "2. PROYEKSI INDIKATIF PERIODE BERIKUTNYA (OLS)",
                "-" * 92,
                f"     Perkiraan tengah: {proj_mod_1:,} pemilih; skenario rendah–tinggi: {proj_kons_1:,}–{proj_agr_1:,}.",
                f"     Model: y = {m:+.2f}x + {c:.2f}; R² = {r2:.4f}.",
                "     Rentang skenario berasal dari aturan aplikasi, bukan interval kepercayaan statistik.",
                "",
            ]
        else:
            lines += [
                "2. PROYEKSI PERIODE BERIKUTNYA",
                "-" * 92,
                "     Belum ditampilkan: perlu sedikitnya 4 triwulan berurutan dengan total pemilih valid.",
                "",
            ]
        lines += [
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
                detail = f" | Skenario T+1 {proj_beban:.1f}/TPS" if projection_ready else ""
                lines.append(f"  - {kec:<20}: Beban sekarang {beban_t:.1f}/TPS{detail} | Tambahan ~{extra_tps} TPS")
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
                fig = self.fig_comp_growth if self.comp_chart_stack.currentIndex() == 0 else self.fig_comp
                fig.savefig(fn, dpi=250, bbox_inches='tight')
                QMessageBox.information(self, "Sukses", f"Grafik komparasi berhasil disimpan ke:\n{fn}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Gagal menyimpan gambar:\n{e}")

    def export_volatility_chart_png(self):
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Grafik Volatilitas PNG",
                                            f"Grafik_Volatilitas_PDPB_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png",
                                            "Portable Network Graphics (*.png)")
        if fn:
            try:
                fig = self.fig_vol_rank if self.vol_chart_stack.currentIndex() == 0 else self.fig_vol
                fig.savefig(fn, dpi=250, bbox_inches='tight')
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
    def _render_data_quality_alerts(self):
        if not hasattr(self, 'table_quality'):
            return

        alerts = []
        active_data = self.extracted_data.get('aktif', {})
        for kec, data in self.summary_stats.get('per_kec', {}).items():
            diff = data.get('diff', 0)
            if diff:
                alerts.append(("Periksa", kec, "Rekonsiliasi",
                               f"Form A {data.get('hasil_form_a', 0):,}; KPU {data.get('total_kpu', 0):,}; selisih {diff:+,}."))

            tms_row = data.get('tms_list', [])
            tms_categories = sum(tms_row[:8])
            reported_tms = tms_row[8] if len(tms_row) > 8 else 0
            if tms_categories != reported_tms:
                alerts.append(("Periksa", kec, "Total TMS",
                               f"Kategori {tms_categories:,}; total pada berkas {reported_tms:,}."))

            active = active_data.get(kec)
            if isinstance(active, dict):
                total = active.get('total', 0)
                gender_total = active.get('lk', 0) + active.get('pr', 0)
                if gender_total != total:
                    alerts.append(("Periksa", kec, "Rincian jenis kelamin",
                                   f"Laki-laki + perempuan {gender_total:,}; total aktif {total:,}."))
                if total > 0 and active.get('tps', 0) <= 0:
                    alerts.append(("Kosong", kec, "Jumlah TPS", "Pemilih aktif tercatat, jumlah TPS kosong atau nol."))

        self.lbl_quality_summary.setText(f"{len(alerts)} temuan" if alerts else "Tidak ada temuan")
        self.lbl_quality_summary.setStyleSheet(
            f"font-weight: 700; color: {'#FBBF24' if self.is_dark_mode else '#B45309'};" if alerts
            else f"font-weight: 700; color: {'#34D399' if self.is_dark_mode else '#15803D'};"
        )
        rows = alerts or [("OK", "—", "Pemeriksaan dasar", "Tidak ditemukan anomali pada data yang dimuat.")]
        self.table_quality.setRowCount(len(rows))
        for ri, row in enumerate(rows):
            for ci, value in enumerate(row):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if ci == 0:
                    item.setTextAlignment(Qt.AlignCenter)
                    status_color = ("#34D399" if self.is_dark_mode else "#15803D") if value == "OK" else (
                        ("#FBBF24" if self.is_dark_mode else "#B45309") if value == "Kosong" else
                        ("#F87171" if self.is_dark_mode else "#B91C1C"))
                    item.setForeground(QColor(status_color))
                self.table_quality.setItem(ri, ci, item)
        self.table_quality.resizeRowsToContents()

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
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Grafik Ikhtisar", "Grafik_Ikhtisar_PDPB.png", "PNG (*.png)")
        if fn:
            try:
                face = '#201844' if self.is_dark_mode else '#FFFFFF'
                self.fig_dashboard.savefig(fn, dpi=250, bbox_inches='tight', facecolor=face)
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
                def __init__(self): self.text = ""
                def config(self, *a, **kw): self.text = kw.get("text", self.text)
            proxy.status_lbl = _Lbl()

            orig_ask = core.filedialog.asksaveasfilename
            orig_info = core.messagebox.showinfo
            orig_error = core.messagebox.showerror
            core.filedialog.asksaveasfilename = lambda **kw: fn
            core.messagebox.showinfo = lambda *a, **kw: None
            core.messagebox.showerror = lambda *a, **kw: None
            try:
                proxy.export_to_excel()
            finally:
                core.filedialog.asksaveasfilename = orig_ask
                core.messagebox.showinfo = orig_info
                core.messagebox.showerror = orig_error

            exported_path = fn if proxy.status_lbl.text.startswith("Berhasil menyimpan file Excel lengkap:") else None

            if not exported_path:
                QMessageBox.critical(self, "Error", proxy.status_lbl.text or "Ekspor Excel gagal.")
                return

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
    configure_matplotlib_theme(dark_mode=False)
    app.setStyleSheet(LIGHT_APPLE_QSS)

    window = MainWindowPDPB()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
