#!/usr/bin/env python3
""""WHO OWNS THIS PIECE?" Short (1080x1920): 7 bits of land cut off from their country. No intro, no ending.

Each round the globe flies to a piece of land that sits far from (or cut off from) the rest of its country:
Alaska, Corsica, the Canary Islands, Kaliningrad, French Guiana, Cabinda, Nakhchivan. It glows pink and the
card asks "WHO OWNS ...?" with two flag buttons. A 3-2-1 runs on the beat. On the drop the right button turns
green and flies to the middle, the piece fills with the owner's flag, and the camera pulls back to show the
rest of that country (also in its flag) with a dashed line across the gap and how far it is. A fun fact
pops up. Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3.

Gaps are measured on the map data (closest points, rounded). Borders: Natural Earth 1:50m (public domain).
Flags: public domain. Engine from make_mixup_quiz.py.

    python3 make_owner_quiz.py
    python3 make_owner_quiz.py --stills 1,4.5,9
    python3 make_owner_quiz.py --cover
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
from shapely import affinity  # noqa: E402
from shapely.geometry import Point, Polygon  # noqa: E402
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
TAG_OK = (24, 160, 85)
ARC_COL = (255, 214, 60)
OPT_COLS = mx.OPT_COLS
EARTH_KM = 6371.0

# the piece (card name, spoken name), its owner (map code, flag, tag name), which rings are the piece
# (by the ring's mean lon/lat), the two buttons (name, flag) and which one is right, tier, fact, fact emoji,
# how to say the buttons, the spoken answer, sticker
ROUNDS = [
    dict(piece="ALASKA", say="Alaska", code="USA", flag="US", owner="USA",
         keep=lambda lo, la: la > 51 and (lo < -129 or lo > 170),
         opts=(("CANADA", "CA"), ("USA", "US")), ans=1, tier="EASY",
         fact="Russia sold it to the USA in 1867", femoji="💵", spoken=("Canada", "the USA"),
         said="The USA! Bought from Russia!", sticker="😎"),
    dict(piece="CORSICA", say="Corsica", code="FRA", flag="FR", owner="FRANCE",
         keep=lambda lo, la: 8 < lo < 10 and 41 < la < 43.2,
         opts=(("FRANCE", "FR"), ("ITALY", "IT")), ans=0, tier="EASY",
         fact="Napoleon was born here", femoji="👑", spoken=("France", "Italy"),
         said="France! Not Italy!", sticker="🤯"),
    dict(piece="CANARY ISLANDS", say="the Canary Islands", code="ESP", flag="ES", owner="SPAIN",
         keep=lambda lo, la: la < 30,
         opts=(("MOROCCO", "MA"), ("SPAIN", "ES")), ans=1, tier="MEDIUM",
         fact="only about 100 km from Africa", femoji="🌍", spoken=("Morocco", "Spain"),
         said="Spain!", sticker="🔥"),
    dict(piece="KALININGRAD", say="Kaliningrad", code="RUS", flag="RU", owner="RUSSIA",
         keep=lambda lo, la: 19 < lo < 23 and 54 < la < 55.5,
         opts=(("POLAND", "PL"), ("RUSSIA", "RU")), ans=1, tier="MEDIUM",
         fact="it was German Königsberg until 1945", femoji="🏰", spoken=("Poland", "Russia"),
         said="Russia!", sticker="😳"),
    dict(piece="FRENCH GUIANA", say="French Guiana", code="FRA", flag="FR", owner="FRANCE",
         keep=lambda lo, la: -55 < lo < -51 and 1 < la < 6.5,
         opts=(("FRANCE", "FR"), ("BRAZIL", "BR")), ans=0, tier="HARD",
         fact="Europe launches its rockets from here", femoji="🚀", spoken=("France", "Brazil"),
         said="France! In South America!", sticker="😱"),
    dict(piece="CABINDA", say="Cabinda", code="AGO", flag="AO", owner="ANGOLA",
         keep=lambda lo, la: la > -6,
         opts=(("ANGOLA", "AO"), ("DR CONGO", "CD")), ans=0, tier="INSANE",
         fact="a strip of DR Congo cuts it off", femoji="✂️", spoken=("Angola", "D R Congo"),
         said="Angola!", sticker="💀"),
    dict(piece="NAKHCHIVAN", say="Nakhchivan", code="AZE", flag="AZ", owner="AZERBAIJAN",
         keep=lambda lo, la: lo < 46.3 and la < 40,
         opts=(("ARMENIA", "AM"), ("AZERBAIJAN", "AZ")), ans=1, tier="IMPOSSIBLE",
         fact="it's an autonomous republic", femoji="🏛️", spoken=("Armenia", "Azerbaijan"),
         said="Azerbaijan!", sticker="👑"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


class OwnerTTS(mx.FixedTTS):
    fixes = [
        (r"kˈeɪlaɪnˌɪŋɡɹæd", "kəlˈiːnɪnɡɹˌæd"),               # Kaliningrad: kuh-LEE-nin-grad
        (r"kˈæbaɪndə", "kəbˈɪndə"),                          # Cabinda: kuh-BIN-da
        (r"nˈækhtʃɪvˌæn", "nˌɑːktʃɪvˈɑːn"),                   # Nakhchivan: nahk-chih-VAHN
    ]


class Piece:
    """The cut-off bit of a country, the rest of it (the 'mainland'), and the closest points between them."""

    def __init__(self, world, code, keep):
        ci = world.codes.index(code)
        idx = np.nonzero(world.owner == ci)[0]
        pidx = [i for i in idx if keep(*world.ring_lonlat[i].mean(0))]
        _, near, _ = world.country(code)
        big = idx[np.argmax(world.lens[idx])]
        midx = [i for i in idx if i not in pidx and (i == big or i in near)]
        ring = lambda i: world.P[world.starts[i]:world.starts[i] + world.lens[i]]  # noqa: E731
        self.rings, self.mrings = [ring(i) for i in pidx], [ring(i) for i in midx]
        self.ring_ids = pidx
        pp, mp_ = np.concatenate(self.rings), np.concatenate(self.mrings)
        top = max(pidx, key=lambda i: world.lens[i])
        poly = Polygon(world.ring_lonlat[top]).buffer(0)
        if poly.geom_type != "Polygon":
            poly = max(poly.geoms, key=lambda g: g.area)
        p = polylabel(poly, 0.02)
        self.anchor = G.unit(p.x, p.y)
        self.pts = pp[pp @ self.anchor > math.cos(1300 / EARTH_KM)]   # leave out far-flung islets
        d, j = cKDTree(mp_).query(pp)
        k = int(np.argmin(d))
        self.gap_a, self.gap_b = pp[k], mp_[j[k]]
        self.gap_km = 2 * math.asin(d[k] / 2) * EARTH_KM
        reach = max(1.25 * self.gap_km, 600) / EARTH_KM
        self.mnear = mp_[mp_ @ self.gap_b > math.cos(reach)]
        # a point well inside the rest of the country, near the gap: for the owner's name tag
        glon, glat = math.degrees(math.atan2(self.gap_b[1], self.gap_b[0])), math.degrees(math.asin(self.gap_b[2]))
        disc = affinity.scale(Point(glon, glat).buffer(math.degrees(reach), 64),
                              1 / max(0.2, math.cos(math.radians(glat))), 1)
        land = unary_union([Polygon(world.ring_lonlat[i]).buffer(0) for i in midx]).intersection(disc)
        if land.geom_type != "Polygon":
            land = max(land.geoms, key=lambda g: g.area)
        q = polylabel(land, 0.02)
        self.manchor = G.unit(q.x, q.y)


def km_text(km):
    if km < 100:
        v = int(round(km, -1))
    else:
        v = int(round(km, -(len(str(int(km))) - 2)))
    return f"{v:,} km away"


def fit_view(pts, c, wx, wy, lo, hi):
    """Centre the screen on pts' box (seen from around c) and pick the zoom that fits it in wx by wy px."""
    for _ in range(2):
        east, up, _ = G.frame_axes(c)
        x, y = pts @ east, pts @ up
        c = c + (x.max() + x.min()) / 2 * east + (y.max() + y.min()) / 2 * up
        c /= np.linalg.norm(c)
    east, up, _ = G.frame_axes(c)
    R = min(wx / max(np.abs(pts @ east).max(), 1e-4), wy / max(np.abs(pts @ up).max(), 1e-4))
    return c, float(np.clip(R, lo, hi))


