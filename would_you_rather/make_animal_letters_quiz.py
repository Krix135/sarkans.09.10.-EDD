#!/usr/bin/env python3
""""GUESS THE ANIMAL BY ITS MISSING LETTERS" Short (1080x1920), jungle design, no intro and no ending.

Part of the missing-letters series. A dark jungle: big leaves framing the screen, light beams through the
canopy, fireflies drifting. The title is a wooden sign hanging on ropes. Each round the animal's name
drops in on wooden tiles, with the missing letters carved out as holes; the timer is a trail of paw
prints walking across the screen; on the first beat of the 3-2-1 the animal's silhouette peeks out of a
bush as a hint. On the drop the missing tiles thump into place, leaves and the animal's emoji burst out,
the silhouette pops into colour, and the name flies into the explorer's journal ("ANIMALS SPOTTED") with
a tick. Frame one is already round 1; it ends on #9 (no score screen). Big outlined captions glow in
colour as they're spoken. Easy to genius; #9 is the "only 1%" one (red alert, 5-4-3-2-1). A like note in
round 4. About 44 seconds.

    python3 make_animal_letters_quiz.py
    python3 make_animal_letters_quiz.py --stills 0,5,9
    python3 make_animal_letters_quiz.py --cover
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
import make_food_letters_quiz as fl  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_letters_quiz as ml  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import join  # noqa: E402
from make_map_quiz_crazy import beat_pulse, sfx_heartbeat, shake  # noqa: E402
from make_missing_letters_quiz import ink, fit, sticky, float_cam, red_tints, sfx_scribble  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
PEN = (52, 32, 16)
CREAM = (255, 240, 204)
LEAF = (60, 150, 70)
INKGREEN = (26, 92, 44)
RED = (214, 44, 52)
BANNER_Y = 178
CAP_Y = 342
WORD_C = (540, 588)
TRAIL_Y = 800
LIST_X, LIST_Y0, LIST_DY = 64, 962, 83
PAD_BOX = (24, 848, 736, 1728)
SIDE_X = 892
GUESS = 7
POST = 3
FLY_AT = 0.6
fl.CAP_Y = CAP_Y

WORDS = [  # word, shown pattern, tier, emoji, how the narrator says it
    ("ELEPHANT", "EL_PH_NT", "EASY", "🐘", "Elephant!"),
    ("GIRAFFE", "G_R_FF_", "EASY", "🦒", "Giraffe!"),
    ("PENGUIN", "P_NG__N", "EASY", "🐧", "Penguin!"),
    ("KANGAROO", "K_NG_R__", "MEDIUM", "🦘", "Kangaroo!"),
    ("CROCODILE", "CR_C_D_L_", "MEDIUM", "🐊", "Crocodile!"),
    ("FLAMINGO", "FL_M_NG_", "HARD", "🦩", "Flamingo!"),
    ("PEACOCK", "P__C_CK", "HARD", "🦚", "Peacock!"),
    ("RHINOCEROS", "RH_N_C_R_S", "INSANE", "🦏", "Rhinoceros!"),
    ("HIPPOPOTAMUS", "H_PP_P_T_M_S", "GENIUS", "🦛", "Hippopotamus!"),
]
N = len(WORDS)
NW = ml.NUM_WORDS[N - 1]
TIER_COL = ml.TIER_COL
FIRST_PROMPT = ("Guess the animal from the missing letters! Number one!", ["GUESS THE ANIMAL", "NUMBER 1"])


# ----------------------------------------------------------------------------
# the jungle
# ----------------------------------------------------------------------------
def leaf_sprite(length, width, col, seed=0):
    """A big jungle leaf with a midrib and veins."""
    s = 2
    L, Wd = length * s, width * s
    im = Image.new("RGBA", (int(Wd) + 20, int(L) + 20))
    d = ImageDraw.Draw(im)
    cx = im.width / 2
    right, left = [], []
    for i in range(41):
        t = i / 40
        y = 10 + t * L
        half = Wd / 2 * (math.sin(math.pi * min(1.0, t * 1.05)) ** 0.75)
        right.append((cx + half, y))
        left.append((cx - half, y))
    pts = right + left[::-1]
    d.polygon(pts, fill=col + (255,))
    dark = tuple(int(v * 0.7) for v in col)
    light = tuple(min(255, int(v * 1.35)) for v in col)
    d.polygon(left[::-1] + [(cx, 10 + L)] + [(cx, 10)], fill=dark + (255,))      # one half in shade
    d.line([(cx, 10), (cx, 10 + L)], fill=light + (255,), width=int(4 * s))
    r = random.Random(seed)
    for k in range(1, 9):                                    # veins
        t = k / 9
        y0 = 10 + t * L
        half = Wd / 2 * (math.sin(math.pi * t) ** 0.75)
        for side in (-1, 1):
            d.line([(cx, y0), (cx + side * half * 0.85, y0 - L * 0.06 + r.uniform(-4, 4))],
                   fill=light + (150,), width=int(2 * s))
    return im.resize((im.width // s, im.height // s), Image.LANCZOS)


class Jungle:
    """The background: dark jungle, light beams, leaves framing the edges, fireflies drifting."""

    def __init__(self):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        top, bot = np.array([22, 74, 44.]), np.array([8, 34, 22.])
        k = (yy / H)[..., None]
        col = top * (1 - k) + bot * k
        glow = np.exp(-(((xx - 560) / 520) ** 2 + ((yy - 760) / 620) ** 2))[..., None]
        col += glow * np.array([30, 60, 26.])
        im = Image.fromarray(col.clip(0, 255).astype(np.uint8)).convert("RGBA")
        beams = Image.new("RGBA", (W, H))                    # light through the canopy
        bd = ImageDraw.Draw(beams)
        for x0, w0 in ((700, 90), (860, 60), (520, 70), (980, 110)):
            bd.polygon([(x0, -20), (x0 + w0, -20), (x0 - 560 + w0 * 2, H), (x0 - 700, H)], fill=(240, 255, 200, 22))
        im.alpha_composite(beams.filter(ImageFilter.GaussianBlur(30)))
        r = random.Random(5)
        greens = [(34, 110, 52), (46, 134, 60), (60, 150, 70), (28, 92, 46), (76, 164, 78)]
        back = Image.new("RGBA", (W, H))                     # a far layer of leaves, darker and blurred
        for _ in range(30):
            sp = leaf_sprite(r.uniform(260, 420), r.uniform(110, 170), tuple(int(v * 0.55) for v in r.choice(greens)),
                             r.randrange(99)).rotate(r.uniform(0, 360), Image.BICUBIC, expand=True)
            side = r.choice(("l", "r", "t", "b"))
            x = r.uniform(-80, 120) if side == "l" else r.uniform(960, 1160) if side == "r" else r.uniform(0, W)
            y = r.uniform(-80, 140) if side == "t" else r.uniform(1780, 2000) if side == "b" else r.uniform(0, H)
            paste_center(back, sp, x, y)
        im.alpha_composite(back.filter(ImageFilter.GaussianBlur(3)))
        front = Image.new("RGBA", (W, H))                    # near leaves along the edges
        spots = [(-30, 380, 70), (-50, 700, 100), (-40, 1150, 60), (-30, 1560, 110), (20, 1880, 35),
                 (1110, 420, -70), (1120, 760, -110), (1110, 1500, -60), (1060, 1890, -30), (180, -40, 160),
                 (900, -50, 200), (540, 1990, 0)]
        for x, y, rot in spots:
            sp = leaf_sprite(r.uniform(300, 420), r.uniform(130, 170), r.choice(greens), r.randrange(99))
            sp = sp.rotate(rot + r.uniform(-15, 15) + 90, Image.BICUBIC, expand=True)
            shd = Image.new("RGBA", sp.size, (0, 0, 0, 0))
            shd.putalpha(sp.getchannel("A").point(lambda v: v * 110 // 255))
            paste_center(front, shd.filter(ImageFilter.GaussianBlur(10)), x + 12, y + 16)
            paste_center(front, sp, x, y)
        im.alpha_composite(front)
        v = np.zeros((H, W, 4), np.uint8)
        rr = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
        v[..., 3] = (np.clip((rr - 0.65) / 0.6, 0, 1) * 150).astype(np.uint8)
        im.alpha_composite(Image.fromarray(v, "RGBA"))
        self.base = im
        g = Image.new("RGBA", (40, 40))
        ImageDraw.Draw(g).ellipse((10, 10, 30, 30), fill=(220, 255, 140, 255))
        self.fly = g.filter(ImageFilter.GaussianBlur(5))
        ImageDraw.Draw(self.fly).ellipse((17, 17, 23, 23), fill=(255, 255, 220, 255))
        self.flies = [(r.uniform(0, W), r.uniform(0, H), r.uniform(0.2, 0.6), r.uniform(0, 6), r.uniform(20, 50))
                      for _ in range(28)]

    def render(self, T, red=0.0):
        im = self.base.copy()
        for x0, y0, sp, ph, amp in self.flies:
            x = x0 + amp * math.sin(T * sp + ph)
            y = (y0 - 18 * T) % (H + 40) - 20
            a = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(T * (2 + sp * 3) + ph))
            paste_center(im, self.fly, x, y, a)
        if red > 0.01:
            im.alpha_composite(Image.new("RGBA", (W, H), (150, 20, 10, int(90 * red))))
        return im


def wood(w, h, seed=0, base=(176, 122, 70)):
    """A piece of wood with grain."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ph = rng.uniform(0, 6)
    grain = np.sin(yy * 0.55 + 3 * np.sin(xx * 0.018 + ph) + 1.5 * np.sin(xx * 0.05)) * 0.5 + 0.5
    col = np.array(base, np.float32)[None, None, :] * (0.86 + 0.16 * grain[..., None])
    col *= (1 + 0.05 * rng.normal(0, 1, (h, 1, 1)))
    a = np.zeros((h, w, 4), np.uint8)
    a[..., :3] = col.clip(0, 255).astype(np.uint8)
    a[..., 3] = 255
    return Image.fromarray(a, "RGBA")


