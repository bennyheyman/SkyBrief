@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (set PY=.venv\Scripts\python.exe) else (set PY=py -3)
%PY% msfs_setup.py install
%PY% msfs_setup.py autostart on
pause
