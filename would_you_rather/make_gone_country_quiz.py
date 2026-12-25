#!/usr/bin/env python3
""""COUNTRIES THAT DON'T EXIST ANYMORE (only people over 30 remember)" Short (1080x1920), maximum edit,
retro VHS look.

Each round the globe flies to a country that no longer exists: its old territory rises off the map as one
glowing piece filled with its old flag. Clues unlock on the beat: a VHS rewind counter spins back from 2026
and stops on the year it ended, its capital slides in, then the first letter lights up on the name tiles.
On the drop the name flips in and history plays out on the globe: the country CRACKS and its pieces fly
apart into today's countries (counted 1, 2, 3...), or the neighbour it merged with lights up and the two
melt into today's flag, or the new flag wipes over the old one when it was renamed. Then a rubber stamp
slams on: "REMEMBER IT? YOU'RE 40+". Scanlines, a VHS PLAY overlay and tape-glitch transitions throughout.
Hook intro (the Soviet Union shatters into 15 countries on frame one), EASY -> IMPOSSIBLE plus a bonus, one
like call-out after round 3, a "which generation are you" score screen that loops back to the start.
Borders: Natural Earth (public domain), old borders approximated. Flags: public domain (old_flags/ from
fetch_old_flags.py; the simple ones are drawn here).

    python3 fetch_old_flags.py          # once
    python3 make_gone_country_quiz.py
    python3 make_gone_country_quiz.py --stills 0,5,9
    python3 make_gone_country_quiz.py --cover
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
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

import brand  # noqa: E402
import christmas_music as xm  # noqa: E402
import globe as G  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_odd_emoji_winter as ow  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
TODAY = 2026
GC = (540, 1020)
FLAG_C = (192, 622)
AMP = 9
CARD_Y = 440
BADGE_C = (950, 615)
CLUE1_Y, CLUE2_Y = 1345, 1450
TILE_Y = 1565
AGE_Y = 1705
CTA_Y = 1700
SS = 1.25
TIERS = mc.TIERS
CTA_AFTER, CTA_LINE = (3,), mc.CTA_LINE
FLAG_DIR = os.path.join(HERE, "flags")
OLD_DIR = os.path.join(HERE, "old_flags")
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
VHS_O = (255, 178, 40)
GREEN = (60, 220, 120)
STAMP_RED = (215, 30, 45)
HILITE = (255, 64, 140)
PALETTE = [(255, 92, 150), (60, 200, 255), (255, 200, 60), (170, 110, 255), (70, 220, 140), (255, 140, 60),
           (255, 255, 255)]

# the inner German border and the old North/South Yemen border, roughly (lon, lat)
EAST_GERMANY = [(12.0, 55.5), (12.0, 54.6), (11.45, 54.30), (11.05, 54.10), (10.90, 53.95), (10.95, 53.80),
                (10.80, 53.65), (10.82, 53.50), (10.65, 53.38), (10.75, 53.28), (10.90, 53.22), (11.00, 53.15),
                (11.25, 53.12), (11.57, 53.04), (11.40, 52.95), (11.15, 52.90), (10.95, 52.80), (10.95, 52.60),
                (10.92, 52.45), (11.05, 52.25), (10.98, 52.05), (10.62, 51.88), (10.65, 51.70), (10.65, 51.58),
                (10.30, 51.48), (10.00, 51.35), (10.15, 51.17), (10.05, 50.98), (10.00, 50.83), (10.00, 50.65),
                (10.35, 50.48), (10.55, 50.34), (11.05, 50.32), (11.38, 50.52), (11.62, 50.40), (11.90, 50.42),
                (12.10, 50.30), (12.10, 49.5), (16.0, 49.5), (16.0, 55.5)]
SOUTH_VIETNAM = [(100.0, 16.9), (106.4, 16.95), (107.15, 17.12), (112.0, 17.12), (112.0, 5.0), (100.0, 5.0)]
SOUTH_YEMEN = [(43.40, 12.60), (43.75, 12.85), (44.05, 13.15), (44.40, 13.55), (44.70, 13.75), (45.05, 13.90),
               (45.35, 14.15), (45.55, 14.55), (45.75, 14.95), (46.05, 15.35), (46.40, 15.70), (46.70, 16.30),
               (46.90, 17.20), (46.90, 20.0), (56.5, 20.0), (56.5, 10.0), (43.40, 10.0)]

USSR = [("RUSSIA", "RUS"), ("KAZAKHSTAN", "KAZ"), ("UKRAINE", "UKR"), ("TURKMENISTAN", "TKM"),
        ("UZBEKISTAN", "UZB"), ("BELARUS", "BLR"), ("KYRGYZSTAN", "KGZ"), ("TAJIKISTAN", "TJK"), ("GEORGIA", "GEO"),
        ("AZERBAIJAN", "AZE"), ("LITHUANIA", "LTU"), ("LATVIA", "LVA"), ("ESTONIA", "EST"), ("MOLDOVA", "MDA"),
        ("ARMENIA", "ARM")]
YUGO = [("SERBIA", "SRB"), ("CROATIA", "HRV"), ("BOSNIA", "BIH"), ("SLOVENIA", "SVN"), ("N. MACEDONIA", "MKD"),
        ("MONTENEGRO", "MNE"), ("KOSOVO", "KOS")]

ROUNDS = [
    dict(name="SOVIET UNION", years=(1922, 1991), capital="MOSCOW", kind="split", pieces=USSR, flag="SU",
         info=("💥", "SPLIT INTO 15 COUNTRIES"), tier="EASY", prompt="What was this country called?",
         said="The Soviet Union! It split into fifteen countries.", sticker="😎"),
    dict(name="YUGOSLAVIA", years=(1918, 1992), capital="BELGRADE", kind="split", pieces=YUGO, flag="YU",
         info=("💥", "SPLIT INTO 6 COUNTRIES + KOSOVO"), tier="EASY", prompt="Next one! Name it!",
         said="Yugoslavia! It broke apart in the nineties.", sticker="🔥"),
    dict(name="CZECHOSLOVAKIA", years=(1918, 1992), capital="PRAGUE", kind="split",
         pieces=[("CZECHIA", "CZE"), ("SLOVAKIA", "SVK")], flag="CZ", info=("✂", "SPLIT INTO CZECHIA & SLOVAKIA"),
         tier="EASY", prompt="This one's easy!", said="Czechoslovakia! Now Czechia and Slovakia.", sticker="🤔"),
    dict(name="EAST GERMANY", years=(1949, 1990), capital="EAST BERLIN", kind="merge", pieces=[("EAST", "DDR")],
         partner=[("WEST GERMANY", "BRD")], flag="DD", now_flag="DE", info=("🤝", "MERGED INTO GERMANY"), tier="MEDIUM",
         prompt="Medium level!", said="East Germany! It joined West Germany.", sticker="😳"),
    dict(name="BURMA", years=(1948, 1989), capital="RANGOON", kind="rename", pieces=[("BURMA", "MMR")], flag="BU",
         now_flag="MM", info=("✏", "NOW CALLED MYANMAR"), tier="MEDIUM", prompt="What was it called?",
         said="Burma! Now it's called Myanmar.", sticker="🤯"),
    dict(name="SOUTH VIETNAM", years=(1955, 1975), capital="SAIGON", kind="merge", pieces=[("SOUTH", "VSO")],
         partner=[("NORTH VIETNAM", "VNO")], flag="VS", now_flag="VN", info=("🤝", "MERGED INTO VIETNAM"),
         tier="MEDIUM", prompt="Do you remember this one?", said="South Vietnam! It joined North Vietnam.",
         sticker="🔥"),
    dict(name="SERBIA AND MONTENEGRO", years=(2003, 2006), capital="BELGRADE", kind="split",
         pieces=[("SERBIA", ("SRB", "KOS")), ("MONTENEGRO", "MNE")], flag="CS",
         info=("✂", "SPLIT INTO SERBIA & MONTENEGRO"), tier="HARD", prompt="Hard level!",
         said="Serbia and Montenegro! They split in two thousand six.", sticker="😱"),
    dict(name="UPPER VOLTA", years=(1958, 1984), capital="OUAGADOUGOU", kind="rename",
         pieces=[("UPPER VOLTA", "BFA")], flag="HV", now_flag="BF", info=("✏", "NOW CALLED BURKINA FASO"),
         tier="HARD", prompt="Only real legends know this!", said="Upper Volta! Now it's Burkina Faso.", sticker="💀"),
    dict(name="SOUTH YEMEN", years=(1967, 1990), capital="ADEN", kind="merge", pieces=[("SOUTH", "YSU")],
         partner=[("NORTH YEMEN", "YNO")], flag="YD", now_flag="YE", info=("🤝", "MERGED INTO YEMEN"),
         tier="INSANE", prompt="Insane level!", said="South Yemen! It joined North Yemen.", sticker="🧠"),
    dict(name="UNITED ARAB REPUBLIC", years=(1958, 1961), capital="CAIRO", kind="split",
         pieces=[("EGYPT", "EGY"), ("SYRIA", "SYR")], flag="UAR", info=("✂", "SPLIT BACK INTO EGYPT & SYRIA"),
         tier="IMPOSSIBLE", prompt="Impossible level!", said="The United Arab Republic! Egypt and Syria together.",
         sticker="☠"),
    dict(name="TANGANYIKA", years=(1961, 1964), capital="DAR ES SALAAM", kind="merge",
         pieces=[("TANGANYIKA", "TZM")], partner=[("ZANZIBAR", "ZNZ")], flag="TA", now_flag="TZ",
         info=("🤝", "JOINED ZANZIBAR = TANZANIA"), tier="BONUS", prompt="Bonus! Only people over sixty know this!",
         said="Tan-gan-yeeka! It joined Zanzibar to make Tanzania.", sticker="👑"),
]
for _r in ROUNDS:
    _r.setdefault("flag", None)
    _r.setdefault("partner", [])
    _r.setdefault("now_flag", None)
INTRO_WORDS = ("Countries that don't exist anymore!", "Only people over thirty remember!", "Can you name them all?")
END_LINE = "How many did you get? Comment your score!"


def age_for(end):
    """'Remember it? You're N+': you'd have been about 5 when it ended."""
    return int((TODAY - end + 5) // 5 * 5)


# ----------------------------------------------------------------------------
# flags: downloaded (old_flags/) or drawn from the official designs
# ----------------------------------------------------------------------------
def star_pts(cx, cy, r, rot=-90.0, inner=0.382):
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * inner
        a = math.radians(rot + 36 * k)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def hstripes(cols, w=900, h=600, fr=None):
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    fr = fr or [1 / len(cols)] * len(cols)
    y = 0.0
    for c, f in zip(cols, fr):
        d.rectangle((0, round(y), w, round(y + f * h)), fill=c + (255,))
        y += f * h
    return im, d


def draw_flag(code):
    red, white, black = (206, 17, 38), (255, 255, 255), (0, 0, 0)
    if code == "YU":                                         # SFR Yugoslavia
        im, d = hstripes([(0, 56, 147), white, (222, 0, 0)], 1000, 500)
        d.polygon(star_pts(500, 262, 186), fill=(252, 209, 22, 255))
        d.polygon(star_pts(500, 262, 160), fill=(222, 0, 0, 255))
        return im
    if code == "CS":                                         # Serbia and Montenegro
        return hstripes([(0, 56, 147), white, (222, 0, 0)], 1000, 500)[0]
    if code == "HV":                                         # Upper Volta
        return hstripes([black, white, red])[0]
    if code in ("YD", "YE", "UAR"):
        im, d = hstripes([red, white, black])
        if code == "YD":                                     # South Yemen
            d.polygon([(0, 0), (330, 300), (0, 600)], fill=(55, 140, 215, 255))
            d.polygon(star_pts(110, 300, 72), fill=(206, 17, 38, 255))
        if code == "UAR":                                    # United Arab Republic
            for x in (300, 600):
                d.polygon(star_pts(x, 300, 80), fill=(0, 122, 61, 255))
        return im
    if code == "VS":                                         # South Vietnam
        return hstripes([(255, 218, 0), (218, 37, 29), (255, 218, 0), (218, 37, 29), (255, 218, 0), (218, 37, 29),
                         (255, 218, 0)], fr=[1 / 3, 1 / 15, 1 / 15, 1 / 15, 1 / 15, 1 / 15, 1 / 3])[0]
    if code == "TA":                                         # Tanganyika
        return hstripes([(30, 160, 60), (252, 209, 22), black, (252, 209, 22), (30, 160, 60)],
                        fr=[0.375, 1 / 24, 1 / 6, 1 / 24, 0.375])[0]
    if code == "BU":                                         # Burma 1974-2010 (fallback if not downloaded)
        w, h = 900, 500
        im = Image.new("RGBA", (w, h), (254, 0, 0, 255))
        d = ImageDraw.Draw(im)
        cw, ch = w / 2, h / 2
        d.rectangle((0, 0, cw, ch), fill=(0, 0, 139, 255))
        cx, cy = cw / 2, ch / 2
        for k in range(14):                                  # 14 stars in a ring
            a = 2 * math.pi * k / 14 - math.pi / 2
            d.polygon(star_pts(cx + 0.37 * ch * math.cos(a), cy + 0.37 * ch * math.sin(a), 0.065 * ch, 90 + 0),
                      fill=white + (255,))
        teeth = []                                           # cogwheel with 14 teeth
        for k in range(56):
            a = 2 * math.pi * k / 56
            rr = 0.25 * ch if (k // 2) % 2 == 0 else 0.205 * ch
            teeth.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(teeth, fill=white + (255,))
        d.ellipse((cx - 0.15 * ch, cy - 0.15 * ch, cx + 0.15 * ch, cy + 0.15 * ch), fill=(0, 0, 139, 255))
        d.line((cx, cy + 0.13 * ch, cx, cy - 0.1 * ch), fill=white + (255,), width=4)   # rice plant
        for j in range(4):
            yy = cy - 0.08 * ch + j * 0.045 * ch
            d.ellipse((cx - 0.05 * ch, yy - 0.015 * ch, cx - 0.005 * ch, yy + 0.015 * ch), fill=white + (255,))
            d.ellipse((cx + 0.005 * ch, yy - 0.015 * ch, cx + 0.05 * ch, yy + 0.015 * ch), fill=white + (255,))
        return im
    if code in ("TZ", "CD"):                                 # diagonal-band flags
        w, h = 900, 600
        im = Image.new("RGBA", (w, h), ((0, 163, 221) if code == "TZ" else (0, 127, 255)) + (255,))
        d = ImageDraw.Draw(im)
        if code == "TZ":
            d.polygon([(0, 0), (w, 0), (0, h)], fill=(30, 181, 58, 255))
        for (s, col) in ((0.2, (252, 209, 22)), (0.13, black if code == "TZ" else (206, 16, 33))):
            d.polygon([(-50, h + 50 - s * h * 0.5), (w - s * h * 0.5, -50), (w + 50, -50 + s * h * 0.5),
                       (s * h * 0.5, h + 50)], fill=col + (255,))
        if code == "CD":
            d.polygon(star_pts(150, 140, 95), fill=(247, 215, 0, 255))
        return im
    raise KeyError(code)


def load_flag(code):
    for d in (OLD_DIR, FLAG_DIR):
        p = os.path.join(d, code + ".png")
        if os.path.exists(p) and os.path.getsize(p) > 0:
            return Image.open(p).convert("RGBA")
    try:
        return draw_flag(code)
    except KeyError:
        print(f"!! flag {code} missing (run fetch_old_flags.py); using a placeholder")
        im = Image.new("RGBA", (900, 600), (90, 90, 90, 255))
        ImageDraw.Draw(im).text((450, 300), code, font=rfont(200), fill=(255, 255, 255), anchor="mm")
        return im


# ----------------------------------------------------------------------------
# geometry: old borders from today's countries
# ----------------------------------------------------------------------------
class Geo:
    def __init__(self):
        d = json.load(open(G.DATA))
        self.rings = {}
        for f in d["features"]:
            g = f["geometry"]
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            self.rings[f["properties"]["ADM0_A3"]] = [np.array(p[0], float) for p in polys]

    def shape(self, code):
        return unary_union([Polygon(r).buffer(0) for r in self.rings[code]])

    @staticmethod
    def to_rings(geom):
        out = []
        for p in getattr(geom, "geoms", [geom]):
            if p.geom_type == "Polygon" and p.area > 2e-4:
                out.append(np.array(p.exterior.coords, float))
        return out

    def piece(self, spec):
        if isinstance(spec, tuple):
            return [r for s in spec for r in self.piece(s)]
        if spec in ("DDR", "BRD"):
            east = Polygon(EAST_GERMANY)
            de = self.shape("DEU")
            return self.to_rings(de.intersection(east) if spec == "DDR" else de.difference(east))
        if spec in ("YSU", "YNO"):
            south = Polygon(SOUTH_YEMEN)
            ye = self.shape("YEM")
            return self.to_rings(ye.intersection(south) if spec == "YSU" else ye.difference(south))
        if spec in ("VSO", "VNO"):
            south = Polygon(SOUTH_VIETNAM)
            vn = self.shape("VNM")
            return self.to_rings(vn.intersection(south) if spec == "VSO" else vn.difference(south))
        if spec in ("TZM", "ZNZ"):
            rings = self.rings["TZA"]
            main = max(range(len(rings)), key=lambda i: len(rings[i]))

            def zanzibar(r):
                lon, lat = r.mean(0)
                return lon > 39.1 and lat > -6.6
            return [r for i, r in enumerate(rings) if (i != main and zanzibar(r)) == (spec == "ZNZ")]
        return list(self.rings[spec])


class Region:
    """An old country drawn over the globe: its pieces (today's countries) and, for a merge, its partner."""

    def __init__(self, geo, r, flag, new_flag):
        self.flag, self.new_flag = flag, new_flag
        self.n, self.np_ = len(r["pieces"]), len(r["partner"])
        self.labels = [p[0] for p in r["pieces"]] + [p[0] for p in r["partner"]]
        P, owner, lens = [], [], []
        for k, (_, spec) in enumerate(r["pieces"] + r["partner"]):
            for ring in geo.piece(spec):
                P.append(G.unit(ring[:, 0], ring[:, 1]))
                owner.append(k)
                lens.append(len(ring))
        self.P = np.concatenate(P)
        self.owner = np.array(owner)
        self.lens = np.array(lens)
        self.starts = np.concatenate([[0], np.cumsum(self.lens)[:-1]])
        self.main = [max(np.nonzero(self.owner == k)[0], key=lambda i: self.lens[i]) for k in range(self.n + self.np_)]
        self.size = [sum(self.lens[self.owner == k]) for k in range(self.n)]
        order = sorted(range(self.n), key=lambda k: -self.size[k])
        self.rank = {k: i for i, k in enumerate(order)}      # 1, 2, 3... badges go biggest first
        self.cols = [PALETTE[(self.rank[i] + 1) % 6] for i in range(self.n)]

    def view(self, fx=0.36, fy=0.18):
        idx = range(len(self.lens))
        big = max(self.lens)
        pts = np.concatenate([self.P[self.starts[i]:self.starts[i] + self.lens[i]] for i in idx
                              if self.lens[i] > 0.05 * big])
        c = pts.mean(0)
        c /= np.linalg.norm(c)
        east, up, view = G.frame_axes(c)
        sx, sy = np.abs(pts @ east).max(), np.abs(pts @ up).max()
        R = float(np.clip(min(fx * W / max(sx, 1e-3), fy * H / max(sy, 1e-3)), 520, 9000))
        return c, R

    def project(self, c, R, center):
        east, up, view = G.frame_axes(c)
        sx, sy, dep = self.P @ east, self.P @ up, self.P @ view
        hidden = dep < 0
        nrm = np.hypot(sx, sy)
        nrm[nrm == 0] = 1
        sx = np.where(hidden, sx / nrm, sx)
        sy = np.where(hidden, sy / nrm, sy)
        return center[0] * SS + R * SS * sx, center[1] * SS - R * SS * sy

    def draw(self, im, c, R, center, a=1.0, lift=0.0, flag_a=1.0, col_k=0.0, spread=0.0, crack=0.0, partner_a=0.0,
             new_k=0.0, wipe=None, glow=1.0):
        """Returns the screen centre of every piece (pieces first, then partners) and the old country's centre."""
        X, Y = self.project(c, R, center)
        SW, SH = int(W * SS), int(H * SS)
        nall = self.n + self.np_
        cen = []
        for k in range(nall):
            i = self.main[k]
            s, ln = self.starts[i], self.lens[i]
            cen.append(((X[s:s + ln].min() + X[s:s + ln].max()) / 2, (Y[s:s + ln].min() + Y[s:s + ln].max()) / 2))
        cen = np.array(cen)
        old = np.isin(self.owner, range(self.n))
        oxs = np.concatenate([X[self.starts[i]:self.starts[i] + self.lens[i]] for i in np.nonzero(old)[0]])
        oys = np.concatenate([Y[self.starts[i]:self.starts[i] + self.lens[i]] for i in np.nonzero(old)[0]])
        ob = (oxs.min(), oys.min(), oxs.max(), oys.max())
        oc = np.array([(ob[0] + ob[2]) / 2, (ob[1] + ob[3]) / 2])
        off = np.zeros((nall, 2))
        if spread > 0 and self.n > 1:
            dv = cen[:self.n] - oc
            dist = np.hypot(dv[:, 0], dv[:, 1])
            off[:self.n] = dv / (dist.max() + 1e-6) * spread * SS
        lp = lift * SS
        polys = {k: [] for k in range(nall)}
        base = {k: [] for k in range(nall)}
        for i in range(len(self.lens)):
            s, ln = self.starts[i], self.lens[i]
            xs, ys = X[s:s + ln], Y[s:s + ln]
            if (xs.max() - xs.min()) + (ys.max() - ys.min()) < 2:
                continue
            k = self.owner[i]
            ox, oy = off[k]
            polys[k].append(list(zip((xs + ox).tolist(), (ys + oy - lp).tolist())))
            base[k].append(list(zip((xs + ox).tolist(), (ys + oy).tolist())))
        shown = list(range(self.n)) + (list(range(self.n, nall)) if partner_a > 0.01 else [])
        q = 4                                                # glow + shadow at quarter resolution
        gm = Image.new("L", (SW // q, SH // q))
        gd = ImageDraw.Draw(gm)
        sm = Image.new("L", (SW // q, SH // q)) if lp > 0 else None
        sd = ImageDraw.Draw(sm) if sm is not None else None
        for k in shown:
            for p in polys[k]:
                gd.polygon([(x / q, y / q) for x, y in p], fill=255 if k < self.n else int(255 * partner_a))
            if sd is not None:
                for p in base[k]:
                    sd.polygon([(x / q, y / q) for x, y in p], fill=255 if k < self.n else int(255 * partner_a))
        out = Image.new("RGBA", (SW // q, SH // q))
        if sm is not None:
            sh = Image.new("RGBA", sm.size, (8, 4, 24, 0))
            sh.putalpha(sm.filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(v * 0.6 * a)))
            out.alpha_composite(sh)
        if glow > 0:
            gl = Image.new("RGBA", gm.size, (255, 120, 200, 0))
            gl.putalpha(gm.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(6))
                        .point(lambda v: int(v * 0.9 * a * glow)))
            out.alpha_composite(gl)
        im.alpha_composite(out.resize((W, H), Image.BILINEAR))
        wo = int(7 * SS)

        def fill_layer(keys, colour_of):
            lay = Image.new("RGBA", (SW, SH))
            d = ImageDraw.Draw(lay)
            for k in keys:                                   # outline under the fill: only the outer edge stays
                for p in polys[k]:
                    d.line(p + [p[0]], fill=(255, 255, 255, 255), width=wo, joint="curve")
            for k in keys:
                for p in polys[k]:
                    d.polygon(p, fill=colour_of(k) + (255,))
            return lay

        def mask_of(keys):
            m = Image.new("L", (SW, SH))
            d = ImageDraw.Draw(m)
            for k in keys:
                for p in polys[k]:
                    d.polygon(p, fill=255)
            return m

        def flag_over(lay, flag, m, box, alpha, cut=None):
            x0, y0, x1, y1 = box                           # cover the shape, keeping the flag's proportions
            kf = max((x1 - x0) * 1.04 / flag.width, (y1 - y0) * 1.04 / flag.height)
            fw, fh = max(2, int(flag.width * kf)), max(2, int(flag.height * kf))
            fl = flag.resize((fw, fh), Image.BILINEAR)
            fx, fy = int((x0 + x1) / 2 - fw / 2), int((y0 + y1) / 2 - fh / 2)
            fl_l = Image.new("RGBA", (SW, SH))
            fl_l.paste(fl, (fx, fy))
            mm_ = m.point(lambda v: int(v * alpha))
            if cut is not None:
                ImageDraw.Draw(mm_).rectangle((cut, 0, SW, SH), fill=0)
            fl_l.putalpha(mm_)
            lay.alpha_composite(fl_l)

        layer = Image.new("RGBA", (SW, SH))
        if partner_a > 0.01:
            pl = fill_layer(range(self.n, nall), lambda k: HILITE)
            if partner_a < 1:
                pl.putalpha(pl.getchannel("A").point(lambda v: int(v * partner_a)))
            layer.alpha_composite(pl)

        def piece_col(k):
            return tuple(int(HILITE[j] + (self.cols[k][j] - HILITE[j]) * col_k) for j in range(3))
        layer.alpha_composite(fill_layer(range(self.n), piece_col))
        box = (ob[0], ob[1] - lp, ob[2], ob[3] - lp)
        if flag_a > 0.01 and self.flag is not None:
            flag_over(layer, self.flag, mask_of(range(self.n)), box, flag_a)
        if self.new_flag is not None and wipe is not None and wipe > 0:
            cut = box[0] + (box[2] - box[0]) * wipe
            flag_over(layer, self.new_flag, mask_of(range(self.n)), box, 1.0, cut=None if wipe >= 1 else cut)
            if wipe < 1:                                     # a bright scan line runs across
                d = ImageDraw.Draw(layer)
                d.line((cut, box[1] - 20, cut, box[3] + 20), fill=(255, 255, 255, 160), width=int(14 * SS))
                d.line((cut, box[1] - 20, cut, box[3] + 20), fill=(255, 255, 255, 255), width=int(4 * SS))
        if self.new_flag is not None and new_k > 0.01:
            keys = range(nall)
            xs_ = [x for k in keys for p in polys[k] for x, _ in p]
            ys_ = [y for k in keys for p in polys[k] for _, y in p]
            flag_over(layer, self.new_flag, mask_of(keys), (min(xs_), min(ys_), max(xs_), max(ys_)), new_k)
        if crack > 0.01:                                     # cracks / seams along today's borders
            d = ImageDraw.Draw(layer)
            for k in range(self.n):
                for p in polys[k]:
                    d.line(p + [p[0]], fill=(255, 255, 255, int(255 * crack)), width=int(4 * SS))
        if a < 1:
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        im.alpha_composite(layer.resize((W, H), Image.BILINEAR))
        cen_s = [((cx + off[k][0]) / SS, (cy + off[k][1] - lp) / SS) for k, (cx, cy) in enumerate(cen)]
        return cen_s, (oc[0] / SS, oc[1] / SS - lift)


# ----------------------------------------------------------------------------
# VHS look
# ----------------------------------------------------------------------------
_MF = {}


def mfont(size):
    if size not in _MF:
        _MF[size] = ImageFont.truetype(MONO, size)
    return _MF[size]


def vtext(text, size, fill=VHS_O, ghost=True):
    """Monospace VHS on-screen text with a colour-bleed ghost."""
    f = mfont(size)
    l, t, r, b = f.getbbox(text)
    w, h = r - l + 24, b - t + 18
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    x, y = 12 - l, 8 - t
    d.text((x + 3, y + 4), text, font=f, fill=(0, 0, 0, 200))
    if ghost:
        d.text((x - 3, y), text, font=f, fill=(60, 220, 255, 140))
        d.text((x + 3, y), text, font=f, fill=(255, 40, 90, 140))
    d.text((x, y), text, font=f, fill=fill + (255,))
    return im


def tri(d, x, y, s, left, fill):
    if left:
        d.polygon([(x + s, y - s), (x + s, y + s), (x, y)], fill=fill)
    else:
        d.polygon([(x, y - s), (x, y + s), (x + s, y)], fill=fill)


def scanlines():
    a = np.zeros((H, W, 4), np.uint8)
    a[0::4, :, 3] = 34
    a[1::4, :, 3] = 14
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
    a[..., 3] = np.maximum(a[..., 3], (np.clip((r - 0.95) / 0.5, 0, 1) ** 1.6 * 150).astype(np.uint8))
    return Image.fromarray(a, "RGBA")


def tracking_noise(seed):
    r = np.random.default_rng(seed)
    a = np.zeros((90, W, 4), np.uint8)
    v = r.random((90, W))
    a[..., :3] = 255
    a[..., 3] = (np.where(v > 0.86, 1.0, 0.0) * np.sin(np.linspace(0, math.pi, 90))[:, None] * 120).astype(np.uint8)
    return Image.fromarray(a, "RGBA")


def vhs_glitch(im, k, seed):
    """Tape glitch: torn horizontal bands, colour bleed and a burst of tracking noise. k in 0..1."""
    if k <= 0.01:
        return im
    arr = np.asarray(im.convert("RGB")).copy()
    r = random.Random(seed)
    for _ in range(int(4 + 10 * k)):
        y0 = r.randrange(0, H - 40)
        hh = r.randrange(8, int(30 + 140 * k))
        arr[y0:y0 + hh] = np.roll(arr[y0:y0 + hh], r.randint(-int(90 * k), int(90 * k)), axis=1)
    out = Image.fromarray(arr).convert("RGBA")
    out = rgb_split(out, 16 * k)
    for j in range(2):
        out.alpha_composite(tracking_noise(seed * 3 + j), (0, r.randrange(0, H - 90)))
    return out


class VHS:
    """The overlay that sits on every frame: scanlines, vignette, PLAY and the tape counter."""

    def __init__(self):
        self.lines = scanlines()
        self.play = {}

    def osd(self, im, T, label="PLAY", blink=False):
        d = ImageDraw.Draw(im)
        if not blink or int(T * 2.5) % 2 == 0:
            if label == "PLAY":
                tri(d, 52, 140, 20, False, VHS_O + (255,))
            elif label == "REW":
                tri(d, 44, 140, 18, True, VHS_O + (255,))
                tri(d, 66, 140, 18, True, VHS_O + (255,))
            if label not in self.play:
                self.play[label] = vtext(label, 44)
            im.alpha_composite(self.play[label], (92, 140 - self.play[label].height // 2))
        ctr = vtext(f"SP {int(T // 60)}:{int(T % 60):02d}:{int((T * 30) % 30):02d}", 36, fill=(255, 255, 255))
        im.alpha_composite(ctr, (W - ctr.width - 34, 140 - ctr.height // 2))

    def finish(self, im, T, label="PLAY", blink=False, osd=True):
        im.alpha_composite(self.lines)
        y = int((T * 220) % (H + 400)) - 200                 # a faint tracking band drifting down
        band = tracking_noise(int(T * 12) % 7)
        band.putalpha(band.getchannel("A").point(lambda v: v // 3))
        im.alpha_composite(band, (0, max(-80, min(H - 10, y))))
        if osd:
            self.osd(im, T, label, blink)
        return im


# ----------------------------------------------------------------------------
# cards and sounds
# ----------------------------------------------------------------------------
def question_card():
    a = rtext("THIS COUNTRY DOESN'T EXIST ANYMORE", 42, stroke=5)
    b = join(rtext("WHAT WAS IT CALLED?", 70, fill=GOLD, stroke=8), emoji("👴", 64), gap=12)
    card = rounded_card(max(a.width, b.width) + 70, a.height + b.height + 34, 40, (16, 8, 40, 236),
                        outline=VHS_O + (255,), width=5)
    paste_center(card, a, card.width / 2, 16 + a.height / 2)
    paste_center(card, b, card.width / 2, 20 + a.height + b.height / 2)
    return card


_PANEL = {}


def rewind_panel(mode, text):
    """The year clue: a VHS deck display. mode: 'rew' (spinning back), 'stop' or 'play'."""
    key = (mode, text)
    if key in _PANEL:
        return _PANEL[key]
    w, h = 760, 104
    p = rounded_card(w, h, 26, (10, 8, 26, 240), outline=VHS_O + (255,), width=5)
    d = ImageDraw.Draw(p)
    if mode == "rew":
        tri(d, 40, h / 2, 20, True, VHS_O + (255,))
        tri(d, 64, h / 2, 20, True, VHS_O + (255,))
    elif mode == "stop":
        d.rectangle((44, h / 2 - 18, 80, h / 2 + 18), fill=VHS_O + (255,))
    else:
        tri(d, 48, h / 2, 22, False, VHS_O + (255,))
    t = vtext(text, 52 if len(text) <= 18 else 44)
    paste_center(p, t, 110 + (w - 130) / 2, h / 2 + 2)
    _PANEL[key] = p
    return p


def pill(e, text, outline, size=46, fill=(255, 255, 255)):
    body = join(emoji(e, size + 6), rtext(text, size, fill=fill, stroke=5), gap=12) if e else \
        rtext(text, size, fill=fill, stroke=5)
    body = scaled(body, min(1.0, 940 / body.width))
    card = rounded_card(body.width + 52, body.height + 24, (body.height + 24) // 2, (12, 8, 30, 240),
                        outline=outline + (255,), width=5)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def age_stamp(age):
    t = rtext(f"REMEMBER IT? YOU'RE {age}+", 58, fill=STAMP_RED + (255,), stroke=0)
    w, h = t.width + 60, t.height + 40
    s = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(s)
    d.rounded_rectangle((4, 4, w - 5, h - 5), 18, outline=STAMP_RED + (255,), width=7)
    d.rounded_rectangle((14, 14, w - 15, h - 15), 12, outline=STAMP_RED + (160,), width=2)
    s.alpha_composite(t, (30, 20))
    a = np.asarray(s.getchannel("A")).astype(np.float32)        # rubber-stamp speckle
    noise = np.random.default_rng(age).random(a.shape)
    a *= np.where(noise < 0.12, 0.35, 1.0)
    s.putalpha(Image.fromarray(a.astype(np.uint8)))
    under = Image.new("RGBA", (w + 20, h + 20))
    ImageDraw.Draw(under).rounded_rectangle((10, 10, w + 9, h + 9), 20, fill=(255, 255, 255, 222))
    under.alpha_composite(s, (10, 10))
    out = join(under, emoji("🧓" if age >= 60 else "👴", 104), gap=4)
    return out.rotate(-6, Image.BICUBIC, expand=True)


def flag_card(flag, box=(250, 170)):
    k = min(box[0] / flag.width, box[1] / flag.height)
    fl = flag.resize((int(flag.width * k), int(flag.height * k)), Image.LANCZOS)
    b = 10
    out = Image.new("RGBA", (fl.width + 2 * b, fl.height + 2 * b + 2 * AMP))
    ImageDraw.Draw(out).rectangle((0, AMP, out.width - 1, AMP + fl.height + 2 * b - 1), fill=(255, 255, 255, 255))
    out.paste(fl, (b, AMP + b), fl)
    return out


def wave(img, t, amp=AMP):
    """Wave the flag like it's on a pole: the left edge stays still, the ripple grows to the right."""
    a = np.asarray(img)
    h, w = a.shape[:2]
    x = np.arange(w)
    ph = 2 * np.pi * x / (w * 0.85) - t * 4.2
    grow = 0.25 + 0.75 * x / w
    dy = np.round(amp * np.sin(ph) * grow).astype(int)
    rows = np.clip(np.arange(h)[:, None] - dy[None, :], 0, h - 1)
    out = a[rows, x[None, :]].astype(np.float32)
    shade = 1 + 0.13 * np.cos(ph) * grow
    out[..., :3] = np.clip(out[..., :3] * shade[None, :, None], 0, 255)
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def number_badge(n, d, colour):
    b = mv.circle(d, (255, 255, 255, 255))
    inner = mv.circle(d - 8, colour + (255,))
    paste_center(b, inner, d / 2, d / 2)
    ImageDraw.Draw(b).text((d / 2, d / 2 + 2), str(n), font=rfont(int(d * 0.56)), fill=INK, anchor="mm")
    return b


def label_tag(text, colour):
    t = rtext(text, 40, fill=(255, 255, 255), stroke=6)
    card = rounded_card(t.width + 30, t.height + 14, (t.height + 14) // 2, colour + (240,), outline=INK + (255,),
                        width=4)
    paste_center(card, t, card.width / 2, card.height / 2)
    return card


def sfx_rewind(dur=0.5):
    """A tape rewinding: a fast rising warble with hiss."""
    t = np.arange(int(dur * SR)) / SR
    f = 900 + 2600 * (t / dur) ** 0.7 + 180 * np.sin(2 * np.pi * 23 * t)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.5
    n = mv.highpass(np.random.default_rng(4).standard_normal(len(t)), 3000) * 0.35
    env = np.minimum(1, t / 0.03) * np.minimum(1, (dur - t) / 0.04)
    x = (tone + n) * env
    return x / (np.abs(x).max() + 1e-9)


def sfx_clunk():
    """A VCR button: a mechanical clunk and a click."""
    t = np.arange(int(0.3 * SR)) / SR
    thud = np.sin(2 * np.pi * np.cumsum(90 + 140 * np.exp(-t * 50)) / SR) * np.exp(-t * 25)
    n = np.random.default_rng(6).standard_normal(len(t))
    click = mv.highpass(n, 2000) * np.exp(-t * 120) * 0.8
    click2 = np.zeros_like(t)
    i = int(0.09 * SR)
    click2[i:] = mv.highpass(n[:len(t) - i], 3000) * np.exp(-t[:len(t) - i] * 160) * 0.5
    x = thud + click + click2
    return x / (np.abs(x).max() + 1e-9)


def sfx_zip():
    t = np.arange(int(0.45 * SR)) / SR
    n = np.random.default_rng(9).standard_normal(len(t))
    teeth = np.sign(np.sin(2 * np.pi * np.cumsum(60 + 300 * t / 0.45) / SR))
    x = mv.highpass(n, 1500) * (0.5 + 0.5 * teeth) * np.sin(np.pi * t / 0.45)
    return x / (np.abs(x).max() + 1e-9)


# ----------------------------------------------------------------------------
# rounds
# ----------------------------------------------------------------------------
class Tiles(mm.Tiles):
    def draw(self, im, t_hint, t_reveal, t_first=-1.0):
        x0 = W / 2 - self.width / 2
        for i, (ch, x) in enumerate(self.pos):
            k_in = ease_out_back((t_hint - 0.02 * i) / 0.25)
            if k_in <= 0.01:
                continue
            tr = t_reveal - 0.035 * i
            pop = 1.0
            if tr > 0:
                if tr < 0.07:
                    img, sy = self.blank, 1 - tr / 0.07
                else:
                    img, sy = self.letter[ch], ease_out_back((tr - 0.07) / 0.15)
            else:
                img = self.hint[ch] if (i == 0 and t_first >= 0) else self.blank
                sy = 1.0
                if i == 0 and 0 <= t_first < 0.25:
                    pop = 1 + 0.6 * (1 - ease_out_cubic(t_first / 0.25))
            sy = max(0.05, sy) * min(1.0, k_in)
            s = self.T * min(1.0, k_in) * pop
            tile = img.resize((max(1, int(s)), max(1, int(self.T * sy * pop))), Image.BILINEAR)
            paste_center(im, tile, x0 + x, TILE_Y)


class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.r = idx, ui, r
        self.tier = tier = r["tier"]
        self.kind = r["kind"]
        self.bonus = tier == "BONUS"
        self.danger = tier in ("INSANE", "IMPOSSIBLE", "BONUS")
        self.cta = idx in CTA_AFTER
        v_q = tts.say(r["prompt"], speed=1.15) if tts else None
        v_a = tts.say(r["said"], speed=1.12) if tts else None
        q_len = len(v_q) / SR if v_q is not None else 1.4
        c0 = max(5 if self.bonus else 4, math.ceil((0.15 + q_len - 0.05) / B))
        n = 5 if self.bonus else 3
        self.count_beats = list(range(c0, c0 + n))
        self.reveal = (c0 + n) * B
        self.c1, self.c2, self.c3 = (b * B for b in self.count_beats[:3])
        self.cta_at = 2.9
        self.age_at = 2.0
        self.dur = math.ceil((self.reveal + 3.45) / B) * B
        if self.cta:
            self.dur = math.ceil((self.reveal + self.cta_at + 2.7) / B) * B
        self.region = Region(ui["geo"], r, load_flag(r["flag"]), load_flag(r["now_flag"]) if r["now_flag"] else None)
        self.gc, self.gR = self.region.view()
        self.fcard = flag_card(self.region.flag)
        self.ncard = flag_card(self.region.new_flag) if self.region.new_flag is not None else None
        lon_c = math.degrees(math.atan2(self.gc[1], self.gc[0]))
        lat_c = math.degrees(math.asin(max(-1.0, min(1.0, float(self.gc[2])))))
        self.g_from = G.unit(lon_c - 70, lat_c * 0.4)
        y0, y1 = r["years"]
        self.y_from, self.y_end = y0, y1
        self.cap = pill("🏛", f"CAPITAL: {r['capital']}", GOLD, fill=GOLD)
        self.info = pill(r["info"][0], r["info"][1], {"split": PINK, "merge": GREEN, "rename": CYAN}[self.kind])
        self.stamp = age_stamp(age_for(y1))
        self.tiles = Tiles(r["name"], False)
        self.sticker = emoji(r["sticker"], 140)
        self.tcol, e = TIERS[tier]
        self.count = rtext("BONUS" if self.bonus else f"{idx}/10", 46, fill=GOLD if self.bonus else (255, 255, 255),
                           stroke=5)
        self.tag = rounded_card(int(rfont(30).getlength(tier)) + 44, 48, 24, self.tcol + (255,), outline=INK + (255,),
                                width=3)
        ImageDraw.Draw(self.tag).text((self.tag.width / 2, 25), tier, font=rfont(30), fill=INK, anchor="mm")
        self.level_up = tier != prev_tier and idx > 1
        self.banner = None
        if self.level_up:
            label = "BONUS: ONLY 60+ KNOW IT" if self.bonus else f"{tier}!"
            self.banner = join(rtext(label, 70 if self.bonus else 100, fill=self.tcol, stroke=10), emoji(e, 96))
            self.sounds += [(0.0, mq.sfx_glitch(), 0.9), (0.02, mq.sfx_boom(), 0.6), (0.05, mq.sfx_levelup(), 0.6)]
        self.badge_q = mv.circle(140, (255, 255, 255, 255))
        ImageDraw.Draw(self.badge_q).text((70, 74), "?", font=rfont(96), fill=INK, anchor="mm")
        self.badges = {}
        for k in range(1, n + 1):
            bd = mv.circle(140, (255, 255, 255, 255))
            ImageDraw.Draw(bd).text((70, 74), str(k), font=rfont(100), fill=(235, 60, 75) if k == 1 else INK,
                                    anchor="mm")
            self.badges[k] = bd
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        rg = self.region
        if self.kind == "split" and rg.n > 3:
            self.nbadges = {k: number_badge(rg.rank[k] + 1, 58 if rg.n < 10 else 50, rg.cols[k]) for k in range(rg.n)}
        else:
            self.nbadges = None
        self.labels = [label_tag(lb, rg.cols[k] if k < rg.n else HILITE) for k, lb in enumerate(rg.labels)]
        if self.kind != "split":
            self.labels = [None] * rg.n + [label_tag(lb, HILITE) for lb in rg.labels[rg.n:]]
        # sounds
        self.sounds += [(0.0, sfx_clunk(), 0.9), (0.0, mv.sfx_whoosh(0.5), 0.8), (0.02, mq.sfx_glitch(), 0.5),
                        (0.6, mq.sfx_boom(), 0.7), (0.62, mv.sfx_pop(), 0.6)]
        self.sounds += [(self.c1 - 0.5, sfx_rewind(0.5), 0.75), (self.c1, sfx_clunk(), 1.0),
                        (self.c2, mv.sfx_pop(), 0.8), (self.c2, mv.sfx_whoosh(0.3), 0.5),
                        (self.c3, mq.sfx_pling(), 0.7), (self.c3, mv.sfx_click(), 0.8)]
        for j, b in enumerate(self.count_beats):
            self.sounds.append((b * B, mq.sfx_tock(high=j == n - 1), 0.9))
            if self.danger:
                self.sounds.append((b * B, sfx_heartbeat(), 0.85))
        if self.danger:
            self.sounds.append((self.count_beats[-1] * B, mq.sfx_boom(), 0.6))
        self.sounds.append((self.reveal - 1.2 * B, mv.sfx_riser(1.2 * B), 0.6))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 1.0), (rv0, mq.sfx_glitch(), 0.6), (rv0 + 0.02, mv.sfx_ding(), 0.7),
                        (rv0 + 0.25, sfx_clunk(), 0.6), (rv0 + 1.4, mv.sfx_pop(), 0.8),
                        (rv0 + self.age_at, mq.sfx_boom(), 0.7),
                        (rv0 + self.age_at, self.stamp_sound(), 1.0), (self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6)]
        if self.kind == "split":
            self.sounds += [(rv0 + 0.5, ow.sfx_ice_crack(), 1.0), (rv0 + 0.6, mq.sfx_boom(), 0.7)]
            for k in range(rg.n):
                self.sounds.append((rv0 + self.badge_at(rg.rank[k]), xm.sfx_chime(72 + 2 * min(rg.rank[k], 12)), 0.35))
        elif self.kind == "merge":
            self.sounds += [(rv0 + 0.5, mv.sfx_whoosh(0.4), 0.8), (rv0 + 0.6, mv.sfx_pop(), 0.8),
                            (rv0 + 0.9, sfx_zip(), 0.9), (rv0 + 1.25, mq.sfx_pling(), 0.7)]
        else:
            self.sounds += [(rv0 + 0.55, mv.sfx_whoosh(0.5), 0.9), (rv0 + 1.1, mv.sfx_ding(), 0.8)]
        for i in range(len(self.tiles.pos)):
            self.sounds.append((rv0 + 0.1 + 0.035 * i, mv.sfx_click(), 0.4))
        if tts:
            self.voices.append((0.15, v_q))
            self.voices.append((rv0 + 0.1, v_a))
            if self.cta:
                self.voices.append((rv0 + self.cta_at, tts.say(CTA_LINE, speed=1.12)))
        if self.cta:
            self.cta_card = rounded_card(820, 196, 98, INK + (238,), outline=VHS_O + (255,), width=6)
            paste_center(self.cta_card, rtext(f"GOT {idx}/{idx} SO FAR?", 52, fill=GOLD, stroke=5), 490, 64)
            paste_center(self.cta_card, rtext("LIKE THIS VIDEO!", 64, stroke=6), 490, 132)
            self.thumb = emoji("👍", 132)
            ca = rv0 + self.cta_at
            self.sounds += [(ca, mv.sfx_pop(), 0.9), (ca + 0.02, mq.sfx_pling(), 0.5), (ca + 0.45, mv.sfx_click(), 0.8)]
        rr = random.Random(idx * 71)
        self.conf = [(rr.uniform(-1, 1) * 700, rr.uniform(-1300, -450), rr.randint(12, 26), rr.choice(PALETTE[:6]),
                      rr.uniform(0, 3)) for _ in range(60)]

    @staticmethod
    def stamp_sound():
        import make_money_country_quiz as mny
        return mny.sfx_stamp()

    def badge_at(self, rank):
        return 0.75 + 0.9 * (rank / max(1, self.region.n - 1)) ** 0.8 if self.region.n > 1 else 0.75

    def camera(self, t):
        k = ease_in_out(clamp(t / 0.85))
        c = G.slerp(self.g_from, self.gc, k)
        R = math.exp(math.log(470) + (math.log(self.gR) - math.log(470)) * k)
        R *= 1 + 0.035 * clamp((t - 0.85) / 4)
        rv = t - self.reveal
        if rv > 0 and self.kind == "split":
            R *= 1 - 0.1 * ease_in_out(clamp((rv - 0.5) / 0.8))
        if rv > 0:
            R *= 1 + 0.05 * math.sin(math.pi * clamp(rv / 0.3))
        blur = (1 - clamp(abs(k - 0.5) * 2)) if t < 0.85 else 0.0
        return c, R, blur

    def region_state(self, t):
        rv = t - self.reveal
        st = dict(a=clamp((t - 0.55) / 0.15), lift=16 * ease_out_back(clamp((t - 0.6) / 0.3)))
        if rv <= 0:
            return st
        if self.kind == "split":
            st["crack"] = clamp((rv - 0.5) / 0.08) * (1 - clamp((rv - 0.95) / 0.3))
            st["spread"] = 0.1 * 900 * ease_out_back(clamp((rv - 0.6) / 0.6), 1.6) * min(1.0, self.gR / 900 + 0.4)
            st["col_k"] = clamp((rv - 0.6) / 0.3)
            st["flag_a"] = 1 - clamp((rv - 0.6) / 0.3)
        elif self.kind == "merge":
            st["partner_a"] = ease_out_cubic(clamp((rv - 0.5) / 0.25))
            st["crack"] = clamp((rv - 0.5) / 0.1) * (1 - clamp((rv - 1.05) / 0.3))
            st["new_k"] = ease_in_out(clamp((rv - 0.9) / 0.4))
        else:
            st["wipe"] = ease_in_out(clamp((rv - 0.55) / 0.55))
        return st

    def render(self, t, header=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        c, R, blur = self.camera(t)
        im = ui["globe"].render(c, R, GC)
        st = self.region_state(t)
        cen, oc = (None, None)
        if st["a"] > 0:
            cen, oc = self.region.draw(im, c, R, GC, **st)
        if blur > 0:
            im = mm.zoom_blur(im, blur)
        im.alpha_composite(ui["shade"])
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if t < 0.5:
            im.alpha_composite(cq.speed_lines(1 - t / 0.5, self.idx, GC))
        rg = self.region
        if rv > 0 and cen is not None:                       # labels and counting badges on the pieces
            if self.nbadges is not None:
                for k in range(rg.n):
                    tb = rv - self.badge_at(rg.rank[k])
                    if tb > 0:
                        kb = ease_out_back(clamp(tb / 0.2), 2.4)
                        paste_center(im, scaled(self.nbadges[k], kb), *cen[k])
            elif self.kind == "split":
                for k in range(rg.n):
                    kb = ease_out_back(clamp((rv - 0.8 - 0.12 * k) / 0.25), 2.0)
                    if kb > 0.01:
                        paste_center(im, scaled(self.labels[k], kb), *cen[k])
            elif self.kind == "merge":
                for k in range(rg.n, rg.n + rg.np_):
                    kb = ease_out_back(clamp((rv - 0.6) / 0.25), 2.0) * (1 - clamp((rv - 1.5) / 0.25))
                    if kb > 0.01:
                        x, y = cen[k]
                        lb = self.labels[k]
                        x = min(max(x, lb.width / 2 + 20), W - lb.width / 2 - 20)
                        paste_center(im, scaled(lb, kb), x, y - 10)
        d = ImageDraw.Draw(im)
        if header:
            paste_center(im, self.count, 92 + (20 if self.bonus else 0), 222)
            x0, x1, y, bh = 160 + (40 if self.bonus else 0), 1000, 222, 22
            frac = 1.0 if t < 0.3 else max(0.0, 1 - (t - 0.3) / (self.reveal - 0.3))
            d.rounded_rectangle((x0 - 5, y - bh / 2 - 5, x1 + 5, y + bh / 2 + 5), 16, fill=INK + (235,))
            colr = (255, 255, 255) if frac > 0.6 else VHS_O if frac > 0.3 else PINK
            if frac > 0.01:
                d.rounded_rectangle((x0, y - bh / 2, x0 + (x1 - x0) * frac, y + bh / 2), 11, fill=colr + (255,))
            paste_center(im, self.tag, x0 + self.tag.width / 2, 285)
            nk = self.idx if rv > 0 else self.idx - 1
            if nk > 0:
                sc = 1 + 0.5 * (1 - ease_out_cubic(rv / 0.25)) if 0 < rv < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc), x1 - stk.width / 2 + 10, 288)
        kc = ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if kc > 0.01:
            paste_center(im, scaled(ui["card"], kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y)
        # countdown badge, then the sticker
        if rv <= 0 and t > 0.45:
            badge = self.badge_q
            for j, b in enumerate(self.count_beats):
                tb = t - b * B
                if 0 <= tb < B:
                    badge = scaled(self.badges[len(self.count_beats) - j], 1 + 0.25 * (1 - ease_out_cubic(tb / 0.14)))
            kb = ease_out_back(clamp((t - 0.45) / 0.25), 2.0)
            paste_center(im, scaled(badge, kb * (1 + 0.06 * beat_pulse(T))), *BADGE_C)
        kf = ease_out_back(clamp((t - 0.5) / 0.3), 1.8)      # the old flag, waving in its frame
        if kf > 0.01:
            card, sx = self.fcard, 1.0
            if self.ncard is not None and rv > 0:            # it flips over to today's flag
                ch = 0.55 if self.kind == "rename" else 0.9
                fk = clamp((rv - ch) / 0.3)
                sx = abs(math.cos(math.pi * fk))
                if fk >= 0.5:
                    card = self.ncard
            wv = wave(card, T)
            wv = wv.resize((max(1, int(wv.width * sx)), wv.height), Image.BILINEAR)
            sc = kf * (1 + 0.03 * beat_pulse(T))
            paste_center(im, scaled(wv, sc).rotate(-6 + 2 * math.sin(T * 1.3), Image.BICUBIC, expand=True), *FLAG_C)
        sk = ease_out_back((rv - 0.4) / 0.25, 2.2) if rv > 0 else 0
        if sk > 0.01:
            paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                         *BADGE_C)
        # clue 1: the rewind counter, later the years
        tr = t - (self.c1 - 0.5)
        if tr > 0:
            if rv > 0.25:
                panel = rewind_panel("play", f"{self.y_from} - {self.y_end}")
            elif t < self.c1:
                k = ease_in_cubic(clamp(tr / 0.5))
                yr = int(round(TODAY + (self.y_end - TODAY) * k))
                panel = rewind_panel("rew", f"REWIND  {yr}")
            else:
                panel = rewind_panel("stop", f"ENDED IN {self.y_end}")
            kp = ease_out_back(clamp(tr / 0.2), 1.8)
            pop = 1 + 0.12 * (1 - ease_out_cubic(clamp((t - self.c1) / 0.15))) if t >= self.c1 else 1.0
            if 0.25 < rv < 0.4:
                pop = 1 + 0.12 * (1 - ease_out_cubic((rv - 0.25) / 0.15))
            paste_center(im, scaled(panel, kp * pop), W / 2 - (1 - min(1.0, kp)) * 500, CLUE1_Y)
        # clue 2: the capital, replaced by what happened
        if t >= self.c2 and rv < 0.4:
            kh = ease_out_back(clamp((t - self.c2) / 0.3), 1.8)
            out = ease_in_cubic(clamp((rv - 0.15) / 0.25)) if rv > 0 else 0
            paste_center(im, scaled(self.cap, max(0.01, kh)), W / 2 + (1 - min(1.0, kh)) * 600 - out * 900, CLUE2_Y)
        ki = ease_out_back((rv - 1.4) / 0.3, 2.0) if rv > 0 else 0
        if ki > 0.01:
            paste_center(im, scaled(self.info, ki * (1 + 0.02 * beat_pulse(T))), W / 2, CLUE2_Y)
        # clue 3: first letter on the tiles
        self.tiles.draw(im, t - 0.6, rv, t - self.c3 if t >= self.c3 else -1.0)
        if self.banner is not None and 0.05 < t < 1.0:
            tb = t - 0.05
            sc = 1 + 1.0 * (1 - ease_out_cubic(tb / 0.16))
            a = clamp(tb / 0.06) * (1 - clamp((tb - 0.7) / 0.25))
            paste_center(im, scaled(self.banner, sc).rotate(-4, Image.BICUBIC, expand=True), W / 2, CLUE1_Y, a)
        cta_on = self.cta and rv > self.cta_at
        if rv > 0:
            if oc is not None and rv > 0.55:                 # confetti out of the old country
                kc_ = rv - 0.55
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = oc[0] + vx * kc_, oc[1] + vy * kc_ + 2400 * kc_ * kc_
                    if py < H:
                        w2 = sz * abs(math.cos(spin + kc_ * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=INK + (255,))
            ka = rv - self.age_at
            if ka > 0 and not cta_on:                        # the age stamp slams on
                s = 1.7 - 0.7 * ease_out_cubic(clamp(ka / 0.12))
                paste_center(im, scaled(self.stamp, s * (1 + 0.015 * beat_pulse(T))), W / 2, AGE_Y,
                             min(1.0, ka / 0.06))
            fl = 1 - clamp(rv / 0.14)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 240, 220, int(200 * fl))))
            im = shake(im, 30 * (1 - rv / 0.35) if rv < 0.35 else 0, t)
            if self.kind == "split" and 0.5 < rv < 0.8:
                im = shake(im, 22 * (1 - (rv - 0.5) / 0.3), t + 1)
            if self.kind == "merge" and 0.9 < rv < 1.1:
                im = shake(im, 12 * (1 - (rv - 0.9) / 0.2), t + 1)
            if 0 <= ka < 0.15:
                im = shake(im, 18 * (1 - ka / 0.15), t + 2)
            if rv < 0.25:
                im = vhs_glitch(im, 1 - rv / 0.25, int(rv * 30) + self.idx * 13)
        else:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.15:
                    im = shake(im, 14 * (1 - tb / 0.15), t)
                    im = rgb_split(im, 12 * (1 - tb / 0.15))
            if 0 <= t - self.c1 < 0.1:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 220, 160, 70)))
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
        rewinding = self.c1 - 0.5 <= t < self.c1
        im = ui["vhs"].finish(im, T, "REW" if rewinding else "PLAY", blink=rewinding)
        if t < 0.22:
            im = vhs_glitch(im, 1 - t / 0.22, int(t * 30) + self.idx * 5)
        out = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if out > 0:
            im = vhs_glitch(rgb_split(mm.zoom_blur(im, 0.5 * out), 14 * out), out, int(t * 30))
        return im


# ----------------------------------------------------------------------------
# intro: the Soviet Union shatters on frame one
# ----------------------------------------------------------------------------
class Intro(mv.Scene):
    MONTAGE = (1, 3, 4)
    IC = (540, 1080)

    def __init__(self, ui, tts, rounds):
        super().__init__()
        self.ui, self.rounds = ui, rounds
        hb = 0.5 * B
        clips = [tts.say(w, speed=1.28) for w in INTRO_WORDS] if tts else None
        lens = [len(c) / SR for c in clips] if clips else [1.45, 1.4, 0.85]
        self.slams = [0.0, max(hb, math.ceil((lens[0] - 0.04) / hb - 1e-6) * hb)]
        self.slams.append(max(self.slams[1] + hb, math.ceil((self.slams[1] + lens[1] - 0.04) / hb - 1e-6) * hb))
        self.dur = max(8 * B, math.ceil((self.slams[2] + lens[2] + 0.15) / B) * B)
        if clips:
            for at, c in zip(self.slams, clips):
                self.voices.append((at, c))
        s0, s1, s2 = self.slams
        self.cut = (s2 - s1) / len(self.MONTAGE)
        self.t1a = fit(rtext("COUNTRIES THAT", 112, stroke=11), 1000)
        self.t1b = fit(rtext("DON'T EXIST ANYMORE", 104, fill=VHS_O, stroke=11), 1010)
        self.t2 = fit(join(rtext("ONLY PEOPLE OVER 30 REMEMBER", 70, fill=PINK, stroke=8), emoji("👴", 76), gap=10),
                      1010)
        self.l1 = fit(rtext("CAN YOU", 150, stroke=13), 990)
        self.l2 = fit(join(rtext("NAME THEM?", 140, fill=VHS_O, stroke=13), emoji("🤔", 120), gap=12), 1000)
        self.flags = [scaled(r.region.flag.resize((300, int(300 * r.region.flag.height / r.region.flag.width)),
                                                  Image.LANCZOS), 1.0) for r in rounds]
        self.flags = [self.framed(f) for f in self.flags]
        r0 = rounds[0]
        self.sounds += [(0.0, mq.sfx_boom(), 1.0), (0.0, sfx_clunk(), 1.0), (0.0, mq.sfx_glitch(), 0.7),
                        (0.0, mv.sfx_whoosh(0.3), 0.9), (0.4, ow.sfx_ice_crack(), 1.0), (0.5, mq.sfx_boom(), 0.8)]
        for k in range(r0.region.n):
            self.sounds.append((self.badge_at(r0.region.rank[k]), xm.sfx_chime(72 + 2 * min(r0.region.rank[k], 12)),
                                0.3))
        self.sounds += [(s1, mq.sfx_boom(), 0.9), (s1, sfx_rewind(0.4), 0.6)]
        for j in range(len(self.MONTAGE)):
            at = s1 + j * self.cut
            self.sounds += [(at, mv.sfx_whoosh(0.25), 0.6), (at, sfx_clunk(), 0.5)]
        self.sounds += [(s2 - 0.6, mv.sfx_riser(0.6), 0.5), (s2, mq.sfx_boom(), 1.0), (s2, mq.sfx_pling(), 0.6),
                        (self.dur - 0.3, mv.sfx_whoosh(0.4), 0.9)]

    @staticmethod
    def framed(f):
        out = Image.new("RGBA", (f.width + 16, f.height + 16))
        ImageDraw.Draw(out).rounded_rectangle((0, 0, out.width - 1, out.height - 1), 10, fill=(255, 255, 255, 255))
        out.alpha_composite(f, (8, 8))
        return out

    @staticmethod
    def badge_at(rank):
        return 0.6 + 0.75 * (rank / 14) ** 0.8

    def render(self, t):
        T = self.t0 + t
        s0, s1, s2 = self.slams
        ui = self.ui
        slam_at = max(at for at in self.slams if at <= t + 1e-9)
        ts = t - slam_at
        slam = 1 + (0.18 if slam_at == 0 else 0.3) * (1 - ease_out_cubic(clamp(ts / 0.22)))
        if t < s1:                                           # the Soviet Union shatters into 15
            r = self.rounds[0]
            rg = r.region
            k = ease_out_cubic(clamp(t / 0.3))
            R = r.gR * (2.2 - 1.2 * k) * (1 - 0.08 * ease_in_out(clamp((t - 0.5) / 0.8)))
            im = ui["globe"].render(r.gc, R, self.IC)
            st = dict(lift=16, crack=clamp((t - 0.4) / 0.06) * (1 - clamp((t - 0.9) / 0.3)),
                      spread=90 * ease_out_back(clamp((t - 0.5) / 0.6), 1.6), col_k=clamp((t - 0.5) / 0.3),
                      flag_a=1 - clamp((t - 0.5) / 0.3))
            cen, _ = rg.draw(im, r.gc, R, self.IC, **st)
            im.alpha_composite(ui["shade"])
            for kk in range(rg.n):
                tb = t - self.badge_at(rg.rank[kk])
                if tb > 0:
                    paste_center(im, scaled(r.nbadges[kk], ease_out_back(clamp(tb / 0.2), 2.4)), *cen[kk])
            sc = slam if slam_at == 0 else 1.0
            paste_center(im, scaled(self.t1a, sc).rotate(-2, Image.BICUBIC, expand=True), W / 2, 300)
            k2 = clamp((t - 0.12) / 0.01)
            if k2 > 0:
                paste_center(im, scaled(self.t1b, 1 + 0.25 * (1 - ease_out_cubic(clamp((t - 0.12) / 0.2))))
                             .rotate(2, Image.BICUBIC, expand=True), W / 2, 420)
            if 0.45 < t < 0.75:
                im = shake(im, 26 * (1 - (t - 0.45) / 0.3), t + 3)
        elif t < s2:                                         # montage: three more lost countries
            j = min(len(self.MONTAGE) - 1, int((t - s1) / self.cut))
            ct = t - s1 - j * self.cut
            r = self.rounds[self.MONTAGE[j]]
            R = r.gR * (1.12 - 0.12 * ease_out_cubic(clamp(ct / 0.2)))
            im = ui["globe"].render(r.gc, R, self.IC)
            r.region.draw(im, r.gc, R, self.IC, lift=16)
            im.alpha_composite(ui["shade"])
            paste_center(im, self.t1a, W / 2, 300)
            paste_center(im, self.t1b, W / 2, 420)
            fl = self.flags[self.MONTAGE[j]]
            kf = ease_out_back(clamp(ct / 0.18), 2.0)
            paste_center(im, scaled(fl, kf * 0.9).rotate(8 if j % 2 else -8, Image.BICUBIC, expand=True),
                         860 if j % 2 == 0 else 220, 1500)
            if ct < 0.1:
                im = vhs_glitch(im, 1 - ct / 0.1, j * 11 + 3)
        else:                                                # CAN YOU NAME THEM?
            tc = t - s2
            im = ui["globe"].render(G.unit(40 + 60 * tc, 35), 470, self.IC)
            im.alpha_composite(Image.new("RGBA", (W, H), INK + (120,)))
            n = len(self.flags)
            for j, fl in enumerate(self.flags):
                ang = j * (2 * math.pi / n) + 0.3
                rr = 180 + 760 * ease_out_cubic(clamp(tc / 0.8))
                paste_center(im, scaled(fl, 0.55).rotate(tc * 90 * (1 if j % 2 else -1), Image.BICUBIC, expand=True),
                             W / 2 + rr * math.cos(ang), 1000 + rr * math.sin(ang) * 0.9)
            k = 1 + 0.3 * (1 - ease_out_cubic(clamp(tc / 0.22)))
            paste_center(im, scaled(self.l1, k).rotate(-3, Image.BICUBIC, expand=True), W / 2, 880)
            paste_center(im, scaled(self.l2, k * (1 + 0.04 * beat_pulse(T))).rotate(3, Image.BICUBIC, expand=True),
                         W / 2, 1060)
            if tc < 0.08:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(170 * (1 - tc / 0.08)))))
        if t >= s1:
            paste_center(im, scaled(self.t2, slam if slam_at == s1 else 1.0).rotate(-2, Image.BICUBIC, expand=True),
                         W / 2, 560 if t < s2 else 330)
        im = shake(im, (34 if slam_at == 0 else 22) * (1 - ts / 0.25) if ts < 0.25 else 0, t)
        if t < 0.22:                                         # frame one: tape slams in
            fl = math.sin(math.pi * clamp(t / 0.14))
            if fl > 0.01:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 240, 220, int(120 * fl))))
        im = ui["vhs"].finish(im, T, "REW" if s1 <= t < s2 else "PLAY", blink=t < 0.6)
        if t < 0.22:                                         # (gentler on frame one so it still reads)
            im = vhs_glitch(im, 0.6 * (1 - t / 0.22), int(t * 30) + 1)
        if 0 <= t - s1 < 0.12 or 0 <= t - s2 < 0.12:
            im = rgb_split(im, 14)
        whip = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if whip > 0:
            im = vhs_glitch(rgb_split(mm.zoom_blur(im, whip), 24 * whip), whip, 99)
        return im


