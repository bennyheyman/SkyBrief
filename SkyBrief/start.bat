@echo off
setlocal
cd /d "%~dp0"

rem ---- pick a Python: a well-supported version if you have one, otherwise the newest installed ----
set "PY="
for %%v in (3.13 3.12 3.11) do (
  if not defined PY (
    py -%%v -c "pass" >nul 2>&1 && set "PY=py -%%v"
  )
)
if not defined PY (
  py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PY=py -3"
)
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo SkyBrief needs Python 3.11 or newer.
  echo Get it from python.org ^(Downloads^) and tick "Add python.exe to PATH" when installing.
  pause
  exit /b 1
)

rem ---- (re)create .venv if it's missing or a previous setup didn't finish ----
if exist .venv\Scripts\python.exe if not exist .venv\skybrief-setup.json (
  echo A previous setup didn't finish. Starting it again...
  rmdir /s /q .venv
)
if not exist .venv\Scripts\python.exe (
  echo First run: setting up SkyBrief...
  %PY% -m venv .venv || (echo Couldn't create SkyBrief's Python environment. & pause & exit /b 1)
  .venv\Scripts\python -m pip install --upgrade pip -q
)

.venv\Scripts\python setup_env.py || (pause & exit /b 1)

rem ---- with SkyBrief's own window available, run without this black window ----
.venv\Scripts\python -c "import webview" >nul 2>&1 && (
  start "" .venv\Scripts\pythonw.exe app.py %*
  exit /b 0
)
.venv\Scripts\python app.py %*
pause
