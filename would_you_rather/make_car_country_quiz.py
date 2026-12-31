#!/usr/bin/env python3
""""WHICH COUNTRY IS THIS CAR BRAND FROM?" Short (1080x1920), the spinning-globe look.

No intro: frame one is already round 1. Each round the brand's logo pops onto a white card in front of the
slowly spinning, colourful globe, with the brand's name under it, letter tiles for the country and a 3-2-1
on the beat. On the drop the logo card flies up to the corner, the globe whips round (fast, with motion
blur) and zooms in on the country, which rises off the map filled with its flag; the flag pops up next to
the logo, the tiles flip to the country's name and a fun fact appears. The next round zooms back out into
the spinning globe. Easy to impossible; #8 is the "only 1%" one (red alert, 5-4-3-2-1). One like call-out
after round 3; no score screen, it ends on #8. About 46 seconds.

Logos: car_logos/<key>.png (not committed: they're the brands' trademarks). Borders: Natural Earth (public
domain). Flags: public domain.

    python3 make_car_country_quiz.py
    python3 make_car_country_quiz.py --stills 0,5,9
    python3 make_car_country_quiz.py --cover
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
import make_club_quiz as cq  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_map_quiz_crazy as mc  # noqa: E402
import make_minecraft_quiz as mq  # noqa: E402
import make_missing_country_quiz as mcq  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
GC = (540, 1060)                     # the globe's centre
R0 = 440                             # the globe's radius while it spins
CARD_Y = 440
LOGO_C = (540, 985)
LOGO_BOX = 430
BADGE = (196, 728, 0.42)             # where the logo card goes after the reveal (x, y, scale)
FLAG_C = (884, 728)
NUM_Y = 625
NAME_Y = 1318
mm.TILE_Y = 1468
FACT_Y = 1640
CTA_Y = 1655
SPIN = 1.0                           # seconds the globe takes to spin round to the country
GUESS = 7                            # beats from the logo appearing to the answer
POST = 5                             # beats after the answer
TIERS = mc.TIERS
CTA_AFTER, CTA_LINE = (3,), "Got them all? Hit like!"
LOGO_DIR = os.path.join(HERE, "car_logos")
FLAG_DIR = os.path.join(HERE, "flags")

ROUNDS = [  # logo key, brand name, map code, flag, country, fact emoji, fact, tier, prompt, spoken answer, sticker
    ("ferrari", "FERRARI", "ITA", "IT", "ITALY", "🏭", "every Ferrari road car is built in Maranello", "EASY",
     "Which country is this car brand from?", "Italy!", "😎"),
    ("toyota", "TOYOTA", "JPN", "JP", "JAPAN", "🏆", "the best-selling carmaker in the world", "EASY", "Next!",
     "Japan!", "🔥"),
    ("ford", "FORD", "USA", "US", "USA", "🏭", "it built cars on the first moving assembly line", "EASY",
     "Too easy?", "The USA!", "🤔"),
    ("volvo", "VOLVO", "SWE", "SE", "SWEDEN", "🔒", "it invented the modern seat belt in 1959", "MEDIUM",
     "Medium level!", "Sweden!", "😳"),
    ("hyundai", "HYUNDAI", "KOR", "KR", "SOUTH KOREA", "🗣", "\"Hyundai\" means \"modern\" in Korean", "MEDIUM",
     "Think fast!", "South Korea!", "🤯"),
    ("skoda", "ŠKODA", "CZE", "CZ", "CZECHIA", "🚲", "it started out making bicycles in 1895", "HARD", "Hard level!",
     "Czechia!", "😱"),
    ("dacia", "DACIA", "ROU", "RO", "ROMANIA", "🏛", "Dacia is the ancient name of the land of Romania", "INSANE",
     "Insane level!", "Romania!", "🧠"),
    ("proton", "PROTON", "MYS", "MY", "MALAYSIA", "🚗", "it was Malaysia's first national car brand", "IMPOSSIBLE",
     "Number eight! Only one percent get this!", "Malaysia!", "👑"),
]
N = len(ROUNDS)


def fit(im, max_w=920):
    return scaled(im, min(1.0, max_w / im.width))


def lonlat(c):
    return math.degrees(math.atan2(c[1], c[0])), math.degrees(math.asin(max(-1.0, min(1.0, float(c[2])))))


def spin_view(T):
    """The globe while you guess: slowly turning eastward."""
    return G.unit(-20 + 21 * T, 14)


def logo_card(key):
    """The brand's logo on a white card with a soft shadow."""
    lg = Image.open(os.path.join(LOGO_DIR, key + ".png")).convert("RGBA")
    bbox = lg.getchannel("A").getbbox()
    if bbox:
        lg = lg.crop(bbox)
    k = min(LOGO_BOX / lg.width, LOGO_BOX / lg.height)
    lg = lg.resize((max(1, int(lg.width * k)), max(1, int(lg.height * k))), Image.LANCZOS)
    s = LOGO_BOX + 90
    card = Image.new("RGBA", (s + 60, s + 60))
    sh = Image.new("RGBA", card.size)
    ImageDraw.Draw(sh).rounded_rectangle((34, 44, 26 + s, 36 + s), 56, fill=(0, 0, 20, 150))
    card.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    body = rounded_card(s, s, 56, (255, 255, 255, 255), outline=(255, 255, 255, 255), width=0)
    paste_center(body, lg, s / 2, s / 2)
    edge = rounded_card(s, s, 56, (0, 0, 0, 0), outline=CYAN + (255,), width=7)
    body.alpha_composite(edge)
    card.alpha_composite(body, (30, 30))
    return card


