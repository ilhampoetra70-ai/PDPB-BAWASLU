import { useState } from 'react';
import {
  DonutChart,
  PairedHBarChart,
  SimpleHBarChart,
  TrendProjectionChart,
} from '../components/Charts';
import type { AppState } from '../types';
import { fmtDec1, fmtDec2, fmtInt, fmtSigned, titleCase, TMS_LABELS } from '../utils/format';

interface OverviewViewProps {
  state: AppState;
  onOpenRegion: (region: string) => void;
}

export function OverviewView({ state, onOpenRegion }: OverviewViewProps) {
  const [mutMode, setMutMode] = useState<'count' | 'pct'>('count');

  const summary = state.summary && 'per_kec' in state.summary ? state.summary : null;
  if (!summary) {
    return (
      <div className="card">
        <h2 className="card-title">Belum ada data aktif</h2>
        <p className="card-sub">
          Klik tombol <strong>Buka Data</strong> di pojok kanan atas untuk mengimpor berkas Sidalih (.mhtml/.html) atau salinan data (.pdpb).
        </p>
      </div>
    );
  }

  const unitPlural = state.profile.sub_unit_plural || 'kecamatan';
  const rows = Object.entries(summary.per_kec)
    .map(([name, d]) => ({ name, ...d }))
    .sort((a, b) => Math.max(b.total_baru, b.tms_sum) - Math.max(a.total_baru, a.tms_sum));

  const mutData = rows.map((r) => ({
    key: r.name,
    label: titleCase(r.name),
    a: mutMode === 'count' ? r.total_baru : r.total_kpu ? (r.total_baru / r.total_kpu) * 100 : 0,
    b: mutMode === 'count' ? r.tms_sum : r.total_kpu ? (r.tms_sum / r.total_kpu) * 100 : 0,
    net: r.net_growth,
    tooltip: `${titleCase(r.name)} · Aktif: ${fmtInt(r.total_kpu)} · Baru: +${fmtInt(r.total_baru)} · TMS: −${fmtInt(r.tms_sum)} · Bersih: ${fmtSigned(r.net_growth)}`,
  }));

  const netTotal = summary.tot_baru - summary.tot_tms;
  const netPct = summary.tot_c3 ? (netTotal / summary.tot_c3) * 100 : 0;
  const genderTotal = summary.tot_lk + summary.tot_pr;
  const lkPct = genderTotal ? (summary.tot_lk / genderTotal) * 100 : 50;
  const prPct = genderTotal ? (summary.tot_pr / genderTotal) * 100 : 50;
  const baruPct = summary.tot_kpu ? (summary.tot_baru / summary.tot_kpu) * 100 : 0;
  const tmsPct = summary.tot_c3 ? (summary.tot_tms / summary.tot_c3) * 100 : 0;
  const disTotal = summary.tot_dis_cats[6] ?? 0;
  const disPct = summary.tot_kpu ? (disTotal / summary.tot_kpu) * 100 : 0;
  const discrepCount = summary.discrepancies.length;
  const zeroDeathCount = state.analysis?.tms_screening.zero_mortality_count ?? 0;

  const TMS_COLORS = ['#A62639', '#C05621', '#6D28D9', '#1B365D', '#475569', '#2F6F4E', '#B45309', '#0F766E'];
  const tmsCauses = TMS_LABELS.map((label, idx) => ({
    key: label,
    label,
    value: summary.tot_tms_cats[idx] ?? 0,
    color: TMS_COLORS[idx] || 'var(--crimson)',
  }))
    .filter((x) => x.value > 0)
    .sort((a, b) => b.value - a.value)
    .map((x) => ({
      ...x,
      valueLabel: `${fmtInt(x.value)} (${fmtDec1(summary.tot_tms ? (x.value / summary.tot_tms) * 100 : 0)}%)`,
    }));

  const history = state.history || [];

  return (
    <div className="view-enter">
      {/* 4 Roomy KPI Cards */}
      <div className="kpi-grid">
        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Pemilih Aktif (Sidalih)</span>
            <span className="kpi-icon" style={{ background: 'var(--blue-bg)', color: 'var(--blue)' }}>
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2" />
                <circle cx="9" cy="7" r="4" />
                <path d="M23 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75" />
              </svg>
            </span>
          </div>
          <div className="kpi-main">
            <span className="kpi-value">{fmtInt(summary.tot_kpu)}</span>
            <span className={`kpi-delta ${netTotal >= 0 ? 'pill-success' : 'pill-danger'}`}>
              {netTotal >= 0 ? '↑' : '↓'} {fmtSigned(netTotal)} ({netTotal >= 0 ? '+' : ''}{fmtDec2(netPct)}%)
            </span>
          </div>
          <div className="kpi-foot">
            <div className="gender-bar">
              <div className="m" style={{ width: `${lkPct.toFixed(1)}%` }} />
              <div className="f" style={{ width: `${prPct.toFixed(1)}%` }} />
            </div>
            L: {fmtInt(summary.tot_lk)} ({fmtDec1(lkPct)}%) · P: {fmtInt(summary.tot_pr)} ({fmtDec1(prPct)}%)
          </div>
        </article>

        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Pemilih Baru</span>
            <span className="kpi-icon" style={{ background: 'var(--emerald-bg)', color: 'var(--emerald)' }}>
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M16 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2" />
                <circle cx="8.5" cy="7" r="4" />
                <path d="M20 8v6M23 11h-6" />
              </svg>
            </span>
          </div>
          <div className="kpi-main">
            <span className="kpi-value" style={{ color: 'var(--emerald)' }}>+{fmtInt(summary.tot_baru)}</span>
            <span className="kpi-delta pill-success">{fmtDec2(baruPct)}% dari aktif</span>
          </div>
          <div className="kpi-foot">
            L: {fmtInt(summary.tot_baru_lk)} · P: {fmtInt(summary.tot_baru_pr)} · Ubah: {fmtInt(summary.tot_ubah)}
          </div>
        </article>

        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Pemilih TMS (Dicoret)</span>
            <span className="kpi-icon" style={{ background: 'var(--crimson-bg)', color: 'var(--crimson)' }}>
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M16 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2" />
                <circle cx="8.5" cy="7" r="4" />
                <path d="M23 11h-6" />
              </svg>
            </span>
          </div>
          <div className="kpi-main">
            <span className="kpi-value" style={{ color: 'var(--crimson)' }}>−{fmtInt(summary.tot_tms)}</span>
            <span className="kpi-delta pill-danger">{fmtDec2(tmsPct)}% dari awal</span>
          </div>
          <div className="kpi-foot">
            Pindah: {fmtInt(summary.tot_pindah)} · Meninggal: {fmtInt(summary.tot_meninggal)} · Ganda: {fmtInt(summary.tot_ganda)}
          </div>
        </article>

        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Status &amp; Layanan</span>
            <span className="kpi-icon" style={{ background: 'var(--violet-bg)', color: 'var(--violet)' }}>
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M22 11.08V12a10 10 0 11-5.93-9.14" />
                <path d="M22 4L12 14.01l-3-3" />
              </svg>
            </span>
          </div>
          <div className="kpi-main">
            <span className="kpi-value">{discrepCount === 0 ? '100% Klop' : `${discrepCount} Selisih`}</span>
            <span className={`kpi-delta ${zeroDeathCount > 0 ? 'pill-warn' : 'pill-success'}`}>
              {zeroDeathCount > 0 ? `${zeroDeathCount} wil. 0 mati` : state.analysis?.readiness.status || 'Siap'}
            </span>
          </div>
          <div className="kpi-foot">
            {fmtInt(summary.tot_tps)} TPS · {fmtInt(disTotal)} Disabilitas ({fmtDec2(disPct)}%)
          </div>
        </article>
      </div>

      {/* Bento Grid */}
      <div className="bento-grid">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Mutasi Baru &amp; TMS per {state.profile.sub_unit_label}</h2>
              <p className="card-sub">
                Klik baris {unitPlural} mana saja untuk membuka rincian lengkap dan rekomendasi pengawasan.
              </p>
            </div>
            <div className="seg" role="group" aria-label="Satuan grafik mutasi">
              <button type="button" aria-pressed={mutMode === 'count'} onClick={() => setMutMode('count')}>
                Jumlah
              </button>
              <button type="button" aria-pressed={mutMode === 'pct'} onClick={() => setMutMode('pct')}>
                % Aktif
              </button>
            </div>
          </div>

          <PairedHBarChart
            data={mutData}
            labelA="Pemilih Baru"
            labelB="TMS (Dicoret)"
            formatValue={(v) => (mutMode === 'count' ? fmtInt(v) : `${fmtDec1(v)}%`)}
            showNet
            onSelect={onOpenRegion}
          />
        </div>

        <div className="bento-stack">
          <div className="card">
            <div className="card-header">
              <div>
                <h2 className="card-title">Komposisi Alasan TMS</h2>
                <p className="card-sub">Total {fmtInt(summary.tot_tms)} pencoretan tercatat</p>
              </div>
              <span className="pill">{tmsCauses.length} kategori aktif</span>
            </div>
            {tmsCauses.length ? (
              <SimpleHBarChart data={tmsCauses} defaultColor="var(--crimson)" />
            ) : (
              <p className="card-sub">Tidak ada pemilih TMS tercatat pada periode ini.</p>
            )}
          </div>

          <div className="card">
            <div className="card-header">
              <div>
                <h2 className="card-title">Alur Rekonsiliasi &amp; {history.length >= 2 ? 'Tren Antartriwulan' : 'Komposisi Gender'}</h2>
                <p className="card-sub">{state.analysis?.drivers.headline || 'Pencocokan Form A.DPB3 dengan Sidalih'}</p>
              </div>
            </div>
            <div className="eq-strip" aria-label="Persamaan rekonsiliasi Form A">
              <div>
                <span className="eq-num">{fmtInt(summary.tot_c3)}</span>
                <span className="eq-lbl">Awal (C3)</span>
              </div>
              <span className="eq-op">−</span>
              <div>
                <span className="eq-num" style={{ color: 'var(--crimson)' }}>{fmtInt(summary.tot_tms)}</span>
                <span className="eq-lbl">TMS</span>
              </div>
              <span className="eq-op">+</span>
              <div>
                <span className="eq-num" style={{ color: 'var(--emerald)' }}>{fmtInt(summary.tot_baru)}</span>
                <span className="eq-lbl">Baru</span>
              </div>
              <span className="eq-op">=</span>
              <div>
                <span className="eq-num" style={{ color: 'var(--navy)' }}>{fmtInt(summary.tot_kpu)}</span>
                <span className="eq-lbl">Sidalih ({fmtSigned(summary.tot_diff)})</span>
              </div>
            </div>

            {history.length >= 2 ? (
              <TrendProjectionChart
                compact
                points={history.map((h) => ({ label: h.period, value: h.total_kpu }))}
              />
            ) : (
              <DonutChart
                title="Komposisi Gender Pemilih Aktif"
                segments={[
                  { label: 'Laki-laki', value: summary.tot_lk, color: 'var(--blue)' },
                  { label: 'Perempuan', value: summary.tot_pr, color: 'light-dark(#DB2777, #F472B6)' },
                ]}
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
