#!/usr/bin/env python3
""""WHICH CAPITAL IS COLDER?" Short (1080x1920): 7 capital-city duels, January temperature. No intro, no ending.

Each round two capitals get a thermometer each, both full and marked "??°C". The narrator names them, a 3-2-1
runs on the beat, and on the drop both temperatures fall together. The warmer city stops first, the colder one
keeps dropping and freezes over (frost, snowflakes), the other greys out, the right button flies to the middle and
the other falls. EASY -> IMPOSSIBLE: Helsinki v Rome, Minsk v Madrid, Ottawa v Moscow, Washington v London,
Beijing v Stockholm, Pyongyang v Oslo, Seoul v Reykjavik. A colourful globe spins behind it all and snow falls.
Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3. Engine from
make_animal_lifespan_quiz.py and make_really_bigger_quiz.py.

Temperatures: average January temperature 1991-2020 at each city's main weather station, worked out from NOAA's
GHCN-Daily records (daily mean, or the mean of the daily high and low), rounded to whole degrees on screen.
Ottawa is the mean of its two main stations (-9.5 and -10.3). The script stops if a duel is closer than 1.5°C.

    python3 make_colder_capital_quiz.py
    python3 make_colder_capital_quiz.py --stills 1,4.5,9
    python3 make_colder_capital_quiz.py --check
    python3 make_colder_capital_quiz.py --cover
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

from PIL import Image, ImageDraw  # noqa: E402

import globe as G  # noqa: E402
import make_border_quiz as bq  # noqa: E402
import make_capital_quiz as cap  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_country_quiz as mcq  # noqa: E402
import make_mixup_quiz as mx  # noqa: E402
import make_owner_quiz as ow  # noqa: E402
import make_real_capital_quiz as rc  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
B = mx.B
GC = mx.GC
FACT_Y, HOOK_Y, CTA_Y = mx.FACT_Y, mx.HOOK_Y, mx.CTA_Y
BTN_X, BTN_Y = mx.BTN_X, mx.BTN_Y
FLY_BEATS = 2
TAIL_BEATS = 6
CTA_AFTER, CTA_BEATS = (3,), 4
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN = rc.GREEN
ICE = (40, 165, 235)
OPT_COLS = mx.OPT_COLS
OFF_COL = (88, 88, 116)
CONF_COLS = [(255, 255, 255), (170, 230, 255), (70, 225, 255), (120, 170, 255), (255, 214, 60), (200, 120, 255)]
MIN_DIFF = 1.5                    # °C
SPIN = 110                        # extra degrees the globe turns between rounds
CARD_CY = 505                     # the question card
TAG_Y = 790                       # city name + temperature above each thermometer
TUBE_TOP, TUBE_BOT, TUBE_W = 872, 1262, 88
BULB_Y, BULB_R = 1294, 64
LIQ_W, BULB_IR = 46, 47
Y_HI, Y_LO = TUBE_TOP + 34, TUBE_BOT - 26   # where the top and bottom of the scale sit
COUNT_XY = (W / 2, 1010)          # the 3-2-1, between the thermometers
VS_Y = 1190
RACE = (0.05, 1.25)               # the temperatures fall (seconds after the drop)
SS = 2

# the two capitals: (name, flag, January mean °C, spoken name); tier, fact, fact emoji, spoken answer, sticker.
# The answer is whichever is colder.
ROUNDS = [
    dict(a=("HELSINKI", "FI", -3.2, "Helsinki"), b=("ROME", "IT", 7.5, "Rome"),
         tier="EASY", fact="the sea around Helsinki often freezes", femoji="🧊",
         said="Helsinki! About minus three!", sticker="🥶"),
    dict(a=("MINSK", "BY", -4.2, "Minsk"), b=("MADRID", "ES", 6.5, "Madrid"),
         tier="EASY", fact="Minsk is snowy for months every winter", femoji="⛄",
         said="Minsk! About minus four!", sticker="❄️"),
    dict(a=("OTTAWA", "CA", -9.9, "Ottawa"), b=("MOSCOW", "RU", -6.2, "Moscow"),
         tier="MEDIUM", fact="Ottawa's canal becomes a 7.8 km skating rink", femoji="⛸️",
         said="Ottawa! Colder than Moscow!", sticker="🤯"),
    dict(a=("WASHINGTON DC", "US", 2.8, "Washington D.C."), b=("LONDON", "GB", 5.7, "London"),
         tier="MEDIUM", fact="Washington is further south than Rome", femoji="🏛️",
         said="Washington! Colder than London!", sticker="😳"),
    dict(a=("BEIJING", "CN", -2.8, "Beijing"), b=("STOCKHOLM", "SE", -0.9, "Stockholm"),
         tier="HARD", fact="icy winds from Siberia blow into Beijing", femoji="🌬️",
         said="Beijing! Colder than Stockholm!", sticker="😱"),
    dict(a=("PYONGYANG", "KP", -5.4, "Pyongyang"), b=("OSLO", "NO", -2.3, "Oslo"),
         tier="INSANE", fact="Pyongyang is about as far south as Lisbon", femoji="🧭",
         said="Pyongyang! Colder than Oslo!", sticker="💀"),
    dict(a=("SEOUL", "KR", -2.0, "Seoul"), b=("REYKJAVÍK", "IS", 0.7, "Reykjavik"),
         tier="IMPOSSIBLE", fact="a warm ocean current keeps Reykjavík mild", femoji="🌊",
         said="Seoul! Colder than Iceland!", sticker="🏆"),
]
N = len(ROUNDS)
ANS_SIDE = [1, 0, 1, 0, 1, 0, 1]  # left (0) or right (1) button is the answer, mixed
HOOK_LINE = rc.HOOK_LINE


class ColdTTS(ow.OwnerTTS):
    fixes = ow.OwnerTTS.fixes + [(r"ɹˈeɪkdʒɐvˌɪk", "ɹˈeɪkjəvˌɪk")]          # Reykjavik: RAKE-yuh-vik


def rnd(v):
    return int(math.floor(v + 0.5))


def deg(v):
    """-6 -> '−6°C'."""
    n = rnd(v)
    return ("−" if n < 0 else "") + f"{abs(n)}°C"


def fahr(v):
    return f"{rnd(v * 9 / 5 + 32)}°F"


def temp_col(v):
    stops = [(-12, (40, 105, 255)), (-3, (60, 185, 255)), (0, (170, 115, 255)), (3, (255, 140, 50)),
             (10, (235, 55, 50))]
    if v <= stops[0][0]:
        return stops[0][1]
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if v <= t1:
            k = (v - t0) / (t1 - t0)
            return tuple(int(c0[i] + (c1[i] - c0[i]) * k) for i in range(3))
    return stops[-1][1]


class Scale:
    """The round's thermometer scale: from a few degrees under the colder city to a few over the warmer one."""

    def __init__(self, cold, warm):
        self.hi = 5 * math.ceil((warm + 4) / 5)
        self.lo = 5 * math.floor((cold - 3) / 5)
        self.minor = 1 if self.hi - self.lo <= 15 else 5

    def y(self, v):
        return Y_LO - (v - self.lo) / (self.hi - self.lo) * (Y_LO - Y_HI)


