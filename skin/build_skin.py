#!/usr/bin/env python3
"""Glass Ceiling MPC v1.0.0 -- production skin generator (skin leg only).

Wallace approved the study face Dec 10 2026, then ordered two changes, both
applied here and nowhere else:
  1. "Remove 1 layer of gloss from face" -- the broad plate sheen term is
     removed in face_art.py (one gloss layer); brushed light roll, knobs,
     glass reflections, lamps, colours kept.
  2. "Real knobs. Knobs main focus -- photographic machined, bigger/hero" --
     hero knobs 144/136/152/144 px -> 192 px, small knobs 100 -> 120 px,
     machined collar + deeper cast shadow seated in the background.
     Scope glass, readouts and every control keep their seats/sizes
     (bottom rule/labels/buttons shift <=10 px; see SKIN-REPORT.md).

Original AC3 Technologies art (face_art.py = approved render_face.py with
the sheen term removed). No third-party branding/art. Contract:
vst/params.json, params 0..76.
TUI shapes: SDK ui-reference / Ominous mockup skin / PQ-1A live columns.
Outputs: Plugin Skins/, composites/, skin-manifest.json
"""
import json, math, os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_art as F
S, W, H = F.S, F.W, F.H
SKIN = os.path.join(HERE, "Plugin Skins")
COMP = os.path.join(HERE, "composites")
CYAN, AMBER, SILK, MUTED, FAINT = F.CYAN, F.AMBER, F.SILK, F.MUTED, F.FAINT
RED = (255, 110, 90)
p, font, text = F.p, F.font, F.text

# ---- preset names: engine leg's presets.json if present, else dynamic ----
PRESETS_JSON = os.path.join(os.path.dirname(HERE), "vst", "presets.json")
PRESET_NAMES = None
if os.path.exists(PRESETS_JSON):
    _d = json.load(open(PRESETS_JSON))
    _l = _d["presets"] if isinstance(_d, dict) else _d
    PRESET_NAMES = [x["name"] if isinstance(x, dict) else str(x) for x in _l]
    assert len(PRESET_NAMES) == 24, len(PRESET_NAMES)
PRESET0 = ("01  " + PRESET_NAMES[0]) if PRESET_NAMES else "01  CLEAN MASTER"

# ------------------------------------------------------------------ TUI
DEFS = {}
def action_q():
    return [{"version": 1, "onAction": "Mouse Down", "handler": "Q-Link",
             "handleName": "Data", "additionalData": ""}]
def defn(children, actions=None, ignore=False):
    side = lambda: {"version": 1, "colour": "0", "image": ""}
    return {"version": 4, "actions": action_q() if actions is None else actions,
            "backgroundData": {"version": 1, "focussed": side(), "unfocussed": side()},
            "ignoreMousePresses": ignore, "disableCoarseDataWheel": False,
            "hideQLinkBounds": True, "componentsData": children}
def entry(name, typ, data, b, focus="No", remap=None, vis="Always", invalid="Show", extra=None):
    bd = {"version": 2, "acceptsHWFocus": focus, "showWhenDataModelInvalid": invalid,
          "whenVisible": vis, "boundsType": "Absolute",
          "bounds": "%d %d %d %d" % tuple(int(round(v)) for v in b),
          "additionalInvalidatingHandles": extra or []}
    return {"version": 2,
            "componentData": {"version": 1, "name": name, "type": typ, "data": data},
            "handle remapping": {"version": 1, "map": [{"key": k, "value": v} for k, v in (remap or [])]},
            "bounds": bd}
def focus_child(w, h):
    return entry("focus", "Focus", {"version": 1, "backgroundColour": "00000000",
                 "outlineColour": "00000000", "backgroundInset": 0.0, "outlineThickness": 0.0},
                 (0, 0, w, h), vis="WhenFocussed")
def tstyle(col, h, just="horizontallyCentred verticallyCentred"):
    return {"version": 1, "font": {"version": 1, "name": "Titillium Web", "style": "SemiBold",
            "height": float(h)}, "colour": col, "justification": just, "case": "Original"}
def argb(c): return "ff%02x%02x%02x" % c[:3]
def placed(name, key, param, b, focus="Yes"):
    return entry(name, key, {"version": 1, "handleName": "Data"}, b, focus=focus,
                 remap=[("Data", f"Parameter {param}")], invalid="Hide")
def value_label(name, param, b, col, h=19, just="horizontallyCentred verticallyCentred"):
    return entry(name, "Label", {"version": 1, "textStyle": tstyle(argb(col), h, just),
                 "type": "Value", "handleName": f"Parameter {param}"}, b)
def image_entry(name, img, b, extra=None):
    return entry(name, "Image", {"version": 2, "imageType": "Regular", "colour": "0",
                 "image": img}, b, invalid="Hide" if extra else "Show", extra=extra)

