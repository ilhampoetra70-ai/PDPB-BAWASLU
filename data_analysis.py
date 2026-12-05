"""Shared, explainable analysis of district aggregates. No GUI or file access."""
from collections import defaultdict
import math
from statistics import median

TMS_NAMES = ('Meninggal', 'Ganda', 'Di bawah umur', 'Pindah domisili', 'WNA', 'TNI', 'Polri', 'TPS tidak sesuai')
DIS_NAMES = ('Fisik', 'Intelektual', 'Mental', 'Sensorik wicara', 'Sensorik rungu', 'Sensorik netra')
TABLE_NAMES = {'aktif': 'Pemilih aktif', 'tms': 'TMS', 'baru_ubah': 'Baru dan ubah data', 'disabilitas': 'Disabilitas'}
CHECK_RECONCILIATION = 'Pencocokan jumlah'


def has_discrepancies(summary):
    return any(row.get('diff', 0) != 0 for row in summary.get('per_kec', {}).values())


def number(value):
    return '—' if value is None else f'{value:,.0f}'.replace(',', '.')


def percent(value):
    return '—' if value is None else f'{value:.2f}%'.replace('.', ',')


def decimal(value, signed=False):
    return '—' if value is None else format(value,'+.1f' if signed else '.1f').replace('.',',')


def share(value, total):
    return value / total * 100 if total > 0 else None


def quarter(item):
    if item.get('period'):
        year, q = map(int, item['period'].split('-'))
        return year * 4 + q - 1
    key = item.get('sort_key', ())
    return key[0] * 4 + (key[1] - 1) // 3 if len(key) >= 2 else None


def quarter_key(index):
    year, q = divmod(index, 4)
    return f'{year}-{q + 1}'


def quarter_name(index):
    if index is None:
        return 'Periode belum ditetapkan'
    year, q = divmod(index, 4)
    return f'TW {q + 1} {year}'


def linear_fit(x_values, y_values):
    count = len(x_values)
    if count < 2:
        return 0.0, float(y_values[0]) if y_values else 0.0, 1.0, 0.0
    mean_x, mean_y = sum(x_values) / count, sum(y_values) / count
    denominator = sum((x - mean_x) ** 2 for x in x_values)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(x_values, y_values)) / denominator if denominator else 0.0
    intercept = mean_y - slope * mean_x
    total = sum((y - mean_y) ** 2 for y in y_values)
    residual = sum((y - slope * x - intercept) ** 2 for x, y in zip(x_values, y_values))
    r_squared = 1 - residual / total if total else 1.0
    error = math.sqrt(residual / max(1, count - 2)) if count > 2 else abs(slope) * 0.2
    return slope, intercept, max(0.0, min(1.0, r_squared)), error


def projection_scenarios(slope, intercept, residual, count):
    values = []
    for step, spread in ((0, max(1., abs(slope) * .4 + residual)),
                         (1, max(2., abs(slope) * .6 + residual * 1.4))):
        center = slope * (count + step) + intercept
        values.extend(max(0, int(round(value))) for value in (center - spread, center, center + spread))
    return tuple(values)


def forecast(history):
    """Same indicative model as the overview; never bridge absent quarters."""
    if len(history) < 2:
        return None
    quarters = [quarter(item) for item in history]
    for item, value in zip(history, quarters):
        key = item.get('sort_key', ())
        if item.get('period') and len(key) >= 2 and value != key[0] * 4 + (key[1] - 1) // 3:
            return None
    if any(q is None for q in quarters) or any(b - a != 1 for a, b in zip(quarters, quarters[1:])):
        return None
    if any(item.get('total_kpu', 0) <= 0 for item in history):
        return None
    if any(not present(row,'aktif') for item in history for row in item.get('per_kec',{}).values()):
        return None
    slope, intercept, _, residual = linear_fit(list(range(len(history))), [item['total_kpu'] for item in history])
    values = projection_scenarios(slope, intercept, residual, len(history))
    return [dict(period=quarter_key(quarters[-1] + h), horizon=h, lower=values[(h-1)*3],
                 estimate=values[(h-1)*3+1], upper=values[(h-1)*3+2]) for h in (1, 2)]


def quality_checks(data, regions, summary=None):
    alerts = list(data.get('_quality', {}).get('issues', []))
    def add(region, check, detail, status='Periksa'):
        alerts.append(dict(status=status, region=region, check=check, detail=detail))
    for key, label in TABLE_NAMES.items():
        rows = data.get(key, {})
        for name in regions:
            if name not in rows:
                add(name, label, 'Baris tidak tersedia atau gagal dibaca. Angka belum dapat dianggap nol.', 'Belum lengkap')
                continue
            row = rows[name]
            fields = {'aktif': ('tps','lk','pr','total'),
                      'baru_ubah': ('baru_lk','baru_pr','ubah_lk','ubah_pr','total_baru','total_ubah')}
            if key in fields and not isinstance(row, dict):
                add(name, label, 'Struktur kolom angka belum dikenali.', 'Belum lengkap')
                continue
            values = [row.get(f) for f in fields[key]] if key in fields and isinstance(row, dict) else row
            expected = 9 if key == 'tms' else 6
            if not isinstance(values, list) or (key not in fields and len(values) < expected):
                add(name, label, 'Kolom angka belum lengkap.', 'Belum lengkap')
                continue
            if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in values):
                add(name, label, 'Ada angka kosong, negatif, atau bukan bilangan bulat.', 'Belum lengkap')
                continue
            if key == 'aktif':
                if row['lk'] + row['pr'] != row['total']:
                    add(name, label, 'Laki-laki + perempuan tidak sama dengan total pemilih aktif.')
                if row['total'] and not row['tps']:
                    add(name, 'Jumlah TPS', 'Ada pemilih aktif, tetapi jumlah TPS nol.')
            elif key == 'baru_ubah':
                for field, prefix in (('total_baru', 'baru'), ('total_ubah', 'ubah')):
                    if row[prefix+'_lk'] + row[prefix+'_pr'] != row[field]:
                        add(name, label, f"Rincian laki-laki dan perempuan untuk {prefix} tidak sama dengan totalnya.")
            elif key == 'tms' and sum(row[:8]) != row[8]:
                add(name, label, f'Jumlah kategori {number(sum(row[:8]))}; total pada berkas {number(row[8])}.')
            elif key == 'disabilitas':
                if len(row) > 6 and sum(row[:6]) != row[6]:
                    add(name, label, 'Jumlah enam ragam tidak sama dengan total pada berkas.')
                active = data.get('aktif', {}).get(name, {}).get('total')
                if active is not None and sum(row[:6]) > active:
                    add(name, label, 'Jumlah disabilitas lebih besar dari jumlah pemilih aktif. Periksa dasar pencatatannya.')
        for name in set(rows) - set(regions):
            add(name, label, 'Nama kecamatan belum dikenali. Periksa nama wilayah.', 'Belum lengkap')
    for key, reported in data.get('_quality', {}).get('reported_totals', {}).items():
        rows = list(data.get(key, {}).values())
        if key in ('aktif', 'baru_ubah'):
            fields_sum = ('tps', 'lk', 'pr', 'total') if key == 'aktif' else (
                'baru_lk', 'baru_pr', 'ubah_lk', 'ubah_pr', 'total_baru', 'total_ubah'
            )
            computed = [
                sum(
                    row.get(field, 0)
                    for row in rows
                    if isinstance(row, dict)
                    and isinstance(row.get(field, 0), int)
                    and not isinstance(row.get(field, 0), bool)
                )
                for field in fields_sum
            ]
        else:
            computed = [
                sum(
                    row[i]
                    for row in rows
                    if isinstance(row, list)
                    and len(row) > i
                    and isinstance(row[i], int)
                    and not isinstance(row[i], bool)
                )
                for i in range(len(reported))
            ]
        if computed != reported:
            add('Kabupaten', TABLE_NAMES[key], 'Jumlah baris kecamatan berbeda dengan baris TOTAL pada berkas.')
    if summary:
        for name, row in summary.get('per_kec', {}).items():
            if row.get('diff'):
                add(name, CHECK_RECONCILIATION, f"Form A {number(row['hasil_form_a'])}; KPU {number(row['total_kpu'])}; selisih {row['diff']:+,}.")
    # One input fault may be found by both the parser and the arithmetic check.
    return list({tuple(item.values()): item for item in alerts}.values())


