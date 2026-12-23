"""What happens when things meet: launches, wrecks, explosions and the cow. All of it is good news for someone."""
from __future__ import annotations

import math

from mass import script, ui
from mass.cast import EXTRAS
from mass.city import extras, space, vehicles
from mass.city.husks import Husk
from mass.city.props import SPLINTERS
from mass.city.traffic import Driver

RAM = 5.5                       # m/s into another vehicle at which Velu wins the argument
JEEP_RAM = 4.5                  # and at which a jeep hurts him
COW_AT = 6.0                    # below this a vehicle only nudges up against the cow
BLAST = 5.0                     # metres within which an explosion lifts people
PAINT = {"auto": (236, 186, 50), "lorry": (214, 96, 44), "jeep": (232, 226, 214), "sedan": (120, 158, 146), "bus": (196, 52, 44)}


# -- people -------------------------------------------------------------------
def launch(w, b, vx, vy, vz, by_velu=True) -> None:
    """Send an extra or a Husk Boy flying."""
    husk = isinstance(b, Husk)
    again = b.flying
    b.launch(vx, vy, vz)
    b.by_velu = by_velu
    if not by_velu:
        return
    w.stunts.score("husk" if husk else "launch", (b.x, b.y, b.z + 2.4) if not again else None, word=None if husk or w.ride else "")
    if not again:
        w.hero.stats["launched"] += 1
        if husk and w.rng.random() < 0.8:
            w.bark(b, "husk_flying", 1.0)


def turn_out(w, v) -> None:
    """The driver hops out, cheerfully. Crews of Husk Boys pile out less cheerfully."""
    if isinstance(v.driver, Driver):
        w.traffic.release(v.driver)
        e = _driver(w, v)
        e.become("cheer", "cheer")
        w.bark(e, "driver_robbed", 1.0)
    elif w.gang.crewed(v):
        w.gang.pile_out(v)
    v.driver = None


def _driver(w, v):
    c, s = math.cos(v.heading), math.sin(v.heading)
    x, y = space.free_spot(v.x + s * (v.r + 0.7), v.y - c * (v.r + 0.7))
    e = extras.Extra(w.rng.choice(EXTRAS), x, y, min(extras.CORNERS, key=lambda k: math.dist(k, (x, y))), w.rng)
    w.extras.append(e)
    return e


# -- vehicles -----------------------------------------------------------------
def send_flying(w, v, vx, vy, vz, by_velu=True) -> None:
    """Flip a vehicle into the sky. Whoever was in it flies too, and is fine."""
    v.by_velu = by_velu
    if isinstance(v.driver, Driver):
        w.traffic.release(v.driver)
        v.driver = None
        e = _driver(w, v)
        launch(w, e, vx * 0.7, vy * 0.7, 9.5, by_velu)
    elif w.gang.crewed(v):
        w.gang.flattened(v, by_velu)
    elif v is w.ride:
        return
    v.driver = None
    vehicles.flip(v, vx, vy, vz)
    w.fx.puff(v.x, v.y, 0.4, 6)
    w.fx.bits(v.x, v.y, 1.0, 14, (PAINT[v.kind], (200, 220, 230), (60, 56, 66)), 7, 8)
    w.sound("crash", v.x, v.y)
    w.sound("glass", v.x, v.y, 0.6)
    if by_velu:
        w.stunts.score("wreck", word="")


