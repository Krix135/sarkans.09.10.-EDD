#!/usr/bin/env python3
""""GUESS THE US STATE BY ITS SHAPE (only 1% get #10)" Short (1080x1920), maximum edit.

Each round a US state drops in as a glossy 3D slab, spinning, under a scan line and a pulsing target
reticle, over a night sky with drifting stars and stripes and sweeping spotlights. Clues unlock on the
beat: an emoji hint, the letter-count tiles, then the first letter. On the drop the slab flips over to the
stars and stripes with fireworks, the name flips in, then the whole USA appears and the state flies into
its slot with a click: the map fills with the flag a little more every round. A fun fact and a (made-up,
for fun) "% got it" poll follow. #10 is the "only 1%" one: a red-alert round with a longer countdown,
and the twist that the rectangle everyone calls Colorado is Wyoming (the tiles show 7 letters, not 8).
Hook intro: the US map explodes into 48 flying states on frame one, then the #10 rectangle under ONLY 1%
GET #10. One like call-out after round 3, a score screen where the rest of the map fills with the flag and
loops back to the start. Borders: Natural Earth 1:10m states with lakes (public domain).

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
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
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
DEPTH = 26
BADGE_C = (952, 600)
HINT_Y = 1335
TILE_Y = 1448
POLL_Y = 1565
CTA_Y = 1722
MAP_C = (540, 985)
MAP_W = 990
MAP_AT = 1.0                         # seconds after the reveal when the map comes in
TIERS = mc.TIERS
CTA_AFTER, CTA_LINE = (3,), mc.CTA_LINE
RED = (210, 35, 55)
BLUE = (40, 70, 170)
NAVY = (14, 20, 52)
WHITE = (255, 255, 255)
PALETTE = [(255, 92, 150), (60, 200, 255), (255, 200, 60), (170, 110, 255), (70, 220, 140), (255, 140, 60)]

ROUNDS = [  # state, hint emoji, hint, fact emoji, fact, "% got it" (made up, for fun), tier, prompt, spoken, sticker
    ("Florida", "🐊", "ALLIGATORS", "🏖", "the longest coastline in the lower 48", 97, "EASY",
     "Which state is this?", "Florida!", "😎"),
    ("Texas", "🤠", "COWBOYS", "⭐", "it was its own country for 9 years", 95, "EASY", "Next one!", "Texas!", "🔥"),
    ("California", "🎬", "HOLLYWOOD", "🌲", "home to the tallest trees on Earth", 91, "EASY", "Too easy?",
     "California!", "🤔"),
    ("Michigan", "🚗", "MOTOR CITY", "🖐", "locals use their hand as a map", 84, "MEDIUM", "Medium level!",
     "Michigan!", "😳"),
    ("Louisiana", "🎷", "JAZZ", "⛪", "it has parishes instead of counties", 72, "MEDIUM", "Think fast!",
     "Louisiana!", "🤯"),
    ("Idaho", "🥔", "POTATOES", "🥔", "it grows about a third of America's potatoes", 58, "MEDIUM",
     "What about this one?", "Idaho!", "🔥"),
    ("Oklahoma", "🌪", "TORNADOES", "🏜", "its panhandle was once called No Man's Land", 44, "HARD", "Hard level!",
     "Oklahoma!", "😱"),
    ("Maryland", "🦀", "CRABS", "📏", "only 1.8 miles wide at its narrowest point", 23, "HARD", "No way!",
     "Maryland!", "💀"),
    ("West Virginia", "⛏", "COAL MINES", "⛰", "the only state fully inside the Appalachians", 9, "INSANE",
     "Insane level!", "West Virginia!", "🧠"),
    ("Wyoming", "🌋", "YELLOWSTONE", "🐎", "fewer people than any other state", 1, "IMPOSSIBLE",
     "Number ten! Only one percent get this!", "Wyoming! Not Colorado!", "👑"),
]
INTRO_WORDS = ("Guess the state by its shape!", "Only one percent get number ten!")
END_LINE = "How many did you get? Comment your score!"


def fit(im, max_w=920):
    return scaled(im, min(1.0, max_w / im.width))


def star_pts(cx, cy, r, rot=-90.0, inner=0.382):
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * inner
        a = math.radians(rot + 36 * k)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def us_flag(w=1900, h=1000):
    im = Image.new("RGBA", (w, h), WHITE + (255,))
    d = ImageDraw.Draw(im)
    sh = h / 13
    for i in range(0, 13, 2):
        d.rectangle((0, round(i * sh), w, round((i + 1) * sh)), fill=(178, 34, 52, 255))
    cw, ch = w * 0.4, sh * 7
    d.rectangle((0, 0, cw, ch), fill=(60, 59, 110, 255))
    for r in range(9):
        for c in range(6 if r % 2 == 0 else 5):
            x = cw / 12 * (2 * c + 1 + (r % 2))
            y = ch / 10 * (r + 1)
            d.polygon(star_pts(x, y, 0.0308 * h), fill=WHITE + (255,))
    return im


def cover(img, w, h):
    k = max(w / img.width, h / img.height)
    im = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS)
    x0, y0 = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x0, y0, x0 + w, y0 + h))


# ----------------------------------------------------------------------------
# geometry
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


def state_sprite(st, name, face, box=SHAPE_BOX, depth=DEPTH):
    """The state as a glossy 3D slab. face: 'q' (question) or an RGBA texture to cover the top face.
    Returns (sprite, glow, anchor in sprite pixels of the top face's bbox centre, scale px/unit)."""
    x0, y0, x1, y1 = st.bbox([name])
    s = min(box[0] / (x1 - x0), box[1] / (y1 - y0))
    w, h = int((x1 - x0) * s), int((y1 - y0) * s)
    pad = 40
    size = (w + 2 * pad, h + 2 * pad + depth)
    ss = 2
    m = st.mask([name], x0, y1, s, size, ss, pad, pad)
    big = (size[0] * ss, size[1] * ss)
    spr = Image.new("RGBA", big)
    for k in range(depth * ss, 0, -2):                       # the extruded side, darker toward the bottom
        f = k / (depth * ss)
        col = tuple(int(a + (b - a) * f) for a, b in zip((70, 100, 200), (16, 24, 70)))
        layer = Image.new("RGBA", big, col + (255,))
        spr.paste(layer, (0, k), m)
    if face == "q":
        g = np.zeros((big[1], big[0], 4), np.uint8)
        yy = np.linspace(0, 1, big[1])[:, None]
        xx = np.linspace(0, 1, big[0])[None, :]
        top = np.array([255, 255, 255])
        bot = np.array([196, 210, 245])
        k = np.clip((yy - pad * ss / big[1]) / max(1e-3, h * ss / big[1]), 0, 1)[..., None]
        g[..., :3] = (top * (1 - k) + bot * k).astype(np.uint8)
        gloss = np.clip(1 - np.abs((xx * 0.8 + yy) - 0.55) / 0.06, 0, 1) * 55   # a diagonal shine
        g[..., :3] = np.clip(g[..., :3].astype(np.float32) + gloss[..., None], 0, 255).astype(np.uint8)
        g[..., 3] = 255
        tex = Image.fromarray(g, "RGBA")
    else:
        tex = Image.new("RGBA", big)
        fl = cover(face, w * ss, h * ss)
        tex.paste(fl, (pad * ss, pad * ss))
    spr.paste(tex, (0, 0), m)
    edge = Image.fromarray(np.clip(np.asarray(m.filter(ImageFilter.MaxFilter(7))).astype(np.int16)
                                   - np.asarray(m.filter(ImageFilter.MinFilter(3))).astype(np.int16), 0, 255)
                           .astype(np.uint8))
    spr.paste(Image.new("RGBA", big, NAVY + (255,)), (0, 0), edge)
    spr = spr.resize(size, Image.LANCZOS)
    m1 = m.resize(size, Image.LANCZOS)
    glow = Image.new("RGBA", (size[0] + 120, size[1] + 120), (255, 255, 255, 0))
    gm = Image.new("L", glow.size)
    gm.paste(m1, (60, 60))
    glow.putalpha(gm.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(22)).point(lambda v: v * 150 // 255))
    return spr, glow, (pad + w / 2, pad + h / 2), s


class USMap:
    """The lower 48. Found states are filled with one big US flag that covers the whole map."""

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
        self.flag = cover(us_flag(), self.w * 2, self.h * 2)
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

    def render(self, found, glow=None):
        key = (tuple(sorted(found)), glow)
        if key in self.cache:
            return self.cache[key]
        ss = 2
        big = (self.size[0] * ss, self.size[1] * ss)
        im = Image.new("RGBA", big)
        allm = self.mask(self.names)
        im.paste(Image.new("RGBA", big, (30, 44, 104, 245)), (0, 0), allm)
        if found:
            fm = self.mask(found)
            fl = Image.new("RGBA", big)
            fl.paste(self.flag, (self.pad * ss, self.pad * ss))
            im.paste(fl, (0, 0), fm)
        d = ImageDraw.Draw(im)
        for n in self.names:                                 # borders
            for poly in self.st.poly[n]:
                r = poly[0]
                pts = list(zip((((r[:, 0] - self.x0) * self.s + self.pad) * ss).tolist(),
                               (((self.y1 - r[:, 1]) * self.s + self.pad) * ss).tolist()))
                if len(pts) > 2:
                    d.line(pts + [pts[0]], fill=(150, 175, 235, 255) if n not in found else (255, 255, 255, 255),
                           width=3 if n not in found else 4)
        out = im.resize(self.size, Image.LANCZOS)
        self.cache[key] = out
        return out

    def slot_glow(self, name):
        m = self.mask([name]).resize(self.size, Image.LANCZOS)
        g = Image.new("RGBA", self.size, (90, 230, 255, 0))
        g.putalpha(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(4)))
        return g


# ----------------------------------------------------------------------------
# look and sound
# ----------------------------------------------------------------------------
class USABg:
    """Night sky with slowly drifting stars and stripes, twinkling stars and two sweeping spotlights."""

    def __init__(self):
        self.base = mv.vgradient(W, H, (6, 10, 34), (22, 20, 64)).convert("RGBA")
        P = 220
        self.P = P
        xx, yy = np.mgrid[0:H, 0:W + P].astype(np.float32)[::-1]
        v = ((yy + xx * 0.45) % P) / P
        a = np.zeros((H, W + P, 4), np.uint8)
        red = v < 0.5
        a[..., 0] = np.where(red, 200, 255)
        a[..., 1] = np.where(red, 30, 255)
        a[..., 2] = np.where(red, 50, 255)
        fade = np.clip(1 - np.abs(np.linspace(-1, 1, H))[:, None] * 0.9, 0, 1)
        a[..., 3] = (np.where(red, 26, 12) * fade).astype(np.uint8)
        self.stripes = Image.fromarray(a, "RGBA")
        r = random.Random(4)
        self.stars = []
        for _ in range(60):
            sz = r.uniform(8, 22)
            spr = Image.new("RGBA", (int(sz * 2 + 4), int(sz * 2 + 4)))
            ImageDraw.Draw(spr).polygon(star_pts(sz + 2, sz + 2, sz), fill=(255, 255, 255, 255))
            self.stars.append((r.uniform(0, W), r.uniform(0, H), spr, r.uniform(0.6, 2.2), r.uniform(0, 6)))
        beam = Image.new("RGBA", (700, 1800))
        ImageDraw.Draw(beam).polygon([(350, 1800), (190, 0), (510, 0)], fill=(170, 200, 255, 26))
        self.beam = beam.filter(ImageFilter.GaussianBlur(30))
        self.vig = mm.shade_overlay(0.8)

    def render(self, T, strobe=0.0, red=0.0):
        im = self.base.copy()
        off = int((T * 40) % self.P)
        im.alpha_composite(self.stripes.crop((off, 0, off + W, H)))
        for x, y, spr, sp, ph in self.stars:
            a = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(T * sp + ph))
            paste_center(im, spr, x, y, a * 0.6)
        for side, ph in ((-1, 0.0), (1, 1.7)):
            ang = 18 * math.sin(T * 0.7 + ph) - 10 * side
            b = self.beam.rotate(ang, Image.BICUBIC, expand=True, center=(350, 1800))
            paste_center(im, b, W / 2 + side * 420 - side * 80, H + 80 - b.height / 2 + 300)
        if red > 0.01:
            im.alpha_composite(Image.new("RGBA", (W, H), (150, 0, 20, int(110 * red))))
        im.alpha_composite(self.vig)
        if strobe > 0.01:
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(40 * strobe))))
        return im


