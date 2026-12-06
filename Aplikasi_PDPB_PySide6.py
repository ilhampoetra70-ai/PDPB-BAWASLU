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
import math
import tempfile
import json
import logging
import re
from pathlib import Path
from data_analysis import analyze, sections as analysis_sections, as_text as analysis_text, projection_scenarios
from datetime import datetime
from app_style import (setup_application_fonts, configure_matplotlib_theme, DARK_OBSIDIAN_QSS,
                       LIGHT_APPLE_QSS, get_qta_icon, ModernKPICardQt, get_theme_tokens,
                       load_app_icon)
from workspace_pages import WorkspacePages
from pdpb_summary import build_summary
from app_language import format_angka, plain_language, decimal_angka, signed_angka, DIVISION_NAME
from app_charts import draw_composition
from app_paths import portable_root, data_directory
from app_version import (APP_NAME, APP_VERSION, BUILD_CHANNEL, DEFAULT_UPDATE_REPO,
                         RELEASE_DATE, format_version_label)
from app_profile import default_profile, load_profile, save_profile
from app_updater import (cleanup_old_update_artifacts, consume_last_update_result,
                         detect_install_mode, load_update_config)
from setup_wizard import SetupWizardDialog
from update_dialog import UpdateCheckWorker, UpdateDialog

# PySide6
from PySide6.QtCore import Qt, QSize, QMargins, QTimer, QSettings, QRect
from PySide6.QtGui import (
    QFont, QIcon, QColor, QPainter, QBrush, QCursor, QFontMetrics, QShortcut, QKeySequence
)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QLabel, QPushButton, QComboBox, QLineEdit, QTextEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame, QScrollArea,
    QFileDialog, QMessageBox, QGraphicsDropShadowEffect,
    QDialog, QSizePolicy, QTabWidget, QToolTip, QSpinBox, QDialogButtonBox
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

