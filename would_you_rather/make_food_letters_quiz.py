#!/usr/bin/env python3
""""GUESS THE 8 FOODS BY THEIR MISSING LETTERS" Short (1080x1920), maximum edit, restaurant look.

Part 2 of the missing-letters series (make_missing_letters_quiz.py), harder: 3 to 5 letters missing,
tricky spellings. Everything happens on a red gingham tablecloth under a restaurant chalkboard sign. The
narrator's words appear as big outlined captions that turn bright colours as they are spoken. The answers are written on a
waiter's order pad. Each round a plate slides across the table with the word spelt in alphabet cookies,
gaps where letters are missing and steam rising off it; the timer is a baguette that gets bitten on every
beat (crunch). On the drop the missing cookies fall into place with crumbs and a service bell, the food's
emoji bursts out all over the screen, a chef's kiss pops up, and the word flies onto the order pad with
its emoji and a check mark; then the plate slides away. Easy to genius; #8 is the "only 1%" one (red
alert, kitchen fire along the bottom, longer countdown). Music: our own tarantella arrangement of
"Funiculì, Funiculà" (tarantella_music.py). Frame one already shows the #8 plate. About 46 seconds. A like
note after round 3 and a bill with chef ratings and a PAID stamp that loops back to the start.

    python3 make_food_letters_quiz.py
    python3 make_food_letters_quiz.py --stills 0,5,9
    python3 make_food_letters_quiz.py --cover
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

import make_club_quiz as cq  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_letters_quiz as ml  # noqa: E402
import make_video as mv  # noqa: E402
import tarantella_music as tm  # noqa: E402
from make_map_quiz import join  # noqa: E402
from make_map_quiz_crazy import beat_pulse, sfx_heartbeat, shake  # noqa: E402
from make_missing_letters_quiz import ink, fit, tape, sticky, sfx_slap, sfx_scribble, float_cam, red_tints  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
PEN = (34, 30, 30)
CHOC = (84, 46, 24)
RED = (200, 36, 46)
GREEN_INK = (40, 110, 70)
MUSTARD = (255, 196, 30)
CREAM = (252, 248, 236)
PAD = (236, 246, 228)
PAD_LINE = (150, 196, 150)
BANNER_Y = 172
CAP_Y = 330
PLATE_C = (540, 575)
BREAD_Y = 790
LIST_X, LIST_Y0, LIST_DY = 64, 915, 98
PAD_BOX = (24, 820, 736, 1720)
SIDE_C = (895, 1080)
GUESS = 7
POST = 3
FLY_AT = 0.6
ml.HL = MUSTARD                               # the caption highlighter
ml.CAP_Y = CAP_Y
ml.PEN = PEN

WORDS = [  # word, shown pattern, tier, emoji
    ("PIZZA", "P_ZZ_", "EASY", "🍕"),
    ("BURGER", "B_RG_R", "EASY", "🍔"),
    ("CHOCOLATE", "CH_C_L_T_", "MEDIUM", "🍫"),
    ("BROCCOLI", "BR_CC_L_", "MEDIUM", "🥦"),
    ("AVOCADO", "_V_C_D_", "HARD", "🥑"),
    ("CROISSANT", "CR__SS_NT", "HARD", "🥐"),
    ("QUESADILLA", "Q_ES_D_LL_", "INSANE", "🫓"),
    ("RATATOUILLE", "R_T_T_U_LL_", "GENIUS", "🍆"),
]
N = len(WORDS)
NW = ml.NUM_WORDS[N - 1]                    # "eight"
TIER_COL = ml.TIER_COL
NUM_WORDS = ml.NUM_WORDS
INTRO = [(f"Can you guess these {NW} foods from their missing letters?",
          ["CAN YOU GUESS", f"THESE {N} FOODS", "FROM THEIR MISSING LETTERS?"]),
         (f"Only a real chef gets {NW} out of {NW}!", ["ONLY A REAL CHEF", f"GETS {N} OUT OF {N}!"]),
         ("Let's go!", ["LET'S GO!"])]
END = ("How many did you get? Comment below!", ["HOW MANY", "DID YOU GET?", "COMMENT BELOW!"])


# ----------------------------------------------------------------------------
# the table
# ----------------------------------------------------------------------------
def tablecloth():
    """Red gingham with a little fabric texture, the order pad, and a few things on the table."""
    S = 64
    yy, xx = np.mgrid[0:H, 0:W]
    a = ((xx // S) % 2 == 0).astype(np.float32)
    b = ((yy // S) % 2 == 0).astype(np.float32)
    k = a + b                                                 # 0 white, 1 light red, 2 red
    white, light, red = np.array([250, 244, 236.]), np.array([232, 140, 140.]), np.array([206, 52, 58.])
    col = np.where(k[..., None] == 0, white, np.where(k[..., None] == 1, light, red))
    rng = np.random.default_rng(2)
    weave = (np.sin(xx * 1.6) * np.sin(yy * 1.6) * 6)[..., None]
    grain = rng.normal(0, 4, (H, W, 1))
    col = col + weave + grain
    r = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))[..., None]
    col *= 1 - 0.28 * np.clip(r - 0.5, 0, 1)
    im = Image.fromarray(col.clip(0, 255).astype(np.uint8)).convert("RGBA")
    for e, x, y, s, rot in (("🍴", 990, 1760, 210, -20), ("🧂", 980, 1460, 150, 8), ("🥤", 120, 1830, 150, 12)):
        spr = emoji(e, s).rotate(rot, Image.BICUBIC, expand=True)
        sh = Image.new("RGBA", spr.size, (0, 0, 0, 0))
        sh.putalpha(spr.getchannel("A").point(lambda v: v * 90 // 255))
        paste_center(im, sh.filter(ImageFilter.GaussianBlur(8)), x + 12, y + 16)
        paste_center(im, spr, x, y)
    # the waiter's order pad
    x0, y0, x1, y1 = PAD_BOX
    sh = Image.new("RGBA", im.size)
    ImageDraw.Draw(sh).rectangle((x0 + 10, y0 + 16, x1 + 12, y1 + 18), fill=(0, 0, 0, 110))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    pad = Image.new("RGBA", (x1 - x0, y1 - y0), PAD + (255,))
    pd = ImageDraw.Draw(pad)
    pd.rectangle((0, 0, pad.width, 64), fill=(208, 232, 206, 255))
    hdr = ink("GUEST CHECK", 40, fill=GREEN_INK)
    paste_center(pad, hdr, 150 + hdr.width / 2 - 120, 34)
    paste_center(pad, ink(f"No. 00{N}", 34, fill=RED), pad.width - 110, 34)
    for i in range(N):
        y = LIST_Y0 - y0 + i * LIST_DY + 38
        pd.line((0, y, pad.width, y), fill=PAD_LINE + (255,), width=3)
    pd.line((112, 64, 112, pad.height), fill=PAD_LINE + (255,), width=3)
    for x in range(0, pad.width, 16):                         # the torn-off top edge
        pd.polygon([(x, 0), (x + 8, 6), (x + 16, 0)], fill=(0, 0, 0, 0))
    im.alpha_composite(pad, (x0, y0))
    paste_center(im, tape(150, 46, -14), x0 + 80, y0 + 6)
    paste_center(im, tape(150, 46, 12), x1 - 70, y0 + 6)
    return im


def chalk_sign():
    """The restaurant's chalkboard sign: dark board, wooden frame, chalk letters."""
    l1 = ink(f"GUESS THE {N} FOODS", 72, fill=(248, 248, 240))
    l2 = join(ink("BY THEIR MISSING LETTERS", 50, fill=MUSTARD), emoji("🍕", 54), gap=10)
    w = max(l1.width, l2.width) + 90
    h = l1.height + l2.height + 56
    out = Image.new("RGBA", (w + 60, h + 60))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((30, 40, 30 + w, 40 + h), 14, fill=(0, 0, 0, 120))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    frame = rounded_card(w, h, 14, (124, 78, 42, 255), outline=(70, 42, 20, 255), width=4)
    board = np.zeros((h - 28, w - 28, 4), np.uint8)
    n = np.random.default_rng(5).normal(0, 7, board.shape[:2])
    board[..., 0] = np.clip(38 + n, 0, 255)
    board[..., 1] = np.clip(44 + n, 0, 255)
    board[..., 2] = np.clip(42 + n, 0, 255)
    board[..., 3] = 255
    frame.alpha_composite(Image.fromarray(board, "RGBA"), (14, 14))
    smudge = Image.new("RGBA", frame.size)
    sd = ImageDraw.Draw(smudge)
    for i in range(5):
        sd.arc((40 + i * 140, 20, 300 + i * 140, 140), 200, 320, fill=(255, 255, 255, 18), width=24)
    frame.alpha_composite(smudge.filter(ImageFilter.GaussianBlur(6)))
    paste_center(frame, l1, w / 2, 20 + l1.height / 2 + 6)
    paste_center(frame, l2, w / 2, 26 + l1.height + l2.height / 2 + 4)
    out.alpha_composite(frame, (30, 30))
    return out


