#!/usr/bin/env python3
""""The Umbrella Girl" ☂️ romance story Short (1080x1920, about 55 s), edited from 8 AI-made scene clips.

Put the 8 scene clips (or still images) in umbrella_clips/, named so the scene number is the first number
in the name (scene1.mp4 ... scene8.mp4, 1.png, "Scene 3.mov"...). Each scene gets exactly two bars of the
music (6.86 s at 70 BPM), so every cut lands on a chord change: a clip that is too long is trimmed, a short
one is slowed down a little, any shape is fitted to 9:16 (crop with CROP below). Stills get a slow camera
move and drawn rain.

The edit: soft crossfades (a dip to black into the sad scene 6), a slow push-in on every shot, the captions
(big white text with a black outline, word by word), rain drops on the lens in the heavy rain, a warm light
leak on the happy moments, floating hearts at the end, a gentle grade with grain. Sound: the original lo-fi
piano (romance_piano.py), a rain bed that changes with each scene (under the shelter, indoors, the downpour,
under the umbrella), thunder, footsteps, the paper note, the tape, the umbrella opening, a heartbeat.

    python3 make_umbrella_story.py                     # the video
    python3 make_umbrella_story.py --stills 1,8,30     # check frames
    python3 make_umbrella_story.py --cover 52          # the thumbnail from 52 s
    python3 make_umbrella_story.py --test              # make 8 placeholder clips to try the edit
"""

import argparse
import glob
import json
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

import make_video as mv  # noqa: E402
import romance_piano as rp  # noqa: E402
from christmas_music import add, glock, tt  # noqa: E402
from make_map_quiz import rfont  # noqa: E402
from make_map_quiz_crazy import sfx_heartbeat  # noqa: E402
from make_video import SR, clamp, ease_in_out, ease_out_back, ease_out_cubic, paste_center, scaled  # noqa: E402

W, H, FPS = 1080, 1920, 30
mv.W, mv.H = W, H
CLIP_DIR = os.path.join(HERE, "umbrella_clips")
WORK = os.path.join(mv.CACHE_DIR, "umbrella")
SLOT = rp.SCENE                     # 6.857 s per scene
XF = 0.5                            # crossfade
VIDEO_EXT = (".mp4", ".mov", ".webm", ".mkv", ".m4v")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")

# One entry per scene. cap_y: the caption's centre (keep it off faces and off Leo). crop: where to cut a
# wider clip to 9:16 (0 = left edge, 0.5 = centre, 1 = right edge). start: seconds to skip at the start of
# the clip. rain: (loudness 0-1, "open" | "shelter" | "indoor" | "umbrella"). fx: what to add on screen.
# sfx: (seconds into the scene, sound).
SCENES = [
    dict(caption="Every time it rained, someone left an umbrella at my bus stop… ☂️", cap_y=960, crop=0.5, start=0,
         rain=(0.75, "open"), fx=[], sfx=[(0.3, "steps"), (3.6, "rustle")]),
    dict(caption="The note said: “For whoever needs it ☂️”", cap_y=960, crop=0.5, start=0,
         rain=(0.6, "shelter"), fx=["leak"], sfx=[(0.7, "paper")]),
    dict(caption="It kept happening. 23 umbrellas later…", cap_y=960, crop=0.5, start=0,
         rain=(0.45, "indoor"), fx=[], sfx=[(0.6, "chime")]),
    dict(caption="So I left a note back: “Who are you?”", cap_y=960, crop=0.5, start=0,
         rain=(0.65, "shelter"), fx=[], sfx=[(0.8, "tape")]),
    dict(caption="“Someone who sees you every morning.” 👀", cap_y=960, crop=0.5, start=0,
         rain=(0.6, "open"), fx=[], sfx=[(0.5, "paper"), (2.0, "steps")]),
    dict(caption="Then one day… there was no umbrella.", cap_y=960, crop=0.5, start=0, dip=True,
         rain=(1.0, "open"), fx=["lens"], sfx=[(0.25, "thunder")]),
    dict(caption="“Sorry I'm late… I ran out of umbrellas.”", cap_y=960, crop=0.5, start=0,
         rain=(1.0, "open"), fx=["lens", "bloom@3.4"], sfx=[(0.1, "run"), (3.3, "umbrella"), (3.9, "heart")]),
    dict(caption="He'd been walking in the rain for me all along. Now we share one. ☂️💛", cap_y=960, crop=0.5,
         start=0, rain=(0.7, "umbrella"), fx=["leak", "hearts"], sfx=[(0.4, "heart"), (3.0, "chime")]),
]
N = len(SCENES)
TOTAL = N * SLOT


