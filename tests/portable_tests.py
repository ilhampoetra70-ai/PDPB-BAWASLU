"""Portable paths must survive moving the complete folder, without the old source."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app_paths
from period_library import PeriodLibrary, fingerprint
from pdpb_summary import build_summary


class PortableTests(unittest.TestCase):
    def test_source_mode_keeps_existing_location_and_frozen_mode_uses_adjacent_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'portable.mode').touch()
            with patch.object(app_paths.sys,'frozen',True,create=True),patch.object(app_paths.sys,'executable',str(root/'PDPB.exe')):
                self.assertEqual(app_paths.data_directory().resolve(),(root/'data').resolve())
            with patch.object(app_paths.sys,'frozen',False,create=True),patch.dict(app_paths.os.environ,{'LOCALAPPDATA':str(root)}):
                self.assertEqual(app_paths.data_directory(),root/'PDPB_Bawaslu_PySide6')

    def test_import_final_and_preferences_source_paths_survive_a_folder_move(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base/'Portable awal'
            root.mkdir()
            (root/'portable.mode').touch()
            source = base/'Sumber asli.mhtml'
            source.write_text('Actual source bytes for transport test',encoding='utf-8')
            library = PeriodLibrary(root/'data/period_library.json')
            record,_ = library.add(source,'2026-3','Asli')
            self.assertNotEqual(record['path'],str(source))
            self.assertEqual(fingerprint(record['path']),fingerprint(source))
            data = dict(aktif={'UNA UNA':dict(total=1005,lk=505,pr=500,tps=3)},
                tms={'UNA UNA':[2,1,0,17,0,0,0,0,20]},
                baru_ubah={'UNA UNA':dict(total_baru=25,baru_lk=25,baru_pr=0,total_ubah=3,ubah_lk=3,ubah_pr=0)},
                disabilitas={'UNA UNA':[4,1,2,1,1,1,10]})
            baseline = {'UNA UNA':1000}
            summary = build_summary(data,baseline,list(baseline))
            library.primary['2026-3'] = record['id']
            library.active = '2026-3'
            library.set_baseline('2026-3',baseline)
            final = library.finalize('2026-3',data,baseline,summary,note='Data sudah diperiksa')
            raw = json.loads(library.path.read_text())
            self.assertTrue(raw['portable_paths'])
            self.assertFalse(Path(raw['records'][0]['path']).is_absolute())
            self.assertFalse(Path(raw['finals']['2026-3'][0]['source']['path']).is_absolute())
            source.unlink()
            moved = base/'Folder dipindah ñ'
            root.rename(moved)
            reopened = PeriodLibrary(moved/'data/period_library.json')
            self.assertEqual(reopened.status(reopened.records[0]),'Siap')
            self.assertEqual(reopened.final_snapshot('2026-3')['id'],final['id'])
            self.assertEqual(reopened.final_snapshot('2026-3')['summary'],summary)
            self.assertTrue(Path(reopened.final_snapshot('2026-3')['source']['path']).is_relative_to(moved.resolve()))
            reopened.reopen('2026-3','Periksa ulang dokumen')
            self.assertTrue(reopened.can_use_final_seed('2026-3'))
            reopened.save()
            self.assertEqual(PeriodLibrary(reopened.path).status(reopened.records[0]),'Siap')

    def test_relinked_source_is_copied_when_the_portable_index_is_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base/'Portable'
            root.mkdir()
            (root/'portable.mode').touch()
            source = base/'Data.mhtml'
            source.write_bytes(b'first')
            library = PeriodLibrary(root/'data/period_library.json')
            record,_ = library.add(source,'2026-3','Asli')
            replacement = base/'Perbaikan.mhtml'
            replacement.write_bytes(b'revised')
            record.update(path=str(replacement),sha256=fingerprint(replacement))
            library.save()
            replacement.unlink()
            self.assertTrue(Path(record['path']).is_relative_to((root/'data').resolve()))
            self.assertEqual(library.status(record),'Siap')


if __name__=='__main__':
    unittest.main()
