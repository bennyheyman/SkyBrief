@echo off
cd /d "%~dp0"
echo Building the SkyBrief toolbar button with the MSFS 2024 SDK...
.venv\Scripts\python msfs_setup.py build-panel
if errorlevel 1 (pause ^& exit /b 1)
echo.
echo Adding it to MSFS...
.venv\Scripts\python msfs_setup.py install
echo.
echo Done. Restart MSFS 2024 and look for the SkyBrief icon in the toolbar.
pause
