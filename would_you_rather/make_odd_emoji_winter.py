#!/usr/bin/env python3
""""FIND THE ODD EMOJI: WINTER EDITION" Short (1080x1920), maximum edit.

Part 2 of the odd emoji quiz. Grids of winter emojis pop in row by row on an ice board under an animated
aurora with falling snow. While you search, the whole grid ripples in a slow wave (so it never sits still
and is harder to scan) and FROST creeps in from the screen edges as the timer runs out, thicker on the
danger levels. On the drop the frost SHATTERS into flying ice shards with a crack, every other emoji
freezes over, the board zooms in on the odd one with an icy ring, shockwaves and a burst of snowflakes, and
its name pops up. The odd one is another emoji at first (a snowboarder among skiers, rain among snow), and
in the hard rounds the same emoji mirrored. Grids grow from 36 to 100 emojis. Explosive first second (the
grid crashes in through an ice burst), EASY -> IMPOSSIBLE plus a bonus, one like call-out after round 3,
winter score screen that loops back to the start, our Jingle Bells arrangement (public domain tune).

    python3 make_odd_emoji_winter.py
    python3 make_odd_emoji_winter.py --stills 0,5,9
    python3 make_odd_emoji_winter.py --cover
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
from PIL import Image, ImageDraw, ImageFilter, ImageOps  # noqa: E402

import brand  # noqa: E402
import christmas_music as xm  # noqa: E402
import make_christmas_quiz as xq  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_odd_emoji_quiz as oe  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
CARD_Y, BOARD_C, BOARD_W, BOARD_H, NUM_Y, CTA_Y = oe.CARD_Y, oe.BOARD_C, oe.BOARD_W, oe.BOARD_H, oe.NUM_Y, oe.CTA_Y
TIERS = mc.TIERS
CTA_AFTER, CTA_LINE = (3,), mc.CTA_LINE
ICE = (120, 215, 255)
ICE_D = (30, 110, 200)
SNOW = (235, 246, 255)
GREEN = (46, 204, 113)
fit, zoom_about = oe.fit, oe.zoom_about

ROUNDS = [  # main, odd, transform, cols, rows, search beats, tier, prompt, spoken answer, answer label, sticker
    ("🐧", "🐦", None, 6, 6, 8, "EASY", "Find the odd one out! Quick!", "A bird!", "A BIRD", "😎"),
    ("🥶", "😨", None, 6, 6, 8, "EASY", "Next!", "The scared face!", "SCARED FACE", "🔥"),
    ("☕", "🍵", None, 7, 7, 8, "EASY", "Find it!", "Green tea!", "GREEN TEA", "🤔"),
    ("🏔", "⛰", None, 7, 7, 9, "MEDIUM", "Medium level!", "This mountain has no snow!", "NO SNOW", "😳"),
    ("🍲", "🥘", None, 7, 8, 9, "MEDIUM", "Look closely!", "A paella pan!", "PAELLA PAN", "🤯"),
    ("🫖", "🫖", "mirror", 8, 8, 9, "MEDIUM", "Find the odd one!", "This teapot faces the other way!",
     "FACING THE OTHER WAY", "🔥"),
    ("⛷", "🏂", None, 8, 8, 10, "HARD", "Hard level!", "A snowboarder, not a skier!", "SNOWBOARDER", "😱"),
    ("🏒", "🏑", None, 8, 9, 10, "HARD", "No way!", "A field hockey stick!", "FIELD HOCKEY STICK", "💀"),
    ("🌨", "🌧", None, 9, 9, 10, "INSANE", "Insane level!", "Rain, not snow!", "RAIN, NOT SNOW", "🧠"),
    ("🔥", "🔥", "mirror", 9, 10, 10, "IMPOSSIBLE", "Impossible level!", "This flame is flipped!", "FLIPPED FLAME",
     "☠"),
    ("🧸", "🧸", "mirror", 10, 10, 12, "BONUS", "Bonus! Only one percent find this!", "This teddy bear is flipped!",
     "FLIPPED TEDDY", "👑"),
]
INTRO_WORDS = ("Find the odd one!", "Winter edition!", "Only one percent find them all!")
END_LINE = "How many did you find? Comment your score!"


def vnoise(h, w, cells, seed):
    """Smooth value noise in [0, 1]."""
    r = np.random.default_rng(seed).random((cells, max(2, int(cells * w / h))))
    im = Image.fromarray((r * 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC)
    return np.asarray(im).astype(np.float32) / 255


# ----------------------------------------------------------------------------
# sounds
# ----------------------------------------------------------------------------
def sfx_ice_crack():
    t = np.arange(int(0.6 * SR)) / SR
    rng = np.random.default_rng(11)
    n = rng.standard_normal(len(t))
    snap = mv.highpass(n, 2500) * np.exp(-t * 30)
    crackle = np.zeros_like(t)
    for at in rng.uniform(0.0, 0.35, 18):
        i = int(at * SR)
        k = np.arange(min(400, len(t) - i))
        crackle[i:i + len(k)] += rng.uniform(0.3, 1.0) * np.exp(-k / 60) * np.sign(rng.standard_normal(len(k)))
    thump = np.sin(2 * np.pi * np.cumsum(60 + 120 * np.exp(-t * 30)) / SR) * np.exp(-t * 14) * 0.6
    tinkle = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) * 0.12 for f, d in ((3900, 9), (5300, 11), (6900, 13)))
    x = snap + mv.highpass(crackle, 1500) * 0.7 + thump + tinkle
    return x / (np.abs(x).max() + 1e-9)


def sfx_frost():
    """A rising icy shimmer (for the frost creeping in)."""
    t = np.arange(int(1.2 * SR)) / SR
    n = np.random.default_rng(5).standard_normal(len(t))
    air = mv.highpass(n, 6000) * (t / t[-1]) ** 2 * 0.5
    sh = sum(np.sin(2 * np.pi * f * (1 + 0.3 * t) * t) * 0.15 for f in (2600, 3500, 4700))
    x = (air + sh) * np.minimum(1, (t[-1] - t) / 0.08)
    return x / (np.abs(x).max() + 1e-9)


# ----------------------------------------------------------------------------
# look: aurora sky, ice board, frost, ice shards
# ----------------------------------------------------------------------------
class WinterSky:
    """Deep night blue with a slowly waving aurora, a few big drifting snowflakes and falling snow."""

    def __init__(self):
        self.base = mv.vgradient(W, H, (5, 10, 32), (20, 18, 58)).convert("RGBA")
        paste_center(self.base, mv.soft_circle(1300, ICE + (40,), 300), 540, 1500)
        aw, ah = W * 2, 820
        xx = np.linspace(0, 1, aw)[None, :]
        yy = np.linspace(0, 1, ah)[:, None]
        n1 = vnoise(ah, aw, 3, 1)[0:1, :]
        curtain = (0.55 + 0.45 * np.sin(xx * 2 * np.pi * 3 + 1.3) * np.sin(xx * 2 * np.pi * 5.3)) * (0.6 + 0.8 * n1)
        top = 0.08 + 0.1 * np.sin(xx * 2 * np.pi * 2 + 0.5)
        band = np.clip((yy - top) / 0.08, 0, 1) * np.exp(-np.clip(yy - top, 0, None) / 0.32)
        streak = 0.75 + 0.25 * np.sin(xx * 2 * np.pi * 70 + 3 * np.sin(xx * 9))
        a = np.clip(curtain * band * streak, 0, 1)
        col = np.zeros((ah, aw, 4), np.uint8)
        g = np.array([60, 255, 170])
        p = np.array([170, 100, 255])
        mix = (0.5 + 0.5 * np.sin(xx * 2 * np.pi * 2.0))[..., None]
        rgb = g * (1 - mix) + p * mix
        col[..., :3] = np.broadcast_to(rgb, (ah, aw, 3)).astype(np.uint8)
        col[..., 3] = (np.clip(a * 1.6, 0, 1) * 235).astype(np.uint8)
        self.aurora = Image.fromarray(col, "RGBA").filter(ImageFilter.GaussianBlur(10))
        self.snow = xq.Snow(150, seed=21)
        r = random.Random(8)
        self.flakes = [(r.uniform(0, W), r.uniform(0, H), r.uniform(25, 60), r.uniform(-60, 60),
                        scaled(emoji("❄", 90), r.uniform(0.5, 1.2)), r.uniform(0, 6)) for _ in range(9)]
        for i, f in enumerate(self.flakes):
            spr = f[4].copy()
            spr.putalpha(spr.getchannel("A").point(lambda v: v * 70 // 255))
            self.flakes[i] = f[:4] + (spr,) + f[5:]

    def render(self, T, strobe=0.0):
        im = self.base.copy()
        off = int((T * 35) % W)
        a = 0.75 + 0.25 * math.sin(T * 0.9)
        crop = self.aurora.crop((off, 0, off + W, self.aurora.height))
        if a < 1:
            crop.putalpha(crop.getchannel("A").point(lambda v, a=a: int(v * a)))
        im.alpha_composite(crop, (0, 0))
        for x0, y0, sp, spin, spr, ph in self.flakes:
            y = (y0 + sp * T) % (H + 120) - 60
            x = x0 + 30 * math.sin(T * 0.6 + ph)
            paste_center(im, spr.rotate(spin * T, Image.BICUBIC, expand=True), x, y)
        self.snow.draw(im, T, 0.9)
        if strobe > 0.01:
            im.alpha_composite(Image.new("RGBA", (W, H), (220, 240, 255, int(45 * strobe))))
        return im


def ice_board():
    """A frosted-glass board with an icy border, snow piled on top and icicles."""
    w, h = BOARD_W, BOARD_H
    pad = 40
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
    sh = Image.new("L", im.size)
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 14, pad + w, pad + h + 14), 56, fill=170)
    im.paste(Image.new("RGBA", im.size, (0, 0, 20, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(16)))
    a = np.zeros((h, w, 4), np.uint8)
    yy, xx = np.mgrid[0:h, 0:w]
    k = (xx / w * 0.5 + yy / h * 0.5)[..., None]
    a[..., :3] = (np.array(ICE) * (1 - k) + np.array(ICE_D) * k).astype(np.uint8)
    a[..., 3] = 255
    border = Image.fromarray(a, "RGBA")
    d = ImageDraw.Draw(border, "RGBA")
    r = random.Random(4)
    for _ in range(140):                                     # frost scratches on the border
        x, y = r.uniform(0, w), r.uniform(0, h)
        ang = r.uniform(0, math.pi)
        ln = r.uniform(10, 40)
        d.line((x, y, x + ln * math.cos(ang), y + ln * math.sin(ang)), fill=(255, 255, 255, 110), width=2)
    m = Image.new("L", (w * 2, h * 2))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 112, fill=255)
    border.putalpha(m.resize((w, h), Image.LANCZOS))
    inner = Image.new("RGBA", (w, h))
    ImageDraw.Draw(inner).rounded_rectangle((22, 22, w - 23, h - 23), 40, fill=(240, 248, 255, 255),
                                            outline=(255, 255, 255, 255), width=4)
    glass = np.zeros((h, w), np.float32)                     # a soft diagonal shine on the glass
    glass += np.clip(1 - np.abs((xx + yy * 0.6) - w * 0.45) / 120, 0, 1) * 40
    shine = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    shine.putalpha(Image.fromarray(glass.astype(np.uint8)))
    inner_a = np.asarray(inner.getchannel("A"))
    shine.putalpha(Image.fromarray(np.minimum(np.asarray(shine.getchannel("A")), inner_a)))
    border.alpha_composite(inner)
    border.alpha_composite(shine)
    im.alpha_composite(border, (pad, pad))
    cap = Image.new("RGBA", im.size)
    cd = ImageDraw.Draw(cap)
    rr = random.Random(3)
    for x in range(pad + 70, pad + w - 60, 38):
        hh = rr.uniform(26, 44)
        cd.ellipse((x - 36, pad - hh * 0.55, x + 36, pad + hh * 0.75), fill=(250, 253, 255, 255))
    for x in range(pad + 100, pad + w - 80, 90):
        ln = rr.uniform(26, 60)
        cd.polygon([(x - 10, pad + 18), (x + 10, pad + 18), (x, pad + 18 + ln)], fill=(215, 238, 255, 255))
    shadow = Image.new("RGBA", im.size, (110, 150, 210, 0))
    shadow.putalpha(cap.getchannel("A").filter(ImageFilter.GaussianBlur(5)).point(lambda v: v * 100 // 255))
    im.alpha_composite(shadow, (0, 5))
    im.alpha_composite(cap)
    return im


def question_card():
    a = join(rtext("FIND THE ODD ONE OUT", 60, stroke=6), emoji("👀", 60), gap=12)
    h = join(rtext("ONE OF THEM IS DIFFERENT", 40, fill=ICE, stroke=5), emoji("🔍", 42), gap=10)
    pill = rounded_card(h.width + 40, h.height + 12, (h.height + 12) // 2, (14, 30, 70, 255), outline=ICE + (255,),
                        width=3)
    paste_center(pill, h, pill.width / 2, pill.height / 2)
    card = rounded_card(max(a.width, pill.width) + 70, a.height + pill.height + 48, 44, (8, 16, 44, 236),
                        outline=ICE + (255,), width=6)
    paste_center(card, a, card.width / 2, 20 + a.height / 2)
    paste_center(card, pill, card.width / 2, 28 + a.height + pill.height / 2)
    return card


class Frost:
    """Ice crystals growing in from the screen edges. draw(im, k): k = how far in (0 = none, ~0.5 = a lot)."""

    def __init__(self, seed=3):
        h, w = H // 2, W // 2
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / (w / 2)
        self.d = d + 0.16 * (vnoise(h, w, 9, seed) - 0.5) + 0.05 * (vnoise(h, w, 40, seed + 1) - 0.5)
        tex = Image.new("RGBA", (w, h))
        td = ImageDraw.Draw(tex)
        r = random.Random(seed)

        def branch(x, y, ang, ln, wd, depth):
            x2, y2 = x + ln * math.cos(ang), y + ln * math.sin(ang)
            td.line((x, y, x2, y2), fill=(255, 255, 255, 230), width=wd)
            if depth > 0:
                for f in (0.35, 0.6, 0.85):
                    bx, by = x + (x2 - x) * f, y + (y2 - y) * f
                    for s in (-1, 1):
                        if r.random() < 0.8:
                            branch(bx, by, ang + s * math.radians(60), ln * 0.38, max(1, wd - 1), depth - 1)

        for _ in range(170):                                 # dendrites growing in from every edge
            side = r.randrange(4)
            if side == 0:
                x, y, ang = r.uniform(0, w), 0, math.pi / 2
            elif side == 1:
                x, y, ang = r.uniform(0, w), h, -math.pi / 2
            elif side == 2:
                x, y, ang = 0, r.uniform(0, h), 0.0
            else:
                x, y, ang = w, r.uniform(0, h), math.pi
            branch(x, y, ang + r.uniform(-0.7, 0.7), r.uniform(40, 150), 2, 2)
        glow = tex.filter(ImageFilter.GaussianBlur(4))
        haze = np.clip(1 - d / 0.55, 0, 1) ** 1.5 * 150
        base = np.zeros((h, w, 4), np.float32)
        base[..., :3] = SNOW
        base[..., 3] = haze
        tex_a = np.asarray(tex.getchannel("A")).astype(np.float32)
        glow_a = np.asarray(glow.getchannel("A")).astype(np.float32)
        self.alpha = np.clip(base[..., 3] + glow_a * 0.9 + tex_a, 0, 255)
        rgb = np.zeros((h, w, 3), np.float32)
        rgb[:] = (210, 235, 255)
        rgb += (np.clip(tex_a, 0, 255) / 255)[..., None] * 45
        self.rgb = np.clip(rgb, 0, 255).astype(np.uint8)

    def layer(self, k, extra=1.0):
        mask = np.clip((k - self.d) / 0.07, 0, 1)
        a = (self.alpha * mask * extra).clip(0, 255).astype(np.uint8)
        arr = np.dstack([self.rgb, a])
        return Image.fromarray(arr, "RGBA").resize((W, H), Image.BILINEAR)


class Shards:
    """Ice shards flying out from the edges when the frost shatters."""

    def __init__(self, seed=5, n=46):
        r = random.Random(seed)
        self.items = []
        for _ in range(n):
            side = r.randrange(4)
            x = r.uniform(0, W) if side < 2 else (r.uniform(0, 160) if side == 2 else W - r.uniform(0, 160))
            y = (r.uniform(0, 220) if side == 0 else H - r.uniform(0, 220)) if side < 2 else r.uniform(0, H)
            size = r.uniform(40, 130)
            pts = [(size * r.uniform(0.5, 1.0) * math.cos(a), size * r.uniform(0.5, 1.0) * math.sin(a))
                   for a in sorted(r.uniform(0, 2 * math.pi) for _ in range(r.choice((3, 4, 4, 5))))]
            dx, dy = x - W / 2, y - H / 2
            ln = math.hypot(dx, dy) + 1e-6
            sp = r.uniform(700, 1600)
            self.items.append((x, y, pts, dx / ln * sp, dy / ln * sp, r.uniform(-500, 500)))

    def draw(self, im, k):
        """k: seconds since the shatter."""
        if k <= 0 or k > 0.9:
            return
        d = ImageDraw.Draw(im, "RGBA")
        a = int(220 * (1 - k / 0.9))
        for x, y, pts, vx, vy, spin in self.items:
            cx, cy = x + vx * k, y + vy * k + 1200 * k * k
            ang = math.radians(spin * k)
            ca, sa = math.cos(ang), math.sin(ang)
            poly = [(cx + px * ca - py * sa, cy + px * sa + py * ca) for px, py in pts]
            d.polygon(poly, fill=(215, 238, 255, int(a * 0.6)), outline=(255, 255, 255, a), width=3)


def transform(im, kind):
    if kind == "mirror":
        return ImageOps.mirror(im)
    return im


# ----------------------------------------------------------------------------
# rounds
# ----------------------------------------------------------------------------
class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, ui, tts):
        super().__init__()
        main, odd, kind, cols, rows, search, tier, prompt, said, label, stick = r
        self.idx, self.ui, self.tier = idx, ui, tier
        self.bonus = tier == "BONUS"
        self.danger = tier in ("INSANE", "IMPOSSIBLE", "BONUS")
        self.cta = idx in CTA_AFTER
        self.cols, self.rows = cols, rows
        self.entry = 0.5
        self.count_beats = list(range(search - 2, search + 1))
        self.reveal = (search + 1) * B
        self.dur = self.reveal + (5 + (5 if self.cta else 0)) * B
        self.cta_at = 2.6 * B
        self.frost_max = 0.42 if self.danger else 0.32
        cell = min((BOARD_W - 90) / cols, (BOARD_H - 110) / rows)
        self.cell = cell
        size = int(cell * 0.82)
        self.e_main = emoji(main, size)
        self.e_odd = transform(emoji(odd, size), kind)
        rr = random.Random(idx * 131 + 7)
        self.odd_rc = (rr.randint(1, rows - 2), rr.randint(1, cols - 2))
        gx0 = BOARD_C[0] - cell * (cols - 1) / 2
        gy0 = BOARD_C[1] + 14 - cell * (rows - 1) / 2
        self.cells = [(r_, c_, gx0 + c_ * cell, gy0 + r_ * cell) for r_ in range(rows) for c_ in range(cols)]
        self.odd_xy = (gx0 + self.odd_rc[1] * cell, gy0 + self.odd_rc[0] * cell)
        self.board_only = Image.new("RGBA", (W, H))
        paste_center(self.board_only, ui["board"], *BOARD_C)
        frozen = self.board_only.copy()                      # every other emoji frozen over, for the reveal
        for r_, c_, x, y in self.cells:
            if (r_, c_) != self.odd_rc:
                paste_center(frozen, self.e_main, x, y)
        veil = Image.new("RGBA", (W, H))
        bx0, by0 = BOARD_C[0] - BOARD_W / 2 + 24, BOARD_C[1] - BOARD_H / 2 + 24
        ImageDraw.Draw(veil).rounded_rectangle((bx0, by0, bx0 + BOARD_W - 48, by0 + BOARD_H - 48), 40,
                                               fill=(215, 236, 255, 205))
        frozen.alpha_composite(veil)
        frost_bits = Image.new("RGBA", (W, H))
        fd = ImageDraw.Draw(frost_bits, "RGBA")
        fr = random.Random(idx)
        for _ in range(260):
            x, y = fr.uniform(bx0, bx0 + BOARD_W - 48), fr.uniform(by0, by0 + BOARD_H - 48)
            ang, ln = fr.uniform(0, math.pi), fr.uniform(8, 28)
            fd.line((x, y, x + ln * math.cos(ang), y + ln * math.sin(ang)), fill=(255, 255, 255, 150), width=2)
        frozen.alpha_composite(frost_bits)
        paste_center(frozen, mv.soft_circle(int(cell * 2.4), ICE + (170,), int(cell * 0.6)), *self.odd_xy)
        paste_center(frozen, self.e_odd, *self.odd_xy)
        self.frozen = frozen
        self.ring = self.make_ring(cell)
        tag = join(emoji(odd if kind is None else main, 54), rtext(label, 48, fill=(255, 255, 255), stroke=6), gap=12)
        self.answer = rounded_card(tag.width + 50, tag.height + 24, (tag.height + 24) // 2, ICE_D + (250,),
                                   outline=(255, 255, 255, 255), width=5)
        paste_center(self.answer, tag, self.answer.width / 2, self.answer.height / 2)
        self.sticker = emoji(stick, 140)
        self.col, e = TIERS[tier]
        self.count = rtext("BONUS" if self.bonus else f"{idx}/10", 46, fill=GOLD if self.bonus else (255, 255, 255),
                           stroke=5)
        self.tag = rounded_card(int(rfont(30).getlength(tier)) + 44, 48, 24, self.col + (255,), outline=INK + (255,),
                                width=3)
        ImageDraw.Draw(self.tag).text((self.tag.width / 2, 25), tier, font=rfont(30), fill=INK, anchor="mm")
        self.size_tag = rtext(f"{cols * rows} EMOJIS", 30, fill=(220, 235, 255), stroke=4)
        self.level_up = tier != prev_tier and idx > 1
        self.banner = None
        if self.level_up:
            label_ = "BONUS: ONLY 1% FIND IT" if self.bonus else f"{tier}!"
            self.banner = join(rtext(label_, 66 if self.bonus else 100, fill=self.col, stroke=10), emoji(e, 96))
            self.sounds += [(0.0, mq.sfx_glitch(), 0.9), (0.02, mq.sfx_boom(), 0.6), (0.05, mq.sfx_levelup(), 0.6)]
        self.nums = {k: rtext(str(k), 128, fill=ICE if k == 1 else (255, 255, 255), stroke=12) for k in range(1, 4)}
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        rows_in = 0.05 + rows * 0.03
        self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.8), (0.0, mq.sfx_boom(), 0.5)]
        for k in range(rows):
            self.sounds.append((0.05 + k * 0.03, mv.sfx_click(), 0.35))
        self.sounds += [(rows_in, mv.sfx_pop(), 0.7), (rows_in, xm.sleigh(idx, 0.7), 0.5),
                        (self.count_beats[0] * B - 1.2, sfx_frost(), 0.5)]
        for b in range(2, search - 2):
            self.sounds.append((b * B, mv.sfx_click(), 0.55 if b % 2 else 0.4))
        for j, b in enumerate(self.count_beats):
            self.sounds += [(b * B, mq.sfx_tock(high=j == 2), 1.0), (b * B, xm.sfx_chime(79 + 2 * j), 0.3)]
            if self.danger:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds.append((self.count_beats[-1] * B, mq.sfx_boom(), 0.6))
        self.sounds.append((self.reveal - 1.2 * B, mv.sfx_riser(1.2 * B), 0.6))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 1.0), (rv0, sfx_ice_crack(), 1.0), (rv0 + 0.03, mv.sfx_ding(), 0.8),
                        (rv0 + 0.05, xm.sfx_jingle(), 0.6), (rv0 + 0.45, mv.sfx_pop(), 0.8),
                        (self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6)]
        if tts:
            self.voices.append((0.15, tts.say(prompt, speed=1.16)))
            self.voices.append((self.reveal + 0.1, tts.say(said, speed=1.12)))
            if self.cta:
                self.voices.append((self.reveal + self.cta_at, tts.say(CTA_LINE, speed=1.12)))
        if self.cta:
            self.cta_card = rounded_card(820, 196, 98, INK + (238,), outline=ICE + (255,), width=6)
            paste_center(self.cta_card, rtext(f"FOUND {idx}/{idx} SO FAR?", 50, fill=GOLD, stroke=5), 490, 64)
            paste_center(self.cta_card, rtext("LIKE THIS VIDEO!", 64, stroke=6), 490, 132)
            self.thumb = emoji("👍", 132)
            ca = rv0 + self.cta_at
            self.sounds += [(ca, mv.sfx_pop(), 0.9), (ca + 0.02, xm.sfx_chime(84), 0.5), (ca + 0.45, mv.sfx_click(), 0.8)]
        rr = random.Random(idx * 37)
        self.flakes = [(rr.uniform(0, 2 * math.pi), rr.uniform(500, 1500), rr.choice(ui["flake_sprites"]),
                        rr.uniform(-500, 500)) for _ in range(30)]
        self.conf = [(rr.uniform(-1, 1) * 700, rr.uniform(-1300, -450), rr.randint(10, 22),
                      rr.choice([ICE, SNOW, (255, 255, 255), (170, 210, 255), GOLD]), rr.uniform(0, 3))
                     for _ in range(46)]

    @staticmethod
    def make_ring(cell):
        s = int(cell * 1.5)
        im = Image.new("RGBA", (s * 2, s * 2))
        d = ImageDraw.Draw(im)
        d.ellipse((8, 8, 2 * s - 8, 2 * s - 8), outline=(255, 255, 255, 255), width=22)
        d.ellipse((14, 14, 2 * s - 14, 2 * s - 14), outline=ICE_D + (255,), width=12)
        return im.resize((s, s), Image.LANCZOS)

    def frost_k(self, t):
        """How far the frost has crept in."""
        t0 = self.entry + 0.3
        return self.frost_max * ease_in_cubic(clamp((t - t0) / (self.reveal - t0))) ** 0.8

    def grid(self, t, T):
        """The board with its emojis rippling in a slow wave (the odd one ripples too, so it doesn't stand out)."""
        im = self.board_only.copy()
        wave = clamp((t - self.entry) / 0.4)
        for r_, c_, x, y in self.cells:
            e = self.e_odd if (r_, c_) == self.odd_rc else self.e_main
            dy = wave * 4.0 * math.sin(2.4 * T + 0.55 * (r_ + c_))
            dx = wave * 1.5 * math.cos(1.7 * T + 0.4 * r_)
            paste_center(im, e, x + dx, y + dy)
        return im

    def board_layer(self, t, T, rv):
        if t < self.entry:
            im = Image.new("RGBA", (W, H))
            kb = ease_out_back(clamp(t / 0.3), 1.4)
            paste_center(im, scaled(ui_board(self), 0.7 + 0.3 * kb), *BOARD_C, min(1.0, kb * 1.5))
            for r_, c_, x, y in self.cells:
                k = clamp((t - 0.05 - r_ * 0.03) / 0.18)
                if k > 0:
                    e = self.e_odd if (r_, c_) == self.odd_rc else self.e_main
                    paste_center(im, scaled(e, ease_out_back(k, 2.2)), x, y - 40 * (1 - k))
            return im
        if rv <= 0:
            return self.grid(t, T)
        k = ease_out_cubic(clamp((rv - 0.05) / 0.5))
        lay = self.frozen if rv > 0.03 else self.grid(t, T)
        return zoom_about(lay, 1 + 0.45 * k, *self.odd_xy)

    def render(self, t, header=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        pulse = beat_pulse(T) if t > self.entry else 0.0
        im = ui["bg"].render(T, strobe=0.3 * pulse + (1 - clamp(rv / 0.25) if rv > 0 else 0))
        lay = self.board_layer(t, T, rv)
        if rv <= 0 and t > self.entry:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.2:
                    lay = zoom_about(lay, 1 + 0.03 * (1 - ease_out_cubic(tb / 0.2)), *BOARD_C)
        im.alpha_composite(lay)
        if rv > 0:
            ox, oy = self.odd_xy
            for j in range(3):
                tl = rv - 0.12 * j
                if 0 < tl < 0.6:
                    r_ = 60 + 440 * ease_out_cubic(tl / 0.6)
                    ImageDraw.Draw(im, "RGBA").ellipse((ox - r_, oy - r_, ox + r_, oy + r_),
                                                       outline=ICE + (int(255 * (1 - tl / 0.6)),), width=10)
            kr = ease_out_back(clamp((rv - 0.1) / 0.3), 2.2)
            if kr > 0.01:
                s = (1 + 0.45 * ease_out_cubic(clamp((rv - 0.05) / 0.5))) * kr * (1 + 0.06 * beat_pulse(T))
                paste_center(im, scaled(self.ring, s), ox, oy)
            ka = ease_out_back(clamp((rv - 0.45) / 0.3), 2.0)
            if ka > 0.01:
                ay = oy + self.cell * 1.4 + 40 if oy < 1250 else oy - self.cell * 1.4 - 40
                ax = min(max(ox, self.answer.width / 2 + 20), W - self.answer.width / 2 - 20)
                paste_center(im, scaled(self.answer, ka * (1 + 0.02 * beat_pulse(T))), ax, ay)
        # frost creeping in from the edges, then shattering on the drop
        if rv <= 0:
            k = self.frost_k(t)
            for b in self.count_beats:                       # it surges a little on every beat of the 3-2-1
                tb = t - b * B
                if 0 <= tb < 0.25:
                    k += 0.03 * (1 - tb / 0.25)
            if k > 0.005:
                im.alpha_composite(ui["frost"].layer(k))
        elif rv < 0.16:
            im.alpha_composite(ui["frost"].layer(self.frost_max, 1 - rv / 0.16))
        ui["shards"].draw(im, rv)
        d = ImageDraw.Draw(im)
        if header:
            paste_center(im, self.count, 92 + (20 if self.bonus else 0), 222)
            x0, x1, y, bh = 160 + (40 if self.bonus else 0), 1000, 222, 22
            frac = 1.0 if t < self.entry else max(0.0, 1 - (t - self.entry) / (self.reveal - self.entry))
            d.rounded_rectangle((x0 - 5, y - bh / 2 - 5, x1 + 5, y + bh / 2 + 5), 16, fill=INK + (235,))
            colr = (255, 255, 255) if frac > 0.6 else ICE if frac > 0.3 else (255, 90, 120)
            if frac > 0.01:
                d.rounded_rectangle((x0, y - bh / 2, x0 + (x1 - x0) * frac, y + bh / 2), 11, fill=colr + (255,))
            paste_center(im, self.tag, x0 + self.tag.width / 2, 285)
            paste_center(im, self.size_tag, W / 2, 287)
            nk = self.idx if rv > 0 else self.idx - 1
            if nk > 0:
                sc = 1 + 0.5 * (1 - ease_out_cubic(rv / 0.25)) if 0 < rv < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc), x1 - stk.width / 2 + 10, 288)
        kc = ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if kc > 0.01:
            paste_center(im, scaled(ui["card"], kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y)
        if self.banner is not None and 0.05 < t < self.entry + 0.6:
            tb = t - 0.05
            sc = 1 + 1.0 * (1 - ease_out_cubic(tb / 0.16))
            a = clamp(tb / 0.06) * (1 - clamp((tb - self.entry - 0.3) / 0.25))
            paste_center(im, scaled(self.banner, sc).rotate(-4, Image.BICUBIC, expand=True), W / 2, BOARD_C[1], a)
        for j, b in enumerate(self.count_beats):
            tb = t - b * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y, a * 0.9)
        cta_on = self.cta and rv > self.cta_at
        if rv > 0:
            ox, oy = self.odd_xy
            kf = clamp(rv / 1.3)                             # a burst of snowflakes out of the odd one
            if kf < 1:
                for ang, sp, spr, spin in self.flakes:
                    x = ox + math.cos(ang) * sp * ease_out_cubic(kf)
                    y = oy + math.sin(ang) * sp * 0.8 * ease_out_cubic(kf) + 700 * kf * kf
                    paste_center(im, spr.rotate(spin * kf, Image.BICUBIC, expand=True), x, y, 1 - kf * kf)
            for vx, vy, sz, cc, spin in self.conf:
                px, py = ox + vx * rv, oy + vy * rv + 2400 * rv * rv
                if py < H:
                    w2 = sz * abs(math.cos(spin + rv * 9))
                    dd = ImageDraw.Draw(im)
                    dd.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                 outline=INK + (255,))
            sk = ease_out_back((rv - 0.3) / 0.25, 2.2)
            if sk > 0.01:
                paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                             940, 1690)
            fl = 1 - clamp(rv / 0.12)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (225, 242, 255, int(210 * fl))))
            im = shake(im, 30 * (1 - rv / 0.35) if rv < 0.35 else 0, t)
            if rv < 0.18:
                im = rgb_split(im, 16 * (1 - rv / 0.18))
        else:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.12:
                    im = shake(im, 10 * (1 - tb / 0.12), t)
                    im = rgb_split(im, 7 * (1 - tb / 0.12))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:
                im.alpha_composite(Image.new("RGBA", (W, H), (190, 230, 255, int(90 * (1 - tb / 0.2)))))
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
        if self.level_up and t < 0.3:
            im = glitch(im, 1 - t / 0.3, int(t * 30) + self.idx * 7)
        if t < 0.14:
            im = rgb_split(mm.zoom_blur(im, 0.5 * (1 - t / 0.14)), 14 * (1 - t / 0.14))
        out = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if out > 0:
            im = rgb_split(mm.zoom_blur(im, 0.6 * out), 20 * out)
        return im


