# Rekap PDPB Bawaslu

Aplikasi desktop untuk mengolah rekap data Sidalih, mencocokkan perhitungan Pemilih Awal–TMS–Baru, memantau perubahan antartriwulan, menguji petik wilayah prioritas, menyimpan arsip final berversi, dan menyusun laporan pengawasan PDPB (PDF/Cetak, Word `.docx`, Surat Saran Perbaikan `.docx`, dan Excel `.xlsx`) secara **100% offline** untuk Bawaslu Provinsi dan Kabupaten/Kota se-Sulawesi Tengah.

## Arsitektur & Susunan Repositori

Aplikasi menggunakan arsitektur **Tauri v2 (Edge WebView2 + Rust)** dengan backend analisis **Python stdio JSON-RPC sidecar**:

- `tauri-app/`: antarmuka desktop React + TypeScript (`src/`) dan shell Rust/Tauri (`src-tauri/`).
- `pdpb_sidecar.py`: backend JSON-RPC stdio yang menghubungkan antarmuka Tauri dengan mesin analisis Python.
- `pdpb_core.py`, `pdpb_summary.py`, `data_analysis.py`, `saran_docx.py`: parser Sidalih, perhitungan rekapitulasi, analisis pengawasan (prioritas wilayah, skrining 0 kematian, kepadatan TPS Pemilu 300 / Pilkada 500, uji petik berstrata, kuadran volatilitas), serta generator Word/Excel/Surat Saran.
- `period_library.py`, `period_backup.py`, `app_profile.py`: manajemen arsip periode & versi final, cadangan/pemulihan ZIP, dan preset 14 wilayah Bawaslu se-Sulawesi Tengah.
- `report_content.py` & `report_assets/`: generator HTML/CSS cetak A4 berstandar ASD-STE100 (Editorial tenang, Resmi lembaga, Paparan visual, serta Ringkasan 1 Halaman).
- `app_version.py` & `app_updater.py`: manajemen Semantic Versioning serta modul pembaruan aplikasi 1-klik (GitHub Releases & ZIP offline dengan verifikasi SHA-256).
- `packaging/`: skrip rilis & pengemasan Tauri Portable (`rilis_tauri_portable.py`, `rilis_versi.py`, `version_info.py`, `app.ico`).
- `Jalankan_Aplikasi_Tauri.bat` & `Rilis_Versi.bat`: pintasan peluncur aplikasi desktop dan perintah rilis.
- `tests/`: rangkaian unit test & integrasi otomatis.

> **Catatan Arsip Versi Lama:** Kode antarmuka PySide6 terakhir tetap tersimpan utuh pada Git tag [`v1.2.0`](https://github.com/ilhampoetra70-ai/PDPB-BAWASLU/releases/tag/v1.2.0).

## Cara Menjalankan (Pengembangan & Pengguna)

### 1. Paket Portable Windows (Pengguna Akhir)
Unduh `PDPB_Bawaslu_Portable_vX.Y.Z.zip` dari [GitHub Releases](https://github.com/ilhampoetra70-ai/PDPB-BAWASLU/releases), ekstrak ke folder yang dapat ditulisi, lalu jalankan `PDPB_Bawaslu.exe`. Data periode disimpan otomatis di subfolder `./data/` dan tetap terjaga saat melakukan pembaruan lewat menu **Pembaruan Aplikasi**.

### 2. Mode Pengembangan Lokal
1. Siapkan lingkungan Python dan pasang dependensi:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-build.txt
   ```
2. Pasang dependensi frontend & jalankan aplikasi Tauri:
   ```powershell
   cd tauri-app
   npm install
   npm run tauri dev
   ```
   Atau klik dua kali `Jalankan_Aplikasi_Tauri.bat` setelah build (`npx tauri build --no-bundle`).

## Fitur Utama

- **Ambil Data Fleksibel:** tombol **Buka Data** mendukung unggah berkas lokal (`.mhtml`, `.html`, `.htm`, `.pdpb`), pengambilan langsung dari **Portal Sidalih** (jendela browser terisolasi dengan dukungan multi-tab dan sesi sementara 24 jam tanpa menyimpan kata sandi/OTP), maupun **Input Periode Manual**.
- **Pemeriksaan & Uji Petik:** skrining otomatis ketidaksesuaian angka, desa/kecamatan berpenduduk >= 3.000 dengan 0 kematian, kepadatan TPS (> 300 / > 500), alokasi sampel uji petik berstrata, dan catatan tindak lanjut berreferensi Berita Acara.
- **Perbandingan & Arsip Final:** analisis rentang antartriwulan, proyeksi regresi linier, pembukaan perbaikan final berversi, serta cadangan seluruh periode dalam arsip `.zip`.
- **Laporan Resmi & Pembaruan 1-Klik:** pratinjau cetak A4 langsung (`Ringkasan 1 Halaman`, `Lembar Pleno`, atau `Laporan Lengkap` dengan bagian yang dapat dipilih), ekspor Word/Excel, serta notifikasi pembaruan non-intrusif dari GitHub Releases.

## Pengujian & Rilis

```powershell
# Lint kode Python
ruff check .

# Jalankan seluruh pengujian otomatis Python
python -m unittest discover -s tests -p "*_tests.py" -v

# Bangun paket rilis Tauri Portable & Source ZIP
Rilis_Versi.bat current
```