def flag_card(code, h=150):
    fl = Image.open(os.path.join(FLAG_DIR, code + ".png")).convert("RGBA")
    w = int(fl.width * h / fl.height)
    if w > 250:
        w, h = 250, int(fl.height * 250 / fl.width)
    fl = fl.resize((w, h), Image.LANCZOS)
    b = 10
    out = Image.new("RGBA", (w + 2 * b + 30, h + 2 * b + 30))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rectangle((18, 22, 18 + w + 2 * b, 22 + h + 2 * b), fill=(0, 0, 20, 140))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)))
    card = Image.new("RGBA", (w + 2 * b, h + 2 * b), (255, 255, 255, 255))
    card.alpha_composite(fl, (b, b))
    out.alpha_composite(card, (10, 10))
    return out


def question_card():
    a = rtext("WHICH COUNTRY IS THIS", 64, stroke=6)
    b = join(rtext("CAR BRAND FROM?", 80, fill=GOLD, stroke=8), emoji("🚗", 76), gap=12)
    card = rounded_card(max(a.width, b.width) + 90, a.height + b.height + 30, 44, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 16 + a.height / 2)
    paste_center(card, b, card.width / 2, 18 + a.height + b.height / 2 - 4)
    return card


def sfx_rev():
    """A short engine rev."""
    t = np.arange(int(0.75 * SR)) / SR
    f = 55 + 120 * np.sin(np.pi * np.clip(t / 0.6, 0, 1)) ** 1.5
    ph = 2 * np.pi * np.cumsum(f) / SR
    saw = sum(np.sin(k * ph) / k for k in range(1, 9))
    n = np.random.default_rng(4).standard_normal(len(t))
    rough = mv.lowpass(n, 900) * (0.5 + 0.5 * np.sin(ph * 0.5))
    x = (saw * 0.7 + rough * 0.6) * np.minimum(1, t / 0.04) * np.minimum(1, (0.75 - t) / 0.15)
    x = mv.lowpass(x, 2400)
    return x / (np.abs(x).max() + 1e-9)


