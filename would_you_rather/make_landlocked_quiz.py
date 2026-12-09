#!/usr/bin/env python3
""""DOES IT TOUCH THE SEA?" Short (1080x1920): landlocked, YES or NO? 7 countries. No intro, no ending.

Each round the globe flies to a country (pink, with a "?"); the card asks "DOES IT TOUCH THE SEA?" and the
buttons are YES / NO. A 3-2-1 runs on the beat (with an extra beat to look for a coast). On the drop the
right button flies to the middle and the country fills with its flag. YES: the camera dives to the coast,
which lights up as a glowing blue line with its length ("20 km of coast"). NO: the border glows red and a
"LANDLOCKED" stamp lands on it. A fun fact pops up. Frame one is round 1 with the hook "ONLY 1% GET #7";
one like call-out after round 3.

The coast is found on the map data (border edges no other country shares); the lengths shown are the
usual published figures (CIA World Factbook), since a 1:50m map rounds tiny coasts off.
Borders: Natural Earth 1:50m (public domain). Flags: public domain. Engine from make_neighbours_count_quiz.py.

    python3 make_landlocked_quiz.py
    python3 make_landlocked_quiz.py --stills 1,4.5,9
    python3 make_landlocked_quiz.py --cover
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
from shapely.ops import polylabel  # noqa: E402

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
REVEAL_FLY = 0.8
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN = rc.GREEN
COL_LIT = (255, 60, 150)
SEA = (70, 225, 255)
RED = (255, 60, 80)
EARTH_KM = 6371.0

ROUNDS = [
    dict(code="CHE", flag="CH", name="SWITZERLAND", say="Switzerland", yes=False, tier="EASY",
         fact="it's surrounded by 5 countries", femoji="🏔️", said="No! Landlocked!", sticker="😎"),
    dict(code="BEL", flag="BE", name="BELGIUM", say="Belgium", yes=True, coast="66 km", tier="EASY",
         fact="a tram runs along its whole coast", femoji="🚋", said="Yes! Sixty-six kilometres of beach!",
         sticker="🔥"),
    dict(code="BOL", flag="BO", name="BOLIVIA", say="Bolivia", yes=False, tier="MEDIUM",
         fact="…but it still has a NAVY!", femoji="⚓", said="No! But it still has a navy!", sticker="🤯"),
    dict(code="ETH", flag="ET", name="ETHIOPIA", say="Ethiopia", yes=False, tier="MEDIUM",
         fact="it lost its coast when Eritrea split off (1993)", femoji="🗺️", said="No! Not since 1993!",
         sticker="😳"),
    dict(code="JOR", flag="JO", name="JORDAN", say="Jordan", yes=True, coast="26 km", tier="HARD",
         fact="its only port is Aqaba, on the Red Sea", femoji="🐠", said="Yes! Twenty-six kilometres!",
         sticker="😱"),
    dict(code="BIH", flag="BA", name="BOSNIA & HERZEGOVINA", say="Bosnia and Herzegovina", yes=True,
         coast="20 km", tier="INSANE", fact="Neum is its only town by the sea", femoji="🏖️",
         said="Yes! Just twenty kilometres!", sticker="💀"),
    dict(code="COD", flag="CD", name="DR CONGO", say="D R Congo", yes=True, coast="37 km", tier="IMPOSSIBLE",
         fact="37 km of coast for 100+ million people", femoji="🤯", said="Yes! Thirty-seven kilometres!",
         sticker="👑"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


class LandTTS(ow.OwnerTTS):
    fixes = ow.OwnerTTS.fixes + [(r"hˈɜːzɪɡˌɑːvɪnə", "hˌɛɹtsəɡoʊvˈiːnə")]   # Herzegovina: hert-seh-go-VEE-na


class Coasts:
    """For every border edge on the map: does another country share it? The ones nobody shares are coast."""

    def __init__(self, world):
        self.w = world
        nxt = np.arange(len(world.P)) + 1
        for s, n in zip(world.starts, world.lens):
            nxt[s + n - 1] = s
        self.nxt = nxt
        mid = world.P + world.P[nxt]
        self.mid = mid / np.linalg.norm(mid, axis=1, keepdims=True)
        self.owner_pt = np.repeat(world.owner, world.lens)
        self.tree = cKDTree(self.mid)

    def runs(self, code):
        """The country's coast as lists of points (runs of consecutive coast edges)."""
        w = self.w
        ci = w.codes.index(code)
        sel = np.nonzero(self.owner_pt == ci)[0]
        hits = self.tree.query_ball_point(self.mid[sel], 0.8 / EARTH_KM)
        ln = np.linalg.norm(w.P[self.nxt[sel]] - w.P[sel], axis=1) * EARTH_KM
        coast = [e for e, hs, L in zip(sel, hits, ln) if L > 0.05 and not any(self.owner_pt[h] != ci for h in hs)]
        runs, cur = [], []
        for e in coast:
            if cur and e != self.nxt[cur[-1]]:
                runs.append(cur)
                cur = []
            cur.append(e)
        if cur:
            runs.append(cur)
        if len(runs) > 1 and self.nxt[runs[-1][-1]] == runs[0][0]:   # a run that wraps round the ring's start
            runs[0] = runs.pop() + runs[0]
        return [np.array([w.P[e] for e in r] + [w.P[self.nxt[r[-1]]]]) for r in runs]