class Fireworks:
    def __init__(self, seed, n=4, cx=SHAPE_C[0], cy=SHAPE_C[1]):
        r = random.Random(seed)
        self.bursts = []
        for i in range(n):
            col = r.choice([(255, 60, 80), (255, 255, 255), (80, 150, 255), (255, 210, 70)])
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
                d.ellipse((x - fr, y - fr, x + fr, y + fr), fill=(255, 255, 255, int(160 * (1 - tt / 0.12))))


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
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 34, 40, (12, 14, 44, 236),
                        outline=WHITE + (255,), width=5)
    stripe = Image.new("RGBA", card.size)                     # a thin red-white-blue line under the title
    sd = ImageDraw.Draw(stripe)
    y = 16 + a.height + 4
    w3 = (card.width - 120) / 3
    for i, c in enumerate((RED, WHITE, BLUE)):
        sd.rectangle((60 + i * w3, y, 60 + (i + 1) * w3, y + 5), fill=c + (255,))
    card.alpha_composite(stripe)
    paste_center(card, a, card.width / 2, 16 + a.height / 2)
    paste_center(card, b, card.width / 2, 22 + a.height + b.height / 2 + 6)
    return card


def chip(e, text, outline, fill=WHITE, size=46):
    body = join(emoji(e, size + 8), rtext(text, size, fill=fill, stroke=5), gap=12)
    body = scaled(body, min(1.0, 960 / body.width))
    card = rounded_card(body.width + 52, body.height + 24, (body.height + 24) // 2, (10, 12, 40, 240),
                        outline=outline + (255,), width=5)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


