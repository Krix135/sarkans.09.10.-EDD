#!/usr/bin/env python3
""""FLY IN A STRAIGHT LINE: WHICH COUNTRY DO YOU HIT FIRST?" Short (1080x1920): 7 rounds. No intro, no ending.

Each round a plane waits on a city and the card says which way it flies: due north or south (along the
meridian) or due east or west (along the parallel). Two countries are the options (pink and blue tags, like the
two buttons). After the 3-2-1 the plane takes off and leaves a glowing trail; BOOM, it hits the first foreign
country, which fills with its flag, and the distance pops up. The right button flies to the middle, the other
greys and falls, and a fun fact appears. The traps: north from Berlin misses Denmark, north from Cairo misses
Cyprus, east from Los Angeles lands in Morocco, east from Sydney misses New Zealand by about 30 km, and Canada
is SOUTH of Detroit. Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3.

The first country is worked out from the borders (Natural Earth 1:50m) and the script stops if it is not the
one expected. The routes were also checked against Natural Earth 1:10m from the city centres, each with a wide
margin; the distances and near misses quoted come from 1:10m. Flags: public domain. Engine from
make_newyear_quiz.py.

    python3 make_straightline_quiz.py
    python3 make_straightline_quiz.py --stills 1,4.5,9
    python3 make_straightline_quiz.py --cover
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
from shapely.geometry import Point, shape  # noqa: E402
from shapely.strtree import STRtree  # noqa: E402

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
FLIGHT_BEATS = 2                                        # from take-off to the crash
TAIL_BEATS = 5
CTA_AFTER, CTA_BEATS = (3,), 4
REVEAL_FLY = 0.7
VIEW_DROP = 55                                          # px the map sits below the globe centre, clear of the 3-2-1
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN = rc.GREEN
OPT_COLS = mx.OPT_COLS
OFF_COL = (88, 88, 116)
START_COL = (74, 46, 150)
TRAIL = (255, 214, 60)
CONF_COLS = [(255, 70, 150), (255, 214, 60), (70, 225, 255), (120, 255, 140), (255, 140, 40), (200, 120, 255),
             (255, 255, 255)]
DIRS = {"N": ("NORTH", 90), "S": ("SOUTH", 270), "E": ("EAST", 0), "W": ("WEST", 180)}

# start (button-style name, flag, country code, lon, lat), direction, the two options (name, flag, code,
# tag lon/lat), the answer's code, tier, km to the first foreign country (1:10m, rounded), fact, emoji,
# how to say the start city, spoken answer, sticker; dive=True zooms right in before take-off
ROUNDS = [
    dict(start=("LONDON", "GB", "GBR", -0.1276, 51.5072), d="S",
         opts=(("FRANCE", "FR", "FRA", 2.55, 46.70), ("SPAIN", "ES", "ESP", -3.46, 40.09)), ans="FRA",
         tier="EASY", km="245", fact="straight across the Channel to Normandy", femoji="🌊", spoken="London",
         said="France! Straight across the Channel!", sticker="😎"),
    dict(start=("LISBON", "PT", "PRT", -9.1393, 38.7223), d="W",
         opts=(("USA", "US", "USA", -97.48, 39.54), ("CANADA", "CA", "CAN", -101.91, 60.32)), ans="USA",
         tier="EASY", km="5,700", fact="you land on a beach in Delaware", femoji="🏖️", spoken="Lisbon",
         said="The U.S.A.! You land on a beach in Delaware!", sticker="🔥"),
    dict(start=("BERLIN", "DE", "DEU", 13.405, 52.52), d="N",
         opts=(("DENMARK", "DK", "DNK", 9.02, 55.97), ("SWEDEN", "SE", "SWE", 15.0, 59.5)), ans="SWE",
         tier="MEDIUM", km="320", fact="you miss Denmark by 80 km", femoji="😮", spoken="Berlin",
         said="Sweden! You fly right past Denmark!", sticker="🤯"),
    dict(start=("CAIRO", "EG", "EGY", 31.2357, 30.0444), d="N",
         opts=(("CYPRUS", "CY", "CYP", 33.08, 34.91), ("TURKEY", "TR", "TUR", 34.51, 39.35)), ans="TUR",
         tier="MEDIUM", km="755", fact="Cyprus is 115 km too far east", femoji="🧭", spoken="Cairo",
         said="Turkey! Cyprus is too far east!", sticker="😳"),
    dict(start=("LOS ANGELES", "US", "USA", -118.2437, 34.0522), d="E",
         opts=(("PORTUGAL", "PT", "PRT", -8.27, 39.61), ("MOROCCO", "MA", "MAR", -7.19, 31.65)), ans="MAR",
         tier="HARD", km="10,300", fact="you land right next to Rabat", femoji="🕌", spoken="Los Angeles",
         said="Morocco! You land right next to Rabat!", sticker="😱"),
    dict(start=("SYDNEY", "AU", "AUS", 151.2093, -33.8688), d="E",
         opts=(("NEW ZEALAND", "NZ", "NZL", 172.79, -39.76), ("CHILE", "CL", "CHL", -72.32, -38.15)), ans="CHL",
         tier="INSANE", km="12,700", fact="you miss New Zealand by just 30 km", femoji="😵", spoken="Sydney",
         said="Chile! You miss New Zealand by just thirty kilometres!", sticker="💀"),
    dict(start=("DETROIT", "US", "USA", -83.0458, 42.3314), d="S",
         opts=(("MEXICO", "MX", "MEX", -102.29, 23.92), ("CANADA", "CA", "CAN", -101.91, 60.32)), ans="CAN",
         tier="IMPOSSIBLE", km="1", fact="Windsor, Canada is SOUTH of Detroit", femoji="🧭", spoken="Detroit",
         said="Canada! Windsor is south of Detroit!", sticker="👑", dive=16000),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


class Borders:
    """Which country a point is in (Natural Earth 1:50m), to find the first foreign country on a route."""

    def __init__(self):
        d = json.load(open(G.DATA))
        self.geoms = [shape(f["geometry"]) for f in d["features"]]
        self.codes = [f["properties"]["ADM0_A3"] for f in d["features"]]
        self.tree = STRtree(self.geoms)

    def at(self, lon, lat):
        p = Point((lon + 180) % 360 - 180, lat)
        for k in self.tree.query(p):
            if self.geoms[k].contains(p):
                return self.codes[k]
        return None

    def first_hit(self, lon, lat, d, home, step=0.01):
        for i in range(1, 40000):
            x, y = route(lon, lat, d, i * step)
            code = self.at(float(x), float(y))
            if code is not None and code != home:
                return code, i * step
        raise ValueError("no country on the route")


def route(lon, lat, d, s):
    """The point(s) s degrees along the meridian / parallel from (lon, lat), as lon, lat."""
    s = np.asarray(s, float)
    if d == "E":
        return lon + s, np.full_like(s, lat)
    if d == "W":
        return lon - s, np.full_like(s, lat)
    if d == "N":
        return np.full_like(s, lon), lat + s
    return np.full_like(s, lon), lat - s


class StillCam:
    """Round 1: no fly-in, so frame one is sharp; just the slow push-in."""

    def __init__(self, view, q_len):
        self.cb, self.Rb = view
        self.q_len = q_len

    def at(self, t):
        return self.cb, self.Rb * (1 + 0.07 * clamp(t / self.q_len)), 0.0


def logerp(a, b, e):
    return math.exp(math.log(a) + (math.log(b) - math.log(a)) * e)


def pill(text, emo, bg, fg, size=46):
    body = join(emoji(emo, size - 2), rtext(text, size, fill=fg, stroke=0 if fg == INK else 6), gap=10)
    card = rounded_card(body.width + 40, body.height + 16, (body.height + 16) // 2, bg + (250,),
                        outline=(255, 255, 255, 255), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def arrow_icon(deg, size, col=CYAN):
    """A fat arrow pointing deg degrees anticlockwise from east."""
    k = 3
    s = size * k
    im = Image.new("RGBA", (s, s))
    pts = [(0.06, 0.34), (0.5, 0.34), (0.5, 0.08), (0.96, 0.5), (0.5, 0.92), (0.5, 0.66), (0.06, 0.66)]
    ImageDraw.Draw(im).polygon([(x * s, y * s) for x, y in pts], fill=col + (255,), outline=INK + (255,),
                               width=5 * k)
    return im.rotate(deg, Image.BICUBIC).resize((size, size), Image.LANCZOS)


def question_card(d):
    word, deg = DIRS[d]
    a = join(rtext("FLY DUE", 74, stroke=8), rtext(word, 74, fill=CYAN, stroke=8), arrow_icon(deg, 84), gap=14)
    b = join(rtext("FIRST COUNTRY YOU HIT?", 80, fill=GOLD, stroke=9), emoji("✈️", 74), gap=10)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 24, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 14 + a.height + b.height / 2)
    return mx.fit(card, 1000)


def sfx_jet(dur):
    """A plane roaring past: rumbling noise that swells, with a falling whine."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    rr = np.random.default_rng(3)
    rumble = mv.lowpass(rr.standard_normal(n), 900)
    rumble /= np.abs(rumble).max() + 1e-9
    f = 1300 - 600 * t / dur
    whine = np.sin(2 * np.pi * np.cumsum(f) / SR)
    env = np.minimum(1, t / (0.4 * dur)) * np.minimum(1, (dur - t) / 0.05)
    return (0.7 * rumble + 0.12 * whine) * env * 0.6


