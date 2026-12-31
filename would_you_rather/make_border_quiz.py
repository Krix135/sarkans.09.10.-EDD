#!/usr/bin/env python3
""""DO THESE COUNTRIES SHARE A BORDER?" Short (1080x1920): YES or NO, 7 rounds, no intro, no ending screen.

Each round the globe flies to two countries, their names and flags drop onto the map and the question card
asks if they share a border, with big YES / NO buttons. A 3-2-1 runs on the beat (camera punches, the
buttons bounce, heartbeat and a red flash on the danger levels). On the drop the camera dives to the spot
where the two countries meet (or come closest), both light up (pink and orange) and:
  YES -> the shared border draws itself as a glowing gold line, with its length;
  NO  -> a red dashed line spans the gap and "NO BORDER" pops up; the countries in the way light up grey
         with their names.
The right button flies to the middle over a sunburst, the wrong one falls away, a fun fact pops up.
Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3; it ends on round 7.

The shared borders and the gaps come from the map itself: points of one country that lie within 1 km of
the other's outline are the shared border; with none, the two closest points give the gap.

YES/NO engine from make_real_capital_quiz.py. Borders: Natural Earth 1:50m (public domain).
Flags: public domain.

    python3 make_border_quiz.py
    python3 make_border_quiz.py --stills 1,4.5,9
    python3 make_border_quiz.py --cover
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
from shapely.geometry import Polygon, box  # noqa: E402
from shapely.ops import polylabel, unary_union  # noqa: E402

import globe as G  # noqa: E402
import make_capital_quiz as cap  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_equator_quiz as eq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_country_quiz as mcq  # noqa: E402
import make_real_capital_quiz as rc  # noqa: E402
import make_true_size_quiz as ts  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
GC = (540, 1000)
CARD_Y = 440
NUM_Y = 680
BTN_X, BTN_Y = rc.BTN_X, rc.BTN_Y
FACT_Y = 1612
HOOK_Y = 1745
CTA_Y = 1660
FLY_BEATS = 2
TAIL_BEATS = 6
CTA_AFTER, CTA_BEATS = (3,), 4
REVEAL_FLY = 0.75                    # seconds the camera takes to dive to the border after the reveal
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN, RED = rc.GREEN, rc.RED
COL_A, COL_B = (255, 70, 150), (255, 160, 25)
TXT_A, TXT_B = (255, 120, 185), (255, 185, 60)
BETWEEN_COL = (70, 70, 92)
LINE_COL = (255, 225, 90)
GAP_COL = (255, 60, 80)
R_EARTH = 6371.0

# A, flag A, name A, B, flag B, name B, share a border?, tier, fact, fact emoji, spoken A, spoken B, spoken answer,
# sticker, zoom on the border / gap, its tag, countries in the way (code, flag, name)
ROUNDS = [
    ("DEU", "DE", "GERMANY", "ITA", "IT", "ITALY", False, "EASY",
     "Austria and Switzerland are in the way", "🏔", "Germany", "Italy", "No! Austria's in the way!", "😎",
     8000, "NO BORDER", (("AUT", "AT", "AUSTRIA"), ("CHE", "CH", "SWITZERLAND"))),
    ("NOR", "NO", "NORWAY", "RUS", "RU", "RUSSIA", True, "EASY",
     "196 km of border, way up in the Arctic", "🧊", "Norway", "Russia", "Yes! Way up north!", "🔥",
     8000, "196 km", ()),
    ("BRA", "BR", "BRAZIL", "CHL", "CL", "CHILE", False, "MEDIUM",
     "Brazil touches every South American country except Chile and Ecuador", "🌎", "Brazil", "Chile",
     "No! They don't!", "🤯", 1250, "NO BORDER", (("BOL", "BO", "BOLIVIA"), ("ARG", "AR", "ARGENTINA"))),
    ("CHN", "CN", "CHINA", "AFG", "AF", "AFGHANISTAN", True, "MEDIUM",
     "only 92 km, high up in the mountains", "🏔", "China", "Afghanistan", "Yes! Just a tiny bit!", "😳",
     11000, "92 km", ()),
    ("KAZ", "KZ", "KAZAKHSTAN", "MNG", "MN", "MONGOLIA", False, "HARD",
     "so close… only 37 km apart!", "📏", "Kazakhstan", "Mongolia", "No! But it's close!", "😱",
     14000, "37 km APART", (("RUS", "RU", "RUSSIA"), ("CHN", "CN", "CHINA"))),
    ("RUS", "RU", "RUSSIA", "PRK", "KP", "NORTH KOREA", True, "INSANE",
     "just 17 km, along the Tumen River", "🌊", "Russia", "North Korea", "Yes! Just seventeen kilometres!", "💀",
     18000, "17 km", ()),
    ("FRA", "FR", "FRANCE", "BRA", "BR", "BRAZIL", True, "IMPOSSIBLE",
     "French Guiana gives France its longest land border: 730 km", "🤯", "France", "Brazil",
     "Yes! Through French Guiana!", "👑", 2600, "730 km", ()),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


def fit(im, max_w=960):
    return scaled(im, min(1.0, max_w / im.width))


# ----------------------------------------------------------------------------
# geometry from the map
# ----------------------------------------------------------------------------
class Country:
    def __init__(self, world, code):
        self.ci = world.codes.index(code)
        self.idx = np.nonzero(world.owner == self.ci)[0]
        self.rings = [world.P[world.starts[i]:world.starts[i] + world.lens[i]] for i in self.idx]
        self.ll = [world.ring_lonlat[i] for i in self.idx]
        self.pts = np.concatenate(self.rings)
        main = int(np.argmax([len(r) for r in self.rings]))
        self.main = self.rings[main]
        poly = Polygon(self.ll[main]).buffer(0)
        if poly.geom_type != "Polygon":
            poly = max(poly.geoms, key=lambda g: g.area)
        p = polylabel(poly, 0.05)                            # a point well inside the main body
        self.anchor = G.unit(p.x, p.y)
        self.shape = unary_union([Polygon(r).buffer(0) for r in self.ll if len(r) >= 4])

    def anchor_near(self, focus, R):
        """A point inside the country close to `focus`, for the name tag in the zoomed-in view."""
        lon = math.degrees(math.atan2(focus[1], focus[0]))
        lat = math.degrees(math.asin(focus[2]))
        dlat = math.degrees(300 / R)
        dlon = dlat / max(0.2, math.cos(math.radians(lat)))
        piece = self.shape.intersection(box(lon - dlon, lat - dlat, lon + dlon, lat + dlat))
        if piece.is_empty:
            return None
        if piece.geom_type != "Polygon":
            piece = max(piece.geoms, key=lambda g: g.area)
        p = polylabel(piece, 0.01) if piece.area > 0 else piece.representative_point()
        return G.unit(p.x, p.y)


def shared_border(a, b, km=1.0):
    """Runs of A's outline that lie on B's outline (lists of unit vectors), and the closest pair of points."""
    tree = cKDTree(b.pts)
    runs = []
    for ring in a.rings:
        d, _ = tree.query(ring)
        on = d * R_EARTH < km
        if not on.any():
            continue
        if on.all():
            runs.append(ring)
            continue
        k = int(np.argmin(on))                               # start the walk at a point that is off the border
        cur = []
        for j in range(len(ring)):
            i = (k + j) % len(ring)
            if on[i]:
                cur.append(ring[i])
            elif cur:
                runs.append(np.array(cur))
                cur = []
        if cur:
            runs.append(np.array(cur))
    runs = [r for r in runs if len(r) >= 2]
    d, j = tree.query(a.pts)
    i = int(np.argmin(d))
    return runs, (a.pts[i], b.pts[j[i]], float(d[i]) * R_EARTH)


def project_pts(pts, c, R):
    X, Y, dep = eq.project(c, R, GC, pts)
    return X, Y, dep


def country_polys(cty, c, R):
    polys = []
    for ring in cty.rings:
        X, Y, dep = project_pts(ring, c, R)
        if dep.max() <= 0 or X.max() < -50 or X.min() > W + 50 or Y.max() < -50 or Y.min() > H + 50:
            continue
        if (X.max() - X.min()) + (Y.max() - Y.min()) < 3:
            continue
        polys.append(list(zip(X.tolist(), Y.tolist())))
    return polys


def fit_view(a, b):
    """Camera for the question: both countries' main bodies on screen."""
    c = a.anchor + b.anchor
    c /= np.linalg.norm(c)
    pts = np.concatenate([a.main, b.main])
    pts = pts[pts @ c > 0.2]
    east, up, _ = G.frame_axes(c)
    R = min(420 / max(np.abs(pts @ east).max(), 1e-3), 300 / max(np.abs(pts @ up).max(), 1e-3))
    return c, float(np.clip(R, 470, 5000))