def title_sign():
    l1 = ink(f"GUESS THE {N} ANIMALS", 72, fill=CREAM, stroke=6, stroke_fill=PEN)
    l2 = join(ink("BY THEIR MISSING LETTERS", 50, fill=(255, 214, 90), stroke=5, stroke_fill=PEN), emoji("🐾", 52),
              gap=10)
    w = max(l1.width, l2.width) + 90
    h = l1.height + l2.height + 44
    out = Image.new("RGBA", (w + 60, h + 120))
    d = ImageDraw.Draw(out)
    for x in (70, w - 10):                                   # ropes up to the canopy
        d.line((x, 0, x, 70), fill=(196, 164, 110, 255), width=7)
        d.line((x - 3, 0, x - 3, 70), fill=(150, 120, 76, 255), width=2)
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((36, 82, 36 + w, 82 + h), 16, fill=(0, 0, 0, 130))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    board = Image.new("RGBA", (w, h))
    ph = h // 2
    board.alpha_composite(wood(w, ph, 1), (0, 0))
    board.alpha_composite(wood(w, h - ph, 2, (164, 112, 64)), (0, ph))
    bd = ImageDraw.Draw(board)
    bd.line((0, ph, w, ph), fill=(96, 60, 30, 255), width=4)
    for x in (22, w - 22):                                    # nails
        for y in (ph // 2, ph + (h - ph) // 2):
            bd.ellipse((x - 7, y - 7, x + 7, y + 7), fill=(90, 90, 96, 255))
            bd.ellipse((x - 3, y - 5, x + 1, y - 1), fill=(190, 190, 196, 255))
    m = Image.new("L", (w, h))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), 16, fill=255)
    board.putalpha(m)
    ImageDraw.Draw(board).rounded_rectangle((0, 0, w - 1, h - 1), 16, outline=(90, 56, 28, 255), width=5)
    paste_center(board, l1, w / 2, 18 + l1.height / 2)
    paste_center(board, l2, w / 2, 24 + l1.height + l2.height / 2)
    out.alpha_composite(board, (30, 72))
    return out


