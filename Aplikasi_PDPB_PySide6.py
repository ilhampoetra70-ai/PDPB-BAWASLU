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
import tempfile
import json
import logging
from datetime import datetime

# PySide6
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont, QIcon, QColor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QStackedWidget, QLabel, QPushButton, QComboBox, QLineEdit, QTextEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame, QScrollArea,
    QFileDialog, QMessageBox, QGraphicsDropShadowEffect,
    QDialog, QSizePolicy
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

    def __init__(self, title, value="—", subtitle="", icon_char="●",
                 badge_bg="#3B0764", badge_fg="#E879F9", trend_text="", parent=None):
        super().__init__(parent)
        self.setObjectName("kpiCard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.badge_bg = badge_bg
        self.badge_fg = badge_fg

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)

        # Row 1: Circular Icon Badge (left) + Trend Pill (right)
        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        top_row.setContentsMargins(0, 0, 0, 0)

        self.lbl_icon = QLabel(icon_char)
        self.lbl_icon.setObjectName("kpiIconBadge")
        self.lbl_icon.setFixedSize(28, 28)
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self.lbl_icon.setStyleSheet(f"background-color: {badge_bg}; color: {badge_fg};")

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
        self.nav_buttons       = []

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

        # Nav Buttons
        nav_items = [
            ("❖  Dashboard",       0),
            ("⊞  Form A.DPB3",     1),
            ("✕  Pemilih TMS",     2),
            ("⇄  Baru & Ubah",     3),
            ("♿  Disabilitas",     4),
            ("✎  Saran Perbaikan", 5),
            ("📄  Laporan Eksekutif", 6),
        ]

        self.nav_buttons = []
        for label, idx in nav_items:
            btn = QPushButton(label)
            btn.setProperty("class", "navBtn")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked=False, i=idx: self._switch_nav_page(i))
            lay.addWidget(btn)
            self.nav_buttons.append(btn)

        if self.nav_buttons:
            self.nav_buttons[0].setChecked(True)

        lay.addStretch()

        # Tools Section
        btn_baseline = QPushButton("⚙️  Pemilih Awal (TW2)")
        btn_baseline.clicked.connect(self.open_baseline_dialog)
        lay.addWidget(btn_baseline)

        btn_snap = QPushButton("💾  Simpan Snapshot (.pdpb)")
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

    def _switch_nav_page(self, index):
        self.stacked_pages.setCurrentIndex(index)
        for i, b in enumerate(self.nav_buttons):
            b.setChecked(i == index)

        nav_names = [
            "Dashboard / Overview", "Form A.DPB3 / Rekapitulasi",
            "Pemilih TMS / Rincian 9 Kategori", "Pemilih Baru & Ubah / Mutasi Masuk",
            "Ragam Disabilitas / 6 Kategori", "Saran Perbaikan / Rekomendasi",
            "Laporan Analisis Eksekutif / Dokumen Resmi"
        ]
        self.lbl_breadcrumb_current.setText(nav_names[index])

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

        btn_browse = QPushButton("📁 Pilih Berkas...")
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
        self.btn_theme = QPushButton("☀️ Light Mode")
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
            self.btn_theme.setText("☀️ Light Mode")
            configure_matplotlib_theme(dark_mode=True)
        else:
            app.setStyleSheet(LIGHT_APPLE_QSS)
            self.btn_theme.setText("🌙 Dark Mode")
            configure_matplotlib_theme(dark_mode=False)

        # Re-render charts & tables to apply colors
        self._render_dashboard_charts()

    # ──────────────────────────────────────────────────────────────────────────
    # 3. KPI CARDS ROW BUILDER
    # ──────────────────────────────────────────────────────────────────────────
    def _build_kpi_area(self):
        area = QWidget()
        area.setFixedHeight(140)
        lay = QHBoxLayout(area)
        lay.setContentsMargins(18, 8, 18, 10)
        lay.setSpacing(12)

        # 6 Cards styled with circular avatar icon badges
        self.kpi_aktif = ModernKPICardQt("Total Pemilih Aktif", "—", "Lk: — | Pr: — (— TPS)", "👥", "#3B0764", "#C084FC", "Aktif")
        self.kpi_baru  = ModernKPICardQt("Pemilih Baru",        "—", "Mutasi Masuk Periode Ini",  "📥", "#064E3B", "#34D399", "↑ Baru")
        self.kpi_tms   = ModernKPICardQt("Pemilih TMS",         "—", "Meninggal / Pindah / Ganda", "📤", "#831843", "#F472B6", "↓ TMS")
        self.kpi_ubah  = ModernKPICardQt("Ubah Elemen Data",    "—", "Pemutakhiran Administrasi",  "✏️", "#78350F", "#FBBF24", "Dinamika")
        self.kpi_audit = ModernKPICardQt("Rekonsiliasi BA–KPU", "—", "BA: — vs Sidalih: —",      "⚖️", "#1E3A8A", "#60A5FA", "100% Klop")
        self.kpi_dis   = ModernKPICardQt("Pemilih Disabilitas", "—", "Prevalensi Inklusi: —",     "♿", "#312E81", "#818CF8", "Inklusi")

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
            "1. Audit Selisih & Mutasi Pemilih",
            "2. Distribusi Disabilitas & Kepadatan TPS",
            "3. Pemutakhiran Data & Demografi Gender",
            "4. Tren Pertumbuhan & Proyeksi Prediktif OLS",
            "5. Peringkat Volatilitas & Matriks 4-Kuadran",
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

        # Matplotlib Qt Canvas
        self.fig, self.axes = plt.subplots(2, 2, figsize=(12, 6.5))
        self.canvas_dash = FigureCanvas(self.fig)
        self.canvas_dash.setStyleSheet("border-radius: 12px;")
        lay.addWidget(self.canvas_dash, 1)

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

        btn_excel = QPushButton("📊 Ekspor Lengkap ke Excel")
        btn_excel.setObjectName("btnSuccess")
        btn_excel.setFixedHeight(32)
        btn_excel.clicked.connect(self.export_excel_action)
        bl.addWidget(btn_excel)
        lay.addWidget(bar)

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
        lay.addWidget(self.table_forma, 1)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 2: PEMILIH TMS
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_tms(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)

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
        lay.addWidget(self.table_tms)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 3: BARU & UBAH DATA
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_baru_ubah(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)

        self.table_baru = QTableWidget()
        self.table_baru.setColumnCount(8)
        self.table_baru.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Baru Lk", "Baru Pr", "Total Baru", "Ubah Lk", "Ubah Pr", "Total Ubah"
        ])
        self.table_baru.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_baru.setAlternatingRowColors(True)
        self.table_baru.verticalHeader().setVisible(False)
        self.table_baru.setShowGrid(True)
        lay.addWidget(self.table_baru)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 4: RAGAM DISABILITAS
    # ──────────────────────────────────────────────────────────────────────────
    def _setup_page_disabilitas(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)

        self.table_dis = QTableWidget()
        self.table_dis.setColumnCount(9)
        self.table_dis.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Fisik", "Intelektual", "Mental", "Wicara", "Rungu", "Netra", "Total Disabilitas"
        ])
        self.table_dis.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_dis.setAlternatingRowColors(True)
        self.table_dis.verticalHeader().setVisible(False)
        self.table_dis.setShowGrid(True)
        lay.addWidget(self.table_dis)

        self.stacked_pages.addWidget(w)

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 5: SARAN PERBAIKAN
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
                self._load_snapshot_file(fn)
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

    def _load_snapshot_file(self, fn):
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
            QMessageBox.information(self, "Snapshot Berhasil Dimuat",
                f"Snapshot berhasil dimuat:\n{os.path.basename(fn)}\nTotal: {len(self.extracted_data.get('aktif', {}))} Kecamatan.")
        except Exception as e:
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
        self._render_dashboard_charts()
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

    # ──────────────────────────────────────────────────────────────────────────
    # DASHBOARD CHARTS RENDERING (THEME AWARE)
    # ──────────────────────────────────────────────────────────────────────────
    def _render_dashboard_charts(self):
        if not self.summary_stats.get('per_kec'):
            return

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

        view_idx = self.combo_view.currentIndex()
        selected_kec = self.combo_slicer.currentText()
        if "Semua Kecamatan" in selected_kec or "SEMUA KECAMATAN" in selected_kec:
            selected_kec = None

        try:
            if view_idx == 0:
                proxy.draw_view_audit_mutasi()
                st = self.summary_stats
                if all(st['per_kec'][k]['diff'] == 0 for k in st.get('kec_names', [])):
                    self.axes[0, 0].set_ylim(-1, 1)
                    self.axes[0, 0].set_yticks([-1, 0, 1])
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

            # Center circle in donut charts
            for item in list(ax.artists) + list(ax.patches):
                if isinstance(item, plt.Circle):
                    item.set_facecolor(bg_card)
                    item.set_edgecolor(border_col)

            # Chart texts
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

            # Legend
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
            face = '#201844' if self.is_dark_mode else '#FFFFFF'
            self.fig.savefig(fn, dpi=300, bbox_inches='tight', facecolor=face)
            QMessageBox.information(self, "Sukses", f"Gambar dashboard berhasil disimpan:\n{fn}")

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
