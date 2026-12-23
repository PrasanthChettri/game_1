"""Whatever has been baked must match its contract in mass/cast.py. Set REQUIRE_ART=1 to insist it all exists."""
import json
import os

import pygame
import pytest

from mass.assets import path
from mass.cast import PAINTINGS, SHEETS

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
        assert len(table[anim]) == (a.dirs or spec.dirs), anim
        for row in table[anim]:
            assert len(row) == a.frames, anim
            for x, y, cw, ch, _, _ in row:
                assert cw > 1 and ch > 1 and x + cw <= w and y + ch <= h, anim


@pytest.mark.parametrize("name", PAINTINGS)
def test_painting(name):
    file, size, _ = PAINTINGS[name]
    need(path(file))
    assert pygame.image.load(path(file)).get_size() == size
