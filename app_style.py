# Tema dan komponen dasar aplikasi desktop PDPB.
import os
import logging
from pathlib import Path
import matplotlib.pyplot as plt
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QFont, QPixmap
from PySide6.QtWidgets import (QApplication, QFrame, QLabel, QHBoxLayout, QVBoxLayout,
                               QTableWidget, QTableView, QHeaderView, QSizePolicy, QMenu)
try:
    import qtawesome as qta
    HAS_QTAWESOME = True
except ImportError:
    HAS_QTAWESOME = False


THEME_TOKENS = {
    'dark': {
        'window_bg': '#0B1120',
        'panel_bg': '#0F172A',
        'card_bg': '#131C31',
        'alt_bg': '#0F172A',
        'fg': '#F8FAFC',
        'muted': '#94A3B8',
        'grid': '#1E293B',
        'border': '#233252',
        'blue': '#3B82F6',
        'green': '#10B981',
        'red': '#F43F5E',
        'orange': '#F59E0B',
        'purple': '#8B5CF6',
        'cyan': '#06B6D4',
    },
    'light': {
        'window_bg': '#F8FAFC',
        'panel_bg': '#FFFFFF',
        'card_bg': '#FFFFFF',
        'alt_bg': '#F8FAFC',
        'fg': '#0F2C59',
        'muted': '#475569',
        'grid': '#E2E8F0',
        'border': '#CBD5E1',
        'blue': '#2563EB',
        'green': '#059669',
        'red': '#DC2626',
        'orange': '#D97706',
        'purple': '#7C3AED',
        'cyan': '#0284C7',
    }
}


def get_theme_tokens(dark_mode=False):
    return THEME_TOKENS['dark' if dark_mode else 'light']


