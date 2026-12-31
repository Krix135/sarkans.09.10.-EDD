#!/usr/bin/env python3
""""WHICH IS DEEPER?" Short (1080x1920): 7 duels about how far down things go.

The ground is near the top of the screen and everything hangs down from it: lakes, canyons, the ocean, a cave, a
mine and the deepest hole are slices of water or rock; skyscrapers and Mount Everest are turned upside down. Each
round both start the same depth; on the drop they grow or shrink to their true depths (same scale) while the metres
count up, then a dashed line runs across from the bottom of the shallower one and a bracket shows how much deeper the
winner goes. Engine from make_taller_quiz.py.

Depths: Eiffel Tower 330 m, Burj Khalifa 828 m, Empire State Building 443 m, Mount Everest 8,849 m (all upside down),
Grand Canyon 1,857 m at its deepest (6,093 ft), Titanic wreck 3,800 m (NOAA), emperor penguin dive 564 m (record,
Guinness), average ocean 3,682 m (NOAA), Lake Baikal 1,642 m, deepest cave 2,212 m (Veryovkina, Guinness;
Krubera was re-measured at 2,224 m in 2024), Cuvier's beaked whale dive 2,992 m (record), deepest mine about 4 km (Mponeng),
Kola Superdeep Borehole 12,262 m (23 cm wide), Challenger Deep in the Mariana Trench 10,935 m (NOAA).
The script stops if a duel is closer than 5%.

    python3 make_deeper_quiz.py
    python3 make_deeper_quiz.py --stills 1,4.5,9
    python3 make_deeper_quiz.py --check
    python3 make_deeper_quiz.py --cover
"""

import argparse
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

import landmarks as lmk  # noqa: E402
import make_calorie_quiz as kc  # noqa: E402
import make_capital_quiz as cap  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_mixup_quiz as mx  # noqa: E402
import make_real_capital_quiz as rc  # noqa: E402
import make_taller_quiz as tq  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
B = mx.B
FACT_Y, HOOK_Y, CTA_Y = mx.FACT_Y, mx.HOOK_Y, mx.CTA_Y
BTN_X, BTN_Y = mx.BTN_X, mx.BTN_Y
FLY_BEATS = 2
TAIL_BEATS = 6
CTA_AFTER, CTA_BEATS = (3,), 4
TIERS = mc.TIERS
GREEN = rc.GREEN
OPT_COLS = mx.OPT_COLS
OFF_COL = (88, 88, 116)
CONF_COLS = kc.CONF_COLS
MIN_MARGIN = 1.05
CARD_CY = 440                     # the question card
COUNT_Y = 614                     # the 3-2-1 and the level-up banner (in the strip of sky)
SURFACE_Y = 692                   # the ground; everything hangs down from here
PRE_D, BIG_D = 430, 600           # depth before the drop, and the deeper one's depth after it
COL_W = 280                       # width of the water and rock slices
GAP = 40
PILL_Y = 1346
GROW = (0.0, 0.55)
COUNT = (0.05, 0.8)
LINE = (0.85, 1.25)
T_DONE, T_FACT = 1.3, 1.6
# per round: sky top, sky at the horizon, ground colour, sun x (None = night)
PALETTES = [((58, 34, 110), (255, 150, 90), (150, 104, 66), 1005), ((40, 110, 210), (170, 214, 250), (120, 96, 72), 75),
            ((70, 90, 190), (255, 200, 120), (140, 100, 64), 1005), ((80, 50, 140), (255, 140, 110), (128, 86, 62), 75),
            ((30, 100, 200), (150, 205, 250), (110, 92, 70), 1005), ((90, 40, 120), (255, 120, 120), (130, 80, 60), 75),
            ((8, 10, 40), (40, 50, 110), (70, 62, 66), None)]

