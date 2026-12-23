"""Every one-shot and engine in mass/cast.py. Big, daft, analogue. Each function returns one mono sound."""
from __future__ import annotations

import numpy as np

from bake.audio_dsp import (RATE, add, clock, curve, dice, ease, eq, fades, hiss, phase, room, samples, saw, sine,
                            stack, sweep, wander)
from bake.audio_instruments import (bell, boom as big_drum, brass, bulb_horn, clap, coconut as shell, cymbal, finger_whistle, gang,
                                    hertz, jalra, parai_high, parai_low, pluck, read, reed, shout, strings, thavil_left,
                                    thavil_right, throat)

EFFECTS = {}


def effect(f):
    EFFECTS[f.__name__] = f
    return f


def hall(x, seconds, wet, dark=5000):
    """Add echo and fold it to mono."""
    tail = room(x, seconds, dark).mean(0) * 1.4
    tail[:len(x)] += x / max(wet, 1e-6)
    return tail * wet


def gust(key, seconds, centre, width, loud):
    """Noise with a moving pitch. centre and loud: ((seconds, value), ...)."""
    n = samples(seconds)
    return sweep(hiss(dice(key), n), curve(centre, n), width) * curve(loud, n)


def thump(high, low, fall, ring, drive=2.0, seconds=0.6):
    """A body blow: a pitch that drops like a stone."""
    n = samples(seconds)
    t = clock(n)
    f = low + (high - low) * np.exp(-t / fall)
    return np.tanh(drive * sine(phase(f)) * np.exp(-t / ring) * ease(t / 0.0015))


def bits(key, seconds, count, make, bunch=0.25):
    """Many small impacts, most of them early."""
    rng = dice(key)
    return add(*((make(rng), float(min(rng.exponential(bunch), seconds)) if i else 0.0, rng.uniform(0.25, 1)) for i in range(count)))


def ping(rng, low, high, ring, partials=(1, 2.32, 4.25, 6.63)):
    """One struck shard, plate or chip."""
    f, r = np.exp(rng.uniform(np.log(low), np.log(high))), ring * rng.uniform(0.5, 1.5)
    n = samples(r * 5)
    return stack(phase(f, n), f, [(m, np.exp(-clock(n) * (1 + i * 0.6) / r) / (1 + i)) for i, m in enumerate(partials)])


# -- the fight ------------------------------------------------------------------------
def dish(key, seconds=0.2, top=6500, low=1100):
    """The 'dish' of dishyum: a slap of noise that rushes downwards."""
    return gust(key, seconds, ((0, top), (seconds, low)), 0.8, ((0, 0), (.002, 1), (.03, .75), (seconds, 0))) * 1.6


def yum(midi, seconds, seed):
    """The 'yum' of dishyum, by the man in the dubbing booth."""
    n = samples(seconds)
    t = clock(n) / seconds
    return throat(midi - 9 * t, ((0, "i"), (seconds * .3, "a"), (seconds * .75, "m")), ease(t / 0.12) * ease((1 - t) / 0.5),
                  0.98, 0.03, 0.2, seed=seed) * 0.5


@effect
def slap():
    n = samples(0.05)
    crack = eq(hiss(dice("slap"), n) * np.exp(-clock(n) / 0.006), ("bp", 1900, 0.6), ("high", 3000, 0.7, 5)) * 5
    x = add(np.tanh(crack), (np.tanh(crack), 0.011, 0.6), (clap(1, 3, 0.004), 0, 0.8), (dish("slap", 0.16, 7000, 1700), 0.004, 0.5),
            (thump(260, 120, 0.02, 0.035, seconds=0.25), 0, 0.5))
    return hall(add(x, (x, 0.105, 0.20)), 0.7, 0.35)


@effect
def punch():
    x = add((dish("punch"), 0, 1.0), (clap(2, 4, 0.004), 0, 0.7), (thump(230, 58, 0.035, 0.10), 0.012, 0.95), (yum(52, 0.30, 1), 0.05, 0.55))
    return hall(add(x, (x, 0.12, 0.22)), 0.7, 0.30)