_POLL = {}


def poll_card(p, final, special=False):
    key = (p, final, special)
    if key in _POLL:
        return _POLL[key]
    w, h = 760, 100
    card = rounded_card(w, h, 50, (10, 12, 40, 242), outline=(GOLD if special else WHITE) + (255,), width=5)
    d = ImageDraw.Draw(card)
    bx0, bx1, by0, by1 = 30, w - 30, 64, 82
    d.rounded_rectangle((bx0, by0, bx1, by1), 9, fill=(40, 46, 90, 255))
    col = (70, 220, 120) if final >= 60 else GOLD if final >= 20 else (255, 70, 90)
    if p > 0:
        d.rounded_rectangle((bx0, by0, bx0 + max(18, (bx1 - bx0) * p / 100), by1), 9, fill=col + (255,))
    label = f"ONLY {p}% GOT IT" if special else f"{p}% GOT IT"
    t = join(emoji("👑" if special else "📊", 40), rtext(label, 40, fill=GOLD if special else WHITE, stroke=4), gap=10)
    paste_center(card, t, w / 2, 34)
    _POLL[key] = card
    return card


def stamp(text, col=RED):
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
    ImageDraw.Draw(under).rounded_rectangle((10, 10, w + 9, h + 9), 20, fill=(255, 255, 255, 230))
    under.alpha_composite(s, (10, 10))
    return under


