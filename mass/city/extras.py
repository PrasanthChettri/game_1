"""Extras: they stroll the footpaths, dive clear of vehicles, and are delighted to be launched."""
from __future__ import annotations

import math

from mass import script
from mass.cast import EXTRAS, SHEETS
from mass.city import layout, space
from mass.city.people import R, WALK_SPEED, Body

COUNT = 26
PATH = 7.5                      # middle of the footpath, from the road's centre line


def _paths() -> dict:
    """Footpath corners -> the corners you can walk to from each, over zebra crossings and along blocks."""
    links = {}
    for i, rx in enumerate(layout.ALONG_Y):
        for j, ry in enumerate(layout.ALONG_X):
            for sx in (-1, 1):
                for sy in (-1, 1):
                    near = [(i, j, -sx, sy), (i, j, sx, -sy)]
                    if 0 <= i + sx < 3:
                        near.append((i + sx, j, -sx, sy))
                    if 0 <= j + sy < 3:
                        near.append((i, j + sy, sx, -sy))
                    links[i, j, sx, sy] = near
    at = {k: (layout.ALONG_Y[k[0]] + PATH * k[2], layout.ALONG_X[k[1]] + PATH * k[3]) for k in links}
    good = {k for k, p in at.items() if layout.in_bounds(*p, 4)}
    return {at[k]: tuple(at[n] for n in near if n in good) for k, near in links.items() if k in good}


PATHS = _paths()
CORNERS = tuple(PATHS)


class Extra(Body):
    height = 1.7

    def __init__(self, sheet, x, y, goal, rng):
        super().__init__(sheet, x, y)
        self.rng, self.goal = rng, goal
        self.shift = (rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9))     # so they do not walk in file
        self.pace = WALK_SPEED * rng.uniform(0.8, 1.25)
        self.dodge = [0.0, 0.0, 0.0]                  # sidestep direction, and seconds left of it
        self.wary = 0.0                               # seconds until the next vehicle is judged afresh
        self.impressed = 0.0                          # seconds until style impresses them again
        self.last = (x, y)
        self.stuck = 0.0
        self.show("walk")
        self.become("walk", "walk")
        self.clock = rng.random()

    # -- things that happen to them ------------------------------------------
    def dive(self, nx: float, ny: float) -> None:
        """Leap clear in a unit direction."""
        self.vx, self.vy, self.vz = nx * 6.5, ny * 6.5, 2.6
        self.heading = math.atan2(ny, nx)
        self.become("dive", "run")

    def admire(self, x: float, y: float) -> None:
        """Stop, face (x, y) and cheer."""
        self.heading = math.atan2(y - self.y, x - self.x)
        self.become("watch", "cheer")

    @property
    def calm(self) -> bool:
        return self.state in ("walk", "watch", "cheer")

    # -- every step ------------------------------------------------------------
    def update(self, dt: float) -> None:
        """Everything but flying, which the world handles for all launched bodies alike."""
        self.tick(dt)
        self.wary, self.impressed = max(0.0, self.wary - dt), max(0.0, self.impressed - dt)
        if self.state == "walk":
            self._stroll(dt)
        elif self.state == "dive":
            self.vz -= 11 * dt
            vx, vy, z = self.vx, self.vy, self.z + self.vz * dt
            self.step(vx, vy, dt)
            self.z = max(space.floor(self.x, self.y), z)
            if self.t > 0.55:
                self.become("land", "land")
        elif self.state == "land" and self.t >= SHEETS[self.sheet].anims["land"].seconds:
            self.become("cheer", "cheer")
        elif self.state == "cheer" and self.t > 1.5 or self.state == "watch" and self.t > 2.6:
            self.become("walk", "walk")
            self.last, self.stuck = (self.x, self.y), 0.0

    def _stroll(self, dt):
        gx, gy = self.goal[0] + self.shift[0], self.goal[1] + self.shift[1]
        dx, dy = gx - self.x, gy - self.y
        d = math.hypot(dx, dy)
        if d < 0.7:
            self.goal = self.next_corner()
            return
        dx, dy = dx / d, dy / d
        side = self.dodge
        if side[2] > 0:
            side[2] -= dt
            dx, dy = dx * 0.35 + side[0], dy * 0.35 + side[1]
            d = math.hypot(dx, dy) or 1.0
            dx, dy = dx / d, dy / d
        self.turn(math.atan2(dy, dx), dt, 7.0)
        hit = self.step(dx * self.pace, dy * self.pace, dt)
        if hit:
            self.sidestep(hit.nx, hit.ny)
        self.stuck += dt
        if self.stuck > 2.5:                          # no progress: try another way
            if math.dist((self.x, self.y), self.last) < 0.8:
                self.goal = min(CORNERS, key=lambda c: math.dist(c, (self.x, self.y)) * self.rng.uniform(0.6, 1.6))
            self.last, self.stuck = (self.x, self.y), 0.0

    def sidestep(self, nx: float, ny: float) -> None:
        """Go round whatever is on the other side of this normal."""
        if self.dodge[2] > 0:
            return
        gx, gy = self.goal[0] - self.x, self.goal[1] - self.y
        k = 1.0 if ny * gx - nx * gy > 0 else -1.0    # the tangent that still leads to the goal
        self.dodge = [ny * k + nx * 0.5, -nx * k + ny * 0.5, 0.9]

    def next_corner(self) -> tuple:
        ways = PATHS.get(self.goal) or CORNERS
        here = self.goal
        # mostly keep going; turning straight back looks lost
        fresh = [w for w in ways if (w[0] - here[0]) * (here[0] - self.last[0]) + (w[1] - here[1]) * (here[1] - self.last[1]) >= 0]
        return self.rng.choice(fresh or ways)


def scatter(rng, count: int = COUNT) -> list:
    """The opening crowd, spread over every footpath."""
    crowd = []
    for i in range(count):
        a = rng.choice(CORNERS)
        b = rng.choice(PATHS[a])
        k = rng.random()
        x, y = space.free_spot(a[0] + (b[0] - a[0]) * k + rng.uniform(-0.8, 0.8), a[1] + (b[1] - a[1]) * k + rng.uniform(-0.8, 0.8))
        crowd.append(Extra(EXTRAS[i % len(EXTRAS)], x, y, b, rng))
    return crowd


def stand_near(rng, seen, x: float, y: float):
    """A spot on a footpath 25 to 60 m from (x, y) that seen(x, y) says is off screen, and where to walk
    from there: (x, y, goal). None if chance finds nothing."""
    for _ in range(12):
        a = rng.choice(CORNERS)
        b = rng.choice(PATHS[a])
        k = rng.random()
        px, py = a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
        if 25 < math.dist((px, py), (x, y)) < 60 and not seen(px, py) and space.free(px, py):
            return px, py, min(a, b, key=lambda c: math.dist(c, (x, y)))
    return None


def bark(rng, kind: str) -> str:
    return rng.choice(script.BARK[kind])