# ----------------------------------------------------------------------------
# sprites
# ----------------------------------------------------------------------------
def flag_badge(flag, h):
    fl = flag.copy()
    fl.thumbnail((int(h * 1.6), h), Image.LANCZOS)
    fb = Image.new("RGBA", (fl.width + 6, fl.height + 6), (255, 255, 255, 255))
    fb.paste(fl, (3, 3))
    return fb


def name_tag(name, flag, col, size=42):
    body = join(flag_badge(flag, int(size * 0.8)), rtext(name, size, stroke=5), gap=10)
    card = rounded_card(body.width + 34, body.height + 16, (body.height + 16) // 2, col + (245,),
                        outline=(255, 255, 255, 255), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def grey_tag(name, flag):
    body = join(flag_badge(flag, 26), rtext(name, 32, fill=(230, 230, 240), stroke=4), gap=8)
    card = rounded_card(body.width + 26, body.height + 12, (body.height + 12) // 2, (40, 40, 60, 225),
                        outline=(200, 200, 215, 255), width=3)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def question_card(a, b):
    row = fit(join(rtext("DO", 60, stroke=6), rtext(a, 86, fill=TXT_A, stroke=9), rtext("&", 66, stroke=7),
                   rtext(b, 86, fill=TXT_B, stroke=9), gap=18), 920)
    sub = join(rtext("share a border?", 56, stroke=6), emoji("🤝", 58), gap=12)
    card = rounded_card(max(row.width, sub.width) + 80, row.height + sub.height + 30, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, row, card.width / 2, 12 + row.height / 2)
    paste_center(card, sub, card.width / 2, 16 + row.height + sub.height / 2)
    return card


def line_tag(text, yes):
    body = join(emoji("🤝" if yes else "❌", 46), rtext(text, 50, fill=(255, 255, 255), stroke=6), gap=10)
    col = (24, 150, 80) if yes else (190, 30, 50)
    card = rounded_card(body.width + 40, body.height + 16, (body.height + 16) // 2, col + (250,),
                        outline=(255, 255, 255, 255), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def draw_runs(im, runs, c, R, k, width, glow_a):
    """The shared border: a glowing gold line, drawn up to fraction k of its length."""
    segs = []
    for run in runs:
        X, Y, dep = project_pts(run, c, R)
        P = np.stack([X, Y], 1)
        if dep.max() <= 0:
            continue
        L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        n = int(np.searchsorted(L, k * L[-1], side="right"))
        pts = [tuple(p) for p in P[:max(n, 1)]]
        if 0 < n < len(P) and L[-1] > 0:                     # partial last segment
            f = (k * L[-1] - L[n - 1]) / max(L[n] - L[n - 1], 1e-6)
            pts.append(tuple(P[n - 1] + (P[n] - P[n - 1]) * f))
        if len(pts) >= 2:
            segs.append(pts)
    if not segs:
        return None
    allp = np.array([p for s in segs for p in s])
    x0, y0 = allp.min(0) - 40
    x1, y1 = allp.max(0) + 40
    x0, y0, x1, y1 = int(max(x0, 0)), int(max(y0, 0)), int(min(x1, W)), int(min(y1, H))
    if x1 <= x0 or y1 <= y0:
        return None
    lay = Image.new("RGBA", (x1 - x0, y1 - y0))
    d = ImageDraw.Draw(lay)
    for s in segs:
        d.line([(x - x0, y - y0) for x, y in s], fill=LINE_COL + (int(200 * glow_a),), width=int(width * 3),
               joint="curve")
    lay = lay.filter(ImageFilter.GaussianBlur(width * 0.9))
    d = ImageDraw.Draw(lay)
    for s in segs:
        q = [(x - x0, y - y0) for x, y in s]
        d.line(q, fill=INK + (255,), width=int(width + 6), joint="curve")
        d.line(q, fill=LINE_COL + (255,), width=int(width), joint="curve")
        d.line(q, fill=(255, 255, 255, 255), width=max(2, int(width * 0.35)), joint="curve")
    im.alpha_composite(lay, (x0, y0))
    return tuple(float(v) for v in (*allp.min(0), *allp.max(0)))


def draw_gap(im, pa, pb, c, R, k):
    """No border: a red dashed line across the gap between the closest points."""
    ts_ = np.linspace(0, 1, 40)
    pts = np.array([G.slerp(pa, pb, t) for t in ts_])
    X, Y, _ = project_pts(pts, c, R)
    n = max(2, int(k * len(X)))
    d = ImageDraw.Draw(im)
    P = list(zip(X[:n].tolist(), Y[:n].tolist()))
    L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(X[:n]), np.diff(Y[:n])))])
    dash = 22
    for i in range(len(P) - 1):
        if int((L[i] + L[i + 1]) / 2 // dash) % 2 == 0:
            d.line([P[i], P[i + 1]], fill=INK + (255,), width=13)
    for i in range(len(P) - 1):
        if int((L[i] + L[i + 1]) / 2 // dash) % 2 == 0:
            d.line([P[i], P[i + 1]], fill=GAP_COL + (255,), width=7)
    for (x, y) in (P[0], P[-1]) if k >= 1 else (P[0],):
        d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=(255, 255, 255, 255), outline=INK + (255,), width=4)
    xs, ys = X[[0, -1]], Y[[0, -1]]
    return float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())