def reticle(im, cx, cy, w, h, k, col=(120, 230, 255)):
    """Target brackets around the shape."""
    d = ImageDraw.Draw(im)
    L = 60
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    a = int(230 * k)
    for (x, y, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line((x, y, x + sx * L, y), fill=col + (a,), width=7)
        d.line((x, y, x, y + sy * L), fill=col + (a,), width=7)


class Tiles(mm.Tiles):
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


# ----------------------------------------------------------------------------
# rounds
# ----------------------------------------------------------------------------
class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, found_before, ui, tts):
        super().__init__()
        name, hem, hint, fem, fact, pct, tier, prompt, said, stick = r
        self.idx, self.ui, self.name, self.tier = idx, ui, name, tier
        self.last = idx == len(ROUNDS)
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.pct = pct
        v_q = tts.say(prompt, speed=1.15) if tts else None
        v_a = tts.say(said, speed=1.12) if tts else None
        q_len = len(v_q) / SR if v_q is not None else 1.4
        c0 = max(4, math.ceil((0.15 + q_len - 0.05) / B))
        n = 5 if self.last else 3
        self.count_beats = list(range(c0, c0 + n))
        self.reveal = (c0 + n) * B
        self.c1, self.c2, self.c3 = self.count_beats[0] * B, self.count_beats[1] * B, self.count_beats[-2] * B
        self.cta_at = MAP_AT + 1.9
        self.dur = math.ceil((self.reveal + MAP_AT + 2.35) / B) * B
        if self.cta:
            self.dur = math.ceil((self.reveal + self.cta_at + 2.4) / B) * B
        st, umap = ui["states"], ui["map"]
        self.q_spr, self.q_glow, self.anchor, self.s_q = state_sprite(st, name, "q")
        self.a_spr, _, _, _ = state_sprite(st, name, ui["flag"])
        self.shadow = Image.new("RGBA", (self.q_spr.width + 80, self.q_spr.height + 80))
        sm = Image.new("L", self.shadow.size)
        sm.paste(self.q_spr.getchannel("A"), (40, 40))
        self.shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(16)).point(lambda v: v * 150 // 255))
        self.map_before = umap.render(found_before)
        self.map_after = umap.render(found_before + [name])
        self.glow_slot = umap.slot_glow(name)
        self.slot = umap.slot(name)
        self.s_ratio = umap.s / self.s_q
        self.tiles = Tiles(name.upper(), False)
        self.hint = chip(hem, f"HINT: {hint}", GOLD, fill=GOLD)
        fs = 44
        while rfont(fs).getlength(fact) > 820 and fs > 28:
            fs -= 1
        self.fact = chip(fem, fact, WHITE, size=fs)
        self.sticker = emoji(stick, 140)
        self.tcol, e = TIERS[tier]
        self.count = rtext(f"{idx}/{len(ROUNDS)}", 46, fill=GOLD if self.last else WHITE, stroke=5)
        tag_t = "1% ONLY" if self.last else tier
        self.tag = rounded_card(int(rfont(30).getlength(tag_t)) + 44, 48, 24, ((255, 60, 80) if self.last else
                                                                              self.tcol) + (255,),
                                outline=INK + (255,), width=3)
        ImageDraw.Draw(self.tag).text((self.tag.width / 2, 25), tag_t, font=rfont(30), fill=INK, anchor="mm")
        self.level_up = (tier != prev_tier and idx > 1) or self.last
        self.banner = None
        if self.level_up:
            if self.last:
                self.banner = fit(join(rtext("#10: ONLY 1% GET THIS", 84, fill=(255, 70, 90), stroke=10),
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
            ImageDraw.Draw(bd).text((70, 74), str(k), font=rfont(100), fill=(235, 60, 75) if k == 1 else INK,
                                    anchor="mm")
            self.badges[k] = bd
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        self.fw = Fireworks(idx * 17)
        self.fw2 = Fireworks(idx * 23 + 5, 3, *self.slot)
        rr = random.Random(idx * 71)
        self.conf = [(rr.uniform(-1, 1) * 700, rr.uniform(-1300, -450), rr.randint(12, 26),
                      rr.choice([RED, WHITE, BLUE, GOLD]), rr.uniform(0, 3)) for _ in range(50)]
        # sounds
        self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.8), (0.05, mq.sfx_boom(), 0.6), (0.42, sfx_slot(), 0.6)]
        self.sounds += [(self.c1, mv.sfx_pop(), 0.8), (self.c1, mv.sfx_whoosh(0.3), 0.5),
                        (self.c3, mq.sfx_pling(), 0.6), (self.c3, mv.sfx_click(), 0.8)]
        for b in range(2, self.count_beats[0]):
            self.sounds.append((b * B, sfx_scan(), 0.25))
        for j, b in enumerate(self.count_beats):
            self.sounds.append((b * B, mq.sfx_tock(high=j == n - 1), 0.9))
            if self.danger:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds.append((self.count_beats[-1] * B, mq.sfx_boom(), 0.6))
        self.sounds.append((self.reveal - 1.2 * B, mv.sfx_riser(1.2 * B), 0.6))
        rv0, m0 = self.reveal, self.reveal + MAP_AT
        self.sounds += [(rv0, mq.sfx_boom(), 1.0), (rv0, mv.sfx_whoosh(0.3), 0.7), (rv0 + 0.03, mv.sfx_ding(), 0.8),
                        (rv0 - 0.22, sfx_firework(idx), 0.7), (rv0 + 0.1, sfx_firework(idx + 50), 0.5),
                        (m0, mv.sfx_whoosh(0.6), 0.8), (m0 + 0.6, sfx_slot(), 1.0), (m0 + 0.6, mq.sfx_boom(), 0.6),
                        (m0 + 0.62, mq.sfx_pling(), 0.6), (m0 + 0.75, mv.sfx_pop(), 0.7),
                        (m0 + 1.1, mv.sfx_pop(), 0.7), (self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6)]
        for j in range(8):
            self.sounds.append((m0 + 1.1 + 0.05 * j, mv.sfx_click(), 0.25))
        if self.last:
            self.sounds += [(rv0 + 0.55, mq.sfx_glitch(), 0.7), (rv0 + 0.55, mq.sfx_boom(), 0.8)]
        for i in range(len(self.tiles.pos)):
            self.sounds.append((rv0 + 0.1 + 0.035 * i, mv.sfx_click(), 0.4))
        if tts:
            self.voices.append((0.15, v_q))
            self.voices.append((rv0 + 0.1, v_a))
            if self.cta:
                self.voices.append((rv0 + self.cta_at, tts.say(CTA_LINE, speed=1.12)))
        if self.cta:
            self.cta_card = rounded_card(820, 196, 98, INK + (238,), outline=WHITE + (255,), width=6)
            paste_center(self.cta_card, rtext(f"GOT {idx}/{idx} SO FAR?", 52, fill=GOLD, stroke=5), 490, 64)
            paste_center(self.cta_card, rtext("LIKE THIS VIDEO!", 64, stroke=6), 490, 132)
            self.thumb = emoji("👍", 132)
            ca = rv0 + self.cta_at
            self.sounds += [(ca, mv.sfx_pop(), 0.9), (ca + 0.02, mq.sfx_pling(), 0.5), (ca + 0.45, mv.sfx_click(), 0.8)]

    def shape_layer(self, im, t, T, rv):
        """The slab: drops in spinning, floats while you think, flips to the flag, flies into the map."""
        mp_ = rv - MAP_AT
        if mp_ > 0.6:
            return
        cx, cy = SHAPE_C
        k_in = clamp(t / 0.45)
        if rv <= 0:
            spr = self.q_spr
            sx = abs(math.cos((1 - ease_out_cubic(k_in)) * 2 * math.pi)) if k_in < 1 else 1.0
            s = (0.3 + 0.7 * ease_out_back(k_in, 1.4)) * (1 + 0.015 * beat_pulse(T))
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.2:
                    s *= 1 + 0.05 * (1 - ease_out_cubic(tb / 0.2))
            rot = 3 * math.sin(T * 1.3) * clamp((t - 0.45) / 0.3) + (1 - ease_out_cubic(k_in)) * 30
            bob = 10 * math.sin(T * 2.0) - 700 * (1 - ease_out_cubic(k_in))
        else:
            fk = clamp(rv / 0.35)
            sx = abs(math.cos(math.pi * ease_in_out(fk)))
            spr = self.q_spr if fk < 0.5 else self.a_spr
            s = 1 + 0.1 * math.sin(math.pi * fk) + 0.05 * clamp((rv - 0.35) / 0.6)
            rot = 2 * math.sin(T * 1.3)
            bob = 8 * math.sin(T * 2.0)
        ax, ay = self.anchor
        if mp_ > 0:                                          # fly into the slot
            k = ease_in_out(clamp(mp_ / 0.6))
            s = s + (self.s_ratio - s) * k
            cx = cx + (self.slot[0] - cx) * k
            cy = cy + (self.slot[1] - cy) * k
            rot *= 1 - k
            bob *= 1 - k
            sx = 1.0
        w = max(1, int(spr.width * s * sx))
        hgt = max(1, int(spr.height * s))
        if mp_ <= 0:
            gl = self.q_glow.resize((max(1, int(self.q_glow.width * s * sx)), max(1, int(self.q_glow.height * s))),
                                    Image.BILINEAR)
            paste_center(im, gl, cx, cy + bob, 0.9 if rv > 0 else 0.55)
            sh = self.shadow.resize((max(1, int(self.shadow.width * s * sx)), max(1, int(self.shadow.height * s))),
                                    Image.BILINEAR)
            paste_center(im, sh, cx + 10, cy + 40 + bob * 0.3)
        img = spr.resize((w, hgt), Image.BILINEAR)
        if rv <= 0 and t > 0.5:                              # the scan line runs down the shape every beat
            ph = ((T / B) % 1.0)
            a = np.asarray(img.getchannel("A")).astype(np.float32) / 255
            yy = np.arange(hgt)[:, None] / hgt
            band = np.clip(1 - np.abs(yy - ph) / 0.05, 0, 1) * a
            if band.max() > 0:
                sc = Image.new("RGBA", img.size, (90, 230, 255, 0))
                sc.putalpha(Image.fromarray((band * 200).astype(np.uint8)))
                img.alpha_composite(sc)
        if abs(rot) > 0.05:
            img = img.rotate(rot, Image.BICUBIC, expand=True)
        # keep the top face's centre on (cx, cy)
        ox = (ax - spr.width / 2) * s * sx
        oy = (ay - spr.height / 2) * s
        paste_center(im, img, cx - ox, cy - oy + bob)
        if rv <= 0 and t > 0.45:
            kr = ease_out_back(clamp((t - 0.45) / 0.3), 2.0) * (1 + 0.05 * beat_pulse(T))
            rw, rh = (spr.width - 60) * s * kr + 40, (spr.height - 60) * s * kr + 40
            reticle(im, cx, cy + bob, rw, rh, min(1.0, kr), (255, 80, 100) if self.danger else (120, 230, 255))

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
            km = ease_out_cubic(clamp(mp_ / 0.35))
            mimg = self.map_after if mp_ > 0.6 else self.map_before
            sc = 1.12 - 0.12 * km
            m2 = scaled(mimg, sc * (1 + 0.006 * beat_pulse(T)))
            dim = Image.new("RGBA", (W, H), (4, 6, 20, int(130 * km)))
            im.alpha_composite(dim)
            paste_center(im, m2, MAP_C[0], MAP_C[1], km)
            if mp_ < 0.6:
                paste_center(im, self.glow_slot, MAP_C[0], MAP_C[1], (0.4 + 0.6 * beat_pulse(T)) * km)
            else:
                kl = mp_ - 0.6
                if kl < 0.5:                                 # ring and flash where it lands
                    d = ImageDraw.Draw(im, "RGBA")
                    for j in range(3):
                        tl = kl - 0.08 * j
                        if 0 < tl < 0.45:
                            r_ = 20 + 220 * ease_out_cubic(tl / 0.45)
                            x, y = self.slot
                            d.ellipse((x - r_, y - r_, x + r_, y + r_), outline=WHITE + (int(255 * (1 - tl / 0.45)),),
                                      width=8)
                    paste_center(im, self.glow_slot, MAP_C[0], MAP_C[1], 1 - kl / 0.5)
                self.fw2.draw(im, kl)
        if rv > 0 and mp_ < 0.4:
            self.fw.draw(im, rv + 0.25)
        self.shape_layer(im, t, T, rv)
        if t < 0.5:
            im.alpha_composite(cq.speed_lines(1 - t / 0.5, self.idx, SHAPE_C))
        d = ImageDraw.Draw(im)
        if header:
            paste_center(im, self.count, 92 + (12 if self.idx >= 10 else 0), 222)
            x0, x1, y, bh = 175, 1000, 222, 22
            frac = 1.0 if t < 0.3 else max(0.0, 1 - (t - 0.3) / (self.reveal - 0.3))
            d.rounded_rectangle((x0 - 5, y - bh / 2 - 5, x1 + 5, y + bh / 2 + 5), 16, fill=INK + (235,))
            colr = WHITE if frac > 0.6 else CYAN if frac > 0.3 else PINK
            if frac > 0.01:
                d.rounded_rectangle((x0, y - bh / 2, x0 + (x1 - x0) * frac, y + bh / 2), 11, fill=colr + (255,))
            paste_center(im, self.tag, x0 + self.tag.width / 2, 285)
            nk = self.idx if rv > 0 else self.idx - 1
            if nk > 0:
                sc = 1 + 0.5 * (1 - ease_out_cubic(rv / 0.25)) if 0 < rv < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc), x1 - stk.width / 2 + 10, 288)
        kc = ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if kc > 0.01:
            paste_center(im, scaled(ui["card"], kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y)
        if rv <= 0 and t > 0.45:                             # countdown badge
            badge = self.badge_q
            for j, b in enumerate(self.count_beats):
                tb = t - b * B
                if 0 <= tb < B:
                    badge = scaled(self.badges[len(self.count_beats) - j], 1 + 0.25 * (1 - ease_out_cubic(tb / 0.14)))
            kb = ease_out_back(clamp((t - 0.45) / 0.25), 2.0)
            paste_center(im, scaled(badge, kb * (1 + 0.06 * beat_pulse(T))), *BADGE_C)
        sk = ease_out_back((rv - 0.4) / 0.25, 2.2) if rv > 0 else 0
        if sk > 0.01:
            paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                         *BADGE_C)
        # clues: the hint, then the fact
        if t >= self.c1 and mp_ < 0.5:
            kh = ease_out_back(clamp((t - self.c1) / 0.3), 1.8)
            out = ease_in_cubic(clamp((mp_ - 0.2) / 0.3)) if mp_ > 0 else 0
            paste_center(im, scaled(self.hint, max(0.01, kh)), W / 2 + (1 - min(1.0, kh)) * 600 - out * 900, HINT_Y)
        kf = ease_out_back((mp_ - 0.75) / 0.3, 2.0) if mp_ > 0 else 0
        if kf > 0.01:
            paste_center(im, scaled(self.fact, kf), W / 2, HINT_Y)
        self.tiles.draw(im, t - 0.6, rv, t - self.c3 if t >= self.c3 else -1.0)
        kp = mp_ - 1.1
        cta_on = self.cta and rv > self.cta_at
        if kp > 0:                                           # the (made-up, for fun) poll fills up
            k = ease_out_cubic(clamp(kp / 0.5))
            p = int(round(self.pct * k))
            ks = ease_out_back(clamp(kp / 0.25), 2.0)
            paste_center(im, scaled(poll_card(p, self.pct, self.last), ks), W / 2, POLL_Y)
        if self.not_co is not None and rv > 0.55 and mp_ < 0.3:
            ka = rv - 0.55
            s = 1.7 - 0.7 * ease_out_cubic(clamp(ka / 0.12))
            paste_center(im, scaled(self.not_co, s), W / 2, 1150, min(1.0, ka / 0.06) * (1 - clamp(mp_ / 0.3)))
        if self.banner is not None and 0.05 < t < 1.0:
            tb = t - 0.05
            sc = 1 + 1.0 * (1 - ease_out_cubic(tb / 0.16))
            a = clamp(tb / 0.06) * (1 - clamp((tb - 0.7) / 0.25))
            paste_center(im, scaled(self.banner, sc).rotate(-4, Image.BICUBIC, expand=True), W / 2, 760, a)
        if rv > 0:
            if rv > 0.05 and mp_ < 0.5:                      # confetti out of the slab
                kc_ = rv - 0.05
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = SHAPE_C[0] + vx * kc_, SHAPE_C[1] + vy * kc_ + 2400 * kc_ * kc_
                    if py < H:
                        w2 = sz * abs(math.cos(spin + kc_ * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=INK + (255,))
            fl = 1 - clamp(rv / 0.14)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(210 * fl))))
            im = shake(im, 30 * (1 - rv / 0.35) if rv < 0.35 else 0, t)
            if rv < 0.18:
                im = rgb_split(im, 18 * (1 - rv / 0.18))
            if 0.6 < mp_ < 0.85:
                im = shake(im, 20 * (1 - (mp_ - 0.6) / 0.25), t + 1)
            if self.last and 0.55 < rv < 0.75:
                im = shake(im, 24 * (1 - (rv - 0.55) / 0.2), t + 2)
            if 0 < mp_ < 0.15:
                im = rgb_split(mm.zoom_blur(im, 0.4 * (1 - mp_ / 0.15)), 12 * (1 - mp_ / 0.15))
        else:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.15:
                    im = shake(im, 14 * (1 - tb / 0.15), t)
                    im = rgb_split(im, 12 * (1 - tb / 0.15))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 30, 60, int(90 * (1 - tb / 0.2)))))
        if cta_on:
            ct = rv - self.cta_at
            k = ease_out_back(ct / 0.3, 2.0) * (1 - ease_in_cubic(clamp((t - (self.dur - 0.45)) / 0.25)))
            if k > 0.01:
                card = self.cta_card.copy()
                tap = 1 - 0.18 * math.sin(math.pi * clamp((ct - 0.45) / 0.2))
                th = scaled(self.thumb, tap * (1 + 0.08 * beat_pulse(T))).rotate(10 * math.sin(ct * 7), Image.BICUBIC,
                                                                                 expand=True)
                paste_center(card, th, 98, 98)
                paste_center(im, scaled(card, k * (1 + 0.025 * beat_pulse(T))).rotate(-2, Image.BICUBIC,
                                                                                     expand=True), W / 2, CTA_Y)
        if self.level_up and t < 0.35:
            im = glitch(im, 1 - t / 0.35, int(t * 30) + self.idx * 7)
        if t < 0.12:
            im = rgb_split(mm.zoom_blur(im, 0.6 * (1 - t / 0.12)), 16 * (1 - t / 0.12))
        out = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if out > 0:
            im = rgb_split(mm.zoom_blur(im, 0.6 * out), 20 * out)
        return im


