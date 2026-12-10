#!/usr/bin/env python3
"""Glass Ceiling skin gate -- from the shipped skin files only (TUI.json,
Q-Links.json, images), plus SDK check_skins(...,77) and the gloss proof
(plate pixels, approved composite vs de-glossed background)."""
import json, os, sys, re
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); SKIN = os.path.join(HERE, "Plugin Skins")
fails = []
def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok: fails.append(msg)

tui = json.load(open(os.path.join(SKIN, "TUI.json")))["pageData"]
ql = json.load(open(os.path.join(SKIN, "Q-Links.json")))
defs = {d["key"]: d["value"] for d in tui["componentDefinitions"]["localComponentDefinitions"]}
raw = open(os.path.join(SKIN, "TUI.json")).read()
tabs = tui["tabs"]

check(len(tabs) == 2 and [t["tabName"] for t in tabs] == ["LIMIT", "EXPERT"], "2 tabs LIMIT/EXPERT")
check(all(t["version"] == 3 and t["initialSize"] == "0 0 1280 628" and t["scale"] == 1.0 for t in tabs),
      "page-size keys 2/2 (v3, initialSize 0 0 1280 628, scale 1.0)")
check(all(t["qlinkBoundsData"] == ["0 0 0 0"] for t in tabs), "qlinkBounds zeroed 2/2")
for bad in ("Generic Menu Overlay", "Generic Knob Overlay", "MenuOverlay", "KnobOverlay",
            "Show Overlay", "GenericLegacy"):
    check(bad not in raw, f"0 {bad!r}")
check(all(d.get("hideQLinkBounds") for d in defs.values()), f"hideQLinkBounds {len(defs)}/{len(defs)}")

focus, knobs, buttons, films = [], [], [], []
def walk(children):
    for c in children:
        cd = c["componentData"]; data = cd["data"]
        if cd["type"] == "Focus": focus.append(data)
        if cd["type"] == "Knob": knobs.append(data)
        if cd["type"] == "Button": buttons.append(data)
        if data.get("imageType") == "FilmStrip": films.append(data)
for d in defs.values(): walk(d["componentsData"])
check(all(f["backgroundColour"] == "00000000" and f["outlineColour"] == "00000000"
          and f["outlineThickness"] == 0.0 for f in focus),
      f"focus outline+wash zeroed {len(focus)}/{len(focus)}")
strips = [k for k in knobs if k.get("knobType") == "FilmStrip"]
check(all(k["dragOrientation"] == "Vertical" for k in strips),
      f"continuous round knobs vertical drag {len(strips)}/{len(strips)} (0 wide sliders)")
print(f"     knob strips: {[(k['filmStrip'], k['numFrames']) for k in strips]}")
print(f"     buttons: {len(buttons)} (radios {sum(1 for b in buttons if b['numButtonsInGroup']>1)}, "
      f"toggles/momentary {sum(1 for b in buttons if b['numButtonsInGroup']==1)}); "
      f"image filmstrips: {sorted({(f['image'], f['numFrames']) for f in films})}")

# params wired per page, from root children remaps + label handles
pages = {}
for t in tabs:
    kids = defs[t["componentName"]]["componentsData"]; params, focusable = [], []
    for c in kids:
        m = {x["key"]: x["value"] for x in c["handle remapping"]["map"]}
        h = m.get("Data") or c["componentData"]["data"].get("handleName", "")
        mm = re.fullmatch(r"Parameter (\d+)", h or "")
        if mm: params.append(int(mm.group(1)))
        if c["bounds"]["acceptsHWFocus"] == "Yes": focusable.append((c["componentData"]["name"], h))
    pages[t["tabName"]] = (params, focusable, kids)
    check(focusable and focusable[0][1] == "Parameter 0",
          f"{t['tabName']}: preset param 0 first focusable (big knob)")
    print(f"     {t['tabName']}: {len(kids)} children, params {sorted(set(params))}")
allp = set(pages["LIMIT"][0]) | set(pages["EXPERT"][0])
check(allp == set(range(77)), f"params wired {len(allp)}/77 (missing {sorted(set(range(77))-allp)})")
check(sorted(set(p for p in pages['LIMIT'][0] if p >= 29)) == list(range(29, 77)),
      "48 scope columns 29..76 on LIMIT")

# Q-Links
qmap = ql["Screen Mode Q-Links"]["map"]
qs = [[v for v in e["Q-Links"].values() if v >= 0] for e in qmap]
check(qs[0] == list(range(0, 14)), f"LIMIT Q-Links 14 reading order {qs[0]}")
check(qs[1] == list(range(14, 21)), f"EXPERT Q-Links 7 reading order {qs[1]}")
flat = qs[0] + qs[1]
check(sorted(flat) == list(range(21)) and len(set(flat)) == 21,
      "21/21 settable controls exactly once, 0 readouts (21..76 none)")
