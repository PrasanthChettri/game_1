"""The open street: physics and rules first, then the mission."""
import math
import random

import pytest

from mass.city import layout, space, vehicles
from mass.city.vehicles import Vehicle

DT = 1 / 60


def drive(v, want, seconds, **kw):
    """Hold one direction; returns what move() and walls() reported."""
    seen = []
    for _ in range(int(seconds * 60)):
        vehicles.steer(v, want, DT, **kw)
        seen += [e for e in (vehicles.move(v, DT), vehicles.walls(v)) if e]
    return seen


# -- solid things ------------------------------------------------------------
def test_everything_solid_pushes_out_and_open_road_does_not():
    assert space.touch(100, 60, 0.7) is None
    for s in space.SOLIDS:
        x, y = (s.x0 + s.x1) / 2, (s.y0 + s.y1) / 2
        if not layout.in_bounds(x, y, 0):
            continue
        c = space.touch(x, y, 0.35)
        assert c and space.touch(x, y, 0.35, z=s.h + 0.1) is None
        assert space.free(*space.free_spot(x, y))


def test_ramp_is_a_wall_from_its_high_end_and_a_slope_from_its_low_end():
    r = layout.RAMPS[0]
    assert space.floor(r.x + r.length - 0.01, r.y) == pytest.approx(r.height, abs=0.02)
    assert space.floor(r.x + r.length + 0.1, r.y) == 0
    assert space.ramp_side(r.x + r.length - 0.2, r.y, 0.0).nx == pytest.approx(1)
    assert space.ramp_side(r.x + 0.3, r.y, 0.0) is None


# -- driving -----------------------------------------------------------------
@pytest.mark.parametrize("kind", vehicles.KINDS)
def test_reaches_top_speed_and_stops(kind):
    v = Vehicle(kind, 60, 97, 0.0)
    drive(v, 0.0, 4.5)
    assert v.forward > v.spec.top * 0.93
    drive(v, None, 4)
    assert v.speed < 0.5


@pytest.mark.parametrize("kind", vehicles.KINDS)
def test_turns_a_corner_inside_a_junction(kind):
    v = Vehicle(kind, 72, 97, 0.0)
    drive(v, 0.0, 1.5)
    while v.x < 96.5:
        drive(v, 0.0, DT)
    drive(v, math.pi / 2, 1.6)
    assert abs(space.wrap(v.heading - math.pi / 2)) < 0.1
    assert abs(v.x - 100) < layout.WALK, v.x


def test_handbrake_slides_and_grip_does_not():
    def slide(handbrake):
        v = Vehicle("auto", 100, 60, 0.0)
        v.vx, v.vy = 10.0, 10.0
        for _ in range(12):
            vehicles.steer(v, 0.0, DT, handbrake=handbrake)
        return abs(v.vy)
    assert slide(True) > 4 * slide(False)


def test_pressing_away_from_a_wall_gets_you_off_it():
    for kind in vehicles.KINDS:
        v = Vehicle(kind, 73, 96, -math.pi / 2)
        drive(v, -math.pi / 2, 2.0)                 # nose into the coffee stall
        y = v.y
        drive(v, math.pi / 2, 1.5)
        assert v.y > y + 3, kind


def test_no_vehicle_is_ever_left_inside_a_wall():
    rng = random.Random(4)
    for n in range(60):
        kind = rng.choice(list(vehicles.KINDS))
        v = Vehicle(kind, *rng.choice([(100, 60), (60, 97), (158, 80), (42, 120), (70, 125), (172, 110)]), 0.0)
        for _ in range(12):
            drive(v, rng.random() * math.tau, 0.5, handbrake=rng.random() < 0.2)
            for x, y in v.spots():
                assert space.box_at(x, y) is None or v.z > 1, (kind, x, y)
            assert layout.in_bounds(v.x, v.y, 2.5)


