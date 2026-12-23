"""Auto, lorry, jeep, sedan and bus for the city.

    python -m bake.vehicles                    # paint all five sheets
    python -m bake.vehicles lorry              # one sheet
    python -m bake.vehicles auto velu          # one animation: do this after changing bake/velu.py

Every vehicle faces +x with its wheels on z=0 and its footprint centred on the origin. Flat detail
(windows, lettering, panels) is drawn in metres with Art and wrapped onto boxes with skin().
A vehicle function returns (body, wheels, sharp); build() poses that for each animation.
"""
from __future__ import annotations

import functools
import math
import sys
from dataclasses import dataclass

import numpy as np

from bake import oil, sheet                 # noqa: F401  (oil picks SDL's dummy driver before pygame loads)
from bake.dress import SKINS, arms, head, legs, torso, trousers
from bake.rig import pose_joints
from bake.sdf import Model, rx, ry, rz, vec
from mass.cast import SHEETS
from mass.ui import font, sign_font

import pygame

ORANGE, YELLOW, BLUE, DEEP = (0.93, 0.36, 0.08), (1.0, 0.74, 0.14), (0.07, 0.34, 0.66), (0.05, 0.15, 0.36)
RED, MAROON, GREEN, CREAM = (0.80, 0.11, 0.08), (0.40, 0.08, 0.10), (0.04, 0.42, 0.26), (0.92, 0.90, 0.84)
WHITE, BLACK, GLASS = (0.76, 0.86, 1.0), (0.07, 0.06, 0.10), (0.07, 0.13, 0.19)
CHROME, RUBBER, STEEL, HUSK = (0.74, 0.80, 0.86), (0.10, 0.09, 0.12), (0.34, 0.35, 0.40), (0.42, 0.26, 0.13)
PX = 96                                     # drawing resolution, pixels per metre


# -- drawing on flat faces ---------------------------------------------------
class Art:
    """A picture for one face of a box. Everything is in metres from the top-left corner."""

    def __init__(self, w, h, base):
        self.w, self.h = w, h
        self.s = pygame.Surface((max(2, round(w * PX)), max(2, round(h * PX))))
        self.s.fill(_rgb(base))

    def rect(self, x, y, w, h, color, r=0.0):
        pygame.draw.rect(self.s, _rgb(color), (round(x * PX), round(y * PX), max(1, round(w * PX)), max(1, round(h * PX))),
                         border_radius=round(r * PX))

    def disc(self, x, y, r, color, tall=1.0):
        pygame.draw.ellipse(self.s, _rgb(color), ((x - r) * PX, (y - r * tall) * PX, 2 * r * PX, 2 * r * tall * PX))

    def poly(self, pts, color):
        pygame.draw.polygon(self.s, _rgb(color), [(x * PX, y * PX) for x, y in pts])

    def line(self, pts, width, color):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            d = math.hypot(x1 - x0, y1 - y0) or 1
            nx, ny = -(y1 - y0) / d * width / 2, (x1 - x0) / d * width / 2
            self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)
            self.disc(x1, y1, width / 2, color)
        self.disc(*pts[0], width / 2, color)

    def text(self, words, x, y, w, h, color, edge=None, language=None):
        """Lettering stretched to fill a w by h box centred on (x, y)."""
        f = sign_font(language, 90) if language else font("poster", 90)
        core = f.render(words, True, _rgb(color))
        pad = 8
        img = pygame.Surface((core.get_width() + 2 * pad, core.get_height() + 2 * pad), pygame.SRCALPHA)
        if edge is not None:
            rim = f.render(words, True, _rgb(edge))
            for k in range(16):
                a = k / 16 * 2 * math.pi
                img.blit(rim, (pad + round(math.cos(a) * 7), pad + round(math.sin(a) * 7)))
        img.blit(core, (pad, pad))
        img = img.subsurface(img.get_bounding_rect())
        img = pygame.transform.smoothscale(img, (round(w * PX), round(h * PX)))
        self.s.blit(img, ((x - w / 2) * PX, (y - h / 2) * PX))

    def dust(self, depth=0.5, strength=0.55, color=(0.56, 0.36, 0.22)):
        """Road dust creeping up from the bottom edge."""
        W, H = self.s.get_size()
        n = min(H, round(depth * PX))
        fog = pygame.Surface((W, n), pygame.SRCALPHA)
        for y in range(n):
            pygame.draw.line(fog, (*_rgb(color), round(255 * strength * (y / n) ** 1.5)), (0, y), (W, y))
        self.s.blit(fog, (0, H - n))

    def done(self):
        return oil.to_arrays(self.s)[0]


def _rgb(c):
    return tuple(round(255 * min(1.0, max(0.0, v))) for v in c)


def skin(half, base, **faces):
    """Colour function for a box: Art stretched over its faces. Names: right (+y), left, front (+x), back, top, under."""
    h, base = np.array(half, np.float32), np.array(base, np.float32)
    pics = {k: v.done() if isinstance(v, Art) else v for k, v in faces.items()}

    def tex(q):
        out = np.broadcast_to(base, (len(q), 3)).copy()
        side = np.argmax(np.abs(q) - h, axis=1)
        n = np.clip(q / h * 0.5, -0.4999, 0.4999)
        x, y, z = n[:, 0], n[:, 1], n[:, 2]
        for name, axis, sign, u, v in (("front", 0, 1, 0.5 - y, 0.5 - z), ("back", 0, -1, 0.5 + y, 0.5 - z),
                                       ("right", 1, 1, 0.5 + x, 0.5 - z), ("left", 1, -1, 0.5 - x, 0.5 - z),
                                       ("top", 2, 1, 0.5 + x, 0.5 + y), ("under", 2, -1, 0.5 + x, 0.5 - y)):
            if name in pics:
                i = np.nonzero((side == axis) & (q[:, axis] * sign > 0))[0]
                img = pics[name]
                out[i] = img[(v[i] * img.shape[0]).astype(int), (u[i] * img.shape[1]).astype(int)]
        return out
    return tex


def stripes(a, b, size, slant=1.0):
    """Hazard stripes across a box face."""
    a, b = np.array(a, np.float32), np.array(b, np.float32)
    return lambda q: np.where((((q[:, 1] + q[:, 2] * slant) / size) % 2 < 1)[:, None], a, b)


# -- parts -------------------------------------------------------------------
@dataclass
class Wheel:
    x: float
    y: float
    r: float
    w: float
    hub: tuple = CHROME
    trim: tuple = RED


def wheel(m, w: Wheel, spin=0.0, at=None, rot=None):
    """A tyre with a painted hub whose spokes show that it turns."""
    part, out = Model(), math.copysign(1, w.y)
    part.rod((0, -w.w / 2, 0), (0, w.w / 2, 0), w.r, RUBBER, round=min(0.06, w.r * 0.2))

    def face(q):
        rad, ang = np.hypot(q[:, 0], q[:, 2]) / w.r, np.arctan2(q[:, 2], q[:, 0]) + math.radians(spin)
        c = np.where((np.cos(ang * 5) > 0.25)[:, None], np.array(w.hub, np.float32), np.array(w.trim, np.float32))
        return np.where((rad < 0.22)[:, None], np.array(w.trim, np.float32), c)
    part.box((0, out * (w.w / 2 + 0.005), 0), (w.r * 0.62, 0.03, w.r * 0.62), color=face, round=0.0, spec=0.5)
    part.prims[-1].kind = "rod"             # a disc: the box above only supplies local axes for its colours
    disc = part.prims[-1]
    c = disc.a
    disc.a, disc.b, disc.r, disc.bound = c - vec(0, 0.03, 0), c + vec(0, 0.03, 0), (w.r * 0.62, 0.01), w.r
    part.blob((0, out * (w.w / 2 + 0.03), 0), (w.r * 0.17, 0.05, w.r * 0.17), color=w.trim, spec=0.8)
    m.merge(part, (w.x, w.y, w.r) if at is None else at, rot)


def tassels(m, spots, drop, colors=(RED, YELLOW, BLUE)):
    """Hair and wool bunches hanging from each (x, y, z)."""
    for i, p in enumerate(spots):
        p = vec(*p)
        m.limb(p, p - vec(0, 0, drop * 0.4), 0.045, 0.055, colors[i % len(colors)])
        m.limb(p - vec(0, 0, drop * 0.5), p - vec(0, 0, drop), 0.060, 0.075, BLACK)


