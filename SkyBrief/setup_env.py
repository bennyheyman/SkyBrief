"""Installs what SkyBrief needs into .venv (run by start.bat with the .venv Python).

The essentials install first; if they fail, SkyBrief can't run and we say why.
Every optional feature installs on its own, using ready-made packages only, so a package that isn't available
for your Python yet just turns that one feature off instead of stopping everything.
Re-runs automatically when the requirements change; otherwise start-up skips it.
"""
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARKER = os.path.join(HERE, ".venv", "skybrief-setup.json")

CORE = ["flask>=3.0", "requests>=2.31", "waitress>=3.0", "SimConnect>=0.4.26"]
OPTIONAL = [
    ("Windows copilot voice", ["pyttsx3>=2.90"]),
    ("Joystick push-to-talk and sound", ["pygame-ce>=2.5"]),
    ("Offline voice commands", ["vosk>=0.3.45", "sounddevice>=0.4.6", "numpy>=1.26"]),
    ("ATC listener audio", ["PyAudioWPatch>=0.2.12", "numpy>=1.26"]),
    ("ATC listener speech detection (better accuracy)", ["webrtcvad-wheels>=2.0.11"]),
    ("Keyboard push-to-talk", ["keyboard>=0.13.5"]),
    ("Tray icon", ["pystray>=0.19", "Pillow>=10"]),
    ("SkyBrief's own app window (otherwise it opens in your browser)", ["pywebview>=5"]),
    ("Free speech recognition on your PC (ATC listener, voice commands)",
     ["ctranslate2>=4", "tokenizers>=0.15", "av>=11", "huggingface_hub>=0.20", "numpy>=1.26", "@nodeps", "faster-whisper>=1.0"]),
]


SETUP_VERSION = 4   # bump to make everyone's setup run again


def fingerprint():
    return hashlib.sha256(json.dumps([SETUP_VERSION, sys.version, CORE, OPTIONAL]).encode()).hexdigest()[:16]


def pip(args, quiet=True):
    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--prefer-binary"] + (["-q"] if quiet else []) + args
    return subprocess.run(cmd).returncode == 0


def main():
    try:
        with open(MARKER) as f:
            if json.load(f).get("fingerprint") == fingerprint():
                return 0          # already set up for this Python and these requirements
    except (OSError, ValueError):
        pass

    v = sys.version_info
    print(f"Setting up SkyBrief for Python {v.major}.{v.minor}. This takes a minute or two the first time...\n")
    print("Essentials...")
    if not pip(CORE):
        print("\nSkyBrief couldn't install its essentials (see the messages above).")
        print("Check your internet connection and try again. If it keeps failing, install Python 3.13 from python.org,")
        print("delete the .venv folder inside SkyBrief, and run start.bat again.")
        return 1

    off = []
    for name, pkgs in OPTIONAL:
        print(f"{name}...")
        if "@nodeps" in pkgs:      # faster-whisper lists onnxruntime, which it doesn't need here and isn't out for every Python yet
            i = pkgs.index("@nodeps")
            ok = pip(["--only-binary=:all:"] + pkgs[:i]) and pip(["--only-binary=:all:", "--no-deps"] + pkgs[i + 1:])
            if not ok:
                off.append(name)
            continue
        # ready-made packages first; if one isn't, allow building the small pure-Python ones (vosk needs "srt")
        if not pip(["--only-binary=:all:"] + pkgs) and not pip(["--only-binary=numpy,pygame-ce,PyAudioWPatch,Pillow,webrtcvad-wheels,pythonnet,cffi"] + pkgs):
            off.append(name)

    with open(MARKER, "w") as f:
        json.dump({"fingerprint": fingerprint(), "python": sys.version, "off": off}, f, indent=1)

    print("\nSkyBrief is set up.")
    if off:
        print("These extras aren't available for your Python version yet, so they're off for now:")
        for n in off:
            print("  -", n)
        print("Everything else works. Settings -> Check my setup shows what's on.")
        if v >= (3, 14):
            print("(They usually catch up within a few months. Python 3.13 from python.org has everything today.)")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
