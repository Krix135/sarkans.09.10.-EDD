#!/usr/bin/env python3
""""GUESS THE 8 FOODS BY THEIR MISSING LETTERS" Short (1080x1920), a fridge-door design.

Part of the missing-letters series (school, food, countries), new look and new foods. Everything happens
on a mint retro fridge door: the title is a printed strip held up by two round magnets, the word is spelt
in chunky rainbow alphabet magnets that snap onto the door one by one, the missing letters are empty
dashed spots with a "?", and the timer is a microwave panel with green LED digits counting down and an LED
bar draining (it beeps on the 3-2-1). On the drop the microwave goes DING!, the missing magnets fly in and
snap into place, the food's emoji bursts across the screen, and the word flies onto the shopping list
stuck to the fridge, where its box gets ticked; then all the magnets drop off the door for the next
word. Big outlined captions glow in colour as they're spoken. Easy to genius; #8 is the "only 1%" one
(red alert, the fridge rattles). A like note after round 3. No score screen: it ends on #8.
About 43 seconds.

    python3 make_fridge_letters_quiz.py
    python3 make_fridge_letters_quiz.py --stills 0,5,9
    python3 make_fridge_letters_quiz.py --cover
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
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

import make_club_quiz as cq  # noqa: E402
import make_food_letters_quiz as fl  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_letters_quiz as ml  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import join, rfont  # noqa: E402
from make_map_quiz_crazy import beat_pulse, sfx_heartbeat, shake  # noqa: E402
from make_missing_letters_quiz import ink, fit, sticky, float_cam, red_tints, sfx_scribble  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
PEN = (28, 30, 44)
RED = (214, 44, 52)
BLUE_INK = (34, 70, 180)
LED = (90, 255, 130)
BANNER_Y = 172
CAP_Y = 330
MAG_C = (540, 578)
TIMER_C = (500, 792)
LIST_X, LIST_Y0, LIST_DY = 64, 935, 98
PAD_BOX = (24, 845, 736, 1720)
SIDE_X = 892
GUESS = 7
POST = 3
FLY_AT = 0.6
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
MAG_COLS = [(232, 56, 60), (246, 146, 30), (246, 200, 30), (62, 176, 78), (40, 118, 222), (152, 82, 206)]
fl.CAP_Y = CAP_Y

WORDS = [  # word, shown pattern, tier, emoji, how the narrator says it
    ("BANANA", "B_N_N_", "EASY", "🍌", "Banana!"),
    ("POPCORN", "P_PC_RN", "EASY", "🍿", "Popcorn!"),
    ("PINEAPPLE", "P_N_APPL_", "MEDIUM", "🍍", "Pineapple!"),
    ("WATERMELON", "W_T_RM_L_N", "MEDIUM", "🍉", "Watermelon!"),
    ("DOUGHNUT", "D__GHN_T", "HARD", "🍩", "Doughnut!"),
    ("FALAFEL", "F_L_F_L", "HARD", "🧆", "Falafel!"),
    ("GUACAMOLE", "G_AC_M_L_", "INSANE", "🥑", "Guacamole!"),
    ("FETTUCCINE", "F_TT_CC_N_", "GENIUS", "🍝", "Fettuccine!"),
]
N = len(WORDS)
NW = ml.NUM_WORDS[N - 1]
TIER_COL = ml.TIER_COL
INTRO = [(f"Can you guess these {NW} foods from their missing letters?",
          ["CAN YOU GUESS", f"THESE {N} FOODS", "FROM THEIR MISSING LETTERS?"]),
         (f"Only a real foodie gets {NW} out of {NW}!", ["ONLY A REAL FOODIE", f"GETS {N} OUT OF {N}!"]),
         ("Let's go!", ["LET'S GO!"])]
_MF = {}


def mfont(size):
    if size not in _MF:
        _MF[size] = ImageFont.truetype(MONO, size)
    return _MF[size]


# ----------------------------------------------------------------------------
# the fridge door
# ----------------------------------------------------------------------------
def round_magnet(d, col):
    """A round fridge magnet with a glossy highlight."""
    s = 3
    im = Image.new("RGBA", (d * s, d * s))
    dr = ImageDraw.Draw(im)
    dr.ellipse((0, 6 * s, d * s - 1, d * s - 1), fill=tuple(int(v * 0.6) for v in col) + (255,))
    dr.ellipse((0, 0, d * s - 1, d * s - 6 * s), fill=col + (255,))
    dr.ellipse((d * s * 0.2, d * s * 0.12, d * s * 0.55, d * s * 0.38), fill=(255, 255, 255, 120))
    im = im.resize((d, d), Image.LANCZOS)
    out = Image.new("RGBA", (d + 30, d + 30))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    a = Image.new("L", out.size)
    a.paste(im.getchannel("A"), (12, 18))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(5)).point(lambda v: v * 110 // 255))
    out.alpha_composite(sh)
    out.alpha_composite(im, (8, 6))
    return out


def fridge():
    """A mint retro fridge door: brushed finish, a soft sheen, a chrome handle and a few magnets."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    top, bot = np.array([186, 232, 218.]), np.array([142, 206, 192.])
    k = (yy / H)[..., None]
    col = top * (1 - k) + bot * k
    rng = np.random.default_rng(6)
    streak = rng.normal(0, 1, (H, 1)).astype(np.float32)
    streak = np.asarray(Image.fromarray(((streak * 30) + 128).clip(0, 255).astype(np.uint8)).resize((W, H)),
                        np.float32) / 128 - 1
    col *= (1 + 0.018 * streak[..., None])
    sheen = np.exp(-((xx * 0.55 + yy * 0.25 - 520) / 160) ** 2) * 0.10
    col += sheen[..., None] * 255
    r = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))[..., None]
    col *= 1 - 0.16 * np.clip(r - 0.55, 0, 1)
    im = Image.fromarray(col.clip(0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle((W - 14, 0, W, H), fill=(110, 160, 150, 255))                  # the door's edge and seal
    d.line((W - 15, 0, W - 15, H), fill=(230, 245, 240, 255), width=2)
    hx0, hx1, hy0, hy1 = 1018, 1050, 600, 1480                               # the chrome handle
    sh = Image.new("RGBA", im.size)
    ImageDraw.Draw(sh).rounded_rectangle((hx0 - 10, hy0 + 16, hx1 - 6, hy1 + 22), 16, fill=(0, 0, 0, 90))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    hw = hx1 - hx0
    bar = np.zeros((hy1 - hy0, hw, 4), np.uint8)
    xs = np.linspace(0, 1, hw)[None, :]
    v = 150 + 100 * np.exp(-((xs - 0.35) / 0.18) ** 2) - 50 * xs
    bar[..., 0] = bar[..., 1] = v.clip(0, 255).astype(np.uint8)
    bar[..., 2] = (v + 8).clip(0, 255).astype(np.uint8)
    bar[..., 3] = 255
    bar_im = Image.fromarray(bar, "RGBA")
    m = Image.new("L", bar_im.size)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, hw - 1, hy1 - hy0 - 1), 15, fill=255)
    bar_im.putalpha(m)
    im.alpha_composite(bar_im, (hx0, hy0))
    for e, x, y, s, rot in (("🍓", 940, 1590, 110, -12), ("🌈", 925, 1785, 120, 8), ("⭐", 70, 1800, 90, 14)):
        spr = emoji(e, s).rotate(rot, Image.BICUBIC, expand=True)
        shd = Image.new("RGBA", spr.size, (0, 0, 0, 0))
        shd.putalpha(spr.getchannel("A").point(lambda v: v * 80 // 255))
        paste_center(im, shd.filter(ImageFilter.GaussianBlur(6)), x + 8, y + 12)
        paste_center(im, spr, x, y)
    return im


def title_strip():
    """The title, printed on a strip of paper held up by two round magnets."""
    l1 = ink(f"GUESS THE {N} FOODS", 72, fill=PEN)
    l2 = join(ink("BY THEIR MISSING LETTERS", 50, fill=RED), emoji("🍩", 54), gap=10)
    w = max(l1.width, l2.width) + 110
    h = l1.height + l2.height + 44
    out = Image.new("RGBA", (w + 60, h + 60))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rectangle((34, 42, 30 + w, 40 + h), fill=(0, 0, 0, 90))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    paper = Image.new("RGBA", (w, h), (252, 250, 244, 255))
    pd = ImageDraw.Draw(paper)
    for i, c in enumerate(MAG_COLS):                         # a rainbow stripe along the bottom
        pd.rectangle((i * w / 6, h - 12, (i + 1) * w / 6, h), fill=c + (255,))
    paste_center(paper, l1, w / 2, 18 + l1.height / 2)
    paste_center(paper, l2, w / 2, 22 + l1.height + l2.height / 2)
    out.alpha_composite(paper, (30, 30))
    paste_center(out, round_magnet(64, MAG_COLS[0]), 56, 40)
    paste_center(out, round_magnet(64, MAG_COLS[4]), out.width - 56, 40)
    return out


# ----------------------------------------------------------------------------
# alphabet magnets
# ----------------------------------------------------------------------------
def magnet_letter(ch, size, col):
    """A chunky plastic alphabet magnet: thick letter, extruded side, gloss and a soft shadow."""
    f = rfont(size)
    l, t, r, b = f.getbbox(ch)
    pad, dep = 22, 9
    w, h = r - l + 2 * pad, b - t + 2 * pad + dep
    m = Image.new("L", (w, h))
    ImageDraw.Draw(m).text((pad - l, pad - t), ch, font=f, fill=255)
    m = m.filter(ImageFilter.MaxFilter(7))
    out = Image.new("RGBA", (w + 20, h + 24))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    a = Image.new("L", out.size)
    a.paste(m, (12, 18))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(7)).point(lambda v: v * 120 // 255))
    out.alpha_composite(sh)
    dark = tuple(int(v * 0.62) for v in col)
    body = Image.new("RGBA", (w, h))
    for k in range(dep, 0, -1):
        body.paste(Image.new("RGBA", (w, h), dark + (255,)), (0, k), m)
    body.paste(Image.new("RGBA", (w, h), col + (255,)), (0, 0), m)
    g = np.zeros((h, w), np.float32)                          # gloss on the upper part of the face
    g[:] = np.clip(1 - np.linspace(0, 1, h) / 0.45, 0, 1)[:, None] * 95
    inner = np.asarray(m.filter(ImageFilter.MinFilter(9))).astype(np.float32) / 255
    gl = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    gl.putalpha(Image.fromarray((g * inner).astype(np.uint8)))
    body.alpha_composite(gl)
    edge = Image.fromarray(np.clip(np.asarray(m).astype(np.int16) - np.asarray(m.filter(ImageFilter.MinFilter(3)))
                                   .astype(np.int16), 0, 255).astype(np.uint8))
    body.paste(Image.new("RGBA", (w, h), tuple(int(v * 0.5) for v in col) + (255,)), (0, 0), edge)
    out.alpha_composite(body, (8, 6))
    return out


def gap_slot(slot):
    w, h = int(slot * 0.86), int(slot * 1.16)
    im = Image.new("RGBA", (w + 8, h + 8))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 4, w + 3, h + 3), 16, fill=(255, 255, 255, 70))
    per = 2 * (w + h)
    for k in range(0, int(per), 22):                          # a dashed outline
        for a_, b_ in ((k, k + 12),):
            pts = []
            for s in (a_, b_):
                s %= per
                if s < w:
                    pts.append((4 + s, 4))
                elif s < w + h:
                    pts.append((4 + w, 4 + s - w))
                elif s < 2 * w + h:
                    pts.append((4 + w - (s - w - h), 4 + h))
                else:
                    pts.append((4, 4 + h - (s - 2 * w - h)))
            d.line(pts, fill=(40, 90, 84, 220), width=5)
    paste_center(im, ink("?", int(slot * 0.62), fill=(40, 96, 90)), im.width / 2, im.height / 2)
    return im


