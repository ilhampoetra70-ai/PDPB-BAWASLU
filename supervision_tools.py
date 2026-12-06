"""Modul Instrumen Pengawasan Lanjutan: Uji Petik, Diff Revisi, Catatan Tindak Lanjut, & Generator Surat Saran (.docx)."""
import os
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QApplication, QWidget, QDialog, QDialogButtonBox, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSpinBox, QComboBox, QLineEdit, QTableWidget,
    QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox, QFrame,
    QTabWidget, QStackedWidget, QButtonGroup, QTextEdit
)
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
import numpy as np

from app_style import get_qta_icon, get_theme_tokens, ModernKPICardQt, ReadableTable
from data_analysis import (
    TMS_NAMES, DIS_NAMES, stratified_sampling_plan, number, percent, decimal
)
from app_language import format_angka, signed_angka, decimal_angka, DIVISION_NAME
from app_profile import default_profile
from period_library import period_label


def _resolve_profile(owner=None, profile=None):
    if profile is not None:
        return profile
    if owner is not None and hasattr(owner, '_active_profile'):
        return owner._active_profile()
    return default_profile()


FOLLOWUP_STATUSES = (
    'Belum diperiksa',
    'Sedang klarifikasi KPU',
    'Uji petik lapangan',
    'Sudah ditindaklanjuti',
)


class SamplingPlanDialog(QDialog):
    """Kalkulator & Matriks Alokasi Sampel Uji Petik Lapangan (Stratified Audit Sampling)."""

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.setWindowTitle(f"Rencana Sampel Uji Petik · {owner.current_period_label()}")
        self.resize(980, 620)
        self.current_plan = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        header = QLabel(
            f"<b>Alokasi Sampel Uji Petik Berstrata (Stratified Field Audit Sampling)</b><br>"
            f"<span style='font-size:12px;'>Periode: {owner.current_period_label()} · "
            "Bobot dihitung otomatis dari tingkat prioritas pemeriksaan, volume mutasi (Baru + TMS + Ubah), "
            "penanda 0 kematian tercatat, dan kepadatan TPS (≥500/TPS).</span>"
        )
        header.setWordWrap(True)
        layout.addWidget(header)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("<b>Target Total Sampel Kabupaten:</b>"))
        self.spin_total = QSpinBox()
        self.spin_total.setRange(1, 5000)
        self.spin_total.setSingleStep(5)
        self.spin_total.setValue(120)
        self.spin_total.setKeyboardTracking(False)
        self.spin_total.setSuffix(" responden")
        self.spin_total.valueChanged.connect(self.recalculate)
        ctrl.addWidget(self.spin_total)

        self.lbl_summary = QLabel()
        ctrl.addWidget(self.lbl_summary, 1)

        btn_copy = QPushButton("Salin Matriks")
        btn_copy.clicked.connect(self.copy_table)
        ctrl.addWidget(btn_copy)

        btn_excel = QPushButton("Ekspor Excel (.xlsx)")
        btn_excel.setObjectName("btnSuccess")
        btn_excel.clicked.connect(self.export_excel)
        ctrl.addWidget(btn_excel)

        layout.addLayout(ctrl)

        prof = _resolve_profile(owner=owner)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels([
            prof.sub_unit_label, "Prioritas", "Bobot (%)", "Total Sampel",
            "Sampel Baru", "Sampel TMS", "Sampel Ubah", "Fokus Uji Petik Lapangan"
        ])
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(7, QHeaderView.Stretch)
        layout.addWidget(self.table, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.recalculate()

    def recalculate(self):
        res = self.owner.analysis_result or self.owner._calculate_analysis()
        plan = stratified_sampling_plan(
            self.owner.summary_stats,
            res.get('priorities', []),
            res.get('tms_screening'),
            res.get('tps_capacity'),
            total_samples=self.spin_total.value()
        )
        self.current_plan = plan
        rows = plan.get('rows', [])
        self.lbl_summary.setText(
            f"  Alokasi: <b>{number(plan.get('total_samples', 0))}</b> sampel "
            f"(Baru: <b>{number(plan.get('tot_sample_baru', 0))}</b> · "
            f"TMS: <b>{number(plan.get('tot_sample_tms', 0))}</b> · "
            f"Ubah: <b>{number(plan.get('tot_sample_ubah', 0))}</b>)"
        )
        self.table.setRowCount(len(rows) + 1 if rows else 0)
        for i, r in enumerate(rows):
            vals = [
                r['region'], r['status'], f"{decimal(r['weight_share'])}%",
                str(r['total_sample']), str(r['sample_baru']),
                str(r['sample_tms']), str(r['sample_ubah']), r['focus']
            ]
            for j, val in enumerate(vals):
                it = QTableWidgetItem(val)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if 2 <= j <= 6:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if j == 3:
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                self.table.setItem(i, j, it)
        if rows:
            prof = _resolve_profile(owner=self.owner)
            tot_idx = len(rows)
            totals = [
                f"TOTAL {prof.scope_title.upper()}", f"{len(rows)} {prof.sub_unit_label}", "100,0%",
                str(plan['total_samples']), str(plan['tot_sample_baru']),
                str(plan['tot_sample_tms']), str(plan['tot_sample_ubah']),
                "Distribusi sampel berstrata proporsional risiko & mutasi"
            ]
            for j, val in enumerate(totals):
                it = QTableWidgetItem(val)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                f = it.font()
                f.setBold(True)
                it.setFont(f)
                if 2 <= j <= 6:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(tot_idx, j, it)

    def copy_table(self):
        lines = ['\t'.join(self.table.horizontalHeaderItem(c).text() for c in range(self.table.columnCount()))]
        for r in range(self.table.rowCount()):
            lines.append('\t'.join(self.table.item(r, c).text() if self.table.item(r, c) else '' for c in range(self.table.columnCount())))
        QApplication.clipboard().setText('\n'.join(lines))
        self.owner.statusBar().showMessage("Matriks sampel uji petik disalin ke clipboard.", 5000)

    def export_excel(self):
        fn, _ = QFileDialog.getSaveFileName(
            self, "Simpan Lembar Kerja Uji Petik (.xlsx)",
            f"Rencana_Uji_Petik_PDPB_{self.owner._period_filename_tag()}.xlsx",
            "Excel Workbook (*.xlsx)"
        )
        if not fn:
            return
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Alokasi Uji Petik"
            ws.append([f"MATRIKS RENCANA SAMPEL UJI PETIK PENGAWASAN PDPB — {self.owner.current_period_label().upper()}"])
            ws["A1"].font = Font(bold=True, size=12)
            prof = _resolve_profile(owner=self.owner)
            ws.append([f"{prof.institution_short} · {prof.division_name}"])
            ws.append([])
            headers = [self.table.horizontalHeaderItem(c).text() for c in range(self.table.columnCount())]
            ws.append(headers)
            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=4, column=col_idx)
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="0F2C59")
                cell.alignment = Alignment(horizontal="center")
            for r in range(self.table.rowCount()):
                row_vals = [self.table.item(r, c).text() if self.table.item(r, c) else '' for c in range(self.table.columnCount())]
                ws.append(row_vals)
            wb.save(fn)
            QMessageBox.information(self, "Tersimpan", f"Lembar kerja uji petik berhasil disimpan:\n{fn}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal menyimpan", str(exc))