def draw_thermo(im, cx, level_y, col, sc, frost=0.0, grey=0.0):
    """A glass thermometer (drawn at 2x): dark rim, white edge, glass, liquid up to level_y, ticks, shine."""
    x0, y0 = int(cx - 100), TUBE_TOP - 24
    w, h = 200, BULB_Y + BULB_R + 40 - y0
    lay = Image.new("RGBA", (w * SS, h * SS))
    d = ImageDraw.Draw(lay)
    c = (cx - x0) * SS

    def tube(e, dx=0, dy=0):
        return (c - (TUBE_W / 2 + e) * SS + dx, (TUBE_TOP - y0 - e) * SS + dy,
                c + (TUBE_W / 2 + e) * SS + dx, (BULB_Y - y0) * SS + dy)

    def bulb(r, dx=0, dy=0):
        by = (BULB_Y - y0) * SS
        return (c - r * SS + dx, by - r * SS + dy, c + r * SS + dx, by + r * SS + dy)

    for e, fill, dx, dy in ((10, (0, 0, 20, 110), 10 * SS, 14 * SS), (10, INK + (255,), 0, 0),
                            (4, (255, 255, 255, 255), 0, 0)):
        d.rounded_rectangle(tube(e, dx, dy), (TUBE_W / 2 + e) * SS, fill=fill)
        d.ellipse(bulb(BULB_R + e, dx, dy), fill=fill)
    glass = tuple(int(215 + (190 - 215) * grey) for _ in range(2)) + (int(232 + (200 - 232) * grey),)
    d.rounded_rectangle(tube(0), TUBE_W / 2 * SS, fill=glass + (255,))
    d.ellipse(bulb(BULB_R), fill=glass + (255,))
    # the liquid
    g = tuple(int(col[i] + (150 - col[i]) * grey) for i in range(3))
    ly = (max(TUBE_TOP + 14, level_y) - y0) * SS
    d.rounded_rectangle((c - LIQ_W / 2 * SS, ly, c + LIQ_W / 2 * SS, (BULB_Y - y0) * SS), LIQ_W / 2 * SS,
                        fill=g + (255,))
    d.ellipse(bulb(BULB_IR), fill=g + (255,))
    # ticks
    v = sc.lo
    while v <= sc.hi:
        ty = (sc.y(v) - y0) * SS
        major = v % 5 == 0
        ln = (26 if major else 13) * SS
        d.line((c + TUBE_W / 2 * SS - 6 * SS - ln, ty, c + TUBE_W / 2 * SS - 6 * SS, ty),
               fill=INK + (200 if major else 140,), width=(5 if major else 3) * SS)
        v += sc.minor
    # shine
    d.rounded_rectangle((c - (TUBE_W / 2 - 12) * SS, (TUBE_TOP - y0 + 22) * SS, c - (TUBE_W / 2 - 24) * SS,
                         (TUBE_BOT - y0 - 40) * SS), 6 * SS, fill=(255, 255, 255, 150))
    d.ellipse(bulb(16, -24 * SS, -22 * SS), fill=(255, 255, 255, 150))
    lay = lay.reduce(SS)
    if frost > 0:                                                    # frosted over
        fr = Image.new("RGBA", lay.size)
        fd = ImageDraw.Draw(fr)
        fd.rounded_rectangle((cx - x0 - TUBE_W / 2 - 4, TUBE_TOP - y0 - 4, cx - x0 + TUBE_W / 2 + 4, BULB_Y - y0),
                             TUBE_W / 2 + 4, fill=(225, 245, 255, int(110 * frost)))
        fd.ellipse((cx - x0 - BULB_R - 4, BULB_Y - y0 - BULB_R - 4, cx - x0 + BULB_R + 4, BULB_Y - y0 + BULB_R + 4),
                   fill=(225, 245, 255, int(110 * frost)))
        lay.alpha_composite(fr)
    im.alpha_composite(lay, (x0, y0))