def ui_board(rnd):
    return rnd.ui["board"]


# ----------------------------------------------------------------------------
# intro: the game on frame one, crashing in through an ice burst
# ----------------------------------------------------------------------------
class Intro(mv.Scene):
    """8 beats. Frame one: the bonus grid crashes in from huge through an ice burst (frost flash, flying shards,
    snowflakes) under FIND THE ODD ONE, with "answer at the end" below; WINTER EDITION slams in at half a beat
    as the narrator says it; then a fast montage of three more grids under ONLY 1% FIND THEM ALL; then CAN YOU?
    over the aurora with winter emojis bursting out, and a whip into round 1."""
    HOOK, MONTAGE = 10, (8, 6, 9)

    def __init__(self, ui, tts, rounds):
        super().__init__()
        self.ui, self.rounds = ui, rounds
        self.dur = 8 * B
        hb = 0.5 * B
        clips = [tts.say(w, speed=1.24) for w in INTRO_WORDS] if tts else None
        lens = [len(c) / SR for c in clips] if clips else [0.75, 0.75, 1.5]
        self.slams = [0.0, max(hb, math.ceil((lens[0] - 0.04) / hb - 1e-6) * hb)]
        self.slams.append(max(self.slams[1] + hb, math.ceil((self.slams[1] + lens[1] - 0.04) / hb - 1e-6) * hb))
        self.slams.append(self.dur - 0.75)
        if clips:
            for at, c in zip(self.slams, clips):
                self.voices.append((at, c))
        s0, s1, s2, s3 = self.slams
        self.cut = (s3 - s2) / len(self.MONTAGE)
        self.c1 = fit(join(rtext("FIND THE ODD ONE", 128, stroke=12), emoji("👀", 112), gap=12), 990)
        self.c2 = fit(join(rtext("WINTER EDITION", 116, fill=ICE, stroke=12), emoji("❄", 104), gap=12), 990)
        self.c3 = fit(join(rtext("ONLY 1% FIND THEM ALL", 92, fill=PINK, stroke=10), emoji("💀", 88), gap=10), 990)
        self.o3 = join(rtext("answer at the end", 58, fill=GOLD, stroke=7), emoji("👀", 62))
        self.l1 = fit(rtext("FIND THE", 150, stroke=13), 990)
        self.l2 = fit(join(rtext("ODD ONE", 170, fill=ICE, stroke=15), emoji("👀", 150), gap=14), 990)
        self.l3 = join(rtext("CAN YOU?", 150, fill=PINK, stroke=14), emoji("❄", 130), gap=14)
        self.burst = [emoji(e, 200) for e in ("❄", "⛄", "🐧", "☕", "⛷", "🧊", "🏔", "🧣")]
        self.sounds += [(0.0, mq.sfx_boom(), 1.0), (0.0, sfx_ice_crack(), 1.0), (0.0, mv.sfx_whoosh(0.3), 0.9),
                        (0.03, xm.sfx_jingle(), 0.6), (0.02, sfx_heartbeat(), 0.8),
                        (s1, mq.sfx_boom(), 0.9), (s1, sfx_ice_crack(), 0.7),
                        (s2, mq.sfx_boom(), 0.9), (s2, mq.sfx_glitch(), 0.5),
                        (s3 - 0.9, mv.sfx_riser(0.9), 0.6), (s3, mq.sfx_boom(), 1.0), (s3, xm.sfx_jingle(), 0.9),
                        (self.dur - 0.3, mv.sfx_whoosh(0.4), 0.9)]
        for j in range(len(self.MONTAGE)):
            at = s2 + j * self.cut
            self.sounds += [(at, mv.sfx_whoosh(0.25), 0.6), (at, mv.sfx_click(), 0.6)]

    def grid_frame(self, r, T, s=1.0, rot=0.0):
        im = self.ui["bg"].render(T)
        lay = r.grid(r.entry + 1.0, T)
        if s != 1.0 or rot:
            lay = zoom_about(lay, s, *BOARD_C)
            if rot:
                lay = lay.rotate(rot, Image.BICUBIC, center=BOARD_C)
        im.alpha_composite(lay)
        return im

    def render(self, t):
        T = self.t0 + t
        s0, s1, s2, s3 = self.slams
        slam_at = max(at for at in self.slams if at <= t + 1e-9)
        ts = t - slam_at
        slam = 1 + (0.15 if slam_at == 0 else 0.3) * (1 - ease_out_cubic(clamp(ts / 0.22)))
        if t < s3:
            if t < s2:                                       # the hook: the bonus grid crashing in
                r = self.rounds[self.HOOK]
                kin = ease_out_cubic(clamp(t / 0.32))
                im = self.grid_frame(r, T, 1 + 1.1 * (1 - kin), -12 * (1 - kin))
                fk = 0.5 * (1 - ease_out_cubic(clamp(t / 0.5))) + 0.12
                im.alpha_composite(self.ui["frost"].layer(fk))
                self.ui["shards"].draw(im, t * 0.9)
                kb = clamp(t / 1.3)
                for j, e in enumerate(self.burst):           # winter emojis flying out of the burst
                    ang = j * (2 * math.pi / len(self.burst)) + 0.35
                    rr = 150 + 900 * ease_out_cubic(kb)
                    paste_center(im, scaled(e, 1 - 0.4 * kb).rotate(kb * 200 * (1 if j % 2 else -1), Image.BICUBIC,
                                                                     expand=True),
                                 W / 2 + rr * math.cos(ang), BOARD_C[1] + rr * math.sin(ang) * 0.9, 1 - kb * kb)
                paste_center(im, scaled(self.c1, slam if slam_at == s0 else 1.0).rotate(-2, Image.BICUBIC, expand=True),
                             W / 2, 300)
                if t >= s1:
                    paste_center(im, scaled(self.c2, slam if slam_at == s1 else 1.0).rotate(2, Image.BICUBIC,
                                                                                         expand=True), W / 2, 450)
            else:                                            # montage of three more grids
                j = min(len(self.MONTAGE) - 1, int((t - s2) / self.cut))
                ct = t - s2 - j * self.cut
                r = self.rounds[self.MONTAGE[j]]
                im = self.grid_frame(r, T, 1.08 - 0.08 * ease_out_cubic(clamp(ct / 0.12)))
                im.alpha_composite(self.ui["frost"].layer(0.18 + 0.05 * beat_pulse(T)))
                paste_center(im, scaled(self.c3, slam if slam_at == s2 else 1.0).rotate(-2, Image.BICUBIC,
                                                                                     expand=True), W / 2, 330)
                if ct < 0.1:
                    im = rgb_split(mm.zoom_blur(im, 0.5 * (1 - ct / 0.1)), 14 * (1 - ct / 0.1))
                    if ct < 0.05:
                        im.alpha_composite(Image.new("RGBA", (W, H), (230, 245, 255, 120)))
            paste_center(im, scaled(self.o3, 1 + 0.04 * beat_pulse(T)), W / 2, 1745)
            im = shake(im, (34 if slam_at == 0 else 22) * (1 - ts / 0.25) if ts < 0.25 else 0, t)
            if t < 0.22:                                     # ice-white impact flash and colour split
                im = rgb_split(im, 12 * (1 - t / 0.22))
                fl = math.sin(math.pi * clamp(t / 0.14))
                if fl > 0.01:
                    im.alpha_composite(Image.new("RGBA", (W, H), (225, 242, 255, int(120 * fl))))
            if 0 <= t - s1 < 0.12:
                im = rgb_split(im, 12 * (1 - (t - s1) / 0.12))
            return im
        tc = t - s3                                          # the challenge
        im = self.ui["bg"].render(T, strobe=beat_pulse(T))
        for j, e in enumerate(self.burst):
            ang = j * (2 * math.pi / len(self.burst)) + 0.3
            rr = 200 + 900 * ease_out_cubic(clamp(tc / 0.7))
            paste_center(im, scaled(e, 1 - 0.3 * clamp(tc / 0.7)).rotate(tc * 160, Image.BICUBIC, expand=True),
                         W / 2 + rr * math.cos(ang), 900 + rr * math.sin(ang) * 0.85)
        k = 1 + 0.12 * (1 - ease_out_cubic(clamp(tc / 0.18)))
        paste_center(im, scaled(self.l1, k).rotate(-3, Image.BICUBIC, expand=True), W / 2, 660)
        paste_center(im, scaled(self.l2, k).rotate(3, Image.BICUBIC, expand=True), W / 2, 850)
        paste_center(im, scaled(self.l3, slam * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC, expand=True),
                     W / 2, 1060)
        im.alpha_composite(self.ui["frost"].layer(0.16 + 0.06 * beat_pulse(T)))
        im = shake(im, 22 * (1 - tc / 0.3) if tc < 0.3 else 0, t)
        if tc < 0.08:
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(170 * (1 - tc / 0.08)))))
        whip = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if whip > 0:
            im = rgb_split(mm.zoom_blur(im, whip), 24 * whip)
        return im


