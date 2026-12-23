"""What is solid in the district, and what holds you up. No drawing, nothing that moves.

A solid is a building, a palm or a cow. Heights are metres above the road, so anything
flying higher than a solid passes over it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from mass import iso
from mass.city import layout

CELL = 4.0
REACH = 1.7                     # largest radius touch() can be asked about
PALM_R, PALM_H = 0.175, 6.0
COW_R, COW_H = 0.85, 1.5
STEP = 0.45                     # a kerb this high is walked or driven up without noticing


@dataclass(frozen=True)
class Solid:
    """A box (r == 0) or a post of radius r about (x0, y0)."""
    x0: float
    y0: float
    x1: float
    y1: float
    h: float
    kind: str
    r: float = 0.0


@dataclass(frozen=True)
class Contact:
    nx: float                   # unit direction that leads out of the solid
    ny: float
    depth: float
    solid: Solid


class _Wedge:
    def __init__(self, ramp):
        a = math.radians(ramp.heading)
        self.x, self.y, self.c, self.s = ramp.x, ramp.y, math.cos(a), math.sin(a)
        self.length, self.half, self.slope = ramp.length, ramp.width / 2, ramp.height / ramp.length
        self.solid = Solid(ramp.x, ramp.y, ramp.x, ramp.y, ramp.height, "ramp")

    def local(self, x, y):
        dx, dy = x - self.x, y - self.y
        return dx * self.c + dy * self.s, dy * self.c - dx * self.s

    def height(self, x, y):
        u, v = self.local(x, y)
        return u * self.slope if 0.0 <= u <= self.length and abs(v) <= self.half else 0.0


def _solids():
    for b in layout.BUILDINGS:
        yield Solid(b.x0, b.y0, b.x1, b.y1, b.h, b.kind)
    for x, y in layout.PALMS:
        yield Solid(x, y, x, y, PALM_H, "palm", PALM_R)
    for x, y in layout.COWS:
        yield Solid(x, y, x, y, COW_H, "cow", COW_R)


SOLIDS = tuple(_solids())
WEDGES = tuple(_Wedge(r) for r in layout.RAMPS)


def _grid():
    cells = {}
    for s in SOLIDS:
        pad = REACH + s.r
        for i in range(int((s.x0 - pad) // CELL), int((s.x1 + pad) // CELL) + 1):
            for j in range(int((s.y0 - pad) // CELL), int((s.y1 + pad) // CELL) + 1):
                cells.setdefault((i, j), []).append(s)
    return {k: tuple(v) for k, v in cells.items()}


_CELLS = _grid()


def around(x: float, y: float) -> tuple:
    """Solids that could touch a circle here."""
    return _CELLS.get((int(x // CELL), int(y // CELL)), ())


def touch(x: float, y: float, r: float, z: float = 0.0):
    """The deepest Contact of a circle at height z with anything solid, or None."""
    best, found = 0.0, None
    for s in _CELLS.get((int(x // CELL), int(y // CELL)), ()):
        if z >= s.h:
            continue
        if s.r:
            dx, dy, reach = x - s.x0, y - s.y0, r + s.r
        else:
            dx = x - (s.x0 if x < s.x0 else s.x1 if x > s.x1 else x)
            dy = y - (s.y0 if y < s.y0 else s.y1 if y > s.y1 else y)
            reach = r
        d2 = dx * dx + dy * dy
        if d2 >= reach * reach:
            continue
        if d2 > 1e-12:
            d = math.sqrt(d2)
            if reach - d > best:
                best, found = reach - d, (dx / d, dy / d, s)
        elif s.r:
            best, found = reach, (1.0, 0.0, s)
        else:                                      # the centre is inside: leave by the nearest side
            d, nx, ny = min((x - s.x0, -1.0, 0.0), (s.x1 - x, 1.0, 0.0), (y - s.y0, 0.0, -1.0), (s.y1 - y, 0.0, 1.0))
            if d + r > best:
                best, found = d + r, (nx, ny, s)
    return Contact(found[0], found[1], best, found[2]) if found else None


def floor(x: float, y: float) -> float:
    """Height of the ground: 0, or the slope of a ramp."""
    for w in WEDGES:
        if abs(x - w.x) < 12 and abs(y - w.y) < 12:
            h = w.height(x, y)
            if h:
                return h
    return 0.0


def ramp_side(x: float, y: float, z: float, slack: float = STEP):
    """Contact with the high end or the flank of a ramp for something standing at height z."""
    for w in WEDGES:
        if abs(x - w.x) > 12 or abs(y - w.y) > 12:
            continue
        u, v = w.local(x, y)
        if 0.0 < u < w.length and abs(v) < w.half and u * w.slope > z + slack:
            back, side = w.length - u, w.half - abs(v)
            if back < side:
                return Contact(w.c, w.s, back, w.solid)
            k = math.copysign(1.0, v)
            return Contact(-w.s * k, w.c * k, side, w.solid)
    return None


def box_at(x: float, y: float):
    """The building whose footprint covers this point, or None."""
    for s in _CELLS.get((int(x // CELL), int(y // CELL)), ()):
        if not s.r and s.x0 < x < s.x1 and s.y0 < y < s.y1:
            return s
    return None


def free(x: float, y: float, r: float = 0.35) -> bool:
    """Room for someone to stand here."""
    return layout.in_bounds(x, y) and touch(x, y, r) is None and floor(x, y) < STEP


def free_spot(x: float, y: float, r: float = 0.35) -> tuple:
    """The nearest place to (x, y) with room to stand."""
    x, y = clamp(x, y)
    if free(x, y, r):
        return x, y
    for ring in range(1, 60):
        for k in range(16):
            a = k * math.pi / 8
            p = (x + math.cos(a) * ring * 0.5, y + math.sin(a) * ring * 0.5)
            if free(*p, r):
                return p
    return layout.START


def clear_line(ax, ay, bx, by, r: float = 0.3) -> bool:
    """Nothing solid between two points on the ground."""
    n = max(1, int(math.dist((ax, ay), (bx, by)) / 0.6))
    return all(touch(ax + (bx - ax) * i / n, ay + (by - ay) * i / n, r) is None for i in range(1, n + 1))


def clamp(x: float, y: float, margin: float = 3.2) -> tuple:
    """The nearest point inside the painted picture and out of the sea."""
    m = margin * 24
    x = min(x, layout.SEA - 1.1)
    px, py = iso.project(x, y)
    if m <= px <= iso.PICTURE[0] - m and m <= py <= iso.PICTURE[1] - m:
        return x, y
    x, y = iso.unproject(max(m, min(iso.PICTURE[0] - m, px)), max(m, min(iso.PICTURE[1] - m, py)))
    return min(x, layout.SEA - 1.1), y


def road_way(x: float, y: float) -> tuple:
    """Unit direction to the nearest road's centre line."""
    dx, dy = min((r - x for r in layout.ALONG_Y), key=abs), min((r - y for r in layout.ALONG_X), key=abs)
    if abs(dx) < abs(dy) or x > layout.SHORE - 1:
        return math.copysign(1.0, dx), 0.0
    return 0.0, math.copysign(1.0, dy)


def way_off(solid, x, y) -> tuple:
    """(direction x, y, metres) off the top of a solid: a short way that ends in the picture, towards a road if possible."""
    road = road_way(x, y)
    if solid.r:
        return (*road, solid.r)

    def cost(side):
        dx, dy, far = side
        out = (x + dx * (far + 2.0), y + dy * (far + 2.0))
        return far + (0 if (dx, dy) == road else 5) + (0 if layout.in_bounds(*out, 3.5) else 60) + (0 if touch(*out, 0.4) is None else 8)

    return min(((-1.0, 0.0, x - solid.x0), (1.0, 0.0, solid.x1 - x), (0.0, -1.0, y - solid.y0), (0.0, 1.0, solid.y1 - y)), key=cost)


def wrap(a: float) -> float:
    """An angle brought into -pi .. pi."""
    return (a + math.pi) % math.tau - math.pi
