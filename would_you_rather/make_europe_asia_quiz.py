#!/usr/bin/env python3
""""EUROPE OR ASIA? (only 1% get 9/9)" Short (1080x1920), spinning globe, no intro and no ending.

Each round the colourful globe spins to a country, which rises off the map filled with its flag, and you
pick EUROPE, BOTH or ASIA (three buttons) before the 3-2-1. On the drop the real Europe-Asia line draws
itself across the globe as a glowing red dashed line (Ural Mountains, Ural River, Caspian Sea, the crest
of the Greater Caucasus, Black Sea, Bosporus, Sea of Marmara, Dardanelles, Aegean), the country turns blue
(Europe) or orange (Asia), and the ones that are both split in two along the line and pull apart; EUROPE
and ASIA tags appear on each side, the right button lights up and a fact pops up. Easy to impossible;
Armenia and Azerbaijan are red-alert rounds. Frame one is already round 1. About 55 seconds.

The line follows the most common convention (the watershed of the Greater Caucasus); it is drawn from a
hand-traced approximation, accurate to within a few km at this scale.
Borders: Natural Earth (public domain). Flags: public domain.

    python3 make_europe_asia_quiz.py
    python3 make_europe_asia_quiz.py --stills 0,5,9
    python3 make_europe_asia_quiz.py --cover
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
from shapely.geometry import Polygon  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

import globe as G  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_equator_quiz as eq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_country_quiz as mcq  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
GC = (540, 1020)
CARD_Y = 425
PILL_Y = 592
NUM_Y = 712
BTN_Y = 1452
FACT_Y = 1590
HOOK_Y = 1735
EU = (36, 150, 255)
AS = (246, 146, 22)
BOTH = (160, 80, 240)
LINE = (255, 60, 80)
FLAG_DIR = os.path.join(HERE, "flags")
TIERS = mc.TIERS
START_VIEW = (-15.0, 32.0, 430.0)

# The Europe-Asia line, north to south (lon, lat).
BOUNDARY = [
    (70.0, 86.0), (70.0, 76.0), (69.0, 72.5), (66.0, 68.8),                         # Kara Sea
    (65.2, 67.8), (64.0, 67.0), (62.5, 66.3), (61.0, 65.6), (59.6, 65.0), (59.3, 64.0), (59.2, 63.0),
    (59.3, 62.0), (59.4, 61.0), (59.3, 60.0), (59.6, 59.0), (59.7, 58.0), (59.8, 57.0), (59.4, 56.0),
    (59.0, 55.0), (58.0, 54.25), (58.5, 53.0), (58.7, 52.0), (58.6, 51.2),          # Ural Mountains
    (57.0, 51.5), (55.1, 51.75), (53.0, 51.5), (51.4, 51.2), (51.6, 50.0), (51.6, 49.0), (51.8, 48.0),
    (51.9, 47.1), (51.8, 46.8),                                                     # Ural River
    (50.5, 43.5), (50.0, 40.5),                                                     # Caspian Sea
    (49.0, 40.85), (48.4, 41.03), (47.86, 41.22), (47.3, 41.5), (46.5, 41.85), (45.7, 42.25), (45.0, 42.55),
    (44.52, 42.70), (43.5, 42.88), (42.6, 43.2), (41.5, 43.3), (40.6, 43.5), (39.6, 43.9), (38.6, 44.4),
    (37.4, 44.85),                                                                  # Greater Caucasus
    (33.0, 43.0), (29.15, 41.25), (29.05, 41.05), (28.9, 40.9), (27.5, 40.65), (26.7, 40.4), (26.4, 40.15),
    (26.2, 40.0), (26.3, 39.5), (26.25, 38.4), (26.9, 37.5), (27.4, 36.9), (28.2, 36.4), (28.5, 35.5),
]                                                                                   # Black Sea .. Aegean
EUROPE_POLY = Polygon(BOUNDARY + [(28.5, 33.0), (-35.0, 33.0), (-35.0, 86.0)]).buffer(0)

ROUNDS = [  # codes, flag, name, answer, tier, focus lon, lat, R, cluster radius, fact, tags, spoken
    # tags: (text, "eu" | "asia", dx, dy) sits beside that half with a pointer; (text, "geo", lon, lat) floats there
    (("UKR",), "UA", "UKRAINE", "EUROPE", "EASY", 31.3, 48.5, 1800, 15, "the biggest country fully in Europe",
     [("EUROPE", "eu", 0, 175)], "Ukraine?"),
    (("MNG",), "MN", "MONGOLIA", "ASIA", "EASY", 103.0, 46.8, 1200, 20, "it's squeezed between Russia and China",
     [("ASIA", "asia", 0, 165)], "Mongolia?"),
    (("RUS",), "RU", "RUSSIA", "BOTH", "EASY", 78.0, 61.0, 520, 95, "77% of its land is in Asia",
     [("EUROPE", "eu", -120, 150), ("ASIA", "asia", 40, 175)], "Russia?"),
    (("TUR",), "TR", "TURKEY", "BOTH", "MEDIUM", 32.5, 39.8, 1900, 12, "only 3% of it is in Europe",
     [("EUROPE", "eu", -110, -150), ("ASIA", "asia", 40, 170)], "Turkey?"),
    (("ISR",), "IL", "ISRAEL", "ASIA", "MEDIUM", 35.0, 31.5, 5000, 4, "it sings in Eurovision, but it's in Asia",
     [("ASIA", "asia", -210, 30)], "Israel?"),
    (("CYP", "CYN"), "CY", "CYPRUS", "ASIA", "HARD", 33.2, 35.2, 4200, 3, "it's in the EU, but on the map it's Asia",
     [("ASIA", "asia", 0, 135)], "Cyprus?"),
    (("KAZ",), "KZ", "KAZAKHSTAN", "BOTH", "HARD", 66.0, 48.0, 1150, 25, "the part west of the Ural River is Europe",
     [("EUROPE", "eu", -150, -150), ("ASIA", "asia", 60, 175)], "Kazak-stan?"),
    (("ARM",), "AM", "ARMENIA", "ASIA", "INSANE", 45.0, 40.4, 6000, 4, "it's south of the Caucasus, so it's Asia",
     [("EUROPE", "geo", 44.2, 43.3), ("ASIA", "asia", 0, 175)], "Armenia?"),
    (("AZE",), "AZ", "AZERBAIJAN", "BOTH", "IMPOSSIBLE", 47.7, 40.6, 4200, 6,
     "its north, past the Caucasus peaks, is Europe", [("EUROPE", "eu", -170, -150), ("ASIA", "asia", -20, 175)],
     "Azerbaijan?"),
]
N = len(ROUNDS)
FIRST_LINE = "Europe or Asia? Only one percent get all nine! Ukraine?"
ANSWER_SAID = {"EUROPE": "Europe!", "ASIA": "Asia!", "BOTH": "Both!"}


def fit(im, max_w=920):
    return scaled(im, min(1.0, max_w / im.width))


def densify(pts, step=0.4):
    out = []
    for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(a1 - a0, b1 - b0) / step))
        for k in range(n):
            out.append((a0 + (a1 - a0) * k / n, b0 + (b1 - b0) * k / n))
    out.append(pts[-1])
    return np.array(out)


LINE_PTS = G.unit(*densify(BOUNDARY[1:]).T)


def draw_line(im, c, R, center, T, a=1.0):
    """The Europe-Asia line: glowing, red and white, dashes marching south."""
    x, y, dep = eq.project(c, R, center, LINE_PTS)
    runs, cur = [], []
    for i in range(len(x)):
        if dep[i] > 0.01:
            cur.append((float(x[i]), float(y[i])))
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    q = 3
    glow = Image.new("L", (W // q, H // q))
    gd = ImageDraw.Draw(glow)
    for run in runs:
        if len(run) > 1:
            gd.line([(px / q, py / q) for px, py in run], fill=255, width=7)
    g = Image.new("RGBA", glow.size, LINE + (0,))
    g.putalpha(glow.filter(ImageFilter.GaussianBlur(4)).point(lambda v: int(v * 0.9 * a)))
    im.alpha_composite(g.resize((W, H), Image.BILINEAR))
    d = ImageDraw.Draw(im)
    off = (T * 80) % 40
    for run in runs:
        s = 0.0
        for (x0, y0), (x1, y1) in zip(run, run[1:]):
            if ((s - off) % 40) < 26 and -20 < x0 < W + 20 and -20 < y0 < H + 20:
                d.line((x0, y0, x1, y1), fill=LINE + (int(255 * a),), width=9)
                d.line((x0, y0, x1, y1), fill=(255, 255, 255, int(255 * a)), width=3)
            s += math.hypot(x1 - x0, y1 - y0)


class Target(eq.Country):
    """The round's country: its rings (for the flag), and its European and Asian parts."""

    def __init__(self, world, codes, focus, rad, flag):
        f = eq.unit(*focus)
        self.rings, ll = [], []
        for code in codes:
            for i in np.nonzero(world.owner == world.codes.index(code))[0]:
                p = world.P[world.starts[i]:world.starts[i] + world.lens[i]]
                m = p.mean(0)
                if float(m @ f) / np.linalg.norm(m) > math.cos(math.radians(rad)):
                    self.rings.append(p)
                    ll.append(world.ring_lonlat[i])
        self.ci = world.codes.index(codes[0])
        self.cis = [world.codes.index(cd) for cd in codes]
        self.flag = flag
        geom = unary_union([Polygon(r).buffer(0) for r in ll if len(r) >= 4])
        eu, asia = geom.intersection(EUROPE_POLY), geom.difference(EUROPE_POLY)
        self.eu, self.asia = self.parts(eu), self.parts(asia)
        self.anchor = {"eu": self.inside(eu), "asia": self.inside(asia)}

    @staticmethod
    def inside(geom):
        """A point well inside the biggest piece (for the label's pointer)."""
        polys = [p for p in getattr(geom, "geoms", [geom]) if p.geom_type == "Polygon" and p.area > 1e-4]
        if not polys:
            return None
        big = max(polys, key=lambda p: p.area)
        pt = big.centroid if big.contains(big.centroid) else big.representative_point()
        return G.unit(pt.x, pt.y)

    @staticmethod
    def parts(geom):
        out = []
        for p in getattr(geom, "geoms", [geom]):
            if p.geom_type == "Polygon" and p.area > 1e-4:
                a = np.array(p.exterior.coords)
                out.append(G.unit(a[:, 0], a[:, 1]))
        return out


