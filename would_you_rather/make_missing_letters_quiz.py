#!/usr/bin/env python3
""""GUESS THE 10 SCHOOL WORDS BY THEIR MISSING LETTERS" Short (1080x1920), maximum edit, notebook look.

Everything happens on a page of a school notebook (blue rule lines, red margin, punched holes, ballpoint
doodles) under a school-bus-yellow title strip taped to the page; the camera floats gently and punches
in on the beat. The narrator's words appear as captions that a yellow highlighter swipes over as they are
spoken. A numbered list 1) to 10) is written down the page. Each round a yellow sticky note slaps onto the
page with a word that has letters missing (P_NC_L), a pencil timer shrinks as the clock runs out (3-2-1),
then the missing letters pop in in red teacher's pen, the word flies into its row of the list and gets a
red check mark, and the note peels off for the next one. Easy to genius; #10 is the "only 1%" one (red
alert, longer countdown). The first frame already shows the game (the #10 puzzle slapping onto the page).
A like note after round 3 and a report-card ending (A+ to F) that loops back to the start.

    python3 make_missing_letters_quiz.py
    python3 make_missing_letters_quiz.py --stills 0,5,9
    python3 make_missing_letters_quiz.py --cover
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

import brand  # noqa: E402
import christmas_music as xm  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import join, rfont  # noqa: E402
from make_map_quiz_crazy import beat_pulse, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
PAPER = (250, 248, 240)
RULE = (170, 202, 234)
MARGIN = (236, 120, 120)
PEN = (30, 32, 48)
BLUE_INK = (30, 66, 172)
RED_PEN = (214, 38, 38)
NOTE = (255, 236, 112)
BUS = (255, 204, 0)
HL = (255, 228, 40)
GREEN = (60, 170, 80)
BANNER_Y = 182
CAP_Y = 338
NOTE_C = (540, 565)
PENCIL_Y = 735
LIST_X, LIST_Y0, LIST_DY = 64, 840, 90
SIDE_C = (870, 1020)
GUESS = 7                             # beats from the note landing to the answer
POST = 3                              # beats after the answer
FLY_AT = 0.55

WORDS = [  # word, shown pattern, tier, sticker
    ("PENCIL", "P_NC_L", "EASY", "😎"),
    ("TEACHER", "TE_CH_R", "EASY", "🍎"),
    ("RULER", "R_L_R", "EASY", "📏"),
    ("BACKPACK", "B_CKP_CK", "MEDIUM", "🎒"),
    ("NOTEBOOK", "N_T_B_OK", "MEDIUM", "📓"),
    ("HOMEWORK", "H_M_W_RK", "MEDIUM", "😩"),
    ("LIBRARY", "L_BR_R_", "HARD", "📚"),
    ("SCIENCE", "S_I_N_E", "HARD", "🧪"),
    ("CALCULATOR", "C_L_U_AT_R", "INSANE", "🧮"),
    ("DICTIONARY", "D_C_I_N_RY", "GENIUS", "🧠"),
]
TIER_COL = {"EASY": (70, 170, 80), "MEDIUM": (236, 150, 40), "HARD": (214, 60, 50), "INSANE": (150, 60, 200),
            "GENIUS": (30, 30, 40)}
NUM_WORDS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
INTRO = [("Can you guess these ten school words from their missing letters?",
          ["CAN YOU GUESS", "THESE 10 SCHOOL WORDS", "FROM THEIR MISSING LETTERS?"]),
         ("Only a genius gets ten out of ten!", ["ONLY A GENIUS", "GETS 10 OUT OF 10!"]),
         ("Let's go!", ["LET'S GO!"])]
END = ("How many did you get? Comment below!", ["HOW MANY", "DID YOU GET?", "COMMENT BELOW!"])


def ink(text, size, fill=PEN, stroke=0, stroke_fill=PAPER):
    """Tight text image (no shadow) in the rounded bold font."""
    f = rfont(size)
    l, t, r, b = f.getbbox(text, stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 8, b - t + 8))
    ImageDraw.Draw(im).text((4 - l, 4 - t), text, font=f, fill=fill, stroke_width=stroke,
                            stroke_fill=stroke_fill)
    return im


def fit(im, max_w):
    return scaled(im, min(1.0, max_w / im.width))


def star_pts(cx, cy, r, rot=-90.0, inner=0.45):
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * inner
        a = math.radians(rot + 36 * k)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


# ----------------------------------------------------------------------------
# the page
# ----------------------------------------------------------------------------
def notebook_page():
    rng = np.random.default_rng(3)
    g = rng.normal(0, 1, (H // 4, W // 4)).astype(np.float32)
    g = np.asarray(Image.fromarray(((g * 20) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC),
                   np.float32) / 128 - 1
    base = np.array(PAPER, np.float32)[None, None, :] * (1 + 0.012 * g[..., None])
    yy = np.linspace(-1, 1, H)[:, None, None]
    xx = np.linspace(-1, 1, W)[None, :, None]
    base *= 1 - 0.05 * (xx ** 2 + yy ** 2)                   # a soft vignette on the paper
    im = Image.fromarray(base.clip(0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    y = LIST_Y0 + 36 - LIST_DY * 9
    while y < H:                                              # rule lines under the list rows
        if y > 120:
            d.line((0, y, W, y), fill=RULE + (255,), width=3)
        y += LIST_DY
    for x in (150, 157):                                      # the red margin
        d.line((x, 0, x, H), fill=MARGIN + (230,), width=3)
    for hy in (0.22, 0.5, 0.78):                              # punched holes
        cy = int(H * hy)
        d.ellipse((24, cy - 26, 76, cy + 26), fill=(214, 210, 200, 255))
        d.ellipse((28, cy - 22, 72, cy + 22), fill=(232, 229, 220, 255))
    doodle(im)
    return im


def doodle(im):
    """Faint ballpoint doodles in the free spaces of the page."""
    lay = Image.new("RGBA", im.size)
    d = ImageDraw.Draw(lay)
    c = (60, 84, 170, 255)
    w = 5
    r = random.Random(11)

    def star(x, y, s):
        p = star_pts(x, y, s)
        d.line(p + [p[0]], fill=c, width=w, joint="curve")

    def smiley(x, y, s):
        d.ellipse((x - s, y - s, x + s, y + s), outline=c, width=w)
        d.ellipse((x - s * 0.4 - 5, y - s * 0.3 - 5, x - s * 0.4 + 5, y - s * 0.3 + 5), fill=c)
        d.ellipse((x + s * 0.4 - 5, y - s * 0.3 - 5, x + s * 0.4 + 5, y - s * 0.3 + 5), fill=c)
        d.arc((x - s * 0.55, y - s * 0.4, x + s * 0.55, y + s * 0.6), 20, 160, fill=c, width=w)

    def heart(x, y, s):
        pts = [(x + s * 16 * math.sin(t) ** 3 / 16, y - s * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t)
                                                        - math.cos(4 * t)) / 16) for t in np.linspace(0, 2 * math.pi, 60)]
        d.line(pts, fill=c, width=w)

    def spiral(x, y, s):
        pts = [(x + s * t / 12 * math.cos(t), y + s * t / 12 * math.sin(t)) for t in np.linspace(0, 12, 120)]
        d.line(pts, fill=c, width=w)

    def cube(x, y, s):
        o = s * 0.45
        d.rectangle((x - s / 2, y - s / 2, x + s / 2, y + s / 2), outline=c, width=w)
        d.rectangle((x - s / 2 + o, y - s / 2 - o, x + s / 2 + o, y + s / 2 - o), outline=c, width=w)
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            d.line((x + dx * s / 2, y + dy * s / 2, x + dx * s / 2 + o, y + dy * s / 2 - o), fill=c, width=w)

    def bolt(x, y, s):
        d.line([(x, y - s), (x - s * 0.4, y + s * 0.1), (x + s * 0.1, y + s * 0.1), (x - s * 0.2, y + s),
                (x + s * 0.45, y - s * 0.15), (x - s * 0.05, y - s * 0.15), (x + s * 0.25, y - s)], fill=c, width=w)

    def sun(x, y, s):
        d.ellipse((x - s * 0.45, y - s * 0.45, x + s * 0.45, y + s * 0.45), outline=c, width=w)
        for k in range(8):
            a = k * math.pi / 4
            d.line((x + math.cos(a) * s * 0.65, y + math.sin(a) * s * 0.65, x + math.cos(a) * s,
                    y + math.sin(a) * s), fill=c, width=w)

    def rocket(x, y, s):
        d.polygon([(x, y - s), (x + s * 0.3, y - s * 0.3), (x + s * 0.3, y + s * 0.5), (x - s * 0.3, y + s * 0.5),
                   (x - s * 0.3, y - s * 0.3)], outline=c, width=w)
        d.ellipse((x - s * 0.13, y - s * 0.35, x + s * 0.13, y - s * 0.1), outline=c, width=w)
        d.line([(x - s * 0.3, y + s * 0.1), (x - s * 0.55, y + s * 0.6), (x - s * 0.3, y + s * 0.5)], fill=c, width=w)
        d.line([(x + s * 0.3, y + s * 0.1), (x + s * 0.55, y + s * 0.6), (x + s * 0.3, y + s * 0.5)], fill=c, width=w)

    def word(x, y, text, size, rot):
        t = ink(text, size, fill=c)
        lay.alpha_composite(t.rotate(rot, Image.BICUBIC, expand=True), (int(x - t.width / 2), int(y - t.height / 2)))

    star(980, 820, 40)
    smiley(990, 1180, 48)
    heart(840, 1660, 2.8)
    spiral(965, 1500, 40)
    cube(860, 1320, 70)
    bolt(1000, 1760, 48)
    sun(105, 1860, 44)
    rocket(950, 980, 60)
    star(760, 1830, 30)
    word(860, 1450, "A+", 70, 12)
    word(990, 1060, "2+2=4", 40, -10)
    word(880, 1560, "ABC", 44, 8)
    word(830, 1760, "x² + y²", 38, -6)
    word(990, 1340, "π", 70, 0)
    for _ in range(6):                                        # little stars sprinkled around
        star(r.uniform(700, 1050), r.uniform(800, 1880), r.uniform(10, 18))
    lay.putalpha(lay.getchannel("A").point(lambda v: v * 70 // 255))
    im.alpha_composite(lay)


def tape(w=150, h=46, rot=0.0):
    t = Image.new("RGBA", (w, h), (238, 228, 196, 175))
    d = ImageDraw.Draw(t)
    for x in range(0, w, 6):                                  # torn ends
        d.polygon([(x, 0), (x + 3, 4), (x + 6, 0)], fill=(0, 0, 0, 0))
        d.polygon([(x, h), (x + 3, h - 4), (x + 6, h)], fill=(0, 0, 0, 0))
    return t.rotate(rot, Image.BICUBIC, expand=True)


def banner():
    l1 = ink("GUESS THE 10 SCHOOL WORDS", 66, fill=PEN)
    l2 = join(ink("BY THEIR MISSING LETTERS", 52, fill=(190, 30, 30)), emoji("✏️", 54), gap=10)
    w = max(l1.width, l2.width) + 80
    h = l1.height + l2.height + 44
    card = Image.new("RGBA", (w + 40, h + 50))
    sh = Image.new("RGBA", card.size)
    ImageDraw.Draw(sh).rounded_rectangle((24, 30, 24 + w, 30 + h), 16, fill=(0, 0, 0, 90))
    card.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    body = rounded_card(w, h, 16, BUS + (255,), outline=PEN + (255,), width=5)
    bd = ImageDraw.Draw(body)
    bd.line((18, 12, w - 18, 12), fill=PEN + (255,), width=4)        # school-bus trim
    bd.line((18, h - 13, w - 18, h - 13), fill=PEN + (255,), width=4)
    paste_center(body, l1, w / 2, 22 + l1.height / 2)
    paste_center(body, l2, w / 2, 26 + l1.height + l2.height / 2)
    card.alpha_composite(body, (20, 20))
    paste_center(card, tape(140, 42, 28), 70, 26)
    paste_center(card, tape(140, 42, -28), card.width - 70, 26)
    return card


def sticky(w=960, h=236, col=NOTE):
    """A sticky note with a soft shadow, a curled corner and tape on top."""
    pad = 40
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
    sh = Image.new("RGBA", im.size)
    ImageDraw.Draw(sh).polygon([(pad + 8, pad + 14), (pad + w + 10, pad + 16), (pad + w + 6, pad + h + 22),
                                (pad + 4, pad + h + 18)], fill=(0, 0, 0, 80))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    g = np.zeros((h, w, 4), np.uint8)
    k = np.linspace(0, 1, h)[:, None, None]
    g[..., :3] = (np.array(col) * (1.03 - 0.08 * k)).clip(0, 255).astype(np.uint8)
    g[..., 3] = 255
    note = Image.fromarray(g, "RGBA")
    nd = ImageDraw.Draw(note)
    c = 46                                                    # curled bottom-right corner
    nd.polygon([(w - c, h), (w, h - c), (w, h)], fill=(0, 0, 0, 0))
    nd.polygon([(w - c, h), (w, h - c), (w - c + 6, h - c + 6)], fill=tuple(int(v * 0.85) for v in col) + (255,))
    im.alpha_composite(note, (pad, pad))
    paste_center(im, tape(190, 52, -3), pad + w / 2, pad + 4)
    return im


# ----------------------------------------------------------------------------
# captions with a highlighter swipe
# ----------------------------------------------------------------------------
class Captions:
    """Phrases shown as they're spoken: each word gets swiped with a yellow highlighter in turn."""

    def __init__(self):
        self.items = []          # (t0, t1, words[(img, x_off, width, w0, w1)], total_width, height)
        self.cache = {}

    def add(self, t0, length, phrases):
        """Split a spoken clip of `length` seconds starting at t0 across its display phrases."""
        lens = [max(1, len(p.replace(" ", ""))) + 2 for p in phrases]
        tot = sum(lens)
        t = t0
        for p, ln in zip(phrases, lens):
            dur = length * ln / tot
            self.items.append(self.layout(p, t, t + dur))
            t += dur

    def layout(self, text, t0, t1, max_w=1000):
        size = 80
        while True:
            words = text.split()
            imgs = [ink(wd, size, fill=PEN) for wd in words]
            gap = size * 0.28
            total = sum(i.width for i in imgs) + gap * (len(imgs) - 1)
            if total <= max_w or size <= 44:
                break
            size -= 4
        chars = [len(wd) + 1 for wd in words]
        ct = sum(chars)
        out, x, tt = [], 0.0, t0
        for img, ch in zip(imgs, chars):
            wd = (t1 - t0) * ch / ct
            out.append((img, x, img.width, tt, tt + wd))
            x += img.width + gap
            tt += wd
        return (t0, t1, out, total, max(i.height for i in imgs))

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
        lay = Image.new("RGBA", (int(total) + 40, hh + 40))
        d = ImageDraw.Draw(lay)
        for img, x, w, w0, w1 in words:                      # the highlighter swipe
            p = clamp((t - w0) / max(0.05, (w1 - w0) * 0.7))
            if p > 0:
                x0 = 20 + x - 6
                d.rounded_rectangle((x0, 20 + hh * 0.12, x0 + (w + 12) * p, 20 + hh * 0.98), 10,
                                    fill=HL + (200,))
        for img, x, w, w0, w1 in words:
            lay.alpha_composite(img, (int(20 + x), 20))
        paste_center(im, scaled(lay, max(0.01, k)), W / 2, CAP_Y)