# ----------------------------------------------------------------------------
# the clips
# ----------------------------------------------------------------------------
def find_clips(d):
    found = {}
    for p in sorted(glob.glob(os.path.join(d, "*"))):
        ext = os.path.splitext(p)[1].lower()
        m = re.search(r"\d+", os.path.basename(p))
        if ext in VIDEO_EXT + IMAGE_EXT and m and 1 <= int(m.group()) <= N:
            found.setdefault(int(m.group()) - 1, p)
    missing = [i + 1 for i in range(N) if i not in found]
    if missing:
        sys.exit(f"Missing scene clip(s) {missing} in {d}")
    return [found[i] for i in range(N)]


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    s = j["streams"][0]
    return s["width"], s["height"], float(j["format"]["duration"])


def normalise(i, path):
    """The clip as 1080x1920 at 30 fps, exactly SLOT + XF long (trimmed, or slowed down when short)."""
    sc = SCENES[i]
    out = os.path.join(WORK, f"scene{i + 1}.mp4")
    need = SLOT + XF + 0.15
    w, h, dur = probe(path)
    have = max(0.5, dur - sc["start"] - 0.05)
    speed = max(1.0, need / have)
    cx = sc["crop"]
    vf = (f"setpts={speed:.4f}*PTS," + (f"framerate=fps={FPS}:interp_start=0:interp_end=255:scene=100,"
                                         if speed > 1.02 else "") +
          f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
          f"crop={W}:{H}:(iw-{W})*{cx}:(ih-{H})*0.5,fps={FPS},setsar=1")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(sc["start"]), "-i", path, "-vf", vf,
                    "-t", f"{need:.3f}", "-an", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast",
                    "-pix_fmt", "yuv420p", out], check=True)
    print(f"  scene {i + 1}: {os.path.basename(path)} {w}x{h} {dur:.1f}s" +
          (f" (slowed x{speed:.2f})" if speed > 1.02 else ""))
    return out


class VideoReader:
    """Frames of a normalised clip, read in order through an ffmpeg pipe (restarts on a jump back)."""

    def __init__(self, path):
        self.path, self.p, self.cur, self.last = path, None, 0, None

    def _open(self, i):
        if self.p:
            self.p.kill()
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", f"{i / FPS:.4f}", "-i", self.path,
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL)
        self.cur, self.last = i, None

    def frame(self, i):
        if self.p is None or i < self.cur - 1 or i > self.cur + 90:
            self._open(i)
        while self.cur <= i:
            buf = self.p.stdout.read(W * H * 3)
            if len(buf) < W * H * 3:                         # past the end: hold the last frame
                break
            self.last = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            self.cur += 1
        if self.last is None:
            self.last = np.zeros((H, W, 3), np.uint8)
        return self.last


class StillReader:
    """A still image with a slow camera move (scene "move": zoom z=(from, to), centre c0 -> c1 as fractions of
    the picture), a little handheld drift, and drawn rain ("drawrain": density, 0 for none)."""

    def __init__(self, path, sc, seed):
        self.src = Image.open(path).convert("RGB")
        self.s0 = max(W / self.src.width, H / self.src.height)
        m = sc.get("move", {})
        self.z = m.get("z", (1.0, 1.08))
        self.c0 = m.get("c0", (0.5, 0.5))
        self.c1 = m.get("c1", self.c0)
        self.seed = seed
        dens = sc.get("drawrain", 1.0)
        self.rain = RainLayer(seed, int(260 * dens)) if dens > 0 else None

    def frame(self, i):
        t = i / FPS
        k = ease_in_out(clamp(t / (SLOT + XF)))
        z = self.z[0] + (self.z[1] - self.z[0]) * k
        cw, ch = W / (self.s0 * z), H / (self.s0 * z)          # the window, in source pixels
        sw, sh = self.src.size
        cx = (self.c0[0] + (self.c1[0] - self.c0[0]) * k) * sw + 0.004 * sw * math.sin(t * 0.8 + self.seed)
        cy = (self.c0[1] + (self.c1[1] - self.c0[1]) * k) * sh + 0.003 * sh * math.sin(t * 0.6 + 2 * self.seed)
        x0 = min(max(cx - cw / 2, 0), sw - cw)
        y0 = min(max(cy - ch / 2, 0), sh - ch)
        fr = self.src.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
        if self.rain is not None:
            fr = fr.convert("RGBA")
            self.rain.draw(fr, t)
        return np.asarray(fr.convert("RGB"))