@effect
def heavy():
    x = add((dish("heavy", 0.32, 8000, 500), 0, 1.0), (clap(3, 6, 0.007), 0, 0.8), (thump(200, 47, 0.06, 0.20, 3.5, 1.1), 0.012, 0.95),
            (parai_low(1), 0, 0.6), (yum(45, 0.45, 2), 0.06, 0.6), (gust("heavy2", 0.5, ((0, 300), (.5, 90)), 0.8, ((0, 1), (.5, 0))), 0.02, 0.8))
    return hall(np.tanh(1.3 * add(x, (x, 0.15, 0.28))), 1.4, 0.36)


@effect
def whoosh():
    x = gust("whoosh", 0.62, ((0, 260), (.22, 1500), (.34, 2600), (.62, 320)), 0.55, ((0, 0), (.16, .25), (.3, 1), (.38, .7), (.62, 0)))
    cloth = gust("cloth", 0.62, ((0, 900), (.3, 5200), (.62, 1500)), 0.7, ((0, 0), (.2, .15), (.31, .5), (.45, .1), (.62, 0)))
    n = samples(0.62)
    flutter = 1 + 0.35 * np.sin(2 * np.pi * 27 * clock(n)) * curve(((0, 1), (.62, .3)), n)      # the lungi
    return (x + cloth) * flutter


@effect
def launch():
    n = samples(1.25)
    t = clock(n)
    rise = 320 * 2 ** (2.6 * ease(t / 1.15)) * (1 + 0.018 * np.sin(2 * np.pi * 9 * t))
    slide = (sine(phase(rise)) + 0.18 * sine(2 * phase(rise)) + 0.10 * sine(3 * phase(rise))) * curve(((0, 0), (.05, .8), (.8, .55), (1.22, 0)), n)
    air = gust("launch", 1.25, ((0, 350), (.35, 2200), (1.2, 6000)), 0.7, ((0, 0), (.08, 1), (.5, .5), (1.2, 0)))
    x = add((dish("launch", 0.22, 7000, 700), 0, 1.0), (thump(260, 48, 0.05, 0.16, 3, 0.8), 0.006, 1.0), (clap(4, 4, 0.004), 0, 0.6),
            (slide, 0.05, 0.42), (air, 0.02, 0.75))
    return hall(x, 1.1, 0.35)


@effect
def thud():
    dust = gust("dust", 0.32, ((0, 1300), (.3, 300)), 1.0, ((0, 0), (.004, 1), (.07, .3), (.32, 0)))
    body = add((thump(150, 62, 0.03, 0.075, 3), 0, 0.9), (dust, 0, 1.0), (thump(105, 52, 0.02, 0.05), 0.12, 0.35), (dust, 0.12, 0.25))
    return hall(body, 0.4, 0.2, 4000)


@effect
def crash():
    metal = bits("metal", 0.7, 26, lambda r: ping(r, 280, 2600, 0.12, (1, 1.51, 2.27, 3.42, 4.9)), 0.13)
    wood = bits("wood", 0.6, 16, lambda r: shell(int(r.uniform(260, 900)), int(r.integers(9))), 0.16)
    shards = bits("shards", 1.0, 40, lambda r: ping(r, 2400, 8000, 0.05), 0.30)
    crunch = gust("crunch", 0.7, ((0, 3200), (.15, 1300), (.7, 500)), 1.2, ((0, 0), (.003, 1), (.12, .6), (.3, .22), (.7, 0)))
    crunch *= 0.6 + 0.4 * wander(dice("crumple"), len(crunch), 90)
    n = samples(1.5)
    lid = eq(ping(dice("lid"), 520, 530, 0.4, (1, 1.62, 2.41, 3.9)), ("hp", 300))[:n]           # one hubcap keeps going
    spin = 0.5 + 0.5 * np.sin(2 * np.pi * phase(curve(((0, 7), (1.5, 24)), len(lid))))
    x = add((np.tanh(metal), 0, 0.55), (wood, 0.01, 0.40), (shards, 0.03, 0.22), (crunch * 2.2, 0, 1.0), (thump(150, 44, 0.04, 0.14, 3), 0, 0.9),
            (lid * spin, 0.22, 0.22))
    return hall(x, 0.9, 0.3)


