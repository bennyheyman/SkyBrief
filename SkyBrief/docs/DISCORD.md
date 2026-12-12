# SkyBrief Discord: setup kit

About 15 minutes. You create the server and paste these in. In-app bug reports are posted to `#bug-reports` automatically through a webhook. You don't need to host a bot.

## 1. Create the server

Discord → **+** → Create My Own → For a club or community. Name it **SkyBrief**. Use the green-and-magenta SB icon (`msfs/skybrief-ingamepanel/html_ui/Textures/Menu/toolbar/ICON_TOOLBAR_SKYBRIEF.svg`, exported as a 512×512 PNG).

Server Settings → **Enable Community**. This turns on the rules screening, welcome screen and announcement channels.

## 2. Roles (Server Settings → Roles), top to bottom

| Role | Color | Who | Permissions |
|---|---|---|---|
| Founder | Magenta #FF5CE6 | You | Administrator |
| Moderator | Green #3EE07F | Trusted helpers | Manage Messages, Timeout Members, Manage Threads |
| Beta Tester | Cyan #5CD0F0 | Private beta pilots | Sees #beta-testers |
| AI Plan | Amber #FFB347 | Optional, by hand | None (cosmetic) |
| Pilot | Default | Everyone who accepts the rules | Normal chat |

## 3. Channels

**INFO** (everyone can read; only you can post)
- `#welcome`
- `#rules`
- `#announcements` (Announcement channel)
- `#changelog`
- `#faq`

**SUPPORT**
- `#setup-help`: install and first-flight questions
- `#bug-reports`: bug reports from the app arrive here (webhook)
- `#aircraft-requests`: "please support the ___"

**COMMUNITY**
- `#general`
- `#screenshots`
- `#landing-board`: share your A+ landings
- `#checklists`: share library codes
- `#vatsim-events`

**BETA** (only Beta Tester and above)
- `#beta-testers`

## 4. Bug reports into Discord

`#bug-reports` → Edit Channel → Integrations → Webhooks → **New Webhook** → name it *SkyBrief Bug Bot* → **Copy Webhook URL**.
In the `cloud` folder, run `npx wrangler secret put DISCORD_BUG_WEBHOOK` and paste the URL.

## 5. Paste-in posts

### #rules
> **Welcome to SkyBrief.** Keep it friendly and on-topic.
> 1. Be kind. No harassment, hate or spam.
> 2. Help each other. Post setup questions in #setup-help, and bugs in #bug-reports or with the app's **Report a problem** button.
> 3. Don't share license keys or ask for cracks.
> 4. SkyBrief is for flight simulation only. Never use it for real flying.
> 5. Follow Discord's Terms of Service.
> Moderators may remove messages or time people out to keep this place good.

### #welcome
> 👋 **Welcome aboard SkyBrief!**
> SkyBrief is your right-seat copilot for MSFS 2024: plain-English briefings, VATSIM ATC and live map, clearances, callouts, checklists and an automatic logbook. It runs on your second monitor, in the toolbar and on the EFB.
> **Get started:** read #rules, then follow the setup guide on our website. Your first 2 flights are free.
> **Stuck?** Ask in #setup-help. **Found a bug?** Use **Settings → Report a problem** in the app.

### #faq
> **Which aircraft?** Any aircraft for the briefing, ATC, map and logbook. Checklists and limits start with the iniBuilds Global Jet, then the Sovereign, Praetor 600, Phenom 300 and Citation X.
> **What's a trial flight?** It starts when you load an aircraft in MSFS and lasts up to 2 hours. You get 2 per PC.
> **How many PCs?** 2 per license. Move it from your account page.
> **No SB button in the toolbar?** Make sure SkyBrief is running, restart MSFS, and check the toolbar's scroll arrows.
> **A copilot command is read back but nothing moves?** Some add-on jets use their own systems. Tell us which command and aircraft in #aircraft-requests.

## 6. Moderation helpers (Server Settings → AutoMod)

- Turn on **Block Mention Spam** and **Block Suspected Spam Content**.
- Add a keyword rule blocking `crack`, `keygen`, `free license` in public channels.
- Onboarding: make **#rules** a required step that gives the **Pilot** role.

## 7. Link it from the website

Server Settings → Invites → create a never-expiring invite. In `cloud/public/site.js`, set the Discord link's `href` to it, then deploy.