def receipt_strip():
    """A strip of receipt paper behind the captions."""
    w, h = W - 120, 120
    im = Image.new("RGBA", (w + 40, h + 40))
    sh = Image.new("RGBA", im.size)
    ImageDraw.Draw(sh).rectangle((24, 26, w + 22, h + 26), fill=(0, 0, 0, 90))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    strip = Image.new("RGBA", (w, h), CREAM + (250,))
    d = ImageDraw.Draw(strip)
    for x in range(0, w, 14):                                 # zigzag torn ends
        d.polygon([(x, 0), (x + 7, 6), (x + 14, 0)], fill=(0, 0, 0, 0))
        d.polygon([(x, h), (x + 7, h - 6), (x + 14, h)], fill=(0, 0, 0, 0))
    im.alpha_composite(strip, (20, 20))
    return im


def plate(w=1000, h=300):
    pad = 40
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
    sh = Image.new("RGBA", im.size)
    ImageDraw.Draw(sh).ellipse((pad + 10, pad + 26, pad + w + 10, pad + h + 26), fill=(0, 0, 0, 130))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    ss = 2
    big = Image.new("RGBA", (w * ss, h * ss))
    d = ImageDraw.Draw(big)
    d.ellipse((0, 0, w * ss - 1, h * ss - 1), fill=(236, 236, 240, 255))
    d.ellipse((6 * ss, 6 * ss, w * ss - 6 * ss, h * ss - 4 * ss), fill=(250, 250, 252, 255))
    d.ellipse((46 * ss, 30 * ss, w * ss - 46 * ss, h * ss - 30 * ss), fill=(232, 232, 238, 255))
    d.ellipse((52 * ss, 36 * ss, w * ss - 52 * ss, h * ss - 30 * ss), fill=(246, 246, 250, 255))
    d.ellipse((14 * ss, 10 * ss, w * ss - 14 * ss, h * ss - 8 * ss), outline=(214, 40, 50, 255), width=5 * ss)
    big = big.resize((w, h), Image.LANCZOS)
    gl = Image.new("RGBA", (w, h))                            # a shine on the rim
    ImageDraw.Draw(gl).arc((30, 8, w - 30, h - 20), 200, 250, fill=(255, 255, 255, 200), width=10)
    big.alpha_composite(gl.filter(ImageFilter.GaussianBlur(2)))
    im.alpha_composite(big, (pad, pad))
    return im


def cookie(ch, s, frosted=False):
    """An alphabet cookie tile."""
    w, h = int(s * 0.9), int(s * 1.08)
    ss = 3
    big = Image.new("RGBA", (w * ss, h * ss))
    d = ImageDraw.Draw(big)
    base = (232, 92, 120) if frosted else (226, 170, 96)
    edge = (178, 50, 80) if frosted else (168, 108, 50)
    d.rounded_rectangle((0, 6 * ss, w * ss - 1, h * ss - 1), 14 * ss, fill=edge + (255,))
    d.rounded_rectangle((0, 0, w * ss - 1, h * ss - 6 * ss), 14 * ss, fill=base + (255,))
    rng = random.Random(ord(ch) * 7 + frosted)
    for _ in range(9):                                        # baked dots / sprinkles
        x, y = rng.uniform(10, w - 10) * ss, rng.uniform(10, h - 16) * ss
        if frosted:
            c = rng.choice([(255, 255, 255), (255, 220, 60), (90, 200, 255)])
            d.rounded_rectangle((x - 6 * ss, y - 2 * ss, x + 6 * ss, y + 2 * ss), 2 * ss, fill=c + (255,))
        else:
            d.ellipse((x - 2 * ss, y - 2 * ss, x + 2 * ss, y + 2 * ss), fill=(190, 130, 66, 255))
    big = big.resize((w, h), Image.LANCZOS)
    t = ink(ch, int(s * 0.74), fill=(255, 255, 255) if frosted else CHOC)
    paste_center(big, t, w / 2, h / 2 - 3)
    return big


