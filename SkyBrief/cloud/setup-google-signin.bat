@echo off
setlocal
cd /d "%~dp0"
title SkyBrief Google sign-in setup
where node >nul 2>&1 || (echo Node.js is not installed. Install it from nodejs.org first. & pause & exit /b 1)
echo.
echo First make a Google OAuth client at console.cloud.google.com (see the steps in the chat).
echo Authorized redirect URI must be:
echo    https://skybrief.bennyeheyman.workers.dev/auth/google/callback
echo.
echo Paste each value (right-click pastes in this window). They go straight to your Cloudflare account.
echo.
set /p GID=Client ID (ends in .apps.googleusercontent.com): 
set /p GSECRET=Client secret (starts with GOCSPX-): 
echo.
echo Saving in Cloudflare...
echo %GID%| npx --yes wrangler secret put GOOGLE_CLIENT_ID
echo %GSECRET%| npx --yes wrangler secret put GOOGLE_CLIENT_SECRET
echo.
echo Done. Try "Sign in with Google" again in a minute.
pause
