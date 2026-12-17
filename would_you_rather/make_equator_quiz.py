#!/usr/bin/env python3
""""THE EQUATOR CROSSES 13 COUNTRIES: CAN YOU NAME THEM ALL?" Short (1080x1920), spinning globe, no intro and
no ending.

A glowing, dashed equator line wraps around a colourful spinning globe. The camera travels east along it
from Ecuador all the way round to Kiribati, stopping at each of the 13 countries it crosses (on land or,
for the Maldives and Kiribati, through their waters). At each stop the country turns into a dark gap with a
glowing border and a bouncing arrow (a ring for tiny islands), letter tiles show its length and a 3-2-1
runs; on the drop it rises off the map filled with its flag, the tiles flip to its name, a small flag flies
into the row of 13 slots along the bottom, and it stays flag-coloured on the globe as the journey goes on.
Frame one is already the first stop (the globe spinning towards Ecuador); after Kiribati the camera pulls
back and spins round to show all the flags along the line. São Tomé and Kiribati are red-alert rounds.
About 45 seconds.

The Natural Earth 1:50m map lacks the atolls on the equator (southern Maldives, Kiribati's Abemama,
Aranuka and Kuria, São Tomé's Rolas islet), so small islets are added at their real positions.
Borders: Natural Earth (public domain). Flags: public domain (Wikimedia Commons).

    python3 make_equator_quiz.py
    python3 make_equator_quiz.py --stills 0,5,9
    python3 make_equator_quiz.py --cover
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

import globe as G  # noqa: E402
import make_club_quiz as cq  # noqa: E402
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
CARD_Y = 440
NUM_Y = 625
NOTE_Y = 1338
mm.TILE_Y = 1445
STRIP_Y = 1578
HOOK_Y = 1742
LINE = (255, 206, 60)
FLAG_DIR = os.path.join(HERE, "flags")
TIERS = mc.TIERS
EXTRA = 3                                # extra beats (about 1.4 s) to think before the 3-2-1
START_VIEW = (160.0, 18.0, 430.0)        # frame one: the whole globe, about to spin towards Ecuador
END_VIEW = (380.0, 6.0, 470.0)           # the pull-back after the last stop: Africa, all the flags on the line

STOPS = [  # map code, flag, tiles, spoken, tier, focus lon, lat, globe radius, cluster radius (deg), note
    ("ECU", "EC", "ECUADOR", "Ecuador!", "EASY", -78.4, -1.4, 3400, 6, "its name means \"equator\" in Spanish"),
    ("COL", "CO", "COLOMBIA", "Colombia!", "EASY", -73.0, 3.5, 1500, 12, None),
    ("BRA", "BR", "BRAZIL", "Brazil!", "EASY", -53.0, -10.0, 640, 40,
     "the only country on the Equator AND a Tropic"),
    ("STP", "ST", "SÃO TOMÉ", "Sow Toe-may and Prin-see-pay!", "IMPOSSIBLE", 6.95, 0.85, 9000, 2.5,
     "the line crosses its tiny islet, Rolas"),
    ("GAB", "GA", "GABON", "Gabon!", "HARD", 11.6, -0.6, 3600, 6, None),
    ("COG", "CG", "CONGO", "The Republic of the Congo!", "HARD", 15.2, -0.8, 2600, 8, None),
    ("COD", "CD", "DR CONGO", "D R Congo!", "MEDIUM", 23.5, -4.0, 1150, 15, None),
    ("UGA", "UG", "UGANDA", "Uganda!", "MEDIUM", 32.3, 1.4, 3600, 5, None),
    ("KEN", "KE", "KENYA", "Kenya!", "EASY", 37.9, 0.4, 2500, 8, None),
    ("SOM", "SO", "SOMALIA", "Somalia!", "MEDIUM", 46.2, 5.0, 1700, 12, None),
    ("MDV", "MV", "MALDIVES", "The Maldives!", "HARD", 73.3, 1.8, 5600, 5,
     "it crosses its sea, between the atolls"),
    ("IDN", "ID", "INDONESIA", "Indonesia!", "EASY", 118.0, -2.5, 680, 30, None),
    ("KIR", "KI", "KIRIBATI", "Kiribass!", "IMPOSSIBLE", 173.9, 0.6, 8000, 2.4,
     "it crosses its sea, between the islands"),
]
N = len(STOPS)
FIRST_LINE = "The equator crosses thirteen countries! Can you name them all?"


def fit(im, max_w=920):
    return scaled(im, min(1.0, max_w / im.width))


def unit(lon, lat):
    return G.unit(lon, lat)


# ----------------------------------------------------------------------------
# map data: the atolls on the equator that the 1:50m map leaves out
# ----------------------------------------------------------------------------
def add_islets(world):
    r = random.Random(7)

    def blob(lon, lat, rad, n=9):
        a = np.linspace(0, 2 * math.pi, n, endpoint=False)
        k = np.array([r.uniform(0.75, 1.2) for _ in range(n)])
        return np.stack([lon + rad * k * np.cos(a), lat + rad * 0.8 * k * np.sin(a)], 1)

    def atoll(lon, lat, rad, n, size):
        out = []
        for j in range(n):
            a = 2 * math.pi * j / n + r.uniform(-0.2, 0.2)
            out.append(blob(lon + rad * math.cos(a), lat + rad * 0.85 * math.sin(a), size))
        return out

    new = {"MDV": (atoll(73.22, 0.55, 0.32, 9, 0.035) + [blob(73.43, -0.30, 0.04)] + atoll(73.16, -0.64, 0.09, 5, 0.025)
                   + atoll(73.55, 1.93, 0.17, 6, 0.03) + atoll(73.20, 2.38, 0.20, 6, 0.03)
                   + atoll(73.55, 2.95, 0.16, 5, 0.03) + atoll(72.95, 2.85, 0.12, 4, 0.03)
                   + atoll(72.92, 3.25, 0.12, 4, 0.03) + atoll(73.50, 3.45, 0.15, 4, 0.03)),
           "STP": [blob(6.53, 0.0, 0.015)],
           "KIR": atoll(173.85, 0.38, 0.08, 3, 0.03) + [blob(173.62, 0.17, 0.04), blob(173.41, 0.23, 0.03)]}
    owner, lens, pts = list(world.owner), list(world.lens), [world.P]
    for code, rings in new.items():
        ci = world.codes.index(code)
        for ring in rings:
            world.ring_lonlat.append(ring)
            owner.append(ci)
            lens.append(len(ring))
            pts.append(G.unit(ring[:, 0], ring[:, 1]))
    world.owner = np.array(owner)
    world.lens = np.array(lens)
    world.starts = np.concatenate([[0], np.cumsum(world.lens)[:-1]])
    world.P = np.concatenate(pts)
    return world


# ----------------------------------------------------------------------------
# drawing on the globe
# ----------------------------------------------------------------------------
def project(c, R, center, pts):
    """Screen coordinates (hidden points pushed onto the limb, like the globe renderer) and depth."""
    east, up, view = G.frame_axes(c)
    sx, sy, dep = pts @ east, pts @ up, pts @ view
    hidden = dep < 0
    nrm = np.hypot(sx, sy)
    nrm[nrm == 0] = 1
    sx = np.where(hidden, sx / nrm, sx)
    sy = np.where(hidden, sy / nrm, sy)
    return center[0] + R * sx, center[1] - R * sy, dep


class Country:
    """One stop's country: its rings near the equator crossing (for the flag fill, the arrow and the ring)."""

    def __init__(self, world, code, focus, rad, flag):
        self.ci = world.codes.index(code)
        f = unit(*focus)
        self.rings = []
        for i in np.nonzero(world.owner == world.codes.index(code))[0]:
            p = world.P[world.starts[i]:world.starts[i] + world.lens[i]]
            m = p.mean(0)
            if float(m @ f) / np.linalg.norm(m) > math.cos(math.radians(rad)):
                self.rings.append(p)
        self.flag = flag

    def screen(self, c, R, center):
        out = []
        for p in self.rings:
            x, y, dep = project(c, R, center, p)
            if dep.max() > 0:
                out.append(list(zip(x.tolist(), y.tolist())))
        return out

    def bbox(self, c, R, center):
        polys = self.screen(c, R, center)
        if not polys:
            return None
        xs = [x for p in polys for x, _ in p]
        ys = [y for p in polys for _, y in p]
        return min(xs), min(ys), max(xs), max(ys)

    def paint(self, im, c, R, center, lift=0.0, alpha=1.0, glow=0.0):
        """The country filled with its flag (stretched over the cluster's box), with a white edge."""
        polys = self.screen(c, R, center)
        if not polys:
            return
        xs = [x for p in polys for x, _ in p]
        ys = [y for p in polys for _, y in p]
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        if x1 < -50 or x0 > W + 50 or y1 < -50 or y0 > H + 50:
            return
        pad = 14
        bx0, by0 = int(max(-pad, x0) - pad), int(max(-pad, y0 - lift) - pad)
        bx1, by1 = int(min(W + pad, x1) + pad), int(min(H + pad, y1) + pad)
        bw, bh = max(2, bx1 - bx0), max(2, by1 - by0)
        ss = 2
        mask = Image.new("L", (bw * ss, bh * ss))
        md = ImageDraw.Draw(mask)
        base = Image.new("L", (bw * ss, bh * ss))
        bd = ImageDraw.Draw(base)
        for p in polys:
            if len(p) > 2:
                md.polygon([((x - bx0) * ss, (y - lift - by0) * ss) for x, y in p], fill=255)
                if lift > 0:
                    bd.polygon([((x - bx0) * ss, (y - by0) * ss) for x, y in p], fill=255)
        mask = mask.resize((bw, bh), Image.LANCZOS)
        lay = Image.new("RGBA", (bw, bh))
        if lift > 0:                                          # the shadow where it was
            sh = Image.new("RGBA", (bw, bh), (8, 4, 24, 0))
            sh.putalpha(base.resize((bw, bh), Image.LANCZOS).filter(ImageFilter.GaussianBlur(3))
                        .point(lambda v: int(v * 0.6 * alpha)))
            lay.alpha_composite(sh)
        if glow > 0:
            g = Image.new("RGBA", (bw, bh), (255, 240, 180, 0))
            g.putalpha(mask.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6))
                       .point(lambda v: int(v * glow * alpha)))
            lay.alpha_composite(g)
        fw, fh = max(2, int((x1 - x0) * 1.04)), max(2, int((y1 - y0) * 1.04))
        fl = self.flag.resize((min(fw, 4000), min(fh, 4000)), Image.BILINEAR)
        fl_l = Image.new("RGBA", (bw, bh))
        fl_l.paste(fl, (int((x0 + x1) / 2 - fl.width / 2 - bx0), int((y0 + y1) / 2 - lift - fl.height / 2 - by0)))
        fl_l.putalpha(mask.point(lambda v: int(v * alpha)))
        lay.alpha_composite(fl_l)
        edge = mask.filter(ImageFilter.MaxFilter(3))
        e = np.clip(np.asarray(edge).astype(np.int16) - np.asarray(mask).astype(np.int16), 0, 255).astype(np.uint8)
        el = Image.new("RGBA", (bw, bh), (255, 255, 255, 0))
        el.putalpha(Image.fromarray(e).point(lambda v: int(v * alpha)))
        lay.alpha_composite(el)
        im.alpha_composite(lay, (bx0, by0))


