"""Kesavan's Husk Boys in the street: jeeps that chase, and men who attack politely, one at a time."""
from __future__ import annotations

import math

from mass import script, ui
from mass.cast import SHEETS
from mass.city import extras, layout, space, vehicles
from mass.city.people import Body
from mass.city.traffic import lane
from mass.city.vehicles import Vehicle

ANIMS = SHEETS["husk_city"].anims
PUNCH_AT = ANIMS["punch"].contact / ANIMS["punch"].fps
RING = 3.4                      # metres at which they wait their turn
PER_JEEP = 2
MOST_AFOOT = 4


class Husk(Body):
    """States: chase, tell (about to swing), swing, fly, down, flee."""
    height = 1.9

    def __init__(self, x, y, side):
        super().__init__("husk_city", x, y)
        self.side, self.swung, self.by_velu = side, False, False       # side: which way round Velu he drifts
        self.become("chase", "run")


class Crew:
    """Whoever is driving a jeep. aboard counts the Husk Boys still in it."""

    def __init__(self, rng):
        self.rng, self.aboard = rng, PER_JEEP
        self.route, self.think = [], 0.0
        self.back = self.rest = 0.0              # seconds left of backing off, and of catching breath
        self.slow, self.last, self.stuck = 0.0, None, 0
        self.stop = False

    @property
    def rested(self) -> bool:
        return self.rest <= 0

    def back_off(self, seconds: float) -> None:
        self.back, self.rest, self.think = seconds, seconds + 1.6, 0.0


