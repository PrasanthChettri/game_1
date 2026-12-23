"""Ordinary traffic. Vehicles run on rails: each follows a line through the lanes, so it can never wander off
or jam against a wall. It is only pushed off its line by a nudge, or by being hit hard, when it stops being traffic.
"""
from __future__ import annotations

import bisect
import math

from mass import iso
from mass.city import layout, space
from mass.city.vehicles import Vehicle

COUNT = 12
LANE = 2.7                      # a little nearer the centre than layout.LANE, to clear parked vehicles
CRUISE = {"auto": 8.5, "sedan": 9.0, "jeep": 9.0, "lorry": 7.0, "bus": 6.5}
MIX = ("auto",) * 5 + ("sedan",) * 3 + ("lorry",) * 2 + ("bus",) * 2
LOOK = (1.2, 2.8, 4.6, 6.6, 8.8, 11.2, 13.8)      # metres past the bumper that a driver checks
BRAKE = 6.0
OUTSIDE = 170                   # pixels past the picture's edge where nothing can be seen


def _outside(x, y) -> bool:
    px, py = iso.project(x, y)
    return not (-OUTSIDE < px < iso.PICTURE[0] + OUTSIDE and -OUTSIDE < py < iso.PICTURE[1] + OUTSIDE)


def _edge(way, road) -> float:
    """How far along a road, going `way` from its last junction, it is out of sight."""
    along = 158.0 if way[0] + way[1] > 0 else 42.0
    while not _outside(*((along, road) if way[0] else (road, along))):
        along += way[0] + way[1]
    return along


def lane(way, road, along) -> tuple:
    """The point `along` a road (x or y, whichever it runs in) in the lane for direction `way`."""
    return (along, road - way[0] * LANE) if way[0] else (road + way[1] * LANE, along)


# Every way in from beyond the picture: (direction of travel, road, where it starts)
ENTRIES = tuple([((1, 0), r, _edge((-1, 0), r)) for r in layout.ALONG_X]
                + [((0, d), r, _edge((0, -d), r)) for r in layout.ALONG_Y for d in (1, -1)])


