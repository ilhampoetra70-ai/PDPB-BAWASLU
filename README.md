# 🏛️ Aplikasi Rekapitulasi & Analisis Eksekutif PDPB Bawaslu

**Sistem Konversi Data Sidalih KPU ke Form A.DPB3, Dashboard Visual Analitik, dan Generator Laporan Eksekutif Pengawasan Pemutakhiran Data Pemilih Berkelanjutan (PDPB)**

*Dikembangkan untuk: Badan Pengawas Pemilihan Umum (Bawaslu) Kabupaten Tojo Una-Una*  
*Divisi Pencegahan, Partisipasi Masyarakat, dan Hubungan Masyarakat*

---

## 📌 Deskripsi Singkat

Aplikasi tersedia dalam dua antarmuka desktop Python: versi lama berbasis Tkinter dan versi modern berbasis PySide6. Keduanya mengonversi berkas rekapitulasi Sidalih KPU (`.mhtml` / `.html`) ke format pengawasan **Form A.DPB3**, menyajikan analisis data dan rekonsiliasi, serta mendukung ekspor laporan.

---

## 🚀 Fitur Unggulan

### 1. 🔄 Parser Data Sidalih Otomatis
- Mampu mengekstrak data langsung dari berkas web archive Sidalih KPU (`.mhtml` / `.html`) tanpa perlu konversi manual.
- Mengidentifikasi otomatis tabel Pemilih Aktif, Pemilih Baru, Perbaikan Elemen Data, Pemilih TMS (8 kategori), serta Pemilih Disabilitas (6 ragam).
- Deteksi otomatis tahapan dan periode data (Triwulan I, II, III, IV).

### 2. 📊 Tabulasi Lengkap Sesuai Format Form A
- **Tab 1: Dashboard Visual Analitik** — Kartu metrik KPI modern, filter pemilih wilayah (Slicer per kecamatan), serta 5 sudut pandang grafik visualisasi interaktif (termasuk Peringkat Volatilitas & Dinamika Wilayah).
- **Tab 2: Form A.DPB3 (Rekapitulasi)** — Rekonsiliasi matematis: `Jumlah Pemilih Awal - TMS + Baru = Pemilih Seharusnya` berbanding data Sidalih KPU beserta indikator status kesesuaian.
- **Tab 3: Rincian Pemilih TMS** — Distribusi lengkap 8 kategori TMS (Meninggal, Ganda, Di Bawah Umur, Pindah Domisili, Tidak Dikenal, TNI, Polri, Hak Pilih Dicabut).
- **Tab 4: Pemilih Baru & Ubah Data** — Rincian pemilih baru menurut jenis kelamin dan pemilih yang melakukan perbaikan elemen data kependudukan.
- **Tab 5: Pemilih Disabilitas** — Sebaran 6 ragam disabilitas (Fisik, Intelektual, Mental, Sensorik Wicara, Sensorik Rungu, Sensorik Netra).
- **Tab 6: Rekapitulasi Pemilih Aktif** — Sebaran jumlah TPS, pemilih laki-laki, dan pemilih perempuan di seluruh 12 kecamatan.

### 3. 🏛️ Laporan Analisis Eksekutif & Ekspor PDF / Word
- **Generator Narasi Analisis Otomatis**: Menyusun narasi evaluatif berbobot institusional, objektif, dan komprehensif tanpa diksi berlebihan.
- **Ekspor Dokumen PDF Formal**: Menggunakan ReportLab dengan tata letak penasehat eksekutif (*grid* rapi, palet warna *Deep Navy*, kotak *callout*, kartu KPI 4 kolom, tabel bervektor, serta penomoran dinamis *"Halaman X dari Y"*).
- **Diagram Ilustrasi Inline**: Menyertakan 5 diagram beresolusi tinggi (250 DPI) yang memperkuat narasi:
  1. Dinamika Mutasi (Baru vs TMS) & Donut Chart Alasan TMS.
  2. Distribusi 6 Ragam Disabilitas & Wilayah Konsentrasi Tertinggi.
  3. Kepadatan Rata-rata TPS per Kecamatan vs Ambang Batas Regulasi 500 Pemilih/TPS.
  4. Kurva Deret Waktu Historis & Model Regresi Linier Prediktif (OLS).
  5. Pemeringkatan Laju Volatilitas Mutasi Kotor (% Churn) & Matriks 4-Kuadran Tipologi Kerawanan Wilayah.
