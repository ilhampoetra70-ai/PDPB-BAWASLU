import { useEffect, useState } from 'react';
import { sidecarCall } from '../api';
import {
  DivergingHBarChart,
  RiskScatterChart,
  SimpleHBarChart,
  TrendProjectionChart,
} from '../components/Charts';
import type { AppState, ComparisonResult } from '../types';
import { fmtDec1, fmtDec2, fmtInt, fmtSigned, titleCase } from '../utils/format';

interface ComparisonViewProps {
  state: AppState;
  onOpenRegion: (region: string) => void;
  onOpenManualPeriod: () => void;
  onNotify: (msg: string) => void;
}

export function ComparisonView({ state, onOpenRegion, onOpenManualPeriod, onNotify }: ComparisonViewProps) {
  const [comp, setComp] = useState<ComparisonResult | null>(null);
  const [startPeriod, setStartPeriod] = useState('');
  const [endPeriod, setEndPeriod] = useState('');
  const [subTab, setSubTab] = useState<'grafik' | 'wilayah' | 'tabel' | 'ringkasan'>('grafik');
  const [chartType, setChartType] = useState<'trend' | 'growth'>('trend');
  const [volMode, setVolMode] = useState<'rank' | 'matrix' | 'table'>('rank');

  const history = state.history || [];

  useEffect(() => {
    if (history.length >= 2) {
      setStartPeriod((prev) => prev || history[0].period);
      setEndPeriod((prev) => prev || history[history.length - 1].period);
    }
  }, [history]);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const res = await sidecarCall<ComparisonResult>('get_comparison', {
          start_period: startPeriod || undefined,
          end_period: endPeriod || undefined,
        });
        if (active) setComp(res);
      } catch {
        if (active) setComp(null);
      }
    })();
    return () => {
      active = false;
    };
  }, [state.active_period, state.history.length, startPeriod, endPeriod]);

  const volMap = comp?.volatility || state.volatility || {};
  const volEntries = Object.entries(volMap).sort((a, b) => b[1].churn_rate - a[1].churn_rate);
  const unitLabel = state.profile.sub_unit_label || 'Kecamatan';

  const summaryNarrative = comp?.ready
    ? `Perbandingan ${comp.base_label} → ${comp.target_label}:\n` +
      `• Perubahan bersih pemilih aktif: ${fmtSigned(comp.d_aktif)} (${fmtDec2(comp.pct_growth)}%, CQGR ${fmtDec2(comp.cqgr)}%)\n` +
      `• Selisih Pemilih Baru: ${fmtSigned(comp.d_baru)} · Selisih TMS: ${fmtSigned(comp.d_tms)}\n` +
      `• Perkiraan sementara T+1 (Moderat): ${fmtInt(comp.projection?.moderate_1)} (rentang ${fmtInt(comp.projection?.lower_1)} – ${fmtInt(comp.projection?.upper_1)})`
    : 'Tambahkan minimal 2 triwulan untuk membandingkan perubahan antartriwulan dan perkiraan tren.';

  return (
    <div className="view-enter" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="card">
        <div className="card-header" style={{ marginBottom: 0, alignItems: 'center' }}>
          <div>
            <h2 className="card-title">Rentang Perbandingan Antartriwulan</h2>
            <p className="card-sub">
              {history.length >= 2
                ? 'Pilih rentang triwulan untuk melihat pertumbuhan, proyeksi OLS, dan tipologi kerawanan.'
                : 'Baru tersedia 1 periode. Peringkat aktivitas mutasi periode aktif tetap tersedia pada tab Perubahan Wilayah.'}
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            {history.length >= 2 ? (
              <>
                <select className="period-select" value={startPeriod} onChange={(e) => setStartPeriod(e.target.value)}>
                  {history.map((h) => <option key={h.period} value={h.period}>{h.label || h.period}</option>)}
                </select>
                <span>→</span>
                <select className="period-select" value={endPeriod} onChange={(e) => setEndPeriod(e.target.value)}>
                  {history.map((h) => <option key={h.period} value={h.period}>{h.label || h.period}</option>)}
                </select>
              </>
            ) : null}
            <button type="button" className="btn" onClick={onOpenManualPeriod}>
              + Input Periode Sebelumnya
            </button>
          </div>
        </div>
      </div>

      {comp?.ready ? (
        <div className="kpi-grid">
          <article className="kpi-card">
            <div className="kpi-top"><span className="kpi-label">Pertumbuhan Bersih</span></div>
            <div className="kpi-main">
              <span className="kpi-value">{fmtSigned(comp.d_aktif)}</span>
              <span className="kpi-delta pill-success">{fmtDec2(comp.pct_growth)}%</span>
            </div>
            <div className="kpi-foot">{comp.base_label} → {comp.target_label}</div>
          </article>
          <article className="kpi-card">
            <div className="kpi-top"><span className="kpi-label">Laju per Triwulan (CQGR)</span></div>
            <div className="kpi-main"><span className="kpi-value">{fmtDec2(comp.cqgr)}%</span></div>
            <div className="kpi-foot">Rata-rata majemuk antartriwulan</div>
          </article>
          <article className="kpi-card">
            <div className="kpi-top"><span className="kpi-label">Perubahan Baru / TMS</span></div>
            <div className="kpi-main"><span className="kpi-value">{fmtSigned(comp.d_baru)} / {fmtSigned(comp.d_tms)}</span></div>
            <div className="kpi-foot">Selisih inflow &amp; outflow</div>
          </article>
          <article className="kpi-card">
            <div className="kpi-top"><span className="kpi-label">Perkiraan Moderat (T+1)</span></div>
            <div className="kpi-main">
              <span className="kpi-value" style={{ color: 'var(--violet)' }}>{fmtInt(comp.projection?.moderate_1)}</span>
            </div>
            <div className="kpi-foot">Rentang: {fmtInt(comp.projection?.lower_1)} – {fmtInt(comp.projection?.upper_1)}</div>
          </article>
        </div>
      ) : null}

      <div className="card">
        <div className="table-toolbar" style={{ marginBottom: 14 }}>
          <div className="seg" role="group" aria-label="Tab perbandingan">
            <button type="button" aria-pressed={subTab === 'grafik'} onClick={() => setSubTab('grafik')}>Grafik</button>
            <button type="button" aria-pressed={subTab === 'wilayah'} onClick={() => setSubTab('wilayah')}>Perubahan Wilayah</button>
            <button type="button" aria-pressed={subTab === 'tabel'} onClick={() => setSubTab('tabel')}>Tabel Komparasi</button>
            <button type="button" aria-pressed={subTab === 'ringkasan'} onClick={() => setSubTab('ringkasan')}>Ringkasan</button>
          </div>

          {subTab === 'grafik' && comp?.ready ? (
            <div className="seg">
              <button type="button" aria-pressed={chartType === 'trend'} onClick={() => setChartType('trend')}>Tren &amp; Proyeksi</button>
              <button type="button" aria-pressed={chartType === 'growth'} onClick={() => setChartType('growth')}>Pertumbuhan Wilayah</button>
            </div>
          ) : null}

          {subTab === 'wilayah' ? (
            <div className="seg">
              <button type="button" aria-pressed={volMode === 'rank'} onClick={() => setVolMode('rank')}>Peringkat</button>
              <button type="button" aria-pressed={volMode === 'matrix'} onClick={() => setVolMode('matrix')}>Matriks Kuadran</button>
              <button type="button" aria-pressed={volMode === 'table'} onClick={() => setVolMode('table')}>Tabel Lengkap</button>
            </div>
          ) : null}
        </div>

        {subTab === 'grafik' ? (
          comp?.ready ? (
            chartType === 'trend' ? (
              <TrendProjectionChart
                points={(comp.slice || []).map((s) => ({ label: s.period, value: s.total_kpu }))}
                projection={comp.projection}
              />
            ) : (
              <DivergingHBarChart
                data={(comp.deltas || [])
                  .map((d) => ({
                    key: d.region,
                    label: titleCase(d.region),
                    value: d.delta_aktif,
                    valueLabel: `${fmtSigned(d.delta_aktif)} (${fmtDec2(d.pct)}%)`,
                  }))
                  .sort((a, b) => b.value - a.value)}
                center={0}
                onSelect={onOpenRegion}
              />
            )
          ) : (
            <p className="card-sub">Grafik perbandingan membutuhkan minimal 2 periode tersimpan. Silakan buka tab <strong>Perubahan Wilayah</strong> untuk melihat peringkat mutasi periode aktif.</p>
          )
        ) : null}

        {subTab === 'wilayah' ? (
          volMode === 'rank' ? (
            <SimpleHBarChart
              data={volEntries.map(([name, v]) => ({
                key: name,
                label: titleCase(name),
                value: v.churn_rate,
                valueLabel: `${fmtDec2(v.churn_rate)}%`,
                badge: v.tier || 'Perubahan rendah',
                color: v.color || 'var(--blue)',
                tooltip: `${titleCase(name)} · ${v.tier || 'Perubahan rendah'} (${v.q_code} · ${v.quadrant}) · Laju Mutasi: ${fmtDec2(v.churn_rate)}% · Mutasi Kotor: ${fmtInt(v.gross_mutasi)} (Baru +${fmtInt(v.baru)} / TMS −${fmtInt(v.tms)})`,
              }))}
              unit="%"
              xTickFormat={(val) => `${fmtDec1(val)}%`}
              onSelect={onOpenRegion}
            />
          ) : volMode === 'matrix' ? (
            <RiskScatterChart
              points={volEntries.map(([name, v]) => ({
                key: name,
                label: titleCase(name),
                netPct: v.net_growth_pct ?? v.net_rate ?? 0,
                churnRate: v.churn_rate,
                color: v.color || 'var(--blue)',
                riskCat: `${v.q_code || ''} · ${v.quadrant || v.tier || 'Stabil'}`.replace(/^ · /, ''),
                tier: v.tier || 'Perubahan rendah',
                quadrantDesc: v.quadrant_desc,
              }))}
              onSelect={onOpenRegion}
            />
          ) : (
            <div className="table-wrapper">
              <table className="pdpb-table" style={{ minInlineSize: 700 }}>
                <thead>
                  <tr>
                    <th>{unitLabel}</th>
                    <th>Aktif</th>
                    <th>Baru</th>
                    <th>TMS</th>
                    <th>Ubah</th>
                    <th>Baru + TMS</th>
                    <th>Laju Mutasi (%)</th>
                    <th>Selisih Bersih (%)</th>
                    <th style={{ textAlign: 'left' }}>Kelompok</th>
                  </tr>
                </thead>
                <tbody>
                  {volEntries.map(([name, v]) => (
                    <tr key={name}>
                      <th scope="row">
                        <button type="button" className="row-link" onClick={() => onOpenRegion(name)}>
                          {titleCase(name)}
                        </button>
                      </th>
                      <td>{fmtInt(v.aktif)}</td>
                      <td>{fmtInt(v.baru)}</td>
                      <td>{fmtInt(v.tms)}</td>
                      <td>{fmtInt(v.ubah)}</td>
                      <td>{fmtInt(v.gross_mutasi)}</td>
                      <td>{fmtDec2(v.churn_rate)}%</td>
                      <td>{fmtDec2(v.net_growth_pct ?? v.net_rate ?? 0)}%</td>
                      <td style={{ textAlign: 'left', whiteSpace: 'normal' }}>
                        <strong>{v.tier || 'Perubahan rendah'}</strong>
                        <span style={{ color: 'var(--ink-soft)', marginLeft: 6, fontSize: '0.74rem' }}>
                          ({v.q_code} · {v.quadrant})
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : null}

        {subTab === 'tabel' ? (
          comp?.ready && comp.deltas?.length ? (
            <div className="table-wrapper">
              <table className="pdpb-table" style={{ minInlineSize: 720 }}>
                <thead>
                  <tr>
                    <th>{unitLabel}</th>
                    <th>Aktif Basis</th>
                    <th>Aktif Lanjutan</th>
                    <th>Selisih (±)</th>
                    <th>Laju (%)</th>
                    <th>Baru Akhir</th>
                    <th>TMS Akhir</th>
                    <th>Pemilih/TPS</th>
                  </tr>
                </thead>
                <tbody>
                  {comp.deltas.map((d) => (
                    <tr key={d.region}>
                      <th scope="row">
                        <button type="button" className="row-link" onClick={() => onOpenRegion(d.region)}>
                          {titleCase(d.region)}
                        </button>
                      </th>
                      <td>{fmtInt(d.aktif_base)}</td>
                      <td>{fmtInt(d.aktif_target)}</td>
                      <td style={{ color: d.delta_aktif >= 0 ? 'var(--emerald)' : 'var(--crimson)' }}>
                        {fmtSigned(d.delta_aktif)}
                      </td>
                      <td>{fmtDec2(d.pct)}%</td>
                      <td>{fmtInt(d.baru_target)}</td>
                      <td>{fmtInt(d.tms_target)}</td>
                      <td>{fmtDec2(d.beban_target)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="card-sub">Tabel komparasi membutuhkan minimal 2 periode.</p>
          )
        ) : null}

        {subTab === 'ringkasan' ? (
          <div>
            <pre style={{ margin: '0 0 12px', whiteSpace: 'pre-wrap', fontFamily: 'var(--font-sans)', fontSize: '0.86rem', lineHeight: 1.6 }}>
              {summaryNarrative}
            </pre>
            <button
              type="button"
              className="btn"
              onClick={() => void navigator.clipboard.writeText(summaryNarrative).then(() => onNotify('Ringkasan perbandingan disalin.'))}
            >
              Salin Teks
            </button>
          </div>
        ) : null}
      </div>
    </div>
  );
}
