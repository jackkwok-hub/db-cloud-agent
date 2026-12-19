@echo off
title NTK SchoolTracs Sync Bot
cd /d "%~dp0"

set "PY_EXE="
for %%P in (
    "%~dp0venv\Scripts\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "python"
) do (
    if not defined PY_EXE (
        "%%~P" -c "import playwright" >nul 2>&1 && set "PY_EXE=%%~P"
    )
)
if not defined PY_EXE set "PY_EXE=python"

echo ==================================================
echo   NTK SchoolTracs Sync (%date% %time%)
echo ==================================================
echo   [1] Both (Arrival + Teaching Score ^& Sales)
echo   [2] Arrival Only (KLN Student Base)
echo   [3] Teaching Score ^& Sales Only (Sales Data Base)
echo ==================================================
choice /c 123 /n /m "Select mode [1, 2, or 3]: "

if errorlevel 3 (
    set "SYNC_MODE=sales"
) else if errorlevel 2 (
    set "SYNC_MODE=arrival"
) else (
    set "SYNC_MODE=both"
)

echo.
echo Starting sync in [%SYNC_MODE%] mode...
echo.
"%PY_EXE%" sync_arrival_to_sheet.py --mode %SYNC_MODE%

echo.
echo ==================================================
echo Finished. Press any key to close this window.
pause >nul