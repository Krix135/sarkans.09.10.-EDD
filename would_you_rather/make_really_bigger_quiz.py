#!/usr/bin/env python3
""""WHICH IS REALLY BIGGER?" Short (1080x1920): 7 country duels, map size v real size. No intro, no ending.

Each round shows two countries side by side the way a normal world map draws them (Mercator, one scale for
both), so the one nearer the pole looks huge. On the drop both shapes morph to their REAL size (equal-area,
one scale for both), the areas count up, the bigger one fills with its flag, the other greys out, the right
button flies to the middle and the other falls. The traps: Australia beats Greenland, Egypt beats Sweden,
Indonesia beats Mongolia, Costa Rica beats Denmark, Panama beats Ireland and Cuba beats Iceland. Round 5
flips it: Canada really is bigger than Brazil, just not 5 times bigger.
Part 2 of make_true_size_quiz.py ("Which is BIGGER? Your map is lying to you"), with none of its duels.
Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3; a colourful globe spins
behind it all.

Areas: total area (CIA World Factbook), rounded on screen. The script stops if a duel is closer than 5%, if
the Natural Earth shapes disagree about the answer, or if the map does not make the loser look bigger
(the other way round in the twist round).
Map: Natural Earth 1:50m. Flags: public domain. Engine from make_population_quiz.py.

    python3 make_really_bigger_quiz.py
    python3 make_really_bigger_quiz.py --stills 1,4.5,9
    python3 make_really_bigger_quiz.py --check
    python3 make_really_bigger_quiz.py --cover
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
from PIL import Image, ImageDraw  # noqa: E402
from shapely.geometry import Polygon, shape  # noqa: E402

import globe as G  # noqa: E402
import make_border_quiz as bq  # noqa: E402
import make_capital_quiz as cap  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_country_quiz as mcq  # noqa: E402
import make_mixup_quiz as mx  # noqa: E402
import make_owner_quiz as ow  # noqa: E402
import make_real_capital_quiz as rc  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
B = mx.B
GC = mx.GC
CARD_Y, NUM_Y, FACT_Y, HOOK_Y, CTA_Y = mx.CARD_Y, mx.NUM_Y, mx.FACT_Y, mx.HOOK_Y, mx.CTA_Y
BTN_X, BTN_Y = mx.BTN_X, mx.BTN_Y
FLY_BEATS = 2
TAIL_BEATS = 6
CTA_AFTER, CTA_BEATS = (3,), 4
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN = rc.GREEN
OPT_COLS = mx.OPT_COLS
OFF_COL = (88, 88, 116)
CONF_COLS = [(255, 70, 150), (255, 214, 60), (70, 225, 255), (120, 255, 140), (255, 140, 40), (200, 120, 255),
             (255, 255, 255)]
MIN_MARGIN = 1.05
RA = 6371.0                                             # km
SHAPE_Y, BOX_W, BOX_H = 1040, 480, 425                  # the two shapes sit over the buttons, each in its box
TAG_Y = 1318                                            # name + area under each shape
CHIP_Y = 785                                            # "ON THE MAP" / "REAL SIZE"
SPIN = 110                                              # extra degrees the globe turns between rounds
SS = 2                                                  # shapes are drawn at 2x and scaled down

# the two countries: (name, flag, Natural Earth code, total area in km2, spoken name); tier, fact, emoji, spoken
# answer, sticker. The answer is whichever is bigger. twist: the map is right this time.
ROUNDS = [
    dict(a=("AUSTRALIA", "AU", "AUS", 7_741_220, "Australia"), b=("GREENLAND", "GL", "GRL", 2_166_086, "Greenland"),
         tier="EASY", fact="Australia is over 3.5x bigger than Greenland", femoji="🦘",
         said="Australia! Over three times bigger!", sticker="😎"),
    dict(a=("EGYPT", "EG", "EGY", 1_001_450, "Egypt"), b=("SWEDEN", "SE", "SWE", 450_295, "Sweden"),
         tier="EASY", fact="Egypt is over 2x bigger than Sweden", femoji="🐫",
         said="Egypt! More than twice the size!", sticker="🔥"),
    dict(a=("INDONESIA", "ID", "IDN", 1_904_569, "Indonesia"), b=("MONGOLIA", "MN", "MNG", 1_564_116, "Mongolia"),
         tier="MEDIUM", fact="maps stretch countries near the poles", femoji="🗺️",
         said="Indonesia! The map lied!", sticker="🤯"),
    dict(a=("COSTA RICA", "CR", "CRI", 51_100, "Costa Rica"), b=("DENMARK", "DK", "DNK", 43_094, "Denmark"),
         tier="MEDIUM", fact="Costa Rica is almost 20% bigger than Denmark", femoji="🌴",
         said="Costa Rica! Denmark is smaller!", sticker="😳"),
    dict(a=("CANADA", "CA", "CAN", 9_984_670, "Canada"), b=("BRAZIL", "BR", "BRA", 8_515_770, "Brazil"),
         tier="HARD", fact="maps show Canada over 5x bigger, it's just 17%", femoji="🍁",
         said="Canada! But not by much!", sticker="😱", twist=True),
    dict(a=("PANAMA", "PA", "PAN", 75_420, "Panama"), b=("IRELAND", "IE", "IRL", 70_273, "Ireland"),
         tier="INSANE", fact="on maps Ireland looks over 2x bigger", femoji="🚢",
         said="Panama! Bigger than Ireland!", sticker="💀"),
    dict(a=("CUBA", "CU", "CUB", 110_860, "Cuba"), b=("ICELAND", "IS", "ISL", 103_000, "Iceland"),
         tier="IMPOSSIBLE", fact="on maps Iceland looks over 4x bigger", femoji="🏝️",
         said="Cuba! Bigger than Iceland!", sticker="👑"),
]
N = len(ROUNDS)
NEAR_KM = {"DNK": 300}                                 # leave far-off Bornholm out of the drawing
HOOK_LINE = rc.HOOK_LINE


def load_borders():
    d = json.load(open(G.DATA))
    return {f["properties"]["ADM0_A3"]: shape(f["geometry"]) for f in d["features"]}


def pieces(g):
    return list(g.geoms) if g.geom_type == "MultiPolygon" else [g]


def merc_xy(lon, lat, lon0, lat0):
    """Mercator, km at the equator, y down; centred on (lon0, lat0)."""
    my = lambda p: np.log(np.tan(np.pi / 4 + np.radians(np.clip(p, -85, 85)) / 2))  # noqa: E731
    dl = (lon - lon0 + 180) % 360 - 180
    return np.stack([RA * np.radians(dl), -RA * (my(lat) - my(lat0))], -1)


def laea_xy(lon, lat, lon0, lat0):
    """Lambert azimuthal equal-area (true size), km, y down; centred on (lon0, lat0)."""
    l, p, l0, p0 = map(np.radians, (lon, lat, lon0, lat0))
    k = np.sqrt(2 / (1 + np.sin(p0) * np.sin(p) + np.cos(p0) * np.cos(p) * np.cos(l - l0)))
    x = k * np.cos(p) * np.sin(l - l0)
    y = k * (np.cos(p0) * np.sin(p) - np.sin(p0) * np.cos(p) * np.cos(l - l0))
    return np.stack([RA * x, -RA * y], -1)


class Shape:
    """A country's outline twice: as a world map draws it and at its true size (both in km, centred)."""

    def __init__(self, feats, code, near_km=2500):
        g = feats[code]
        c = g.centroid
        lon0, lat0 = c.x, c.y
        ps = pieces(g)
        true_all = [laea_xy(*np.array(p.exterior.coords).T, lon0, lat0) for p in ps]
        areas = [Polygon(r).area for r in true_all]
        big = int(np.argmax(areas))
        mid = true_all[big].mean(0)
        keep = [i for i, r in enumerate(true_all)
                if areas[i] >= 0.0025 * sum(areas) and np.hypot(*(r.mean(0) - mid)) < near_km]
        self.true = [true_all[i] for i in keep]
        self.merc = [merc_xy(*np.array(ps[i].exterior.coords).T, lon0, lat0) for i in keep]
        self.true_area = sum(areas)                                  # every piece, for the check
        self.merc_area = sum(Polygon(merc_xy(*np.array(p.exterior.coords).T, lon0, lat0)).area for p in ps)
        for key in ("true", "merc"):                                 # centre each on its box
            rings = getattr(self, key)
            allp = np.concatenate(rings)
            ctr = (allp.min(0) + allp.max(0)) / 2
            setattr(self, key, [r - ctr for r in rings])
        self.size = {k: np.ptp(np.concatenate(getattr(self, k)), 0) for k in ("true", "merc")}


