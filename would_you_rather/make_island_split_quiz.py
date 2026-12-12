#!/usr/bin/env python3
""""ONE ISLAND, TWO COUNTRIES: WHO SHARES THIS ISLAND?" Short (1080x1920): 7 islands. No intro, no ending.

Each round the globe flies to an island that is split between countries. The part we know is filled with its
flag and tagged (IRELAND, HAITI, ...); the other part is grey with a pulsing "?". The card asks "WHO SHARES THIS
ISLAND?" and the two buttons are the options. On the drop the island splits along the border (which flashes
gold), the grey part fills with the right flag, the island's name pops up, the right button flies to the middle
and the other greys and falls. The traps: Indonesia comes back three times with a different partner, Borneo is
split three ways, and tiny Saint Martin is half French, half Dutch (with British Anguilla right next to it).
Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3.

The island is found from the borders (Natural Earth 1:50m): the land around a point inside it, grown through
the pieces of the named countries that touch it, and the script stops if a named country has no piece of it.
Flags: public domain. Engine from make_straightline_quiz.py.

    python3 make_island_split_quiz.py
    python3 make_island_split_quiz.py --stills 1,4.5,9
    python3 make_island_split_quiz.py --cover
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
VIEW_DROP = 55                                          # px the island sits below the globe centre, clear of the 3-2-1
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN = rc.GREEN
OPT_COLS = mx.OPT_COLS
OFF_COL = (88, 88, 116)
KNOWN_COL = (74, 46, 150)
MYSTERY = (120, 120, 140)
CONF_COLS = [(255, 70, 150), (255, 214, 60), (70, 225, 255), (120, 255, 140), (255, 140, 40), (200, 120, 255),
             (255, 255, 255)]

# the countries we show (name, flag, Natural Earth code), the answer, the wrong option, a point inside the
# island (lon, lat) and how far (degrees) to look for its pieces, the island's name, tier, fact, emoji,
# spoken names of the known countries, spoken answer, sticker
ROUNDS = [
    dict(known=(("IRELAND", "IE", "IRL"),), ans=("UNITED KINGDOM", "GB", "GBR"), wrong=("ICELAND", "IS", "ISL"),
         at=(-7.5, 53.4), rad=3, island="IRELAND", tier="EASY", fact="Northern Ireland is part of the UK",
         femoji="☘️", spoken="Ireland", said="The U.K.! Northern Ireland!", sticker="😎"),
    dict(known=(("HAITI", "HT", "HTI"),), ans=("DOMINICAN REP.", "DO", "DOM"), wrong=("CUBA", "CU", "CUB"),
         at=(-71.0, 19.0), rad=4, island="HISPANIOLA", tier="EASY", fact="French in Haiti, Spanish in the DR",
         femoji="🗣️", spoken="Haiti", said="The Dominican Republic!", sticker="🔥"),
    dict(known=(("INDONESIA", "ID", "IDN"),), ans=("PAPUA NEW GUINEA", "PG", "PNG"),
         wrong=("AUSTRALIA", "AU", "AUS"), at=(142.0, -5.5), rad=9, island="NEW GUINEA", tier="MEDIUM",
         fact="the 2nd biggest island on Earth", femoji="🥈", spoken="Indonesia", said="Papua New Guinea!",
         sticker="🤯"),
    dict(known=(("CHILE", "CL", "CHL"),), ans=("ARGENTINA", "AR", "ARG"), wrong=("BRAZIL", "BR", "BRA"),
         at=(-68.5, -54.0), rad=3, island="TIERRA DEL FUEGO", tier="MEDIUM", fact="its name means 'Land of Fire'",
         femoji="🔥", spoken="Chile", said="Argentina! The Land of Fire!", sticker="😳"),
    dict(known=(("MALAYSIA", "MY", "MYS"), ("INDONESIA", "ID", "IDN")), ans=("BRUNEI", "BN", "BRN"),
         wrong=("SINGAPORE", "SG", "SGP"), at=(114.0, 1.0), rad=8, island="BORNEO", tier="HARD",
         fact="the only island split between 3 countries", femoji="🤯", spoken="Malaysia, Indonesia",
         said="Brunei! Three countries, one island!", sticker="😱"),
    dict(known=(("INDONESIA", "ID", "IDN"),), ans=("EAST TIMOR", "TL", "TLS"),
         wrong=("PAPUA NEW GUINEA", "PG", "PNG"), at=(125.5, -9.0), rad=2, island="TIMOR", tier="INSANE",
         fact="East Timor became independent in 2002", femoji="🎉", spoken="Indonesia", said="East Timor!",
         sticker="💀"),
    dict(known=(("FRANCE", "FR", "MAF"),), ans=("NETHERLANDS", "NL", "SXM"), wrong=("UNITED KINGDOM", "GB", "GBR"),
         at=(-63.06, 18.08), rad=0.3, island="SAINT MARTIN", tier="IMPOSSIBLE", max_R=170000,
         fact="smallest inhabited island with 2 countries", femoji="🤏", spoken="France",
         said="The Netherlands! Half French, half Dutch!", sticker="👑"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


def load_borders():
    d = json.load(open(G.DATA))
    return {f["properties"]["ADM0_A3"]: shape(f["geometry"]) for f in d["features"]}


def pieces(g):
    return list(g.geoms) if g.geom_type == "MultiPolygon" else [g]


class Island:
    """The pieces of an island: start from the land under `at`, add the named countries' pieces that touch."""

    def __init__(self, feats, codes, at, rad):
        pt = Point(*at)
        cand = [(c, p) for c in codes for p in pieces(feats[c]) if p.distance(pt) < rad]
        seed = [i for i, (_, p) in enumerate(cand) if p.contains(pt)]
        assert seed, f"{at} is not on land"
        comp, grew = {seed[0]}, True
        while grew:
            grew = False
            for i, (_, p) in enumerate(cand):
                if i not in comp and any(p.distance(cand[j][1]) < 0.005 for j in comp):
                    comp.add(i)
                    grew = True
        self.parts = {c: [cand[i][1] for i in sorted(comp) if cand[i][0] == c] for c in codes}
        for c in codes:
            assert self.parts[c], f"{c} has no piece of the island at {at}"
        self.union = {c: unary_union(ps) for c, ps in self.parts.items()}

    def rings(self, code):
        return [G.unit(*np.array(p.exterior.coords).T) for p in self.parts[code]]

    def label(self, code):
        big = max(self.parts[code], key=lambda p: p.area)
        q = polylabel(big, tolerance=0.002)
        return G.unit(q.x, q.y)

    def border(self, known, code):
        """The border between the answer's piece and the known pieces, as lines of unit vectors."""
        near = unary_union([self.union[k] for k in known]).buffer(0.02)
        ln = self.union[code].boundary.intersection(near)
        lines = list(ln.geoms) if hasattr(ln, "geoms") else [ln]
        return [G.unit(*np.array(li.coords).T) for li in lines if li.geom_type == "LineString" and len(li.coords) > 1]

    def all_points(self):
        return np.concatenate([r for c in self.parts for r in self.rings(c)])