class Ending(mv.Scene):
    """Winter score screen; it fades into the first frame so the Short loops."""

    def __init__(self, ui, intro, tts):
        super().__init__()
        self.ui, self.intro = ui, intro
        self.dur = 10 * B
        logo = Image.open(brand.round_logo()).convert("RGBA").resize((120, 120), Image.LANCZOS)
        self.brand = join(logo, rtext(brand.NAME, 60, stroke=6), gap=18)
        self.title = rtext("HOW MANY?", 124, fill=ICE, stroke=11)
        tiers = [("0-3", "Melted", "💧"), ("4-5", "Snowflake", "❄"), ("6-7", "Penguin", "🐧"),
                 ("8-9", "Polar bear", "🐻‍❄️"), ("10", "Ice King", "👑")]
        self.rows = []
        for i, (sc, label, e) in enumerate(tiers):
            colr = GOLD if i == 4 else (255, 255, 255)
            row = rounded_card(780, 104, 52, INK + (215,), outline=(ICE if i == 4 else (70, 90, 140)) + (255,), width=4)
            dr = ImageDraw.Draw(row)
            dr.text((44, 52), sc, font=rfont(60), fill=colr, anchor="lm")
            dr.text((210, 52), label, font=rfont(60, "SemiBold"), fill=colr, anchor="lm")
            row.alpha_composite(emoji(e, 60), (780 - 96, 22))
            self.rows.append(row)
        self.bonus = join(rtext("+ bonus = FROST LEGEND", 54, fill=GOLD, stroke=6), emoji("👑", 56))
        self.cta = join(rtext("comment your score", 58, stroke=6), emoji("👇", 62))
        self.pals = []
        for e in ("⛄", "🐧", "🐻‍❄️", "🧊", "🦭"):
            im = emoji(e, 160)
            im = im.crop(im.getchannel("A").getbbox())
            self.pals.append(scaled(im, 130 / max(im.size)))
        self.sounds += [(0.0, mv.sfx_whoosh(0.8), 0.7), (B, mq.sfx_levelup(), 0.9)]
        for i in range(5):
            self.sounds.append(((1.5 + 0.5 * i) * B, mv.sfx_pop(), 0.7))
        self.sounds.append((5 * B, xm.sfx_jingle(), 0.7))
        if tts:
            self.voices.append((0.3, tts.say(END_LINE, speed=1.12)))

    def render(self, t):
        T = self.t0 + t
        im = self.ui["bg"].render(T, strobe=0.3 * beat_pulse(T))
        out = clamp((t - (self.dur - 0.45)) / 0.4)
        a = 1 - out
        paste_center(im, self.brand, W / 2, 370, clamp((t - B) / 0.2) * a)
        paste_center(im, scaled(self.title, ease_out_back((t - B) / 0.25) * (1 + 0.03 * beat_pulse(T))), W / 2, 530, a)
        for i, row in enumerate(self.rows):
            k = ease_out_cubic((t - (1.5 + 0.5 * i) * B) / 0.2)
            if k > 0:
                paste_center(im, row, W / 2 + (1 - k) * 160, 690 + i * 122, k * a)
        paste_center(im, scaled(self.bonus, ease_out_back((t - 4.5 * B) / 0.25)), W / 2, 1325, a)
        paste_center(im, scaled(self.cta, ease_out_back((t - 5 * B) / 0.25) * (1 + 0.03 * math.sin(t * 8))),
                     W / 2, 1420, a)
        for i, e in enumerate(self.pals):                    # winter friends hopping on the beat
            k = ease_out_back((t - (2 + 0.25 * i) * B) / 0.25, 2.0)
            if k > 0.01:
                hop = 26 * abs(math.sin(math.pi * (T / B + i * 0.5)))
                paste_center(im, scaled(e, k).rotate(8 * math.sin(T * 4 + i), Image.BICUBIC, expand=True),
                             W / 2 + (i - 2) * 180, 1620 - hop, a)
        im.alpha_composite(self.ui["frost"].layer(0.12))
        if t < 0.2:
            im = rgb_split(mm.zoom_blur(im, 1 - t / 0.2), 18 * (1 - t / 0.2))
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
    ui = {"bg": WinterSky(), "board": ice_board(), "card": question_card(), "frost": Frost(), "shards": Shards(),
          "flake_sprites": [emoji("❄", s) for s in (40, 56, 72, 90)]}
    rounds, prev = [], ROUNDS[0][6]
    for i, r in enumerate(ROUNDS, 1):
        rounds.append(Round(i, r, prev, ui, tts))
        prev = r[6]
    intro = Intro(ui, tts, rounds)
    scenes = [intro, *rounds, Ending(ui, intro, tts)]
    starts, t = [], 0.0
    for sc in scenes:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return scenes, starts, t, ui


