#!/usr/bin/env python3
""""WHOSE MOUNTAIN IS THIS?" Short (1080x1920): 7 famous mountains. No intro, no ending.

Each round the globe flies to a mountain. It rises out of a ring of clouds at its real summit, with its name
and height and a "?" flag on top. The two countries it could be in are tinted in the buttons' colours and
tagged, and the clouds hide the border right next to it. On the drop the clouds part, the right country fills
with its flag, the other greys out, the "?" flag flips to the right one, the right button flies to the middle
and the other falls. The traps: Kilimanjaro is in Tanzania (not Kenya), Aconcagua in Argentina (not Chile), and
Mount Ararat, the symbol of Armenia, is in Turkey.
Frame one is round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3.

The borders (Natural Earth 1:50m) check every round: the script stops if a summit is not inside its answer
country, or if a map tag does not point at (or sit just off the coast of) its own country.
Flags: public domain. Engine from make_island_split_quiz.py.

    python3 make_mountain_quiz.py
    python3 make_mountain_quiz.py --stills 1,4.5,9
    python3 make_mountain_quiz.py --check
    python3 make_mountain_quiz.py --cover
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
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402
from shapely.geometry import Point, box, shape  # noqa: E402
from shapely.ops import nearest_points  # noqa: E402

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
SUMMIT_XY = (540, 1110)                                 # where the summit sits on screen (below the 3-2-1)
EARTH_KM = 6371.0
POLE = 92                                               # flagpole height (px)
TIERS = mc.TIERS
FLAG_DIR = os.path.join(HERE, "flags")
GREEN = rc.GREEN
OPT_COLS = mx.OPT_COLS
OFF_COL = (88, 88, 116)
CONF_COLS = [(255, 70, 150), (255, 214, 60), (70, 225, 255), (120, 255, 140), (255, 140, 40), (200, 120, 255),
             (255, 255, 255)]

# the mountain: name, spoken name, summit (lon, lat), height (m), drawing style; the answer and the wrong option
# (name, flag, Natural Earth code); how many km the screen's half-width covers; where the summit sits on screen;
# the map tags in screen px at the end of the fly: (tag centre, point it points at or None) for the answer and
# the wrong option; tier, fact, emoji, spoken answer, sticker
ROUNDS = [
    dict(name="MOUNT FUJI", spoken="Mount Fuji", at=(138.7274, 35.3606), m=3776, style="fuji",
         ans=("JAPAN", "JP", "JPN"), wrong=("CHINA", "CN", "CHN"), span=1500,
         tags=(((880, 860), (690, 790)), ((200, 700), None)),
         tier="EASY", fact="an active volcano, last erupted in 1707", femoji="🌋",
         said="Japan! Its tallest mountain!", sticker="😎"),
    dict(name="TABLE MOUNTAIN", spoken="Table Mountain", at=(18.4039, -33.9625), m=1085, style="table",
         ans=("SOUTH AFRICA", "ZA", "ZAF"), wrong=("NAMIBIA", "NA", "NAM"), span=1000, sxy=(420, 1150),
         tags=(((850, 930), None), ((330, 690), None)),
         tier="EASY", fact="its flat top is about 3 km wide", femoji="📏",
         said="South Africa! Right above Cape Town!", sticker="🔥"),
    dict(name="MOUNT VESUVIUS", spoken="Mount Vesuvius", at=(14.4263, 40.8214), m=1281, style="volcano",
         ans=("ITALY", "IT", "ITA"), wrong=("GREECE", "GR", "GRC"), span=800,
         tags=(((300, 780), None), ((925, 1305), None)),
         tier="MEDIUM", fact="it buried Pompeii in 79 AD", femoji="🏛️",
         said="Italy! Right next to Naples!", sticker="🤯"),
    dict(name="DENALI", spoken="Denali", at=(-151.0070, 63.0692), m=6190, style="denali",
         ans=("USA", "US", "USA"), wrong=("CANADA", "CA", "CAN"), span=900,
         tags=(((230, 800), None), ((900, 900), None)),
         tier="MEDIUM", fact="North America's tallest mountain", femoji="🏆",
         said="The U.S.A.! It's in Alaska!", sticker="😳"),
    dict(name="KILIMANJARO", spoken="Kilimanjaro", at=(37.3533, -3.0758), m=5895, style="kili",
         ans=("TANZANIA", "TZ", "TZA"), wrong=("KENYA", "KE", "KEN"), span=350,
         tags=(((180, 1010), None), ((870, 820), None)),
         tier="HARD", fact="Africa's tallest mountain", femoji="👑",
         said="Tanzania! Not Kenya!", sticker="😱"),
    dict(name="ACONCAGUA", spoken="Aconcagua", at=(-70.0109, -32.6532), m=6961, style="aconcagua",
         ans=("ARGENTINA", "AR", "ARG"), wrong=("CHILE", "CL", "CHL"), span=350,
         tags=(((870, 950), None), ((210, 760), (420, 700))),
         tier="INSANE", fact="the tallest mountain outside Asia", femoji="🌎",
         said="Argentina! Not Chile!", sticker="💀"),
    dict(name="MOUNT ARARAT", spoken="Mount Ararat", at=(44.2983, 39.7016), m=5137, style="ararat",
         ans=("TURKEY", "TR", "TUR"), wrong=("ARMENIA", "AM", "ARM"), span=250,
         tags=(((190, 960), None), ((890, 770), (750, 950))),
         tier="IMPOSSIBLE", fact="it's on Armenia's coat of arms", femoji="🛡️",
         said="Turkey! Not Armenia!", sticker="👑"),
]
N = len(ROUNDS)
HOOK_LINE = rc.HOOK_LINE


class MountainTTS(ow.OwnerTTS):
    fixes = ow.OwnerTTS.fixes + [
        (r"kˌɪlɪmɐndʒˈæɹoʊ", "kˌɪlɪmɐndʒˈɑːɹoʊ"),            # Kilimanjaro: kili-man-JAR-oh
    ]


def load_borders():
    d = json.load(open(G.DATA))
    return {f["properties"]["ADM0_A3"]: shape(f["geometry"]) for f in d["features"]}


def pieces(g):
    return list(g.geoms) if g.geom_type == "MultiPolygon" else [g] if g.geom_type == "Polygon" else \
        [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]


def crop_box(at, km):
    lon, lat = at
    dlat = km / 111.0
    dlon = min(170.0, km / (111.0 * max(0.2, math.cos(math.radians(lat)))))
    return box(lon - dlon, max(-89.9, lat - dlat), lon + dlon, min(89.9, lat + dlat))


def country_rings(geom, at, km):
    """The country's outline near the mountain, as rings of unit vectors."""
    g = geom.intersection(crop_box(at, km))
    return [G.unit(*np.array(p.exterior.coords).T) for p in pieces(g) if p.area > 1e-4]


