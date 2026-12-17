#!/usr/bin/env python3
""""WHICH COUNTRY OWNS THIS ISLAND?" Short (1080x1920): 7 islands. No intro, no ending.

Each round the globe flies to an island, which glows gold with a "?" flag planted on it; the two answers'
countries are tinted in the buttons' colours where they are in view. On the drop the flag flips to the owner's
flag, the camera pulls back and a gold line runs from the island all the way to the country that owns it
(which fills with its flag), the other country greys out, the right button flies to the middle and the other
falls. The traps: Svalbard is Norway's though a Russian island is closer, Åland speaks Swedish but is Finland's,
and Socotra is Yemen's though it is closer to Somalia.
Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3.

Only islands whose owner nobody disputes. The script checks every owner against Natural Earth's sovereignty
field, and the distance facts against the map.
Map: Natural Earth 1:50m (public domain). Flags: public domain. Engine from make_mountain_quiz.py.

    python3 make_island_owner_quiz.py
    python3 make_island_owner_quiz.py --stills 1,4.5,9
    python3 make_island_owner_quiz.py --check
    python3 make_island_owner_quiz.py --cover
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
from shapely.geometry import box, shape  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

import globe as G  # noqa: E402
import make_border_quiz as bq  # noqa: E402
import make_capital_quiz as cap  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_country_quiz as mcq  # noqa: E402
import make_mixup_quiz as mx  # noqa: E402
import make_mountain_quiz as mt  # noqa: E402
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
OFF_COL = (92, 92, 116)
CONF_COLS = [(255, 70, 150), (255, 214, 60), (70, 225, 255), (120, 255, 140), (255, 140, 40), (200, 120, 255),
             (255, 255, 255)]
EARTH_KM = 6371.0
ISLAND_XY = (540, 1040)                                 # where the island sits on screen (below the 3-2-1)
POLE = 104                                              # flagpole height (px)
ISLE_COL = (255, 214, 60)

# the island: name, spoken name, emoji, the Natural Earth country that holds it and the box that picks its pieces
# out (None: the whole feature); the owner (name, flag, code, spoken, Natural Earth sovereign) and the wrong answer
# (name, flag, code, spoken); the view's half-width in km; tier, fact, emoji, spoken answer, sticker; checks for the
# fact: (country code, "lt"/"gt", km) on the shortest distance from the island to that country's biggest piece.
ROUNDS = [
    dict(name="TASMANIA", spoken="Tasmania", em="🏝️", src="AUS", bbox=(143, -44, 149, -39.4),
         ans=("AUSTRALIA", "AU", "AUS", "Australia", "Australia"), wrong=("NEW ZEALAND", "NZ", "NZL", "New Zealand"),
         span=600, tier="EASY", fact="Tasmania is one of Australia's 6 states", femoji="🐾",
         said="Australia! It's an Australian state!", sticker="😎"),
    dict(name="HAWAII", spoken="Hawaii", em="🌺", src="USA", bbox=(-161, 18, -154, 23),
         ans=("USA", "US", "USA", "The U.S.A.", "United States of America"), wrong=("JAPAN", "JP", "JPN", "Japan"),
         span=520, tier="EASY", fact="Hawaii became the 50th US state in 1959", femoji="🌺",
         said="The U.S.A.! The fiftieth state!", sticker="🔥"),
    dict(name="GALÁPAGOS", spoken="The Galapagos", em="🐢", src="ECU", bbox=(-93, -2, -88, 2),
         ans=("ECUADOR", "EC", "ECU", "Ecuador", "Ecuador"), wrong=("PERU", "PE", "PER", "Peru"),
         span=480, tier="MEDIUM", fact="the Galápagos are over 900 km from Ecuador", femoji="🐢",
         said="Ecuador! Not Peru!", sticker="🤯", check=[("ECU", "gt", 900)]),
    dict(name="EASTER ISLAND", spoken="Easter Island", em="🗿", src="CHL", bbox=(-110, -28, -109, -26.5),
         ans=("CHILE", "CL", "CHL", "Chile", "Chile"), wrong=("FRANCE", "FR", "FRA", "France"),
         span=700, tier="MEDIUM", fact="Easter Island is about 3,500 km from Chile", femoji="🗿",
         said="Chile! Thousands of kilometres away!", sticker="😳", check=[("CHL", "gt", 3400), ("CHL", "lt", 3600)]),
    dict(name="SVALBARD", spoken="Svalbard", em="❄️", src="NOR", bbox=(5, 74, 35, 81),
         ans=("NORWAY", "NO", "NOR", "Norway", "Norway"), wrong=("RUSSIA", "RU", "RUS", "Russia"),
         span=640, tier="HARD", fact="there's a Russian mining town on Svalbard", femoji="⛏️",
         said="Norway! Not Russia!", sticker="😱"),
    dict(name="ÅLAND", spoken="Oland", em="🏝️", src="ALD", bbox=None,
         ans=("FINLAND", "FI", "FIN", "Finland", "Finland"), wrong=("SWEDEN", "SE", "SWE", "Sweden"),
         span=170, tier="INSANE", fact="Åland speaks Swedish, but belongs to Finland", femoji="🗣️",
         said="Finland! Even though they speak Swedish!", sticker="💀"),
    dict(name="SOCOTRA", spoken="Socotra", em="🌳", src="YEM", bbox=(53.2, 12.2, 54.6, 12.8),
         ans=("YEMEN", "YE", "YEM", "Yemen", "Yemen"), wrong=("SOMALIA", "SO", "SOM", "Somalia"),
         span=460, tier="IMPOSSIBLE", fact="Socotra is closer to Somalia than to mainland Yemen", femoji="🌳",
         said="Yemen! Even though Somalia is closer!", sticker="👑", check=[("SOM", "closer", "YEM")]),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


def load_features():
    d = json.load(open(G.DATA))
    return {f["properties"]["ADM0_A3"]: (shape(f["geometry"]), f["properties"]) for f in d["features"]}


def pieces(g):
    return mt.pieces(g)


def rings_of(g, min_area=2e-3):
    return [G.unit(*np.array(p.exterior.coords).T) for p in pieces(g) if p.area > min_area]


def min_km(ga, gb):
    """Shortest great-circle distance between the outlines (km), from their vertices."""
    a = np.concatenate([np.array(p.exterior.coords) for p in pieces(ga)])
    b = np.concatenate([np.array(p.exterior.coords) for p in pieces(gb)])
    ua, ub = G.unit(*a.T), G.unit(*b.T)
    best = -1.0
    for k in range(0, len(ua), 400):
        best = max(best, float((ua[k:k + 400] @ ub.T).max()))
    return EARTH_KM * math.acos(min(1.0, best))


def question_card():
    a = rtext("WHICH COUNTRY", 74, stroke=8)
    b = join(rtext("OWNS THIS ISLAND?", 88, fill=GOLD, stroke=9), emoji("🏝️", 84), gap=12)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 24, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 14 + a.height + b.height / 2)
    return mx.fit(card, 1000)


def name_pill(name, em):
    body = join(emoji(em, 44), rtext(name, 46, fill=INK, stroke=0), gap=12)
    card = rounded_card(body.width + 40, body.height + 18, (body.height + 18) // 2, ISLE_COL + (250,),
                        outline=(255, 255, 255, 255), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def arc_points(a, b, n=72):
    return [G.slerp(a, b, k / (n - 1)) for k in range(n)]


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.r = idx, ui, r["tier"], r
        tier = r["tier"]
        feats = ui["feats"]
        # the island, the owner's home and the wrong country (checked against the map)
        g, props = feats[r["src"]]
        assert props["SOVEREIGNT"] == r["ans"][4], f"{r['name']} belongs to {props['SOVEREIGNT']}"
        if r["bbox"] is None:
            isle, home = g, feats[r["ans"][2]][0]
        else:
            bb = box(*r["bbox"])
            isle = unary_union([p for p in pieces(g) if bb.contains(p.representative_point())])
            rest = unary_union([p for p in pieces(g) if not bb.contains(p.representative_point())])
            home = rest if r["src"] == r["ans"][2] else feats[r["ans"][2]][0]
        assert not isle.is_empty, r["name"]
        wrong_g = feats[r["wrong"][2]][0]
        assert not wrong_g.intersects(isle), f"{r['name']} touches {r['wrong'][0]}"
        home_main = max(pieces(home), key=lambda p: p.area)
        wrong_main = max(pieces(wrong_g), key=lambda p: p.area)
        self.d_home, self.d_wrong = min_km(isle, home_main), min_km(isle, wrong_main)
        for code, op, v in r.get("check", []):
            d = self.d_home if code == r["ans"][2] else self.d_wrong
            if op == "gt":
                assert d > v, f"{r['name']}: {code} is {d:.0f} km, not over {v}"
            elif op == "lt":
                assert d < v, f"{r['name']}: {code} is {d:.0f} km, not under {v}"
            else:
                assert self.d_wrong < self.d_home, f"{r['name']}: {code} is not closer than {v}"
        big = max(pieces(isle), key=lambda p: p.area)
        rp = big.representative_point()
        self.pole_p = G.unit(rp.x, rp.y)                    # the flag stands on the biggest piece
        ctr = isle.centroid
        self.isle_c = G.unit(ctr.x, ctr.y)
        self.isle_rings = rings_of(isle, 0.0)
        self.home_rings = rings_of(home)
        self.wrong_rings = rings_of(wrong_g)
        hp = feats[r["ans"][2]][1]
        self.anchor = G.unit(hp["LABEL_X"], hp["LABEL_Y"])  # where the gold line lands
        assert home.contains(shape({"type": "Point", "coordinates": (hp["LABEL_X"], hp["LABEL_Y"])})), r["name"]
        self.arc = arc_points(self.isle_c, self.anchor)
        # buttons and lines
        self.ans = random.Random(idx * 5).randint(0, 1)     # which button is right
        self.opts = [r["ans"], r["wrong"]] if self.ans == 0 else [r["wrong"], r["ans"]]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"{r['spoken']}! {self.opts[0][3]}, or {self.opts[1][3]}?"
        if self.first:
            line = f"{HOOK_LINE} Which country owns this island? {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (5.0 if self.first else 1.8)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        # views: the island at ISLAND_XY, then the pull-back that fits the island and the owner
        R_ = W / 2 * EARTH_KM / r["span"]
        self.view = (mt.view_centre(self.isle_c, R_, r.get("ixy", ISLAND_XY)), R_)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal) if prev_view is not None else None
        pts = np.vstack([np.concatenate(self.isle_rings), self.anchor[None]])
        mid = self.isle_c + self.anchor
        self.far_view = ow.fit_view(pts, mid / np.linalg.norm(mid), 360, 230, 300, R_)
        self.t_pull = (0.12, 1.0)
        # pictures
        flag = ui["flag"]
        self.col = {o[2]: OPT_COLS[j] for j, o in enumerate(self.opts)}
        self.ans_flag = flag(r["ans"][1])
        self.qflag = mt.question_flag()
        self.aflag = mt.boxed_flag(self.ans_flag, 124, 82)
        self.pill = name_pill(r["name"], r["em"])
        self.ans_tag = bq.name_tag(r["ans"][0], self.ans_flag, GREEN, 46)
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
        # timing: round 1 has everything on frame one
        self.show_at = -2.0 if self.first else self.fly - 0.2     # tints and the island
        self.pole_at = self.show_at + 0.3                          # the "?" flag
        self.tag_at = -2.0 if self.first else self.fly + 0.15     # the island's name
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        self.t_line = (0.2, 0.95)                                  # the gold line island -> owner
        self.t_tags = 0.95
        self.t_fact = 1.35
        # sounds
        if not self.first:
            self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.8), (self.show_at + 0.05, mv.sfx_pop(), 0.8),
                            (self.pole_at + 0.05, mq.sfx_pling(), 0.4), (self.tag_at + 0.05, mv.sfx_pop(), 0.7)]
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
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, mv.sfx_ding(), 1.0), (rv0 + 0.02, mq.sfx_glitch(), 0.5),
                        (rv0 + 0.1, mq.sfx_pling(), 0.6), (rv0 + self.t_pull[0], mv.sfx_whoosh(0.8), 0.7),
                        (rv0 + self.t_line[1] - 0.05, mq.sfx_pling(), 0.7), (rv0 + self.t_tags, mv.sfx_pop(), 0.9)]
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
        c_end, R_end, _ = self.camera(self.dur)
        self.end_view = (c_end, R_end)

    def camera(self, t):
        rv = t - self.reveal
        if rv <= 0:
            if self.cam is None:                             # round 1: no fly-in, so frame one is sharp
                c, R = self.view
                return c, R * (1 + 0.07 * clamp(t / self.reveal)), 0.0
            return self.cam.at(t)
        if self.cam is None:
            c0, R0 = self.view[0], self.view[1] * 1.07
        else:
            c0, R0, _ = self.cam.at(self.reveal - 1e-3)
        k = ease_in_out(clamp((rv - self.t_pull[0]) / (self.t_pull[1] - self.t_pull[0])))
        c1, R1 = self.far_view
        c = G.slerp(c0, c1, k)
        R = math.exp(math.log(R0) + (math.log(R1) - math.log(R0)) * k)
        R *= 1 + 0.04 * ease_in_out(clamp((rv - self.t_pull[1]) / 2.5))
        return c, R, 0.35 * math.sin(math.pi * k)

    def draw_island(self, im, c, R, T, rv):
        """The island in gold (pulsing) or, after the drop, in the owner's flag; a ring if it is tiny."""
        polys = ow.ring_polys(self.isle_rings, c, R)
        ks = clamp((self.t - self.show_at) / 0.3)
        x, y, vis = cap.project(self.pole_p, c, R, GC)
        if ks <= 0 or not vis:
            return x, y, vis, polys
        xs = [p[0] for q in polys for p in q] or [x]
        ys = [p[1] for q in polys for p in q] or [y]
        size = max(max(xs) - min(xs), max(ys) - min(ys))
        pulse = 0.5 + 0.5 * beat_pulse(T)
        if size < 60:                                        # tiny: a pulsing ring around it
            for m in range(2):
                rr_ = 46 + 10 * pulse + 18 * m
                cap.ring(im, x, y, rr_, ISLE_COL if m == 0 else (255, 255, 255), 230 * ks * (1 - 0.5 * m), 6 - 2 * m,
                         1.0)
        lay = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(lay)
        for p in polys:
            if len(p) > 2:
                d.line(p + [p[0]], fill=INK + (int(255 * ks),), width=9)
        fa = ease_out_cubic(clamp((rv - 0.08) / 0.25)) if rv > 0 else 0.0
        col = tuple(int(v * (0.85 + 0.15 * pulse)) for v in ISLE_COL)
        for p in polys:
            if len(p) > 2:
                d.polygon(p, fill=col + (int(255 * ks * (1 - fa)),))
            elif p:
                d.ellipse((p[0][0] - 5, p[0][1] - 5, p[0][0] + 5, p[0][1] + 5), fill=col + (255,))
        if size < 8:
            d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=col + (255,), outline=INK + (255,), width=3)
        im.alpha_composite(lay)
        if fa > 0:
            ow.flag_fill(im, [p for p in polys if len(p) > 2], self.ans_flag, fa, glow_col=GOLD, ew=3)
        return x, y, vis, polys

    def draw_pole(self, im, x, y, T, rv):
        kp = clamp((self.t - self.pole_at) / 0.25)
        if kp <= 0:
            return None
        ph_ = POLE * ease_out_cubic(kp)
        d = ImageDraw.Draw(im)
        d.line([(x, y + 4), (x, y - ph_)], fill=INK + (255,), width=10)
        d.line([(x, y + 2), (x, y - ph_)], fill=(250, 250, 255, 255), width=4)
        d.ellipse((x - 9, y - ph_ - 9, x + 9, y - ph_ + 9), fill=GOLD + (255,), outline=INK + (255,), width=3)
        if rv > 0.1:
            fl = self.aflag
            s = ease_out_back(clamp((rv - 0.1) / 0.18), 2.2)
        else:
            fl = self.qflag
            s = ease_out_back(kp, 1.8) * (abs(math.cos(math.pi * rv / 0.2)) if rv > 0 else 1.0)
        wf = mt.wave(fl, T)
        if s > 0.02:
            sw = max(2, int(wf.width * s))
            wf = wf.resize((sw, wf.height), Image.BILINEAR)
            im.alpha_composite(wf, (int(x + 3), int(y - ph_ + 2)))
        return y - ph_

    def draw_line(self, im, c, R, rv):
        """The gold line from the island to the owner, drawn as it grows; returns where its head is."""
        k = clamp((rv - self.t_line[0]) / (self.t_line[1] - self.t_line[0]))
        if k <= 0:
            return None
        k = ease_in_out(k)
        n = max(2, int(round(k * (len(self.arc) - 1))) + 1)
        pts = []
        for p in self.arc[:n]:
            x, y, v = cap.project(p, c, R, GC)
            if v:
                pts.append((x, y))
        if len(pts) < 2:
            return None
        d = ImageDraw.Draw(im)
        d.line(pts, fill=INK + (255,), width=14, joint="curve")
        d.line(pts, fill=GOLD + (255,), width=7, joint="curve")
        seg = 6                                               # white dashes running along it
        off = int(self.t * 30) % (2 * seg)
        for i in range(off, len(pts) - 1, 2 * seg):
            d.line(pts[i:i + seg + 1], fill=(255, 255, 255, 255), width=3)
        hx, hy = pts[-1]
        d.ellipse((hx - 14, hy - 14, hx + 14, hy + 14), fill=INK + (255,))
        d.ellipse((hx - 10, hy - 10, hx + 10, hy + 10), fill=GOLD + (255,), outline=(255, 255, 255, 255), width=3)
        return hx, hy

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        self.t = t
        rv = t - self.reveal
        ui = self.ui
        r = self.r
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
        ks = clamp((t - self.show_at) / 0.3)
        if ks > 0:
            im.alpha_composite(Image.new("RGBA", (W, H), (6, 4, 30, int(120 * ks))))
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        acode, wcode = r["ans"][2], r["wrong"][2]
        polys = {acode: ow.ring_polys(self.home_rings, c, R), wcode: ow.ring_polys(self.wrong_rings, c, R)}
        fa = ease_out_cubic(clamp((rv - 0.05) / 0.3)) if rv > 0 else 0.0
        if ks > 0:
            mt.tint(im, [(polys[k], self.col[k]) for k in (acode, wcode)], ks * (1 - fa))
            if fa > 0:
                lay = Image.new("RGBA", (W, H))
                ld = ImageDraw.Draw(lay)
                for p in polys[wcode]:
                    if len(p) > 2:
                        ld.polygon(p, fill=OFF_COL + (int(200 * fa),))
                        ld.line(p + [p[0]], fill=(150, 150, 170, int(220 * fa)), width=3)
                im.alpha_composite(lay)
                ow.flag_fill(im, polys[acode], self.ans_flag, 0.9 * fa, glow_col=GOLD, ew=4)
        head = self.draw_line(im, c, R, rv) if rv > 0 else None
        x, y, vis, _ = self.draw_island(im, c, R, T, rv)
        flag_top = self.draw_pole(im, x, y, T, rv) if vis else None
        if 0 <= rv < 0.7 and vis:                            # the burst on the island
            for m in range(3):
                kr = clamp((rv - m * 0.08) / 0.5)
                if kr > 0:
                    cap.ring(im, x, y, 40 + 260 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else GOLD,
                             255 * (1 - kr), 10 - 2 * m, 1.0)
        if flag_top is not None and 0 <= rv < 0.6:
            for m in range(2):
                kr = clamp((rv - 0.1 - m * 0.08) / 0.45)
                if kr > 0:
                    cap.ring(im, x + 62, flag_top + 40, 20 + 120 * ease_out_cubic(kr), GOLD, 255 * (1 - kr), 8 - 2 * m,
                             1.0)
        ax, ay, av = cap.project(self.anchor, c, R, GC)
        tl = rv - self.t_line[1]
        if av and 0 <= tl < 0.7:                             # rings where the line lands
            for m in range(3):
                kr = clamp((tl - m * 0.08) / 0.5)
                if kr > 0:
                    cap.ring(im, ax, ay, 20 + 170 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else GOLD,
                             255 * (1 - kr), 8 - 2 * m, 1.0)
        # the island's name under it; the owner's tag where the line lands
        kt = clamp((t - self.tag_at) / 0.25)
        pulse = 1 + 0.03 * beat_pulse(T)
        late = []
        if vis and kt > 0:
            s = ease_out_back(kt, 2.2) * pulse
            px = min(max(x, self.pill.width / 2 + 16), W - self.pill.width / 2 - 16)
            py = min(y + r.get("pill_dy", 100), BTN_Y - 150)
            if s > 0.01:
                paste_center(im, scaled(self.pill, s), px, py)
        if av and rv > self.t_tags:
            s = ease_out_back(clamp((rv - self.t_tags) / 0.25), 2.2) * pulse
            if s > 0.01:
                sp = scaled(self.ans_tag, s)
                dx, dy = ax - x, ay - y                      # just past the end of the line
                L = math.hypot(dx, dy) or 1.0
                qx = ax + dx / L * (sp.width / 2 + 24)
                qy = ay + dy / L * (sp.height / 2 + 34)
                if abs(dy) / L > 0.85:                       # a line going up or down: the tag beside its head
                    qx = ax + sp.width / 2 + 30 if ax < W / 2 else ax - sp.width / 2 - 30
                qx = min(max(qx, sp.width / 2 + 16), W - sp.width / 2 - 16)
                qy = min(max(qy, 640), BTN_Y - 150)
                late.append((sp, qx, qy))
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
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "flag": flag, "card": question_card(),
          "feats": load_features()}
    rounds, view, prev = [], None, ROUNDS[0]["tier"]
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
    r = scenes[-1]                                           # Socotra
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(rtext("WHICH COUNTRY", 124, stroke=12), 1000).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 300)
    paste_center(im, mx.fit(join(rtext("OWNS THIS ISLAND?", 112, fill=GOLD, stroke=11), emoji("🏝️", 100), gap=12),
                            1030).rotate(-3, Image.BICUBIC, expand=True), W / 2, 450)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_island_owner_quiz.mp4"))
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
        r = sc.r
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {r['name']} -> {r['ans'][0]} "
              f"({sc.d_home:5.0f} km to its main land; {r['wrong'][0]} {sc.d_wrong:5.0f} km)  "
              f"R {sc.view[1]:5.0f} -> {sc.far_view[1]:5.0f}  (button {sc.ans + 1})")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "island_owner_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"io_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_island_owner")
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
