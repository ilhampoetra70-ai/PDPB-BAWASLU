# Rekap PDPB Bawaslu Kabupaten Tojo Una-Una

Aplikasi desktop untuk membaca rekap Sidalih, mencocokkan jumlah pemilih, memeriksa perubahan antartriwulan, menyimpan arsip final, dan membuat laporan.

## Susunan folder

- Berkas Python dan peluncur di folder utama menjalankan aplikasi. `Aplikasi_Rekap_PDPB_Bawaslu.py` juga menyediakan pembacaan data dan ekspor untuk aplikasi modern.
- `fonts` dan `report_assets` menyimpan tampilan serta bahan laporan; `tests` menyimpan pengujian.
- `packaging` dan `Build_Portable.bat` digunakan untuk membuat portable. `build/vendor` memuat mesin PDF untuk program Python; `build/portable-env` memuat lingkungan pengemasan.
- `dist` berisi paket portable WeasyPrint terbaru beserta ZIP dan SHA-256.
- `dokumen` berisi referensi Word, rekap dan formulir, sampel uji petik, salinan data manual, serta rancangan laporan.
- `audit` berisi bukti rilis terbaru dan catatan penataan folder. `SAMPAH` menampung hasil uji, build lama, ekspor lama, dan isi folder sampah sebelumnya. Lokasi semula dan lokasi sekarang dicatat di `SAMPAH/DAFTAR_PEMINDAHAN.md`.

Berkas `SIDALIH PASCA PEMUTAKHIRAN.mhtml` tetap berada di folder utama karena digunakan oleh arsip periode yang aktif. Data periode program Python tersimpan di `%LOCALAPPDATA%/PDPB_Bawaslu_PySide6`; data portable tersimpan di `dist/PDPB_Bawaslu_Portable_WeasyPrint_2026-11-07/data`.

## Menjalankan aplikasi

**Paket portable Windows 64-bit:** ekstrak seluruh ZIP, lalu jalankan `PDPB_Bawaslu.exe`. Python dan pemasangan pustaka tidak diperlukan. Folder `data` menyimpan arsip periode, salinan sumber impor, dan pengaturan. Untuk pindah komputer, tutup aplikasi dan salin seluruh folder. Paket awal membawa salinan arsip yang tersedia saat build; arsip pada aplikasi Python asal tidak dipindahkan atau dihapus.

Paket `PDPB_Bawaslu_Portable_WeasyPrint_2026-11-07` memakai WeasyPrint 70 untuk membuat PDF dan QtPdf untuk pratinjau. Mesin cetak sudah disertakan, bekerja tanpa internet, dan membawa kamus Indonesia serta Inggris. Paket bahasa Qt lainnya dan WebEngine tidak disertakan. Ketiga desain memakai font lokal dan grafik vektor dengan kolom angka terpisah.

Hasil pengemasan 7 November 2026: ZIP sekitar 130,1 MB dan folder sekitar 294,7 MB, turun 51,3% dari ZIP sebelumnya. Folder di dalam ZIP bernama `PDPB_Bawaslu` agar alamat berkas lebih pendek saat diekstrak. Uji pada Windows ini memakai aplikasi hasil bundel dengan Python dikeluarkan dari PATH, lalu diulang setelah folder dipindahkan. Tiga desain PDF, Excel, Word, arsip final, serta pengaturan berhasil diperiksa. Rincian ukuran dan SHA-256 berada di `audit/weasyprint_portable_2026-11-07/rilis_terverifikasi.json`.

Untuk membangun ulang, jalankan `Build_Portable.bat`. Penyiapan pertama mengambil runtime resmi dan pemberitahuan lisensinya, memeriksa pengenal berkas, serta membuat font laporan. Hasil build diuji sebelum dan sesudah folder dipindahkan, lalu dibuat ZIP, manifest, dan checksum. Paket lama dan data asal tetap tersedia. Pada program Python sumber, `Jalankan_Aplikasi_Modern_PySide6.bat` juga menyiapkan komponen cetak sebelum membuka aplikasi.

Setiap berkas baru yang diimpor dalam mode portable disalin ke `data/sources`. Rujukan berkas di dalam pustaka disimpan relatif, sehingga tetap ditemukan setelah folder dipindahkan. Cadangkan melalui **Data & Periode → Cadangkan seluruh periode**. Pertahankan folder `data` saat memperbarui program. Rincian kendala saat membuka paket berada di `data/logs/aplikasi.log`.

**Menjalankan kode Python:**

Klik dua kali **Jalankan_Aplikasi_Modern_PySide6.bat**. Peluncur memeriksa Python dan komponen yang diperlukan. Pemasangan awal memerlukan internet; pengolahan data dan pembuatan laporan berjalan di komputer ini.