@pytest.mark.parametrize("ramp", layout.RAMPS, ids=lambda r: r.name)
def test_ramps_give_over_a_second_of_air(ramp):
    a = math.radians(ramp.heading)
    v = Vehicle("auto", ramp.x - math.cos(a) * 14, ramp.y - math.sin(a) * 14, a)
    seen = [e for e in drive(v, a, 6) if isinstance(e, tuple) and e[0] == "land"]
    assert seen and seen[0][2] > 1.0


# -- people --------------------------------------------------------------------
def fly_out(b, limit=20.0):
    from mass.city import people
    t = 0.0
    while t < limit:
        t += DT
        if people.fly(b, DT) == "ground":
            return t
    raise AssertionError(f"still flying at {b.x:.0f},{b.y:.0f},{b.z:.1f}")


def test_wherever_you_are_launched_from_you_come_down_somewhere_you_can_stand():
    from mass.city.people import Body
    rng = random.Random(2)
    for _ in range(300):
        x, y = space.free_spot(rng.uniform(10, 185), rng.uniform(10, 185))
        b = Body("man_city", x, y)
        a, s = rng.random() * math.tau, rng.uniform(0, 16)
        b.launch(math.cos(a) * s, math.sin(a) * s, rng.uniform(4, 16))
        fly_out(b)
        assert space.touch(b.x, b.y, 0.2) is None and space.box_at(b.x, b.y) is None
        assert layout.in_bounds(b.x, b.y, 2.9)


def test_extras_keep_walking_and_never_enter_walls():
    from mass.city import extras
    rng = random.Random(5)
    crowd = extras.scatter(rng)
    walked = {id(e): 0.0 for e in crowd}
    for _ in range(60):
        before = {id(e): (e.x, e.y) for e in crowd}
        for _ in range(60):
            for e in crowd:
                e.update(DT)
        for e in crowd:
            walked[id(e)] += math.dist(before[id(e)], (e.x, e.y))
            assert space.box_at(e.x, e.y) is None
    assert min(walked.values()) > 25, sorted(walked.values())[:5]


# -- the street as a whole -------------------------------------------------------
@pytest.fixture
def world():
    from mass.city.world import World
    from mass.scene import Hero
    w = World(Hero(), 1)
    w.vehicles.clear()                       # a quiet street, so each test meets only what it puts there
    w.traffic.count = 0
    w.extras.clear()
    return w


def step(w, seconds=DT, way=None, press=(), brake=False):
    from mass.city.velu import Intent
    for i in range(max(1, round(seconds * 60))):
        w.update(Intent(way, frozenset(press) if i == 0 else frozenset(), brake), DT)


def seat(w, kind, x, y, heading=0.0):
    v = Vehicle(kind, x, y, heading, "velu")
    w.vehicles.append(v)
    w.ride = v
    w.you.become("ride", "idle")
    step(w)
    return v


def test_velu_can_walk_to_the_stall():
    from mass import script
    from mass.actions import Actions
    from mass.city.scene import City
    from mass.scene import Hero
    from tools.bot import Bot
    reached = []
    city = City(Hero(), script.GOALS[:1], reached.append)
    for _ in range(60 * 8):
        way = Bot.steer(city.target()[0] - city.you.x, city.target()[1] - city.you.y) if city.goal else set()
        city.update(Actions(frozenset(way)), DT)
    assert reached == ["stall"] and city.goal is None


@pytest.mark.parametrize("kind", vehicles.KINDS)
def test_leaving_a_vehicle_never_puts_velu_in_a_wall(world, kind):
    rng = random.Random(3)
    for _ in range(40):
        x, y = space.free_spot(rng.uniform(35, 185), rng.uniform(35, 175), 1.6)
        world.vehicles.clear()
        v = seat(world, kind, x, y, rng.random() * math.tau)
        step(world, 0.1)
        step(world, press=("use",))
        assert world.ride is None and v.driver is None
        assert space.free(world.you.x, world.you.y, 0.3), (kind, v.x, v.y, v.heading)