def gap_tile(s):
    w, h = int(s * 0.9), int(s * 1.08)
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, w - 3, h - 3), 14, outline=(170, 170, 182, 255), width=4)
    d.rounded_rectangle((8, 8, w - 9, h - 9), 10, fill=(226, 226, 232, 160))
    paste_center(im, ink("?", int(s * 0.5), fill=(170, 170, 182)), w / 2, h / 2)
    return im


CAP_COLS = [(255, 226, 60), (120, 240, 90), (80, 220, 255), (255, 110, 190), (255, 160, 50)]


class ColorCaptions(ml.Captions):
    """Big bold captions with a thick black outline: every word starts white and pops into a bright colour
    as it is spoken."""

    def layout(self, text, t0, t1, max_w=1010):
        size = 92
        while True:
            words = text.split()
            stroke = max(6, size // 11)
            imgs = [ink(wd, size, fill=(255, 255, 255), stroke=stroke, stroke_fill=(10, 10, 14)) for wd in words]
            gap = size * 0.24
            total = sum(i.width for i in imgs) + gap * (len(imgs) - 1)
            if total <= max_w or size <= 48:
                break
            size -= 4
        base = len(self.items) * 2
        cols = [ink(wd, size, fill=CAP_COLS[(base + j) % len(CAP_COLS)], stroke=stroke, stroke_fill=(10, 10, 14))
                for j, wd in enumerate(words)]
        glows = [self.glow(c, CAP_COLS[(base + j) % len(CAP_COLS)]) for j, c in enumerate(cols)]
        whites = [self.glow(c, (255, 255, 255), 0.45) for c in imgs]
        chars = [len(wd) + 1 for wd in words]
        ct = sum(chars)
        out, x, tt = [], 0.0, t0
        for img, cimg, gl, wg, ch in zip(imgs, cols, glows, whites, chars):
            wd = (t1 - t0) * ch / ct
            out.append((img, x, img.width, tt, tt + wd, cimg, gl, wg))
            x += img.width + gap
            tt += wd
        return (t0, t1, out, total, max(i.height for i in imgs))

    @staticmethod
    def glow(word_img, col, strength=1.0, m=34):
        """A soft halo in the word's colour."""
        a = Image.new("L", (word_img.width + 2 * m, word_img.height + 2 * m))
        a.paste(word_img.getchannel("A"), (m, m))
        a = a.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(14))
        g = Image.new("RGBA", a.size, col + (0,))
        g.putalpha(a.point(lambda v: min(255, int(v * 1.5 * strength))))
        return g

    def draw(self, im, t, hold=0.35):
        act = None
        for it in self.items:
            if it[0] <= t < it[1] + hold:
                act = it
        if act is None:
            return
        t0, t1, words, total, hh = act
        if t >= t1 and any(o[0] <= t < o[1] for o in self.items if o is not act):
            return
        k = ease_out_back(clamp((t - t0) / 0.14), 2.0)
        pad = 60
        lay = Image.new("RGBA", (int(total) + 2 * pad, hh + 2 * pad))
        halo = Image.new("RGBA", lay.size)
        pulse = 0.8 + 0.2 * math.sin(t * 9)
        for img, x, w, w0, w1, cimg, gl, wg in words:
            cx, cy = pad + x + img.width / 2, pad + hh / 2
            if t >= w0:                                       # spoken: colour and a glow, with a little pop
                pk = clamp((t - w0) / 0.16)
                s = 1 + 0.22 * math.sin(math.pi * pk)
                src = cimg
                g = scaled(gl, s * (1 + 0.15 * (1 - pk)))
                ga = min(1.0, pulse + 0.6 * (1 - pk))
            else:
                s, src, g, ga = 1.0, img, wg, 1.0
            paste_center(halo, g, cx, cy, ga)
            sp = scaled(src, s)
            lay.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))
        sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))            # soft drop shadow under the letters
        sh.putalpha(lay.getchannel("A").point(lambda v: v * 120 // 255))
        out = Image.new("RGBA", (lay.width + 12, lay.height + 14))
        out.alpha_composite(halo, (0, 0))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)), (6, 9))
        out.alpha_composite(lay, (0, 0))
        paste_center(im, scaled(out, max(0.01, k)), W / 2, CAP_Y)



# ----------------------------------------------------------------------------
# sounds
# ----------------------------------------------------------------------------
def sfx_clink():
    t = np.arange(int(0.8 * SR)) / SR
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * dcy) for f, a, dcy in
            ((2350, 1.0, 7), (3720, 0.6, 9), (5410, 0.35, 12), (1180, 0.4, 6)))
    n = np.random.default_rng(1).standard_normal(len(t))
    x += mv.highpass(n, 3000) * np.exp(-t * 80) * 0.6
    return x / (np.abs(x).max() + 1e-9)


def sfx_bell():
    """A restaurant service bell."""
    t = np.arange(int(1.2 * SR)) / SR
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * dcy) for f, a, dcy in
            ((2800, 1.0, 3.5), (2806, 0.8, 3.5), (7640, 0.4, 6), (5100, 0.25, 5)))
    n = np.random.default_rng(3).standard_normal(len(t))
    x += mv.highpass(n, 4000) * np.exp(-t * 120) * 0.5
    return x / (np.abs(x).max() + 1e-9)


