import { invoke } from '@tauri-apps/api/core';
import { open, save } from '@tauri-apps/plugin-dialog';

export async function sidecarCall<T>(
  method: string,
  params: Record<string, unknown> = {},
): Promise<T> {
  return invoke<T>('sidecar_call', { method, params });
}

export async function openExternalPath(path: string): Promise<void> {
  return invoke<void>('open_external_path', { path });
}

export async function pickOpenSidalihFile(): Promise<string | null> {
  const chosen = await open({
    title: 'Pilih Berkas Sidalih atau Salinan PDPB',
    multiple: false,
    filters: [
      { name: 'Berkas Sidalih & PDPB', extensions: ['mhtml', 'html', 'htm', 'pdpb', 'json'] },
      { name: 'Berkas Sidalih', extensions: ['mhtml', 'html', 'htm'] },
      { name: 'Salinan Data PDPB', extensions: ['pdpb', 'json'] },
    ],
  });
  return typeof chosen === 'string' ? chosen : null;
}

export async function pickOpenBackupZip(): Promise<string | null> {
  const chosen = await open({
    title: 'Pilih Cadangan PDPB (.zip)',
    multiple: false,
    filters: [{ name: 'Cadangan PDPB', extensions: ['zip'] }],
  });
  return typeof chosen === 'string' ? chosen : null;
}

export async function pickOpenUpdateZip(): Promise<string | null> {
  const chosen = await open({
    title: 'Pilih Paket Pembaruan (.zip)',
    multiple: false,
    filters: [{ name: 'Paket Pembaruan ZIP', extensions: ['zip'] }],
  });
  return typeof chosen === 'string' ? chosen : null;
}

export async function quitApp(): Promise<void> {
  return invoke<void>('quit_app');
}

export async function pickSaveFile(
  title: string,
  defaultPath: string,
  filterName: string,
  extensions: string[],
): Promise<string | null> {
  const chosen = await save({
    title,
    defaultPath,
    filters: [{ name: filterName, extensions }],
  });
  return chosen ?? null;
}

export interface CapturedPagePayload {
  url: string;
  title: string;
  html: string;
}

export interface SidalihSessionStatus {
  active: boolean;
  remaining_secs: number;
  expires_at: number | null;
}

export async function openSidalihWindow(url: string, incognito: boolean): Promise<void> {
  return invoke<void>('open_sidalih_window', { url, incognito });
}

export async function getSidalihSessionStatus(): Promise<SidalihSessionStatus> {
  return invoke<SidalihSessionStatus>('get_sidalih_session_status');
}

export async function clearSidalihSession(): Promise<void> {
  return invoke<void>('clear_sidalih_session');
}

export async function captureSidalihWindow(): Promise<CapturedPagePayload> {
  return invoke<CapturedPagePayload>('capture_sidalih_window');
}

export async function closeSidalihWindow(): Promise<void> {
  return invoke<void>('close_sidalih_window');
}
