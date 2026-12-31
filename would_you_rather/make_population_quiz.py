#!/usr/bin/env python3
""""WHO HAS MORE PEOPLE?" Short (1080x1920): 7 country duels. No intro, no ending.

Each round the globe flies to two countries, tinted in the buttons' colours, each with a tag and a "👥 ???"
counter. Often the one that looks much bigger on the map has fewer people. On the drop the counters roll up to
the real numbers, the winner fills with its flag (people burst out of it), the other greys out, the right button
flies to the middle and the other falls. The traps: Japan beats Australia, the UK beats Argentina, Iraq beats
Saudi Arabia, and tiny Bangladesh has more people than all of Russia.
Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3.

Populations: UN World Population Prospects 2024, estimates for 2025, rounded to the million. The script
stops if a duel is closer than 15%, so the answer holds whichever source you check.
Map: Natural Earth 1:50m. Flags: public domain. Engine from make_mountain_quiz.py.

    python3 make_population_quiz.py
    python3 make_population_quiz.py --stills 1,4.5,9
    python3 make_population_quiz.py --check
    python3 make_population_quiz.py --cover
"""

import argparse
import json
import math
import multiprocessing as mp
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from shapely.geometry import shape  # noqa: E402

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
VIEW_DROP = 70                                          # px the countries sit below the globe centre (clear of 3-2-1)
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN = rc.GREEN
OPT_COLS = mx.OPT_COLS
OFF_COL = (88, 88, 116)
CONF_COLS = [(255, 70, 150), (255, 214, 60), (70, 225, 255), (120, 255, 140), (255, 140, 40), (200, 120, 255),
             (255, 255, 255)]
PEOPLE = ["👨", "👩", "👧", "👦", "👵", "👴", "🧑", "👶"]
MIN_MARGIN = 1.15

# the two countries: (name, flag, Natural Earth code, people in millions, spoken name), the tag's offset from the
# country's label point (px, a line points back when it is not 0) and an optional label point (lon, lat); tier,
# fact, emoji, spoken answer, sticker. The answer is whichever has more people.
ROUNDS = [
    dict(a=("USA", "US", "USA", 347, "The U.S.A."), b=("CANADA", "CA", "CAN", 40, "Canada"),
         tier="EASY", fact="Canada is bigger, but the USA has 8x the people", femoji="🍁",
         said="The U.S.A.! Over eight times more!", sticker="😎"),
    dict(a=("JAPAN", "JP", "JPN", 123, "Japan"), b=("AUSTRALIA", "AU", "AUS", 27, "Australia"),
         tier="EASY", fact="Australia is 20x bigger than Japan", femoji="🦘",
         said="Japan! Over four times more!", sticker="🔥", off={"JPN": (260, 0), "AUS": (300, -40)}),
    dict(a=("UK", "GB", "GBR", 70, "The U.K."), b=("ARGENTINA", "AR", "ARG", 46, "Argentina"),
         tier="MEDIUM", fact="Argentina is over 11x bigger than the UK", femoji="📏",
         said="The U.K.! Tiny, but packed!", sticker="🤯", off={"GBR": (170, 150), "ARG": (-230, -40)}),
    dict(a=("NIGERIA", "NG", "NGA", 238, "Nigeria"), b=("ALGERIA", "DZ", "DZA", 47, "Algeria"),
         tier="MEDIUM", fact="Nigeria has the most people in Africa", femoji="🌍",
         said="Nigeria! Five times more!", sticker="😳", off={"NGA": (260, 0)}),
    dict(a=("EGYPT", "EG", "EGY", 118, "Egypt"), b=("GERMANY", "DE", "DEU", 84, "Germany"),
         tier="HARD", fact="most Egyptians live along the Nile", femoji="🌊",
         said="Egypt! Way more than Germany!", sticker="😱", off={"DEU": (-170, 110), "EGY": (250, 0)}),
    dict(a=("IRAQ", "IQ", "IRQ", 47, "Iraq"), b=("SAUDI ARABIA", "SA", "SAU", 35, "Saudi Arabia"),
         tier="INSANE", fact="Saudi Arabia is about 5x bigger than Iraq", femoji="🐪",
         said="Iraq! Not Saudi Arabia!", sticker="💀", off={"IRQ": (-250, -20)}),
    dict(a=("BANGLADESH", "BD", "BGD", 176, "Bangladesh"), b=("RUSSIA", "RU", "RUS", 144, "Russia"),
         tier="IMPOSSIBLE", fact="Russia is over 100x bigger than Bangladesh", femoji="🐻",
         said="Bangladesh! More than all of Russia!", sticker="👑", off={"BGD": (250, -130)}),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


def load_borders():
    d = json.load(open(G.DATA))
    out = {}
    for f in d["features"]:
        p = f["properties"]
        out[p["ADM0_A3"]] = (shape(f["geometry"]), (p["LABEL_X"], p["LABEL_Y"]))
    return out


def pieces(g):
    return list(g.geoms) if g.geom_type == "MultiPolygon" else [g]


class Country:
    def __init__(self, feats, code, label=None):
        g, lbl = feats[code]
        ps = pieces(g)
        big = max(p.area for p in ps)
        self.rings = [G.unit(*np.array(p.exterior.coords).T) for p in ps]
        self.main = [G.unit(*np.array(p.exterior.coords).T) for p in ps if p.area > 0.05 * big]
        self.label = G.unit(*(label or lbl))


def limb_polys(rings, c, R):
    """Screen polygons; points round the back of the globe are pulled onto its edge."""
    polys = []
    for ring in rings:
        X, Y, dep = bq.project_pts(ring, c, R)
        if dep.max() <= 0 or X.max() < -50 or X.min() > W + 50 or Y.max() < -50 or Y.min() > H + 50:
            continue
        if (X.max() - X.min()) + (Y.max() - Y.min()) < 2:
            continue
        back = dep < 0
        if back.any():
            dx, dy = X - GC[0], Y - GC[1]
            L = np.hypot(dx, dy) + 1e-9
            X = np.where(back, GC[0] + dx / L * R, X)
            Y = np.where(back, GC[1] + dy / L * R, Y)
        polys.append(list(zip(X.tolist(), Y.tolist())))
    return polys


def question_card():
    a = rtext("WHO HAS", 74, stroke=8)
    b = join(rtext("MORE PEOPLE?", 96, fill=GOLD, stroke=9), emoji("👥", 88), gap=12)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 24, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 14 + a.height + b.height / 2)
    return mx.fit(card, 1000)