class ReadableTable(QTableWidget):
    """Nomor dan kecamatan tetap terlihat ketika kolom angka digeser, dilengkapi filter & menu salin."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.frozen = QTableView(self)
        self.frozen.setModel(self.model())
        self.frozen.setSelectionModel(self.selectionModel())
        self.frozen.setFocusPolicy(Qt.NoFocus)
        self.frozen.verticalHeader().hide()
        self.frozen.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.frozen.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.frozen.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.frozen.setAlternatingRowColors(True)
        self.frozen.setEditTriggers(QTableView.NoEditTriggers)
        self.frozen.clicked.connect(lambda index: self.cellClicked.emit(index.row(), index.column()))
        self.frozen.doubleClicked.connect(lambda index: self.cellDoubleClicked.emit(index.row(), index.column()))
        self.horizontalHeader().sectionResized.connect(self._sync_frozen)
        self.verticalHeader().sectionResized.connect(self._sync_frozen)
        self.verticalScrollBar().valueChanged.connect(self.frozen.verticalScrollBar().setValue)
        self.frozen.verticalScrollBar().valueChanged.connect(self.verticalScrollBar().setValue)
        self.setHorizontalScrollMode(QTableWidget.ScrollPerPixel)
        self.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
        self.frozen.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self.frozen.setContextMenuPolicy(Qt.CustomContextMenu)
        self.frozen.customContextMenuRequested.connect(self._show_context_menu)

    def _show_context_menu(self, pos):
        if self.rowCount() == 0:
            return
        menu = QMenu(self)
        act_cell = menu.addAction('Salin Sel')
        act_row = menu.addAction('Salin Baris Ini')
        act_all = menu.addAction('Salin Seluruh Tabel (TSV)')
        chosen = menu.exec(self.sender().viewport().mapToGlobal(pos) if hasattr(self.sender(), 'viewport') else self.mapToGlobal(pos))
        if not chosen:
            return
        row = self.currentRow()
        col = self.currentColumn()
        if chosen == act_cell and row >= 0 and col >= 0 and self.item(row, col):
            QApplication.clipboard().setText(self.item(row, col).text())
        elif chosen == act_row and row >= 0:
            vals = [self.item(row, c).text() if self.item(row, c) else '' for c in range(self.columnCount())]
            QApplication.clipboard().setText('\t'.join(vals))
        elif chosen == act_all:
            lines = ['\t'.join(self.horizontalHeaderItem(c).text() if self.horizontalHeaderItem(c) else '' for c in range(self.columnCount()))]
            for r in range(self.rowCount()):
                if not self.isRowHidden(r):
                    lines.append('\t'.join(self.item(r, c).text() if self.item(r, c) else '' for c in range(self.columnCount())))
            QApplication.clipboard().setText('\n'.join(lines))

    def setRowHidden(self, row, hide):
        super().setRowHidden(row, hide)
        if hasattr(self, 'frozen'):
            self.frozen.setRowHidden(row, hide)

    def filter_rows(self, query=''):
        q = (query or '').strip().upper()
        for row in range(self.rowCount()):
            if not q:
                hidden = False
            else:
                row_text = ' '.join(self.item(row, c).text().upper() for c in range(self.columnCount()) if self.item(row, c))
                hidden = q not in row_text
            self.setRowHidden(row, hidden)
            if hasattr(self, 'frozen'):
                self.frozen.setRowHidden(row, hidden)
        self._sync_frozen()

    def setColumnCount(self, count):
        super().setColumnCount(count)
        self._sync_frozen()

    def _sync_frozen(self, *args):
        if not hasattr(self, 'frozen'):
            return
        for column in range(self.columnCount()):
            self.frozen.setColumnHidden(column, column >= 2)
            if column < 2:
                self.frozen.setColumnWidth(column, self.columnWidth(column))
        for row in range(self.rowCount()):
            self.frozen.setRowHeight(row, self.rowHeight(row))
            self.frozen.setRowHidden(row, self.isRowHidden(row))
        width = sum(self.columnWidth(i) for i in range(min(2, self.columnCount())))
        self.frozen.setGeometry(self.frameWidth(), self.frameWidth(), width,
                               self.viewport().height() + self.horizontalHeader().height())
        self.frozen.setVisible(bool(self.rowCount()))
        self.frozen.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._sync_frozen()

    def fit_readable_columns(self, name_column=1):
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.resizeColumnsToContents()
        if name_column != 0:
            self.setColumnWidth(0, 44)
        if self.columnCount() > 1:
            self.setColumnWidth(name_column, max(190, self.columnWidth(name_column)))
        self.verticalHeader().setDefaultSectionSize(36)
        self._sync_frozen()

_QTA_ICON_CACHE = {}
_FONTS_REGISTERED = False
_MPL_FONT_REGISTERED = False


def get_qta_icon(name, color=None):
    """Mengambil QIcon vektor tajam via QtAwesome dengan cache proses dan fallback aman."""
    key = (name, color)
    cached = _QTA_ICON_CACHE.get(key)
    if cached is not None:
        return cached
    if HAS_QTAWESOME:
        try:
            icon = qta.icon(name, color=color) if color else qta.icon(name)
            if not icon.isNull():
                _QTA_ICON_CACHE[key] = icon
            return icon
        except Exception:
            pass
    return QIcon()


def load_app_icon():
    """Mengembalikan QIcon resmi Bawaslu untuk jendela, dialog, dan taskbar Windows."""
    base = Path(__file__).resolve().parent
    for candidate in (
        base / 'report_assets' / 'app_icon.png',
        base / 'packaging' / 'app.ico',
    ):
        if candidate.is_file():
            icon = QIcon(str(candidate))
            if not icon.isNull():
                return icon
    return QIcon()


def load_bawaslu_emblem_pixmap(size=24):
    """Mengembalikan QPixmap emblem Bawaslu polos untuk kop/sidebar."""
    base = Path(__file__).resolve().parent
    candidate = base / 'report_assets' / 'logo-bawaslu-emblem.png'
    if candidate.is_file():
        pix = QPixmap(str(candidate))
        if not pix.isNull():
            return pix.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return QPixmap()


def _qss_asset_url(path_obj):
    return path_obj.as_posix().replace('"', '%22')


_ASSETS_DIR = Path(__file__).resolve().parent / 'report_assets'
_CHEVRON_DARK = _qss_asset_url(_ASSETS_DIR / 'chevron-down-dark.png')
_CHEVRON_LIGHT = _qss_asset_url(_ASSETS_DIR / 'chevron-down-light.png')
_CHEVRON_UP_DARK = _qss_asset_url(_ASSETS_DIR / 'chevron-up-dark.png')
_CHEVRON_UP_LIGHT = _qss_asset_url(_ASSETS_DIR / 'chevron-up-light.png')


def setup_application_fonts():
    """Mendaftarkan font modern Roboto & Inter ke database font Qt (sekali per proses)."""
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    fonts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
    loaded_any = False
    if os.path.exists(fonts_dir):
        for fn in ['Roboto-Variable.ttf', 'Inter-Variable.ttf']:
            fp = os.path.join(fonts_dir, fn)
            if os.path.exists(fp):
                try:
                    from PySide6.QtGui import QFontDatabase
                    QFontDatabase.addApplicationFont(fp)
                    loaded_any = True
                except Exception:
                    pass
    if loaded_any or not os.path.exists(fonts_dir):
        _FONTS_REGISTERED = True


def configure_matplotlib_theme(dark_mode=True):
    """Konfigurasi tema Matplotlib agar adaptif terhadap tema aktif (Dark / Light)."""
    global _MPL_FONT_REGISTERED
    logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)
    if not _MPL_FONT_REGISTERED:
        font_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'Roboto-Variable.ttf')
        if os.path.exists(font_path):
            try:
                import matplotlib.font_manager as fm
                fm.fontManager.addfont(font_path)
            except Exception:
                pass
        _MPL_FONT_REGISTERED = True

    tokens = get_theme_tokens(dark_mode)
    bg_card  = tokens['card_bg']
    fg_text  = tokens['fg']
    sub_text = tokens['muted']
    grid_col = tokens['grid']
    edge_col = tokens['border']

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


DARK_OBSIDIAN_QSS = """
/* === BASE SURFACES (EXECUTIVE DEEP SLATE & BAWASLU GOLD/BLUE) === */
QMainWindow {
    background-color: #0B1120;
    color: #F8FAFC;
}

