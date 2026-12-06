"""Small offscreen smoke test for the modern period workflow."""

import os
import json
import copy
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QMessageBox
import matplotlib.pyplot as plt
import Aplikasi_PDPB_PySide6 as ui
from Aplikasi_PDPB_PySide6 import MainWindowPDPB
import pdpb_core as core
from period_library import PeriodLibrary
from tests.fixtures import get_or_create_sidalih_fixture


class PeriodWorkflowTest(unittest.TestCase):
    def test_import_primary_active_and_restart(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            prefs = QSettings(str(Path(folder) / "prefs.ini"), QSettings.IniFormat)
            seed = get_or_create_sidalih_fixture(folder, "seed.mhtml")
            tw3 = Path(folder) / "source_3.mhtml"
            tw4a = Path(folder) / "source_4a.mhtml"
            tw4b = Path(folder) / "source_4b.mhtml"
            for target in (tw3, tw4a, tw4b):
                shutil.copyfile(seed, target)
            for target in (tw4a, tw4b):
                target.write_bytes(target.read_bytes().replace(b"Triwulan 3 Tahun 2026", b"Triwulan 4 Tahun 2026"))
            with patch("Aplikasi_PDPB_PySide6.PeriodLibrary", side_effect=lambda: PeriodLibrary(Path(folder) / "library.json")), \
                 patch.object(ui, "QSettings", return_value=prefs), \
                 patch("Aplikasi_PDPB_PySide6.QMessageBox.critical", side_effect=AssertionError):
                window = MainWindowPDPB()
                with patch("Aplikasi_PDPB_PySide6.QDialog.exec", return_value=1):
                    tag, revision = window._confirm_import_period(str(tw4a), "2026-4", False,
                                                                   {"tahapan": "PDPB Triwulan IV Tahun 2026"})
                self.assertEqual(tag, "2026-4")
                self.assertEqual(revision, "source_4a")
                with patch.object(window, "_confirm_import_period", return_value=("2026-3", "awal")), \
                     patch("Aplikasi_PDPB_PySide6.QMessageBox.question", return_value=QMessageBox.Yes):
                    window._load_sidalih_file(str(tw3))
                self.assertEqual(window.current_file, str(tw3))
                self.assertEqual(window.period_library.active, "2026-3")
                self.assertEqual(window.summary_stats["tot_kpu"], 126542)

                with patch.object(window, "_confirm_import_period", side_effect=[("2026-4", "revisi A"), ("2026-4", "revisi B")]), \
                     patch("Aplikasi_PDPB_PySide6.QMessageBox.question", return_value=QMessageBox.No):
                    window._load_sidalih_file(str(tw4a))
                    window._load_sidalih_file(str(tw4b))
                self.assertEqual(window.current_file, str(tw3))
                self.assertEqual(len(window.period_library.records), 3)
                window.table_timeline_repo.selectRow(1)
                window.set_selected_primary()
                self.assertEqual(window.current_file, str(tw4a))
                self.assertEqual(window.current_period_label(), "Triwulan IV Tahun 2026")
                self.assertEqual(len(window.timeline_datasets), 2)
                self.assertEqual(window.pemilih_awal_dict["AMPANA KOTA"],
                                 window.timeline_datasets[0]["per_kec"]["AMPANA KOTA"]["aktif"])
                positions, labels = window._trend_positions([
                    {"sort_key": (2026, 9)}, {"sort_key": (2027, 3)}])
                self.assertEqual(positions, [0, 2])
                self.assertIn("(jeda)", labels[1])
                window.period_library.baselines["2026-4"]["AMPANA KOTA"] += 1
                window.period_library.save()
                window.table_timeline_repo.selectRow(2)
                window.set_selected_primary()
                self.assertEqual(window.current_file, str(tw4b))
                window.close()
                window.deleteLater()
                app.processEvents()
                plt.close('all')

                reopened = MainWindowPDPB()
                self.assertEqual(reopened.current_file, str(tw4b))
                self.assertEqual(reopened.pemilih_awal_dict["AMPANA KOTA"],
                                 reopened.timeline_datasets[0]["per_kec"]["AMPANA KOTA"]["aktif"] + 1)
                snapshot = Path(folder) / "current.pdpb"
                with patch("Aplikasi_PDPB_PySide6.QFileDialog.getSaveFileName", return_value=(str(snapshot), "")), \
                     patch("Aplikasi_PDPB_PySide6.QMessageBox.information"):
                    reopened.save_snapshot_action()
                self.assertEqual(json.loads(snapshot.read_text(encoding="utf-8"))["periode"],
                                 "Triwulan IV Tahun 2026")

                excel = Path(folder) / "current.xlsx"
                with patch("Aplikasi_PDPB_PySide6.QFileDialog.getSaveFileName", return_value=(str(excel), "")), \
                     patch("Aplikasi_PDPB_PySide6.QMessageBox.question", return_value=QMessageBox.No):
                    reopened.export_excel_action()
                self.assertTrue(excel.exists())
                from openpyxl import load_workbook
                book = load_workbook(excel, read_only=True)
                self.assertIn("Triwulan IV Tahun 2026", book.worksheets[0]["A11"].value)
                book.close()

                docx = Path(folder) / "current.docx"
                with patch("Aplikasi_PDPB_PySide6.QFileDialog.getSaveFileName", return_value=(str(docx), "")), \
                     patch("Aplikasi_PDPB_PySide6.QMessageBox.question", return_value=QMessageBox.No):
                    reopened.export_docx_action()
                self.assertTrue(docx.exists())
                with zipfile.ZipFile(docx) as package:
                    self.assertIn("TRIWULAN IV TAHUN 2026", package.read("word/document.xml").decode("utf-8"))

                pdf = Path(folder) / "current.pdf"
                with patch("Aplikasi_PDPB_PySide6.QFileDialog.getSaveFileName", return_value=(str(pdf), "")), \
                     patch("report_workspace.QMessageBox.warning", return_value=QMessageBox.Yes), \
                     patch("Aplikasi_PDPB_PySide6.QMessageBox.question", return_value=QMessageBox.No):
                    reopened.export_pdf_action()
                self.assertTrue(pdf.exists())
                try:
                    from pdfminer.high_level import extract_text
                except ImportError:
                    pass
                else:
                    self.assertIn("TRIWULAN IV TAHUN 2026", extract_text(str(pdf)))

                proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
                proxy.summary_stats = reopened.summary_stats
                proxy.timeline_datasets = copy.deepcopy(reopened.timeline_datasets)
                proxy.timeline_datasets[1]["sort_key"] = (2027, 3, 1, 0)
                proxy.require_consecutive_periods = True
                proxy.combo_mode_tahapan = reopened.combo_mode_tahapan
                proxy.periode_entry = type("Entry", (), {"get": lambda self: "Triwulan I Tahun 2027"})()
                paths, metrics = proxy.generate_report_diagrams(folder)
                self.assertFalse(proxy.report_projection_available)
                gap_docx = Path(folder) / "gap.docx"
                proxy._build_python_docx(str(gap_docx), paths, metrics, "Triwulan I Tahun 2027")
                with zipfile.ZipFile(gap_docx) as package:
                    report = package.read("word/document.xml").decode("utf-8")
                    self.assertIn("Perkiraan belum ditampilkan", report)
                    self.assertIn("TRIWULAN I TAHUN 2027", report)
                reopened.close()
                reopened.deleteLater()
                app.processEvents()
                plt.close('all')

                moved = Path(folder) / "relocated_4b.mhtml"
                shutil.move(tw4b, moved)
                missing = MainWindowPDPB()
                self.assertFalse(missing.current_file)
                self.assertEqual(missing.table_timeline_repo.item(2, 3).text(), "Perlu tautkan ulang")
                missing.table_timeline_repo.selectRow(2)
                with patch("Aplikasi_PDPB_PySide6.QFileDialog.getOpenFileName", return_value=(str(moved), "")):
                    missing.relink_selected_record()
                self.assertEqual(missing.current_file, str(moved))
                missing.close()
                missing.deleteLater()
                app.processEvents()
                plt.close('all')


if __name__ == "__main__":
    unittest.main()
