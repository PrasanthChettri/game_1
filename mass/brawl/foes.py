"""The Husk Boys. They attack one by one, because that is how it is done."""
from mass import script
from mass.brawl import lines
from mass.brawl.body import Body
from mass.brawl.moves import SKY_HIGH
from mass.brawl.space import DEPTH, EDGE, LENGTH, sign

WARNING = 0.3                        # `threat` is up this long before a blow lands
COMMITS = 0.46                       # the "!" is up this long before: react to it, and the dodge is a perfect one
WINDUP = (0.55, 0.72)                # playback speed of the wind-up, by wave
GAP = ((0.45, 0.9), (0.3, 0.6))        # seconds of peace between turns, by wave
STANDING = ("stand", "approach", "attack", "hurt", "watch", "getup", "enter")


class HuskBoy(Body):
    """States: enter, stand, approach, attack, hurt, watch, air, down, getup."""

    def __init__(self, kind, x, y, face, pace=0):
        self.tank = kind == "tank"
        super().__init__(x, y, face, 150 if self.tank else 62)
        self.kind, self.sheet = kind, kind + "_brawl"
        self.heft = 0.72 if self.tank else 1.0
        self.pace = pace
        self.goal, self.linger = (x, y), 1.0
        self.waited = 0.0            # since his last turn
        self.warned = False
        self.taunts = False
        self.bowling, self.bowled = False, set()
        self.bounces = self.juggles = 0
        self.stun = 0.0

    @property
    def threat(self) -> bool:
        return self.state == "attack" and 0 < self.until_blow < WARNING

    @property
    def committed(self) -> bool:
        return self.state == "attack" and 0 < self.until_blow < COMMITS

    @property
    def can_be_hit(self) -> bool:
        return self.state == "air" or self.alive and self.state in STANDING

    @property
    def gone(self) -> bool:
        return self.fade <= 0

    def update(self, sim, dt):
        self.tick(dt)
        getattr(self, "_" + self.state)(sim, dt)

    # -- waiting politely --------------------------------------------------------
    def _enter(self, sim, dt):
        if self.walk(*self.goal, 2.6, dt, look=sim.you.x):
            self.play("taunt" if self.taunts else "idle")

    def _stand(self, sim, dt):
        self.waited += dt
        if self.vx:
            self.slide(dt)
        if self.clock > self.linger:
            self._wander(sim)
        if self.walk(*self.goal, 1.5 + 0.3 * self.pace, dt, look=sim.you.x):
            self.play("taunt" if self.taunts else "idle")

    def _wander(self, sim):
        """Pick a new spot in the ring around Velu, and decide whether to be rude there."""
        r, you = sim.rng, sim.you
        side = sign(self.x - you.x)
        others = [f for f in sim.foes if f is not self and f.alive]
        if sum(sign(f.x - you.x) == side for f in others) >= 2 or r.random() < 0.2:
            side = -side
        x = you.x + side * r.uniform(2.1, 3.1)
        if not EDGE < x < LENGTH - EDGE:
            x = you.x - side * r.uniform(2.1, 3.1)
        lanes = [y for y in (0.15, 0.5, 0.85, 1.2, 1.5) if abs(y - you.y) > 0.25
                 and all(abs(y - f.goal[1]) > 0.2 or abs(x - f.goal[0]) > 0.9 for f in others)]
        self.goal = (x, r.choice(lanes or [DEPTH / 2]))
        self.clock, self.linger = 0.0, r.uniform(1.8, 3.2)
        self.taunts = r.random() < 0.8
        if abs(you.x - self.x) < 1.3 and r.random() < 0.5:
            sim.say(self, lines.QUEUE)

    # -- his turn -----------------------------------------------------------------
    def _approach(self, sim, dt):
        you = sim.you
        self.walk(you.x + sign(self.x - you.x) * 1.0, you.y, 2.7 + 0.4 * self.pace, dt, look=you.x)
        if abs(you.x - self.x) < 1.2 and abs(you.y - self.y) < 0.2 and you.fair_game:
            self.attack(sim)
        elif self.clock > 5:
            self.enter("stand", "idle")

    def attack(self, sim):
        self.enter("attack", "attack", WINDUP[self.pace] * (0.85 if self.tank else 1.0))
        self.face = sign(sim.you.x - self.x)
        self.warned = False
        sim.tell("windup", foe=self)

    def _attack(self, sim, dt):
        you = sim.you
        if self.until_blow > COMMITS:                        # he shuffles after Velu until he commits
            if abs(you.x - self.x) > 1.0:
                self.x += self.face * 1.2 * dt
            self.y += max(-0.7 * dt, min(0.7 * dt, you.y - self.y))
            self.keep_in()
        elif not self.warned:
            self.warned = True
            sim.tell("warn", foe=self)
        if self.landed:
            self.rate = 1.0
            sim.threaten(self.x, self.y, self.face, 1.55, 15 if self.tank else 8, knock=self.tank)
        if self.finished:
            self.goal, self.linger = (self.x, self.y), 0.35
            self.taunts = False
            self.enter("stand", "idle")

    def _watch(self, sim, dt):
        self.play("idle")
        if self.clock > 1.7:
            self.enter("stand", "idle")

    # -- being hit ----------------------------------------------------------------
    def take(self, sim, move, way) -> str:
        """Suffer a blow. Returns 'hit', 'air' (juggled) or 'shrug'."""
        air = self.state == "air"
        shrug = self.tank and move.light and not air
        self.health -= move.damage * (0.5 if shrug or air else 1.0)
        dies = self.alive and self.health <= 0
        if dies:
            self.alive = False
        self.hot = 0.12
        if shrug and not dies:
            return "shrug"
        if self.committed and move.light and not move.push[1] and not dies:
            return "hit"                                     # too late to stop him: dodge
        self.face = -way
        along, up = move.push
        if air and move.light:
            you = sim.you
            self.juggles += 1
            self.vx = (you.x + way * move.arm - self.x) * 2.5
            self.vy = (you.y - self.y) * 2.5
            self.vz = 3.7 if move.anim == "light3" else max(0.5, 2.3 - 1.7 * self.z)       # settles at head height
            self.bounces = 0
            self.bowling = False
            return "air"
        if air and move.anim == "launch":
            along, up = 0.4, SKY_HIGH
        elif not self.alive and up == 0:
            along, up = 7.0, 4.4
        if up or air:
            self.fly(sim, way * along, up, move.bowls)
        else:
            self.vx, self.stun = way * along, 0.42
            self.enter("hurt", "hurt")
        return "hit"

    def fly(self, sim, vx, vz, bowls=False):
        if self.state != "air":
            sim.hero.stats["launched"] += 1
            self.juggles = 0
            self.enter("air", "tumble")
        self.vx, self.vy, self.vz = vx * self.heft, 0.0, vz * (0.5 + 0.5 * self.heft)
        self.bowling, self.bowled, self.bounces = bowls, set(), 0

    def _hurt(self, sim, dt):
        self.slide(dt)
        if self.clock > self.stun:
            self.goal, self.linger = (self.x, self.y), 0.5
            self.enter("stand", "idle")

    def _air(self, sim, dt):
        met = self.fall(dt, 1 + 0.02 * self.juggles)
        stats = sim.hero.stats
        stats["highest"] = max(stats["highest"], self.z)
        if met == "wall":
            self.vx, self.vz = self.vx * -0.55, max(self.vz, 3.0)
            sim.tell("wall", x=self.x, y=self.y, z=self.z, power=abs(self.vx))
        elif met == "floor":
            hard = -self.vz
            sim.tell("thump", x=self.x, y=self.y, power=hard)
            if hard > 4.6 and self.bounces < 2:
                self.bounces += 1
                self.vz, self.vx = hard * 0.4, self.vx * 0.7
            else:
                self.z, self.bowling = 0.0, False
                self.vx *= 0.4
                self.enter("down", "down")
                if sim.rng.random() < (0.3 if self.alive else 0.8):
                    sim.say(self, lines.LANDED)

    def _down(self, sim, dt):
        self.slide(dt, 7.0)
        if self.alive and self.clock > 0.75:
            self.enter("getup", "getup")
        elif not self.alive and self.clock > 2.6:
            self.fade -= dt / 0.5

    def _getup(self, sim, dt):
        if self.finished:
            self.goal, self.linger = (self.x, self.y), 0.4
            self.enter("stand", "idle")


class Queue:
    """Whose turn it is. Counts who is busy each time, so a turn can never be lost."""

    def __init__(self):
        self.limit, self.pace, self.wait = 1, 0, 1.0

    def begin(self, wave):
        self.pace = min(1, wave)
        self.limit, self.wait = 1 + self.pace, 0.0

    def update(self, sim, dt):
        self.wait -= dt
        boys = [f for f in sim.foes if isinstance(f, HuskBoy) and f.alive]
        busy = sum(f.state in ("approach", "attack") for f in boys)
        if busy >= self.limit:
            self.wait = max(self.wait, sim.rng.uniform(*GAP[self.pace]))
        ready = [f for f in boys if f.state == "stand"]
        if busy >= self.limit or self.wait > 0 or not ready or not sim.you.fair_game:
            return
        you = sim.you                                        # the second man, of course, comes from behind
        him = max(ready, key=lambda f: f.waited + (2.0 if busy and (f.x - you.x) * you.face < 0 else 0))
        him.waited = 0.0
        him.enter("approach")
        self.wait = sim.rng.uniform(*GAP[self.pace])
        if sim.rng.random() < 0.55:
            sim.say(him, lines.TURN if len(boys) > 1 else script.BARK["husk_chase"])