# ----------------------------------------------------------------------------
# sounds
# ----------------------------------------------------------------------------
def sfx_slap():
    t = np.arange(int(0.3 * SR)) / SR
    n = np.random.default_rng(1).standard_normal(len(t))
    x = mv.lowpass(n, 2500) * np.exp(-t * 30) + np.sin(2 * np.pi * np.cumsum(90 + 150 * np.exp(-t * 40)) / SR) * \
        np.exp(-t * 25) * 0.8
    return x / (np.abs(x).max() + 1e-9)


def sfx_peel():
    t = np.arange(int(0.28 * SR)) / SR
    n = np.random.default_rng(2).standard_normal(len(t))
    x = mv.highpass(n, 1800) * (t / t[-1]) ** 0.5 * np.exp(-((t - 0.2) / 0.08) ** 2)
    x += mv.highpass(n, 4000) * np.clip(1 - t / 0.28, 0, 1) * 0.3 * (np.sin(2 * np.pi * 70 * t) > 0)
    return x / (np.abs(x).max() + 1e-9)


def sfx_scribble(dur=0.35, seed=4):
    t = np.arange(int(dur * SR)) / SR
    n = np.random.default_rng(seed).standard_normal(len(t))
    am = 0.5 + 0.5 * np.sin(2 * np.pi * (14 + 6 * np.sin(2 * np.pi * 3 * t)) * t)
    x = (mv.lowpass(n, 6000) - mv.lowpass(n, 1500)) * am * np.minimum(1, (dur - t) / 0.05)
    return x / (np.abs(x).max() + 1e-9)