# ----------------------------------------------------------------------------
# wooden letter tiles
# ----------------------------------------------------------------------------
def letter_tile(ch, slot, seed):
    w, h = int(slot * 0.88), int(slot * 1.1)
    t = wood(w, h, seed)
    d = ImageDraw.Draw(t)
    d.rectangle((0, 0, w, 5), fill=(220, 172, 112, 255))                          # bevel light
    d.rectangle((0, h - 7, w, h), fill=(112, 70, 36, 255))
    m = Image.new("L", (w * 3, h * 3))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 3 - 1, h * 3 - 1), 30, fill=255)
    t.putalpha(m.resize((w, h), Image.LANCZOS))
    ImageDraw.Draw(t).rounded_rectangle((1, 1, w - 2, h - 2), 10, outline=(96, 58, 28, 255), width=3)
    size = int(slot * 0.82)
    emb = ink(ch, size, fill=(240, 200, 140))
    paste_center(t, emb, w / 2 + 1, h / 2 + 2)                                    # carved: light edge below
    paste_center(t, ink(ch, size, fill=PEN), w / 2, h / 2)
    out = Image.new("RGBA", (w + 24, h + 28))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    a = Image.new("L", out.size)
    a.paste(t.getchannel("A"), (14, 18))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(6)).point(lambda v: v * 140 // 255))
    out.alpha_composite(sh)
    out.alpha_composite(t, (8, 6))
    return out


def hole_tile(slot):
    w, h = int(slot * 0.88), int(slot * 1.1)
    im = Image.new("RGBA", (w + 24, h + 28))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 6, 8 + w, 6 + h), 12, fill=(20, 36, 22, 230), outline=(120, 84, 44, 255), width=4)
    d.rounded_rectangle((14, 12, 2 + w, h), 10, outline=(0, 0, 0, 120), width=5)
    paste_center(im, ink("?", int(slot * 0.6), fill=(140, 230, 110)), im.width / 2, im.height / 2)
    return im