ART = {}
def save_art(name, img):
    img.save(os.path.join(SKIN, name)); ART[name] = img; return name
def down(im):   # 4x canvas -> design size, Lanczos
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)

# ------------------------------------------------------------------ knobs
def ticks(im, cx, cy, r):
    d = ImageDraw.Draw(im)
    for i in range(11):
        ang = math.radians(-135 + i * 27); major = i in (0, 5, 10)
        r0, r1 = r + 9, r + (19 if major else 15)
        x0, y0 = cx + r0 * math.sin(ang), cy - r0 * math.cos(ang)
        x1, y1 = cx + r1 * math.sin(ang), cy - r1 * math.cos(ang)
        d.line(p(x0, y0 + 1, x1, y1 + 1), fill=(7, 11, 17, 200), width=int((2.4 if major else 1.7) * S))
        d.line(p(x0, y0, x1, y1), fill=(CYAN if i == 5 else (196, 214, 232)) + (235 if major else 175,),
               width=int((2.4 if major else 1.7) * S))

def collar(im, cx, cy, r):
    """Machined dark-chrome collar the hero knob sits in (static, in bg)."""
    pad = 9; n = int((r + pad) * 2 * S)
    a = np.linspace(-(r + pad), r + pad, n, dtype=np.float32)
    X, Y = np.meshgrid(a, a); R = np.sqrt(X ** 2 + Y ** 2); T = np.arctan2(Y, X)
    light = np.cos(T + 2.30)
    lum = 0.42 + 0.38 * light + 0.12 * np.cos(2 * T + 0.9)
    lum = np.where(R > r + 4.2, lum * 0.45, lum)                    # outer falloff
    lum = np.where((R > r + 0.5) & (R <= r + 2.0), 0.13 + 0.06 * light, lum)  # reveal
    lum += np.exp(-(((X + r * .68) ** 2 + (Y + r * .72) ** 2) / (r * .30) ** 2)) * 0.5
    col = np.array([150, 166, 184], np.float32)[None, None, :] * lum[:, :, None]
    alpha = np.clip((r + 6.5 - R) * S / 1.6, 0, 1) * np.clip((R - (r - 3)) * S / 1.6, 0, 1) * 255
    sp = Image.fromarray(np.dstack([np.clip(col, 0, 255), alpha]).astype(np.uint8), "RGBA")
    im.alpha_composite(sp, (int((cx - r - pad) * S), int((cy - r - pad) * S)))

def knob_seat(im, cx, label_y, cy, r, label, seat_w, value_y, label_size=19):
    text(ImageDraw.Draw(im), cx, label_y, label, font("cond_b", label_size), SILK, 2.0)
    ticks(im, cx, cy, r)
    for dx, dy, blur, al in [(6, 13, 7, 230), (2, 5, 2.5, 200)]:  # cast + contact
        m = r + 34; sh = Image.new("RGBA", (2 * m * S, 2 * m * S), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse(p(m - r + dx, m - r + dy, m + r + dx, m + r + dy), fill=(2, 5, 9, al))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur * S)), p(cx - m, cy - m))
    collar(im, cx, cy, r)
    F.value_seat(im, cx, value_y, "", w=seat_w)

KNOB_PAD = 4
def knob_strip(r, pointer, name):
    """Photographic machined knob (face_art.knob_sprite: knurled rim, polished
    chamfer, lathe face, softbox reflections) + glowing inset pointer.
    Frame = exact bounds; frame count capped so strip <= 8192 px (Gen 1)."""
    if name in ART: return name, KNOB_FRAMES[name]
    size = 2 * r + 2 * KNOB_PAD
    frames = min(75, 8192 // size)
    body, pad = F.knob_sprite(r)                          # 4x, pad 10 design px
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    c = r + KNOB_PAD
    for i in range(frames):
        im = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
        im.alpha_composite(body, (int((c - r - pad) * S), int((c - r - pad) * S)))
        ang = math.radians(-135 + 270 * i / (frames - 1))
        x0, y0 = c + r * .40 * math.sin(ang), c - r * .40 * math.cos(ang)
        x1, y1 = c + r * .76 * math.sin(ang), c - r * .76 * math.cos(ang)
        gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).line(p(x0, y0, x1, y1), fill=pointer + (200,), width=int(7 * S))
        im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(3.5 * S)))
        d = ImageDraw.Draw(im)
        d.line(p(x0, y0, x1, y1), fill=(10, 16, 22, 255), width=int(6.4 * S))
        d.line(p(x0, y0, x1, y1), fill=pointer + (255,), width=int(3.6 * S))
        d.line(p(x0, y0, x1, y1), fill=(235, 252, 255, 235), width=int(1.2 * S))
        strip.paste(down(im), (0, i * size))
    KNOB_FRAMES[name] = frames
    return save_art(name, strip), frames
KNOB_FRAMES = {}