def present(row, table):
    # Older final archives have no presence metadata; their aggregate fields remain usable.
    return row.get('presence', {}).get(table, True)


def analyze(summary, data, history=(), *, previous_final=None, baseline_source=None, forecasts=(), finals=None, revisions=()):
    regions = summary.get('per_kec', {})
    alerts = quality_checks(data, regions, summary)
    history = sorted((item for item in history if quarter(item) is not None), key=quarter)
    latest = history[-1] if history else None
    prior = history[-2] if len(history) >= 2 and quarter(history[-1]) - quarter(history[-2]) == 1 else None
    issues = defaultdict(list)
    for item in alerts:
        issues[item['region']].append(item)
    gross = summary.get('tot_baru', 0) + summary.get('tot_tms', 0)
    county_rate = share(gross, summary.get('tot_kpu', 0))
    volume_names = {name for name, row in sorted(regions.items(), key=lambda kv: kv[1]['total_baru']+kv[1]['tms_sum'], reverse=True)[:3]
                    if row['total_baru']+row['tms_sum'] > 0}
    unusual = []
    # Explicit screening rule, not a probability of wrongdoing.
    for name in regions:
        observations = [item.get('per_kec', {}).get(name, {}) for item in history]
        if len(history) >= 2 and prior:
            pair = observations[-2:]
            if all(all(field in r for field in ('baru','tms','ubah')) and all(present(r, table) for table in ('baru_ubah','tms')) and
                   r.get('baru', 0) + r.get('tms', 0) + r.get('ubah', 0) == 0 for r in pair):
                unusual.append(dict(region=name, check='Dua triwulan tanpa pembaruan',
                    detail='Tidak ada Baru, TMS, atau Ubah tercatat pada dua triwulan berurutan. Pastikan cakupan berkas.', kind='repeat'))
        if len(history) < 4 or any(quarter(b)-quarter(a) != 1 for a,b in zip(history[-4:],history[-3:])):
            continue
        for field, label, table in (('baru','Pemilih baru','baru_ubah'),('tms','TMS','tms'),
                                     ('ubah','Perbaikan data','baru_ubah'),('disabilitas','Disabilitas','disabilitas')):
            window = observations[-4:]
            if any(not present(row, table) or field not in row for row in window):
                continue
            values = [row[field] for row in window[:-1]]
            typical = median(values)
            spread = median(abs(value-typical) for value in values)
            limit = max(10, typical*.5, spread*3)
            if abs(window[-1][field]-typical) >= limit:
                unusual.append(dict(region=name, check=label,
                    detail=f"Tercatat {number(window[-1][field])}; nilai tengah tiga triwulan sebelumnya {number(typical)}. Periksa perubahan pencatatan.", kind='jump'))
    unusual_names = {item['region'] for item in unusual}
    priorities, reasons, services = [], [], []
    for name, row in regions.items():
        complete = all(name in data.get(table, {}) for table in TABLE_NAMES)
        mutations = row['total_baru'] + row['tms_sum'] if complete else None
        rate = share(mutations, row['total_kpu']) if mutations is not None else None
        why, actions = [], []
        if issues[name]:
            order, status = 0, 'Periksa angka'
            why += [item['check'] + ': ' + item['detail'] for item in issues[name]]
        elif name in unusual_names:
            order, status = 1, 'Periksa perubahan'
            why += [item['detail'] for item in unusual if item['region'] == name]
        elif mutations and (name in volume_names or (county_rate is not None and rate is not None and rate >= county_rate*1.2)):
            order, status = 2, 'Periksa dokumen'
            why.append(f'{number(mutations)} penambahan/pencoretan; {percent(rate)} dari pemilih kecamatan; {percent(share(mutations,gross))} dari perubahan kabupaten.')
        else:
            order, status = 3, 'Pemantauan rutin'
            why.append('Tidak ada penambahan/pencoretan tercatat.' if not mutations else f'{number(mutations)} penambahan dan pencoretan tercatat.')
        categories = row.get('tms_list', [])[:8]
        top_value = max(categories, default=0)
        dominant = [TMS_NAMES[i] for i,v in enumerate(categories) if v == top_value and v > 0]
        if name in data.get('tms', {}):
            reason = ', '.join(dominant) if dominant else 'Tidak ada TMS tercatat'
            evidence = ' '.join(dict.fromkeys('Periksa bukti perpindahan.' if cause=='Pindah domisili' else
                        'Periksa bukti kematian.' if cause=='Meninggal' else 'Periksa dasar penetapan TMS.' for cause in dominant)) if dominant else 'Pastikan cakupan data TMS.'
            if dominant:
                actions.append(evidence)
            reasons.append(dict(region=name, cause=reason, count=top_value, share=share(top_value,row['tms_sum']),
                                total=row['tms_sum'], action=evidence))
        else:
            reasons.append(dict(region=name, cause='Data TMS belum lengkap', count=None, share=None, total=None,
                                action='Lengkapi baris TMS sebelum menarik kesimpulan.'))
        if row['total_baru']:
            actions.append('Periksa sebagian dokumen pemilih baru.')
        if row['total_ubah']:
            actions.append('Periksa dasar perbaikan elemen data.')
        if issues[name]:
            actions.insert(0, 'Cocokkan kembali angka dengan berkas sumber.')
        priorities.append(dict(region=name, status=status, order=order, gross=mutations, rate=rate,
            contribution=share(mutations,gross) if mutations is not None else None,
            why=' '.join(why), action=' '.join(actions) or 'Lanjutkan pemantauan dan simpan bukti pembaruan.'))
        old = prior.get('per_kec', {}).get(name, {}) if prior else {}
        old_tps = old.get('tps') if present(old,'aktif') else None
        new_tps = row.get('tps') if name in data.get('aktif',{}) else None
        old_average = old.get('aktif',0)/old_tps if old_tps and present(old,'aktif') else None
        new_average = row['total_kpu']/new_tps if new_tps and name in data.get('aktif',{}) else None
        explanation = 'Perbandingan memerlukan triwulan sebelumnya yang berurutan.'
        if old_average is not None and new_average is not None:
            voter_part = (row['total_kpu']-old['aktif'])/old_tps
            tps_part = new_average-row['total_kpu']/old_tps
            explanation = (f'Rata-rata berubah {decimal(new_average-old_average,True)}/TPS. Bagian perubahan jumlah pemilih {decimal(voter_part,True)}; '
                           f'bagian perubahan jumlah TPS {decimal(tps_part,True)}.')
        disabled = sum(row.get('dis_list',[])[:6]) if name in data.get('disabilitas',{}) else None
        old_dis = old.get('disabilitas') if present(old,'disabilitas') else None
        old_types = old.get('dis_list',[])[:6] if present(old,'disabilitas') else []
        types = []
        for i,value in enumerate(row.get('dis_list',[])[:6]):
            change = value-old_types[i] if len(old_types)==6 else None
            if value or change:
                types.append(f'{DIS_NAMES[i]} {number(value)}'+(f' ({change:+d})' if change else ''))
        services.append(dict(region=name, tps=new_tps, old_tps=old_tps, average=new_average, old_average=old_average,
            disabled=disabled, disabled_change=disabled-old_dis if disabled is not None and old_dis is not None else None,
            types='; '.join(types) or ('Nol tercatat; pastikan cakupan pendataan.' if disabled == 0 else 'Belum lengkap'),
            explanation=explanation))
    priorities.sort(key=lambda row: (row['order'], -(row['gross'] or 0), row['region']))
    continuity = []
    for before, after in zip(history,history[1:]):
        label = quarter_name(quarter(before)) + ' → ' + quarter_name(quarter(after))
        if quarter(after)-quarter(before) != 1:
            continuity.append(dict(period=label, region='Kabupaten', status='Ada jeda', gap=None, initial_gap=None,
                                   detail='Triwulan di antaranya belum tersedia; aliran perubahan tidak dijumlahkan.'))
            continue
        for name in regions:
            old, new = before.get('per_kec',{}).get(name,{}), after.get('per_kec',{}).get(name,{})
            valid = old and new and present(old,'aktif') and all(present(new,t) for t in ('aktif','tms','baru_ubah'))
            if not valid:
                continuity.append(dict(period=label,region=name,status='Belum lengkap',gap=None,initial_gap=None,
                                       detail='Rincian pemilih awal/akhir atau penambahan/pencoretan belum lengkap.'))
                continue
            gap = new['aktif']-(old['aktif']+new['baru']-new['tms'])
            initial_gap = new['awal']-old['aktif'] if 'awal' in new else None
            detail = (f"{number(old['aktif'])} + {number(new['baru'])} − {number(new['tms'])} dibandingkan akhir {number(new['aktif'])}.")
            if initial_gap:
                detail += f' Pemilih awal tersimpan berbeda {initial_gap:+,} dari akhir triwulan sebelumnya.'
            continuity.append(dict(period=label,region=name,status='Sesuai' if gap == 0 and not initial_gap else 'Periksa',
                                   gap=gap,initial_gap=initial_gap,detail=detail))
    all_valid = len(history) > 1 and continuity and all(item['gap'] is not None for item in continuity)
    cumulative = None
    if all_valid:
        cumulative = dict(new=sum(item.get('tot_baru',0) for item in history[1:]),
                          tms=sum(item.get('tot_tms',0) for item in history[1:]),
                          change=history[-1]['total_kpu']-history[0]['total_kpu'], gap=sum(row['gap'] for row in continuity),
                          differing_districts=sum(row['gap'] != 0 for row in continuity))
    if previous_final:
        for name,row in regions.items():
            previous = previous_final['summary']['per_kec'].get(name)
            if previous and row['c3'] != previous['total_kpu']:
                continuity.append(dict(period='Acuan final sebelumnya',region=name,status='Periksa',gap=None,
                    initial_gap=row['c3']-previous['total_kpu'],detail='Pemilih awal tersimpan berbeda dari final sebelumnya. Pastikan dasar perubahan dicatat.'))
    if baseline_source and baseline_source.get('kind') == 'final' and previous_final and baseline_source.get('final_id') != previous_final['id']:
        continuity.append(dict(period='Acuan final sebelumnya',region='Kabupaten',status='Periksa',gap=None,initial_gap=None,
            detail='Final acuan telah diperbarui. Tinjau versi pemilih awal; angka tersimpan tidak diganti otomatis.'))
    revision_rows = []
    if len(revisions) >= 2:
        prev_map = revisions[-2].get('summary', {}).get('per_kec', {})
        curr_map = revisions[-1].get('summary', {}).get('per_kec', {})
        for name in regions:
            a, b = prev_map.get(name), curr_map.get(name)
            if not a or not b:
                if a != b:
                    revision_rows.append(f'{name}: cakupan wilayah berubah antar revisi')
                continue
            changes = [f'{label} {b[field]-a[field]:+,}' for field,label in
                       (('c3','Awal'),('total_kpu','Akhir'),('total_baru','Baru'),('tms_sum','TMS'),('total_ubah','Ubah')) if b[field]!=a[field]]
            if changes:
                revision_rows.append(f'{name}: ' + '; '.join(changes))
    evaluations = evaluate_forecasts(forecasts, finals or {})
    top_volume = sorted((r for r in priorities if r['gross']),key=lambda r:r['gross'],reverse=True)[:3]
    demographics = demographic_screening(summary, data, history)
    tps_capacity = tps_capacity_analysis(summary, data)
    tms_screening = tms_anomaly_screening(summary, data)
    sampling_plan = stratified_sampling_plan(summary, priorities, tms_screening, tps_capacity)
    comp_forecast = component_forecast(history)
    readiness = plenary_readiness(summary, alerts, continuity, tms_screening, tps_capacity)
    drivers = change_drivers(summary, data)
    return dict(quality=alerts, priorities=priorities,reasons=reasons,services=services,continuity=continuity,
                cumulative=cumulative,unusual=unusual,revisions=revision_rows,forecast_evaluation=evaluations,
                history_count=len(history),gross=gross,
                presence={name:{key:name in data.get(key,{}) for key in TABLE_NAMES} for name in regions},
                top_volume_share=share(sum(r['gross'] for r in top_volume),gross),
                top_volume_names=[r['region'] for r in top_volume],
                demographics=demographics, tps_capacity=tps_capacity,
                tms_screening=tms_screening, sampling_plan=sampling_plan,
                component_forecast=comp_forecast,
                readiness=readiness, drivers=drivers)