# ----------------------------------------------------------------------------
# intro: the USA explodes on frame one
# ----------------------------------------------------------------------------
class Pieces:
    """Every lower-48 state as its own small sprite (quilt colours), for the explosion and the ending."""

    def __init__(self, st, umap):
        self.items = []
        cx, cy = umap.center
        r = random.Random(9)
        for i, n in enumerate(st.lower48):
            if n == "District of Columbia":
                continue
            x0, y0, x1, y1 = st.bbox([n])
            w, h = int((x1 - x0) * umap.s) + 8, int((y1 - y0) * umap.s) + 8
            m = st.mask([n], x0, y1, umap.s, (w, h), 2, 4, 4)
            spr = Image.new("RGBA", m.size, PALETTE[i % 6] + (255,))
            spr.putalpha(m)
            edge = Image.fromarray(np.clip(np.asarray(m.filter(ImageFilter.MaxFilter(5))).astype(np.int16)
                                           - np.asarray(m).astype(np.int16), 0, 255).astype(np.uint8))
            spr.paste(Image.new("RGBA", m.size, WHITE + (255,)), (0, 0), edge)
            spr = spr.resize((w, h), Image.LANCZOS)
            sx, sy = umap.slot(n)
            dx, dy = sx - cx, sy - cy
            ln = math.hypot(dx, dy) + 1e-6
            sp = r.uniform(900, 1700)
            self.items.append((spr, sx, sy, dx / ln * sp, dy / ln * sp - r.uniform(200, 600), r.uniform(-400, 400)))

    def draw(self, im, k, ox=0.0, oy=0.0, scale=1.0):
        for spr, sx, sy, vx, vy, spin in self.items:
            x = MAP_C[0] + (sx - MAP_C[0]) * scale + ox + vx * k
            y = MAP_C[1] + (sy - MAP_C[1]) * scale + oy + vy * k + 1500 * k * k
            if -300 < y < H + 300:
                img = scaled(spr, scale) if scale != 1.0 else spr
                if k > 0:
                    img = img.rotate(spin * k, Image.BICUBIC, expand=True)
                paste_center(im, img, x, y)


