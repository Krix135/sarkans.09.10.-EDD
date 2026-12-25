#!/usr/bin/env python3
""""NEW YEAR TRADITIONS: TRUE OR FALSE?" Short (1080x1920): 7 New Year customs. No intro, no ending.

The lie-detector engine from make_true_false_quiz.py (statement card, dial, needle, rubber stamp) on a night sky with
fireworks bursting on the beat. EASY -> IMPOSSIBLE: Spain's 12 grapes, the date of Chinese New Year, Brazil's
colour, Denmark's smashed plates, Japan's temple bells, Scotland's first-footer, Germany's British sketch. Frame one is
round 1 with the hook "ONLY 1% GET #7"; one like call-out after round 3.

The facts:
  1. In Spain people eat 12 grapes at midnight: TRUE (las doce uvas, one for each chime of the clock).
  2. Chinese New Year is always on January 1: FALSE. It follows the Moon and lands in late January or February
     (between about January 21 and February 20).
  3. In Brazil people wear black for luck: FALSE. They wear white, and many jump over seven waves at midnight.
  4. In Denmark people smash plates on friends' doors: TRUE. Old plates are thrown at the doors of friends and
     family; a big pile means lots of friends and luck. (An old custom, less common today.)
  5. In Japan temple bells ring 12 times at midnight: FALSE. Joya no Kane: 108 strikes, one for each of the 108
     earthly desires in Buddhism.
  6. In Scotland the luckiest first guest is a tall dark-haired man: TRUE. First-footing at Hogmanay; the first-foot
     brings gifts such as coal and shortbread.
  7. Germans watch the same British comedy sketch every New Year's Eve: TRUE. "Dinner for One" (recorded in 1963),
     on German TV every New Year's Eve since 1972; Guinness lists it as the most repeated sketch.

    python3 make_newyear_tf_quiz.py
    python3 make_newyear_tf_quiz.py --stills 1,4.5,9
    python3 make_newyear_tf_quiz.py --check
    python3 make_newyear_tf_quiz.py --cover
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

from PIL import Image, ImageDraw  # noqa: E402

import make_calorie_quiz as kc  # noqa: E402
import make_map_quiz as mm  # noqa: E402
import make_mixup_quiz as mx  # noqa: E402
import make_true_false_quiz as tf  # noqa: E402
import make_video as mv  # noqa: E402
from make_map_quiz import CYAN, GOLD, INK, PINK, join, rtext  # noqa: E402
from make_map_quiz_crazy import beat_pulse, rgb_split  # noqa: E402
from make_video import SR, clamp, ease_in_out, emoji, paste_center, rounded_card, scaled  # noqa: E402

W, H, FPS = tf.W, tf.H, tf.FPS
B = tf.B

ROUNDS = [
    dict(text=("IN SPAIN, PEOPLE EAT", "12 GRAPES AT MIDNIGHT"), main="🍇", badge=("🇪🇸",), ans=True, tier="EASY",
         q="In Spain, people eat twelve grapes at midnight.", said="True! One grape for every chime!",
         fact="12 grapes = 12 lucky months", femoji="🍀", sticker="😋"),
    dict(text=("CHINESE NEW YEAR IS", "ALWAYS ON JANUARY 1"), main="🐉", badge=("jan1",), ans=False, tier="EASY",
         q="Chinese New Year is January first?", said="False! It follows the Moon!",
         fact="it moves with the Moon: late January or February", femoji="🌙", sticker="🧧"),
    dict(text=("IN BRAZIL, PEOPLE WEAR", "BLACK FOR GOOD LUCK"), main="blackshirt", badge=("🇧🇷",), ans=False,
         tier="MEDIUM", q="Brazilians wear black for luck?", said="False! They wear white!",
         fact="they wear WHITE and jump over 7 waves", femoji="🌊", sticker="😎"),
    dict(text=("IN DENMARK, PEOPLE SMASH", "PLATES ON FRIENDS' DOORS"), main="🍽️", badge=("💥", "🇩🇰"), ans=True,
         tier="MEDIUM", q="Danes smash plates on friends' doors?",
         said="True! The bigger the pile, the better!",
         fact="more broken plates = more friends and luck", femoji="💥", sticker="😂"),
    dict(text=("IN JAPAN, TEMPLE BELLS", "RING 12 TIMES AT MIDNIGHT"), main="🔔", badge=("🇯🇵",), ans=False,
         tier="HARD", q="Japan's temple bells ring twelve times?",
         said="False! A hundred and eight times!",
         fact="108 rings, one for each earthly desire", femoji="🙏", sticker="🤯"),
    dict(text=("SCOTLAND'S LUCKIEST FIRST GUEST:", "A TALL, DARK-HAIRED MAN"), main="🧔",
         badge=("🏴󠁧󠁢󠁳󠁣󠁴󠁿",), ans=True, tier="INSANE",
         q="Scotland's luckiest first guest is a dark-haired man?",
         said="True! It's called first-footing!",
         fact="he brings coal and shortbread for luck", femoji="🍪", sticker="💀"),
    dict(text=("GERMANS WATCH THE SAME", "BRITISH SKETCH EVERY YEAR"), main="📺", badge=("🇩🇪", "🇬🇧"), ans=True,
         tier="IMPOSSIBLE", q="Germans watch one British sketch every year?",
         said="True! It's called Dinner for One!",
         fact="\"Dinner for One\": on TV every New Year's Eve since 1972", femoji="📺", sticker="🏆"),
]
N = len(ROUNDS)
# night skies (top, bottom) and the colour of the big line on each card
PALETTES = [((70, 45, 160), (15, 10, 50)), ((160, 25, 45), (40, 5, 22)), ((20, 115, 125), (5, 25, 50)),
            ((45, 65, 160), (10, 10, 45)), ((120, 35, 120), (25, 5, 40)), ((30, 85, 155), (5, 15, 45)),
            ((95, 35, 160), (15, 5, 45))]
ACCENTS = [(255, 145, 0), (230, 40, 60), (20, 170, 120), (40, 110, 240), (215, 50, 170), (30, 110, 210),
           (140, 60, 230)]
PILL_Y, PILL_DX = 286, 58         # the "NEW YEAR EDITION" pill: height, a little right of the middle
FW_COLS = [(255, 80, 120), (255, 215, 70), (90, 230, 255), (140, 255, 150), (255, 150, 60), (210, 130, 255),
           (255, 255, 255)]


# ---------------------------------------------------------------- pictures
def calendar(size):
    """A 'JAN 1' calendar page (the emoji shows July 17)."""
    s = size / 100
    im = Image.new("RGBA", (int(100 * s), int(104 * s)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2 * s, 8 * s, 98 * s, 102 * s), 12 * s, fill=(255, 255, 255, 255), outline=(190, 195, 210, 255),
                        width=max(1, int(2 * s)))
    d.rounded_rectangle((2 * s, 8 * s, 98 * s, 38 * s), 12 * s, fill=(230, 50, 60, 255))
    d.rectangle((2 * s, 26 * s, 98 * s, 38 * s), fill=(230, 50, 60, 255))
    for x in (28, 72):
        d.rounded_rectangle(((x - 4) * s, 0, (x + 4) * s, 16 * s), 4 * s, fill=(120, 125, 140, 255))
    paste_center(im, rtext("JAN", int(24 * s), stroke=0), 50 * s, 23 * s)
    paste_center(im, rtext("1", int(56 * s), fill=INK, stroke=0), 50 * s, 70 * s)
    return im


def black_shirt(size):
    e = emoji("👕", size)
    al = e.getchannel("A")
    out = e.convert("L").point(lambda v: int(25 + v * 0.3)).convert("RGBA")
    out.putalpha(al)
    return out


def main_pic(r, size=tf.PIC):
    if r["main"] == "blackshirt":
        e = black_shirt(size)
    else:
        e = emoji(r["main"], size)
    if not r["badge"]:
        return e
    small = len(r["badge"]) > 1
    bs = int(size * (0.34 if small else 0.5))
    parts = [calendar(bs) if ch == "jan1" else emoji(ch, bs) for ch in r["badge"]]
    bd = join(*parts, gap=-4) if small else parts[0]
    out = Image.new("RGBA", (e.width + bd.width // 2, e.height + bd.height // 4))
    out.alpha_composite(e, (0, 0))
    out.alpha_composite(bd, (out.width - bd.width, out.height - bd.height))
    return out


def question_card():
    """The "TRUE or FALSE?" card, with a small "NEW YEAR EDITION" pill up in the header (between the tier tag and
    the streak), in one picture centred on the card."""
    t = join(rtext("TRUE", 86, fill=(110, 240, 150), stroke=9), rtext("or", 60, stroke=7),
             rtext("FALSE?", 86, fill=(255, 110, 120), stroke=9), emoji("🎉", 78), gap=16)
    card = rounded_card(t.width + 80, t.height + 26, 46, (14, 6, 40, 228), outline=CYAN + (255,), width=5)
    paste_center(card, t, card.width / 2, card.height / 2 + 2)
    card = mx.fit(card, 960)
    body = join(emoji("🥂", 28), rtext("NEW YEAR EDITION", 27, fill=GOLD, stroke=4), emoji("🥂", 28), gap=8)
    pill = rounded_card(body.width + 28, body.height + 10, (body.height + 10) // 2, INK + (240,),
                        outline=GOLD + (255,), width=3)
    paste_center(pill, body, pill.width / 2, pill.height / 2)
    up = tf.Q_CY - PILL_Y                               # the pill sits this far above the card's centre
    half = max(card.height / 2, up + pill.height / 2 + 4)
    im = Image.new("RGBA", (max(card.width, pill.width + 2 * PILL_DX), int(2 * half)))
    paste_center(im, card, im.width / 2, half)
    paste_center(im, pill, im.width / 2 + PILL_DX, half - up)
    return im


def make_marks():
    rr = random.Random(13)
    marks = "🥂🍾🎉🎊✨🕛🥳🎈🌟🥂🎉✨🍾🎊🕛🌟"
    out = []
    for k in range(16):
        pic = scaled(emoji(marks[k], 70), rr.uniform(0.7, 1.2)).rotate(rr.uniform(-35, 35), Image.BICUBIC, expand=True)
        out.append((pic, rr.uniform(60, W - 60), rr.uniform(0, H + 200), rr.uniform(26, 60), rr.uniform(0, 6)))
    return out


# ---------------------------------------------------------------- fireworks
def draw_fireworks(im, T):
    """One burst on every beat, each one lives 1.6 s."""
    lay = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(lay)
    k1 = int(T / B)
    for k in range(k1 - 4, k1 + 1):
        u = T - k * B
        if not 0 <= u < 1.6:
            continue
        rr = random.Random(k * 7919 + 3)
        side = rr.random()
        cx = rr.uniform(70, 330) if side < 0.4 else rr.uniform(750, 1010) if side < 0.8 else rr.uniform(200, 880)
        cy = rr.uniform(140, 520) if side >= 0.8 else rr.uniform(150, 1750)
        col = rr.choice(FW_COLS)
        col2 = rr.choice(FW_COLS)
        sp0 = rr.uniform(300, 440)
        life = 1 - u / 1.6
        if u < 0.12:                                             # the flash
            fr = 40 + 220 * u
            d.ellipse((cx - fr, cy - fr, cx + fr, cy + fr), fill=(255, 255, 255, int(110 * (1 - u / 0.12))))
        n = 40
        for i in range(n):
            a = 2 * math.pi * i / n + rr.uniform(-0.08, 0.08)
            sp = sp0 * rr.uniform(0.75, 1.05)

            def pos(tt):
                r_ = sp * (1 - math.exp(-2.4 * tt)) / 2.4
                return cx + math.cos(a) * r_, cy + math.sin(a) * r_ + 70 * tt * tt

            x1, y1 = pos(u)
            x0, y0 = pos(max(0.0, u - 0.12))
            c = col if i % 2 else col2
            al = int(235 * life ** 1.4)
            if al < 8:
                continue
            d.line((x0, y0, x1, y1), fill=c + (int(al * 0.7),), width=5)
            rd = 5.5 * (0.5 + 0.5 * life)
            d.ellipse((x1 - rd, y1 - rd, x1 + rd, y1 + rd), fill=(255, 255, 255, al) if u < 0.5 else c + (al,))
    im.alpha_composite(lay)


class NYRound(tf.Round):
    def background(self, t):
        ui = self.ui
        T = self.t0 + t
        k = 1.0 if self.first else ease_in_out(clamp(t / self.fly))
        cur = ui["grads"][self.idx - 1]
        im = cur.copy() if k >= 1 else Image.blend(ui["grads"][self.idx - 2], cur, k)
        ang = 9 * T + 45 * self.idx + 180 * (k - 1)
        kc.draw_rays(im, ang, 16 + (8 * beat_pulse(T) if 0 < t - self.fly and t < self.reveal else 0))
        draw_fireworks(im, T)
        kc.draw_paws(im, ui["marks"], T)
        if not self.first:
            blur = math.sin(math.pi * clamp(t / self.fly)) * 0.9
            im = mm.zoom_blur(im, blur)
            im = rgb_split(im, 22 * blur)
        return im


# the TRUE or FALSE engine, with this video's rounds and pictures
tf.ROUNDS, tf.N, tf.PALETTES, tf.ACCENTS, tf.Q_SPEED = ROUNDS, N, PALETTES, ACCENTS, 1.2
tf.main_pic, tf.question_card, tf.make_marks, tf.Round = main_pic, question_card, make_marks, NYRound


def make_cover(scenes, ui, path):
    r = scenes[3]                                            # plates on the doors in Denmark?
    im = r.render(r.count_beats[0] * B - 0.25, header=False, card=False)
    paste_center(im, mx.fit(join(emoji("🥂", 96), rtext("NEW YEAR", 120, fill=GOLD, stroke=12), emoji("🍾", 96),
                                 gap=14), 1000).rotate(-3, Image.BICUBIC, expand=True), W / 2, 245)
    paste_center(im, mx.fit(join(rtext("TRUE", 110, fill=(110, 240, 150), stroke=11), rtext("or", 74, stroke=9),
                                 rtext("FALSE?", 110, fill=(255, 110, 120), stroke=11), gap=16), 960)
                 .rotate(-3, Image.BICUBIC, expand=True), W / 2, 390)
    paste_center(im, mx.fit(join(rtext(f"ONLY 1% GET #{N}", 100, fill=PINK, stroke=10), emoji("💀", 96)), 1010),
                 W / 2, 1760)
    im.convert("RGB").save(path, quality=92)
    print(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "short_newyear_tf_quiz.mp4"))
    ap.add_argument("--stills", default=None)
    ap.add_argument("--stills-dir", default=None)
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--voice", default="am_adam")
    ap.add_argument("--music", default="phonk", choices=["phonk", "none"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args()
    scenes, starts, total, ui = tf.build(a.voice)
    print(f"Duration {total:.1f}s ({total / B:.0f} beats)")
    for sc in scenes:
        print(f"  {sc.idx}: start {sc.t0:5.2f}  reveal {sc.t0 + sc.reveal:5.2f}  {' '.join(sc.r['text'])}: "
              f"{'TRUE' if sc.truth else 'FALSE'}  ({sc.tier})")
    if a.check:
        return
    if a.cover:
        make_cover(scenes, ui, os.path.join(HERE, "newyear_tf_quiz_cover.jpg"))
        return
    mv.G["scenes"], mv.G["starts"] = scenes, starts
    if a.stills:
        d = a.stills_dir or os.path.join(mv.CACHE_DIR, "stills")
        os.makedirs(d, exist_ok=True)
        for s in a.stills.split(","):
            p = os.path.join(d, f"ny_{float(s):06.2f}.png")
            mv.frame_at(int(float(s) * FPS)).save(p)
            print(p)
        return
    import make_movie_quiz as mmq
    work = os.path.join(mv.CACHE_DIR, "render_newyear_tf")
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