def make_cover(scenes, ui, path):
    r = scenes[1 + 6]                                        # skiers, and one snowboarder
    im = ui["bg"].render(2.0)
    im.alpha_composite(r.grid(r.entry + 1.0, 2.0))
    im.alpha_composite(ui["frost"].layer(0.2))
    paste_center(im, fit(join(rtext("FIND THE ODD ONE", 104, stroke=10), emoji("👀", 96), gap=10), 1000)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 230)
    paste_center(im, fit(join(rtext("WINTER EDITION", 96, fill=ICE, stroke=10), emoji("❄", 88), gap=10), 1000)
                 .rotate(2, Image.BICUBIC, expand=True), W / 2, 375)
    paste_center(im, join(rtext("99% FAIL", 104, fill=PINK, stroke=10), emoji("💀", 104)), W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_odd_emoji_winter.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--voice-pack", default=None, help="comma-separated voice pack folders (lines.txt + 00.wav...)")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    quiet = a.stills or a.cover
    scenes, starts, total, ui = build(a.voice if not quiet else "none", None if quiet else a.voice_pack)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "odd_emoji_winter_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"winter_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    work = os.path.join(mv.CACHE_DIR, "render_odd_emoji_winter")
    os.makedirs(work, exist_ok=True)
    for f in os.listdir(work):
        os.remove(os.path.join(work, f))
    wav = os.path.join(work, "audio.wav")
    mv.write_wav(wav, xq.mix_audio(scenes, starts, total))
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