class Intro(mv.Scene):
    """Frame one: the quilt-coloured USA slams in and explodes into 48 flying states under GUESS THE STATE /
    BY ITS SHAPE; then ONLY 1% GET #10 with the #10 rectangle (a "?") slamming in, red alert; then CAN YOU?"""

    def __init__(self, ui, tts, rounds):
        super().__init__()
        self.ui, self.rounds = ui, rounds
        hb = 0.5 * B
        clips = [tts.say(w, speed=1.25) for w in INTRO_WORDS] if tts else None
        lens = [len(c) / SR for c in clips] if clips else [1.4, 1.5]
        self.slams = [0.0, max(hb, math.ceil((lens[0] - 0.04) / hb - 1e-6) * hb)]
        self.slams.append(max(self.slams[1] + hb, math.ceil((self.slams[1] + lens[1] + 0.02) / hb - 1e-6) * hb))
        self.dur = max(8 * B, math.ceil((self.slams[2] + 0.75) / B) * B)
        if clips:
            for at, c in zip(self.slams, clips):
                self.voices.append((at, c))
        s0, s1, s2 = self.slams
        self.t1 = fit(join(rtext("GUESS THE STATE", 116, stroke=11), emoji("🇺🇸", 100), gap=12), 1010)
        self.t2 = fit(rtext("BY ITS SHAPE", 120, fill=GOLD, stroke=11), 1000)
        self.t3 = fit(join(rtext("ONLY 1% GET #10", 120, fill=(255, 70, 90), stroke=12), emoji("💀", 110), gap=10),
                      1010)
        self.l1 = fit(join(rtext("CAN YOU?", 170, stroke=14), emoji("🤔", 140), gap=14), 1000)
        last = rounds[-1]
        self.rect = last.q_spr
        self.rect_anchor = last.anchor
        self.qmark = rtext("?", 300, fill=INK, stroke=0)
        self.sounds += [(0.0, mq.sfx_boom(), 1.0), (0.0, mv.sfx_whoosh(0.3), 0.9), (0.3, mq.sfx_boom(), 0.9),
                        (0.3, sfx_firework(7), 0.8), (0.32, mq.sfx_glitch(), 0.6),
                        (s1, mq.sfx_boom(), 1.0), (s1, sfx_heartbeat(), 1.0), (s1, mq.sfx_glitch(), 0.6),
                        (s1 + B, sfx_heartbeat(), 0.9), (s2 - 0.5, mv.sfx_riser(0.5), 0.6), (s2, mq.sfx_boom(), 1.0),
                        (s2, mq.sfx_pling(), 0.6), (self.dur - 0.3, mv.sfx_whoosh(0.4), 0.9)]

    def render(self, t):
        T = self.t0 + t
        s0, s1, s2 = self.slams
        ui = self.ui
        slam_at = max(at for at in self.slams if at <= t + 1e-9)
        ts = t - slam_at
        slam = 1 + (0.2 if slam_at == 0 else 0.3) * (1 - ease_out_cubic(clamp(ts / 0.22)))
        if t < s1:                                           # the USA explodes
            im = ui["bg"].render(T, strobe=0.4 * beat_pulse(T))
            k = clamp((t - 0.3) / 1.2)
            sc = 1.5 - 0.5 * ease_out_cubic(clamp(t / 0.3))
            ui["pieces"].draw(im, k * 0.9, 0, 60, sc)
            if 0.3 <= t < 0.45:
                fl = 1 - (t - 0.3) / 0.15
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(200 * fl))))
            ui["fw"].draw(im, (t - 0.3) * 1.1)
            paste_center(im, scaled(self.t1, slam).rotate(-3, Image.BICUBIC, expand=True), W / 2, 330)
            if t > 0.12:
                paste_center(im, scaled(self.t2, 1 + 0.25 * (1 - ease_out_cubic(clamp((t - 0.12) / 0.2))))
                             .rotate(2, Image.BICUBIC, expand=True), W / 2, 480)
            if 0.3 < t < 0.6:
                im = shake(im, 34 * (1 - (t - 0.3) / 0.3), t + 3)
        elif t < s2:                                         # ONLY 1% GET #10
            im = ui["bg"].render(T, strobe=0.3 * beat_pulse(T), red=0.5 + 0.4 * beat_pulse(T))
            im.alpha_composite(ui["vig"][int(10 * (0.5 + 0.5 * beat_pulse(T)))])
            kr = ease_out_back(clamp((t - s1) / 0.3), 1.6)
            spr = scaled(self.rect, 0.85 * kr * (1 + 0.04 * beat_pulse(T))).rotate(4 * math.sin(T * 2), Image.BICUBIC,
                                                                                   expand=True)
            paste_center(im, spr, SHAPE_C[0], SHAPE_C[1] + 60)
            paste_center(im, scaled(self.qmark, kr * (1 + 0.08 * beat_pulse(T))), SHAPE_C[0], SHAPE_C[1] + 40)
            reticle(im, SHAPE_C[0], SHAPE_C[1] + 50, self.rect.width * 0.85 * kr + 40, self.rect.height * 0.85 * kr,
                    min(1.0, kr), (255, 80, 100))
            paste_center(im, self.t1, W / 2, 330)
            paste_center(im, scaled(self.t3, slam if slam_at == s1 else 1.0).rotate(-3, Image.BICUBIC, expand=True),
                         W / 2, 1500)
        else:                                                # CAN YOU?
            tc = t - s2
            im = ui["bg"].render(T, strobe=0.4 * beat_pulse(T))
            ui["pieces"].draw(im, 0.0, 0, 120, 0.7 + 0.3 * ease_out_cubic(clamp(tc / 0.3)))
            im.alpha_composite(Image.new("RGBA", (W, H), INK + (120,)))
            paste_center(im, scaled(self.l1, slam * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC, expand=True),
                         W / 2, 1000)
            paste_center(im, self.t3, W / 2, 1500)
            if tc < 0.08:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(170 * (1 - tc / 0.08)))))
        im = shake(im, (30 if slam_at == 0 else 22) * (1 - ts / 0.25) if ts < 0.25 else 0, t)
        if t < 0.2:
            im = rgb_split(im, 14 * (1 - t / 0.2))
        if 0 <= t - s1 < 0.12 or 0 <= t - s2 < 0.12:
            im = glitch(im, 0.6, int(t * 30) + 3)
        whip = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if whip > 0:
            im = rgb_split(mm.zoom_blur(im, whip), 24 * whip)
        return im