def sfx_crunch(seed=0):
    t = np.arange(int(0.22 * SR)) / SR
    rng = np.random.default_rng(seed)
    x = np.zeros_like(t)
    for at in rng.uniform(0, 0.12, 14):
        i = int(at * SR)
        k = np.arange(min(500, len(t) - i))
        x[i:i + len(k)] += rng.uniform(0.4, 1) * np.exp(-k / 90) * rng.standard_normal(len(k))
    x = mv.highpass(x, 1200) + 0.5 * mv.lowpass(x, 600)
    return x / (np.abs(x).max() + 1e-9)


def sfx_slide():
    t = np.arange(int(0.35 * SR)) / SR
    n = np.random.default_rng(6).standard_normal(len(t))
    x = (mv.lowpass(n, 3000) - mv.lowpass(n, 400)) * np.sin(np.pi * t / 0.35) ** 2
    return x / (np.abs(x).max() + 1e-9)


def sfx_correct():
    return ml.sfx_correct()


# ----------------------------------------------------------------------------
# shared pieces
# ----------------------------------------------------------------------------
class Puzzle:
    """The word in alphabet cookies on a plate; the missing (pink frosted) cookies fall in on the reveal."""

    def __init__(self, word, pattern, plate_img):
        self.word, self.pattern = word, pattern
        self.plate = plate_img
        n = len(word)
        self.slot = min(122, 880 / n)
        self.cook = {ch: cookie(ch, self.slot) for ch in set(word)}
        self.frost = {ch: cookie(ch, self.slot, True) for ch in set(word)}
        self.gap = gap_tile(self.slot)
        self.missing = [i for i, ch in enumerate(pattern) if ch == "_"]
        self.kiss = emoji("🤌", 110)
        r = random.Random(len(word))
        self.crumbs = [[(r.uniform(-1, 1) * 260, r.uniform(-420, -120), r.uniform(4, 9)) for _ in range(10)]
                       for _ in self.missing]

    def image(self, rv, pulse=0.0):
        im = self.plate.copy()
        cx, cy = im.width / 2, im.height / 2 - 2
        n = len(self.word)
        x0 = cx - self.slot * (n - 1) / 2
        d = ImageDraw.Draw(im)
        for i, ch in enumerate(self.word):
            x = x0 + i * self.slot
            wob = 3 * math.sin(i * 1.7 + pulse * 2)
            if i in self.missing:
                j = self.missing.index(i)
                k = clamp((rv - 0.05 * j) / 0.22) if rv > 0 else 0.0
                if k <= 0:
                    paste_center(im, scaled(self.gap, 1 + 0.08 * pulse), x, cy)
                else:
                    paste_center(im, scaled(self.frost[ch], max(0.01, ease_out_back(k, 2.4))), x,
                                 cy - 120 * (1 - ease_out_cubic(k)))
                    kc = rv - 0.05 * j - 0.18
                    if 0 < kc < 0.5:                         # crumbs fly off as it lands
                        for vx, vy, sz in self.crumbs[j]:
                            px, py = x + vx * kc, cy + vy * kc + 1600 * kc * kc
                            d.ellipse((px - sz, py - sz, px + sz, py + sz), fill=(196, 136, 70, int(255 * (1 - kc / 0.5))))
            else:
                paste_center(im, self.cook[ch], x, cy + wob * 0.3)
        return im


def draw_plate(im, img, t_in, out_k=0.0, pulse=0.0, rot=0.0):
    """Slide the plate across the table (in from the right), then away to the left."""
    k = clamp(t_in / 0.32)
    x = PLATE_C[0] + 900 * (1 - ease_out_back(k, 1.3))
    r = rot + 10 * (1 - ease_out_cubic(k))
    s = 1 + 0.015 * pulse
    a = 1.0
    if out_k > 0:
        e = ease_in_cubic(out_k)
        x -= 1100 * e
        r -= 12 * e
    paste_center(im, scaled(img, s).rotate(r, Image.BICUBIC, expand=True), x, PLATE_C[1], a)
    return x


class Steam:
    def __init__(self):
        r = random.Random(4)
        self.w = [(r.uniform(-360, 360), r.uniform(0, 3), r.uniform(0.7, 1.2)) for _ in range(5)]

    def draw(self, im, T, cx, a=1.0):
        lay = Image.new("RGBA", (W, 420))
        d = ImageDraw.Draw(lay)
        for dx, ph, sp in self.w:
            k = ((T * sp * 0.6 + ph) % 1.0)
            pts = [(cx + dx + 22 * math.sin(yy / 28 + T * 3 + ph), 400 - yy - k * 120) for yy in range(0, 240, 12)]
            al = int(120 * math.sin(math.pi * k) * a)
            if al > 4:
                d.line(pts, fill=(255, 255, 255, al), width=10, joint="curve")
        lay = lay.filter(ImageFilter.GaussianBlur(5))
        im.alpha_composite(lay, (0, PLATE_C[1] - 520))


