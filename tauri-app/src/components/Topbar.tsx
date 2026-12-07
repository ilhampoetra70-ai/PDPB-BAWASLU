import type { AppState, NavKey } from '../types';

interface TopbarProps {
  activeNav: NavKey;
  state: AppState | null;
  busy: boolean;
  updateVersion: string | null;
  onOpenUpdate: () => void;
  onDismissUpdate: () => void;
  onSelectPeriod: (period: string) => void;
  onOpenData: () => void;
  onScaleChange: (delta: number) => void;
  onToggleTheme: () => void;
}

const TITLES: Record<NavKey, string> = {
  ringkasan: 'Ringkasan',
  data: 'Data Rincian & Grafik',
  arsip: 'Pustaka Berkas & Arsip Periode',
  pemeriksaan: 'Pemeriksaan & Anomali',
  ujipetik: 'Uji Petik & Tindak Lanjut',
  perbandingan: 'Perbandingan Antartriwulan',
  laporan: 'Laporan & Pratinjau',
};

export function Topbar({
  activeNav,
  state,
  busy,
  updateVersion,
  onOpenUpdate,
  onDismissUpdate,
  onSelectPeriod,
  onOpenData,
  onScaleChange,
  onToggleTheme,
}: TopbarProps) {
  const summary = state?.summary && 'per_kec' in state.summary ? state.summary : null;
  const regionCount = summary ? Object.keys(summary.per_kec).length : 0;
  const discrepCount = summary ? summary.discrepancies.length : 0;
  const unitPlural = state?.profile.sub_unit_plural || 'kecamatan';

  const uniquePeriods = state
    ? Array.from(new Map(state.periods.map((p) => [p.period, p])).values())
    : [];

  return (
    <header className="topbar">
      <h1 className="topbar-title">{TITLES[activeNav]}</h1>

      {uniquePeriods.length > 0 ? (
        <select
          className="period-select"
          aria-label="Periode aktif"
          value={state?.is_preview ? '' : state?.active_period || ''}
          disabled={busy}
          onChange={(e) => {
            if (e.target.value) onSelectPeriod(e.target.value);
          }}
        >
          {state?.is_preview ? (
            <option value="">{state.active_period_label}</option>
          ) : null}
          {uniquePeriods.map((p) => (
            <option key={p.period} value={p.period}>
              {p.period_label} {p.is_final ? `· Final v${p.final_revision ?? 1}` : '· Draf'}
            </option>
          ))}
        </select>
      ) : (
        <span className="pill pill-gold">
          {state?.active_period_label || 'Memuat periode…'}
        </span>
      )}

      {summary ? (
        <span className={`pill ${discrepCount === 0 ? 'pill-success' : 'pill-danger'}`}>
          {discrepCount === 0
            ? `✓ ${regionCount}/${regionCount} ${unitPlural} Cocok`
            : `! ${discrepCount} ${unitPlural} Selisih`}
        </span>
      ) : null}

      <div className="topbar-actions">
        {updateVersion ? (
          <div className="update-pill" role="status" aria-label={`Pembaruan tersedia v${updateVersion}`}>
            <button
              type="button"
              className="update-pill-main"
              onClick={onOpenUpdate}
              title={`Klik untuk melihat pembaruan v${updateVersion}`}
            >
              ↑ v{updateVersion}
            </button>
            <button
              type="button"
              className="update-pill-dismiss"
              onClick={onDismissUpdate}
              aria-label="Sembunyikan notifikasi pembaruan"
              title="Sembunyikan sementara"
            >
              ×
            </button>
          </div>
        ) : null}

        <button
          type="button"
          className="btn btn-primary"
          disabled={busy}
          onClick={onOpenData}
        >
          Buka Data
        </button>

        <div className="scale-group" role="group" aria-label="Ukuran teks">
          <button type="button" title="Perkecil teks" onClick={() => onScaleChange(-0.06)}>
            A−
          </button>
          <button type="button" title="Perbesar teks" onClick={() => onScaleChange(0.06)}>
            A+
          </button>
        </div>

        <button
          type="button"
          className="btn"
          id="themeToggle"
          aria-label="Ganti tema tampilan"
          onClick={onToggleTheme}
        >
          <span className="theme-opt-dark">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" />
            </svg>
            Mode Gelap
          </span>
          <span className="theme-opt-light">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="5" />
              <path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42" />
            </svg>
            Mode Terang
          </span>
        </button>
      </div>
    </header>
  );
}