class Ending(mv.Scene):
    """Score screen; the rest of the map fills with the flag, then it fades into the first frame (loop)."""

    def __init__(self, ui, intro, tts):
        super().__init__()
        self.ui, self.intro = ui, intro
        self.dur = 10 * B
        logo = Image.open(brand.round_logo()).convert("RGBA").resize((120, 120), Image.LANCZOS)
        self.brand = join(logo, rtext(brand.NAME, 60, stroke=6), gap=18)
        self.title = rtext("HOW MANY?", 124, fill=GOLD, stroke=11)
        tiers = [("0-3", "Tourist", "📸"), ("4-5", "Road tripper", "🚗"), ("6-7", "Truck driver", "🚚"),
                 ("8-9", "Map nerd", "🤓"), ("10", "The 1%", "👑")]
        self.rows = []
        for i, (sc, label, e) in enumerate(tiers):
            colr = GOLD if i == 4 else WHITE
            row = rounded_card(780, 100, 50, INK + (220,), outline=(GOLD if i == 4 else (90, 100, 160)) + (255,),
                               width=4)
            dr = ImageDraw.Draw(row)
            dr.text((44, 50), sc, font=rfont(58), fill=colr, anchor="lm")
            dr.text((210, 50), label, font=rfont(58, "SemiBold"), fill=colr, anchor="lm")
            row.alpha_composite(emoji(e, 58), (780 - 94, 21))
            self.rows.append(row)
        self.cta = join(rtext("comment your score", 58, stroke=6), emoji("👇", 62))
        umap = ui["map"]
        found = [r[0] for r in ROUNDS]
        self.map0 = scaled(umap.render(found), 0.72)
        self.map1 = scaled(umap.render(umap.names), 0.72)
        self.sounds += [(0.0, mv.sfx_whoosh(0.8), 0.7), (B, mq.sfx_levelup(), 0.9), (5.5 * B, sfx_firework(3), 0.6)]
        for i in range(5):
            self.sounds.append(((1.5 + 0.5 * i) * B, mv.sfx_pop(), 0.7))
        self.sounds.append((5 * B, mq.sfx_pling(), 0.7))
        if tts:
            self.voices.append((0.3, tts.say(END_LINE, speed=1.12)))

    def render(self, t):
        T = self.t0 + t
        im = self.ui["bg"].render(T, strobe=0.3 * beat_pulse(T))
        out = clamp((t - (self.dur - 0.45)) / 0.4)
        a = 1 - out
        paste_center(im, self.brand, W / 2, 250, clamp((t - B) / 0.2) * a)
        paste_center(im, scaled(self.title, ease_out_back((t - B) / 0.25) * (1 + 0.03 * beat_pulse(T))), W / 2, 395,
                     a)
        for i, row in enumerate(self.rows):
            k = ease_out_cubic((t - (1.5 + 0.5 * i) * B) / 0.2)
            if k > 0:
                paste_center(im, row, W / 2 + (1 - k) * 160, 540 + i * 116, k * a)
        paste_center(im, scaled(self.cta, ease_out_back((t - 5 * B) / 0.25) * (1 + 0.03 * math.sin(t * 8))),
                     W / 2, 1130, a)
        km = ease_out_cubic(clamp((t - 0.3) / 0.4))
        paste_center(im, self.map0, W / 2, 1480, km * a)
        kf = clamp((t - 5.5 * B) / 0.5)                     # the whole map turns into the flag
        if kf > 0:
            paste_center(im, self.map1, W / 2, 1480, kf * a)
        self.ui["fw_end"].draw(im, (t - 5.5 * B) * 1.0)
        if t < 0.2:
            im = rgb_split(mm.zoom_blur(im, 1 - t / 0.2), 18 * (1 - t / 0.2))
        if out > 0:
            first = self.intro.render(0.0)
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
    ui = {"states": st, "map": umap, "flag": us_flag(), "bg": USABg(), "card": question_card(),
          "vig": [mc.red_vignette(i / 10) for i in range(11)], "fw": Fireworks(99, 5, MAP_C[0], MAP_C[1]),
          "fw_end": Fireworks(77, 5, W / 2, 1720)}
    ui["pieces"] = Pieces(st, umap)
    rounds, prev, found = [], ROUNDS[0][6], []
    for i, r in enumerate(ROUNDS, 1):
        rounds.append(Round(i, r, prev, list(found), ui, tts))
        prev = r[6]
        found.append(r[0])
    intro = Intro(ui, tts, rounds)
    scenes = [intro, *rounds, Ending(ui, intro, tts)]
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    im = ui["bg"].render(3.0, red=0.25)
    last = scenes[len(ROUNDS)]
    spr = scaled(last.q_spr, 0.95)
    paste_center(im, scaled(last.q_glow, 0.95), SHAPE_C[0], 1000)
    paste_center(im, spr, SHAPE_C[0], 1000)
    paste_center(im, rtext("?", 330, fill=INK, stroke=0), SHAPE_C[0], 980)
    reticle(im, SHAPE_C[0], 1000, spr.width + 30, spr.height, 1.0, (255, 80, 100))
    paste_center(im, fit(join(rtext("GUESS THE STATE", 112, stroke=11), emoji("🇺🇸", 100), gap=12), 1010)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 260)
    paste_center(im, fit(rtext("BY ITS SHAPE", 120, fill=GOLD, stroke=11), 1000).rotate(2, Image.BICUBIC, expand=True),
                 W / 2, 410)
    for k, x, y, rot in ((1, 175, 1390, 12), (0, 905, 1385, -12)):     # two easy ones, flag side up
        paste_center(im, scaled(scenes[1 + k].a_spr, 0.36).rotate(rot, Image.BICUBIC, expand=True), x, y)
    paste_center(im, fit(join(rtext("ONLY 1% GET #10", 116, fill=(255, 70, 90), stroke=12), emoji("💀", 106),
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
