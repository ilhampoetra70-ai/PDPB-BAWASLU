import type { AppState } from '../types';
import { DIS_LABELS, fmtDec1, fmtDec2, fmtInt, fmtSigned, titleCase, TMS_LABELS } from '../utils/format';
import { TopLayerDialog } from './TopLayerDialog';

interface RegionDialogProps {
  regionName: string | null;
  state: AppState | null;
  onClose: () => void;
}

export function RegionDialog({ regionName, state, onClose }: RegionDialogProps) {
  const summary = state?.summary && 'per_kec' in state.summary ? state.summary : null;
  const row = regionName && summary ? summary.per_kec[regionName] : null;
  const unitLabel = state?.profile.sub_unit_label || 'Kecamatan';
  const priority = regionName
    ? state?.analysis?.priorities.find((p) => p.region === regionName)
    : undefined;

  const avgTps = row && row.tps > 0 ? row.total_kpu / row.tps : null;
  const disSum = row ? row.dis_list.slice(0, 6).reduce((a, b) => a + b, 0) : 0;

  return (
    <TopLayerDialog
      open={Boolean(regionName && row)}
      onClose={onClose}
      titleId="dlgRegionTitle"
      title={regionName ? `${unitLabel} ${titleCase(regionName)}` : 'Rincian Wilayah'}
      subtitle={
        row
          ? `${fmtInt(row.tps)} TPS · Rata-rata ${avgTps ? fmtDec1(avgTps) : '—'} pemilih/TPS · Selisih Form A: ${fmtSigned(row.diff)}`
          : undefined
      }
    >
      {row ? (
        <>
          <div className="eq-strip" style={{ marginBottom: 0 }}>
            <div>
              <span className="eq-num">{fmtInt(row.c3)}</span>
              <span className="eq-lbl">Awal (C3)</span>
            </div>
            <span className="eq-op">−</span>
            <div>
              <span className="eq-num" style={{ color: 'var(--crimson)' }}>
                {fmtInt(row.tms_sum)}
              </span>
              <span className="eq-lbl">TMS</span>
            </div>
            <span className="eq-op">+</span>
            <div>
              <span className="eq-num" style={{ color: 'var(--emerald)' }}>
                {fmtInt(row.total_baru)}
              </span>
              <span className="eq-lbl">Baru</span>
            </div>
            <span className="eq-op">=</span>
            <div>
              <span className="eq-num" style={{ color: 'var(--navy)' }}>
                {fmtInt(row.total_kpu)}
              </span>
              <span className="eq-lbl">Sidalih</span>
            </div>
          </div>

          <div className="dlg-grid">
            <div className="mini-stat">
              <small>Laki-laki / Perempuan</small>
              <strong>
                {fmtInt(row.lk)} / {fmtInt(row.pr)}
              </strong>
            </div>
            <div className="mini-stat">
              <small>Perbaikan Data (Ubah)</small>
              <strong>{fmtInt(row.total_ubah)}</strong>
            </div>
            <div className="mini-stat">
              <small>Pemilih Disabilitas</small>
              <strong>
                {fmtInt(disSum)} ({row.total_kpu ? fmtDec2((disSum / row.total_kpu) * 100) : '0'}%)
              </strong>
            </div>
          </div>

          <div>
            <strong style={{ fontSize: '0.82rem', display: 'block', marginBottom: 6 }}>
              Rincian TMS &amp; Disabilitas
            </strong>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {TMS_LABELS.map((label, idx) => {
                const val = row.tms_list[idx] ?? 0;
                if (val === 0 && idx !== 0) return null;
                return (
                  <span key={label} className={`pill ${idx === 0 && val === 0 ? 'pill-warn' : ''}`}>
                    {label}: {fmtInt(val)}
                  </span>
                );
              })}
              {DIS_LABELS.map((label, idx) => (
                <span key={label} className="pill">
                  {label}: {fmtInt(row.dis_list[idx] ?? 0)}
                </span>
              ))}
            </div>
          </div>

          {priority ? (
            <div
              style={{
                padding: '11px 14px',
                borderRadius: 10,
                borderLeft: '3px solid var(--gold)',
                background: 'var(--bg-subtle)',
                fontSize: '0.82rem',
              }}
            >
              <strong>{priority.status}:</strong> {priority.why}
              <div style={{ marginTop: 4, color: 'var(--ink-soft)' }}>
                Langkah: {priority.action}
              </div>
            </div>
          ) : null}
        </>
      ) : null}
    </TopLayerDialog>
  );
}
