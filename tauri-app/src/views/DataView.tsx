import { useMemo, useRef, useState } from 'react';
import {
  DivergingHBarChart,
  DonutChart,
  PairedHBarChart,
  SimpleHBarChart,
  StackedHBarChart,
  StackedPercentHBarChart,
  type StackedBarDatum,
} from '../components/Charts';
import type { AppState, RegionSummary, VolatilityRow } from '../types';
import { DIS_LABELS, fmtDec1, fmtDec2, fmtInt, fmtSigned, titleCase, TMS_LABELS } from '../utils/format';

const TMS_COLORS = ['#C62828', '#EF6C00', '#6A1B9A', '#1565C0', '#00838F', '#2E7D32', '#8D6E00', '#AD1457'];
const DIS_COLORS = ['#1565C0', '#EF6C00', '#2E7D32', '#C62828', '#6A1B9A', '#00838F'];
const OTHER_CAT_COLOR = '#94A3B8';

function buildTopStackedRows(
  rows: Array<[string, RegionSummary]>,
  labels: readonly string[],
  colors: readonly string[],
  getCounts: (r: RegionSummary) => number[],
  getDenom: (r: RegionSummary) => number,
  scaleFactor: number,
  formatTotal: (val: number, rawSum: number) => string,
  extraTooltipFn?: (r: RegionSummary, scaledSum: number) => string,
): {
  data: StackedBarDatum[];
  legend: Array<{ key: string; label: string; color: string }>;
} {
  const catTotals = labels.map((_, idx) =>
    rows.reduce((acc, [, r]) => acc + (getCounts(r)[idx] ?? 0), 0),
  );
  const rankedIdxs = labels
    .map((_, idx) => idx)
    .filter((idx) => catTotals[idx] > 0)
    .sort((a, b) => catTotals[b] - catTotals[a]);
  const topIdxs = rankedIdxs.slice(0, 3);
  const restIdxs = rankedIdxs.slice(3);

  const legend = topIdxs.map((idx) => ({
    key: labels[idx],
    label: labels[idx],
    color: colors[idx] || OTHER_CAT_COLOR,
  }));
  if (restIdxs.length > 0) {
    legend.push({ key: '__other__', label: 'Lainnya', color: OTHER_CAT_COLOR });
  }

  const data: StackedBarDatum[] = rows
    .map(([name, r]) => {
      const counts = getCounts(r);
      const denom = getDenom(r);
      const rawSum = labels.reduce((acc, _lbl, i) => acc + (counts[i] ?? 0), 0);
      const mult = scaleFactor === 1 ? 1 : (denom > 0 ? scaleFactor / denom : 0);
      const segments = topIdxs.map((idx) => {
        const c = counts[idx] ?? 0;
        return {
          key: labels[idx],
          label: labels[idx],
          value: c * mult,
          rawCount: c,
          color: colors[idx] || OTHER_CAT_COLOR,
        };
      });
      if (restIdxs.length > 0) {
        const restCount = restIdxs.reduce((acc, idx) => acc + (counts[idx] ?? 0), 0);
        segments.push({
          key: '__other__',
          label: 'Lainnya',
          value: restCount * mult,
          rawCount: restCount,
          color: OTHER_CAT_COLOR,
        });
      }
      const total = segments.reduce((acc, s) => acc + s.value, 0);
      return {
        key: name,
        label: titleCase(name),
        total,
        totalLabel: formatTotal(total, rawSum),
        segments,
        extraTooltip: extraTooltipFn?.(r, total),
      };
    })
    .sort((a, b) => b.total - a.total);

  return { data, legend };
}

interface DataViewProps {
  state: AppState;
  busy: boolean;
  onExportExcel: () => void;
  onOpenRegion: (region: string) => void;
  onNotify: (msg: string) => void;
}

type DataTab = 'forma' | 'tms' | 'baru' | 'dis' | 'gender' | 'growth';

interface ColDef {
  key: string;
  label: string;
  type: 'text' | 'number';
  get: (name: string, r: RegionSummary, v?: VolatilityRow) => number | string;
  render?: (val: number | string) => string;
  color?: (val: number) => string | undefined;
}

const collator = new Intl.Collator('id', { numeric: true, sensitivity: 'base' });

