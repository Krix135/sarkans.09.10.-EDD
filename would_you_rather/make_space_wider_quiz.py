#!/usr/bin/env python3
""""WHICH IS WIDER? SPACE EDITION" Short (1080x1920): 7 duels between things in space and places on Earth.

Each round two things float on a starfield at the same size: planets and moons as turning globes, countries as their
outline filled with the flag. The narrator names them and a 3-2-1 runs on the beat. On the drop both grow or shrink to
their true sizes while the kilometres count up, then the smaller one glides on top of the bigger one so you can see how
much wider it is. The winner gets a crown, the right button flies to the middle and the other falls. Frame one is
round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3. Engine from make_calorie_quiz.py.

Widths (straight across): the Sun 1,392,700 km, Earth 12,742, Mars 6,779, the Moon 3,475, Pluto 2,377 (New Horizons),
Ceres about 940 (mean; 964 at its equator), Ganymede 5,268, Mercury 4,879 (NASA). Australia about 4,000 km east to
west, the lower 48 US states about 4,500 km, Texas 1,244 km (773 miles). Land outlines: Natural Earth (public domain),
at their true size; flags public domain. The script stops if a duel is closer than 5%.

    python3 make_space_wider_quiz.py
    python3 make_space_wider_quiz.py --stills 1,4.5,9
    python3 make_space_wider_quiz.py --check
    python3 make_space_wider_quiz.py --cover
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

import make_calorie_quiz as kc  # noqa: E402
import make_capital_quiz as cap  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_mixup_quiz as mx  # noqa: E402
import make_real_capital_quiz as rc  # noqa: E402
import make_video as mv  # noqa: E402
import space_bodies as sb  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
B = mx.B
FACT_Y, HOOK_Y, CTA_Y = mx.FACT_Y, mx.HOOK_Y, mx.CTA_Y
BTN_X, BTN_Y = mx.BTN_X, mx.BTN_Y
FLY_BEATS = 2
TAIL_BEATS = 6
CTA_AFTER, CTA_BEATS = (3,), 4
TIERS = mc.TIERS
GREEN = rc.GREEN
OPT_COLS = mx.OPT_COLS
OFF_COL = (88, 88, 116)
CONF_COLS = kc.CONF_COLS
MIN_MARGIN = 1.05
CARD_CY = 470                     # the question card
COUNT_Y = 700                     # the 3-2-1 and the level-up banner
OBJ_Y = 960                       # the middle of the two things
PRE_W, BIG_W = 300, 450           # their width before the drop, and the wider one's width after it
HUGE_W, HUGE_X = 700, (370, 905)  # when the smaller one would be a speck: the bigger one this wide, and where both go
PILL_Y = 1262                     # the "??? KM" pills
GROW = (0.0, 0.55)                # after the drop: both go to their true sizes
COUNT = (0.05, 0.8)               # the kilometres count up
SLIDE = (0.85, 1.25)              # the smaller one glides on top of the bigger one
T_DONE, T_FACT = 1.3, 1.6
# background per round: top, bottom, nebula colour
PALETTES = [((44, 20, 92), (8, 6, 30), (255, 120, 40)), ((20, 32, 96), (5, 8, 30), (60, 160, 255)),
            ((62, 20, 84), (10, 5, 30), (255, 80, 160)), ((20, 42, 104), (5, 10, 35), (80, 220, 200)),
            ((52, 30, 104), (8, 6, 30), (170, 120, 255)), ((72, 26, 62), (12, 5, 25), (255, 140, 60)),
            ((30, 22, 92), (6, 5, 28), (120, 200, 255))]

# what can be compared: name on the button, the line under it, km (for the size), km as shown, spoken name,
# globe texture or land (outline key, flag)
BODIES = {
    "sun": dict(name="THE SUN", sub="our star", km=1392700, shown="1,392,700", say="the Sun", tex="sun", spin=0.008),
    "earth": dict(name="EARTH", sub="our planet", km=12742, shown="12,742", say="Earth", tex="earth"),
    "mars": dict(name="MARS", sub="planet", km=6779, shown="6,779", say="Mars", tex="mars"),
    "moon": dict(name="THE MOON", sub="our moon", km=3475, shown="3,475", say="the Moon", tex="moon"),
    "pluto": dict(name="PLUTO", sub="dwarf planet", km=2377, shown="2,377", say="Pluto", tex="pluto"),
    "ceres": dict(name="CERES", sub="dwarf planet", km=940, shown="~940", say="Ceres", tex="ceres"),
    "ganymede": dict(name="GANYMEDE", sub="Jupiter's moon", km=5268, shown="5,268", say="Ganymede", tex="ganymede"),
    "mercury": dict(name="MERCURY", sub="planet", km=4879, shown="4,879", say="Mercury", tex="mercury"),
    "australia": dict(name="AUSTRALIA", sub="country", km=4000, shown="~4,000", say="Australia",
                      land=("australia", "AU"), icon="🇦🇺"),
    "usa": dict(name="USA", sub="lower 48 states", km=4500, shown="~4,500", say="the USA", land=("usa", "US"),
                icon="🇺🇸"),
    "texas": dict(name="TEXAS", sub="US state", km=1244, shown="1,244", say="Texas", land=("texas", "TX")),
}
# left and right button, tier, fact, fact emoji, spoken answer, reaction sticker
ROUNDS = [
    dict(a="sun", b="earth", tier="EASY", fact="109 Earths would fit across the Sun", femoji="☀️",
         said="The Sun! A hundred and nine Earths wide!", sticker="😎"),
    dict(a="mars", b="earth", tier="EASY", fact="Mars is only about half as wide as Earth", femoji="🔴",
         said="Earth! Almost twice as wide!", sticker="🌍"),
    dict(a="moon", b="australia", tier="MEDIUM", fact="but the Moon's surface is about 5x bigger", femoji="🌕",
         said="Australia! It's wider than the Moon!", sticker="🤯"),
    dict(a="usa", b="pluto", tier="MEDIUM", fact="NASA's New Horizons measured Pluto in 2015", femoji="🛰️",
         said="The USA! Pluto is only half as wide!", sticker="😳"),
    dict(a="pluto", b="moon", tier="HARD", fact="Pluto is smaller than 7 moons in our solar system", femoji="🌙",
         said="The Moon! Pluto is smaller than our Moon!", sticker="😱"),
    dict(a="texas", b="ceres", tier="INSANE", fact="Ceres is the biggest thing in the asteroid belt", femoji="☄️",
         said="Texas! Wider than Ceres!", sticker="🤠"),
    dict(a="mercury", b="ganymede", tier="IMPOSSIBLE", fact="Jupiter's moon Ganymede is the biggest moon of all",
         femoji="🪐", said="Ganymede! A moon wider than a planet!", sticker="🏆"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


# ---------------------------------------------------------------- the things
class Thing:
    """A globe or a land shape that can be drawn at any width."""

    def __init__(self, key):
        self.key, self.d = key, BODIES[key]
        if "land" in self.d:
            self.land = sb.Land(*self.d["land"])
            self.sphere = None
            self.aspect = (self.land.img.height - 80) / (self.land.img.width - 80)
        else:
            self.sphere = sb.Sphere(self.d["tex"])
            self.land = None
            self.aspect = 1.0
            self.halo = sb.glow(2 * sb.R, (255, 170, 40), 0.7) if key == "sun" else \
                sb.glow(2 * sb.R, (120, 190, 255), 0.35, 1.12) if key == "earth" else None

    def picture(self, w, rot):
        """The thing drawn w pixels wide (its halo, if any, around it)."""
        if self.land is not None:
            k = w / self.land.body_w
            return scaled(self.land.img, k)
        k = w / (2 * sb.R)
        img = self.sphere.frame(rot)
        if self.halo is not None:
            out = self.halo.copy()
            out.alpha_composite(img, ((out.width - img.width) // 2, (out.height - img.height) // 2))
            img = out
        return img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS)

    def icon(self, size=64):
        if "icon" in self.d:
            return emoji(self.d["icon"], size)
        if self.land is not None:                                      # Texas: a little flag
            fl = sb.texas_flag(int(size * 1.4), size).convert("RGBA")
            m = Image.new("L", fl.size)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, fl.width - 1, fl.height - 1), 8, fill=255)
            fl.putalpha(m)
            return fl
        return self.sphere.frame(0.0).resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------- background
def space_bg(top, bot, neb, seed):
    a = np.linspace(0, 1, H)[:, None]
    col = np.array(top, float)[None, :] * (1 - a) + np.array(bot, float)[None, :] * a
    img = np.repeat(col[:, None, :], W, 1)
    yy, xx = np.mgrid[0:H, 0:W]
    rr = random.Random(seed)
    for _ in range(3):
        cx, cy, sx, sy = rr.uniform(0, W), rr.uniform(300, 1700), rr.uniform(260, 520), rr.uniform(200, 420)
        g = np.exp(-(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2))[..., None]
        img = img + (np.array(neb, float) - img) * 0.32 * g
    glow = np.exp(-(((xx - W / 2) / 600) ** 2 + ((yy - OBJ_Y) / 700) ** 2))[..., None]
    img = img + (255 - img) * 0.07 * glow
    return Image.fromarray(img.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")


def star_layers():
    rr = random.Random(5)
    out = []
    for n in (170, 90):
        lay = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(lay)
        for _ in range(n):
            x, y, s = rr.uniform(0, W), rr.uniform(0, H), rr.choice((1.2, 1.6, 2.2, 3.0))
            c = rr.choice(((255, 255, 255), (200, 220, 255), (255, 240, 210)))
            d.ellipse((x - s, y - s, x + s, y + s), fill=c + (rr.randint(140, 255),))
            if s >= 3.0:
                d.line((x - 3 * s, y, x + 3 * s, y), fill=c + (120,), width=1)
                d.line((x, y - 3 * s, x, y + 3 * s), fill=c + (120,), width=1)
        out.append(lay)
    return out


def make_floaters():
    rr = random.Random(9)
    marks = "🪐🌙⭐☄️🚀🛸🌟✨🪐⭐🚀🌙✨☄️🛸🌟"
    out = []
    for k in range(16):
        ch = marks[k]
        pic = scaled(emoji(ch, 70), rr.uniform(0.7, 1.2)).rotate(rr.uniform(-35, 35), Image.BICUBIC, expand=True)
        out.append((pic, rr.uniform(60, W - 60), rr.uniform(0, H + 200), rr.uniform(20, 46), rr.uniform(0, 6)))
    return out


def shooting_star(im, T):
    k = int(T / 2.7)
    u = T - k * 2.7
    if u > 0.5:
        return
    rr = random.Random(k * 31 + 7)
    x0, y0 = rr.uniform(100, W - 100), rr.uniform(120, 900)
    dx, dy = rr.choice((-1, 1)) * 900, 520
    p = u / 0.5
    x1, y1 = x0 + dx * p, y0 + dy * p
    x2, y2 = x0 + dx * max(0, p - 0.25), y0 + dy * max(0, p - 0.25)
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    a = int(220 * math.sin(math.pi * p))
    d.line((x2, y2, x1, y1), fill=(255, 255, 255, a // 2), width=5)
    d.ellipse((x1 - 5, y1 - 5, x1 + 5, y1 + 5), fill=(255, 255, 255, a))
    im.alpha_composite(lay)


# ---------------------------------------------------------------- cards and buttons
def question_card():
    a = join(rtext("WHICH IS", 66, stroke=7), rtext("WIDER?", 92, fill=GOLD, stroke=9), emoji("🪐", 84), gap=14)
    b = join(emoji("📏", 34), rtext("measured straight across", 36, fill=(215, 225, 250), stroke=4), gap=8)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 22, 46, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 8 + a.height / 2)
    paste_center(card, b, card.width / 2, 8 + a.height + b.height / 2)
    return mx.fit(card, 960)


_PILL = {}


def km_pill(text, col, size=44, em="📏"):
    key = (text, col, size, em)
    if key not in _PILL:
        body = join(emoji(em, size - 2), rtext(f"{text} KM", size, stroke=5), gap=8)
        card = rounded_card(body.width + 34, body.height + 12, (body.height + 12) // 2, col + (248,),
                            outline=(255, 255, 255, 255), width=4)
        paste_center(card, body, card.width / 2, card.height / 2)
        _PILL[key] = card
    return _PILL[key]


def thing_button(th, col, mark=None):
    w, h = 470, 128
    ep = th.icon(62)
    room = w - 60 - ep.width - (66 if mark else 0)
    size = 52
    while rfont(size).getlength(th.d["name"]) > room and size > 26:
        size -= 2
    txt = rtext(th.d["name"], size, stroke=6)
    sub = rtext(th.d["sub"], 32, fill=(240, 244, 255), stroke=4)
    while sub.width > room and sub.height > 20:
        sub = scaled(sub, 0.95)
    col_ = Image.new("RGBA", (max(txt.width, sub.width), txt.height + sub.height - 10))
    col_.alpha_composite(txt, ((col_.width - txt.width) // 2, 0))
    col_.alpha_composite(sub, ((col_.width - sub.width) // 2, txt.height - 10))
    parts = ([emoji(mark, 54)] if mark else []) + [ep, col_]
    body = join(*parts, gap=12)
    card = rounded_card(w, h, 34, col + (255,), outline=(255, 255, 255, 255), width=6)
    paste_center(card, body, w / 2, h / 2)
    out = Image.new("RGBA", (w + 30, h + 34))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((15, 24, 15 + w, 24 + h), 34, fill=(0, 0, 20, 150))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    out.alpha_composite(card, (15, 10))
    return out


def bead_row(n, step, ss=8):
    """n little blue Earths in a row, step pixels apart (true size)."""
    w, h = int(n * step + 4), int(step + 6)
    im = Image.new("RGBA", (w * ss, h * ss))
    d = ImageDraw.Draw(im)
    r = step * 0.46 * ss
    for k in range(n):
        cx, cy = (2 + step * (k + 0.5)) * ss, h / 2 * ss
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(70, 165, 255, 255), outline=(16, 30, 90, 255), width=ss // 2)
    return im.resize((w, h), Image.LANCZOS)


def grey(pic):
    a = pic.getchannel("A")
    out = pic.convert("L").convert("RGBA")
    out.putalpha(a)
    return out


class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.r = idx, ui, r["tier"], r
        tier = r["tier"]
        a, b = ui["things"][r["a"]], ui["things"][r["b"]]
        win, lose = (a, b) if a.d["km"] > b.d["km"] else (b, a)
        assert win.d["km"] >= MIN_MARGIN * lose.d["km"], f"{a.key} vs {b.key} is too close to call"
        self.win, self.lose = win, lose
        self.opts = [a, b]
        self.ans = 0 if win is a else 1
        self.wj = self.ans
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        sa = a.d["say"]
        line = f"{sa[0].upper() + sa[1:]}, or {b.d['say']}?"
        if self.first:
            line = f"{HOOK_LINE} Which is wider? {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.6)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        self.ratio = lose.d["km"] / win.d["km"]
        self.tiny = BIG_W * self.ratio < 20                  # too small to slide on top: line them up across instead
        self.big = HUGE_W if self.tiny else BIG_W
        if self.tiny:
            self.n_across = round(1 / self.ratio)
            self.mini = bead_row(1, self.big / self.n_across)
            self.rows, self.mini_pills = {}, {}
        self.btn = [thing_button(o, OPT_COLS[j]) for j, o in enumerate(self.opts)]
        self.btn_ok = thing_button(win, rc.YES_COL, "✅")
        self.btn_off = grey(thing_button(lose, rc.OFF_COL))
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(r["sticker"], 130)
        self.crown = emoji("👑", 112)
        self.card = ui["card"]
        self.tcol, e = TIERS[tier]
        self.count = rtext(f"{idx}/{N}", 46, fill=GOLD if self.danger else (255, 255, 255), stroke=5)
        self.tag = rounded_card(int(rfont(30).getlength(tier)) + 44, 48, 24, self.tcol + (255,), outline=INK + (255,),
                                width=3)
        ImageDraw.Draw(self.tag).text((self.tag.width / 2, 25), tier, font=rfont(30), fill=INK, anchor="mm")
        self.level_up = tier != prev_tier and idx > 1
        self.banner = None
        if self.level_up:
            self.banner = join(rtext("ONLY 1% KNOW THIS" if tier == "IMPOSSIBLE" else f"{tier}!",
                                     72 if tier == "IMPOSSIBLE" else 92, fill=self.tcol, stroke=9), emoji(e, 90))
            self.sounds += [(0.0, mq.sfx_glitch(), 0.9), (0.02, mq.sfx_boom(), 0.6), (0.05, mq.sfx_levelup(), 0.6)]
        self.opener = mx.fit(join(rtext(f"ONLY 1% GET #{N}", 88, fill=PINK, stroke=9), emoji("💀", 90)), 960) \
            if self.first else None
        self.nums = {k: rtext(str(k), 170, fill=PINK if k == 1 else (255, 255, 255), stroke=14) for k in (1, 2, 3)}
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        self.show_at = -2.0 if self.first else self.fly * 0.4        # round 1: all there on frame one
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        # sounds
        if not self.first:
            self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.8), (self.show_at + 0.05, mv.sfx_pop(), 0.8),
                            (self.show_at + 0.15, mv.sfx_pop(), 0.7), (self.show_at + 0.3, mq.sfx_pling(), 0.4)]
        for at in self.btn_at:
            self.sounds.append((at + 0.1, mv.sfx_click(), 0.45))
        for j, bb in enumerate(self.count_beats):
            self.sounds += [(bb * B, mq.sfx_tock(high=j == 2), 1.0), (bb * B, mv.sfx_click(), 0.5)]
            if self.danger:
                self.sounds.append((bb * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds.append((self.count_beats[-1] * B, mq.sfx_boom(), 0.6))
        self.sounds.append((self.reveal - 1.2 * B, mv.sfx_riser(1.2 * B), 0.6))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, mv.sfx_ding(), 0.8), (rv0 + 0.02, mq.sfx_glitch(), 0.5),
                        (rv0 + 0.05, mv.sfx_whoosh(0.55), 0.7)]
        k, tk = 0, COUNT[0] + 0.04
        while tk < COUNT[1] - 0.03:                                  # the kilometres ticking up
            self.sounds.append((rv0 + tk, mv.sfx_tick(high=k % 2 == 0), 0.35))
            k, tk = k + 1, tk + 0.075
        if self.tiny:
            k, tk = 0, SLIDE[0]
            while tk < SLIDE[1]:
                self.sounds.append((rv0 + tk, mv.sfx_tick(high=k % 2 == 1), 0.4))
                k, tk = k + 1, tk + 0.04
            self.sounds.append((rv0 + SLIDE[1], mv.sfx_pop(), 0.8))
        else:
            self.sounds += [(rv0 + SLIDE[0], mv.sfx_whoosh(0.4), 0.7), (rv0 + SLIDE[1], mv.sfx_pop(), 0.8)]
        self.sounds += [
                        (rv0 + T_DONE, mq.sfx_pling(), 0.7), (rv0 + T_DONE + 0.02, mv.sfx_ding(), 0.6),
                        (rv0 + T_DONE + 0.2, mv.sfx_click(), 0.8)]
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
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1250, -400), rr.randint(12, 24), rr.choice(CONF_COLS),
                      rr.uniform(0, 3)) for _ in range(60)]

    # ---- sizes and places ----
    def width(self, o, rv):
        if rv <= 0:
            return PRE_W
        tgt = self.big * o.d["km"] / self.win.d["km"]
        k = ease_out_back(clamp((rv - GROW[0]) / (GROW[1] - GROW[0])), 1.3)
        return max(1.5, PRE_W + (tgt - PRE_W) * k)

    def place_x(self, j, rv):
        o = self.opts[j]
        if self.tiny:                                        # both move apart to make room
            home = HUGE_X[0] if o is self.win else HUGE_X[1]
            return BTN_X[j] + (home - BTN_X[j]) * ease_in_out(clamp((rv - GROW[0]) / (GROW[1] - GROW[0])))
        if o is self.win or rv <= SLIDE[0]:
            return BTN_X[j]
        k = ease_in_out(clamp((rv - SLIDE[0]) / (SLIDE[1] - SLIDE[0])))
        return BTN_X[j] + (BTN_X[self.wj] - BTN_X[j]) * k

    def background(self, t):
        ui = self.ui
        T = self.t0 + t
        k = 1.0 if self.first else ease_in_out(clamp(t / self.fly))
        cur = ui["grads"][self.idx - 1]
        im = cur.copy() if k >= 1 else Image.blend(ui["grads"][self.idx - 2], cur, k)
        ang = 6 * T + 45 * self.idx + 180 * (k - 1)
        kc.draw_rays(im, ang, 9 + (5 * beat_pulse(T) if 0 < t - self.fly and t < self.reveal else 0), cy=OBJ_Y)
        im.alpha_composite(ui["stars"][0])
        tw = ui["stars"][1].copy()
        tw.putalpha(tw.getchannel("A").point(lambda v, s=0.5 + 0.5 * math.sin(T * 2.7): int(v * s)))
        im.alpha_composite(tw)
        shooting_star(im, T)
        kc.draw_paws(im, ui["floaters"], T)
        if not self.first:
            blur = math.sin(math.pi * clamp(t / self.fly)) * 0.9
            im = mm.zoom_blur(im, blur)
            im = rgb_split(im, 22 * blur)
        return im

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        im = self.background(t)
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, (W / 2, OBJ_Y)))
        out_k = 1.0
        if not self.last:
            out_k = 1 - ease_in_cubic(clamp((t - (self.dur - 0.3)) / 0.25))
        done = rv > T_DONE
        wx = self.place_x(self.wj, max(rv, 0))
        # the winner's sunburst
        if done:
            kb = clamp((rv - T_DONE) / 0.3) * out_k
            if kb > 0.01:
                paste_center(im, ui["burst_big"].rotate(rv * 30, Image.BICUBIC), wx, OBJ_Y, 0.5 * kb)
        # the two things: the winner first, so the smaller one lands on top of it
        order = sorted(range(2), key=lambda j: self.opts[j] is not self.win)
        crown_at = None
        for j in order:
            o = self.opts[j]
            is_win = o is self.win
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j) / 0.32), 1.8)
            ki *= out_k
            if ki <= 0.01:
                continue
            w = self.width(o, rv) * clamp(ki, 0, 1.2)
            if rv <= 0:
                for jj, bb in enumerate(self.count_beats):
                    tb = t - bb * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        w *= 1 + 0.08 * (1 - ease_out_cubic(tb / 0.3))
            elif is_win and done:
                w *= 1 + 0.025 * beat_pulse(T)
            x = self.place_x(j, rv)
            bob = 10 * math.sin(T * 1.9 + j * math.pi) if rv <= 0 else 0
            y = OBJ_Y + bob
            pic = o.picture(w, -0.025 * (t - self.reveal) if o.key != "sun" else -0.008 * t)
            if rv <= 0 and o.land is not None:
                pic = pic.rotate(4 * math.sin(T * 1.3 + j), Image.BICUBIC, expand=True)
            al = 1.0
            if not is_win and rv > SLIDE[0] and not self.tiny:
                al = 1 - 0.15 * clamp((rv - SLIDE[0]) / 0.3)
            paste_center(im, pic, x, y, al)
            if not is_win and rv > SLIDE[0] - 0.1 and not self.tiny:   # an outline on the smaller one
                ka = clamp((rv - SLIDE[0] + 0.1) / 0.2) * out_k
                if o.sphere is not None and w > 6:
                    cap.ring(im, x, y, w / 2 + 2, (255, 255, 255), 230 * ka, 5, 1.0)
            if not is_win and w < 40 and rv > 0.25:                  # too small to see: circle it
                ka = clamp((rv - 0.25) / 0.15) * out_k
                cap.ring(im, x, y, 34 + 5 * beat_pulse(T), GOLD, 255 * ka, 7, 1.0)
                if self.tiny:
                    paste_center(im, self.mini, x, y)
            if is_win:
                crown_at = (x + w * 0.38, y - w * 0.33) if self.tiny else (x, y - w * o.aspect / 2 - 28)
        if self.tiny and rv > SLIDE[0]:                              # the smaller one, lined up across the bigger one
            n = int(round(self.n_across * ease_in_out(clamp((rv - SLIDE[0]) / (SLIDE[1] - SLIDE[0])))))
            if n > 0:
                if n not in self.rows:
                    self.rows[n] = bead_row(n, self.big / self.n_across)
                row = self.rows[n]
                im.alpha_composite(row, (int(wx - self.big / 2 - 2), int(OBJ_Y - row.height / 2)))
                if n not in self.mini_pills:
                    body = join(emoji(self.r.get("row_emoji", "🌍"), 46), rtext(f"x{n}", 52, stroke=6), gap=6)
                    pl = rounded_card(body.width + 30, body.height + 8, (body.height + 8) // 2, INK + (235,),
                                      outline=(255, 255, 255, 255), width=4)
                    paste_center(pl, body, pl.width / 2, pl.height / 2)
                    self.mini_pills[n] = pl
                pk = ease_out_back(clamp((rv - SLIDE[0]) / 0.2), 2.0) * out_k
                paste_center(im, scaled(self.mini_pills[n], pk), wx, OBJ_Y + 96)
        # the winner's crown and rings
        if done and crown_at is not None:
            kc_ = ease_out_back(clamp((rv - T_DONE - 0.05) / 0.3), 2.0) * out_k
            if kc_ > 0.01:
                cx, cy = crown_at
                cy -= 160 * (1 - clamp((rv - T_DONE - 0.05) / 0.25))
                tilt = -40 if self.tiny else -10
                cr = scaled(self.crown, kc_ * (1 + 0.05 * beat_pulse(T))).rotate(tilt + 4 * math.sin(rv * 5),
                                                                                  Image.BICUBIC, expand=True)
                paste_center(im, cr, cx, cy)
            for m in range(3):
                kr = clamp((rv - T_DONE - m * 0.08) / 0.5)
                if 0 < kr < 1:
                    cap.ring(im, wx, OBJ_Y, self.big / 2 + 20 + 200 * ease_out_cubic(kr),
                             (255, 255, 255) if m == 0 else GOLD, 255 * (1 - kr), 10 - 2 * m, 1.0)
        # VS badge
        if rv <= 0:
            kv = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.2) / 0.3), 2.0)
            if kv > 0.01:
                paste_center(im, scaled(ui["vs"], kv * (1 + 0.05 * beat_pulse(T))), W / 2, OBJ_Y)
        # the km pills, one over each button
        for j, o in enumerate(self.opts):
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j) / 0.32), 1.8)
            ki *= out_k
            if ki <= 0.01:
                continue
            is_win = o is self.win
            if rv <= 0:
                pill = km_pill("???", OPT_COLS[j], em="❓")
            elif rv < COUNT[1]:
                v = o.d["km"] * ease_out_cubic(clamp((rv - COUNT[0]) / (COUNT[1] - COUNT[0])))
                pill = km_pill(f"{int(v):,}", OPT_COLS[j])
            elif done:
                pill = km_pill(o.d["shown"], GREEN, 46, em="👑") if is_win else km_pill(o.d["shown"], OFF_COL, 40)
            else:
                pill = km_pill(o.d["shown"], OPT_COLS[j])
            ps = clamp(ki, 0, 1.3) * (1 + 0.03 * beat_pulse(T))
            if done:
                ts = rv - T_DONE
                if 0 <= ts < 0.3:
                    ps *= 1 + 0.25 * (1 - ease_out_cubic(ts / 0.3))
            paste_center(im, mx.fit(scaled(pill, ps), 500), BTN_X[j], PILL_Y)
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
        kq = 1.0 if self.first else ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if card and kq > 0.01:
            paste_center(im, scaled(self.card, kq * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_CY)
        cta_on = self.cta and rv > self.cta_at
        for j in range(2):
            gx = BTN_X[j]
            kin = 1.0 if self.first else ease_out_back(clamp((t - self.btn_at[j]) / 0.3), 1.8)
            if kin <= 0.01:
                continue
            if rv <= 0:
                s = kin
                for jj, bb in enumerate(self.count_beats):
                    tb = t - bb * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        s *= 1 + 0.08 * (1 - ease_out_cubic(tb / 0.3))
                paste_center(im, scaled(self.btn[j], s), gx, BTN_Y)
            elif j == self.ans:
                k2 = ease_out_cubic(clamp(rv / 0.3))
                px = gx + (W / 2 - gx) * k2
                s = 1 + 0.18 * ease_out_back(clamp(rv / 0.3), 2.0) + 0.02 * beat_pulse(T)
                bs = ui["burst"].rotate(rv * 50, Image.BICUBIC)
                paste_center(im, scaled(bs, 0.9), px, BTN_Y, 0.85 * clamp(rv / 0.15) * out_k)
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
                         COUNT_Y, a)
        for j, bb in enumerate(self.count_beats):
            tb = t - bb * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, COUNT_Y,
                             a * 0.9)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.12 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if rv > 0:
            tc = rv - 0.3
            if tc > 0:                                       # confetti from the button
                d = ImageDraw.Draw(im)
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = W / 2 + vx * tc, BTN_Y - 60 + vy * tc + 2400 * tc * tc
                    if py < H:
                        w2 = sz * abs(math.cos(spin + tc * 9))
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=INK + (255,))
            sk = ease_out_back((rv - T_FACT - 0.2) / 0.25, 2.2)
            if sk > 0.01:
                paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                             962, BTN_Y - 24)
            fk = ease_out_back((rv - T_FACT) / 0.3)
            if fk > 0.01 and not cta_on:
                paste_center(im, scaled(self.fact, fk), W / 2, FACT_Y)
            fl = 1 - clamp(rv / 0.14)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(190 * fl))))
            im = shake(im, 28 * (1 - rv / 0.35) if rv < 0.35 else 0, t)
            if rv < 0.18:
                im = rgb_split(im, 16 * (1 - rv / 0.18))
            td = rv - T_DONE
            if 0 <= td < 0.2:
                im = shake(im, 14 * (1 - td / 0.2), t)
        else:
            for bb in self.count_beats:
                tb = t - bb * B
                if 0 <= tb < 0.15:
                    im = shake(im, 14 * (1 - tb / 0.15), t)
                    im = rgb_split(im, 10 * (1 - tb / 0.15))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 30, 60, int(90 * (1 - tb / 0.2)))))
        if cta_on:
            ct = rv - self.cta_at
            k3 = ease_out_back(ct / 0.3, 2.0) * (1 - ease_in_cubic(clamp((t - (self.dur - 0.45)) / 0.25)))
            if k3 > 0.01:
                cc_ = self.cta_card.copy()
                tap = 1 - 0.18 * math.sin(math.pi * clamp((ct - 0.45) / 0.2))
                th = scaled(self.thumb, tap * (1 + 0.08 * beat_pulse(T))).rotate(10 * math.sin(ct * 7), Image.BICUBIC,
                                                                                 expand=True)
                paste_center(cc_, th, 98, 98)
                paste_center(im, scaled(cc_, k3 * (1 + 0.025 * beat_pulse(T))).rotate(-2, Image.BICUBIC,
                                                                                     expand=True), W / 2, CTA_Y)
        if self.level_up and t < 0.35:
            im = glitch(im, 1 - t / 0.35, int(t * 30) + self.idx * 7)
        out = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if out > 0 and not self.last:
            im = rgb_split(im, 20 * out)
        return im


def build(voice="am_adam"):
    import make_owner_quiz as ow
    tts = ow.OwnerTTS(voice, "en-us") if voice != "none" else None
    keys = sorted({k for r in ROUNDS for k in (r["a"], r["b"])})
    ui = {"grads": [space_bg(*p, seed=i) for i, p in enumerate(PALETTES)], "stars": star_layers(),
          "floaters": make_floaters(), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "burst": mq.sunburst(620, GREEN), "burst_big": mq.sunburst(760, GOLD), "card": question_card(),
          "vs": kc.vs_badge(), "things": {k: Thing(k) for k in keys}}
    rounds, prev = [], ROUNDS[0]["tier"]
    for i, r in enumerate(ROUNDS, 1):
        sc = Round(i, r, prev, ui, tts)
        rounds.append(sc)
        prev = r["tier"]
    starts, t = [], 0.0
    for sc in rounds:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return rounds, starts, t, ui


def make_cover(scenes, ui, path):
    global PRE_W
    r = scenes[2]                                            # Australia or the Moon?
    PRE_W = 400                                              # bigger things on the cover
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(rtext("WHICH IS", 110, stroke=11), rtext("WIDER?", 140, fill=GOLD, stroke=13),
                                 gap=18), 1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 380)
    paste_center(im, mx.fit(join(emoji("🪐", 80), rtext("SPACE EDITION", 84, fill=CYAN, stroke=9), emoji("🚀", 80),
                                 gap=12), 900).rotate(-3, Image.BICUBIC, expand=True), W / 2, 560)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_space_wider_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--stills-dir", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    scenes, starts, total, ui = build(a.voice)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {sc.win.key} {sc.win.d['shown']} km "
              f"beats {sc.lose.key} {sc.lose.d['shown']} km ({1 / sc.ratio:.2f}x; the smaller one "
              f"{sc.big * sc.ratio:.0f}px)  (button {sc.ans + 1})")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "space_wider_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"sw_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_space_wider")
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
