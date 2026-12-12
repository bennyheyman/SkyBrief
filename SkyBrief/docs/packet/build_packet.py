"""Builds docs/SkyBrief-Setup-Packet.pdf.

    python docs/packet/build_packet.py --shots <folder of screenshots> --results <stress json files...>
"""
import argparse
import json
import os

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, Image, KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

F = "/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-"
pdfmetrics.registerFont(TTFont("Fira", F + "Regular.ttf"))
pdfmetrics.registerFont(TTFont("Fira-SB", F + "SemiBold.ttf"))
pdfmetrics.registerFont(TTFont("Fira-B", F + "Bold.ttf"))
pdfmetrics.registerFont(TTFont("Fira-I", F + "Italic.ttf"))
pdfmetrics.registerFont(TTFont("Mono", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily  # noqa: E402
registerFontFamily("Fira", normal="Fira", bold="Fira-B", italic="Fira-I", boldItalic="Fira-B")

INK = colors.HexColor("#14202b")
DIM = colors.HexColor("#5b6876")
LINE = colors.HexColor("#d9e0e7")
GREEN = colors.HexColor("#14a85a")
GREEN_BG = colors.HexColor("#e6f7ee")
MAG = colors.HexColor("#d630b8")
MAG_BG = colors.HexColor("#fbe9f7")
AMBER_BG = colors.HexColor("#fff4e0")
AMBER = colors.HexColor("#b86e00")
NAVY = colors.HexColor("#0b0f14")

W, H = letter
M = 0.85 * inch
CW = W - 2 * M

st = {
    "body": ParagraphStyle("body", fontName="Fira", fontSize=11, leading=15.5, textColor=INK, spaceAfter=7),
    "small": ParagraphStyle("small", fontName="Fira", fontSize=9.5, leading=13, textColor=DIM),
    "h1": ParagraphStyle("h1", fontName="Fira-B", fontSize=22, leading=27, textColor=INK, spaceAfter=4),
    "kicker": ParagraphStyle("kicker", fontName="Fira-SB", fontSize=9.5, leading=12, textColor=MAG, spaceAfter=2),
    "h2": ParagraphStyle("h2", fontName="Fira-SB", fontSize=14, leading=18, textColor=INK, spaceBefore=12, spaceAfter=5),
    "step": ParagraphStyle("step", fontName="Fira", fontSize=11, leading=15.5, textColor=INK, leftIndent=26, firstLineIndent=0, spaceAfter=6),
    "cell": ParagraphStyle("cell", fontName="Fira", fontSize=10, leading=13.5, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="Fira-SB", fontSize=10, leading=13.5, textColor=INK),
    "cellh": ParagraphStyle("cellh", fontName="Fira-SB", fontSize=9, leading=12, textColor=DIM),
    "mono": ParagraphStyle("mono", fontName="Mono", fontSize=9.5, leading=13, textColor=INK),
    "cap": ParagraphStyle("cap", fontName="Fira-I", fontSize=9.5, leading=12.5, textColor=DIM, spaceBefore=3, spaceAfter=10),
    "box": ParagraphStyle("box", fontName="Fira", fontSize=10.5, leading=14.5, textColor=INK),
}


def P(t, s="body"):
    return Paragraph(t, st[s])


def kicker_title(k, t):
    return [P(k.upper(), "kicker"), P(t, "h1"), Spacer(1, 6)]


class Num(Flowable):
    """A green circle with a number in it."""
    def __init__(self, n, d=17):
        super().__init__()
        self.n, self.d = n, d
        self.width = self.height = d

    def draw(self):
        c = self.canv
        c.setFillColor(GREEN)
        c.circle(self.d / 2, self.d / 2, self.d / 2, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Fira-B", 9.5)
        c.drawCentredString(self.d / 2, self.d / 2 - 3.4, str(self.n))


def steps(items):
    out = []
    for i, t in enumerate(items, 1):
        row = Table([[Num(i), P(t)]], colWidths=[28, CW - 28])
        row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                 ("TOPPADDING", (0, 0), (0, 0), 0), ("TOPPADDING", (1, 0), (1, 0), 0),
                                 ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        out.append(row)
    return out


def box(text, kind="tip"):
    bg, bar, label = {"tip": (GREEN_BG, GREEN, "TIP"), "warn": (AMBER_BG, AMBER, "HEADS UP"), "note": (MAG_BG, MAG, "GOOD TO KNOW")}[kind]
    t = Table([[P(f'<font name="Fira-B" color="{bar.hexval().replace("0x", "#")}" size="8.5">{label}</font><br/>{text}', "box")]],
              colWidths=[CW])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("LINEBEFORE", (0, 0), (0, -1), 3, bar),
                           ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                           ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]))
    return KeepTogether([Spacer(1, 4), t, Spacer(1, 8)])


