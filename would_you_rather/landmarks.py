"""Cartoon drawings of famous landmarks at their true proportions, for the "Which Is TALLER?" quiz.

Each landmark is drawn from simple shapes measured in units of its own height (y = 0 at the ground, 1 at the very
top; x = 0 in the middle), so the drawings keep their real width-to-height shape. A drawing is cropped to what was
drawn, so its picture height is the landmark's height.

    lm = Landmark("eiffel"); lm.body             # RGBA picture, 900 px tall
    lm.sticker(420)                              # 420 px tall, with a white and dark outline and a shadow
"""

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

MASTER = 900              # height of the stored picture
SS = 3                    # drawn this many times bigger, then shrunk (smooth edges)
INK = (24, 18, 48)


def shade(col, k):
    return tuple(int(max(0, min(255, c * k))) for c in col[:3])


class Pen:
    """Draws in landmark units: x across (0 = middle), y up (0 = ground, 1 = top)."""

    def __init__(self, half_w):
        self.S = MASTER * SS
        self.pad = int(0.06 * self.S)
        self.w = int(2 * half_w * self.S) + 2 * self.pad
        self.h = self.S + 2 * self.pad
        self.img = Image.new("RGBA", (self.w, self.h))
        self.d = ImageDraw.Draw(self.img)

    def P(self, x, y):
        return (self.w / 2 + x * self.S, self.pad + (1 - y) * self.S)

    def poly(self, pts, col):
        self.d.polygon([self.P(x, y) for x, y in pts], fill=col if len(col) == 4 else col + (255,))

    def sym(self, right, col):
        """A shape that is the same on both sides, from its right-hand outline (bottom to top)."""
        self.poly(list(right) + [(-x, y) for x, y in reversed(right)], col)

    def rect(self, x0, y0, x1, y1, col):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], col)

    def ellipse(self, cx, cy, rx, ry, col, outline=None, width=0):
        x0, y0 = self.P(cx - rx, cy + ry)
        x1, y1 = self.P(cx + rx, cy - ry)
        self.d.ellipse((x0, y0, x1, y1), fill=None if col is None else (col if len(col) == 4 else col + (255,)),
                       outline=None if outline is None else outline + (255,), width=int(width * self.S))

    def line(self, pts, col, w):
        self.d.line([self.P(x, y) for x, y in pts], fill=col if len(col) == 4 else col + (255,),
                    width=max(1, int(w * self.S)), joint="curve")

    def arch(self, cx, y0, half, top, col, n=24):
        """An arch opening: straight sides from y0, round top reaching 'top'."""
        r = half
        spring = top - r
        pts = [(cx - half, y0), (cx - half, spring)]
        pts += [(cx - r * math.cos(math.pi * k / n), spring + r * math.sin(math.pi * k / n)) for k in range(n + 1)]
        pts += [(cx + half, y0)]
        self.poly(pts, col)

    def pattern(self, draw_fn):
        """Draw on a fresh layer and keep it only where something is already drawn."""
        lay = Image.new("RGBA", self.img.size)
        keep_d, keep_img = self.d, self.img
        self.img, self.d = lay, ImageDraw.Draw(lay)
        draw_fn(self)
        self.img, self.d = keep_img, keep_d
        a = np.minimum(np.asarray(lay.getchannel("A")), np.asarray(self.img.getchannel("A")))
        lay.putalpha(Image.fromarray(a))
        self.img.alpha_composite(lay)
        self.d = ImageDraw.Draw(self.img)

    def light(self, left=1.1, right=0.78, power=1.0):
        """Light from the left: brighter on the left, darker on the right of what is drawn."""
        a = np.asarray(self.img).astype(float)
        xs = np.where(a[..., 3].max(0) > 0)[0]
        if len(xs) == 0:
            return
        u = np.clip((np.arange(self.w) - xs[0]) / max(1, xs[-1] - xs[0]), 0, 1) ** power
        k = left + (right - left) * u
        a[..., :3] *= k[None, :, None]
        self.img = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")
        self.d = ImageDraw.Draw(self.img)

    def done(self):
        img = self.img.resize((self.w // SS, self.h // SS), Image.LANCZOS)
        return img.crop(img.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())


# ---------------------------------------------------------------- the landmarks
def eiffel():
    H = 330.0
    hw = lambda h: 57.5 * math.exp(-h / 87.6) + 5.0             # the curve of the legs (half width, m)
    p = Pen(0.2)
    body, dark, deck = (146, 100, 66), (88, 58, 38), (170, 122, 82)
    right = [(hw(h) / H, h / H) for h in np.linspace(0, 276, 40)]
    right += [(8.5 / H, 276 / H), (6.5 / H, 284 / H), (4.2 / H, 296 / H), (2.4 / H, 300 / H),
              (1.3 / H, 302 / H), (1.0 / H, 318 / H), (0.6 / H, 330 / H)]
    p.sym(right, body)

    def lattice(q):
        for k in np.arange(-0.6, 0.6, 9 / H):
            q.line([(k, 0), (k + 0.6, 0.6 * 1.2)], dark, 1.3 / H)
            q.line([(k, 0), (k - 0.6, 0.6 * 1.2)], dark, 1.3 / H)
        for h in (20, 38, 80, 100, 150, 190, 230, 260):
            q.line([(-0.3, h / H), (0.3, h / H)], dark, 1.6 / H)
        q.line([(0, 118 / H), (0, 276 / H)], dark, 1.4 / H)
    p.pattern(lattice)
    # the decks
    p.sym([(37 / H, 52 / H), (37 / H, 62 / H)], deck)
    p.pattern(lambda q: [q.arch(x / H, 53 / H, 1.8 / H, 60 / H, dark) for x in np.arange(-33, 34, 5.5)])
    p.sym([(22.5 / H, 112 / H), (22.5 / H, 120 / H)], deck)
    p.sym([(9.6 / H, 273 / H), (9.6 / H, 280 / H)], deck)
    p.rect(-1.2 / H, 318 / H, 1.2 / H, 330 / H, (236, 236, 240))
    p.rect(-1.4 / H, 323 / H, 1.4 / H, 326 / H, (220, 50, 50))
    p.light(1.12, 0.8)
    # see-through gaps between the legs
    clear = (0, 0, 0, 0)
    pts = [(38 * math.cos(t) / H, 40 * math.sin(t) / H) for t in np.linspace(0, math.pi, 30)]
    p.poly(pts + [(-38 / H, -0.01), (38 / H, -0.01)], clear)
    p.poly([(-19 / H, 63 / H), (19 / H, 63 / H), (9 / H, 111 / H), (-9 / H, 111 / H)], clear)
    return p.done()


def burj():
    p = Pen(0.075)
    glass, line = (172, 196, 222), (120, 146, 178)
    levels = [0, .06, .12, .19, .26, .33, .40, .47, .54, .60, .66, .71, .75]
    widths = [.08, .068, .058, .05, .043, .037, .031, .026, .021, .016, .012, .009, .007]
    for side in (1, -1):
        off = 0 if side == 1 else 0.035                          # the setbacks spiral, so the sides differ
        pts = [(0, 0)]
        for k, (y, w) in enumerate(zip(levels, widths)):
            y0 = 0 if k == 0 else y + off
            y1 = levels[k + 1] + off if k + 1 < len(levels) else 0.80
            pts += [(side * w, y0), (side * w, min(y1, 0.80))]
        pts += [(side * 0.006, 0.80), (side * 0.0016, 1.0), (0, 1.0)]
        p.poly(pts, glass)

    def fins(q):
        for x in np.linspace(-0.07, 0.07, 15):
            q.line([(x, 0), (x * 0.1, 1.0)], (226, 236, 248), 0.0016)
        for y in np.arange(0.02, 0.8, 0.012):
            q.line([(-0.08, y), (0.08, y)], line + (90,), 0.0009)
        for y in levels[1:]:
            for off in (0, 0.035):
                q.line([(-0.09, y + off), (0.09, y + off)], (96, 120, 152), 0.0022)
    p.pattern(fins)
    p.rect(-0.012, 0, 0.012, 0.86, (206, 222, 240, 120))
    p.light(1.12, 0.78)
    return p.done()


def empire_state():
    H = 443.0
    p = Pen(0.15)
    stone, rib, gold = (198, 198, 206), (140, 142, 158), (236, 196, 110)
    p.sym([(64 / H, 0), (64 / H, 25 / H), (51 / H, 25 / H), (51 / H, 80 / H), (33 / H, 80 / H), (31 / H, 290 / H),
           (26 / H, 292 / H), (26 / H, 320 / H), (18 / H, 322 / H), (16 / H, 335 / H), (11 / H, 337 / H),
           (10 / H, 350 / H), (7 / H, 352 / H), (5.5 / H, 381 / H), (2.2 / H, 383 / H), (1.4 / H, 420 / H),
           (0.6 / H, 443 / H)], stone)

    def ribs(q):
        for x in np.arange(-62, 63, 4.6):
            q.line([(x / H, 0), (x / H, 337 / H)], rib, 1.6 / H)
        for y in (25, 80, 290, 320):
            q.line([(-0.2, y / H), (0.2, y / H)], (110, 112, 128), 2.2 / H)
    p.pattern(ribs)
    p.sym([(16 / H, 322 / H), (16 / H, 335 / H), (10 / H, 337 / H), (10 / H, 350 / H), (6 / H, 352 / H),
           (5.5 / H, 381 / H)], gold)
    p.light(1.1, 0.8)
    return p.done()


def liberty():
    p = Pen(0.27)
    granite, ped, green, fold, flame = (168, 162, 158), (204, 194, 176), (108, 178, 156), (74, 136, 118), \
        (255, 196, 54)
    p.sym([(0.26, 0), (0.26, 0.06), (0.21, 0.06), (0.21, 0.11)], granite)
    p.sym([(0.125, 0.11), (0.125, 0.18), (0.10, 0.18), (0.095, 0.40), (0.106, 0.40), (0.106, 0.44),
           (0.09, 0.44), (0.09, 0.49), (0.097, 0.49), (0.097, 0.505)], ped)
    p.pattern(lambda q: ([q.arch(x, 0.405, 0.012, 0.432, (120, 112, 104)) for x in (-0.06, -0.02, 0.02, 0.06)]
                         + [q.rect(-0.05, y, 0.05, y + 0.006, (176, 166, 150)) for y in (0.22, 0.30)]))
    # the statue
    p.poly([(-0.05, 0.505), (0.058, 0.505), (0.062, 0.58), (0.052, 0.68), (0.042, 0.77), (0.036, 0.80),
            (-0.036, 0.80), (-0.045, 0.72), (-0.052, 0.62)], green)
    p.poly([(-0.034, 0.79), (-0.014, 0.80), (-0.026, 0.935), (-0.046, 0.932)], green)        # raised arm
    p.poly([(0.03, 0.66), (0.075, 0.675), (0.068, 0.765), (0.024, 0.75)], shade(green, 0.92))  # tablet
    p.ellipse(0.0, 0.84, 0.021, 0.027, green)
    for k in range(7):                                                                    # the crown
        a = math.radians(25 + k * 21.7)
        bx, by = 0.0 + 0.018 * math.cos(a), 0.852 + 0.012 * math.sin(a)
        tx, ty = 0.0 + 0.055 * math.cos(a), 0.852 + 0.042 * math.sin(a)
        nx, ny = -math.sin(a) * 0.006, math.cos(a) * 0.006
        p.poly([(bx - nx, by - ny), (tx, ty), (bx + nx, by + ny)], green)
    p.rect(-0.043, 0.93, -0.031, 0.952, (210, 170, 70))
    p.poly([(-0.056, 0.95), (-0.018, 0.95), (-0.026, 0.966), (-0.048, 0.966)], (220, 176, 70))
    p.poly([(-0.05, 0.966), (-0.024, 0.966), (-0.03, 0.985), (-0.037, 1.0), (-0.044, 0.985)], flame)
    p.pattern(lambda q: [q.line([(x, 0.51), (x * 0.7, 0.78)], fold, 0.004) for x in (-0.03, -0.01, 0.015, 0.035)])
    p.light(1.1, 0.8)
    return p.done()


def big_ben():
    p = Pen(0.075)
    stone, line, slate, gold = (216, 184, 124), (168, 136, 84), (64, 66, 88), (230, 190, 90)
    p.sym([(0.065, 0), (0.065, 0.58), (0.072, 0.58), (0.072, 0.70), (0.075, 0.70), (0.075, 0.71),
           (0.066, 0.71), (0.066, 0.775), (0.07, 0.775), (0.07, 0.80)], stone)
    p.sym([(0.062, 0.80), (0.012, 0.968), (0.012, 0.968)], slate)

    def details(q):
        for x in (-0.042, -0.014, 0.014, 0.042):
            q.line([(x, 0.02), (x, 0.57)], line, 0.004)
        for y in np.arange(0.06, 0.56, 0.06):
            for x in (-0.028, 0.0, 0.028):
                q.rect(x - 0.006, y, x + 0.006, y + 0.03, (120, 98, 70))
        for x in (-0.04, 0.0, 0.04):
            q.arch(x, 0.715, 0.011, 0.765, (60, 46, 40))
        for y in (0.83, 0.88, 0.92):
            q.line([(-0.07, y), (0.07, y)], gold, 0.003)
    p.pattern(details)
    for s in (-1, 1):                                                      # corner pinnacles
        p.poly([(s * 0.07, 0.80), (s * 0.05, 0.80), (s * 0.06, 0.86)], stone)
    p.rect(-0.004, 0.968, 0.004, 1.0, gold)
    p.ellipse(0.0, 0.64, 0.046, 0.046, gold)                               # the clock
    p.ellipse(0.0, 0.64, 0.039, 0.039, (246, 242, 226))
    for k in range(12):
        a = k * math.pi / 6
        p.line([(0.032 * math.sin(a), 0.64 + 0.032 * math.cos(a)), (0.037 * math.sin(a), 0.64 + 0.037 * math.cos(a))],
               INK, 0.003)
    p.line([(0, 0.64), (-0.02, 0.652)], INK, 0.004)
    p.line([(0, 0.64), (0.024, 0.656)], INK, 0.003)
    p.light(1.1, 0.8)
    return p.done()


def pyramid():
    p = Pen(0.84)
    lit, dark = (234, 198, 138), (192, 152, 100)
    p.poly([(-0.83, 0), (-0.035, 1.0), (0.0, 1.0), (0.0, 0)], lit)
    p.poly([(0.0, 0), (0.0, 1.0), (0.035, 1.0), (0.83, 0)], dark)

    def courses(q):
        for y in np.arange(0.03, 1.0, 0.035):
            q.line([(-0.9, y), (0.9, y)], (170, 132, 86, 150), 0.003)
        rr = np.random.default_rng(3)
        for _ in range(260):
            x, y = rr.uniform(-0.8, 0.8), rr.uniform(0, 0.95)
            q.rect(x, y, x + rr.uniform(0.01, 0.03), y + 0.012, (180, 142, 94, 110))
    p.pattern(courses)
    return p.done()


def colosseum():
    p = Pen(0.82)
    stone, light_, hole = (222, 194, 150), (238, 214, 174), (98, 74, 62)
    # the outer wall (its right end is broken), with the lower inner wall showing where it is gone
    p.poly([(0.3, 0), (0.82, 0), (0.82, 0.5), (0.3, 0.62)], shade(stone, 0.78))
    p.poly([(-0.8, 0), (0.62, 0), (0.62, 0.36), (0.55, 0.44), (0.5, 0.47), (0.47, 0.6), (0.42, 0.66),
            (0.4, 0.79), (0.36, 0.84), (0.33, 0.97), (0.3, 1.0), (-0.8, 1.0)], stone)
    us = np.linspace(-1.25, 1.25, 17)
    xs = 0.8 * np.sin(us) / math.sin(1.25)                                 # bays get narrower round the curve

    def bays(q):
        for (y0, y1) in ((0.0, 0.23), (0.25, 0.46), (0.48, 0.69)):
            for a, b in zip(xs[:-1], xs[1:]):
                half = (b - a) * 0.3
                q.arch((a + b) / 2, y0 + 0.02, half, y1 - 0.02, hole)
        for y in (0.23, 0.46, 0.69):
            q.rect(-0.9, y, 0.9, y + 0.022, light_)
        for a, b in zip(xs[:-1], xs[1:]):
            if int((a + 1) * 20) % 2 == 0:
                q.rect((a + b) / 2 - 0.012, 0.8, (a + b) / 2 + 0.012, 0.86, hole)
        for x in xs:
            q.line([(x, 0.0), (x, 1.0)], shade(stone, 0.86), 0.006)
        q.rect(-0.9, 0.96, 0.9, 1.0, light_)
    p.pattern(bays)
    p.light(1.08, 0.86)
    return p.done()


def pisa():
    p = Pen(0.15)
    marble, shadow_, band = (242, 236, 222), (156, 146, 134), (226, 218, 200)
    p.sym([(0.138, 0), (0.138, 0.83), (0.096, 0.83), (0.096, 0.985), (0.06, 1.0)], marble)

    def floors(q):
        for k in range(5):                                                  # the bottom floor: tall blind arches
            x = -0.11 + k * 0.055
            q.arch(x, 0.02, 0.018, 0.17, shade(marble, 0.86))
        for f in range(6):
            y0 = 0.2 + f * 0.105
            q.rect(-0.16, y0 - 0.012, 0.16, y0, band)
            for k in range(7):
                x = -0.12 + k * 0.04
                q.arch(x, y0 + 0.012, 0.013, y0 + 0.088, shadow_)
        q.rect(-0.16, 0.83 - 0.012, 0.16, 0.83, band)
        for k in range(5):
            q.arch(-0.064 + k * 0.032, 0.85, 0.01, 0.95, shadow_)
    p.pattern(floors)
    p.light(1.06, 0.72, 0.8)
    img = p.done()
    img = img.rotate(-4, Image.BICUBIC, expand=True)                        # it leans about 4 degrees
    return img.crop(img.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())


def gateway_arch():
    p = Pen(0.52)
    steel = (206, 212, 224)
    L = 127.7 / 630.0
    xs = np.linspace(-0.5, 0.5, 161)
    ys = (757.7 / 630.0) - L * np.cosh(xs / L)                             # the real catenary, 630 ft x 630 ft
    outer = list(zip(xs, ys))
    inner = []
    for k, (x, y) in enumerate(outer):
        k0, k1 = max(0, k - 1), min(len(outer) - 1, k + 1)
        dx, dy = outer[k1][0] - outer[k0][0], outer[k1][1] - outer[k0][1]
        n = math.hypot(dx, dy)
        nx, ny = dy / n, -dx / n                                          # pointing inside the arch
        t = (54 - 37 * max(0.0, y)) / 630.0                               # 54 ft thick at the feet, 17 ft at the top
        inner.append((x + nx * t, y + ny * t))
    inner = [(x, max(y, 0.0)) for x, y in inner]
    p.poly(outer + inner[::-1], steel)
    mid = [((a[0] + b[0]) / 2 - 0.006, (a[1] + b[1]) / 2 + 0.004) for a, b in zip(outer, inner)]
    p.line(mid[4:-4], (246, 248, 252), 0.012)
    p.line(outer, (150, 158, 176), 0.006)
    p.light(1.1, 0.85)
    return p.done()


def washington():
    H = 169.3
    p = Pen(0.055)
    lower, upper = (224, 216, 200), (238, 234, 224)
    p.sym([(8.4 / H, 0), (5.25 / H, 152.4 / H), (0.0001, 1.0)], upper)
    p.pattern(lambda q: q.rect(-0.1, 0, 0.1, 46 / H, lower))               # the colour change a third of the way up
    p.pattern(lambda q: [q.line([(-0.1, y / H), (0.1, y / H)], (206, 198, 184, 120), 0.4 / H)
                         for y in np.arange(4, 152, 6)])
    for x in (-1.6, 1.6):
        p.rect((x - 0.6) / H, 150 / H, (x + 0.6) / H, 152 / H, (70, 70, 80))
    p.light(1.08, 0.78)
    return p.done()


def christ():
    p = Pen(0.38)
    stone, fold, base = (232, 230, 220), (196, 194, 184), (202, 196, 184)
    p.sym([(0.12, 0), (0.12, 0.04), (0.085, 0.04), (0.08, 0.19), (0.09, 0.19), (0.09, 0.21)], base)
    p.sym([(0.07, 0.21), (0.077, 0.32), (0.06, 0.52), (0.058, 0.70), (0.064, 0.80), (0.0, 0.84)], stone)
    for s in (-1, 1):
        p.poly([(s * 0.04, 0.775), (s * 0.355, 0.79), (s * 0.368, 0.785), (s * 0.372, 0.808), (s * 0.355, 0.818),
                (s * 0.04, 0.83)], stone)                                    # arms
        p.poly([(s * 0.05, 0.78), (s * 0.27, 0.788), (s * 0.18, 0.74), (s * 0.06, 0.62)], shade(stone, 0.95))
    p.rect(-0.014, 0.83, 0.014, 0.9, stone)
    p.ellipse(0.0, 0.952, 0.029, 0.047, stone)
    p.pattern(lambda q: [q.line([(x, 0.22), (x * 0.8, 0.7)], fold, 0.005) for x in (-0.04, -0.015, 0.015, 0.04)])
    p.light(1.08, 0.8)
    return p.done()


def arc_triomphe():
    p = Pen(0.48)
    stone, line, relief = (234, 220, 190), (190, 170, 136), (210, 194, 160)
    p.sym([(0.45, 0), (0.45, 0.76), (0.47, 0.76), (0.47, 0.80), (0.44, 0.80), (0.44, 1.0)], stone)

    def details(q):
        for s in (-1, 1):
            q.rect(s * 0.21, 0.08, s * 0.40, 0.40, relief)
            for k in range(4):
                q.ellipse(s * (0.25 + k * 0.045), 0.2 + 0.05 * (k % 2), 0.018, 0.07, line)
        q.rect(-0.5, 0.64, 0.5, 0.72, relief)
        for x in np.arange(-0.42, 0.43, 0.06):
            q.line([(x, 0.65), (x + 0.02, 0.71)], line, 0.004)
        for y in (0.6, 0.735, 0.80):
            q.rect(-0.5, y, 0.5, y + 0.012, line)
        for x in np.arange(-0.38, 0.39, 0.0633):
            q.ellipse(x, 0.9, 0.022, 0.03, line)
    p.pattern(details)
    p.light(1.08, 0.84)
    p.arch(0.0, -0.01, 0.146, 0.58, (0, 0, 0, 0))                          # you can see through the big arch
    return p.done()


def shard():
    p = Pen(0.1)
    c1, c2, c3 = (170, 208, 236), (122, 168, 214), (84, 128, 182)
    p.poly([(-0.095, 0), (-0.03, 0), (-0.008, 0.95), (-0.02, 0.975), (-0.026, 0.93)], c1)
    p.poly([(-0.03, 0), (0.035, 0), (0.008, 0.97), (0.0, 1.0), (-0.008, 0.95)], c2)
    p.poly([(0.035, 0), (0.095, 0), (0.026, 0.92), (0.018, 0.96), (0.008, 0.97)], c3)

    def glass(q):
        for y in np.arange(0.015, 0.92, 0.014):
            q.line([(-0.1, y), (0.1, y)], (60, 90, 130, 70), 0.0012)
        for k in range(5):
            y = 0.1 + 0.17 * k
            q.poly([(-0.1, y), (0.1, y + 0.05), (0.1, y + 0.08), (-0.1, y + 0.03)], (255, 255, 255, 46))
    p.pattern(glass)
    for x0, x1 in ((-0.03, -0.008), (0.035, 0.008)):
        p.line([(x0, 0), (x1, 0.95)], (236, 246, 255), 0.0024)
    return p.done()


DRAW = {"eiffel": eiffel, "burj": burj, "empire": empire_state, "liberty": liberty, "bigben": big_ben,
        "pyramid": pyramid, "colosseum": colosseum, "pisa": pisa, "arch": gateway_arch, "washington": washington,
        "christ": christ, "arc": arc_triomphe, "shard": shard}


def dilate(a, r):
    """Grow a mask by about r pixels (a fast, round-cornered dilation)."""
    if r <= 0:
        return a
    return a.filter(ImageFilter.GaussianBlur(r)).point(lambda v: 255 if v > 24 else v * 10)


class Landmark:
    def __init__(self, key):
        self.key = key
        self.body = DRAW[key]()
        al = np.asarray(self.body.getchannel("A")) > 60
        self.rows_l = np.array([np.argmax(r) if r.any() else -1 for r in al]) / self.body.width
        self.rows_r = np.array([len(r) - np.argmax(r[::-1]) if r.any() else -1 for r in al]) / self.body.width
        top = np.argmax(al.any(1))
        self.top_x = (self.rows_l[top] + self.rows_r[top]) / 2         # where its tip is, across (0..1)
        self.aspect = self.body.width / self.body.height
        self._cache = {}

    def extent(self, f0, f1):
        """The leftmost and rightmost edge (0..1 across) between heights f0 and f1 (0 = ground, 1 = top)."""
        n = len(self.rows_l)
        r0, r1 = int((1 - f1) * (n - 1)), int((1 - f0) * (n - 1)) + 1
        l, r = self.rows_l[r0:r1], self.rows_r[r0:r1]
        ok = l >= 0
        return (l[ok].min(), r[ok].max()) if ok.any() else (0.5, 0.5)

    def sticker(self, h, pad=16):
        """The drawing h px tall, with a white outline, a dark edge and a soft shadow. Returns (picture, pad)."""
        h = max(4, int(round(h)))
        if h in self._cache:
            return self._cache[h]
        w = max(2, int(round(self.body.width * h / self.body.height)))
        b = self.body.resize((w, h), Image.LANCZOS)
        size = (w + 2 * pad, h + 2 * pad)
        a = Image.new("L", size)
        a.paste(b.getchannel("A"), (pad, pad))
        white = dilate(a, 3.2)
        ink = dilate(white, 1.6)
        out = Image.new("RGBA", size)
        sh = Image.new("RGBA", size, (0, 0, 20, 255))
        sh.putalpha(ink.point(lambda v: int(v * 0.35)))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)), (5, 4))
        for m, c in ((ink, INK), (white, (255, 255, 255))):
            layer = Image.new("RGBA", size, c + (255,))
            layer.putalpha(m)
            out.alpha_composite(layer)
        out.alpha_composite(b, (pad, pad))
        if len(self._cache) > 60:
            self._cache.clear()
        self._cache[h] = (out, pad)
        return out, pad