Untuk menjalankan dari terminal:

```powershell
python Aplikasi_PDPB_PySide6.py
```

Pasang dependensi melalui `python -m pip install -r requirements.txt` bila diperlukan. Versi lama tetap tersedia melalui `Jalankan_Aplikasi_PDPB.bat`.

## Lima menu utama

| Menu | Kegunaan |
|---|---|
| Ringkasan | Angka penting, penambahan dan pencoretan, alasan TMS, serta tren jika riwayat tersedia. |
| Data & Periode | Impor, pemilihan sumber, data awal, finalisasi, riwayat versi, cadangan, serta empat tabel rincian. |
| Pemeriksaan | Kelengkapan, selisih, urutan wilayah pemeriksaan, alasan TMS, perubahan antartriwulan, layanan, dan ketepatan perkiraan tersimpan. |
| Perbandingan | Rentang antartriwulan, perubahan jumlah, perkiraan, dan tingkat perubahan tiap kecamatan. |
| Laporan | Pratinjau PDF, tiga pilihan desain, simpan PDF, Word, dan salin teks. |

Kartu angka lengkap berada di Ringkasan. Halaman lain memakai ruang untuk pekerjaan masing-masing. Gunakan **A+ / A−** di kiri bawah untuk menyesuaikan teks; pilihan teks, tema, dan desain PDF disimpan. Jendela mengikuti ruang layar yang tersedia.

## Dari impor sampai final

1. Pilih **Buka data** atau **Data & Periode → Tambah berkas**. Berkas Sidalih yang didukung: `.mhtml`, `.html`, dan `.htm`; salinan data: `.pdpb` atau `.json`.
2. Periksa tahun, triwulan, dan nama revisi. Bila nama berkas berbeda dengan keterangan di dalam Sidalih, tetapkan periode yang benar.
3. Pilih untuk menampilkan data yang diimpor, atau pilih berkas pada tabel lalu tekan **Gunakan berkas dipilih**. Memilih baris tabel saja tidak mengganti periode yang sedang ditampilkan.
4. Periksa **Atur pemilih awal**. Angka awal triwulan baru diambil dari final triwulan sebelumnya jika belum pernah disimpan. Jika hanya ada draf sebelumnya, asal acuan diberi keterangan draf. Angka awal yang pernah disimpan tidak diganti diam-diam.
5. Buka **Pemeriksaan**. Klik nama kecamatan bergaris bawah untuk melihat angka awal, penambahan, pencoretan, hasil hitung, selisih, alasan TMS, TPS, disabilitas, dan langkah pemeriksaan.
6. Setelah selesai memeriksa, kembali ke **Data & Periode → Periode dan arsip**, lalu pilih **Tetapkan final**. Nama triwulan sasaran tercantum pada tombol dan ringkasan penetapan.

Empat tabel rincian berada di tab Rekap pemilih, Tidak memenuhi syarat, Baru dan perbaikan, serta Disabilitas. Nomor dan nama kecamatan tetap terlihat ketika kolom angka digeser ke kanan. Tabel sumber tidak dapat diedit; gunakan pemilihan sumber revisi yang benar bila rincian berubah.

Berkas draf yang dipindah atau berubah dapat diperiksa melalui **Kelola berkas → Tautkan atau tinjau sumber**. Salinan data aktif dapat disimpan melalui **Kelola berkas → Simpan salinan data**. Salinan mandiri dapat ditetapkan final setelah tahun dan triwulannya dikonfirmasi.

### Arsip final dan triwulan berikutnya

Final menyimpan angka awal dan akhir, rincian seluruh kecamatan, hasil analisis, sumber acuan, catatan, waktu WITA, dan nomor versi. Final tetap dapat dibuka, dibandingkan, serta diekspor ketika berkas asal tidak tersedia.

Setelah TW III final, impor TW IV. Final TW III menjadi usulan angka awal TW IV. Peralihan TW IV ke TW I tahun berikutnya juga didukung. Jika angka awal sudah pernah diisi atau final sebelumnya diterbitkan ulang, periksa **Atur pemilih awal → Gunakan Final Triwulan Sebelumnya** sebelum menerapkannya.

Untuk memperbaiki final, aktifkan periodenya lalu pilih **Buka perbaikan** dan isi alasan. Setelah sumber dan angka diperiksa, tetapkan final baru. **Riwayat final** mempertahankan versi sebelumnya. Impor tidak menetapkan data final secara otomatis.

## Arti hasil pemeriksaan

**Jumlah cocok** berarti hasil hitung angka awal − TMS + Baru cocok dengan Sidalih pada kecamatan yang dihitung. Pemeriksaan dasar juga memeriksa kelengkapan tabel dan penjumlahan. Status ini tidak membuktikan seluruh dokumen atau keadaan di lapangan sudah benar.