def knob_def(r, pointer, tag):
    img, frames = knob_strip(r, pointer, f"knob_{tag}.png")
    size = 2 * r + 2 * KNOB_PAD; nm = f"gcKnob_{tag}"
    if nm not in DEFS:
        DEFS[nm] = defn([focus_child(size, size),
            entry("knob", "Knob", {"version": 3, "knobType": "FilmStrip", "filmStrip": img,
                  "numFrames": frames, "invert": False, "dragOrientation": "Vertical",
                  "handleName": "Data"}, (0, 0, size, size))])
    return nm, size, img, frames

# ------------------------------------------------------------------ buttons
_btn = [0]
def button_sprites(box, label, colour=CYAN, state=None, size=15.5, lamp=True,
                   align="l", pad=6, on_state="ON", off_state="OFF"):
    x0, y0, x1, y1 = box; w, h = int(x1 - x0), int(y1 - y0)
    out = []
    for lit in (True, False):
        im = Image.new("RGBA", ((w + 2 * pad) * S, (h + 2 * pad) * S), (0, 0, 0, 0))
        F.button(im, (pad, pad, pad + w, pad + h), label, lit=lit, colour=colour,
                 state=(on_state if lit else off_state) if state else None,
                 size=size, lamp=lamp, align=align, shadow=False)
        _btn[0] += 1
        out.append(save_art(f"btn{_btn[0]}_{'on' if lit else 'off'}.png", down(im)))
    return out[0], out[1], (x0 - pad, y0 - pad, w + 2 * pad, h + 2 * pad)

def button_def(on, off, bid, n, w, h):
    nm = f"gcBtn_{on[:-4]}_{bid}of{n}"
    DEFS[nm] = defn([focus_child(w, h),
        entry("btn", "Button", {"version": 2, "onImage": on, "offImage": off, "buttonId": bid,
              "numButtonsInGroup": n, "handleName": "Data", "gestureBehaviour": "Instant"},
              (0, 0, w, h))])
    return nm

# ------------------------------------------------------------------ meters
SCOPE = (378, 220, 932, 334)     # grid, unchanged from approved face
def scope_strip():
    """48 GR-history columns share this strip. Frame 0 transparent (idle =
    flat amber ceiling line in bg); fill hangs from the 0 line to the depth,
    bright tip. 65 frames x 114 px = 7410 <= 8192."""
    h = SCOPE[3] - SCOPE[1]; frames = 65; fw = 24
    strip = Image.new("RGBA", (fw, h * frames), (0, 0, 0, 0))
    for i in range(frames):
        v = i / (frames - 1)
        if v <= 0: continue
        im = Image.new("RGBA", (fw * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        depth = max(2.0, v * h)
        for y in range(int(depth * S)):                  # cyan -> amber with depth
            t = y / (h * S)
            col = tuple(int(CYAN[k] + (AMBER[k] - CYAN[k]) * min(1, t * 1.4)) for k in range(3))
            d.line([2 * S, y, (fw - 2) * S, y], fill=col + (150,))
        gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
        tip = tuple(int(CYAN[k] + (AMBER[k] - CYAN[k]) * min(1, v * 1.4)) for k in range(3))
        ImageDraw.Draw(gl).line(p(1, depth, fw - 1, depth), fill=tip + (230,), width=int(3 * S))
        im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(2 * S)))
        ImageDraw.Draw(im).line(p(1, depth, fw - 1, depth), fill=(230, 250, 255, 255), width=int(1.6 * S))
        strip.paste(down(im), (0, i * h))
    return save_art("scope_col.png", strip), frames

def bar_strip(colour, tag):
    w, h, frames = 356, 17, 65
    strip = Image.new("RGBA", (w, h * frames), (0, 0, 0, 0))
    for i in range(frames):
        v = i / (frames - 1)
        if v <= 0: continue
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        fw = max(2.0, v * (w - 4))
        d.rounded_rectangle(p(2, 2.5, 2 + fw, h - 2.5), radius=3 * S, fill=colour + (235,))
        d.line(p(4, 4.2, 2 + fw - 2, 4.2), fill=(235, 252, 255, 200), width=int(1.4 * S))
        for k in range(1, 24):                           # segment gaps over the track ticks
            x = w * k / 24
            if x < 2 + fw: d.line(p(x, 1, x, h - 1), fill=(6, 12, 20, 255), width=int(1.6 * S))
        strip.paste(down(im), (0, i * h))
    return save_art(f"bar_{tag}.png", strip), frames

def text_sprite(name, w, h, draw):
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); draw(ImageDraw.Draw(im))
    return save_art(name, down(im))

