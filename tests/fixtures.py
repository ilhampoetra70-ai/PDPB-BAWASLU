"""Synthetic deterministic Sidalih MHTML/HTML fixtures for isolated & CI test runs."""
from pathlib import Path
import shutil


_FIXTURE_ROWS = (
    # (kec, tps, lk, pr, total, tms_8, baru_lk, baru_pr, ubah_lk, ubah_pr, dis_6)
    ("UNA UNA", 18, 3193, 2975, 6168, [0, 1, 0, 52, 0, 0, 0, 0], 30, 41, 7, 8, [28, 4, 6, 8, 5, 17]),
    ("TOGEAN", 22, 4089, 3787, 7876, [0, 1, 0, 54, 0, 0, 0, 0], 30, 33, 10, 16, [53, 12, 14, 9, 9, 10]),
    ("WALEA KEPULAUAN", 10, 2033, 1938, 3971, [0, 0, 0, 45, 0, 0, 0, 0], 17, 13, 3, 4, [19, 4, 12, 1, 2, 5]),
    ("AMPANA TETE", 51, 11027, 10440, 21467, [3, 3, 0, 185, 0, 0, 0, 0], 124, 110, 51, 81, [37, 7, 22, 15, 10, 14]),
    ("AMPANA KOTA", 34, 8325, 8105, 16430, [24, 4, 0, 166, 0, 0, 0, 0], 153, 129, 50, 59, [35, 6, 22, 12, 1, 10]),
    ("ULUBONGKA", 37, 7828, 7106, 14934, [0, 3, 0, 90, 0, 0, 0, 0], 87, 89, 25, 39, [49, 4, 21, 7, 4, 29]),
    ("TOJO BARAT", 26, 5063, 4869, 9932, [16, 2, 0, 91, 0, 0, 0, 0], 31, 38, 14, 16, [31, 7, 14, 10, 4, 7]),
    ("TOJO", 34, 5811, 5455, 11266, [0, 1, 0, 67, 0, 0, 0, 0], 41, 40, 13, 19, [29, 4, 15, 9, 7, 12]),
    ("WALEA BESAR", 13, 1738, 1563, 3301, [0, 0, 0, 37, 0, 0, 0, 0], 21, 8, 6, 7, [21, 3, 6, 10, 2, 5]),
    ("RATOLINDO", 42, 10787, 11275, 22062, [37, 12, 0, 240, 0, 0, 0, 0], 153, 153, 55, 75, [64, 5, 19, 25, 19, 9]),
    ("BATUDAKA", 12, 2287, 2085, 4372, [0, 1, 0, 48, 0, 0, 0, 0], 26, 23, 16, 19, [15, 14, 8, 9, 3, 3]),
    ("TALATAKO", 12, 2440, 2323, 4763, [0, 1, 0, 27, 0, 0, 0, 0], 24, 16, 8, 10, [20, 6, 5, 8, 2, 11]),
)


def _fmt_num(val):
    return f"{val:,}"