def clamp_xy(x, y, im):
    return (min(max(x, im.width / 2 + 16), W - im.width / 2 - 16),
            min(max(y, CARD_Y + 160 + im.height / 2), BTN_Y - 100 - im.height / 2))


def place_tags(items, avoid=()):
    """Keep each name tag on (or right next to) its spot, moving it only as far as needed to stay clear of
    the tags already placed: items are (tag, x, y); returns new positions."""
    out = []
    taken = list(avoid)
    for tag, x0, y0 in items:
        h, w = tag.height, tag.width
        best = None
        for dx, dy in ((0, 0), (0, h + 4), (0, -h - 4), (w * 0.55, 0), (-w * 0.55, 0), (w * 0.5, h + 4),
                       (-w * 0.5, h + 4), (w * 0.5, -h - 4), (-w * 0.5, -h - 4), (0, 2 * h + 8), (0, -2 * h - 8)):
            x, y = clamp_xy(x0 + dx, y0 + dy, tag)
            if not any(rc.overlaps(rc.rect(x, y, tag, 4), t) for t in taken):
                best = (x, y)
                break
        best = best or clamp_xy(x0, y0, tag)
        taken.append(rc.rect(*best, tag, 4))
        out.append(best)
    return out


def place_line_tag(tag, box_):
    """The length / NO BORDER tag: below the line, else above it, else beside it."""
    x0, y0, x1, y1 = box_
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for x, y in ((cx, y1 + tag.height / 2 + 34), (cx, y0 - tag.height / 2 - 34),
                 (x1 + tag.width / 2 + 34, cy), (x0 - tag.width / 2 - 34, cy)):
        xx, yy = clamp_xy(x, y, tag)
        if not rc.overlaps(rc.rect(xx, yy, tag, 0), (x0 - 10, y0 - 10, x1 + 10, y1 + 10)):
            return xx, yy
    return clamp_xy(cx, y1 + tag.height / 2 + 34, tag)


