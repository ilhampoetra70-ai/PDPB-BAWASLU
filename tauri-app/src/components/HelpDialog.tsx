import type { AppState } from '../types';
import { TopLayerDialog } from './TopLayerDialog';

interface HelpDialogProps {
  open: boolean;
  state: AppState | null;
  onClose: () => void;
}

export function HelpDialog({ open, state, onClose }: HelpDialogProps) {
  return (
    <TopLayerDialog
      open={open}
      onClose={onClose}
      titleId="dlgHelpTitle"
      title="Panduan Singkat Penggunaan"
      subtitle={`Rekap PDPB Bawaslu v${state?.version || '1.2.0'}`}
    >
      <ol style={{ margin: 0, paddingLeft: 20, fontSize: '0.84rem', lineHeight: 1.65, color: 'var(--ink-soft)' }}>
        <li><strong style={{ color: 'var(--ink)' }}>Buka Data Sidalih:</strong> Tekan <strong>Buka Data</strong> di kanan atas atau menu <strong>Pustaka &amp; Arsip</strong> untuk mengimpor berkas <code>.mhtml</code>, <code>.html</code>, atau salinan <code>.pdpb</code>.</li>
        <li><strong style={{ color: 'var(--ink)' }}>Periksa Data Rincian:</strong> Di menu <strong>Data Rincian</strong>, telusuri 6 tab lengkap (Rekap Pemilih, TMS, Baru &amp; Perbaikan, Disabilitas, Proporsi Gender, Pertumbuhan) dalam mode <strong>Grafik</strong> maupun <strong>Tabel</strong>.</li>
        <li><strong style={{ color: 'var(--ink)' }}>Atur Pemilih Awal &amp; Finalisasi:</strong> Di <strong>Pustaka &amp; Arsip</strong>, verifikasi angka awal (C3), gunakan final triwulan sebelumnya bila tersedia, bandingkan antar-revisi (Diff), lalu tetapkan <strong>Final</strong>.</li>
        <li><strong style={{ color: 'var(--ink)' }}>Pemeriksaan &amp; Uji Petik:</strong> Tinjau kesiapan pleno, skrining 0 kematian, beban TPS (acuan 300/500), sesuaikan kuota sampel berstrata, dan simpan catatan lapangan.</li>
        <li><strong style={{ color: 'var(--ink)' }}>Perbandingan Antartriwulan:</strong> Bandingkan rentang triwulan, proyeksi tren 3 skenario, dan matriks kuadran kerawanan wilayah.</li>
        <li><strong style={{ color: 'var(--ink)' }}>Cetak &amp; Ekspor Laporan:</strong> Buka menu <strong>Laporan</strong>, pilih desain (termasuk <em>Paparan Visual</em> lanskap &amp; <em>Lembar Pleno 1 halaman</em>), lalu cetak ke PDF atau ekspor ke Word (<code>.docx</code>).</li>
      </ol>

      <div style={{ padding: '10px 12px', borderRadius: 10, background: 'var(--bg-subtle)', fontSize: '0.8rem', color: 'var(--ink-soft)' }}>
        <strong>Tips:</strong> Klik nama kecamatan/kabupaten di grafik atau tabel mana saja untuk membuka dialog rincian cepat. Gunakan <strong>A− / A+</strong> dan tombol tema di kanan atas sesuai kenyamanan layar.
      </div>

      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
        <button type="button" className="btn btn-primary" onClick={onClose}>
          Mengerti
        </button>
      </div>
    </TopLayerDialog>
  );
}