def lamp(m, p, r, color=(1.0, 0.93, 0.70), ring=CHROME, emit=0.35, ahead=1):
    x, y, z = p
    m.rod((x - 0.05 * ahead, y, z), (x + 0.035 * ahead, y, z), r * 1.25, ring, spec=0.9)
    m.blob((x + 0.03 * ahead, y, z), (0.05, r, r), color=color, spec=1.2, emit=emit)


def plate(m, x, y, z, words="MASS 1", face="front", w=0.52, h=0.16):
    half = (0.02, w / 2, h / 2)
    a = Art(w, h, YELLOW)
    a.text(words, w / 2, h / 2, w * 0.86, h * 0.62, BLACK)
    m.box((x, y, z), half, color=skin(half, YELLOW, **{face: a}), round=0.005)


def seated(m, dress_up, seat, pose, body=None):
    """Put a dressed person with their pelvis at `seat`. Returns the sharp points moved to match."""
    j = pose_joints(pose, body) if body else pose_joints(pose)
    made, sharp = dress_up(pose)
    off = vec(*seat) - j.pelvis
    m.merge(made, off)
    return [(tuple(vec(*p) + off), r) for p, r in sharp]


# -- lorry -------------------------------------------------------------------
def _flower(a, x, y, r, petal, heart):
    for k in range(8):
        t = k / 8 * 2 * math.pi
        a.disc(x + math.cos(t) * r * 0.62, y + math.sin(t) * r * 0.62, r * 0.38, petal)
    a.disc(x, y, r * 0.42, heart)


def _panel(a, x, y, w, h, kind):
    """One painted picture on the lorry's side."""
    cx, cy = x + w / 2, y + h / 2
    if kind == "peacock":
        a.rect(x, y, w, h, YELLOW)
        for r, c in ((0.46, GREEN), (0.38, (0.05, 0.56, 0.56)), (0.25, BLUE)):
            a.disc(cx, y + h * 0.95, r * w * 1.05, c, tall=h / w * 1.75)
        for k in range(7):
            t = math.pi * (k + 0.5) / 7
            a.disc(cx - math.cos(t) * w * 0.38, y + h * 0.95 - math.sin(t) * h * 0.66, 0.065, ORANGE)
            a.disc(cx - math.cos(t) * w * 0.38, y + h * 0.95 - math.sin(t) * h * 0.66, 0.03, DEEP)
        a.line([(cx, y + h), (cx + 0.02, cy + 0.02), (cx + 0.07, cy - 0.06)], 0.13, DEEP)
    elif kind == "tiger":
        a.rect(x, y, w, h, BLUE)
        a.disc(cx - 0.22, cy - 0.2, 0.11, ORANGE); a.disc(cx + 0.22, cy - 0.2, 0.11, ORANGE)
        a.disc(cx, cy, min(w, h) * 0.44, (1.0, 0.52, 0.10))
        a.disc(cx, cy + 0.15, 0.19, WHITE, 0.75)
        for s in (-1, 1):
            a.disc(cx + s * 0.14, cy - 0.05, 0.065, YELLOW); a.disc(cx + s * 0.14, cy - 0.05, 0.032, BLACK)
            for k in range(3):
                a.line([(cx + s * 0.38, cy - 0.12 + k * 0.13), (cx + s * 0.25, cy - 0.06 + k * 0.10)], 0.045, BLACK)
        a.line([(cx, cy - 0.38), (cx, cy - 0.2)], 0.05, BLACK)
        a.poly([(cx - 0.06, cy + 0.08), (cx + 0.06, cy + 0.08), (cx, cy + 0.15)], MAROON)
    elif kind == "river":
        a.rect(x, y, w, h, (0.98, 0.62, 0.42)); a.rect(x, cy, w, h / 2, (0.10, 0.56, 0.62))
        a.poly([(x, cy + 0.02), (x + w * 0.3, y + h * 0.28), (x + w * 0.62, cy + 0.02)], (0.40, 0.24, 0.48))
        a.poly([(x, y + h), (x, cy + 0.12), (x + w * 0.75, y + h)], GREEN)
        a.line([(x + w * 0.70, y + h * 0.86), (x + w * 0.76, y + h * 0.28)], 0.05, HUSK)
        for t in (-160, -115, -65, -20, 25, 155):
            r = math.radians(t)
            a.line([(x + w * 0.76, y + h * 0.28), (x + w * 0.76 + math.cos(r) * 0.25, y + h * 0.28 + math.sin(r) * 0.18)], 0.055, (0.10, 0.36, 0.14))
    elif kind == "star":                    # the hero: aviators and a moustache, nothing else needed
        a.rect(x, y, w, h, (0.80, 0.12, 0.30))
        a.disc(cx, cy + 0.03, min(w, h) * 0.46, (0.78, 0.44, 0.24), 1.05)
        a.disc(cx, cy - 0.30, 0.30, BLACK, 0.45)
        for s in (-1, 1):
            a.disc(cx + s * 0.16, cy - 0.06, 0.135, YELLOW, 0.85); a.disc(cx + s * 0.16, cy - 0.06, 0.10, DEEP, 0.85)
            a.line([(cx + s * 0.03, cy + 0.16), (cx + s * 0.18, cy + 0.20), (cx + s * 0.32, cy + 0.08)], 0.075, BLACK)
    else:
        a.rect(x, y, w, h, CREAM)
        _flower(a, cx, cy, min(w, h) * 0.46, (0.90, 0.20, 0.40), YELLOW)


@functools.lru_cache(maxsize=None)
def _lorry_art():
    W, H = 5.80, 1.62
    sides = []
    for kinds in (("river", "tiger", "star", "peacock", "flower"), ("flower", "peacock", "tiger", "star", "river")):
        a = Art(W, H, ORANGE)
        a.rect(0, 0, W, 0.44, DEEP); a.rect(0, 0.42, W, 0.05, YELLOW); a.rect(0, 0, W, 0.05, YELLOW)
        a.text("UNIVERSE PERMIT", W / 2, 0.235, W * 0.80, 0.29, YELLOW)
        _flower(a, 0.28, 0.235, 0.15, RED, WHITE); _flower(a, W - 0.28, 0.235, 0.15, RED, WHITE)
        for i, k in enumerate(kinds):
            w = W / 5
            a.rect(i * w + 0.09, 0.54, w - 0.18, 0.80, YELLOW)
            _panel(a, i * w + 0.13, 0.58, w - 0.26, 0.72, k)
        for i in range(29):
            a.poly([(i * 0.2, 1.42), (i * 0.2 + 0.2, 1.42), (i * 0.2 + 0.1, 1.58)], (YELLOW, BLUE, WHITE)[i % 3])
        a.dust(0.35, 0.4)
        sides.append(a.done())
    b = Art(2.46, H, BLUE)
    b.rect(0.05, 0.05, 2.36, H - 0.10, YELLOW); b.rect(0.11, 0.11, 2.24, H - 0.22, MAROON)
    b.text("HORN", 1.23, 0.45, 1.80, 0.56, YELLOW)
    b.text("PLEASE", 1.23, 1.12, 2.04, 0.60, WHITE)
    for x in (0.23, 2.23):
        _flower(b, x, 0.45, 0.13, ORANGE, WHITE)
    c = Art(1.85, 2.0, ORANGE)              # cab side, front edge on the right
    c.rect(0, 0.93, 1.85, 0.10, YELLOW); c.rect(0, 1.03, 1.85, 0.42, BLUE); c.rect(0, 1.45, 1.85, 0.06, YELLOW)
    c.rect(0.30, 0.16, 1.20, 0.72, YELLOW, 0.1); c.rect(0.36, 0.22, 1.08, 0.60, GLASS, 0.07)
    c.poly([(0.55, 0.80), (0.95, 0.24), (1.12, 0.24), (0.72, 0.80)], (0.30, 0.48, 0.54))
    _flower(c, 0.45, 1.24, 0.17, YELLOW, RED); c.line([(0.72, 1.14), (1.6, 1.14)], 0.05, CREAM); c.line([(0.72, 1.34), (1.6, 1.34)], 0.05, CREAM)
    c.disc(0.75, 2.02, 0.62, BLACK)
    c.dust(0.4, 0.5)
    f = Art(2.32, 2.0, ORANGE)
    f.rect(0.14, 0.12, 2.04, 0.74, YELLOW, 0.1); f.rect(0.20, 0.18, 0.93, 0.62, GLASS, 0.07); f.rect(1.19, 0.18, 0.93, 0.62, GLASS, 0.07)
    f.poly([(0.35, 0.78), (0.75, 0.20), (0.92, 0.20), (0.52, 0.78)], (0.30, 0.48, 0.54))
    f.poly([(1.45, 0.78), (1.85, 0.20), (1.95, 0.20), (1.55, 0.78)], (0.30, 0.48, 0.54))
    f.rect(0, 0.93, 2.32, 0.09, YELLOW); f.rect(0, 1.02, 2.32, 0.9, BLUE)
    f.rect(0.56, 1.08, 1.20, 0.62, YELLOW, 0.1); f.rect(0.62, 1.14, 1.08, 0.50, BLACK, 0.06)
    for k in range(5):
        f.rect(0.68 + k * 0.205, 1.16, 0.10, 0.46, CHROME)
    left = c.done()[:, ::-1]
    roof = Art(1.85, 2.32, ORANGE)
    roof.rect(0.1, 0.1, 1.65, 2.12, YELLOW); roof.rect(0.18, 0.18, 1.49, 1.96, BLUE)
    _flower(roof, 0.92, 1.16, 0.62, YELLOW, RED)
    crown = Art(2.44, 0.58, MAROON)
    crown.rect(0, 0, 2.44, 0.07, YELLOW); crown.rect(0, 0.51, 2.44, 0.07, YELLOW)
    crown.text("புயல்", 1.22, 0.29, 1.25, 0.40, YELLOW, language="tamil")
    for x in (0.28, 2.16):
        _flower(crown, x, 0.29, 0.17, ORANGE, WHITE)
    return sides, b.done(), c.done(), left, f.done(), roof.done(), crown.done()


