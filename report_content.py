"""Approved print compositions, populated from the selected period, without audit dependencies."""
from datetime import datetime, timedelta, timezone
from html import escape
import math
from pathlib import Path

from data_analysis import sections as analysis_sections, quarter, quarter_name
from report_charts import number, decimal
from app_language import DIVISION_NAME
from app_profile import default_profile

ROOT = Path(__file__).resolve().parent
DESIGNS = {
    'editorial': ('Editorial tenang', 'A4 tegak: tata letak lega, tipografi bersih, aksen biru navy.'),
    'formal': ('Resmi lembaga', 'A4 tegak: kop emas Bawaslu, info arsip terstruktur, siap rapat pleno.'),
    'visual': ('Paparan visual', 'A4 mendatar: dua kolom lapang untuk dibaca di layar atau proyektor rapat.'),
}
REPORT_SECTIONS = (
    ('pencocokan', 'Pencocokan Form A dan Sidalih', True),
    ('tms', 'Penyebab pencoretan pemilih (TMS)', True),
    ('perubahan', 'Rincian perubahan tiap wilayah', True),
    ('pemilih_baru', 'Pemilih baru: komposisi dan sebaran', True),
    ('tps', 'Kepadatan TPS (Pemilu 300 & Pilkada 500)', True),
    ('disabilitas', 'Pemilih disabilitas dan akses layanan', True),
    ('prioritas', 'Prioritas pemeriksaan wilayah', True),
    ('langkah_wilayah', 'Langkah pemeriksaan tiap wilayah', True),
    ('uji_petik', 'Rencana uji petik lapangan (1 hal)', False),
    ('antartriwulan', 'Analisis antartriwulan dan perkiraan', True),
    ('riwayat', 'Lampiran riwayat dan kelengkapan arsip', False),
)


def build_disclaimer(profile=None):
    prof = profile or default_profile()
    jur = getattr(prof, 'institution_line2', '') or 'Kabupaten Tojo Una-Una'
    inst = f'Bawaslu {jur}'
    return (
        f'Kami dari {inst} menyadari sepenuhnya bahwa dokumen analisis ini '
        'masih jauh dari kata sempurna dan memiliki keterbatasan, terutama pada ruang lingkup sampel data yang dimiliki. '
        'Karena itu, kami sangat terbuka terhadap masukan, koreksi, maupun fakta sebenarnya di lapangan. '
        f'Harapan kami sebagai pengawas pemilihan umum di {jur} agar hak pilih masyarakat tetap terjaga dengan baik.'
    )


DISCLAIMER = build_disclaimer(None)
GROUPS = {'Q1': 'Mutasi tinggi, naik', 'Q2': 'Mutasi tinggi, turun',
          'Q3': 'Mutasi rendah, turun', 'Q4': 'Stabil'}
WITA = timezone(timedelta(hours=8), 'WITA')
MONTHS = ('Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember')
TMS_NAMES = ('Meninggal', 'Ganda', 'Belum cukup umur', 'Pindah alamat', 'Warga negara asing', 'TNI', 'Polri', 'TPS tidak sesuai')
TMS_COLORS_MAP = {
    'Pindah alamat': '#1B365D',
    'Meninggal': '#A62639',
    'Ganda': '#C05621',
    'Belum cukup umur': '#6D28D9',
    'TPS tidak sesuai': '#0F766E',
    'TNI': '#2F6F4E',
    'Polri': '#B45309',
    'Warga negara asing': '#475569',
    'Lainnya': '#64748B',
}


def composition_strip(pairs, total, colors_map, *, compact=False):
    if not total or total <= 0 or not pairs:
        return ''
    segs = ''.join(
        f'<span class="comp-seg" style="width:{val / total * 100:.2f}%;background:{colors_map.get(lbl, "#64748B")}"></span>'
        for lbl, val in pairs
        if val and val > 0
    )
    if not segs:
        return ''
    cls = 'comp-strip compact' if compact else 'comp-strip'
    return f'<div class="{cls}">{segs}</div>'


def date_text(now):
    now = now.astimezone(WITA)
    return f'{now.day} {MONTHS[now.month - 1]} {now.year}'


def ratio(value, total):
    return value / total * 100 if value is not None and total is not None and total > 0 else None


def percent(value, places=2, signed=False):
    return '—' if value is None else ('+' if signed and value > 0 else '') + decimal(value, places) + '%'


def signed(value):
    return '—' if value is None else ('+' if value > 0 else '') + number(value)


def fmt(value):
    return '—' if value is None else number(value)


def plain(text):
    for before, after in (('Perbaikan elemen data', 'Perbaikan data pemilih'), ('perbaikan elemen data', 'perbaikan data pemilih'),
                          ('Pindah domisili', 'Pindah alamat'), ('keabsahan pencoretan', 'dasar pencoretan'),
                          ('dikonfirmasi', 'diperiksa kembali'), ('interval kepercayaan', 'batas kepastian hasil'),
                          ('skenario aturan aplikasi', 'perkiraan menurut cara hitung aplikasi'),
                          ('penanda lonjakan', 'perubahan tidak biasa'), ('aturan penyaringan', 'cara memilih data')):
        text = text.replace(before, after)
    return text


def table(key, headers, rows, total=None, *, first=23, widths=None, kinds=None, text=False):
    kinds = kinds or {}
    def tr(values, header=False):
        cells = []
        for i, value in enumerate(values):
            kind = kinds.get(i)
            if not header and key == 'pertumbuhan' and i in (2,3):
                kind = 'addition' if str(values[2]).startswith('+') else 'removal' if str(values[2]).startswith('-') else None
            cls = f' class="metric-{kind}"' if kind else ''
            tag = 'th' if header else 'td'
            scope = ' scope="col"' if header else ''
            cells.append(f'<{tag}{scope}{cls}>{escape(str(value))}</{tag}>')
        return '<tr>'+''.join(cells)+'</tr>'
    widths = widths or [first]+[(100-first)/(len(headers)-1)]*(len(headers)-1)
    cols = '<colgroup>'+''.join(f'<col style="width:{w}%">' for w in widths)+'</colgroup>'
    cls = 'data-table '+key+(' text-table' if text else '')
    return f'<table class="{cls}" data-report-table="{key}">{cols}<thead>{tr(headers,True)}</thead><tbody>'+''.join(tr(row) for row in rows)+'</tbody>'+('<tfoot>'+tr(total)+'</tfoot>' if total else '')+'</table>'


def note(title, text):
    return f'<div class="scope-note"><h3>{escape(title)}</h3><p>{text}</p></div>'


_REPORT_NUMBER_FONT = None
_REPORT_LABEL_FONT = None


def bars(key, labels, values, *, visual=False, statuses=None, rates=None, colors=None, row=31):
    """Labels have separate columns, so equal bars cannot obscure their values."""
    global _REPORT_NUMBER_FONT, _REPORT_LABEL_FONT
    if visual:
        width, left, right, value_x, final_x = ((600,160,350,364,418) if statuses else
            (340,100,184,196,268) if key == 'jenis-disabilitas' else (440,145,275,288,365))
    else:
        width, left, right, value_x, final_x = (690,172,432,444,502) if statuses else (690,172,496,510,603)
    # Keep the status/percentage column clear even when totals gain more digits.
    if _REPORT_NUMBER_FONT is None or _REPORT_LABEL_FONT is None:
        from PIL import ImageFont
        _REPORT_NUMBER_FONT = ImageFont.truetype(str(ROOT/'report_assets/fonts/ReportInter-600.ttf'), 140)
        _REPORT_LABEL_FONT = ImageFont.truetype(str(ROOT/'report_assets/fonts/ReportInter-400.ttf'), 140)
    number_font = _REPORT_NUMBER_FONT
    label_font = _REPORT_LABEL_FONT

    def _label_right(txt):
        return label_font.getbbox(str(txt), anchor='ls')[2] / 10.0

    max_label_w = max([_label_right(lbl) for lbl in labels] + [0.0])
    needed_left = math.ceil(max_label_w + 8.0)
    extra_left = max(0, min(65, needed_left - left))
    if extra_left:
        width += extra_left
        left += extra_left
        right += extra_left
        value_x += extra_left
        final_x += extra_left

    max_allowed_label = max(24.0, left - 8.0)
    fitted_labels = []
    for lbl in labels:
        s = str(lbl)
        if _label_right(s) > max_allowed_label:
            trimmed = s
            while len(trimmed) > 1 and _label_right(trimmed + '…') > max_allowed_label:
                trimmed = trimmed[:-1].rstrip()
            s = (trimmed + '…') if trimmed else '…'
        fitted_labels.append(s)

    number_width = max([number_font.getlength(fmt(v))/10 for v in values]+[0])
    value_x = min(value_x, final_x-number_width-12)
    right = min(right, value_x-12)
    height = 35 + max(1,len(values))*row
    maximum = max([v for v in values if v is not None]+[1])
    def text(x, y, cls, value, ink=None):
        size = 11 if cls=='chart-small' else 13.5 if cls=='chart-status' else 14
        weight = 600 if cls in ('chart-value','chart-status') else 400
        ink = ink or ('#64748B' if cls=='chart-small' else '#162231')
        return (f'<text x="{x}" y="{y}" class="{cls}" font-family="ReportInter,sans-serif" '
                f'font-size="{size}" font-weight="{weight}" fill="{ink}">{escape(str(value))}</text>')
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" class="chart" data-report-chart="{key}" role="img" aria-labelledby="{key}-title" viewBox="0 0 {width} {height}">',
             f'<title id="{key}-title">{escape(key.replace("-"," "))}; angka dan keterangan tercantum di setiap baris.</title>',
             text(left,16,'chart-small','Jumlah tercatat')+text(value_x,16,'chart-small','Jumlah'),
             text(final_x,16,'chart-small','Pemeriksaan' if statuses else 'Persentase')]
    if not values:
        parts.append(text(0,48,'chart-label','Tidak ada catatan pada data yang tersedia.'))
    for i, (label,value) in enumerate(zip(fitted_labels,values)):
        y = 34+i*row
        color = colors[i] if colors else '#1B365D'
        parts.append(text(0,y+13,'chart-label',label))
        if value is not None:
            parts += [f'<rect x="{left}" y="{y}" width="{right-left}" height="15" rx="2" fill="#F1F5F9"/>',
                      f'<rect class="bar" data-value="{value}" x="{left}" y="{y}" width="{value/maximum*(right-left):.2f}" height="15" rx="2" fill="{color}"/>']
        parts.append(text(value_x,y+12,'chart-value',fmt(value)))
        if statuses:
            status = statuses[i]
            ink = '#64748B' if status == 'Pemantauan rutin' else '#9A5B13'
            parts.append(text(final_x,y+12,'chart-status',status,ink))
        elif rates is not None:
            parts.append(text(final_x,y+12,'chart-value',percent(rates[i])))
    return ''.join(parts)+'</svg>'


def gender_stack_bars(key, items, *, visual=False, row=30):
    """100% stacked horizontal bars comparing male/female shares with a 50% balance guide."""
    if visual:
        width, left, right, col_lk, col_pr, fsize, hdr_bar = 390, 104, 234, 246, 318, 12, 'L / P (50%)'
    else:
        width, left, right, col_lk, col_pr, fsize, hdr_bar = 690, 144, 464, 482, 588, 13.5, 'Proporsi L / P (garis 50%)'
    bar_w = right - left
    mid = left + bar_w * 0.5
    height = 36 + max(1, len(items)) * row
    def text(x, y, cls, value, ink=None, size=None, weight=None):
        sz = size or (11 if cls == 'chart-small' else fsize)
        wt = weight or (600 if cls == 'chart-value' else 400)
        fill = ink or ('#64748B' if cls == 'chart-small' else '#162231')
        return (f'<text x="{x}" y="{y}" class="{cls}" font-family="ReportInter,sans-serif" '
                f'font-size="{sz}" font-weight="{wt}" fill="{fill}">{escape(str(value))}</text>')
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" class="chart" data-report-chart="{key}" role="img" aria-labelledby="{key}-title" viewBox="0 0 {width} {height}">',
        f'<title id="{key}-title">Perbandingan proporsi jenis kelamin laki-laki dan perempuan; garis putus-putus menandai 50 persen.</title>',
        text(left, 16, 'chart-small', hdr_bar),
        text(col_lk, 16, 'chart-small', 'Laki-laki', '#1D4ED8', weight=600),
        text(col_pr, 16, 'chart-small', 'Perempuan', '#BE185D', weight=600),
    ]
    for i, (label, lk, pr) in enumerate(items):
        y = 32 + i * row
        parts.append(text(0, y + 12, 'chart-label', label))
        parts.append(f'<rect x="{left}" y="{y}" width="{bar_w}" height="15" rx="2" fill="#F1F5F9"/>')
        if lk is not None and pr is not None and (lk + pr) > 0:
            denom = lk + pr
            lk_pct, pr_pct = lk / denom * 100.0, pr / denom * 100.0
            lk_w = bar_w * (lk_pct / 100.0)
            pr_w = bar_w - lk_w
            if lk_w > 0.2:
                parts.append(f'<rect class="bar" data-value="{lk}" x="{left:.2f}" y="{y}" width="{lk_w:.2f}" height="15" rx="2" fill="#2563EB"/>')
            if pr_w > 0.2:
                parts.append(f'<rect class="bar" data-value="{pr}" x="{left + lk_w:.2f}" y="{y}" width="{pr_w:.2f}" height="15" rx="2" fill="#DB2777"/>')
            parts.append(text(col_lk, y + 12, 'chart-value', percent(lk_pct, 1), '#1D4ED8'))
            parts.append(text(col_pr, y + 12, 'chart-value', percent(pr_pct, 1), '#BE185D'))
        else:
            parts.append(text(col_lk, y + 12, 'chart-value', '—'))
            parts.append(text(col_pr, y + 12, 'chart-value', '—'))
    parts.append(f'<line x1="{mid:.2f}" y1="26" x2="{mid:.2f}" y2="{height - 6}" stroke="#162231" stroke-width="1" stroke-dasharray="3,2" opacity="0.55"/>')
    return ''.join(parts) + '</svg>'