def pill(text, emo, bg, fg, size=46):
    body = join(emoji(emo, size - 2), rtext(text, size, fill=fg, stroke=0 if fg == INK else 6), gap=10)
    card = rounded_card(body.width + 40, body.height + 16, (body.height + 16) // 2, bg + (250,),
                        outline=(255, 255, 255, 255), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def question_card():
    a = rtext("WHO SHARES", 74, stroke=8)
    b = join(rtext("THIS ISLAND?", 96, fill=GOLD, stroke=9), emoji("🏝️", 88), gap=12)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 24, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 14 + a.height + b.height / 2)
    return mx.fit(card, 1000)


def mystery_bubble(size=104):
    k = 3
    s = size * k
    im = Image.new("RGBA", (s, s))
    d = ImageDraw.Draw(im)
    d.ellipse((6 * k, 6 * k, s - 6 * k, s - 6 * k), fill=INK + (240,), outline=(255, 255, 255, 255), width=6 * k)
    im = im.resize((size, size), Image.LANCZOS)
    paste_center(im, rtext("?", int(size * 0.72), fill=GOLD, stroke=6), size / 2, size / 2 + 2)
    return im


def draw_lines(im, lines_xy, col, width, glow_a):
    """Border lines (lists of screen points) with a glow."""
    if not lines_xy:
        return
    if glow_a > 0:
        g = Image.new("RGBA", (W // 2, H // 2))
        gd = ImageDraw.Draw(g)
        for pts in lines_xy:
            gd.line([(x / 2, y / 2) for x, y in pts], fill=col + (int(255 * glow_a),), width=max(2, width), joint="curve")
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BILINEAR))
    d = ImageDraw.Draw(im)
    for pts in lines_xy:
        d.line(pts, fill=INK + (255,), width=width + 5, joint="curve")
        d.line(pts, fill=col + (255,), width=width, joint="curve")


