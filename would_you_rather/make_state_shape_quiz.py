#!/usr/bin/env python3
""""GUESS THE US STATE BY ITS SHAPE (only 1% get #10)" Short (1080x1920), under a minute, no intro, real
earth colours.

Frame one is already round 1. Each state drops in as a chunk of land: real terrain colours on top (desert
in the southwest, grey-brown mountains, green plains and forests in the east, with hill shading) and soil
and rock layers down its sides, over a deep ocean with drifting clouds, under a scan line and a target
reticle. Clues unlock on the beat: an emoji hint, the letter-count tiles, then the first letter. On the
drop the chunk spins and its colours come alive, the name flips in with golden sparks, then the map of the
USA appears and the state flies into its slot with a click: the parchment map fills with real colour a
little more every round. A fun fact and a (made-up, for fun) "% got it" poll follow. #10 is the "only 1%"
one: a red-alert round with a longer countdown, and the twist that the rectangle everyone calls Colorado is
Wyoming (the tiles show 7 letters, not 8). One like call-out after round 3, a quick score screen where the
whole map turns to colour, and a loop back to the start. Borders: Natural Earth 1:10m states with lakes
(public domain).

    python3 make_state_shape_quiz.py
    python3 make_state_shape_quiz.py --stills 0,5,9
    python3 make_state_shape_quiz.py --cover
"""

import argparse
import json
import math
import multiprocessing as mp
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

import brand  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import GOLD, INK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
DATA = os.path.join(HERE, "map_data", "ne_10m_us_states_lakes.geojson")
CARD_Y = 440
SHAPE_C = (540, 930)
SHAPE_BOX = (760, 560)
DEPTH = 30
BADGE_C = (952, 600)
HINT_Y = 1335
TILE_Y = 1448
POLL_Y = 1565
CTA_Y = 1722
MAP_C = (540, 985)
MAP_W = 990
MAP_AT = 0.55                        # seconds after the reveal when the map comes in
FLY = 0.45                           # the state's flight into its slot
POST = 2.7                           # seconds from the reveal to the end of a round
WHITE = (255, 255, 255)
SAND = (232, 216, 172)
PARCH = (234, 222, 188)
BROWN = (52, 40, 28)
CARD_BG = (16, 30, 36)
EARTH_RED = (205, 75, 50)
SCAN = (255, 248, 225)
TIERS = {"EASY": ((125, 196, 92), mc.TIERS["EASY"][1]), "MEDIUM": ((236, 192, 84), mc.TIERS["MEDIUM"][1]),
         "HARD": ((230, 134, 62), mc.TIERS["HARD"][1]), "INSANE": ((212, 78, 52), mc.TIERS["INSANE"][1]),
         "IMPOSSIBLE": ((176, 44, 40), mc.TIERS["IMPOSSIBLE"][1])}
CTA_AFTER, CTA_LINE = (3,), "Got them all? Hit like!"
CONFETTI = [(96, 150, 70), (204, 176, 120), (240, 210, 120), WHITE, (160, 112, 72), (70, 130, 180)]

ROUNDS = [  # state, hint emoji, hint, fact emoji, fact, "% got it" (made up, for fun), tier, prompt, spoken, sticker
    ("Florida", "🐊", "ALLIGATORS", "🏖", "the longest coastline in the lower 48", 97, "EASY",
     "Guess the state! Only one percent get number ten!", "Florida!", "😎"),
    ("Texas", "🤠", "COWBOYS", "⭐", "it was its own country for 9 years", 95, "EASY", "Next one!", "Texas!", "🔥"),
    ("California", "🎬", "HOLLYWOOD", "🌲", "home to the tallest trees on Earth", 91, "EASY", "Too easy?",
     "California!", "🤔"),
    ("Michigan", "🚗", "MOTOR CITY", "🖐", "locals use their hand as a map", 84, "MEDIUM", "Medium level!",
     "Michigan!", "😳"),
    ("Louisiana", "🎷", "JAZZ", "⛪", "it has parishes instead of counties", 72, "MEDIUM", "Think fast!",
     "Louisiana!", "🤯"),
    ("Idaho", "🥔", "POTATOES", "🥔", "it grows about a third of America's potatoes", 58, "MEDIUM", "This one?",
     "Idaho!", "🔥"),
    ("Oklahoma", "🌪", "TORNADOES", "🏜", "its panhandle was once called No Man's Land", 44, "HARD", "Hard level!",
     "Oklahoma!", "😱"),
    ("Maryland", "🦀", "CRABS", "📏", "only 1.8 miles wide at its narrowest point", 23, "HARD", "No way!",
     "Maryland!", "💀"),
    ("West Virginia", "⛏", "COAL MINES", "⛰", "the only state fully inside the Appalachians", 9, "INSANE",
     "Insane level!", "West Virginia!", "🧠"),
    ("Wyoming", "🌋", "YELLOWSTONE", "🐎", "fewer people than any other state", 1, "IMPOSSIBLE",
     "Number ten! Only one percent get this!", "Wyoming! Not Colorado!", "👑"),
]
END_LINE = "Comment your score!"


def fit(im, max_w=920):
    return scaled(im, min(1.0, max_w / im.width))


# ----------------------------------------------------------------------------
# geometry and terrain
# ----------------------------------------------------------------------------
def albers(lon, lat, lon0=-96.0, lat0=37.5, p1=29.5, p2=45.5):
    lon, lat = np.radians(lon), np.radians(lat)
    lon0, lat0, p1, p2 = map(math.radians, (lon0, lat0, p1, p2))
    n = (math.sin(p1) + math.sin(p2)) / 2
    C = math.cos(p1) ** 2 + 2 * n * math.sin(p1)
    rho0 = math.sqrt(C - 2 * n * math.sin(lat0)) / n
    rho = np.sqrt(C - 2 * n * np.sin(lat)) / n
    th = n * (lon - lon0)
    return rho * np.sin(th), rho0 - rho * np.cos(th)


_NOISE = np.random.default_rng(12).random((256, 256)).astype(np.float32)


def vnoise(X, Y):
    """Smooth value noise (wraps every 256 units)."""
    xi = np.floor(X).astype(np.int64)
    yi = np.floor(Y).astype(np.int64)
    xf = (X - xi).astype(np.float32)
    yf = (Y - yi).astype(np.float32)
    u = xf * xf * (3 - 2 * xf)
    v = yf * yf * (3 - 2 * yf)
    x0, x1, y0, y1 = xi & 255, (xi + 1) & 255, yi & 255, (yi + 1) & 255
    return (_NOISE[y0, x0] * (1 - u) + _NOISE[y0, x1] * u) * (1 - v) + \
        (_NOISE[y1, x0] * (1 - u) + _NOISE[y1, x1] * u) * v


def fbm(X, Y, octs):
    s = np.zeros(X.shape, np.float32)
    amp, tot = 0.5, 0.0
    for o in range(octs):
        s += amp * vnoise(X * 2 ** o + o * 17.3, Y * 2 ** o + o * 9.1)
        tot += amp
        amp *= 0.5
    return s / tot