def fill_parts(im, c, R, center, rings, col, alpha, dx=0.0, dy=0.0):
    """A country's half filled in a solid colour, with a white edge and a glow of the same colour."""
    polys = []
    for p in rings:
        x, y, dep = eq.project(c, R, center, p)
        if dep.max() > 0 and len(p) > 2:
            polys.append(list(zip((x + dx).tolist(), (y + dy).tolist())))
    if not polys:
        return
    q = 3
    m = Image.new("L", (W // q, H // q))
    md = ImageDraw.Draw(m)
    for pts in polys:
        md.polygon([(px / q, py / q) for px, py in pts], fill=255)
    g = Image.new("RGBA", m.size, tuple(min(255, v + 60) for v in col) + (0,))
    g.putalpha(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(5)).point(lambda v: int(v * alpha)))
    im.alpha_composite(g.resize((W, H), Image.BILINEAR))
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    for pts in polys:
        d.polygon(pts, fill=col + (int(250 * alpha),))
        d.line(pts + [pts[0]], fill=(255, 255, 255, int(255 * alpha)), width=4)
    im.alpha_composite(lay)


def tag(text):
    col = EU if text == "EUROPE" else AS
    body = join(emoji("🌍" if text == "EUROPE" else "🌏", 44), rtext(text, 42, stroke=4), gap=8)
    card = rounded_card(body.width + 36, body.height + 16, (body.height + 16) // 2, col + (245,),
                        outline=(255, 255, 255, 255), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def button(text, col, e):
    body = join(emoji(e, 54), rtext(text, 50, stroke=5), gap=10)
    w, h = 316, 118
    card = rounded_card(w, h, 30, col + (255,), outline=(255, 255, 255, 255), width=6)
    paste_center(card, fit(body, w - 30), w / 2, h / 2)
    out = Image.new("RGBA", (w + 30, h + 34))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((15, 24, 15 + w, 24 + h), 30, fill=(0, 0, 20, 150))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    out.alpha_composite(card, (15, 10))
    return out


def question_card():
    a = join(rtext("EUROPE", 92, fill=(110, 170, 255), stroke=9), rtext("OR", 60, stroke=6),
             rtext("ASIA?", 92, fill=(255, 176, 60), stroke=9), gap=16)
    b = join(rtext("…or BOTH?", 48, fill=(214, 170, 255), stroke=5), emoji("🤔", 48), gap=10)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 24, 44, (14, 6, 40, 228),
                        outline=(255, 255, 255, 255), width=5)
    paste_center(card, a, card.width / 2, 14 + a.height / 2)
    paste_center(card, b, card.width / 2, 12 + a.height + b.height / 2)
    return card


def name_pill(name, flag):
    f = flag.resize((int(flag.width * 54 / flag.height), 54), Image.LANCZOS)
    fl = Image.new("RGBA", (f.width + 6, f.height + 6), (255, 255, 255, 255))
    fl.alpha_composite(f, (3, 3))
    body = join(fl, rtext(name, 64, stroke=6), gap=16)
    card = rounded_card(body.width + 56, body.height + 22, (body.height + 22) // 2, INK + (238,),
                        outline=(255, 255, 255, 255), width=5)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def fact_card(text):
    fs = 40
    while rfont(fs).getlength(text) > 820 and fs > 26:
        fs -= 1
    body = join(emoji("💡", 46), rtext(text, fs, stroke=0), gap=12)
    card = rounded_card(body.width + 50, body.height + 20, (body.height + 20) // 2, INK + (232,),
                        outline=(255, 255, 255, 255), width=3)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


class Round(mv.Scene):
    def __init__(self, idx, r, ui, tts, prev=None):
        super().__init__()
        codes, fcode, name, ans, tier, lon, lat, R, rad, fact, tags, said = r
        self.idx, self.ui, self.prev, self.ans = idx, ui, prev, ans
        self.first, self.last = idx == 0, idx == N - 1
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.focus, self.R = (lon, lat), float(R)
        self.fly = 2.0 if self.first else 1.5 * B
        cb0 = 9 if self.first else 6
        self.count_beats = [cb0, cb0 + 1, cb0 + 2]
        self.reveal = (cb0 + 3) * B
        self.dur = self.reveal + 4 * B + (B if self.last else 0)
        self.flag = Image.open(os.path.join(FLAG_DIR, fcode + ".png")).convert("RGBA")
        self.target = Target(ui["world"], codes, self.focus, rad, self.flag)
        self.cols = mm.flag_colours(self.flag)
        self.pill = name_pill(name, self.flag)
        self.fact = fact_card(fact)
        self.tags = [(tag(t), kind, u, v) for t, kind, u, v in tags]
        self.col, e = TIERS[tier]
        self.count = rtext(f"{idx + 1}/{N}", 46, fill=GOLD if self.danger else (255, 255, 255), stroke=5)
        self.tagc = rounded_card(int(rfont(30).getlength(tier)) + 44, 48, 24, self.col + (255,), outline=INK + (255,),
                                 width=3)
        ImageDraw.Draw(self.tagc).text((self.tagc.width / 2, 25), tier, font=rfont(30), fill=INK, anchor="mm")
        self.banner = fit(join(rtext("ONLY 1% KNOW THIS", 80, fill=self.col, stroke=9), emoji("💀", 84)), 1000) \
            if self.danger else None
        self.opener = fit(join(rtext(f"ONLY 1% GET {N}/{N}", 82, fill=PINK, stroke=9), emoji("💀", 84)), 960) \
            if self.first else None
        self.cta = None
        if idx == 3:
            self.cta = rounded_card(820, 150, 75, INK + (238,), outline=PINK + (255,), width=6)
            paste_center(self.cta, join(rtext("GOT 3/3 SO FAR? LIKE THIS VIDEO!", 44, stroke=5), emoji("👍", 56),
                                        gap=10), 410, 75)
        self.nums = {k: rtext(str(k), 128, fill=PINK if k == 1 else (255, 255, 255), stroke=12) for k in (1, 2, 3)}
        rr = random.Random(idx * 37)
        cc = [EU, AS, (255, 255, 255)] + ([BOTH] if ans == "BOTH" else [])
        self.conf = [(rr.uniform(-1, 1) * 700, rr.uniform(-1300, -450), rr.randint(12, 24), rr.choice(cc),
                      rr.uniform(0, 3)) for _ in range(46)]
        # sounds
        self.sounds += [(0.0, mv.sfx_whoosh(self.fly), 0.75), (self.fly - 0.05, mq.sfx_boom(), 0.45),
                        (self.fly + 0.05, mv.sfx_pop(), 0.6)]
        if self.first:
            self.sounds += [(0.0, mq.sfx_boom(), 1.0), (0.0, mv.sfx_pop(), 0.8)]
        for b in range(math.ceil(self.fly / B) + 1, cb0):
            self.sounds.append((b * B, mv.sfx_click(), 0.3))
        for j, b in enumerate(self.count_beats):
            self.sounds += [(b * B, mq.sfx_tock(high=j == 2), 0.95), (b * B, mv.sfx_click(), 0.4)]
            if self.danger:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds += [(0.02, mq.sfx_glitch(), 0.7), (0.05, mq.sfx_levelup(), 0.45)]
        self.sounds.append((self.reveal - 0.9 * B, mv.sfx_riser(0.9 * B), 0.5))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.95), (rv0, mv.sfx_ding(), 0.8), (rv0 + 0.02, mq.sfx_pling(), 0.55),
                        (rv0 + 0.15, mv.sfx_whoosh(0.4), 0.5),
                        (rv0 + 0.45, mv.sfx_pop(), 0.7), (rv0 + 0.9, mv.sfx_pop(), 0.6)]
        if ans == "BOTH":
            self.sounds += [(rv0 + 0.4, mq.sfx_glitch(), 0.5), (rv0 + 0.42, mq.sfx_boom(), 0.6)]
        if tts:
            if self.first:
                self.voices.append((0.05, tts.say(FIRST_LINE, speed=1.22)))
            else:
                self.voices.append((0.1, tts.say(said, speed=1.15)))
            self.voices.append((rv0 + 0.05, tts.say(ANSWER_SAID[ans], speed=1.12)))

    # the camera ------------------------------------------------------------
    def start_view(self):
        if self.prev is None:
            lon, lat, R = START_VIEW
            return eq.unit(lon, lat), R
        return self.prev.view(self.prev.dur)

    def view(self, t):
        c0, R0 = self.start_view()
        c1 = eq.unit(*self.focus)
        k = ease_in_out(clamp(t / self.fly))
        c = G.slerp(c0, c1, k)
        ang = math.degrees(math.acos(max(-1.0, min(1.0, float(c0 @ c1)))))
        Rm = max(430.0, min(R0, self.R) / (1 + ang / 12))
        R = math.exp((1 - k) ** 2 * math.log(R0) + 2 * k * (1 - k) * math.log(Rm) + k * k * math.log(self.R))
        R *= 1 + 0.035 * clamp((t - self.fly) / 3.0)
        rv = t - self.reveal
        if rv > 0:
            R *= 1 + 0.05 * math.sin(math.pi * clamp(rv / 0.3)) - 0.06 * ease_in_out(clamp((rv - 0.3) / 1.2))
        return c, R

    # -------------------------------------------------------------------------
    def render(self, t):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        c, R = self.view(t)
        im = ui["globe"].render(c, R, GC)
        ui["cmap"].draw(im, c, R, GC, None, 0.6, 0.0)
        kin = clamp((t - self.fly + 0.15) / 0.3)
        tgt = self.target
        if kin > 0:                                           # the country, with its flag, rising off the map
            lift = 12 * ease_out_back(kin)
            fa = 1.0 if rv <= 0 else 1 - clamp((rv - 0.25) / 0.25)
            if fa > 0.01:
                tgt.paint(im, c, R, GC, lift=lift, alpha=kin * fa, glow=0.8 * (0.5 + 0.5 * beat_pulse(T)))
        if rv > 0:                                            # the line, then the country turns blue / orange
            im.alpha_composite(Image.new("RGBA", (W, H), (6, 4, 26, int(105 * clamp(rv / 0.3)))))
            draw_line(im, c, R, GC, T, clamp(rv / 0.25))
            ks = clamp((rv - 0.25) / 0.25)
            if ks > 0:
                sep = 16 * ease_out_back(clamp((rv - 0.4) / 0.35), 2.0) if self.ans == "BOTH" else 0.0
                eu_dir, as_dir = self.split_dirs(c, R)
                off = {"eu": (eu_dir[0] * sep, eu_dir[1] * sep - 12), "asia": (as_dir[0] * sep, as_dir[1] * sep - 12)}
                fill_parts(im, c, R, GC, tgt.eu, EU, ks, *off["eu"])
                fill_parts(im, c, R, GC, tgt.asia, AS, ks, *off["asia"])
                self.draw_tags(im, c, R, rv, off)
        im.alpha_composite(ui["shade"])
        blur = 0.45 * math.sin(math.pi * clamp(t / self.fly)) if t < self.fly else 0.0
        if blur > 0.01:
            im = mm.zoom_blur(im, blur)
        if self.danger and rv <= 0 and t > 0.3:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if t < 0.4 and not self.first:
            im.alpha_composite(cq.speed_lines(1 - t / 0.4, self.idx + 5, GC))
        d = ImageDraw.Draw(im)
        # header
        paste_center(im, self.count, 92, 222)
        x0, x1, y, bh = 160, 1000, 222, 22
        frac = 1.0 if t < self.fly else max(0.0, 1 - (t - self.fly) / (self.reveal - self.fly))
        d.rounded_rectangle((x0 - 5, y - bh / 2 - 5, x1 + 5, y + bh / 2 + 5), 16, fill=INK + (235,))
        colr = (255, 255, 255) if frac > 0.6 else CYAN if frac > 0.3 else PINK
        if frac > 0.01:
            d.rounded_rectangle((x0, y - bh / 2, x0 + (x1 - x0) * frac, y + bh / 2), 11, fill=colr + (255,))
        paste_center(im, self.tagc, x0 + self.tagc.width / 2, 272)
        paste_center(im, scaled(ui["card"], 1 + 0.015 * beat_pulse(T)), W / 2, CARD_Y)
        kp = ease_out_back(clamp((t - self.fly + 0.1) / 0.3), 2.0)
        if kp > 0.01:
            paste_center(im, scaled(self.pill, kp * (1 + 0.02 * beat_pulse(T))), W / 2, PILL_Y)
        if self.banner is not None and 0.05 < t < 1.5:
            sc = 1 + 0.9 * (1 - ease_out_cubic(clamp(t / 0.16)))
            a = clamp(t / 0.06) * (1 - clamp((t - 1.2) / 0.25))
            paste_center(im, scaled(self.banner, sc).rotate(-4, Image.BICUBIC, expand=True), W / 2, NUM_Y, a)
        for j, b in enumerate(self.count_beats):
            tb = t - b * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y, a * 0.9)
        # the three buttons
        for k, (key, img) in enumerate(ui["buttons"]):
            x = 190 + 350 * k
            kb = ease_out_back(clamp((t - 0.2 - 0.06 * k) / 0.3), 2.0) if self.first else 1.0
            s = kb * (1 + 0.03 * beat_pulse(T))
            a = 1.0
            if rv > 0:
                if key == self.ans:
                    s = 1.12 + 0.05 * beat_pulse(T) + 0.25 * (1 - ease_out_cubic(clamp(rv / 0.25)))
                else:
                    s, a = 0.9, 1 - 0.65 * clamp(rv / 0.2)
            if s > 0.01:
                paste_center(im, scaled(img, s), x, BTN_Y, a)
            if rv > 0 and key == self.ans:
                kc = ease_out_back(clamp((rv - 0.1) / 0.25), 2.4)
                paste_center(im, scaled(ui["check"], max(0.01, kc)), x + 130, BTN_Y - 52)
        if rv > 0.9:
            kf = ease_out_back(clamp((rv - 0.9) / 0.3), 2.0)
            paste_center(im, scaled(self.fact, kf), W / 2, FACT_Y)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.35 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if self.cta is not None and 0.3 < t < self.reveal:
            k = ease_out_back(clamp((t - 0.3) / 0.3), 2.0) * (1 - clamp((t - self.reveal + 0.25) / 0.25))
            if k > 0.01:
                paste_center(im, scaled(self.cta, 0.95 * k).rotate(-2, Image.BICUBIC, expand=True), W / 2, HOOK_Y)
        if rv > 0:
            if rv < 1.2:
                cx_, cy_ = GC
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = cx_ + vx * rv, cy_ + vy * rv + 2400 * rv * rv
                    if py < H:
                        w2 = sz * abs(math.cos(spin + rv * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=tuple(cc) + (255,),
                                    outline=INK + (255,))
            fl = 1 - clamp(rv / 0.12)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(170 * fl))))
            if rv < 0.3:
                im = shake(im, 24 * (1 - rv / 0.3), t)
            if rv < 0.16:
                im = rgb_split(im, 14 * (1 - rv / 0.16))
            if self.ans == "BOTH" and 0.4 < rv < 0.6:
                im = shake(im, 16 * (1 - (rv - 0.4) / 0.2), t + 2)
        else:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.14:
                    im = shake(im, (13 if self.danger else 8) * (1 - tb / 0.14), t)
                    im = rgb_split(im, 9 * (1 - tb / 0.14))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 30, 60, int(80 * (1 - tb / 0.2)))))
        if self.danger and t < 0.3:
            im = glitch(im, 1 - t / 0.3, int(t * 30) + self.idx * 7)
        if self.first and t < 0.2:                           # frame one: it slams in
            im.alpha_composite(Image.new("RGBA", (W, H), (180, 140, 255, int(100 * (1 - t / 0.2)))))
            im = rgb_split(shake(im, 26 * (1 - t / 0.2), t), 14 * (1 - t / 0.2))
        return im

    def draw_tags(self, im, c, R, rv, off):
        """EUROPE / ASIA labels: beside each half, with a pointer to it (or floating over the map)."""
        kt = ease_out_back(clamp((rv - 0.45) / 0.25), 2.2)
        if kt <= 0.01:
            return
        d = ImageDraw.Draw(im)
        for img, kind, u, v in self.tags:
            if kind == "geo":
                x, y, dep = eq.project(c, R, GC, eq.unit(u, v)[None, :])
                if dep[0] > 0:
                    paste_center(im, scaled(img, kt), float(x[0]), float(y[0]))
                continue
            a = self.target.anchor[kind]
            if a is None:
                continue
            x, y, dep = eq.project(c, R, GC, a[None, :])
            if dep[0] <= 0:
                continue
            ax, ay = float(x[0]) + off[kind][0], float(y[0]) + off[kind][1]
            tx = min(max(ax + u, img.width / 2 + 16), W - img.width / 2 - 16)
            ty = min(max(ay + v, 690), 1370)
            col = EU if kind == "eu" else AS
            kl = clamp((rv - 0.45) / 0.2)
            ex, ey = ax + (tx - ax) * kl, ay + (ty - ay) * kl
            d.line((ax, ay, ex, ey), fill=INK + (255,), width=10)
            d.line((ax, ay, ex, ey), fill=(255, 255, 255, 255), width=5)
            d.ellipse((ax - 11, ay - 11, ax + 11, ay + 11), fill=(255, 255, 255, 255), outline=INK + (255,), width=3)
            d.ellipse((ax - 6, ay - 6, ax + 6, ay + 6), fill=col + (255,))
            paste_center(im, scaled(img, kt), tx, ty)

    def split_dirs(self, c, R):
        """Unit screen directions from the line towards Europe and towards Asia (to pull the halves apart)."""
        ex, ey = self.centroid(c, R, self.target.eu)
        ax, ay = self.centroid(c, R, self.target.asia)
        if ex is None or ax is None:
            return (0.0, 0.0), (0.0, 0.0)
        dx, dy = ex - ax, ey - ay
        n = math.hypot(dx, dy) or 1.0
        return (dx / n, dy / n), (-dx / n, -dy / n)

    @staticmethod
    def centroid(c, R, rings):
        xs, ys, ws = 0.0, 0.0, 0.0
        for p in rings:
            x, y, dep = eq.project(c, R, GC, p)
            if dep.max() > 0:
                w = len(p)
                xs += float(x.mean()) * w
                ys += float(y.mean()) * w
                ws += w
        return (xs / ws, ys / ws) if ws else (None, None)