class Gang:
    def __init__(self, world):
        self.w = world
        self.most, self.pause = 0, 0.0           # how many jeeps may hunt at once; seconds until the next
        self.every = 3.0
        self.husks = []
        self.down = 0                            # jeeps flattened so far
        self.turn, self.calm = None, 0.0         # whose turn it is to hit Velu, and seconds before the next turn

    # -- what others ask --------------------------------------------------------
    @staticmethod
    def crewed(v) -> bool:
        """Is this a Husk jeep with someone at the wheel?"""
        return isinstance(v.driver, Crew)

    def jeeps(self) -> list:
        return [v for v in self.w.vehicles if isinstance(v.driver, Crew)]

    def hunt(self, most: int, soon: float = 1.5, every: float = 3.0) -> None:
        """Send up to `most` jeeps at a time from now on."""
        self.most, self.pause, self.every = most, soon, every

    def clear(self) -> None:
        """Everybody go home: used between takes."""
        for v in self.jeeps():
            self.w.vehicles.remove(v)
        self.husks, self.turn = [], None
        self.pause = 5.0

    # -- jeeps ------------------------------------------------------------------
    def flattened(self, v, by_velu=True) -> None:
        """A jeep has met its end. Its crew leave by the roof."""
        crew, w = v.driver, self.w
        v.driver = None
        self.down += 1
        self.pause = max(self.pause, self.every)
        for i in range(crew.aboard):
            h = Husk(*space.free_spot(v.x + i, v.y - i), 1)
            h.by_velu = by_velu
            self.husks.append(h)
            a = w.rng.random() * math.tau
            h.launch(v.vx * 0.5 + math.cos(a) * 4, v.vy * 0.5 + math.sin(a) * 4, 10 + 3 * i)
            w.hero.stats["launched"] += by_velu
            if i == 0:
                w.bark(h, "husk_jeep", 1.0)

    def pile_out(self, v) -> None:
        """The crew jump down to fight on foot."""
        crew, w = v.driver, self.w
        c, s = math.cos(v.heading), math.sin(v.heading)
        for i in range(min(crew.aboard, MOST_AFOOT)):
            k = 1 if i % 2 else -1
            self.husks.append(Husk(*space.free_spot(v.x - s * k * (v.r + 0.7), v.y + c * k * (v.r + 0.7)), k))
        crew.aboard = 0
        w.bark(self.husks[-1] if self.husks else v, "husk_chase", 1.0)

    def _spawn(self) -> None:
        w, you, rng = self.w, self.w.you, self.w.rng
        spots = []
        for way in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for road in layout.ALONG_X:
                for along in range(20, 184, 9):
                    x, y = lane(way, road, along)
                    d = math.dist((x, y), (you.x, you.y))
                    if 30 < d < 75 and x < 163 and layout.in_bounds(x, y, -4) and not w.seen(x, y) and \
                            all(math.dist((x, y), (o.x, o.y)) > 9 for o in w.vehicles):
                        towards = (you.x - x) * way[0] + (you.y - y) * way[1] > 0
                        spots.append((d - 30 * towards + rng.uniform(0, 12), x, y, math.atan2(way[1], way[0])))
        if spots:
            _, x, y, heading = min(spots)
            v = Vehicle("jeep", x, y, heading, Crew(rng))
            v.vx, v.vy = math.cos(heading) * 8, math.sin(heading) * 8
            w.vehicles.append(v)
            w.sound("horn_lorry", x, y, 0.5)

    def update(self, dt: float) -> None:
        w = self.w
        jeeps = self.jeeps()
        self.pause -= dt
        if self.most > len(jeeps) and self.pause <= 0 and w.you.state != "cut":
            self._spawn()
            self.pause = 1.2
        for v in jeeps:
            self._drive(v, v.driver, dt)
        self._afoot(dt)

    def _drive(self, v, crew, dt) -> None:
        w, you = self.w, self.w.you
        crew.rest = max(0.0, crew.rest - dt)
        d = math.dist((v.x, v.y), (you.x, you.y))
        away = math.atan2(v.y - you.y, v.x - you.x)
        if crew.back > 0:
            crew.back -= dt
            vehicles.steer(v, away, dt, 0.7)
            return
        crew.think -= dt
        if crew.think <= 0:
            crew.think = 0.4 + 0.1 * crew.rng.random()
            direct = d < 24 and space.clear_line(v.x, v.y, you.x, you.y, 0.9)
            crew.route = [] if direct else layout.route((v.x, v.y), (you.x, you.y))
            crew.stop = direct and not w.ride and crew.aboard > 0 and d < 12
        if crew.stop:
            vehicles.steer(v, None, dt, 0.0)
            if v.speed < 1.0:
                crew.stop = False
                if len(self.husks) < MOST_AFOOT:
                    self.pile_out(v)
                crew.back_off(1.4)
            return
        if not w.ride and d < 16 and not crew.rested:                 # rev menacingly and wait
            vehicles.steer(v, math.atan2(-math.sin(away), -math.cos(away)), dt, 0.12)
            return
        while crew.route and math.dist((v.x, v.y), crew.route[0]) < 5.5:
            crew.route.pop(0)
        lead = min(0.6, d / 30)
        goal = crew.route[0] if crew.route else (you.x + you.vx * lead, you.y + you.vy * lead)
        gas = 0.92 if crew.route or w.ride else 0.75
        vehicles.steer(v, math.atan2(goal[1] - v.y, goal[0] - v.x), dt, gas)
        crew.slow = crew.slow + dt if v.speed < 1.5 else 0.0
        if crew.slow > 1.1:                                           # stuck on something: back out, or start again elsewhere
            crew.slow, crew.stuck = 0.0, crew.stuck + 1
            crew.back = 0.8 + 0.5 * crew.rng.random()
            if crew.stuck > 4 and not w.seen(v.x, v.y):
                w.vehicles.remove(v)
                self.pause = 0.5
        elif v.speed > 7:
            crew.stuck = 0

    # -- on foot -------------------------------------------------------------------
    def _afoot(self, dt) -> None:
        w, you = self.w, self.w.you
        self.calm -= dt
        ready = [h for h in self.husks if h.state == "chase" and not w.ride and math.dist((h.x, h.y), (you.x, you.y)) < RING + 1.5]
        if self.turn not in self.husks or self.turn.state not in ("chase", "tell", "swing"):
            self.turn = None
        if self.turn is None and self.calm <= 0 and ready and you.state != "cut":
            self.turn = min(ready, key=lambda h: math.dist((h.x, h.y), (you.x, you.y)))
        for h in list(self.husks):
            h.tick(dt)
            d = math.dist((h.x, h.y), (you.x, you.y))
            if h.state == "chase":
                self._chase(h, d, dt)
            elif h.state == "tell" and h.t > 0.5:
                h.swung = False
                h.become("swing", "punch")
                w.sound("whoosh", h.x, h.y, 0.4)
            elif h.state == "swing":
                if not h.swung and h.t >= PUNCH_AT:
                    h.swung = True
                    if d < 1.9 and not w.ride:
                        if you.untouchable:
                            if you.state == "roll":
                                w.stunts.score("dodge")
                        else:
                            w.hurt(7, h.x, h.y)
                            w.sound("punch", h.x, h.y)
                if h.t >= ANIMS["punch"].seconds + 0.25:
                    h.become("chase", "idle")
                    self.turn, self.calm = None, 0.7
            elif h.state == "down" and h.t > 1.9:
                h.become("flee", "run")
            elif h.state == "flee":
                a = math.atan2(h.y - you.y, h.x - you.x)
                hit = h.step(math.cos(h.heading) * 5.4, math.sin(h.heading) * 5.4, dt)
                h.turn(math.atan2(hit.ny, hit.nx) if hit else a, dt, 5.0)
                if h.t > 14 or not w.seen(h.x, h.y):
                    self.husks.remove(h)
            if h.state == "chase" and d > 38 and not w.seen(h.x, h.y):
                self.husks.remove(h)

    def _chase(self, h, d, dt) -> None:
        w, you = self.w, self.w.you
        a = math.atan2(you.y - h.y, you.x - h.x)
        h.turn(a, dt, 10.0)
        mine = h is self.turn
        if you.state == "cut":
            h.show("taunt")
            h.step(0, 0, dt)
            return
        if mine and d < 1.5:
            h.become("tell", "taunt")
            h.step(0, 0, dt)
            return
        near = 1.2 if mine or w.ride else RING
        speed = 4.7 if d > near + 0.4 else 0.0
        vx, vy = math.cos(a) * speed, math.sin(a) * speed
        if not mine and d < RING + 1.0 and not w.ride:           # circle, looking dangerous
            back = -2.0 if d < RING - 0.6 else 0.0
            vx, vy = -math.sin(a) * 0.9 * h.side + math.cos(a) * back, math.cos(a) * 0.9 * h.side + math.sin(a) * back
            h.show("taunt")
            if w.rng.random() < dt * 0.12:
                w.bark(h, "husk_chase", 1.0)
        else:
            h.show("run" if speed else "idle")
        for o in self.husks:                                      # nobody stands inside a colleague
            if o is not h and abs(o.x - h.x) < 1.0 and abs(o.y - h.y) < 1.0:
                vx, vy = vx + (h.x - o.x) * 2, vy + (h.y - o.y) * 2
        hit = h.step(vx, vy, dt)
        if hit and speed:                                         # slide round the corner towards him
            k = 1.0 if hit.ny * math.cos(a) - hit.nx * math.sin(a) > 0 else -1.0
            h.step(hit.ny * k * speed * 0.8, -hit.nx * k * speed * 0.8, dt)