def demographic_screening(summary, data, history=()):
    """Explainable sex-ratio (L/P * 100) and gender shift screening per district."""
    regions = summary.get('per_kec', {})
    tot_lk, tot_pr = summary.get('tot_lk', 0), summary.get('tot_pr', 0)
    tot_kpu = summary.get('tot_kpu', 0)
    county_sr = (tot_lk / tot_pr * 100.0) if tot_pr > 0 else None
    county_female = (tot_pr / tot_kpu * 100.0) if tot_kpu > 0 else None
    prior = (history[-2] if len(history) >= 2 and quarter(history[-1]) is not None
             and quarter(history[-2]) is not None and quarter(history[-1]) - quarter(history[-2]) == 1 else None)
    per_region, alerts = [], []
    for name, row in regions.items():
        if name not in data.get('aktif', {}):
            per_region.append(dict(region=name, lk=None, pr=None, sex_ratio=None,
                                   female_share=None, shift=None, status='Belum lengkap',
                                   note='Rincian pemilih aktif belum lengkap.'))
            continue
        lk, pr, total = row.get('lk', 0), row.get('pr', 0), row.get('total_kpu', 0)
        sr = (lk / pr * 100.0) if pr > 0 else None
        f_share = (pr / total * 100.0) if total > 0 else None
        shift = None
        if prior:
            p_row = prior.get('per_kec', {}).get(name, {})
            if present(p_row, 'aktif') and p_row.get('pr', 0) > 0 and sr is not None:
                prev_sr = p_row.get('lk', 0) / p_row['pr'] * 100.0
                shift = sr - prev_sr
        flags = []
        if sr is not None and (sr < 88.0 or sr > 118.0):
            flags.append(f'Rasio jenis kelamin {decimal(sr)} di luar rentang umum (88–118).')
        elif sr is not None and county_sr is not None and abs(sr - county_sr) >= 8.5:
            flags.append(f'Rasio jenis kelamin {decimal(sr)} berbeda {decimal(sr - county_sr, True)} poin dari rata-rata kabupaten ({decimal(county_sr)}).')
        if shift is not None and abs(shift) >= 2.0:
            flags.append(f'Bergeser {decimal(shift, True)} poin dibanding triwulan sebelumnya.')
        status = 'Tinjau demografi' if flags else 'Wajar'
        note = ' '.join(flags) if flags else 'Proporsi laki-laki dan perempuan berada pada rentang wajar.'
        item = dict(region=name, lk=lk, pr=pr, sex_ratio=sr, female_share=f_share,
                    shift=shift, status=status, note=note)
        per_region.append(item)
        if flags:
            alerts.append(item)
    return dict(county_sex_ratio=county_sr, county_female_share=county_female,
                per_region=per_region, alerts=alerts)