class Land:
    def __init__(self, world, coasts, code):
        ids = np.nonzero(world.owner == world.codes.index(code))[0]
        ring = lambda i: world.P[world.starts[i]:world.starts[i] + world.lens[i]]  # noqa: E731
        big = max(ids, key=lambda i: world.lens[i])
        mtree = cKDTree(ring(big))
        own = [i for i in ids if i == big or mtree.query(ring(i))[0].min() < 0.05]
        self.rings = [ring(i) for i in own]
        self.pts = np.concatenate(self.rings)
        poly = Polygon(world.ring_lonlat[big]).buffer(0)
        if poly.geom_type != "Polygon":
            poly = max(poly.geoms, key=lambda g: g.area)
        p = polylabel(poly, 0.02)
        self.anchor = G.unit(p.x, p.y)
        self.coast = [r for r in coasts.runs(code) if (r @ self.anchor).min() > math.cos(2500 / EARTH_KM)]
        if self.coast:
            cp = np.concatenate(self.coast)
            m = cp.mean(0)
            self.coast_mid = m / np.linalg.norm(m)
            self.coast_span = max(np.linalg.norm(cp - self.coast_mid, axis=1).max() * 2, 1e-3)


def draw_coast(im, runs, c, R, k, width):
    """The coast: a glowing sea-blue line, drawn up to fraction k; returns its screen box."""
    segs = []
    for run in runs:
        X, Y, dep = bq.project_pts(run, c, R)
        if dep.max() <= 0:
            continue
        P = np.stack([X, Y], 1)
        L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        n = int(np.searchsorted(L, k * L[-1], side="right"))
        pts = [tuple(p) for p in P[:max(n, 1)]]
        if 0 < n < len(P) and L[-1] > 0:
            f = (k * L[-1] - L[n - 1]) / max(L[n] - L[n - 1], 1e-6)
            pts.append(tuple(P[n - 1] + (P[n] - P[n - 1]) * f))
        if len(pts) >= 2:
            segs.append(pts)
    if not segs:
        return None
    allp = np.array([p for s in segs for p in s])
    x0, y0 = allp.min(0) - 50
    x1, y1 = allp.max(0) + 50
    x0, y0, x1, y1 = int(max(x0, 0)), int(max(y0, 0)), int(min(x1, W)), int(min(y1, H))
    if x1 <= x0 or y1 <= y0:
        return None
    lay = Image.new("RGBA", (x1 - x0, y1 - y0))
    d = ImageDraw.Draw(lay)
    for s in segs:
        d.line([(x - x0, y - y0) for x, y in s], fill=SEA + (230,), width=int(width * 3.2), joint="curve")
    lay = lay.filter(ImageFilter.GaussianBlur(width))
    d = ImageDraw.Draw(lay)
    for s in segs:
        q = [(x - x0, y - y0) for x, y in s]
        d.line(q, fill=INK + (255,), width=int(width + 6), joint="curve")
        d.line(q, fill=SEA + (255,), width=int(width), joint="curve")
        d.line(q, fill=(255, 255, 255, 255), width=max(2, int(width * 0.35)), joint="curve")
        for x, y in (q[0], q[-1]):
            r = width * 0.5 + 3
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255), outline=INK + (255,), width=3)
    im.alpha_composite(lay, (x0, y0))
    return tuple(float(v) for v in (*allp.min(0), *allp.max(0)))


