@echo off
setlocal
cd /d "%~dp0"
if not exist build\portable-env\Scripts\python.exe python -m venv --system-site-packages build\portable-env
if errorlevel 1 exit /b 1
build\portable-env\Scripts\python.exe -c "import PyInstaller, fontTools; assert PyInstaller.__version__=='6.22.3'" >nul 2>&1
if errorlevel 1 (
    build\portable-env\Scripts\python.exe -m pip install -r requirements-build.txt
    if errorlevel 1 exit /b 1
)
build\portable-env\Scripts\python.exe packaging\siapkan_weasyprint.py
if errorlevel 1 exit /b 1
build\portable-env\Scripts\python.exe -m PyInstaller --noconfirm --distpath build\portable-stage-weasy --workpath build\pyinstaller-weasy PDPB_Portable.spec
if errorlevel 1 exit /b 1
build\portable-env\Scripts\python.exe packaging\rilis_portable.py %*
exit /b %errorlevel%
