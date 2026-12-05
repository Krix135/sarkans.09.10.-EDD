#!/usr/bin/env python3
""""WHICH IS BIGGER? Your map is lying to you" Short (1080x1920), no intro and no ending, about 45 s.

Six rounds. Each one starts on the usual flat world map (Mercator), where the two places are lit up pink and
orange, and you pick the bigger one before the 3-2-1. On the drop the flat map bends into the real globe, and
the first place lifts off and slides across the globe onto the second one, keeping its true size (it is
rotated over the sphere, so it shrinks or grows exactly as it would on a globe). Then the winner's button
lights up, a "14x BIGGER" stamp lands and a fun fact pops up. Easy to impossible; round 5 is the double bluff
(Greenland finally wins) and rounds 5-6 are red-alert rounds.

Areas (total area, rounded): Greenland 2,166,086 km2, Africa 30.37 million, UK 242,495, Madagascar 587,041,
Alaska 1,717,856, Brazil 8,515,767, Germany 357,022, Zimbabwe 390,757, Mexico 1,964,375, Sweden 450,295,
Cameroon 475,442. Borders: Natural Earth (public domain). Flags: public domain.

    python3 make_true_size_quiz.py
    python3 make_true_size_quiz.py --stills 1,4.5,6.5
    python3 make_true_size_quiz.py --cover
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
from make_map_quiz import GOLD, INK, PINK, CYAN, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, rounded_card, \
    scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
GC = (540, 940)                     # where the globe sits (and the middle of the map window)
WIN = (100, 610, 980, 1270)         # the window the two places are framed in
CARD_Y = 400
TAG_Y = 578
NUM_Y = 1345
BTN_Y = 1478
FACT_Y = 1615
HOOK_Y = 1745
COL_A = (255, 80, 150)
COL_B = (255, 165, 30)
OCEAN_FLAT = ((18, 44, 118), (30, 66, 156))
FLAG_DIR = os.path.join(HERE, "flags")
TIERS = mc.TIERS

AFRICA = ("AGO BDI BEN BFA BWA CAF CIV CMR COD COG COM CPV DJI DZA EGY ERI ETH GAB GHA GIN GMB GNB GNQ KEN LBR "
          "LBY LSO MAR MDG MLI MOZ MRT MWI NAM NER NGA RWA SAH SDN SDS SEN SLE SOL SOM STP SWZ TCD TGO TUN TZA "
          "UGA ZAF ZMB ZWE").split()


def alaska(ll):
    lon, lat = np.asarray(ll).mean(0)
    return lat > 50 and lon < -129


#  A (moves onto B), B, answer ("A" | "B"), tier, stamp, fact, spoken question, spoken answer
#  a side: (codes, ring filter, name, flag file or emoji)
ROUNDS = [
    ((("GRL",), None, "GREENLAND", "GL"), (tuple(AFRICA), None, "AFRICA", "🌍"), "B", "EASY", "14× BIGGER",
     "the USA, China and India all fit inside Africa", "Greenland, or Africa?", "Africa!"),
    ((("GBR",), None, "THE UK", "GB"), (("MDG",), None, "MADAGASCAR", "MG"), "B", "EASY", "2.4× BIGGER",
     "Madagascar is the 4th biggest island on Earth", "The U.K., or Madagascar?", "Madagascar!"),
    ((("USA",), alaska, "ALASKA", "AK"), (("BRA",), None, "BRAZIL", "BR"), "B", "MEDIUM", "5× BIGGER",
     "Brazil is bigger than the 48 lower US states", "Alaska, or Brazil?", "Brazil!"),
    ((("DEU",), None, "GERMANY", "DE"), (("ZWE",), None, "ZIMBABWE", "ZW"), "B", "HARD", "9% BIGGER",
     "on the usual world map, Germany looks 2× bigger", "Germany, or Zimbabwe?", "Zimbabwe!"),
    ((("GRL",), None, "GREENLAND", "GL"), (("MEX",), None, "MEXICO", "MX"), "A", "INSANE", "10% BIGGER",
     "Greenland finally wins one", "Greenland, or Mexico?", "Greenland! Finally!"),
    ((("SWE",), None, "SWEDEN", "SE"), (("CMR",), None, "CAMEROON", "CM"), "B", "IMPOSSIBLE", "6% BIGGER",
     "on the usual world map, Sweden looks 4× bigger", "Sweden, or Cameroon?", "Cameroon!"),
]
N = len(ROUNDS)
FIRST_LINE = "Which is bigger? Only one percent get number six! Greenland, or Africa?"
FACT_EMOJI = ["🤯", "🏝️", "😮", "🗺️", "😅", "🤯"]


# ----------------------------------------------------------------------------
# geometry
# ----------------------------------------------------------------------------
def merc(ll):
    ll = np.asarray(ll, float)
    lat = np.radians(np.clip(ll[..., 1], -85, 85))
    return np.radians(ll[..., 0]), np.log(np.tan(np.pi / 4 + lat / 2))


def rotate_axis(P, axis, ang):
    """Rodrigues rotation of points P (n,3) about a unit axis."""
    k = axis / np.linalg.norm(axis)
    c, s = math.cos(ang), math.sin(ang)
    return P * c + np.cross(k, P) * s + np.outer(P @ k, k) * (1 - c)


def move_points(P, frm, to, k):
    """Slide points over the sphere: first along the parallel, then along the meridian, keeping north up."""
    dlon = (to[0] - frm[0] + 180) % 360 - 180
    dlat = to[1] - frm[1]
    lon = frm[0] + dlon * k
    Q = rotate_axis(P, np.array([0.0, 0.0, 1.0]), math.radians(dlon * k))
    ax = G.unit(lon - 90.0, 0.0)                              # perpendicular to that meridian's plane
    return rotate_axis(Q, ax, math.radians(dlat * k))


class Region:
    """A place on the map: its rings as unit vectors and lon/lat, Mercator coordinates, its centre."""

    def __init__(self, world, codes, keep, name, flag):
        own = {world.codes.index(c) for c in codes}
        self.owners = own
        self.idx = [i for i in range(len(world.lens)) if world.owner[i] in own and
                    (keep is None or keep(world.ring_lonlat[i]))]
        self.P = [world.P[world.starts[i]:world.starts[i] + world.lens[i]] for i in self.idx]
        self.LL = [np.asarray(world.ring_lonlat[i], float) for i in self.idx]
        self.M = [merc(ll) for ll in self.LL]
        geom = unary_union([Polygon(ll).buffer(0) for ll in self.LL if len(ll) >= 4])
        self.center = (geom.centroid.x, geom.centroid.y)
        self.name = name
        if len(flag) == 2 and flag.isascii():
            self.flag = Image.open(os.path.join(FLAG_DIR, flag + ".png")).convert("RGBA")
            self.icon = None
        else:
            self.flag, self.icon = None, flag

    def badge(self, h):
        if self.flag is not None:
            f = self.flag.resize((int(self.flag.width * h / self.flag.height), h), Image.LANCZOS)
            out = Image.new("RGBA", (f.width + 6, f.height + 6), (255, 255, 255, 255))
            out.alpha_composite(f, (3, 3))
            return out
        return emoji(self.icon, h + 6)


def fit_merc(a, b):
    xs = np.concatenate([m[0] for m in a.M + b.M])
    ys = np.concatenate([m[1] for m in a.M + b.M])
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    s = min((WIN[2] - WIN[0]) / (x1 - x0), (WIN[3] - WIN[1]) / (y1 - y0))
    return (x0 + x1) / 2, (y0 + y1) / 2, s


def fit_R(c, pts, wx=440, wy=400, lo=400.0, hi=9000.0):
    """The globe radius that frames these points (ignoring the last 1.5%: tiny far islands may poke out)."""
    east, up, view = G.frame_axes(c)
    allp = np.concatenate(pts)
    dep = allp @ view
    m = dep > 0.05
    ex = np.percentile(np.abs(allp[m] @ east), 98.5)
    ey = np.percentile(np.abs(allp[m] @ up), 98.5)
    return float(np.clip(min(wx / ex, wy / ey), lo, hi))


class FlatWorld:
    """The world as flat colourful polygons, in Mercator, on the globe, or anywhere in between (the morph)."""

    def __init__(self, world, cols):
        self.w = world
        self.LL = np.concatenate([np.asarray(r, float) for r in world.ring_lonlat])
        self.MX, self.MY = merc(self.LL)
        self.cols = [tuple(int(0.58 * c + 0.42 * l) for c, l in zip(col, G.LAND)) for col in cols]

    def screen(self, P, MX, MY, k, mcam, ocam, shift=0.0):
        mx, my, s = mcam
        X = GC[0] + s * (MX + shift - mx)
        Y = GC[1] - s * (MY - my)
        if k <= 0:
            return X, Y, np.ones_like(X)
        c, R = ocam
        X1, Y1, dep = eq.project(c, R, GC, P)
        return X + (X1 - X) * k, Y + (Y1 - Y) * k, dep

    def draw(self, im, k, mcam, ocam, skip=None, grid=True):
        """skip: a boolean mask of rings not to draw (the two places, drawn on top separately)."""
        w = self.w
        lay = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(lay)
        if grid and k < 1:
            self.graticule(d, k, mcam, ocam)
        shifts = (0.0,) if k > 0.6 else (-2 * math.pi, 0.0, 2 * math.pi)
        for sh in shifts:
            X, Y, dep = self.screen(w.P, self.MX, self.MY, k, mcam, ocam, sh)
            minx, maxx = np.minimum.reduceat(X, w.starts), np.maximum.reduceat(X, w.starts)
            miny, maxy = np.minimum.reduceat(Y, w.starts), np.maximum.reduceat(Y, w.starts)
            vis = np.maximum.reduceat(dep, w.starts) > 0 if k > 0 else np.ones(len(w.starts), bool)
            on = (maxx > 0) & (minx < W) & (maxy > 0) & (miny < H) & ((maxx - minx) + (maxy - miny) > 2)
            for i in np.nonzero(on)[0]:
                a = 1.0 if vis[i] else max(0.0, 1 - 2.5 * k)
                if sh != 0.0:
                    a *= max(0.0, 1 - 2 * k)
                if a <= 0.02 or (skip is not None and skip[i]):
                    continue
                s0, n = w.starts[i], w.lens[i]
                pts = list(zip(X[s0:s0 + n].tolist(), Y[s0:s0 + n].tolist()))
                d.polygon(pts, fill=self.cols[w.owner[i]] + (int(255 * a),))
                d.line(pts + [pts[0]], fill=(255, 255, 255, int(150 * a)), width=2)
        im.alpha_composite(lay)

    def graticule(self, d, k, mcam, ocam):
        a = int(46 * (1 - k))
        for lon in range(-180, 181, 15):
            ll = np.stack([np.full(60, float(lon)), np.linspace(-84, 84, 60)], 1)
            self.polyline(d, ll, k, mcam, ocam, a)
        for lat in range(-75, 76, 15):
            ll = np.stack([np.linspace(-180, 180, 120), np.full(120, float(lat))], 1)
            self.polyline(d, ll, k, mcam, ocam, a)

    def polyline(self, d, ll, k, mcam, ocam, a):
        mx_, my_ = merc(ll)
        X, Y, dep = self.screen(G.unit(ll[:, 0], ll[:, 1]), mx_, my_, k, mcam, ocam)
        pts = [(x, y) for x, y, z in zip(X.tolist(), Y.tolist(), dep.tolist()) if z > 0]
        if len(pts) > 1:
            d.line(pts, fill=(200, 220, 255, a), width=2)


def region_polys(reg, k, mcam, ocam, P=None, dy=0.0):
    """Screen polygons of a region (optionally with moved points P), for the same projection as the map."""
    out = []
    for j in range(len(reg.idx)):
        pj = reg.P[j] if P is None else P[j]
        mx, my, s = mcam
        X = GC[0] + s * (reg.M[j][0] - mx)
        Y = GC[1] - s * (reg.M[j][1] - my)
        if k > 0:
            c, R = ocam
            X1, Y1, dep = eq.project(c, R, GC, pj)
            if dep.max() <= 0:
                continue
            X, Y = X + (X1 - X) * k, Y + (Y1 - Y) * k
        if len(X) > 2:
            out.append(list(zip(X.tolist(), (Y + dy).tolist())))
    return out


def fill_polys(im, polys, col, alpha=1.0, glow=0.0, edge=(255, 255, 255), fill_a=250, ew=4):
    if not polys:
        return
    if glow > 0:
        q = 3
        m = Image.new("L", (W // q, H // q))
        md = ImageDraw.Draw(m)
        for p in polys:
            md.polygon([(x / q, y / q) for x, y in p], fill=255)
        g = Image.new("RGBA", m.size, tuple(min(255, v + 50) for v in col) + (0,))
        g.putalpha(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(6))
                   .point(lambda v: int(v * glow * alpha)))
        im.alpha_composite(g.resize((W, H), Image.BILINEAR))
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    for p in polys:
        d.polygon(p, fill=col + (int(fill_a * alpha),))
    for p in polys:
        d.line(p + [p[0]], fill=edge + (int(255 * alpha),), width=ew)
    im.alpha_composite(lay)


def screen_box(polys):
    if not polys:
        return None
    xs = [x for p in polys for x, _ in p]
    ys = [y for p in polys for _, y in p]
    return min(xs), min(ys), max(xs), max(ys)


# ----------------------------------------------------------------------------
# cards
# ----------------------------------------------------------------------------
def fit(im, max_w=960):
    return scaled(im, min(1.0, max_w / im.width))


def question_card():
    a = join(rtext("WHICH IS", 74, stroke=7), rtext("BIGGER?", 96, fill=GOLD, stroke=9), emoji("🤔", 84), gap=14)
    b = join(rtext("in REAL life, not on the map", 40, fill=(205, 225, 255), stroke=4), emoji("🗺️", 42), gap=8)
    card = rounded_card(max(a.width, b.width) + 70, a.height + b.height + 12, 44, (14, 6, 40, 228),
                        outline=(255, 255, 255, 255), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 2 + a.height + b.height / 2)
    return fit(card, 1000)


def map_tag(text, e, col):
    body = join(emoji(e, 40), rtext(text, 38, stroke=4), gap=8)
    card = rounded_card(body.width + 34, body.height + 10, (body.height + 10) // 2, col + (240,),
                        outline=(255, 255, 255, 255), width=3)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def name_label(reg, col):
    body = join(reg.badge(34), rtext(reg.name, 40, stroke=4), gap=8)
    card = rounded_card(body.width + 30, body.height + 12, (body.height + 12) // 2, col + (245,),
                        outline=(255, 255, 255, 255), width=3)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def button(reg, col):
    w, h = 470, 128
    body = join(reg.badge(58), rtext(reg.name, 58, stroke=6), gap=14)
    card = rounded_card(w, h, 34, col + (255,), outline=(255, 255, 255, 255), width=6)
    paste_center(card, fit(body, w - 34), w / 2, h / 2)
    out = Image.new("RGBA", (w + 30, h + 34))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((15, 24, 15 + w, 24 + h), 34, fill=(0, 0, 20, 150))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    out.alpha_composite(card, (15, 10))
    return out


def fact_card(text, e):
    fs = 40
    while rfont(fs).getlength(text) > 820 and fs > 26:
        fs -= 1
    body = join(emoji(e, 46), rtext(text, fs, stroke=0), gap=12)
    card = rounded_card(body.width + 50, body.height + 20, (body.height + 20) // 2, INK + (232,),
                        outline=(255, 255, 255, 255), width=3)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


# ----------------------------------------------------------------------------
class Round(mv.Scene):
    def __init__(self, idx, r, ui, tts):
        super().__init__()
        a, b, ans, tier, stamp, fact, said, answer = r
        world = ui["world"]
        self.idx, self.ui, self.ans = idx, ui, ans
        self.first, self.last = idx == 0, idx == N - 1
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.A, self.Bx = Region(world, *a), Region(world, *b)
        self.mcam = fit_merc(self.A, self.Bx)
        cB = G.unit(*self.Bx.center)
        self.c0 = G.unit(*np.degrees(sphere_mid(self.A.center, self.Bx.center)))
        self.R0 = fit_R(self.c0, self.A.P + self.Bx.P)
        self.moved = [move_points(p, self.A.center, self.Bx.center, 1.0) for p in self.A.P]
        self.c1 = cB
        self.R1 = fit_R(cB, self.Bx.P + self.moved, wx=420, wy=370)
        self.skip = np.zeros(len(world.lens), bool)
        self.skip[self.A.idx + self.Bx.idx] = True
        cb0 = 8 if self.first else 6
        self.count_beats = [cb0, cb0 + 1, cb0 + 2]
        self.reveal = (cb0 + 3) * B
        self.dur = self.reveal + 7 * B
        self.morph = 0.55
        self.slide0, self.slide1 = 0.8, 2.05
        self.labels = (name_label(self.A, COL_A), name_label(self.Bx, COL_B))
        self.buttons = (button(self.A, COL_A), button(self.Bx, COL_B))
        self.stamp = fit(rtext(stamp, 108, fill=GOLD, stroke=11), 900)
        self.fact = fact_card(fact, FACT_EMOJI[idx])
        self.col, _ = TIERS[tier]
        self.count = rtext(f"{idx + 1}/{N}", 46, fill=GOLD if self.danger else (255, 255, 255), stroke=5)
        self.tagc = rounded_card(int(rfont(30).getlength(tier)) + 44, 48, 24, self.col + (255,), outline=INK + (255,),
                                 width=3)
        ImageDraw.Draw(self.tagc).text((self.tagc.width / 2, 25), tier, font=rfont(30), fill=INK, anchor="mm")
        self.banner = fit(join(rtext("ONLY 1% KNOW THIS", 80, fill=self.col, stroke=9), emoji("💀", 84)), 1000) \
            if self.danger else None
        self.opener = fit(join(rtext(f"ONLY 1% GET #{N}", 86, fill=PINK, stroke=9), emoji("💀", 88)), 960) \
            if self.first else None
        self.cta = None
        if idx == 3:
            self.cta = rounded_card(820, 150, 75, INK + (238,), outline=PINK + (255,), width=6)
            paste_center(self.cta, join(rtext("GOT 3/3 SO FAR? LIKE THIS VIDEO!", 44, stroke=5), emoji("👍", 56),
                                        gap=10), 410, 75)
        self.nums = {k: rtext(str(k), 128, fill=PINK if k == 1 else (255, 255, 255), stroke=12) for k in (1, 2, 3)}
        rr = random.Random(idx * 41)
        win_col = COL_A if ans == "A" else COL_B
        self.conf = [(rr.uniform(-1, 1) * 700, rr.uniform(-1300, -450), rr.randint(12, 24),
                      rr.choice([win_col, GOLD, (255, 255, 255), CYAN]), rr.uniform(0, 3)) for _ in range(50)]
        # sounds
        self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.7), (0.05, mv.sfx_pop(), 0.6)]
        if self.first:
            self.sounds += [(0.0, mq.sfx_boom(), 1.0)]
        for bt in range(2, cb0):
            self.sounds.append((bt * B, mv.sfx_click(), 0.28))
        for j, bt in enumerate(self.count_beats):
            self.sounds += [(bt * B, mq.sfx_tock(high=j == 2), 0.95), (bt * B, mv.sfx_click(), 0.4)]
            if self.danger:
                self.sounds.append((bt * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds += [(0.02, mq.sfx_glitch(), 0.7), (0.05, mq.sfx_levelup(), 0.45)]
        rv = self.reveal
        self.sounds += [(rv - 0.9 * B, mv.sfx_riser(0.9 * B), 0.5), (rv, mq.sfx_boom(), 0.9), (rv, mv.sfx_ding(), 0.7),
                        (rv + 0.02, mq.sfx_pling(), 0.5), (rv + 0.05, mv.sfx_whoosh(0.5), 0.55),
                        (rv + self.slide0, mv.sfx_whoosh(self.slide1 - self.slide0), 0.6),
                        (rv + self.slide1, mq.sfx_boom(), 0.8), (rv + self.slide1, mv.sfx_pop(), 0.8),
                        (rv + self.slide1 + 0.05, mq.sfx_pling(), 0.5)]
        if tts:
            self.voices.append((0.05, tts.say(FIRST_LINE if self.first else said, speed=1.2 if self.first else 1.1)))
            self.voices.append((rv + 0.05, tts.say(answer, speed=1.1)))

    # -------------------------------------------------------------------------
    def globe_cam(self, rv):
        """The globe camera after the reveal: framing both places, then following the slide."""
        k = ease_in_out(clamp((rv - self.slide0) / (self.slide1 - self.slide0 + 0.4)))
        c = G.slerp(self.c0, self.c1, k)
        R = math.exp(math.log(self.R0) * (1 - k) + math.log(self.R1) * k)
        R *= 1 - 0.03 * clamp((rv - self.slide1) / 1.2)
        return c, R

    def render(self, t):
        T = self.t0 + t
        rv = t - self.reveal
        ui, A, Bx = self.ui, self.A, self.Bx
        mx, my, s = self.mcam
        zin = 1.0 + 0.1 * (1 - ease_out_cubic(clamp(t / 0.6)))            # the map drops in
        zdrift = 1.0 + 0.025 * clamp(t / self.reveal)
        mcam = (mx, my, s * zin * zdrift)
        if rv <= 0:
            k = 0.0
        else:
            k = ease_in_out(clamp(rv / self.morph))
        ocam = self.globe_cam(max(0.0, rv))
        skip = self.skip
        if k < 1:                                              # the flat map (or the morph)
            im = ui["flat_bg"].copy()
            if k > 0:
                g = ui["globe"].render(*ocam, GC)
                im = Image.blend(im, g, clamp((k - 0.35) / 0.65))
            ui["flat"].draw(im, k, mcam, ocam, skip=skip)
        else:
            im = ui["globe"].render(*ocam, GC)
            ui["cmap_draw"](im, ocam, skip)
        pul = 0.5 + 0.5 * beat_pulse(T)
        pa = region_polys(A, k, mcam, ocam)
        pb = region_polys(Bx, k, mcam, ocam)
        moving = rv > self.slide0
        km = ease_in_out(clamp((rv - self.slide0) / (self.slide1 - self.slide0)))
        fill_polys(im, pb, COL_B, glow=0.7 * pul if rv <= 0 or self.ans == "B" else 0.3)
        if moving:                                             # A's ghost, then A sliding over the globe
            fill_polys(im, pa, (40, 30, 60), alpha=0.6, edge=(255, 255, 255), fill_a=120, ew=2)
            mp_ = [move_points(p, A.center, Bx.center, km) for p in A.P]
            lift = 18 * math.sin(math.pi * km)
            pm = region_polys(A, 1.0, mcam, ocam, P=mp_, dy=-lift)
            if lift > 1:
                sh = region_polys(A, 1.0, mcam, ocam, P=mp_)
                fill_polys(im, sh, (5, 0, 20), alpha=0.35, edge=(5, 0, 20), fill_a=160, ew=1)
            landed = rv > self.slide1
            fa = 0.72 if landed else 0.82
            glow = (0.9 * pul if self.ans == "A" else 0.4) if landed else 0.6
            fill_polys(im, pm, COL_A, alpha=1.0, glow=glow, fill_a=int(255 * fa), ew=5)
        else:
            fill_polys(im, pa, COL_A, glow=0.7 * pul)
        im.alpha_composite(ui["shade"])
        if t < 0.35 and not self.first:
            im.alpha_composite(cq.speed_lines(1 - t / 0.35, self.idx + 3, GC))
        if self.danger and rv <= 0 and t > 0.3:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if 0 < rv < self.morph:
            im = mm.zoom_blur(im, 0.35 * math.sin(math.pi * rv / self.morph))
        # the names on the map (before the reveal)
        if rv < 0.25:
            la = 1 - clamp(rv / 0.25) if rv > 0 else clamp((t - 0.25) / 0.25)
            for polys, lab in ((pa, self.labels[0]), (pb, self.labels[1])):
                bx = screen_box(polys)
                if bx and la > 0:
                    x = min(max((bx[0] + bx[2]) / 2, lab.width / 2 + 20), W - lab.width / 2 - 20)
                    y = min(max(bx[3] + lab.height / 2 + 6, WIN[1] + 40), WIN[3] + 20)
                    if bx[3] - bx[1] > 260:                    # big: put the name inside
                        y = (bx[1] + bx[3]) / 2
                    paste_center(im, lab, x, y, la)
        d = ImageDraw.Draw(im)
        # header
        paste_center(im, self.count, 92, 222)
        x0, x1, y, bh = 160 + self.tagc.width + 18, 1000, 222, 22
        frac = max(0.0, 1 - t / self.reveal)
        d.rounded_rectangle((x0 - 5, y - bh / 2 - 5, x1 + 5, y + bh / 2 + 5), 16, fill=INK + (235,))
        colr = (255, 255, 255) if frac > 0.6 else CYAN if frac > 0.3 else PINK
        if frac > 0.01:
            d.rounded_rectangle((x0, y - bh / 2, x0 + (x1 - x0) * frac, y + bh / 2), 11, fill=colr + (255,))
        paste_center(im, self.tagc, 158 + self.tagc.width / 2, y)
        paste_center(im, scaled(ui["card"], 1 + 0.015 * beat_pulse(T)), W / 2, CARD_Y)
        tag = ui["tag_map"] if rv < self.morph * 0.6 else ui["tag_globe"]
        kt = ease_out_back(clamp((rv - self.morph * 0.6) / 0.3), 2.2) if rv > self.morph * 0.6 else 1.0
        paste_center(im, scaled(tag, max(0.05, kt)), W / 2, TAG_Y)
        if self.banner is not None and 0.05 < t < 1.5:
            sc = 1 + 0.9 * (1 - ease_out_cubic(clamp(t / 0.16)))
            a = clamp(t / 0.06) * (1 - clamp((t - 1.2) / 0.25))
            paste_center(im, scaled(self.banner, sc).rotate(-4, Image.BICUBIC, expand=True), W / 2, HOOK_Y - 90, a)
        for j, bt in enumerate(self.count_beats):
            tb = t - bt * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.3 - 0.45 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y, a * 0.92)
        # the buttons
        for j, img in enumerate(self.buttons):
            key = "AB"[j]
            x = 285 + 510 * j
            kb = ease_out_back(clamp((t - 0.15 - 0.07 * j) / 0.3), 2.0) if self.first else 1.0
            sc, a = kb * (1 + 0.03 * beat_pulse(T)), 1.0
            if rv > 0:
                if key == self.ans:
                    sc = 1.08 + 0.05 * beat_pulse(T) + 0.25 * (1 - ease_out_cubic(clamp(rv / 0.25)))
                else:
                    sc, a = 0.9, 1 - 0.65 * clamp(rv / 0.2)
            if sc > 0.01:
                paste_center(im, scaled(img, sc), x, BTN_Y, a)
            if rv > 0 and key == self.ans:
                kc = ease_out_back(clamp((rv - 0.1) / 0.25), 2.4)
                paste_center(im, scaled(ui["check"], max(0.01, kc)), x + 205, BTN_Y - 58)
        lv = rv - self.slide1
        if lv > 0:                                             # the stamp lands
            ks = 1 + 1.2 * (1 - ease_out_cubic(clamp(lv / 0.18)))
            paste_center(im, scaled(self.stamp, ks * (1 + 0.03 * beat_pulse(T))).rotate(-5, Image.BICUBIC,
                                                                                         expand=True),
                         W / 2, NUM_Y, clamp(lv / 0.08))
        if rv > 0.9:
            kf = ease_out_back(clamp((rv - 0.9) / 0.3), 2.0)
            paste_center(im, scaled(self.fact, kf), W / 2, FACT_Y)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.35 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if self.cta is not None and 0.3 < t < self.reveal:
            kk = ease_out_back(clamp((t - 0.3) / 0.3), 2.0) * (1 - clamp((t - self.reveal + 0.25) / 0.25))
            if kk > 0.01:
                paste_center(im, scaled(self.cta, 0.95 * kk).rotate(-2, Image.BICUBIC, expand=True), W / 2, HOOK_Y)
        # punches
        if rv > 0:
            if rv < 0.12:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(170 * (1 - rv / 0.12)))))
            if rv < 0.3:
                im = shake(im, 22 * (1 - rv / 0.3), t)
            if rv < 0.16:
                im = rgb_split(im, 14 * (1 - rv / 0.16))
            if 0 < lv < 1.2:
                d = ImageDraw.Draw(im)
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = 540 + vx * lv, NUM_Y + vy * lv + 2400 * lv * lv
                    if py < H:
                        w2 = sz * abs(math.cos(spin + lv * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=tuple(cc) + (255,),
                                    outline=INK + (255,))
                if lv < 0.25:
                    im = shake(im, 20 * (1 - lv / 0.25), t + 1)
        else:
            for bt in self.count_beats:
                tb = t - bt * B
                if 0 <= tb < 0.14:
                    im = shake(im, (13 if self.danger else 8) * (1 - tb / 0.14), t)
                    im = rgb_split(im, 9 * (1 - tb / 0.14))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 30, 60, int(80 * (1 - tb / 0.2)))))
        if self.danger and t < 0.3:
            im = glitch(im, 1 - t / 0.3, int(t * 30) + self.idx * 7)
        if self.first and t < 0.2:                           # frame one slams in
            im.alpha_composite(Image.new("RGBA", (W, H), (180, 140, 255, int(100 * (1 - t / 0.2)))))
            im = rgb_split(shake(im, 26 * (1 - t / 0.2), t), 14 * (1 - t / 0.2))
        return im


def sphere_mid(a, b):
    """The point halfway between two lon/lat centres on the sphere, as (lon, lat) radians."""
    v = G.unit(*a) + G.unit(*b)
    v = v / np.linalg.norm(v)
    return math.atan2(v[1], v[0]), math.asin(v[2])


def flat_background():
    bg = mv.vgradient(W, H, OCEAN_FLAT[0], OCEAN_FLAT[1]).convert("RGBA")
    return bg


def build(voice="am_adam"):
    tts = mv.TTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    cmap = mcq.ColourMap(world)
    check = mv.circle(84, (40, 200, 90, 255))
    ImageDraw.Draw(check).line([(22, 44), (37, 59), (63, 28)], fill=(255, 255, 255, 255), width=10, joint="curve")
    flat = FlatWorld(world, cmap.cols)

    def cmap_draw(im, ocam, skip):
        c, R = ocam
        cmap.draw(im, c, R, GC, None, 0.6, 0.0)

    ui = {"world": world, "globe": G.GlobeRenderer(W, H, world), "cmap_draw": cmap_draw, "flat": flat,
          "flat_bg": flat_background(), "shade": mm.shade_overlay(0.8),
          "vig": [mc.red_vignette(i / 10) for i in range(11)], "card": question_card(), "check": check,
          "tag_map": map_tag("ON YOUR MAP", "🗺️", (40, 70, 160)), "tag_globe": map_tag("REAL SIZE", "🌍", (30, 150, 90))}
    scenes = [Round(i, r, ui, tts) for i, r in enumerate(ROUNDS)]
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    sc = scenes[0]                                           # Greenland vs Africa on the flat map
    mx, my, s = sc.mcam
    mcam = (mx, my, s * 1.05)
    im = ui["flat_bg"].copy()
    ui["flat"].draw(im, 0.0, mcam, (sc.c0, sc.R0), skip=sc.skip)
    pb, pa = region_polys(sc.Bx, 0, mcam, None), region_polys(sc.A, 0, mcam, None)
    fill_polys(im, pb, COL_B, glow=0.8)
    fill_polys(im, pa, COL_A, glow=0.8)
    im.alpha_composite(ui["shade"])
    for lab, xy in ((sc.labels[0], (440, 912)), (sc.labels[1], (628, 1282))):   # name tags under each shape
        paste_center(im, scaled(lab, 0.9), *xy)
    paste_center(im, fit(join(rtext("WHICH IS", 110, stroke=10), rtext("BIGGER?", 140, fill=GOLD, stroke=13)), 1010)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 320)
    paste_center(im, fit(join(rtext("your map is LYING", 84, fill=(255, 120, 170), stroke=8), emoji("😱", 84), gap=10),
                          980), W / 2, 470)
    paste_center(im, fit(join(rtext(f"ONLY 1% GET #{N}", 104, fill=PINK, stroke=11), emoji("💀", 100)), 1010),
                 W / 2, 1700)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_true_size_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    quiet = a.stills or a.cover
    scenes, starts, total, ui = build(a.voice if not quiet else "none")
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "true_size_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"ts_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_true_size")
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
