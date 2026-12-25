#!/usr/bin/env python3
""""NIGER OR NIGERIA?" Short (1080x1920): countries everyone mixes up, 7 rounds, no intro, no ending screen.

Each round the globe flies to one country, which glows pink, and the two buttons carry the two names people
confuse (Niger / Nigeria, Slovakia / Slovenia, Dominica / Dominican Republic...). A 3-2-1 runs on the beat
(camera punches, the buttons bounce, heartbeat and a red flash on the danger levels). On the drop the right
button turns green and flies to the middle over a sunburst, the wrong one falls away, the country fills with
its flag and gets its name tag, and the camera pulls back to show the look-alike twin too (orange, with its
own tag) when it is nearby. A fun fact pops up. Frame one is round 1 with the hook "ONLY 1% GET #7"; one like
call-out after round 3; it ends on round 7.

The narrator says a few names through fixed phonemes (Dominica is dom-ih-NEE-ka, not like Dominican).

Engine from make_border_quiz.py / make_real_capital_quiz.py. Borders: Natural Earth 1:50m (public domain).
Flags: public domain.

    python3 make_mixup_quiz.py
    python3 make_mixup_quiz.py --stills 1,4.5,9
    python3 make_mixup_quiz.py --cover
"""

import argparse
import hashlib
import math
import multiprocessing as mp
import os
import random
import re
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
import make_real_capital_quiz as rc  # noqa: E402
import make_true_size_quiz as ts  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rfont, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, glitch, rgb_split, sfx_heartbeat, shake  # noqa: E402
from make_video import SR, clamp, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, emoji, paste_center, \
    rounded_card, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
BPM = 130
B = 60 / BPM
GC = (540, 1000)
CARD_Y = 440
NUM_Y = 680
BTN_X, BTN_Y = rc.BTN_X, rc.BTN_Y
FACT_Y = 1612
HOOK_Y = 1745
CTA_Y = 1660
FLY_BEATS = 2
TAIL_BEATS = 6
CTA_AFTER, CTA_BEATS = (3,), 4
REVEAL_FLY = 0.75
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN = rc.GREEN
COL_LIT = (255, 60, 150)             # the mystery country
COL_TWIN = (255, 160, 25)            # its look-alike, after the reveal
TAG_OK = (24, 160, 85)
OPT_COLS = ((235, 70, 140), (40, 150, 230))