def draw_equator(im, c, R, center, T, a=1.0):
    """The equator as a glowing, dashed gold line marching east; returns a point on it near the left edge."""
    east, up, view = G.frame_axes(c)
    lon_c = math.atan2(c[1], c[0])
    half = math.asin(min(1.0, 1.05 * max(W, H) / 2 / R)) + 0.08
    win = min(math.pi, half)
    lons = np.linspace(lon_c - win, lon_c + win, 700)
    P = np.stack([np.cos(lons), np.sin(lons), np.zeros_like(lons)], 1)
    sx, sy, dep = P @ east, P @ up, P @ view
    x, y = center[0] + R * sx, center[1] - R * sy
    vis = dep > 0.01
    runs, cur = [], []
    for i in range(len(lons)):
        if vis[i]:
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
            gd.line([(px / q, py / q) for px, py in run], fill=255, width=6)
    g = Image.new("RGBA", glow.size, LINE + (0,))
    g.putalpha(glow.filter(ImageFilter.GaussianBlur(4)).point(lambda v: int(v * 0.85 * a)))
    im.alpha_composite(g.resize((W, H), Image.BILINEAR))
    d = ImageDraw.Draw(im)
    off = (T * 90) % 44
    for run in runs:
        s = 0.0
        for (x0, y0), (x1, y1) in zip(run, run[1:]):
            ln = math.hypot(x1 - x0, y1 - y0)
            if ((s - off) % 44) < 28 and -20 < x0 < W + 20 and -20 < y0 < H + 20:
                d.line((x0, y0, x1, y1), fill=LINE + (int(255 * a),), width=8)
                d.line((x0, y0, x1, y1), fill=(255, 255, 235, int(255 * a)), width=3)
            s += ln
    best = None
    for run in runs:
        for px, py in run:
            if 60 < px < 260 and 560 < py < 1500 and (best is None or abs(px - 150) < abs(best[0] - 150)):
                best = (px, py)
    return best