def _sack(m, at, rng):
    """A gunny sack of something, stamped, with its corners tied into ears."""
    c = np.array((0.74, 0.62, 0.46), np.float32) * (0.80 + 0.32 * rng.random())
    ink = np.array(((0.70, 0.16, 0.12), (0.10, 0.34, 0.60), (0.12, 0.42, 0.28))[int(rng.integers(3))], np.float32)
    R = rz(26 * (rng.random() - 0.5)) @ rx(8 * (rng.random() - 0.5)) @ ry(12 * (rng.random() - 0.5))

    def cloth(q):
        band = (np.abs(np.abs(q[:, 0]) - 0.13) < 0.035) & (np.abs(q[:, 1]) < 0.30)
        return np.where(band[:, None], ink, c)
    m.box(at, (0.41, 0.37, 0.19), R, cloth, round=0.17)
    for y in (-1, 1):
        m.limb(vec(*at) + R @ vec(0.32, y * 0.27, 0.04), vec(*at) + R @ vec(0.43, y * 0.38, 0.12), 0.065, 0.04, tuple(c * 0.86), k=0.04)


def lorry():
    """A decorated goods lorry with a load of gunny sacks."""
    sides, back, cab_r, cab_l, front, roof, crown = _lorry_art()
    m, rng = Model(), np.random.default_rng(3)
    m.box((-0.2, 0, 0.86), (3.75, 0.50, 0.14), color=(0.36, 0.10, 0.10))
    half = (2.90, 1.23, 0.81)
    m.box((-1.05, 0, 1.87), half, color=skin(half, (0.50, 0.30, 0.18), right=sides[0], left=sides[1], back=back, front=_plain(ORANGE)), round=0.03)
    for i in range(6):
        x = -3.95 + i * 5.80 / 5
        for y in (-1, 1):
            m.box((x, y * 1.235, 1.62), (0.05, 0.045, 0.60), color=BLUE if i % 2 else RED, round=0.02)
    for y in (-1, 1):
        m.limb((-3.95, y * 1.20, 2.70), (1.85, y * 1.20, 2.70), 0.065, color=YELLOW)
    for x in (-3.93, 1.83):
        m.limb((x, -1.2, 2.70), (x, 1.2, 2.70), 0.065, color=YELLOW)
    # the load
    for i in range(7):
        for k in range(3):
            _sack(m, (-3.42 + i * 0.80, (k - 1) * 0.78, 2.76 + 0.05 * rng.random()), rng)
    for i in range(5):
        for k in range(2):
            _sack(m, (-2.95 + i * 0.88, (k - 0.5) * 0.86, 3.08 + 0.04 * rng.random()), rng)
    for x in (-2.9, -1.2, 0.5):
        m.limb((x, -1.22, 2.72), (x + 0.1, -0.5, 3.20), 0.035, color=CREAM); m.limb((x + 0.1, -0.5, 3.20), (x + 0.1, 0.5, 3.20), 0.035, color=CREAM)
        m.limb((x + 0.1, 0.5, 3.20), (x, 1.22, 2.72), 0.035, color=CREAM)
    # cab
    half = (0.925, 1.16, 1.0)
    m.box((2.935, 0, 1.72), half, color=skin(half, ORANGE, right=cab_r, left=cab_l, front=front, top=roof), round=0.14, spec=0.5)
    half = (0.10, 1.22, 0.29)
    m.box((3.72, 0, 2.98), half, ry(-14), skin(half, YELLOW, front=crown, back=_plain(BLUE)), round=0.03)
    for y in (-1, 1):
        m.box((3.35, y * 1.17, 2.86), (0.36, 0.04, 0.16), ry(12), ORANGE, round=0.03)
        m.limb((3.80, y * 1.05, 2.35), (4.0, y * 1.38, 2.35), 0.025, color=CHROME)
        m.box((4.0, y * 1.38, 2.18), (0.03, 0.10, 0.20), color=BLACK, round=0.02)
        lamp(m, (3.88, y * 0.86, 1.18), 0.16)
        lamp(m, (3.90, y * 0.98, 0.74), 0.07, (1.0, 0.55, 0.10))
    half = (0.07, 1.22, 0.14)
    m.box((3.93, 0, 0.74), half, color=stripes(YELLOW, BLACK, 0.22), round=0.03)
    plate(m, 4.01, 0, 0.74, "KZ 07 1995", w=0.80, h=0.20)
    tassels(m, [(3.95, y, 0.62) for y in (-0.95, -0.55, 0.55, 0.95)], 0.30)
    tassels(m, [(4.0, y, 2.0) for y in (-1.38, 1.38)], 0.34)
    # tail
    m.box((-3.92, 0, 0.80), (0.06, 1.18, 0.13), color=stripes(YELLOW, BLACK, 0.22), round=0.03)
    plate(m, -4.0, 0, 0.80, "KZ 07 1995", "back", 0.80, 0.20)
    for y in (-1, 1):
        lamp(m, (-3.97, y * 0.92, 0.82), 0.09, RED, ahead=-1)
    tassels(m, [(-3.95, y, 0.72) for y in (-1.05, -0.62, -0.2, 0.2, 0.62, 1.05)], 0.36)
    m.rod((0.15, 0.95, 0.80), (1.35, 0.95, 0.80), 0.24, (0.55, 0.58, 0.62), spec=0.6)
    m.box((0.6, -0.95, 0.80), (0.5, 0.2, 0.2), color=(0.10, 0.42, 0.46))
    for x in (2.75, -1.65, -2.80):
        m.rod((x, -0.9, 0.5), (x, 0.9, 0.5), 0.10, STEEL)
    m.limb((-2.8, 0, 0.55), (2.5, 0, 0.70), 0.07, color=(0.62, 0.64, 0.66))
    wheels = [Wheel(x, y * 1.04, 0.50, 0.34 if x > 0 else 0.42, YELLOW, RED) for x in (2.75, -1.65, -2.80) for y in (-1, 1)]
    sharp = [((-3.96, y, z), 0.42) for z in (2.22, 1.55) for y in (-0.65, 0, 0.65)]
    sharp += [((x, y * 1.23, 2.45), 0.3) for y in (-1, 1) for x in np.linspace(-3.2, 1.1, 8)] + [((3.85, 0, 2.98), 0.45)]
    return m, wheels, sharp


def _plain(c):
    return np.broadcast_to(np.array(c, np.float32), (2, 2, 3))


# -- auto --------------------------------------------------------------------
CANVAS, KHAKI = (0.14, 0.12, 0.20), (0.74, 0.55, 0.30)


