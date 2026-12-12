"""Checklists: built-in lists per aircraft, your own edits, and tick state for the current flight.

Built-in files live in checklists/*.json. Your edits are saved separately in
data/checklists/, so app updates never overwrite them.

Text format used by the editor:

    ## Cockpit safety check | PREFLIGHT
    Battery - ON
    Windshield heat - ON
"""
import glob
import json
import os
import re

import copilot

import paths

BUILTIN = paths.res("checklists")
USER = paths.data("checklists")

ticks = {}  # (checklist id, list index, item index) -> True


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def all_checklists():
    out = {}
    for path in glob.glob(os.path.join(BUILTIN, "*.json")):
        cid = os.path.splitext(os.path.basename(path))[0]
        out[cid] = dict(_read(path), id=cid, edited=False)
    for path in glob.glob(os.path.join(USER, "*.json")):
        cid = os.path.splitext(os.path.basename(path))[0]
        out[cid] = dict(_read(path), id=cid, edited=True)
    return out


def find_for(aircraft_title="", aircraft_type=""):
    t, typ = (aircraft_title or "").lower(), (aircraft_type or "").upper()
    for c in all_checklists().values():
        for m in c.get("match", []):
            if (m.lower() in t and t) or (m.upper() == typ and typ):
                return c
    return None


def current(aircraft_title, aircraft_type):
    c = find_for(aircraft_title, aircraft_type)
    phase = copilot._state["phase"]
    if not c:
        return {"checklist": None, "phase": phase}
    lists = []
    for i, lst in enumerate(c["lists"]):
        items = [{"item": it[0], "state": it[1], "done": ticks.get((c["id"], i, j), False)}
                 for j, it in enumerate(lst["items"])]
        lists.append({"index": i, "name": lst["name"], "phase": lst["phase"], "items": items,
                      "complete": all(x["done"] for x in items)})
    return {"checklist": {"id": c["id"], "aircraft": c["aircraft"], "edited": c["edited"],
                          "draft": "draft" in c.get("source", "").lower()},
            "phase": phase, "lists": lists}


def tick(cid, li, ii, done):
    if done:
        ticks[(cid, li, ii)] = True
    else:
        ticks.pop((cid, li, ii), None)


def reset_ticks():
    ticks.clear()


def to_text(cid):
    c = all_checklists()[cid]
    lines = []
    for lst in c["lists"]:
        lines.append(f"## {lst['name']} | {lst['phase']}")
        lines += [f"{a} - {b}" for a, b in lst["items"]]
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def from_text(text):
    lists, cur = [], None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("##"):
            head = line[2:].strip()
            name, sep, last = head.rpartition("|")
            word = last.strip()
            if sep and word.upper() in copilot.PHASES:
                phase, head = word.upper(), name.strip()
            elif sep and re.fullmatch(r"[A-Z_]{4,}", word):
                raise ValueError(f"Unknown phase '{word}'. Use one of: {', '.join(copilot.PHASES)}")
            else:
                phase = "PREFLIGHT"
            cur = {"phase": phase, "name": head or "Checklist", "items": []}
            lists.append(cur)
            continue
        if cur is None:
            raise ValueError("Start with a list heading, like: ## Before start | PREFLIGHT")
        item, sep, state = line.rpartition(" - ")
        if not sep:
            item, state = state, ""
        cur["items"].append([item.strip(), state.strip() or "CHECKED"])
    if not lists:
        raise ValueError("The checklist is empty.")
    return lists


def save_text(cid, text, aircraft=None, match=None):
    lists = from_text(text)
    base = all_checklists().get(cid, {})
    data = {"aircraft": aircraft or base.get("aircraft", cid), "match": match or base.get("match", []),
            "source": "Edited in SkyBrief", "version": base.get("version", 1), "lists": lists}
    os.makedirs(USER, exist_ok=True)
    with open(os.path.join(USER, os.path.basename(cid) + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    reset_ticks()


def revert(cid):
    path = os.path.join(USER, os.path.basename(cid) + ".json")
    if os.path.exists(path):
        os.remove(path)
    reset_ticks()