def terrain(X, Y, bounds, s, octs):
    """Natural colours for the land at projected points (X, Y): desert in the southwest, mountains, dry
    plains, green east and forested north, with fine texture and hill shading. s: pixels per unit."""
    x0, y0, x1, y1 = bounds
    u = (X - x0) / (x1 - x0)
    v = (Y - y0) / (y1 - y0)
    n1 = fbm(X * 25 + 5, Y * 25 + 9, 3)
    arid = np.clip((0.5 - u + 0.18 * (n1 - 0.5)) / 0.2, 0, 1)
    desert = arid * np.clip((0.45 - v) / 0.25, 0, 1) * np.clip((0.45 - u) / 0.2, 0, 1)
    rockies = np.exp(-((u - 0.28 + 0.06 * (n1 - 0.5)) / 0.075) ** 2) * np.clip((v - 0.12) / 0.3, 0, 1)
    sierra = np.exp(-((u - 0.06 - 0.06 * (1 - v)) / 0.035) ** 2) * np.clip((v - 0.15) / 0.3, 0, 1)
    appal = np.exp(-((u - 0.83 + 0.12 * (v - 0.5)) / 0.04) ** 2) * np.clip((v - 0.25) / 0.3, 0, 1) * \
        np.clip((0.8 - v) / 0.2, 0, 1)
    mountain = np.clip(rockies + sierra + 0.6 * appal, 0, 1)
    forest = np.clip(np.clip((v - 0.62) / 0.2, 0, 1) * np.clip((u - 0.55) / 0.1, 0, 1)
                     + np.clip((0.12 - u) / 0.06, 0, 1) * np.clip((v - 0.62) / 0.15, 0, 1) + 0.6 * appal, 0, 1)
    green, fcol, plains = np.array([100, 146, 68.]), np.array([62, 108, 54.]), np.array([180, 170, 108.])
    dcol, mcol = np.array([218, 188, 136.]), np.array([140, 126, 106.])
    col = green * (1 - arid[..., None]) + plains * arid[..., None]
    col = col * (1 - forest[..., None]) + fcol * forest[..., None]
    col = col * (1 - desert[..., None]) + dcol * desert[..., None]
    col = col * (1 - 0.75 * mountain[..., None]) + mcol * 0.75 * mountain[..., None]
    col *= (0.84 + 0.32 * fbm(X * 140, Y * 140, octs))[..., None]
    h = fbm(X * 170 + 3, Y * 170 + 7, 4) * (0.3 + 1.3 * mountain)
    gy, gx = np.gradient(h)
    shade = 1 + 0.0016 * s * (gx + gy)                       # light from the north-west
    col *= np.clip(shade, 0.62, 1.38)[..., None]
    return np.clip(col, 0, 255)


def muted(rgb):
    """The question face: the same land, a little washed out."""
    g = rgb.mean(-1, keepdims=True)
    return np.clip((rgb * 0.75 + g * 0.25) * 1.02, 0, 255)


class States:
    """The states in an Albers equal-area projection (y up). poly[name] = [[outer, hole, ...], ...]."""

    def __init__(self):
        d = json.load(open(DATA))
        self.poly = {}
        for f in d["features"]:
            g = f["geometry"]
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            out = []
            for poly in polys:
                rings = []
                for r in poly:
                    a = np.array(r, float)
                    x, y = albers(a[:, 0], a[:, 1])
                    rings.append(np.stack([x, y], 1))
                out.append(rings)
            self.poly[f["properties"]["name"]] = out
        self.lower48 = [n for n in self.poly if n not in ("Alaska", "Hawaii")]
        self.bounds = self.bbox(self.lower48)

    def bbox(self, names):
        pts = np.concatenate([p[0] for n in names for p in self.poly[n]])
        return pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()

    def mask(self, names, x0, y1, s, size, ss=2, dx=0.0, dy=0.0):
        """An L mask of the states: map x -> (x - x0) * s + dx, y -> (y1 - y) * s + dy (pixels, at ss)."""
        m = Image.new("L", (size[0] * ss, size[1] * ss))
        d = ImageDraw.Draw(m)
        for n in names:
            for poly in self.poly[n]:
                for j, r in enumerate(poly):
                    pts = list(zip((((r[:, 0] - x0) * s + dx) * ss).tolist(), (((y1 - r[:, 1]) * s + dy) * ss).tolist()))
                    if len(pts) > 2:
                        d.polygon(pts, fill=255 if j == 0 else 0)
        return m

    def land(self, x0, y1, s, size, dx, dy, octs):
        """Terrain colours for a pixel grid with the same mapping as mask() (at 1x)."""
        ys, xs = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
        X = x0 + (xs - dx) / s
        Y = y1 - (ys - dy) / s
        return terrain(X, Y, self.bounds, s, octs)


STRATA = [(0.0, (74, 96, 50)), (0.14, (126, 88, 56)), (0.5, (152, 116, 80)), (0.8, (94, 84, 76))]


def strata_col(f):
    col = STRATA[0][1]
    for at, c in STRATA:
        if f >= at:
            col = c
    return tuple(int(v * (1 - 0.28 * f)) for v in col)


