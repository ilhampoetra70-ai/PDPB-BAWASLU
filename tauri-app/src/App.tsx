import { lazy, Suspense, useCallback, useEffect, useState } from 'react';
import {
  closeSidalihWindow,
  openExternalPath,
  pickOpenBackupZip,
  pickOpenSidalihFile,
  pickSaveFile,
  sidecarCall,
} from './api';
import type { ManualPeriodPayload } from './components/ManualPeriodDialog';
import type { ImportCapturedSidalihPayload } from './components/SidalihCaptureDialog';
import { Sidebar } from './components/Sidebar';
import { Topbar } from './components/Topbar';
import type { AppProfile, AppState, DistrictNote, NavKey, UpdateCheckResult, UpdaterInfo } from './types';
import { OverviewView } from './views/OverviewView';

const DataView = lazy(() => import('./views/DataView').then((m) => ({ default: m.DataView })));
const ArchiveView = lazy(() => import('./views/ArchiveView').then((m) => ({ default: m.ArchiveView })));
const AuditView = lazy(() => import('./views/AuditView').then((m) => ({ default: m.AuditView })));
const UjiPetikView = lazy(() => import('./views/UjiPetikView').then((m) => ({ default: m.UjiPetikView })));
const ComparisonView = lazy(() => import('./views/ComparisonView').then((m) => ({ default: m.ComparisonView })));
const ReportView = lazy(() => import('./views/ReportView').then((m) => ({ default: m.ReportView })));

const AboutDialog = lazy(() => import('./components/AboutDialog').then((m) => ({ default: m.AboutDialog })));
const BaselineDialog = lazy(() => import('./components/BaselineDialog').then((m) => ({ default: m.BaselineDialog })));
const HelpDialog = lazy(() => import('./components/HelpDialog').then((m) => ({ default: m.HelpDialog })));
const ManualPeriodDialog = lazy(() =>
  import('./components/ManualPeriodDialog').then((m) => ({ default: m.ManualPeriodDialog })),
);
const OpenDataDialog = lazy(() =>
  import('./components/OpenDataDialog').then((m) => ({ default: m.OpenDataDialog })),
);
const ProfileDialog = lazy(() => import('./components/ProfileDialog').then((m) => ({ default: m.ProfileDialog })));
const RegionDialog = lazy(() => import('./components/RegionDialog').then((m) => ({ default: m.RegionDialog })));
const RevisionDiffDialog = lazy(() =>
  import('./components/RevisionDiffDialog').then((m) => ({ default: m.RevisionDiffDialog })),
);
const SidalihCaptureDialog = lazy(() =>
  import('./components/SidalihCaptureDialog').then((m) => ({ default: m.SidalihCaptureDialog })),
);
const UpdateDialog = lazy(() =>
  import('./components/UpdateDialog').then((m) => ({ default: m.UpdateDialog })),
);