def shift_polys(polys, dx, dy):
    return [[(x + dx, y + dy) for x, y in p] for p in polys]


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier = idx, ui, r["tier"]
        tier = r["tier"]
        known_codes = [k[2] for k in r["known"]]
        acode = r["ans"][2]
        self.isl = Island(ui["feats"], known_codes + [acode], r["at"], r["rad"])
        self.known_codes, self.acode = known_codes, acode
        self.ans = random.Random(idx * 5).randint(0, 1)     # which button is right
        self.opts = [r["ans"], r["wrong"]] if self.ans == 0 else [r["wrong"], r["ans"]]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"{r['spoken']}, and who?"
        if self.first:
            line = f"{HOOK_LINE} Who shares this island? {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.4)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        # geometry
        self.known_rings = {k: self.isl.rings(k) for k in known_codes}
        self.ans_rings = self.isl.rings(acode)
        self.border = self.isl.border(known_codes, acode)
        self.known_lbl = [self.isl.label(k) for k in known_codes]
        self.ans_lbl = self.isl.label(acode)
        pts = self.isl_pts = self.isl.all_points()
        mid = pts.mean(0)
        mid /= np.linalg.norm(mid)
        c_, R_ = ow.fit_view(pts, mid, 380, 290, 340, r.get("max_R", 200000))
        up_ = G.frame_axes(c_)[1]
        c_ = c_ + (VIEW_DROP / R_) * up_
        self.view = (c_ / np.linalg.norm(c_), R_)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal) if prev_view is not None else None
        self.end_view = (self.view[0], self.view[1] * 1.12)
        # pictures
        flag = ui["flag"]
        self.known_flags = [flag(k[1]) for k in r["known"]]
        self.ans_flag = flag(r["ans"][1])
        self.known_tags = [bq.name_tag(k[0], flag(k[1]), KNOWN_COL, 40) for k in r["known"]]
        self.ans_tag = bq.name_tag(r["ans"][0], self.ans_flag, GREEN, 46)
        self.island_tag = pill(r["island"], "🏝️", GOLD, INK, 46)
        self.bubble = mystery_bubble()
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
        self.show_at = -1.0 if self.first else self.fly - 0.45      # round 1: all there on frame one
        self.tag_at = -1.0 if self.first else self.fly - 0.2
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        self.t_tags = 0.35
        self.t_fact = 1.25
        # sounds
        if not self.first:
            self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.8), (self.show_at + 0.05, mq.sfx_pling(), 0.4),
                            (self.tag_at + 0.05, mv.sfx_pop(), 0.8)]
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
                        (rv0 + 0.05, mq.sfx_pling(), 0.6), (rv0 + self.t_tags, mv.sfx_pop(), 0.8),
                        (rv0 + self.t_tags + 0.15, mv.sfx_pop(), 0.6)]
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

    def camera(self, t):
        if self.cam is None:                                 # round 1: no fly-in, so frame one is sharp
            c, R = self.view
            return c, R * (1 + 0.07 * clamp(t / self.reveal)), 0.0
        rv = t - self.reveal
        if rv <= 0:
            return self.cam.at(t)
        c0, R0, _ = self.cam.at(self.reveal - 1e-3)
        return c0, R0 * (1 + 0.05 * ease_in_out(clamp(rv / 2.5))), 0.0

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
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
        ks = clamp((t - self.show_at) / 0.3)
        if ks > 0:                                           # dim the world, light up the island
            im.alpha_composite(Image.new("RGBA", (W, H), (6, 4, 30, int(120 * ks))))
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        known_polys = {k: ow.ring_polys(rs, c, R) for k, rs in self.known_rings.items()}
        ans_polys = ow.ring_polys(self.ans_rings, c, R)
        # the split: on the drop the answer's piece jumps away from the border and snaps back
        dx = dy = 0.0
        if 0 < rv < 0.6:
            kx, ky, _ = cap.project(self.known_lbl[0], c, R, GC)
            ax, ay, _ = cap.project(self.ans_lbl, c, R, GC)
            L = math.hypot(ax - kx, ay - ky) or 1.0
            amp = 26 * math.sin(math.pi * clamp(rv / 0.6)) * (1 - clamp(rv / 0.6) * 0.3)
            dx, dy = (ax - kx) / L * amp, (ay - ky) / L * amp
        if ks > 0:
            for j, k in enumerate(self.known_codes):
                ow.flag_fill(im, known_polys[k], self.known_flags[j], 0.92 * ks, glow_col=(255, 255, 255), ew=4)
            ap = shift_polys(ans_polys, dx, dy)
            fa = ease_out_cubic(clamp((rv - 0.05) / 0.25)) if rv > 0 else 0.0
            if fa < 1:                                       # the mystery piece: grey, glowing
                lay = Image.new("RGBA", (W, H))
                ld = ImageDraw.Draw(lay)
                pul = 0.5 + 0.5 * math.sin(T * 7)
                for p in ap:
                    if len(p) > 2:
                        ld.polygon(p, fill=MYSTERY + (int(235 * ks * (1 - fa)),))
                        ld.line(p + [p[0]], fill=GOLD + (int((140 + 115 * pul) * ks * (1 - fa)),), width=5)
                im.alpha_composite(lay)
            if fa > 0:
                ow.flag_fill(im, ap, self.ans_flag, 0.92 * fa, glow_col=GOLD, ew=5)
            # the border
            bl = []
            for line in self.border:
                X, Y, dep = bq.project_pts(line, c, R)
                pts = [(float(x), float(y)) for x, y, v in zip(X, Y, dep) if v > 0.02]
                if len(pts) > 1:
                    bl.append(pts)
            if rv > 0:
                draw_lines(im, bl, GOLD, 7, 1.0 - 0.6 * clamp((rv - 0.4) / 0.6))
        # the burst on the answer's piece
        ax, ay, avis = cap.project(self.ans_lbl, c, R, GC)
        if 0 <= rv < 0.7 and avis:
            for m in range(3):
                kr = clamp((rv - m * 0.08) / 0.5)
                if kr > 0:
                    cap.ring(im, ax + dx, ay + dy, 30 + 240 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else GOLD,
                             255 * (1 - kr), 10 - 2 * m, 1.0)
        # tags: the known countries, the "?" (then the answer), the island's name
        items = []                                           # (picture, x, y, alpha, on top of the confetti)
        pulse = 1 + 0.03 * beat_pulse(T)
        kt = clamp((t - self.tag_at) / 0.25)
        IX, IY, idep = bq.project_pts(self.isl_pts, c, R)
        iok = idep > 0.02
        small = iok.any() and float(IX[iok].max() - IX[iok].min()) < 420   # a tiny island: tags beside it
        for j, lb in enumerate(self.known_lbl):
            x, y, v = cap.project(lb, c, R, GC)
            s = ease_out_back(kt, 2.2) * pulse
            if v and s > 0.01:
                tg = scaled(self.known_tags[j], s)
                if small:
                    x = float(IX[iok].min()) - self.known_tags[j].width / 2 - 24
                items.append((tg, x, y, 1.0, False))
        if rv < 0.12 and avis and kt > 0:
            sq = ease_out_back(kt, 2.2) * (1 + 0.08 * math.sin(T * 7)) * (1 + 0.6 * clamp(rv / 0.12))
            if sq > 0.01:
                items.append((scaled(self.bubble, sq), ax, ay, 1.0 - clamp(rv / 0.12), False))
        if rv > self.t_tags and avis:
            s = ease_out_back(clamp((rv - self.t_tags) / 0.25), 2.2) * pulse
            if s > 0.01:
                tx, ty = (W / 2, float(IY[iok].max()) + self.ans_tag.height / 2 + 26) if small else (ax, ay)
                items.append((scaled(self.ans_tag, s), tx, ty, 1.0, True))
        if rv > self.t_tags + 0.15:
            s = ease_out_back(clamp((rv - self.t_tags - 0.15) / 0.25), 2.2) * pulse
            if iok.any() and s > 0.01:
                items.append((scaled(self.island_tag, s), W / 2, float(IY[iok].min()) - 60, 1.0, True))
        placed = bq.place_tags([(tg, a, b_) for tg, a, b_, _, _ in items])
        late = []
        for (tg, _, _, a, top), (qx, qy) in zip(items, placed):
            if top:
                late.append((tg, qx, qy))
            elif a > 0.01:
                paste_center(im, tg, qx, qy, a)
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
          "feats": load_borders()}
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
    r = scenes[1]                                            # Hispaniola: Haiti, and who?
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(rtext("ONE ISLAND", 124, stroke=12), 1000).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 245)
    paste_center(im, mx.fit(join(rtext("TWO COUNTRIES", 112, fill=GOLD, stroke=11), emoji("🏝️", 100), gap=12),
                            1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 390)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_island_split_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    scenes, starts, total, ui = build(a.voice)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        r = ROUNDS[sc.idx - 1]
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  R {sc.view[1]:7.0f}  "
              f"{r['island']}: {', '.join(k[0] for k in r['known'])} + {r['ans'][0]}  (button {sc.ans + 1})")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "island_split_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"is_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_island_split")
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
