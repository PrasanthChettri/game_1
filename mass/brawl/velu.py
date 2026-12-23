"""Velu in a brawl: walking, the slap chain, heavy, launch, dodge and style."""
import math

from mass.brawl.body import Body
from mass.brawl.moves import LIGHT, MOVES
from mass.brawl.space import clamp, sign

SPEED, SPEED_Y = 3.7, 2.4            # metres a second
BUFFER = 0.14                        # how long a press waits for its chance, in game time (so never lost to hit-stop)
UNTOUCHABLE = 0.34                   # of the start of a dodge
LAST_INSTANT = 0.20                  # a dodge this fresh when the blow comes is a perfect one
CHAIN = 0.45                         # seconds after a slap in which the next one continues the chain
ORDER = ("special", "dodge", "launch", "heavy", "light", "style")


class Velu(Body):
    """States: free, attack, dodge, style, speak, hurt, fall, getup, beaten, win."""
    kind, sheet = "velu", "velu_brawl"

    def __init__(self, x, y):
        super().__init__(x, y, 1, 100)
        self.state = "free"
        self.want, self.want_age = None, 0.0
        self.move, self.connected = None, False
        self.chain, self.chain_left = "light1", 0.0
        self.safe = 0.0              # seconds in which nothing can hurt him
        self.dodge_from = (x, y)
        self.paid = False

    @property
    def dodging(self) -> bool:
        return self.state == "dodge" and self.clock < UNTOUCHABLE

    @property
    def fair_game(self) -> bool:
        """Polite people do not start an attack on a man who is lying down."""
        return self.state not in ("fall", "getup", "beaten", "speak", "win")

    def hear(self, actions):
        for name in ORDER:
            if actions.hit(name):
                self.want, self.want_age = name, 0.0
                return

    def update(self, sim, actions, dt):
        self.tick(dt)
        self.want_age += dt
        if self.want_age > BUFFER:
            self.want = None
        self.safe = max(0.0, self.safe - dt)
        self.chain_left = max(0.0, self.chain_left - dt)
        getattr(self, "_" + self.state)(sim, actions, dt)
        self.keep_in()

    # -- choosing what to do -----------------------------------------------------
    def _act(self, sim, actions) -> bool:
        """Do what was asked for, if anything was."""
        name, self.want = self.want, None
        if name is None or name == "special" and sim.hero.mass < 100:
            return False
        if name == "special":
            sim.speak()
        elif name == "dodge":
            self._start_dodge(sim, actions)
        elif name == "style":
            self.enter("style", "style")
            self.paid = False
            sim.admire()
        else:
            self._start_attack(sim, name, actions)
        return True

    def _start_attack(self, sim, name, actions):
        if name == "light":
            self.move = LIGHT[self.chain if self.chain_left > 0 else "light1"]
        else:
            self.move = MOVES[name]
        kx, _ = actions.axis()
        self.face = kx or self.face
        self.enter("attack", self.move.anim)
        self.connected = False
        until = self.art.contact(self.anim)
        target = sim.target(self, kx)
        self.vx, self.vy = self.face * 1.0, 0.0
        if target:                   # step in, so that the blow lands at arm's length
            tx, ty = target.x + target.vx * until * 0.7, target.y
            self.face = sign(tx - self.x)
            self.vx = self.face * clamp((abs(tx - self.x) - self.move.arm) / until, -1.5, 8.0)
            self.vy = clamp((ty - self.y) / until, -4.0, 4.0)
        sim.tell("swing", move=self.move, x=self.x, y=self.y, face=self.face)

    def _start_dodge(self, sim, actions):
        kx, ky = actions.axis()
        if not kx and not ky:
            kx = -self.face
        n = math.hypot(kx, ky)
        self.vx, self.vy = kx / n * 7.4, ky / n * 4.4
        self.dodge_from = (self.x, self.y)
        self.enter("dodge", "dodge")
        sim.praised = False
        sim.tell("dodge", x=self.x, y=self.y)

    # -- one step of each state ----------------------------------------------------
    def _free(self, sim, actions, dt):
        if self._act(sim, actions):
            return
        kx, ky = actions.axis()
        if kx or ky:
            n = math.hypot(kx, ky)
            self.x += kx / n * SPEED * dt
            self.y += ky / n * SPEED_Y * dt
            self.face = kx or self.face
            self.play("walk", 1.15)
        else:
            self.play("idle")

    def _attack(self, sim, actions, dt):
        after = self.t - self.art.contact(self.anim)
        if after < 0:
            self.x += self.vx * dt
            self.y += self.vy * dt
        if -0.05 <= after <= 0.12:
            self.connected |= sim.swat()
        if self.landed:
            self.connected |= sim.strike(self.move)
            if self.move.light:
                self.chain, self.chain_left = self.move.then, CHAIN
        if self.want == "dodge":
            self._act(sim, actions)
        elif after > (0.03 if self.connected else 0.10) and self._act(sim, actions):
            return
        elif self.finished or after > 0.2 and any(actions.axis()):
            self.enter("free", "idle")

    def _dodge(self, sim, actions, dt):
        left = max(0.0, 1 - self.clock / self.art.length("dodge"))
        self.x += self.vx * math.sqrt(left) * dt
        self.y += self.vy * math.sqrt(left) * dt
        if self.clock > 0.3 and self.want != "dodge" and self._act(sim, actions):
            return
        if self.finished:
            self.enter("free", "idle")

    def _style(self, sim, actions, dt):
        if not self.paid and self.clock > 0.72 * self.art.length("style"):
            self.paid = True
            sim.pay_style()
        if self.want == "dodge" or self.paid and self.want:
            self._act(sim, actions)
        elif self.finished:
            self.enter("free", "idle")

    def _speak(self, sim, actions, dt):
        if self.clock > 0.45:        # the shockwave has gone out; hold the pose a moment
            self.enter("free", "idle")

    def _hurt(self, sim, actions, dt):
        self.slide(dt)
        if self.want == "dodge" and self.clock > 0.15 and self._act(sim, actions):
            return
        if self.finished:
            self.enter("free", "idle")

    def _fall(self, sim, actions, dt):
        self.slide(dt, 5.0)
        if self.clock > self.art.length("fall") + 0.2:
            self.enter("getup", "getup")

    def _getup(self, sim, actions, dt):
        if self.finished:
            self.safe = 0.9
            self.enter("free", "idle")

    def _beaten(self, sim, actions, dt):
        self.slide(dt, 5.0)

    def _win(self, sim, actions, dt):
        pass

    # -- being hit -----------------------------------------------------------------
    def struck(self, way, knock):
        """Thrown off balance; knock puts him on the floor."""
        self.face, self.hot = -way, 0.12
        self.want = None
        if knock:
            self.vx, self.vy, self.safe = way * 5.0, 0.0, 9.0
            self.enter("fall", "fall")
        else:
            self.vx, self.vy, self.safe = way * 2.2, 0.0, 0.75
            self.enter("hurt", "hurt")
