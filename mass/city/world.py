"""The living street: owns everything that moves and steps it in order. No drawing here.

    w = World(hero)
    w.update(intent, 1 / 60)      # an Intent from velu.py; real seconds
"""
from __future__ import annotations

import math
import random

from mass import audio, iso, script, ui
from mass.city import crash, extras, layout, space, vehicles, velu
from mass.city.camera import Camera
from mass.city.husks import Gang
from mass.city.people import fly
from mass.city.props import Props
from mass.city.stunts import Stunts
from mass.city.traffic import Driver, Traffic
from mass.city.vehicles import Vehicle
from mass.fx import Fx
from mass.scene import SIZE
from mass.slowmo import GameTime

KAMALA = (73.0, 88.3)
WRECK_LASTS = 14.0
CUT_LASTS = 1.9
REST = 4.0                      # seconds without a knock before health comes back
FLOOR_FRICTION = 9.0


class World:
    def __init__(self, hero, seed: int = 0):
        self.hero = hero
        self.rng = random.Random(seed * 1009 + 7)
        self.fx, self.time = Fx(seed + 1), GameTime()
        self.you = velu.You(*layout.START)
        self.ride = None                         # the vehicle Velu is in
        self.camera = Camera(self.you.x, self.you.y)
        self.stunts = Stunts(self)
        self.props = Props(self.rng)
        self.vehicles = [self._park(p) for p in layout.PARKED]
        self.gang = Gang(self)
        self.extras = extras.scatter(self.rng)
        self.traffic = Traffic(self)
        self.booms = []                          # [x, y, seconds ago] of explosions still being judged
        self.unhurt = 99.0                       # seconds since anyone landed a blow on Velu
        self.asked_for_mass = False              # he tried to slap a vehicle without enough mass
        self.scene = 0.0                         # seconds left of a no-look moment, for the cinema bars
        self.off = {}                            # parked spot -> seconds it has been empty
        self._smoke = 0.0
        self.last_scrap = -9.0                   # when a wreck last got its word on screen

    # -- small services ---------------------------------------------------------
    @staticmethod
    def _park(spot) -> Vehicle:
        kind, x, y, heading = spot
        v = Vehicle(kind, x, y, math.radians(heading))
        v.spot = spot
        return v

    def bodies(self) -> list:
        """Everyone on foot or in the air, Velu included unless he is riding."""
        return ([] if self.ride else [self.you]) + self.extras + self.gang.husks

    def seen(self, x: float, y: float) -> bool:
        return self.camera.seen(x, y)

    def sound(self, name: str, x: float, y: float, volume: float = 1.0) -> None:
        """A sound out in the street: quieter and to one side with distance."""
        px, py = iso.project(x, y)
        dx, dy = px - self.camera.cx, py - self.camera.cy
        near = 1.0 - math.hypot(dx, dy) / 1500
        if near > 0:
            audio.play(name, volume * near * near, max(-0.8, min(0.8, dx / SIZE[0])))

    def bark(self, who, kind: str, chance: float = 0.6) -> None:
        if self.seen(who.x, who.y) and self.rng.random() < chance:
            self.fx.say(extras.bark(self.rng, kind), who.head)

    def honk(self, v) -> None:
        self.sound("horn_lorry" if v.kind in ("lorry", "bus") else "horn_auto", v.x, v.y, 0.7)

    def skid(self, v) -> None:
        if self.rng.random() < 0.3:
            x, y = v.x - math.cos(v.heading) * v.reach * 0.7, v.y - math.sin(v.heading) * v.reach * 0.7
            self.fx.puff(x, y, 0.1, 1, scale=0.8)
        if self.rng.random() < 0.05:
            self.sound("skid", v.x, v.y, 0.4)

    def cow_head(self, x: float, y: float) -> tuple:
        """Where a bark from the cow nearest to (x, y) belongs."""
        cx, cy = min(layout.COWS, key=lambda c: math.dist(c, (x, y)))
        return cx, cy, 2.0

    def hurt(self, amount: float, x: float, y: float) -> None:
        """Something at (x, y) hurts Velu. At nothing left, the director calls CUT."""
        if self.you.state == "cut" or self.you.untouchable and not self.ride:
            return
        self.hero.health = max(0.0, self.hero.health - amount)
        self.unhurt = 0.0
        self.fx.shake(7)
        self.fx.flash((200, 60, 40), 0.18, 70)
        self.fx.sprite("hit", self.you.x, self.you.y, self.you.z + 1.3, 0.7)
        if self.hero.health <= 0:
            self._cut()

    def _cut(self) -> None:
        if self.ride:
            self.ride.driver, self.ride.fuse, self.ride = None, 0.8, None
        self.you.become("cut", "tumble")
        self.fx.slam("CUT!", screen=(640, 300), size=170, low=ui.RED, life=CUT_LASTS, tilt=-6)
        self.sound("dhan", self.you.x, self.you.y)
        self.time.slow(0.25, CUT_LASTS)

    def _retake(self) -> None:
        """Back at the coffee stall with a full glass."""
        you = self.you
        you.x, you.y = space.free_spot(*layout.PLACES["stall"])
        you.z = you.vx = you.vy = 0.0
        you.heading = math.pi / 2
        you.become("free", "idle")
        self.hero.health, self.hero.mass = 100.0, self.hero.mass / 2
        self.gang.clear()
        self.camera.cut(you.x, you.y)
        self.fx.say(script.BARK["kamala"][1], (*KAMALA, 2.2), 4.0)

    def halt(self) -> None:
        """Bring Velu to a stop, before a conversation takes over the screen."""
        self.you.vx = self.you.vy = 0.0
        if self.ride and self.ride.grounded:
            self.ride.vx = self.ride.vy = 0.0

    # -- one step -----------------------------------------------------------------
    def update(self, want: velu.Intent, real: float) -> bool:
        """Returns False if time stood still (hit-stop), so the wish was not acted on."""
        dt = self.time.step(real)
        if dt > 0:
            self._step(want, dt)
        self.stunts.update(real)
        self.fx.update(dt, real)
        self.scene = max(0.0, self.scene - real)
        you, v = self.you, self.ride
        self.camera.follow(you.x, you.y, you.z, v.vx if v else you.vx, v.vy if v else you.vy, real)
        return dt > 0

    def _step(self, want, dt) -> None:
        you = self.you
        self.unhurt += dt
        if self.unhurt > REST:
            self.hero.health = min(100.0, self.hero.health + 7 * dt)
        if you.state == "cut":
            you.t += dt
            you.clock += dt
            if you.t > CUT_LASTS * 0.4:
                self._retake()
        elif self.ride:
            velu.aboard(self, want, dt)
        else:
            velu.afoot(self, want, dt)
        self.traffic.update(dt)
        self.gang.update(dt)
        for v in list(self.vehicles):
            self._roll(v, dt)
        self._collide()
        for v in list(self.vehicles):
            if v.speed > 0.6 and v.mode != "wreck":
                crash.sweep(self, v)
        if self.ride:
            you.x, you.y, you.z, you.heading = self.ride.x, self.ride.y, self.ride.z, self.ride.heading
            you.clock += dt
        self._people(dt)
        self.props.update(dt, self.seen)
        self._judge_booms(dt)
        self._tidy(dt)

    def _roll(self, v, dt) -> None:
        """Physics for one vehicle that is not on traffic's rails."""
        if isinstance(v.driver, Driver):
            return
        if v.mode == "wreck":
            v.t += dt
            if v.speed > 0.05 and v.z < 0.1:
                self._slide(v, dt)
            return
        if v.driver is None and v.mode == "wheels":
            if v.fuse is not None:
                v.fuse -= dt
                if v.fuse <= 0 and v.grounded:
                    crash.explode(self, v)
                    return
            elif v.grounded and v.speed < 0.05:
                return                                        # parked
            elif v.grounded:
                self._slide(v, dt)
                return
        event = vehicles.move(v, dt, bounded=not self.gang.crewed(v))
        if event:
            self._landed(v, event)
        if v.mode == "wreck":
            return
        speed = v.speed
        hit = vehicles.walls(v)
        if hit:
            self._bumped(v, speed, *hit)

    def _slide(self, v, dt) -> None:
        """Nobody at the wheel: skid to a stop."""
        speed = v.speed
        k = max(0.0, speed - FLOOR_FRICTION * dt) / speed
        v.vx, v.vy = v.vx * k, v.vy * k
        v.x, v.y = v.x + v.vx * dt, v.y + v.vy * dt
        vehicles.walls(v)

    def _landed(self, v, event) -> None:
        mine = v is self.ride
        if event == "takeoff":
            if mine and v.climb > 1.5:
                self.time.slow(0.42, 1.5, 0.5)
                self.fx.streaks(1.6)
                self.fx.notice(self.rng.choice(script.WARNINGS))
                self.sound("whoosh", v.x, v.y)
            return
        kind, hit = event[0], event[1]
        if v.mode == "flip" or v.fuse is not None:
            crash.explode(self, v)
            return
        self.fx.puff(v.x, v.y, v.z, 7, spread=1.6)
        if kind == "roof":
            self.fx.slam("TOINGG!", v.x, v.y, v.z + 2.5, size=60)
            self.sound("thud", v.x, v.y)
            return
        air = event[2]
        self.sound("crash" if hit > 7 else "thud", v.x, v.y, 0.7)
        if mine:
            self.hero.stats["highest"] = max(self.hero.stats["highest"], hit * hit / (2 * vehicles.GRAVITY))
            self.fx.shake(min(16, 3 + hit))
            if air > 1.0:
                self.stunts.score("air_big" if air > 1.9 else "air", (v.x, v.y, 3.4), size=66)

    def _bumped(self, v, speed, into, contact) -> None:
        """A vehicle has run into something solid."""
        kind = contact.solid.kind
        if kind == "cow":
            if into >= crash.COW_AT:
                crash.hit_cow(self, v, speed, contact)
            return
        if v.fuse is not None and into > 3:
            crash.explode(self, v)
        elif v.mode == "wheels" and into > 5:
            self.sound("thud", v.x, v.y, 0.8)
            self.fx.puff(v.x - contact.nx * v.r, v.y - contact.ny * v.r, 0.4, 3)
            if v is self.ride:
                self.fx.shake(min(12, into))
            if kind == "palm":
                for _ in range(2):
                    self.props.throw("coconut", contact.solid.x0, contact.solid.y0, 5.0, v.vx * 0.2, v.vy * 0.2, 1.0)

    def _collide(self) -> None:
        """Vehicle against vehicle. Two that are standing still cannot meet."""
        vs = self.vehicles
        moving = [v.speed > 0.05 or not v.grounded for v in vs]
        pairs = []
        for i, a in enumerate(vs):
            for j in range(i + 1, len(vs)):
                if not (moving[i] or moving[j]):
                    continue
                b = vs[j]
                reach = a.reach + b.reach
                if -reach < a.x - b.x < reach and -reach < a.y - b.y < reach:
                    pairs.append((a, b))
        for a, b in pairs:
            hit = vehicles.bump(a, b)
            if hit:
                crash.meet(self, a, b, *hit)

    def _people(self, dt) -> None:
        for b in self.bodies():
            if b.flying:
                if b is not self.you:
                    b.tick(dt)
                event = fly(b, dt)
                if event == "bounce" and self.seen(b.x, b.y):
                    self.sound("thud", b.x, b.y, 0.6)
                    self.fx.puff(b.x, b.y, b.z, 2)
                elif event == "ground":
                    self._touch_down(b)
            elif isinstance(b, extras.Extra):
                b.update(dt)
                if b.state == "walk":
                    for p in self.props.near(b.x, b.y, 0.35):
                        d = math.dist((b.x, b.y), (p.x, p.y)) or 1.0
                        nx, ny = (b.x - p.x) / d, (b.y - p.y) / d
                        b.x, b.y = p.x + nx * (p.r + 0.36), p.y + ny * (p.r + 0.36)
                        b.sidestep(nx, ny)
        you = self.you
        if not self.ride and not you.flying:
            for p in self.props.near(you.x, you.y, 0.3):
                d = math.dist((you.x, you.y), (p.x, p.y)) or 1.0
                you.x, you.y = p.x + (you.x - p.x) / d * (p.r + 0.31), p.y + (you.y - p.y) / d * (p.r + 0.31)

    def _touch_down(self, b) -> None:
        """Someone comes back to earth."""
        for v in self.vehicles:                               # on somebody's bonnet: bounce off
            if v.z < 1 and v.gap(b.x, b.y) < 0.2 and b.bounces < 6:
                px, py = v.nearest(b.x, b.y)
                d = math.dist((px, py), (b.x, b.y)) or 1.0
                b.vx, b.vy, b.vz = (b.x - px) / d * 4, (b.y - py) / d * 4, 5.0
                b.z, b.bounces = max(b.z, v.height), b.bounces + 1
                return
        b.x, b.y = space.free_spot(b.x, b.y)
        b.z = space.floor(b.x, b.y)
        b.vx = b.vy = b.vz = 0.0
        if b is not self.you or b.peak > 1:
            self.hero.stats["highest"] = max(self.hero.stats["highest"], b.peak)
        self.fx.puff(b.x, b.y, 0.1, 4)
        self.sound("thud", b.x, b.y, 0.5)
        if b is self.you:
            b.become("land", "land")
            self.fx.shake(7)
            self.fx.puff(b.x, b.y, 0.1, 5, spread=1.8)
        elif isinstance(b, extras.Extra):
            b.become("land", "land")
            b.goal = min(extras.CORNERS, key=lambda c: math.dist(c, (b.x, b.y)))
            self.bark(b, "extra_landed", 0.7)
            if self.seen(b.x, b.y):
                self.sound("cheer", b.x, b.y, 0.25)
        else:
            b.become("down", "down")

    def _judge_booms(self, dt) -> None:
        """Did he look back?"""
        you = self.you
        for b in self.booms:
            b[2] += dt
        for b in [b for b in self.booms if b[2] > 0.12]:
            dx, dy = you.x - b[0], you.y - b[1]
            d = math.hypot(dx, dy)
            away = d > 0 and (dx * math.cos(you.heading) + dy * math.sin(you.heading)) / d > 0.55
            if not self.ride and 1.5 < d < 14 and away and (you.state == "free" and math.hypot(you.vx, you.vy) > 2 or you.state == "roll"):
                self.booms.clear()
                self.scene = 2.2
                self.time.slow(0.3, 1.9, 0.5)
                self.stunts.score("no_look", (you.x, you.y, 3.0), size=60, low=ui.RED)
                self.fx.confetti(60)
                audio.play("dhan", 0.9)
                return
            if b[2] > 0.9:
                self.booms.remove(b)

    def _tidy(self, dt) -> None:
        """Clear away what nobody needs, out of sight, and keep the streets full."""
        self._smoke -= dt
        smoking = self._smoke <= 0
        if smoking:
            self._smoke = 0.16
        wrecks = [v for v in self.vehicles if v.mode == "wreck"]
        for v in wrecks:
            if smoking and v.t < WRECK_LASTS - 3 and self.seen(v.x, v.y):
                r = self.rng
                self.fx.sprite("fire" if r.random() < 0.6 else "smoke", v.x + r.uniform(-0.8, 0.8), v.y + r.uniform(-0.8, 0.8),
                               v.z + r.uniform(0.4, 1.4), r.uniform(0.7, 1.2), (0, 0, 1.6))
            if v.t > WRECK_LASTS or v.t > 5 and (len(wrecks) > 6 or not self.seen(v.x, v.y)):
                self.fx.puff(v.x, v.y, v.z + 0.6, 4, "smoke", 1.5)
                self._drop(v)
        for v in [v for v in self.vehicles if v.driver is None and v.mode == "wheels" and v.fuse is None and not v.spot]:
            if math.dist((v.x, v.y), (self.you.x, self.you.y)) > 45 and not self.seen(v.x, v.y):
                self._drop(v)
        taken = {v.spot for v in self.vehicles if v.spot and math.dist((v.x, v.y), v.spot[1:3]) < 6}
        for spot in layout.PARKED:                            # another one parks where one was borrowed
            if spot in taken:
                self.off[spot] = 0.0
                continue
            self.off[spot] = self.off.get(spot, 0.0) + dt
            if self.off[spot] > 12 and not self.seen(*spot[1:3]) and all(math.dist(spot[1:3], (o.x, o.y)) > 9 for o in self.vehicles):
                for v in self.vehicles:
                    if v.spot == spot:
                        v.spot = None
                self.vehicles.append(self._park(spot))
        if len(self.extras) > extras.COUNT:
            gone = next((e for e in self.extras if e.state == "walk" and not self.seen(e.x, e.y)), None)
            if gone:
                self.extras.remove(gone)
        elif self.extras and self.rng.random() < 0.05:                        # someone far away turns up round the corner instead
            far = max(self.extras, key=lambda e: math.dist((e.x, e.y), (self.you.x, self.you.y)))
            if far.state == "walk" and math.dist((far.x, far.y), (self.you.x, self.you.y)) > 62:
                spot = extras.stand_near(self.rng, self.seen, self.you.x, self.you.y)
                if spot:
                    far.x, far.y, far.goal = spot
                    far.last, far.stuck = spot[:2], 0.0

    def _drop(self, v) -> None:
        self.vehicles.remove(v)
