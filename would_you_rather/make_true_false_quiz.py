#!/usr/bin/env python3
""""TRUE OR FALSE? WEIRD FACTS" Short (1080x1920): 7 strange statements. No intro, no ending.

Each round one statement sits on a white card with a big emoji sticker, and under it a "lie detector" dial: TRUE on
the left, FALSE on the right. The narrator reads the statement, a 3-2-1 runs on the beat and the needle jerks from side
to side on every beat. On the drop the needle slams to the answer, a TRUE or FALSE rubber stamp hits the card, the
right button flies to the middle and the other falls. EASY -> IMPOSSIBLE: goldfish memory, octopus hearts, bananas,
strawberries, Scotland's unicorn, fortune cookies, sharks v trees. Frame one is round 1 with the hook "ONLY 1% GET
#7"; one like call-out after round 3. Engine from make_calorie_quiz.py.

The facts:
  1. Goldfish only have a 3-second memory: FALSE. Experiments since the 1950s show they remember for weeks and
     months (Culum Brown, Macquarie University).
  2. An octopus has three hearts: TRUE. Two pump blood through the gills, one round the body; the blood is blue
     (copper-based haemocyanin).
  3. Bananas are berries: TRUE. Botanically a berry grows from one ovary with the seeds inside; tomatoes, grapes and
     kiwis count too.
  4. Strawberries are berries: FALSE. It is an aggregate accessory fruit; the "seeds" outside are achenes, each a
     tiny fruit.
  5. Scotland's national animal is the unicorn: TRUE. It is on Scotland's royal coat of arms.
  6. Fortune cookies come from China: FALSE. They were made popular by Japanese bakers in California in the early
     1900s, from a Japanese cracker (tsujiura senbei), and are hardly known in China.
  7. Sharks are older than trees: TRUE. Undisputed shark scales are about 420 million years old; the first trees
     (Archaeopteris, Calamophyton) are about 385-390 million years old. (The shark family, not today's species.)

    python3 make_true_false_quiz.py
    python3 make_true_false_quiz.py --stills 1,4.5,9
    python3 make_true_false_quiz.py --check
    python3 make_true_false_quiz.py --cover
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
TRUE_COL, FALSE_COL, OFF_COL = rc.YES_COL, rc.NO_COL, rc.OFF_COL
TRUE_INK, FALSE_INK = (20, 175, 85), (230, 35, 60)          # the stamps
CONF_COLS = kc.CONF_COLS
Q_CY = 398                       # the "TRUE or FALSE?" card
CARD_CY, CARD_W, CARD_H = 806, 920, 300   # the statement card
PIC_Y = 616                      # the emoji sticker on top of the card
PIC = 196
GX, GY = W // 2, 1352            # the lie detector: hub
G_R, G_IN = 252, 186             # outer and inner radius of the dial band
NEEDLE = 214
COUNT_Y = 1236                   # the 3-2-1, on the dial face
TAG_Y = 1052                     # "LIE DETECTOR" tag
ANG = {True: 154, False: 26}     # needle angle (degrees, 90 = straight up) for each answer
STAMP_AT = 0.1                   # the stamp lands this long after the drop
# background colours per round (top, bottom)
PALETTES = [((255, 140, 40), (170, 40, 80)), ((150, 80, 230), (40, 20, 110)), ((235, 185, 30), (60, 120, 40)),
            ((245, 70, 110), (110, 20, 70)), ((60, 130, 240), (20, 30, 110)), ((235, 80, 50), (110, 20, 40)),
            ((30, 170, 200), (10, 40, 90))]
ACCENTS = [(255, 120, 20), (150, 70, 235), (245, 175, 0), (240, 50, 100), (40, 120, 240), (235, 60, 40),
           (0, 160, 200)]

# text on the card (two lines, the second one big and coloured), the emoji sticker and a small badge, the answer,
# tier, what is said, the fact under the buttons, its emoji, the spoken answer, the reaction sticker
ROUNDS = [
    dict(text=("GOLDFISH HAVE A", "3-SECOND MEMORY"), main="goldfish", badge=("⏱️",), ans=False, tier="EASY",
         q="Goldfish have a three second memory.", said="False! They remember for months!",
         fact="goldfish can remember things for months", femoji="🧠", sticker="🤯"),
    dict(text=("AN OCTOPUS HAS", "3 HEARTS"), main="🐙", badge=("❤️", "❤️", "❤️"), ans=True, tier="EASY",
         q="An octopus has three hearts?", said="True! Three hearts, and blue blood!",
         fact="and its blood is BLUE", femoji="💙", sticker="😳"),
    dict(text=("BANANAS ARE", "BERRIES"), main="🍌", badge=(), ans=True, tier="MEDIUM",
         q="Bananas are berries?", said="True! A banana is a real berry!",
         fact="tomatoes, grapes and kiwis are berries too", femoji="🍅", sticker="🤯"),
    dict(text=("STRAWBERRIES ARE", "BERRIES"), main="🍓", badge=(), ans=False, tier="MEDIUM",
         q="And strawberries are berries?", said="False! Not a real berry!",
         fact="the \"seeds\" on the outside are tiny fruits", femoji="🔍", sticker="😱"),
    dict(text=("SCOTLAND'S NATIONAL", "ANIMAL IS THE UNICORN"), main="🦄", badge=("🏴󠁧󠁢󠁳󠁣󠁴󠁿",), ans=True, tier="HARD",
         q="Scotland's national animal is the unicorn?", said="True! Scotland picked a unicorn!",
         fact="it's on Scotland's royal coat of arms", femoji="👑", sticker="😂"),
    dict(text=("FORTUNE COOKIES", "COME FROM CHINA"), main="🥠", badge=("🇨🇳",), ans=False, tier="INSANE",
         q="Fortune cookies come from China?", said="False! They started in California!",
         fact="made popular in California by Japanese bakers", femoji="🇯🇵", sticker="💀"),
    dict(text=("SHARKS ARE OLDER", "THAN TREES"), main="🦈", badge=("🌳",), ans=True, tier="IMPOSSIBLE",
         q="Sharks are older than trees?", said="True! Sharks came first!",
         fact="sharks: ~420 million years, trees: ~390 million", femoji="⏳", sticker="🏆"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE
Q_SPEED = 1.15                   # how fast the statements are read (round 1: 1.2)


def mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


# ---------------------------------------------------------------- pictures
def goldfish(size):
    """The fish emoji turned orange."""
    e = emoji("🐟", size)
    al = e.getchannel("A")
    h, s, v = e.convert("RGB").convert("HSV").split()
    h = h.point(lambda x: (x + 128) % 256)
    s = s.point(lambda x: min(255, int(x * 1.25)))
    out = Image.merge("HSV", (h, s, v)).convert("RGB").convert("RGBA")
    out.putalpha(al)
    return out


def main_pic(r, size=PIC):
    """The big emoji with its badge (one emoji, or a few small ones) at the bottom right."""
    e = goldfish(size) if r["main"] == "goldfish" else emoji(r["main"], size)
    if not r["badge"]:
        return e
    small = len(r["badge"]) > 1
    parts = [emoji(ch, int(size * (0.3 if small else 0.5))) for ch in r["badge"]]
    bd = join(*parts, gap=-4) if small else parts[0]
    out = Image.new("RGBA", (e.width + bd.width // 2, e.height + bd.height // 4))
    out.alpha_composite(e, (0, 0))
    out.alpha_composite(bd, (out.width - bd.width, out.height - bd.height))
    return out


def sticker(pic):
    """A picture as a sticker: thick white edge, thin dark rim, drop shadow."""
    pad = 18
    base = Image.new("RGBA", (pic.width + 2 * pad, pic.height + 2 * pad))
    base.alpha_composite(pic, (pad, pad))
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


def statement_card(r, accent, faded=False):
    """The white card with the statement. faded: the words pale, for under the stamp."""
    l1, l2 = r["text"]
    s1, s2 = 62, 84
    while rfont(s1).getlength(l1) > CARD_W - 120 and s1 > 30:
        s1 -= 2
    while rfont(s2).getlength(l2) > CARD_W - 120 and s2 > 30:
        s2 -= 2
    a = rtext(l1, s1, fill=INK, stroke=0)
    b = rtext(l2, s2, fill=accent, stroke=7)
    pad = 30
    out = Image.new("RGBA", (CARD_W + 2 * pad, CARD_H + 2 * pad))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((pad + 12, pad + 18, pad + CARD_W + 12, pad + CARD_H + 18), 46,
                                         fill=(0, 0, 20, 130))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)))
    card = rounded_card(CARD_W, CARD_H, 46, (255, 255, 255, 255), outline=INK + (255,), width=7)
    d = ImageDraw.Draw(card)
    for k in range(4):                                  # faint lines, like a page of a notebook
        y = 128 + 50 * k
        d.line((40, y, CARD_W - 40, y), fill=(200, 215, 240, 255), width=3)
    ta = 0.3 if faded else 1.0
    paste_center(card, a, CARD_W / 2, 150, ta)
    paste_center(card, b, CARD_W / 2, 150 + a.height / 2 + b.height / 2 + 4, ta)
    out.alpha_composite(card, (pad, pad))
    return out


def make_stamp(truth):
    """A rubber stamp with rough ink."""
    col = TRUE_INK if truth else FALSE_INK
    txt = rtext("TRUE" if truth else "FALSE", 172, fill=col, stroke=0)
    w, h = txt.width + 110, txt.height + 56
    im = Image.new("RGBA", (w + 40, h + 40))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, 20 + w, 20 + h), 30, outline=col + (255,), width=14)
    d.rounded_rectangle((40, 40, w, h), 18, outline=col + (255,), width=5)
    paste_center(im, txt, im.width / 2, im.height / 2 + 4)
    rng = np.random.default_rng(5 if truth else 9)
    noise = Image.fromarray((rng.random((im.height // 3, im.width // 3)) * 255).astype(np.uint8), "L")
    noise = np.asarray(noise.resize(im.size, Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.2))) / 255.0
    speck = np.asarray(Image.fromarray((rng.random((im.height, im.width)) * 255).astype(np.uint8), "L")) / 255.0
    a = np.asarray(im.getchannel("A")).astype(float)
    a *= np.clip(0.72 + 0.5 * noise, 0, 1)
    a[speck < 0.05] *= 0.25
    im.putalpha(Image.fromarray(a.clip(0, 255).astype(np.uint8), "L"))
    return im.rotate(-13, Image.BICUBIC, expand=True)


def question_card():
    t = join(rtext("TRUE", 86, fill=(110, 240, 150), stroke=9), rtext("or", 60, stroke=7),
             rtext("FALSE?", 86, fill=(255, 110, 120), stroke=9), emoji("🤔", 78), gap=16)
    card = rounded_card(t.width + 80, t.height + 26, 46, (14, 6, 40, 228), outline=CYAN + (255,), width=5)
    paste_center(card, t, card.width / 2, card.height / 2 + 2)
    return mx.fit(card, 960)


def tf_button(truth, col=None):
    w, h = 470, 128
    col = col or (TRUE_COL if truth else FALSE_COL)
    body = join(emoji("✅" if truth else "❌", 66), rtext("TRUE" if truth else "FALSE", 80, stroke=7), gap=18)
    card = rounded_card(w, h, 34, col + (255,), outline=(255, 255, 255, 255), width=6)
    paste_center(card, body, w / 2, h / 2)
    out = Image.new("RGBA", (w + 30, h + 34))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((15, 24, 15 + w, 24 + h), 34, fill=(0, 0, 20, 150))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    out.alpha_composite(card, (15, 10))
    return out


# ---------------------------------------------------------------- the lie detector
G_BOX = (G_R + 30) * 2, G_R + 70        # size of the dial picture; the hub is at (G_R + 30, G_R + 30)


def dial(lit=None):
    """The dial face. lit = True / False lights that half and greys the other."""
    S = 2
    w, h = G_BOX
    im = Image.new("RGBA", (w * S, h * S))
    d = ImageDraw.Draw(im)
    cx, cy = (G_R + 30) * S, (G_R + 30) * S

    def box(r):
        return (cx - r * S, cy - r * S, cx + r * S, cy + r * S)

    d.pieslice(box(G_R + 22), 180, 360, fill=INK + (235,))
    d.rounded_rectangle((cx - (G_R + 22) * S, cy - 4 * S, cx + (G_R + 22) * S, cy + 28 * S), 14 * S,
                        fill=INK + (235,))
    for k in range(90):
        a0 = 180 + 2 * k
        true_side = a0 < 270
        f = abs(a0 + 1 - 270) / 90
        base = TRUE_COL if true_side else FALSE_COL
        col = mix(base, (255, 255, 255), 0.5 * (1 - f) ** 2)
        if lit is not None:
            col = mix(col, (255, 255, 255), 0.18) if lit == true_side else mix(OFF_COL, (40, 40, 60), 0.3)
        d.pieslice(box(G_R), a0, a0 + 2.4, fill=col + (255,))
    d.pieslice(box(G_IN), 179, 361, fill=INK + (255,))
    for k in range(19):                                    # ticks
        a = math.radians(180 + 10 * k)
        r0 = G_R - (30 if k % 3 == 0 else 16)
        d.line((cx + r0 * S * math.cos(a), cy + r0 * S * math.sin(a), cx + G_R * S * math.cos(a),
                cy + G_R * S * math.sin(a)), fill=INK + (255,), width=(6 if k % 3 == 0 else 4) * S)
    d.line((cx, cy - G_R * S, cx, cy - (G_IN - 4) * S), fill=(255, 255, 255, 255), width=7 * S)
    d.arc(box(G_R + 22), 180, 360, fill=(255, 255, 255, 255), width=6 * S)
    d.arc(box(G_R), 180, 360, fill=INK + (255,), width=5 * S)
    im = im.resize((w, h), Image.LANCZOS)
    tl = rtext("TRUE", 40, fill=(130, 245, 165) if lit in (None, True) else (150, 150, 170), stroke=5)
    fl = rtext("FALSE", 40, fill=(255, 130, 140) if lit in (None, False) else (150, 150, 170), stroke=5)
    paste_center(im, tl, G_R + 30 - 118, G_R + 30 - 40)
    paste_center(im, fl, G_R + 30 + 118, G_R + 30 - 40)
    return im


def detector_tag():
    t = join(emoji("🕵️", 40), rtext("LIE DETECTOR", 36, stroke=5), gap=10)
    card = rounded_card(t.width + 40, t.height + 14, (t.height + 14) // 2, INK + (240,), outline=GOLD + (255,), width=4)
    paste_center(card, t, card.width / 2, card.height / 2)
    return card


def draw_needle(im, phi, scale=1.0):
    S = 2
    L = NEEDLE * scale
    size = int((NEEDLE + 50) * 2)
    lay = Image.new("RGBA", (size * S, size * S))
    d = ImageDraw.Draw(lay)
    c = size * S / 2
    a = math.radians(phi)
    ux, uy = math.cos(a), -math.sin(a)
    px, py = -uy, ux
    w0, w1, tail = 15 * S, 3 * S, 40 * S

    def poly(off=0.0):
        tip = (c + ux * L * S + off, c + uy * L * S + off)
        bk = (c - ux * tail + off, c - uy * tail + off)
        return [(bk[0] + px * w0 * 0.7, bk[1] + py * w0 * 0.7), (c + px * w0 + off, c + py * w0 + off),
                (tip[0] + px * w1, tip[1] + py * w1), (tip[0] - px * w1, tip[1] - py * w1),
                (c - px * w0 + off, c - py * w0 + off), (bk[0] - px * w0 * 0.7, bk[1] - py * w0 * 0.7)]

    d.polygon(poly(9 * S), fill=(0, 0, 20, 110))
    d.polygon(poly(), fill=(255, 64, 90, 255), outline=INK + (255,), width=4 * S)
    d.ellipse((c - 30 * S, c - 30 * S, c + 30 * S, c + 30 * S), fill=GOLD + (255,), outline=INK + (255,), width=5 * S)
    d.ellipse((c - 11 * S, c - 11 * S, c + 11 * S, c + 11 * S), fill=INK + (255,))
    lay = lay.resize((size, size), Image.BILINEAR)
    im.alpha_composite(lay, (int(GX - size / 2), int(GY - size / 2)))


# ---------------------------------------------------------------- background
def make_marks():
    """Question marks, ticks and crosses drifting up the background."""
    rr = random.Random(11)
    marks = "❓❗✅❌🤔💡🧠🔍❓❌✅🤯❗💭❓🧐"
    out = []
    for k in range(16):
        pic = scaled(emoji(marks[k], 70), rr.uniform(0.7, 1.25)).rotate(rr.uniform(-35, 35), Image.BICUBIC,
                                                                         expand=True)
        out.append((pic, rr.uniform(60, W - 60), rr.uniform(0, H + 200), rr.uniform(26, 60), rr.uniform(0, 6)))
    return out


class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, prev_ans, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.r = idx, ui, r["tier"], r
        tier = r["tier"]
        self.truth = r["ans"]
        self.ans = 0 if self.truth else 1                  # TRUE is the left button
        self.prev_ang = None if prev_ans is None else ANG[prev_ans]
        self.prev_ans = prev_ans
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = r["q"]
        if self.first:
            line = f"{HOOK_LINE} True or false? {line}"
        v_q = tts.say(line, speed=1.2 if self.first else Q_SPEED) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.6)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        self.t_fact = 0.55
        rr = random.Random(idx * 17)
        sg = rr.choice((-1, 1))
        self.swing = [90 + sg * 46, 90 - sg * 56, 90 + sg * 10]   # where the needle jumps on 3, 2 and 1
        # pictures
        self.card_img = statement_card(r, ACCENTS[idx - 1])
        self.card_faded = statement_card(r, ACCENTS[idx - 1], faded=True)
        self.pic = sticker(main_pic(r))
        self.tilt = -1.6 if idx % 2 else 1.6
        self.stamp = ui["stamp"][self.truth]
        self.btn = [tf_button(True), tf_button(False)]
        self.btn_ok = self.btn[self.ans]
        self.btn_off = tf_button(not self.truth, OFF_COL)
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(r["sticker"], 130)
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
                            (self.show_at + 0.2, mv.sfx_pop(), 0.7), (self.show_at + 0.3, mq.sfx_pling(), 0.4)]
        for at in self.btn_at:
            self.sounds.append((at + 0.1, mv.sfx_click(), 0.45))
        for j, bb in enumerate(self.count_beats):
            self.sounds += [(bb * B, mq.sfx_tock(high=j == 2), 1.0), (bb * B, mv.sfx_click(), 0.5),
                            (bb * B, mv.sfx_whoosh(0.18), 0.35)]
            if self.danger:
                self.sounds.append((bb * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds.append((self.count_beats[-1] * B, mq.sfx_boom(), 0.6))
        self.sounds.append((self.reveal - 1.2 * B, mv.sfx_riser(1.2 * B), 0.6))
        rv0 = self.reveal
        self.sounds += [(rv0, mv.sfx_whoosh(0.3), 0.8), (rv0 + STAMP_AT, mq.sfx_boom(), 1.0),
                        (rv0 + STAMP_AT, mv.sfx_pop(), 0.9), (rv0 + STAMP_AT + 0.01, mq.sfx_glitch(), 0.45)]
        if self.truth:
            self.sounds += [(rv0 + STAMP_AT, mv.sfx_ding(), 1.0), (rv0 + STAMP_AT + 0.15, mq.sfx_pling(), 0.6)]
        else:
            self.sounds += [(rv0 + STAMP_AT, rc.sfx_buzzer(), 0.75), (rv0 + STAMP_AT + 0.05, mv.sfx_ding(), 0.45)]
        self.sounds += [(rv0 + self.t_fact, mv.sfx_pop(), 0.6), (rv0 + self.t_fact + 0.2, mv.sfx_click(), 0.6)]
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
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1250, -400), rr.randint(12, 24), rr.choice(CONF_COLS),
                      rr.uniform(0, 3)) for _ in range(60)]
        self.dust = [(rr.uniform(0, 2 * math.pi), rr.uniform(260, 620), rr.randint(8, 16)) for _ in range(26)]

    # ---- the needle ----
    def pre_phi(self, t):
        T = self.t0 + t
        val = 90 + 9 * math.sin(2.3 * T) + 4 * math.sin(5.7 * T + 1)
        if self.prev_ang is not None and t < 0.7:                    # back from the last answer
            val = self.prev_ang + (val - self.prev_ang) * ease_in_out(clamp(t / 0.7))
        for j, bb in enumerate(self.count_beats):
            tb = t - bb * B
            if tb < 0:
                break
            amp = (2.5 + 2.5 * j) * (1.8 if self.danger else 1.0)
            tgt = self.swing[j] + amp * (math.sin(T * 37) + 0.6 * math.sin(T * 23 + 2))
            val = val + (tgt - val) * ease_out_back(clamp(tb / 0.18), 2.5)
        return val

    def phi(self, t):
        rv = t - self.reveal
        if rv < 0:
            return self.pre_phi(t)
        start = self.pre_phi(t)
        k = ease_out_back(clamp(rv / 0.36), 2.2)
        return start + (ANG[self.truth] - start) * k + 2.5 * math.sin(rv * 11) * math.exp(-2.5 * rv)

    def background(self, t):
        ui = self.ui
        T = self.t0 + t
        k = 1.0 if self.first else ease_in_out(clamp(t / self.fly))
        cur = ui["grads"][self.idx - 1]
        im = cur.copy() if k >= 1 else Image.blend(ui["grads"][self.idx - 2], cur, k)
        ang = 9 * T + 45 * self.idx + 180 * (k - 1)
        kc.draw_rays(im, ang, 24 + (10 * beat_pulse(T) if 0 < t - self.fly and t < self.reveal else 0))
        kc.draw_paws(im, ui["marks"], T)
        if not self.first:
            blur = math.sin(math.pi * clamp(t / self.fly)) * 0.9
            im = mm.zoom_blur(im, blur)
            im = rgb_split(im, 22 * blur)
        return im

    def beat_squash(self, t, j=0):
        s = 1.0
        for jj, bb in enumerate(self.count_beats):
            tb = t - bb * B
            if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                s *= 1 + 0.08 * (1 - ease_out_cubic(tb / 0.3))
        return s

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        im = self.background(t)
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, (W / 2, CARD_CY)))
        out_k = 1.0
        if not self.last:
            out_k = 1 - ease_in_cubic(clamp((t - (self.dur - 0.3)) / 0.25))
        # ---- the lie detector (stays on screen from round to round)
        paste_center(im, ui["dial"][None], GX, GY - (G_R + 30) + G_BOX[1] / 2)
        lit_k, lit = 0.0, None
        if rv > 0.2:
            lit_k, lit = clamp((rv - 0.2) / 0.2), self.truth
        elif self.prev_ans is not None and t < 0.4:
            lit_k, lit = 1 - clamp(t / 0.4), self.prev_ans
        if lit_k > 0.01:
            paste_center(im, ui["dial"][lit], GX, GY - (G_R + 30) + G_BOX[1] / 2, lit_k)
        if rv > 0.2:                                                   # the lit half pulses
            ga = (0.5 + 0.5 * beat_pulse(T)) * lit_k * out_k
            if ga > 0.02:
                gx = GX + (-130 if self.truth else 130)
                paste_center(im, ui["glow"][self.truth], gx, GY - 120, ga)
        paste_center(im, scaled(ui["tag"], 1 + 0.03 * beat_pulse(T)), GX, TAG_Y)
        draw_needle(im, self.phi(t))
        # ---- the statement card and its sticker
        ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at) / 0.32), 1.7)
        ki *= out_k
        if ki > 0.01:
            sq = self.beat_squash(t) if rv <= 0 else 1.0
            if rv > STAMP_AT:
                ts = rv - STAMP_AT
                sq *= 1 - 0.05 * math.sin(math.pi * clamp(ts / 0.2))
            cs = ki * sq * (1 + 0.012 * beat_pulse(T))
            paste_center(im, scaled(self.card_img, cs).rotate(self.tilt, Image.BICUBIC, expand=True), W / 2, CARD_CY)
            kf = clamp((rv - STAMP_AT + 0.02) / 0.12)                    # the words pale under the stamp
            if kf > 0:
                paste_center(im, scaled(self.card_faded, cs).rotate(self.tilt, Image.BICUBIC, expand=True), W / 2,
                             CARD_CY, kf)
            kp = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.12) / 0.32), 2.0)
            kp *= out_k
            if kp > 0.01:
                bob = 8 * math.sin(T * 3.2)
                es = kp * self.beat_squash(t, 1)
                rot = 5 * math.sin(T * 2.1)
                if rv <= 0:
                    for jj, bb in enumerate(self.count_beats):
                        tb = t - bb * B
                        if 0 <= tb < 0.3:
                            rot += 9 * (1 - tb / 0.3) * (1 if jj % 2 else -1)
                else:
                    es *= 1 + 0.05 * beat_pulse(T)
                    if rv < 0.4:
                        es *= 1 + 0.2 * math.sin(math.pi * clamp((rv - STAMP_AT) / 0.3))
                ep = scaled(self.pic, es).rotate(rot, Image.BICUBIC, expand=True)
                paste_center(im, ep, W / 2 - 4, PIC_Y + bob)
            # the stamp
            if rv > 0:
                ks = clamp(rv / STAMP_AT)
                sc = (2.6 - 1.6 * ease_in_cubic(ks)) * out_k
                if rv > STAMP_AT:
                    ts = rv - STAMP_AT
                    sc = (1 + 0.06 * math.sin(math.pi * clamp(ts / 0.18)) * (1 - clamp(ts / 0.18))) * out_k
                if sc > 0.01:
                    paste_center(im, scaled(self.stamp, sc), W / 2 + 20, CARD_CY + 26, clamp(0.25 + ks))
                ts = rv - STAMP_AT
                if 0 < ts < 0.45:                                      # dust from the stamp
                    d = ImageDraw.Draw(im)
                    col = TRUE_INK if self.truth else FALSE_INK
                    for a, sp, sz in self.dust:
                        dd = sp * ease_out_cubic(ts / 0.45)
                        px, py = W / 2 + 20 + math.cos(a) * dd * 1.4, CARD_CY + 26 + math.sin(a) * dd * 0.7
                        s2 = sz * (1 - ts / 0.45)
                        d.ellipse((px - s2, py - s2, px + s2, py + s2), fill=col + (int(230 * (1 - ts / 0.45)),),
                                  outline=INK + (200,))
                    cap.ring(im, W / 2 + 20, CARD_CY + 26, 200 + 420 * ease_out_cubic(ts / 0.45), (255, 255, 255),
                             255 * (1 - ts / 0.45), 10, 0.55)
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
            paste_center(im, scaled(self.card, kq * (1 + 0.015 * beat_pulse(T))), W / 2, Q_CY)
        cta_on = self.cta and rv > self.cta_at
        for j in range(2):
            gx = BTN_X[j]
            kin = 1.0 if self.first else ease_out_back(clamp((t - self.btn_at[j]) / 0.3), 1.8)
            if kin <= 0.01:
                continue
            if rv <= 0:
                paste_center(im, scaled(self.btn[j], kin * self.beat_squash(t, j)), gx, BTN_Y)
            elif j == self.ans:
                k2 = ease_out_cubic(clamp(rv / 0.3))
                px = gx + (W / 2 - gx) * k2
                s = 1 + 0.18 * ease_out_back(clamp(rv / 0.3), 2.0) + 0.02 * beat_pulse(T)
                bs = ui["burst"][self.truth].rotate(rv * 50, Image.BICUBIC)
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
                         CARD_CY - 40, a)
        for j, bb in enumerate(self.count_beats):
            tb = t - bb * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc * 0.82).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2,
                             COUNT_Y, a * 0.92)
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
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(170 * fl))))
            ts = rv - STAMP_AT
            if 0 <= ts < 0.35:
                im = shake(im, 30 * (1 - ts / 0.35), t)
            if rv < 0.2:
                im = rgb_split(im, 16 * (1 - rv / 0.2))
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


def glow(truth):
    """A soft light over the lit half of the dial."""
    col = (120, 255, 160) if truth else (255, 110, 120)
    im = Image.new("RGBA", (420, 300))
    ImageDraw.Draw(im).ellipse((40, 40, 380, 260), fill=col + (110,))
    return im.filter(ImageFilter.GaussianBlur(40))


def build(voice="am_adam"):
    import make_owner_quiz as ow
    tts = ow.OwnerTTS(voice, "en-us") if voice != "none" else None
    ui = {"grads": [kc.gradient(*p) for p in PALETTES], "marks": make_marks(),
          "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "burst": {True: mq.sunburst(620, TRUE_INK), False: mq.sunburst(620, FALSE_INK)},
          "card": question_card(), "stamp": {True: make_stamp(True), False: make_stamp(False)},
          "dial": {None: dial(), True: dial(True), False: dial(False)}, "tag": detector_tag(),
          "glow": {True: glow(True), False: glow(False)}}
    rounds, prev, prev_ans = [], ROUNDS[0]["tier"], None
    for i, r in enumerate(ROUNDS, 1):
        sc = Round(i, r, prev, prev_ans, ui, tts)
        rounds.append(sc)
        prev, prev_ans = r["tier"], r["ans"]
    starts, t = [], 0.0
    for sc in rounds:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return rounds, starts, t, ui


def make_cover(scenes, ui, path):
    r = scenes[-1]                                           # sharks older than trees?
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(rtext("TRUE", 132, fill=(110, 240, 150), stroke=13), rtext("or", 86, stroke=10),
                                 rtext("FALSE?", 132, fill=(255, 110, 120), stroke=13), gap=18), 1020)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 250)
    paste_center(im, mx.fit(join(rtext("WEIRD FACTS", 92, fill=GOLD, stroke=10), emoji("🤯", 88), gap=12), 900)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 395)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_true_false_quiz.mp4"))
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
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {' '.join(sc.r['text'])}: "
              f"{'TRUE' if sc.truth else 'FALSE'}  ({sc.tier})")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "true_false_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"tf_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_true_false")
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
