"""Sprites for the first-person reels: the same models as everywhere else, seen from head height.

    python -m bake.eye                    # every sheet below (WORKERS=n to choose how many processes)
    python -m bake.eye husk_eye punch     # redo some animations of one sheet

The city sheets were painted from 30 degrees above, which shows the tops of heads and vehicles once the
camera comes down to the ground. These are only for Godot, so their contract is here and not in
mass/cast.py; bake/export_godot.py sends both across.
"""
from __future__ import annotations

import os
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from bake import extras, foes, oil, sdf, sheet, velu
from mass.cast import Anim, Spec

EYE = 75.0                                       # pixels per metre: one to one at arm's length on a 240-line screen
VIEW = sdf.View(sdf.ISO.az, 6)                   # same compass angle as the city, so headings mean the same
LOOK = dict(zoom=1, strokes=(13, 7, 4), ink=0.6)
DIRS = 8

SHEETS = {
    "husk_eye": Spec(EYE, DIRS, (0.7, 1.9), (96, 74, 48), dict(
        idle=Anim(4, 5, True), run=Anim(8, 14, True), punch=Anim(6, 14, contact=3), hurt=Anim(4, 14),
        tumble=Anim(8, 14, True), down=Anim(1), taunt=Anim(6, 8, True))),
    "velu_eye": Spec(EYE, DIRS, (0.7, 2.0), (244, 178, 40), dict(
        idle=Anim(6, 6, True), tumble=Anim(8, 14, True))),
    "cow_eye": Spec(EYE, DIRS, (2.0, 1.5), (225, 215, 195), dict(idle=Anim(8, 4, True))),
}


def husk(anim, frame):
    if anim != "hurt":
        return foes.husk_city(anim, frame)
    foes.quicken()
    return foes.thug(foes._husk("hurt", frame), "city")


BUILDERS = dict(husk_eye=husk, velu_eye=velu.build_city, cow_eye=extras.cow)


def cell(job):
    """Paint one frame at one heading, at twice the size, and shrink it on whole pixels."""
    name, anim, frame, d = job
    made = BUILDERS[name](anim, frame)
    model, sharp = made if isinstance(made, tuple) else (made, ())
    rgb, a, (x, y) = sheet.shoot(model, "brawl", 360.0 * d / DIRS, sharp, seed=frame * 97 + d, look=LOOK, view=VIEW)
    left, top = x % 2, y % 2
    rgb = np.pad(rgb, ((top, 1), (left, 1), (0, 0)))
    a = np.pad(a, ((top, 1), (left, 1)))
    return sheet._pack8(*oil.shrink(rgb, a, 2), ((x - left) // 2, (y - top) // 2))


def bake(name, only=(), pool=None):
    anims = {a: s for a, s in SHEETS[name].anims.items() if not only or a in only}
    jobs = [(name, a, f, d) for a, s in anims.items() for d in range(DIRS) for f in range(s.frames)]
    done = dict(zip(jobs, pool.map(cell, jobs, chunksize=2)))
    os.makedirs(os.path.join(sheet.CACHE, name), exist_ok=True)
    for a, s in anims.items():
        with open(os.path.join(sheet.CACHE, name, a + ".pkl"), "wb") as f:
            pickle.dump([[done[name, a, i, d] for i in range(s.frames)] for d in range(DIRS)], f)
    sheet.write(name)


if __name__ == "__main__":
    sheet.SHEETS = SHEETS                        # sheet.write() looks its contract up here
    with ProcessPoolExecutor(int(os.environ.get("WORKERS", 3))) as workers:
        for sheet_name in sys.argv[1:2] or SHEETS:
            bake(sheet_name, sys.argv[2:], workers)
            print(sheet_name, "done", flush=True)
