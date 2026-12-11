#!/usr/bin/env python3
"""
Cozy Arcade SFX -- 24 procedural game UI/arcade sounds, generated from scratch.

Zero samples. Zero downloads. Every waveform in wavs/ is computed by this file
from maths only (numpy + stdlib), so the pack has no licence ambiguity.

Usage
-----
    python3 generate.py                     # write wavs/*.wav + print metrics
    python3 generate.py --out DIR           # write elsewhere (determinism checks)
    python3 generate.py --format markdown   # print the README parameter table
    python3 generate.py --embed             # re-embed WAVs as base64 in index.html

Output format: 44100 Hz, mono, 16-bit PCM WAV, peak normalised to -1 dBFS.

Determinism
-----------
Every random value comes from numpy.random.default_rng(SEED + 101 * i), where i
is the index of the sound in SOUNDS. No wall clock, no unordered iteration, no
threads. Two runs into two directories compare byte-for-byte identical.

The README table is printed by this file from the same dictionaries the synthesis
code reads, so documented parameters cannot drift away from the audio.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import re
import sys
import wave

import numpy as np

SR = 44100                 # sample rate, Hz
SEED = 20261211            # master seed
PEAK_DBFS = -1.0           # normalisation target
FADE_IN = 0.004            # seconds, click guard at the head (spec: 2-5 ms)
FADE_OUT = 0.045           # seconds, click guard at the tail
PARTIAL_CAP = 0.44         # no partial past 44% of the sample rate (88% of Nyquist)
TARGET_RMS_DB = -15.0      # reference loudness for the suggested mix levels
GAIN_MIN_DB = -9.0
GAIN_MAX_DB = 6.0

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def _n(dur: float) -> int:
    """Samples for a duration in seconds."""
    return int(round(dur * SR))


def _db(db: float) -> float:
    return 10.0 ** (db / 20.0)


def ramp_in(n: int, power: float = 2.0) -> np.ndarray:
    """0 -> 1 start, used for attacks."""
    t = np.arange(n, dtype=np.float64) / max(n - 1, 1)
    return t ** power


def smoothstep(a: np.ndarray) -> np.ndarray:
    return a * a * (3.0 - 2.0 * a)


def head(base: np.ndarray, sig: np.ndarray, gain: float = 1.0) -> np.ndarray:
    """Overlay a short transient onto the start of a longer signal."""
    y = np.array(base, dtype=np.float64, copy=True)
    k = min(len(y), len(sig))
    y[:k] += sig[:k] * gain
    return y


def fade(x: np.ndarray, fin: float = FADE_IN, fout: float = FADE_OUT) -> np.ndarray:
    """Smoothstep fades so sample 0 and the last sample land on (near) zero."""
    y = np.array(x, dtype=np.float64, copy=True)
    n = len(y)
    a = min(_n(fin), n // 3)
    if a > 1:
        y[:a] *= smoothstep(np.arange(a, dtype=np.float64) / a)
    b = min(_n(fout), n - a)
    if b > 1:
        s = 1.0 - np.arange(b, dtype=np.float64) / b
        y[n - b:] *= s * s * (3.0 - 2.0 * s)
    return y


# --------------------------------------------------------------------------
# voices
# --------------------------------------------------------------------------


def tone(f0: float, dur: float, *, harmonics: int = 1, decay: float = 0.08,
         f1: float | None = None, vibrato: tuple | None = None,
         voice: str = 'sine', tilt: float = 1.0, atk: float = 0.002) -> np.ndarray:
    """Additive oscillator with optional glide, vibrato and harmonic tilt.

    voice  : sine | saw | square | triangle, built from partials
    f1     : target frequency of an exponential glide
    tilt   : partial k amplitude rolloff (k ** -tilt)
    """
    n = _n(dur)
    kmax = max(1, min(harmonics, int(PARTIAL_CAP * SR / max(f0, 1.0))))
    t = np.arange(n, dtype=np.float64) / SR

    if f1 is None:
        freq = np.full(n, float(f0))
    else:
        g = np.linspace(0.0, 1.0, n)
        freq = float(f0) * (float(f1) / float(f0)) ** g

    ph = 2.0 * np.pi * np.cumsum(freq) / SR
    if vibrato is not None:
        rate, depth_hz = vibrato
        ph = ph + (2.0 * np.pi * depth_hz / rate) * np.sin(2.0 * np.pi * rate * t)

    out = np.zeros(n)
    for k in range(1, kmax + 1):
        if voice in ('square', 'triangle') and k % 2 == 0:
            continue
        if voice == 'triangle':
            amp = ((-1.0) ** ((k - 1) // 2)) / (k * k)
        elif voice in ('saw', 'square'):
            amp = 1.0 / (k ** tilt)
        elif voice == 'sine':
            amp = 1.0 if k == 1 else 0.5 * (1.0 / (k ** tilt))
        else:
            amp = 1.0 / (k ** tilt)
        out += amp * np.sin(k * ph)

    env = np.exp(-t / max(decay, 1e-4))
    na = max(1, _n(atk))
    env[:na] *= ramp_in(na, 1.6)
    return out * env


def bell_tone(f0: float, dur: float, ratios, amps, taus, *, atk: float = 0.001) -> np.ndarray:
    """Inharmonic partial stack -- the metal / ceramic / glass voice."""
    n = _n(dur)
    out = np.zeros(n)
    na = max(1, _n(atk))
    ramp = np.ones(n)
    ramp[:na] = ramp_in(na, 1.4)
    tt = np.arange(n, dtype=np.float64) / SR
    for r, a, tau in zip(ratios, amps, taus):
        f = f0 * r
        if f >= PARTIAL_CAP * SR:
            continue
        out += a * np.sin(2.0 * np.pi * f * tt) * np.exp(-tt / max(tau, 1e-4))
    return out * ramp


def fm_bell(f0: float, dur: float, ratio: float, idx0: float, idx1: float,
            decay: float) -> np.ndarray:
    """2-operator FM with a decaying modulation index. Bells, clangs, blips."""
    n = _n(dur)
    t = np.arange(n, dtype=np.float64) / SR
    idx = idx0 * (idx1 / idx0) ** np.linspace(0.0, 1.0, n)
    return np.sin(2.0 * np.pi * f0 * t + idx * np.sin(2.0 * np.pi * f0 * ratio * t)) \
        * np.exp(-t / max(decay, 1e-4))


def noise(n: int, rng: np.random.Generator, colour: str = 'white') -> np.ndarray:
    """white = flat, pink = ~-3 dB/oct, brown = integrated."""
    x = rng.standard_normal(n) * 0.5
    if colour == 'pink':
        b0 = b1 = b2 = 0.0
        y = np.empty(n)
        for i in range(n):
            w = x[i]
            b0 = 0.99765 * b0 + w * 0.0990460
            b1 = 0.96300 * b1 + w * 0.2965164
            b2 = 0.57000 * b2 + w * 1.0526913
            y[i] = (b0 + b1 + b2 + w * 0.1848) * 0.32
        return y
    if colour == 'brown':
        return np.cumsum(x) / max(math.sqrt(n), 1.0)
    return x


def biq(x: np.ndarray, f, q: float = 1.0, kind: str = 'lp') -> np.ndarray:
    """RBJ biquad whose cutoff is re-evaluated per sample, so sweeps are smooth.

    `f` may be a scalar Hz or an array / any-length sweep curve (resampled).
    """
    n = len(x)
    fr = np.asarray(f, dtype=np.float64)
    if fr.ndim == 0:
        fr = np.full(n, float(fr))
    elif len(fr) != n:
        fr = np.interp(np.linspace(0.0, 1.0, n), np.linspace(0.0, 1.0, len(fr)), fr)
    fr = np.clip(fr, 24.0, PARTIAL_CAP * SR)
    w0 = 2.0 * np.pi * fr / SR
    cw, sw = np.cos(w0), np.sin(w0)
    al = sw / (2.0 * max(q, 0.05))
    a0 = 1.0 + al
    if kind == 'lp':
        bb0 = (1.0 - cw) * 0.5
        bb1 = 1.0 - cw
        bb2 = bb0
    elif kind == 'hp':
        bb0 = (1.0 + cw) * 0.5
        bb1 = -(1.0 + cw)
        bb2 = bb0
    else:
        bb0 = sw * 0.5
        bb1 = np.zeros(n)
        bb2 = -sw * 0.5
    B0 = np.asarray(bb0 / a0)
    B1 = np.asarray(bb1 / a0)
    B2 = np.asarray(bb2 / a0)
    A1 = np.asarray(-2.0 * cw / a0)
    A2 = np.asarray((1.0 - al) / a0)

    y = np.empty(n)
    z1 = z2 = 0.0
    xs = x.astype(np.float64, copy=False)
    for i in range(n):
        v = xs[i]
        o = B0[i] * v + z1
        z1 = B1[i] * v - A1[i] * o + z2
        z2 = B2[i] * v - A2[i] * o
        y[i] = o
    return y


def dc_block(x: np.ndarray, f: float = 30.0) -> np.ndarray:
    """One 30 Hz high pass; keeps noise bursts from biasing the peak normaliser."""
    return biq(x, f, 0.707, 'hp')


def reverb(x: np.ndarray, mix: float, decay: float,
           combs=(537, 691, 877, 1031), allpass=(225, 409)) -> np.ndarray:
    """Schroeder plate: 4 serial comb filters into 2 serial allpasses.

    Integer-sample delays, no FFT, no impulse response file.
    """
    n = len(x)
    wet = np.array(x, dtype=np.float64, copy=True)
    for j, dl in enumerate(combs):
        if dl >= n:
            continue
        g = decay * (0.97 ** j)
        y = np.empty(n)
        z = np.zeros(dl)
        for i in range(n):
            v = wet[i] + g * z[i % dl]
            z[i % dl] = v
            y[i] = v
        wet = y
    for dl in allpass:
        if dl >= n:
            continue
        g = 0.55
        y = np.empty(n)
        zin = np.zeros(dl)
        zout = np.zeros(dl)
        for i in range(n):
            v = wet[i]
            fout = -g * v + zin[i % dl] + g * zout[i % dl]
            zin[i % dl] = v
            zout[i % dl] = fout
            y[i] = fout
        wet = y
    wet_pk = float(np.max(np.abs(wet)))
    x_pk = float(np.max(np.abs(x)))
    if wet_pk > 1e-12:
        wet = wet * (x_pk / wet_pk)
    return x * (1.0 - mix) + wet * mix


def pluck_hit(f0: float, dur: float, rng: np.random.Generator, *,
              noise_bw: float = 3000.0, noise_ms: float = 0.010,
              harmonics: int = 6, decay: float = 0.06, voice: str = 'sine') -> np.ndarray:
    """Body tone plus a tiny filtered noise transient: a generic 'object' hit."""
    body = tone(f0, dur, harmonics=harmonics, decay=decay, voice=voice)
    nn = max(1, _n(noise_ms))
    tick = biq(noise(nn, rng), noise_bw, 1.2, 'bp')
    out = body.copy()
    out[:nn] += tick * 0.6
    return out


def sched(dur: float, events) -> np.ndarray:
    """Mix (start_seconds, signal) pairs into a fixed-length buffer."""
    buf = np.zeros(_n(dur))
    for at, sig in events:
        i = _n(at)
        if i >= len(buf) or len(sig) == 0:
            continue
        take = min(len(sig), len(buf) - i)
        buf[i:i + take] += sig[:take]
    return buf


# --------------------------------------------------------------------------
# the 24 sounds
# --------------------------------------------------------------------------
# Each builder returns (signal, params). params feeds the README table directly.
# 'reverb' is (wet_mix, comb_feedback) or None -- and render() actually applies it.


def s_click(d, rng):
    body = tone(1750, d, harmonics=3, decay=0.016, f1=1180)
    low = tone(560, d, harmonics=2, decay=0.020) * 0.55
    tick = biq(noise(_n(0.012), rng), 2900, 1.4, 'bp') * 0.7
    x = body + low[:len(body)]
    x[:len(tick)] += tick
    return x, {'sources': '2 sine glides + BP noise tick',
               'pitch': '1750->1180 Hz, 560 Hz sub', 'env': 'exp tau 16 ms / 20 ms',
               'filter': 'noise BP 2.9 kHz Q 1.4', 'reverb': None}


def s_coin(d, rng):
    a = bell_tone(1046.0, 0.09, [1.0, 2.76, 5.40], [1.0, 0.42, 0.18], [0.030, 0.014, 0.007])
    b = bell_tone(1568.0, 0.17, [1.0, 2.76, 5.40], [0.9, 0.38, 0.16], [0.070, 0.030, 0.014])
    ping = fm_bell(1568.0, 0.16, 2.0, 3.2, 0.4, 0.055) * 0.5
    pick = biq(noise(_n(0.014), rng), 4200, 1.6, 'bp') * 0.35
    a = head(a, pick)
    return sched(d, [(0.0, a), (0.062, head(b, ping))]), {
        'sources': '2 inharmonic bell stacks + FM ping + pick noise',
        'pitch': 'C6 1046 Hz, then G6 1568 Hz at 62 ms',
        'env': 'exp tau 30 ms, then 70 ms',
        'filter': 'noise BP 4.2 kHz Q 1.6', 'reverb': (0.10, 0.55)}


def s_pop(d, rng):
    gl = tone(240, d, harmonics=2, decay=0.045, f1=980, atk=0.004)
    body = tone(880, d * 0.6, harmonics=2, decay=0.030, f1=520) * 0.7
    lips = biq(noise(_n(0.030), rng), 1600, 1.1, 'lp') * 0.45
    x = head(gl, body)
    x[:len(lips)] += lips
    return x, {'sources': 'gliding sine (240->980 Hz) + falling sine + LP noise lips',
               'pitch': '240->980 Hz up, 880->520 Hz down', 'env': 'exp tau 45 ms / 30 ms',
               'filter': 'noise LP 1.6 kHz Q 1.1', 'reverb': None}


def s_error(d, rng):
    a = tone(196, 0.10, harmonics=9, decay=0.055, voice='square', tilt=0.65)
    b = tone(185, 0.13, harmonics=9, decay=0.060, voice='square', tilt=0.65, f1=170)
    buzz = biq(noise(_n(0.05), rng), 900, 1.0, 'bp') * 0.18
    a = head(a, buzz)
    x = sched(d, [(0.0, a), (0.115, b)])
    x = biq(x, 1500, 0.8, 'lp')
    return x, {'sources': '2 detuned 9-partial square stacks',
               'pitch': 'G3 196 Hz, then 185->170 Hz (flat minor 2nd)',
               'env': 'exp tau 55 ms, 115 ms gap',
               'filter': 'noise BP 900 Hz, master LP 1.5 kHz Q 0.8', 'reverb': None}


def s_power_up(d, rng):
    n = _n(d)
    tt = np.arange(n, dtype=np.float64) / SR
    body = tone(220, d, harmonics=10, decay=0.9, f1=880, voice='saw', tilt=0.8, atk=0.02)
    body = body * (1.0 + 0.35 * np.sin(2.0 * np.pi * 7.5 * tt))
    swell = biq(noise(n, rng, 'pink'), np.linspace(400, 6000, n), 1.1, 'bp')
    swell = swell / max(float(np.max(np.abs(swell))), 1e-9) * (np.linspace(0, 1, n) ** 3.0) * 0.5
    spark = bell_tone(1760, 0.20, [1.0, 1.5, 2.0, 3.0], [0.7, 0.5, 0.4, 0.25],
                      [0.09, 0.07, 0.06, 0.04])
    x = sched(d, [(0.0, body * 0.85 + swell), (d - 0.20, spark)])
    return x, {'sources': 'rising 10-partial saw + pink-noise swell + top sparkle stack',
               'pitch': '220->880 Hz exponential glide, 7.5 Hz vibrato',
               'env': 'atk 20 ms, exp tau 900 ms, sparkle tau 90 ms',
               'filter': 'swell BP sweep 400 Hz->6 kHz Q 1.1', 'reverb': (0.12, 0.62)}


def s_combo(d, rng):
    notes = [523.25, 659.25, 783.99, 1046.5]
    ev = []
    for i, f in enumerate(notes):
        v = fm_bell(f, 0.14, 2.0, 2.0, 0.5, 0.040 + i * 0.004)
        v = head(v, tone(f * 2, 0.10, harmonics=2, decay=0.030) * 0.25)
        ev.append((i * 0.058, v))
    return sched(d, ev), {
        'sources': '4 FM blips (mod ratio 2.0) + octave sine',
        'pitch': 'C5 E5 G5 C6, 58 ms apart',
        'env': 'exp tau 40/44/48/52 ms, index 2.0->0.5',
        'filter': 'none', 'reverb': (0.16, 0.60)}


def s_whoosh(d, rng):
    n = _n(d)
    src = noise(n, rng)
    p = np.linspace(0.0, 1.0, n)
    up = 260.0 * (5200.0 / 260.0) ** np.minimum(p / 0.64, 1.0)
    down = 5200.0 * (300.0 / 5200.0) ** np.clip((p - 0.64) / 0.36, 0, 1)
    centre = np.where(p < 0.64, up, down)
    body = biq(src, centre, 0.9, 'bp')
    air = biq(src, np.linspace(1200, 9000, n), 0.7, 'hp') * 0.13
    env = np.sin(np.pi * p) ** 1.4
    x = biq((body + air) * env, np.linspace(6000, 1300, n), 0.7, 'lp')
    return x, {
        'sources': 'white noise through a swept BP + airy HP layer',
        'pitch': 'BP centre 260 Hz->5.2 kHz (0-64 %), then ->300 Hz',
        'env': 'sin^1.4 arc, 360 ms',
        'filter': 'BP Q 0.9, HP sweep 1.2->9 kHz Q 0.7, master LP 6->1.3 kHz',
        'reverb': (0.08, 0.45)}


def s_ui_hover(d, rng):
    n = _n(d)
    tt = np.arange(n, dtype=np.float64) / SR
    tick = biq(noise(n, rng), 5200, 2.2, 'hp') * np.exp(-tt / 0.006)
    soft = tone(2637, d, harmonics=1, decay=0.022) * 0.35
    x = biq(tick * 0.5 + soft, 6000, 0.7, 'lp')
    return x, {'sources': 'HP noise whisper + one soft high sine',
               'pitch': 'E7 2637 Hz', 'env': 'exp tau 6 ms / 22 ms',
               'filter': 'HP 5.2 kHz Q 2.2, master LP 6 kHz', 'reverb': None}


def s_level_up(d, rng):
    notes = [523.25, 659.25, 783.99, 1046.5, 1318.5]
    ev = []
    for i, f in enumerate(notes):
        v = tone(f, 0.26, harmonics=8, decay=0.085, voice='triangle', tilt=0.9)
        v = head(v, tone(f * 1.005, 0.20, harmonics=4, decay=0.060) * 0.30)
        ev.append((i * 0.095, v))
    hold = bell_tone(1046.5, 0.34, [1.0, 2.0, 3.02, 4.7], [0.5, 0.28, 0.16, 0.09],
                     [0.16, 0.10, 0.06, 0.035])
    ev.append((0.44, hold))
    return sched(d, ev), {
        'sources': '5-note triangle run + detuned doubling + inharmonic bell hold',
        'pitch': 'C5 E5 G5 C6 E6, 95 ms apart, bell on C6 at 440 ms',
        'env': 'exp tau 85 ms, bell tau 160 ms',
        'filter': 'none', 'reverb': (0.20, 0.68)}


def s_menu_open(d, rng):
    n = _n(d)
    p = np.linspace(0.0, 1.0, n)
    air = biq(noise(n, rng), np.linspace(700, 3400, n), 1.2, 'bp')
    air = air * (np.sin(np.pi * p) ** 1.2) * 0.55
    two = sched(d, [(0.030, tone(392, 0.14, harmonics=3, decay=0.05)),
                    (0.130, tone(523.25, 0.20, harmonics=3, decay=0.07))])
    knock = pluck_hit(190, 0.13, rng, noise_bw=1400, noise_ms=0.012,
                      harmonics=4, decay=0.045)
    x = sched(d, [(0.0, air + two), (d - 0.14, knock * 0.8)])
    return x, {'sources': 'BP noise swell + 2 soft tones + wooden knock',
               'pitch': 'G4->C5 (392->523 Hz), knock body 190 Hz',
               'env': 'sin^1.2 arc, exp tau 50/70/45 ms',
               'filter': 'noise BP sweep 700->3.4 kHz Q 1.2', 'reverb': (0.14, 0.58)}


def s_ticket(d, rng):
    n = _n(d)
    tt = np.arange(n, dtype=np.float64) / SR
    motor = tone(112, d, harmonics=6, decay=0.9, voice='saw', tilt=1.1)
    motor = motor * (0.55 + 0.45 * np.abs(np.sin(2.0 * np.pi * 24 * tt)))
    motor = biq(motor, 900, 0.9, 'lp') * 0.5
    ev = [(0.0, motor)]
    for i, g in enumerate([0.0, 0.048, 0.093, 0.136]):
        w = _n(0.011)
        clk = biq(noise(w, rng), 3400 + i * 350, 2.6, 'bp') * np.exp(-np.arange(w) / (0.0035 * SR))
        ev.append((g, clk * (0.9 - i * 0.12)))
    ev.append((0.170, bell_tone(2093, 0.14, [1.0, 2.42, 4.1], [0.6, 0.22, 0.12],
                               [0.055, 0.028, 0.015])))
    x = sched(d, ev)
    return x, {'sources': 'saw motor hum w/ 24 Hz tremolo + 4 BP ratchet clicks + ding',
               'pitch': 'motor 112 Hz, clicks BP 3.4/3.75/4.1/4.45 kHz, ding C7 2093 Hz',
               'env': 'click exp tau 3.5 ms, ding tau 55 ms',
               'filter': 'motor LP 900 Hz, clicks BP Q 2.6', 'reverb': (0.09, 0.50)}


def s_steam(d, rng):
    n = _n(d)
    p = np.linspace(0.0, 1.0, n)
    hiss = biq(noise(n, rng), np.linspace(1400, 3600, n), 0.6, 'hp')
    turb = biq(noise(_n(d * 1.4), rng), 9.0, 1.0, 'lp')[:n]
    turb = turb / max(float(np.max(np.abs(turb))), 1e-9)
    env = smoothstep(np.clip(p / 0.18, 0, 1)) * (1.0 - p) ** 1.15
    body = biq(noise(n, rng), 240, 0.8, 'lp') * 0.18 * env
    x = hiss * env * (0.72 + 0.28 * turb) + body
    x = biq(x, 8500, 0.8, 'lp')
    return x, {'sources': 'HP noise + 9 Hz turbulent AM + LP rumble layer',
               'pitch': 'HP sweep 1.4->3.6 kHz, rumble LP 240 Hz',
               'env': 'smoothstep in over 100 ms, (1-t)^1.15 out',
               'filter': 'HP Q 0.6, rumble LP 240 Hz, master LP 8.5 kHz Q 0.8',
               'reverb': (0.07, 0.42)}


def s_pour(d, rng):
    n = _n(d)
    p = np.linspace(0.0, 1.0, n)
    tt = np.arange(n, dtype=np.float64) / SR
    stream = biq(noise(n, rng), np.linspace(700, 1250, n), 1.6, 'bp')
    stream = stream * (0.55 + 0.45 * np.abs(np.sin(2.0 * np.pi * 11 * tt)))
    stream = stream * smoothstep(np.clip(p / 0.12, 0, 1)) * (1.0 - p) ** 0.9 * 0.6
    ev = []
    for i in range(7):
        at = 0.03 + i * 0.075 + float(rng.uniform(-0.012, 0.012))
        f0 = float(rng.uniform(320, 900))
        w = float(rng.uniform(0.035, 0.065))
        ev.append((at, tone(f0, w, harmonics=2, decay=w * 0.45,
                            f1=f0 * float(rng.uniform(1.4, 2.4)), atk=0.004) * 0.5))
    return sched(d, [(0.0, stream)] + ev), {
        'sources': 'BP stream noise w/ 11 Hz tremolo + 7 seeded bubble glides',
        'pitch': 'stream BP 700->1250 Hz, bubbles 320-900 Hz gliding up x1.4-2.4',
        'env': 'stream smoothstep / (1-t)^0.9, bubble tau 16-29 ms',
        'filter': 'stream BP Q 1.6', 'reverb': (0.13, 0.55)}


def s_cup_set(d, rng):
    a = bell_tone(430, 0.14, [1.0, 2.06, 3.91], [1.0, 0.55, 0.22], [0.055, 0.022, 0.010])
    clink = bell_tone(2260, 0.10, [1.0, 2.31, 3.6], [0.45, 0.20, 0.10], [0.028, 0.013, 0.007])
    knock = biq(noise(_n(0.016), rng), 1700, 1.0, 'bp') * 0.5
    a = head(a, knock)
    x = biq(sched(d, [(0.0, a), (0.035, clink)]), 7000, 0.8, 'lp')
    return x, {'sources': 'low ceramic stack + delayed high clink + knock noise',
               'pitch': '430 Hz body, 2260 Hz clink, ratios 2.06/3.91 and 2.31/3.6',
               'env': 'exp tau 55 ms, clink tau 28 ms',
               'filter': 'noise BP 1.7 kHz, master LP 7 kHz', 'reverb': (0.11, 0.50)}


def s_bell(d, rng):
    strike = biq(noise(_n(0.020), rng), 3000, 1.3, 'bp') * 0.5
    main = bell_tone(830.6, d, [1.0, 2.0, 2.42, 3.0, 4.51, 6.2],
                     [1.0, 0.62, 0.46, 0.34, 0.20, 0.11],
                     [0.30, 0.24, 0.20, 0.17, 0.12, 0.08])
    main = head(main, fm_bell(830.6 * 1.007, d, 3.6, 1.8, 0.2, 0.16) * 0.3)
    x = main.copy()
    x[:len(strike)] += strike
    return x, {'sources': '6-partial inharmonic bell + FM shimmer + strike noise',
               'pitch': 'G#5 830.6 Hz, ratios 1 / 2 / 2.42 / 3 / 4.51 / 6.2',
               'env': 'per-partial exp tau 300 ms down to 80 ms',
               'filter': 'strike BP 3 kHz Q 1.3', 'reverb': (0.22, 0.72)}


def s_win(d, rng):
    ev = []
    for i, f in enumerate([523.25, 659.25, 783.99]):
        v = tone(f, 0.16, harmonics=10, decay=0.070, voice='saw', tilt=0.75)
        v = head(v, tone(f * 1.006, 0.13, harmonics=4, decay=0.050) * 0.30)
        ev.append((i * 0.085, v))
    hold = tone(1046.5, 0.34, harmonics=12, decay=0.140, voice='saw', tilt=0.8,
                vibrato=(6.5, 7.0))
    hold = head(hold, tone(1568.0, 0.30, harmonics=6, decay=0.100) * 0.40)
    hold = head(hold, tone(523.25, 0.32, harmonics=4, decay=0.110, voice='triangle') * 0.50)
    ev.append((0.30, hold))
    ev.append((0.33, bell_tone(2637, 0.24, [1.0, 1.5, 2.02, 2.99],
                               [0.35, 0.25, 0.18, 0.10], [0.08, 0.06, 0.05, 0.03])))
    return sched(d, ev), {
        'sources': '3-note saw fanfare + vibrato chord hold + E7 sparkle stack',
        'pitch': 'C5 E5 G5 -> C6 + G6 + C5 chord at 300 ms',
        'env': 'exp tau 70 ms, hold tau 140 ms',
        'filter': 'none', 'reverb': (0.24, 0.74)}


def s_lose(d, rng):
    ev = []
    for i, f in enumerate([392.0, 329.63, 261.63]):
        last = (i == 2)
        ev.append((i * 0.115, tone(f, 0.26 if last else 0.15, harmonics=7,
                                   decay=0.11 if last else 0.07, voice='triangle',
                                   tilt=0.85, f1=f * (0.93 if last else 0.995))))
    ev.append((0.30, tone(87.3, 0.20, harmonics=2, decay=0.075, f1=62) * 0.8))
    x = sched(d, ev)
    x = biq(x, np.linspace(2600, 520, _n(d)), 0.75, 'lp')
    return x, {'sources': '3 descending triangle notes + low thud, closing LP',
               'pitch': 'G4 392 -> E4 330 -> C4 262 Hz, last slides to 0.93x, thud 87->62 Hz',
               'env': 'exp tau 70/70/110 ms, 115 ms spacing',
               'filter': 'master LP sweep 2.6 kHz -> 520 Hz Q 0.75', 'reverb': (0.15, 0.60)}


def s_tick(d, rng):
    n = _n(d)
    tt = np.arange(n, dtype=np.float64) / SR
    tick = biq(noise(n, rng), 4600, 2.4, 'hp') * np.exp(-tt / 0.0035)
    wire = tone(3136, d, harmonics=1, decay=0.011) * 0.5
    x = biq(tick * 0.8 + wire, 8000, 0.7, 'lp')
    return x, {'sources': 'shortest sound: HP noise chip + one high sine',
               'pitch': 'G7 3136 Hz', 'env': 'exp tau 3.5 ms / 11 ms',
               'filter': 'HP 4.6 kHz Q 2.4, LP 8 kHz', 'reverb': None}


def s_select(d, rng):
    a = tone(880, 0.05, harmonics=4, decay=0.028, voice='triangle')
    b = tone(1174.7, 0.11, harmonics=4, decay=0.045, voice='triangle')
    brush = biq(noise(_n(0.020), rng), 2600, 1.4, 'bp') * 0.25
    b = head(b, brush)
    return sched(d, [(0.0, a), (0.042, b)]), {
        'sources': 'two ascending triangle notes + tiny noise brush',
        'pitch': 'A5 880 -> D6 1174.7 Hz, 42 ms apart',
        'env': 'exp tau 28 ms / 45 ms',
        'filter': 'noise BP 2.6 kHz Q 1.4', 'reverb': (0.10, 0.50)}


def s_back(d, rng):
    a = tone(784, 0.05, harmonics=3, decay=0.026, voice='triangle')
    b = tone(523.25, 0.12, harmonics=3, decay=0.042, voice='triangle')
    body = tone(261.63, 0.09, harmonics=2, decay=0.030) * 0.35
    b = head(b, body)
    x = biq(sched(d, [(0.0, a), (0.045, b)]), 3400, 0.8, 'lp')
    return x, {'sources': 'select mirrored: descending pair + octave body',
               'pitch': 'G5 784 -> C5 523 Hz, C4 body 262 Hz',
               'env': 'exp tau 26 ms / 42 ms',
               'filter': 'master LP 3.4 kHz Q 0.8 (duller than select)',
               'reverb': (0.09, 0.48)}


def s_blip(d, rng):
    x = fm_bell(1180, d, 2.0, 6.5, 0.3, 0.028)
    x = head(x, tone(2360, d * 0.6, harmonics=1, decay=0.012) * 0.22)
    return x, {'sources': 'pure 2-operator FM blip, modulator ratio 2.0',
               'pitch': 'carrier 1180 Hz (D6)', 'env': 'exp tau 28 ms, index 6.5 -> 0.3',
               'filter': 'none', 'reverb': None}


def s_splash(d, rng):
    n = _n(d)
    burst = biq(noise(n, rng), np.linspace(4200, 420, n), 0.85, 'bp')
    env = np.exp(-np.arange(n, dtype=np.float64) / (0.055 * SR))
    env[:min(_n(0.006), n)] *= ramp_in(min(_n(0.006), n))
    x = burst * env * 0.75
    for _ in range(9):
        at = float(rng.uniform(0.0, 0.19))
        f0 = float(rng.uniform(500, 2400))
        w = float(rng.uniform(0.04, 0.09))
        sig = tone(f0, w, harmonics=2, decay=w * 0.42,
                   f1=f0 * float(rng.uniform(0.35, 0.62)), atk=0.003) * 0.4
        i = _n(at)
        x[i:i + len(sig)] += sig[:len(x) - i]
    g = _n(0.20)
    gurgle = biq(noise(g, rng), 380, 1.8, 'bp') * np.exp(-np.arange(g, dtype=np.float64) / (0.05 * SR)) * 0.3
    x[:g] += gurgle
    return x, {'sources': 'falling-BP noise burst + 9 seeded droplet glides + gurgle',
               'pitch': 'burst BP 4.2 kHz -> 420 Hz, droplets 0.5-2.4 kHz sliding down',
               'env': 'burst exp tau 55 ms, droplet tau 17-38 ms',
               'filter': 'gurgle BP 380 Hz Q 1.8', 'reverb': (0.18, 0.60)}


def s_unlock(d, rng):
    ev = []
    for i, g in enumerate([0.0, 0.030, 0.058]):
        w = _n(0.014 - i * 0.002)
        c = biq(noise(w, rng), 2200 + i * 900, 3.0, 'bp')
        c = c * np.exp(-np.arange(w, dtype=np.float64) / (0.004 * SR))
        ev.append((g, c * (0.8 - i * 0.15)))
    ws = _n(0.075)
    shhk = biq(noise(ws, rng), np.linspace(1200, 5200, ws), 1.4, 'bp')
    shhk = shhk * np.sin(np.pi * np.linspace(0, 1, ws)) ** 0.8 * 0.35
    chime = sched(d, [(0.115, tone(659.25, 0.12, harmonics=5, decay=0.050, voice='square', tilt=0.9)),
                      (0.185, tone(987.77, 0.26, harmonics=7, decay=0.090, voice='square', tilt=0.9))])
    ping = bell_tone(1975.5, 0.22, [1.0, 2.4, 4.2], [0.4, 0.18, 0.09], [0.075, 0.040, 0.020])
    x = sched(d, ev + [(0.03, shhk), (0.0, chime), (0.25, ping)])
    return x, {'sources': '3 BP ratchet clicks + noise shhk sweep + square 5th chime + ping',
               'pitch': 'clicks BP 2.2/3.1/4.0 kHz, E5 659 -> B5 988 Hz, ping G#7 1975 Hz',
               'env': 'click tau 4 ms, chime tau 50/90 ms',
               'filter': 'click BP Q 3.0, shhk BP sweep 1.2->5.2 kHz', 'reverb': (0.15, 0.60)}


def s_jackpot(d, rng):
    run = [523.25, 659.25, 783.99, 1046.5, 783.99, 1318.5, 1046.5, 1568.0]
    ev = []
    for i, f in enumerate(run):
        v = fm_bell(f, 0.10, 1.0, 3.0, 0.6, 0.030)
        v = head(v, tone(f, 0.08, harmonics=6, decay=0.024, voice='square', tilt=0.85) * 0.4)
        ev.append((i * 0.052, v))
    chord = sched(d, [(0.0, tone(1046.5, 0.26, harmonics=10, decay=0.100, voice='saw',
                                 tilt=0.8, vibrato=(7.0, 9.0))),
                      (0.02, tone(1318.5, 0.24, harmonics=8, decay=0.095, voice='saw', tilt=0.8)),
                      (0.04, tone(1568.0, 0.22, harmonics=8, decay=0.090, voice='saw', tilt=0.8))])
    bell = bell_tone(2093, 0.30, [1.0, 2.4, 4.16, 6.3], [0.35, 0.16, 0.09, 0.05],
                     [0.11, 0.06, 0.035, 0.02])
    wt = _n(0.30)
    tt = biq(noise(wt, rng), np.linspace(2000, 12000, wt), 0.8, 'bp')
    tt = tt * np.exp(-np.arange(wt, dtype=np.float64) / (0.07 * SR)) * 0.22
    ev += [(0.42, chord), (0.44, head(bell, tt))]
    return sched(d, ev), {
        'sources': '8-note FM+saw scramble, 3-note saw chord, C7 bell, noise tail',
        'pitch': 'C5 run up to G6 (52 ms spacing), then C6+E6+G6 chord, bell C7 2093 Hz',
        'env': 'note tau 30 ms, chord tau 90-100 ms, bell tau 110 ms',
        'filter': 'tail BP sweep 2->12 kHz Q 0.8', 'reverb': (0.26, 0.76)}


SOUNDS = [
    ('click',     'Click',     s_click,     0.075),
    ('coin',      'Coin',      s_coin,      0.270),
    ('pop',       'Pop',       s_pop,       0.115),
    ('error',     'Error',     s_error,     0.240),
    ('power_up',  'Power-up',  s_power_up,  0.460),
    ('combo',     'Combo',     s_combo,     0.320),
    ('whoosh',    'Whoosh',    s_whoosh,    0.360),
    ('ui_hover',  'UI hover',  s_ui_hover,  0.090),
    ('level_up',  'Level-up',  s_level_up,  0.620),
    ('menu_open', 'Menu open', s_menu_open, 0.400),
    ('ticket',    'Ticket',    s_ticket,    0.310),
    ('steam',     'Steam',     s_steam,     0.560),
    ('pour',      'Pour',      s_pour,      0.620),
    ('cup_set',   'Cup set',   s_cup_set,   0.210),
    ('bell',      'Bell',      s_bell,      0.640),
    ('win',       'Win',       s_win,       0.700),
    ('lose',      'Lose',      s_lose,      0.520),
    ('tick',      'Tick',      s_tick,      0.070),
    ('select',    'Select',    s_select,    0.150),
    ('back',      'Back',      s_back,      0.155),
    ('blip',      'Blip',      s_blip,      0.090),
    ('splash',    'Splash',    s_splash,    0.420),
    ('unlock',    'Unlock',    s_unlock,    0.470),
    ('jackpot',   'Jackpot',   s_jackpot,   0.690),
]


KEYS = {
    'click': '1', 'coin': '2', 'pop': '3', 'error': '4', 'power_up': '5',
    'combo': '6', 'whoosh': '7', 'ui_hover': '8', 'level_up': '9',
    'menu_open': 'q', 'ticket': 'w', 'steam': 'e', 'pour': 'r', 'cup_set': 't',
    'bell': 'y', 'win': 'u', 'lose': 'i', 'tick': 'o', 'select': 'p',
    'back': 'a', 'blip': 's', 'splash': 'd', 'unlock': 'f', 'jackpot': 'g',
}
assert len(KEYS) == len(SOUNDS) and len(set(KEYS.values())) == len(SOUNDS)


def suggested_gain(rms_db: float) -> float:
    """Trim a file toward TARGET_RMS_DB. Everything is peak-normalised, so the
    RMS difference is the real perceived-loudness difference."""
    g = TARGET_RMS_DB - rms_db
    return max(GAIN_MIN_DB, min(GAIN_MAX_DB, g))


def render(name: str, fn, dur: float, idx: int):
    """Build, filter, reverb, normalise and fade one sound."""
    rng = np.random.default_rng(SEED + 101 * idx)
    x, params = fn(_n(dur) / SR, rng)
    need = _n(dur)
    x = np.asarray(x, dtype=np.float64)
    if len(x) < need:
        x = np.pad(x, (0, need - len(x)))
    x = x[:need]
    x = dc_block(x)
    rv = params.get('reverb')
    if rv:
        x = reverb(x, mix=rv[0], decay=rv[1])
    x = x - float(np.mean(x))
    # fade first, then peak-normalise, so the reported peak really is the file peak
    x = fade(x, FADE_IN, FADE_OUT)
    pk = float(np.max(np.abs(x)))
    if pk < 1e-9:
        raise SystemExit(f'{name}: produced silence, refusing to write')
    x = x / pk * _db(PEAK_DBFS)
    if float(np.max(np.abs(x))) > 0.8913:
        raise SystemExit(f'{name}: clipping after normalisation')
    return x, params


def read_wav(path: str) -> np.ndarray:
    """Read a file this script wrote back as float, for measuring the real bytes."""
    with wave.open(path, 'rb') as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2 and w.getframerate() == SR
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype='<i2').astype(np.float64) / 32768.0


def write_wav(path: str, x: np.ndarray) -> None:
    pcm = np.rint(np.clip(x, -1.0, 1.0) * 32767.0).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def measure(x: np.ndarray) -> dict:
    pk = float(np.max(np.abs(x)))
    rms = float(np.sqrt(np.mean(x ** 2)))
    i16 = np.rint(np.clip(x, -1.0, 1.0) * 32767.0).astype('<i2')
    return {
        'ms': len(x) / SR * 1000.0,
        'i_first': int(abs(int(i16[0]))), 'i_last': int(abs(int(i16[-1]))),
        'peak': 20 * math.log10(max(pk, 1e-12)),
        'rms': 20 * math.log10(max(rms, 1e-12)),
        'crest': 20 * math.log10(max(pk, 1e-12) / max(rms, 1e-12)),
        'x0': abs(float(x[0])),
        'xN': abs(float(x[-1])),
        'e_in': float(np.max(np.abs(x[:32]))),
        'e_out': float(np.max(np.abs(x[-32:]))),
    }


def fx_label(params: dict) -> str:
    rv = params.get('reverb')
    if not rv:
        return 'dry'
    return f'Schroeder reverb {rv[0] * 100:.0f} % wet, feedback {rv[1]:.2f}'


def main(argv=None) -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description='Cozy Arcade SFX generator')
    ap.add_argument('--out', default=os.path.join(here, 'wavs'),
                    help='directory for the WAV files')
    ap.add_argument('--format', choices=['text', 'markdown'], default='text')
    ap.add_argument('--embed', action='store_true',
                    help='also refresh the base64 payload inside index.html')
    ap.add_argument('--html', default=os.path.join(here, 'index.html'))
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    rows = []
    for idx, (name, title, fn, dur) in enumerate(SOUNDS):
        x, params = render(name, fn, dur, idx)
        path = os.path.join(args.out, f'{name}.wav')
        write_wav(path, x)
        rows.append((name, title, params, measure(read_wav(path))))

    if args.format == 'markdown':
        print('| sound | file | length | peak | sources | pitch | envelope | filter | tail |')
        print('|---|---|---|---|---|---|---|---|---|')
        for name, title, p, m in rows:
            print(f'| {title} | `{name}.wav` | {m["ms"]:.0f} ms | {m["peak"]:+.2f} dBFS | '
                  f'{p["sources"]} | {p["pitch"]} | {p["env"]} | {p["filter"]} | {fx_label(p)} |')
        print()
        print('Suggested mix levels (measured from the written files, not guessed):')
        print()
        print('| file | key | length | peak | RMS | crest | suggested gain | bytes |')
        print('|---|---|---|---|---|---|---|---|')
        for name, title, p, m in rows:
            sz = os.path.getsize(os.path.join(args.out, f'{name}.wav'))
            print(f'| `{name}.wav` | `{KEYS[name]}` | {m["ms"]:.0f} ms | {m["peak"]:+.2f} '
                  f'| {m["rms"]:+.2f} | {m["crest"]:.1f} | {suggested_gain(m["rms"]):+.1f} dB '
                  f'| {sz} |')
    else:
        hdr = (f'{"file":14s} {"ms":>7s} {"peak":>7s} {"rms":>7s} {"crest":>7s} '
               f'{"i[0]":>5s} {"i[N]":>5s} {"in32%":>7s} {"out32%":>7s} {"bytes":>8s}')
        print(hdr)
        print('-' * 104)
        total = 0
        for name, title, p, m in rows:
            sz = os.path.getsize(os.path.join(args.out, f'{name}.wav'))
            total += sz
            print(f'{name + ".wav":14s} {m["ms"]:7.1f} {m["peak"]:7.2f} {m["rms"]:7.2f} '
                  f'{m["crest"]:7.2f} {m["i_first"]:5d} {m["i_last"]:5d} '
                  f'{100.0 * m["e_in"] / 10 ** (m["peak"] / 20):7.2f} '
                  f'{100.0 * m["e_out"] / 10 ** (m["peak"] / 20):7.2f} {sz:8d}')
        print('-' * 104)
        print('i[0] / i[N] are the raw int16 boundary samples; 0 means the file starts and')
        print('ends on silence. in32% / out32% are the loudest of the first and last 32')
        print('samples as a percentage of file peak (the 4 ms / 45 ms fades doing their job).')
        print(f'{len(rows)} files, {total} bytes of WAV')
        print(f'estimated base64 payload: {4 * ((total + 2) // 3)} bytes')

    if args.embed:
        # The preview page is fully offline: audio goes in as base64, and the same
        # numbers printed in the metrics table travel with it as `meta`, so the
        # durations / RMS / suggested levels shown in index.html are the real files.
        audio = {}
        meta = {}
        for name, title, params, m in rows:
            path = os.path.join(args.out, f'{name}.wav')
            with open(path, 'rb') as fh:
                raw = fh.read()
            audio[name] = base64.b64encode(raw).decode('ascii')
            meta[name] = {
                'title': title,
                'ms': round(m['ms'], 1),
                'peak': round(m['peak'], 2),
                'rms': round(m['rms'], 2),
                'bytes': len(raw),
                'key': KEYS[name],
                'desc': params['sources'],
                'gain': round(suggested_gain(m['rms']), 1),
            }
        payload = {'rate': SR, 'bits': 16, 'channels': 1,
                   'seed': SEED, 'targetRms': TARGET_RMS_DB,
                   'order': [n for n, _t, _f, _d in SOUNDS],
                   'audio': audio, 'meta': meta}
        with open(args.html, 'r', encoding='utf-8') as fh:
            doc = fh.read()
        pat = re.compile(r'(/\*EMBED_START\*/)(.*?)(/\*EMBED_END\*/)', re.S)
        if not pat.search(doc):
            raise SystemExit(f'{args.html}: EMBED_START / EMBED_END markers not found')
        blob = json.dumps(payload, separators=(',', ':'))
        doc = pat.sub(lambda mm: mm.group(1) + blob + mm.group(3), doc, count=1)
        with open(args.html, 'w', encoding='utf-8') as fh:
            fh.write(doc)
        print(f'embedded {len(audio)} sounds ({len(blob)} base64 bytes) into {args.html} '
              f'-> {os.path.getsize(args.html)} bytes total')
    return 0


if __name__ == '__main__':
    sys.exit(main())