QDialog {
    background-color: #0F172A;
    color: #F8FAFC;
}

QWidget {
    font-family: 'Roboto', 'Inter', -apple-system, 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
    color: #F8FAFC;
}

/* === SIDEBAR NAVIGATION (LEFT) === */
#sidebar {
    background-color: #0F172A;
    border-right: 1px solid #1E293B;
}

#brandTitle {
    color: #F8FAFC;
    font-size: 16px;
    font-weight: 800;
    letter-spacing: 0.5px;
}

#brandSubtitle {
    color: #F59E0B;
    font-size: 11px;
    font-weight: 600;
}

/* Navigation items */
QPushButton.navBtn {
    background-color: transparent;
    border: none;
    border-radius: 8px;
    padding: 8px 12px;
    text-align: left;
    color: #94A3B8;
    font-size: 13px;
    font-weight: 500;
    min-height: 20px;
}

QPushButton.navBtn:hover {
    background-color: #1E293B;
    color: #F8FAFC;
}

QPushButton.navBtn:checked, QPushButton.navBtn.navActive {
    background-color: #1D4ED8;
    color: #FFFFFF;
    font-weight: 700;
}

/* Sidebar profile card */
#sidebarProfile {
    background-color: #131C31;
    border: 1px solid #233252;
    border-radius: 10px;
    padding: 8px;
}

#profileAvatar {
    background-color: #1D4ED8;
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
    color: #94A3B8;
    font-size: 10px;
}

/* === TOP BAR (HEADER IN MAIN AREA) === */
#topBar {
    background-color: #0F172A;
    border-bottom: 1px solid #1E293B;
}

#breadcrumbText {
    color: #94A3B8;
    font-size: 12px;
    font-weight: 500;
}

#breadcrumbCurrent {
    color: #F8FAFC;
    font-size: 13px;
    font-weight: 700;
}

/* Theme toggle button */
#btnThemeToggle {
    background-color: #131C31;
    border: 1px solid #233252;
    border-radius: 8px;
    padding: 6px 14px;
    color: #FBBF24;
    font-weight: 700;
    font-size: 12px;
}

#btnThemeToggle:hover {
    background-color: #1E293B;
    border-color: #3B82F6;
}

/* === MAIN CONTENT AREA === */
#mainScrollArea {
    background-color: #0B1120;
    border: none;
}

#contentContainer {
    background-color: #0B1120;
}

/* === KPI METRIC CARDS === */
#kpiCard {
    background-color: #131C31;
    border: 1px solid #233252;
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
    color: #94A3B8;
}

#kpiCardValue {
    font-size: 24px;
    font-weight: 800;
    color: #F8FAFC;
}

#kpiCardSub {
    font-size: 11px;
    font-weight: 500;
    color: #94A3B8;
}

#kpiCardTrend {
    font-size: 11px;
    font-weight: 700;
    border-radius: 6px;
    padding: 2px 7px;
}

