#!/usr/bin/env python3
""""GUESS THE 8 COUNTRIES BY THEIR MISSING LETTERS" Short (1080x1920), maximum edit, airport look.

Part 3 of the missing-letters series (school, food, now countries). Everything happens over a slowly
drifting vintage world map. The title is an airport sign; the puzzle is a split-flap DEPARTURES board:
on every new round all the flaps clatter round and land on the next country, with its missing letters left
as blank flaps; on the drop the blank flaps whirr and land on the missing letters in yellow, and the
board's status flips from BOARDING to ARRIVED. The timer is a plane flying along a dotted route to a pin.
On the right, an airplane window shows clouds rushing past while you think; on the reveal the clouds part
and the globe zooms in on the country, which fills with its flag. The answer flies into a passport, next
to the country's flag, and an entry stamp slams on. Big outlined captions glow in colour as they're
spoken. Easy to genius; Colombia is the one everyone spells "Columbia"; #8 is the "only 1%" one (red
alert, FINAL CALL flashing on the board). A like note after round 3 and a boarding pass with traveller
ranks that loops back to the start. About 46 seconds.
Map data: Natural Earth (public domain). Flags: public domain (flags/).

    python3 make_country_letters_quiz.py
    python3 make_country_letters_quiz.py --stills 0,5,9
    python3 make_country_letters_quiz.py --cover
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

import globe as G  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_food_letters_quiz as fl  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_letters_quiz as ml  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import join  # noqa: E402
from make_map_quiz_crazy import beat_pulse, sfx_heartbeat, shake  # noqa: E402
from make_missing_letters_quiz import ink, fit, sticky, float_cam, red_tints  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
PEN = (24, 30, 48)
NAVY = (22, 40, 110)
RED = (204, 36, 46)
AIR_Y = (255, 204, 20)                      # airport-sign yellow
FLAP = (34, 36, 40)
BANNER_Y = 172
CAP_Y = 330
BOARD_C = (540, 575)
ROUTE_Y = 790
LIST_X, LIST_Y0, LIST_DY = 64, 915, 98
PAD_BOX = (24, 820, 736, 1720)
WIN_C = (900, 1150)                         # the airplane window
WIN_IN = (226, 318)                         # its glass
TAG_Y = 885
GUESS = 7
POST = 3
FLY_AT = 0.6
NFLAP = 11
FLAG_DIR = os.path.join(HERE, "flags")
fl.CAP_Y = CAP_Y

WORDS = [  # word, shown pattern, tier, flag, map code, how the narrator says it
    ("BRAZIL", "B_AZ_L", "EASY", "BR", "BRA", "Brazil!"),
    ("CANADA", "C_N_D_", "EASY", "CA", "CAN", "Canada!"),
    ("PORTUGAL", "P_RT_G_L", "MEDIUM", "PT", "PRT", "Portugal!"),
    ("COLOMBIA", "C_L_MB_A", "MEDIUM", "CO", "COL", "Colombia!"),
    ("SWITZERLAND", "SW_TZ_RL_ND", "HARD", "CH", "CHE", "Switzerland!"),
    ("PHILIPPINES", "PH_L_PP_N_S", "HARD", "PH", "PHL", "Philippines!"),
    ("KAZAKHSTAN", "K_Z_KHST_N", "INSANE", "KZ", "KAZ", "Kazak-stan!"),
    ("KYRGYZSTAN", "K_RG_ZST_N", "GENIUS", "KG", "KGZ", "Keer-giz-stan!"),
]
N = len(WORDS)
NW = ml.NUM_WORDS[N - 1]
TIER_COL = ml.TIER_COL
INTRO = [(f"Can you guess these {NW} countries from their missing letters?",
          ["CAN YOU GUESS", f"THESE {N} COUNTRIES", "FROM THEIR MISSING LETTERS?"]),
         (f"Only a real traveller gets {NW} out of {NW}!", ["ONLY A REAL TRAVELLER", f"GETS {N} OUT OF {N}!"]),
         ("Let's go!", ["LET'S GO!"])]
END = ("How many did you get? Comment below!", ["HOW MANY", "DID YOU GET?", "COMMENT BELOW!"])
TWIST = {"COLOMBIA": "NOT \"COLUMBIA\"!"}


def load_flag(code):
    return Image.open(os.path.join(FLAG_DIR, code + ".png")).convert("RGBA")


# ----------------------------------------------------------------------------
# the background: a vintage world map that drifts slowly
# ----------------------------------------------------------------------------
class WorldMap:
    def __init__(self):
        mw, mh = 3840, 1920
        im = Image.new("RGBA", (mw, mh), (52, 108, 140, 255))
        d = ImageDraw.Draw(im, "RGBA")
        for lon in range(-180, 181, 15):                     # graticule
            x = (lon + 180) / 360 * mw
            d.line((x, 0, x, mh), fill=(255, 255, 255, 34), width=3)
        for lat in range(-75, 76, 15):
            y = (90 - lat) / 180 * mh
            d.line((0, y, mw, y), fill=(255, 255, 255, 34), width=3)
        d.line((0, mh / 2, mw, mh / 2), fill=(255, 236, 170, 70), width=5)       # the equator
        data = json.load(open(G.DATA))
        shade = Image.new("L", (mw, mh))
        sd = ImageDraw.Draw(shade)
        polys = []
        for f in data["features"]:
            g = f["geometry"]
            for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
                r = np.array(poly[0])
                pts = list(zip(((r[:, 0] + 180) / 360 * mw).tolist(), ((90 - r[:, 1]) / 180 * mh).tolist()))
                if len(pts) > 2:
                    polys.append(pts)
                    sd.polygon(pts, fill=255)
        glow = Image.new("RGBA", (mw, mh), (150, 210, 225, 0))   # shallow water along the coasts
        glow.putalpha(shade.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(10))
                      .point(lambda v: v * 120 // 255))
        im.alpha_composite(glow)
        for pts in polys:
            d.polygon(pts, fill=(226, 208, 160, 255))
            d.line(pts + [pts[0]], fill=(150, 116, 74, 255), width=3)
        rng = np.random.default_rng(4)                       # paper grain and a soft vignette
        g = rng.normal(0, 1, (mh // 6, mw // 6)).astype(np.float32)
        g = np.asarray(Image.fromarray(((g * 18) + 128).clip(0, 255).astype(np.uint8)).resize((mw, mh),
                                                                                              Image.BICUBIC),
                       np.float32) / 128 - 1
        a = np.asarray(im).astype(np.float32)
        a[..., :3] *= (1 + 0.05 * g[..., None])
        self.map = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")
        self.mw = mw
        v = np.zeros((H, W, 4), np.uint8)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
        v[..., 3] = (np.clip((r - 0.6) / 0.7, 0, 1) * 150).astype(np.uint8)
        self.vig = Image.fromarray(v, "RGBA")
        self.cache = {}

    def render(self, T):
        x0 = int((1540 + 22 * T) % self.mw)                  # starts over the Atlantic, drifts east
        key = x0 // 2
        if key not in self.cache:
            if x0 + W <= self.mw:
                im = self.map.crop((x0, 0, x0 + W, H))
            else:
                im = Image.new("RGBA", (W, H))
                im.paste(self.map.crop((x0, 0, self.mw, H)), (0, 0))
                im.paste(self.map.crop((0, 0, W - (self.mw - x0), H)), (self.mw - x0, 0))
            im.alpha_composite(self.vig)
            if len(self.cache) > 400:
                self.cache.clear()
            self.cache[key] = im
        return self.cache[key].copy()


def airport_sign():
    l1 = ink(f"GUESS THE {N} COUNTRIES", 70, fill=(255, 255, 255))
    l2 = join(ink("BY THEIR MISSING LETTERS", 50, fill=AIR_Y), emoji("✈️", 54), gap=12)
    w = max(l1.width, l2.width) + 90
    h = l1.height + l2.height + 52
    out = Image.new("RGBA", (w + 60, h + 60))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((30, 40, 30 + w, 40 + h), 18, fill=(0, 0, 0, 130))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    body = rounded_card(w, h, 18, (18, 20, 26, 255), outline=(120, 126, 136, 255), width=5)
    bd = ImageDraw.Draw(body)
    for x in (16, w - 16):                                   # rivets
        for y in (16, h - 16):
            bd.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(150, 156, 166, 255))
    bd.line((40, 20 + l1.height + 6, w - 40, 20 + l1.height + 6), fill=AIR_Y + (160,), width=3)
    paste_center(body, l1, w / 2, 18 + l1.height / 2)
    paste_center(body, l2, w / 2, 26 + l1.height + l2.height / 2 + 4)
    out.alpha_composite(body, (30, 30))
    return out


# ----------------------------------------------------------------------------
# the split-flap departures board
# ----------------------------------------------------------------------------
class Board:
    CHARS = "ABCDEFGHIJKLMNOPRSTUVWXYZ"

    def __init__(self):
        self.slot = 88
        fw, fh = 78, 112
        self.fw, self.fh = fw, fh
        self.cache = {}
        self.w = NFLAP * self.slot + 60
        self.h = fh + 132
        frame = rounded_card(self.w, self.h, 22, (14, 15, 18, 250), outline=(96, 100, 110, 255), width=5)
        fd = ImageDraw.Draw(frame)
        fd.rectangle((14, 14, self.w - 14, 58), fill=(28, 30, 36, 255))
        self.frame = frame
        self.hdr_l = {}
        self.status = {}

    def flap(self, ch, col=(255, 255, 255), q=False, hinge=0.0):
        key = (ch, col, q, round(hinge, 2))
        if key in self.cache:
            return self.cache[key]
        fw, fh = self.fw, self.fh
        im = Image.new("RGBA", (fw, fh))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, fw - 1, fh / 2 - 2), 8, fill=(44, 46, 52, 255))
        d.rounded_rectangle((0, fh / 2 + 1, fw - 1, fh - 1), 8, fill=(34, 36, 40, 255))
        if ch.strip():
            t = ink(ch, 84, fill=col)
            paste_center(im, t, fw / 2, fh / 2 + 2)
        elif q:
            paste_center(im, ink("?", 54, fill=(150, 126, 40)), fw / 2, fh / 2 + 2)
        d.line((0, fh / 2 - 1, fw, fh / 2 - 1), fill=(8, 8, 10, 255), width=4)          # the hinge
        d.rectangle((2, fh / 2 - 7, 7, fh / 2 + 5), fill=(90, 92, 100, 255))
        d.rectangle((fw - 8, fh / 2 - 7, fw - 3, fh / 2 + 5), fill=(90, 92, 100, 255))
        if hinge > 0:                                        # the top half falling: darken it, squash it
            top = im.crop((0, 0, fw, fh // 2))
            sq = top.resize((fw, max(1, int(fh // 2 * (1 - hinge)))), Image.BILINEAR)
            im.paste((0, 0, 0, 0), (0, 0, fw, fh // 2))
            ImageDraw.Draw(im).rounded_rectangle((0, 0, fw - 1, fh / 2 - 2), 8, fill=(30, 32, 36, 255))
            im.alpha_composite(sq, (0, fh // 2 - sq.height))
            sh = Image.new("RGBA", (fw, fh // 2), (0, 0, 0, int(110 * hinge)))
            im.alpha_composite(sh, (0, 0))
        self.cache[key] = im
        return im

    def cells(self, word):
        pad = (NFLAP - len(word)) // 2
        return [" "] * pad + list(word) + [" "] * (NFLAP - len(word) - pad), pad

    def draw(self, im, word, pattern, t_in, rv, idx, status, status_col, flash=0.0, prev=None, scale=1.0):
        """t_in: time since the board started flipping to this word; rv: time since the reveal."""
        b = self.frame.copy()
        cells, pad = self.cells(word)
        pcells, _ = self.cells(pattern)
        prevc = self.cells(prev)[0] if prev else [" "] * NFLAP
        rng = random.Random(idx * 97)
        for i in range(NFLAP):
            x = 30 + i * self.slot + self.slot / 2
            y = 74 + self.fh / 2
            target, shown = cells[i], pcells[i]
            missing = shown == "_"
            # flip in: every flap whirrs through letters and lands on the new one, left to right
            k = t_in - 0.03 * i
            dur = 0.28 + 0.06 * rng.random()
            if k < 0:
                img = self.flap(prevc[i])
            elif k < dur:
                step = int(k / 0.034)
                ch = self.CHARS[(i * 7 + step * 5 + idx) % len(self.CHARS)] if (target.strip() or prevc[i].strip()) \
                    else " "
                img = self.flap(ch, hinge=(k % 0.034) / 0.034)
            elif missing:
                r = rv - 0.04 * (pcells[:i + 1].count("_") - 1)
                if r <= 0:
                    img = self.flap(" ", q=True)
                elif r < 0.3:
                    step = int(r / 0.034)
                    img = self.flap(self.CHARS[(i * 3 + step * 7) % len(self.CHARS)], col=AIR_Y,
                                    hinge=(r % 0.034) / 0.034)
                else:
                    img = self.flap(target, col=AIR_Y)
            else:
                img = self.flap(target)
            paste_center(b, img, x, y)
        bd = ImageDraw.Draw(b)
        hdr = ink(f"FLIGHT FQ{idx + 1:03d}", 32, fill=AIR_Y)
        b.alpha_composite(hdr, (28, 20))
        gate = ink(f"GATE {idx + 1}", 32, fill=AIR_Y)
        b.alpha_composite(gate, (self.w - gate.width - 28, 20))
        st = ink(status, 32, fill=status_col)
        sx = self.w / 2 - st.width / 2
        if flash > 0:
            bd.rounded_rectangle((sx - 14, 16, sx + st.width + 14, 56), 8, fill=(200, 20, 30, int(255 * flash)))
        b.alpha_composite(st, (int(sx), 20))
        out = Image.new("RGBA", (b.width + 40, b.height + 40))
        sh = Image.new("RGBA", out.size)
        ImageDraw.Draw(sh).rounded_rectangle((20, 30, 20 + b.width, 30 + b.height), 22, fill=(0, 0, 0, 140))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
        out.alpha_composite(b, (20, 20))
        paste_center(im, scaled(out, scale) if scale != 1 else out, *BOARD_C)


# ----------------------------------------------------------------------------
# the plane timer, the window, the passport
# ----------------------------------------------------------------------------
class Route:
    def __init__(self):
        self.x0, self.x1 = 110, 880
        self.plane = emoji("✈️", 84)
        self.pin = emoji("📍", 72)

    def pt(self, k):
        x = self.x0 + (self.x1 - self.x0) * k
        y = ROUTE_Y - 52 * math.sin(math.pi * k)
        return x, y

    def draw(self, im, frac_done, warn=False):
        d = ImageDraw.Draw(im, "RGBA")
        n = 40
        for j in range(n):
            k0, k1 = j / n, (j + 0.55) / n
            p0, p1 = self.pt(k0), self.pt(k1)
            done = k0 < frac_done
            col = ((255, 90, 90) if warn else AIR_Y) if done else (255, 255, 255)
            d.line((p0, p1), fill=(0, 0, 0, 120), width=11)
            d.line((p0, p1), fill=col + (255,), width=7)
        paste_center(im, self.pin, self.x1 + 6, ROUTE_Y - 30)
        x, y = self.pt(frac_done)
        dx = (self.pt(min(1, frac_done + 0.01))[0] - self.pt(max(0, frac_done - 0.01))[0])
        dy = (self.pt(min(1, frac_done + 0.01))[1] - self.pt(max(0, frac_done - 0.01))[1])
        ang = -math.degrees(math.atan2(dy, dx))
        sh = Image.new("RGBA", self.plane.size, (0, 0, 0, 0))
        sh.putalpha(self.plane.getchannel("A").point(lambda v: v * 90 // 255))
        paste_center(im, sh.rotate(ang - 45, Image.BICUBIC, expand=True), x + 10, y + 18)
        paste_center(im, self.plane.rotate(ang - 45, Image.BICUBIC, expand=True), x, y)


class Window:
    """An airplane window: clouds rushing past, or (on the reveal) the globe zooming in on the country."""

    def __init__(self, world):
        iw, ih = WIN_IN
        self.iw, self.ih = iw, ih
        m = Image.new("L", (iw * 3, ih * 3))
        ImageDraw.Draw(m).rounded_rectangle((0, 0, iw * 3 - 1, ih * 3 - 1), iw * 3 // 2, fill=255)
        self.mask = m.resize((iw, ih), Image.LANCZOS)
        ow, oh = iw + 64, ih + 64
        frame = Image.new("RGBA", (ow + 40, oh + 40))
        sh = Image.new("RGBA", frame.size)
        ImageDraw.Draw(sh).rounded_rectangle((26, 30, 26 + ow, 30 + oh), ow // 2, fill=(0, 0, 0, 140))
        frame.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
        body = rounded_card(ow, oh, ow // 2, (236, 238, 242, 255), outline=(170, 174, 184, 255), width=4)
        inner = rounded_card(iw + 22, ih + 22, (iw + 22) // 2, (196, 200, 208, 255))
        paste_center(body, inner, ow / 2, oh / 2)
        frame.alpha_composite(body, (20, 20))
        self.frame = frame
        sky = np.zeros((ih, iw, 4), np.uint8)
        k = np.linspace(0, 1, ih)[:, None]
        sky[..., 0] = (90 + 120 * k).astype(np.uint8)
        sky[..., 1] = (160 + 70 * k).astype(np.uint8)
        sky[..., 2] = (235 + 15 * k).astype(np.uint8)
        sky[..., 3] = 255
        self.sky = Image.fromarray(sky, "RGBA")
        r = random.Random(3)
        self.clouds = []
        for _ in range(6):
            cw, ch = int(r.uniform(160, 300)), int(r.uniform(60, 110))
            c = Image.new("RGBA", (cw + 80, ch + 80))
            cd = ImageDraw.Draw(c)
            for _ in range(6):
                bx, by, br = r.uniform(40, cw), r.uniform(40, ch), r.uniform(30, 55)
                cd.ellipse((bx - br, by - br * 0.7, bx + br, by + br * 0.7), fill=(255, 255, 255, 235))
            self.clouds.append((c.filter(ImageFilter.GaussianBlur(6)), r.uniform(0, 600), r.uniform(20, ih - 20),
                                r.uniform(500, 900)))
        wing = Image.new("RGBA", (iw, ih))
        ImageDraw.Draw(wing).polygon([(iw * 0.1, ih), (iw * 1.05, ih * 0.62), (iw * 1.05, ih * 0.74), (iw * 0.45, ih)],
                                     fill=(200, 204, 212, 255))
        ImageDraw.Draw(wing).line([(iw * 0.1, ih), (iw * 1.05, ih * 0.62)], fill=(150, 154, 164, 255), width=4)
        self.wing = wing
        glare = Image.new("RGBA", (iw, ih))
        ImageDraw.Draw(glare).polygon([(iw * 0.15, 0), (iw * 0.4, 0), (iw * 0.05, ih * 0.5), (0, ih * 0.5)],
                                      fill=(255, 255, 255, 40))
        self.glare = glare.filter(ImageFilter.GaussianBlur(8))
        self.globe = G.GlobeRenderer(iw, ih, world, ss=1.5)

    def view(self, world, code):
        c, near, _ = world.country(code)
        near = list(near)
        main = max(near, key=lambda i: world.lens[i])
        mp_ = world.P[world.starts[main]:world.starts[main] + world.lens[main]].mean(0)
        mp_ /= np.linalg.norm(mp_)

        def close(i):
            q = world.P[world.starts[i]:world.starts[i] + world.lens[i]].mean(0)
            return float(q @ mp_) / np.linalg.norm(q) > math.cos(math.radians(14))
        near = np.array([i for i in near if close(i)])
        east, up, _ = G.frame_axes(c)
        pts = np.concatenate([world.P[world.starts[i]:world.starts[i] + world.lens[i]] for i in near])
        sx, sy = np.abs(pts @ east).max(), np.abs(pts @ up).max()
        R = float(np.clip(min(0.36 * self.iw / max(sx, 1e-4), 0.3 * self.ih / max(sy, 1e-4)), 95, 5000))
        return c, near, R

    def render(self, T, rv=None, target=None):
        """rv: time since the reveal (None while guessing). target: (c, near, R, flag)."""
        iw, ih = self.iw, self.ih
        glass = self.sky.copy()
        cloud_out = 0.0 if rv is None else ease_in_cubic(clamp(rv / 0.35))
        if rv is not None and rv > 0.02:
            c1, near, R1, flag = target
            k = ease_in_out(clamp((rv - 0.02) / 0.55))
            lon = math.degrees(math.atan2(c1[1], c1[0]))
            lat = math.degrees(math.asin(max(-1.0, min(1.0, float(c1[2])))))
            c0 = G.unit(lon - 75, lat * 0.3)
            c = G.slerp(c0, c1, k)
            R = math.exp(math.log(92) + (math.log(R1) - math.log(92)) * k)
            hl = clamp((rv - 0.45) / 0.15)
            fa = 0.95 * clamp((rv - 0.5) / 0.25)
            g = self.globe.render(c, R, (iw / 2, ih / 2), near if hl > 0 else None, hl, flag, fa,
                                  lift=8 * ease_out_back(clamp((rv - 0.55) / 0.25)), halo=False)
            ga = clamp((rv - 0.02) / 0.18)
            if ga < 1:
                g.putalpha(g.getchannel("A").point(lambda v, a=ga: int(v * a)))
            glass.alpha_composite(g)
        for cimg, x0, y, sp in self.clouds:
            x = (x0 - sp * T) % (iw + 500) - 250
            side = -1 if x < iw / 2 else 1
            x += side * 420 * cloud_out
            paste_center(glass, cimg, x, y, 1 - cloud_out)
        if rv is None or rv < 0.3:
            glass.alpha_composite(self.wing.transform(self.wing.size, Image.AFFINE,
                                                      (1, 0, 0, 0, 1, -3 * math.sin(T * 3)), Image.BILINEAR))
        glass.alpha_composite(self.glare)
        glass.putalpha(Image.fromarray(np.minimum(np.asarray(glass.getchannel("A")), np.asarray(self.mask))))
        out = self.frame.copy()
        paste_center(out, glass, out.width / 2, out.height / 2 - 4)
        return out


def flag_icon(code, h=46):
    fl_ = load_flag(code)
    w = int(fl_.width * h / fl_.height)
    f = fl_.resize((w, h), Image.LANCZOS)
    out = Image.new("RGBA", (w + 6, h + 6), (40, 40, 50, 255))
    out.alpha_composite(f, (3, 3))
    return out


def entry_stamp(i):
    col = [(200, 40, 50), (30, 110, 60), (40, 70, 170), (130, 50, 160)][i % 4]
    s = 74
    im = Image.new("RGBA", (s * 3, s * 3))
    d = ImageDraw.Draw(im)
    d.ellipse((6, 6, s * 3 - 7, s * 3 - 7), outline=col + (255,), width=14)
    d.ellipse((30, 30, s * 3 - 31, s * 3 - 31), outline=col + (200,), width=5)
    d.line([(s * 0.95, s * 1.55), (s * 1.35, s * 1.95), (s * 2.15, s * 1.05)], fill=col + (255,), width=22,
           joint="curve")
    im = im.resize((s, s), Image.LANCZOS)
    a = np.asarray(im.getchannel("A")).astype(np.float32)
    a *= np.where(np.random.default_rng(i).random(a.shape) < 0.15, 0.4, 1.0)
    im.putalpha(Image.fromarray(a.astype(np.uint8)))
    return im.rotate([-18, 12, -8, 20][i % 4], Image.BICUBIC, expand=True)


class Passport:
    """The answers, written into a passport with the flag and an entry stamp."""

    def __init__(self):
        self.page = self.make_page()
        self.nums = [ink(f"{i + 1})", 66, fill=PEN) for i in range(N)]
        self.rows = []
        for i, (w, _, _, fc, _, _) in enumerate(WORDS):
            t = ink(w, 58 if len(w) < 10 else 50, fill=NAVY)
            self.rows.append(join(flag_icon(fc), t, gap=12))
        self.stamps = [entry_stamp(i) for i in range(N)]

    @staticmethod
    def make_page():
        x0, y0, x1, y1 = PAD_BOX
        w, h = x1 - x0, y1 - y0
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        base = np.zeros((h, w, 4), np.float32)
        base[..., 0], base[..., 1], base[..., 2] = 232, 240, 236
        guil = (np.sin(xx / 9 + 3 * np.sin(yy / 40)) * np.sin(yy / 11 + 2 * np.sin(xx / 55))) > 0.82
        base[..., :3] -= guil[..., None] * np.array([18, 8, 2])
        base[..., 3] = 255
        page = Image.fromarray(base.clip(0, 255).astype(np.uint8), "RGBA")
        d = ImageDraw.Draw(page)
        d.rectangle((0, 0, w, 64), fill=(26, 46, 104, 255))
        paste_center(page, join(emoji("🛂", 40), ink("PASSPORT · ENTRY STAMPS", 36, fill=(240, 214, 120)), gap=10),
                     w / 2, 34)
        for i in range(N):
            y = LIST_Y0 - y0 + i * LIST_DY + 40
            d.line((0, y, w, y), fill=(160, 180, 196, 255), width=3)
        d.line((112, 64, 112, h), fill=(200, 120, 120, 255), width=3)
        out = Image.new("RGBA", (w + 40, h + 40))
        sh = Image.new("RGBA", out.size)
        ImageDraw.Draw(sh).rectangle((28, 34, 28 + w, 34 + h), fill=(0, 0, 0, 120))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
        out.alpha_composite(page, (20, 20))
        return out

    def pos(self, i):
        return LIST_X + 70, LIST_Y0 + i * LIST_DY

    def draw(self, im, shown_nums, done, active=None, T=0.0, stamp_k=None):
        x0, y0, _, _ = PAD_BOX
        im.alpha_composite(self.page, (x0 - 20, y0 - 20))
        for i in range(N):
            k = shown_nums[i] if shown_nums is not None else 1.0
            if k <= 0.01:
                continue
            x, y = LIST_X + 6, LIST_Y0 + i * LIST_DY
            if active == i:
                hl = Image.new("RGBA", (124, 72), AIR_Y + (int(140 + 70 * beat_pulse(T)),))
                paste_center(im, hl, x + 4, y + 2)
            paste_center(im, scaled(self.nums[i], ease_out_back(k, 2.0)), x, y)
            if i in done:
                wx, wy = self.pos(i)
                row = self.rows[i]
                im.alpha_composite(row, (int(wx), int(wy - row.height / 2)))
                sk = 1.0 if stamp_k is None or stamp_k[0] != i else stamp_k[1]
                if sk > 0:
                    s = 1.8 - 0.8 * ease_out_cubic(sk)
                    paste_center(im, scaled(self.stamps[i], s), wx + row.width + 52, wy, min(1.0, sk * 2.5))


# ----------------------------------------------------------------------------
# sounds
# ----------------------------------------------------------------------------
def sfx_flaps(dur=0.4, seed=0):
    """A split-flap board clattering."""
    rng = np.random.default_rng(seed)
    n = int((dur + 0.05) * SR)
    x = np.zeros(n)
    t = 0.0
    while t < dur:
        i = int(t * SR)
        k = np.arange(min(int(0.012 * SR), n - i))
        click = rng.standard_normal(len(k)) * np.exp(-k / (0.0012 * SR))
        body = np.sin(2 * np.pi * rng.uniform(900, 1500) * k / SR) * np.exp(-k / (0.003 * SR)) * 0.6
        x[i:i + len(k)] += (click + body) * rng.uniform(0.5, 1.0)
        t += rng.uniform(0.008, 0.02)
    x = mv.highpass(x, 600)
    return x / (np.abs(x).max() + 1e-9)


def sfx_pa():
    """The airport announcement chime: ding-dong."""
    out = np.zeros(int(1.3 * SR))
    for at, f in ((0.0, 784.0), (0.34, 622.3)):
        t = np.arange(int(0.9 * SR)) / SR
        x = (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 2.0 * t) + 0.08 * np.sin(2 * np.pi * f * 3 * t))
        x *= np.exp(-t * 4) * np.minimum(1, t / 0.005)
        i = int(at * SR)
        out[i:i + len(x)] += x[:len(out) - i]
    return out / (np.abs(out).max() + 1e-9)


def sfx_jet(dur=1.1):
    t = np.arange(int(dur * SR)) / SR
    n = np.random.default_rng(7).standard_normal(len(t))
    env = np.sin(np.pi * t / dur) ** 2
    lo = mv.lowpass(n, 900)
    hi = mv.highpass(n, 3000) * (1 - t / dur)
    x = (lo * 0.8 + hi * 0.5) * env
    return x / (np.abs(x).max() + 1e-9)


def sfx_stamp():
    t = np.arange(int(0.25 * SR)) / SR
    thud = np.sin(2 * np.pi * np.cumsum(70 + 160 * np.exp(-t * 40)) / SR) * np.exp(-t * 18)
    n = np.random.default_rng(2).standard_normal(len(t))
    slap = mv.highpass(n, 1200) * np.exp(-t * 60) * 0.6
    return (thud + slap) / 1.6


def stamp_card(text, col=(200, 30, 40), size=58):
    t = ink(text, size, fill=col)
    w, h = t.width + 60, t.height + 40
    s = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(s)
    d.rounded_rectangle((4, 4, w - 5, h - 5), 18, outline=col + (255,), width=7)
    s.alpha_composite(t, (30, 20))
    a = np.asarray(s.getchannel("A")).astype(np.float32)
    a *= np.where(np.random.default_rng(len(text)).random(a.shape) < 0.12, 0.35, 1.0)
    s.putalpha(Image.fromarray(a.astype(np.uint8)))
    under = Image.new("RGBA", (w + 20, h + 20))
    ImageDraw.Draw(under).rounded_rectangle((10, 10, w + 9, h + 9), 20, fill=(255, 255, 255, 228))
    under.alpha_composite(s, (10, 10))
    return under


# ----------------------------------------------------------------------------
# scenes
# ----------------------------------------------------------------------------
class Intro(mv.Scene):
    """Frame one: the board clatters onto the #8 puzzle under the airport sign; the narrator asks the
    question (glowing captions), the numbers pop down the passport, then LET'S GO."""

    def __init__(self, ui, tts):
        super().__init__()
        self.ui = ui
        self.caps = fl.ColorCaptions()
        t = 0.05
        for text, phrases in INTRO:
            clip = tts.say(text, speed=1.2) if tts else None
            ln = len(clip) / SR if clip is not None else 0.11 * len(text)
            if clip is not None:
                self.voices.append((t, clip))
            self.caps.add(t, ln, phrases)
            t += ln + 0.08
        self.dur = math.ceil((t + 0.25) / B) * B
        self.tag = join(ink(f"#{N}", 64, fill=(255, 255, 255), stroke=6, stroke_fill=RED), emoji("💀", 60),
                        ink("ONLY 1% GET IT", 46, fill=(255, 255, 255), stroke=5, stroke_fill=RED), gap=10)
        self.pilot = emoji("🧑‍✈️", 150)
        self.sounds += [(0.0, sfx_flaps(0.55, 1), 1.0), (0.0, mq.sfx_boom(), 0.8), (0.02, sfx_pa(), 0.7),
                        (self.dur - 0.3, mv.sfx_whoosh(0.4), 0.7)]
        for i in range(N):
            self.sounds.append((0.35 + 0.13 * i, mv.sfx_pop(), 0.5))

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        im = ui["map"].render(T)
        shown = [clamp((t - 0.35 - 0.13 * i) / 0.2) for i in range(N)]
        ui["pass"].draw(im, shown, [], None, T)
        kb = ease_out_back(clamp(t / 0.25), 1.5)
        paste_center(im, scaled(ui["sign"], (1.1 - 0.1 * kb) if t < 0.25 else 1.0), W / 2, BANNER_Y)
        w, pat = WORDS[-1][0], WORDS[-1][1]
        ui["board"].draw(im, w, pat, t + 0.7, -1, N - 1, "FINAL CALL", (255, 255, 255),
                         flash=0.5 + 0.5 * math.sin(T * 10), scale=1.0 + 0.06 * (1 - clamp(t / 0.2)))
        kt = ease_out_back(clamp((t - 0.3) / 0.25), 2.2)
        if kt > 0.01:
            paste_center(im, scaled(self.tag, kt).rotate(3, Image.BICUBIC, expand=True), W / 2, ROUTE_Y)
        paste_center(im, ui["window"].render(T), *WIN_C)
        ke = ease_out_back(clamp((t - 2.5) / 0.25), 2.2)
        if ke > 0.01:
            paste_center(im, scaled(self.pilot, ke * (1 + 0.06 * beat_pulse(T))).rotate(8 * math.sin(T * 3),
                                                                                       Image.BICUBIC, expand=True),
                         WIN_C[0], WIN_C[1] + 270)
        self.caps.draw(im, t)
        im = float_cam(im, T, 1 - clamp(t / 0.25))
        if t < 0.15:
            im = shake(im, 24 * (1 - t / 0.15), t)
        return im