class Word:
    def __init__(self, word, pattern, idx):
        n = len(word)
        self.slot = min(108, 900 / n)
        r = random.Random(idx * 11 + 5)
        self.items = []
        j = 0
        for i, ch in enumerate(word):
            miss = pattern[i] == "_"
            spr = letter_tile(ch, self.slot, idx * 40 + i).rotate(r.uniform(-5, 5), Image.BICUBIC, expand=True)
            self.items.append((spr, miss, j if miss else -1, r.uniform(-1, 1)))
            if miss:
                j += 1
        self.hole = hole_tile(self.slot)
        self.x0 = WORD_C[0] - self.slot * (n - 1) / 2

    def draw(self, im, t_in, rv, t_out=0.0, pulse=0.0, scale=1.0):
        for i, (spr, miss, j, wob) in enumerate(self.items):
            x = WORD_C[0] + (self.x0 + i * self.slot - WORD_C[0]) * scale
            y = WORD_C[1]
            k = clamp((t_in - 0.04 * i) / 0.24)
            if k <= 0:
                continue
            fall, frot = 0.0, 0.0
            if t_out > 0:
                kk = max(0.0, t_out - 0.02 * i)
                fall = 2600 * kk * kk + 100 * kk
                frot = 200 * wob * kk
            if miss and (rv <= 0 or rv - 0.07 * j <= 0):
                if t_out <= 0:
                    paste_center(im, scaled(self.hole, scale * (1 + 0.05 * pulse) * min(1.0, ease_out_back(k, 2.0))), x, y)
                continue
            if miss:                                         # drops into its hole with a thump
                kr = clamp((rv - 0.07 * j) / 0.22)
                s = (1.45 - 0.45 * ease_out_back(kr, 2.0)) * scale
                y = y - 480 * (1 - ease_out_cubic(kr))
                rot = 30 * wob * (1 - kr) + frot
            else:                                            # drops in from above, bouncing
                s = scale
                y = y - 420 * (1 - ease_out_back(k, 1.6))
                rot = frot + 12 * wob * (1 - k)
            img = scaled(spr, max(0.01, s))
            if abs(rot) > 0.5:
                img = img.rotate(rot, Image.BICUBIC, expand=True)
            paste_center(im, img, x, y + fall)


# ----------------------------------------------------------------------------
# the paw-print timer, the bush with the silhouette, the journal
# ----------------------------------------------------------------------------
def paw(col, size=44):
    s = 3
    im = Image.new("RGBA", (size * s, size * s))
    d = ImageDraw.Draw(im)
    c = col + (255,)
    d.ellipse((size * s * 0.22, size * s * 0.42, size * s * 0.78, size * s * 0.92), fill=c)
    for x, y in ((0.12, 0.3), (0.34, 0.1), (0.62, 0.1), (0.84, 0.3)):
        r = size * s * 0.12
        d.ellipse((x * size * s - r, y * size * s - r * 1.2, x * size * s + r, y * size * s + r * 1.2), fill=c)
    return im.resize((size, size), Image.LANCZOS).rotate(-90, Image.BICUBIC, expand=True)


class Trail:
    """The timer: paw prints walking across the screen."""

    def __init__(self):
        self.n = 11
        self.x0, self.x1 = 110, 900
        self.paws = {False: paw((255, 236, 190)), True: paw((255, 120, 90))}
        path = Image.new("RGBA", (W, 80))
        pd = ImageDraw.Draw(path)
        for x in range(self.x0 - 30, self.x1 + 40, 26):
            pd.line((x, 40, x + 13, 40), fill=(200, 170, 110, 150), width=6)
        self.path = path
        self.goal = emoji("🌿", 70)

    def draw(self, im, frac_done, warn=False):
        im.alpha_composite(self.path, (0, TRAIL_Y - 40))
        paste_center(im, self.goal, self.x1 + 50, TRAIL_Y - 4)
        shown = frac_done * self.n
        for i in range(self.n):
            if i >= shown:
                break
            k = clamp(shown - i)
            x = self.x0 + (self.x1 - self.x0) * i / (self.n - 1)
            y = TRAIL_Y + (14 if i % 2 else -14)
            p = self.paws[warn]
            paste_center(im, scaled(p, 0.5 + 0.5 * ease_out_back(k, 2.4)), x, y, min(1.0, k * 2))