def fit(im, max_w=920):
    return scaled(im, min(1.0, max_w / im.width))


class Ending(mv.Scene):
    """Which generation are you? The score screen fades into the first frame so the Short loops."""

    def __init__(self, ui, intro, tts):
        super().__init__()
        self.ui, self.intro = ui, intro
        self.dur = 10 * B
        logo = Image.open(brand.round_logo()).convert("RGBA").resize((120, 120), Image.LANCZOS)
        self.brand = join(logo, rtext(brand.NAME, 60, stroke=6), gap=18)
        self.title = rtext("HOW MANY?", 124, fill=VHS_O, stroke=11)
        tiers = [("0-3", "Gen Alpha", "🍼"), ("4-5", "Gen Z", "📱"), ("6-7", "Millennial", "💾"),
                 ("8-9", "Gen X", "📼"), ("10", "Boomer", "👴")]
        self.rows = []
        for i, (sc, label, e) in enumerate(tiers):
            colr = GOLD if i == 4 else (255, 255, 255)
            row = rounded_card(780, 104, 52, INK + (215,), outline=(VHS_O if i == 4 else (90, 70, 130)) + (255,),
                               width=4)
            dr = ImageDraw.Draw(row)
            dr.text((44, 52), sc, font=rfont(60), fill=colr, anchor="lm")
            dr.text((210, 52), label, font=rfont(60, "SemiBold"), fill=colr, anchor="lm")
            row.alpha_composite(emoji(e, 60), (780 - 96, 22))
            self.rows.append(row)
        self.bonus = join(rtext("+ bonus = TIME TRAVELLER", 54, fill=GOLD, stroke=6), emoji("⏳", 56))
        self.cta = join(rtext("comment your score", 58, stroke=6), emoji("👇", 62))
        self.sounds += [(0.0, mv.sfx_whoosh(0.8), 0.7), (0.0, sfx_rewind(0.5), 0.5), (B, mq.sfx_levelup(), 0.9)]
        for i in range(5):
            self.sounds.append(((1.5 + 0.5 * i) * B, mv.sfx_pop(), 0.7))
        self.sounds.append((5 * B, mq.sfx_pling(), 0.7))
        if tts:
            self.voices.append((0.3, tts.say(END_LINE, speed=1.12)))

    def render(self, t):
        T = self.t0 + t
        im = self.ui["globe"].render(G.unit(-60 - 30 * (self.dur - t), 18), 520, (540, 1220))
        out = clamp((t - (self.dur - 0.45)) / 0.4)
        a = 1 - out
        im.alpha_composite(Image.new("RGBA", (W, H), INK + (int(170 * clamp((t - 0.2) / 0.3) * a),)))
        paste_center(im, self.brand, W / 2, 330, clamp((t - B) / 0.2) * a)
        paste_center(im, scaled(self.title, ease_out_back((t - B) / 0.25) * (1 + 0.03 * beat_pulse(T))), W / 2, 490,
                     a)
        for i, row in enumerate(self.rows):
            k = ease_out_cubic((t - (1.5 + 0.5 * i) * B) / 0.2)
            if k > 0:
                paste_center(im, row, W / 2 + (1 - k) * 160, 650 + i * 122, k * a)
        paste_center(im, scaled(self.bonus, ease_out_back((t - 4.5 * B) / 0.25)), W / 2, 1285, a)
        paste_center(im, scaled(self.cta, ease_out_back((t - 5 * B) / 0.25) * (1 + 0.03 * math.sin(t * 8))),
                     W / 2, 1385, a)
        n = len(self.intro.flags)                            # every lost flag, hopping on the beat
        for j, fl in enumerate(self.intro.flags):
            row, col = (0, j) if j < 6 else (1, j - 6)
            k = ease_out_back((t - (2 + 0.15 * j) * B) / 0.25, 2.0)
            if k > 0.01:
                cols = 6 if row == 0 else n - 6
                x = W / 2 + (col - (cols - 1) / 2) * 165
                hop = 18 * abs(math.sin(math.pi * (T / B + j * 0.37)))
                paste_center(im, scaled(fl, 0.44 * k).rotate(6 * math.sin(T * 3 + j), Image.BICUBIC, expand=True),
                             x, 1545 + row * 135 - hop, a)
        im = self.ui["vhs"].finish(im, T, "PLAY")
        if t < 0.2:
            im = vhs_glitch(im, 1 - t / 0.2, 5)
        if out > 0:
            first = self.intro.render(0.0)
            first.putalpha(first.getchannel("A").point(lambda v: int(v * out)))
            im.alpha_composite(first)
        return im