/* === DASHBOARD TOOLBAR & FILTER === */
#dashboardToolbar, #laporanToolbar {
    background-color: #131C31;
    border: 1px solid #233252;
    border-radius: 10px;
}

/* === BUTTONS (SOLID EXECUTIVE TACTILE) === */
QPushButton {
    background-color: #131C31;
    border: 1px solid #233252;
    border-radius: 7px;
    padding: 6px 14px;
    font-weight: 600;
    color: #F8FAFC;
    font-size: 12px;
    min-height: 24px;
}

QPushButton:hover {
    background-color: #1E293B;
    border-color: #3B82F6;
}

QPushButton:pressed {
    background-color: #0F172A;
}

QPushButton#btnPrimary {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
    font-weight: 700;
}

QPushButton#btnPrimary:hover {
    background-color: #3B82F6;
    border-color: #2563EB;
}

QPushButton:disabled, QPushButton#btnPrimary:disabled {
    background-color: #0F172A;
    color: #64748B;
    border-color: #1E293B;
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
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
    font-weight: 700;
}

QPushButton#btnExport:hover {
    background-color: #3B82F6;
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

QPushButton#btnUpdateAvailable {
    background-color: #065F46;
    color: #ECFDF5;
    border: 1px solid #10B981;
    border-radius: 8px;
    font-weight: 700;
    text-align: left;
    padding: 8px 12px;
}

QPushButton#btnUpdateAvailable:hover {
    background-color: #047857;
}

QProgressBar {
    background-color: #0F172A;
    border: 1px solid #233252;
    border-radius: 6px;
    text-align: center;
    color: #F8FAFC;
    min-height: 16px;
}

QProgressBar::chunk {
    background-color: #2563EB;
    border-radius: 5px;
}

#segmentedContainer {
    background-color: #0F172A;
    border: 1px solid #233252;
    border-radius: 8px;
    padding: 2px;
}

QPushButton[class="segmentedBtn"] {
    background-color: transparent;
    color: #94A3B8;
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
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 700;
}

/* === INPUT FIELDS & COMBOBOX === */
QLineEdit {
    background-color: #0F172A;
    border: 1px solid #233252;
    border-radius: 7px;
    padding: 6px 12px;
    min-height: 20px;
    color: #F8FAFC;
    selection-background-color: #2563EB;
    selection-color: #FFFFFF;
}

QLineEdit:focus {
    border: 1.5px solid #3B82F6;
}

QLineEdit[readOnly="true"] {
    background-color: #131C31;
    color: #CBD5E1;
}

QComboBox {
    background-color: #0F172A;
    border: 1px solid #233252;
    border-radius: 7px;
    padding: 5px 30px 5px 12px;
    color: #F8FAFC;
    min-height: 22px;
    font-weight: 500;
}

QComboBox:focus {
    border: 1.5px solid #3B82F6;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #1E293B;
    border-top-right-radius: 7px;
    border-bottom-right-radius: 7px;
}

QComboBox::down-arrow {
    image: url("__CHEVRON_DARK__");
    width: 12px;
    height: 12px;
}

QSpinBox {
    background-color: #0F172A;
    border: 1px solid #233252;
    border-radius: 7px;
    padding: 4px 10px;
    min-height: 22px;
    color: #F8FAFC;
    selection-background-color: #2563EB;
    selection-color: #FFFFFF;
}

QSpinBox:focus {
    border: 1.5px solid #3B82F6;
}

QSpinBox::up-button, QSpinBox::down-button {
    background-color: #131C31;
    border-left: 1px solid #233252;
    width: 18px;
}

QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background-color: #1E293B;
}

QSpinBox::up-arrow {
    image: url("__CHEVRON_UP_DARK__");
    width: 10px;
    height: 10px;
}

QSpinBox::down-arrow {
    image: url("__CHEVRON_DARK__");
    width: 10px;
    height: 10px;
}

QCheckBox {
    color: #E2E8F0;
    spacing: 8px;
    font-size: 12px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #475569;
    background-color: #0F172A;
}

QCheckBox::indicator:hover {
    border-color: #3B82F6;
}

QCheckBox::indicator:checked {
    background-color: #2563EB;
    border-color: #3B82F6;
}

QComboBox QAbstractItemView {
    background-color: #0F172A;
    border: 1px solid #233252;
    border-radius: 7px;
    selection-background-color: #1D4ED8;
    selection-color: #FFFFFF;
    padding: 4px;
    color: #F8FAFC;
}

