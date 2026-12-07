@echo off
setlocal
cd /d "%~dp0"

if exist "tauri-app\src-tauri\target\release\rekap-pdpb.exe" (
    start "" "tauri-app\src-tauri\target\release\rekap-pdpb.exe"
    exit /b 0
)

cd /d "%~dp0tauri-app"
if not exist "node_modules" (
    call npm install || exit /b 1
)
call npm run tauri dev
