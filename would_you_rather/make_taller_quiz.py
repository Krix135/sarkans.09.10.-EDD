#!/usr/bin/env python3
""""WHICH IS TALLER?" Short (1080x1920): 7 duels between famous landmarks.

Each round two landmarks stand side by side on the ground at the same height. The narrator names them and a 3-2-1
runs on the beat. On the drop both grow or shrink to their true heights (same scale) while the metres count up, then a
dashed line runs across from the top of the shorter one and a bracket shows how much taller the winner is. The winner
gets a crown, the right button flies to the middle and the other falls. Frame one is round 1 with the hook
"ONLY 1% GET #7"; one like call-out after round 3. Engine from make_space_wider_quiz.py.

Heights to the very top: Burj Khalifa 828 m, Eiffel Tower 330 m (with its antenna, since 2022), Empire State Building
443 m (to the tip), Statue of Liberty 93 m (ground to torch, NPS), Elizabeth Tower ("Big Ben") 96 m (UK Parliament),
Great Pyramid 138.5 m today, Colosseum 48 m, Leaning Tower of Pisa 56 m, Gateway Arch 192 m (630 ft, NPS),
Washington Monument 169 m (555 ft, NPS), Christ the Redeemer 38 m (30 m statue on an 8 m base), Arc de Triomphe 50 m,
The Shard 310 m. The drawings (landmarks.py) keep each landmark's real width-to-height shape. The script stops if a
duel is closer than 5%.

    python3 make_taller_quiz.py
    python3 make_taller_quiz.py --stills 1,4.5,9
    python3 make_taller_quiz.py --check
    python3 make_taller_quiz.py --cover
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

import landmarks as lmk  # noqa: E402
import make_calorie_quiz as kc  # noqa: E402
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
CONF_COLS = kc.CONF_COLS
MIN_MARGIN = 1.05
CARD_CY = 440                     # the question card
COUNT_Y = 700                     # the 3-2-1 and the level-up banner
GROUND_Y = 1290                   # where the landmarks stand
PRE_H, BIG_H = 470, 650           # their height before the drop, and the taller one's height after it
GAP = 40                          # space kept between the two
PILL_Y = 1346                     # the "??? M" pills
GROW = (0.0, 0.55)                # after the drop: both go to their true heights
COUNT = (0.05, 0.8)               # the metres count up
LINE = (0.85, 1.25)               # the dashed line and the bracket
T_DONE, T_FACT = 1.3, 1.6
# per round: sky top, sky at the horizon, ground, sun (x, y) or None for night
PALETTES = [((58, 34, 110), (255, 150, 90), (196, 150, 96), (820, 820)),
            ((40, 110, 210), (170, 214, 250), (120, 126, 138), (180, 560)),
            ((70, 90, 190), (255, 200, 120), (214, 176, 112), (880, 700)),
            ((80, 50, 140), (255, 140, 110), (176, 112, 80), (150, 760)),
            ((30, 100, 200), (150, 205, 250), (96, 150, 76), (900, 560)),
            ((90, 40, 120), (255, 120, 120), (110, 120, 92), (540, 830)),
            ((8, 10, 40), (40, 50, 110), (44, 48, 70), None)]

# name on the button, the line under it, metres, as shown, spoken name, flag
PLACES = {
    "burj": dict(name="BURJ KHALIFA", sub="Dubai", m=828, shown="828", say="Burj Khalifa", icon="🇦🇪"),
    "eiffel": dict(name="EIFFEL TOWER", sub="Paris", m=330, shown="330", say="the Eiffel Tower", icon="🇫🇷"),
    "empire": dict(name="EMPIRE STATE", sub="New York", m=443, shown="443", say="the Empire State",
                   icon="🇺🇸"),
    "liberty": dict(name="STATUE OF LIBERTY", sub="New York", m=93, shown="93", say="the Statue of Liberty",
                    icon="🇺🇸"),
    "bigben": dict(name="BIG BEN", sub="London", m=96, shown="96", say="Big Ben", icon="🇬🇧"),
    "pyramid": dict(name="GREAT PYRAMID", sub="Giza, Egypt", m=138.5, shown="139", say="the Great Pyramid",
                    icon="🇪🇬"),
    "colosseum": dict(name="COLOSSEUM", sub="Rome", m=48, shown="48", say="the Colosseum", icon="🇮🇹"),
    "pisa": dict(name="LEANING TOWER", sub="Pisa, Italy", m=56, shown="56", say="the Tower of Pisa",
                 icon="🇮🇹"),
    "arch": dict(name="GATEWAY ARCH", sub="St. Louis", m=192, shown="192", say="the Gateway Arch", icon="🇺🇸"),
    "washington": dict(name="WASHINGTON MONUMENT", sub="Washington, D.C.", m=169, shown="169",
                       say="the Washington Monument", icon="🇺🇸"),
    "christ": dict(name="CHRIST THE REDEEMER", sub="Rio, Brazil", m=38, shown="38", say="Christ the Redeemer",
                   icon="🇧🇷"),
    "arc": dict(name="ARC DE TRIOMPHE", sub="Paris", m=50, shown="50", say="the Arc de Triomphe", icon="🇫🇷"),
    "shard": dict(name="THE SHARD", sub="London", m=310, shown="310", say="the Shard", icon="🇬🇧"),
}
# left and right button, tier, fact, fact emoji, spoken answer, reaction sticker
ROUNDS = [
    dict(a="burj", b="eiffel", tier="EASY", fact="Burj Khalifa is as tall as 2.5 Eiffel Towers", femoji="🏙️",
         said="Burj Khalifa! Two and a half Eiffel Towers!", sticker="😎"),
    dict(a="liberty", b="empire", tier="EASY", fact="You could stack almost 5 Statues of Liberty", femoji="🗽",
         said="The Empire State, easily!", sticker="🤩"),
    dict(a="bigben", b="pyramid", tier="MEDIUM", fact="It was the tallest thing humans built for 3,800 years",
         femoji="🐪", said="The pyramid! Way taller!", sticker="😮"),
    dict(a="pisa", b="colosseum", tier="MEDIUM", fact="Pisa's tower started leaning while it was being built",
         femoji="🏗️", said="Pisa! Taller than the Colosseum!", sticker="😵"),
    dict(a="washington", b="arch", tier="HARD", fact="The Gateway Arch is as wide as it is tall: 192 m",
         femoji="📐", said="The Arch! Taller than the Monument!", sticker="🤯"),
    dict(a="arc", b="christ", tier="INSANE", fact="Christ is 30 m tall, standing on an 8 m base", femoji="⛰️",
         said="The Arc de Triomphe! Twelve meters taller!", sticker="😱"),
    dict(a="shard", b="eiffel", tier="IMPOSSIBLE", fact="The Eiffel Tower grew 6 m in 2022 with a new antenna",
         femoji="📡", said="The Eiffel Tower! Taller than the Shard!", sticker="🏆"),
]
N = len(ROUNDS)
MOON = (975, 610)
HOOK_LINE = rc.HOOK_LINE
SAY_FIX = {"Arc de Triomphe": "Ark duh Tree-omf"}       # how the narrator should say it


def say(text):
    for k, v in SAY_FIX.items():
        text = text.replace(k, v)
    return text


# ---------------------------------------------------------------- background
def cloud_sprite(seed, w=360):
    rr = random.Random(seed)
    h = int(w * 0.5)
    m = Image.new("L", (w, h))
    d = ImageDraw.Draw(m)
    for _ in range(9):
        cx, cy, r = rr.uniform(0.2, 0.8) * w, rr.uniform(0.45, 0.7) * h, rr.uniform(0.12, 0.22) * w
        d.ellipse((cx - r, cy - r * 0.8, cx + r, cy + r * 0.8), fill=255)
    d.rectangle((0.15 * w, 0.62 * h, 0.85 * w, 0.78 * h), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(6))
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    out.putalpha(m.point(lambda v: int(v * 0.8)))
    shade_ = Image.new("RGBA", (w, h), (200, 210, 235, 0))
    sm = m.crop((0, 0, w, h)).transform((w, h), Image.AFFINE, (1, 0, 0, 0, 1, -12)).point(lambda v: int(v * 0.35))
    shade_.putalpha(sm)
    out.alpha_composite(shade_)
    return out


def sky_bg(top, horizon, ground, sun, seed):
    a = np.linspace(0, 1, GROUND_Y)[:, None] ** 1.3
    sky = np.array(top, float)[None, :] * (1 - a) + np.array(horizon, float)[None, :] * a
    img = np.zeros((H, W, 3))
    img[:GROUND_Y] = sky[:, None, :]
    g = np.linspace(0, 1, H - GROUND_Y)[:, None]
    gr = np.array(shade_c(ground, 1.12), float)[None, :] * (1 - g) + np.array(shade_c(ground, 0.42), float) * g
    img[GROUND_Y:] = gr[:, None, :]
    yy, xx = np.mgrid[0:H, 0:W]
    if sun is not None:
        sx, sy = sun
        glow = np.exp(-(((xx - sx) ** 2 + (yy - sy) ** 2) / (2 * 260 ** 2)))[..., None]
        img = img + (np.array((255, 236, 190), float) - img) * 0.45 * glow * (yy < GROUND_Y)[..., None]
    im = Image.fromarray(img.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(im)
    rr = random.Random(seed)
    if sun is None:                                       # night: stars and the moon
        for _ in range(160):
            x, y, s = rr.uniform(0, W), rr.uniform(0, GROUND_Y - 150), rr.choice((1.2, 1.6, 2.2))
            d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 255, 255, rr.randint(120, 255)))
        mx_, my_ = MOON
        d.ellipse((mx_ - 52, my_ - 52, mx_ + 52, my_ + 52), fill=(246, 242, 220, 255))
        d.ellipse((mx_ - 30, my_ - 62, mx_ + 72, my_ + 40), fill=tuple(int(c) for c in img[my_ - 20, mx_ + 30]) + (255,))
    else:
        sx, sy = sun
        d.ellipse((sx - 62, sy - 62, sx + 62, sy + 62), fill=(255, 244, 205, 255))
    # a far-away city along the horizon
    city = Image.new("RGBA", (W, H))
    cd = ImageDraw.Draw(city)
    col = shade_c(horizon, 0.62) if sun is not None else (30, 34, 70)
    x = -10
    while x < W:
        bw, bh = rr.uniform(26, 70), rr.uniform(30, 150)
        cd.rectangle((x, GROUND_Y - bh, x + bw, GROUND_Y), fill=col + (255,))
        if sun is None:
            for wy in range(int(GROUND_Y - bh + 8), GROUND_Y - 6, 14):
                for wx in range(int(x + 5), int(x + bw - 5), 11):
                    if rr.random() < 0.35:
                        cd.rectangle((wx, wy, wx + 4, wy + 5), fill=(255, 220, 130, 255))
        x += bw + rr.uniform(-8, 6)
    city.putalpha(city.getchannel("A").point(lambda v: int(v * (0.42 if sun is not None else 0.9))))
    im.alpha_composite(city)
    d = ImageDraw.Draw(im)
    d.rectangle((0, GROUND_Y - 2, W, GROUND_Y + 6), fill=shade_c(ground, 1.3) + (255,))
    for k in range(6):
        y = GROUND_Y + 30 + k * k * 18
        d.line((0, y, W, y), fill=shade_c(ground, 0.9 - 0.05 * k) + (120,), width=3)
    return im


def shade_c(col, k):
    return tuple(int(max(0, min(255, c * k))) for c in col)


def make_clouds():
    rr = random.Random(4)
    return [(cloud_sprite(k, int(rr.uniform(260, 420))), rr.uniform(0, W + 400), rr.uniform(330, 980),
             rr.uniform(10, 26), rr.uniform(0.5, 0.95)) for k in range(6)]


def draw_clouds(im, clouds, T, night):
    if night:
        return
    for pic, x0, y, sp, al in clouds:
        x = (x0 + sp * T) % (W + 500) - 420
        paste_center(im, pic, x + pic.width / 2, y, al)


def draw_birds(im, T, night):
    if night:
        return
    d = ImageDraw.Draw(im)
    for k in range(5):
        u = (T * 0.07 + k * 0.17) % 1.6
        if u > 1:
            continue
        x = -60 + u * (W + 120)
        y = 520 + 60 * math.sin(k * 2.1) + 18 * math.sin(T * 1.3 + k)
        f = 8 * math.sin(T * 10 + k)
        s = 12 + 3 * (k % 3)
        d.line((x - s, y - f, x, y, x + s, y - f), fill=(40, 34, 60, 200), width=3)


# ---------------------------------------------------------------- cards and buttons
def question_card():
    a = join(rtext("WHICH IS", 66, stroke=7), rtext("TALLER?", 92, fill=GOLD, stroke=9), emoji("🗼", 84), gap=14)
    b = join(emoji("📏", 34), rtext("measured to the very top", 36, fill=(215, 225, 250), stroke=4), gap=8)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 22, 46, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 8 + a.height / 2)
    paste_center(card, b, card.width / 2, 8 + a.height + b.height / 2)
    return mx.fit(card, 960)


_PILL = {}


def m_pill(text, col, size=44, em="📏"):
    key = (text, col, size, em)
    if key not in _PILL:
        body = join(emoji(em, size - 2), rtext(f"{text} M", size, stroke=5), gap=8)
        card = rounded_card(body.width + 34, body.height + 12, (body.height + 12) // 2, col + (248,),
                            outline=(255, 255, 255, 255), width=4)
        paste_center(card, body, card.width / 2, card.height / 2)
        _PILL[key] = card
    return _PILL[key]


def place_button(p, col, mark=None):
    w, h = 470, 128
    ep = emoji(p["icon"], 58)
    room = w - 56 - ep.width - (66 if mark else 0)
    size = 52
    while rfont(size).getlength(p["name"]) > room and size > 40:
        size -= 2
    if rfont(size).getlength(p["name"]) <= room:
        txt = rtext(p["name"], size, stroke=6)
        sub = rtext(p["sub"], 32, fill=(240, 244, 255), stroke=4)
        while sub.width > room and sub.height > 20:
            sub = scaled(sub, 0.95)
        rows = [(txt, 0), (sub, txt.height - 10)]
    else:                                              # a long name: two lines, no city
        words = p["name"].split()
        cut = min(range(1, len(words)), key=lambda k: max(rfont(40).getlength(" ".join(words[:k])),
                                                          rfont(40).getlength(" ".join(words[k:]))))
        lines = [" ".join(words[:cut]), " ".join(words[cut:])]
        size = 44
        while max(rfont(size).getlength(ln) for ln in lines) > room and size > 26:
            size -= 2
        t1, t2 = (rtext(ln, size, stroke=6) for ln in lines)
        rows = [(t1, 0), (t2, t1.height - 14)]
    col_ = Image.new("RGBA", (max(r_[0].width for r_ in rows), rows[-1][1] + rows[-1][0].height))
    for im_, y_ in rows:
        col_.alpha_composite(im_, ((col_.width - im_.width) // 2, y_))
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


def grey(pic):
    a = pic.getchannel("A")
    out = pic.convert("L").convert("RGBA")
    out.putalpha(a)
    return out


def dashed(im, x0, x1, y, k):
    """A white dashed line with a dark edge from x0 towards x1, drawn k (0..1) of the way."""
    if k <= 0:
        return
    d = ImageDraw.Draw(im)
    xe = x0 + (x1 - x0) * k
    lo, hi = min(x0, xe), max(x0, xe)
    x = lo
    while x < hi:
        x2 = min(hi, x + 24)
        d.line((x, y, x2, y), fill=INK + (255,), width=11)
        x += 38
    x = lo
    while x < hi:
        x2 = min(hi, x + 24)
        d.line((x + 1, y, x2 - 1, y), fill=(255, 255, 255, 255), width=6)
        x += 38


def bracket(im, x, y_lo, y_hi, k):
    """A height bracket at x from y_lo (bottom) up to y_hi, drawn k of the way."""
    if k <= 0:
        return
    d = ImageDraw.Draw(im)
    yt = y_lo + (y_hi - y_lo) * k
    for col, wd in ((INK, 12), (GOLD, 6)):
        d.line((x, y_lo, x, yt), fill=col + (255,), width=wd)
        d.line((x - 14, y_lo, x + 14, y_lo), fill=col + (255,), width=wd)
        if k >= 1:
            d.line((x - 14, y_hi, x + 14, y_hi), fill=col + (255,), width=wd)
    if k < 1:
        for col, r in ((INK, 13), (GOLD, 8)):
            d.ellipse((x - r, yt - r, x + r, yt + r), fill=col + (255,))


class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.r = idx, ui, r["tier"], r
        tier = r["tier"]
        a, b = PLACES[r["a"]], PLACES[r["b"]]
        self.keys = [r["a"], r["b"]]
        self.opts = [a, b]
        self.lms = [ui["lms"][k] for k in self.keys]
        self.ans = 0 if a["m"] > b["m"] else 1
        win, lose = self.opts[self.ans], self.opts[1 - self.ans]
        assert win["m"] >= MIN_MARGIN * lose["m"], f"{r['a']} vs {r['b']} is too close to call"
        self.win, self.lose = win, lose
        self.ratio = lose["m"] / win["m"]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        sa = a["say"]
        line = f"{sa[0].upper() + sa[1:]}, or {b['say']}?"
        if self.first:
            line = f"{HOOK_LINE} Which is taller? {line}"
        v_q = tts.say(say(line), speed=1.2) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.9)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        self.btn = [place_button(o, OPT_COLS[j]) for j, o in enumerate(self.opts)]
        self.btn_ok = place_button(win, rc.YES_COL, "✅")
        self.btn_off = grey(place_button(lose, rc.OFF_COL))
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        diff = round(float(win["shown"]) - float(lose["shown"]))
        self.diff_pill = m_pill(f"+{diff}", INK, 46, em="⬆️")
        self.sticker = emoji(r["sticker"], 130)
        self.crown = emoji("👑", 100)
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
        while tk < COUNT[1] - 0.03:                                  # the metres ticking up
            self.sounds.append((rv0 + tk, mv.sfx_tick(high=k % 2 == 0), 0.35))
            k, tk = k + 1, tk + 0.075
        self.sounds += [(rv0 + LINE[0], mv.sfx_whoosh(0.4), 0.7), (rv0 + LINE[1], mv.sfx_pop(), 0.8),
                        (rv0 + T_DONE, mq.sfx_pling(), 0.7), (rv0 + T_DONE + 0.02, mv.sfx_ding(), 0.6),
                        (rv0 + T_DONE + 0.2, mv.sfx_click(), 0.8)]
        if not self.last:
            self.sounds.append((self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6))
        if tts:
            v_a = tts.say(say(r["said"]), speed=1.12)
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
    def height(self, j, rv):
        if rv <= 0:
            return PRE_H
        tgt = BIG_H * self.opts[j]["m"] / self.win["m"]
        k = ease_out_back(clamp((rv - GROW[0]) / (GROW[1] - GROW[0])), 1.3)
        return max(4.0, PRE_H + (tgt - PRE_H) * k)

    def places(self, hs):
        """Where the two stand (centres), pushed apart if they would overlap."""
        ws = [h * lm.aspect for h, lm in zip(hs, self.lms)]
        xl, xr = BTN_X
        need = ws[0] / 2 + ws[1] / 2 + GAP - (xr - xl)
        if need > 0:
            xl, xr = xl - need / 2, xr + need / 2
        return [xl, xr], ws

    def background(self, t):
        ui = self.ui
        T = self.t0 + t
        k = 1.0 if self.first else ease_in_out(clamp(t / self.fly))
        cur = ui["skies"][self.idx - 1]
        im = cur.copy() if k >= 1 else Image.blend(ui["skies"][self.idx - 2], cur, k)
        night = PALETTES[self.idx - 1][3] is None
        sun = PALETTES[self.idx - 1][3] or MOON
        kc.draw_rays(im, 5 * T + 40 * self.idx, 7 + (4 * beat_pulse(T) if 0 < t - self.fly and t < self.reveal else 0),
                     cx=sun[0], cy=sun[1])
        draw_clouds(im, ui["clouds"], T, night)
        draw_birds(im, T, night)
        if night:
            tw = ui["twinkle"].copy()
            tw.putalpha(tw.getchannel("A").point(lambda v, s=0.5 + 0.5 * math.sin(T * 2.7): int(v * s)))
            im.alpha_composite(tw)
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
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, (W / 2, GROUND_Y - 300)))
        out_k = 1.0
        if not self.last:
            out_k = 1 - ease_in_cubic(clamp((t - (self.dur - 0.3)) / 0.25))
        done = rv > T_DONE
        # sizes, with the pop-in and the bounce on the count beats
        hs = []
        for j in range(2):
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j) / 0.32), 1.8)
            h = self.height(j, rv) * clamp(ki * out_k, 0, 1.2)
            if rv <= 0:
                for jj, bb in enumerate(self.count_beats):
                    tb = t - bb * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        h *= 1 + 0.06 * (1 - ease_out_cubic(tb / 0.3))
            elif j == self.ans and done:
                h *= 1 + 0.015 * beat_pulse(T)
            hs.append(h)
        xs, ws = self.places([max(h, 1) for h in hs])
        wj = self.ans
        # the winner's sunburst
        if done:
            kb = clamp((rv - T_DONE) / 0.3) * out_k
            if kb > 0.01:
                cy = GROUND_Y - hs[wj] * 0.55
                paste_center(im, ui["burst_big"].rotate(rv * 30, Image.BICUBIC), xs[wj], cy, 0.45 * kb)
        tops = []
        for j in range(2):
            lm = self.lms[j]
            if hs[j] < 4:
                tops.append(None)
                continue
            st, pad = lm.sticker(hs[j])
            x0 = xs[j] - ws[j] / 2
            bl, br = lm.extent(0, 0.04)                               # a soft shadow on the ground
            bw = (br - bl) * ws[j] + 30
            paste_center(im, ui["blob"].resize((max(4, int(bw)), 34)), x0 + (bl + br) / 2 * ws[j], GROUND_Y + 4)
            pic = st if not (done and j != wj) else ui["dim"](st)
            im.alpha_composite(pic, (int(x0 - pad), int(GROUND_Y - hs[j] - pad)))
            tops.append((x0 + lm.top_x * ws[j], GROUND_Y - hs[j]))
        # the dashed line from the top of the shorter one, and the bracket on the taller one
        if rv > LINE[0] and tops[0] and tops[1]:
            kl = ease_in_out(clamp((rv - LINE[0]) / (LINE[1] - LINE[0]) * 1.6))
            kb2 = ease_in_out(clamp((rv - LINE[0] - 0.15) / (LINE[1] - LINE[0] - 0.15)))
            lj = 1 - wj
            y_line = tops[lj][1]
            f0 = hs[lj] / hs[wj]
            el, er = self.lms[wj].extent(f0, 1.0)
            x0w = xs[wj] - ws[wj] / 2
            if wj == 1:
                xb = x0w + el * ws[wj] - 34
                x_end = x0w + er * ws[wj] + 40
            else:
                xb = x0w + er * ws[wj] + 34
                x_end = x0w + el * ws[wj] - 40
            xb = min(max(xb, 30), W - 30)
            a_ = out_k
            if a_ > 0.01:
                lay = Image.new("RGBA", (W, H))
                dashed(lay, tops[lj][0], x_end, y_line, kl)
                bracket(lay, xb, y_line, tops[wj][1], kb2)
                if a_ < 1:
                    lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a_)))
                im.alpha_composite(lay)
            kp = ease_out_back(clamp((rv - LINE[1]) / 0.25), 2.0) * out_k
            if kp > 0.01:
                gap_px = y_line - tops[wj][1]
                py = (y_line + tops[wj][1]) / 2 if gap_px > 90 else tops[wj][1] - 6
                dp = scaled(self.diff_pill, kp)
                px = xb - dp.width / 2 - 14 if wj == 1 else xb + dp.width / 2 + 14
                px = min(max(px, dp.width / 2 + 8), W - dp.width / 2 - 8)
                paste_center(im, dp, px, py)
        # the winner's crown and rings
        if done and tops[wj]:
            kc_ = ease_out_back(clamp((rv - T_DONE - 0.05) / 0.3), 2.0) * out_k
            cx, cy = tops[wj]
            if kc_ > 0.01:
                cy2 = cy - 52 - 160 * (1 - clamp((rv - T_DONE - 0.05) / 0.25))
                cr = scaled(self.crown, kc_ * (1 + 0.05 * beat_pulse(T))).rotate(-10 + 4 * math.sin(rv * 5),
                                                                                  Image.BICUBIC, expand=True)
                paste_center(im, cr, cx, cy2)
            for m in range(3):
                kr = clamp((rv - T_DONE - m * 0.08) / 0.5)
                if 0 < kr < 1:
                    cap.ring(im, cx, cy, 30 + 220 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else GOLD,
                             255 * (1 - kr), 10 - 2 * m, 1.0)
        # VS badge
        if rv <= 0:
            kv = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.2) / 0.3), 2.0)
            if kv > 0.01:
                paste_center(im, scaled(ui["vs"], kv * (1 + 0.05 * beat_pulse(T))), W / 2, GROUND_Y - PRE_H * 0.45)
        # the metre pills, one over each button
        for j, o in enumerate(self.opts):
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j) / 0.32), 1.8)
            ki *= out_k
            if ki <= 0.01:
                continue
            is_win = j == wj
            if rv <= 0:
                pill = m_pill("???", OPT_COLS[j], em="❓")
            elif rv < COUNT[1]:
                v = o["m"] * ease_out_cubic(clamp((rv - COUNT[0]) / (COUNT[1] - COUNT[0])))
                pill = m_pill(f"{int(v):,}", OPT_COLS[j])
            elif done:
                pill = m_pill(o["shown"], GREEN, 46, em="👑") if is_win else m_pill(o["shown"], OFF_COL, 40)
            else:
                pill = m_pill(o["shown"], OPT_COLS[j])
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


def dim(pic):
    """The loser, faded towards grey."""
    a = pic.getchannel("A")
    g = pic.convert("L").convert("RGBA")
    out = Image.blend(pic, g, 0.6)
    out.putalpha(a)
    return out


def build(voice="am_adam"):
    import make_owner_quiz as ow
    tts = ow.OwnerTTS(voice, "en-us") if voice != "none" else None
    keys = sorted({k for r in ROUNDS for k in (r["a"], r["b"])})
    blob = Image.new("L", (400, 60))
    ImageDraw.Draw(blob).ellipse((20, 10, 380, 50), fill=150)
    blob_im = Image.new("RGBA", blob.size, (0, 0, 20, 255))
    blob_im.putalpha(blob.filter(ImageFilter.GaussianBlur(9)))
    tw = Image.new("RGBA", (W, H))
    dt = ImageDraw.Draw(tw)
    rr = random.Random(12)
    for _ in range(70):
        x, y, s = rr.uniform(0, W), rr.uniform(0, GROUND_Y - 200), rr.choice((2.0, 2.6, 3.2))
        dt.ellipse((x - s, y - s, x + s, y + s), fill=(255, 255, 255, 255))
        dt.line((x - 3 * s, y, x + 3 * s, y), fill=(255, 255, 255, 120), width=1)
        dt.line((x, y - 3 * s, x, y + 3 * s), fill=(255, 255, 255, 120), width=1)
    ui = {"skies": [sky_bg(*p, seed=i) for i, p in enumerate(PALETTES)], "clouds": make_clouds(), "twinkle": tw,
          "vig": [mc.red_vignette(i / 10) for i in range(11)], "burst": mq.sunburst(620, GREEN),
          "burst_big": mq.sunburst(760, GOLD), "card": question_card(), "vs": kc.vs_badge(), "blob": blob_im,
          "dim": dim, "lms": {k: lmk.Landmark(k) for k in keys}}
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
    global PRE_H
    r = scenes[COVER_ROUND - 1]
    PRE_H = 520                                              # bigger landmarks on the cover
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(rtext("WHICH IS", 110, stroke=11), rtext("TALLER?", 140, fill=GOLD, stroke=13),
                                 gap=18), 1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 300)
    paste_center(im, mx.fit(join(emoji("🗼", 80), rtext("LANDMARKS EDITION", 80, fill=CYAN, stroke=9), emoji("🗽", 80),
                                 gap=12), 960).rotate(-3, Image.BICUBIC, expand=True), W / 2, 470)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


COVER_ROUND = 3


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_taller_quiz.mp4"))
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
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {sc.keys[sc.ans]} {sc.win['shown']} m "
              f"beats {sc.keys[1 - sc.ans]} {sc.lose['shown']} m ({1 / sc.ratio:.2f}x)  (button {sc.ans + 1})")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "taller_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"tl_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_taller")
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
