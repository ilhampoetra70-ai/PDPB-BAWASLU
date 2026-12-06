# Impor, acuan awal, finalisasi, pemulihan, dan keadaan periode.
import copy
import os
import json
import math
import re
import tempfile
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QSpinBox, QComboBox, QTextEdit, QTableWidget,
    QTableWidgetItem, QHeaderView, QPushButton, QFileDialog, QMessageBox)
import pdpb_core as core
from app_profile import (
    default_profile,
    detect_scope_from_lokasi,
    match_region_list,
    regions_match,
    save_profile,
)
from app_style import get_qta_icon
from app_language import format_angka, decimal_angka, signed_angka, plain_language
from period_library import (PeriodLibrary, period_key, period_label, period_from_text,
    fingerprint, previous_period, analysis_from_summary, default_library_path)

class BaselineEditorDialog(QDialog):
    """Dialog modal untuk mengedit angka Pemilih Awal per wilayah bawahan."""

    def __init__(self, baseline_dict, period_text="", parent=None, regions=None, unit_label="Kecamatan"):
        super().__init__(parent)
        self.setWindowTitle(f"Pemilih Awal · {period_text}")
        self.resize(520, 560)
        self.regions = list(regions) if regions else [k for k, _ in core.DEFAULT_KECAMATAN]
        self.unit_label = unit_label or "Kecamatan"
        self.baseline_dict = dict(baseline_dict)
        self.updated_dict = {kec: self.baseline_dict.get(kec, 0) for kec in self.regions}

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        lbl = QLabel("<b>Sesuaikan Angka Pemilih Awal (Kolom C3 Form A.DPB3):</b><br/>"
                     "<span style='font-size:12px; opacity:0.8;'>Periksa usulan dari versi utama triwulan sebelumnya. Jika bernilai 0, isi pemilih awal sesuai dokumen sumber.</span>")
        lbl.setWordWrap(True)
        root.addWidget(lbl)

        self.table = QTableWidget(len(self.regions), 3)
        self.table.setHorizontalHeaderLabels(["No", f"Nama {self.unit_label}", "Pemilih Awal (C3)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(True)

        for i, kec in enumerate(self.regions):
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
        btn_reset = QPushButton("Pulihkan Saat Dibuka")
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
        for i, kec in enumerate(self.regions):
            self.table.item(i, 2).setText(str(self.baseline_dict.get(kec, 0)))

    def save_and_apply(self):
        try:
            updated = {}
            for i, kec in enumerate(self.regions):
                raw_txt = self.table.item(i, 2).text().strip().replace('\u00a0', '')
                if not re.fullmatch(r'(?:\d+|\d{1,3}([.,])\d{3}(?:\1\d{3})*)', raw_txt):
                    raise ValueError
                value = int(raw_txt.replace(',', '').replace('.', ''))
                if value < 0:
                    raise ValueError
                updated[kec] = value
            if not any(updated.values()):
                raise ValueError
            self.updated_dict = updated
            self.accept()
        except ValueError:
            QMessageBox.warning(self, "Peringatan", f"Isi angka bulat nol atau positif untuk seluruh {self.unit_label.lower()}; total pemilih awal harus lebih dari nol.")


class PeriodWorkflow:
    def _active_profile(self):
        return getattr(self, 'app_profile', None) or default_profile()

    def _active_region_names(self):
        prof = self._active_profile()
        extracted_keys = list((getattr(self, 'extracted_data', None) or {}).get('aktif', {}).keys())
        if extracted_keys:
            return match_region_list(extracted_keys, prof.expected_regions)
        if prof.expected_regions:
            return list(prof.expected_regions)
        return [name for name, _ in core.DEFAULT_KECAMATAN]

    def _recover_period_library(self, error):
        from period_backup import inspect_backup, restore_backup, restore_previous
        message = QMessageBox(self)
        message.setWindowTitle('Arsip periode belum dapat dibaca')
        message.setText('Arsip lokal tidak dapat dibuka. Pulihkan cadangan untuk melanjutkan.\nBerkas lama akan disimpan sebelum pemulihan.')
        message.setDetailedText(str(error))
        recover = message.addButton('Pulihkan cadangan', QMessageBox.AcceptRole)
        previous = default_library_path().with_name('period_library.previous.json')
        automatic = message.addButton('Gunakan cadangan otomatis', QMessageBox.AcceptRole) if previous.exists() else None
        message.addButton('Tutup aplikasi', QMessageBox.RejectRole)
        message.exec()
        if automatic and message.clickedButton() == automatic:
            try:
                return restore_previous(default_library_path())
            except (OSError, ValueError) as exc:
                QMessageBox.critical(self, 'Cadangan otomatis belum dapat dibuka', str(exc))
        if message.clickedButton() == recover:
            path, _ = QFileDialog.getOpenFileName(self, 'Pilih cadangan PDPB', '', 'Cadangan PDPB (*.zip)')
            if path:
                try:
                    details = inspect_backup(path)
                    if QMessageBox.question(self, 'Pulihkan arsip',
                            f"Cadangan berisi {details['periods']} periode dan {details['finals']} versi final.\nPulihkan arsip ini?",
                            QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
                        return restore_backup(path, default_library_path())
                except (OSError, ValueError) as exc:
                    QMessageBox.critical(self, 'Cadangan belum dipulihkan', str(exc))
        raise RuntimeError('Arsip belum dipulihkan; berkas lama tetap disimpan.') from error


    def _record_selection_changed(self):
        record = self._selected_record()
        if record:
            active = period_label(self.period_library.active) if self.period_library.active else 'belum dipilih'
            self.lbl_record_selection.setText(f"Berkas dipilih: {period_label(record['period'])} · {record['revision']}. "
                f"Periode ditampilkan: {active}. Gunakan berkas dipilih untuk menampilkannya.")
        else:
            self.lbl_record_selection.setText('Pilih satu berkas untuk mengelolanya. Tindakan final mengikuti periode yang ditampilkan di bagian atas.')


    def backup_periods_action(self):
        from period_backup import create_backup
        if not self.period_library.path.exists():
            QMessageBox.information(self, 'Belum ada arsip', 'Impor data periode sebelum membuat cadangan.')
            return
        destination, _ = QFileDialog.getSaveFileName(self, 'Cadangkan seluruh periode',
            'Cadangan_PDPB_' + datetime.now().strftime('%Y%m%d_%H%M') + '.zip', 'Cadangan PDPB (*.zip)')
        if destination:
            try:
                result = create_backup(self.period_library, destination)
                details = f"Cadangan tersimpan:\n{destination}\n\nSeluruh versi final dan {len(result['sources'])} berkas sumber ikut disimpan."
                if result['unavailable']:
                    details += f"\n{len(result['unavailable'])} sumber berubah atau tidak ditemukan; sumber tersebut perlu ditautkan saat dipulihkan. Arsip final tetap ikut dicadangkan."
                QMessageBox.information(self, 'Cadangan tersimpan', details)
            except (OSError, ValueError) as exc:
                QMessageBox.critical(self, 'Cadangan belum tersimpan', str(exc))


    def restore_periods_action(self):
        from period_backup import inspect_backup, restore_backup
        path, _ = QFileDialog.getOpenFileName(self, 'Pilih cadangan PDPB', '', 'Cadangan PDPB (*.zip)')
        if not path:
            return
        try:
            details = inspect_backup(path)
            message = (f"Cadangan dibuat: {details['created_at']}\n{details['periods']} periode · "
                       f"{details['finals']} versi final · {details['sources']} sumber.\n\n"
                       'Arsip yang sedang digunakan akan diganti. Salinan arsip lama disimpan otomatis.\nPulihkan cadangan ini?')
            if QMessageBox.question(self, 'Periksa cadangan sebelum pemulihan', message,
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return
            self.period_library = restore_backup(path, self.period_library.path)
            self._clear_active_data()
            self._refresh_selected_timeline()
            self.autoload_initial_file()
            self._open_period_archive_tab()
            self.statusBar().showMessage('Cadangan dipulihkan. Arsip lama tetap tersimpan di folder arsip aplikasi.', 15000)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, 'Cadangan belum dipulihkan', str(exc))


    def autoload_initial_file(self):
        self.refresh_timeline_ui()
        period = self.period_library.active
        record = self.period_library.primary_record(period)
        if period and (self.period_library.is_final(period) or
                       (period in self.period_library.reopened and self.period_library.can_use_final_seed(period)) or
                       (record and self.period_library.status(record) == "Siap")):
            self._activate_period(period)
        elif period:
            self.statusBar().showMessage("Berkas periode aktif perlu ditautkan atau ditinjau ulang.")
        elif self.period_library.records:
            self.lbl_dashboard_period.setText(
                f"{len(self.period_library.records)} berkas sudah diimpor. Pilih versi utama di Data & Periode.")


    def browse_file(self):
        fn, _ = QFileDialog.getOpenFileName(
            self, "Pilih Berkas Sidalih atau Snapshot PDPB", "",
            "Semua Berkas Terkait (*.mhtml *.html *.htm *.pdpb *.json);;Berkas MHTML Sidalih (*.mhtml *.html *.htm);;Salinan data PDPB (*.pdpb *.json);;Semua Berkas (*.*)"
        )
        if fn:
            if fn.lower().endswith(('.pdpb', '.json')):
                self._load_snapshot_file(fn, notify=True)
            else:
                self._load_sidalih_file(fn)


    def _load_sidalih_file(self, file_path):
        """Impor berkas; data resmi berubah hanya setelah versi utama dipilih."""
        try:
            meta, tables_raw = core.parse_sidalih_file(file_path)
            extracted = core.extract_sidalih_tables(tables_raw)
            if not extracted.get('aktif'):
                raise ValueError("Berkas tidak memuat tabel pemilih aktif Sidalih.")
            detected_scope = detect_scope_from_lokasi(meta.get('lokasi', ''))
            prof = self._active_profile()
            if detected_scope and detected_scope != prof.scope_id:
                self.statusBar().showMessage(
                    f"Catatan: Berkas berasal dari lokasi '{meta.get('lokasi', '')}', "
                    f"sedangkan profil aktif adalah {prof.institution_short}.",
                    12000,
                )
            suggestion = period_from_text(meta.get('tahapan') or meta.get('periode'))
            filename_period = period_from_text(os.path.basename(file_path))
            conflict = bool(suggestion and filename_period and suggestion != filename_period)
            if conflict:
                suggestion = None
            period, revision = self._confirm_import_period(file_path, suggestion, conflict, meta)
            if not period:
                return
            record, added = self.period_library.add(file_path, period, revision)
            if not added and (record['period'] != period or record['revision'] != revision):
                QMessageBox.information(self, "Sudah terdaftar", "Berkas ini sudah terdaftar. Hapus entri lama jika perlu mengubah tag atau revisinya.")
            if not added and self.period_library.status(record) != "Siap":
                QMessageBox.warning(self, "Perlu tinjau ulang", "Berkas terdaftar telah berubah. Pilih entrinya lalu gunakan Tautkan / Tinjau.")
                self.refresh_timeline_ui()
                return
            self.refresh_timeline_ui()
            row = self._visible_records.index(record)
            self.table_timeline_repo.selectRow(row)
            if self.period_library.primary.get(record['period']) == record['id']:
                self._activate_period(record['period'])
                return
            choice = QMessageBox.question(
                self, "Tampilkan data yang diimpor?",
                f"{period_label(record['period'])} sudah tersimpan di pustaka.\n"
                "Jadikan revisi ini versi utama dan tampilkan datanya sekarang?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if choice == QMessageBox.Yes:
                self.set_selected_primary()
            else:
                self._switch_nav_page(1)
                self.statusBar().showMessage("Berkas tersimpan. Klik Gunakan berkas dipilih untuk menampilkan datanya.", 10000)
        except Exception as e:
            QMessageBox.critical(self, "Error Membaca Berkas", f"Gagal membaca berkas Sidalih:\n{e}")


    def _confirm_import_period(self, path, suggestion, conflict, meta):
        dlg = QDialog(self)
        dlg.setWindowTitle("Konfirmasi periode impor")
        lay = QVBoxLayout(dlg)
        evidence = meta.get('tahapan') or "(keterangan periode tidak tersedia)"
        reason = "Nama berkas dan keterangan berbeda; tetapkan periode secara manual." if conflict else (
            f"Usulan: {period_label(suggestion)}" if suggestion else "Periode belum terbaca; tetapkan secara manual.")
        lay.addWidget(QLabel(f"Keterangan Sidalih: {evidence}\n{reason}"))
        row = QHBoxLayout()
        year = QSpinBox()
        year.setRange(2000, 2100)
        quarter = QComboBox()
        quarter.addItems(["TW I", "TW II", "TW III", "TW IV"])
        if suggestion:
            y, q = map(int, suggestion.split('-'))
            year.setValue(y)
            quarter.setCurrentIndex(q - 1)
        else:
            year.setValue(datetime.now().year)
            quarter.setCurrentIndex(0)
        row.addWidget(QLabel("Tahun"))
        row.addWidget(year)
        row.addWidget(QLabel("Triwulan"))
        row.addWidget(quarter)
        lay.addLayout(row)
        lay.addWidget(QLabel("Identitas revisi"))
        revision = QLineEdit(os.path.splitext(os.path.basename(path))[0])
        lay.addWidget(revision)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        lay.addWidget(buttons)
        return (period_key(year.value(), quarter.currentIndex() + 1), revision.text().strip()) if dlg.exec() else (None, None)


    def _period_baseline(self, period):
        from app_profile import normalize_region_key
        library = self.period_library
        regions = self._active_region_names()
        if library.is_final(period):
            return library.final_snapshot(period)['pemilih_awal_dict']
        saved = library.baselines.get(period)
        if saved is not None:
            saved_norm = {normalize_region_key(k): v for k, v in saved.items()}
            return {name: saved.get(name, saved_norm.get(normalize_region_key(name), 0)) for name in regions}
        previous = previous_period(period)
        final = library.final_snapshot(previous)
        if final:
            per_kec = final['summary']['per_kec']
            norm_map = {normalize_region_key(k): row['total_kpu'] for k, row in per_kec.items()}
            values = {name: (per_kec[name]['total_kpu'] if name in per_kec else norm_map.get(normalize_region_key(name), 0)) for name in regions}
            library.set_baseline(period, values, {'kind': 'final', 'period': previous,
                                                'final_id': final['id'], 'revision': final['revision']})
            return values
        primary = library.primary_record(previous)
        if primary and library.status(primary) == "Siap":
            prior = core.parse_dataset_summary(primary['path'])
            per_kec = prior['per_kec']
            norm_map = {normalize_region_key(k): row.get('aktif', 0) for k, row in per_kec.items()}
            values = {name: (per_kec[name].get('aktif', 0) if name in per_kec else norm_map.get(normalize_region_key(name), 0)) for name in regions}
            library.set_baseline(period, values, {'kind': 'draft', 'period': previous, 'record_id': primary['id']})
            return values
        prof = self._active_profile()
        if period == "2026-3" and prof.scope_id == "kab_tojo_una_una":
            values = dict(core.DEFAULT_KECAMATAN)
            library.set_baseline(period, values, {'kind': 'default'})
            return values
        return {name: 0 for name in self._active_region_names()}


    def _cached_dataset_summary(self, path):
        """Cache ringkasan parser berdasarkan (abspath, mtime_ns, size) agar refresh UI cepat."""
        abs_path = os.path.abspath(str(path))
        st = os.stat(abs_path)
        cache_key = (abs_path, st.st_mtime_ns, st.st_size)
        cache = getattr(self, '_dataset_summary_cache', None)
        if cache is None:
            cache = {}
            self._dataset_summary_cache = cache
        cached = cache.get(cache_key)
        if cached is not None:
            return dict(cached)
        summary = core.parse_dataset_summary(abs_path)
        if len(cache) >= 64:
            cache.clear()
        cache[cache_key] = dict(summary)
        return dict(summary)

    def _read_period_source(self, path):
        if path.lower().endswith(('.pdpb', '.json')):
            snap = json.loads(Path(path).read_text(encoding='utf-8'))
            if snap.get('type') not in (None, 'PDPB_REVISION_SNAPSHOT'):
                raise ValueError("Berkas bukan salinan data PDPB.")
            return snap.get('parsed_metadata', {}), snap['extracted_data']
        meta, tables = core.parse_sidalih_file(path)
        return meta, core.extract_sidalih_tables(tables)


    def _activate_period(self, period):
        library = self.period_library
        record = library.primary_record(period)
        final = library.final_snapshot(period)
        locked = library.is_final(period)
        saved_draft = bool(not locked and period in library.reopened and library.can_use_final_seed(period)
                           and (not record or library.status(record) != "Siap"))
        if not locked and not saved_draft and (not record or library.status(record) != "Siap"):
            QMessageBox.warning(self, "Periode belum siap", "Versi utama perlu ditautkan atau ditinjau ulang.")
            return False
        fields = ('current_file', 'preview_period', 'parsed_metadata', 'extracted_data', 'pemilih_awal_dict',
                  'correction_history', 'is_data_revised', 'summary_stats', 'current_final_id', 'current_saved_draft')
        previous = {key: getattr(self, key) for key in fields}
        previous_active, prior_text, prior_tip = library.active, self.txt_file.text(), self.txt_file.toolTip()
        try:
            if locked or saved_draft:
                meta, extracted = final['parsed_metadata'], final['extracted_data']
                source_path = final['source']['path']
            else:
                meta, extracted = self._read_period_source(record['path'])
                if library.status(record) != "Siap":
                    raise ValueError("Berkas berubah saat dibaca. Tinjau ulang sumbernya.")
                source_path = record['path']
            self.current_file, self.preview_period = source_path, ""
            self.current_final_id = final['id'] if locked else None
            self.current_saved_draft = saved_draft
            self.parsed_metadata, self.extracted_data = meta, extracted
            self.pemilih_awal_dict = self._period_baseline(period)
            self.correction_history, self.is_data_revised = [], False
            library.active = period
            self.txt_file.setText("Arsip final" if locked else ("Draf dari arsip final" if saved_draft else os.path.basename(source_path)))
            self.txt_file.setToolTip(source_path)
            self._recalculate_and_refresh()
            library.save()
            self.statusBar().showMessage(f"Periode aktif: {period_label(period)} · {'Final' if locked else 'Draf'}", 10000)
            return True
        except Exception as exc:
            for key, value in previous.items():
                setattr(self, key, value)
            library.active = previous_active
            self.txt_file.setText(prior_text)
            self.txt_file.setToolTip(prior_tip)
            if self.extracted_data:
                self._recalculate_and_refresh()
            else:
                self._clear_active_data()
            self._refresh_selected_timeline()
            self.refresh_timeline_ui()
            QMessageBox.critical(self, "Gagal memuat periode", str(exc))
            return False


    def _active_period_changed(self):
        period = self.combo_active_period.currentData()
        if period and (period != self.period_library.active or self.preview_period):
            self._activate_period(period)


    def _refresh_selected_timeline(self):
        self.timeline_datasets = []
        library = self.period_library
        active = library.active
        for period in sorted(set(library.primary) | set(library.finals)):
            if active and period > active:
                continue
            final = library.final_snapshot(period)
            record = library.primary_record(period)
            try:
                if period == active and not self.preview_period and self.summary_stats:
                    state = 'Final' if self.current_final_id else 'Draf'
                    item = analysis_from_summary(self.summary_stats, period, self.current_file,
                                                 state=state, final_id=self.current_final_id, extracted_data=self.extracted_data)
                elif final:
                    item = analysis_from_summary(final['summary'], period, final['source']['path'],
                        state='Final', final_id=final['id'], extracted_data=final['extracted_data'])
                elif record and library.status(record) == 'Siap':
                    item = self._cached_dataset_summary(record['path'])
                    year, quarter = map(int, period.split('-'))
                    item.update(label=period_label(period) + ' · Draf', period=period, state='Draf',
                                sort_key=[year, quarter * 3, 1, 0])
                else:
                    continue
                self.timeline_datasets.append(item)
            except Exception as exc:
                self.statusBar().showMessage(f"Gagal membaca {period_label(period)}: {exc}")
        self.current_time_start_idx = max(0, len(self.timeline_datasets) - 2)
        self.current_time_end_idx = max(0, len(self.timeline_datasets) - 1)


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
            fallback_regions = list(extracted_data.get('aktif', {}).keys()) or self._active_region_names()
            baseline = snap.get('pemilih_awal_dict', {name: 0 for name in fallback_regions})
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
                self.current_file, self.preview_period, self.extracted_data, self.pemilih_awal_dict,
                self.correction_history, self.is_data_revised, self.current_final_id, self.current_saved_draft,
                self.parsed_metadata, self.snapshot_fingerprint,
            )
            self.snapshot_fingerprint = fingerprint(fn)
            self.parsed_metadata = snap.get('parsed_metadata', {})
            self.current_final_id, self.current_saved_draft = None, False
            self.current_file = fn
            self.preview_period = snap.get('periode') or snap.get('label') or "Periode snapshot belum ditetapkan"
            self.extracted_data = extracted_data
            self.pemilih_awal_dict = baseline
            self.correction_history = snap.get('correction_history', [])
            self.is_data_revised = snap.get('is_data_revised', True)

            try:
                self._recalculate_and_refresh()
            except Exception:
                (
                    self.current_file, self.preview_period, self.extracted_data, self.pemilih_awal_dict,
                    self.correction_history, self.is_data_revised, self.current_final_id, self.current_saved_draft,
                    self.parsed_metadata, self.snapshot_fingerprint,
                ) = previous_state
                self._recalculate_and_refresh()
                raise

            self.txt_file.setText(os.path.basename(fn))
            self.txt_file.setToolTip(fn)

            self._render_dashboard_charts()

            self.statusBar().showMessage(f"Berhasil memuat Snapshot: {os.path.basename(fn)}", 6000)
            if notify:
                prof = self._active_profile()
                QMessageBox.information(self, "Snapshot Berhasil Dimuat",
                    f"Snapshot berhasil dimuat:\n{os.path.basename(fn)}\nTotal: {len(self.extracted_data.get('aktif', {}))} {prof.sub_unit_label}.")
        except Exception as e:
            if notify:
                QMessageBox.critical(self, "Error", f"Gagal membaca berkas snapshot PDPB:\n{e}")


    def save_snapshot_action(self):
        if not self._can_export():
            return
        if not self.extracted_data:
            QMessageBox.warning(self, "Peringatan", "Belum ada data untuk disimpan sebagai snapshot!")
            return

        periode_str = self.current_period_label()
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
            "parsed_metadata": self.parsed_metadata,
            "pemilih_awal_dict": self.pemilih_awal_dict,
            "extracted_data": self.extracted_data,
            "correction_history": self.correction_history,
            "audit_note": f"Snapshot diekspor via PySide6 pada {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}"
        }
        try:
            target_path = Path(fn).resolve()
            target_path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=".pdpb-snap-", suffix=".tmp", dir=target_path.parent)
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    json.dump(snap, f, indent=2, ensure_ascii=False)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_name, target_path)
            except Exception:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
            QMessageBox.information(self, "Sukses",
                f"Snapshot berhasil disimpan ke:\n{fn}\n\nBerkas ini dapat dibuka kembali kapan saja secara mandiri tanpa memerlukan Sidalih.")
            self.statusBar().showMessage(f"Snapshot tersimpan: {os.path.basename(fn)}", 6000)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan snapshot:\n{e}")


    def open_baseline_dialog(self):
        period = self.period_library.active
        if not period or self.preview_period:
            QMessageBox.warning(self, "Pilih periode", "Pilih versi utama dan periode aktif terlebih dahulu.")
            return
        if self.period_library.is_final(period):
            QMessageBox.information(self, "Data final terkunci", "Gunakan Buka Perbaikan di Data & Periode sebelum mengubah pemilih awal.")
            return
        prof = self._active_profile()
        regions = self._active_region_names()
        dlg = BaselineEditorDialog(
            self.pemilih_awal_dict,
            self.current_period_label(),
            self,
            regions=regions,
            unit_label=prof.sub_unit_label,
        )
        previous = previous_period(period)
        final = self.period_library.final_snapshot(previous)
        if final:
            use_final = QPushButton("Gunakan Final Triwulan Sebelumnya")
            use_final.setToolTip(f"{period_label(previous)} · final versi {final['revision']}")
            def fill_final():
                for i, name in enumerate(dlg.regions):
                    val = final['summary']['per_kec'].get(name, {}).get('total_kpu', 0)
                    dlg.table.item(i, 2).setText(str(val))
            use_final.clicked.connect(fill_final)
            dlg.layout().insertWidget(1, use_final)
        if dlg.exec():
            values = dlg.updated_dict
            source = {'kind': 'manual'}
            if final and values == {name: row['total_kpu'] for name, row in final['summary']['per_kec'].items()}:
                source = {'kind': 'final', 'period': previous, 'final_id': final['id'], 'revision': final['revision']}
            try:
                self.period_library.set_baseline(period, values, source)
                self.pemilih_awal_dict = dict(values)
                self._recalculate_and_refresh()
            except Exception as exc:
                QMessageBox.critical(self, "Pemilih awal belum tersimpan", str(exc))


    def _refresh_finalization_controls(self):
        if not hasattr(self, 'lbl_final_status'):
            return
        library = self.period_library
        period = library.active if not self.preview_period else None
        final = library.final_snapshot(period)
        locked = library.is_final(period)
        ready = bool(self.extracted_data)
        self.btn_finalize.setEnabled(ready and not locked)
        self.btn_reopen.setEnabled(bool(period and locked))
        self.btn_final_history.setEnabled(bool(final))
        short = period_label(period).replace('Triwulan ', 'TW ').replace(' Tahun ', ' ') if period else ''
        self.btn_finalize.setText('Tetapkan final ' + short)
        self.btn_reopen.setText('Buka perbaikan ' + short)
        self.btn_final_history.setText('Riwayat final ' + short)
        self.btn_finalize.setToolTip('Sasaran: ' + (period_label(period) if period else 'salinan data yang sedang ditampilkan'))
        if self.preview_period:
            message = 'Draf dari salinan data. Tetapkan tahun dan triwulan saat memilih Tetapkan Final.'
        elif not period:
            message = 'Pilih periode untuk menetapkan data final.'
        elif locked:
            stamp = datetime.fromisoformat(final['finalized_at']).strftime('%d-%m-%Y %H:%M')
            message = f"Periode aktif: {period_label(period)} · Final versi {final['revision']} · {stamp} WITA. Angka tersimpan dan terkunci."
        else:
            message = f'Periode aktif: {period_label(period)} · Draf. Periksa angka sebelum menetapkan final.'
            if period in library.reopened:
                message += f" Perbaikan dibuka; final versi {final['revision']} tetap tersimpan."
        if period:
            source = final['baseline_source'] if locked else library.baseline_sources.get(period, {})
            previous = library.final_snapshot(previous_period(period))
            if source.get('kind') == 'final':
                message += f"\nPemilih awal: final {period_label(source['period'])}, versi {source['revision']}."
                if previous and source.get('final_id') != previous['id']:
                    message += ' Acuan final sudah diperbarui. Tinjau pemilih awal; angka periode ini tetap disimpan.'
            elif source.get('kind') == 'draft':
                message += '\nPemilih awal masih mengacu pada draf triwulan sebelumnya.'
                if previous:
                    message += ' Data final sudah tersedia. Periksa melalui Atur Pemilih Awal.'
            elif period not in library.baselines:
                message += '\nPemilih awal belum ditetapkan. Gunakan Atur Pemilih Awal.'
            else:
                message += '\nPemilih awal memakai angka yang telah disimpan untuk periode ini.'
        self.lbl_final_status.setText(message)
        self._record_selection_changed()


    def _review_finalization(self, period):
        dlg = QDialog(self)
        dlg.setWindowTitle('Periksa sebelum menetapkan final')
        dlg.setMinimumWidth(540)
        layout = QVBoxLayout(dlg)
        st = self.summary_stats
        analysis = self.analysis_result or self._calculate_analysis()
        readiness = (analysis or {}).get('readiness') or {}
        qa_lines = []
        if readiness:
            qa_lines.append(f"Status kesiapan pleno: {readiness.get('status', 'Periksa')}")
            for item in readiness.get('blockers', []):
                qa_lines.append(f"- [Perlu cek ulang] {item}")
            for item in readiness.get('cautions', []):
                qa_lines.append(f"- [Catatan] {item}")
        qa_block = ('\n'.join(qa_lines) + '\n\n') if qa_lines else ''
        baseline_source = self.period_library.baseline_sources.get(period, {})
        provisional = ('\nPemilih awal masih mengacu pada draf triwulan sebelumnya. Periksa kembali acuan ini.\n'
                       if baseline_source.get('kind') == 'draft' and not self.preview_period else '')
        details = QLabel(
            f"{period_label(period)}\n\n"
            f"{qa_block}"
            f"Pemilih awal: {format_angka(st['tot_c3'])}\nPemilih akhir: {format_angka(st['tot_kpu'])}\n"
            f"Pemilih baru: {format_angka(st['tot_baru'])}\nTidak memenuhi syarat (TMS): {format_angka(st['tot_tms'])}\n"
            f"Perbaikan data: {format_angka(st['tot_ubah'])}\n"
            f"Kecamatan dengan selisih Form A dan KPU: {len(st['discrepancies'])}\n\n"
            f'{provisional}'
            'Angka dan rincian seluruh kecamatan akan disimpan sebagai arsip final. '
            'Arsip ini menjadi acuan untuk triwulan berikutnya. '
            'Jika perlu diperbaiki, versi final sebelumnya tetap disimpan.')
        details.setTextFormat(Qt.PlainText)
        details.setWordWrap(True)
        layout.addWidget(details)
        layout.addWidget(QLabel('Catatan penetapan (boleh dikosongkan)'))
        note = QTextEdit()
        note.setMaximumHeight(90)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText('Tetapkan Final')
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        return note.toPlainText().strip() if dlg.exec() else None


    def finalize_period_action(self):
        if not self._can_export():
            return
        library = self.period_library
        preview = bool(self.preview_period)
        period, revision = library.active, None
        if preview:
            period, revision = self._confirm_import_period(
                self.current_file, period_from_text(self.preview_period), False, {'tahapan': self.preview_period})
            if not period:
                return
        if library.is_final(period):
            QMessageBox.information(self, 'Sudah final', 'Buka Perbaikan sebelum menetapkan versi final baru.')
            return
        prof = self._active_profile()
        actual_regions = list(self.extracted_data.get('aktif', {}).keys())
        if not actual_regions:
            QMessageBox.warning(self, 'Data belum lengkap', f'Belum ada data {prof.sub_unit_plural} yang dimuat.')
            return
        pending_profile_save = False
        if not prof.auto_detect_regions and prof.expected_regions and not regions_match(actual_regions, prof.expected_regions):
            ans = QMessageBox.question(
                self,
                f'Daftar {prof.sub_unit_label} Berbeda dengan Profil',
                f"Berkas Sidalih memuat {len(actual_regions)} {prof.sub_unit_plural}, sedangkan profil {prof.institution_short} "
                f"mengharapkan {len(prof.expected_regions)} {prof.sub_unit_plural}.\n\n"
                f"Sesuaikan daftar {prof.sub_unit_plural} pada profil mengikuti berkas Sidalih ini?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if ans != QMessageBox.Yes:
                return
            pending_profile_save = True
        note = self._review_finalization(period)
        if note is None:
            return
        if pending_profile_save:
            prof.expected_regions = list(actual_regions)
            save_profile(prof)
        prev_state = None
        if preview:
            prev_state = (
                copy.deepcopy(library.records),
                copy.deepcopy(library.primary),
                copy.deepcopy(library.baselines),
                copy.deepcopy(library.baseline_sources),
            )
        try:
            if preview:
                if fingerprint(self.current_file) != self.snapshot_fingerprint:
                    raise ValueError('Berkas salinan berubah sejak dibuka. Buka ulang sebelum menetapkan final.')
                record, _ = library.add(self.current_file, period, revision)
                library.primary[period] = record['id']
                library.set_baseline(period, self.pemilih_awal_dict, {'kind': 'snapshot'})
            final = library.finalize(period, self.extracted_data, self.pemilih_awal_dict, self.summary_stats,
                                     self.parsed_metadata, note=note,
                                     source_kind='final_archive' if self.current_saved_draft else 'file')
        except Exception as exc:
            if prev_state is not None:
                library.records, library.primary, library.baselines, library.baseline_sources = prev_state
                try:
                    library.save()
                except Exception:
                    pass
            QMessageBox.critical(self, 'Finalisasi belum tersimpan', str(exc))
            return
        self._activate_period(period)
        self.statusBar().showMessage(f"{period_label(period)} ditetapkan final versi {final['revision']}.", 15000)


    def reopen_period_action(self):
        period = self.period_library.active
        if self.preview_period or not self.period_library.is_final(period):
            return
        dlg = QDialog(self)
        dlg.setWindowTitle('Buka data final untuk perbaikan')
        layout = QVBoxLayout(dlg)
        label = QLabel(f'{period_label(period)}\nVersi final sebelumnya tetap tersimpan. Isi alasan perbaikan:')
        label.setWordWrap(True)
        layout.addWidget(label)
        reason = QTextEdit()
        layout.addWidget(reason)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText('Buka Perbaikan')
        buttons.button(QDialogButtonBox.Ok).setEnabled(False)
        reason.textChanged.connect(lambda: buttons.button(QDialogButtonBox.Ok).setEnabled(bool(reason.toPlainText().strip())))
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        if dlg.exec():
            try:
                self.period_library.reopen(period, reason.toPlainText())
                self._activate_period(period)
            except Exception as exc:
                QMessageBox.critical(self, 'Perbaikan belum dibuka', str(exc))


    def show_final_history(self):
        period = self.period_library.active
        versions = self.period_library.finals.get(period, [])
        if not versions:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle('Riwayat final · ' + period_label(period))
        dlg.resize(680, 480)
        layout = QVBoxLayout(dlg)
        history = QTextEdit()
        history.setReadOnly(True)
        entries = []
        for version in reversed(versions):
            stamp = datetime.fromisoformat(version['finalized_at']).strftime('%d-%m-%Y %H:%M')
            entry = (f"Final versi {version['revision']} · {stamp} WITA\n"
                     f"Pemilih akhir: {format_angka(version['summary']['tot_kpu'])}\n"
                     f"Catatan: {version['note'] or 'Tidak ada catatan.'}\n"
                     f"Sumber: {version['source']['path']}")
            if version.get('reopened_from'):
                entry += '\nAlasan perbaikan: ' + version['reopened_from']['reason']
            entries.append(entry)
        history.setPlainText('\n\n'.join(entries))
        layout.addWidget(history)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        dlg.exec()


    def refresh_timeline_ui(self):
        if not hasattr(self, 'table_timeline_repo'):
            return
        library = self.period_library
        records = sorted(library.records, key=lambda r: (r['period'], r['revision']))
        self._visible_records = records
        self.table_timeline_repo.setRowCount(len(records))
        for idx, record in enumerate(records):
            status = library.status(record)
            primary = library.primary.get(record['period']) == record['id']
            final = library.final_snapshot(record['period'])
            archived = bool(final and final['source']['record_id'] == record['id'] and
                            (library.is_final(record['period']) or final['source']['sha256'] == record['sha256']))
            state = ('Final' if library.is_final(record['period']) else 'Arsip final') if archived else ('Draf utama' if primary else 'Revisi draf')
            label = period_label(record['period']) + ' · ' + state
            summary = final['analysis'] if archived else None
            if archived:
                status = f"Arsip tersimpan · v{final['revision']}"
            elif status == 'Siap':
                try:
                    summary = self._cached_dataset_summary(record['path'])
                except Exception:
                    status = 'Perlu tinjau ulang'
            vals = [str(idx + 1), label,
                    f"{record['revision']} · {os.path.basename(record['path'])}", status,
                    f"{format_angka(summary['total_kpu'])}" if summary else '—',
                    f"{format_angka(summary['tot_baru'])}" if summary else '—',
                    f"{format_angka(summary['tot_tms'])}" if summary else '—']
            for ci, value in enumerate(vals):
                item = QTableWidgetItem(value)
                item.setToolTip(value if ci != 2 else record['path'])
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter if ci >= 4 else Qt.AlignLeft | Qt.AlignVCenter)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.table_timeline_repo.setItem(idx, ci, item)
        self.table_timeline_repo.resizeColumnsToContents()
        self.table_timeline_repo.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table_timeline_repo.setColumnWidth(1, 235)
        self.table_timeline_repo.setColumnWidth(2, 180)
        self.table_timeline_repo.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        for idx in range(len(records)):
            self.table_timeline_repo.setRowHeight(idx, 38)
        active_options = {r['period'] for r in library.selected_records()} | set(library.finals)
        self.combo_active_period.blockSignals(True)
        self.combo_active_period.clear()
        self.combo_active_period.addItem("Pilih periode", None)
        for period in sorted(active_options):
            state = 'Final' if library.is_final(period) else 'Draf'
            label = period_label(period).replace('Triwulan ', 'TW ').replace(' Tahun ', ' ')
            self.combo_active_period.addItem(label + ' · ' + state, period)
        self.combo_active_period.setCurrentIndex(0 if self.preview_period else max(0, self.combo_active_period.findData(library.active)))
        self.combo_active_period.blockSignals(False)
        self._refresh_finalization_controls()
        labels = [d['label'] for d in self.timeline_datasets]
        if hasattr(self, 'combo_comp_time_start'):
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
            for fn in fns:
                if fn.lower().endswith(('.mhtml', '.html', '.htm')):
                    self._load_sidalih_file(fn)
                else:
                    self._load_snapshot_file(fn, notify=True)


    def remove_selected_timeline_item(self):
        record = self._selected_record()
        if not record:
            QMessageBox.warning(self, "Pilih revisi", "Pilih satu revisi pada tabel pustaka.")
            return
        if QMessageBox.question(self, "Hapus dari pustaka", "Hapus entri revisi dari pustaka? Berkas asli dan riwayat final tetap disimpan.", QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        was_active = self.period_library.active == record['period'] and self.period_library.primary.get(record['period']) == record['id']
        try:
            self.period_library.remove(record['id'])
        except Exception as exc:
            QMessageBox.warning(self, "Entri belum dihapus", str(exc))
            return
        if was_active:
            self._clear_active_data()
        self._refresh_selected_timeline()
        self.refresh_timeline_ui()
        self.run_comparison_analysis()
        self._render_dashboard_charts()


    def _selected_record(self):
        rows = self.table_timeline_repo.selectionModel().selectedRows()
        return self._visible_records[rows[0].row()] if rows and rows[0].row() < len(self._visible_records) else None


    def set_selected_primary(self):
        record = self._selected_record()
        if not record:
            QMessageBox.warning(self, "Pilih revisi", "Pilih satu revisi pada tabel pustaka.")
            return
        if self.period_library.is_final(record['period']):
            if self.period_library.primary.get(record['period']) == record['id']:
                self._activate_period(record['period'])
            else:
                QMessageBox.information(self, "Data final terkunci", "Aktifkan periode itu lalu gunakan Buka Perbaikan sebelum mengganti versi utama.")
            return
        if self.period_library.status(record) != "Siap":
            QMessageBox.warning(self, "Periksa berkas", "Tautkan atau tinjau ulang berkas sebelum dijadikan versi utama.")
            return
        try:
            core.parse_dataset_summary(record['path'])
            old_primary = self.period_library.primary.get(record['period'])
            self.period_library.primary[record['period']] = record['id']
            if not self._activate_period(record['period']):
                if old_primary:
                    self.period_library.primary[record['period']] = old_primary
                else:
                    self.period_library.primary.pop(record['period'], None)
                self.period_library.save()
                self._refresh_selected_timeline()
                self.refresh_timeline_ui()
        except Exception as exc:
            QMessageBox.critical(self, "Berkas tidak valid", str(exc))


    def relink_selected_record(self):
        record = self._selected_record()
        if not record:
            QMessageBox.warning(self, "Pilih revisi", "Pilih satu revisi pada tabel pustaka.")
            return
        if self.period_library.is_final(record['period']):
            QMessageBox.information(self, "Data final terkunci", "Arsip final tetap tersedia. Buka Perbaikan sebelum mengganti sumbernya.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Tautkan ulang atau tinjau berkas", os.path.dirname(record['path']), "Sidalih (*.mhtml *.html *.htm)")
        if not path:
            return
        try:
            if any(other['id'] != record['id'] and os.path.normcase(other['path']) == os.path.normcase(os.path.abspath(path))
                   for other in self.period_library.records if not (other['period'] != record['period'] and self.period_library.record_is_archived(other['id']))):
                raise ValueError("Berkas ini sudah terdaftar sebagai revisi lain.")
            meta, tables = core.parse_sidalih_file(path)
            if not core.extract_sidalih_tables(tables).get('aktif'):
                raise ValueError("Tabel pemilih aktif tidak tersedia")
            found = period_from_text(meta.get('tahapan') or meta.get('periode'))
            if found and found != record['period']:
                if QMessageBox.question(self, "Keterangan periode berbeda",
                        f"Keterangan Sidalih menunjukkan {period_label(found)}, sedangkan tag pustaka {period_label(record['period'])}. Pertahankan tag pustaka?",
                        QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
                    return
            digest = fingerprint(path)
            if digest != record['sha256']:
                if QMessageBox.question(self, "Berkas berubah", "Isi berkas berbeda dari saat impor. Tinjau dan terima perubahan ini?", QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
                    return
            record['path'] = os.path.abspath(path)
            record['sha256'] = digest
            self.period_library.save()
            if self.period_library.active == record['period'] and self.period_library.primary.get(record['period']) == record['id']:
                self._activate_period(record['period'])
            else:
                self._refresh_selected_timeline()
                self.refresh_timeline_ui()
        except Exception as exc:
            QMessageBox.critical(self, "Tautkan ulang gagal", str(exc))


    def _clear_active_data(self):
        self.current_file = ""
        self.current_final_id = None
        self.current_saved_draft = False
        self.preview_period = ""
        self.parsed_metadata = {}
        self.extracted_data = {}
        self.summary_stats = {}
        self.analysis_result = None
        for notes, table in self.analysis_tables:
            notes.setText('Buka data periode untuk menampilkan analisis.')
            table.setRowCount(0)
        for graph in self.analysis_graphs:
            graph.reset()
        self.table_quality.setRowCount(0)
        self.lbl_quality_summary.setText('Menunggu data')
        self.lbl_quality_scope.setText('Belum ada data untuk diperiksa. Buka berkas Sidalih atau pilih periode yang tersimpan.')
        self.lbl_quality_scope.show()
        self.table_quality.hide()
        self.txt_narasi.clear()
        self.txt_laporan.clear()
        self.txt_file.clear()
        self.txt_file.setToolTip("")
        self.lbl_dashboard_period.setText("Buka data atau pilih periode yang tersimpan")
        self.pemilih_awal_dict = {name: 0 for name in self._active_region_names()}
        self.correction_history = []
        self.is_data_revised = False
        self.snapshot_fingerprint = None
        self.lbl_dashboard_audit.setText('Belum ada data untuk diperiksa. Buka berkas Sidalih, lalu periksa periode dan angka awal.')
        self.lbl_dashboard_audit.setStyleSheet('padding: 9px 12px; color: ' + ('#D1C9E8' if self.is_dark_mode else '#475569') + ';')
        self.statusBar().showMessage('Belum ada data aktif. Buka data atau pilih periode yang tersimpan.')
        self.combo_active_period.blockSignals(True)
        self.combo_active_period.setCurrentIndex(0)
        self.combo_active_period.blockSignals(False)
        self.lbl_audit_badge.setText('BELUM ADA DATA')
        self._apply_badge_style('neutral')
        for table in self.findChildren(QTableWidget):
            if table is not self.table_timeline_repo:
                table.setRowCount(0)
                if hasattr(table, '_sync_frozen'):
                    table._sync_frozen()
        for name in ('aktif', 'baru', 'tms', 'ubah', 'audit', 'dis'):
            getattr(self, 'kpi_' + name).update_metrics('—', 'Belum ada data')
            getattr(self, 'kpi_' + name).setToolTip('Belum ada data')
        for name in ('aktif', 'rate', 'baru', 'tms', 'proj', 'tps'):
            getattr(self, 'kpi_c_' + name).update_metrics('—', 'Belum ada data')
            getattr(self, 'kpi_c_' + name).setToolTip('Belum ada data')
        for name, figure in vars(self).items():
            if name.startswith('fig_') and hasattr(figure, 'axes'):
                figure.suptitle('')
                for axis in figure.axes:
                    axis.clear()
                    axis.set_axis_off()
                if figure.axes:
                    figure.axes[0].text(.5, .5, 'Belum ada data', ha='center', va='center', transform=figure.axes[0].transAxes)
                figure.canvas.draw_idle()
        for name, canvas in vars(self).items():
            if name.startswith('canvas_') and hasattr(canvas, '_hover_targets'):
                self._set_chart_hover(canvas, [])
        self.txt_comp.clear()
        self.lbl_forma_gender_note.clear()
        self.lbl_baru_pie_note.clear()
        if hasattr(self, 'lbl_gender_summary_note'):
            self.lbl_gender_summary_note.clear()
        if hasattr(self, 'lbl_growth_note'):
            self.lbl_growth_note.clear()
        self.lbl_comp_projection_basis.clear()
        self.comp_cards_widget.hide()
        self.lbl_comparison_state.setText('Belum ada data aktif. Pilih periode yang ingin ditampilkan di bagian atas.')
        self.btn_comparison_add.hide()
        if hasattr(self, 'txt_table_filter'):
            self.txt_table_filter.clear()
        if hasattr(self, '_update_workflow_stepper'):
            self._update_workflow_stepper()
        if hasattr(self, 'uji_petik_page'):
            self.uji_petik_page.reset()
        self.report_workspace.invalidate()


    def current_period_label(self):
        if self.preview_period and self.current_file.lower().endswith(('.pdpb', '.json')):
            return self.preview_period
        return period_label(self.period_library.active) if self.period_library.active else "Periode belum ditetapkan"


    def _period_filename_tag(self):
        return "".join(ch if ch.isalnum() else "_" for ch in self.current_period_label()).strip("_")


    def _can_export(self):
        if not self.extracted_data:
            QMessageBox.warning(self, "Belum ada data", "Pilih versi utama dan periode aktif terlebih dahulu.")
            return False
        library = self.period_library
        if self.preview_period and self.current_file.lower().endswith(('.pdpb', '.json')):
            return True
        final = library.final_snapshot(library.active)
        if library.is_final(library.active) and final and self.current_final_id == final['id']:
            return True
        if self.current_saved_draft and library.can_use_final_seed(library.active):
            return True
        record = library.primary_record(library.active)
        if not record or library.status(record) != 'Siap' or os.path.normcase(record['path']) != os.path.normcase(os.path.abspath(self.current_file)):
            QMessageBox.warning(self, "Periksa sumber", "Berkas aktif berubah atau tidak tersedia. Tautkan dan tinjau ulang sebelum ekspor.")
            return False
        if library.active not in library.baselines:
            QMessageBox.warning(self, "Pemilih awal belum ditetapkan", "Atur pemilih awal untuk periode ini sebelum ekspor.")
            return False
        return True
