"""The orchestra of bake/audio.py, one function per instrument.

Struck and plucked things take a pitch and return one mono note. Reed, flute, whistler and singer
play a whole tune in one breath: they take Notes (see `read`), so pitches can slide and shake.
"""
from __future__ import annotations

import functools
import re
from dataclasses import dataclass

import numpy as np

from bake.audio_dsp import (RATE, add, clock, curve, dice, ease, eq, fades, hiss, phase, samples, saw, sine, stack,
                            sweep, wander)

MEMBRANE = (1, 1.594, 2.136, 2.296, 2.653, 2.918, 3.156, 3.501)      # how a plain drum skin rings
LOADED = (1, 2, 3, 4, 5.02)                                          # a skin with a black paste patch: in tune
SCALES = {
    "mohanam": (0, 2, 4, 7, 9),
    "major": (0, 2, 4, 5, 7, 9, 11),
    "kapi": (0, 2, 3, 5, 7, 9, 10),
    "shanmugapriya": (0, 2, 3, 6, 7, 8, 10),
    "simhendra": (0, 2, 3, 6, 7, 8, 11),
    "keeravani": (0, 2, 3, 5, 7, 8, 11),
    "mayamalava": (0, 1, 4, 5, 7, 8, 11),
}


def hertz(midi):
    return 440.0 * 2 ** ((np.asarray(midi) - 69) / 12)


# -- written music ---------------------------------------------------------------
@dataclass(frozen=True)
class Note:
    at: float                 # steps from the start of the tune
    long: float               # steps
    midi: float
    how: str = ""


def read(text, scale, root):
    """Notes from text, one step per token. '-' holds, '.' rests, '|' is only for the eye.

    A digit is a degree of the scale (# or b bends it, ' and , move it an octave). Then the manner:
    ~ shake, / slide up into it, ^ flick from above, \\ fall away at the end, ! accent.
    """
    steps, notes, at = SCALES[scale], [], 0
    for token in text.replace("|", " ").split():
        if token == "-":
            last = notes[-1]
            if last.at + last.long != at:
                raise ValueError(f"step {at}: nothing to hold in {text!r}")
            notes[-1] = Note(last.at, last.long + 1, last.midi, last.how)
        elif token != ".":
            degree, bend, octave, how = re.fullmatch(r"(\d)([#b]?)([',]*)([~/^\\!]*)", token).groups()
            up = 12 * (octave.count("'") - octave.count(","))
            notes.append(Note(at, 1, root + steps[int(degree) - 1] + up + {"#": 1, "b": -1, "": 0}[bend], how))
        at += 1
    return tuple(notes)


