"""Install SkyBrief's in-sim parts and set up auto-start with MSFS 2024.

    python msfs_setup.py build-panel       compile the toolbar panel (developers, needs the MSFS 2024 SDK)
    python msfs_setup.py install           copy the toolbar panel and EFB app into your Community folder
    python msfs_setup.py autostart on|off  start SkyBrief whenever MSFS 2024 starts
    python msfs_setup.py status            show what was found
The installed app does the same from Settings → Inside MSFS.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

import paths

ROOT = paths.APP_DIR
PANEL = paths.res("msfs", "skybrief-ingamepanel")
EFB_DIST = paths.res("msfs", "skybrief-efb")  # plain JS, no build step
VERSION = "0.2.0"


# --- finding MSFS 2024 -----------------------------------------------------------
def config_dirs():
    """Folders holding UserCfg.opt and exe.xml: MS Store/Xbox app first, then Steam."""
    out = []
    local, roaming = os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")
    store = os.path.join(local, "Packages", "Microsoft.Limitless_8wekyb3d8bbwe", "LocalCache")
    steam = os.path.join(roaming, "Microsoft Flight Simulator 2024")
    for d in (store, steam):
        if os.path.isfile(os.path.join(d, "UserCfg.opt")):
            out.append(d)
    return out


def community_folder():
    for d in config_dirs():
        with open(os.path.join(d, "UserCfg.opt"), encoding="utf-8", errors="replace") as f:
            m = re.search(r'^\s*InstalledPackagesPath\s+"([^"]+)"', f.read(), re.M)
        if m:
            path = os.path.join(m.group(1), "Community")
            if os.path.isdir(path):
                return path
    return None


def package_tool():
    candidates = [os.environ.get(k) for k in ("MSFS2024_SDK", "MSFS_SDK")]
    candidates += [r"C:\MSFS 2024 SDK", r"C:\MSFS SDK"]
    for base in filter(None, candidates):
        exe = os.path.join(base, "Tools", "bin", "fspackagetool.exe")
        if os.path.isfile(exe):
            return exe
    return None


# --- panel -------------------------------------------------------------------------
def build_panel():
    tool = package_tool()
    if not tool:
        sys.exit("Couldn't find the MSFS 2024 SDK (fspackagetool.exe). Install it from Developer Mode > Help > SDK, "
                 "then run this again. See msfs/SETUP.md.")
    build = os.path.join(PANEL, "Build")
    for old in glob.glob(os.path.join(build, "Packages")) + glob.glob(os.path.join(build, "_PackageInt")):
        shutil.rmtree(old, ignore_errors=True)
    print("Compiling the toolbar panel with", tool)
    subprocess.call([tool, os.path.join(build, "skybrief-ingamepanel.xml"), "-nomirroring"], cwd=build)
    spb = None
    for _ in range(120):  # the package tool can finish in the background
        found = glob.glob(os.path.join(build, "**", "*.spb"), recursive=True)
        if found:
            spb = found[0]
            break
        time.sleep(1)
    if not spb:
        sys.exit("The package tool didn't produce a .spb file. Check its window for errors.")
    os.makedirs(os.path.join(PANEL, "InGamePanels"), exist_ok=True)
    shutil.copy2(spb, os.path.join(PANEL, "InGamePanels", "InGamePanel_SkyBriefPanel.spb"))
    print("Built:", os.path.join(PANEL, "InGamePanels", "InGamePanel_SkyBriefPanel.spb"))


class SetupError(Exception):
    pass


def write_manifest_and_layout(pkg_dir, title, content_type="MISC"):
    manifest = {
        "dependencies": [], "content_type": content_type, "title": title, "manufacturer": "",
        "creator": "SkyBrief", "package_version": VERSION, "minimum_game_version": "1.0.0",
        "release_notes": {"neutral": {"LastUpdate": "", "OlderHistory": ""}},
    }
    with open(os.path.join(pkg_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    content = []
    for dirpath, dirnames, files in os.walk(pkg_dir):
        rel_dir = os.path.relpath(dirpath, pkg_dir)
        if rel_dir.split(os.sep)[0] == "Build":
            continue
        for name in files:
            rel = os.path.normpath(os.path.join(rel_dir, name)).replace("\\", "/")
            if rel in ("layout.json", "manifest.json"):
                continue
            full = os.path.join(dirpath, name)
            st = os.stat(full)
            content.append({"path": rel, "size": st.st_size,
                            "date": int(st.st_mtime * 10_000_000) + 116444736000000000})  # Windows FILETIME
    with open(os.path.join(pkg_dir, "layout.json"), "w", encoding="utf-8") as f:
        json.dump({"content": sorted(content, key=lambda c: c["path"])}, f, indent=2)


def copy_package(src, name, community, title):
    """Copies a package into Community, then writes its manifest.json and layout.json there."""
    dest = os.path.join(community, name)
    if os.path.exists(dest):
        shutil.rmtree(dest)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("Build", "_PackageInt", "node_modules", "layout.json", "manifest.json"))
    write_manifest_and_layout(dest, title)
    print("Installed", name, "->", dest)
    return dest


def install():
    """Installs the EFB app, and the toolbar panel if it has been compiled. Returns a list of what was done."""
    community = community_folder()
    if not community:
        raise SetupError("Couldn't find your MSFS 2024 Community folder. Start MSFS 2024 once, then try again.")
    done = []
    copy_package(EFB_DIST, "skybrief-efb", community, "SkyBrief EFB app")
    done.append("EFB app")
    spb = os.path.join(PANEL, "InGamePanels", "InGamePanel_SkyBriefPanel.spb")
    if not os.path.isfile(spb) and not paths.FROZEN and package_tool():
        build_panel()
    if os.path.isfile(spb):
        copy_package(PANEL, "skybrief-ingamepanel", community, "SkyBrief toolbar panel")
        done.append("toolbar panel")
    else:
        print("Toolbar panel isn't compiled yet (needs the MSFS 2024 SDK once; see msfs/SETUP.md). Installed the EFB app only.")
    print("Done. Restart MSFS 2024 to see SkyBrief.")
    return done


# --- auto-start via exe.xml ---------------------------------------------------------
ADDON_NAME = "SkyBrief"


def _launch_cmd():
    if paths.FROZEN:
        return sys.executable, ""
    pyw = os.path.join(ROOT, ".venv", "Scripts", "pythonw.exe")
    if not os.path.isfile(pyw):
        pyw = shutil.which("pythonw") or sys.executable.replace("python.exe", "pythonw.exe")
    return pyw, f'"{os.path.join(ROOT, "app.py")}"'


def autostart(enable):
    dirs = config_dirs()
    if not dirs:
        raise SetupError("Couldn't find MSFS 2024's settings folder. Start MSFS 2024 once, then try again.")
    damaged = []
    for d in dirs:
        path = os.path.join(d, "exe.xml")
        if os.path.isfile(path):
            try:
                tree = ET.parse(path)
            except ET.ParseError:
                damaged.append(path)   # leave someone else's broken file alone
                continue
            shutil.copy2(path, path + ".skybrief-backup")
            doc = tree.getroot()
        else:
            doc = ET.Element("SimBase.Document", {"Type": "Launch", "version": "1,0"})
            ET.SubElement(doc, "Descr").text = "Launch"
            ET.SubElement(doc, "Filename").text = "exe.xml"
            ET.SubElement(doc, "Disabled").text = "False"
            ET.SubElement(doc, "Launch.ManualLoad").text = "False"
            tree = ET.ElementTree(doc)
        for addon in doc.findall("Launch.Addon"):
            if (addon.findtext("Name") or "") == ADDON_NAME:
                doc.remove(addon)
        if enable:
            exe, args = _launch_cmd()
            addon = ET.SubElement(doc, "Launch.Addon")
            ET.SubElement(addon, "Name").text = ADDON_NAME
            ET.SubElement(addon, "Disabled").text = "False"
            ET.SubElement(addon, "Path").text = exe
            if args:
                ET.SubElement(addon, "CommandLine").text = args
        ET.indent(tree, "  ")
        tree.write(path, encoding="utf-8", xml_declaration=True)
        print(("Enabled" if enable else "Removed"), "auto-start in", path)
    if damaged:
        raise SetupError("MSFS's add-on start list (exe.xml) looks damaged, so SkyBrief left it alone: "
                         + "; ".join(damaged) + ". Another add-on may have broken it. Rename it and try again.")
    return True


def autostart_enabled():
    for d in config_dirs():
        path = os.path.join(d, "exe.xml")
        if os.path.isfile(path):
            try:
                if any((a.findtext("Name") or "") == ADDON_NAME for a in ET.parse(path).getroot().findall("Launch.Addon")):
                    return True
            except ET.ParseError:
                pass
    return False


def status():
    community = community_folder()
    return {"msfs_found": bool(config_dirs()), "community": community,
            "panel_compiled": os.path.isfile(os.path.join(PANEL, "InGamePanels", "InGamePanel_SkyBriefPanel.spb")),
            "efb_installed": bool(community and os.path.isdir(os.path.join(community, "skybrief-efb"))),
            "panel_installed": bool(community and os.path.isdir(os.path.join(community, "skybrief-ingamepanel"))),
            "autostart": autostart_enabled(), "sdk": package_tool()}


def main(argv):
    cmd = argv[0] if argv else "status"
    try:
        if cmd == "build-panel":
            build_panel()
        elif cmd == "install":
            install()
        elif cmd == "autostart":
            autostart(len(argv) < 2 or argv[1].lower() != "off")
        else:
            for k, v in status().items():
                print(f"{k}: {v}")
    except SetupError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main(sys.argv[1:])
