"""The seven pieces of music, written out by hand. All melodies are original.

A Track is a circle of bars: whatever rings past the last bar is laid over the first, so it loops
without a seam. Patterns are strings, one character per step: X x o are loud to soft hits, r is a
double stroke, '.' is silence. Tunes are written in scale degrees (see audio_instruments.read).
"""
from __future__ import annotations

import numpy as np

from bake.audio_dsp import RATE, dice, eq, glue, level, limit, loudness, rms_db, room
from bake.audio_instruments import (bass, bell, boom, brass, bulb_horn, chenda, clap, coconut, cymbal, dholak, dholak_high, flute, gang,
                                    jalra, mridangam, organ, parai_high, parai_low, pluck, read, reed, shaker, stab,
                                    strings, tasha, thavil_left, thavil_right, urumi, vibes, whistler)

TARGET_DB = -18.0
HITS = {"X": 1.0, "x": 0.68, "o": 0.42, "r": 0.6}
QUALITY = {"": (0, 4, 7), "m": (0, 3, 7), "5": (0, 7), "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9), "7": (0, 4, 7, 10),
           "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10)}
ROOTS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def chord(name, low):
    """Midi pitches of a chord such as 'Bbm7', each placed in the octave above `low`."""
    kind = name[2:] if name[1:2] in ("b", "#") else name[1:]
    return sorted(low + (root_of(name, 0) + q - low) % 12 for q in QUALITY[kind])


def root_of(name, low):
    """The chord's root, in the octave above `low`."""
    return low + (ROOTS[name[0]] + {"b": -1, "#": 1}.get(name[1:2], 0) - low) % 12


class Track:
    def __init__(self, name, bars, per_bar, step):
        """step: samples per step, a whole number, so bars land on exact samples."""
        self.name, self.bars, self.per_bar, self.step = name, bars, per_bar, step
        self.n = bars * per_bar * step
        self.buses = {}
        self.rng = dice("track", name)

    def put(self, bus, sound, at, loud=1.0, pan=0.0):
        """Lay a sound on the circle, at a step counted from the start. pan -1..1."""
        out = self.buses.setdefault(bus, np.zeros((2, self.n), np.float32))
        if sound.ndim == 1:
            sides = np.sqrt([[(1 - pan) / 2], [(1 + pan) / 2]]).astype(np.float32) * np.float32(1.414 * loud)
            sound = sound[None] * sides
        else:
            sound = sound * np.float32(loud)
        i, done = int(round(at * self.step)) % self.n, 0
        while done < sound.shape[1]:
            part = sound[:, done:done + self.n - i]
            out[:, i:i + part.shape[1]] += part
            done, i = done + part.shape[1], 0

    def beat(self, bus, hit, pattern, bars, loud=1.0, pan=0.0, loose=0.004):
        """Repeat a drum pattern (one or more bars long) over a range of bars. hit(seed) makes one stroke."""
        pattern = pattern.replace(" ", "").replace("|", "")
        for s in range((bars.stop - bars.start) * self.per_bar):
            c = pattern[s % len(pattern)]
            if c == ".":
                continue
            for half in ((0, 0.5) if c == "r" else (0,)):
                late = self.rng.normal(0, loose) * RATE / self.step
                self.put(bus, hit(int(self.rng.integers(4))), bars.start * self.per_bar + s + half + late,
                         loud * HITS[c] * self.rng.uniform(0.88, 1.06), pan)

    def sing(self, bus, player, text, bar, scale, root, loud=1.0, pan=0.0, **manner):
        """A tune played in one breath by reed, flute or whistler."""
        self.put(bus, player(read(text, scale, root), self.step, **manner), bar * self.per_bar, loud, pan)

    def pick(self, bus, string, text, bar, scale, root, loud=1.0, pan=0.0, ring=0.5):
        """A tune played note by note. string(midi, seconds, how)."""
        for x in read(text, scale, root):
            late = self.rng.normal(0, 0.004) * RATE / self.step
            self.put(bus, string(x.midi, round(x.long * self.step / RATE + ring, 3), x.how), bar * self.per_bar + x.at + late,
                     loud * self.rng.uniform(0.85, 1) * (1.15 if "!" in x.how else 1), pan)

    def comp(self, bus, play, chords, pattern, bar, low, seconds=0.2, loud=1.0, pan=0.0, spread=0.0):
        """Chords (one per bar) struck in a rhythm. play(midi, seconds)."""
        for i, name in enumerate(chords.split()):
            for s, c in enumerate(pattern.replace(" ", "")):
                if c != ".":
                    for j, midi in enumerate(chord(name, low)):
                        self.put(bus, play(midi, seconds), (bar + i) * self.per_bar + s + j * spread, loud * HITS[c], pan + (j - 1) * 0.12)

    def low(self, bus, chords, pattern, bar, at=36, long=0.8, loud=1.0, **tone):
        """Bass line: R root, 5 fifth, 8 octave."""
        for i, name in enumerate(chords.split()):
            for s, c in enumerate(pattern.replace(" ", "")):
                if c != ".":
                    midi = root_of(name, at) + {"R": 0, "5": 7, "8": 12}[c]
                    self.put(bus, bass(midi, round(long * self.step / RATE, 3), **tone), (bar + i) * self.per_bar + s, loud)

    def mix(self, table, hall=1.4, wet=0.18, dark=6000, squeeze=2.5):
        """table: bus -> (loudness in dB beside the lead, echo 0..1, *filters). Returns the finished stereo loop."""
        if missing := set(self.buses) ^ set(table):
            raise ValueError(f"{self.name}: buses and mix table differ: {missing}")
        dry, echo = np.zeros((2, self.n), np.float32), np.zeros((2, self.n), np.float32)
        for bus, (db, send, *filters) in table.items():
            x = eq(self.buses[bus], *filters, wrap=True) if filters else self.buses[bus]
            x = x * np.float32(level(db - 20 - loudness(x)))
            dry += x
            echo += x * send
        out = dry + room(eq(echo, ("hp", 160), wrap=True), hall, dark, wrap=True) * wet * 4
        out = eq(out, ("hp", 32), wrap=True)
        out = glue(out * np.float32(level(TARGET_DB - rms_db(out))), over_db=-21, ratio=squeeze)
        for _ in range(4):                          # limiting takes a little away: put it back and look again
            out = limit(out * np.float32(level(TARGET_DB - rms_db(out))), -1.5, wrap=True)
        return out


def soft(midi, seconds, how=""):
    return pluck(midi, seconds, 0.45, how)


def kuthu(t, bars, loud=1.0):
    """The street-drum groove: dan-da-nak-ka, dan-da-nak-ka, with thavil chattering across it."""
    t.beat("low", parai_low, "X..x..X..x.x X..x.xX..X.x", bars, loud)
    t.beat("tak", parai_high, "..x..x..x..x ..x..x..x.xX", bars, loud, -0.35)
    t.beat("tak", parai_high, "...o.....o.. ...o.....oo.", bars, loud, 0.45)
    t.beat("thavil", thavil_right, "x.xo.xx.xo.x x.xo.xxoxxxr", bars, loud, 0.3)
    t.beat("thavil", thavil_left, "X.....x..X.. X..x..X.....", bars, loud, 0.1)


# -- the pieces ------------------------------------------------------------------------
def title():
    """Heroic: brass and nadaswaram over marching street drums, D minor, 120 beats a minute in threes."""
    t = Track("title", 20, 12, 7350)
    every = "Dm Bb C Dm  Dm Dm Bb C Dm Gm A A  F C Gm Dm  Bb C Dm A"
    fanfare = "1 - - 5 - - 5 - 4 3 - 4 | 6 - - - - - 5 - 4 3 - . | 4 - - 7b - - 7b - 1' 2' - 7b | 1' - - - - - 5 - - - . ."
    for x in read(fanfare, "keeravani", 62):
        for up, loud in ((0, 1.0), (-12, 0.8)):
            t.put("brass", brass(x.midi + up, round(x.long * t.step / RATE, 3)), x.at, loud, -0.15)
    t.sing("lead", reed, """
        5/ - - 5 - 6 5 - 4 3 - 4   | 5~ - - - - - 1' - 7 1' - -  | 6 - - 6 - 5 4 - 3 4 - 6     | 5 - 4 2 - 3 4~ - - - . .
        1' - - 1' - 2' 1' - 7 5 - 7 | 1' - 6 4 - 6 1' - 2' 3' - - | 2'^ - - 1' - 7 6 - 5 4 - 3 | 2 - 3 4 3 2 5~ - - - - .
        3' - - 3' - 2' 1' - 3' 5' - - | 5' - 4' 2' - 4' 5'^ - - 4' - . | 4' - - 4' - 3' 2' - 1' 6 - 1' | 1'~ - - - - - 5 - 6 7 - 1'
        2' - 1' 2' - 3' 4' - - 3' - 2' | 4' - 3' 4' - 5' 4' - 3' 2' - - | 1'/~ - - - - - - - . 1'! 1'! 1'! | 7 - 5 7 - 2' 5~ - - - - .""",
           4, "keeravani", 62)
    t.comp("strings", lambda m, s: strings(m, s), every, "X.....X.....", 0, 57, 0.95)
    t.comp("strings", lambda m, s: strings(m, s), every, "X...........", 0, 45, 1.9, 0.7)
    t.comp("brass", brass, "F C Gm Dm Bb C Dm A", "X..x.....x.x", 12, 58, 0.16, 0.8, 0.2)
    t.comp("brass", brass, "Dm Dm Bb C Dm Gm A A", "..........xX", 4, 58, 0.14, 0.7, 0.2)
    t.low("bass", every, "R.RR..5.R..5", 0, 33, 0.9)
    kuthu(t, range(0, 19))
    t.beat("low", parai_low, "X..X..XxXXXX", range(19, 20))
    t.beat("tak", parai_high, "..x..xrrrrrr", range(19, 20), 0.9, -0.2)
    t.beat("boom", boom, "X.....X..x..", range(0, 20))
    t.beat("clap", clap, "...X.....X..", range(4, 20))
    t.beat("jalra", lambda s: jalra(0.10, s), "x..x..x..x..", range(0, 20))
    for bar in (0, 4, 8, 12, 16):
        t.put("cymbal", cymbal(1.8, bar), bar * 12, 1, 0.3)
    for at in (9, 33, 45, 201, 225, 237):
        t.put("crowd", gang("hey", 57, 0.34, seed=at % 3), at)
    for at in (216, 222, 228, 231, 234):
        t.put("crowd", gang("ho", 50, 0.42, seed=at % 2), at, 0.9)
    return t.mix({"lead": (0, 0.8, ("peak", 3000, 1, -2)), "brass": (-2.5, 0.8), "strings": (-8, 0.9), "bass": (-4, 0.05),
                  "low": (-3, 0.35), "tak": (-6, 0.4), "thavil": (-5, 0.4), "boom": (-4.5, 0.5), "clap": (-8, 0.6),
                  "jalra": (-15, 0.3), "cymbal": (-14, 0.4), "crowd": (-6, 0.9)}, hall=1.9, wet=0.2)


def street():
    """Strolling and sunny: a man whistling with his hands behind his back, G major, 105 beats a minute in threes."""
    t = Track("street", 20, 12, 8400)
    every = "G Em C D G C D7 G  Em C G D Em C D D7  C G D7 G"
    t.sing("whistle", whistler, """
        5 - 6 5 - 3 2 - 3 5 - -  | 6 - 5 3 - 5 3 - - - . .   | 1' - 6 5 - 6 5 - 3 1 - 2 | 2 - 3 5 - 3 2~ - - - . .
        5 - 6 5 - 3 2 - 3 5 - 6  | 1' - 2' 1' - 6 1'/ - - - . . | 2'^ - 1' 6 - 5 6 - 5 3 - 2 | 1 - - 2 3 2 1 - - - . .""", 0, "major", 79)
    t.sing("reed", reed, """
        3' - - 2' - 1' 6 - 1' 3' - -  | 1' - 6 1' - 2' 1'~ - - - . . | 5' - 3' 2' - 3' 5'^ - 3' 2' - 1' | 2'/~ - - - - - . . . 5 - 6
        3' - - 2' - 1' 6 - 5 6 - -  | 1' - 6 5 - 3 6 - 5 1' - - | 2' - 3' 2' - 1' 6 - 1' 2' - 6 | 6 - 5 3 - 5 2~ - - - . .""",
           8, "major", 67, players=1, nasal=0.7)
    again = "6 - 1' 6 - 5 3 - 5 6 - - | 5 - 3 2 - 3 5 - - - . . | 2' - 1' 6 - 5 3 - 5 2 - 3 | 1 - - 1' - 5 1'/ - - - . ."
    t.sing("whistle", whistler, again, 16, "major", 79, seed=2)
    t.pick("veena", soft, again, 16, "major", 67, 0.9, -0.3)
    t.pick("veena", soft, """
        . . . . . . . . . . . . | . . . . . . . . 5 6~ - - | . . . . . . . . . . . . | . . . . . . . . 5 6 5 3
        . . . . . . . . . . . . | . . . . . . . . 5 6 - 1'~ | . . . . . . . . . . . . | . . . . . . . 5 6 1' - 2'""", 0, "major", 67, 1, -0.3)
    t.comp("strum", soft, every, "...x..o..x.o", 0, 57, 0.7, 1, 0.25, spread=0.05)
    t.low("bass", every, "R..5..R..5.8", 0, 36, 1.6, bright=600)
    t.beat("drum", dholak, "X....xX..x.. X..x..X....x", range(0, 20), 1, -0.1)
    t.beat("high", dholak_high, "..x..x..x.xo ..x.ox..x.xx", range(0, 20), 1, 0.2)
    t.beat("clap", lambda s: clap(s, 5, 0.012), "...x.....x..", range(8, 20), 1, 0.1)
    t.beat("shaker", shaker, "x.ox.ox.ox.o", range(0, 20), 1, 0.45)
    t.beat("jalra", lambda s: jalra(0.12, s), "x.....x.....", range(8, 16), 1, -0.45)
    for at in (45, 47, 141, 143):                   # a bicycle, somewhere
        t.put("bell", bell(91, 0.7), at, 1, 0.7)
    for bar in (7, 15):
        t.beat("high", dholak_high, "......xxxrrr", range(bar, bar + 1), 0.8, 0.2)
    return t.mix({"whistle": (0, 0.7), "reed": (-1, 0.7, ("lp", 7000)), "veena": (-4, 0.4), "strum": (-7, 0.4), "bass": (-3, 0.05),
                  "drum": (-3, 0.2), "high": (-6, 0.25), "clap": (-10, 0.5), "shaker": (-17, 0.1), "jalra": (-17, 0.3),
                  "bell": (-14, 0.8)}, hall=1.0, wet=0.14)


def chase():
    """Frantic: chattering strings, rolling kettle drums and a rubber horn, E minor with sharp edges, 168 beats a minute."""
    t = Track("chase", 32, 12, 5250)
    t.sing("lead", reed, """
        1' - 1' 1' - 7 1' - 2' 3' - 2' | 1' - 7 6 - 5 6 - 5 4 - - | 5 - 5 5 - 4 5 - 6 7 - 6 | 5 - 4 3 - 2 1 - - - . .
        1 2 3 2 3 4 3 4 5 4 5 6 | 5 6 7 6 7 1' 7 1' 2' 1' 2' 3' | 2' - 1' 7 - 1' 2' - 1' 7 - 6 | 5~ - - - - - 4 5 6 7 - .""",
           0, "simhendra", 64, slide=0.03)
    t.sing("lead", reed, """
        . . . . . . . . . . . . | . . . . . . 4 5 6 7 1' 2' | . . . . . . . . . . . . | . . . . . . 3 4 5 6 7 1'
        . . . . . . . . . . . . | . . . . . . 7 1' 2' 3' 4' 5' | 3' - 2' 1' - 7 6 - 5 4 - 3 | 2 3 4 5 6 7 1'~ - - - . .""",
           8, "simhendra", 67, slide=0.03, seed=1)
    t.sing("lead", reed, """
        3' - 3' 3' - 2' 3' - 4' 5' - 4' | 3' - 2' 1' - 7 1'~ - - - - - | 2' - 2' 2' - 1' 2' - 3' 4' - 3' | 2' - 1' 7 - 6 7~ - - - - -
        1' 7 6 7 6 5 6 5 4 5 4 3 | 4 3 2 3 2 1 2 3 4 5 6 7 | 1'! . 1'! 1'! . 1'! 1'! . 1' 2' 3' 4' | 5'/~ - - - - - 5' 4' 3' 2' 1' 7""",
           24, "simhendra", 64, slide=0.03, seed=2)
    for x in read("""
        1' - - 5 - - 3 - 4 5 - - | 6 - 5 4 - 3 4 - - . . . | 4 - - 3 - - 2 - 3 4 - - | 5 - 4 3 - 2 3 - - . . .
        1' - - 5 - - 6 - 7 1' - - | 2' - 1' 7 - 6 7 - - . . . | 3' - 2' 1' - 7 6 - 5 4 - 3 | 2 - 2 5 - 5 7 - 7 2' - -""", "simhendra", 55):
        t.put("brass", brass(x.midi, round(x.long * t.step / RATE, 3)), 96 + x.at, 1, -0.2)
        t.put("brass", brass(x.midi + 12, round(x.long * t.step / RATE, 3)), 96 + x.at, 0.6, 0.2)
    figures = ("1 1 5 1 1 6 1 1 5 1 4 3", "1 1 5 1 1 7 1 1 6 5 4 2")
    for bar in range(32):
        key = 55 if 8 <= bar < 16 else 52
        if 16 <= bar < 20:                       # the strings hold their breath, then creep up
            continue
        key += (bar - 20) if 20 <= bar < 24 else 0
        t.pick("strings", lambda m, s, how: stab(m), figures[bar % 2], bar, "simhendra", key, 1, 0.3)
        t.pick("strings", lambda m, s, how: stab(m + 12), figures[bar % 2], bar, "simhendra", key, 0.6, -0.35)
    t.low("bass", "E5 E5 B5 E5 E5 E5 B5 B5", "R.RR.RR.RR.8", 0, 33, 0.8)
    t.low("bass", "G5 G5 Eb5 Eb5 G5 D5 Eb5 D5", "R.RR.RR.RR.8", 8, 33, 0.8)
    t.low("bass", "E5 E5 E5 E5 E5 F5 Gb5 G5", "R.....R.....", 16, 33, 1.5)
    t.low("bass", "E5 E5 B5 B5 C5 C5 E5 B5", "R.RR.RR.RR.8", 24, 33, 0.8)
    t.comp("hits", brass, "Em Em B Em Em Em B B", "X........x..", 0, 58, 0.12)
    t.comp("hits", brass, "Em Em B B C C Em B", "X..x..X.....", 24, 58, 0.12)
    busy = list(range(0, 16)) + list(range(20, 32))
    for bar in busy:
        full = range(bar, bar + 1)
        t.beat("low", parai_low, "X..X..X..X.x" if bar % 2 else "X..X.xX..X..", full)
        t.beat("tasha", tasha, "xoxxoxxoxxox" if bar % 4 < 3 else "xoxxoxrrrrrr", full, 1, 0.25, 0.002)
        t.beat("thavil", thavil_right, "x.xxxx.xxxxx" if bar % 2 else "xx.xx.xxx.xx", full, 1, -0.3)
    t.beat("low", parai_low, "X.....X..... X..x..X..xxx", range(16, 20))
    t.beat("thavil", thavil_right, "xrxxrxxrxrrr x.xx.xrrrrrr", range(16, 20), 1.1, -0.2)
    t.beat("thavil", thavil_left, "X.....X..X..", range(0, 32), 1, 0.1)
    t.beat("boom", boom, "X...........", range(0, 32))
    t.beat("clap", clap, "...X.....X..", range(8, 32))
    t.beat("shaker", shaker, "xoxxoxxoxxox", range(0, 32), 1, 0.5, 0.002)
    for bar in range(16, 24):                       # get out of the way
        for at, kind in ((0, 0), (2, 1), (6, 0)) if bar % 2 == 0 else ((0, 1), (3, 1), (6, 0), (9, 0)):
            t.put("horn", bulb_horn(kind), bar * 12 + at, 1, 0.4 if bar % 4 < 2 else -0.4)
    for bar in (16, 18, 20, 22, 23, 28, 29):
        t.put("crowd", gang("hey", 58, 0.28, seed=bar % 3), bar * 12 + 9)
    for bar in (0, 8, 16, 24):
        t.put("cymbal", cymbal(1.5, bar), bar * 12, 1, -0.3)
    return t.mix({"lead": (0, 0.6, ("peak", 3000, 1, -2)), "brass": (-1, 0.7), "strings": (-6, 0.4), "bass": (-3.5, 0.03),
                  "hits": (-7, 0.7), "low": (-3, 0.25), "tasha": (-9, 0.3), "thavil": (-6, 0.3), "boom": (-5, 0.4), "clap": (-10, 0.5),
                  "shaker": (-20, 0.1), "horn": (-3, 0.5), "crowd": (-6, 0.8), "cymbal": (-15, 0.4)}, hall=1.2, wet=0.15)


def stall():
    """Gentle: veena and flute over a drone at a coffee stall. The raga is Kapi, because the coffee is kaapi. 75 beats a minute."""
    t = Track("stall", 12, 16, 8820)
    every = "Cm F Bb Cm Cm F G Cm Cm F Gm Cm"
    t.pick("veena", soft, """
        1 - - 2 4 - 5 - 4 - 3~ - - 2 1 - | 2/ - - - 4 - 5 - 6~ - - - 5 - - - | 7 - 6 - 7 - 6 5 4 - 5 - 4 3 2 - | 1 - - - 7, - 1 2 1 - - - . . . .
        5 - . . . . . . . . . . . . . . | . . . . . . . . . . 1 2 4 - 5 - | . . . . . . . . . . . . . . . . | . . . . . . . . . . 5 6 5 4 3 2
        5 - - 6 5 - 4 - 3~ - - 2 1 - 2 - | 4 - 5 - 4 - 3 2 4~ - - - . . . . | 2 - 4 - 5 - 6 5 4 - 3 - 2 - 7, - | 1 - - - - - - - . . 1 2 4 - 5\\ -""",
           0, "kapi", 60, 1, -0.2, ring=1.0)
    t.sing("flute", flute, """
        . . 5 - 7# - 1' - - - 2' 1' 7 - 6 - | 5 - 6 - 7 6 5 - 4~ - - - - - . . | 2 - 4 - 5 - 7# - 1'/ - 2' - 3'~ - 2' - | 1' - - - - - 7 6 5 - - - . . . .
        1' - - - - - . . 5 - 7# 1' 2' - - - | 4'^ - 3' 2' 1' - 7 6 4 - 5 6 - - . . | 7 - - 6 5 - - - 4 - 5 - 7 - - - | 1'~ - - - - - - - - - . . . . . .""",
           4, "kapi", 72, slide=0.08)
    for bar in range(12):                           # the drone: four strings, slowly, for ever
        for at, midi in ((0, 43), (4, 60), (8, 60), (12, 48)):
            t.put("drone", pluck(midi, 3.4, 1.0, seed=bar % 3), bar * 16 + at, 1, (at - 6) / 14)
    t.comp("strings", lambda m, s: strings(m, s, 0.7), every, "X...............", 0, 55, 3.0)
    t.low("bass", every, "R.....5.R.......", 0, 36, 5.0, grit=0.9, bright=380)
    t.beat("tham", lambda s: mridangam("tham", 130.8, s), "x.....o...x..... x...o.....x...o.", range(0, 12), 1, 0.15)
    t.beat("na", lambda s: mridangam("na", 130.8, s), "..x.o...x..o.xo. ..o.x..ox...xooo", range(0, 12), 1, 0.25)
    t.beat("thom", lambda s: mridangam("thom", 130.8, s), "x.......x.....o.", range(0, 12), 1, 0.05)
    t.beat("jalra", lambda s: jalra(0.22, s), "x.......o.......", range(4, 12), 1, 0.4)
    for at, midi in ((30, 98), (31.5, 96), (92, 98), (158, 96), (159, 98)):      # steel tumblers
        t.put("clink", bell(midi, 0.6), at, 1, 0.6)
    return t.mix({"veena": (0, 0.6), "flute": (-0.5, 0.9), "drone": (-11, 0.6), "strings": (-13, 0.8, ("lp", 2600)), "bass": (-8, 0.05),
                  "tham": (-7, 0.3), "na": (-11, 0.3), "thom": (-7, 0.2), "jalra": (-20, 0.5), "clink": (-19, 0.9)},
                 hall=1.7, wet=0.2, dark=5000, squeeze=1.7)


def brawl():
    """Heavy kuthu: every drum in the street, D with a sharp fourth, 144 beats a minute."""
    t = Track("brawl", 28, 12, 6125)
    t.sing("lead", reed, """
        5 - 5 5 - 4 5 - 6 5 - -  | 5 - 4 3 - 2 3~ - - - . . | 3 - 3 3 - 2 3 - 4 5 - - | 4 - 3 2 - 1 2~ - - 1 - .
        5 - 5 6 - 5 7 - 6 5 - -  | 1' - 7 6 - 5 4~ - - 5 - . | 1'^ - - 7 - 6 5 - 4 3 - 2 | 1 - 2 3 2 1 1~ - - - . .""",
           4, "shanmugapriya", 69)
    t.sing("lead", reed, """
        1' - - 1' 2' 1' 7 - 6 7 - -  | 5 - 6 7 - 1' 5~ - - - - .  | 2' - - 2' 3' 2' 1' - 7 1' - - | 7 - 6 5 - 4 5~ - - - - .
        3'/ - 2' 1' - 7 1' - 7 6 - 5 | 6 - 5 4 - 3 4 - 3 2 - .   | 1 - 3 5 - 1' 7 - 6 5 4 3     | 2 3 4 5 6 7 1'~ - - - . .
        1'! - 1'! 1'! - . 5! - 5! 5! - . | 3'! - 3'! 2'! - . 1'! - - - . . | 1' 7 6 7 6 5 6 5 4 5 4 3 | 2 1 2 3 4 5 1'~ - - - . .""",
           16, "shanmugapriya", 69, seed=3)
    riff = "1! . 1 1 . 5, 1 . 1 3! . 2"
    turn = "1! . 1 1 . 7, 1 . 4 3! 2 7,"
    for bar in range(28):
        text = turn if bar % 4 == 3 else riff
        if 12 <= bar < 16:
            text = "1! . . . . . 1 . 1 3! . 2"
        t.pick("bass", lambda m, s, how: bass(m, s, grit=2.6, bright=1300), text, bar, "shanmugapriya", 38, ring=0.0)
        if bar >= 16 or bar < 4:
            t.pick("riff", lambda m, s, how: brass(m, s), text, bar, "shanmugapriya", 50, 1, 0.25, ring=0.02)
    t.comp("hits", brass, "Dm D5 Dm D5 Dm Bb Bb D5", "..........xX", 4, 62, 0.10, 1, -0.25)
    t.comp("hits", brass, "Dm Dm Bb Dm Bb Bb Dm D5 Dm Bb Dm D5", "X.....X...x.", 16, 62, 0.12, 1, -0.25)
    kuthu(t, range(0, 27))
    t.beat("tasha", tasha, "x.ox.ox.ox.o", range(0, 27), 1, 0.3, 0.002)
    t.beat("tasha", tasha, "......rrrrrr", range(11, 12), 1.1, 0.3, 0.002)
    t.beat("tasha", tasha, "rrrrrrrrrrrr", range(27, 28), 1.1, 0.3, 0.002)
    t.beat("low", parai_low, "X..X..XXXXXX", range(27, 28), 1.1)
    t.beat("tak", parai_high, "..x..xXxXxXx", range(27, 28), 1.1, -0.2)
    t.beat("thavil", thavil_right, "xrxrxxrrxrxx xxrxrxrrrrrr", range(12, 16), 1.2, 0.2)
    t.beat("boom", boom, "X.....X..... X.....X..X..", range(0, 28))
    t.beat("clap", clap, "...X.....X..", range(0, 28), 1, 0)
    t.beat("clap", lambda s: clap(s, 14, 0.022), "X..X..X..X..", range(12, 16), 0.9)
    t.beat("jalra", lambda s: jalra(0.08, s), "x..x..x..x..", range(0, 28), 1, -0.5)
    for bar in range(12, 16):
        t.put("urumi", urumi(0.42, seed=bar % 2), bar * 12, 1, -0.2)
        t.put("urumi", urumi(0.62, 80, 170, seed=bar % 2), bar * 12 + 5, 0.9, 0.2)
    heys = [b * 12 + a for b in (0, 1, 2, 12, 13, 14) for a in (6, 9)] + [b * 12 + 9 for b in (3, 7, 11, 15, 17, 19, 21, 23, 24, 25)]
    for at in heys:
        t.put("crowd", gang("hey", 57, 0.30, 13, seed=at % 4), at)
    for bar in (24, 25):
        for at in (0, 3, 6):
            t.put("crowd", gang("oi", 52, 0.26, 13, seed=at % 2), bar * 12 + at, 0.9)
    for bar in (0, 4, 8, 16, 24):
        t.put("cymbal", cymbal(1.6, bar), bar * 12, 1, 0.3)
    return t.mix({"lead": (0, 0.6, ("peak", 3000, 1, -2)), "bass": (-3, 0.03), "riff": (-6, 0.5), "hits": (-7, 0.6), "low": (-0.5, 0.3),
                  "tak": (-3.5, 0.35), "thavil": (-4, 0.3), "tasha": (-12, 0.3), "boom": (-2.5, 0.35), "clap": (-7, 0.5),
                  "jalra": (-18, 0.2), "urumi": (-4, 0.5), "crowd": (-4, 0.8), "cymbal": (-16, 0.4)}, hall=1.3, wet=0.16, squeeze=3)


def boss():
    """Menacing: huge drums, a chanting godown and one coconut being knocked. C with a flat second, 90 beats a minute."""
    t = Track("boss", 16, 16, 7350)
    t.sing("lead", reed, """
        1~ - - - - - 2 - 3/ - - - 2 - 1 - | 2~ - - - - - - - 1 - 7, - 1 - - - | 5~ - - - - - 4 - 6 - - - 5 - 4 - | 3~ - - - 4 - 3 - 2 - - - - - . .
        5 - - - 6 - 7 - 1'~ - - - - - 7 - | 6 - - - 5 - 4 - 5~ - - - - - . . | 2' - 1' - 7 - 1' - 6 - 5 - 4 - 3 - | 2~ - - - - - - - 1 - - - - - . .
        1' - - 1' 2' - 1' - 7 - 6 - 5 - - - | 6 - - 6 7 - 6 - 5 - 4 - 3 - - - | 4 - - 4 5 - 6 - 7 - 1' - 2' - - - | 1'/~ - - - - - - - 3 - 2 - 1 - 7, -""",
           4, "mayamalava", 60, slide=0.09, shake=1.0, speed=4.8)
    riffs = ("1! - . 1 . . 2 - 1 - . . 7, - 5, -", "1! - . 1 . . 2 - 3 - 2 - 1 - 7, -")
    for bar in range(16):
        t.pick("bass", lambda m, s, how: bass(m, s, grit=3.0, bright=900), riffs[bar % 2], bar, "mayamalava", 36, ring=0.02)
        t.pick("riff", lambda m, s, how: brass(m, s, scoop=1.4), riffs[bar % 2], bar, "mayamalava", 48, 1 if bar % 8 < 6 else 1.15, -0.2, ring=0.03)
        if bar >= 12:
            t.pick("riff", lambda m, s, how: brass(m, s, scoop=1.4), riffs[bar % 2], bar, "mayamalava", 60, 0.7, 0.3, ring=0.03)
    t.comp("strings", lambda m, s: strings(m, s, 0.25, shiver=0.7), "C5 Db C5 Db C5 Db Fm C5 C5 Fm Db C5 C5 Fm Db C5", "X...............", 0, 55, 2.6)
    t.beat("boom", boom, "X.......x.X..... X.....x...X...x.", range(0, 16))
    t.beat("low", parai_low, "X..x..X...X.x... X..x..X...X.xxxx", range(0, 12))
    t.beat("low", parai_low, "X.xxX.x.X.xxX.xx", range(12, 16))
    t.beat("left", thavil_left, "....X.......X...", range(0, 16), 1, 0.1)
    t.beat("chenda", chenda, "................ ............xxrr", range(0, 4), 1, 0.35, 0.002)
    t.beat("chenda", chenda, "x...x...x...x.xo x...x...x.xoxrrr", range(4, 12), 1, 0.35, 0.002)
    t.beat("chenda", chenda, "xoxxxoxxxoxxxrrr", range(12, 16), 1.1, 0.35, 0.002)
    t.beat("clap", lambda s: clap(s, 16, 0.024), "....X.......X...", range(4, 16))
    t.beat("coconut", lambda s: coconut(720, s), "x..x..x...x.x...", range(0, 16), 1, -0.45, 0.002)
    t.beat("coconut", lambda s: coconut(980, s), ".......x.....o..", range(0, 16), 1, 0.45, 0.002)
    for bar in range(0, 16, 2):
        t.put("choir", gang("ho", 48, 0.85, 14, seed=bar % 4), bar * 16, 1)
        for at in (24, 26, 28):                      # the drums laugh. HO. HO. HO.
            t.put("choir", gang("ho", 48 + (at - 24) / 2, 0.22, 14, seed=1), bar * 16 + at, 0.85)
    for bar in (3, 7, 11):
        t.put("urumi", urumi(0.9, 58, 130), bar * 16 + 8, 1, -0.2)
    for bar in (0, 4, 8, 12):
        t.put("cymbal", cymbal(2.4, bar), bar * 16, 1, 0.2)
    return t.mix({"lead": (0, 0.8, ("lp", 7000)), "bass": (-3.5, 0.03), "riff": (-3, 0.7), "strings": (-10, 0.8), "boom": (-1, 0.6),
                  "low": (-3, 0.45), "left": (-5, 0.4), "chenda": (-5, 0.4), "clap": (-7, 0.8), "coconut": (-10, 0.5), "choir": (-3, 1.0),
                  "urumi": (-7, 0.6), "cymbal": (-16, 0.5)}, hall=2.4, wet=0.22, dark=4500, squeeze=3)


def interval():
    """Cheesy lounge for buying a samosa: vibraphone, home organ, rhythm box, F major, 105 beats a minute."""
    t = Track("interval", 16, 16, 6300)
    every = "Fmaj7 Dm7 Gm7 C7 Am7 D7 Gm7 C7 Bbmaj7 Bbm6 Am7 D7 Gm7 C7 F6 C7"
    t.pick("vibes", lambda m, s, how: vibes(m, s), """
        . . 5 - 3 - 5 - 7 - - 6 - - 5 - | 6 - - - - - 3 - 6 - - 5 - - 3 - | . . 2 - 4 - 6 - 1' - - 2' - - 1' - | 7 - - - - - - - . . 5 6 5 - 2 -
        . . 3 - 5 - 7 - 2' - - 1' - - 7 - | 6 - 1#' - 6 - - - 5 - - - 3 - - - | 4 - - 5 6 - - 1' 2' - - 1' 6 - 4 - | 2' - - 7 5 - - - 4 - 3 - 2 - - -""",
           0, "major", 65, ring=0.7)
    t.sing("reed", reed, """
        6 - - - 1' - - 3' - - 2' - 1' - - - | 6b - - - 1' - - 2' - - 1' - 6b - - - | 5 - - - 7 - - 2' - - 1' - 7 - - - | 3' - - - 1#' - - 6 - - 5 - 6~ - - -""",
           8, "major", 65, players=1, nasal=0.45, slide=0.11, vibrato=0.35)        # a nadaswaram on its best behaviour
    t.pick("vibes", lambda m, s, how: vibes(m, s), """
        . . 2' - 1' - 6 - 4 - 6 - 1' - 2' - | 4' - - 3' 2' - - - 7 - 1' - 2' - - - | 1' - - - - - - - . . 5 - 6 - 1' - | 2' - 7 - 5 - 4 - . . . . . . . .""",
           12, "major", 65, ring=0.7)
    t.comp("organ", organ, every, "X.....x...x.....", 0, 57, 0.30, 1, -0.3)
    t.low("bass", every, "R.....5.5.....R.", 0, 33, 4.5, grit=1.0, bright=450)
    t.beat("rim", lambda s: coconut(1500, s), "x..x..x...x..x..", range(0, 15), 1, 0.35, 0.001)
    t.beat("shaker", shaker, "xoxoxoxoxoxoxoxo", range(0, 16), 1, -0.4, 0.001)
    t.beat("kick", dholak, "X.....xx......x.", range(0, 16), 1, 0, 0.001)
    t.beat("brush", lambda s: shaker(s, 0.16), "....x.......x...", range(0, 16), 1, 0.1, 0.001)
    t.beat("na", lambda s: mridangam("na", 174.6, s), "..........x..xo. ......o...x.xxo.", range(8, 16), 1, 0.4)
    t.comp("ending", brass, "C7", "........X.X.X...", 15, 60, 0.12)               # cha cha cha
    t.beat("rim", lambda s: coconut(1500, s), "x..x..x.X.X.X...", range(15, 16), 1, 0.35, 0.001)
    for bar in range(3, 16, 4):
        for i, midi in enumerate((77, 81, 84, 89)):
            t.put("bell", bell(midi, 1.0), bar * 16 + 12 + i * 0.5, 1, 0.5)
    return t.mix({"vibes": (0, 0.7), "reed": (-2, 0.7, ("lp", 5000)), "organ": (-6, 0.4, ("lp", 4500)), "bass": (-4, 0.03), "rim": (-12, 0.4),
                  "shaker": (-19, 0.1), "kick": (-6, 0.1), "brush": (-15, 0.3), "na": (-11, 0.3), "ending": (-4, 0.7), "bell": (-14, 0.8)},
                 hall=1.3, wet=0.16, squeeze=2)


MUSIC = {f.__name__: f for f in (title, street, chase, stall, brawl, boss, interval)}
