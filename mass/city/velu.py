"""Velu in the city: what each key does on foot and at the wheel."""
from __future__ import annotations

import math
from dataclasses import dataclass

from mass import audio, script, ui
from mass.cast import SHEETS
from mass.city import crash, space, vehicles
from mass.city.people import RUN_SPEED, Body

ROLL_SPEED = 9.5
REACH = 1.75                    # how far a slap lands, to the middle of whoever it lands on
JEEP_PRICE = 25.0               # mass it takes to slap a vehicle into the sky
FANS = 9.0                      # metres within which style is noticed
BOARD = 2.6                     # metres from which a vehicle can be borrowed
ANIMS = SHEETS["velu_city"].anims


@dataclass(frozen=True)
class Intent:
    """The keys, turned into wishes. way is a unit direction in the world, or None."""
    way: tuple = None
    pressed: frozenset = frozenset()
    brake: bool = False


class You(Body):
    """Velu's body. While he is riding, his position is the vehicle's.
    States: free, punch, style, roll, fly, land, ride, cut (between takes)."""
    height = 2.0
    PACE = {"light": 1.0, "heavy": 1.4, "launch": 1.2}        # how long each blow takes, in punches

    def __init__(self, x, y):
        super().__init__("velu_city", x, y)
        self.blow, self.landed = "light", False
        self.become("free", "idle")

    @property
    def untouchable(self) -> bool:
        return self.state in ("roll", "fly", "land", "cut", "ride")

    @property
    def contact(self) -> float:
        """Seconds into a punch when the blow lands."""
        a = ANIMS["punch"]
        return a.contact / a.fps * self.PACE[self.blow]

    def tick(self, dt: float) -> None:
        self.t += dt
        self.clock += dt / (self.PACE[self.blow] if self.state == "punch" else 1.0)

    def length(self) -> float:
        """Seconds the present state lasts, or 0 if it does not end by itself."""
        if self.state in ("punch", "style", "roll", "land"):
            return ANIMS[self.state].seconds * (self.PACE[self.blow] if self.state == "punch" else 1.0)
        return 0.0


def afoot(w, want: Intent, dt: float) -> None:
    """One step on foot."""
    you = w.you
    you.tick(dt)
    if you.state == "fly":
        return
    if you.state in ("free", "punch", "land") and "dodge" in want.pressed and (you.state != "punch" or you.landed):
        you.heading = math.atan2(want.way[1], want.way[0]) if want.way else you.heading
        you.become("roll", "roll")
        w.sound("whoosh", you.x, you.y, 0.5)
    elif you.state == "free" or you.state == "punch" and you.landed:
        blow = next((b for b in ("launch", "heavy", "light") if b in want.pressed), None)
        if "use" in want.pressed and borrow(w):
            return
        if blow:
            _face_target(w, want)
            you.blow, you.landed = blow, False
            you.become("punch", "punch")
            w.sound("whoosh", you.x, you.y, 0.35)
        elif "style" in want.pressed and you.state == "free":
            you.become("style", "style")
            you.landed = False

    if you.state == "free":
        pace = math.hypot(you.vx, you.vy)
        pace += max(-60 * dt, min(45 * dt, (RUN_SPEED if want.way else 0.0) - pace))
        if want.way:
            you.turn(math.atan2(want.way[1], want.way[0]), dt, 18.0)
            you.step(want.way[0] * pace, want.way[1] * pace, dt)
        else:
            n = math.hypot(you.vx, you.vy) or 1.0
            you.step(you.vx / n * pace, you.vy / n * pace, dt)
        you.show("run" if want.way else "idle")
        return
    push = 0.0
    if you.state == "roll":
        push = ROLL_SPEED if you.t < 0.36 else ROLL_SPEED * 0.45
    elif you.state == "punch" and you.t < you.contact:
        push = 3.0
    you.step(math.cos(you.heading) * push, math.sin(you.heading) * push, dt)
    if you.state == "punch" and not you.landed and you.t >= you.contact:
        you.landed = True
        strike(w)
    elif you.state == "style" and not you.landed and you.t >= ANIMS["style"].seconds * 0.62:
        you.landed = True
        show_off(w)
    if you.length() and you.t >= you.length():
        you.become("free", "idle")


