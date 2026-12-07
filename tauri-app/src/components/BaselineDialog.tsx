import { useEffect, useState } from 'react';
import type { AppState } from '../types';
import { titleCase } from '../utils/format';
import { TopLayerDialog } from './TopLayerDialog';

interface BaselineDialogProps {
  open: boolean;
  state: AppState | null;
  busy: boolean;
  onClose: () => void;
  onSave: (values: Record<string, number>) => Promise<void>;
  onUsePreviousFinal: () => Promise<void>;
}

export function BaselineDialog({
  open,
  state,
  busy,
  onClose,
  onSave,
  onUsePreviousFinal,
}: BaselineDialogProps) {
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open || !state) return;
    const initial: Record<string, string> = {};
    const keys =
      state.summary && 'kec_names' in state.summary && state.summary.kec_names.length
        ? state.summary.kec_names
        : Object.keys(state.baseline || {});
    for (const k of keys) {
      initial[k] = String(state.baseline?.[k] ?? 0);
    }
    setDraft(initial);
    setError('');
  }, [open, state]);

  const unitLabel = state?.profile.sub_unit_label || 'Kecamatan';
  const keys = Object.keys(draft);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const parsed: Record<string, number> = {};
    let total = 0;
    for (const k of keys) {
      const clean = (draft[k] ?? '').replace(/[.,\s]/g, '');
      if (!/^\d+$/.test(clean)) {
        setError(`Angka pemilih awal untuk ${titleCase(k)} harus berupa bilangan bulat non-negatif.`);
        return;
      }
      const num = Number(clean);
      parsed[k] = num;
      total += num;
    }
    if (total <= 0) {
      setError('Total pemilih awal kabupaten/kota harus lebih dari nol.');
      return;
    }
    setError('');
    await onSave(parsed);
  };

  return (
    <TopLayerDialog
      open={open}
      onClose={onClose}
      titleId="dlgBaselineTitle"
      title={`Atur Pemilih Awal (C3) · ${state?.active_period_label || ''}`}
      subtitle={`Periksa atau ubah jumlah pemilih awal tiap ${unitLabel.toLowerCase()}.`}
    >
      {state?.previous_final_available ? (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
          <span style={{ fontSize: '0.8rem', color: 'var(--ink-soft)' }}>
            Final triwulan sebelumnya tersedia sebagai acuan otomatis.
          </span>
          <button
            type="button"
            className="btn"
            disabled={busy}
            onClick={() => void onUsePreviousFinal()}
          >
            Gunakan Final Sebelumnya
          </button>
        </div>
      ) : null}

      <form onSubmit={(e) => void handleSubmit(e)}>
        <div style={{ maxHeight: '46vh', overflow: 'auto', border: '1px solid var(--border)', borderRadius: 10 }}>
          <table className="pdpb-table" style={{ minInlineSize: '100%' }}>
            <thead>
              <tr>
                <th>{unitLabel}</th>
                <th>Pemilih Awal (C3)</th>
              </tr>
            </thead>
            <tbody>
              {keys.map((k) => (
                <tr key={k}>
                  <th scope="row">{titleCase(k)}</th>
                  <td>
                    <input
                      type="text"
                      className="text-input num"
                      style={{ width: 130, textAlign: 'right', height: 30 }}
                      value={draft[k] ?? '0'}
                      onChange={(e) => setDraft((prev) => ({ ...prev, [k]: e.target.value }))}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {error ? (
          <p style={{ color: 'var(--crimson)', fontSize: '0.8rem', margin: '10px 0 0' }}>{error}</p>
        ) : null}

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 14 }}>
          <button type="button" className="btn" onClick={onClose}>
            Batal
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            Simpan &amp; Hitung Ulang
          </button>
        </div>
      </form>
    </TopLayerDialog>
  );
}