class Word:
    """A word in alphabet magnets on the fridge; the missing ones fly in on the reveal."""

    def __init__(self, word, pattern, idx):
        n = len(word)
        self.slot = min(108, 880 / n)
        size = int(self.slot * 1.18)
        r = random.Random(idx * 17 + 3)
        self.items = []
        j = 0
        for i, ch in enumerate(word):
            col = MAG_COLS[(i + idx * 2) % len(MAG_COLS)]
            rot = r.uniform(-9, 9)
            spr = magnet_letter(ch, size, col).rotate(rot, Image.BICUBIC, expand=True)
            miss = pattern[i] == "_"
            self.items.append((spr, miss, j if miss else -1, r.uniform(-1, 1)))
            if miss:
                j += 1
        self.gap = gap_slot(self.slot)
        self.x0 = MAG_C[0] - self.slot * (n - 1) / 2

    def draw(self, im, t_in, rv, t_out=0.0, pulse=0.0, scale=1.0):
        """t_in: since the magnets started snapping on; rv: since the reveal; t_out: since they started falling."""
        for i, (spr, miss, j, wob) in enumerate(self.items):
            x = MAG_C[0] + (self.x0 + i * self.slot - MAG_C[0]) * scale
            y = MAG_C[1]
            k = clamp((t_in - 0.045 * i) / 0.22)
            if k <= 0:
                continue
            fall = 0.0
            frot = 0.0
            if t_out > 0:                                     # they all drop off the door
                kk = max(0.0, t_out - 0.02 * i)
                fall = 2600 * kk * kk + 120 * kk
                frot = 220 * wob * kk
            if miss and (rv <= 0 or rv - 0.07 * j <= 0):
                if t_out <= 0:
                    paste_center(im, scaled(self.gap, scale * (1 + 0.06 * pulse) * min(1.0, ease_out_back(k, 2.0))),
                                 x, y)
                continue
            if miss:                                          # flies in from above and snaps on
                kr = clamp((rv - 0.07 * j) / 0.24)
                s = (1.5 - 0.5 * ease_out_back(kr, 2.0)) * scale
                y = y - 520 * (1 - ease_out_cubic(kr))
                x = x + 240 * wob * (1 - ease_out_cubic(kr))
                rot = 40 * wob * (1 - kr) + frot
            else:
                s = ease_out_back(k, 2.3) * scale
                rot = frot
                y = y - 60 * (1 - ease_out_cubic(k))
            img = scaled(spr, max(0.01, s))
            if abs(rot) > 0.5:
                img = img.rotate(rot, Image.BICUBIC, expand=True)
            paste_center(im, img, x, y + fall)

    def landing(self, j):
        """The screen position where the j-th missing magnet lands."""
        for i, (_, miss, jj, _) in enumerate(self.items):
            if miss and jj == j:
                return self.x0 + i * self.slot, MAG_C[1]
        return MAG_C