def arrow_sprite():
    s = 3
    w, h = 110, 120
    im = Image.new("RGBA", (w * s, h * s))
    d = ImageDraw.Draw(im)
    pts = [(30, 8), (80, 8), (80, 58), (104, 58), (55, 112), (6, 58), (30, 58)]
    d.polygon([(x * s, y * s) for x, y in pts], fill=(10, 4, 28, 255))
    inner = [(36, 14), (74, 14), (74, 64), (92, 64), (55, 104), (18, 64), (36, 64)]
    d.polygon([(x * s, y * s) for x, y in inner], fill=(255, 255, 255, 255))
    im = im.resize((w, h), Image.LANCZOS)
    out = Image.new("RGBA", (w + 60, h + 60))
    g = Image.new("RGBA", out.size, PINK + (0,))
    a = Image.new("L", out.size)
    a.paste(im.getchannel("A"), (30, 30))
    g.putalpha(a.filter(ImageFilter.GaussianBlur(10)).point(lambda v: v * 200 // 255))
    out.alpha_composite(g)
    out.alpha_composite(im, (30, 30))
    return out


def question_card():
    a = rtext(f"THE EQUATOR CROSSES {N} COUNTRIES", 52, stroke=5)
    b = join(rtext("CAN YOU NAME THEM ALL?", 66, fill=GOLD, stroke=7), emoji("🌍", 62), gap=12)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 30, 44, (14, 6, 40, 228),
                        outline=LINE + (255,), width=5)
    paste_center(card, a, card.width / 2, 16 + a.height / 2)
    paste_center(card, b, card.width / 2, 18 + a.height + b.height / 2 - 4)
    return card


def note_card(text):
    fs = 40
    while rfont(fs).getlength(text) > 820 and fs > 26:
        fs -= 1
    body = join(emoji("💡", 46), rtext(text, fs, stroke=0), gap=12)
    card = rounded_card(body.width + 50, body.height + 20, (body.height + 20) // 2, INK + (232,),
                        outline=LINE + (255,), width=3)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


class Strip:
    """The row of 13 flag slots along the bottom, filling up as the countries are found."""

    def __init__(self, flags):
        self.sw, self.sh, self.gap = 70, 48, 6
        self.x0 = W / 2 - (N * self.sw + (N - 1) * self.gap) / 2
        self.slot = rounded_card(self.sw, self.sh, 9, INK + (215,), outline=(110, 90, 150, 255), width=3)
        self.cur = rounded_card(self.sw, self.sh, 9, INK + (215,), outline=LINE + (255,), width=4)
        q = rtext("?", 32, fill=(170, 160, 200), stroke=0)
        paste_center(self.slot, q, self.sw / 2, self.sh / 2)
        paste_center(self.cur, q, self.sw / 2, self.sh / 2)
        self.flags = []
        for fl in flags:
            f = fl.resize((self.sw - 8, self.sh - 8), Image.LANCZOS)
            card = rounded_card(self.sw, self.sh, 9, (255, 255, 255, 255))
            card.alpha_composite(f, (4, 4))
            self.flags.append(card)

    def pos(self, i):
        return self.x0 + i * (self.sw + self.gap) + self.sw / 2, STRIP_Y

    def draw(self, im, found, current, land_k=None, T=0.0):
        for i in range(N):
            x, y = self.pos(i)
            if i in found:
                s = 1.0
                if land_k is not None and land_k[0] == i:
                    s = 1 + 0.6 * (1 - ease_out_cubic(clamp(land_k[1] / 0.25)))
                paste_center(im, scaled(self.flags[i], s), x, y)
            elif i == current:
                paste_center(im, scaled(self.cur, 1 + 0.08 * beat_pulse(T)), x, y)
            else:
                paste_center(im, self.slot, x, y)


# ----------------------------------------------------------------------------
# a stop on the journey
# ----------------------------------------------------------------------------
class Stop(mv.Scene):
    def __init__(self, idx, s, ui, tts, prev=None):
        super().__init__()
        code, fcode, tiles, said, tier, lon, lat, R, rad, note = s
        self.idx, self.ui, self.prev = idx, ui, prev
        self.first, self.last = idx == 0, idx == N - 1
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.focus, self.R = (lon, lat), float(R)
        self.fly = 2.2 if self.first else 1.5 * B
        cb0 = (6 if self.first else 3) + EXTRA
        self.count_beats = [cb0, cb0 + 1, cb0 + 2]
        self.reveal = (cb0 + 3) * B
        self.dur = self.reveal + (2.3 if self.last else B)
        world = ui["world"]
        self.flag = Image.open(os.path.join(FLAG_DIR, fcode + ".png")).convert("RGBA")
        self.country = Country(world, code, self.focus, rad, self.flag)
        self.target = self.country.ci
        self.islands = code in ("STP", "MDV", "KIR")          # tiny islands: a ring while guessing, a flag badge after
        self.badge = ui["strip"].flags[idx].resize((166, 114), Image.LANCZOS) if self.islands else None
        self.cols = mm.flag_colours(self.flag)
        self.tiles = mm.Tiles(tiles, tier in ("HARD", "INSANE", "IMPOSSIBLE") and len(tiles) > 6)
        self.note = note_card(note) if note else None
        self.col, e = TIERS[tier]
        self.count = rtext(f"{idx + 1}/{N}", 46, fill=GOLD if self.danger else (255, 255, 255), stroke=5)
        self.tag = rounded_card(int(rfont(30).getlength(tier)) + 44, 48, 24, self.col + (255,), outline=INK + (255,),
                                width=3)
        ImageDraw.Draw(self.tag).text((self.tag.width / 2, 25), tier, font=rfont(30), fill=INK, anchor="mm")
        self.banner = fit(join(rtext("ONLY 1% KNOW THIS", 80, fill=self.col, stroke=9), emoji("💀", 84)), 1000) \
            if self.danger else None
        self.opener = fit(join(rtext(f"ONLY 1% NAME ALL {N}", 78, fill=PINK, stroke=9), emoji("💀", 80)), 980) \
            if self.first else None
        self.cta = None
        if idx == 3:
            self.cta = rounded_card(820, 150, 75, INK + (238,), outline=PINK + (255,), width=6)
            paste_center(self.cta, join(rtext("GOT 3/3 SO FAR? LIKE THIS VIDEO!", 44, stroke=5), emoji("👍", 56),
                                        gap=10), 410, 75)
        self.nums = {k: rtext(str(k), 128, fill=PINK if k == 1 else (255, 255, 255), stroke=12) for k in (1, 2, 3)}
        self.mini = ui["strip"].flags[idx]
        rr = random.Random(idx * 37)
        self.conf = [(rr.uniform(-1, 1) * 700, rr.uniform(-1300, -450), rr.randint(12, 24), rr.choice(self.cols),
                      rr.uniform(0, 3)) for _ in range(50)]
        # sounds
        self.sounds += [(0.0, mv.sfx_whoosh(self.fly), 0.75), (self.fly - 0.05, mq.sfx_boom(), 0.45),
                        (self.fly + 0.05, mv.sfx_pop(), 0.6)]
        if self.first:
            self.sounds += [(0.0, mq.sfx_boom(), 1.0), (0.0, mv.sfx_pop(), 0.8)]
        for i in range(len(self.tiles.pos)):
            self.sounds.append((self.fly + 0.1 + 0.02 * i, mv.sfx_click(), 0.25))
        for b in range(math.ceil(self.fly / B) + 1, cb0):     # soft ticks while you think
            self.sounds.append((b * B, mv.sfx_click(), 0.3))
        for j, b in enumerate(self.count_beats):
            self.sounds += [(b * B, mq.sfx_tock(high=j == 2), 0.95), (b * B, mv.sfx_click(), 0.4)]
            if self.danger:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds += [(0.02, mq.sfx_glitch(), 0.7), (0.05, mq.sfx_levelup(), 0.45)]
        self.sounds.append((self.reveal - 0.9 * B, mv.sfx_riser(0.9 * B), 0.5))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.95), (rv0, mv.sfx_ding(), 0.9), (rv0 + 0.03, mq.sfx_pling(), 0.55),
                        (rv0 + 0.4, mv.sfx_whoosh(0.3), 0.4), (rv0 + 0.72, mv.sfx_pop(), 0.75)]
        for i in range(len(self.tiles.pos)):
            self.sounds.append((rv0 + 0.06 + 0.035 * i, mv.sfx_click(), 0.4))
        if self.last:
            self.sounds += [(rv0 + 0.55, mv.sfx_whoosh(1.4), 0.9), (rv0 + 1.95, mq.sfx_boom(), 0.8),
                            (rv0 + 1.97, mq.sfx_levelup(), 0.6)]
        if tts:
            if self.first:
                self.voices.append((0.05, tts.say(FIRST_LINE, speed=1.22)))
            self.voices.append((rv0 + 0.05, tts.say(said, speed=1.12)))

    # the camera ------------------------------------------------------------
    def start_view(self):
        if self.prev is None:
            lon, lat, R = START_VIEW
            return unit(lon, lat), R
        return self.prev.view(self.prev.dur)

    def view(self, t):
        rv = t - self.reveal
        if self.last and rv > 0.5:                           # pull back and spin round to Africa
            k = ease_in_out(clamp((rv - 0.5) / 1.45))
            lon0, lat0 = self.focus
            lon1, lat1, R1 = END_VIEW
            c = unit(lon0 + (lon1 - lon0) * k, lat0 + (lat1 - lat0) * k)
            Rb = self.R * 1.04
            R = math.exp(math.log(Rb) + (math.log(R1) - math.log(Rb)) * k)
            return c, R
        c0, R0 = self.start_view()
        k = ease_in_out(clamp(t / self.fly))
        lon0 = math.degrees(math.atan2(c0[1], c0[0]))
        lat0 = math.degrees(math.asin(max(-1.0, min(1.0, float(c0[2])))))
        lon1, lat1 = self.focus
        dl = (lon1 - lon0) % 360
        c = unit(lon0 + dl * k, lat0 + (lat1 - lat0) * k)
        Rm = max(430.0, min(R0, self.R) / (1 + dl / 12))
        R = math.exp((1 - k) ** 2 * math.log(R0) + 2 * k * (1 - k) * math.log(Rm) + k * k * math.log(self.R))
        R *= 1 + 0.04 * clamp((t - self.fly) / 3.0)
        if rv > 0:
            R *= 1 + 0.05 * math.sin(math.pi * clamp(rv / 0.3))
        return c, R

    def blur(self, t):
        k = clamp(t / self.fly)
        b = 0.45 * math.sin(math.pi * k) if k < 1 else 0.0
        rv = t - self.reveal
        if self.last and 0.5 < rv < 1.95:
            b = max(b, 0.4 * math.sin(math.pi * (rv - 0.5) / 1.45))
        return b

    # -------------------------------------------------------------------------
    def render(self, t):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        c, R = self.view(t)
        im = ui["globe"].render(c, R, GC)
        gap = ease_out_cubic(clamp((t - self.fly + 0.2) / 0.3)) if rv <= 0 else 0.0
        pulse = beat_pulse(T)
        for b in self.count_beats:
            tb = t - b * B
            if 0 <= tb < 0.2:
                pulse = max(pulse, 1.5 * (1 - tb / 0.2))
        ui["cmap"].draw(im, c, R, GC, self.target if gap > 0.01 else None, 0.85 if rv > 0 or gap <= 0 else 0.72,
                        gap, pulse)
        for j in range(self.idx):                            # the countries already found keep their flags
            ui["stops"][j].country.paint(im, c, R, GC)
        if rv > 0:                                           # this one rises up, filled with its flag
            lift = 12 * ease_out_back(clamp(rv / 0.3))
            alpha = clamp(rv / 0.12)
            self.country.paint(im, c, R, GC, lift=lift, alpha=alpha, glow=0.9 * (1 - clamp((rv - 0.4) / 0.6)))
        label_at = draw_equator(im, c, R, GC, T, 1.0)
        blur = self.blur(t)
        if blur > 0.01:
            im = mm.zoom_blur(im, blur)
        im.alpha_composite(ui["shade"])
        if label_at is not None and clamp(t / 0.4) > 0:
            paste_center(im, ui["eqtag"], label_at[0] + 20, label_at[1] - 42)
        if self.danger and rv <= 0 and t > 0.3:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if t < 0.4 and not self.first:
            im.alpha_composite(cq.speed_lines(1 - t / 0.4, self.idx + 5, GC))
        # where it is: a bouncing arrow, and a ring around tiny islands (the ring stays, gold, after the answer)
        bb = self.country.bbox(c, R, GC)
        if bb is not None and (gap > 0.01 or (self.islands and rv > 0)):
            x0, y0, x1, y1 = bb
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            d = ImageDraw.Draw(im, "RGBA")
            top = y0
            if self.islands or max(x1 - x0, y1 - y0) < 90:
                rr = min(260.0, max(70.0, 0.5 * math.hypot(x1 - x0, y1 - y0) + 28)) + 8 * pulse
                a = gap if rv <= 0 else 1.0
                col = CYAN if rv <= 0 else LINE
                d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=col + (int(235 * a),), width=7)
                d.ellipse((cx - rr - 11, cy - rr - 11, cx + rr + 11, cy + rr + 11), outline=(255, 255, 255, int(110 * a)),
                          width=3)
                top = cy - rr
                if rv > 0 and self.badge is not None:          # the flag pops up above the islands
                    kb = ease_out_back(clamp((rv - 0.05) / 0.3), 2.2)
                    by = max(700, top - 70) + 6 * math.sin(T * 3)
                    card = rounded_card(186, 134, 14, (255, 255, 255, 255))
                    card.alpha_composite(self.badge, (10, 10))
                    paste_center(im, scaled(card, max(0.01, kb)).rotate(4 * math.sin(T * 2), Image.BICUBIC, expand=True),
                                 cx, by)
            if rv <= 0:
                bounce = 22 * abs(math.sin(math.pi * T / B))
                paste_center(im, scaled(ui["arrow"], gap), cx, max(705, top - 70 - bounce))
        d = ImageDraw.Draw(im)
        # header
        paste_center(im, self.count, 92 + (12 if self.idx >= 9 else 0), 222)
        x0, x1, y, bh = 175, 1000, 222, 22
        frac = 1.0 if t < self.fly else max(0.0, 1 - (t - self.fly) / (self.reveal - self.fly))
        d.rounded_rectangle((x0 - 5, y - bh / 2 - 5, x1 + 5, y + bh / 2 + 5), 16, fill=INK + (235,))
        colr = (255, 255, 255) if frac > 0.6 else CYAN if frac > 0.3 else PINK
        if frac > 0.01:
            d.rounded_rectangle((x0, y - bh / 2, x0 + (x1 - x0) * frac, y + bh / 2), 11, fill=colr + (255,))
        paste_center(im, self.tag, x0 + self.tag.width / 2, 285)
        paste_center(im, scaled(ui["card"], 1 + 0.015 * beat_pulse(T)), W / 2, CARD_Y)
        # the last stop's name and note stay up for a moment while the camera moves on
        if self.prev is not None and t < 0.75:
            lay = Image.new("RGBA", (W, H))
            self.prev.tiles.draw(lay, 9.0, 9.0)
            if self.prev.note is not None:
                paste_center(lay, self.prev.note, W / 2, NOTE_Y)
            a = 1 - clamp((t - 0.45) / 0.3)
            lay.putalpha(lay.getchannel("A").point(lambda v, a=a: int(v * a)))
            im.alpha_composite(lay)
        if t >= 0.75 or self.prev is None:
            self.tiles.draw(im, t - (0.75 if self.prev is not None else 0.3), rv)
        if self.note is not None and rv > 0.3:
            kn = ease_out_back(clamp((rv - 0.3) / 0.25), 2.0)
            paste_center(im, scaled(self.note, kn), W / 2, NOTE_Y)
        if self.banner is not None and t < 1.5:
            tb = t
            sc = 1 + 0.9 * (1 - ease_out_cubic(clamp(tb / 0.16)))
            a = clamp(tb / 0.06) * (1 - clamp((tb - 1.2) / 0.25))
            paste_center(im, scaled(self.banner, sc).rotate(-4, Image.BICUBIC, expand=True), W / 2, NUM_Y, a)
        for j, b in enumerate(self.count_beats):
            tb = t - b * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y, a * 0.9)
        # the flag strip, and this stop's flag flying into it
        found = list(range(self.idx)) + ([self.idx] if rv > 0.72 else [])
        ui["strip"].draw(im, found, self.idx if rv <= 0.72 else None, (self.idx, rv - 0.72) if rv > 0.72 else None, T)
        if 0.3 < rv < 0.72:
            k = ease_in_out(clamp((rv - 0.3) / 0.42))
            bb = self.country.bbox(c, R, GC)
            sx_, sy_ = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2) if bb else GC
            tx, ty = ui["strip"].pos(self.idx)
            x = sx_ + (tx - sx_) * k
            y = sy_ + (ty - sy_) * k - 140 * math.sin(math.pi * k)
            paste_center(im, scaled(self.mini, 2.2 - 1.2 * k).rotate(14 * (1 - k), Image.BICUBIC, expand=True), x, y)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.35 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if self.cta is not None and 0.3 < t < self.reveal:
            k = ease_out_back(clamp((t - 0.3) / 0.3), 2.0) * (1 - clamp((t - self.reveal + 0.25) / 0.25))
            if k > 0.01:
                paste_center(im, scaled(self.cta, 0.95 * k).rotate(-2, Image.BICUBIC, expand=True), W / 2, HOOK_Y)
        if rv > 0:                                           # confetti in the flag's colours
            bb = self.country.bbox(c, R, GC)
            cx_, cy_ = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2) if bb else GC
            if rv < 1.2:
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
            if self.last and 1.95 < rv < 2.2:
                im = shake(im, 18 * (1 - (rv - 1.95) / 0.25), t + 4)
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
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 220, 120, int(100 * (1 - t / 0.2)))))
            im = rgb_split(shake(im, 26 * (1 - t / 0.2), t), 14 * (1 - t / 0.2))
        return im