def silhouette(e, size):
    img = emoji(e, size)
    out = Image.new("RGBA", img.size, (8, 22, 12, 0))
    out.putalpha(img.getchannel("A"))
    rim = Image.new("RGBA", (img.width + 40, img.height + 40), (160, 255, 140, 0))
    a = Image.new("L", rim.size)
    a.paste(img.getchannel("A"), (20, 20))
    rim.putalpha(a.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(8)).point(lambda v: v * 120 // 255))
    rim.alpha_composite(out, (20, 20))
    paste_center(rim, ink("?", int(size * 0.42), fill=(255, 255, 255), stroke=5, stroke_fill=(8, 22, 12)),
                 rim.width / 2, rim.height / 2)
    return rim


class Journal:
    def __init__(self):
        self.page = self.make_page()
        self.nums = [ink(f"{i + 1})", 56, fill=PEN) for i in range(N)]
        self.rows = []
        for w, _, _, e, _ in WORDS:
            t = ink(w, 54 if len(w) < 10 else 46, fill=INKGREEN)
            self.rows.append(join(t, emoji(e, 50), gap=10))

    @staticmethod
    def make_page():
        x0, y0, x1, y1 = PAD_BOX
        w, h = x1 - x0, y1 - y0
        rng = np.random.default_rng(3)
        a = np.zeros((h, w, 4), np.float32)
        a[..., :3] = (238, 224, 186)
        a[..., :3] *= (1 + 0.04 * rng.normal(0, 1, (h, w, 1)))
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        a[..., :3] *= (1 - 0.12 * np.clip(np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)) - 0.6, 0, 1))[..., None]
        a[..., 3] = 255
        page = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")
        d = ImageDraw.Draw(page)
        d.rectangle((0, 0, w, 74), fill=(84, 112, 56, 255))
        paste_center(page, join(emoji("🔭", 44), ink("ANIMALS SPOTTED", 44, fill=CREAM), gap=12), w / 2, 40)
        for i in range(N):
            y = LIST_Y0 - y0 + i * LIST_DY + 36
            d.line((0, y, w, y), fill=(190, 168, 120, 255), width=3)
        d.line((100, 74, 100, h), fill=(196, 120, 90, 255), width=3)
        out = Image.new("RGBA", (w + 50, h + 50))
        sh = Image.new("RGBA", out.size)
        ImageDraw.Draw(sh).rectangle((30, 38, 26 + w, 34 + h), fill=(0, 0, 0, 130))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
        out.alpha_composite(page.rotate(0), (25, 25))
        return out

    def pos(self, i):
        return LIST_X + 70, LIST_Y0 + i * LIST_DY

    def draw(self, im, done, active=None, T=0.0, check=None):
        x0, y0, _, _ = PAD_BOX
        im.alpha_composite(self.page, (x0 - 25, y0 - 25))
        for i in range(N):
            x, y = LIST_X + 6, LIST_Y0 + i * LIST_DY
            if active == i:
                hl = Image.new("RGBA", (104, 64), (255, 214, 90, int(140 + 70 * beat_pulse(T))))
                paste_center(im, hl, x + 2, y + 2)
            paste_center(im, self.nums[i], x, y)
            if i in done:
                wx, wy = self.pos(i)
                row = self.rows[i]
                im.alpha_composite(row, (int(wx), int(wy - row.height / 2)))
                ck = 1.0 if check is None or check[0] != i else check[1]
                if ck > 0:
                    cx = wx + row.width + 30
                    pts = [(cx - 20, wy), (cx - 4, wy + 18), (cx + 26, wy - 22)]
                    if ck < 1:
                        pts = pts[:2] if ck < 0.4 else [pts[0], pts[1], (pts[1][0] + (pts[2][0] - pts[1][0]) *
                                                                          (ck - 0.4) / 0.6, pts[1][1] +
                                                                          (pts[2][1] - pts[1][1]) * (ck - 0.4) / 0.6)]
                    ImageDraw.Draw(im).line(pts, fill=(40, 150, 60, 255), width=9, joint="curve")


# ----------------------------------------------------------------------------
# sounds
# ----------------------------------------------------------------------------
def sfx_knock(seed=0):
    """A wooden tile landing."""
    t = np.arange(int(0.2 * SR)) / SR
    rng = np.random.default_rng(seed)
    f = rng.uniform(260, 380)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 38) + 0.5 * np.sin(2 * np.pi * f * 2.3 * t) * np.exp(-t * 60)
    n = rng.standard_normal(len(t))
    x += (mv.lowpass(n, 3000) - mv.lowpass(n, 400)) * np.exp(-t * 120) * 0.8
    return x / (np.abs(x).max() + 1e-9)


def sfx_step(seed=0):
    t = np.arange(int(0.12 * SR)) / SR
    n = np.random.default_rng(seed).standard_normal(len(t))
    x = mv.lowpass(n, 700) * np.exp(-t * 45) + np.sin(2 * np.pi * 75 * t) * np.exp(-t * 40) * 0.6
    return x / (np.abs(x).max() + 1e-9)


def sfx_rustle():
    t = np.arange(int(0.45 * SR)) / SR
    n = np.random.default_rng(8).standard_normal(len(t))
    am = 0.5 + 0.5 * np.sin(2 * np.pi * 17 * t + 2 * np.sin(2 * np.pi * 3 * t))
    x = (mv.lowpass(n, 6000) - mv.lowpass(n, 1200)) * am * np.sin(np.pi * t / 0.45)
    return x / (np.abs(x).max() + 1e-9)


def sfx_bird(seed=0):
    """A couple of quick jungle-bird chirps."""
    out = np.zeros(int(0.5 * SR))
    rng = np.random.default_rng(seed)
    for at in (0.0, 0.14, 0.26):
        dur = rng.uniform(0.06, 0.1)
        t = np.arange(int(dur * SR)) / SR
        f0, f1 = rng.uniform(2600, 3400), rng.uniform(3800, 5200)
        f = f0 + (f1 - f0) * (t / dur)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR + 2 * np.sin(2 * np.pi * 40 * t)) * np.sin(np.pi * t / dur)
        i = int(at * SR)
        out[i:i + len(x)] += x
    return out / (np.abs(out).max() + 1e-9)


