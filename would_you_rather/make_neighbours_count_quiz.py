#!/usr/bin/env python3
""""HOW MANY NEIGHBOURS?" Short (1080x1920): 7 countries, count their land neighbours. No intro, no ending.

Each round the globe flies to a country (pink, with a "?") and shows everything around it; the card asks
"HOW MANY NEIGHBOURS?" and two buttons give two numbers. A 3-2-1 runs on the beat. On the drop the right
number turns green and flies to the middle, the country fills with its flag, and then its neighbours light
up one by one, clockwise from the north, each in its own flag with a numbered badge, ticking up to the
answer. A fun fact pops up. Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after
round 3.

Neighbours are worked out from the map (countries whose land touches) and checked against each round's
list; Hong Kong and Macau count as part of China and the small disputed Kashmir area is left out, giving
the usual 14. Borders: Natural Earth 1:50m (public domain). Flags: public domain. Engine from
make_owner_quiz.py.

    python3 make_neighbours_count_quiz.py
    python3 make_neighbours_count_quiz.py --stills 1,4.5,9
    python3 make_neighbours_count_quiz.py --cover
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
from scipy.spatial import cKDTree  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402
from shapely.ops import polylabel, unary_union  # noqa: E402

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
import make_true_size_quiz as ts  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_out_back, ease_out_cubic, emoji, paste_center, rounded_card, \
    scaled  # noqa: E402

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
COL_LIT = (255, 60, 150)
OPT_COLS = mx.OPT_COLS
EARTH_KM = 6371.0
COUNT_AT = 0.45                                  # seconds after the drop when the counting starts

ISO2 = {"PRT": "PT", "ESP": "ES", "MNG": "MN", "RUS": "RU", "CHN": "CN", "MEX": "MX", "USA": "US", "GTM": "GT",
        "BLZ": "BZ", "DEU": "DE", "AUT": "AT", "BEL": "BE", "CHE": "CH", "CZE": "CZ", "DNK": "DK", "FRA": "FR",
        "LUX": "LU", "NLD": "NL", "POL": "PL", "TUR": "TR", "ARM": "AM", "AZE": "AZ", "BGR": "BG", "GEO": "GE",
        "GRC": "GR", "IRN": "IR", "IRQ": "IQ", "SYR": "SY", "BRA": "BR", "ARG": "AR", "BOL": "BO", "COL": "CO",
        "GUY": "GY", "PER": "PE", "PRY": "PY", "SUR": "SR", "URY": "UY", "VEN": "VE", "AFG": "AF", "BTN": "BT",
        "IND": "IN", "KAZ": "KZ", "KGZ": "KG", "LAO": "LA", "MMR": "MM", "NPL": "NP", "PAK": "PK", "PRK": "KP",
        "TJK": "TJ", "VNM": "VN"}

ROUNDS = [
    dict(code="PRT", name="PORTUGAL", say="Portugal", n=1, opts=("1", "3"), ans=0, tier="EASY",
         fact="one of Europe's oldest borders (1297)", femoji="📜", spoken=("one", "three"),
         said="Just one! Spain!", sticker="😎"),
    dict(code="MNG", name="MONGOLIA", say="Mongolia", n=2, opts=("4", "2"), ans=1, tier="EASY",
         fact="the 2nd biggest landlocked country", femoji="🏔️", spoken=("four", "two"),
         said="Two! Russia and China!", sticker="🔥"),
    dict(code="MEX", name="MEXICO", say="Mexico", n=3, opts=("3", "2"), ans=0, tier="MEDIUM",
         fact="Belize is the one everyone forgets", femoji="😅", spoken=("three", "two"),
         said="Three! Don't forget Belize!", sticker="🤯"),
    dict(code="DEU", name="GERMANY", say="Germany", n=9, opts=("7", "9"), ans=1, tier="MEDIUM",
         fact="all in the EU… except Switzerland", femoji="🧀", spoken=("seven", "nine"),
         said="Nine!", sticker="😳"),
    dict(code="TUR", name="TURKEY", say="Turkey", n=8, opts=("8", "6"), ans=0, tier="HARD",
         fact="it touches Azerbaijan only via Nakhchivan", femoji="🧩", spoken=("eight", "six"),
         said="Eight!", sticker="😱"),
    dict(code="BRA", name="BRAZIL", say="Brazil", n=10, opts=("10", "9"), ans=0, tier="INSANE",
         fact="French Guiana makes France a neighbour", femoji="🥖", spoken=("ten", "nine"),
         said="Ten! Even France!", sticker="💀"),
    dict(code="CHN", name="CHINA", say="China", n=14, opts=("12", "14"), ans=1, tier="IMPOSSIBLE",
         fact="tied with Russia for the most in the world", femoji="🏆", spoken=("twelve", "fourteen"),
         said="Fourteen! Tied with Russia!", sticker="👑", part_of=("HKG", "MAC"), skip=("KAS",)),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


class Neighbours:
    """A country, the countries whose land touches it, and for each a spot for its badge near the border."""

    def __init__(self, world, shapes, code, part_of=(), skip=()):
        self.world = world
        ids = lambda c: np.nonzero(world.owner == world.codes.index(c))[0]  # noqa: E731
        ring = lambda i: world.P[world.starts[i]:world.starts[i] + world.lens[i]]  # noqa: E731
        big = max(ids(code), key=lambda i: world.lens[i])
        mtree = cKDTree(ring(big))
        own = [i for i in ids(code) if i == big or mtree.query(ring(i))[0].min() < 0.05]  # leave out far islands
        self.rings = [ring(i) for i in own] + [ring(i) for c in part_of for i in ids(c)]
        shape = unary_union([shapes[code]] + [shapes[c] for c in part_of])
        poly = Polygon(world.ring_lonlat[big]).buffer(0)
        if poly.geom_type != "Polygon":
            poly = max(poly.geoms, key=lambda g: g.area)
        p = polylabel(poly, 0.05)
        self.anchor = G.unit(p.x, p.y)
        tp = np.concatenate([ring(i) for i in own])
        self.pts = tp
        tree = cKDTree(tp)
        near = shape.buffer(0.03)
        minx, miny, maxx, maxy = shape.bounds
        reach_deg = float(np.clip(0.12 * math.hypot(maxx - minx, maxy - miny), 1.2, 7))
        reach = 2 * math.sin(reach_deg * math.pi / 180 / 2)
        self.nb = []
        for c, s in shapes.items():
            if c == code or c in part_of or c in skip or not s.intersects(near):
                continue
            allp = np.concatenate([ring(i) for i in ids(c)])
            d, _ = tree.query(allp)
            close = allp[d < reach]
            rings = [ring(i) for i in ids(c) if tree.query(ring(i))[0].min() < max(2 * reach, 0.02)]
            part = s.intersection(shape.buffer(reach_deg))
            if part.is_empty:
                part = s
            if part.geom_type != "Polygon":
                part = max(part.geoms, key=lambda g: g.area)
            q = polylabel(part, 0.02)
            self.nb.append(dict(code=c, rings=rings, close=close, spot=G.unit(q.x, q.y)))
        # clockwise from the north, as seen from the middle of the country
        east, up, _ = G.frame_axes(self.anchor)
        for n in self.nb:
            v = n["spot"]
            n["angle"] = math.atan2(v @ east, v @ up) % (2 * math.pi)
        self.nb.sort(key=lambda n: n["angle"])


def badge(k):
    s = 68
    im = Image.new("RGBA", (s + 8, s + 8))
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, s + 4, s + 4), fill=GOLD + (255,), outline=INK + (255,), width=5)
    f = rfont(40 if k < 10 else 34)
    d.text((s / 2 + 4, s / 2 + 6), str(k), font=f, fill=INK, anchor="mm")
    return im


def num_button(num, col, mark=None):
    w, h = 470, 128
    body = rtext(num, 92, stroke=8)
    if mark:
        body = join(emoji(mark, 62), body, gap=14)
    card = rounded_card(w, h, 34, col + (255,), outline=(255, 255, 255, 255), width=6)
    paste_center(card, body, w / 2, h / 2 + 2)
    out = Image.new("RGBA", (w + 30, h + 34))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((15, 24, 15 + w, 24 + h), 34, fill=(0, 0, 20, 150))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    out.alpha_composite(card, (15, 10))
    return out


def question_card(name, flag):
    a = join(rtext("HOW MANY NEIGHBOURS?", 60, stroke=7), emoji("🤔", 58), gap=10)
    b = join(bq.flag_badge(flag, 70), rtext(name, 100, fill=GOLD, stroke=10), gap=18)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 28, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 16 + a.height + b.height / 2)
    return mx.fit(card, 1000)


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.ans = idx, ui, r["tier"], r["ans"]
        tier = r["tier"]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        a_, b_ = r["spoken"]
        line = f"{r['say']}: {a_} {'neighbour' if a_ == 'one' else 'neighbours'}, or {b_}?"
        if self.first:
            line = f"{HOOK_LINE} {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 2.8)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)   # one extra beat to count them
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        self.C = ui["neighbours"](r["code"], r.get("part_of", ()), r.get("skip", ()))
        C = self.C
        got = sorted(n["code"] for n in C.nb)
        assert len(got) == r["n"] and r["opts"][r["ans"]] == str(r["n"]), (r["code"], got)
        pts = np.concatenate([C.pts] + [n["close"] for n in C.nb if len(n["close"])])
        self.view = ow.fit_view(pts, C.anchor, 400, 330, 300, 6000)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal)
        self.end_view = (self.view[0], self.view[1] * 1.05)
        self.flag = ui["flag"](ISO2[r["code"]])
        self.nflags = [ui["flag"](ISO2[n["code"]]) for n in C.nb]
        self.badges = [badge(k + 1) for k in range(len(C.nb))]
        n = len(C.nb)
        self.step = min(0.3, 1.5 / n)
        self.pop_at = [COUNT_AT + k * self.step for k in range(n)]
        self.count_end = self.pop_at[-1] + 0.15
        self.t_fact = max(1.25, self.count_end - 0.25)
        self.fcols = mm.flag_colours(self.flag)
        self.qmark = rtext("?", 120, fill=(255, 255, 255), stroke=10)
        self.card = question_card(r["name"], self.flag)
        self.btn = [num_button(o, OPT_COLS[j]) for j, o in enumerate(r["opts"])]
        self.btn_ok = num_button(r["opts"][self.ans], rc.YES_COL, "✅")
        self.btn_off = num_button(r["opts"][1 - self.ans], rc.OFF_COL)
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(r["sticker"], 130)
        self.col, e = TIERS[tier]
        self.count = rtext(f"{idx}/{N}", 46, fill=GOLD if self.danger else (255, 255, 255), stroke=5)
        self.tag = rounded_card(int(rfont(30).getlength(tier)) + 44, 48, 24, self.col + (255,), outline=INK + (255,),
                                width=3)
        ImageDraw.Draw(self.tag).text((self.tag.width / 2, 25), tier, font=rfont(30), fill=INK, anchor="mm")
        self.level_up = tier != prev_tier and idx > 1
        self.banner = None
        if self.level_up:
            self.banner = join(rtext("ONLY 1% KNOW THIS" if tier == "IMPOSSIBLE" else f"{tier}!",
                                     72 if tier == "IMPOSSIBLE" else 92, fill=self.col, stroke=9), emoji(e, 90))
            self.sounds += [(0.0, mq.sfx_glitch(), 0.9), (0.02, mq.sfx_boom(), 0.6), (0.05, mq.sfx_levelup(), 0.6)]
        self.opener = mx.fit(join(rtext(f"ONLY 1% GET #{N}", 88, fill=PINK, stroke=9), emoji("💀", 90)), 960) \
            if self.first else None
        self.nums = {k: rtext(str(k), 170, fill=PINK if k == 1 else (255, 255, 255), stroke=14) for k in (1, 2, 3)}
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        self.lit_at = max(0.0, self.fly - 0.3)
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        # sounds
        if not self.first:
            self.sounds.append((0.0, mv.sfx_whoosh(0.5), 0.8))
        self.sounds += [(self.lit_at + 0.05, mv.sfx_pop(), 0.8), (self.lit_at + 0.05, mq.sfx_pling(), 0.4)]
        for at in self.btn_at:
            self.sounds.append((at + 0.1, mv.sfx_click(), 0.45))
        for j, b in enumerate(self.count_beats):
            self.sounds += [(b * B, mq.sfx_tock(high=j == 2), 1.0), (b * B, mv.sfx_click(), 0.5)]
            if self.danger:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds.append((self.count_beats[-1] * B, mq.sfx_boom(), 0.6))
        self.sounds.append((self.reveal - 1.2 * B, mv.sfx_riser(1.2 * B), 0.6))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, mv.sfx_ding(), 1.0), (rv0 + 0.02, mq.sfx_glitch(), 0.4),
                        (rv0 + 0.05, mq.sfx_pling(), 0.6), (rv0 + 0.1, mv.sfx_whoosh(0.6), 0.5)]
        for k, at in enumerate(self.pop_at):
            self.sounds += [(rv0 + at, mv.sfx_pop(), 0.75), (rv0 + at, mv.sfx_click(), 0.35 + 0.3 * k / max(1, n - 1))]
        self.sounds.append((rv0 + self.count_end, mq.sfx_pling(), 0.7))
        if not self.last:
            self.sounds.append((self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6))
        if tts:
            v_a = tts.say(r["said"], speed=1.12)
            self.voices.append((0.12, v_q))
            self.voices.append((self.reveal + 0.08, v_a))
            if self.cta:
                self.cta_at = max(self.cta_at, 0.08 + len(v_a) / SR + 0.2, self.count_end + 0.2)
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
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1250, -400), rr.randint(12, 24), rr.choice(self.fcols),
                      rr.uniform(0, 3)) for _ in range(60)]

    def camera(self, t):
        rv = t - self.reveal
        if rv <= 0:
            return self.cam.at(t)
        c, R, _ = self.cam.at(self.reveal - 1e-3)
        return c, R * (1 + 0.05 * ease_out_cubic(clamp(rv / 2.5))), 0.0

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui, C = self.ui, self.C
        c, R, blur = self.camera(t)
        if t > self.fly and rv < 0:
            R *= 1 + 0.03 * beat_pulse(T)
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.25:
                    R *= 1 + (0.09 if self.danger else 0.06) * (1 - ease_out_cubic(tb / 0.25))
        im = ui["globe"].render(c, R, GC)
        ui["cmap"].draw(im, c, R, GC, None, 0.8, 0.0)
        im = mm.zoom_blur(im, blur)
        im = rgb_split(im, 22 * blur)
        polys = ow.ring_polys(C.rings, c, R)
        lit = clamp((t - self.lit_at) / 0.2)
        if rv > 0:
            for k, nb in enumerate(C.nb):                    # the neighbours, one by one, in their flags
                a = clamp((rv - self.pop_at[k]) / 0.15)
                if a > 0:
                    ow.flag_fill(im, ow.ring_polys(nb["rings"], c, R), self.nflags[k], a, glow_col=(255, 220, 90),
                                 ew=3)
            fa = clamp((rv - 0.12) / 0.3)                    # the country itself turns into its flag
            ts.fill_polys(im, polys, COL_LIT, 1 - fa, 0.5, (255, 255, 255), 225, 5)
            ow.flag_fill(im, polys, self.flag, fa, glow_col=(255, 120, 190), ew=6)
        elif lit > 0:                                        # pink, pulsing on the beat
            ts.fill_polys(im, polys, COL_LIT, lit, 0.5 + 0.5 * beat_pulse(T), (255, 255, 255),
                          int(205 + 40 * beat_pulse(T)), 5)
        im.alpha_composite(ui["shade"])
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        x, y, vis = cap.project(C.anchor, c, R, GC)
        if rv <= 0 and lit > 0 and vis:
            kq = ease_out_back(clamp((t - self.lit_at) / 0.3), 2.2) * (1 + 0.08 * beat_pulse(T))
            paste_center(im, scaled(self.qmark, kq).rotate(8 * math.sin(T * 3), Image.BICUBIC, expand=True), x, y,
                         0.95)
        if rv > 0:                                           # numbered badges, counting up
            items = []
            for k, nb in enumerate(C.nb):
                if rv > self.pop_at[k]:
                    bx, by, bvis = cap.project(nb["spot"], c, R, GC)
                    if bvis:
                        items.append((self.badges[k], bx, by, rv - self.pop_at[k]))
            placed = bq.place_tags([(bd, bx, by) for bd, bx, by, _ in items])
            for (bd, _, _, age), (px, py) in zip(items, placed):
                s = ease_out_back(clamp(age / 0.2), 2.6)
                if rv > self.count_end:
                    s *= 1 + 0.1 * beat_pulse(T)
                paste_center(im, scaled(bd, s), px, py)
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
                for jj, b in enumerate(self.count_beats):
                    tb = t - b * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        s *= 1 + 0.08 * (1 - ease_out_cubic(tb / 0.3))
                paste_center(im, scaled(self.btn[j], s), gx, BTN_Y)
            elif j == self.ans:
                k = ease_out_cubic(clamp(rv / 0.3))
                px = gx + (W / 2 - gx) * k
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
        for j, b in enumerate(self.count_beats):
            tb = t - b * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y + 20,
                             a * 0.9)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.12 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if rv > 0:
            tc = rv - self.count_end
            if tc > 0:                                       # confetti when the count is complete
                d = ImageDraw.Draw(im)
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = W / 2 + vx * tc, BTN_Y - 60 + vy * tc + 2400 * tc * tc
                    if py < H:
                        w2 = sz * abs(math.cos(spin + tc * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=INK + (255,))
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
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.15:
                    im = shake(im, 14 * (1 - tb / 0.15), t)
                    im = rgb_split(im, 10 * (1 - tb / 0.15))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 30, 60, int(90 * (1 - tb / 0.2)))))
        if cta_on:
            ct = rv - self.cta_at
            k = ease_out_back(ct / 0.3, 2.0) * (1 - ease_in_cubic(clamp((t - (self.dur - 0.45)) / 0.25)))
            if k > 0.01:
                cc_ = self.cta_card.copy()
                tap = 1 - 0.18 * math.sin(math.pi * clamp((ct - 0.45) / 0.2))
                th = scaled(self.thumb, tap * (1 + 0.08 * beat_pulse(T))).rotate(10 * math.sin(ct * 7), Image.BICUBIC,
                                                                                 expand=True)
                paste_center(cc_, th, 98, 98)
                paste_center(im, scaled(cc_, k * (1 + 0.025 * beat_pulse(T))).rotate(-2, Image.BICUBIC,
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
    shapes = {}
    for ci, code in enumerate(world.codes):
        ps = [Polygon(world.ring_lonlat[i]).buffer(0) for i in np.nonzero(world.owner == ci)[0]
              if len(world.ring_lonlat[i]) >= 4]
        if ps:
            shapes[code] = unary_union(ps)
    flags = {}

    def flag(fc):
        if fc not in flags:
            flags[fc] = Image.open(os.path.join(FLAG_DIR, fc + ".png")).convert("RGBA")
        return flags[fc]

    ui = {"globe": globe, "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "flag": flag,
          "neighbours": lambda code, part_of, skip: Neighbours(world, shapes, code, part_of, skip)}
    rounds, view, prev = [], (G.unit(-20, 45), 520.0), ROUNDS[0]["tier"]
    for i, r in enumerate(ROUNDS, 1):
        sc = Round(i, r, view, prev, ui, tts)
        rounds.append(sc)
        view, prev = sc.end_view, r["tier"]
    starts, t = [], 0.0
    for sc in rounds:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return rounds, starts, t, ui


def make_cover(scenes, ui, path):
    r = scenes[3]                                            # Germany, lit up, with 7 / 9
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(rtext("HOW MANY", 110, stroke=11), emoji("🤔", 100), gap=14), 1000)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 250)
    paste_center(im, mx.fit(rtext("NEIGHBOURS?", 124, fill=GOLD, stroke=12), 1020).rotate(-3, Image.BICUBIC,
                                                                                          expand=True), W / 2, 395)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_neighbours_count_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    scenes, starts, total, ui = build(a.voice)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  R {sc.view[1]:5.0f}  "
              f"{' '.join(n['code'] for n in sc.C.nb)}")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "neighbours_count_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"nb_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_neighbours_count")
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