def tps_capacity_analysis(summary, data, *, threshold=500, warning_threshold=450, target_load=450):
    """Regulatory TPS load threshold screening (Pemilu 300, Pilkada 500) and indicative restructuring needs."""
    regions = summary.get('per_kec', {})
    rows = []
    exceeded, approaching, total_extra = 0, 0, 0
    pemilu_exceeded_count, pemilu_total_extra = 0, 0
    pilkada_exceeded_count, pilkada_total_extra = 0, 0
    pemilu_threshold, pilkada_threshold = 300, threshold
    for name, row in regions.items():
        if name not in data.get('aktif', {}) or not row.get('tps'):
            rows.append(dict(region=name, tps=None, active=None, average=None,
                             status='Belum lengkap', extra_tps=0, recommended_tps=None,
                             pemilu_exceeded=None, pemilu_extra_tps=0,
                             pilkada_exceeded=None, pilkada_extra_tps=0,
                             note='Data pemilih aktif atau TPS belum lengkap.'))
            continue
        tps, active = row['tps'], row['total_kpu']
        avg = active / tps if tps > 0 else 0.0
        rec_tps = math.ceil(active / target_load) if active > 0 else tps
        p_over = avg > pemilu_threshold
        p_extra = max(0, math.ceil(active / pemilu_threshold) - tps) if p_over else 0
        if p_over:
            pemilu_exceeded_count += 1
            pemilu_total_extra += p_extra
        k_over = avg > pilkada_threshold
        k_extra = max(0, math.ceil(active / pilkada_threshold) - tps) if k_over else 0
        if k_over:
            pilkada_exceeded_count += 1
            pilkada_total_extra += k_extra
        if avg > threshold:
            status = 'Melampaui acuan (>500)'
            extra = max(1, rec_tps - tps)
            exceeded += 1
            total_extra += extra
            note = f'Rata-rata {decimal(avg)}/TPS melampaui acuan {threshold}. Indikasi penataan +{extra} TPS (menuju ~{rec_tps} TPS).'
        elif avg >= warning_threshold:
            status = 'Mendekati acuan (450–500)'
            extra = max(0, rec_tps - tps)
            approaching += 1
            total_extra += extra
            note = f'Rata-rata {decimal(avg)}/TPS mendekati acuan {threshold}. Pantau TPS padat di kelurahan/desa.'
        else:
            status = 'Terkendali (<450)'
            extra = 0
            note = f'Rata-rata {decimal(avg)}/TPS di bawah acuan {warning_threshold}.'
        rows.append(dict(region=name, tps=tps, active=active, average=avg,
                         status=status, extra_tps=extra, recommended_tps=rec_tps,
                         pemilu_exceeded=p_over, pemilu_extra_tps=p_extra,
                         pilkada_exceeded=k_over, pilkada_extra_tps=k_extra,
                         note=note))
    return dict(threshold=threshold, warning_threshold=warning_threshold,
                exceeded_count=exceeded, approaching_count=approaching,
                total_extra_tps=total_extra,
                pemilu_threshold=pemilu_threshold, pemilu_exceeded_count=pemilu_exceeded_count,
                pemilu_total_extra_tps=pemilu_total_extra,
                pilkada_threshold=pilkada_threshold, pilkada_exceeded_count=pilkada_exceeded_count,
                pilkada_total_extra_tps=pilkada_total_extra,
                rows=rows)