# ----------------------------------------------------------------------------
# rounds
# ----------------------------------------------------------------------------
class Round(mv.Scene):
    def __init__(self, idx, ui, tts):
        super().__init__()
        self.idx, self.ui = idx, ui
        word, pat, tier, em, say = WORDS[idx]
        self.word_s, self.tier = word, tier
        self.first = idx == 0
        self.last = idx == N - 1
        n = 5 if self.last else 3
        self.caps = fl.ColorCaptions()
        if self.first:
            prompt, phrases = FIRST_PROMPT
        else:
            prompt = f"Number {ml.NUM_WORDS[idx]}!" + (" Only one percent get this!" if self.last else "")
            phrases = [f"NUMBER {idx + 1}"] + (["ONLY 1% GET THIS!"] if self.last else [])
        v_q = tts.say(prompt, speed=1.2) if tts else None
        lq = len(v_q) / SR if v_q is not None else 0.8
        guess = GUESS + (2 if self.last else 0)
        guess = max(guess, math.ceil((0.05 + lq + 0.25) / B))   # the question ends before the answer
        self.count_beats = list(range(guess - n, guess))
        self.reveal = guess * B
        self.c1 = self.count_beats[0] * B
        self.dur = (guess + POST + (2 if self.last else 0)) * B
        self.caps.add(0.05, lq, phrases)
        v_a = tts.say(say, speed=1.12) if tts else None
        la = len(v_a) / SR if v_a is not None else 0.7
        self.caps.add(self.reveal + 0.05, la, [word + "!"])
        if tts:
            self.voices += [(0.05, v_q), (self.reveal + 0.05, v_a)]
        self.word = Word(word, pat, idx)
        self.nmiss = pat.count("_")
        tg = ink(tier, 38, fill=(255, 255, 255))
        self.tag = rounded_card(tg.width + 40, tg.height + 16, (tg.height + 16) // 2, TIER_COL[tier] + (255,),
                                outline=PEN + (255,), width=4)
        paste_center(self.tag, tg, self.tag.width / 2, self.tag.height / 2)
        self.sil = silhouette(em, 220)
        self.animal = emoji(em, 220)
        self.bush = [emoji("🌿", s) for s in (130, 150, 120)]
        self.hint = join(ink("HINT", 40, fill=(255, 255, 255), stroke=5, stroke_fill=PEN), emoji("👀", 40), gap=6)
        self.big3 = {k: ink(str(k), 76, fill=(255, 255, 255), stroke=7, stroke_fill=RED if k == 1 else PEN)
                     for k in range(1, n + 1)}
        self.fly_img = ui["journal"].rows[idx]
        self.burst = fl.Burst(em, idx * 13 + 2, WORD_C[0], WORD_C[1] - 60, n=9)
        r = random.Random(idx * 7)
        greens = [(60, 150, 70), (90, 180, 80), (40, 120, 56), (150, 200, 80)]
        self.leaves = [(leaf_sprite(r.uniform(40, 70), r.uniform(18, 28), r.choice(greens), r.randrange(50)),
                        r.uniform(0, 2 * math.pi), r.uniform(400, 1100), r.uniform(-500, 500)) for _ in range(24)]
        self.banner = None
        if self.last:
            self.banner = fit(join(ink(f"#{N}: ONLY 1% GET THIS", 76, fill=(255, 255, 255), stroke=7, stroke_fill=RED),
                                   emoji("💀", 80), gap=10), 1010)
        self.opener = fit(join(ink(f"ONLY 1% GET #{N}", 70, fill=(255, 255, 255), stroke=7, stroke_fill=RED),
                               emoji("💀", 70), gap=10), 900) if self.first else None
        self.cta = None
        if idx == 3:
            self.cta = sticky(300, 180, (255, 236, 112))
            paste_center(self.cta, ink("GOT 3/3?", 46, fill=PEN), self.cta.width / 2, self.cta.height / 2 - 28)
            paste_center(self.cta, join(ink("HIT LIKE", 46, fill=RED), emoji("👍", 50), gap=8), self.cta.width / 2,
                         self.cta.height / 2 + 30)
        # sounds
        nl = len(word)
        self.sounds += [(0.0, mv.sfx_whoosh(0.3), 0.6), (0.02, mq.sfx_boom(), 0.4)]
        if self.first:
            self.sounds += [(0.0, mq.sfx_boom(), 0.9), (0.0, sfx_bird(3), 0.4)]
        for i in range(nl):
            if pat[i] != "_":
                self.sounds.append((0.04 * i + 0.16, sfx_knock(idx * 20 + i), 0.5))
        steps_t0, steps_t1 = 0.2, self.reveal
        for i in range(11):
            self.sounds.append((steps_t0 + (steps_t1 - steps_t0) * i / 11, sfx_step(idx * 30 + i), 0.35))
        self.sounds.append((self.c1, sfx_rustle(), 0.8))
        for j, b in enumerate(self.count_beats):
            self.sounds.append((b * B, mq.sfx_tock(high=j == n - 1), 0.75))
            if self.last:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        self.sounds.append((self.reveal - 0.8 * B, mv.sfx_riser(0.8 * B), 0.5))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, ml.sfx_correct(), 0.6), (rv0 + 0.05, sfx_bird(idx), 0.55),
                        (rv0 + 0.3, mv.sfx_pop(), 0.6)]
        for j in range(self.nmiss):
            self.sounds.append((rv0 + 0.07 * j + 0.18, sfx_knock(idx * 9 + j + 90), 1.0))
        self.sounds += [(rv0 + FLY_AT, mv.sfx_whoosh(0.35), 0.7), (rv0 + FLY_AT + 0.38, sfx_scribble(0.25, idx + 9), 0.9),
                        (rv0 + FLY_AT + 0.42, mq.sfx_pling(), 0.5)]
        if not self.last:
            self.sounds.append((self.dur - 0.32, mv.sfx_whoosh(0.35), 0.5))
            for i in range(0, nl, 3):
                self.sounds.append((self.dur - 0.32 + 0.02 * i + 0.15, sfx_knock(idx * 3 + i + 300), 0.3))
        if self.last:
            self.sounds += [(0.0, mq.sfx_glitch(), 0.7), (0.05, mq.sfx_levelup(), 0.5)]
        if self.cta is not None:
            self.sounds += [(0.35, mv.sfx_pop(), 0.8), (0.37, mq.sfx_pling(), 0.4)]

    def render(self, t):
        T = self.t0 + t
        ui = self.ui
        rv = t - self.reveal
        red = (0.45 + 0.55 * beat_pulse(T)) if (self.last and rv <= 0) else 0.0
        im = ui["jungle"].render(T, red)
        if self.last and rv <= 0:
            im.alpha_composite(ui["red"][int(10 * (0.4 + 0.6 * beat_pulse(T)))])
        done = list(range(self.idx))
        landed = rv > FLY_AT + 0.4
        if landed:
            done.append(self.idx)
        ck = (self.idx, clamp((rv - FLY_AT - 0.42) / 0.2)) if landed else None
        ui["journal"].draw(im, done, None if landed else self.idx, T, ck)
        paste_center(im, ui["sign"], W / 2, BANNER_Y + 3 * math.sin(T * 1.3))
        pulse = beat_pulse(T)
        for b in self.count_beats:
            tb = t - b * B
            if 0 <= tb < 0.2:
                pulse = max(pulse, 1.6 * (1 - tb / 0.2))
        out = t - (self.dur - 0.32) if not self.last else 0.0
        scale = 1 + (0.05 * (1 - clamp(rv / 0.2)) if rv > 0 else 0.02 * pulse)
        t_in = t + 0.45 if self.first else t
        self.word.draw(im, t_in, rv if rv > 0 else -1, out if out > 0 else 0.0, beat_pulse(T), scale)
        if rv <= 0:                                           # the paw-print timer
            frac = clamp((t - 0.2) / (self.reveal - 0.2))
            ui["trail"].draw(im, frac, warn=frac > 0.65)
            for j, b in enumerate(self.count_beats):
                tb = t - b * B
                if 0 <= tb < B:
                    num = self.big3[len(self.count_beats) - j]
                    s = 1.6 - 0.6 * ease_out_cubic(clamp(tb / 0.12))
                    paste_center(im, scaled(num, s), 1010, TRAIL_Y - 6, 1 - clamp((tb - 0.3) / 0.15))
        # the side: level tag, the bush, the silhouette hint and then the animal
        paste_center(im, self.tag.rotate(6, Image.BICUBIC, expand=True), SIDE_X, 880)
        by = 1250
        if t >= self.c1:
            kh = clamp((t - self.c1) / 0.3)
            if rv <= 0:
                y = by - 150 * ease_out_back(kh, 1.8) + 6 * math.sin(T * 5)
                paste_center(im, self.sil, SIDE_X, y)
                paste_center(im, scaled(self.hint, ease_out_back(kh, 2.0)), SIDE_X - 120, y - 40)
            else:
                k = ease_out_back(clamp(rv / 0.3), 2.2)
                hop = 50 * abs(math.sin(math.pi * clamp((rv - 0.25) / 0.5)))
                paste_center(im, scaled(self.animal, 0.6 + 0.4 * k).rotate(8 * math.sin(T * 3), Image.BICUBIC,
                                                                            expand=True), SIDE_X, by - 150 - hop)
                if rv < 0.15:
                    paste_center(im, self.sil, SIDE_X, by - 150, 1 - rv / 0.15)
        for k, (dx, dy) in enumerate(((-55, 40), (60, 44), (0, 70))):
            sw = 4 * math.sin(T * 2 + k) + (8 * math.sin(t * 30) * (1 - clamp((t - self.c1) / 0.4))
                                            if 0 <= t - self.c1 < 0.4 else 0)
            paste_center(im, self.bush[k].rotate(sw, Image.BICUBIC, expand=True), SIDE_X + dx, by + dy)
        if self.cta is not None and 0.35 < t < self.reveal:
            kc = ease_out_back(clamp((t - 0.35) / 0.3), 2.0) * (1 - clamp((t - self.reveal + 0.3) / 0.3))
            paste_center(im, scaled(self.cta, kc).rotate(7, Image.BICUBIC, expand=True), 880, 1520)
        if self.banner is not None and t < 1.1:
            kb = ease_out_back(clamp(t / 0.2), 2.0) * (1 - clamp((t - 0.85) / 0.25))
            paste_center(im, scaled(self.banner, kb).rotate(-3, Image.BICUBIC, expand=True), W / 2, TRAIL_Y + 2)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.35 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, 1810)
        if rv > 0:                                            # leaves and the animal burst out
            if rv < 0.9:
                self.burst.draw(im, rv * 1.3)
            kl = clamp(rv / 1.3)
            if kl < 1:
                for spr, ang, sp, spin in self.leaves:
                    e = 1 - math.exp(-rv * 3)
                    x = WORD_C[0] + math.cos(ang) * sp * e * 0.7
                    y = WORD_C[1] + math.sin(ang) * sp * e * 0.6 + 700 * rv * rv
                    paste_center(im, spr.rotate(spin * rv, Image.BICUBIC, expand=True), x, y, 1 - kl * kl)
        if FLY_AT < rv < FLY_AT + 0.42:                       # the name flies into the journal
            k = ease_in_out(clamp((rv - FLY_AT) / 0.4))
            wx, wy = ui["journal"].pos(self.idx)
            tx, ty = wx + self.fly_img.width / 2, wy
            x = WORD_C[0] + (tx - WORD_C[0]) * k
            y = WORD_C[1] + (ty - WORD_C[1]) * k - 160 * math.sin(math.pi * k)
            paste_center(im, scaled(self.fly_img, 1.5 - 0.5 * k).rotate(10 * (1 - k), Image.BICUBIC, expand=True), x, y)
        if 0 < rv < 0.12:
            im.alpha_composite(Image.new("RGBA", (W, H), (240, 255, 220, int(160 * (1 - rv / 0.12)))))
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
        for j in range(self.nmiss):
            tj = rv - 0.07 * j - 0.2
            if 0 < tj < 0.08:
                im = shake(im, 8 * (1 - tj / 0.08), t + j)
        if self.first and t < 0.2:                            # frame one: it slams in
            im.alpha_composite(Image.new("RGBA", (W, H), (240, 255, 210, int(90 * (1 - t / 0.2)))))
            im = shake(im, 26 * (1 - t / 0.2), t + 5)
        elif t < 0.12:
            im = shake(im, 12 * (1 - t / 0.12), t + 1)
        return im