def _build_key_points(st, regions, *, available, total, population, new, removed,
                      gross, net, disabled, reasons, differences, result, max_items=4,
                      scope_label='kabupaten', unit_label='kecamatan'):
    """Build concise, factual executive key points highlighting quarterly data movements."""
    scope_l = escape((scope_label or 'kabupaten').lower())
    unit_l = escape((unit_label or 'kecamatan').lower())
    points = []
    valid_movers = []
    for name, row in regions:
        if available(name, 'baru_ubah') and available(name, 'tms'):
            b = row.get('total_baru') or 0
            t = row.get('tms_sum') or 0
            delta = b - t
            valid_movers.append(dict(
                name=name, baru=b, tms=t, delta=delta, gross=b + t,
                pct=ratio(delta, row.get('c3')),
            ))
    up_list = sorted([r for r in valid_movers if r['delta'] > 0], key=lambda r: (-r['delta'], r['name']))
    down_list = sorted([r for r in valid_movers if r['delta'] < 0], key=lambda r: (r['delta'], r['name']))
    flat_list = [r for r in valid_movers if r['delta'] == 0]

    # 1. Net direction & district contrast
    c3_tot = st.get('tot_c3')
    if net is None:
        if valid_movers:
            g_text = (f'Sebagian data perubahan belum lengkap. Pada {len(valid_movers)} {unit_l} terbaca, '
                      f'{len(up_list)} {unit_l} naik, {len(down_list)} turun, dan {len(flat_list)} tetap.')
        else:
            g_text = f'Pergerakan bersih {scope_l} belum dapat dirangkum karena sebagian data {unit_l} belum lengkap.'
        points.append(('Pergerakan wilayah', g_text))
    elif net > 0:
        top_up = ', '.join(f"{escape(r['name'].title())} ({signed(r['delta'])})" for r in up_list[:2])
        net_pct = percent(ratio(net, c3_tot), 2, signed=True)
        if len(down_list) == 1:
            d = down_list[0]
            d_pct = f" ({percent(d['pct'], 2, signed=True)})" if d['pct'] is not None else ''
            g_text = (f"{len(up_list)} dari {len(valid_movers)} {unit_l} naik (tertinggi {top_up}), "
                      f"sedangkan hanya {escape(d['name'].title())} yang turun ({signed(d['delta'])}{d_pct}).")
        elif len(down_list) > 1:
            d = down_list[0]
            g_text = (f"{len(up_list)} {unit_l} bertambah (tertinggi {top_up}) dan "
                      f"{len(down_list)} {unit_l} berkurang, terdalam di {escape(d['name'].title())} ({signed(d['delta'])}).")
        elif up_list:
            g_text = (f"Seluruh {len(up_list)} {unit_l} yang berubah bergerak naik "
                      f"(total {signed(net)} atau {net_pct}), dipimpin {top_up}.")
        else:
            g_text = f'Pemilih bertambah {fmt(net)} orang ({net_pct}).'
        points.append(('Arah pertumbuhan', g_text))
    elif net < 0:
        top_dn = ', '.join(f"{escape(r['name'].title())} ({signed(r['delta'])})" for r in down_list[:2])
        net_pct = percent(ratio(net, c3_tot), 2, signed=True)
        if len(up_list) == 1:
            u = up_list[0]
            u_pct = f" ({percent(u['pct'], 2, signed=True)})" if u['pct'] is not None else ''
            g_text = (f"{len(down_list)} dari {len(valid_movers)} {unit_l} turun (terdalam {top_dn}), "
                      f"sedangkan hanya {escape(u['name'].title())} yang naik ({signed(u['delta'])}{u_pct}).")
        elif len(up_list) > 1:
            u = up_list[0]
            g_text = (f"{len(down_list)} {unit_l} berkurang (terdalam {top_dn}) dan "
                      f"{len(up_list)} {unit_l} bertambah, tertinggi di {escape(u['name'].title())} ({signed(u['delta'])}).")
        elif down_list:
            g_text = (f"Seluruh {len(down_list)} {unit_l} yang berubah bergerak turun "
                      f"(total {signed(net)} atau {net_pct}), terdalam di {top_dn}.")
        else:
            g_text = f'Pemilih berkurang {fmt(abs(net))} orang ({net_pct}).'
        points.append(('Arah penurunan', g_text))
    else:
        top_gross = [r for r in sorted(valid_movers, key=lambda r: (-r['gross'], r['name']))[:3] if r['gross'] > 0]
        g_names = ', '.join(f"{escape(r['name'].title())} ({fmt(r['gross'])})" for r in top_gross)
        if up_list or down_list:
            g_text = f'Penambahan ({fmt(new)}) dan pencoretan ({fmt(removed)}) {scope_l} saling menutup' + (
                f', dengan mutasi terbesar di {g_names}.' if g_names else '.')
        else:
            g_text = f'Tidak ada mutasi penambahan maupun pencoretan tercatat di {len(valid_movers)} {unit_l}.'
        points.append(('Keseimbangan wilayah', g_text))

    # 2. New voters & updates (concentration + zero updates or gender contrast)
    ubah = total('tot_ubah', 'baru_ubah')
    new_lk, new_pr = total('tot_baru_lk', 'baru_ubah'), total('tot_baru_pr', 'baru_ubah')
    pop_pr_pct = ratio(total('tot_pr', 'aktif'), population)
    gender_ok = bool(new and new_lk is not None and new_pr is not None and new_lk + new_pr == new)
    new_lk_pct = ratio(new_lk, new) if gender_ok else None
    new_pr_pct = ratio(new_pr, new) if gender_ok else None
    if new is None:
        b_text = f'Rekap pemilih baru belum dapat dirangkum karena sebagian data {unit_l} belum lengkap.'
    elif new == 0:
        b_text = 'Tidak ada penambahan pemilih baru tercatat pada periode ini' + (
            ', sementara perbaikan data tercatat nihil (0 catatan).' if ubah == 0
            else f', sementara perbaikan data tercatat {fmt(ubah)} catatan.' if ubah else '.')
    else:
        baru_ranked = sorted([dict(name=n, val=r.get('total_baru') or 0) for n, r in regions if available(n, 'baru_ubah')],
                             key=lambda it: (-it['val'], it['name']))
        top3_b = [it for it in baru_ranked[:3] if it['val'] > 0]
        top3_b_names = ', '.join(f"{escape(it['name'].title())} ({fmt(it['val'])})" for it in top3_b)
        top3_b_share = percent(ratio(sum(it['val'] for it in top3_b), new), 1)
        rate_txt = f' ({percent(ratio(new, population), 2)} dari pemilih aktif)' if population else ''
        b_text = f'Masuk {fmt(new)} pemilih baru{rate_txt}, terbesar di {top3_b_names} ({top3_b_share})'
        if ubah == 0 and gross and gross > 0:
            b_text += ', sementara perbaikan data tercatat nihil (0 catatan).'
        elif gender_ok and pop_pr_pct is not None and (abs(new_pr_pct - pop_pr_pct) >= 3.0 or abs(new_lk_pct - 50.0) >= 5.0):
            b_text += (f', dengan komposisi L {percent(new_lk_pct, 1)} / P {percent(new_pr_pct, 1)} '
                       f'(dibanding pemilih aktif P {percent(pop_pr_pct, 1)}).')
        elif ubah is not None and ubah >= new and ubah > 0:
            b_text += f', sementara perbaikan data tercatat tinggi ({fmt(ubah)} catatan).'
        elif gender_ok:
            b_text += f' dengan komposisi L {percent(new_lk_pct, 1)} dan P {percent(new_pr_pct, 1)}.'
        else:
            b_text += '.'
    points.append(('Pemilih baru dan pembaruan', b_text))

    # 3. TMS pattern / concentration
    if removed is None:
        points.append(('Pencoretan (TMS)', 'Rekap pencoretan belum dapat dirangkum karena sebagian data TMS belum lengkap.'))
    elif removed == 0:
        points.append(('Pencoretan (TMS)', f'Tidak ada pencoretan pemilih (TMS) yang tercatat pada seluruh {unit_l}.'))
    else:
        tms_ranked = sorted([(n, r.get('tms_sum') or 0) for n, r in regions if available(n, 'tms')],
                            key=lambda kv: (-kv[1], kv[0]))
        top_tms_name, top_tms_val = tms_ranked[0] if tms_ranked else ('', 0)
        top_tms_share = ratio(top_tms_val, removed)
        top_reason_lbl, top_reason_val = (reasons[0][0].lower(), reasons[0][1]) if reasons else ('kategori utama', removed)
        top_reason_share = ratio(top_reason_val, removed)
        zero_mort_cnt = (result.get('tms_screening') or {}).get('zero_mortality_count', 0)
        all_zero_death = st.get('tot_tms_cats', [0])[0] == 0
        concentrated = top_tms_share is not None and top_tms_share >= 40.0
        t_label = 'Konsentrasi pencoretan' if concentrated else 'Pola pencoretan (TMS)'
        cause_part = f'Didominasi {escape(top_reason_lbl)} ({fmt(top_reason_val)} atau {percent(top_reason_share, 1)} dari {fmt(removed)} TMS)'
        if concentrated:
            t_text = f"{cause_part}, dengan {percent(top_tms_share, 1)} ({fmt(top_tms_val)} orang) terpusat di {escape(top_tms_name.title())}"
            if all_zero_death:
                t_text += f' dan tanpa catatan meninggal di seluruh {unit_l}.'
            elif zero_mort_cnt:
                t_text += f' serta {zero_mort_cnt} {unit_l} berpenduduk ≥3.000 tercatat 0 kematian.'
            else:
                t_text += '.'
        elif all_zero_death:
            t_text = f"{cause_part}, tertinggi di {escape(top_tms_name.title())} ({fmt(top_tms_val)} orang), tanpa catatan meninggal di seluruh {unit_l}."
        elif zero_mort_cnt:
            t_text = f'{cause_part}, dengan {zero_mort_cnt} {unit_l} berpenduduk ≥3.000 tercatat tanpa TMS meninggal.'
        elif len(reasons) > 1 and (ratio(reasons[1][1], removed) or 0) >= 15.0:
            r2_lbl, r2_val = reasons[1][0].lower(), reasons[1][1]
            t_text = (f"{cause_part} dan {escape(r2_lbl)} ({percent(ratio(r2_val, removed), 1)}), "
                      f"terbanyak di {escape(top_tms_name.title())} ({fmt(top_tms_val)} orang).")
        else:
            t_text = f"{cause_part}, terbanyak di {escape(top_tms_name.title())} ({fmt(top_tms_val)} orang atau {percent(top_tms_share, 1)})."
        points.append((t_label, t_text))

    # 4. Optional standout factual highlight (only when room allows and signal is notable)
    if max_items >= 4:
        extra = None
        if differences:
            diff_sample = ', '.join(f'{escape(n.title())} {signed(d)}' for n, d in differences[:3])
            more = f' dan {len(differences) - 3} lainnya' if len(differences) > 3 else ''
            extra = ('Catatan kecocokan angka',
                     f"Terdapat {len(differences)} {unit_l} dengan selisih Form A dan Sidalih ({diff_sample}{more}; selisih bersih {scope_l} {signed(st.get('tot_diff'))}).")
        elif result.get('unusual'):
            unusual_list = result['unusual']
            u0 = unusual_list[0]
            extra = ('Pergerakan antartriwulan menonjol',
                     f"Tercatat {len(unusual_list)} perubahan menonjol dibanding periode sebelumnya, termasuk {escape(u0['check'].lower())} di {escape(u0['region'].title())}.")
        else:
            tps_valid = [(n, r['total_kpu'] / r['tps']) for n, r in regions
                         if available(n, 'aktif') and r.get('tps') and r.get('total_kpu') is not None]
            tps_over_500 = [x for x in tps_valid if x[1] > 500]
            tps_over_300 = [x for x in tps_valid if x[1] > 300]
            tot_tps = total('tot_tps', 'aktif')
            county_avg = (population / tot_tps) if (population is not None and tot_tps) else None
            if tps_over_500:
                hi_tps = max(tps_over_500, key=lambda x: x[1])
                extra = ('Kepadatan TPS',
                         f"Rata-rata {decimal(county_avg, 1)} pemilih/TPS, dengan {len(tps_over_500)} {unit_l} melampaui acuan Pilkada 500 (tertinggi {escape(hi_tps[0].title())} {decimal(hi_tps[1], 1)}/TPS).")
            elif tps_over_300:
                hi_tps = max(tps_over_300, key=lambda x: x[1])
                extra = ('Kepadatan TPS',
                         f"Rata-rata {decimal(county_avg, 1)} pemilih/TPS; seluruh {unit_l} di bawah acuan Pilkada 500, dan {len(tps_over_300)} {unit_l} di atas acuan Pemilu 300 (tertinggi {escape(hi_tps[0].title())} {decimal(hi_tps[1], 1)}/TPS).")
            elif (result.get('demographics') or {}).get('alerts'):
                d_alerts = result['demographics']['alerts']
                c_sr = result['demographics'].get('county_sex_ratio')
                top_a = max(d_alerts, key=lambda a: abs((a.get('sex_ratio') or 0) - (c_sr or 100.0)))
                extra = ('Komposisi demografi',
                         f"Rasio jenis kelamin di {escape(top_a['region'].title())} tercatat {decimal(top_a['sex_ratio'], 1)} dibanding rata-rata {scope_l} {decimal(c_sr, 1)}.")
            elif disabled is not None and disabled > 0:
                dis_labels = ('Fisik', 'Intelektual', 'Mental', 'Wicara', 'Rungu', 'Netra')
                dis_cats = st.get('tot_dis_cats', [0] * 6)[:6]
                max_d = max(dis_cats, default=0)
                max_lbl = dis_labels[dis_cats.index(max_d)].lower() if max_d > 0 else 'ragam utama'
                extra = ('Pemilih disabilitas',
                         f'Tercatat {fmt(disabled)} pemilih disabilitas ({percent(ratio(disabled, population), 2)} dari pemilih aktif), terbanyak ragam {max_lbl} ({fmt(max_d)} orang).')
        if extra:
            points.append(extra)

    return points[:max_items]