def _face_target(w, want) -> None:
    """Turn a blow towards the likeliest victim, so 8-way aim is always good enough."""
    you = w.you
    facing = math.atan2(want.way[1], want.way[0]) if want.way else you.heading
    best = None
    marks = [(b.x, b.y, 0.0 if b in w.gang.husks else 0.6) for b in w.bodies() if b is not you and b.state not in ("down", "flee")]
    marks += [(*v.nearest(you.x, you.y), 0.3) for v in w.vehicles if v.mode == "wheels" and w.gang.crewed(v)]
    marks += [(p.x, p.y, 1.2) for p in w.props.near(you.x, you.y, 2.4)]
    for x, y, dull in marks:
        d = math.dist((x, y), (you.x, you.y))
        off = abs(space.wrap(math.atan2(y - you.y, x - you.x) - facing))
        if d < 3.2 and off < 1.9:
            score = d + off + dull
            if best is None or score < best[0]:
                best = (score, x, y)
    you.heading = math.atan2(best[2] - you.y, best[1] - you.x) if best else facing


def strike(w) -> None:
    """The blow lands: on everyone in front of him, on carts, and with enough mass on vehicles."""
    you, blow = w.you, w.you.blow
    c, s = math.cos(you.heading), math.sin(you.heading)

    def reached(x, y, reach):
        dx, dy = x - you.x, y - you.y
        d = math.hypot(dx, dy)
        return d < reach and (d < 0.8 or (dx * c + dy * s) / d > 0.25)

    vx, vy, vz = {"light": (7.0 * c, 7.0 * s, 5.8), "heavy": (12.5 * c, 12.5 * s, 6.6), "launch": (0.7 * c, 0.7 * s, 16.5)}[blow]
    hits = 0
    for b in w.bodies():
        if b is not you and b.z < 2.6 and b.state not in ("flee",) and reached(b.x, b.y, REACH + 0.25):
            crash.launch(w, b, vx + w.rng.uniform(-1, 1), vy + w.rng.uniform(-1, 1), vz * w.rng.uniform(0.94, 1.08))
            hits += 1
    for p in w.props.near(you.x + c, you.y + s, 1.0):
        crash.smash(w, p, vx * 0.6, vy * 0.6)
        hits += 1
    if hits:
        w.time.freeze(0.05 if blow == "light" else 0.09)
        w.fx.shake(4 if blow == "light" else 9)
        w.fx.sprite("hit", you.x + c * 1.1, you.y + s * 1.1, 1.3, 0.8)
        w.sound({"light": "slap", "heavy": "heavy", "launch": "launch"}[blow], you.x, you.y)
        w.fx.slam(w.rng.choice(script.NOISE), you.x + c, you.y + s, 2.6, size=48 if blow == "light" else 66)
    if not hits or blow != "light":
        _strike_vehicle(w, blow, reached, c, s)
    if space.touch(you.x + c * 0.8, you.y + s * 0.8, 0.4) and _cow_near(you.x + c * 0.8, you.y + s * 0.8):
        w.fx.say(script.COW[2], w.cow_head(you.x, you.y))
        w.sound("moo", you.x, you.y)


def _cow_near(x, y) -> bool:
    c = space.touch(x, y, 0.4)
    return bool(c and c.solid.kind == "cow")


def _strike_vehicle(w, blow, reached, c, s) -> None:
    you = w.you
    near = [v for v in w.vehicles if v.mode == "wheels" and v.gap(you.x + c * 0.8, you.y + s * 0.8) < 0.75]
    if not near:
        return
    v = min(near, key=lambda v: (not w.gang.crewed(v), v.gap(you.x, you.y)))
    if blow == "light" or w.hero.mass < JEEP_PRICE:
        w.sound("thud", you.x, you.y, 0.8)
        w.fx.slam("TOINGG!", you.x + c, you.y + s, 2.2, size=38, fill=ui.CREAM, low=ui.DIM)
        w.honk(v)
        w.asked_for_mass = blow != "light"
        return
    w.hero.gain(-JEEP_PRICE)
    w.time.freeze(0.16)
    w.time.slow(0.35, 0.9)
    w.fx.shake(16, 0.5)
    w.sound("heavy", you.x, you.y)
    w.sound("dhan", you.x, you.y, 0.8)
    w.fx.sprite("hit", you.x + c * 1.4, you.y + s * 1.4, 1.2, 1.4)
    far, up = (15.0, 8.0) if blow == "heavy" else (1.5, 17.0)
    crash.send_flying(w, v, c * far, s * far, up)


