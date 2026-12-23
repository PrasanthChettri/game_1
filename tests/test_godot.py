"""Runs the Godot port's own checks, with no window. Skipped where Godot is not installed."""
import glob
import os
import shutil
import subprocess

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


@pytest.mark.parametrize("how", ["bot", "lose"])
def test_one_more_take_starts_afresh(how):
    assert "ok: fresh start" in play("--fixed-fps", "60", "--quit-after", "14600", "-s", "tests/restart.gd", "--", how)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_bot_finishes_the_corridor(seed):
    assert "ok: won" in play("--fixed-fps", "60", "--quit-after", "14600", "res://tests/playthrough.tscn", "--", str(seed))