def explode(w, v) -> None:
    """Boom. It is a wreck from now on."""
    if w.gang.crewed(v):
        w.gang.flattened(v, v.by_velu)
    if isinstance(v.driver, Driver):
        turn_out(w, v)
    v.driver, v.fuse = None, None
    v.become("wreck")
    v.vx, v.vy = v.vx * 0.35, v.vy * 0.35
    x, y, z = v.x, v.y, v.z
    w.fx.sprite("boom", x, y, z + 1.4, 1.0)
    w.fx.puff(x, y, z + 1.0, 5, "smoke", 2.0, 1.2)
    w.fx.bits(x, y, z + 1.0, 26, ((255, 196, 70), (236, 104, 44), PAINT[v.kind], (70, 60, 74)), 11, 10, size=5)
    near = max(0.0, 1 - math.dist((x, y), (w.you.x, w.you.y)) / 45)
    w.fx.shake(18 * near, 0.45)
    if near > 0.6:
        w.fx.flash((255, 214, 150), 0.1, 90)
    w.sound("boom", x, y)
    if v.by_velu and near > 0.4 and w.time.now - w.last_scrap > 1.5:
        w.last_scrap = w.time.now
        w.fx.slam(script.STUNT["wreck"], x, y, z + 3.4, size=50)
    w.booms.append([x, y, 0.0])
    for b in w.bodies():
        d = math.dist((b.x, b.y), (x, y))
        if d < BLAST and b.z < z + 3 and b is not w.you and b.state not in ("fly",):
            k = (1 - d / BLAST) * 6 + 3
            a = math.atan2(b.y - y, b.x - x)
            launch(w, b, math.cos(a) * k, math.sin(a) * k, 7 + k * 0.6, v.by_velu)
    for p in w.props.all:
        if p.whole and abs(p.x - x) < 4 and abs(p.y - y) < 4:
            smash(w, p, (p.x - x) * 2, (p.y - y) * 2)


def hit_cow(w, v, speed, contact) -> None:
    """She does not move. She has never moved."""
    cow = (contact.solid.x0, contact.solid.y0, 2.0)
    w.sound("moo", *cow[:2])
    w.fx.puff(v.x, v.y, 0.3, 5)
    if v is w.ride:
        n = w.hero.stats["cow"] = w.hero.stats["cow"] + 1
        heading = math.atan2(cow[1] - v.y, cow[0] - v.x)
        v.vx = v.vy = 0.0
        w.ride, v.driver = None, None
        you = w.you
        you.x, you.y, you.z = v.x, v.y, max(v.z, 1.6)
        you.heading = heading
        far = 5.0 + min(speed, 16) * 0.35
        you.launch(math.cos(heading) * far, math.sin(heading) * far, 8.6)
        w.fx.slam(script.COW[0] if n == 1 else script.COW[1].format(n=n), screen=(640, 190), size=70, fill=ui.CREAM, low=ui.TEAL, life=1.9, tilt=-3)
        w.fx.say(script.COW[2 + n % 2], w.cow_head(*cow[:2]), 3.0)
        w.time.freeze(0.16)
        w.time.slow(0.4, 1.3)
        w.fx.shake(14)
        w.sound("crash", v.x, v.y)
        w.sound("whoosh", v.x, v.y)
    elif w.gang.crewed(v) or v.fuse is not None:
        w.fx.say(script.COW[3], w.cow_head(*cow[:2]), 2.5)
        v.by_velu = v.by_velu or w.gang.crewed(v)
        explode(w, v)


