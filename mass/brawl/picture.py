"""A snapshot of the fight: everything the stage needs to draw one frame. Kept for a second or two, so the
last blow can be replayed."""
from typing import NamedTuple


class Actor(NamedTuple):
    sheet: str
    anim: str
    t: float
    x: float
    y: float
    z: float
    left: bool = False               # facing left
    hot: bool = False                # just hit: glows, and shivers while time is stopped
    fade: float = 1.0
    spin: float = 0.0                # turns
    vx: float = 0.0
    vz: float = 0.0
    glow: bool = False


class Picture(NamedTuple):
    actors: tuple
    lane: object                     # (x, y, face) of a charge, or None
    aims: tuple                      # (x, y, seconds left, falling) where coconuts will land
    rings: tuple                     # (x, y, radius, share of its life) of floor waves
    stars: object                    # (x, y, z) above a dazed head, or None
    still: bool                      # time is stopped


def actor(body) -> Actor:
    return Actor(body.sheet, body.anim, body.t, body.x, body.y, body.z, body.face < 0, body.hot > 0, max(0.0, body.fade),
                 body.spin, body.vx, body.vz)


def snap(sim, extra=(), rings=()) -> Picture:
    """extra: more Actors, such as litter. rings: more waves on the floor."""
    boss = sim.boss
    actors = [actor(f) for f in sim.foes] + [actor(sim.you)]
    actors += [Actor("brawl_props", "coconut", c.t, c.x, c.y, c.z, vx=c.vx, vz=c.vz, glow=True) for c in sim.coconuts if c.z < 7]
    return Picture(
        tuple(sorted(actors + list(extra), key=lambda a: a.y)),
        boss.lane if boss else None,
        tuple((*c.aim, max(0.0, c.lands_in), c.mode == "falling") for c in sim.coconuts if c.mode != "sent"),
        tuple((s.x, s.y, s.r, s.r / s.FAR) for s in sim.shocks) + tuple(rings),
        (boss.x, boss.y, boss.z + 2.3) if boss and boss.state == "dazed" else None,
        sim.clock.scale == 0)