class Round(mv.Scene):
    def __init__(self, idx, r, prev_tier, ui, tts):
        super().__init__()
        key, brand, code, fcode, country, femoji, fact, tier, prompt, said, stick = r
        self.idx, self.ui, self.tier = idx, ui, tier
        self.first = idx == 1
        self.last = idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        n = 5 if self.last else 3
        guess = GUESS + (2 if self.last else 0)
        self.count_beats = list(range(guess - n, guess))
        self.reveal = guess * B
        self.dur = (guess + POST + (1 if self.last else 0) + (2 if self.cta else 0)) * B
        self.prev_view = None                                 # build() sets it to the last country's view
        world = ui["world"]
        self.target = world.codes.index(code)
        c, near, _ = world.country(code)
        main = max(near, key=lambda i: world.lens[i])
        mp_ = world.P[world.starts[main]:world.starts[main] + world.lens[main]].mean(0)
        mp_ /= np.linalg.norm(mp_)

        def close(i):
            q = world.P[world.starts[i]:world.starts[i] + world.lens[i]].mean(0)
            return float(q @ mp_) / np.linalg.norm(q) > math.cos(math.radians(16))
        self.near = np.array([i for i in near if close(i)])
        self.gc = c
        self.gR = float(np.clip(G.zoom_for(world, c, self.near, W, H, 0.34, 0.2), 560, 7000))
        self.flag = Image.open(os.path.join(FLAG_DIR, fcode + ".png")).convert("RGBA")
        self.cols = mm.flag_colours(self.flag)
        self.logo = logo_card(key)
        self.flagc = flag_card(fcode)
        nm = rtext(brand, 60, stroke=6)
        self.name = rounded_card(nm.width + 60, nm.height + 18, (nm.height + 18) // 2, INK + (236,),
                                 outline=(255, 255, 255, 255), width=4)
        paste_center(self.name, nm, self.name.width / 2, self.name.height / 2)
        self.tiles = mm.Tiles(country, tier in ("HARD", "INSANE", "IMPOSSIBLE"))
        fs = 42
        while rfont(fs).getlength(fact) > 800 and fs > 26:
            fs -= 1
        body = join(emoji(femoji, 52), rtext(fact, fs, stroke=0), gap=14)
        self.fact = rounded_card(body.width + 56, body.height + 22, (body.height + 22) // 2, INK + (232,))
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(stick, 130)
        self.arrow = emoji("➡️", 90)
        self.col, e = TIERS[tier]
        self.count = rtext(f"{idx}/{N}", 46, fill=GOLD if self.last else (255, 255, 255), stroke=5)
        tag_t = "1% ONLY" if self.last else tier
        self.tag = rounded_card(int(rfont(30).getlength(tag_t)) + 44, 48, 24, self.col + (255,), outline=INK + (255,),
                                width=3)
        ImageDraw.Draw(self.tag).text((self.tag.width / 2, 25), tag_t, font=rfont(30), fill=INK, anchor="mm")
        self.level_up = (tier != prev_tier and idx > 1)
        self.banner = None
        if self.level_up:
            label = f"#{idx}: ONLY 1% GET THIS" if self.last else f"{tier}!"
            self.banner = fit(join(rtext(label, 84 if self.last else 96, fill=self.col, stroke=9),
                                   emoji("💀" if self.last else e, 90)), 1010)
            self.sounds += [(0.0, mq.sfx_glitch(), 0.9), (0.02, mq.sfx_boom(), 0.6), (0.05, mq.sfx_levelup(), 0.6)]
        self.opener = fit(join(rtext(f"ONLY 1% GET #{N}", 84, fill=PINK, stroke=10), emoji("💀", 88)), 1000) \
            if self.first else None
        self.nums = {k: rtext(str(k), 128, fill=PINK if k == 1 else (255, 255, 255), stroke=12) for k in range(1, n + 1)}
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        # sounds
        self.sounds += [(0.0, mv.sfx_whoosh(0.4), 0.7), (0.08, mv.sfx_pop(), 0.8), (0.1, sfx_rev(), 0.45)]
        if self.first:
            self.sounds += [(0.0, mq.sfx_boom(), 1.0), (0.0, mv.sfx_pop(), 0.8)]
        for i in range(len(self.tiles.pos)):
            self.sounds.append((0.6 + 0.02 * i, mv.sfx_click(), 0.3))
        for j, b in enumerate(self.count_beats):
            self.sounds += [(b * B, mq.sfx_tock(high=j == n - 1), 1.0), (b * B, mv.sfx_click(), 0.5)]
            if self.danger:
                self.sounds.append((b * B, sfx_heartbeat(), 0.9))
        if self.danger:
            self.sounds.append((self.count_beats[-1] * B, mq.sfx_boom(), 0.6))
        self.sounds.append((self.reveal - 1.0 * B, mv.sfx_riser(1.0 * B), 0.55))
        rv0 = self.reveal
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, mv.sfx_whoosh(SPIN), 1.0), (rv0 + 0.05, mq.sfx_glitch(), 0.3),
                        (rv0 + SPIN - 0.05, mq.sfx_boom(), 0.9), (rv0 + SPIN, mv.sfx_ding(), 0.9),
                        (rv0 + SPIN + 0.02, mq.sfx_pling(), 0.6), (rv0 + SPIN + 0.08, mv.sfx_pop(), 0.8)]
        for i in range(len(self.tiles.pos)):
            self.sounds.append((rv0 + SPIN + 0.05 + 0.035 * i, mv.sfx_click(), 0.45))
        if not self.last:
            self.sounds.append((self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6))
        if tts:
            self.voices.append((0.1, tts.say(prompt, speed=1.16)))
            self.voices.append((rv0 + SPIN - 0.05, tts.say(said, speed=1.12)))
            if self.cta:
                self.voices.append((rv0 + SPIN + 0.85, tts.say(CTA_LINE, speed=1.15)))
        if self.cta:
            self.cta_card = rounded_card(820, 196, 98, INK + (238,), outline=PINK + (255,), width=6)
            paste_center(self.cta_card, rtext(f"GOT {idx}/{idx} SO FAR?", 52, fill=GOLD, stroke=5), 490, 64)
            paste_center(self.cta_card, rtext("LIKE THIS VIDEO!", 64, stroke=6), 490, 132)
            self.thumb = emoji("👍", 132)
            ca = rv0 + SPIN + 0.85
            self.sounds += [(ca, mv.sfx_pop(), 0.9), (ca + 0.02, mq.sfx_pling(), 0.5)]
        rr = random.Random(idx * 37)
        self.conf = [(rr.uniform(-1, 1) * 700, rr.uniform(-1300, -450), rr.randint(12, 26), rr.choice(self.cols),
                      rr.uniform(0, 3)) for _ in range(70)]

    def end_view(self):
        return self.gc, self.gR

    def camera(self, t):
        """Spinning while you guess (after zooming back out from the last country), then the whip round to
        this country on the reveal."""
        T = self.t0 + t
        rv = t - self.reveal
        blur = 0.0
        if rv <= 0:
            c, R = spin_view(T), float(R0)
            if self.prev_view is not None and t < 0.7:          # zoom back out of the last country
                k = ease_in_out(clamp(t / 0.7))
                pc, pR = self.prev_view
                c = G.slerp(pc, c, k)
                R = math.exp(math.log(pR) + (math.log(R0) - math.log(pR)) * k)
                blur = 0.35 * math.sin(math.pi * k)
            return c, R, blur
        lon_s, lat_s = lonlat(spin_view(self.t0 + self.reveal))
        lon_t, lat_t = lonlat(self.gc)
        delta = (lon_t - lon_s) % 360
        if delta < 140:                                         # always a proper spin, eastward
            delta += 360
        k = ease_in_out(clamp(rv / SPIN))
        drift = 2.0 * max(0.0, rv - SPIN)
        c = G.unit(lon_s + delta * k + drift, lat_s + (lat_t - lat_s) * k)
        kz = ease_in_out(clamp((rv - 0.3) / (SPIN - 0.3)))
        R = math.exp(math.log(R0) + (math.log(self.gR) - math.log(R0)) * kz)
        R *= 1 + 0.03 * clamp((rv - SPIN) / 2.0)
        if rv < SPIN:
            blur = 0.55 * math.sin(math.pi * k)
        return c, R, blur

    def render(self, t, header=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        c, R, blur = self.camera(t)
        land = rv - SPIN
        hl = clamp((land + 0.15) / 0.2) if rv > 0 else 0.0
        fa = 0.95 * clamp((land + 0.05) / 0.25) if rv > 0 else 0.0
        lift = 14 * ease_out_back(clamp(land / 0.3)) if land > 0 else 0.0
        im = ui["globe"].render(c, R, GC, self.near if hl > 0 else None, hl, self.flag, fa, lift=lift)
        ui["cmap"].draw(im, c, R, GC, self.target if hl > 0 else None, 0.78 * (1 - 0.35 * hl), 0.0, lift=lift)
        if blur > 0.01:
            im = mm.zoom_blur(im, blur)
        im.alpha_composite(ui["shade"])
        dim = (1 - clamp(rv / 0.25)) if rv > 0 else 1.0           # the globe is dimmed behind the logo
        if dim > 0.01:
            im.alpha_composite(Image.new("RGBA", (W, H), INK + (int(105 * dim),)))
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if 0 < rv < 0.45:
            im.alpha_composite(cq.speed_lines(1 - rv / 0.45, self.idx + 3, GC))
        d = ImageDraw.Draw(im)
        if header:
            paste_center(im, self.count, 92, 222)
            x0, x1, y, bh = 160, 1000, 222, 22
            frac = 1.0 if t < 0.3 else max(0.0, 1 - (t - 0.3) / (self.reveal - 0.3))
            d.rounded_rectangle((x0 - 5, y - bh / 2 - 5, x1 + 5, y + bh / 2 + 5), 16, fill=INK + (235,))
            colr = (255, 255, 255) if frac > 0.6 else CYAN if frac > 0.3 else PINK
            if frac > 0.01:
                d.rounded_rectangle((x0, y - bh / 2, x0 + (x1 - x0) * frac, y + bh / 2), 11, fill=colr + (255,))
            paste_center(im, self.tag, x0 + self.tag.width / 2, 285)
            nk = self.idx if land > 0 else self.idx - 1
            if nk > 0:
                sc = 1 + 0.5 * (1 - ease_out_cubic(land / 0.25)) if 0 < land < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc), x1 - stk.width / 2 + 10, 288)
        kc = 1.0 if self.first else ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if kc > 0.01:
            paste_center(im, scaled(ui["card"], kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y)
        # the logo card: pops in, bobs, then flies up to the corner on the reveal
        k_in = clamp(t / 0.32) if not self.first else clamp(t / 0.2 + 0.4)
        if rv <= 0:
            s = ease_out_back(k_in, 1.7) * (1 + 0.012 * beat_pulse(T))
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.2:
                    s *= 1 + 0.05 * (1 - ease_out_cubic(tb / 0.2))
            x, y = LOGO_C[0], LOGO_C[1] + 10 * math.sin(T * 2.2)
            rot = 3 * math.sin(T * 1.4) + (1 - ease_out_cubic(k_in)) * -18
        else:
            k = ease_in_out(clamp(rv / 0.35))
            s = 1 + (BADGE[2] - 1) * k
            x = LOGO_C[0] + (BADGE[0] - LOGO_C[0]) * k
            y = LOGO_C[1] + (BADGE[1] - LOGO_C[1]) * k
            rot = -8 * k
        if s > 0.01:
            img = scaled(self.logo, s)
            if abs(rot) > 0.2:
                img = img.rotate(rot, Image.BICUBIC, expand=True)
            paste_center(im, img, x, y)
        na = (1 - clamp(rv / 0.2)) if rv > 0 else ease_out_back(clamp((t - 0.25) / 0.3), 2.0)
        if na > 0.01:                                         # the brand's name
            paste_center(im, scaled(self.name, max(0.01, na)), W / 2, NAME_Y)
        if land > 0:                                          # its flag, and an arrow from the logo to it
            kf = ease_out_back(clamp(land / 0.3), 2.2)
            paste_center(im, scaled(self.flagc, kf * (1 + 0.03 * beat_pulse(T))).rotate(6, Image.BICUBIC, expand=True),
                         *FLAG_C)
            ka = ease_out_back(clamp((land - 0.1) / 0.25), 2.0)
            if ka > 0.01:
                paste_center(im, scaled(self.arrow, ka), (BADGE[0] + FLAG_C[0]) / 2 + 6 * math.sin(T * 6), FLAG_C[1])
        self.tiles.draw(im, t - 0.6, land)
        if self.banner is not None and 0.05 < t < 1.1:
            tb = t - 0.05
            sc = 1 + 1.0 * (1 - ease_out_cubic(tb / 0.16))
            a = clamp(tb / 0.06) * (1 - clamp((tb - 0.8) / 0.25))
            paste_center(im, scaled(self.banner, sc).rotate(-4, Image.BICUBIC, expand=True), W / 2, NUM_Y, a)
        for j, b in enumerate(self.count_beats):
            tb = t - b * B
            if 0 <= tb < B:
                num = self.nums[len(self.count_beats) - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y, a * 0.9)
        if self.opener is not None and rv <= 0:              # round 1: the hook
            so = 1 + 0.35 * (1 - ease_out_cubic(clamp(t / 0.18)))
            a = 1 - clamp((t - (self.reveal - 0.3)) / 0.3)
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-4, Image.BICUBIC, expand=True),
                         W / 2, 1650, a)
        cta_on = self.cta and land > 0.85
        if land > 0:                                          # confetti in the flag's colours
            cx_, cy_ = getattr(ui["globe"], "last_hl_center", GC)
            for vx, vy, sz, cc, spin in self.conf:
                px, py = cx_ + vx * land, cy_ + vy * land + 2400 * land * land
                if py < H:
                    w2 = sz * abs(math.cos(spin + land * 9))
                    d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=tuple(cc) + (255,),
                                outline=INK + (255,))
            sk = ease_out_back((land - 0.2) / 0.25, 2.2)
            if sk > 0.01:
                paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(land * 7), Image.BICUBIC, expand=True),
                             935, 1290)
            fk = ease_out_back((land - 0.35) / 0.3)
            if fk > 0.01 and not cta_on:
                paste_center(im, scaled(self.fact, fk), W / 2, FACT_Y)
            if land < 0.25:
                im = shake(im, 22 * (1 - land / 0.25), t + 2)
        if rv > 0:
            fl = 1 - clamp(rv / 0.12)
            if fl > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(190 * fl))))
            if rv < 0.18:
                im = rgb_split(im, 14 * (1 - rv / 0.18))
        else:
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.15:
                    im = shake(im, 14 * (1 - tb / 0.15), t)
                    im = rgb_split(im, 10 * (1 - tb / 0.15))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 30, 60, int(90 * (1 - tb / 0.2)))))
        if cta_on:
            ct = land - 0.85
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
        if self.first and t < 0.2:                            # frame one: it slams in
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 120, 200, int(110 * (1 - t / 0.2)))))
            im = rgb_split(shake(im, 26 * (1 - t / 0.2), t), 14 * (1 - t / 0.2))
        elif t < 0.12:
            im = rgb_split(mm.zoom_blur(im, 0.5 * (1 - t / 0.12)), 14 * (1 - t / 0.12))
        if not self.last:
            out = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
            if out > 0:
                im = rgb_split(mm.zoom_blur(im, 0.5 * out), 18 * out)
        return im


