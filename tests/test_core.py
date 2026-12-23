import math

import pytest

from mass import iso
from mass.actions import Actions
from mass.city import layout
from mass.scene import Hero
from mass.slowmo import GameTime
from tools.bot import Bot


def test_projection_round_trips():
    for p in ((0, 0), (100, 100), (158, 42.5)):
        assert iso.unproject(*iso.project(*p)) == pytest.approx(p)


def test_two_keys_run_along_a_road():
    assert iso.push(1, -1) == pytest.approx((0, -1))
    assert iso.push(1, 1) == pytest.approx((1, 0))
    x0, y0 = iso.project(100, 100)
    dx, dy = iso.push(0, -1)
    x1, y1 = iso.project(100 + dx, 100 + dy)
    assert x1 == pytest.approx(x0) and y1 < y0


def test_bot_steers_back_the_way_push_goes():
    for a in range(8):
        d = (math.cos(a * math.pi / 4), math.sin(a * math.pi / 4))
        keys = Actions(frozenset(Bot.steer(*d)))
        assert iso.push(*keys.axis()) == pytest.approx(d, abs=1e-6)


def test_slow_motion_and_freeze():
    t = GameTime()
    t.freeze(0.1)
    assert t.step(1 / 60) == 0
    for _ in range(10):
        t.step(1 / 60)
    t.slow(0.2, 1.0)
    assert t.step(1 / 60) == pytest.approx(0.2 / 60)
    for _ in range(70):
        t.step(1 / 60)
    assert t.step(1 / 60) == pytest.approx(1 / 60)


def test_mass_stays_in_range_and_copy_is_separate():
    h = Hero()
    h.gain(250)
    assert h.mass == 100
    h.gain(-500)
    assert h.mass == 0
    c = h.copy()
    c.stats["cow"] += 1
    assert h.stats["cow"] == 0


def test_nothing_important_is_inside_a_wall():
    spots = [layout.START, *layout.PLACES.values(), *layout.COWS, *layout.CARTS, *layout.CRATES, *layout.POTS,
             *[(x, y) for _, x, y, _ in layout.PARKED], *[(r.x, r.y) for r in layout.RAMPS]]
    for x, y in spots:
        assert layout.in_bounds(x, y), (x, y)
        for b in layout.BUILDINGS:
            assert not (b.x0 - 0.4 < x < b.x1 + 0.4 and b.y0 - 0.4 < y < b.y1 + 0.4), (x, y, b.name)


def test_buildings_keep_off_the_roads_and_each_other():
    for i, a in enumerate(layout.BUILDINGS):
        for r in layout.ALONG_X:
            assert a.x0 >= layout.SHORE or not (a.y0 < r + layout.WALK - 0.1 and a.y1 > r - layout.WALK + 0.1), a
        for r in layout.ALONG_Y:
            assert not (a.x0 < r + layout.WALK - 0.1 and a.x1 > r - layout.WALK + 0.1), a
        for b in layout.BUILDINGS[i + 1:]:
            assert a.x1 <= b.x0 or b.x1 <= a.x0 or a.y1 <= b.y0 or b.y1 <= a.y0, (a, b)


def test_routes_follow_roads():
    path = layout.route(layout.PLACES["stall"], layout.PLACES["godown"])
    assert path[-1] == layout.PLACES["godown"]
    assert all(layout.on_road(*p, margin=0.01) for p in path[:-1])
    assert sum(math.dist(a, b) for a, b in zip(path, path[1:])) < 160