def meet(w, a, b, nx, ny, depth) -> None:
    """Two vehicles overlap; (nx, ny) leads from b to a."""
    if b is w.ride:
        a, b, nx, ny = b, a, -nx, -ny
    closing = -((a.vx - b.vx) * nx + (a.vy - b.vy) * ny)
    if a is w.ride and b.mode == "wheels":
        into = -(a.vx * nx + a.vy * ny)
        if not a.grounded and a.vz < 0 and a.z > b.z + b.height * 0.3:
            _land_on(w, a, b)
            return
        if into >= RAM:
            _ram(w, a, b, nx, ny)
            return
        if w.gang.crewed(b):
            if closing >= JEEP_RAM and b.driver.rested:
                w.hurt(9, b.x, b.y)
                w.sound("crash", a.x, a.y, 0.8)
                w.fx.puff((a.x + b.x) / 2, (a.y + b.y) / 2, 0.6, 3)
                b.driver.back_off(1.3)
                a.vx, a.vy = a.vx + nx * 4, a.vy + ny * 4
            elif closing > 0.5 and b.driver.rested:
                b.driver.back_off(0.9)
    elif a.mode == "flip" or b.mode == "flip":
        loose, other = (a, b) if a.mode == "flip" else (b, a)
        if other.mode == "wheels" and other is not w.ride and loose.speed > 5 and loose.air > 0.12 and loose.z < 2.2:
            send_flying(w, other, loose.vx * 0.7, loose.vy * 0.7, 6.5, loose.by_velu)
        if other is w.ride or other.mode != "wheels":
            return                                              # Velu is never knocked about by his own results
    elif (a.fuse is not None or b.fuse is not None) and closing > 4:
        bomb, other = (a, b) if a.fuse is not None else (b, a)
        vx, vy = bomb.vx, bomb.vy
        explode(w, bomb)
        if other.mode == "wheels" and other is not w.ride:
            send_flying(w, other, vx * 0.8, vy * 0.8, 7.5, True)
        return
    _shove(w, a, b, nx, ny, depth, closing)


def _ram(w, a, b, nx, ny) -> None:
    speed, heavy = a.speed, a.spec.weight / b.spec.weight
    side = w.rng.uniform(-3, 3)
    vx, vy = a.vx * 0.95 - nx * 5 - ny * side, a.vy * 0.95 - ny * 5 + nx * side
    w.time.freeze(0.07)
    w.fx.shake(8 + speed * 0.5)
    w.fx.sprite("hit", (a.x + b.x) / 2, (a.y + b.y) / 2, 1.2, 1.3)
    w.fx.slam(w.rng.choice(script.NOISE), a.x, a.y, 4.6, size=74)
    send_flying(w, b, vx, vy, 5.5 + speed * 0.32)
    keep = min(0.97, 0.72 + 0.12 * heavy)
    a.vx, a.vy = a.vx * keep, a.vy * keep


def _land_on(w, a, b) -> None:
    w.time.freeze(0.1)
    w.fx.shake(16)
    w.fx.slam("GUMUK!", a.x, a.y, 4.0, size=78)
    a.vz, a.z = 6.0, b.z + b.height
    w.stunts.score("wreck", word="")
    b.by_velu = True
    explode(w, b)
    a.vz = 6.0


def _shove(w, a, b, nx, ny, depth, closing) -> None:
    """Push them apart, the heavier one less. Traffic on its rails only gives so much."""
    wa, wb = (v.spec.weight * (0.35 if v.mode == "wreck" else 1.0) for v in (a, b))
    ra, rb = isinstance(a.driver, Driver), isinstance(b.driver, Driver)
    if ra and rb:
        return                                                  # drivers sort it out among themselves
    share = wb / (wa + wb)
    if ra and b is not w.ride:
        share = 0.0
    if rb and a is not w.ride:
        share = 1.0
    for v, k, sign, rails in ((a, share, 1, ra), (b, 1 - share, -1, rb)):
        dx, dy = nx * depth * k * sign, ny * depth * k * sign
        v.x, v.y = v.x + dx, v.y + dy
        if rails:
            v.driver.push[0] += dx
            v.driver.push[1] += dy
            if math.hypot(*v.driver.push) > 2.6:                # shoved right off the road: he gives up
                turn_out(w, v)
        elif closing > 0:
            v.vx += nx * closing * k * sign * 1.15
            v.vy += ny * closing * k * sign * 1.15
    if closing > 3 and w.seen(a.x, a.y):
        w.sound("thud", a.x, a.y, 0.6)