def sfx_correct():
    a = xm.sfx_chime(76)
    b = xm.sfx_chime(83)
    out = np.zeros(int(0.09 * SR) + len(b))
    out[:len(a)] += a
    out[int(0.09 * SR):] += b
    return out / (np.abs(out).max() + 1e-9)


# ----------------------------------------------------------------------------
# shared pieces
# ----------------------------------------------------------------------------
class Puzzle:
    """A word with missing letters on a sticky note; the red letters drop in on the reveal."""

    def __init__(self, word, pattern, note):
        self.word, self.pattern = word, pattern
        self.note = note
        n = len(word)
        self.slot = min(96, 860 / n)
        size = int(self.slot * 1.25)
        self.black = {ch: ink(ch, size, fill=PEN) for ch in set(word)}
        self.red = {ch: ink(ch, size, fill=RED_PEN) for ch in set(word)}
        self.qmark = ink("?", int(size * 0.6), fill=(170, 150, 60))
        self.missing = [i for i, ch in enumerate(pattern) if ch == "_"]
        self.size = size

    def image(self, rv, pulse=0.0):
        im = self.note.copy()
        cx, cy = im.width / 2, im.height / 2 + 8
        n = len(self.word)
        x0 = cx - self.slot * (n - 1) / 2
        d = ImageDraw.Draw(im)
        for i, ch in enumerate(self.word):
            x = x0 + i * self.slot
            if i in self.missing:
                d.line((x - self.slot * 0.36, cy + self.size * 0.42, x + self.slot * 0.36, cy + self.size * 0.42),
                       fill=PEN + (255,), width=9)
                j = self.missing.index(i)
                k = clamp((rv - 0.04 * j) / 0.22) if rv > 0 else 0.0
                if k <= 0:
                    paste_center(im, scaled(self.qmark, 1 + 0.15 * pulse), x, cy - 4)
                else:
                    s = ease_out_back(k, 2.6)
                    paste_center(im, scaled(self.red[ch], max(0.01, s)), x, cy - 60 * (1 - ease_out_cubic(k)))
            else:
                paste_center(im, self.black[ch], x, cy)
        if rv > 0.3:                                          # the teacher's check mark
            k = clamp((rv - 0.3) / 0.18)
            ax, ay = im.width - 112, im.height - 96
            pts = [(ax - 34, ay - 4), (ax - 8, ay + 24), (ax + 42, ay - 40)]
            if k < 0.4:
                e = k / 0.4
                pts = [pts[0], (pts[0][0] + (pts[1][0] - pts[0][0]) * e, pts[0][1] + (pts[1][1] - pts[0][1]) * e)]
            else:
                e = (k - 0.4) / 0.6
                pts = [pts[0], pts[1], (pts[1][0] + (pts[2][0] - pts[1][0]) * e, pts[1][1] + (pts[2][1] - pts[1][1]) * e)]
            d.line(pts, fill=RED_PEN + (255,), width=14, joint="curve")
        return im