@effect
def boom():
    n = samples(2.6)
    t = clock(n)
    fire = sweep(hiss(dice("fire"), n), 90 + 2400 * np.exp(-t / 0.16), 1.3) * (np.exp(-t / 0.38) + 0.25 * np.exp(-t / 0.9)) * ease(t / 0.003)
    rumble = eq(hiss(dice("rumble"), n), ("lp", 110, 0.8)) * np.exp(-t / 0.7) * (1 + 0.6 * wander(dice("roll"), n, 11)) * 5
    debris = bits("debris", 1.9, 50, lambda r: ping(r, 900, 5200, 0.018), 0.55)
    x = add((thump(180, 40, 0.10, 0.36, 4.5, 2.0), 0, 0.8), (fire * 3.2, 0, 1.15), (rumble, 0, 0.7), (debris, 0.25, 0.10), (dish("boom", 0.3, 9000, 900), 0, 0.7))
    return hall(np.tanh(1.5 * x), 2.2, 0.35, 3000)


@effect
def coconut():
    return hall(add(shell(720), (shell(1010, 1), 0.052, 0.35), (thump(180, 90, 0.01, 0.025, seconds=0.15), 0, 0.35)), 0.35, 0.18)


@effect
def rip():
    """A shirt with more self-respect than its owner."""
    rng = dice("rip")
    n = samples(0.62)
    t = clock(n) / 0.62
    threads = np.zeros(n, np.float32)
    at = np.cumsum(rng.exponential(1, 500))
    at = (at / at[-1]) ** 0.75 * n * 0.93
    threads[at.astype(int)] = rng.uniform(-1, 1, 500) * rng.uniform(0.3, 1, 500)
    x = eq(threads, ("bp", 2600, 0.5), ("high", 3500, 0.7, 6)) * 5
    x += sweep(hiss(rng, n), 1300 + 3300 * t, 0.7) * (0.35 + 0.5 * np.abs(wander(rng, n, 60)))
    x *= curve(((0, 0), (.01, .8), (.30, .7), (.52, 1.2), (.575, 1.0), (.62, 0)), n)
    buttons = add(*((ping(rng, 1800, 3600, 0.02), s, 0.5) for s in (0.0, 0.10, 0.17, 0.33)))
    return hall(add(x, (buttons, 0.52, 0.55)), 0.4, 0.15)


@effect
def glass():
    first = bits("pane", 0.12, 26, lambda r: ping(r, 1700, 7500, 0.05), 0.03)
    falling = bits("tinkle", 1.1, 60, lambda r: ping(r, 2600, 9500, 0.05), 0.38)
    burst = gust("burst", 0.2, ((0, 7500), (.2, 4000)), 0.9, ((0, 0), (.002, 1), (.04, .4), (.2, 0)))
    return hall(add((first, 0, 0.6), (falling, 0.05, 0.42), (burst, 0, 1.0), (thump(300, 150, 0.01, 0.02, seconds=0.1), 0, 0.3)), 0.6, 0.25, 9000)


# -- the street --------------------------------------------------------------------------
@effect
def horn_auto():
    """Pom-pom."""
    x = add((bulb_horn(0, 0.16), 0), (bulb_horn(0, 0.26, 1), 0.23))
    return hall(x, 0.4, 0.15)


@effect
def horn_lorry():
    """The musical air horn: a tune nobody asked for, at a volume nobody can refuse."""
    tune = ((0, 65, .11), (.13, 69, .11), (.26, 72, .11), (.39, 77, .20), (.63, 72, .11), (.76, 74, .11), (.89, 77, .62))
    out = []
    for at, midi, long in tune:
        n = samples(long + 0.05)
        t = clock(n)
        env = ease(t / 0.022) * ease((long + 0.05 - t) / 0.05)
        voices = 0
        for up, loud in ((0, 1), (4 if midi in (65, 72, 77) else 3, 0.7), (-12, 0.8)):       # three trumpets on one tank of air
            f = float(hertz(midi + up)) * (0.94 + 0.06 * ease(t / 0.035) + 0.003 * np.sin(2 * np.pi * 7 * t))
            voices = voices + loud * stack(phase(f), f, [(k, env ** (1 + 0.1 * k) / k ** 0.35) for k in range(1, 26)])
        out.append((np.tanh(0.45 * eq(voices, ("peak", 900, 1.2, 6), ("peak", 2700, 1.4, 6), ("hp", 160), ("lp", 7000))), at, 1.0))
    return hall(add(*out), 0.9, 0.22)


