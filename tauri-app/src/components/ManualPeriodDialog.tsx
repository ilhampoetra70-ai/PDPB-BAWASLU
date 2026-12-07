import { useEffect, useState } from 'react';
import type { AppState } from '../types';
import { fmtInt, titleCase } from '../utils/format';
import { TopLayerDialog } from './TopLayerDialog';

export interface ManualPeriodRowPayload {
  region: string;
  tps: number;
  lk: number;
  pr: number;
  baru_lk: number;
  baru_pr: number;
  ubah_lk: number;
  ubah_pr: number;
  tms: number[];
  disabilitas: number[];
}

export interface ManualPeriodPayload {
  period: string;
  revision: string;
  rows: ManualPeriodRowPayload[];
  include_baru_ubah: boolean;
  include_tms: boolean;
  include_disabilitas: boolean;
  set_active: boolean;
  apply_as_active_baseline: boolean;
}

interface ManualPeriodDialogProps {
  open: boolean;
  state: AppState | null;
  busy: boolean;
  onClose: () => void;
  onSave: (payload: ManualPeriodPayload) => Promise<void>;
}

interface RowDraft {
  region: string;
  tps: string;
  lk: string;
  pr: string;
  baru_lk: string;
  baru_pr: string;
  ubah_lk: string;
  ubah_pr: string;
  tms: string[];
  disabilitas: string[];
}

type ManualTab = 'aktif' | 'baru_ubah' | 'tms' | 'disabilitas';

const TMS_HEADERS = [
  'Meninggal',
  'Ganda',
  '<17 Th',
  'Pindah',
  'WNA',
  'TNI',
  'Polri',
  'TPS Tdk Sesuai',
];

const DIS_HEADERS = ['Fisik', 'Intelektual', 'Mental', 'Wicara', 'Rungu', 'Netra'];

function previousQuarter(activePeriod?: string): { year: number; quarter: number } {
  const m = /^(\d{4})-([1-4])$/.exec(activePeriod || '');
  if (!m) {
    const now = new Date();
    const q = Math.floor(now.getMonth() / 3) + 1;
    return q === 1 ? { year: now.getFullYear() - 1, quarter: 4 } : { year: now.getFullYear(), quarter: q - 1 };
  }
  const year = Number(m[1]);
  const q = Number(m[2]);
  return q === 1 ? { year: year - 1, quarter: 4 } : { year, quarter: q - 1 };
}

function parseIntField(raw: string | undefined): number | null {
  const cleaned = (raw ?? '0').trim().replace(/[.,\s]/g, '');
  if (!cleaned) return 0;
  if (!/^\d+$/.test(cleaned)) return null;
  return Number(cleaned);
}

function normKey(val: string): string {
  return val.toUpperCase().replace(/[^A-Z0-9]/g, '');
}