# Matplotlib Qt Backend
import matplotlib
matplotlib.use('QtAgg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
import numpy as np

# Core Engine — parser, export, math
import Aplikasi_Rekap_PDPB_Bawaslu as core
from period_library import (PeriodLibrary, period_key, period_label, period_from_text,
                            fingerprint, previous_period, analysis_from_summary, default_library_path)
from period_workflow import PeriodWorkflow, BaselineEditorDialog


def _owner_profile(owner):
    """Kembalikan profil aktif owner meski method dipanggil via mock/SimpleNamespace."""
    if hasattr(owner, '_active_profile'):
        return owner._active_profile()
    return getattr(owner, 'app_profile', None) or default_profile()


# ==============================================================================
# JENDELA UTAMA APLIKASI (VERTICAL SIDEBAR + DUAL THEME)
# ==============================================================================
class MainWindowPDPB(PeriodWorkflow, WorkspacePages, QMainWindow):
    """Jendela Utama Dashboard Pengawasan & Studio Analisis PDPB Bawaslu Tojo Una-Una."""

    def __init__(self):
        super().__init__()
        setup_application_fonts()
        self.setWindowTitle(f"Rekap PDPB — Bawaslu Tojo Una-Una ({format_version_label()})")
        icon = load_app_icon()
        if not icon.isNull():
            self.setWindowIcon(icon)
            if QApplication.instance():
                QApplication.instance().setWindowIcon(icon)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1420, screen.width()-40), min(900, screen.height()-60))
        self.setMinimumSize(960, 580)

        # State data & themes
        self.preferences = (QSettings(str(data_directory()/'preferences.ini'), QSettings.IniFormat)
                            if portable_root() else QSettings('BawasluTojoUnaUna', 'RekapPDPB'))
        self.is_dark_mode = self.preferences.value('dark_mode', False, type=bool)
        self.text_size = max(12, min(18, self.preferences.value('text_size', 14, type=int)))
        self.current_file      = ""
        self.current_final_id  = None
        self.current_saved_draft = False
        self.snapshot_fingerprint = None
        self.preview_period    = ""
        self.parsed_metadata   = {}
        self.extracted_data    = {}
        self.pemilih_awal_dict = {kec: val for kec, val in core.DEFAULT_KECAMATAN}
        self.correction_history = []
        self.is_data_revised   = False
        self.summary_stats     = {}
        self.timeline_datasets = []
        self.analysis_result = None
        self.analysis_tables = []
        self.analysis_graphs = []
        self.analysis_view_stacks = []
        self.analysis_view_buttons = []
        try:
            self.period_library = PeriodLibrary()
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            self.period_library = self._recover_period_library(exc)
        has_existing = bool(self.period_library.records or self.period_library.finals)
        self.app_profile, self._needs_setup_wizard = load_profile(has_existing_data=has_existing)
        if not self.period_library.scope_id:
            self.period_library.scope_id = self.app_profile.scope_id
        if self.app_profile.scope_id == 'kab_tojo_una_una':
            self.pemilih_awal_dict = {kec: val for kec, val in core.DEFAULT_KECAMATAN}
        else:
            self.pemilih_awal_dict = {reg: 0 for reg in self.app_profile.expected_regions}
        self.current_time_start_idx = 0
        self.current_time_end_idx   = 0
        self.nav_buttons       = []

        # Native QtChart references
        self.chart_forma_bar = None
        self._latest_update_result = None
        self._bg_update_worker = None
        self.setAcceptDrops(True)
        self._init_ui()
        self._setup_shortcuts()
        self._apply_active_theme()
        self._apply_profile_to_ui()
        self.autoload_initial_file()
        QTimer.singleShot(250, self._maybe_run_setup_wizard)
        QTimer.singleShot(300, self._check_post_update_status)
        QTimer.singleShot(4000, self._maybe_auto_check_updates)

    def _setup_shortcuts(self):
        bindings = [
            ('Ctrl+O', self.browse_file),
            ('Ctrl+1', lambda: self._switch_nav_page(0)),
            ('Ctrl+2', lambda: self._switch_nav_page(1)),
            ('Ctrl+3', lambda: self._switch_nav_page(2)),
            ('Ctrl+4', lambda: self._switch_nav_page(5)),
            ('Ctrl+5', lambda: self._switch_nav_page(3)),
            ('Ctrl+6', lambda: self._switch_nav_page(4)),
            ('Ctrl+E', self.export_excel_action),
            ('Ctrl+P', lambda: self._switch_nav_page(4)),
            ('Ctrl+=', lambda: self.change_text_size(1)),
            ('Ctrl+-', lambda: self.change_text_size(-1)),
            ('Ctrl+F', self._focus_table_filter),
        ]
        self._shortcuts = []
        for seq, cb in bindings:
            sc = QShortcut(QKeySequence(seq), self)
            sc.activated.connect(cb)
            self._shortcuts.append(sc)

    def _open_period_archive_tab(self):
        self._switch_nav_page(1)
        if hasattr(self, 'period_archive_page'):
            idx = self.data_tabs.indexOf(self.period_archive_page)
            if idx >= 0:
                self.data_tabs.setCurrentIndex(idx)

    def _open_uji_petik_tab(self, tab_idx=0):
        self._switch_nav_page(5)
        if hasattr(self, 'uji_petik_page') and hasattr(self.uji_petik_page, 'tabs'):
            if 0 <= tab_idx < self.uji_petik_page.tabs.count():
                self.uji_petik_page.tabs.setCurrentIndex(tab_idx)

    def _focus_table_filter(self):
        self._switch_nav_page(1)
        if hasattr(self, 'period_archive_page') and self.data_tabs.currentWidget() is self.period_archive_page:
            self.data_tabs.setCurrentIndex(0)
        if hasattr(self, 'txt_table_filter'):
            self.txt_table_filter.setFocus()
            self.txt_table_filter.selectAll()

    def _filter_data_tables(self, text=''):
        query = (text or '').strip().lower()
        for name in ('table_forma', 'table_tms', 'table_baru', 'table_dis', 'table_gender'):
            tbl = getattr(self, name, None)
            if tbl and hasattr(tbl, 'filter_rows'):
                tbl.filter_rows(text)
        for name, col, keep_last in (('table_growth', 1, True), ('table_comp', 0, True), ('table_volatility', 1, True)):
            tbl = getattr(self, name, None)
            if tbl is None:
                continue
            last_idx = tbl.rowCount() - 1
            for r in range(tbl.rowCount()):
                if keep_last and r == last_idx:
                    tbl.setRowHidden(r, False)
                    continue
                item = tbl.item(r, col)
                hay = item.text().lower() if item else ''
                tbl.setRowHidden(r, bool(query) and query not in hay)
        if hasattr(self, 'uji_petik_page') and hasattr(self.uji_petik_page, 'filter_rows'):
            self.uji_petik_page.filter_rows(text)

    def _update_workflow_stepper(self):
        if not hasattr(self, 'lbl_workflow_stepper'):
            return
        has_data = bool(self.extracted_data)
        period = self.period_library.active if not self.preview_period else None
        has_base = bool(has_data and (self.preview_period or (period and period in self.period_library.baselines)))
        readiness = (self.analysis_result or {}).get('readiness') or {}
        r_status = readiness.get('status', '')
        is_final = bool(period and self.period_library.is_final(period))
        s1 = "✓ ① Sumber data siap" if has_data else "① Buka data"
        s2 = "✓ ② Pemilih awal siap" if has_base else "② Atur pemilih awal"
        if not has_data:
            s3 = "③ Pemeriksaan"
        elif r_status == 'Siap pleno':
            s3 = "✓ ③ Siap pleno"
        elif r_status:
            s3 = f"③ {r_status}"
        else:
            issues = (self.analysis_result or {}).get('quality', [])
            incomplete = any(r.get('status') == 'Belum lengkap' for r in issues)
            s3 = "✓ ③ Pemeriksaan lengkap" if not incomplete else "③ Periksa data"
        s4 = "✓ ④ Sudah Final" if is_final else "④ Tetapkan final"
        s5 = "⑤ Laporan / Pleno"
        self.lbl_workflow_stepper.setText(f"{s1}   →   {s2}   →   {s3}   →   {s4}   →   {s5}")

    def show_sampling_plan_dialog(self):
        if hasattr(self, 'uji_petik_page'):
            self._switch_nav_page(5)
            self.uji_petik_page.tabs.setCurrentIndex(0)
            return
        if not self.summary_stats:
            QMessageBox.information(self, "Rencana Uji Petik", "Buka berkas data periode terlebih dahulu.")
            return
        from supervision_tools import SamplingPlanDialog
        SamplingPlanDialog(self).exec()

    def show_district_notes_dialog(self, initial_region=None):
        if not self.summary_stats:
            QMessageBox.information(self, "Catatan Tindak Lanjut", "Buka berkas data periode terlebih dahulu.")
            return
        from supervision_tools import DistrictNotesDialog
        dlg = DistrictNotesDialog(self, initial_region=initial_region if isinstance(initial_region, str) else None)
        if dlg.exec() == QDialog.Accepted and hasattr(self, 'uji_petik_page'):
            self.uji_petik_page._render_tps_and_notes()

    def _active_period_key(self):
        if getattr(self, 'preview_period', None):
            return 'preview'
        return self.period_library.active or 'preview'

    def _active_profile(self):
        return getattr(self, 'app_profile', None) or default_profile()

    def _apply_profile_to_ui(self):
        prof = self._active_profile()
        self.setWindowTitle(f"Rekap PDPB — {prof.institution_short} ({format_version_label()})")
        if hasattr(self, 'lbl_brand_sub'):
            self.lbl_brand_sub.setText(prof.institution_short)
        u_lbl = prof.sub_unit_label
        for tbl_attr, col in (
            ('table_forma', 1), ('table_tms', 1), ('table_baru', 1),
            ('table_dis', 1), ('table_gender', 1), ('table_growth', 1),
            ('table_volatility', 1), ('table_quality', 1), ('table_comp', 0),
        ):
            tbl = getattr(self, tbl_attr, None)
            if tbl is not None:
                hdr_item = tbl.horizontalHeaderItem(col)
                if hdr_item is not None:
                    hdr_item.setText(u_lbl)
        if hasattr(self, 'report_workspace') and hasattr(self.report_workspace, 'refresh_profile_labels'):
            self.report_workspace.refresh_profile_labels()
        if hasattr(self, 'uji_petik_page') and hasattr(self.uji_petik_page, 'refresh_profile_labels'):
            self.uji_petik_page.refresh_profile_labels()
        self._update_sidebar_width()

    def _set_active_profile(self, prof):
        save_profile(prof)
        self.app_profile = prof
        self._needs_setup_wizard = False
        if hasattr(self, 'period_library') and self.period_library is not None:
            self.period_library.scope_id = prof.scope_id
            try:
                self.period_library.save()
            except Exception:
                pass
        if not self.extracted_data:
            if prof.scope_id == 'kab_tojo_una_una':
                self.pemilih_awal_dict = {kec: val for kec, val in core.DEFAULT_KECAMATAN}
            else:
                self.pemilih_awal_dict = {reg: 0 for reg in prof.expected_regions}
        self._apply_profile_to_ui()
        if self.extracted_data:
            self._recalculate_and_refresh()
        if hasattr(self, 'report_workspace'):
            self.report_workspace.invalidate()

    def _maybe_run_setup_wizard(self):
        if not getattr(self, '_needs_setup_wizard', False):
            return
        if os.environ.get('PDPB_DISABLE_SETUP_WIZARD') == '1':
            return
        if os.environ.get('QT_QPA_PLATFORM', '').lower() == 'offscreen':
            return
        if '--self-test' in sys.argv:
            return
        dlg = SetupWizardDialog(
            self,
            current_profile=self._active_profile(),
            is_dark_mode=self.is_dark_mode,
            is_first_run=True,
        )
        if dlg.exec() == QDialog.Accepted:
            self._set_active_profile(dlg.selected_profile())

    def open_profile_settings(self):
        dlg = SetupWizardDialog(
            self,
            current_profile=self._active_profile(),
            is_dark_mode=self.is_dark_mode,
            is_first_run=False,
        )
        if dlg.exec() == QDialog.Accepted:
            prof = dlg.selected_profile()
            self._set_active_profile(prof)
            self.statusBar().showMessage(
                f"Pengaturan lembaga diperbarui: {prof.institution_short} ({len(prof.expected_regions)} {prof.sub_unit_plural}).",
                8000,
            )

    def show_revision_diff_dialog(self):
        from supervision_tools import RevisionDiffDialog
        RevisionDiffDialog(self).exec()

    def export_saran_letter_action(self):
        if not self._can_export():
            return
        from supervision_tools import build_saran_perbaikan_docx
        p_txt = self._period_filename_tag()
        fn, _ = QFileDialog.getSaveFileName(
            self, "Simpan Draf Surat Saran Perbaikan / Imbauan Bawaslu (.docx)",
            f"Surat_Saran_Perbaikan_PDPB_{p_txt}.docx",
            "Dokumen Word (*.docx)"
        )
        if not fn:
            return
        try:
            period = self._active_period_key()
            notes_map = self.period_library.district_notes.get(period, {})
            build_saran_perbaikan_docx(
                fn, self.summary_stats,
                self.analysis_result or self._calculate_analysis(),
                self.current_period_label(),
                self.combo_mode_tahapan.currentText(),
                district_notes=notes_map,
                profile=self._active_profile(),
            )
            reply = QMessageBox.question(
                self, "Surat Saran Tersimpan",
                f"Draf Surat Saran Perbaikan & Lampiran Uji Petik berhasil dibuat:\n{fn}\n\nBuka berkas sekarang?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                os.startfile(fn)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Membuat Surat Saran", str(exc))


    def change_text_size(self, delta):
        self.text_size = max(12, min(18, self.text_size + delta))
        self.preferences.setValue('text_size', self.text_size)
        self._set_theme_stylesheet()
        self._update_sidebar_width()
        for table in (self.table_forma, self.table_tms, self.table_baru, self.table_dis, self.table_gender, self.table_growth):
            table.fit_readable_columns()
        self._refresh_analysis_graphs()
        QTimer.singleShot(0, self._resize_analysis_rows)

    def _set_theme_stylesheet(self):
        stylesheet = DARK_OBSIDIAN_QSS if self.is_dark_mode else LIGHT_APPLE_QSS
        stylesheet = stylesheet.replace('QTableWidget', 'QTableView')
        stylesheet = re.sub(r'font-size:\s*(\d+)px',
                            lambda m: f'font-size: {round(int(m[1]) * self.text_size / 13)}px', stylesheet)
        stylesheet += '\nQPushButton:focus:!checked, QComboBox:focus, QLineEdit:focus, QSpinBox:focus { border: 2px solid #2563EB; }'
        QApplication.instance().setStyleSheet(stylesheet)

    def show_quick_help(self):
        mode_txt = 'Portable' if detect_install_mode() == 'portable' else 'Unpacked'
        QMessageBox.information(self, 'Panduan singkat',
            f'Rekap PDPB Bawaslu {format_version_label()} (Mode {mode_txt})\n\n'
            '1. Buka data Sidalih (Ctrl+O), lalu periksa tahun dan triwulannya.\n'
            '2. Di Data & Periode (Ctrl+2), lihat Rekap pemilih, TMS, Baru & perbaikan, Disabilitas, Proporsi gender, Pertumbuhan kecamatan, serta kelola Periode dan arsip di tab terakhir (filter cepat Ctrl+F).\n'
            '3. Di Pemeriksaan (Ctrl+3), tinjau selisih Form A, penyebab TMS, dan kepadatan TPS (acuan Pemilu 300 dan Pilkada 500 pemilih/TPS). Klik nama kecamatan untuk rinciannya.\n'
            '4. Di Uji Petik & Skrining (Ctrl+4), sesuaikan target sampel berstrata, cek kematian nol, dan catat tindak lanjut kecamatan.\n'
            '5. Di Perbandingan (Ctrl+5), bandingkan mutasi antartriwulan dan perkiraan.\n'
            '6. Di Laporan (Ctrl+6 / Ctrl+P), pilih desain, atur isi lewat Pilih Bagian (termasuk Preset Lembar Pleno 1 halaman), lalu Simpan PDF atau Cetak langsung ke printer.\n\n'
            'Pintasan lain: Ctrl+E untuk ekspor Excel, Ctrl+= / Ctrl+- atau tombol A+/A- untuk ukuran teks. '
            'Gunakan menu Pembaruan di bilah kiri untuk cek versi baru atau pasang ZIP pembaruan. '
            'Cadangkan seluruh periode sebelum pindah komputer.')

    def show_about_dialog(self):
        """Tampilkan dialog pop-up Tentang Aplikasi dengan narasi ringkas (ASD-STE100)."""
        tok = get_theme_tokens(self.is_dark_mode)
        mode_txt = 'Portable' if detect_install_mode() == 'portable' else 'Unpacked'
        prof = _owner_profile(self)
        profile_short = getattr(prof, 'institution_short', '') or 'Bawaslu'

        dlg = QDialog(self)
        dlg.setWindowTitle('Tentang Aplikasi')
        dlg.setWindowIcon(load_app_icon())
        dlg.setMinimumWidth(560)
        dlg.resize(600, 560)

        root_lay = QVBoxLayout(dlg)
        root_lay.setContentsMargins(18, 18, 18, 16)
        root_lay.setSpacing(12)

        # Header identitas aplikasi
        header_frame = QFrame(dlg)
        header_frame.setStyleSheet(
            f"QFrame {{ background: {tok['card_bg']}; border: 1px solid {tok['border']}; border-radius: 10px; }}"
        )
        hdr_lay = QHBoxLayout(header_frame)
        hdr_lay.setContentsMargins(16, 14, 16, 14)
        hdr_lay.setSpacing(14)

        icon_lbl = QLabel(header_frame)
        icon_lbl.setStyleSheet("border: none; background: transparent;")
        icon_pm = load_app_icon().pixmap(48, 48)
        if not icon_pm.isNull():
            icon_lbl.setPixmap(icon_pm)
        icon_lbl.setFixedSize(50, 50)
        icon_lbl.setAlignment(Qt.AlignCenter)
        hdr_lay.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        lbl_name = QLabel(APP_NAME, header_frame)
        lbl_name.setStyleSheet(
            f"border: none; background: transparent; color: {tok['fg']}; font-size: 16px; font-weight: 700;"
        )
        lbl_sub = QLabel('Aplikasi Pengawasan Pemutakhiran Data Pemilih Berkelanjutan', header_frame)
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet(
            f"border: none; background: transparent; color: {tok['muted']}; font-size: 12px;"
        )
        lbl_meta = QLabel(
            f"Versi {format_version_label()} · Rilis {RELEASE_DATE} · {BUILD_CHANNEL} · Mode {mode_txt}\n"
            f"Profil aktif: {profile_short}",
            header_frame,
        )
        lbl_meta.setWordWrap(True)
        lbl_meta.setStyleSheet(
            f"border: none; background: transparent; color: {tok['blue']}; font-size: 11.5px; font-weight: 600;"
        )
        title_col.addWidget(lbl_name)
        title_col.addWidget(lbl_sub)
        title_col.addWidget(lbl_meta)
        hdr_lay.addLayout(title_col, 1)
        root_lay.addWidget(header_frame)

        # Area konten scrollable (urutan: F -> B -> C)
        scroll = QScrollArea(dlg)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content_widget = QWidget()
        body_lay = QVBoxLayout(content_widget)
        body_lay.setContentsMargins(0, 0, 4, 0)
        body_lay.setSpacing(10)

        def _add_section(title, body_html):
            card = QFrame(content_widget)
            card.setStyleSheet(
                f"QFrame {{ background: {tok['card_bg']}; border: 1px solid {tok['border']}; border-radius: 10px; }}"
            )
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(14, 12, 14, 12)
            c_lay.setSpacing(6)
            h_lbl = QLabel(title, card)
            h_lbl.setStyleSheet(
                f"border: none; background: transparent; color: {tok['fg']}; font-size: 13px; font-weight: 700;"
            )
            b_lbl = QLabel(body_html, card)
            b_lbl.setWordWrap(True)
            b_lbl.setTextFormat(Qt.RichText)
            b_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            b_lbl.setStyleSheet(
                f"border: none; background: transparent; color: {tok['fg']}; font-size: 12px; line-height: 1.45;"
            )
            c_lay.addWidget(h_lbl)
            c_lay.addWidget(b_lbl)
            body_lay.addWidget(card)

        # Bagian F: Pengembang & Informasi Teknis
        _add_section(
            'Pengembang & Informasi Teknis',
            (
                f"<p style='margin:0 0 6px 0;'><b>Dikembangkan oleh:</b><br>"
                f"Muh. Ilham S., S.IP.<br>"
                f"Staf Divisi Hukum, Pencegahan, Partisipasi Masyarakat, dan Hubungan Masyarakat<br>"
                f"Bawaslu Kabupaten Tojo Una-Una, Tahun 2026</p>"
                f"<p style='margin:0 0 4px 0;'><b>Cakupan Pengguna:</b> Bawaslu Provinsi dan Kabupaten/Kota se-Sulawesi Tengah.</p>"
                f"<p style='margin:0 0 4px 0;'><b>Repositori Pembaruan:</b> <code>github.com/{DEFAULT_UPDATE_REPO}</code></p>"
                f"<p style='margin:0;'><b>Teknologi Utama:</b> Python, PySide6 (Qt), WeasyPrint, python-docx, openpyxl, Matplotlib.</p>"
            ),
        )

        # Bagian B: Tentang Aplikasi (ASD-STE100)
        _add_section(
            'Tentang Aplikasi',
            (
                "<p style='margin:0;'>Aplikasi ini mendukung pengawasan Pemutakhiran Data Pemilih Berkelanjutan (PDPB). "
                "Aplikasi ini membaca berkas rekap Sidalih dan mencocokkan jumlah pemilih secara otomatis. "
                "Anda dapat menganalisis perubahan antartriwulan, menyimpan arsip final, dan mencetak laporan resmi dari satu tempat.</p>"
            ),
        )

        # Bagian C: Fitur Utama (ASD-STE100)
        _add_section(
            'Fitur Utama',
            (
                "<ul style='margin:0; padding-left:18px;'>"
                "<li style='margin-bottom:4px;'><b>Multi-Wilayah Sulawesi Tengah:</b> Mendukung Bawaslu Provinsi Sulawesi Tengah (13 Kabupaten/Kota) dan 13 Bawaslu Kabupaten/Kota (176 Kecamatan). Tabel, narasi, dan Kop Surat menyesuaikan profil aktif.</li>"
                "<li style='margin-bottom:4px;'><b>Pemeriksaan Data Sidalih:</b> Memeriksa kelengkapan tabel, mencocokkan angka awal–TMS–baru, memetakan prioritas wilayah, dan menganalisis penyebab TMS serta layanan TPS dan disabilitas.</li>"
                "<li style='margin-bottom:4px;'><b>Uji Petik &amp; Skrining:</b> Menghitung target sampel berstrata, menyaring indikasi anomali, dan mencatat tindak lanjut pengawasan lapangan.</li>"
                "<li style='margin-bottom:4px;'><b>Perbandingan &amp; Arsip Final:</b> Membandingkan perubahan antartriwulan, menyimpan arsip final berversi, serta mencadangkan dan memulihkan data melalui berkas ZIP.</li>"
                "<li><b>Laporan Resmi:</b> Menampilkan pratinjau dan mengekspor PDF dalam 3 desain, dokumen Word (termasuk Surat Saran ber-Kop Surat dinamis), dan Excel Form A.DPB3.</li>"
                "</ul>"
            ),
        )

        body_lay.addStretch()
        scroll.setWidget(content_widget)
        root_lay.addWidget(scroll, 1)

        # Tombol tutup
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton('Tutup', dlg)
        btn_close.setDefault(True)
        btn_close.setMinimumWidth(96)
        btn_close.clicked.connect(dlg.accept)
        btn_row.addWidget(btn_close)
        root_lay.addLayout(btn_row)

        dlg.exec()

    def open_update_dialog(self):
        dialog = UpdateDialog(
            parent=self,
            preferences=self.preferences,
            is_dark_mode=self.is_dark_mode,
            initial_result=self._latest_update_result,
        )
        dialog.exec()
        if dialog.last_check_result is not None:
            self._on_bg_update_check(dialog.last_check_result)

    def _check_post_update_status(self):
        receipt = consume_last_update_result()
        if receipt is None or receipt.get('status') == 'success':
            cleanup_old_update_artifacts()
        if not receipt:
            return
        status = receipt.get('status')
        quiet = os.environ.get('QT_QPA_PLATFORM') == 'offscreen' or '--self-test' in sys.argv
        if status == 'success':
            from_v = receipt.get('from_version', '')
            to_v = receipt.get('to_version', APP_VERSION)
            msg = f"Aplikasi berhasil diperbarui dari v{from_v} ke v{to_v}."
            self.statusBar().showMessage(msg, 12000)
            if not quiet:
                QMessageBox.information(self, 'Pembaruan Berhasil', msg)
        elif status == 'failed':
            err = receipt.get('error', 'Terjadi kesalahan saat mengganti berkas.')
            log_path = receipt.get('log_path', '')
            msg = f"Pembaruan gagal dan telah dikembalikan ke versi sebelumnya.\n\nRincian: {err}"
            if log_path:
                msg += f"\nLog: {log_path}"
            self.statusBar().showMessage("Pembaruan gagal; versi sebelumnya dipulihkan.", 12000)
            if not quiet:
                QMessageBox.warning(self, 'Pembaruan Dibatalkan (Rollback)', msg)

    def _maybe_auto_check_updates(self):
        if (os.environ.get('QT_QPA_PLATFORM') == 'offscreen'
                or '--self-test' in sys.argv
                or os.environ.get('PDPB_DISABLE_AUTO_UPDATE_CHECK') == '1'):
            return
        cfg = load_update_config(preferences=self.preferences)
        if not cfg.auto_check:
            return
        if self._bg_update_worker and self._bg_update_worker.isRunning():
            return
        if not hasattr(self, '_detached_workers'):
            self._detached_workers = []
        worker = UpdateCheckWorker(
            cfg,
            current_version=APP_VERSION,
            mode=detect_install_mode(),
            parent=None,
        )
        self._bg_update_worker = worker
        self._detached_workers.append(worker)
        worker.finished_check.connect(self._on_bg_update_check)
        worker.finished.connect(worker.deleteLater)
        worker.finished.connect(lambda w=worker: self._detached_workers.remove(w) if w in self._detached_workers else None)
        worker.start()

    def _on_bg_update_check(self, result):
        self._latest_update_result = result
        if not hasattr(self, 'btn_update'):
            return
        if result and result.update_available and result.info:
            self.btn_update.setText(f"  Update {result.info.tag}")
            self.btn_update.setObjectName("btnUpdateAvailable")
            self.btn_update.style().unpolish(self.btn_update)
            self.btn_update.style().polish(self.btn_update)
            self.statusBar().showMessage(
                f"Pembaruan {result.info.tag} tersedia. Klik tombol Pembaruan di bilah kiri untuk memasang.",
                12000,
            )
        else:
            self.btn_update.setText(f"  Pembaruan · {format_version_label()}")
            self.btn_update.setObjectName("")
            self.btn_update.style().unpolish(self.btn_update)
            self.btn_update.style().polish(self.btn_update)
        self._update_sidebar_icons()
        self._update_sidebar_width()

    def _wire_region_details(self):
        tables = [(self.table_forma, 1), (self.table_tms, 1), (self.table_baru, 1),
                  (self.table_dis, 1), (self.table_gender, 1), (self.table_growth, 1),
                  (self.table_quality, 1), (self.table_comp, 0), (self.table_volatility, 1)]
        tables += [(table, 1 if index == 2 else 0) for index, (_, table) in enumerate(self.analysis_tables) if index != 5]
        if hasattr(self, 'uji_petik_page') and hasattr(self.uji_petik_page, 'table_tps_notes'):
            tables.append((self.uji_petik_page.table_tps_notes, 0))
        for table, column in tables:
            table.cellClicked.connect(lambda row, col, t=table, c=column:
                self.show_region_details(t.item(row, c).text()) if col == c and t.item(row, c) else None)

    def _style_region_links(self):
        tables = [(self.table_forma, 1), (self.table_tms, 1), (self.table_baru, 1),
                  (self.table_dis, 1), (self.table_gender, 1), (self.table_growth, 1),
                  (self.table_quality, 1), (self.table_comp, 0), (self.table_volatility, 1)]
        tables += [(table, 1 if index == 2 else 0) for index, (_, table) in enumerate(self.analysis_tables) if index != 5]
        if hasattr(self, 'uji_petik_page'):
            for name, col in (('table_sample', 1), ('table_demog', 1), ('table_tps_notes', 0)):
                tbl = getattr(self.uji_petik_page, name, None)
                if tbl is not None:
                    tables.append((tbl, col))
        regions = self.summary_stats.get('per_kec', {})
        for table, column in tables:
            for row in range(table.rowCount()):
                item = table.item(row, column)
                if item and item.text() in regions:
                    item.setForeground(QColor('#93C5FD' if self.is_dark_mode else '#1D4ED8'))
                    font = item.font()
                    font.setUnderline(True)
                    item.setFont(font)
                    item.setToolTip('Klik untuk melihat rincian angka dan langkah pemeriksaan ' + item.text().title())

    def show_region_details(self, name):
        row = self.summary_stats.get('per_kec', {}).get(name)
        if not row:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(name.title() + ' · ' + self.current_period_label())
        dialog.resize(680, 600)
        layout = QVBoxLayout(dialog)
        heading = QLabel(f"<b>{name.title()}</b><br>{self.current_period_label()}")
        layout.addWidget(heading)
        tabs = QTabWidget()
        groups = [('Ringkasan', [('Pemilih awal', row['c3']), ('Pemilih baru', row['total_baru']),
            ('Tidak memenuhi syarat', row['tms_sum']), ('Hasil hitung', row['hasil_form_a']),
            ('Pemilih di Sidalih', row['total_kpu']), ('Selisih', row['diff']), ('Perbaikan elemen data', row['total_ubah'])]),
            ('Alasan TMS', list(zip(['Meninggal', 'Ganda', 'Belum cukup umur', 'Pindah domisili', 'Warga negara asing', 'TNI', 'Polri', 'TPS tidak sesuai'], row['tms_list'][:8]))),
            ('Layanan', [('Jumlah TPS', row['tps'])] + list(zip(['Fisik', 'Intelektual', 'Mental', 'Wicara', 'Rungu', 'Netra'], row['dis_list'][:6])))]
        for title, values in groups:
            table = QTableWidget(len(values), 2)
            table.setHorizontalHeaderLabels(['Rincian', 'Jumlah'])
            table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
            table.verticalHeader().hide()
            for i, (label, value) in enumerate(values):
                for j, text in enumerate((label, f'{format_angka(value)}'.replace(',', '.'))):
                    item = QTableWidgetItem(text)
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    table.setItem(i, j, item)
            tabs.addTab(table, title)

        # Tab 4: Analisis Lanjutan, Uji Petik & Tindak Lanjut
        res = self.analysis_result or {}
        demog = next((r for r in (res.get('demographics') or {}).get('per_region', []) if r['region'] == name), {})
        tps_cap = next((r for r in (res.get('tps_capacity') or {}).get('rows', []) if r['region'] == name), {})
        tms_scr = next((r for r in (res.get('tms_screening') or {}).get('rows', []) if r['region'] == name), {})
        samp = next((r for r in (res.get('sampling_plan') or {}).get('rows', []) if r['region'] == name), {})
        period_key_cur = self._active_period_key()
        d_note = self.period_library.get_district_note(period_key_cur, name)
        adv_rows = [
            ('Rasio jenis kelamin (L per 100 P)', f"{decimal_angka(demog['sex_ratio'], 1)} ({demog.get('status', 'Wajar')})" if demog.get('sex_ratio') is not None else '—'),
            ('Rata-rata pemilih per TPS', f"{decimal_angka(tps_cap['average'], 1)} / TPS · {tps_cap.get('status', '')}" if tps_cap.get('average') is not None else '—'),
            ('Skrining pencatatan TMS', tms_scr.get('status', 'Rutin') + (f" (HHI: {decimal_angka(tms_scr.get('hhi', 0), 3)})" if tms_scr.get('hhi') is not None else '')),
            ('Kuota sampel uji petik lapangan', f"{samp.get('total_sample', 0)} sampel (Baru: {samp.get('sample_baru', 0)}, TMS: {samp.get('sample_tms', 0)}, Ubah: {samp.get('sample_ubah', 0)})"),
            ('Fokus uji petik', samp.get('focus', '—')),
            ('Status tindak lanjut pengawasan', d_note.get('status', 'Belum diperiksa')),
            ('Nomor BA / Catatan pengawasan', (d_note.get('ba_ref', '') + ' ' + d_note.get('note', '')).strip() or 'Belum ada catatan'),
        ]
        adv_table = QTableWidget(len(adv_rows), 2)
        adv_table.setHorizontalHeaderLabels(['Instrumen Analisis & Pengawasan', 'Hasil / Keterangan'])
        adv_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        adv_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        adv_table.verticalHeader().hide()
        for i, (label, val_txt) in enumerate(adv_rows):
            for j, text in enumerate((label, str(val_txt))):
                item = QTableWidgetItem(text)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                adv_table.setItem(i, j, item)
        tabs.addTab(adv_table, 'Analisis & Uji Petik')

        layout.addWidget(tabs, 1)
        priority = next((r for r in (self.analysis_result or {}).get('priorities', []) if r['region'] == name), None)
        if priority:
            notes = QLabel(priority['why'] + '\n\nLangkah pemeriksaan: ' + priority['action'])
            notes.setWordWrap(True)
            layout.addWidget(notes)
        btn_bar = QHBoxLayout()
        btn_edit_note = QPushButton('Catat Tindak Lanjut Kecamatan')
        btn_edit_note.clicked.connect(lambda: (dialog.accept(), self.show_district_notes_dialog(name)))
        btn_bar.addWidget(btn_edit_note)
        btn_bar.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(dialog.reject)
        btn_bar.addWidget(buttons)
        layout.addLayout(btn_bar)
        dialog.exec()

    def closeEvent(self, event):
        worker = getattr(self, '_bg_update_worker', None)
        if worker is not None:
            try:
                worker.finished_check.disconnect(self._on_bg_update_check)
            except Exception:
                pass
            if worker.isRunning():
                worker.wait(500)
                if worker.isRunning():
                    worker.setParent(None)
        self.report_workspace.cleanup()
        super().closeEvent(event)

    # ──────────────────────────────────────────────────────────────────────────
    # UI INITIALIZATION WITH VERTICAL SIDEBAR
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # 1. LEFT SIDEBAR BUILDER
    # ──────────────────────────────────────────────────────────────────────────

    def _update_sidebar_icons(self):
        curr_idx = self.stacked_pages.currentIndex()
        for idx, btn in enumerate(self.nav_buttons):
            if idx < len(self.nav_items_data):
                label, icon_name, stack_idx = self.nav_items_data[idx]
                is_active = (stack_idx == curr_idx)
                if self.is_dark_mode:
                    col = "#FFFFFF" if is_active else "#94A3B8"
                else:
                    col = "#1E40AF" if is_active else "#64748B"
                btn.setIcon(get_qta_icon(icon_name, col))
                btn.setIconSize(QSize(16, 16))
        if hasattr(self, 'btn_profile'):
            col = "#94A3B8" if self.is_dark_mode else "#64748B"
            self.btn_profile.setIcon(get_qta_icon("fa5s.building", col))
            self.btn_profile.setIconSize(QSize(16, 16))
        if hasattr(self, 'btn_update'):
            has_update = bool(self._latest_update_result and self._latest_update_result.update_available)
            if has_update:
                self.btn_update.setIcon(get_qta_icon("fa5s.arrow-circle-up", "#10B981"))
            else:
                col = "#94A3B8" if self.is_dark_mode else "#64748B"
                self.btn_update.setIcon(get_qta_icon("fa5s.sync-alt", col))
            self.btn_update.setIconSize(QSize(16, 16))
        if hasattr(self, 'btn_help'):
            col = "#94A3B8" if self.is_dark_mode else "#64748B"
            self.btn_help.setIcon(get_qta_icon("fa5s.question-circle", col))
            self.btn_help.setIconSize(QSize(16, 16))
        if hasattr(self, 'btn_about'):
            col = "#94A3B8" if self.is_dark_mode else "#64748B"
            self.btn_about.setIcon(get_qta_icon("fa5s.info-circle", col))
            self.btn_about.setIconSize(QSize(16, 16))

    def _update_sidebar_width(self):
        if not hasattr(self, 'sidebar'):
            return
        buttons = list(getattr(self, 'nav_buttons', []))
        for extra in ('btn_profile', 'btn_update', 'btn_help', 'btn_about'):
            if hasattr(self, extra):
                buttons.append(getattr(self, extra))
        widest = max((b.sizeHint().width() for b in buttons), default=180)
        self.sidebar.setFixedWidth(max(228, min(290, widest + 38)))

    def _switch_nav_page(self, index):
        if not 0 <= index < self.stacked_pages.count():
            return
        self.stacked_pages.setCurrentIndex(index)
        self.kpi_area.setVisible(index == 0)
        focused_btn = None
        for i, b in enumerate(self.nav_buttons):
            stack_idx = self.nav_items_data[i][2] if i < len(self.nav_items_data) else i
            matched = (stack_idx == index)
            b.setChecked(matched)
            if matched:
                focused_btn = b

        nav_names = {
            0: "Ringkasan",
            1: "Data & Periode",
            2: "Pemeriksaan",
            3: "Perbandingan",
            4: "Laporan",
            5: "Uji Petik & Skrining",
        }
        if index in nav_names:
            self.lbl_breadcrumb_current.setText(nav_names[index])
        self._update_sidebar_icons()
        if focused_btn is not None:
            focused_btn.setFocus(Qt.OtherFocusReason)
        if index == 2:
            QTimer.singleShot(0, self._resize_analysis_rows)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'analysis_tabs'):
            QTimer.singleShot(0, self._resize_analysis_rows)

    def _open_trend_detail(self):
        self._switch_nav_page(3)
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

        for group in self.analysis_view_buttons:
            for index, icon in enumerate(('fa5s.chart-bar', 'fa5s.table')):
                button = group.button(index)
                button.setIcon(get_qta_icon(icon, fg_act if button.isChecked() else fg_inact))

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

        if hasattr(self, 'stack_gender') and hasattr(self, 'btn_gender_view_tbl'):
            is_tbl = self.stack_gender.currentIndex() == 0
            self.btn_gender_view_tbl.setChecked(is_tbl)
            self.btn_gender_view_chart.setChecked(not is_tbl)
            self.btn_gender_view_tbl.setIcon(get_qta_icon("fa5s.table", fg_act if is_tbl else fg_inact))
            self.btn_gender_view_chart.setIcon(get_qta_icon("fa5s.venus-mars", fg_act if not is_tbl else fg_inact))

        if hasattr(self, 'stack_growth') and hasattr(self, 'btn_growth_view_tbl'):
            is_tbl = self.stack_growth.currentIndex() == 0
            self.btn_growth_view_tbl.setChecked(is_tbl)
            self.btn_growth_view_chart.setChecked(not is_tbl)
            self.btn_growth_view_tbl.setIcon(get_qta_icon("fa5s.table", fg_act if is_tbl else fg_inact))
            self.btn_growth_view_chart.setIcon(get_qta_icon("fa5s.chart-line", fg_act if not is_tbl else fg_inact))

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

    def _switch_gender_view(self, idx):
        if hasattr(self, 'stack_gender'):
            self.stack_gender.setCurrentIndex(idx)
            if hasattr(self, 'combo_gender_scope'):
                self.combo_gender_scope.setVisible(idx == 1)
            self._update_segmented_buttons()

    def _switch_growth_view(self, idx):
        if hasattr(self, 'stack_growth'):
            self.stack_growth.setCurrentIndex(idx)
            self._update_segmented_buttons()

    # ──────────────────────────────────────────────────────────────────────────
    # 2. TOP BAR BUILDER
    # ──────────────────────────────────────────────────────────────────────────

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
        self.preferences.setValue('dark_mode', self.is_dark_mode)
        self._apply_active_theme()

    def _apply_active_theme(self):
        app = QApplication.instance()
        if self.is_dark_mode:
            self._set_theme_stylesheet()
            self.btn_theme.setText("  Terang")
            self.btn_theme.setIcon(get_qta_icon("fa5s.sun", "#FBBF24"))
            configure_matplotlib_theme(dark_mode=True)
        else:
            self._set_theme_stylesheet()
            self.btn_theme.setText("  Gelap")
            self.btn_theme.setIcon(get_qta_icon("fa5s.moon", "#475569"))
            configure_matplotlib_theme(dark_mode=False)

        if hasattr(self, '_update_sidebar_icons'):
            self._update_sidebar_icons()
        if hasattr(self, '_update_sidebar_width'):
            self._update_sidebar_width()
        if hasattr(self, '_update_segmented_buttons'):
            self._update_segmented_buttons()

        # Re-render charts & tables to apply colors
        if hasattr(self, 'report_workspace') and hasattr(self.report_workspace, 'refresh_theme_icons'):
            self.report_workspace.refresh_theme_icons(self.is_dark_mode)
        self._render_dashboard_charts()
        self._render_forma_charts()
        self._render_tms_charts()
        self._render_baru_charts()
        self._render_disabilitas_charts()
        self._render_gender_charts()
        self._render_growth_charts()
        self._refresh_analysis_graphs()
        if hasattr(self, 'uji_petik_page'):
            self.uji_petik_page.refresh(self.summary_stats, self.analysis_result, self.is_dark_mode)
        if hasattr(self, 'ax_comp_trend'):
            self.run_comparison_analysis()
        if self.summary_stats:
            self._populate_tables()
            self._populate_gender_and_growth_tables()
            self._render_data_quality_alerts()
            self._style_region_links()

    # ──────────────────────────────────────────────────────────────────────────
    # 3. KPI CARDS ROW BUILDER
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 0: DASHBOARD VISUALISASI
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 1: RINGKASAN FORM A.DPB3
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 2: PEMILIH TMS
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 3: BARU & UBAH DATA
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 4: RAGAM DISABILITAS
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 5: KOMPARASI & TREN (MULTI-PERIODE TIMELINE REPOSITORY & PREDIKSI)
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 6: SARAN PERBAIKAN
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # PAGE 6: LAPORAN ANALISIS EKSEKUTIF
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # DRAG & DROP HANDLING
    # ──────────────────────────────────────────────────────────────────────────
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if any(u.toLocalFile().lower().endswith(('.mhtml', '.html', '.htm', '.pdpb', '.json')) for u in urls):
                event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            fn = url.toLocalFile()
            if fn.lower().endswith(('.mhtml', '.html', '.htm', '.pdpb', '.json')):
                if fn.lower().endswith(('.pdpb', '.json')):
                    self._load_snapshot_file(fn)
                else:
                    self._load_sidalih_file(fn)
                break

    # ──────────────────────────────────────────────────────────────────────────
    # FILE DATA LOADING
    # ──────────────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────────────
    # RECALCULATE & REFRESH LOGIC
    # ──────────────────────────────────────────────────────────────────────────
    def _recalculate_and_refresh(self):
        """Menghitung metrik lengkap dan merender seluruh tabel, kartu, grafik, dan laporan."""
        ext = self.extracted_data
        if not ext:
            return

        regions = self._active_region_names()
        self.summary_stats = build_summary(ext, self.pemilih_awal_dict, regions)
        st = self.summary_stats
        tot_kpu, tot_c3 = st['tot_kpu'], st['tot_c3']
        tot_tms, tot_baru, tot_ubah = st['tot_tms'], st['tot_baru'], st['tot_ubah']
        tot_hasil, tot_diff, tot_tps = st['tot_hasil'], st['tot_diff'], st['tot_tps']
        tot_meninggal, tot_pindah = st['tot_meninggal'], st['tot_pindah']
        tot_disabilitas = st['tot_dis_cats'][6]
        discrepancies = st['discrepancies']

        # Update Badge Style
        prof = self._active_profile()
        unit_short_badge = "KAB/KOTA" if prof.is_provinsi else "KEC"
        if not discrepancies:
            self.lbl_audit_badge.setText("JUMLAH COCOK")
            self._apply_badge_style("success")
        else:
            self.lbl_audit_badge.setText(f"{len(discrepancies)} {unit_short_badge} SELISIH")
            self._apply_badge_style("danger")
        if (self.period_library.active and not self.preview_period and
                self.period_library.active not in self.period_library.baselines):
            self.lbl_audit_badge.setText("AWAL BELUM ADA")
            self._apply_badge_style("danger")

        # Update Modern KPI Cards with Trend Indicators
        net_change = tot_baru - tot_tms
        trend_str = f"↑ +{format_angka(net_change)}" if net_change >= 0 else f"↓ {format_angka(net_change)}"
        dis_pct = (tot_disabilitas / max(1, tot_kpu)) * 100
        baru_pct = (tot_baru / max(1, tot_kpu)) * 100
        tms_pct = (tot_tms / max(1, tot_c3 or tot_kpu)) * 100

        tot_lk, tot_pr = st.get('tot_lk', 0), st.get('tot_pr', 0)
        aktif_sub = (f"{tot_tps} TPS · L {decimal_angka(tot_lk / tot_kpu * 100, 1)}% · P {decimal_angka(tot_pr / tot_kpu * 100, 1)}%"
                     if tot_kpu and (tot_lk + tot_pr) else f"{tot_tps} TPS")
        self.kpi_aktif.update_metrics(f"{format_angka(tot_kpu)}", aktif_sub, trend_str)
        self.kpi_aktif.setToolTip(f"Pemilih aktif: laki-laki {format_angka(tot_lk)} ({decimal_angka(tot_lk / max(1, tot_kpu) * 100, 2)}%), "
                                  f"perempuan {format_angka(tot_pr)} ({decimal_angka(tot_pr / max(1, tot_kpu) * 100, 2)}%).")
        baru_lk, baru_pr = st.get('tot_baru_lk', 0), st.get('tot_baru_pr', 0)
        baru_gender = (f"L {decimal_angka(baru_lk / tot_baru * 100, 1)}% · P {decimal_angka(baru_pr / tot_baru * 100, 1)}%"
                       if tot_baru else "Periode ini")
        self.kpi_baru.update_metrics(f"{format_angka(tot_baru)}", baru_gender, f"+{decimal_angka(baru_pct, 1)}%")
        self.kpi_baru.setToolTip(f"Pemilih baru: laki-laki {format_angka(baru_lk)}, perempuan {format_angka(baru_pr)}. "
                                 f"Setara {decimal_angka(baru_pct, 2)}% dari pemilih aktif.")
        self.kpi_tms.update_metrics(f"{format_angka(tot_tms)}", f"Meninggal: {format_angka(tot_meninggal)}", f"-{decimal_angka(tms_pct, 1)}%")
        self.kpi_tms.setToolTip(f"Meninggal {format_angka(tot_meninggal)} · Pindah {format_angka(tot_pindah)} · Ganda {format_angka(st['tot_ganda'])}")
        ubah_lk, ubah_pr = st.get('tot_ubah_lk', 0), st.get('tot_ubah_pr', 0)
        ubah_gender = (f"L {decimal_angka(ubah_lk / tot_ubah * 100, 1)}% · P {decimal_angka(ubah_pr / tot_ubah * 100, 1)}%"
                       if tot_ubah and (ubah_lk + ubah_pr) else "Periode ini")
        self.kpi_ubah.update_metrics(f"{format_angka(tot_ubah)}", ubah_gender, "Perbaikan")
        self.kpi_ubah.setToolTip(f"Perbaikan data: laki-laki {format_angka(ubah_lk)}, perempuan {format_angka(ubah_pr)}.")
        audit_str = "Sesuai" if not discrepancies else f"{len(discrepancies)} {prof.sub_unit_plural}"
        self.kpi_audit.update_metrics(audit_str, f"{len(st['per_kec'])} {prof.sub_unit_plural}", "100% Klop" if not discrepancies else "SELISIH")
        self.kpi_audit.setToolTip(f"Hasil hitung {format_angka(tot_hasil)} · Sidalih {format_angka(tot_kpu)}. Pemeriksaan ini mencocokkan jumlah, belum memeriksa bukti perseorangan.")
        self.kpi_dis.update_metrics(f"{format_angka(tot_disabilitas)}", f"{decimal_angka(dis_pct, 2)}% dari pemilih", f"{decimal_angka(dis_pct, 1)}%")

        # Populate tables & views
        self._populate_tables()
        if hasattr(self, 'txt_table_filter') and self.txt_table_filter.text():
            self._filter_data_tables(self.txt_table_filter.text())
        self._refresh_selected_timeline()
        self._refresh_analysis()
        self._update_workflow_stepper()
        self.refresh_timeline_ui()
        self.run_comparison_analysis()
        self._render_dashboard_charts()
        self._render_forma_charts()
        self._render_tms_charts()
        self._render_baru_charts()
        self._render_disabilitas_charts()
        self._populate_gender_and_growth_tables()
        self._render_gender_charts()
        self._render_growth_charts()
        self._render_data_quality_alerts()
        self._render_narasi_saran()
        self._render_laporan_eksekutif()
        if hasattr(self, 'uji_petik_page'):
            self.uji_petik_page.refresh(self.summary_stats, self.analysis_result, self.is_dark_mode)
        if hasattr(self, 'txt_table_filter') and self.txt_table_filter.text():
            self._filter_data_tables(self.txt_table_filter.text())
        self._style_region_links()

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

        regions = list(pk.keys())
        # 1. Form A
        self.table_forma.setRowCount(len(regions))
        for ri, kec in enumerate(regions):
            d = pk[kec]
            vals = [
                str(ri + 1), kec,
                f"{format_angka(d['c3'])}", f"{format_angka(d['tms_sum'])}", f"{format_angka(d['total_baru'])}",
                f"{format_angka(d['hasil_form_a'])}", f"{format_angka(d['total_kpu'])}",
                f"{signed_angka(d['diff'])}" if d['diff'] != 0 else "0",
                str(d['tps']), f"{format_angka(d['dis_list'][6])}" if len(d['dis_list']) > 6 else "0"
            ]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*8
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                item = _cell(v, al)
                if ci == 7 and d['diff'] != 0:
                    item.setBackground(QColor('#7F1D1D' if self.is_dark_mode else '#FEE2E2'))
                    item.setForeground(QColor('#FCA5A5' if self.is_dark_mode else '#DC2626'))
                    fnt = item.font(); fnt.setBold(True); item.setFont(fnt)
                self.table_forma.setItem(ri, ci, item)

        self.table_forma.fit_readable_columns()

        # 2. TMS Table
        self.table_tms.setRowCount(len(regions))
        for ri, kec in enumerate(regions):
            t_row = list(tms_data.get(kec, [0]*9)) if isinstance(tms_data.get(kec), list) else [0]*9
            if not isinstance(t_row, list): t_row = [0]*9
            while len(t_row) < 9: t_row.append(0)
            vals = [str(ri+1), kec] + [f"{format_angka(x)}" for x in t_row]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*9
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                self.table_tms.setItem(ri, ci, _cell(v, al))

        self.table_tms.fit_readable_columns()

        # 3. Baru & Ubah Table
        self.table_baru.setRowCount(len(regions))
        for ri, kec in enumerate(regions):
            b = baru_data.get(kec, {})
            if isinstance(b, dict):
                row = [b.get('baru_lk',0), b.get('baru_pr',0), b.get('total_baru',0),
                       b.get('ubah_lk',0), b.get('ubah_pr',0), b.get('total_ubah',0)]
            elif isinstance(b, list):
                b = list(b)
                while len(b) < 6: b.append(0)
                row = b[:6]
            else:
                row = [0]*6
            baru_total = row[2]
            share_lk = f"{decimal_angka(row[0] / baru_total * 100, 1)}%" if baru_total else "—"
            share_pr = f"{decimal_angka(row[1] / baru_total * 100, 1)}%" if baru_total else "—"
            active_now = pk.get(kec, {}).get('total_kpu', 0)
            share_active = f"{decimal_angka(baru_total / active_now * 100, 2)}%" if active_now else "—"
            vals = [str(ri+1), kec] + [f"{format_angka(x)}" for x in row] + [share_lk, share_pr, share_active]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*9
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                self.table_baru.setItem(ri, ci, _cell(v, al))

        self.table_baru.fit_readable_columns()

        # 4. Disabilitas Table
        self.table_dis.setRowCount(len(regions))
        for ri, kec in enumerate(regions):
            d_row = list(dis_data.get(kec, [])) if isinstance(dis_data.get(kec), list) else []
            if not isinstance(d_row, list): d_row = []
            while len(d_row) < 6: d_row.append(0)
            vals = [str(ri+1), kec] + [f"{format_angka(x)}" for x in d_row[:6]] + [f"{format_angka(sum(d_row[:6]))}"]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*7
            for ci, (v, al) in enumerate(zip(vals, aligns)):
                self.table_dis.setItem(ri, ci, _cell(v, al))

        self.table_dis.fit_readable_columns()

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
        self.comp_cards_widget.setVisible(bool(self.summary_stats) and len(self.get_active_timeline_slice()) >= 2 and idx != 2)

    def _on_vol_engine_changed(self, idx):
        if hasattr(self, 'vol_chart_stack'):
            self.vol_chart_stack.setCurrentIndex(idx)

    # ──────────────────────────────────────────────────────────────────────────
    # DASHBOARD OVERVIEW
    # ──────────────────────────────────────────────────────────────────────────
    @staticmethod
    def _projection_ready(datasets):
        return MainWindowPDPB._trend_projection_ready(datasets)


    @staticmethod
    def _trend_projection_ready(datasets):
        from data_analysis import forecast
        return forecast(datasets) is not None


    @staticmethod
    def _projection_scenarios(slope, intercept, residual, count):
        return projection_scenarios(slope, intercept, residual, count)

    @staticmethod
    def _trend_positions(datasets):
        quarters = [d['sort_key'][0] * 4 + (d['sort_key'][1] - 1) // 3 for d in datasets]
        first = quarters[0]
        positions = [q - first for q in quarters]
        labels = []
        actual = set(quarters)
        for q in range(first, quarters[-1] + 1):
            year, quarter0 = divmod(q, 4)
            labels.append(f"TW {quarter0 + 1}\n{year}" + ("\n(jeda)" if q not in actual else ""))
        return positions, labels

    def _dashboard_history(self):
        """One entry per quarter, ending at the active quarter even for reused paths."""
        if self.preview_period:
            return []
        by_quarter = {}
        active = self.period_library.active
        cutoff = tuple(map(int, active.split('-'))) if active else None
        for item in sorted(self.timeline_datasets, key=lambda d: tuple(d.get('sort_key', ()))):
            key = item.get('sort_key', ())
            if len(key) >= 2 and item.get('total_kpu', 0) > 0:
                quarter = (key[0], (key[1] - 1) // 3 + 1)
                if not cutoff or quarter <= cutoff:
                    by_quarter[quarter] = item
        return list(by_quarter.values())[-8:]

    def _render_dashboard_charts(self):
        axes = (self.ax_dashboard_change, self.ax_dashboard_reasons,
                self.ax_dashboard_trend)
        tokens = get_theme_tokens(self.is_dark_mode)
        bg, fg, secondary, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']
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
        self.fig_dashboard.suptitle(self.current_period_label(), y=0.995,
                                    fontsize=11, fontweight='bold', color=fg)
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
        period = self.current_period_label()
        if (self.period_library.active and not self.preview_period and
                self.period_library.active not in self.period_library.baselines):
            period += " · Pemilih awal belum ditetapkan"
        self.lbl_dashboard_period.setText(period or os.path.basename(self.current_file))
        analysis = self.analysis_result or self._calculate_analysis()
        readiness = (analysis or {}).get('readiness') or {}
        drivers = (analysis or {}).get('drivers') or {}
        r_status = readiness.get('status', '')
        r_level = readiness.get('level', 'ok')
        exceptions = [(k, d['diff']) for k, d in st['per_kec'].items() if d.get('diff')]
        prof = self._active_profile()
        unit_l = prof.sub_unit_plural
        if exceptions:
            names = ', '.join(f'{k} ({signed_angka(v)})' for k, v in exceptions[:3])
            more = f' dan {len(exceptions) - 3} lainnya' if len(exceptions) > 3 else ''
            line1 = f'[{r_status or "Perlu cek ulang"}] {len(exceptions)} {unit_l} berselisih: {names}{more}. Periksa Form A.DPB3.'
            audit_color = '#F87171' if self.is_dark_mode else '#B91C1C'
        else:
            badge = f'[{r_status}] ' if r_status else ''
            caution_note = f" ({readiness['cautions'][0]})" if readiness.get('cautions') else ''
            line1 = (f'{badge}{len(st["per_kec"])}/{len(st["per_kec"])} {unit_l} sesuai. '
                     f'Form A {format_angka(st["tot_hasil"])} = Sidalih KPU {format_angka(st["tot_kpu"])}.{caution_note}')
            if r_level == 'danger':
                audit_color = '#F87171' if self.is_dark_mode else '#B91C1C'
            elif r_level == 'warn':
                audit_color = '#FBBF24' if self.is_dark_mode else '#B45309'
            else:
                audit_color = '#34D399' if self.is_dark_mode else '#15803D'
        driver_line = drivers.get('headline', '')
        audit_text = f'{line1}\n{driver_line}' if driver_line else line1
        self.lbl_dashboard_audit.setText(audit_text)
        self.lbl_dashboard_audit.setStyleSheet(
            f'padding: 9px 12px; color: {audit_color}; font-weight: 600;')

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
        max_raw = max(baru + tms + [1])
        ax.set_xlim(0, max_raw * 1.38)
        ax.set_title(f'Baru dan TMS per {unit_l} (beserta selisih bersih)', loc='left', fontsize=11.5,
                     fontweight='bold', color=fg, pad=12)
        ax.legend(loc='lower right', frameon=False, labelcolor=fg, fontsize=9)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{decimal_angka(value, 0)}'))
        dash_hover_targets = []
        for bars, values, lbl in ((bars_b, baru, 'Pemilih baru'), (bars_t, tms, 'TMS')):
            for bar, name, value in zip(bars, labels, values):
                dash_hover_targets.append((bar, f"{name}\n{lbl}: {format_angka(value)} pemilih"))
                if value:
                    ax.annotate(f'{format_angka(value)}', (value, bar.get_y() + bar.get_height() / 2),
                                xytext=(3, 0), textcoords='offset points', va='center',
                                fontsize=8, color=fg)
        net_pos_col = '#34D399' if self.is_dark_mode else '#047857'
        net_neg_col = '#F87171' if self.is_dark_mode else '#B91C1C'
        for yi, (b_val, t_val) in enumerate(zip(baru, tms)):
            net_v = b_val - t_val
            n_col = net_pos_col if net_v > 0 else (net_neg_col if net_v < 0 else secondary)
            ax.text(max_raw * 1.36, yi, f'({signed_angka(net_v)})',
                    ha='right', va='center', fontsize=8, fontweight='bold', color=n_col)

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
            for bar, r_name, value in zip(bars, names, values):
                pct_val = value / max(1, st["tot_tms"]) * 100
                dash_hover_targets.append((bar, f"{r_name}\nJumlah: {format_angka(value)} pemilih ({decimal_angka(pct_val, 1)}% dari TMS)"))
                ax.annotate(f'{format_angka(value)}  ({decimal_angka(pct_val, 1)}%)',
                            (value, bar.get_y() + bar.get_height() / 2),
                            xytext=(4, 0), textcoords='offset points', va='center',
                            fontsize=8, color=fg)
        else:
            ax.set_axis_off()
            ax.text(0.5, 0.5, 'Belum ada pemilih TMS', ha='center', va='center',
                    color=secondary, transform=ax.transAxes)
        self._set_chart_hover(self.canvas_dashboard, dash_hover_targets)

        ax = self.ax_dashboard_trend
        history = self._dashboard_history()
        basis = f' · basis {len(history)} TW' if len(history) >= 2 else ''
        ax.set_title(f'Tren dan proyeksi{basis}', loc='left', fontsize=10.5,
                     fontweight='bold', color=fg, pad=10)
        if len(history) >= 2:
            actual = [d['total_kpu'] for d in history]
            ticks = [f'TW {(d["sort_key"][1] - 1) // 3 + 1}\n{d["sort_key"][0]}' for d in history]
            positions, ticks = self._trend_positions(history)
            for start, end in zip(range(len(actual) - 1), range(1, len(actual))):
                if positions[end] - positions[start] == 1:
                    ax.plot(positions[start:end + 1], actual[start:end + 1],
                            color='#2563EB', linewidth=2)
            ax.scatter(positions, actual, color='#2563EB', label='Aktual', zorder=3)
            if self._trend_projection_ready(history):
                slope, intercept, _, residual = core.calculate_ols_regression(
                    list(range(len(actual))), actual)
                lower_1, moderate_1, upper_1, lower_2, moderate_2, upper_2 = (
                    self._projection_scenarios(slope, intercept, residual, len(actual)))
                projection_x = [positions[-1], positions[-1] + 1, positions[-1] + 2]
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
            ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{decimal_angka(value, 0)}'))
            ax.grid(axis='y', color=grid, linewidth=0.7)
        else:
            ax.set_axis_off()
            ax.text(0.5, 0.5, 'Tren tersedia setelah 2 periode', ha='center', va='center',
                    color=secondary, transform=ax.transAxes)
        self.fig_dashboard.subplots_adjust(left=0.18, right=0.97, top=0.87,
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
            number = QLabel(f'{format_angka(value)}')
            number.setStyleSheet('font-size: 18px; font-weight: 700;')
            column.addWidget(caption)
            column.addWidget(number)
            row.addWidget(box)
        dialog.resize(850, 120)
        dialog.exec()

    def _gender_colors(self):
        return ('#3B82F6', '#EC4899') if self.is_dark_mode else ('#2563EB', '#DB2777')

    def _draw_empty_axes(self, *triples, message='Buka berkas Sidalih untuk melihat grafik'):
        tokens = get_theme_tokens(self.is_dark_mode)
        bg, muted = tokens['card_bg'], tokens['muted']
        for fig, axis, canvas in triples:
            if fig is None or axis is None or canvas is None:
                continue
            axis.clear()
            axis.set_facecolor(bg)
            fig.patch.set_facecolor(bg)
            axis.set_axis_off()
            axis.text(0.5, 0.5, message, ha='center', va='center',
                      color=muted, fontsize=10, transform=axis.transAxes)
            canvas.draw_idle()

    def _render_forma_charts(self):
        if not self.summary_stats.get('per_kec'):
            self._draw_empty_axes(
                (getattr(self, 'fig_forma_regions', None), getattr(self, 'ax_forma_regions', None), getattr(self, 'canvas_forma_regions', None)),
                (getattr(self, 'fig_forma_gender', None), getattr(self, 'ax_forma_gender', None), getattr(self, 'canvas_forma_gender', None)),
            )
            return
        st = self.summary_stats
        tokens = get_theme_tokens(self.is_dark_mode)
        bg, fg, secondary, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']
        male_col, female_col = self._gender_colors()
        axis = self.ax_forma_regions
        axis.clear()
        axis.set_facecolor(bg)
        self.fig_forma_regions.patch.set_facecolor(bg)
        ranked = sorted(st['per_kec'].items(), key=lambda kv: (-kv[1].get('total_kpu', 0), kv[0]))
        names = [name for name, _ in ranked]
        y = np.arange(len(names))
        male = [row.get('lk', 0) for _, row in ranked]
        female = [row.get('pr', 0) for _, row in ranked]
        totals = [row.get('total_kpu', 0) for _, row in ranked]
        bars_male = axis.barh(y-.18, male, .34, color=male_col, label='Laki-laki')
        bars_female = axis.barh(y+.18, female, .34, color=female_col, label='Perempuan')
        axis.set_yticks(y, labels=names)
        axis.invert_yaxis()
        axis.set_title('Pemilih aktif per kecamatan menurut jenis kelamin', loc='left', color=fg, fontsize=12, fontweight='bold', pad=12)
        axis.tick_params(colors=secondary, labelsize=9)
        axis.xaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: format_angka(value, ',.0f')))
        axis.legend(loc='lower right', frameon=False, labelcolor=fg, fontsize=9)
        axis.grid(False)
        axis.grid(axis='x', color=grid, linewidth=0.7)
        axis.set_axisbelow(True)
        for side in ('top','right','left'):
            axis.spines[side].set_visible(False)
        self.fig_forma_regions.subplots_adjust(left=.30, right=.97, top=.92, bottom=.09)
        targets=[]
        for bars, label, values in ((bars_male,'Laki-laki',male),(bars_female,'Perempuan',female)):
            for bar, name, value, tot_r in zip(bars, names, values, totals):
                pct_txt = f" ({decimal_angka(value / tot_r * 100, 1)}%)" if tot_r else ""
                targets.append((bar, f"{name}\n{label}: {format_angka(value)}{pct_txt} dari {format_angka(tot_r)} pemilih"))
        self._set_chart_hover(self.canvas_forma_regions, targets)
        self.canvas_forma_regions.draw()
        total = st['tot_lk'] + st['tot_pr']
        segments=[('Laki-laki',st['tot_lk'],male_col),('Perempuan',st['tot_pr'],female_col),
                  ('Belum terinci',max(0,st['tot_kpu']-total),'#94A3B8')]
        draw_composition(self.ax_forma_gender, segments, 'Komposisi gender pemilih aktif', bg, fg)
        if total > st['tot_kpu']:
            self.lbl_forma_gender_note.setText('Rincian laki-laki dan perempuan melampaui jumlah aktif. Periksa sumber.')
        elif total > 0 and st['tot_pr'] > 0:
            sr_val = st['tot_lk'] / st['tot_pr'] * 100
            self.lbl_forma_gender_note.setText(
                f"Laki-laki {decimal_angka(st['tot_lk'] / total * 100, 1)}% · Perempuan {decimal_angka(st['tot_pr'] / total * 100, 1)}% "
                f"(rasio {decimal_angka(sr_val, 1)} L per 100 P)."
            )
        else:
            self.lbl_forma_gender_note.setText('')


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

    def _draw_category_barh(self, fig, ax, canvas, title, rows, colors, unit_noun, empty_msg, tokens):
        bg, fg, secondary, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']
        ax.clear()
        ax.set_aspect('auto')
        fig.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        ax.set_title(title, loc='left', fontsize=12, fontweight='bold', color=fg, pad=10)
        hover_targets = []
        if rows:
            names = [name for name, _ in rows]
            values = [value for _, value in rows]
            total = sum(values)
            bars = ax.barh(range(len(names)), values, color=[colors[n] for n in names], height=0.56, zorder=3)
            ax.set_yticks(range(len(names)), labels=names)
            ax.invert_yaxis()
            if len(rows) < 5:
                ax.set_ylim(max(4.5, len(rows) - 0.5), -0.6)
            ax.set_xlim(0, max(values) * 1.48)
            ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{decimal_angka(value, 0)}'))
            for bar, (name, value) in zip(bars, rows):
                pct_str = f'{decimal_angka(value / total * 100, 1)}%'
                hover_targets.append((
                    bar, f'{name}\nJumlah: {format_angka(value)} pemilih\n{pct_str} dari seluruh {unit_noun}'
                ))
                ax.annotate(f'{format_angka(value)} ({pct_str})',
                            (value, bar.get_y() + bar.get_height() / 2),
                            xytext=(5, 0), textcoords='offset points', va='center',
                            fontsize=8.5, color=fg)
            ax.set_xlabel(f'Jumlah {unit_noun}', fontsize=9, color=secondary, labelpad=6)
            ax.tick_params(axis='both', colors=secondary, labelsize=9)
            ax.grid(False)
            ax.grid(axis='x', color=grid, linewidth=0.7)
            ax.set_axisbelow(True)
            for side in ('top', 'right', 'left'):
                ax.spines[side].set_visible(False)
            ax.spines['bottom'].set_color(grid)
            fig.subplots_adjust(left=0.32, right=0.95, top=0.88, bottom=0.14)
        else:
            ax.set_axis_off()
            ax.text(0.5, 0.5, empty_msg, ha='center', va='center',
                    color=secondary, transform=ax.transAxes, fontsize=10)
            fig.subplots_adjust(left=0.05, right=0.95, top=0.9, bottom=0.05)
        self._set_chart_hover(canvas, hover_targets)
        canvas.draw()

    def _draw_top_stacked_barh(self, fig, ax, canvas, title, categories, cat_colors,
                               chart_rows, total_word, empty_msg, show_rate,
                               xlabel, rate_fmt_fn, tokens, bottom_margin=0.22):
        bg, fg, secondary, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']
        ax.clear()
        fig.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        ax.set_title(title, loc='left', fontsize=12, fontweight='bold', color=fg, pad=10)
        totals = [row[2] for row in chart_rows]
        bar_hover_targets = []
        if chart_rows and any(totals):
            labels = [row[0] for row in chart_rows]
            positions = np.arange(len(chart_rows))
            left = np.zeros(len(chart_rows))
            ranked_idxs = sorted(
                (i for i in range(len(categories)) if sum(row[3][i] for row in chart_rows) > 0),
                key=lambda i: sum(row[3][i] for row in chart_rows),
                reverse=True,
            )
            top_idxs, rest_idxs = ranked_idxs[:3], ranked_idxs[3:]
            series = [
                (categories[i], cat_colors[categories[i]],
                 np.array([row[1][i] for row in chart_rows]),
                 [row[3][i] for row in chart_rows])
                for i in top_idxs
            ]
            if rest_idxs:
                series.append((
                    'Lainnya', '#94A3B8',
                    np.array([sum(row[1][i] for i in rest_idxs) for row in chart_rows]),
                    [sum(row[3][i] for i in rest_idxs) for row in chart_rows],
                ))
            for lbl, color, values, raw_counts in series:
                bars = ax.barh(positions, values, left=left, color=color, label=lbl, height=0.64)
                for bar, row, val_item, count in zip(bars, chart_rows, values, raw_counts):
                    if count <= 0:
                        continue
                    rate_note = f'\n{rate_fmt_fn(val_item, row[4])}' if show_rate else ''
                    bar_hover_targets.append((
                        bar, f'{row[0]} · {lbl}\nJumlah: {format_angka(count)} pemilih'
                             f'\nTotal {total_word}: {format_angka(sum(row[3]))} pemilih{rate_note}'
                    ))
                left += values
            ax.set_yticks(positions)
            ax.set_yticklabels(labels)
            ax.invert_yaxis()
            ax.set_xlim(0, max(totals) * 1.2)
            for position, value in zip(positions, totals):
                txt = (f'{decimal_angka(value, 2)}%' if ('%' in xlabel and show_rate)
                       else f'{decimal_angka(value, 2)}' if show_rate
                       else f'{decimal_angka(value, 0)}')
                ax.annotate(txt, (value, position), xytext=(4, 0), textcoords='offset points',
                            va='center', fontsize=9, color=fg)
            ax.set_xlabel(xlabel, fontsize=9, color=secondary, labelpad=7)
            ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.14), ncol=min(4, len(series)),
                      frameon=False, fontsize=9, labelcolor=secondary,
                      handlelength=1.6, columnspacing=1.2)
        else:
            ax.set_axis_off()
            ax.text(0.5, 0.5, empty_msg, ha='center', va='center',
                    color=secondary, transform=ax.transAxes)
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(False)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        fig.subplots_adjust(left=0.27, right=0.96, top=0.9, bottom=bottom_margin)
        self._set_chart_hover(canvas, bar_hover_targets)
        canvas.draw()

    def _render_tms_charts(self):
        if not self.summary_stats.get('per_kec'):
            self._draw_empty_axes(
                (getattr(self, 'fig_tms_reason', None), getattr(self, 'ax_tms_reason', None), getattr(self, 'canvas_tms_reason', None)),
                (getattr(self, 'fig_tms_bar', None), getattr(self, 'ax_tms_bar', None), getattr(self, 'canvas_tms_bar', None)),
            )
            return
        st = self.summary_stats
        tokens = get_theme_tokens(self.is_dark_mode)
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
        self._draw_category_barh(
            self.fig_tms_reason, self.ax_tms_reason, self.canvas_tms_reason,
            'Alasan TMS', rows, reason_colors, 'TMS', 'Tidak ada pemilih TMS', tokens,
        )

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
        unit_l = _owner_profile(self).sub_unit_plural
        self._draw_top_stacked_barh(
            self.fig_tms_bar, self.ax_tms_bar, self.canvas_tms_bar,
            f'Alasan TMS per {unit_l} (3 terbesar + Lainnya)',
            reasons, reason_colors, chart_rows, 'TMS',
            'Pemilih awal belum tersedia' if show_rate and not chart_rows else 'Tidak ada pemilih TMS',
            show_rate, '% dari pemilih awal' if show_rate else 'Jumlah pemilih',
            lambda v, b: f'{decimal_angka(v, 2)}% dari {format_angka(b)} pemilih awal',
            tokens, bottom_margin=0.22,
        )

    def _render_baru_charts(self):
        if not self.summary_stats.get('per_kec'):
            self._draw_empty_axes(
                (getattr(self, 'fig_baru', None), getattr(self, 'ax_baru', None), getattr(self, 'canvas_baru', None)),
                (getattr(self, 'fig_baru_pie', None), getattr(self, 'ax_baru_pie', None), getattr(self, 'canvas_baru_pie', None)),
            )
            return
        rows = sorted(self.summary_stats['per_kec'].items(),
                      key=lambda row: max(row[1].get('total_baru', 0),
                                          row[1].get('total_ubah', 0)), reverse=True)
        names = [name for name, _ in rows]
        baru = [d.get('total_baru', 0) for _, d in rows]
        ubah = [d.get('total_ubah', 0) for _, d in rows]
        tokens = get_theme_tokens(self.is_dark_mode)
        bg, fg, secondary, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']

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
        unit_l = _owner_profile(self).sub_unit_plural
        ax.set_title(f'Pemilih baru dan ubah data per {unit_l}', loc='left',
                     fontsize=12, fontweight='bold', color=fg, pad=10)
        ax.legend(loc='lower right', frameon=False, labelcolor=fg, fontsize=9)
        baru_hover_targets = []
        for bars, values, lbl, lk_k, pr_k in (
            (bars_baru, baru, 'Pemilih baru', 'baru_lk', 'baru_pr'),
            (bars_ubah, ubah, 'Ubah data', 'ubah_lk', 'ubah_pr'),
        ):
            for bar, (name, d_row), value in zip(bars, rows, values):
                lk_v, pr_v = d_row.get(lk_k, 0), d_row.get(pr_k, 0)
                if value and (lk_v + pr_v == value):
                    tip = (f"{name}\n{lbl}: {format_angka(value)} pemilih\n"
                           f"Laki-laki: {format_angka(lk_v)} ({decimal_angka(lk_v / value * 100, 1)}%) · "
                           f"Perempuan: {format_angka(pr_v)} ({decimal_angka(pr_v / value * 100, 1)}%)")
                else:
                    tip = f"{name}\n{lbl}: {format_angka(value)} pemilih"
                baru_hover_targets.append((bar, tip))
                if value:
                    ax.annotate(f'{format_angka(value)}', (value, bar.get_y() + bar.get_height() / 2),
                                xytext=(4, 0), textcoords='offset points', va='center',
                                fontsize=9, color=fg)
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(False)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{decimal_angka(value, 0)}'))
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_baru.subplots_adjust(left=0.25, right=0.96, top=0.90, bottom=0.10)
        self._set_chart_hover(self.canvas_baru, baru_hover_targets)
        self.canvas_baru.draw()

        # Right panel: clean grouped horizontal bar chart (% Laki-laki vs % Perempuan)
        st = self.summary_stats
        male_col, female_col = self._gender_colors()
        self.fig_baru_pie.patch.set_facecolor(bg)
        ax_g = self.ax_baru_pie
        ax_g.clear()
        ax_g.set_facecolor(bg)
        groups = [
            ('Pemilih aktif', st.get('tot_lk', 0), st.get('tot_pr', 0), st.get('tot_kpu', 0)),
            ('Pemilih baru', st.get('tot_baru_lk', 0), st.get('tot_baru_pr', 0), sum(baru)),
            ('Perbaikan data', st.get('tot_ubah_lk', 0), st.get('tot_ubah_pr', 0), sum(ubah)),
        ]
        y_g = np.arange(len(groups))
        g_hover = []
        legend_added = False
        for idx, (g_lbl, lk_v, pr_v, g_tot) in enumerate(groups):
            if g_tot > 0 and (lk_v + pr_v) > 0:
                denom = lk_v + pr_v
                lk_pct = lk_v / denom * 100
                pr_pct = pr_v / denom * 100
                b_m = ax_g.barh(idx - 0.17, lk_pct, height=0.30, color=male_col, zorder=3,
                                label='Laki-laki' if not legend_added else None)
                b_f = ax_g.barh(idx + 0.17, pr_pct, height=0.30, color=female_col, zorder=3,
                                label='Perempuan' if not legend_added else None)
                legend_added = True
                ax_g.annotate(f"{decimal_angka(lk_pct, 1)}%", (lk_pct, idx - 0.17),
                              xytext=(5, 0), textcoords='offset points', va='center',
                              fontsize=8.5, fontweight='bold', color=fg)
                ax_g.annotate(f"{decimal_angka(pr_pct, 1)}%", (pr_pct, idx + 0.17),
                              xytext=(5, 0), textcoords='offset points', va='center',
                              fontsize=8.5, fontweight='bold', color=fg)
                tip = (f"{g_lbl} ({format_angka(denom)} pemilih)\n"
                       f"Laki-laki: {format_angka(lk_v)} ({decimal_angka(lk_pct, 1)}%)\n"
                       f"Perempuan: {format_angka(pr_v)} ({decimal_angka(pr_pct, 1)}%)")
                g_hover.extend([(b_m[0], tip), (b_f[0], tip)])
            else:
                ax_g.barh(idx, 0, height=0.30, color=grid, alpha=0.0)
                ax_g.text(2, idx, 'Belum ada data periode ini', ha='left', va='center',
                          fontsize=8.5, style='italic', color=secondary)
        ax_g.set_yticks(y_g, labels=[g[0] for g in groups])
        ax_g.invert_yaxis()
        ax_g.set_xlim(0, 100)
        ax_g.set_xticks([0, 25, 50, 75, 100])
        ax_g.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{int(v)}%'))
        ax_g.set_title('Proporsi gender (Aktif, Baru, Ubah)', loc='left',
                       fontsize=10.5, fontweight='bold', color=fg, pad=22)
        if legend_added:
            ax_g.legend(loc='upper left', bbox_to_anchor=(0, 1.07), ncol=2, frameon=False,
                        labelcolor=fg, fontsize=8.5)
        ax_g.tick_params(axis='both', colors=secondary, labelsize=8.5)
        ax_g.grid(False)
        ax_g.grid(axis='x', color=grid, linewidth=0.7)
        ax_g.set_axisbelow(True)
        for side in ('top', 'right', 'left'):
            ax_g.spines[side].set_visible(False)
        ax_g.spines['bottom'].set_color(grid)
        self.fig_baru_pie.subplots_adjust(left=0.30, right=0.95, top=0.83, bottom=0.12)
        self._set_chart_hover(self.canvas_baru_pie, g_hover)
        self.canvas_baru_pie.draw()

        b_lk, b_pr = st.get('tot_baru_lk', 0), st.get('tot_baru_pr', 0)
        u_lk, u_pr = st.get('tot_ubah_lk', 0), st.get('tot_ubah_pr', 0)
        parts = [f"Pemilih baru {format_angka(sum(baru))}, perbaikan data {format_angka(sum(ubah))}."]
        if sum(baru):
            parts.append(f"Pemilih baru: laki-laki {decimal_angka(b_lk / sum(baru) * 100, 1)}%, "
                         f"perempuan {decimal_angka(b_pr / sum(baru) * 100, 1)}%.")
        if sum(ubah):
            parts.append(f"Perbaikan: perempuan {decimal_angka(u_pr / sum(ubah) * 100, 1)}%.")
        self.lbl_baru_pie_note.setText(' '.join(parts))

    def _render_disabilitas_charts(self):
        if not self.summary_stats.get('per_kec'):
            self._draw_empty_axes(
                (getattr(self, 'fig_dis_types', None), getattr(self, 'ax_dis_types', None), getattr(self, 'canvas_dis_types', None)),
                (getattr(self, 'fig_dis_regions', None), getattr(self, 'ax_dis_regions', None), getattr(self, 'canvas_dis_regions', None)),
            )
            return
        st = self.summary_stats
        tokens = get_theme_tokens(self.is_dark_mode)
        categories = ['Fisik', 'Intelektual', 'Mental', 'Wicara', 'Rungu', 'Netra']
        category_colors = {
            'Fisik': '#1565C0', 'Intelektual': '#EF6C00', 'Mental': '#2E7D32',
            'Wicara': '#C62828', 'Rungu': '#6A1B9A', 'Netra': '#00838F',
        }
        cat_rows = sorted(((name, count) for name, count in
                           zip(categories, st.get('tot_dis_cats', [])) if count > 0),
                          key=lambda row: row[1], reverse=True)
        self._draw_category_barh(
            self.fig_dis_types, self.ax_dis_types, self.canvas_dis_types,
            'Ragam disabilitas', cat_rows, category_colors, 'disabilitas',
            'Tidak ada data disabilitas', tokens,
        )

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
        self._draw_top_stacked_barh(
            self.fig_dis_regions, self.ax_dis_regions, self.canvas_dis_regions,
            'Ragam disabilitas per kecamatan (3 terbesar + Lainnya)',
            categories, category_colors, region_rows, 'disabilitas',
            'Total pemilih aktif belum tersedia' if show_rate and not region_rows else 'Tidak ada data disabilitas',
            show_rate, 'Per 1.000 pemilih aktif' if show_rate else 'Jumlah pemilih',
            lambda v, a: f'{decimal_angka(v, 2)} per 1.000 dari {format_angka(a)} pemilih aktif',
            tokens, bottom_margin=0.20,
        )

    def _populate_gender_and_growth_tables(self):
        if not self.summary_stats.get('per_kec'):
            return
        st = self.summary_stats
        pk = st['per_kec']
        demog = (self.analysis_result or {}).get('demographics') or {}
        demog_map = {r['region']: r for r in demog.get('per_region', [])}
        tot_lk, tot_pr = st.get('tot_lk', 0), st.get('tot_pr', 0)
        county_sr = (tot_lk / tot_pr * 100.0) if tot_pr > 0 else None

        def _cell(txt, align=Qt.AlignRight | Qt.AlignVCenter):
            item = QTableWidgetItem(str(txt))
            item.setTextAlignment(align)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            return item

        # 5. Proporsi Gender Table
        if hasattr(self, 'table_gender'):
            g_rows = []
            for kec in pk:
                d = pk[kec]
                lk, pr, tot = d.get('lk', 0), d.get('pr', 0), d.get('total_kpu', 0)
                sr = (lk / pr * 100.0) if pr > 0 else None
                dm = demog_map.get(kec, {})
                status = dm.get('status')
                if not status:
                    if sr is None:
                        status = 'Belum lengkap'
                    elif sr < 88.0 or sr > 118.0 or (county_sr is not None and abs(sr - county_sr) >= 8.5):
                        status = 'Tinjau demografi'
                    else:
                        status = 'Wajar'
                g_rows.append((kec, d, lk, pr, tot, sr, status))
            g_rows.sort(key=lambda item: (-(item[5] if item[5] is not None else -1.0), item[0]))
            self.table_gender.setRowCount(len(g_rows))
            for ri, (kec, d, lk, pr, tot, sr, status) in enumerate(g_rows):
                denom = lk + pr
                lk_p = f"{decimal_angka(lk / denom * 100, 1)}%" if denom else "—"
                pr_p = f"{decimal_angka(pr / denom * 100, 1)}%" if denom else "—"
                sr_txt = decimal_angka(sr, 1) if sr is not None else "—"
                b_lk, b_pr, b_tot = d.get('baru_lk', 0), d.get('baru_pr', 0), d.get('total_baru', 0)
                b_pr_p = f"{decimal_angka(b_pr / b_tot * 100, 1)}%" if b_tot else "—"
                u_lk, u_pr = d.get('ubah_lk', 0), d.get('ubah_pr', 0)
                vals = [
                    str(ri + 1), kec, format_angka(lk), format_angka(pr), lk_p, pr_p, sr_txt,
                    format_angka(b_lk), format_angka(b_pr), b_pr_p, format_angka(u_lk), format_angka(u_pr), status
                ]
                aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter] * 10 + [Qt.AlignCenter]
                for ci, (v, al) in enumerate(zip(vals, aligns)):
                    it = _cell(v, al)
                    if ci == 12 and status != 'Wajar':
                        it.setForeground(QColor('#FBBF24' if self.is_dark_mode else '#B45309'))
                        f = it.font(); f.setBold(True); it.setFont(f)
                    self.table_gender.setItem(ri, ci, it)
            self.table_gender.fit_readable_columns()

        # 6. Pertumbuhan Wilayah Table
        if hasattr(self, 'table_growth'):
            proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            proxy.app_profile = self._active_profile()
            proxy.summary_stats = st
            vol_data = proxy.calculate_volatility_dataset()
            plain_groups = {
                'Q1': 'Mutasi tinggi, naik',
                'Q2': 'Mutasi tinggi, turun',
                'Q3': 'Mutasi rendah, turun',
                'Q4': 'Stabil',
            }
            ranked = sorted(
                vol_data.items(),
                key=lambda kv: (-kv[1]['delta_aktif'], -kv[1]['gross_mutasi'], kv[0])
            )
            self.table_growth.setRowCount(len(ranked) + 1)
            pos_col = QColor('#34D399' if self.is_dark_mode else '#047857')
            neg_col = QColor('#F87171' if self.is_dark_mode else '#B91C1C')
            for ri, (kec, d) in enumerate(ranked):
                delta = d['delta_aktif']
                vals = [
                    str(ri + 1), kec, format_angka(d['aktif_prev']),
                    format_angka(d['baru']), format_angka(d['tms']), format_angka(d['aktif']),
                    signed_angka(delta), f"{decimal_angka(d['net_growth_pct'], 2, True)}%",
                    f"{decimal_angka(d['churn_rate'], 2)}%", plain_groups.get(d['q_code'], 'Stabil')
                ]
                aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter] * 7 + [Qt.AlignCenter]
                for ci, (v, al) in enumerate(zip(vals, aligns)):
                    it = _cell(v, al)
                    if ci in (6, 7) and delta != 0:
                        it.setForeground(pos_col if delta > 0 else neg_col)
                        f = it.font(); f.setBold(True); it.setFont(f)
                    self.table_growth.setItem(ri, ci, it)
            tot_prev = st.get('tot_c3', 0)
            tot_baru = st.get('tot_baru', 0)
            tot_tms = st.get('tot_tms', 0)
            tot_kpu = st.get('tot_kpu', 0)
            tot_net = tot_baru - tot_tms
            tot_pct = (tot_net / tot_prev * 100.0) if tot_prev else 0.0
            tot_churn = ((tot_baru + tot_tms) / tot_kpu * 100.0) if tot_kpu else 0.0
            tot_vals = [
                "—", _owner_profile(self).scope_title.upper(), format_angka(tot_prev), format_angka(tot_baru), format_angka(tot_tms),
                format_angka(tot_kpu), signed_angka(tot_net), f"{decimal_angka(tot_pct, 2, True)}%",
                f"{decimal_angka(tot_churn, 2)}%", "Ringkasan"
            ]
            aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter] * 7 + [Qt.AlignCenter]
            for ci, (v, al) in enumerate(zip(tot_vals, aligns)):
                it = _cell(v, al)
                f = it.font(); f.setBold(True); it.setFont(f)
                self.table_growth.setItem(len(ranked), ci, it)
            self.table_growth.fit_readable_columns()

    def _render_gender_charts(self):
        if not self.summary_stats.get('per_kec') or not hasattr(self, 'ax_gender_kec'):
            self._draw_empty_axes(
                (getattr(self, 'fig_gender_kec', None), getattr(self, 'ax_gender_kec', None), getattr(self, 'canvas_gender_kec', None)),
                (getattr(self, 'fig_gender_summary', None), getattr(self, 'ax_gender_summary', None), getattr(self, 'canvas_gender_summary', None)),
            )
            return
        st = self.summary_stats
        pk = st['per_kec']
        tokens = get_theme_tokens(self.is_dark_mode)
        bg, fg, secondary, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']
        male_col, female_col = self._gender_colors()

        scope = self.combo_gender_scope.currentText() if hasattr(self, 'combo_gender_scope') else 'Pemilih aktif'
        key_map = {
            'Pemilih aktif': ('lk', 'pr'),
            'Pemilih baru': ('baru_lk', 'baru_pr'),
            'Perbaikan data': ('ubah_lk', 'ubah_pr'),
        }
        lk_k, pr_k = key_map.get(scope, ('lk', 'pr'))

        # Left chart: clean 100% stacked L/P per kecamatan (zero gridlines or center slice line)
        items = []
        for kec, d in pk.items():
            lk, pr = d.get(lk_k, 0), d.get(pr_k, 0)
            denom = lk + pr
            pr_pct = (pr / denom * 100.0) if denom > 0 else -1.0
            items.append((kec, lk, pr, denom, pr_pct))
        items.sort(key=lambda it: (-it[4], it[0]))

        self.fig_gender_kec.patch.set_facecolor(bg)
        ax = self.ax_gender_kec
        ax.clear()
        ax.set_facecolor(bg)
        ax.grid(False)
        hover_left = []
        legend_done = False
        for idx, (kec, lk, pr, denom, _) in enumerate(items):
            if denom > 0:
                lk_pct = lk / denom * 100.0
                pr_pct = pr / denom * 100.0
                bm = ax.barh(idx, lk_pct, height=0.60, color=male_col, edgecolor=bg, linewidth=1.6, zorder=3,
                             label='Laki-laki' if not legend_done else None)[0]
                bf = ax.barh(idx, pr_pct, left=lk_pct, height=0.60, color=female_col, edgecolor=bg, linewidth=1.6, zorder=3,
                             label='Perempuan' if not legend_done else None)[0]
                legend_done = True
                if lk_pct >= 18:
                    ax.text(lk_pct / 2, idx, f"{decimal_angka(lk_pct, 1)}%", ha='center', va='center',
                            fontsize=8, fontweight='bold', color='#FFFFFF', zorder=4)
                if pr_pct >= 18:
                    ax.text(lk_pct + pr_pct / 2, idx, f"{decimal_angka(pr_pct, 1)}%", ha='center', va='center',
                            fontsize=8, fontweight='bold', color='#FFFFFF', zorder=4)
                tip = (f"{kec} · {scope}\nLaki-laki: {format_angka(lk)} ({decimal_angka(lk_pct, 1)}%)\n"
                       f"Perempuan: {format_angka(pr)} ({decimal_angka(pr_pct, 1)}%)\nTotal: {format_angka(denom)}")
                hover_left.extend([(bm, tip), (bf, tip)])
            else:
                b0 = ax.barh(idx, 100, height=0.60, color=grid, alpha=0.40, edgecolor=bg, linewidth=1.2, zorder=3)[0]
                ax.text(50, idx, 'Belum ada data', ha='center', va='center', fontsize=8, color=secondary, zorder=4)
                hover_left.append((b0, f"{kec} · {scope}: belum ada data"))
        ax.set_yticks(range(len(items)), labels=[it[0] for it in items])
        ax.invert_yaxis()
        ax.set_xlim(0, 100)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{int(v)}%'))
        prof_g = _owner_profile(self)
        unit_l_g = prof_g.sub_unit_plural
        scope_u_g = prof_g.scope_title
        ax.set_title(f'Proporsi L/P per {unit_l_g} ({scope})', loc='left', fontsize=11.5, fontweight='bold', color=fg, pad=22)
        if legend_done:
            ax.legend(loc='upper left', bbox_to_anchor=(0, 1.06), ncol=2, frameon=False, labelcolor=fg, fontsize=8.5)
        ax.tick_params(colors=secondary, labelsize=8.5)
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_gender_kec.subplots_adjust(left=0.26, right=0.97, top=0.85, bottom=0.11)
        self._set_chart_hover(self.canvas_gender_kec, hover_left)
        self.canvas_gender_kec.draw()

        # Right chart: Diverging active sex ratio (centered at 100)
        self.fig_gender_summary.patch.set_facecolor(bg)
        ax2 = self.ax_gender_summary
        ax2.clear()
        ax2.set_facecolor(bg)
        ax2.grid(False)
        demog = (self.analysis_result or {}).get('demographics') or {}
        d_rows = [r for r in demog.get('per_region', []) if r.get('sex_ratio') is not None]
        if not d_rows:
            for kec, d in pk.items():
                if d.get('pr', 0) > 0:
                    sr_v = d['lk'] / d['pr'] * 100.0
                    d_rows.append(dict(region=kec, sex_ratio=sr_v, female_share=d['pr'] / max(1, d['total_kpu']) * 100.0, status='Wajar', note=''))
        d_rows.sort(key=lambda r: (-r['sex_ratio'], r['region']))
        hover_right = []
        county_sr = (st['tot_lk'] / st['tot_pr'] * 100.0) if st.get('tot_pr', 0) > 0 else None
        if d_rows:
            vals = [r['sex_ratio'] for r in d_rows]
            ax2.axvspan(88, 118, color=grid, alpha=0.22, zorder=0)
            ax2.axvline(100, color=fg, linestyle='-', linewidth=1.0, alpha=0.65, label='Seimbang (100)', zorder=1)
            if county_sr is not None:
                ax2.axvline(county_sr, color=tokens['green'], linestyle='--', linewidth=1.2, label=f"{scope_u_g} {decimal_angka(county_sr, 1)}", zorder=1)
            for idx, r in enumerate(d_rows):
                val = r['sex_ratio']
                col = male_col if val >= 100 else female_col
                edge = tokens['orange'] if r.get('status') != 'Wajar' else 'none'
                lw = 1.8 if r.get('status') != 'Wajar' else 0.0
                b = ax2.barh(idx, val - 100.0, left=100.0, color=col, edgecolor=edge, linewidth=lw, height=0.58, zorder=3)[0]
                m_pct = 100.0 - r['female_share'] if r.get('female_share') is not None else 0.0
                hover_right.append((b, f"{r['region']}\nRasio L/P: {decimal_angka(val, 1)}\nLaki-laki: {decimal_angka(m_pct, 1)}% · Perempuan: {decimal_angka(r.get('female_share', 0.0), 1)}%"))
                dx = 4 if val >= 100 else -4
                ha = 'left' if val >= 100 else 'right'
                ax2.annotate(decimal_angka(val, 1), (val, idx), xytext=(dx, 0), textcoords='offset points',
                             va='center', ha=ha, fontsize=8, color=tokens['orange'] if r.get('status') != 'Wajar' else fg, zorder=4)
            ax2.legend(loc='upper left', bbox_to_anchor=(0, 1.07), ncol=2, frameon=False, labelcolor=fg, fontsize=8)
            ax2.set_yticks(range(len(d_rows)), labels=[r['region'] for r in d_rows])
            ax2.invert_yaxis()
            ax2.set_xlim(min(86.0, min(vals) - 10.0), max(122.0, max(vals) + 10.0))
        ax2.set_title('Rasio jenis kelamin aktif (L per 100 P)', loc='left', fontsize=11, fontweight='bold', color=fg, pad=22)
        ax2.set_xlabel('← Dominan P (<100) | Dominan L (>100) →', fontsize=8, color=secondary)
        ax2.tick_params(colors=secondary, labelsize=8)
        ax2.grid(axis='x', color=grid, linewidth=0.7)
        ax2.set_axisbelow(True)
        for side in ('top', 'right', 'left'):
            ax2.spines[side].set_visible(False)
        ax2.spines['bottom'].set_color(grid)
        self.fig_gender_summary.subplots_adjust(left=0.31, right=0.95, top=0.84, bottom=0.14)
        self._set_chart_hover(self.canvas_gender_summary, hover_right)
        self.canvas_gender_summary.draw()

        if d_rows and st.get('tot_kpu', 0) > 0:
            hi_m = d_rows[0]
            hi_f = d_rows[-1]
            sr_part = f" (rasio {decimal_angka(county_sr, 1)})" if county_sr is not None else ""
            self.lbl_gender_summary_note.setText(
                f"{scope_u_g}: L {decimal_angka(st['tot_lk']/st['tot_kpu']*100, 1)}% · P {decimal_angka(st['tot_pr']/st['tot_kpu']*100, 1)}%"
                f"{sr_part}. Tertinggi P: {hi_f['region'].title()} ({decimal_angka(hi_f['female_share'], 1)}%); "
                f"tertinggi L: {hi_m['region'].title()} (rasio {decimal_angka(hi_m['sex_ratio'], 1)})."
            )

    def _render_growth_charts(self):
        if not self.summary_stats.get('per_kec') or not hasattr(self, 'ax_growth_net'):
            self._draw_empty_axes(
                (getattr(self, 'fig_growth_net', None), getattr(self, 'ax_growth_net', None), getattr(self, 'canvas_growth_net', None)),
                (getattr(self, 'fig_growth_progress', None), getattr(self, 'ax_growth_progress', None), getattr(self, 'canvas_growth_progress', None)),
            )
            return
        st = self.summary_stats
        pk = st['per_kec']
        tokens = get_theme_tokens(self.is_dark_mode)
        bg, fg, secondary, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']
        pos_col = '#10B981' if self.is_dark_mode else '#059669'
        neg_col = '#F43F5E' if self.is_dark_mode else '#DC2626'

        # Left chart: Diverging Net Growth (Baru - TMS) per kecamatan
        rows = []
        for kec, d in pk.items():
            prev = d.get('c3', 0)
            baru = d.get('total_baru', 0)
            tms = d.get('tms_sum', 0)
            net = baru - tms
            pct = (net / prev * 100.0) if prev > 0 else 0.0
            churn = ((baru + tms) / d.get('total_kpu', 1) * 100.0) if d.get('total_kpu', 0) > 0 else 0.0
            rows.append((kec, prev, baru, tms, d.get('total_kpu', 0), net, pct, churn))
        rows.sort(key=lambda r: (-r[5], -(r[2] + r[3]), r[0]))

        self.fig_growth_net.patch.set_facecolor(bg)
        ax1 = self.ax_growth_net
        ax1.clear()
        ax1.set_facecolor(bg)
        ax1.grid(False)
        nets = [r[5] for r in rows]
        cols = [pos_col if v >= 0 else neg_col for v in nets]
        bars = ax1.barh(range(len(rows)), nets, color=cols, height=0.58, zorder=3)
        ax1.axvline(0, color=fg, linewidth=1.0, alpha=0.65, zorder=2)
        ax1.set_yticks(range(len(rows)), labels=[r[0] for r in rows])
        ax1.invert_yaxis()
        lo, hi = min(nets + [0]), max(nets + [0])
        span = max(abs(lo), abs(hi), 5)
        x1_lo = (lo - max(abs(lo) * 1.1, span * 0.62)) if lo < 0 else -span * 0.06
        x1_hi = max(hi + span * 0.62, span * 0.5)
        ax1.set_xlim(x1_lo, x1_hi)
        prof_gr = _owner_profile(self)
        unit_l_gr = prof_gr.sub_unit_plural
        scope_u_gr = prof_gr.scope_title
        ax1.set_title(f'Pertumbuhan bersih per {unit_l_gr} (Baru - TMS)', loc='left', fontsize=11, fontweight='bold', color=fg, pad=10)
        ax1.set_xlabel('Selisih bersih pemilih', fontsize=8.5, color=secondary)
        hover1 = []
        for bar, (kec, prev, baru, tms, aktif, net, pct, _) in zip(bars, rows):
            dx = 4 if net >= 0 else -4
            ha = 'left' if net >= 0 else 'right'
            ax1.annotate(f"{signed_angka(net)} ({decimal_angka(pct, 1, True)}%)",
                         (net, bar.get_y() + bar.get_height() / 2),
                         xytext=(dx, 0), textcoords='offset points', va='center', ha=ha, fontsize=8, color=fg)
            hover1.append((bar, f"{kec}\nAwal: {format_angka(prev)} → Akhir: {format_angka(aktif)}\nBaru: +{format_angka(baru)} · TMS: -{format_angka(tms)}\nBersih: {signed_angka(net)} ({decimal_angka(pct, 2, True)}%)"))
        ax1.tick_params(colors=secondary, labelsize=8.5)
        ax1.grid(axis='x', color=grid, linewidth=0.7)
        ax1.set_axisbelow(True)
        for side in ('top', 'right', 'left'):
            ax1.spines[side].set_visible(False)
        ax1.spines['bottom'].set_color(grid)
        self.fig_growth_net.subplots_adjust(left=0.26, right=0.96, top=0.90, bottom=0.13)
        self._set_chart_hover(self.canvas_growth_net, hover1)
        self.canvas_growth_net.draw()

        # Right chart: Multi-quarter progress per kecamatan if >=2 quarters, else Laju Mutasi ranking
        self.fig_growth_progress.patch.set_facecolor(bg)
        ax2 = self.ax_growth_progress
        ax2.clear()
        ax2.set_facecolor(bg)
        ax2.grid(False)
        history = self._dashboard_history()
        hover2 = []
        multi_note = ''
        def _short_lbl(txt):
            base = (txt or '').split('·')[0].strip()
            return base.replace('Triwulan ', 'TW ').replace('Tahun ', '').strip()
        if len(history) >= 2:
            h0, h1 = history[0], history[-1]
            p_rows = []
            for kec in pk:
                a0 = h0.get('per_kec', {}).get(kec, {}).get('aktif', 0)
                a1 = h1.get('per_kec', {}).get(kec, {}).get('aktif', 0)
                delta = a1 - a0
                pct = (delta / a0 * 100.0) if a0 > 0 else 0.0
                p_rows.append((kec, a0, a1, delta, pct))
            p_rows.sort(key=lambda r: (-r[4], -r[3], r[0]))
            pcts = [r[4] for r in p_rows]
            pcols = [pos_col if v >= 0 else neg_col for v in pcts]
            pbars = ax2.barh(range(len(p_rows)), pcts, color=pcols, height=0.58, zorder=3)
            ax2.axvline(0, color=fg, linewidth=1.0, alpha=0.65, zorder=2)
            ax2.set_yticks(range(len(p_rows)), labels=[r[0] for r in p_rows])
            ax2.invert_yaxis()
            plo, phi = min(pcts + [0.0]), max(pcts + [0.0])
            pspan = max(abs(plo), abs(phi), 0.5)
            x2_lo = (plo - max(abs(plo) * 1.4, pspan * 0.85)) if plo < 0 else -pspan * 0.06
            x2_hi = max(phi + pspan * 0.72, pspan * 0.5)
            ax2.set_xlim(x2_lo, x2_hi)
            ax2.set_title(f"Progres ({_short_lbl(h0.get('label', 'Awal'))} → {_short_lbl(h1.get('label', 'Terbaru'))})",
                          loc='left', fontsize=10.5, fontweight='bold', color=fg, pad=10)
            ax2.set_xlabel('Perubahan kumulatif (%)', fontsize=8.5, color=secondary)
            for bar, (kec, a0, a1, delta, pct) in zip(pbars, p_rows):
                dx = 4 if pct >= 0 else -4
                ha = 'left' if pct >= 0 else 'right'
                ax2.annotate(f"{decimal_angka(pct, 2, True)}% ({signed_angka(delta)})",
                             (pct, bar.get_y() + bar.get_height() / 2),
                             xytext=(dx, 0), textcoords='offset points', va='center', ha=ha, fontsize=7.8, color=fg)
                hover2.append((bar, f"{kec}\n{h0.get('label', 'Awal')}: {format_angka(a0)} → {h1.get('label', 'Terbaru')}: {format_angka(a1)}\nSelisih: {signed_angka(delta)} ({decimal_angka(pct, 2, True)}%)"))
            tot0, tot1 = h0.get('total_kpu', 0), h1.get('total_kpu', 0)
            if tot0 > 0:
                multi_note = f" Progres {len(history)} triwulan: {signed_angka(tot1 - tot0)} pemilih ({decimal_angka((tot1 - tot0) / tot0 * 100, 2, True)}%)."
        else:
            c_rows = sorted(rows, key=lambda r: (-r[7], -(r[2] + r[3]), r[0]))
            churns = [r[7] for r in c_rows]
            avg_churn = ((st.get('tot_baru', 0) + st.get('tot_tms', 0)) / max(1, st.get('tot_kpu', 1))) * 100.0
            cbars = ax2.barh(range(len(c_rows)), churns, color=tokens['blue'], height=0.58, zorder=3)
            ax2.axvline(avg_churn, color=tokens['orange'], linestyle='--', linewidth=1.2, label=f"Rerata {decimal_angka(avg_churn, 2)}%", zorder=2)
            ax2.legend(loc='upper right', frameon=False, labelcolor=fg, fontsize=8)
            ax2.set_yticks(range(len(c_rows)), labels=[r[0] for r in c_rows])
            ax2.invert_yaxis()
            ax2.set_xlim(0, max(churns + [avg_churn, 0.5]) * 1.35)
            ax2.set_title(f'Laju mutasi per {unit_l_gr}', loc='left', fontsize=10.5, fontweight='bold', color=fg, pad=10)
            ax2.set_xlabel('Laju mutasi (%)', fontsize=8.5, color=secondary)
            for bar, (kec, _, baru, tms, aktif, _, _, ch) in zip(cbars, c_rows):
                ax2.annotate(f"{decimal_angka(ch, 2)}%", (ch, bar.get_y() + bar.get_height() / 2),
                             xytext=(4, 0), textcoords='offset points', va='center', fontsize=8, color=fg)
                hover2.append((bar, f"{kec}\nMutasi: {format_angka(baru + tms)} ({format_angka(baru)} baru + {format_angka(tms)} TMS)\nLaju: {decimal_angka(ch, 2)}% dari {format_angka(aktif)} pemilih"))
        ax2.tick_params(colors=secondary, labelsize=8)
        ax2.grid(axis='x', color=grid, linewidth=0.7)
        ax2.set_axisbelow(True)
        for side in ('top', 'right', 'left'):
            ax2.spines[side].set_visible(False)
        ax2.spines['bottom'].set_color(grid)
        self.fig_growth_progress.subplots_adjust(left=0.29, right=0.96, top=0.90, bottom=0.14)
        self._set_chart_hover(self.canvas_growth_progress, hover2)
        self.canvas_growth_progress.draw()

        tot_net = st.get('tot_baru', 0) - st.get('tot_tms', 0)
        tot_pct = (tot_net / st.get('tot_c3', 1) * 100.0) if st.get('tot_c3', 0) else 0.0
        top_g = rows[0] if rows else None
        top_txt = f" Kenaikan tertinggi: {top_g[0].title()} ({signed_angka(top_g[5])}, {decimal_angka(top_g[6], 2, True)}%)." if top_g else ""
        self.lbl_growth_note.setText(
            f"{scope_u_gr} periode ini: {signed_angka(tot_net)} pemilih ({decimal_angka(tot_pct, 2, True)}%).{top_txt}{multi_note}"
        )

    # ──────────────────────────────────────────────────────────────────────────
    # TIMELINE REPOSITORY & MULTI-PERIOD COMPARISON METHODS
    # ──────────────────────────────────────────────────────────────────────────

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
        elif preset == 'Awal dan terbaru':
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
            if hasattr(self, 'comp_cards_widget'):
                self.comp_cards_widget.setVisible(False)
            self._draw_empty_axes(
                (getattr(self, 'fig_comp_growth', None), getattr(self, 'ax_comp_growth', None), getattr(self, 'canvas_comp_growth', None)),
                (getattr(self, 'fig_comp', None), getattr(self, 'ax_comp_trend', None), getattr(self, 'canvas_comp', None)),
                (getattr(self, 'fig_vol_rank', None), getattr(self, 'ax_vol_rank', None), getattr(self, 'canvas_vol_rank', None)),
                (getattr(self, 'fig_vol', None), getattr(self, 'ax_vol_matrix', None), getattr(self, 'canvas_vol', None)),
                message='Buka berkas Sidalih untuk melihat perbandingan',
            )
            return

        slice_data = self.get_active_timeline_slice()
        if hasattr(self, 'lbl_comparison_state'):
            enough = len(slice_data) >= 2
            self.lbl_comparison_state.setText('Perbandingan memakai rentang yang dipilih. Perkiraan bersifat sementara dan memerlukan sedikitnya dua triwulan berurutan.' if enough else
                'Baru satu triwulan tersedia. Tambahkan triwulan lain untuk membandingkan. Tingkat perubahan periode ini dapat dibaca pada tab Perubahan wilayah.')
            self.btn_comparison_add.setVisible(not enough)
            self.comp_cards_widget.setVisible(enough and self.inner_comp_tabs.currentIndex() != 2)
        if len(slice_data) < 2:
            self.table_comp.setRowCount(0)
            self.txt_comp.setPlainText('Perbandingan memerlukan sedikitnya dua triwulan. Pilih periode yang lebih baru setelah data berikutnya tersedia.')
            for name in ('aktif','rate','baru','tms','proj','tps'):
                getattr(self,'kpi_c_'+name).update_metrics('—','Perlu dua triwulan')
            for name in ('fig_comp','fig_comp_growth'):
                figure = getattr(self,name,None)
                if figure:
                    for axis in figure.axes:
                        axis.clear()
                        axis.set_axis_off()
                        axis.text(.5,.5,'Perlu dua triwulan',ha='center',va='center',transform=axis.transAxes)
                    figure.canvas.draw_idle()
            self.render_comp_volatility(slice_data, {}, {}, {})
            return

        try:
            base_data = slice_data[0]
            target_data = slice_data[-1]
            N = len(slice_data)
            projection_ready = self._projection_ready(slice_data)

            # 1. Kalkulasi Delta & Metrik Komparasi (Start vs End)
            d_aktif = target_data['total_kpu'] - base_data['total_kpu']
            pct_growth = (d_aktif / base_data['total_kpu'] * 100) if base_data['total_kpu'] > 0 else 0
            first_q = base_data['sort_key'][0] * 4 + (base_data['sort_key'][1] - 1) // 3
            last_q = target_data['sort_key'][0] * 4 + (target_data['sort_key'][1] - 1) // 3
            cqgr = (((target_data['total_kpu'] / base_data['total_kpu']) ** (1.0 / max(1, last_q - first_q))) - 1.0) * 100 if base_data['total_kpu'] > 0 else 0
            d_baru = target_data['tot_baru'] - base_data['tot_baru']
            d_tms = target_data['tot_tms'] - base_data['tot_tms']
            d_dis = target_data['tot_disabilitas'] - base_data['tot_disabilitas']

            # Per-Kecamatan
            deltas_kec = {}
            critical_count = 0
            critical_kec_list = []

            comp_regions = list(target_data.get('per_kec', {}).keys()) or list(base_data.get('per_kec', {}).keys()) or self._active_region_names()
            for kec in comp_regions:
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

                tps_count = kt.get('tps', 0)
                base_tps = kb.get('tps', 0)
                beban_b = a_base / base_tps if base_tps > 0 else 0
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
            actual_deaths = target_data['tot_meninggal']
            death_gap = expected_deaths - actual_deaths

            # 4. Update 6 KPI Cards Komparasi
            self.kpi_c_aktif.update_metrics(f"{signed_angka(d_aktif)}", f"{decimal_angka(pct_growth, 2, True)}%", f"{decimal_angka(pct_growth, 2, True)}%")
            self.kpi_c_rate.update_metrics(f"{decimal_angka(cqgr, 2, True)}%", "Rerata per triwulan" + (" · ada jeda" if last_q - first_q > N - 1 else ""), "CQGR")
            self.kpi_c_baru.update_metrics(f"{signed_angka(d_baru)}", f"Terkini: {format_angka(target_data['tot_baru'])}", "Inflow")
            self.kpi_c_tms.update_metrics(f"{signed_angka(d_tms)}", f"Terkini: {format_angka(target_data['tot_tms'])}", "Outflow")
            if self._trend_projection_ready(slice_data):
                projection_label = "Moderat" if projection_ready else f"Indikatif · {N} triwulan"
                self.kpi_c_proj.update_metrics(
                    f"{format_angka(proj_mod_1)}", f"Atas: {format_angka(proj_agr_1)}  •  Bawah: {format_angka(proj_kons_1)}", projection_label)
            else:
                self.kpi_c_proj.update_metrics("—", "Perlu 2 triwulan berurutan", "Belum tersedia")
            prof_c = _owner_profile(self)
            unit_short_c = "KAB/KOTA" if prof_c.is_provinsi else "KEC"
            crit_txt = "AMAN" if critical_count == 0 else f"{critical_count} {unit_short_c}"
            self.kpi_c_tps.update_metrics(crit_txt, f"Rerata ≥500: {critical_count} {prof_c.sub_unit_plural}", "Kritis" if critical_count > 0 else "Rata-rata")

            # 5. Render Sub-Tampilan
            self.render_comp_table(base_data, target_data, deltas_kec, d_aktif, d_baru, d_tms, d_dis)
            self.render_comp_charts(slice_data, deltas_kec,
                                    proj_kons_1, proj_mod_1, proj_agr_1,
                                    proj_kons_2, proj_mod_2, proj_agr_2, projection_ready)
            self.render_comp_volatility(slice_data, deltas_kec, base_data, target_data)
            self.render_comp_narrative(slice_data, base_data, target_data, deltas_kec, d_aktif, pct_growth, cqgr, d_baru, d_tms, d_dis,
                                       m, c, r2, proj_kons_1, proj_mod_1, proj_agr_1,
                                       expected_deaths, actual_deaths, death_gap, critical_kec_list, projection_ready)
            if hasattr(self, '_style_region_links'):
                self._style_region_links()

        except Exception as e:
            print(f"Error running comparison analysis: {e}")

    def render_comp_table(self, base, target, deltas_kec, d_aktif, d_baru, d_tms, d_dis):
        comp_regions = list(deltas_kec.keys())
        self.table_comp.setRowCount(len(comp_regions) + 1)
        for ri, kec in enumerate(comp_regions):
            d = deltas_kec[kec]
            pct_str = f"{decimal_angka(d['pct'], 2, True)}%" if d['pct'] != 0 else "0.00%"
            status_str = "Tumbuh (+)" if d['delta_aktif'] > 0 else ("Menyusut (-)" if d['delta_aktif'] < 0 else "Tetap")

            vals = [
                kec, f"{format_angka(d['aktif_base'])}", f"{format_angka(d['aktif_target'])}", f"{signed_angka(d['delta_aktif'])}",
                pct_str, f"{format_angka(d['baru_base'])}", f"{format_angka(d['baru_target'])}", f"{format_angka(d['tms_base'])}",
                f"{format_angka(d['tms_target'])}", f"{format_angka(d['dis_base'])}", f"{format_angka(d['dis_target'])}",
                str(d['tps']), f"{decimal_angka(d['beban_base'], 1)}", f"{decimal_angka(d['beban_target'], 1)}", status_str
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
            "JUMLAH TOTAL", f"{format_angka(base['total_kpu'])}", f"{format_angka(target['total_kpu'])}", f"{signed_angka(d_aktif)}",
            f"{decimal_angka(pct_tot, 2, True)}%", f"{format_angka(base['tot_baru'])}", f"{format_angka(target['tot_baru'])}", f"{format_angka(base['tot_tms'])}",
            f"{format_angka(target['tot_tms'])}", f"{format_angka(base['tot_disabilitas'])}", f"{format_angka(target['tot_disabilitas'])}",
            str(target['tot_tps'] if target['tot_tps'] > 0 else base['tot_tps']),
            f"{decimal_angka(tot_beban_b, 1)}", f"{decimal_angka(tot_beban_t, 1)}", tot_status
        ]
        aligns = [Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*10 + [Qt.AlignCenter, Qt.AlignRight | Qt.AlignVCenter, Qt.AlignRight | Qt.AlignVCenter, Qt.AlignCenter]
        for ci, (v, al) in enumerate(zip(tot_vals, aligns)):
            item = QTableWidgetItem(str(v))
            item.setTextAlignment(al)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            fnt = item.font(); fnt.setBold(True); item.setFont(fnt)
            self.table_comp.setItem(len(comp_regions), ci, item)

        self.table_comp.fit_readable_columns(name_column=0)

    def render_comp_charts(self, slice_data, deltas_kec,
                           proj_kons_1, proj_mod_1, proj_agr_1,
                           proj_kons_2, proj_mod_2, proj_agr_2, projection_ready):
        if hasattr(self, 'lbl_comp_projection_basis'):
            is_limited = self._trend_projection_ready(slice_data) and not projection_ready
            self.lbl_comp_projection_basis.setText(
                f'Indikatif · {len(slice_data)} triwulan' if is_limited else '')
        tokens = get_theme_tokens(self.is_dark_mode)
        bg, fg, secondary, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']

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
        growth_hover = []
        for bar, (name, d_row), value in zip(bars, rows, values):
            growth_hover.append((bar, f"{name}\nPerubahan: {signed_angka(value)} pemilih ({decimal_angka(d_row['pct'], 2, True)}%)"))
            ax.annotate(f'{signed_angka(value)}', (value, bar.get_y() + bar.get_height() / 2),
                        xytext=(4 if value >= 0 else -4, 0), textcoords='offset points',
                        ha='left' if value >= 0 else 'right', va='center', fontsize=9, color=fg)
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(False)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{decimal_angka(value, 0, True)}'))
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_comp_growth.subplots_adjust(left=0.22, right=0.96, top=0.90, bottom=0.10)
        self._set_chart_hover(self.canvas_comp_growth, growth_hover)
        self.canvas_comp_growth.draw()

        # Actual periods are solid; each scenario continues through two future periods.
        ax = self.ax_comp_trend
        ax.clear()
        self.fig_comp.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        actual = [d['total_kpu'] for d in slice_data]
        labels = [f'TW {(d["sort_key"][1] - 1) // 3 + 1}\n{d["sort_key"][0]}'
                  for d in slice_data]
        positions, labels = self._trend_positions(slice_data)
        for start, end in zip(range(len(actual) - 1), range(1, len(actual))):
            if positions[end] - positions[start] == 1:
                ax.plot(positions[start:end + 1], actual[start:end + 1],
                        color='#2563EB', linewidth=2.5)
        ax.scatter(positions, actual, color='#2563EB', label='Aktual', zorder=3)
        for index, value in enumerate(actual):
            ax.annotate(f'{format_angka(value)}', (positions[index], value), xytext=(0, 8),
                        textcoords='offset points', ha='center', fontsize=9, color=fg)
        if self._trend_projection_ready(slice_data):
            n = len(actual)
            projection_x = [positions[-1], positions[-1] + 1, positions[-1] + 2]
            moderate = [actual[-1], proj_mod_1, proj_mod_2]
            upper = [actual[-1], proj_agr_1, proj_agr_2]
            lower = [actual[-1], proj_kons_1, proj_kons_2]
            ax.fill_between(projection_x, lower, upper, color='#94A3B8', alpha=0.16,
                            zorder=1)
            ax.plot(projection_x, moderate, color='#7C3AED', linestyle='--', marker='o',
                    linewidth=2, markersize=5, label=f'Moderat · T+1 {format_angka(proj_mod_1)}', zorder=3)
            ax.plot(projection_x, upper, color='#059669', linestyle=':', marker='^',
                    linewidth=2, markersize=5, label=f'Atas · T+1 {format_angka(proj_agr_1)}', zorder=3)
            ax.plot(projection_x, lower, color='#DC2626', linestyle=':', marker='v',
                    linewidth=2, markersize=5, label=f'Bawah · T+1 {format_angka(proj_kons_1)}', zorder=3)
            labels.extend(['T+1', 'T+2'])
            note = (f'Basis {len(actual)} triwulan · rentang skenario, bukan interval kepercayaan'
                    if not projection_ready else
                    'Proyeksi hingga T+2 · rentang skenario, bukan interval kepercayaan')
        else:
            note = 'Proyeksi memerlukan 2 triwulan berurutan dengan data pemilih valid.'
        ax.set_xticks(range(len(labels)), labels, fontsize=9)
        ax.set_xlabel(note, fontsize=9, color=secondary, labelpad=12)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda value, _: f'{decimal_angka(value, 0)}'))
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
        proxy.app_profile = self._active_profile()
        proxy.summary_stats = self.summary_stats
        vol_data = proxy.calculate_volatility_dataset(slice_data)
        if not vol_data:
            return

        sorted_vol = sorted(
            vol_data.items(),
            key=lambda x: (-x[1]['gross_mutasi'], -x[1]['churn_rate'], x[0]),
        )
        plain_groups = {
            'Q1': 'Mutasi tinggi, naik',
            'Q2': 'Mutasi tinggi, turun',
            'Q3': 'Mutasi rendah, turun',
            'Q4': 'Stabil',
        }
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
            q_label = plain_groups.get(d['q_code'], 'Stabil')
            vals = [
                f"#{rank + 1}", kec, f"{format_angka(d['aktif'])}", f"{format_angka(d['baru'])}",
                f"{format_angka(d['tms'])}", f"{format_angka(d['ubah'])}", f"{format_angka(d['gross_mutasi'])}",
                f"{decimal_angka(d['churn_rate'], 2)}%", f"{decimal_angka(d['net_growth_pct'], 2, True)}%", q_label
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
                    item.setToolTip(f"{q_label} ({d['quadrant']}): {d['quadrant_desc']}")
                self.table_volatility.setItem(rank, ci, item)

        # Row Total
        tot_vals = [
            "—", f"{_owner_profile(self).scope_title.upper()} (RERATA)", f"{format_angka(tot_aktif)}", f"{format_angka(tot_baru)}",
            f"{format_angka(tot_tms)}", f"{format_angka(tot_ubah)}", f"{format_angka(tot_mutasi)}",
            f"{decimal_angka(kab_churn, 2)}%", f"{decimal_angka(kab_net, 2, True)}%", "RERATA DAERAH"
        ]
        aligns = [Qt.AlignCenter, Qt.AlignLeft | Qt.AlignVCenter] + [Qt.AlignRight | Qt.AlignVCenter]*7 + [Qt.AlignCenter]
        for ci, (v, al) in enumerate(zip(tot_vals, aligns)):
            item = QTableWidgetItem(str(v))
            item.setTextAlignment(al)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            fnt = item.font(); fnt.setBold(True); item.setFont(fnt)
            self.table_volatility.setItem(len(sorted_vol), ci, item)

        self.table_volatility.fit_readable_columns()

        tokens = get_theme_tokens(self.is_dark_mode)
        bg, fg, secondary, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']

        ax = self.ax_vol_rank
        ax.clear()
        self.fig_vol_rank.patch.set_facecolor(bg)
        ax.set_facecolor(bg)
        rank_rows = list(reversed(sorted_vol))
        names = [name for name, _ in rank_rows]
        values = [d['churn_rate'] for _, d in rank_rows]
        bars = ax.barh(names, values, color='#D97706', height=0.65)
        ax.axvline(kab_churn, color='#2563EB', linestyle='--', linewidth=1.5,
                   label=f'Kabupaten {decimal_angka(kab_churn, 2)}%')
        ax.set_xlim(0, max(values + [1]) * 1.22)
        ax.set_title('Laju mutasi per kecamatan', loc='left', fontsize=12,
                     fontweight='bold', color=fg, pad=10)
        ax.set_xlabel('(Pemilih baru + TMS) / pemilih aktif', fontsize=9, color=secondary)
        ax.legend(loc='lower right', frameon=False, labelcolor=fg, fontsize=8)
        rank_hover = []
        for bar, (name, d_row), value in zip(bars, rank_rows, values):
            rank_hover.append((bar, f"{name}\nLaju mutasi: {decimal_angka(value, 2)}%\nBaru + TMS: {format_angka(d_row['gross_mutasi'])} pemilih"))
            ax.annotate(f'{decimal_angka(value, 2)}%', (value, bar.get_y() + bar.get_height() / 2),
                        xytext=(4, 0), textcoords='offset points', va='center',
                        color=fg, fontsize=9)
        ax.tick_params(axis='both', colors=secondary, labelsize=9)
        ax.grid(False)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_vol_rank.subplots_adjust(left=0.27, right=0.96, top=0.9, bottom=0.16)
        self._set_chart_hover(self.canvas_vol_rank, rank_hover)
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
            (median_line, f'Ambang laju mutasi: {decimal_angka(median_y, 2)}%\n'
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
                       f'Aktif: {format_angka(d["aktif_prev"])} → {format_angka(d["aktif"])} pemilih\n'
                       f'Perubahan: {signed_angka(d["delta_aktif"])} ({decimal_angka(d["net_growth_pct"], 2, True)}%)\n'
                       f'Mutasi: {format_angka(d["baru"])} baru + {format_angka(d["tms"])} TMS = {format_angka(d["gross_mutasi"])}\n'
                       f'Laju mutasi: {decimal_angka(d["churn_rate"], 2)}% dari pemilih aktif'))
        ax.set_title('Kelompok perubahan per kecamatan', loc='left', fontsize=12,
                     fontweight='bold', color=fg, pad=10)
        ax.set_xlabel('Perubahan pemilih aktif (%)', fontsize=9, color=secondary)
        ax.set_ylabel('Laju mutasi (%)', fontsize=9, color=secondary)
        for x, y, label, alignment, vertical, code in (
            (0.02, 0.96, 'Perubahan tinggi, berkurang', 'left', 'top', 'Q2'),
            (0.98, 0.96, 'Perubahan tinggi, bertambah', 'right', 'top', 'Q1'),
            (0.02, 0.06, 'Perubahan rendah, berkurang', 'left', 'bottom', 'Q3'),
            (0.98, 0.06, 'Perubahan rendah, tetap/bertambah', 'right', 'bottom', 'Q4'),
        ):
            ax.text(x, y, label, transform=ax.transAxes, ha=alignment, va=vertical,
                    fontsize=9, fontweight='bold', color=quadrant_colors[code])
        ax.annotate(f'Ambang {decimal_angka(median_y, 2)}%', (x_limit, median_y),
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
        prof = self._active_profile() if hasattr(self, '_active_profile') else (getattr(self, 'app_profile', None) or default_profile())
        inst_bawaslu = f"Bawaslu {prof.institution_line2}"
        unit_l = prof.sub_unit_plural
        lines = [
            "=" * 92,
            f"             {inst_bawaslu.upper()} | LAPORAN KOMPARASI & ANALISIS PREDIKTIF",
            "             PENGAWASAN DATA PEMILIH BERKELANJUTAN (PDPB) & PROYEKSI PERTUMBUHAN",
            "=" * 92,
            f"WAKTU PENARIKAN     : {tgl}",
            f"RENTANG ANALISIS    : {base['label']} s/d {target['label']} ({len(slice_data)} Periode Pengamatan)",
            f"LEMBAGA PENGAWAS    : {inst_bawaslu} ({prof.division_name or DIVISION_NAME})",
            "FOKUS ANALISIS      : Dinamika Pertumbuhan Wilayah, Deret Waktu, Anomali Kematian, Proyeksi & Beban TPS",
            "=" * 92,
            "",
            "1. RINGKASAN HASIL ANALISIS TIMELINE MULTI-PERIODE",
            "-" * 92,
            "1.1. Rincian Kronologis Periode Teramati:",
        ]
        for idx, d in enumerate(slice_data):
            lines.append(f"     [{idx+1}] {d['label']:<36}: {format_angka(d['total_kpu'])} Pemilih | Baru: {format_angka(d['tot_baru'])} | TMS: {format_angka(d['tot_tms'])}")
        lines += [
            "",
            "1.2. Perubahan Jumlah Pemilih Aktif:",
            f"     Terjadi perubahan bersih sebesar {signed_angka(d_aktif)} pemilih ({decimal_angka(pct_growth, 2, True)}%) dari periode {base['label']}",
            f"     ({format_angka(base['total_kpu'])} pemilih) menuju periode {target['label']} ({format_angka(target['total_kpu'])} pemilih).",
            f"     Laju pertumbuhan rata-rata per langkah (CQGR) tercatat sebesar {decimal_angka(cqgr, 2, True)}%.",
            "",
            "1.3. Dinamika Masuk dan Keluar (Inflow vs Outflow Terkini):",
            f"     - Penambahan Pemilih Baru (Inflow)  : {format_angka(target['tot_baru'])} pemilih",
            f"     - Pengurangan Pemilih TMS (Outflow) : {format_angka(target['tot_tms'])} pemilih",
            f"     - Perubahan Bersih (Net Growth)     : {signed_angka(target['tot_baru'] - target['tot_tms'])} pemilih",
            "",
        ]
        if projection_ready:
            lines += [
                "2. PROYEKSI INDIKATIF PERIODE BERIKUTNYA (OLS)",
                "-" * 92,
                f"     Perkiraan tengah: {format_angka(proj_mod_1)} pemilih; skenario rendah–tinggi: {format_angka(proj_kons_1)}–{format_angka(proj_agr_1)}.",
                f"     Model: y = {decimal_angka(m, 2, True)}x + {decimal_angka(c, 2)}; R² = {decimal_angka(r2, 4)}.",
                "     Rentang skenario berasal dari aturan aplikasi, bukan interval kepercayaan statistik.",
                "",
            ]
        else:
            lines += [
                "2. PROYEKSI PERIODE BERIKUTNYA",
                "-" * 92,
                "     Belum ditampilkan: perlu sedikitnya 2 triwulan berurutan dengan total pemilih valid.",
                "",
            ]
        lines += [
            "3. PENCATATAN TMS MENINGGAL",
            "-" * 92,
            f"3.1. Pembanding asumsi 6,5 per 1.000 per tahun, dibagi empat: ~{format_angka(exp_deaths)}.",
            f"3.2. Realisasi TMS Meninggal Tercatat Sidalih               : {format_angka(actual_deaths)} jiwa",
            "3.3. Pembanding penduduk umum belum tentu sesuai dengan kelompok pemilih.",
            "     Selisihnya tidak menetapkan jumlah pemilih meninggal yang belum dicoret.",
        ]
        lines.append("     Periksa bukti kematian dan cocokkan dengan data pendukung untuk memastikan pencatatan.")

        lines += [
            "",
            "4. ANALISIS BEBAN & RATA-RATA PEMILIH PER TPS (>500 PEMILIH)",
            "-" * 92,
        ]
        if critical_kec_list:
            lines.append(f"PERINGATAN: Ditemukan {len(critical_kec_list)} kecamatan dengan rata-rata pemilih per TPS mencapai acuan pemeriksaan 500:")
            for kec, beban_t, proj_beban, tps_cnt, extra_tps in critical_kec_list:
                detail = f" | Skenario T+1 {decimal_angka(proj_beban, 1)}/TPS" if projection_ready else ""
                lines.append(f"  - {kec:<20}: Beban sekarang {decimal_angka(beban_t, 1)}/TPS{detail} | Tambahan ~{extra_tps} TPS")
        else:
            lines.append("Rata-rata kecamatan berada di bawah acuan 500. Jumlah di masing-masing TPS belum dapat disimpulkan dari rekap ini.")

        lines += [
            "",
            f"5. REKOMENDASI TAKTIS PENGAWASAN {inst_bawaslu.upper()}",
            "-" * 92,
            f"1. Menjadikan {unit_l} dengan laju volatilitas mutasi tertinggi sebagai wilayah yang didahulukan untuk pemeriksaan sampel.",
            "2. Berkoordinasi intensif dengan Dinas Kependudukan dan Pencatatan Sipil terkait sinkronisasi data kematian (akta kematian).",
            "3. Memberikan atensi khusus terhadap wilayah dengan mobilitas penduduk tinggi terkait pemutakhiran elemen data dan pemilih pemula.",
            f"4. Menyiapkan mitigasi restrukturisasi TPS di {unit_l} yang beban TPS-nya mendekati acuan pemeriksaan.",
            "=" * 92,
        ]
        selected = analyze(self.summary_stats, self.extracted_data, slice_data)
        continuity = analysis_sections(selected)[2]
        lines += ['', '6. SAMBUNGAN ANTARTRIWULAN PADA RENTANG YANG DIPILIH', *continuity['notes']]
        lines += [r['period']+' | '+r['region']+' | '+r['status']+' | '+r['detail']
                  for r in selected['continuity'] if r['status']!='Sesuai']
        self.txt_comp.setPlainText(plain_language("\n".join(lines)))

    def export_comp_chart_png(self):
        if not self._can_export():
            return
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
        if not self._can_export():
            return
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
    def _calculate_analysis(self):
        period = self.period_library.active if not self.preview_period else None
        library = self.period_library
        return analyze(self.summary_stats, self.extracted_data, self._dashboard_history(),
            previous_final=library.final_snapshot(previous_period(period)) if period else None,
            baseline_source=library.baseline_sources.get(period),
            forecasts=[r for r in library.forecasts if period and r['origin_period']<=period],
            finals={key:value for key,value in library.finals.items() if period and key<=period},
            revisions=library.finals.get(period, []))

    def _refresh_analysis(self):
        self.analysis_result = self._calculate_analysis()
        for part, (notes, table) in zip(analysis_sections(self.analysis_result), self.analysis_tables):
            notes.setText('\n'.join(part['notes']))
            table.setColumnCount(len(part['headers']))
            table.setHorizontalHeaderLabels(part['headers'])
            rows = part['rows']
            table.setRowCount(len(rows) if rows else 1)
            if not rows:
                rows = [['Belum ada hasil. Lihat keterangan di atas.'] + ['']*(len(part['headers'])-1)]
            for i, values in enumerate(rows):
                for j, value in enumerate(values):
                    item = QTableWidgetItem(str(value))
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    item.setToolTip(str(value))
                    table.setItem(i,j,item)
            header = table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Stretch)
            if len(part['headers']) >= 5:
                for j in (0,1,2):
                    header.setSectionResizeMode(j,QHeaderView.ResizeToContents)
            table.resizeRowsToContents()
            for i in range(table.rowCount()):
                table.setRowHeight(i, min(150,max(44,table.rowHeight(i))))
        self._refresh_analysis_graphs()
        issues = self.analysis_result['quality']
        if issues:
            self.lbl_audit_badge.setText('DATA BELUM LENGKAP' if any(r['status']=='Belum lengkap' for r in issues) else 'PERIKSA ANGKA')
            self._apply_badge_style('danger')

    def _refresh_analysis_graphs(self):
        history = self._dashboard_history()
        for graph in self.analysis_graphs:
            graph.refresh(self.summary_stats, self.analysis_result, history,
                          self.is_dark_mode, self.text_size)

    def _resize_analysis_rows(self):
        index = self.analysis_tabs.currentIndex()
        if index < len(self.analysis_tables):
            table = self.analysis_tables[index][1]
            table.setTextElideMode(Qt.ElideNone)
            metrics = QFontMetrics(table.font())
            for row in range(table.rowCount()):
                height = 44
                for column in range(table.columnCount()):
                    item = table.item(row, column)
                    if item:
                        bounds = metrics.boundingRect(QRect(0, 0, max(30, table.columnWidth(column)-24), 10000),
                                                      Qt.TextWordWrap, item.text())
                        height = max(height, bounds.height()+24)
                table.setRowHeight(row, height)

    def _render_data_quality_alerts(self):
        if not hasattr(self, 'table_quality'):
            return

        result = self.analysis_result or self._calculate_analysis()
        alerts = [(r['status'],r['region'],r['check'],r['detail']) for r in result['quality']]
        self.table_quality.setVisible(bool(alerts))
        self.lbl_quality_scope.setVisible(not alerts)
        self.lbl_quality_scope.setText('Jumlah dan kelengkapan tabel telah diperiksa. Dokumen dan keadaan di lapangan tetap perlu diperiksa.')

        self.lbl_quality_summary.setText(f"{len(alerts)} hal perlu diperiksa" if alerts else "Pemeriksaan dasar selesai")
        self.lbl_quality_summary.setStyleSheet(
            f"font-weight: 700; color: {'#FBBF24' if self.is_dark_mode else '#B45309'};" if alerts
            else f"font-weight: 700; color: {'#34D399' if self.is_dark_mode else '#15803D'};"
        )
        rows = alerts or [("OK", "—", "Jumlah dan kelengkapan", "Tidak ditemukan selisih pada pemeriksaan dasar. Dokumen dan keadaan di lapangan tetap perlu diperiksa.")]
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
        height = self.table_quality.horizontalHeader().height() + sum(self.table_quality.rowHeight(i) for i in range(len(rows))) + 6
        self.table_quality.setFixedHeight(min(156,max(76,height)))

    def _render_narasi_saran(self):
        st = self.summary_stats
        tot_diff  = st.get('tot_diff', 0)
        tot_hasil = st.get('tot_hasil', 0)
        tot_kpu   = st.get('tot_kpu', 0)
        discreps  = st.get('discrepancies', [])
        tgl       = core.format_tanggal_indonesia(include_time=True)
        mode      = self.combo_mode_tahapan.currentText()

        prof = self._active_profile() if hasattr(self, '_active_profile') else (getattr(self, 'app_profile', None) or default_profile())
        inst_bawaslu = f"Bawaslu {prof.institution_line2}"
        unit_l = prof.sub_unit_plural
        lines = [
            "=" * 88,
            f"      SARAN PERBAIKAN & REKOMENDASI PENGAWASAN {inst_bawaslu.upper()}",
            "=" * 88,
            f"Waktu Penarikan Data : {tgl}",
            f"Konteks Pengawasan   : {mode}",
            "-" * 88,
        ]

        if not discreps:
            lines += [
                f"1. HASIL PENCOCOKAN: Tidak ada selisih jumlah pada {unit_l} yang dihitung.",
                "   Kesesuaian jumlah tetap memerlukan pemeriksaan kelengkapan dan bukti pendukung.",
            ]
        else:
            lines += [
                f"1. PERBEDAAN JUMLAH DI {len(discreps)} {prof.sub_unit_label.upper()}:",
                f"   Selisih bersih {prof.scope_lower} {signed_angka(tot_diff)}; jumlah selisih mutlak {format_angka(sum(abs(r[1]) for r in discreps))}.",
                f"   Hasil BA {format_angka(tot_hasil)}; angka pemilih aktif Sidalih KPU {format_angka(tot_kpu)}.\n",
                f"   Rincian sebaran {unit_l}:",
            ]
            for kec, diff, c3, kpu, tms, baru in discreps:
                lines.append(f"   - {kec:<20}: BA Seharusnya {format_angka(c3-tms+baru)} | Sidalih {format_angka(kpu)} | Selisih {signed_angka(diff)}")

            lines += [
                f"\n2. SARAN PERBAIKAN KEPADA {prof.partner_kpu.upper()}:",
                "   a. Melakukan audit by name by address terhadap pemilih yang menjadi sumber selisih.",
                "   b. Memberikan penjelasan tertulis mengenai status data dalam Berita Acara Pleno.",
                "   c. Memastikan data telah disinkronkan sebelum penetapan resmi.",
            ]

        res = getattr(self, 'analysis_result', None) or {}
        tms_scr = res.get('tms_screening') or {}
        tps_cap = res.get('tps_capacity') or {}
        samp = res.get('sampling_plan') or {}
        if tms_scr.get('zero_mortality_regions'):
            lines += [
                f"\n3. SKRINING PENCATATAN KEMATIAN NOL ({tms_scr['zero_mortality_count']} KECAMATAN ≥3.000 PEMILIH):",
                "   Kecamatan dengan 0 kematian tercatat: " + ", ".join(tms_scr['zero_mortality_regions']) + ".",
                "   Rekomendasi: Lakukan pencocokan data kematian bersama Dukcapil dan pemerintah desa/kelurahan.",
            ]
        if tps_cap.get('pemilu_exceeded_count') or tps_cap.get('exceeded_count') or tps_cap.get('approaching_count'):
            pilkada_high = [f"{r['region']} ({decimal_angka(r['average'], 1)}/TPS)" for r in tps_cap.get('rows', []) if (r.get('average') or 0) > 500]
            pemilu_high = [f"{r['region']} ({decimal_angka(r['average'], 1)}/TPS)" for r in tps_cap.get('rows', []) if (r.get('average') or 0) > 300]
            lines += [
                "\n4. PEMANTAUAN KEPADATAN PEMILIH PER TPS (ACUAN PEMILU 300 & PILKADA 500 PEMILIH/TPS):",
                f"   - Tahapan Pilkada (maks. 500/TPS): {len(pilkada_high)} kecamatan melampaui acuan ("
                + (", ".join(pilkada_high[:5]) or "tidak ada")
                + f"), indikasi +{tps_cap.get('pilkada_total_extra_tps', tps_cap.get('total_extra_tps', 0))} TPS.",
                f"   - Tahapan Pemilu (maks. 300/TPS): {len(pemilu_high)} kecamatan melampaui acuan ("
                + (", ".join(pemilu_high[:5]) or "tidak ada")
                + f"), indikasi +{tps_cap.get('pemilu_total_extra_tps', 0)} TPS.",
            ]
        if samp.get('rows'):
            top_samp = samp['rows'][:4]
            lines += [
                f"\n5. RENCANA ALOKASI SAMPEL UJI PETIK LAPANGAN ({samp.get('total_samples', 120)} SAMPEL BERSTRATA):",
                "   Wilayah kuota sampel tertinggi: " + ", ".join(f"{r['region']} ({r['total_sample']} sampel)" for r in top_samp) + ".",
                "   Gunakan tombol 'Rencana Uji Petik' atau 'Surat Saran (.docx)' di atas untuk mengekspor matriks lengkap.",
            ]

        self.txt_narasi.setPlainText(plain_language("\n".join(lines)))

    def _render_laporan_eksekutif(self):
        if not self.summary_stats:
            return

        proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
        proxy.app_profile       = self._active_profile()
        proxy.summary_stats     = self.summary_stats
        proxy.timeline_datasets = self.timeline_datasets
        proxy.analysis_result   = self.analysis_result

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

        periode_label = self.current_period_label()
        proxy.periode_entry      = _Entry(periode_label)
        proxy.combo_mode_tahapan = _Combo(self.combo_mode_tahapan.currentText())
        proxy.txt_laporan        = _Txt()
        proxy.generate_laporan_eksekutif()

        self.txt_laporan.setPlainText(plain_language(proxy.txt_laporan.t))
        self.report_workspace.invalidate()

    # ──────────────────────────────────────────────────────────────────────────
    # ACTION SLOTS (EXPORTS & CLIPBOARD)
    # ──────────────────────────────────────────────────────────────────────────
    def copy_narasi_action(self):
        txt = self.txt_narasi.toPlainText()
        if self.analysis_result:
            txt = analysis_text(self.analysis_result) + '\n\n' + txt
        if txt:
            QApplication.clipboard().setText(txt)
            self.statusBar().showMessage("Narasi saran perbaikan berhasil disalin ke Clipboard!", 4000)

    def copy_laporan_action(self):
        txt = self.txt_laporan.toPlainText()
        if txt:
            QApplication.clipboard().setText(txt)
            self.statusBar().showMessage("Teks Laporan Eksekutif berhasil disalin ke Clipboard!", 4000)

    def export_dashboard_png(self):
        if not self._can_export():
            return
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Grafik Ikhtisar", f"Grafik_Ikhtisar_PDPB_{self._period_filename_tag()}.png", "PNG (*.png)")
        if fn:
            try:
                face = get_theme_tokens(self.is_dark_mode)['card_bg']
                self.fig_dashboard.savefig(fn, dpi=250, bbox_inches='tight', facecolor=face)
                QMessageBox.information(self, "Sukses", f"Gambar dashboard berhasil disimpan:\n{fn}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Gagal menyimpan gambar:\n{e}")

    def export_pdf_action(self):
        self.report_workspace.save_pdf()

    def _report_context(self):
        """Describe the selected source honestly, including reopened or preview data."""
        library = self.period_library
        period = library.active if not self.preview_period else None
        final = library.final_snapshot(period) if period else None
        is_final = bool(final and library.is_final(period) and final['summary'] == self.summary_stats)
        status = 'Final' if is_final else ('Dalam perbaikan' if period in library.reopened else 'Draf')
        return dict(status=status, revision=final['revision'] if is_final else None,
            finalized_at=final['finalized_at'] if is_final else None,
            source_name=Path(self.current_file).name if self.current_file else 'Berkas data periode yang dipilih',
            final_history=[key for key in sorted(library.finals) if period and key <= period and library.is_final(key)])

    def _write_pdf(self, destination, design):
        from report_pdf import export_pdf
        proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
        proxy.app_profile = self._active_profile()
        proxy.summary_stats = self.summary_stats
        history = self._dashboard_history()
        projection = None
        if self._trend_projection_ready(history):
            slope, intercept, _, residual = core.calculate_ols_regression(
                list(range(len(history))), [row['total_kpu'] for row in history])
            projection = self._projection_scenarios(slope, intercept, residual, len(history))
        included_sections = (
            self.report_workspace.selected_sections()
            if hasattr(self.report_workspace, 'selected_sections') else None
        )
        return export_pdf(destination, self.summary_stats, proxy.calculate_volatility_dataset(),
            self.current_period_label(), design, parent=self, history=history, projection=projection,
            non_stage=self.combo_mode_tahapan.currentIndex() == 0, analysis=self._calculate_analysis(),
            report_context=self._report_context(), included_sections=included_sections,
            profile=self._active_profile())


    def export_docx_action(self):
        if not self._can_export():
            return
        p_txt = self._period_filename_tag()
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Laporan Eksekutif Word (.docx)",
            f"Laporan_Analisis_Eksekutif_PDPB_{p_txt}.docx", "Dokumen Word (*.docx)")
        if not fn:
            return

        temp_dir = tempfile.mkdtemp()
        try:
            proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            proxy.app_profile       = self._active_profile()
            proxy.summary_stats     = self.summary_stats
            proxy.timeline_datasets = self._dashboard_history()
            proxy.analysis_result = self._calculate_analysis()
            proxy.require_consecutive_periods = True
            proxy.combo_mode_tahapan = self.combo_mode_tahapan

            class _Entry:
                def __init__(self, txt): self.txt = txt
                def get(self): return self.txt
            proxy.periode_entry = _Entry(self.current_period_label())

            chart_paths, proj_metrics = proxy.generate_report_diagrams(temp_dir)
            proxy._build_python_docx(fn, chart_paths, proj_metrics, self.current_period_label())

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
        if not self._can_export():
            return
        p_txt = self._period_filename_tag()
        fn, _ = QFileDialog.getSaveFileName(self, "Simpan Rekapitulasi Lengkap Excel",
            f"Form_A.DPB3_Lengkap_{p_txt}.xlsx", "Excel Workbook (*.xlsx)")
        if not fn:
            return

        try:
            proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            proxy.app_profile       = self._active_profile()
            proxy.summary_stats     = self.summary_stats
            proxy.extracted_data    = self.extracted_data
            proxy.pemilih_awal_dict = self.pemilih_awal_dict
            proxy.current_file      = self.current_file

            class _Entry:
                def __init__(self, t): self.t = t
                def get(self): return self.t
            proxy.periode_entry = _Entry(self.current_period_label())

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
def _set_windows_app_id():
    if sys.platform == 'win32':
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Bawaslu.RekapPDPB.Desktop")
        except Exception:
            pass


def main():
    _set_windows_app_id()
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    icon = load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    setup_application_fonts()
    configure_matplotlib_theme(dark_mode=False)
    app.setStyleSheet(LIGHT_APPLE_QSS)

    window = MainWindowPDPB()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
