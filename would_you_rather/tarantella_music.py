#!/usr/bin/env python3
"""Italian restaurant background music, synthesised note by note: an original tarantella arrangement of
"Funiculì, Funiculà" (Luigi Denza, 1880: public domain). Mandolin melody (two detuned strings, with the
classic tremolo on long notes), accordion "oom-pa-pa" (musette-tuned reeds), tuba bass, tambourine on every
eighth note, castanet rolls into each section, and a soft kick. 6/8 with the dotted quarter at 130 BPM, so
the strong beats lock to the quiz's beat grid. Form: refrain, verse, refrain (with the accordion doubling
the tune), and a final chord: 50 bars, 100 beats.

    python3 tarantella_music.py 46      # writes a 46 s preview to .cache/tarantella_preview.wav
"""

import math
import os
import sys

import numpy as np

import christmas_music as xm
import make_video as mv

SR = mv.SR
BPM = 130
BEAT = 60 / BPM                     # one dotted quarter
E8 = BEAT / 3                       # one eighth note
BAR = 2 * BEAT
tt, hz, add = xm.tt, xm.hz, xm.add

R = None                            # a rest
# The refrain ("Jammo, jammo, 'ncoppa jammo jà... funiculì, funiculà"), 16 bars, in C (notes in eighths).
REFRAIN = [
    [(71, 3), (69, 1), (R, 2)], [(71, 3), (69, 1), (R, 2)], [(72, 2), (71, 1), (69, 2), (72, 1)], [(71, 4), (R, 2)],
    [(71, 3), (69, 1), (R, 2)], [(71, 3), (69, 1), (R, 2)], [(72, 2), (71, 1), (69, 2), (72, 1)],
    [(67, 1), (R, 1), (64, 1), (64, 2), (64, 1)], [(64, 2), (64, 1), (64, 2), (64, 1)],
    [(64, 2), (64, 1), (64, 2), (64, 1)], [(64, 2), (64, 1), (64, 2), (64, 1)], [(72, 6)],
    [(74, 2), (72, 1), (69, 2), (72, 1)], [(67, 1), (R, 1), (64, 1), (64, 2), (65, 1)],
    [(67, 2), (65, 1), (64, 2), (62, 1)], [(60, 1), (R, 4), (67, 1)],
]
REFRAIN_CH = ["G7"] * 14 + ["C"] * 2 + ["E7"] * 2 + ["Am"] * 2 + ["E7"] * 2 + ["Am"] * 2 + ["F"] * 2 + ["C"] * 2 + \
    ["G7"] * 2 + ["C"] * 2                       # two chords per bar (one per dotted quarter)
# The verse ("Aieressera, Nanninè, me ne sagliette"), 9 bars, sung twice.
VERSE = [
    [(72, 8)], [(72, 1), (71, 2), (71, 1)], [(67, 2), (67, 1), (69, 2), (69, 1)], [(64, 3), (64, 5)],
    [(64, 1), (62, 2), (60, 1)], [(60, 7)], [(R, 1), (64, 1), (62, 2), (60, 1)], [(60, 7)], [(R, 4), (67, 1)],
]
VERSE_CH = ["C"] * 8 + ["C", "G7"] + ["C"] * 2 + ["C", "G7"] + ["C"] * 4
VERSE2_END = [(R, 1), (64, 1), (65, 1), (67, 1), (69, 1)]   # a run up into the refrain
VOICING = {"C": [60, 64, 67], "G7": [59, 62, 65], "E7": [59, 62, 68], "Am": [60, 64, 69], "F": [60, 65, 69]}
ROOT = {"C": (36, 43), "G7": (43, 38), "E7": (40, 47), "Am": (45, 40), "F": (41, 36)}   # (root, fifth)


def flat(bars):
    """[(midi or None, eighths)] for a list of bars (a bar's list may spill over: ties are written as one note)."""
    out = []
    for b in bars:
        out += b
    return out