# the country that lights up, its flag; the look-alike, its flag; the two buttons (left, right) and which one
# is right; tier; fact, fact emoji; how to say the two buttons; the spoken answer; sticker
ROUNDS = [
    ("AUT", "AT", "AUSTRIA", "AUS", "AU", "AUSTRALIA", ("AUSTRALIA", "AUSTRIA"), 1, "EASY",
     "Austria sells 'No kangaroos' T-shirts", "🦘", ("Australia", "Austria"),
     "Austria! No kangaroos here!", "😎"),
    ("NER", "NE", "NIGER", "NGA", "NG", "NIGERIA", ("NIGER", "NIGERIA"), 0, "EASY",
     "Nigeria has 8× more people than Niger", "👥", ("Niger", "Nigeria"), "Niger! Not Nigeria!",
     "🔥"),
    ("SVN", "SI", "SLOVENIA", "SVK", "SK", "SLOVAKIA", ("SLOVAKIA", "SLOVENIA"), 1, "MEDIUM",
     "even their flags look almost the same", "🏳️", ("Slovakia", "Slovenia"), "Slovenia!", "🤯"),
    ("SDS", "SS", "SOUTH SUDAN", "SDN", "SD", "SUDAN", ("SOUTH SUDAN", "SUDAN"), 0, "MEDIUM",
     "the world's newest country (2011)", "🎂", ("South Sudan", "Sudan"), "South Sudan!", "😳"),
    ("COG", "CG", "CONGO", "COD", "CD", "DR CONGO", ("CONGO", "DR CONGO"), 0, "HARD",
     "its capital faces Kinshasa across a river", "🌊", ("Congo", "D R Congo"),
     "Congo! The small one!", "😱"),
    ("DMA", "DM", "DOMINICA", "DOM", "DO", "DOMINICAN REPUBLIC", ("DOMINICAN REP.", "DOMINICA"), 1, "INSANE",
     "the Dominican Republic is 65× bigger", "🏝️", ("the Dominican Republic", "Dominica"),
     "Dominica! The tiny island!", "💀"),
    ("GNB", "GW", "GUINEA-BISSAU", "GIN", "GN", "GUINEA", ("GUINEA", "GUINEA-BISSAU"), 1, "IMPOSSIBLE",
     "there are 4 Guineas on the world map", "🤯",
     ("Guinea", "Guinea-Bissau"), "Guinea-Bissau!", "👑"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE
FIX_PHONEMES = [  # (what the phonemizer says, what it should say)
    (r"dəmˈɪnɪkə(?![a-zɚɹ])", "dˌɑːmɪnˈiːkə"),            # Dominica: dom-ih-NEE-ka (Dominican stays as it is)
    (r"slʌvˈækiə", "sloʊvˈɑːkiə"),                        # Slovakia: slo-VAH-kia
    (r"ɡˈɪnibˈɪsaʊ", "ɡˈɪni bɪsˈaʊ"),                     # Guinea-Bissau: GHINNY bih-SOW
]


class FixedTTS(mv.TTS):
    """Kokoro with a few pronunciations fixed at the phoneme level."""
    fixes = FIX_PHONEMES

    def say(self, text, speed=1.04):
        from kokoro_onnx.tokenizer import Tokenizer
        text = mv.speakable(text)
        ph = Tokenizer().phonemize(text, self.lang)
        fixed = ph
        for pat, rep in self.fixes:
            fixed = re.sub(pat, rep, fixed)
        if fixed == ph:
            return super().say(text, speed)
        key = hashlib.sha1(f"{self.voice}|{speed}|ph:{fixed}".encode()).hexdigest()[:16]
        path = os.path.join(mv.CACHE_DIR, key + ".npy")
        if os.path.exists(path):
            return np.load(path)
        if self.k is None:
            mv.ensure_models()
            from kokoro_onnx import Kokoro
            self.k = Kokoro(os.path.join(mv.MODEL_DIR, "kokoro.onnx"), os.path.join(mv.MODEL_DIR, "voices.bin"))
        samples, sr = self.k.create(fixed, voice=self.voice, speed=speed, lang=self.lang, is_phonemes=True)
        from scipy.signal import resample_poly
        audio = resample_poly(samples.astype(np.float64), SR, sr)
        nz = np.nonzero(np.abs(audio) > 0.01)[0]
        if len(nz):
            audio = audio[max(0, nz[0] - int(0.03 * SR)): nz[-1] + int(0.08 * SR)]
        audio = audio / (np.abs(audio).max() + 1e-9) * 0.9
        np.save(path, audio)
        return audio


def fit(im, max_w=960):
    return scaled(im, min(1.0, max_w / im.width))


def question_card():
    a = join(rtext("WHICH ONE", 80, stroke=8), rtext("IS THIS?", 84, fill=GOLD, stroke=8), emoji("🤔", 76), gap=4)
    b = join(rtext("most people mix these up", 44, fill=(215, 220, 245), stroke=5), emoji("😵", 46), gap=10)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 30, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 12 + a.height / 2)
    paste_center(card, b, card.width / 2, 18 + a.height + b.height / 2)
    return fit(card, 1000)


def opt_button(name, col, mark=None):
    w, h = 470, 128
    room = w - 56 - (72 if mark else 0)
    size = 64
    while rfont(size).getlength(name) > room and size > 30:
        size -= 2
    body = rtext(name, size, stroke=6)
    if mark:
        body = join(emoji(mark, 58), body, gap=12)
    card = rounded_card(w, h, 34, col + (255,), outline=(255, 255, 255, 255), width=6)
    paste_center(card, body, w / 2, h / 2)
    out = Image.new("RGBA", (w + 30, h + 34))
    sh = Image.new("RGBA", out.size)
    ImageDraw.Draw(sh).rounded_rectangle((15, 24, 15 + w, 24 + h), 34, fill=(0, 0, 20, 150))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    out.alpha_composite(card, (15, 10))
    return out


def main_extent(cty, c):
    east, up, _ = G.frame_axes(c)
    p = cty.main
    return max(np.abs(p @ east).max(), 1e-4), max(np.abs(p @ up).max(), 1e-4)


def tag_spot(box, x, y, tag, side):
    """Where a name tag goes: on the country when it is big enough to show around the tag, else just above
    (side -1) or below (side 1) it."""
    if box[3] - box[1] > 2.4 * tag.height and box[2] - box[0] > 0.8 * tag.width:
        return x, y
    cx = (box[0] + box[2]) / 2
    if side < 0:
        return cx, box[1] - tag.height / 2 - 14
    return cx, box[3] + tag.height / 2 + 14


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        (code, fcode, name, tcode, tfcode, tname, opts, ans, tier, fact, femoji, spoken, said, stick) = r
        self.idx, self.ui, self.tier, self.ans = idx, ui, tier, ans
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"Which one is this? {spoken[0]}, or {spoken[1]}?"
        if self.first:
            line = f"{HOOK_LINE} {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.2 if self.first else 2.4)
        c0 = max(FLY_BEATS + 2, math.ceil((0.12 + q_len) / B))
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        world = ui["globe"].world
        self.target = world.codes.index(code)
        _, self.near, _ = world.country(code)
        self.C, self.T = ui["country"](code), ui["country"](tcode)
        c = self.C.anchor
        ex, uy = main_extent(self.C, c)
        self.view = (c, float(np.clip(min(190 / ex, 160 / uy), 520, 9000)))
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal)
        self.twin_on = math.acos(min(1.0, float(self.C.anchor @ self.T.anchor))) < 0.5
        if self.twin_on:                                     # pull back to show the look-alike too
            rv_c = self.C.anchor + self.T.anchor
            rv_c /= np.linalg.norm(rv_c)
            pts = np.concatenate([self.C.main, self.T.main])
            east, up, _ = G.frame_axes(rv_c)
            R1 = min(390 / np.abs(pts @ east).max(), 300 / np.abs(pts @ up).max())
            self.rview = (rv_c, float(np.clip(R1, 480, 9000)))
        else:
            self.rview = (c, self.view[1] * 1.12)
        self.end_view = (self.rview[0], self.rview[1] * 1.06)
        self.flag = ui["flag"](fcode)
        self.tflag = ui["flag"](tfcode)
        self.fcols = mm.flag_colours(self.flag)
        self.tag_ok = bq.name_tag(name, self.flag, TAG_OK, 46)
        self.tag_twin = bq.name_tag(tname, self.tflag, COL_TWIN, 38)
        self.qmark = rtext("?", 120, fill=(255, 255, 255), stroke=10)
        self.card = ui["card"]
        self.btn = [opt_button(o, OPT_COLS[j]) for j, o in enumerate(opts)]
        self.btn_ok = opt_button(opts[ans], rc.YES_COL, "✅")
        self.btn_off = opt_button(opts[1 - ans], rc.OFF_COL)
        fs = 40
        while rfont(fs).getlength(fact) > 800 and fs > 24:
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
        self.lit_at = max(0.0, self.fly - 0.3)
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        # sounds
        if not self.first:
            self.sounds.append((0.0, mv.sfx_whoosh(0.5), 0.8))
        self.sounds += [(self.lit_at + 0.05, mv.sfx_pop(), 0.8), (self.lit_at + 0.05, mq.sfx_pling(), 0.4)]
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
                        (rv0 + 0.05, mq.sfx_pling(), 0.6), (rv0 + 0.1, mv.sfx_whoosh(0.6), 0.5),
                        (rv0 + 0.5, mv.sfx_pop(), 0.8)]
        if self.twin_on:
            self.sounds += [(rv0 + 0.75, mv.sfx_pop(), 0.7), (rv0 + 0.75, mv.sfx_click(), 0.4)]
        if not self.last:
            self.sounds.append((self.dur - 0.3, mv.sfx_whoosh(0.4), 0.6))
        if tts:
            v_a = tts.say(said, speed=1.12)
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
        self.conf = [(rr.uniform(-1, 1) * 650, rr.uniform(-1250, -400), rr.randint(12, 24), rr.choice(self.fcols),
                      rr.uniform(0, 3)) for _ in range(60)]

    def camera(self, t):
        rv = t - self.reveal
        if rv <= 0:
            return self.cam.at(t)
        c0, R0, _ = self.cam.at(self.reveal - 1e-3)
        c1, R1 = self.rview
        k = clamp((rv - 0.1) / REVEAL_FLY)
        e = ease_in_out(k)
        R = math.exp(math.log(R0) + (math.log(R1) - math.log(R0)) * e)
        R *= 1 + 0.06 * ease_in_out(clamp((rv - 0.1 - REVEAL_FLY) / 2.5))
        return G.slerp(c0, c1, e), R, 0.0

    def render(self, t, header=True):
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
        fa = 0.95 * clamp((rv - 0.15) / 0.3) if rv > 0 else 0.0
        im = ui["globe"].render(c, R, GC, self.near if fa > 0 else None, 1.0 if fa > 0 else 0.0, self.flag, fa)
        ui["cmap"].draw(im, c, R, GC, self.target if fa > 0 else None, 0.8, 0.0)
        im = mm.zoom_blur(im, blur)
        im = rgb_split(im, 22 * blur)
        polys = bq.country_polys(self.C, c, R)
        if rv > 0 and self.twin_on:                          # the look-alike lights up orange
            ft = clamp((rv - 0.6) / 0.3)
            if ft > 0:
                ts.fill_polys(im, bq.country_polys(self.T, c, R), COL_TWIN, ft, 0.6, (255, 255, 255), 225, 4)
        lit = clamp((t - self.lit_at) / 0.2)
        if lit > 0:                                          # the mystery country: pink, pulsing on the beat
            if rv <= 0:
                ts.fill_polys(im, polys, COL_LIT, lit, 0.5 + 0.5 * beat_pulse(T), (255, 255, 255),
                              int(205 + 40 * beat_pulse(T)), 5)
            else:                                            # its flag shows through; keep the glow and outline
                ts.fill_polys(im, polys, (40, 230, 120), 1.0, 0.6 * (1 - 0.5 * fa), (255, 255, 255),
                              int(235 * (1 - fa)), 5)
        im.alpha_composite(ui["shade"])
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        x, y, vis = cap.project(self.C.anchor, c, R, GC)
        box = ts.screen_box(polys) or (x, y, x, y)
        bw, bh = box[2] - box[0], box[3] - box[1]
        small = bw + bh < 160
        if lit > 0 and vis and small:                        # rings so a tiny island can't be missed
            for j in range(2):
                ph = ((T * 1.1 + j * 0.5) % 1.0)
                cap.ring(im, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, 30 + 110 * ph,
                         (255, 255, 255) if rv <= 0 else (60, 240, 140), 230 * (1 - ph) * lit, 6, 1.0)
        if rv <= 0 and lit > 0 and vis:                      # a big "?" over it (above it, if it would hide it)
            kq = ease_out_back(clamp((t - self.lit_at) / 0.3), 2.2) * (1 + 0.08 * beat_pulse(T))
            qy = y if bw > 260 and bh > 200 else box[1] - 75
            paste_center(im, scaled(self.qmark, kq).rotate(8 * math.sin(T * 3), Image.BICUBIC, expand=True), x, qy,
                         0.95)
        # name tags after the reveal: on the country, or next to it when the tag would cover it
        items = []
        if rv > 0.45 and vis:
            items.append((self.tag_ok, *tag_spot(box, x, y, self.tag_ok, -1), clamp((rv - 0.45) / 0.25)))
        if rv > 0.75 and self.twin_on:
            tx, ty, tvis = cap.project(self.T.anchor, c, R, GC)
            if tvis:
                tbox = ts.screen_box(bq.country_polys(self.T, c, R)) or (tx, ty, tx, ty)
                items.append((self.tag_twin, *tag_spot(tbox, tx, ty, self.tag_twin, 1), clamp((rv - 0.75) / 0.25)))
        placed = bq.place_tags([(tg, a, b_) for tg, a, b_, _ in items])
        for (tg, _, _, k), (px, py) in zip(items, placed):
            s = ease_out_back(k, 2.2) * (1 + 0.03 * beat_pulse(T))
            if s > 0.01:
                paste_center(im, scaled(tg, s), px, py)
        d = ImageDraw.Draw(im)
        if header:
            paste_center(im, self.count, 92, 222)
            x0, x1, yb, bh = 160, 1000, 222, 22
            frac = 1.0 if t < self.fly else max(0.0, 1 - (t - self.fly) / (self.reveal - self.fly))
            d.rounded_rectangle((x0 - 5, yb - bh / 2 - 5, x1 + 5, yb + bh / 2 + 5), 16, fill=INK + (235,))
            colr = (255, 255, 255) if frac > 0.6 else CYAN if frac > 0.3 else PINK
            if frac > 0.01:
                d.rounded_rectangle((x0, yb - bh / 2, x0 + (x1 - x0) * frac, yb + bh / 2), 11, fill=colr + (255,))
            paste_center(im, self.tag, x0 + self.tag.width / 2, 285)
            nk = self.idx if rv > 0 else self.idx - 1
            if nk > 0:
                sc = 1 + 0.5 * (1 - ease_out_cubic(rv / 0.25)) if 0 < rv < 0.25 else 1.0
                stk = self.streak[nk]
                paste_center(im, scaled(stk, sc), x1 - stk.width / 2 + 10, 288)
        kc = 1.0 if self.first else ease_out_back(clamp((t - 0.05) / 0.3), 1.6)
        if kc > 0.01:
            paste_center(im, scaled(self.card, kc * (1 + 0.015 * beat_pulse(T))), W / 2, CARD_Y)
        # the two names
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
            tc = rv - 0.3
            if tc > 0 and vis:                               # confetti in the flag's colours
                for vx, vy, sz, cc, spin in self.conf:
                    px, py = x + vx * tc, y + vy * tc + 2400 * tc * tc
                    if py < H:
                        w2 = sz * abs(math.cos(spin + tc * 9))
                        d = ImageDraw.Draw(im)
                        d.rectangle((px - w2 / 2, py - sz / 2, px + w2 / 2, py + sz / 2), fill=cc + (255,),
                                    outline=INK + (255,))
            sk = ease_out_back((rv - 1.3) / 0.25, 2.2)
            if sk > 0.01:
                paste_center(im, scaled(self.sticker, sk).rotate(14 * math.sin(rv * 7), Image.BICUBIC, expand=True),
                             935, 1290)
            fk = ease_out_back((rv - 1.1) / 0.3)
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
    tts = FixedTTS(voice, "en-us") if voice != "none" else None
    world = G.World()
    globe = G.GlobeRenderer(W, H, world)
    countries, flags = {}, {}

    def country(code):
        if code not in countries:
            countries[code] = bq.Country(world, code)
        return countries[code]

    def flag(fc):
        if fc not in flags:
            flags[fc] = Image.open(os.path.join(FLAG_DIR, fc + ".png")).convert("RGBA")
        return flags[fc]

    ui = {"globe": globe, "shade": mm.shade_overlay(0.8), "vig": [mc.red_vignette(i / 10) for i in range(11)],
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "country": country, "flag": flag,
          "card": question_card()}
    rounds, view, prev = [], (G.unit(0, 40), 520.0), ROUNDS[0][8]
    for i, r in enumerate(ROUNDS, 1):
        sc = Round(i, r, view, prev, ui, tts)
        rounds.append(sc)
        view, prev = sc.end_view, r[8]
    starts, t = [], 0.0
    for sc in rounds:
        sc.t0 = t
        starts.append(t)
        t += sc.dur
    return rounds, starts, t, ui


def make_cover(scenes, ui, path):
    r = scenes[1]                                            # Niger, lit up, with NIGER / NIGERIA
    im = r.render(r.count_beats[0] * B - 0.25, header=False)
    paste_center(im, fit(join(rtext("NIGER", 112, fill=GOLD, stroke=11), rtext("OR", 80, stroke=8),
                              rtext("NIGERIA?", 112, fill=GOLD, stroke=11), emoji("🤯", 96), gap=18), 1020)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 200)
    paste_center(im, fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_mixup_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    scenes, starts, total, ui = build(a.voice)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  R {sc.view[1]:5.0f} -> "
              f"{sc.rview[1]:5.0f}  twin {'on' if sc.twin_on else 'off'}")
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "mixup_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"mx_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_mixup")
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
