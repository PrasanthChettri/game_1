"""Coconut Kesavan. Armoured, except when he is dazed, recovering, or enjoying himself."""
from mass import script
from mass.brawl.body import Body
from mass.brawl.coconuts import Coconut, Shock
from mass.brawl.moves import COCONUT, SPOKEN
from mass.brawl.space import DEPTH, EDGE, LENGTH, clamp, sign, toward

HEALTH = 480
ARMOUR = 0.2                         # share of a blow that gets through
WALL = EDGE + 0.35                   # his belly arrives before he does


class Kesavan(Body):
    """States: enter, stand, throw, windup, charge, stomp, recover, laugh, dazed, rage, beaten.
    `plan` is the attacks he will do next, in order; an empty plan is filled when `rest` runs out."""
    kind, sheet = "kesavan", "kesavan_brawl"
    heft = 0.0

    def __init__(self, x, y):
        super().__init__(x, y, -1, HEALTH)
        self.raging = False
        self.plan, self.rest = [], 0.8
        self.throws = self.runs = 0
        self.spent = False           # this charge has already met Velu
        self.pleased = False         # he hurt Velu and has not laughed about it yet
        self.open_for = 0.0
        self.flinch = 0.0
        self.threat = False
        self.last = ""

    @property
    def open(self) -> bool:
        return self.state in ("dazed", "laugh", "recover")

    @property
    def can_be_hit(self) -> bool:
        return self.alive

    @property
    def gone(self) -> bool:
        return False

    @property
    def lane(self):
        """(x, y, face) of a charge that is coming or under way, for the mark on the floor."""
        if self.state == "charge" or self.state == "windup" and self.clock > self._aiming:
            return self.x, self.y, self.face
        return None

    def update(self, sim, dt):
        self.tick(dt)
        if self.pleased and self.state in ("stand", "recover"):
            self._laugh_now(sim)
        getattr(self, "_" + self.state)(sim, dt)
        self.threat = self._about_to_hurt(sim)

    def _about_to_hurt(self, sim) -> bool:
        you = sim.you
        if self.state == "charge" and not self.spent and abs(you.y - self.y) < 0.6:
            if 0 < (you.x - self.x) * self.face - 0.9 < 0.28 * self._charge_speed:
                return True
        if self.state == "stomp" and 0 < self.until_blow < 0.2 and abs(you.x - self.x) < 1.6:
            return True
        if any(c.mode != "sent" and 0 < c.lands_in < 0.28 and abs(c.aim[0] - you.x) < 0.7
               and abs(c.aim[1] - you.y) < 0.5 for c in sim.coconuts):
            return True
        return any(not s.spent and 0 < s.gap(you) < 0.25 * s.SPEED for s in sim.shocks)

    # -- between attacks -----------------------------------------------------------
    def _enter(self, sim, dt):
        pass                                             # the simulation walks him on

    def _stand(self, sim, dt):
        you = sim.you
        self.rest -= dt
        if self.rest > 0:
            far = 3.4
            side = sign(self.x - you.x)
            goal = clamp(you.x + side * far, EDGE + 0.6, LENGTH - EDGE - 0.6)
            if self.walk(goal, clamp(you.y, 0.3, 1.3), 1.9 if self.raging else 1.3, dt, look=you.x):
                self.play("idle")
            return
        self.face = sign(you.x - self.x)
        if not you.fair_game:
            return self.play("idle")
        if not self.plan:
            self._decide(sim)
        name = self.plan.pop(0)
        self.last = name
        getattr(self, "_start_" + name)(sim)

    def _decide(self, sim):
        r, far = sim.rng, abs(sim.you.x - self.x)
        if self.raging:
            combos = [["throw", "charge"], ["stomp", "stomp"], ["charge"], ["stomp", "throw"]]
        else:
            combos = [["throw"], ["charge"], ["stomp"]]
        fresh = [c for c in combos if c[0] != self.last]
        close = [c for c in fresh if c[0] != ("throw" if far < 1.8 else "stomp" if far > 4.2 else "")]
        self.plan = list(r.choice(close or fresh))
        if r.random() < 0.35:
            sim.say(self, script.BOSS_BARKS)

    def _over_with(self, sim, tired):
        """An attack is finished: go on to the next in the plan, or stop to breathe."""
        if self.plan:
            self.rest = 0.12
            self.enter("stand", "idle")
        else:
            self.open_for = tired * (0.75 if self.raging else 1.0)
            self.enter("recover", "dazed", 1.2)

    def _recover(self, sim, dt):
        self._wobble(dt)
        if self.clock > self.open_for:
            self._stand_up(sim, 0.7)

    def _dazed(self, sim, dt):
        self._wobble(dt)
        if self.clock > self.open_for:
            self._stand_up(sim, 0.6)

    def _stand_up(self, sim, rest):
        self.rest = rest * (0.6 if self.raging else 1.0)
        self.enter("stand", "idle")
        if abs(sim.you.x - self.x) < 1.5:
            sim.shove(self)

    def _wobble(self, dt):
        self.vz -= 9 * dt
        self.z = max(0.0, self.z + self.vz * dt)
        self.flinch -= dt
        calm = "laugh" if self.state == "laugh" else "dazed"
        if self.flinch <= 0 and self.anim != calm:
            self.play(calm)

    def daze(self, sim, seconds):
        self.plan, self.pleased = [], False
        self.open_for = seconds
        self.enter("dazed", "dazed")
        sim.tell("dazed", x=self.x, y=self.y)

    def _laugh_now(self, sim):
        self.pleased, self.plan = False, []
        self.open_for = 1.6
        self.enter("laugh", "laugh")
        sim.tell("laugh", x=self.x, y=self.y)

    def _laugh(self, sim, dt):
        self._wobble(dt)
        if self.clock > self.open_for:
            self._stand_up(sim, 0.4)

    # -- throw ------------------------------------------------------------------------
    def _start_throw(self, sim):
        self.throws = 3 if self.raging else 2
        self._bowl(sim)

    def _bowl(self, sim):
        self.throws -= 1
        self.face = sign(sim.you.x - self.x)
        self.enter("throw", "throw", 1.2 if self.raging else 0.85)
        sim.tell("tell", attack="throw", foe=self)

    def _throw(self, sim, dt):
        you = sim.you
        if self.landed:
            seconds = (0.42 if self.raging else 0.55) + abs(you.x - self.x) * 0.075
            sim.coconuts.append(Coconut.thrown(self.x + self.face * 0.6, self.y, 2.0, you.x, you.y, seconds))
            sim.tell("thrown", x=self.x, y=self.y)
        if self.finished:
            if self.throws > 0:
                self._bowl(sim)
            else:
                self._over_with(sim, 1.2)

    # -- charge -----------------------------------------------------------------------
    @property
    def _charge_speed(self):
        return 11.0 if self.raging else 9.0

    @property
    def _aiming(self):
        """How long he follows Velu's lane before he commits to it."""
        return 0.25 if self.runs == 1 and self.raging else 0.55 if not self.raging else 0.4

    def _start_charge(self, sim):
        self.runs = 2 if self.raging else 1
        self._scrape(sim)

    def _scrape(self, sim):
        self.face = sign(sim.you.x - self.x)
        self.enter("windup", "windup", 1.4 if self.raging else 1.0)
        sim.tell("tell", attack="charge", foe=self)

    def _windup(self, sim, dt):
        if self.clock < self._aiming:
            self.y = toward(self.y, sim.you.y, 2.2 * dt)
            self.face = sign(sim.you.x - self.x)
        elif self.clock > self._aiming + (0.35 if self.raging else 0.5):
            self.spent = False
            self.enter("charge", "charge")
            sim.tell("charge", foe=self)

    def _charge(self, sim, dt):
        you = sim.you
        self.x += self.face * self._charge_speed * dt
        if not self.spent and abs(you.x - self.x) < 0.95 and abs(you.y - self.y) < 0.45:
            self.spent = sim.hurt(16, self.face, knock=True) or you.dodging or you.safe > 0
        if WALL < self.x < LENGTH - WALL:
            return
        self.x = clamp(self.x, WALL, LENGTH - WALL)
        self.runs -= 1
        sim.tell("crash", x=self.x, y=self.y, face=self.face)
        if self.runs > 0:
            self._scrape(sim)
        else:
            self.vz = 2.2
            self.daze(sim, 2.6)

    # -- stomp ------------------------------------------------------------------------
    def _start_stomp(self, sim):
        self.enter("stomp", "stomp", 0.95 if self.raging else 0.7)
        sim.tell("tell", attack="stomp", foe=self)

    def _stomp(self, sim, dt):
        if self.landed:
            self.rate = 1.0
            sim.shocks.append(Shock(self.x + self.face * 0.3, self.y))
            self._shake_down(sim)
            sim.tell("stomp", x=self.x, y=self.y)
        if self.finished:
            self._over_with(sim, 1.3)

    def _shake_down(self, sim):
        """Coconuts come loose above: one over Velu, the others around him."""
        r, you = sim.rng, sim.you
        for i in range(5 if self.raging else 3):
            x = you.x if i == 0 else you.x + r.choice((-1, 1)) * r.uniform(0.9, 2.8)
            y = you.y if i == 0 else r.uniform(0.1, DEPTH - 0.1)
            sim.coconuts.append(Coconut.falling(clamp(x, 0.4, LENGTH - 0.4), y, 1.0 + 0.14 * i))

    # -- being hit ---------------------------------------------------------------------
    def take(self, sim, move, way) -> str:
        """Suffer a blow. Returns 'hit' or 'armour'."""
        if self.state in ("enter", "rage", "beaten"):
            return "armour"
        special = move in (COCONUT, SPOKEN)
        through = self.open or special
        self.health -= move.damage * (1.0 if through else ARMOUR)
        self.hot = 0.12
        if not self.raging and self.health <= self.full / 2:
            self.health = self.full / 2
            self._start_rage(sim)
        elif self.health <= 0:
            self.health, self.alive = 0.0, False
            self.enter("beaten", "hurt")
            sim.win(self, move, way)
        elif special:
            self.daze(sim, 2.6)
        elif through:
            self.flinch = 0.24
            self.play("hurt", fresh=True)
            self.x = clamp(self.x + way * 0.06, WALL, LENGTH - WALL)
            if move.push[1]:
                self.vz = 1.6
            if sim.rng.random() < 0.12:
                sim.say(self, script.BOSS_HURT)
        return "hit" if through else "armour"

    def _start_rage(self, sim):
        self.plan, self.pleased, self.z = [], False, 0.0
        self.enter("rage", "rage")
        sim.coconuts.clear()
        sim.shocks.clear()
        sim.tell("rage", foe=self)

    def _rage(self, sim, dt):
        if self.finished and not sim.asks:
            sim.asks = "rage"

    def shirt_off(self):
        """The talk about the shirt is over: the second half of him begins."""
        self.raging, self.sheet = True, "kesavan_rage_brawl"
        self.rest = 0.7
        self.enter("stand", "idle")

    def _beaten(self, sim, dt):
        pass