def fit_scale(shapes, key):
    return min(min(BOX_W / s.size[key][0], BOX_H / s.size[key][1]) for s in shapes)


def question_card():
    a = rtext("WHICH COUNTRY IS", 70, stroke=8)
    b = join(rtext("REALLY BIGGER?", 96, fill=GOLD, stroke=9), emoji("📏", 88), gap=12)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 24, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 14 + a.height + b.height / 2)
    return mx.fit(card, 1000)


def chip(text, em, col, out=(255, 255, 255)):
    body = join(emoji(em, 44), rtext(text, 44, stroke=5), gap=10)
    card = rounded_card(body.width + 40, body.height + 14, (body.height + 14) // 2, col + (240,),
                        outline=out + (255,), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def vs_badge():
    t = rtext("VS", 64, fill=GOLD, stroke=8)
    card = rounded_card(t.width + 34, t.width + 34, (t.width + 34) // 2, INK + (245,), outline=GOLD + (255,), width=5)
    paste_center(card, t, card.width / 2, card.height / 2 + 2)
    return card


def fmt_area(v):
    if v >= 1e6:
        return f"{v / 1e6:.2f}".rstrip("0").rstrip(".") + "M km²"
    return f"{int(round(v / 1e3))}K km²"


_COUNT = {}


def counter(text, col, size=44):
    """The '📏 7.74M km²' pill under a country's name."""
    key = (text, col, size)
    if key not in _COUNT:
        body = join(emoji("📏", size - 4), rtext(text, size, stroke=5), gap=8)
        card = rounded_card(body.width + 34, body.height + 12, (body.height + 12) // 2, col + (245,),
                            outline=(255, 255, 255, 255), width=4)
        paste_center(card, body, card.width / 2, card.height / 2)
        _COUNT[key] = card
    return _COUNT[key]


def stack(top, bottom, gap=-6):
    out = Image.new("RGBA", (max(top.width, bottom.width), top.height + bottom.height + gap))
    out.alpha_composite(top, ((out.width - top.width) // 2, 0))
    out.alpha_composite(bottom, ((out.width - bottom.width) // 2, top.height + gap))
    return out


def draw_shape(im, rings, fill, a=1.0, flag=None, flag_a=0.0, rim=INK, rim_w=12, edge=(255, 255, 255), edge_w=5):
    """A country's rings (screen px) as a sticker: shadow, thick rim, colour or flag, white edge. Drawn at 2x."""
    if a <= 0.01 or not rings:
        return
    allp = np.concatenate(rings)
    pad = rim_w + 24
    x0, y0 = np.floor(allp.min(0)).astype(int) - pad
    x1, y1 = np.ceil(allp.max(0)).astype(int) + pad
    w, h = x1 - x0, y1 - y0
    if w < 4 or h < 4:
        return
    pts = [[(float(x), float(y)) for x, y in (r - (x0, y0)) * SS] for r in rings]
    lay = Image.new("RGBA", (w * SS, h * SS))
    d = ImageDraw.Draw(lay)
    for p in pts:                                                    # drop shadow
        d.polygon([(x + 9 * SS, y + 13 * SS) for x, y in p], fill=(0, 0, 0, 120))
    for p in pts:
        d.line(p + [p[0]], fill=rim + (255,), width=rim_w * SS, joint="curve")
    for p in pts:
        d.polygon(p, fill=fill + (255,))
    if flag is not None and flag_a > 0:
        xs, ys = allp[:, 0] - x0, allp[:, 1] - y0
        fx0, fy0 = int(xs.min() * SS), int(ys.min() * SS)
        fw, fh = max(2, int(np.ptp(xs) * SS)), max(2, int(np.ptp(ys) * SS))
        mask = Image.new("L", lay.size)
        md = ImageDraw.Draw(mask)
        for p in pts:
            md.polygon(p, fill=int(255 * flag_a))
        fl = Image.new("RGBA", lay.size)
        fl.paste(flag.resize((fw, fh), Image.BILINEAR).convert("RGBA"), (fx0, fy0))
        fl.putalpha(mask)
        lay.alpha_composite(fl)
    for p in pts:
        d.line(p + [p[0]], fill=edge + (255,), width=edge_w * SS, joint="curve")
    lay = lay.reduce(SS)
    if a < 1:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
    im.alpha_composite(lay, (int(x0), int(y0)))


class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.r = idx, ui, r["tier"], r
        tier = r["tier"]
        feats = ui["feats"]
        a, b = r["a"], r["b"]
        win, lose = (a, b) if a[3] > b[3] else (b, a)
        assert win[3] >= MIN_MARGIN * lose[3], f"{a[0]} vs {b[0]} is too close to call"
        self.win, self.lose = win, lose
        self.ans = random.Random(idx * 5).randint(0, 1)     # which button is right
        self.opts = [win, lose] if self.ans == 0 else [lose, win]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        # the shapes: map size and true size, each pair on one scale
        self.shp = {o[2]: Shape(feats, o[2], NEAR_KM.get(o[2], 2500)) for o in (a, b)}
        sw, sl = self.shp[win[2]], self.shp[lose[2]]
        assert sw.true_area > 1.03 * sl.true_area, f"Natural Earth disagrees: {win[0]} v {lose[0]}"
        self.lie = sl.merc_area / sw.merc_area                       # how much bigger the loser looks on a map
        assert (self.lie < 1) if r.get("twist") else (self.lie > 1), f"the map does not lie in {a[0]} v {b[0]}"
        shapes = list(self.shp.values())
        self.s_m, self.s_t = fit_scale(shapes, "merc"), fit_scale(shapes, "true")
        line = f"{self.opts[0][4]}, or {self.opts[1][4]}?"
        if self.first:
            line = f"{HOOK_LINE} Which country is really bigger? {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.4)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        # pictures
        flag = ui["flag"]
        self.col, self.tags, self.flags = {}, {}, {}
        for j, o in enumerate(self.opts):
            self.col[o[2]] = OPT_COLS[j]
            self.flags[o[2]] = flag(o[1])
            nt = bq.name_tag(o[0], flag(o[1]), OPT_COLS[j], 38)
            self.tags[o[2]] = dict(pre=stack(nt, counter("???", INK)), name=nt)
        self.win_name = bq.name_tag(win[0], flag(win[1]), GREEN, 44)
        self.lose_name = bq.grey_tag(lose[0], flag(lose[1]))
        oflags = [flag(o[1]) for o in self.opts]
        self.btn = [ow.flag_button(o[0], oflags[j], OPT_COLS[j]) for j, o in enumerate(self.opts)]
        self.btn_ok = ow.flag_button(self.opts[self.ans][0], oflags[self.ans], rc.YES_COL, "✅")
        self.btn_off = ow.flag_button(self.opts[1 - self.ans][0], oflags[1 - self.ans].convert("LA").convert("RGBA"),
                                      rc.OFF_COL)
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(r["sticker"], 130)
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
                                     72 if tier == "IMPOSSIBLE" else 92, fill=self.tcol, stroke=9), emoji(e, 90))
            self.sounds += [(0.0, mq.sfx_glitch(), 0.9), (0.02, mq.sfx_boom(), 0.6), (0.05, mq.sfx_levelup(), 0.6)]
        self.opener = mx.fit(join(rtext(f"ONLY 1% GET #{N}", 88, fill=PINK, stroke=9), emoji("💀", 90)), 960) \
            if self.first else None
        self.nums = {k: rtext(str(k), 170, fill=PINK if k == 1 else (255, 255, 255), stroke=14) for k in (1, 2, 3)}
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        self.show_at = -2.0 if self.first else self.fly * 0.4        # round 1: all there on frame one
        self.tag_at = -2.0 if self.first else self.fly + 0.1
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        self.t_morph = (0.05, 0.65)                                  # map size -> real size
        self.t_roll = 0.05                                           # the areas count up (0.6 s)
        self.t_tags = 0.75
        self.t_flag = 0.62
        self.t_fact = 1.3
        # sounds
        if not self.first:
            self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.8), (self.show_at + 0.05, mv.sfx_pop(), 0.8),
                            (self.show_at + 0.15, mv.sfx_pop(), 0.7), (self.tag_at + 0.05, mq.sfx_pling(), 0.4)]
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
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, mv.sfx_ding(), 1.0), (rv0 + 0.02, mq.sfx_glitch(), 0.5),
                        (rv0 + 0.05, mv.sfx_whoosh(0.55), 0.7)]
        for k in range(8):                                           # the areas ticking up
            self.sounds.append((rv0 + self.t_roll + k * 0.07, mv.sfx_tick(high=k % 2 == 0), 0.35))
        self.sounds += [(rv0 + self.t_tags - 0.05, mq.sfx_pling(), 0.6), (rv0 + self.t_tags, mv.sfx_pop(), 0.8)]
        if not self.last:
            self.sounds.append((self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6))
        if tts:
            v_a = tts.say(r["said"], speed=1.12)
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

    def globe_view(self, t):
        """The globe behind spins all the time and whips round between rounds."""
        T = self.t0 + t
        lon = -40 + 8 * T + SPIN * (self.idx - 1)
        blur = 0.0
        if not self.first:
            k = clamp(t / self.fly)
            lon += SPIN * (ease_in_out(k) - 1)
            blur = math.sin(math.pi * k) * 0.9
        return G.unit(lon, 16), blur

    def rings(self, code, rv, j, t):
        """The shape on screen: map size before the drop, real size after."""
        s = self.shp[code]
        k = 0.0
        if rv > 0:
            k = ease_in_out(clamp((rv - self.t_morph[0]) / (self.t_morph[1] - self.t_morph[0])))
        T = self.t0 + t
        cx = BTN_X[j]
        cy = SHAPE_Y + (7 * math.sin(T * 3.4 + j * math.pi) if rv <= 0 else 0)
        return [(m * self.s_m) * (1 - k) + (tr * self.s_t) * k for m, tr in zip(s.merc, s.true)], cx, cy

    def tag_pic(self, code, rv):
        tg = self.tags[code]
        win = code == self.win[2]
        if rv <= self.t_roll:
            return tg["pre"]
        area = self.win[3] if win else self.lose[3]
        k = ease_out_cubic(clamp((rv - self.t_roll) / 0.6))
        if rv < self.t_tags:
            return stack(tg["name"], counter(fmt_area(area * k), INK))
        if win:
            return stack(self.win_name, counter(fmt_area(area), GREEN, 50))
        return stack(self.lose_name, counter(fmt_area(area), OFF_COL, 38))

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        c, blur = self.globe_view(t)
        R = ui["R"]
        if t > self.fly and rv < 0:
            R *= 1 + 0.02 * beat_pulse(T)
        im = ui["globe"].render(c, R, GC)
        ui["cmap"].draw(im, c, R, GC, None, 0.8, 0.0)
        im = mm.zoom_blur(im, blur)
        im = rgb_split(im, 22 * blur)
        im.alpha_composite(ui["shade"])
        im.alpha_composite(ui["dim"])
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, (W / 2, SHAPE_Y)))
        wcode, lcode = self.win[2], self.lose[2]
        # the shapes
        out_k = 1.0
        if not self.last:
            out_k = 1 - ease_in_cubic(clamp((t - (self.dur - 0.3)) / 0.25))
        wj = 0 if self.opts[0][2] == wcode else 1
        if rv > 0.4:                                                 # the sunburst behind the winner
            bs = ui["burst_big"].rotate(rv * 30, Image.BICUBIC)
            paste_center(im, bs, BTN_X[wj], SHAPE_Y, 0.55 * clamp((rv - 0.4) / 0.3) * out_k)
        for j, o in enumerate(self.opts):
            code = o[2]
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j) / 0.3), 1.8)
            ki *= out_k
            if ki <= 0.01:
                continue
            rings, cx, cy = self.rings(code, rv, j, t)
            s = ki * (1 + 0.025 * beat_pulse(T))
            if rv <= 0:
                for jj, bb in enumerate(self.count_beats):
                    tb = t - bb * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        s *= 1 + 0.07 * (1 - ease_out_cubic(tb / 0.3))
            elif code == wcode:
                s *= 1 + 0.03 * beat_pulse(T)
            rings = [rg * s + (cx, cy) for rg in rings]
            kf = clamp((rv - self.t_flag) / 0.25) if rv > 0 else 0.0
            if code == wcode:
                draw_shape(im, rings, self.col[code], flag=self.flags[code], flag_a=kf,
                           rim=tuple(int(INK[i] + (GOLD[i] - INK[i]) * kf) for i in range(3)), rim_w=12 + int(4 * kf))
            else:
                fc = tuple(int(self.col[code][i] + (OFF_COL[i] - self.col[code][i]) * kf) for i in range(3))
                ec = tuple(int(255 + (170 - 255) * kf) for _ in range(3))
                draw_shape(im, rings, fc, edge=ec)
        wx, wy = BTN_X[wj], SHAPE_Y
        if 0 <= rv < 0.9:                                            # rings when it lands
            for m in range(3):
                kr = clamp((rv - self.t_morph[1] + 0.1 - m * 0.08) / 0.5)
                if 0 < kr < 1:
                    cap.ring(im, wx, wy, 60 + 260 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else GOLD,
                             255 * (1 - kr), 10 - 2 * m, 1.0)
        # VS badge and the stage chip
        if rv <= 0:
            kv = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.2) / 0.3), 2.0)
            if kv > 0.01:
                paste_center(im, scaled(ui["vs"], kv * (1 + 0.05 * beat_pulse(T))), W / 2, SHAPE_Y)
        if rv <= 0.1:
            kc = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.15) / 0.3), 1.8)
            sy = 1 - clamp(rv / 0.1) if rv > 0 else 1.0
            pic = ui["chip_map"]
            if kc * sy > 0.01:
                paste_center(im, pic.resize((max(1, int(pic.width * kc)), max(1, int(pic.height * kc * sy)))),
                             W / 2, CHIP_Y)
        else:
            k2 = ease_out_back(clamp((rv - 0.1) / 0.25), 2.0) * out_k
            if k2 > 0.01:
                pic = ui["chip_real"]
                paste_center(im, scaled(pic, k2 * (1 + 0.03 * beat_pulse(T))), W / 2, CHIP_Y)
        # name + area tags under the shapes
        kt = clamp((t - self.tag_at) / 0.25)
        pulse = 1 + 0.03 * beat_pulse(T)
        late = []
        for j, o in enumerate(self.opts):
            code = o[2]
            pic = self.tag_pic(code, rv)
            if rv > self.t_tags:
                s = ease_out_back(clamp((rv - self.t_tags) / 0.25), 2.2) * pulse
                a = 1.0 if code == wcode else 1 - 0.3 * clamp((rv - self.t_tags) / 0.3)
            else:
                kk = ease_out_back(clamp((t - self.tag_at - 0.1 * j) / 0.25), 2.2) if t > self.tag_at else 0.0
                s, a = kk * pulse, 1.0
                if rv <= 0:
                    for bb in self.count_beats:
                        tb = t - bb * B
                        if 0 <= tb < 0.2:
                            s *= 1 + 0.07 * (1 - tb / 0.2)
            s *= out_k
            if s <= 0.01 or kt <= 0:
                continue
            p_ = scaled(pic, s)
            x = min(max(BTN_X[j], p_.width / 2 + 14), W - p_.width / 2 - 14)
            if code == wcode and rv > 0:
                late.append((p_, x, TAG_Y))
            else:
                paste_center(im, p_, x, TAG_Y, a)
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
        kc = 1.0 if self.first else ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if card and kc > 0.01:
            paste_center(im, scaled(self.card, kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y + 10)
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
                paste_center(im, scaled(bs, 0.9), px, BTN_Y, 0.85 * clamp(rv / 0.15))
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
                         NUM_Y + 20, a)
        for j, bb in enumerate(self.count_beats):
            tb = t - bb * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y - 40,
                             a * 0.9)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.12 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if rv > 0:
            tc = rv - 0.3
            if tc > 0:                                       # confetti from the button
                d = ImageDraw.Draw(im)
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = W / 2 + vx * tc, BTN_Y - 60 + vy * tc + 2400 * tc * tc
                    if py < H:
                        w2 = sz * abs(math.cos(spin + tc * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=INK + (255,))
            for tg, qx, qy in late:
                paste_center(im, tg, qx, qy)
            sk = ease_out_back((rv - self.t_fact - 0.2) / 0.25, 2.2)
            if sk > 0.01:
                paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                             962, BTN_Y - 24)
            fk = ease_out_back((rv - self.t_fact) / 0.3)
            if fk > 0.01 and not cta_on:
                paste_center(im, scaled(self.fact, fk), W / 2, FACT_Y)
            fl = 1 - clamp(rv / 0.14)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(190 * fl))))
            im = shake(im, 28 * (1 - rv / 0.35) if rv < 0.35 else 0, t)
            if rv < 0.18:
                im = rgb_split(im, 16 * (1 - rv / 0.18))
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
    tts = ow.OwnerTTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    globe = G.GlobeRenderer(W, H, world)
    flags = {}

    def flag(fc):
        if fc not in flags:
            flags[fc] = Image.open(os.path.join(FLAG_DIR, fc + ".png")).convert("RGBA")
        return flags[fc]

    ui = {"globe": globe, "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "burst_big": mq.sunburst(560, GOLD),
          "flag": flag, "card": question_card(), "feats": load_borders(), "R": 640.0,
          "dim": Image.new("RGBA", (W, H), (6, 4, 30, 120)), "vs": vs_badge(),
          "chip_map": chip("ON THE MAP", "🗺️", INK, CYAN), "chip_real": chip("REAL SIZE", "🌍", rc.YES_COL)}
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