def mandolin(m, dur, vel=1.0, seed=0):
    """One pick on a pair of mandolin strings: bright harmonics that die away fast, a little pick noise."""
    f = hz(m)
    t = tt(dur + 0.06)
    x = np.zeros_like(t)
    rng = np.random.default_rng(seed)
    for det in (0.9986, 1.0014):
        for k in range(1, 12):
            fk = f * k * det * (1 + 0.0003 * k * k)
            if fk > SR / 2.4:
                break
            a = abs(math.sin(math.pi * k * 0.19)) / k ** 0.9
            x += a * np.sin(2 * np.pi * fk * t + rng.uniform(0, 6.28)) * np.exp(-t * (3.5 + 2.2 * k))
    x *= np.minimum(1, t / 0.0015)
    x[t > dur] *= np.exp(-(t[t > dur] - dur) * 60)
    n = mv.highpass(rng.standard_normal(len(t)), 2500) * np.exp(-t * 400) * 0.25
    x = x / (np.abs(x).max() + 1e-9) + n
    return x * vel


def reed(m, dur, vel=1.0, stab=False):
    """An accordion note: two musette-tuned reeds (sawtooth), band-limited."""
    f = hz(m)
    t = tt(dur + 0.04)
    x = np.zeros_like(t)
    for det, g in ((0.9965, 0.5), (1.0035, 0.5), (0.5, 0.25)):
        for k in range(1, 16):
            fk = f * det * k
            if fk > 4500:
                break
            x += g * np.sin(2 * np.pi * fk * t + k) / k
    if stab:
        env = np.minimum(1, t / 0.008) * np.exp(-t * 9)
    else:
        env = np.minimum(1, t / 0.03) * (0.9 + 0.1 * np.sin(2 * np.pi * 5 * t))
    env = env * np.minimum(1, np.maximum(0, dur + 0.04 - t) / 0.04)
    return x * env * vel


def tuba(m, dur=0.24, vel=1.0):
    f = hz(m)
    t = tt(dur)
    x = np.sin(2 * np.pi * f * t) + 0.55 * np.sin(4 * np.pi * f * t) + 0.25 * np.sin(6 * np.pi * f * t) + \
        0.1 * np.sin(8 * np.pi * f * t)
    env = np.minimum(1, t / 0.012) * np.exp(-t * 6) * np.minimum(1, (dur - t) / 0.03)
    return x * env * vel


def tambourine(seed, vel=1.0):
    r = np.random.default_rng(seed)
    t = tt(0.16)
    x = np.zeros_like(t)
    for d in (0.0, 0.006 + r.uniform(0, 0.004), 0.015 + r.uniform(0, 0.006)):
        tj = np.maximum(t - d, 0)
        on = t >= d
        for f in (5300, 6900, 8200, 9700, 11300):
            x += on * np.sin(2 * np.pi * f * r.uniform(0.97, 1.03) * tj + r.uniform(0, 6)) * np.exp(-tj * 55) * 0.18
    x += mv.highpass(r.standard_normal(len(t)), 6000) * np.exp(-t * 38) * 0.45
    x += np.sin(2 * np.pi * 190 * t) * np.exp(-t * 60) * 0.25           # the skin
    return x * vel


def castanet(seed=0):
    r = np.random.default_rng(seed)
    t = tt(0.04)
    n = r.standard_normal(len(t))
    x = (mv.lowpass(n, 4200) - mv.lowpass(n, 1600)) * np.exp(-t * 180) + 0.5 * np.sin(2 * np.pi * 2900 * t) * \
        np.exp(-t * 220)
    return x