_COUNT = {}


def counter(text, col, size=44):
    """The '👥 123M' pill under a country's tag."""
    key = (text, col, size)
    if key not in _COUNT:
        body = join(emoji("👥", size - 4), rtext(text, size, stroke=5), gap=8)
        card = rounded_card(body.width + 34, body.height + 12, (body.height + 12) // 2, col + (245,),
                            outline=(255, 255, 255, 255), width=4)
        paste_center(card, body, card.width / 2, card.height / 2)
        _COUNT[key] = card
    return _COUNT[key]


def stack(top, bottom, gap=-6):
    out = Image.new("RGBA", (max(top.width, bottom.width), top.height + bottom.height + gap))
    out.alpha_composite(top, ((out.width - top.width) // 2, 0))
    out.alpha_composite(bottom, ((out.width - bottom.width) // 2, top.height + gap))
    return out


def draw_leader(im, ax, ay, rect_, col):
    x0, y0, x1, y1 = rect_
    qx, qy = min(max(ax, x0), x1), min(max(ay, y0), y1)
    if math.hypot(ax - qx, ay - qy) < 24:
        return
    d = ImageDraw.Draw(im)
    d.line([(qx, qy), (ax, ay)], fill=INK + (255,), width=10)
    d.line([(qx, qy), (ax, ay)], fill=(255, 255, 255, 255), width=5)
    d.ellipse((ax - 13, ay - 13, ax + 13, ay + 13), fill=INK + (255,))
    d.ellipse((ax - 9, ay - 9, ax + 9, ay + 9), fill=col + (255,), outline=(255, 255, 255, 255), width=3)


def tint(im, polys_cols, a):
    if a <= 0:
        return
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    for polys, col in polys_cols:
        for p in polys:
            if len(p) > 2:
                d.polygon(p, fill=col + (int(215 * a),))
    for polys, col in polys_cols:
        lc = tuple(min(255, v + 70) for v in col)
        for p in polys:
            if len(p) > 2:
                d.line(p + [p[0]], fill=lc + (int(250 * a),), width=5)
    im.alpha_composite(lay)


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier, self.r = idx, ui, r["tier"], r
        tier = r["tier"]
        feats = ui["feats"]
        a, b = r["a"], r["b"]
        win, lose = (a, b) if a[3] > b[3] else (b, a)
        assert win[3] >= MIN_MARGIN * lose[3], f"{a[0]} vs {b[0]} is too close to call"
        self.win, self.lose = win, lose
        self.ans = random.Random(idx * 5).randint(0, 1)     # which button is right
        self.opts = [win, lose] if self.ans == 0 else [lose, win]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"{self.opts[0][4]}, or {self.opts[1][4]}?"
        if self.first:
            line = f"{HOOK_LINE} Who has more people? {line}"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.4)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        # the two countries and the view that fits both
        lbl = r.get("label", {})
        self.cty = {o[2]: Country(feats, o[2], lbl.get(o[2])) for o in (a, b)}
        pts = np.concatenate([rg for o in (a, b) for rg in self.cty[o[2]].main])
        mid = sum(np.concatenate(self.cty[o[2]].main).mean(0) for o in (a, b))     # both count the same
        mid /= np.linalg.norm(mid)
        c_, R_ = ow.fit_view(pts, mid, 400, 300, 440, 8000)
        up_ = G.frame_axes(c_)[1]
        c_ = c_ + (VIEW_DROP / R_) * up_
        self.view = (c_ / np.linalg.norm(c_), R_)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal) if prev_view is not None else None
        self.end_view = (self.view[0], self.view[1] * 1.12)
        # pictures
        flag = ui["flag"]
        self.col = {}
        self.tags = {}
        offs = r.get("off", {})
        for j, o in enumerate(self.opts):
            self.col[o[2]] = OPT_COLS[j]
            nt = bq.name_tag(o[0], flag(o[1]), OPT_COLS[j], 40)
            self.tags[o[2]] = dict(pre=stack(nt, counter("???", INK)), off=offs.get(o[2], (0, 0)), name=nt,
                                   flag=flag(o[1]))
        self.win_name = bq.name_tag(win[0], flag(win[1]), GREEN, 46)
        self.lose_name = bq.grey_tag(lose[0], flag(lose[1]))
        self.win_flag = flag(win[1])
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
        rr = random.Random(idx * 71)
        self.people = [(emoji(rr.choice(PEOPLE), rr.randint(46, 64)), rr.uniform(-1, 1) * 520,
                        rr.uniform(-1250, -500), rr.uniform(-200, 200)) for _ in range(18)]
        self.show_at = -2.0 if self.first else self.fly - 0.2      # round 1: all there on frame one
        self.tag_at = -2.0 if self.first else self.fly + 0.1
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        self.t_roll = 0.05                                         # the counters roll up (0.6 s)
        self.t_tags = 0.7
        self.t_fact = 1.25
        # sounds
        if not self.first:
            self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.8), (self.show_at + 0.05, mq.sfx_pling(), 0.4),
                            (self.tag_at + 0.05, mv.sfx_pop(), 0.8), (self.tag_at + 0.15, mv.sfx_pop(), 0.6)]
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
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, mv.sfx_ding(), 1.0), (rv0 + 0.02, mq.sfx_glitch(), 0.5)]
        for k in range(8):                                         # the counters ticking up
            self.sounds.append((rv0 + self.t_roll + k * 0.07, mv.sfx_tick(high=k % 2 == 0), 0.35))
        self.sounds += [(rv0 + self.t_tags - 0.05, mq.sfx_pling(), 0.6), (rv0 + self.t_tags, mv.sfx_pop(), 0.8)]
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

    def tag_pic(self, code, rv):
        """The tag (name over counter) as it is at rv: '???', rolling, then the result."""
        tg = self.tags[code]
        win = code == self.win[2]
        if rv <= self.t_roll:
            return tg["pre"]
        pop = self.win[3] if win else self.lose[3]
        k = ease_out_cubic(clamp((rv - self.t_roll) / 0.6))
        if rv < self.t_tags:
            return stack(tg["name"], counter(f"{int(round(pop * k))}M", INK))
        if win:
            return stack(self.win_name, counter(f"{pop}M", GREEN, 52))
        return stack(self.lose_name, counter(f"{pop}M", OFF_COL, 38))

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
            im.alpha_composite(Image.new("RGBA", (W, H), (6, 4, 30, int(165 * ks))))
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        wcode, lcode = self.win[2], self.lose[2]
        polys = {k: limb_polys(cty.rings, c, R) for k, cty in self.cty.items()}
        fa = ease_out_cubic(clamp((rv - 0.05) / 0.25)) if rv > 0 else 0.0
        if ks > 0:
            tint(im, [(polys[k], self.col[k]) for k in (wcode, lcode)], ks * (1 - fa))
            if fa > 0:
                lay = Image.new("RGBA", (W, H))
                ld = ImageDraw.Draw(lay)
                for p in polys[lcode]:
                    if len(p) > 2:
                        ld.polygon(p, fill=OFF_COL + (int(210 * fa),))
                        ld.line(p + [p[0]], fill=(150, 150, 170, int(220 * fa)), width=3)
                im.alpha_composite(lay)
                ow.flag_fill(im, polys[wcode], self.win_flag, 0.92 * fa, glow_col=GOLD, ew=5)
        # where the tags go
        spots = {}
        for code, cty in self.cty.items():
            x, y, vis = cap.project(cty.label, c, R, GC)
            if vis:
                spots[code] = (x, y)
        wx, wy = spots.get(wcode, (W / 2, GC[1]))
        if 0 <= rv < 0.7 and wcode in spots:                 # the burst on the winner
            for m in range(3):
                kr = clamp((rv - m * 0.08) / 0.5)
                if kr > 0:
                    cap.ring(im, wx, wy, 30 + 260 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else GOLD,
                             255 * (1 - kr), 10 - 2 * m, 1.0)
        kt = clamp((t - self.tag_at) / 0.25)
        pulse = 1 + 0.03 * beat_pulse(T)
        items = []
        for j, o in enumerate(self.opts):
            code = o[2]
            if code not in spots:
                continue
            pic = self.tag_pic(code, rv)
            if rv > self.t_tags:
                s = ease_out_back(clamp((rv - self.t_tags) / 0.25), 2.2) * pulse
                a = 1.0 if code == wcode else 1 - 0.35 * clamp((rv - self.t_tags) / 0.3)
            else:
                kk = ease_out_back(clamp((t - self.tag_at - 0.1 * j) / 0.25), 2.2) if t > self.tag_at else 0.0
                s, a = kk * pulse, 1.0
                if rv <= 0:                                  # the "???" shakes on the beats
                    for bb in self.count_beats:
                        tb = t - bb * B
                        if 0 <= tb < 0.2:
                            s *= 1 + 0.07 * (1 - tb / 0.2)
            if s <= 0.01:
                continue
            x, y = spots[code]
            ox, oy = self.tags[code]["off"]
            items.append((code, scaled(pic, s), x, y, x + ox, y + oy, a))
        placed = bq.place_tags([(p_, tx, ty) for _, p_, _, _, tx, ty, _ in items])
        late = []
        for (code, p_, x, y, _, _, a), (qx, qy) in zip(items, placed):
            lead_col = GREEN if (code == wcode and rv > self.t_tags) else OFF_COL if rv > self.t_tags else \
                self.col[code]
            if self.tags[code]["off"] != (0, 0):
                draw_leader(im, x, y, rc.rect(qx, qy, p_, -6), lead_col)
            if code == wcode and rv > 0:
                late.append((p_, qx, qy))
            else:
                paste_center(im, p_, qx, qy, a)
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
                paste_center(im, scaled(num, sc).rotate(-6 + 4 * j, Image.BICUBIC, expand=True), W / 2, NUM_Y - 40,
                             a * 0.9)
        if self.opener is not None and rv <= 0:
            so = 1 + 0.12 * (1 - ease_out_cubic(clamp(t / 0.18)))
            paste_center(im, scaled(self.opener, so * (1 + 0.04 * beat_pulse(T))).rotate(-3, Image.BICUBIC,
                                                                                        expand=True), W / 2, HOOK_Y)
        if rv > 0:
            tp = rv - 0.1
            if tp > 0 and wcode in spots:                    # people burst out of the winner
                for pic, vx, vy, spin in self.people:
                    px, py = wx + vx * tp, wy + vy * tp + 2600 * tp * tp
                    if py < H + 80:
                        paste_center(im, pic.rotate(spin * tp, Image.BICUBIC, expand=True), px, py,
                                     1 - clamp((tp - 0.9) / 0.3))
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
          "cmap": mcq.ColourMap(world), "burst": mq.sunburst(620, GREEN), "flag": flag, "card": question_card(),
          "feats": load_borders()}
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
    r = scenes[-1]                                           # Bangladesh or Russia?
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(rtext("WHO HAS", 124, stroke=12), 1000).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 245)
    paste_center(im, mx.fit(join(rtext("MORE PEOPLE?", 118, fill=GOLD, stroke=11), emoji("👥", 104), gap=12),
                            1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 395)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_population_quiz.mp4"))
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
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  R {sc.view[1]:7.0f}  "
              f"{sc.win[0]} {sc.win[3]}M beats {sc.lose[0]} {sc.lose[3]}M ({sc.win[3] / sc.lose[3]:.2f}x)  "
              f"(button {sc.ans + 1})")
        if a.check:
            c, R = sc.view
            for code, cty in sc.cty.items():
                x, y, v = cap.project(cty.label, c, R, GC)
                ps = limb_polys(cty.rings, c, R)
                xs = [p[0] for q in ps for p in q]
                ys = [p[1] for q in ps for p in q]
                print(f"      {code}: label at {x:5.0f},{y:5.0f} {'ok' if v else 'HIDDEN'}  "
                      f"box {min(xs):5.0f}..{max(xs):5.0f} x {min(ys):5.0f}..{max(ys):5.0f}")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "population_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"pp_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_population")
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
