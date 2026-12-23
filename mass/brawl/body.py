"""What everyone in the fight has: a place, an animation clock, a state, and a way of flying."""
from mass import assets
from mass.brawl.space import DEPTH, EDGE, GRAVITY, LENGTH, clamp, sign, toward

LOW = 0.5                            # a spinning body turns about its middle, so it touches down this far "below" ground


class Body:
    kind = "body"
    sheet = "husk_brawl"
    heft = 1.0                       # how much of a blow's push he feels

    def __init__(self, x, y, face, health):
        self.x, self.y, self.z = x, y, 0.0
        self.vx = self.vy = self.vz = 0.0
        self.face = face
        self.health = self.full = float(health)
        self.alive = True
        self.state, self.clock = "stand", 0.0
        self.anim, self.t, self.was, self.rate = "idle", 0.0, 0.0, 1.0
        self.hot = 0.0               # seconds left of the flash after being hit
        self.fade = 1.0
        self.spin = 0.0              # turns, for sheets that have no tumble of their own
        self.mouth = lambda: (self.x, self.y, max(0.0, self.z) + 2.15)      # one callable each: fx.say tells people apart by it

    @property
    def art(self):
        return assets.sheet(self.sheet)

    # -- animation -------------------------------------------------------------
    def play(self, anim, rate=1.0, fresh=False):
        """Show anim. Carries on if it is already showing, unless fresh."""
        if fresh or anim != self.anim:
            self.anim, self.t, self.was = anim, 0.0, 0.0
        self.rate = rate

    def enter(self, state, anim=None, rate=1.0):
        self.state, self.clock = state, 0.0
        if anim:
            self.play(anim, rate, fresh=True)

    def tick(self, dt):
        self.clock += dt
        self.was, self.t = self.t, self.t + dt * self.rate
        self.hot = max(0.0, self.hot - dt)

    @property
    def landed(self) -> bool:
        """True on the one step where the current animation's blow lands."""
        return self.was < self.art.contact(self.anim) <= self.t

    @property
    def until_blow(self) -> float:
        """Seconds until the current animation's blow lands. Negative afterwards."""
        return (self.art.contact(self.anim) - self.t) / max(self.rate, 1e-6)

    @property
    def finished(self) -> bool:
        return self.t >= self.art.length(self.anim)

    # -- movement ----------------------------------------------------------------
    def slide(self, dt, grip=9.0):
        """Carry on along the floor, slowing down."""
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx = toward(self.vx, 0.0, grip * dt)
        self.vy = toward(self.vy, 0.0, grip * dt)
        self.keep_in()

    def keep_in(self):
        self.x = clamp(self.x, EDGE, LENGTH - EDGE)
        self.y = clamp(self.y, 0.0, DEPTH)

    def walk(self, x, y, speed, dt, look=None) -> bool:
        """Step towards (x, y); True once there. look is what to face, by x."""
        dx, dy = x - self.x, y - self.y
        self.x = toward(self.x, x, speed * dt)
        self.y = toward(self.y, y, speed * 0.7 * dt)
        self.keep_in()
        if look is not None:
            self.face = sign(look - self.x)
        there = abs(dx) < 0.06 and abs(dy) < 0.06
        if not there:
            self.play("walk", speed / 1.9)
        return there

    def fall(self, dt, gravity=1.0):
        """One step of flight. Returns 'wall', 'floor' or None."""
        self.vz -= GRAVITY * gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.z += self.vz * dt
        self.y = clamp(self.y, 0.0, DEPTH)
        if not EDGE <= self.x <= LENGTH - EDGE:
            self.x = clamp(self.x, EDGE, LENGTH - EDGE)
            return "wall"
        if self.z <= -LOW and self.vz < 0:
            self.z = -LOW
            return "floor"
        return None
