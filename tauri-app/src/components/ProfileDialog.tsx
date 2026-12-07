import { useEffect, useState } from 'react';
import type { AppProfile, AppState } from '../types';
import { TopLayerDialog } from './TopLayerDialog';

interface ProfileDialogProps {
  open: boolean;
  state: AppState | null;
  busy: boolean;
  onClose: () => void;
  onSave: (profile: AppProfile) => Promise<void>;
}

export function ProfileDialog({ open, state, busy, onClose, onSave }: ProfileDialogProps) {
  const [form, setForm] = useState<AppProfile | null>(null);

  useEffect(() => {
    if (open && state) {
      setForm({ ...state.profile });
    }
  }, [open, state]);

  if (!form || !state) return null;

  const allPresets = [...state.presets.kabupaten, ...state.presets.provinsi];

  const handlePresetChange = (scopeId: string) => {
    const found = allPresets.find((p) => p.scope_id === scopeId);
    if (found) setForm({ ...found });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSave(form);
  };

  return (
    <TopLayerDialog
      open={open}
      onClose={onClose}
      titleId="dlgProfileTitle"
      title="Pengaturan Lembaga & Wilayah"
      subtitle="Sesuaikan tingkat Bawaslu, wilayah kerja, dan kop surat laporan resmi."
    >
      <form onSubmit={(e) => void handleSubmit(e)} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div>
          <label className="field-lbl" htmlFor="profPreset">Preset Wilayah (Sulawesi Tengah)</label>
          <select
            id="profPreset"
            className="period-select"
            style={{ width: '100%', maxWidth: '100%' }}
            value={form.scope_id}
            onChange={(e) => handlePresetChange(e.target.value)}
          >
            <optgroup label="Kabupaten / Kota">
              {state.presets.kabupaten.map((p) => (
                <option key={p.scope_id} value={p.scope_id}>{p.institution_short}</option>
              ))}
            </optgroup>
            <optgroup label="Provinsi">
              {state.presets.provinsi.map((p) => (
                <option key={p.scope_id} value={p.scope_id}>{p.institution_short}</option>
              ))}
            </optgroup>
          </select>
        </div>

        <div className="form-grid">
          <div>
            <label className="field-lbl" htmlFor="profCity">Kota Penandatanganan</label>
            <input
              id="profCity"
              className="text-input"
              style={{ width: '100%' }}
              value={form.signing_city}
              onChange={(e) => setForm({ ...form, signing_city: e.target.value })}
            />
          </div>
          <div>
            <label className="field-lbl" htmlFor="profCode">Kode Naskah Surat</label>
            <input
              id="profCode"
              className="text-input"
              style={{ width: '100%' }}
              value={form.letter_code}
              onChange={(e) => setForm({ ...form, letter_code: e.target.value })}
            />
          </div>
        </div>

        <div>
          <label className="field-lbl" htmlFor="profDiv">Nama Divisi (Kop / Tanda Tangan)</label>
          <input
            id="profDiv"
            className="text-input"
            style={{ width: '100%' }}
            value={form.division_name}
            onChange={(e) => setForm({ ...form, division_name: e.target.value })}
          />
        </div>

        <div>
          <label className="field-lbl" htmlFor="profAddr">Alamat Sekretariat (Kop Surat Saran)</label>
          <input
            id="profAddr"
            className="text-input"
            style={{ width: '100%' }}
            placeholder="Opsional, mis. Jl. Merdeka..."
            value={form.office_address}
            onChange={(e) => setForm({ ...form, office_address: e.target.value })}
          />
        </div>

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 4 }}>
          <button type="button" className="btn" onClick={onClose}>
            Batal
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            Simpan Profil
          </button>
        </div>
      </form>
    </TopLayerDialog>
  );
}