# ------------------------------------------------------------------ common
def top(im, page):
    for cx, cy, a in [(30, 30, 34), (W - 30, 30, -18), (30, H - 30, 71), (W - 30, H - 30, 12)]:
        F.screw(im, cx, cy, 10.5, a)
    logo = Image.open(F.LOGO).convert("RGBA").resize((74 * S, 74 * S), Image.LANCZOS)
    sh = Image.new("RGBA", logo.size, (0, 0, 0, 0))
    sh.paste(Image.new("RGBA", logo.size, (2, 5, 9, 200)), (0, 0), logo.split()[3])
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * S)), p(54, 23))
    im.alpha_composite(logo, p(54, 19))
    F.chrome_text(im, 146, 42, "GLASS CEILING", font("cond_xb", 41), 2.4)
    d = ImageDraw.Draw(im)
    text(d, 148, 79, "TRUE-PEAK MASTERING LIMITER", font("cond_sb", 12.5), MUTED, 3.1, "l")
    inner = F.glass(im, (496, 24, 906, 90), radius=13)
    text(ImageDraw.Draw(im), 522, 40, "PRESET", font("cond_b", 11), (110, 175, 200), 3.4, "l", shadow=False)
    F.glass_finish(im, inner, radius=8)
    d = ImageDraw.Draw(im)
    text(d, 1108, 48, page, font("cond_xb", 27), SILK, 6.0)
    w = F.text_w(d, page, font("cond_xb", 27), 6.0)
    d.line(p(1108 - w / 2, 76, 1108 + w / 2, 76), fill=(8, 12, 18, 220), width=int(3.4 * S))
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).line(p(1108 - w / 2, 75, 1108 + w / 2, 75), fill=CYAN + (220,), width=int(2.6 * S))
    im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(2.5 * S)))
    ImageDraw.Draw(im).line(p(1108 - w / 2, 75, 1108 + w / 2, 75), fill=CYAN + (255,), width=int(2.2 * S))

PRESET_BOUNDS = (516, 47, 376, 38)
def preset_children():
    """Param 0: live Value label + invisible ValueSlider over it (PQ-1A route),
    first focusable on the page = big knob, no overlay construction."""
    if "gcPreset" not in DEFS:
        w, h = PRESET_BOUNDS[2], PRESET_BOUNDS[3]
        DEFS["gcPreset"] = defn([focus_child(w, h),
            entry("field", "Knob", {"version": 4, "knobType": "ValueSlider",
                  "textStyle": tstyle("0", 18), "dragOrientation": "Horizontal",
                  "handleName": "Data"}, (0, 0, w, h))])
    return [value_label("preset name", 0, PRESET_BOUNDS, (228, 246, 255), 25,
                        "left verticallyCentred"),
            placed("preset", "gcPreset", 0, PRESET_BOUNDS)]

def log_norm(v, lo, hi): return math.log(v / lo) / math.log(hi / lo)

# page specs drive TUI + composites from one source
# knob: (name,param,cx,cy,r,pointer,tag,norm0,value0,seat_w,value_y)
LIMIT_KNOBS = [
    ("gain", 1, 170, 238, 96, CYAN, "hero_cyan", 4.0 / 18, "4.0 dB", 132, 359),
    ("ceiling", 2, 1110, 238, 96, AMBER, "hero_amber", 11 / 12, "-1.0 dB", 132, 359),
    ("smoothing", 4, 322, 492, 60, CYAN, "small_cyan", 0.20, "1.0 ms", 116, 576),
    ("transient", 5, 472, 492, 60, CYAN, "small_cyan", (50 - 5) / 495, "50 ms", 116, 576),
    ("adaptive", 6, 622, 492, 60, CYAN, "small_cyan", (250 - 20) / 1980, "250 ms", 116, 576),
    ("amount", 7, 772, 492, 60, CYAN, "small_cyan", 0.50, "50 %", 116, 576),
]
EXPERT_KNOBS = [
    ("link", 14, 170, 242, 96, CYAN, "hero_cyan", 0.75, "75 %", 132, 363),
    ("bass_range", 15, 1110, 242, 96, CYAN, "hero_cyan", 80 / 210, "120 Hz", 132, 363),
]

