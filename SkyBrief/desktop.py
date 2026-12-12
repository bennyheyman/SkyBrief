"""SkyBrief's own desktop window (pywebview, using the Microsoft Edge WebView2 built into Windows 10/11).

The screens are the same ones the browser and the MSFS tablet show; this just gives them a proper app window.
Closing the window hides SkyBrief to the tray (it keeps running for the MSFS tablet and the copilot);
Quit in the tray menu closes it for good. Without the tray, closing the window quits.
"""
import logging
import os

import paths

_win = {"w": None, "tray": False, "quitting": False}


def available():
    try:
        import webview  # noqa: F401
        return True
    except Exception:
        return False


def show():
    """Bring the window back (from the tray, or when SkyBrief is started a second time)."""
    w = _win["w"]
    if not w:
        return False
    try:
        w.show()
        w.restore()
        w.on_top = True      # pop to the front, then behave normally
        w.on_top = False
        return True
    except Exception:
        logging.warning("Couldn't show the window", exc_info=True)
        return False


def quit_app():
    _win["quitting"] = True
    w = _win["w"]
    try:
        if w:
            w.destroy()
    except Exception:
        pass
    os._exit(0)


def run(url, tray_running=False):
    """Open the window and run the window loop on this (main) thread. Returns when the window loop ends."""
    import webview
    _win["tray"] = tray_running
    try:
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True   # Twitch, SimBrief, etc. open in your browser
    except Exception:
        pass
    w = webview.create_window("SkyBrief", url, width=1360, height=880, min_size=(860, 580),
                              background_color="#0b0f14", text_select=True)
    _win["w"] = w

    def on_closing():
        if _win["tray"] and not _win["quitting"]:
            w.hide()                 # keep running in the tray for the MSFS tablet and the copilot
            return False             # cancel the close
        return True
    w.events.closing += on_closing
    store = os.path.join(paths.DATA, "window")
    os.makedirs(store, exist_ok=True)
    webview.start(gui="edgechromium" if os.name == "nt" else None, private_mode=False, storage_path=store)
