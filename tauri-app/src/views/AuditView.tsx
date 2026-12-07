import { useState } from 'react';
import { SimpleHBarChart, TrendProjectionChart } from '../components/Charts';
import type { AppState } from '../types';
import { fmtDec1, fmtDec2, fmtInt, fmtSigned, titleCase, TMS_LABELS } from '../utils/format';

interface AuditViewProps {
  state: AppState;
  busy: boolean;
  onExportSaranDocx: () => void;
  onOpenRegion: (region: string) => void;
  onNotify: (msg: string) => void;
}

type AuditTab = 0 | 1 | 2 | 3 | 4 | 5 | 6;

const TAB_LABELS: Array<[AuditTab, string]> = [
  [0, 'Prioritas'],
  [1, 'Penyebab TMS'],
  [2, 'Antartriwulan'],
  [3, 'Perubahan'],
  [4, 'Layanan'],
  [5, 'Perkiraan'],
  [6, 'Saran'],
];

export function AuditView({
  state,
  busy,
  onExportSaranDocx,
  onOpenRegion,
  onNotify,
}: AuditViewProps) {
  const [tab, setTab] = useState<AuditTab>(0);
  const [viewMode, setViewMode] = useState<'chart' | 'table'>('chart');
  const [prioMetric, setPrioMetric] = useState<'gross' | 'rate'>('gross');
  const [causeRegion, setCauseRegion] = useState<string>('');
  const [causeMetric, setCauseMetric] = useState<'count' | 'pct'>('count');
  const [changeField, setChangeField] = useState<'tot_baru' | 'tot_tms' | 'tot_ubah' | 'tot_disabilitas'>('tot_baru');
  const [serviceMetric, setServiceMetric] = useState<'tps' | 'dis'>('tps');
  const [forecastHorizon, setForecastHorizon] = useState<1 | 2>(1);

  const analysis = state.analysis;
  const summary = state.summary && 'per_kec' in state.summary ? state.summary : null;

  if (!summary || !analysis) {
    return (
      <div className="card">
        <h2 className="card-title">Pemeriksaan belum tersedia</h2>
        <p className="card-sub">Buka data periode terlebih dahulu untuk menjalankan pemeriksaan kelengkapan, TPS, dan anomali TMS.</p>
      </div>
    );
  }

  const readiness = analysis.readiness;
  const pillCls =
    readiness.level === 'danger'
      ? 'pill-danger'
      : readiness.level === 'warn'
        ? 'pill-warn'
        : 'pill-success';
  const unitLabel = state.profile.sub_unit_label || 'Kecamatan';
  const regions = Object.keys(summary.per_kec);
  const sec = state.analysis_sections[tab];

  const handleCopyAll = async () => {
    await navigator.clipboard.writeText(state.analysis_text || '');
    onNotify('Seluruh teks analisis & saran disalin ke clipboard.');
  };

  // Cause data for Tab 1
  const causeRows = (() => {
    const names = causeRegion ? [causeRegion] : regions;
    const counts = TMS_LABELS.map((lbl, idx) => ({
      key: lbl,
      label: lbl,
      value: names.reduce((acc, n) => acc + (summary.per_kec[n]?.tms_list[idx] ?? 0), 0),
    })).sort((a, b) => b.value - a.value);
    const total = counts.reduce((acc, c) => acc + c.value, 0);
    return counts.map((c) => {
      const pct = total ? (c.value / total) * 100 : 0;
      return {
        ...c,
        value: causeMetric === 'count' ? c.value : pct,
        valueLabel: causeMetric === 'count' ? fmtInt(c.value) : `${fmtDec1(pct)}%`,
      };
    });
  })();

  const forecastRows = (analysis.forecast_evaluation || []).filter((r) => r.horizon === forecastHorizon);

  return (
    <div className="view-enter" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Readiness & Data Quality Table */}
      <div className="card">
        <div className="card-header" style={{ marginBottom: 8 }}>
          <div>
            <h2 className="card-title">Pemeriksaan Kelengkapan &amp; Kesiapan Pleno</h2>
            <p className="card-sub">{analysis.drivers.headline}</p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <span className={`pill ${pillCls}`}>{readiness.status}</span>
            <button type="button" className="btn btn-primary" disabled={busy} onClick={onExportSaranDocx}>
              Surat Saran (.docx)
            </button>
            <button type="button" className="btn" disabled={!state.analysis_text} onClick={() => void handleCopyAll()}>
              Salin Semua Analisis
            </button>
          </div>
        </div>

        {analysis.quality.length > 0 ? (
          <div className="table-wrapper" style={{ maxBlockSize: 180 }}>
            <table className="pdpb-table" style={{ minInlineSize: 600 }}>
              <thead>
                <tr>
                  <th style={{ textAlign: 'left' }}>Status</th>
                  <th style={{ textAlign: 'left' }}>{unitLabel}</th>
                  <th style={{ textAlign: 'left' }}>Pemeriksaan</th>
                  <th style={{ textAlign: 'left' }}>Rincian</th>
                </tr>
              </thead>
              <tbody>
                {analysis.quality.map((q, i) => (
                  <tr key={i}>
                    <th scope="row">
                      <span className={`pill ${q.status === 'Belum lengkap' ? 'pill-danger' : 'pill-warn'}`}>
                        {q.status}
                      </span>
                    </th>
                    <td style={{ textAlign: 'left' }}>{titleCase(q.region)}</td>
                    <td style={{ textAlign: 'left' }}>{q.check}</td>
                    <td style={{ textAlign: 'left', whiteSpace: 'normal' }}>{q.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="card-sub" style={{ color: 'var(--emerald)' }}>
            ✓ Seluruh tabel wajib lengkap dan jumlah agregat Form A cocok dengan Sidalih.
          </p>
        )}
      </div>

      {/* 7 Sub-Tabs (Prioritas..Perkiraan with Grafik|Tabel + Saran) */}
      <div className="card">
        <div className="table-toolbar" style={{ marginBottom: 14 }}>
          <div className="seg" role="group" aria-label="Kategori pemeriksaan">
            {TAB_LABELS.map(([idx, lbl]) => (
              <button key={idx} type="button" aria-pressed={tab === idx} onClick={() => setTab(idx)}>
                {lbl}
              </button>
            ))}
          </div>

          {tab !== 6 ? (
            <div className="seg" role="group" aria-label="Mode tampilan pemeriksaan">
              <button type="button" aria-pressed={viewMode === 'chart'} onClick={() => setViewMode('chart')}>
                Grafik
              </button>
              <button type="button" aria-pressed={viewMode === 'table'} onClick={() => setViewMode('table')}>
                Tabel
              </button>
            </div>
          ) : null}
        </div>

        {tab === 6 ? (
          <pre
            style={{
              margin: 0,
              whiteSpace: 'pre-wrap',
              fontFamily: 'var(--font-sans)',
              fontSize: '0.86rem',
              lineHeight: 1.65,
              color: 'var(--ink)',
            }}
          >
            {state.analysis_text || 'Belum ada saran.'}
          </pre>
        ) : viewMode === 'table' && sec ? (
          <div>
            {sec.rows.length > 0 ? (
              <div className="table-wrapper">
                <table className="pdpb-table" style={{ minInlineSize: 640 }}>
                  <thead>
                    <tr>
                      {sec.headers.map((h, hi) => (
                        <th key={hi} style={{ textAlign: hi === 0 ? 'left' : 'right' }}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {sec.rows.map((r, ri) => (
                      <tr key={ri}>
                        {r.map((cell, ci) =>
                          ci === 0 ? (
                            <th key={ci} scope="row">{String(cell)}</th>
                          ) : (
                            <td key={ci} style={{ whiteSpace: 'normal', textAlign: typeof cell === 'number' ? 'right' : 'left' }}>
                              {String(cell)}
                            </td>
                          ),
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="card-sub">Belum ada baris tabel untuk bagian ini pada ketersediaan periode saat ini.</p>
            )}
            {sec.notes.map((n, ni) => (
              <p key={ni} className="card-sub" style={{ marginTop: 8 }}>{n}</p>
            ))}
          </div>
        ) : (
          /* CHART MODE PER TAB */
          <div>
            {tab === 0 ? (
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12, flexWrap: 'wrap', gap: 8 }}>
                  <span className="card-sub">Klik baris wilayah untuk melihat alasan dan langkah pemeriksaan detail.</span>
                  <div className="seg">
                    <button type="button" aria-pressed={prioMetric === 'gross'} onClick={() => setPrioMetric('gross')}>
                      Jumlah Catatan
                    </button>
                    <button type="button" aria-pressed={prioMetric === 'rate'} onClick={() => setPrioMetric('rate')}>
                      % dari Aktif
                    </button>
                  </div>
                </div>
                <SimpleHBarChart
                  data={analysis.priorities.map((p) => ({
                    key: p.region,
                    label: titleCase(p.region),
                    value: prioMetric === 'gross' ? p.gross : p.rate,
                    valueLabel: `${prioMetric === 'gross' ? fmtInt(p.gross) : `${fmtDec2(p.rate)}%`} · ${p.status}`,
                    color: p.order <= 1 ? 'var(--crimson)' : p.order === 2 ? 'var(--blue)' : 'var(--ink-muted)',
                    tooltip: `${titleCase(p.region)} (${p.status}) — ${p.why}`,
                  }))}
                  onSelect={onOpenRegion}
                />
              </div>
            ) : null}

            {tab === 1 ? (
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12, flexWrap: 'wrap', gap: 8 }}>
                  <select
                    className="period-select"
                    value={causeRegion}
                    onChange={(e) => setCauseRegion(e.target.value)}
                  >
                    <option value="">Seluruh {state.profile.scope_lower}</option>
                    {regions.map((r) => (
                      <option key={r} value={r}>{titleCase(r)}</option>
                    ))}
                  </select>
                  <div className="seg">
                    <button type="button" aria-pressed={causeMetric === 'count'} onClick={() => setCauseMetric('count')}>
                      Jumlah
                    </button>
                    <button type="button" aria-pressed={causeMetric === 'pct'} onClick={() => setCauseMetric('pct')}>
                      % dari TMS
                    </button>
                  </div>
                </div>
                <SimpleHBarChart data={causeRows} defaultColor="var(--crimson)" />
              </div>
            ) : null}

            {tab === 2 ? (
              <div>
                <div className="eq-strip">
                  <div><span className="eq-num">{fmtInt(summary.tot_c3)}</span><span className="eq-lbl">Awal (C3)</span></div>
                  <span className="eq-op">−</span>
                  <div><span className="eq-num" style={{ color: 'var(--crimson)' }}>{fmtInt(summary.tot_tms)}</span><span className="eq-lbl">TMS</span></div>
                  <span className="eq-op">+</span>
                  <div><span className="eq-num" style={{ color: 'var(--emerald)' }}>{fmtInt(summary.tot_baru)}</span><span className="eq-lbl">Baru</span></div>
                  <span className="eq-op">=</span>
                  <div><span className="eq-num" style={{ color: 'var(--navy)' }}>{fmtInt(summary.tot_hasil)}</span><span className="eq-lbl">Hasil Hitung (Sidalih {fmtInt(summary.tot_kpu)})</span></div>
                </div>
                {state.history.length < 2 ? (
                  <p className="card-sub">
                    Rekonsiliasi periode aktif selesai (selisih {fmtSigned(summary.tot_diff)}). Tambahkan triwulan lain di <strong>Pustaka &amp; Arsip</strong> untuk memantau kesinambungan antartriwulan.
                  </p>
                ) : (
                  <p className="card-sub">Tersedia {state.history.length} periode. Buka tab <strong>Tabel</strong> untuk melihat rincian transisi per {unitLabel.toLowerCase()}.</p>
                )}
              </div>
            ) : null}

            {tab === 3 ? (
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12, flexWrap: 'wrap', gap: 8 }}>
                  <span className="card-sub">Riwayat pergerakan antarperiode (penanda lonjakan memerlukan 4 triwulan berurutan).</span>
                  <select
                    className="period-select"
                    value={changeField}
                    onChange={(e) => setChangeField(e.target.value as typeof changeField)}
                  >
                    <option value="tot_baru">Pemilih Baru</option>
                    <option value="tot_tms">Pemilih TMS</option>
                    <option value="tot_ubah">Perbaikan Data</option>
                    <option value="tot_disabilitas">Disabilitas</option>
                  </select>
                </div>
                {state.history.length >= 2 ? (
                  <TrendProjectionChart
                    points={state.history.map((h) => ({ label: h.period, value: h[changeField] ?? 0 }))}
                  />
                ) : (
                  <p className="card-sub">Saat ini tersedia 1 triwulan. Tambahkan periode lain untuk menampilkan grafik perubahan.</p>
                )}
              </div>
            ) : null}

            {tab === 4 ? (
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12, flexWrap: 'wrap', gap: 8 }}>
                  <span className="card-sub">
                    {serviceMetric === 'tps'
                      ? 'Garis acuan Pemilu 300/TPS dan Pilkada 500/TPS.'
                      : 'Sebaran pemilih disabilitas per wilayah.'}
                  </span>
                  <div className="seg">
                    <button type="button" aria-pressed={serviceMetric === 'tps'} onClick={() => setServiceMetric('tps')}>
                      Pemilih per TPS
                    </button>
                    <button type="button" aria-pressed={serviceMetric === 'dis'} onClick={() => setServiceMetric('dis')}>
                      Pemilih Disabilitas
                    </button>
                  </div>
                </div>
                {serviceMetric === 'tps' ? (
                  <SimpleHBarChart
                    data={[...analysis.services]
                      .sort((a, b) => (b.average ?? 0) - (a.average ?? 0))
                      .map((s) => {
                        const avg = s.average ?? 0;
                        return {
                          key: s.region,
                          label: titleCase(s.region),
                          value: avg,
                          valueLabel: `${fmtDec1(avg)}/TPS (${s.tps})`,
                          color: avg >= 500 ? 'var(--crimson)' : avg > 300 ? 'var(--amber)' : 'var(--blue)',
                          tooltip: `${titleCase(s.region)} · ${fmtDec1(avg)} pemilih/TPS (${s.tps} TPS) · ${s.explanation}`,
                        };
                      })}
                    maxDomain={600}
                    referenceLines={[
                      { value: 300, label: 'Acuan Pemilu (300)', color: 'var(--blue)' },
                      { value: 500, label: 'Acuan Pilkada (500)', color: 'var(--crimson)' },
                    ]}
                    onSelect={onOpenRegion}
                  />
                ) : (
                  <SimpleHBarChart
                    data={[...analysis.services]
                      .sort((a, b) => b.disabled - a.disabled)
                      .map((s) => ({
                        key: s.region,
                        label: titleCase(s.region),
                        value: s.disabled,
                        tooltip: `${titleCase(s.region)} · ${s.disabled} disabilitas (${s.types})`,
                      }))}
                    defaultColor="var(--violet)"
                    onSelect={onOpenRegion}
                  />
                )}
              </div>
            ) : null}

            {tab === 5 ? (
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12, flexWrap: 'wrap', gap: 8 }}>
                  <span className="card-sub">Evaluasi ketepatan perkiraan tersimpan saat penetapan final.</span>
                  <div className="seg">
                    <button type="button" aria-pressed={forecastHorizon === 1} onClick={() => setForecastHorizon(1)}>
                      1 Triwulan
                    </button>
                    <button type="button" aria-pressed={forecastHorizon === 2} onClick={() => setForecastHorizon(2)}>
                      2 Triwulan
                    </button>
                  </div>
                </div>
                {forecastRows.length > 0 ? (
                  <SimpleHBarChart
                    data={forecastRows.map((r) => ({
                      key: `${r.origin}-${r.period}`,
                      label: `${r.origin} → ${r.period}`,
                      value: r.estimate,
                      valueLabel: r.actual !== null ? `Est ${fmtInt(r.estimate)} / Final ${fmtInt(r.actual)}` : `Est ${fmtInt(r.estimate)} (Menunggu)`,
                    }))}
                  />
                ) : (
                  <p className="card-sub">Belum ada perkiraan tersimpan untuk jarak {forecastHorizon} triwulan. Tetapkan final minimal dua triwulan berurutan.</p>
                )}
              </div>
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}
