import type { AppState } from '../types';
import { TopLayerDialog } from './TopLayerDialog';

interface AboutDialogProps {
  open: boolean;
  state: AppState | null;
  onClose: () => void;
}

export function AboutDialog({ open, state, onClose }: AboutDialogProps) {
  const version = state?.version || '2.0.0';
  const channel = state?.build_channel || 'Stabil';
  const releaseDate = state?.release_date || '2026';
  const repo = state?.update_repo || 'bawaslu-touna/rekap-pdpb';
  const profShort = state?.profile.institution_short || 'Bawaslu Kab. Tojo Una-Una';

  return (
    <TopLayerDialog
      open={open}
      onClose={onClose}
      titleId="dlgAboutTitle"
      title={state?.app_name || 'Rekap PDPB Bawaslu'}
      subtitle={`Versi v${version} · Rilis ${releaseDate} · ${channel} · Profil aktif: ${profShort}`}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 14, padding: '12px 14px', borderRadius: 12, background: 'var(--bg-subtle)', border: '1px solid var(--border)' }}>
        <img src="/assets/logo-bawaslu-emblem.png" alt="Logo Bawaslu" width={42} height={42} style={{ objectFit: 'contain' }} />
        <div style={{ fontSize: '0.84rem' }}>
          <strong>Aplikasi Pengawasan Pemutakhiran Data Pemilih Berkelanjutan</strong>
          <div style={{ color: 'var(--ink-soft)', marginTop: 2 }}>
            Arsitektur Hibrid Modern: Tauri v2 (Edge WebView2) + Python Analysis Sidecar Offline
          </div>
        </div>
      </div>

      <div className="mini-stat">
        <strong style={{ fontSize: '0.88rem', display: 'block', marginBottom: 6 }}>Pengembang &amp; Informasi Teknis</strong>
        <div style={{ fontSize: '0.82rem', lineHeight: 1.55, color: 'var(--ink-soft)' }}>
          <div><strong style={{ color: 'var(--ink)' }}>Dikembangkan oleh:</strong> Muh. Ilham S., S.IP.</div>
          <div>Staf Divisi Hukum, Pencegahan, Partisipasi Masyarakat, dan Hubungan Masyarakat — Bawaslu Kabupaten Tojo Una-Una (2026)</div>
          <div><strong style={{ color: 'var(--ink)' }}>Cakupan Pengguna:</strong> Bawaslu Provinsi dan Kabupaten/Kota se-Sulawesi Tengah.</div>
          <div><strong style={{ color: 'var(--ink)' }}>Repositori:</strong> <code>github.com/{repo}</code></div>
          <div><strong style={{ color: 'var(--ink)' }}>Teknologi:</strong> Tauri v2, Rust, React, TypeScript, Python Sidecar, python-docx, openpyxl.</div>
        </div>
      </div>

      <div className="mini-stat">
        <strong style={{ fontSize: '0.88rem', display: 'block', marginBottom: 6 }}>Tentang Aplikasi</strong>
        <p style={{ margin: 0, fontSize: '0.82rem', lineHeight: 1.55, color: 'var(--ink-soft)' }}>
          Aplikasi ini mendukung pengawasan Pemutakhiran Data Pemilih Berkelanjutan (PDPB).
          Berkas rekap Sidalih dibaca dan dicocokkan secara otomatis, lengkap dengan analisis perubahan antartriwulan,
          uji petik berstrata, arsip final berversi, serta ekspor laporan resmi (PDF, Word, Excel) secara 100% offline.
        </p>
      </div>

      <div className="mini-stat">
        <strong style={{ fontSize: '0.88rem', display: 'block', marginBottom: 6 }}>Fitur Utama</strong>
        <ul style={{ margin: 0, paddingLeft: 18, fontSize: '0.81rem', lineHeight: 1.55, color: 'var(--ink-soft)' }}>
          <li><strong>Multi-Wilayah Sulawesi Tengah:</strong> Mendukung Bawaslu Provinsi (13 Kab/Kota) dan 13 Kabupaten/Kota (176 Kecamatan).</li>
          <li><strong>Pemeriksaan Data Sidalih:</strong> Pencocokan Awal–TMS–Baru, prioritas pemeriksaan, penyebab TMS, TPS, dan disabilitas.</li>
          <li><strong>Uji Petik &amp; Skrining:</strong> Alokasi sampel berstrata, skrining 0 kematian, kepadatan TPS (300/500), dan catatan tindak lanjut.</li>
          <li><strong>Perbandingan &amp; Arsip Final:</strong> Regresi tren antartriwulan, matriks kuadran kerawanan, arsip final berversi, dan cadangan ZIP.</li>
          <li><strong>Laporan Resmi:</strong> Pratinjau 3 desain (Editorial, Resmi Lembaga, Paparan Visual), Lembar Pleno 1 halaman, Word (.docx), dan Excel.</li>
        </ul>
      </div>

      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
        <button type="button" className="btn btn-primary" onClick={onClose}>
          Tutup
        </button>
      </div>
    </TopLayerDialog>
  );
}