class DistrictNotesDialog(QDialog):
    """Dialog Matriks Catatan Pengawasan & Status Tindak Lanjut per Kecamatan."""

    def __init__(self, owner, initial_region=None):
        super().__init__(owner)
        self.owner = owner
        self.period = owner._active_period_key() if hasattr(owner, '_active_period_key') else (owner.period_library.active or 'preview')
        self.setWindowTitle(f"Catatan & Status Tindak Lanjut · {owner.current_period_label()}")
        self.resize(900, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        prof = _resolve_profile(owner=owner)
        self.unit_label = prof.sub_unit_label
        self.unit_plural = prof.sub_unit_plural
        info = QLabel(
            f"<b>Catatan Pengawasan & Status Tindak Lanjut {self.unit_label} ({owner.current_period_label()})</b><br>"
            "<span style='font-size:12px;'>Simpan status hasil klarifikasi KPU, referensi Berita Acara (BA), "
            f"dan temuan lapangan tiap {self.unit_plural}. Tersimpan otomatis di pustaka periode dan disertakan pada Surat Saran.</span>"
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        regions = list(owner.summary_stats.get('per_kec', {}).keys())
        self.table = QTableWidget(len(regions), 5)
        self.table.setHorizontalHeaderLabels([
            self.unit_label, "Prioritas Sistem", "Status Tindak Lanjut", "Nomor BA / Surat", "Catatan Hasil Pengawasan"
        ])
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)

        priorities = {r['region']: r['status'] for r in (owner.analysis_result or {}).get('priorities', [])}
        self.combos = {}
        self.regions = regions
        for i, name in enumerate(regions):
            saved = owner.period_library.get_district_note(self.period, name)
            it_name = QTableWidgetItem(name)
            it_name.setFlags(it_name.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(i, 0, it_name)

            it_prio = QTableWidgetItem(priorities.get(name, 'Pemantauan rutin'))
            it_prio.setFlags(it_prio.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(i, 1, it_prio)

            combo = QComboBox()
            combo.addItems(list(FOLLOWUP_STATUSES))
            idx = combo.findText(saved.get('status', 'Belum diperiksa'))
            combo.setCurrentIndex(max(0, idx))
            self.table.setCellWidget(i, 2, combo)
            self.combos[name] = combo

            it_ba = QTableWidgetItem(saved.get('ba_ref', ''))
            self.table.setItem(i, 3, it_ba)

            it_note = QTableWidgetItem(saved.get('note', ''))
            self.table.setItem(i, 4, it_note)

            if initial_region and name == initial_region:
                self.table.selectRow(i)

        layout.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_cancel = QPushButton("Batal")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("Simpan Catatan Pengawasan")
        btn_save.setObjectName("btnPrimary")
        btn_save.clicked.connect(self.save_notes)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)
        layout.addLayout(btn_row)

    def save_notes(self):
        try:
            notes_map = {}
            for i, name in enumerate(self.regions):
                status = self.combos[name].currentText()
                ba_ref = self.table.item(i, 3).text().strip() if self.table.item(i, 3) else ''
                note = self.table.item(i, 4).text().strip() if self.table.item(i, 4) else ''
                notes_map[name] = (status, note, ba_ref)
            self.owner.period_library.set_district_notes_bulk(self.period, notes_map)
            self.owner.statusBar().showMessage(f"Catatan tindak lanjut {self.unit_plural} berhasil disimpan.", 6000)
            self.accept()
        except Exception as exc:
            QMessageBox.critical(self, "Gagal menyimpan catatan", str(exc))


class RevisionDiffDialog(QDialog):
    """Perbandingan Side-by-Side (Visual Diff) antar 2 revisi berkas atau 2 arsip periode."""

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.setWindowTitle("Perbandingan Rincian Dua Sumber / Revisi (Visual Diff)")
        self.resize(1040, 640)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        self._source_cache = {}
        self.sources = self._collect_sources()
        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Sumber A (Awal):</b>"))
        self.combo_a = QComboBox()
        for label, _ in self.sources:
            self.combo_a.addItem(label)
        top.addWidget(self.combo_a, 1)

        top.addWidget(QLabel("<b>Sumber B (Pembanding):</b>"))
        self.combo_b = QComboBox()
        for label, _ in self.sources:
            self.combo_b.addItem(label)
        if len(self.sources) >= 2:
            self.combo_a.setCurrentIndex(max(0, len(self.sources) - 2))
            self.combo_b.setCurrentIndex(len(self.sources) - 1)
        top.addWidget(self.combo_b, 1)

        top.addWidget(QLabel("<b>Tabel:</b>"))
        self.combo_table = QComboBox()
        self.combo_table.addItems(["Pemilih Aktif & TPS", "Rincian TMS (8 Kategori)", "Pemilih Baru & Ubah Data", "Disabilitas (6 Ragam)"])
        top.addWidget(self.combo_table)

        btn_copy = QPushButton("Salin Diff")
        btn_copy.clicked.connect(self.copy_diff)
        top.addWidget(btn_copy)
        layout.addLayout(top)

        self.lbl_diff_summary = QLabel()
        self.lbl_diff_summary.setWordWrap(True)
        layout.addWidget(self.lbl_diff_summary)

        self.table = QTableWidget()
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.combo_a.currentIndexChanged.connect(self.render_diff)
        self.combo_b.currentIndexChanged.connect(self.render_diff)
        self.combo_table.currentIndexChanged.connect(self.render_diff)
        self.render_diff()

    def _collect_sources(self):
        items = []
        lib = self.owner.period_library
        for period in sorted(lib.finals):
            for final in lib.finals[period]:
                lbl = f"{period_label(period)} · Final v{final['revision']}"
                items.append((lbl, final['extracted_data']))
        for rec in sorted(lib.records, key=lambda r: (r['period'], r['revision'])):
            if lib.status(rec) == 'Siap':
                lbl = f"{period_label(rec['period'])} · Draf {rec['revision']} ({os.path.basename(rec['path'])})"
                items.append((lbl, {'__lazy_path__': rec['path']}))
        if not items and self.owner.extracted_data:
            items.append((f"{self.owner.current_period_label()} (Aktif)", self.owner.extracted_data))
        return items

    def _resolve_source_data(self, entry_data):
        if isinstance(entry_data, dict) and '__lazy_path__' in entry_data:
            path = entry_data['__lazy_path__']
            if path in self._source_cache:
                return self._source_cache[path]
            try:
                _, ext = self.owner._read_period_source(path)
            except Exception:
                ext = {}
            self._source_cache[path] = ext
            return ext
        return entry_data or {}

    def render_diff(self):
        if not self.sources:
            self.lbl_diff_summary.setText("Belum ada berkas sumber untuk dibandingkan.")
            return
        prof = _resolve_profile(owner=self.owner)
        unit_lbl = prof.sub_unit_label
        unit_pl = prof.sub_unit_plural
        label_a, raw_a = self.sources[self.combo_a.currentIndex()]
        label_b, raw_b = self.sources[self.combo_b.currentIndex()]
        data_a = self._resolve_source_data(raw_a)
        data_b = self._resolve_source_data(raw_b)
        mode = self.combo_table.currentIndex()
        regions = sorted(set(data_a.get('aktif', {})) | set(data_b.get('aktif', {})))
        if mode == 0:
            fields = [('TPS', 'tps'), ('Laki-laki', 'lk'), ('Perempuan', 'pr'), ('Total Aktif', 'total')]
            headers = [unit_lbl] + [f"{lbl} (A / B / Δ)" for lbl, _ in fields]
            rows = []
            changed_regions = 0
            for reg in regions:
                ra, rb = data_a.get('aktif', {}).get(reg, {}), data_b.get('aktif', {}).get(reg, {})
                row_cells = [(reg, 0)]
                has_diff = False
                for _, key in fields:
                    va, vb = ra.get(key, 0), rb.get(key, 0)
                    d = vb - va
                    if d != 0:
                        has_diff = True
                    row_cells.append((f"{format_angka(va)} → {format_angka(vb)} ({signed_angka(d) if d else '0'})", d))
                if has_diff:
                    changed_regions += 1
                rows.append(row_cells)
        elif mode == 1:
            headers = [unit_lbl] + [f"{name} (Δ)" for name in TMS_NAMES] + ['Total TMS (A → B / Δ)']
            rows = []
            changed_regions = 0
            for reg in regions:
                ra = data_a.get('tms', {}).get(reg, [0]*9)
                rb = data_b.get('tms', {}).get(reg, [0]*9)
                row_cells = [(reg, 0)]
                has_diff = False
                for i in range(8):
                    va = ra[i] if i < len(ra) else 0
                    vb = rb[i] if i < len(rb) else 0
                    d = vb - va
                    if d != 0:
                        has_diff = True
                    row_cells.append((f"{format_angka(vb)} ({signed_angka(d)})" if d else f"{format_angka(vb)}", d))
                ta, tb = sum(ra[:8]), sum(rb[:8])
                dt = tb - ta
                if dt != 0:
                    has_diff = True
                row_cells.append((f"{format_angka(ta)} → {format_angka(tb)} ({signed_angka(dt) if dt else '0'})", dt))
                if has_diff:
                    changed_regions += 1
                rows.append(row_cells)
        elif mode == 2:
            fields = [('Baru Lk', 'baru_lk'), ('Baru Pr', 'baru_pr'), ('Total Baru', 'total_baru'),
                      ('Ubah Lk', 'ubah_lk'), ('Ubah Pr', 'ubah_pr'), ('Total Ubah', 'total_ubah')]
            headers = [unit_lbl] + [f"{lbl} (A → B / Δ)" for lbl, _ in fields]
            rows = []
            changed_regions = 0
            for reg in regions:
                ra = data_a.get('baru_ubah', {}).get(reg, {})
                rb = data_b.get('baru_ubah', {}).get(reg, {})
                row_cells = [(reg, 0)]
                has_diff = False
                for _, key in fields:
                    va, vb = ra.get(key, 0), rb.get(key, 0)
                    d = vb - va
                    if d != 0:
                        has_diff = True
                    row_cells.append((f"{format_angka(va)} → {format_angka(vb)} ({signed_angka(d) if d else '0'})", d))
                if has_diff:
                    changed_regions += 1
                rows.append(row_cells)
        else:
            headers = [unit_lbl] + [f"{name} (Δ)" for name in DIS_NAMES] + ['Total Disabilitas (A → B / Δ)']
            rows = []
            changed_regions = 0
            for reg in regions:
                ra = data_a.get('disabilitas', {}).get(reg, [0]*7)
                rb = data_b.get('disabilitas', {}).get(reg, [0]*7)
                row_cells = [(reg, 0)]
                has_diff = False
                for i in range(6):
                    va = ra[i] if i < len(ra) else 0
                    vb = rb[i] if i < len(rb) else 0
                    d = vb - va
                    if d != 0:
                        has_diff = True
                    row_cells.append((f"{format_angka(vb)} ({signed_angka(d)})" if d else f"{format_angka(vb)}", d))
                ta, tb = sum(ra[:6]), sum(rb[:6])
                dt = tb - ta
                if dt != 0:
                    has_diff = True
                row_cells.append((f"{format_angka(ta)} → {format_angka(tb)} ({signed_angka(dt) if dt else '0'})", dt))
                if has_diff:
                    changed_regions += 1
                rows.append(row_cells)

        self.lbl_diff_summary.setText(
            f"Membandingkan <b>{label_a}</b> dengan <b>{label_b}</b> · "
            f"Ditemukan perubahan angka pada <b>{changed_regions}</b> dari {len(regions)} {unit_pl}."
        )
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(rows))
        for r_idx, row_cells in enumerate(rows):
            for c_idx, (txt, delta) in enumerate(row_cells):
                it = QTableWidgetItem(txt)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if c_idx > 0:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if delta > 0:
                    it.setForeground(QColor('#10B981' if self.owner.is_dark_mode else '#047857'))
                    f = it.font(); f.setBold(True); it.setFont(f)
                elif delta < 0:
                    it.setForeground(QColor('#F43F5E' if self.owner.is_dark_mode else '#BE123C'))
                    f = it.font(); f.setBold(True); it.setFont(f)
                self.table.setItem(r_idx, c_idx, it)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        if len(headers) > 1:
            self.table.horizontalHeader().setSectionResizeMode(len(headers) - 1, QHeaderView.Stretch)

    def copy_diff(self):
        lines = ['\t'.join(self.table.horizontalHeaderItem(c).text() for c in range(self.table.columnCount()))]
        for r in range(self.table.rowCount()):
            lines.append('\t'.join(self.table.item(r, c).text() if self.table.item(r, c) else '' for c in range(self.table.columnCount())))
        QApplication.clipboard().setText('\n'.join(lines))
        self.owner.statusBar().showMessage("Tabel perbandingan (diff) disalin ke clipboard.", 5000)


def _set_kop_cell_borders(cell, *, bottom_rule=False):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tc_pr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement('w:tcBorders')
    for edge in ('top', 'left', 'right', 'insideH', 'insideV'):
        el = OxmlElement(f'w:{edge}')
        el.set(qn('w:val'), 'none')
        borders.append(el)
    bot = OxmlElement('w:bottom')
    if bottom_rule:
        bot.set(qn('w:val'), 'single')
        bot.set(qn('w:sz'), '18')
        bot.set(qn('w:space'), '4')
        bot.set(qn('w:color'), '0F2C59')
    else:
        bot.set(qn('w:val'), 'none')
    borders.append(bot)
    tc_pr.append(borders)


def build_saran_perbaikan_docx(destination, summary, analysis_result, period_label_text, mode_text,
                               district_notes=None, profile=None):
    """Membangun dokumen resmi Draf Surat Saran Perbaikan / Imbauan Bawaslu beserta Lampiran Matriks Uji Petik (.docx)."""
    import docx
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL

    prof = _resolve_profile(profile=profile)
    unit_label = prof.sub_unit_label
    unit_l = prof.sub_unit_plural
    scope_title = prof.scope_title
    scope_upper = scope_title.upper()
    scope_lower = prof.scope_lower
    inst_line2_upper = (prof.institution_line2 or 'Kabupaten Tojo Una-Una').upper()
    inst_bawaslu = f"Bawaslu {prof.institution_line2 or 'Kabupaten Tojo Una-Una'}"
    div_name = prof.division_name or DIVISION_NAME
    office_addr = (prof.office_address or '').strip()
    letter_code = (prof.letter_code or 'K.ST').strip()
    partner_kpu = prof.partner_kpu or f"KPU {prof.institution_line2 or 'Kabupaten Tojo Una-Una'}"
    sig_city = prof.signing_city or 'Ampana'

    doc = docx.Document()
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.8)

    style = doc.styles['Normal']
    style.font.name = 'Arial'
    style.font.size = Pt(10.5)

    # Kop Surat Resmi Bawaslu (2 kolom: logo polos + teks lembaga dinamis)
    kop_tbl = doc.add_table(rows=1, cols=2)
    kop_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    kop_tbl.autofit = False
    logo_cell, text_cell = kop_tbl.rows[0].cells
    logo_cell.width = Inches(1.05)
    text_cell.width = Inches(5.75)
    logo_cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    text_cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    _set_kop_cell_borders(logo_cell, bottom_rule=True)
    _set_kop_cell_borders(text_cell, bottom_rule=True)

    logo_p = logo_cell.paragraphs[0]
    logo_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    logo_p.paragraph_format.space_before = Pt(0)
    logo_p.paragraph_format.space_after = Pt(4)
    emblem_path = Path(__file__).resolve().parent / 'report_assets' / 'logo-bawaslu-emblem.png'
    if emblem_path.is_file():
        logo_p.add_run().add_picture(str(emblem_path), width=Inches(0.82))

    kop = text_cell.paragraphs[0]
    kop.alignment = WD_ALIGN_PARAGRAPH.CENTER
    kop.paragraph_format.space_before = Pt(0)
    kop.paragraph_format.space_after = Pt(4)
    r1 = kop.add_run(f"BADAN PENGAWAS PEMILIHAN UMUM\n{inst_line2_upper}\n")
    r1.bold = True
    r1.font.size = Pt(12.5)
    r1.font.color.rgb = RGBColor(15, 44, 89)
    r2_text = f"{div_name}\n{office_addr}" if office_addr else div_name
    r2 = kop.add_run(r2_text)
    r2.font.size = Pt(9.5)

    spacer_p = doc.add_paragraph()
    spacer_p.paragraph_format.space_before = Pt(2)
    spacer_p.paragraph_format.space_after = Pt(4)

    discreps = summary.get('discrepancies', [])
    jenis_dok = "SARAN PERBAIKAN" if discreps else "IMBAUAN DAN HASIL PENGAWASAN"
    now_str = datetime.now().strftime("%d-%m-%Y")

    meta_p = doc.add_paragraph()
    meta_p.add_run(f"Nomor     : ___/PM.00.02/{letter_code}/{datetime.now().strftime('%m/%Y')}\n").bold = False
    meta_p.add_run("Sifat     : Penting\n")
    meta_p.add_run("Lampiran  : 1 (satu) berkas matriks pengawasan & uji petik\n")
    r_hal = meta_p.add_run(f"Perihal   : {jenis_dok.title()} Pengawasan Data Pemilih Berkelanjutan ({period_label_text})")
    r_hal.bold = True

    tujuan = doc.add_paragraph()
    tujuan.add_run(f"Kepada Yth.\nKetua {partner_kpu}\ndi -\n    {sig_city}")

    p_intro = doc.add_paragraph(
        f"Dalam rangka melaksanakan tugas pengawasan Pemutakhiran Data Pemilih Berkelanjutan (PDPB) "
        f"pada {period_label_text} ({mode_text}), {inst_bawaslu} telah melakukan pencocokan "
        f"rekapitulasi, pemeriksaan kelengkapan elemen tabel, analisis beban TPS, serta skrining demografis "
        f"terhadap data Sidalih {partner_kpu} dengan rincian hasil sebagai berikut:"
    )
    p_intro.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 1. Ringkasan Angka Wilayah Induk
    h1 = doc.add_paragraph()
    h1.add_run(f"I. RINGKASAN PENCOCOKAN REKAPITULASI {scope_upper}").bold = True
    bullets_1 = [
        f"Pemilih Awal (Acuan C3): {format_angka(summary.get('tot_c3', 0))} pemilih",
        f"Penambahan Pemilih Baru: {format_angka(summary.get('tot_baru', 0))} pemilih",
        f"Pencoretan Pemilih TMS: {format_angka(summary.get('tot_tms', 0))} pemilih (Meninggal: {format_angka(summary.get('tot_meninggal', 0))}, Pindah: {format_angka(summary.get('tot_pindah', 0))}, Ganda: {format_angka(summary.get('tot_ganda', 0))})",
        f"Perbaikan Elemen Data: {format_angka(summary.get('tot_ubah', 0))} pemilih",
        f"Hasil Hitung Pengawasan (Awal - TMS + Baru): {format_angka(summary.get('tot_hasil', 0))} pemilih",
        f"Pemilih Aktif Tercatat Sidalih KPU: {format_angka(summary.get('tot_kpu', 0))} pemilih ({format_angka(summary.get('tot_tps', 0))} TPS; Disabilitas: {format_angka(summary.get('tot_dis_cats', [0]*7)[6])})",
        f"Status Rekonsiliasi: {'Terdapat selisih pada ' + str(len(discreps)) + ' ' + unit_l if discreps else 'Jumlah agregat cocok di seluruh ' + unit_l + ' (tetap memerlukan uji petik dokumen pendukung)'}."
    ]
    for b in bullets_1:
        doc.add_paragraph(b, style='List Bullet')

    # 2. Temuan Analitik (Zero Mortality, TPS Capacity, Demografi)
    h2 = doc.add_paragraph()
    h2.add_run("II. TEMUAN ANALISIS PENGAWASAN & PRIORITAS PEMERIKSAAN").bold = True

    tms_scr = (analysis_result or {}).get('tms_screening') or {}
    tps_cap = (analysis_result or {}).get('tps_capacity') or {}
    demog = (analysis_result or {}).get('demographics') or {}

    if tms_scr.get('zero_mortality_regions'):
        doc.add_paragraph(
            f"Skrining Kematian Nol (Zero-Mortality): Terdapat {tms_scr['zero_mortality_count']} {unit_l} berpenduduk ≥3.000 pemilih "
            f"dengan 0 (nol) pencoretan pemilih meninggal dunia pada periode ini, yaitu: "
            f"{', '.join(tms_scr['zero_mortality_regions'])}. Diperlukan koordinasi sinkronisasi akta kematian bersama Dukcapil dan instansi terkait.",
            style='List Bullet'
        )
    p_exc = tps_cap.get('pemilu_exceeded_count', 0)
    k_exc = tps_cap.get('pilkada_exceeded_count', tps_cap.get('exceeded_count', 0))
    if p_exc or k_exc or tps_cap.get('approaching_count'):
        high_pemilu = [f"{r['region']} ({decimal(r['average'])}/TPS)" for r in tps_cap.get('rows', []) if (r.get('average') or 0) > 300]
        high_pilkada = [f"{r['region']} ({decimal(r['average'])}/TPS)" for r in tps_cap.get('rows', []) if (r.get('average') or 0) >= 500]
        p_extra = tps_cap.get('pemilu_total_extra_tps', 0)
        k_extra = tps_cap.get('pilkada_total_extra_tps', tps_cap.get('total_extra_tps', 0))
        detail_parts = []
        if high_pemilu:
            detail_parts.append(f"melampaui acuan Pemilu 300 pemilih/TPS: {', '.join(high_pemilu)} (indikasi +{p_extra} TPS)")
        if high_pilkada:
            detail_parts.append(f"melampaui acuan Pilkada 500 pemilih/TPS: {', '.join(high_pilkada)} (indikasi +{k_extra} TPS)")
        elif tps_cap.get('approaching_count'):
            near_pilkada = [f"{r['region']} ({decimal(r['average'])}/TPS)" for r in tps_cap.get('rows', []) if 450 <= (r.get('average') or 0) < 500]
            if near_pilkada:
                detail_parts.append(f"mendekati acuan Pilkada 500 pemilih/TPS: {', '.join(near_pilkada)}")
        if detail_parts:
            doc.add_paragraph(
                f"Analisis Kepadatan Pemilih per TPS: {unit_label} dengan rata-rata pemilih {'; '.join(detail_parts)}.",
                style='List Bullet'
            )
    if demog.get('county_sex_ratio') is not None:
        doc.add_paragraph(
            f"Profil Demografi Pemilih Aktif: Rasio jenis kelamin tingkat {scope_lower} tercatat {decimal(demog['county_sex_ratio'])} "
            f"laki-laki per 100 perempuan (proporsi perempuan {percent(demog['county_female_share'])}).",
            style='List Bullet'
        )

    # 3. Tabel Prioritas & Alokasi Sampel Uji Petik
    h3 = doc.add_paragraph()
    h3.add_run(f"III. MATRIKS PRIORITAS PEMERIKSAAN & RENCANA SAMPEL UJI PETIK {unit_label.upper()}").bold = True

    plan = (analysis_result or {}).get('sampling_plan') or stratified_sampling_plan(
        summary, (analysis_result or {}).get('priorities', []), tms_scr, tps_cap
    )
    p_rows = plan.get('rows', [])
    table = doc.add_table(rows=1, cols=7)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = 'Table Grid'
    hdr_cells = table.rows[0].cells
    for idx, text in enumerate([unit_label, "Status Pemeriksaan", "Sampel Total", "Baru", "TMS", "Ubah", "Fokus Pemeriksaan & Tindak Lanjut"]):
        hdr_cells[idx].text = text
        for run in hdr_cells[idx].paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)

    notes_map = district_notes or {}
    for r in p_rows:
        row_cells = table.add_row().cells
        d_note = notes_map.get(r['region'], {})
        note_suffix = f" [Status: {d_note.get('status')}; {d_note.get('note')}]" if d_note.get('note') or d_note.get('status') not in (None, '', 'Belum diperiksa') else ""
        vals = [
            r['region'], r['status'], str(r['total_sample']),
            str(r['sample_baru']), str(r['sample_tms']), str(r['sample_ubah']),
            r['focus'] + note_suffix
        ]
        for idx, val in enumerate(vals):
            row_cells[idx].text = val
            for run in row_cells[idx].paragraphs[0].runs:
                run.font.size = Pt(8.5)

    doc.add_paragraph()
    sign = doc.add_paragraph()
    sign.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    sign.add_run(f"{sig_city}, {now_str}\nBADAN PENGAWAS PEMILIHAN UMUM\n{inst_line2_upper}\n\n\n\n").bold = True
    sign.add_run("____________________________________\nKetua / Koordinator Divisi")

    doc.save(destination)