def ring_polys(rings, c, R):
    polys = []
    for ring in rings:
        X, Y, dep = bq.project_pts(ring, c, R)
        if dep.max() <= 0 or X.max() < -50 or X.min() > W + 50 or Y.max() < -50 or Y.min() > H + 50:
            continue
        if (X.max() - X.min()) + (Y.max() - Y.min()) < 2:
            continue
        polys.append(list(zip(X.tolist(), Y.tolist())))
    return polys


def flag_fill(im, polys, flag, a, glow_col=(60, 240, 140), edge=(255, 255, 255), ew=4):
    """Fill the shapes with the flag, stretched over the part of them that is on screen, with a glow and edge."""
    if not polys or a <= 0:
        return
    xs = [x for p in polys for x, _ in p]
    ys = [y for p in polys for _, y in p]
    x0, x1 = max(min(xs), -10), min(max(xs), W + 10)
    y0, y1 = max(min(ys), -10), min(max(ys), H + 10)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    q = 3
    m = Image.new("L", (W // q, H // q))
    md = ImageDraw.Draw(m)
    for p in polys:
        md.polygon([(x / q, y / q) for x, y in p], fill=255)
    g = Image.new("RGBA", m.size, glow_col + (0,))
    g.putalpha(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * 0.7 * a)))
    im.alpha_composite(g.resize((W, H), Image.BILINEAR))
    mask = Image.new("L", (W, H))
    d = ImageDraw.Draw(mask)
    for p in polys:
        d.polygon(p, fill=int(250 * a))
    fw, fh = max(2, int(x1 - x0)), max(2, int(y1 - y0))
    lay = Image.new("RGBA", (W, H))
    lay.paste(flag.resize((fw, fh), Image.BILINEAR).convert("RGBA"), (int(x0), int(y0)))
    lay.putalpha(mask)
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    for p in polys:
        d.line(p + [p[0]], fill=edge + (int(255 * a),), width=ew)