class Driver:
    """The line one vehicle follows, and where on it the vehicle is."""

    def __init__(self, vehicle: Vehicle, way, road, along, rng):
        self.v, self.rng = vehicle, rng
        self.way, self.road = way, road
        self.pts, self.cum = [lane(way, road, along)], [0.0]
        self.s, self.speed = 0.0, 0.0
        self.cruise = CRUISE[vehicle.kind] * rng.uniform(0.88, 1.12)
        self.turns = []                          # (s where a junction begins, s where it ends, node, way in, turn)
        self.last = False                        # the line now runs out of the picture
        self.side = self.side_goal = 0.0         # metres to the right of the line, for going round things
        self.push = [0.0, 0.0]                   # shoved off the line by this much
        self.gap = 99.0                          # clear metres ahead of the bumper
        self.block = None                        # what is in the way
        self.wait, self.bold = 0.0, 0.0          # seconds held up; seconds of not caring
        self.queue = 0.0                         # seconds waiting for a junction
        self.inside = None                       # (way in, turn) of the junction it has taken
        self.cleared = -99.0                     # where on the line the last junction ended
        self.look = rng.randrange(5)
        nodes = layout.ALONG_Y if way[0] else layout.ALONG_X
        d = way[0] + way[1]
        ahead = [n for n in nodes if (n - along) * d > 8]
        self._add(lane(way, road, along + d))
        self._leg(min(ahead, key=lambda n: abs(n - along)) if ahead else None)
        self.pose()

    # -- the line -------------------------------------------------------------
    def _add(self, p) -> None:
        d = math.dist(self.pts[-1], p)
        if d > 1e-6:
            self.pts.append(p)
            self.cum.append(self.cum[-1] + d)

    def _leg(self, node) -> None:
        """Remember the next junction on this road, or run to the edge of the picture."""
        self.node = node
        if node is None:
            self._add(lane(self.way, self.road, _edge(self.way, self.road)))
            self.last = True

    def plan(self, focus) -> None:
        """Extend the line through the next junction, leaning towards `focus` so the streets there stay busy."""
        if self.last:
            return
        way, d = self.way, self.way[0] + self.way[1]
        cross = self.node
        here = (cross, self.road) if way[0] else (self.road, cross)
        options = [w for w in ((1, 0), (-1, 0), (0, 1), (0, -1)) if w != (-way[0], -way[1])]
        options = [w for w in options if not (w == (1, 0) and here[0] == 158.0)]           # the road stops at the sand

        def liking(w):
            towards = (focus[0] - here[0]) * w[0] + (focus[1] - here[1]) * w[1]
            leaves = _next(here, w) is None
            return (3.0 if towards > 8 else 1.0) * (0.35 if leaves else 1.0) * (1.3 if w == way else 1.0)

        new = self.rng.choices(options, [liking(w) for w in options])[0]
        begin = lane(way, self.road, cross - d * 8.0)
        self._add(begin)
        start, turn = self.cum[-1], ""
        if new == way:
            self._add(lane(way, self.road, cross + d * 8.0))
        else:
            road = here[1] if new[0] else here[0]
            a, b = lane(way, self.road, 0), lane(new, road, 0)
            corner = (b[0], a[1]) if way[0] else (a[0], b[1])
            turn = "left" if way[0] * new[1] - way[1] * new[0] < 0 else "right"
            k = 4.4 if turn == "left" else 3.4
            p0 = (corner[0] - way[0] * k, corner[1] - way[1] * k)
            p2 = (corner[0] + new[0] * k, corner[1] + new[1] * k)
            for i in range(7):
                t = i / 6
                self._add(tuple((1 - t) ** 2 * p0[n] + 2 * t * (1 - t) * corner[n] + t * t * p2[n] for n in (0, 1)))
            self.road = road
        self.turns.append((start, self.cum[-1], here, way, turn))
        self.way = new
        self._leg(_next(here, new))

    def at(self, s: float) -> tuple:
        """The point s metres along the line, carrying on straight past either end."""
        cum, pts = self.cum, self.pts
        i = max(1, min(len(cum) - 1, bisect.bisect_left(cum, s)))
        (ax, ay), (bx, by) = pts[i - 1], pts[i]
        k = (s - cum[i - 1]) / (cum[i] - cum[i - 1])
        return ax + (bx - ax) * k, ay + (by - ay) * k

    def pose(self) -> None:
        """Put the vehicle on its line: both axles on it, so long ones cut corners properly."""
        v, half = self.v, self.v.length * 0.32
        (ax, ay), (bx, by) = self.at(self.s - half), self.at(self.s + half)
        heading = math.atan2(by - ay, bx - ax)
        c, s = math.cos(heading), math.sin(heading)
        v.heading = heading if not self.side_goal and abs(self.side) < 0.05 else space.wrap(
            heading + max(-0.45, min(0.45, (self.side_goal - self.side) * 0.3)))
        v.x = (ax + bx) / 2 - s * self.side + self.push[0]
        v.y = (ay + by) / 2 + c * self.side + self.push[1]
        v.vx, v.vy = c * self.speed, s * self.speed

    # -- judgement --------------------------------------------------------------
    def clear_ahead(self, things, side: float, far: float = LOOK[-1]) -> tuple:
        """(clear metres, what is in the way) along the line shifted `side` metres to the right.
        things is a list of (circles, radius, owner)."""
        half, front = self.v.r + 0.12, self.s + self.v.reach
        for d in LOOK:
            if d > far:
                break
            x, y = self.at(front + d)
            if side:
                bx, by = self.at(front + d - 1.0)
                x, y = x - (y - by) * side, y + (x - bx) * side
            for spots, r, owner in things:
                need = (half + r) ** 2
                for sx, sy in spots:
                    if (sx - x) ** 2 + (sy - y) ** 2 < need:
                        return max(0.0, d - r), owner
        return 99.0, None


def _pass(way, turn, other_way, other_turn) -> bool:
    """Can two vehicles be in a junction at once? Followers can, and oncoming ones if neither cuts across."""
    if way == other_way:
        return True
    return way == (-other_way[0], -other_way[1]) and "right" not in (turn, other_turn)


