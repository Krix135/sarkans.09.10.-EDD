#!/usr/bin/env python3
""""IS THIS REALLY THE CAPITAL?" Short (1080x1920): YES or NO, 7 rounds, no intro and no ending screen.

Each round the globe flies to a country and a pink "?" dot drops onto one of its cities. The question card
asks if that city is really the capital (with the country's flag), and there are two big buttons, YES and
NO. A 3-2-1 runs on the beat (camera punches, the buttons bounce, heartbeat and a red flash on the danger
levels). On the drop:
  YES -> a green pin slams onto the city with a light beam, shockwaves and its gold capital tag, and the
         famous city people pick instead shows up as a grey dot;
  NO  -> the city's dot turns into a red cross and shakes, then the pin slams onto the real capital.
The right button flies to the middle over a sunburst, the wrong one falls away, the country fills with
its flag, confetti in the flag's colours, a fun fact. Frame one is round 1 with the hook "ONLY 1% GET #7";
one like call-out after round 3; the video ends on round 7. The countries are all new for the channel
(the capital quiz parts 1 and 2 used the classic Sydney/Canberra traps).

Engine, sprites and sounds from make_capital_quiz.py. Borders: Natural Earth (public domain).
Flags: public domain.

    python3 make_real_capital_quiz.py
    python3 make_real_capital_quiz.py --stills 1,4.5,9
    python3 make_real_capital_quiz.py --cover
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

import globe as G  # noqa: E402
import make_capital_quiz as cap  # noqa: E402
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_country_quiz as mcq  # noqa: E402
import make_pin_country_quiz as pq  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
GC = (540, 1000)                     # map centre
CARD_Y = 440
NUM_Y = 680
BTN_X = (285, 795)
BTN_Y = 1478
FACT_Y = 1612
HOOK_Y = 1745
CTA_Y = 1660
FLY_BEATS = 3
TAIL_BEATS = 5                       # beats after the reveal
CTA_AFTER, CTA_BEATS = (3,), 4
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN, RED = pq.GREEN, pq.RED
YES_COL, NO_COL, OFF_COL = (30, 170, 90), (225, 50, 70), (92, 92, 116)
MAX_R = 17000

CITIES = {  # (lon, lat)
    "ST. PETERSBURG": (30.36, 59.93), "MOSCOW": (37.62, 55.76),
    "BONN": (7.10, 50.74), "BERLIN": (13.40, 52.52),
    "AMSTERDAM": (4.90, 52.37), "THE HAGUE": (4.30, 52.07),
    "KARACHI": (67.00, 24.86), "ISLAMABAD": (73.05, 33.68),
    "BELMOPAN": (-88.76, 17.25), "BELIZE CITY": (-88.19, 17.50),
    "DAR ES SALAAM": (39.21, -6.79), "DODOMA": (35.75, -6.16),
    "PORTO-NOVO": (2.63, 6.50), "COTONOU": (2.42, 6.37),
}
# map code, flag, country, asked city, the other city (the real capital, or the famous one people pick),
# is the asked city the capital?, tier, fact, fact emoji, spoken country, spoken city, spoken answer, sticker
ROUNDS = [
    ("RUS", "RU", "RUSSIA", "ST. PETERSBURG", "MOSCOW", False, "EASY",
     "St. Petersburg WAS the capital for about 200 years", "👑", "Russia", "Saint Petersburg",
     "No! It's Moscow!", "😎"),
    ("DEU", "DE", "GERMANY", "BONN", "BERLIN", False, "EASY",
     "Bonn was West Germany's capital until 1990", "📜", "Germany", "Bonn", "No! It's Berlin!", "🔥"),
    ("NLD", "NL", "THE NETHERLANDS", "AMSTERDAM", "THE HAGUE", True, "MEDIUM",
     "it is, but the government sits in The Hague", "🏛", "the Netherlands", "Amsterdam",
     "Yes! It's Amsterdam!", "🤯"),
    ("PAK", "PK", "PAKISTAN", "KARACHI", "ISLAMABAD", False, "MEDIUM",
     "Islamabad was built in the 1960s to be the capital", "🏗", "Pakistan", "Karachi", "No! It's Islamabad!",
     "😳"),
    ("BLZ", "BZ", "BELIZE", "BELMOPAN", "BELIZE CITY", True, "HARD",
     "it was built after a hurricane hit Belize City in 1961", "🌀", "Belize", "Belmopan", "Yes! Belmopan!",
     "😱"),
    ("TZA", "TZ", "TANZANIA", "DAR ES SALAAM", "DODOMA", False, "INSANE",
     "Tanzania's parliament moved to Dodoma in 1996", "📜", "Tanzania", "Dar es Salaam", "No! It's Dodoma!",
     "💀"),
    ("BEN", "BJ", "BENIN", "PORTO-NOVO", "COTONOU", True, "IMPOSSIBLE",
     "Cotonou is bigger, but Porto-Novo is the official capital", "🤯", "Benin", "Porto-Novo",
     "Yes! Porto-Novo!", "👑"),
]
N = len(ROUNDS)
HOOK_LINE = f"Only one percent get number {('zero one two three four five six seven eight nine ten').split()[N]}!"


def fit(im, max_w=960):
    return scaled(im, min(1.0, max_w / im.width))


def view_for(world, code, names):
    """Centre between the cities; zoom in on the country, but keep the cities apart and on screen."""
    pts = np.array([G.unit(*CITIES[n]) for n in names])
    c = pts.mean(0)
    c /= np.linalg.norm(c)
    east, up, _ = G.frame_axes(c)
    r_cities = min(360 / max(np.abs(pts @ east).max(), 1e-3), 250 / max(np.abs(pts @ up).max(), 1e-3))
    sep = math.acos(min(1.0, float(pts[0] @ pts[1])))
    ci = world.codes.index(code)
    idx = np.nonzero(world.owner == ci)[0]
    big = max(world.lens[i] for i in idx)
    cp = np.concatenate([world.P[world.starts[i]:world.starts[i] + world.lens[i]] for i in idx
                         if world.lens[i] >= 0.05 * big])
    cp = cp[cp @ c > 0.6]                                    # only the part of the country near the cities
    r_country = min(430 / max(np.abs(cp @ east).max(), 1e-3), 340 / max(np.abs(cp @ up).max(), 1e-3))
    return c, float(np.clip(min(r_cities, max(r_country, 200 / max(sep, 1e-4))), 650, MAX_R))


def question_card(city, country, flag):
    a = fit(join(rtext("IS", 66, stroke=7), rtext(city, 96, fill=GOLD, stroke=9), gap=20), 900)
    fl = flag.copy()
    fl.thumbnail((104, 70), Image.LANCZOS)
    fb = Image.new("RGBA", (fl.width + 8, fl.height + 8), (255, 255, 255, 255))
    fb.paste(fl, (4, 4))
    b = fit(join(rtext("the capital of", 46, fill=(215, 220, 245), stroke=5), rtext(country + "?", 62, stroke=6),
                 fb, gap=16), 900)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 36, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 14 + a.height / 2)
    paste_center(card, b, card.width / 2, 20 + a.height + b.height / 2)
    return card


def yn_button(yes, col=None):
    w, h = 470, 128
    col = col or (YES_COL if yes else NO_COL)
    body = join(emoji("✅" if yes else "❌", 66), rtext("YES" if yes else "NO", 80, stroke=7), gap=18)
    card = rounded_card(w, h, 34, col + (255,), outline=(255, 255, 255, 255), width=6)
    paste_center(card, body, w / 2, h / 2)
    out = Image.new("RGBA", (w + 30, h + 34))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((15, 24, 15 + w, 24 + h), 34, fill=(0, 0, 20, 150))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    out.alpha_composite(card, (15, 10))
    return out


def city_label(name, edge, size=44, fill=INK + (238,), col=(255, 255, 255)):
    t = rtext(name, size, fill=col, stroke=5)
    card = rounded_card(t.width + 40, t.height + 14, (t.height + 14) // 2, fill, outline=edge + (255,), width=4)
    paste_center(card, t, card.width / 2, card.height / 2)
    return card


def sfx_buzzer():
    t = np.arange(int(0.42 * SR)) / SR
    x = np.sign(np.sin(2 * np.pi * 98 * t)) * 0.5 + np.sign(np.sin(2 * np.pi * 147 * t)) * 0.35
    return mv.lowpass(x, 1800) * np.minimum(1, t / 0.01) * np.exp(-t * 3.5) * 0.8


def rect(x, y, im, pad=8):
    return (x - im.width / 2 - pad, y - im.height / 2 - pad, x + im.width / 2 + pad, y + im.height / 2 + pad)


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def place_tag(x, y, tag, pin_h, avoid):
    """The capital's gold tag: above the pin, else below the city, else beside it; never over `avoid`."""
    def clampxy(tx, ty):
        return (min(max(tx, tag.width / 2 + 20), W - tag.width / 2 - 20),
                min(max(ty, CARD_Y + 175), BTN_Y - 100 - tag.height / 2))
    cands = [(x, y - pin_h - 50), (x, y + tag.height / 2 + 34), (x + tag.width / 2 + 50, y - pin_h / 2),
             (x - tag.width / 2 - 50, y - pin_h / 2)]
    for tx, ty in cands:
        tx, ty = clampxy(tx, ty)
        if not any(overlaps(rect(tx, ty, tag), a) for a in avoid):
            return tx, ty
    return clampxy(*cands[0])


