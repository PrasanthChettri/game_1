"""Runs the Godot port's own checks, with no window. Skipped where Godot is not installed."""
import glob
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

import pytest

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINGET = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Packages", "GodotEngine*", "*_console.exe")
GODOT = os.environ.get("GODOT") or shutil.which("godot_console") or shutil.which("godot") or next(iter(glob.glob(WINGET)), None)

pytestmark = pytest.mark.skipif(not GODOT, reason="Godot is not installed; set GODOT to its path")


def play(*args):
    """Run Godot headless. Godot can print a script error and still exit 0, so any error in the output fails."""
    done = subprocess.run([GODOT, "--headless", "--path", os.path.join(HOME, "godot"), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    out = done.stdout + done.stderr
    assert done.returncode == 0 and "ERROR" not in out, out[-3000:]
    return out


def test_matches_the_pygame_build():
    assert ", 0 failures" in play("-s", "tests/run.gd")


def test_the_rules_of_the_fight():
    assert "ok: every rule holds" in play("--fixed-fps", "60", "--quit-after", "14600", "res://tests/rules.tscn")


@pytest.mark.parametrize("how", ["bot", "lose"])
def test_one_more_take_starts_afresh(how):
    assert "ok: fresh start" in play("--fixed-fps", "60", "--quit-after", "14600", "-s", "tests/restart.gd", "--", how)


def runs(*how):
    """The bot plays with six different seeds, all at once. Returns what it said about each."""
    def one(seed):
        return play("--fixed-fps", "60", "--quit-after", "14600", "res://tests/playthrough.tscn", "--", str(seed), *how)
    with ThreadPoolExecutor(6) as pool:
        return list(pool.map(one, range(1, 7)))


def test_bot_finishes_the_corridor_and_is_hurt_on_the_way():
    said = runs()
    assert all("ok: won" in out for out in said), said
    assert sum('"hurt": 0.0' not in out for out in said) >= 5, said


def test_slapping_is_not_enough():
    said = runs("slaps")
    assert sum("ok: lost" in out for out in said) >= 5, said
