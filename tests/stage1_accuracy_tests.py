"""Regression tests for Tahap 1 data accuracy, normalization, and reporting consistency."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import openpyxl

import Aplikasi_Rekap_PDPB_Bawaslu as core
import app_profile
import data_analysis
from pdpb_summary import build_summary
import period_library


class Stage1AccuracyTests(unittest.TestCase):
    def test_build_summary_filters_to_regions_and_normalizes_spellings(self):
        extracted = {
            "aktif": {
                "TOLITOLI": {"tps": 10, "lk": 500, "pr": 500, "total": 1000},
                "TOJO UNA-UNA": {"tps": 8, "lk": 400, "pr": 400, "total": 800},
                "STALE_EXTRA": {"tps": 5, "lk": 999, "pr": 999, "total": 1998},
            },
            "tms": {
                "TOLI TOLI": [2, 1, 0, 1, 0, 0, 0, 0, 4],
                "TOJO UNA UNA": [1, 0, 0, 1, 0, 0, 0, 0, 2],
                "STALE_EXTRA": [99, 0, 0, 0, 0, 0, 0, 0, 99],
            },
            "baru_ubah": {
                "TOLITOLI": {"baru_lk": 3, "baru_pr": 2, "ubah_lk": 1, "ubah_pr": 1, "total_baru": 5, "total_ubah": 2},
                "TOJO UNA-UNA": {"baru_lk": 1, "baru_pr": 1, "ubah_lk": 0, "ubah_pr": 0, "total_baru": 2, "total_ubah": 0},
                "STALE_EXTRA": {"baru_lk": 50, "baru_pr": 50, "ubah_lk": 0, "ubah_pr": 0, "total_baru": 100, "total_ubah": 0},
            },
            "disabilitas": {
                "TOLI TOLI": [1, 0, 0, 0, 0, 0, 1],
                "TOJO UNA UNA": [0, 1, 0, 0, 0, 0, 1],
                "STALE_EXTRA": [50, 0, 0, 0, 0, 0, 50],
            },
        }
        baseline = {"TOLI TOLI": 999, "TOJO UNA UNA": 800, "STALE_EXTRA": 5000}
        regions = ["TOLITOLI", "TOJO UNA-UNA"]

        summary = build_summary(extracted, baseline, regions)
        self.assertEqual(summary["tot_c3"], 999 + 800)
        self.assertEqual(summary["tot_kpu"], 1000 + 800)
        self.assertEqual(summary["tot_tms"], 4 + 2)
        self.assertEqual(summary["tot_baru"], 5 + 2)
        self.assertEqual(summary["tot_ubah"], 2)
        self.assertEqual(summary["tot_dis_cats"][-1], 2)
        self.assertEqual(summary["tot_c3"], sum(r["c3"] for r in summary["per_kec"].values()))
        self.assertEqual(summary["tot_kpu"], sum(r["total_kpu"] for r in summary["per_kec"].values()))

    def test_cancellation_masking_negative_growth_and_tahapan_mode(self):
        extracted = {
            "aktif": {
                "KOTA PALU": {"tps": 10, "lk": 500, "pr": 500, "total": 1000},
                "POSO": {"tps": 10, "lk": 500, "pr": 500, "total": 1000},
            },
            "tms": {
                "KOTA PALU": [10, 0, 0, 0, 0, 0, 0, 0, 10],
                "POSO": [10, 0, 0, 0, 0, 0, 0, 0, 10],
            },
            "baru_ubah": {
                "KOTA PALU": {"baru_lk": 1, "baru_pr": 1, "ubah_lk": 0, "ubah_pr": 0, "total_baru": 2, "total_ubah": 0},
                "POSO": {"baru_lk": 1, "baru_pr": 1, "ubah_lk": 0, "ubah_pr": 0, "total_baru": 2, "total_ubah": 0},
            },
            "disabilitas": {
                "KOTA PALU": [1, 0, 0, 0, 0, 0, 1],
                "POSO": [1, 0, 0, 0, 0, 0, 1],
            },
        }
        # KOTA PALU: 1013 - 10 + 2 = 1005 vs KPU 1000 => diff = -5
        # POSO:       997 - 10 + 2 =  989 vs KPU  994 (Wait -> let's keep active=1000, baseline=1003 -> 995 => diff = +5)
        baseline = {"KOTA PALU": 1013, "POSO": 1003}
        regions = ["KOTA PALU", "POSO"]
        summary = build_summary(extracted, baseline, regions)
        self.assertEqual(summary["tot_diff"], 0)
        self.assertTrue(data_analysis.has_discrepancies(summary))

        prov = app_profile.preset_profile("prov_sulteng")
        proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
        proxy.app_profile = prov
        proxy.summary_stats = summary
        proxy.extracted_data = extracted
        proxy.pemilih_awal_dict = baseline
        proxy.current_file = "dummy.html"
        proxy.periode_entry = type("_E", (), {"get": lambda self_: "Triwulan III 2026"})()
        proxy.combo_mode_tahapan = type("_QCombo", (), {"currentText": lambda self_: "Tahapan Pemilihan"})()
        proxy.auto_open_var = type("_C", (), {"get": lambda self_: False})()
        proxy.status_lbl = type("_L", (), {"text": "", "config": lambda self_, **kw: setattr(self_, "text", kw.get("text", ""))})()
        proxy.txt_laporan = type("_Txt", (), {"delete": lambda *a: None, "insert": lambda *a: setattr(proxy, "_report_text", a[2])})()

        self.assertFalse(proxy.is_non_tahapan_mode())
        proxy.generate_laporan_eksekutif()
        report = proxy._report_text
        self.assertNotIn("+-", report)
        self.assertIn("penurunan bersih", report)
        self.assertNotIn("berada dalam status cocok dan sinkron 100%", report)
        self.assertIn("KOTA PALU", report)
        self.assertIn("POSO", report)
        self.assertNotIn("12 kecamatan", report)
        self.assertNotIn("Tojo Una-Una", report)

        with tempfile.TemporaryDirectory() as tmp:
            xlsx = Path(tmp) / "audit_check.xlsx"
            with patch.object(core.filedialog, "asksaveasfilename", return_value=str(xlsx)), \
                 patch.object(core.messagebox, "showinfo"), \
                 patch.object(core.messagebox, "showerror"):
                proxy.export_to_excel()
            wb = openpyxl.load_workbook(xlsx, data_only=False)
            ws_audit = wb["Analisis Audit & Selisih"]
            tot_row = 5 + len(regions)
            status_formula = ws_audit.cell(row=tot_row, column=9).value
            density_formula = ws_audit.cell(row=tot_row, column=13).value
            wb.close()
            self.assertIn("COUNTIF", status_formula)
            self.assertIn("IF(L", density_formula)

    def test_scope_detection_period_regex_and_analysis_edge_cases(self):
        self.assertEqual(app_profile.detect_scope_from_lokasi("SULAWESI TENGAH - KOTA PALU"), "kota_palu")
        self.assertEqual(app_profile.detect_scope_from_lokasi("PROVINSI SULAWESI TENGAH"), "prov_sulteng")
        self.assertEqual(period_library.period_from_text("PDPB_TW3_2026.mhtml"), "2026-3")
        self.assertEqual(period_library.period_from_text("Rekap_Triwulan_IV_2026.html"), "2026-4")

        # plenary_readiness should not double-count Pencocokan jumlah as other_quality
        summary = {"per_kec": {"A": {"diff": 5, "total_kpu": 1000, "tps": 4, "tms_list": [1] + [0] * 8, "tms_sum": 1, "total_baru": 2, "total_ubah": 0, "c3": 994, "hasil_form_a": 995, "dis_list": [0] * 7, "net_growth": 1}}}
        quality = [{"status": "Periksa", "region": "A", "check": data_analysis.CHECK_RECONCILIATION, "detail": "selisih"}]
        readiness = data_analysis.plenary_readiness(summary, quality, [], {}, {})
        self.assertEqual(len(readiness["blockers"]), 1)
        self.assertEqual(readiness["cautions"], [])

        # stratified_sampling_plan should never allocate samples to ubah when ubah == 0
        plan = data_analysis.stratified_sampling_plan(
            summary,
            [{"region": "A", "status": "Prioritas", "order": 0}],
            total_samples=5,
        )
        self.assertEqual(plan["rows"][0]["sample_ubah"], 0)
        self.assertEqual(plan["rows"][0]["sample_baru"] + plan["rows"][0]["sample_tms"], 5)

        # tps_capacity_analysis: exact 500.0 is NOT >500
        cap = data_analysis.tps_capacity_analysis(
            {"per_kec": {"A": {"tps": 2, "total_kpu": 1000}}},
            {"aktif": {"A": {"tps": 2, "total": 1000}}},
        )
        self.assertEqual(cap["exceeded_count"], 0)
        self.assertEqual(cap["pilkada_exceeded_count"], 0)


if __name__ == "__main__":
    unittest.main()