# ----------------------------------------------------------------------------
# the microwave timer and the shopping list
# ----------------------------------------------------------------------------
class Microwave:
    def __init__(self):
        self.w, self.h = 760, 104
        p = rounded_card(self.w, self.h, 22, (34, 38, 40, 255), outline=(176, 184, 186, 255), width=6)
        d = ImageDraw.Draw(p)
        d.rounded_rectangle((18, 14, 230, self.h - 14), 12, fill=(8, 16, 10, 255))
        d.rounded_rectangle((250, 14, self.w - 18, self.h - 14), 12, fill=(8, 16, 10, 255))
        self.panel = p
        self.cache = {}

    def digits(self, text, col=LED):
        key = (text, col)
        if key not in self.cache:
            f = mfont(58)
            l, t, r, b = f.getbbox(text)
            im = Image.new("RGBA", (r - l + 30, b - t + 30))
            d = ImageDraw.Draw(im)
            d.text((15 - l, 15 - t), text, font=f, fill=col + (255,))
            glow = Image.new("RGBA", im.size, col + (0,))
            glow.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(7)))
            out = Image.new("RGBA", im.size)
            out.alpha_composite(glow)
            out.alpha_composite(glow)
            out.alpha_composite(im)
            self.cache[key] = out
        return self.cache[key]

    def draw(self, im, secs, frac, done=False, flash=0.0, warn=False):
        p = self.panel.copy()
        if done:
            txt = self.digits("END", (255, 210, 60))
        else:
            txt = self.digits(f"0:{max(0, math.ceil(secs - 1e-6)):02d}", (255, 90, 80) if warn else LED)
        paste_center(p, txt, 124, self.h / 2)
        d = ImageDraw.Draw(p)
        nseg = 18
        x0, x1 = 266, self.w - 34
        sw = (x1 - x0) / nseg
        lit = math.ceil(frac * nseg - 1e-6)
        for s in range(nseg):
            on = s < lit or (done and flash > 0.5)
            k = s / (nseg - 1)
            col = (90, 255, 130) if k < 0.5 else (255, 210, 60) if k < 0.8 else (255, 90, 80)
            c = col + (255,) if on else (30, 44, 34, 255)
            d.rounded_rectangle((x0 + s * sw + 3, 30, x0 + (s + 1) * sw - 3, self.h - 30), 4, fill=c)
        out = Image.new("RGBA", (self.w + 40, self.h + 40))
        sh = Image.new("RGBA", out.size)
        ImageDraw.Draw(sh).rounded_rectangle((20, 30, 20 + self.w, 30 + self.h), 22, fill=(0, 0, 0, 110))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
        out.alpha_composite(p, (20, 20))
        paste_center(im, out, *TIMER_C)


