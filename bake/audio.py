"""Synthesises every sound in mass/cast.py into assets/audio/, from nothing but numpy.

Run: python -m bake.audio              everything (about a minute)
     python -m bake.audio punch boss   only these; music goes by its name in cast.MUSIC
"""
from __future__ import annotations

import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from bake import audio_effects, audio_music
from bake.audio_dsp import RATE, finish, level, loudest, peak_db, rms_db, save
from mass.assets import path
from mass.cast import LOOPS, MUSIC, SOUNDS


def make(name):
    """One finished sound: mono for effects and engines, stereo for music."""
    if name in MUSIC:
        return audio_music.MUSIC[name]()
    if name in LOOPS:
        x = audio_effects.LOOPS[name]()
        return x * level(min(-3 - peak_db(x), -11 - loudest(x, wrap=True)))
    return finish(audio_effects.EFFECTS[name]())


def bake(name):
    start = time.process_time()
    x = make(name)
    save(path("audio", ("music_" if name in MUSIC else "") + name + ".wav"), x)
    return f"{name:12} {x.shape[-1] / RATE:6.2f} s  peak {peak_db(x):5.1f}  rms {rms_db(x):6.1f}  took {time.process_time() - start:4.1f} s"


if __name__ == "__main__":
    os.environ["OMP_NUM_THREADS"] = "1"
    every = MUSIC + LOOPS + SOUNDS                  # longest first
    names = sys.argv[1:] or every
    if unknown := set(names) - set(every):
        sys.exit(f"not in mass/cast.py: {', '.join(sorted(unknown))}")
    with ProcessPoolExecutor(3) as pool:
        for line in pool.map(bake, names):
            print(line, flush=True)
