"""Business rules, source completeness, genuine saved forecasts, and headless analysis regressions."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pdpb_core as core
from data_analysis import analyze, evaluate_forecasts, quality_checks, stratified_sampling_plan
from pdpb_summary import build_summary
from period_library import PeriodLibrary, analysis_from_summary
from saran_docx import build_saran_perbaikan_docx
from tests.finalization_tests import fixture_data
from tests.fixtures import get_or_create_sidalih_fixture


def history_item(summary, data, period):
    return analysis_from_summary(summary, period, extracted_data=data)


class DataAnalysisTests(unittest.TestCase):
    def test_real_mhtml_explains_causes_and_priority_without_changing_source(self):
        with tempfile.TemporaryDirectory() as fx_dir:
            source = get_or_create_sidalih_fixture(fx_dir)
            raw = source.read_bytes()
            _, tables = core.parse_sidalih_file(str(source))
            data = core.extract_sidalih_tables(tables)
            self.assertEqual(quality_checks(data, dict(core.DEFAULT_KECAMATAN)), [])
            baseline = dict(core.DEFAULT_KECAMATAN)
            summary = summary_from_data(data, baseline)
            result = analyze(summary, data, [history_item(summary, data, '2026-3')])
            self.assertEqual(result['gross'], 2641)
            self.assertAlmostEqual(result['top_volume_share'], 1496 / 2641 * 100)
            self.assertEqual(set(result['top_volume_names']), {'RATOLINDO', 'AMPANA KOTA', 'AMPANA TETE'})
            self.assertEqual(len(result['priorities']), 12)
            self.assertEqual(next(r for r in result['priorities'] if r['region'] == 'BATUDAKA')['gross'], 98)
            self.assertEqual(next(r for r in result['reasons'] if r['region'] == 'RATOLINDO')['cause'], 'Pindah domisili')
            self.assertEqual(source.read_bytes(), raw)

    def test_parser_reorders_tables_and_retains_missing_invalid_rows_and_source_totals(self):
        tables = [
            [['Wilayah','TPS','Lk','Pr','Total'],['A','2','505','500','1.005'],['B','2','','500','1000'],['TOTAL','4','1000','1000','2000']],
            [['Wilayah','Meninggal','Ganda','Di bawah umur','Pindah','WNA','TNI','Polri','TPS','TMS'],['A','0','0','0','0','0','0','0','0','0']],
            [['Wilayah','Baru Laki-Laki','Baru Perempuan','Ubah Laki-Laki','Ubah Perempuan','Total Baru','Total Ubah'],['A','5','0','3','0','5','3']],
            [['Wilayah','Fisik','Intelektual','Mental','Wicara','Rungu','Netra'],['A','0','0','0','0','0','0']]]
        data = core.extract_sidalih_tables(list(reversed(tables)))
        self.assertEqual(data['aktif']['A']['total'], 1005)
        self.assertNotIn('B', data['aktif'])
        alerts = quality_checks(data, ['A', 'B'])
        self.assertTrue(any(r['region'] == 'B' and r['status'] == 'Belum lengkap' for r in alerts))
        self.assertTrue(any(r['region'] == 'Kabupaten' and 'TOTAL' in r['detail'] for r in alerts))
        self.assertFalse(any(r['region'] == 'A' and r['status'] == 'Belum lengkap' for r in alerts))

    def test_all_table_totals_and_unknown_rows_are_checked(self):
        data, baseline, summary = fixture_data()
        name = next(iter(baseline))
        data['baru_ubah'][name]['baru_pr'] += 1
        data['baru_ubah'][name]['ubah_pr'] += 1
        data['tms'][name][8] += 1
        data['disabilitas'][name][6] += 1
        data['aktif']['UNKNOWN'] = dict(tps=1, lk=1, pr=0, total=1)
        alerts = quality_checks(data, baseline, summary)
        self.assertGreaterEqual(len(alerts), 5)
        self.assertTrue(any(r['region'] == 'UNKNOWN' for r in alerts))

    def test_zero_activity_not_classified_high_and_range_uses_latest_quarter_activity(self):
        data, baseline, summary = fixture_data()
        for row in summary['per_kec'].values():
            row.update(total_baru=0, tms_sum=0, total_ubah=0)
        zero = core.calculate_volatility_dataset(summary)
        self.assertTrue(all(r['tier_code'] == 'LOW' and r['q_code'] == 'Q4' for r in zero.values()))
        a, b, c = [history_item(summary, data, p) for p in ('2026-1', '2026-2', '2026-3')]
        for name in baseline:
            a['per_kec'][name]['aktif'] = 1000
            b['per_kec'][name]['aktif'] = 1500
            c['per_kec'][name].update(aktif=1100, awal=1500, baru=100, tms=500)
        vol = core.calculate_volatility_dataset(summary, [a, b, c])
        self.assertTrue(all(r['delta_aktif'] == -400 and r['q_code'] == 'Q2' for r in vol.values()))

    def test_continuity_accumulates_all_intervals_and_detects_offsets_and_gaps(self):
        data,baseline,summary = fixture_data()
        histories = [history_item(summary,data,p) for p in ('2026-1','2026-2','2026-3')]
        for item in histories[1:]:
            for row in item['per_kec'].values():
                row.update(baru=0,tms=0,awal=1005)
            item.update(tot_baru=0,tot_tms=0)
        names = list(baseline)
        histories[1]['per_kec'][names[0]]['aktif'] += 10
        histories[1]['per_kec'][names[1]]['aktif'] -= 10
        result = analyze(summary,data,histories)
        self.assertEqual(result['cumulative']['gap'],0)
        self.assertEqual(result['cumulative']['differing_districts'],4)
        histories[2]['sort_key'][1]=12
        histories[2]['period']='2026-4'
        result = analyze(summary,data,histories)
        self.assertIsNone(result['cumulative'])
        self.assertTrue(any(r['status']=='Ada jeda' for r in result['continuity']))

    def test_changes_need_history_and_do_not_treat_missing_data_as_zero(self):
        data,baseline,summary = fixture_data()
        histories = [history_item(summary,data,p) for p in ('2026-1','2026-2','2026-3','2026-4')]
        name = next(iter(baseline))
        histories[-1]['per_kec'][name]['baru']=500
        result = analyze(summary,data,histories)
        self.assertTrue(any(r['region']==name and r['check']=='Pemilih baru' for r in result['unusual']))
        histories[-1]['per_kec'][name]['presence']['baru_ubah']=False
        result = analyze(summary,data,histories)
        self.assertFalse(any(r['region']==name and r['check']=='Pemilih baru' for r in result['unusual']))
        self.assertFalse(analyze(summary,data,histories[:1])['unusual'])

    def test_tps_comparison_uses_each_periods_own_tps(self):
        data,baseline,summary = fixture_data()
        name=next(iter(baseline))
        old=history_item(summary,data,'2026-2')
        old['per_kec'][name].update(aktif=10000,tps=20)
        old['per_kec'][name]['dis_list'][0]+=2
        old['per_kec'][name]['disabilitas']+=2
        summary['per_kec'][name].update(total_kpu=10000,tps=25)
        current=history_item(summary,data,'2026-3')
        service=next(r for r in analyze(summary,data,[old,current])['services'] if r['region']==name)
        self.assertEqual(service['old_average'],500)
        self.assertEqual(service['average'],400)
        self.assertIn('-100,0',service['explanation'])
        self.assertEqual(service['disabled_change'],-2)
        self.assertIn('Fisik 4 (-2)',service['types'])

    def test_baseline_and_final_revision_changes_are_explained(self):
        data,baseline,summary=fixture_data()
        previous=dict(id='updated',revision=2,summary=copy.deepcopy(summary))
        a=dict(summary=copy.deepcopy(summary))
        b=dict(summary=copy.deepcopy(summary))
        name=next(iter(baseline))
        b['summary']['per_kec'][name]['c3']+=1
        result=analyze(summary,data,previous_final=previous,
            baseline_source=dict(kind='final',final_id='old'),revisions=[a,b])
        self.assertTrue(any(r['region']==name and r['initial_gap']==-5 for r in result['continuity']))
        self.assertTrue(any('diperbarui' in r['detail'] for r in result['continuity']))
        self.assertTrue(any('Awal +1' in text for text in result['revisions']))

    def test_saved_forecasts_precede_results_survive_restart_and_do_not_rewrite_past(self):
        with tempfile.TemporaryDirectory() as folder:
            library=PeriodLibrary(Path(folder)/'library.json')
            snapshots=[]
            for i,period in enumerate(('2026-1','2026-2','2026-3')):
                data,baseline,summary=fixture_data()
                for name,row in summary['per_kec'].items():
                    row['total_kpu'] += i*5
                    row['lk'] += i*5
                    row['c3'] += i*5
                    row['hasil_form_a'] += i*5
                    baseline[name] += i*5
                    data['aktif'][name]['total'] += i*5
                    data['aktif'][name]['lk'] += i*5
                summary.update(tot_kpu=sum(r['total_kpu'] for r in summary['per_kec'].values()),
                               tot_c3=sum(baseline.values()),tot_hasil=sum(r['hasil_form_a'] for r in summary['per_kec'].values()))
                path=Path(folder)/(period+'.mhtml'); path.write_text(period)
                record,_=library.add(path,period,'uji')
                library.primary[period]=record['id']
                library.set_baseline(period,baseline)
                if i==2:
                    before=copy.deepcopy(library.forecasts)
                    with patch.object(library,'save',side_effect=OSError('disk full')):
                        with self.assertRaises(OSError):
                            library.finalize(period,data,baseline,summary)
                    self.assertEqual(library.forecasts,before)
                    self.assertFalse(library.is_final(period))
                snapshots.append(library.finalize(period,data,baseline,summary))
                if i==1:
                    first_forecast=copy.deepcopy(library.forecasts[0])
            self.assertEqual(library.forecasts[0],first_forecast)
            loaded=PeriodLibrary(library.path)
            evaluated=evaluate_forecasts(loaded.forecasts,loaded.finals)
            observed=[r for r in evaluated if r['actual'] is not None]
            self.assertEqual(len(observed),1)
            self.assertEqual(observed[0]['error'],0)
            self.assertEqual(observed[0]['baseline_error'],60)
            loaded.reopen('2026-2','Pembetulan acuan')
            old=loaded.final_snapshot('2026-2')
            old_count=len(loaded.forecasts)
            loaded.finalize('2026-2',old['extracted_data'],old['pemilih_awal_dict'],old['summary'])
            self.assertEqual(len(loaded.forecasts),old_count)
            self.assertEqual(loaded.forecasts[0],first_forecast)


def summary_from_data(data, baseline):
    """Build region-scoped summary metrics directly via pdpb_summary without UI."""
    regions = list(baseline.keys()) or [k for k, _ in core.DEFAULT_KECAMATAN]
    return build_summary(data, baseline, regions)


class HeadlessAnalysisTests(unittest.TestCase):
    def test_advanced_analytical_instruments_and_saran_docx(self):
        with tempfile.TemporaryDirectory() as fx_dir:
            source = get_or_create_sidalih_fixture(fx_dir)
            _, tables = core.parse_sidalih_file(str(source))
            data = core.extract_sidalih_tables(tables)
        baseline = dict(core.DEFAULT_KECAMATAN)
        summary = summary_from_data(data, baseline)
        h1 = history_item(summary, data, '2026-2')
        h2 = history_item(summary, data, '2026-3')
        result = analyze(summary, data, [h1, h2])

        # 1. Demographic Sex-Ratio Screening
        self.assertIn('demographics', result)
        self.assertIsNotNone(result['demographics']['county_sex_ratio'])
        self.assertEqual(len(result['demographics']['per_region']), 12)

        # 2. TPS Capacity Analysis (Pemilu 300 & Pilkada 500 benchmarks; Ratolindo exceeds 500/TPS, Ampana Kota approaches 500/TPS)
        self.assertIn('tps_capacity', result)
        self.assertEqual(result['tps_capacity']['pemilu_threshold'], 300)
        self.assertEqual(result['tps_capacity']['pilkada_threshold'], 500)
        self.assertGreaterEqual(result['tps_capacity']['pemilu_exceeded_count'], result['tps_capacity']['exceeded_count'])
        self.assertEqual(result['tps_capacity']['exceeded_count'], 1)
        self.assertEqual(result['tps_capacity']['approaching_count'], 1)
        ratolindo_tps = next(r for r in result['tps_capacity']['rows'] if r['region'] == 'RATOLINDO')
        self.assertGreater(ratolindo_tps['average'], 500)
        self.assertGreaterEqual(ratolindo_tps['extra_tps'], 1)
        self.assertTrue(ratolindo_tps['pemilu_exceeded'])
        self.assertTrue(ratolindo_tps['pilkada_exceeded'])

        # 3. Zero-Mortality Screening (8 kecamatan >= 3000 voters with 0 recorded deaths)
        self.assertIn('tms_screening', result)
        self.assertEqual(result['tms_screening']['zero_mortality_count'], 8)
        self.assertIn('ULUBONGKA', result['tms_screening']['zero_mortality_regions'])

        # 4. Stratified Sampling Plan & Component Forecast
        self.assertIn('sampling_plan', result)
        self.assertEqual(result['sampling_plan']['total_samples'], 120)
        self.assertEqual(len(result['sampling_plan']['rows']), 12)
        recalc = stratified_sampling_plan(
            summary,
            result.get('priorities', []),
            result.get('tms_screening', {}),
            result.get('tps_capacity', {}),
            total_samples=180,
        )
        self.assertEqual(recalc['total_samples'], 180)
        self.assertIsNotNone(result['component_forecast'])
        self.assertEqual(len(result['component_forecast']), 2)

        # 5. District notes persistence & Saran DOCX generator
        with tempfile.TemporaryDirectory() as folder:
            library = PeriodLibrary(Path(folder) / 'library.json')
            library.set_district_note('2026-3', 'RATOLINDO', 'Uji petik lapangan', 'Cek TPS padat', 'BA-01/2026')
            saved_note = library.get_district_note('2026-3', 'RATOLINDO')
            self.assertEqual(saved_note['status'], 'Uji petik lapangan')
            self.assertEqual(saved_note['ba_ref'], 'BA-01/2026')

            docx_path = Path(folder) / 'Surat_Saran.docx'
            build_saran_perbaikan_docx(
                docx_path,
                summary,
                result,
                'Triwulan III Tahun 2026',
                'Non-Tahapan (Reguler Triwulanan)',
                district_notes=library.district_notes.get('2026-3', {}),
            )
            self.assertTrue(docx_path.is_file())
            self.assertGreater(docx_path.stat().st_size, 5000)

    def test_plenary_readiness_and_change_drivers(self):
        # 1. Clean balanced dataset -> Siap pleno + factual positive driver
        data, baseline, st = fixture_data()
        res = analyze(st, data)
        self.assertEqual(res['readiness']['status'], 'Siap pleno')
        self.assertEqual(res['readiness']['blockers'], [])
        self.assertEqual(res['readiness']['cautions'], [])
        self.assertEqual(len(res['readiness']['checks']), 4)
        self.assertEqual(res['drivers']['direction'], 'up')
        self.assertEqual(res['drivers']['net'], st['tot_baru'] - st['tot_tms'])
        self.assertIn(f"Pemilih naik +{st['tot_baru'] - st['tot_tms']}", res['drivers']['headline'])

        # 2. Discrepancy -> Perlu cek ulang
        st_diff = copy.deepcopy(st)
        first_kec = next(iter(st_diff['per_kec']))
        st_diff['per_kec'][first_kec]['diff'] = 5
        st_diff['tot_diff'] = 5
        res_diff = analyze(st_diff, data)
        self.assertEqual(res_diff['readiness']['status'], 'Perlu cek ulang')
        self.assertTrue(any('berselisih' in b for b in res_diff['readiness']['blockers']))

        # 3. Caution only (zero mortality in >=3000 district) -> Siap dengan catatan
        data_caut = copy.deepcopy(data)
        data_caut['aktif'][first_kec]['total'] = 3500
        data_caut['aktif'][first_kec]['lk'] = 1750
        data_caut['aktif'][first_kec]['pr'] = 1750
        data_caut['aktif'][first_kec]['tps'] = 10
        data_caut['tms'][first_kec] = [0, 0, 0, 20, 0, 0, 0, 0, 20]
        base_caut = dict(baseline)
        base_caut[first_kec] = 3500 - data_caut['baru_ubah'][first_kec]['total_baru'] + 20
        st_caut = summary_from_data(data_caut, base_caut)
        res_caut = analyze(st_caut, data_caut)
        self.assertEqual(res_caut['readiness']['status'], 'Siap dengan catatan')
        self.assertTrue(any('0 kematian' in c for c in res_caut['readiness']['cautions']))


if __name__=='__main__':
    unittest.main()
