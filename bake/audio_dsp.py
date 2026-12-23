"""Sound basics for bake/audio.py: filters, oscillators, envelopes, rooms, limiting, WAV files.

Sounds are float32 arrays, mono (n,) or stereo (2, n). Filters run through an FFT, so
`wrap=True` treats a sound as a circle: anything ringing past the end lands on the start.
That is why the loops here have no seam to hide.
"""
from __future__ import annotations

import functools
import os
import wave
import zlib

import numpy as np

RATE = 44100
NYQUIST = RATE / 2


def samples(seconds):
    return int(round(seconds * RATE))


def clock(n):
    """Seconds at each of n samples."""
    return np.arange(n, dtype=np.float32) / RATE


def dice(*key):
    """A random generator that is the same for the same key on every run."""
    return np.random.default_rng(zlib.crc32(repr(key).encode()))


def level(decibels):
    return 10 ** (decibels / 20)


def rms_db(x):
    return 10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-20)


def peak_db(x):
    return 20 * np.log10(np.abs(x).max() + 1e-10)


# -- envelopes -----------------------------------------------------------------
def curve(points, n):
    """Straight lines through ((seconds, value), ...)."""
    t, v = zip(*points)
    return np.interp(np.arange(n) / RATE, t, v).astype(np.float32)


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def fades(x, start=0.001, end=0.01):
    """Ease the first and last moments so nothing clicks."""
    x = x.copy()
    a, b = min(samples(start), x.shape[-1] // 2), min(samples(end), x.shape[-1] // 2)
    x[..., :a] *= ease(np.linspace(0, 1, a, dtype=np.float32))
    if b:
        x[..., -b:] *= ease(np.linspace(1, 0, b, dtype=np.float32))
    return x


def wander(rng, n, rate, wrap=False):
    """Smooth random drift, roughly -1..1, changing `rate` times a second."""
    m = max(2, int(round(n / RATE * rate)))
    v = rng.uniform(-1, 1, m + 1)
    if wrap:
        v[-1] = v[0]
    at = np.linspace(0, m, n, endpoint=False)
    i = at.astype(int)
    k = ease(at - i)
    return (v[i] * (1 - k) + v[i + 1] * k).astype(np.float32)


# -- filters -------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def _good_size(n):
    """The next size whose only prime factors are 2, 3 and 5, which the FFT likes."""
    best = 2 ** int(np.ceil(np.log2(n)))
    three = 1
    while three < best:
        five = three
        while five < best:
            best = min(best, five * 2 ** max(0, int(np.ceil(np.log2(n / five)))))
            five *= 5
        three *= 3
    return best


@functools.lru_cache(maxsize=64)
def _response(n, bands):
    """The combined response of some biquads at the FFT's frequencies."""
    w = 2 * np.pi * np.fft.rfftfreq(n)
    z = np.exp(-1j * w)
    total = np.ones(len(w), np.complex128)
    for kind, f, q, gain in bands:
        w0 = 2 * np.pi * min(f, NYQUIST * 0.98) / RATE
        c, alpha, a = np.cos(w0), np.sin(w0) / (2 * q), 10 ** (gain / 40)
        s = 2 * np.sqrt(a) * alpha
        num, den = {
            "lp": (((1 - c) / 2, 1 - c, (1 - c) / 2), (1 + alpha, -2 * c, 1 - alpha)),
            "hp": (((1 + c) / 2, -1 - c, (1 + c) / 2), (1 + alpha, -2 * c, 1 - alpha)),
            "bp": ((alpha, 0, -alpha), (1 + alpha, -2 * c, 1 - alpha)),
            "peak": ((1 + alpha * a, -2 * c, 1 - alpha * a), (1 + alpha / a, -2 * c, 1 - alpha / a)),
            "low": ((a * (a + 1 - (a - 1) * c + s), 2 * a * (a - 1 - (a + 1) * c), a * (a + 1 - (a - 1) * c - s)),
                    (a + 1 + (a - 1) * c + s, -2 * (a - 1 + (a + 1) * c), a + 1 + (a - 1) * c - s)),
            "high": ((a * (a + 1 + (a - 1) * c + s), -2 * a * (a - 1 + (a + 1) * c), a * (a + 1 + (a - 1) * c - s)),
                     (a + 1 - (a - 1) * c + s, 2 * (a - 1 - (a + 1) * c), a + 1 - (a - 1) * c - s)),
        }[kind]
        total *= (num[0] + num[1] * z + num[2] * z * z) / (den[0] + den[1] * z + den[2] * z * z)
    return total.astype(np.complex64)


def eq(x, *bands, wrap=False):
    """Filter with ((kind, hertz, q=0.7, gain in dB=0), ...); kinds lp hp bp peak low high (shelves)."""
    bands = tuple((*b, *(0.7, 0.0)[len(b) - 2:]) for b in bands)
    n = x.shape[-1]
    size = n if wrap else _good_size(n + samples(0.1))
    return np.fft.irfft(np.fft.rfft(x, size) * _response(size, bands), size)[..., :n].astype(np.float32)


def sweep(x, centre, width):
    """Bell-shaped band-pass whose centre (hertz, one value per sample) moves. width in octaves."""
    size, hop = 1024, 256
    n = x.shape[-1]
    window = np.hanning(size + 1)[:-1].astype(np.float32)
    padded = np.concatenate([np.zeros(size, np.float32), x, np.zeros(2 * size, np.float32)])
    starts = np.arange(0, n + size, hop)
    frames = np.fft.rfft(padded[starts[:, None] + np.arange(size)] * window)
    f = np.maximum(np.fft.rfftfreq(size, 1 / RATE), 20)
    mid = np.broadcast_to(centre, n)[np.clip(starts - size // 2, 0, n - 1)]
    frames *= np.exp(-(np.log2(f[None] / mid[:, None]) / width) ** 2)
    pieces = np.fft.irfft(frames, size) * window / 1.5
    out = np.zeros(len(padded), np.float32)
    for k in range(size // hop):                 # frames four apart do not overlap: lay each set down at once
        part = pieces[k::size // hop]
        out[k * hop:k * hop + part.size] += part.ravel()[:len(out) - k * hop]
    return out[size:size + n]


# -- oscillators ----------------------------------------------------------------
def phase(hertz, n=None):
    """Running phase in turns for a steady or changing pitch."""
    if n is not None:
        hertz = np.broadcast_to(hertz, n)
    return np.cumsum(hertz, dtype=np.float64) / RATE


def sine(turns):
    return np.sin((2 * np.pi * (turns % 1.0)).astype(np.float32))


def saw(turns, hertz):
    """A sawtooth without the digital fizz (polyBLEP)."""
    p = (turns % 1.0).astype(np.float32)
    d = np.maximum(np.broadcast_to(np.asarray(hertz, np.float32), p.shape) / RATE, 1e-6)
    y = 2 * p - 1
    a, b = p / d, (p - 1) / d
    y -= np.where(p < d, 2 * a - a * a - 1, 0)
    y -= np.where(p > 1 - d, b * b + 2 * b + 1, 0)
    return y


def stack(turns, hertz, partials):
    """Add up sines at multiples of a pitch. partials: ((multiple, loudness or envelope), ...)."""
    base, out = (2 * np.pi) * turns, np.zeros(len(turns), np.float32)
    wrapped = (base % (2 * np.pi)).astype(np.float32)         # whole multiples can start from the wrapped phase: faster
    top = float(np.max(hertz))
    for k, a in partials:
        if k * top < 17000:
            angle = k * wrapped if float(k).is_integer() else ((k * base) % (2 * np.pi)).astype(np.float32)
            out += np.sin(angle) * np.asarray(a, np.float32)
    return out


def hiss(rng, n):
    return rng.standard_normal(n, dtype=np.float32)


# -- rooms -----------------------------------------------------------------------
@functools.lru_cache(maxsize=8)
def _room(seconds, dark, seed):
    rng = dice("room", seed)
    n = samples(seconds * 1.1)
    t = clock(n)
    walls = np.stack([hiss(rng, n), hiss(rng, n)])
    low = eq(walls, ("lp", 900), ("hp", 180)) * np.exp(-6.9 * t / seconds)
    high = eq(walls, ("hp", 900), ("lp", dark)) * np.exp(-6.9 * t / (seconds * 0.55))
    out = (low + high) * ease(t / 0.012)
    return out / np.sqrt((out ** 2).sum(-1, keepdims=True))


def room(x, seconds=1.0, dark=6000, wrap=False, seed=1):
    """The echo alone, in stereo. A one-shot comes back longer by the echo."""
    walls = _room(seconds, dark, seed)
    x = np.broadcast_to(x, (2, x.shape[-1]))
    size = x.shape[-1] if wrap else _good_size(x.shape[-1] + walls.shape[-1])
    if walls.shape[-1] > size:
        raise ValueError("room longer than the loop")
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(walls, size), size)
    return (wet if wrap else wet[:, :x.shape[-1] + walls.shape[-1]]).astype(np.float32)


def add(*layers):
    """Lay sounds of different lengths together: each is a sound, or (sound, seconds late, loudness)."""
    layers = [(*l, *(0.0, 1.0)[len(l) - 1:]) if isinstance(l, tuple) else (l, 0.0, 1.0) for l in layers]
    out = np.zeros(max(samples(late) + len(s) for s, late, _ in layers), np.float32)
    for s, late, loud in layers:
        i = samples(late)
        out[i:i + len(s)] += s * loud
    return out


# -- loudness -------------------------------------------------------------------
def loudness(x, wrap=True):
    """Loudness the way ears weigh it, in dB, ignoring the quiet parts (like LUFS)."""
    y = eq(x, ("hp", 38, 0.5), ("high", 1500, 0.7, 4.0), wrap=wrap)
    power = np.square(np.atleast_2d(y)).sum(0)
    size = min(samples(0.4), len(power))
    blocks = power[:len(power) // size * size].reshape(-1, size).mean(1)
    loud = blocks[blocks > blocks.max() * 0.03]
    return 10 * np.log10(loud.mean() + 1e-20) - 0.7


def _hold(gain, reach, wrap):
    """Lowest gain nearby, then smoothed: dips begin before the peak that needs them."""
    pad = np.pad(gain, 2 * reach, mode="wrap" if wrap else "edge")
    low = np.lib.stride_tricks.sliding_window_view(pad, 2 * reach + 1).min(-1)
    w = np.hanning(2 * reach + 3)[1:-1]
    return np.convolve(low, w / w.sum(), "valid")


def limit(x, ceiling_db=-1.5, wrap=False):
    """Turn down only around peaks, so nothing goes over the ceiling."""
    n, step = x.shape[-1], 60
    top = np.abs(np.atleast_2d(x)).max(0)
    blocks = np.pad(top, (0, -n % step)).reshape(-1, step).max(1)
    gain = _hold(np.minimum(1, level(ceiling_db) / np.maximum(blocks, 1e-9)), 5, wrap)
    at = (np.arange(len(blocks)) + 0.5) * step
    smooth = np.interp(np.arange(n), at, gain, period=n if wrap and n % step == 0 else None)
    return (x * np.minimum(smooth, level(ceiling_db) / np.maximum(top, 1e-9))).astype(np.float32)


def glue(x, over_db=-20, ratio=2.5, wrap=True):
    """Slow, gentle compression of a whole mix."""
    n, step = x.shape[-1], 441
    power = np.square(np.atleast_2d(x)).mean(0)
    blocks = np.add.reduceat(power, np.arange(0, n, step)) / step
    w = np.hanning(33)
    pad = np.pad(blocks, 16, mode="wrap" if wrap else "edge")
    env = 10 * np.log10(np.convolve(pad, w / w.sum(), "valid") + 1e-12)
    cut = -np.maximum(env - over_db, 0) * (1 - 1 / ratio)
    at = (np.arange(len(blocks)) + 0.5) * step
    return (x * level(np.interp(np.arange(n), at, cut, period=n if wrap else None))).astype(np.float32)


def loudest(x, wrap=False):
    """Loudness of the loudest tenth of a second of a mono sound, in dB."""
    y = np.square(eq(x, ("hp", 38, 0.5), ("high", 1500, 0.7, 4.0), wrap=wrap), dtype=np.float64)
    size = samples(0.1)
    total = np.cumsum(np.pad(y, (1, size)))
    return 10 * np.log10(2 * (total[size:] - total[:-size]).max() / size + 1e-20) - 0.7


def finish(x, peak=-3.0, least=-9.5, most=-7.5, start=0.0008, end=0.02, tail=-58):
    """Make a one-shot ready for its file: no rumble, no dead air, no clicks, and about as loud as its fellows.

    Quiet, spiky sounds are driven into soft tape until they reach `least`; loud ones are turned down to `most`.
    """
    x = eq(x, ("hp", 34), ("low", 70, 0.7, -3))
    loud = np.flatnonzero(np.abs(x) > np.abs(x).max() * level(tail))
    x = fades(x[:min(len(x), loud[-1] + samples(end))], start, end)
    x = x / np.abs(x).max()
    for drive in (0, 1, 1.5, 2, 2.6, 3.2):
        y = (np.tanh(drive * x) / np.tanh(drive) if drive else x) * level(peak)
        if loudest(y) >= least:
            break
    return y * level(-np.clip(loudest(y) - most, 0, 2))


# -- files -----------------------------------------------------------------------
def save(file, x):
    """Write a 16-bit WAV, mono or stereo, replacing the old one in a single step."""
    x = np.atleast_2d(x)
    noise = dice("dither", x.shape).random((2, *x.shape), dtype=np.float32)
    ints = np.clip(np.round(x * 32767 + noise[0] - noise[1]), -32768, 32767).astype("<i2")
    os.makedirs(os.path.dirname(file), exist_ok=True)
    with wave.open(file + ".tmp", "wb") as f:
        f.setnchannels(len(x))
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(ints.T.tobytes())
    os.replace(file + ".tmp", file)