def build_html(summary, volatility, period, design, charts=None, *, history=(), projection=None,
               non_stage=True, now=None, analysis=None, report_context=None, include_sampling=False,
               included_sections=None, profile=None, include_dividers=False):
    if design not in DESIGNS:
        raise ValueError('Pilihan desain PDF tidak dikenal.')
    prof = profile or default_profile()
    unit_label = getattr(prof, 'sub_unit_label', 'Kecamatan') or 'Kecamatan'
    unit_l = (getattr(prof, 'sub_unit_plural', '') or unit_label).lower()
    unit_short = 'kab/kota' if unit_l.startswith('kab') else 'kec.'
    scope_label = getattr(prof, 'scope_title', 'Kabupaten') or 'Kabupaten'
    scope_l = (getattr(prof, 'scope_lower', '') or scope_label).lower()
    scope_short = 'prov.' if scope_l == 'provinsi' else ('kota' if scope_l == 'kota' else 'kab.')
    inst_line2 = getattr(prof, 'institution_line2', '') or 'Kabupaten Tojo Una-Una'
    inst_upper = f'BAWASLU {inst_line2.upper()}'
    inst_short = f'Bawaslu {inst_line2}'
    partner_monitor = getattr(prof, 'sub_supervisor_label', '') or 'Panwaslu Kecamatan'
    sig_city = getattr(prof, 'signing_city', '') or 'Ampana'
    div_name = getattr(prof, 'division_name', '') or DIVISION_NAME
    disclaimer_text = build_disclaimer(prof)

    selected_sections = (set(included_sections) if included_sections is not None
                         else {k for k, _, default_on in REPORT_SECTIONS if default_on})
    if 'layanan' in selected_sections:
        selected_sections.discard('layanan')
        selected_sections.update(('tps', 'disabilitas'))
    if include_sampling and selected_sections not in ({'lembar_pleno'}, {'ringkasan_1_hal'}):
        selected_sections.add('uji_petik')
    st, vol = summary, volatility
    regions = list(st.get('per_kec',{}).items())
    if not regions:
        raise ValueError(f'Belum ada data {unit_l} untuk membuat PDF.')
    now = (now or datetime.now(WITA)).astimezone(WITA)
    context, result = report_context or {}, analysis or {}
    presence = result.get('presence',{})
    def available(name, group):
        return presence.get(name,{}).get(group,True)
    def value(name, row, field, group):
        return row.get(field) if available(name,group) else None
    def total(field, group):
        return st.get(field) if all(available(n,group) for n,_ in regions) else None
    visual = design == 'visual'
    quality = result.get('quality',[])
    incomplete = any(r['status']=='Belum lengkap' for r in quality)
    population = total('tot_kpu','aktif')
    new, removed = total('tot_baru','baru_ubah'), total('tot_tms','tms')
    gross = new+removed if new is not None and removed is not None else None
    net = new-removed if gross is not None else None
    disabled = sum(st['tot_dis_cats'][:6]) if all(available(n,'disabilitas') for n,_ in regions) else None
    differences = [(name,row['diff']) for name,row in regions if row['diff'] != 0]
    matching = (f'Ada {len(differences)} {unit_l} dengan selisih jumlah. Periksa tiap wilayah meski selisih {scope_l} saling menutup.' if differences else
                'Kecocokan jumlah belum dapat dipastikan karena sebagian data belum lengkap.' if incomplete else f'Seluruh {len(regions)} {unit_l} sudah cocok antara hitungan Form A dan Sidalih.')
    priorities = result.get('priorities')
    if priorities is None:
        ranked_gross = sorted(regions,key=lambda item:-(item[1]['total_baru']+item[1]['tms_sum']))
        priorities = [dict(region=n,gross=r['total_baru']+r['tms_sum'],rate=ratio(r['total_baru']+r['tms_sum'],r['total_kpu']),
            contribution=ratio(r['total_baru']+r['tms_sum'],gross),status='Periksa dokumen' if i<3 and r['total_baru']+r['tms_sum'] else 'Pemantauan rutin',
            why='',action='Periksa sampel dokumen pemilih baru, TMS, dan perbaikan data.') for i,(n,r) in enumerate(ranked_gross)]
    reasons = sorted([(name,v) for name,v in zip(TMS_NAMES,st['tot_tms_cats'][:8]) if v>0],key=lambda item:-item[1])
    mode = 'Non-tahapan' if non_stage else 'Tahapan pemilihan'
    actor = inst_short if non_stage else f'Bawaslu bersama {partner_monitor}'
    status = context.get('status','Draf')
    archive_label = ('Arsip final' + (f" · versi {context['revision']}" if context.get('revision') else '')) if status=='Final' else status
    source_name = context.get('source_name','Berkas data periode yang dipilih')
    pages = []
    stamp = f'{date_text(now)}, Pukul {now:%H:%M} WITA'
    logo_uri = (ROOT/'report_assets/logo-bawaslu-ri.png').as_uri()
    def heading(title,intro=''):
        return f'<h1>{escape(title)}</h1>'+ (f'<p class="intro">{escape(intro)}</p>' if intro else '')
    def split(left,right,cls):
        return f'<div class="visual-split {cls}"><section class="visual-column">{left}</section><section class="visual-column">{right}</section></div>' if visual else left+right
    def sheet(title,body,cls=''):
        pages.append(f'<article class="sheet paper {cls}" data-section="{escape(title)}"><header class="running"><span>{escape(inst_upper)}</span><span>{escape(period)}</span></header><div class="page-content">{body}</div><footer><span>Pengawasan data pemilih · {escape(period)} · Dicetak pada tanggal {escape(stamp)}</span><span class="page-number"></span></footer></article>')

    def divider_sheet(num, title, thesis, kpi1_val, kpi1_lbl, kpi2_val, kpi2_lbl, items):
        items_html = ''.join(f'<li><span>{i:02d}</span>{escape(it)}</li>' for i, it in enumerate(items, 1))
        pages.append(
            f'<article class="sheet paper divider-page" data-section="Bagian {escape(num)}">'
            f'<div class="div-watermark" aria-hidden="true">{escape(num)}</div>'
            f'<div class="div-accent-rail" aria-hidden="true"></div>'
            f'<header class="running"><span>{escape(inst_upper)}</span><span>{escape(period)}</span></header>'
            f'<div class="div-shell">'
            f'<div class="div-head"><div class="div-kicker">BAGIAN {escape(num)}</div>'
            f'<h1 class="div-title">{escape(title)}</h1><div class="div-rule"></div>'
            f'<p class="div-thesis">{escape(thesis)}</p></div>'
            f'<div class="div-side">'
            f'<div class="hero-stat"><div class="hero-val">{escape(str(kpi1_val))}</div><div class="hero-lbl">{escape(kpi1_lbl)}</div></div>'
            f'<div class="hero-stat"><div class="hero-val">{escape(str(kpi2_val))}</div><div class="hero-lbl">{escape(kpi2_lbl)}</div></div>'
            f'</div>'
            f'<div class="div-toc"><div class="div-toc-label">CAKUPAN BAGIAN INI</div><ul>{items_html}</ul></div>'
            f'</div>'
            f'<footer><span>Pengawasan data pemilih · {escape(period)} · Bagian {escape(num)} · Dicetak pada tanggal {escape(stamp)}</span><span class="page-number"></span></footer>'
            f'</article>'
        )

    institution = f'<div class="institution"><img src="{logo_uri}" alt="Logo Bawaslu Republik Indonesia"><p>Badan Pengawas Pemilihan Umum<br><b>{escape(inst_line2)}</b></p></div>'
    selected = [r for r in priorities if r['status']!='Pemantauan rutin'][:3]
    names = ', '.join(r['region'].title() for r in selected)
    share = ratio(sum(r['gross'] for r in selected if r['gross'] is not None),gross)
    division_html = escape(div_name).replace(', Partisipasi', ',<br>Partisipasi')

    # Precompute TPS & Disabilitas summaries so Ringkasan 1 Halaman, Divider 03, and Sections share identical numbers
    tot_tps = total('tot_tps', 'aktif')
    county_avg = (population / tot_tps) if (population is not None and tot_tps) else None
    tps_items = []
    for name, row in regions:
        ok_a = available(name, 'aktif')
        active = row.get('total_kpu') if ok_a else None
        tps_cnt = row.get('tps') if (ok_a and row.get('tps')) else None
        avg = (active / tps_cnt) if (ok_a and tps_cnt and active is not None) else None
        p_over = (avg > 300) if avg is not None else None
        p_extra = max(0, math.ceil(active / 300) - tps_cnt) if p_over else 0
        k_over = (avg > 500) if avg is not None else None
        k_extra = max(0, math.ceil(active / 500) - tps_cnt) if k_over else 0
        if avg is None:
            b_status, b_color = 'Belum lengkap', '#94A3B8'
        elif k_over:
            b_status, b_color = '>500 (Pilkada)', '#9F2D2D'
        elif p_over:
            b_status, b_color = '>300 (Pemilu)', '#1B365D'
        else:
            b_status, b_color = 'Aman (<=300)', '#94A3B8'
        tps_items.append(dict(
            name=name, active=active, tps=tps_cnt, avg=avg,
            bar_val=round(avg) if avg is not None else None,
            p_over=p_over, p_extra=p_extra, k_over=k_over, k_extra=k_extra,
            status=b_status, color=b_color,
        ))
    tps_items.sort(key=lambda it: (-(it['avg'] if it['avg'] is not None else -1), -(it['active'] or 0), it['name']))
    pemilu_over = sum(1 for it in tps_items if it['p_over'])
    pemilu_extra = sum(it['p_extra'] for it in tps_items)
    pilkada_over = sum(1 for it in tps_items if it['k_over'])
    pilkada_extra = sum(it['k_extra'] for it in tps_items)
    valid_tps = [it for it in tps_items if it['avg'] is not None]
    max_row = valid_tps[0] if valid_tps else None
    min_row = valid_tps[-1] if valid_tps else None
    avg_txt = decimal(county_avg, 1) if county_avg is not None else '—'

    dis_labels = ('Fisik', 'Intelektual', 'Mental', 'Wicara', 'Rungu', 'Netra')
    dis_values = st['tot_dis_cats'][:6] if disabled is not None else [None] * 6
    dis_pop_pct = ratio(disabled, population)
    cat_ranked = (
        sorted([(dis_labels[i], dis_values[i]) for i in range(6)], key=lambda item: (-item[1], dis_labels.index(item[0])))
        if disabled is not None else []
    )
    non_zero_cats = [(lbl, val) for lbl, val in cat_ranked if val > 0]
    zero_cats = [lbl.lower() for lbl, val in cat_ranked if val == 0]
    dis_items = []
    for name, row in regions:
        ok_d = available(name, 'disabilitas')
        ok_a = available(name, 'aktif')
        cats = row['dis_list'][:6]
        dtot = sum(cats) if ok_d else None
        active = row.get('total_kpu') if ok_a else None
        dis_items.append(dict(
            name=name, ok_d=ok_d, cats=cats, dtot=dtot, active=active,
            share_pop=ratio(dtot, active) if (dtot is not None and active) else None,
            share_kab=ratio(dtot, disabled) if (dtot is not None and disabled) else None,
        ))
    valid_dis = [it for it in dis_items if it['dtot'] is not None]
    dis_by_count = sorted(valid_dis, key=lambda it: (-it['dtot'], it['name']))
    dis_by_rate = sorted([it for it in valid_dis if it['share_pop'] is not None], key=lambda it: (-it['share_pop'], -it['dtot'], it['name']))
    zero_dis_regions = [it['name'].title() for it in valid_dis if it['dtot'] == 0]
    readiness = result.get('readiness') or {}
    tms_scr = result.get('tms_screening') or {}
    tps_cap = result.get('tps_capacity') or {}
    r_status = readiness.get('status') or ('Perlu cek ulang' if (differences or incomplete) else 'Data cocok · 0 selisih')
    r_level = readiness.get('level') or ('danger' if (differences or incomplete) else 'ok')

    if selected_sections == {'lembar_pleno'}:
        drivers = result.get('drivers') or {}
        r_status = readiness.get('status') or ('Perlu cek ulang' if (differences or incomplete) else 'Siap pleno')
        r_level = readiness.get('level') or ('danger' if (differences or incomplete) else 'ok')
        driver_text = drivers.get('headline') or (
            ('Pemilih bertambah '+fmt(net)+' orang' if net and net>0 else 'Pemilih berkurang '+fmt(abs(net))+' orang' if net else 'Jumlah pemilih tetap')
            + ' dari awal triwulan.'
        )
        pleno_head = (
            f'<div class="pleno-head"><div>{institution}'
            f'<h1 class="pleno-title">Lembar pleno pengawasan PDPB</h1>'
            f'<p class="pleno-sub">{escape(period)} · {mode} · {escape(archive_label)}</p></div>'
            f'<div class="readiness-pill {escape(r_level)}">Status: {escape(r_status)}</div></div>'
        )
        pop_lk, pop_pr = total("tot_lk","aktif"), total("tot_pr","aktif")
        pleno_hero = (
            f'<div class="pleno-hero">'
            f'<div class="lead-number'+(' incomplete' if population is None else '')+'">'+(fmt(population) if population is not None else 'Belum lengkap')
            +f'<span>pemilih aktif (L {fmt(pop_lk)} · {percent(ratio(pop_lk, population), 1)}, P {fmt(pop_pr)} · {percent(ratio(pop_pr, population), 1)})</span></div>'
            f'<p class="pleno-answer"><b>Inti periode ini:</b> {escape(driver_text)} {escape(matching)}</p></div>'
        )
        pleno_strip = '<dl class="summary-strip">'+''.join(f'<div class="metric-{kind}"><dt>{label}</dt><dd>{fmt(val)}</dd></div>' for kind,label,val in
            [('addition','Pemilih baru',new),('removal','Dicoret (TMS)',removed),('correction','Perbaikan data',total('tot_ubah','baru_ubah')),('information','Jumlah TPS',total('tot_tps','aktif'))])+'</dl>'
        pleno_points = _build_key_points(
            st, regions, available=available, total=total, population=population,
            new=new, removed=removed, gross=gross, net=net, disabled=disabled,
            reasons=reasons, differences=differences, result=result, max_items=3,
            scope_label=scope_l, unit_label=unit_l,
        )
        pleno_findings = '<h2>Poin kunci pergerakan data</h2><ol class="findings">' + ''.join(
            f'<li><b>{escape(lbl)}:</b> {body}</li>' for lbl, body in pleno_points
        ) + '</ol>'
        samp_total = (result.get('sampling_plan') or {}).get('total_samples', 120)
        dec_rows = [
            ['1. Pencocokan Form A',
             f'Minta klarifikasi KPU atas selisih {unit_l} sebelum penetapan.' if differences else f'Terima hasil pencocokan Form A dan Sidalih (seluruh {unit_l} cocok).',
             'Rapat pleno'],
            ['2. Uji petik lapangan',
             f'Tetapkan target {fmt(samp_total)} sampel berstrata dengan fokus awal di {names or f"seluruh {unit_l}"}.',
             'Tim pengawasan'],
            ['3. Saran perbaikan',
             'Kirim saran perbaikan tertulis terkait bukti TMS, pemilih baru, dan layanan TPS.' if (differences or readiness.get('cautions')) else 'Catat hasil pengawasan pada arsip final untuk pembanding triwulan depan.',
             actor],
        ]
        pleno_decisions = '<h2>Keputusan rapat pleno yang dibutuhkan</h2>' + table('keputusan-pleno', ['Agenda', 'Usulan keputusan', 'Pelaksana'], dec_rows, widths=[22, 58, 20], text=True)
        pleno_sig = f'<section class="signature"><p>{escape(sig_city)}, {date_text(now)}</p><b>{escape(inst_upper)}</b><div class="sign-space"></div><p>{division_html}</p></section>'
        pleno_disc = f'<aside class="report-disclaimer"><h3>Catatan:</h3><p>{escape(disclaimer_text)}</p><p>(Dicetak pada tanggal: {stamp}).</p></aside>'
        pleno_foot = f'<div class="pleno-foot">{pleno_disc}{pleno_sig}</div>'
        pleno_body = (
            pleno_head + f'<div class="pleno-grid"><div>{pleno_hero}{pleno_strip}</div><div>{pleno_findings}{pleno_decisions}</div></div>' + pleno_foot
            if visual else pleno_head + pleno_hero + pleno_strip + pleno_findings + pleno_decisions + pleno_foot
        )
        sheet('Lembar pleno (1 halaman)', pleno_body, 'pleno-brief')
    elif selected_sections == {'ringkasan_1_hal'}:
        pop_lk, pop_pr = total('tot_lk', 'aktif'), total('tot_pr', 'aktif')
        net_pct = percent(ratio(net, st.get('tot_c3')), 2, signed=True) if (net is not None and st.get('tot_c3')) else None
        if net and net > 0:
            net_headline = f'naik {fmt(net)}' + (f' ({net_pct})' if net_pct else '')
        elif net and net < 0:
            net_headline = f'turun {fmt(abs(net))}' + (f' ({net_pct})' if net_pct else '')
        elif net == 0:
            net_headline = 'tetap'
        else:
            net_headline = 'belum lengkap'
        cocok_short = (f'ada {len(differences)} {unit_l} berselisih' if differences
                       else 'data belum lengkap' if incomplete
                       else f'{len(regions)} {unit_l} cocok')
        badge_cls = ' warn' if (differences or incomplete) else ''
        badge_txt = (f'Perlu cek ulang · {len(differences)} selisih' if differences
                     else 'Sebagian data belum lengkap' if incomplete
                     else f'Data cocok · {len(regions)} {unit_l}')

        top_tms_lbl = reasons[0][0] if reasons else 'Tidak ada TMS'
        top_tms_pct = percent(ratio(reasons[0][1], removed), 1) if (reasons and removed) else '—'
        top_dis_lbl = non_zero_cats[0][0] if non_zero_cats else 'Nihil'
        top_dis_pct = percent(ratio(non_zero_cats[0][1], disabled), 1) if (non_zero_cats and disabled) else '—'

        baru_ranked_1 = sorted(
            [(n, r.get('total_baru')) for n, r in regions if available(n, 'baru_ubah') and r.get('total_baru') is not None],
            key=lambda kv: (-kv[1], kv[0]),
        )
        top_baru_note = (f'{baru_ranked_1[0][0].title()} tertinggi ({fmt(baru_ranked_1[0][1])})'
                         if baru_ranked_1 and baru_ranked_1[0][1] > 0 else 'Belum ada pemilih baru')

        banner = (
            f'<header class="tldr-banner">'
            f'<div class="tldr-head-top">'
            f'<div class="tldr-logo-row">'
            f'<img src="{logo_uri}" alt="Logo Bawaslu RI">'
            f'<div class="tldr-inst-text"><span>Badan Pengawas Pemilihan Umum</span><strong>{escape(inst_line2)}</strong></div>'
            f'</div>'
            f'<div class="tldr-meta">'
            f'<span class="tldr-period-pill">{escape(period)} · {escape(archive_label)}</span>'
            f'<span class="tldr-badge{badge_cls}">{escape(badge_txt)}</span>'
            f'</div>'
            f'</div>'
            f'<div class="tldr-kicker">RINGKASAN EKSEKUTIF 1 HALAMAN</div>'
            f'<h1 class="tldr-headline">Pemilih aktif {escape(scope_l)} {fmt(population) if population is not None else "belum lengkap"} '
            f'({net_headline}); seluruh data {escape(cocok_short)}.</h1>'
            f'</header>'
        )

        kpis = (
            '<dl class="tldr-kpis">'
            f'<div class="tldr-kpi"><dt>Pemilih Aktif</dt><dd>{fmt(population)}</dd><small>L {fmt(pop_lk)} · P {fmt(pop_pr)}</small></div>'
            f'<div class="tldr-kpi add"><dt>Pemilih Baru</dt><dd>{("+" + fmt(new)) if new is not None else "—"}</dd><small>{escape(top_baru_note)}</small></div>'
            f'<div class="tldr-kpi rem"><dt>Dicoret (TMS)</dt><dd>{("−" + fmt(removed)) if removed is not None else "—"}</dd><small>{escape(top_tms_lbl)} ({top_tms_pct})</small></div>'
            f'<div class="tldr-kpi"><dt>Disabilitas</dt><dd>{fmt(disabled)}</dd><small>Ragam {escape(top_dis_lbl.lower())} {top_dis_pct}</small></div>'
            f'<div class="tldr-kpi"><dt>Rata-rata / TPS</dt><dd>{avg_txt}</dd><small>{pemilu_over} {escape(unit_short)} &gt;300 · {pilkada_over} {escape(unit_short)} &gt;500</small></div>'
            '</dl>'
        )

        up_regs = sorted([(n, r.get('net_growth', 0)) for n, r in regions
                          if available(n, 'baru_ubah') and available(n, 'tms') and r.get('net_growth', 0) > 0], key=lambda x: -x[1])
        dn_regs = sorted([(n, r.get('net_growth', 0)) for n, r in regions
                          if available(n, 'baru_ubah') and available(n, 'tms') and r.get('net_growth', 0) < 0], key=lambda x: x[1])
        if net is not None:
            dir_bits = []
            if up_regs:
                dir_bits.append(f'{up_regs[0][0].title()} naik tertinggi (+{fmt(up_regs[0][1])})')
            if dn_regs:
                dir_bits.append(f'{dn_regs[0][0].title()} turun terdalam (−{fmt(abs(dn_regs[0][1]))})')
            net_dir_txt = f'Bersih {signed(net)} pemilih.' + ((' ' + '; '.join(dir_bits) + '.') if dir_bits else '')
        else:
            net_dir_txt = 'Perubahan bersih belum lengkap.'
        card1 = (
            '<div class="tldr-card"><h3>Kecocokan Data &amp; Arah Perubahan</h3>'
            f'<p>{escape(matching)} {escape(net_dir_txt)}</p></div>'
        )

        zm_cnt = tms_scr.get('zero_mortality_count', 0)
        tms_fact = (f'TMS sebanyak {fmt(removed)} orang, dominan {top_tms_lbl.lower()} ({top_tms_pct}).'
                    if removed else 'Tidak ada pemilih dicoret (TMS) tercatat.' if removed == 0
                    else 'Data TMS belum lengkap.')
        if zm_cnt:
            tms_fact += f' {zm_cnt} {unit_l} ≥3.000 pemilih mencatat 0 kematian.'
        new_lk_f, new_pr_f = total('tot_baru_lk', 'baru_ubah'), total('tot_baru_pr', 'baru_ubah')
        g_ok_f = bool(new and new_lk_f is not None and new_pr_f is not None and new_lk_f + new_pr_f == new)
        baru_fact = (f'Pemilih baru {fmt(new)} orang (L {fmt(new_lk_f)} · P {fmt(new_pr_f)}).' if g_ok_f
                     else f'Pemilih baru {fmt(new)} orang.' if new is not None else 'Data pemilih baru belum lengkap.')
        card2 = (
            '<div class="tldr-card"><h3>Pencoretan (TMS) &amp; Pemilih Baru</h3>'
            f'<p>{escape(tms_fact)} {escape(baru_fact)}</p></div>'
        )

        # Card 3: Prioritaskan Pemilih Disabilitas terlebih dahulu, baru Kepadatan TPS
        if disabled is not None and dis_by_count:
            top_d_txt = ', '.join(f'{it["name"].title()} ({fmt(it["dtot"])})' for it in dis_by_count[:3] if (it['dtot'] or 0) > 0)
            top_d_share = percent(ratio(sum(it['dtot'] for it in dis_by_count[:3] if it['dtot']), disabled), 1) if disabled else '—'
            dis_fact = f'{fmt(disabled)} pemilih disabilitas ({percent(dis_pop_pct, 2)}); terbanyak di {top_d_txt} ({top_d_share}), dominan ragam {top_dis_lbl.lower()}.'
        else:
            dis_fact = 'Data pemilih disabilitas belum lengkap.'
        if max_row and min_row:
            tps_fact = (f'Rata-rata {avg_txt} pemilih/TPS; {pilkada_over} {unit_l} >500 dan {pemilu_over} {unit_l} >300 '
                        f'(terpadat {max_row["name"].title()} {decimal(max_row["avg"], 1)}/TPS).')
        else:
            tps_fact = f'Rata-rata kepadatan TPS: {avg_txt}/TPS.'
        card3 = (
            '<div class="tldr-card"><h3>Disabilitas &amp; Kepadatan TPS</h3>'
            f'<p>{escape(dis_fact)} {escape(tps_fact)}</p></div>'
        )

        vol_top3 = sorted(
            [(n, r['gross_mutasi']) for n, r in vol.items() if available(n, 'tms') and available(n, 'baru_ubah')],
            key=lambda kv: (-kv[1], kv[0]),
        )[:3]
        if vol_top3 and gross:
            v_names = ', '.join(f'{n.title()} ({fmt(v)})' for n, v in vol_top3)
            v_share = percent(ratio(sum(v for _, v in vol_top3), gross), 1)
            card4_txt = f'Sebanyak {v_share} dari {fmt(gross)} total mutasi (Baru + TMS) terpusat di {v_names}.'
        else:
            card4_txt = 'Ringkasan konsentrasi mutasi wilayah belum dapat dihitung dari data yang tersedia.'
        card4 = (
            '<div class="tldr-card"><h3>Wilayah Mutasi Tertinggi</h3>'
            f'<p>{escape(card4_txt)}</p></div>'
        )

        # Compact Region Table
        sorted_regs = sorted(regions, key=lambda kv: (-(kv[1].get('total_kpu') or 0), kv[0]))
        tldr_rows_html = []
        for rname, row in sorted_regs:
            ok_a = available(rname, 'aktif')
            ok_b = available(rname, 'baru_ubah')
            ok_t = available(rname, 'tms')
            akt = row.get('total_kpu') if ok_a else None
            bru = row.get('total_baru') if ok_b else None
            tms_v = row.get('tms_sum') if ok_t else None
            net_v = (bru - tms_v) if (bru is not None and tms_v is not None) else None
            tps_v = row.get('tps') if ok_a else None
            per_tps = (akt / tps_v) if (akt is not None and tps_v) else None
            net_cls = 'add' if (net_v or 0) > 0 else ('rem' if (net_v or 0) < 0 else '')
            net_str = signed(net_v) if net_v is not None else '—'
            tps_cls = 'rem' if (per_tps is not None and per_tps > 500) else ''
            tldr_rows_html.append(
                '<tr>'
                f'<td>{escape(rname.title())}</td>'
                f'<td><b>{fmt(akt)}</b></td>'
                f'<td class="add">{("+" + fmt(bru)) if bru is not None else "—"}</td>'
                f'<td class="rem">{("−" + fmt(tms_v)) if tms_v is not None else "—"}</td>'
                f'<td class="{net_cls}">{escape(net_str)}</td>'
                f'<td class="{tps_cls}">{decimal(per_tps, 1) if per_tps is not None else "—"}</td>'
                '</tr>'
            )
        tot_cls = 'add' if (net or 0) > 0 else ('rem' if (net or 0) < 0 else '')
        compact_cls = ' compact' if len(sorted_regs) > 13 else ''
        tldr_table = (
            f'<div><div class="tldr-subhdr">Rekap Per {escape(unit_label)} ({len(sorted_regs)} {escape(unit_label)})</div>'
            f'<table class="tldr-table{compact_cls}"><thead><tr>'
            f'<th>{escape(unit_label)}</th><th>Aktif</th><th>Baru</th><th>TMS</th><th>Bersih</th><th>/TPS</th>'
            f'</tr></thead><tbody>{"".join(tldr_rows_html)}</tbody>'
            f'<tfoot><tr><td>{escape(scope_label)}</td><td>{fmt(population)}</td>'
            f'<td class="add">{("+" + fmt(new)) if new is not None else "—"}</td>'
            f'<td class="rem">{("−" + fmt(removed)) if removed is not None else "—"}</td>'
            f'<td class="{tot_cls}">{escape(signed(net) if net is not None else "—")}</td>'
            f'<td>{avg_txt}</td></tr></tfoot></table></div>'
        )

        # Inline mini SVGs (TMS & Disabilitas)
        tms_bars_top = reasons[:3]
        if len(reasons) > 3:
            tms_bars_top.append(('Lainnya', sum(v for _, v in reasons[3:])))
        tms_max = max((v for _, v in tms_bars_top), default=1) or 1
        tms_svg_rows = []
        for idx, (lbl, val) in enumerate(tms_bars_top):
            y = 4 + idx * 24
            pct_v = ratio(val, removed)
            w = (val / tms_max) * 136
            col = TMS_COLORS_MAP.get(lbl, '#64748B')
            tms_svg_rows.append(
                f'<text x="0" y="{y + 12}" font-size="11.2" fill="#142136">{escape(lbl)}</text>'
                f'<rect x="106" y="{y + 1}" width="136" height="12" rx="2.5" fill="#F1F5F9"/>'
                f'<rect x="106" y="{y + 1}" width="{w:.1f}" height="12" rx="2.5" fill="{col}"/>'
                f'<text x="250" y="{y + 12}" font-size="11.2" font-weight="700" fill="#142136">{fmt(val)}</text>'
                f'<text x="304" y="{y + 12}" font-size="10.8" fill="#475569">{percent(pct_v, 1)}</text>'
            )
        tms_strip = composition_strip(tms_bars_top, removed, TMS_COLORS_MAP, compact=True)
        tms_svg_h = max(34, 6 + len(tms_bars_top) * 24)
        tms_svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 {tms_svg_h}" style="width:100%;height:auto;display:block">'
                   + (''.join(tms_svg_rows) if tms_svg_rows else '<text x="0" y="18" font-size="11.5" fill="#64748B">Tidak ada catatan TMS</text>')
                   + '</svg>')

        dis_cols_map = {'Fisik': '#1B365D', 'Intelektual': '#6D28D9', 'Mental': '#0F766E', 'Wicara': '#B45309', 'Rungu': '#0284C7', 'Netra': '#475569'}
        dis_max = max((v for _, v in cat_ranked if v is not None), default=1) or 1
        dis_svg_rows = []
        for idx, (lbl, val) in enumerate(cat_ranked):
            y = 4 + idx * 22
            pct_v = ratio(val, disabled)
            w = (val / dis_max) * 136 if val else 0
            col = dis_cols_map.get(lbl, '#475569')
            dis_svg_rows.append(
                f'<text x="0" y="{y + 11}" font-size="11.2" fill="#142136">{escape(lbl)}</text>'
                f'<rect x="106" y="{y + 1}" width="136" height="11" rx="2.5" fill="#F1F5F9"/>'
                f'<rect x="106" y="{y + 1}" width="{w:.1f}" height="11" rx="2.5" fill="{col}"/>'
                f'<text x="250" y="{y + 11}" font-size="11.2" font-weight="700" fill="#142136">{fmt(val)}</text>'
                f'<text x="304" y="{y + 11}" font-size="10.8" fill="#475569">{percent(pct_v, 1)}</text>'
            )
        dis_svg_h = max(34, 6 + len(cat_ranked) * 22)
        dis_svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 {dis_svg_h}" style="width:100%;height:auto;display:block">'
                   + (''.join(dis_svg_rows) if dis_svg_rows else '<text x="0" y="18" font-size="11.5" fill="#64748B">Data disabilitas belum lengkap</text>')
                   + '</svg>')

        vis_stack = (
            '<div class="tldr-vis-stack">'
            '<div class="tldr-box"><div class="tldr-subhdr">Neraca Pergerakan Data</div>'
            '<div class="tldr-eq">'
            f'<div><b>{fmt(st.get("tot_c3"))}</b><span>Awal</span></div><i>−</i>'
            f'<div class="rem"><b>{fmt(removed)}</b><span>TMS</span></div><i>+</i>'
            f'<div class="add"><b>{fmt(new)}</b><span>Baru</span></div><i>=</i>'
            f'<div><b>{fmt(st.get("tot_hasil") if gross is not None else None)}</b><span>Hasil Hitung</span></div>'
            '</div></div>'
            f'<div class="tldr-box"><div class="tldr-subhdr">Komposisi Pencoretan (TMS)</div>{tms_strip}{tms_svg}</div>'
            f'<div class="tldr-box"><div class="tldr-subhdr">Ragam Pemilih Disabilitas</div>{dis_svg}</div>'
            '</div>'
        )
        tldr_cards = f'<section class="tldr-cards">{card1}{card2}{card3}{card4}</section>'
        tldr_main = (
            f'<div class="tldr-layout-main">{tldr_cards}<section class="tldr-body-grid">{tldr_table}{vis_stack}</section></div>'
            if visual else f'{tldr_cards}<section class="tldr-body-grid">{tldr_table}{vis_stack}</section>'
        )
        sheet('Ringkasan 1 halaman', banner + kpis + tldr_main, 'tldr-page')
    else:
        cover = institution+'<h1 class="cover-title">Laporan pengawasan<br>data pemilih berkelanjutan</h1>'+f'<p class="period">{escape(period)} · {mode}</p>'
        if design=='formal':
            cover += '<dl class="formal-record">'+''.join(f'<div><dt>{label}</dt><dd>{escape(str(val))}</dd></div>' for label,val in
                [('Periode',period),('Status arsip',archive_label),('Cakupan',f'{len(regions)} {unit_l}'),('Konteks',mode)])+'</dl>'
        pop_lk, pop_pr = total("tot_lk","aktif"), total("tot_pr","aktif")
        lead = f'<div class="lead-number'+(' incomplete' if population is None else '')+'">'+(fmt(population) if population is not None else 'Belum lengkap')+f'<span>pemilih aktif di Sidalih (Laki-laki {fmt(pop_lk)} · {percent(ratio(pop_lk, population), 1)}, Perempuan {fmt(pop_pr)} · {percent(ratio(pop_pr, population), 1)})</span></div>'
        net_pct = percent(ratio(net, st.get('tot_c3')), 2, signed=True) if (net is not None and st.get('tot_c3')) else None
        pct_part = f' ({net_pct})' if net_pct else ''
        change = (f'Pemilih bertambah {fmt(net)} orang{pct_part}' if net and net > 0
                  else f'Pemilih berkurang {fmt(abs(net))} orang{pct_part}' if net
                  else 'Jumlah pemilih tetap' if net == 0
                  else 'Perubahan jumlah belum dapat dipastikan')
        cover_matching = f'Ada {len(differences)} {unit_l} dengan selisih jumlah antara Form A dan Sidalih.' if differences else matching
        explanation = f'<p class="cover-summary">{change} dari awal triwulan. {escape(cover_matching)}</p>'
        strip = '<dl class="summary-strip">'+''.join(f'<div class="metric-{kind}"><dt>{label}</dt><dd>{fmt(val)}</dd></div>' for kind,label,val in
            [('addition','Pemilih baru',new),('removal','Dicoret (TMS)',removed),('correction','Perbaikan data',total('tot_ubah','baru_ubah')),('information','Jumlah TPS',total('tot_tps','aktif'))])+'</dl>'
        cover_points = _build_key_points(
            st, regions, available=available, total=total, population=population,
            new=new, removed=removed, gross=gross, net=net, disabled=disabled,
            reasons=reasons, differences=differences, result=result,
            max_items=3 if incomplete else 4,
            scope_label=scope_l, unit_label=unit_l,
        )
        findings = '<h2>Poin kunci pergerakan data</h2><ol class="findings">' + ''.join(
            f'<li><b>{escape(lbl)}:</b> {body}</li>' for lbl, body in cover_points
        ) + '</ol>'
        scope = note(
            'Tentang data laporan',
            f'{escape(archive_label)} · {escape(period)}. Ringkasan disusun dari rekap jumlah Sidalih tanpa data identitas perorangan untuk menggambarkan pergerakan pemilih tingkat {escape(scope_l)} dan {escape(unit_l)}.',
        )
        cover += split(lead+explanation+strip,findings+scope,'cover-split') if visual else ('<div class="formal-summary">'+lead+explanation+'</div>' if design=='formal' else lead+explanation)+strip+findings+scope
        if incomplete:
            cover += note('Data belum lengkap','Sebagian baris belum tersedia atau gagal dibaca. Tanda — menunjukkan data yang belum dapat dipastikan. Periksa rincian kelengkapan data sebelum menarik kesimpulan.')
        sheet('Ringkasan laporan',cover,'cover')

    actions = list(dict.fromkeys(plain(r['action']) for r in priorities))
    history = sorted(history,key=lambda item:quarter(item) if quarter(item) is not None else -1)[-8:]

    # Bagian 01: Kecocokan & Integritas Data
    div1_items = []
    if 'pencocokan' in selected_sections:
        div1_items.append('Pencocokan Form A dan Sidalih')
    if selected_sections not in ({'lembar_pleno'}, {'ringkasan_1_hal'}) and quality:
        div1_items.append('Rincian kelengkapan data')
    if include_dividers and div1_items:
        divider_sheet(
            '01',
            'Kecocokan & Integritas Data',
            'Seluruh pemilih aktif dicocokkan langsung terhadap hitungan awal, penambahan, dan pencoretan tiap wilayah.',
            f'{len(differences)} {unit_l}' if differences else '0 selisih',
            'Selisih Form A vs Sidalih',
            fmt(population),
            'Pemilih aktif Sidalih',
            div1_items,
        )

    # 1. Pencocokan Form A dan Sidalih
    if 'pencocokan' in selected_sections:
        body = heading('Pencocokan Form A dan Sidalih',f'{matching} Hasil hitung berasal dari pemilih awal dikurangi TMS lalu ditambah pemilih baru di tiap {unit_l}.')
        flow = '<div class="equation">'+''.join((f'<i>{sign}</i>' if sign else '')+f'<div class="metric-{kind}"><b>{fmt(val)}</b><span>{label}</span></div>' for sign,kind,val,label in
            [('', 'information',st['tot_c3'],'Pemilih awal'),('−','removal',removed,'TMS (−)' if visual else 'TMS'),('+','addition',new,'Pemilih baru (+)' if visual else 'Pemilih baru'),('=','information',st['tot_hasil'] if gross is not None else None,'Hasil hitung')])+'</div>'
        flow += f'<p class="result-line">Sidalih <b>{fmt(population)}</b> · Selisih <b>{signed(st["tot_diff"]) if not incomplete else "—"}</b></p>'
        recon = f'<h2>Hasil pencocokan seluruh {escape(unit_l)}</h2>'+table('pencocokan',[unit_label,'Awal','TMS −','Baru +','Hasil hitung','Sidalih','Selisih'],
            [[n.title(),fmt(r['c3']),fmt(value(n,r,'tms_sum','tms')),fmt(value(n,r,'total_baru','baru_ubah')),fmt(r['hasil_form_a']) if all(available(n,g) for g in ('tms','baru_ubah')) else '—',fmt(value(n,r,'total_kpu','aktif')),signed(r['diff']) if all(available(n,g) for g in ('aktif','tms','baru_ubah')) else '—'] for n,r in regions],
            total=[scope_label,fmt(st['tot_c3']),fmt(removed),fmt(new),fmt(st['tot_hasil']) if gross is not None else '—',fmt(population),signed(st['tot_diff']) if not incomplete else '—'],first=24,kinds={2:'removal',3:'addition'})
        outcome = note('Hasil pencocokan',escape(matching))
        sheet('Pencocokan jumlah',body+(split(recon,flow+outcome,'reconciliation-split') if visual else flow+recon+outcome))

    # Bukti kelengkapan data (kondisional jika ada data kurang atau tidak cocok)
    if selected_sections not in ({'lembar_pleno'}, {'ringkasan_1_hal'}) and quality:
        sheet('Rincian kelengkapan data',heading('Rincian kelengkapan dan kecocokan data')+table('quality',['Status',unit_label,'Pemeriksaan','Rincian'],
            [[plain(r[k]) for k in ('status','region','check','detail')] for r in quality],widths=[14,20,22,44],text=True)+note('Batas pemeriksaan','Data belum lengkap tidak dianggap nol. Cocokkan setiap catatan dengan berkas sumber.'))

    # Bagian 02: Dinamika Mutasi & Pencoretan
    div2_items = []
    if 'tms' in selected_sections:
        div2_items.append('Penyebab pencoretan pemilih (TMS)')
    if 'perubahan' in selected_sections:
        div2_items.append('Rincian perubahan tiap wilayah')
    if 'pemilih_baru' in selected_sections:
        div2_items.append('Pemilih baru: komposisi dan sebaran')
    if include_dividers and div2_items:
        divider_sheet(
            '02',
            'Dinamika Mutasi & Pencoretan',
            'Rincian penambahan, perbaikan data, dan sebab pencoretan pemilih menunjukkan titik konsentrasi perubahan.',
            f'+{fmt(new)}' if new is not None else '—',
            'Pemilih baru tercatat',
            f'−{fmt(removed)}' if removed is not None else '—',
            'Pemilih dicoret (TMS)',
            div2_items,
        )

    # 2. Penyebab pencoretan pemilih (TMS)
    if 'tms' in selected_sections:
        if reasons and removed:
            tms_intro = f'Tercatat {fmt(removed)} pemilih dicoret (TMS), paling banyak karena {reasons[0][0].lower()} ({fmt(reasons[0][1])} orang atau {percent(ratio(reasons[0][1], removed), 1)}).'
        else:
            tms_intro = f'Tercatat {fmt(removed)} pemilih dicoret (TMS) pada periode ini.'
        if tms_scr.get('zero_mortality_count'):
            tms_intro += f' Skrining kewajaran: {tms_scr["zero_mortality_count"]} {unit_l} berpenduduk ≥3.000 tercatat 0 kematian dan perlu dicek di lapangan.'
        else:
            tms_intro += ' Fokuskan pengecekan lapangan pada bukti kategori terbesar.'
        body = heading('Penyebab pencoretan pemilih (TMS)',tms_intro)
        chart_reasons = reasons if removed is not None else []
        left = composition_strip(chart_reasons, removed, TMS_COLORS_MAP) + bars(
            'alasan-tms',
            [r[0] for r in chart_reasons],
            [r[1] for r in chart_reasons],
            visual=visual,
            rates=[ratio(r[1], removed) for r in chart_reasons],
            colors=[TMS_COLORS_MAP.get(r[0], '#64748B') for r in chart_reasons],
            row=35,
        )
        zero_reasons = [name.lower() for name,v in zip(TMS_NAMES,st['tot_tms_cats'][:8]) if v==0]
        left += '<p class="caption">'+(f'Kategori yang tercatat nol: {escape(", ".join(zero_reasons))}. ' if zero_reasons and removed is not None else '')+'Kategori ganda perlu dicek ulang terhadap bukti identitas.</p>'
        reason_lookup = {r['region']:r for r in result.get('reasons',[])}
        tms_ranked = sorted(
            regions,
            key=lambda item: (
                -(value(item[0], item[1], 'tms_sum', 'tms')
                  if value(item[0], item[1], 'tms_sum', 'tms') is not None else -1),
                item[0],
            ),
        )
        reason_rows = []
        for name,row in tms_ranked:
            found = reason_lookup.get(name)
            cats = row['tms_list'][:8]
            peak = max(cats,default=0)
            cause = ', '.join(TMS_NAMES[i] for i,v in enumerate(cats) if v==peak and v>0) or 'Tidak ada TMS'
            reason_rows.append([name.title(),fmt(value(name,row,'tms_sum','tms')),plain(found['cause']) if found else cause,
                fmt(found['count'] if found else peak if available(name,'tms') else None),percent(found['share'] if found else ratio(peak,value(name,row,'tms_sum','tms')))])
        right = f'<h2>Penyebab terbesar di tiap {escape(unit_l)}</h2>'+table('tms-kecamatan',[unit_label,'Total TMS','Penyebab utama','Jumlah',f'% dari TMS {unit_short}'],reason_rows,
            widths=[26,12,25,13,24] if visual else [27,12,25,13,23],kinds={1:'removal',3:'removal'})
        proof = note('Bukti yang perlu dicek',f'Minta sampel surat keterangan kematian, dokumen pindah alamat, dan bukti pencoretan ganda di {escape(unit_l)} dengan jumlah TMS tertinggi.')
        sheet('Penyebab TMS',body+(split(left+proof,right,'reasons-split') if visual else left+right+proof))

    # 3. Rincian perubahan tiap wilayah
    if 'perubahan' in selected_sections:
        rank = sorted(
            vol.items(),
            key=lambda item: (
                -(item[1]['gross_mutasi']
                  if available(item[0], 'tms') and available(item[0], 'baru_ubah') else -1),
                -item[1]['churn_rate'],
                item[0],
            ),
        )
        top3_vol = rank[:3]
        top3_share = ratio(sum(r['gross_mutasi'] for _, r in top3_vol), gross)
        if top3_vol and gross and top3_share is not None:
            top3_names = ', '.join(n.title() for n, _ in top3_vol)
            perubahan_intro = f'Tiga {unit_l} dengan mutasi terbesar ({top3_names}) mencakup {percent(top3_share, 1)} dari {fmt(gross)} total mutasi {scope_l}, dengan perubahan bersih {signed(net)} pemilih. Perbaikan data dihitung terpisah.'
        else:
            perubahan_intro = 'Perbaikan data dihitung terpisah dari penambahan dan pencoretan.'
        body = heading('Rincian perubahan tiap wilayah',perubahan_intro)
        first = '<h2>Penambahan, pencoretan, dan perbaikan</h2>'+table('perubahan',[unit_label,'Pemilih kini','Baru','TMS','Perbaikan','Baru + TMS','% dari pemilih kini'],
            [[n.title(),fmt(r['aktif']) if available(n,'aktif') else '—',fmt(r['baru']) if available(n,'baru_ubah') else '—',fmt(r['tms']) if available(n,'tms') else '—',fmt(r['ubah']) if available(n,'baru_ubah') else '—',fmt(r['gross_mutasi']) if available(n,'tms') and available(n,'baru_ubah') else '—',percent(r['churn_rate']) if all(available(n,g) for g in ('aktif','tms','baru_ubah')) else '—'] for n,r in rank],
            total=[scope_label,fmt(population),fmt(new),fmt(removed),fmt(total('tot_ubah','baru_ubah')),fmt(gross),percent(ratio(gross,population))],kinds={2:'addition',3:'removal'})
        growth_rank = sorted(
            vol.items(),
            key=lambda item: (
                0 if available(item[0], 'tms') and available(item[0], 'baru_ubah') else 1,
                -(item[1]['delta_aktif']
                  if available(item[0], 'tms') and available(item[0], 'baru_ubah') else 0),
                item[0],
            ),
        )
        second = '<h2>Perubahan bersih dari jumlah awal</h2>'+table('pertumbuhan',[unit_label,'Pemilih awal','Naik / turun','% dari awal','Arah mutasi'],
            [[n.title(),fmt(r['aktif_prev']),signed(r['delta_aktif']) if available(n,'tms') and available(n,'baru_ubah') else '—',percent(r['net_growth_pct']) if all(available(n,g) for g in ('aktif','tms','baru_ubah')) else '—',GROUPS.get(r['q_code'],'Stabil') if all(available(n,g) for g in ('aktif','tms','baru_ubah')) else 'Belum lengkap'] for n,r in growth_rank],
            total=[scope_label,fmt(st['tot_c3']),signed(net),percent(ratio(net,st['tot_c3'])),'—'],widths=[24,18,16,16,26])
        captions = ''
        sheet('Rincian perubahan',body+split(first,second,'changes-split')+captions,'dense')

    # 3b. Pemilih baru: komposisi jenis kelamin dan sebaran antarwilayah
    if 'pemilih_baru' in selected_sections:
        new_lk, new_pr = total('tot_baru_lk', 'baru_ubah'), total('tot_baru_pr', 'baru_ubah')
        gender_ok = new is not None and new_lk is not None and new_pr is not None and new_lk + new_pr == new
        lk_pct, pr_pct = (ratio(new_lk, new), ratio(new_pr, new)) if gender_ok else (None, None)
        pop_pr_pct = ratio(total('tot_pr', 'aktif'), population)
        baru_items = []
        for name, row in regions:
            ok_b = available(name, 'baru_ubah')
            tb = row.get('total_baru') if ok_b else None
            lk, pr = row.get('baru_lk'), row.get('baru_pr')
            g_ok = bool(ok_b and lk is not None and pr is not None and lk + pr == tb)
            active = row.get('total_kpu') if available(name, 'aktif') else None
            baru_items.append(dict(
                name=name, total=tb, lk=lk if g_ok else None, pr=pr if g_ok else None,
                lk_pct=ratio(lk, tb) if g_ok and tb else None, pr_pct=ratio(pr, tb) if g_ok and tb else None,
                share=ratio(tb, new) if tb is not None and new else None,
                rate=ratio(tb, active) if tb is not None and active else None))
        valid_b = [it for it in baru_items if it['total'] is not None]
        by_total = sorted(valid_b, key=lambda it: (-it['total'], it['name']))
        by_rate_b = sorted([it for it in valid_b if it['rate'] is not None], key=lambda it: (-it['rate'], -it['total'], it['name']))
        g_items = sorted([it for it in valid_b if it['pr_pct'] is not None and it['total'] > 0], key=lambda it: (-it['pr_pct'], it['name']))

        if new is None:
            baru_intro = f'Sebagian data pemilih baru {unit_l} belum lengkap pada berkas sumber.'
        else:
            baru_intro = f'Tercatat {fmt(new)} pemilih baru'
            baru_intro += f', setara {percent(ratio(new, population), 2)} dari {fmt(population)} pemilih aktif {scope_l}.' if population else '.'
            if gender_ok:
                baru_intro += f' Laki-laki {fmt(new_lk)} orang ({percent(lk_pct, 1)}) dan perempuan {fmt(new_pr)} orang ({percent(pr_pct, 1)}).'
        body = heading('Pemilih baru: komposisi dan sebaran', baru_intro)
        strip_items = [
            ('addition', 'Pemilih baru', fmt(new)),
            ('information', 'Laki-laki', f'{fmt(new_lk)} ({percent(lk_pct, 1)})' if gender_ok else '—'),
            ('information', 'Perempuan', f'{fmt(new_pr)} ({percent(pr_pct, 1)})' if gender_ok else '—'),
            ('information', 'Dari pemilih aktif', percent(ratio(new, population), 2)),
        ]
        baru_strip = '<dl class="summary-strip">' + ''.join(
            f'<div class="metric-{kind}"><dt>{label}</dt><dd>{escape(str(val))}</dd></div>' for kind, label, val in strip_items) + '</dl>'
        act_lk, act_pr = total('tot_lk', 'aktif'), total('tot_pr', 'aktif')
        act_gender_ok = population is not None and act_lk is not None and act_pr is not None and (act_lk + act_pr) > 0
        ubah_tot = total('tot_ubah', 'baru_ubah')
        ubah_lk, ubah_pr = total('tot_ubah_lk', 'baru_ubah'), total('tot_ubah_pr', 'baru_ubah')
        ubah_gender_ok = bool(ubah_tot and ubah_lk is not None and ubah_pr is not None and ubah_lk + ubah_pr == ubah_tot)
        gender_groups = [
            ('Pemilih aktif', act_lk if act_gender_ok else None, act_pr if act_gender_ok else None),
            ('Pemilih baru', new_lk if gender_ok else None, new_pr if gender_ok else None),
        ]
        if ubah_gender_ok:
            gender_groups.append(('Perbaikan data', ubah_lk, ubah_pr))
        gender_chart = gender_stack_bars('gender-baru', gender_groups, visual=visual, row=29)
        gender_note = ''
        if gender_ok and pop_pr_pct is not None:
            gap = pr_pct - pop_pr_pct
            gender_note = (f'Perempuan {percent(pr_pct, 1)} dari pemilih baru, sedangkan pada pemilih aktif {percent(pop_pr_pct, 1)} '
                           f'(selisih {decimal(abs(gap), 1)} poin persentase).')
            if abs(gap) >= 5:
                gender_note += ' Selisih sebesar ini perlu dicermati saat uji petik dokumen pemilih baru.'
        if ubah_gender_ok:
            gender_note += f' Pada perbaikan data ({fmt(ubah_tot)} orang), perempuan tercatat {percent(ratio(ubah_pr, ubah_tot), 1)}.'
        if gender_note:
            gender_chart += f'<p class="caption">{escape(gender_note)}</p>'

        if by_total and new:
            top3_b = by_total[:3]
            b1 = (f"Tiga {escape(unit_l)} dengan pemilih baru terbanyak: {escape(', '.join(f'{it['name'].title()} ({fmt(it['total'])})' for it in top3_b))}, "
                  f"mencakup {percent(ratio(sum(it['total'] for it in top3_b), new), 1)} dari seluruh pemilih baru {escape(scope_l)}.")
        else:
            b1 = f'Sebaran pemilih baru antar{escape(unit_l)} belum dapat dihitung karena data belum lengkap atau tidak ada penambahan.'
        if len(g_items) >= 2:
            b2 = (f"Persentase perempuan tertinggi di {escape(g_items[0]['name'].title())} ({percent(g_items[0]['pr_pct'], 1)}) "
                  f"dan terendah di {escape(g_items[-1]['name'].title())} ({percent(g_items[-1]['pr_pct'], 1)}). "
                  f'Pada {escape(unit_l)} dengan angka kecil, persentase mudah berubah tajam.')
        else:
            b2 = f'Perbandingan laki-laki dan perempuan antar{escape(unit_l)} belum dapat disusun dari data yang tersedia.'
        if by_rate_b and by_rate_b[0]['total'] > 0:
            hi_b = by_rate_b[0]
            b3 = (f"Dibanding pemilih aktif di wilayahnya, penambahan tertinggi berada di {escape(hi_b['name'].title())} "
                  f"({percent(hi_b['rate'], 2)}; {escape(scope_l)} {percent(ratio(new, population), 2)}). Periksa dokumen KTP-el atau KK pemilih baru di wilayah ini lebih dahulu.")
        else:
            b3 = 'Persentase penambahan terhadap pemilih aktif belum dapat dihitung dari data yang tersedia.'
        baru_highlights = f'<h2>Sorotan pemilih baru</h2><ol class="findings compact-findings"><li>{b1}</li><li>{b2}</li><li>{b3}</li></ol>'
        baru_rows = [[it['name'].title(), fmt(it['total']), fmt(it['lk']), fmt(it['pr']), percent(it['lk_pct'], 1), percent(it['pr_pct'], 1),
                      percent(it['share'], 1), percent(it['rate'], 2)]
                     for it in sorted(baru_items, key=lambda it: (-(it['total'] if it['total'] is not None else -1), it['name']))]
        baru_total = [scope_label, fmt(new), fmt(new_lk) if gender_ok else '—', fmt(new_pr) if gender_ok else '—',
                      percent(lk_pct, 1), percent(pr_pct, 1), percent(100.0, 1) if new else '—', percent(ratio(new, population), 2)]
        baru_details = table('pemilih-baru', [unit_label, 'Baru', 'Laki-laki', 'Perempuan', '% Lk', '% Pr', '% dari total baru', '% dari pemilih kini'],
                             baru_rows, total=baru_total, widths=[22, 9, 11, 11, 9, 9, 14, 15], kinds={1: 'addition'})
        sheet('Pemilih baru', body + baru_strip + (split(gender_chart + baru_highlights, baru_details, 'services-split') if visual
                                                  else gender_chart + baru_highlights + baru_details), 'services')

    # Bagian 03: Inklusi Disabilitas & Kapasitas TPS
    div3_items = []
    if include_dividers:
        if 'disabilitas' in selected_sections:
            div3_items.append('Pemilih disabilitas dan akses layanan')
        if 'tps' in selected_sections:
            div3_items.append('Kepadatan TPS (Pemilu 300 & Pilkada 500)')
    if include_dividers and div3_items:
        top_dis_pct_str = percent(ratio(non_zero_cats[0][1], disabled), 1) if (non_zero_cats and disabled) else '—'
        top_dis_lbl_str = non_zero_cats[0][0].lower() if non_zero_cats else 'tidak ada'
        divider_sheet(
            '03',
            'Inklusi Disabilitas & Kapasitas TPS',
            'Pemetaan sebaran pemilih disabilitas dan kepadatan TPS memastikan kesiapan akses layanan di tiap wilayah.',
            fmt(disabled),
            f'Pemilih disabilitas ({top_dis_lbl_str} {top_dis_pct_str})',
            f'{avg_txt}/TPS',
            f'Rata-rata kepadatan ({pilkada_over} {unit_short} >500)',
            div3_items,
        )

    def emit_tps_section():
        if 'tps' not in selected_sections:
            return
        tps_intro = (
            f'Rata-rata {scope_l} {avg_txt} pemilih per TPS ({fmt(population)} pemilih pada {fmt(tot_tps)} TPS). '
            'Regulasi membatasi maksimal 300 pemilih per TPS untuk tahapan Pemilu dan 500 untuk Pilkada.'
        )
        if pilkada_over:
            tps_intro += f' Saat ini {pilkada_over} {unit_l} melampaui acuan Pilkada 500 (indikasi +{fmt(pilkada_extra)} TPS) dan {pemilu_over} {unit_l} melampaui acuan Pemilu 300 (indikasi +{fmt(pemilu_extra)} TPS).'
        elif pemilu_over:
            tps_intro += f' Seluruh {unit_l} di bawah acuan Pilkada 500, namun {pemilu_over} {unit_l} melampaui acuan Pemilu 300 (indikasi +{fmt(pemilu_extra)} TPS).'
        else:
            tps_intro += f' Seluruh {unit_l} berada pada kisaran aman di bawah acuan Pemilu 300 maupun Pilkada 500.'

        body = heading('Kepadatan TPS', tps_intro)
        tps_chart = bars(
            'kepadatan-tps',
            [it['name'].title() for it in tps_items],
            [it['bar_val'] for it in tps_items],
            visual=visual,
            statuses=[it['status'] for it in tps_items],
            colors=[it['color'] for it in tps_items],
            row=23,
        )
        tps_rows = [
            [
                it['name'].title(),
                fmt(it['active']),
                fmt(it['tps']),
                decimal(it['avg'], 1) if it['avg'] is not None else '—',
                ('Lebih (+' + fmt(it['p_extra']) + ' TPS)' if it['p_over'] else 'Sesuai') if it['p_over'] is not None else '—',
                ('Lebih (+' + fmt(it['k_extra']) + ' TPS)' if it['k_over'] else 'Sesuai') if it['k_over'] is not None else '—',
            ]
            for it in tps_items
        ]
        tps_total = [
            scope_label,
            fmt(population),
            fmt(tot_tps),
            decimal(county_avg, 1) if county_avg is not None else '—',
            f'{pemilu_over} {unit_short} (+{fmt(pemilu_extra)} TPS)' if pemilu_over else 'Seluruh sesuai',
            f'{pilkada_over} {unit_short} (+{fmt(pilkada_extra)} TPS)' if pilkada_over else 'Seluruh sesuai',
        ]
        tps_table = table(
            'kepadatan-tps',
            [unit_label, 'Pemilih aktif', 'TPS', 'Pemilih/TPS', 'Acuan Pemilu (300)', 'Acuan Pilkada (500)'],
            tps_rows,
            total=tps_total,
            widths=[24, 14, 8, 12, 21, 21],
        )
        range_note = (
            f"Kepadatan tertinggi di {escape(max_row['name'].title())} ({decimal(max_row['avg'], 1)}/TPS) "
            f"dan terendah di {escape(min_row['name'].title())} ({decimal(min_row['avg'], 1)}/TPS). "
            if max_row and min_row else ''
        )
        tps_note = note(
            'Sorotan kepadatan TPS',
            range_note + f'Angka menunjukkan rata-rata {escape(unit_l)}; rincian tiap TPS tetap perlu diperiksa.',
        )
        sheet('Kepadatan TPS', body + (split(tps_chart + tps_note, tps_table, 'tps-split') if visual else tps_chart + tps_table + tps_note), 'dense')

    def emit_disabilitas_section():
        if 'disabilitas' not in selected_sections:
            return
        if disabled is not None:
            dis_intro = f'Tercatat {fmt(disabled)} pemilih disabilitas ({percent(dis_pop_pct, 2)} dari {fmt(population)} pemilih aktif {scope_l}).'
            if non_zero_cats:
                top_cat, top_val = non_zero_cats[0]
                dis_intro += f' Jenis terbanyak adalah disabilitas {top_cat.lower()} sebanyak {fmt(top_val)} orang ({percent(ratio(top_val, disabled), 1)} dari total disabilitas).'
            else:
                dis_intro += ' Tidak ada pemilih disabilitas yang tercatat pada data ini.'
            if dis_by_count and dis_by_count[0]['dtot'] > 0:
                top_d = dis_by_count[0]
                dis_intro += f" {unit_label} dengan jumlah terbanyak adalah {top_d['name'].title()} ({fmt(top_d['dtot'])} orang atau {percent(top_d['share_kab'], 1)})."
        else:
            dis_intro = f'Sebagian data pemilih disabilitas {unit_l} belum lengkap pada berkas sumber.'

        body = heading('Pemilih disabilitas dan akses layanan', dis_intro)
        chart_dis = cat_ranked if disabled is not None else [(lbl, None) for lbl in dis_labels]
        chart = bars('jenis-disabilitas', [lbl for lbl, _ in chart_dis], [val for _, val in chart_dis],
                     visual=visual, rates=[ratio(val, disabled) for _, val in chart_dis], row=27)
        if zero_cats and disabled is not None:
            chart += f'<p class="caption">Kategori tercatat nol: {escape(", ".join(zero_cats))}.</p>'
        if dis_by_count and disabled:
            top3_d = dis_by_count[:3]
            top3_d_names = ', '.join(f"{it['name'].title()} ({fmt(it['dtot'])})" for it in top3_d)
            top3_d_share = percent(ratio(sum(it['dtot'] for it in top3_d), disabled), 1)
            b1 = f'Tiga {escape(unit_l)} dengan pemilih disabilitas terbanyak: {escape(top3_d_names)}, mencakup {top3_d_share} dari total {escape(scope_l)}.'
        else:
            b1 = f'Data sebaran pemilih disabilitas antar{escape(unit_l)} belum lengkap.'
        if dis_by_rate:
            hi = dis_by_rate[0]
            b2 = f"Secara proporsi terhadap pemilih {escape(unit_l)}, angka tertinggi berada di {escape(hi['name'].title())} ({percent(hi['share_pop'], 2)} atau {fmt(hi['dtot'])} dari {fmt(hi['active'])} pemilih)."
            if zero_dis_regions:
                b2 += f" Sementara {', '.join(escape(n) for n in zero_dis_regions[:3])} tercatat 0 pemilih disabilitas dan perlu dicek pendataannya."
        else:
            b2 = f'Rasio pemilih disabilitas per {escape(unit_l)} belum dapat dihitung karena sebagian data belum lengkap.'
        focus_map = {
            'Fisik': 'prioritaskan pemeriksaan lokasi TPS yang rata, tidak bertangga curam, dan mudah dilalui kursi roda.',
            'Netra': 'pastikan ketersediaan alat bantu huruf Braille (template) dan pendampingan resmi di TPS.',
            'Rungu': 'siapkan alur petunjuk visual dan komunikasi yang mudah dipahami petugas KPPS.',
            'Wicara': 'pastikan petugas TPS memahami tata cara komunikasi non-verbal bagi pemilih.',
            'Intelektual': 'pastikan pendampingan pemilih dan sosialisasi ramah disabilitas bersama keluarga atau pendamping.',
            'Mental': 'pastikan pendampingan pemilih dan sosialisasi ramah disabilitas bersama keluarga atau pendamping.',
        }
        if non_zero_cats:
            second_part = f' dan {non_zero_cats[1][0].lower()} ({fmt(non_zero_cats[1][1])})' if len(non_zero_cats) > 1 else ''
            b3 = f'Karena ragam terbanyak adalah {non_zero_cats[0][0].lower()} ({fmt(non_zero_cats[0][1])}){second_part}, {focus_map.get(non_zero_cats[0][0], "pastikan akses TPS sesuai kebutuhan warga.")}'
        else:
            b3 = 'Pastikan pendataan ulang pemilih disabilitas bersama pemerintah setempat dan komunitas lokal.'
        highlights = f'<h2>Sorotan data disabilitas</h2><ol class="findings compact-findings"><li>{b1}</li><li>{b2}</li><li>{b3}</li></ol>'

        sorted_dis = sorted(dis_items, key=lambda it: (-(it['dtot'] if it['dtot'] is not None else -1), it['name']))
        dis_rows = [
            [
                it['name'].title(),
                *[fmt(v) if it['ok_d'] else '—' for v in it['cats']],
                fmt(it['dtot']),
                percent(it['share_pop'], 2),
            ]
            for it in sorted_dis
        ]
        dis_total = [scope_label, *[fmt(v) if disabled is not None else '—' for v in st['tot_dis_cats'][:6]], fmt(disabled), percent(dis_pop_pct, 2)]
        details = table(
            'disabilitas',
            [unit_label, 'Fisik', 'Intelektual', 'Mental', 'Wicara', 'Rungu', 'Netra', 'Total', f'% {unit_short}'],
            dis_rows,
            total=dis_total,
            widths=[24, 9, 12, 9, 9, 9, 9, 10, 9],
        )
        sheet('Pemilih disabilitas', body + (split(chart + highlights, details, 'services-split') if visual else chart + highlights + details), 'services')

    if include_dividers:
        emit_disabilitas_section()
        emit_tps_section()
    else:
        emit_tps_section()
        emit_disabilitas_section()

    # Bagian 04: Arah Pengawasan, Uji Petik & Antartriwulan
    samp_total = (result.get('sampling_plan') or {}).get('total_samples', 120)
    div4_items = []
    if 'prioritas' in selected_sections:
        div4_items.append('Prioritas pemeriksaan wilayah')
    if 'langkah_wilayah' in selected_sections and (len(actions) > 1 or any(r['status'] in ('Periksa angka', 'Periksa perubahan') for r in priorities)):
        div4_items.append('Langkah pemeriksaan tiap wilayah')
    if 'uji_petik' in selected_sections and result.get('sampling_plan', {}).get('rows'):
        div4_items.append('Rencana uji petik lapangan')
    if 'antartriwulan' in selected_sections and (len(history) >= 2 or analysis is not None):
        div4_items.append('Analisis antartriwulan dan perkiraan')
    if 'riwayat' in selected_sections:
        div4_items.append('Lampiran riwayat dan kelengkapan arsip')
    if selected_sections not in ({'lembar_pleno'}, {'ringkasan_1_hal'}):
        div4_items.append('Tindak lanjut dan pengesahan')
    if include_dividers and div4_items:
        k2_val = fmt(samp_total) if 'uji_petik' in selected_sections else f'{len(history)} triwulan'
        k2_lbl = 'Target sampel uji petik' if 'uji_petik' in selected_sections else 'Arsip riwayat periode'
        divider_sheet(
            '04',
            'Arah Pengawasan & Antartriwulan',
            'Menetapkan fokus uji petik berbasis risiko wilayah serta memeriksa konsistensi data antartriwulan.',
            f'{len(selected)} {unit_l}',
            'Wilayah prioritas pemeriksaan',
            k2_val,
            k2_lbl,
            div4_items,
        )

    # 5. Prioritas pemeriksaan wilayah
    if 'prioritas' in selected_sections:
        if selected and share is not None:
            prio_intro = f'{names} menjadi prioritas awal karena menampung {percent(share, 1)} dari total mutasi {scope_l}.'
        elif selected:
            prio_intro = f'{names} menjadi prioritas awal berdasarkan hasil pemeriksaan angka dan mutasi.'
        else:
            prio_intro = f'Seluruh {unit_l} berada dalam status pemantauan rutin pada periode ini.'
        cont_flag = sum(1 for r in result.get('continuity', []) if r.get('status') == 'Periksa')
        unusual_flag = len(result.get('unusual', []))
        if cont_flag and unusual_flag:
            prio_intro += f' Urutan ini juga memperhitungkan {cont_flag} temuan selisih antartriwulan dan {unusual_flag} penanda perubahan tidak biasa (rincian pada bagian antartriwulan).'
        elif cont_flag:
            prio_intro += f' Urutan ini juga memperhitungkan {cont_flag} temuan selisih antartriwulan (rincian pada bagian antartriwulan).'
        elif unusual_flag:
            prio_intro += f' Urutan ini juga memperhitungkan {unusual_flag} penanda perubahan tidak biasa (rincian pada bagian antartriwulan).'
        body = heading('Prioritas pemeriksaan wilayah',prio_intro)
        chart = bars('prioritas-pemeriksaan',[r['region'].title() for r in priorities],[r['gross'] for r in priorities],visual=visual,
            statuses=[r['status'] for r in priorities],colors=['#94A3B8' if r['status']=='Pemantauan rutin' else '#1B365D' for r in priorities],row=30)
        priority_detail = '<h2>Ringkasan wilayah prioritas</h2>'+table('alasan-prioritas',[unit_label,f'% dari pemilih {unit_short}',f'% dari mutasi {scope_short}'],
            [[r['region'].title(),percent(r['rate']),percent(r['contribution'])] for r in selected])
        shared = (actions[0] if len(actions)==1 else
                  f'Mulai pemeriksaan dokumen di wilayah prioritas. Langkah khusus tiap {unit_l} tercantum pada halaman berikutnya.'
                  if 'langkah_wilayah' in selected_sections else 'Mulai pemeriksaan dokumen di wilayah prioritas.')
        priority_detail += note('Arah uji petik',escape(shared)+f' {escape(unit_label)} dengan status pemantauan rutin tetap dipantau berkala.')
        sheet('Prioritas pemeriksaan',body+split(chart,priority_detail,'priority-split'))

    # 6. Langkah pemeriksaan tiap wilayah
    if 'langkah_wilayah' in selected_sections and (len(actions)>1 or any(r['status'] in ('Periksa angka','Periksa perubahan') for r in priorities)):
        sheet('Langkah khusus tiap wilayah',heading('Langkah pemeriksaan tiap wilayah')+table('priority-actions',[unit_label,'Pemeriksaan','Alasan','Langkah'],
            [[r['region'].title(),r['status'],plain(r['why']),plain(r['action'])] for r in priorities],widths=[18,17,33,32],text=True))

    # 7. Rencana uji petik lapangan (1 hal)
    if 'uji_petik' in selected_sections and result.get('sampling_plan', {}).get('rows'):
        plan = result['sampling_plan']
        s_rows = [[r['region'].title(), r['status'], fmt(r['total_sample']), fmt(r['sample_baru']),
                   fmt(r['sample_tms']), fmt(r['sample_ubah']), plain(r['focus'])] for r in plan['rows']]
        s_tot = [scope_label, f'{len(plan["rows"])} {unit_l}', fmt(plan['total_samples']), fmt(plan['tot_sample_baru']),
                 fmt(plan['tot_sample_tms']), fmt(plan['tot_sample_ubah']), 'Alokasi sampel berstrata']
        s_body = heading('Rencana uji petik lapangan',
                         f'Alokasi {fmt(plan["total_samples"])} sampel berstrata berdasarkan prioritas pemeriksaan, volume mutasi, skrining kematian nol, dan kepadatan TPS.')
        s_body += table('uji-petik', [unit_label, 'Prioritas', 'Total', 'Baru', 'TMS', 'Ubah', 'Fokus lapangan'],
                        s_rows, total=s_tot, widths=[20, 15, 7, 7, 7, 7, 37], text=True)
        extra_notes = []
        if tms_scr.get('zero_mortality_regions'):
            extra_notes.append(f"Terdapat {tms_scr['zero_mortality_count']} {unit_l} berpenduduk ≥3.000 dengan 0 kematian tercatat.")
        if tps_cap.get('pilkada_exceeded_count'):
            extra_notes.append(f"Terdapat {tps_cap['pilkada_exceeded_count']} {unit_l} dengan rata-rata >500 pemilih/TPS (indikasi +{tps_cap.get('pilkada_total_extra_tps', 0)} TPS).")
        s_body += note('Catatan uji petik', escape(' '.join(extra_notes) or 'Matriks lengkap tersedia pada ekspor Excel/Word aplikasi.'))
        sheet('Rencana uji petik', s_body, 'dense')

    # 8. Analisis antartriwulan dan perkiraan
    if 'antartriwulan' in selected_sections and len(history)>=2:
        body = heading('Jumlah pemilih dari waktu ke waktu','Riwayat mengikuti periode yang dipilih. Triwulan yang belum tersedia tidak dianggap nol.')
        body += table('history-detail',['Periode','Jumlah pemilih'],[[quarter_name(quarter(r)),fmt(r['total_kpu'])] for r in history],first=55)
        if projection:
            last = quarter(history[-1])
            if last is not None:
                body += '<h2>Perkiraan dua triwulan berikutnya</h2>'+table('projection',['Periode','Perkiraan bawah','Perkiraan tengah','Perkiraan atas'],
                    [[quarter_name(last+i),*[fmt(v) for v in projection[(i-1)*3:i*3]]] for i in (1,2)],first=28)
            spread_1 = abs(projection[2] - projection[0])
            hist_n = len(history)
            caveat = ('Rentang masih lebar karena riwayat belum panjang; gunakan sebagai bahan pertimbangan awal, bukan target tetap.'
                      if hist_n < 4 else 'Gunakan rentang ini sebagai bahan pertimbangan pengawasan, bukan jumlah yang ditetapkan.')
            body += f'<p class="caption">Rentang perkiraan triwulan depan berselisih {fmt(spread_1)} pemilih antara batas bawah dan atas berdasarkan {hist_n} triwulan riwayat. {caveat}</p>'
        else:
            body += note('Perkiraan belum ditampilkan','Perkiraan memerlukan data yang valid dan triwulan yang berurutan. Riwayat yang tersedia tetap ditampilkan.')
        sheet('Riwayat dan perkiraan',body)
    if 'antartriwulan' in selected_sections and analysis is not None:
        parts = analysis_sections(analysis)
        for index,title in ((2,'Pencocokan antartriwulan'),(3,'Perubahan yang perlu diperiksa'),(4,'Perubahan kebutuhan layanan'),(5,'Kecocokan perkiraan tersimpan')):
            part = parts[index]
            compared = index==4 and any(r.get('old_tps') is not None or r.get('disabled_change') is not None for r in result['services'])
            if (index==4 and not compared) or (index!=4 and not part['rows'] and not (index==2 and result.get('revisions'))):
                continue
            widths = {2:[20,18,12,10,40],3:[22,28,50],4:[18,12,16,11,43],5:[22,22,18,22,16]}[index]
            display_rows = [list(row) for row in part['rows']]
            display_notes = list(part['notes'])
            if index == 2 and display_rows:
                transitions = list(dict.fromkeys(row[0] for row in display_rows if '→' in str(row[0])))
                if len(transitions) > 1:
                    latest_trans = transitions[-1]
                    condensed_rows = []
                    older_ok = {}
                    for row in display_rows:
                        period_lbl, status_lbl = str(row[0]), str(row[2])
                        if '→' in period_lbl and period_lbl != latest_trans and status_lbl == 'Sesuai':
                            older_ok[period_lbl] = older_ok.get(period_lbl, 0) + 1
                        else:
                            condensed_rows.append(row)
                    summary_prefix = [
                        [p_lbl, f'{scope_label} (ringkas)', 'Sesuai', '0',
                         f'Seluruh {cnt} {unit_l} sesuai pada transisi ini (rincian tersedia di aplikasi).']
                        for p_lbl, cnt in older_ok.items()
                    ]
                    if summary_prefix:
                        display_rows = summary_prefix + condensed_rows
                        display_notes.append(
                            f'{len(summary_prefix)} transisi triwulan lama yang seluruh wilayahnya sesuai diringkas 1 baris per transisi; '
                            'seluruh baris berstatus Periksa atau Belum lengkap tetap ditampilkan. Lihat aplikasi untuk rincian lengkap.'
                        )
            elif index == 5 and len(display_rows) > 6:
                total_fc = len(display_rows)
                display_rows = display_rows[-6:]
                display_notes.append(
                    f'Menampilkan 6 evaluasi perkiraan terbaru dari {total_fc} perkiraan tersimpan; '
                    'rata-rata ketepatan di atas tetap dihitung dari seluruh riwayat tersimpan.'
                )
            body = heading(title)+table('analysis-'+str(index),part['headers'],[[plain(str(v)) for v in row] for row in display_rows],widths=widths,text=True)
            body += ''.join(f'<p class="analysis-note">{escape(plain(text))}</p>' for text in display_notes)
            sheet(title,body)

    # 9. Lampiran riwayat dan kelengkapan arsip
    if 'riwayat' in selected_sections:
        count = len(context.get('final_history',[]))
        body = heading('Lampiran riwayat dan kelengkapan arsip','Data antartriwulan membantu melihat perubahan dari waktu ke waktu. Pemeriksaan mengikuti data dan arsip yang sudah tersedia.')
        archive = f'<div class="archive-line"><strong>{count} triwulan sudah final</strong><p>{escape(archive_label)} · {escape(period)}'
        if context.get('finalized_at') and status=='Final':
            try:
                finalized = datetime.fromisoformat(context['finalized_at']).astimezone(WITA)
                archive += f' · Ditetapkan {date_text(finalized)}, pukul {finalized:%H:%M} WITA'
            except (TypeError, ValueError):
                pass
        archive += '.</p></div>'
        archive_rows = [[quarter_name(quarter(r)),fmt(r['total_kpu']),r.get('state','Belum final')] for r in history]
        if not archive_rows:
            archive_rows = [[period,fmt(population),status]]
        archive += table('riwayat',['Periode tersimpan','Jumlah pemilih','Status'],archive_rows,first=40)
        requirements = '<h2>Pemeriksaan yang membutuhkan data tambahan</h2>'+table('kebutuhan-riwayat',['Bagian','Data yang diperlukan'],[
            ['Perbandingan triwulan','Dua triwulan berurutan dengan data pemilih dan perubahan yang lengkap.'],
            ['Perubahan tidak biasa','Empat triwulan berurutan untuk membandingkan periode terbaru dengan tiga sebelumnya.'],
            ['Dua triwulan tanpa pembaruan','Sedikitnya dua triwulan berurutan dengan data penambahan, pencoretan, dan perbaikan yang lengkap.'],
            ['Perkiraan tersimpan','Dua triwulan berurutan yang sudah final. Perkiraan disimpan saat penetapan data final.'],
            ['Kecocokan perkiraan','Perkiraan yang pernah disimpan dan data final untuk triwulan yang diperkirakan.'],
            ['Perubahan layanan','Jumlah TPS serta jumlah dan jenis disabilitas pada triwulan tepat sebelumnya.'],
        ],first=26,text=True)
        sources = '<h2>Sumber dan cakupan data</h2>'+f'<p>Laporan memakai rekap jumlah Sidalih dari {escape(archive_label.lower())} untuk {len(regions)} {escape(unit_l)}: jumlah pemilih, penambahan, pencoretan, perbaikan data, dan pemilih disabilitas. Laki-laki {fmt(total("tot_lk","aktif"))}; perempuan {fmt(total("tot_pr","aktif"))}.</p><p>Sumber berkas: <span class="source-name">{escape(source_name)}</span>. Jumlah awal dan data final mengikuti arsip aplikasi.</p>'
        limit = note('Batas kesimpulan','Data yang belum ada tidak dianggap nol. Perubahan besar belum membuktikan pelanggaran. Nama ganda dan dasar pencoretan tetap perlu diperiksa melalui dokumen pendukung.')
        sheet('Data dan riwayat pemeriksaan',body+(split(archive+limit,requirements+sources,'history-split') if visual else archive+requirements+sources+limit),'history-page')

    if selected_sections not in ({'lembar_pleno'}, {'ringkasan_1_hal'}):
        body = heading('Tindak lanjut dan pengesahan',f'{actor} menetapkan petugas uji petik, jadwal pengecekan lapangan, dan catatan untuk rapat pleno berikutnya.')
        focus_area = names if names else f'seluruh {unit_l}'
        top_tms_lbl = reasons[0][0].lower() if reasons else 'kematian dan pindah alamat'
        action_rows = [
            ['Pemilih baru',f'Mulai uji petik di {focus_area} untuk memastikan dasar pencatatan pemilih baru.','Sampel KTP-el atau KK dan catatan uji petik.'],
            ['Pemilih TMS',f'Periksa sampel bukti dukung kategori terbesar ({top_tms_lbl}) serta catatan nama ganda.','Surat kematian, pindah alamat, dan hasil pencocokan.'],
            ['Perbaikan data',f'Cek dasar perubahan elemen data pemilih pada {unit_l} dengan perbaikan tinggi.','Dokumen perbaikan dan berita acara pemutakhiran.'],
            ['Layanan pemilih','Pastikan akses bagi pemilih disabilitas dan cek kepadatan TPS terhadap batas 300 pemilih (Pemilu) dan 500 (Pilkada).','Catatan kondisi TPS dan kebutuhan warga.'],
            ['Pencocokan jumlah',f'Cocokkan ulang angka tiap {unit_l} setelah pembaruan Sidalih sebelum penetapan.','Form A, rekap Sidalih, dan catatan selisih.'],
        ]
        actions_table = table('tindak-lanjut',['Hal yang diperiksa','Fokus lapangan','Bukti yang disiapkan'],action_rows,first=22,text=True)
        for label,kind in [('Pemilih baru','addition'),('Pemilih TMS','removal'),('Perbaikan data','correction'),('Layanan pemilih','information'),('Pencocokan jumlah','information')]:
            actions_table = actions_table.replace('<td>'+label+'</td>',f'<td class="action-label metric-{kind}">{label}</td>')
        archive_meta = (
            f'<div class="archive-meta">'
            f'<p><b>Info arsip:</b> {escape(archive_label)} · {escape(period)} · {len(regions)} {escape(unit_l)}.</p>'
            f'<p><b>Sumber berkas:</b> <span class="source-name">{escape(source_name)}</span>.</p>'
            f'</div>'
        )
        appendix_note = (
            '<aside class="appendix-note">'
            '<h3>Catatan Definisi &amp; Batas Data</h3>'
            '<p>% perubahan = (Baru + TMS) &divide; pemilih kini &times; 100%. % naik/turun = (Baru &minus; TMS) &divide; pemilih awal &times; 100%. '
            'Kepadatan TPS memakai rerata wilayah; data belum lengkap tidak dianggap nol.</p>'
            '</aside>'
        )
        signature = f'<section class="signature"><p>{escape(sig_city)}, {date_text(now)}</p><b>{escape(inst_upper)}</b><div class="sign-space"></div><p>{division_html}</p></section>'
        disclaimer = f'<aside class="report-disclaimer"><h3>Catatan:</h3><p>{escape(disclaimer_text)}</p><p>(Dicetak pada tanggal: {stamp}).</p></aside>'
        sheet('Tindak lanjut dan catatan',body+(split(actions_table,archive_meta+appendix_note+signature,'closing-split')+disclaimer if visual else actions_table+archive_meta+signature+appendix_note+disclaimer),'closing-page')

    css = (ROOT/'report_assets/print_report.css').read_text(encoding='utf-8')
    fonts = ''.join(f'@font-face{{font-family:{name};src:url("{(ROOT/"report_assets/fonts"/f"{name}-{weight}.ttf").as_uri()}");font-weight:{weight};}}'
                    for name in ('ReportInter','ReportDisplay') for weight in (400,600,700))
    # Static font weights and explicit SVG attributes are shared by all three designs.
    css = css.replace('font:650 ', 'font:600 ').replace('font-weight:650','font-weight:600')
    css = css.replace('text-wrap:balance;', '').replace('zoom:1!important;', '')
    css = css.replace('fill:var(--ink)', '').replace('fill:var(--muted)', '')
    pagination = (ROOT/'report_assets/weasyprint.css').read_text(encoding='utf-8')
    orientation = 'landscape' if visual else 'portrait'
    header = f'<header id="report-header" class="running"><span>{escape(inst_upper)}</span><span>{escape(period)}</span></header>'
    footer = f'<footer id="report-footer"><span>Pengawasan data pemilih · {escape(period)} · Dicetak pada tanggal {escape(stamp)}</span><span class="page-number"></span></footer>'
    return f'<!doctype html><html lang="id"><head><meta charset="utf-8"><title>Laporan PDPB · {escape(period)} · {DESIGNS[design][0]}</title><style>{fonts}{css}{PRINT_CSS}{pagination}@page{{size:A4 {orientation}}}</style></head><body class="{design}">{header}{footer}<main class="design-version {design}">{"".join(pages)}</main></body></html>'


PRINT_CSS = '''
html,body{margin:0!important;padding:0!important;background:#fff!important;print-color-adjust:exact;-webkit-print-color-adjust:exact}.paper{box-shadow:none!important;break-after:page;break-inside:avoid;page-break-inside:avoid;margin:0!important}.paper:last-child{break-after:auto}.running{text-transform:uppercase}.running span:last-child{max-width:62%;text-align:right}.paper .page-content{min-height:0;flex:1}.text-table th,.text-table td{text-align:left;overflow-wrap:anywhere}.analysis-note{font-size:10.5pt;line-height:1.5}.continuation-title{font-size:18pt;font-weight:650;margin:0 0 16px}.lead-number.incomplete{font-size:32pt}.result-line{color:var(--ink)}.paper .layanan th{overflow-wrap:anywhere}.sheet footer{break-inside:avoid}.report-disclaimer{break-inside:avoid}
'''

