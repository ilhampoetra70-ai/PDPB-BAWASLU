@echo off
setlocal enabledelayedexpansion
title Aplikasi Rekapitulasi PDPB Bawaslu Tojo Una-Una (PySide6 Modern Edition)
cd /d "%~dp0"

echo ======================================================================
echo    BAWASLU KABUPATEN TOJO UNA-UNA - PENGAWASAN DATA PEMILIH (PDPB)
echo            Sistem Rekapitulasi, Analisis ^& Laporan Eksekutif
echo                    (Modern PySide6 Edition)
echo ======================================================================
echo.

:: 1. Deteksi ketersediaan Python
python --version >nul 2>&1
if !errorlevel! neq 0 (
    py --version >nul 2>&1
    if !errorlevel! neq 0 (
        echo [ERROR] Python tidak ditemukan di komputer ini!
        echo.
        echo Silakan unduh dan pasang Python dari: https://www.python.org/downloads/
        echo PENTING: Saat instalasi, pastikan mencentang "[x] Add python.exe to PATH"
        echo.
        pause
        exit /b 1
    ) else (
        set "PY_CMD=py"
    )
) else (
    set "PY_CMD=python"
)

:: 2. Periksa kelengkapan dependensi pustaka (termasuk PySide6)
echo [1/2] Memeriksa kelengkapan pustaka dependensi (PySide6, OpenPyXL, Docx, Matplotlib, Pillow, QtAwesome)...
%PY_CMD% -c "import openpyxl,bs4,matplotlib,docx,PySide6.QtPdf,PySide6.QtPdfWidgets,PIL,qtawesome,lxml" >nul 2>&1

if !errorlevel! equ 0 (
    echo [OK] Seluruh dependensi modern siap dan terpasang.
) else (
    echo.
    echo [INFO] Satu atau lebih dependensi belum terpasang.
    echo [INFO] Mengunduh dan memasang dependensi via pip...
    echo ----------------------------------------------------------------------
    if exist requirements.txt (
        %PY_CMD% -m pip install -r requirements.txt
    ) else (
        %PY_CMD% -m pip install openpyxl beautifulsoup4 matplotlib python-docx PySide6 qtawesome Pillow lxml
    )
    if !errorlevel! neq 0 (
        echo.
        echo [GAGAL] Terjadi kesalahan saat mengunduh dependensi!
        echo Pastikan komputer terhubung ke internet dan coba jalankan kembali.
        echo.
        pause
        exit /b 1
    )
    echo ----------------------------------------------------------------------
    echo [OK] Seluruh dependensi berhasil diunduh dan dipasang!
)

:: Mesin cetak mandiri dan font laporan disiapkan sekali.
%PY_CMD% packaging\siapkan_weasyprint.py
if errorlevel 1 (
    echo [GAGAL] Mesin cetak belum dapat disiapkan. Periksa koneksi saat penyiapan pertama.
    pause
    exit /b 1
)

:: 3. Jalankan aplikasi PySide6
echo.
echo [2/2] Membuka Aplikasi Rekapitulasi PDPB Bawaslu (PySide6 Modern UI)...
start "" %PY_CMD%w Aplikasi_PDPB_PySide6.py 2>nul
if %errorlevel% neq 0 (
    %PY_CMD% Aplikasi_PDPB_PySide6.py
)

timeout /t 2 >nul
exit /b 0
