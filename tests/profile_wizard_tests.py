"""Automated tests for Sulawesi Tengah multi-region profiles, Setup Wizard, header-mapped Sidalih parser, and dynamic exports."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PDPB_DISABLE_AUTO_UPDATE_CHECK", "1")
os.environ.setdefault("PDPB_DISABLE_SETUP_WIZARD", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import openpyxl
import docx

import Aplikasi_Rekap_PDPB_Bawaslu as core
import app_profile
from pdpb_summary import build_summary
from data_analysis import analyze
from report_content import DISCLAIMER, build_disclaimer, build_html
from supervision_tools import build_saran_perbaikan_docx


def _synthetic_prov_html() -> str:
    """Build synthetic Provinsi Sulawesi Tengah Sidalih HTML (out-of-order columns, TOLI TOLI / TOJO UNA UNA spacing, multiline LOKASI)."""
    cab_rows = [
        ("BANGGAI", 100, 120000, 118000, 238000, 1200, 300, 200, 50, 40, 10, 0, 5, 2, 1, 608, 400, 380, 780, 150, 140, 290, 90, 10, 8, 12, 6, 4, 130),
        ("POSO", 80, 90000, 89000, 179000, 900, 200, 150, 40, 30, 8, 1, 3, 2, 0, 434, 300, 280, 580, 120, 110, 230, 60, 8, 5, 9, 4, 3, 89),
        ("DONGGALA", 95, 110000, 109000, 219000, 1100, 220, 160, 45, 35, 9, 0, 4, 1, 0, 474, 350, 340, 690, 140, 130, 270, 70, 9, 6, 10, 5, 4, 104),
        ("TOLI TOLI", 70, 80000, 79000, 159000, 800, 180, 120, 30, 25, 5, 0, 2, 1, 0, 363, 250, 240, 490, 100, 90, 190, 50, 6, 4, 7, 3, 2, 72),
        ("BUOL", 50, 55000, 54000, 109000, 550, 110, 90, 20, 18, 4, 0, 2, 0, 0, 244, 160, 155, 315, 70, 65, 135, 35, 4, 3, 5, 2, 2, 51),
        ("MOROWALI", 60, 70000, 68000, 138000, 700, 150, 110, 28, 22, 6, 0, 3, 1, 0, 320, 220, 210, 430, 90, 80, 170, 45, 5, 4, 6, 3, 2, 65),
        ("BANGGAI KEPULAUAN", 45, 44000, 43000, 87000, 450, 95, 75, 15, 12, 3, 0, 1, 1, 0, 202, 130, 125, 255, 55, 50, 105, 30, 3, 2, 4, 2, 1, 42),
        ("PARIGI MOUTONG", 120, 165000, 163000, 328000, 1500, 350, 250, 60, 50, 12, 0, 6, 3, 2, 733, 500, 480, 980, 200, 190, 390, 110, 12, 10, 14, 7, 5, 158),
        ("TOJO UNA UNA", 55, 62000, 61000, 123000, 600, 140, 100, 22, 18, 4, 0, 2, 1, 0, 287, 190, 185, 375, 80, 75, 155, 40, 5, 4, 6, 3, 2, 60),
        ("SIGI", 75, 95000, 94000, 189000, 900, 190, 140, 35, 28, 7, 0, 3, 1, 1, 405, 290, 280, 570, 115, 110, 225, 55, 7, 5, 8, 4, 3, 82),
        ("BANGGAI LAUT", 35, 28000, 27000, 55000, 300, 70, 50, 10, 8, 2, 0, 1, 0, 0, 141, 90, 85, 175, 40, 35, 75, 20, 2, 2, 3, 1, 1, 29),
        ("MOROWALI UTARA", 50, 52000, 51000, 103000, 500, 120, 85, 18, 15, 3, 0, 2, 0, 0, 243, 165, 160, 325, 75, 70, 145, 38, 4, 3, 5, 2, 2, 54),
        ("KOTA PALU", 85, 130000, 132000, 262000, 1200, 280, 210, 48, 38, 10, 1, 4, 2, 1, 594, 420, 415, 835, 170, 165, 335, 85, 10, 8, 11, 6, 4, 124),
    ]
    # Header uses reversed order for Aktif & TMS vs Baru/Ubah/Disabilitas to verify header-name mapping
    t1 = "<table><tr><th>KABUPATEN/KOTA</th><th>JUMLAH</th><th>PEREMPUAN</th><th>LAKI-LAKI</th><th>TPS</th><th>KEC</th></tr>"
    for r in cab_rows:
        t1 += f"<tr><td>{r[0]}</td><td>{r[4]}</td><td>{r[3]}</td><td>{r[2]}</td><td>{r[5]}</td><td>9</td></tr>"
    t1 += "</table>"

    t2 = "<table><tr><th>WILAYAH</th><th>MENINGGAL</th><th>GANDA</th><th>DI BAWAH UMUR</th><th>PINDAH DOMISILI</th><th>WNA</th><th>TNI</th><th>POLRI</th><th>TPS TIDAK SESUAI</th><th>TMS</th></tr>"
    for r in cab_rows:
        t2 += f"<tr><td>{r[0]}</td><td>{r[6]}</td><td>{r[7]}</td><td>{r[8]}</td><td>{r[9]}</td><td>{r[10]}</td><td>{r[11]}</td><td>{r[12]}</td><td>{r[13]}</td><td>{r[15]}</td></tr>"
    t2 += "</table>"

    t3 = "<table><tr><th>KABUPATEN/KOTA</th><th>BARU LK</th><th>BARU PR</th><th>TOTAL BARU</th><th>UBAH LK</th><th>UBAH PR</th><th>TOTAL UBAH</th></tr>"
    for r in cab_rows:
        t3 += f"<tr><td>{r[0]}</td><td>{r[16]}</td><td>{r[17]}</td><td>{r[18]}</td><td>{r[19]}</td><td>{r[20]}</td><td>{r[21]}</td></tr>"
    t3 += "</table>"

    t4 = "<table><tr><th>KABUPATEN/KOTA</th><th>FISIK</th><th>INTELEKTUAL</th><th>MENTAL</th><th>WICARA</th><th>RUNGU</th><th>NETRA</th><th>TOTAL</th></tr>"
    for r in cab_rows:
        t4 += f"<tr><td>{r[0]}</td><td>{r[22]}</td><td>{r[23]}</td><td>{r[24]}</td><td>{r[25]}</td><td>{r[26]}</td><td>{r[27]}</td><td>{r[28]}</td></tr>"
    t4 += "</table>"

    return f"""<!doctype html><html><body>
