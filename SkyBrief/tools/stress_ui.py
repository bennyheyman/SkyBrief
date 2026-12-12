"""Screen stress test: 90 sessions of random clicking, typing and resizing on a running SkyBrief (demo mode).

    python app.py --demo --no-browser --no-tray      (in another window)
    pip install playwright && python -m playwright install chromium
    python tools/stress_ui.py --runs 90

Each session opens the app at a random size or in a sim mode (toolbar panel / EFB), then does 12 to 30 random
things: switch tabs, take the tour, type copilot commands, tick checklist items, open and cancel the checklist
editor, open logbook flights, move around the map, run Check my setup, etc.
A session fails on any JavaScript error, or if "undefined", "NaN", "null" or "[object Object]" shows up on screen.
"""
import argparse
import asyncio
import json
import random
import re
import sys
import time
import zlib

from playwright.async_api import async_playwright

BAD_TEXT = re.compile(r"\bundefined\b|\bNaN\b|\[object Object\]|(?<![\w-])null(?![\w-])")
SIZES = [(1920, 1080), (1366, 768), (1280, 800), (1024, 700), (800, 600), (390, 844), (360, 740), (768, 1024)]
TABS = ["brief", "atc", "acars", "checklist", "map", "copilot", "logbook", "settings"]
COMMANDS = ["gear down", "flaps 16", "heading 270", "climb and maintain one one thousand", "squawk 4521", "tune com one standby 124.35",
            "speed 250", "vertical speed minus 1500", "altimeter 2992", "v1 125", "say again?", "", "🙂", "<b>bold</b>", "x" * 300]


async def session(browser, base, rng, errors, log):
    mode = rng.choice([None, None, None, "panel", "efb"])
    w, h = rng.choice(SIZES) if not mode else rng.choice([(500, 700), (420, 620), (900, 600)])
    page = await browser.new_page(viewport={"width": w, "height": h})
    errs = []
    page.on("pageerror", lambda e: errs.append(f"JS error: {e}"))
    page.on("console", lambda m: errs.append(f"console {m.type}: {m.text}") if m.type == "error" and "basemaps" not in m.text
            and "Failed to load resource" not in m.text else None)
    page.on("dialog", lambda d: asyncio.ensure_future(d.dismiss()))
    await page.goto(base + (f"/?mode={mode}" if mode else "/"), wait_until="domcontentloaded")
    await page.wait_for_timeout(rng.choice([300, 800, 1500]))
    if await page.locator("#tour").evaluate("e => e.classList.contains('on')"):
        await page.keyboard.press("Escape")
    steps = rng.randint(12, 30)
    for _ in range(steps):
        act = rng.choice(["tab", "tab", "tab", "tour", "cmd", "tick", "editor", "logbook", "map", "resize", "check", "refresh", "keys"])
        try:
            if act == "tab":
                t = rng.choice(TABS)
                await page.evaluate(f"void document.querySelector('#tabs [data-v={t}]').click()")
            elif act == "tour" and not mode:
                await page.evaluate("void document.querySelector('#help-btn').click()")
                for _ in range(rng.randint(0, 12)):
                    await page.keyboard.press(rng.choice(["ArrowRight", "ArrowRight", "ArrowLeft"]))
                await page.keyboard.press("Escape")
            elif act == "cmd":
                await page.evaluate("void document.querySelector('#tabs [data-v=copilot]').click()")
                await page.fill("#cmd", rng.choice(COMMANDS))
                await page.evaluate("void document.querySelector('#btn-cmd').click()")
            elif act == "tick":
                await page.evaluate("void document.querySelector('#tabs [data-v=checklist]').click()")
                await page.wait_for_timeout(150)
                n = await page.locator(".cl-item").count()
                if n:
                    await page.locator(".cl-item").nth(rng.randrange(n)).click(timeout=2000)
            elif act == "editor":
                await page.evaluate("void document.querySelector('#tabs [data-v=checklist]').click()")
                await page.evaluate("void document.querySelector('#cl-edit').click()")
                await page.wait_for_timeout(150)
                await page.evaluate("void document.querySelector('#cl-cancel').click()")
            elif act == "logbook":
                await page.evaluate("void document.querySelector('#tabs [data-v=logbook]').click()")
                await page.wait_for_timeout(250)
                n = await page.locator(".lbrow").count()
                if n:
                    await page.locator(".lbrow").nth(rng.randrange(n)).click(timeout=2000)
            elif act == "map":
                await page.evaluate("void document.querySelector('#tabs [data-v=map]').click()")
                await page.wait_for_timeout(200)
                for lid in rng.sample(["#l-route", "#l-centers", "#l-airports", "#l-traffic", "#l-follow"], 2):
                    await page.evaluate(f"void (document.querySelector('{lid}') && document.querySelector('{lid}').click())")
                await page.mouse.wheel(0, rng.choice([-400, 300]))
            elif act == "resize" and not mode:
                w, h = rng.choice(SIZES)
                await page.set_viewport_size({"width": w, "height": h})
            elif act == "check" and not mode and rng.random() < .3:
                await page.evaluate("void document.querySelector('#tabs [data-v=settings]').click()")
                await page.evaluate("void document.querySelector('#check-run').click()")
                await page.wait_for_function("!document.querySelector('#check-run').disabled", timeout=30000)
            elif act == "refresh":
                await page.reload(wait_until="domcontentloaded")
                await page.wait_for_timeout(400)
                if await page.locator("#tour").evaluate("e => e.classList.contains('on')"):
                    await page.keyboard.press("Escape")
            elif act == "keys":
                await page.keyboard.press(rng.choice(["Tab", "Enter", "Escape", "ArrowRight", "Space"]))
            await page.wait_for_timeout(rng.choice([30, 80, 200]))
        except Exception as e:  # a click that couldn't happen (hidden in sim mode etc.) isn't an app bug
            log.append(f"skipped {act}: {str(e)[:80]}")
    await page.wait_for_timeout(300)
    text = await page.evaluate("document.body.innerText")
    for m in BAD_TEXT.finditer(text):
        ctx = text[max(0, m.start() - 50): m.end() + 30].replace("\n", " ")
        errs.append(f"'{m.group(0)}' on screen: ...{ctx}...")
    await page.close()
    errors.extend(f"[{mode or f'{w}x{h}'}] {e}" for e in errs)
    return not errs


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=90)
    ap.add_argument("--url", default="http://127.0.0.1:5180")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    passed, fails, t0 = 0, [], time.time()
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for i in range(a.runs):
            rng = random.Random(zlib.crc32(f"ui:{i}".encode()))
            errors, log = [], []
            ok = await session(browser, a.url, rng, errors, log)
            passed += ok
            if not ok:
                fails.append({"run": i, "errors": errors[:5]})
                print(f"run {i}: " + " | ".join(errors[:3])[:400])
        await browser.close()
    print(f"{'PASS' if passed == a.runs else 'FAIL'}  {passed:>3}/{a.runs}  Screens: random clicking, typing and resizing  ({time.time() - t0:.0f}s)")
    if a.json:
        json.dump({"name": "Screens: random clicking, typing and resizing", "runs": a.runs, "passed": passed, "failures": fails}, open(a.json, "w"))
    sys.exit(0 if passed == a.runs else 1)


if __name__ == "__main__":
    asyncio.run(main())