# -- a moving vehicle meets everything small ------------------------------------
def smash(w, p, vx, vy) -> None:
    """Break a cart, crate or stack of pots."""
    w.props.smash(p, vx, vy)
    w.fx.bits(p.x, p.y, 0.6, 16, SPLINTERS[p.kind], 6, 7)
    w.fx.puff(p.x, p.y, 0.3, 3)
    w.sound("crash" if p.kind == "cart" else "coconut" if p.kind == "crate" else "glass", p.x, p.y, 0.8)
    w.fx.shake(5)
    if p.kind == "cart":
        w.stunts.score("cart", (p.x, p.y, 2.4), size=48, fill=(250, 206, 90), low=ui.MAGENTA)
        w.fx.say(extras.bark(w.rng, "cart"), (p.x, p.y, 2.2), 2.2)
    else:
        w.stunts.score("crate")


def dangerous(w, v) -> bool:
    """Would it send someone flying?"""
    return v.speed > 3.5 and (v is w.ride or v.mode == "flip" or v.fuse is not None or w.gang.crewed(v))


def sweep(w, v) -> None:
    """Everyone and everything small in the path of one moving vehicle."""
    danger, speed = dangerous(w, v), v.speed
    c, s = math.cos(v.heading), math.sin(v.heading)
    near = v.reach + (16.0 if danger else 1.0)
    for b in w.bodies():
        dx, dy = b.x - v.x, b.y - v.y
        if abs(dx) > near or abs(dy) > near or b.z > v.z + v.height or v.z > b.z + 1.6:
            continue
        gap = v.gap(b.x, b.y) - 0.35
        if gap < 0:
            _run_into(w, v, b, gap, danger, dx * -s + dy * c)
        elif danger and v.mode == "wheels" and isinstance(b, extras.Extra) and b.calm and b.wary <= 0:
            along, side = dx * c + dy * s, dy * c - dx * s
            if along > 0 and abs(side) < v.r + 0.9 and along - v.reach < speed * 0.62:
                b.wary = 1.4
                if w.rng.random() < 0.66:
                    k = 1 if side >= 0 else -1
                    b.dive(-s * k, c * k)
                    if w.rng.random() < 0.6:
                        w.bark(b, "extra_dive", 0.9)
                    if v is w.ride and speed > 8:
                        w.stunts.score("near", (b.x, b.y, 2.2), size=36, fill=ui.CREAM, low=ui.TEAL)
    if speed > 2.5 and v.z < 1.2 and not isinstance(v.driver, Driver):
        for x, y in v.spots():
            for p in w.props.near(x, y, v.r):
                smash(w, p, v.vx, v.vy)
                v.vx, v.vy = v.vx * 0.94, v.vy * 0.94


def _run_into(w, v, b, gap, danger, side) -> None:
    c, s = math.cos(v.heading), math.sin(v.heading)
    if b is w.you:
        if w.ride:
            return
        if danger and w.gang.crewed(v) and not b.untouchable:
            w.hurt(12, v.x, v.y)
            b.launch(v.vx * 0.5 - s * side * 2, v.vy * 0.5 + c * side * 2, 6.0)
            w.fx.slam("DAMAAL!", b.x, b.y, 2.4, size=60, fill=ui.CREAM, low=ui.RED)
            v.driver.back_off(1.2)
            return
        if b.state in ("fly", "roll"):
            return
    elif danger and b.state not in ("fly", "dive"):
        speed = v.speed
        k = 1 if side >= 0 else -1
        launch(w, b, v.vx * 0.8 - s * k * 2.5, v.vy * 0.8 + c * k * 2.5, 5.2 + 0.36 * speed, v is w.ride or v.by_velu)
        w.fx.sprite("hit", b.x, b.y, 1.2, 0.7)
        w.sound("punch", b.x, b.y)
        w.fx.shake(5)
        if v is w.ride:
            w.time.freeze(0.03)
        return
    elif b.state in ("fly", "dive", "down"):
        return
    px, py = v.nearest(b.x, b.y)                             # too slow to matter: just step aside
    d = math.dist((px, py), (b.x, b.y)) or 1.0
    x, y = space.clamp(b.x + (b.x - px) / d * -gap, b.y + (b.y - py) / d * -gap)
    if space.touch(x, y, 0.2) is None:
        b.x, b.y = x, y