def table(rows, widths, header=True, mono_col=None, bold_cols=(0,)):
    data = []
    for r, row in enumerate(rows):
        cells = []
        for c, v in enumerate(row):
            if isinstance(v, str):
                s = "cellh" if header and r == 0 else ("mono" if mono_col == c else ("cellb" if c in bold_cols else "cell"))
                cells.append(P(v.upper() if s == "cellh" else v, s))
            else:
                cells.append(v)
        data.append(cells)
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
             ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
             ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]
    if header:
        style += [("LINEBELOW", (0, 0), (-1, 0), 1, INK)]
    t.setStyle(TableStyle(style))
    return t


def shot(path, caption, width=CW, max_h=4.1 * inch, nested=False):
    if not os.path.exists(path):
        return P(f"[missing screenshot: {os.path.basename(path)}]", "small")
    from PIL import Image as PI
    w, h = PI.open(path).size
    dw = width
    dh = dw * h / w
    if dh > max_h:
        dh = max_h
        dw = dh * w / h
    img = Image(path, width=dw, height=dh)
    frame = Table([[img]], colWidths=[dw + 2])
    frame.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.75, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 1),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 1), ("TOPPADDING", (0, 0), (-1, -1), 1),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    frame.hAlign = "LEFT"
    if nested:
        t = Table([[frame], [P(caption, "cap")]], colWidths=[width])
        t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
        return t
    return KeepTogether([frame, P(caption, "cap")])


def cover(c, doc):
    c.saveState()
    c.setFillColor(NAVY)
    c.rect(0, 0, W, H, fill=1, stroke=0)
    # a faint route line
    c.setStrokeColor(colors.HexColor("#22303d"))
    c.setLineWidth(1)
    for i in range(12):
        c.line(0, 120 + i * 60, W, 60 + i * 60)
    c.setStrokeColor(MAG)
    c.setLineWidth(3)
    p = c.beginPath()
    p.moveTo(M, 250)
    p.curveTo(W * 0.35, 330, W * 0.5, 210, W - M, 420)
    c.drawPath(p, stroke=1, fill=0)
    for x, y in ((M, 250), (W - M, 420)):
        c.setFillColor(GREEN)
        c.circle(x, y, 6, fill=1, stroke=0)
    c.setFont("Fira-B", 40)
    c.setFillColor(colors.HexColor("#3ee07f"))
    c.drawString(M, H - 2.3 * inch, "SKY")
    c.setFillColor(colors.HexColor("#ff5ce6"))
    c.drawString(M + pdfmetrics.stringWidth("SKY", "Fira-B", 40), H - 2.3 * inch, "BRIEF")
    c.setFillColor(colors.white)
    c.setFont("Fira-SB", 28)
    c.drawString(M, H - 3.05 * inch, "Setup Packet")
    c.setFont("Fira", 14)
    c.setFillColor(colors.HexColor("#b9c4cf"))
    c.drawString(M, H - 3.45 * inch, "Your free copilot for Microsoft Flight Simulator 2024")
    c.setFont("Fira", 11)
    y = H - 4.3 * inch
    for line in ("Install  ·  First-run setup  ·  Inside MSFS  ·  Your first flight",
                 "Voice commands  ·  AI features  ·  Logbook  ·  Troubleshooting  ·  Test results"):
        c.drawString(M, y, line)
        y -= 18
    c.setFillColor(colors.HexColor("#8b98a7"))
    c.setFont("Fira", 10)
    c.drawString(M, 0.9 * inch, "Version 0.6.0  ·  December 2026  ·  For flight simulation use only. Not for real-world navigation.")
    c.restoreState()


