@echo off
cd /d "%~dp0"
if not exist .venv (
  echo First run: setting up SkyBrief...
  py -3 -m venv .venv || (echo Python 3 is not installed. Get it from python.org and tick "Add to PATH". & pause & exit /b 1)
  .venv\Scripts\python -m pip install --upgrade pip >nul
  .venv\Scripts\python -m pip install -r requirements.txt
) else (
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
.venv\Scripts\python app.py %*
pause
