# SkyBrief — phase 1

Flight companion for MSFS 2024: plain-English SimBrief briefing, VATSIM ATC along your route,
a live VATSIM map, Hoppie clearance requests, and your plane on the map.

## Install (Windows 10/11, 64-bit)

Download **SkyBrief-Setup-x.y.z.exe** from the latest release and run it. No admin rights or Python needed.
It adds SkyBrief to the Start menu and the system tray, and (if you leave the box ticked) adds the EFB app to MSFS 2024
and starts SkyBrief with the sim. A short setup runs the first time you open it.

Want to look first? Start menu → **SkyBrief demo (sample flight)**.

### Running from source instead

Install Python 3.11+ (tick **Add python.exe to PATH**), unzip the source, then double-click **start.bat**
(or **start-demo.bat** for the sample flight).

## Set up for real flights

Open the **Settings** tab:

- **SimBrief username**: your simbrief.com username. Generate a flight there, then press **Refresh plan**.
- **Hoppie logon code**: free from https://www.hoppie.nl/acars/system/register.html. You only need it for text clearances (PDC/CPDLC).
- Leave the callsign blank to use the one from SimBrief.

Start MSFS, and the top bar shows **Sim connected** once you're in the cockpit.
VATSIM shows **Connected** once vPilot is logged on with the same callsign.

## Inside MSFS (toolbar panel and EFB app)

The installer handles it, or use **Settings → Inside MSFS**. Details and troubleshooting: **msfs/SETUP.md**.

## Using it on another screen

`start.bat --lan` lets a tablet or second PC on your network open `http://<your-PC's-IP>:5180`.
Only use this on your home network.

## What's in each file

| File | What it does |
|---|---|
| app.py | Local server and settings |
| simbrief.py | Fetches and simplifies your OFP |
| wx.py | Turns METARs into plain English |
| vatsim.py | Live VATSIM data: ATC along your route, map layers |
| vatspy.py | Airport positions and center boundaries (downloaded once a week) |
| hoppie.py | PDC by telex, CPDLC logon and replies, inbox polling (every 45–75 s, as Hoppie asks) |
| sim.py | Reads your position from MSFS through SimConnect |
| copilot.py | Flight phase and "what's next" |
| callouts.py | Callouts, Safety Watch and routine actions |
| commands.py | Copilot commands ("gear up", "heading 270") and readbacks |
| voice.py | Copilot voice (Windows voices, own volume) |
| ptt.py | Joystick push-to-talk and offline speech recognition |
| aircraft/profiles.json | Per-aircraft limits (bank, flap and gear speeds) |
| checklists/ | Built-in checklists |
| logbook.py | Automatic logbook, landing grades and replays (saved in data/logbook) |
| checklists.py | Checklist tab: current phase, ticking, editor, library import/share |
| account.py | Optional free account: sign-in, logbook sync, bug reports, auto-update |
| ai.py | AI features using your own Anthropic and OpenAI keys |
| assistant.py | Ask-anything assistant and natural speech commands (your AI keys) |
| atc_listener.py | Hears ATC calls to you, checks your readback, sets the instruments (your AI keys) |
| cloud/ | Website + server (Cloudflare). See cloud/README.md |
| docs/LAUNCH.md | Launch guide: accounts, courtesy notes, releases |
| docs/DISCORD.md | Discord server setup kit |
| runways.py | Runway thresholds (OurAirports) for touchdown-zone and centerline scoring |
| demo.py | Sample flight and fake live data |
| static/ | The screens (edit static/src/app.js; static/app.js is built from it for the sim's browser) |
| paths.py | Where files live: next to the code from source, or %LOCALAPPDATA%\SkyBrief when installed |
| packaging/ | PyInstaller and Inno Setup recipes for SkyBrief.exe and the installer |
| tests/ | Automated tests: `python -m pytest tests` |
| .github/workflows/ | Tests on every push; a `v*` tag builds the installer and publishes a release |
| msfs/ | Toolbar panel and EFB app packages |
| msfs_setup.py | Installs the in-sim parts and auto-start (also from Settings → Inside MSFS) |

## Status

SkyBrief is free. Everything works with no account. For the AI features, add your own Anthropic and OpenAI keys
in Settings → AI features. To publish the website and account features, see cloud/README.md and docs/LAUNCH.md.

## For developers

- Run the tests: `pip install pytest && python -m pytest tests`
- Stress test every system (90 varied runs each, about 15 seconds): `python tools/stress.py`
  Screens (needs `python app.py --demo` running and Playwright): `python tools/stress_ui.py`.
  Website and accounts (needs `wrangler dev` in `cloud`): `python tools/stress_cloud.py`.
- The printable setup guide is `docs/SkyBrief-Setup-Packet.pdf`, built by `docs/packet/build_packet.py`.
- After editing `static/src/app.js`, rebuild the in-sim-safe copy:
  `npx esbuild@0.24 static/src/app.js --target=es2017 --outfile=static/app.js`
- **Toolbar button:** compile it once with the MSFS 2024 SDK (`python msfs_setup.py build-panel`) and commit
  `msfs/skybrief-ingamepanel/InGamePanels/InGamePanel_SkyBriefPanel.spb`, so the installer can include it.
- **Release:** set `VERSION` in `account.py`, update `CHANGELOG.md`, then push a tag:
  `git tag v0.6.0 && git push --tags`. GitHub builds the installer and prints the values for `cloud/wrangler.toml`.
