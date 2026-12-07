import { useEffect, useRef, useState } from 'react';
import { sidecarCall } from '../api';
import { SimpleHBarChart, StackedHBarChart } from '../components/Charts';
import type { AppState, DistrictNote, SamplingPlan } from '../types';
import { fmtDec1, fmtDec2, fmtInt, titleCase } from '../utils/format';

interface UjiPetikViewProps {
  state: AppState;
  busy: boolean;
  onSaveNotes: (notesMap: Record<string, DistrictNote>) => Promise<void>;
  onExportSamplingExcel: (totalSamples: number) => void;
  onExportSaranDocx: () => void;
  onOpenRegion: (region: string) => void;
}

export function UjiPetikView({
  state,
  busy,
  onSaveNotes,
  onExportSamplingExcel,
  onExportSaranDocx,
  onOpenRegion,
}: UjiPetikViewProps) {
  const initialPlan = state.analysis?.sampling_plan ?? null;
  const [subTab, setSubTab] = useState<'sampling' | 'demog' | 'tps'>('sampling');
  const [sampView, setSampView] = useState<'chart' | 'table'>('chart');
  const [target, setTarget] = useState<number>(initialPlan?.total_samples ?? 120);
  const [plan, setPlan] = useState<SamplingPlan | null>(initialPlan);
  const [notesDraft, setNotesDraft] = useState<Record<string, DistrictNote>>(state.district_notes || {});
  const timerRef = useRef<number | undefined>(undefined);

  useEffect(() => {
    setPlan(state.analysis?.sampling_plan ?? null);
    setTarget(state.analysis?.sampling_plan?.total_samples ?? 120);
    setNotesDraft(state.district_notes || {});
  }, [state.active_period, state.analysis, state.district_notes]);

  const handleSliderChange = (nextVal: number) => {
    setTarget(nextVal);
    window.clearTimeout(timerRef.current);
    timerRef.current = window.setTimeout(async () => {
      try {
        const res = await sidecarCall<SamplingPlan>('recalc_sampling', { total_samples: nextVal });
        setPlan(res);
      } catch {
        // Ignore transient slider error
      }
    }, 70);
  };

  const summary = state.summary && 'per_kec' in state.summary ? state.summary : null;
  const analysis = state.analysis;
  if (!summary || !plan || !analysis) {
    return (
      <div className="card">
        <h2 className="card-title">Uji Petik belum tersedia</h2>
        <p className="card-sub">Buka data periode untuk menghitung alokasi sampel uji petik berstrata.</p>
      </div>
    );
  }

  const rows = plan.rows || [];
  const unitLabel = state.profile.sub_unit_label || 'Kecamatan';
  const regions = Object.keys(summary.per_kec);
  const zeroDeaths = analysis.tms_screening.zero_mortality_regions || [];
  const tpsRows = [...(analysis.tps_capacity.rows || [])].sort((a, b) => (b.average ?? 0) - (a.average ?? 0));
  const countySr = analysis.demographics.county_sex_ratio;

  return (
    <div className="view-enter" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* 4 Compact KPI Cards */}
      <div className="kpi-grid">
        <article className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Kuota Uji Petik</span></div>
          <div className="kpi-main">
            <span className="kpi-value">{fmtInt(plan.total_samples)}</span>
            <span className="kpi-delta pill-success">{rows.length} {state.profile.sub_unit_plural}</span>
          </div>
          <div className="kpi-foot">Baru: {plan.tot_sample_baru} · TMS: {plan.tot_sample_tms} · Ubah: {plan.tot_sample_ubah}</div>
        </article>

        <article className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">0 Kematian Tercatat</span></div>
          <div className="kpi-main">
            <span className="kpi-value" style={{ color: zeroDeaths.length > 0 ? 'var(--amber)' : 'var(--emerald)' }}>
              {zeroDeaths.length}
            </span>
            <span className={`kpi-delta ${zeroDeaths.length > 0 ? 'pill-warn' : 'pill-success'}`}>
              {zeroDeaths.length > 0 ? 'Perlu Cek Dukcapil' : 'Wajar'}
            </span>
          </div>
          <div className="kpi-foot">{unitLabel} ≥3.000 pemilih dengan 0 TMS meninggal</div>
        </article>

        <article className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Beban TPS (300 / 500)</span></div>
          <div className="kpi-main">
            <span className="kpi-value">{analysis.tps_capacity.pilkada_exceeded_count}</span>
            <span className={`kpi-delta ${analysis.tps_capacity.pilkada_exceeded_count > 0 ? 'pill-danger' : 'pill-success'}`}>
              &ge; 500/TPS
            </span>
          </div>
          <div className="kpi-foot">
            &gt;300/TPS: {analysis.tps_capacity.pemilu_exceeded_count} {state.profile.sub_unit_plural}
          </div>
        </article>

        <article className="kpi-card">
          <div className="kpi-top"><span className="kpi-label">Rasio Gender (L/P)</span></div>
          <div className="kpi-main">
            <span className="kpi-value">{countySr !== null ? fmtDec1(countySr) : '—'}</span>
          </div>
          <div className="kpi-foot">
            Laki-laki per 100 Perempuan ({fmtDec1(analysis.demographics.county_female_share ?? 0)}% P)
          </div>
        </article>
      </div>

      {/* Main Card with 3 Sub-Tabs */}
      <div className="card">
        <div className="table-toolbar" style={{ marginBottom: 14 }}>
          <div className="seg" role="group" aria-label="Bagian uji petik">
            <button type="button" aria-pressed={subTab === 'sampling'} onClick={() => setSubTab('sampling')}>
              Alokasi Uji Petik
            </button>
            <button type="button" aria-pressed={subTab === 'demog'} onClick={() => setSubTab('demog')}>
              Demografi &amp; Skrining TMS
            </button>
            <button type="button" aria-pressed={subTab === 'tps'} onClick={() => setSubTab('tps')}>
              Kepadatan TPS &amp; Tindak Lanjut
            </button>
          </div>

          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button type="button" className="btn" disabled={busy} onClick={() => onExportSamplingExcel(target)}>
              Ekspor Excel Uji Petik
            </button>
            <button type="button" className="btn btn-primary" disabled={busy} onClick={onExportSaranDocx}>
              Surat Saran (.docx)
            </button>
          </div>
        </div>

        {subTab === 'sampling' ? (
          <div>
            <div className="slider-panel">
              <label htmlFor="sampleSlider" style={{ fontWeight: 700 }}>Target Sampel:</label>
              <input
                id="sampleSlider"
                type="range"
                min={30}
                max={600}
                step={10}
                value={target}
                onChange={(e) => handleSliderChange(Number(e.target.value))}
              />
              <span className="kpi-value num" style={{ fontSize: '1.25rem', minWidth: 96, textAlign: 'right' }}>
                {fmtInt(target)} org
              </span>
              <div className="seg">
                <button type="button" aria-pressed={sampView === 'chart'} onClick={() => setSampView('chart')}>Grafik</button>
                <button type="button" aria-pressed={sampView === 'table'} onClick={() => setSampView('table')}>Tabel</button>
              </div>
            </div>

            {sampView === 'chart' ? (
              <StackedHBarChart
                data={rows.map((r) => ({
                  key: r.region,
                  label: titleCase(r.region),
                  total: r.total_sample,
                  totalLabel: `${r.total_sample} org`,
                  extraTooltip: `Prioritas: ${r.status} · Bobot ${fmtDec1(r.weight_share)}%`,
                  segments: [
                    { key: 'baru', label: 'Pemilih Baru', value: r.sample_baru, rawCount: r.sample_baru, color: 'var(--emerald)' },
                    { key: 'tms', label: 'Pemilih TMS', value: r.sample_tms, rawCount: r.sample_tms, color: 'var(--crimson)' },
                    { key: 'ubah', label: 'Perbaikan Data', value: r.sample_ubah, rawCount: r.sample_ubah, color: 'var(--violet)' },
                  ],
                }))}
                legend={[
                  { key: 'baru', label: 'Pemilih Baru', color: 'var(--emerald)' },
                  { key: 'tms', label: 'Pemilih TMS', color: 'var(--crimson)' },
                  { key: 'ubah', label: 'Perbaikan Data', color: 'var(--violet)' },
                ]}
                onSelect={onOpenRegion}
              />
            ) : (
              <div className="table-wrapper">
                <table className="pdpb-table" style={{ minInlineSize: 700 }}>
                  <thead>
                    <tr>
                      <th>{unitLabel}</th>
                      <th style={{ textAlign: 'left' }}>Prioritas</th>
                      <th>Bobot (%)</th>
                      <th>Total</th>
                      <th>Baru</th>
                      <th>TMS</th>
                      <th>Ubah</th>
                      <th style={{ textAlign: 'left' }}>Fokus Lapangan</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr key={r.region}>
                        <th scope="row">
                          <button type="button" className="row-link" onClick={() => onOpenRegion(r.region)}>
                            {titleCase(r.region)}
                          </button>
                        </th>
                        <td style={{ textAlign: 'left' }}>{r.status}</td>
                        <td>{fmtDec1(r.weight_share)}%</td>
                        <td style={{ fontWeight: 700 }}>{r.total_sample}</td>
                        <td>{r.sample_baru}</td>
                        <td>{r.sample_tms}</td>
                        <td>{r.sample_ubah}</td>
                        <td style={{ textAlign: 'left', whiteSpace: 'normal' }}>{r.focus}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        ) : null}

        {subTab === 'demog' ? (
          <div className="chart-split">
            <div className="chart-subcard">
              <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>Wilayah dengan 0 Kematian Tercatat</h3>
              <div className="alert-list">
                {zeroDeaths.length > 0 ? (
                  zeroDeaths.map((reg) => {
                    const d = summary.per_kec[reg];
                    return (
                      <div key={reg} className="alert-item">
                        <div>
                          <strong>{titleCase(reg)}</strong>
                          <div style={{ fontSize: '0.75rem', color: 'var(--ink-soft)' }}>
                            {d ? `${fmtInt(d.total_kpu)} pemilih · ${fmtInt(d.tms_sum)} TMS` : ''}
                          </div>
                        </div>
                        <button type="button" className="btn" onClick={() => onOpenRegion(reg)}>Periksa</button>
                      </div>
                    );
                  })
                ) : (
                  <p className="card-sub">Tidak ada indikasi 0 kematian.</p>
                )}
              </div>
            </div>
            <div className="chart-subcard">
              <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>Rasio Gender per {unitLabel}</h3>
              <SimpleHBarChart
                data={(analysis.demographics.per_region || []).map((d) => ({
                  key: d.region,
                  label: titleCase(d.region),
                  value: d.sex_ratio ?? 0,
                  valueLabel: `${d.sex_ratio !== null ? fmtDec1(d.sex_ratio) : '—'} (${d.status})`,
                  color: d.status !== 'Wajar' ? 'var(--amber)' : 'var(--blue)',
                }))}
                referenceLines={[{ value: 100, label: 'Seimbang (100)', color: 'var(--ink-muted)' }]}
                onSelect={onOpenRegion}
              />
            </div>
          </div>
        ) : null}

        {subTab === 'tps' ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div className="chart-subcard">
              <h3 style={{ margin: '0 0 10px', fontSize: '0.9rem' }}>
                Kepadatan Rata-Rata Pemilih per TPS (Acuan Pemilu 300 &amp; Pilkada 500)
              </h3>
              <SimpleHBarChart
                data={tpsRows.map((r) => {
                  const avg = r.average ?? 0;
                  return {
                    key: r.region,
                    label: titleCase(r.region),
                    value: avg,
                    valueLabel: `${fmtDec1(avg)}/TPS (${r.tps} TPS)`,
                    color: avg >= 500 ? 'var(--crimson)' : avg > 300 ? 'var(--amber)' : 'var(--blue)',
                  };
                })}
                maxDomain={600}
                referenceLines={[
                  { value: 300, label: 'Pemilu 300/TPS', color: 'var(--blue)' },
                  { value: 500, label: 'Pilkada 500/TPS', color: 'var(--crimson)' },
                ]}
                onSelect={onOpenRegion}
              />
            </div>

            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                <strong style={{ fontSize: '0.9rem' }}>Catatan Tindak Lanjut {unitLabel}</strong>
                <button type="button" className="btn btn-primary" disabled={busy} onClick={() => void onSaveNotes(notesDraft)}>
                  Simpan Catatan
                </button>
              </div>
              <div className="table-wrapper">
                <table className="pdpb-table" style={{ minInlineSize: 700 }}>
                  <thead>
                    <tr>
                      <th>{unitLabel}</th>
                      <th style={{ textAlign: 'left' }}>Status Tindak Lanjut</th>
                      <th style={{ textAlign: 'left' }}>Nomor BA / Surat</th>
                      <th style={{ textAlign: 'left' }}>Catatan Lapangan</th>
                    </tr>
                  </thead>
                  <tbody>
                    {regions.map((reg) => {
                      const entry = notesDraft[reg] || {
                        status: state.followup_statuses[0] || 'Belum diperiksa',
                        note: '',
                        ba_ref: '',
                        updated_at: null,
                      };
                      return (
                        <tr key={reg}>
                          <th scope="row">
                            <button type="button" className="row-link" onClick={() => onOpenRegion(reg)}>
                              {titleCase(reg)}
                            </button>
                          </th>
                          <td style={{ textAlign: 'left' }}>
                            <select
                              className="period-select"
                              style={{ width: 195 }}
                              value={entry.status}
                              onChange={(e) =>
                                setNotesDraft((prev) => ({
                                  ...prev,
                                  [reg]: { ...entry, status: e.target.value },
                                }))
                              }
                            >
                              {state.followup_statuses.map((st) => (
                                <option key={st} value={st}>{st}</option>
                              ))}
                            </select>
                          </td>
                          <td style={{ textAlign: 'left' }}>
                            <input
                              type="text"
                              className="text-input"
                              style={{ width: 140, height: 30 }}
                              placeholder="No. BA / Surat"
                              value={entry.ba_ref}
                              onChange={(e) =>
                                setNotesDraft((prev) => ({
                                  ...prev,
                                  [reg]: { ...entry, ba_ref: e.target.value },
                                }))
                              }
                            />
                          </td>
                          <td style={{ textAlign: 'left' }}>
                            <input
                              type="text"
                              className="text-input"
                              style={{ width: '100%', minWidth: 200, height: 30 }}
                              placeholder="Catatan hasil uji petik…"
                              value={entry.note}
                              onChange={(e) =>
                                setNotesDraft((prev) => ({
                                  ...prev,
                                  [reg]: { ...entry, note: e.target.value },
                                }))
                              }
                            />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