class Round(mv.Scene):
    def __init__(self, idx, ui, tts):
        super().__init__()
        self.idx, self.ui = idx, ui
        word, pat, tier, fcode, mcode, say = WORDS[idx]
        self.word, self.pat, self.tier = word, pat, tier
        self.prev = WORDS[idx - 1][0] if idx > 0 else WORDS[-1][0]
        self.last = idx == N - 1
        n = 5 if self.last else 3
        guess = GUESS + (2 if self.last else 0)
        self.count_beats = list(range(guess - n, guess))
        self.reveal = guess * B
        self.dur = (guess + POST) * B
        self.caps = fl.ColorCaptions()
        prompt = f"Number {ml.NUM_WORDS[idx]}!" + (" Only one percent get this!" if self.last else "")
        phrases = [f"NUMBER {idx + 1}"] + (["ONLY 1% GET THIS!"] if self.last else [])
        v_q = tts.say(prompt, speed=1.2) if tts else None
        lq = len(v_q) / SR if v_q is not None else 0.8
        self.caps.add(0.05, lq, phrases)
        v_a = tts.say(say, speed=1.12) if tts else None
        la = len(v_a) / SR if v_a is not None else 0.7
        self.caps.add(self.reveal + 0.05, la, [word + "!"])
        if tts:
            self.voices += [(0.05, v_q), (self.reveal + 0.05, v_a)]
        tg = ink(tier, 38, fill=(255, 255, 255))
        self.tag = rounded_card(tg.width + 40, tg.height + 16, (tg.height + 16) // 2, TIER_COL[tier] + (255,),
                                outline=PEN + (255,), width=4)
        paste_center(self.tag, tg, self.tag.width / 2, self.tag.height / 2)
        self.think = emoji("😰" if tier in ("INSANE", "GENIUS") else "🤔", 130)
        self.happy = emoji(["😎", "🤩", "🔥", "😱", "🤯", "😳", "🧠", "👑"][idx], 130)
        self.big3 = {k: ink(str(k), 76, fill=(255, 255, 255), stroke=7, stroke_fill=RED if k == 1 else PEN)
                     for k in range(1, n + 1)}
        self.flag = load_flag(fcode)
        self.cols = mm.flag_colours(self.flag)
        c, near, R = ui["window"].view(ui["world"], mcode)
        self.target = (c, near, R, self.flag)
        self.fly_img = ui["pass"].rows[idx]
        self.twist = stamp_card(TWIST[word]).rotate(-6, Image.BICUBIC, expand=True) if word in TWIST else None
        self.banner = None
        if self.last:
            self.banner = fit(join(ink(f"#{N}: ONLY 1% GET THIS", 76, fill=(255, 255, 255), stroke=7, stroke_fill=RED),
                                   emoji("💀", 80), gap=10), 1010)
        self.cta = None
        if idx == 3:
            self.cta = sticky(300, 180, (255, 236, 112))
            paste_center(self.cta, ink("GOT 3/3?", 46, fill=PEN), self.cta.width / 2, self.cta.height / 2 - 28)
            paste_center(self.cta, join(ink("HIT LIKE", 46, fill=RED), emoji("👍", 50), gap=8), self.cta.width / 2,
                         self.cta.height / 2 + 30)
        rr = random.Random(idx * 31)
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1100, -400), rr.randint(12, 24), rr.choice(self.cols),
                      rr.uniform(0, 3)) for _ in range(46)]
        # sounds
        self.sounds += [(0.0, sfx_flaps(0.5, idx), 1.0), (0.0, sfx_pa(), 0.55), (0.02, mq.sfx_boom(), 0.45),
                        (0.2, sfx_jet(1.6), 0.35)]
        for j, b in enumerate(self.count_beats):
            self.sounds.append((b * B, mq.sfx_tock(high=j == n - 1), 0.85))
            if self.last:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        for b in range(1, self.count_beats[0]):
            self.sounds.append((b * B, mv.sfx_click(), 0.35))
        self.sounds.append((self.reveal - 0.8 * B, mv.sfx_riser(0.8 * B), 0.5))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, sfx_flaps(0.36, idx + 40), 0.9), (rv0 + 0.03, mv.sfx_ding(), 0.6),
                        (rv0 + 0.1, mv.sfx_whoosh(0.5), 0.5), (rv0 + 0.5, mq.sfx_pling(), 0.6),
                        (rv0 + FLY_AT, mv.sfx_whoosh(0.35), 0.7), (rv0 + FLY_AT + 0.4, sfx_stamp(), 1.0),
                        (rv0 + FLY_AT + 0.4, mv.sfx_pop(), 0.5)]
        if self.twist is not None:
            self.sounds += [(rv0 + 0.45, sfx_stamp(), 0.9), (rv0 + 0.45, mq.sfx_glitch(), 0.4)]
        if self.last:
            self.sounds += [(0.0, mq.sfx_glitch(), 0.7), (0.05, mq.sfx_levelup(), 0.5)]
        if self.cta is not None:
            self.sounds += [(0.35, mv.sfx_pop(), 0.8), (0.37, mq.sfx_pling(), 0.4)]

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        rv = t - self.reveal
        im = ui["map"].render(T)
        if self.last and rv <= 0:
            im.alpha_composite(ui["red"][int(10 * (0.45 + 0.55 * beat_pulse(T)))])
        done = list(range(self.idx))
        landed = rv > FLY_AT + 0.4
        if landed:
            done.append(self.idx)
        sk = (self.idx, clamp((rv - FLY_AT - 0.4) / 0.14)) if landed else None
        ui["pass"].draw(im, None, done, None if landed else self.idx, T, sk)
        paste_center(im, ui["sign"], W / 2, BANNER_Y)
        pulse = 0.0
        for b in self.count_beats:
            tb = t - b * B
            if 0 <= tb < 0.2:
                pulse = max(pulse, 1 - tb / 0.2)
        if rv > 0:
            status, scol, flash = "ARRIVED", (90, 230, 110), 0.0
        elif self.last:
            status, scol, flash = "FINAL CALL", (255, 255, 255), 0.5 + 0.5 * math.sin(T * 10)
        else:
            status, scol, flash = "BOARDING", AIR_Y, 0.0
        scale = 1 + 0.03 * pulse + (0.05 * (1 - clamp(rv / 0.2)) if rv > 0 else 0.0)
        ui["board"].draw(im, self.word, self.pat, t, rv if rv > 0 else -1, self.idx, status, scol, flash, self.prev,
                         scale)
        if rv <= 0:                                           # the plane timer
            frac = clamp((t - 0.2) / (self.reveal - 0.2))
            ui["route"].draw(im, frac, warn=frac > 0.65)
            for j, b in enumerate(self.count_beats):
                tb = t - b * B
                if 0 <= tb < B:
                    num = self.big3[len(self.count_beats) - j]
                    s = 1.6 - 0.6 * ease_out_cubic(clamp(tb / 0.12))
                    paste_center(im, scaled(num, s), 1010, ROUTE_Y - 10, 1 - clamp((tb - 0.3) / 0.15))
        paste_center(im, self.tag.rotate(5, Image.BICUBIC, expand=True), WIN_C[0], TAG_Y)
        win = ui["window"].render(T, rv if rv > 0 else None, self.target)
        if self.last and rv <= 0:                             # turbulence
            win = win.rotate(2.5 * math.sin(T * 23), Image.BICUBIC, expand=True)
        paste_center(im, win, *WIN_C)
        face = self.think if rv <= 0 else self.happy
        ks = ease_out_back(clamp(t / 0.3), 2.0) if rv <= 0 else ease_out_back(clamp((rv - 0.6) / 0.25), 2.2)
        if ks > 0.01:
            paste_center(im, scaled(face, ks * (1 + 0.06 * beat_pulse(T))).rotate(8 * math.sin(T * 3), Image.BICUBIC,
                                                                                 expand=True),
                         WIN_C[0], WIN_C[1] + 270)
        if self.cta is not None and 0.35 < t < self.reveal:
            kc = ease_out_back(clamp((t - 0.35) / 0.3), 2.0) * (1 - clamp((t - self.reveal + 0.3) / 0.3))
            paste_center(im, scaled(self.cta, kc).rotate(-6, Image.BICUBIC, expand=True), 560, 1560)
        if self.banner is not None and t < 1.1:
            kb = ease_out_back(clamp(t / 0.2), 2.0) * (1 - clamp((t - 0.85) / 0.25))
            paste_center(im, scaled(self.banner, kb).rotate(-3, Image.BICUBIC, expand=True), W / 2, ROUTE_Y + 2)
        if self.twist is not None and rv > 0.45:
            ka = rv - 0.45
            s = 1.7 - 0.7 * ease_out_cubic(clamp(ka / 0.12))
            paste_center(im, scaled(self.twist, s), 690, 752, min(1.0, ka / 0.06))
        if rv > 0:                                            # confetti in the flag's colours
            d = ImageDraw.Draw(im)
            if rv < 1.4:
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = BOARD_C[0] + vx * rv, BOARD_C[1] + vy * rv + 2200 * rv * rv
                    if py < H:
                        w2 = sz * abs(math.cos(spin + rv * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=tuple(cc) + (255,),
                                    outline=PEN + (255,))
        if FLY_AT < rv < FLY_AT + 0.42:                       # the answer flies into the passport
            k = ease_in_out(clamp((rv - FLY_AT) / 0.4))
            wx, wy = ui["pass"].pos(self.idx)
            tx, ty = wx + self.fly_img.width / 2, wy
            x = BOARD_C[0] + (tx - BOARD_C[0]) * k
            y = BOARD_C[1] + (ty - BOARD_C[1]) * k - 160 * math.sin(math.pi * k)
            paste_center(im, scaled(self.fly_img, 1.5 - 0.5 * k).rotate(10 * (1 - k), Image.BICUBIC, expand=True), x, y)
        if 0 < rv < 0.12:
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 250, 230, int(170 * (1 - rv / 0.12)))))
        self.caps.draw(im, t)
        punch = (1 - clamp(t / 0.2)) * 0.5 + (1 - clamp(rv / 0.25) if rv > 0 else 0.0)
        im = float_cam(im, T, punch)
        if 0 < rv < 0.3:
            im = shake(im, 24 * (1 - rv / 0.3), t)
        elif rv <= 0:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.12:
                    im = shake(im, (13 if self.last else 7) * (1 - tb / 0.12), t)
        if t < 0.12:
            im = shake(im, 12 * (1 - t / 0.12), t + 1)
        if self.twist is not None and 0.45 < rv < 0.6:
            im = shake(im, 16 * (1 - (rv - 0.45) / 0.15), t + 2)
        return im


