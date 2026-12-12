# PyInstaller recipe for SkyBrief.exe.  Build on Windows:  pyinstaller packaging/skybrief.spec
# (GitHub Actions does this for you; see .github/workflows/release.yml.)
import os, sys
from PyInstaller.utils.hooks import collect_all

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
datas = [
    (os.path.join(ROOT, "static"), "static"),
    (os.path.join(ROOT, "checklists"), "checklists"),
    (os.path.join(ROOT, "aircraft"), "aircraft"),
    (os.path.join(ROOT, "msfs"), "msfs"),
]
binaries, hiddenimports = [], ["pyttsx3.drivers", "pyttsx3.drivers.sapi5", "comtypes.stream", "waitress", "diagnostics", "demo", "msfs_setup", "desktop", "local_stt", "samples", "clr"]
for pkg in ("vosk", "SimConnect", "pyaudiowpatch", "webrtcvad", "pygame", "pystray", "keyboard", "sounddevice", "webview", "clr_loader", "pythonnet", "faster_whisper", "ctranslate2", "tokenizers", "av"):
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hiddenimports += h
    except Exception:
        pass  # optional on this platform

a = Analysis([os.path.join(ROOT, "app.py")], pathex=[ROOT], binaries=binaries, datas=datas,
             hiddenimports=hiddenimports, excludes=["tkinter", "matplotlib", "IPython"], noarchive=False)
pyz = PYZ(a.pure)
icon = os.path.join(SPECPATH, "skybrief.ico")
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SkyBrief", console=False,
          icon=icon if os.path.exists(icon) else None, version=None)
coll = COLLECT(exe, a.binaries, a.datas, name="SkyBrief")