def build(voice="am_adam", voice_pack=None):
    if voice_pack:
        tts = cq.Voices(voice_pack.split(","))
    else:
        tts = mv.TTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    ui = {"world": world, "globe": G.GlobeRenderer(W, H, world), "cmap": mcq.ColourMap(world),
          "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)], "card": question_card()}
    rounds, prev = [], ROUNDS[0][7]
    for i, r in enumerate(ROUNDS, 1):
        rounds.append(Round(i, r, prev, ui, tts))
        prev = r[7]
        if i > 1:
            rounds[-1].prev_view = rounds[-2].end_view()
    starts, t = [], 0.0
    for sc in rounds:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return rounds, starts, t, ui


def make_cover(scenes, ui, path):
    r = scenes[0]
    c = G.unit(10, 30)
    im = ui["globe"].render(c, 520, (540, 1150))
    ui["cmap"].draw(im, c, 520, (540, 1150), None, 0.8, 0.0)
    im.alpha_composite(ui["shade"])
    im.alpha_composite(Image.new("RGBA", (W, H), INK + (70,)))
    for k, x, y, rot in ((2, 230, 760, -10), (4, 850, 760, 9)):
        paste_center(im, scaled(scenes[k].logo, 0.5).rotate(rot, Image.BICUBIC, expand=True), x, y)
    paste_center(im, scaled(scenes[N - 1].logo, 0.72).rotate(-3, Image.BICUBIC, expand=True), 540, 1120)
    paste_center(im, rtext("?", 230, fill=(255, 255, 255), stroke=16), 800, 1000)
    paste_center(im, fit(rtext("WHICH COUNTRY IS", 104, stroke=10), 1000).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 250)
    paste_center(im, fit(join(rtext("THIS CAR FROM?", 110, fill=GOLD, stroke=11), emoji("🚗", 100), gap=12), 1000)
                 .rotate(2, Image.BICUBIC, expand=True), W / 2, 400)
    paste_center(im, fit(join(rtext(f"ONLY 1% GET #{N}", 104, fill=PINK, stroke=11), emoji("💀", 100)), 1010), W / 2,
                 1700)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_car_country_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--voice-pack", default=None, help="comma-separated voice pack folders (lines.txt + 00.wav...)")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    quiet = a.stills or a.cover
    scenes, starts, total, ui = build(a.voice if not quiet else "none", None if quiet else a.voice_pack)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "car_country_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"carc_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_car_country")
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