# ----------------------------------------------------------------------------
# a round
# ----------------------------------------------------------------------------
class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        (ca, fa, na, cb, fb, nb, yes, tier, fact, femoji, sa, sb, said, stick, r_zoom, ltext, between) = r
        self.idx, self.ui, self.tier, self.yes = idx, ui, tier, yes
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"Do {sa} and {sb} share a border?"
        if self.first:
            line = f"{HOOK_LINE} {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (3.8 if self.first else 2.0)
        c0 = max(FLY_BEATS + 2, math.ceil((0.12 + q_len) / B))
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        world = ui["globe"].world
        self.A, self.Bc = ui["country"](ca), ui["country"](cb)
        self.runs, (self.ga, self.gb, self.gap_km) = shared_border(self.A, self.Bc)
        assert bool(self.runs) == yes, f"{na}-{nb}: the map says shared={bool(self.runs)}"
        if yes:
            allr = np.concatenate(self.runs)
            focus = allr.mean(0)
        else:
            focus = self.ga + self.gb
        self.focus = focus / np.linalg.norm(focus)
        self.view = fit_view(self.A, self.Bc)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal)
        self.rview = (self.focus, float(r_zoom))
        self.end_view = (self.focus, float(r_zoom) * 1.06)
        self.between = [(ui["country"](code), grey_tag(name, ui["flag"](fl))) for code, fl, name in between]
        self.flag_a, self.flag_b = ui["flag"](fa), ui["flag"](fb)
        self.tag_a, self.tag_b = name_tag(na, self.flag_a, COL_A), name_tag(nb, self.flag_b, COL_B)
        self.near_a = self.A.anchor_near(self.focus, r_zoom)
        self.near_b = self.Bc.anchor_near(self.focus, r_zoom)
        self.between_near = [(cty, tag, cty.anchor_near(self.focus, r_zoom)) for cty, tag in self.between]
        self.ltag = line_tag(ltext, yes)
        self.card = question_card(na, nb)
        self.btn = {True: rc.yn_button(True), False: rc.yn_button(False)}
        self.btn_off = rc.yn_button(not yes, rc.OFF_COL)
        fs = 40
        while rfont(fs).getlength(fact) > 800 and fs > 26:
            fs -= 1
        body = join(emoji(femoji, 48), rtext(fact, fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(stick, 130)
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
        self.opener = fit(join(rtext(f"ONLY 1% GET #{N}", 88, fill=PINK, stroke=9), emoji("💀", 90)), 960) \
            if self.first else None
        self.nums = {k: rtext(str(k), 170, fill=PINK if k == 1 else (255, 255, 255), stroke=14) for k in (1, 2, 3)}
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        self.drop_at = [max(0.0, self.fly - 0.35), max(0.08, self.fly - 0.22)]
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        self.line_at = REVEAL_FLY + 0.05                     # the border / gap line starts drawing
        self.line_len = 0.5
        # sounds
        if not self.first:
            self.sounds.append((0.0, mv.sfx_whoosh(0.5), 0.8))
        for at in self.drop_at:
            self.sounds += [(at + 0.12, mv.sfx_pop(), 0.8), (at + 0.12, mv.sfx_click(), 0.4)]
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
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0 + 0.02, mq.sfx_glitch(), 0.4),
                        (rv0 + 0.1, mv.sfx_whoosh(0.6), 0.6),
                        (rv0 + self.line_at, mv.sfx_riser(self.line_len), 0.4),
                        (rv0 + self.line_at + self.line_len, mq.sfx_boom(), 0.5),
                        (rv0 + self.line_at + self.line_len, mv.sfx_pop(), 0.8)]
        if yes:
            self.sounds += [(rv0, mv.sfx_ding(), 1.0), (rv0 + 0.05, mq.sfx_pling(), 0.6),
                            (rv0 + self.line_at + self.line_len, mv.sfx_ding(), 0.7)]
        else:
            self.sounds += [(rv0, rc.sfx_buzzer(), 0.75), (rv0 + self.line_at + self.line_len, rc.sfx_buzzer(), 0.35)]
        if not self.last:
            self.sounds.append((self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6))
        if tts:
            v_a = tts.say(said, speed=1.12)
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
        rr = random.Random(idx * 41)
        cols = mm.flag_colours(self.flag_a)[:3] + mm.flag_colours(self.flag_b)[:3]
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1250, -400), rr.randint(12, 24), rr.choice(cols),
                      rr.uniform(0, 3)) for _ in range(60)]

    def camera(self, t):
        rv = t - self.reveal
        if rv <= 0:
            return self.cam.at(t)
        c0, R0, _ = self.cam.at(self.reveal - 1e-3)
        c1, R1 = self.rview
        k = clamp((rv - 0.1) / REVEAL_FLY)
        e = ease_in_out(k)
        ang = math.acos(min(1.0, float(c0 @ c1)))
        dip = min(0.8, ang * 2.0)                            # zoom out a little on long dives
        lr = math.log(R0) + (math.log(R1) - math.log(R0)) * e - dip * math.sin(math.pi * k)
        R = math.exp(lr) * (1 + 0.06 * ease_in_out(clamp((rv - 0.1 - REVEAL_FLY) / 2.5)))
        return G.slerp(c0, c1, e), R, 0.7 * math.sin(math.pi * k) * min(1.0, ang * 4 + 0.2)

    def anchor_at(self, t, far, near):
        """Name tags slide from the country's middle to the spot near the border during the dive."""
        rv = t - self.reveal
        if near is None or rv <= 0:
            return far
        e = ease_in_out(clamp((rv - 0.1) / REVEAL_FLY))
        return G.slerp(far, near, e)

    def render(self, t, header=True):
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
        if rv > 0:                                           # the two countries light up
            fa = clamp((rv - 0.2) / 0.35)
            for cty, _tag in self.between:
                ts.fill_polys(im, country_polys(cty, c, R), BETWEEN_COL, fa, 0.0, (200, 200, 215), 215, 3)
            ts.fill_polys(im, country_polys(self.Bc, c, R), COL_B, fa, 0.7, (255, 255, 255), 235, 4)
            ts.fill_polys(im, country_polys(self.A, c, R), COL_A, fa, 0.7, (255, 255, 255), 235, 4)
        im.alpha_composite(ui["shade"])
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        # the border or the gap
        mid = None
        tl = rv - self.line_at
        if tl > 0:
            k = ease_in_out(clamp(tl / self.line_len))
            if self.yes:
                mid = draw_runs(im, self.runs, c, R, k, 12 + 4 * beat_pulse(T), 0.75 + 0.25 * beat_pulse(T))
            else:
                mid = draw_gap(im, self.ga, self.gb, c, R, k)
        # name tags
        items = []
        for far, near, tag in ((self.A.anchor, self.near_a, self.tag_a), (self.Bc.anchor, self.near_b, self.tag_b)):
            x, y, vis = cap.project(self.anchor_at(t, far, near), c, R, GC)
            if vis and -200 < x < W + 200 and -200 < y < H + 200:
                items.append((tag, x, y))
        if rv > 0.5:
            for cty, tag, near in self.between_near:
                if near is not None:
                    x, y, vis = cap.project(near, c, R, GC)
                    if vis and 0 < x < W and 0 < y < H:
                        items.append((tag, x, y))
        avoid = []
        lt_xy = None
        if mid is not None:
            avoid.append((mid[0] - 14, mid[1] - 14, mid[2] + 14, mid[3] + 14))
            if tl > self.line_len * 0.9:
                lt_xy = place_line_tag(self.ltag, mid)
                avoid.append(rc.rect(*lt_xy, self.ltag, 8))
        placed = place_tags(items, avoid)
        for j, ((tag, _, _), (x, y)) in enumerate(zip(items, placed)):
            if j < 2:
                td = t - self.drop_at[j]
                if td <= 0:
                    continue
                s = ease_out_back(clamp(td / 0.25), 2.2)
                if rv <= 0:
                    for jj, b in enumerate(self.count_beats):
                        tb = t - b * B
                        if 0 <= tb < 0.3 and (j + jj) % 2 == 1:
                            s *= 1 + 0.08 * (1 - ease_out_cubic(tb / 0.3))
            else:
                s = ease_out_back(clamp((rv - 0.5) / 0.25), 2.0)
            if s > 0.01:
                paste_center(im, scaled(tag, s), x, y)
        if lt_xy is not None:
            kl = ease_out_back(clamp((tl - self.line_len * 0.9) / 0.25), 2.4)
            paste_center(im, scaled(self.ltag, kl * (1 + 0.03 * beat_pulse(T))), *lt_xy)
        d = ImageDraw.Draw(im)
        if header:
            paste_center(im, self.count, 92, 222)
            x0, x1, y, bh = 160, 1000, 222, 22
            frac = 1.0 if t < self.fly else max(0.0, 1 - (t - self.fly) / (self.reveal - self.fly))
            d.rounded_rectangle((x0 - 5, y - bh / 2 - 5, x1 + 5, y + bh / 2 + 5), 16, fill=INK + (235,))
            colr = (255, 255, 255) if frac > 0.6 else CYAN if frac > 0.3 else PINK
            if frac > 0.01:
                d.rounded_rectangle((x0, y - bh / 2, x0 + (x1 - x0) * frac, y + bh / 2), 11, fill=colr + (255,))
            paste_center(im, self.tag, x0 + self.tag.width / 2, 285)
            nk = self.idx if rv > 0 else self.idx - 1
            if nk > 0:
                sc = 1 + 0.5 * (1 - ease_out_cubic(rv / 0.25)) if 0 < rv < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc), x1 - stk.width / 2 + 10, 288)
        kc = 1.0 if self.first else ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if kc > 0.01:
            paste_center(im, scaled(self.card, kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y)
        # YES / NO
        cta_on = self.cta and rv > self.cta_at
        for j, val in enumerate((True, False)):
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
                paste_center(im, scaled(self.btn[val], s), gx, BTN_Y)
            elif val == self.yes:
                k = ease_out_cubic(clamp(rv / 0.3))
                px = gx + (W / 2 - gx) * k
                s = 1 + 0.18 * ease_out_back(clamp(rv / 0.3), 2.0) + 0.02 * beat_pulse(T)
                bs = ui["burst"].rotate(rv * 50, Image.BICUBIC)
                paste_center(im, scaled(bs, 0.9), px, BTN_Y, 0.85 * clamp(rv / 0.15))
                paste_center(im, scaled(self.btn[val], s), px, BTN_Y)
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
            paste_center(im, fit(scaled(self.banner, sc), 1040).rotate(-4, Image.BICUBIC, expand=True), W / 2,
                         NUM_Y, a)
        for j, b in enumerate(self.count_beats):
            tb = t - b * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y, a * 0.9)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.12 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if rv > 0:
            tc = tl - self.line_len
            if self.yes and mid is not None and tc > 0:      # confetti when the border is drawn
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = (mid[0] + mid[2]) / 2 + vx * tc, (mid[1] + mid[3]) / 2 + vy * tc + 2400 * tc * tc
                    if py < H:
                        w2 = sz * abs(math.cos(spin + tc * 9))
                        d = ImageDraw.Draw(im)
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=INK + (255,))
            sk = ease_out_back((rv - 1.3) / 0.25, 2.2)
            if sk > 0.01:
                paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                             935, 1290)
            fk = ease_out_back((rv - 1.1) / 0.3)
            if fk > 0.01 and not cta_on:
                paste_center(im, scaled(self.fact, fk), W / 2, FACT_Y)
            fl = 1 - clamp(rv / 0.14)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), ((255, 255, 255) if self.yes else (255, 60, 80)) +
                                             (int((190 if self.yes else 120) * fl),)))
            im = shake(im, 28 * (1 - rv / 0.35) if rv < 0.35 else 0, t)
            if rv < 0.18:
                im = rgb_split(im, 16 * (1 - rv / 0.18))
            te = tl - self.line_len
            if 0 < te < 0.18:                                # punch when the line is done
                im = shake(im, 14 * (1 - te / 0.18), t)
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
                card = self.cta_card.copy()
                tap = 1 - 0.18 * math.sin(math.pi * clamp((ct - 0.45) / 0.2))
                th = scaled(self.thumb, tap * (1 + 0.08 * beat_pulse(T))).rotate(10 * math.sin(ct * 7), Image.BICUBIC,
                                                                                 expand=True)
                paste_center(card, th, 98, 98)
                paste_center(im, scaled(card, k * (1 + 0.025 * beat_pulse(T))).rotate(-2, Image.BICUBIC,
                                                                                     expand=True), W / 2, CTA_Y)
        if self.level_up and t < 0.35:
            im = glitch(im, 1 - t / 0.35, int(t * 30) + self.idx * 7)
        out = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if out > 0 and not self.last:
            im = rgb_split(im, 20 * out)
        return im