export function DataView({
  state,
  busy,
  onExportExcel,
  onOpenRegion,
  onNotify,
}: DataViewProps) {
  const [tab, setTab] = useState<DataTab>('forma');
  const [viewMode, setViewMode] = useState<'chart' | 'table'>('chart');
  const [tmsMetric, setTmsMetric] = useState<'count' | 'pct'>('count');
  const [disMetric, setDisMetric] = useState<'count' | 'per1k'>('count');
  const [genderScope, setGenderScope] = useState<'aktif' | 'baru' | 'ubah'>('aktif');
  const [search, setSearch] = useState('');
  const [sortCol, setSortCol] = useState<{ key: string; dir: 'ascending' | 'descending' } | null>(null);
  const [sortStatus, setSortStatus] = useState('');
  const tableRef = useRef<HTMLTableElement>(null);

  const summary = state.summary && 'per_kec' in state.summary ? state.summary : null;
  const unitLabel = state.profile.sub_unit_label || 'Kecamatan';
  const volMap = state.volatility || {};

  const colsByTab = useMemo<Record<DataTab, ColDef[]>>(() => ({
    forma: [
      { key: 'name', label: unitLabel, type: 'text', get: (n) => titleCase(n) },
      { key: 'c3', label: 'Awal (C3)', type: 'number', get: (_n, r) => r.c3 },
      { key: 'tms_sum', label: 'TMS (−)', type: 'number', get: (_n, r) => r.tms_sum, color: () => 'var(--crimson)' },
      { key: 'total_baru', label: 'Baru (+)', type: 'number', get: (_n, r) => r.total_baru, color: () => 'var(--emerald)' },
      { key: 'hasil_form_a', label: 'Hasil BA', type: 'number', get: (_n, r) => r.hasil_form_a },
      { key: 'total_kpu', label: 'Sidalih', type: 'number', get: (_n, r) => r.total_kpu },
      { key: 'diff', label: 'Selisih', type: 'number', get: (_n, r) => r.diff, render: (v) => fmtSigned(Number(v)), color: (v) => (v !== 0 ? 'var(--crimson)' : undefined) },
      { key: 'tps', label: 'TPS', type: 'number', get: (_n, r) => r.tps },
      { key: 'dis_tot', label: 'Disabilitas', type: 'number', get: (_n, r) => r.dis_list.slice(0, 6).reduce((a, b) => a + b, 0) },
    ],
    tms: [
      { key: 'name', label: unitLabel, type: 'text', get: (n) => titleCase(n) },
      ...TMS_LABELS.map((lbl, idx) => ({
        key: `t${idx}`,
        label: lbl,
        type: 'number' as const,
        get: (_n: string, r: RegionSummary) => r.tms_list[idx] ?? 0,
        color: idx === 0 ? (v: number) => (v === 0 ? 'var(--amber)' : undefined) : undefined,
      })),
      { key: 'tms_sum', label: 'Total TMS', type: 'number', get: (_n, r) => r.tms_sum, color: () => 'var(--crimson)' },
    ],
    baru: [
      { key: 'name', label: unitLabel, type: 'text', get: (n) => titleCase(n) },
      { key: 'baru_lk', label: 'Baru L', type: 'number', get: (_n, r) => r.baru_lk, color: () => 'var(--emerald)' },
      { key: 'baru_pr', label: 'Baru P', type: 'number', get: (_n, r) => r.baru_pr, color: () => 'var(--emerald)' },
      { key: 'total_baru', label: 'Total Baru', type: 'number', get: (_n, r) => r.total_baru, color: () => 'var(--emerald)' },
      { key: 'ubah_lk', label: 'Ubah L', type: 'number', get: (_n, r) => r.ubah_lk },
      { key: 'ubah_pr', label: 'Ubah P', type: 'number', get: (_n, r) => r.ubah_pr },
      { key: 'total_ubah', label: 'Total Ubah', type: 'number', get: (_n, r) => r.total_ubah },
      { key: 'baru_pct', label: '% Baru/Aktif', type: 'number', get: (_n, r) => (r.total_kpu ? (r.total_baru / r.total_kpu) * 100 : 0), render: (v) => `${fmtDec2(Number(v))}%` },
    ],
    dis: [
      { key: 'name', label: unitLabel, type: 'text', get: (n) => titleCase(n) },
      ...DIS_LABELS.map((lbl, idx) => ({
        key: `d${idx}`,
        label: lbl,
        type: 'number' as const,
        get: (_n: string, r: RegionSummary) => r.dis_list[idx] ?? 0,
      })),
      { key: 'dis_tot', label: 'Total Disabilitas', type: 'number', get: (_n, r) => r.dis_list.slice(0, 6).reduce((a, b) => a + b, 0) },
    ],
    gender: [
      { key: 'name', label: unitLabel, type: 'text', get: (n) => titleCase(n) },
      { key: 'lk', label: 'Aktif L', type: 'number', get: (_n, r) => r.lk },
      { key: 'pr', label: 'Aktif P', type: 'number', get: (_n, r) => r.pr },
      { key: 'lk_p', label: '% L', type: 'number', get: (_n, r) => (r.lk + r.pr ? (r.lk / (r.lk + r.pr)) * 100 : 0), render: (v) => `${fmtDec1(Number(v))}%` },
      { key: 'pr_p', label: '% P', type: 'number', get: (_n, r) => (r.lk + r.pr ? (r.pr / (r.lk + r.pr)) * 100 : 0), render: (v) => `${fmtDec1(Number(v))}%` },
      { key: 'sr', label: 'Rasio L/P', type: 'number', get: (_n, r) => (r.pr ? (r.lk / r.pr) * 100 : 0), render: (v) => fmtDec1(Number(v)) },
      { key: 'baru_lk', label: 'Baru L', type: 'number', get: (_n, r) => r.baru_lk },
      { key: 'baru_pr', label: 'Baru P', type: 'number', get: (_n, r) => r.baru_pr },
      { key: 'ubah_lk', label: 'Ubah L', type: 'number', get: (_n, r) => r.ubah_lk },
      { key: 'ubah_pr', label: 'Ubah P', type: 'number', get: (_n, r) => r.ubah_pr },
    ],
    growth: [
      { key: 'name', label: unitLabel, type: 'text', get: (n) => titleCase(n) },
      { key: 'c3', label: 'Awal', type: 'number', get: (_n, r) => r.c3 },
      { key: 'baru', label: 'Baru (+)', type: 'number', get: (_n, r) => r.total_baru, color: () => 'var(--emerald)' },
      { key: 'tms', label: 'TMS (−)', type: 'number', get: (_n, r) => r.tms_sum, color: () => 'var(--crimson)' },
      { key: 'total_kpu', label: 'Akhir', type: 'number', get: (_n, r) => r.total_kpu },
      { key: 'net', label: 'Naik/Turun', type: 'number', get: (_n, r) => r.net_growth, render: (v) => fmtSigned(Number(v)), color: (v) => (v > 0 ? 'var(--emerald)' : v < 0 ? 'var(--crimson)' : undefined) },
      { key: 'pct', label: '% Tumbuh', type: 'number', get: (_n, r) => (r.c3 ? (r.net_growth / r.c3) * 100 : 0), render: (v) => `${fmtDec2(Number(v))}%` },
      { key: 'churn', label: 'Laju Mutasi', type: 'number', get: (n, r, v) => v?.churn_rate ?? (r.total_kpu ? ((r.total_baru + r.tms_sum) / r.total_kpu) * 100 : 0), render: (v) => `${fmtDec2(Number(v))}%` },
      { key: 'kelompok', label: 'Kelompok', type: 'text', get: (_n, _r, v) => v?.tier || 'Perubahan rendah' },
    ],
  }), [unitLabel]);

  const cols = colsByTab[tab];

  const entries = useMemo(() => {
    if (!summary) return [];
    const q = search.trim().toLowerCase();
    const list = Object.entries(summary.per_kec).filter(([name]) => !q || name.toLowerCase().includes(q));
    if (!sortCol) return list;
    const col = cols.find((c) => c.key === sortCol.key);
    if (!col) return list;
    const factor = sortCol.dir === 'ascending' ? 1 : -1;
    return [...list].sort(([na, ra], [nb, rb]) => {
      const va = col.get(na, ra, volMap[na]);
      const vb = col.get(nb, rb, volMap[nb]);
      return col.type === 'number'
        ? factor * (Number(va) - Number(vb))
        : factor * collator.compare(String(va), String(vb));
    });
  }, [summary, search, sortCol, cols, volMap]);

  if (!summary) {
    return (
      <div className="card">
        <h2 className="card-title">Belum ada data aktif</h2>
        <p className="card-sub">Buka data periode di menu <strong>Pustaka &amp; Arsip</strong> atau tombol <strong>Buka Data</strong>.</p>
      </div>
    );
  }

  const handleSort = (col: ColDef) => {
    const nextDir: 'ascending' | 'descending' =
      sortCol?.key === col.key && sortCol.dir === 'ascending' ? 'descending' : 'ascending';
    const apply = () => {
      setSortCol({ key: col.key, dir: nextDir });
      setSortStatus(`Diurutkan berdasarkan ${col.label}, ${nextDir === 'ascending' ? 'menaik' : 'menurun'}, ${entries.length} baris`);
    };
    const tbl = tableRef.current as (HTMLTableElement & { startViewTransition?: (cb: () => void) => void }) | null;
    if (tbl?.startViewTransition) tbl.startViewTransition(apply);
    else apply();
  };

  const handleCopyTsv = async () => {
    const header = cols.map((c) => c.label).join('\t');
    const lines = entries.map(([name, row]) =>
      cols.map((c) => {
        const val = c.get(name, row, volMap[name]);
        return c.render ? c.render(val) : typeof val === 'number' ? fmtInt(val) : val;
      }).join('\t'),
    );
    await navigator.clipboard.writeText([header, ...lines].join('\n'));
    onNotify('Tabel berhasil disalin sebagai TSV ke clipboard.');
  };

  const filteredRows = entries;

  return (
    <div className="view-enter" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="card">
        <div className="table-toolbar" style={{ marginBottom: 14 }}>
          <div className="seg" role="group" aria-label="Pilih tab data">
            {(
              [
                ['forma', 'Rekap Pemilih'],
                ['tms', 'TMS'],
                ['baru', 'Baru & Perbaikan'],
                ['dis', 'Disabilitas'],
                ['gender', 'Proporsi Gender'],
                ['growth', 'Pertumbuhan'],
              ] as const
            ).map(([k, lbl]) => (
              <button
                key={k}
                type="button"
                aria-pressed={tab === k}
                onClick={() => {
                  setTab(k);
                  setSortCol(null);
                }}
              >
                {lbl}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <div className="seg" role="group" aria-label="Mode tampilan">
              <button type="button" aria-pressed={viewMode === 'chart'} onClick={() => setViewMode('chart')}>
                Grafik
              </button>
              <button type="button" aria-pressed={viewMode === 'table'} onClick={() => setViewMode('table')}>
                Tabel
              </button>
            </div>
            <input
              type="search"
              className="search-input"
              placeholder={`Cari ${unitLabel.toLowerCase()}…`}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            {viewMode === 'table' ? (
              <button type="button" className="btn" onClick={() => void handleCopyTsv()}>
                Salin TSV
              </button>
            ) : null}
            <button type="button" className="btn btn-primary" disabled={busy} onClick={onExportExcel}>
              Ekspor Excel
            </button>
          </div>
        </div>

        {/* CHART MODE */}
        {viewMode === 'chart' ? (
          <>
            {tab === 'forma' ? (
              <div className="chart-split">
                <div className="chart-subcard">
                  <h3 style={{ margin: '0 0 8px', fontSize: '0.9rem' }}>
                    Pemilih Aktif per {unitLabel} menurut Jenis Kelamin
                  </h3>
                  <PairedHBarChart
                    data={[...filteredRows]
                      .sort((a, b) => b[1].total_kpu - a[1].total_kpu)
                      .map(([n, r]) => ({
                        key: n,
                        label: titleCase(n),
                        a: r.lk,
                        b: r.pr,
                        tooltip: `${titleCase(n)} · Total: ${fmtInt(r.total_kpu)} · L: ${fmtInt(r.lk)} · P: ${fmtInt(r.pr)}`,
                      }))}
                    labelA="Laki-laki"
                    labelB="Perempuan"
                    colorA="var(--blue)"
                    colorB="light-dark(#DB2777, #F472B6)"
                    onSelect={onOpenRegion}
                  />
                </div>
                <div className="chart-subcard">
                  <DonutChart
                    title="Komposisi Gender Pemilih Aktif"
                    segments={[
                      { label: 'Laki-laki', value: summary.tot_lk, color: 'var(--blue)' },
                      { label: 'Perempuan', value: summary.tot_pr, color: 'light-dark(#DB2777, #F472B6)' },
                    ]}
                  />
                </div>
              </div>
            ) : null}

            {tab === 'tms' ? (() => {
              const tmsStacked = buildTopStackedRows(
                filteredRows,
                TMS_LABELS,
                TMS_COLORS,
                (r) => r.tms_list.slice(0, TMS_LABELS.length),
                (r) => r.c3 || 0,
                tmsMetric === 'count' ? 1 : 100,
                (val) => (tmsMetric === 'count' ? fmtInt(val) : `${fmtDec2(val)}%`),
                (r) => (tmsMetric === 'pct' ? `Awal: ${fmtInt(r.c3)} pemilih` : ''),
              );
              return (
                <div>
                  <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 12 }}>
                    <div className="seg" role="group" aria-label="Ukuran TMS">
                      <button type="button" aria-pressed={tmsMetric === 'count'} onClick={() => setTmsMetric('count')}>
                        Jumlah
                      </button>
                      <button type="button" aria-pressed={tmsMetric === 'pct'} onClick={() => setTmsMetric('pct')}>
                        % dari Pemilih Awal
                      </button>
                    </div>
                  </div>
                  <div className="chart-split">
                    <div className="chart-subcard">
                      <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>
                        Alasan TMS per {unitLabel} (3 Terbesar + Lainnya)
                      </h3>
                      <StackedHBarChart
                        data={tmsStacked.data}
                        legend={tmsStacked.legend}
                        unit={tmsMetric === 'pct' ? '%' : ''}
                        onSelect={onOpenRegion}
                      />
                    </div>
                    <div className="chart-subcard">
                      <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>Penyebab Pencoretan TMS</h3>
                      <SimpleHBarChart
                        data={TMS_LABELS.map((lbl, idx) => ({
                          key: lbl,
                          label: lbl,
                          value: summary.tot_tms_cats[idx] ?? 0,
                          color: TMS_COLORS[idx] || 'var(--amber)',
                        }))
                          .filter((x) => x.value > 0)
                          .sort((a, b) => b.value - a.value)
                          .map((x) => ({
                            ...x,
                            valueLabel: `${fmtInt(x.value)} (${fmtDec1(summary.tot_tms ? (x.value / summary.tot_tms) * 100 : 0)}%)`,
                          }))}
                        defaultColor="var(--amber)"
                      />
                    </div>
                  </div>
                </div>
              );
            })() : null}

            {tab === 'baru' ? (
              <div className="chart-split">
                <div className="chart-subcard">
                  <h3 style={{ margin: '0 0 8px', fontSize: '0.9rem' }}>
                    Pemilih Baru &amp; Perbaikan Data per {unitLabel}
                  </h3>
                  <PairedHBarChart
                    data={[...filteredRows]
                      .sort((a, b) => (b[1].total_baru + b[1].total_ubah) - (a[1].total_baru + a[1].total_ubah))
                      .map(([n, r]) => ({
                        key: n,
                        label: titleCase(n),
                        a: r.total_baru,
                        b: r.total_ubah,
                      }))}
                    labelA="Pemilih Baru"
                    labelB="Perbaikan Data"
                    colorA="var(--emerald)"
                    colorB="var(--violet)"
                    onSelect={onOpenRegion}
                  />
                </div>
                <div className="chart-subcard">
                  <DonutChart
                    title="Komposisi Aktivitas Baru vs Ubah Data"
                    segments={[
                      { label: 'Pemilih Baru', value: summary.tot_baru, color: 'var(--emerald)' },
                      { label: 'Perbaikan Data', value: summary.tot_ubah, color: 'var(--violet)' },
                    ]}
                  />
                </div>
              </div>
            ) : null}

            {tab === 'dis' ? (() => {
              const disStacked = buildTopStackedRows(
                filteredRows,
                DIS_LABELS,
                DIS_COLORS,
                (r) => r.dis_list.slice(0, 6),
                (r) => r.total_kpu || 0,
                disMetric === 'count' ? 1 : 1000,
                (val) => (disMetric === 'count' ? fmtInt(val) : `${fmtDec2(val)}‰`),
                (r) => (disMetric === 'per1k' ? `Aktif: ${fmtInt(r.total_kpu)} pemilih` : ''),
              );
              const totDisSum = DIS_LABELS.reduce((acc, _lbl, i) => acc + (summary.tot_dis_cats[i] ?? 0), 0);
              return (
                <div>
                  <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 12 }}>
                    <div className="seg" role="group" aria-label="Ukuran Disabilitas">
                      <button type="button" aria-pressed={disMetric === 'count'} onClick={() => setDisMetric('count')}>
                        Jumlah
                      </button>
                      <button type="button" aria-pressed={disMetric === 'per1k'} onClick={() => setDisMetric('per1k')}>
                        Per 1.000 Pemilih
                      </button>
                    </div>
                  </div>
                  <div className="chart-split">
                    <div className="chart-subcard">
                      <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>
                        Ragam Disabilitas per {unitLabel} (3 Terbesar + Lainnya)
                      </h3>
                      <StackedHBarChart
                        data={disStacked.data}
                        legend={disStacked.legend}
                        unit={disMetric === 'per1k' ? '‰' : ''}
                        onSelect={onOpenRegion}
                      />
                    </div>
                    <div className="chart-subcard">
                      <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>Ragam Disabilitas Tercatat</h3>
                      <SimpleHBarChart
                        data={DIS_LABELS.map((lbl, idx) => {
                          const val = summary.tot_dis_cats[idx] ?? 0;
                          return {
                            key: lbl,
                            label: lbl,
                            value: val,
                            valueLabel: `${fmtInt(val)} (${fmtDec1(totDisSum ? (val / totDisSum) * 100 : 0)}%)`,
                            color: DIS_COLORS[idx] || 'var(--blue)',
                          };
                        }).sort((a, b) => b.value - a.value)}
                        defaultColor="var(--blue)"
                      />
                    </div>
                  </div>
                </div>
              );
            })() : null}

            {tab === 'gender' ? (
              <div>
                <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 12, gap: 8, alignItems: 'center' }}>
                  <span style={{ fontSize: '0.8rem', color: 'var(--ink-soft)' }}>Cakupan:</span>
                  <select
                    className="period-select"
                    value={genderScope}
                    onChange={(e) => setGenderScope(e.target.value as 'aktif' | 'baru' | 'ubah')}
                  >
                    <option value="aktif">Pemilih Aktif</option>
                    <option value="baru">Pemilih Baru</option>
                    <option value="ubah">Perbaikan Data</option>
                  </select>
                </div>
                <div className="chart-split">
                  <div className="chart-subcard">
                    <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>
                      Proporsi L/P per {unitLabel}
                    </h3>
                    <StackedPercentHBarChart
                      data={filteredRows.map(([n, r]) => ({
                        key: n,
                        label: titleCase(n),
                        a: genderScope === 'aktif' ? r.lk : genderScope === 'baru' ? r.baru_lk : r.ubah_lk,
                        b: genderScope === 'aktif' ? r.pr : genderScope === 'baru' ? r.baru_pr : r.ubah_pr,
                      }))}
                      onSelect={onOpenRegion}
                    />
                  </div>
                  <div className="chart-subcard">
                    <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>
                      Rasio Jenis Kelamin Aktif (L per 100 P)
                    </h3>
                    <DivergingHBarChart
                      data={[...filteredRows]
                        .filter(([, r]) => r.pr > 0)
                        .map(([n, r]) => {
                          const sr = (r.lk / r.pr) * 100;
                          return {
                            key: n,
                            label: titleCase(n),
                            value: sr,
                            valueLabel: fmtDec1(sr),
                            color: sr >= 100 ? 'var(--blue)' : 'light-dark(#DB2777, #F472B6)',
                          };
                        })
                        .sort((a, b) => b.value - a.value)}
                      center={100}
                      band={{ min: 88, max: 118, label: '88–118' }}
                      refLine={
                        summary.tot_pr > 0
                          ? {
                              value: (summary.tot_lk / summary.tot_pr) * 100,
                              label: `Rata-rata ${fmtDec1((summary.tot_lk / summary.tot_pr) * 100)}`,
                              color: 'var(--emerald)',
                            }
                          : undefined
                      }
                      onSelect={onOpenRegion}
                    />
                  </div>
                </div>
              </div>
            ) : null}

            {tab === 'growth' ? (
              <div className="chart-split">
                <div className="chart-subcard">
                  <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>
                    Pertumbuhan Bersih per {unitLabel} (Baru − TMS)
                  </h3>
                  <DivergingHBarChart
                    data={[...filteredRows]
                      .map(([n, r]) => ({
                        key: n,
                        label: titleCase(n),
                        value: r.net_growth,
                        valueLabel: fmtSigned(r.net_growth),
                      }))
                      .sort((a, b) => b.value - a.value)}
                    center={0}
                    onSelect={onOpenRegion}
                  />
                </div>
                <div className="chart-subcard">
                  <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>
                    Laju Aktivitas Mutasi (% Churn)
                  </h3>
                  <SimpleHBarChart
                    data={[...filteredRows]
                      .map(([n, r]) => {
                        const rate = volMap[n]?.churn_rate ?? (r.total_kpu ? ((r.total_baru + r.tms_sum) / r.total_kpu) * 100 : 0);
                        return {
                          key: n,
                          label: titleCase(n),
                          value: rate,
                          valueLabel: `${fmtDec2(rate)}%`,
                          color: volMap[n]?.color || 'var(--blue)',
                        };
                      })
                      .sort((a, b) => b.value - a.value)}
                    onSelect={onOpenRegion}
                  />
                </div>
              </div>
            ) : null}
          </>
        ) : (
          /* TABLE MODE */
          <>
            <div role="status" className="sr-only">{sortStatus}</div>
            <div tabIndex={0} role="region" aria-labelledby="dataTableCaption" className="table-wrapper">
              <table ref={tableRef} className="pdpb-table">
                <caption id="dataTableCaption">
                  {state.active_period_label} — klik judul kolom untuk mengurutkan atau nama {unitLabel.toLowerCase()} untuk rincian
                </caption>
                <thead>
                  <tr>
                    {cols.map((c) => (
                      <th
                        key={c.key}
                        scope="col"
                        aria-sort={sortCol?.key === c.key ? sortCol.dir : undefined}
                      >
                        <button type="button" aria-description="Sortable" onClick={() => handleSort(c)}>
                          <span>{c.label}</span>
                          <span className="sort-indicator" aria-hidden="true" />
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {entries.map(([name, row]) => (
                    <tr key={name}>
                      <th scope="row">
                        <button type="button" className="row-link" onClick={() => onOpenRegion(name)}>
                          {titleCase(name)}
                        </button>
                      </th>
                      {cols.slice(1).map((c) => {
                        const val = c.get(name, row, volMap[name]);
                        const numVal = Number(val);
                        const text = c.render ? c.render(val) : typeof val === 'number' ? fmtInt(numVal) : String(val);
                        return (
                          <td
                            key={c.key}
                            data-label={c.label}
                            style={{ color: typeof val === 'number' ? c.color?.(numVal) : undefined }}
                          >
                            {text}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
                {tab !== 'gender' && tab !== 'growth' ? (
                  <tfoot>
                    <tr>
                      <th scope="row">TOTAL ({entries.length})</th>
                      {cols.slice(1).map((c) => {
                        const total = entries.reduce((acc, [n, r]) => acc + Number(c.get(n, r, volMap[n])), 0);
                        return (
                          <td key={c.key}>
                            {c.key === 'baru_pct'
                              ? `${fmtDec2(summary.tot_kpu ? (summary.tot_baru / summary.tot_kpu) * 100 : 0)}%`
                              : c.render
                                ? c.render(total)
                                : fmtInt(total)}
                          </td>
                        );
                      })}
                    </tr>
                  </tfoot>
                ) : null}
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