class Baguette:
    """The timer: a baguette that gets bitten on every beat as time runs out."""

    def __init__(self):
        self.x0, self.x1 = 120, 960
        self.h = 54

    def draw(self, im, frac, bites=0):
        y, h = BREAD_Y, self.h
        L = 140 + (self.x1 - self.x0 - 140) * clamp(frac)
        x0, x1 = self.x0, self.x0 + L
        lay = Image.new("RGBA", (W, h + 40))
        d = ImageDraw.Draw(lay)
        cy = 20 + h / 2
        d.rounded_rectangle((x0, cy - h / 2 + 6, x1, cy + h / 2 + 6), h // 2, fill=(0, 0, 0, 70))
        d.rounded_rectangle((x0, cy - h / 2, x1, cy + h / 2), h // 2, fill=(212, 150, 72, 255))
        d.rounded_rectangle((x0 + 6, cy - h / 2 + 4, x1 - 6, cy - 4), h // 3, fill=(234, 180, 100, 255))
        for sx in np.arange(x0 + 40, x1 - 30, 70):           # scored cuts
            d.line((sx, cy + 10, sx + 34, cy - 14), fill=(246, 214, 150, 255), width=7)
        if frac < 0.995:                                      # bitten end
            for j in range(3):
                by = cy - h / 2 + (j + 0.5) * h / 3
                d.ellipse((x1 - 14, by - 13, x1 + 14, by + 13), fill=(0, 0, 0, 0))
            d.rectangle((x1 - 2, cy - h / 2, x1 + 20, cy + h / 2), fill=(0, 0, 0, 0))
            for j in range(3):
                by = cy - h / 2 + (j + 0.5) * h / 3
                d.ellipse((x1 - 16, by - 11, x1 + 4, by + 11), fill=(246, 230, 196, 255))
        im.alpha_composite(lay, (0, int(y - 20 - h / 2)))


class OrderPad:
    """The answers, written on the waiter's order pad with the food's emoji and a check."""

    def __init__(self):
        self.nums = [ink(f"{i + 1})", 68, fill=PEN) for i in range(len(WORDS))]
        self.words = []
        for w, _, _, e in WORDS:
            t = ink(w, 68 if len(w) < 10 else 62, fill=(28, 60, 160))
            self.words.append(join(t, emoji(e, 54), gap=10))

    def pos(self, i):
        return LIST_X + 70, LIST_Y0 + i * LIST_DY

    def draw(self, im, shown_nums, done, active=None, T=0.0, check_k=None):
        for i in range(len(WORDS)):
            k = shown_nums[i] if shown_nums is not None else 1.0
            if k <= 0.01:
                continue
            x, y = LIST_X + 6, LIST_Y0 + i * LIST_DY
            if active == i:
                hl = Image.new("RGBA", (124, 70), MUSTARD + (int(140 + 70 * beat_pulse(T)),))
                paste_center(im, hl, x + 4, y + 2)
            paste_center(im, scaled(self.nums[i], ease_out_back(k, 2.0)), x, y)
            if i in done:
                wx, wy = self.pos(i)
                img = self.words[i]
                im.alpha_composite(img, (int(wx), int(wy - img.height / 2)))
                ck = 1.0 if check_k is None or check_k[0] != i else check_k[1]
                if ck > 0:
                    cx = wx + img.width + 34
                    pts = [(cx - 22, wy), (cx - 4, wy + 20), (cx + 30, wy - 26)]
                    if ck < 1:
                        pts = pts[:2] if ck < 0.4 else [pts[0], pts[1], (pts[1][0] + (pts[2][0] - pts[1][0]) *
                                                                          (ck - 0.4) / 0.6, pts[1][1] +
                                                                          (pts[2][1] - pts[1][1]) * (ck - 0.4) / 0.6)]
                    ImageDraw.Draw(im).line(pts, fill=RED + (255,), width=10, joint="curve")


class Burst:
    """The food's emoji explodes all over the screen."""

    def __init__(self, e, seed, cx, cy, n=18):
        r = random.Random(seed)
        self.items = [(scaled(emoji(e, 120), r.uniform(0.5, 1.1)), r.uniform(0, 2 * math.pi), r.uniform(700, 1500),
                       r.uniform(-500, 500)) for _ in range(n)]
        self.c = (cx, cy)

    def draw(self, im, k):
        if not 0 < k < 1.2:
            return
        for spr, ang, sp, spin in self.items:
            e = 1 - math.exp(-k * 3)
            x = self.c[0] + math.cos(ang) * sp * e * 0.6
            y = self.c[1] + math.sin(ang) * sp * e * 0.6 + 900 * k * k
            paste_center(im, spr.rotate(spin * k, Image.BICUBIC, expand=True), x, y, clamp(1.4 - k * 1.2))


def fire_row(im, T, a=1.0):
    """Kitchen fire along the bottom of the screen (the #10 round)."""
    f = emoji("🔥", 150)
    for i in range(8):
        x = 70 + i * 135
        s = 0.8 + 0.25 * math.sin(T * 9 + i * 1.7) + 0.1 * math.sin(T * 23 + i)
        paste_center(im, scaled(f, s), x, H - 40 - 30 * s, a)
    glow = Image.new("RGBA", (W, 360))
    gd = ImageDraw.Draw(glow)
    for j in range(12):
        gd.rectangle((0, 360 - j * 30, W, 360), fill=(255, 120, 20, int(14 * a)))
    im.alpha_composite(glow, (0, H - 360))


# ----------------------------------------------------------------------------
# scenes
# ----------------------------------------------------------------------------
class Intro(mv.Scene):
    """Frame one: the #10 plate slides onto the table as the chalkboard sign drops in; the narrator asks the
    question (highlighter captions), the numbers pop down the order pad, then LET'S GO."""

    def __init__(self, ui, tts):
        super().__init__()
        self.ui = ui
        self.caps = ColorCaptions()
        t = 0.05
        for text, phrases in INTRO:
            clip = tts.say(text, speed=1.2) if tts else None
            ln = len(clip) / SR if clip is not None else 0.11 * len(text)
            if clip is not None:
                self.voices.append((t, clip))
            self.caps.add(t, ln, phrases)
            t += ln + 0.08
        self.dur = math.ceil((t + 0.25) / B) * B
        w, pat, _, _ = WORDS[-1]
        self.puz = Puzzle(w, pat, ui["plate"])
        self.tag = join(ink(f"#{N}", 64, fill=(255, 255, 255), stroke=6, stroke_fill=RED), emoji("💀", 60),
                        ink("ONLY 1% GET IT", 46, fill=(255, 255, 255), stroke=5, stroke_fill=RED), gap=10)
        self.sounds += [(0.0, sfx_slide(), 0.9), (0.05, sfx_clink(), 0.8), (0.0, mq.sfx_boom(), 0.9),
                        (self.dur - 0.32, sfx_slide(), 0.8), (self.dur - 0.3, mv.sfx_whoosh(0.4), 0.7)]
        for i in range(N):
            self.sounds.append((0.35 + 0.13 * i, mv.sfx_pop(), 0.5))

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        im = ui["table"].copy()
        shown = [clamp((t - 0.35 - 0.13 * i) / 0.2) for i in range(N)]
        ui["pad"].draw(im, shown, [], None, T)
        kb = ease_out_back(clamp(t / 0.25), 1.5)
        paste_center(im, scaled(ui["sign"], (1.1 - 0.1 * kb) if t < 0.25 else 1.0), W / 2, BANNER_Y)
        out_k = clamp((t - (self.dur - 0.32)) / 0.3)
        ui["steam"].draw(im, T, PLATE_C[0], 1 - out_k)
        draw_plate(im, self.puz.image(0.0, beat_pulse(T)), t + 0.3, out_k, beat_pulse(T), -1.5)
        kt = ease_out_back(clamp((t - 0.25) / 0.25), 2.2) * (1 - out_k)
        if kt > 0.01:
            paste_center(im, scaled(self.tag, kt).rotate(3, Image.BICUBIC, expand=True), W / 2, BREAD_Y)
        ke = ease_out_back(clamp((t - 2.6) / 0.25), 2.2)
        if ke > 0.01:
            paste_center(im, scaled(ui["chef"], ke * (1 + 0.06 * beat_pulse(T))).rotate(8 * math.sin(T * 3),
                                                                                      Image.BICUBIC, expand=True),
                         *SIDE_C)
        self.caps.draw(im, t)
        im = float_cam(im, T, 1 - clamp(t / 0.25))
        if t < 0.15:
            im = shake(im, 26 * (1 - t / 0.15), t)
        return im


class Round(mv.Scene):
    def __init__(self, idx, ui, tts):
        super().__init__()
        self.idx, self.ui = idx, ui
        word, pat, tier, em = WORDS[idx]
        self.word, self.tier = word, tier
        self.last = idx == len(WORDS) - 1
        n = 5 if self.last else 3
        guess = GUESS + (2 if self.last else 0)
        self.count_beats = list(range(guess - n, guess))
        self.reveal = guess * B
        self.dur = (guess + POST) * B
        self.puz = Puzzle(word, pat, ui["plate"])
        self.rot = -1.5 if idx % 2 else 1.5
        self.caps = ColorCaptions()
        prompt = f"Number {NUM_WORDS[idx]}!" + (" Only one percent get this!" if self.last else "")
        phrases = [f"NUMBER {idx + 1}"] + (["ONLY 1% GET THIS!"] if self.last else [])
        v_q = tts.say(prompt, speed=1.2) if tts else None
        lq = len(v_q) / SR if v_q is not None else 0.8
        self.caps.add(0.05, lq, phrases)
        v_a = tts.say(word.capitalize() + "!", speed=1.12) if tts else None
        la = len(v_a) / SR if v_a is not None else 0.7
        self.caps.add(self.reveal + 0.05, la, [word + "!"])
        if tts:
            self.voices += [(0.05, v_q), (self.reveal + 0.05, v_a)]
        tg = ink(tier, 40, fill=(255, 255, 255))
        self.tag = rounded_card(tg.width + 40, tg.height + 18, (tg.height + 18) // 2, TIER_COL[tier] + (255,),
                                outline=PEN + (255,), width=4)
        paste_center(self.tag, tg, self.tag.width / 2, self.tag.height / 2)
        self.think = emoji("😰" if tier in ("INSANE", "GENIUS") else "🤔", 150)
        self.food = emoji(em, 170)
        self.big3 = {k: ink(str(k), 76, fill=(255, 255, 255), stroke=7, stroke_fill=RED if k == 1 else PEN)
                     for k in range(1, n + 1)}
        self.fly_img = ui["pad"].words[idx]
        self.burst = Burst(em, idx * 13, PLATE_C[0], PLATE_C[1])
        self.banner = None
        if self.last:
            self.banner = fit(join(ink(f"#{N}: ONLY 1% GET THIS", 76, fill=(255, 255, 255), stroke=7, stroke_fill=RED),
                                   emoji("💀", 80), gap=10), 1010)
        self.cta = None
        if idx == 3:
            self.cta = sticky(330, 190, (255, 236, 112))
            paste_center(self.cta, ink("GOT 3/3?", 48, fill=PEN), self.cta.width / 2, self.cta.height / 2 - 30)
            paste_center(self.cta, join(ink("HIT LIKE", 48, fill=RED), emoji("👍", 52), gap=8), self.cta.width / 2,
                         self.cta.height / 2 + 32)
        rr = random.Random(idx * 31)
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1100, -400), rr.randint(12, 24),
                      rr.choice([RED, MUSTARD, (255, 255, 255), (96, 170, 80), (236, 140, 60)]), rr.uniform(0, 3))
                     for _ in range(44)]
        # sounds
        self.sounds += [(0.0, sfx_slide(), 0.9), (0.18, sfx_clink(), 0.8), (0.02, mq.sfx_boom(), 0.45)]
        for j, b in enumerate(self.count_beats):
            self.sounds += [(b * B, mq.sfx_tock(high=j == n - 1), 0.8), (b * B, sfx_crunch(idx * 5 + j), 0.7)]
            if self.last:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        for b in range(1, self.count_beats[0]):
            self.sounds.append((b * B, sfx_crunch(idx * 3 + b + 50), 0.4))
        self.sounds.append((self.reveal - 0.8 * B, mv.sfx_riser(0.8 * B), 0.5))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, sfx_bell(), 0.9), (rv0 + 0.03, sfx_correct(), 0.5),
                        (rv0 + 0.12, sfx_crunch(idx + 99), 0.6), (rv0 + 0.22, sfx_crunch(idx + 98), 0.5),
                        (rv0 + 0.3, mv.sfx_pop(), 0.7), (rv0 + FLY_AT, mv.sfx_whoosh(0.35), 0.7),
                        (rv0 + FLY_AT + 0.38, sfx_scribble(0.3, idx + 9), 0.9), (rv0 + FLY_AT + 0.4, mv.sfx_pop(), 0.6),
                        (self.dur - 0.32, sfx_slide(), 0.8)]
        if self.last:
            self.sounds += [(0.0, mq.sfx_glitch(), 0.7), (0.05, mq.sfx_levelup(), 0.5)]
        if self.cta is not None:
            self.sounds += [(0.35, mv.sfx_pop(), 0.8), (0.37, mq.sfx_pling(), 0.4)]

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        rv = t - self.reveal
        im = ui["table"].copy()
        if self.last and rv <= 0:
            im.alpha_composite(ui["red"][int(10 * (0.45 + 0.55 * beat_pulse(T)))])
        done = list(range(self.idx))
        landed = rv > FLY_AT + 0.4
        if landed:
            done.append(self.idx)
        ck = (self.idx, clamp((rv - FLY_AT - 0.42) / 0.2)) if landed else None
        ui["pad"].draw(im, None, done, None if landed else self.idx, T, ck)
        paste_center(im, ui["sign"], W / 2, BANNER_Y)
        pulse = beat_pulse(T)
        for b in self.count_beats:
            tb = t - b * B
            if 0 <= tb < 0.2:
                pulse = max(pulse, 1.6 * (1 - tb / 0.2))
        out_k = clamp((t - (self.dur - 0.32)) / 0.3)
        ui["steam"].draw(im, T, PLATE_C[0], (1 - out_k) * (1.6 if rv > 0 else 1.0))
        draw_plate(im, self.puz.image(rv, beat_pulse(T)), t, out_k, pulse, self.rot)
        if rv <= 0:                                           # the baguette timer, bitten on every beat
            frac = 1 - clamp((t - 0.25) / (self.reveal - 0.25))
            ui["bread"].draw(im, frac)
            for j, b in enumerate(self.count_beats):
                tb = t - b * B
                if 0 <= tb < B:
                    num = self.big3[len(self.count_beats) - j]
                    s = 1.6 - 0.6 * ease_out_cubic(clamp(tb / 0.12))
                    paste_center(im, scaled(num, s), 1010, BREAD_Y, 1 - clamp((tb - 0.3) / 0.15))
        paste_center(im, self.tag.rotate(6, Image.BICUBIC, expand=True), SIDE_C[0], SIDE_C[1] - 160)
        if rv <= 0:
            ks = ease_out_back(clamp(t / 0.3), 2.0)
            paste_center(im, scaled(self.think, ks * (1 + 0.06 * beat_pulse(T))).rotate(
                8 * math.sin(T * 3), Image.BICUBIC, expand=True), *SIDE_C)
        else:
            ks = ease_out_back(clamp((rv - 0.2) / 0.25), 2.2)
            paste_center(im, scaled(self.food, max(0.01, ks) * (1 + 0.06 * beat_pulse(T))).rotate(
                10 * math.sin(T * 3), Image.BICUBIC, expand=True), *SIDE_C)
        if self.cta is not None and 0.35 < t < self.reveal:
            kc = ease_out_back(clamp((t - 0.35) / 0.3), 2.0) * (1 - clamp((t - self.reveal + 0.3) / 0.3))
            paste_center(im, scaled(self.cta, kc).rotate(7, Image.BICUBIC, expand=True), 860, 1440)
        if self.banner is not None and t < 1.1:
            kb = ease_out_back(clamp(t / 0.2), 2.0) * (1 - clamp((t - 0.85) / 0.25))
            paste_center(im, scaled(self.banner, kb).rotate(-3, Image.BICUBIC, expand=True), W / 2, BREAD_Y + 2)
        if self.last and rv <= 0.3:
            fire_row(im, T, 1 - clamp(rv / 0.3) if rv > 0 else clamp(t / 0.3))
        if rv > 0:
            kk = ease_out_back(clamp((rv - 0.28) / 0.25), 2.4) * (1 - clamp((rv - FLY_AT) / 0.2))
            if kk > 0.01:                                     # chef's kiss
                paste_center(im, scaled(self.puz.kiss, kk).rotate(-12, Image.BICUBIC, expand=True),
                             PLATE_C[0] + 420, PLATE_C[1] - 130)
            self.burst.draw(im, rv)
            d = ImageDraw.Draw(im)
            if rv < 1.4:
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = PLATE_C[0] + vx * rv, PLATE_C[1] + vy * rv + 2200 * rv * rv
                    if py < H:
                        w2 = sz * abs(math.cos(spin + rv * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,))
        if FLY_AT < rv < FLY_AT + 0.42:                       # the word flies onto the order pad
            k = ease_in_out(clamp((rv - FLY_AT) / 0.4))
            wx, wy = ui["pad"].pos(self.idx)
            tx, ty = wx + self.fly_img.width / 2, wy
            x = PLATE_C[0] + (tx - PLATE_C[0]) * k
            y = PLATE_C[1] + (ty - PLATE_C[1]) * k - 160 * math.sin(math.pi * k)
            paste_center(im, scaled(self.fly_img, 1.5 - 0.5 * k).rotate(10 * (1 - k), Image.BICUBIC, expand=True), x, y)
        if rv > 0 and rv < 0.12:
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 250, 230, int(170 * (1 - rv / 0.12)))))
        self.caps.draw(im, t)
        punch = (1 - clamp(t / 0.2)) * 0.6 + (1 - clamp(rv / 0.25) if rv > 0 else 0.0)
        im = float_cam(im, T, punch)
        if 0 < rv < 0.3:
            im = shake(im, 24 * (1 - rv / 0.3), t)
        elif rv <= 0:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.12:
                    im = shake(im, (13 if self.last else 7) * (1 - tb / 0.12), t)
        if t < 0.12:
            im = shake(im, 14 * (1 - t / 0.12), t + 1)
        return im