def view_centre(s, R, sxy):
    east, up, _ = G.frame_axes(s)
    c = s + ((W / 2 - sxy[0]) / R) * east + ((sxy[1] - GC[1]) / R) * up
    return c / np.linalg.norm(c)


def unproject(c, R, x, y):
    east, up, view = G.frame_axes(c)
    ex, ey = (x - GC[0]) / R, (GC[1] - y) / R
    return ex * east + ey * up + math.sqrt(max(0.0, 1 - ex * ex - ey * ey)) * view


def lonlat(p):
    return math.degrees(math.atan2(p[1], p[0])), math.degrees(math.asin(max(-1.0, min(1.0, p[2]))))


def country_at(feats, lon, lat, near_km=900):
    """The country under the point, or ('sea', nearest country)."""
    pt = Point(lon, lat)
    zone = crop_box((lon, lat), near_km)
    best = (None, 1e9)
    for code, g in feats.items():
        if not g.intersects(zone):
            continue
        if g.contains(pt):
            return code, None
        dd = g.distance(pt)
        if dd < best[1]:
            best = (code, dd)
    return None, best[0]


# ---------------------------------------------------------------- the mountain
STYLES = {
    "fuji": dict(rock=(112, 110, 168), rock_d=(70, 66, 120), snow=0.6, green=0.16, ratio=2.0),
    "table": dict(rock=(150, 138, 112), rock_d=(102, 92, 76), snow=None, green=0.3, ratio=2.6),
    "volcano": dict(rock=(150, 104, 84), rock_d=(98, 66, 56), snow=None, green=0.22, ratio=1.9),
    "denali": dict(rock=(132, 124, 140), rock_d=(84, 78, 98), snow=0.32, green=None, ratio=1.55),
    "kili": dict(rock=(138, 112, 92), rock_d=(92, 74, 62), snow=0.83, green=0.2, ratio=1.6),
    "aconcagua": dict(rock=(150, 120, 100), rock_d=(100, 78, 66), snow=0.55, green=None, ratio=1.45),
    "ararat": dict(rock=(146, 118, 98), rock_d=(98, 78, 66), snow=0.56, green=None, ratio=1.7),
}
SNOW_L, SNOW_D = np.array((252, 253, 255)), np.array((196, 212, 240))
GREEN_L, GREEN_D = np.array((92, 170, 96)), np.array((56, 122, 70))