def place_label(x, y, lab, dx, dy, gap=34):
    """Where a city's name goes: on the side facing away from (dx, dy)."""
    if abs(dx) > abs(dy) * 1.3:
        lx, ly = x - math.copysign(lab.width / 2 + gap, dx), y
    else:
        lx, ly = x, y - math.copysign(lab.height / 2 + gap, dy if abs(dy) > 1 else 1)
    return (min(max(lx, lab.width / 2 + 16), W - lab.width / 2 - 16),
            min(max(ly, CARD_Y + 170 + lab.height / 2), BTN_Y - 110 - lab.height / 2))


# ----------------------------------------------------------------------------
# a round
# ----------------------------------------------------------------------------
class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        (code, fcode, cname, asked, other, yes, tier, fact, femoji, s_country, s_city, said, stick) = r
        self.idx, self.ui, self.tier, self.yes = idx, ui, tier, yes
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"Is {s_city} the capital of {s_country}?"
        if self.first:
            line = f"{HOOK_LINE} {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (3.6 if self.first else 2.1)
        c0 = max(FLY_BEATS + 2, math.ceil((0.12 + q_len) / B))       # a beat to think after the question
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        world = ui["globe"].world
        self.target = world.codes.index(code)
        _, self.near, _ = world.country(code)
        c, R = view_for(world, code, (asked, other))
        self.view = (c, R)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal)
        self.p_ask, self.p_other = G.unit(*CITIES[asked]), G.unit(*CITIES[other])
        self.p_cap = self.p_ask if yes else self.p_other
        self.land = 0.0 if yes else 0.28                     # when the pin starts to fall, after the reveal
        self.end_view = (G.slerp(c, self.p_cap, 0.35), R * 1.18)
        self.dot = scaled(cap.dot_sprite("?", PINK), 1.35)
        self.grey_dot = scaled(cap.dot_sprite("", (150, 150, 172)), 0.75)
        self.pin = pq.pin_sprite("", GREEN, "⭐")
        self.shadow = pq.pin_shadow()
        self.lab_ask = city_label(asked, PINK)
        self.lab_wrong = city_label(asked, RED, fill=(70, 20, 35, 235), col=(255, 200, 205))
        self.lab_other = city_label(other, (150, 150, 172), 36, col=(215, 215, 230))
        self.cap_tag = cap.capital_tag(asked if yes else other)
        self.xmark = emoji("❌", 66)
        self.flag = Image.open(os.path.join(FLAG_DIR, fcode + ".png")).convert("RGBA")
        self.fcols = mm.flag_colours(self.flag)
        self.card = question_card(asked, cname, self.flag)
        self.btn = {True: yn_button(True), False: yn_button(False)}
        self.btn_off = yn_button(not yes, OFF_COL)
        fs = 40
        while rfont(fs).getlength(fact) > 800 and fs > 26:
            fs -= 1
        body = join(emoji(femoji, 48), rtext(fact, fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(stick, 130)
        self.col, e = TIERS[tier]
        self.count = rtext(f"{idx}/{N}", 46, fill=GOLD if self.danger else (255, 255, 255), stroke=5)
        self.tag = rounded_card(int(rfont(30).getlength(tier)) + 44, 48, 24, self.col + (255,), outline=INK + (255,),
                                width=3)
        ImageDraw.Draw(self.tag).text((self.tag.width / 2, 25), tier, font=rfont(30), fill=INK, anchor="mm")
        self.level_up = tier != prev_tier and idx > 1
        self.banner = None
        if self.level_up:
            self.banner = join(rtext("ONLY 1% KNOW THIS" if tier == "IMPOSSIBLE" else f"{tier}!",
                                     72 if tier == "IMPOSSIBLE" else 92, fill=self.col, stroke=9), emoji(e, 90))
            self.sounds += [(0.0, mq.sfx_glitch(), 0.9), (0.02, mq.sfx_boom(), 0.6), (0.05, mq.sfx_levelup(), 0.6)]
        self.opener = fit(join(rtext(f"ONLY 1% GET #{N}", 88, fill=PINK, stroke=9), emoji("💀", 90)), 960) \
            if self.first else None
        self.nums = {k: rtext(str(k), 170, fill=PINK if k == 1 else (255, 255, 255), stroke=14) for k in (1, 2, 3)}
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        self.drop_at = self.fly - 0.3
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        # sounds
        if not self.first:
            self.sounds.append((0.0, mv.sfx_whoosh(0.5), 0.8))
        self.sounds += [(self.drop_at + 0.12, mv.sfx_pop(), 0.8), (self.drop_at + 0.12, mv.sfx_click(), 0.4)]
        for at in self.btn_at:
            self.sounds.append((at + 0.1, mv.sfx_click(), 0.45))
        for j, b in enumerate(self.count_beats):
            self.sounds += [(b * B, mq.sfx_tock(high=j == 2), 1.0), (b * B, mv.sfx_click(), 0.5)]
            if self.danger:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds.append((self.count_beats[-1] * B, mq.sfx_boom(), 0.6))
        self.sounds.append((self.reveal - 1.2 * B, mv.sfx_riser(1.2 * B), 0.6))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0 + 0.02, mq.sfx_glitch(), 0.4),
                        (rv0 + 0.25, mv.sfx_whoosh(0.35), 0.5)]
        if yes:
            self.sounds += [(rv0, mv.sfx_ding(), 1.0), (rv0 + 0.05, mq.sfx_pling(), 0.6), (rv0 + 0.22, mq.sfx_boom(), 0.5),
                            (rv0 + 0.45, mv.sfx_pop(), 0.7)]
        else:
            self.sounds += [(rv0, sfx_buzzer(), 0.75), (rv0 + self.land + 0.2, mv.sfx_ding(), 1.0),
                            (rv0 + self.land + 0.22, mq.sfx_boom(), 0.7), (rv0 + self.land + 0.25, mq.sfx_pling(), 0.6),
                            (rv0 + self.land + 0.45, mv.sfx_pop(), 0.7)]
        if not self.last:
            self.sounds.append((self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6))
        if tts:
            v_a = tts.say(said, speed=1.12)
            self.voices.append((0.12, v_q))
            self.voices.append((self.reveal + 0.08, v_a))
            if self.cta:                                     # the like call-out waits for the answer
                self.cta_at = max(self.cta_at, 0.08 + len(v_a) / SR + 0.2)
                self.voices.append((self.reveal + self.cta_at, tts.say(mc.CTA_LINE, speed=1.12)))
        if self.cta:
            self.cta_card = rounded_card(820, 196, 98, INK + (238,), outline=PINK + (255,), width=6)
            paste_center(self.cta_card, rtext(f"GOT {idx}/{idx} SO FAR?", 52, fill=GOLD, stroke=5), 490, 64)
            paste_center(self.cta_card, rtext("LIKE THIS VIDEO!", 64, stroke=6), 490, 132)
            self.thumb = emoji("👍", 132)
            ca = self.reveal + self.cta_at
            self.sounds += [(ca, mv.sfx_pop(), 0.9), (ca + 0.02, mq.sfx_pling(), 0.5), (ca + 0.45, mv.sfx_click(), 0.8)]
        rr = random.Random(idx * 37)
        self.conf = [(rr.uniform(-1, 1) * 700, rr.uniform(-1350, -450), rr.randint(12, 26), rr.choice(self.fcols),
                      rr.uniform(0, 3)) for _ in range(70)]

    def camera(self, t):
        rv = t - self.reveal
        if rv <= 0:
            return self.cam.at(t)
        c0, R0, _ = self.cam.at(self.reveal - 1e-3)
        k = ease_in_out(clamp((rv - self.land - 0.2) / 0.8))
        c1, R1 = self.end_view
        return G.slerp(c0, c1, k), math.exp(math.log(R0) + (math.log(R1) - math.log(R0)) * k), 0.0

    def render(self, t, header=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        c, R, blur = self.camera(t)
        if t > self.fly and rv < 0:
            R *= 1 + 0.03 * beat_pulse(T)
            for b in self.count_beats:                       # camera punch on every count beat
                tb = t - b * B
                if 0 <= tb < 0.25:
                    R *= 1 + (0.09 if self.danger else 0.06) * (1 - ease_out_cubic(tb / 0.25))
        rl = rv - self.land                                  # time since the pin started to fall
        hl = clamp((rl - 0.3) / 0.2) if rv > 0 else 0.0
        fa = 0.92 * clamp((rl - 0.4) / 0.3) if rv > 0 else 0.0
        im = ui["globe"].render(c, R, GC, self.near if hl > 0 else None, hl, self.flag, fa)
        if hl > 0:
            ui["cmap"].draw(im, c, R, GC, self.target, 0.8 * (1 - 0.5 * clamp((rl - 0.3) / 0.4)), 0.0)
        else:
            ui["cmap"].draw(im, c, R, GC, None, 0.8, 0.0)
        im = mm.zoom_blur(im, blur)
        im = rgb_split(im, 22 * blur)
        im.alpha_composite(ui["shade"])
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        ax, ay, avis = cap.project(self.p_ask, c, R, GC)
        ox, oy, ovis = cap.project(self.p_other, c, R, GC)
        td = t - self.drop_at
        # the other city: a grey dot on YES rounds (the famous one people pick)
        if self.yes and rv > 0.55 and ovis:
            k = ease_out_back(clamp((rv - 0.55) / 0.25), 2.0)
            paste_center(im, scaled(self.grey_dot, k), ox, oy)
            lx, ly = place_label(ox, oy, self.lab_other, ax - ox, ay - oy, 26)
            paste_center(im, scaled(self.lab_other, k), lx, ly)
        # the asked city
        if td > 0 and avis:
            tl = td - 0.12
            if 0 < tl < 0.45:
                cap.ring(im, ax, ay, 14 + 90 * ease_out_cubic(tl / 0.45), PINK, 255 * (1 - tl / 0.45), 6, 1.0)
            lx, ly = place_label(ax, ay, self.lab_ask, ox - ax, oy - ay)
            if rv <= 0:
                for b in self.count_beats:
                    tb = t - b * B
                    if 0 <= tb < 0.4:
                        cap.ring(im, ax, ay, 26 + 70 * ease_out_cubic(tb / 0.4), (255, 255, 255), 200 * (1 - tb / 0.4),
                                 5, 1.0)
                s = ease_out_back(clamp(td / 0.25), 2.4) * (1 + 0.1 * beat_pulse(T))
                if s > 0.01:
                    paste_center(im, scaled(self.dot, s), ax, ay)
                kl = ease_out_back(clamp((td - 0.15) / 0.25), 2.0)
                if kl > 0.01:
                    paste_center(im, scaled(self.lab_ask, kl), lx, ly)
            elif not self.yes:                               # wrong: a red cross that shakes
                sh = 12 * math.sin(rv * 70) * (1 - clamp(rv / 0.35))
                paste_center(im, self.grey_dot, ax + sh, ay)
                kx = ease_out_back(clamp(rv / 0.2), 2.6)
                paste_center(im, scaled(self.xmark, kx), ax + sh, ay)
                paste_center(im, self.lab_wrong, lx + sh, ly)
            else:
                la = 1 - clamp(rv / 0.2)                     # the gold capital tag takes over
                paste_center(im, self.dot, ax, ay)
                if la > 0:
                    paste_center(im, self.lab_ask, lx, ly, la)
        # the capital: beam, shockwaves, a pin slams down, its tag
        cap_xy = (ax, ay) if self.yes else (ox, oy)
        cvis = avis if self.yes else ovis
        if rv > 0 and rl > 0 and cvis:
            x, y = cap_xy
            ba = clamp(rl / 0.05) * (1 - clamp(rl / 0.9))
            if ba > 0.01:
                paste_center(im, ui["beam"], x, y - 650, ba)
            for j in range(3):
                tl = rl - 0.09 * j
                if 0 < tl < 0.5:
                    cap.ring(im, x, y, 20 + 190 * ease_out_cubic(tl / 0.5), GREEN, 255 * (1 - tl / 0.5), 9, 0.42)
            kp = clamp(rl / 0.22)
            fall = (1 - ease_out_back(kp, 2.0)) * 700
            paste_center(im, self.shadow, x, y, kp)
            sp = scaled(self.pin, 1.0 + 0.04 * beat_pulse(T))
            im.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height - fall)))
            kt = ease_out_back(clamp((rl - 0.4) / 0.25), 2.0)
            if kt > 0.01:
                if self.yes:
                    avoid = [rect(*place_label(ox, oy, self.lab_other, ax - ox, ay - oy, 26), self.lab_other)]
                else:
                    avoid = [rect(*place_label(ax, ay, self.lab_ask, ox - ax, oy - ay), self.lab_wrong),
                             (ax - 40, ay - 40, ax + 40, ay + 40)]
                tx, ty = place_tag(x, y, self.cap_tag, sp.height, avoid)
                paste_center(im, scaled(self.cap_tag, kt), tx, ty)
        d = ImageDraw.Draw(im)
        if header:
            paste_center(im, self.count, 92, 222)
            x0, x1, y, bh = 160, 1000, 222, 22
            frac = 1.0 if t < self.fly else max(0.0, 1 - (t - self.fly) / (self.reveal - self.fly))
            d.rounded_rectangle((x0 - 5, y - bh / 2 - 5, x1 + 5, y + bh / 2 + 5), 16, fill=INK + (235,))
            colr = (255, 255, 255) if frac > 0.6 else CYAN if frac > 0.3 else PINK
            if frac > 0.01:
                d.rounded_rectangle((x0, y - bh / 2, x0 + (x1 - x0) * frac, y + bh / 2), 11, fill=colr + (255,))
            paste_center(im, self.tag, x0 + self.tag.width / 2, 285)
            nk = self.idx if rv > 0 else self.idx - 1
            if nk > 0:
                sc = 1 + 0.5 * (1 - ease_out_cubic(rv / 0.25)) if 0 < rv < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc), x1 - stk.width / 2 + 10, 288)
        kc = 1.0 if self.first else ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if kc > 0.01:
            paste_center(im, scaled(self.card, kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y)
        # YES / NO
        cta_on = self.cta and rv > self.cta_at
        for j, val in enumerate((True, False)):
            gx = BTN_X[j]
            kin = 1.0 if self.first else ease_out_back(clamp((t - self.btn_at[j]) / 0.3), 1.8)
            if kin <= 0.01:
                continue
            if rv <= 0:
                s = kin
                for jj, b in enumerate(self.count_beats):    # the buttons take turns to bounce on the beats
                    tb = t - b * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        s *= 1 + 0.08 * (1 - ease_out_cubic(tb / 0.3))
                paste_center(im, scaled(self.btn[val], s), gx, BTN_Y)
            elif val == self.yes:
                k = ease_out_cubic(clamp(rv / 0.3))
                px = gx + (W / 2 - gx) * k
                s = 1 + 0.18 * ease_out_back(clamp(rv / 0.3), 2.0) + 0.02 * beat_pulse(T)
                bs = ui["burst"].rotate(rv * 50, Image.BICUBIC)
                paste_center(im, scaled(bs, 0.9), px, BTN_Y, 0.85 * clamp(rv / 0.15))
                paste_center(im, scaled(self.btn[val], s), px, BTN_Y)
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
            paste_center(im, fit(scaled(self.banner, sc), 1040).rotate(-4, Image.BICUBIC, expand=True), W / 2,
                         NUM_Y, a)
        for j, b in enumerate(self.count_beats):
            tb = t - b * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y, a * 0.9)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.12 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if rv > 0:
            if rl > 0.2 and cvis:                            # confetti when the pin lands
                cx, cy = cap_xy
                tc = rl - 0.2
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = cx + vx * tc, cy + vy * tc + 2400 * tc * tc
                    if py < H:
                        w2 = sz * abs(math.cos(spin + tc * 9))
                        d = ImageDraw.Draw(im)
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=INK + (255,))
            sk = ease_out_back((rv - 0.6) / 0.25, 2.2)
            if sk > 0.01:
                paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                             935, 1290)
            fk = ease_out_back((rv - 0.8) / 0.3)
            if fk > 0.01 and not cta_on:
                paste_center(im, scaled(self.fact, fk), W / 2, FACT_Y)
            fl = 1 - clamp(rv / 0.14)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), ((255, 255, 255) if self.yes else (255, 60, 80)) +
                                             (int((190 if self.yes else 120) * fl),)))
            im = shake(im, 28 * (1 - rv / 0.35) if rv < 0.35 else 0, t)
            if rv < 0.18:
                im = rgb_split(im, 16 * (1 - rv / 0.18))
            if 0.22 < rl < 0.4:                              # second punch when the pin lands
                im = shake(im, 14 * (1 - (rl - 0.22) / 0.18), t)
        else:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.15:
                    im = shake(im, 14 * (1 - tb / 0.15), t)
                    im = rgb_split(im, 10 * (1 - tb / 0.15))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:                # red flash on the last count
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 30, 60, int(90 * (1 - tb / 0.2)))))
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
        if self.level_up and t < 0.35:
            im = glitch(im, 1 - t / 0.35, int(t * 30) + self.idx * 7)
        out = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if out > 0 and not self.last:
            im = rgb_split(im, 20 * out)
        return im