def draw_note(im, img, t_in, t, T, rot, out_k=0.0, pulse=0.0):
    """Slap the note onto the page (t_in: time since it started coming in), or peel it off (out_k 0..1)."""
    k = clamp(t_in / 0.3)
    s = (1.25 - 0.25 * ease_out_cubic(k)) * (1 + 0.015 * pulse)
    r = rot + (1 - ease_out_cubic(k)) * -14
    y = NOTE_C[1] - 520 * (1 - ease_out_back(k, 1.2))
    x = NOTE_C[0]
    a = 1.0
    if out_k > 0:
        e = ease_in_cubic(out_k)
        r += 30 * e
        x += 700 * e
        y -= 260 * e
        a = 1 - e
    paste_center(im, scaled(img, s).rotate(r, Image.BICUBIC, expand=True), x, y, a)


class Pencil:
    """The timer: a pencil that gets shorter as the time runs out."""

    def __init__(self):
        self.x0, self.x1 = 150, 930
        self.h = 46

    def draw(self, im, frac, warn=0.0):
        d = ImageDraw.Draw(im, "RGBA")
        y, h = PENCIL_Y, self.h
        d.rounded_rectangle((self.x0 - 8, y - 6, self.x1 + 8, y + 6), 6, fill=(200, 196, 186, 200))
        L = 120 + (self.x1 - self.x0 - 120) * clamp(frac)
        x = self.x0
        d.rounded_rectangle((x, y - h / 2, x + 34, y + h / 2), 10, fill=(240, 140, 160, 255))     # eraser
        d.rectangle((x + 30, y - h / 2, x + 54, y + h / 2), fill=(190, 194, 200, 255))           # ferrule
        for k in range(3):
            d.line((x + 36 + 7 * k, y - h / 2, x + 36 + 7 * k, y + h / 2), fill=(150, 154, 160, 255), width=2)
        bx1 = x + L - 50
        col = (255, 196, 30) if warn < 0.5 else (255, 140, 40)
        d.rectangle((x + 54, y - h / 2, bx1, y + h / 2), fill=col + (255,))                       # body
        d.rectangle((x + 54, y - h / 2, bx1, y - h / 6), fill=tuple(min(255, v + 30) for v in col) + (255,))
        d.line((x + 54, y + h / 6, bx1, y + h / 6), fill=(220, 150, 20, 255), width=3)
        d.polygon([(bx1, y - h / 2), (bx1 + 50, y), (bx1, y + h / 2)], fill=(236, 200, 150, 255))  # wood
        d.polygon([(bx1 + 32, y - h * 0.18), (bx1 + 50, y), (bx1 + 32, y + h * 0.18)], fill=PEN + (255,))
        d.rounded_rectangle((x - 2, y - h / 2 - 2, bx1 + 2, y + h / 2 + 2), 10, outline=PEN + (255,), width=3)