@effect
def moo():
    n = samples(1.7)
    t = clock(n)
    pitch = curve(((0, 43), (.25, 46.5), (.7, 48), (1.15, 46), (1.7, 40)), n)
    loud = curve(((0, 0), (.15, .45), (.4, 1), (1.1, .9), (1.6, 0)), n)
    x = throat(pitch, ((0, "m"), (.22, "m"), (.5, "u"), (.9, "a"), (1.3, "o"), (1.7, "u")), loud, 1.5, 0.05, 0.35, 0.8, 4500, 5)
    return hall(x, 0.6, 0.12)


@effect
def skid():
    n = samples(0.85)
    t = clock(n)
    f = 1050 - 260 * ease(t / 0.8) + 45 * wander(dice("tyre"), n, 28)
    stick = 0.6 + 0.4 * wander(dice("stick"), n, 85)
    cry = sum(np.tanh(1.5 * sine(phase(f * r))) * a for r, a in ((1, 1), (1.31, .7), (1.98, .4)))
    x = (cry * 0.45 + sweep(hiss(dice("rubber"), n), f * 1.5, 0.6) * 1.5) * stick * curve(((0, 0), (.04, 1), (.5, .8), (.85, 0)), n)
    return hall(x, 0.4, 0.15)


@effect
def step():
    n = samples(0.11)
    grit = eq(hiss(dice("grit"), n), ("bp", 1500, 0.5)) * (np.exp(-clock(n) / 0.010) + 0.35 * np.exp(-((clock(n) - 0.045) / 0.012) ** 2))
    return add((grit * 1.5, 0), (thump(150, 75, 0.012, 0.022, 1.5, 0.11), 0, 0.7))


@effect
def wind():
    """One long gust that begins and ends in stillness, so it can also be played as a loop."""
    seconds = 5.0
    swell = ((0, 0), (.6, .18), (1.6, .75), (2.1, .55), (2.9, 1), (3.6, .6), (4.3, .3), (5, 0))
    low = gust("wind", seconds, ((0, 180), (.9, 260), (1.6, 420), (2.1, 330), (2.5, 480), (2.9, 620), (3.3, 520), (4, 260), (5, 190)), 0.5, swell)
    howl = gust("howl", seconds, ((0, 420), (.9, 500), (1.6, 820), (1.85, 700), (2.1, 640), (2.5, 960), (2.8, 1130), (3.1, 1080), (3.6, 760),
                                  (4.2, 600), (5, 420)), 0.07, swell) * 1.6
    sand = gust("sand", seconds, ((0, 3500), (2.9, 6000), (5, 3500)), 0.7, tuple((t, v * v * .16) for t, v in swell))
    return low + howl + sand


@effect
def pour():
    """Filter coffee pulled from a great height: the tumbler fills, so the note climbs."""
    rng = dice("pour")
    n = samples(2.0)
    t = clock(n)
    loud = curve(((0, 0), (.12, 1), (1.65, .85), (1.85, 0), (2, 0)), n)
    fill = 480 + 900 * (t / 1.9) ** 1.6
    stream = sweep(hiss(rng, n), fill, 0.28) * 1.2 + sweep(hiss(rng, n), fill * 3.1, 0.4) * 0.35
    x = stream * (0.7 + 0.3 * wander(rng, n, 24)) * loud
    drops = []
    for at in np.sort(rng.uniform(0.08, 1.75, 95)):                       # bubbles: tiny pings that rise as they burst
        m = samples(0.035)
        b = clock(m)
        f = float(np.interp(at, clock(n), fill)) * rng.uniform(0.9, 2.4)
        drops.append((sine(phase(f * (1 + 6 * b))) * np.exp(-b / 0.008), float(at), rng.uniform(0.15, 0.6)))
    return add((x, 0), (add(*drops), 0, 0.6), (bell(100, 0.5), 1.86, 0.22))