def state_sprite(st, name, box=SHAPE_BOX, depth=DEPTH):
    """The state as a chunk of land: terrain on top, soil and rock layers down the side.
    Returns (question sprite, answer sprite, glow, anchor of the top face's bbox centre, scale px/unit)."""
    x0, y0, x1, y1 = st.bbox([name])
    s = min(box[0] / (x1 - x0), box[1] / (y1 - y0))
    w, h = int((x1 - x0) * s), int((y1 - y0) * s)
    pad = 40
    size = (w + 2 * pad, h + 2 * pad + depth)
    m = st.mask([name], x0, y1, s, size, 2, pad, pad).resize(size, Image.LANCZOS)
    rgb = st.land(x0, y1, s, size, pad, pad, 6)
    out = []
    for face in (muted(rgb), rgb):
        spr = Image.new("RGBA", size)
        for k in range(depth, 0, -1):                        # the cut-away side: grass, soil, clay, rock
            spr.paste(Image.new("RGBA", size, strata_col(k / depth) + (255,)), (0, k), m)
        top = Image.fromarray(face.astype(np.uint8)).convert("RGBA")
        spr.paste(top, (0, 0), m)
        edge = Image.fromarray(np.clip(np.asarray(m.filter(ImageFilter.MaxFilter(3))).astype(np.int16)
                                       - np.asarray(m).astype(np.int16) // 2, 0, 255).astype(np.uint8))
        spr.paste(Image.new("RGBA", size, BROWN + (255,)), (0, 0), edge)
        out.append(spr)
    glow = Image.new("RGBA", (size[0] + 120, size[1] + 120), (255, 246, 220, 0))
    gm = Image.new("L", glow.size)
    gm.paste(m, (60, 60))
    glow.putalpha(gm.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(22))
                  .point(lambda v: v * 150 // 255))
    return out[0], out[1], glow, (pad + w / 2, pad + h / 2), s


class USMap:
    """The lower 48 as an old parchment map; found states show their real colours."""

    def __init__(self, st, width=MAP_W, center=MAP_C):
        self.st = st
        self.names = st.lower48
        x0, y0, x1, y1 = st.bbox(self.names)
        self.x0, self.y1 = x0, y1
        self.s = width / (x1 - x0)
        self.w, self.h = int((x1 - x0) * self.s), int((y1 - y0) * self.s)
        self.pad = 16
        self.size = (self.w + 2 * self.pad, self.h + 2 * self.pad)
        self.center = center
        big = (self.size[0] * 2, self.size[1] * 2)
        rgb = st.land(x0, y1, self.s * 2, big, self.pad * 2, self.pad * 2, 5)
        self.land = Image.fromarray(rgb.astype(np.uint8)).convert("RGBA")
        self.cache = {}

    def to_screen(self, x, y):
        return (self.center[0] - self.size[0] / 2 + self.pad + (x - self.x0) * self.s,
                self.center[1] - self.size[1] / 2 + self.pad + (self.y1 - y) * self.s)

    def slot(self, name):
        x0, y0, x1, y1 = self.st.bbox([name])
        return self.to_screen((x0 + x1) / 2, (y0 + y1) / 2)

    def mask(self, names):
        group = list(names)
        if "Maryland" in group:
            group.append("District of Columbia")
        return self.st.mask(group, self.x0, self.y1, self.s, self.size, 2, self.pad, self.pad)

    def render(self, found):
        key = tuple(sorted(found))
        if key in self.cache:
            return self.cache[key]
        ss = 2
        big = (self.size[0] * ss, self.size[1] * ss)
        im = Image.new("RGBA", big)
        sh = self.mask(self.names).filter(ImageFilter.GaussianBlur(10))   # a soft shadow on the sea
        shadow = Image.new("RGBA", big, (0, 10, 25, 0))
        shadow.putalpha(sh.point(lambda v: v * 120 // 255))
        im.alpha_composite(shadow, (8, 14))
        im.paste(Image.new("RGBA", big, PARCH + (255,)), (0, 0), self.mask(self.names))
        if found:
            im.paste(self.land, (0, 0), self.mask(found))
        d = ImageDraw.Draw(im)
        for n in self.names:                                 # borders
            for poly in self.st.poly[n]:
                r = poly[0]
                pts = list(zip((((r[:, 0] - self.x0) * self.s + self.pad) * ss).tolist(),
                               (((self.y1 - r[:, 1]) * self.s + self.pad) * ss).tolist()))
                if len(pts) > 2:
                    d.line(pts + [pts[0]], fill=(150, 122, 88, 255) if n not in found else (250, 244, 228, 255),
                           width=3 if n not in found else 4)
        out = im.resize(self.size, Image.LANCZOS)
        self.cache[key] = out
        return out

    def slot_glow(self, name):
        m = self.mask([name]).resize(self.size, Image.LANCZOS)
        g = Image.new("RGBA", self.size, (255, 226, 130, 0))
        g.putalpha(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(4)))
        return g


# ----------------------------------------------------------------------------
# look and sound
# ----------------------------------------------------------------------------
class OceanBg:
    """Deep ocean seen from above: shimmering water and slow clouds drifting over it."""

    def __init__(self):
        self.base = mv.vgradient(W, H, (18, 66, 108), (6, 30, 60)).convert("RGBA")
        tw, th = W * 2, H // 2
        ys, xs = np.mgrid[0:th, 0:tw].astype(np.float32)
        X = xs / tw * 256 * 6                                # wraps exactly across the tile's width
        Y = ys / tw * 256 * 6
        n = fbm(X / 40, Y / 40, 3)
        a = np.zeros((th, tw, 4), np.uint8)
        a[..., :3] = (120, 180, 225)
        a[..., 3] = (np.clip((n - 0.45) * 160, 0, 26)).astype(np.uint8)
        self.water = Image.fromarray(a, "RGBA").filter(ImageFilter.GaussianBlur(6)).resize((tw, H), Image.BICUBIC)
        r = random.Random(5)
        self.clouds = []
        for _ in range(7):
            cw, ch = int(r.uniform(260, 520)), int(r.uniform(90, 170))
            c = Image.new("RGBA", (cw + 120, ch + 120))
            cd = ImageDraw.Draw(c)
            for _ in range(6):
                bx, by = r.uniform(60, cw), r.uniform(60, ch)
                br = r.uniform(40, 90)
                cd.ellipse((bx - br, by - br * 0.6, bx + br, by + br * 0.6), fill=(255, 255, 255, 70))
            self.clouds.append((c.filter(ImageFilter.GaussianBlur(24)), r.uniform(0, W), r.uniform(0, H),
                                r.uniform(14, 30)))
        self.vig = mm.shade_overlay(0.8)

    def render(self, T, strobe=0.0, red=0.0):
        im = self.base.copy()
        off = int((T * 18) % W)
        im.alpha_composite(self.water.crop((off, 0, off + W, H)))
        for c, x0, y0, sp in self.clouds:
            x = (x0 + sp * T) % (W + 600) - 300
            paste_center(im, c, x, y0)
        if red > 0.01:
            im.alpha_composite(Image.new("RGBA", (W, H), (140, 10, 10, int(110 * red))))
        im.alpha_composite(self.vig)
        if strobe > 0.01:
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 250, 235, int(36 * strobe))))
        return im


class Fireworks:
    """Golden sparks."""

    def __init__(self, seed, n=4, cx=SHAPE_C[0], cy=SHAPE_C[1]):
        r = random.Random(seed)
        self.bursts = []
        for i in range(n):
            col = r.choice([(255, 222, 120), WHITE, (255, 176, 80), (240, 236, 200)])
            x, y = cx + r.uniform(-380, 380), cy + r.uniform(-420, 120)
            parts = [(r.uniform(0, 2 * math.pi), r.uniform(250, 520)) for _ in range(42)]
            self.bursts.append((0.06 + i * 0.16, x, y, col, parts))

    def draw(self, im, k):
        d = ImageDraw.Draw(im, "RGBA")
        for t0, x, y, col, parts in self.bursts:
            tt = k - t0
            if not 0 < tt < 1.1:
                continue
            a = int(255 * (1 - tt / 1.1) ** 1.2)
            for ang, sp in parts:
                e = 1 - math.exp(-tt * 3.2)
                px = x + math.cos(ang) * sp * e
                py = y + math.sin(ang) * sp * e + 160 * tt * tt
                qx = x + math.cos(ang) * sp * e * 0.8
                qy = y + math.sin(ang) * sp * e * 0.8 + 160 * tt * tt
                d.line((qx, qy, px, py), fill=col + (a // 2,), width=4)
                r_ = 5 * (1 - tt / 1.1) + 2
                d.ellipse((px - r_, py - r_, px + r_, py + r_), fill=col + (a,))
            if tt < 0.12:
                fr = 90 * tt / 0.12
                d.ellipse((x - fr, y - fr, x + fr, y + fr), fill=(255, 250, 230, int(160 * (1 - tt / 0.12))))


def sfx_firework(seed=1):
    t = np.arange(int(1.3 * SR)) / SR
    rng = np.random.default_rng(seed)
    wl = 0.28
    f = 1300 + 1500 * np.clip(t / wl, 0, 1) + 40 * np.sin(2 * np.pi * 30 * t)
    whistle = np.sin(2 * np.pi * np.cumsum(f) / SR) * (t < wl) * 0.25 * np.clip(t / 0.05, 0, 1)
    tb = np.clip(t - wl, 0, None)
    n = rng.standard_normal(len(t))
    bang = (mv.lowpass(n, 1800) * 2.2 + np.sin(2 * np.pi * np.cumsum(55 + 90 * np.exp(-tb * 30)) / SR)) \
        * np.exp(-tb * 9) * (t >= wl)
    crackle = np.zeros_like(t)
    for at in rng.uniform(wl + 0.15, 1.2, 40):
        i = int(at * SR)
        k = np.arange(min(300, len(t) - i))
        crackle[i:i + len(k)] += rng.uniform(0.2, 0.7) * np.exp(-k / 40) * rng.standard_normal(len(k))
    x = whistle + bang + mv.highpass(crackle, 2500) * 0.6
    return x / (np.abs(x).max() + 1e-9)


def sfx_slot():
    """The state clicking into its slot."""
    t = np.arange(int(0.35 * SR)) / SR
    thunk = np.sin(2 * np.pi * np.cumsum(120 + 200 * np.exp(-t * 40)) / SR) * np.exp(-t * 22)
    n = np.random.default_rng(3).standard_normal(len(t))
    click = mv.highpass(n, 2500) * np.exp(-t * 150)
    x = thunk + 0.8 * click
    return x / (np.abs(x).max() + 1e-9)


def sfx_scan():
    t = np.arange(int(0.18 * SR)) / SR
    x = np.sin(2 * np.pi * (2400 + 2400 * t / 0.18) * t) * np.exp(-t * 18)
    return x / (np.abs(x).max() + 1e-9)


def question_card():
    a = join(rtext("GUESS THE STATE", 70, stroke=7), emoji("🇺🇸", 64), gap=12)
    b = rtext("BY ITS SHAPE", 54, fill=GOLD, stroke=6)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 34, 40, CARD_BG + (236,),
                        outline=SAND + (255,), width=5)
    stripe = Image.new("RGBA", card.size)                     # a thin forest / sand / ocean line
    sd = ImageDraw.Draw(stripe)
    y = 16 + a.height + 4
    w3 = (card.width - 120) / 3
    for i, c in enumerate(((96, 150, 70), (214, 186, 130), (70, 130, 180))):
        sd.rectangle((60 + i * w3, y, 60 + (i + 1) * w3, y + 5), fill=c + (255,))
    card.alpha_composite(stripe)
    paste_center(card, a, card.width / 2, 16 + a.height / 2)
    paste_center(card, b, card.width / 2, 22 + a.height + b.height / 2 + 6)
    return card


def chip(e, text, outline, fill=WHITE, size=46):
    body = join(emoji(e, size + 8), rtext(text, size, fill=fill, stroke=5), gap=12)
    body = scaled(body, min(1.0, 960 / body.width))
    card = rounded_card(body.width + 52, body.height + 24, (body.height + 24) // 2, CARD_BG + (240,),
                        outline=outline + (255,), width=5)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


_POLL = {}


def poll_card(p, final, special=False):
    key = (p, final, special)
    if key in _POLL:
        return _POLL[key]
    w, h = 760, 100
    card = rounded_card(w, h, 50, CARD_BG + (242,), outline=(GOLD if special else SAND) + (255,), width=5)
    d = ImageDraw.Draw(card)
    bx0, bx1, by0, by1 = 30, w - 30, 64, 82
    d.rounded_rectangle((bx0, by0, bx1, by1), 9, fill=(46, 62, 66, 255))
    col = (110, 186, 80) if final >= 60 else (236, 186, 70) if final >= 20 else EARTH_RED
    if p > 0:
        d.rounded_rectangle((bx0, by0, bx0 + max(18, (bx1 - bx0) * p / 100), by1), 9, fill=col + (255,))
    label = f"ONLY {p}% GOT IT" if special else f"{p}% GOT IT"
    t = join(emoji("👑" if special else "📊", 40), rtext(label, 40, fill=GOLD if special else WHITE, stroke=4), gap=10)
    paste_center(card, t, w / 2, 34)
    _POLL[key] = card
    return card


def stamp(text, col=(200, 30, 40)):
    t = rtext(text, 62, fill=col + (255,), stroke=0)
    w, h = t.width + 60, t.height + 40
    s = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(s)
    d.rounded_rectangle((4, 4, w - 5, h - 5), 18, outline=col + (255,), width=7)
    s.alpha_composite(t, (30, 20))
    a = np.asarray(s.getchannel("A")).astype(np.float32)
    a *= np.where(np.random.default_rng(len(text)).random(a.shape) < 0.12, 0.35, 1.0)
    s.putalpha(Image.fromarray(a.astype(np.uint8)))
    under = Image.new("RGBA", (w + 20, h + 20))
    ImageDraw.Draw(under).rounded_rectangle((10, 10, w + 9, h + 9), 20, fill=(250, 244, 228, 235))
    under.alpha_composite(s, (10, 10))
    return under


def reticle(im, cx, cy, w, h, k, col=SAND):
    """Target brackets around the shape."""
    d = ImageDraw.Draw(im)
    L = 60
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    a = int(230 * k)
    for (x, y, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line((x, y, x + sx * L, y), fill=col + (a,), width=7)
        d.line((x, y, x, y + sy * L), fill=col + (a,), width=7)


class Tiles(mm.Tiles):
    """Letter tiles in sand and earth tones."""

    def __init__(self, name):
        super().__init__(name, False)
        T = self.T
        self.blank = rounded_card(T, T, T // 5, (18, 32, 38, 220), outline=SAND + (255,), width=3)
        self.done = rounded_card(T, T, T // 5, (250, 244, 228, 255), outline=BROWN + (255,), width=4)
        f = rfont(int(T * 0.68))
        for ch in set(name.replace(" ", "")):
            a = self.done.copy()
            ImageDraw.Draw(a).text((T / 2, T / 2 + 2), ch, font=f, fill=INK, anchor="mm")
            self.letter[ch] = a
            b = self.blank.copy()
            ImageDraw.Draw(b).text((T / 2, T / 2 + 2), ch, font=f, fill=GOLD, anchor="mm")
            self.hint[ch] = b

    def draw(self, im, t_hint, t_reveal, t_first=-1.0, y=TILE_Y):
        x0 = W / 2 - self.width / 2
        for i, (ch, x) in enumerate(self.pos):
            k_in = ease_out_back((t_hint - 0.02 * i) / 0.25)
            if k_in <= 0.01:
                continue
            tr = t_reveal - 0.035 * i
            pop = 1.0
            if tr > 0:
                if tr < 0.07:
                    img, sy = self.blank, 1 - tr / 0.07
                else:
                    img, sy = self.letter[ch], ease_out_back((tr - 0.07) / 0.15)
            else:
                img = self.hint[ch] if (i == 0 and t_first >= 0) else self.blank
                sy = 1.0
                if i == 0 and 0 <= t_first < 0.25:
                    pop = 1 + 0.6 * (1 - ease_out_cubic(t_first / 0.25))
            sy = max(0.05, sy) * min(1.0, k_in)
            s = self.T * min(1.0, k_in) * pop
            tile = img.resize((max(1, int(s)), max(1, int(self.T * sy * pop))), Image.BILINEAR)
            paste_center(im, tile, x0 + x, y)


def band_over(img, ph, diag=False, col=SCAN, width=0.05, strength=200):
    """A bright band (scan line, or a diagonal shine) across the opaque part of img."""
    a = np.asarray(img.getchannel("A")).astype(np.float32) / 255
    h, w = a.shape
    yy = np.arange(h)[:, None] / h
    if diag:
        xx = np.arange(w)[None, :] / w
        coord = (xx + yy) / 2
    else:
        coord = yy
    band = np.clip(1 - np.abs(coord - ph) / width, 0, 1) * a
    if band.max() > 0:
        sc = Image.new("RGBA", img.size, col + (0,))
        sc.putalpha(Image.fromarray((band * strength).astype(np.uint8)))
        img.alpha_composite(sc)
    return img


# ----------------------------------------------------------------------------
# rounds
# ----------------------------------------------------------------------------
class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, found_before, ui, tts):
        super().__init__()
        name, hem, hint, fem, fact, pct, tier, prompt, said, stick = r
        self.idx, self.ui, self.name, self.tier = idx, ui, name, tier
        self.first = idx == 1
        self.last = idx == len(ROUNDS)
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.pct = pct
        v_q = tts.say(prompt, speed=1.18) if tts else None
        v_a = tts.say(said, speed=1.12) if tts else None
        q_len = len(v_q) / SR if v_q is not None else 1.0
        n = 5 if self.last else 3
        c0 = max(2, math.ceil((0.1 + q_len + 0.15) / B) - n)  # the answer never talks over the question
        self.count_beats = list(range(c0, c0 + n))
        self.reveal = (c0 + n) * B
        self.c1, self.c3 = self.count_beats[0] * B, self.count_beats[-2] * B
        self.cta_at = 1.5
        self.dur = math.ceil((self.reveal + POST) / B) * B
        if self.cta:
            self.dur = math.ceil((self.reveal + self.cta_at + 1.6) / B) * B
        st, umap = ui["states"], ui["map"]
        self.q_spr, self.a_spr, self.glow, self.anchor, self.s_q = state_sprite(st, name)
        self.shadow = Image.new("RGBA", (self.q_spr.width + 80, self.q_spr.height + 80))
        sm = Image.new("L", self.shadow.size)
        sm.paste(self.q_spr.getchannel("A"), (40, 40))
        self.shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(16)).point(lambda v: v * 160 // 255))
        self.map_before = umap.render(found_before)
        self.map_after = umap.render(found_before + [name])
        self.glow_slot = umap.slot_glow(name)
        self.slot = umap.slot(name)
        self.s_ratio = umap.s / self.s_q
        self.tiles = Tiles(name.upper())
        self.hint = chip(hem, f"HINT: {hint}", GOLD, fill=GOLD)
        fs = 44
        while rfont(fs).getlength(fact) > 820 and fs > 28:
            fs -= 1
        self.fact = chip(fem, fact, SAND, size=fs)
        self.opener = chip("💀", "ONLY 1% GET #10", EARTH_RED, fill=(255, 150, 120)) if self.first else None
        self.sticker = emoji(stick, 140)
        self.tcol, e = TIERS[tier]
        self.count = rtext(f"{idx}/{len(ROUNDS)}", 46, fill=GOLD if self.last else WHITE, stroke=5)
        tag_t = "1% ONLY" if self.last else tier
        self.tag = rounded_card(int(rfont(30).getlength(tag_t)) + 44, 48, 24, (EARTH_RED if self.last else
                                                                              self.tcol) + (255,),
                                outline=INK + (255,), width=3)
        ImageDraw.Draw(self.tag).text((self.tag.width / 2, 25), tag_t, font=rfont(30), fill=INK, anchor="mm")
        self.level_up = (tier != prev_tier and idx > 1) or self.last
        self.banner = None
        if self.level_up:
            if self.last:
                self.banner = fit(join(rtext("#10: ONLY 1% GET THIS", 84, fill=(255, 110, 80), stroke=10),
                                       emoji("💀", 90)), 1010)
            else:
                self.banner = join(rtext(f"{tier}!", 100, fill=self.tcol, stroke=10), emoji(e, 96))
            self.sounds += [(0.0, mq.sfx_glitch(), 0.9), (0.02, mq.sfx_boom(), 0.7), (0.05, mq.sfx_levelup(), 0.6)]
        self.not_co = stamp("NOT COLORADO!").rotate(-7, Image.BICUBIC, expand=True) if self.last else None
        self.badge_q = mv.circle(140, WHITE + (255,))
        ImageDraw.Draw(self.badge_q).text((70, 74), "?", font=rfont(96), fill=INK, anchor="mm")
        self.badges = {}
        for k in range(1, n + 1):
            bd = mv.circle(140, WHITE + (255,))
            ImageDraw.Draw(bd).text((70, 74), str(k), font=rfont(100), fill=(200, 50, 40) if k == 1 else INK,
                                    anchor="mm")
            self.badges[k] = bd
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        self.fw = Fireworks(idx * 17)
        self.fw2 = Fireworks(idx * 23 + 5, 3, *self.slot)
        rr = random.Random(idx * 71)
        self.conf = [(rr.uniform(-1, 1) * 700, rr.uniform(-1300, -450), rr.randint(12, 26), rr.choice(CONFETTI),
                      rr.uniform(0, 3)) for _ in range(50)]
        # sounds
        self.sounds += [(0.0, mv.sfx_whoosh(0.4), 0.8), (0.03, mq.sfx_boom(), 0.7), (0.3, sfx_slot(), 0.6)]
        self.sounds += [(self.c1, mv.sfx_pop(), 0.8), (self.c1, mv.sfx_whoosh(0.3), 0.5),
                        (self.c3, mq.sfx_pling(), 0.6), (self.c3, mv.sfx_click(), 0.8)]
        for b in range(1, self.count_beats[0]):
            self.sounds.append((b * B, sfx_scan(), 0.25))
        for j, b in enumerate(self.count_beats):
            self.sounds.append((b * B, mq.sfx_tock(high=j == n - 1), 0.9))
            if self.danger:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds.append((self.count_beats[-1] * B, mq.sfx_boom(), 0.6))
        self.sounds.append((self.reveal - 1.0 * B, mv.sfx_riser(1.0 * B), 0.6))
        rv0, m0 = self.reveal, self.reveal + MAP_AT
        self.sounds += [(rv0, mq.sfx_boom(), 1.0), (rv0, mv.sfx_whoosh(0.3), 0.7), (rv0 + 0.03, mv.sfx_ding(), 0.8),
                        (rv0 - 0.22, sfx_firework(idx), 0.6), (m0, mv.sfx_whoosh(0.5), 0.8),
                        (m0 + FLY, sfx_slot(), 1.0), (m0 + FLY, mq.sfx_boom(), 0.6),
                        (m0 + FLY + 0.02, mq.sfx_pling(), 0.6), (m0 + FLY + 0.12, mv.sfx_pop(), 0.7),
                        (m0 + 0.75, mv.sfx_pop(), 0.7), (self.dur - 0.25, mv.sfx_whoosh(0.35), 0.6)]
        for j in range(8):
            self.sounds.append((m0 + 0.75 + 0.05 * j, mv.sfx_click(), 0.25))
        if self.last:
            self.sounds += [(rv0 + 0.4, mq.sfx_glitch(), 0.7), (rv0 + 0.4, mq.sfx_boom(), 0.8)]
        for i in range(len(self.tiles.pos)):
            self.sounds.append((rv0 + 0.1 + 0.035 * i, mv.sfx_click(), 0.4))
        if tts:
            self.voices.append((0.1, v_q))
            self.voices.append((rv0 + 0.1, v_a))
            if self.cta:
                self.voices.append((rv0 + self.cta_at, tts.say(CTA_LINE, speed=1.12)))
        if self.cta:
            self.cta_card = rounded_card(820, 196, 98, CARD_BG + (240,), outline=SAND + (255,), width=6)
            paste_center(self.cta_card, rtext(f"GOT {idx}/{idx} SO FAR?", 52, fill=GOLD, stroke=5), 490, 64)
            paste_center(self.cta_card, rtext("LIKE THIS VIDEO!", 64, stroke=6), 490, 132)
            self.thumb = emoji("👍", 132)
            ca = rv0 + self.cta_at
            self.sounds += [(ca, mv.sfx_pop(), 0.9), (ca + 0.02, mq.sfx_pling(), 0.5), (ca + 0.45, mv.sfx_click(), 0.8)]

    def shape_layer(self, im, t, T, rv):
        """The chunk of land: drops in spinning (round 1: already there, slamming down), floats while you
        think, spins and comes alive on the drop, then flies into its slot on the map."""
        mp_ = rv - MAP_AT
        if mp_ > FLY:
            return
        cx, cy = SHAPE_C
        if rv <= 0:
            spr = self.q_spr
            if self.first:
                k_in = clamp(t / 0.25)
                sx = 1.0
                s = (1.45 - 0.45 * ease_out_cubic(k_in)) * (1 + 0.015 * beat_pulse(T))
                rot = 3 * math.sin(T * 1.3) * clamp((t - 0.25) / 0.3) + (1 - ease_out_cubic(k_in)) * -10
                bob = 10 * math.sin(T * 2.0) * clamp((t - 0.25) / 0.3)
            else:
                k_in = clamp(t / 0.35)
                sx = abs(math.cos((1 - ease_out_cubic(k_in)) * 2 * math.pi)) if k_in < 1 else 1.0
                s = (0.3 + 0.7 * ease_out_back(k_in, 1.4)) * (1 + 0.015 * beat_pulse(T))
                rot = 3 * math.sin(T * 1.3) * clamp((t - 0.35) / 0.3) + (1 - ease_out_cubic(k_in)) * 30
                bob = 10 * math.sin(T * 2.0) - 700 * (1 - ease_out_cubic(k_in))
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.2:
                    s *= 1 + 0.05 * (1 - ease_out_cubic(tb / 0.2))
        else:
            fk = clamp(rv / 0.35)
            sx = abs(math.cos(math.pi * ease_in_out(fk)))
            spr = self.q_spr if fk < 0.5 else self.a_spr
            s = 1 + 0.12 * math.sin(math.pi * fk) + 0.04 * clamp((rv - 0.35) / 0.3)
            rot = 2 * math.sin(T * 1.3)
            bob = 8 * math.sin(T * 2.0)
        ax, ay = self.anchor
        if mp_ > 0:                                          # fly into the slot
            k = ease_in_out(clamp(mp_ / FLY))
            s = s + (self.s_ratio - s) * k
            cx = cx + (self.slot[0] - cx) * k
            cy = cy + (self.slot[1] - cy) * k
            rot *= 1 - k
            bob *= 1 - k
            sx = 1.0
        w = max(1, int(spr.width * s * sx))
        hgt = max(1, int(spr.height * s))
        if mp_ <= 0:
            gl = self.glow.resize((max(1, int(self.glow.width * s * sx)), max(1, int(self.glow.height * s))),
                                  Image.BILINEAR)
            paste_center(im, gl, cx, cy + bob, 0.95 if rv > 0 else 0.45)
            sh = self.shadow.resize((max(1, int(self.shadow.width * s * sx)), max(1, int(self.shadow.height * s))),
                                    Image.BILINEAR)
            paste_center(im, sh, cx + 12, cy + 44 + bob * 0.3)
        img = spr.resize((w, hgt), Image.BILINEAR)
        if rv <= 0 and t > 0.4:                              # a scan line runs down the land every beat
            band_over(img, (T / B) % 1.0, strength=170)
        if 0.3 < rv < 0.75:                                  # a shine sweeps across as it comes alive
            band_over(img, -0.1 + 1.3 * (rv - 0.3) / 0.45, diag=True, col=WHITE, width=0.07, strength=170)
        if abs(rot) > 0.05:
            img = img.rotate(rot, Image.BICUBIC, expand=True)
        ox = (ax - spr.width / 2) * s * sx
        oy = (ay - spr.height / 2) * s
        paste_center(im, img, cx - ox, cy - oy + bob)
        if rv <= 0 and t > 0.3:
            kr = ease_out_back(clamp((t - 0.3) / 0.3), 2.0) * (1 + 0.05 * beat_pulse(T))
            rw, rh = (spr.width - 60) * s * kr + 40, (spr.height - 60) * s * kr + 40
            reticle(im, cx, cy + bob, rw, rh, min(1.0, kr), (235, 90, 60) if self.danger else SAND)

    def render(self, t, header=True):
        T = self.t0 + t
        rv = t - self.reveal
        mp_ = rv - MAP_AT
        ui = self.ui
        red = (0.35 + 0.35 * beat_pulse(T)) if (self.last and rv <= 0 and t > 0.3) else 0.0
        strobe = 0.3 * beat_pulse(T) + (0.9 * (1 - clamp(rv / 0.25)) if rv > 0 else 0)
        im = ui["bg"].render(T, strobe=strobe, red=red)
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if mp_ > 0:                                          # the map of the USA
            km = ease_out_cubic(clamp(mp_ / 0.3))
            mimg = self.map_after if mp_ > FLY else self.map_before
            sc = 1.12 - 0.12 * km
            m2 = scaled(mimg, sc * (1 + 0.006 * beat_pulse(T)))
            im.alpha_composite(Image.new("RGBA", (W, H), (2, 14, 30, int(110 * km))))
            paste_center(im, m2, MAP_C[0], MAP_C[1], km)
            if mp_ < FLY:
                paste_center(im, self.glow_slot, MAP_C[0], MAP_C[1], (0.4 + 0.6 * beat_pulse(T)) * km)
            else:
                kl = mp_ - FLY
                if kl < 0.5:                                 # ring and glow where it lands
                    d = ImageDraw.Draw(im, "RGBA")
                    for j in range(3):
                        tl = kl - 0.08 * j
                        if 0 < tl < 0.45:
                            r_ = 20 + 220 * ease_out_cubic(tl / 0.45)
                            x, y = self.slot
                            d.ellipse((x - r_, y - r_, x + r_, y + r_),
                                      outline=(255, 236, 180, int(255 * (1 - tl / 0.45))), width=8)
                    paste_center(im, self.glow_slot, MAP_C[0], MAP_C[1], 1 - kl / 0.5)
                self.fw2.draw(im, kl)
        if rv > 0 and mp_ < 0.3:
            self.fw.draw(im, rv + 0.25)
        self.shape_layer(im, t, T, rv)
        if t < 0.4 and not self.first:
            im.alpha_composite(cq.speed_lines(1 - t / 0.4, self.idx, SHAPE_C))
        d = ImageDraw.Draw(im)
        if header:
            paste_center(im, self.count, 92 + (12 if self.idx >= 10 else 0), 222)
            x0, x1, y, bh = 175, 1000, 222, 22
            frac = 1.0 if t < 0.2 else max(0.0, 1 - (t - 0.2) / (self.reveal - 0.2))
            d.rounded_rectangle((x0 - 5, y - bh / 2 - 5, x1 + 5, y + bh / 2 + 5), 16, fill=CARD_BG + (235,))
            colr = (125, 196, 92) if frac > 0.6 else (236, 186, 70) if frac > 0.3 else EARTH_RED
            if frac > 0.01:
                d.rounded_rectangle((x0, y - bh / 2, x0 + (x1 - x0) * frac, y + bh / 2), 11, fill=colr + (255,))
            paste_center(im, self.tag, x0 + self.tag.width / 2, 285)
            nk = self.idx if rv > 0 else self.idx - 1
            if nk > 0:
                sc = 1 + 0.5 * (1 - ease_out_cubic(rv / 0.25)) if 0 < rv < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc), x1 - stk.width / 2 + 10, 288)
        kc = 1.0 if self.first else ease_out_back(clamp((t - 0.03) / 0.25), 1.6)
        if kc > 0.01:
            paste_center(im, scaled(ui["card"], kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y)
        if rv <= 0 and t > 0.3:                              # countdown badge
            badge = self.badge_q
            for j, b in enumerate(self.count_beats):
                tb = t - b * B
                if 0 <= tb < B:
                    badge = scaled(self.badges[len(self.count_beats) - j], 1 + 0.25 * (1 - ease_out_cubic(tb / 0.14)))
            kb = ease_out_back(clamp((t - 0.3) / 0.25), 2.0)
            paste_center(im, scaled(badge, kb * (1 + 0.06 * beat_pulse(T))), *BADGE_C)
        sk = ease_out_back((rv - 0.35) / 0.25, 2.2) if rv > 0 else 0
        if sk > 0.01:
            paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                         *BADGE_C)
        if self.opener is not None and rv < 0.3:             # round 1 tells you what's coming
            ko = (1 + 0.04 * beat_pulse(T)) * (1 - ease_in_cubic(clamp(rv / 0.3)) if rv > 0 else 1.0)
            paste_center(im, scaled(self.opener, max(0.01, ko)), W / 2, POLL_Y)
        # clues: the hint, then the fact
        if t >= self.c1 and mp_ < 0.4:
            kh = ease_out_back(clamp((t - self.c1) / 0.3), 1.8)
            out = ease_in_cubic(clamp((mp_ - 0.15) / 0.25)) if mp_ > 0 else 0
            paste_center(im, scaled(self.hint, max(0.01, kh)), W / 2 + (1 - min(1.0, kh)) * 600 - out * 900, HINT_Y)
        kf = ease_out_back((mp_ - 0.5) / 0.3, 2.0) if mp_ > 0 else 0
        if kf > 0.01:
            paste_center(im, scaled(self.fact, kf), W / 2, HINT_Y)
        self.tiles.draw(im, t - 0.3, rv, t - self.c3 if t >= self.c3 else -1.0)
        kp = mp_ - 0.75
        cta_on = self.cta and rv > self.cta_at
        if kp > 0:                                           # the (made-up, for fun) poll fills up
            k = ease_out_cubic(clamp(kp / 0.45))
            p = int(round(self.pct * k))
            ks = ease_out_back(clamp(kp / 0.25), 2.0)
            paste_center(im, scaled(poll_card(p, self.pct, self.last), ks), W / 2, POLL_Y)
        if self.not_co is not None and rv > 0.4 and mp_ < 0.25:
            ka = rv - 0.4
            s = 1.7 - 0.7 * ease_out_cubic(clamp(ka / 0.12))
            paste_center(im, scaled(self.not_co, s), W / 2, 1150, min(1.0, ka / 0.06) * (1 - clamp(mp_ / 0.25)))
        if self.banner is not None and 0.05 < t < 0.95:
            tb = t - 0.05
            sc = 1 + 1.0 * (1 - ease_out_cubic(tb / 0.16))
            a = clamp(tb / 0.06) * (1 - clamp((tb - 0.65) / 0.25))
            paste_center(im, scaled(self.banner, sc).rotate(-4, Image.BICUBIC, expand=True), W / 2, 760, a)
        if rv > 0:
            if rv > 0.05 and mp_ < 0.4:                      # confetti out of the land
                kc_ = rv - 0.05
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = SHAPE_C[0] + vx * kc_, SHAPE_C[1] + vy * kc_ + 2400 * kc_ * kc_
                    if py < H:
                        w2 = sz * abs(math.cos(spin + kc_ * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=BROWN + (255,))
            fl = 1 - clamp(rv / 0.14)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 250, 235, int(200 * fl))))
            im = shake(im, 30 * (1 - rv / 0.35) if rv < 0.35 else 0, t)
            if rv < 0.18:
                im = rgb_split(im, 16 * (1 - rv / 0.18))
            if FLY < mp_ < FLY + 0.25:
                im = shake(im, 20 * (1 - (mp_ - FLY) / 0.25), t + 1)
            if self.last and 0.4 < rv < 0.6:
                im = shake(im, 24 * (1 - (rv - 0.4) / 0.2), t + 2)
            if 0 < mp_ < 0.15:
                im = rgb_split(mm.zoom_blur(im, 0.4 * (1 - mp_ / 0.15)), 12 * (1 - mp_ / 0.15))
        else:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.15:
                    im = shake(im, 14 * (1 - tb / 0.15), t)
                    im = rgb_split(im, 10 * (1 - tb / 0.15))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:
                im.alpha_composite(Image.new("RGBA", (W, H), (200, 40, 30, int(90 * (1 - tb / 0.2)))))
        if cta_on:
            ct = rv - self.cta_at
            k = ease_out_back(ct / 0.3, 2.0) * (1 - ease_in_cubic(clamp((t - (self.dur - 0.4)) / 0.22)))
            if k > 0.01:
                card = self.cta_card.copy()
                tap = 1 - 0.18 * math.sin(math.pi * clamp((ct - 0.45) / 0.2))
                th = scaled(self.thumb, tap * (1 + 0.08 * beat_pulse(T))).rotate(10 * math.sin(ct * 7), Image.BICUBIC,
                                                                                 expand=True)
                paste_center(card, th, 98, 98)
                paste_center(im, scaled(card, k * (1 + 0.025 * beat_pulse(T))).rotate(-2, Image.BICUBIC,
                                                                                     expand=True), W / 2, CTA_Y)
        if self.level_up and t < 0.3:
            im = glitch(im, 1 - t / 0.3, int(t * 30) + self.idx * 7)
        if self.first and t < 0.2:                           # frame one: it slams in
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 250, 235, int(50 * (1 - t / 0.2)))))
            im = shake(im, 30 * (1 - t / 0.2), t + 5)
            im = rgb_split(im, 10 * (1 - t / 0.2))
        elif t < 0.1:
            im = rgb_split(mm.zoom_blur(im, 0.6 * (1 - t / 0.1)), 16 * (1 - t / 0.1))
        out = ease_in_cubic((t - (self.dur - 0.18)) / 0.18)
        if out > 0:
            im = rgb_split(mm.zoom_blur(im, 0.6 * out), 20 * out)
        return im