def build(voice="am_adam", voice_pack=None):
    if voice_pack:
        tts = cq.Voices(voice_pack.split(","))
    else:
        tts = mv.TTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    ui = {"globe": G.GlobeRenderer(W, H, world), "geo": Geo(), "shade": mm.shade_overlay(0.7),
          "vig": [mc.red_vignette(i / 10) for i in range(11)], "card": question_card(), "vhs": VHS()}
    rounds, prev = [], ROUNDS[0]["tier"]
    for i, r in enumerate(ROUNDS, 1):
        rounds.append(Round(i, r, prev, ui, tts))
        prev = r["tier"]
    intro = Intro(ui, tts, rounds)
    scenes = [intro, *rounds, Ending(ui, intro, tts)]
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    r = scenes[1]
    rg = r.region
    im = ui["globe"].render(r.gc, r.gR * 1.02, (540, 1060))
    cen, _ = rg.draw(im, r.gc, r.gR * 1.02, (540, 1060), lift=16, crack=0.9, spread=34, flag_a=1.0)
    im.alpha_composite(ui["shade"])
    intro = scenes[0]
    for j, (k, x, y, rot) in enumerate([(0, 860, 690, -9), (1, 175, 1480, -10), (3, 540, 1560, 6),
                                        (4, 905, 1480, 10)]):
        paste_center(im, scaled(intro.flags[k], 0.85).rotate(rot, Image.BICUBIC, expand=True), x, y)
    paste_center(im, fit(rtext("COUNTRIES THAT", 116, stroke=11), 1000).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 290)
    paste_center(im, fit(rtext("DON'T EXIST ANYMORE", 110, fill=VHS_O, stroke=11), 1010)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 420)
    paste_center(im, fit(join(rtext("ONLY PEOPLE OVER 30 REMEMBER", 70, fill=PINK, stroke=8), emoji("👴", 76),
                              gap=10), 1010).rotate(2, Image.BICUBIC, expand=True), W / 2, 1760)
    im = ui["vhs"].finish(im, 12.0, "PLAY")
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_gone_country_quiz.mp4"))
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
        make_cover(scenes, ui, os.path.join(HERE, "gone_country_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"gone_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_gone_country")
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
