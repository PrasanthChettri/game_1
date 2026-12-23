"""Things Kesavan puts in the air and on the floor: coconuts, and the wave from a stomp."""
import math

from mass.brawl.moves import COCONUT
from mass.brawl.space import GRAVITY, clamp, sign

DROP = 0.65                          # seconds a falling coconut is visible in the air


class Coconut:
    """mode: 'thrown' at Velu, 'falling' on a marked spot, or 'sent' back to Kesavan."""

    def __init__(self, mode, x, y, z, damage=10):
        self.mode, self.x, self.y, self.z = mode, x, y, z
        self.vx = self.vy = self.vz = 0.0
        self.t, self.warn, self.damage = 0.0, 0.0, damage
        self.aim = (x, y)            # where it will come down
        self.lands_in = 0.0
        self.done = False

    @classmethod
    def thrown(cls, x, y, z, tx, ty, seconds):
        c = cls("thrown", x, y, z)
        c.vx, c.vy = (tx - x) / seconds, (ty - y) / seconds
        c.vz = (1.15 - z + GRAVITY * seconds * seconds / 2) / seconds
        c.aim, c.lands_in = (tx, ty), seconds
        return c

    @classmethod
    def falling(cls, x, y, warn):
        c = cls("falling", x, y, 9.0, 8)
        c.warn = c.lands_in = warn
        return c

    @property
    def slappable(self) -> bool:
        return self.mode == "thrown" or self.mode == "falling" and self.z < 2.6

    def update(self, sim, dt):
        self.t += dt
        self.lands_in -= dt
        you = sim.you
        if self.mode == "sent":
            self._home(sim, dt)
        elif self.mode == "falling":
            s = clamp((self.t - self.warn + DROP) / DROP, 0.0, 1.0)
            self.z = 9.0 * (1 - s * s)
            if self.z < 2.0:
                self._touch(sim, you, 0.5)
            if s >= 1 and not self.done:
                self._smash(sim)
        else:
            self.vz -= GRAVITY * dt
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.z += self.vz * dt
            if self.z < 2.0:
                self._touch(sim, you, 0.42)
            if self.z <= 0 and not self.done:
                self._smash(sim)

    def _touch(self, sim, you, near):
        if abs(you.x - self.x) < near and abs(you.y - self.y) < 0.42:
            if sim.hurt(self.damage, sign(self.vx) if self.vx else -you.face, knock=False):
                self._smash(sim)

    def _home(self, sim, dt):
        boss = sim.boss
        if not boss or not boss.alive:
            return self._smash(sim)
        dx, dy, dz = boss.x - self.x, boss.y - self.y, 1.4 - self.z
        far, step = math.sqrt(dx * dx + dy * dy + dz * dz), 18 * dt
        if far <= step + 0.4:
            sim.blow(boss, COCONUT, sign(self.vx))
            return self._smash(sim)
        self.x, self.y, self.z = self.x + dx / far * step, self.y + dy / far * step, self.z + dz / far * step

    def send_back(self, face):
        self.mode, self.vx, self.t = "sent", face, 0.0

    def _smash(self, sim):
        self.done = True
        sim.tell("smash", x=self.x, y=self.y, z=max(0.0, self.z))


class Shock:
    """A ring running out along the floor from Kesavan's foot."""
    SPEED, FAR = 6.2, 3.6

    def __init__(self, x, y, damage=11):
        self.x, self.y, self.r, self.damage, self.spent = x, y, 0.3, damage, False

    @property
    def done(self) -> bool:
        return self.r >= self.FAR

    def gap(self, you) -> float:
        """Metres until the ring reaches Velu; negative once it has passed."""
        return math.hypot(you.x - self.x, (you.y - self.y) * 1.2) - self.r

    def update(self, sim, dt):
        self.r += self.SPEED * dt
        if not self.spent and abs(self.gap(sim.you)) < 0.22:
            self.spent = sim.hurt(self.damage, sign(sim.you.x - self.x), knock=True) or sim.you.dodging
