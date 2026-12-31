#!/usr/bin/env python3
""""WHICH CAME FIRST?" Short (1080x1920): 7 duels on a timeline.

Two lanes on a long timeline, with NOW on the right. Each round both things wait at the NOW line; on the drop they
travel back in time, each as far as its date (distance = how many years ago), so the older one ends up furthest left.
The year tag on each counts back, then a dashed line marks where the newer one stopped and a pill shows how many years
earlier the older one came. Engine from make_faster_quiz.py (the race, run backwards).

Dates: Colosseum opened 80 AD, Eiffel Tower 1889; YouTube 2005 (first video April 2005), first iPhone 2007;
Nintendo 1889 (made hanafuda playing cards), Titanic 1912; teaching at Oxford by 1096, Aztec Empire 1428 (Triple
Alliance; its capital Tenochtitlan was founded in 1325); Alexander Bain's fax patent 1843, Bell's telephone 1876;
sharks about 450 million years ago (undisputed scales about 420), first trees about 385 million years ago
(Archaeopteris); Great Pyramid about 2560 BC, the last woolly mammoths (Wrangel Island) died out about 4,000 years
ago (some say as late as 1650 BC).

    python3 make_first_quiz.py
    python3 make_first_quiz.py --stills 1,4.5,9
    python3 make_first_quiz.py --check
    python3 make_first_quiz.py --cover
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
COUNT_Y = 600                     # the 3-2-1, "REWIND!" and the level-up banner (over the time ruler)
STANDS_Y = 548                    # the top of the time ruler
TRACK_TOP, LANE_H = 652, 330      # two lanes under the stands
LANE_Y = (TRACK_TOP + LANE_H // 2, TRACK_TOP + LANE_H * 3 // 2)
TRACK_BOT = TRACK_TOP + 2 * LANE_H
GAP_Y = TRACK_TOP + LANE_H        # the line between the lanes (the gap pill sits on it)
NOW_X = 850                       # the NOW line: things start just left of it ...
RW, RH = 260, 190                 # (a thing fits in this box)
START_X, END_X = NOW_X - RW, 40   # ... with their left edge here, and the older one travels back to here
MAX_SHARE = 0.5                   # the newer one travels at most half as far, so the two never pile up
RACER_Y = (LANE_Y[0] + 30, LANE_Y[1] - 30)       # racers sit low in lane 1 and high in lane 2 ...
TAG_Y = (LANE_Y[0] - 125, LANE_Y[1] + 123)       # ... with the year tag above (lane 1) or below (lane 2)
RUN = (0.0, 0.85)
COUNT = (0.04, 0.85)
LINE = (0.95, 1.3)
T_DONE, T_FACT = 1.35, 1.6
# per round: sky top, sky near the ruler, night?
PALETTES = [((58, 34, 110), (255, 150, 90), False), ((40, 110, 210), (170, 214, 250), False),
            ((70, 90, 190), (255, 200, 120), False), ((80, 50, 140), (255, 140, 110), False),
            ((30, 100, 200), (150, 205, 250), False), ((90, 40, 120), (255, 120, 120), False),
            ((8, 10, 40), (40, 50, 110), True)]

# name, line under it, years ago (from 2026), as shown, how the year counts, spoken, button icon, picture
PLACES = {
    "colosseum": dict(name="COLOSSEUM", sub="Rome", ago=1946, shown="80 AD", fmt="year", say="the Colosseum",
                      icon="🏟️", lm="colosseum"),
    "eiffel": dict(name="EIFFEL TOWER", sub="Paris", ago=137, shown="1889", fmt="year", say="the Eiffel Tower",
                   icon="🗼", lm="eiffel"),
    "iphone": dict(name="IPHONE", sub="the first one", ago=19, shown="2007", fmt="year", say="the iPhone", icon="📱",
                   pic="📱"),
    "youtube": dict(name="YOUTUBE", sub="first video", ago=21, shown="2005", fmt="year", say="YouTube", icon="▶️",
                    pic="▶️"),
    "titanic": dict(name="TITANIC", sub="first voyage", ago=114, shown="1912", fmt="year", say="the Titanic",
                    icon="🚢", pic="🚢"),
    "nintendo": dict(name="NINTENDO", sub="the company", ago=137, shown="1889", fmt="year", say="Nintendo",
                     icon="🎴", pic="🎴"),
    "oxford": dict(name="OXFORD", sub="the university", ago=930, shown="1096", fmt="year", say="Oxford University",
                   icon="🎓", pic="🏛️"),
    "aztec": dict(name="AZTEC EMPIRE", sub="Mexico", ago=598, shown="1428", fmt="year", say="the Aztec Empire",
                  icon="☀️", draw="aztec"),
    "telephone": dict(name="TELEPHONE", sub="the first one", ago=150, shown="1876", fmt="year", say="the telephone",
                      icon="☎️", pic="☎️"),
    "fax": dict(name="FAX MACHINE", sub="the first one", ago=183, shown="1843", fmt="year", say="the fax machine",
                icon="📠", pic="📠"),
    "trees": dict(name="TREES", sub="the first ones", ago=385e6, shown="~385M YEARS AGO", fmt="mya", say="trees",
                  icon="🌳", pic="🌳"),
    "sharks": dict(name="SHARKS", sub="the first ones", ago=450e6, shown="~450M YEARS AGO", fmt="mya", say="sharks",
                   icon="🦈", pic="🦈"),
    "pyramid": dict(name="GREAT PYRAMID", sub="Egypt", ago=4586, shown="~2560 BC", fmt="year",
                    say="the Great Pyramid", icon="🐪", lm="pyramid"),
    "mammoth": dict(name="LAST MAMMOTHS", sub="died out", ago=4026, shown="~2000 BC", fmt="year",
                    say="the last woolly mammoths", icon="🦣", pic="🦣"),
}
ROUNDS = [
    dict(a="colosseum", b="eiffel", tier="EASY", fact="The Colosseum opened in 80 AD with 100 days of games",
         femoji="🏟️", said="The Colosseum, by far!", sticker="😎"),
    dict(a="iphone", b="youtube", tier="EASY", fact="The first YouTube video went up in April 2005", femoji="▶️",
         said="YouTube! Two years earlier!", sticker="😮"),
    dict(a="titanic", b="nintendo", tier="MEDIUM", fact="Nintendo started out making playing cards in 1889",
         femoji="🎴", said="Nintendo came first!", sticker="🤯"),
    dict(a="oxford", b="aztec", tier="MEDIUM", fact="Even the Aztec capital (1325) came after Oxford", femoji="🎓",
         said="Oxford! Over three hundred years earlier!", sticker="😲"),
    dict(a="telephone", b="fax", tier="HARD", fact="Alexander Bain patented the fax in 1843", femoji="📠",
         said="The fax machine! Crazy, right?", sticker="😱"),
    dict(a="trees", b="sharks", tier="INSANE", fact="Sharks are about 65 million years older than trees", femoji="🦈",
         said="Sharks! They're older than trees!", sticker="🦈"),
    dict(a="pyramid", b="mammoth", tier="IMPOSSIBLE", fact="Mammoths were still around when the pyramid was built!",
         femoji="🦣", said="The pyramid! Mammoths were still alive!", sticker="🏆"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE
SAY_FIX = {}


def say(text):
    for k, v in SAY_FIX.items():
        text = text.replace(k, v)
    return text


def number(s):
    return float(s.replace(",", "").replace("~", ""))


# ---------------------------------------------------------------- pictures drawn in code
def draw_aztec():
    p = lmk.Pen(0.74)
    stone, edge, stair = (200, 172, 128), (150, 124, 90), (226, 204, 164)
    tiers = [(0.72, 0.0, 0.17), (0.58, 0.17, 0.33), (0.45, 0.33, 0.49), (0.33, 0.49, 0.63)]
    for hw, y0, y1 in tiers:                                         # the stepped platform
        p.poly([(-hw, y0), (hw, y0), (hw - 0.03, y1), (-hw + 0.03, y1)], stone)
        p.rect(-hw + 0.02, y1 - 0.025, hw - 0.02, y1, edge)
    p.poly([(-0.13, 0), (0.13, 0), (0.1, 0.63), (-0.1, 0.63)], stair)  # the great stairway
    for y in np.arange(0.02, 0.63, 0.03):
        p.line([(-0.13 + 0.05 * y, y), (0.13 - 0.05 * y, y)], (176, 150, 112), 0.004)
    for x0, roof in ((-0.3, (200, 56, 46)), (0.04, (56, 104, 190))):  # the twin temples on top
        p.rect(x0, 0.63, x0 + 0.26, 0.82, (236, 226, 204))
        p.rect(x0 + 0.08, 0.63, x0 + 0.18, 0.75, (60, 40, 32))
        p.poly([(x0 - 0.02, 0.82), (x0 + 0.28, 0.82), (x0 + 0.24, 0.95), (x0 + 0.02, 0.95)], roof)
    p.light(1.08, 0.8)
    return p.done()


DRAWN = {"aztec": draw_aztec}


class Racer:
    def __init__(self, key):
        self.key, self.p = key, PLACES[key]
        p = self.p
        if p.get("lm"):
            pic = lmk.Landmark(p["lm"]).body
        elif p.get("draw"):
            pic = DRAWN[p["draw"]]()
        else:
            pic = emoji(p["pic"], 220)
        pic = pic.crop(pic.getbbox())
        box = (RW, RH)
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
            x, y, s_ = rr.uniform(0, W), rr.uniform(0, STANDS_Y - 30), rr.choice((1.2, 1.6, 2.2))
            d.ellipse((x - s_, y - s_, x + s_, y + s_), fill=(255, 255, 255, rr.randint(120, 255)))
    # the time ruler: LONG AGO on the left, NOW on the right
    d.rectangle((0, STANDS_Y - 8, W, TRACK_TOP), fill=(30, 22, 48, 255))
    d.rectangle((0, STANDS_Y - 8, W, STANDS_Y - 2), fill=(250, 210, 90, 255))
    for x in range(NOW_X, -1, -35):
        big = (NOW_X - x) % 140 == 0
        d.rectangle((x - 2, TRACK_TOP - (34 if big else 18), x + 2, TRACK_TOP), fill=(250, 210, 90, 255 if big else 160))
    la = join(emoji("⏪", 40), rtext("LONG AGO", 40, fill=(250, 220, 150), stroke=5), gap=8)
    paste_center(im, la, 24 + la.width / 2, STANDS_Y + 34)
    paste_center(im, rtext("NOW", 46, fill=(255, 255, 255), stroke=6), (NOW_X + W) / 2, STANDS_Y + 34)
    # the two lanes: old parchment on the left, fresh paper on the right
    xs = np.linspace(0, 1, W)[None, :, None]
    old, new = np.array((206, 168, 116), float), np.array((246, 238, 216), float)
    hh = TRACK_BOT - TRACK_TOP
    grain = np.random.default_rng(seed).normal(0, 1, (hh, W))
    grain = np.asarray(Image.fromarray(((grain * 18) + 128).clip(0, 255).astype(np.uint8)).resize((W, hh)).filter(
        ImageFilter.GaussianBlur(1.2)), float)[..., None] / 128 - 1
    burn = np.clip(1 - xs / 0.18, 0, 1) ** 2 * 0.25                  # a burnt edge at the far left
    trk = (old * (1 - xs ** 0.7) + new * xs ** 0.7) * (1 + 0.05 * grain) * (1 - burn)
    im.alpha_composite(Image.fromarray(trk.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA"), (0, TRACK_TOP))
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    for j, ly in enumerate(LANE_Y):                                    # the NOW boxes, in the button colours
        d.rectangle((NOW_X, ly - LANE_H / 2 + 4, W, ly + LANE_H / 2 - 4), fill=OPT_COLS[j] + (150,))
        d.text(((NOW_X + W) / 2 + 40, ly), str(j + 1), font=rfont(110), fill=(255, 255, 255, 170), anchor="mm")
    for x in range(NOW_X - 70, 0, -70):                                # year marks
        for y in (TRACK_TOP, GAP_Y, TRACK_BOT):
            d.rectangle((x - 3, y - 14, x + 3, y + 14), fill=(110, 76, 46, 150))
    im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    for y in (TRACK_TOP, GAP_Y, TRACK_BOT):
        d.rectangle((0, y - 4, W, y + 4), fill=(110, 76, 46, 255))
    d.rectangle((NOW_X - 6, TRACK_TOP, NOW_X + 6, TRACK_BOT), fill=INK + (255,))
    d.rectangle((NOW_X - 3, TRACK_TOP, NOW_X + 3, TRACK_BOT), fill=(255, 255, 255, 255))
    # under the timeline: a dark floor with old clocks
    hh = H - TRACK_BOT
    g = np.linspace(0, 1, hh)[:, None, None]
    floor = np.array((54, 34, 86), float) * (1 - g) + np.array((14, 8, 30), float) * g
    im.alpha_composite(Image.fromarray(np.repeat(floor, W, 1).clip(0, 255).astype(np.uint8), "RGB").convert("RGBA"),
                       (0, TRACK_BOT))
    for ch in ("🕰️", "⏳", "⌛", "🕰️", "⏳", "⌛", "🕰️"):
        e = emoji(ch, int(rr.uniform(60, 96))).rotate(rr.uniform(-30, 30), Image.BICUBIC, expand=True)
        e.putalpha(e.getchannel("A").point(lambda v: int(v * 0.16)))
        im.alpha_composite(e, (int(rr.uniform(0, W - 100)), int(rr.uniform(TRACK_BOT + 30, H - 100))))
    d = ImageDraw.Draw(im)
    d.rectangle((0, TRACK_BOT + 4, W, TRACK_BOT + 12), fill=(250, 210, 90, 255))
    return im


def time_pill(text, col, size=40, em="⏳"):
    key = ("time", text, col, size, em)
    if key not in tq._PILL:
        body = join(emoji(em, size - 2), rtext(text, size, stroke=5), gap=8)
        card = rounded_card(body.width + 30, body.height + 10, (body.height + 10) // 2, col + (248,),
                            outline=(255, 255, 255, 255), width=4)
        paste_center(card, body, card.width / 2, card.height / 2)
        tq._PILL[key] = card
    return tq._PILL[key]


def when(p, ago):
    """How the tag reads while it counts back: a year, a year BC, or millions of years ago."""
    if p["fmt"] == "mya":
        return f"{ago / 1e6:.0f}M YEARS AGO"
    y = int(round(2026 - ago))
    return f"{y}" if y >= 1000 else f"{y} AD" if y > 0 else f"{1 - y} BC"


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
    a = join(rtext("WHICH CAME", 64, stroke=7), rtext("FIRST?", 92, fill=GOLD, stroke=9), emoji("⏳", 84), gap=14)
    b = join(emoji("🕰️", 34), rtext("the older one wins", 36, fill=(215, 225, 250), stroke=4), gap=8)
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
        self.ans = 0 if a["ago"] > b["ago"] else 1
        win, lose = self.opts[self.ans], self.opts[1 - self.ans]
        assert win["ago"] > lose["ago"], f"{r['a']} vs {r['b']} is a tie"
        self.win, self.lose = win, lose
        self.ratio = lose["ago"] / win["ago"]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        sa = a["say"]
        line = f"{sa[0].upper() + sa[1:]}, or {b['say']}?"
        if self.first:
            line = f"{HOOK_LINE} Which came first? {line}"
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
        diff = win["ago"] - lose["ago"]
        approx = "~" if "~" in win["shown"] + lose["shown"] else ""
        gap = f"{approx}{diff / 1e6:.0f}M" if win["fmt"] == "mya" else f"{approx}{int(round(diff)):,}"
        self.diff_pill = time_pill(f"{gap} YEARS EARLIER", INK, 34, em="⏪")
        self.sticker = emoji(r["sticker"], 130)
        self.go = join(emoji("⏪", 104), rtext("REWIND!", 116, fill=GREEN, stroke=12), gap=10)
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

    def nose(self, j, rv):
        """Where racer j's nose is, rv seconds after the start."""
        if self.cover_rv is not None:
            return 430
        if rv <= 0:
            return START_X
        share = 1.0 if j == self.ans else min(self.ratio, MAX_SHARE)
        end = START_X + (END_X - START_X) * share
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
        if rv > 0:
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
            x_in = W + 60 + (nx - W - 60) * ki                           # slides in from the right
            nx_draw = x_in - exit_k * (W + 2 * RW + 200)                # and flies off into the past
            noses.append(nx)
            cx = nx_draw + rc_.w / 2
            dy, ang = 0.0, 0.0
            if rvr <= 0:                                               # waiting at NOW
                ph = (T / B) % 1
                dy = -9 * math.sin(2 * math.pi * ph)
            else:
                u = clamp((rvr - RUN[0]) / (RUN[1] - RUN[0]))
                vel = (1 - u) ** 2                                     # how fast it is moving now (0..1)
                ang = 9 * vel * math.sin(rvr * 30)
                dy = -6 * vel * math.sin(rvr * 24)
                if vel > 0.02 and exit_k <= 0:                         # time streaks and ghosts behind it
                    lay = Image.new("RGBA", (W, H))
                    ld = ImageDraw.Draw(lay)
                    rr = random.Random(j * 7 + self.idx)
                    for _ in range(9):
                        yy = ly + rr.uniform(-rc_.h * 0.42, rc_.h * 0.42)
                        ln = rr.uniform(120, 360) * vel * (START_X - nx + 200) / (START_X - END_X + 200)
                        x1 = cx + rc_.w * rr.uniform(0.2, 0.5)
                        ld.line((x1, yy, x1 + ln, yy), fill=(255, 255, 255, int(200 * vel)), width=rr.choice((3, 4, 6)))
                    im.alpha_composite(lay)
                    for g in (3, 2, 1):
                        gx = cx + g * 46 * vel * (1 + 2 * (self.opts[j]["ago"] / self.win["ago"]))
                        paste_center(im, rc_.ghost, gx, ly + dy, 0.9 * vel)
            # a soft shadow under it
            sh = scaled(ui["blob"], max(0.2, rc_.w / 400))
            paste_center(im, sh, cx, ly + rc_.h / 2 + 6, 0.5)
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
                px = noses[lj] + self.diff_pill.width / 2 + 18      # just behind the dashed line, clear of both
                px = min(px, W - self.diff_pill.width / 2 - 8)
                paste_center(im, dp, px, GAP_Y)
        # the year tags
        for j, o in enumerate(self.opts):
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j - 0.15) / 0.3), 1.8)
            ki *= 1 - exit_k
            if ki <= 0.01:
                continue
            rc_ = self.racers[j]
            if rv <= 0:
                pill = time_pill("???", OPT_COLS[j], em="❓")
            elif rv < COUNT[1]:
                v = o["ago"] * ease_out_cubic(clamp((rv - COUNT[0]) / (COUNT[1] - COUNT[0])))
                pill = time_pill(when(o, v), OPT_COLS[j])
            elif done:
                pill = time_pill(o["shown"], GREEN, 44, em="👑") if j == wj else time_pill(o["shown"], OFF_COL, 36)
            else:
                pill = time_pill(o["shown"], OPT_COLS[j])
            ps = clamp(ki, 0, 1.3) * (1 + 0.03 * beat_pulse(T))
            if done:
                ts = rv - T_DONE
                if 0 <= ts < 0.3:
                    ps *= 1 + 0.25 * (1 - ease_out_cubic(ts / 0.3))
            pill = scaled(pill, ps)
            px = noses[j] + rc_.w / 2
            px = min(max(px, pill.width / 2 + 6), W - pill.width / 2 - 6)
            paste_center(im, pill, px, TAG_Y[j])
        if done and exit_k <= 0:
            bx, by = noses[wj], RACER_Y[wj]
            for m in range(3):
                kr = clamp((rv - T_DONE - m * 0.08) / 0.5)
                if 0 < kr < 1:
                    cap.ring(im, bx + self.racers[wj].w / 2, by, 30 + 200 * ease_out_cubic(kr),
                             (255, 255, 255) if m == 0 else GOLD, 255 * (1 - kr), 10 - 2 * m, 1.0)
        if rv <= 0:
            kv = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.2) / 0.3), 2.0)
            if kv > 0.01:
                paste_center(im, scaled(ui["vs"], kv * 0.8 * (1 + 0.05 * beat_pulse(T))), 330, GAP_Y)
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
        if 0 < rv < 0.55:                                              # REWIND!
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
    r.cover_rv = 0.3                                         # both rushing back in time, side by side
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(rtext("WHICH CAME", 104, stroke=11), rtext("FIRST?", 140, fill=GOLD, stroke=13),
                                 gap=18), 1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 290)
    paste_center(im, mx.fit(join(emoji("⏳", 76), rtext("HISTORY BRAIN-BREAKERS", 84, fill=CYAN, stroke=9), emoji("🤯", 76),
                                 gap=12), 900).rotate(-3, Image.BICUBIC, expand=True), W / 2, 455)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_first_quiz.mp4"))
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
              f"beats {sc.keys[1 - sc.ans]} {sc.lose['shown']} ({1 / sc.ratio:.2f}x)  (button {sc.ans + 1})")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "first_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"ft_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_first")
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