<div>Periode: TRIWULAN IV TAHUN 2026</div>
<div>LOKASI:\nSULAWESI TENGAH</div>
<div>Tahapan yang berlangsung saat ini: []</div>
{t1}{t2}{t3}{t4}
</body></html>"""


class ProfileCatalogTests(unittest.TestCase):
    def test_sulteng_catalog_covers_provinsi_and_all_13_kabkota_176_kecamatan(self):
        presets = app_profile.list_presets()
        self.assertEqual(len(presets), 14)
        prov = app_profile.preset_profile("prov_sulteng")
        self.assertTrue(prov.is_provinsi)
        self.assertEqual(len(prov.expected_regions), 13)
        self.assertEqual(prov.sub_unit_label, "Kabupaten/Kota")
        kabs = [p for p in presets if not p.is_provinsi]
        self.assertEqual(len(kabs), 13)
        total_kec = sum(len(p.expected_regions) for p in kabs)
        self.assertEqual(total_kec, 176)

    def test_normalization_matching_and_lokasi_detection(self):
        self.assertEqual(app_profile.normalize_region_key("TOLI TOLI"), app_profile.normalize_region_key("TOLITOLI"))
        self.assertEqual(app_profile.normalize_region_key("TOJO UNA UNA"), app_profile.normalize_region_key("TOJO UNA-UNA"))
        self.assertTrue(
            app_profile.regions_match(
                ["TOLI TOLI", "TOJO UNA UNA", "KOTA PALU"],
                ["TOLITOLI", "TOJO UNA-UNA", "KOTA PALU"],
            )
        )
        matched = app_profile.match_region_list(
            ["KOTA PALU", "TOLI TOLI", "TOJO UNA UNA"],
            app_profile.preset_profile("prov_sulteng").expected_regions,
        )
        self.assertEqual(matched, ["TOLI TOLI", "TOJO UNA UNA", "KOTA PALU"])
        self.assertEqual(app_profile.detect_scope_from_lokasi("SULAWESI TENGAH"), "prov_sulteng")
        self.assertEqual(app_profile.detect_scope_from_lokasi("KABUPATEN TOJO UNA-UNA"), "kab_tojo_una_una")
        self.assertEqual(app_profile.detect_scope_from_lokasi("KOTA PALU"), "kota_palu")

    def test_load_profile_clean_vs_legacy_vs_saved(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "profile.json"
            clean_prof, needs_wizard = app_profile.load_profile(p, has_existing_data=False)
            self.assertTrue(needs_wizard)
            self.assertEqual(clean_prof.scope_id, "kab_tojo_una_una")

            legacy_prof, legacy_wizard = app_profile.load_profile(p, has_existing_data=True)
            self.assertFalse(legacy_wizard)
            self.assertEqual(legacy_prof.scope_id, "kab_tojo_una_una")
            self.assertEqual(legacy_prof.office_address, app_profile.LEGACY_TOUNA_ADDRESS)

            prov = app_profile.preset_profile("prov_sulteng")
            prov.office_address = "Jl. Prof. Moh. Yamin No. 1, Palu"
            app_profile.save_profile(prov, p)
            loaded, needs_w2 = app_profile.load_profile(p, has_existing_data=False)
            self.assertFalse(needs_w2)
            self.assertEqual(loaded.scope_id, "prov_sulteng")
            self.assertEqual(loaded.office_address, "Jl. Prof. Moh. Yamin No. 1, Palu")

    def test_disclaimer_backward_compatibility(self):
        self.assertEqual(DISCLAIMER, build_disclaimer(None))


class SidalihHeaderMappingAndExportsTests(unittest.TestCase):
    def test_multiline_lokasi_header_mapping_and_provinsi_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            html_file = tmp_dir / "prov_tw4.html"
            html_file.write_text(_synthetic_prov_html(), encoding="utf-8")

            meta, tables = core.parse_sidalih_file(str(html_file))
            self.assertEqual(meta["lokasi"], "SULAWESI TENGAH")
            self.assertEqual(meta["tahapan"], "")

            extracted = core.extract_sidalih_tables(tables)
            self.assertEqual(len(extracted["aktif"]), 13)
            self.assertEqual(extracted["aktif"]["TOJO UNA UNA"]["total"], 123000)
            self.assertEqual(extracted["aktif"]["TOJO UNA UNA"]["lk"], 62000)
            self.assertEqual(extracted["aktif"]["TOJO UNA UNA"]["pr"], 61000)
            self.assertEqual(extracted["tms"]["TOLI TOLI"][0], 180)
            self.assertEqual(extracted["baru_ubah"]["KOTA PALU"]["total_baru"], 835)
            self.assertEqual(extracted["disabilitas"]["SIGI"][0], 55)

            prov = app_profile.preset_profile("prov_sulteng")
            ordered_regions = app_profile.match_region_list(list(extracted["aktif"].keys()), prov.expected_regions)
            self.assertEqual(len(ordered_regions), 13)
            baselines = {name: row["total"] - (extracted["baru_ubah"][name]["total_baru"] - sum(extracted["tms"][name][:8])) for name, row in extracted["aktif"].items()}
            summary = build_summary(extracted, baselines, ordered_regions)
            self.assertEqual(summary["tot_diff"], 0)
            analysis = analyze(summary, extracted, [])

            proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            proxy.app_profile = prov
            proxy.summary_stats = summary
            vol = proxy.calculate_volatility_dataset()
            self.assertEqual(len(vol), 13)

            html_out = build_html(
                summary, vol, "Triwulan IV 2026", "editorial",
                analysis=analysis, profile=prov,
            )
            self.assertIn("BAWASLU PROVINSI SULAWESI TENGAH", html_out)
            self.assertIn("Kabupaten/Kota", html_out)
            self.assertIn("Bawaslu Provinsi Sulawesi Tengah", html_out)
            self.assertNotIn("BAWASLU KABUPATEN TOJO UNA-UNA", html_out)

            # Build Surat Saran .docx with empty office_address (omitted in kop)
            prov.office_address = ""
            docx_path = tmp_dir / "surat_saran_prov.docx"
            build_saran_perbaikan_docx(
                str(docx_path), summary, analysis, "Triwulan IV 2026", "Non-Tahapan", profile=prov
            )
            document = docx.Document(str(docx_path))
            self.assertEqual(len(document.tables), 2)  # 1 kop table + 1 priority matrix
            kop_table = document.tables[0]
            self.assertEqual(len(kop_table.columns), 2)
            kop_text = "\n".join(c.text for c in kop_table.rows[0].cells)
            self.assertIn("PROVINSI SULAWESI TENGAH", kop_text)
            self.assertNotIn("Uemalingku", kop_text)
            all_text = "\n".join(p.text for p in document.paragraphs)
            self.assertIn("KPU Provinsi Sulawesi Tengah", all_text)
            self.assertNotIn("KPU Kabupaten Tojo Una-Una", all_text)
            self.assertNotIn("Ampana", all_text)

            # Build Form A Excel
            proxy.extracted_data = extracted
            proxy.pemilih_awal_dict = baselines
            proxy.current_file = str(html_file)
            proxy.periode_entry = type("_E", (), {"get": lambda self_: "Triwulan IV 2026"})()
            proxy.auto_open_var = type("_C", (), {"get": lambda self_: False})()
            proxy.status_lbl = type("_L", (), {"text": "", "config": lambda self_, **kw: setattr(self_, "text", kw.get("text", ""))})()
            xlsx_path = tmp_dir / "form_a_prov.xlsx"
            with patch.object(core.filedialog, "asksaveasfilename", return_value=str(xlsx_path)), \
                 patch.object(core.messagebox, "showinfo"), \
                 patch.object(core.messagebox, "showerror"):
                proxy.export_to_excel()
            self.assertTrue(xlsx_path.is_file())
            wb = openpyxl.load_workbook(xlsx_path)
            ws = wb["Form A.DPB3"]
            sheet_text = "\n".join(str(cell.value or "") for row in ws.iter_rows(max_row=32) for cell in row)
            self.assertIn("Sulawesi Tengah", sheet_text)
            self.assertIn("Kabupaten/Kota", sheet_text)
            self.assertNotIn("Tojo Una-Una", str(ws["A9"].value or ""))
            data_rows = [ws.cell(row=r, column=2).value for r in range(15, 28)]
            self.assertEqual(len([v for v in data_rows if v]), 13)
            wb.close()


class SetupWizardAndMainWindowTests(unittest.TestCase):
    def test_setup_wizard_provinsi_and_kabkota_selection(self):
        from PySide6.QtWidgets import QApplication
        from setup_wizard import SetupWizardDialog

        app = QApplication.instance() or QApplication([])
        dlg = SetupWizardDialog(is_first_run=True)
        dlg.btn_level_prov.click()
        prof = dlg.selected_profile()
        self.assertEqual(prof.scope_id, "prov_sulteng")
        self.assertEqual(len(prof.expected_regions), 13)
        self.assertEqual(prof.office_address, "")

        dlg.btn_level_kab.click()
        idx = dlg.combo_kabkota.findData("kota_palu")
        self.assertGreaterEqual(idx, 0)
        dlg.combo_kabkota.setCurrentIndex(idx)
        dlg.edit_address.setText("Jl. Balaikota No. 1, Palu")
        prof_palu = dlg.selected_profile()
        self.assertEqual(prof_palu.scope_id, "kota_palu")
        self.assertEqual(len(prof_palu.expected_regions), 8)
        self.assertEqual(prof_palu.office_address, "Jl. Balaikota No. 1, Palu")
        self.assertIn("KOTA PALU", dlg.lbl_kop_preview.text())
        self.assertIn("Jl. Balaikota No. 1, Palu", dlg.lbl_kop_preview.text())
        dlg.close()

    def test_main_window_has_profile_button_and_suppresses_wizard_offscreen(self):
        from PySide6.QtWidgets import QApplication
        import Aplikasi_PDPB_PySide6 as ui

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            with patch("Aplikasi_PDPB_PySide6.data_directory", return_value=tmp_dir), \
                 patch("app_profile.data_directory", return_value=tmp_dir):
                win = ui.MainWindowPDPB()
                self.assertTrue(hasattr(win, "btn_profile"))
                self.assertEqual(win.btn_profile.text().strip(), "Pengaturan Lembaga")
                win._maybe_run_setup_wizard()  # Should safely no-op in offscreen
                win.close()


if __name__ == "__main__":
    unittest.main()
