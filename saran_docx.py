"""Pembuat Draf Resmi Surat Saran Perbaikan / Imbauan Bawaslu (.docx) bebas dependensi GUI."""
from datetime import datetime
from pathlib import Path

from app_language import DIVISION_NAME, format_angka
from app_profile import default_profile
from data_analysis import decimal, percent, stratified_sampling_plan


FOLLOWUP_STATUSES = (
    'Belum diperiksa',
    'Sedang klarifikasi KPU',
    'Uji petik lapangan',
    'Sudah ditindaklanjuti',
)


def _resolve_profile(owner=None, profile=None):
    if profile is not None:
        return profile
    if owner is not None and hasattr(owner, '_active_profile'):
        return owner._active_profile()
    return default_profile()


def _set_kop_cell_borders(cell, *, bottom_rule=False):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tc_pr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement('w:tcBorders')
    for edge in ('top', 'left', 'right', 'insideH', 'insideV'):
        el = OxmlElement(f'w:{edge}')
        el.set(qn('w:val'), 'none')
        borders.append(el)
    bot = OxmlElement('w:bottom')
    if bottom_rule:
        bot.set(qn('w:val'), 'single')
        bot.set(qn('w:sz'), '18')
        bot.set(qn('w:space'), '4')
        bot.set(qn('w:color'), '0F2C59')
    else:
        bot.set(qn('w:val'), 'none')
    borders.append(bot)
    tc_pr.append(borders)


