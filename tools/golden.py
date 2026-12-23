"""Writes godot/tests/golden.json: what the pygame build does, for the Godot port to be checked against.

    python -m tools.golden
"""
import json
import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from mass import script
from mass.assets import ROOT, sheet
from mass.brawl.speech import Speech
from mass.cast import SHEETS
from mass.slowmo import GameTime

OUT = os.path.join(os.path.dirname(ROOT), "godot", "tests", "golden.json")


def frames():
    """[sheet, anim, seconds, heading, [x, y, w, h, ox, oy], offset x when flipped]"""
    out = []
    for name in SHEETS:
        s = sheet(name)
        with open(os.path.join(ROOT, "sprites", name + ".json"), encoding="utf-8") as f:
            table = json.load(f)
        for anim in SHEETS[name].anims:
            for t, heading in ((0.0, 0.0), (0.21, 1.0), (0.5, -2.0), (3.3, 4.0), (1.0, 7.5)):
                n = s.dirs(anim)
                cell = table[anim][round(heading / (2 * math.pi) * n) % n][s.index(anim, t)]
                img, off = s.frame(anim, t, heading)
                assert (img.get_width(), img.get_height(), *off) == tuple(cell[2:]), (name, anim)
                out.append([name, anim, t, heading, cell, s.frame(anim, t, heading, flip=True)[1][0]])
    return out


def timings():
    return {f"{n}/{a}": [sheet(n).length(a), sheet(n).contact(a)] for n in SHEETS for a in SHEETS[n].anims}


def speeches():
    return [{"line": s.line, "fires": s.fires, "words": [[w.text, w.at, w.big] for w in s.words]}
            for s in map(Speech, script.PUNCH_DIALOGUES)]


def clock():
    """A fixed run of steps with a freeze and two overlapping slow motions in it."""
    time, out = GameTime(), []
    for i in range(90):
        if i == 5:
            time.freeze(0.1)
        if i == 20:
            time.slow(0.2, 0.6)
        if i == 30:
            time.slow(0.5, 0.8, 0.4)
        out.append(time.step(1 / 60))
    return out


if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((64, 64))
    data = {"frames": frames(), "timings": timings(), "speeches": speeches(), "clock": clock()}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f)
    print({k: len(v) for k, v in data.items()})