def build(voice="am_adam", voice_pack=None):
    if voice_pack:
        tts = cq.Voices(voice_pack.split(","))
    else:
        tts = mv.TTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    check = mv.circle(84, (40, 200, 90, 255))
    ImageDraw.Draw(check).line([(22, 44), (37, 59), (63, 28)], fill=(255, 255, 255, 255), width=10, joint="curve")
    ui = {"world": world, "globe": G.GlobeRenderer(W, H, world), "cmap": mcq.ColourMap(world),
          "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "card": question_card(), "check": check,
          "buttons": [("EUROPE", button("EUROPE", EU, "🌍")), ("BOTH", button("BOTH", BOTH, "⚖️")),
                      ("ASIA", button("ASIA", AS, "🌏"))]}
    scenes, prev = [], None
    for i, r in enumerate(ROUNDS):
        rd = Round(i, r, ui, tts, prev)
        scenes.append(rd)
        prev = rd
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    c, R = eq.unit(48.0, 46.0), 900.0
    gc = (540, 1060)
    im = ui["globe"].render(c, R, gc)
    ui["cmap"].draw(im, c, R, gc, None, 0.6, 0.0)
    for k in (2, 3, 6):                                       # Russia, Turkey, Kazakhstan split in two
        tgt = scenes[k].target
        fill_parts(im, c, R, gc, tgt.eu, EU, 1.0, -8, -10)
        fill_parts(im, c, R, gc, tgt.asia, AS, 1.0, 8, -10)
    draw_line(im, c, R, gc, 0.0)
    im.alpha_composite(ui["shade"])
    paste_center(im, fit(join(rtext("EUROPE", 130, fill=(110, 170, 255), stroke=12), rtext("OR", 80, stroke=8),
                              rtext("ASIA?", 130, fill=(255, 176, 60), stroke=12), gap=18), 1010)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 300)
    paste_center(im, fit(join(rtext("…or BOTH?", 84, fill=(214, 170, 255), stroke=8), emoji("🤔", 84), gap=10), 900),
                 W / 2, 450)
    paste_center(im, fit(join(rtext(f"ONLY 1% GET {N}/{N}", 104, fill=PINK, stroke=11), emoji("💀", 100)), 1010),
                 W / 2, 1700)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_europe_asia_quiz.mp4"))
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
        make_cover(scenes, ui, os.path.join(HERE, "europe_asia_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"ea_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_europe_asia")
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