class ShoppingList:
    def __init__(self):
        self.page = self.make_page()
        self.nums = [ink(f"{i + 1})", 62, fill=PEN) for i in range(N)]
        self.rows = []
        for w, _, _, e, _ in WORDS:
            t = ink(w, 60 if len(w) < 10 else 54, fill=BLUE_INK)
            self.rows.append(join(t, emoji(e, 54), gap=10))
        self.box = Image.new("RGBA", (46, 46))
        ImageDraw.Draw(self.box).rounded_rectangle((2, 2, 43, 43), 8, fill=(255, 255, 255, 255), outline=PEN + (255,),
                                                   width=4)

    @staticmethod
    def make_page():
        x0, y0, x1, y1 = PAD_BOX
        w, h = x1 - x0, y1 - y0
        out = Image.new("RGBA", (w + 60, h + 60))
        sh = Image.new("RGBA", out.size)
        ImageDraw.Draw(sh).rectangle((34, 44, 30 + w, 40 + h), fill=(0, 0, 0, 100))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
        page = Image.new("RGBA", (w, h), (254, 253, 246, 255))
        d = ImageDraw.Draw(page)
        d.rectangle((0, 0, w, 76), fill=(255, 238, 120, 255))
        paste_center(page, join(emoji("🛒", 46), ink("SHOPPING LIST", 46, fill=RED), gap=12), w / 2, 42)
        for i in range(N):
            y = LIST_Y0 - y0 + i * LIST_DY + 40
            d.line((0, y, w, y), fill=(168, 196, 226, 255), width=3)
        d.line((104, 76, 104, h), fill=(236, 130, 130, 255), width=3)
        out.alpha_composite(page, (30, 30))
        paste_center(out, round_magnet(70, MAG_COLS[1]), out.width / 2, 34)
        return out

    def pos(self, i):
        return LIST_X + 116, LIST_Y0 + i * LIST_DY

    def draw(self, im, shown, done, active=None, T=0.0, check=None):
        x0, y0, _, _ = PAD_BOX
        im.alpha_composite(self.page, (x0 - 30, y0 - 30))
        for i in range(N):
            k = shown[i] if shown is not None else 1.0
            if k <= 0.01:
                continue
            x, y = LIST_X + 6, LIST_Y0 + i * LIST_DY
            if active == i:
                hl = Image.new("RGBA", (112, 70), (255, 228, 40, int(140 + 70 * beat_pulse(T))))
                paste_center(im, hl, x + 4, y + 2)
            paste_center(im, scaled(self.nums[i], ease_out_back(k, 2.0)), x, y)
            if i in done:
                wx, wy = self.pos(i)
                paste_center(im, self.box, wx - 32, wy)
                ck = 1.0 if check is None or check[0] != i else check[1]
                if ck > 0:
                    pts = [(wx - 46, wy), (wx - 32, wy + 14), (wx - 4, wy - 24)]
                    if ck < 1:
                        pts = pts[:2] if ck < 0.4 else [pts[0], pts[1], (pts[1][0] + (pts[2][0] - pts[1][0]) *
                                                                          (ck - 0.4) / 0.6, pts[1][1] +
                                                                          (pts[2][1] - pts[1][1]) * (ck - 0.4) / 0.6)]
                    ImageDraw.Draw(im).line(pts, fill=(40, 160, 70, 255), width=9, joint="curve")
                row = self.rows[i]
                im.alpha_composite(row, (int(wx + 10), int(wy - row.height / 2)))


