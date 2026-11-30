#!/usr/bin/env python3
"""Original music for the walkthrough film, made in code (so it is royalty-free): 80 bpm, 3 s bars.

    python3 tools/film_music.py OUT.wav [--bars 30] [--lift 22] [--swell 28]

Built on the studio's tools/bed.py: warm detuned-sine pad chords (D major: Dmaj9, Bm9, Gmaj9, A6/9, two bars
each), plus a soft felt-piano arpeggio on eighth notes and a low pluck on each bar. --lift BAR brings the
arpeggio up for the plan-view section; --swell BAR lifts the whole mix for the end card. Peak -6 dBFS; the final
mix is loudness-normalised afterwards (-14 LUFS).
"""
import argparse

import numpy as np
import soundfile as sf

SR = 48000
BPM = 80
BAR = 4 * 60 / BPM
CHORDS = [[50, 57, 61, 64, 66], [47, 54, 57, 61, 62], [43, 50, 54, 57, 62], [45, 52, 54, 59, 61]]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def piano(f, dur, vel):
    """A soft felt-piano-like note: a few decaying harmonics with a quick attack."""
    t = np.arange(int(dur * SR)) / SR
    env = np.minimum(1, t / 0.008) * np.exp(-t / 0.9)
    s = sum(a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * h * 0.6) for h, a in ((1, 1.0), (2, 0.35), (3, 0.12), (4, 0.05)))
    return vel * env * s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--bars", type=int, default=30)
    ap.add_argument("--lift", type=float, default=22)
    ap.add_argument("--swell", type=float, default=28)
    a = ap.parse_args()
    dur = a.bars * BAR + 2.0
    n = int(dur * SR)
    t = np.arange(n) / SR
    pad = np.zeros(n)
    arp = np.zeros(n)
    low = np.zeros(n)
    rng = np.random.default_rng(7)
    for b in range(a.bars + 1):
        notes = CHORDS[(b // 2) % 4]
        start = b * BAR
        if b % 2 == 0:   # a pad chord every two bars, with a tail
            i0, i1 = int(start * SR), min(n, int((start + 2 * BAR + 1.5) * SR))
            tt = t[i0:i1] - start
            env = np.minimum(1, tt / 1.2) * np.exp(-np.maximum(0, tt - 2 * BAR) / 0.6)
            s = np.zeros_like(tt)
            for m in notes:
                for d in (-0.15, 0.15):
                    s += np.sin(2 * np.pi * hz(m) * (1 + d / 100) * tt + m)
            pad[i0:i1] += s * env / len(notes)
        # low pluck on the bar
        j0 = int(start * SR)
        if j0 < n:
            pt = np.arange(min(n - j0, int(1.8 * SR))) / SR
            low[j0:j0 + len(pt)] += 0.35 * np.sin(2 * np.pi * hz(notes[0] - 12) * pt) * np.exp(-pt / 0.5)
        # arpeggio: eighth notes up and down the chord, an octave up, from bar 1 on
        if 1 <= b < a.bars:
            seq = [notes[1], notes[2], notes[3], notes[4], notes[3], notes[2], notes[1], notes[2]]
            for k, m in enumerate(seq):
                s0 = start + k * BAR / 8
                v = 0.22 + 0.04 * rng.random()
                note = piano(hz(m + 12), 1.6, v)
                k0 = int(s0 * SR)
                k1 = min(n, k0 + len(note))
                arp[k0:k1] += note[: k1 - k0]
    lift = np.where(t < a.lift * BAR, 0.55, 0.55 + 0.45 * np.minimum(1, (t - a.lift * BAR) / BAR))
    mix = pad * 0.9 + low + arp * lift
    # gentle low-pass and fades
    alpha = 1 - np.exp(-2 * np.pi * 3200 / SR)
    y = np.zeros(n)
    acc = 0.0
    for i in range(n):
        acc += alpha * (mix[i] - acc)
        y[i] = acc
    y *= np.minimum(1, t / 1.5) * np.minimum(1, np.maximum(0, (dur - t) / 2.5))
    y *= np.where(t < a.swell * BAR, 1.0, 1.0 + 0.6 * np.minimum(1, (t - a.swell * BAR) / 1.0))
    # stereo: pad wide, arpeggio slightly off-centre
    L = y * 0.95 + arp * lift * 0.04
    R = y * 0.95 - arp * lift * 0.04
    st = np.stack([L, R], axis=1)
    st = st / np.max(np.abs(st)) * 10 ** (-6 / 20)
    sf.write(a.out, st.astype(np.float32), SR, subtype="PCM_24")
    print(f"music {dur:.1f} s ({a.bars} bars at {BPM} bpm) -> {a.out}")


if __name__ == "__main__":
    main()
