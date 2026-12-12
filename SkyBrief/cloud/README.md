# SkyBrief cloud (website + API)

One Cloudflare Worker serves the website (`public/`) and the free API (`src/index.js`), with a D1 database (`schema.sql`).
It handles optional accounts, logbook sync, the leaderboard, the checklist library, bug reports and the update feed.
AI features don't use this server: each pilot uses their own API keys in the app.

## Deploy (first time)

You need Node.js 20+ and a free Cloudflare account.

```
cd cloud
npm install
npx wrangler login
npx wrangler d1 create skybrief          # copy the database_id it prints into wrangler.toml
npm run db:init                          # creates the tables
npx wrangler secret put GOOGLE_CLIENT_ID     # optional: Google sign-in
npx wrangler secret put GOOGLE_CLIENT_SECRET
npx wrangler secret put DISCORD_BUG_WEBHOOK  # optional: bug reports go to a Discord channel
npm run deploy
```

Then set `SITE_URL` in `wrangler.toml`, and in the app's `account.py` set `DEFAULT_CLOUD` to your domain. Add the domain under Workers → your worker → Settings → Domains.

## Google sign-in

In Google Cloud Console → APIs & Services → Credentials, create an **OAuth client ID** (Web application) with redirect URI
`https://YOUR-DOMAIN/auth/google/callback`. Put the ID and secret in the secrets above.

## Releasing an app update

Zip the SkyBrief folder, upload it (for example to a GitHub release), then set `LATEST_VERSION`, `LATEST_URL` and `LATEST_SHA256`
(run `sha256sum SkyBrief.zip`) in `wrangler.toml` and run `npm run deploy`. Apps update themselves the next time they start.

## Run it locally

```
npm run db:init-local
npm run dev        # http://127.0.0.1:8787
```

## What's where

| Path | What |
|---|---|
| `/api/auth/*`, `/auth/google*`, `/api/me*` | Email/password and Google sign-in, public pilot name, account deletion |
| `/api/link/*` | Signing the desktop app in through the website |
| `/api/logbook` | Logbook sync |
| `/api/leaderboard`, `/api/checklists` | Community pages |
| `/api/bugs`, `/api/update` | In-app bug reports and the update feed |

## Discord helper bot (/ask)

Pilots type `/ask How do I set my push-to-talk button?` in your Discord, and the bot answers from SkyBrief's guide
(`src/knowledge.js`, built from the README) using Claude. It runs inside this same Worker, so there's nothing else to host.
It costs a fraction of a cent per question on your Anthropic key, and each person is limited to 10 questions an hour.

1. **Create the bot:** go to discord.com/developers/applications → **New Application** → name it "SkyBrief Helper".
   Upload `docs/brand/skybrief-discord-icon.png` as its icon.
2. On **General Information**, copy the **Application ID** and **Public Key**.
3. On **Bot**, click **Reset Token** and copy the token (you only need it for step 6; don't share it).
4. Give the Worker its secrets (in the `cloud` folder):
   ```
   npx wrangler secret put DISCORD_PUBLIC_KEY
   npx wrangler secret put DISCORD_APP_ID
   npx wrangler secret put ANTHROPIC_API_KEY
   npx wrangler deploy
   ```
5. Back on **General Information**, set **Interactions Endpoint URL** to `https://YOUR-SITE/discord/interactions` and Save.
   Discord checks it straight away; it saves only if the Worker answers correctly.
6. Register the command once: `set DISCORD_APP_ID=...` and `set DISCORD_BOT_TOKEN=...`, then `node scripts/register-discord.mjs`.
7. Invite it: **OAuth2 → URL Generator**, tick `applications.commands`, open the link and pick your server.

Updated the guide? The bot answers from `src/knowledge.js`; regenerate it from the README and deploy again.