def _next(here, way):
    """Where along the road the junction after `here` is, going `way`; None if the road leaves the picture."""
    nodes, now = (layout.ALONG_Y, here[0]) if way[0] else (layout.ALONG_X, here[1])
    i = nodes.index(now) + way[0] + way[1]
    return nodes[i] if 0 <= i < len(nodes) else None


class Traffic:
    def __init__(self, world, count: int = COUNT):
        self.w, self.count = world, count
        self.held = {}                           # junction -> [drivers inside, closed to more]
        self.due = 0.0
        for i in range(count):
            self._place(MIX[i % len(MIX)])

    def drivers(self) -> list:
        return [v.driver for v in self.w.vehicles if isinstance(v.driver, Driver)]

    def _room(self, x, y, need=15.0) -> bool:
        return all(math.dist((x, y), (o.x, o.y)) > need for o in self.w.vehicles)

    def _place(self, kind) -> None:
        """Somewhere in mid-block, at the start of the game."""
        rng = self.w.rng
        for _ in range(60):
            way = rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
            road, k = rng.choice(layout.ALONG_X), rng.choice((71.0, 129.0)) + rng.uniform(-15, 15)
            x, y = lane(way, road, k)
            if self._room(x, y, 20) and math.dist((x, y), layout.START) > 22:
                return self._join(kind, way, road, k)

    def _join(self, kind, way, road, along) -> None:
        v = Vehicle(kind, 0, 0)
        v.driver = Driver(v, way, road, along, self.w.rng)
        v.driver.speed = v.driver.cruise * 0.7
        self.w.vehicles.append(v)

    def enter(self) -> None:
        """One more vehicle drives in from beyond the picture, preferring roads near Velu."""
        you, rng = self.w.you, self.w.rng
        ways = [(e, lane(*e)) for e in ENTRIES]
        ways = [(e, p) for e, p in ways if self._room(*p)]
        if ways:
            e = rng.choices([e for e, _ in ways], [1 / (30 + math.dist(p, (you.x, you.y))) ** 2 for _, p in ways])[0]
            self._join(rng.choice(MIX), *e)

    def release(self, driver) -> None:
        """Forget a driver who has left the road."""
        for node in [n for n, held in self.held.items() if driver in held[0]]:
            self._let_go(node, driver)

    def _let_go(self, node, driver) -> None:
        held = self.held.get(node)
        if held and driver in held[0]:
            held[0].remove(driver)
            if not held[0]:
                del self.held[node]

    def update(self, dt: float) -> None:
        w, drivers = self.w, self.drivers()
        self.due -= dt
        if len(drivers) < self.count and self.due <= 0:
            self.due = 1.5
            self.enter()
        for d in drivers:
            d.look -= 1
            if d.look <= 0:
                d.look = 5
                self._look(d)
            self._go(d, dt)
        for d in drivers:
            if d.last and d.s > d.cum[-1] or d.wait > 22 and not w.seen(d.v.x, d.v.y):
                self.release(d)
                w.vehicles.remove(d.v)

    def _things(self, d) -> list:
        """What could be in this driver's way, near enough to matter."""
        w, v = self.w, d.v
        c, s, reach = math.cos(v.heading), math.sin(v.heading), v.reach
        near = []
        for o in w.vehicles:
            dx, dy = o.x - v.x, o.y - v.y
            if o is not v and abs(dx) < 27 and abs(dy) < 27 and o.z < 2.5 and dx * c + dy * s > -reach - o.reach:
                near.append((o.spots(), o.r, o))
        for b in w.bodies():
            dx, dy = b.x - v.x, b.y - v.y
            if abs(dx) < 21 and abs(dy) < 21 and b.z < 2.0 and dx * c + dy * s > 0:
                near.append((((b.x, b.y),), 0.4, b))
        for cow in layout.COWS:
            if abs(cow[0] - v.x) < 21 and abs(cow[1] - v.y) < 21:
                near.append(((cow,), space.COW_R, "cow"))
        return near

    def _look(self, d) -> None:
        w = self.w
        while not d.last and d.cum[-1] - d.s < 32:
            d.plan((w.you.x, w.you.y))
        things = self._things(d)
        d.gap, d.block = d.clear_ahead(things, d.side)
        room = d.turns[0][0] - d.s - d.v.reach if d.turns else 99.0      # metres before the next junction begins
        if d.bold > 0:
            d.gap, d.block = 99.0, None
        elif d.side_goal:
            passed = all(math.dist((d.v.x, d.v.y), (o.x, o.y)) > d.v.reach + o.reach + 1
                         for o in w.vehicles if o is not d.v and not isinstance(o.driver, Driver))
            if d.clear_ahead(things, 0.0)[1] is None and passed or room < 9:
                d.side_goal = 0.0                                      # past it: back into lane
            elif d.wait > 5.0:
                d.bold, d.wait = 3.0, 0.0
        elif d.block and d.wait > 2.4:
            queueing = isinstance(getattr(d.block, "driver", None), Driver)
            if queueing or room < 22 or d.s - d.v.reach < d.cleared:   # never overtake at a junction, or jump a queue
                if d.wait > (16.0 if queueing else 5.5):
                    d.bold, d.wait = 3.0, 0.0                          # shove through
                return
            for side in (3.2, -2.2, 5.4):
                if d.clear_ahead(things, side)[1] is None:
                    d.side_goal, d.wait = side, 0.0
                    return
            if d.wait > 7.0:
                d.bold, d.wait = 3.0, 0.0

    def _may_enter(self, d) -> bool:
        """Take the next junction, if it is free and there is room to come out the other side."""
        begin, end, node, way, turn = d.turns[0]
        if d.gap < begin - d.s - d.v.reach:
            return False                                               # someone ahead has not gone in yet
        held = self.held.get(node)
        if held and (held[1] or not all(_pass(way, turn, *o.inside) for o in held[0])):
            if d.speed < 0.3:
                held[1] = True                                         # others are waiting: no more joining on
            return False
        x, y = d.at(end + d.v.reach)
        for o in self.w.vehicles:
            if o is not d.v and o.speed < 1.5 and abs(o.x - x) < 14 and abs(o.y - y) < 14 and isinstance(o.driver, Driver) \
                    and o.gap(x, y) < d.v.reach:
                return False
        d.inside = (way, turn)
        if held:
            held[0].append(d)
        else:
            self.held[node] = [[d], False]
        return True

    def _go(self, d, dt) -> None:
        w = self.w
        goal = d.cruise
        while d.turns and d.s - d.v.reach > d.turns[0][1]:             # clear of a junction
            _, d.cleared, node, _, _ = d.turns.pop(0)
            self._let_go(node, d)
        if d.turns:
            begin, end, node, way, turning = d.turns[0]
            dist = begin - d.s - d.v.reach
            if turning and d.s < end:
                goal = min(goal, math.sqrt(4.6 ** 2 + 2 * BRAKE * max(0.0, dist)))
            held = self.held.get(node)
            if not (held and d in held[0]) and -3 < dist < goal * goal / (2 * BRAKE) + 2 and d.bold <= 0 and not self._may_enter(d):
                goal = min(goal, math.sqrt(2 * BRAKE * max(0.0, dist - 0.3)))
                if d.speed < 0.2:
                    d.queue += dt
                    if d.queue > 20:
                        d.bold, d.queue = 3.0, 0.0
        if d.gap < 90:
            goal = min(goal, math.sqrt(2 * BRAKE * max(0.0, d.gap - 1.4)))
        d.speed = min(goal, d.speed + 4.0 * dt) if goal > d.speed else max(goal, d.speed - 16.0 * dt)
        d.bold = max(0.0, d.bold - dt)
        if d.speed < 0.3 and d.block is not None:
            before, d.wait = d.wait, d.wait + dt
            if before < 1.6 <= d.wait or before < 5.0 <= d.wait:
                w.honk(d.v)
        elif d.speed > 2.0:
            d.wait = d.queue = 0.0
        step = d.speed * dt
        d.s += step
        if d.side != d.side_goal:
            shift = min(abs(d.side_goal - d.side), step * 0.7)
            d.side += math.copysign(shift, d.side_goal - d.side)
        k = math.exp(-1.2 * dt)
        d.push[0] *= k
        d.push[1] *= k
        d.pose()