def make_funiculi(total):
    """`total` seconds of the arrangement (50 bars = 100 beats); it ends on a final chord."""
    n = int(total * SR) + 2 * SR
    mel, acc, low, perc = (np.zeros(n) for _ in range(4))
    tam = [tambourine(s) for s in range(6)]
    kick = xm.kick()
    sections = []                                            # (start bar, notes, chords per half bar, part)
    v2 = [list(b) for b in VERSE]
    v2[-1] = list(VERSE2_END)
    sections.append((0, flat(REFRAIN), REFRAIN_CH, "refrain1"))
    sections.append((16, flat(VERSE), VERSE_CH, "verse"))
    sections.append((25, flat(v2), VERSE_CH, "verse"))
    ref2 = [list(b) for b in REFRAIN]
    ref2[-1] = [(60, 6)]
    sections.append((34, flat(ref2), REFRAIN_CH, "refrain2"))
    seed = 0
    for bar0, notes, chords, part in sections:
        t = bar0 * BAR
        for m, ln in notes:                                  # the melody
            d = ln * E8
            if m is not None:
                seed += 1
                accent = 1.0 if int(round(t / E8)) % 3 == 0 else 0.82
                last = part == "refrain2" and abs(t + d - (bar0 + 16) * BAR) < 1e-6
                if ln >= 3 and not last:                     # mandolin tremolo on the long notes
                    k = 0
                    p = 0.0
                    while p < d - 0.02:
                        g = (0.95 if k == 0 else 0.62 + 0.12 * (k % 2)) * accent
                        add(mel, t + p, mandolin(m + 12, min(E8 / 2 + 0.03, d - p + 0.03), g, seed * 31 + k))
                        p += E8 / 2
                        k += 1
                else:
                    add(mel, t, mandolin(m + 12, d * 0.95, accent, seed))
                if part == "refrain2":                       # the accordion doubles the tune
                    add(acc, t, reed(m, d * 0.92, 0.55))
            t += d
        nb = len(chords) // 2
        for i, ch in enumerate(chords):                      # oom-pa-pa
            th = bar0 * BAR + i * BEAT
            if th >= total:
                break
            root, fifth = ROOT[ch]
            same_bar = chords[i - 1] == ch if i % 2 else False
            add(low, th, tuba(fifth if same_bar else root), 1.0)
            for j in (1, 2):
                for m in VOICING[ch]:
                    add(acc, th + j * E8, reed(m, E8 * 0.6, 0.32 if j == 1 else 0.26, stab=True))
            for j in range(3):                               # tambourine on every eighth, accents on the beat
                add(perc, th + j * E8, tam[(i * 3 + j) % 6], 0.9 if j == 0 else 0.45)
            if part != "verse" or i % 2 == 0:               # the verse is a little lighter
                add(perc, th, kick, 0.55 if part != "verse" else 0.4)
        for k in range(6):                                   # a castanet roll into the next section
            add(perc, (bar0 + nb) * BAR - (6 - k) * E8 / 2, castanet(k), 0.5 + 0.08 * k)
    end = 49 * BAR                                           # the final chord: strum, tremolo, tuba, roll
    for i, m in enumerate((60, 64, 67, 72, 76, 79)):
        add(mel, end + i * 0.018, mandolin(m + 12, 0.9, 0.7, 900 + i))
    for m in (48, 60, 64, 67, 72):
        add(acc, end, reed(m, 0.85, 0.5))
    add(low, end, tuba(36, 0.9), 1.2)
    add(perc, end, kick, 0.8)
    for k in range(10):
        add(perc, end + k * 0.045, tam[k % 6], 0.35 + 0.05 * k)
    # mix: a little room on the melody, the accordion softened
    room = np.zeros_like(mel)
    for dly, g in ((0.071, 0.22), (0.113, 0.16), (0.167, 0.1), (0.233, 0.06)):
        i = int(dly * SR)
        room[i:] += mel[:-i] * g
    acc = mv.lowpass(acc, 3800)
    low = mv.lowpass(low, 900)
    mix = 0.95 * (mel + room) + 0.5 * acc + 0.8 * low + 0.42 * perc
    mix = mix[:int(total * SR)]
    mix = np.tanh(1.2 * mix / (np.abs(mix).max() + 1e-9)) / np.tanh(1.2)
    fade = int(0.3 * SR)                                     # a soft tail so the loop point doesn't click
    mix[-fade:] *= np.linspace(1, 0, fade)
    return mix * 0.95


def main():
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 46.0
    x = make_funiculi(total)
    out = os.path.join(mv.CACHE_DIR, "tarantella_preview.wav")
    mv.write_wav(out, (np.clip(np.stack([x, x], 1), -1, 1) * 32767).astype(np.int16))
    print(out)


if __name__ == "__main__":
    main()