class ListRows:
    """The numbered list down the page; answers are written in blue ink with a red check."""

    def __init__(self):
        self.nums = [ink(f"{i + 1})", 70, fill=PEN) for i in range(len(WORDS))]
        self.words = [ink(w, 70, fill=BLUE_INK) for w, _, _, _ in WORDS]

    def pos(self, i):
        return LIST_X + 128, LIST_Y0 + i * LIST_DY

    def draw(self, im, shown_nums, done, active=None, T=0.0, check_k=None):
        """shown_nums: how much of each number has popped in (list of 0..1). done: rows with answers."""
        for i in range(len(WORDS)):
            k = shown_nums[i] if shown_nums is not None else 1.0
            if k <= 0.01:
                continue
            x, y = LIST_X + 54 + (6 if i == 9 else 0), LIST_Y0 + i * LIST_DY
            if active == i:                                  # a highlighter mark on the row being guessed
                hl = Image.new("RGBA", (130, 74), HL + (int(150 + 60 * beat_pulse(T)),))
                paste_center(im, hl, x + 4, y + 4)
            paste_center(im, scaled(self.nums[i], ease_out_back(k, 2.0)), x, y)
            if i in done:
                wx, wy = self.pos(i)
                im.alpha_composite(self.words[i], (int(wx), int(wy - self.words[i].height / 2)))
                ck = 1.0 if check_k is None or check_k[0] != i else check_k[1]
                if ck > 0:
                    cx = wx + self.words[i].width + 38
                    pts = [(cx - 22, wy), (cx - 4, wy + 20), (cx + 30, wy - 26)]
                    if ck < 1:
                        e = ck
                        pts = pts[:2] if e < 0.4 else [pts[0], pts[1], (pts[1][0] + (pts[2][0] - pts[1][0]) * (e - 0.4)
                                                                        / 0.6, pts[1][1] + (pts[2][1] - pts[1][1])
                                                                        * (e - 0.4) / 0.6)]
                    ImageDraw.Draw(im).line(pts, fill=RED_PEN + (255,), width=10, joint="curve")


def camera(im, s, dx=0.0, dy=0.0):
    w, h = int(W * s), int(H * s)
    big = im.resize((w, h), Image.BILINEAR)
    x0 = int((w - W) / 2 - dx)
    y0 = int((h - H) / 2 - dy)
    return big.crop((x0, y0, x0 + W, y0 + H))


def float_cam(im, T, punch=0.0):
    s = 1.025 + 0.012 * beat_pulse(T) + 0.05 * punch
    return camera(im, s, 9 * math.sin(T * 0.37), 7 * math.sin(T * 0.29))


