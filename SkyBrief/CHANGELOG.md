# SkyBrief 0.6.1

Fixes and features from the first real test flights.

**New**
- **Radio playback:** hear any transmission from the last 30 minutes again, including your own readbacks (Clearance tab). Or hold your copilot button and say "say again". No key needed; recordings never leave your PC.
- **The copilot confirms commands:** after a voice command it checks the sim and says "Confirmed", or what the sim shows instead.
- **Gear up at positive rate:** the copilot raises the gear and confirms "Gear is up" (planes with retractable gear; can be turned off).
- **Logbook status and remarks:** mark flights Complete, Diverted or Incomplete and add notes. Landing somewhere other than planned marks it Diverted, and a flight that ends in the air is saved as Incomplete instead of being lost.
- **Live map Refresh button**, and how long each controller has been online (map and ATC list).
- **Cirrus SF50 Vision Jet:** checklist and flap/gear speed limits for the copilot.
- VATSIM ID (CID) setting.

**Fixes**
- **SimBrief "'list' object has no attribute 'get'":** plans with more than one alternate airport now load.
- **VATSIM "not connected" when you were:** SkyBrief now finds you by VATSIM ID, callsign or where your plane is, so a different callsign in vPilot than in SimBrief works. The status also shows without a SimBrief plan.
- **Top-down ATC:** split controllers like LAX_S_DEP are now matched to their airport, so Van Nuys gets "call LA Departure" instead of "no ATC". The Copilot tab now uses top-down coverage too.
- **VATSIM text clearances** in the "FLIGHT ... BEACON ... MAINTAIN ... EXP" format are now read: route, squawk, altitudes and ground frequency.
- **Flight phase:** one odd reading from the sim no longer makes SkyBrief think you've already flown ("taxi to gate" or "landing roll" before takeoff).
- **80 knots callout** now works in single-lever jets and with autothrottle.
- **Radio commands:** "stand by" as two words works, and numbers said in groups ("one twenty-two point eight", "speed two fifty") are understood.
- **EFB app:** works in the sim's older browser engine, and shows an error instead of a blank screen if something goes wrong.
- **API keys:** a key cut off while pasting is caught when you save it, with a clear message.
- The ATC listener ignores nonstop noise (engine sound, ATIS loops) instead of transcribing it.

# SkyBrief 0.6.0

First public release. Free.

**Flying**
- Plain-English SimBrief briefing with decoded weather, fuel, weights, ISA deviation and winds.
- VATSIM: ATC along your route in order, ATIS letters, and a live map of online centers, controllers and nearby traffic.
- Clearances by text (Hoppie PDC/CPDLC) shown as CRAFT, or a ready-made voice script.
- Toolbar panel and EFB app inside MSFS 2024.

**Copilot**
- Callouts from takeoff to rollout, Safety Watch warnings, and routine actions (lights, signs, squawk, altitude at transition).
- Push-to-talk commands for gear, flaps, autopilot, radios, squawk, altimeter and V-speeds, read back by the copilot.
- Checklists that follow your phase of flight (iniBuilds Global Jet draft included; edit or share your own).

**Logbook**
- Every flight logged automatically, with an A+ to F landing grade and a replay with altitude and speed charts.
- Optional free account to back it up and join the landing leaderboard.

**AI features (your own keys)**
- ATC listener with readback check that sets your squawk, altitude and frequency after a correct readback.
- Ask-anything flight assistant, natural speech commands, and a natural copilot voice.

**This version**
- Windows installer, tray icon, automatic updates, first-run setup, and Settings → Inside MSFS.
- A quick guided tour the first time you open SkyBrief (bring it back with **? Tour**).
- **Check my setup** in Settings: finds common problems and tells you how to fix them.
- Bug reports include the end of the log, with keys and codes removed. No account needed.
- Safer local server: other websites can't send commands to SkyBrief.

**Desktop app**
- SkyBrief opens in its own window (not a browser tab). Closing it keeps SkyBrief in the tray for the MSFS tablet and copilot; Quit is in the tray menu.
- No OpenAI needed: speech recognition runs free on your PC. Anthropic powers the ATC listener and assistant; OpenAI is optional for a more natural voice.
- Clearance requests go to whoever covers your airport (Delivery, Ground, Tower, Approach, then Center), and controller notes show with each controller.
- Themed installer.

**Setup from source**
- start.bat works with brand-new Python versions (like 3.15): it prefers Python 3.13/3.12/3.11 if installed, installs the essentials first, and turns off only the extras that aren't available yet instead of failing. Later starts skip setup.
- Uses pygame-ce (a drop-in replacement for pygame) because it supports new Python versions sooner.

**Tested hard**
- Every part of SkyBrief was stress-tested 90 times with varied inputs before release (see the Setup Packet). Fixes from that:
  - Weather: US visibility like "1 1/2SM", "P6SM" and automatic cloud groups ("OVC004///") are read correctly.
  - ATC listener: recognizes Delta flights and flight numbers said in pairs ("twelve thirty four"), and no longer answers calls meant for a longer callsign. Readbacks like "runway 28L" or "runway 8" are accepted.
  - Clearances with "DEP FREQ IS …" or "XPDR …" are read correctly.
  - The copilot and logbook hold the last good value when the sim drops data while loading or pausing.
  - Works offline: no crash when airport data can't be downloaded.
  - A damaged settings file or update download can no longer stop SkyBrief from starting.
  - A damaged exe.xml from another add-on is left alone, with a clear message.
  - Checklists keep phases typed in lowercase and item names with dashes.

