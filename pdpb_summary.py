"""Perhitungan rekap murni, tanpa jendela atau perubahan berkas sumber."""


def build_summary(extracted, baseline, regions):
    active = extracted.get('aktif', {})
    tms = extracted.get('tms', {})
    updates = extracted.get('baru_ubah', {}) or extracted.get('baru', {})
    disabilities = extracted.get('disabilitas', {})

    def counts(value, size):
        values = list(value) if isinstance(value, list) else []
        return (values + [0] * size)[:size]

    def changes(value):
        if isinstance(value, dict):
            return [value.get(key, 0) for key in
                    ('baru_lk', 'baru_pr', 'ubah_lk', 'ubah_pr', 'total_baru', 'total_ubah')]
        return counts(value, 6)

    tms_totals = [sum(counts(row, 9)[i] for row in tms.values()) for i in range(9)]
    dis_totals = [sum(counts(row, 6)[i] for row in disabilities.values()) for i in range(6)]
    change_totals = [sum(changes(row)[i] for row in updates.values()) for i in range(6)]
    per_region, discrepancies = {}, []
    for name in regions:
        a = active.get(name, {})
        t, b, d = counts(tms.get(name), 9), changes(updates.get(name)), counts(disabilities.get(name), 6)
        d.append(sum(d))
        initial, final = baseline.get(name, 0), a.get('total', 0)
        calculated = initial - sum(t[:8]) + b[4]
        difference = final - calculated
        per_region[name] = dict(c3=initial, tms_list=t, tms_sum=sum(t[:8]),
            baru_lk=b[0], baru_pr=b[1], ubah_lk=b[2], ubah_pr=b[3], total_baru=b[4], total_ubah=b[5],
            hasil_form_a=calculated, total_kpu=final, tps=a.get('tps', 0),
            lk=a.get('lk', 0), pr=a.get('pr', 0), diff=difference, dis_list=d, net_growth=b[4]-sum(t[:8]))
        if difference:
            discrepancies.append((name, difference, initial, final, sum(t[:8]), b[4]))
    initial = sum(baseline.values())
    final = sum(row.get('total', 0) for row in active.values())
    removed, added = sum(tms_totals[:8]), change_totals[4]
    return dict(tot_c3=initial, tot_kpu=final, tot_lk=sum(row.get('lk', 0) for row in active.values()),
        tot_pr=sum(row.get('pr', 0) for row in active.values()), tot_tps=sum(row.get('tps', 0) for row in active.values()),
        tot_tms=removed, tot_baru=added, tot_baru_lk=change_totals[0], tot_baru_pr=change_totals[1],
        tot_ubah_lk=change_totals[2], tot_ubah_pr=change_totals[3], tot_ubah=change_totals[5],
        tot_hasil=initial-removed+added, tot_diff=final-(initial-removed+added),
        tot_meninggal=tms_totals[0], tot_ganda=tms_totals[1], tot_pindah=tms_totals[3],
        tot_tms_cats=tms_totals, tot_dis_cats=dis_totals+[sum(dis_totals)],
        discrepancies=discrepancies, per_kec=per_region, kec_names=list(regions))
