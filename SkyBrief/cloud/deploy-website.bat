@echo off
setlocal
cd /d "%~dp0"
title SkyBrief website setup
where node >nul 2>&1 || (echo Node.js is not installed yet. Install it from nodejs.org ^(the LTS Windows Installer^), then run this again. & pause & exit /b 1)
echo.
echo Step 1 of 2: connecting this PC to your Cloudflare account.
echo Your browser will open a Cloudflare page. Click Allow, then come back here.
echo.
call npx --yes wrangler whoami 2>nul | find /i "You are logged in" >nul && (echo Already connected to Cloudflare.) || call npx --yes wrangler login
if errorlevel 1 (echo. & echo The Cloudflare login did not finish. Run this again and click Allow in the browser. & pause & exit /b 1)
echo.
echo Step 2 of 2: putting the SkyBrief website online...
call npx --yes wrangler deploy > deploy-log.txt 2>&1
set ERR=%errorlevel%
type deploy-log.txt
echo.
if not "%ERR%"=="0" (echo Something went wrong. Tell Claude: the details are saved in deploy-log.txt. & pause & exit /b 1)
echo Done! Your website address is the https://...workers.dev line above. Claude can read it from deploy-log.txt.
pause
