"""The contract for every sprite sheet and painting: bake/ makes exactly this, the game asks for exactly this.

Anim(frames, fps, loop, dirs, contact): dirs is how many headings are baked (None = the
sheet's default); contact is the frame where a blow lands or a throw lets go.
Sprites are anchored at the point on the ground between the feet (vehicles: the
middle of the footprint). Heading 0 faces +x; heading index i is i/dirs of a turn towards +y.
Brawl sheets face right and are flipped by the game.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

CITY, BRAWL, FLAT = 24 * math.sqrt(2), 150.0, 1.0     # pixels per metre


@dataclass(frozen=True)
class Anim:
    frames: int
    fps: float = 1.0
    loop: bool = False
    dirs: Optional[int] = None
    contact: int = -1

    @property
    def seconds(self) -> float:
        return self.frames / self.fps


@dataclass(frozen=True)
class Spec:
    scale: float
    dirs: int
    size: tuple              # (length or width, height) in metres; vehicles (length, width, height)
    tint: tuple              # stand-in colour until the sheet is baked
    anims: dict


L = True
_extra = dict(idle=Anim(4, 4, L), walk=Anim(8, 10, L), run=Anim(8, 14, L), tumble=Anim(8, 14, L),
              land=Anim(4, 10), cheer=Anim(8, 10, L))
_wheels = dict(drive=Anim(1), shadow=Anim(1), flip=Anim(16, 18, L, dirs=8), wreck=Anim(1, dirs=16))
_foe = dict(idle=Anim(6, 7, L), walk=Anim(8, 10, L), attack=Anim(10, 14, contact=6), hurt=Anim(4, 14),
            tumble=Anim(10, 16, L), down=Anim(1), getup=Anim(7, 10), taunt=Anim(8, 8, L))
_boss = dict(idle=Anim(8, 7, L), walk=Anim(8, 9, L), throw=Anim(12, 14, contact=7), windup=Anim(8, 10, L),
             charge=Anim(8, 16, L), stomp=Anim(10, 14, contact=6), dazed=Anim(8, 8, L), hurt=Anim(4, 14),
             laugh=Anim(8, 10, L))

SHEETS = {
    # -- the city: 16 headings ---------------------------------------------
    "velu_city": Spec(CITY, 16, (0.7, 2.0), (244, 178, 40), dict(
        idle=Anim(6, 6, L), run=Anim(8, 14, L), punch=Anim(6, 18, contact=3), style=Anim(12, 12),
        roll=Anim(8, 16), tumble=Anim(8, 14, L), land=Anim(4, 12))),
    "husk_city": Spec(CITY, 16, (0.7, 1.9), (96, 74, 48), dict(
        idle=Anim(4, 5, L), run=Anim(8, 14, L), punch=Anim(6, 14, contact=3), tumble=Anim(8, 14, L),
        down=Anim(1), taunt=Anim(6, 8, L))),
    "man_city": Spec(CITY, 16, (0.6, 1.8), (200, 200, 190), _extra),
    "woman_city": Spec(CITY, 16, (0.6, 1.7), (170, 50, 100), _extra),
    "student_city": Spec(CITY, 16, (0.6, 1.7), (70, 120, 170), _extra),
    "uncle_city": Spec(CITY, 16, (0.7, 1.7), (150, 130, 90), _extra),
    "kamala_city": Spec(CITY, 1, (0.7, 1.7), (30, 130, 120), dict(pour=Anim(10, 8, L))),
    "cow_city": Spec(CITY, 16, (2.0, 1.5), (225, 215, 195), dict(idle=Anim(8, 4, L), walk=Anim(8, 6, L))),
    # -- vehicles: 48 headings ---------------------------------------------
    "auto": Spec(CITY, 48, (2.8, 1.4, 1.8), (235, 190, 40), dict(_wheels, velu=Anim(1), empty=Anim(1))),
    "lorry": Spec(CITY, 48, (8.0, 2.5, 3.4), (200, 90, 40), _wheels),
    "jeep": Spec(CITY, 48, (4.5, 1.9, 2.0), (225, 225, 220), _wheels),
    "sedan": Spec(CITY, 48, (4.3, 1.7, 1.5), (120, 150, 140), _wheels),
    "bus": Spec(CITY, 48, (10.0, 2.5, 3.2), (60, 130, 90), _wheels),
    # -- loose things ------------------------------------------------------
    "props": Spec(CITY, 1, (1.0, 1.0), (170, 120, 60), dict(
        coconut=Anim(8, 16, L), cart=Anim(1), cart_broken=Anim(1), crate=Anim(1), pots=Anim(1),
        mango=Anim(4, 12, L), banana=Anim(4, 12, L), idli=Anim(4, 12, L))),
    "fx": Spec(FLAT, 1, (120, 120), (240, 200, 120), dict(       # sizes here are pixels, centre-anchored
        boom=Anim(14, 20), dust=Anim(8, 14), smoke=Anim(10, 10), hit=Anim(5, 24), fire=Anim(8, 12, L))),
    # -- the brawl: one side view, big ---------------------------------------
    "velu_brawl": Spec(BRAWL, 1, (0.8, 2.0), (244, 178, 40), dict(
        idle=Anim(8, 8, L), walk=Anim(8, 12, L), light1=Anim(5, 18, contact=2), light2=Anim(5, 18, contact=2),
        light3=Anim(7, 18, contact=3), heavy=Anim(9, 18, contact=5), launch=Anim(8, 18, contact=3),
        dodge=Anim(8, 18), style=Anim(14, 14), special=Anim(12, 12), hurt=Anim(4, 14), fall=Anim(8, 14),
        getup=Anim(7, 12), win=Anim(10, 8, L))),
    "husk_brawl": Spec(BRAWL, 1, (0.8, 1.9), (96, 74, 48), _foe),
    "tank_brawl": Spec(BRAWL, 1, (1.1, 2.0), (70, 90, 50), _foe),
    "kesavan_brawl": Spec(BRAWL, 1, (1.2, 2.2), (235, 230, 215), dict(_boss, rage=Anim(14, 12))),
    "kesavan_rage_brawl": Spec(BRAWL, 1, (1.2, 2.2), (150, 90, 60), dict(_boss, fall=Anim(12, 12))),
    "brawl_props": Spec(BRAWL, 1, (0.35, 0.35), (120, 84, 50), dict(
        coconut=Anim(8, 16, L), half=Anim(4, 12, L), shell=Anim(4, 12, L))),   # centre-anchored
}

VEHICLES = ("auto", "lorry", "jeep", "sedan", "bus")
EXTRAS = ("man_city", "woman_city", "student_city", "uncle_city")

# Paintings: name -> (file under assets/, pixel size, has transparency)
PAINTINGS = {
    "city": ("city/picture.jpg", (6144, 3456), False),
    "title": ("paint/title.jpg", (1280, 720), False),
    "logo": ("paint/logo.png", (900, 360), True),
    "bazaar": ("paint/bazaar.jpg", (1920, 720), False),
    "godown": ("paint/godown.jpg", (2400, 720), False),
    "godown_near": ("paint/godown_near.png", (2700, 720), True),
    "reveal_foot": ("paint/reveal_foot.jpg", (1280, 720), False),
    "reveal_hand": ("paint/reveal_hand.jpg", (1280, 720), False),
    "reveal_hair": ("paint/reveal_hair.jpg", (1280, 720), False),
    "reveal_face": ("paint/reveal_face.jpg", (1280, 720), False),
    "flashback": ("paint/flashback.jpg", (1280, 720), False),
    "twin": ("paint/twin.jpg", (1280, 720), False),
    **{f"face_{n}": (f"faces/{n}.png", (460, 600), True)
       for n in ("velu", "kamala", "amma", "kesavan", "husk", "twin",
                 "logic", "mass", "sentiment", "bgm", "physics")},
}

SOUNDS = ("slap", "punch", "heavy", "whoosh", "launch", "thud", "crash", "boom", "coconut", "horn_auto",
          "horn_lorry", "moo", "whistle", "cheer", "thunder", "blip", "select", "rip", "dhan", "laugh",
          "step", "skid", "phone", "glass", "style", "pour", "wind", "meter_full", "typewriter")
LOOPS = ("engine_auto", "engine_lorry")
MUSIC = ("title", "street", "chase", "stall", "brawl", "boss", "interval")
