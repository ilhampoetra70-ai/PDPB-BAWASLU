# Riwayat Perubahan (Changelog)

Semua perubahan penting pada **Rekap PDPB Bawaslu** dicatat pada berkas ini.
Format penomoran versi mengikuti [Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`.

## [Unreleased]

## [1.0.0] - 2026-12-05
### Ditambahkan
- Penomoran versi terstruktur (`Semantic Versioning`) terpusat pada `app_version.py` dan metadata Windows EXE.
- Sistem pembaruan 1-klik (`Pembaruan`) untuk mode **Portable** maupun **Unpacked** dengan dukungan GitHub Releases, manifest URL/folder jaringan, serta berkas ZIP lokal (offline).
- Verifikasi integritas SHA-256, pencadangan otomatis sebelum pembaruan, dan rollback otomatis jika proses penggantian berkas gagal.
- Alur rilis 1-perintah (`Rilis_Versi.bat` / `packaging/rilis_versi.py`) dan alur kerja GitHub Actions opsional untuk rilis otomatis.
- Rilis stabil perdana edisi PySide6 Portable dengan mesin cetak mandiri WeasyPrint, analisis pengawasan, serta modul Uji Petik & Skrining.