def build(voice="am_adam"):
    tts = mv.TTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    globe = G.GlobeRenderer(W, H, world)
    ui = {"globe": globe, "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "cmap": mcq.ColourMap(world), "beam": pq.light_beam(), "burst": mq.sunburst(620, GREEN)}
    rounds, view, prev = [], (G.unit(5, 42), 640.0), ROUNDS[0][6]
    for i, r in enumerate(ROUNDS, 1):
        sc = Round(i, r, view, prev, ui, tts)
        rounds.append(sc)
        view, prev = sc.end_view, r[6]
    starts, t = [], 0.0
    for sc in rounds:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return rounds, starts, t, ui


def make_cover(scenes, ui, path):
    r = scenes[2]                                            # Amsterdam: everyone says The Hague
    im = r.render(r.count_beats[0] * B - 0.25, header=False)
    paste_center(im, fit(join(rtext("IS THIS REALLY", 92, stroke=9), rtext("THE CAPITAL?", 92, fill=GOLD, stroke=9),
                              emoji("🤔", 88), gap=14), 1010).rotate(-3, Image.BICUBIC, expand=True), W / 2, 200)
    paste_center(im, fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_real_capital_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    quiet = a.stills or a.cover
    scenes, starts, total, ui = build(a.voice if not quiet else "none")
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        print(f"  {sc.idx}: start {sc.t0:5.2f}  count {sc.t0 + sc.count_beats[0] * B:5.2f}  "
              f"reveal {sc.t0 + sc.reveal:5.2f}  R {sc.view[1]:.0f}")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "real_capital_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"rc_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_real_capital")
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
