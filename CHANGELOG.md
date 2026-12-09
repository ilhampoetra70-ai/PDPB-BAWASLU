# Riwayat Perubahan (Changelog)

Semua perubahan penting pada **Rekap PDPB Bawaslu** dicatat pada berkas ini.
Format penomoran versi mengikuti [Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`.

## [Unreleased]

## [2.1.0] - 2026-12-09
### Ditambahkan
- Menambahkan pencatatan waktu masuk (`added_at`, zona waktu WITA) pada pustaka periode dan menampilkan kolom **Waktu Masuk** di halaman **Pustaka & Arsip**.

### Diperbarui
- Membersihkan berkas lama Tkinter/PySide6/WeasyPrint dari repositori aktif (tetap tersimpan di tag `v1.2.0`) dan menyelaraskan dokumentasi `README.md` dengan standar ASD-STE100 bahasa Indonesia.

## [2.0.1] - 2026-12-07
### Diperbaiki
- Menghapus pita batang proporsi panjang (`comp-strip`) pada seluruh pratinjau cetak **Ringkasan 1 Halaman** dan **Laporan Lengkap** agar diagram alasan TMS tampil konsisten dengan dasbor.
- Memperbaiki penyaringan bagian laporan pada pratinjau agar mematuhi status centang **Rencana uji petik lapangan (1 hal)** saat pengguna menghapus centangnya.

## [2.0.0] - 2026-12-07
### Ditambahkan
- **Antarmuka Desktop Tauri v2 + Python Analysis Sidecar**: menghadirkan shell desktop modern berbasis Edge WebView2 (`tauri-app/`) yang berkomunikasi secara offline melalui JSON-RPC stdio (`pdpb_sidecar.py`) tanpa memutus kompatibilitas arsip/profil sebelumnya.
- **Ambil Data Langsung Portal Sidalih (WebView Terisolasi + Sesi 24 Jam)**: dialog **Buka Data** di header menyediakan pilihan ambil dari file lokal maupun jendela Portal Sidalih mandiri dengan dukungan penggabungan multi-tab dan sesi sementara 24 jam tanpa menyimpan kata sandi atau kunci OTP.
- **Input Periode Manual & Modul Pembaruan Aplikasi**: formulir input data periode manual (dengan salin-tempel Excel) serta menu **Pembaruan Aplikasi** dengan notifikasi non-intrusif di header/sidebar.
- **Laporan Resmi ASD-STE100 & Surat Saran `.docx`**: desain **Ringkasan 1 Halaman**, pembagi 4 bab, komposisi alasan TMS terurut dengan warna terbedakan, penanda tanggal cetak pada setiap halaman, serta modul ekspor Surat Saran Perbaikan (`saran_docx.py`).

### Diperbaiki
- Memastikan penutupan aplikasi total (*clean exit*) menghentikan jendela sekunder serta proses anak `pdpb_sidecar.py` tanpa proses menggantung di Task Manager.
- Melengkapi metadata penerbit resmi Windows (*Bawaslu Provinsi Sulawesi Tengah*) dan menghapus flag penonaktifan `msSmartScreenProtection` pada browser WebView2.

## [1.2.0] - 2026-12-06
### Ditambahkan
- Menambahkan tombol **Tentang Aplikasi** dan dialog informasi aplikasi berstandar ASD-STE100.
- Mengaktifkan cakupan penuh seluruh 13 file unit test otomatis di GitHub Actions CI dengan fixture sintetik Sidalih (`tests/fixtures.py`, `tests/stage1_accuracy_tests.py`, `tests/stage3_stability_tests.py`, `tests/stage4_5_tests.py`).

### Diperbarui
- Memisahkan mesin inti bebas Tkinter dan ReportLab ke `pdpb_core.py`, menghapus ketergantungan `PySide6.QtCharts` & 3 aset CSS mati, serta merampingkan konfigurasi build portable (`PDPB_Portable.spec` & `requirements-build.txt`).
- Meningkatkan responsivitas UI dan performa startup/I/O melalui cache stylesheet global QSS/ikon/font, debounce `resizeEvent`, `draw_idle()`, penyimpanan catatan wilayah massal (`set_district_notes_bulk`), cache ringkasan berkas Sidalih, dan lazy loading di `RevisionDiffDialog`.

### Diperbaiki
- Memperketat akurasi total agregat per wilayah profil, deteksi *cancellation masking*, konsistensi mode tahapan pada ekspor Word/PDF, serta keamanan validasi URL/token/rollback auto-updater.
- Mengatasi kebocoran `QThread` & figur Matplotlib `pyplot`, sinkronisasi tabel beku/catatan/tema, persistensi atomik `PeriodLibrary`, serta preflight lebar label grafik PDF WeasyPrint.

## [1.1.0] - 2026-12-05
### Ditambahkan
- **Edisi Multi-Wilayah Sulawesi Tengah**: mendukung penuh **Bawaslu Provinsi Sulawesi Tengah** (13 Kabupaten/Kota) dan seluruh **13 Bawaslu Kabupaten/Kota** di Sulawesi Tengah beserta 176 kecamatan melalui preset resmi di `app_profile.py`.
- **Wizard Pengaturan Awal & Pengaturan Lembaga** (`setup_wizard.py`): dialog 3 langkah saat pemasangan baru serta tombol **Pengaturan Lembaga** di sidebar untuk memilih tingkat (Provinsi / Kabupaten-Kota), menyesuaikan identitas/alamat sekretariat, dan pratinjau Kop Surat secara langsung.
- **Kop Surat Otomatis Dinamis**: Surat Saran (`.docx`) memakai tata letak 2 kolom (emblem Bawaslu polos + teks lembaga dinamis; alamat sekretariat disembunyikan bila kosong), sementara PDF, Word eksekutif, Excel Form A.DPB3, dan antarmuka tabel/narasi menyesuaikan profil aktif secara otomatis.
- **Parser Sidalih Berbasis Header & Normalisasi Wilayah**: pemetaan kolom `extract_sidalih_tables()` kini membaca judul kolom terlepas dari urutan tabel, membaca metadata `LOKASI:` multi-baris (mis. `SULAWESI TENGAH`), mengabaikan nilai kosong `[]`, dan menyamakan penulisan nama daerah seperti `TOLI TOLI` / `TOLITOLI` dan `TOJO UNA UNA` / `TOJO UNA-UNA`.
- Menambahkan rangkaian pengujian otomatis `tests/profile_wizard_tests.py`.

## [1.0.3] - 2026-12-05
### Diperbaiki
- Memperbaiki panel **Pengaturan Sumber Pembaruan** agar seluruh input tetap proporsional (`34px`) tanpa tumpang-tindih tombol, sekaligus memperbaiki warna ikon dan kotak centang pada Mode Gelap.
- Membuat lebar bilah navigasi kiri adaptif (`>= 228px`) sehingga label menu panjang dan tombol **Pembaruan** tidak terpotong pada ukuran teks besar (`A+`).
- Mengubah 6 kartu metrik halaman **Perbandingan** menjadi grid `3×2` dan memindahkan lencana tren ke baris nilai agar judul kartu tidak terpotong.
- Menambahkan ikon panah pada `QComboBox`, styling `QSpinBox` & `QCheckBox`, ikon tombol `Detail tren`, perbaikan escape `Catatan && TPS`, penghapusan garis fokus ganda pada sidebar aktif, serta tampilan placeholder rapi pada grafik kosong.

## [1.0.2] - 2026-12-05
### Diperbaiki
- Mengatasi galat `Akses ditolak oleh server (HTTP 403)` saat memeriksa pembaruan pada repositori GitHub publik dengan mengunduh `latest.json` langsung melalui jalur rilis publik tanpa batas kuota API `api.github.com`.

## [1.0.1] - 2026-12-05
### Diperbarui
- Mengganti ikon aplikasi (`.exe`, taskbar Windows, bilah judul jendela, dialog, dan header sidebar) menggunakan emblem resmi Bawaslu beresolusi ganda yang tajam.
- Menambahkan pembangkit ikon otomatis `packaging/buat_ikon.py` beserta aset `report_assets/app_icon.png` dan `report_assets/logo-bawaslu-emblem.png`.

### Diperbaiki
- Memperbaiki penamaan arsip rilis portable agar tidak memotong angka patch versi (`PDPB_Bawaslu_Portable_vX.Y.Z.zip`).

## [1.0.0] - 2026-12-05
### Ditambahkan
- Penomoran versi terstruktur (`Semantic Versioning`) terpusat pada `app_version.py` dan metadata Windows EXE.
- Sistem pembaruan 1-klik (`Pembaruan`) untuk mode **Portable** maupun **Unpacked** dengan dukungan GitHub Releases, manifest URL/folder jaringan, serta berkas ZIP lokal (offline).
- Verifikasi integritas SHA-256, pencadangan otomatis sebelum pembaruan, dan rollback otomatis jika proses penggantian berkas gagal.
- Alur rilis 1-perintah (`Rilis_Versi.bat` / `packaging/rilis_versi.py`) dan alur kerja GitHub Actions opsional untuk rilis otomatis.
- Rilis stabil perdana edisi PySide6 Portable dengan mesin cetak mandiri WeasyPrint, analisis pengawasan, serta modul Uji Petik & Skrining.