def build(voice="am_adam", voice_pack=None):
    if voice_pack:
        tts = cq.Voices(voice_pack.split(","))
    else:
        tts = mv.TTS(voice, "en-us") if voice != "none" else None
    ui = {"jungle": Jungle(), "sign": title_sign(), "trail": Trail(), "journal": Journal(), "red": red_tints()}
    scenes = [Round(i, ui, tts) for i in range(N)]
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    im = ui["jungle"].render(1.0)
    jn = ui["journal"]
    jn.draw(im, [0, 1, 2], None, 0.0)
    for i in range(3, N):
        x, y = jn.pos(i)
        im.alpha_composite(ink("?", 56, fill=(150, 140, 110)), (int(x), int(y - 34)))
    paste_center(im, ui["sign"], W / 2, BANNER_Y)
    r = scenes[-1]
    r.word.draw(im, 5.0, -1, 0.0, 0.6, 1.03)
    tag = join(ink(f"#{N}", 86, fill=(255, 255, 255), stroke=8, stroke_fill=RED), emoji("💀", 80),
               ink("ONLY 1% GET IT", 62, fill=(255, 255, 255), stroke=7, stroke_fill=RED), gap=10)
    paste_center(im, fit(tag, 1000).rotate(3, Image.BICUBIC, expand=True), W / 2, 365)
    ui["trail"].draw(im, 0.6, warn=True)
    paste_center(im, r.sil, SIDE_X, 1100)
    for k, (dx, dy) in enumerate(((-55, 40), (60, 44), (0, 70))):
        paste_center(im, r.bush[k], SIDE_X + dx, 1250 + dy)
    big = ink(f"{N}/{N}?", 110, fill=(255, 255, 255), stroke=9, stroke_fill=RED)
    paste_center(im, big.rotate(8, Image.BICUBIC, expand=True), 880, 1480)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_animal_letters_quiz.mp4"))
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
        make_cover(scenes, ui, os.path.join(HERE, "animal_letters_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"animal_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_animal_letters")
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
