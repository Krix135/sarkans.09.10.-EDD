#!/usr/bin/env python3
""""WHICH IS FASTER?" Short (1080x1920): 7 races between animals, people, balls and machines.

Two lanes on a running track. Each round both racers wait at the start line; on the drop they dash for the same
length of time, so each one goes as far as its top speed takes it (the faster one reaches the far end). The km/h tag
above each racer counts up, then a dashed line marks where the slower one stopped and a pill shows the gap.
Round engine from make_deeper_quiz.py / make_taller_quiz.py.

Speeds (km/h): Usain Bolt 44.72 (peak, Berlin 2009), cheetah about 100 (fastest measured runs are about 98 to 103),
baseball pitch 170.3 (105.8 mph, Aroldis Chapman 2010, Guinness), racehorse about 70 (Winning Brew, 70.35 to 70.76),
grizzly bear about 56 (35 mph; reports run from 30 to 40 mph), Boeing 747 at take-off about 290 (about 180 mph),
fastest roller coaster 250 (Falcons Flight, opened 31 Dec 2025), tennis serve 263 (Sam Groth 2012, Guinness),
bicycle 296 (Denise Mueller-Korenek 2018, behind a dragster, Guinness), Shinkansen 320 (top speed in service),
peregrine falcon dive 389 (Guinness), badminton smash 565 (Satwiksairaj Rankireddy 2023, Guinness),
Formula 1 car 372.5 (fastest speed in a race, Valtteri Bottas 2016, Guinness).
The script stops if a race is closer than 5%.

    python3 make_faster_quiz.py
    python3 make_faster_quiz.py --stills 1,4.5,9
    python3 make_faster_quiz.py --check
    python3 make_faster_quiz.py --cover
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
import make_taller_quiz as tq  # noqa: E402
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
COUNT_Y = 600                     # the 3-2-1, "GO!" and the level-up banner (over the stands)
STANDS_Y = 548                    # the top of the crowd
TRACK_TOP, LANE_H = 652, 330      # two lanes under the stands
LANE_Y = (TRACK_TOP + LANE_H // 2, TRACK_TOP + LANE_H * 3 // 2)
TRACK_BOT = TRACK_TOP + 2 * LANE_H
GAP_Y = TRACK_TOP + LANE_H        # the line between the lanes (the gap pill sits on it)
START_X, END_X = 250, 1012        # noses at the start line, and where the faster one stops
RW, RH = 280, 190                 # a racer fits in this box
RACER_Y = (LANE_Y[0] + 30, LANE_Y[1] - 30)       # racers sit low in lane 1 and high in lane 2 ...
TAG_Y = (LANE_Y[0] - 125, LANE_Y[1] + 123)       # ... with the km/h tag above (lane 1) or below (lane 2)
RUN = (0.0, 0.85)
COUNT = (0.04, 0.85)
LINE = (0.95, 1.3)
T_DONE, T_FACT = 1.35, 1.6
# per round: sky top, sky near the stands, night?
PALETTES = [((58, 34, 110), (255, 150, 90), False), ((40, 110, 210), (170, 214, 250), False),
            ((70, 90, 190), (255, 200, 120), False), ((80, 50, 140), (255, 140, 110), False),
            ((30, 100, 200), (150, 205, 250), False), ((90, 40, 120), (255, 120, 120), False),
            ((8, 10, 40), (40, 50, 110), True)]

# name, line under it, km/h, as shown, spoken, button icon, picture (emoji or drawn), flip to face right, how it moves
PLACES = {
    "bolt": dict(name="USAIN BOLT", sub="fastest human", kmh=44.72, shown="44.7", say="Usain Bolt", icon="🏃",
                 pic="🏃", flip=True, move="run"),
    "cheetah": dict(name="CHEETAH", sub="full sprint", kmh=100, shown="~100", say="a cheetah", icon="🐆", pic="🐆",
                    flip=True, move="run"),
    "pitch": dict(name="BASEBALL PITCH", sub="MLB record", kmh=170.3, shown="170", say="a baseball pitch", icon="⚾",
                  pic="⚾", move="ball"),
    "horse": dict(name="RACEHORSE", sub="record sprint", kmh=70.5, shown="~70", say="a racehorse", icon="🏇",
                  pic="🏇", flip=True, move="run"),
    "bear": dict(name="GRIZZLY BEAR", sub="full sprint", kmh=56, shown="~56", say="a grizzly bear", icon="🐻",
                 draw="bear", move="run"),
    "jet": dict(name="JUMBO JET", sub="at take-off", kmh=290, shown="~290", say="a jumbo jet taking off", icon="🛫",
                pic="✈️", turn=-30, move="ride"),
    "coaster": dict(name="ROLLER COASTER", sub="world's fastest", kmh=250, shown="250",
                    say="the fastest coaster", icon="🎢", draw="coaster", move="ride"),
    "serve": dict(name="TENNIS SERVE", sub="world record", kmh=263, shown="263", say="the fastest tennis serve",
                  icon="🎾", draw="tennis", move="ball"),
    "bike": dict(name="BIKE RIDE", sub="world record", kmh=296, shown="296", say="the fastest bike ride",
                 icon="🚴", pic="🚴", move="ride"),
    "train": dict(name="BULLET TRAIN", sub="Japan", kmh=320, shown="320", say="a bullet train", icon="🚅",
                  pic="🚅", flip=True, move="ride"),
    "falcon": dict(name="FALCON", sub="in a dive", kmh=389, shown="389", say="a diving falcon", icon="🦅", pic="🦅",
                   flip=True, move="fly"),
    "shuttle": dict(name="BADMINTON SMASH", sub="world record", kmh=565, shown="565", say="a badminton smash",
                    icon="🏸", draw="shuttle", move="ball"),
    "f1": dict(name="F1 CAR", sub="race record", kmh=372.5, shown="372", say="a Formula One car", icon="🏎️",
               pic="🏎️", flip=True, move="ride"),
}
ROUNDS = [
    dict(a="bolt", b="cheetah", tier="EASY", fact="Bolt hit 44.7 km/h in his 2009 world record", femoji="🏃",
         said="The cheetah! More than twice as fast!", sticker="😎"),
    dict(a="pitch", b="horse", tier="EASY", fact="The record pitch: 105.8 mph, back in 2010", femoji="⚾",
         said="The pitch! Way faster!", sticker="😮"),
    dict(a="bolt", b="bear", tier="MEDIUM", fact="Grizzlies can sprint about 56 km/h (35 mph)", femoji="🐻",
         said="The bear! You can't outrun it!", sticker="😱"),
    dict(a="jet", b="coaster", tier="MEDIUM", fact="The fastest coaster opened in Saudi Arabia in 2025", femoji="🎢",
         said="The jumbo jet!", sticker="🤩"),
    dict(a="serve", b="bike", tier="HARD", fact="She rode right behind a dragster to beat the wind!", femoji="🚴",
         said="The bike! Almost three hundred!", sticker="🤯"),
    dict(a="train", b="falcon", tier="INSANE", fact="A falcon was clocked at 389 km/h in a dive", femoji="🦅",
         said="The falcon! Faster than a bullet train!", sticker="😲"),
    dict(a="shuttle", b="f1", tier="IMPOSSIBLE", fact="The record smash: 565 km/h, set in 2023", femoji="🏸",
         said="The badminton smash! Faster than Formula One!", sticker="🏆"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE
SAY_FIX = {"Usain": "You-sane"}


def say(text):
    for k, v in SAY_FIX.items():
        text = text.replace(k, v)
    return text


def number(s):
    return float(s.replace(",", "").replace("~", ""))


# ---------------------------------------------------------------- racers drawn in code
def draw_bear():
    S = 3
    im = Image.new("RGBA", (340 * S, 230 * S))
    d = ImageDraw.Draw(im)
    fur, far, paw, snout = (132, 86, 52), (96, 62, 40), (70, 44, 30), (186, 138, 96)

    def E(box, c):
        d.ellipse([v * S for v in box], fill=c + (255,))

    def P(pts, c):
        d.polygon([(x * S, y * S) for x, y in pts], fill=c + (255,))
    P([(64, 128), (100, 132), (52, 198), (26, 194)], far)            # far hind leg, stretched back
    E((18, 186, 58, 206), paw)
    P([(222, 140), (252, 134), (318, 186), (296, 200)], far)          # far front leg, reaching forward
    E((290, 186, 330, 206), paw)
    E((14, 118, 40, 142), fur)                                       # tail
    E((26, 96, 258, 196), fur)                                       # body
    E((150, 70, 262, 176), fur)                                      # shoulder hump
    P([(84, 150), (126, 156), (104, 214), (74, 212)], fur)           # near hind leg
    E((64, 202, 110, 222), paw)
    P([(196, 156), (236, 150), (246, 210), (214, 214)], fur)         # near front leg
    E((208, 202, 256, 222), paw)
    E((226, 64, 312, 148), fur)                                      # head
    E((282, 96, 336, 142), snout)                                    # snout
    E((322, 102, 338, 118), (30, 20, 20))                            # nose
    E((232, 54, 262, 84), fur)                                       # ear
    E((238, 60, 256, 78), far)
    E((276, 90, 288, 102), (24, 16, 16))                             # eye
    E((279, 92, 283, 96), (255, 255, 255))
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)


def draw_tennis():
    S, r = 3, 66
    size = (2 * r + 8) * S
    c = size / 2
    ball = Image.new("RGBA", (size, size))
    ImageDraw.Draw(ball).ellipse((c - r * S, c - r * S, c + r * S, c + r * S), fill=(214, 236, 54, 255))
    seams = Image.new("RGBA", (size, size))
    sd = ImageDraw.Draw(seams)
    for cx, a0, a1 in ((c - r * S * 1.25, -55, 55), (c + r * S * 1.25, 125, 235)):   # the two white curves
        rr = r * S * 0.92
        sd.arc((cx - rr, c - rr, cx + rr, c + rr), a0, a1, fill=(255, 255, 255, 255), width=8 * S)
    seams.putalpha(Image.fromarray(np.minimum(np.asarray(seams.getchannel("A")), np.asarray(ball.getchannel("A")))))
    ball.alpha_composite(seams)
    ImageDraw.Draw(ball).ellipse((c - r * S, c - r * S, c + r * S, c + r * S), outline=(150, 170, 30, 255),
                                 width=3 * S)
    return ball.resize((size // S, size // S), Image.LANCZOS)


def draw_coaster():
    S = 3
    im = Image.new("RGBA", (330 * S, 190 * S))
    d = ImageDraw.Draw(im)
    skin = [(255, 214, 170), (200, 140, 100), (240, 190, 140), (150, 100, 70)]
    shirts = [(60, 140, 255), (255, 200, 40), (120, 220, 120), (240, 90, 200)]
    d.rectangle((0, 172 * S, 330 * S, 180 * S), fill=(120, 120, 140, 255))            # the rail
    for k in range(12):
        d.rectangle(((6 + k * 28) * S, 172 * S, (14 + k * 28) * S, 190 * S), fill=(90, 90, 110, 255))
    for car in range(2):
        x0 = 8 + car * 158
        for q in range(2):                                         # riders, arms up
            hx = x0 + 44 + q * 54
            col = skin[(car * 2 + q) % 4]
            d.line(((hx - 10) * S, 92 * S, (hx - 26) * S, 40 * S), fill=col + (255,), width=9 * S)
            d.line(((hx + 10) * S, 92 * S, (hx + 26) * S, 40 * S), fill=col + (255,), width=9 * S)
            d.ellipse(((hx - 32) * S, 30 * S, (hx - 20) * S, 44 * S), fill=col + (255,))
            d.ellipse(((hx + 20) * S, 30 * S, (hx + 32) * S, 44 * S), fill=col + (255,))
            d.rounded_rectangle(((hx - 16) * S, 86 * S, (hx + 16) * S, 124 * S), 8 * S,
                                fill=shirts[(car * 2 + q) % 4] + (255,))
            d.ellipse(((hx - 17) * S, 52 * S, (hx + 17) * S, 88 * S), fill=col + (255,))
            d.ellipse(((hx - 8) * S, 64 * S, (hx - 3) * S, 70 * S), fill=(30, 20, 20, 255))
            d.ellipse(((hx + 5) * S, 64 * S, (hx + 10) * S, 70 * S), fill=(30, 20, 20, 255))
            d.ellipse(((hx - 6) * S, 74 * S, (hx + 8) * S, 84 * S), fill=(120, 30, 40, 255))   # screaming
        d.rounded_rectangle((x0 * S, 104 * S, (x0 + 150) * S, 164 * S), 18 * S, fill=(230, 40, 60, 255))
        if car == 1:
            d.polygon([((x0 + 130) * S, 104 * S), ((x0 + 160) * S, 140 * S), ((x0 + 130) * S, 164 * S)],
                      fill=(230, 40, 60, 255))
        d.rectangle((x0 * S, 116 * S, (x0 + 150) * S, 124 * S), fill=(255, 220, 80, 255))
        for wx in (x0 + 28, x0 + 122):
            d.ellipse(((wx - 13) * S, 154 * S, (wx + 13) * S, 180 * S), fill=(50, 50, 64, 255))
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)


def draw_shuttle():
    S = 3
    im = Image.new("RGBA", (270 * S, 150 * S))
    d = ImageDraw.Draw(im)

    def P(pts, c):
        d.polygon([(x * S, y * S) for x, y in pts], fill=c + (255,))
    P([(190, 50), (190, 100), (24, 146), (24, 4)], (248, 248, 252))         # the feathers (cork first, flying right)
    for k in range(7):                                                 # feather shafts
        y1 = 10 + k * 21.5
        d.line(((190 * S, (58 + k * 5.7) * S), (26 * S, y1 * S)), fill=(170, 176, 196, 255), width=2 * S)
    for k in range(8):                                                 # the scalloped skirt
        y = 4 + k * 20
        d.ellipse(((8) * S, y * S, 40 * S, (y + 22) * S), fill=(248, 248, 252, 255))
    d.line(((190 * S, 50 * S), (24 * S, 4 * S)), fill=(150, 156, 180, 255), width=3 * S)
    d.line(((190 * S, 100 * S), (24 * S, 146 * S)), fill=(150, 156, 180, 255), width=3 * S)
    d.ellipse((196 * S, 40 * S, 262 * S, 110 * S), fill=(250, 238, 214, 255))   # the cork
    d.rectangle((186 * S, 40 * S, 214 * S, 110 * S), fill=(220, 40, 60, 255))  # the band
    d.rectangle((186 * S, 52 * S, 214 * S, 58 * S), fill=(255, 255, 255, 255))
    return im.resize((im.width // S, im.height // S), Image.LANCZOS)


DRAWN = {"bear": draw_bear, "tennis": draw_tennis, "shuttle": draw_shuttle, "coaster": draw_coaster}


class Racer:
    def __init__(self, key):
        self.key, self.p = key, PLACES[key]
        p = self.p
        pic = DRAWN[p["draw"]]() if p.get("draw") else emoji(p["pic"], 220)
        if p.get("flip"):
            pic = pic.transpose(Image.FLIP_LEFT_RIGHT)
        if p.get("turn"):
            pic = pic.rotate(p["turn"], Image.BICUBIC, expand=True)
        pic = pic.crop(pic.getbbox())
        box = (150, 150) if p["move"] == "ball" and key != "shuttle" else (RW, RH)
        s = min(box[0] / pic.width, box[1] / pic.height)
        pic = pic.resize((max(2, int(pic.width * s)), max(2, int(pic.height * s))), Image.LANCZOS)
        self.pic = pic
        pad = 16
        a = Image.new("L", (pic.width + 2 * pad, pic.height + 2 * pad))
        a.paste(pic.getchannel("A"), (pad, pad))
        white = lmk.dilate(a, 3.2)
        ink = lmk.dilate(white, 1.6)
        out = Image.new("RGBA", a.size)
        for m, c in ((ink, INK), (white, (255, 255, 255))):
            layer = Image.new("RGBA", a.size, c + (255,))
            layer.putalpha(m)
            out.alpha_composite(layer)
        out.alpha_composite(pic, (pad, pad))
        self.st, self.pad = out, pad
        self.st_dim = tq.dim(out)
        ghost = out.copy()
        ghost.putalpha(out.getchannel("A").point(lambda v: int(v * 0.22)))
        self.ghost = ghost
        self.w, self.h = pic.width, pic.height


# ---------------------------------------------------------------- background
def make_bg(top, horizon, night, seed):
    a = np.linspace(0, 1, STANDS_Y + 40)[:, None] ** 1.2
    sky = np.array(top, float)[None, :] * (1 - a) + np.array(horizon, float)[None, :] * a
    img = np.zeros((H, W, 3))
    img[:STANDS_Y + 40] = sky[:, None, :]
    im = Image.fromarray(img.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(im)
    rr = random.Random(seed)
    if night:
        for _ in range(120):
            x, y, s = rr.uniform(0, W), rr.uniform(0, STANDS_Y - 30), rr.choice((1.2, 1.6, 2.2))
            d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 255, 255, rr.randint(120, 255)))
        glow = Image.new("RGBA", (W, 300))
        ImageDraw.Draw(glow).ellipse((-200, 120, W + 200, 520), fill=(255, 250, 220, 90))
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(50)), (0, STANDS_Y - 220))
    # the stands, full of people
    d.rectangle((0, STANDS_Y - 12, W, STANDS_Y), fill=(60, 64, 90, 255))
    d.rectangle((0, STANDS_Y, W, TRACK_TOP), fill=(34, 30, 52, 255))
    heads = [(250, 90, 90), (90, 170, 255), (255, 210, 80), (120, 220, 140), (255, 255, 255), (230, 120, 230),
             (255, 160, 60), (160, 120, 90), (60, 60, 80)]
    for row in range(5):
        y = STANDS_Y + 12 + row * 18
        x = rr.uniform(-8, 8)
        while x < W + 10:
            c = rr.choice(heads)
            r = rr.uniform(5.5, 7.5)
            d.ellipse((x - r, y - r, x + r, y + r), fill=c + (255,))
            d.ellipse((x - r * 1.2, y + r * 0.6, x + r * 1.2, y + r * 2.4), fill=tq.shade_c(c, 0.6) + (255,))
            x += rr.uniform(14, 20)
    d.rectangle((0, TRACK_TOP - 10, W, TRACK_TOP), fill=(230, 230, 240, 255))      # the wall in front of the crowd
    # the track
    t = np.random.default_rng(seed).random((TRACK_BOT - TRACK_TOP, W))[..., None]
    trk = np.array((196, 86, 62), float)[None, None, :] * (0.93 + 0.1 * t)
    im.alpha_composite(Image.fromarray(trk.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA"), (0, TRACK_TOP))
    d = ImageDraw.Draw(im, "RGBA")
    for j, ly in enumerate(LANE_Y):                                    # the start boxes, in the button colours
        d.rectangle((0, ly - LANE_H / 2 + 4, START_X, ly + LANE_H / 2 - 4), fill=OPT_COLS[j] + (70,))
        d.text((44, ly), str(j + 1), font=rfont(110), fill=(255, 255, 255, 120), anchor="mm")
    for y in (TRACK_TOP, GAP_Y, TRACK_BOT):
        d.rectangle((0, y - 4, W, y + 4), fill=(255, 255, 255, 255))
    for x in range(START_X + 76, W, 76):                               # distance marks
        for y in (TRACK_TOP, GAP_Y, TRACK_BOT):
            d.rectangle((x - 3, y - 16, x + 3, y + 16), fill=(255, 255, 255, 150))
    d.rectangle((START_X - 5, TRACK_TOP, START_X + 5, TRACK_BOT), fill=(255, 255, 255, 255))
    # the infield
    for k in range(0, W, 90):
        d.rectangle((k, TRACK_BOT + 4, k + 45, H), fill=(76, 150, 72, 255))
        d.rectangle((k + 45, TRACK_BOT + 4, k + 90, H), fill=(66, 136, 64, 255))
    d.rectangle((0, TRACK_BOT + 4, W, TRACK_BOT + 14), fill=(236, 236, 240, 255))
    dark = np.linspace(0, 1, H - TRACK_BOT)[:, None] ** 1.4
    shade = np.zeros((H - TRACK_BOT, W, 4), np.uint8)
    shade[..., 3] = (dark * 150).astype(np.uint8)
    im.alpha_composite(Image.fromarray(shade, "RGBA"), (0, TRACK_BOT))
    return im


def kmh_pill(text, col, size=40, em="⚡"):
    key = ("kmh", text, col, size, em)
    if key not in tq._PILL:
        body = join(emoji(em, size - 2), rtext(f"{text} KM/H", size, stroke=5), gap=8)
        card = rounded_card(body.width + 30, body.height + 10, (body.height + 10) // 2, col + (248,),
                            outline=(255, 255, 255, 255), width=4)
        paste_center(card, body, card.width / 2, card.height / 2)
        tq._PILL[key] = card
    return tq._PILL[key]


def vdashed(im, x, y0, y1, k):
    if k <= 0:
        return
    d = ImageDraw.Draw(im)
    ye = y0 + (y1 - y0) * k
    for col, wd, sh in ((INK, 11, 0), ((255, 255, 255), 6, 1)):
        y = y0
        while y < ye:
            d.line((x, y + sh, x, min(ye, y + 24) - sh), fill=col + (255,), width=wd)
            y += 38


def hbracket(im, y, x0, x1, k):
    if k <= 0:
        return
    d = ImageDraw.Draw(im)
    xe = x0 + (x1 - x0) * k
    for col, wd in ((INK, 12), (GOLD, 6)):
        d.line((x0, y, xe, y), fill=col + (255,), width=wd)
        d.line((x0, y - 14, x0, y + 14), fill=col + (255,), width=wd)
        if k >= 1:
            d.line((x1, y - 14, x1, y + 14), fill=col + (255,), width=wd)


# ---------------------------------------------------------------- the round
def question_card():
    a = join(rtext("WHICH IS", 66, stroke=7), rtext("FASTER?", 92, fill=GOLD, stroke=9), emoji("⚡", 84), gap=14)
    b = join(emoji("🏁", 34), rtext("top speed in km/h", 36, fill=(215, 225, 250), stroke=4), gap=8)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 22, 46, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 8 + a.height / 2)
    paste_center(card, b, card.width / 2, 8 + a.height + b.height / 2)
    return mx.fit(card, 960)


class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.r = idx, ui, r["tier"], r
        tier = r["tier"]
        a, b = PLACES[r["a"]], PLACES[r["b"]]
        self.keys = [r["a"], r["b"]]
        self.opts = [a, b]
        self.racers = [ui["racers"][k] for k in self.keys]
        self.ans = 0 if a["kmh"] > b["kmh"] else 1
        win, lose = self.opts[self.ans], self.opts[1 - self.ans]
        assert win["kmh"] >= MIN_MARGIN * lose["kmh"], f"{r['a']} vs {r['b']} is too close to call"
        self.win, self.lose = win, lose
        self.ratio = lose["kmh"] / win["kmh"]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        sa = a["say"]
        line = f"{sa[0].upper() + sa[1:]}, or {b['say']}?"
        if self.first:
            line = f"{HOOK_LINE} Which is faster? {line}"
        v_q = tts.say(say(line), speed=1.2) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.9)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        self.btn = [tq.place_button(o, OPT_COLS[j]) for j, o in enumerate(self.opts)]
        self.btn_ok = tq.place_button(win, rc.YES_COL, "✅")
        self.btn_off = tq.grey(tq.place_button(lose, rc.OFF_COL))
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        diff = number(win["shown"]) - number(lose["shown"])
        approx = "~" in win["shown"] + lose["shown"]
        self.diff_pill = kmh_pill(f"+{'~' if approx else ''}{int(round(diff))}", INK, 38, em="💨")
        self.sticker = emoji(r["sticker"], 130)
        self.go = rtext("GO!", 150, fill=GREEN, stroke=13)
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
                                     72 if tier == "IMPOSSIBLE" else 88, fill=self.tcol, stroke=9), emoji(e, 84))
            self.sounds += [(0.0, mq.sfx_glitch(), 0.9), (0.02, mq.sfx_boom(), 0.6), (0.05, mq.sfx_levelup(), 0.6)]
        self.opener = mx.fit(join(rtext(f"ONLY 1% GET #{N}", 88, fill=PINK, stroke=9), emoji("💀", 90)), 960) \
            if self.first else None
        self.nums = {k: rtext(str(k), 140, fill=PINK if k == 1 else (255, 255, 255), stroke=13) for k in (1, 2, 3)}
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        self.show_at = -2.0 if self.first else self.fly * 0.4
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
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
                        (rv0 + 0.03, mv.sfx_whoosh(0.7), 0.9), (rv0 + 0.12, mv.sfx_whoosh(0.5), 0.6)]
        k, tk = 0, COUNT[0] + 0.04
        while tk < COUNT[1] - 0.03:
            self.sounds.append((rv0 + tk, mv.sfx_tick(high=k % 2 == 0), 0.35))
            k, tk = k + 1, tk + 0.075
        self.sounds += [(rv0 + LINE[0], mv.sfx_whoosh(0.4), 0.7), (rv0 + LINE[1], mv.sfx_pop(), 0.8),
                        (rv0 + T_DONE, mq.sfx_pling(), 0.7), (rv0 + T_DONE + 0.02, mv.sfx_ding(), 0.6),
                        (rv0 + T_DONE + 0.2, mv.sfx_click(), 0.8)]
        if not self.last:
            self.sounds.append((self.dur - 0.35, mv.sfx_whoosh(0.45), 0.7))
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
        self.cover_rv = None
        self.flashes = [(rr.uniform(10, W - 10), rr.uniform(STANDS_Y + 8, TRACK_TOP - 14), rr.uniform(0, 1.6))
                        for _ in range(26)]

    def nose(self, j, rv):
        """Where racer j's nose is, rv seconds after the start."""
        if self.cover_rv is not None:
            return 720
        if rv <= 0:
            return START_X
        end = START_X + (END_X - START_X) * self.opts[j]["kmh"] / self.win["kmh"]
        return START_X + (end - START_X) * ease_out_cubic(clamp((rv - RUN[0]) / (RUN[1] - RUN[0])))

    def background(self, t):
        ui = self.ui
        k = 1.0 if self.first else ease_in_out(clamp(t / self.fly))
        i = self.idx - 1
        im = ui["bgs"][i].copy() if k >= 1 else Image.blend(ui["bgs"][i - 1], ui["bgs"][i], k)
        if not PALETTES[i][2]:
            T = self.t0 + t
            for pic, x0, y, sp, al in ui["clouds"]:
                x = (x0 + sp * T) % (W + 400) - 300
                paste_center(im, pic, x + pic.width / 2, y, al)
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
        d = ImageDraw.Draw(im)
        if rv > 0:                                                     # camera flashes in the crowd
            for fx, fy, ft in self.flashes:
                tf = rv - ft
                if 0 < tf < 0.18:
                    r = 9 * (1 - tf / 0.18) + 3
                    d.ellipse((fx - r, fy - r, fx + r, fy + r), fill=(255, 255, 240, 255))
                    d.line((fx - 2.4 * r, fy, fx + 2.4 * r, fy), fill=(255, 255, 255, 200), width=2)
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, (W / 2, GAP_Y)))
        exit_k = 0.0
        if not self.last:
            exit_k = ease_in_cubic(clamp((t - (self.dur - 0.38)) / 0.3))
        done = rv > T_DONE
        wj = self.ans
        noses = []
        for j in range(2):
            rc_ = self.racers[j]
            ly = RACER_Y[j]
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j) / 0.4), 1.4)
            rvr = self.cover_rv if self.cover_rv is not None else rv
            nx = self.nose(j, rvr)
            x_in = -RW - 60 + (nx + 60 + RW) * ki                       # slides in from the left
            nx_draw = x_in + exit_k * (W + 2 * RW + 200)
            noses.append(nx)
            cx = nx_draw - rc_.w / 2
            mv_ = rc_.p["move"]
            dy, ang = 0.0, 0.0
            if rvr <= 0:                                               # waiting at the line
                ph = (T / B) % 1
                if mv_ == "run":
                    dy = -10 * abs(math.sin(math.pi * ph))
                elif mv_ == "ride":
                    dy = 2.5 * math.sin(T * 60)
                elif mv_ == "fly":
                    dy = -12 * math.sin(2 * math.pi * ph)
                else:
                    dy = -8 * abs(math.sin(math.pi * ph))
            else:
                u = clamp((rvr - RUN[0]) / (RUN[1] - RUN[0]))
                vel = 3 * (1 - u) ** 2 / 3                             # how fast it is moving now (0..1)
                if mv_ == "run":
                    dy = -18 * abs(math.sin(rvr * 22)) * (0.3 + 0.7 * vel)
                    ang = -6 * vel
                elif mv_ == "ride":
                    dy = 3 * math.sin(rvr * 70) * vel
                    ang = -3 * vel
                elif mv_ == "fly":
                    dy = 10 * math.sin(rvr * 14) * vel
                    ang = -8 * vel
                else:
                    ang = -rvr * 900 * vel if rc_.key != "shuttle" else 0
                if vel > 0.02 and exit_k <= 0:                         # speed lines and ghosts behind it
                    lay = Image.new("RGBA", (W, H))
                    ld = ImageDraw.Draw(lay)
                    rr = random.Random(j * 7 + self.idx)
                    for _ in range(9):
                        yy = ly + rr.uniform(-rc_.h * 0.42, rc_.h * 0.42)
                        ln = rr.uniform(120, 360) * vel * (nx - START_X + 200) / (END_X - START_X + 200)
                        x1 = cx - rc_.w * rr.uniform(0.2, 0.5)
                        ld.line((x1 - ln, yy, x1, yy), fill=(255, 255, 255, int(200 * vel)), width=rr.choice((3, 4, 6)))
                    im.alpha_composite(lay)
                    for g in (3, 2, 1):
                        gx = cx - g * 46 * vel * (1 + 2 * (self.opts[j]["kmh"] / self.win["kmh"]))
                        paste_center(im, rc_.ghost, gx, ly + dy, 0.9 * vel)
            # a soft shadow under it
            sh = scaled(ui["blob"], max(0.2, rc_.w / 400))
            paste_center(im, sh, cx, ly + rc_.h / 2 + 6, 0.55 if mv_ != "fly" else 0.3)
            st = rc_.st_dim if (done and j != wj) else rc_.st
            if done and j == wj:
                st = scaled(st, 1 + 0.04 * beat_pulse(T))
            if abs(ang) > 0.3:
                st = st.rotate(ang, Image.BICUBIC, expand=True)
            if done and j == wj and exit_k <= 0:
                kb = clamp((rv - T_DONE) / 0.3)
                paste_center(im, ui["burst_big"].rotate(rv * 30, Image.BICUBIC), cx, ly, 0.45 * kb)
            paste_center(im, st, cx, ly + dy)
        # the dashed line where the slower one stopped, and the gap
        if rv > LINE[0] and exit_k < 1:
            lj = 1 - wj
            kl = ease_in_out(clamp((rv - LINE[0]) / (LINE[1] - LINE[0]) * 1.6))
            kb2 = ease_in_out(clamp((rv - LINE[0] - 0.15) / (LINE[1] - LINE[0] - 0.15)))
            lay = Image.new("RGBA", (W, H))
            y0, y1 = (TRACK_TOP + 8, TRACK_BOT - 8) if lj == 0 else (TRACK_BOT - 8, TRACK_TOP + 8)
            vdashed(lay, noses[lj], y0, y1, kl)
            hbracket(lay, GAP_Y, noses[lj], noses[wj], kb2)
            if exit_k > 0:
                lay.putalpha(lay.getchannel("A").point(lambda v: int(v * (1 - exit_k))))
            im.alpha_composite(lay)
            kp = ease_out_back(clamp((rv - LINE[1]) / 0.25), 2.0) * (1 - exit_k)
            if kp > 0.01:
                dp = scaled(self.diff_pill, kp)
                px = noses[lj] - self.diff_pill.width / 2 - 18      # just behind the dashed line, clear of both racers
                px = max(px, self.diff_pill.width / 2 + 8)
                paste_center(im, dp, px, GAP_Y)
        # the km/h tags above the racers
        for j, o in enumerate(self.opts):
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j - 0.15) / 0.3), 1.8)
            ki *= 1 - exit_k
            if ki <= 0.01:
                continue
            rc_ = self.racers[j]
            if rv <= 0:
                pill = kmh_pill("???", OPT_COLS[j], em="❓")
            elif rv < COUNT[1]:
                v = o["kmh"] * ease_out_cubic(clamp((rv - COUNT[0]) / (COUNT[1] - COUNT[0])))
                pill = kmh_pill(f"{int(v)}", OPT_COLS[j])
            elif done:
                pill = kmh_pill(o["shown"], GREEN, 44, em="👑") if j == wj else kmh_pill(o["shown"], OFF_COL, 36)
            else:
                pill = kmh_pill(o["shown"], OPT_COLS[j])
            ps = clamp(ki, 0, 1.3) * (1 + 0.03 * beat_pulse(T))
            if done:
                ts = rv - T_DONE
                if 0 <= ts < 0.3:
                    ps *= 1 + 0.25 * (1 - ease_out_cubic(ts / 0.3))
            pill = scaled(pill, ps)
            px = noses[j] - rc_.w / 2
            px = min(max(px, pill.width / 2 + 6), W - pill.width / 2 - 6)
            paste_center(im, pill, px, TAG_Y[j])
        if done and exit_k <= 0:
            bx, by = noses[wj], RACER_Y[wj]
            for m in range(3):
                kr = clamp((rv - T_DONE - m * 0.08) / 0.5)
                if 0 < kr < 1:
                    cap.ring(im, bx - self.racers[wj].w / 2, by, 30 + 200 * ease_out_cubic(kr),
                             (255, 255, 255) if m == 0 else GOLD, 255 * (1 - kr), 10 - 2 * m, 1.0)
        if rv <= 0:
            kv = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.2) / 0.3), 2.0)
            if kv > 0.01:
                paste_center(im, scaled(ui["vs"], kv * 0.8 * (1 + 0.05 * beat_pulse(T))), 640, GAP_Y)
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
        out_k = 1 - exit_k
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
                sc = 1.4 - 0.4 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, COUNT_Y,
                             a * 0.9)
        if 0 < rv < 0.55:                                              # GO!
            sc = 1.5 - 0.5 * ease_out_cubic(rv / 0.12)
            paste_center(im, scaled(self.go, sc).rotate(-5, Image.BICUBIC, expand=True), W / 2, COUNT_Y,
                         1 - clamp((rv - 0.3) / 0.25))
        if self.opener is not None and rv <= 0:
            so = 1 + 0.12 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if rv > 0:
            tc = rv - 0.3
            if tc > 0:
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
    rr = random.Random(4)
    clouds = [(tq.cloud_sprite(k, int(rr.uniform(160, 240))), rr.uniform(0, W + 400), rr.uniform(500, 540),
               rr.uniform(10, 24), rr.uniform(0.55, 0.9)) for k in range(5)]
    blob = Image.new("L", (400, 60))
    ImageDraw.Draw(blob).ellipse((20, 10, 380, 50), fill=150)
    blob_im = Image.new("RGBA", blob.size, (0, 0, 20, 255))
    blob_im.putalpha(blob.filter(ImageFilter.GaussianBlur(9)))
    ui = {"bgs": [make_bg(*p, seed=i) for i, p in enumerate(PALETTES)], "clouds": clouds, "blob": blob_im,
          "vig": [mc.red_vignette(i / 10) for i in range(11)], "burst": mq.sunburst(620, GREEN),
          "burst_big": mq.sunburst(560, GOLD), "card": question_card(), "vs": kc.vs_badge(),
          "racers": {k: Racer(k) for k in keys}}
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


COVER_ROUND = 7


def make_cover(scenes, ui, path):
    r = scenes[COVER_ROUND - 1]
    r.cover_rv = 0.3                                         # a neck-and-neck dash that gives nothing away
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(rtext("WHICH IS", 110, stroke=11), rtext("FASTER?", 140, fill=GOLD, stroke=13),
                                 gap=18), 1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 290)
    paste_center(im, mx.fit(join(emoji("🏁", 76), rtext("TOP SPEED RACE", 84, fill=CYAN, stroke=9), emoji("⚡", 76),
                                 gap=12), 900).rotate(-3, Image.BICUBIC, expand=True), W / 2, 455)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_faster_quiz.mp4"))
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
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {sc.keys[sc.ans]} {sc.win['shown']} "
              f"beats {sc.keys[1 - sc.ans]} {sc.lose['shown']} km/h ({1 / sc.ratio:.2f}x)  (button {sc.ans + 1})")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "faster_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"fq_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_faster")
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
