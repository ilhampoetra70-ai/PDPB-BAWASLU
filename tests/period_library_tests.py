import tempfile
import unittest
from pathlib import Path

from period_library import PeriodLibrary, period_from_text, period_key, period_label


class PeriodLibraryTest(unittest.TestCase):
    def test_periods_revisions_and_file_status_survive_restart(self):
        self.assertEqual(period_from_text("PDPB Triwulan 3 Tahun 2026 (01 Jul - 30 Sep)"), "2026-3")
        self.assertEqual(period_from_text("PDPB TW IV 2026"), "2026-4")
        self.assertIsNone(period_from_text("PDPB tanpa periode"))
        self.assertIsNone(period_from_text("TW III dan TW IV 2026"))
        self.assertEqual(period_label(period_key(2027, 1)), "Triwulan I Tahun 2027")

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            a, b = root / "tw4-a.mhtml", root / "tw4-b.mhtml"
            a.write_bytes(b"revision A")
            b.write_bytes(b"revision B")
            library = PeriodLibrary(root / "library.json")
            first, _ = library.add(a, "2026-4", "revisi A")
            second, _ = library.add(b, "2026-4", "revisi B")
            self.assertIn("added_at", first)
            self.assertTrue(first["added_at"].endswith("+08:00"))
            library.primary["2026-4"] = first["id"]
            library.active = "2026-4"
            library.baselines["2026-4"] = {"AMPANA KOTA": 123}
            library.save()

            reopened = PeriodLibrary(root / "library.json")
            self.assertEqual(len(reopened.records), 2)
            self.assertEqual(reopened.primary_record("2026-4")["id"], first["id"])
            self.assertEqual(reopened.primary_record("2026-4")["added_at"], first["added_at"])
            self.assertEqual(reopened.active, "2026-4")
            self.assertEqual(reopened.baselines["2026-4"]["AMPANA KOTA"], 123)
            self.assertEqual(reopened.status(second), "Siap")
            b.write_bytes(b"changed")
            self.assertEqual(reopened.status(second), "Perlu tinjau ulang")
            self.assertEqual([r["id"] for r in reopened.selected_records()], [first["id"]])
            a.unlink()
            self.assertEqual(reopened.status(first), "Perlu tautkan ulang")
            self.assertEqual(reopened.selected_records(), [])


if __name__ == "__main__":
    unittest.main()