@functools.lru_cache(maxsize=None)
def _auto_art():
    def side():
        a = Art(0.84, 0.64, YELLOW)
        a.rect(0, 0.33, 0.84, 0.31, GREEN); a.rect(0, 0.29, 0.84, 0.05, CREAM)
        a.disc(0.42, 0.68, 0.30, BLACK)
        a.poly([(0.46, 0.02), (0.30, 0.17), (0.40, 0.17), (0.33, 0.29), (0.54, 0.12), (0.43, 0.12), (0.52, 0.02)], RED)
        return a.done()
    back = Art(1.32, 0.64, YELLOW)
    back.rect(0, 0.36, 1.32, 0.28, GREEN); back.rect(0, 0.33, 1.32, 0.04, CREAM)
    back.text("NO BRAKE", 0.66, 0.17, 1.06, 0.25, RED)
    flap = Art(1.24, 0.74, CANVAS)
    flap.rect(0.30, 0.06, 0.64, 0.18, CREAM, 0.05); flap.rect(0.33, 0.09, 0.58, 0.12, GLASS, 0.04)
    flap.text("மாஸ்", 0.62, 0.49, 0.92, 0.40, YELLOW, language="tamil")
    nose = Art(1.0, 0.84, YELLOW)
    nose.rect(0, 0.56, 1.0, 0.28, GREEN); nose.rect(0, 0.52, 1.0, 0.05, CREAM)
    strip = Art(0.88, 0.17, RED)
    strip.text("மாஸ்", 0.44, 0.085, 0.42, 0.15, YELLOW, language="tamil")
    return side(), back.done(), flap.done(), nose.done(), strip.done()


def _khaki(pose):
    j, m = pose_joints(pose), Model()
    trousers(m, j, (0.46, 0.33, 0.20))
    torso(m, j, KHAKI)
    arms(m, j, SKINS[1], KHAKI)
    return m, [(head(m, j, SKINS[1], quiff=0.5), 0.17)]


RIDING = dict(leg_l=78, leg_r=78, knee_l=92, knee_r=92, open_l=16, open_r=16, arm_l=52, arm_r=52, elb_l=30, elb_r=30,
              out_l=12, out_r=12, lean=6)
SWAGGER = dict(leg_l=80, knee_l=90, open_l=16, leg_r=62, knee_r=66, open_r=26, arm_l=52, elb_l=24, out_l=12,
               arm_r=-14, out_r=66, tw_r=-55, elb_r=100, lean=-6, side=-14, turn=6, nod=-8, tilt=8)


def auto(anim="empty"):
    """Three wheels, a rolled-back canvas roof and no brakes. anim 'velu' and 'empty' change who is driving."""
    side, back, flap, nose, strip = _auto_art()
    hero = anim == "velu"
    end = -0.16 if hero else 0.52           # where the canvas stops
    m, sharp = Model(), [((-1.34, y, z), 0.3) for y in (-0.35, 0, 0.35) for z in (0.78, 1.28)] + [((0.62, 0, 1.6), 0.25)]
    m.box((-0.15, 0, 0.36), (1.0, 0.60, 0.06), color=GREEN)
    half = (0.42, 0.66, 0.32)
    m.box((-0.93, 0, 0.66), half, color=skin(half, YELLOW, right=side, left=side[:, ::-1], back=back), round=0.09, spec=0.5)
    half = (0.10, 0.50, 0.42)
    m.box((0.82, 0, 0.74), half, ry(-14), skin(half, YELLOW, front=nose), round=0.07, spec=0.5)
    m.blob((1.08, 0, 0.50), (0.32, 0.17, 0.15), color=YELLOW, k=0.05, spec=0.5)
    lamp(m, (0.98, 0, 0.86), 0.10)
    for y in (-1, 1):
        m.box((0.02, y * 0.61, 0.50), (0.52, 0.03, 0.13), color=GREEN, round=0.02)
        m.limb((-0.50, y * 0.62, 0.64), (0.55, y * 0.60, 0.64), 0.03, color=YELLOW)
        if not hero:
            m.limb((0.76, y * 0.47, 1.12), (0.54, y * 0.45, 1.66), 0.032, color=YELLOW)
        m.limb((-0.14, y * 0.62, 0.60), (-0.14, y * 0.61, 1.70), 0.032, color=YELLOW)
        m.limb((-1.30, y * 0.66, 1.63), (end, y * (0.66 if hero else 0.56), 1.63), 0.028, color=YELLOW)
        m.box((-1.02, y * 0.63, 1.32), (0.28, 0.03, 0.38), color=CANVAS, round=0.02)
        m.limb((-0.72, y * 0.63, 0.95), (-0.72, y * 0.62, 1.66), 0.034, color=YELLOW)
        lamp(m, (-1.36, y * 0.52, 0.50), 0.055, RED, ahead=-1)
    if not hero:                            # Velu does without a windscreen: it would hide him
        m.limb((0.54, -0.45, 1.67), (0.54, 0.45, 1.67), 0.034, color=YELLOW)
        half = (0.02, 0.44, 0.085)
        m.box((0.585, 0, 1.59), half, ry(-14), skin(half, RED, front=strip), round=0.01)
    long = (end + 1.32) / 2
    mid = end - long
    m.box((mid, 0, 1.70), (long, 0.67, 0.10), color=CANVAS, round=0.08, spec=0.4)
    m.blob((mid, 0, 1.73), (long * 0.94, 0.58, 0.10), color=CANVAS, k=0.05, spec=0.4)
    for x in (-0.98, -0.56, -0.14, 0.26):
        if x < end - 0.2:
            m.limb((x, -0.62, 1.79), (x, 0.62, 1.79), 0.024, color=(0.34, 0.28, 0.44))
    if hero:                                # the front half of the roof, rolled up out of his way
        m.limb((end, -0.60, 1.76), (end, 0.60, 1.76), 0.085, color=(0.24, 0.20, 0.32))
        for y in (-0.35, 0.35):
            m.ring((end, y, 1.76), 0.088, 0.018, rx(90), YELLOW)
    m.limb((-1.32, -0.62, 1.64), (-1.32, 0.62, 1.64), 0.028, color=YELLOW)
    half = (0.04, 0.63, 0.37)
    m.box((-1.29, 0, 1.33), half, color=skin(half, CANVAS, back=flap), round=0.02)
    m.box((-0.66, 0, 0.72), (0.26, 0.56, 0.08), color=(0.62, 0.10, 0.14), round=0.05)
    m.box((-0.92, 0, 1.08), (0.08, 0.56, 0.28), ry(-8), (0.62, 0.10, 0.14), round=0.05)
    m.box((0.20, 0, 0.52), (0.14, 0.24, 0.12), color=GREEN)
    m.box((0.20, 0, 0.66), (0.18, 0.28, 0.06), color=(0.62, 0.10, 0.14), round=0.04)
    m.limb((0.76, 0, 0.60), (0.64, 0, 1.03), 0.035, color=STEEL)
    m.limb((0.63, -0.32, 1.05), (0.63, 0.32, 1.05), 0.028, color=CHROME)
    m.blob((0.70, 0.55, 1.02), 0.075, color=BLACK, spec=0.8)
    m.cone((0.78, 0.56, 1.03), (1.02, 0.60, 1.04), 0.025, 0.085, color=(1.0, 0.74, 0.22), spec=1.0)
    for i in range(7):                      # marigolds across the front
        t = i / 6 * 2 - 1
        m.blob((0.86 - 0.06 * abs(t), t * 0.46, 1.02 + 0.12 * t * t), 0.065, color=(0.96, 0.40, 0.05))
    plate(m, -1.37, 0, 0.44, "MASS 1", "back", 0.56, 0.16)
    tassels(m, [(-1.32, y, 1.68) for y in (-0.66, 0.66)], 0.42)
    m.rod((-0.82, -0.55, 0.24), (-0.82, 0.55, 0.24), 0.06, STEEL)
    m.limb((1.08, 0, 0.24), (0.84, 0, 0.62), 0.05, color=STEEL)
    if hero:
        from bake.velu import BODY, RED as TOWEL, velu
        seat = (0.22, 0.12, 0.96)
        sharp += seated(m, velu, seat, SWAGGER, BODY)
        neck = vec(seat[0] - 0.06, seat[1] + 0.10, seat[2] + 0.62)
        pts = [neck + vec(*p) for p in ((0, 0, 0), (-0.24, 0.10, 0.22), (-0.58, 0.24, 0.30), (-0.92, 0.32, 0.22), (-1.24, 0.46, 0.38))]
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            m.cone(a, b, 0.078 + 0.014 * i, 0.092 + 0.014 * i, flat=0.35, axis=(0.1, 0.5, 1), color=TOWEL, k=0.03)
    elif anim != "empty":
        sharp += seated(m, _khaki, (0.14, 0, 0.78), RIDING)
    wheels = [Wheel(1.08, 0.001, 0.25, 0.15, CREAM, RED)] + [Wheel(-0.82, y * 0.61, 0.25, 0.17, CREAM, RED) for y in (-1, 1)]
    return m, wheels, sharp


