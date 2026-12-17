#!/usr/bin/env python3
""""IT'S NOON IN LONDON: WHAT TIME IS IT HERE?" Short (1080x1920): 7 cities. No intro, no ending.

Each round the globe flies to a city. A big clock floats over its pin with the hands spinning, and the two
buttons are two times. On the drop the hands swing round to the real time, the clock face turns to day or
night, the digital time and the gap to London pop up, and night falls over the half of the globe where the sun
has set (for 12:00 GMT at the December solstice). The right button flies to the middle and the other falls.
The traps: India is half an hour off, Iran too, and Nepal is 45 minutes off: 15 minutes ahead of India.
Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3.

London is on winter time (GMT, UTC+0). The offsets are the zones' standard ones (UTC+1, -5, +4, +9, +5:30,
+3:30, +5:45); none of the cities except Paris and New York changes its clocks, and those two change with
London, so these are right all winter. Map: Natural Earth 1:50m. Flags: public domain. Engine from
make_population_quiz.py.

    python3 make_timezone_quiz.py
    python3 make_timezone_quiz.py --stills 1,4.5,9
    python3 make_timezone_quiz.py --cover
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
PIN_XY = (540, 1215)                                    # where the city sits on screen
CLOCK_XY, CLOCK_R = (540, 905), 150                     # the clock floats above it
SPAN_KM = 2400                                          # the screen's half-width
EARTH_KM = 6371.0
SUN = G.unit(0.0, -23.44)                               # the sun overhead at 12:00 GMT on the December solstice
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN = rc.GREEN
OPT_COLS = mx.OPT_COLS
CONF_COLS = [(255, 70, 150), (255, 214, 60), (70, 225, 255), (120, 255, 140), (255, 140, 40), (200, 120, 255),
             (255, 255, 255)]

# city, country flag, (lon, lat), spoken name, the time there at 12:00 in London (h, m), the wrong option,
# tier, fact, emoji, spoken answer, sticker
ROUNDS = [
    dict(city="PARIS", flag="FR", at=(2.3522, 48.8566), spoken="Paris", time=(13, 0), wrong=(11, 0),
         tier="EASY", fact="Paris is always 1 hour ahead of London", femoji="🥐",
         said="One PM! Just one hour ahead!", sticker="😎"),
    dict(city="NEW YORK", flag="US", at=(-74.0060, 40.7128), spoken="New York", time=(7, 0), wrong=(17, 0),
         tier="EASY", fact="New York is 5 hours behind London", femoji="🗽",
         said="Seven AM! Five hours behind!", sticker="🔥"),
    dict(city="DUBAI", flag="AE", at=(55.2708, 25.2048), spoken="Dubai", time=(16, 0), wrong=(8, 0),
         tier="MEDIUM", fact="Dubai never changes its clocks", femoji="🏙️",
         said="Four PM! Four hours ahead!", sticker="🤯"),
    dict(city="TOKYO", flag="JP", at=(139.6917, 35.6895), spoken="Tokyo", time=(21, 0), wrong=(3, 0),
         tier="MEDIUM", fact="Japan hasn't changed its clocks since 1952", femoji="🗼",
         said="Nine PM! Nine hours ahead!", sticker="😳"),
    dict(city="NEW DELHI", flag="IN", at=(77.2090, 28.6139), spoken="New Delhi", time=(17, 30), wrong=(17, 0),
         tier="HARD", fact="all of India uses one time zone", femoji="🕰️",
         said="Five thirty PM! Half an hour off!", sticker="😱"),
    dict(city="TEHRAN", flag="IR", at=(51.3890, 35.6892), spoken="Tehran", time=(15, 30), wrong=(16, 0),
         tier="INSANE", fact="Iran is 3 and a half hours ahead", femoji="⏳",
         said="Three thirty PM! Another half hour!", sticker="💀"),
    dict(city="KATHMANDU", flag="NP", at=(85.3240, 27.7172), spoken="Kathmandu", time=(17, 45), wrong=(17, 30),
         tier="IMPOSSIBLE", fact="Nepal is 15 minutes ahead of India", femoji="🏔️",
         said="Five forty-five PM! Forty-five minutes off!", sticker="👑"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


def hhmm(h, m):
    return f"{(h - 1) % 12 + 1}:{m:02d} {'AM' if h < 12 else 'PM'}"


def gap_text(h, m):
    mins = (h - 12) * 60 + m
    sign = "+" if mins >= 0 else "-"
    a = abs(mins)
    if a % 60 == 0:
        return f"LONDON {sign}{a // 60} HOUR{'S' if a != 60 else ''}"
    return f"LONDON {sign}{a // 60}H {a % 60}MIN"


def sun_height(p):
    return float(p @ SUN)


def question_card(gb_flag):
    a = join(rtext("IT'S NOON IN", 66, stroke=7), bq.flag_badge(gb_flag, 48), rtext("LONDON", 66, stroke=7), gap=14)
    b = join(rtext("WHAT TIME IS IT HERE?", 82, fill=GOLD, stroke=8), emoji("🕰️", 76), gap=10)
    c = join(emoji("❄️", 30), rtext("UK winter time", 32, fill=(215, 220, 245), stroke=4), gap=8)
    card = rounded_card(max(a.width, b.width) + 70, a.height + b.height + c.height + 26, 46, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    y = 8
    for part in (a, b, c):
        paste_center(card, part, card.width / 2, y + part.height / 2)
        y += part.height + 4
    return mx.fit(card, 1010)


def clock_face(r, night):
    """The clock without its hands: rim, ticks, 12-3-6-9."""
    k = 2
    s = int(2 * (r + 16) * k)
    im = Image.new("RGBA", (s, s))
    d = ImageDraw.Draw(im)
    c = s / 2
    face = (36, 40, 92) if night else (255, 252, 240)
    ink2 = (235, 238, 255) if night else INK
    d.ellipse((c - (r + 14) * k, c - (r + 14) * k, c + (r + 14) * k, c + (r + 14) * k), fill=INK + (255,))
    d.ellipse((c - (r + 8) * k, c - (r + 8) * k, c + (r + 8) * k, c + (r + 8) * k), fill=(CYAN if not night else
                                                                                         (150, 120, 255)) + (255,))
    d.ellipse((c - (r - 2) * k, c - (r - 2) * k, c + (r - 2) * k, c + (r - 2) * k), fill=INK + (255,))
    d.ellipse((c - (r - 7) * k, c - (r - 7) * k, c + (r - 7) * k, c + (r - 7) * k), fill=face + (255,))
    for i in range(60):
        a = math.radians(i * 6)
        big = i % 5 == 0
        r0 = (r - 30 if big else r - 20) * k
        r1 = (r - 14) * k
        d.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)), (c + r1 * math.sin(a), c - r1 * math.cos(a))],
               fill=ink2 + (255,), width=(6 if big else 2) * k)
    im = im.resize((s // k, s // k), Image.LANCZOS)
    for n, ang in ((12, 0), (3, 90), (6, 180), (9, 270)):
        a = math.radians(ang)
        t = rtext(str(n), 46, fill=ink2, stroke=0)
        paste_center(im, t, s / k / 2 + (r - 56) * math.sin(a), s / k / 2 - (r - 56) * math.cos(a) + 2)
    return im


def draw_hands(face, hour_a, min_a, r, night=False):
    """Hands at the given angles (degrees clockwise from 12) on a copy of the face."""
    im = face.copy()
    d = ImageDraw.Draw(im)
    c = im.width / 2
    edge = INK if night else (255, 255, 255)
    for ang, ln, wd, col in ((hour_a, 0.5, 15, (250, 250, 255) if night else INK), (min_a, 0.78, 10, PINK)):
        a = math.radians(ang)
        x1, y1 = c + r * ln * math.sin(a), c - r * ln * math.cos(a)
        x0, y0 = c - 18 * math.sin(a), c + 18 * math.cos(a)
        d.line([(x0, y0), (x1, y1)], fill=edge + (255,), width=wd + 7)
        d.line([(x0, y0), (x1, y1)], fill=col + (255,), width=wd)
    d.ellipse((c - 13, c - 13, c + 13, c + 13), fill=GOLD + (255,), outline=INK + (255,), width=4)
    return im


def time_button(text, col, mark=None):
    w, h = 470, 128
    body = join(*([emoji(mark, 54)] if mark else []), rtext(text, 66, stroke=6), gap=12)
    card = rounded_card(w, h, 34, col + (255,), outline=(255, 255, 255, 255), width=6)
    paste_center(card, body, w / 2, h / 2)
    out = Image.new("RGBA", (w + 30, h + 34))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((15, 24, 15 + w, 24 + h), 34, fill=(0, 0, 20, 150))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    out.alpha_composite(card, (15, 10))
    return out


def pill(body, bg, outline=(255, 255, 255)):
    card = rounded_card(body.width + 40, body.height + 16, (body.height + 16) // 2, bg + (248,),
                        outline=outline + (255,), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def draw_pin(im, x, y, T, k):
    if k <= 0:
        return
    d = ImageDraw.Draw(im)
    pr = 1 + 0.5 * ((T * 1.6) % 1)
    a = int(200 * (1 - (T * 1.6) % 1) * k)
    d.ellipse((x - 22 * pr, y - 11 * pr, x + 22 * pr, y + 11 * pr), outline=(255, 90, 120, a), width=4)
    s = ease_out_back(k, 2.0)
    hh = 64 * s
    d.polygon([(x, y), (x - 20 * s, y - hh * 0.62), (x + 20 * s, y - hh * 0.62)], fill=INK + (255,))
    d.ellipse((x - 25 * s, y - hh - 4 * s, x + 25 * s, y - hh + 46 * s), fill=INK + (255,))
    d.polygon([(x, y - 6 * s), (x - 15 * s, y - hh * 0.62), (x + 15 * s, y - hh * 0.62)], fill=(255, 70, 100, 255))
    d.ellipse((x - 20 * s, y - hh + 1 * s, x + 20 * s, y - hh + 41 * s), fill=(255, 70, 100, 255))
    d.ellipse((x - 8 * s, y - hh + 13 * s, x + 8 * s, y - hh + 29 * s), fill=(255, 255, 255, 255))


def night_layer(c, R, a):
    """Darken the part of the globe where the sun has set, with a soft twilight edge."""
    q = 4
    w, h = W // q, H // q
    xs = (np.arange(w) * q + q / 2 - GC[0]) / R
    ys = (GC[1] - (np.arange(h) * q + q / 2)) / R
    ex, ey = np.meshgrid(xs, ys)
    r2 = ex * ex + ey * ey
    inside = r2 < 1
    ez = np.sqrt(np.clip(1 - r2, 0, None))
    east, up, view = G.frame_axes(c)
    d = ex * (east @ SUN) + ey * (up @ SUN) + ez * (view @ SUN)
    al = np.clip((0.06 - d) / 0.16, 0, 1) * inside * 175 * a
    arr = np.zeros((h, w, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = 6, 8, 40
    arr[..., 3] = al.astype(np.uint8)
    return Image.fromarray(arr, "RGBA").resize((W, H), Image.BILINEAR)


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.r = idx, ui, r["tier"], r
        tier = r["tier"]
        self.p = G.unit(*r["at"])
        # the answer must be the city's real gap to London (checked against the offsets in the docstring)
        offs = {"PARIS": 60, "NEW YORK": -300, "DUBAI": 240, "TOKYO": 540, "NEW DELHI": 330, "TEHRAN": 210,
                "KATHMANDU": 345}
        h, m = r["time"]
        assert (h - 12) * 60 + m == offs[r["city"]], r["city"]
        assert r["wrong"] != r["time"]
        self.ans = random.Random(idx * 5).randint(0, 1)     # which button is right
        times = [r["time"], r["wrong"]] if self.ans == 0 else [r["wrong"], r["time"]]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"What time is it in {r['spoken']}?"
        if self.first:
            line = f"{HOOK_LINE} It's noon in London. {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.4)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        # the view: the city at PIN_XY
        R_ = W / 2 * EARTH_KM / SPAN_KM
        east, up, _ = G.frame_axes(self.p)
        c_ = self.p + ((W / 2 - PIN_XY[0]) / R_) * east + ((PIN_XY[1] - GC[1]) / R_) * up
        self.view = (c_ / np.linalg.norm(c_), R_)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal) if prev_view is not None else None
        self.end_view = (self.view[0], self.view[1] * 1.12)
        # day or night there
        sh = sun_height(self.p)
        self.night = sh < -0.02
        self.sky = "☀️" if sh > 0.05 else ("🌅" if h < 12 else "🌇") if sh > -0.11 else "🌙"
        # pictures
        flag = ui["flag"]
        self.city_tag = bq.name_tag(r["city"], flag(r["flag"]), INK, 42)
        self.face_day, self.face_night = ui["face_day"], ui["face_night"]
        self.digital = pill(join(rtext(hhmm(h, m), 60, stroke=6), emoji(self.sky, 54), gap=12), GREEN)
        self.gap = pill(rtext(gap_text(h, m), 34, fill=INK, stroke=0), GOLD)
        self.btn = [time_button(hhmm(*tm), OPT_COLS[j]) for j, tm in enumerate(times)]
        self.btn_ok = time_button(hhmm(*times[self.ans]), rc.YES_COL, "✅")
        self.btn_off = time_button(hhmm(*times[1 - self.ans]), rc.OFF_COL)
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
        # the hands: spinning until the drop, then they swing to the time
        self.target = ((h % 12) * 30 + m * 0.5, m * 6.0)
        self.show_at = -2.0 if self.first else self.fly - 0.25
        self.tag_at = -2.0 if self.first else self.fly + 0.05
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        self.t_set = 0.55                                         # the hands land
        self.t_tags = 0.6
        self.t_fact = 1.25
        # sounds
        if not self.first:
            self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.8), (self.show_at + 0.05, mq.sfx_pling(), 0.4),
                            (self.tag_at + 0.05, mv.sfx_pop(), 0.8)]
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
                        (rv0 + 0.03, mv.sfx_whoosh(0.5), 0.5)]
        for k in range(6):                                         # the hands ratcheting round
            self.sounds.append((rv0 + 0.05 + k * 0.08, mv.sfx_tick(high=k % 2 == 0), 0.35))
        self.sounds += [(rv0 + self.t_set, mv.sfx_ding(), 0.6), (rv0 + self.t_tags, mv.sfx_pop(), 0.8),
                        (rv0 + self.t_tags + 0.12, mq.sfx_pling(), 0.5)]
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

    def camera(self, t):
        if self.cam is None:                                 # round 1: no fly-in, so frame one is sharp
            c, R = self.view
            return c, R * (1 + 0.07 * clamp(t / self.reveal)), 0.0
        rv = t - self.reveal
        if rv <= 0:
            return self.cam.at(t)
        c0, R0, _ = self.cam.at(self.reveal - 1e-3)
        return c0, R0 * (1 + 0.05 * ease_in_out(clamp(rv / 2.5))), 0.0

    def hands(self, t, T):
        """(hour, minute) hand angles: spinning before the drop, swinging to the time after it."""
        rv = t - self.reveal
        spin = (T * 540.0) % 360                              # 1.5 turns a second
        if rv <= 0:
            return spin / 12, spin
        th, tm = self.target
        k = ease_out_back(clamp(rv / self.t_set), 1.3)
        m0 = ((self.t0 + self.reveal) * 540.0) % 360
        h0 = m0 / 12
        m1 = m0 + (tm - m0) % 360 + 720                      # two extra turns on the way
        h1 = h0 + (th - h0) % 360
        return h0 + (h1 - h0) * k, m0 + (m1 - m0) * k

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        rv = t - self.reveal
        ui = self.ui
        c, R, blur = self.camera(t)
        if t > self.fly and rv < 0:
            R *= 1 + 0.03 * beat_pulse(T)
            for bb in self.count_beats:
                tb = t - bb * B
                if 0 <= tb < 0.25:
                    R *= 1 + (0.09 if self.danger else 0.06) * (1 - ease_out_cubic(tb / 0.25))
        im = ui["globe"].render(c, R, GC)
        ui["cmap"].draw(im, c, R, GC, None, 0.8, 0.0)
        im = mm.zoom_blur(im, blur)
        im = rgb_split(im, 22 * blur)
        im.alpha_composite(ui["shade"])
        ks = clamp((t - self.show_at) / 0.3)
        if ks > 0:
            im.alpha_composite(Image.new("RGBA", (W, H), (6, 4, 30, int(70 * ks))))
        if rv > 0.1:                                         # night falls where the sun has set
            im.alpha_composite(night_layer(c, R, ease_out_cubic(clamp((rv - 0.1) / 0.5))))
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        x, y, vis = cap.project(self.p, c, R, GC)
        if vis:
            draw_pin(im, x, y, T, ks)
            if 0 <= rv < 0.7:
                for m in range(3):
                    kr = clamp((rv - m * 0.08) / 0.5)
                    if kr > 0:
                        cap.ring(im, x, y, 30 + 240 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else GOLD,
                                 255 * (1 - kr), 10 - 2 * m, 0.5)
        kt = clamp((t - self.tag_at) / 0.25)
        pulse = 1 + 0.03 * beat_pulse(T)
        if vis and kt > 0:
            paste_center(im, scaled(self.city_tag, ease_out_back(kt, 2.2) * pulse), x, y + 52)
        # the clock, tied to the pin by a little stem
        if vis and ks > 0:
            kcl = ease_out_back(ks, 1.8)
            cx, cy = CLOCK_XY[0] + (x - PIN_XY[0]) * 0.35, CLOCK_XY[1] + (y - PIN_XY[1]) * 0.35
            d = ImageDraw.Draw(im)
            d.line([(cx, cy + CLOCK_R * kcl), (x, y - 70)], fill=INK + (int(255 * ks),), width=12)
            d.line([(cx, cy + CLOCK_R * kcl), (x, y - 70)], fill=(255, 255, 255, int(255 * ks)), width=5)
            ha, ma = self.hands(t, T)
            dark = self.night and rv > self.t_set
            clk = draw_hands(self.face_night if dark else self.face_day, ha, ma, CLOCK_R, dark)
            sc = kcl * pulse
            if rv <= 0:
                for bb in self.count_beats:
                    tb = t - bb * B
                    if 0 <= tb < 0.2:
                        sc *= 1 + 0.08 * (1 - tb / 0.2)
            elif rv < self.t_set + 0.3:
                sc *= 1 + 0.12 * math.sin(math.pi * clamp((rv - self.t_set) / 0.3)) if rv > self.t_set else 1.0
            wob = 4 * math.sin(T * 9) if rv <= 0 else 0.0
            paste_center(im, scaled(clk, sc).rotate(wob, Image.BICUBIC, expand=True), cx, cy)
            if rv > self.t_tags:
                k2 = ease_out_back(clamp((rv - self.t_tags) / 0.25), 2.2)
                if k2 > 0.01:
                    gx_ = min(W - 16 - self.gap.width * 0.48, cx + CLOCK_R + 30 + self.gap.width / 2)
                    paste_center(im, scaled(self.gap, k2).rotate(8, Image.BICUBIC, expand=True), gx_, cy - 40)
        late = []
        if rv > self.t_tags and vis:
            k2 = ease_out_back(clamp((rv - self.t_tags) / 0.25), 2.2) * pulse
            if k2 > 0.01:
                late.append((scaled(self.digital, k2), CLOCK_XY[0], CLOCK_XY[1] + CLOCK_R + 18))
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
            paste_center(im, scaled(self.card, kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y + 20)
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
                         NUM_Y + 20, a)
        for j, bb in enumerate(self.count_beats):
            tb = t - bb * B
            if 0 <= tb < B:
                num = self.nums[3 - j]
                sc = 1.5 - 0.5 * ease_out_cubic(tb / 0.12)
                a = 1 - clamp((tb - 0.22) / 0.2)
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y - 20,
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
            for tg, qx, qy in late:
                paste_center(im, tg, qx, qy)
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
    tts = ow.OwnerTTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    globe = G.GlobeRenderer(W, H, world)
    flags = {}

    def flag(fc):
        if fc not in flags:
            flags[fc] = Image.open(os.path.join(FLAG_DIR, fc + ".png")).convert("RGBA")
        return flags[fc]

    ui = {"globe": globe, "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "flag": flag, "card": question_card(flag("GB")),
          "face_day": clock_face(CLOCK_R, False), "face_night": clock_face(CLOCK_R, True)}
    rounds, view, prev = [], None, ROUNDS[0]["tier"]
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
    r = scenes[-1]                                           # Kathmandu
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(rtext("NOON IN LONDON", 112, stroke=11), emoji("🕛", 100), gap=12), 1010)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 250)
    paste_center(im, mx.fit(rtext("WHAT TIME IS IT HERE?", 104, fill=GOLD, stroke=11), 1020)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 400)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_timezone_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--stills-dir", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    scenes, starts, total, ui = build(a.voice)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        r = sc.r
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {r['city']}: {hhmm(*r['time'])} "
              f"({gap_text(*r['time'])}) not {hhmm(*r['wrong'])}  {sc.sky} sun {sun_height(sc.p):+.2f}  "
              f"(button {sc.ans + 1})")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "timezone_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"tz_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_timezone")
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