class UjiPetikPage(QWidget):
    """Halaman penuh khusus Uji Petik, Skrining Demografi, Anomali TMS, & Kepadatan TPS (Grafik + Tabel)."""

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.summary = {}
        self.result = {}
        self.current_plan = {}
        self.dark = False
        self.note_combos = {}
        self.note_regions = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # 1. Top Control Toolbar
        bar = QFrame()
        bar.setObjectName("dashboardToolbar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        bl.setSpacing(10)

        bl.addWidget(QLabel("<b>Uji Petik & Skrining Lapangan</b>"))
        bl.addWidget(QLabel("Target sampel:"))
        self.spin_total = QSpinBox()
        self.spin_total.setRange(1, 5000)
        self.spin_total.setSingleStep(5)
        self.spin_total.setValue(120)
        self.spin_total.setKeyboardTracking(False)
        self.spin_total.setSuffix(" responden")
        self.spin_total.setToolTip("Ketik jumlah sampel yang diinginkan (1 s.d. 5.000), lalu tekan Enter.")
        self.spin_total.valueChanged.connect(self._recalc_sampling_only)
        bl.addWidget(self.spin_total)
        bl.addStretch()

        self.btn_copy = QPushButton("  Salin Tabel")
        self.btn_copy.setIcon(get_qta_icon("fa5s.copy", "#64748B"))
        self.btn_copy.clicked.connect(self.copy_active_table)
        bl.addWidget(self.btn_copy)

        self.btn_excel = QPushButton("  Ekspor Excel")
        self.btn_excel.setIcon(get_qta_icon("fa5s.file-excel", "#FFFFFF"))
        self.btn_excel.setObjectName("btnSuccess")
        self.btn_excel.clicked.connect(self.export_sampling_excel)
        bl.addWidget(self.btn_excel)

        self.btn_surat = QPushButton("  Surat Saran (.docx)")
        self.btn_surat.setIcon(get_qta_icon("fa5s.file-word", "#FFFFFF"))
        self.btn_surat.setObjectName("btnPrimary")
        self.btn_surat.clicked.connect(owner.export_saran_letter_action)
        bl.addWidget(self.btn_surat)
        root.addWidget(bar)

        # 2. 4 Compact KPI Summary Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_sampel = ModernKPICardQt("Kuota Uji Petik", "—", "Baru · TMS · Ubah", "fa5s.clipboard-check", "#DBEAFE", "#2563EB")
        self.kpi_zero   = ModernKPICardQt("0 Kematian Tercatat", "—", "Kecamatan ≥3.000 pemilih", "fa5s.heartbeat", "#FEE2E2", "#DC2626")
        self.kpi_tps    = ModernKPICardQt("Beban TPS (300 / 500)", "—", "Indikasi penataan TPS", "fa5s.map-marker-alt", "#FEF3C7", "#D97706")
        self.kpi_gender = ModernKPICardQt("Rasio Gender (L/P)", "—", "Laki-laki per 100 Perempuan", "fa5s.venus-mars", "#E0E7FF", "#4F46E5")
        for c in (self.kpi_sampel, self.kpi_zero, self.kpi_tps, self.kpi_gender):
            kpi_row.addWidget(c)
        root.addLayout(kpi_row)

        # 3. Sub-tabs (Alokasi Uji Petik | Demografi & TMS | Kepadatan TPS & Tindak Lanjut)
        self.tabs = QTabWidget()
        self.view_stacks = []
        self.view_groups = []
        self._build_tab_sampling()
        self._build_tab_demog()
        self._build_tab_tps_notes()
        self._build_tab_saran()
        root.addWidget(self.tabs, 1)

        self.refresh_profile_labels()
        self.reset()

    def refresh_profile_labels(self):
        prof = _resolve_profile(owner=self.owner)
        u_lbl = prof.sub_unit_label
        self.kpi_zero.lbl_sub.setText(f"{u_lbl} ≥3.000 pemilih")
        if hasattr(self, 'lbl_seg_sampling'):
            self.lbl_seg_sampling.setText(f"<b>Alokasi Sampel Uji Petik Berstrata per {u_lbl}</b>")
        if hasattr(self, 'table_sample'):
            self.table_sample.setHorizontalHeaderLabels([
                "No", u_lbl, "Prioritas", "Bobot (%)", "Total Sampel", "Baru", "TMS", "Ubah · Fokus Lapangan"
            ])
        if hasattr(self, 'table_demog'):
            self.table_demog.setHorizontalHeaderLabels([
                "No", u_lbl, "Laki-laki", "Perempuan", "Rasio L/P", "% Pr", "Meninggal", "Ref. Kematian", "Status Skrining"
            ])
        if hasattr(self, 'table_tps_notes'):
            self.table_tps_notes.setHorizontalHeaderLabels([
                u_lbl, "TPS", "Rata-rata/TPS", "Status TPS", "Status Tindak Lanjut", "Nomor BA / Surat", "Catatan Lapangan"
            ])

    def _make_segmented(self, stack, title, *, title_attr=None):
        toolbar = QHBoxLayout()
        lbl = QLabel(f"<b>{title}</b>")
        if title_attr:
            setattr(self, title_attr, lbl)
        toolbar.addWidget(lbl)
        toolbar.addStretch()
        seg = QFrame()
        seg.setObjectName("segmentedContainer")
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(2, 2, 2, 2)
        sl.setSpacing(2)
        group = QButtonGroup(seg)
        for idx, (label, icon) in enumerate((("Grafik", "fa5s.chart-bar"), ("Tabel", "fa5s.table"))):
            btn = QPushButton("  " + label)
            btn.setCheckable(True)
            btn.setProperty("class", "segmentedBtn")
            btn.setIcon(get_qta_icon(icon, "#FFFFFF" if idx == 0 else "#64748B"))
            group.addButton(btn, idx)
            sl.addWidget(btn)
        group.button(0).setChecked(True)
        group.idClicked.connect(stack.setCurrentIndex)
        group.idClicked.connect(self._update_seg_icons)
        toolbar.addWidget(seg)
        self.view_stacks.append(stack)
        self.view_groups.append(group)
        return toolbar

    def _update_seg_icons(self):
        fg_act = "#FFFFFF"
        fg_inact = "#94A3B8" if self.dark else "#64748B"
        for grp in self.view_groups:
            for idx, icon in enumerate(("fa5s.chart-bar", "fa5s.table")):
                btn = grp.button(idx)
                btn.setIcon(get_qta_icon(icon, fg_act if btn.isChecked() else fg_inact))

    def _build_tab_sampling(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(8)
        stack = QStackedWidget()
        lay.addLayout(self._make_segmented(stack, "Alokasi Sampel Uji Petik Berstrata per Kecamatan", title_attr="lbl_seg_sampling"))

        self.fig_sample = Figure(figsize=(10, 5.2), dpi=100)
        self.ax_sample = self.fig_sample.add_subplot(111)
        self.canvas_sample = FigureCanvas(self.fig_sample)
        stack.addWidget(self.canvas_sample)

        self.table_sample = ReadableTable()
        self.table_sample.setColumnCount(8)
        self.table_sample.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Prioritas", "Bobot (%)", "Total Sampel", "Baru", "TMS", "Ubah · Fokus Lapangan"
        ])
        self.table_sample.verticalHeader().hide()
        self.table_sample.setAlternatingRowColors(True)
        self.table_sample.cellClicked.connect(
            lambda r, c: self.owner.show_region_details(self.table_sample.item(r, 1).text())
            if c == 1 and self.table_sample.item(r, 1) else None
        )
        stack.addWidget(self.table_sample)
        lay.addWidget(stack, 1)
        self.tabs.addTab(page, "Alokasi Uji Petik")

    def _build_tab_demog(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(8)
        stack = QStackedWidget()
        lay.addLayout(self._make_segmented(stack, "Skrining Demografi (Rasio Gender) & Kematian Nol (Zero-Mortality)"))

        self.fig_demog = Figure(figsize=(11, 5.2), dpi=100)
        self.ax_demog_sr = self.fig_demog.add_subplot(121)
        self.ax_demog_death = self.fig_demog.add_subplot(122)
        self.canvas_demog = FigureCanvas(self.fig_demog)
        stack.addWidget(self.canvas_demog)

        self.table_demog = ReadableTable()
        self.table_demog.setColumnCount(9)
        self.table_demog.setHorizontalHeaderLabels([
            "No", "Kecamatan", "Laki-laki", "Perempuan", "Rasio L/P", "% Pr", "Meninggal", "Ref. Kematian", "Status Skrining"
        ])
        self.table_demog.verticalHeader().hide()
        self.table_demog.setAlternatingRowColors(True)
        self.table_demog.cellClicked.connect(
            lambda r, c: self.owner.show_region_details(self.table_demog.item(r, 1).text())
            if c == 1 and self.table_demog.item(r, 1) else None
        )
        stack.addWidget(self.table_demog)
        lay.addWidget(stack, 1)
        self.tabs.addTab(page, "Skrining Demografi && TMS")

    def _build_tab_tps_notes(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(8)
        stack = QStackedWidget()
        lay.addLayout(self._make_segmented(stack, "Kepadatan Pemilih per TPS (Acuan Pemilu 300 & Pilkada 500) & Tindak Lanjut Pengawasan"))

        self.fig_tps = Figure(figsize=(10, 5.2), dpi=100)
        self.ax_tps = self.fig_tps.add_subplot(111)
        self.canvas_tps = FigureCanvas(self.fig_tps)
        stack.addWidget(self.canvas_tps)

        notes_wrap = QWidget()
        nl = QVBoxLayout(notes_wrap)
        nl.setContentsMargins(0, 0, 0, 0)
        nl.setSpacing(6)
        self.table_tps_notes = QTableWidget(0, 7)
        self.table_tps_notes.setHorizontalHeaderLabels([
            "Kecamatan", "TPS", "Rata-rata/TPS", "Status TPS", "Status Tindak Lanjut", "Nomor BA / Surat", "Catatan Lapangan"
        ])
        self.table_tps_notes.verticalHeader().hide()
        self.table_tps_notes.setAlternatingRowColors(True)
        nl.addWidget(self.table_tps_notes, 1)
        save_row = QHBoxLayout()
        save_row.addWidget(QLabel("Ubah status/catatan langsung pada tabel di atas, lalu simpan ke arsip periode:"))
        save_row.addStretch()
        self.btn_save_notes = QPushButton("Simpan Catatan Tindak Lanjut")
        self.btn_save_notes.setObjectName("btnPrimary")
        self.btn_save_notes.clicked.connect(self.save_inline_notes)
        save_row.addWidget(self.btn_save_notes)
        nl.addLayout(save_row)
        stack.addWidget(notes_wrap)
        lay.addWidget(stack, 1)
        self.tabs.addTab(page, "Kepadatan TPS && Tindak Lanjut")

    def _build_tab_saran(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Saran & Panduan Uji Petik (Ringkas & Siap Pakai)</b>"))
        top.addStretch()
        btn_copy_saran = QPushButton("  Salin Saran")
        btn_copy_saran.setIcon(get_qta_icon("fa5s.copy", "#64748B"))
        btn_copy_saran.clicked.connect(self._copy_saran_text)
        top.addWidget(btn_copy_saran)
        lay.addLayout(top)
        self.txt_saran_uji_petik = QTextEdit()
        self.txt_saran_uji_petik.setReadOnly(True)
        self.txt_saran_uji_petik.setFont(QFont("Roboto", 11))
        lay.addWidget(self.txt_saran_uji_petik, 1)
        self.tabs.addTab(page, "Saran Uji Petik")

    def _copy_saran_text(self):
        txt = self.txt_saran_uji_petik.toPlainText()
        if txt:
            QApplication.clipboard().setText(txt)
            self.owner.statusBar().showMessage("Saran uji petik berhasil disalin ke clipboard.", 5000)

    def _render_saran_narasi(self):
        if not hasattr(self, "txt_saran_uji_petik"):
            return
        if not self.summary.get("per_kec"):
            self.txt_saran_uji_petik.setPlainText("Buka data periode terlebih dahulu untuk melihat saran uji petik.")
            return
        plan = self.current_plan or {}
        rows = plan.get("rows", [])
        total_s = plan.get("total_samples", 0)
        s_baru = plan.get("tot_sample_baru", 0)
        s_tms = plan.get("tot_sample_tms", 0)
        s_ubah = plan.get("tot_sample_ubah", 0)
        periode = self.owner.current_period_label()
        discreps = self.summary.get("discrepancies", [])
        tms_scr = self.result.get("tms_screening") or {}
        tps_cap = self.result.get("tps_capacity") or {}
        demog = self.result.get("demographics") or {}

        lines = [
            f"RINGKASAN SARAN UJI PETIK — {periode.upper()}",
            "=" * 72,
            "",
            "1. WILAYAH YANG SEBAIKNYA DIDAHULUKAN",
        ]
        active_rows = sorted([r for r in rows if r["total_sample"] > 0], key=lambda r: r["total_sample"], reverse=True)
        prof = _resolve_profile(owner=self.owner)
        unit_l = prof.sub_unit_plural
        scope_l = prof.scope_lower
        kpu_partner = prof.partner_kpu or "KPU"
        top_list = active_rows[:3]
        if top_list:
            top_txt = ", ".join(f"{r['region'].title()} ({r['total_sample']} sampel)" for r in top_list)
            lines.append(
                f"   Dengan target {format_angka(total_s)} sampel, prioritaskan pengecekan ke {top_txt}. "
                "Wilayah tersebut dipilih karena paling banyak mengalami penambahan pemilih baru, pencoretan, atau perubahan data."
            )
        if len(active_rows) < len(rows):
            zero_names = [r["region"].title() for r in rows if r["total_sample"] == 0]
            lines.append(
                f"   Karena target sampel kecil ({format_angka(total_s)}), sampel difokuskan ke {len(active_rows)} {unit_l} utama. "
                f"{prof.sub_unit_label} lain ({', '.join(zero_names[:5])}{' dst.' if len(zero_names) > 5 else ''}) cukup dipantau lewat pengecekan dokumen rutin."
            )
        if discreps:
            d_names = ", ".join(r[0].title() for r in discreps)
            lines.append(
                f"   PERHATIAN KHUSUS: Ada selisih hitungan antara data awal dan Sidalih di {d_names}. "
                f"Pastikan {unit_l} ini dicek lebih dulu bersama {kpu_partner}."
            )

        lines += ["", "2. PENGECEKAN PEMILIH MENINGGAL"]
        zero_deaths = tms_scr.get("zero_mortality_regions") or []
        if zero_deaths:
            z_names = ", ".join(n.title() for n in zero_deaths)
            lines.append(
                f"   Ada {len(zero_deaths)} {unit_l} berpemilih cukup banyak yang belum mencatat satu pun warga meninggal "
                f"pada periode ini, yaitu: {z_names}."
            )
            lines.append(
                "   Saran: Minta daftar warga meninggal ke pemerintah desa/kelurahan atau cocokkan dengan Dukcapil "
                "agar warga yang sudah meninggal tidak lagi tercatat sebagai pemilih aktif."
            )
        else:
            lines.append(
                f"   Pencatatan pemilih meninggal sudah berjalan di {unit_l} berpenduduk padat. "
                "Tetap cek surat keterangan kematian saat uji petik dokumen pencoretan."
            )

        lines += ["", "3. KONDISI JUMLAH PEMILIH PER TPS (PEMILU 300 & PILKADA 500)"]
        pemilu_tps = [r for r in tps_cap.get("rows", []) if (r.get("average") or 0) > 300]
        pilkada_tps = [r for r in tps_cap.get("rows", []) if (r.get("average") or 0) >= 500]
        near_tps = [r for r in tps_cap.get("rows", []) if 450 <= (r.get("average") or 0) < 500]
        if pemilu_tps:
            p_txt = ", ".join(f"{r['region'].title()} (rata-rata {decimal(r['average'])}/TPS)" for r in pemilu_tps)
            p_extra = tps_cap.get("pemilu_total_extra_tps", 0)
            lines.append(
                f"   Acuan Pemilu (maksimal 300 pemilih/TPS): {len(pemilu_tps)} {unit_l} melebihi 300/TPS, yaitu {p_txt} "
                f"(perkiraan kebutuhan penataan +{p_extra} TPS)."
            )
        else:
            lines.append(f"   Acuan Pemilu (maksimal 300 pemilih/TPS): seluruh {unit_l} masih di bawah 300 pemilih/TPS.")
        if pilkada_tps:
            k_txt = ", ".join(f"{r['region'].title()} (rata-rata {decimal(r['average'])} pemilih/TPS)" for r in pilkada_tps)
            k_extra = tps_cap.get("pilkada_total_extra_tps", tps_cap.get("total_extra_tps", 0))
            lines.append(
                f"   Acuan Pilkada (maksimal 500 pemilih/TPS): {k_txt} sudah melewati 500 pemilih/TPS. "
                f"Saran: Cek langsung kelurahan/desa padat dan siapkan masukan penambahan sekitar {k_extra} TPS."
            )
        elif near_tps:
            n_txt = ", ".join(f"{r['region'].title()} ({decimal(r['average'])}/TPS)" for r in near_tps)
            lines.append(f"   Acuan Pilkada (maksimal 500 pemilih/TPS): wilayah yang mulai mendekati batas padat adalah {n_txt}. Sebaiknya ikut dipantau.")
        else:
            lines.append(
                f"   Acuan Pilkada (maksimal 500 pemilih/TPS): rata-rata seluruh {unit_l} masih di bawah 450 pemilih/TPS. "
                "Tetap pastikan tidak ada satu TPS tertentu yang terlalu padat."
            )

        lines += ["", "4. KESEIMBANGAN DATA LAKI-LAKI DAN PEREMPUAN"]
        tot_lk, tot_pr = self.summary.get("tot_lk", 0), self.summary.get("tot_pr", 0)
        lines.append(
            f"   Total pemilih tercatat: {format_angka(tot_lk)} laki-laki dan {format_angka(tot_pr)} perempuan."
        )
        demog_alerts = demog.get("alerts") or []
        if demog_alerts:
            a_names = ", ".join(r["region"].title() for r in demog_alerts)
            lines.append(
                f"   Di {a_names}, perbandingan jumlah laki-laki dan perempuannya agak berbeda dari {unit_l} lain di {scope_l}. "
                "Sebaiknya ikut dicek sekilas saat pemeriksaan data."
            )
        else:
            lines.append(f"   Perbandingan jumlah laki-laki dan perempuan di seluruh {unit_l} terlihat wajar dan seimbang.")

        lines += [
            "",
            "5. LANGKAH PRAKTIS DI LAPANGAN",
            f"   - Pemilih baru ({format_angka(s_baru)} sampel): pastikan warga benar-benar ada dan memiliki KTP-el atau KK yang sesuai.",
            f"   - Pemilih dicoret / TMS ({format_angka(s_tms)} sampel): pastikan ada bukti pendukung seperti surat pindah atau keterangan meninggal.",
            f"   - Perbaikan data ({format_angka(s_ubah)} sampel): cocokkan perubahan nama, alamat, atau lokasi TPS dengan dokumen warga.",
            "   - Setelah pengecekan selesai, catat hasilnya beserta nomor berita acara di tab 'Kepadatan TPS & Tindak Lanjut'.",
        ]
        self.txt_saran_uji_petik.setPlainText("\n".join(lines))

    def reset(self):
        self.summary = {}
        self.result = {}
        self.current_plan = {}
        if hasattr(self, "txt_saran_uji_petik"):
            self.txt_saran_uji_petik.setPlainText("Buka data periode terlebih dahulu untuk melihat saran uji petik.")
        for c in (self.kpi_sampel, self.kpi_zero, self.kpi_tps, self.kpi_gender):
            c.update_metrics("—", "Belum ada data")
        for tbl in (self.table_sample, self.table_demog, self.table_tps_notes):
            tbl.setRowCount(0)
            if hasattr(tbl, "_sync_frozen"):
                tbl._sync_frozen()
        tokens = get_theme_tokens(self.dark)
        for fig, canvas in ((self.fig_sample, self.canvas_sample),
                            (self.fig_demog, self.canvas_demog),
                            (self.fig_tps, self.canvas_tps)):
            fig.patch.set_facecolor(tokens['card_bg'])
            for ax in fig.axes:
                ax.clear()
                ax.set_facecolor(tokens['card_bg'])
                ax.set_axis_off()
                ax.text(0.5, 0.5, "Buka berkas Sidalih untuk melihat visualisasi uji petik & skrining",
                        ha="center", va="center", color=tokens['muted'], transform=ax.transAxes)
            canvas.draw_idle()

    def refresh(self, summary, analysis_result, dark_mode=False):
        self.summary = summary or {}
        self.result = analysis_result or {}
        self.dark = dark_mode
        self._update_seg_icons()
        if not self.summary.get("per_kec"):
            self.reset()
            return
        self._recalc_sampling_only()
        self._render_demog()
        self._render_tps_and_notes()

    def _recalc_sampling_only(self):
        if not self.summary.get("per_kec"):
            return
        plan = stratified_sampling_plan(
            self.summary,
            self.result.get("priorities", []),
            self.result.get("tms_screening"),
            self.result.get("tps_capacity"),
            total_samples=self.spin_total.value()
        )
        self.current_plan = plan
        rows = plan.get("rows", [])
        self.kpi_sampel.update_metrics(
            f"{format_angka(plan.get('total_samples', 0))}",
            f"Baru: {plan.get('tot_sample_baru', 0)} · TMS: {plan.get('tot_sample_tms', 0)} · Ubah: {plan.get('tot_sample_ubah', 0)}",
            f"{len(rows)} Kec"
        )
        # Render Stacked Bar Chart
        tokens = get_theme_tokens(self.dark)
        bg, fg, muted, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']
        self.fig_sample.patch.set_facecolor(bg)
        ax = self.ax_sample
        ax.clear()
        ax.set_facecolor(bg)
        if rows:
            ordered = sorted(rows, key=lambda r: r['total_sample'], reverse=True)
            names = [r['region'] for r in ordered]
            s_baru = np.array([r['sample_baru'] for r in ordered])
            s_tms = np.array([r['sample_tms'] for r in ordered])
            s_ubah = np.array([r['sample_ubah'] for r in ordered])
            totals = np.array([r['total_sample'] for r in ordered])
            y = np.arange(len(names))
            b1 = ax.barh(y, s_baru, color='#059669', height=0.62, label='Sampel Baru')
            b2 = ax.barh(y, s_tms, left=s_baru, color='#DC2626', height=0.62, label='Sampel TMS')
            b3 = ax.barh(y, s_ubah, left=s_baru + s_tms, color='#D97706', height=0.62, label='Sampel Ubah')
            ax.set_yticks(y, labels=names)
            ax.invert_yaxis()
            ax.set_xlim(0, max(totals.max(), 1) * 1.25)
            prof = _resolve_profile(owner=self.owner)
            ax.set_title(f"Distribusi Kuota Sampel Uji Petik ({plan['total_samples']} Responden)", loc='left', fontsize=12, fontweight='bold', color=fg, pad=10)
            ax.set_xlabel(f"Jumlah sampel responden per {prof.sub_unit_plural}", fontsize=9, color=muted)
            ax.legend(loc='lower right', frameon=False, labelcolor=fg, fontsize=9)
            hover = []
            for idx, r in enumerate(ordered):
                tip = (f"{r['region']} · {r['status']}\nTotal: {r['total_sample']} sampel ({decimal(r['weight_share'])}%)\n"
                       f"Baru: {r['sample_baru']} · TMS: {r['sample_tms']} · Ubah: {r['sample_ubah']}\nFokus: {r['focus']}")
                hover.extend([(b1[idx], tip), (b2[idx], tip), (b3[idx], tip)])
                ax.annotate(f"{r['total_sample']} ({decimal(r['weight_share'])}%)",
                            (r['total_sample'], idx), xytext=(5, 0), textcoords='offset points',
                            va='center', fontsize=8.5, fontweight='bold', color=fg)
            if hasattr(self.owner, '_set_chart_hover'):
                self.owner._set_chart_hover(self.canvas_sample, hover)
        ax.tick_params(colors=muted, labelsize=9)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_sample.subplots_adjust(left=0.22, right=0.95, top=0.90, bottom=0.14)
        self.canvas_sample.draw_idle()

        # Render Table
        self.table_sample.setRowCount(len(rows) + 1 if rows else 0)
        for i, r in enumerate(rows):
            vals = [str(i + 1), r['region'], r['status'], f"{decimal(r['weight_share'])}%",
                    str(r['total_sample']), str(r['sample_baru']), str(r['sample_tms']),
                    f"{r['sample_ubah']} · {r['focus']}"]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if j in (0, 3, 4, 5, 6):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter if j > 0 else Qt.AlignCenter)
                if j == 1:
                    it.setForeground(QColor('#93C5FD' if self.dark else '#1D4ED8'))
                    f = it.font(); f.setUnderline(True); it.setFont(f)
                if j == 4:
                    f = it.font(); f.setBold(True); it.setFont(f)
                self.table_sample.setItem(i, j, it)
        if rows:
            prof = _resolve_profile(owner=self.owner)
            tot = ["—", f"TOTAL {prof.scope_title.upper()}", f"{len(rows)} {prof.sub_unit_label}", "100,0%",
                   str(plan['total_samples']), str(plan['tot_sample_baru']), str(plan['tot_sample_tms']),
                   f"{plan['tot_sample_ubah']} · Alokasi berstrata proporsional"]
            for j, v in enumerate(tot):
                it = QTableWidgetItem(v)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                f = it.font(); f.setBold(True); it.setFont(f)
                if j in (0, 3, 4, 5, 6):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter if j > 0 else Qt.AlignCenter)
                self.table_sample.setItem(len(rows), j, it)
        self.table_sample.fit_readable_columns()
        self._render_saran_narasi()

    def _render_demog(self):
        demog = self.result.get("demographics") or {}
        tms_scr = self.result.get("tms_screening") or {}
        d_rows = demog.get("per_region", [])
        t_map = {r['region']: r for r in tms_scr.get("rows", [])}

        sr = demog.get("county_sex_ratio")
        f_sh = demog.get("county_female_share")
        self.kpi_gender.update_metrics(
            decimal(sr) if sr is not None else "—",
            f"Perempuan: {percent(f_sh)}" if f_sh is not None else "—",
            f"{len(demog.get('alerts', []))} tinjau" if demog.get("alerts") else "Wajar"
        )
        z_cnt = tms_scr.get("zero_mortality_count", 0)
        prof = _resolve_profile(owner=self.owner)
        unit_short = "Kab/Kota" if prof.is_provinsi else "Kec"
        self.kpi_zero.update_metrics(
            f"{z_cnt} {unit_short}",
            "Populasi ≥3.000 dgn 0 kematian",
            "Periksa" if z_cnt > 0 else "Aman"
        )

        tokens = get_theme_tokens(self.dark)
        bg, fg, muted, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']
        self.fig_demog.patch.set_facecolor(bg)
        hover = []

        # Left subplot: Diverging Sex Ratio centered at 100 (balanced L=P)
        ax1 = self.ax_demog_sr
        ax1.clear()
        ax1.set_facecolor(bg)
        ax1.grid(False)
        valid_sr = [r for r in d_rows if r.get('sex_ratio') is not None]
        if valid_sr:
            valid_sr.sort(key=lambda r: r['sex_ratio'], reverse=True)
            names = [r['region'] for r in valid_sr]
            vals = [r['sex_ratio'] for r in valid_sr]
            male_col = '#3B82F6' if self.dark else '#2563EB'
            female_col = '#EC4899' if self.dark else '#DB2777'
            ax1.axvspan(88, 118, color=grid, alpha=0.22, zorder=0)
            ax1.axvline(100, color=fg, linestyle='-', linewidth=1.0, alpha=0.65, label='Seimbang (100)', zorder=1)
            if sr is not None:
                ax1.axvline(sr, color=tokens['green'], linestyle='--', linewidth=1.2, label=f"Kabupaten {decimal(sr)}", zorder=1)
            bars = []
            for idx, (val, r) in enumerate(zip(vals, valid_sr)):
                col = male_col if val >= 100 else female_col
                edge = tokens['orange'] if r['status'] != 'Wajar' else 'none'
                lw = 1.8 if r['status'] != 'Wajar' else 0.0
                b = ax1.barh(idx, val - 100.0, left=100.0, color=col, edgecolor=edge, linewidth=lw, height=0.58, zorder=3)[0]
                bars.append(b)
            ax1.legend(loc='upper left', bbox_to_anchor=(0, 1.08), ncol=2, frameon=False, labelcolor=fg, fontsize=8)
            ax1.set_yticks(range(len(names)), labels=names)
            ax1.invert_yaxis()
            x_min = min(86.0, min(vals) - 10.0)
            x_max = max(122.0, max(vals) + 10.0)
            ax1.set_xlim(x_min, x_max)
            ax1.set_title("Rasio Jenis Kelamin (L per 100 P · Pusat 100)", loc='left', fontsize=11, fontweight='bold', color=fg, pad=22)
            ax1.set_xlabel("← Dominan perempuan (<100)  |  Dominan laki-laki (>100) →", fontsize=8, color=muted)
            for bar, r in zip(bars, valid_sr):
                val = r['sex_ratio']
                m_pct = 100.0 - r['female_share'] if r.get('female_share') is not None else None
                hover.append((bar, f"{r['region']}\nRasio L/P: {decimal(val)} (L: {percent(m_pct)} · P: {percent(r['female_share'])})\n{r['note']}"))
                tag = f"{decimal(val)}!" if r['status'] != 'Wajar' else decimal(val)
                dx = 4 if val >= 100 else -4
                ha = 'left' if val >= 100 else 'right'
                ax1.annotate(tag, (val, bar.get_y() + bar.get_height()/2),
                             xytext=(dx, 0), textcoords='offset points', va='center', ha=ha, fontsize=8,
                             fontweight='bold' if r['status'] != 'Wajar' else 'normal',
                             color=tokens['orange'] if r['status'] != 'Wajar' else fg, zorder=4)
        ax1.tick_params(colors=muted, labelsize=8.5)
        ax1.grid(axis='x', color=grid, linewidth=0.7)
        ax1.set_axisbelow(True)
        for s in ('top', 'right', 'left'):
            ax1.spines[s].set_visible(False)
        ax1.spines['bottom'].set_color(grid)

        # Right subplot: Recorded Deaths vs Expected Quarterly Reference
        ax2 = self.ax_demog_death
        ax2.clear()
        ax2.set_facecolor(bg)
        ax2.grid(False)
        t_rows = [r for r in tms_scr.get("rows", []) if r.get("deaths") is not None]
        if t_rows:
            t_rows.sort(key=lambda r: (r['zero_mortality_flag'], r['expected_deaths'] - r['deaths']), reverse=True)
            names = [r['region'] for r in t_rows]
            actual = [r['deaths'] for r in t_rows]
            expected = [r['expected_deaths'] for r in t_rows]
            y = np.arange(len(names))
            b_exp = ax2.barh(y - 0.18, expected, 0.34, color='#64748B', alpha=0.65, label='Ref. demografis')
            b_act = ax2.barh(y + 0.18, actual, 0.34, color='#DC2626', label='Tercatat Sidalih')
            ax2.set_yticks(y, labels=names)
            ax2.invert_yaxis()
            ax2.set_xlim(0, max(actual + expected + [5]) * 1.25)
            ax2.set_title("TMS Meninggal: Tercatat vs Referensi", loc='left', fontsize=11, fontweight='bold', color=fg, pad=8)
            ax2.legend(loc='lower right', frameon=False, labelcolor=fg, fontsize=8)
            for idx, r in enumerate(t_rows):
                tip = f"{r['region']} · {r['status']}\nTercatat: {r['deaths']} · Ref: ~{r['expected_deaths']}/TW\n{r['note']}"
                hover.extend([(b_exp[idx], tip), (b_act[idx], tip)])
                lbl_txt = "0 (Cek!)" if r['zero_mortality_flag'] else str(r['deaths'])
                ax2.annotate(lbl_txt, (r['deaths'], idx + 0.18), xytext=(4, 0), textcoords='offset points',
                             va='center', fontsize=8, fontweight='bold' if r['zero_mortality_flag'] else 'normal',
                             color=tokens['red'] if r['zero_mortality_flag'] else fg)
        ax2.tick_params(colors=muted, labelsize=8.5)
        ax2.grid(axis='x', color=grid, linewidth=0.7)
        ax2.set_axisbelow(True)
        for s in ('top', 'right', 'left'):
            ax2.spines[s].set_visible(False)
        ax2.spines['bottom'].set_color(grid)
        self.fig_demog.subplots_adjust(left=0.17, right=0.96, top=0.84, bottom=0.13, wspace=0.45)
        if hasattr(self.owner, '_set_chart_hover'):
            self.owner._set_chart_hover(self.canvas_demog, hover)
        self.canvas_demog.draw_idle()

        # Table Demog & TMS Screening
        self.table_demog.setRowCount(len(d_rows))
        for i, r in enumerate(d_rows):
            tm = t_map.get(r['region'], {})
            vals = [
                str(i + 1), r['region'],
                number(r['lk']), number(r['pr']),
                decimal(r['sex_ratio']) if r['sex_ratio'] is not None else '—',
                percent(r['female_share']) if r['female_share'] is not None else '—',
                number(tm.get('deaths')),
                f"~{number(tm.get('expected_deaths'))}" if tm.get('expected_deaths') is not None else '—',
                f"{tm.get('status', 'Rutin')} · {r['status']}"
            ]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if 2 <= j <= 7:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if j == 0:
                    it.setTextAlignment(Qt.AlignCenter)
                if j == 1:
                    it.setForeground(QColor('#93C5FD' if self.dark else '#1D4ED8'))
                    f = it.font(); f.setUnderline(True); it.setFont(f)
                if j == 6 and tm.get('zero_mortality_flag'):
                    it.setForeground(QColor('#F43F5E' if self.dark else '#DC2626'))
                    f = it.font(); f.setBold(True); it.setFont(f)
                self.table_demog.setItem(i, j, it)
        self.table_demog.fit_readable_columns()

    def _render_tps_and_notes(self):
        tps_cap = self.result.get("tps_capacity") or {}
        rows = tps_cap.get("rows", [])
        p_exc = tps_cap.get("pemilu_exceeded_count", sum(1 for r in rows if (r.get("average") or 0) > 300))
        p_extra = tps_cap.get("pemilu_total_extra_tps", 0)
        k_exc = tps_cap.get("pilkada_exceeded_count", tps_cap.get("exceeded_count", 0))
        k_extra = tps_cap.get("pilkada_total_extra_tps", tps_cap.get("total_extra_tps", 0))
        self.kpi_tps.update_metrics(
            f"{p_exc} (>300) · {k_exc} (>500)",
            f"Indikasi +{p_extra} TPS (Pemilu) · +{k_extra} TPS (Pilkada)",
            "Kritis" if k_exc > 0 else ("Waspada" if p_exc > 0 else "Aman")
        )

        # Render TPS Capacity Chart
        tokens = get_theme_tokens(self.dark)
        bg, fg, muted, grid = tokens['card_bg'], tokens['fg'], tokens['muted'], tokens['grid']
        self.fig_tps.patch.set_facecolor(bg)
        ax = self.ax_tps
        ax.clear()
        ax.set_facecolor(bg)
        valid = sorted([r for r in rows if r.get("average") is not None], key=lambda r: r['average'], reverse=True)
        if valid:
            names = [r['region'] for r in valid]
            avgs = [r['average'] for r in valid]
            cols = [tokens['red'] if a >= 500 else (tokens['orange'] if a > 300 else tokens['blue']) for a in avgs]
            bars = ax.barh(range(len(names)), avgs, color=cols, height=0.62)
            ax.axvline(300, color=tokens['blue'], linestyle='--', linewidth=1.3, label='Acuan Pemilu 300/TPS')
            ax.axvline(500, color=tokens['red'], linestyle='--', linewidth=1.4, label='Acuan Pilkada 500/TPS')
            ax.set_yticks(range(len(names)), labels=names)
            ax.invert_yaxis()
            ax.set_xlim(0, max(avgs + [540]) * 1.24)
            ax.set_title("Rata-rata Beban Pemilih per TPS (Acuan Pemilu 300 & Pilkada 500)", loc='left', fontsize=12, fontweight='bold', color=fg, pad=10)
            ax.set_xlabel("Rata-rata pemilih per TPS", fontsize=9, color=muted)
            ax.legend(loc='lower right', frameon=False, labelcolor=fg, fontsize=8.5)
            hover = []
            for bar, r in zip(bars, valid):
                p_ex = r.get('pemilu_extra_tps', 0)
                k_ex = r.get('pilkada_extra_tps', r.get('extra_tps', 0))
                if k_ex and p_ex:
                    suffix = f" (+{k_ex} Pilkada / +{p_ex} Pemilu)"
                elif p_ex:
                    suffix = f" (+{p_ex} Pemilu)"
                elif r.get('extra_tps'):
                    suffix = f" (+{r['extra_tps']} TPS)"
                else:
                    suffix = ""
                ax.annotate(f"{decimal(r['average'])}{suffix}", (r['average'], bar.get_y() + bar.get_height()/2),
                            xytext=(5, 0), textcoords='offset points', va='center', fontsize=8.5,
                            fontweight='bold' if r['average'] >= 500 else 'normal', color=fg)
                hover.append((bar, f"{r['region']} · {r['status']}\nTPS: {r['tps']} · Pemilih: {number(r['active'])}\nAcuan Pemilu 300: +{p_ex} TPS | Acuan Pilkada 500: +{k_ex} TPS\n{r['note']}"))
            if hasattr(self.owner, '_set_chart_hover'):
                self.owner._set_chart_hover(self.canvas_tps, hover)
        ax.tick_params(colors=muted, labelsize=9)
        ax.grid(axis='x', color=grid, linewidth=0.7)
        ax.set_axisbelow(True)
        for s in ('top', 'right', 'left'):
            ax.spines[s].set_visible(False)
        ax.spines['bottom'].set_color(grid)
        self.fig_tps.subplots_adjust(left=0.22, right=0.95, top=0.90, bottom=0.14)
        self.canvas_tps.draw_idle()

        # Render Inline Follow-Up Notes Table
        period = self.owner._active_period_key() if hasattr(self.owner, '_active_period_key') else (self.owner.period_library.active or 'preview')
        self.table_tps_notes.setRowCount(len(rows))
        self.note_combos = {}
        self.note_regions = [r['region'] for r in rows]
        for i, r in enumerate(rows):
            name = r['region']
            saved = self.owner.period_library.get_district_note(period, name)
            for j, val in enumerate((name, number(r['tps']), decimal(r['average']) if r['average'] is not None else '—', r['status'])):
                it = QTableWidgetItem(val)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if j in (1, 2):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if j == 3 and (r.get('average') or 0) >= 500:
                    it.setForeground(QColor('#F43F5E' if self.dark else '#DC2626'))
                    f = it.font(); f.setBold(True); it.setFont(f)
                self.table_tps_notes.setItem(i, j, it)
            combo = QComboBox()
            combo.addItems(list(FOLLOWUP_STATUSES))
            combo.setCurrentIndex(max(0, combo.findText(saved.get('status', 'Belum diperiksa'))))
            self.table_tps_notes.setCellWidget(i, 4, combo)
            self.note_combos[name] = combo
            self.table_tps_notes.setItem(i, 5, QTableWidgetItem(saved.get('ba_ref', '')))
            self.table_tps_notes.setItem(i, 6, QTableWidgetItem(saved.get('note', '')))
        hdr = self.table_tps_notes.horizontalHeader()
        for c in range(6):
            hdr.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(6, QHeaderView.Stretch)

    def save_inline_notes(self):
        if not self.note_regions:
            return
        period = self.owner._active_period_key() if hasattr(self.owner, '_active_period_key') else (self.owner.period_library.active or 'preview')
        try:
            notes_map = {}
            for i, name in enumerate(self.note_regions):
                status = self.note_combos[name].currentText()
                ba_ref = self.table_tps_notes.item(i, 5).text().strip() if self.table_tps_notes.item(i, 5) else ''
                note = self.table_tps_notes.item(i, 6).text().strip() if self.table_tps_notes.item(i, 6) else ''
                notes_map[name] = (status, note, ba_ref)
            self.owner.period_library.set_district_notes_bulk(period, notes_map)
            prof = _resolve_profile(owner=self.owner)
            self.owner.statusBar().showMessage(
                f"Catatan tindak lanjut {len(self.note_regions)} {prof.sub_unit_plural} berhasil disimpan.", 6000
            )
        except Exception as exc:
            QMessageBox.critical(self, "Gagal menyimpan catatan", str(exc))

    def copy_active_table(self):
        idx = self.tabs.currentIndex()
        if idx == 3:
            self._copy_saran_text()
            return
        tbl = (self.table_sample, self.table_demog, self.table_tps_notes)[idx]
        lines = ['\t'.join(tbl.horizontalHeaderItem(c).text() for c in range(tbl.columnCount()))]
        for r in range(tbl.rowCount()):
            row_vals = []
            for c in range(tbl.columnCount()):
                w = tbl.cellWidget(r, c)
                if isinstance(w, QComboBox):
                    row_vals.append(w.currentText())
                else:
                    row_vals.append(tbl.item(r, c).text() if tbl.item(r, c) else '')
            lines.append('\t'.join(row_vals))
        QApplication.clipboard().setText('\n'.join(lines))
        self.owner.statusBar().showMessage("Tabel Uji Petik & Skrining disalin ke clipboard.", 5000)

    def export_sampling_excel(self):
        if not self.summary.get("per_kec"):
            QMessageBox.information(self, "Ekspor Uji Petik", "Buka berkas data periode terlebih dahulu.")
            return
        fn, _ = QFileDialog.getSaveFileName(
            self, "Simpan Lembar Kerja Uji Petik (.xlsx)",
            f"Rencana_Uji_Petik_PDPB_{self.owner._period_filename_tag()}.xlsx",
            "Excel Workbook (*.xlsx)"
        )
        if not fn:
            return
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Alokasi Uji Petik"
            ws.append([f"MATRIKS RENCANA SAMPEL UJI PETIK PENGAWASAN PDPB — {self.owner.current_period_label().upper()}"])
            ws["A1"].font = Font(bold=True, size=12)
            prof = _resolve_profile(owner=self.owner)
            ws.append([f"{prof.institution_short} · {prof.division_name}"])
            ws.append([])
            headers = [self.table_sample.horizontalHeaderItem(c).text() for c in range(self.table_sample.columnCount())]
            ws.append(headers)
            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=4, column=col_idx)
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="0F2C59")
                cell.alignment = Alignment(horizontal="center")
            for r in range(self.table_sample.rowCount()):
                ws.append([self.table_sample.item(r, c).text() if self.table_sample.item(r, c) else '' for c in range(self.table_sample.columnCount())])
            wb.save(fn)
            QMessageBox.information(self, "Tersimpan", f"Lembar kerja uji petik berhasil disimpan:\n{fn}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal menyimpan", str(exc))

    def filter_rows(self, text):
        q = (text or "").strip().lower()
        for tbl, col, keep_last in (
            (self.table_sample, 1, True),
            (self.table_demog, 1, False),
            (self.table_tps_notes, 0, False),
        ):
            last = tbl.rowCount() - 1
            for r in range(tbl.rowCount()):
                if keep_last and r == last:
                    tbl.setRowHidden(r, False)
                    continue
                item = tbl.item(r, col)
                visible = (not q) or (item is not None and q in item.text().lower())
                tbl.setRowHidden(r, not visible)

