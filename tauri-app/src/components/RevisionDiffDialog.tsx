import { useEffect, useState } from 'react';
import { sidecarCall } from '../api';
import type { RevisionDiffResult } from '../types';
import { titleCase } from '../utils/format';
import { TopLayerDialog } from './TopLayerDialog';

interface RevisionDiffDialogProps {
  open: boolean;
  onClose: () => void;
  onNotify: (msg: string) => void;
}

export function RevisionDiffDialog({ open, onClose, onNotify }: RevisionDiffDialogProps) {
  const [sourceA, setSourceA] = useState('');
  const [sourceB, setSourceB] = useState('');
  const [mode, setMode] = useState<'aktif' | 'tms' | 'baru_ubah' | 'disabilitas'>('aktif');
  const [diff, setDiff] = useState<RevisionDiffResult | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setLoading(true);
    void (async () => {
      try {
        const res = await sidecarCall<RevisionDiffResult>('compare_revisions', {
          source_a: sourceA || undefined,
          source_b: sourceB || undefined,
          table_mode: mode,
        });
        if (!cancelled) {
          setDiff(res);
          if (!sourceA && res.source_a) setSourceA(res.source_a);
          if (!sourceB && res.source_b) setSourceB(res.source_b);
        }
      } catch (err) {
        if (!cancelled) onNotify(`Gagal membandingkan revisi: ${String(err)}`);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open, sourceA, sourceB, mode, onNotify]);

  const copyTsv = async () => {
    if (!diff) return;
    const lines = [
      diff.headers.join('\t'),
      ...diff.rows.map((r) => r.map((c) => c.text).join('\t')),
    ];
    await navigator.clipboard.writeText(lines.join('\n'));
    onNotify('Tabel perbandingan revisi (Diff) disalin ke clipboard.');
  };

  return (
    <TopLayerDialog
      open={open}
      onClose={onClose}
      titleId="dlgDiffTitle"
      title="Bandingkan Dua Berkas / Revisi (Diff)"
      subtitle="Bandingkan angka antardraf, antarversi final, atau antarperiode secara langsung."
    >
      <div className="form-grid">
        <div>
          <label className="field-lbl" htmlFor="diffSrcA">Sumber A (Pembanding Awal)</label>
          <select
            id="diffSrcA"
            className="period-select"
            style={{ width: '100%', maxWidth: '100%' }}
            value={diff?.source_a || sourceA}
            onChange={(e) => setSourceA(e.target.value)}
          >
            {(diff?.sources || []).map((s) => (
              <option key={s.id} value={s.id}>{s.label}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="field-lbl" htmlFor="diffSrcB">Sumber B (Pembanding Akhir)</label>
          <select
            id="diffSrcB"
            className="period-select"
            style={{ width: '100%', maxWidth: '100%' }}
            value={diff?.source_b || sourceB}
            onChange={(e) => setSourceB(e.target.value)}
          >
            {(diff?.sources || []).map((s) => (
              <option key={s.id} value={s.id}>{s.label}</option>
            ))}
          </select>
        </div>
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
        <div className="seg" role="group" aria-label="Tabel perbandingan">
          {(
            [
              ['aktif', 'Aktif & TPS'],
              ['tms', 'Rincian TMS'],
              ['baru_ubah', 'Baru & Ubah'],
              ['disabilitas', 'Disabilitas'],
            ] as const
          ).map(([k, lbl]) => (
            <button key={k} type="button" aria-pressed={mode === k} onClick={() => setMode(k)}>
              {lbl}
            </button>
          ))}
        </div>

        <button type="button" className="btn" disabled={!diff?.rows.length} onClick={() => void copyTsv()}>
          Salin Diff
        </button>
      </div>

      {diff ? (
        <div style={{ fontSize: '0.8rem', color: 'var(--ink-soft)' }}>
          {loading ? 'Memuat perbandingan…' : (
            <>
              Ditemukan perubahan angka pada <strong>{diff.changed_count}</strong> dari <strong>{diff.total_regions}</strong> wilayah.
            </>
          )}
        </div>
      ) : null}

      <div className="table-wrapper" style={{ maxBlockSize: '45vh' }}>
        <table className="pdpb-table" style={{ minInlineSize: 640 }}>
          <thead>
            <tr>
              {(diff?.headers || []).map((h, i) => (
                <th key={h} style={{ textAlign: i === 0 ? 'left' : 'right' }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(diff?.rows || []).map((row, ri) => (
              <tr key={ri}>
                {row.map((cell, ci) =>
                  ci === 0 ? (
                    <th key={ci} scope="row">{titleCase(cell.text)}</th>
                  ) : (
                    <td
                      key={ci}
                      style={{
                        color: cell.delta > 0 ? 'var(--emerald)' : cell.delta < 0 ? 'var(--crimson)' : undefined,
                        fontWeight: cell.delta !== 0 ? 700 : undefined,
                      }}
                    >
                      {cell.text}
                    </td>
                  ),
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </TopLayerDialog>
  );
}
