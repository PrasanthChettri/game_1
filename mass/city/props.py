"""Things on the street that exist to be driven through, and the bits that come out of them."""
from __future__ import annotations

import math

from mass.city import layout, space

SHAPE = {"cart": (0.95, 1.3), "crate": (0.5, 0.9), "pots": (0.45, 0.9)}        # radius, height
SPILL = {"cart": (("mango", 6), ("banana", 4), ("idli", 2)), "crate": (("coconut", 5),), "pots": ()}
SPLINTERS = {"cart": ((150, 98, 52), (232, 150, 50), (214, 70, 44), (120, 150, 60)),
             "crate": ((150, 104, 62), (112, 74, 44), (240, 232, 210)),
             "pots": ((190, 92, 56), (160, 70, 44), (214, 120, 80))}
MOST = 70                       # loose bits alive at once
MENDS = 25.0                    # seconds until a broken one can be back, once nobody is looking


class Prop:
    def __init__(self, kind, x, y):
        self.kind, self.x, self.y = kind, x, y
        self.r, self.height = SHAPE[kind]
        self.whole, self.t = True, 0.0


class Props:
    def __init__(self, rng):
        self.rng = rng
        self.all = [Prop(k, x, y) for k, spots in (("cart", layout.CARTS), ("crate", layout.CRATES), ("pots", layout.POTS)) for x, y in spots]
        self.cells = {}
        for p in self.all:
            for i in range(int((p.x - 3) // 4), int((p.x + 3) // 4) + 1):
                for j in range(int((p.y - 3) // 4), int((p.y + 3) // 4) + 1):
                    self.cells.setdefault((i, j), []).append(p)
        self.loose = []                          # [anim, x, y, z, vx, vy, vz, seconds left, clock]

    def near(self, x: float, y: float, r: float) -> list:
        """Whole ones that a circle touches."""
        return [p for p in self.cells.get((int(x // 4), int(y // 4)), ())
                if p.whole and (p.x - x) ** 2 + (p.y - y) ** 2 < (p.r + r) ** 2]

    def smash(self, p: Prop, vx: float, vy: float) -> None:
        """Break it, throwing its contents the way of (vx, vy)."""
        p.whole, p.t = False, 0.0
        for anim, n in SPILL[p.kind]:
            for _ in range(n):
                self.throw(anim, p.x, p.y, 0.8, vx, vy)

    def throw(self, anim, x, y, z, vx, vy, up=6.0) -> None:
        r = self.rng
        a, s = r.random() * math.tau, r.uniform(0.5, 4.0)
        self.loose.append([anim, x, y, z, vx * r.uniform(0.3, 0.9) + math.cos(a) * s, vy * r.uniform(0.3, 0.9) + math.sin(a) * s,
                           up * r.uniform(0.6, 1.5), r.uniform(3.0, 5.0), r.random()])
        del self.loose[:-MOST]

    def update(self, dt: float, seen) -> None:
        for b in self.loose:
            b[7] -= dt
            if b[3] <= 0.0 and b[6] == 0.0 and abs(b[4]) + abs(b[5]) < 0.2:
                continue
            b[8] += dt
            b[6] -= 13.0 * dt
            x, y = b[1] + b[4] * dt, b[2] + b[5] * dt
            c = space.touch(x, y, 0.15, b[3])
            if c:
                x, y = x + c.nx * c.depth, y + c.ny * c.depth
                into = b[4] * c.nx + b[5] * c.ny
                if into < 0:
                    b[4], b[5] = b[4] - 1.5 * into * c.nx, b[5] - 1.5 * into * c.ny
            b[1], b[2], b[3] = x, y, b[3] + b[6] * dt
            if b[3] < 0:
                b[3] = 0.0
                b[4], b[5] = b[4] * 0.6, b[5] * 0.6
                b[6] = -b[6] * 0.45 if b[6] < -1.5 else 0.0
        self.loose = [b for b in self.loose if b[7] > 0]
        for p in self.all:
            if not p.whole:
                p.t += dt
                if p.t > MENDS and not seen(p.x, p.y):
                    p.whole = True
