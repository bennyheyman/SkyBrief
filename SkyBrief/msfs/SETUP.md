# Putting SkyBrief inside MSFS 2024

**Installed SkyBrief with the installer?** You're done: it added the EFB app (and the toolbar button, if your copy includes it)
and turned on auto-start. Change it any time in **Settings → Inside MSFS**. The steps below are for running from source.

You get two things:

- **Toolbar panel**: the green-and-magenta **SB** button in the sim's top toolbar. Opens SkyBrief in a window you can move and resize.
- **EFB app**: a **SkyBrief** app on the cockpit tablet (EFB).

Both show the SkyBrief app running on your PC, so SkyBrief has to be running. Step 5 makes it start with the sim.

## 1. Run SkyBrief once

Double-click `start.bat` in the SkyBrief folder. This sets up Python packages the first time. Close it when it opens in your browser.

## 2. Turn on Developer Mode (one time, only needed for the toolbar panel)

1. Start MSFS 2024.
2. Open **Options → General Options → Developers**.
3. Turn **Developer Mode** on. A Developer Mode menu bar appears at the top of the screen.

## 3. Install the MSFS 2024 SDK (one time)

1. In the Developer Mode menu bar, open **Help** and pick the **SDK installer** link.
2. Download and run the **Core** installer. Keep the default folder (`C:\MSFS 2024 SDK`).
3. Restart your PC, or at least sign out and back in, so Windows picks up the SDK location.

You can turn Developer Mode off again afterwards; the SDK stays installed.

## 4. Install the panel and EFB app

1. Close MSFS 2024.
2. Double-click **install-in-sim.bat** in the SkyBrief folder. It:
   - compiles the toolbar panel with the SDK (a Package Tool window may flash up),
   - copies the panel and the EFB app into your Community folder,
   - turns on auto-start (step 5).
3. Start MSFS 2024 and load a flight. Look for **SB** in the toolbar and **SkyBrief** on the EFB.

The EFB app doesn't need the SDK. If step 3 gave you trouble, you'll still get the EFB app; only the toolbar button will be missing.

## 5. Auto-start

`install-in-sim.bat` adds SkyBrief to MSFS's `exe.xml`, so SkyBrief starts whenever the sim starts, and opens in your browser for your second monitor.
It keeps a backup of your old file next to it as `exe.xml.skybrief-backup`.

To turn it off, double-click **autostart-off.bat**.

## If something doesn't show up

| Problem | Fix |
|---|---|
| Panel or EFB says "SkyBrief isn't running" | Start `start.bat`, or check auto-start is on. It connects within 5 seconds. |
| No SB button in the toolbar | Check Settings → Inside MSFS, or run `python msfs_setup.py status` in the SkyBrief folder, and check it finds the SDK. The 2024 toolbar only fits about 13 buttons, so look for the scroll arrows. |
| Nothing in the Community folder | Start MSFS 2024 once before installing, so its settings folder exists. |
| Auto-start doesn't fire | Some sim updates have broken `exe.xml` for everyone. Start SkyBrief with `start.bat` instead. |
| Text too small or big inside the sim | SkyBrief **Settings → Text size inside MSFS**. |