def test_borrowing_works_and_is_counted(world):
    world.vehicles.append(Vehicle("bus", 80, 97, 0.0))
    world.you.x, world.you.y = 84, 94.6                 # beside the front wheel, far from its middle
    step(world, press=("use",))
    assert world.ride and world.hero.stats["borrowed"] == 1
    step(world, 1.5, way=(1, 0))
    assert world.you.x > 85


def test_the_cow_never_moves_and_velu_sails_over_her(world):
    cow = layout.COWS[0]
    v = seat(world, "lorry", cow[0] - 20, cow[1], 0.0)
    v.vx = 14.0
    step(world, 2.0, way=(1, 0))
    assert world.hero.stats["cow"] == 1 and world.ride is None
    assert v.x < cow[0] and v.speed < 1
    step(world, 5.0)
    assert world.you.x > cow[0] + 3 and world.you.state == "free"
    assert [c for c in space.SOLIDS if c.kind == "cow"][0].x0 == cow[0]


def test_an_extra_who_is_hit_ends_up_on_their_feet(world):
    from mass.city.extras import CORNERS, Extra
    e = Extra("man_city", 80, 97, CORNERS[0], world.rng)
    e.wary = 99                                          # does not see it coming
    world.extras.append(e)
    seat(world, "auto", 66, 97).vx = 14.0
    step(world, 1.2, way=(1, 0))
    assert e.state == "fly" and world.hero.stats["launched"] == 1
    step(world, 8.0)
    assert e.state in ("walk", "cheer") and e.z == 0 and space.free(e.x, e.y, 0.3)


def test_three_flattened_jeeps_complete_the_goal():
    from mass import script
    from mass.actions import NOTHING
    from mass.city import crash
    from mass.city.scene import City
    from mass.scene import Hero
    reached = []
    city = City(Hero(), script.GOALS[1:2], reached.append)
    for _ in range(60 * 90):
        city.update(NOTHING, DT)
        if reached:
            break
        assert city.target() is not None
        for v in city.world.gang.jeeps():
            if city.world.gang.down < 3:
                crash.send_flying(city.world, v, 5, 0, 8)
    assert reached == ["jeeps"]


def test_running_out_of_health_is_only_another_take(world):
    world.hero.mass = 80
    world.hurt(200, 0, 0)
    step(world, 6)
    assert world.you.state == "free" and world.hero.health == 100 and world.hero.mass == 40
    assert math.dist((world.you.x, world.you.y), layout.PLACES["stall"]) < 3


def test_traffic_never_jams_for_good():
    from mass.city.traffic import Driver
    from mass.city.world import World
    from mass.scene import Hero
    w, still, worst = World(Hero(), 0), {}, 0.0
    for _ in range(60 * 120):
        step(w)
        for v in w.vehicles:
            if isinstance(v.driver, Driver):
                still[v] = still.get(v, 0) + DT if v.speed < 0.3 else 0
                worst = max(worst, still[v])
    assert worst < 30


@pytest.mark.parametrize("seed", range(3))
def test_the_bot_finishes_every_goal_in_time_and_at_speed(seed, screen):
    import time
    from mass import script
    from mass.city.scene import City
    from mass.scene import Hero
    from tools.bot import Bot
    city, bot, reached, ticks = City(Hero(), script.GOALS, lambda g: reached.append(g), seed), Bot(seed), [], 0
    began = time.process_time()
    while city.goals and ticks < 60 * 360:
        city.update(bot(city), DT)
        ticks += 1
    assert reached == ["stall", "jeeps", "godown"]
    for _ in range(600):
        city.update(bot(city), DT)
        ticks += 1
    assert (time.process_time() - began) / ticks < 0.003
    city.draw(screen)
    began = time.process_time()
    for _ in range(200):
        city.draw(screen)
    assert (time.process_time() - began) / 200 < 0.008
