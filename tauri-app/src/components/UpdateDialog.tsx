import { useEffect, useState } from 'react';
import { pickOpenUpdateZip, quitApp, sidecarCall } from '../api';
import type { UpdateCheckResult, UpdaterInfo } from '../types';
import { TopLayerDialog } from './TopLayerDialog';

interface UpdateDialogProps {
  open: boolean;
  initialInfo: UpdaterInfo | null;
  initialCheck: UpdateCheckResult | null;
  onClose: () => void;
  onUpdateFound: (res: UpdateCheckResult) => void;
  onNotify: (msg: string) => void;
}

function formatBytes(numBytes: number): string {
  if (!numBytes || numBytes <= 0) return '—';
  const units = ['B', 'KB', 'MB', 'GB'];
  let val = numBytes;
  for (const unit of units) {
    if (val < 1024 || unit === units[units.length - 1]) {
      return unit === 'B' ? `${Math.round(val)} B` : `${val.toFixed(1)} ${unit}`;
    }
    val /= 1024;
  }
  return `${numBytes} B`;
}

export function UpdateDialog({
  open,
  initialInfo,
  initialCheck,
  onClose,
  onUpdateFound,
  onNotify,
}: UpdateDialogProps) {
  const [updaterInfo, setUpdaterInfo] = useState<UpdaterInfo | null>(initialInfo);
  const [checkResult, setCheckResult] = useState<UpdateCheckResult | null>(initialCheck);
  const [localZipPath, setLocalZipPath] = useState<string | null>(null);

  const [repo, setRepo] = useState(initialInfo?.config.repo || 'ilhampoetra70-ai/PDPB-BAWASLU');
  const [manifestUrl, setManifestUrl] = useState(initialInfo?.config.manifest_url || '');
  const [autoCheck, setAutoCheck] = useState(initialInfo?.config.auto_check ?? true);
  const [token, setToken] = useState('');
  const [clearToken, setClearToken] = useState(false);

  const [busyAction, setBusyAction] = useState<'none' | 'check' | 'zip' | 'apply' | 'save'>('none');
  const [error, setError] = useState('');
  const [statusNote, setStatusNote] = useState('');

  useEffect(() => {
    if (!open) return;
    setError('');
    setStatusNote('');
    setLocalZipPath(null);
    if (initialCheck) setCheckResult(initialCheck);
    void (async () => {
      try {
        const info = await sidecarCall<UpdaterInfo>('get_updater_info');
        setUpdaterInfo(info);
        setRepo(info.config.repo || info.default_repo);
        setManifestUrl(info.config.manifest_url || '');
        setAutoCheck(info.config.auto_check);
        setToken('');
        setClearToken(false);
      } catch (err) {
        setError(String(err));
      }
    })();
  }, [open, initialCheck]);

  const handleCheckOnline = async () => {
    setError('');
    setStatusNote('');
    setLocalZipPath(null);
    setBusyAction('check');
    try {
      const res = await sidecarCall<UpdateCheckResult>('check_for_updates', {
        repo: repo.trim(),
        manifest_url: manifestUrl.trim(),
        ...(token.trim() ? { token: token.trim() } : {}),
      });
      setCheckResult(res);
      onUpdateFound(res);
      if (res.update_available && res.info) {
        setStatusNote(`Pembaruan tersedia: v${res.info.version}`);
      } else {
        setStatusNote(`Aplikasi sudah menggunakan versi terbaru (v${res.current_version}).`);
      }
    } catch (err) {
      setError(String(err));
    } finally {
      setBusyAction('none');
    }
  };

  const handlePickLocalZip = async () => {
    setError('');
    setStatusNote('');
    try {
      const picked = await pickOpenUpdateZip();
      if (!picked) return;
      setBusyAction('zip');
      const res = await sidecarCall<UpdateCheckResult>('inspect_update_zip', { path: picked });
      setLocalZipPath(picked);
      setCheckResult(res);
      setStatusNote(
        res.update_available && res.info
          ? `Paket ZIP siap dipasang: v${res.info.version}`
          : `Paket ZIP v${res.info?.version || res.current_version} tidak lebih baru dari versi aktif.`,
      );
    } catch (err) {
      setLocalZipPath(null);
      setError(String(err));
    } finally {
      setBusyAction('none');
    }
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setStatusNote('');
    setBusyAction('save');
    try {
      const next = await sidecarCall<UpdaterInfo>('save_updater_config', {
        repo: repo.trim(),
        manifest_url: manifestUrl.trim(),
        auto_check: autoCheck,
        clear_token: clearToken,
        ...(token.trim() ? { token: token.trim() } : {}),
      });
      setUpdaterInfo(next);
      setToken('');
      setClearToken(false);
      setStatusNote('Pengaturan pembaruan berhasil disimpan.');
      onNotify('Pengaturan pembaruan tersimpan.');
    } catch (err) {
      setError(String(err));
    } finally {
      setBusyAction('none');
    }
  };

  const handleApplyUpdate = async () => {
    if (!checkResult?.info) return;
    setError('');
    setBusyAction('apply');
    try {
      const res = await sidecarCall<{ ok: boolean; should_exit: boolean; to_version: string }>(
        'apply_update',
        localZipPath
          ? { local_zip: localZipPath }
          : { info: checkResult.info },
      );
      if (res.ok && res.should_exit) {
        setStatusNote(`Paket v${res.to_version} siap. Menutup aplikasi untuk menyelesaikan pembaruan…`);
        window.setTimeout(() => {
          void quitApp();
        }, 350);
      }
    } catch (err) {
      setError(String(err));
      setBusyAction('none');
    }
  };

  const isBusy = busyAction !== 'none';
  const modeLabel = updaterInfo?.install_mode === 'portable' ? 'Portable' : 'Pengembangan (Unpacked)';
  const candidate = checkResult?.info ?? null;
  const canApply = Boolean(
    candidate &&
      (checkResult?.update_available || localZipPath) &&
      !(updaterInfo?.install_mode === 'unpacked' && updaterInfo?.git_is_dirty),
  );

  return (
    <TopLayerDialog
      open={open}
      onClose={onClose}
      wide
      titleId="dlgUpdateTitle"
      title="Pembaruan Aplikasi"
      subtitle={`Versi terpasang v${updaterInfo?.current_version || '2.0.1'} · Mode ${modeLabel}`}
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <section className="dropdown-panel" style={{ marginTop: 0 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <div>
              <strong style={{ fontSize: '0.86rem', color: 'var(--navy)' }}>
                Cek Rilis Resmi &amp; Paket Offline
              </strong>
              <p style={{ margin: '2px 0 0', fontSize: '0.78rem', color: 'var(--ink-soft)' }}>
                Data arsip periode, profil lembaga, dan berkas lokal tetap aman saat pembaruan dijalankan.
              </p>
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-primary"
                disabled={isBusy}
                onClick={() => void handleCheckOnline()}
              >
                {busyAction === 'check' ? 'Memeriksa…' : 'Periksa Pembaruan'}
              </button>
              <button
                type="button"
                className="btn"
                disabled={isBusy}
                onClick={() => void handlePickLocalZip()}
              >
                {busyAction === 'zip' ? 'Memeriksa ZIP…' : 'Pasang dari ZIP Offline'}
              </button>
            </div>
          </div>
        </section>

        {updaterInfo?.install_mode === 'unpacked' && updaterInfo?.git_is_dirty ? (
          <div
            style={{
              padding: '10px 12px',
              borderRadius: 10,
              border: '1px solid color-mix(in srgb, var(--amber) 45%, transparent)',
              background: 'var(--amber-bg)',
              color: 'var(--ink)',
              fontSize: '0.79rem',
            }}
          >
            <strong style={{ color: 'var(--amber)' }}>Mode Pengembangan Git Aktif:</strong>{' '}
            Repositori memiliki perubahan lokal yang belum di-commit. Pemasangan pembaruan otomatis dinonaktifkan agar perubahan kode tidak tertimpa.
          </div>
        ) : null}

        {statusNote ? (
          <div style={{ fontSize: '0.81rem', fontWeight: 600, color: 'var(--emerald)' }}>
            {statusNote}
          </div>
        ) : null}

        {candidate ? (
          <section className="mini-stat" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <strong style={{ fontSize: '0.94rem', color: 'var(--navy)' }}>
                  Versi v{candidate.version}
                </strong>
                <span className={`pill ${checkResult?.update_available ? 'pill-success' : ''}`}>
                  {checkResult?.update_available ? 'Pembaruan Tersedia' : 'Versi Sama / Lebih Lama'}
                </span>
              </div>
              <span style={{ fontSize: '0.76rem', color: 'var(--ink-soft)' }}>
                {candidate.published_at || checkResult?.source_label}
              </span>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, fontSize: '0.78rem', color: 'var(--ink-soft)' }}>
              <span><strong>Paket:</strong> <code>{candidate.asset_name}</code></span>
              <span><strong>Ukuran:</strong> {formatBytes(candidate.size_bytes)}</span>
              <span>
                <strong>SHA-256:</strong>{' '}
                {candidate.sha256 ? `${candidate.sha256.slice(0, 12)}… (terverifikasi)` : 'ZIP lokal'}
              </span>
            </div>

            {candidate.notes ? (
              <pre className="update-notes-box">{candidate.notes}</pre>
            ) : null}

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button
                type="button"
                className="btn btn-primary"
                disabled={isBusy || !canApply}
                onClick={() => void handleApplyUpdate()}
              >
                {busyAction === 'apply' ? 'Mengunduh & Menyiapkan…' : 'Unduh & Pasang Pembaruan'}
              </button>
            </div>
          </section>
        ) : null}

        <details style={{ border: '1px solid var(--border)', borderRadius: 10, padding: '10px 12px', background: 'var(--bg-subtle)' }}>
          <summary style={{ cursor: 'pointer', fontSize: '0.82rem', fontWeight: 650, color: 'var(--navy)' }}>
            Pengaturan Sumber Pembaruan
          </summary>
          <form onSubmit={(e) => void handleSaveSettings(e)} style={{ display: 'flex', flexDirection: 'column', gap: 10, marginTop: 12 }}>
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontSize: '0.8rem', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={autoCheck}
                onChange={(e) => setAutoCheck(e.target.checked)}
              />
              <span>Periksa pembaruan secara senyap saat aplikasi dibuka (tanpa pop-up)</span>
            </label>

            <div className="form-grid">
              <label>
                <span className="field-lbl">Repositori GitHub (pemilik/repo)</span>
                <input
                  type="text"
                  className="text-input"
                  value={repo}
                  onChange={(e) => setRepo(e.target.value)}
                  placeholder="ilhampoetra70-ai/PDPB-BAWASLU"
                />
              </label>

              <label>
                <span className="field-lbl">Manifest URL / Folder Lokal (opsional)</span>
                <input
                  type="text"
                  className="text-input"
                  value={manifestUrl}
                  onChange={(e) => setManifestUrl(e.target.value)}
                  placeholder="Kosongkan untuk GitHub Releases"
                />
              </label>
            </div>

            <div style={{ display: 'flex', gap: 8, alignItems: 'flex-end', flexWrap: 'wrap' }}>
              <label style={{ flex: 1, minWidth: 240 }}>
                <span className="field-lbl">
                  Token GitHub Opsional ({updaterInfo?.config.has_token && !clearToken ? 'tersimpan aman' : 'belum diisi'})
                </span>
                <input
                  type="password"
                  className="text-input"
                  value={token}
                  onChange={(e) => {
                    setToken(e.target.value);
                    if (e.target.value) setClearToken(false);
                  }}
                  placeholder="Isi hanya jika repo privat / rate-limit"
                />
              </label>
              {updaterInfo?.config.has_token && !clearToken ? (
                <button
                  type="button"
                  className="btn"
                  disabled={isBusy}
                  onClick={() => {
                    setClearToken(true);
                    setToken('');
                  }}
                >
                  Hapus Token
                </button>
              ) : null}
              <button type="submit" className="btn" disabled={isBusy}>
                {busyAction === 'save' ? 'Menyimpan…' : 'Simpan Pengaturan'}
              </button>
            </div>
          </form>
        </details>

        {error ? (
          <p style={{ color: 'var(--crimson)', fontSize: '0.8rem', margin: 0 }}>{error}</p>
        ) : null}

        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <button type="button" className="btn" onClick={onClose}>
            Tutup
          </button>
        </div>
      </div>
    </TopLayerDialog>
  );
}
