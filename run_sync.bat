@echo off
title NTK Arrival Sync Bot (1-Click Web App)
cd /d "C:\Users\jackk\Desktop\db-cloud-agent"
echo ==================================================
echo Starting NTK Arrival Sync (%date% %time%)
echo ==================================================
"C:\Users\jackk\AppData\Local\Programs\Python\Python312\python.exe" sync_arrival_to_sheet.py
echo.
echo ==================================================
echo Finished. Press any key to close this window.
pause >nul