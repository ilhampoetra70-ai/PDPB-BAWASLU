@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
    echo Penggunaan:
    echo   Rilis_Versi.bat patch --note "Deskripsi fitur/perbaikan baru"
    echo   Rilis_Versi.bat minor --note "Penambahan fitur baru" --publish
    echo   Rilis_Versi.bat major --note "Perombakan besar"
    echo   Rilis_Versi.bat current --no-build
    echo.
    python packaging\rilis_versi.py --help
    exit /b 1
)
python packaging\rilis_versi.py %*
exit /b %errorlevel%