def write_synthetic_sidalih_mhtml(target_path, *, tahapan="PDPB Triwulan 3 Tahun 2026 (01 Jul 2026 - 30 Sep 2026)", lokasi="SULAWESI TENGAH"):
    """Write a clean synthetic 12-kecamatan Sidalih MHTML file for automated tests."""
    target = Path(target_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    aktif_rows = []
    tms_rows = []
    baru_rows = []
    dis_rows = []

    tot_tps = tot_lk = tot_pr = tot_kpu = 0
    tot_tms_cats = [0] * 8
    tot_blk = tot_bpr = tot_ulk = tot_upr = tot_b = tot_u = 0
    tot_dis_cats = [0] * 6

    for kec, tps, lk, pr, total, tms8, blk, bpr, ulk, upr, dis6 in _FIXTURE_ROWS:
        tot_tps += tps
        tot_lk += lk
        tot_pr += pr
        tot_kpu += total
        tms_sum = sum(tms8)
        for i, v in enumerate(tms8):
            tot_tms_cats[i] += v
        b_tot = blk + bpr
        u_tot = ulk + upr
        tot_blk += blk
        tot_bpr += bpr
        tot_ulk += ulk
        tot_upr += upr
        tot_b += b_tot
        tot_u += u_tot
        for i, v in enumerate(dis6):
            tot_dis_cats[i] += v

        aktif_rows.append(f"<tr><td>{kec}</td><td>{tps}</td><td>{_fmt_num(lk)}</td><td>{_fmt_num(pr)}</td><td>{_fmt_num(total)}</td></tr>")
        tms_cells = "".join(f"<td>{v}</td>" for v in tms8)
        tms_rows.append(f"<tr><td>{kec}</td>{tms_cells}<td>{tms_sum}</td></tr>")
        baru_rows.append(f"<tr><td>{kec}</td><td>{blk}</td><td>{bpr}</td><td>{ulk}</td><td>{upr}</td><td>{b_tot}</td><td>{u_tot}</td></tr>")
        dis_cells = "".join(f"<td>{v}</td>" for v in dis6)
        dis_rows.append(f"<tr><td>{kec}</td>{dis_cells}</tr>")

    aktif_rows.append(f"<tr><td>TOTAL</td><td>{tot_tps}</td><td>{_fmt_num(tot_lk)}</td><td>{_fmt_num(tot_pr)}</td><td>{_fmt_num(tot_kpu)}</td></tr>")
    tms_rows.append(
        "<tr><td>TOTAL</td>"
        + "".join(f"<td>{v}</td>" for v in tot_tms_cats)
        + f"<td>{sum(tot_tms_cats)}</td></tr>"
    )
    baru_rows.append(f"<tr><td>TOTAL</td><td>{tot_blk}</td><td>{tot_bpr}</td><td>{tot_ulk}</td><td>{tot_upr}</td><td>{tot_b}</td><td>{tot_u}</td></tr>")
    dis_rows.append("<tr><td>TOTAL</td>" + "".join(f"<td>{v}</td>" for v in tot_dis_cats) + "</tr>")

    html = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'></head><body>"
        f"<p>Tahapan yang berlangsung saat ini: {tahapan}</p>"
        f"<p>LOKASI: {lokasi}</p>"
        "<table><tr><th>Wilayah</th><th>TPS</th><th>Laki-Laki</th><th>Perempuan</th><th>Total</th></tr>"
        + "".join(aktif_rows)
        + "</table>"
        "<table><tr><th>Wilayah</th><th>Meninggal</th><th>Ganda</th><th>Di bawah umur</th><th>Pindah</th><th>WNA</th><th>TNI</th><th>Polri</th><th>TPS</th><th>TMS</th></tr>"
        + "".join(tms_rows)
        + "</table>"
        "<table><tr><th>Wilayah</th><th>Baru Laki-Laki</th><th>Baru Perempuan</th><th>Ubah Laki-Laki</th><th>Ubah Perempuan</th><th>Total Baru</th><th>Total Ubah</th></tr>"
        + "".join(baru_rows)
        + "</table>"
        "<table><tr><th>Wilayah</th><th>Fisik</th><th>Intelektual</th><th>Mental</th><th>Sensorik Wicara</th><th>Sensorik Rungu</th><th>Sensorik Netra</th></tr>"
        + "".join(dis_rows)
        + "</table></body></html>"
    )
    mhtml = (
        "From: <Saved by Blink>\r\n"
        "Subject: Rekapitulasi PDPB\r\n"
        "MIME-Version: 1.0\r\n"
        "Content-Type: multipart/related; boundary=\"----PDPB_BOUNDARY----\"\r\n\r\n"
        "------PDPB_BOUNDARY----\r\n"
        "Content-Type: text/html; charset=\"utf-8\"\r\n"
        "Content-Transfer-Encoding: 8bit\r\n\r\n"
        + html
        + "\r\n------PDPB_BOUNDARY------\r\n"
    )
    target.write_bytes(mhtml.encode("utf-8"))
    return target


def get_or_create_sidalih_fixture(temp_dir, filename="SIDALIH_SYNTHETIC_TW3.mhtml"):
    """Copy local MHTML fixture if present, otherwise generate synthetic equivalent."""
    local = Path(__file__).resolve().parent.parent / "SIDALIH PASCA PEMUTAKHIRAN.mhtml"
    dest = Path(temp_dir) / filename
    if local.is_file():
        shutil.copyfile(local, dest)
        return dest
    return write_synthetic_sidalih_mhtml(dest)


def fixture():
    """Return a balanced synthetic 12-kecamatan summary dict for analysis and library tests."""
    import pdpb_core as core

    rows = {}
    for i, (name, _) in enumerate(core.DEFAULT_KECAMATAN):
        new, removed = 25 + i, 20 + i
        rows[name] = dict(
            c3=1000,
            tms_sum=removed,
            total_baru=new,
            total_kpu=1005,
            baru_lk=new // 2 + (i % 2),
            baru_pr=new - (new // 2 + (i % 2)),
            ubah_lk=1,
            ubah_pr=2,
            hasil_form_a=1005,
            diff=0,
            tps=3,
            lk=505,
            pr=500,
            total_ubah=3,
            tms_list=[2, 1, 0, removed - 3, 0, 0, 0, 0, removed],
            dis_list=[4, 1, 2, 1, 1, 1, 10],
        )
    result = dict(per_kec=rows, kec_names=list(rows), discrepancies=[])
    for key, column in [
        ("tot_c3", "c3"),
        ("tot_kpu", "total_kpu"),
        ("tot_hasil", "hasil_form_a"),
        ("tot_diff", "diff"),
        ("tot_baru", "total_baru"),
        ("tot_tms", "tms_sum"),
        ("tot_tps", "tps"),
        ("tot_lk", "lk"),
        ("tot_pr", "pr"),
        ("tot_ubah", "total_ubah"),
        ("tot_baru_lk", "baru_lk"),
        ("tot_baru_pr", "baru_pr"),
        ("tot_ubah_lk", "ubah_lk"),
        ("tot_ubah_pr", "ubah_pr"),
    ]:
        result[key] = sum(row[column] for row in rows.values())
    result["tot_dis_cats"] = [sum(row["dis_list"][i] for row in rows.values()) for i in range(7)]
    result["tot_tms_cats"] = [sum(row["tms_list"][i] for row in rows.values()) for i in range(9)]
    result.update(
        tot_meninggal=result["tot_tms_cats"][0],
        tot_ganda=result["tot_tms_cats"][1],
        tot_pindah=result["tot_tms_cats"][3],
    )
    return result