- **Ekspor Microsoft Word (`.docx`) Asli**: Menggunakan `python-docx` sehingga pengguna memperoleh dokumen Word asli dengan tabel terformat dan gambar inline yang siap diedit.

### 4. 📈 Repositori Multi-Periode & Analisis Prediktif
- **Manajemen Timeline**: Menampung berkas dari berbagai triwulan secara kronologis untuk memantau pergerakan data dari periode ke periode.
- **Model Prediktif OLS (Ordinary Least Squares)**: Estimasi pergerakan pemilih masa depan ($T+1$ dan $T+2$) dengan 3 skenario proyeksi (*Moderat*, *Konservatif*, dan *Agresif*) beserta pita batas kepercayaan.
- **Audit Anomali Statistik Kematian**: Membandingkan angka pencoretan TMS meninggal terhadap rerata Angka Kematian Kasar (CDR) BPS untuk mendeteksi potensi pemilih meninggal yang belum terlapor.
- **Peringatan Dini Beban TPS**: Mengidentifikasi kecamatan dengan beban TPS padat mendekati/melebihi kapasitas batas regulasi 500 pemilih.

### 5. ✏️ Modul Koreksi Data Pasca-Pleno & Persistensi Snapshot (.pdpb)
- **Koreksi Data Mandiri Pasca-Pleno**: Memfasilitasi penyesuaian angka pemilih per kecamatan ketika KPU menindaklanjuti Saran Perbaikan Bawaslu atau mengubah data pada Rapat Pleno Rekapitulasi setelah portal Sidalih resmi ditutup di akhir bulan.
- **Simulasi Rekonsiliasi Real-Time**: Antarmuka dialog interaktif dilengkapi perhitungan otomatis kesesuaian Form A secara langsung saat angka diketik, lengkap dengan indikator badge keselarasan (*Klop* vs *Selisih*).
- **Format Berkas Snapshot Mandiri (`.pdpb`)**: Memungkinkan data hasil koreksi disimpan ke dalam berkas snapshot portable berformat `.pdpb` (atau `.json`). Berkas ini dapat dibuka kapan saja tanpa memerlukan file Sidalih awal atau akses internet portal Sidalih.
- **Audit Trail & Rollback**: Setiap perubahan tersimpan dalam jejak riwayat koreksi (*audit log*) beserta catatan Berita Acara, serta fitur pengembalian ke data mentah Sidalih (*Reset to Raw*) kapan saja.
- **Integrasi Komparasi Sebelum vs Sesudah**: Berkas snapshot revisi dapat langsung didaftarkan ke Repositori Timeline Multi-Periode sehingga pengguna dapat membandingkan data *"Sebelum Koreksi"* vs *"Sesudah Pleno KPU"* di Tab 8.

### 6. ⚡ Pemeringkatan Volatilitas, Instrumen Pengawasan, & Verdict Wilayah
- **Instrumen 1: Gross Volatility / Churn Rate**: Mengukur laju perputaran pemilih kotor:
  $$\text{Churn Rate (\%)} = \frac{\text{Pemilih Baru} + \text{Pemilih TMS}}{\text{Pemilih Aktif}} \times 100\%$$
  Mencegah tersamarkannya dinamika lapangan oleh pertumbuhan bersih (*net growth*), di mana wilayah dengan mutasi masuk dan keluar yang sama-sama besar tetap terdeteksi sebagai zona dinamis.
- **Instrumen 2: Indeks Aktivitas Pemutakhiran**: Mengukur intensitas beban kerja pemutakhiran total ($\text{Baru} + \text{TMS} + \text{Ubah Data}$) per kecamatan.
- **Instrumen 3: Matriks Tipologi 4-Kuadran Kerawanan Wilayah**:
  1. **Kuadran 1 (Ekspansif Dinamis)**: Volatilitas tinggi & pertumbuhan positif $\rightarrow$ *VERDICT: Prioritas uji petik door-to-door pemilih baru & pencegahan potensi data ganda / pemilih di bawah umur*.
  2. **Kuadran 2 (Pembersihan Agresif)**: Volatilitas tinggi & pertumbuhan negatif $\rightarrow$ *VERDICT: Audit bukti autentik surat kematian/pindah untuk mencegah pencoretan hak pilih tidak sah*.
  3. **Kuadran 3 (Erosi Pasif)**: Volatilitas rendah & pertumbuhan negatif $\rightarrow$ *VERDICT: Pemantauan depopulasi dan penelusuran data kematian yang belum terlaporkan*.
  4. **Kuadran 4 (Konsolidasi Stabil)**: Volatilitas rendah & pertumbuhan positif $\rightarrow$ *VERDICT: Dinamika wilayah stabil terkendali dengan tingkat kerawanan sengketa minim*.