Parser mengenali tabel aktif, TMS, baru/perbaikan, dan disabilitas berdasarkan isinya. Baris hilang, kolom kosong/tidak terbaca, angka tidak valid, kecamatan berulang/tidak dikenal, rincian jenis kelamin, jumlah kategori, dan baris TOTAL sumber diberi keterangan. Baris hilang tidak dianggap nol. Data belum lengkap menghalangi penetapan final; selisih angka yang lengkap tetap dapat dicatat sebagai hasil pengawasan.

| Bagian Pemeriksaan | Hasil |
|---|---|
| Prioritas | Alasan urutan pemeriksaan seluruh kecamatan dan langkah yang disarankan. |
| Penyebab TMS | Alasan terbanyak tiap kecamatan beserta jumlah dan bukti yang perlu diperiksa. |
| Antartriwulan | Akhir sebelumnya + Baru berikutnya − TMS berikutnya, acuan awal, jumlah seluruh rentang, dan perubahan versi final. |
| Perubahan | Lonjakan dibandingkan tiga triwulan sebelumnya serta dua triwulan tanpa pembaruan tercatat. |
| Layanan | TPS masing-masing periode, rata-rata pemilih per TPS, ragam disabilitas, dan perubahan pencatatannya. |
| Perkiraan | Hasil perkiraan yang benar-benar pernah disimpan dibandingkan dengan final periode tujuan. |

Urutan pemeriksaan bukan penetapan pelanggaran. Penambahan + TMS + perbaikan menggambarkan aktivitas pencatatan, bukan jumlah orang unik. Rata-rata kecamatan tidak menunjukkan jumlah pemilih setiap TPS. Rekap agregat tidak membuktikan nama ganda atau keabsahan pencoretan seseorang tanpa bukti pendukung.

Enam tab analisis memiliki pilihan **Grafik | Tabel**, dengan Grafik sebagai tampilan awal. Prioritas memakai urutan pemeriksaan yang sama dengan tabel; panjang batang menunjukkan jumlah penambahan dan pencoretan atau persentasenya terhadap pemilih aktif. Pilih kecamatan atau klik baris grafik Prioritas/Layanan untuk melihat alasan dan rincian. Alasan serta langkah pemeriksaan tetap terlihat ketika grafik digulir.

Penyebab TMS dapat ditampilkan untuk kabupaten atau satu kecamatan, dalam jumlah maupun persentase dari TMS. Antartriwulan memperlihatkan alur hitung sebelum mencocokkan hasil dengan Sidalih. Perubahan memperlihatkan riwayat tanpa menyambungkan periode kosong. Layanan memisahkan rata-rata pemilih per TPS dari jumlah pemilih disabilitas. Perkiraan membandingkan angka tersimpan dengan hasil final dan memberi keterangan bila masih menunggu final. Saran tetap berupa teks.

Satu triwulan sudah dapat dipakai untuk pemeriksaan angka, alasan TMS, layanan, dan **Perbandingan → Perubahan wilayah**. Perbandingan antartriwulan dan perkiraan sementara memerlukan sedikitnya dua triwulan berurutan. Aturan ini sama di Ringkasan, Perbandingan, PDF, dan Word. Perkiraan hanya mengikuti arah data yang tersedia; rentang rendah–tinggi berasal dari aturan aplikasi.

Penanda lonjakan memerlukan empat triwulan berurutan: terbaru dibandingkan nilai tengah tiga sebelumnya, dengan batas terbesar dari 10, 50% nilai tengah, atau tiga kali median simpangan mutlak. Ini aturan penyaringan, bukan bukti pelanggaran.

Perkiraan tersimpan dibuat saat penetapan final dengan sedikitnya dua triwulan final berurutan, memakai maksimal delapan periode. Versi pembentuk dan waktunya ikut disimpan. Koreksi periode lampau ketika final periode berikutnya sudah tersedia tidak membuat perkiraan baru. Ketepatan dihitung dari perkiraan yang pernah disimpan, bukan dari hitungan ulang setelah hasil diketahui.

## Pratinjau dan laporan

Pilih **Laporan**, tentukan konteks pengawasan dan desain PDF. Pratinjau menampilkan halaman PDF sebenarnya. Mengganti desain, konteks, atau data membatalkan pratinjau lama dan membuat pratinjau yang sesuai. Pilih **Perbarui pratinjau** bila proses dibatalkan.

| Desain | Ukuran dan susunan |
|---|---|
| Editorial analitis | A4 tegak; judul tegas, angka besar, penjelasan dekat grafik. |
| Resmi modern | A4 tegak; identitas lembaga, status arsip, tabel, dan catatan pemeriksaan. |
| Ringkasan visual | A4 mendatar; angka, grafik, tabel, dan penjelasan yang berkaitan berdampingan. |

