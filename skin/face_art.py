#!/usr/bin/env python3
"""
GLASS CEILING by AC3 Technologies — original MPC face composites for UI approval.

Original artwork, drawn from scratch: deep slate-blue brushed-metal rack plate,
chrome machined knobs, cyan + amber glass, corner screws. No header / utility bar.
No third-party branding, UI, assets or screenshots are used. The only imported
artwork is Wallace's own AC3 logo master, seated unmodified.

Rendered at 4x (5120x2512) and Lanczos-downscaled to 1280x628.
Idle state, program 0 authored defaults. No fake signal trace is drawn.
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 4                      # supersample
W, H = 1280, 628
HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.expanduser("~/workspace/ac3-logo-repo/ac3-technologies-mark-1024.png")
FD = "/usr/share/fonts/truetype/noto"

SILK   = (219, 232, 244)
MUTED  = (146, 168, 192)
FAINT  = (105, 126, 150)
CYAN   = (92, 227, 255)
CYAN_D = (38, 170, 205)
AMBER  = (255, 180, 84)
INK    = (8, 13, 20)

def p(*v):
    return tuple(int(round(x * S)) for x in v)

def font(kind, size):
    names = {
        "cond_b":  "NotoSansDisplay-CondensedBold.ttf",
        "cond_xb": "NotoSansDisplay-CondensedExtraBold.ttf",
        "cond_sb": "NotoSansDisplay-CondensedSemiBold.ttf",
        "cond":    "NotoSansDisplay-CondensedMedium.ttf",
        "mono":    "NotoSansMono-SemiBold.ttf",
        "mono_b":  "NotoSansMono-Bold.ttf",
    }
    return ImageFont.truetype(f"{FD}/{names[kind]}", int(round(size * S)))

def text_w(d, s, f, tracking=0.0):
    if not s:
        return 0.0
    return sum(d.textlength(c, font=f) for c in s) / S + tracking * (len(s) - 1)

def text(d, x, y, s, f, fill=SILK, tracking=0.0, align="c", shadow=True):
    """Tracked silkscreen text. y is the vertical centre. Design units."""
    w = text_w(d, s, f, tracking)
    cx = x - w / 2 if align == "c" else x if align == "l" else x - w
    if shadow:
        _tracked(d, cx, y + 0.9, s, f, (6, 10, 16, 190), tracking)
    _tracked(d, cx, y, s, f, fill, tracking)
    return w

def _tracked(d, cx, y, s, f, fill, tracking):
    for c in s:
        d.text(p(cx, y), c, font=f, fill=fill, anchor="lm")
        cx += d.textlength(c, font=f) / S + tracking

# ---------------------------------------------------------------- plate
def plate():
    """Photographic brushed slate-blue metal: light roll, horizontal brushing,
    fine grain, vignette. Built at 4x in float32, dithered on the way out."""
    w, h = W * S, H * S
    rng = np.random.default_rng(20261210)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]

    # vertical falloff + broad specular roll sweeping down from the top-left
    light = (1.0 - yy) * 0.34
    roll = np.exp(-(((yy * 1.15 + xx * 0.34) - 0.30) ** 2) / (2 * 0.16 ** 2)) * 0.55
    roll2 = np.exp(-(((yy * 1.1 + xx * 0.30) - 1.02) ** 2) / (2 * 0.20 ** 2)) * 0.16
    # Wallace Dec 10 2026: "Remove 1 layer of gloss from face" -- the broad
    # plate sheen term that sat here is REMOVED (one gloss layer only).
    # Brushed light roll (roll/roll2), knobs, glass and lamps are untouched.
    vig = 1.0 - 0.42 * (((xx - 0.5) * 1.25) ** 2 + ((yy - 0.46) * 1.55) ** 2)
    lum = (0.52 + light + roll + roll2) * np.clip(vig, 0.55, 1.05)

    # horizontal brushing: long streaks (stretched noise) + per-row lines + grain
    streak = rng.normal(0, 1, (h, 220)).astype(np.float32)
    streak = np.asarray(Image.fromarray(((streak - streak.min()) /
                        (np.ptp(streak) + 1e-6) * 255).astype(np.uint8))
                        .resize((w, h), Image.BICUBIC), dtype=np.float32) / 255.0 - 0.5
    rows = rng.normal(0, 1, (h, 1)).astype(np.float32)
    rows = np.convolve(rows[:, 0], np.ones(3, np.float32) / 3, mode="same")[:, None]
    grain = rng.normal(0, 1, (h // 2, w // 2)).astype(np.float32)
    grain = np.repeat(np.repeat(grain, 2, 0), 2, 1)
    brush = streak * 0.085 + rows * 0.020 + grain * 0.012
    lum = lum * (1.0 + brush) + brush * 0.35

    base = np.array([46, 62, 84], dtype=np.float32)      # deep slate blue
    hi   = np.array([38, 34, 30], dtype=np.float32)      # light warms/cools slightly
    img = base[None, None, :] * lum[:, :, None] + hi[None, None, :] * np.clip(lum - 0.85, 0, None)[:, :, None]
    img += rng.normal(0, 0.7, img.shape[:2])[:, :, None].astype(np.float32)   # dither
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    d = ImageDraw.Draw(im)
    # machined plate edge: bright top/left arris, dark bottom/right, engraved inset line
    d.rectangle(p(0, 0, W - 1, 2.2), fill=(176, 198, 220, 235))
    d.rectangle(p(0, 2.2, W - 1, 4.2), fill=(96, 118, 144, 200))
    d.rectangle(p(0, 0, 2.0, H - 1), fill=(140, 164, 190, 210))
    d.rectangle(p(0, H - 4.5, W - 1, H - 1), fill=(5, 8, 13, 255))
    d.rectangle(p(W - 3.5, 0, W - 1, H - 1), fill=(8, 12, 19, 255))
    d.rounded_rectangle(p(15, 14, W - 15, H - 14), radius=10 * S,
                        outline=(10, 16, 24, 200), width=int(1.4 * S))
    d.rounded_rectangle(p(16.4, 15.4, W - 16.4, H - 15.4), radius=9 * S,
                        outline=(150, 176, 202, 88), width=int(1.0 * S))
    return im

def screw(im, cx, cy, r=10.5, angle=32):
    n = int((r * 2 + 16) * S)
    a = np.linspace(-1, 1, n, dtype=np.float32)
    X, Y = np.meshgrid(a, a)
    scale = (r * 2 + 16) / 2 / r
    X, Y = X * scale, Y * scale
    R = np.sqrt(X ** 2 + Y ** 2)
    T = np.arctan2(Y, X)
    lum = 0.62 + 0.42 * np.cos(T + 2.25) + 0.20 * np.cos(2 * T + 1.1)
    lum = lum * (1.06 - 0.38 * np.clip(R, 0, 1) ** 2)
    lum += np.exp(-(((X + .38) ** 2 + (Y + .42) ** 2) / .07)) * .55
    lum -= np.clip((R - .86) / .14, 0, 1) * .45
    col = np.array([168, 182, 198], np.float32)[None, None, :] * lum[:, :, None]
    alpha = np.clip((1.0 - R) * n / (4 * S), 0, 1) * 255
    sp = Image.fromarray(np.dstack([np.clip(col, 0, 255), alpha]).astype(np.uint8), "RGBA")
    dd = ImageDraw.Draw(sp)
    c = n / 2
    dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    for off, fill, wd in [(1.2 * S, (215, 230, 245, 220), 3.4 * S), (0, (22, 30, 40, 255), 3.4 * S)]:
        dd.line([c - dx * r * .72 * S, c - dy * r * .72 * S + off,
                 c + dx * r * .72 * S, c + dy * r * .72 * S + off], fill=fill, width=int(wd))
    sh = Image.new("RGBA", sp.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - r * S, c - r * S + 2.5 * S, c + r * S, c + r * S + 2.5 * S], fill=(0, 0, 0, 190))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2.2 * S)),
                       (int((cx) * S - n / 2), int(cy * S - n / 2)))
    im.alpha_composite(sp, (int(cx * S - n / 2), int(cy * S - n / 2)))

# ---------------------------------------------------------------- helpers
def shadow_rounded(im, box, radius, dy=4, blur=7, alpha=190):
    x0, y0, x1, y1 = box; m = blur * 2 + 8
    ox, oy = max(0, x0 - m), max(0, y0 - m)
    lay = Image.new("RGBA", (int((x1 + m - ox) * S), int((y1 + m + dy - oy) * S)), (0, 0, 0, 0))
    ImageDraw.Draw(lay).rounded_rectangle(p(x0 - ox, y0 + dy - oy, x1 - ox, y1 + dy - oy),
                                          radius=radius * S, fill=(2, 5, 9, alpha))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur * S / 2)), p(ox, oy))

def vgrad(w, h, stops):
    """Vertical gradient sprite (design units in, 4x out). stops=[(pos,(r,g,b))]."""
    n = max(2, int(h * S))
    t = np.linspace(0, 1, n, dtype=np.float32)
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32)
    out = np.stack([np.interp(t, pos, cols[:, i]) for i in range(3)], 1)
    return Image.fromarray(np.repeat(out[:, None, :], max(2, int(w * S)), 1).astype(np.uint8), "RGB")

def rounded_sprite(w, h, radius, stops):
    sp = vgrad(w, h, stops).convert("RGBA")
    m = Image.new("L", sp.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, sp.size[0] - 1, sp.size[1] - 1],
                                        radius=radius * S, fill=255)
    sp.putalpha(m)
    return sp

def engraved_rule(d, x0, y0, x1, y1):
    d.line(p(x0, y0, x1, y1), fill=(9, 14, 21, 210), width=int(1.3 * S))
    horiz = abs(y1 - y0) < abs(x1 - x0)
    o = (0, 1.3) if horiz else (1.3, 0)
    d.line(p(x0 + o[0], y0 + o[1], x1 + o[0], y1 + o[1]), fill=(155, 180, 205, 82), width=int(1.0 * S))

def jewel(im, cx, cy, r, colour, lit=True):
    """Faceted jewel lamp in a chrome bezel, with real glow when lit."""
    pad = 26 if lit else 8
    n = int((r * 2 + pad * 2) * S)
    lay = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    c = n / 2
    if lit:
        g = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([c - r * 2.5 * S, c - r * 2.5 * S, c + r * 2.5 * S, c + r * 2.5 * S],
                                  fill=colour + (150,))
        lay.alpha_composite(g.filter(ImageFilter.GaussianBlur(6 * S)))
    a = np.linspace(-1, 1, int((r + 3) * 2 * S), dtype=np.float32)
    X, Y = np.meshgrid(a, a)
    R = np.sqrt(X ** 2 + Y ** 2) * (r + 3) / r
    T = np.arctan2(Y, X)
    bez = (np.array([150, 166, 184], np.float32)[None, None, :] *
           (0.66 + 0.46 * np.cos(T + 2.25))[:, :, None])
    if lit:
        core = np.array(colour, np.float32)
        lum = 0.45 + 0.85 * np.clip(1 - R, 0, 1) ** 0.7
        lum += np.exp(-(((X * (r+3)/r + .34) ** 2 + (Y * (r+3)/r + .38) ** 2) / .05)) * 1.1
        gem = core[None, None, :] * lum[:, :, None] + 90 * np.clip(lum - 1.25, 0, None)[:, :, None]
    else:
        gem = np.array([30, 40, 52], np.float32)[None, None, :] * \
              (0.8 + 0.5 * np.exp(-(((X + .3) ** 2 + (Y + .35) ** 2) / .06)))[:, :, None]
    col = np.where((R <= 1.0)[:, :, None], gem, bez)
    col = np.where(((R > .94) & (R <= 1.06))[:, :, None], np.array([10, 15, 21], np.float32), col)
    alpha = np.clip(((r + 3) / r - R) * r * S / 2, 0, 1) * 255
    sp = Image.fromarray(np.dstack([np.clip(col, 0, 255), alpha]).astype(np.uint8), "RGBA")
    lay.alpha_composite(sp, (int(c - sp.size[0] / 2), int(c - sp.size[1] / 2)))
    im.alpha_composite(lay, (int(cx * S - n / 2), int(cy * S - n / 2)))

# ---------------------------------------------------------------- knob
def knob_sprite(r, pointer=CYAN):
    """Machined chrome knob: knurled rim, polished bevels, circular-brushed face,
    conical reflections, specular spot. Pointer drawn separately so it can glow."""
    pad = 10
    n = int((r * 2 + pad * 2) * S)
    a = np.linspace(-1, 1, n, dtype=np.float32) * (r + pad) / r
    X, Y = np.meshgrid(a, a)
    R = np.sqrt(X ** 2 + Y ** 2)
    T = np.arctan2(Y, X)
    rng = np.random.default_rng(7)

    light = np.cos(T + 2.30)                       # key light, upper left
    refl = np.cos(2 * T + 0.9)                     # two softbox reflections
    knurl = np.cos(T * 72) * 0.5 + np.cos(T * 72 + R * 22) * 0.5
    rings = np.sin(R * 340) * 0.5 + np.sin(R * 130) * 0.5    # lathe turning marks

    lum = np.zeros_like(R)
    # knurled outer grip
    m = R > 0.885
    lum = np.where(m, 0.50 + 0.34 * light + 0.13 * refl + 0.17 * knurl, lum)
    # polished chamfer
    m = (R > 0.825) & (R <= 0.885)
    lum = np.where(m, 0.86 + 0.52 * light + 0.20 * refl - (R - 0.825) * 2.2, lum)
    # dark reveal groove
    m = (R > 0.795) & (R <= 0.825)
    lum = np.where(m, 0.16 + 0.08 * light, lum)
    # circular-brushed face, dished
    face = (0.58 + 0.30 * light * np.clip(R, 0, 1) + 0.17 * refl * np.clip(R, 0, 1)
            + 0.028 * rings - 0.16 * np.clip((R - 0.55) / 0.25, 0, 1) ** 2
            + 0.10 * np.clip(1 - R / 0.8, 0, 1))
    lum = np.where(R <= 0.795, face, lum)
    # centre cap
    m = R <= 0.30
    cap = 0.40 + 0.22 * light * (R / 0.30) + 0.10 * refl + 0.16 * np.clip(1 - R / 0.30, 0, 1) + 0.02 * rings
    lum = np.where(m, cap, lum)
    lum = np.where((R > 0.30) & (R <= 0.332), 0.15 + 0.07 * light, lum)
    # speculars
    lum += np.exp(-(((X + .52) ** 2 + (Y + .58) ** 2) / .045)) * 0.85 * (R <= 1)
    lum += np.exp(-(((X + .13) ** 2 + (Y + .16) ** 2) / .012)) * 0.55 * (R <= 0.32)
    lum += np.exp(-(((X - .62) ** 2 + (Y - .55) ** 2) / .10)) * 0.18 * (R <= 1)   # bounce
    lum -= np.clip((R - 0.965) / 0.035, 0, 1) * 0.35
    lum += rng.normal(0, 0.006, R.shape).astype(np.float32)

    steel = np.array([186, 200, 216], np.float32)
    col = steel[None, None, :] * lum[:, :, None]
    col[:, :, 2] += np.clip(lum - 0.6, 0, None) * 14          # cool chrome
    col[:, :, 0] -= np.clip(0.45 - lum, 0, None) * 10
    alpha = np.clip((1.0 - R) * r * S / 1.6, 0, 1) * 255
    return Image.fromarray(np.dstack([np.clip(col, 0, 255), alpha]).astype(np.uint8), "RGBA"), pad

def knob(im, cx, cy, r, norm, pointer=CYAN):
    d = ImageDraw.Draw(im)
    # silkscreen tick arc, -135..+135
    for i in range(11):
        ang = math.radians(-135 + i * 27)
        major = i in (0, 5, 10)
        r0, r1 = r + 9, r + (19 if major else 15)
        x0, y0 = cx + r0 * math.sin(ang), cy - r0 * math.cos(ang)
        x1, y1 = cx + r1 * math.sin(ang), cy - r1 * math.cos(ang)
        d.line(p(x0, y0 + 1, x1, y1 + 1), fill=(7, 11, 17, 200), width=int((2.4 if major else 1.7) * S))
        d.line(p(x0, y0, x1, y1), fill=(CYAN if i == 5 else (196, 214, 232)) + (235 if major else 175,),
               width=int((2.4 if major else 1.7) * S))
    # cast shadow
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse(p(cx - r + 5, cy - r + 10, cx + r + 5, cy + r + 10), fill=(2, 5, 9, 215))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6 * S)))
    sp, pad = knob_sprite(r)
    im.alpha_composite(sp, (int((cx - r - pad) * S), int((cy - r - pad) * S)))
    # inset pointer, glowing
    ang = math.radians(-135 + 270 * norm)
    x0, y0 = cx + r * .40 * math.sin(ang), cy - r * .40 * math.cos(ang)
    x1, y1 = cx + r * .76 * math.sin(ang), cy - r * .76 * math.cos(ang)
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    gd.line(p(x0, y0, x1, y1), fill=pointer + (200,), width=int(7 * S))
    im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(3.5 * S)))
    d = ImageDraw.Draw(im)
    d.line(p(x0, y0, x1, y1), fill=(10, 16, 22, 255), width=int(6.4 * S))
    d.line(p(x0, y0, x1, y1), fill=pointer + (255,), width=int(3.6 * S))
    d.line(p(x0, y0, x1, y1), fill=(235, 252, 255, 235), width=int(1.2 * S))

def value_seat(im, cx, cy, s, w=118, colour=CYAN, size=17.5):
    box = (cx - w / 2, cy - 17, cx + w / 2, cy + 17)
    shadow_rounded(im, box, 8, dy=2, blur=5, alpha=150)
    sp = rounded_sprite(w, 34, 8, [(0, (5, 10, 17)), (0.5, (9, 17, 27)), (1, (13, 24, 38))])
    im.alpha_composite(sp, p(box[0], box[1]))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(p(*box), radius=8 * S, outline=(6, 10, 16, 255), width=int(1.6 * S))
    d.rounded_rectangle(p(box[0] + 1.2, box[1] + 1.2, box[2] - 1.2, box[3] - 1.2), radius=7 * S,
                        outline=(120, 155, 185, 95), width=int(1.0 * S))
    d.line(p(box[0] + 10, box[1] + 2.4, box[2] - 10, box[1] + 2.4), fill=(190, 225, 250, 70), width=int(1.2 * S))
    if not s:
        return
    f = font("mono", size)
    # soft phosphor bloom, then the crisp digits
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    text(ImageDraw.Draw(gl), cx, cy + 0.5, s, f, colour + (190,), 0.5, shadow=False)
    im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(2.2 * S)))
    text(ImageDraw.Draw(im), cx, cy + 0.5, s, f, colour, 0.5, shadow=False)

def knob_control(im, cx, label_y, cy, r, norm, label, value, pointer=CYAN,
                 label_size=16.5, seat_w=118, value_y=None):
    d = ImageDraw.Draw(im)
    text(d, cx, label_y, label, font("cond_b", label_size), SILK, 2.0)
    knob(im, cx, cy, r, norm, pointer)
    value_seat(im, cx, value_y if value_y else cy + r + 34, value, w=seat_w,
               colour=AMBER if pointer == AMBER else CYAN)

# ---------------------------------------------------------------- buttons
def button(im, box, label, lit=False, colour=CYAN, state=None, size=15.5,
           lamp=True, align="l", label2=None, shadow=True):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    if shadow:
        shadow_rounded(im, box, 10, dy=4 if not lit else 2, blur=7, alpha=200)
    if lit:
        stops = [(0, (23, 52, 72)), (0.45, (16, 38, 55)), (1, (10, 24, 38))]
    else:
        stops = [(0, (74, 90, 110)), (0.10, (52, 66, 84)), (0.52, (34, 45, 60)), (1, (20, 28, 39))]
    im.alpha_composite(rounded_sprite(w, h, 10, stops), p(x0, y0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(p(*box), radius=10 * S, outline=(7, 11, 17, 255), width=int(1.8 * S))
    d.rounded_rectangle(p(x0 + 1.6, y0 + 1.6, x1 - 1.6, y1 - 1.6), radius=9 * S,
                        outline=(colour + (215,)) if lit else (165, 190, 214, 120), width=int(1.3 * S))
    d.line(p(x0 + 12, y0 + 3.2, x1 - 12, y0 + 3.2), fill=(225, 240, 255, 130 if not lit else 80),
           width=int(1.6 * S))
    d.line(p(x0 + 12, y1 - 3.0, x1 - 12, y1 - 3.0), fill=(5, 8, 13, 170), width=int(1.6 * S))
    cy = (y0 + y1) / 2
    if lamp:
        jewel(im, x0 + 22, cy, 6.2, colour, lit)
        d = ImageDraw.Draw(im)
    f = font("cond_b", size)
    fill = (225, 248, 255) if lit else (188, 205, 222)
    if align == "c":
        tx, al = (x0 + x1) / 2 + (10 if lamp else 0), "c"
    else:
        tx, al = x0 + (40 if lamp else 16), "l"
    if label2:
        text(d, tx, cy - 11, label, f, fill, 1.4, al)
        text(d, tx, cy + 13, label2, font("cond_sb", 12.5), colour if lit else MUTED, 1.6, al)
    else:
        text(d, tx, cy + 0.5, label, f, fill, 1.4, al)
    if state:
        text(d, x1 - 14, cy + 0.5, state, font("mono_b", 11.5),
             colour if lit else (120, 140, 162), 0.4, "r")

# ---------------------------------------------------------------- glass
def glass(im, box, radius=16):
    """Chrome-trimmed inset glass. Returns the inner box; call glass_finish last."""
    x0, y0, x1, y1 = box
    shadow_rounded(im, box, radius, dy=6, blur=10, alpha=225)
    # polished trim
    im.alpha_composite(rounded_sprite(x1 - x0, y1 - y0, radius,
                       [(0, (206, 222, 238)), (0.16, (122, 142, 164)), (0.52, (58, 74, 94)),
                        (0.86, (140, 162, 184)), (1, (70, 88, 108))]), p(x0, y0))
    ix0, iy0, ix1, iy1 = x0 + 6, y0 + 6, x1 - 6, y1 - 6
    im.alpha_composite(rounded_sprite(ix1 - ix0, iy1 - iy0, radius - 5,
                       [(0, (7, 15, 25)), (0.42, (5, 11, 19)), (1, (9, 20, 32))]), p(ix0, iy0))
    # phosphor wash rising from the bottom, cool bloom at the top
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.ellipse(p(ix0 + 30, iy1 - 90, ix1 - 30, iy1 + 90), fill=(16, 90, 120, 92))
    ld.ellipse(p(ix0 + 60, iy0 - 80, ix1 - 160, iy0 + 70), fill=(30, 80, 115, 66))
    lay = lay.filter(ImageFilter.GaussianBlur(26 * S))
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle(p(ix0, iy0, ix1, iy1), radius=(radius - 5) * S, fill=255)
    lay.putalpha(Image.composite(lay.split()[3], Image.new("L", im.size, 0), m))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(p(ix0, iy0, ix1, iy1), radius=(radius - 5) * S,
                        outline=(3, 6, 10, 255), width=int(2.2 * S))
    return (ix0, iy0, ix1, iy1)

def glass_finish(im, inner, radius=11):
    """Diagonal room reflection + top edge highlight, clipped to the glass."""
    x0, y0, x1, y1 = inner
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    w = x1 - x0
    ld.polygon([p(x0 + w * .06, y1), p(x0 + w * .38, y0), p(x0 + w * .58, y0), p(x0 + w * .26, y1)],
               fill=(205, 235, 255, 30))
    ld.polygon([p(x0 + w * .62, y1), p(x0 + w * .88, y0), p(x0 + w * .95, y0), p(x0 + w * .69, y1)],
               fill=(205, 235, 255, 17))
    lay = lay.filter(ImageFilter.GaussianBlur(9 * S))
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle(p(x0, y0, x1, y1), radius=radius * S, fill=255)
    lay.putalpha(Image.composite(lay.split()[3], Image.new("L", im.size, 0), m))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    d.line(p(x0 + 18, y0 + 2.6, x1 - 18, y0 + 2.6), fill=(215, 242, 255, 120), width=int(1.6 * S))
    d.rounded_rectangle(p(x0 + 1, y0 + 1, x1 - 1, y1 - 1), radius=radius * S,
                        outline=(140, 190, 220, 52), width=int(1.0 * S))

def glow_text(im, x, y, s, f, colour, tracking=0.0, align="c"):
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    text(ImageDraw.Draw(gl), x, y, s, f, colour + (200,), tracking, align, shadow=False)
    im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(2.4 * S)))
    text(ImageDraw.Draw(im), x, y, s, f, colour, tracking, align, shadow=False)

# ---------------------------------------------------------------- chrome title
def chrome_text(im, x, y, s, f, tracking=2.0):
    d = ImageDraw.Draw(im)
    w = text_w(d, s, f, tracking)
    pad = 14
    hh = int(f.size / S * 1.9)
    m = Image.new("L", (int((w + pad * 2) * S), int(hh * S)), 0)
    md = ImageDraw.Draw(m)
    cx = pad
    for c in s:
        md.text(p(cx, hh / 2), c, font=f, fill=255, anchor="lm")
        cx += md.textlength(c, font=f) / S + tracking
    grad = vgrad(w + pad * 2, hh, [(0.18, (240, 248, 255)), (0.38, (198, 214, 232)),
                                   (0.50, (110, 130, 152)), (0.56, (222, 236, 250)),
                                   (0.78, (150, 170, 192)), (0.92, (205, 222, 240))]).convert("RGBA")
    sh = Image.new("RGBA", m.size, (4, 8, 13, 255))
    sh.putalpha(m)
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(1.2 * S)),
                       (int((x - pad) * S), int((y - hh / 2 + 2.0) * S)))
    grad.putalpha(m)
    im.alpha_composite(grad, (int((x - pad) * S), int((y - hh / 2) * S)))
    return w

# ---------------------------------------------------------------- common top
def top(im, page):
    for cx, cy, a in [(30, 30, 34), (W - 30, 30, -18), (30, H - 30, 71), (W - 30, H - 30, 12)]:
        screw(im, cx, cy, 10.5, a)
    # AC3 logo master, unmodified (chrome mark on the slate plate)
    logo = Image.open(LOGO).convert("RGBA")
    size = 74
    logo = logo.resize((size * S, size * S), Image.LANCZOS)
    sh = Image.new("RGBA", logo.size, (0, 0, 0, 0))
    sh.paste(Image.new("RGBA", logo.size, (2, 5, 9, 200)), (0, 0), logo.split()[3])
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * S)), p(54, 23))
    im.alpha_composite(logo, p(54, 19))

    chrome_text(im, 146, 42, "GLASS CEILING", font("cond_xb", 41), 2.4)
    d = ImageDraw.Draw(im)
    text(d, 148, 79, "TRUE-PEAK MASTERING LIMITER", font("cond_sb", 12.5), MUTED, 3.1, "l")

    # preset field — the real big-knob scroll field
    box = (496, 24, 906, 90)
    inner = glass(im, box, radius=13)
    d = ImageDraw.Draw(im)
    glow_text(im, 552, 57, "01", font("mono_b", 31), CYAN)
    d = ImageDraw.Draw(im)
    d.line(p(596, 38, 596, 76), fill=(70, 120, 150, 160), width=int(1.2 * S))
    text(d, 618, 43, "PRESET", font("cond_b", 11), (110, 175, 200), 3.4, "l", shadow=False)
    glow_text(im, 618, 69, "CLEAN MASTER", font("cond_b", 26), (228, 246, 255), 2.2, "l")
    glass_finish(im, inner, radius=8)

    # page name print only — no tabs, no decorative buttons
    d = ImageDraw.Draw(im)
    text(d, 1108, 48, page, font("cond_xb", 27), SILK, 6.0)
    w = text_w(d, page, font("cond_xb", 27), 6.0)
    d.line(p(1108 - w / 2, 76, 1108 + w / 2, 76), fill=(8, 12, 18, 220), width=int(3.4 * S))
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).line(p(1108 - w / 2, 75, 1108 + w / 2, 75), fill=CYAN + (220,), width=int(2.6 * S))
    im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(2.5 * S)))
    ImageDraw.Draw(im).line(p(1108 - w / 2, 75, 1108 + w / 2, 75), fill=CYAN + (255,), width=int(2.2 * S))

def log_norm(v, lo, hi):
    return math.log(v / lo) / math.log(hi / lo)

# ---------------------------------------------------------------- LIMIT
def limit_page():
    im = plate()
    top(im, "LIMIT")

    # ---- glass scope
    inner = glass(im, (312, 106, 968, 354))
    d = ImageDraw.Draw(im)
    readouts = [("GR", "0.0 dB", CYAN), ("LUFS-S", "--", (228, 246, 255)),
                ("TRUE PEAK", "--", AMBER), ("PEAK", "--", (228, 246, 255)),
                ("LOSS", "0.0 dB", CYAN), ("DIST", "0", CYAN)]
    x0, x1 = 338, 942
    cell = (x1 - x0) / 6
    for i, (lab, val, col) in enumerate(readouts):
        cx = x0 + cell * (i + 0.5)
        text(d, cx, 134, lab, font("cond_b", 12), (122, 178, 205), 1.6, shadow=False)
        glow_text(im, cx, 164, val, font("mono", 19), col, 0.2)
        d = ImageDraw.Draw(im)
        if i:
            d.line(p(x0 + cell * i, 126, x0 + cell * i, 178), fill=(55, 95, 125, 110), width=int(1.0 * S))
    d.line(p(334, 188, 946, 188), fill=(60, 105, 138, 150), width=int(1.2 * S))
    text(d, 378, 204, "GAIN REDUCTION", font("cond_b", 12.5), (150, 200, 225), 2.6, "l", shadow=False)
    text(d, 932, 204, "CEILING  -1.0 dB", font("cond_b", 12.5), AMBER, 1.8, "r", shadow=False)

    gx0, gx1, gy0, gy1 = 378, 932, 220, 334          # 0 .. -12 dB, idle: grid only
    for i in range(13):                              # vertical history divisions
        x = gx0 + (gx1 - gx0) * i / 12
        d.line(p(x, gy0, x, gy1), fill=(48, 92, 122, 78 if i % 3 else 130), width=int(1.0 * S))
    for db in (0, 3, 6, 9, 12):
        y = gy0 + (gy1 - gy0) * db / 12
        if db:
            d.line(p(gx0, y, gx1, y), fill=(58, 108, 140, 140), width=int(1.1 * S))
        text(d, gx0 - 12, y, "0" if db == 0 else f"-{db}", font("mono", 12.5),
             AMBER if db == 0 else (130, 180, 205), 0, "r", shadow=False)
    for db in (1.5, 4.5, 7.5, 10.5):
        y = gy0 + (gy1 - gy0) * db / 12
        d.line(p(gx0, y, gx1, y), fill=(44, 82, 108, 62), width=int(0.9 * S))
    # ceiling line (0 dB of reduction), amber, glowing — no invented trace
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).line(p(gx0, gy0, gx1, gy0), fill=AMBER + (230,), width=int(3.4 * S))
    im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(3 * S)))
    d = ImageDraw.Draw(im)
    d.line(p(gx0, gy0, gx1, gy0), fill=AMBER + (255,), width=int(2.4 * S))
    d.rectangle(p(gx0, gy0, gx1, gy1), outline=(70, 125, 158, 165), width=int(1.2 * S))
    glass_finish(im, inner)

    # ---- big knobs flanking the glass
    knob_control(im, 170, 122, 226, 72, 4.0 / 18.0, "GAIN", "+4.0 dB", label_size=19, seat_w=126, value_y=332)
    knob_control(im, 1110, 122, 226, 68, (-1.0 + 12) / 12.0, "CEILING", "-1.0 dB",
                 pointer=AMBER, label_size=19, seat_w=126, value_y=332)

    # ---- bottom band
    d = ImageDraw.Draw(im)
    engraved_rule(d, 44, 376, 1236, 376)
    engraved_rule(d, 240, 398, 240, 580)
    engraved_rule(d, 842, 398, 842, 580)

    text(d, 138, 400, "METHOD", font("cond_b", 16.5), SILK, 2.0)
    for i, (lab, lit) in enumerate([("STEADY", True), ("ADAPTIVE", False), ("FAST", False)]):
        cy = 448 + i * 58
        button(im, (54, cy - 23, 222, cy + 23), lab, lit=lit, size=16)

    knobs = [
        (314, "SMOOTHING", 1.0 / 5.0, "1.0 ms"),
        (462, "TRANSIENT", log_norm(50, 5, 500), "50 ms"),
        (610, "ADAPTIVE", log_norm(250, 20, 2000), "250 ms"),
        (758, "AMOUNT", 0.50, "50 %"),
    ]
    for cx, lab, norm, val in knobs:
        knob_control(im, cx, 400, 478, 50, norm, lab, val, seat_w=112, value_y=564)
    d = ImageDraw.Draw(im)
    text(d, 610, 598, "RELEASE", font("cond_sb", 11.5), FAINT, 4.0)
    engraved_rule(d, 462, 598, 556, 598)      # group bracket: transient..amount
    engraved_rule(d, 664, 598, 758, 598)

    text(d, 1054, 400, "PROTECTION  ·  OUTPUT", font("cond_b", 16.5), SILK, 2.0)
    toggles = [("FREQ ADAPT", True, CYAN), ("BASS GUARD", True, CYAN),
               ("TRUE PEAK", True, AMBER), ("GAIN MATCH", False, CYAN),
               ("DELTA", False, CYAN), ("BYPASS", False, (255, 110, 90))]
    for i, (lab, lit, col) in enumerate(toggles):
        colx = 866 if i % 2 == 0 else 1062
        cy = 448 + (i // 2) * 58
        button(im, (colx, cy - 23, colx + 182, cy + 23), lab, lit=lit, colour=col,
               state="ON" if lit else "OFF", size=15)
    return im

# ---------------------------------------------------------------- EXPERT
def expert_page():
    im = plate()
    top(im, "EXPERT")

    inner = glass(im, (312, 106, 968, 386))
    d = ImageDraw.Draw(im)
    text(d, 342, 138, "METERS", font("cond_b", 14), (150, 200, 225), 3.0, "l", shadow=False)
    for cx, lab, col in [(612, "LUFS-S", (228, 246, 255)), (752, "TRUE PEAK", AMBER),
                         (882, "PEAK", (228, 246, 255))]:
        text(d, cx, 130, lab, font("cond_b", 11.5), (122, 178, 205), 1.6, shadow=False)
        glow_text(im, cx, 156, "--", font("mono", 18), col)
        d = ImageDraw.Draw(im)
    d.line(p(334, 178, 946, 178), fill=(60, 105, 138, 150), width=int(1.2 * S))

    meters = [("TOTAL GR", "0.0 dB", CYAN), ("ADAPTIVE", "0.0 dB", CYAN),
              ("BASS GUARD", "0.0 dB", CYAN), ("LOSS", "0.0 dB", AMBER),
              ("DIST", "0", AMBER)]
    bx0, bx1 = 486, 842
    for i, (lab, val, col) in enumerate(meters):
        cy = 208 + i * 39
        text(d, 342, cy, lab, font("cond_b", 14.5), (190, 220, 238), 1.6, "l", shadow=False)
        # recessed bar track, idle at zero — segmented scale, no fill
        im.alpha_composite(rounded_sprite(bx1 - bx0, 17, 5,
                           [(0, (4, 8, 14)), (0.5, (8, 16, 26)), (1, (12, 24, 38))]),
                           p(bx0, cy - 8.5))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle(p(bx0, cy - 8.5, bx1, cy + 8.5), radius=5 * S,
                            outline=(80, 130, 165, 150), width=int(1.1 * S))
        for k in range(1, 24):
            x = bx0 + (bx1 - bx0) * k / 24
            major = k % 6 == 0
            d.line(p(x, cy - (6 if major else 4), x, cy + (6 if major else 4)),
                   fill=(70, 125, 158, 165 if major else 82), width=int(1.1 * S))
        d.line(p(bx0 + 3, cy - 6, bx0 + 3, cy + 6), fill=col + (235,), width=int(2.4 * S))
        glow_text(im, 862, cy, val, font("mono", 16.5), col, 0.2, "l")
        d = ImageDraw.Draw(im)
    glass_finish(im, inner)

    knob_control(im, 170, 122, 238, 76, 0.75, "LINK", "75 %", label_size=19, seat_w=126, value_y=356)
    knob_control(im, 1110, 122, 238, 72, (120 - 40) / 210.0, "BASS RANGE", "120 Hz",
                 label_size=19, seat_w=126, value_y=356)

    d = ImageDraw.Draw(im)
    engraved_rule(d, 44, 408, 1236, 408)
    for x in (286, 486, 792, 1036):
        engraved_rule(d, x, 430, x, 584)

    ly, by, bh = 442, 524, 38          # label centre, button centre, half height
    # BASS MODE
    text(d, 162, ly, "BASS MODE", font("cond_b", 17), SILK, 2.0)
    button(im, (48, by - bh, 156, by + bh), "FAST", lit=False, size=17, align="c")
    button(im, (168, by - bh, 276, by + bh), "SLOW", lit=True, size=17, align="c")
    # OVERSAMPLE
    d = ImageDraw.Draw(im)
    text(d, 386, ly, "OVERSAMPLE", font("cond_b", 17), SILK, 2.0)
    button(im, (306, by - bh, 466, by + bh), "4×", lit=True, colour=AMBER, state="ON", size=24)
    # LUFS
    d = ImageDraw.Draw(im)
    text(d, 639, ly, "LUFS", font("cond_b", 17), SILK, 2.0)
    for i, (lab, lit) in enumerate([("MOM", False), ("SHORT", True), ("INT", False)]):
        x = 506 + i * 92
        button(im, (x, by - bh, x + 84, by + bh), lab, lit=lit, size=16, align="c", lamp=False)
    # SCOPE
    d = ImageDraw.Draw(im)
    text(d, 914, ly, "SCOPE  ·  dB", font("cond_b", 17), SILK, 2.0)
    for i, (lab, lit) in enumerate([("6", False), ("12", True), ("24", False)]):
        x = 806 + i * 76
        button(im, (x, by - bh, x + 68, by + bh), lab, lit=lit, size=19, align="c", lamp=False)
    # RESET METERS (self-labelled button)
    button(im, (1058, by - bh, 1240, by + bh), "RESET METERS", lit=False, size=16.5,
           align="c", lamp=False)
    return im

if __name__ == "__main__":
    for name, fn in [("limit", limit_page), ("expert", expert_page)]:
        im = fn().convert("RGB")
        assert im.size == (W * S, H * S), im.size
        out = im.resize((W, H), Image.LANCZOS)
        path = os.path.join(HERE, f"{name}.png")
        out.save(path)
        print(path, out.size)
