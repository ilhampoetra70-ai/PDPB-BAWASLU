@echo off
title Aplikasi Rekapitulasi PDPB Bawaslu Tojo Una-Una
cd /d "%~dp0"
echo Membuka Aplikasi Rekapitulasi PDPB Bawaslu...
start "" pythonw.exe Aplikasi_Rekap_PDPB_Bawaslu.py
if errorlevel 1 (
    python.exe Aplikasi_Rekap_PDPB_Bawaslu.py
    pause
)
exit