# name, line under it, metres, as shown, spoken, icon, and how it is drawn
PLACES = {
    "eiffel": dict(name="EIFFEL TOWER", sub="upside down", m=330, shown="330", say="the Eiffel Tower", icon="🙃",
                   kind="flip", lm="eiffel"),
    "burj": dict(name="BURJ KHALIFA", sub="upside down", m=828, shown="828", say="Burj Khalifa", icon="🙃",
                 kind="flip", lm="burj"),
    "empire": dict(name="EMPIRE STATE", sub="upside down", m=443, shown="443", say="the Empire State", icon="🙃",
                   kind="flip", lm="empire"),
    "everest": dict(name="MOUNT EVEREST", sub="upside down", m=8849, shown="8,849", say="Mount Everest upside down", icon="🏔️",
                    kind="everest"),
    "canyon": dict(name="GRAND CANYON", sub="at its deepest", m=1857, shown="1,857", say="the Grand Canyon",
                   icon="🏜️", kind="canyon"),
    "titanic": dict(name="TITANIC WRECK", sub="Atlantic Ocean", m=3800, shown="3,800", say="the Titanic",
                    icon="🚢", kind="water", pic="🚢", floor=True),
    "penguin": dict(name="PENGUIN DIVE", sub="emperor penguin", m=564, shown="564", say="a diving penguin",
                    icon="🐧", kind="water", pic="🐧", dive=True, ice=True),
    "ocean": dict(name="THE OCEAN", sub="on average", m=3682, shown="3,682", say="the average ocean", icon="🌊",
                  kind="water", pic="🐙", floor=True, fish=True),
    "baikal": dict(name="LAKE BAIKAL", sub="deepest lake", m=1642, shown="1,642", say="Lake Baikal", icon="🇷🇺",
                   kind="lake"),
    "cave": dict(name="DEEPEST CAVE", sub="Georgia", m=2212, shown="2,212", say="the deepest cave", icon="🦇",
                 kind="cave"),
    "whale": dict(name="WHALE DIVE", sub="beaked whale", m=2992, shown="2,992", say="a diving whale", icon="🐋",
                  kind="water", pic="🐋", dive=True),
    "mine": dict(name="DEEPEST MINE", sub="South Africa", m=4000, shown="~4,000", say="the deepest mine", icon="⛏️",
                 kind="mine"),
    "kola": dict(name="DEEPEST HOLE", sub="Kola, Russia", m=12262, shown="12,262", say="the deepest hole ever drilled",
                 icon="🕳️", kind="kola"),
    "trench": dict(name="MARIANA TRENCH", sub="Pacific Ocean", m=10935, shown="10,935", say="the Mariana Trench",
                   icon="🌊", kind="trench"),
}
ROUNDS = [
    dict(a="eiffel", b="canyon", tier="EASY", fact="You could stack over 5 Eiffel Towers in it", femoji="🏜️",
         said="The canyon! Over five Eiffel Towers deep!", sticker="😎"),
    dict(a="titanic", b="burj", tier="EASY", fact="The Titanic sank in 1912 and was found in 1985", femoji="🚢",
         said="The Titanic! Way deeper!", sticker="😮"),
    dict(a="empire", b="penguin", tier="MEDIUM", fact="Emperor penguins can hold their breath for over 20 minutes",
         femoji="🐧", said="The penguin dives deeper!", sticker="🤩"),
    dict(a="everest", b="ocean", tier="MEDIUM", fact="The ocean is only about 3.7 km deep on average", femoji="🌊",
         said="Everest! More than twice as deep!", sticker="🤯"),
    dict(a="baikal", b="cave", tier="HARD", fact="Baikal is the deepest lake on Earth, and the cave still wins",
         femoji="🦇", said="The cave! Deeper than the deepest lake!", sticker="😱"),
    dict(a="whale", b="mine", tier="INSANE", fact="It's so hot down there that the mine is cooled with ice",
         femoji="⛏️", said="The mine! About four kilometers down!", sticker="🥵"),
    dict(a="kola", b="trench", tier="IMPOSSIBLE", fact="The Kola hole is only 23 cm wide!", femoji="🕳️",
         said="The hole! Deeper than the Mariana Trench!", sticker="🏆"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE
SAY_FIX = {"Baikal": "By-call"}


def say(text):
    for k, v in SAY_FIX.items():
        text = text.replace(k, v)
    return text


def number(s):
    return float(s.replace(",", "").replace("~", ""))


# ---------------------------------------------------------------- the things that go down
def everest_body():
    p = lmk.Pen(0.44)
    rock, rock_d, snow = (132, 120, 128), (98, 88, 100), (246, 248, 252)
    sx = 0.68
    ridge = [(-0.62, 0), (-0.45, 0.28), (-0.38, 0.33), (-0.28, 0.52), (-0.2, 0.6), (-0.12, 0.74), (-0.04, 0.9),
             (0.02, 1.0), (0.1, 0.86), (0.18, 0.8), (0.27, 0.66), (0.34, 0.6), (0.44, 0.42), (0.52, 0.3), (0.62, 0)]
    def X(pts):
        return [(x * sx, y) for x, y in pts]
    p.poly(X(ridge), rock)
    p.poly(X([(0.02, 1.0), (0.1, 0.86), (0.18, 0.8), (0.27, 0.66), (0.34, 0.6), (0.44, 0.42), (0.52, 0.3), (0.62, 0),
              (0.12, 0), (0.0, 0.5)]), rock_d)
    p.pattern(lambda q: q.poly(X([(-0.7, 0.62), (-0.22, 0.58), (-0.14, 0.5), (-0.06, 0.62), (0.03, 0.46),
                                  (0.1, 0.6), (0.2, 0.52), (0.3, 0.6), (0.7, 0.56), (0.7, 1.1), (-0.7, 1.1)]), snow))
    p.pattern(lambda q: [q.line(X([(x, 0.0), (x * 0.3 + 0.01, 0.9)]), (86, 78, 88, 120), 0.008)
                         for x in (-0.4, -0.2, 0.25, 0.45)])
    p.light(1.08, 0.86)
    return p.done()


def water_rgb(w, h, top=(96, 198, 244), bot=(6, 22, 66)):
    t = np.clip(np.arange(h) / BIG_D, 0, 1.15)[:, None] ** 0.8
    col = np.array(top, float)[None, :] * (1 - t) + np.array(bot, float)[None, :] * t
    return np.repeat(col[:, None, :], w, 1)


ROCK_COLS = [(150, 104, 70), (128, 88, 62), (170, 124, 82), (112, 80, 60), (140, 110, 84), (98, 72, 58)]
CANYON_COLS = [(214, 112, 70), (190, 92, 58), (232, 150, 96), (170, 80, 52), (222, 130, 80), (156, 74, 50)]


def rock_rgb(w, h, seed, cols=ROCK_COLS, hot=False):
    rr = random.Random(seed)
    img = np.zeros((h, w, 3))
    y = 0
    k = rr.randrange(len(cols))
    while y < h:
        bh = rr.randint(22, 52)
        img[y:y + bh] = cols[k % len(cols)]
        y += bh
        k += rr.randint(1, 2)
    noise = np.random.default_rng(seed).random((h, w))[..., None]
    img *= 0.92 + 0.12 * noise
    if hot:                                                  # the rock gets hotter the deeper you go
        t = np.clip(np.arange(h) / BIG_D, 0, 1)[:, None, None] ** 2.2
        img = img * (1 - 0.55 * t) + np.array((255, 90, 30)) * 0.55 * t
    return img


class Item:
    """Something that goes down from the ground. draw(h) -> RGBA picture h px deep (top = the ground)."""

    def __init__(self, key):
        self.key, self.p = key, PLACES[key]
        kind = self.p["kind"]
        self.body = None
        if kind == "flip":
            self.body = lmk.Landmark(self.p["lm"]).body.rotate(180)
        elif kind == "everest":
            self.body = everest_body().rotate(180)
        self._cache = {}
        ref = np.asarray(self.draw(600).getchannel("A")) > 60
        self.rows_l = np.array([np.argmax(r) if r.any() else -1 for r in ref]) / ref.shape[1]
        self.rows_r = np.array([len(r) - np.argmax(r[::-1]) if r.any() else -1 for r in ref]) / ref.shape[1]
        bot = len(ref) - 1 - np.argmax(ref.any(1)[::-1])
        self.bottom_x = (self.rows_l[bot] + self.rows_r[bot]) / 2   # where its deepest point is, across (0..1)

    def width(self, h):
        return h * self.body.width / self.body.height if self.body is not None else COL_W

    def extent(self, f0, f1):
        """Leftmost and rightmost edge (0..1 across) between depths f0 and f1 (0 = the ground, 1 = the bottom)."""
        n = len(self.rows_l)
        l, r = self.rows_l[int(f0 * (n - 1)):int(f1 * (n - 1)) + 1], self.rows_r[int(f0 * (n - 1)):int(f1 * (n - 1)) + 1]
        ok = l >= 0
        return (l[ok].min(), r[ok].max()) if ok.any() else (0.5, 0.5)

    def draw(self, h):
        h = max(4, int(round(h)))
        if self.body is not None:
            return self.body.resize((max(2, int(round(self.width(h)))), h), Image.LANCZOS)
        w, kind, p = COL_W, self.p["kind"], self.p
        mask = Image.new("L", (w, h))
        md = ImageDraw.Draw(mask)
        if kind == "lake":
            pts = [(0, 0), (w, 0)]
            for k in range(25):
                t = k / 24
                pts.append((w / 2 + w * (0.5 - 0.3 * t ** 1.5), t * h))
            for k in range(24, -1, -1):
                t = k / 24
                pts.append((w / 2 - w * (0.5 - 0.3 * t ** 1.5), t * h))
            md.polygon(pts, fill=255)
        else:
            md.rounded_rectangle((0, -30, w - 1, h - 1), 22, fill=255)
        if kind in ("water", "lake"):
            rgb = water_rgb(w, h)
        elif kind == "trench":
            rgb = water_rgb(w, h)
            floor = int(h * 0.56)                                 # the sea floor, then the trench in the middle
            rock = rock_rgb(w, h, 7, [(104, 80, 66), (88, 68, 58), (120, 92, 72), (76, 60, 54)])
            xs = np.arange(w)[None, :]
            ys = np.arange(h)[:, None]
            t = np.clip((ys - floor) / max(1, h - floor), 0, 1)
            half = w * (0.5 - 0.46 * t ** 0.9)
            inside = np.abs(xs - w / 2) < half
            edge = (ys >= floor) & (np.abs(np.abs(xs - w / 2) - half) < 5) | (np.abs(ys - floor) < 4) & ~inside
            rgb = np.where(((ys >= floor) & ~inside)[..., None], rock, rgb)
            rgb = np.where(edge[..., None], np.array((40, 30, 30), float), rgb)
        elif kind == "canyon":
            rgb = rock_rgb(w, h, 3, CANYON_COLS)
            ys = np.arange(h)[:, None] / max(1, h)
            steps = np.floor(ys * 7) / 7
            half = w * (0.47 - 0.4 * (0.6 * steps + 0.4 * ys))   # stepped canyon walls, wide at the top
            air = np.abs(np.arange(w)[None, :] - w / 2) < half
            sky = np.array((250, 214, 170), float) * (1 - ys[..., None]) + np.array((200, 150, 120)) * ys[..., None]
            rgb = np.where(air[..., None], np.broadcast_to(sky, (h, w, 3)), rgb)
        else:
            rgb = rock_rgb(w, h, {"cave": 11, "mine": 12, "kola": 13}[kind], hot=kind == "kola")
        img = Image.fromarray(rgb.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
        d = ImageDraw.Draw(img)
        rr = random.Random(sum(map(ord, self.key)))
        if kind in ("water", "lake", "trench"):
            ov = Image.new("RGBA", (w, h))                        # see-through bits go on their own layer
            od = ImageDraw.Draw(ov)
            for k in range(4):                                    # light from the surface
                x0 = rr.uniform(0, w)
                od.polygon([(x0, 0), (x0 + 30, 0), (x0 - 40, min(h, 190)), (x0 - 80, min(h, 190))],
                           fill=(255, 255, 255, 30))
            for k in range(int(h / 26)):                          # bubbles
                x, y, r = rr.uniform(14, w - 14), rr.uniform(10, h - 10), rr.uniform(2, 5)
                od.ellipse((x - r, y - r, x + r, y + r), outline=(220, 240, 255, 150), width=2)
            img.alpha_composite(ov)
            d.line((0, 3, w, 3), fill=(220, 245, 255, 255), width=5)
        if p.get("ice"):
            d.polygon([(0, 0), (w * 0.62, 0), (w * 0.56, 16), (w * 0.1, 22), (0, 14)], fill=(244, 250, 255, 255))
        if p.get("floor"):
            d.rectangle((0, h - 22, w, h), fill=(170, 150, 110, 255))
            for k in range(8):
                x = rr.uniform(0, w)
                d.ellipse((x - 18, h - 30, x + 18, h - 14), fill=(176, 156, 116, 255))
        if p.get("fish") and h > 160:
            for ch, fx, fy in (("🐟", 0.25, 0.12), ("🐠", 0.7, 0.24)):
                paste_center(img, emoji(ch, 44), w * fx, h * fy)
        if kind == "lake" and h > 120:
            paste_center(img, emoji("🦭", 54), w * 0.3, 40)
        if kind == "cave":
            pts = [(w * (0.5 + 0.28 * math.sin(t * 9.0) * (0.6 + 0.4 * math.cos(t * 3.0))), t * h)
                   for t in np.linspace(0, 1, 60)]
            d.line(pts, fill=(28, 20, 26, 255), width=30, joint="curve")
            for x, y in pts[6::9]:
                d.polygon([(x - 18, y - 8), (x - 10, y - 8), (x - 14, y + 12)], fill=(150, 120, 96, 255))
        if kind == "mine":
            d.rectangle((w / 2 - 15, 0, w / 2 + 15, h), fill=(30, 22, 24, 255))
            y, side = 60, 1
            while y < h - 30:
                x2 = w / 2 + side * w * 0.42
                d.rectangle((min(w / 2, x2), y, max(w / 2, x2), y + 14), fill=(30, 22, 24, 255))
                y += 66
                side = -side
            cy = h * 0.35
            d.rectangle((w / 2 - 11, cy - 16, w / 2 + 11, cy + 16), fill=(250, 200, 60, 255))
            for k in range(6):
                x, y = rr.uniform(20, w - 20), rr.uniform(h * 0.7, h - 20)
                d.ellipse((x - 5, y - 4, x + 5, y + 4), fill=(255, 210, 60, 255))
        if kind == "kola":
            d.line((w / 2, 0, w / 2, h - 6), fill=(18, 12, 14, 255), width=6)
            glow = Image.new("RGBA", (120, 120))
            ImageDraw.Draw(glow).ellipse((30, 30, 90, 90), fill=(255, 210, 90, 255))
            paste_center(img, glow.filter(ImageFilter.GaussianBlur(14)), w / 2, h - 8)
        if kind == "canyon":
            d.rectangle((w / 2 - w * 0.07, h - 14, w / 2 + w * 0.07, h), fill=(70, 150, 220, 255))
        # what sits at the bottom
        pic = {"cave": "🧗", "mine": "⛏️", "trench": "🦑"}.get(kind) or p.get("pic")
        if pic and h > 70:
            size = int(min(96, h * 0.32, w * 0.4))
            e = emoji(pic, size)
            if p.get("dive"):
                e = e.rotate(-70 if pic == "🐋" else 150, Image.BICUBIC, expand=True)
                ov = Image.new("RGBA", (w, h))
                od = ImageDraw.Draw(ov)
                for k in range(1, 12):                            # the dive path
                    y = (h - size) * k / 12
                    od.ellipse((w / 2 - 3, y - 3, w / 2 + 3, y + 3), fill=(255, 255, 255, 170))
                img.alpha_composite(ov)
            elif pic == "🚢":
                e = e.rotate(-22, Image.BICUBIC, expand=True)
                g = e.convert("L").convert("RGBA")
                a_ = e.getchannel("A")
                e = Image.blend(e, g, 0.45)                       # an old, faded wreck
                e.putalpha(a_)
            bottom = h - (22 if p.get("floor") else 6)
            if kind == "trench":
                size = int(min(size, 70))
                e = emoji(pic, size)
            paste_center(img, e, w / 2, bottom - e.height / 2 + (8 if p.get("floor") else 0))
        img.putalpha(Image.fromarray(np.minimum(np.asarray(mask), np.asarray(img.getchannel("A")))))
        return img

    def sticker(self, h, pad=16):
        h = max(4, int(round(h)))
        if h in self._cache:
            return self._cache[h]
        b = self.draw(h)
        size = (b.width + 2 * pad, b.height + 2 * pad)
        a = Image.new("L", size)
        a.paste(b.getchannel("A"), (pad, pad))
        white = lmk.dilate(a, 3.2)
        ink = lmk.dilate(white, 1.6)
        out = Image.new("RGBA", size)
        sh = Image.new("RGBA", size, (0, 0, 20, 255))
        sh.putalpha(ink.point(lambda v: int(v * 0.4)))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)), (6, 6))
        for m, c in ((ink, INK), (white, (255, 255, 255))):
            layer = Image.new("RGBA", size, c + (255,))
            layer.putalpha(m)
            out.alpha_composite(layer)
        out.alpha_composite(b, (pad, pad))
        if len(self._cache) > 80:
            self._cache.clear()
        self._cache[h] = (out, pad)
        return out, pad