def draw_arc(im, pa, pb, c, R, k):
    """A dashed gold line across the gap, drawn up to fraction k; returns its screen box."""
    pts = np.array([G.slerp(pa, pb, t) for t in np.linspace(0, 1, 60)])
    X, Y, _ = bq.project_pts(pts, c, R)
    n = max(2, int(round(k * len(X))))
    P = list(zip(X[:n].tolist(), Y[:n].tolist()))
    L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(X[:n]), np.diff(Y[:n])))])
    d = ImageDraw.Draw(im)
    dash = 20
    for w_, col in ((13, INK), (7, ARC_COL)):
        for i in range(len(P) - 1):
            if int((L[i] + L[i + 1]) / 2 // dash) % 2 == 0 or L[-1] < 3 * dash:
                d.line([P[i], P[i + 1]], fill=col + (255,), width=w_)
    for (x, y) in ((P[0], P[-1]) if k >= 1 else (P[0],)):
        d.ellipse((x - 10, y - 10, x + 10, y + 10), fill=(255, 255, 255, 255), outline=INK + (255,), width=4)
    return float(X.min()), float(Y.min()), float(X.max()), float(Y.max())


def gap_tag_spot(tag, P, c, R, avoid):
    """Beside the middle of the dashed line, on whichever side is free."""
    ends = np.array([P.gap_a, G.slerp(P.gap_a, P.gap_b, 0.5), P.gap_b])
    X, Y, _ = bq.project_pts(ends, c, R)
    dx, dy = X[2] - X[0], Y[2] - Y[0]
    L = math.hypot(dx, dy)
    nx, ny = (-dy / L, dx / L) if L > 8 else (0.0, 1.0)
    if ny < 0:
        nx, ny = -nx, -ny                                    # try below the line first
    off = 0.5 * abs(nx) * tag.width + 0.5 * abs(ny) * tag.height + 22
    for sgn in (1, -1):
        x, y = bq.clamp_xy(X[1] + sgn * nx * off, Y[1] + sgn * ny * off, tag)
        if not any(rc.overlaps(rc.rect(x, y, tag, 4), a) for a in avoid):
            return x, y
    return bq.clamp_xy(X[1] + nx * off, Y[1] + ny * off, tag)


def gap_tag(text):
    body = join(emoji("📏", 44), rtext(text, 48, fill=INK, stroke=0), gap=10)
    card = rounded_card(body.width + 40, body.height + 16, (body.height + 16) // 2, ARC_COL + (250,),
                        outline=(255, 255, 255, 255), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def question_card(piece):
    a = join(rtext("WHO OWNS", 70, stroke=7), emoji("🤔", 66), gap=10)
    b = mx.fit(rtext(f"{piece}?", 100, fill=GOLD, stroke=10), 900)
    card = rounded_card(max(a.width, b.width, 640) + 80, a.height + b.height + 26, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 14 + a.height + b.height / 2)
    return mx.fit(card, 1000)


def flag_button(name, flag, col, mark=None):
    w, h = 470, 128
    fb = bq.flag_badge(flag, 50)
    room = w - 60 - fb.width - (66 if mark else 0)
    size = 62
    while rfont(size).getlength(name) > room and size > 28:
        size -= 2
    parts = ([emoji(mark, 54)] if mark else []) + [fb, rtext(name, size, stroke=6)]
    body = join(*parts, gap=12)
    card = rounded_card(w, h, 34, col + (255,), outline=(255, 255, 255, 255), width=6)
    paste_center(card, body, w / 2, h / 2)
    out = Image.new("RGBA", (w + 30, h + 34))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((15, 24, 15 + w, 24 + h), 34, fill=(0, 0, 20, 150))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    out.alpha_composite(card, (15, 10))
    return out


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.ans = idx, ui, r["tier"], r["ans"]
        tier = r["tier"]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"Who owns {r['say']}? {r['spoken'][0]}, or {r['spoken'][1]}?"
        if self.first:
            line = f"{HOOK_LINE} {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.2 if self.first else 2.4)
        c0 = max(FLY_BEATS + 2, math.ceil((0.12 + q_len) / B))
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        self.P = ui["piece"](r["code"], r["keep"])
        P = self.P
        self.view = fit_view(P.pts, P.anchor, 300, 250, 420, 6500)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal)
        self.rview = fit_view(np.concatenate([P.pts, P.mnear, [P.gap_a, P.gap_b]]), P.anchor, 400, 320, 280, 6000)
        self.end_view = (self.rview[0], self.rview[1] * 1.06)
        self.flag = ui["flag"](r["flag"])
        self.fcols = mm.flag_colours(self.flag)
        self.tag_owner = bq.name_tag(r["owner"], self.flag, TAG_OK, 46)
        self.tag_gap = gap_tag(km_text(P.gap_km))
        self.qmark = rtext("?", 120, fill=(255, 255, 255), stroke=10)
        self.card = question_card(r["piece"])
        self.btn = [flag_button(o, ui["flag"](f), OPT_COLS[j]) for j, (o, f) in enumerate(r["opts"])]
        ok_name, ok_flag = r["opts"][self.ans]
        self.btn_ok = flag_button(ok_name, ui["flag"](ok_flag), rc.YES_COL, "✅")
        off_name, off_flag = r["opts"][1 - self.ans]
        self.btn_off = flag_button(off_name, ui["flag"](off_flag).convert("LA").convert("RGBA"), rc.OFF_COL)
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
        # reveal timing
        self.t_main = REVEAL_FLY * 0.8            # the rest of the country lights up
        self.t_arc = self.t_main + 0.15           # the dashed line across the gap
        self.t_gap = self.t_arc + 0.4             # "... km away"
        self.t_fact = self.t_gap + 0.25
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
                        (rv0 + 0.05, mq.sfx_pling(), 0.6), (rv0 + 0.1, mv.sfx_whoosh(0.8), 0.6),
                        (rv0 + self.t_main, mv.sfx_pop(), 0.8), (rv0 + self.t_arc, mv.sfx_whoosh(0.4), 0.4),
                        (rv0 + self.t_gap, mv.sfx_pop(), 0.7), (rv0 + self.t_gap, mv.sfx_click(), 0.4)]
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
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1250, -400), rr.randint(12, 24), rr.choice(self.fcols),
                      rr.uniform(0, 3)) for _ in range(60)]

    def camera(self, t):
        rv = t - self.reveal
        if rv <= 0:
            return self.cam.at(t)
        c0, R0, _ = self.cam.at(self.reveal - 1e-3)
        c1, R1 = self.rview
        k = clamp((rv - 0.1) / REVEAL_FLY)
        e = ease_in_out(k)
        R = math.exp(math.log(R0) + (math.log(R1) - math.log(R0)) * e)
        R *= 1 + 0.06 * ease_in_out(clamp((rv - 0.1 - REVEAL_FLY) / 2.5))
        return G.slerp(c0, c1, e), R, 0.0

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui, P = self.ui, self.P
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
        polys = ring_polys(P.rings, c, R)
        lit = clamp((t - self.lit_at) / 0.2)
        if rv > 0:                                           # the rest of the country, in its flag
            km = clamp((rv - self.t_main) / 0.3)
            if km > 0:
                flag_fill(im, ring_polys(P.mrings, c, R), self.flag, km)
            fa = clamp((rv - 0.12) / 0.3)                    # the piece turns into the flag
            ts.fill_polys(im, polys, COL_LIT, 1 - fa, 0.5, (255, 255, 255), 225, 5)
            flag_fill(im, polys, self.flag, fa, edge=(255, 255, 255), ew=5)
        elif lit > 0:                                        # the piece: pink, pulsing on the beat
            ts.fill_polys(im, polys, COL_LIT, lit, 0.5 + 0.5 * beat_pulse(T), (255, 255, 255),
                          int(205 + 40 * beat_pulse(T)), 5)
        im.alpha_composite(ui["shade"])
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        x, y, vis = cap.project(P.anchor, c, R, GC)
        box = ts.screen_box(polys) or (x, y, x, y)
        bw, bh = box[2] - box[0], box[3] - box[1]
        if lit > 0 and vis and bw + bh < 160:                # rings so a tiny piece can't be missed
            for j in range(2):
                ph = ((T * 1.1 + j * 0.5) % 1.0)
                cap.ring(im, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, 30 + 110 * ph,
                         (255, 255, 255) if rv <= 0 else (60, 240, 140), 230 * (1 - ph) * lit, 6, 1.0)
        if rv <= 0 and lit > 0 and vis:                      # a big "?" over it (above it, if it would hide it)
            kq = ease_out_back(clamp((t - self.lit_at) / 0.3), 2.2) * (1 + 0.08 * beat_pulse(T))
            qy = y if bw > 260 and bh > 200 else box[1] - 75
            paste_center(im, scaled(self.qmark, kq).rotate(8 * math.sin(T * 3), Image.BICUBIC, expand=True), x, qy,
                         0.95)
        avoid = [(box[0] - 10, box[1] - 10, box[2] + 10, box[3] + 10)]
        if rv > self.t_arc:                                  # the gap, and how far it is
            ka = ease_in_out(clamp((rv - self.t_arc) / 0.35))
            draw_arc(im, P.gap_a, P.gap_b, c, R, ka)
            if rv > self.t_gap:
                gx, gy = gap_tag_spot(self.tag_gap, P, c, R, avoid)
                s = ease_out_back(clamp((rv - self.t_gap) / 0.25), 2.2)
                if s > 0.01:
                    paste_center(im, scaled(self.tag_gap, s), gx, gy)
                avoid.append(rc.rect(gx, gy, self.tag_gap, 4))
        if rv > self.t_main + 0.1:                           # the owner's name on the rest of the country
            mx_, my_, mvis = cap.project(P.manchor, c, R, GC)
            if mvis:
                mbox = ts.screen_box(ring_polys(P.mrings, c, R)) or (mx_, my_, mx_, my_)
                sx, sy = mx.tag_spot(mbox, mx_, my_, self.tag_owner, 1)
                (px, py), = bq.place_tags([(self.tag_owner, sx, sy)], avoid)
                s = ease_out_back(clamp((rv - self.t_main - 0.1) / 0.25), 2.2) * (1 + 0.03 * beat_pulse(T))
                if s > 0.01:
                    paste_center(im, scaled(self.tag_owner, s), px, py)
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
    tts = OwnerTTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    globe = G.GlobeRenderer(W, H, world)
    flags = {}

    def flag(fc):
        if fc not in flags:
            flags[fc] = Image.open(os.path.join(FLAG_DIR, fc + ".png")).convert("RGBA")
        return flags[fc]

    ui = {"globe": globe, "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "flag": flag,
          "piece": lambda code, keep: Piece(world, code, keep)}
    rounds, view, prev = [], (G.unit(-110, 48), 520.0), ROUNDS[0]["tier"]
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
    r = scenes[3]                                            # Kaliningrad, lit up, with POLAND / RUSSIA
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    title = join(rtext("WHO OWNS", 104, stroke=10), emoji("🤔", 96), gap=14)
    paste_center(im, mx.fit(title, 1000).rotate(-3, Image.BICUBIC, expand=True), W / 2, 250)
    paste_center(im, mx.fit(rtext("KALININGRAD?", 124, fill=GOLD, stroke=12), 1020).rotate(-3, Image.BICUBIC,
                                                                                           expand=True), W / 2, 395)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_owner_quiz.mp4"))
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
              f"{sc.rview[1]:5.0f}  gap {sc.P.gap_km:5.0f} km ({km_text(sc.P.gap_km)})")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "owner_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"ow_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_owner")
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
