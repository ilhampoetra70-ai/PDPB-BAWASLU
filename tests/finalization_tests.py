"""Quarter archives and real-window continuity, always using isolated libraries."""
import copy
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication, QMessageBox, QTextEdit
from PySide6.QtPdf import QPdfDocument
import Aplikasi_PDPB_PySide6 as ui
from period_library import PeriodLibrary, fingerprint, previous_period
from tests.pdf_export_tests import fixture


def fixture_data():
    summary = fixture()
    data = {key: {} for key in ('aktif', 'tms', 'baru_ubah', 'disabilitas')}
    baseline = {}
    for name, row in summary['per_kec'].items():
        baseline[name] = row['c3']
        data['aktif'][name] = dict(total=row['total_kpu'], lk=row['lk'], pr=row['pr'], tps=row['tps'])
        data['tms'][name] = list(row['tms_list'])
        data['disabilitas'][name] = list(row['dis_list'])
        data['baru_ubah'][name] = dict(total_baru=row['total_baru'], baru_lk=row['total_baru'], baru_pr=0,
                                       total_ubah=3, ubah_lk=3, ubah_pr=0)
    return data, baseline, summary


def register(library, path, period='2026-3'):
    record, _ = library.add(str(path), period, 'uji')
    library.primary[period] = record['id']
    data, baseline, summary = fixture_data()
    library.set_baseline(period, baseline)
    return record, data, baseline, summary


class FinalLibraryTests(unittest.TestCase):
    def test_migration_backup_restart_and_independent_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source.mhtml'
            source.write_bytes(b'original source')
            path = root / 'library.json'
            old = dict(version=1, records=[], primary={}, active=None, baselines={})
            path.write_text(json.dumps(old), encoding='utf-8')
            library = PeriodLibrary(path)
            self.assertEqual(library.finals, {})
            record, data, baseline, summary = register(library, source)
            library.active = '2026-3'
            final = library.finalize('2026-3', data, baseline, summary, note='Pleno selesai')
            data['aktif'][next(iter(baseline))]['total'] = 1
            final['summary']['tot_kpu'] = 1
            source.unlink()
            loaded = PeriodLibrary(path)
            self.assertEqual(json.loads(path.with_name('library.v1.backup.json').read_text()), old)
            self.assertTrue(loaded.is_final('2026-3'))
            self.assertEqual(loaded.final_snapshot('2026-3')['summary']['tot_kpu'], 12060)
            self.assertEqual(loaded.final_snapshot('2026-3')['analysis']['total_kpu'], 12060)
            self.assertEqual(loaded.status(record), 'Perlu tautkan ulang')
            returned = loaded.final_snapshot('2026-3')
            returned['extracted_data']['aktif'].clear()
            self.assertEqual(len(loaded.final_snapshot('2026-3')['extracted_data']['aktif']), 12)

    def test_guards_revisions_and_rollback_on_write_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source.mhtml'
            source.write_bytes(b'original source')
            library = PeriodLibrary(root / 'library.json')
            record, data, baseline, summary = register(library, source)
            before = library.path.read_bytes()
            with patch.object(library, 'save', side_effect=OSError('disk full')):
                with self.assertRaises(OSError):
                    library.finalize('2026-3', data, baseline, summary)
            self.assertFalse(library.is_final('2026-3'))
            self.assertEqual(library.path.read_bytes(), before)
            first = library.finalize('2026-3', data, baseline, summary)
            for action in (lambda: library.set_baseline('2026-3', baseline),
                           lambda: library.remove(record['id']),
                           lambda: library.finalize('2026-3', data, baseline, summary)):
                with self.assertRaises(ValueError):
                    action()
            with self.assertRaises(ValueError):
                library.reopen('2026-3', '')
            library.reopen('2026-3', 'Koreksi berita acara')
            source.unlink()
            second = library.finalize('2026-3', data, baseline, summary, source_kind='final_archive')
            self.assertEqual(second['revision'], 2)
            self.assertEqual(second['reopened_from']['previous_final_id'], first['id'])
            self.assertEqual(library.finals['2026-3'][0], first)
            self.assertTrue(library.is_final('2026-3'))

    def test_reused_path_stale_source_incomplete_data_and_year_rollover(self):
        self.assertEqual(previous_period('2027-1'), '2026-4')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'Sidalih.mhtml'
            source.write_bytes(b'TW3')
            library = PeriodLibrary(root / 'library.json')
            record, data, baseline, summary = register(library, source)
            with self.assertRaises(ValueError):
                library.add(source, '2026-4', 'new quarter')
            source.write_bytes(b'TW4')
            with self.assertRaises(ValueError):
                library.finalize('2026-3', data, baseline, summary)
            source.write_bytes(b'TW3')
            incomplete = copy.deepcopy(data)
            incomplete['aktif'].pop(next(iter(baseline)))
            with self.assertRaises(ValueError):
                library.finalize('2026-3', incomplete, baseline, summary)
            library.finalize('2026-3', data, baseline, summary)
            source.write_bytes(b'TW4')
            next_record, added = library.add(source, '2026-4', 'new quarter')
            self.assertTrue(added)
            self.assertNotEqual(next_record['id'], record['id'])
            self.assertEqual(library.final_snapshot('2026-3')['summary']['tot_kpu'], 12060)


class FinalWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def close_window(self, window):
        window.close()
        window.deleteLater()
        self.app.processEvents()
        ui.plt.close('all')

    def test_real_tw3_final_survives_missing_source_and_supplies_tw4(self):
        from tests.fixtures import get_or_create_sidalih_fixture
        source = Path(__file__).resolve().parent.parent / 'SIDALIH PASCA PEMUTAKHIRAN.mhtml'
        original_hash = fingerprint(source) if source.exists() else None
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(ui, 'PeriodLibrary', side_effect=lambda: PeriodLibrary(Path(folder) / 'library.json')), \
             patch.object(QMessageBox, 'critical', side_effect=lambda *a: self.fail(a[-1])):
            root = Path(folder)
            tw3 = get_or_create_sidalih_fixture(root, 'Sidalih.mhtml')
            window = ui.MainWindowPDPB()
            record, _ = window.period_library.add(str(tw3), '2026-3', 'TW III')
            window.period_library.primary['2026-3'] = record['id']
            self.assertTrue(window._activate_period('2026-3'))
            self.assertFalse(window.period_library.is_final('2026-3'))
            with patch.object(window, '_review_finalization', return_value=None):
                window.finalize_period_action()
            self.assertFalse(window.period_library.is_final('2026-3'))
            with patch.object(window, '_review_finalization', return_value='Uji terisolasi; bukan finalisasi data pengguna'):
                window.btn_finalize.click()
            library = window.period_library
            final = library.final_snapshot('2026-3')
            self.assertTrue(library.is_final('2026-3'))
            self.assertFalse(window.btn_finalize.isEnabled())
            self.assertTrue(window.btn_reopen.isEnabled())
            self.assertEqual(final['summary']['tot_kpu'], 126542)
            baseline = {k: row['total_kpu'] for k, row in final['summary']['per_kec'].items()}
            tw3.unlink()
            self.close_window(window)

            window = ui.MainWindowPDPB()
            self.assertEqual(window.current_final_id, final['id'])
            self.assertEqual(window.summary_stats['tot_kpu'], 126542)
            self.assertTrue(window._can_export())
            with patch.object(QMessageBox, 'information') as notice:
                window.open_baseline_dialog()
                notice.assert_called_once()

            # A different next-quarter total proves that history is not reread from its old path.
            data = copy.deepcopy(final['extracted_data'])
            for name in baseline:
                data['tms'][name] = [0] * 9
                data['baru_ubah'][name] = dict(total_baru=0, total_ubah=0, baru_lk=0, baru_pr=0, ubah_lk=0, ubah_pr=0)
            name = next(iter(baseline))
            data['aktif'][name]['total'] += 10
            data['aktif'][name]['lk'] += 10
            data['baru_ubah'][name].update(total_baru=10, baru_lk=10)
            tw4 = root / 'TW4.pdpb'
            tw4.write_text(json.dumps(dict(type='PDPB_REVISION_SNAPSHOT', periode='Triwulan IV Tahun 2026',
                                         extracted_data=data, pemilih_awal_dict=baseline)), encoding='utf-8')
            record, _ = window.period_library.add(str(tw4), '2026-4', 'Uji TW IV')
            window.refresh_timeline_ui()
            window.table_timeline_repo.selectRow(window._visible_records.index(record))
            window.set_selected_primary()
            self.assertEqual(window.summary_stats['tot_kpu'], 126552)
            self.assertEqual(window.pemilih_awal_dict, baseline)
            self.assertEqual(window.summary_stats['discrepancies'], [])
            self.assertEqual(window.period_library.baseline_sources['2026-4']['final_id'], final['id'])
            self.assertEqual([d['total_kpu'] for d in window._dashboard_history()], [126542, 126552])
            self.assertEqual([d['state'] for d in window.timeline_datasets], ['Final', 'Draf'])
            self.assertLessEqual(window.table_timeline_repo.rowHeight(0), 44)
            self.assertIn('Final', window.table_timeline_repo.item(0, 1).text())

            output = root / 'continuity.pdf'
            with patch.object(ui.QFileDialog, 'getSaveFileName', return_value=(str(output), '')), \
                 patch.object(QMessageBox, 'question', return_value=QMessageBox.No):
                window.export_pdf_action()
            pdf = QPdfDocument()
            pdf.load(str(output))
            pdf_text = '\n'.join(pdf.getAllText(i).text() for i in range(pdf.pageCount()))
            self.assertIn('126.542', pdf_text)
            self.assertIn('126.552', pdf_text)
            self.assertIn('TRIWULAN IV TAHUN 2026', pdf_text)
            pdf.close()
            del pdf

            audit = os.environ.get('PDPB_FINAL_AUDIT_DIR')
            if audit:
                target = Path(audit)
                target.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(output, target / 'Uji_Kesinambungan_TW3_TW4.pdf')
                window._switch_nav_page(1)
                window.show()
                self.app.processEvents()
                window.grab().save(str(target / 'Draf_TW4_dari_Final_TW3.png'))
                window._activate_period('2026-3')
                self.app.processEvents()
                window.grab().save(str(target / 'Final_TW3_tanpa_berkas_asal.png'))
                (target / 'hasil_verifikasi.json').write_text(json.dumps(dict(
                    isolated_test=True, original_unchanged=(fingerprint(source) == original_hash) if original_hash else True,
                    tw3_final=126542, tw4_synthetic=126552, tw4_baseline=sum(baseline.values()),
                    history=[126542,126552], source_removed_before_restart=True,
                    pdf_history_verified=True), indent=2), encoding='utf-8')
            self.close_window(window)
        if original_hash is not None:
            self.assertEqual(fingerprint(source), original_hash)

    def test_reopen_revise_provenance_and_manual_baseline_preserved(self):
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(ui, 'PeriodLibrary', side_effect=lambda: PeriodLibrary(Path(folder) / 'library.json')), \
             patch.object(QMessageBox, 'critical', side_effect=lambda *a: self.fail(a[-1])):
            root = Path(folder)
            data, baseline, summary = fixture_data()
            source = root / 'current.pdpb'
            source.write_text(json.dumps(dict(extracted_data=data, pemilih_awal_dict=baseline)), encoding='utf-8')
            window = ui.MainWindowPDPB()
            record, _ = window.period_library.add(str(source), '2026-4', 'Uji TW4')
            window.period_library.primary['2026-4'] = record['id']
            window.period_library.set_baseline('2026-4', baseline)
            window._activate_period('2026-4')
            with patch.object(window, '_review_finalization', return_value='Final uji'):
                window.finalize_period_action()
            first = window.period_library.final_snapshot('2026-4')
            # Year rollover automatically uses the preceding final quarter.
            self.assertEqual(sum(window._period_baseline('2027-1').values()), 12060)
            source.unlink()
            def accept_reopen(dialog):
                dialog.findChild(QTextEdit).setPlainText('Pembetulan pemilih awal')
                return 1
            with patch.object(ui.QDialog, 'exec', accept_reopen):
                window.btn_reopen.click()
            self.assertFalse(window.period_library.is_final('2026-4'))
            self.assertTrue(window.current_saved_draft)
            revised = dict(window.pemilih_awal_dict)
            revised[next(iter(revised))] += 1
            window.period_library.set_baseline('2026-4', revised)
            window.pemilih_awal_dict = revised
            window._recalculate_and_refresh()
            with patch.object(window, '_review_finalization', return_value='Perbaikan uji'):
                window.finalize_period_action()
            self.assertEqual(len(window.period_library.finals['2026-4']), 2)
            self.assertEqual(window.period_library.finals['2026-4'][0], first)
            self.assertEqual(sum(window._period_baseline('2027-1').values()), 12060)
            self.assertEqual(window.period_library.baseline_sources['2027-1']['final_id'], first['id'])
            source.write_text(json.dumps(dict(extracted_data=data, pemilih_awal_dict=baseline)), encoding='utf-8')
            record, _ = window.period_library.add(str(source), '2027-1', 'Uji TW1')
            window.period_library.primary['2027-1'] = record['id']
            window._activate_period('2027-1')
            self.assertIn('Acuan final sudah diperbarui', window.lbl_final_status.text())
            # Keep saved values; flag their old final reference rather than rewrite them.
            values = window._period_baseline('2027-1')
            values[next(iter(values))] += 7
            window.period_library.set_baseline('2027-1', values)
            self.assertEqual(window._period_baseline('2027-1'), values)
            self.close_window(window)

    def test_snapshot_finalization_requires_period_and_explicit_acceptance(self):
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(ui, 'PeriodLibrary', side_effect=lambda: PeriodLibrary(Path(folder) / 'library.json')), \
             patch.object(QMessageBox, 'critical', side_effect=lambda *a: self.fail(a[-1])):
            root = Path(folder)
            data, baseline, _ = fixture_data()
            source = root / 'draft.pdpb'
            source.write_text(json.dumps(dict(type='PDPB_REVISION_SNAPSHOT', periode='Triwulan II Tahun 2028',
                                         extracted_data=data, pemilih_awal_dict=baseline)), encoding='utf-8')
            window = ui.MainWindowPDPB()
            window._load_snapshot_file(str(source), notify=False)
            self.assertTrue(window.preview_period)
            self.assertEqual(window.period_library.finals, {})
            with patch.object(window, '_confirm_import_period', return_value=('2028-2', 'Koreksi uji')), \
                 patch.object(window, '_review_finalization', return_value='Disetujui untuk uji'):
                window.finalize_period_action()
            self.assertFalse(window.preview_period)
            self.assertTrue(window.period_library.is_final('2028-2'))
            source.unlink()
            self.close_window(window)
            reopened = ui.MainWindowPDPB()
            self.assertEqual(reopened.summary_stats['tot_kpu'], 12060)
            self.assertTrue(reopened._can_export())
            self.close_window(reopened)


if __name__ == '__main__':
    unittest.main()
