import { useState } from 'react';
import type { AppState } from '../types';
import { fmtDateTime, fmtInt } from '../utils/format';

interface ArchiveViewProps {
  state: AppState;
  busy: boolean;
  onImportFile: () => void;
  onOpenSidalihCapture: () => void;
  onOpenManualPeriod: () => void;
  onSelectRecord: (recordId: string) => void;
  onRemoveRecord: (recordId: string) => void;
  onOpenBaseline: () => void;
  onSaveSnapshot: () => void;
  onOpenDiff: () => void;
  onFinalize: (note: string) => Promise<void>;
  onReopen: (reason: string) => Promise<void>;
  onBackup: () => void;
  onRestore: () => void;
}

export function ArchiveView({
  state,
  busy,
  onImportFile,
  onOpenSidalihCapture,
  onOpenManualPeriod,
  onSelectRecord,
  onRemoveRecord,
  onOpenBaseline,
  onSaveSnapshot,
  onOpenDiff,
  onFinalize,
  onReopen,
  onBackup,
  onRestore,
}: ArchiveViewProps) {
  const [finalNote, setFinalNote] = useState('');
  const [reopenReason, setReopenReason] = useState('');

  const summary = state.summary && 'per_kec' in state.summary ? state.summary : null;
  const hasData = Boolean(summary);
  const hasBaseline = Boolean(hasData && state.baseline && Object.values(state.baseline).some((v) => v > 0));
  const readyPleno = state.analysis?.readiness.status === 'Siap pleno';

  return (
    <div className="view-enter" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Workflow Stepper */}
      <div className="workflow-stepper" aria-label="Tahapan kerja">
        <span className={`step-chip ${hasData ? 'is-done' : ''}`}>
          {hasData ? '✓' : '①'} Sumber Data
        </span>
        <span>→</span>
        <span className={`step-chip ${hasBaseline ? 'is-done' : ''}`}>
          {hasBaseline ? '✓' : '②'} Pemilih Awal
        </span>
        <span>→</span>
        <span className={`step-chip ${readyPleno ? 'is-done' : ''}`}>
          {readyPleno ? '✓' : '③'} {state.analysis?.readiness.status || 'Pemeriksaan'}
        </span>
        <span>→</span>
        <span className={`step-chip ${state.is_final ? 'is-done' : ''}`}>
          {state.is_final ? '✓' : '④'} Arsip Final
        </span>
        <span>→</span>
        <span className="step-chip">⑤ Laporan / Pleno</span>
      </div>

      {/* Repository & Actions */}
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Pustaka Berkas Sidalih &amp; Salinan Data</h2>
            <p className="card-sub">
              Periode aktif: <strong>{state.active_period_label}</strong> · Lokasi data: <code>{state.data_dir}</code>
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-primary" disabled={busy} onClick={onImportFile}>
              Tambah Berkas
            </button>
            <button type="button" className="btn" disabled={busy} onClick={onOpenSidalihCapture}>
              Ambil dari Sidalih
            </button>
            <button type="button" className="btn" disabled={busy} onClick={onOpenManualPeriod}>
              Input Periode Manual
            </button>
            <button type="button" className="btn" disabled={busy || !hasData || state.is_final} onClick={onOpenBaseline}>
              Atur Pemilih Awal
            </button>
            <button type="button" className="btn" disabled={busy || !hasData} onClick={onSaveSnapshot}>
              Simpan Salinan (.pdpb)
            </button>
            <button type="button" className="btn" disabled={busy} onClick={onOpenDiff}>
              Bandingkan Revisi (Diff)
            </button>
          </div>
        </div>

        {state.periods.length > 0 ? (
          <div className="table-wrapper" style={{ marginBottom: 14 }}>
            <table className="pdpb-table" style={{ minInlineSize: 780 }}>
              <thead>
                <tr>
                  <th style={{ textAlign: 'left' }}>Periode</th>
                  <th style={{ textAlign: 'left' }}>Revisi</th>
                  <th style={{ textAlign: 'left' }}>Berkas Sumber</th>
                  <th style={{ textAlign: 'left' }}>Waktu Masuk</th>
                  <th style={{ textAlign: 'left' }}>Status</th>
                  <th>Pemilih Final</th>
                  <th style={{ textAlign: 'right' }}>Aksi</th>
                </tr>
              </thead>
              <tbody>
                {state.periods.map((rec) => (
                  <tr key={rec.id}>
                    <th scope="row">{rec.period_label}</th>
                    <td style={{ textAlign: 'left' }}>{rec.revision}</td>
                    <td style={{ textAlign: 'left' }}>{rec.filename}</td>
                    <td
                      className="num"
                      style={{ textAlign: 'left', whiteSpace: 'nowrap', color: 'var(--ink-soft)' }}
                      title={rec.added_at || undefined}
                    >
                      {fmtDateTime(rec.added_at)}
                    </td>
                    <td style={{ textAlign: 'left' }}>
                      <span className={`pill ${rec.is_final ? 'pill-success' : ''}`}>
                        {rec.status} {rec.is_final ? `· Final v${rec.final_revision ?? 1}` : ''}
                      </span>
                    </td>
                    <td>{rec.final_tot_kpu ? fmtInt(rec.final_tot_kpu) : '—'}</td>
                    <td style={{ textAlign: 'right' }}>
                      <div style={{ display: 'inline-flex', gap: 6 }}>
                        {rec.is_active ? (
                          <span className="pill pill-success">Aktif</span>
                        ) : (
                          <button type="button" className="btn" disabled={busy} onClick={() => onSelectRecord(rec.id)}>
                            Tampilkan
                          </button>
                        )}
                        {!rec.is_final ? (
                          <button type="button" className="btn" disabled={busy} onClick={() => onRemoveRecord(rec.id)}>
                            Hapus
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="alert-item" style={{ marginBottom: 14 }}>
            <span>
              Sedang menampilkan contoh awal (<code>SIDALIH PASCA PEMUTAKHIRAN.mhtml</code>). Klik <strong>Tambah Berkas</strong> untuk menyimpannya ke pustaka permanen.
            </span>
          </div>
        )}

        {/* Finalize / Reopen + Backup */}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center', paddingTop: 12, borderTop: '1px solid var(--border)' }}>
          {state.can_finalize ? (
            <>
              <input
                type="text"
                className="text-input"
                style={{ flex: 1, minWidth: 220 }}
                placeholder="Catatan penetapan final (opsional)…"
                value={finalNote}
                onChange={(e) => setFinalNote(e.target.value)}
              />
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy}
                onClick={() => void onFinalize(finalNote).then(() => setFinalNote(''))}
              >
                Tetapkan Final
              </button>
            </>
          ) : state.is_final ? (
            <>
              <input
                type="text"
                className="text-input"
                style={{ flex: 1, minWidth: 220 }}
                placeholder="Isi alasan membuka perbaikan arsip final…"
                value={reopenReason}
                onChange={(e) => setReopenReason(e.target.value)}
              />
              <button
                type="button"
                className="btn btn-danger"
                disabled={busy || !reopenReason.trim()}
                onClick={() => void onReopen(reopenReason).then(() => setReopenReason(''))}
              >
                Buka Perbaikan
              </button>
            </>
          ) : (
            <span style={{ fontSize: '0.8rem', color: 'var(--ink-soft)', flex: 1 }}>
              Impor berkas periode ke pustaka untuk mengaktifkan penetapan Arsip Final.
            </span>
          )}

          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" className="btn" disabled={busy} onClick={onBackup}>
              Cadangkan Seluruh Periode (.zip)
            </button>
            <button type="button" className="btn" disabled={busy} onClick={onRestore}>
              Pulihkan Cadangan
            </button>
          </div>
        </div>
      </div>

      {/* Final History Card */}
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Riwayat Versi Arsip Final ({state.active_period_label})</h2>
            <p className="card-sub">Setiap penetapan ulang mempertahankan versi arsip final sebelumnya.</p>
          </div>
          <span className="pill">{state.final_history.length} versi tersimpan</span>
        </div>

        {state.final_history.length > 0 ? (
          <div className="alert-list">
            {state.final_history.map((fh) => (
              <div key={fh.id} className="alert-item" style={{ alignItems: 'flex-start' }}>
                <div>
                  <strong>Final Versi {fh.revision}</strong> ·{' '}
                  <span className="num">{fmtInt(fh.tot_kpu)} pemilih</span>
                  <div style={{ fontSize: '0.76rem', color: 'var(--ink-soft)', marginTop: 3 }}>
                    Ditetapkan: {fh.finalized_at?.slice(0, 16).replace('T', ' ')} WITA · Catatan: {fh.note || '—'}
                  </div>
                  {fh.reopened_reason ? (
                    <div style={{ fontSize: '0.75rem', color: 'var(--amber)', marginTop: 2 }}>
                      Alasan perbaikan sebelumnya: {fh.reopened_reason}
                    </div>
                  ) : null}
                </div>
                <span className="pill pill-success">v{fh.revision}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="card-sub">Belum ada versi final tersimpan untuk periode aktif ini.</p>
        )}
      </div>
    </div>
  );
}
