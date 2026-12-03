#!/usr/bin/env python3
"""Soft romantic lo-fi piano for the story Shorts, synthesised note by note (an original piece).

70 BPM in F major, 16 bars of 4/4 (two bars per story scene, so every chord change lands on a scene cut):
solo piano arpeggios with the rain, a simple melody from scene 2, soft brushed lo-fi drums from scene 3, a
sad, sparse scene 6 (the drums drop out and the piano goes low), then a swell for scenes 7-8 (strings pad,
the melody an octave up, fuller chords) that resolves on a final Fmaj9 that rings out. Tape wobble, a little
vinyl crackle and a warm room.

    python3 romance_piano.py          # writes .cache/romance_piano_preview.wav
"""

import math
import os
import sys

import numpy as np

import make_video as mv
from christmas_music import add, hz, tt

SR = mv.SR
BPM = 70
BEAT = 60 / BPM
BAR = 4 * BEAT
SCENE = 2 * BAR                       # one story scene = two bars = 6.857 s

# (bass, right-hand voicing) as MIDI notes
CHORD = {"F": (41, [57, 60, 64, 67]), "Am": (45, [55, 60, 64, 67]), "Dm": (38, [57, 60, 65, 69]),
         "Bb": (46, [57, 62, 65, 69]), "Gm": (43, [58, 62, 65, 69]), "C7": (48, [58, 60, 65, 67]),
         "C": (48, [55, 60, 64, 69]), "F9": (41, [57, 60, 64, 67, 72])}
# one entry per bar: chords (one per bar, or two = two beats each)
BARS = [["F"], ["Am"],            # scene 1  solo piano, rain
        ["Dm"], ["Bb"],           # scene 2  the melody comes in
        ["F"], ["Am"],            # scene 3  soft drums
        ["Dm"], ["Gm", "C7"],     # scene 4
        ["F"], ["Am"],            # scene 5
        ["Dm"], ["Dm"],           # scene 6  sad: no drums, low and sparse
        ["Bb"], ["C"],            # scene 7  the build
        ["Gm", "C7"], ["F9"]]     # scene 8  resolves and rings
MELODY = {  # bar: [(beat, midi, beats)]
    2: [(0, 69, 1.5), (1.5, 72, 0.5), (2, 74, 1), (3, 72, 1)],
    3: [(0, 70, 1.5), (1.5, 69, 0.5), (2, 65, 2)],
    4: [(0, 69, 1), (1, 72, 1), (2, 76, 1.5), (3.5, 74, 0.5)],
    5: [(0, 72, 2), (2, 69, 1), (3, 67, 1)],
    6: [(0, 69, 1.5), (1.5, 72, 0.5), (2, 74, 1), (3, 77, 1)],
    7: [(0, 74, 1.5), (1.5, 72, 0.5), (2, 70, 1), (3, 67, 1)],
    8: [(0, 69, 1), (1, 72, 1), (2, 76, 1), (3, 79, 1)],
    9: [(0, 76, 2), (2, 72, 2)],
    10: [(0, 74, 4)],
    11: [(2, 69, 2)],
    12: [(0, 77, 1.5), (1.5, 76, 0.5), (2, 74, 1), (3, 72, 1)],
    13: [(0, 76, 1.5), (1.5, 74, 0.5), (2, 72, 1), (3, 79, 1)],
    14: [(0, 81, 1.5), (1.5, 79, 0.5), (2, 77, 1), (3, 76, 1)],
    15: [(0, 81, 4)],
}
SAD, BUILD, LAST = (10, 11), (12, 13, 14), 15
DRUMS = set(range(4, 10)) | {12, 13, 14}