def make_cover(scenes, ui, path):
    r = scenes[-1]                                           # Cuba or Iceland?
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(rtext("WHICH IS", 124, stroke=12), 1000).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 330)
    paste_center(im, mx.fit(join(rtext("REALLY BIGGER?", 118, fill=GOLD, stroke=11), emoji("📏", 104), gap=12),
                            1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 480)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_really_bigger_quiz.mp4"))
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
        sw, sl = sc.shp[sc.win[2]], sc.shp[sc.lose[2]]
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {sc.win[0]} {fmt_area(sc.win[3])} "
              f"beats {sc.lose[0]} {fmt_area(sc.lose[3])} ({sc.win[3] / sc.lose[3]:.2f}x; shapes "
              f"{sw.true_area / sl.true_area:.2f}x)  on a map {sc.lose[0]} looks {sc.lie:.2f}x  (button {sc.ans + 1})")
        if a.check:
            for code, s in sc.shp.items():
                print(f"      {code}: {len(s.true)} pieces  map {s.size['merc'][0] * sc.s_m:4.0f}x"
                      f"{s.size['merc'][1] * sc.s_m:4.0f}px  real {s.size['true'][0] * sc.s_t:4.0f}x"
                      f"{s.size['true'][1] * sc.s_t:4.0f}px")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "really_bigger_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"ts_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_really_bigger")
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