# ----------------------------------------------------------------------------
# sounds
# ----------------------------------------------------------------------------
def sfx_snap(seed=0):
    """A magnet snapping onto the fridge door."""
    t = np.arange(int(0.16 * SR)) / SR
    rng = np.random.default_rng(seed)
    n = rng.standard_normal(len(t))
    click = mv.highpass(n, 2200) * np.exp(-t * 260)
    knock = np.sin(2 * np.pi * rng.uniform(330, 420) * t) * np.exp(-t * 45) * 0.7
    body = np.sin(2 * np.pi * 120 * t) * np.exp(-t * 30) * 0.4
    x = click + knock + body
    return x / (np.abs(x).max() + 1e-9)


def sfx_beep(f=1250.0, dur=0.09):
    t = np.arange(int(dur * SR)) / SR
    x = np.sign(np.sin(2 * np.pi * f * t)) * 0.5 + np.sin(2 * np.pi * f * t) * 0.5
    x *= np.minimum(1, t / 0.004) * np.minimum(1, (dur - t) / 0.01)
    return mv.lowpass(x, 5000)


def sfx_microwave_ding():
    t = np.arange(int(1.4 * SR)) / SR
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * dcy) for f, a, dcy in
            ((2093, 1.0, 2.8), (4186, 0.35, 5), (6280, 0.12, 8), (2099, 0.6, 2.8)))
    return x / (np.abs(x).max() + 1e-9)


def sfx_hum(dur):
    t = np.arange(int(dur * SR)) / SR
    x = np.sin(2 * np.pi * 60 * t) + 0.5 * np.sin(2 * np.pi * 120 * t) + 0.2 * np.sin(2 * np.pi * 180 * t)
    x *= np.minimum(1, t / 0.1) * np.minimum(1, (dur - t) / 0.1)
    return x * 0.5