class Ending(mv.Scene):
    """The full order, the bill with chef ratings and a PAID stamp; then it fades into the first frame."""

    def __init__(self, ui, intro, tts):
        super().__init__()
        self.ui, self.intro = ui, intro
        self.caps = ColorCaptions()
        clip = tts.say(END[0], speed=1.15) if tts else None
        ln = len(clip) / SR if clip is not None else 2.0
        if clip is not None:
            self.voices.append((0.1, clip))
        self.caps.add(0.1, ln, END[1])
        self.dur = math.ceil((0.1 + ln + 0.5) / B) * B
        bill = sticky(960, 300, CREAM)
        bd = ImageDraw.Draw(bill)
        bx, by = 40, 40
        bd.rectangle((bx, by, bx + 960, by + 62), fill=(40, 44, 42, 255))
        paste_center(bill, ink("YOUR BILL: HOW MANY DID YOU GET?", 40, fill=(255, 255, 255)), bx + 480, by + 32)
        rows = [("8", "MICHELIN CHEF", "⭐"), ("6-7", "HEAD CHEF", "👨‍🍳"), ("4-5", "LINE COOK", "🍳"),
                ("0-3", "BURNT TOAST", "🍞")]
        for i, (sc, g, e) in enumerate(rows):
            x = bx + 40 + (i % 2) * 470
            y = by + 118 + (i // 2) * 100
            bd.line((x - 10, y + 44, x + 430, y + 44), fill=(200, 196, 186, 255), width=3)
            bill.alpha_composite(ink(sc, 46, fill=PEN), (int(x), int(y - 24)))
            gi = ink(g, 40 if len(g) > 10 else 44, fill=RED)
            bill.alpha_composite(gi, (int(x + 100), int(y - 22)))
            bill.alpha_composite(emoji(e, 52), (int(x + 110 + gi.width), int(y - 26)))
        self.bill = bill
        st = ink("PAID", 96, fill=RED)
        ring = Image.new("RGBA", (st.width + 60, st.height + 40))
        ImageDraw.Draw(ring).rounded_rectangle((4, 4, ring.width - 5, ring.height - 5), 18, outline=RED + (255,),
                                               width=10)
        paste_center(ring, st, ring.width / 2, ring.height / 2)
        self.stamp = ring.rotate(-14, Image.BICUBIC, expand=True)
        self.comment = sticky(560, 150, (255, 236, 112))
        paste_center(self.comment, join(ink("COMMENT YOUR SCORE", 44, fill=PEN), emoji("👇", 48), gap=8),
                     self.comment.width / 2, self.comment.height / 2 + 6)
        self.sounds += [(0.0, sfx_slide(), 0.9), (0.0, mv.sfx_whoosh(0.5), 0.7), (0.4, mq.sfx_levelup(), 0.8),
                        (0.9, mq.sfx_boom(), 0.8), (0.9, sfx_slap(), 0.8), (0.92, sfx_bell(), 0.6)]

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        im = ui["table"].copy()
        ui["pad"].draw(im, None, list(range(len(WORDS))), None, T)
        paste_center(im, ui["sign"], W / 2, BANNER_Y)
        draw_plate(im, self.bill, t, 0.0, beat_pulse(T), -1.5)
        ks = clamp((t - 0.9) / 0.12)
        if ks > 0:
            paste_center(im, scaled(self.stamp, (1.8 - 0.8 * ease_out_cubic(ks)) * 0.8), 880, 720, min(1.0, ks * 2))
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


def mix_audio(scenes, starts, total):
    """SFX + narrator + our Funiculì, Funiculà tarantella (ducked under the voice)."""
    n = int(total * SR) + SR
    fx = np.zeros(n)
    voice = np.zeros(n)
    for sc, st in zip(scenes, starts):
        for at, arr, g in sc.sounds:
            i = int((st + at) * SR)
            fx[i:i + len(arr)] += arr[: n - i] * g
        for at, arr in sc.voices:
            i = int((st + at) * SR)
            voice[i:i + len(arr)] += arr[: n - i]
    fx /= np.abs(fx).max() + 1e-9
    env = mv.lowpass(np.abs(voice), 8)
    duck = mv.lowpass(1 - 0.55 * np.clip(env / 0.05, 0, 1), 3)
    mus = np.zeros(n)
    m = tm.make_funiculi(total)
    mus[:len(m)] = m
    mix = np.tanh(1.1 * (0.62 * mus * duck + 0.55 * fx * (0.6 + 0.4 * duck) + voice)) / np.tanh(1.1)
    return (np.clip(np.stack([mix, mix], 1), -1, 1) * 32767).astype(np.int16)


def build(voice="am_adam", voice_pack=None):
    if voice_pack:
        tts = cq.Voices(voice_pack.split(","))
    else:
        tts = mv.TTS(voice, "en-us") if voice != "none" else None
    ui = {"table": tablecloth(), "sign": chalk_sign(), "strip": receipt_strip(), "plate": plate(), "steam": Steam(),
          "bread": Baguette(), "pad": OrderPad(), "chef": emoji("👨‍🍳", 160), "red": red_tints()}
    intro = Intro(ui, tts)
    rounds = [Round(i, ui, tts) for i in range(len(WORDS))]
    scenes = [intro, *rounds, Ending(ui, intro, tts)]
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    im = ui["table"].copy()
    pad = ui["pad"]
    pad.draw(im, None, [0, 1, 2], None, 0.0)
    for i in range(3, N):
        x, y = pad.pos(i)
        im.alpha_composite(ink("?", 62, fill=(150, 170, 150)), (int(x), int(y - 36)))
    paste_center(im, ui["sign"], W / 2, BANNER_Y)
    w, pat, _, _ = WORDS[-1]
    puz = Puzzle(w, pat, ui["plate"])
    ui["steam"].draw(im, 1.3, PLATE_C[0])
    paste_center(im, scaled(puz.image(0.0), 1.03).rotate(-2, Image.BICUBIC, expand=True), PLATE_C[0], PLATE_C[1] + 10)
    tag = join(ink(f"#{N}", 86, fill=(255, 255, 255), stroke=8, stroke_fill=RED), emoji("💀", 80),
               ink("ONLY 1% GET IT", 62, fill=(255, 255, 255), stroke=7, stroke_fill=RED), gap=10)
    paste_center(im, fit(tag, 1000).rotate(3, Image.BICUBIC, expand=True), W / 2, 335)
    paste_center(im, emoji("👨‍🍳", 220).rotate(-8, Image.BICUBIC, expand=True), 890, 1120)
    big = ink(f"{N}/{N}?", 116, fill=(255, 255, 255), stroke=9, stroke_fill=RED)
    paste_center(im, big.rotate(8, Image.BICUBIC, expand=True), 850, 1400)
    ui["bread"].draw(im, 0.4)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_food_letters_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--voice-pack", default=None, help="comma-separated voice pack folders (lines.txt + 00.wav...)")
    ap.add_argument("--music", default="funiculi", choices=["funiculi", "phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    quiet = a.cover
    scenes, starts, total, ui = build(a.voice if not quiet else "none", None if quiet else a.voice_pack)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "food_letters_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"food_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_food_letters")
    os.makedirs(work, exist_ok=True)
    for f in os.listdir(work):
        os.remove(os.path.join(work, f))
    wav = os.path.join(work, "audio.wav")
    mv.write_wav(wav, mix_audio(scenes, starts, total) if a.music == "funiculi"
                 else mmq.mix_audio(scenes, starts, total, a.music))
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
