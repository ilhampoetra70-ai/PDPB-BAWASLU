"""Integration tests for the stdio JSON-RPC Python sidecar (pdpb_sidecar.py)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from tests.fixtures import get_or_create_sidalih_fixture

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_MHTML = ROOT / 'SIDALIH PASCA PEMUTAKHIRAN.mhtml'


class SidecarSubprocessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name) / 'data'
        self.proc = subprocess.Popen(
            [
                sys.executable,
                str(ROOT / 'pdpb_sidecar.py'),
                '--data-dir',
                str(self.data_dir),
                '--workspace-dir',
                str(ROOT),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding='utf-8',
            cwd=str(ROOT),
        )
        self._req_id = 0

    def tearDown(self):
        if self.proc.poll() is None:
            if self.proc.stdin and not self.proc.stdin.closed:
                self.proc.stdin.close()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        for pipe in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            if pipe and not pipe.closed:
                pipe.close()
        self.tmp.cleanup()

    def rpc(self, method: str, params: dict | None = None) -> dict:
        self._req_id += 1
        req = {'jsonrpc': '2.0', 'id': self._req_id, 'method': method, 'params': params or {}}
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps(req) + '\n')
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            err_out = self.proc.stderr.read() if self.proc.stderr else ''
            self.fail(f'Sidecar exited unexpectedly: stderr={err_out}')
        resp = json.loads(line)
        self.assertEqual(resp.get('id'), self._req_id)
        self.assertNotIn('error', resp, f'RPC {method} returned error: {resp.get("error")}')
        return resp['result']

    def test_no_gui_or_matplotlib_imports(self):
        probe = subprocess.run(
            [
                sys.executable,
                '-c',
                'import sys, pdpb_sidecar; '
                'assert "PySide6" not in sys.modules, "PySide6 imported"; '
                'assert "matplotlib" not in sys.modules, "matplotlib imported"; '
                'print("OK")',
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn('OK', probe.stdout)

    def test_full_sidecar_workflow(self):
        ping = self.rpc('ping')
        self.assertTrue(ping['ok'])
        self.assertEqual(Path(ping['data_dir']), self.data_dir.resolve())

        if SAMPLE_MHTML.is_file():
            state = self.rpc('get_state')
            self.assertEqual(state['summary']['tot_kpu'], 126542)
            self.assertEqual(state['summary']['tot_diff'], 0)
            self.assertEqual(len(state['summary']['per_kec']), 12)

        sample_mhtml = get_or_create_sidalih_fixture(self.tmp.name)
        # Import sample MHTML into library as 2026-3
        state = self.rpc('import_file', {
            'path': str(sample_mhtml),
            'period': '2026-3',
            'revision': 'Pasca Pemutakhiran',
            'set_active': True,
        })
        self.assertEqual(state['active_period'], '2026-3')
        self.assertFalse(state['is_preview'])
        self.assertEqual(state['summary']['tot_kpu'], 126542)
        self.assertTrue(state['can_finalize'])

        # Recalculate stratified sampling
        plan = self.rpc('recalc_sampling', {'total_samples': 150})
        self.assertEqual(plan['total_samples'], 150)
        self.assertEqual(sum(r['total_sample'] for r in plan['rows']), 150)

        # Report HTML generation with external HTTP font URL (lightweight HTML) & offline logo data URI
        rep = self.rpc('get_report_html', {
            'design': 'editorial',
            'non_stage': True,
            'font_base_url': 'http://tauri.localhost/assets/report-fonts/',
        })
        self.assertIn('126.542', rep['html'])
        self.assertNotIn('file:///', rep['html'])
        self.assertIn('http://tauri.localhost/assets/report-fonts/', rep['html'])
        self.assertIn('data:image/png;base64,', rep['html'])
        self.assertNotIn('<div class="comp-strip', rep['html'])
        self.assertLess(len(rep['html']), 300_000)

        # Visual (landscape) preview/print rules + auto-fit zoom script
        rep_vis = self.rpc('get_report_html', {'design': 'visual', 'non_stage': True})
        self.assertIn('@page{size:A4 landscape', rep_vis['html'])
        self.assertIn('set-zoom', rep_vis['html'])
        self.assertIn('Dicetak pada tanggal', rep_vis['html'])
        self.assertNotIn('<div class="comp-strip', rep_vis['html'])

        # Ringkasan 1 Halaman across all 3 designs (no TL;DR, print date present, disabilitas before TPS)
        for des in ('editorial', 'formal', 'visual'):
            rep_1h = self.rpc('get_report_html', {
                'design': des,
                'non_stage': True,
                'included_sections': ['ringkasan_1_hal'],
            })
            self.assertEqual(rep_1h['html'].count('<article class="sheet '), 1)
            self.assertIn('tldr-page', rep_1h['html'])
            self.assertIn('Dicetak pada tanggal', rep_1h['html'])
            self.assertNotIn('<div class="comp-strip', rep_1h['html'])
            self.assertNotIn('TL;DR', rep_1h['html'])
            self.assertNotIn('&amp;ge;', rep_1h['html'])
            self.assertNotIn('&amp;gt;', rep_1h['html'])
            self.assertLess(
                rep_1h['html'].index('<dt>Disabilitas</dt>'),
                rep_1h['html'].index('<dt>Rata-rata / TPS</dt>'),
            )

        # Explicit included_sections must respect unchecked uji_petik
        rep_no_samp = self.rpc('get_report_html', {
            'design': 'editorial',
            'non_stage': True,
            'included_sections': ['pencocokan', 'tms'],
        })
        self.assertNotIn('Rencana uji petik lapangan', rep_no_samp['html'])
        self.assertNotIn('<div class="comp-strip', rep_no_samp['html'])

        rep_with_samp = self.rpc('get_report_html', {
            'design': 'editorial',
            'non_stage': True,
            'included_sections': ['pencocokan', 'uji_petik'],
        })
        self.assertIn('Rencana uji petik lapangan', rep_with_samp['html'])

        # Laporan Lengkap with Section Dividers (4 chapters + disabilitas prioritized before TPS)
        rep_div = self.rpc('get_report_html', {
            'design': 'editorial',
            'non_stage': True,
            'include_dividers': True,
        })
        self.assertEqual(rep_div['html'].count('<article class="sheet paper divider-page"'), 4)
        self.assertIn('CAKUPAN BAGIAN INI', rep_div['html'])
        self.assertIn('Dicetak pada tanggal', rep_div['html'])
        self.assertLess(
            rep_div['html'].index('data-section="Pemilih disabilitas"'),
            rep_div['html'].index('data-section="Kepadatan TPS"'),
        )
        self.assertIn('volatility', state)
        self.assertIn('RATOLINDO', state['volatility'])
        vol_rat = state['volatility']['RATOLINDO']
        for key in ('tier', 'quadrant', 'q_code', 'churn_rate'):
            self.assertIn(key, vol_rat)
            self.assertIsNotNone(vol_rat[key])

        # Save district notes
        state = self.rpc('save_district_notes', {
            'period': '2026-3',
            'notes_map': {
                'RATOLINDO': {'status': 'Sedang klarifikasi KPU', 'note': 'Cek kepadatan TPS', 'ba_ref': 'BA-01'}
            },
        })
        self.assertEqual(state['district_notes']['RATOLINDO']['ba_ref'], 'BA-01')

        # Export Excel, Word report, Surat Saran (.docx), Sampling Excel, and Snapshot
        out_xlsx = Path(self.tmp.name) / 'rekap.xlsx'
        out_docx = Path(self.tmp.name) / 'laporan.docx'
        out_saran = Path(self.tmp.name) / 'saran.docx'
        out_samp = Path(self.tmp.name) / 'sampling.xlsx'
        out_snap = Path(self.tmp.name) / 'snapshot.pdpb'
        self.assertTrue(self.rpc('export_excel', {'destination': str(out_xlsx)})['ok'])
        self.assertTrue(self.rpc('export_docx', {'destination': str(out_docx)})['ok'])
        self.assertTrue(self.rpc('export_saran_docx', {'destination': str(out_saran)})['ok'])
        self.assertTrue(self.rpc('export_sampling_excel', {'destination': str(out_samp), 'total_samples': 150})['ok'])
        self.assertTrue(self.rpc('save_snapshot', {'destination': str(out_snap)})['ok'])
        self.assertTrue(out_xlsx.is_file() and out_xlsx.stat().st_size > 1000)
        self.assertTrue(out_docx.is_file() and out_docx.stat().st_size > 1000)
        with zipfile.ZipFile(out_docx) as zf:
            media_pngs = [n for n in zf.namelist() if n.startswith('word/media/') and n.endswith('.png')]
        self.assertGreaterEqual(len(media_pngs), 3)
        self.assertTrue(out_saran.is_file() and out_saran.stat().st_size > 1000)
        self.assertTrue(out_samp.is_file() and out_samp.stat().st_size > 1000)
        self.assertTrue(out_snap.is_file() and out_snap.stat().st_size > 500)

        # Finalize, inspect history & revision diff, then Reopen
        state = self.rpc('finalize_period', {'period': '2026-3', 'note': 'Pleno TW3 OK'})
        self.assertTrue(state['is_final'])
        self.assertEqual(len(state['final_history']), 1)
        hist_res = self.rpc('get_final_history', {'period': '2026-3'})
        self.assertEqual(hist_res['entries'][0]['note'], 'Pleno TW3 OK')
        diff_res = self.rpc('compare_revisions', {'table_mode': 'aktif'})
        self.assertGreaterEqual(len(diff_res['sources']), 1)
        self.assertEqual(len(diff_res['rows']), 12)
        state = self.rpc('reopen_period', {'period': '2026-3', 'reason': 'Uji buka perbaikan'})
        self.assertFalse(state['is_final'])
        self.assertTrue(state['is_reopened'])

        # Backup
        out_zip = Path(self.tmp.name) / 'backup.zip'
        bak = self.rpc('backup_periods', {'destination': str(out_zip)})
        self.assertTrue(bak['ok'] and out_zip.is_file())

        # Clean EOF shutdown
        assert self.proc.stdin is not None
        self.proc.stdin.close()
        code = self.proc.wait(timeout=5)
        self.assertEqual(code, 0)

    def test_updater_rpc_and_zip_inspection(self):
        info = self.rpc('get_updater_info', {'consume_receipt': True})
        self.assertEqual(info['install_mode'], 'unpacked')
        self.assertFalse(info['config']['has_token'])
        self.assertNotIn('token', info['config'])

        saved = self.rpc('save_updater_config', {
            'repo': 'org/custom',
            'manifest_url': '',
            'auto_check': False,
            'token': 'secret-tok-123',
        })
        self.assertEqual(saved['config']['repo'], 'org/custom')
        self.assertFalse(saved['config']['auto_check'])
        self.assertTrue(saved['config']['has_token'])
        self.assertNotIn('token', saved['config'])

        cleared = self.rpc('save_updater_config', {'clear_token': True})
        self.assertFalse(cleared['config']['has_token'])

        valid_zip = Path(self.tmp.name) / 'PDPB_Bawaslu_Source_v9.9.9.zip'
        with zipfile.ZipFile(valid_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('Aplikasi_PDPB_PySide6.py', '# entry\n')
            zf.writestr('app_version.py', 'APP_VERSION = "9.9.9"\n')

        inspected = self.rpc('inspect_update_zip', {'path': str(valid_zip)})
        self.assertTrue(inspected['update_available'])
        self.assertEqual(inspected['info']['version'], '9.9.9')

        bad_zip = Path(self.tmp.name) / 'invalid.zip'
        with zipfile.ZipFile(bad_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('random.txt', 'not an app\n')

        self._req_id += 1
        req = {'jsonrpc': '2.0', 'id': self._req_id, 'method': 'inspect_update_zip', 'params': {'path': str(bad_zip)}}
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps(req) + '\n')
        self.proc.stdin.flush()
        resp = json.loads(self.proc.stdout.readline())
        self.assertIn('error', resp)
        self.assertIn('tidak dikenali', resp['error']['message'])


if __name__ == '__main__':
    unittest.main()