# ----------------------------------------------------------------------------
# scenes
# ----------------------------------------------------------------------------
class Intro(mv.Scene):
    """Frame one: the #8 word slams onto the fridge in magnets; the narrator asks the question (glowing
    captions), the numbers pop down the shopping list, then LET'S GO."""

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
        w, pat = WORDS[-1][0], WORDS[-1][1]
        self.word = Word(w, pat, N - 1)
        self.tag = join(ink(f"#{N}", 64, fill=(255, 255, 255), stroke=6, stroke_fill=RED), emoji("💀", 60),
                        ink("ONLY 1% GET IT", 46, fill=(255, 255, 255), stroke=5, stroke_fill=RED), gap=10)
        self.chef = emoji("🧑‍🍳", 150)
        self.sounds += [(0.0, mq.sfx_boom(), 0.9), (0.0, sfx_snap(1), 1.0), (0.05, sfx_snap(2), 0.8),
                        (0.1, sfx_snap(3), 0.7), (self.dur - 0.3, mv.sfx_whoosh(0.4), 0.7)]
        for i in range(N):
            self.sounds.append((0.35 + 0.13 * i, mv.sfx_pop(), 0.5))

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        im = ui["fridge"].copy()
        shown = [clamp((t - 0.35 - 0.13 * i) / 0.2) for i in range(N)]
        ui["list"].draw(im, shown, [], None, T)
        kb = ease_out_back(clamp(t / 0.25), 1.5)
        paste_center(im, scaled(ui["title"], (1.1 - 0.1 * kb) if t < 0.25 else 1.0), W / 2, BANNER_Y)
        out = t - (self.dur - 0.32)
        self.word.draw(im, t + 0.5, -1, out if out > 0 else 0.0, beat_pulse(T), 1.0 + 0.05 * (1 - clamp(t / 0.2)))
        kt = ease_out_back(clamp((t - 0.3) / 0.25), 2.2) * (1 - clamp(out / 0.2) if out > 0 else 1.0)
        if kt > 0.01:
            paste_center(im, scaled(self.tag, kt).rotate(3, Image.BICUBIC, expand=True), W / 2, TIMER_C[1])
        ke = ease_out_back(clamp((t - 2.5) / 0.25), 2.2)
        if ke > 0.01:
            paste_center(im, scaled(self.chef, ke * (1 + 0.06 * beat_pulse(T))).rotate(8 * math.sin(T * 3),
                                                                                      Image.BICUBIC, expand=True),
                         SIDE_X, 1080)
        self.caps.draw(im, t)
        im = float_cam(im, T, 1 - clamp(t / 0.25))
        if t < 0.15:
            im = shake(im, 24 * (1 - t / 0.15), t)
        return im