- **Panel Interaktif Dashboard & Modal Panduan**:
  - **Tab 1 (Dashboard View 5)**: Dilengkapi panel khusus *Instrumen Pengukuran & Verdict Pengawasan* yang adaptif menampilkan putusan kabupaten maupun putusan audit spesifik tiap kecamatan saat slicer dipilih.
  - **Tombol Panduan & Dasar Hukum**: Menampilkan modal pop-up resmi berisi landasan hukum (UU No. 7/2017 jo. UU 7/2023, PKPU No. 1/2025, Perbawaslu No. 1/2025) serta filosofi instrumen.
  - **Integrasi Penuh Dokumen Eksekutif**: Bagian 4 Laporan PDF (ReportLab), Word (.docx), dan Teks Tab 6 memuat analisis komprehensif, tabel pemeringkatan 12 kecamatan, diagram visual inline, dan verdict operasional Bawaslu.

---

## 🛠️ Prasyarat & Instalasi

### 1. Kebutuhan Sistem
- Python 3.10 atau versi yang lebih baru.
- Sistem Operasi: Windows 10/11 (mendukung resolusi DPI tinggi).

### 2. Instalasi Dependensi
Jalankan perintah berikut di Terminal atau Command Prompt:
```bash
pip install -r requirements.txt
```

Atau instal paket secara manual:
```bash
pip install openpyxl beautifulsoup4 matplotlib reportlab python-docx
```

---

## 💻 Cara Menjalankan

### Cara 1: Menggunakan File Batch (Otomatis & Sangat Direkomendasikan)
Cukup klik dua kali berkas:
```text
Jalankan_Aplikasi_PDPB.bat
```
> **Catatan Portabilitas Komputer Baru**: Skrip `.bat` ini telah dilengkapi fitur *auto-bootstrap*. Apabila repositori ini diunduh di komputer lain yang belum memiliki pustaka dependensi, skrip akan secara otomatis mendeteksi, mengunduh, dan memasang seluruh paket yang diperlukan (`pip install -r requirements.txt`) sebelum membuka aplikasi secara mulus.

### Cara 2: Melalui Terminal / Command Prompt
```bash
python Aplikasi_Rekap_PDPB_Bawaslu.py
```

### Menjalankan versi PySide6
Klik dua kali `Jalankan_Aplikasi_Modern_PySide6.bat`, atau jalankan:
```bash
python Aplikasi_PDPB_PySide6.py
```

---

## 📁 Struktur Berkas

```text
├── Aplikasi_PDPB_PySide6.py         # Antarmuka utama aplikasi desktop modern
├── Aplikasi_Rekap_PDPB_Bawaslu.py   # Mesin parser, analisis, dan ekspor bersama
├── Jalankan_Aplikasi_PDPB.bat       # Peluncur versi lama Tkinter
├── Jalankan_Aplikasi_Modern_PySide6.bat # Bootstrap dependensi dan peluncur PySide6
├── requirements.txt                 # Daftar pustaka dependensi Python
├── .gitignore                       # Konfigurasi pengabaian berkas data/sementara
└── README.md                        # Dokumentasi teknis dan panduan penggunaan
```

---

## 🔒 Privasi Data & Integritas Pengawasan
Berkas data pemilih asli dari Sidalih (`.mhtml`), berkas spreadsheet rekapitulasi (`.xlsx`), serta dokumen ekspor hasil laporan secara otomatis diabaikan oleh `.gitignore` untuk menjaga kerahasiaan data kependudukan sesuai prinsip perlindungan data pribadi dan integritas kelembagaan.

---

**Badan Pengawas Pemilihan Umum (Bawaslu) Kabupaten Tojo Una-Una**  
*Bersama Rakyat Awasi Pemilu, Bersama Bawaslu Tegakkan Keadilan Pemilu.*
