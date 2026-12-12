"""Where SkyBrief keeps things.

- Running from source (start.bat): everything lives next to the code, as before.
- Installed (SkyBrief.exe): program files are read-only, so your settings, logbook, logs and
  downloads go in %LOCALAPPDATA%\\SkyBrief. Set SKYBRIEF_HOME to use another folder.
"""
import os
import sys

FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
RES_DIR = getattr(sys, "_MEIPASS", APP_DIR)  # bundled, read-only: static, checklists, aircraft, msfs

if os.environ.get("SKYBRIEF_HOME"):
    USER_DIR = os.environ["SKYBRIEF_HOME"]
elif FROZEN:
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    USER_DIR = os.path.join(base, "SkyBrief")
else:
    USER_DIR = APP_DIR

DATA = os.path.join(USER_DIR, "data")
CONFIG = os.path.join(USER_DIR, "config.json")
os.makedirs(DATA, exist_ok=True)


def res(*parts):
    """A bundled, read-only file (part of the app)."""
    return os.path.join(RES_DIR, *parts)


def data(*parts):
    """A file SkyBrief writes (settings, logbook, downloads)."""
    return os.path.join(DATA, *parts)