# -- the audience ------------------------------------------------------------------------------
@effect
def whistle():
    x = add((finger_whistle(0, 0.55), 0, 1.0), (finger_whistle(1, 0.62, 1), 0.34, 0.7), (finger_whistle(2, 0.5, 2), 0.16, 0.5))
    return hall(x, 0.9, 0.25)


@effect
def cheer():
    """First day, first show."""
    rng = dice("cheer")
    seconds = 3.0
    layers = []
    for i in range(70):
        word = ("aaa", "ooo", "aaa", "hey")[i % 4]
        at = float(np.clip(rng.exponential(0.35) if i < 45 else rng.uniform(0.3, 1.9), 0, 1.9))
        layers.append((shout(word, 57 + int(rng.integers(-4, 14)), 0.5 + 0.5 * int(rng.integers(0, 3)), 0.84 + 0.05 * int(rng.integers(0, 5)), i % 24), at, rng.uniform(0.3, 1)))
    claps = [(clap(int(rng.integers(8)), 5, 0.03), float(at), rng.uniform(0.2, 0.6)) for at in rng.uniform(0.15, 2.5, 46)]
    whistles = [(finger_whistle(i, 0.6, i), at, 0.55) for i, at in enumerate((0.22, 0.75, 1.15, 1.6))]
    crowd = add(*layers) / 5.0
    roar = gust("roar", seconds, ((0, 500), (.6, 950), (3, 600)), 1.0, ((0, 0), (.25, 1), (1.6, .7), (3, 0)))
    x = add((crowd, 0), (roar, 0, 0.9), (add(*claps), 0, 0.5), (add(*whistles), 0, 0.42))[:samples(seconds)]
    return hall(np.tanh(x) * curve(((0, 0), (.12, .7), (.4, 1), (1.7, .9), (3, 0)), len(x)), 1.3, 0.25)


@effect
def laugh():
    """HA. HA. HA. HA. HA."""
    layers = []
    for i, at in enumerate((0, .42, .82, 1.20, 1.56)):
        n = samples(0.40)
        t = clock(n)
        long = 0.27 if i < 4 else 0.36
        pitch = 50.5 - 0.6 * i + 2.5 * ease(t / 0.06) - 5 * ease((t - 0.1) / long)
        loud = ease((t - 0.055) / 0.03) * ease((long + 0.06 - t) / 0.16)
        x = throat(pitch, ((0, "a"), (long * .7, "a"), (long * 1.3, "o")), loud, 1.12, 0.05, 0.45, 0.8, 5500, i)
        h = sweep(hiss(dice("h", i), n), np.full(n, 1100.0), 0.9) * np.exp(-((t - 0.045) / 0.03) ** 2) * 0.55
        layers += [(eq(x, ("high", 1300, 0.7, 5), ("peak", 130, 1, 4)) + h, at, 1.0 + 0.06 * i)]
    return hall(np.tanh(0.5 * add(*layers)), 2.0, 0.42, 3800)


@effect
def thunder():
    n = samples(3.2)
    t = clock(n)
    rng = dice("thunder")
    crack = sweep(hiss(rng, n), 300 + 5200 * np.exp(-t / 0.10), 1.2) * np.exp(-t / 0.13) * (1 + 0.8 * wander(rng, n, 60)) * 3
    rolls = sum(a * np.exp(-((t - at) / w) ** 2) for at, w, a in ((.10, .12, 1), (.55, .22, .75), (1.05, .25, .55), (1.75, .45, .35)))
    rumble = eq(hiss(rng, n), ("lp", 160, 0.7), ("hp", 30)) * rolls * (1 + 0.7 * wander(rng, n, 16)) * 6
    mid = eq(hiss(rng, n), ("bp", 380, 0.6)) * rolls * (0.6 + 0.6 * wander(rng, n, 30)) * 1.4
    return hall(np.tanh(crack + rumble + mid), 2.5, 0.4, 2500)