/* === DATA TABLES (EXECUTIVE SLATE STYLE) === */
QTableWidget {
    background-color: #131C31;
    border: 1px solid #233252;
    border-radius: 10px;
    gridline-color: #1E293B;
    selection-background-color: #1E3A8A;
    selection-color: #FFFFFF;
    alternate-background-color: #0F172A;
    font-size: 12px;
    color: #F8FAFC;
}

QTableWidget::item {
    padding: 6px 10px;
    border: none;
}

QTableWidget::item:hover {
    background-color: rgba(59, 130, 246, 0.18);
    color: #FFFFFF;
}

QHeaderView::section {
    background-color: #0F172A;
    color: #F8FAFC;
    font-weight: 700;
    font-size: 11px;
    letter-spacing: 0.3px;
    padding: 8px 10px;
    border: none;
    border-bottom: 2px solid #233252;
    border-right: 1px solid #1E293B;
}

QTableWidget QTableCornerButton::section {
    background-color: #0F172A;
    border: none;
    border-bottom: 2px solid #233252;
}

/* === TEXT EDIT (SARAN & LAPORAN) === */
QTextEdit {
    background-color: #0F172A;
    border: 1px solid #233252;
    border-radius: 10px;
    padding: 12px;
    font-family: Consolas, 'Courier New', monospace;
    font-size: 12px;
    line-height: 1.5;
    color: #F8FAFC;
}

/* === SCROLLBARS === */
QScrollBar:vertical {
    border: none;
    background: #0F172A;
    width: 8px;
    margin: 2px 0px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #233252;
    border-radius: 4px;
    min-height: 25px;
}

