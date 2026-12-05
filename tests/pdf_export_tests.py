"""Native export, active data, discrepancy and safe-save regression checks."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QTimer
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QProgressDialog, QPushButton
import Aplikasi_PDPB_PySide6 as ui
from period_library import PeriodLibrary
from report_content import build_html, DISCLAIMER, DESIGNS, percent
from report_charts import generate_charts
from report_pdf import print_html_pdf
from app_language import DIVISION_NAME


def fixture():
    rows = {}
    for i, (name, _) in enumerate(ui.core.DEFAULT_KECAMATAN):
        new, removed = 25 + i, 20 + i
        rows[name] = dict(c3=1000, tms_sum=removed, total_baru=new, total_kpu=1005,
                         baru_lk=new // 2 + (i % 2), baru_pr=new - (new // 2 + (i % 2)),
                         ubah_lk=1, ubah_pr=2,
                         hasil_form_a=1005, diff=0, tps=3, lk=505, pr=500, total_ubah=3,
                         tms_list=[2, 1, 0, removed - 3, 0, 0, 0, 0, removed],
                         dis_list=[4, 1, 2, 1, 1, 1, 10])
    result = dict(per_kec=rows, kec_names=list(rows), discrepancies=[])
    for key, column in [('tot_c3','c3'), ('tot_kpu','total_kpu'), ('tot_hasil','hasil_form_a'),
                        ('tot_diff','diff'), ('tot_baru','total_baru'), ('tot_tms','tms_sum'),
                        ('tot_tps','tps'), ('tot_lk','lk'), ('tot_pr','pr'), ('tot_ubah','total_ubah'),
                        ('tot_baru_lk','baru_lk'), ('tot_baru_pr','baru_pr'),
                        ('tot_ubah_lk','ubah_lk'), ('tot_ubah_pr','ubah_pr')]:
        result[key] = sum(row[column] for row in rows.values())
    result['tot_dis_cats'] = [sum(row['dis_list'][i] for row in rows.values()) for i in range(7)]
    result['tot_tms_cats'] = [sum(row['tms_list'][i] for row in rows.values()) for i in range(9)]
    result.update(tot_meninggal=result['tot_tms_cats'][0], tot_ganda=result['tot_tms_cats'][1], tot_pindah=result['tot_tms_cats'][3])
    return result


def volatility(summary):
    proxy = ui.core.PDPBConverterApp.__new__(ui.core.PDPBConverterApp)
    proxy.summary_stats = summary
    return proxy.calculate_volatility_dataset()


def extracted(summary):
    data = {key:{} for key in ('aktif','tms','baru_ubah','disabilitas')}
    for name,row in summary['per_kec'].items():
        data['aktif'][name] = dict(total=row['total_kpu'],lk=row['lk'],pr=row['pr'],tps=row['tps'])
        data['tms'][name] = list(row['tms_list'])
        data['disabilitas'][name] = list(row['dis_list'])
        data['baru_ubah'][name] = dict(total_baru=row['total_baru'],baru_lk=row['baru_lk'],baru_pr=row['baru_pr'],
                                      total_ubah=row['total_ubah'],ubah_lk=row.get('ubah_lk', row['total_ubah']),ubah_pr=row.get('ubah_pr', 0))
    return data


class PdfExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        # Persisted user preferences must never affect fixtures or be changed by tests.
        self.settings_folder = tempfile.TemporaryDirectory()
        self.settings = ui.QSettings(str(Path(self.settings_folder.name) / 'preferences.ini'), ui.QSettings.IniFormat)
        self.settings_patch = patch.object(ui, 'QSettings', return_value=self.settings)
        self.settings_patch.start()

    def tearDown(self):
        self.settings_patch.stop()
        self.settings_folder.cleanup()

    def test_native_export_all_designs_uses_active_data(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(ui, 'PeriodLibrary', return_value=PeriodLibrary(Path(folder) / 'periods.json')), \
             patch.object(ui.MainWindowPDPB, 'autoload_initial_file'):
            window = ui.MainWindowPDPB()
            window.current_file = str(Path(folder) / 'fixture.pdpb')
            window.preview_period = 'Triwulan IV Tahun 2027'
            window.summary_stats = fixture()
            window.extracted_data = extracted(window.summary_stats)
            self.assertEqual(window.combo_pdf_design.currentData(), 'editorial')
            for key in DESIGNS:
                with self.subTest(design=key):
                    window.combo_pdf_design.setCurrentIndex(window.combo_pdf_design.findData(key))
                    output = Path(folder) / f'{key}.pdf'
                    failures = []
                    with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(output), '')), \
                         patch.object(QMessageBox, 'critical', side_effect=lambda *args: failures.append(args[-1])), \
                         patch.object(QMessageBox, 'warning', side_effect=lambda *args: failures.append(args[-1])), \
                         patch.object(QMessageBox, 'question', return_value=QMessageBox.No):
                        window.export_pdf_action()
                    self.assertEqual(failures, [])
                    pdf = QPdfDocument()
                    pdf.load(str(output))
                    self.assertGreaterEqual(pdf.pageCount(), 7)
                    size = pdf.pagePointSize(0)
                    self.assertEqual(size.width() > size.height(), key == 'visual')
                    text = '\n'.join(pdf.getAllText(i).text() for i in range(pdf.pageCount()))
                    normal = lambda value: ' '.join(value.split())
                    self.assertIn('12.060', text)
                    self.assertNotIn('126.542', text)
                    self.assertIn('TRIWULAN IV TAHUN 2027', text)
                    self.assertEqual(text.count('Kami dari Bawaslu'), 1)
                    self.assertIn(normal(DISCLAIMER), normal(pdf.getAllText(pdf.pageCount() - 1).text()))
                    self.assertIn('WITA', text)
                    self.assertIn(normal(DIVISION_NAME), normal(pdf.getAllText(pdf.pageCount()-1).text()))
                    pdf.close()
                    del pdf
            window.close()
            ui.plt.close('all')

    def test_opposite_differences_not_reported_as_all_matching(self):
        st = fixture()
        names = list(st['per_kec'])
        st['per_kec'][names[0]]['diff'] = 10
        st['per_kec'][names[1]]['diff'] = -10
        charts = {key: 'file:///test.png' for key in ('mutasi','alasan','wilayah','disabilitas')}
        html = build_html(st, volatility(st), '<script>alert(1)</script>', 'editorial', charts, non_stage=False)
        self.assertIn('Ada 2 kecamatan dengan selisih jumlah.', html)
        self.assertNotIn('Tidak ada selisih jumlah di seluruh', html)
        self.assertIn('Bawaslu bersama Panwaslu Kecamatan', html)
        self.assertNotIn('<script>alert(1)</script>', html)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', html)

    def test_equal_zero_and_large_bars_do_not_overlap(self):
        from report_content import bars
        from report_pdf import _preflight
        st = fixture()
        for i, row in enumerate(st['per_kec'].values()):
            row['total_baru'], row['tms_sum'] = [(49,49), (30,29), (0,0), (999999,999998)][i % 4]
        with tempfile.TemporaryDirectory() as folder:
            for visual in (False, True):
                images = generate_charts(st, volatility(st), folder, visual=visual)
                self.assertEqual(images['label_check'], {'value_labels':24,'bars':24,'collisions':0})
                _preflight(bars('uji-jumlah-besar',['Ampana Kota','Ratolindo'],[1999997,1999997],
                                visual=visual,statuses=['Periksa dokumen','Pemantauan rutin']))

    def test_history_stops_at_active_period_and_skips_forecast_across_gaps(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(ui, 'PeriodLibrary', return_value=PeriodLibrary(Path(folder) / 'periods.json')), \
             patch.object(ui.MainWindowPDPB, 'autoload_initial_file'):
            window = ui.MainWindowPDPB()
            source = Path(folder) / 'fixture.mhtml'
            source.write_text('Synthetic export fixture', encoding='utf-8')
            library = window.period_library
            record, _ = library.add(str(source), '2027-4', 'fixture')
            library.primary['2027-4'] = record['id']
            library.active = '2027-4'
            library.baselines['2027-4'] = dict(ui.core.DEFAULT_KECAMATAN)
            window.current_file = str(source)
            window.summary_stats = fixture()
            window.extracted_data = extracted(window.summary_stats)
            window.timeline_datasets = [
                {'file':'earlier.mhtml','sort_key':(2027,9), 'total_kpu':11600},
                {'file':str(source),'sort_key':(2027,12), 'total_kpu':12060},
                {'file':'future.mhtml','sort_key':(2028,3), 'total_kpu':99000},
            ]
            for gap in (False, True):
                window.timeline_datasets[0]['sort_key'] = (2027,6 if gap else 9)
                output = Path(folder) / f'history-{gap}.pdf'
                with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(output), '')), \
                     patch.object(QMessageBox, 'critical', side_effect=lambda *args: self.fail(args[-1])), \
                     patch.object(QMessageBox, 'warning', side_effect=lambda *args: self.fail(args[-1])), \
                     patch.object(QMessageBox, 'question', return_value=QMessageBox.No):
                    window.export_pdf_action()
                pdf = QPdfDocument()
                pdf.load(str(output))
                text = '\n'.join(pdf.getAllText(i).text() for i in range(pdf.pageCount()))
                self.assertIn('11.600', text)
                self.assertNotIn('99.000', text)
                self.assertEqual('Perkiraan dua triwulan berikutnya' in text, not gap)
                if gap:
                    self.assertIn('Perkiraan belum ditampilkan', text)
                else:
                    self.assertIn('TW 1 2028', text)
                    self.assertIn('TW 2 2028', text)
                pdf.close()
                del pdf
            window.close()
            ui.plt.close('all')

    def test_approved_layouts_use_analysis_order_and_retain_detailed_figures(self):
        from bs4 import BeautifulSoup
        from data_analysis import analyze
        st = fixture()
        result = analyze(st,extracted(st))
        for design in DESIGNS:
            html = build_html(st,volatility(st),'Triwulan IV Tahun 2027',design,analysis=result)
            soup = BeautifulSoup(html,'html.parser')
            self.assertEqual(len(soup.select('.sheet')),9)
            for key in ('pencocokan','perubahan','pertumbuhan','kepadatan-tps','disabilitas','tms-kecamatan','pemilih-baru'):
                self.assertEqual(len(soup.select(f'.{key} tbody tr')),12)
            bars = soup.select('[data-report-chart="prioritas-pemeriksaan"] .bar')
            self.assertEqual([int(bar['data-value']) for bar in bars],[r['gross'] for r in result['priorities']])
            self.assertEqual([bar['fill'] for bar in bars],['#94A3B8' if r['status']=='Pemantauan rutin' else '#1B365D' for r in result['priorities']])
            self.assertEqual([node['class'][0] for node in soup.select('.cover .summary-strip>div')],
                             ['metric-addition','metric-removal','metric-correction','metric-information'])
            self.assertEqual(len(soup.select('[data-section="Pemilih baru"] .summary-strip>div')),4)
            self.assertEqual(len(soup.select('.disabilitas tbody tr td')),108)
            self.assertEqual(len(soup.select('.kepadatan-tps tbody tr td')),72)
            self.assertIn('Bawaslu',soup.select('.sheet')[-1].select_one('.report-disclaimer').get_text())
            self.assertNotIn('126.542',html)

    def test_missing_source_rows_are_not_printed_as_zero(self):
        from bs4 import BeautifulSoup
        from data_analysis import analyze
        st = fixture()
        data = extracted(st)
        name = next(iter(st['per_kec']))
        del data['tms'][name]
        html = build_html(st,volatility(st),'Triwulan IV Tahun 2027','editorial',analysis=analyze(st,data))
        soup = BeautifulSoup(html,'html.parser')
        row = next(r for r in soup.select('.tms-kecamatan tbody tr') if r.td.get_text()==name.title())
        self.assertEqual(row.select('td')[1].get_text(),'—')
        self.assertEqual(row.select('td')[3].get_text(),'—')
        self.assertIn('Data belum lengkap',soup.select_one('.cover').get_text())
        self.assertIsNotNone(soup.select_one('.quality'))
        self.assertIn('Selisih',soup.get_text())

    def test_report_status_tracks_final_reopening_and_preview(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as folder:
            library = PeriodLibrary(Path(folder)/'library.json')
            source = Path(folder)/'fixture.mhtml'
            source.write_text('Synthetic source',encoding='utf-8')
            record,_ = library.add(source,'2027-4','fixture')
            library.primary['2027-4'] = record['id']
            library.active = '2027-4'
            st = fixture()
            library.set_baseline('2027-4',{n:r['c3'] for n,r in st['per_kec'].items()})
            owner = SimpleNamespace(period_library=library,preview_period=None,summary_stats=st,current_file=str(source))
            context = lambda:ui.MainWindowPDPB._report_context(owner)
            self.assertEqual(context()['status'],'Draf')
            library.finalize('2027-4',extracted(st),library.baselines['2027-4'],st,note='fixture final')
            self.assertEqual(context()['status'],'Final')
            self.assertEqual(context()['revision'],1)
            self.assertEqual(context()['final_history'],['2027-4'])
            library.reopen('2027-4','Perbaiki dokumen')
            self.assertEqual(context()['status'],'Dalam perbaikan')
            self.assertIsNone(context()['finalized_at'])
            self.assertEqual(context()['final_history'],[])
            owner.preview_period = 'Triwulan I Tahun 2028'
            self.assertEqual(context()['status'],'Draf')

    def test_layout_failure_and_cancel_preserve_existing_pdf(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / 'test.html', Path(folder) / 'existing.pdf'
            target.write_bytes(b'original PDF bytes')
            source.write_text('<svg viewBox="0 0 300 80"><text x="40" y="40">Jumlah</text><rect class="bar" x="40" y="25" width="100" height="20"/></svg>', encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'bertumpuk'):
                print_html_pdf(source, target, 'editorial', timeout_ms=5000)
            self.assertEqual(target.read_bytes(), b'original PDF bytes')
            source.write_text('<p>Waiting for cancellation</p>', encoding='utf-8')
            progress = QProgressDialog('Testing', 'Batalkan', 0, 0)
            progress.show()
            QTimer.singleShot(100, progress.findChild(QPushButton).click)
            self.assertIsNone(print_html_pdf(source, target, 'editorial', progress=progress, timeout_ms=5000))
            self.assertEqual(target.read_bytes(), b'original PDF bytes')
            progress.close()

    def test_missing_engine_resource_and_timeout_preserve_destination(self):
        import report_pdf
        with tempfile.TemporaryDirectory() as folder:
            source,target = Path(folder)/'test.html',Path(folder)/'existing.pdf'
            target.write_bytes(b'unchanged')
            source.write_text('<p>Dokumen uji</p>',encoding='utf-8')
            with patch.object(report_pdf,'engine_path',return_value=Path(folder)/'missing.exe'):
                with self.assertRaisesRegex(RuntimeError,'Komponen cetak'):
                    print_html_pdf(source,target,'editorial')
            with self.assertRaisesRegex(RuntimeError,'waktu tunggu'):
                print_html_pdf(source,target,'editorial',timeout_ms=1)
            source.write_text('<img src="file:///missing-pdpb-resource.png"><p>Dokumen uji</p>',encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError,'belum termuat lengkap'):
                print_html_pdf(source,target,'editorial')
            source.write_text('<style>@font-face{font-family:Missing;src:url(file:///missing-pdpb-font.ttf)}p{font-family:Missing}</style><p>Dokumen uji</p>',encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError,'belum termuat lengkap'):
                print_html_pdf(source,target,'editorial')
            self.assertEqual(target.read_bytes(),b'unchanged')

    def test_long_table_continues_with_page_numbers_and_final_note(self):
        from bs4 import BeautifulSoup
        from report_content import table
        st=fixture()
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            for design in DESIGNS:
                soup=BeautifulSoup(build_html(st,volatility(st),'Triwulan IV Tahun 2027',design),'html.parser')
                rows=[[f'RINCIAN-{i:03}', 'Periksa dokumen dan cocokkan hasil pemeriksaan bersama warga. '*4] for i in range(65)]
                extra=BeautifulSoup('<article class="sheet paper"><div class="page-content"><h1>Rincian pemeriksaan tambahan</h1>'+table('stress',['Pengenal pemeriksaan','Rincian dokumen'],rows,text=True)+'</div></article>','html.parser')
                soup.select('.sheet')[-1].insert_before(extra.article)
                source=folder/(design+'.html');source.write_text(str(soup),encoding='utf-8')
                target=folder/(design+'.pdf');result=print_html_pdf(source,target,design)
                self.assertGreater(result['pages'],8)
                self.assertEqual(result['engine'],'WeasyPrint')
                doc=QPdfDocument();doc.load(str(target))
                texts=[doc.getAllText(i).text() for i in range(doc.pageCount())]
                all_text=''.join(texts)
                for i in range(65):self.assertIn(f'RINCIAN-{i:03}',all_text)
                self.assertGreater(all_text.count('Pengenal pemeriksaan'),1)
                self.assertEqual(all_text.count('Kami dari Bawaslu'),1)
                self.assertIn('Kami dari Bawaslu',texts[-1]);doc.close();del doc

    def test_multi_quarter_pdf_page_budget_preserves_findings_and_sampling_sheet(self):
        import copy
        from bs4 import BeautifulSoup
        from pdpb_summary import build_summary
        from period_library import analysis_from_summary
        from data_analysis import analyze, forecast

        base_st = fixture()
        base_data = extracted(base_st)
        base_baseline = {n: r['c3'] for n, r in base_st['per_kec'].items()}

        # 1. Single-quarter with include_sampling=True adds exactly 1 concise Uji Petik sheet (9 -> 10, termasuk bagian Pemilih baru)
        single_res = analyze(base_st, base_data)
        html_samp = build_html(base_st, volatility(base_st), 'Triwulan IV Tahun 2027', 'editorial',
                               analysis=single_res, include_sampling=True)
        soup_samp = BeautifulSoup(html_samp, 'html.parser')
        self.assertEqual(len(soup_samp.select('.sheet')), 10)
        self.assertIsNotNone(soup_samp.select_one('[data-report-table="uji-petik"]'))

        # 2. Eight balanced quarters stay within page budget and never drop older 'Periksa' findings
        periods = ['2025-1','2025-2','2025-3','2025-4','2026-1','2026-2','2026-3','2026-4']
        hist, finals, forecasts = [], {}, []
        baseline = dict(base_baseline)
        last_summary, last_data = None, None
        for i, p in enumerate(periods):
            d = copy.deepcopy(base_data)
            for name, row in d['aktif'].items():
                final_val = baseline[name] + d['baru_ubah'][name]['total_baru'] - d['tms'][name][8]
                if i == 1 and name == 'RATOLINDO':
                    final_val += 4  # Inject an older discrepancy in Q2
                row['total'] = final_val
                row['lk'] = final_val - row['pr']
            s = build_summary(d, baseline, list(baseline))
            hist.append(analysis_from_summary(s, p, state='Final', final_id=f'f{i}', extracted_data=d))
            finals[p] = [dict(id=f'f{i}', revision=1, summary=s)]
            if i >= 1:
                est = forecast(hist)
                if est:
                    forecasts.append(dict(origin_period=p, origin_revision=1, last_actual=s['tot_kpu'], estimates=est))
            baseline = {name: row['total_kpu'] for name, row in s['per_kec'].items()}
            last_summary, last_data = s, d
        res = analyze(last_summary, last_data, hist, forecasts=forecasts, finals=finals)
        self.assertEqual(len(res['continuity']), 84)
        self.assertEqual(len(res['forecast_evaluation']), 14)

        with tempfile.TemporaryDirectory() as folder:
            for design, max_pages in (('editorial', 17), ('visual', 16)):
                html = build_html(last_summary, volatility(last_summary), 'Triwulan IV Tahun 2026',
                                  design, history=hist, analysis=res, include_sampling=False)
                soup = BeautifulSoup(html, 'html.parser')
                self.assertIn('diringkas 1 baris per transisi', html)
                self.assertIn('Menampilkan 6 evaluasi perkiraan terbaru', html)
                # Older 'Periksa' finding for RATOLINDO must remain visible in the condensed continuity table
                cont_table = soup.select_one('[data-report-table="analysis-2"]')
                self.assertIsNotNone(cont_table)
                self.assertIn('RATOLINDO', cont_table.get_text())
                self.assertIn('Periksa', cont_table.get_text())
                # Forecast table capped at 6 rows
                fc_table = soup.select_one('[data-report-table="analysis-5"]')
                self.assertEqual(len(fc_table.select('tbody tr')), 6)

                src = Path(folder) / f'q8_{design}.html'
                src.write_text(html, encoding='utf-8')
                out = Path(folder) / f'q8_{design}.pdf'
                result = print_html_pdf(src, out, design)
                self.assertLessEqual(result['pages'], max_pages)

    def test_custom_report_sections_and_pleno_preset(self):
        from types import SimpleNamespace
        from PySide6.QtCore import QSettings
        from bs4 import BeautifulSoup
        from data_analysis import analyze
        from report_content import REPORT_SECTIONS
        from report_pdf import export_pdf
        from report_workspace import ReportWorkspace

        st = fixture()
        res = analyze(st, extracted(st))

        # 1. Preset Ringkas (Pleno): Ringkasan + Pencocokan + Prioritas + Uji Petik + Penutup = 5 sheets
        pleno_sections = ['pencocokan', 'prioritas', 'uji_petik']
        html_pleno = build_html(st, volatility(st), 'Triwulan IV Tahun 2027', 'editorial',
                                analysis=res, included_sections=pleno_sections)
        soup_pleno = BeautifulSoup(html_pleno, 'html.parser')
        self.assertEqual(len(soup_pleno.select('.sheet')), 5)
        self.assertEqual(
            [s['data-section'] for s in soup_pleno.select('.sheet')],
            ['Ringkasan laporan', 'Pencocokan jumlah', 'Prioritas pemeriksaan', 'Rencana uji petik', 'Tindak lanjut dan catatan'],
        )
        self.assertIsNotNone(soup_pleno.select_one('[data-report-table="uji-petik"]'))
        self.assertNotIn('Penyebab pencoretan pemilih', html_pleno)

        # 1b. Full audit order in build_html matches REPORT_SECTIONS 1..10 sequence
        all_keys = [k for k, _, _ in REPORT_SECTIONS]
        html_all = build_html(st, volatility(st), 'Triwulan IV Tahun 2027', 'editorial',
                              analysis=res, included_sections=all_keys)
        soup_all = BeautifulSoup(html_all, 'html.parser')
        self.assertEqual(
            [s['data-section'] for s in soup_all.select('.sheet')],
            ['Ringkasan laporan', 'Pencocokan jumlah', 'Penyebab TMS', 'Rincian perubahan', 'Pemilih baru',
             'Kepadatan TPS', 'Pemilih disabilitas', 'Prioritas pemeriksaan', 'Rencana uji petik',
             'Data dan riwayat pemeriksaan', 'Tindak lanjut dan catatan'],
        )
        intro_by_sec = {s['data-section']: (s.select_one('.intro').get_text() if s.select_one('.intro') else '')
                        for s in soup_all.select('.sheet')}
        sec_text = {s['data-section']: s.get_text() for s in soup_all.select('.sheet')}
        self.assertIn('Tercatat', intro_by_sec['Pemilih baru'])
        self.assertIn('Laki-laki', intro_by_sec['Pemilih baru'])
        self.assertIn('perempuan', intro_by_sec['Pemilih baru'])
        self.assertIn('%', intro_by_sec['Pemilih baru'])
        self.assertIn('Sorotan pemilih baru', sec_text['Pemilih baru'])
        baru_table = soup_all.select_one('[data-report-table="pemilih-baru"]')
        self.assertIsNotNone(baru_table)
        self.assertEqual([th.get_text() for th in baru_table.select('thead th')],
                         ['Kecamatan', 'Baru', 'Laki-laki', 'Perempuan', '% Lk', '% Pr', '% dari total baru', '% dari pemilih kini'])
        baru_counts = [int(tr.select('td')[1].get_text().replace('.', '')) for tr in baru_table.select('tbody tr')]
        self.assertEqual(baru_counts, sorted(baru_counts, reverse=True))
        for tr in baru_table.select('tbody tr'):
            cells = [td.get_text() for td in tr.select('td')]
            total_b, lk_b, pr_b = (int(c.replace('.', '')) for c in cells[1:4])
            self.assertEqual(lk_b + pr_b, total_b)
            if total_b:
                self.assertEqual(cells[4], percent(lk_b / total_b * 100, 1))
                self.assertEqual(cells[5], percent(pr_b / total_b * 100, 1))
        gender_svg = soup_all.select_one('[data-report-chart="gender-baru"]')
        self.assertIsNotNone(gender_svg)
        self.assertIn('Pemilih aktif', gender_svg.get_text())
        self.assertIn('Pemilih baru', gender_svg.get_text())
        self.assertIn('Perbaikan data', gender_svg.get_text())
        fills = {rect.get('fill') for rect in gender_svg.select('rect.bar')}
        self.assertEqual(fills, {'#2563EB', '#DB2777'})
        self.assertIn('%', soup_all.select_one('.cover .lead-number').get_text())
        self.assertIn('paling banyak karena', intro_by_sec['Penyebab TMS'])
        self.assertIn('total mutasi kabupaten', intro_by_sec['Rincian perubahan'])
        self.assertIn('300 pemilih per TPS untuk tahapan Pemilu', intro_by_sec['Kepadatan TPS'])
        self.assertIn('500 untuk Pilkada', intro_by_sec['Kepadatan TPS'])
        self.assertIn('fisik', intro_by_sec['Pemilih disabilitas'])
        self.assertIn('Sorotan data disabilitas', sec_text['Pemilih disabilitas'])
        self.assertIn('Ampana Kota', sec_text['Pemilih disabilitas'])
        self.assertIn('total mutasi kabupaten', intro_by_sec['Prioritas pemeriksaan'])

        # 1c. Verify consistent descending sorting across charts & analytical tables
        dis_bars = [int(b['data-value']) for b in soup_all.select('[data-report-chart="jenis-disabilitas"] .bar')]
        self.assertEqual(dis_bars, sorted(dis_bars, reverse=True))
        tms_vals = [int(tr.select('td')[1].get_text().replace('.', '')) for tr in soup_all.select('.tms-kecamatan tbody tr')]
        self.assertEqual(tms_vals, sorted(tms_vals, reverse=True))
        perubahan_rows = soup_all.select('.perubahan tbody tr')
        mut_vals = [int(tr.select('td')[5].get_text().replace('.', '')) for tr in perubahan_rows]
        self.assertEqual(mut_vals, sorted(mut_vals, reverse=True))
        for top_name in [tr.select('td')[0].get_text() for tr in perubahan_rows[:3]]:
            self.assertIn(top_name, intro_by_sec['Rincian perubahan'])

        # Test varying net delta sorting (+ and -) on pertumbuhan table
        import copy
        st_var = copy.deepcopy(st)
        d_names = list(st_var['per_kec'])
        st_var['per_kec'][d_names[0]]['total_baru'] += 20
        st_var['per_kec'][d_names[1]]['tms_sum'] += 15
        html_var = build_html(st_var, volatility(st_var), 'Triwulan IV Tahun 2027', 'editorial',
                              included_sections=['perubahan'])
        soup_var = BeautifulSoup(html_var, 'html.parser')
        net_vals = [int(tr.select('td')[2].get_text().replace('+', '').replace('.', ''))
                    for tr in soup_var.select('.pertumbuhan tbody tr')]
        self.assertEqual(net_vals, sorted(net_vals, reverse=True))
        self.assertGreater(net_vals[0], 0)
        self.assertLess(net_vals[-1], 0)

        # 2. Minimal (no optional sections): Cover + Closing only = 2 sheets
        html_min = build_html(st, volatility(st), 'Triwulan IV Tahun 2027', 'editorial',
                              analysis=res, included_sections=[])
        soup_min = BeautifulSoup(html_min, 'html.parser')
        self.assertEqual(len(soup_min.select('.sheet')), 2)

        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'pleno.pdf'
            meta = export_pdf(out, st, volatility(st), 'Triwulan IV Tahun 2027', 'editorial',
                              analysis=res, included_sections=pleno_sections)
            self.assertEqual(meta['pages'], 5)
            doc = QPdfDocument()
            try:
                doc.load(str(out))
                self.assertEqual(doc.pageCount(), 5)
                last_text = doc.getAllText(doc.pageCount() - 1).text()
                self.assertIn('Kami dari Bawaslu', last_text)
                self.assertIn('WITA', last_text)
            finally:
                doc.close()
                del doc

            # 3. ReportWorkspace UI menu presets + QSettings persistence
            from PySide6.QtWidgets import QWidget
            prefs = QSettings(str(Path(folder) / 'prefs.ini'), QSettings.IniFormat)
            owner = QWidget()
            owner.preferences = prefs
            owner.summary_stats = None
            owner.extracted_data = None
            owner.analysis_result = None
            owner._render_laporan_eksekutif = lambda: None
            owner._render_narasi_saran = lambda: None
            owner.export_docx_action = lambda: None
            owner.copy_laporan_action = lambda: None
            ws = ReportWorkspace(owner)
            default_keys = [k for k, _, d in REPORT_SECTIONS if d]
            self.assertEqual(ws.selected_sections(), default_keys)
            self.assertIn(f'({len(default_keys)}/{len(REPORT_SECTIONS)})', ws.btn_sections.text())
            self.assertTrue(ws.section_actions['pencocokan'].text().startswith('1. '))
            self.assertTrue(ws.section_actions['tms'].text().startswith('2. '))
            self.assertTrue(ws.section_actions['perubahan'].text().startswith('3. '))
            self.assertTrue(ws.section_actions['pemilih_baru'].text().startswith('4. '))
            self.assertTrue(ws.section_actions['tps'].text().startswith('5. '))
            self.assertTrue(ws.section_actions['disabilitas'].text().startswith('6. '))
            self.assertTrue(ws.section_actions['riwayat'].text().startswith('11. '))
            ws._apply_section_preset(pleno_sections)
            self.assertEqual(ws.selected_sections(), pleno_sections)
            self.assertIn(f'(3/{len(REPORT_SECTIONS)})', ws.btn_sections.text())
            ws.cleanup()
            ws.deleteLater()

            # Reload from QSettings and verify persisted selection
            ws2 = ReportWorkspace(owner)
            self.assertEqual(ws2.selected_sections(), pleno_sections)
            ws2.cleanup()
            ws2.deleteLater()
            owner.deleteLater()

    def test_lembar_pleno_one_page_all_designs(self):
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QWidget
        from data_analysis import analyze
        from report_pdf import export_pdf
        from report_workspace import ReportWorkspace

        st = fixture()
        res = analyze(st, extracted(st))
        with tempfile.TemporaryDirectory() as folder:
            for design in DESIGNS:
                with self.subTest(design=design):
                    out = Path(folder) / f'lembar_pleno_{design}.pdf'
                    meta = export_pdf(out, st, volatility(st), 'Triwulan IV Tahun 2027', design,
                                      analysis=res, included_sections=['lembar_pleno'])
                    self.assertEqual(meta['pages'], 1)
                    doc = QPdfDocument()
                    try:
                        doc.load(str(out))
                        self.assertEqual(doc.pageCount(), 1)
                        text = ' '.join(doc.getAllText(0).text().split())
                        self.assertIn('Lembar pleno pengawasan PDPB', text)
                        self.assertIn('Siap pleno', text)
                        self.assertIn('Keputusan rapat pleno', text)
                        self.assertIn('Kami dari Bawaslu', text)
                        self.assertIn('WITA', text)
                    finally:
                        doc.close()
                        del doc

            # Verify ReportWorkspace Lembar Pleno preset + QSettings persistence
            prefs = QSettings(str(Path(folder) / 'prefs_pleno.ini'), QSettings.IniFormat)
            owner = QWidget()
            owner.preferences = prefs
            owner.summary_stats = None
            owner.extracted_data = None
            owner.analysis_result = None
            owner._render_laporan_eksekutif = lambda: None
            owner._render_narasi_saran = lambda: None
            owner.export_docx_action = lambda: None
            owner.copy_laporan_action = lambda: None
            ws = ReportWorkspace(owner)
            ws._apply_section_preset(['lembar_pleno'])
            self.assertEqual(ws.selected_sections(), ['lembar_pleno'])
            self.assertEqual(ws.btn_sections.text(), 'Lembar Pleno (1 hal)')
            ws.cleanup()
            ws.deleteLater()

            ws2 = ReportWorkspace(owner)
            self.assertTrue(ws2.one_page_mode)
            self.assertEqual(ws2.selected_sections(), ['lembar_pleno'])
            ws2.cleanup()
            ws2.deleteLater()
            owner.deleteLater()

    def test_cover_key_points_highlight_quarter_movements_without_audit_directives(self):
        import copy
        from bs4 import BeautifulSoup
        from data_analysis import analyze

        # 1. Standard fixture: factual key points replace audit directives
        st = fixture()
        res = analyze(st, extracted(st))
        html = build_html(st, volatility(st), 'Triwulan IV Tahun 2027', 'editorial', analysis=res)
        soup = BeautifulSoup(html, 'html.parser')
        cover_text = soup.select_one('.cover').get_text()
        findings_text = soup.select_one('.cover .findings').get_text()
        findings_lower = findings_text.lower()
        self.assertIn('Poin kunci pergerakan data', cover_text)
        self.assertNotIn('Tiga fokus pemeriksaan', cover_text)
        for forbidden in ('uji petik', 'dahulukan', 'periksa bukti', 'pastikan layanan', 'prioritaskan', 'perlu dicek'):
            self.assertNotIn(forbidden, findings_lower)

        # 2. Asymmetric quarter fixture: 11 districts up, only AMPANA KOTA down, 0 ubah, 0 deaths, 2 diffs
        st_asym = copy.deepcopy(st)
        for name, row in st_asym['per_kec'].items():
            row.update(c3=10000, total_baru=100, baru_lk=50, baru_pr=50,
                       total_ubah=0, ubah_lk=0, ubah_pr=0,
                       tms_sum=1, tms_list=[0, 0, 0, 1, 0, 0, 0, 0, 1],
                       hasil_form_a=10099, total_kpu=10099, diff=0,
                       lk=5100, pr=4999, tps=30)
        st_asym['per_kec']['AMPANA KOTA'].update(
            total_baru=150, baru_lk=80, baru_pr=70, tms_sum=200,
            tms_list=[0, 0, 0, 200, 0, 0, 0, 0, 200],
            hasil_form_a=9950, total_kpu=9950, diff=0, lk=5000, pr=4950,
        )
        st_asym['per_kec']['RATOLINDO']['total_kpu'] += 2
        st_asym['per_kec']['RATOLINDO']['lk'] += 2
        st_asym['per_kec']['RATOLINDO']['diff'] = 2
        st_asym['per_kec']['ULUBONGKA']['total_kpu'] -= 1
        st_asym['per_kec']['ULUBONGKA']['lk'] -= 1
        st_asym['per_kec']['ULUBONGKA']['diff'] = -1
        for key, col in [('tot_c3', 'c3'), ('tot_kpu', 'total_kpu'), ('tot_hasil', 'hasil_form_a'),
                         ('tot_diff', 'diff'), ('tot_baru', 'total_baru'), ('tot_tms', 'tms_sum'),
                         ('tot_tps', 'tps'), ('tot_lk', 'lk'), ('tot_pr', 'pr'), ('tot_ubah', 'total_ubah'),
                         ('tot_baru_lk', 'baru_lk'), ('tot_baru_pr', 'baru_pr'),
                         ('tot_ubah_lk', 'ubah_lk'), ('tot_ubah_pr', 'ubah_pr')]:
            st_asym[key] = sum(r[col] for r in st_asym['per_kec'].values())
        st_asym['tot_tms_cats'] = [sum(r['tms_list'][i] for r in st_asym['per_kec'].values()) for i in range(9)]
        st_asym.update(tot_meninggal=0, tot_ganda=0, tot_pindah=st_asym['tot_tms'])

        data_asym = extracted(st_asym)
        res_asym = analyze(st_asym, data_asym)
        html_asym = build_html(st_asym, volatility(st_asym), 'Triwulan IV Tahun 2026', 'editorial', analysis=res_asym)
        soup_asym = BeautifulSoup(html_asym, 'html.parser')
        f_asym = soup_asym.select_one('.cover .findings').get_text()
        self.assertIn('hanya Ampana Kota yang turun', f_asym)
        self.assertIn('perbaikan data tercatat nihil (0 catatan)', f_asym)
        self.assertIn('terpusat di Ampana Kota', f_asym)
        self.assertIn('tanpa catatan meninggal di seluruh kecamatan', f_asym)
        self.assertIn('Catatan kecocokan angka', f_asym)
        self.assertIn('Ratolindo +2', f_asym)
        self.assertIn('Ulubongka -1', f_asym)

        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            for design in DESIGNS:
                with self.subTest(design=design):
                    src = folder / f'asym_{design}.html'
                    out = folder / f'asym_{design}.pdf'
                    src.write_text(
                        build_html(st_asym, volatility(st_asym), 'Triwulan IV Tahun 2026', design, analysis=res_asym),
                        encoding='utf-8',
                    )
                    meta = print_html_pdf(src, out, design)
                    self.assertEqual(meta['errors'], [])
                    doc = QPdfDocument()
                    try:
                        doc.load(str(out))
                        p0 = doc.getAllText(0).text()
                        p1 = doc.getAllText(1).text()
                        self.assertIn('Poin kunci pergerakan data', p0)
                        self.assertIn('Tentang data laporan', p0)
                        self.assertIn('Pencocokan Form A', p1)
                    finally:
                        doc.close()
                        del doc

            # 3. Incomplete data on formal design fits cleanly on page 1
            data_inc = copy.deepcopy(data_asym)
            del data_inc['tms'][next(iter(st_asym['per_kec']))]
            res_inc = analyze(st_asym, data_inc)
            src_inc = folder / 'incomplete_formal.html'
            out_inc = folder / 'incomplete_formal.pdf'
            src_inc.write_text(
                build_html(st_asym, volatility(st_asym), 'Triwulan IV Tahun 2026', 'formal', analysis=res_inc),
                encoding='utf-8',
            )
            meta_inc = print_html_pdf(src_inc, out_inc, 'formal')
            self.assertEqual(meta_inc['errors'], [])
            doc_inc = QPdfDocument()
            try:
                doc_inc.load(str(out_inc))
                p0_inc = doc_inc.getAllText(0).text()
                self.assertIn('Poin kunci pergerakan data', p0_inc)
                self.assertIn('Data belum lengkap', p0_inc)
            finally:
                doc_inc.close()
                del doc_inc


if __name__ == '__main__':
    unittest.main()
