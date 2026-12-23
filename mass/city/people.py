"""Everyone on foot: how they move, fly and land. What makes them do it is decided elsewhere.

A Body is one person. state names what they are doing; t is how long they have been at it.
Launched bodies all go through fly(): low gravity, bouncing off roofs, walls and the cow.
"""
from __future__ import annotations

import math

from mass.city import space

FLOAT = 7.0                     # gravity for anyone Velu has launched
R = 0.35
WALK_SPEED, RUN_SPEED = 1.4, 5.6


class Body:
    height = 1.8

    def __init__(self, sheet: str, x: float, y: float, heading: float = 0.0):
        self.sheet, self.x, self.y, self.z, self.heading = sheet, x, y, 0.0, heading
        self.vx = self.vy = self.vz = 0.0
        self.anim, self.clock = "idle", 0.0           # what to draw, and for how long it has played
        self.state, self.t = "idle", 0.0
        self.peak = 0.0                               # highest point of the current flight
        self.bounces = 0
        self.head = lambda: (self.x, self.y, self.z + self.height + 0.35)

    def show(self, anim: str, restart: bool = False) -> None:
        if restart or anim != self.anim:
            self.anim, self.clock = anim, 0.0

    def become(self, state: str, anim: str = None) -> None:
        self.state, self.t = state, 0.0
        if anim:
            self.show(anim, True)

    def tick(self, dt: float) -> None:
        self.t += dt
        self.clock += dt

    @property
    def flying(self) -> bool:
        return self.state == "fly"

    def turn(self, heading: float, dt: float, rate: float = 14.0) -> None:
        a = space.wrap(heading - self.heading)
        self.heading = space.wrap(self.heading + max(-rate * dt, min(rate * dt, a)))

    def step(self, vx: float, vy: float, dt: float):
        """Walk, sliding along walls. Returns the Contact that got in the way, if any."""
        self.vx, self.vy = vx, vy
        x, y = space.clamp(self.x + vx * dt, self.y + vy * dt)
        hit = None
        for _ in range(3):
            c = space.touch(x, y, R, self.z) or space.ramp_side(x, y, self.z)
            if not c:
                break
            hit = c
            x, y = x + c.nx * (c.depth + 0.001), y + c.ny * (c.depth + 0.001)
        self.x, self.y = x, y
        ground = space.floor(x, y)
        self.z = ground if ground >= self.z - 0.35 else max(ground, self.z - 7.0 * dt)
        return hit

    def launch(self, vx: float, vy: float, vz: float) -> None:
        self.vx, self.vy, self.vz = vx, vy, vz
        self.z += 0.05
        self.peak, self.bounces = self.z, 0
        self.become("fly", "tumble")


def fly(b: Body, dt: float, gravity: float = FLOAT):
    """One step of a flight. Returns None while it lasts, "bounce" off something, or "ground"."""
    b.vz -= gravity * dt
    before = b.z
    x, y = b.x + b.vx * dt, b.y + b.vy * dt
    b.z += b.vz * dt
    b.peak = max(b.peak, b.z)
    inside = space.clamp(x, y)
    if inside != (x, y):                              # the edge of the film set
        x, y = inside
        b.vx, b.vy = -b.vx * 0.4, -b.vy * 0.4
    c = space.touch(x, y, R * 0.8, b.z)
    if c is None:
        b.x, b.y = x, y
        ground = space.floor(x, y)
        if b.z <= ground and b.vz <= 0:
            b.z = ground
            return "ground"
        return None
    b.bounces += 1
    if before >= c.solid.h - 0.05 and b.vz < 0:       # came down on top of it: a trampoline
        b.z, b.vz = c.solid.h, max(5.0, -b.vz * 0.5)
        dx, dy, far = space.way_off(c.solid, x, y)
        speed = min(10.0, max(4.0, (far + 1.2) * gravity / (2 * b.vz)))
        b.x, b.y, b.vx, b.vy = x, y, dx * speed, dy * speed
        return "bounce"
    b.x, b.y = x + c.nx * c.depth, y + c.ny * c.depth
    into = -(b.vx * c.nx + b.vy * c.ny)
    if into > 0:
        b.vx += c.nx * into * 1.5
        b.vy += c.ny * into * 1.5
    return "bounce" if into > 2.0 else None