# -- jeep --------------------------------------------------------------------
def _husk_face(a, x, y, r):
    """A Husk Boy at a window: half a coconut for a helmet."""
    a.disc(x, y, r, SKINS[1], 1.1)
    a.disc(x, y - r * 0.55, r * 1.18, (0.66, 0.42, 0.22), 0.85)
    a.rect(x - r * 1.1, y - r * 0.2, r * 2.2, r * 0.22, (0.30, 0.18, 0.10))
    for s in (-1, 1):
        a.disc(x + s * r * 0.4, y + r * 0.22, r * 0.2, WHITE)
    a.line([(x - r * 0.5, y + r * 0.62), (x + r * 0.5, y + r * 0.62)], r * 0.28, BLACK)
    a.rect(x - r * 1.5, y + r * 1.05, r * 3, r * 2, (0.36, 0.46, 0.20), r * 0.6)


@functools.lru_cache(maxsize=None)
def _jeep_art():
    brown = (0.42, 0.20, 0.08)

    def side(left):
        a = Art(4.40, 0.76, WHITE)
        a.rect(0, 0.18, 4.40, 0.24, brown); a.rect(0, 0.45, 4.40, 0.05, brown)
        for x in (1.28, 2.18, 3.02):
            a.rect(x, 0.02, 0.03, 0.60, (0.40, 0.46, 0.58))
        x = 2.56 if not left else 4.40 - 2.56
        for wx in (0.90, 3.58):
            a.disc(wx if not left else 4.40 - wx, 0.76, 0.46, BLACK)
        a.text("HUSK", 1.72 if not left else 2.68, 0.30, 0.84, 0.24, YELLOW)
        a.dust(0.4, 0.55)
        return a.done()

    def windows(left):
        a = Art(3.0, 0.66, WHITE)
        for i, (x, w) in enumerate(((0.10, 0.80), (0.98, 0.88), (1.94, 0.90))):
            x = 3.0 - x - w if left else x
            a.rect(x, 0.10, w, 0.44, GLASS, 0.06)
            a.poly([(x + 0.1, 0.54), (x + 0.32, 0.10), (x + 0.42, 0.10), (x + 0.2, 0.54)], (0.26, 0.42, 0.48))
            if i:
                _husk_face(a, x + w * 0.55, 0.36, 0.17)
        a.rect(0, 0.60, 3.0, 0.06, brown)
        return a.done()
    front = Art(1.84, 0.76, WHITE)
    front.rect(0.30, 0.10, 1.24, 0.34, BLACK, 0.06)
    for k in range(7):
        front.rect(0.38 + k * 0.165, 0.13, 0.07, 0.28, CHROME)
    front.rect(0, 0.52, 1.84, 0.24, (0.26, 0.24, 0.30))
    back = Art(1.84, 0.76, WHITE)
    back.rect(0, 0.18, 1.84, 0.24, brown)
    back.text("தேங்காய்", 0.58, 0.29, 1.04, 0.28, YELLOW, language="tamil")
    back.dust(0.4, 0.55)
    glass = Art(1.62, 0.62, WHITE)
    glass.rect(0.06, 0.05, 1.50, 0.52, GLASS, 0.08)
    glass.poly([(0.3, 0.56), (0.62, 0.06), (0.78, 0.06), (0.46, 0.56)], (0.26, 0.42, 0.48))
    _husk_face(glass, 0.44, 0.36, 0.19); _husk_face(glass, 1.18, 0.36, 0.19)
    rear = Art(1.68, 0.66, WHITE)
    rear.rect(0.14, 0.08, 1.40, 0.42, GLASS, 0.08)
    _husk_face(rear, 1.1, 0.32, 0.15)
    bonnet = Art(1.40, 1.32, WHITE)
    bonnet.rect(0, 0.42, 1.40, 0.48, brown)
    return side(False), side(True), windows(False), windows(True), front.done(), back.done(), glass.done(), rear.done(), bonnet.done()


def _husk_disc(r):
    """The gang's badge: a coconut with its three eyes."""
    def tex(q):
        c = np.broadcast_to(np.array((0.50, 0.30, 0.14), np.float32), (len(q), 3)).copy()
        y, z = q[:, 1] / r, q[:, 2] / r
        c[np.hypot(y, z) > 0.86] = (0.16, 0.12, 0.18)
        for ey, ez, er in ((-0.32, 0.24, 0.17), (0.32, 0.24, 0.17), (0, -0.28, 0.24)):
            c[np.hypot(y - ey, z - ez) < er] = (0.10, 0.06, 0.08)
        return c
    return tex


def _husk_boy(m, at, side, stick):
    """A Husk Boy sitting on the window sill, waving his stick. side is -1 (left) or 1; stick leans ahead (degrees)."""
    p, moss = vec(*at), (0.38, 0.52, 0.20)
    q = lambda x, y, z: p + vec(x, y * side, z)
    m.blob(q(0, 0.10, 0.16), (0.15, 0.15, 0.25), rx(-18 * side), moss)
    m.limb(q(-0.16, 0.17, 0.34), q(0.17, 0.17, 0.34), 0.075, color=moss, k=0.04)
    m.limb(q(0, 0.18, 0.36), q(0.01, 0.20, 0.46), 0.055, color=SKINS[1])
    m.blob(q(0.02, 0.22, 0.56), (0.125, 0.115, 0.13), color=SKINS[1])
    m.blob(q(0.0, 0.22, 0.64), (0.175, 0.165, 0.135), color=(0.52, 0.32, 0.15))
    m.limb(q(0.0, 0.22, 0.75), q(-0.05, 0.22, 0.86), 0.035, 0.015, (0.62, 0.44, 0.22))
    for y in (-0.05, 0.05):
        m.blob(q(0.135, 0.22 + y, 0.55), 0.026, color=WHITE)
    m.limb(q(0.11, 0.15, 0.49), q(0.11, 0.29, 0.49), 0.025, color=BLACK)
    hand = q(0.34, 0.30, 0.52)
    m.limb(q(0.17, 0.18, 0.34), hand, 0.055, 0.045, SKINS[1])
    m.blob(hand, 0.06, color=SKINS[1])
    tip = vec(math.sin(math.radians(stick)), 0.12 * side, math.cos(math.radians(stick)))
    m.limb(hand - tip * 0.22, hand + tip * 0.72, 0.034, 0.046, (0.70, 0.48, 0.24))
    m.limb(q(-0.16, 0.16, 0.33), q(-0.22, 0.02, 0.30), 0.055, 0.045, SKINS[1])


