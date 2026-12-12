"""Draws the installer artwork (side banner and header logo) in SkyBrief's colors.
    python packaging/make_installer_art.py      -> packaging/installer-art/*.bmp
"""
import math
import os

import cairocffi as cairo
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "installer-art")
NAVY, NAVY2 = (0x0b / 255, 0x0f / 255, 0x14 / 255), (0x16 / 255, 0x22 / 255, 0x30 / 255)
GREEN, MAG = (0x3e / 255, 0xe0 / 255, 0x7f / 255), (0xff / 255, 0x5c / 255, 0xe6 / 255)
FONT = "Fira Sans"


def _save(surface, name):
    path = os.path.join(OUT, name)
    png = path.replace(".bmp", ".png")
    surface.write_to_png(png)
    Image.open(png).convert("RGB").save(path)      # Inno Setup wants 24-bit BMP
    os.remove(png)
    return path


def banner(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    c = cairo.Context(s)
    k = w / 164.0
    g = cairo.LinearGradient(0, 0, 0, h)
    g.add_color_stop_rgb(0, *NAVY2)
    g.add_color_stop_rgb(1, *NAVY)
    c.set_source(g)
    c.paint()
    # faint chart grid
    c.set_source_rgba(1, 1, 1, 0.045)
    c.set_line_width(1 * k)
    step = 22 * k
    x = 0.0
    while x < w:
        c.move_to(x, 0); c.line_to(x, h); x += step
    y = 0.0
    while y < h:
        c.move_to(0, y); c.line_to(w, y); y += step
    c.stroke()
    # compass-rose ticks around a circle, lower half
    cx, cy, r = w * 0.5, h * 0.70, 58 * k
    c.set_source_rgba(1, 1, 1, 0.10)
    for i in range(36):
        a = math.radians(i * 10)
        l = (9 if i % 9 == 0 else 4) * k
        c.move_to(cx + math.sin(a) * r, cy - math.cos(a) * r)
        c.line_to(cx + math.sin(a) * (r - l), cy - math.cos(a) * (r - l))
    c.set_line_width(1.2 * k)
    c.stroke()
    # magenta flight path from bottom-left up to the top-right, with waypoints
    pts = [(14 * k, h - 26 * k), (52 * k, h * 0.62), (104 * k, h * 0.50), (146 * k, h * 0.30)]
    c.set_source_rgb(*MAG)
    c.set_line_width(2.6 * k)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(*pts[0])
    c.curve_to(pts[0][0] + 20 * k, pts[0][1] - 40 * k, pts[1][0] - 10 * k, pts[1][1] + 10 * k, *pts[1])
    c.curve_to(pts[1][0] + 20 * k, pts[1][1] - 12 * k, pts[2][0] - 18 * k, pts[2][1] + 4 * k, *pts[2])
    c.curve_to(pts[2][0] + 18 * k, pts[2][1] - 6 * k, pts[3][0] - 10 * k, pts[3][1] + 18 * k, *pts[3])
    c.stroke()
    for i, (px, py) in enumerate(pts):
        c.set_source_rgb(*(GREEN if i in (0, len(pts) - 1) else (1, 1, 1)))
        c.arc(px, py, (4.2 if i in (0, len(pts) - 1) else 2.6) * k, 0, 2 * math.pi)
        c.fill()
    # little aircraft at the end of the path
    c.save()
    c.translate(pts[3][0], pts[3][1] - 14 * k)
    c.rotate(math.radians(-35))
    c.scale(k, k)
    c.set_source_rgb(1, 1, 1)
    for poly in ([(0, -9), (1.6, -6), (1.6, -1), (9, 3), (9, 5), (1.6, 3), (1.3, 7), (3.6, 9), (3.6, 10.5), (0, 9.6),
                  (-3.6, 10.5), (-3.6, 9), (-1.3, 7), (-1.6, 3), (-9, 5), (-9, 3), (-1.6, -1), (-1.6, -6)],):
        c.move_to(*poly[0])
        for p in poly[1:]:
            c.line_to(*p)
        c.close_path()
        c.fill()
    c.restore()
    # wordmark
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(27 * k)
    sky = c.text_extents("SKY")
    brief = c.text_extents("BRIEF")
    total = sky[4] + brief[4]
    x0 = (w - total) / 2
    c.move_to(x0, 46 * k); c.set_source_rgb(*GREEN); c.show_text("SKY")
    c.move_to(x0 + sky[4], 46 * k); c.set_source_rgb(*MAG); c.show_text("BRIEF")
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(9.5 * k)
    c.set_source_rgba(1, 1, 1, 0.72)
    for i, line in enumerate(("Your free copilot", "for MSFS 2024")):
        e = c.text_extents(line)
        c.move_to((w - e[4]) / 2, 64 * k + i * 13 * k)
        c.show_text(line)
    return s


def header(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    c = cairo.Context(s)
    c.set_source_rgb(*NAVY)
    c.paint()
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(h * 0.50)
    a, b = c.text_extents("S"), c.text_extents("B")
    x0 = (w - a[4] - b[4]) / 2
    base = h * 0.5 + a[3] / 2
    c.move_to(x0, base); c.set_source_rgb(*GREEN); c.show_text("S")
    c.move_to(x0 + a[4], base); c.set_source_rgb(*MAG); c.show_text("B")
    return s


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    # Inno Setup picks the size that fits the screen's scaling (100%, 150%, 200%)
    for (w, h), (sw, sh), pct in (((164, 314), (55, 55), 100), ((246, 459), (83, 80), 150), ((328, 604), (110, 106), 200)):
        print(_save(banner(w, h), f"wizard-{pct}.bmp"), _save(header(sw, sh), f"header-{pct}.bmp"))