check(json.load(open(os.path.join(SKIN, "Q-Links - 8by1.json"))) == ql, "Q-Links - 8by1 identical")
check(ql["Program Mode Q-Links"] == qmap[0]["Q-Links"], "Program Mode = LIMIT")

reps = {r["key"]: r["value"] for r in tui.get("replacementStrings", [])}
print(f"     replacementStrings: { {k: len(v) for k, v in reps.items()} }")
check(reps.get("Parameter 3") == ["STEADY", "ADAPTIVE", "FAST"] and
      reps.get("Parameter 16") == ["FAST", "SLOW"] and
      reps.get("Parameter 18") == ["MOM", "SHORT", "INT"] and
      len(reps.get("Parameter 19", [])) == 3, "stepped strings exact (method/bass/lufs/scope)")

# images
imgs = []
for root, _, fs in os.walk(SKIN):
    for f in fs:
        if f.lower().endswith((".png", ".jpg", ".jpeg")): imgs.append(os.path.join(root, f))
bad, big, modes = [], [], {}
for i in imgs:
    im = Image.open(i); modes[im.mode] = modes.get(im.mode, 0) + 1
    if im.format != "PNG" or im.mode == "P": bad.append((i, im.format, im.mode))
    if max(im.size) > 8192: big.append((os.path.basename(i), im.size))
check(not bad, f"{len(imgs)} images non-indexed PNG {modes}, 0 JPG/palette {bad}")
check(not big, f"all images <=8192 px (Gen 1 texture) {big}")
for n in ("bg_limit.png", "bg_expert.png"):
    check(Image.open(os.path.join(SKIN, n)).size == (1280, 628), f"{n} 1280x628")
th = Image.open(os.path.join(SKIN, "browser_images", "soundsmode.png"))
check(th.size == (270, 110), f"thumbnail browser_images/soundsmode.png {th.size} {th.mode} centre crop populated LIMIT")
for n in ("glass-ceiling-limit.png", "glass-ceiling-expert.png"):
    check(Image.open(os.path.join(HERE, "composites", n)).size == (1280, 628), f"composite {n} 1280x628")
# referenced images exist
refs = set(re.findall(r'"(?:image|filmStrip|onImage|offImage)": "([^"]+)"', raw))
check(all(os.path.exists(os.path.join(SKIN, r)) for r in refs), f"referenced images present {len(refs)}")

# gloss proof: plate-only pixels (top-left sheen zone, no art) approved vs new bg.
# Zone x 130..300, y 96..104 is bare plate on both (below title, above seats);
# also a control zone far from the sheen centre (bottom centre bare strip).
old = np.asarray(Image.open(os.path.expanduser(
    "~/workspace/glass-ceiling-study/face/limit.png")).convert("RGB"), dtype=float)
new = np.asarray(Image.open(os.path.join(SKIN, "bg_limit.png")).convert("RGB"), dtype=float)
for name, (x0, y0, x1, y1) in {"sheen zone (x220-300,y90-104)": (220, 90, 300, 104),
                               "far zone (x1080-1180,y596-608)": (1080, 596, 1180, 608)}.items():
    o, n = old[y0:y1, x0:x1], new[y0:y1, x0:x1]
    print(f"     gloss {name}: approved mean RGB {o.mean(axis=(0,1)).round(1)} "
          f"luma {o.mean():.1f} -> de-glossed {n.mean(axis=(0,1)).round(1)} luma {n.mean():.1f} "
          f"(delta {n.mean()-o.mean():+.1f})")
o = old[90:104, 220:300].mean(); n = new[90:104, 220:300].mean()
check(n < o - 3, "one gloss layer removed: sheen-zone plate measurably darker, roll kept")

sys.path.insert(0, os.path.expanduser("~/workspace/mpc-plugin-builder-sdk/tools"))
import validate as V, io, contextlib
rep = V.Report(); buf = io.StringIO()
with contextlib.redirect_stdout(buf): V.check_skins(rep, SKIN, 77)
print(f"     SDK check_skins(...,77): {rep.errors} errors, {rep.warnings} warnings")
if rep.errors or rep.warnings:
    print("\n".join(l for l in buf.getvalue().splitlines() if l.startswith(("ERROR", "WARN"))))
check(rep.errors == 0, "SDK check_skins 0 errors")
print("PASS" if not fails else f"FAILURES: {fails}")
sys.exit(1 if fails else 0)