class RainLayer:
    """Falling rain streaks in three depths (for stills)."""

    def __init__(self, seed, n=260):
        r = random.Random(seed)
        self.drops = [(r.uniform(0, W + 300), r.uniform(0, H), r.choice((0.5, 0.8, 1.0)), r.uniform(0, 1))
                      for _ in range(n)]

    def draw(self, im, t):
        lay = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(lay)
        for x, y, z, ph in self.drops:
            sp = 1700 * z
            yy = (y + sp * t) % (H + 120) - 60
            xx = x - 0.18 * (y + sp * t) % (W + 300)
            ln = 26 + 34 * z
            d.line((xx, yy, xx - ln * 0.18, yy - ln), fill=(220, 230, 255, int(60 + 80 * z)), width=max(1, int(2 * z)))
        im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.6)))


# ----------------------------------------------------------------------------
# on-screen effects
# ----------------------------------------------------------------------------
def make_vignette():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((x - W / 2) / (W * 0.62), (y - H / 2) / (H * 0.6))
    return (1 - 0.38 * np.clip(r - 0.55, 0, 1) ** 1.6)[..., None]


def make_grain(n=6):
    r = np.random.default_rng(3)
    return [r.normal(0, 5.0, (H // 2, W // 2)).astype(np.float32).repeat(2, 0).repeat(2, 1)[..., None]
            for _ in range(n)]


class LensDrops:
    """Raindrops sitting on the lens, a few sliding down."""

    def __init__(self, seed, n=34):
        r = random.Random(seed)
        self.drops = []
        for _ in range(n):
            d = r.randint(14, 46)
            spr = Image.new("RGBA", (d + 8, d + 8))
            sd = ImageDraw.Draw(spr)
            sd.ellipse((4, 4, d + 4, d + 4), fill=(200, 215, 240, 50), outline=(20, 25, 40, 70), width=2)
            sd.ellipse((4 + d * 0.22, 4 + d * 0.18, 4 + d * 0.45, 4 + d * 0.4), fill=(255, 255, 255, 120))
            spr = spr.filter(ImageFilter.GaussianBlur(0.8))
            slide = r.random() < 0.3
            self.drops.append((spr, r.uniform(0, W), r.uniform(0, H), r.uniform(40, 160) if slide else 0.0,
                               r.uniform(0, 2.5)))

    def draw(self, im, t, a=1.0):
        for spr, x, y, sp, t0 in self.drops:
            k = clamp((t - t0) / 0.4)
            if k <= 0:
                continue
            yy = y + sp * max(0.0, t - t0 - 0.6) ** 1.3
            if yy < H + 40:
                paste_center(im, spr, x, yy, a * k)


def light_leak(t, seed):
    """A warm glow drifting across the frame (blended with screen)."""
    lay = Image.new("RGB", (W // 4, H // 4))
    d = ImageDraw.Draw(lay)
    cx = (0.15 + 0.7 * ((t * 0.07 + seed * 0.37) % 1)) * W / 4
    cy = (0.25 + 0.15 * math.sin(t * 0.5 + seed)) * H / 4
    for rad, col in ((170, (90, 40, 10)), (110, (150, 80, 25)), (60, (200, 130, 60))):
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=col)
    return np.asarray(lay.filter(ImageFilter.GaussianBlur(40)).resize((W, H), Image.BILINEAR)).astype(np.float32)


class Hearts:
    def __init__(self, seed, n=9):
        r = random.Random(seed)
        self.parts = [(r.uniform(120, W - 120), r.uniform(0, 3.0), r.uniform(60, 120), r.uniform(0, 6.28),
                       r.uniform(40, 70)) for _ in range(n)]
        self.spr = {s: mv.emoji(ch, s) for s in (40, 55, 70) for ch in ("💛",)}

    def draw(self, im, t):
        for x, t0, sp, ph, sz in self.parts:
            u = t - t0
            if u <= 0:
                continue
            y = H * 0.82 - sp * u
            a = clamp(u / 0.5) * (1 - clamp((u - 2.6) / 0.8))
            if a > 0:
                spr = self.spr[min(self.spr, key=lambda s: abs(s - sz))]
                paste_center(im, spr, x + 26 * math.sin(u * 2 + ph), y, a * 0.85)


# ----------------------------------------------------------------------------
# captions: big white words with a black outline, popping in one by one
# ----------------------------------------------------------------------------
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF☀-➿][️]?")


class Caption:
    SIZE, STROKE, MAXW = 86, 10, 960

    def __init__(self, text, cy):
        fnt = rfont(self.SIZE, "Bold")
        space = fnt.getlength(" ")
        tokens = []
        for word in text.split(" "):
            parts = [p for p in re.split(f"({EMOJI_RE.pattern})", word) if p]
            for j, p in enumerate(parts):
                tokens.append((p, j == len(parts) - 1))      # (text, ends a word)
        sprites = []
        asc, desc = fnt.getmetrics()
        lh = asc + desc
        for p, end in tokens:
            if EMOJI_RE.fullmatch(p):
                im = mv.emoji(p, int(self.SIZE * 0.9))
                sprites.append((im, im.width + 6, None, end))
                continue
            pad = self.STROKE + 14
            im = Image.new("RGBA", (int(fnt.getlength(p)) + 2 * pad, lh + 2 * pad))
            sh = Image.new("RGBA", im.size)
            ImageDraw.Draw(sh).text((pad + 3, pad + 7), p, font=fnt, fill=(0, 0, 0, 150), stroke_width=self.STROKE,
                                    stroke_fill=(0, 0, 0, 150))
            im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
            ImageDraw.Draw(im).text((pad, pad), p, font=fnt, fill=(255, 255, 255), stroke_width=self.STROKE,
                                    stroke_fill=(0, 0, 0))
            sprites.append((im, fnt.getlength(p), pad, end))
        # lay out the lines
        lines, cur, wcur = [], [], 0.0
        for k, sp in enumerate(sprites):
            w = sp[1] + (space if sp[3] else 0)
            if cur and wcur + sp[1] > self.MAXW and tokens[k - 1][1]:
                lines.append(cur)
                cur, wcur = [], 0.0
            cur.append(sp)
            wcur += w
        lines.append(cur)
        self.items = []
        lsp = int(lh * 1.05)
        top = cy - lsp * len(lines) / 2
        for li, line in enumerate(lines):
            width = sum(sp[1] + (space if sp[3] else 0) for sp in line) - (space if line[-1][3] else 0)
            x = W / 2 - width / 2
            ymid = top + li * lsp + lsp / 2
            for sp in line:
                im, w, pad, end = sp
                if pad is None:                              # an emoji
                    self.items.append((im, x + w / 2, ymid + 2, True))
                else:
                    self.items.append((im, x - pad + im.width / 2, top + li * lsp - pad + im.height / 2 +
                                       (lsp - lh) / 2, False))
                x += w + (space if end else 0)

    def draw(self, im, t, t_in, t_out):
        """Words pop in from t_in (0.075 s apart); everything fades out towards t_out."""
        fade = 1 - clamp((t - t_out) / 0.35)
        if fade <= 0:
            return
        for k, (spr, x, y, is_emoji) in enumerate(self.items):
            u = t - t_in - 0.075 * k
            if u <= 0:
                continue
            a = clamp(u / 0.16) * fade
            if is_emoji:
                s = ease_out_back(clamp(u / 0.3), 2.6)
                paste_center(im, scaled(spr, max(0.05, s)), x, y - 10 * math.sin(math.pi * clamp(u / 0.5)), a)
            else:
                s = 1 + 0.18 * (1 - ease_out_cubic(clamp(u / 0.18)))
                paste_center(im, scaled(spr, s) if s > 1.005 else spr, x, y + 16 * (1 - ease_out_cubic(clamp(u / 0.22))),
                             a)


# ----------------------------------------------------------------------------
# the frames
# ----------------------------------------------------------------------------
class Story:
    def __init__(self, sources):
        self.sources = sources                               # normalised mp4 or ("still", path)
        self.readers = {}
        self.vig = make_vignette()
        self.grain = make_grain()
        self.caps = [Caption(sc["caption"], sc["cap_y"]) for sc in SCENES]
        self.lens = LensDrops(4)
        self.hearts = Hearts(8)

    def reader(self, i):
        if i not in self.readers:
            src = self.sources[i]
            self.readers[i] = StillReader(src[1], SCENES[i], i) if isinstance(src, tuple) else VideoReader(src)
        return self.readers[i]

    def shot(self, i, t):
        """Scene i's picture t seconds after its cut, with the slow push-in."""
        fr = self.reader(i).frame(int(round(t * FPS)))
        z = 1.0 + 0.035 * clamp(t / (SLOT + XF))
        if isinstance(self.sources[i], tuple):
            return fr.astype(np.float32)
        cw, ch = W / z, H / z
        im = Image.fromarray(fr).resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2,
                                                                      (H + ch) / 2))
        return np.asarray(im).astype(np.float32)

    def frame(self, n):
        T = n / FPS
        i = min(N - 1, int(T // SLOT))
        t = T - i * SLOT
        sc = SCENES[i]
        img = self.shot(i, t)
        if i > 0 and t < XF:                                 # the cut from the previous scene
            prev = self.shot(i - 1, SLOT + t)
            if sc.get("dip"):
                k = t / XF
                img = prev * max(0.0, 1 - 2 * k) if k < 0.5 else img * (2 * k - 1)
            else:
                k = ease_in_out(t / XF)
                img = prev * (1 - k) + img * k
        if "leak" in sc["fx"]:
            lk = light_leak(T, i) * (0.55 * clamp(t / 1.0))
            img = 255 - (255 - img) * (255 - lk) / 255
        bl = [f for f in sc["fx"] if f.startswith("bloom@")]
        if bl:
            u = t - float(bl[0][6:])
            if -0.05 < u < 1.0:
                g = math.exp(-max(0.0, u) * 4) * clamp((u + 0.05) / 0.05)
                img = img + (255 - img) * 0.45 * g
        img = img * self.vig * np.array([1.025, 1.0, 0.965], np.float32) + self.grain[n % len(self.grain)]
        if T > TOTAL - 1.2:                                  # the end: fade out
            img = img * clamp((TOTAL - T) / 1.2) ** 1.2
        im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
        if "lens" in sc["fx"]:
            self.lens.draw(im, t, 0.9 * clamp(t / 0.6))
        if "hearts" in sc["fx"]:
            self.hearts.draw(im, t - 1.0)
        t_in = 0.0 if i == 0 else XF - 0.05
        end_a = clamp((TOTAL - T) / 1.2)
        t_out = SLOT - 0.3 if i < N - 1 else 99.0
        if end_a >= 1:
            self.caps[i].draw(im, t, t_in, t_out)
        elif end_a > 0:                                      # the last caption fades with the picture
            lay = Image.new("RGBA", (W, H))
            self.caps[i].draw(lay, t, t_in, t_out)
            paste_center(im, lay, W / 2, H / 2, end_a)
        return im.convert("RGB")


G = {}


def render_chunk(args):
    k, a, b, path = args
    story = G["story"]
    story.readers = {}
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-g", "60", path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for n in range(a, b):
        p.stdin.write(story.frame(n).tobytes())
    p.stdin.close()
    p.wait()
    return path


# ----------------------------------------------------------------------------
# sound
# ----------------------------------------------------------------------------
def noise(n, seed):
    return np.random.default_rng(seed).standard_normal(n)


def rain_bed(total):
    """Rain that follows the scenes: open street, under the shelter roof, indoors, the downpour, the umbrella."""
    n = int(total * SR)
    r = np.random.default_rng(21)
    hiss = mv.lowpass(noise(n, 1), 7000) - mv.lowpass(noise(n, 2), 500) * 0.4
    roar = mv.lowpass(noise(n, 3), 380) * 1.4
    drops = np.zeros(n)
    for i in r.integers(0, n - 400, size=int(total * 420)):
        f = r.uniform(1800, 6500)
        k = np.arange(300)
        drops[i:i + 300] += np.sin(2 * np.pi * f * k / SR) * np.exp(-k / r.uniform(20, 60)) * r.uniform(0.1, 0.6)
    patter = np.zeros(n)                                    # drops on umbrella fabric
    for i in r.integers(0, n - 2000, size=int(total * 30)):
        k = np.arange(2000)
        patter[i:i + 2000] += np.sin(2 * np.pi * r.uniform(220, 480) * k / SR) * np.exp(-k / 220) * r.uniform(0.3, 1)
    drip = np.zeros(n)                                      # slow drips on a window sill
    for i in r.integers(0, n - 3000, size=int(total * 3)):
        k = np.arange(3000)
        drip[i:i + 3000] += np.sin(2 * np.pi * (1200 - 500 * k / 3000) * k / SR) * np.exp(-k / 400) * 0.5
    open_ = 0.55 * hiss + 0.5 * roar + 0.35 * drops
    shelter = 0.45 * hiss + 0.35 * roar + 0.55 * drops + 0.25 * mv.lowpass(patter, 900)
    indoor = mv.lowpass(0.5 * hiss + 0.6 * roar + 0.3 * drops, 900) + 0.25 * drip
    umbrella = 0.3 * hiss + 0.35 * roar + 0.2 * drops + 0.9 * mv.lowpass(patter, 1200)
    kinds = {"open": open_, "shelter": shelter, "indoor": indoor, "umbrella": umbrella}
    for v in kinds.values():
        v /= np.abs(v).max() + 1e-9
    out = np.zeros(n)
    xf = int(XF * SR)
    for i, sc in enumerate(SCENES):
        a, b = int(i * SLOT * SR), min(n, int((i + 1) * SLOT * SR) + xf)
        g = np.ones(b - a) * sc["rain"][0]
        if i > 0:
            g[:xf] *= np.linspace(0, 1, xf)
        if i < N - 1 and b - a > xf:
            g[-xf:] *= np.linspace(1, 0, xf)
        out[a:b] += kinds[sc["rain"][1]][a:b] * g
    return out


def sfx_steps(count, gap, run=False, seed=0):
    r = np.random.default_rng(seed)
    out = np.zeros(int((count * gap + 0.5) * SR))
    for k in range(count):
        t = tt(0.25)
        step = np.sin(2 * np.pi * (70 + 40 * np.exp(-t * 40)) * t) * np.exp(-t * 30) * 0.8
        nz = r.standard_normal(len(t))
        splash = (mv.lowpass(nz, 4500) - mv.lowpass(nz, 900)) * np.exp(-t * (14 if run else 20)) * (1.1 if run else 0.7)
        add(out, k * gap + r.uniform(-0.02, 0.02), (step + splash) * r.uniform(0.7, 1.0))
    return out


def sfx_paper(seed=0):
    r = np.random.default_rng(seed)
    out = np.zeros(int(0.8 * SR))
    for k in range(9):
        t = tt(0.07)
        nz = r.standard_normal(len(t))
        c = (mv.lowpass(nz, 7000) - mv.lowpass(nz, 1800)) * np.exp(-t * 60)
        add(out, r.uniform(0, 0.6), c * r.uniform(0.3, 1))
    return out


def sfx_rustle():
    return sfx_paper(5) * 0.6 + np.concatenate([mv.sfx_whoosh(0.4) * 0.4, np.zeros(int(0.4 * SR))])[:int(0.8 * SR)]


def sfx_tape():
    t = tt(0.45)
    nz = noise(len(t), 9)
    f = 1500 + 3000 * t / 0.45
    rip = (mv.lowpass(nz, 6000) - mv.lowpass(nz, 1200)) * (0.6 + 0.4 * np.sin(2 * np.pi * 38 * t)) * np.exp(-t * 3)
    return (rip + 0.15 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 8)) * np.minimum(1, t / 0.01)


def sfx_thunder():
    t = tt(4.5)
    nz = noise(len(t), 13)
    rumble = mv.lowpass(nz, 140) * 4 * np.minimum(1, t / 0.35) * np.exp(-t * 0.9) * (1 + 0.5 * np.sin(2 * np.pi * 1.3 * t))
    crack = (mv.lowpass(nz, 3000) - mv.lowpass(nz, 300)) * np.exp(-np.maximum(0, t - 0.08) * 9) * (t > 0.08) * 0.6
    x = rumble + crack
    return x / (np.abs(x).max() + 1e-9)


def sfx_umbrella():
    t = tt(0.5)
    nz = noise(len(t), 17)
    whoosh = mv.lowpass(nz, 2500) * np.sin(np.pi * np.clip(t / 0.22, 0, 1)) * (t < 0.22) * 0.5
    t2 = np.maximum(0, t - 0.2)
    snap = (np.sin(2 * np.pi * 110 * t2) * np.exp(-t2 * 25) + (mv.lowpass(nz, 5000) - mv.lowpass(nz, 800)) *
            np.exp(-t2 * 45) * 0.7) * (t >= 0.2)
    return whoosh + snap


def sfx_soft_chime():
    x = glock(84) * 0.6 + np.concatenate([np.zeros(int(0.12 * SR)), glock(91) * 0.5])[:len(glock(84))]
    x = x + np.concatenate([np.zeros(int(0.24 * SR)), glock(88) * 0.4])[:len(x)]
    return x / (np.abs(x).max() + 1e-9)


SOUNDS = {"steps": (lambda: sfx_steps(6, 0.5, seed=1), 0.45), "run": (lambda: sfx_steps(9, 0.29, True, 2), 0.6),
          "rustle": (sfx_rustle, 0.5), "paper": (sfx_paper, 0.55), "tape": (sfx_tape, 0.4),
          "thunder": (sfx_thunder, 0.85), "umbrella": (sfx_umbrella, 0.8), "heart": (sfx_heartbeat, 0.7),
          "chime": (sfx_soft_chime, 0.3)}


def mix_audio(total):
    n = int(total * SR)
    music = rp.make_romance(total)[:n]
    rain = rain_bed(total)[:n]
    fx = np.zeros(n)
    for i, sc in enumerate(SCENES):
        for at, name in sc["sfx"]:
            make, g = SOUNDS[name]
            add(fx, i * SLOT + at, make(), g)
    mix = 0.62 * music + 0.3 * rain + 0.55 * fx
    fade = int(1.2 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix = np.tanh(mix / (np.abs(mix).max() + 1e-9) * 1.2) / np.tanh(1.2)
    st = np.stack([mix, mix], 1)
    return (np.clip(st, -1, 1) * 32767).astype(np.int16)


# ----------------------------------------------------------------------------
def make_test_clips(d):
    """8 placeholder clips (odd sizes and lengths, one still) to try the edit before the real ones arrive."""
    os.makedirs(d, exist_ok=True)
    sizes = [(720, 1280, 5), (1280, 720, 8), (720, 1280, 10), (1080, 1920, 6), ("still",), (720, 1280, 7),
             (768, 1344, 10), (720, 1280, 8)]
    for i, s in enumerate(sizes):
        col = [(60, 70, 110), (90, 80, 60), (70, 60, 90), (50, 80, 90), (80, 90, 70), (40, 50, 70), (60, 60, 80),
               (110, 80, 50)][i]
        if s[0] == "still":
            im = Image.new("RGB", (1024, 1536), col)
            d_ = ImageDraw.Draw(im)
            d_.ellipse((300, 500, 700, 900), fill=(230, 180, 60))
            d_.text((512, 300), f"SCENE {i + 1} (still)", font=rfont(80), fill="white", anchor="mm")
            im.save(os.path.join(d, f"scene{i + 1}.png"))
            continue
        w, h, dur = s
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                              f"{w}x{h}", "-r", "24", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                              os.path.join(d, f"scene{i + 1}.mp4")], stdin=subprocess.PIPE)
        f = rfont(int(min(w, h) * 0.09))
        for k in range(int(dur * 24)):
            im = Image.new("RGB", (w, h), col)
            dd = ImageDraw.Draw(im)
            x = w * (0.2 + 0.6 * k / (dur * 24))
            dd.ellipse((x - 60, h * 0.6 - 60, x + 60, h * 0.6 + 60), fill=(240, 200, 70))
            dd.text((w / 2, h * 0.3), f"SCENE {i + 1}", font=f, fill="white", anchor="mm")
            dd.text((w / 2, h * 0.3 + f.size * 1.3), f"{k / 24:.1f}s / {w}x{h}", font=f, fill=(200, 200, 200),
                    anchor="mm")
            p.stdin.write(im.tobytes())
        p.stdin.close()
        p.wait()
    print(f"Placeholder clips in {d}")


