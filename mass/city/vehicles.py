"""Vehicles: arcade handling, air time and collisions. Who drives, and what a crash means, is decided elsewhere.

A Vehicle is a row of circles along its length. mode is "wheels", "flip" (sent flying) or "wreck".
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from mass.cast import SHEETS
from mass.city import space

GRAVITY = 9.0                   # low enough to read the sky
BOOST = 1.4                     # ramps throw harder than they should
WALL_BOUNCE = 0.25


@dataclass(frozen=True)
class Kind:
    top: float                  # m/s
    gain: float                 # m/s per second
    turn: float                 # radians per second at speed
    grip: float                 # how fast sideways sliding dies
    weight: float


KINDS = {
    "auto": Kind(15.0, 13.0, 4.6, 9.0, 1.0),
    "sedan": Kind(17.0, 10.0, 3.7, 8.0, 2.0),
    "jeep": Kind(18.0, 12.0, 3.7, 8.0, 2.5),
    "lorry": Kind(14.0, 5.0, 2.5, 10.0, 8.0),
    "bus": Kind(13.0, 5.5, 2.4, 10.0, 6.0),
}


class Vehicle:
    def __init__(self, kind: str, x: float, y: float, heading: float = 0.0, driver=None):
        self.kind, self.spec = kind, KINDS[kind]
        self.length, self.width, self.height = SHEETS[kind].size
        self.x, self.y, self.z, self.heading = x, y, 0.0, heading
        self.vx = self.vy = self.vz = self.yaw = 0.0
        self.driver = driver                  # None, "velu", a traffic.Driver or a husks.Crew
        self.mode, self.t = "wheels", 0.0     # t: seconds in this mode
        self.grounded, self.air = True, 0.0   # air: seconds since the wheels last touched
        self.climb = 0.0
        self.backing = False                  # shuffling round to face the other way
        self.swing = 0                        # -1 or 1: which way a U-turn is going, once chosen
        self.fuse = None                      # seconds until it blows up, once abandoned
        self.spot = None                      # the entry of layout.PARKED it belongs to, if any
        self.by_velu = False                  # he caused what is happening to it
        self.r = self.width / 2 * 0.97
        n = max(2, math.ceil((self.length - self.width) / (1.5 * self.r)) + 1)
        reach = self.length / 2 - self.r
        self.offsets = tuple(-reach + 2 * reach * i / (n - 1) for i in range(n))
        self.reach = self.length / 2
        self._spots = None
        self.head = lambda: (self.x, self.y, self.z + self.height + 0.3)

    @property
    def speed(self) -> float:
        return math.hypot(self.vx, self.vy)

    @property
    def forward(self) -> float:
        return self.vx * math.cos(self.heading) + self.vy * math.sin(self.heading)

    def spots(self) -> list:
        """World centres of the circles that make up its shape."""
        key = (self.x, self.y, self.heading)
        if self._spots is None or self._spots[0] != key:
            c, s = math.cos(self.heading), math.sin(self.heading)
            self._spots = (key, [(self.x + c * o, self.y + s * o) for o in self.offsets])
        return self._spots[1]

    def nearest(self, x: float, y: float) -> tuple:
        """The point on its middle line closest to (x, y)."""
        c, s = math.cos(self.heading), math.sin(self.heading)
        u = (x - self.x) * c + (y - self.y) * s
        reach = self.offsets[-1]
        u = max(-reach, min(reach, u))
        return self.x + c * u, self.y + s * u

    def gap(self, x: float, y: float) -> float:
        """Metres from its skin to a point. Negative inside."""
        return math.dist((x, y), self.nearest(x, y)) - self.r

    def become(self, mode: str) -> None:
        self.mode, self.t = mode, 0.0


def steer(v: Vehicle, want, dt: float, gas: float = 1.0, handbrake: bool = False) -> None:
    """Turn towards `want` (a heading, or None to coast) and work the pedals. gas scales the top speed.

    Asking for the opposite of where the nose points, when nearly stopped, slides the vehicle
    out bodily while it spins round, so pressing away from a wall always gets you off it.
    """
    k = v.spec
    if not v.grounded:
        if want is not None:                       # a little say in where you land
            v.vx += math.cos(want) * 4.0 * dt
            v.vy += math.sin(want) * 4.0 * dt
        return
    c, s = math.cos(v.heading), math.sin(v.heading)
    f, side = v.vx * c + v.vy * s, v.vy * c - v.vx * s
    a = _swing(v, 0.0 if want is None else space.wrap(want - v.heading))
    v.backing = want is not None and gas > 0.0 and (abs(a) > 0.8 if v.backing else abs(a) > 1.9 and f < 3.0)
    if v.backing:
        v.yaw += max(-40 * dt, min(40 * dt, math.copysign(k.turn * 0.9, a) - v.yaw))
        v.heading = space.wrap(v.heading + v.yaw * dt)
        pull, goal = min(1.0, 5.0 * dt), 0.42 * k.top * gas
        v.vx += (math.cos(want) * goal - v.vx) * pull
        v.vy += (math.sin(want) * goal - v.vy) * pull
        return
    if want is None or gas <= 0.0:
        slow = 26.0 if gas <= 0.0 else 6.0
        f -= math.copysign(min(abs(f), slow * dt), f)
        v.yaw *= math.exp(-10 * dt)
    else:
        rate = k.turn * (0.35 + 0.65 * min(1.0, abs(f) / 5.0)) * (1.55 if handbrake else 1.0)
        goal = max(-rate, min(rate, a * 7.0))
        v.yaw += max(-26 * dt, min(26 * dt, goal - v.yaw))
        # slow down for a corner you are not yet pointing at
        aim = k.top * gas * max(0.38, math.cos(a))
        if handbrake:
            aim = min(aim, f)
            f -= math.copysign(min(abs(f), 5.0 * dt), f)
        up = k.gain if aim > f else 22.0
        f += max(-up * dt, min(up * dt, aim - f))
    v.heading = space.wrap(v.heading + v.yaw * dt)
    side *= math.exp(-(1.5 if handbrake else k.grip) * dt)
    c, s = math.cos(v.heading), math.sin(v.heading)
    v.vx, v.vy = c * f - s * side, s * f + c * side


def _swing(v: Vehicle, a: float) -> float:
    """For a U-turn either way round will do, so go by the side with more room and stick to it."""
    if abs(a) < 2.2:
        v.swing = 0
        return a
    if not v.swing:
        x, y = math.sin(v.heading) * 4.5, math.cos(v.heading) * 4.5
        left, right = (space.touch(v.x + x * k, v.y - y * k, 1.6) for k in (1, -1))
        v.swing = -1 if right and not left else 1 if left and not right else math.copysign(1, a)
    return a if a * v.swing > 0 else a + math.tau * v.swing


def move(v: Vehicle, dt: float, bounded: bool = True):
    """One step of travel over the ground, ramps and air.

    Returns "takeoff" as it leaves the ground, ("land", speed, seconds in the air) as it
    comes down, ("roof", speed) as it bounces off a building, or None.
    """
    v.t += dt
    v.x += v.vx * dt
    v.y += v.vy * dt
    if bounded:
        x, y = space.clamp(v.x, v.y)
        if (x, y) != (v.x, v.y):
            v.vx, v.vy = v.vx * 0.9 + (x - v.x) * 4, v.vy * 0.9 + (y - v.y) * 4
            v.x, v.y = x, y
    ground = space.floor(v.x, v.y)
    if v.grounded:
        if ground < v.z - 0.3:
            v.grounded, v.vz, v.air = False, max(0.0, v.climb) * BOOST, 0.0
            return "takeoff"
        climb = (ground - v.z) / dt if dt > 0 else 0.0
        v.climb += (climb - v.climb) * min(1.0, 12 * dt)
        v.z = ground
        return None
    v.air += dt
    v.vz -= GRAVITY * dt
    before, v.z = v.z, v.z + v.vz * dt
    roof = space.box_at(v.x, v.y)
    if roof and before >= roof.h - 0.1 and v.z < roof.h:
        hit, v.z = -v.vz, roof.h
        v.vz = max(5.5, hit * 0.5)
        dx, dy, far = space.way_off(roof, v.x, v.y)
        speed = min(13.0, max(6.0, (far + v.reach) * GRAVITY / (2 * v.vz)))
        v.vx, v.vy = dx * speed, dy * speed
        return "roof", hit
    if v.z > ground:
        return None
    hit, v.z = -v.vz, ground
    if hit > 4.0 and v.mode == "wheels":           # one good bounce
        v.vz = hit * 0.28
        v.grounded = v.vz < 1.4
    else:
        v.grounded = True
    if v.grounded:
        v.vz = v.climb = 0.0
    air, v.air = v.air, 0.0
    return "land", hit, air


def walls(v: Vehicle):
    """Push it out of anything solid and let it slide along. Returns (impact speed, Contact) or None."""
    worst = None
    for _ in range(3):
        deep, at = None, None
        for (x, y), o in zip(v.spots(), v.offsets):
            c = space.touch(x, y, v.r, v.z)
            if v.grounded or v.z < 3.0:
                c = _deeper(c, space.ramp_side(x, y, v.z, 0.5 + abs(o) * 0.33))
            if c and (deep is None or c.depth > deep.depth):
                deep, at = c, (x, y)
        if deep is None:
            return worst
        v.x += deep.nx * (deep.depth + 0.002)
        v.y += deep.ny * (deep.depth + 0.002)
        into = -(v.vx * deep.nx + v.vy * deep.ny)
        if into > 0:
            v.vx += deep.nx * into * (1 + WALL_BOUNCE)
            v.vy += deep.ny * into * (1 + WALL_BOUNCE)
            twist = (at[0] - v.x) * deep.ny - (at[1] - v.y) * deep.nx
            v.heading = space.wrap(v.heading + max(-0.12, min(0.12, twist * 0.035 * min(into, 8.0) / v.reach)))
            if worst is None or into > worst[0]:
                worst = (into, deep)
    return worst


def _deeper(a, b):
    return b if a is None or (b and b.depth > a.depth) else a


def bump(a: Vehicle, b: Vehicle):
    """Deepest overlap of two vehicles as (nx, ny, depth) leading from b to a, or None."""
    if (a.x - b.x) ** 2 + (a.y - b.y) ** 2 > (a.reach + b.reach) ** 2:
        return None
    if a.z > b.z + b.height * 0.8 or b.z > a.z + a.height * 0.8:
        return None
    need, best = a.r + b.r, None
    for ax, ay in a.spots():
        for bx, by in b.spots():
            dx, dy = ax - bx, ay - by
            d2 = dx * dx + dy * dy
            if d2 < need * need and (best is None or d2 < best[0]):
                best = (d2, dx, dy)
    if best is None:
        return None
    d = math.sqrt(best[0])
    if d < 1e-6:
        return 1.0, 0.0, need
    return best[1] / d, best[2] / d, need - d


def flip(v: Vehicle, vx: float, vy: float, vz: float) -> None:
    """Send it spinning into the sky."""
    v.vx, v.vy, v.vz = vx, vy, vz
    v.z = max(v.z, 0.05)
    v.grounded, v.air, v.fuse = False, 0.0, None
    v.become("flip")