function systemScheme(): 'light' | 'dark' {
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function currentRenderedScheme(meta: HTMLMetaElement | null): 'light' | 'dark' {
  const val = meta?.content;
  if (val === 'light' || val === 'dark') return val;
  return systemScheme();
}

export function App() {
  const [state, setState] = useState<AppState | null>(null);
  const [activeNav, setActiveNav] = useState<NavKey>('ringkasan');
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [toast, setToast] = useState('');
  const [uiScale, setUiScale] = useState(1);

  const [selectedRegion, setSelectedRegion] = useState<string | null>(null);
  const [openDataOpen, setOpenDataOpen] = useState(false);
  const [baselineOpen, setBaselineOpen] = useState(false);
  const [manualPeriodOpen, setManualPeriodOpen] = useState(false);
  const [sidalihCaptureOpen, setSidalihCaptureOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [diffOpen, setDiffOpen] = useState(false);
  const [updateOpen, setUpdateOpen] = useState(false);
  const [updaterInfo, setUpdaterInfo] = useState<UpdaterInfo | null>(null);
  const [availableUpdate, setAvailableUpdate] = useState<UpdateCheckResult | null>(null);
  const [updateDismissed, setUpdateDismissed] = useState(false);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(''), 2800);
    return () => window.clearTimeout(t);
  }, [toast]);

  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key === 'color-scheme') {
        const meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]');
        if (meta) meta.content = e.newValue ?? 'light dark';
      }
    };
    window.addEventListener('storage', onStorage);
    return () => window.removeEventListener('storage', onStorage);
  }, []);

  const loadInitialState = useCallback(async () => {
    setBusy(true);
    try {
      const next = await sidecarCall<AppState>('get_state');
      setState(next);
      setErrorMsg('');
    } catch (err) {
      setErrorMsg(String(err));
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void loadInitialState();
  }, [loadInitialState]);

  useEffect(() => {
    let cancelled = false;
    const timer = window.setTimeout(async () => {
      try {
        const info = await sidecarCall<UpdaterInfo>('get_updater_info', { consume_receipt: true });
        if (cancelled) return;
        setUpdaterInfo(info);
        if (info.last_result?.status === 'success' && info.last_result.to_version) {
          showToast(`Aplikasi berhasil diperbarui ke v${info.last_result.to_version}.`);
        } else if (info.last_result?.status === 'failed') {
          showToast('Pembaruan sebelumnya dibatalkan; versi lama tetap dipertahankan.');
        }
        if (info.config.auto_check && !info.auto_check_disabled_by_env) {
          const res = await sidecarCall<UpdateCheckResult>('check_for_updates');
          if (!cancelled && res.update_available && res.info) {
            setAvailableUpdate(res);
          }
        }
      } catch {
        /* Cek latar belakang gagal/offline diabaikan secara senyap */
      }
    }, 1800);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [showToast]);

  const runAction = async (fn: () => Promise<void>) => {
    setBusy(true);
    try {
      await fn();
      setErrorMsg('');
    } catch (err) {
      const msg = String(err);
      setErrorMsg(msg);
      showToast(msg);
    } finally {
      setBusy(false);
    }
  };

  const handleToggleTheme = () => {
    const meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]');
    if (!meta) return;
    const target = currentRenderedScheme(meta) === 'dark' ? 'light' : 'dark';
    try {
      if (target === systemScheme()) {
        localStorage.removeItem('color-scheme');
        meta.content = 'light dark';
      } else {
        localStorage.setItem('color-scheme', target);
        meta.content = target;
      }
    } catch {
      meta.content = target;
    }
  };

  const handleScaleChange = (delta: number) => {
    setUiScale((prev) => {
      const next = Math.max(0.86, Math.min(1.22, Number((prev + delta).toFixed(2))));
      document.documentElement.style.setProperty('--ui-scale', String(next));
      return next;
    });
  };

  const handleImportFile = () =>
    void runAction(async () => {
      const path = await pickOpenSidalihFile();
      if (!path) return;
      const next = await sidecarCall<AppState>('import_file', { path, set_active: true });
      setState(next);
      showToast(`Berkas berhasil dimuat: ${next.active_period_label}`);
    });

  const handleSelectPeriod = (period: string) =>
    void runAction(async () => {
      const next = await sidecarCall<AppState>('select_period', { period });
      setState(next);
    });

  const handleSelectRecord = (recordId: string) =>
    void runAction(async () => {
      const next = await sidecarCall<AppState>('select_period', { record_id: recordId });
      setState(next);
    });

  const handleRemoveRecord = (recordId: string) =>
    void runAction(async () => {
      const next = await sidecarCall<AppState>('remove_record', { record_id: recordId });
      setState(next);
      showToast('Entri berkas dihapus dari pustaka.');
    });

  const handleSaveSnapshot = () =>
    void runAction(async () => {
      const dest = await pickSaveFile(
        'Simpan Salinan Data PDPB',
        `Salinan_PDPB_${state?.active_period || 'aktif'}.pdpb`,
        'Salinan Data PDPB',
        ['pdpb', 'json'],
      );
      if (!dest) return;
      await sidecarCall('save_snapshot', { destination: dest });
      showToast(`Salinan data disimpan ke ${dest}`);
    });

  const handleSaveBaseline = async (values: Record<string, number>) => {
    await runAction(async () => {
      const next = await sidecarCall<AppState>('set_baseline', { values });
      setState(next);
      setBaselineOpen(false);
      showToast('Pemilih awal diperbarui dan seluruh metrik dihitung ulang.');
    });
  };

  const handleUsePrevFinalBaseline = async () => {
    await runAction(async () => {
      const next = await sidecarCall<AppState>('use_previous_final_baseline');
      setState(next);
      setBaselineOpen(false);
      showToast('Pemilih awal disinkronkan dari final triwulan sebelumnya.');
    });
  };

  const handleSaveManualPeriod = async (payload: ManualPeriodPayload) => {
    await runAction(async () => {
      const next = await sidecarCall<AppState>('add_manual_period', { ...payload });
      setState(next);
      setManualPeriodOpen(false);
      showToast(`Data periode ${payload.period} berhasil disimpan ke pustaka.`);
    });
  };

  const handleImportCapturedSidalih = async (payload: ImportCapturedSidalihPayload) => {
    await runAction(async () => {
      const next = await sidecarCall<AppState>('import_captured_html', {
        fragments: payload.fragments,
        period: payload.period,
        revision: payload.revision,
        set_active: payload.set_active,
      });
      setState(next);
      setSidalihCaptureOpen(false);
      if (payload.close_window) {
        try {
          await closeSidalihWindow();
        } catch {
          /* ignore */
        }
      }
      showToast(`Data Sidalih berhasil ditangkap & dimuat: ${next.active_period_label}`);
    });
  };

  const handleFinalize = async (note: string) => {
    await runAction(async () => {
      const next = await sidecarCall<AppState>('finalize_period', { note });
      setState(next);
      showToast(`Arsip final ditetapkan: ${next.active_period_label}`);
    });
  };

  const handleReopen = async (reason: string) => {
    await runAction(async () => {
      const next = await sidecarCall<AppState>('reopen_period', { reason });
      setState(next);
      showToast('Periode dibuka untuk perbaikan.');
    });
  };

  const handleSaveNotes = async (notesMap: Record<string, DistrictNote>) => {
    await runAction(async () => {
      const next = await sidecarCall<AppState>('save_district_notes', { notes_map: notesMap });
      setState(next);
      showToast('Catatan tindak lanjut tersimpan.');
    });
  };

  const handleBackup = () =>
    void runAction(async () => {
      const dest = await pickSaveFile(
        'Simpan Cadangan Seluruh Periode',
        'Cadangan_PDPB.zip',
        'Arsip Cadangan ZIP',
        ['zip'],
      );
      if (!dest) return;
      await sidecarCall('backup_periods', { destination: dest });
      showToast(`Cadangan disimpan ke ${dest}`);
    });

  const handleRestore = () =>
    void runAction(async () => {
      const src = await pickOpenBackupZip();
      if (!src) return;
      const res = await sidecarCall<{ state: AppState }>('restore_backup', { path: src });
      setState(res.state);
      showToast('Cadangan periode berhasil dipulihkan.');
    });

  const handleExportExcel = () =>
    void runAction(async () => {
      const dest = await pickSaveFile(
        'Simpan Rekap Excel',
        `Rekap_PDPB_${state?.active_period || 'aktif'}.xlsx`,
        'Excel Workbook',
        ['xlsx'],
      );
      if (!dest) return;
      await sidecarCall('export_excel', { destination: dest });
      showToast('Berkas Excel tersimpan.');
      await openExternalPath(dest);
    });

  const handleExportSamplingExcel = (totalSamples: number) =>
    void runAction(async () => {
      const dest = await pickSaveFile(
        'Simpan Alokasi Uji Petik Excel',
        `Uji_Petik_PDPB_${state?.active_period || 'aktif'}.xlsx`,
        'Excel Workbook',
        ['xlsx'],
      );
      if (!dest) return;
      await sidecarCall('export_sampling_excel', { destination: dest, total_samples: totalSamples });
      showToast('Rencana Uji Petik Excel tersimpan.');
      await openExternalPath(dest);
    });

  const handleExportDocx = (nonStage: boolean) =>
    void runAction(async () => {
      const dest = await pickSaveFile(
        'Simpan Laporan Word',
        `Laporan_PDPB_${state?.active_period || 'aktif'}.docx`,
        'Dokumen Word',
        ['docx'],
      );
      if (!dest) return;
      await sidecarCall('export_docx', { destination: dest, non_stage: nonStage });
      showToast('Laporan Word (.docx) tersimpan.');
      await openExternalPath(dest);
    });

  const handleExportSaranDocx = (nonStage = true) =>
    void runAction(async () => {
      const dest = await pickSaveFile(
        'Simpan Surat Saran Perbaikan',
        `Surat_Saran_PDPB_${state?.active_period || 'aktif'}.docx`,
        'Dokumen Word',
        ['docx'],
      );
      if (!dest) return;
      await sidecarCall('export_saran_docx', { destination: dest, non_stage: nonStage });
      showToast('Surat Saran (.docx) tersimpan.');
      await openExternalPath(dest);
    });

  const handleSaveProfile = async (profile: AppProfile) => {
    await runAction(async () => {
      const next = await sidecarCall<AppState>('update_profile', { profile });
      setState(next);
      setProfileOpen(false);
      showToast(`Profil diperbarui: ${next.profile.institution_short}`);
    });
  };

  const alertCount =
    (state?.analysis?.tms_screening.zero_mortality_count ?? 0) +
    (state?.analysis?.tps_capacity.pilkada_exceeded_count ?? 0);

  return (
    <div className="app-shell">
      <Sidebar
        activeNav={activeNav}
        onSelectNav={setActiveNav}
        profile={
          state?.profile ?? {
            scope_id: 'kab_tojo_una_una',
            level: 'kabupaten',
            region_name: 'Tojo Una-Una',
            institution_full: 'Bawaslu Kab. Tojo Una-Una',
            institution_short: 'Bawaslu Kab. Tojo Una-Una',
            institution_line2: 'Kabupaten Tojo Una-Una',
            partner_kpu: 'KPU Kabupaten Tojo Una-Una',
            division_name: '',
            signing_city: 'Ampana',
            office_address: '',
            letter_code: 'K.ST-10',
            legal_basis_article: 'Pasal 101',
            sub_unit_label: 'Kecamatan',
            sub_unit_plural: 'kecamatan',
            sub_supervisor_label: 'Panwaslu Kecamatan',
            expected_regions: [],
            auto_detect_regions: false,
            configured: true,
            schema_version: 1,
            is_provinsi: false,
            scope_title: 'Kabupaten',
            scope_lower: 'kabupaten',
          }
        }
        alertCount={alertCount}
        updateAvailable={Boolean(availableUpdate?.update_available && availableUpdate.info)}
        onOpenProfile={() => setProfileOpen(true)}
        onOpenHelp={() => setHelpOpen(true)}
        onOpenUpdate={() => setUpdateOpen(true)}
        onOpenAbout={() => setAboutOpen(true)}
      />

      <div className="main-col">
        <Topbar
          activeNav={activeNav}
          state={state}
          busy={busy}
          updateVersion={
            availableUpdate?.update_available && availableUpdate.info && !updateDismissed
              ? availableUpdate.info.version
              : null
          }
          onOpenUpdate={() => setUpdateOpen(true)}
          onDismissUpdate={() => setUpdateDismissed(true)}
          onSelectPeriod={handleSelectPeriod}
          onOpenData={() => setOpenDataOpen(true)}
          onScaleChange={handleScaleChange}
          onToggleTheme={handleToggleTheme}
        />

        <main className="workspace" data-ui-scale={uiScale}>
          {errorMsg ? (
            <div className="card" style={{ marginBottom: 14, borderColor: 'var(--crimson)' }}>
              <strong style={{ color: 'var(--crimson)' }}>Pemberitahuan Backend:</strong>{' '}
              <span>{errorMsg}</span>
            </div>
          ) : null}

          {!state ? (
            <div className="card">
              <h2 className="card-title">Menghubungkan Python Analysis Sidecar…</h2>
              <p className="card-sub">Menyiapkan pustaka periode dan analisis data Sidalih.</p>
            </div>
          ) : (
            <Suspense fallback={<div className="card"><p className="card-sub">Memuat halaman…</p></div>}>
              {activeNav === 'ringkasan' ? (
                <OverviewView state={state} onOpenRegion={setSelectedRegion} />
              ) : null}
              {activeNav === 'data' ? (
                <DataView
                  state={state}
                  busy={busy}
                  onExportExcel={handleExportExcel}
                  onOpenRegion={setSelectedRegion}
                  onNotify={showToast}
                />
              ) : null}
              {activeNav === 'arsip' ? (
                <ArchiveView
                  state={state}
                  busy={busy}
                  onImportFile={handleImportFile}
                  onOpenSidalihCapture={() => setSidalihCaptureOpen(true)}
                  onOpenManualPeriod={() => setManualPeriodOpen(true)}
                  onSelectRecord={handleSelectRecord}
                  onRemoveRecord={handleRemoveRecord}
                  onOpenBaseline={() => setBaselineOpen(true)}
                  onSaveSnapshot={handleSaveSnapshot}
                  onOpenDiff={() => setDiffOpen(true)}
                  onFinalize={handleFinalize}
                  onReopen={handleReopen}
                  onBackup={handleBackup}
                  onRestore={handleRestore}
                />
              ) : null}
              {activeNav === 'pemeriksaan' ? (
                <AuditView
                  state={state}
                  busy={busy}
                  onExportSaranDocx={() => handleExportSaranDocx(true)}
                  onOpenRegion={setSelectedRegion}
                  onNotify={showToast}
                />
              ) : null}
              {activeNav === 'ujipetik' ? (
                <UjiPetikView
                  state={state}
                  busy={busy}
                  onSaveNotes={handleSaveNotes}
                  onExportSamplingExcel={handleExportSamplingExcel}
                  onExportSaranDocx={() => handleExportSaranDocx(true)}
                  onOpenRegion={setSelectedRegion}
                />
              ) : null}
              {activeNav === 'perbandingan' ? (
                <ComparisonView
                  state={state}
                  onOpenRegion={setSelectedRegion}
                  onOpenManualPeriod={() => setManualPeriodOpen(true)}
                  onNotify={showToast}
                />
              ) : null}
              {activeNav === 'laporan' ? (
                <ReportView
                  state={state}
                  busy={busy}
                  onExportDocx={handleExportDocx}
                  onExportSaranDocx={handleExportSaranDocx}
                  onNotify={showToast}
                />
              ) : null}
            </Suspense>
          )}
        </main>
      </div>

      <Suspense fallback={null}>
        {openDataOpen ? (
          <OpenDataDialog
            open={openDataOpen}
            busy={busy}
            onClose={() => setOpenDataOpen(false)}
            onChooseSidalih={() => {
              setOpenDataOpen(false);
              setSidalihCaptureOpen(true);
            }}
            onChooseLocalFile={() => {
              setOpenDataOpen(false);
              handleImportFile();
            }}
          />
        ) : null}
        {selectedRegion ? (
          <RegionDialog regionName={selectedRegion} state={state} onClose={() => setSelectedRegion(null)} />
        ) : null}
        {baselineOpen ? (
          <BaselineDialog
            open={baselineOpen}
            state={state}
            busy={busy}
            onClose={() => setBaselineOpen(false)}
            onSave={handleSaveBaseline}
            onUsePreviousFinal={handleUsePrevFinalBaseline}
          />
        ) : null}
        {manualPeriodOpen ? (
          <ManualPeriodDialog
            open={manualPeriodOpen}
            state={state}
            busy={busy}
            onClose={() => setManualPeriodOpen(false)}
            onSave={handleSaveManualPeriod}
          />
        ) : null}
        {profileOpen ? (
          <ProfileDialog
            open={profileOpen}
            state={state}
            busy={busy}
            onClose={() => setProfileOpen(false)}
            onSave={handleSaveProfile}
          />
        ) : null}
        {helpOpen ? <HelpDialog open={helpOpen} state={state} onClose={() => setHelpOpen(false)} /> : null}
        {aboutOpen ? <AboutDialog open={aboutOpen} state={state} onClose={() => setAboutOpen(false)} /> : null}
        {diffOpen ? <RevisionDiffDialog open={diffOpen} onClose={() => setDiffOpen(false)} onNotify={showToast} /> : null}
        {sidalihCaptureOpen ? (
          <SidalihCaptureDialog
            open={sidalihCaptureOpen}
            busy={busy}
            onClose={() => setSidalihCaptureOpen(false)}
            onImportCaptured={handleImportCapturedSidalih}
          />
        ) : null}
        {updateOpen ? (
          <UpdateDialog
            open={updateOpen}
            initialInfo={updaterInfo}
            initialCheck={availableUpdate}
            onClose={() => setUpdateOpen(false)}
            onUpdateFound={(res) => {
              if (res.update_available && res.info) {
                setAvailableUpdate(res);
                setUpdateDismissed(false);
              } else {
                setAvailableUpdate(null);
              }
            }}
            onNotify={showToast}
          />
        ) : null}
      </Suspense>

      {toast ? (
        <div className="toast" role="status" aria-live="polite">
          {toast}
        </div>
      ) : null}
    </div>
  );
}
export default App;