def jeep(crew=True):
    """The Husk Boys' white bruiser, with the town's coconuts on its roof."""
    side_r, side_l, win_r, win_l, front, back, glass, rear, bonnet = _jeep_art()
    m, rng = Model(), np.random.default_rng(8)
    m.box((0, 0, 0.44), (2.0, 0.62, 0.10), color=(0.20, 0.17, 0.24))
    half = (2.20, 0.92, 0.38)
    m.box((0, 0, 0.76), half, color=skin(half, WHITE, right=side_r, left=side_l, front=front, back=back), round=0.10, spec=0.5)
    half = (0.70, 0.66, 0.07)
    m.box((1.42, 0, 1.15), half, color=skin(half, WHITE, top=bonnet), round=0.05, k=0.03, spec=0.5)
    half = (1.50, 0.84, 0.33)
    m.box((-0.66, 0, 1.40), half, color=skin(half, WHITE, right=win_r, left=win_l, back=rear), round=0.09, spec=0.5)
    half = (0.05, 0.81, 0.31)
    m.box((0.90, 0, 1.38), half, ry(-20), skin(half, WHITE, front=glass), round=0.03, spec=0.8)
    for y in (-1, 1):
        lamp(m, (2.20, y * 0.72, 0.86), 0.13)
        lamp(m, (2.26, y * 0.30, 1.06), 0.10, (1.0, 0.85, 0.30))
        lamp(m, (-2.20, y * 0.80, 0.66), 0.07, RED, ahead=-1)
        m.limb((2.34, y * 0.55, 0.42), (2.34, y * 0.50, 1.04), 0.045, color=(0.42, 0.24, 0.12))
        m.limb((-2.0, y * 0.76, 1.84), (0.70, y * 0.76, 1.84), 0.035, color=STEEL)
        for x in (-1.9, -0.6, 0.6):
            m.limb((x, y * 0.76, 1.70), (x, y * 0.76, 1.84), 0.03, color=STEEL)
        m.box((0.78, y * 0.98, 1.22), (0.04, 0.08, 0.09), color=BLACK, round=0.02)
    for z in (0.62, 1.02):
        m.limb((2.34, -0.72, z), (2.34, 0.72, z), 0.05, color=(0.42, 0.24, 0.12))
    for x in (-2.0, 0.70):
        m.limb((x, -0.76, 1.84), (x, 0.76, 1.84), 0.035, color=STEEL)
    m.box((2.24, 0, 0.50), (0.08, 0.90, 0.09), color=STEEL, round=0.04)
    m.box((-2.24, 0, 0.50), (0.07, 0.90, 0.09), color=STEEL, round=0.04)
    for layer, (nx, ny, z) in enumerate(((8, 4, 1.86), (6, 3, 2.05), (3, 1, 2.20))):
        for i in range(nx):
            for k in range(ny):
                c = np.array(((0.50, 0.30, 0.14), (0.40, 0.23, 0.11), (0.42, 0.50, 0.16))[int(rng.choice(3, p=(0.5, 0.3, 0.2)))])
                p = (-0.66 + (i - (nx - 1) / 2) * 0.33 + 0.05 * rng.random(), (k - (ny - 1) / 2) * 0.36 + 0.05 * rng.random(), z + 0.03 * rng.random())
                m.blob(p, (0.19, 0.17, 0.17), rz(90 * rng.random()), tuple(c * (0.85 + 0.3 * rng.random())))
    r = 0.36                                # spare wheel cover
    m.box((-2.27, 0.42, 0.96), (r, r, r), color=_husk_disc(r), spec=0.4)
    d = m.prims[-1]
    d.kind, d.a, d.b, d.r, d.bound = "rod", vec(-2.19, 0.42, 0.96), vec(-2.36, 0.42, 0.96), (r, 0.04), r * 1.5
    if crew:
        _husk_boy(m, (0.28, 0.84, 1.24), 1, 25)
        _husk_boy(m, (-0.72, -0.84, 1.24), -1, -10)
    plate(m, 2.34, 0, 0.50, "HUSK 3", w=0.56, h=0.17)
    for x in (1.38, -1.30):
        m.rod((x, -0.8, 0.38), (x, 0.8, 0.38), 0.07, STEEL)
    wheels = [Wheel(x, y * 0.83, 0.39, 0.26, CHROME, (0.42, 0.24, 0.12)) for x in (1.38, -1.30) for y in (-1, 1)]
    return m, wheels, [((-0.48, y * 0.93, 0.84), 0.5) for y in (-1, 1)] + [((-2.2, -0.37, 0.84), 0.45), ((-2.3, 0.42, 0.96), 0.3)]


# -- sedan -------------------------------------------------------------------
SALOON = (0.24, 0.50, 0.66)


@functools.lru_cache(maxsize=None)
def _sedan_art():
    body, roof = SALOON, CREAM

    def side():
        a = Art(1.96, 0.72, roof)
        a.rect(0, 0.60, 1.96, 0.12, body)
        a.poly([(0.10, 0.58), (0.30, 0.20), (0.92, 0.17), (0.92, 0.58)], GLASS)
        a.poly([(1.02, 0.58), (1.02, 0.17), (1.55, 0.20), (1.86, 0.58)], GLASS)
        a.poly([(0.50, 0.58), (0.68, 0.19), (0.78, 0.19), (0.60, 0.58)], (0.30, 0.48, 0.54))
        a.poly([(1.28, 0.58), (1.42, 0.20), (1.50, 0.20), (1.36, 0.58)], (0.30, 0.48, 0.54))
        return a.done()

    def screen(curtain):
        a = Art(1.28, 0.72, roof)
        a.rect(0.10, 0.16, 1.08, 0.44, GLASS, 0.14)
        a.poly([(0.32, 0.60), (0.56, 0.16), (0.70, 0.16), (0.46, 0.60)], (0.30, 0.48, 0.54))
        if curtain:
            for k in range(7):
                a.rect(0.14 + k * 0.15, 0.17, 0.08, 0.20, (0.90, 0.42, 0.40), 0.03)
        return a.done()
    return side(), screen(False), screen(True)


def _jackfruit(q):
    bumps = np.sin(q[:, 0] * 48) * np.sin(np.arctan2(q[:, 2], q[:, 1]) * 9)
    return np.where((bumps > 0.2)[:, None], (0.66, 0.68, 0.16), (0.36, 0.46, 0.12)).astype(np.float32)


def sedan():
    """A rounded 1960s saloon, lovingly kept by somebody's uncle."""
    side, front, back = _sedan_art()
    m, body = Model(), SALOON
    m.box((0, 0, 0.36), (1.8, 0.55, 0.08), color=(0.20, 0.17, 0.24))
    m.box((0, 0, 0.62), (2.05, 0.74, 0.27), color=body, round=0.24, spec=0.8)
    m.cone((0.45, 0, 0.80), (1.72, 0, 0.72), 0.50, 0.34, flat=0.55, axis=(0, 0, 1), color=body, k=0.10, spec=0.8)
    m.blob((-1.42, 0, 0.76), (0.62, 0.62, 0.27), color=body, k=0.14, spec=0.8)
    for y in (-1, 1):
        m.limb((0.70, y * 0.62, 0.66), (1.80, y * 0.60, 0.68), 0.23, 0.17, body, k=0.09, spec=0.8)
        m.limb((-0.75, y * 0.62, 0.62), (-1.75, y * 0.58, 0.62), 0.24, 0.18, body, k=0.09, spec=0.8)
    half = (0.98, 0.64, 0.36)
    m.box((-0.24, 0, 1.14), half, color=skin(half, CREAM, right=side, left=side[:, ::-1], front=front, back=back), round=0.24, k=0.05, spec=0.9)
    for y in (-1, 1):
        lamp(m, (1.94, y * 0.58, 0.72), 0.12)
        lamp(m, (-1.93, y * 0.58, 0.66), 0.06, RED, ahead=-1)
        m.limb((-1.7, y * 0.80, 0.52), (1.7, y * 0.80, 0.52), 0.022, color=CHROME, spec=1.0)
        m.box((0.02, y * 0.815, 0.74), (0.08, 0.02, 0.02), color=CHROME, round=0.01)
        m.limb((1.15, y * 0.66, 0.90), (1.13, y * 0.72, 1.04), 0.02, color=CHROME)
        m.blob((1.12, y * 0.73, 1.06), (0.03, 0.06, 0.06), color=CHROME, spec=1.0)
    for y in (-0.42, 0.42):                 # roof rack: one jackfruit, one bedroll, both going to a wedding
        m.limb((-0.92, y, 1.55), (0.42, y, 1.55), 0.025, color=CHROME)
    for x in (-0.86, -0.28, 0.36):
        m.limb((x, -0.44, 1.54), (x, 0.44, 1.54), 0.025, color=CHROME)
    m.blob((-0.02, 0.04, 1.72), (0.40, 0.23, 0.21), rz(24), _jackfruit)
    m.limb((0.34, 0.20, 1.76), (0.46, 0.26, 1.82), 0.03, color=HUSK)
    m.limb((-0.66, -0.36, 1.68), (-0.66, 0.36, 1.68), 0.14, color=lambda q: np.where((np.floor(q[:, 1] * 9) % 2 == 0)[:, None], (0.80, 0.20, 0.32), (0.95, 0.74, 0.40)))
    for y in (-0.2, 0.2):
        m.ring((-0.66, y, 1.68), 0.142, 0.018, rx(90), CREAM)
    half = (0.05, 0.40, 0.15)
    grille = Art(0.80, 0.30, CHROME)
    for k in range(5):
        grille.rect(0.05, 0.035 + k * 0.052, 0.70, 0.026, BLACK)
    m.box((2.02, 0, 0.66), half, color=skin(half, CHROME, front=grille), round=0.04, spec=0.9)
    for x, s in ((2.10, 1), (-2.08, -1)):
        m.limb((x, -0.66, 0.42), (x, 0.66, 0.42), 0.065, color=CHROME, spec=1.2)
        for y in (-0.36, 0.36):
            m.limb((x + 0.03 * s, y, 0.36), (x + 0.03 * s, y, 0.56), 0.04, color=CHROME, spec=1.0)
    plate(m, 2.15, 0, 0.42, "KZ 1965", w=0.52, h=0.14)
    plate(m, -2.13, 0, 0.60, "KZ 1965", "back", 0.52, 0.14)
    m.limb((0.9, 0, 1.03), (1.62, 0, 0.94), 0.022, color=CHROME, spec=1.0)
    for x in (1.28, -1.24):
        m.rod((x, -0.65, 0.33), (x, 0.65, 0.33), 0.06, STEEL)
    wheels = [Wheel(x, y * 0.76, 0.33, 0.20, CHROME, CREAM) for x in (1.28, -1.24) for y in (-1, 1)]
    return m, wheels, []


