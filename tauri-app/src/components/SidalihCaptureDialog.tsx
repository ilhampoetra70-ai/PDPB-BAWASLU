import { useCallback, useEffect, useState } from 'react';
import {
  captureSidalihWindow,
  clearSidalihSession,
  closeSidalihWindow,
  getSidalihSessionStatus,
  openSidalihWindow,
  sidecarCall,
  type CapturedPagePayload,
  type SidalihSessionStatus,
} from '../api';
import { fmtInt } from '../utils/format';
import { TopLayerDialog } from './TopLayerDialog';

const DEFAULT_SIDALIH_URL = 'https://sidalih.kpu.go.id';
const URL_STORAGE_KEY = 'sidalih_portal_url';
const KEEP_SESSION_STORAGE_KEY = 'sidalih_keep_session';

function formatRemainingDuration(secs: number): string {
  const safe = Math.max(0, Math.floor(secs));
  const hours = Math.floor(safe / 3600);
  const mins = Math.floor((safe % 3600) / 60);
  if (hours > 0) return `${hours} jam ${mins} mnt`;
  if (mins > 0) return `${mins} mnt`;
  return '< 1 mnt';
}

interface TableStatusItem {
  found: boolean;
  count: number;
}

interface CapturePreviewResult {
  ready: boolean;
  tables: {
    aktif: TableStatusItem;
    tms: TableStatusItem;
    baru_ubah: TableStatusItem;
    disabilitas: TableStatusItem;
  };
  tot_kpu: number;
  tot_tps: number;
  tot_baru: number;
  tot_tms: number;
  detected_period: string;
  detected_period_label: string;
  detected_lokasi: string;
  quality_issues: Array<{ status?: string; region?: string; check?: string; detail?: string }>;
  fragment_count: number;
  source_urls: string[];
}

export interface ImportCapturedSidalihPayload {
  fragments: CapturedPagePayload[];
  period: string;
  revision: string;
  set_active: boolean;
  close_window: boolean;
}

interface SidalihCaptureDialogProps {
  open: boolean;
  busy: boolean;
  onClose: () => void;
  onImportCaptured: (payload: ImportCapturedSidalihPayload) => Promise<void>;
}

const TABLE_LABELS: Array<{ key: keyof CapturePreviewResult['tables']; label: string }> = [
  { key: 'aktif', label: 'Pemilih Aktif & TPS' },
  { key: 'tms', label: 'Pencoretan (TMS)' },
  { key: 'baru_ubah', label: 'Baru & Perbaikan Data' },
  { key: 'disabilitas', label: 'Pemilih Disabilitas' },
];

