"""The city: walking, borrowed vehicles, and the mission's goals."""
from __future__ import annotations

import math

from mass import audio, iso
from mass.city import hud, layout, velu
from mass.city.world import World
from mass.fx import letterbox
from mass.scene import Hero, Scene

BUFFER = 0.13                   # seconds a key press waits if Velu is busy
GRACE = 0.09                    # seconds after letting go of one of two keys before the heading changes
JEEPS_REST = 2.4                # seconds to enjoy the last wreck before the mission moves on


class City(Scene):
    """hero may be replaced from outside. on_goal(name) is called once per goal reached, and
    returns the scene to show next, or None to carry on."""

    def __init__(self, hero: Hero, goals, on_goal, seed: int = 0):
        self.world = World(hero, seed)
        self.goals, self.on_goal = list(goals), on_goal
        self.coach = hud.Coach()
        self.view = None                         # made at the first draw(), so logic needs no window
        self._begun = self                       # the goal the street was last set up for; none yet
        self._war = False                        # the Husk Boys have come out
        self._rest = 0.0
        self._roam = 0.0
        self._pressed = {}                       # action -> seconds left in the buffer
        self._way, self._old, self._grace = None, None, 0.0

    # -- what the story and the bot use ---------------------------------------
    @property
    def hero(self) -> Hero:
        return self.world.hero

    @hero.setter
    def hero(self, hero: Hero) -> None:
        self.world.hero = hero

    @property
    def you(self):
        return self.world.you

    @property
    def riding(self) -> bool:
        return self.world.ride is not None

    @property
    def goal(self):
        return self.goals[0] if self.goals else None

    def target(self):
        """World position the current goal wants you at, or None."""
        g = self.goal
        if g is None:
            return None
        if g.kind == "reach":
            return layout.PLACES[g.place]
        you = self.you
        jeeps = self.world.gang.jeeps()
        if jeeps:
            v = min(jeeps, key=lambda v: math.dist((v.x, v.y), (you.x, you.y)))
            return v.x, v.y
        return min(((x, y) for x in layout.ALONG_Y for y in layout.ALONG_X), key=lambda p: abs(math.dist(p, (you.x, you.y)) - 30))

    def nearest_ride(self):
        """Where to stand to borrow the handiest vehicle: a point on its middle line. None if there are none."""
        you, w = self.you, self.world
        best = min((v for v in w.vehicles if v.mode == "wheels" and v.fuse is None and not w.gang.crewed(v)),
                   key=lambda v: v.gap(you.x, you.y) + 5 * v.speed, default=None)
        return best.nearest(you.x, you.y) if best else None

    # -- every tick --------------------------------------------------------------
    def enter(self) -> None:
        self._way = self._old = None
        self._pressed.clear()

    def update(self, actions, dt):
        w = self.world
        self._prepare()
        if w.update(self._intent(actions, dt), dt):
            self._forget(dt)
        self.coach.update(w, actions, dt)
        self._sounds()
        return self._mission(dt)

    def _intent(self, actions, dt) -> velu.Intent:
        """Keys to wishes. Holds a two-key direction for a moment while fingers leave the keys."""
        axis = actions.axis()
        way = iso.push(*axis) if axis != (0, 0) else None
        leaving = self._old and 0 in axis and 0 not in self._old and (axis[0] == self._old[0] or axis[1] == self._old[1])
        if leaving and self._grace < GRACE:
            self._grace += dt
            way = self._way
        else:
            self._old, self._grace = axis if way else None, 0.0
        self._way = way
        for a in actions.pressed:
            self._pressed[a] = BUFFER
        return velu.Intent(way, frozenset(self._pressed), "dodge" in actions.held)

    def _forget(self, dt) -> None:
        """Presses are used at once if Velu could act on them, or wait a moment if he could not."""
        you = self.you
        free = self.riding or you.state in ("free", "land") or you.state == "punch" and you.landed
        for a in list(self._pressed):
            self._pressed[a] -= dt
            if free or self._pressed[a] <= 0:
                del self._pressed[a]

    def _prepare(self) -> None:
        """Set the street up for a goal when it begins."""
        g, gang = self.goal, self.world.gang
        if self._begun is g:
            return
        self._begun = g
        gang.down = 0
        if g and g.kind == "wreck":
            self._war = True
            gang.hunt(2, 1.0)
        elif g and self._war:
            gang.hunt(1, 5.0, 12.0)
        else:
            gang.hunt(0)

    def _mission(self, dt):
        g, w = self.goal, self.world
        if g is None:
            self._roam += dt
            if self._roam > 25 and w.gang.most == 0:
                w.gang.hunt(1, 5.0, 25.0)             # somebody still wants the chutney back
            return None
        if g.kind == "wreck":
            if w.gang.down < g.count:
                return None
            self._rest += dt
            w.gang.most = 0
            if self._rest < JEEPS_REST or w.you.state in ("fly", "cut") or self.riding and not w.ride.grounded:
                return None
        else:
            near = 5.5 if self.riding else 2.6
            if math.dist(layout.PLACES[g.place], (self.you.x, self.you.y)) > near or w.you.state in ("fly", "cut", "roll"):
                return None
        self._rest = 0.0
        self.goals.pop(0)
        w.halt()
        return self.on_goal(g.name)

    def _sounds(self) -> None:
        w, v = self.world, self.world.ride
        audio.music("chase" if w.gang.jeeps() or w.gang.husks else "street")
        for name, kinds in (("engine_auto", ("auto", "sedan", "jeep")), ("engine_lorry", ("lorry", "bus"))):
            audio.loop(name, 0.16 + 0.34 * min(1.0, v.speed / v.spec.top) if v and v.kind in kinds else 0.0)

    # -- drawing --------------------------------------------------------------------
    def draw(self, screen):
        if self.view is None:
            from mass.city.view import View
            self.view = View(self.world)
        w = self.world
        self.view.draw(screen)
        if w.scene > 0:
            letterbox(screen, min(1.0, w.scene / 0.3, (2.2 - w.scene) / 0.25))
            return
        g = self.goal
        hud.draw(screen, w, g, self.target(), min(w.gang.down, g.count) if g else 0, self.coach, self.view.place, self._roam)