def build_saran_perbaikan_docx(destination, summary, analysis_result, period_label_text, mode_text,
                               district_notes=None, profile=None):
    """Membangun dokumen resmi Draf Surat Saran Perbaikan / Imbauan Bawaslu beserta Lampiran Matriks Uji Petik (.docx)."""
    import docx
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL

    prof = _resolve_profile(profile=profile)
    unit_label = prof.sub_unit_label
    unit_l = prof.sub_unit_plural
    scope_upper = prof.scope_title.upper()
    scope_lower = prof.scope_lower
    inst_line2_upper = (prof.institution_line2 or 'Kabupaten Tojo Una-Una').upper()
    inst_bawaslu = f"Bawaslu {prof.institution_line2 or 'Kabupaten Tojo Una-Una'}"
    div_name = prof.division_name or DIVISION_NAME
    office_addr = (prof.office_address or '').strip()
    letter_code = (prof.letter_code or 'K.ST').strip()
    partner_kpu = prof.partner_kpu or f"KPU {prof.institution_line2 or 'Kabupaten Tojo Una-Una'}"
    sig_city = prof.signing_city or 'Ampana'

    doc = docx.Document()
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.8)

    style = doc.styles['Normal']
    style.font.name = 'Arial'
    style.font.size = Pt(10.5)

    # Kop Surat Resmi Bawaslu (2 kolom: logo polos + teks lembaga dinamis)
    kop_tbl = doc.add_table(rows=1, cols=2)
    kop_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    kop_tbl.autofit = False
    logo_cell, text_cell = kop_tbl.rows[0].cells
    logo_cell.width = Inches(1.05)
    text_cell.width = Inches(5.75)
    logo_cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    text_cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    _set_kop_cell_borders(logo_cell, bottom_rule=True)
    _set_kop_cell_borders(text_cell, bottom_rule=True)

    logo_p = logo_cell.paragraphs[0]
    logo_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    logo_p.paragraph_format.space_before = Pt(0)
    logo_p.paragraph_format.space_after = Pt(4)
    emblem_path = Path(__file__).resolve().parent / 'report_assets' / 'logo-bawaslu-emblem.png'
    if emblem_path.is_file():
        logo_p.add_run().add_picture(str(emblem_path), width=Inches(0.82))

    kop = text_cell.paragraphs[0]
    kop.alignment = WD_ALIGN_PARAGRAPH.CENTER
    kop.paragraph_format.space_before = Pt(0)
    kop.paragraph_format.space_after = Pt(4)
    r1 = kop.add_run(f"BADAN PENGAWAS PEMILIHAN UMUM\n{inst_line2_upper}\n")
    r1.bold = True
    r1.font.size = Pt(12.5)
    r1.font.color.rgb = RGBColor(15, 44, 89)
    r2_text = f"{div_name}\n{office_addr}" if office_addr else div_name
    r2 = kop.add_run(r2_text)
    r2.font.size = Pt(9.5)

    spacer_p = doc.add_paragraph()
    spacer_p.paragraph_format.space_before = Pt(2)
    spacer_p.paragraph_format.space_after = Pt(4)

    discreps = summary.get('discrepancies', [])
    jenis_dok = "SARAN PERBAIKAN" if discreps else "IMBAUAN DAN HASIL PENGAWASAN"
    now_str = datetime.now().strftime("%d-%m-%Y")

    meta_p = doc.add_paragraph()
    meta_p.add_run(f"Nomor     : ___/PM.00.02/{letter_code}/{datetime.now().strftime('%m/%Y')}\n").bold = False
    meta_p.add_run("Sifat     : Penting\n")
    meta_p.add_run("Lampiran  : 1 (satu) berkas matriks pengawasan & uji petik\n")
    r_hal = meta_p.add_run(f"Perihal   : {jenis_dok.title()} Pengawasan Data Pemilih Berkelanjutan ({period_label_text})")
    r_hal.bold = True

    tujuan = doc.add_paragraph()
    tujuan.add_run(f"Kepada Yth.\nKetua {partner_kpu}\ndi -\n    {sig_city}")

    p_intro = doc.add_paragraph(
        f"Dalam rangka melaksanakan tugas pengawasan Pemutakhiran Data Pemilih Berkelanjutan (PDPB) "
        f"pada {period_label_text} ({mode_text}), {inst_bawaslu} telah melakukan pencocokan "
        f"rekapitulasi, pemeriksaan kelengkapan elemen tabel, analisis beban TPS, serta skrining demografis "
        f"terhadap data Sidalih {partner_kpu} dengan rincian hasil sebagai berikut:"
    )
    p_intro.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    # 1. Ringkasan Angka Wilayah Induk
    h1 = doc.add_paragraph()
    h1.add_run(f"I. RINGKASAN PENCOCOKAN REKAPITULASI {scope_upper}").bold = True
    bullets_1 = [
        f"Pemilih Awal (Acuan C3): {format_angka(summary.get('tot_c3', 0))} pemilih",
        f"Penambahan Pemilih Baru: {format_angka(summary.get('tot_baru', 0))} pemilih",
        f"Pencoretan Pemilih TMS: {format_angka(summary.get('tot_tms', 0))} pemilih (Meninggal: {format_angka(summary.get('tot_meninggal', 0))}, Pindah: {format_angka(summary.get('tot_pindah', 0))}, Ganda: {format_angka(summary.get('tot_ganda', 0))})",
        f"Perbaikan Elemen Data: {format_angka(summary.get('tot_ubah', 0))} pemilih",
        f"Hasil Hitung Pengawasan (Awal - TMS + Baru): {format_angka(summary.get('tot_hasil', 0))} pemilih",
        f"Pemilih Aktif Tercatat Sidalih KPU: {format_angka(summary.get('tot_kpu', 0))} pemilih ({format_angka(summary.get('tot_tps', 0))} TPS; Disabilitas: {format_angka(summary.get('tot_dis_cats', [0]*7)[6])})",
        f"Status Rekonsiliasi: {'Terdapat selisih pada ' + str(len(discreps)) + ' ' + unit_l if discreps else 'Jumlah agregat cocok di seluruh ' + unit_l + ' (tetap memerlukan uji petik dokumen pendukung)'}."
    ]
    for b in bullets_1:
        doc.add_paragraph(b, style='List Bullet')

    # 2. Temuan Analitik (Zero Mortality, TPS Capacity, Demografi)
    h2 = doc.add_paragraph()
    h2.add_run("II. TEMUAN ANALISIS PENGAWASAN & PRIORITAS PEMERIKSAAN").bold = True

    tms_scr = (analysis_result or {}).get('tms_screening') or {}
    tps_cap = (analysis_result or {}).get('tps_capacity') or {}
    demog = (analysis_result or {}).get('demographics') or {}

    if tms_scr.get('zero_mortality_regions'):
        doc.add_paragraph(
            f"Skrining Kematian Nol (Zero-Mortality): Terdapat {tms_scr['zero_mortality_count']} {unit_l} berpenduduk ≥3.000 pemilih "
            f"dengan 0 (nol) pencoretan pemilih meninggal dunia pada periode ini, yaitu: "
            f"{', '.join(tms_scr['zero_mortality_regions'])}. Diperlukan koordinasi sinkronisasi akta kematian bersama Dukcapil dan instansi terkait.",
            style='List Bullet'
        )
    p_exc = tps_cap.get('pemilu_exceeded_count', 0)
    k_exc = tps_cap.get('pilkada_exceeded_count', tps_cap.get('exceeded_count', 0))
    if p_exc or k_exc or tps_cap.get('approaching_count'):
        high_pemilu = [f"{r['region']} ({decimal(r['average'])}/TPS)" for r in tps_cap.get('rows', []) if (r.get('average') or 0) > 300]
        high_pilkada = [f"{r['region']} ({decimal(r['average'])}/TPS)" for r in tps_cap.get('rows', []) if (r.get('average') or 0) >= 500]
        p_extra = tps_cap.get('pemilu_total_extra_tps', 0)
        k_extra = tps_cap.get('pilkada_total_extra_tps', tps_cap.get('total_extra_tps', 0))
        detail_parts = []
        if high_pemilu:
            detail_parts.append(f"melampaui acuan Pemilu 300 pemilih/TPS: {', '.join(high_pemilu)} (indikasi +{p_extra} TPS)")
        if high_pilkada:
            detail_parts.append(f"melampaui acuan Pilkada 500 pemilih/TPS: {', '.join(high_pilkada)} (indikasi +{k_extra} TPS)")
        elif tps_cap.get('approaching_count'):
            near_pilkada = [f"{r['region']} ({decimal(r['average'])}/TPS)" for r in tps_cap.get('rows', []) if 450 <= (r.get('average') or 0) < 500]
            if near_pilkada:
                detail_parts.append(f"mendekati acuan Pilkada 500 pemilih/TPS: {', '.join(near_pilkada)}")
        if detail_parts:
            doc.add_paragraph(
                f"Analisis Kepadatan Pemilih per TPS: {unit_label} dengan rata-rata pemilih {'; '.join(detail_parts)}.",
                style='List Bullet'
            )
    if demog.get('county_sex_ratio') is not None:
        doc.add_paragraph(
            f"Profil Demografi Pemilih Aktif: Rasio jenis kelamin tingkat {scope_lower} tercatat {decimal(demog['county_sex_ratio'])} "
            f"laki-laki per 100 perempuan (proporsi perempuan {percent(demog['county_female_share'])}).",
            style='List Bullet'
        )

    # 3. Tabel Prioritas & Alokasi Sampel Uji Petik
    h3 = doc.add_paragraph()
    h3.add_run(f"III. MATRIKS PRIORITAS PEMERIKSAAN & RENCANA SAMPEL UJI PETIK {unit_label.upper()}").bold = True

    plan = (analysis_result or {}).get('sampling_plan') or stratified_sampling_plan(
        summary, (analysis_result or {}).get('priorities', []), tms_scr, tps_cap
    )
    p_rows = plan.get('rows', [])
    table = doc.add_table(rows=1, cols=7)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = 'Table Grid'
    hdr_cells = table.rows[0].cells
    for idx, text in enumerate([unit_label, "Status Pemeriksaan", "Sampel Total", "Baru", "TMS", "Ubah", "Fokus Pemeriksaan & Tindak Lanjut"]):
        hdr_cells[idx].text = text
        for run in hdr_cells[idx].paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9)

    notes_map = district_notes or {}
    for r in p_rows:
        row_cells = table.add_row().cells
        d_note = notes_map.get(r['region'], {})
        note_suffix = f" [Status: {d_note.get('status')}; {d_note.get('note')}]" if d_note.get('note') or d_note.get('status') not in (None, '', 'Belum diperiksa') else ""
        vals = [
            r['region'], r['status'], str(r['total_sample']),
            str(r['sample_baru']), str(r['sample_tms']), str(r['sample_ubah']),
            r['focus'] + note_suffix
        ]
        for idx, val in enumerate(vals):
            row_cells[idx].text = val
            for run in row_cells[idx].paragraphs[0].runs:
                run.font.size = Pt(8.5)

    doc.add_paragraph()
    sign = doc.add_paragraph()
    sign.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    sign.add_run(f"{sig_city}, {now_str}\nBADAN PENGAWAS PEMILIHAN UMUM\n{inst_line2_upper}\n\n\n\n").bold = True
    sign.add_run("____________________________________\nKetua / Koordinator Divisi")

    doc.save(destination)
