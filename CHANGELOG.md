# Riwayat Perubahan (Changelog)

Semua perubahan penting pada **Rekap PDPB Bawaslu** dicatat pada berkas ini.
Format penomoran versi mengikuti [Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`.

## [Unreleased]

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