def knob_children(knobs, render):
    kids = []
    for name, param, cx, cy, r, ptr, tag, norm, val, seat_w, vy in knobs:
        nm, size, img, frames = knob_def(r, ptr, tag)
        b = (cx - size // 2, cy - size // 2, size, size)
        kids.append(placed(name, nm, param, b))
        kids.append(value_label(f"{name} value", param, (cx - seat_w // 2, vy - 17, seat_w, 34),
                                AMBER if ptr == AMBER else CYAN, 20))
        render.append(("knob", img, frames, b, norm))
        render.append(("text", val, (cx - seat_w // 2, vy - 17, seat_w, 34),
                       AMBER if ptr == AMBER else CYAN, 18, "c"))
    return kids

def add_button(kids, render, im, name, param, box, label, lit0, bid=1, n=1, **kw):
    F.shadow_rounded(im, box, 10, dy=4, blur=7, alpha=200)
    on, off, b = button_sprites(box, label, **kw)
    kids.append(placed(name, button_def(on, off, bid, n, b[2], b[3]), param, b))
    render.append(("img", on if lit0 else off, b))

# ------------------------------------------------------------------ LIMIT
def limit_page():
    im = F.plate(); top(im, "LIMIT"); kids, render = [], []
    inner = F.glass(im, (312, 106, 968, 354)); d = ImageDraw.Draw(im)
    readouts = [("GR", 21, CYAN, "0.0 dB"), (None, 22, (228, 246, 255), "--"),
                ("TRUE PEAK", 23, AMBER, "--"), ("PEAK", 24, (228, 246, 255), "--"),
                ("LOSS", 25, CYAN, "0.0 dB"), ("DIST", 26, CYAN, "0")]
    x0, x1 = 338, 942; cell = (x1 - x0) / 6; labels = []
    for i, (lab, param, col, val) in enumerate(readouts):
        cx = x0 + cell * (i + 0.5)
        if lab: text(d, cx, 134, lab, font("cond_b", 12), (122, 178, 205), 1.6, shadow=False)
        if i: d.line(p(x0 + cell * i, 126, x0 + cell * i, 178), fill=(55, 95, 125, 110), width=int(1.0 * S))
        b = (round(cx - cell / 2) + 3, 146, round(cell) - 6, 36)
        labels.append(value_label(f"readout {param}", param, b, col, 20))
        render.append(("text", val, b, col, 18, "c"))
    d.line(p(334, 188, 946, 188), fill=(60, 105, 138, 150), width=int(1.2 * S))
    text(d, 378, 204, "GAIN REDUCTION", font("cond_b", 12.5), (150, 200, 225), 2.6, "l", shadow=False)
    text(d, 842, 204, "CEILING", font("cond_b", 12.5), AMBER, 1.8, "r", shadow=False)
    gx0, gy0, gx1, gy1 = SCOPE
    for i in range(13):
        x = gx0 + (gx1 - gx0) * i / 12
        d.line(p(x, gy0, x, gy1), fill=(48, 92, 122, 78 if i % 3 else 130), width=int(1.0 * S))
    for q in (0.25, 0.5, 0.75, 1.0):
        y = gy0 + (gy1 - gy0) * q
        d.line(p(gx0, y, gx1, y), fill=(58, 108, 140, 140), width=int(1.1 * S))
    for q in (0.125, 0.375, 0.625, 0.875):
        y = gy0 + (gy1 - gy0) * q
        d.line(p(gx0, y, gx1, y), fill=(44, 82, 108, 62), width=int(0.9 * S))
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).line(p(gx0, gy0, gx1, gy0), fill=AMBER + (230,), width=int(3.4 * S))
    im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(3 * S)))
    d = ImageDraw.Draw(im)
    d.line(p(gx0, gy0, gx1, gy0), fill=AMBER + (255,), width=int(2.4 * S))
    d.rectangle(p(gx0, gy0, gx1, gy1), outline=(70, 125, 158, 165), width=int(1.2 * S))
    F.glass_finish(im, inner)

    knob_seat(im, 170, 108, 238, 96, "GAIN", 132, 359)
    knob_seat(im, 1110, 108, 238, 96, "CEILING", 132, 359)
    d = ImageDraw.Draw(im)
    F.engraved_rule(d, 44, 384, 1236, 384)
    F.engraved_rule(d, 232, 404, 232, 592); F.engraved_rule(d, 856, 404, 856, 592)
    text(d, 132, 400, "METHOD", font("cond_b", 16.5), SILK, 2.0)
    text(d, 1057, 400, "PROTECTION  ·  OUTPUT", font("cond_b", 16.5), SILK, 2.0)
    for cx, lab in [(322, "SMOOTHING"), (472, "TRANSIENT"), (622, "ADAPTIVE"), (772, "AMOUNT")]:
        knob_seat(im, cx, 400, 492, 60, lab, 116, 576, label_size=16.5)
    d = ImageDraw.Draw(im)
    text(d, 622, 608, "RELEASE", font("cond_sb", 11.5), FAINT, 4.0)
    F.engraved_rule(d, 472, 608, 568, 608); F.engraved_rule(d, 676, 608, 772, 608)

    # children: preset first focusable, then scope, readouts, controls
    kids += preset_children(); render.append(("preset",))
    img, frames = scope_strip()
    edges = [round(gx0 + i * (gx1 - gx0) / 48) for i in range(49)]
    for i in range(48):
        w = edges[i + 1] - edges[i]; nm = f"gcScope{w}"
        if nm not in DEFS:
            DEFS[nm] = defn([entry("col", "Image", {"version": 2, "imageType": "FilmStrip",
                "colour": "0", "image": img, "numFrames": frames, "handleName": "Data"},
                (0, 0, w, gy1 - gy0))], actions=[], ignore=True)
        kids.append(placed(f"scope_{i:02d}", nm, 29 + i, (edges[i], gy0, w, gy1 - gy0), focus="No"))
    # conditional scope scale (param 19) + LUFS caption (param 18): never stale
    for i, rng in enumerate((6, 12, 24)):
        def draw(d, rng=rng):
            for q in (0, .25, .5, .75, 1.0):
                v = rng * q; s = "0" if q == 0 else ("-%g" % v)
                text(d, 40, 12 + (SCOPE[3] - SCOPE[1]) * q, s, font("mono", 12.5),
                     AMBER if q == 0 else (130, 180, 205), 0, "r", shadow=False)
        sp = text_sprite(f"scope_scale_{rng}.png", 46, 140, draw)
        kids.append(image_entry(f"scope scale {rng}", sp, (326, 208, 46, 140),
                                extra=[f"IndexedEnabling/{i}/3/Parameter 19"]))
        if rng == 12: render.append(("img", sp, (326, 208, 46, 140)))
    for i, s in enumerate(("LUFS-M", "LUFS-S", "LUFS-I")):
        sp = text_sprite(f"lufs_cap_limit_{i}.png", 96, 24,
             lambda d, s=s: text(d, 48, 12, s, font("cond_b", 12), (122, 178, 205), 1.6, shadow=False))
        cx = round(338 + cell * 1.5)
        kids.append(image_entry(f"lufs caption {s}", sp, (cx - 48, 122, 96, 24),
                                extra=[f"IndexedEnabling/{i}/3/Parameter 18"]))
        if i == 1: render.append(("img", sp, (cx - 48, 122, 96, 24)))
    kids += labels
    b = (848, 191, 88, 26)
    kids.append(value_label("ceiling in glass", 2, b, AMBER, 16, "right verticallyCentred"))
    render.append(("text", "-1.0 dB", b, AMBER, 14, "r"))
    kids += knob_children(LIMIT_KNOBS, render)
    for i, (lab, lit) in enumerate([("STEADY", True), ("ADAPTIVE", False), ("FAST", False)]):
        cy = 446 + i * 56
        add_button(kids, render, im, f"method {lab}", 3, (48, cy - 23, 216, cy + 23), lab, lit,
                   bid=i, n=3, size=16)
    toggles = [("freq_adapt", 8, "FREQ ADAPT", True, CYAN), ("bass_guard", 9, "BASS GUARD", True, CYAN),
               ("true_peak", 10, "TRUE PEAK", True, AMBER), ("gain_match", 11, "GAIN MATCH", False, CYAN),
               ("delta", 12, "DELTA", False, CYAN), ("bypass", 13, "BYPASS", False, RED)]
    for i, (name, param, lab, lit, col) in enumerate(toggles):
        colx = 872 if i % 2 == 0 else 1064; cy = 446 + (i // 2) * 56
        add_button(kids, render, im, name, param, (colx, cy - 23, colx + 178, cy + 23), lab, lit,
                   colour=col, state=True, size=15)
    return im, kids, render

# ------------------------------------------------------------------ EXPERT
def expert_page():
    im = F.plate(); top(im, "EXPERT"); kids, render = [], []
    inner = F.glass(im, (312, 106, 968, 386)); d = ImageDraw.Draw(im)
    text(d, 342, 138, "METERS", font("cond_b", 14), (150, 200, 225), 3.0, "l", shadow=False)
    labels = []
    for cx, lab, param, col in [(612, None, 22, (228, 246, 255)), (752, "TRUE PEAK", 23, AMBER),
                                (882, "PEAK", 24, (228, 246, 255))]:
        if lab: text(d, cx, 130, lab, font("cond_b", 11.5), (122, 178, 205), 1.6, shadow=False)
        b = (cx - 58, 140, 116, 32)
        labels.append(value_label(f"readout {param}", param, b, col, 19))
        render.append(("text", "--", b, col, 17, "c"))
    d.line(p(334, 178, 946, 178), fill=(60, 105, 138, 150), width=int(1.2 * S))
    meters = [("TOTAL GR", 21, CYAN, "cyan", "0.0 dB"), ("ADAPTIVE", 27, CYAN, "cyan", "0.0 dB"),
              ("BASS GUARD", 28, CYAN, "cyan", "0.0 dB"), ("LOSS", 25, AMBER, "amber", "0.0 dB"),
              ("DIST", 26, AMBER, "amber", "0")]
    bx0, bx1 = 486, 842; bars = []
    for i, (lab, param, col, tag, val) in enumerate(meters):
        cy = 208 + i * 39
        text(d, 342, cy, lab, font("cond_b", 14.5), (190, 220, 238), 1.6, "l", shadow=False)
        im.alpha_composite(F.rounded_sprite(bx1 - bx0, 17, 5,
                           [(0, (4, 8, 14)), (0.5, (8, 16, 26)), (1, (12, 24, 38))]), p(bx0, cy - 8.5))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle(p(bx0, cy - 8.5, bx1, cy + 8.5), radius=5 * S,
                            outline=(80, 130, 165, 150), width=int(1.1 * S))
        for k in range(1, 24):
            x = bx0 + (bx1 - bx0) * k / 24; major = k % 6 == 0
            d.line(p(x, cy - (6 if major else 4), x, cy + (6 if major else 4)),
                   fill=(70, 125, 158, 165 if major else 82), width=int(1.1 * S))
        d.line(p(bx0 + 3, cy - 6, bx0 + 3, cy + 6), fill=col + (235,), width=int(2.4 * S))
        bars.append((param, tag, (bx0, round(cy - 8.5), bx1 - bx0, 17)))
        b = (856, cy - 16, 92, 32)
        labels.append(value_label(f"meter {param}", param, b, col, 18, "left verticallyCentred"))
        render.append(("text", val, b, col, 16, "l"))
    F.glass_finish(im, inner)
    knob_seat(im, 170, 112, 242, 96, "LINK", 132, 363)
    knob_seat(im, 1110, 112, 242, 96, "BASS RANGE", 132, 363)
    d = ImageDraw.Draw(im)
    F.engraved_rule(d, 44, 408, 1236, 408)
    for x in (286, 486, 792, 1036): F.engraved_rule(d, x, 430, x, 584)
    for cx, lab in [(162, "BASS MODE"), (386, "OVERSAMPLE"), (639, "LUFS"), (914, "SCOPE  ·  dB")]:
        text(d, cx, 442, lab, font("cond_b", 17), SILK, 2.0)

    kids += preset_children(); render.append(("preset",))
    for i, s in enumerate(("LUFS-M", "LUFS-S", "LUFS-I")):
        sp = text_sprite(f"lufs_cap_expert_{i}.png", 96, 24,
             lambda d, s=s: text(d, 48, 12, s, font("cond_b", 11.5), (122, 178, 205), 1.6, shadow=False))
        kids.append(image_entry(f"lufs caption {s}", sp, (612 - 48, 118, 96, 24),
                                extra=[f"IndexedEnabling/{i}/3/Parameter 18"]))
        if i == 1: render.append(("img", sp, (612 - 48, 118, 96, 24)))
    strips = {}
    for param, tag, b in bars:
        if tag not in strips:
            img, frames = bar_strip(CYAN if tag == "cyan" else AMBER, tag); strips[tag] = (img, frames)
            DEFS[f"gcBar_{tag}"] = defn([entry("bar", "Image", {"version": 2, "imageType": "FilmStrip",
                "colour": "0", "image": img, "numFrames": frames, "handleName": "Data"},
                (0, 0, b[2], b[3]))], actions=[], ignore=True)
        kids.append(placed(f"bar {param}", f"gcBar_{tag}", param, b, focus="No"))
    kids += labels
    kids += knob_children(EXPERT_KNOBS, render)
    by, bh = 524, 38
    add_button(kids, render, im, "bass mode FAST", 16, (48, by - bh, 156, by + bh), "FAST", False,
               bid=0, n=2, size=17, align="c", pad=4)
    add_button(kids, render, im, "bass mode SLOW", 16, (168, by - bh, 276, by + bh), "SLOW", True,
               bid=1, n=2, size=17, align="c", pad=4)
    add_button(kids, render, im, "oversample", 17, (306, by - bh, 466, by + bh), "4×", True,
               colour=AMBER, state=True, size=24)
    for i, (lab, lit) in enumerate([("MOM", False), ("SHORT", True), ("INT", False)]):
        x = 506 + i * 92
        add_button(kids, render, im, f"lufs {lab}", 18, (x, by - bh, x + 84, by + bh), lab, lit,
                   bid=i, n=3, size=16, align="c", lamp=False, pad=3)
    for i, (lab, lit) in enumerate([("6", False), ("12", True), ("24", False)]):
        x = 806 + i * 76
        add_button(kids, render, im, f"scope {lab}", 19, (x, by - bh, x + 68, by + bh), lab, lit,
                   bid=i, n=3, size=19, align="c", lamp=False, pad=3)
    add_button(kids, render, im, "reset_meters", 20, (1058, by - bh, 1240, by + bh), "RESET METERS",
               False, size=16.5, align="c", lamp=False)
    return im, kids, render

# ------------------------------------------------------------------ composite
def composite(bg, render, name):
    im = bg.convert("RGBA").copy(); d = ImageDraw.Draw(im)
    def host_font(sz): return ImageFont.truetype(
        "/usr/share/fonts/truetype/noto/NotoSansDisplay-CondensedSemiBold.ttf", int(sz * 1.18))
    for r in render:
        if r[0] == "preset":
            x, y, w, h = PRESET_BOUNDS
            d.text((x + 2, y + h / 2), PRESET0, font=host_font(23), fill=(228, 246, 255, 255), anchor="lm")
        elif r[0] == "img":
            sp = Image.open(os.path.join(SKIN, r[1])); im.alpha_composite(sp, (r[2][0], r[2][1])); d = ImageDraw.Draw(im)
        elif r[0] == "knob":
            _, img, frames, b, norm = r; strip = ART[img]; size = b[2]
            i = round(norm * (frames - 1))
            im.alpha_composite(strip.crop((0, i * size, size, (i + 1) * size)), (b[0], b[1])); d = ImageDraw.Draw(im)
        elif r[0] == "text":
            _, s, b, col, sz, al = r; x, y, w, h = b
            ax, anchor = (x + w / 2, "mm") if al == "c" else (x + 2, "lm") if al == "l" else (x + w - 2, "rm")
            d.text((ax, y + h / 2), s, font=host_font(sz), fill=col + (255,), anchor=anchor)
    im.convert("RGB").save(os.path.join(COMP, name)); return im

def main():
    shutil.rmtree(SKIN, ignore_errors=True); os.makedirs(os.path.join(SKIN, "browser_images"))
    os.makedirs(COMP, exist_ok=True)
    pages = []
    for tab, fn, builder, qlinks in [("LIMIT", 0, limit_page, list(range(0, 14))),
                                     ("EXPERT", 1, expert_page, list(range(14, 21)))]:
        im, kids, render = builder()
        bg = down(im.convert("RGBA")).convert("RGB")
        bg.save(os.path.join(SKIN, f"bg_{tab.lower()}.png"))
        root = f"gcPage_{tab}"
        DEFS[root] = defn([image_entry("Background", f"bg_{tab.lower()}.png", (0, 0, 1280, 628))] + kids,
                          actions=[])
        comp = composite(bg, render, f"glass-ceiling-{tab.lower()}.png")
        pages.append((tab, fn, root, qlinks, comp, len(kids)))
    # param 0 is dynamic_display in params.json: NO replacementStrings
    # (Ominous 413 route; engine string = "01  CLEAN MASTER" form)
    reps = [{"key": "Parameter 3", "value": ["STEADY", "ADAPTIVE", "FAST"]},
             {"key": "Parameter 16", "value": ["FAST", "SLOW"]},
             {"key": "Parameter 18", "value": ["MOM", "SHORT", "INT"]},
             {"key": "Parameter 19", "value": ["6 dB", "12 dB", "24 dB"]}]
    reps += [{"key": f"Parameter {i}", "value": ["Off", "On"]} for i in (8, 9, 10, 11, 12, 13, 17, 20)]
    tui = {"pageData": {"version": 1,
           "componentDefinitions": {"version": 2, "importFiles": [],
               "localComponentDefinitions": [{"key": k, "value": v} for k, v in DEFS.items()]},
           "replacementStrings": reps,
           "info": {"version": 1, "type": "CompleteDescription"},
           "tabs": [{"version": 3, "tabName": t, "fnKeyIndex": fn, "fnKeySubIndex": 0,
                     "qlinkBoundsData": ["0 0 0 0"], "componentName": root,
                     "initialSize": "0 0 1280 628", "scale": 1.0}
                    for t, fn, root, q, c, n in pages]}}
    json.dump(tui, open(os.path.join(SKIN, "TUI.json"), "w"), indent=1)
    qmap = [{"Tab": fn + 1, "SubTab": 1, "Bank Direction": "RowTopDown",
             "Q-Links": {f"Q-Link {i+1}": (q[i] if i < len(q) else -1) for i in range(16)}}
            for t, fn, root, q, c, n in pages]
    ql = {"version": 4, "info": {"version": 1, "type": "CompleteDescription"},
          "Screen Mode Q-Links": {"version": 4, "map": qmap},
          "Program Mode Q-Links": qmap[0]["Q-Links"]}
    for f in ("Q-Links.json", "Q-Links - 8by1.json"):
        json.dump(ql, open(os.path.join(SKIN, f), "w"), indent=1)
    im = pages[0][4].convert("RGB"); s = 110 / 628 * 2.2
    im2 = im.resize((int(1280 * s), int(628 * s)), Image.LANCZOS)
    cx, cy = im2.width // 2, im2.height // 2
    im2.crop((cx - 135, cy - 55, cx + 135, cy + 55)).save(
        os.path.join(SKIN, "browser_images", "soundsmode.png"))
    json.dump({"preset_names_source": "presets.json" if PRESET_NAMES else "dynamic (presets.json absent)",
               "preset0": PRESET0, "knob_frames": KNOB_FRAMES,
               "pages": {t: {"fn": fn, "qlinks": q, "children": n} for t, fn, r, q, c, n in pages}},
              open(os.path.join(HERE, "skin-manifest.json"), "w"), indent=1)
    print("defs", len(DEFS), "art", len(ART), "preset", PRESET0, "frames", KNOB_FRAMES)

if __name__ == "__main__":
    main()