# ---------------------------------------------------------------- background
def make_bg(top, horizon, ground, sun_x, seed):
    a = np.linspace(0, 1, SURFACE_Y)[:, None] ** 1.2
    sky = np.array(top, float)[None, :] * (1 - a) + np.array(horizon, float)[None, :] * a
    img = np.zeros((H, W, 3))
    img[:SURFACE_Y] = sky[:, None, :]
    im = Image.fromarray(img.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(im)
    rr = random.Random(seed)
    if sun_x is None:
        for _ in range(140):
            x, y, s = rr.uniform(0, W), rr.uniform(0, SURFACE_Y - 40), rr.choice((1.2, 1.6, 2.2))
            d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 255, 255, rr.randint(120, 255)))
        d.ellipse((930, 560, 1010, 640), fill=(246, 242, 220, 255))
        d.ellipse((950, 548, 1030, 628), fill=tuple(int(c) for c in sky[590]) + (255,))
    else:
        g = Image.new("RGBA", (360, 360))
        ImageDraw.Draw(g).ellipse((90, 90, 270, 270), fill=(255, 236, 190, 150))
        paste_center(im, g.filter(ImageFilter.GaussianBlur(40)), sun_x, 640)
        ImageDraw.Draw(im).ellipse((sun_x - 46, 594, sun_x + 46, 686), fill=(255, 244, 205, 255))
    return im


