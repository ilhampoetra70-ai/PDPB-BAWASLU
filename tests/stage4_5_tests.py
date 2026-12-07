"""Stage 4 & Stage 5 regression tests: cold-import hygiene, bulk I/O, exports, and spec exclusions."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pdpb_core as core
from app_profile import preset_profile
from pdpb_summary import build_summary
from period_library import PeriodLibrary
from tests.fixtures import get_or_create_sidalih_fixture


class Stage4And5Tests(unittest.TestCase):
    def test_pdpb_core_and_sidecar_cold_imports_exclude_gui_packages(self):
        env = os.environ.copy()
        env["PDPB_DISABLE_AUTO_UPDATE_CHECK"] = "1"

        core_code = (
            "import sys, pdpb_core; "
            "bad = [m for m in ('tkinter', 'reportlab', 'matplotlib', 'PySide6') if m in sys.modules]; "
            "assert not bad, f'Unexpected modules on pdpb_core import: {bad}'"
        )
        res1 = subprocess.run([sys.executable, "-c", core_code], cwd=str(ROOT), env=env, capture_output=True, text=True, check=False)
        self.assertEqual(res1.returncode, 0, res1.stderr or res1.stdout)

        sidecar_code = (
            "import sys, pdpb_sidecar; "
            "bad = [m for m in ('tkinter', 'reportlab', 'matplotlib', 'PySide6', 'PySide6.QtCharts') if m in sys.modules]; "
            "assert not bad, f'Unexpected modules on pdpb_sidecar import: {bad}'"
        )
        res2 = subprocess.run([sys.executable, "-c", sidecar_code], cwd=str(ROOT), env=env, capture_output=True, text=True, check=False)
        self.assertEqual(res2.returncode, 0, res2.stderr or res2.stdout)

    def test_period_library_set_district_notes_bulk_saves_once(self):
        with tempfile.TemporaryDirectory() as folder:
            lib = PeriodLibrary(Path(folder) / "library.json")
            save_calls = 0
            orig_save = lib.save

            def counted_save():
                nonlocal save_calls
                save_calls += 1
                return orig_save()

            with patch.object(lib, "save", side_effect=counted_save):
                lib.set_district_notes_bulk(
                    "2026-3",
                    {
                        "RATOLINDO": ("Uji petik lapangan", "Cek TPS padat", "BA-01"),
                        "AMPANA KOTA": ("Klarifikasi KPU", "Selisih +2", "BA-02"),
                        "TOJO": ("Belum diperiksa", "", ""),
                    },
                )
            self.assertEqual(save_calls, 1)
            reloaded = PeriodLibrary(Path(folder) / "library.json")
            self.assertEqual(reloaded.get_district_note("2026-3", "RATOLINDO")["ba_ref"], "BA-01")
            self.assertEqual(reloaded.get_district_note("2026-3", "AMPANA KOTA")["status"], "Klarifikasi KPU")
            self.assertNotIn("TOJO", reloaded.district_notes.get("2026-3", {}))

    def test_excel_6_sheets_and_word_multi_region_exports_without_tkinter(self):
        import openpyxl

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = get_or_create_sidalih_fixture(root)
            _, tables = core.parse_sidalih_file(str(src))
            extracted = core.extract_sidalih_tables(tables)
            baseline = dict(core.DEFAULT_KECAMATAN)
            prof_kab = preset_profile("kab_tojo_una_una")
            summary = build_summary(extracted, baseline, regions=prof_kab.expected_regions)

            xlsx_path = root / "rekap_6sheet.xlsx"
            core.export_excel_workbook(
                str(xlsx_path),
                summary,
                extracted,
                baseline,
                "Triwulan III Tahun 2026",
                app_profile=prof_kab,
                current_file=str(src),
            )
            wb = openpyxl.load_workbook(xlsx_path, read_only=True)
            self.assertEqual(
                wb.sheetnames,
                [
                    "Form A.DPB3",
                    "Pemilih Tersaring (TMS)",
                    "Pemilih Disabilitas",
                    "Pemilih Baru & Ubah",
                    "Pemilih Aktif",
                    "Analisis Audit & Selisih",
                ],
            )
            wb.close()

            prof_prov = preset_profile("prov_sulteng")
            docx_path = root / "laporan_prov.docx"
            proxy = core.PDPBConverterApp.__new__(core.PDPBConverterApp)
            proxy.app_profile = prof_prov
            proxy.summary_stats = summary
            proxy.timeline_datasets = []
            proxy.require_consecutive_periods = False
            proxy.periode_entry = type("E", (), {"get": lambda self: "Triwulan III Tahun 2026"})()
            chart_paths, metrics = proxy.generate_report_diagrams(str(root))
            proxy._build_python_docx(str(docx_path), chart_paths, metrics, "Triwulan III Tahun 2026")
            with zipfile.ZipFile(docx_path) as zf:
                xml = zf.read("word/document.xml").decode("utf-8")
            self.assertIn("BADAN PENGAWAS PEMILIHAN UMUM PROVINSI SULAWESI TENGAH", xml)

    def test_spec_and_assets_slimming(self):
        spec_text = (ROOT / "PDPB_Sidecar.spec").read_text(encoding="utf-8")
        for excluded in ("'tkinter'", "'reportlab'", "'PySide6'", "'matplotlib'"):
            self.assertIn(excluded, spec_text)
        for removed_asset in (
            "editorial.css",
            "formal.css",
            "visual.css",
            "chevron-down-dark.png",
            "chevron-down-light.png",
            "chevron-up-dark.png",
            "chevron-up-light.png",
        ):
            self.assertFalse((ROOT / "report_assets" / removed_asset).exists())


if __name__ == "__main__":
    unittest.main()