def prepare(clip_dir):
    os.makedirs(WORK, exist_ok=True)
    paths = find_clips(clip_dir)
    srcs = []
    for i, p in enumerate(paths):
        if os.path.splitext(p)[1].lower() in IMAGE_EXT:
            print(f"  scene {i + 1}: {os.path.basename(p)} (still)")
            srcs.append(("still", p))
        else:
            srcs.append(normalise(i, p))
    return srcs


def make_cover(story, t, path):
    im = story.frame(int(t * FPS)).convert("RGBA")
    shade = Image.new("RGBA", (W, H))
    sd = ImageDraw.Draw(shade)
    for y in range(H):
        a = int(150 * clamp((y - H * 0.55) / (H * 0.4)) + 110 * clamp((H * 0.3 - y) / (H * 0.3)))
        sd.line((0, y, W, y), fill=(0, 0, 0, a))
    base = Image.fromarray(np.asarray(story.shot(min(N - 1, int(t // SLOT)), t % SLOT).astype(np.uint8))).convert("RGBA")
    base.alpha_composite(shade)
    f1 = rfont(96, "Bold")
    lines = [("HE LEFT HER AN", (255, 255, 255)), ("UMBRELLA EVERY", (255, 214, 60)), ("TIME IT RAINED…", (255, 255, 255))]
    y = 250
    for text, col in lines:
        paste_center(base, mv.text_img(text, f1, fill=col, stroke=10, stroke_fill=(0, 0, 0)), W / 2, y)
        y += 118
    paste_center(base, mv.text_img("wait for the ending", rfont(60, "Bold"), fill=(255, 255, 255), stroke=7,
                                   stroke_fill=(0, 0, 0)), W / 2 - 40, 1700)
    paste_center(base, mv.emoji("😭", 70), W / 2 + 300, 1700)
    base.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clips", default=CLIP_DIR)
    ap.add_argument("--out", default=os.path.join(HERE, "short_umbrella_girl.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--cover", type=float, default=None)
    ap.add_argument("--test", action="store_true", help="make placeholder clips in .cache/umbrella_test and use them")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    clips = a.clips
    if a.test:
        clips = os.path.join(mv.CACHE_DIR, "umbrella_test")
        if not os.path.isdir(clips):
            make_test_clips(clips)
        if a.out == os.path.join(HERE, "short_umbrella_girl.mp4"):
            a.out = os.path.join(mv.CACHE_DIR, "umbrella_test.mp4")
    print(f"Duration {TOTAL:.1f}s, {N} scenes of {SLOT:.2f}s")
    story = Story(prepare(clips))
    if a.cover is not None:
        make_cover(story, a.cover, os.path.join(HERE, "umbrella_girl_cover.jpg"))
        return
    if a.stills:
        d = os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"ug_{float(s):06.2f}.png")
            story.frame(int(float(s) * FPS)).save(p)
            print(p)
        return
    G["story"] = story
    wav = os.path.join(WORK, "audio.wav")
    mv.write_wav(wav, mix_audio(TOTAL))
    nframes = int(round(TOTAL * FPS))
    n = max(1, a.workers)
    bounds = [round(nframes * k / (2 * n)) for k in range(2 * n + 1)]
    jobs = [(k, bounds[k], bounds[k + 1], os.path.join(WORK, f"part{k:02d}.mp4")) for k in range(2 * n)]
    with mp.get_context("fork").Pool(n) as pool:
        parts = pool.map(render_chunk, jobs)
    lst = os.path.join(WORK, "parts.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    tmp = os.path.join(WORK, "joined.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-ar", str(SR), "-c:a", "aac", "-b:a", "192k", "-shortest", tmp], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-c:v", "libx264", "-crf", "21", "-preset", "slow",
                    "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", a.out], check=True)
    print(f"Done: {a.out}")


if __name__ == "__main__":
    main()