# -- bus ---------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def _bus_art():
    L, H = 9.90, 2.46
    cream, red = CREAM, (0.78, 0.12, 0.08)

    def side(left):
        rng = np.random.default_rng(4 + left)
        a = Art(L, H, cream)
        a.rect(0, 1.36, L, H - 1.36, red); a.rect(0, 1.28, L, 0.09, YELLOW); a.rect(0, 0.30, L, 0.07, red)
        doors = (0.75, 6.55) if left else ()           # metres from the art's left edge (the front, on this side)
        for i in range(10):
            x = 0.35 + i * 0.95
            if any(abs(x + 0.4 - d - 0.45) < 0.75 for d in doors):
                continue
            a.rect(x, 0.46, 0.78, 0.74, GLASS, 0.05)
            if rng.random() < 0.8:
                c = ((0.90, 0.35, 0.30), (0.95, 0.75, 0.25), (0.25, 0.55, 0.75), (0.85, 0.85, 0.80), (0.45, 0.70, 0.35), (0.75, 0.35, 0.60))[int(rng.integers(6))]
                cx = x + 0.39 + 0.12 * (rng.random() - 0.5)
                a.disc(cx, 1.26, 0.25, c, 1.1); a.disc(cx, 0.80, 0.15, SKINS[int(rng.integers(4))], 1.15); a.disc(cx, 0.70, 0.165, (0.09, 0.07, 0.13), 0.75)
            for k in (0.68, 0.96):
                a.rect(x, k, 0.78, 0.03, CHROME)
        a.rect(0, 1.20, L, 0.09, cream); a.rect(0, 1.28, L, 0.09, YELLOW); a.rect(0, 1.37, L, H - 1.37, red)
        for d in doors:
            a.rect(d - 0.06, 0.40, 1.02, 2.0, YELLOW); a.rect(d, 0.46, 0.90, 1.94, (0.10, 0.08, 0.15))
            for k in range(3):
                a.rect(d, 1.75 + k * 0.24, 0.90, 0.06, STEEL)
        for wx in (1.90, 7.60):
            a.disc(wx if left else L - wx, H, 0.66, BLACK)
        mid = 4.55 if left else L / 2
        a.text("KUZHAMBUPURAM", mid, 1.72, 3.6 if left else 4.6, 0.42, YELLOW)
        a.dust(0.7, 0.55)
        return a.done()
    front = Art(2.44, H, cream)
    front.rect(0, 1.36, 2.44, 1.10, red); front.rect(0, 1.28, 2.44, 0.09, YELLOW)
    front.rect(0.14, 0.50, 1.04, 0.76, GLASS, 0.08); front.rect(1.26, 0.50, 1.04, 0.76, GLASS, 0.08)
    front.poly([(0.3, 1.24), (0.72, 0.52), (0.90, 0.52), (0.48, 1.24)], (0.30, 0.48, 0.54))
    front.poly([(1.5, 1.24), (1.92, 0.52), (2.04, 0.52), (1.62, 1.24)], (0.30, 0.48, 0.54))
    front.rect(0.62, 1.62, 1.20, 0.40, YELLOW, 0.08); front.rect(0.68, 1.67, 1.08, 0.30, BLACK, 0.05)
    for k in range(6):
        front.rect(0.74 + k * 0.17, 1.69, 0.07, 0.26, CHROME)
    board = Art(2.10, 0.44, (0.08, 0.07, 0.14))
    board.text("12G", 0.36, 0.22, 0.52, 0.30, (1.0, 0.55, 0.12))
    board.text("கடற்கரை", 1.34, 0.22, 1.36, 0.34, (1.0, 0.86, 0.25), language="tamil")
    back = Art(2.44, H, cream)
    back.rect(0, 1.20, 2.44, 1.26, red); back.rect(0, 1.12, 2.44, 0.09, YELLOW)
    back.rect(0.30, 0.34, 1.84, 0.62, GLASS, 0.1); back.poly([(0.6, 0.95), (0.95, 0.35), (1.15, 0.35), (0.8, 0.95)], (0.30, 0.48, 0.54))
    back.rect(0.06, 1.24, 2.32, 0.92, (0.30, 0.05, 0.10))
    back.text("WE STOP", 1.22, 1.46, 1.60, 0.36, YELLOW); back.text("SOMETIMES", 1.22, 1.92, 2.16, 0.40, WHITE)
    back.dust(0.5, 0.5)
    roof = Art(L, 2.44, cream)
    rng = np.random.default_rng(2)
    for i in range(12):
        roof.rect(0.4 + i * 0.82, 0.06, 0.07, 2.32, (0.70, 0.66, 0.60))
    for i in range(26):
        x, y = rng.random() * L, rng.random() * 2.4
        roof.disc(x, y, 0.12 + 0.25 * rng.random(), (0.74, 0.60, 0.46), 0.5)
    roof.rect(0, 0, L, 0.10, red); roof.rect(0, 2.34, L, 0.10, red)
    return side(False), side(True), front.done(), back.done(), board.done(), roof.done()


def _goat(m, x, y, z):
    """Travels free."""
    fur, dark, q = (0.86, 0.84, 0.80), (0.42, 0.26, 0.18), lambda a, b, c: (x + a, y + b, z + c)
    m.limb(q(-0.30, 0, 0.50), q(0.22, 0, 0.52), 0.20, 0.19, lambda p: np.where((p[:, 0] < 0.16)[:, None], dark, fur))
    for a in (-0.32, 0.24):
        for b in (-0.10, 0.10):
            m.limb(q(a, b, 0.40), q(a + 0.02, b, 0.03), 0.055, 0.04, dark if a < 0 else fur)
    m.limb(q(0.28, 0, 0.58), q(0.44, 0, 0.82), 0.12, 0.09, fur, k=0.05)
    m.limb(q(0.44, 0, 0.86), q(0.64, 0, 0.78), 0.095, 0.055, fur, k=0.03)
    m.limb(q(0.60, 0, 0.72), q(0.60, 0, 0.58), 0.035, 0.012, fur)
    for b in (-1, 1):
        m.limb(q(0.42, b * 0.05, 0.94), q(0.28, b * 0.09, 1.08), 0.032, 0.014, STEEL)
        m.limb(q(0.42, b * 0.08, 0.88), q(0.38, b * 0.20, 0.84), 0.04, 0.02, dark)
    m.limb(q(-0.48, 0, 0.58), q(-0.58, 0, 0.72), 0.04, 0.025, dark)
    m.ring(q(0.36, 0, 0.70), 0.115, 0.025, ry(35), RED)