def piano(m, vel=0.6, ring=3.0):
    """A soft felt piano note: slightly inharmonic partials on two detuned strings, a felt hammer thump."""
    f = hz(m)
    t = tt(ring)
    out = np.zeros_like(t)
    base = 0.8 + 0.6 * (f / 261.6)
    for n in range(1, 9):
        fn = n * f * math.sqrt(1 + 0.0004 * n * n)
        if fn > 7000:
            break
        amp = (1 / n ** 1.5) * (0.4 + 0.4 * vel) ** (n - 1)
        dn = base * (0.55 + 0.4 * n)
        e = 0.5 * np.exp(-t * dn * 2.2) + 0.5 * np.exp(-t * dn * 0.38)
        out += amp * 0.5 * (np.sin(2 * np.pi * fn * t) + np.sin(2 * np.pi * fn * 1.0009 * t + n)) * e
    out *= np.minimum(1, t / 0.006)
    k = int(0.025 * SR)
    out[:k] += mv.lowpass(np.random.default_rng(m).standard_normal(k), 900) * 0.04 * np.linspace(1, 0, k)
    fade = int(0.25 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out * vel


def strings(m, dur, vel=0.3):
    """A slow-attack string pad (detuned saws, softened)."""
    f = hz(m)
    t = tt(dur + 0.8)
    x = np.zeros_like(t)
    for det in (0.996, 1.0, 1.004):
        for k in range(1, 10):
            if f * k * det > 5000:
                break
            x += np.sin(2 * np.pi * f * det * k * t + k * det * 7) / k
    env = np.minimum(1, t / 1.2) * np.where(t < dur, 1.0, np.exp(-(t - dur) * 4))
    return x * env * vel / 3


def kick():
    t = tt(0.35)
    return np.sin(2 * np.pi * (52 + 50 * np.exp(-t * 35)) * t) * np.exp(-t * 11)


def brush(seed):
    r = np.random.default_rng(seed)
    t = tt(0.32)
    n = mv.lowpass(r.standard_normal(len(t)), 5000) - mv.lowpass(r.standard_normal(len(t)), 700) * 0.3
    return n * np.exp(-t * 13) * 0.6


def shaker(seed):
    r = np.random.default_rng(seed)
    t = tt(0.07)
    return mv.highpass(r.standard_normal(len(t)), 6000) * np.exp(-t * 70) * 0.5


def room(x, secs=2.4, wet=0.22, seed=5):
    from scipy.signal import fftconvolve
    r = np.random.default_rng(seed)
    t = tt(secs)
    ir = r.standard_normal(len(t)) * np.exp(-t * 3.2)
    ir = mv.lowpass(ir, 3500)
    ir[: int(0.012 * SR)] = 0
    y = fftconvolve(x, ir)[: len(x)]
    y *= np.abs(x).max() / (np.abs(y).max() + 1e-9)
    return x * (1 - wet) + y * wet * 1.6


def wobble(x, depth=0.0012, rate=0.55):
    """Tape wow: read the signal through a slowly wavering delay."""
    n = np.arange(len(x))
    d = (0.004 + depth * np.sin(2 * np.pi * rate * n / SR) + 0.0004 * np.sin(2 * np.pi * 3.1 * n / SR)) * SR
    return np.interp(n - d, n, x, left=0.0)


def crackle(n, seed=11):
    r = np.random.default_rng(seed)
    out = mv.lowpass(r.standard_normal(n), 3000) * 0.012
    for i in r.integers(0, n - 200, size=n // SR * 9):
        out[i:i + 40] += r.uniform(-1, 1) * np.exp(-np.arange(40) / 6) * r.uniform(0.05, 0.25)
    return out


def make_romance(total):
    """`total` seconds of music; the piece is 16 bars (54.9 s) and the last chord rings to the end."""
    n = int(total * SR) + 4 * SR
    pno, mel, pad, drm = (np.zeros(n) for _ in range(4))
    for b, chords in enumerate(BARS):
        t0 = b * BAR
        sad, build, last = b in SAD, b in BUILD, b == LAST
        per = 4 / len(chords)
        for ci, name in enumerate(chords):
            bass, rh = CHORD[name]
            tc = t0 + ci * per * BEAT
            if last:                                         # the final chord, rolled, ringing
                add(pno, tc, piano(bass, 0.55, 6.0))
                add(pno, tc, piano(bass + 12, 0.4, 6.0))
                for k, m in enumerate(rh + [rh[-1] + 4]):
                    add(pno, tc + 0.05 + k * 0.07, piano(m, 0.42, 6.0))
                for m in (bass + 12, rh[1], rh[2] + 12):
                    add(pad, tc, strings(m, 3.0, 0.32))
                continue
            add(pno, tc, piano(bass, 0.42 if sad else 0.5, 3.5))
            if sad:                                          # just two soft, low block chords
                for k in range(0, int(per), 2):
                    for m in rh:
                        add(pno, tc + k * BEAT, piano(m - 12 if m > 62 else m, 0.26, 3.0))
                for m in (bass + 12, rh[1]):
                    add(pad, tc, strings(m, per * BEAT, 0.12))
                continue
            steps = int(per * 2)                             # eighth-note arpeggio
            pat = [0, 1, 2, 3, 2, 1, 2, 3]
            for s in range(steps):
                m = rh[pat[s % 8] % len(rh)]
                swing = 0.06 * BEAT if s % 2 else 0.0
                v = (0.34 if s % 2 == 0 else 0.26) * (1.15 if build else 1.0)
                add(pno, tc + s * BEAT / 2 + swing, piano(m, v, 2.2))
            if build:                                        # fuller: block chord an octave up, strings
                for m in rh:
                    add(pno, tc, piano(m + 12, 0.18, 2.5))
                for m in (bass + 12, rh[0], rh[2]):
                    add(pad, tc, strings(m, per * BEAT, 0.16 + 0.07 * BUILD.index(b)))
        for beat, m, ln in MELODY.get(b, []):                # the melody
            v = 0.5 if not sad else 0.32
            if b in BUILD or last:
                add(mel, t0 + beat * BEAT, piano(m + 12, 0.22, 3.0))      # doubled an octave up
                v = 0.55
            add(mel, t0 + beat * BEAT, piano(m, v, max(2.0, ln * BEAT + 1.2)))
        if b in DRUMS:                                       # soft brushed lo-fi kit
            g = 1.0 if b not in BUILD else 1.2
            for k in range(4):
                tb = t0 + k * BEAT
                if k in (0, 2):
                    add(drm, tb, kick(), 0.5 * g)
                else:
                    add(drm, tb, brush(b * 4 + k), 0.32 * g)
                if k == 1 and b % 2:
                    add(drm, tb + BEAT / 2 + 0.06 * BEAT, kick(), 0.3 * g)
                for h in range(2):
                    add(drm, tb + h * BEAT / 2 + (0.06 * BEAT if h else 0), shaker(b * 8 + k * 2 + h), 0.16 * g)
    keys = wobble(mv.lowpass(pno + 0.9 * mel, 5200))
    mix = room(0.85 * keys + 0.6 * mv.lowpass(pad, 3000)) + 0.55 * mv.lowpass(drm, 7000)
    mix = mix[: int(total * SR)]
    mix = mix / (np.abs(mix).max() + 1e-9)
    mix += crackle(len(mix))
    mix = np.tanh(1.1 * mix) / np.tanh(1.1)
    fade = int(min(2.0, total * 0.05) * SR)
    mix[-fade:] *= np.linspace(1, 0, fade) ** 1.5
    return mix * 0.9


def main():
    total = float(sys.argv[1]) if len(sys.argv) > 1 else 16 * BAR
    x = make_romance(total)
    out = os.path.join(mv.CACHE_DIR, "romance_piano_preview.wav")
    os.makedirs(mv.CACHE_DIR, exist_ok=True)
    mv.write_wav(out, (np.clip(np.stack([x, x], 1), -1, 1) * 32767).astype(np.int16))
    print(out)


if __name__ == "__main__":
    main()
