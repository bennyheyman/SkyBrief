"""Decode METARs into plain English."""
import re

_WX = {
    "RA": "rain", "SN": "snow", "DZ": "drizzle", "TS": "thunderstorm", "FG": "fog", "BR": "mist",
    "HZ": "haze", "SH": "showers", "FZ": "freezing", "GR": "hail", "GS": "small hail", "PL": "ice pellets",
    "SG": "snow grains", "FU": "smoke", "DU": "dust", "SA": "sand", "VA": "volcanic ash", "SQ": "squalls",
    "BL": "blowing", "MI": "shallow", "BC": "patches of", "VC": "nearby", "UP": "unknown precipitation",
}
_CLOUD = {"FEW": "a few clouds", "SCT": "scattered clouds", "BKN": "broken clouds",
          "OVC": "overcast", "VV": "sky hidden, vertical visibility"}


def _wx_phrase(tok):
    m = re.fullmatch(r"([+-]|VC)?((?:MI|BC|PR|DR|BL|SH|TS|FZ)?)((?:DZ|RA|SN|SG|IC|PL|GR|GS|UP|BR|FG|FU|VA|DU|SA|HZ|PY|PO|SQ|FC|SS|DS)+)", tok)
    if not m:
        return None
    pre, desc, phen = m.groups()
    words = []
    if pre == "+":
        words.append("heavy")
    elif pre == "-":
        words.append("light")
    if desc:
        words.append(_WX.get(desc, desc))
    words += [_WX.get(phen[i:i + 2], phen[i:i + 2]) for i in range(0, len(phen), 2)]
    if pre == "VC":
        words.append("nearby")
    return " ".join(words)


def decode(metar):
    """Return {'summary': str, 'category': VFR/MVFR/IFR/LIFR, 'lines': [...]}."""
    if not metar:
        return {"summary": "No weather report available.", "category": "", "lines": []}
    toks = metar.replace("=", "").split()
    # US mixed visibility comes as two tokens ("1 1/2SM"): join them
    joined = []
    for t in toks:
        if joined and re.fullmatch(r"\d/\dSM", t) and re.fullmatch(r"\d", joined[-1]):
            joined[-1] = joined[-1] + "+" + t
        else:
            joined.append(t)
    toks = joined
    lines, ceiling, vis_sm = [], None, None
    clouds, weather = [], []
    for t in toks:
        if t in ("METAR", "SPECI", "AUTO", "COR", "NOSIG"):
            continue
        if t == "RMK":
            break
        if m := re.fullmatch(r"(VRB|\d{3})(\d{2,3})(?:G(\d{2,3}))?(KT|MPS)", t):
            d, spd, gust, unit = m.groups()
            spd = int(spd)
            u = "knots" if unit == "KT" else "m/s"
            if spd == 0:
                lines.append("Wind: calm")
            else:
                frm = "variable direction" if d == "VRB" else f"from {d}°"
                lines.append(f"Wind: {frm} at {spd} {u}" + (f", gusting {int(gust)}" if gust else ""))
        elif re.fullmatch(r"\d{3}V\d{3}", t):
            lines.append(f"Wind direction changing between {t[:3]}° and {t[4:]}°")
        elif m := re.fullmatch(r"([MP])?(?:(\d+)\+?)?(\d/\d)?SM", t):
            whole = int(m.group(2) or 0)
            frac = m.group(3)
            v = whole + (int(frac[0]) / int(frac[2]) if frac else 0)
            vis_sm = 0 if m.group(1) == "M" else (v + 1 if m.group(1) == "P" else v)
            pre = {"M": "less than ", "P": "more than "}.get(m.group(1) or "", "")
            lines.append(f"Visibility: {pre}{v:g} statute miles")
        elif re.fullmatch(r"\d{4}", t) and vis_sm is None:
            meters = int(t)
            vis_sm = meters / 1609
            lines.append("Visibility: 10 km or more" if meters == 9999 else f"Visibility: {meters} meters")
        elif t == "CAVOK":
            vis_sm = 10
            lines.append("Ceiling and visibility OK: no significant clouds, 10 km+ visibility")
        elif m := re.fullmatch(r"(FEW|SCT|BKN|OVC|VV)(\d{3})(CB|TCU)?(?:///)?", t):
            cov, h, typ = m.groups()
            ft = int(h) * 100
            extra = {" CB": " (thunderstorm clouds)", " TCU": " (towering cumulus)"}.get(f" {typ}", "")
            clouds.append(f"{_CLOUD[cov]} at {ft:,} ft{extra}")
            if cov in ("BKN", "OVC", "VV") and ceiling is None:
                ceiling = ft
        elif t in ("CLR", "SKC", "NSC", "NCD"):
            clouds.append("clear skies")
        elif m := re.fullmatch(r"(M?\d{2})/(M?\d{2})?", t):
            tc = int(m.group(1).replace("M", "-"))
            dp = m.group(2)
            s = f"Temperature: {tc}°C"
            if dp:
                dpc = int(dp.replace("M", "-"))
                s += f", dew point {dpc}°C"
                if tc - dpc <= 2:
                    s += " (close together, so fog or low cloud is possible)"
            lines.append(s)
        elif m := re.fullmatch(r"A(\d{4})", t):
            lines.append(f"Altimeter: {int(m.group(1)) / 100:.2f} inHg")
        elif m := re.fullmatch(r"Q(\d{4})", t):
            lines.append(f"Altimeter: QNH {int(m.group(1))} hPa")
        else:
            p = _wx_phrase(t)
            if p:
                weather.append(p)

    if weather:
        lines.append("Weather: " + ", ".join(weather))
    if clouds:
        lines.append("Clouds: " + "; ".join(clouds))

    if vis_sm is None:
        vis_sm = 10
    c = ceiling if ceiling is not None else 99999
    if c < 500 or vis_sm < 1:
        cat, plain = "LIFR", "Very poor: low cloud or fog. Expect a low-visibility approach."
    elif c < 1000 or vis_sm < 3:
        cat, plain = "IFR", "Poor: you'll need an instrument approach."
    elif c <= 3000 or vis_sm <= 5:
        cat, plain = "MVFR", "Fair: some low cloud or haze."
    else:
        cat, plain = "VFR", "Good flying weather."
    return {"summary": plain, "category": cat, "lines": lines}
