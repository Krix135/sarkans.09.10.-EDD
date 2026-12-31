#!/usr/bin/env python3
""""WHICH HAS MORE CALORIES?" Short (1080x1920): 7 food duels. No intro, no ending.

Each round two foods (with the portion written under each name) stand on two equal bars that say "??? KCAL".
The narrator names them, a 3-2-1 runs on the beat, and on the drop both bars race up while their calories count up
with them. The lighter food stops first, the winner keeps climbing to the top and catches fire, the other greys out,
the right button flies to the middle and the other falls. EASY -> IMPOSSIBLE: pizza slice v apple, fries v
watermelon, avocado v ice cream, banana v cookie, spoon of olive oil v egg, big muffin v chocolate bar, large
smoothie v doughnut. Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3.
Engine from make_animal_lifespan_quiz.py.

Calories are typical values for the portion shown (USDA figures where there is one: apple 95, banana 105, egg 72,
olive oil 119 per tablespoon, watermelon wedge 86, vanilla ice cream half cup 137, medium avocado about 240, large
cheese pizza slice 285, chocolate sandwich cookie about 53). Values that depend on the shop or brand are shown with
a "~": medium fries ~350 (320-380 at the big chains), a chocolate bar ~210, a glazed doughnut ~240 (190-270), a
coffee-shop blueberry muffin ~460 (Harvard Nutrition Source: 467), a large (24 oz) fruit smoothie ~450 (about
300-600). The script stops if a duel is closer than 1.5x, so a different brand or size will not flip an answer.

    python3 make_calorie_quiz.py
    python3 make_calorie_quiz.py --stills 1,4.5,9
    python3 make_calorie_quiz.py --check
    python3 make_calorie_quiz.py --cover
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
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402

import make_capital_quiz as cap  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_mixup_quiz as mx  # noqa: E402
import make_real_capital_quiz as rc  # noqa: E402
import make_video as mv  # noqa: E402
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
CONF_COLS = [(255, 70, 150), (255, 214, 60), (70, 225, 255), (120, 255, 140), (255, 140, 40), (200, 120, 255),
             (255, 255, 255)]
MIN_MARGIN = 1.5
BASE_Y = 1350                     # the floor the two bars stand on
BAR_W = 236
H_PRE, H_MIN, H_MAX = 170, 46, 380  # bar heights: before the drop, the race start, the winner at the top
EMO = 188                         # food size
VS_Y = 1045
CARD_CY = 510                     # the question card
COUNT_Y = 775                     # the 3-2-1 and the level-up banner, between the card and the foods
RACE = (0.05, 1.2)                # the bars race up (seconds after the drop)
# background colours per round (top, bottom)
PALETTES = [((255, 120, 60), (150, 20, 60)), ((40, 175, 90), (10, 70, 70)), ((120, 200, 80), (20, 90, 60)),
            ((255, 190, 40), (180, 60, 20)), ((150, 170, 40), (50, 70, 20)), ((90, 120, 235), (40, 20, 110)),
            ((245, 75, 155), (74, 20, 128))]

# the two foods: (name, emoji, kcal for the bar, kcal as shown, spoken name, portion on screen); tier, fact, fact
# emoji, spoken answer, sticker. The answer is whichever has more calories.
ROUNDS = [
    dict(a=("PIZZA", "🍕", 285, "285", "a slice of pizza", "1 slice"),
         b=("APPLE", "🍎", 95, "95", "an apple", "1 apple"),
         tier="EASY", fact="an apple is about 85% water", femoji="🍎",
         said="The pizza! Three times more!", sticker="😋"),
    dict(a=("FRIES", "🍟", 350, "~350", "medium fries", "medium fries"),
         b=("WATERMELON", "🍉", 86, "86", "watermelon", "1 big slice"),
         tier="EASY", fact="watermelon is about 92% water", femoji="💧",
         said="The fries! Four times more!", sticker="🔥"),
    dict(a=("AVOCADO", "🥑", 240, "240", "a whole avocado", "1 whole"),
         b=("ICE CREAM", "🍨", 137, "137", "a scoop of ice cream", "1 scoop"),
         tier="MEDIUM", fact="avocados are full of (healthy) fat", femoji="🥑",
         said="The avocado! Surprised?", sticker="🤯"),
    dict(a=("BANANA", "🍌", 105, "105", "a banana", "1 banana"),
         b=("COOKIE", "🍪", 53, "53", "a cookie", "1 cookie"),
         tier="MEDIUM", fact="bananas are actually berries", femoji="🍌",
         said="The banana! Twice as much!", sticker="😳"),
    dict(a=("OLIVE OIL", "🫒", 119, "119", "a spoon of olive oil", "1 spoonful"),
         b=("EGG", "🥚", 72, "72", "an egg", "1 egg"),
         tier="HARD", fact="oil is pure fat: 9 calories in every gram", femoji="🫒",
         said="The olive oil! More than a whole egg!", sticker="😱"),
    dict(a=("MUFFIN", "🧁", 460, "~460", "a big muffin", "1 café muffin"),
         b=("CHOCOLATE", "🍫", 210, "~210", "a chocolate bar", "1 bar"),
         tier="INSANE", fact="café muffins are often 2x bigger than homemade", femoji="🧁",
         said="The muffin! More than double!", sticker="💀"),
    dict(a=("SMOOTHIE", "🥤", 450, "~450", "a big smoothie", "large (24 oz)"),
         b=("DOUGHNUT", "🍩", 240, "~240", "a doughnut", "1 glazed"),
         tier="IMPOSSIBLE", fact="a big smoothie can have more sugar than a cola", femoji="🥤",
         said="The smoothie! Almost two doughnuts!", sticker="🏆"),
]
N = len(ROUNDS)
ANS_SIDE = [0, 1, 1, 0, 1, 0, 1]  # left (0) or right (1) button is the answer, mixed
HOOK_LINE = rc.HOOK_LINE


def gradient(top, bot):
    """A vertical colour gradient with a soft light in the middle."""
    a = np.linspace(0, 1, H)[:, None]
    col = np.array(top, float)[None, :] * (1 - a) + np.array(bot, float)[None, :] * a
    img = np.repeat(col[:, None, :], W, 1)
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.exp(-(((xx - W / 2) / 620) ** 2 + ((yy - 1000) / 760) ** 2))[..., None]
    img = img + (255 - img) * 0.22 * glow
    edge = np.clip((np.abs(xx - W / 2) / (W / 2)) ** 3, 0, 1)[..., None] * 0.35
    img = img * (1 - edge)
    return Image.fromarray(img.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")


def draw_rays(im, ang, alpha, n=16, cx=W / 2, cy=1000):
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    r = 2300
    for i in range(n):
        a0 = math.radians(ang) + i * 2 * math.pi / n
        a1 = a0 + math.pi / n
        d.polygon([(cx, cy), (cx + r * math.cos(a0), cy + r * math.sin(a0)),
                   (cx + r * math.cos(a1), cy + r * math.sin(a1))], fill=(255, 255, 255, int(alpha)))
    im.alpha_composite(lay)


def make_paws():
    """Food emoji drifting up the background."""
    rr = random.Random(7)
    foods = "🍕🍔🍩🍟🧁🍪🥑🍎🍌🍫🥤🍉🍦🥨🌭🍓"
    paws = []
    for k in range(16):
        pic = scaled(emoji(foods[k], 70), rr.uniform(0.7, 1.25)).rotate(rr.uniform(-40, 40), Image.BICUBIC,
                                                                         expand=True)
        paws.append((pic, rr.uniform(60, W - 60), rr.uniform(0, H + 200), rr.uniform(26, 60), rr.uniform(0, 6)))
    return paws


def draw_paws(im, paws, T):
    for pic, x0, y0, sp, ph in paws:
        y = (y0 - sp * T) % (H + 200) - 100
        paste_center(im, pic, x0 + 24 * math.sin(T * 0.8 + ph), y, 0.2)


def stripes():
    """Diagonal stripes that slide up the bars."""
    hgt = H_MAX + 200
    im = Image.new("RGBA", (BAR_W, hgt))
    d = ImageDraw.Draw(im)
    for k in range(-BAR_W, hgt + BAR_W, 64):
        d.polygon([(0, k), (BAR_W, k - BAR_W), (BAR_W, k - BAR_W + 26), (0, k + 26)], fill=(255, 255, 255, 46))
    return im


def draw_bar(im, cx, h, col, phase, tex, rim=INK, rim_w=7):
    h = int(round(h))
    if h < 4:
        return
    r = int(min(30, h / 2))
    pad = 30
    lay = Image.new("RGBA", (BAR_W + 2 * pad, h + 2 * pad))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((pad + 10, pad + 14, pad + BAR_W + 10, pad + h + 14), r, fill=(0, 0, 20, 110))
    d.rounded_rectangle((pad, pad, pad + BAR_W, pad + h), r, fill=col + (255,), outline=rim + (255,), width=rim_w)
    ih = h - 2 * rim_w
    if ih > 6:
        off = int(phase) % 64
        st = Image.new("RGBA", lay.size)
        st.paste(tex.crop((0, off, BAR_W, off + h)), (pad, pad))
        mask = Image.new("L", lay.size)
        ImageDraw.Draw(mask).rounded_rectangle((pad + rim_w, pad + rim_w, pad + BAR_W - rim_w, pad + h - rim_w),
                                               max(1, r - rim_w), fill=255)
        st.putalpha(ImageChops.multiply(st.getchannel("A"), mask))
        lay.alpha_composite(st)
    if ih > 40:
        d.rounded_rectangle((pad + rim_w + 14, pad + rim_w + 12, pad + rim_w + 36, pad + h - rim_w - 12), 11,
                            fill=(255, 255, 255, 70))
    im.alpha_composite(lay, (int(cx - BAR_W / 2 - pad), BASE_Y - h - pad))


def food_pic(ch, size):
    """A food emoji; the smoothie is the cup-with-straw emoji filled pink, with a strawberry on it, and the olive oil
    is a spoon with an olive on it."""
    if ch == "🫒":
        sp = emoji("🥄", size).rotate(-20, Image.BICUBIC, expand=True)
        ol = emoji("🫒", int(size * 0.5))
        out = Image.new("RGBA", (sp.width + ol.width // 3, sp.height))
        out.alpha_composite(sp, (0, 0))
        out.alpha_composite(ol, (out.width - ol.width, out.height - ol.height))
        return out.crop(out.getbbox())
    if ch != "🥤":
        return emoji(ch, size)
    a = np.asarray(emoji("🥤", size)).astype(float)
    r, g, b_, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    cup = (b_ > r + 20) & (al > 0)
    lum = (0.3 * r + 0.59 * g + 0.11 * b_) / 255
    for i, c in enumerate((245, 90, 140)):
        a[..., i] = np.where(cup, np.clip(c * (0.45 + 0.75 * lum), 0, 255), a[..., i])
    e = Image.fromarray(a.astype(np.uint8), "RGBA")
    st = emoji("🍓", int(size * 0.46)).rotate(-15, Image.BICUBIC, expand=True)
    out = Image.new("RGBA", (e.width + st.width // 2, e.height))
    out.alpha_composite(e, (0, 0))
    out.alpha_composite(st, (out.width - st.width, out.height - st.height))
    return out


def sticker_pic(ch, size):
    """A food emoji as a sticker: thick white edge, thin dark rim, drop shadow."""
    e = food_pic(ch, size)
    pad = 18
    base = Image.new("RGBA", (e.width + 2 * pad, e.height + 2 * pad))
    base.alpha_composite(e, (pad, pad))
    a = base.getchannel("A").point(lambda v: 255 if v > 80 else 0)
    white = a.filter(ImageFilter.MaxFilter(15))
    ink = white.filter(ImageFilter.MaxFilter(5))
    out = Image.new("RGBA", (base.width + 14, base.height + 16))
    sh = Image.new("RGBA", base.size, (0, 0, 20, 255))
    sh.putalpha(ink.point(lambda v: int(v * 0.45)))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)), (12, 14))
    for m, c in ((ink, INK), (white, (255, 255, 255))):
        layer = Image.new("RGBA", base.size, c + (255,))
        layer.putalpha(m)
        out.alpha_composite(layer)
    out.alpha_composite(base)
    return out


def grey(pic):
    return pic.convert("LA").convert("RGBA")


def question_card():
    a = rtext("WHICH HAS", 62, stroke=7)
    b = join(rtext("MORE CALORIES?", 84, fill=GOLD, stroke=9), emoji("🔥", 76), gap=12)
    c = join(emoji("🍽️", 32), rtext("for the portion shown", 34, fill=(215, 225, 250), stroke=4), gap=8)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + c.height + 14, 46, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 6 + a.height / 2)
    paste_center(card, b, card.width / 2, 4 + a.height + b.height / 2)
    paste_center(card, c, card.width / 2, 2 + a.height + b.height + c.height / 2)
    return mx.fit(card, 940)


def vs_badge():
    t = rtext("VS", 64, fill=GOLD, stroke=8)
    card = rounded_card(t.width + 34, t.width + 34, (t.width + 34) // 2, INK + (245,), outline=GOLD + (255,), width=5)
    paste_center(card, t, card.width / 2, card.height / 2 + 2)
    return card


_PILL = {}


def age_pill(text, col, size=44, em="🔥"):
    """The '🔥 285 KCAL' pill on top of a bar."""
    key = (text, col, size, em)
    if key not in _PILL:
        body = join(emoji(em, size - 2), rtext(f"{text} KCAL", size, stroke=5), gap=8)
        card = rounded_card(body.width + 34, body.height + 12, (body.height + 12) // 2, col + (248,),
                            outline=(255, 255, 255, 255), width=4)
        paste_center(card, body, card.width / 2, card.height / 2)
        _PILL[key] = card
    return _PILL[key]


def food_button(name, em, col, mark=None, portion=""):
    """A food button: emoji, name and, under the name, the portion."""
    w, h = 470, 128
    ep = food_pic(em, 64)
    room = w - 60 - ep.width - (66 if mark else 0)
    size = 52
    while rfont(size).getlength(name) > room and size > 26:
        size -= 2
    txt = rtext(name, size, stroke=6)
    if portion:
        sub = rtext(portion, 34, fill=(240, 244, 255), stroke=4)
        while sub.width > room and sub.height > 20:
            sub = scaled(sub, 0.95)
        col_ = Image.new("RGBA", (max(txt.width, sub.width), txt.height + sub.height - 10))
        col_.alpha_composite(txt, ((col_.width - txt.width) // 2, 0))
        col_.alpha_composite(sub, ((col_.width - sub.width) // 2, txt.height - 10))
        txt = col_
    parts = ([emoji(mark, 54)] if mark else []) + [ep, txt]
    body = join(*parts, gap=12)
    card = rounded_card(w, h, 34, col + (255,), outline=(255, 255, 255, 255), width=6)
    paste_center(card, body, w / 2, h / 2)
    out = Image.new("RGBA", (w + 30, h + 34))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((15, 24, 15 + w, 24 + h), 34, fill=(0, 0, 20, 150))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    out.alpha_composite(card, (15, 10))
    return out


def inv_ease(y):
    lo, hi = 0.0, 1.0
    for _ in range(40):
        m = (lo + hi) / 2
        if ease_in_out(m) < y:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.r = idx, ui, r["tier"], r
        tier = r["tier"]
        a, b = r["a"], r["b"]
        win, lose = (a, b) if a[2] > b[2] else (b, a)
        assert win[2] >= MIN_MARGIN * lose[2], f"{a[0]} vs {b[0]} is too close to call"
        self.win, self.lose = win, lose
        self.ans = ANS_SIDE[idx - 1]                         # which button is right
        self.opts = [win, lose] if self.ans == 0 else [lose, win]
        self.wj = self.ans
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"{self.opts[0][4][0].upper() + self.opts[0][4][1:]}, or {self.opts[1][4]}?"
        if self.first:
            line = f"{HOOK_LINE} Which has more calories? {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.6)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        # the race: both bars climb together, the loser stops at its calories, the winner goes on to the top
        self.ratio = lose[2] / win[2]
        self.t_stop = RACE[0] + (RACE[1] - RACE[0]) * inv_ease(self.ratio)
        self.t_done = RACE[1]
        self.t_fact = RACE[1] + 0.3
        # pictures
        self.pic, self.pic_off = {}, {}
        for o in (a, b):
            s = sticker_pic(o[1], EMO)
            self.pic[o[0]], self.pic_off[o[0]] = s, grey(s)
        self.btn = [food_button(o[0], o[1], OPT_COLS[j], portion=o[5]) for j, o in enumerate(self.opts)]
        ok = self.opts[self.ans]
        self.btn_ok = food_button(ok[0], ok[1], rc.YES_COL, "✅", ok[5])
        lo = self.opts[1 - self.ans]
        self.btn_off = grey(food_button(lo[0], lo[1], rc.OFF_COL, portion=lo[5]))
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(r["sticker"], 130)
        self.crown = emoji("🔥", 112)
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
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, mv.sfx_ding(), 1.0), (rv0 + 0.02, mq.sfx_glitch(), 0.5),
                        (rv0 + 0.05, mv.sfx_whoosh(0.55), 0.7)]
        k, tk = 0, RACE[0] + 0.04
        while tk < RACE[1] - 0.03:                                   # the ages ticking up
            self.sounds.append((rv0 + tk, mv.sfx_tick(high=k % 2 == 0), 0.35))
            k, tk = k + 1, tk + 0.075
        self.sounds += [(rv0 + self.t_stop, mv.sfx_pop(), 0.7), (rv0 + self.t_done, mq.sfx_pling(), 0.7),
                        (rv0 + self.t_done + 0.02, mv.sfx_pop(), 0.9), (rv0 + self.t_done + 0.2, mv.sfx_click(), 0.8)]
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

    # ---- the race ----
    def race(self, o, rv):
        """(bar height, calories shown, stopped?) for food o, rv seconds after the drop."""
        is_win = o is self.win
        if rv <= 0:
            return H_PRE, None, False
        u = ease_in_out(clamp((rv - RACE[0]) / (RACE[1] - RACE[0])))
        own = 1.0 if is_win else self.ratio
        f = min(u, own)
        h_race = H_MIN + (H_MAX - H_MIN) * f
        if rv < 0.12:                                                # the bars dip to the start line first
            h_race = H_PRE + (H_MIN - H_PRE) * ease_out_cubic(rv / 0.12)
        return h_race, f * self.win[2], u >= own

    def background(self, t):
        ui = self.ui
        T = self.t0 + t
        k = 1.0 if self.first else ease_in_out(clamp(t / self.fly))
        cur = ui["grads"][self.idx - 1]
        im = cur.copy() if k >= 1 else Image.blend(ui["grads"][self.idx - 2], cur, k)
        ang = 9 * T + 45 * self.idx + 180 * (k - 1)
        draw_rays(im, ang, 24 + (10 * beat_pulse(T) if 0 < t - self.fly and t < self.reveal else 0))
        draw_paws(im, ui["paws"], T)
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
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, (W / 2, BASE_Y - 260)))
        out_k = 1.0
        if not self.last:
            out_k = 1 - ease_in_cubic(clamp((t - (self.dur - 0.3)) / 0.25))
        done = rv > self.t_done
        wx = BTN_X[self.wj]
        # where each food is
        state = []
        for j, o in enumerate(self.opts):
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j) / 0.3), 1.8)
            ki *= out_k
            h, kcal, stopped = self.race(o, rv)
            sq = 1.0
            if rv <= 0:
                for jj, bb in enumerate(self.count_beats):
                    tb = t - bb * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        sq = 1 + 0.08 * (1 - ease_out_cubic(tb / 0.3))
            state.append((o, ki, h * clamp(ki, 0, 1.2) * sq, kcal, stopped))
        # winner's sunburst
        if done:
            kb = clamp((rv - self.t_done) / 0.3) * out_k
            if kb > 0.01:
                bs = ui["burst_big"].rotate(rv * 30, Image.BICUBIC)
                paste_center(im, bs, wx, BASE_Y - H_MAX - 150, 0.6 * kb)
        # bars
        for j, (o, ki, h, kcal, stopped) in enumerate(state):
            if ki <= 0.01:
                continue
            is_win = o is self.win
            col = OPT_COLS[j]
            rim = INK
            if done:
                kg = clamp((rv - self.t_done) / 0.25)
                if is_win:
                    rim = tuple(int(INK[i] + (GOLD[i] - INK[i]) * kg) for i in range(3))
                else:
                    col = tuple(int(col[i] + (OFF_COL[i] - col[i]) * kg) for i in range(3))
            phase = 0 if (rv > 0 and stopped) else T * (260 if 0 < rv < RACE[1] else 60)
            draw_bar(im, BTN_X[j], h, col, phase, ui["stripes"], rim=rim, rim_w=7 if not (done and is_win) else 9)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((110, BASE_Y - 6, W - 110, BASE_Y + 16), 11, fill=INK + (240,), outline=(255, 255, 255, 255),
                            width=4)
        # pills and foods (the winner last so it sits on top)
        order = sorted(range(2), key=lambda j: self.opts[j] is self.win)
        crown_at = None
        rings_at = None
        for j in order:
            o, ki, h, kcal, stopped = state[j]
            if ki <= 0.01:
                continue
            is_win = o is self.win
            cx = BTN_X[j]
            top = BASE_Y - h
            if kcal is None:
                pill = age_pill("???", OPT_COLS[j], em="❓")
            elif not stopped:
                pill = age_pill(str(int(kcal)), OPT_COLS[j])
            elif is_win:
                pill = age_pill(o[3], GREEN, 50, em="🔥") if done else age_pill(o[3], OPT_COLS[j])
            else:
                pill = age_pill(o[3], OFF_COL, 40, em="🍽️") if done else age_pill(o[3], OPT_COLS[j])
            ps = clamp(ki, 0, 1.3) * (1 + 0.03 * beat_pulse(T))
            if rv > 0 and stopped:
                ts = rv - (self.t_done if is_win else self.t_stop)
                if 0 <= ts < 0.3:
                    ps *= 1 + 0.25 * (1 - ease_out_cubic(ts / 0.3))
            pp = scaled(pill, ps)
            # the food stands on the pill
            pic = self.pic[o[0]]
            if done and not is_win:
                pic = self.pic_off[o[0]]
            bob = 8 * math.sin(T * 3.2 + j * math.pi) if rv <= 0 else 0
            es = clamp(ki, 0, 1.3)
            rot = 0.0
            if rv <= 0:
                for jj, bb in enumerate(self.count_beats):
                    tb = t - bb * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        es *= 1 + 0.1 * (1 - ease_out_cubic(tb / 0.3))
                        rot = 8 * (1 - tb / 0.3) * (1 if j else -1)
            elif is_win:
                es *= 1 + 0.04 * beat_pulse(T)
                if done:
                    rot = 6 * math.sin(rv * 6)
            elif done:
                rot = -10 if j == 0 else 10
            ep = scaled(pic, es)
            if rot:
                ep = ep.rotate(rot, Image.BICUBIC, expand=True)
            ey = top - pill.height / 2 - EMO / 2 - 6 + bob
            a_off = 1.0 if not (done and not is_win) else 1 - 0.25 * clamp((rv - self.t_done) / 0.3)
            paste_center(im, ep, cx, ey, a_off)
            paste_center(im, pp, cx, top, a_off)
            if is_win and done:
                crown_at = (cx, ey - EMO / 2 - 10)
                rings_at = (cx, ey)
        # the winner catches fire, rings around it
        if crown_at is not None:
            kc = ease_out_back(clamp((rv - self.t_done - 0.05) / 0.3), 2.0) * out_k
            if kc > 0.01:
                cx, cy = crown_at
                cy -= 160 * (1 - clamp((rv - self.t_done - 0.05) / 0.25))
                cr = scaled(self.crown, kc * (1 + 0.05 * beat_pulse(T))).rotate(-12 + 4 * math.sin(rv * 5),
                                                                                  Image.BICUBIC, expand=True)
                paste_center(im, cr, cx + 18, cy)
            for m in range(3):
                kr = clamp((rv - self.t_done - m * 0.08) / 0.5)
                if 0 < kr < 1:
                    cap.ring(im, rings_at[0], rings_at[1], 70 + 240 * ease_out_cubic(kr),
                             (255, 255, 255) if m == 0 else GOLD, 255 * (1 - kr), 10 - 2 * m, 1.0)
        # VS badge
        if rv <= 0:
            kv = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.2) / 0.3), 2.0)
            if kv > 0.01:
                paste_center(im, scaled(ui["vs"], kv * (1 + 0.05 * beat_pulse(T))), W / 2, VS_Y)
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
        kc = 1.0 if self.first else ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if card and kc > 0.01:
            paste_center(im, scaled(self.card, kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_CY)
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
                paste_center(im, scaled(bs, 0.9), px, BTN_Y, 0.85 * clamp(rv / 0.15))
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
            sk = ease_out_back((rv - self.t_fact - 0.2) / 0.25, 2.2)
            if sk > 0.01:
                paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                             962, BTN_Y - 24)
            fk = ease_out_back((rv - self.t_fact) / 0.3)
            if fk > 0.01 and not cta_on:
                paste_center(im, scaled(self.fact, fk), W / 2, FACT_Y)
            fl = 1 - clamp(rv / 0.14)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(190 * fl))))
            im = shake(im, 28 * (1 - rv / 0.35) if rv < 0.35 else 0, t)
            if rv < 0.18:
                im = rgb_split(im, 16 * (1 - rv / 0.18))
            td = rv - self.t_done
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
    ui = {"grads": [gradient(*p) for p in PALETTES], "paws": make_paws(), "stripes": stripes(),
          "vig": [mc.red_vignette(i / 10) for i in range(11)], "burst": mq.sunburst(620, GREEN),
          "burst_big": mq.sunburst(620, GOLD), "card": question_card(), "vs": vs_badge()}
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
    r = scenes[-1]                                           # smoothie or doughnut?
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(rtext("WHICH HAS", 124, stroke=12), 1000).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 330)
    paste_center(im, mx.fit(join(rtext("MORE CALORIES?", 112, fill=GOLD, stroke=11), emoji("🔥", 104), gap=12),
                            1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 480)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_calorie_quiz.mp4"))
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
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {sc.win[0]} {sc.win[3]} beats "
              f"{sc.lose[0]} {sc.lose[3]} ({sc.win[2] / sc.lose[2]:.2f}x; loser stops at {sc.t_stop:.2f}s, "
              f"bar {H_MIN + (H_MAX - H_MIN) * sc.ratio:.0f}px)  (button {sc.ans + 1})")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "calorie_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"kc_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_calorie")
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
