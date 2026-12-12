# SkyBrief: product decisions

Everything decided so far, by area. All phases are built: 1 core app · 2 in-sim panel + EFB · 3 copilot · 4 AI plan · 5 logbook · 6 accounts, licensing, website. Still open: your edits to the Global Jet checklist, and checklists for the other four jets.

## Look and layout
- Theme: dark glass cockpit, green and magenta accents, sans-serif labels with monospace numbers.
- Layout: tabs, plus a pinned top bar.
- Top bar on small screens and in the sim: callsign and route, ATIS letters, sim and VATSIM status.
- Density adjusts to screen size. Separate text-size sliders for the PC and for in-sim views.
- Map: switchable dark, satellite or terrain base, with a top-down silhouette of your aircraft type.
- Screens: second PC monitor and inside MSFS. No VR.

## In the sim
- Toolbar panel and EFB app both mirror the full app, and always open on Briefing.
- SkyBrief starts automatically with MSFS (exe.xml).
- Icon: SB letters, green S and magenta B.

## Aircraft
All aircraft, starting with the Citation Sovereign, Global 6000, Praetor 600, Phenom 300 and Citation X.

## Briefing
- Route, SID and STAR, fuel and weights, weather, alternate cruise altitude, ISA deviation. All in plain terms.
- Weather shows the raw report with a decoded version underneath.
- Plan fetched on start, plus a Refresh button.
- Reading the briefing aloud is optional, turned on in Settings.
- Units: picked in Settings (lbs or kg).

## VATSIM and clearance
- Client: vPilot.
- ATC tab: departure, along the route in order, arrival, alternate.
- Live VATSIM map: centers, airport controllers, nearby traffic.
- Clearance by Hoppie PDC or CPDLC, or a voice script built from the plan.
- New-message alerts: chime, copilot reads it aloud, flashing tab.

## Copilot (phase 3)
- Push-to-talk on a joystick or yoke button, chosen by pressing it. Separate from the VATSIM PTT.
- Voice is chosen in Settings. Professional but friendly. Plays through SkyBrief with its own volume slider.
- Commands: set phrases always work; natural speech with the AI plan. The copilot reads every command back.
- Autopilot commands: heading, altitude, speed, VS/FLC, NAV/APPR arm, AP and autothrottle on/off.
- Radio tuning: you say COM1 or COM2, standby or active.
- Acts on its own only for routine items: lights, signs, transponder, and the altimeter at 18,000 ft. Everything else only on command.
- V-speeds are read from the aircraft's FMS.

### Callouts
- Takeoff: 80 knots, V1, rotate, positive rate.
- Climb and descent: 1000 to go, transition altitude/level, 10,000 ft check (speed 250, lights).
- Approach: 2500, 1000, 500, 100 above, minimums, then 50-40-30-20-10.
- Rollout: spoilers deployed, reversers normal.
- Deviations: speed more than 10 kt off target; localizer or glideslope more than 1 dot off.
- Minimums: read from the aircraft (DH/DA), with a typed or spoken override.

### Safety Watch (spoken only)
- Stable approach by 1000 ft in cloud, 500 ft in clear weather.
- Bank angle limit set per aircraft.
- Overspeed (VMO/MMO), low speed/stall margin, flap and gear limit speeds.
- Fuel: burning 500 lbs or more over plan, or on track to land below reserve.
- Config warnings (gear, flaps, speedbrake).

### Checklists
- Silent lists: you tick items yourself.
- Built in and editable. SkyBrief writes the Global 6000 checklist first, from public information.
- Shows only the current phase's list and moves on as you fly. Available on the desktop, toolbar panel and EFB.
- Public checklist library on the website.

### Copilot tab
Flight phase and next action (done). Callout switches, checklists and voice next.

## AI features (pilot's own keys)
- ATC listener acts only on calls to your callsign. Shows the clearance as CRAFT, highlights readback mismatches, and fills in the squawk, altitude and frequency after your readback matches.
- ATC text log shows calls to you only.
- Assistant by typed chat and push-to-talk. Answers about the OFP, explains weather and NOTAMs, finds frequencies and runways, and controls the copilot. Remembers past flights.
- Natural AI voice.
- Each pilot adds their own Anthropic and OpenAI API keys in Settings. Requests go straight from the PC to those companies. Claude handles the assistant and parsing ATC calls; OpenAI handles speech-to-text and the natural voice.
- ATC audio is captured from the headset output (WASAPI loopback), because vPilot shares the headset with the sim. Readbacks are captured from the mic while your vPilot PTT is held.

## Logbook (phase 5)
- Entries run takeoff to landing.
- Records route, aircraft, times, landing rate and score, VATSIM on/off, and ATC you talked to.
- Landing grade A+ to F, based on touchdown rate, touchdown zone and centerline, and stable approach.
- Replay: path on the map, altitude and speed charts, and event markers.
- Saved on the PC and synced to the cloud account.

## Free app, accounts, website (phase 6)
- SkyBrief is completely free on any number of PCs: no licenses, trial, payments or ads.
- Optional free account (email and password, or Google): logbook sync, landing leaderboard (opt-in pilot name), checklist library, account deletion.
- Website: dark like the app. Features, "Free" section, account page, setup guide and FAQ, leaderboard, checklist library, privacy and terms.
- Windows installer (per-user, no admin), tray icon, first-run setup wizard, then a guided tour of each screen (replay with ? Tour or in Settings).
- Settings → Check my setup: SimBrief, MSFS connection and package, VATSIM, Hoppie, voice, push-to-talk, mic, AI keys, file saving, updates; each with a fix.
- Logs in the data folder; crashes in any thread are logged; bug reports attach the redacted end of the log.
- Data lives in %LOCALAPPDATA%\SkyBrief.
- Updates install automatically when the app starts (installer for the installed app, file update for source copies).
- Releases are built by GitHub Actions from a version tag; tests run on every push.
- Support: Discord server (kit in docs/DISCORD.md), email, FAQ, and an in-app bug report button that posts to Discord.
- Launch steps: docs/LAUNCH.md.