class Ending(mv.Scene):
    """Quick score screen; the whole map turns to colour, then it fades into the first frame (loop)."""

    def __init__(self, ui, first, tts):
        super().__init__()
        self.ui, self.first = ui, first
        self.dur = 7 * B
        logo = Image.open(brand.round_logo()).convert("RGBA").resize((120, 120), Image.LANCZOS)
        self.brand = join(logo, rtext(brand.NAME, 60, stroke=6), gap=18)
        self.title = rtext("HOW MANY?", 124, fill=GOLD, stroke=11)
        tiers = [("0-3", "Tourist", "📸"), ("4-5", "Road tripper", "🚗"), ("6-7", "Truck driver", "🚚"),
                 ("8-9", "Map nerd", "🤓"), ("10", "The 1%", "👑")]
        self.rows = []
        for i, (sc, label, e) in enumerate(tiers):
            colr = GOLD if i == 4 else WHITE
            row = rounded_card(780, 100, 50, CARD_BG + (225,), outline=(GOLD if i == 4 else (120, 130, 110)) + (255,),
                               width=4)
            dr = ImageDraw.Draw(row)
            dr.text((44, 50), sc, font=rfont(58), fill=colr, anchor="lm")
            dr.text((210, 50), label, font=rfont(58, "SemiBold"), fill=colr, anchor="lm")
            row.alpha_composite(emoji(e, 58), (780 - 94, 21))
            self.rows.append(row)
        self.cta = join(rtext("comment your score", 58, stroke=6), emoji("👇", 62))
        umap = ui["map"]
        self.map0 = scaled(umap.render([r[0] for r in ROUNDS]), 0.72)
        self.map1 = scaled(umap.render(umap.names), 0.72)
        self.sounds += [(0.0, mv.sfx_whoosh(0.6), 0.7), (0.3, mq.sfx_levelup(), 0.9), (1.5, sfx_firework(3), 0.6)]
        for i in range(5):
            self.sounds.append((0.5 + 0.12 * i, mv.sfx_pop(), 0.7))
        self.sounds.append((1.2, mq.sfx_pling(), 0.7))
        if tts:
            self.voices.append((0.2, tts.say(END_LINE, speed=1.12)))

    def render(self, t):
        T = self.t0 + t
        im = self.ui["bg"].render(T, strobe=0.3 * beat_pulse(T))
        out = clamp((t - (self.dur - 0.45)) / 0.4)
        a = 1 - out
        paste_center(im, self.brand, W / 2, 250, clamp((t - 0.1) / 0.2) * a)
        paste_center(im, scaled(self.title, ease_out_back((t - 0.2) / 0.25) * (1 + 0.03 * beat_pulse(T))), W / 2,
                     395, a)
        for i, row in enumerate(self.rows):
            k = ease_out_cubic((t - 0.45 - 0.12 * i) / 0.2)
            if k > 0:
                paste_center(im, row, W / 2 + (1 - k) * 160, 540 + i * 116, k * a)
        paste_center(im, scaled(self.cta, ease_out_back((t - 1.2) / 0.25) * (1 + 0.03 * math.sin(t * 8))),
                     W / 2, 1130, a)
        km = ease_out_cubic(clamp((t - 0.2) / 0.35))
        paste_center(im, self.map0, W / 2, 1480, km * a)
        kf = clamp((t - 1.5) / 0.5)                         # the whole map comes alive
        if kf > 0:
            paste_center(im, self.map1, W / 2, 1480, kf * a)
        self.ui["fw_end"].draw(im, t - 1.5)
        if t < 0.18:
            im = rgb_split(mm.zoom_blur(im, 1 - t / 0.18), 18 * (1 - t / 0.18))
        if out > 0:
            first = self.first.render(0.0)
            first.putalpha(first.getchannel("A").point(lambda v: int(v * out)))
            im.alpha_composite(first)
        return im