export function SidalihCaptureDialog({
  open,
  busy,
  onClose,
  onImportCaptured,
}: SidalihCaptureDialogProps) {
  const [url, setUrl] = useState(DEFAULT_SIDALIH_URL);
  const [keepSession, setKeepSession] = useState(true);
  const [sessionStatus, setSessionStatus] = useState<SidalihSessionStatus | null>(null);
  const [closeAfterSave, setCloseAfterSave] = useState(true);

  const [fragments, setFragments] = useState<CapturedPagePayload[]>([]);
  const [preview, setPreview] = useState<CapturePreviewResult | null>(null);

  const [year, setYear] = useState(2026);
  const [quarter, setQuarter] = useState(3);
  const [revision, setRevision] = useState('Sidalih Live');

  const [captureBusy, setCaptureBusy] = useState(false);
  const [windowOpened, setWindowOpened] = useState(false);
  const [error, setError] = useState('');

  const refreshSessionStatus = useCallback(async () => {
    try {
      const st = await getSidalihSessionStatus();
      setSessionStatus(st);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    try {
      const savedUrl = localStorage.getItem(URL_STORAGE_KEY);
      if (savedUrl) setUrl(savedUrl);
      const savedKeep = localStorage.getItem(KEEP_SESSION_STORAGE_KEY);
      if (savedKeep === '0') setKeepSession(false);
      else if (savedKeep === '1') setKeepSession(true);
    } catch {
      /* ignore */
    }
    setFragments([]);
    setPreview(null);
    setRevision('Sidalih Live');
    setError('');
    void refreshSessionStatus();
  }, [open, refreshSessionStatus]);

  const handleToggleKeepSession = (checked: boolean) => {
    setKeepSession(checked);
    try {
      localStorage.setItem(KEEP_SESSION_STORAGE_KEY, checked ? '1' : '0');
    } catch {
      /* ignore */
    }
  };

  const handleOpenWindow = async () => {
    setError('');
    const trimmed = url.trim();
    if (!trimmed.startsWith('https://')) {
      setError('Alamat portal wajib diawali https://');
      return;
    }
    setCaptureBusy(true);
    try {
      try {
        localStorage.setItem(URL_STORAGE_KEY, trimmed);
      } catch {
        /* ignore */
      }
      await openSidalihWindow(trimmed, !keepSession);
      setWindowOpened(true);
      await refreshSessionStatus();
    } catch (err) {
      setError(String(err));
    } finally {
      setCaptureBusy(false);
    }
  };

  const handleClearSession = async () => {
    setError('');
    setCaptureBusy(true);
    try {
      await clearSidalihSession();
      setWindowOpened(false);
      await refreshSessionStatus();
    } catch (err) {
      setError(String(err));
    } finally {
      setCaptureBusy(false);
    }
  };

  const handleCloseBrowser = async () => {
    setError('');
    try {
      await closeSidalihWindow();
      setWindowOpened(false);
    } catch (err) {
      setError(String(err));
    }
  };

  const runPreview = async (nextFragments: CapturedPagePayload[]) => {
    const res = await sidecarCall<CapturePreviewResult>('preview_captured_html', {
      fragments: nextFragments,
    });
    setFragments(nextFragments);
    setPreview(res);

    const m = /^(\d{4})-([1-4])$/.exec(res.detected_period || '');
    if (m) {
      setYear(Number(m[1]));
      setQuarter(Number(m[2]));
    }
  };

  const handleCapture = async (appendMode: boolean) => {
    setError('');
    setCaptureBusy(true);
    try {
      const captured = await captureSidalihWindow();
      const nextFragments = appendMode ? [...fragments, captured] : [captured];
      await runPreview(nextFragments);
    } catch (err) {
      setError(String(err));
    } finally {
      setCaptureBusy(false);
    }
  };

  const handleResetCapture = () => {
    setFragments([]);
    setPreview(null);
    setError('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!preview?.ready || !fragments.length) {
      setError('Tangkap halaman yang memuat minimal tabel Pemilih Aktif terlebih dahulu.');
      return;
    }
    if (!Number.isInteger(year) || year < 2020 || year > 2035) {
      setError('Tahun periode harus antara 2020 hingga 2035.');
      return;
    }
    setError('');
    await onImportCaptured({
      fragments,
      period: `${year}-${quarter}`,
      revision: revision.trim() || 'Sidalih Live',
      set_active: true,
      close_window: closeAfterSave,
    });
  };

  const working = busy || captureBusy;

  return (
    <TopLayerDialog
      open={open}
      onClose={onClose}
      wide
      titleId="dlgSidalihCaptureTitle"
      title="Ambil Data Langsung dari Portal Sidalih"
      subtitle="Login mandiri di jendela browser bawaan aplikasi tanpa menyimpan kata sandi atau kunci OTP."
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {/* Step 1: Portal URL & Window Controls */}
        <section className="dropdown-panel" style={{ marginTop: 0 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
            <strong style={{ fontSize: '0.84rem', color: 'var(--navy)' }}>
              1. Buka Portal &amp; Login Mandiri
            </strong>
            <button
              type="button"
              className="btn"
              style={{ height: 26, fontSize: '0.74rem', padding: '0 8px' }}
              onClick={() => setUrl(DEFAULT_SIDALIH_URL)}
            >
              Reset URL Default
            </button>
          </div>

          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <input
              type="url"
              className="text-input"
              style={{ flex: 1, minWidth: 260 }}
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://sidalih.kpu.go.id"
              aria-label="Alamat URL Portal Sidalih"
            />
            <button
              type="button"
              className="btn btn-primary"
              disabled={working}
              onClick={() => void handleOpenWindow()}
            >
              {windowOpened ? 'Fokus / Muat Ulang Jendela' : 'Buka Jendela Sidalih'}
            </button>
            {windowOpened ? (
              <button type="button" className="btn" disabled={working} onClick={() => void handleCloseBrowser()}>
                Tutup Jendela
              </button>
            ) : null}
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: '0.78rem', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={keepSession}
                onChange={(e) => handleToggleKeepSession(e.target.checked)}
              />
              <span>Simpan sesi login sementara hingga 24 jam (hindari login &amp; OTP berulang)</span>
            </label>
            <span style={{ fontSize: '0.75rem', color: 'var(--ink-soft)' }}>
              URL otomatis tersimpan jika KPU mengganti domain/alamat.
            </span>
          </div>

          {sessionStatus?.active ? (
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: 8,
                marginTop: 8,
                padding: '7px 10px',
                borderRadius: 8,
                border: '1px solid var(--border)',
                background: 'var(--bg-card)',
                fontSize: '0.77rem',
              }}
            >
              <span>
                <span className="pill pill-success" style={{ marginRight: 8 }}>Sesi Aktif</span>
                Tersimpan · otomatis dihapus dalam <strong>{formatRemainingDuration(sessionStatus.remaining_secs)}</strong>
              </span>
              <button
                type="button"
                className="btn"
                style={{ height: 26, fontSize: '0.74rem', padding: '0 10px' }}
                disabled={working}
                onClick={() => void handleClearSession()}
              >
                Hapus Sesi Login
              </button>
            </div>
          ) : null}
        </section>

        {/* Step 2: Capture Action */}
        <section className="dropdown-panel" style={{ marginTop: 0 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <div>
              <strong style={{ fontSize: '0.84rem', color: 'var(--navy)' }}>
                2. Tangkap Tabel Rekap yang Sedang Terbuka
              </strong>
              <p style={{ margin: '2px 0 0', fontSize: '0.77rem', color: 'var(--ink-soft)' }}>
                Setelah login dan halaman rekap tampil di jendela Sidalih, klik tangkap. Jika tabel terpisah antar-tab, gunakan{' '}
                <em>Gabung Tangkapan</em>.
              </p>
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-primary"
                disabled={working}
                onClick={() => void handleCapture(false)}
              >
                {captureBusy ? 'Mengambil HTML…' : 'Tangkap Halaman Ini'}
              </button>
              {fragments.length > 0 ? (
                <>
                  <button
                    type="button"
                    className="btn"
                    disabled={working}
                    onClick={() => void handleCapture(true)}
                  >
                    + Gabung Tangkapan (Tab Lain)
                  </button>
                  <button type="button" className="btn" disabled={working} onClick={handleResetCapture}>
                    Bersihkan
                  </button>
                </>
              ) : null}
            </div>
          </div>
        </section>

        {/* Step 3: Verification Preview & Save */}
        {preview ? (
          <form onSubmit={(e) => void handleSubmit(e)} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 8 }}>
              {TABLE_LABELS.map((item) => {
                const st = preview.tables[item.key];
                return (
                  <div
                    key={item.key}
                    style={{
                      padding: '8px 10px',
                      borderRadius: 8,
                      border: '1px solid var(--border)',
                      background: 'var(--bg-card)',
                    }}
                  >
                    <div style={{ fontSize: '0.74rem', color: 'var(--ink-soft)', fontWeight: 600 }}>{item.label}</div>
                    <div style={{ marginTop: 4 }}>
                      <span className={`pill ${st.found ? 'pill-success' : 'pill-warn'}`}>
                        {st.found ? `✓ Terbaca (${st.count})` : 'Belum ditemukan'}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>

            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                gap: 14,
                padding: '9px 12px',
                borderRadius: 8,
                border: '1px solid var(--border)',
                background: 'var(--bg-subtle)',
                fontSize: '0.8rem',
              }}
            >
              <span><strong>Pemilih Aktif:</strong> <span className="num">{fmtInt(preview.tot_kpu)}</span></span>
              <span><strong>TPS:</strong> <span className="num">{fmtInt(preview.tot_tps)}</span></span>
              <span><strong>Baru:</strong> <span className="num">+{fmtInt(preview.tot_baru)}</span></span>
              <span><strong>TMS:</strong> <span className="num">−{fmtInt(preview.tot_tms)}</span></span>
              {preview.detected_lokasi ? <span><strong>Lokasi:</strong> {preview.detected_lokasi}</span> : null}
              <span style={{ marginLeft: 'auto', color: 'var(--ink-soft)' }}>
                {preview.fragment_count} tangkapan digabung
              </span>
            </div>

            {preview.quality_issues.length > 0 ? (
              <div style={{ fontSize: '0.77rem', color: 'var(--amber)' }}>
                Catatan parsing ({preview.quality_issues.length}):{' '}
                {preview.quality_issues.map((q) => `${q.region || 'Wilayah'} (${q.detail || q.check || 'periksa'})`).join('; ')}
              </div>
            ) : null}

            <div style={{ display: 'grid', gridTemplateColumns: '105px 155px 1fr', gap: 10 }}>
              <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: '0.78rem', fontWeight: 600 }}>
                <span>Tahun</span>
                <input
                  type="number"
                  className="text-input num"
                  min={2020}
                  max={2035}
                  value={year}
                  onChange={(e) => setYear(Number(e.target.value) || 2026)}
                />
              </label>
              <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: '0.78rem', fontWeight: 600 }}>
                <span>Triwulan</span>
                <select
                  className="period-select"
                  style={{ maxWidth: 'none', height: 34 }}
                  value={quarter}
                  onChange={(e) => setQuarter(Number(e.target.value))}
                >
                  <option value={1}>Triwulan I (Maret)</option>
                  <option value={2}>Triwulan II (Juni)</option>
                  <option value={3}>Triwulan III (September)</option>
                  <option value={4}>Triwulan IV (Desember)</option>
                </select>
              </label>
              <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: '0.78rem', fontWeight: 600 }}>
                <span>Label Revisi / Sumber</span>
                <input
                  type="text"
                  className="text-input"
                  value={revision}
                  onChange={(e) => setRevision(e.target.value)}
                />
              </label>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
              <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: '0.8rem', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={closeAfterSave}
                  onChange={(e) => setCloseAfterSave(e.target.checked)}
                />
                <span>Tutup jendela Sidalih setelah disimpan</span>
              </label>

              <div style={{ display: 'flex', gap: 8 }}>
                <button type="button" className="btn" onClick={onClose}>
                  Batal
                </button>
                <button type="submit" className="btn btn-primary" disabled={working || !preview.ready}>
                  Simpan &amp; Muat ke Aplikasi
                </button>
              </div>
            </div>
          </form>
        ) : (
          <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
            <button type="button" className="btn" onClick={onClose}>
              Tutup
            </button>
          </div>
        )}

        {error ? (
          <p style={{ color: 'var(--crimson)', fontSize: '0.8rem', margin: 0 }}>{error}</p>
        ) : null}
      </div>
    </TopLayerDialog>
  );
}