def make_underground(ground, seed, night):
    hh = H - SURFACE_Y + 8
    t = np.linspace(0, 1, hh)[:, None]
    top, bot = np.array(tq.shade_c(ground, 0.95), float), np.array((26, 18, 24), float)
    col = top[None, :] * (1 - t ** 0.7) + bot[None, :] * t ** 0.7
    img = np.repeat(col[:, None, :], W, 1)
    rr = random.Random(seed)
    y = 30
    while y < hh:                                              # faint layers in the ground
        img[y:y + 4] *= 0.86
        y += rr.randint(50, 110)
    noise = np.random.default_rng(seed).random((hh, W))[..., None]
    img *= 0.94 + 0.08 * noise
    im = Image.fromarray(img.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(im)
    for _ in range(70):                                        # pebbles
        x, y, r = rr.uniform(0, W), rr.uniform(20, hh), rr.uniform(4, 12)
        c = tq.shade_c(ground, rr.uniform(0.5, 0.9))
        d.ellipse((x - r, y - r * 0.7, x + r, y + r * 0.7), fill=c + (255,))
    for ch in ("🦴", "🐚", "🦴", "💎", "🐚"):
        e = emoji(ch, int(rr.uniform(40, 60))).rotate(rr.uniform(-40, 40), Image.BICUBIC, expand=True)
        e.putalpha(e.getchannel("A").point(lambda v: int(v * 0.28)))
        im.alpha_composite(e, (int(rr.uniform(20, W - 80)), int(rr.uniform(120, hh - 80))))
    d.rectangle((0, 0, W, 14), fill=(84, 150, 70, 255) if not night else (44, 80, 50, 255))
    d.rectangle((0, 14, W, 20), fill=(60, 110, 52, 255) if not night else (30, 56, 36, 255))
    return im


# ---------------------------------------------------------------- the round
def question_card():
    a = join(rtext("WHICH IS", 66, stroke=7), rtext("DEEPER?", 92, fill=GOLD, stroke=9), emoji("🌊", 84), gap=14)
    b = join(emoji("📏", 34), rtext("measured straight down", 36, fill=(215, 225, 250), stroke=4), gap=8)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 22, 46, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 8 + a.height / 2)
    paste_center(card, b, card.width / 2, 8 + a.height + b.height / 2)
    return mx.fit(card, 960)