class Round(mv.Scene):
    def __init__(self, idx, ui, tts):
        super().__init__()
        self.idx, self.ui = idx, ui
        word, pat, tier, em, say = WORDS[idx]
        self.word_s, self.tier = word, tier
        self.last = idx == N - 1
        n = 5 if self.last else 3
        guess = GUESS + (2 if self.last else 0)
        self.count_beats = list(range(guess - n, guess))
        self.reveal = guess * B
        self.dur = (guess + POST + (1 if self.last else 0)) * B   # the video ends on the last word: hold it
        self.word = Word(word, pat, idx)
        self.nmiss = pat.count("_")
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
        self.think = emoji("😰" if tier in ("INSANE", "GENIUS") else "🤔", 140)
        self.food = emoji(em, 160)
        self.big3 = {k: ink(str(k), 76, fill=(255, 255, 255), stroke=7, stroke_fill=RED if k == 1 else PEN)
                     for k in range(1, n + 1)}
        self.ding = ink("DING!", 84, fill=(255, 214, 40), stroke=8, stroke_fill=PEN)
        self.fly_img = ui["list"].rows[idx]
        self.burst = fl.Burst(em, idx * 13 + 1, MAG_C[0], MAG_C[1])
        self.banner = None
        if self.last:
            self.banner = fit(join(ink(f"#{N}: ONLY 1% GET THIS", 76, fill=(255, 255, 255), stroke=7, stroke_fill=RED),
                                   emoji("💀", 80), gap=10), 1010)
        self.cta = None
        if idx == 3:
            self.cta = sticky(300, 180, (255, 170, 200))
            paste_center(self.cta, ink("GOT 3/3?", 46, fill=PEN), self.cta.width / 2, self.cta.height / 2 - 28)
            paste_center(self.cta, join(ink("HIT LIKE", 46, fill=RED), emoji("👍", 50), gap=8), self.cta.width / 2,
                         self.cta.height / 2 + 30)
        rr = random.Random(idx * 31)
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1100, -400), rr.randint(12, 24), rr.choice(MAG_COLS),
                      rr.uniform(0, 3)) for _ in range(46)]
        # sounds
        nl = len(word)
        self.sounds += [(0.0, mv.sfx_whoosh(0.3), 0.6), (0.02, mq.sfx_boom(), 0.4), (0.25, sfx_hum(self.reveal - 0.25), 0.25)]
        for i in range(nl):
            if pat[i] != "_":
                self.sounds.append((0.045 * i + 0.12, sfx_snap(idx * 20 + i), 0.55))
        for j, b in enumerate(self.count_beats):
            self.sounds += [(b * B, mq.sfx_tock(high=j == n - 1), 0.7), (b * B, sfx_beep(1250 if j < n - 1 else 1650), 0.5)]
            if self.last:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        for b in range(1, self.count_beats[0]):
            self.sounds.append((b * B, mv.sfx_click(), 0.3))
        self.sounds.append((self.reveal - 0.8 * B, mv.sfx_riser(0.8 * B), 0.5))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, sfx_microwave_ding(), 0.9), (rv0 + 0.05, mv.sfx_whoosh(0.3), 0.5)]
        for j in range(self.nmiss):
            self.sounds.append((rv0 + 0.07 * j + 0.2, sfx_snap(idx * 7 + j + 90), 1.0))
        self.sounds += [(rv0 + FLY_AT, mv.sfx_whoosh(0.35), 0.7), (rv0 + FLY_AT + 0.38, sfx_scribble(0.25, idx + 9), 0.9),
                        (rv0 + FLY_AT + 0.42, mq.sfx_pling(), 0.5)]
        if not self.last:                                   # the magnets drop off the door
            self.sounds.append((self.dur - 0.32, mv.sfx_whoosh(0.35), 0.5))
            for i in range(0, nl, 2):
                self.sounds.append((self.dur - 0.32 + 0.02 * i + 0.15, sfx_snap(idx * 3 + i + 300), 0.3))
        if self.last:
            self.sounds += [(0.0, mq.sfx_glitch(), 0.7), (0.05, mq.sfx_levelup(), 0.5)]
        if self.cta is not None:
            self.sounds += [(0.35, mv.sfx_pop(), 0.8), (0.37, mq.sfx_pling(), 0.4)]

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        rv = t - self.reveal
        im = ui["fridge"].copy()
        if self.last and rv <= 0:
            im.alpha_composite(ui["red"][int(10 * (0.45 + 0.55 * beat_pulse(T)))])
        done = list(range(self.idx))
        landed = rv > FLY_AT + 0.4
        if landed:
            done.append(self.idx)
        ck = (self.idx, clamp((rv - FLY_AT - 0.42) / 0.2)) if landed else None
        ui["list"].draw(im, None, done, None if landed else self.idx, T, ck)
        paste_center(im, ui["title"], W / 2, BANNER_Y)
        pulse = beat_pulse(T)
        for b in self.count_beats:
            tb = t - b * B
            if 0 <= tb < 0.2:
                pulse = max(pulse, 1.6 * (1 - tb / 0.2))
        out = t - (self.dur - 0.32) if not self.last else 0.0
        scale = 1 + (0.05 * (1 - clamp(rv / 0.2)) if rv > 0 else 0.02 * pulse)
        self.word.draw(im, t, rv if rv > 0 else -1, out if out > 0 else 0.0, beat_pulse(T), scale)
        # the microwave timer
        secs = max(0.0, self.reveal - max(t, 0.25))
        frac = 1 - clamp((t - 0.25) / (self.reveal - 0.25))
        ui["micro"].draw(im, secs, frac, done=rv > 0, flash=(T * 6) % 1, warn=frac < 0.35)
        if rv <= 0:
            for j, b in enumerate(self.count_beats):
                tb = t - b * B
                if 0 <= tb < B:
                    num = self.big3[len(self.count_beats) - j]
                    s = 1.6 - 0.6 * ease_out_cubic(clamp(tb / 0.12))
                    paste_center(im, scaled(num, s), 975, TIMER_C[1], 1 - clamp((tb - 0.3) / 0.15))
        elif rv < 1.0:
            kd = ease_out_back(clamp(rv / 0.2), 2.4) * (1 - clamp((rv - 0.8) / 0.2))
            paste_center(im, scaled(self.ding, kd).rotate(-8, Image.BICUBIC, expand=True), 935, TIMER_C[1] - 40)
        paste_center(im, self.tag.rotate(6, Image.BICUBIC, expand=True), SIDE_X, 905)
        if rv <= 0:
            ks = ease_out_back(clamp(t / 0.3), 2.0)
            paste_center(im, scaled(self.think, ks * (1 + 0.06 * beat_pulse(T))).rotate(8 * math.sin(T * 3),
                                                                                      Image.BICUBIC, expand=True),
                         SIDE_X, 1080)
        else:
            ks = ease_out_back(clamp((rv - 0.25) / 0.25), 2.2)
            paste_center(im, scaled(self.food, max(0.01, ks) * (1 + 0.06 * beat_pulse(T))).rotate(
                10 * math.sin(T * 3), Image.BICUBIC, expand=True), SIDE_X, 1080)
        if self.cta is not None and 0.35 < t < self.reveal:
            kc = ease_out_back(clamp((t - 0.35) / 0.3), 2.0) * (1 - clamp((t - self.reveal + 0.3) / 0.3))
            paste_center(im, scaled(self.cta, kc).rotate(7, Image.BICUBIC, expand=True), 880, 1420)
        if self.banner is not None and t < 1.1:
            kb = ease_out_back(clamp(t / 0.2), 2.0) * (1 - clamp((t - 0.85) / 0.25))
            paste_center(im, scaled(self.banner, kb).rotate(-3, Image.BICUBIC, expand=True), W / 2, TIMER_C[1] + 2)
        if rv > 0:
            self.burst.draw(im, rv)
            d = ImageDraw.Draw(im)
            if rv < 1.4:
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = MAG_C[0] + vx * rv, MAG_C[1] + vy * rv + 2200 * rv * rv
                    if py < H:
                        w2 = sz * abs(math.cos(spin + rv * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=PEN + (255,))
        if FLY_AT < rv < FLY_AT + 0.42:                       # the word flies onto the shopping list
            k = ease_in_out(clamp((rv - FLY_AT) / 0.4))
            wx, wy = ui["list"].pos(self.idx)
            tx, ty = wx + 10 + self.fly_img.width / 2, wy
            x = MAG_C[0] + (tx - MAG_C[0]) * k
            y = MAG_C[1] + (ty - MAG_C[1]) * k - 160 * math.sin(math.pi * k)
            paste_center(im, scaled(self.fly_img, 1.5 - 0.5 * k).rotate(10 * (1 - k), Image.BICUBIC, expand=True), x, y)
        if 0 < rv < 0.12:
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 240, int(170 * (1 - rv / 0.12)))))
        self.caps.draw(im, t)
        punch = (1 - clamp(t / 0.2)) * 0.5 + (1 - clamp(rv / 0.25) if rv > 0 else 0.0)
        im = float_cam(im, T, punch)
        if 0 < rv < 0.3:
            im = shake(im, 24 * (1 - rv / 0.3), t)
        elif rv <= 0:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.12:
                    im = shake(im, (14 if self.last else 7) * (1 - tb / 0.12), t)
            if self.last and t > 0.4:                         # the fridge rattles
                im = shake(im, 3 + 2 * beat_pulse(T), t * 3)
        for j in range(self.nmiss):                           # a little jolt as each magnet snaps on
            tj = rv - 0.07 * j - 0.22
            if 0 < tj < 0.08:
                im = shake(im, 8 * (1 - tj / 0.08), t + j)
        if t < 0.12:
            im = shake(im, 12 * (1 - t / 0.12), t + 1)
        return im