class Ending(mv.Scene):
    """The full passport, a boarding pass with traveller ranks and a BOARDED stamp; loops to the start."""

    def __init__(self, ui, intro, tts):
        super().__init__()
        self.ui, self.intro = ui, intro
        self.caps = fl.ColorCaptions()
        clip = tts.say(END[0], speed=1.15) if tts else None
        ln = len(clip) / SR if clip is not None else 2.0
        if clip is not None:
            self.voices.append((0.1, clip))
        self.caps.add(0.1, ln, END[1])
        self.dur = math.ceil((0.1 + ln + 0.5) / B) * B
        bp = rounded_card(1000, 250, 22, (250, 250, 246, 255), outline=(26, 46, 104, 255), width=5)
        d = ImageDraw.Draw(bp)
        d.rounded_rectangle((5, 5, 995, 66), 18, fill=(26, 46, 104, 255))
        d.rectangle((5, 40, 995, 66), fill=(26, 46, 104, 255))
        paste_center(bp, join(emoji("✈️", 40), ink("BOARDING PASS: HOW MANY DID YOU GET?", 36,
                                                    fill=(255, 255, 255)), gap=10), 500, 36)
        rows = [(f"{N}", "WORLD TRAVELLER", "✈️"), (f"{N - 2}-{N - 1}", "GLOBETROTTER", "🧭"),
                (f"{N - 4}-{N - 3}", "TOURIST", "📸"), (f"0-{N - 5}", "NEVER LEFT HOME", "🏠")]
        for i, (sc, g, e) in enumerate(rows):
            x = 34 + (i % 2) * 450
            y = 112 + (i // 2) * 84
            d.line((x - 6, y + 38, x + 420, y + 38), fill=(200, 206, 214, 255), width=3)
            bp.alpha_composite(ink(sc, 44, fill=PEN), (int(x), int(y - 24)))
            gi = ink(g, 31 if len(g) > 12 else 38, fill=RED)
            bp.alpha_composite(gi, (int(x + 92), int(y - 20)))
            bp.alpha_composite(emoji(e, 40), (int(x + 98 + gi.width), int(y - 20)))
        for j in range(40):                                  # a barcode down the right edge
            if (j * 7) % 3:
                d.rectangle((936 + (j % 2) * 3, 80 + j * 4, 960 + (j % 3) * 8, 81 + j * 4), fill=(30, 30, 40, 255))
        d.line((910, 76, 910, 240), fill=(150, 156, 170, 255), width=2)
        self.pass_ = bp
        self.stamp = stamp_card("BOARDED", (30, 140, 60), 70).rotate(-12, Image.BICUBIC, expand=True)
        self.comment = sticky(560, 150, (255, 236, 112))
        paste_center(self.comment, join(ink("COMMENT YOUR SCORE", 44, fill=PEN), emoji("👇", 48), gap=8),
                     self.comment.width / 2, self.comment.height / 2 + 6)
        self.sounds += [(0.0, sfx_flaps(0.4, 77), 0.8), (0.0, mv.sfx_whoosh(0.5), 0.7), (0.3, sfx_pa(), 0.6),
                        (0.4, mq.sfx_levelup(), 0.8), (0.9, mq.sfx_boom(), 0.8), (0.9, sfx_stamp(), 1.0)]

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        im = ui["map"].render(T)
        ui["pass"].draw(im, None, list(range(N)), None, T)
        paste_center(im, ui["sign"], W / 2, BANNER_Y)
        k = ease_out_back(clamp(t / 0.3), 1.4)
        paste_center(im, scaled(self.pass_, 0.6 + 0.4 * k).rotate(-2 + 8 * (1 - k), Image.BICUBIC, expand=True),
                     BOARD_C[0], BOARD_C[1] + 40 * (1 - k), min(1.0, k * 1.5))
        ks = clamp((t - 0.9) / 0.12)
        if ks > 0:
            paste_center(im, scaled(self.stamp, 1.8 - 0.8 * ease_out_cubic(ks)), 860, 735, min(1.0, ks * 2))
        paste_center(im, ui["window"].render(T), *WIN_C)
        kc = ease_out_back(clamp((t - 0.5) / 0.3), 2.0)
        if kc > 0.01:
            paste_center(im, scaled(self.comment, kc).rotate(3, Image.BICUBIC, expand=True), W / 2 + 170, 1790)
        self.caps.draw(im, t)
        im = float_cam(im, T, (1 - clamp((t - 0.9) / 0.25)) * 0.6 if t > 0.9 else 0.0)
        if 0.9 < t < 1.1:
            im = shake(im, 20 * (1 - (t - 0.9) / 0.2), t)
        out = clamp((t - (self.dur - 0.45)) / 0.4)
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
    ui = {"world": world, "map": WorldMap(), "sign": airport_sign(), "board": Board(), "route": Route(),
          "window": Window(world), "pass": Passport(), "red": red_tints()}
    intro = Intro(ui, tts)
    rounds = [Round(i, ui, tts) for i in range(N)]
    scenes = [intro, *rounds, Ending(ui, intro, tts)]
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    im = ui["map"].render(2.0)
    ps = ui["pass"]
    ps.draw(im, None, [0, 1, 2], None, 0.0)
    for i in range(3, N):
        x, y = ps.pos(i)
        im.alpha_composite(ink("?", 62, fill=(150, 160, 180)), (int(x), int(y - 36)))
    paste_center(im, ui["sign"], W / 2, BANNER_Y)
    w, pat = WORDS[-1][0], WORDS[-1][1]
    ui["board"].draw(im, w, pat, 5.0, -1, N - 1, "FINAL CALL", (255, 255, 255), 1.0, None, 1.03)
    tag = join(ink(f"#{N}", 86, fill=(255, 255, 255), stroke=8, stroke_fill=RED), emoji("💀", 80),
               ink("ONLY 1% GET IT", 62, fill=(255, 255, 255), stroke=7, stroke_fill=RED), gap=10)
    paste_center(im, fit(tag, 1000).rotate(3, Image.BICUBIC, expand=True), W / 2, 335)
    paste_center(im, ui["window"].render(1.0), *WIN_C)
    big = ink(f"{N}/{N}?", 116, fill=(255, 255, 255), stroke=9, stroke_fill=RED)
    paste_center(im, big.rotate(8, Image.BICUBIC, expand=True), 860, 1520)
    ui["route"].draw(im, 0.55, warn=True)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_country_letters_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--voice-pack", default=None, help="comma-separated voice pack folders (lines.txt + 00.wav...)")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    quiet = a.cover
    scenes, starts, total, ui = build(a.voice if not quiet else "none", None if quiet else a.voice_pack)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "country_letters_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"country_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_country_letters")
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