def draw_pin(im, x, y, col, k, T):
    """The start city: a glowing dot with a pulsing ring."""
    if k <= 0:
        return
    g = Image.new("RGBA", (120, 120))
    ImageDraw.Draw(g).ellipse((30, 30, 90, 90), fill=col + (int(200 * k),))
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(12)), (int(x - 60), int(y - 60)))
    ph = (T * 1.2) % 1.0
    cap.ring(im, x, y, 16 + 46 * ph, col, 220 * (1 - ph) * k, 5, 1.0)
    d = ImageDraw.Draw(im)
    r = 13 * ease_out_back(k, 2.4)
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255), outline=INK + (255,), width=4)
    d.ellipse((x - r * 0.45, y - r * 0.45, x + r * 0.45, y + r * 0.45), fill=col + (255,))


def draw_trail(im, X, Y, vis):
    """The flight path so far: a glowing gold line with a white core."""
    pts = [(float(x), float(y)) for x, y, v in zip(X, Y, vis) if v]
    if len(pts) < 2:
        return
    glow = Image.new("RGBA", (W // 2, H // 2))
    ImageDraw.Draw(glow).line([(x / 2, y / 2) for x, y in pts], fill=TRAIL + (230,), width=12, joint="curve")
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(5)).resize((W, H), Image.BILINEAR))
    d = ImageDraw.Draw(im)
    d.line(pts, fill=INK + (255,), width=13, joint="curve")
    d.line(pts, fill=TRAIL + (255,), width=8, joint="curve")
    d.line(pts, fill=(255, 255, 255, 255), width=3, joint="curve")


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier = idx, ui, r["tier"]
        tier = r["tier"]
        world, borders = ui["world"], ui["borders"]
        name, sflag, home, lon, lat = r["start"]
        self.d = r["d"]
        code, s_hit = borders.first_hit(lon, lat, self.d, home)
        assert code == r["ans"], f"round {idx}: the first country is {code}, not {r['ans']}"
        self.ans = [o[2] for o in r["opts"]].index(code)
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"Due {DIRS[self.d][0].lower()} from {r['spoken']}!"
        if self.first:
            line = f"{HOOK_LINE} Fly due south from {r['spoken']}. Which country do you hit first?"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.4)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B                       # take-off
        self.flight = FLIGHT_BEATS * B
        self.hit = self.reveal + self.flight             # the crash: the answer
        self.dur = self.hit + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        # the route, sampled
        n = 400
        s = np.linspace(0, s_hit, n)
        rl, rb = route(lon, lat, self.d, s)
        self.path = G.unit(rl, rb)
        self.start = self.path[0]
        self.hit_pt = self.path[-1]
        self.opt_pts = [G.unit(o[3], o[4]) for o in r["opts"]]
        # cameras: the question, the flight, after the crash
        pts = np.array([self.start, self.hit_pt] + self.opt_pts)
        mid = pts.sum(0)
        mid /= np.linalg.norm(mid)
        self.view = self.fit(pts, mid, 300, 195, 340, 9000)
        self.cam = StillCam(self.view, self.reveal) if self.first else \
            mm.Camera(prev_view, self.view, self.fly, self.reveal)
        self.dive = r.get("dive")
        if self.dive:
            more = G.unit(*[float(v) for v in route(lon, lat, self.d, s_hit * 2 + 0.3)])
            fv = self.fit(np.array([self.start, more]), self.start, 300, 240, 340, self.dive)
            self.fview = (fv[0], self.dive)
        else:
            c0_, R0_, _ = self.cam.at(self.reveal - 1e-3)
            self.fview = (c0_, R0_)
        self.rview = (G.slerp(self.fview[0], self.hit_pt, 0.3), self.fview[1] * 1.12)
        self.end_view = (self.rview[0], self.rview[1] * 1.04)
        # the country that gets hit
        ci = world.codes.index(code)
        self.ans_rings = [world.P[world.starts[i]:world.starts[i] + world.lens[i]]
                          for i in np.nonzero(world.owner == ci)[0]]
        # pictures
        self.flags = [ui["flag"](o[1]) for o in r["opts"]]
        self.start_tag = bq.name_tag(name, ui["flag"](sflag), START_COL, 40)
        self.tags = [bq.name_tag(o[0], self.flags[j], OPT_COLS[j], 38) for j, o in enumerate(r["opts"])]
        self.tag_off = bq.name_tag(r["opts"][1 - self.ans][0], self.flags[1 - self.ans].convert("LA").convert("RGBA"),
                                   OFF_COL, 38)
        self.hit_tag = bq.name_tag(r["opts"][self.ans][0], self.flags[self.ans], GREEN, 48)
        self.km_tag = pill(f"{r['km']} km", "✈️", GOLD, INK, 46)
        self.btn = [ow.flag_button(o[0], self.flags[j], OPT_COLS[j]) for j, o in enumerate(r["opts"])]
        self.btn_ok = ow.flag_button(r["opts"][self.ans][0], self.flags[self.ans], rc.YES_COL, "✅")
        self.btn_off = ow.flag_button(r["opts"][1 - self.ans][0],
                                      self.flags[1 - self.ans].convert("LA").convert("RGBA"), rc.OFF_COL)
        self.plane = emoji("✈️", 140)
        self.boom = emoji("💥", 230)
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(r["sticker"], 130)
        self.card = question_card(self.d)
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
        self.pin_at = -1.0 if self.first else self.fly - 0.4          # round 1: all there on frame one
        self.tag_at = [-1.0, -1.0] if self.first else [self.fly - 0.25, self.fly - 0.1]
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        self.t_tags = 0.3
        self.t_fact = 0.9
        # sounds
        if not self.first:
            self.sounds.append((0.0, mv.sfx_whoosh(0.5), 0.8))
        if not self.first:
            self.sounds += [(self.pin_at + 0.05, mv.sfx_pop(), 0.8), (self.pin_at + 0.05, mq.sfx_pling(), 0.35)]
            for at in self.tag_at:
                self.sounds.append((at + 0.05, mv.sfx_pop(), 0.6))
        for at in self.btn_at:
            self.sounds.append((at + 0.1, mv.sfx_click(), 0.45))
        for j, b in enumerate(self.count_beats):
            self.sounds += [(b * B, mq.sfx_tock(high=j == 2), 1.0), (b * B, mv.sfx_click(), 0.5)]
            if self.danger:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        self.sounds.append((self.reveal - 1.2 * B, mv.sfx_riser(1.2 * B), 0.6))
        self.sounds += [(self.reveal, mv.sfx_whoosh(0.5), 0.9), (self.reveal, sfx_jet(self.flight), 0.9)]
        h0 = self.hit
        self.sounds += [(h0, mq.sfx_boom(), 1.0), (h0, mv.sfx_ding(), 1.0), (h0 + 0.02, mq.sfx_glitch(), 0.4),
                        (h0 + 0.05, mq.sfx_pling(), 0.6), (h0 + self.t_tags, mv.sfx_pop(), 0.8),
                        (h0 + self.t_tags + 0.12, mv.sfx_pop(), 0.6)]
        if not self.last:
            self.sounds.append((self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6))
        if tts:
            v_a = tts.say(r["said"], speed=1.12)
            self.voices.append((0.12, v_q))
            self.voices.append((self.hit + 0.08, v_a))
            if self.cta:
                self.cta_at = max(self.cta_at, 0.08 + len(v_a) / SR + 0.2)
                self.voices.append((self.hit + self.cta_at, tts.say(mc.CTA_LINE, speed=1.12)))
        if self.cta:
            self.cta_card = rounded_card(820, 196, 98, INK + (238,), outline=PINK + (255,), width=6)
            paste_center(self.cta_card, rtext(f"GOT {idx}/{idx} SO FAR?", 52, fill=GOLD, stroke=5), 490, 64)
            paste_center(self.cta_card, rtext("LIKE THIS VIDEO!", 64, stroke=6), 490, 132)
            self.thumb = emoji("👍", 132)
            ca_ = self.hit + self.cta_at
            self.sounds += [(ca_, mv.sfx_pop(), 0.9), (ca_ + 0.02, mq.sfx_pling(), 0.5),
                            (ca_ + 0.45, mv.sfx_click(), 0.8)]
        rr = random.Random(idx * 43)
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1250, -400), rr.randint(12, 24), rr.choice(CONF_COLS),
                      rr.uniform(0, 3)) for _ in range(60)]
        rr = random.Random(idx * 71)
        self.debris = [(math.cos(a) * v, math.sin(a) * v, rr.choice(CONF_COLS[:5]), rr.uniform(8, 16))
                       for a, v in ((rr.uniform(0, 2 * math.pi), rr.uniform(300, 760)) for _ in range(40))]

    @staticmethod
    def fit(pts, c, wx, wy, lo, hi):
        c_, R_ = ow.fit_view(pts, c, wx, wy, lo, hi)
        up_ = G.frame_axes(c_)[1]
        c_ = c_ + (VIEW_DROP / R_) * up_
        return c_ / np.linalg.norm(c_), R_

    def camera(self, t):
        rv = t - self.reveal
        if rv <= 0:
            return self.cam.at(t)
        c0, R0, _ = self.cam.at(self.reveal - 1e-3)
        c1, R1 = self.fview
        if rv <= self.flight:
            e = ease_in_out(clamp(rv / (self.flight * (0.5 if self.dive else 1.0))))
            return G.slerp(c0, c1, e), logerp(R0, R1, e), 0.0
        c2, R2 = self.rview
        e = ease_in_out(clamp((rv - self.flight - 0.05) / REVEAL_FLY))
        R = logerp(R1, R2, e) * (1 + 0.04 * ease_in_out(clamp((rv - self.flight - 0.05 - REVEAL_FLY) / 2.5)))
        return G.slerp(c1, c2, e), R, 0.0

    def progress(self, t):
        """How far along the route the plane is (0 before take-off, 1 at the crash)."""
        rv = t - self.reveal
        if rv <= 0:
            return 0.0
        wait = 0.5 * self.flight if self.dive else 0.0
        return ease_in_cubic(clamp((rv - wait) / (self.flight - wait))) * 0.35 + \
            ease_in_out(clamp((rv - wait) / (self.flight - wait))) * 0.65

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        rh = t - self.hit
        ui = self.ui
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
        im.alpha_composite(ui["shade"])
        if self.danger and 0 < t < self.hit:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rh > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rh / 0.45), self.idx, GC))
            fa = 0.85 * ease_out_cubic(clamp(rh / 0.3))
            ow.flag_fill(im, ow.ring_polys(self.ans_rings, c, R), self.flags[self.ans], fa, glow_col=TRAIL, ew=5)
        X, Y, dep = bq.project_pts(self.path, c, R)
        vis = dep > 0.02
        sx, sy, s_vis = float(X[0]), float(Y[0]), bool(vis[0])
        hx, hy, h_vis = float(X[-1]), float(Y[-1]), bool(vis[-1])
        p = self.progress(t)
        n = len(self.path)
        k = int(round(p * (n - 1)))
        if p > 0:
            draw_trail(im, X[:k + 1], Y[:k + 1], vis[:k + 1])
        kp = clamp((t - self.pin_at) / 0.25)
        if s_vis:
            draw_pin(im, sx, sy, GOLD, kp, T)
        # the plane: waiting on the city (bobbing, with chevrons showing the way), then flying
        if rh < 0 and kp > 0:
            j = min(k, n - 2)
            px, py = float(X[k]), float(Y[k])
            j2 = min(j + 3, n - 1)
            dx, dy = float(X[j2] - X[j]), float(Y[j2] - Y[j])
            if math.hypot(dx, dy) < 1e-6:
                dx, dy = math.cos(math.radians(DIRS[self.d][1])), -math.sin(math.radians(DIRS[self.d][1]))
            ln = math.hypot(dx, dy)
            ux, uy = dx / ln, dy / ln
            if rv <= 0:
                for m in range(3):                          # chevrons
                    ph = ((T * 1.6) - m * 0.22) % 1.0
                    a = int(255 * kp * (1 - abs(ph - 0.5) * 1.6))
                    if a > 10:
                        cx_, cy_ = px + ux * (112 + 34 * m), py + uy * (112 + 34 * m)
                        nx, ny = -uy, ux
                        tri = [(cx_ + ux * 14, cy_ + uy * 14), (cx_ - ux * 8 + nx * 16, cy_ - uy * 8 + ny * 16),
                               (cx_ - ux * 8 - nx * 16, cy_ - uy * 8 - ny * 16)]
                        ImageDraw.Draw(im).polygon(tri, fill=TRAIL + (a,), outline=INK + (a,))
            bob = 5 * math.sin(T * 6) if rv <= 0 else 0
            sc = ease_out_back(kp, 2.0) * (1 + (0.25 * math.sin(math.pi * p) if rv > 0 else 0))
            ang = math.degrees(math.atan2(-uy, ux)) - 45
            pl = scaled(self.plane, max(0.01, sc)).rotate(ang, Image.BICUBIC, expand=True)
            sh = Image.new("RGBA", pl.size)
            sh.putalpha(pl.getchannel("A").point(lambda v: v * 0.45))
            lead = 34 * (1 - p)                              # the tail on the city, the nose pointing the way
            paste_center(im, sh.filter(ImageFilter.GaussianBlur(4)), px + ux * lead + 10, py + uy * lead + 16 + bob)
            paste_center(im, pl, px + ux * lead, py + uy * lead - 6 + bob)
        # the crash
        if 0 <= rh < 0.7 and h_vis:
            for m in range(3):
                kr = clamp((rh - m * 0.08) / 0.5)
                if kr > 0:
                    cap.ring(im, hx, hy, 30 + 260 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else TRAIL,
                             255 * (1 - kr), 10 - 2 * m, 1.0)
            tb = rh
            d = ImageDraw.Draw(im)
            for vx, vy, col, sz in self.debris:
                dr = (1 - math.exp(-tb * 4)) / 4
                qx, qy = hx + vx * dr, hy + vy * dr + 400 * tb * tb
                a = int(255 * (1 - tb / 0.7))
                d.rectangle((qx - sz / 2, qy - sz / 2, qx + sz / 2, qy + sz / 2), fill=col + (a,))
            bs = ease_out_back(clamp(rh / 0.15), 2.5) * (1 - ease_in_cubic(clamp((rh - 0.3) / 0.35)))
            if bs > 0.01:
                paste_center(im, scaled(self.boom, bs).rotate(12 * math.sin(rh * 20), Image.BICUBIC, expand=True),
                             hx, hy)
        # the tags: the start city, the two options; after the crash the answer and the distance
        items = []
        if s_vis and kp > 0:
            sy_tag = sy + 60 if self.d == "N" else sy - 58
            items.append((self.start_tag, sx, sy_tag, kp, False))
        X2, Y2, dep2 = bq.project_pts(np.array(self.opt_pts), c, R)
        for j in range(2):
            ko = clamp((t - self.tag_at[j]) / 0.25)
            on = dep2[j] > 0.02 and -60 < X2[j] < W + 60 and CARD_Y < Y2[j] < BTN_Y
            if on and ko > 0:
                if rh < self.t_tags:
                    items.append((self.tags[j], float(X2[j]), float(Y2[j]), ko, False))
                elif j != self.ans:
                    items.append((self.tag_off, float(X2[j]), float(Y2[j]), 1.0, False))
        if rh > self.t_tags and h_vis:
            ka = clamp((rh - self.t_tags) / 0.25)
            off = 70 if self.d in "NS" else 0
            above = self.d != "S"
            items.append((self.hit_tag, hx + (off if self.d == "S" else 0), hy + (-82 if above else 82), ka, True))
            m = max(1, (n - 1) // 2)
            mx_, my_ = float(X[m]), float(Y[m])
            ex, ey = float(X[min(m + 2, n - 1)] - X[m - 1]), float(Y[min(m + 2, n - 1)] - Y[m - 1])
            if math.hypot(ex, ey) < 1:                       # the trail is too short to see: next to the city
                ex, ey = (0.0, 1.0) if self.d in "NS" else (1.0, 0.0)
            el = math.hypot(ex, ey)
            nx, ny = -ey / el, ex / el
            if abs(nx) > abs(ny):                            # beside a north-south trail, on the roomier side
                side = 1 if (mx_ < W / 2) == (nx > 0) else -1
                kx, ky = mx_ + side * nx * (self.km_tag.width / 2 + 40), my_ + side * ny * 40
            else:                                            # under an east-west trail
                side = 1 if ny > 0 else -1
                kx, ky = mx_ + side * nx * 40, my_ + side * ny * (self.km_tag.height / 2 + 30)
            if vis[m]:
                items.append((self.km_tag, kx, ky, clamp((rh - self.t_tags - 0.12) / 0.25), True))
        placed = bq.place_tags([(tg, a, b_) for tg, a, b_, _, _ in items])
        late = []                                            # the answer tags go on top of the confetti
        for (tg, _, _, kk, top), (qx, qy) in zip(items, placed):
            s = ease_out_back(kk, 2.2) * (1 + 0.03 * beat_pulse(T))
            if s > 0.01:
                if top:
                    late.append((scaled(tg, s), qx, qy))
                else:
                    paste_center(im, scaled(tg, s), qx, qy)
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
            nk = self.idx if rh > 0 else self.idx - 1
            if nk > 0:
                sc = 1 + 0.5 * (1 - ease_out_cubic(rh / 0.25)) if 0 < rh < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc), x1 - stk.width / 2 + 10, 288)
        kc = 1.0 if self.first else ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if card and kc > 0.01:
            paste_center(im, scaled(self.card, kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y + 10)
        cta_on = self.cta and rh > self.cta_at
        for j in range(2):
            gx = BTN_X[j]
            kin = 1.0 if self.first else ease_out_back(clamp((t - self.btn_at[j]) / 0.3), 1.8)
            if kin <= 0.01:
                continue
            if rh <= 0:
                s = kin
                for jj, b in enumerate(self.count_beats):
                    tb = t - b * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        s *= 1 + 0.08 * (1 - ease_out_cubic(tb / 0.3))
                if rv > 0:                                   # the plane is in the air: the buttons tremble
                    s *= 1 + 0.03 * math.sin(rv * 60 + j * 2)
                paste_center(im, scaled(self.btn[j], s), gx, BTN_Y)
            elif j == self.ans:
                k2 = ease_out_cubic(clamp(rh / 0.3))
                px = gx + (W / 2 - gx) * k2
                s = 1 + 0.18 * ease_out_back(clamp(rh / 0.3), 2.0) + 0.02 * beat_pulse(T)
                bs = ui["burst"].rotate(rh * 50, Image.BICUBIC)
                paste_center(im, scaled(bs, 0.9), px, BTN_Y, 0.85 * clamp(rh / 0.15))
                paste_center(im, scaled(self.btn_ok, s), px, BTN_Y)
            else:
                if rh < 0.25:
                    paste_center(im, self.btn_off, gx + 12 * math.sin(rh * 70), BTN_Y)
                else:
                    tf = rh - 0.25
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
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y - 40,
                             a * 0.9)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.12 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if rh > 0:
            tc = rh - 0.3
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
            sk = ease_out_back((rh - self.t_fact - 0.2) / 0.25, 2.2)
            if sk > 0.01:
                paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rh * 7), Image.BICUBIC, expand=True),
                             962, BTN_Y - 24)
            fk = ease_out_back((rh - self.t_fact) / 0.3)
            if fk > 0.01 and not cta_on:
                paste_center(im, scaled(self.fact, fk), W / 2, FACT_Y)
            fl = 1 - clamp(rh / 0.14)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(190 * fl))))
            im = shake(im, 30 * (1 - rh / 0.35) if rh < 0.35 else 0, t)
            if rh < 0.18:
                im = rgb_split(im, 16 * (1 - rh / 0.18))
        elif rv > 0:                                         # in the air: a little shake that builds
            im = shake(im, 6 * clamp(rv / self.flight), t)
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
            ct = rh - self.cta_at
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
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "flag": flag, "world": world,
          "borders": Borders()}
    rounds, view, prev = [], (G.unit(-20, 40), 520.0), ROUNDS[0]["tier"]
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
    r = scenes[4]                                            # Los Angeles, due east
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(rtext("FLY STRAIGHT", 116, stroke=11), emoji("✈️", 108), gap=14), 1000)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 245)
    paste_center(im, mx.fit(rtext("WHO DO YOU HIT FIRST?", 104, fill=GOLD, stroke=11), 1020)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 390)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_straightline_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    scenes, starts, total, ui = build(a.voice)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        print(f"  {sc.idx}: start {sc.t0:5.2f}  take-off {sc.t0 + sc.reveal:5.2f}  crash {sc.t0 + sc.hit:5.2f}  "
              f"R {sc.view[1]:5.0f}  answer {ROUNDS[sc.idx - 1]['opts'][sc.ans][0]}")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "straightline_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"sl_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_straightline")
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