def edge_glow(im, polys, col, a, width):
    """Just the outline, glowing."""
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    for p in polys:
        d.line(p + [p[0]], fill=col + (int(255 * a),), width=int(width * 3.5), joint="curve")
    lay = lay.filter(ImageFilter.GaussianBlur(width))
    d = ImageDraw.Draw(lay)
    for p in polys:
        d.line(p + [p[0]], fill=col + (int(255 * a),), width=width, joint="curve")
        d.line(p + [p[0]], fill=(255, 255, 255, int(255 * a)), width=max(2, width // 3), joint="curve")
    im.alpha_composite(lay)


def pill(text, emo, bg, fg, size=50):
    body = join(emoji(emo, size - 4), rtext(text, size, fill=fg, stroke=0 if fg == INK else 6), gap=10)
    card = rounded_card(body.width + 44, body.height + 18, (body.height + 18) // 2, bg + (250,),
                        outline=(255, 255, 255, 255), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def question_card(name, flag):
    a = join(rtext("DOES IT TOUCH THE SEA?", 58, stroke=7), emoji("🌊", 56), gap=10)
    b = mx.fit(join(bq.flag_badge(flag, 66), rtext(name, 96, fill=GOLD, stroke=10), gap=18), 900)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 28, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 16 + a.height + b.height / 2)
    return mx.fit(card, 1000)


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.yes = idx, ui, r["tier"], r["yes"]
        self.ans = 0 if r["yes"] else 1
        tier = r["tier"]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"Does {r['say']} touch the sea?"
        if self.first:
            line = f"{HOOK_LINE} {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (3.6 if self.first else 1.6)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)   # one extra beat to look for a coast
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        self.L = ui["land"](r["code"])
        Lnd = self.L
        assert bool(Lnd.coast) == r["yes"], (r["code"], len(Lnd.coast))
        self.view = ow.fit_view(Lnd.pts, Lnd.anchor, 330, 270, 400, 9000)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal)
        if self.yes:                                         # dive to the coast, keeping some of the country
            rc_ = G.slerp(Lnd.coast_mid, Lnd.anchor, 0.08)
            self.rview = (rc_, float(np.clip(150 / Lnd.coast_span, self.view[1] * 1.3, 14000)))
        else:
            self.rview = (Lnd.anchor, self.view[1] * 0.85)
        self.end_view = (self.rview[0], self.rview[1] * 1.05)
        self.flag = ui["flag"](r["flag"])
        self.fcols = mm.flag_colours(self.flag)
        self.qmark = rtext("?", 120, fill=(255, 255, 255), stroke=10)
        self.card = question_card(r["name"], self.flag)
        self.btn = [rc.yn_button(True), rc.yn_button(False)]
        self.btn_off = rc.yn_button(not self.yes, rc.OFF_COL)
        self.result = pill(f"{r['coast']} of coast", "🌊", SEA, INK) if self.yes else \
            pill("LANDLOCKED", "🏔️", RED, (255, 255, 255), 62)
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
        self.t_line = REVEAL_FLY * 0.85 if self.yes else 0.35   # coast line / red border
        self.t_tag = self.t_line + (0.4 if self.yes else 0.25)
        self.t_fact = self.t_tag + 0.3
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
                        (rv0 + 0.05, mq.sfx_pling(), 0.6), (rv0 + 0.1, mv.sfx_whoosh(0.7), 0.5),
                        (rv0 + self.t_line, mv.sfx_whoosh(0.4), 0.5), (rv0 + self.t_tag, mv.sfx_pop(), 0.9),
                        (rv0 + self.t_tag, mq.sfx_boom() if not self.yes else mq.sfx_pling(), 0.5)]
        if not self.last:
            self.sounds.append((self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6))
        if tts:
            v_a = tts.say(r["said"], speed=1.12)
            self.voices.append((0.12, v_q))
            self.voices.append((self.reveal + 0.08, v_a))
            if self.cta:
                self.cta_at = max(self.cta_at, 0.08 + len(v_a) / SR + 0.2, self.t_tag + 0.3)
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
        c0, R0, _ = self.cam.at(self.reveal - 1e-3)
        c1, R1 = self.rview
        e = ease_in_out(clamp((rv - 0.1) / REVEAL_FLY))
        R = math.exp(math.log(R0) + (math.log(R1) - math.log(R0)) * e)
        R *= 1 + 0.05 * ease_in_out(clamp((rv - 0.1 - REVEAL_FLY) / 2.5))
        return G.slerp(c0, c1, e), R, 0.0

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui, Lnd = self.ui, self.L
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
        polys = ow.ring_polys(Lnd.rings, c, R)
        lit = clamp((t - self.lit_at) / 0.2)
        if rv > 0:
            fa = clamp((rv - 0.12) / 0.3)                    # the country turns into its flag
            ts.fill_polys(im, polys, COL_LIT, 1 - fa, 0.5, (255, 255, 255), 225, 5)
            ow.flag_fill(im, polys, self.flag, fa, glow_col=(255, 120, 190), ew=5)
            if not self.yes and rv > self.t_line:            # landlocked: the whole border glows red
                k = clamp((rv - self.t_line) / 0.25) * (0.75 + 0.25 * beat_pulse(T))
                edge_glow(im, polys, RED, k, 9)
        elif lit > 0:                                        # pink, pulsing on the beat
            ts.fill_polys(im, polys, COL_LIT, lit, 0.5 + 0.5 * beat_pulse(T), (255, 255, 255),
                          int(205 + 40 * beat_pulse(T)), 5)
        im.alpha_composite(ui["shade"])
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        x, y, vis = cap.project(Lnd.anchor, c, R, GC)
        if rv <= 0 and lit > 0 and vis:
            kq = ease_out_back(clamp((t - self.lit_at) / 0.3), 2.2) * (1 + 0.08 * beat_pulse(T))
            paste_center(im, scaled(self.qmark, kq).rotate(8 * math.sin(T * 3), Image.BICUBIC, expand=True), x, y,
                         0.95)
        if rv > 0 and self.yes and rv > self.t_line:         # the coast
            k = ease_in_out(clamp((rv - self.t_line) / 0.35))
            cbox = draw_coast(im, Lnd.coast, c, R, k, 14)
            if cbox is not None:
                cx, cy = (cbox[0] + cbox[2]) / 2, (cbox[1] + cbox[3]) / 2
                if (cbox[2] - cbox[0]) + (cbox[3] - cbox[1]) < 120:   # tiny coast: rings so it can't be missed
                    for j in range(2):
                        ph = ((T * 1.1 + j * 0.5) % 1.0)
                        cap.ring(im, cx, cy, 30 + 110 * ph, SEA, 240 * (1 - ph), 6, 1.0)
                if rv > self.t_tag:
                    gx, gy = bq.place_line_tag(self.result, (cbox[0] - 30, cbox[1] - 30, cbox[2] + 30, cbox[3] + 30))
                    s = ease_out_back(clamp((rv - self.t_tag) / 0.25), 2.2) * (1 + 0.03 * beat_pulse(T))
                    paste_center(im, scaled(self.result, s), gx, gy)
        if rv > 0 and not self.yes and rv > self.t_tag and vis:   # LANDLOCKED stamp
            tg = rv - self.t_tag
            s = 1 + 0.9 * (1 - ease_out_cubic(clamp(tg / 0.18)))
            sx, sy = bq.clamp_xy(x, y, self.result)
            paste_center(im, scaled(self.result, s * (1 + 0.03 * beat_pulse(T))).rotate(-8, Image.BICUBIC,
                                                                                        expand=True),
                         sx, sy, clamp(tg / 0.08))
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
                paste_center(im, scaled(self.btn[j], s), px, BTN_Y)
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
            tc = rv - 0.3
            if tc > 0:                                       # confetti in the flag's colours, from the button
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
            if not self.yes and 0 < rv - self.t_tag < 0.2:   # the stamp lands
                im = shake(im, 18 * (1 - (rv - self.t_tag) / 0.2), t)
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
    tts = LandTTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    globe = G.GlobeRenderer(W, H, world)
    coasts = Coasts(world)
    flags = {}

    def flag(fc):
        if fc not in flags:
            flags[fc] = Image.open(os.path.join(FLAG_DIR, fc + ".png")).convert("RGBA")
        return flags[fc]

    ui = {"globe": globe, "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "flag": flag,
          "land": lambda code: Land(world, coasts, code)}
    rounds, view, prev = [], (G.unit(10, 45), 520.0), ROUNDS[0]["tier"]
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
    r = scenes[5]                                            # Bosnia, lit up, YES / NO
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(rtext("DOES BOSNIA", 108, stroke=11), gap=14), 1000)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 250)
    paste_center(im, mx.fit(join(rtext("TOUCH THE SEA?", 112, fill=GOLD, stroke=11), emoji("🌊", 100), gap=12),
                            1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 395)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_landlocked_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    scenes, starts, total, ui = build(a.voice)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  R {sc.view[1]:5.0f} -> "
              f"{sc.rview[1]:5.0f}  coast runs {len(sc.L.coast)}")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "landlocked_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"ll_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_landlocked")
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