# -- the background score, taking itself seriously ---------------------------------------------------
@effect
def dhan():
    """DHAN. The orchestra has seen the hero's foot."""
    layers = [(brass(m, 1.0, scoop=1.0), 0, 1.2) for m in (38, 45, 50, 57, 62, 65)]
    layers += [(strings(m, 1.3, 0.02), 0, 0.9) for m in (50, 57, 62, 69, 74)]
    layers += [(big_drum(1), 0, 1.6), (parai_low(1), 0, 2.0), (parai_low(2), 0.085, 1.2), (cymbal(2.2, 4), 0, 1.1),
               (gang("dhan", 50, 0.45, 12).mean(0), 0, 2.0)]
    x = add(*layers)
    return hall(np.tanh(0.45 * x) * curve(((0, 1), (.12, .9), (.5, .5), (1.4, .2), (2.2, .0)), len(x)), 2.2, 0.32)


@effect
def style():
    """Collar up, glasses on: a whip of cloth, a shine, and two drums that agree with him."""
    whip = gust("style", 0.26, ((0, 500), (.18, 4500), (.26, 2500)), 0.6, ((0, 0), (.17, 1), (.2, .5), (.26, 0)))
    n = samples(0.9)
    t = clock(n)
    shine = sum(sine(phase(f * (1 + 0.03 * ease(t / 0.3)))) * np.exp(-t / d) for f, d in ((2093, .3), (3136, .25), (4186, .2), (6272, .14))) * ease(t / 0.01)
    lick = reed(read("1 3 5 1'~ - - - -", "shanmugapriya", 74), 2300, 1, nasal=0.8)
    return hall(add((whip, 0, 1.3), (clap(5, 2, 0.002), 0.18, 0.5), (thavil_left(1), 0.19, 0.9), (parai_high(1), 0.19, 0.7), (thavil_left(2), 0.40, 1.0),
                    (parai_high(2), 0.40, 0.8), (shine, 0.40, 0.13), (lick, 0.22, 0.6)), 1.0, 0.3)


@effect
def meter_full():
    """The hero is about to say something."""
    roll = add(*((thavil_right(i % 4), 0.045 * i, 0.35 + 0.04 * i) for i in range(14)))
    rise = reed(read("1/ 2 3 4 5 6 7 1'! - - - - - -", "shanmugapriya", 69), 3700, 2)
    stabs = [(brass(m, 0.6, scoop=1.2), 0.63, 0.9) for m in (50, 57, 62, 66, 69)]
    shimmer = [(bell(m, 1.0), 0.63 + 0.05 * i, 0.3) for i, m in enumerate((86, 90, 93, 98))]
    swell = gust("full", 0.66, ((0, 700), (.63, 6000)), 0.6, ((0, 0), (.6, .8), (.66, 0)))
    return hall(np.tanh(0.6 * add((roll, 0, 0.8), (rise, 0, 0.9), (swell, 0, 0.8), (parai_low(3), 0.63, 1.2), (big_drum(3), 0.63, 0.8), (cymbal(1.5, 2), 0.63, 0.7), *stabs, *shimmer)), 1.4, 0.3)


# -- paper and buttons ------------------------------------------------------------------------------
@effect
def blip():
    return add((fades(thavil_right(2)[:samples(0.09)], 0, 0.05), 0, 0.5), (pluck(74, 0.16, 0.3), 0, 0.8))


@effect
def select():
    x = add((parai_high(3), 0, 0.5), (pluck(69, 0.5, 0.6), 0, 0.8), (pluck(76, 0.7, 0.6), 0.075, 1.0), (jalra(0.12), 0.075, 0.35), (thavil_left(3), 0.075, 0.5))
    return hall(x, 0.6, 0.2)