QScrollBar::handle:vertical:hover {
    background: #3B82F6;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    border: none;
    background: #0F172A;
    height: 8px;
    margin: 0px 2px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal {
    background: #233252;
    border-radius: 4px;
    min-width: 25px;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* === TABS (INNER TAB WIDGET) === */
QTabWidget::pane {
    border: 1px solid #1E293B;
    background-color: #0F172A;
    border-radius: 8px;
    padding: 4px;
}

QTabBar::tab {
    background-color: #131C31;
    color: #94A3B8;
    padding: 8px 16px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
    font-size: 12px;
}

QTabBar::tab:selected {
    background-color: #2563EB;
    color: #FFFFFF;
}

QTabBar::tab:hover:!selected {
    background-color: #1E293B;
    color: #F8FAFC;
}

/* === STATUS BAR === */
QStatusBar {
    background-color: #0F172A;
    border-top: 1px solid #1E293B;
    color: #94A3B8;
    font-size: 12px;
    font-weight: 500;
    padding: 4px 16px;
}

/* === TOOLTIP === */
QToolTip {
    background-color: #0F172A;
    color: #F8FAFC;
    border: 1.5px solid #3B82F6;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 11px;
}
""".replace("__CHEVRON_DARK__", _CHEVRON_DARK).replace("__CHEVRON_UP_DARK__", _CHEVRON_UP_DARK)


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
    padding: 8px 12px;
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

QPushButton:disabled, QPushButton#btnPrimary:disabled {
    background-color: #F1F5F9;
    color: #64748B;
    border-color: #CBD5E1;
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

QPushButton#btnUpdateAvailable {
    background-color: #ECFDF5;
    color: #065F46;
    border: 1px solid #10B981;
    border-radius: 8px;
    font-weight: 700;
    text-align: left;
    padding: 8px 12px;
}

QPushButton#btnUpdateAvailable:hover {
    background-color: #D1FAE5;
}

QProgressBar {
    background-color: #F1F5F9;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    text-align: center;
    color: #0F172A;
    min-height: 16px;
}

QProgressBar::chunk {
    background-color: #2563EB;
    border-radius: 5px;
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
    min-height: 20px;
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
    padding: 5px 30px 5px 12px;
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
    border-top-right-radius: 7px;
    border-bottom-right-radius: 7px;
}

QComboBox::down-arrow {
    image: url("__CHEVRON_LIGHT__");
    width: 12px;
    height: 12px;
}

QSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 7px;
    padding: 4px 10px;
    min-height: 22px;
    color: #0F172A;
    selection-background-color: #0F2C59;
    selection-color: #FFFFFF;
}

QSpinBox:focus {
    border: 1.5px solid #2563EB;
}

QSpinBox::up-button, QSpinBox::down-button {
    background-color: #F8FAFC;
    border-left: 1px solid #E2E8F0;
    width: 18px;
}

QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background-color: #E2E8F0;
}

QSpinBox::up-arrow {
    image: url("__CHEVRON_UP_LIGHT__");
    width: 10px;
    height: 10px;
}

QSpinBox::down-arrow {
    image: url("__CHEVRON_LIGHT__");
    width: 10px;
    height: 10px;
}

QCheckBox {
    color: #0F172A;
    spacing: 8px;
    font-size: 12px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #94A3B8;
    background-color: #FFFFFF;
}

QCheckBox::indicator:hover {
    border-color: #2563EB;
}

QCheckBox::indicator:checked {
    background-color: #2563EB;
    border-color: #1D4ED8;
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

QScrollBar:horizontal {
    border: none;
    background: #F1F5F9;
    height: 8px;
    margin: 0px 2px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal {
    background: #CBD5E1;
    border-radius: 4px;
    min-width: 25px;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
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
""".replace("__CHEVRON_LIGHT__", _CHEVRON_LIGHT).replace("__CHEVRON_UP_LIGHT__", _CHEVRON_UP_LIGHT)


class ModernKPICardQt(QFrame):
    """Kartu metrik bergaya modern SaaS: ikon lingkaran, angka besar, tren persentase."""

    def __init__(self, title, value="—", subtitle="", icon_char="fa5s.chart-bar",
                 badge_bg="#3B0764", badge_fg="#E879F9", trend_text="", parent=None):
        super().__init__(parent)
        self.setObjectName("kpiCard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumHeight(92)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        self.badge_bg = badge_bg
        self.badge_fg = badge_fg
        self.icon_name = icon_char

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(4)

        # Row 1: Icon + full-width Title
        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        top_row.setContentsMargins(0, 0, 0, 0)

        self.lbl_icon = QLabel()
        self.lbl_icon.setObjectName("kpiIconBadge")
        self.lbl_icon.setFixedSize(28, 28)
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        self._render_icon()

        self.lbl_title = QLabel(title)
        self.lbl_title.setWordWrap(True)
        self.lbl_title.setObjectName("kpiCardTitle")

        top_row.addWidget(self.lbl_icon)
        top_row.addWidget(self.lbl_title, 1)
        lay.addLayout(top_row)

        # Row 2: Big Value Number + Trend / Category Pill
        val_row = QHBoxLayout()
        val_row.setSpacing(6)
        val_row.setContentsMargins(0, 0, 0, 0)

        self.lbl_value = QLabel(value)
        self.lbl_value.setObjectName("kpiCardValue")

        self.lbl_trend = QLabel(trend_text)
        self.lbl_trend.setObjectName("kpiCardTrend")
        self.lbl_trend.setVisible(bool(trend_text))

        val_row.addWidget(self.lbl_value, 1)
        val_row.addWidget(self.lbl_trend, 0, Qt.AlignVCenter)
        lay.addLayout(val_row)

        # Row 3: Supporting line
        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setObjectName("kpiCardSub")
        lay.addWidget(self.lbl_sub)
        if trend_text:
            self._update_trend_style(trend_text)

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
        trend_text = (trend_text or "").strip()
        self.lbl_trend.setText(trend_text)
        self.lbl_trend.setVisible(bool(trend_text))
        if not trend_text:
            return
        if "↑" in trend_text or "+" in trend_text or "100%" in trend_text or "Klop" in trend_text or "Aman" in trend_text:
            self.lbl_trend.setStyleSheet("background-color: rgba(16, 185, 129, 0.18); color: #10B981;")
        elif "↓" in trend_text or "-" in trend_text or "SELISIH" in trend_text or "Kritis" in trend_text:
            self.lbl_trend.setStyleSheet("background-color: rgba(239, 68, 68, 0.18); color: #EF4444;")
        else:
            self.lbl_trend.setStyleSheet("background-color: rgba(59, 130, 246, 0.18); color: #3B82F6;")

    def update_metrics(self, value, subtitle=None, trend_text=None):
        self.lbl_value.setText(str(value))
        if subtitle is not None:
            self.lbl_sub.setText(str(subtitle))
        if str(value) == "—" and trend_text is None:
            self._update_trend_style("")
        elif trend_text is not None:
            self._update_trend_style(trend_text)