def build(voice="am_adam", voice_pack=None):
    if voice_pack:
        tts = cq.Voices(voice_pack.split(","))
    else:
        tts = mv.TTS(voice, "en-us") if voice != "none" else None
    st = States()
    umap = USMap(st)
    ui = {"states": st, "map": umap, "bg": OceanBg(), "card": question_card(),
          "vig": [mc.red_vignette(i / 10) for i in range(11)], "fw_end": Fireworks(77, 5, W / 2, 1720)}
    rounds, prev, found = [], ROUNDS[0][6], []
    for i, r in enumerate(ROUNDS, 1):
        rounds.append(Round(i, r, prev, list(found), ui, tts))
        prev = r[6]
        found.append(r[0])
    scenes = [*rounds, Ending(ui, rounds[0], tts)]
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    im = ui["bg"].render(3.0, red=0.2)
    last = scenes[len(ROUNDS) - 1]
    spr = scaled(last.q_spr, 0.95)
    paste_center(im, scaled(last.glow, 0.95), SHAPE_C[0], 1000)
    paste_center(im, scaled(last.shadow, 0.95), SHAPE_C[0] + 12, 1044)
    paste_center(im, spr, SHAPE_C[0], 1000)
    paste_center(im, rtext("?", 330, fill=WHITE, stroke=14), SHAPE_C[0], 980)
    reticle(im, SHAPE_C[0], 1000, spr.width + 30, spr.height, 1.0, (235, 90, 60))
    for k, x, y, rot in ((1, 175, 1390, 12), (0, 905, 1385, -12)):     # two easy ones
        paste_center(im, scaled(scenes[k].a_spr, 0.36).rotate(rot, Image.BICUBIC, expand=True), x, y)
    paste_center(im, fit(join(rtext("GUESS THE STATE", 112, stroke=11), emoji("🇺🇸", 100), gap=12), 1010)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 260)
    paste_center(im, fit(rtext("BY ITS SHAPE", 120, fill=GOLD, stroke=11), 1000).rotate(2, Image.BICUBIC, expand=True),
                 W / 2, 410)
    paste_center(im, fit(join(rtext("ONLY 1% GET #10", 116, fill=(255, 110, 80), stroke=12), emoji("💀", 106),
                              gap=10), 1010).rotate(-2, Image.BICUBIC, expand=True), W / 2, 1640)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_state_shape_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--voice-pack", default=None, help="comma-separated voice pack folders (lines.txt + 00.wav...)")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    quiet = a.stills or a.cover
    scenes, starts, total, ui = build(a.voice if not quiet else "none", None if quiet else a.voice_pack)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "state_shape_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"state_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_state_shape")
    os.makedirs(work, exist_ok=True)
    for f in os.listdir(work):
        os.remove(os.path.join(work, f))
    wav = os.path.join(work, "audio.wav")
    mv.write_wav(wav, mmq.mix_audio(scenes, starts, total, a.music))
    nframes = int(total * FPS)
    n = max(1, a.workers)
    bounds = [round(nframes * k / n) for k in range(n + 1)]
    jobs = [(k, bounds[k], bounds[k + 1], os.path.join(work, f"part{k}.mp4")) for k in range(n)]
    with mp.get_context("fork").Pool(n) as pool:
        parts = pool.map(mv.render_chunk, jobs)
    lst = os.path.join(work, "parts.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    tmp = os.path.join(work, "joined.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", "-shortest", tmp], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-c:v", "libx264", "-crf", "24", "-preset", "slow",
                    "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", a.out], check=True)
    print(f"Done: {a.out}")


if __name__ == "__main__":
    main()
