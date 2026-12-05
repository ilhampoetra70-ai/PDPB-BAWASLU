"""Perhitungan rekap murni, tanpa jendela atau perubahan berkas sumber."""

try:
    from app_profile import normalize_region_key
except ImportError:
    def normalize_region_key(name):
        return ''.join(ch for ch in (name or '').upper() if ch.isalnum())


def _build_lookup(mapping):
    if not isinstance(mapping, dict):
        return {}, {}
    norm = {}
    for k, v in mapping.items():
        nk = normalize_region_key(k)
        if nk and nk not in norm:
            norm[nk] = v
    return mapping, norm


def _lookup_region(mapping_pair, name):
    exact, norm = mapping_pair
    if name in exact:
        return exact[name]
    return norm.get(normalize_region_key(name))


def build_summary(extracted, baseline, regions):
    active_pair = _build_lookup(extracted.get('aktif', {}))
    tms_pair = _build_lookup(extracted.get('tms', {}))
    updates_pair = _build_lookup(extracted.get('baru_ubah', {}) or extracted.get('baru', {}))
    dis_pair = _build_lookup(extracted.get('disabilitas', {}))
    base_pair = _build_lookup(baseline)

    def counts(value, size):
        values = list(value) if isinstance(value, list) else []
        return (values + [0] * size)[:size]

    def changes(value):
        if isinstance(value, dict):
            return [value.get(key, 0) for key in
                    ('baru_lk', 'baru_pr', 'ubah_lk', 'ubah_pr', 'total_baru', 'total_ubah')]
        return counts(value, 6)

    per_region, discrepancies = {}, []
    tms_totals = [0] * 9
    dis_totals = [0] * 6
    change_totals = [0] * 6
    initial_total = 0
    final_total = 0
    tot_lk = 0
    tot_pr = 0
    tot_tps = 0

    for name in regions:
        raw_a = _lookup_region(active_pair, name)
        a = raw_a if isinstance(raw_a, dict) else {}
        t = counts(_lookup_region(tms_pair, name), 9)
        b = changes(_lookup_region(updates_pair, name))
        d = counts(_lookup_region(dis_pair, name), 6)
        raw_base = _lookup_region(base_pair, name)
        initial = raw_base if isinstance(raw_base, int) and not isinstance(raw_base, bool) else 0
        final = a.get('total', 0)
        d.append(sum(d))
        calculated = initial - sum(t[:8]) + b[4]
        difference = final - calculated

        for i in range(9):
            tms_totals[i] += t[i]
        for i in range(6):
            dis_totals[i] += d[i]
            change_totals[i] += b[i]
        initial_total += initial
        final_total += final
        tot_lk += a.get('lk', 0)
        tot_pr += a.get('pr', 0)
        tot_tps += a.get('tps', 0)

        per_region[name] = dict(c3=initial, tms_list=t, tms_sum=sum(t[:8]),
            baru_lk=b[0], baru_pr=b[1], ubah_lk=b[2], ubah_pr=b[3], total_baru=b[4], total_ubah=b[5],
            hasil_form_a=calculated, total_kpu=final, tps=a.get('tps', 0),
            lk=a.get('lk', 0), pr=a.get('pr', 0), diff=difference, dis_list=d, net_growth=b[4]-sum(t[:8]))
        if difference:
            discrepancies.append((name, difference, initial, final, sum(t[:8]), b[4]))

    removed, added = sum(tms_totals[:8]), change_totals[4]
    return dict(tot_c3=initial_total, tot_kpu=final_total, tot_lk=tot_lk,
        tot_pr=tot_pr, tot_tps=tot_tps,
        tot_tms=removed, tot_baru=added, tot_baru_lk=change_totals[0], tot_baru_pr=change_totals[1],
        tot_ubah_lk=change_totals[2], tot_ubah_pr=change_totals[3], tot_ubah=change_totals[5],
        tot_hasil=initial_total-removed+added, tot_diff=final_total-(initial_total-removed+added),
        tot_meninggal=tms_totals[0], tot_ganda=tms_totals[1], tot_pindah=tms_totals[3],
        tot_tms_cats=tms_totals, tot_dis_cats=dis_totals+[sum(dis_totals)],
        discrepancies=discrepancies, per_kec=per_region, kec_names=list(regions))
