"""Regression checks for readable periods, stale displays, portable backups and exact PDF previews."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtCore import QSettings, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QDialog
import Aplikasi_PDPB_PySide6 as ui
from period_library import PeriodLibrary, fingerprint, analysis_from_summary
from period_backup import create_backup, inspect_backup, restore_backup, restore_previous
from tests.finalization_tests import fixture_data, register

ROOT = Path(__file__).resolve().parent.parent


class BackupTests(unittest.TestCase):
    def test_roundtrip_rebases_drafts_and_preserves_final_revisions_without_originals(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            original = root / 'sidalih.mhtml'
            original.write_bytes(b'original aggregate source')
            library = PeriodLibrary(root / 'index.json')
            record, data, baseline, summary = register(library, original)
            library.active = '2026-3'
            first = library.finalize('2026-3', data, baseline, summary, note='version one')
            library.reopen('2026-3', 'Perbaikan dokumen')
            second = library.finalize('2026-3', data, baseline, summary, note='version two')
            missing = root / 'unavailable.mhtml'
            missing.write_bytes(b'will disappear')
            library.add(missing, '2026-4', 'belum lengkap')
            missing.unlink()
            destination = root / 'backup.zip'
            before = fingerprint(library.path)
            manifest = create_backup(library, destination)
            self.assertEqual(before, fingerprint(library.path))
            self.assertEqual(inspect_backup(destination)['finals'], 2)
            self.assertEqual(len(manifest['unavailable']), 1)
            original.unlink()
            restored = restore_backup(destination, root / 'other_computer' / 'index.json')
            self.assertEqual(restored.finals['2026-3'], [first, second])
            self.assertEqual(restored.status(restored.get(record['id'])), 'Siap')
            self.assertNotEqual(restored.get(record['id'])['path'], str(original))
            self.assertEqual(restored.baselines, library.baselines)
            self.assertTrue(restored.is_final('2026-3'))

    def test_corrupt_backup_and_write_failure_preserve_existing_index(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source.mhtml'
            source.write_bytes(b'original')
            library = PeriodLibrary(root / 'index.json')
            register(library, source)
            archive = root / 'backup.zip'
            create_backup(library, archive)
            old = library.path.read_bytes()
            with patch('period_backup.os.replace', side_effect=OSError('disk full')):
                with self.assertRaises(OSError):
                    restore_backup(archive, library.path)
            self.assertEqual(library.path.read_bytes(), old)
            tampered = root / 'tampered.zip'
            with zipfile.ZipFile(archive) as src, zipfile.ZipFile(tampered, 'w') as dst:
                for member in src.namelist():
                    dst.writestr(member, b'changed' if member == 'library.json' else src.read(member))
            with self.assertRaises(ValueError):
                restore_backup(tampered, library.path)
            self.assertEqual(library.path.read_bytes(), old)

    def test_previous_index_and_recovery_from_unreadable_index(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source.mhtml'
            source.write_bytes(b'original')
            library = PeriodLibrary(root / 'index.json')
            register(library, source)
            old = library.path.read_bytes()
            library.active = '2026-3'
            library.save()
            self.assertEqual(library.path.with_name('index.previous.json').read_bytes(), old)
            archive = root / 'backup.zip'
            create_backup(library, archive)
            library.path.write_bytes(b'unreadable index')
            restored = restore_backup(archive, library.path)
            self.assertEqual(restored.active, '2026-3')
            self.assertTrue(any(p.read_bytes() == b'unreadable index' for p in root.glob('sebelum_pemulihan_*.json')))
            library.path.write_bytes(b'unreadable again')
            recovered = restore_previous(library.path)
            self.assertEqual(recovered.records, library.records)


class NativeUxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.library = PeriodLibrary(self.root / 'library.json')
        self.preferences = QSettings(str(self.root / 'prefs.ini'), QSettings.IniFormat)
        self.patches = [patch.object(ui, 'PeriodLibrary', return_value=self.library),
                        patch.object(ui, 'QSettings', return_value=self.preferences),
                        patch.object(QMessageBox, 'critical', side_effect=lambda *a: self.fail(a[-1]))]
        for p in self.patches:
            p.start()
        self.window = ui.MainWindowPDPB()
        from tests.fixtures import get_or_create_sidalih_fixture
        copied = get_or_create_sidalih_fixture(self.root, 'SIDALIH PASCA PEMUTAKHIRAN.mhtml')
        record, _ = self.library.add(copied, '2026-3', 'TW III')
        self.library.primary['2026-3'] = record['id']
        self.assertTrue(self.window._activate_period('2026-3'))

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        ui.plt.close('all')
        for p in reversed(self.patches):
            p.stop()
        self.folder.cleanup()

    def test_readable_columns_five_menus_region_drilldown_and_one_quarter_results(self):
        w = self.window
        self.assertEqual(w.stacked_pages.count(), 6)
        self.assertEqual(w.data_tabs.count(), 7)
        self.assertEqual(
            [w.data_tabs.tabText(i) for i in range(w.data_tabs.count())],
            ['Rekap pemilih', 'Tidak memenuhi syarat', 'Baru dan perbaikan', 'Disabilitas',
             'Proporsi gender', 'Pertumbuhan kecamatan', 'Periode dan arsip'],
        )
        self.assertEqual(w.data_tabs.currentIndex(), 0)
        w._switch_nav_page(5)
        self.assertEqual(w.lbl_breadcrumb_current.text(), 'Uji Petik & Skrining')
        self.assertEqual(w.uji_petik_page.table_sample.rowCount(), 13)
        self.assertEqual(w.uji_petik_page.table_demog.rowCount(), 12)
        self.assertEqual(w.uji_petik_page.table_tps_notes.rowCount(), 12)
        w.uji_petik_page.spin_total.setValue(144)
        self.assertEqual(w.uji_petik_page.current_plan['total_samples'], 144)
        w.resize(1024, 680)
        w.show()
        w._switch_nav_page(1)
        w.data_tabs.setCurrentIndex(0)
        w.btn_forma_view_tbl.click()
        self.app.processEvents()
        self.assertFalse(w.kpi_area.isVisible())
        table = w.table_forma
        self.assertGreaterEqual(table.columnWidth(1), 190)
        self.assertTrue(table.frozen.isVisible())
        position = table.frozen.columnViewportPosition(1)
        table.horizontalScrollBar().setValue(table.horizontalScrollBar().maximum())
        self.app.processEvents()
        self.assertEqual(table.frozen.columnViewportPosition(1), position)
        with patch.object(w, 'show_region_details') as show:
            table.cellClicked.emit(0, 1)
            show.assert_called_once_with('UNA UNA')
        self.assertEqual(w.table_volatility.rowCount(), 13)
        self.assertEqual(w.lbl_audit_badge.text(), 'JUMLAH COCOK')
        w._switch_nav_page(3)
        self.assertFalse(w.comp_cards_widget.isVisible())
        self.assertIn('satu triwulan', w.lbl_comparison_state.text())
        inspected = []
        def close_detail():
            for dialog in w.findChildren(QDialog):
                if dialog.isVisible():
                    inspected.append(dialog.windowTitle())
                    dialog.accept()
        QTimer.singleShot(0, close_detail)
        w.show_region_details('RATOLINDO')
        self.assertTrue(any('Ratolindo' in title for title in inspected))

    def test_data_views_start_with_graphs_and_buttons_show_both_views(self):
        w = self.window
        w.resize(1150, 750)
        w.show()
        w._switch_nav_page(1)
        views = (
            ('forma', (w.canvas_forma_regions, w.canvas_forma_gender)),
            ('tms', (w.canvas_tms_reason, w.canvas_tms_bar)),
            ('baru', (w.canvas_baru, w.canvas_baru_pie)),
            ('dis', (w.canvas_dis_types, w.canvas_dis_regions)),
            ('gender', (w.canvas_gender_kec, w.canvas_gender_summary)),
            ('growth', (w.canvas_growth_net, w.canvas_growth_progress)),
        )
        for tab, (name, canvases) in enumerate(views, start=0):
            w.data_tabs.setCurrentIndex(tab)
            self.app.processEvents()
            stack = getattr(w, 'stack_' + name)
            table_button = getattr(w, 'btn_' + name + '_view_tbl')
            graph_button = getattr(w, 'btn_' + name + '_view_chart')
            with self.subTest(view=name, state='default'):
                self.assertEqual(stack.currentIndex(), 1)
                self.assertTrue(graph_button.isChecked())
                self.assertFalse(table_button.isChecked())
            for attempt in range(2):
                QTest.mouseClick(table_button, Qt.LeftButton)
                self.app.processEvents()
                with self.subTest(view=name, state='table', attempt=attempt):
                    self.assertEqual(stack.currentIndex(), 0)
                    self.assertTrue(table_button.isChecked())
                    self.assertFalse(graph_button.isChecked())
                    self.assertTrue(stack.widget(0).isVisible())
                QTest.mouseClick(graph_button, Qt.LeftButton)
                self.app.processEvents()
                with self.subTest(view=name, state='graph', attempt=attempt):
                    self.assertEqual(stack.currentIndex(), 1)
                    self.assertTrue(graph_button.isChecked())
                    self.assertFalse(table_button.isChecked())
                    for canvas in canvases:
                        self.assertTrue(canvas.isVisible())
                        self.assertGreater(canvas.width(), 100)
                        self.assertGreater(canvas.height(), 100)
                        self.assertGreater(len(canvas.figure.axes[0].patches), 0)

    def test_remove_active_draft_resets_all_displays_and_cannot_export_old_data(self):
        w = self.window
        record = self.library.primary_record('2026-3')
        w.table_timeline_repo.selectRow(w._visible_records.index(record))
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.Yes):
            w.remove_selected_timeline_item()
        self.assertIsNone(self.library.active)
        self.assertFalse(w.extracted_data)
        self.assertEqual(w.kpi_aktif.lbl_value.text(), '—')
        self.assertEqual(w.lbl_audit_badge.text(), 'BELUM ADA DATA')
        self.assertEqual(w.kpi_tms.toolTip(), 'Belum ada data')
        self.assertIsNone(w.combo_active_period.currentData())
        self.assertIn('Belum ada data aktif', w.statusBar().currentMessage())
        self.assertEqual(w.canvas_forma_regions._hover_targets, [])
        for table in (w.table_forma, w.table_tms, w.table_baru, w.table_dis, w.table_gender, w.table_growth, w.table_comp, w.table_volatility):
            self.assertEqual(table.rowCount(), 0)
        self.assertFalse(w.report_workspace.valid)
        self.assertEqual(w.txt_laporan.toPlainText(), '')
        with patch.object(QMessageBox, 'warning'):
            self.assertFalse(w._can_export())

    def test_table_refresh_does_not_fill_missing_source_columns_with_zero(self):
        w = self.window
        name = next(iter(w.extracted_data['tms']))
        w.extracted_data['tms'][name] = [1, 2, 3]
        original = copy.deepcopy(w.extracted_data)
        w._recalculate_and_refresh()
        self.assertEqual(w.extracted_data, original)
        self.assertTrue(any(row['region'] == name and row['status'] == 'Belum lengkap'
                            for row in w.analysis_result['quality']))

    def test_failed_period_save_restores_previous_display(self):
        w = self.window
        data = copy.deepcopy(w.extracted_data)
        first = next(iter(data['aktif']))
        data['aktif'][first]['total'] += 10
        data['aktif'][first]['lk'] += 10
        path = self.root / 'TW4.pdpb'
        path.write_text(json.dumps(dict(extracted_data=data)), encoding='utf-8')
        record, _ = self.library.add(path, '2026-4', 'TW IV')
        self.library.primary['2026-4'] = record['id']
        self.library.baselines['2026-4'] = dict(w.pemilih_awal_dict)
        with patch.object(self.library, 'save', side_effect=OSError('disk full')), patch.object(QMessageBox, 'critical'):
            self.assertFalse(w._activate_period('2026-4'))
        self.assertEqual(self.library.active, '2026-3')
        self.assertEqual(w.summary_stats['tot_kpu'], 126542)
        self.assertEqual(w.kpi_aktif.lbl_value.text(), '126.542')
        self.assertIn('Triwulan III', w.current_period_label())

    def test_backup_and_restore_actions_recover_active_data(self):
        w = self.window
        destination = self.root / 'backup.zip'
        with patch.object(ui.QFileDialog, 'getSaveFileName', return_value=(str(destination), '')), patch.object(QMessageBox, 'information'):
            w.backup_periods_action()
        self.assertEqual(inspect_backup(destination)['sources'], 1)
        record = self.library.primary_record('2026-3')
        self.library.remove(record['id'])
        w._clear_active_data()
        with patch.object(ui.QFileDialog, 'getOpenFileName', return_value=(str(destination), '')), patch.object(QMessageBox, 'question', return_value=QMessageBox.Yes):
            w.restore_periods_action()
        self.assertEqual(w.summary_stats['tot_kpu'], 126542)
        self.assertEqual(w.period_library.status(w.period_library.primary_record('2026-3')), 'Siap')

    def test_preferences_and_two_quarter_forecast_rule(self):
        w = self.window
        w.change_text_size(2)
        w.toggle_theme()
        w.combo_pdf_design.setCurrentIndex(w.combo_pdf_design.findData('visual'))
        self.assertEqual(self.preferences.value('text_size', type=int), 16)
        self.assertTrue(self.preferences.value('dark_mode', type=bool))
        self.assertEqual(self.preferences.value('pdf_design'), 'visual')
        first = analysis_from_summary(w.summary_stats, '2026-2', extracted_data=w.extracted_data)
        second = analysis_from_summary(w.summary_stats, '2026-3', extracted_data=w.extracted_data)
        self.assertTrue(w._projection_ready([first, second]))
        self.assertEqual(w._projection_ready([first, second]), w._trend_projection_ready([first, second]))
        second['sort_key'] = [2026, 12, 1, 0]
        second['period'] = '2026-4'
        self.assertFalse(w._projection_ready([first, second]))

    def test_selected_file_and_final_action_show_distinct_periods(self):
        w = self.window
        data = copy.deepcopy(w.extracted_data)
        path = self.root / 'TW4.pdpb'
        path.write_text(json.dumps(dict(extracted_data=data)), encoding='utf-8')
        record, _ = self.library.add(path, '2026-4', 'Draf TW IV')
        w.refresh_timeline_ui()
        w.table_timeline_repo.selectRow(w._visible_records.index(record))
        self.assertIn('Triwulan IV', w.lbl_record_selection.text())
        self.assertIn('TW III 2026', w.btn_finalize.text())
        w.btn_use_record.click()
        self.assertEqual(self.library.active, '2026-4')
        self.assertIn('TW IV 2026', w.btn_finalize.text())
        self.assertIn('Triwulan IV', w.current_period_label())

    def test_every_pdf_design_saves_exact_preview_and_disclaimer_is_last(self):
        w = self.window
        for design in ('editorial', 'formal', 'visual'):
            w.combo_pdf_design.setCurrentIndex(w.combo_pdf_design.findData(design))
            self.assertTrue(w.report_workspace.ensure_preview())
            preview = w.report_workspace.path.read_bytes()
            document = w.report_workspace.document
            text = '\n'.join(document.getAllText(i).text() for i in range(document.pageCount()))
            self.assertIn('126.542', text)
            self.assertEqual(text.count('Kami dari Bawaslu'), 1)
            self.assertIn('Kami dari Bawaslu', document.getAllText(document.pageCount()-1).text())
            destination = self.root / (design + '.pdf')
            with patch('report_workspace.QFileDialog.getSaveFileName', return_value=(str(destination), '')), patch.object(QMessageBox, 'question', return_value=QMessageBox.No):
                w.export_pdf_action()
            self.assertEqual(destination.read_bytes(), preview)
        w._clear_active_data()
        self.assertFalse(w.report_workspace.valid)
        self.assertEqual(w.report_workspace.document.pageCount(), 0)

    def test_shortcuts_charts_tps_drilldown_filter_and_volatility_order(self):
        w = self.window
        shortcuts = {sc.key().toString(): sc for sc in w.findChildren(ui.QShortcut)}
        for seq, expected_idx in (('Ctrl+4', 5), ('Ctrl+5', 3), ('Ctrl+6', 4)):
            self.assertIn(seq, shortcuts)
            shortcuts[seq].activated.emit()
            self.assertEqual(w.stacked_pages.currentIndex(), expected_idx)

        for ax in (w.ax_tms_reason, w.ax_dis_types):
            self.assertGreater(len(ax.patches), 0)
            self.assertGreater(len([lbl.get_text() for lbl in ax.get_yticklabels() if lbl.get_text()]), 0)

        with patch.object(w, 'show_region_details') as spy:
            w.uji_petik_page.table_tps_notes.cellClicked.emit(0, 0)
            spy.assert_called_once()

        vol = w.table_volatility
        self.assertGreater(vol.rowCount(), 1)
        gross_vals = [int(vol.item(r, 6).text().replace('.', '')) for r in range(vol.rowCount() - 1)]
        self.assertEqual(gross_vals, sorted(gross_vals, reverse=True))
        for r in range(vol.rowCount() - 1):
            label = vol.item(r, 9).text()
            self.assertFalse(any(q in label for q in ('Q1', 'Q2', 'Q3', 'Q4')))

        w._filter_data_tables('RATOLINDO')
        self.assertFalse(vol.isRowHidden(vol.rowCount() - 1))
        visible_vol = [vol.item(r, 1).text() for r in range(vol.rowCount() - 1) if not vol.isRowHidden(r)]
        self.assertEqual(visible_vol, ['RATOLINDO'])
        sample_tbl = w.uji_petik_page.table_sample
        self.assertFalse(sample_tbl.isRowHidden(sample_tbl.rowCount() - 1))
        visible_sample = [sample_tbl.item(r, 1).text() for r in range(sample_tbl.rowCount() - 1) if not sample_tbl.isRowHidden(r)]
        self.assertEqual(visible_sample, ['RATOLINDO'])
        w._filter_data_tables('')

    def test_executive_report_tps_thresholds_and_clean_spelling(self):
        w = self.window
        txt = w.txt_laporan.toPlainText()
        if not txt.strip():
            w.generate_laporan_eksekutif()
            txt = w.txt_laporan.toPlainText()
        self.assertIn('300', txt)
        self.assertIn('500', txt)
        self.assertNotIn('Tojo Una-una', txt)
        self.assertNotIn('hak pilih masyarakat yang tetap', txt)


    def test_new_voter_percentages_are_visible_in_the_app(self):
        w = self.window
        table = w.table_baru
        self.assertEqual(table.columnCount(), 11)
        self.assertEqual([table.horizontalHeaderItem(c).text() for c in range(8, 11)],
                         ['% Baru Lk', '% Baru Pr', '% Baru dari Aktif'])
        checked = 0
        for r in range(table.rowCount()):
            number = lambda col: int(table.item(r, col).text().replace('.', ''))
            total, lk, pr = number(4), number(2), number(3)
            if total:
                checked += 1
                self.assertEqual(table.item(r, 8).text(), f'{ui.decimal_angka(lk / total * 100, 1)}%')
                self.assertEqual(table.item(r, 9).text(), f'{ui.decimal_angka(pr / total * 100, 1)}%')
                self.assertTrue(table.item(r, 10).text().endswith('%'))
            else:
                self.assertEqual(table.item(r, 8).text(), '—')
        self.assertGreater(checked, 0)
        self.assertIn('L ', w.kpi_aktif.lbl_sub.text())
        self.assertIn('P ', w.kpi_aktif.lbl_sub.text())
        self.assertIn('L ', w.kpi_ubah.lbl_sub.text())
        self.assertIn('P ', w.kpi_ubah.lbl_sub.text())
        self.assertIn('laki-laki', w.kpi_baru.toolTip())
        self.assertIn('perempuan', w.lbl_baru_pie_note.text())
        self.assertEqual([t.get_text() for t in w.ax_baru_pie.get_yticklabels()],
                         ['Pemilih aktif', 'Pemilih baru', 'Perbaikan data'])
        self.assertEqual(w.ax_baru_pie.get_xlim(), (0.0, 100.0))
        sr_lo, sr_hi = w.uji_petik_page.ax_demog_sr.get_xlim()
        self.assertGreater(sr_lo, 0.0)
        self.assertLess(sr_lo, 100.0)
        self.assertGreater(sr_hi, 100.0)
        # New dedicated Data & Periode tabs: Proporsi gender & Pertumbuhan kecamatan, Periode dan arsip last
        self.assertEqual(w.table_gender.rowCount(), 12)
        self.assertEqual(w.table_growth.rowCount(), 13)
        w.combo_gender_scope.setCurrentText('Pemilih baru')
        self.assertIn('Pemilih baru', w.ax_gender_kec.get_title(loc='left'))
        w.combo_gender_scope.setCurrentText('Pemilih aktif')
        w._filter_data_tables('RATOLINDO')
        self.assertEqual([w.table_gender.item(r, 1).text() for r in range(w.table_gender.rowCount()) if not w.table_gender.isRowHidden(r)], ['RATOLINDO'])
        self.assertFalse(w.table_growth.isRowHidden(w.table_growth.rowCount() - 1))
        self.assertEqual([w.table_growth.item(r, 1).text() for r in range(w.table_growth.rowCount() - 1) if not w.table_growth.isRowHidden(r)], ['RATOLINDO'])
        w._filter_data_tables('')
        w._open_period_archive_tab()
        self.assertEqual(w.data_tabs.currentIndex(), w.data_tabs.count() - 1)
        w._focus_table_filter()
        self.assertEqual(w.data_tabs.currentIndex(), 0)
        w._switch_nav_page(2)
        w.btn_sampling_plan.click()
        self.assertEqual(w.stacked_pages.currentIndex(), 5)
        self.assertEqual(w.uji_petik_page.tabs.currentIndex(), 0)
        w._switch_nav_page(2)
        w.btn_district_notes.click()
        self.assertEqual(w.stacked_pages.currentIndex(), 5)
        self.assertEqual(w.uji_petik_page.tabs.currentIndex(), 2)

    def test_print_button_sends_the_preview_pages_to_the_printer(self):
        from PySide6.QtPdf import QPdfDocument
        from PySide6.QtPrintSupport import QPrinter, QPrintDialog
        w = self.window
        ws = w.report_workspace
        self.assertTrue(ws.btn_print.isEnabled())
        self.assertEqual(ws.btn_print.text(), 'Cetak')
        self.assertTrue(ws.ensure_preview())
        pages = ws.document.pageCount()
        out = self.root / 'cetak.pdf'

        class FakeDialog:
            DialogCode = QPrintDialog.DialogCode
            PrintDialogOption = QPrintDialog.PrintDialogOption
            result = QPrintDialog.DialogCode.Accepted

            def __init__(self, printer, parent=None):
                self.printer = printer

            def setWindowTitle(self, *_): pass
            def setOption(self, *_): pass
            def setMinMax(self, *_): pass

            def exec(self):
                if FakeDialog.result == QPrintDialog.DialogCode.Accepted:
                    self.printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
                    self.printer.setOutputFileName(str(out))
                return FakeDialog.result

        with patch('report_workspace.QPrintDialog', FakeDialog), patch.object(QMessageBox, 'warning', return_value=QMessageBox.Yes):
            FakeDialog.result = QPrintDialog.DialogCode.Rejected
            ws.print_pdf()
            self.assertFalse(out.exists())
            FakeDialog.result = QPrintDialog.DialogCode.Accepted
            ws.print_pdf()
        self.assertTrue(out.is_file())
        document = QPdfDocument()
        document.load(str(out))
        try:
            self.assertEqual(document.pageCount(), pages)
        finally:
            document.close()
        self.assertIn('dikirim ke printer', w.statusBar().currentMessage())


if __name__ == '__main__':
    unittest.main()
