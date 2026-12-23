"""The first-person sheets and the vault's pictures, which only Godot uses. REQUIRE_ART=1 insists they exist."""
import json
import os

import pygame
import pytest

from bake.eye import SHEETS
from bake.vault import HANDS, PICTURES
from mass.assets import path

STRICT = os.environ.get("REQUIRE_ART") == "1"


def need(file):
    if not os.path.exists(file):
        pytest.fail(f"missing {file}") if STRICT else pytest.skip("not baked yet")


@pytest.mark.parametrize("name", SHEETS)
def test_sheet(name):
    need(path("sprites", name + ".json"))
    spec = SHEETS[name]
    with open(path("sprites", name + ".json"), encoding="utf-8") as f:
        table = json.load(f)
    w, h = pygame.image.load(path("sprites", name + ".png")).get_size()
    assert set(table) == set(spec.anims)
    for anim, a in spec.anims.items():
        assert [len(row) for row in table[anim]] == [a.frames] * spec.dirs, anim
        for x, y, cw, ch, _, _ in (cell for row in table[anim] for cell in row):
            assert cw > 1 and ch > 1 and x + cw <= w and y + ch <= h, anim


@pytest.mark.parametrize("name", [*PICTURES, *(f"hand_{n}" for n in HANDS)])
def test_picture(name):
    need(path("vault", name + ".png"))
    assert min(pygame.image.load(path("vault", name + ".png")).get_size()) >= 64


@pytest.mark.parametrize("name", ["wall", "tunnel", "floor", "ceiling"])
def test_repeats_without_a_seam(name):
    """Where the right edge meets the left, neighbours differ no more than they do elsewhere."""
    need(path("vault", name + ".png"))
    img = pygame.surfarray.array3d(pygame.image.load(path("vault", name + ".png"))).astype(float)
    inside = abs(img[1:] - img[:-1]).mean(axis=(1, 2))
    assert abs(img[0] - img[-1]).mean() <= inside.max()
