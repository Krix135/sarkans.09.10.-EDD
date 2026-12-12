#!/usr/bin/env python3
""""WHO HITS NEW YEAR FIRST?" Short (1080x1920): 7 pairs of cities. No intro, no ending.

Each round the globe shows two cities (pins with flag tags, pink and blue like the two buttons) and the card
asks "WHO HITS NEW YEAR FIRST?". The 3-2-1 is the New Year countdown; on the drop the right button flies to
the middle, fireworks go off over the winner ("HAPPY 2027!") and the other city shows how long it still has
to wait ("2 h to go"). A fun fact pops up. Some pairs are traps where the map lies: Madrid is west of London
but an hour ahead; Samoa and American Samoa are 125 km apart but a whole day apart. Frame one is round 1 with
the hook "ONLY 1% GET #7"; one like call-out after round 3.

Times are the clocks on New Year's Eve (northern winter, southern summer time): Tokyo UTC+9, Beijing +8,
Sydney +11, New York -5, Rio -3, Los Angeles -8, Honolulu -10, London 0, Madrid +1, Kathmandu +5:45,
New Delhi +5:30, Apia (Samoa) +13, Pago Pago (American Samoa) -11.
Borders: Natural Earth 1:50m (public domain). Flags: public domain. Engine from make_landlocked_quiz.py.

    python3 make_newyear_quiz.py
    python3 make_newyear_quiz.py --stills 1,4.5,9
    python3 make_newyear_quiz.py --cover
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
CARD_Y, NUM_Y, FACT_Y, HOOK_Y, CTA_Y = mx.CARD_Y, mx.NUM_Y, mx.FACT_Y, mx.HOOK_Y, mx.CTA_Y
BTN_X, BTN_Y = mx.BTN_X, mx.BTN_Y
FLY_BEATS = 2
TAIL_BEATS = 6
CTA_AFTER, CTA_BEATS = (3,), 4
REVEAL_FLY = 0.7
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN = rc.GREEN
OPT_COLS = mx.OPT_COLS
WAIT_COL = (88, 88, 116)
YEAR = 2027
FW_COLS = [(255, 70, 150), (255, 214, 60), (70, 225, 255), (120, 255, 140), (255, 140, 40), (200, 120, 255),
           (255, 255, 255)]

# the two cities (button name, flag, lon, lat, UTC offset in hours on New Year's Eve), tier, fact, emoji,
# how to say the two buttons, spoken answer, sticker
ROUNDS = [
    dict(cities=(("BEIJING", "CN", 116.40, 39.90, 8), ("TOKYO", "JP", 139.69, 35.68, 9)), tier="EASY",
         fact="all of China uses just ONE time zone", femoji="🕐", spoken=("Beijing", "Tokyo"),
         said="Tokyo! One hour earlier!", sticker="😎"),
    dict(cities=(("SYDNEY", "AU", 151.21, -33.87, 11), ("TOKYO", "JP", 139.69, 35.68, 9)), tier="EASY",
         fact="summer time puts Sydney 2 h ahead", femoji="☀️", spoken=("Sydney", "Tokyo"),
         said="Sydney! Two hours earlier!", sticker="🔥"),
    dict(cities=(("NEW YORK", "US", -74.01, 40.71, -5), ("RIO", "BR", -43.17, -22.91, -3)), tier="MEDIUM",
         fact="millions party on Copacabana beach", femoji="🏖️", spoken=("New York", "Rio"),
         said="Rio! Two hours earlier!", sticker="🤯"),
    dict(cities=(("LOS ANGELES", "US", -118.24, 34.05, -8), ("HONOLULU", "US", -157.86, 21.31, -10)),
         tier="MEDIUM", fact="Hawaii is one of the LAST to celebrate", femoji="🌺",
         spoken=("Los Angeles", "Honolulu"), said="Los Angeles! Two hours before Hawaii!", sticker="😳"),
    dict(cities=(("LONDON", "GB", -0.13, 51.51, 0), ("MADRID", "ES", -3.70, 40.42, 1)), tier="HARD",
         fact="Madrid is WEST of London, yet 1 h ahead", femoji="🧭", spoken=("London", "Madrid"),
         said="Madrid! One hour before London!", sticker="😱"),
    dict(cities=(("KATHMANDU", "NP", 85.32, 27.72, 5.75), ("NEW DELHI", "IN", 77.21, 28.61, 5.5)), tier="INSANE",
         fact="Nepal's clocks are 15 min ahead of India's", femoji="🕒", spoken=("Kathmandu", "New Delhi"),
         said="Kathmandu! Fifteen minutes earlier!", sticker="💀"),
    dict(cities=(("AMERICAN SAMOA", "AS", -170.70, -14.28, -11), ("SAMOA", "WS", -171.76, -13.83, 13)),
         tier="IMPOSSIBLE", fact="Samoa skipped a whole day in 2011", femoji="📅",
         spoken=("American Samoa", "Samoa"), said="Samoa! A whole day earlier!", sticker="👑"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


VIEW_DROP = 55                                          # px the city pair sits below the globe centre


def wait_text(hours):
    if hours < 1:
        return f"{round(hours * 60)} min to go"
    return f"{hours:g} h to go"


def pill(text, emo, bg, fg, size=46):
    body = join(emoji(emo, size - 2), rtext(text, size, fill=fg, stroke=0 if fg == INK else 6), gap=10)
    card = rounded_card(body.width + 40, body.height + 16, (body.height + 16) // 2, bg + (250,),
                        outline=(255, 255, 255, 255), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def question_card():
    a = rtext("WHO HITS", 66, stroke=7)
    b = join(rtext("NEW YEAR FIRST?", 90, fill=GOLD, stroke=9), emoji("🎆", 84), gap=12)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 24, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 14 + a.height + b.height / 2)
    return mx.fit(card, 1000)


def sfx_crackle(dur=0.9, seed=0):
    rr = np.random.default_rng(seed)
    n = int(dur * SR)
    x = np.zeros(n)
    for _ in range(70):
        at = int(rr.uniform(0.05, 0.95) * n)
        ln = int(SR * 0.006)
        x[at:at + ln] += rr.normal(0, 1, len(x[at:at + ln])) * np.exp(-np.arange(len(x[at:at + ln])) / (ln / 4))
    t = np.arange(n) / SR
    return mv.lowpass(x, 6000) * np.exp(-t * 2.2) * 0.5


def draw_pin(im, x, y, col, k, T):
    """A city: a glowing dot with a pulsing ring."""
    if k <= 0:
        return
    g = Image.new("RGBA", (120, 120))
    ImageDraw.Draw(g).ellipse((30, 30, 90, 90), fill=col + (int(200 * k),))
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(12)), (int(x - 60), int(y - 60)))
    ph = (T * 1.2) % 1.0
    cap.ring(im, x, y, 16 + 46 * ph, col, 220 * (1 - ph) * k, 5, 1.0)
    d = ImageDraw.Draw(im)
    r = 13 * ease_out_back(k, 2.4)
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255), outline=INK + (255,), width=4)
    d.ellipse((x - r * 0.45, y - r * 0.45, x + r * 0.45, y + r * 0.45), fill=col + (255,))


class Fireworks:
    def __init__(self, seed, n=9):
        rr = random.Random(seed)
        self.bursts = []
        for j in range(n):
            at = 0.05 + j * 0.17 + rr.uniform(-0.04, 0.04)
            dx, dy = rr.uniform(-330, 330), rr.uniform(-380, 40)
            col = rr.choice(FW_COLS)
            col2 = rr.choice(FW_COLS)
            parts = []
            for _ in range(46):
                a = rr.uniform(0, 2 * math.pi)
                v = rr.uniform(450, 880)
                parts.append((math.cos(a) * v, math.sin(a) * v, col if rr.random() < 0.7 else col2,
                              rr.uniform(7, 12)))
            self.bursts.append((at, dx, dy, parts))

    def draw(self, im, x, y, t):
        d = ImageDraw.Draw(im)
        glow = Image.new("RGBA", (W // 2, H // 2))
        gd = ImageDraw.Draw(glow)
        for at, dx, dy, parts in self.bursts:
            tb = t - at
            if tb < 0:
                if tb > -0.25:                               # the rocket going up
                    k = 1 + tb / 0.25
                    rx, ry = x + dx * k, y + dy * k
                    d.line((x + dx * (k - 0.15), y + dy * (k - 0.15), rx, ry), fill=(255, 240, 200, 230), width=4)
                continue
            life = 1.1
            if tb > life:
                continue
            a = 1 - tb / life
            cx, cy = x + dx, y + dy
            if tb < 0.12:                                    # the flash
                r = 150 * (1 - tb / 0.12) + 30
                gd.ellipse(((cx - r) / 2, (cy - r) / 2, (cx + r) / 2, (cy + r) / 2), fill=(255, 255, 230, 200))
            drag = (1 - math.exp(-tb * 3.2)) / 3.2
            for vx, vy, col, sz in parts:
                px, py = cx + vx * drag, cy + vy * drag + 160 * tb * tb
                tx, ty = cx + vx * drag * 0.8, cy + vy * drag * 0.8 + 160 * tb * tb * 0.8
                d.line((tx, ty, px, py), fill=col + (int(200 * a),), width=max(2, int(sz * 0.6)))
                s = sz * (0.6 + 0.4 * a)
                d.ellipse((px - s / 2, py - s / 2, px + s / 2, py + s / 2), fill=col + (int(255 * a),))
                gd.ellipse(((px - 16) / 2, (py - 16) / 2, (px + 16) / 2, (py + 16) / 2), fill=col + (int(170 * a),))
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BILINEAR))


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier = idx, ui, r["tier"]
        tier = r["tier"]
        cities = r["cities"]
        self.ans = 0 if cities[0][4] > cities[1][4] else 1
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"{r['spoken'][0]}, or {r['spoken'][1]}?"          # the card asks the question
        if self.first:
            line = f"{HOOK_LINE} Who hits New Year first? {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 2.6)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        self.pts = [G.unit(lo, la) for _, _, lo, la, _ in cities]
        mid = self.pts[0] + self.pts[1]
        mid /= np.linalg.norm(mid)
        c_, R_ = ow.fit_view(np.array(self.pts), mid, 300, 195, 340, 9000)
        up_ = G.frame_axes(c_)[1]                        # nudge the cities down, clear of the 3-2-1
        c_ = c_ + (VIEW_DROP / R_) * up_
        self.view = (c_ / np.linalg.norm(c_), R_)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal)
        win = self.pts[self.ans]
        self.rview = (G.slerp(self.view[0], win, 0.3), self.view[1] * 1.15)
        self.end_view = (self.rview[0], self.rview[1] * 1.05)
        self.flags = [ui["flag"](c[1]) for c in cities]
        self.fcols = mm.flag_colours(self.flags[self.ans])
        self.tags = [bq.name_tag(c[0], self.flags[j], OPT_COLS[j], 40) for j, c in enumerate(cities)]
        self.btn = [ow.flag_button(c[0], self.flags[j], OPT_COLS[j]) for j, c in enumerate(cities)]
        self.btn_ok = ow.flag_button(cities[self.ans][0], self.flags[self.ans], rc.YES_COL, "✅")
        self.btn_off = ow.flag_button(cities[1 - self.ans][0], self.flags[1 - self.ans].convert("LA").convert("RGBA"),
                                      rc.OFF_COL)
        gap = cities[self.ans][4] - cities[1 - self.ans][4]
        self.win_tag = pill(f"HAPPY {YEAR}!", "🎆", GOLD, INK, 50)
        self.wait_tag = pill(wait_text(gap), "⏳", WAIT_COL, (255, 255, 255), 44)
        self.fw = Fireworks(idx * 17)
        fs = 40
        while rfont(fs).getlength(r["fact"]) > 800 and fs > 24:
            fs -= 1
        body = join(emoji(r["femoji"], 48), rtext(r["fact"], fs, stroke=0), gap=12)
        self.fact = rounded_card(body.width + 54, body.height + 22, (body.height + 22) // 2, INK + (232,),
                                 outline=(255, 255, 255, 255), width=3)
        paste_center(self.fact, body, self.fact.width / 2, self.fact.height / 2)
        self.sticker = emoji(r["sticker"], 130)
        self.card = ui["card"]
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
        self.opener = mx.fit(join(rtext(f"ONLY 1% GET #{N}", 88, fill=PINK, stroke=9), emoji("💀", 90)), 960) \
            if self.first else None
        self.nums = {k: rtext(str(k), 170, fill=PINK if k == 1 else (255, 255, 255), stroke=14) for k in (1, 2, 3)}
        self.streak = {k: join(rtext(f"x{k}", 46, fill=GOLD, stroke=5), emoji("🔥", 46), gap=6) for k in (idx - 1, idx)}
        self.pin_at = [max(0.0, self.fly - 0.35), max(0.0, self.fly - 0.2)]
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        self.t_tags = 0.35
        self.t_fact = 1.25
        # sounds
        if not self.first:
            self.sounds.append((0.0, mv.sfx_whoosh(0.5), 0.8))
        for at in self.pin_at:
            self.sounds += [(at + 0.05, mv.sfx_pop(), 0.8), (at + 0.05, mq.sfx_pling(), 0.35)]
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
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, mv.sfx_ding(), 1.0), (rv0 + 0.02, mq.sfx_glitch(), 0.4),
                        (rv0 + 0.05, mq.sfx_pling(), 0.6), (rv0 + self.t_tags, mv.sfx_pop(), 0.8)]
        for j, (at, *_rest) in enumerate(self.fw.bursts):
            self.sounds += [(rv0 + at, mq.sfx_boom(), 0.35), (rv0 + at, sfx_crackle(seed=idx * 10 + j), 0.5)]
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
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1250, -400), rr.randint(12, 24), rr.choice(FW_COLS),
                      rr.uniform(0, 3)) for _ in range(60)]

    def camera(self, t):
        rv = t - self.reveal
        if rv <= 0:
            return self.cam.at(t)
        c0, R0, _ = self.cam.at(self.reveal - 1e-3)
        c1, R1 = self.rview
        e = ease_in_out(clamp((rv - 0.05) / REVEAL_FLY))
        R = math.exp(math.log(R0) + (math.log(R1) - math.log(R0)) * e)
        R *= 1 + 0.05 * ease_in_out(clamp((rv - 0.05 - REVEAL_FLY) / 2.5))
        return G.slerp(c0, c1, e), R, 0.0

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        c, R, blur = self.camera(t)
        if t > self.fly and rv < 0:
            R *= 1 + 0.03 * beat_pulse(T)
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.25:
                    R *= 1 + (0.09 if self.danger else 0.06) * (1 - ease_out_cubic(tb / 0.25))
        im = ui["globe"].render(c, R, GC)
        ui["cmap"].draw(im, c, R, GC, None, 0.8, 0.0)
        im = mm.zoom_blur(im, blur)
        im = rgb_split(im, 22 * blur)
        im.alpha_composite(ui["shade"])
        if 0 < t < self.reveal:                              # the night before: the map dims as midnight nears
            k = clamp((t - self.fly) / (self.reveal - self.fly))
            im.alpha_composite(Image.new("RGBA", (W, H), (6, 4, 30, int(70 * k))))
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        xy = [cap.project(p, c, R, GC) for p in self.pts]
        for j, (x, y, vis) in enumerate(xy):
            k = clamp((t - self.pin_at[j]) / 0.25)
            if vis:
                col = OPT_COLS[j] if rv <= 0 else (GOLD if j == self.ans else WAIT_COL)
                draw_pin(im, x, y, col, k, T + j * 0.5)
        if rv > 0:                                           # fireworks over the winner
            wx, wy, wvis = xy[self.ans]
            if wvis:
                self.fw.draw(im, wx, wy, rv)
        # the city tags, then the result tags under them
        items = []
        for j, (x, y, vis) in enumerate(xy):
            k = clamp((t - self.pin_at[j]) / 0.25)
            if vis and k > 0:
                items.append((self.tags[j], x, y - 52, k))
        if rv > self.t_tags:
            for j, (x, y, vis) in enumerate(xy):
                if vis:
                    tg = self.win_tag if j == self.ans else self.wait_tag
                    items.append((tg, x, y + 58, clamp((rv - self.t_tags - 0.1 * (j != self.ans)) / 0.25)))
        placed = bq.place_tags([(tg, a, b_) for tg, a, b_, _ in items])
        late = []                                            # result tags go on top of the confetti
        for (tg, _, _, k), (px, py) in zip(items, placed):
            s = ease_out_back(k, 2.2) * (1 + 0.03 * beat_pulse(T))
            if s > 0.01:
                if tg is self.win_tag or tg is self.wait_tag:
                    late.append((scaled(tg, s), px, py))
                else:
                    paste_center(im, scaled(tg, s), px, py)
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
            paste_center(im, scaled(self.card, kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y + 10)
        cta_on = self.cta and rv > self.cta_at
        for j in range(2):
            gx = BTN_X[j]
            kin = 1.0 if self.first else ease_out_back(clamp((t - self.btn_at[j]) / 0.3), 1.8)
            if kin <= 0.01:
                continue
            if rv <= 0:
                s = kin
                for jj, b in enumerate(self.count_beats):
                    tb = t - b * B
                    if 0 <= tb < 0.3 and (j + jj) % 2 == 0:
                        s *= 1 + 0.08 * (1 - ease_out_cubic(tb / 0.3))
                paste_center(im, scaled(self.btn[j], s), gx, BTN_Y)
            elif j == self.ans:
                k = ease_out_cubic(clamp(rv / 0.3))
                px = gx + (W / 2 - gx) * k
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
                         NUM_Y + 20, a)
        for j, b in enumerate(self.count_beats):
            tb = t - b * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y - 40,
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
            for tg, px, py in late:
                paste_center(im, tg, px, py)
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
            ct = rv - self.cta_at
            k = ease_out_back(ct / 0.3, 2.0) * (1 - ease_in_cubic(clamp((t - (self.dur - 0.45)) / 0.25)))
            if k > 0.01:
                cc_ = self.cta_card.copy()
                tap = 1 - 0.18 * math.sin(math.pi * clamp((ct - 0.45) / 0.2))
                th = scaled(self.thumb, tap * (1 + 0.08 * beat_pulse(T))).rotate(10 * math.sin(ct * 7), Image.BICUBIC,
                                                                                 expand=True)
                paste_center(cc_, th, 98, 98)
                paste_center(im, scaled(cc_, k * (1 + 0.025 * beat_pulse(T))).rotate(-2, Image.BICUBIC,
                                                                                    expand=True), W / 2, CTA_Y)
        if self.level_up and t < 0.35:
            im = glitch(im, 1 - t / 0.35, int(t * 30) + self.idx * 7)
        out = ease_in_cubic((t - (self.dur - 0.2)) / 0.2)
        if out > 0 and not self.last:
            im = rgb_split(im, 20 * out)
        return im


def build(voice="am_adam"):
    tts = ow.OwnerTTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    globe = G.GlobeRenderer(W, H, world)
    flags = {}

    def flag(fc):
        if fc not in flags:
            flags[fc] = Image.open(os.path.join(FLAG_DIR, fc + ".png")).convert("RGBA")
        return flags[fc]

    ui = {"globe": globe, "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "flag": flag, "card": question_card()}
    rounds, view, prev = [], (G.unit(150, 30), 520.0), ROUNDS[0]["tier"]
    for i, r in enumerate(ROUNDS, 1):
        sc = Round(i, r, view, prev, ui, tts)
        rounds.append(sc)
        view, prev = sc.end_view, r["tier"]
    starts, t = [], 0.0
    for sc in rounds:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return rounds, starts, t, ui


def make_cover(scenes, ui, path):
    r = scenes[4]                                            # London or Madrid?
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(rtext("WHO HITS", 112, stroke=11), 1000).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 245)
    paste_center(im, mx.fit(join(rtext("NEW YEAR FIRST?", 112, fill=GOLD, stroke=11), emoji("🎆", 100), gap=12),
                            1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 390)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_newyear_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    scenes, starts, total, ui = build(a.voice)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  R {sc.view[1]:5.0f}  "
              f"answer {ROUNDS[sc.idx - 1]['cities'][sc.ans][0]}")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "newyear_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"ny_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_newyear")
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