class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.r = idx, ui, r["tier"], r
        tier = r["tier"]
        a, b = PLACES[r["a"]], PLACES[r["b"]]
        self.keys = [r["a"], r["b"]]
        self.opts = [a, b]
        self.items = [ui["items"][k] for k in self.keys]
        self.ans = 0 if a["m"] > b["m"] else 1
        win, lose = self.opts[self.ans], self.opts[1 - self.ans]
        assert win["m"] >= MIN_MARGIN * lose["m"], f"{r['a']} vs {r['b']} is too close to call"
        self.win, self.lose = win, lose
        self.ratio = lose["m"] / win["m"]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        sa = a["say"]
        line = f"{sa[0].upper() + sa[1:]}, or {b['say']}?"
        if self.first:
            line = f"{HOOK_LINE} Which is deeper? {line}"
        v_q = tts.say(say(line), speed=1.2) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.9)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        self.btn = [tq.place_button(o, OPT_COLS[j]) for j, o in enumerate(self.opts)]
        self.btn_ok = tq.place_button(win, rc.YES_COL, "✅")
        self.btn_off = tq.grey(tq.place_button(lose, rc.OFF_COL))
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        diff = number(win["shown"]) - number(lose["shown"])
        if "~" in win["shown"] + lose["shown"]:
            dtxt = f"+~{int(round(diff, -1 if diff < 1000 else -2)):,}"
        else:
            dtxt = f"+{int(round(diff)):,}"
        self.diff_pill = tq.m_pill(dtxt, INK, 46, em="⬇️")
        self.sticker = emoji(r["sticker"], 130)
        self.crown = emoji("👑", 100)
        self.card = ui["card"]
        self.tcol, e = TIERS[tier]
        self.count = rtext(f"{idx}/{N}", 46, fill=GOLD if self.danger else (255, 255, 255), stroke=5)
        self.tag = rounded_card(int(rfont(30).getlength(tier)) + 44, 48, 24, self.tcol + (255,), outline=INK + (255,),
                                width=3)
        ImageDraw.Draw(self.tag).text((self.tag.width / 2, 25), tier, font=rfont(30), fill=INK, anchor="mm")
        self.level_up = tier != prev_tier and idx > 1
        self.banner = None
        if self.level_up:
            self.banner = join(rtext("ONLY 1% KNOW THIS" if tier == "IMPOSSIBLE" else f"{tier}!",
                                     72 if tier == "IMPOSSIBLE" else 88, fill=self.tcol, stroke=9), emoji(e, 84))
            self.sounds += [(0.0, mq.sfx_glitch(), 0.9), (0.02, mq.sfx_boom(), 0.6), (0.05, mq.sfx_levelup(), 0.6)]
        self.opener = mx.fit(join(rtext(f"ONLY 1% GET #{N}", 88, fill=PINK, stroke=9), emoji("💀", 90)), 960) \
            if self.first else None
        self.nums = {k: rtext(str(k), 140, fill=PINK if k == 1 else (255, 255, 255), stroke=13) for k in (1, 2, 3)}
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        self.show_at = -2.0 if self.first else self.fly * 0.4
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        if not self.first:
            self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.8), (self.show_at + 0.05, mv.sfx_pop(), 0.8),
                            (self.show_at + 0.15, mv.sfx_pop(), 0.7), (self.show_at + 0.3, mq.sfx_pling(), 0.4)]
        for at in self.btn_at:
            self.sounds.append((at + 0.1, mv.sfx_click(), 0.45))
        for j, bb in enumerate(self.count_beats):
            self.sounds += [(bb * B, mq.sfx_tock(high=j == 2), 1.0), (bb * B, mv.sfx_click(), 0.5)]
            if self.danger:
                self.sounds.append((bb * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds.append((self.count_beats[-1] * B, mq.sfx_boom(), 0.6))
        self.sounds.append((self.reveal - 1.2 * B, mv.sfx_riser(1.2 * B), 0.6))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, mv.sfx_ding(), 0.8), (rv0 + 0.02, mq.sfx_glitch(), 0.5),
                        (rv0 + 0.05, mv.sfx_whoosh(0.55, up=False), 0.7)]
        k, tk = 0, COUNT[0] + 0.04
        while tk < COUNT[1] - 0.03:
            self.sounds.append((rv0 + tk, mv.sfx_tick(high=k % 2 == 0), 0.35))
            k, tk = k + 1, tk + 0.075
        self.sounds += [(rv0 + LINE[0], mv.sfx_whoosh(0.4), 0.7), (rv0 + LINE[1], mv.sfx_pop(), 0.8),
                        (rv0 + T_DONE, mq.sfx_pling(), 0.7), (rv0 + T_DONE + 0.02, mv.sfx_ding(), 0.6),
                        (rv0 + T_DONE + 0.2, mv.sfx_click(), 0.8)]
        if not self.last:
            self.sounds.append((self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6))
        if tts:
            v_a = tts.say(say(r["said"]), speed=1.12)
            self.voices.append((0.12, v_q))
            self.voices.append((self.reveal + 0.08, v_a))
            if self.cta:
                self.cta_at = max(self.cta_at, 0.08 + len(v_a) / SR + 0.2)
                self.voices.append((self.reveal + self.cta_at, tts.say(mc.CTA_LINE, speed=1.12)))
        if self.cta:
            self.cta_card = rounded_card(820, 196, 98, INK + (238,), outline=PINK + (255,), width=6)
            paste_center(self.cta_card, rtext(f"GOT {idx}/{idx} SO FAR?", 52, fill=GOLD, stroke=5), 490, 64)
            paste_center(self.cta_card, rtext("LIKE THIS VIDEO!", 64, stroke=6), 490, 132)
            self.thumb = emoji("👍", 132)
            ca_ = self.reveal + self.cta_at
            self.sounds += [(ca_, mv.sfx_pop(), 0.9), (ca_ + 0.02, mq.sfx_pling(), 0.5),
                            (ca_ + 0.45, mv.sfx_click(), 0.8)]
        rr = random.Random(idx * 43)
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1250, -400), rr.randint(12, 24), rr.choice(CONF_COLS),
                      rr.uniform(0, 3)) for _ in range(60)]

    def depth(self, j, rv):
        if rv <= 0:
            return PRE_D
        tgt = BIG_D * self.opts[j]["m"] / self.win["m"]
        k = ease_out_back(clamp((rv - GROW[0]) / (GROW[1] - GROW[0])), 1.3)
        return max(4.0, PRE_D + (tgt - PRE_D) * k)

    def places(self, ds):
        ws = [it.width(d) for d, it in zip(ds, self.items)]
        xl, xr = BTN_X
        need = ws[0] / 2 + ws[1] / 2 + GAP - (xr - xl)
        if need > 0:
            xl, xr = xl - need / 2, xr + need / 2
        return [xl, xr], ws

    def background(self, t):
        ui = self.ui
        T = self.t0 + t
        k = 1.0 if self.first else ease_in_out(clamp(t / self.fly))
        i = self.idx - 1
        im = ui["skies"][i].copy() if k >= 1 else Image.blend(ui["skies"][i - 1], ui["skies"][i], k)
        night = PALETTES[i][3] is None
        if not night:
            for pic, x0, y, sp, al in ui["clouds"]:
                x = (x0 + sp * T) % (W + 400) - 300
                paste_center(im, pic, x + pic.width / 2, y, al)
        ug = ui["unders"][i] if k >= 1 else Image.blend(ui["unders"][i - 1], ui["unders"][i], k)
        im.alpha_composite(ug, (0, SURFACE_Y - 8))
        if not self.first:
            blur = math.sin(math.pi * clamp(t / self.fly)) * 0.9
            im = mm.zoom_blur(im, blur)
            im = rgb_split(im, 22 * blur)
        return im

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        im = self.background(t)
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, (W / 2, SURFACE_Y + 300)))
        out_k = 1.0
        if not self.last:
            out_k = 1 - ease_in_cubic(clamp((t - (self.dur - 0.3)) / 0.25))
        done = rv > T_DONE
        ds = []
        for j in range(2):
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j) / 0.32), 1.8)
            dd = self.depth(j, rv) * clamp(ki * out_k, 0, 1.2)
            if rv <= 0:
                for jj, bb in enumerate(self.count_beats):
                    tb = t - bb * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        dd *= 1 + 0.06 * (1 - ease_out_cubic(tb / 0.3))
            elif j == self.ans and done:
                dd *= 1 + 0.012 * beat_pulse(T)
            ds.append(dd)
        xs, ws = self.places([max(d_, 1) for d_ in ds])
        wj = self.ans
        if done:
            kb = clamp((rv - T_DONE) / 0.3) * out_k
            if kb > 0.01:
                paste_center(im, ui["burst_big"].rotate(rv * 30, Image.BICUBIC), xs[wj], SURFACE_Y + ds[wj] * 0.6,
                             0.4 * kb)
        bots = []
        for j in range(2):
            it = self.items[j]
            if ds[j] < 4:
                bots.append(None)
                continue
            st, pad = it.sticker(ds[j])
            x0 = xs[j] - st.width / 2
            pic = st if not (done and j != wj) else tq.dim(st)
            im.alpha_composite(pic, (int(x0), int(SURFACE_Y - pad)))
            bots.append((xs[j] - ws[j] / 2 + it.bottom_x * ws[j], SURFACE_Y + ds[j]))
        if rv > LINE[0] and bots[0] and bots[1]:
            kl = ease_in_out(clamp((rv - LINE[0]) / (LINE[1] - LINE[0]) * 1.6))
            kb2 = ease_in_out(clamp((rv - LINE[0] - 0.15) / (LINE[1] - LINE[0] - 0.15)))
            lj = 1 - wj
            y_line = bots[lj][1]
            f0 = ds[lj] / ds[wj]
            el, er = self.items[wj].extent(min(f0, 1.0), 1.0)
            x0w = xs[wj] - ws[wj] / 2
            if wj == 1:
                xb, x_end = x0w + el * ws[wj] - 34, x0w + er * ws[wj] + 40
            else:
                xb, x_end = x0w + er * ws[wj] + 34, x0w + el * ws[wj] - 40
            xb = min(max(xb, 30), W - 30)
            if out_k > 0.01:
                lay = Image.new("RGBA", (W, H))
                tq.dashed(lay, xs[lj], x_end, y_line, kl)
                tq.bracket(lay, xb, y_line, bots[wj][1], kb2)
                if out_k < 1:
                    lay.putalpha(lay.getchannel("A").point(lambda v: int(v * out_k)))
                im.alpha_composite(lay)
            kp = ease_out_back(clamp((rv - LINE[1]) / 0.25), 2.0) * out_k
            if kp > 0.01:
                py = (y_line + bots[wj][1]) / 2
                dp = scaled(self.diff_pill, kp)
                px = xb - dp.width / 2 - 14 if wj == 1 else xb + dp.width / 2 + 14
                px = min(max(px, dp.width / 2 + 8), W - dp.width / 2 - 8)
                paste_center(im, dp, px, py)
        if done and bots[wj]:
            kc_ = ease_out_back(clamp((rv - T_DONE - 0.05) / 0.3), 2.0) * out_k
            bx, by = bots[wj]
            if kc_ > 0.01:
                cx = min(max(xs[wj], 70), W - 70)
                cy = SURFACE_Y - 56 - 220 * (1 - ease_out_cubic(clamp((rv - T_DONE - 0.05) / 0.25)))
                cr = scaled(self.crown, kc_ * (1 + 0.05 * beat_pulse(T))).rotate(4 * math.sin(rv * 5), Image.BICUBIC,
                                                                                 expand=True)
                paste_center(im, cr, cx, cy)
            for m in range(3):
                kr = clamp((rv - T_DONE - m * 0.08) / 0.5)
                if 0 < kr < 1:
                    cap.ring(im, bx, by, 30 + 220 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else GOLD,
                             255 * (1 - kr), 10 - 2 * m, 1.0)
        if rv <= 0:
            kv = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.2) / 0.3), 2.0)
            if kv > 0.01:
                paste_center(im, scaled(ui["vs"], kv * (1 + 0.05 * beat_pulse(T))), W / 2, SURFACE_Y + PRE_D * 0.5)
        for j, o in enumerate(self.opts):
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j) / 0.32), 1.8)
            ki *= out_k
            if ki <= 0.01:
                continue
            is_win = j == wj
            if rv <= 0:
                pill = tq.m_pill("???", OPT_COLS[j], em="❓")
            elif rv < COUNT[1]:
                v = o["m"] * ease_out_cubic(clamp((rv - COUNT[0]) / (COUNT[1] - COUNT[0])))
                pill = tq.m_pill(f"{int(v):,}", OPT_COLS[j])
            elif done:
                pill = tq.m_pill(o["shown"], GREEN, 46, em="👑") if is_win else tq.m_pill(o["shown"], OFF_COL, 40)
            else:
                pill = tq.m_pill(o["shown"], OPT_COLS[j])
            ps = clamp(ki, 0, 1.3) * (1 + 0.03 * beat_pulse(T))
            if done:
                ts = rv - T_DONE
                if 0 <= ts < 0.3:
                    ps *= 1 + 0.25 * (1 - ease_out_cubic(ts / 0.3))
            paste_center(im, mx.fit(scaled(pill, ps), 500), BTN_X[j], PILL_Y)
        d = ImageDraw.Draw(im)
        if header:
            paste_center(im, self.count, 92, 222)
            x0, x1, yb, bh_ = 160, 1000, 222, 22
            frac = 1.0 if t < self.fly else max(0.0, 1 - (t - self.fly) / (self.reveal - self.fly))
            d.rounded_rectangle((x0 - 5, yb - bh_ / 2 - 5, x1 + 5, yb + bh_ / 2 + 5), 16, fill=INK + (235,))
            colr = (255, 255, 255) if frac > 0.6 else CYAN if frac > 0.3 else PINK
            if frac > 0.01:
                d.rounded_rectangle((x0, yb - bh_ / 2, x0 + (x1 - x0) * frac, yb + bh_ / 2), 11, fill=colr + (255,))
            paste_center(im, self.tag, x0 + self.tag.width / 2, 285)
            nk = self.idx if rv > 0 else self.idx - 1
            if nk > 0:
                sc = 1 + 0.5 * (1 - ease_out_cubic(rv / 0.25)) if 0 < rv < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc), x1 - stk.width / 2 + 10, 288)
        kq = 1.0 if self.first else ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if card and kq > 0.01:
            paste_center(im, scaled(self.card, kq * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_CY)
        cta_on = self.cta and rv > self.cta_at
        for j in range(2):
            gx = BTN_X[j]
            kin = 1.0 if self.first else ease_out_back(clamp((t - self.btn_at[j]) / 0.3), 1.8)
            if kin <= 0.01:
                continue
            if rv <= 0:
                s = kin
                for jj, bb in enumerate(self.count_beats):
                    tb = t - bb * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        s *= 1 + 0.08 * (1 - ease_out_cubic(tb / 0.3))
                paste_center(im, scaled(self.btn[j], s), gx, BTN_Y)
            elif j == self.ans:
                k2 = ease_out_cubic(clamp(rv / 0.3))
                px = gx + (W / 2 - gx) * k2
                s = 1 + 0.18 * ease_out_back(clamp(rv / 0.3), 2.0) + 0.02 * beat_pulse(T)
                bs = ui["burst"].rotate(rv * 50, Image.BICUBIC)
                paste_center(im, scaled(bs, 0.9), px, BTN_Y, 0.85 * clamp(rv / 0.15) * out_k)
                paste_center(im, scaled(self.btn_ok, s), px, BTN_Y)
            else:
                if rv < 0.25:
                    paste_center(im, self.btn_off, gx + 12 * math.sin(rv * 70), BTN_Y)
                else:
                    tf = rv - 0.25
                    a = 1 - clamp((tf - 0.05) / 0.5)
                    if a > 0.01:
                        sgn = -1 if j == 0 else 1
                        sp = self.btn_off.rotate(-sgn * 120 * tf, Image.BICUBIC, expand=True)
                        paste_center(im, sp, gx + sgn * 150 * tf, BTN_Y + 2400 * tf * tf, a)
        if self.banner is not None and 0.05 < t < self.fly + 0.3:
            tb = t - 0.05
            sc = 1 + 1.0 * (1 - ease_out_cubic(tb / 0.16))
            a = clamp(tb / 0.06) * (1 - clamp((tb - self.fly + 0.05) / 0.25))
            paste_center(im, mx.fit(scaled(self.banner, sc), 1040).rotate(-4, Image.BICUBIC, expand=True), W / 2,
                         COUNT_Y, a)
        for j, bb in enumerate(self.count_beats):
            tb = t - bb * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.4 - 0.4 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, COUNT_Y,
                             a * 0.9)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.12 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if rv > 0:
            tc = rv - 0.3
            if tc > 0:
                d = ImageDraw.Draw(im)
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = W / 2 + vx * tc, BTN_Y - 60 + vy * tc + 2400 * tc * tc
                    if py < H:
                        w2 = sz * abs(math.cos(spin + tc * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=INK + (255,))
            sk = ease_out_back((rv - T_FACT - 0.2) / 0.25, 2.2)
            if sk > 0.01:
                paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                             962, BTN_Y - 24)
            fk = ease_out_back((rv - T_FACT) / 0.3)
            if fk > 0.01 and not cta_on:
                paste_center(im, scaled(self.fact, fk), W / 2, FACT_Y)
            fl = 1 - clamp(rv / 0.14)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(190 * fl))))
            im = shake(im, 28 * (1 - rv / 0.35) if rv < 0.35 else 0, t)
            if rv < 0.18:
                im = rgb_split(im, 16 * (1 - rv / 0.18))
            td = rv - T_DONE
            if 0 <= td < 0.2:
                im = shake(im, 14 * (1 - td / 0.2), t)
        else:
            for bb in self.count_beats:
                tb = t - bb * B
                if 0 <= tb < 0.15:
                    im = shake(im, 14 * (1 - tb / 0.15), t)
                    im = rgb_split(im, 10 * (1 - tb / 0.15))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 30, 60, int(90 * (1 - tb / 0.2)))))
        if cta_on:
            ct = rv - self.cta_at
            k3 = ease_out_back(ct / 0.3, 2.0) * (1 - ease_in_cubic(clamp((t - (self.dur - 0.45)) / 0.25)))
            if k3 > 0.01:
                cc_ = self.cta_card.copy()
                tap = 1 - 0.18 * math.sin(math.pi * clamp((ct - 0.45) / 0.2))
                th = scaled(self.thumb, tap * (1 + 0.08 * beat_pulse(T))).rotate(10 * math.sin(ct * 7), Image.BICUBIC,
                                                                                 expand=True)
                paste_center(cc_, th, 98, 98)
                paste_center(im, scaled(cc_, k3 * (1 + 0.025 * beat_pulse(T))).rotate(-2, Image.BICUBIC,
                                                                                     expand=True), W / 2, CTA_Y)
        if self.level_up and t < 0.35:
            im = glitch(im, 1 - t / 0.35, int(t * 30) + self.idx * 7)
        out = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if out > 0 and not self.last:
            im = rgb_split(im, 20 * out)
        return im