def build(voice="am_adam"):
    tts = mv.TTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    globe = G.GlobeRenderer(W, H, world)
    countries, flags = {}, {}

    def country(code):
        if code not in countries:
            countries[code] = Country(world, code)
        return countries[code]

    def flag(fc):
        if fc not in flags:
            flags[fc] = Image.open(os.path.join(FLAG_DIR, fc + ".png")).convert("RGBA")
        return flags[fc]

    ui = {"globe": globe, "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "country": country, "flag": flag}
    rounds, view, prev = [], (G.unit(-5, 30), 520.0), ROUNDS[0][7]
    for i, r in enumerate(ROUNDS, 1):
        sc = Round(i, r, view, prev, ui, tts)
        rounds.append(sc)
        view, prev = sc.end_view, r[7]
    starts, t = [], 0.0
    for sc in rounds:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return rounds, starts, t, ui


def make_cover(scenes, ui, path):
    r = scenes[-1]                                           # France & Brazil: "obviously not"... yes
    im = r.render(r.count_beats[0] * B - 0.25, header=False)
    paste_center(im, fit(join(rtext("SHARE A", 96, stroke=9), rtext("BORDER?", 104, fill=GOLD, stroke=10),
                              emoji("🤝", 92), gap=16), 1010).rotate(-3, Image.BICUBIC, expand=True), W / 2, 200)
    paste_center(im, fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_border_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    quiet = a.stills or a.cover
    scenes, starts, total, ui = build(a.voice if not quiet else "none")
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  view R {sc.view[1]:5.0f}  "
              f"{'shared' if sc.yes else 'gap %.1f km' % sc.gap_km}")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "border_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"bq_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_border")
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
