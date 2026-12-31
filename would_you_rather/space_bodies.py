"""Cartoon planets, moons and land shapes for the space quizzes.

Planets are shaded spheres made from small painted maps (equirectangular textures): the Sun, Earth (land from Natural
Earth), Mars, the Moon, Pluto (with its bright "heart"), Ceres, Ganymede and Mercury. They turn slowly. Land shapes are
Natural Earth outlines at their true size (Lambert azimuthal equal-area), filled with the flag.

    sph = Sphere("earth"); img = sph.frame(rot)             # 480 x 480 RGBA, rot in turns
    land = land_shape("australia"); land.img, land.body_w    # sticker picture and the width of the land in it
"""

import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
COUNTRIES = os.path.join(HERE, "map_data", "ne_50m_admin_0_countries.geojson")
STATES = os.path.join(HERE, "map_data", "ne_10m_us_states_lakes.geojson")
FLAGS = os.path.join(HERE, "flags")
TW, TH = 1024, 512
R = 240                                   # sphere radius in the rendered picture
INK = (24, 18, 48)
RA = 6371.0


# ---------------------------------------------------------------- painted maps
def noise(seed, octaves=(8, 16, 32, 64), w=TW, h=TH, falloff=0.55):
    """Fractal value noise 0..1 that wraps round in longitude."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w))
    amp, tot = 1.0, 0.0
    for o in octaves:
        g = rng.random((max(2, o // 2), o))
        big = Image.fromarray((np.tile(g, (1, 3)) * 255).astype(np.uint8), "L").resize((3 * w, h), Image.BICUBIC)
        out += amp * np.asarray(big)[:, w:2 * w] / 255.0
        tot += amp
        amp *= falloff
    out /= tot
    return (out - out.min()) / (out.max() - out.min())


def lat_grid():
    lat = 90 - (np.arange(TH) + 0.5) / TH * 180
    lon = (np.arange(TW) + 0.5) / TW * 360 - 180
    return np.meshgrid(lon, lat)


def mix(a, b, k):
    k = np.clip(k, 0, 1)[..., None] if np.ndim(k) else k
    return np.asarray(a, float) * (1 - k) + np.asarray(b, float) * k


def craters(img, seed, n, rmin, rmax, dark=0.78, light=1.12, lat_lim=70):
    """Round craters (wider near the poles, as on a map), dark floors and a light rim on the sunny side."""
    rng = np.random.default_rng(seed)
    a = np.asarray(img).astype(float)
    lon, lat = lat_grid()
    for _ in range(n):
        lo, la = rng.uniform(-180, 180), rng.uniform(-lat_lim, lat_lim)
        r = rng.uniform(rmin, rmax) * (rng.random() ** 1.6 * 0.8 + 0.2) if rmax > rmin else rmin
        r0 = max(0, int((90 - (la + 1.4 * r)) / 180 * TH))            # only the rows near the crater
        r1 = min(TH, int((90 - (la - 1.4 * r)) / 180 * TH) + 1)
        lo_, la_ = lon[r0:r1], lat[r0:r1]
        dlon = (lo_ - lo + 180) % 360 - 180
        d = np.hypot(dlon * np.cos(np.radians(la_)), la_ - la) / r
        floor = np.clip(1.15 - d, 0, 1) ** 0.5 * (d < 1)
        rim = np.exp(-((d - 1.0) / 0.14) ** 2) * (0.6 + 0.4 * np.sign(-dlon - (la_ - la)))
        a[r0:r1] *= (1 - (1 - dark) * floor)[..., None]
        a[r0:r1] *= (1 + (light - 1) * rim)[..., None]
    return np.clip(a, 0, 255)


def tex_earth():
    lon, lat = lat_grid()
    m = Image.new("L", (TW, TH))
    d = ImageDraw.Draw(m)
    for f in json.load(open(COUNTRIES))["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            r = np.array(poly[0])
            pts = list(zip(((r[:, 0] + 180) / 360 * TW).tolist(), ((90 - r[:, 1]) / 180 * TH).tolist()))
            if len(pts) > 2:
                d.polygon(pts, fill=255)
    land = np.asarray(m.filter(ImageFilter.GaussianBlur(0.8))) / 255.0
    n1, n2, n3 = noise(11), noise(12, (16, 32, 64, 128)), noise(13, (6, 12, 24, 48, 96))
    ocean = mix((14, 64, 160), (30, 105, 200), n1 * 0.8)
    green = mix((48, 128, 58), (98, 160, 70), n2)
    desert = (205, 172, 110)
    alat = np.abs(lat)
    dry = np.clip((1 - np.abs(alat - 24) / 13) * 1.4 - 0.25 + (n1 - 0.5), 0, 1)
    ground = mix(green, desert, dry)
    ground = mix(ground, (130, 132, 96), np.clip((alat - 55) / 12, 0, 1))
    ice = np.clip((-lat - 61) / 4, 0, 1) + np.clip((lat - 74) / 6, 0, 1)
    ice += ((lat > 59) & (lon > -74) & (lon < -11)) * land               # Greenland
    ground = mix(ground, (240, 246, 252), np.clip(ice, 0, 1))
    img = mix(ocean, ground, land)
    img = mix(img, (236, 244, 252), np.clip((lat - 79) / 4, 0, 1))      # Arctic ice
    cloud = np.clip((n3 - 0.62) * 3.0, 0, 0.62)
    return mix(img, (255, 255, 255), cloud)


def tex_mars():
    lon, lat = lat_grid()
    n1, n2 = noise(21), noise(22, (6, 12, 24, 48, 96))
    img = mix((196, 98, 56), (226, 140, 86), n1)
    img = mix(img, (118, 58, 40), np.clip((n2 - 0.55) * 3, 0, 0.85))
    img = craters(img, 23, 40, 1.5, 6, dark=0.85, light=1.08)
    cap = np.clip((lat - 76) / 3, 0, 1) + np.clip((-lat - 79) / 3, 0, 1)
    return mix(img, (248, 244, 238), np.clip(cap, 0, 1))


def tex_moon():
    lon, lat = lat_grid()
    n1, n2 = noise(31), noise(32, (4, 8, 16, 32))
    img = mix((160, 160, 158), (196, 196, 192), n1)
    near = np.exp(-((lon / 70) ** 2 + ((lat - 12) / 40) ** 2))
    img = mix(img, (102, 102, 108), np.clip((n2 * 0.9 + near * 0.55 - 0.68) * 4, 0, 0.9))
    return craters(img, 33, 110, 1.2, 9)


def tex_mercury():
    n1 = noise(41)
    img = mix((140, 128, 118), (186, 174, 160), n1)
    return craters(img, 42, 170, 1.0, 8, dark=0.75, light=1.15)


def tex_ceres():
    lon, lat = lat_grid()
    n1 = noise(51)
    img = mix((92, 90, 94), (128, 126, 130), n1)
    img = craters(img, 52, 120, 1.2, 9, dark=0.8, light=1.12)
    for lo, la, r in ((0, 20, 2.2), (4, 22, 1.2)):                     # the bright spots in Occator crater
        dd = np.hypot(((lon - lo + 180) % 360 - 180) * np.cos(np.radians(lat)), lat - la)
        img = mix(img, (250, 250, 248), np.clip((r - dd) / r * 2, 0, 1))
    return img


def tex_ganymede():
    lon, lat = lat_grid()
    n1, n2, n3 = noise(61), noise(62, (4, 8, 16, 32)), noise(64, (32, 64, 128))
    img = mix((84, 70, 58), (116, 98, 80), n1)                          # old dark ground
    grooves = 0.5 + 0.5 * np.sin(np.radians(lat * 9 + lon * 3) * 6 + n3 * 6)
    icy = mix((186, 180, 168), (206, 202, 192), grooves)               # young grooved ice
    img = mix(img, icy, np.clip((n2 - 0.42) * 4, 0, 1))
    img = mix(img, (236, 236, 232), np.clip((lat - 62) / 10, 0, 0.8))  # frosty poles
    img = craters(img, 63, 60, 0.8, 4, dark=1.18, light=1.25)
    return img


def tex_pluto():
    lon, lat = lat_grid()
    n1, n2 = noise(71), noise(72, (8, 16, 32, 64))
    img = mix((196, 160, 128), (226, 196, 164), n1)
    band = np.exp(-(((lat + 5) / 13) ** 2)) * (np.cos(np.radians(lon + 75)) * 0.5 + 0.5) ** 0.7
    img = mix(img, (110, 58, 44), np.clip(band * 1.3 + (n2 - 0.5) * 0.6 - 0.25, 0, 0.92))
    # the heart (Tombaugh Regio), facing us at turn 0
    t = np.linspace(0, 2 * np.pi, 200)
    hx = 16 * np.sin(t) ** 3
    hy = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    m = Image.new("L", (TW, TH))
    pts = list(zip(((hx * 2.0 + 180) / 360 * TW).tolist(), ((90 - (hy * 1.7 + 14)) / 180 * TH).tolist()))
    ImageDraw.Draw(m).polygon(pts, fill=255)
    heart = np.asarray(m.filter(ImageFilter.GaussianBlur(3))) / 255.0
    img = mix(img, (246, 238, 226), heart * (0.85 + 0.15 * n1))
    return craters(img, 73, 30, 1, 4, dark=0.88, light=1.06)


def tex_sun():
    n1, n2 = noise(81, (16, 32, 64, 128, 256)), noise(82, (8, 16, 32))
    img = mix((255, 150, 20), (255, 214, 80), n1)
    return mix(img, (255, 240, 170), np.clip((n2 - 0.6) * 2.5, 0, 0.7))


TEXTURES = {"earth": tex_earth, "mars": tex_mars, "moon": tex_moon, "mercury": tex_mercury, "ceres": tex_ceres,
            "ganymede": tex_ganymede, "pluto": tex_pluto, "sun": tex_sun}


class Sphere:
    """A turning, lit globe. frame(rot) -> 2R x 2R RGBA."""

    def __init__(self, kind):
        self.kind = kind
        self.tex = TEXTURES[kind]().clip(0, 255).astype(np.uint8)
        n = 2 * R
        yy, xx = np.mgrid[0:n, 0:n]
        nx, ny = (xx + 0.5 - R) / R, (yy + 0.5 - R) / R
        d2 = nx * nx + ny * ny
        nz = np.sqrt(np.clip(1 - d2, 0, 1))
        lat = np.arcsin(np.clip(-ny, -1, 1))
        lon = np.arctan2(nx, np.maximum(nz, 1e-6))
        self.ty = np.clip(((0.5 - lat / np.pi) * TH).astype(int), 0, TH - 1)
        self.lonf = (lon / (2 * np.pi) + 0.5) * TW
        if kind == "sun":
            shade = 0.62 + 0.42 * nz ** 0.6
        else:
            L = np.array([-0.55, 0.42, 0.72])
            L /= np.linalg.norm(L)
            dot = nx * L[0] - ny * L[1] + nz * L[2]
            shade = 0.1 + 0.9 * np.clip(dot * 1.15 + 0.12, 0, 1) ** 0.9
            shade *= 0.88 + 0.12 * nz                                  # a little darker at the edge
        self.shade = shade[..., None]
        self.alpha = (np.clip((1 - np.sqrt(d2)) * R, 0, 1) * 255).astype(np.uint8)

    def frame(self, rot=0.0):
        tx = ((self.lonf + rot * TW) % TW).astype(int)
        rgb = self.tex[self.ty, tx].astype(float) * self.shade
        out = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), self.alpha])
        return Image.fromarray(out, "RGBA")


def glow(size, col, strength=1.0, spread=1.45):
    """A soft halo for the Sun (or an atmosphere): an image spread times bigger than a globe of the given size."""
    n = int(size * spread)
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.hypot(xx - n / 2, yy - n / 2) / (size / 2)
    a = np.clip(np.exp(-((r - 1) / (spread - 1) * 2.2) ** 2) * (r > 0.9), 0, 1) * 255 * strength
    a = np.where(r < 1, 255 * strength, a)
    im = np.dstack([np.full((n, n), c, np.uint8) for c in col] + [a.clip(0, 255).astype(np.uint8)])
    return Image.fromarray(im, "RGBA").filter(ImageFilter.GaussianBlur(size * 0.02))


# ---------------------------------------------------------------- land shapes
def laea(lon, lat, lon0, lat0):
    l, p, l0, p0 = map(np.radians, (lon, lat, lon0, lat0))
    k = np.sqrt(2 / (1 + np.sin(p0) * np.sin(p) + np.cos(p0) * np.cos(p) * np.cos(l - l0)))
    return np.stack([RA * k * np.cos(p) * np.sin(l - l0),
                     -RA * k * (np.cos(p0) * np.sin(p) - np.sin(p0) * np.cos(p) * np.cos(l - l0))], -1)


def polygons(key):
    """Outer rings (lon, lat) of a land: 'australia', 'usa' (the lower 48) or 'texas'."""
    if key == "australia":
        f = next(f for f in json.load(open(COUNTRIES))["features"] if f["properties"]["ADM0_A3"] == "AUS")
        gs = [f["geometry"]]
    else:
        feats = json.load(open(STATES))["features"]
        if key == "texas":
            gs = [f["geometry"] for f in feats if f["properties"]["name"] == "Texas"]
        else:
            gs = [f["geometry"] for f in feats if f["properties"]["name"] not in ("Alaska", "Hawaii")]
    rings = []
    for g in gs:
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        rings += [np.array(p[0], float) for p in polys]
    return rings


def texas_flag(w, h):
    im = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((w // 3, h // 2, w, h), fill=(191, 10, 48))
    d.rectangle((0, 0, w // 3, h), fill=(0, 40, 104))
    cx, cy, r = w / 6, h / 2, min(w / 3, h) * 0.32
    pts = [(cx + (r if k % 2 == 0 else r * 0.4) * math.sin(k * math.pi / 5),
            cy - (r if k % 2 == 0 else r * 0.4) * math.cos(k * math.pi / 5)) for k in range(10)]
    d.polygon(pts, fill=(255, 255, 255))
    return im


class Land:
    """A land shape as a sticker. img: the picture; body_w: how wide the land itself is in it (pixels)."""

    def __init__(self, key, flag, body_w=480, keep_frac=0.002):
        rings = polygons(key)
        areas = [abs(np.sum(r[:-1, 0] * r[1:, 1] - r[1:, 0] * r[:-1, 1])) for r in rings]
        keep = [r for r, a in zip(rings, areas) if a >= keep_frac * sum(areas)]
        allr = np.concatenate(keep)                             # centred on the whole land
        lon0, lat0 = (allr[:, 0].min() + allr[:, 0].max()) / 2, (allr[:, 1].min() + allr[:, 1].max()) / 2
        xy = [laea(r[:, 0], r[:, 1], lon0, lat0) for r in keep]
        allp = np.concatenate(xy)
        x0, y0 = allp.min(0)
        x1, y1 = allp.max(0)
        self.km_w = x1 - x0                                     # its width at true size
        s = body_w / self.km_w
        pad, ss = 40, 3
        wpx, hpx = int(body_w + 2 * pad), int((y1 - y0) * s + 2 * pad)
        m = Image.new("L", (wpx * ss, hpx * ss))
        d = ImageDraw.Draw(m)
        for r in xy:
            pts = list(zip((((r[:, 0] - x0) * s + pad) * ss).tolist(), (((r[:, 1] - y0) * s + pad) * ss).tolist()))
            d.polygon(pts, fill=255)
        m = m.resize((wpx, hpx), Image.LANCZOS)
        bw, bh = int(body_w), int((y1 - y0) * s)
        if flag == "TX":
            fl = texas_flag(bw, bh)
        else:
            src = Image.open(os.path.join(FLAGS, f"{flag}.png")).convert("RGB")
            k = max(bw / src.width, bh / src.height)
            src = src.resize((int(src.width * k) + 1, int(src.height * k) + 1), Image.LANCZOS)
            fl = src.crop(((src.width - bw) // 2, (src.height - bh) // 2, (src.width - bw) // 2 + bw,
                           (src.height - bh) // 2 + bh))
        body = Image.new("RGBA", (wpx, hpx))
        body.paste(fl, (pad, pad))
        body.putalpha(m)
        a = m.point(lambda v: 255 if v > 100 else 0)
        white = a.filter(ImageFilter.MaxFilter(11))
        ink = white.filter(ImageFilter.MaxFilter(5))
        out = Image.new("RGBA", (wpx, hpx))
        sh = Image.new("RGBA", (wpx, hpx), (0, 0, 20, 255))
        sh.putalpha(ink.point(lambda v: int(v * 0.4)))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)), (0, 0))
        for mm_, c in ((ink, INK), (white, (255, 255, 255))):
            layer = Image.new("RGBA", (wpx, hpx), c + (255,))
            layer.putalpha(mm_)
            out.alpha_composite(layer)
        out.alpha_composite(body)
        self.img, self.body_w = out, body_w