def build(voice="am_adam"):
    import make_owner_quiz as ow
    tts = ow.OwnerTTS(voice, "en-us") if voice != "none" else None
    keys = sorted({k for r in ROUNDS for k in (r["a"], r["b"])})
    rr = random.Random(4)
    clouds = [(tq.cloud_sprite(k, int(rr.uniform(160, 240))), rr.uniform(0, W + 400), rr.uniform(575, 650),
               rr.uniform(10, 24), rr.uniform(0.55, 0.9)) for k in range(5)]
    ui = {"skies": [make_bg(*p, seed=i) for i, p in enumerate(PALETTES)],
          "unders": [make_underground(p[2], 20 + i, p[3] is None) for i, p in enumerate(PALETTES)], "clouds": clouds,
          "vig": [mc.red_vignette(i / 10) for i in range(11)], "burst": mq.sunburst(620, GREEN),
          "burst_big": mq.sunburst(760, GOLD), "card": question_card(), "vs": kc.vs_badge(),
          "items": {k: Item(k) for k in keys}}
    rounds, prev = [], ROUNDS[0]["tier"]
    for i, r in enumerate(ROUNDS, 1):
        sc = Round(i, r, prev, ui, tts)
        rounds.append(sc)
        prev = r["tier"]
    starts, t = [], 0.0
    for sc in rounds:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return rounds, starts, t, ui


COVER_ROUND = 4


def make_cover(scenes, ui, path):
    r = scenes[COVER_ROUND - 1]
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(rtext("WHICH IS", 110, stroke=11), rtext("DEEPER?", 140, fill=GOLD, stroke=13),
                                 gap=18), 1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 290)
    paste_center(im, mx.fit(join(emoji("⬇️", 76), rtext("HOW FAR DOWN?", 84, fill=CYAN, stroke=9), emoji("🌊", 76),
                                 gap=12), 900).rotate(-3, Image.BICUBIC, expand=True), W / 2, 455)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_deeper_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--stills-dir", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    scenes, starts, total, ui = build(a.voice)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {sc.keys[sc.ans]} {sc.win['shown']} m "
              f"beats {sc.keys[1 - sc.ans]} {sc.lose['shown']} m ({1 / sc.ratio:.2f}x)  (button {sc.ans + 1})")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "deeper_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"dp_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_deeper")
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