@effect
def typewriter():
    """One key. Played once per letter or two."""
    rng = dice("key")
    n = samples(0.045)
    tick = eq(hiss(rng, n) * np.exp(-clock(n) / 0.0022), ("bp", 3300, 0.9)) * 4
    return add((tick, 0), (ping(rng, 1900, 2000, 0.006), 0, 0.35), (thump(240, 160, 0.004, 0.010, 1.2, 0.045), 0.002, 0.4), (tick, 0.016, 0.22))


@effect
def phone():
    """A cheap ringtone version of the hero's own theme. Of course."""
    out = []
    tune = read("5 - 5 6 - 5 | 1' - 7 5 - . | 5 - 5 6 - 5 | 2' - 1' 1' - .", "keeravani", 86)
    for i, x in enumerate(tune):
        n = samples(x.long * 0.085 + 0.03)
        t = clock(n)
        f = float(hertz(x.midi))
        tone = np.tanh(3 * sine(phase(f, n))) * 0.6 + 0.4 * np.tanh(3 * sine(phase(f / 2, n)))
        out.append((tone * np.exp(-t / 0.16) * ease(t / 0.002) * ease((n / RATE - t) / 0.02), x.at * 0.085, 1.0))
    x = eq(add(*out), ("hp", 700), ("peak", 2800, 1.5, 6), ("lp", 7000))                # a speaker the size of a coin
    n = samples(2.05)
    buzz = eq(saw(phase(148, n), 148), ("bp", 300, 0.8)) * curve(((0, 0), (.02, 1), (.9, 1), (.95, 0), (1.1, 0), (1.12, 1), (2.0, 1), (2.05, 0)), n)
    return add((x, 0, 0.8), (buzz, 0, 0.22))


# -- engines: circles, so they never end ------------------------------------------------------------
def engine(key, seconds, beats, uneven, bangs, body, air):
    """Firing strokes around a loop. beats: strokes in the loop; bangs: how one stroke sounds, (hertz, ring, loudness);
    body: the filters of the whole machine; air: ((filter, ...), loudness, how much it puffs with each stroke)."""
    rng = dice(key)
    n = samples(seconds)
    train = np.zeros(n, np.float32)
    for i in range(beats):
        at = (i + rng.normal(0, uneven * 0.15)) * n / beats
        train[int(round(at)) % n] += 1 + rng.uniform(-uneven, uneven) - (0.35 * (i % 2) if uneven > 0.2 else 0)
    t = clock(n)
    stroke = sum(a * sine(phase(f * (1 + 0.5 * np.exp(-t / 0.006)))) * np.exp(-t / ring) for f, ring, a in bangs) * ease(t / 0.0012)
    x = np.fft.irfft(np.fft.rfft(train) * np.fft.rfft(stroke), n).astype(np.float32)
    puff = np.exp(-((np.arange(n) * beats / n) % 1.0) * 4).astype(np.float32)
    for bands, loud, follow in air:
        x += eq(hiss(rng, n), *bands, wrap=True) * loud * (1 - follow + follow * puff)
    return eq(np.tanh(x), *body, ("hp", 30), wrap=True)


def engine_auto():
    """Two strokes, one cylinder, no silencer: put-put-put-put."""
    return engine("auto", 2.0, 62, 0.28, ((155, 0.010, 1.1), (430, 0.007, 1.3), (930, 0.005, 1.2)),
                  (("peak", 230, 1.0, 2), ("peak", 820, 1.2, 9), ("lp", 5200)),
                  (((("bp", 2300, 0.8),), 0.22, 0.85), ((("bp", 5200, 1.0),), 0.05, 0.3)))


def engine_lorry():
    """Six tired cylinders and a loose bonnet."""
    return engine("lorry", 2.4, 96, 0.14, ((68, 0.022, 0.9), (150, 0.014, 0.9), (430, 0.006, 0.9), (1100, 0.002, 0.6)),
                  (("low", 90, 0.7, -3), ("peak", 360, 1.0, 7), ("lp", 4200)),
                  (((("bp", 700, 0.7),), 0.35, 0.5), ((("bp", 2600, 1.4),), 0.25, 0.9)))


LOOPS = {f.__name__: f for f in (engine_auto, engine_lorry)}