def page(c, doc):
    c.saveState()
    c.setStrokeColor(LINE)
    c.setLineWidth(0.5)
    c.line(M, H - 0.6 * inch, W - M, H - 0.6 * inch)
    c.setFont("Fira-B", 8.5)
    c.setFillColor(GREEN)
    c.drawString(M, H - 0.5 * inch, "SKY")
    c.setFillColor(MAG)
    c.drawString(M + pdfmetrics.stringWidth("SKY", "Fira-B", 8.5), H - 0.5 * inch, "BRIEF")
    c.setFillColor(DIM)
    c.setFont("Fira", 8.5)
    c.drawRightString(W - M, H - 0.5 * inch, "Setup Packet · v0.6.0")
    c.drawRightString(W - M, 0.5 * inch, str(doc.page))
    c.restoreState()


def build(out, shots, results):
    S = lambda n: os.path.join(shots, n)  # noqa: E731
    doc = BaseDocTemplate(out, pagesize=letter, leftMargin=M, rightMargin=M, topMargin=0.85 * inch, bottomMargin=0.8 * inch,
                          title="SkyBrief Setup Packet", author="SkyBrief", subject="Install and set up SkyBrief for MSFS 2024")
    fr = Frame(M, 0.8 * inch, CW, H - 1.65 * inch, id="f", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate("cover", [Frame(0, 0, W, H)], onPage=cover), PageTemplate("page", [fr], onPage=page)])
    s = [NextPageTemplate("page"), PageBreak()]

    # ---- contents + what you need
    s += kicker_title("Before you start", "What you need")
    s += [table([["", "What", "Why"],
                 ["Required", "Windows 10 or 11 (64-bit) and MSFS 2024", "SkyBrief runs on the same PC as the sim."],
                 ["Required", "A free SimBrief account with a flight plan", "SkyBrief reads your latest plan for the briefing."],
                 ["Optional", "A joystick or yoke button, and a headset mic", "Push-to-talk voice commands to the copilot."],
                 ["Optional", "A VATSIM account and vPilot", "Live ATC, the ATC list and the live map."],
                 ["Optional", "A free Hoppie logon code (hoppie.nl/acars)", "Request your clearance by text (PDC)."],
                 ["Optional", "Your own Anthropic and OpenAI API keys", "ATC listener, flight assistant and natural voice."]],
                [0.9 * inch, 2.75 * inch, CW - 3.65 * inch])]
    s += [Spacer(1, 10), box("SkyBrief is free. The optional AI features use your own API keys, so any cost goes to "
                             "Anthropic or OpenAI directly, usually a few cents a flight. Without keys, everything else still works.", "note")]
    s += [P("In this packet", "h2")]
    s += [table([["Section", "Page"], ["1. Install SkyBrief", "3"], ["2. First-run setup", "4"], ["3. The quick tour and the screens", "5"],
                 ["4. Inside MSFS (EFB and toolbar)", "6"], ["5. Your first flight", "7"], ["6. Voice commands", "8"],
                 ["7. Clearances and VATSIM", "9"], ["8. AI features (optional)", "10"], ["9. Logbook and landing grades", "11"],
                 ["10. Troubleshooting", "12"], ["11. Test results", "14"]], [CW - 0.8 * inch, 0.8 * inch])]

    # ---- 1 install
    s += [PageBreak()] + kicker_title("Section 1", "Install SkyBrief")
    s += steps([
        "Download <b>SkyBrief-Setup-0.6.0.exe</b> from the SkyBrief website or the GitHub releases page.",
        "Run it. Windows may show a blue <b>“Windows protected your PC”</b> box because SkyBrief is new and not yet code-signed. "
        "Click <b>More info</b>, then <b>Run anyway</b>.",
        "Leave <b>Add SkyBrief to MSFS 2024</b> ticked. This copies the EFB tablet app into your Community folder and starts SkyBrief "
        "whenever MSFS starts.",
        "Click <b>Install</b>. No administrator rights are needed: SkyBrief installs just for you.",
        "SkyBrief opens in your web browser and puts an icon in the system tray (bottom-right, near the clock). "
        "Right-click the tray icon to open SkyBrief or quit."])
    s += [box("Want to look around first? Start menu → <b>SkyBrief demo (sample flight)</b> runs a pretend flight from San Diego "
              "to Las Vegas. Nothing in demo mode touches your settings or logbook.", "tip")]
    s += [P("Where things are kept", "h2"),
          table([["What", "Where"],
                 ["The app", r"%LOCALAPPDATA%\Programs\SkyBrief"],
                 ["Your settings, logbook, logs", r"%LOCALAPPDATA%\SkyBrief"],
                 ["MSFS add-ons", r"Your MSFS Community folder: skybrief-efb (and skybrief-ingamepanel if included)"],
                 ["Auto-start entry", "MSFS’s exe.xml (a backup is saved next to it as exe.xml.skybrief-backup)"]],
                [2.1 * inch, CW - 2.1 * inch], mono_col=None)]
    s += [P("Updates", "h2"), P("SkyBrief checks for a new version each time it starts, checks the download’s fingerprint (SHA-256), "
                               "and installs it quietly. A damaged or wrong download is never installed, and SkyBrief keeps running the version you have.")]
    s += [P("Running from source instead", "h2"), P("Install Python 3.11 or newer (tick <b>Add python.exe to PATH</b>), unzip the source, "
                                                   "and double-click <b>start.bat</b>. Use <b>start-demo.bat</b> for the sample flight.")]

    # ---- 2 wizard
    s += [PageBreak()] + kicker_title("Section 2", "First-run setup")
    s += [P("The first time SkyBrief opens, a short setup walks you through everything. Each step can be skipped and changed later "
            "in Settings. You can run it again from <b>Settings → Run setup again</b>.")]
    s += [table([["Step", "What it does"],
                 ["1. Welcome aboard", "What SkyBrief does, in one screen."],
                 ["2. Your flight plans", "Enter your SimBrief username or Pilot ID. Press <b>Check it</b> to see your latest plan."],
                 ["3. Text clearances", "Optional: paste your Hoppie logon code to request clearances by text."],
                 ["4. Inside MSFS", "Add the EFB app (and toolbar button) to MSFS and choose whether SkyBrief starts with the sim."],
                 ["5. Your copilot", "Press your push-to-talk button to bind it, pick a microphone, and test the copilot voice."],
                 ["6. AI features", "Optional: paste your Anthropic and OpenAI keys."],
                 ["7. You’re set", "Finish. The quick tour starts next."]], [1.6 * inch, CW - 1.6 * inch])]
    s += [Spacer(1, 10), shot(S("wizard.png"), "The setup’s SimBrief step. The dots at the top show how far along you are.", max_h=3.7 * inch)]

    # ---- 3 tour and screens
    s += [PageBreak()] + kicker_title("Section 3", "The quick tour and the screens")
    s += [P("Right after setup, a one-minute tour highlights each part of SkyBrief. Use <b>Next</b> and <b>Back</b> or the arrow keys; "
            "Esc closes it. Bring it back any time with <b>? Tour</b> at the top of the window.")]
    s += [shot(S("tour.png"), "The tour highlighting the Copilot tab.", max_h=3.3 * inch)]
    s += [table([["Tab", "What it’s for"],
                 ["Top bar", "Callsign, route, departure and arrival ATIS letters. The <b>Sim</b> and <b>VATSIM</b> lights turn green when connected."],
                 ["Briefing", "Your SimBrief plan in plain English: route, decoded weather, fuel, weights, winds. <b>Refresh plan</b> after a new plan."],
                 ["ATC", "Who’s online on VATSIM along your route, in the order you’ll meet them."],
                 ["Clearance", "Request a clearance by text (Hoppie), or get a voice script to read on frequency."],
                 ["Checklist", "The checklist for your current phase of flight. It moves on by itself."],
                 ["Map", "You, your route, VATSIM traffic and controller airspace."],
                 ["Copilot", "Flight phase, the next thing to do, typed or spoken commands, and which callouts are on."],
                 ["Logbook", "Every flight, with a landing grade and a replay."],
                 ["Settings", "Accounts, voice, units, push-to-talk, Inside MSFS, AI keys, Check my setup, Report a problem."]],
                [1.05 * inch, CW - 1.05 * inch])]

    # ---- 4 inside msfs
    s += [PageBreak()] + kicker_title("Section 4", "Inside MSFS")
    s += [P("SkyBrief can sit inside the sim two ways, both showing the same screens as the desktop window:")]
    s += [table([["Where", "How to open it"],
                 ["EFB tablet app", "In the cockpit, open the EFB tablet and tap <b>SkyBrief</b>. Installed by the installer."],
                 ["Toolbar button", "Click the SkyBrief icon in the MSFS toolbar for a floating panel. Included when the release has it."]],
                [1.5 * inch, CW - 1.5 * inch])]
    s += [Spacer(1, 8)]
    row = Table([[shot(S("efb.png"), "SkyBrief in EFB size.", width=2.4 * inch, max_h=3.2 * inch, nested=True),
                  shot(S("msfs.png"), "Settings → Inside MSFS: install, update, and auto-start.", width=CW - 2.65 * inch, max_h=3.2 * inch, nested=True)]],
                colWidths=[2.55 * inch, CW - 2.55 * inch])
    row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    s += [row]
    s += [box("SkyBrief must be running on the PC for the EFB app and toolbar panel to work. With <b>Start SkyBrief with MSFS</b> "
              "ticked, it starts by itself. If the tablet says it can’t reach SkyBrief, start SkyBrief from the Start menu.", "warn")]
    s += [P("Didn’t tick the box when installing? Open <b>Settings → Inside MSFS</b> and press <b>Add or update in MSFS</b>, "
            "then restart MSFS. Restart MSFS after any change to your Community folder.")]

    # ---- 5 first flight
    s += [PageBreak()] + kicker_title("Section 5", "Your first flight")
    s += [P("Before you start the sim", "h2")]
    s += steps(["Make your flight plan in SimBrief as usual.",
                "Open SkyBrief (or just start MSFS if auto-start is on). Press <b>Refresh plan</b> on the Briefing tab.",
                "Read the briefing: weather is decoded into plain English, and the fuel card tells you what you should land with."])
    s += [P("At the gate", "h2")]
    s += steps(["Load into MSFS. The <b>Sim</b> light turns green. On VATSIM, connect with vPilot as usual and the <b>VATSIM</b> light turns green.",
                "Get your clearance: on the Clearance tab, request it by text (Hoppie), or use the voice script.",
                "Work through the Checklist tab. It shows the list for your current phase."])
    s += [P("In the air", "h2")]
    s += steps(["The copilot makes the callouts: eighty knots, V1, rotate, positive rate, the altitude callouts on approach, minimums, and the radio-altitude countdown.",
                "Safety Watch warns about bank angle, speeds, configuration and an unstable approach.",
                "Hold your push-to-talk button and give commands (next page)."])
    s += [P("After landing", "h2")]
    s += steps(["The flight saves itself to the Logbook with a landing grade. Open it for the replay.",
                "Signed in to a free SkyBrief account? It also backs up to the cloud and, if you set a pilot name, appears on the landing leaderboard."])
    s += [box("The copilot never takes over: it only does what you ask, plus small routine jobs you can switch off on the Copilot tab "
              "(lights, signs, setting the squawk from your clearance).", "note")]

    # ---- 6 voice commands
    s += [PageBreak()] + kicker_title("Section 6", "Voice commands")
    s += [P("Hold your push-to-talk button, say the command, and let go. The copilot reads it back and sets it. You can also type the same "
            "words in the box on the Copilot tab. Numbers can be said digit by digit (“two seven zero”) or normally (“eleven thousand”).")]
    s += [table([["Say", "What happens"],
                 ["“gear down” / “gear up”", "Moves the gear lever."],
                 ["“flaps sixteen” / “flaps up”", "Sets that flap position (names from the aircraft’s profile)."],
                 ["“heading two seven zero”", "Sets the heading bug."],
                 ["“climb and maintain one one thousand”", "Sets the autopilot altitude (also “descend to…”, “altitude…”)."],
                 ["“flight level three five zero”", "Sets FL350 in the autopilot altitude."],
                 ["“vertical speed minus one thousand five hundred”", "Sets −1,500 ft/min and V/S mode."],
                 ["“speed two five zero”", "Sets the autopilot speed."],
                 ["“squawk four five two one”", "Sets the transponder."],
                 ["“tune com one standby one two four point three five”", "Sets COM1 or COM2, standby or active."],
                 ["“altimeter two niner niner two” / “QNH one zero one three”", "Sets the altimeter (inHg or hPa). “altimeter standard” sets 29.92."],
                 ["“V one one two five”, “V R…”, “V two…”", "Stores V-speeds for the callouts."],
                 ["“minimums two hundred”", "Sets your minimums for the minimums callout."],
                 ["“autopilot on/off”, “arm approach”, “nav”, “flight level change”", "Autopilot modes."]],
                [2.9 * inch, CW - 2.9 * inch])]
    s += [box("With your AI keys entered, you can also speak naturally (“could you grab the gear?”) and the assistant turns it into "
              "one of these commands.", "tip")]

    # ---- 7 clearances and vatsim
    s += [PageBreak()] + kicker_title("Section 7", "Clearances and VATSIM")
    s += [P("Text clearance (Hoppie PDC)", "h2"),
          P("Many VATSIM delivery controllers accept clearance requests by text. With your Hoppie logon code entered, open the "
            "Clearance tab, check the station (usually the departure airport), add your stand and the ATIS letter, and press "
            "<b>Request clearance</b>. The reply appears under <b>Messages</b>, and SkyBrief picks out the CRAFT items: clearance limit, "
            "route, altitude, frequency and squawk.")]
    s += [P("Voice clearance", "h2"),
          P("No text clearance available? The <b>What to say on frequency</b> card gives you a ready-made script with your callsign "
            "spelled out phonetically and the right ATIS letter.")]
    s += [shot(S("clearance.png"), "The Clearance tab in demo mode.", max_h=3.5 * inch)]
    s += [P("Live ATC and the map", "h2"),
          P("The ATC tab lists controllers along your route; the Map tab draws their airspace and nearby traffic. Both refresh "
            "every 30 seconds while VATSIM is reachable.")]

    # ---- 8 AI
    s += [PageBreak()] + kicker_title("Section 8", "AI features (optional)")
    s += [P("Three extra features use your own keys. Add them in <b>Settings → AI features</b> (or during setup) and press "
            "<b>Test keys</b>. Keys stay on your PC and are never shown again or sent anywhere except to Anthropic and OpenAI.")]
    s += [table([["Feature", "What it does", "Needs"],
                 ["ATC listener", "Listens to VATSIM audio from vPilot, spots calls to your callsign, checks your readback, "
                                  "and can set the squawk, altitude and frequency after a correct readback.", "Both keys"],
                 ["Flight assistant", "Ask anything about your flight by voice or text (“how’s my fuel?”, “what’s the arrival weather?”).", "Anthropic"],
                 ["Natural voice", "A more natural copilot voice instead of the Windows voice.", "OpenAI"]],
                [1.35 * inch, CW - 2.4 * inch, 1.05 * inch])]
    s += [P("Getting keys", "h2")]
    s += steps(["Anthropic: sign in at <b>console.anthropic.com</b>, add a small amount of credit, and create an API key.",
                "OpenAI: sign in at <b>platform.openai.com</b>, add credit, and create an API key.",
                "Paste each key into SkyBrief and press <b>Test keys</b>. Settings shows an estimate of what you’ve used."])
    s += [box("To hear ATC, the listener needs vPilot’s audio to play through your PC (it listens to what your speakers or headset "
              "are playing). It stays quiet while the copilot is talking.", "note")]

    # ---- 9 logbook
    s += [PageBreak()] + kicker_title("Section 9", "Logbook and landing grades")
    s += [P("Every flight is recorded from takeoff to landing: route, time, fuel used, the ATC you tuned on VATSIM, warnings, and a "
            "track for the replay. At touchdown SkyBrief finds the runway you landed on and measures your landing.")]
    s += [shot(S("logbook.png"), "A flight in the Logbook: the track, the landing card, and events.", max_h=3.4 * inch)]
    s += [table([["Part of the grade", "Weight", "Best score"],
                 ["Touchdown rate", "40%", "100 fpm or softer"],
                 ["Touchdown point", "25%", "800 to 2,500 ft past the threshold"],
                 ["Centerline", "20%", "Within 10 ft"],
                 ["Stable approach", "15%", "Stable at the stable-approach gate"]],
                [2.1 * inch, 0.9 * inch, CW - 3.0 * inch])]
    s += [Spacer(1, 6), P("Grades run A+, A, A−, B+, B, B−, C+, C, C−, D and F. If the runway can’t be found (no internet the first "
                          "time, or an unusual airport), the grade uses only what was measured.", "small")]

    # ---- 10 troubleshooting
    s += [PageBreak()] + kicker_title("Section 10", "Troubleshooting")
    s += [P("Start here: <b>Settings → Check my setup</b>. It checks SimBrief, the MSFS connection, the MSFS add-ons, VATSIM, Hoppie, "
            "the voice, push-to-talk, your microphone, AI keys, file saving and updates, and shows a fix for anything that’s off. "
            "Problems are listed first.")]
    s += [shot(S("check.png"), "Check my setup. On this test PC there’s no microphone, so that shows as a problem.", max_h=3.6 * inch)]
    s += [CondPageBreak(3 * inch), P("Common problems", "h2")]
    s += [table([["Problem", "Fix"],
                 ["“Windows protected your PC”", "Click <b>More info → Run anyway</b>. SkyBrief is new and not yet code-signed."],
                 ["The Sim light stays grey", "Load into a flight (the main menu doesn’t count). Then check <b>Check my setup</b>."],
                 ["“Couldn’t find your SimBrief plan”", "Check the username or Pilot ID in Settings, and that you’ve made at least one plan."],
                 ["SkyBrief isn’t on the EFB", "Settings → Inside MSFS → <b>Add or update in MSFS</b>, then restart MSFS."],
                 ["The EFB says it can’t reach SkyBrief", "Start SkyBrief (Start menu). Tick <b>Start SkyBrief with MSFS</b> so it starts by itself."],
                 ["Push-to-talk does nothing", "Set the button again on the Copilot tab, and check the microphone choice. "
                                               "The first use downloads a 40 MB speech model."],
                 ["No copilot voice", "Check <b>Copilot voice</b> is on in Settings, and that Windows has a voice installed "
                                      "(Settings → Time & language → Speech)."],
                 ["“exe.xml looks damaged”", "Another add-on broke MSFS’s start list. Rename exe.xml in your MSFS folder and press the button again."],
                 ["AI features say a key is wrong", "Paste the key again with no spaces, press <b>Test keys</b>, and check the account has credit."],
                 ["No internet", "SkyBrief still starts and flies. Weather, VATSIM, Hoppie and runway data come back when you’re online."]],
                [2.15 * inch, CW - 2.15 * inch])]
    s += [P("Still stuck?", "h2"),
          P("Use <b>Settings → Report a problem</b>. It sends your note with the end of SkyBrief’s log; keys, codes and passwords are "
            "removed first, and no account is needed. <b>Open log folder</b> shows the log if you want to look yourself. "
            "You can also ask on the SkyBrief Discord.")]

    # ---- 11 results
    s += [PageBreak()] + kicker_title("Section 11", "Test results")
    total_runs = sum(r["runs"] for r in results)
    total_pass = sum(r["passed"] for r in results)
    s += [P(f"Before this release, every part of SkyBrief was run <b>90 times</b> with varied inputs (random flights, odd data, "
            f"damaged files, bad requests) and checked against an independent correct answer. "
            f"<b>{total_pass:,} of {total_runs:,} runs passed</b> across {len(results)} systems.")]
    half = (len(results) + 1) // 2
    rows = [["System", "Passed", "System", "Passed"]]
    for i in range(half):
        a = results[i]
        b = results[i + half] if i + half < len(results) else None
        rows.append([a["name"], f'{a["passed"]}/{a["runs"]}', b["name"] if b else "", f'{b["passed"]}/{b["runs"]}' if b else ""])
    t = table(rows, [CW / 2 - 0.7 * inch, 0.7 * inch, CW / 2 - 0.7 * inch, 0.7 * inch], bold_cols=(0, 2))
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("LINEBEFORE", (2, 0), (2, -1), 0.5, LINE),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    s += [t]
    s += [P("Bugs found and fixed by these runs", "h2")]
    s += [table([["Bug", "Fixed"],
                 ["US visibility like “1 1/2SM” read as ½ mile; “P6SM” and AUTO cloud groups (“OVC004///”) ignored", "Weather decoded correctly"],
                 ["Calls to Delta flights missed (“delta” read as the letter D); “twelve thirty four” style flight numbers missed", "Recognized"],
                 ["A call to Qantas 15083 counted as a call to Qantas 1508", "Whole callsigns only"],
                 ["Readbacks like “runway 28L” or “runway 8” marked wrong", "Accepted"],
                 ["Clearances with “DEP FREQ IS …” or “XPDR …” missing the frequency or squawk", "Read correctly"],
                 ["Sim values dropping out while loading or pausing crashed callouts and the logbook", "Last good value held"],
                 ["First flight with no internet: airport lookup crashed the logbook; the map’s airspace failed", "Works offline"],
                 ["A damaged settings file stopped SkyBrief from starting; bad values could break it", "Recovered and type-checked"],
                 ["A damaged update download or odd server reply could stop SkyBrief from starting", "Never installs, always starts"],
                 ["A damaged exe.xml from another add-on crashed auto-start", "Left alone with a clear message"],
                 ["Unexpected requests caused server errors in the app and on the website", "Clear error messages instead"],
                 ["Checklist phases in lowercase silently became Preflight; item names with dashes split wrongly", "Kept as written"]],
                [CW - 1.9 * inch, 1.9 * inch])]
    s += [box("Not yet tested here: the Windows installer itself, a real MSFS 2024 session, and real VATSIM, SimBrief and AI "
              "services. Those need a Windows PC with the sim. The first test flight on your own PC is the final check.", "warn")]
    doc.build(s)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", required=True)
    ap.add_argument("--results", nargs="+", required=True)
    ap.add_argument("--out", default="docs/SkyBrief-Setup-Packet.pdf")
    a = ap.parse_args()
    res = []
    for f in a.results:
        d = json.load(open(f))
        res += d if isinstance(d, list) else [d]
    build(a.out, a.shots, res)
    print("wrote", a.out)