# ----------------------------------------------------------------------------
# scenes
# ----------------------------------------------------------------------------
class Intro(mv.Scene):
    """Frame one: the #10 puzzle slaps onto the page as the title strip drops in; the narrator asks the
    question (highlighter captions), the numbers 1) to 10) pop down the page, then LET'S GO."""

    def __init__(self, ui, tts):
        super().__init__()
        self.ui = ui
        self.caps = Captions()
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
        self.puz = Puzzle(w, pat, ui["note"])
        self.tag = join(ink("#10", 64, fill=RED_PEN), emoji("💀", 60), ink("ONLY 1% GET IT", 46, fill=RED_PEN), gap=10)
        self.sounds += [(0.0, sfx_slap(), 1.0), (0.0, mq.sfx_boom(), 0.9), (0.0, mv.sfx_whoosh(0.3), 0.7),
                        (0.12, sfx_slap(), 0.6), (self.dur - 0.32, sfx_peel(), 0.8),
                        (self.dur - 0.3, mv.sfx_whoosh(0.4), 0.7)]
        for i in range(10):
            self.sounds.append((0.35 + 0.11 * i, mv.sfx_pop(), 0.5))

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        im = ui["page"].copy()
        shown = [clamp((t - 0.35 - 0.11 * i) / 0.2) for i in range(10)]
        ui["list"].draw(im, shown, [], None, T)
        kb = ease_out_back(clamp(t / 0.25), 1.5)
        paste_center(im, scaled(ui["banner"], (1.1 - 0.1 * kb) if t < 0.25 else 1.0), W / 2, BANNER_Y)
        out_k = clamp((t - (self.dur - 0.32)) / 0.3)
        draw_note(im, self.puz.image(0.0, beat_pulse(T)), t + 0.14, t, T, -3, out_k, beat_pulse(T))
        kt = ease_out_back(clamp((t - 0.25) / 0.25), 2.2) * (1 - out_k)
        if kt > 0.01:
            paste_center(im, scaled(self.tag, kt).rotate(4, Image.BICUBIC, expand=True), W / 2, PENCIL_Y)
        ke = ease_out_back(clamp((t - 2.6) / 0.25), 2.2)
        if ke > 0.01:
            paste_center(im, scaled(ui["brain"], ke * (1 + 0.06 * beat_pulse(T))).rotate(8 * math.sin(T * 3),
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
        word, pat, tier, stick = WORDS[idx]
        self.word, self.tier = word, tier
        self.last = idx == len(WORDS) - 1
        n = 5 if self.last else 3
        guess = GUESS + (2 if self.last else 0)
        self.count_beats = list(range(guess - n, guess))
        self.reveal = guess * B
        self.dur = (guess + POST) * B
        self.puz = Puzzle(word, pat, ui["note"])
        self.rot = -2.5 if idx % 2 else 2.0
        self.caps = Captions()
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
        self.tcol = TIER_COL[tier]
        tg = ink(tier, 40, fill=(255, 255, 255))
        self.tag = rounded_card(tg.width + 40, tg.height + 18, (tg.height + 18) // 2, self.tcol + (255,),
                                outline=PEN + (255,), width=4)
        paste_center(self.tag, tg, self.tag.width / 2, self.tag.height / 2)
        self.think = emoji("😰" if tier in ("INSANE", "GENIUS") else "🤔", 150)
        self.sticker = emoji(stick, 150)
        self.big3 = {k: ink(str(k), 76, fill=RED_PEN if k == 1 else PEN) for k in range(1, n + 1)}
        self.fly_img = ui["list"].words[idx]
        self.banner = None
        if self.last:
            self.banner = fit(join(ink("#10: ONLY 1% GET THIS", 78, fill=RED_PEN, stroke=6), emoji("💀", 80), gap=10),
                              1010)
        self.cta = None
        if idx == 3:
            self.cta = sticky(330, 190, (255, 170, 200))
            body = ink("GOT 3/3?", 48, fill=PEN)
            body2 = join(ink("HIT LIKE", 48, fill=RED_PEN), emoji("👍", 52), gap=8)
            paste_center(self.cta, body, self.cta.width / 2, self.cta.height / 2 - 30)
            paste_center(self.cta, body2, self.cta.width / 2, self.cta.height / 2 + 32)
        rr = random.Random(idx * 31)
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1100, -400), rr.randint(12, 24),
                      rr.choice([RED_PEN, BLUE_INK, NOTE, (255, 160, 200), GREEN]), rr.uniform(0, 3)) for _ in range(40)]
        # sounds
        self.sounds += [(0.0, sfx_slap(), 1.0), (0.0, mv.sfx_whoosh(0.25), 0.6), (0.02, mq.sfx_boom(), 0.5)]
        for j, b in enumerate(self.count_beats):
            self.sounds.append((b * B, mq.sfx_tock(high=j == n - 1), 0.9))
            if self.last:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        for b in range(1, self.count_beats[0]):
            self.sounds.append((b * B, mv.sfx_click(), 0.35))
        self.sounds.append((self.reveal - 0.8 * B, mv.sfx_riser(0.8 * B), 0.5))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, sfx_correct(), 0.8), (rv0 + 0.02, mv.sfx_ding(), 0.6),
                        (rv0 + 0.3, sfx_scribble(0.2, idx), 0.7), (rv0 + FLY_AT, mv.sfx_whoosh(0.35), 0.7),
                        (rv0 + FLY_AT + 0.38, sfx_scribble(0.3, idx + 9), 0.9), (rv0 + FLY_AT + 0.4, mv.sfx_pop(), 0.6),
                        (self.dur - 0.3, sfx_peel(), 0.8)]
        if self.last:
            self.sounds += [(0.0, mq.sfx_glitch(), 0.7), (0.05, mq.sfx_levelup(), 0.5)]
        if self.cta is not None:
            self.sounds += [(0.35, mv.sfx_pop(), 0.8), (0.37, mq.sfx_pling(), 0.4)]

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        rv = t - self.reveal
        im = ui["page"].copy()
        if self.last and rv <= 0:
            im.alpha_composite(ui["red"][int(10 * (0.4 + 0.6 * beat_pulse(T)))])
        done = list(range(self.idx))
        landed = rv > FLY_AT + 0.4
        if landed:
            done.append(self.idx)
        ck = (self.idx, clamp((rv - FLY_AT - 0.42) / 0.2)) if landed else None
        ui["list"].draw(im, None, done, None if landed else self.idx, T, ck)
        paste_center(im, ui["banner"], W / 2, BANNER_Y)
        pulse = beat_pulse(T)
        for b in self.count_beats:
            tb = t - b * B
            if 0 <= tb < 0.2:
                pulse = max(pulse, 1.6 * (1 - tb / 0.2))
        out_k = clamp((t - (self.dur - 0.3)) / 0.3)
        draw_note(im, self.puz.image(rv, beat_pulse(T)), t, t, T, self.rot, out_k, pulse)
        # pencil timer and 3-2-1
        if rv <= 0:
            frac = 1 - clamp((t - 0.25) / (self.reveal - 0.25))
            ui["pencil"].draw(im, frac, 1.0 if frac < 0.35 else 0.0)
            for j, b in enumerate(self.count_beats):
                tb = t - b * B
                if 0 <= tb < B:
                    num = self.big3[len(self.count_beats) - j]
                    s = 1.6 - 0.6 * ease_out_cubic(clamp(tb / 0.12))
                    paste_center(im, scaled(num, s), 990, PENCIL_Y, 1 - clamp((tb - 0.3) / 0.15))
        # tag and reaction on the right
        paste_center(im, self.tag.rotate(6, Image.BICUBIC, expand=True), SIDE_C[0], SIDE_C[1] - 150)
        face = self.think if rv <= 0 else self.sticker
        ks = ease_out_back(clamp((rv - 0.25) / 0.25), 2.2) if rv > 0 else ease_out_back(clamp(t / 0.3), 2.0)
        paste_center(im, scaled(face, max(0.01, ks) * (1 + 0.06 * beat_pulse(T))).rotate(
            8 * math.sin(T * 3), Image.BICUBIC, expand=True), *SIDE_C)
        if self.cta is not None and 0.35 < t < self.reveal:
            kc = ease_out_back(clamp((t - 0.35) / 0.3), 2.0) * (1 - clamp((t - self.reveal + 0.3) / 0.3))
            paste_center(im, scaled(self.cta, kc).rotate(7, Image.BICUBIC, expand=True), 790, 1420)
        if self.banner is not None and t < 1.1:
            kb = ease_out_back(clamp(t / 0.2), 2.0) * (1 - clamp((t - 0.85) / 0.25))
            paste_center(im, scaled(self.banner, kb).rotate(-3, Image.BICUBIC, expand=True), W / 2, PENCIL_Y + 2)
        # the word flies into its row
        if FLY_AT < rv < FLY_AT + 0.42:
            k = ease_in_out(clamp((rv - FLY_AT) / 0.4))
            wx, wy = ui["list"].pos(self.idx)
            tx, ty = wx + self.fly_img.width / 2, wy
            x = NOTE_C[0] + (tx - NOTE_C[0]) * k
            y = NOTE_C[1] + (ty - NOTE_C[1]) * k - 160 * math.sin(math.pi * k)
            paste_center(im, scaled(self.fly_img, 1.5 - 0.5 * k).rotate(10 * (1 - k), Image.BICUBIC, expand=True), x, y)
        if rv > 0:                                            # paper confetti
            kc_ = rv
            d = ImageDraw.Draw(im)
            if kc_ < 1.4:
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = NOTE_C[0] + vx * kc_, NOTE_C[1] + vy * kc_ + 2200 * kc_ * kc_
                    if py < H:
                        w2 = sz * abs(math.cos(spin + kc_ * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,))
        self.caps.draw(im, t)
        punch = (1 - clamp(t / 0.2)) * 0.6 + (1 - clamp(rv / 0.25) if rv > 0 else 0.0)
        im = float_cam(im, T, punch)
        if rv > 0 and rv < 0.3:
            im = shake(im, 22 * (1 - rv / 0.3), t)
        elif rv <= 0:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.12:
                    im = shake(im, (12 if self.last else 7) * (1 - tb / 0.12), t)
        if t < 0.12:
            im = shake(im, 14 * (1 - t / 0.12), t + 1)
        return im


