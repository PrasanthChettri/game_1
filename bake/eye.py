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
        tumble=Anim(8, 14, True), down=Anim(1), taunt=Anim(6, 8, True), throw=Anim(9, 11, contact=6))),
    "velu_eye": Spec(EYE, DIRS, (0.7, 2.0), (244, 178, 40), dict(
        idle=Anim(6, 6, True), tumble=Anim(8, 14, True))),
    "cow_eye": Spec(EYE, DIRS, (2.0, 1.5), (225, 215, 195), dict(idle=Anim(8, 4, True))),
}


def husk(anim, frame):
    if anim not in ("hurt", "throw"):
        return foes.husk_city(anim, frame)
    foes.quicken()
    return foes.thug(_throw(frame) if anim == "throw" else foes._husk("hurt", frame), "city")


def _throw(f):
    """Right arm over, like Kesavan's in the brawl, by somebody who has only watched him do it. Let go at frame 6."""
    base = dict(foes.HUSK, empty=True, turn=6, wrist=0)
    show = dict(base, lean=-4, twist=-12, nod=4, arm_r=70, out_r=14, elb_r=70, arm_l=60, out_l=20, elb_l=60, hand_l=1, brow=1, wide=0.6)
    coil = dict(base, lean=-16, twist=38, turn=-10, nod=-6, arm_r=-14, out_r=24, elb_r=20, arm_l=126, out_l=10, elb_l=14, hand_l=1,
                leg_l=78, knee_l=66, open_l=8, leg_r=-8, knee_r=14, yell=0.4, brow=1, wide=0.8)
    back = foes.shift(coil, lean=-10, twist=12, arm_r=-66, arm_l=22, leg_l=16)
    over = dict(base, lean=4, twist=6, turn=8, nod=-10, arm_r=-176, out_r=14, elb_r=6, arm_l=70, out_l=20, elb_l=30, hand_l=1,
                leg_l=54, knee_l=18, leg_r=-32, knee_r=14, x=0.08, yell=0.9, flap=0.06, tuft=0.6)
    away = dict(base, lean=34, twist=-40, turn=34, nod=-22, arm_r=-248, out_r=2, elb_r=2, hand_r=1, arm_l=-40, out_l=40, elb_l=40, hand_l=1,
                leg_l=54, knee_l=52, leg_r=-46, knee_r=8, toe_r=32, x=0.12, yell=1, brow=1, flap=0.08, tuft=1)
    rest = dict(base, arm_r=base["arm_r"] - 360)
    p = foes.keyed(f, (0, show), (1, foes.mix(show, coil, 0.6)), (2, coil), (3, back), (4, foes.shift(back, lean=-3, arm_r=-12)),
                   (5, over), (6, away), (7, foes.shift(away, lean=10, arm_r=-40)), (8, foes.mix(away, rest, 0.6)))
    return dict(p, hold=f < 6)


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