def bus(crew=True):
    """The town bus: red and cream, full, and in no mood to stop."""
    side_r, side_l, front, back, board, roof = _bus_art()
    m, rng = Model(), np.random.default_rng(6)
    m.box((0, 0, 0.50), (4.7, 0.6, 0.10), color=(0.20, 0.17, 0.24))
    half = (4.95, 1.22, 1.23)
    m.box((0, 0, 1.72), half, color=skin(half, CREAM, right=side_r, left=side_l, front=front, back=back, top=roof), round=0.14, spec=0.5)
    half = (0.05, 1.05, 0.22)
    m.box((4.96, 0, 2.74), half, color=skin(half, BLACK, front=board), round=0.02, emit=0.35)
    for y in (-1, 1):
        lamp(m, (4.96, y * 0.90, 1.16), 0.15)
        lamp(m, (-4.96, y * 0.98, 0.95), 0.09, RED, ahead=-1)
        m.limb((4.9, y * 1.15, 2.45), (5.12, y * 1.38, 2.40), 0.025, color=CHROME)
        m.box((5.12, y * 1.38, 2.18), (0.03, 0.10, 0.20), color=BLACK, round=0.02)
        m.limb((-3.2, y * 0.95, 3.06), (1.8, y * 0.95, 3.06), 0.035, color=STEEL)
        for x in (-3.2, -1.5, 0.2, 1.8):
            m.limb((x, y * 0.95, 2.92), (x, y * 0.95, 3.06), 0.03, color=STEEL)
    m.box((4.98, 0, 0.62), (0.08, 1.20, 0.13), color=CHROME, round=0.05)
    m.box((-4.98, 0, 0.62), (0.07, 1.20, 0.12), color=CHROME, round=0.05)
    plate(m, 5.07, 0, 0.62, "KZ 12 G", w=0.8, h=0.19)
    plate(m, -5.06, 0, 0.62, "KZ 12 G", "back", 0.8, 0.19)
    # luggage, and one passenger who would not pay for a seat
    if crew:
        _goat(m, 2.9, 0.1, 2.93)
    tin, cane = (0.20, 0.48, 0.62), (0.86, 0.64, 0.30)
    for x, y, hx, hy, hz, c in ((-2.75, 0.42, 0.34, 0.42, 0.20, tin), (-2.75, -0.46, 0.30, 0.38, 0.16, RED), (-2.05, 0.10, 0.30, 0.62, 0.17, cane),
                                (-1.30, -0.46, 0.40, 0.36, 0.22, (0.52, 0.26, 0.48)), (-1.25, 0.44, 0.34, 0.40, 0.15, ORANGE), (0.62, 0.46, 0.38, 0.36, 0.20, GREEN),
                                (0.62, -0.42, 0.34, 0.40, 0.17, tin), (1.38, 0.05, 0.28, 0.66, 0.16, RED)):
        m.box((x, y, 2.94 + hz), (hx, hy, hz), rz(16 * (rng.random() - 0.5)), c, round=0.05)
        m.box((x, y, 2.945 + hz), (0.035, hy + 0.012, hz + 0.012), rz(0), CREAM, round=0.01)
    for y in (-0.62, -0.02, 0.58):          # bedrolls
        m.limb((-0.45, y - 0.22, 3.10), (-0.45, y + 0.22, 3.10), 0.17, color=(0.86, 0.42, 0.50) if y else (0.42, 0.62, 0.40))
    for k in range(3):                      # bananas for somebody's cousin
        for i in range(6):
            m.limb((0.05 + 0.10 * k, -0.5 + 0.16 * i, 3.00 + 0.09 * k), (-0.06 + 0.10 * k, -0.42 + 0.16 * i, 3.14 + 0.09 * k), 0.07, 0.045, (1.0, 0.78, 0.14) if (i + k) % 3 else (0.62, 0.70, 0.16))
    m.ring((-4.05, 0, 3.02), 0.36, 0.13, color=RUBBER)
    m.box((3.95, 0, 2.97), (0.30, 0.36, 0.06), color=(0.60, 0.62, 0.62), round=0.03)
    for y in (-0.92, -0.52):
        m.limb((-5.03, y, 0.9), (-5.03, y, 2.98), 0.03, color=STEEL)
    for x in (3.05, -2.65):
        m.rod((x, -1.0, 0.5), (x, 1.0, 0.5), 0.10, STEEL)
    m.limb((-2.65, 0, 0.55), (2.5, 0, 0.55), 0.07, color=(0.62, 0.64, 0.66))
    wheels = [Wheel(x, y * 1.06, 0.50, 0.38, CREAM, RED) for x in (3.05, -2.65) for y in (-1, 1)]
    sharp = [((x, y * 1.23, 1.24), 0.4) for y in (-1, 1) for x in np.linspace(-2.1, 2.1, 7)]
    sharp += [((5.0, y, 2.74), 0.4) for y in (-0.7, 0, 0.7)] + [((-4.96, y, z), 0.35) for y in (-0.7, 0, 0.7) for z in (1.5, 1.1)]
    return m, wheels, sharp


# -- wrecks ------------------------------------------------------------------
def _burnt(color, at, rot, shrink):
    """The same colour after the fire: scorched violet-brown, with bare rust and a little paint left."""
    base = color if callable(color) else (lambda q, c=np.array(color, np.float32): np.broadcast_to(c, (len(q), 3)))

    def tex(q):
        p = (q if rot is None else q @ rot.T) + at
        n = (np.sin(p[:, 0] * 1.9 + 1.7 * np.sin(p[:, 1] * 1.7)) + np.sin(p[:, 1] * 2.3 + p[:, 2] * 3.1)
             + 0.5 * np.sin(p[:, 0] * 5.1 + p[:, 2] * 5.0)) / 2.5
        paint = np.asarray(base(q / np.array((1, 1, shrink), np.float32)), np.float32) * 0.70
        soot, rust = np.array((0.21, 0.16, 0.27), np.float32), np.array((0.52, 0.25, 0.13), np.float32)
        a = np.clip((n + 0.22) * 3.0, 0, 1)[:, None]
        out = paint * (1 - a) + soot * a
        return np.where(((n > -0.34) & (n < -0.16))[:, None], rust, out)
    return tex


def crush(m, wheels, height):
    """Flatten a model into a burnt wreck on the same footprint."""
    rng, out = np.random.default_rng(11), Model()
    size = max(abs(float(p.a[0])) for p in m.prims)

    def sag(p):
        x, y, z = (float(v) for v in p)
        s = 0.60 + 0.14 * math.sin(x / size * 3.2 + 1.0) + 0.07 * math.sin(y * 2.4 + x)
        return vec(x * 0.97, y * 1.03 + 0.05 * math.sin(x * 2.0), max(0.06, z * s - 0.10 * height * max(0.0, 1 - abs(x / size + 0.1) * 1.6)))
    import copy
    for p in m.prims:
        q = copy.copy(p)
        if p.emit:
            q.emit = 0.0
        a, b = sag(p.a), sag(p.b)
        if p.kind in ("box", "blob"):
            f = 0.72
            q.r = (p.r[0], p.r[1], p.r[2] * f, *p.r[3:]) if p.kind == "box" else (p.r[0], p.r[1], p.r[2] * f)
            big = min(1.0, 0.9 / max(p.r[:2]))
            jolt = rz(9 * big * (rng.random() - 0.5)) @ ry((4 + 14 * big) * (rng.random() - 0.5)) @ rx((6 + 16 * big) * (rng.random() - 0.5))
            q.rot = jolt if p.rot is None else jolt @ p.rot
        else:
            f = 1.0
        q.a, q.b = a, b
        q.color, q.spec = _burnt(p.color, a, q.rot, f), p.spec * 0.3
        out.prims.append(q)
    for i, w in enumerate(wheels):
        y = math.copysign(1, w.y) if abs(w.y) > 0.01 else 0.0
        if i == 0:                          # one has come off and lies in the road
            wheel(out, w, 20, (w.x + w.r * 0.5, w.y + (y or 1) * w.r * 0.8, w.w / 2 + 0.03), rx(90 * (y or 1)))
        else:
            wheel(out, w, 40 * i, (w.x, w.y + y * 0.06, w.r * 0.86), rz(14 * (-1) ** i) @ rx(-y * (14 + 9 * (i % 3))))
    for k in range(5):                      # embers in the ribs
        x, y = (rng.random() * 1.5 - 0.75) * size, (rng.random() - 0.5) * 0.8
        out.blob((x, y, height * (0.40 + 0.12 * rng.random())), (0.10, 0.08, 0.05), color=(1.0, 0.42, 0.08), emit=0.9)
    return out


# -- posing ------------------------------------------------------------------
MAKERS = {"auto": auto, "lorry": lorry, "jeep": jeep, "sedan": sedan, "bus": bus}


def build(kind, anim, frame):
    """The model for one frame, as bake/sheet.py wants it."""
    who = {"wreck": "empty"}.get(anim, anim)
    m, wheels, sharp = MAKERS[kind](who) if kind == "auto" else MAKERS[kind](who in ("drive", "shadow")) if kind in ("jeep", "bus") else MAKERS[kind]()
    if anim == "wreck":
        return crush(m, wheels, SHEETS[kind].size[2]), []
    for w in wheels:
        wheel(m, w, spin=frame * 47)
    if anim != "flip":
        return m, sharp
    middle, t = vec(0, 0, SHEETS[kind].size[2] / 2), frame / 16 * 2 * math.pi
    R = rz(9 * math.sin(t)) @ ry(16 * math.sin(t + 0.6)) @ rx(math.degrees(t))
    return m.turned(R, middle), [(tuple(middle + R @ (vec(*p) - middle)), r) for p, r in sharp]


def main(args):
    for kind in args[:1] or MAKERS:
        sheet.bake(kind, functools.partial(build, kind), camera="vehicle", only=args[1:] or None)


if __name__ == "__main__":
    main(sys.argv[1:])