def build(voice="am_adam", voice_pack=None):
    if voice_pack:
        tts = cq.Voices(voice_pack.split(","))
    else:
        tts = mv.TTS(voice, "en-us") if voice != "none" else None
    world = add_islets(G.World())
    flags = [Image.open(os.path.join(FLAG_DIR, s[1] + ".png")).convert("RGBA") for s in STOPS]
    eq = rounded_card(196, 50, 25, INK + (225,), outline=LINE + (255,), width=3)
    paste_center(eq, rtext("0° EQUATOR", 30, fill=LINE, stroke=0), 98, 25)
    ui = {"world": world, "globe": G.GlobeRenderer(W, H, world), "cmap": mcq.ColourMap(world),
          "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "card": question_card(), "arrow": arrow_sprite(), "strip": Strip(flags), "eqtag": eq, "stops": []}
    prev = None
    for i, s in enumerate(STOPS):
        st = Stop(i, s, ui, tts, prev)
        ui["stops"].append(st)
        prev = st
    scenes = ui["stops"]
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    c, R = unit(10.0, 4.0), 520.0
    gc = (540, 1080)
    im = ui["globe"].render(c, R, gc)
    ui["cmap"].draw(im, c, R, gc, None, 0.85, 0.0)
    for j in range(N):
        ui["stops"][j].country.paint(im, c, R, gc)
    draw_equator(im, c, R, gc, 0.0)
    im.alpha_composite(ui["shade"])
    paste_center(im, rtext("?", 230, fill=(255, 255, 255), stroke=16), 830, 860)
    paste_center(im, fit(rtext("THE EQUATOR CROSSES", 96, stroke=10), 1000).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 250)
    paste_center(im, fit(join(rtext(f"{N} COUNTRIES", 130, fill=LINE, stroke=12), emoji("🌍", 120), gap=14), 1000)
                 .rotate(2, Image.BICUBIC, expand=True), W / 2, 410)
    paste_center(im, fit(join(rtext("NAME THEM ALL?", 104, fill=PINK, stroke=11), emoji("💀", 100)), 1010), W / 2,
                 1700)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_equator_quiz.mp4"))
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
        make_cover(scenes, ui, os.path.join(HERE, "equator_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"eq_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_equator")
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