class Ending(mv.Scene):
    """The full list, a report card (A+ to F) and COMMENT BELOW; then it fades into the first frame."""

    def __init__(self, ui, intro, tts):
        super().__init__()
        self.ui, self.intro = ui, intro
        self.caps = Captions()
        clip = tts.say(END[0], speed=1.15) if tts else None
        ln = len(clip) / SR if clip is not None else 2.0
        if clip is not None:
            self.voices.append((0.1, clip))
        self.caps.add(0.1, ln, END[1])
        self.dur = math.ceil((0.1 + ln + 0.5) / B) * B
        card = sticky(960, 250, (255, 255, 255))             # a report card stuck on the page
        cd = ImageDraw.Draw(card)
        cx0, cy0 = 40, 40
        cd.rectangle((cx0, cy0, cx0 + 960, cy0 + 62), fill=RED_PEN + (255,))
        paste_center(card, ink("REPORT CARD: HOW MANY DID YOU GET?", 40, fill=(255, 255, 255)), cx0 + 480, cy0 + 31)
        rows = [("10", "A+", "🧠"), ("8-9", "A", "🤓"), ("5-7", "B", "📚"), ("0-4", "F", "😭")]
        for i, (sc, g, e) in enumerate(rows):
            x = cx0 + 60 + (i % 2) * 470
            y = cy0 + 112 + (i // 2) * 84
            cd.line((x - 20, y + 40, x + 420, y + 40), fill=RULE + (255,), width=3)
            card.alpha_composite(ink(sc + " =", 50, fill=PEN), (int(x), int(y - 26)))
            card.alpha_composite(ink(g, 58, fill=RED_PEN), (int(x + 170), int(y - 30)))
            card.alpha_composite(emoji(e, 56), (int(x + 270), int(y - 28)))
        self.card = card
        self.stamp = ink("A+", 120, fill=RED_PEN)
        ring = Image.new("RGBA", (220, 220))
        ImageDraw.Draw(ring).ellipse((8, 8, 212, 212), outline=RED_PEN + (255,), width=12)
        paste_center(ring, self.stamp, 110, 104)
        self.stamp = ring.rotate(-14, Image.BICUBIC, expand=True)
        self.comment = sticky(560, 150, (255, 170, 200))
        paste_center(self.comment, join(ink("COMMENT YOUR SCORE", 44, fill=PEN), emoji("👇", 48), gap=8),
                     self.comment.width / 2, self.comment.height / 2 + 6)
        self.sounds += [(0.0, sfx_slap(), 0.9), (0.0, mv.sfx_whoosh(0.5), 0.7), (0.4, mq.sfx_levelup(), 0.8),
                        (0.9, mq.sfx_boom(), 0.8), (0.9, sfx_slap(), 0.8)]

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        im = ui["page"].copy()
        ui["list"].draw(im, None, list(range(len(WORDS))), None, T)
        paste_center(im, ui["banner"], W / 2, BANNER_Y)
        draw_note(im, self.card, t, t, T, -2)
        ks = clamp((t - 0.9) / 0.12)
        if ks > 0:
            paste_center(im, scaled(self.stamp, (1.8 - 0.8 * ease_out_cubic(ks)) * 0.75), 930, 690, min(1.0, ks * 2))
        kc = ease_out_back(clamp((t - 0.5) / 0.3), 2.0)
        if kc > 0.01:
            paste_center(im, scaled(self.comment, kc).rotate(3, Image.BICUBIC, expand=True), W / 2 + 150, 1790)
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


def red_tints():
    out = []
    for i in range(11):
        a = np.zeros((H, W, 4), np.uint8)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
        a[..., 0] = 220
        a[..., 3] = (np.clip((r - 0.55) / 0.6, 0, 1) * 120 * i / 10).astype(np.uint8)
        out.append(Image.fromarray(a, "RGBA"))
    return out


def build(voice="am_adam", voice_pack=None):
    if voice_pack:
        tts = cq.Voices(voice_pack.split(","))
    else:
        tts = mv.TTS(voice, "en-us") if voice != "none" else None
    ui = {"page": notebook_page(), "banner": banner(), "note": sticky(), "pencil": Pencil(), "list": ListRows(),
          "brain": emoji("🧠", 150), "red": red_tints()}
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
    im = ui["page"].copy()
    lr = ui["list"]
    lr.draw(im, None, [0, 1, 2], None, 0.0)
    for i in range(3, 10):
        x, y = lr.pos(i)
        im.alpha_composite(ink("?", 70, fill=(150, 150, 170)), (int(x), int(y - 40)))
    paste_center(im, ui["banner"], W / 2, BANNER_Y)
    w, pat, _, _ = WORDS[-1]
    puz = Puzzle(w, pat, ui["note"])
    paste_center(im, scaled(puz.image(0.0), 1.04).rotate(-3, Image.BICUBIC, expand=True), NOTE_C[0], NOTE_C[1] + 10)
    tag = join(ink("#10", 86, fill=RED_PEN, stroke=6), emoji("💀", 80),
               ink("ONLY 1% GET IT", 62, fill=RED_PEN, stroke=6), gap=10)
    paste_center(im, fit(tag, 1000).rotate(3, Image.BICUBIC, expand=True), W / 2, 330)
    paste_center(im, emoji("🧠", 210).rotate(-10, Image.BICUBIC, expand=True), 880, 1180)
    big = ink("10/10?", 120, fill=RED_PEN, stroke=8)
    paste_center(im, big.rotate(8, Image.BICUBIC, expand=True), 840, 1500)
    ui["pencil"].draw(im, 0.35, 1.0)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_missing_letters_quiz.mp4"))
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
        make_cover(scenes, ui, os.path.join(HERE, "missing_letters_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"letters_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_missing_letters")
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