def profile(style, x):
    t = np.abs(x)
    if style == "fuji":
        top = np.where(t < 0.1, 1.0, (np.clip(1 - t, 0, None) / 0.9) ** 1.9)
        return np.where(t < 0.05, 0.975, top)
    if style == "volcano":
        top = (np.clip(1 - t, 0, None) / 0.84) ** 1.35
        return np.where(t < 0.16, 1.0 - 0.12 * np.clip(1 - t / 0.16, 0, None) ** 0.7, np.minimum(top, 1.0))
    if style == "table":
        return np.where(t < 0.5, 1.0 - 0.012 * np.sin(x * 40) ** 2,
                        np.where(t < 0.62, 1 - (t - 0.5) / 0.12 * 0.42, 0.58 * (np.clip(1 - t, 0, None) / 0.38) ** 1.2))
    if style == "kili":
        u = (x + 0.15) / 0.85
        dome = np.minimum(1.0, 1.1 * np.clip(1 - u * u, 0, None))
        maw = 0.66 - 2.4 * np.abs(x - 0.62) + 0.03 * np.sin(x * 70)
        return np.maximum(dome, np.clip(maw, 0, None))
    if style == "ararat":
        main = np.clip(1 - np.abs(x - 0.22) / 0.78, 0, None) ** 1.15
        little = 0.46 * np.clip(1 - np.abs(x + 0.62) / 0.38, 0, None) ** 1.1
        return np.maximum(main, little)
    pts = {"denali": [(-1, 0), (-0.78, 0.3), (-0.64, 0.26), (-0.44, 0.6), (-0.32, 0.53), (-0.14, 0.84), (0.02, 1.0),
                      (0.14, 0.86), (0.28, 0.93), (0.44, 0.62), (0.58, 0.68), (0.8, 0.3), (1, 0)],
           "aconcagua": [(-1, 0), (-0.72, 0.34), (-0.56, 0.3), (-0.36, 0.66), (-0.2, 0.6), (0.06, 1.0), (0.2, 0.84),
                         (0.34, 0.9), (0.5, 0.58), (0.66, 0.62), (0.84, 0.28), (1, 0)]}[style]
    px, py = zip(*pts)
    return np.interp(x, px, py)


