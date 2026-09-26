@echo off
setlocal enabledelayedexpansion
title Aplikasi Rekapitulasi PDPB Bawaslu Tojo Una-Una
cd /d "%~dp0"

echo ======================================================================
echo    BAWASLU KABUPATEN TOJO UNA-UNA - PENGAWASAN DATA PEMILIH (PDPB)
echo            Sistem Rekapitulasi, Analisis ^& Laporan Eksekutif
echo ======================================================================
echo.

:: 1. Deteksi ketersediaan Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    py --version >nul 2>&1
    if %errorlevel% neq 0 (
        echo [ERROR] Python tidak ditemukan di komputer ini!
        echo.
        echo Silakan unduh dan pasang Python 3.10 atau versi terbaru dari:
        echo https://www.python.org/downloads/
        echo.
        echo PENTING: Saat instalasi Python, pastikan mencentang opsi:
        echo   "[x] Add python.exe to PATH"
        echo.
        pause
        exit /b 1
    ) else (
        set "PY_CMD=py"
    )
) else (
    set "PY_CMD=python"
)

:: 2. Periksa kelengkapan dependensi pustaka
echo [1/2] Memeriksa kelengkapan pustaka dependensi...
%PY_CMD% -c "import openpyxl,bs4,matplotlib,reportlab,docx" >nul 2>&1

if %errorlevel% equ 0 (
    echo [OK] Seluruh dependensi pustaka telah siap dan terpasang.
) else (
    echo.
    echo [INFO] Satu atau lebih dependensi belum terpasang di komputer ini.
    echo [INFO] Mengunduh dan memasang dependensi otomatis via pip...
    echo ----------------------------------------------------------------------
    if exist requirements.txt (
        %PY_CMD% -m pip install -r requirements.txt
    ) else (
        %PY_CMD% -m pip install openpyxl beautifulsoup4 matplotlib reportlab python-docx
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

:: 3. Jalankan aplikasi
echo.
echo [2/2] Membuka Aplikasi Rekapitulasi PDPB Bawaslu...
start "" %PY_CMD%w Aplikasi_Rekap_PDPB_Bawaslu.py 2>nul
if %errorlevel% neq 0 (
    %PY_CMD% Aplikasi_Rekap_PDPB_Bawaslu.py
)

:: Jeda singkat lalu tutup jendela peluncur
timeout /t 2 >nul
exit /b 0
