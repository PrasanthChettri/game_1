"""Paints the backdrops for the brawl and the story. Run: python -m bake.sets [name ...]

Each painting has its own small module: sets_godown, sets_bazaar, sets_reveal, sets_rooms.
sets_kit holds the lens, the lamps and the brush they share.
"""
from __future__ import annotations

import importlib
import sys
import time

from bake.sets_kit import to_jpg

# painting -> (module, function). Every function takes (scale, painted=True).
SETS = {
    "godown": ("sets_godown", "godown"),
    "godown_near": ("sets_godown", "near"),
    "bazaar": ("sets_bazaar", "bazaar"),
    "reveal_foot": ("sets_reveal", "foot"),
    "reveal_hand": ("sets_reveal", "hand"),
    "flashback": ("sets_rooms", "flashback"),
    "twin": ("sets_rooms", "twin"),
}


def make(name, scale=1.0, painted=True):
    """One painting as float arrays: rgb, or (rgb, alpha) for godown_near. scale 0.5 is quick and good for composing."""
    module, function = SETS[name]
    return getattr(importlib.import_module("bake." + module), function)(scale, painted)


def main(names):
    from mass.cast import PAINTINGS
    for name in names or SETS:
        t = time.time()
        file, size, _ = PAINTINGS[name]
        out = make(name)
        rgb = out[0] if isinstance(out, tuple) else out
        assert (rgb.shape[1], rgb.shape[0]) == size, name
        to_jpg(file.split("/")[-1], out)
        print(f"{name}: {time.time() - t:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