export function ManualPeriodDialog({
  open,
  state,
  busy,
  onClose,
  onSave,
}: ManualPeriodDialogProps) {
  const [year, setYear] = useState(2026);
  const [quarter, setQuarter] = useState(2);
  const [revision, setRevision] = useState('Input Manual (Periode Sebelumnya)');
  const [setActive, setSetActive] = useState(false);
  const [applyBaseline, setApplyBaseline] = useState(false);

  const [includeBaruUbah, setIncludeBaruUbah] = useState(false);
  const [includeTms, setIncludeTms] = useState(false);
  const [includeDisabilitas, setIncludeDisabilitas] = useState(false);
  const [activeTab, setActiveTab] = useState<ManualTab>('aktif');

  const [rows, setRows] = useState<RowDraft[]>([]);
  const [pasteOpen, setPasteOpen] = useState(false);
  const [pasteText, setPasteText] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open || !state) return;
    const prev = previousQuarter(state.active_period);
    setYear(prev.year);
    setQuarter(prev.quarter);
    setRevision('Input Manual (Periode Sebelumnya)');
    setSetActive(false);
    setApplyBaseline(false);
    setIncludeBaruUbah(false);
    setIncludeTms(false);
    setIncludeDisabilitas(false);
    setActiveTab('aktif');
    setPasteOpen(false);
    setPasteText('');
    setError('');

    const regions =
      state.summary && 'kec_names' in state.summary && state.summary.kec_names.length
        ? state.summary.kec_names
        : state.profile.expected_regions || [];

    setRows(
      regions.map((r) => ({
        region: r,
        tps: '0',
        lk: '0',
        pr: '0',
        baru_lk: '0',
        baru_pr: '0',
        ubah_lk: '0',
        ubah_pr: '0',
        tms: Array(8).fill('0'),
        disabilitas: Array(6).fill('0'),
      })),
    );
  }, [open, state]);

  const unitLabel = state?.profile.sub_unit_label || 'Kecamatan';
  const scopeLabel = state?.profile.region_name || 'Kabupaten/Kota';
  const hasActiveSummary = Boolean(state?.summary && 'per_kec' in state.summary);
  const canApplyBaseline = hasActiveSummary && !state?.is_final;

  const updateRowField = (
    idx: number,
    field: keyof Omit<RowDraft, 'region' | 'tms' | 'disabilitas'>,
    value: string,
  ) => {
    setRows((prev) => prev.map((row, i) => (i === idx ? { ...row, [field]: value } : row)));
  };

  const updateRowArray = (idx: number, group: 'tms' | 'disabilitas', colIdx: number, value: string) => {
    setRows((prev) =>
      prev.map((row, i) => {
        if (i !== idx) return row;
        const copy = [...row[group]];
        copy[colIdx] = value;
        return { ...row, [group]: copy };
      }),
    );
  };

  const handleApplyPaste = () => {
    const lines = pasteText
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter(Boolean);
    if (!lines.length) {
      setError('Tempel minimal satu baris data dari Excel / tabel terlebih dahulu.');
      return;
    }

    const updated = rows.map((r) => ({ ...r }));
    const byNorm = new Map(updated.map((r, i) => [normKey(r.region), i]));
    let applied = 0;

    lines.forEach((line, lineIdx) => {
      const cells = line.split(/\t|;|,/).map((c) => c.trim());
      if (!cells.length) return;
      const firstIsNum = /^\d[\d.,\s]*$/.test(cells[0]);
      if (!firstIsNum) {
        const targetIdx = byNorm.get(normKey(cells[0]));
        if (targetIdx !== undefined && cells.length >= 4) {
          updated[targetIdx].tps = cells[1] || '0';
          updated[targetIdx].lk = cells[2] || '0';
          updated[targetIdx].pr = cells[3] || '0';
          applied += 1;
        }
      } else if (cells.length >= 3 && lineIdx < updated.length) {
        updated[lineIdx].tps = cells[0] || '0';
        updated[lineIdx].lk = cells[1] || '0';
        updated[lineIdx].pr = cells[2] || '0';
        applied += 1;
      }
    });

    if (applied === 0) {
      setError('Format tempel belum cocok. Gunakan kolom: Wilayah, TPS, Laki-laki, Perempuan (atau TPS, Laki-laki, Perempuan berurutan).');
      return;
    }
    setRows(updated);
    setError('');
    setPasteOpen(false);
    setPasteText('');
  };

  const totals = rows.reduce(
    (acc, r) => {
      const tps = parseIntField(r.tps) ?? 0;
      const lk = parseIntField(r.lk) ?? 0;
      const pr = parseIntField(r.pr) ?? 0;
      const blk = parseIntField(r.baru_lk) ?? 0;
      const bpr = parseIntField(r.baru_pr) ?? 0;
      const ulk = parseIntField(r.ubah_lk) ?? 0;
      const upr = parseIntField(r.ubah_pr) ?? 0;
      const tmsRow = r.tms.reduce((s, v) => s + (parseIntField(v) ?? 0), 0);
      const disRow = r.disabilitas.reduce((s, v) => s + (parseIntField(v) ?? 0), 0);
      acc.tps += tps;
      acc.lk += lk;
      acc.pr += pr;
      acc.baru += blk + bpr;
      acc.ubah += ulk + upr;
      acc.tms += tmsRow;
      acc.dis += disRow;
      return acc;
    },
    { tps: 0, lk: 0, pr: 0, baru: 0, ubah: 0, tms: 0, dis: 0 },
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!Number.isInteger(year) || year < 2020 || year > 2035) {
      setError('Tahun periode harus antara 2020 hingga 2035.');
      return;
    }
    if (!rows.length) {
      setError(`Daftar ${unitLabel.toLowerCase()} belum tersedia.`);
      return;
    }

    const payloadRows: ManualPeriodRowPayload[] = [];
    let grandTotal = 0;

    for (const row of rows) {
      const regLabel = titleCase(row.region);
      const tps = parseIntField(row.tps);
      const lk = parseIntField(row.lk);
      const pr = parseIntField(row.pr);
      if (tps === null || lk === null || pr === null) {
        setError(`Angka Pemilih Aktif / TPS untuk ${regLabel} harus berupa bilangan bulat non-negatif.`);
        setActiveTab('aktif');
        return;
      }
      const total = lk + pr;
      if (total > 0 && tps <= 0) {
        setError(`Jumlah TPS untuk ${regLabel} harus lebih dari 0 karena memiliki pemilih aktif.`);
        setActiveTab('aktif');
        return;
      }
      grandTotal += total;

      const blk = includeBaruUbah ? parseIntField(row.baru_lk) : 0;
      const bpr = includeBaruUbah ? parseIntField(row.baru_pr) : 0;
      const ulk = includeBaruUbah ? parseIntField(row.ubah_lk) : 0;
      const upr = includeBaruUbah ? parseIntField(row.ubah_pr) : 0;
      if (blk === null || bpr === null || ulk === null || upr === null) {
        setError(`Angka Baru / Ubah untuk ${regLabel} harus berupa bilangan bulat non-negatif.`);
        setActiveTab('baru_ubah');
        return;
      }

      const tmsArr: number[] = [];
      for (let i = 0; i < 8; i += 1) {
        const val = includeTms ? parseIntField(row.tms[i]) : 0;
        if (val === null) {
          setError(`Angka TMS kolom ${TMS_HEADERS[i]} untuk ${regLabel} tidak valid.`);
          setActiveTab('tms');
          return;
        }
        tmsArr.push(val);
      }

      const disArr: number[] = [];
      for (let i = 0; i < 6; i += 1) {
        const val = includeDisabilitas ? parseIntField(row.disabilitas[i]) : 0;
        if (val === null) {
          setError(`Angka Disabilitas ${DIS_HEADERS[i]} untuk ${regLabel} tidak valid.`);
          setActiveTab('disabilitas');
          return;
        }
        disArr.push(val);
      }

      payloadRows.push({
        region: row.region,
        tps,
        lk,
        pr,
        baru_lk: blk,
        baru_pr: bpr,
        ubah_lk: ulk,
        ubah_pr: upr,
        tms: tmsArr,
        disabilitas: disArr,
      });
    }

    if (grandTotal <= 0) {
      setError('Total pemilih aktif keseluruhan harus lebih dari nol.');
      setActiveTab('aktif');
      return;
    }

    setError('');
    await onSave({
      period: `${year}-${quarter}`,
      revision: revision.trim() || 'Input Manual',
      rows: payloadRows,
      include_baru_ubah: includeBaruUbah,
      include_tms: includeTms,
      include_disabilitas: includeDisabilitas,
      set_active: setActive,
      apply_as_active_baseline: canApplyBaseline && applyBaseline,
    });
  };

  return (
    <TopLayerDialog
      open={open}
      onClose={onClose}
      wide
      titleId="dlgManualPeriodTitle"
      title="Input Data Periode Sebelumnya (Manual)"
      subtitle={`Masukkan data historis ${scopeLabel} untuk komparasi antartriwulan dan acuan pemilih awal.`}
    >
      <form onSubmit={(e) => void handleSubmit(e)}>
        <div style={{ display: 'grid', gridTemplateColumns: '110px 150px 1fr', gap: 10, marginBottom: 10 }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: '0.78rem', fontWeight: 600 }}>
            <span>Tahun</span>
            <input
              type="number"
              className="text-input num"
              min={2020}
              max={2035}
              value={year}
              onChange={(e) => setYear(Number(e.target.value) || 2026)}
            />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: '0.78rem', fontWeight: 600 }}>
            <span>Triwulan</span>
            <select
              className="period-select"
              style={{ maxWidth: 'none', height: 34 }}
              value={quarter}
              onChange={(e) => setQuarter(Number(e.target.value))}
            >
              <option value={1}>Triwulan I (Maret)</option>
              <option value={2}>Triwulan II (Juni)</option>
              <option value={3}>Triwulan III (September)</option>
              <option value={4}>Triwulan IV (Desember)</option>
            </select>
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: '0.78rem', fontWeight: 600 }}>
            <span>Label / Keterangan Sumber</span>
            <input
              type="text"
              className="text-input"
              value={revision}
              onChange={(e) => setRevision(e.target.value)}
              placeholder="Contoh: Rekap Pleno TW II"
            />
          </label>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, marginBottom: 12, fontSize: '0.8rem' }}>
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
            <input type="checkbox" checked={setActive} onChange={(e) => setSetActive(e.target.checked)} />
            <span>Jadikan periode aktif setelah disimpan</span>
          </label>
          {canApplyBaseline ? (
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
              <input type="checkbox" checked={applyBaseline} onChange={(e) => setApplyBaseline(e.target.checked)} />
              <span>Gunakan total pemilih ini sebagai Pemilih Awal (C3) periode aktif</span>
            </label>
          ) : null}
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
          <div className="seg" role="tablist" aria-label="Kategori data manual">
            <button
              type="button"
              role="tab"
              aria-pressed={activeTab === 'aktif'}
              onClick={() => setActiveTab('aktif')}
            >
              Pemilih Aktif &amp; TPS (Wajib)
            </button>
            <button
              type="button"
              role="tab"
              aria-pressed={activeTab === 'baru_ubah'}
              onClick={() => setActiveTab('baru_ubah')}
            >
              Baru &amp; Ubah{includeBaruUbah ? ' ✓' : ''}
            </button>
            <button
              type="button"
              role="tab"
              aria-pressed={activeTab === 'tms'}
              onClick={() => setActiveTab('tms')}
            >
              Pencoretan / TMS{includeTms ? ' ✓' : ''}
            </button>
            <button
              type="button"
              role="tab"
              aria-pressed={activeTab === 'disabilitas'}
              onClick={() => setActiveTab('disabilitas')}
            >
              Disabilitas{includeDisabilitas ? ' ✓' : ''}
            </button>
          </div>

          {activeTab === 'aktif' ? (
            <button type="button" className="btn" onClick={() => setPasteOpen((v) => !v)}>
              {pasteOpen ? 'Tutup Panel Tempel' : 'Tempel dari Excel'}
            </button>
          ) : null}
        </div>

        {activeTab === 'aktif' && pasteOpen ? (
          <div className="dropdown-panel" style={{ marginBottom: 10 }}>
            <p style={{ margin: '0 0 6px', fontSize: '0.78rem', color: 'var(--ink-soft)' }}>
              Tempel baris dari Excel/spreadsheet berformat <code>Wilayah[Tab]TPS[Tab]Laki-laki[Tab]Perempuan</code> atau{' '}
              <code>TPS[Tab]Laki-laki[Tab]Perempuan</code> sesuai urutan {unitLabel.toLowerCase()}.
            </p>
            <textarea
              className="text-input"
              rows={4}
              style={{ width: '100%', height: 'auto', padding: 8, fontFamily: 'monospace', fontSize: '0.76rem' }}
              value={pasteText}
              onChange={(e) => setPasteText(e.target.value)}
              placeholder={'AMPANA KOTA\t45\t7500\t7650\nRATOLINDO\t52\t9100\t9250'}
            />
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 8 }}>
              <button type="button" className="btn" onClick={() => setPasteOpen(false)}>
                Batal
              </button>
              <button type="button" className="btn btn-primary" onClick={handleApplyPaste}>
                Terapkan ke Tabel
              </button>
            </div>
          </div>
        ) : null}

        {activeTab === 'baru_ubah' ? (
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 7, fontSize: '0.8rem', fontWeight: 600, marginBottom: 8, cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={includeBaruUbah}
              onChange={(e) => setIncludeBaruUbah(e.target.checked)}
            />
            <span>Sertakan rincian Pemilih Baru &amp; Perbaikan Data (jika tidak dicentang, tabel ini tidak disimpan)</span>
          </label>
        ) : null}

        {activeTab === 'tms' ? (
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 7, fontSize: '0.8rem', fontWeight: 600, marginBottom: 8, cursor: 'pointer' }}>
            <input type="checkbox" checked={includeTms} onChange={(e) => setIncludeTms(e.target.checked)} />
            <span>Sertakan rincian Pencoretan (TMS) per kategori</span>
          </label>
        ) : null}

        {activeTab === 'disabilitas' ? (
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 7, fontSize: '0.8rem', fontWeight: 600, marginBottom: 8, cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={includeDisabilitas}
              onChange={(e) => setIncludeDisabilitas(e.target.checked)}
            />
            <span>Sertakan rincian Pemilih Disabilitas (6 ragam)</span>
          </label>
        ) : null}

        <div style={{ maxHeight: '42vh', overflow: 'auto', border: '1px solid var(--border)', borderRadius: 10 }}>
          {activeTab === 'aktif' ? (
            <table className="pdpb-table" style={{ minInlineSize: '100%' }}>
              <thead>
                <tr>
                  <th>{unitLabel}</th>
                  <th>TPS</th>
                  <th>Laki-laki</th>
                  <th>Perempuan</th>
                  <th>Total Aktif</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, idx) => {
                  const rowTot = (parseIntField(r.lk) ?? 0) + (parseIntField(r.pr) ?? 0);
                  return (
                    <tr key={r.region}>
                      <th scope="row">{titleCase(r.region)}</th>
                      <td>
                        <input
                          type="text"
                          className="text-input manual-grid-input"
                          value={r.tps}
                          onChange={(e) => updateRowField(idx, 'tps', e.target.value)}
                        />
                      </td>
                      <td>
                        <input
                          type="text"
                          className="text-input manual-grid-input wide"
                          value={r.lk}
                          onChange={(e) => updateRowField(idx, 'lk', e.target.value)}
                        />
                      </td>
                      <td>
                        <input
                          type="text"
                          className="text-input manual-grid-input wide"
                          value={r.pr}
                          onChange={(e) => updateRowField(idx, 'pr', e.target.value)}
                        />
                      </td>
                      <td className="num" style={{ fontWeight: 700 }}>{fmtInt(rowTot)}</td>
                    </tr>
                  );
                })}
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">TOTAL</th>
                  <td className="num">{fmtInt(totals.tps)}</td>
                  <td className="num">{fmtInt(totals.lk)}</td>
                  <td className="num">{fmtInt(totals.pr)}</td>
                  <td className="num">{fmtInt(totals.lk + totals.pr)}</td>
                </tr>
              </tfoot>
            </table>
          ) : null}

          {activeTab === 'baru_ubah' ? (
            <table className="pdpb-table" style={{ minInlineSize: 640, opacity: includeBaruUbah ? 1 : 0.55 }}>
              <thead>
                <tr>
                  <th>{unitLabel}</th>
                  <th>Baru L</th>
                  <th>Baru P</th>
                  <th>Total Baru</th>
                  <th>Ubah L</th>
                  <th>Ubah P</th>
                  <th>Total Ubah</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, idx) => {
                  const tb = (parseIntField(r.baru_lk) ?? 0) + (parseIntField(r.baru_pr) ?? 0);
                  const tu = (parseIntField(r.ubah_lk) ?? 0) + (parseIntField(r.ubah_pr) ?? 0);
                  return (
                    <tr key={r.region}>
                      <th scope="row">{titleCase(r.region)}</th>
                      <td>
                        <input
                          type="text"
                          disabled={!includeBaruUbah}
                          className="text-input manual-grid-input"
                          value={r.baru_lk}
                          onChange={(e) => updateRowField(idx, 'baru_lk', e.target.value)}
                        />
                      </td>
                      <td>
                        <input
                          type="text"
                          disabled={!includeBaruUbah}
                          className="text-input manual-grid-input"
                          value={r.baru_pr}
                          onChange={(e) => updateRowField(idx, 'baru_pr', e.target.value)}
                        />
                      </td>
                      <td className="num" style={{ fontWeight: 700 }}>{fmtInt(tb)}</td>
                      <td>
                        <input
                          type="text"
                          disabled={!includeBaruUbah}
                          className="text-input manual-grid-input"
                          value={r.ubah_lk}
                          onChange={(e) => updateRowField(idx, 'ubah_lk', e.target.value)}
                        />
                      </td>
                      <td>
                        <input
                          type="text"
                          disabled={!includeBaruUbah}
                          className="text-input manual-grid-input"
                          value={r.ubah_pr}
                          onChange={(e) => updateRowField(idx, 'ubah_pr', e.target.value)}
                        />
                      </td>
                      <td className="num" style={{ fontWeight: 700 }}>{fmtInt(tu)}</td>
                    </tr>
                  );
                })}
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">TOTAL</th>
                  <td colSpan={2} />
                  <td className="num">{fmtInt(totals.baru)}</td>
                  <td colSpan={2} />
                  <td className="num">{fmtInt(totals.ubah)}</td>
                </tr>
              </tfoot>
            </table>
          ) : null}

          {activeTab === 'tms' ? (
            <table className="pdpb-table" style={{ minInlineSize: 820, opacity: includeTms ? 1 : 0.55 }}>
              <thead>
                <tr>
                  <th>{unitLabel}</th>
                  {TMS_HEADERS.map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                  <th>Total TMS</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, idx) => {
                  const rowTms = r.tms.reduce((s, v) => s + (parseIntField(v) ?? 0), 0);
                  return (
                    <tr key={r.region}>
                      <th scope="row">{titleCase(r.region)}</th>
                      {r.tms.map((val, cIdx) => (
                        <td key={TMS_HEADERS[cIdx]}>
                          <input
                            type="text"
                            disabled={!includeTms}
                            className="text-input manual-grid-input"
                            style={{ width: 62 }}
                            value={val}
                            onChange={(e) => updateRowArray(idx, 'tms', cIdx, e.target.value)}
                          />
                        </td>
                      ))}
                      <td className="num" style={{ fontWeight: 700 }}>{fmtInt(rowTms)}</td>
                    </tr>
                  );
                })}
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">TOTAL</th>
                  <td colSpan={8} />
                  <td className="num">{fmtInt(totals.tms)}</td>
                </tr>
              </tfoot>
            </table>
          ) : null}

          {activeTab === 'disabilitas' ? (
            <table className="pdpb-table" style={{ minInlineSize: 700, opacity: includeDisabilitas ? 1 : 0.55 }}>
              <thead>
                <tr>
                  <th>{unitLabel}</th>
                  {DIS_HEADERS.map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                  <th>Total</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, idx) => {
                  const rowDis = r.disabilitas.reduce((s, v) => s + (parseIntField(v) ?? 0), 0);
                  return (
                    <tr key={r.region}>
                      <th scope="row">{titleCase(r.region)}</th>
                      {r.disabilitas.map((val, cIdx) => (
                        <td key={DIS_HEADERS[cIdx]}>
                          <input
                            type="text"
                            disabled={!includeDisabilitas}
                            className="text-input manual-grid-input"
                            style={{ width: 66 }}
                            value={val}
                            onChange={(e) => updateRowArray(idx, 'disabilitas', cIdx, e.target.value)}
                          />
                        </td>
                      ))}
                      <td className="num" style={{ fontWeight: 700 }}>{fmtInt(rowDis)}</td>
                    </tr>
                  );
                })}
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">TOTAL</th>
                  <td colSpan={6} />
                  <td className="num">{fmtInt(totals.dis)}</td>
                </tr>
              </tfoot>
            </table>
          ) : null}
        </div>

        {error ? (
          <p style={{ color: 'var(--crimson)', fontSize: '0.8rem', margin: '10px 0 0' }}>{error}</p>
        ) : null}

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 14 }}>
          <button type="button" className="btn" onClick={onClose}>
            Batal
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            Simpan Periode Manual
          </button>
        </div>
      </form>
    </TopLayerDialog>
  );
}