def show_off(w) -> None:
    """The style move pays out."""
    you, fans = w.you, 0
    for e in w.extras:
        if e.calm and math.dist((e.x, e.y), (you.x, you.y)) < FANS:
            if e.impressed <= 0:
                fans += 1
                e.impressed = 7.0
                if fans <= 2:
                    w.bark(e, "extra_style", 1.0)
            e.admire(you.x, you.y)
    danger = any(math.dist((h.x, h.y), (you.x, you.y)) < 5 for h in w.gang.husks if h.state != "flee") or \
        any(w.gang.crewed(v) and math.dist((v.x, v.y), (you.x, you.y)) < 14 for v in w.vehicles)
    w.stunts.style(fans, danger)


# -- vehicles -----------------------------------------------------------------
def boardable(w):
    """The vehicle `use` would borrow right now, or None."""
    you = w.you
    near = [(v.gap(you.x, you.y) + v.speed * 0.05, i, v) for i, v in enumerate(w.vehicles)
            if v.mode == "wheels" and v.fuse is None and v.grounded and v.speed < 11 and v.gap(you.x, you.y) < BOARD - 0.7]
    return min(near)[2] if near else None


def borrow(w) -> bool:
    v = boardable(w)
    if v is None:
        return False
    you = w.you
    crash.turn_out(w, v)
    v.driver, v.by_velu = "velu", True
    w.ride = v
    you.become("ride", "idle")
    you.x, you.y, you.vx, you.vy = v.x, v.y, 0.0, 0.0
    w.hero.stats["borrowed"] += 1
    w.sound("horn_lorry" if v.kind in ("lorry", "bus") else "horn_auto", v.x, v.y, 0.7)
    w.fx.puff(v.x, v.y, 0.2, 4, scale=0.8)
    return True


def aboard(w, want: Intent, dt: float) -> None:
    """One step at the wheel. The world moves the vehicle afterwards."""
    v = w.ride
    if "use" in want.pressed:
        leave(w)
        return
    heading = math.atan2(want.way[1], want.way[0]) if want.way else None
    vehicles.steer(v, heading, dt, handbrake=want.brake)
    if want.brake and v.grounded and v.speed > 6:
        w.skid(v)
    if "horn" in want.pressed:
        w.honk(v)
        for e in w.extras:                             # it is mandatory, so people respect it
            dx, dy = e.x - v.x, e.y - v.y
            c, s = math.cos(v.heading), math.sin(v.heading)
            along, side = dx * c + dy * s, dy * c - dx * s
            if e.calm and 0 < along < 16 and abs(side) < 2.6:
                k = 1 if side >= 0 else -1
                e.dive(-s * k, c * k)


def leave(w) -> None:
    """Get out. At speed, or in the air, that means rolling out while the vehicle carries on without him."""
    v, you = w.ride, w.you
    fast = v.speed > 6 or not v.grounded
    x, y = exit_spot(v)
    w.ride, v.driver = None, None
    you.x, you.y = x, y
    you.vx, you.vy, you.vz = v.vx * 0.4, v.vy * 0.4, 0.0
    you.heading = v.heading
    if v.z > 1.0:
        you.z = v.z
        you.launch(v.vx * 0.45, v.vy * 0.45, 5.0)
    elif fast:
        you.z = space.floor(x, y)
        you.become("roll", "roll")
    else:
        you.z = space.floor(x, y)
        you.become("free", "idle")
    if fast:
        v.fuse = 1.05
        v.spot = None
        w.sound("whoosh", x, y)
        w.fx.puff(x, y, 0.1, 5)


def exit_spot(v) -> tuple:
    """Free ground beside a vehicle, on the same side of any wall."""
    c, s = math.cos(v.heading), math.sin(v.heading)
    off = v.r + 0.55
    for u, side in ((0, 1), (0, -1), (0.5, 1), (0.5, -1), (-0.5, 1), (-0.5, -1), (-1.05, 0), (1.05, 0)):
        u = u * v.reach + (0.6 if u == 1.05 else -0.6 if u == -1.05 else 0)
        x, y = v.x + c * u - s * side * off, v.y + s * u + c * side * off
        if space.free(x, y) and space.clear_line(*v.nearest(x, y), x, y, 0.05):
            return x, y
    return space.free_spot(v.x, v.y)
