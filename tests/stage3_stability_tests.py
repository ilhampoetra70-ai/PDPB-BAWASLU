"""Regression tests for Tahap 3 UI stability, Matplotlib leaks, persistence, and PDF preflight."""
import copy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PDPB_DISABLE_AUTO_UPDATE_CHECK", "1")
os.environ.setdefault("PDPB_DISABLE_SETUP_WIZARD", "1")

from PySide6.QtWidgets import QApplication, QTableWidgetItem

import app_profile
from app_style import ReadableTable
import period_backup
from period_library import PeriodLibrary
from period_workflow import BaselineEditorDialog
import report_content
import report_pdf


class Stage3StabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_zero_matplotlib_pyplot_figure_warnings_on_multiple_windows(self):
        import Aplikasi_PDPB_PySide6 as ui

        with tempfile.TemporaryDirectory() as folder:
            prefs = ui.QSettings(str(Path(folder) / "prefs.ini"), ui.QSettings.IniFormat)
            with patch.object(ui, "QSettings", return_value=prefs), \
                 patch.object(ui, "PeriodLibrary", side_effect=lambda: PeriodLibrary(Path(folder) / "periods.json")), \
                 patch.object(ui.MainWindowPDPB, "autoload_initial_file"), \
                 warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", RuntimeWarning)
                for _ in range(2):
                    win = ui.MainWindowPDPB()
                    win.close()
                    win.deleteLater()
                self.app.processEvents()
        fig_warnings = [
            str(w.message) for w in caught
            if "More than 20 figures have been opened" in str(w.message)
        ]
        self.assertEqual(fig_warnings, [])

    def test_readable_table_set_row_hidden_syncs_frozen_table(self):
        tbl = ReadableTable()
        tbl.setRowCount(3)
        tbl.setColumnCount(4)
        for r in range(3):
            for c in range(4):
                tbl.setItem(r, c, QTableWidgetItem(f"R{r}C{c}"))
        tbl.setRowHidden(1, True)
        self.assertTrue(tbl.isRowHidden(1))
        self.assertTrue(tbl.frozen.isRowHidden(1))
        tbl.setRowHidden(1, False)
        self.assertFalse(tbl.frozen.isRowHidden(1))

    def test_baseline_editor_accepts_indonesian_dots_and_drops_stale_keys(self):
        dlg = BaselineEditorDialog(
            {"STALE_REGION": 9999, "AMPANA KOTA": 1000},
            "Triwulan III Tahun 2026",
            regions=["AMPANA KOTA", "RATOLINDO"],
            unit_label="Kecamatan",
        )
        self.assertNotIn("STALE_REGION", dlg.updated_dict)
        dlg.table.item(0, 2).setText("22.045")
        dlg.table.item(1, 2).setText("15.300")
        dlg.save_and_apply()
        self.assertEqual(dlg.updated_dict, {"AMPANA KOTA": 22045, "RATOLINDO": 15300})

    def test_period_library_save_recovers_from_corrupt_disk_file_and_restore_previous(self):
        with tempfile.TemporaryDirectory() as tmp:
            idx_path = Path(tmp) / "period_library.json"
            with self.assertRaises(ValueError) as ctx:
                period_backup.restore_previous(idx_path)
            self.assertIn("belum tersedia", str(ctx.exception))

            lib = PeriodLibrary(idx_path)
            lib.save()
            idx_path.write_text("{CORRUPT JSON", encoding="utf-8")
            lib.active = "2026-3"
            lib.save()
            reloaded = PeriodLibrary(idx_path)
            self.assertEqual(reloaded.active, "2026-3")

    def test_report_content_bars_preflight_long_kabkota_and_html_escaping(self):
        svg = report_content.bars(
            "kepadatan-tps",
            ["Kabupaten Banggai Kepulauan", "Kabupaten Parigi Moutong", "Kota Palu"],
            [520, 410, 290],
            visual=True,
            statuses=[">500 (Pilkada)", ">300 (Pemilu)", "Aman (<=300)"],
        )
        # Must pass _preflight() without colliding text with rect.bar
        soup = report_pdf._preflight(f"<html><body>{svg}</body></html>")
        self.assertIsNotNone(soup.find("svg"))

        prof = copy.deepcopy(app_profile.preset_profile("prov_sulteng"))
        prof.sub_unit_label = "Kabupaten & <Kota>"
        prof.sub_unit_plural = "kabupaten & <kota>"
        prof.institution_line2 = "Provinsi & <Sulawesi Tengah>"
        summary = {
            "tot_c3": 1000, "tot_kpu": 1000, "tot_lk": 500, "tot_pr": 500, "tot_tps": 4,
            "tot_tms": 10, "tot_baru": 10, "tot_baru_lk": 5, "tot_baru_pr": 5,
            "tot_ubah_lk": 0, "tot_ubah_pr": 0, "tot_ubah": 0, "tot_hasil": 1000, "tot_diff": 0,
            "tot_meninggal": 10, "tot_ganda": 0, "tot_pindah": 0,
            "tot_tms_cats": [10] + [0] * 8, "tot_dis_cats": [1] + [0] * 6,
            "discrepancies": [],
            "per_kec": {
                "KABUPATEN BANGGAI KEPULAUAN": {
                    "c3": 1000, "tms_list": [10] + [0] * 8, "tms_sum": 10,
                    "baru_lk": 5, "baru_pr": 5, "ubah_lk": 0, "ubah_pr": 0,
                    "total_baru": 10, "total_ubah": 0, "hasil_form_a": 1000,
                    "total_kpu": 1000, "tps": 4, "lk": 500, "pr": 500,
                    "diff": 0, "dis_list": [1] + [0] * 6, "net_growth": 0,
                }
            },
            "kec_names": ["KABUPATEN BANGGAI KEPULAUAN"],
        }
        html_out = report_content.build_html(
            summary,
            {"KABUPATEN BANGGAI KEPULAUAN": {"churn_rate": 2.0, "net_growth_pct": 0.0, "gross_mutasi": 20, "aktif_prev": 1000, "aktif": 1000, "baru": 10, "tms": 10, "ubah": 0, "delta_aktif": 0, "q_code": "Q4", "quadrant": "Q4"}},
            "Triwulan III Tahun 2026",
            "visual",
            profile=prof,
        )
        self.assertNotIn("<Kota>", html_out)
        self.assertNotIn("<kota>", html_out)
        self.assertNotIn("<Sulawesi Tengah>", html_out)
        self.assertIn("&lt;Kota&gt;", html_out)


if __name__ == "__main__":
    unittest.main()