def build(voice="am_adam", voice_pack=None):
    if voice_pack:
        tts = cq.Voices(voice_pack.split(","))
    else:
        tts = mv.TTS(voice, "en-us") if voice != "none" else None
    ui = {"fridge": fridge(), "title": title_strip(), "micro": Microwave(), "list": ShoppingList(),
          "red": red_tints()}
    intro = Intro(ui, tts)
    rounds = [Round(i, ui, tts) for i in range(N)]
    scenes = [intro, *rounds]
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    im = ui["fridge"].copy()
    sl = ui["list"]
    sl.draw(im, None, [0, 1, 2], None, 0.0)
    for i in range(3, N):
        x, y = sl.pos(i)
        im.alpha_composite(ink("?", 62, fill=(160, 170, 190)), (int(x), int(y - 36)))
    paste_center(im, ui["title"], W / 2, BANNER_Y)
    w, pat = WORDS[-1][0], WORDS[-1][1]
    Word(w, pat, N - 1).draw(im, 5.0, -1, 0.0, 0.6, 1.04)
    tag = join(ink(f"#{N}", 86, fill=(255, 255, 255), stroke=8, stroke_fill=RED), emoji("💀", 80),
               ink("ONLY 1% GET IT", 62, fill=(255, 255, 255), stroke=7, stroke_fill=RED), gap=10)
    paste_center(im, fit(tag, 1000).rotate(3, Image.BICUBIC, expand=True), W / 2, 345)
    ui["micro"].draw(im, 2, 0.3, warn=True)
    paste_center(im, emoji("🧑‍🍳", 210).rotate(-8, Image.BICUBIC, expand=True), SIDE_X, 1110)
    big = ink(f"{N}/{N}?", 116, fill=(255, 255, 255), stroke=9, stroke_fill=RED)
    paste_center(im, big.rotate(8, Image.BICUBIC, expand=True), 870, 1400)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_fridge_letters_quiz.mp4"))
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
        make_cover(scenes, ui, os.path.join(HERE, "fridge_letters_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"fridge_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_fridge_letters")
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