def tms_anomaly_screening(summary, data):
    """Demographic zero-mortality screening and sensitive TMS category concentration."""
    regions = summary.get('per_kec', {})
    cdr_quarterly = 6.5 / 4.0 / 1000.0
    zero_mortality, sensitive_flags, rows = [], [], []
    for name, row in regions.items():
        if name not in data.get('tms', {}):
            rows.append(dict(region=name, deaths=None, expected_deaths=None, hhi=None,
                             sensitive_count=None, status='Belum lengkap',
                             note='Baris TMS belum lengkap.'))
            continue
        cats = row.get('tms_list', [0] * 9)[:8]
        total_tms = row.get('tms_sum', sum(cats))
        active = row.get('total_kpu', 0)
        deaths = cats[0] if cats else 0
        expected_deaths = max(1, int(round(active * cdr_quarterly))) if active > 0 else 0
        # Indices: 0=Meninggal, 1=Ganda, 2=Di bawah umur, 3=Pindah, 4=WNA, 5=TNI, 6=Polri, 7=TPS tidak sesuai
        sensitive_indices = (1, 2, 4, 5, 6, 7)
        sensitive_pairs = [(TMS_NAMES[i], cats[i]) for i in sensitive_indices if i < len(cats) and cats[i] > 0]
        sensitive_count = sum(v for _, v in sensitive_pairs)
        hhi = sum((c / total_tms) ** 2 for c in cats if c > 0) if total_tms > 0 else 0.0
        notes = []
        is_zero_death = (deaths == 0 and active >= 3000)
        if is_zero_death:
            notes.append(f'0 kematian tercatat dari {number(active)} pemilih (referensi demografis ~{expected_deaths}/TW); prioritaskan sinkronisasi data kematian Dukcapil/desa.')
        elif deaths == 0 and active > 0:
            notes.append(f'0 kematian tercatat dari {number(active)} pemilih; pastikan pelaporan kematian desa/kelurahan berjalan.')
        if sensitive_pairs:
            detail_sens = ', '.join(f'{lbl} ({number(cnt)})' for lbl, cnt in sensitive_pairs)
            notes.append(f'Terdapat kategori khusus: {detail_sens}; verifikasi dokumen autentik by-name by-address.')
        status = 'Periksa kematian nol' if is_zero_death else ('Verifikasi kategori khusus' if sensitive_pairs else 'Rutin')
        item = dict(region=name, deaths=deaths, expected_deaths=expected_deaths,
                    total_tms=total_tms, hhi=round(hhi, 3),
                    sensitive_count=sensitive_count, sensitive_items=sensitive_pairs,
                    zero_mortality_flag=is_zero_death, status=status,
                    note=' '.join(notes) or 'Distribusi TMS didominasi perpindahan/kematian reguler.')
        rows.append(item)
        if is_zero_death:
            zero_mortality.append(item)
        if sensitive_pairs:
            sensitive_flags.append(item)
    return dict(zero_mortality_count=len(zero_mortality),
                zero_mortality_regions=[r['region'] for r in zero_mortality],
                sensitive_flag_count=len(sensitive_flags),
                rows=rows)