def _soften(x, width=221):
    """Average over 5 ms, so a loudness never jumps."""
    total = np.cumsum(np.pad(x, (width // 2 + 1, width // 2), mode="edge"), dtype=np.float64)
    return ((total[width:] - total[:-width]) / width).astype(np.float32)


def sing(notes, step, slide=0.045, vibrato=0.16, shake=0.75, speed=5.6, dip=0.45, attack=0.03, release=0.06, seed=0):
    """Turn Notes into (pitch in midi, loudness 0..1), one value per sample. step: samples per step."""
    rng = dice("sing", seed)
    n = int(round(max(x.at + x.long for x in notes) * step)) + samples(release) + 1
    pitch, loud = np.full(n, notes[0].midi, np.float32), np.zeros(n, np.float32)
    before, tongued = None, []
    for i, x in enumerate(notes):
        a, b = int(round(x.at * step)), int(round((x.at + x.long) * step))
        joined = i + 1 < len(notes) and notes[i + 1].at == x.at + x.long
        stop = int(round(notes[i + 1].at * step)) if i + 1 < len(notes) else n
        t = clock(stop - a)
        held = (b - a) / RATE
        p = np.full(len(t), x.midi, np.float32)
        from_last = before is not None and notes[i - 1].at + notes[i - 1].long == x.at
        if from_last and before != x.midi:
            p += (before - x.midi) * (1 - ease(t / min(slide, held * 0.5)))
        if "/" in x.how:
            p -= 2.6 * (1 - ease(t / min(0.16, held * 0.6)))
        if "^" in x.how:
            p += 2.0 * (1 - ease((t - 0.035) / 0.03))
        turn = 2 * np.pi * speed * (1 + 0.06 * rng.uniform(-1, 1)) * t
        if "~" in x.how:
            p += shake * ease((t - 0.05) / 0.12) * np.sin(turn * 1.08) * (0.75 + 0.25 * np.sin(turn / 7))
        else:
            p += vibrato * ease((t - 0.14) / 0.25) * np.sin(turn)
        if "\\" in x.how:
            p -= 7 * np.clip((t - held + 0.16) / 0.16, 0, 1.4) ** 2
        pitch[a:stop] = p
        strength = 1.0 if "!" in x.how else 0.86
        v = np.full(len(t), strength, np.float32) * (0.82 + 0.18 * np.exp(-t / 0.13))
        if from_last:
            tongued.append((a, 0.75 if before == x.midi else dip))
        else:
            v *= ease(t / attack)
        if not joined:
            v *= ease(1 - (t - held + 0.012) / release)
        loud[a:stop] = v
        before = float(p[min(b - a, len(p)) - 1])
    reach = samples(0.05)                       # the tongue touches the reed between joined notes
    for a, depth in tongued:
        near = np.arange(max(0, a - reach), min(n, a + reach))
        loud[near] *= 1 - depth * np.exp(-((near - a) / samples(0.014)) ** 2)
    return pitch + 0.05 * wander(rng, n, 7), _soften(_soften(loud))


# -- drums -----------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def drum(f, ring, bend=0.3, settle=0.018, modes=MEMBRANE, spread=0.75, tone=0.75, stick=0.6, stick_hz=3200,
         stick_ring=0.012, drive=1.4, seed=0):
    """A skin being hit. f: pitch; ring: seconds it sounds; bend: how far the pitch drops; tone: loudness of
    each higher ring compared with the last; stick: the crack of stick on skin."""
    rng = dice("drum", f, ring, seed)
    n = samples(ring * 5.5 + 0.05)
    t = clock(n)
    pitch = f * (1 + rng.uniform(-0.012, 0.012)) * (1 + bend * np.exp(-t / settle))
    turns = phase(pitch)
    body = stack(turns, pitch[-1:], [(m, tone ** i * rng.uniform(0.8, 1.2) * np.exp(-t * (1 + spread * i) / ring))
                                     for i, m in enumerate(modes)])
    crack = eq(hiss(rng, n) * np.exp(-t / stick_ring), ("bp", stick_hz, 0.8)) * 3.2
    return fades(np.tanh(drive * (body * 0.6 + stick * crack)) / np.tanh(drive), 0.0004, 0.01)


def parai_low(seed=0):
    """Frame drum, thick stick in the middle: dhum."""
    return drum(148, 0.105, 0.38, 0.022, stick=0.45, stick_hz=2100, seed=seed)


def parai_high(seed=0):
    """Frame drum, thin stick across the rim: takk."""
    return drum(405, 0.034, 0.12, 0.010, tone=0.9, stick=1.25, stick_hz=3900, stick_ring=0.019, drive=1.9, seed=seed)


def thavil_right(seed=0):
    """Barrel drum, the tight side, hit with metal-capped fingers."""
    return drum(322, 0.062, 0.05, 0.008, LOADED, 0.5, 0.8, 0.85, 4600, 0.007, 1.7, seed)


def thavil_left(seed=0):
    """Barrel drum, the loose side: a boom that sags."""
    return drum(88, 0.17, 0.55, 0.035, stick=0.3, stick_hz=1300, drive=1.6, seed=seed)


def tasha(seed=0):
    """Little kettle drum, dry and very sharp, for rolls."""
    return drum(610, 0.022, 0.08, 0.006, tone=0.95, stick=1.5, stick_hz=5200, stick_ring=0.022, drive=2.0, seed=seed)


def chenda(seed=0):
    """Tall Kerala drum: high, hard, ringing."""
    return drum(262, 0.075, 0.10, 0.007, tone=0.92, spread=0.45, stick=1.2, stick_hz=4300, stick_ring=0.013, drive=1.9, seed=seed)


def boom(seed=0):
    """Enormous drum in an enormous hall."""
    return drum(49, 0.24, 1.5, 0.028, tone=0.5, spread=1.4, stick=0.55, stick_hz=900, stick_ring=0.02, drive=2.1, seed=seed)


def dholak(seed=0):
    return drum(118, 0.12, 0.45, 0.04, tone=0.6, stick=0.25, stick_hz=1600, seed=seed)


def dholak_high(seed=0):
    return drum(348, 0.042, 0.06, 0.01, LOADED, 0.6, 0.7, 0.6, 3600, 0.008, 1.3, seed)


def mridangam(stroke, tonic, seed=0):
    """Soft hand strokes: 'tham' rings on the tonic, 'na' is short and bright, 'thom' is the bass side."""
    if stroke == "tham":
        return drum(tonic, 0.19, 0.03, 0.01, LOADED, 0.45, 0.55, 0.22, 2600, 0.006, 1.0, seed)
    if stroke == "na":
        return drum(tonic * 2, 0.06, 0.02, 0.01, LOADED, 0.5, 0.6, 0.5, 3400, 0.007, 1.1, seed)
    return drum(tonic / 2.1, 0.16, 0.35, 0.05, tone=0.45, stick=0.12, stick_hz=1100, drive=1.0, seed=seed)


@functools.lru_cache(maxsize=None)
def urumi(seconds=0.42, low=92, high=205, seed=0):
    """The moaning drum: a curved stick rubbed along the skin."""
    rng = dice("urumi", seconds, seed)
    n = samples(seconds)
    t = clock(n) / seconds
    pitch = low + (high - low) * ease(t / 0.55) * (1 - 0.55 * ease((t - 0.6) / 0.4))
    pitch = pitch * (1 + 0.02 * wander(rng, n, 40))
    x = stack(phase(pitch), pitch, [(k, 1 / k ** 1.1) for k in range(1, 13)])
    x *= (0.72 + 0.28 * wander(rng, n, 75)) * curve(((0, 0), (seconds * 0.2, 1), (seconds * 0.7, 0.8), (seconds, 0)), n)
    return np.tanh(1.8 * eq(x, ("peak", 420, 1.2, 8), ("lp", 1900)))


@functools.lru_cache(maxsize=None)
def clap(seed=0, people=9, spread=0.017):
    """Several people who nearly agree on the beat."""
    rng = dice("clap", seed, people)
    n = samples(0.24)
    out = np.zeros(n, np.float32)
    for _ in range(people):
        late = samples(abs(rng.normal(0, spread)))
        t = clock(n - late)
        hand = eq(hiss(rng, n - late) * (np.exp(-t / 0.0045) + 0.10 * np.exp(-t / 0.035)),
                  ("bp", rng.uniform(950, 2300), 1.6))
        out[late:] += hand * rng.uniform(0.5, 1)
    return np.tanh(1.6 * out / np.abs(out).max())


@functools.lru_cache(maxsize=None)
def jalra(ring=0.10, seed=0):
    """Pair of finger cymbals."""
    rng = dice("jalra", ring, seed)
    n = samples(ring * 5)
    t = clock(n)
    x = sum(np.exp(-t * (1 + 0.25 * i) / ring) * sine(phase(f * rng.uniform(0.995, 1.005), n) + rng.random()) / (1 + 0.3 * i)
            for i, f in enumerate((2790, 2812, 4650, 6230, 7950, 9720, 11800)))
    return fades(x * 0.35 + eq(hiss(rng, n), ("hp", 7000)) * np.exp(-t / 0.012) * 0.3, 0, ring)


@functools.lru_cache(maxsize=None)
def shaker(seed=0, seconds=0.07):
    rng = dice("shaker", seed)
    n = samples(seconds)
    t = clock(n) / seconds
    return eq(hiss(rng, n), ("bp", 6800, 0.9)) * ease(t / 0.3) * ease((1 - t) / 0.7)


@functools.lru_cache(maxsize=None)
def cymbal(seconds=1.6, seed=0):
    rng = dice("cymbal", seed)
    n = samples(seconds)
    t = clock(n)
    ring = sum(sine(phase(f, n)) for f in rng.uniform(2200, 11000, 26)) * 0.05
    return fades((ring + eq(hiss(rng, n), ("hp", 5200)) * 0.5) * np.exp(-t / (seconds * 0.25)), 0.002, seconds * 0.3)


@functools.lru_cache(maxsize=None)
def coconut(f=720, seed=0):
    """Half a coconut shell being knocked: hollow, wooden, a little rude."""
    rng = dice("coconut", f, seed)
    n = samples(0.22)
    t = clock(n)
    f *= rng.uniform(0.98, 1.02)
    pitch = f * (1 + 0.10 * np.exp(-t / 0.006))
    x = stack(phase(pitch), pitch, [(1, np.exp(-t / 0.030)), (1.72, 0.55 * np.exp(-t / 0.018)), (2.9, 0.30 * np.exp(-t / 0.010)),
                                    (4.3, 0.16 * np.exp(-t / 0.006))])
    return fades(np.tanh(1.5 * (x + eq(hiss(rng, n) * np.exp(-t / 0.003), ("bp", 2600, 0.8)))), 0.0004)


# -- strings, keys, bass -----------------------------------------------------------
@functools.lru_cache(maxsize=None)
def pluck(midi, seconds=1.4, buzz=0.6, how="", seed=0):
    """Veena-like string. buzz: how much the flat bridge makes the upper partials bloom and sizzle."""
    rng = dice("pluck", midi, seconds, seed)
    n = samples(seconds)
    t = clock(n)
    bent = np.full(n, midi, np.float32) + 0.10 * np.exp(-t / 0.03)
    if "/" in how:
        bent -= 2.0 * (1 - ease((t - 0.05) / 0.12))
    if "~" in how:
        bent += 0.8 * ease((t - 0.10) / 0.12) * np.sin(2 * np.pi * 4.6 * t) * np.exp(-t / 0.9)
    else:
        bent += 0.09 * ease((t - 0.2) / 0.3) * np.sin(2 * np.pi * 5 * t)
    if "\\" in how:
        bent -= 2.0 * ease((t - 0.16) / 0.12)
    f = hertz(bent)
    ring = 1.05 * (220 / float(hertz(midi))) ** 0.35
    partials = []
    for k in range(1, 27):
        loud = abs(np.sin(np.pi * k * 0.145)) / k ** 0.85 * rng.uniform(0.8, 1.2)
        env = np.exp(-t * (1 + 0.16 * k) / ring)
        if k > 4:
            env = env * (1 - buzz * 0.8 * np.exp(-t / 0.05)) * (1 + buzz * 1.6)
        partials.append((k * (1 + 0.00002 * k * k), loud * env))
    x = stack(phase(f), f, partials)
    x += eq(hiss(rng, n) * np.exp(-t / 0.004), ("bp", 2200, 0.7)) * 0.5
    x = eq(x, ("peak", 230, 1.5, 4), ("peak", 620, 1.4, 3), ("hp", 70))
    return fades(x, 0.0008, min(0.12, seconds * 0.3)) * 0.6


@functools.lru_cache(maxsize=None)
def bass(midi, seconds=0.35, grit=1.6, bright=900):
    """Round synth bass with a pluck on the front."""
    n = samples(seconds + 0.05)
    t = clock(n)
    f = float(hertz(midi))
    turns = phase(f * (1 + 0.5 * np.exp(-t / 0.006)))
    x = eq(saw(turns, f), ("lp", bright, 0.9)) * (0.45 + 0.55 * np.exp(-t / 0.09)) + 0.8 * sine(turns)
    return np.tanh(grit * x * 0.6) * ease(t / 0.004) * ease((seconds + 0.05 - t) / 0.05)


@functools.lru_cache(maxsize=None)
def brass(midi, seconds=0.25, players=3, scoop=0.7, power=1.0, seed=0):
    """Trumpets and trombones: the louder they get the brighter they are."""
    rng = dice("brass", midi, seconds, seed)
    n = samples(seconds + 0.09)
    t = clock(n)
    env = ease(t / 0.028) * (0.72 + 0.28 * np.exp(-t / 0.10)) * ease((seconds + 0.09 - t) / 0.09)
    env *= 1 + 0.25 * ease((t - 0.35) / 0.8) * (seconds > 0.6)
    out = np.zeros(n, np.float32)
    for _ in range(players):
        late = rng.uniform(0, 0.010)
        cents = rng.uniform(-9, 9) / 100
        p = midi + cents - scoop * np.exp(-np.maximum(t - late, 0) / 0.022) + 0.10 * ease((t - 0.3) / 0.3) * np.sin(2 * np.pi * rng.uniform(4.8, 5.6) * t)
        f = hertz(p)
        k_env = np.maximum(env, 1e-4)
        out += stack(phase(f) + rng.random(), f, [(k, k_env ** (1 + 0.16 * k / power) / k ** 0.55) for k in range(1, 23)])
    return eq(out / players, ("peak", 1250, 0.9, 5), ("peak", 2600, 1.2, 3), ("lp", 7500), ("hp", 90)) * 0.5


@functools.lru_cache(maxsize=None)
def strings(midi, seconds, attack=0.09, players=5, shiver=0.0, seed=0):
    """Section of violins or cellos. shiver: tremolo depth."""
    rng = dice("strings", midi, seconds, seed)
    n = samples(seconds + 0.18)
    t = clock(n)
    out = np.zeros(n, np.float32)
    for _ in range(players):
        f = hertz(midi + rng.uniform(-0.09, 0.09) + 0.13 * np.sin(2 * np.pi * (rng.uniform(5, 6.4) * t + rng.random())))
        out += saw(phase(f) + rng.random(), f)
    out *= ease(t / attack) * ease((seconds + 0.18 - t) / 0.18)
    if shiver:
        out *= 1 - shiver * (0.5 + 0.5 * np.sin(2 * np.pi * 12.5 * t))
    return eq(out / players, ("lp", 5200), ("peak", 480, 1, 2), ("high", 2800, 0.7, -4), ("hp", 120))


@functools.lru_cache(maxsize=None)
def stab(midi, seconds=0.10):
    """One short bow stroke, for busy patterns."""
    n = samples(seconds + 0.05)
    t = clock(n)
    f = float(hertz(midi))
    x = sum(saw(phase(f * c, n) + d, f * c) for c, d in ((0.9955, 0.1), (1, 0.45), (1.0048, 0.8)))
    bow = eq(hiss(dice("bow", midi), n) * np.exp(-t / 0.02), ("bp", 3000, 0.7)) * 0.7
    return (eq(x, ("lp", 4300), ("hp", 140)) + bow) * ease(t / 0.006) * np.exp(-t / (seconds * 0.8)) * ease((seconds + 0.05 - t) / 0.04) * 0.4


@functools.lru_cache(maxsize=None)
def vibes(midi, seconds=1.2, seed=0):
    """Vibraphone, motor on: the sound of a lounge nobody chose."""
    n = samples(seconds)
    t = clock(n)
    f = float(hertz(midi))
    x = stack(phase(f, n), f, [(1, np.exp(-t / 0.75)), (3.98, 0.30 * np.exp(-t / 0.16)), (9.9, 0.10 * np.exp(-t / 0.05))])
    return fades(x * (1 - 0.32 * (0.5 + 0.5 * np.sin(2 * np.pi * 5.4 * t))), 0.0012, 0.15) * 0.7


@functools.lru_cache(maxsize=None)
def organ(midi, seconds, bars=(0.5, 0.35, 0.8, 0.45, 0.25, 0.12, 0.10), seed=0):
    """Home organ through a spinning speaker."""
    n = samples(seconds + 0.04)
    t = clock(n)
    f = hertz(midi + 0.07 * np.sin(2 * np.pi * 6.3 * t))
    x = stack(phase(f), f, list(zip((0.5, 1, 2, 3, 4, 6, 8), bars)))
    x *= 1 + 0.22 * np.sin(2 * np.pi * 6.3 * t + 1)
    return np.tanh(0.7 * x) * ease(t / 0.008) * ease((seconds + 0.04 - t) / 0.04) * 0.6


@functools.lru_cache(maxsize=None)
def bell(midi, seconds=1.2, seed=0):
    n = samples(seconds)
    t = clock(n)
    f = float(hertz(midi))
    return fades(stack(phase(f, n), f, [(r, a * np.exp(-t / (seconds * d))) for r, a, d in
                                        ((1, 1, .30), (2.76, .6, .20), (5.4, .35, .12), (8.93, .2, .07))]), 0.001, 0.1) * 0.5


# -- one breath, many notes -------------------------------------------------------------
def reed(notes, step, players=2, seed=0, nasal=1.0, **manner):
    """Nadaswaram-like double reed: loud, nasal, sliding, never shy."""
    out = 0
    for i in range(players):
        pitch, loud = sing(notes, step, seed=(seed, i), **manner)
        f = hertz(pitch + (0.07 * i if i else 0))
        partials = []
        for k in range(1, 27):
            at = k * float(np.median(f))
            shape = 1 / (1 + (at / 3400) ** 2.4) * (0.55 + 1.5 * np.exp(-(np.log2(at / 1150) / 0.55) ** 2)
                                                    + 1.1 * nasal * np.exp(-(np.log2(at / 2750) / 0.35) ** 2))
            partials.append((k, shape * loud ** (1 + 0.05 * k)))
        x = stack(phase(f) + 0.37 * i, f, partials)
        breath = eq(hiss(dice("reed", seed, i), len(loud)), ("bp", 3100, 0.8)) * loud * 0.10
        out = out + (x * 0.32 + breath) * (1 if i == 0 else 0.6)
    return np.tanh(1.1 * out) * 0.7


def flute(notes, step, seed=0, **manner):
    """Bamboo flute: mostly one pure tone and some air."""
    pitch, loud = sing(notes, step, seed=("flute", seed), **{"attack": 0.06, "dip": 0.35, "vibrato": 0.2, "speed": 5.0, **manner})
    f = hertz(pitch)
    x = stack(phase(f), f, [(1, loud), (2, 0.30 * loud ** 1.6), (3, 0.15 * loud ** 2), (4, 0.05 * loud ** 2), (5, 0.03 * loud ** 2)])
    air = sweep(hiss(dice("air", seed), len(loud)), np.clip(f * 2.0, 200, 9000), 0.7)
    return x * 0.6 + air * loud * 0.10


def whistler(notes, step, seed=0, **manner):
    """A man strolling with his hands behind his back."""
    pitch, loud = sing(notes, step, seed=("whistler", seed), **{"attack": 0.05, "slide": 0.07, "vibrato": 0.22, "speed": 5.8, **manner})
    f = hertz(pitch)
    turns = phase(f)
    rough = eq(hiss(dice("lips", seed), len(loud)), ("lp", 160)) * 0.9
    return (sine(turns) * (1 + rough) + 0.03 * sine(2 * turns)) * loud * 0.6


# -- throats ------------------------------------------------------------------------------
VOWELS = {                                            # where a throat resonates, in hertz, and how open it is
    "a": (760, 1220, 2550, 3500, 1.0), "e": (470, 1880, 2600, 3600, 0.9), "i": (300, 2250, 3000, 3700, 0.75),
    "o": (460, 860, 2500, 3400, 0.9), "u": (320, 720, 2350, 3300, 0.7), "m": (250, 1050, 2150, 3200, 0.22),
}


def throat(midi, vowels, loud, size=1.0, breath=0.05, rough=0.0, tilt=1.0, top=6500, seed=0):
    """A voice. midi and loud: one value per sample; vowels: ((seconds, 'a'), ...) glided between.

    size below 1 is a smaller person. rough adds a growl an octave down. tilt: larger is softer.
    """
    rng = dice("throat", seed, len(loud))
    n = len(loud)
    grid = np.arange(0, n + 440, 220)                       # throat shapes change slowly: work out 200 a second
    at, names = zip(*vowels)
    shapes = np.array([VOWELS[v] for v in names])
    shape = np.stack([np.interp(grid / RATE, at, shapes[:, j]) for j in range(5)])
    formants = shape[:4] / size
    f = hertz(midi + 0.14 * wander(rng, n, 9) + 0.05 * wander(rng, n, 45))
    slow = np.interp(grid, np.arange(n), f)
    base = (2 * np.pi * (phase(f) % 1.0)).astype(np.float32)
    ramp = np.arange(220, dtype=np.float32) / 220
    widths = np.array((75, 95, 150, 220))[:, None] / size

    def resonance(hz):
        gap = formants ** 2 - hz ** 2
        return (np.prod(formants ** 2 / np.sqrt(gap ** 2 + (widths * hz) ** 2), 0),
                -np.arctan2(widths * hz, gap).sum(0))

    def fill(slowly):
        """From 200 values a second to one per sample."""
        v = slowly.astype(np.float32)
        return (v[:-1, None] + np.diff(v)[:, None] * ramp).ravel()[:n]

    out = np.zeros(n, np.float32)
    k = 1
    while k * float(slow.min()) < top:
        gain, turn = resonance(k * slow)
        gain = gain / k ** tilt * np.clip((top * 1.25 - k * slow) / (top * 0.25), 0, 1)
        out += np.sin(k * base + fill(turn)) * fill(gain)
        k += 1
    if rough:
        out *= 1 - rough * (0.5 + 0.5 * sine(phase(f / 2) + 0.3 * wander(rng, n, 30)))
        out *= 1 + 0.5 * rough * wander(rng, n, 70)
    air = hiss(rng, n)
    air = sum(sweep(air, fill(formants[j]), 0.35) * a for j, a in ((0, 0.4), (1, 0.8), (2, 0.8)))
    return (out * 0.35 + air * breath * 4) * fill(shape[4]) * loud


@functools.lru_cache(maxsize=None)
def shout(word="hey", midi=57, seconds=0.34, size=1.0, seed=0):
    """One person shouting one syllable: hey, ho, oi, dhan, aaa or ooo."""
    rng = dice("shout", word, midi, seconds, seed)
    n = samples(seconds + 0.05)
    t = clock(n)
    s = seconds
    vowels = {"hey": ((0, "e"), (s * .35, "e"), (s * .8, "i")), "ho": ((0, "o"), (s, "o")), "oi": ((0, "o"), (s * .4, "o"), (s * .8, "i")),
              "dhan": ((0, "a"), (s * .5, "a"), (s * .75, "m")), "aaa": ((0, "a"), (s, "a")), "ooo": ((0, "o"), (s * .5, "u"), (s, "o"))}[word]
    rise = ease(t / 0.05)
    pitch = midi - 3.5 + 4.5 * rise - 3.0 * ease((t - s * 0.45) / (s * 0.6))
    if len(word) == 3 and word[0] == word[1]:                    # a cheer wanders where it likes
        pitch += rng.uniform(-7, 7) * ease(t / s) + rng.uniform(0, 1.2) * np.sin(2 * np.pi * rng.uniform(3, 6) * t)
    loud = ease((t - 0.02) / 0.035) * ease((s + 0.05 - t) / (0.05 + s * 0.35))
    x = throat(pitch, vowels, loud, size, breath=0.07, rough=rng.uniform(0.05, 0.3), tilt=0.75, seed=seed)
    if word[0] == "h":
        x += sweep(hiss(rng, n), np.full(n, 1500.0), 0.9) * np.exp(-((t - 0.02) / 0.022) ** 2) * 0.35
    return eq(x, ("high", 1400, 0.7, 7), ("hp", 110)) * 0.4          # a shout is brighter than speech


@functools.lru_cache(maxsize=None)
def gang(word="hey", midi=57, seconds=0.34, people=11, seed=0):
    """Many people shouting together, roughly: stereo."""
    rng = dice("gang", word, midi, seed)
    out = np.zeros((2, samples(seconds * 1.3 + 0.2)), np.float32)
    for i in range(people):
        x = shout(word, midi + rng.choice((0, 0, 0, 0.6, -0.7, 12, 7)) + rng.normal(0, 0.35), seconds * rng.uniform(0.85, 1.2),
                  rng.uniform(0.82, 1.06), seed=(seed, i))
        late, side = samples(rng.uniform(0, 0.035)), rng.uniform(0.1, 0.9)
        x = x[:out.shape[1] - late]
        out[0, late:late + len(x)] += x * np.sqrt(1 - side)
        out[1, late:late + len(x)] += x * np.sqrt(side)
    return out / np.sqrt(people)


@functools.lru_cache(maxsize=None)
def finger_whistle(kind=0, seconds=0.7, seed=0):
    """Two fingers in the mouth, first day first show."""
    rng = dice("fingers", kind, seed)
    n = samples(seconds)
    t = clock(n) / seconds
    shapes = (((0, 1500), (.2, 2900), (.5, 2500), (1, 3150)), ((0, 2100), (.15, 3100), (.8, 3000), (1, 1900)),
              ((0, 1700), (.35, 2700), (.42, 1900), (1, 3000)))
    f = np.interp(t, *zip(*shapes[kind % 3])) * rng.uniform(0.9, 1.1) * (1 + 0.012 * wander(rng, n, 28))
    x = sine(phase(f)) * (1 + 0.7 * eq(hiss(rng, n), ("lp", 420))) + 0.12 * sine(2 * phase(f))
    x += sweep(hiss(rng, n), f, 0.12) * 1.1
    return x * ease(t / 0.06) * ease((1 - t) / 0.12) * 0.5


@functools.lru_cache(maxsize=None)
def bulb_horn(kind=0, seconds=0.20, seed=0):
    """The rubber-bulb horn on every auto: kind 0 'pom', kind 1 a little higher."""
    rng = dice("bulb", kind, seed)
    n = samples(seconds + 0.05)
    t = clock(n)
    push = ease(t / 0.018) * ease((seconds + 0.05 - t) / 0.07)
    f = (311, 370)[kind] * (0.90 + 0.12 * push - 0.05 * ease((t - seconds * 0.6) / (seconds * 0.6))) * (1 + 0.006 * wander(rng, n, 60))
    x = stack(phase(f), f, [(k, push ** (1 + 0.12 * k) / k ** 0.35) for k in range(1, 30)])      # a reed in a tin cone
    x = eq(x, ("peak", 1050, 1.6, 9), ("peak", 2300, 2, 6), ("hp", 260), ("lp", 5200))
    return np.tanh(0.5 * x + 0.05 * eq(hiss(rng, n), ("bp", 1500, 0.8)) * push) * 0.8


__all__ = [k for k in dir() if not k.startswith("_")]
