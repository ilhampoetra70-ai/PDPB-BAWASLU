# Rekap PDPB Bawaslu

Aplikasi desktop ini mengolah data rekapitulasi Sidalih secara **100% offline** untuk Bawaslu Provinsi dan Kabupaten/Kota se-Sulawesi Tengah. Aplikasi mencocokkan angka Pemilih Awal, TMS, dan Pemilih Baru secara otomatis. Selain itu, aplikasi menguji petik wilayah prioritas, menyimpan arsip final berversi, dan menyusun laporan pengawasan PDPB.

## Fungsi Utama

- **Pengambilan Data:** Tombol **Buka Data** menerima berkas lokal (`.mhtml`, `.html`, `.htm`, `.pdpb`), data langsung dari Portal Sidalih, dan input periode manual.
- **Pemeriksaan Data dan Uji Petik:** Mesin analisis melakukan pencocokan angka dan mendeteksi wilayah dengan penduduk minimal 3.000 jiwa yang mencatat 0 kematian. Sistem juga memeriksa kepadatan TPS (di atas 300 atau 500 pemilih), menyusun sampel uji petik berstrata, dan mencatat hal yang perlu diperiksa sesuai Berita Acara.
- **Perbandingan dan Arsip Final:** Sistem membandingkan riwayat antartriwulan, menghitung tingkat perubahan, dan membuat perkiraan garis lurus. Pengguna dapat membuka revisi final berversi dan mencadangkan semua periode ke dalam arsip `.zip`.
- **Laporan dan Pembaruan Aplikasi:** Aplikasi menyediakan pratinjau cetak A4 (`Ringkasan 1 Halaman`, `Lembar Pleno`, atau `Laporan Lengkap`) dan ekspor berkas Word (`.docx`) atau Excel (`.xlsx`). Modul pembaruan menampilkan notifikasi ringan dan memperbarui aplikasi dari `GitHub Releases` dalam satu klik.

## Arsitektur dan Struktur Repositori

Aplikasi menggunakan **Tauri v2** (`Edge WebView2` dan `Rust`) sebagai antarmuka utama dan sidecar `Python` `JSON-RPC` sebagai mesin analisis.

| Berkas atau Folder | Fungsi |
| :--- | :--- |
| `tauri-app/` | Kode antarmuka React, TypeScript (`src/`), dan shell Rust (`src-tauri/`). |
| `pdpb_sidecar.py` | Layanan `JSON-RPC` stdio yang menghubungkan antarmuka Tauri dengan modul analisis Python. |
| `pdpb_core.py`, `pdpb_summary.py`, `data_analysis.py`, `saran_docx.py` | Parser Sidalih, modul pencocokan rekapitulasi, skrining pengawasan, dan generator laporan Word atau Excel. |
| `period_library.py`, `period_backup.py`, `app_profile.py`, `app_paths.py`, `app_language.py` | Pengelola arsip periode, cadangan `.zip`, profil 14 wilayah Sulawesi Tengah, jalur direktori, dan kamus bahasa lugas. |
| `report_content.py`, `report_assets/` | Generator laporan HTML/CSS cetak A4 berstandar `ASD-STE100` beserta aset gambarnya. |
| `app_version.py`, `app_updater.py` | Pengelola versi SemVer dan pembaru aplikasi dari `GitHub Releases` atau paket `.zip` offline. |
| `PDPB_Sidecar.spec`, `packaging/` | Konfigurasi `PyInstaller` dan skrip pengemasan rilis Tauri Portable (`rilis_tauri_portable.py`, `rilis_versi.py`, `version_info.py`, `app.ico`). |
| `Jalankan_Aplikasi_Tauri.bat`, `Rilis_Versi.bat` | Pintasan peluncur aplikasi desktop dan skrip pembuat paket rilis. |
| `tests/` | Kumpulan pengujian unit dan integrasi otomatis Python. |

> **CATATAN:** Kode antarmuka PySide6 lama tetap tersimpan utuh pada Git tag [`v1.2.0`](https://github.com/ilhampoetra70-ai/PDPB-BAWASLU/releases/tag/v1.2.0).

## Prasyarat Sistem

### Pengguna Akhir (Windows Portable)
- Sistem operasi Windows 10 atau Windows 11 64-bit.
- Runtime `Microsoft Edge WebView2` (tersedia secara bawaan pada Windows 11).

### Pengembang (Mode Lokal)
- `Python` 3.11 atau lebih baru.
- `Node.js` 20 atau lebih baru.
- `Rust` dan `Cargo` versi stabil terbaru.

## Prosedur Menjalankan Aplikasi

### 1. Paket Portable Windows (Pengguna Akhir)

1. Unduh berkas `PDPB_Bawaslu_Portable_vX.Y.Z.zip` dari halaman [GitHub Releases](https://github.com/ilhampoetra70-ai/PDPB-BAWASLU/releases).
2. Ekstrak seluruh isi arsip ke folder yang memiliki izin tulis.
3. Klik dua kali `PDPB_Bawaslu.exe` untuk menjalankan aplikasi.

> **PERHATIAN:** Jangan jalankan `PDPB_Bawaslu.exe` langsung dari dalam arsip `.zip` atau dari folder khusus baca.

> **CATATAN:** Aplikasi menyimpan data periode pada subfolder `./data/`. Data tersebut tetap aman saat Anda memperbarui aplikasi lewat menu **Pembaruan Aplikasi**.

### 2. Mode Pengembangan Lokal

1. Buat lingkungan virtual `Python` lalu pasang semua dependensi proyek.
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-build.txt
   ```
2. Masuk ke folder `tauri-app`, pasang dependensi frontend, lalu jalankan mode pengembangan.
   ```powershell
   cd tauri-app
   npm install
   npm run tauri dev
   ```
3. Jika sudah menjalankan `npx tauri build --no-bundle`, jalankan `Jalankan_Aplikasi_Tauri.bat` untuk membuka aplikasi langsung.

## Prosedur Pengujian dan Rilis

1. Jalankan pemeriksa kode `Python` dengan `ruff`.
   ```powershell
   ruff check .
   ```
2. Jalankan seluruh pengujian otomatis `Python`.
   ```powershell
   python -m unittest discover -s tests -p "*_tests.py" -v
   ```
3. Periksa kompilasi antarmuka `TypeScript` dan kode `Rust` di dalam folder `tauri-app`.
   ```powershell
   cd tauri-app
   npm run build
   cargo check --manifest-path src-tauri/Cargo.toml
   ```
4. Buat paket rilis Tauri Portable dan arsip kode sumber dari folder utama repositori.
   ```powershell
   Rilis_Versi.bat current
   ```

## Keamanan dan Privasi Data

- Semua pengolahan data pemilih, analisis wilayah, dan penyusunan laporan berjalan 100% secara offline di komputer pengguna.
- Jendela Portal Sidalih berjalan dalam sesi terisolasi selama 24 jam tanpa menyimpan kata sandi atau kode OTP.
- Modul pembaruan memverifikasi nilai hash `SHA-256` dari paket rilis sebelum memperbarui berkas aplikasi.