def stratified_sampling_plan(summary, priorities, tms_screening=None, tps_capacity=None, *, total_samples=120):
    """Stratified audit sampling calculator weighted by inspection priority, mutation volume, and risk flags."""
    regions = summary.get('per_kec', {})
    if not regions or not priorities:
        return dict(total_samples=0, rows=[])
    total_samples = max(1, int(total_samples))
    zero_set = set((tms_screening or {}).get('zero_mortality_regions', []))
    tps_high = {r['region'] for r in (tps_capacity or {}).get('rows', []) if (r.get('average') or 0) > 500}
    order_weights = {0: 1.60, 1: 1.35, 2: 1.20, 3: 1.00}
    raw_weights = []
    for p in priorities:
        name = p['region']
        row = regions.get(name, {})
        baru = row.get('total_baru', 0)
        tms = row.get('tms_sum', 0)
        ubah = row.get('total_ubah', 0)
        activity = max(10.0, baru + tms + ubah * 0.5)
        mult = order_weights.get(p['order'], 1.0)
        if name in zero_set:
            mult += 0.15
        if name in tps_high:
            mult += 0.15
        raw_weights.append((p, row, activity * mult, mult))
    total_weight = sum(w for _, _, w, _ in raw_weights) or 1.0
    min_per_region = min(4, total_samples // max(1, len(raw_weights)))
    remaining = max(0, total_samples - min_per_region * len(raw_weights))
    allocations = []
    fractions = []
    for idx, (p, row, w, mult) in enumerate(raw_weights):
        exact = remaining * (w / total_weight)
        base = min_per_region + int(math.floor(exact))
        allocations.append(base)
        fractions.append((exact - math.floor(exact), idx))
    shortfall = total_samples - sum(allocations)
    for _, idx in sorted(fractions, reverse=True)[:max(0, shortfall)]:
        allocations[idx] += 1
    plan_rows = []
    for alloc, (p, row, w, mult) in zip(allocations, raw_weights):
        name = p['region']
        baru, tms, ubah = row.get('total_baru', 0), row.get('tms_sum', 0), row.get('total_ubah', 0)
        pool = baru + tms + ubah
        if pool > 0:
            counts_cat = [baru, tms, ubah]
            exact_cat = [alloc * (c / pool) for c in counts_cat]
            alloc_cat = [int(math.floor(x)) for x in exact_cat]
            rem_cat = alloc - sum(alloc_cat)
            if rem_cat > 0:
                positive_idx = sorted(
                    (i for i, c in enumerate(counts_cat) if c > 0),
                    key=lambda i: (exact_cat[i] - alloc_cat[i], counts_cat[i]),
                    reverse=True,
                )
                for pos in range(rem_cat):
                    alloc_cat[positive_idx[pos % len(positive_idx)]] += 1
            s_baru, s_tms, s_ubah = alloc_cat
        else:
            s_baru = alloc // 3
            s_tms = alloc // 3
            s_ubah = alloc - s_baru - s_tms
        focus_parts = []
        if p['order'] == 0:
            focus_parts.append('Audit selisih BA vs Sidalih')
        if name in zero_set:
            focus_parts.append('Telusuri warga meninggal belum tercatat (0 kematian)')
        if tms > 0:
            focus_parts.append('Uji petik SK pindah/akta kematian')
        if baru > 0:
            focus_parts.append('Verifikasi KTP-el/KK pemilih baru')
        if name in tps_high:
            focus_parts.append('Cek sebaran TPS padat (>500)')
        plan_rows.append(dict(
            region=name, status=p['status'], order=p['order'],
            weight_share=round(w / total_weight * 100.0, 1),
            total_sample=alloc, sample_baru=s_baru, sample_tms=s_tms, sample_ubah=s_ubah,
            focus='; '.join(focus_parts) or 'Uji petik berkala pemutakhiran data'
        ))
    return dict(
        total_samples=sum(r['total_sample'] for r in plan_rows),
        tot_sample_baru=sum(r['sample_baru'] for r in plan_rows),
        tot_sample_tms=sum(r['sample_tms'] for r in plan_rows),
        tot_sample_ubah=sum(r['sample_ubah'] for r in plan_rows),
        rows=plan_rows
    )


def component_forecast(history):
    """Damped component-flow projection (Baru vs TMS flows) to complement total OLS forecast."""
    if len(history) < 2:
        return None
    quarters = [quarter(item) for item in history]
    for item, value in zip(history, quarters):
        key = item.get('sort_key', ())
        if item.get('period') and len(key) >= 2 and value != key[0] * 4 + (key[1] - 1) // 3:
            return None
    if any(q is None for q in quarters) or any(b - a != 1 for a, b in zip(quarters, quarters[1:])):
        return None
    if any(item.get('total_kpu', 0) <= 0 for item in history):
        return None
    recent = history[-4:]
    if any(
        not present(row, 'baru_ubah') or not present(row, 'tms')
        for item in recent
        for row in item.get('per_kec', {}).values()
    ):
        return None
    baru_vals = [item.get('tot_baru', 0) for item in recent]
    tms_vals = [item.get('tot_tms', 0) for item in recent]
    typ_baru = int(round(median(baru_vals)))
    typ_tms = int(round(median(tms_vals)))
    net_flow = typ_baru - typ_tms
    last_active = history[-1]['total_kpu']
    spread = max(10, int(round((abs(typ_baru) + abs(typ_tms)) * 0.25)))
    results = []
    for h in (1, 2):
        damped_net = int(round(net_flow * (0.9 ** (h - 1)) * h))
        est = max(0, last_active + damped_net)
        results.append(dict(
            period=quarter_key(quarters[-1] + h), horizon=h,
            typical_baru=typ_baru, typical_tms=typ_tms, net_flow_per_quarter=net_flow,
            lower=max(0, est - spread * h), estimate=est, upper=est + spread * h
        ))
    return results


def evaluate_forecasts(records, finals):
    selected = {}
    for record in records:
        for estimate in record['estimates']:
            key = (record['origin_period'], estimate['horizon'])
            selected[key] = (record, estimate)
    result = []
    for record, estimate in selected.values():
        final = finals.get(estimate['period'])
        if isinstance(final, list):
            final = final[-1] if final else None
        actual = final['summary']['tot_kpu'] if final else None
        error = estimate['estimate']-actual if actual is not None else None
        abs_err = abs(error) if error is not None else None
        mape = (abs_err / actual * 100.0) if (abs_err is not None and actual and actual > 0) else None
        last_actual = record.get('last_actual')
        result.append(dict(origin=record['origin_period'],origin_revision=record.get('origin_revision',1),
            period=estimate['period'],horizon=estimate['horizon'],estimate=estimate['estimate'],
            actual=actual,error=error,absolute_error=abs_err,
            baseline_error=abs(last_actual - actual) if (actual is not None and last_actual is not None) else None,
            mape=mape, accuracy_pct=max(0.0, 100.0 - mape) if mape is not None else None,
            actual_revision=final['revision'] if final else None))
    return result


def sections(result):
    """One representation feeds the native tables, clipboard, and print layouts."""
    def section(title, headers, rows, notes):
        return dict(title=title, headers=headers, rows=rows, notes=notes)
    priorities = section('Prioritas pemeriksaan', ['Kecamatan','Pemeriksaan','Baru + TMS','Alasan','Langkah'],
        [[r['region'],r['status'],number(r['gross']),r['why'],r['action']] for r in result['priorities']],
        ['Urutan mempertimbangkan ketidaksesuaian angka, perubahan tidak biasa, jumlah penambahan/pencoretan, dan persentasenya. Ini arahan pemeriksaan, bukan penetapan pelanggaran.',
         ('Tiga kecamatan dengan penambahan/pencoretan terbanyak: '+', '.join(result['top_volume_names'])+
          '; mencakup '+percent(result['top_volume_share'])+' dari perubahan kabupaten.') if result['top_volume_names'] else 'Tidak ada penambahan/pencoretan yang dapat diperingkat.'])
    cause_notes = ['Jika beberapa alasan memiliki jumlah tertinggi yang sama, semuanya ditampilkan. Rekap tidak mengidentifikasi orang atau membuktikan keabsahan pencoretan.']
    tms_scr = result.get('tms_screening') or {}
    if tms_scr.get('zero_mortality_regions'):
        cause_notes.append('Kecamatan berpenduduk ≥3.000 pemilih dengan 0 kematian tercatat: ' +
                           ', '.join(tms_scr['zero_mortality_regions']) + '. Prioritaskan sinkronisasi data kematian Dukcapil/desa.')
    causes = section('Penyebab TMS tiap kecamatan', ['Kecamatan','Alasan terbanyak','Jumlah','% dari TMS','Pemeriksaan'],
        [[r['region'],r['cause'],number(r['count']),percent(r['share']),r['action']] for r in result['reasons']],
        cause_notes)
    notes = ['Perbandingan menghitung akhir sebelumnya + Baru periode berikutnya − TMS periode berikutnya. Perbaikan elemen data dihitung terpisah dari perubahan jumlah.']
    if result['cumulative']:
        c = result['cumulative']
        notes.append(f"Selama rentang setelah periode awal: {number(c['new'])} penambahan; {number(c['tms'])} pencoretan; perubahan jumlah {c['change']:+,}; selisih bersih {c['gap']:+,}. Ada {c['differing_districts']} pasangan kecamatan/periode dengan selisih, termasuk yang saling menutup.")
    if result['revisions']:
        notes += ['Perubahan dua versi final terakhir:'] + result['revisions']
    continuity = section('Kesinambungan antartriwulan', ['Rentang','Kecamatan','Hasil','Selisih','Penjelasan'],
        [[r['period'],r['region'],r['status'],number(r['gap']),r['detail']] for r in result['continuity']], notes)
    unusual = section('Perubahan yang perlu ditinjau', ['Kecamatan','Penanda','Penjelasan'],
        [[r['region'],r['check'],r['detail']] for r in result['unusual']],
        ['Lonjakan dibandingkan nilai tengah tiga triwulan sebelumnya yang berurutan. Batas penanda: paling sedikit 10 dan 50% dari nilai tengah, serta memperhitungkan variasi tiga triwulan itu. Ini aturan penyaringan untuk pemeriksaan.',
         'Dua triwulan tanpa Baru/TMS/Ubah juga ditandai untuk memastikan cakupan berkas. Data yang belum lengkap tidak dianggap nol.',
         f"Riwayat tersedia: {result['history_count']} triwulan. Penanda lonjakan memerlukan sedikitnya empat triwulan berurutan."])
    service_notes = ['Rata-rata kecamatan tidak menunjukkan jumlah pada masing-masing TPS. Perubahan pencatatan disabilitas perlu dikonfirmasi sebelum disimpulkan sebagai perubahan kebutuhan warga. Pemisahan perubahan rata-rata memakai jumlah TPS awal sebagai pembanding pertama.']
    tps_cap = result.get('tps_capacity') or {}
    if tps_cap.get('exceeded_count'):
        exceeded_names = [r['region'] for r in tps_cap.get('rows', []) if (r.get('average') or 0) > 500]
        service_notes.append(f"Kecamatan dengan rata-rata >500 pemilih/TPS: {', '.join(exceeded_names)} (indikasi kebutuhan penataan +{tps_cap.get('total_extra_tps', 0)} TPS).")
    services = section('Perubahan kebutuhan layanan', ['Kecamatan','TPS awal → kini','Rata-rata awal → kini','Disabilitas','Ragam dan perubahan'],
        [[r['region'],number(r['old_tps'])+' → '+number(r['tps']),
          decimal(r['old_average'])+' → '+decimal(r['average']),
          number(r['disabled'])+(' ('+f"{r['disabled_change']:+,}"+')' if r['disabled_change'] is not None else ''),
          r['types']+'. '+r['explanation']] for r in result['services']],
        service_notes)
    forecast_rows = result['forecast_evaluation']
    evaluation_notes = ['Perkiraan disimpan saat penetapan final dan dibandingkan dengan final periode tujuan. Perkiraan lama tetap tersimpan. Rentang bawah/atas adalah skenario aturan aplikasi, bukan interval kepercayaan.']
    for horizon in (1,2):
        observed = [r for r in forecast_rows if r['horizon']==horizon and r['actual'] is not None]
        if observed:
            avg_mape = sum(r.get('mape', 0) or 0 for r in observed) / len(observed)
            base_errs = [r['baseline_error'] for r in observed if r.get('baseline_error') is not None]
            base_txt = decimal(sum(base_errs)/len(base_errs)) if base_errs else '—'
            evaluation_notes.append(f"Jarak {horizon} triwulan: {len(observed)} hasil; rata-rata selisih mutlak {decimal(sum(r['absolute_error'] for r in observed)/len(observed))} pemilih (MAPE {percent(avg_mape)}). Pembanding jumlah tetap: {base_txt} pemilih.")
    accuracy = section('Ketepatan perkiraan tersimpan', ['Dibuat dari','Tujuan','Perkiraan','Hasil final','Selisih'],
        [[quarter_name(quarter({'period':r['origin']}))+f" v{r['origin_revision']}",quarter_name(quarter({'period':r['period']}))+f" (+{r['horizon']} TW)",number(r['estimate']),
          number(r['actual'])+(f" v{r['actual_revision']}" if r['actual'] is not None else ' / menunggu final'),number(r['error'])] for r in forecast_rows],
        evaluation_notes+(['Belum ada perkiraan tersimpan. Penetapan final dengan sedikitnya dua triwulan final berurutan akan menyimpan perkiraan untuk periode mendatang.'] if not forecast_rows else []))
    return [priorities,causes,continuity,unusual,services,accuracy]


def as_text(result):
    checks = result['quality']
    chunks = ['PEMERIKSAAN DATA\n' + ('\n'.join(' | '.join(r[k] for k in ('status','region','check','detail')) for r in checks)
              if checks else 'Tidak ditemukan ketidaksesuaian pada pemeriksaan dasar yang tersedia.')]
    for part in sections(result):
        lines = [part['title'].upper()]
        lines += [' | '.join(map(str,row)) for row in part['rows']]
        if not part['rows']:
            lines.append('Belum ada hasil untuk bagian ini.')
        lines += part['notes']
        chunks.append('\n'.join(lines))
    return '\n\n'.join(chunks)


def plenary_readiness(summary, quality, continuity, tms_screening, tps_capacity):
    """Classify readiness into three transparent states with explicit reasons (no arbitrary weights)."""
    regions = summary.get('per_kec', {})
    incomplete = [r for r in (quality or []) if r.get('status') == 'Belum lengkap']
    diffs = [(name, row.get('diff', 0)) for name, row in regions.items() if row.get('diff', 0) != 0]
    cont_blockers = [r for r in (continuity or []) if r.get('status') == 'Periksa']
    cont_incomplete = [r for r in (continuity or []) if r.get('status') == 'Belum lengkap']
    other_quality = [r for r in (quality or []) if r.get('status') != 'Belum lengkap' and r.get('check') != CHECK_RECONCILIATION]
    zero_mort = (tms_screening or {}).get('zero_mortality_count', 0)
    tps_over = (tps_capacity or {}).get('exceeded_count', 0)

    blockers, cautions = [], []
    if incomplete:
        blockers.append(f'{len(incomplete)} catatan data kecamatan belum lengkap pada berkas sumber.')
    if diffs:
        sample = ', '.join(f'{n.title()} ({v:+,})' for n, v in diffs[:3])
        more = f' dan {len(diffs) - 3} lainnya' if len(diffs) > 3 else ''
        blockers.append(f'{len(diffs)} kecamatan berselisih antara Form A dan Sidalih: {sample}{more}.')
    if cont_blockers:
        blockers.append(f'{len(cont_blockers)} baris kesinambungan antartriwulan berstatus Periksa.')

    tms_tps_cautions = []
    if zero_mort:
        tms_tps_cautions.append(f'{zero_mort} kecamatan berpenduduk >=3.000 tercatat 0 kematian TMS (perlu uji petik).')
    if tps_over:
        tms_tps_cautions.append(f'{tps_over} kecamatan memiliki rata-rata >500 pemilih per TPS.')
    cautions.extend(tms_tps_cautions)
    if cont_incomplete:
        cautions.append(f'{len(cont_incomplete)} baris kesinambungan antartriwulan belum lengkap pada arsip lama.')
    if other_quality:
        cautions.append(f'{len(other_quality)} catatan pemeriksaan tambahan ditemukan pada rincian data.')

    checks = [
        dict(label='Kelengkapan data',
             status='Periksa' if incomplete else 'Sesuai',
             detail=f'{len(incomplete)} baris belum lengkap.' if incomplete else f'Seluruh {len(regions)} kecamatan terbaca lengkap.'),
        dict(label='Pencocokan Form A dan Sidalih',
             status='Periksa' if diffs else 'Sesuai',
             detail=f'{len(diffs)} kecamatan memiliki selisih.' if diffs else f'{len(regions)}/{len(regions)} kecamatan cocok (selisih 0).'),
        dict(label='Kesinambungan triwulan',
             status='Periksa' if cont_blockers else ('Catatan' if cont_incomplete else 'Sesuai'),
             detail=(f'{len(cont_blockers)} catatan selisih perlu dicek.' if cont_blockers else
                     f'{len(cont_incomplete)} baris arsip lama belum lengkap.' if cont_incomplete else
                     'Tidak ada selisih kesinambungan yang terdeteksi.')),
        dict(label='Kewajaran TMS dan TPS',
             status='Catatan' if tms_tps_cautions else 'Sesuai',
             detail=('; '.join(tms_tps_cautions) if tms_tps_cautions else 'Tidak ada tanda kematian nol atau TPS padat >=500.')),
    ]

    if blockers:
        status, level = 'Perlu cek ulang', 'danger'
    elif cautions:
        status, level = 'Siap dengan catatan', 'warn'
    else:
        status, level = 'Siap pleno', 'ok'

    return dict(status=status, level=level, blockers=blockers, cautions=cautions, checks=checks)


def change_drivers(summary, data):
    """Factual decomposition of county net voter change by district and Baru/TMS components."""
    regions = summary.get('per_kec', {})
    data = data or {}
    complete = all(name in data.get('baru_ubah', {}) and name in data.get('tms', {}) for name in regions)
    if not regions or not complete:
        return dict(net=None, total_baru=None, total_tms=None, direction='incomplete',
                    top_contributors=[], top_share=None,
                    headline='Penyebab perubahan belum dapat dirinci karena data Baru atau TMS belum lengkap.',
                    detail='')

    tot_baru = summary.get('tot_baru', 0)
    tot_tms = summary.get('tot_tms', 0)
    net = tot_baru - tot_tms
    per_dist = []
    for name, row in regions.items():
        b, t = row.get('total_baru', 0), row.get('tms_sum', 0)
        per_dist.append(dict(region=name, baru=b, tms=t, delta=b - t, gross=b + t))

    if net > 0:
        direction = 'up'
        movers = sorted([r for r in per_dist if r['delta'] > 0], key=lambda r: (-r['delta'], r['region']))
        total_dir = sum(r['delta'] for r in movers)
        top = movers[:3]
        top_sum = sum(r['delta'] for r in top)
        top_share = (top_sum / total_dir * 100.0) if total_dir > 0 else None
        names = ', '.join(f"{r['region'].title()} (+{number(r['delta'])})" for r in top)
        headline = (f"Pemilih naik +{number(net)} orang (Baru {number(tot_baru)}, TMS {number(tot_tms)}). "
                    f"Penyumbang kenaikan terbesar: {names}, mencakup {percent(top_share)} dari total kenaikan di {len(movers)} kecamatan.")
        down_cnt = sum(1 for r in per_dist if r['delta'] < 0)
        detail = (f"Sebanyak {len(movers)} kecamatan mengalami kenaikan dan {down_cnt} kecamatan mengalami penurunan."
                  if down_cnt else f"Seluruh {len(movers)} kecamatan yang berubah bergerak naik.")
    elif net < 0:
        direction = 'down'
        movers = sorted([r for r in per_dist if r['delta'] < 0], key=lambda r: (r['delta'], r['region']))
        total_dir = sum(abs(r['delta']) for r in movers)
        top = movers[:3]
        top_sum = sum(abs(r['delta']) for r in top)
        top_share = (top_sum / total_dir * 100.0) if total_dir > 0 else None
        names = ', '.join(f"{r['region'].title()} ({r['delta']:+,})" for r in top)
        cats = summary.get('tot_tms_cats', [0] * 8)[:8]
        peak_val = max(cats, default=0)
        peak_lbl = TMS_NAMES[cats.index(peak_val)].lower() if peak_val > 0 else 'pencoretan'
        headline = (f"Pemilih turun {number(abs(net))} orang (Baru {number(tot_baru)}, TMS {number(tot_tms)}). "
                    f"Penyumbang penurunan terbesar: {names}, mencakup {percent(top_share)} dari total penurunan; kategori TMS terbanyak adalah {peak_lbl} ({number(peak_val)}).")
        up_cnt = sum(1 for r in per_dist if r['delta'] > 0)
        detail = (f"Sebanyak {len(movers)} kecamatan mengalami penurunan dan {up_cnt} kecamatan mengalami kenaikan."
                  if up_cnt else f"Seluruh {len(movers)} kecamatan yang berubah bergerak turun.")
    else:
        direction = 'flat'
        movers = sorted(per_dist, key=lambda r: (-r['gross'], r['region']))
        top = movers[:3]
        gross_tot = tot_baru + tot_tms
        top_share = (sum(r['gross'] for r in top) / gross_tot * 100.0) if gross_tot > 0 else None
        names = ', '.join(f"{r['region'].title()} ({number(r['gross'])} mutasi)" for r in top)
        headline = (f"Jumlah pemilih kabupaten tetap (Baru {number(tot_baru)} sama dengan TMS {number(tot_tms)}). "
                    f"Aktivitas mutasi terbesar ada di {names}.")
        detail = 'Kenaikan dan penurunan antarkecamatan saling menutup pada total kabupaten.'

    return dict(net=net, total_baru=tot_baru, total_tms=tot_tms, direction=direction,
                top_contributors=top, top_share=top_share, headline=headline, detail=detail)