def mountain_sprite(style, h, w):
    """A cartoon mountain: lit and shaded sides, snow cap, forest at the foot, thick outline.
    Returns the picture, the base centre and the peak (px in the picture)."""
    k, pad, olw = 2, 10, 5
    st = STYLES[style]
    Wk, Hk = int(w * k), int(h * k)
    xs = np.linspace(-1, 1, Wk)
    top = profile(style, xs)
    yy = 1 - np.arange(Hk)[:, None] / (Hk - 1)
    X = xs[None, :]
    inside = yy <= top[None, :]
    flat = np.nonzero(top >= top.max() - 1e-3)[0]
    ipk = int(flat[len(flat) // 2])
    pkx = float(xs[ipk])
    ridge = pkx + (top.max() - yy) * 0.38 + 0.03 * np.sin(yy * 30)
    lit = (X < ridge)[..., None]
    col = np.where(lit, np.array(st["rock"]), np.array(st["rock_d"])) * (0.8 + 0.2 * yy)[..., None]
    if st["green"]:
        gm = (yy < st["green"] + 0.025 * np.sin(X * 31))[..., None]
        col = np.where(gm, np.where(lit, GREEN_L, GREEN_D), col)
    if st["snow"] is not None:
        sl = st["snow"] + 0.035 * np.sin(X * 23 + 1) - 0.11 * np.maximum(0, np.sin(X * 13 + 0.5)) ** 4
        sm = (yy > sl)[..., None]
        col = np.where(sm, np.where(lit, SNOW_L, SNOW_D), col)
    rgba = np.zeros((Hk, Wk, 4), np.uint8)
    rgba[..., :3] = np.clip(col, 0, 255)
    rgba[..., 3] = inside * 255
    body = Image.fromarray(rgba, "RGBA")
    # a few gullies down the slopes
    gl = Image.new("RGBA", body.size)
    gd = ImageDraw.Draw(gl)
    rr = random.Random(style)
    for _ in range(6):
        x0 = rr.uniform(-0.75, 0.75)
        y0 = float(np.interp(x0, xs, top)) - 0.05
        x1 = x0 + (0.12 if x0 > pkx else -0.12) * rr.uniform(0.6, 1.3)
        y1 = max(0.04, y0 - rr.uniform(0.25, 0.5))
        gd.line([((x0 + 1) / 2 * Wk, (1 - y0) * Hk), ((x1 + 1) / 2 * Wk, (1 - y1) * Hk)], fill=(30, 20, 50, 70),
                width=3 * k)
    gl.putalpha(ImageChops.multiply(gl.getchannel("A"), body.getchannel("A")))
    body.alpha_composite(gl)
    out = Image.new("RGBA", (Wk + 2 * pad * k, Hk + 2 * pad * k))
    a = Image.new("L", out.size)
    a.paste(body.getchannel("A"), (pad * k, pad * k))
    ink = Image.new("RGBA", out.size, INK + (0,))
    ink.putalpha(a.filter(ImageFilter.MaxFilter(2 * olw * k + 1)))
    out.alpha_composite(ink)
    out.alpha_composite(body, (pad * k, pad * k))
    out = out.resize((out.width // k, out.height // k), Image.LANCZOS)
    base = (pad + w / 2, pad + h)
    peak = (pad + (pkx + 1) / 2 * w, pad + (1 - float(top.max())) * h)
    return out, base, peak


def cloud_band(w, seed):
    """A bank of cartoon clouds to stand the mountain in (and to hide the border next to it)."""
    rr = random.Random(seed)
    k = 2
    bw, bh = int(w + 170), 150
    puffs = []
    x = 34.0
    while x < bw - 34:
        r = rr.uniform(30, 46) * (1.15 if abs(x - bw / 2) < w * 0.3 else 1.0)
        puffs.append((x, bh / 2 + rr.uniform(-6, 10), r))
        x += r * 0.9
    for _ in range(5):
        puffs.append((rr.uniform(70, bw - 70), bh / 2 + rr.uniform(14, 26), rr.uniform(26, 36)))
    im = Image.new("RGBA", (bw * k, bh * k))
    d = ImageDraw.Draw(im)
    for x, y, r in puffs:
        d.ellipse(((x - r - 5) * k, (y - r - 5) * k, (x + r + 5) * k, (y + r + 5) * k), fill=INK + (255,))
    for x, y, r in puffs:
        d.ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=(206, 216, 238, 255))
    for x, y, r in puffs:
        d.ellipse(((x - r * 0.82 - 4) * k, (y - r * 0.85 - 6) * k, (x + r * 0.7 - 4) * k, (y + r * 0.6 - 6) * k),
                  fill=(255, 255, 255, 255))
    return im.resize((bw, bh), Image.LANCZOS)


def boxed_flag(fl, w, h):
    f = fl.copy().convert("RGBA")
    f.thumbnail((w, h), Image.LANCZOS)
    out = Image.new("RGBA", (f.width + 8, f.height + 8), INK + (255,))
    out.paste(f, (4, 4))
    return out


def question_flag():
    f = Image.new("RGBA", (100, 66), (255, 255, 255, 255))
    paste_center(f, rtext("?", 58, fill=INK, stroke=0), 50, 35)
    return boxed_flag(f, 100, 66)


def wave(fl, T, amp=5.0):
    """The flag waving in the wind: columns shifted up and down, a little darker in the troughs."""
    w, h = fl.size
    out = Image.new("RGBA", (w, h + int(2 * amp) + 4))
    step = 3
    for x0 in range(0, w, step):
        u = x0 / w
        ph = T * 9 - u * 6
        strip = fl.crop((x0, 0, min(w, x0 + step), h))
        dk = 0.86 + 0.14 * math.cos(ph)
        if dk < 0.99:
            strip = Image.merge("RGBA", [*(c.point(lambda v, dk=dk: int(v * dk)) for c in strip.split()[:3]),
                                         strip.getchannel("A")])
        out.paste(strip, (x0, int(amp + 2 + amp * u * math.sin(ph))))
    return out


def name_pill(name, m):
    hb_t = rtext(f"{m:,} m", 38, stroke=4)
    hb = rounded_card(hb_t.width + 28, hb_t.height + 10, (hb_t.height + 10) // 2, INK + (255,))
    paste_center(hb, hb_t, hb.width / 2, hb.height / 2)
    body = join(emoji("🏔️", 44), rtext(name, 46, fill=INK, stroke=0), hb, gap=12)
    card = rounded_card(body.width + 40, body.height + 18, (body.height + 18) // 2, GOLD + (250,),
                        outline=(255, 255, 255, 255), width=4)
    paste_center(card, body, card.width / 2, card.height / 2)
    return card


def question_card():
    a = rtext("WHOSE MOUNTAIN", 74, stroke=8)
    b = join(rtext("IS THIS?", 96, fill=GOLD, stroke=9), emoji("🏔️", 88), gap=12)
    card = rounded_card(max(a.width, b.width) + 80, a.height + b.height + 24, 50, (14, 6, 40, 228),
                        outline=CYAN + (255,), width=5)
    paste_center(card, a, card.width / 2, 10 + a.height / 2)
    paste_center(card, b, card.width / 2, 14 + a.height + b.height / 2)
    return mx.fit(card, 1000)


def sfx_rumble(dur=0.9):
    """The mountain pushing up: low rumbling noise that swells and dies."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    rr = np.random.default_rng(7)
    s = mv.lowpass(rr.standard_normal(n), 260)
    s /= np.abs(s).max() + 1e-9
    s += 0.5 * np.sin(2 * np.pi * np.cumsum(46 + 20 * t / dur) / SR)
    env = np.minimum(1, t / 0.12) * np.exp(-np.maximum(0, t - 0.3) * 5)
    return np.tanh(1.6 * s * env) * 0.8


def draw_leader(im, ax, ay, rect_, col):
    """A line from the tag to the spot it names, with a dot on the spot."""
    x0, y0, x1, y1 = rect_
    qx, qy = min(max(ax, x0), x1), min(max(ay, y0), y1)
    if math.hypot(ax - qx, ay - qy) < 30:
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
                d.polygon(p, fill=col + (int(150 * a),))
    for polys, col in polys_cols:
        lc = tuple(min(255, v + 60) for v in col)
        for p in polys:
            if len(p) > 2:
                d.line(p + [p[0]], fill=lc + (int(235 * a),), width=4)
    im.alpha_composite(lay)


class Round(mv.Scene):
    def __init__(self, idx, r, prev_view, prev_tier, ui, tts):
        super().__init__()
        self.idx, self.ui, self.tier = idx, ui, r["tier"]
        tier = r["tier"]
        feats = ui["feats"]
        self.r = r
        self.s = G.unit(*r["at"])
        acode, wcode = r["ans"][2], r["wrong"][2]
        assert feats[acode].contains(Point(*r["at"])), f"{r['name']} is not in {acode}"
        assert not feats[wcode].contains(Point(*r["at"])), f"{r['name']} is in {wcode}"
        self.ans = random.Random(idx * 5).randint(0, 1)     # which button is right
        self.opts = [r["ans"], r["wrong"]] if self.ans == 0 else [r["wrong"], r["ans"]]
        self.first, self.last = idx == 1, idx == N
        self.danger = tier in ("INSANE", "IMPOSSIBLE")
        self.cta = idx in CTA_AFTER
        self.fly = FLY_BEATS * B
        line = f"{r['spoken']}! Which country?"
        if self.first:
            line = f"{HOOK_LINE} Whose mountain is this? {r['spoken']}!"
        v_q = tts.say(line, speed=1.2 if self.first else 1.15) if tts else None
        q_len = len(v_q) / SR if v_q is not None else (4.6 if self.first else 1.4)
        c0 = max(FLY_BEATS + 3, math.ceil((0.12 + q_len) / B) + 1)
        self.count_beats = [c0, c0 + 1, c0 + 2]
        self.reveal = (c0 + 3) * B
        self.dur = self.reveal + (TAIL_BEATS + (CTA_BEATS if self.cta else 0) + (1 if self.last else 0)) * B
        self.cta_at = 2.2 * B
        # the view: the summit at sxy, the screen's half-width covering `span` km
        self.sxy = r.get("sxy", SUMMIT_XY)
        R_ = W / 2 * EARTH_KM / r["span"]
        self.view = (view_centre(self.s, R_, self.sxy), R_)
        self.cam = mm.Camera(prev_view, self.view, self.fly, self.reveal) if prev_view is not None else None
        self.end_view = (self.view[0], self.view[1] * 1.12)
        crop = max(3 * r["span"], 2000)
        self.rings = {o[2]: country_rings(feats[o[2]], r["at"], crop) for o in (r["ans"], r["wrong"])}
        # the map tags: each points at a spot of its own country (checked here)
        flag = ui["flag"]
        c, R = self.view
        self.tags = {}
        for o, (txy, axy) in zip((r["ans"], r["wrong"]), r["tags"]):
            j = self.opts.index(o)
            spot = axy or txy
            p = unproject(c, R, *spot)
            got, near = country_at(feats, *lonlat(p))
            ok = got == o[2] if axy else (got == o[2] or (got is None and near == o[2]))
            assert ok, f"{r['name']}: the {o[0]} tag points at {got or 'sea near ' + str(near)} {lonlat(p)}"
            self.tags[o[2]] = dict(p=p, off=(txy[0] - spot[0], txy[1] - spot[1]), leader=axy is not None,
                                   tag=bq.name_tag(o[0], flag(o[1]), OPT_COLS[j], 40), col=OPT_COLS[j])
        self.ans_tag = bq.name_tag(r["ans"][0], flag(r["ans"][1]), GREEN, 46)
        # pictures
        self.ans_flag = flag(r["ans"][1])
        st = STYLES[r["style"]]
        mh = int(140 + 0.026 * r["m"])
        mw = int(min(470, st["ratio"] * mh))
        self.mtn, self.mbase, self.mpeak = mountain_sprite(r["style"], mh, mw)
        self.clouds = cloud_band(mw, idx)
        self.qflag = question_flag()
        self.aflag = boxed_flag(self.ans_flag, 124, 82)
        self.pill = name_pill(r["name"], r["m"])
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
        # timing: round 1 has everything on frame one
        self.show_at = -2.0 if self.first else self.fly - 0.2     # tints and clouds
        self.rise_at = self.show_at + 0.08                         # the mountain pushes up (0.45 s)
        self.pole_at = self.rise_at + 0.42                         # the "?" flag
        self.tag_at = -2.0 if self.first else self.fly + 0.15
        self.btn_at = [self.fly * 0.45, self.fly * 0.45 + 0.1]
        self.t_tags = 0.35
        self.t_fact = 1.25
        # sounds
        if not self.first:
            self.sounds += [(0.0, mv.sfx_whoosh(0.5), 0.8), (self.rise_at, sfx_rumble(), 0.9),
                            (self.pole_at + 0.05, mq.sfx_pling(), 0.4), (self.tag_at + 0.05, mv.sfx_pop(), 0.8)]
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
        self.sounds += [(rv0, mq.sfx_boom(), 0.9), (rv0, mv.sfx_ding(), 1.0), (rv0 + 0.02, mq.sfx_glitch(), 0.5),
                        (rv0 + 0.05, mv.sfx_whoosh(0.4), 0.6), (rv0 + 0.1, mq.sfx_pling(), 0.6),
                        (rv0 + self.t_tags, mv.sfx_pop(), 0.8)]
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

    def draw_mountain(self, im, x, y, T, rv):
        """The mountain standing in its clouds at (x, y), the flag on top; returns the flag's top."""
        ks = clamp((self.t - self.rise_at) / 0.45)
        kc = ease_out_back(clamp((self.t - self.show_at) / 0.3), 1.8)
        bx, by = self.mbase
        px, py = self.mpeak
        top_y = None
        if ks > 0:
            e = ease_out_back(ks, 1.4)
            vis = int(round(by * min(1.0, e))) + 2
            lift = by * (e - 1) if e > 1 else 0.0
            if vis > 4:
                part = self.mtn.crop((0, max(0, int(by) + 2 - vis), self.mtn.width, int(by) + 2))
                im.alpha_composite(part, (int(x - bx), int(y - part.height + 2 - lift)))
            pk_x, pk_y = x - bx + px, y - (by - py) * min(1.0, e) - lift
            if self.r["style"] == "volcano":                 # Vesuvius smokes a little
                d = ImageDraw.Draw(im)
                for i in range(4):
                    ph = (T * 0.5 + i / 4) % 1
                    rr_ = 8 + 20 * ph
                    sx, sy = pk_x - 14 - 46 * ph + 5 * math.sin(T * 3 + i), pk_y - 8 - 120 * ph
                    al = int(170 * (1 - ph) ** 1.3 * min(1.0, ph * 6) * ks)
                    d.ellipse((sx - rr_ - 3, sy - rr_ - 3, sx + rr_ + 3, sy + rr_ + 3), fill=(70, 62, 80, al))
                    d.ellipse((sx - rr_, sy - rr_, sx + rr_, sy + rr_), fill=(214, 210, 222, al))
            kp = clamp((self.t - self.pole_at) / 0.25)
            if kp > 0 and ks >= 1:
                ph_ = POLE * ease_out_cubic(kp)
                d = ImageDraw.Draw(im)
                d.line([(pk_x, pk_y + 4), (pk_x, pk_y - ph_)], fill=INK + (255,), width=10)
                d.line([(pk_x, pk_y + 2), (pk_x, pk_y - ph_)], fill=(250, 250, 255, 255), width=4)
                d.ellipse((pk_x - 9, pk_y - ph_ - 9, pk_x + 9, pk_y - ph_ + 9), fill=GOLD + (255,), outline=INK + (255,),
                          width=3)
                if rv > 0.1:
                    fl = self.aflag
                    s = ease_out_back(clamp((rv - 0.1) / 0.18), 2.2)
                else:
                    fl = self.qflag
                    s = ease_out_back(kp, 1.8) * (abs(math.cos(math.pi * rv / 0.2)) if rv > 0 else 1.0)
                wf = wave(fl, T)
                if s > 0.02:
                    sw = max(2, int(wf.width * s))
                    wf = wf.resize((sw, wf.height), Image.BILINEAR)
                    im.alpha_composite(wf, (int(pk_x + 3), int(pk_y - ph_ + 2)))
                top_y = pk_y - ph_
        if kc > 0.01:                                        # the clouds, parting on the drop
            cl = self.clouds
            if rv <= 0:
                paste_center(im, scaled(cl, kc), x, y + 6)
            else:
                k2 = ease_out_cubic(clamp(rv / 0.7))
                a = 1 - clamp((rv - 0.15) / 0.5)
                if a > 0.01:
                    hw = cl.width // 2
                    paste_center(im, cl.crop((0, 0, hw, cl.height)), x - hw / 2 - 260 * k2, y + 6, a)
                    paste_center(im, cl.crop((hw, 0, cl.width, cl.height)), x + hw / 2 + 260 * k2, y + 6, a)
        return top_y

    def render(self, t, header=True, card=True):
        T = self.t0 + t
        self.t = t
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
        ks = clamp((t - self.show_at) / 0.3)
        if ks > 0:
            im.alpha_composite(Image.new("RGBA", (W, H), (6, 4, 30, int(110 * ks))))
        if self.danger and 0 < t < self.reveal:
            im.alpha_composite(ui["vig"][int(10 * (0.35 + 0.65 * beat_pulse(T)))])
        if rv > 0:
            im.alpha_composite(cq.speed_lines(1 - clamp(rv / 0.45), self.idx, GC))
        acode, wcode = self.r["ans"][2], self.r["wrong"][2]
        polys = {k: ow.ring_polys(rs, c, R) for k, rs in self.rings.items()}
        fa = ease_out_cubic(clamp((rv - 0.05) / 0.25)) if rv > 0 else 0.0
        if ks > 0:
            tint(im, [(polys[k], self.tags[k]["col"]) for k in (acode, wcode)], ks * (1 - fa))
            if fa > 0:
                lay = Image.new("RGBA", (W, H))
                ld = ImageDraw.Draw(lay)
                for p in polys[wcode]:
                    if len(p) > 2:
                        ld.polygon(p, fill=OFF_COL + (int(200 * fa),))
                        ld.line(p + [p[0]], fill=(150, 150, 170, int(220 * fa)), width=3)
                im.alpha_composite(lay)
                ow.flag_fill(im, polys[acode], self.ans_flag, 0.9 * fa, glow_col=GOLD, ew=5)
        x, y, svis = cap.project(self.s, c, R, GC)
        flag_top = self.draw_mountain(im, x, y, T, rv) if svis else None
        if 0 <= rv < 0.7 and svis:                           # the burst where the summit is
            for m in range(3):
                kr = clamp((rv - m * 0.08) / 0.5)
                if kr > 0:
                    cap.ring(im, x, y, 40 + 300 * ease_out_cubic(kr), (255, 255, 255) if m == 0 else GOLD,
                             255 * (1 - kr), 10 - 2 * m, 0.55)
        if flag_top is not None and 0 <= rv < 0.6:
            for m in range(2):
                kr = clamp((rv - 0.1 - m * 0.08) / 0.45)
                if kr > 0:
                    cap.ring(im, x - self.mbase[0] + self.mpeak[0] + 60, flag_top + 40, 20 + 120 * ease_out_cubic(kr),
                             GOLD, 255 * (1 - kr), 8 - 2 * m, 1.0)
        # the name and height under the clouds, and the map tags
        kt = clamp((t - self.tag_at) / 0.25)
        pulse = 1 + 0.03 * beat_pulse(T)
        late = []
        if svis and kt > 0:
            s = ease_out_back(kt, 2.2) * pulse
            if s > 0.01:
                paste_center(im, scaled(self.pill, s), x, y + 100)
        for code, tg in self.tags.items():
            ax, ay, av = cap.project(tg["p"], c, R, GC)
            if not av:
                continue
            pic = tg["tag"]
            right = code == acode
            if rv > self.t_tags and right:
                pic = self.ans_tag
            qx = ax + tg["off"][0]
            qy = ay + tg["off"][1]
            qx = min(max(qx, pic.width / 2 + 16), W - pic.width / 2 - 16)
            if rv > 0 and not right:
                a = 1 - clamp(rv / 0.3)
                s = (1 - 0.3 * clamp(rv / 0.3)) * pulse
            elif rv > self.t_tags and right:
                a, s = 1.0, ease_out_back(clamp((rv - self.t_tags) / 0.25), 2.2) * pulse
            elif rv > 0 and right:
                a, s = 1 - clamp(rv / 0.12), pulse
            else:
                a, s = 1.0, ease_out_back(kt, 2.2) * pulse
            if a <= 0.01 or s <= 0.01:
                continue
            sp = scaled(pic, s)
            if tg["leader"]:
                draw_leader(im, ax, ay, rc.rect(qx, qy, sp, -6), tg["col"] if not (right and rv > self.t_tags)
                            else GREEN)
            if right and rv > self.t_tags:
                late.append((sp, qx, qy))
            else:
                paste_center(im, sp, qx, qy, a)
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
            for b in self.count_beats:
                tb = t - b * B
                if 0 <= tb < 0.15:
                    im = shake(im, 14 * (1 - tb / 0.15), t)
                    im = rgb_split(im, 10 * (1 - tb / 0.15))
            tb = t - self.count_beats[-1] * B
            if self.danger and 0 <= tb < 0.2:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 30, 60, int(90 * (1 - tb / 0.2)))))
            tr = t - self.rise_at
            if not self.first and 0 <= tr < 0.4:             # the ground shakes as the mountain pushes up
                im = shake(im, 9 * (1 - tr / 0.4), t)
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
    tts = MountainTTS(voice, "en-us") if voice != "none" else None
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


def check(scenes, ui):
    """How close each summit is to the wrong country, on screen, and where the tags point."""
    feats = ui["feats"]
    for sc in scenes:
        r = sc.r
        c, R = sc.view
        wg = feats[r["wrong"][2]]
        pt = Point(*r["at"])
        q = nearest_points(wg, pt)[0]
        km = G.unit(q.x, q.y) @ sc.s
        km = math.acos(min(1.0, km)) * EARTH_KM
        X, Y, _ = cap.project(G.unit(q.x, q.y), c, R, GC)
        x0, y0, _ = cap.project(sc.s, c, R, GC)
        print(f"{sc.idx} {r['name']:15s} {r['wrong'][0]:8s} {km:5.0f} km away -> {X - x0:+5.0f},{Y - y0:+5.0f} px "
              f"(mountain {sc.mtn.width}x{sc.mtn.height}, clouds {sc.clouds.width}x{sc.clouds.height})")
        for code, tg in sc.tags.items():
            print(f"     tag {code} -> {lonlat(tg['p'])[0]:.2f},{lonlat(tg['p'])[1]:.2f}")


def make_cover(scenes, ui, path):
    r = scenes[4]                                            # Kilimanjaro: Tanzania or Kenya?
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(rtext("WHOSE MOUNTAIN", 118, stroke=12), 1010).rotate(-3, Image.BICUBIC, expand=True),
                 W / 2, 250)
    paste_center(im, mx.fit(join(rtext("IS THIS?", 124, fill=GOLD, stroke=12), emoji("🏔️", 110), gap=12),
                            1020).rotate(-3, Image.BICUBIC, expand=True), W / 2, 400)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_mountain_quiz.mp4"))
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
        r = ROUNDS[sc.idx - 1]
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  R {sc.view[1]:7.0f}  "
              f"{r['name']}: {r['ans'][0]} not {r['wrong'][0]}  (button {sc.ans + 1})")
    if a.check:
        check(scenes, ui)
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "mountain_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"mt_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_mountain")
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