**Simpan PDF** menyalin berkas pratinjau yang sama persis. Ketiga desain mengikuti proposal yang disetujui: ringkasan, wilayah yang didahulukan, alasan pencoretan, pencocokan jumlah, dua tabel perubahan, layanan pemilih, riwayat dan sumber, serta langkah pemeriksaan. Untuk arsip final TW III 2026, ketiganya menghasilkan delapan halaman. Seluruh kecamatan dan enam jenis disabilitas tetap dicantumkan. Temuan khusus, data yang belum lengkap, dan hasil perbandingan antartriwulan dapat menambah halaman sesuai kebutuhan.

Warna memiliki makna yang sama pada semua desain: hijau untuk penambahan, merah untuk pencoretan, ungu untuk perbaikan data, dan kuning untuk wilayah yang diperiksa lebih dahulu. Grafik memakai kolom angka terpisah dari batang; label tetap menyampaikan makna saat dicetak hitam-putih. Tanda — menunjukkan angka yang belum dapat dipastikan, bukan nol. Status final/draf, nama sumber, dan versi arsip mengikuti data periode yang dipilih.

Catatan Bawaslu dan waktu cetak WITA berada di akhir dokumen. Pembatalan, kegagalan tata letak, atau kegagalan penyimpanan mempertahankan berkas tujuan yang sudah ada.

Tab Teks laporan digunakan untuk membaca atau menyalin teks. Word memakai susunan dokumen yang dapat diedit; pilihan tiga desain berlaku untuk PDF. Excel lengkap tersedia pada tab Rekap pemilih.

## Cadangan dan pindah komputer

Pilih **Data & Periode → Cadangkan seluruh periode** untuk membuat ZIP berisi indeks periode, seluruh versi final, acuan awal, riwayat perkiraan, serta sumber draf yang masih tersedia dan cocok dengan catatannya. Sumber berubah atau hilang diberi keterangan; arsip final tetap ikut dicadangkan. Simpan ZIP di lokasi lain sebagai cadangan.

Di komputer tujuan, pilih **Pulihkan cadangan**. Aplikasi memeriksa isi dan pengenal berkas sebelum meminta persetujuan mengganti arsip lokal. Sumber yang dibawa ditempatkan pada folder pemulihan dengan alamat baru. Sumber asli tidak ditimpa. Arsip lokal sebelum pemulihan disimpan otomatis.

Arsip aktif berada di `%LOCALAPPDATA%\PDPB_Bawaslu_PySide6\period_library.json`. Sebelum perubahan indeks, aplikasi menyimpan salinan sebelumnya sebagai `period_library.previous.json`; penyimpanan tanpa perubahan tidak menimpa salinan pemulihan. Jika arsip tidak dapat dibuka saat mulai, aplikasi menawarkan pemulihan ZIP atau salinan otomatis yang tersedia. Versi format lama tetap dapat dibaca; cadangan migrasi versi 1 dibuat sekali.

## Struktur program dan pemeriksaan

- `Aplikasi_PDPB_PySide6.py`: penghubung jendela, grafik, analisis, dan ekspor.
- `workspace_pages.py`, `app_style.py`: susunan halaman, tema, dan tabel dengan kolom kecamatan tetap.
- `analysis_views.py`: pilihan grafik analisis, penjelasan, dan rincian kecamatan.
- `pdpb_summary.py`, `data_analysis.py`: perhitungan rekap dan analisis tanpa antarmuka.
- `period_library.py`, `period_workflow.py`, `period_backup.py`: arsip versi, alur periode, dan cadangan.
- `report_workspace.py`, `report_pdf.py`, `report_content.py`, `report_assets/print_report.css`: pratinjau dan tiga desain PDF; `report_charts.py` menyediakan fungsi angka dan grafik untuk pemeriksaan lain.
- `Aplikasi_Rekap_PDPB_Bawaslu.py`: parser bersama, ekspor Word/Excel, dan antarmuka lama.

Sertakan seluruh modul tersebut, `report_assets`, `fonts`, dan `requirements.txt` ketika memindahkan program. Data pengguna tetap berada di folder arsip lokal atau cadangan ZIP.

Pemeriksaan dengan pustaka sementara:

```powershell
rtk python -X utf8 -m unittest tests.data_analysis_tests tests.finalization_tests tests.pdf_export_tests tests.period_library_tests tests.period_workflow_tests tests.ux_workflow_tests tests.analysis_views_tests -v
```

Seluruh pengujian alur menggunakan salinan atau pustaka sementara. Data Sidalih dan arsip final pengguna tidak dipakai sebagai tempat menyimpan hasil uji.
