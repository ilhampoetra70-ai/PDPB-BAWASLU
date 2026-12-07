"""Quarter archives and revision continuity, always using isolated libraries."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from period_library import PeriodLibrary, previous_period
from tests.fixtures import fixture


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


if __name__ == '__main__':
    unittest.main()
