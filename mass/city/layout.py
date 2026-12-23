"""The district of Kuzhambupuram, in metres. Physics collides with it and bake/city.py paints it.

The two big seafront and town roads each way make a 2x2 grid of blocks. On screen +x runs
down-right and +y down-left, so a block's low buildings sit on its -x/-y edges (they would
hide the road behind them) and its tall ones on its +x/+y edges.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

from mass.iso import PICTURE, project

ALONG_X = (42.0, 100.0, 158.0)       # y of each road that runs in the x direction
ALONG_Y = (42.0, 100.0, 158.0)       # x of each road that runs in the y direction
ROAD = 6.0                            # half width of the carriageway
WALK = 9.0                            # road centre to the outer edge of the footpath
LANE = 3.0                            # lane centre to road centre
SHORE, SEA = 167.0, 190.0             # sand from x=SHORE, water from x=SEA


@dataclass(frozen=True)
class Building:
    x0: float
    y0: float
    x1: float
    y1: float
    h: float
    kind: str                         # shop, house (tiled roof), lodge, cinema, godown, stall, market, hut, lighthouse, boat, cutout, stage
    name: str = ""


@dataclass(frozen=True)
class Ramp:
    """A wedge. (x, y) is the middle of its low edge; it climbs along `heading` degrees."""
    x: float
    y: float
    heading: float
    length: float
    width: float
    height: float
    name: str


BUILDINGS = (
    # block with the coffee stall
    Building(51, 79, 62, 91, 7.5, "shop", "HOTEL SAMBAR PALACE"),
    Building(66, 75, 78, 84, 4.0, "house"),
    Building(70, 86.6, 76, 90.2, 3.0, "stall", "KAAPI KAMALA"),
    Building(80, 80, 91, 91, 11.0, "lodge", "LAKSHYA LODGE"),
    Building(81, 64, 91, 77, 7.0, "shop", "MEENA TEXTILES"),
    Building(83, 52, 91, 61, 4.5, "shop", "XEROX & COFFIN BOX"),
    Building(51, 53, 61, 64, 3.2, "house"),
    Building(65, 53, 77, 63, 3.2, "house"),
    # cinema block
    Building(111, 72, 137, 90, 12.0, "cinema", "ROCKET TALKIES"),
    Building(140.5, 89.2, 146.5, 90, 9.5, "cutout", "VOLTAGE STAR"),
    Building(138, 60, 149, 76, 6.5, "shop", "MASS MOBILES"),
    Building(140, 51, 149, 58, 4.0, "shop", "HAIR BY GRAVITY"),
    Building(111, 53, 122, 62, 3.2, "house"),
    Building(126, 53, 136, 61, 3.2, "house"),
    # market square (open in the middle)
    Building(53, 109, 59, 112.5, 2.7, "market", "BANANA"),
    Building(61, 109, 67, 112.5, 2.7, "market", "ONION"),
    Building(69, 109, 75, 112.5, 2.7, "market", "FLOWERS"),
    Building(51, 115, 54.5, 121, 2.7, "market", "BRINJAL"),
    Building(51, 123, 54.5, 129, 2.7, "market", "MANGO"),
    Building(51, 131, 54.5, 137, 2.7, "market", "POTS"),
    Building(57, 139, 69, 149, 6.0, "shop", "GREENS & GRAVY"),
    Building(72, 139, 80, 149, 5.0, "shop", "TAILOR TIGHT-FIT"),
    Building(82, 111, 91, 120, 6.0, "shop", "PLASTIC CHAIR WORLD"),
    # Kesavan's block
    Building(124, 121, 148, 147, 8.0, "godown", "KESAVAN COCONUT GODOWN"),
    Building(122, 109, 133, 117, 3.2, "house"),
    Building(137, 109, 148, 117, 3.2, "house"),
    # north side
    Building(51, 19, 63, 33, 9.0, "lodge", "HOTEL SECOND HALF"),
    Building(65, 21, 77, 33, 6.5, "shop", "GOLD LOAN IN 5 MIN"),
    Building(79, 18, 91, 33, 12.0, "lodge", "TOWER OF TUITION"),
    Building(109, 20, 122, 33, 8.0, "shop", "BIRYANI UNIVERSITY"),
    Building(124, 18, 135, 33, 10.5, "lodge", "STUNT UNION OFFICE"),
    Building(137, 21, 149, 33, 6.0, "shop", "MOUSTACHE BANK"),
    Building(53, 3, 89, 15, 9.0, "lodge"),
    Building(111, 3, 147, 14, 10.0, "lodge"),
    # west side
    Building(20, 51, 33, 63, 6.5, "shop", "DR. DISHYUM CLINIC"),
    Building(21, 65, 33, 76, 9.0, "lodge", "FANS ASSOCIATION H.Q."),
    Building(19, 78, 33, 91, 5.0, "shop", "PUNCTURE & PHILOSOPHY"),
    Building(2, 55, 15, 88, 7.0, "lodge"),
    Building(26, 112, 31, 117, 3.0, "house"),
    Building(21, 127, 29, 134, 3.4, "hut"),
    # the beach
    Building(172, 58, 177, 63, 17.0, "lighthouse"),
    Building(168.5, 84, 173, 90, 2.8, "hut", "FISH FRY"),
    Building(168.5, 111, 173, 117, 2.8, "hut", "TENDER COCONUT (BANNED)"),
    Building(178, 95, 180.6, 103, 1.5, "boat"),
    Building(183, 104, 185.6, 112, 1.5, "boat"),
    Building(177, 118, 179.6, 125, 1.5, "boat"),
    # fans' function ground
    Building(58, 178, 70, 186, 1.4, "stage", "100 DAYS CELEBRATION"),
)

RAMPS = (
    Ramp(78, 129, 0, 9, 5, 2.8, "MARKET SAND HEAP"),
    Ramp(176, 141, -90, 9, 5, 2.4, "FISHERMAN'S PLANK"),
    Ramp(76, 173.5, 0, 9, 5, 2.8, "FUNCTION RAMP"),
)

PALMS = (                              # trunks: solid, 0.35 m across
    (63.8, 70), (79, 58), (64, 86), (108, 66), (124, 67), (134, 68), (110, 144), (112, 112), (120, 148),
    (78, 134), (56, 145), (92.2, 92.2), (108, 92.2), (149.5, 92.2), (92.4, 107.6), (150.5, 107.6),
    (34.2, 95), (34.2, 107.6), (50, 150.5), (92.4, 150.5), (108, 150.5), (150, 150.5),
    (4, 108), (11, 113), (18, 107), (7, 121), (15, 124), (24, 121), (3, 133), (12, 137), (18, 143), (30, 141),
    (24, 148), (33, 128),
    (169, 68), (174, 75), (170, 97), (175, 106), (170, 124), (174, 131), (169, 146), (175, 152),
    (56, 172), (78, 189), (104, 171), (120, 176), (138, 172), (150, 182),
)

COWS = ((100, 100), (56, 100), (158, 118))      # on centre lines, clear of both lanes
CARTS = ((60, 118), (65, 125), (71, 119), (60, 132), (68, 133.5), (75, 116.5), (64, 93), (87, 107), (113, 93),
         (131, 93), (93.5, 72), (151, 82), (134, 107), (35, 71), (170, 92.5))
CRATES = ((114, 120), (116, 124), (113, 130), (118, 139), (112, 137), (117, 145), (121, 119.5), (151, 126), (151, 142))
POTS = ((56, 133), (57.5, 129), (113, 172), (116, 174.5), (112, 175.5), (115, 177.5), (181, 128), (176, 128.5))
PARKED = (("auto", 80, 94.9, 0.0), ("lorry", 107.6, 120, 90.0), ("sedan", 118, 94.9, 0.0), ("auto", 37, 82, -90.0),
          ("auto", 152.9, 70, -90.0), ("lorry", 171, 137, -90.0))      # kind, x, y, heading in degrees

START = (63.0, 95.5)                   # where Velu begins
PLACES = {"stall": (73.0, 92.6), "godown": (154.0, 134.0)}

SOLIDS = BUILDINGS                     # everything with walls


def on_road(x: float, y: float, margin: float = 0.0) -> bool:
    if x > SHORE - 1:
        return False
    return any(abs(y - r) < ROAD + margin for r in ALONG_X) or any(abs(x - r) < ROAD + margin for r in ALONG_Y)


def on_walk(x: float, y: float) -> bool:
    return x < SHORE and not on_road(x, y) and (any(abs(y - r) < WALK for r in ALONG_X) or any(abs(x - r) < WALK for r in ALONG_Y))


def in_bounds(x: float, y: float, margin: float = 3.0) -> bool:
    """Inside the painted picture and out of the sea."""
    px, py = project(x, y)
    m = margin * 24
    return m < px < PICTURE[0] - m and m < py < PICTURE[1] - m and x < SEA - 1


def lane(axis: str, road: float, direction: int) -> float:
    """Centre line of the left-hand lane. axis 'x' travels along x (road is its y) and the other way round."""
    return road - direction * LANE if axis == "x" else road + direction * LANE


def _onto_road(x: float, y: float):
    """Nearest point on a road centre line: (px, py, axis, road)."""
    ry = min(ALONG_X, key=lambda r: abs(y - r))
    rx = min(ALONG_Y, key=lambda r: abs(x - r))
    return (x, ry, "x", ry) if abs(y - ry) <= abs(x - rx) else (rx, y, "y", rx)


def _keep_left(points: list) -> list:
    """Move road-centre waypoints into the lane for the way each leg travels."""
    out = [list(p) for p in points]
    for i, (p, q) in enumerate(zip(points, points[1:])):
        if p == q:
            continue
        along_x = p[1] == q[1]
        d = math.copysign(LANE, q[0] - p[0]) if along_x else math.copysign(LANE, q[1] - p[1])
        for j in (i, i + 1):
            if along_x:
                out[j][1] = points[j][1] - d
            else:
                out[j][0] = points[j][0] + d
    return [tuple(p) for p in out]


def route(a: tuple, b: tuple) -> list:
    """Waypoints from a to b along the roads, keeping to the left-hand lane, ending at b itself."""
    ax, ay, a_axis, a_road = _onto_road(*a)
    bx, by, b_axis, b_road = _onto_road(*b)
    if (a_axis, a_road) == (b_axis, b_road):
        return _keep_left([(ax, ay), (bx, by)]) + [tuple(b)]
    start, end = (ax, ay), (bx, by)
    nodes = {(x, y) for x in ALONG_Y for y in ALONG_X} | {start, end}

    def joined(p, q):
        for axis in (0, 1):
            roads = ALONG_X if axis else ALONG_Y
            if p[axis] == q[axis] and p[axis] in roads:
                lo, hi = sorted((p[1 - axis], q[1 - axis]))
                return not any(n not in (p, q) and n[axis] == p[axis] and lo < n[1 - axis] < hi for n in nodes)
        return False

    best, came, queue = {start: 0.0}, {}, [(0.0, start)]
    while queue:
        d, p = heapq.heappop(queue)
        if p == end:
            break
        for q in nodes:
            if q != p and joined(p, q):
                nd = d + math.dist(p, q)
                if nd < best.get(q, 1e9):
                    best[q], came[q] = nd, p
                    heapq.heappush(queue, (nd, q))
    trail = [end]
    while trail[-1] in came:
        trail.append(came[trail[-1]])
    return _keep_left(trail[::-1]) + [tuple(b)]
