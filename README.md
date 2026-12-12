# SkyBrief

**A free copilot, briefing and logbook app for Microsoft Flight Simulator 2024 and VATSIM.**

SkyBrief sits beside you while you fly. It reads your SimBrief flight plan and turns it into a plain-English briefing. It shows who's controlling on VATSIM along your route, and gets your clearance by text or gives you a script to read on frequency. A voice copilot makes the callouts, watches for mistakes and does what you ask by push-to-talk. Every flight goes into a logbook with a landing grade.

It runs on your PC, and you can use it in its own window, inside MSFS on the cockpit tablet (EFB), or on a second monitor. SkyBrief is completely free.

> For flight simulation only. Not for real-world navigation.

---

## Contents

- [What it does, at a glance](#what-it-does-at-a-glance)
- [The briefing](#the-briefing)
- [VATSIM: ATC along your route](#vatsim-atc-along-your-route)
- [Getting your clearance](#getting-your-clearance)
- [The live map](#the-live-map)
- [The copilot](#the-copilot)
- [Voice commands](#voice-commands)
- [Checklists](#checklists)
- [The ATC listener and readback check](#the-atc-listener-and-readback-check)
- [The flight assistant](#the-flight-assistant)
- [The logbook and landing grades](#the-logbook-and-landing-grades)
- [Inside MSFS](#inside-msfs)
- [Optional free account](#optional-free-account)
- [Aircraft](#aircraft)
- [What you need](#what-you-need)
- [Install](#install)
- [Your keys and your privacy](#your-keys-and-your-privacy)
- [Troubleshooting](#troubleshooting)
- [Where the data comes from](#where-the-data-comes-from)

---

## What it does, at a glance

| Feature | What you get |
|---|---|
| **Briefing** | Your SimBrief plan in plain English: route, weather decoded, fuel, weights, winds, times |
| **ATC** | Who's online on VATSIM along your route, in the order you'll meet them, with ATIS letters |
| **Clearance** | Request it by text (Hoppie PDC) or read a ready-made script addressed to whoever covers your airport |
| **Live map** | You, your route, VATSIM traffic and controller airspace |
| **Copilot** | Spoken callouts from takeoff to touchdown, safety warnings, and routine jobs |
| **Voice commands** | Hold a yoke button and say "gear down", "flaps fifteen", "heading two seven zero"... |
| **Checklists** | Follow your phase of flight automatically; edit and share your own |
| **ATC listener** | Hears calls to your callsign on VATSIM, checks your readback, sets squawk/altitude/frequency |
| **Assistant** | Ask anything about your flight by voice or text |
| **Logbook** | Every flight saved automatically with a landing grade (A+ to F) and a replay |
| **Inside MSFS** | A SkyBrief app on the cockpit tablet (EFB) |

---

## The briefing

SkyBrief pulls your latest flight plan from SimBrief using just your SimBrief username or Pilot ID, and lays it out the way a crew briefing would:

- **The flight:** callsign, aircraft, departure, destination and alternate, route, cruise altitude, distance and time en route.
- **Weather, decoded:** every METAR turned into plain English: wind, visibility, clouds and ceiling, temperature, altimeter. Each airport gets a flight category (VFR, MVFR, IFR or LIFR). It understands US and international formats, including mixed visibility like "1 1/2SM" and automated station reports.
- **Fuel:** block fuel, trip, reserves, extra, and what you should land with.
- **Weights:** payload, passengers, zero-fuel, takeoff and landing weights.
- **Winds and temperatures:** average wind component and temperature deviation from standard.
- **Units:** kilograms or pounds, your choice, or follow the plan.

Made a new plan in SimBrief? Press **Refresh plan**. You can also have the briefing read aloud.

---

## VATSIM: ATC along your route

When you fly on VATSIM, SkyBrief shows:

- **Departure, arrival and alternate airports:** every controller online (Delivery, Ground, Tower, Approach) and the current **ATIS letter**, which also shows in the top bar.
- **Along your route, in order:** each Center or FSS whose airspace your route passes through, in the order you'll meet them, with frequencies.
- **Controller notes:** what controllers write in their VATSIM info ("PDC via Hoppie: KLAX", "stream me on Twitch"). Links are clickable.
- **Your connection:** a green VATSIM light in the top bar when you're connected.

Everything refreshes every 30 seconds.

---

## Getting your clearance

### By text (Hoppie PDC)

Many VATSIM controllers accept clearance requests by text through Hoppie's ACARS network. With your free Hoppie logon code entered, SkyBrief sends a pre-departure clearance request with your stand and the ATIS letter. When the reply comes in, it picks out the **CRAFT** items: **C**learance limit, **R**oute, **A**ltitude, **F**requency, **T**ransponder code.

If a controller's note says which station to send text clearances to, SkyBrief fills it in for you. **Who's on Hoppie?** checks which stations at your airports are online.

### By voice

The **What to say on frequency** card gives you a ready-to-read request, addressed to **whoever is actually covering your departure airport**, top-down:

1. Clearance Delivery, then Ground, then Tower at your airport
2. An Approach controller covering the airport
3. The Center whose airspace your airport is in

So departing Van Nuys with only LA Center online, the script reads *"Los Angeles Center, November Six Zero One Golf X-ray, Global 6000 at Van Nuys, IFR to Las Vegas, with information Delta, request clearance."* It gives the frequency to tune, and shows any note from that controller. Your callsign is spelled out phonetically.

If nobody covers your airport, SkyBrief tells you no clearance is needed and gives you a Unicom (122.800) call instead.

---

## The live map

- **Your aircraft** and your **flight plan route**
- **VATSIM traffic** near you (you choose the radius)
- **Controller airspace:** Center boundaries lit up when they're online
- **Map styles:** dark map, satellite, or terrain
- **Follow me** keeps the map centered on your aircraft

---

## The copilot

The copilot connects to MSFS and follows your flight through each phase: **Preflight → Taxi out → Takeoff → Climb → Cruise → Descent → Approach → Landing roll → Taxi in**. The Copilot tab always shows the current phase and **the next thing to do**.

### Callouts

Spoken in the copilot voice, each one can be switched on or off:

- **Takeoff:** "Eighty knots", "V one", "Rotate", "Positive rate"
- **Climb and descent:** "One thousand to go", "Transition altitude, altimeter standard", "Transition level, altimeter set", "Ten thousand. Speed two fifty, lights on"
- **Approach:** "Twenty five hundred", "One thousand", "Five hundred", "Stable" (or "Unstable" with the reason), "Hundred above", "Minimums"
- **Flare:** "Fifty, forty, thirty, twenty, ten"
- **Landing:** "Spoilers deployed", "Reversers normal"
- **Deviations:** "Speed", "Localizer", "Glideslope"

### Safety Watch

Warnings when something's wrong:

- "Bank angle, bank angle"
- "Overspeed", "Low speed, low speed"
- "Flap overspeed", "Gear speed", "Too low, gear"
- Takeoff configuration: "Config. Flaps", "Config. Spoilers", "Config. Parking brake"
- Unstable approach, with the reason
- "Fuel. We'll land below reserve"

### Routine jobs

Small jobs the copilot can do for you, each one switchable: lights and signs at the right times, setting the **squawk** from your clearance ("Squawk four five two one set"), and the **altimeter** at transition.

The copilot never takes control of the aircraft. It only does what you ask, plus the routine jobs you leave on.

### Voices

The built-in Windows voices (for example Microsoft David or Zira), with their own volume. An optional more natural voice is available with an OpenAI key.

---

## Voice commands

Hold your push-to-talk button (any joystick or yoke button), speak, and let go. The copilot reads it back and sets it in the aircraft. You can also type the same words on the Copilot tab. Numbers work digit by digit ("two seven zero") or normally ("eleven thousand").

| Say | What happens |
|---|---|
| "gear down" / "gear up" | Moves the gear lever |
| "flaps sixteen" / "flaps up" | Sets that flap position |
| "heading two seven zero" | Sets the heading bug |
| "climb and maintain one one thousand" | Sets the autopilot altitude (also "descend to…") |
| "flight level three five zero" | Sets FL350 |
| "vertical speed minus one thousand five hundred" | Sets −1,500 ft/min in V/S mode |
| "speed two five zero" | Sets the autopilot speed |
| "squawk four five two one" | Sets the transponder |
| "tune com one standby one two four point three five" | Sets COM1/COM2, active or standby |
| "altimeter two niner niner two" / "QNH one zero one three" | Sets the altimeter |
| "V one one two five", "V R…", "V two…" | Stores V-speeds for the callouts |
| "minimums two hundred" | Sets minimums for the "Minimums" callout |
| "autopilot on/off", "arm approach", "nav", "flight level change" | Autopilot modes |

Voice commands are recognized **offline on your PC**: free, fast, and no internet needed. With an Anthropic key, you can also speak naturally ("could you grab the gear?") and the assistant turns it into a command.

You can set a **second button for vPilot**. SkyBrief then records your own radio transmissions too, so the ATC listener can check your readbacks.

---

## Checklists

- The Checklist tab shows **the checklist for your current phase** and moves on by itself as you fly.
- Click items to tick them. Lists show as complete when done.
- **Edit** any checklist as simple text, or **import** one.
- **Share** your checklists with a code, and download other pilots' from the online checklist library.

Included: a checklist for the iniBuilds Global Jet (Global 6000), with more aircraft to come.

---

## The ATC listener and readback check

*Uses your own Anthropic key.*

SkyBrief listens to the VATSIM audio from vPilot, the same sound you hear:

1. It picks out each radio transmission and turns it into text **for free, on your PC**.
2. It keeps only **calls to your callsign**. It knows how ATC says callsigns: "Delta six fifty-five", "Southwest twelve thirty-four", "November six zero one golf x-ray" and short forms like "one golf x-ray".
3. Claude (Anthropic) reads the call and pulls out the instructions: altitude, heading, speed, frequency, squawk, runway.
4. When you read it back on your vPilot button, SkyBrief **checks your readback** and shows what you missed or got wrong.
5. After a correct readback it can **set the squawk, altitude and frequency** for you.

The **Radio: calls to you** log on the Clearance tab shows every call, your readback and the result.

---

## The flight assistant

*Uses your own Anthropic key.*

Ask anything about your flight, by voice or text: "How's my fuel?", "What's the weather at the arrival?", "When should I start down?", "What frequency is LA Center on?". It knows your flight plan, the weather, VATSIM ATC, your aircraft's state and your phase of flight. It can also carry out commands for you.

---

## The logbook and landing grades

Every flight is recorded automatically from takeoff to landing:

- Route, aircraft, times, block and air time
- Fuel used
- The ATC you worked on VATSIM
- Warnings during the flight
- A track for the **replay**, with altitude and speed charts

At touchdown SkyBrief finds **the runway you landed on** and measures your landing:

| Part of the grade | Weight | Best score |
|---|---|---|
| Touchdown rate | 40% | 100 fpm or softer |
| Touchdown point | 25% | 800 to 2,500 ft past the threshold |
| Centerline | 20% | Within 10 ft |
| Stable approach | 15% | Stable at the gate |

Grades run **A+, A, A−, B+, B, B−, C+, C, C−, D and F**.

---

## Inside MSFS

- **EFB tablet app:** open the cockpit tablet and tap **SkyBrief** for the same screens inside the cockpit.
- **Start with MSFS:** SkyBrief can start by itself whenever MSFS 2024 starts.

Set both up in **Settings → Inside MSFS**.

---

## Optional free account

You don't need an account. If you make one (free, email or Google), you also get:

- **Logbook backup** to the cloud
- The **landing leaderboard** (with a pilot name you choose)
- The **checklist library** to share and download checklists

You can delete your account and everything in it any time.

---

## Aircraft

SkyBrief works with any aircraft. Aircraft profiles add flap names and speed limits for the callouts and commands:

- iniBuilds Global Jet (Global 6000)
- Cessna Citation Sovereign
- Embraer Praetor 600
- Embraer Phenom 300
- Cessna Citation X
- A generic profile for everything else

---

## What you need

| | |
|---|---|
| **Required** | Windows 10 or 11 (64-bit), MSFS 2024, a free SimBrief account |
| **Optional** | A yoke/joystick button and a headset mic, for voice commands |
| **Optional** | VATSIM account and vPilot, for live ATC |
| **Optional** | Free Hoppie logon code (hoppie.nl/acars), for text clearances |
| **Optional** | Your own **Anthropic** API key, for the ATC listener and assistant (usually a few cents a flight, paid to Anthropic) |
| **Optional** | An OpenAI key, only for a more natural copilot voice |

---

## Install

1. Download **SkyBrief-Setup.exe** from the [Releases](../../releases) page.
2. Run it. Windows may say *"Windows protected your PC"* because SkyBrief is new: click **More info → Run anyway**.
3. A short setup asks for your SimBrief username, your push-to-talk button, and your optional keys. A quick tour then shows you around.

**Running from source:** install Python 3.11 or newer from python.org (tick *Add python.exe to PATH*), then double-click **start.bat** in the `SkyBrief` folder. **start-demo.bat** runs a sample flight without the sim.

---

## Your keys and your privacy

- Your API keys, Hoppie code and settings **stay on your PC**. SkyBrief never sends them to its own server.
- Calls to Anthropic (and OpenAI, if you use it) go **straight from your PC** to them. You pay them directly and can set a spend limit on their sites.
- Speech recognition for commands and the ATC listener runs **on your PC**.
- Other websites can't control SkyBrief: it only accepts requests from your own PC.
- Bug reports strip keys, codes and passwords from the log before sending.

---

## Troubleshooting

Open **Settings → Check my setup**. It checks SimBrief, the MSFS connection, the MSFS add-ons, VATSIM, Hoppie, the voice, push-to-talk, your microphone, AI keys, file saving and updates, and tells you how to fix anything that's off.

Still stuck? Use **Settings → Report a problem**. No account needed.

---

## Where the data comes from

- **Flight plans:** SimBrief (Navigraph)
- **Live ATC and traffic:** VATSIM data feed
- **Airspace and airports:** VATSpy data project
- **Text clearances:** Hoppie's ACARS
- **Runways:** OurAirports
- **Maps:** Esri, OpenTopoMap and OpenStreetMap contributors
- **Speech recognition:** Vosk and Whisper, running on your PC
- **AI:** Claude by Anthropic, with your own key

SkyBrief isn't affiliated with Microsoft, Asobo, VATSIM, Navigraph, Hoppie or iniBuilds.

---

*Developer notes are in [`SkyBrief/README.md`](SkyBrief/README.md).*
