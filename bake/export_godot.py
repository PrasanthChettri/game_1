"""Copies what bake/ made into godot/assets/, in the form Godot wants it.

    python -m bake.export_godot            # check, then copy whatever changed
    python -m bake.export_godot --force    # copy and convert everything again

Pictures and short sounds go over as they are. Music becomes OGG. The parts of mass/cast.py and
bake/eye.py that the sprite tables do not hold (speed, looping, contact frames, scale) are written to
godot/assets/cast.json, so that there is only one place to change them.

Nothing under godot/assets/ is ever deleted: Godot keeps its import settings beside each file.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

import soundfile

from bake import eye
from mass import cast
from mass.assets import ROOT as ASSETS
from mass.brawl.moves import MOVES, SPOKEN

HOME = os.path.dirname(ASSETS)
GODOT = os.path.join(HOME, "godot", "assets")
FOLDERS = ("sprites", "faces", "paint", "ui", "city", "vault", "audio")
BLOCK = 65536                        # frames of music to encode at a time: libsndfile can overflow its stack on more
CAMERAS = {cast.CITY: "city", cast.BRAWL: "brawl", eye.EYE: "eye", cast.FLAT: "flat"}
# Walls are seen from far away and at a slant, so unlike sprites they need mipmaps. Godot fills in the rest.
WALL_IMPORT = '[remap]\n\nimporter="texture"\n\n[params]\n\nmipmaps/generate=true\n'


def check() -> None:
    """Refuse to export half-baked art: every sheet, painting and sound must match its contract."""
    env = dict(os.environ, REQUIRE_ART="1")
    tests = [os.path.join("tests", f) for f in ("test_assets.py", "test_audio.py", "test_eye.py")]
    if subprocess.run([sys.executable, "-m", "pytest", "-q", *tests], cwd=HOME, env=env).returncode:
        sys.exit("Not exported: bake what is missing first.")


def stale(src: str, dst: str) -> bool:
    return not os.path.exists(dst) or os.path.getmtime(src) > os.path.getmtime(dst)


def to_ogg(src: str, dst: str) -> None:
    part = dst + ".part"
    with soundfile.SoundFile(src) as wav:
        with soundfile.SoundFile(part, "w", wav.samplerate, wav.channels, format="OGG", subtype="VORBIS") as ogg:
            for block in wav.blocks(BLOCK, dtype="float32"):
                ogg.write(block)
    os.replace(part, dst)


def sheets() -> dict:
    """Every sheet's contract as plain data."""
    out = {}
    for name, spec in {**cast.SHEETS, **eye.SHEETS}.items():
        out[name] = {"camera": CAMERAS[spec.scale], "scale": spec.scale, "dirs": spec.dirs, "size": list(spec.size), "anims": {
            anim: {"frames": a.frames, "fps": a.fps, "loop": a.loop, "dirs": a.dirs or spec.dirs, "contact": a.contact}
            for anim, a in spec.anims.items()}}
    return out


def moves() -> dict:
    """The feel of each of the hero's blows, from mass/brawl/moves.py."""
    keep = ("damage", "push", "stop", "shake", "mass", "reach", "light", "bowls", "then")
    return {name: {k: getattr(m, k) for k in keep} for name, m in {**MOVES, "spoken": SPOKEN}.items()}


def export(force: bool = False) -> list:
    """Bring godot/assets/ up to date. Returns the files written."""
    done = []
    for folder in FOLDERS:
        for at, _, files in os.walk(os.path.join(ASSETS, folder)):
            for file in files:
                src = os.path.join(at, file)
                dst = os.path.join(GODOT, os.path.relpath(src, ASSETS))
                music = file.startswith("music_")
                if music:
                    dst = dst[:-len(".wav")] + ".ogg"
                if not force and not stale(src, dst):
                    continue
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                to_ogg(src, dst) if music else shutil.copyfile(src, dst)
                if folder == "vault" and file.endswith(".png") and not os.path.exists(dst + ".import"):
                    with open(dst + ".import", "w", encoding="utf-8") as f:
                        f.write(WALL_IMPORT)
                done.append(dst)
    data = {"sheets": sheets(), "moves": moves(), "sounds": cast.SOUNDS, "loops": cast.LOOPS, "music": cast.MUSIC}
    with open(os.path.join(GODOT, "cast.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    return done


if __name__ == "__main__":
    check()
    written = export("--force" in sys.argv)
    print(f"{len(written)} files written to {GODOT}")