_LBL = {}


def tick_label(v):
    if v not in _LBL:
        _LBL[v] = rtext(("−" if v < 0 else "") + f"{abs(v)}°", 30, fill=(255, 255, 255), stroke=4)
    return _LBL[v]


_PILL = {}


def temp_pill(text, col, size=44, em="🌡️", sub=None):
    key = (text, col, size, em, sub)
    if key not in _PILL:
        parts = [emoji(em, size - 2), rtext(text, size, stroke=5)]
        if sub:
            parts.append(rtext(sub, int(size * 0.62), fill=(215, 235, 255), stroke=4))
        body = join(*parts, gap=8)
        card = rounded_card(body.width + 34, body.height + 12, (body.height + 12) // 2, col + (248,),
                            outline=(255, 255, 255, 255), width=4)
        paste_center(card, body, card.width / 2, card.height / 2)
        _PILL[key] = card
    return _PILL[key]


def stack(top, bottom, gap=-6):
    out = Image.new("RGBA", (max(top.width, bottom.width), top.height + bottom.height + gap))
    out.alpha_composite(top, ((out.width - top.width) // 2, 0))
    out.alpha_composite(bottom, ((out.width - bottom.width) // 2, top.height + gap))
    return out


def question_card():
    a = rtext("WHICH CAPITAL IS", 62, stroke=7)
    b = join(rtext("COLDER?", 96, fill=(130, 225, 255), stroke=9), emoji("🥶", 86), gap=14)
    c = join(emoji("❄️", 32), rtext("average in January", 34, fill=(215, 225, 250), stroke=4), gap=8)
    card = rounded_card(max(a.width, b.width, c.width) + 90, a.height + b.height + c.height + 14, 46,
                        (14, 6, 40, 228), outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 6 + a.height / 2)
    paste_center(card, b, card.width / 2, 4 + a.height + b.height / 2)
    paste_center(card, c, card.width / 2, 2 + a.height + b.height + c.height / 2)
    return mx.fit(card, 940)


def vs_badge():
    t = rtext("VS", 60, fill=GOLD, stroke=8)
    card = rounded_card(t.width + 32, t.width + 32, (t.width + 32) // 2, INK + (245,), outline=GOLD + (255,), width=5)
    paste_center(card, t, card.width / 2, card.height / 2 + 2)
    return card


def make_snow():
    rr = random.Random(11)
    return [(rr.uniform(0, W), rr.uniform(0, H), rr.uniform(60, 160), rr.uniform(3, 8), rr.uniform(0, 6),
             rr.uniform(0.5, 1.0)) for _ in range(80)]


def draw_snow(im, snow, T, boost=0.0):
    d = ImageDraw.Draw(im)
    for x0, y0, sp, r, ph, a in snow:
        y = (y0 + sp * (1 + boost) * T) % (H + 40) - 20
        x = x0 + 30 * math.sin(T * 0.9 + ph)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, int(210 * a)))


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
        win, lose = (a, b) if a[2] < b[2] else (b, a)
        assert lose[2] - win[2] >= MIN_DIFF, f"{a[0]} vs {b[0]} is too close to call"
        assert rnd(win[2]) < rnd(lose[2])
        self.win, self.lose = win, lose
        self.ans = ANS_SIDE[idx - 1]                         # which button is right
        self.opts = [win, lose] if self.ans == 0 else [lose, win]
        self.wj = self.ans
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        self.sc = Scale(win[2], lose[2])
        line = f"{self.opts[0][3]}, or {self.opts[1][3]}?"
        if self.first:
            line = f"{HOOK_LINE} Which capital is colder in January? {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.6)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        # the fall: both drop together from the top of the scale, the warmer one stops first
        self.span = self.sc.hi - win[2]
        self.t_stop = RACE[0] + (RACE[1] - RACE[0]) * inv_ease((self.sc.hi - lose[2]) / self.span)
        self.t_done = RACE[1]
        self.t_fact = RACE[1] + 0.3
        # pictures
        flag = ui["flag"]
        self.names, self.flags = {}, {}
        for j, o in enumerate(self.opts):
            self.flags[o[0]] = flag(o[1])
            self.names[o[0]] = bq.name_tag(o[0], flag(o[1]), OPT_COLS[j], 36)
        self.win_name = bq.name_tag(win[0], flag(win[1]), GREEN, 40)
        self.lose_name = bq.grey_tag(lose[0], flag(lose[1]))
        oflags = [flag(o[1]) for o in self.opts]
        self.btn = [ow.flag_button(o[0], oflags[j], OPT_COLS[j]) for j, o in enumerate(self.opts)]
        self.btn_ok = ow.flag_button(self.opts[self.ans][0], oflags[self.ans], rc.YES_COL, "✅")
        self.btn_off = ow.flag_button(self.opts[1 - self.ans][0], oflags[1 - self.ans].convert("LA").convert("RGBA"),
                                      rc.OFF_COL)
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(r["sticker"], 130)
        self.flake = emoji("❄️", 56)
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
                        (rv0 + 0.05, mv.sfx_whoosh(0.55, up=False), 0.7)]
        k, tk = 0, RACE[0] + 0.04
        while tk < RACE[1] - 0.03:                                   # the degrees ticking down
            self.sounds.append((rv0 + tk, mv.sfx_tick(high=k % 2 == 0), 0.35))
            k, tk = k + 1, tk + 0.075
        self.sounds += [(rv0 + self.t_stop, mv.sfx_pop(), 0.7), (rv0 + self.t_done, mq.sfx_pling(), 0.7),
                        (rv0 + self.t_done + 0.02, mv.sfx_pop(), 0.9), (rv0 + self.t_done + 0.04, mq.sfx_glitch(), 0.3)]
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
        self.flakes = [(rr.uniform(0, 2 * math.pi), rr.uniform(260, 520), rr.uniform(0.6, 1.1), rr.uniform(-200, 200))
                       for _ in range(12)]

    def temp(self, o, rv):
        """(temperature shown, stopped?) for city o, rv seconds after the drop; None before it."""
        if rv <= 0:
            return None, False
        u = ease_in_out(clamp((rv - RACE[0]) / (RACE[1] - RACE[0])))
        cur = self.sc.hi - u * self.span
        return max(cur, o[2]), cur <= o[2]

    def globe_view(self, t):
        """The globe behind spins all the time and whips round between rounds."""
        T = self.t0 + t
        lon = -40 + 8 * T + SPIN * (self.idx - 1)
        blur = 0.0
        if not self.first:
            k = clamp(t / self.fly)
            lon += SPIN * (ease_in_out(k) - 1)
            blur = math.sin(math.pi * k) * 0.9
        return G.unit(lon, 20), blur

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        c, blur = self.globe_view(t)
        R = ui["R"]
        if t > self.fly and rv < 0:
            R *= 1 + 0.02 * beat_pulse(T)
        im = ui["globe"].render(c, R, GC)
        ui["cmap"].draw(im, c, R, GC, None, 0.8, 0.0)
        im = mm.zoom_blur(im, blur)
        im = rgb_split(im, 22 * blur)
        im.alpha_composite(ui["shade"])
        im.alpha_composite(ui["dim"])
        done = rv > self.t_done
        draw_snow(im, ui["snow"], T, 1.5 * clamp((rv - self.t_done) / 0.3) if done else 0.0)
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, (W / 2, 1060)))
        out_k = 1.0
        if not self.last:
            out_k = 1 - ease_in_cubic(clamp((t - (self.dur - 0.3)) / 0.25))
        wx = BTN_X[self.wj]
        sc = self.sc
        if done:                                                     # icy sunburst behind the winner
            kb = clamp((rv - self.t_done) / 0.3) * out_k
            if kb > 0.01:
                bs = ui["burst_ice"].rotate(rv * 30, Image.BICUBIC)
                paste_center(im, bs, wx, 1080, 0.7 * kb)
        # the freezing line
        if sc.lo < 0 <= sc.hi:
            y0 = sc.y(0)
            ka = (1.0 if self.first else clamp((t - self.show_at) / 0.3)) * out_k
            if ka > 0.01:
                d = ImageDraw.Draw(im)
                for x in range(110, W - 110, 36):
                    d.line((x, y0, min(x + 22, W - 110), y0), fill=(150, 230, 255, int(230 * ka)), width=5)
        # thermometers, their scales and the tags above them
        late = []
        for j, o in enumerate(self.opts):
            cx = BTN_X[j]
            ki = 1.0 if self.first else ease_out_back(clamp((t - self.show_at - 0.1 * j) / 0.3), 1.8)
            ki *= out_k
            if ki <= 0.01:
                continue
            is_win = o is self.win
            v, stopped = self.temp(o, rv)
            if v is None:
                level = sc.y(sc.hi - 0.35 * (sc.hi - sc.lo) * (0.5 + 0.5 * math.sin(T * 2.4 + j * 2.1)) * 0.25)
                col = (235, 60, 60)
                for jj, bb in enumerate(self.count_beats):           # the liquid jumps on the beat
                    tb = t - bb * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        level -= 16 * (1 - ease_out_cubic(tb / 0.3))
            else:
                level = sc.y(v)
                col = temp_col(v)
            frost = clamp((rv - self.t_done) / 0.3) if (done and is_win) else 0.0
            grey = clamp((rv - self.t_done) / 0.3) if (done and not is_win) else 0.0
            if ki < 0.999:                                           # pops in: grows from the bulb
                lay = Image.new("RGBA", (W, H))
                draw_thermo(lay, cx, level, col, sc, frost, grey)
                box = (int(cx - 110), TUBE_TOP - 30, int(cx + 110), BULB_Y + BULB_R + 50)
                piece = lay.crop(box)
                s = max(0.01, ki)
                piece = piece.resize((max(1, int(piece.width * s)), max(1, int(piece.height * s))), Image.BILINEAR)
                im.alpha_composite(piece, (int(cx - piece.width / 2), int(box[3] - piece.height)))
            else:
                draw_thermo(im, cx, level, col, sc, frost, grey)
            # tick labels on the outer side
            v_ = sc.lo
            while v_ <= sc.hi and ki > 0.9:
                if v_ % 5 == 0:
                    lb = tick_label(v_)
                    lx = cx - TUBE_W / 2 - 22 - lb.width / 2 if j == 0 else cx + TUBE_W / 2 + 22 + lb.width / 2
                    paste_center(im, lb, lx, sc.y(v_), 0.9)
                v_ += 5
            # the tag: name + temperature
            if v is None:
                pill = temp_pill("??°C", OPT_COLS[j], em="🌡️")
                name = self.names[o[0]]
            elif not done:
                pill = temp_pill(deg(v), OPT_COLS[j], em="🌡️")
                name = self.names[o[0]]
            elif is_win:
                pill = temp_pill(deg(o[2]), ICE, 50, em="🥶", sub=fahr(o[2]))
                name = self.win_name
            else:
                pill = temp_pill(deg(o[2]), OFF_COL, 40, em="🌡️", sub=fahr(o[2]))
                name = self.lose_name
            tg = stack(name, pill)
            s = clamp(ki, 0, 1.3) * (1 + 0.03 * beat_pulse(T))
            if rv <= 0:
                for jj, bb in enumerate(self.count_beats):
                    tb = t - bb * B
                    if 0 <= tb < 0.2 and (j + jj) % 2 == 0:
                        s *= 1 + 0.07 * (1 - tb / 0.2)
            else:
                ts = rv - (self.t_done if is_win else self.t_stop)
                if stopped and 0 <= ts < 0.3:
                    s *= 1 + 0.22 * (1 - ease_out_cubic(ts / 0.3))
            p_ = scaled(tg, s)
            x = min(max(cx, p_.width / 2 + 14), W - p_.width / 2 - 14)
            a = 1.0 if not (done and not is_win) else 1 - 0.25 * clamp((rv - self.t_done) / 0.3)
            if is_win and rv > 0:
                late.append((p_, x, TAG_Y))
            else:
                paste_center(im, p_, x, TAG_Y, a)
        for p_, x, y in late:
            paste_center(im, p_, x, y)
        # frozen: rings and snowflakes burst off the winner
        if done:
            td = rv - self.t_done
            for m in range(3):
                kr = clamp((td - m * 0.08) / 0.5)
                if 0 < kr < 1:
                    cap.ring(im, wx, 1080, 80 + 260 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else (130, 225, 255),
                             255 * (1 - kr), 10 - 2 * m, 1.0)
            if td < 1.2:
                for ang, dist, sz, spin in self.flakes:
                    k = ease_out_cubic(clamp(td / 0.9))
                    fx, fy = wx + math.cos(ang) * dist * k, 1080 + math.sin(ang) * dist * k * 0.9 + 120 * td * td
                    a = 1 - clamp((td - 0.6) / 0.6)
                    if a > 0.01:
                        paste_center(im, scaled(self.flake, sz).rotate(spin * td, Image.BICUBIC, expand=True), fx, fy, a)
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
                sc_ = 1 + 0.5 * (1 - ease_out_cubic(rv / 0.25)) if 0 < rv < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc_), x1 - stk.width / 2 + 10, 288)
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
            sc_ = 1 + 1.0 * (1 - ease_out_cubic(tb / 0.16))
            a = clamp(tb / 0.06) * (1 - clamp((tb - self.fly + 0.05) / 0.25))
            paste_center(im, mx.fit(scaled(self.banner, sc_), 1040).rotate(-4, Image.BICUBIC, expand=True), W / 2,
                         COUNT_XY[1], a)
        for j, bb in enumerate(self.count_beats):
            tb = t - bb * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc_ = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc_).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), *COUNT_XY, a * 0.92)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.12 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if rv > 0:
            tc = rv - 0.3
            if tc > 0:                                       # confetti (icy colours) from the button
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
            if 0 <= td < 0.25:                               # the freeze: icy flash and a jolt
                im.alpha_composite(Image.new("RGBA", (W, H), (190, 235, 255, int(120 * (1 - td / 0.25)))))
                im = shake(im, 16 * (1 - td / 0.25), t)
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
    tts = ColdTTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    globe = G.GlobeRenderer(W, H, world)
    flags = {}

    def flag(fc):
        if fc not in flags:
            flags[fc] = Image.open(os.path.join(FLAG_DIR, fc + ".png")).convert("RGBA")
        return flags[fc]

    ui = {"globe": globe, "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "burst_ice": mq.sunburst(600, (150, 230, 255)),
          "flag": flag, "card": question_card(), "R": 640.0, "dim": Image.new("RGBA", (W, H), (6, 18, 52, 80)),
          "vs": vs_badge(), "snow": make_snow()}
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
    r = scenes[-1]                                           # Seoul or Reykjavik?
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(rtext("WHICH CAPITAL IS", 112, stroke=12), 1000).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 330)
    paste_center(im, mx.fit(join(rtext("COLDER?", 150, fill=(130, 225, 255), stroke=13), emoji("🥶", 130), gap=14),
                            1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 500)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_colder_capital_quiz.mp4"))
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
        w, lo = sc.win, sc.lose
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {w[0]} {deg(w[2])} ({w[2]:+.1f}, "
              f"{fahr(w[2])}) colder than {lo[0]} {deg(lo[2])} ({lo[2]:+.1f}, {fahr(lo[2])}) by {lo[2] - w[2]:.1f}°C;"
              f" scale {sc.sc.lo}..{sc.sc.hi}, warmer one stops at {sc.t_stop:.2f}s  (button {sc.ans + 1})")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "colder_capital_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"cc_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_colder_capital")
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
