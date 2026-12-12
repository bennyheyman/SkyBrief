@echo off
setlocal
cd /d "%~dp0"
title SkyBrief Discord bot setup
where node >nul 2>&1 || (echo Node.js is not installed. Install it from nodejs.org first. & pause & exit /b 1)
echo.
echo Paste each value from discord.com/developers (right-click pastes in this window).
echo Your codes stay on this PC: they go straight to your Cloudflare account.
echo.
set /p APPID=Application ID (General Information page): 
set /p PUBKEY=Public Key (General Information page): 
set /p BOTTOKEN=Bot token (Bot page, Reset Token): 
set AKEY=
for /f "usebackq delims=" %%k in (`node scripts\saved-anthropic-key.mjs`) do set AKEY=%%k
if defined AKEY (echo Using the Anthropic key already saved in SkyBrief.) else (set /p AKEY=Anthropic API key: )
echo.
echo Saving the codes in Cloudflare...
echo %PUBKEY%| npx --yes wrangler secret put DISCORD_PUBLIC_KEY
echo %APPID%| npx --yes wrangler secret put DISCORD_APP_ID
echo %AKEY%| npx --yes wrangler secret put ANTHROPIC_API_KEY
echo.
echo Adding the /ask command to Discord...
set DISCORD_APP_ID=%APPID%
set DISCORD_BOT_TOKEN=%BOTTOKEN%
call node scripts\register-discord.mjs
echo.
echo ==== Two last steps in the Discord developer portal ====
echo 1. General Information: set Interactions Endpoint URL to
echo       https://skybrief.bennyeheyman.workers.dev/discord/interactions
echo    and click Save Changes.
echo 2. Invite the bot to your server with this link:
echo       https://discord.com/oauth2/authorize?client_id=%APPID%^&scope=applications.commands
echo.
pause
