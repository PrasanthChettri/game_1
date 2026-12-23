"""Inside Kesavan's coconut godown at dusk: the brawl's backdrop, and the dark clutter that slides past in front."""
from __future__ import annotations

import math

import numpy as np
import pygame

from bake import oil
from bake.sdf import Model, rx, ry, rz, unit, vec
from bake.sets_kit import (Eye, Set, ambient, bite, brush, edges, facing, grade, halo, lamp, planes, resize, rgb3, screen, shadows,
                           shafts, soften, stir)
from bake.stage import drawn
from mass.ui import font, sign_font

W, H = 2400, 720
FOCAL, EYE, HORIZON = 2200.0, (8.0, 14.67, 2.25), 236.0     # 150 px per metre at y=0, which lands on row 574
WALL = -16.0
SUN = unit((-0.62, -0.26, 0.74))
ROOF = 6.4                                                   # height of the holes
GATE = (0.2, 4.6, 3.7)                                       # x0, x1, height of the opening in the back wall
HUSK = ((0.46, 0.27, 0.15), (0.54, 0.33, 0.17), (0.38, 0.21, 0.13), (0.62, 0.40, 0.20))
GREEN = ((0.42, 0.52, 0.16), (0.55, 0.56, 0.18), (0.32, 0.46, 0.18), (0.68, 0.52, 0.18))
JUTE = (0.66, 0.50, 0.32)
# where the big gaps in the roof throw their light (a point it lands on, and the gap's radius), then the nail holes
GAPS = (((7.4, -10.9, 2.3), 1.05), ((16.2, -9.6, 2.0), 0.72), ((-3.4, -13.35, 2.8), 1.05), ((12.0, -8.7, 1.1), 0.42), ((21.6, -10.4, 1.4), 0.75),
        ((2.6, -7.4, 0.0), 0.36), ((10.6, -4.6, 0.0), 0.46), ((18.6, -4.4, 0.0), 0.52), ((-5.6, -5.4, 0.0), 0.28))
HOLES = tuple((x + SUN[0] / SUN[2] * (ROOF - z), y + SUN[1] / SUN[2] * (ROOF - z), r) for (x, y, z), r in GAPS) + (
    (0.6, -13.0, 0.16), (1.6, -12.0, 0.13), (6.6, -13.6, 0.15), (9.4, -13.0, 0.18), (14.6, -14.0, 0.17), (15.6, -13.0, 0.13), (-7.4, -13.0, 0.2))
BULBS = ((-3.45, -7.0, 3.05), (1.85, -7.0, 3.30), (6.95, -7.0, 3.12), (11.35, -7.0, 3.35), (17.6, -6.6, 3.20))


def camera(s=1.0):
    return Eye(EYE, (EYE[0], 0, EYE[2]), (int(W * s), int(H * s)), FOCAL * s, centre=(W / 2 * s, HORIZON * s))


# -- surfaces ------------------------------------------------------------------
def field(cell, seed, size=(512, 512)):
    """Noise sampled by metres: field(...)(u, v), wrapping."""
    n = oil.noise(size, cell, seed)
    return lambda u, v, k=40: n[(np.asarray(v) * k).astype(int) % size[0], (np.asarray(u) * k).astype(int) % size[1]]


def tin(seed, cool=(0.36, 0.50, 0.52), rust=(0.60, 0.28, 0.15), pitch=0.20):
    """Corrugated sheet: ribs, mismatched panels, rust running down from the nails."""
    big, fine = field(60, seed), field(9, seed + 1)
    tone = np.random.default_rng(seed).random((64, 8)).astype(np.float32)

    def tex(u, v):
        panel = tone[(u / 1.15).astype(int) % 64, (v / 1.9).astype(int) % 8]
        rib = 0.80 + 0.28 * np.sin(u / pitch * 2 * math.pi)
        r = np.clip((big(u, v, 24) - 0.46) * 3.2 + (fine(u * 5, v * 0.7) - 0.5) * 0.9 + (panel - 0.5) * 0.9, 0, 1)[:, None]
        base = rgb3(cool) * (0.75 + 0.45 * panel[:, None])
        seam = ((v % 1.9 < 0.06) | (u % 1.15 < 0.03))[:, None]
        out = (base * (1 - r) + rgb3(rust) * r) * rib[:, None]
        return np.where(seam, out * 0.55, out)
    return tex


def planks(color, seed=0, wide=0.16, across=False):
    fine = field(12, seed)
    tone = np.random.default_rng(seed).random(97).astype(np.float32)

    def tex(u, v):
        a, b = (u, v) if across else (v, u)
        k = (a / wide).astype(int)
        out = rgb3(color) * (0.72 + 0.4 * tone[k % 97] + 0.25 * (fine(b * 0.8, a * 7) - 0.5))[:, None]
        return np.where((a % wide < 0.018)[:, None], out * 0.35, out)
    return tex


def floor(x0, y1):
    """Trodden concrete with bare earth showing, long cracks, drifts of husk fibre at the back."""
    big, mid, fine = field(90, 3), field(30, 4), field(6, 5)

    def tex(u, v):
        x, y = u + x0, y1 - v
        n, m, f = big(u + 40, v + 40, 22), mid(u + 40, v + 40, 26), fine(u + 40, v + 40, 40)
        stone, earth = rgb3(0.60, 0.50, 0.47), rgb3(0.58, 0.36, 0.25)
        k = np.clip((n - 0.45) * 3 + (m - 0.5) * 0.8, 0, 1)[:, None]
        out = (stone * (1 - k) + earth * k) * (0.86 + 0.20 * m + 0.10 * f)[:, None]
        for wander, at in ((x + 0.9 * np.sin(y * 0.55) + 0.5 * m, 1.2), (y + 0.8 * np.sin(x * 0.4 + 2) + 0.6 * m, -3.3)):      # cracks
            gap = np.abs((wander - at + 3.7) % 7.4 - 3.7)
            out = out * (1 - 0.32 * np.clip(1 - gap / 0.05, 0, 1) * (n > 0.42))[:, None]
        drift = np.clip((-y - 6.6) / 3 + (m - 0.5) * 2.2, 0, 1)[:, None] * 0.8
        return out * (1 - drift) + rgb3(0.60, 0.37, 0.19) * (0.7 + 0.5 * f[:, None]) * drift
    return tex


def sky_card(w, h):
    """What the open gate shows: the sun going into the sea. Eye level is 0.567 of the way down."""
    def draw(s, p):
        sw, sh = s.get_size()
        stops = ((0, (196, 88, 84)), (0.34, (232, 120, 66)), (0.50, (255, 190, 88)), (0.565, (255, 222, 136)), (0.566, (178, 98, 92)),
                 (0.68, (226, 138, 84)), (0.79, (240, 176, 108)), (0.80, (150, 84, 74)), (1, (176, 98, 70)))
        for y in range(sh):
            t = y / sh
            for (a, ca), (b, cb) in zip(stops, stops[1:]):
                if a <= t <= b:
                    k = (t - a) / (b - a)
                    pygame.draw.line(s, tuple(int(ca[i] + (cb[i] - ca[i]) * k) for i in range(3)), (0, y), (sw, y))
        sun = sw * 0.335
        rng = np.random.default_rng(4)
        for _ in range(16):
            y = sh * (0.34 + 0.16 * rng.random())
            x, l = sw * rng.random() * 0.7, p * (0.6 + 1.4 * rng.random())
            pygame.draw.ellipse(s, (255, 206, 118) if rng.random() < 0.6 else (206, 100, 84), (x, y, l, 0.13 * p))
        pygame.draw.circle(s, (255, 248, 214), (sun, int(sh * 0.515)), int(0.52 * p))
        for _ in range(90):
            t = rng.random()
            x, l = sun + p * (0.3 + 0.7 * t) * rng.normal() * 0.7, p * (0.15 + 0.5 * rng.random())
            pygame.draw.line(s, (255, 240, 180), (x - l / 2, sh * (0.575 + 0.21 * t)), (x + l / 2, sh * (0.575 + 0.21 * t)), max(1, int((0.02 + 0.03 * t) * p)))
        dusk = (104, 48, 66)
        x, y = sw * 0.43, sh * 0.80
        pygame.draw.polygon(s, dusk, [(x - 1.25 * p, y - 0.55 * p), (x - 0.8 * p, y), (x + 0.7 * p, y), (x + 1.25 * p, y - 0.62 * p), (x + 0.6 * p, y - 0.28 * p), (x - 0.7 * p, y - 0.26 * p)])
        pygame.draw.line(s, dusk, (x, y - 0.2 * p), (x + 0.12 * p, y - 1.5 * p), int(0.07 * p))
        for x, lean, tall in ((0.215, 0.55, 0.52), (0.55, -0.6, 0.47)):
            base = np.array((sw * x, sh * 0.90))
            top = base + (lean * p, -tall * sh)
            pts = [base + (top - base) * t + (lean * p * -0.5 * t * (1 - t), 0) for t in np.linspace(0, 1, 9)]
            pygame.draw.lines(s, dusk, False, pts, max(2, int(0.14 * p)))
            for i in range(11):
                a = i / 11 * 2 * math.pi
                f = [top + (math.cos(a) * 1.15 * p * t, (-math.sin(a) * 0.55 * t + 0.80 * t * t) * p) for t in np.linspace(0, 1, 6)]
                for q, r in zip(f, f[1:]):
                    pygame.draw.line(s, dusk, q, r, max(2, int(0.13 * p)))
    return drawn(w, h, draw, 70)


def hoarding(w, h):
    """Kesavan as he sees himself, painted on a cloth banner."""
    def draw(s, p):
        W_, H_ = s.get_size()
        s.fill((22, 96, 92))
        for i in range(22):
            a = i / 22 * 2 * math.pi
            cx, cy = W_ * 0.34, H_ * 0.52
            if i % 2:
                pygame.draw.polygon(s, (48, 140, 112), [(cx, cy), (cx + math.cos(a) * 5 * p, cy + math.sin(a) * 5 * p),
                                                        (cx + math.cos(a + 0.286) * 5 * p, cy + math.sin(a + 0.286) * 5 * p)])
        q = lambda x, y: (W_ * 0.34 + x * p, H_ * 0.52 + y * p)
        shirt, skin, dark, lite = (246, 236, 214), (158, 86, 52), (40, 22, 34), (226, 140, 84)
        pygame.draw.ellipse(s, shirt, (*q(-1.15, 0.72), 2.3 * p, 1.5 * p))
        pygame.draw.polygon(s, skin, [q(-0.34, 0.6), q(0.34, 0.6), q(0.12, 1.3), q(-0.12, 1.3)])
        for x in (-0.74, 0.60):
            pygame.draw.ellipse(s, skin, (*q(x, -0.16), 0.18 * p, 0.38 * p))
        pygame.draw.ellipse(s, skin, (*q(-0.66, -0.98), 1.32 * p, 1.95 * p))
        pygame.draw.ellipse(s, lite, (*q(-0.56, -0.92), 0.62 * p, 1.1 * p))
        pygame.draw.ellipse(s, skin, (*q(-0.40, -0.80), 0.86 * p, 1.2 * p))
        for x in (-0.34, 0, 0.34):                                    # three tufts, like the eyes of a coconut
            for k in range(-3, 4):
                pygame.draw.line(s, dark, q(x + 0.02 * k, -0.90 + 0.45 * x * x), q(x * 1.25 + 0.055 * k, -1.14 + 0.7 * x * x + 0.025 * abs(k)), int(0.035 * p))
        for x in (-1, 1):
            pygame.draw.ellipse(s, dark, (*q(x * 0.29 - 0.23, -0.30), 0.46 * p, 0.32 * p))
            pygame.draw.line(s, (240, 200, 110), q(x * 0.29 - 0.10, -0.22), q(x * 0.29 + 0.04, -0.24), int(0.04 * p))
            pygame.draw.polygon(s, dark, [q(0, 0.26), q(x * 0.40, 0.20), q(x * 0.95, -0.06), q(x * 1.06, -0.24), q(x * 0.92, 0.22), q(x * 0.45, 0.46), q(0, 0.40)])
        pygame.draw.line(s, dark, q(-0.29, -0.2), q(0.29, -0.2), int(0.05 * p))
        pygame.draw.ellipse(s, lite, (*q(-0.13, -0.06), 0.26 * p, 0.30 * p))
        pygame.draw.arc(s, (246, 236, 214), (*q(-0.24, 0.28), 0.48 * p, 0.36 * p), math.pi, 2 * math.pi, int(0.07 * p))
        for k in range(3):
            pygame.draw.arc(s, (250, 200, 70), (*q(-0.5 - 0.1 * k, 0.45 + 0.05 * k), (1.0 + 0.2 * k) * p, (0.65 + 0.2 * k) * p), math.pi, 2 * math.pi, int(0.06 * p))
        put = lambda t, f, c, x, y: s.blit(f.render(t, True, c), (x * p, y * p))
        Y = (255, 214, 70)
        put("KESAVAN", font("poster", int(0.70 * p)), Y, 2.72, 0.16)
        put("COCONUT GODOWN", font("poster", int(0.355 * p)), (250, 236, 206), 2.73, 1.00)
        tamil = sign_font("tamil", int(0.46 * p))
        if tamil:
            put("தேங்காய்", tamil, Y, 2.72, 1.40)
        put("CHUTNEY PROHIBITED", font("poster", int(0.29 * p)), (250, 236, 206), 2.73, 2.42)
    return drawn(w, h, draw, 90)


def tailboard(w, h):
    """The back of a loved lorry: panels, borders, a lotus-pink sunset and the sacred words of the road."""
    def draw(s, p):
        W_, H_ = s.get_size()
        s.fill((206, 88, 30))
        B, Y, R, T = (30, 74, 140), (250, 200, 60), (190, 36, 40), (24, 128, 122)
        pygame.draw.rect(s, Y, (0, 0, W_, int(0.10 * p)))
        pygame.draw.rect(s, B, (0.10 * p, 0.16 * p, W_ - 0.2 * p, 0.52 * p))
        t = font("poster", int(0.44 * p)).render("HORN PLEASE", True, Y)
        s.blit(t, ((W_ - t.get_width()) / 2, 0.15 * p))
        for i in range(3):
            x, w_ = (0.10 + i * (w - 0.2) / 3) * p, ((w - 0.2) / 3 - 0.06) * p
            pygame.draw.rect(s, Y, (x, 0.78 * p, w_, 0.78 * p))
            pygame.draw.rect(s, (T, (226, 104, 96), T)[i], (x + 0.05 * p, 0.83 * p, w_ - 0.1 * p, 0.68 * p))
            c = (x + w_ / 2, 1.17 * p)
            if i == 1:
                pygame.draw.circle(s, Y, c, int(0.19 * p))
                pygame.draw.rect(s, B, (x + 0.05 * p, 1.22 * p, w_ - 0.1 * p, 0.29 * p))
            else:
                for k in range(8):
                    a = k * math.pi / 4
                    pygame.draw.circle(s, (250, 224, 190) if k % 2 else (240, 130, 120), (c[0] + math.cos(a) * 0.15 * p, c[1] + math.sin(a) * 0.15 * p), int(0.09 * p))
                pygame.draw.circle(s, Y, c, int(0.09 * p))
        n = int(w / 0.16)
        for i in range(n):
            pygame.draw.polygon(s, (R, Y, B)[i % 3], [(i * W_ / n, H_), ((i + 1) * W_ / n, H_), ((i + 0.5) * W_ / n, H_ - 0.2 * p)])
    return drawn(w, h, draw, 110)


# -- things ----------------------------------------------------------------------
def heap(cx, cy, tall, wide, deep, seed, size=0.185):
    """Coconuts lying on a cone-shaped pile. Returns centres and radii."""
    rng = np.random.default_rng(seed)
    step = size * 1.55
    gx, gy = np.meshgrid(np.arange(-wide, wide, step), np.arange(-deep, deep, step))
    x = (gx + (np.arange(gx.shape[0])[:, None] % 2) * step / 2 + rng.normal(0, step * 0.16, gx.shape)).ravel()
    y = (gy + rng.normal(0, step * 0.16, gy.shape)).ravel()
    r = np.hypot(x / wide, y / deep)
    ang = np.arctan2(y / deep, x / wide)
    lump = 0.86 + 0.14 * np.sin(ang * 3 + seed) + 0.08 * np.sin(ang * 7 + seed * 2)
    r = r / lump
    z = tall * np.clip(1 - r, 0, 1) ** 0.86
    ok = r < 1
    top = np.stack([cx + x, cy + y, z + size * 0.55], 1)[ok]
    under = np.stack([cx + x, cy + y, z - size * 0.9], 1)[ok & (z > size)]
    return np.concatenate([top, under]), size * rng.uniform(0.86, 1.14, len(top) + len(under))


def paint_nuts(n, palette, seed):
    rng = np.random.default_rng(seed)
    c = np.array(palette, np.float32)[rng.choice(len(palette), n)]
    return c * rng.uniform(0.8, 1.25, (n, 1)).astype(np.float32)


def weave(color):
    def tex(p):
        s = 0.86 + 0.10 * np.sin(p[:, 0] * 90) * np.sin(p[:, 2] * 90) + 0.10 * np.sin(p[:, 0] * 9 + p[:, 2] * 5)
        band = (np.abs(p[:, 0] - 0.06) < 0.035)[:, None]
        return np.where(band, rgb3(0.30, 0.42, 0.50), rgb3(color)) * s[:, None]
    return tex


def sack(seed, lying=True):
    """A full gunny sack, lying down (or standing with its neck tied)."""
    r = np.random.default_rng(seed)
    m, c = Model(), weave(np.array(JUTE) * r.uniform(0.8, 1.12))
    if lying:
        m.blob((0, 0, 0.19), (0.50, 0.30, 0.20), None, c)
        m.box((0, 0, 0.17), (0.40, 0.25, 0.15), None, c, k=0.08, round=0.12)
        for s in (-1, 1):
            m.blob((s * 0.47, 0.16, 0.13), 0.06, None, c, k=0.08)
            m.blob((s * 0.47, -0.16, 0.13), 0.06, None, c, k=0.08)
    else:
        m.blob((0, 0, 0.40), (0.33, 0.27, 0.43), None, c)
        m.box((0, 0, 0.26), (0.27, 0.21, 0.25), None, c, k=0.10, round=0.12)
        m.limb((0, 0, 0.78), (0.03, 0, 0.92), 0.085, 0.12, c, k=0.06)
        m.ring((0, 0, 0.82), 0.075, 0.022, None, (0.75, 0.62, 0.36))
    return m


def crate(w=0.8, h=0.5, d=0.6):
    m, c = Model(), (0.56, 0.38, 0.22)
    for i in range(3):
        m.box((0, d / 2, (i + 0.5) * h / 3), (w / 2, 0.018, h / 6.8), None, tuple(v * (0.85 + 0.12 * i) for v in c), round=0.008)
    for x in (-1, 1):
        m.box((x * (w / 2 - 0.05), d / 2 + 0.03, h / 2), (0.045, 0.02, h / 2), None, (0.44, 0.28, 0.17), round=0.008)
        m.box((x * w / 2, 0, h / 2), (0.018, d / 2, h / 2), None, (0.46, 0.30, 0.18), round=0.008)
    m.box((0, 0, h * 0.3), (w / 2 - 0.03, d / 2 - 0.03, h * 0.28), None, (0.22, 0.13, 0.12))
    return m


def balance():
    """The big beam scale. One pan holds a mountain, the other the weights that call it two kilos."""
    m, iron, brass = Model(), (0.24, 0.24, 0.32), (0.86, 0.60, 0.22)
    for a in (0, 120, 240):
        m.limb((0.62 * math.cos(math.radians(a + 90)), 0.45 * math.sin(math.radians(a + 90)), 0), (0, 0, 2.55), 0.045, 0.035, (0.42, 0.27, 0.17))
    m.limb((0, 0, 2.5), (0, 0, 2.2), 0.03, color=iron)
    tilt = 0.20
    L, R = vec(-0.95, 0, 2.2 - tilt), vec(0.95, 0, 2.2 + tilt)
    m.limb(L, R, 0.04, 0.04, iron)
    m.blob((0, 0, 2.2), 0.09, None, brass, k=0.02, spec=0.8)
    for end, tall in ((L, 1.35), (R, 1.35)):
        pan = end - vec(0, 0, tall)
        m.rod(pan, pan + vec(0, 0, 0.05), 0.42, brass, round=0.02, spec=0.9)
        for a in (90, 210, 330):
            m.limb(end, pan + vec(0.40 * math.cos(math.radians(a)), 0.40 * math.sin(math.radians(a)), 0.05), 0.011, color=(0.55, 0.45, 0.30))
    for i, (x, r) in enumerate(((-0.13, 0.13), (0.14, 0.10), (0.02, 0.07))):
        b = R - vec(-x, 0.1 * (i - 1), 1.30)
        m.rod(b, b + vec(0, 0, r * 1.7), r, iron, round=0.02, spec=0.6)
        m.ring(b + vec(0, 0, r * 1.9), r * 0.4, 0.015, rx(90), iron)
    return m, L - vec(0, 0, 1.30)


def shade_lamp(cord=1.6):
    """A bulb under an enamel shade; the origin is the bulb."""
    m = Model()
    m.limb((0, 0, 0.12), (0, 0, cord), 0.014, color=(0.10, 0.08, 0.14))
    m.tube((0, 0, 0.20), (0, 0, 0.04), 0.06, 0.24, color=(0.16, 0.42, 0.42), round=0.01, spec=0.5)
    m.blob((0, 0, 0.0), (0.065, 0.065, 0.085), None, (1.0, 0.93, 0.66), emit=1.0)
    return m


def rope(a, b, sag=0.0, r=0.03, color=(0.70, 0.54, 0.33)):
    m = Model()
    a, b = vec(*a), vec(*b)
    pts = [a + (b - a) * t - vec(0, 0, sag * 4 * t * (1 - t)) for t in np.linspace(0, 1, 9 if sag else 3)]
    tex = lambda p: rgb3(color) * (0.72 + 0.42 * (np.sin((p[:, 2] + p[:, 0] * 0.6 + p[:, 1] * 0.6) * 95) > 0))[:, None]
    for p, q in zip(pts, pts[1:]):
        m.limb(p, q, r, r, tex, k=0.0)
    return m


def coil(n=5):
    m = Model()
    tex = lambda p: rgb3(0.52, 0.36, 0.22) * (0.70 + 0.35 * (np.sin(np.arctan2(p[:, 1], p[:, 0]) * 40) > 0))[:, None]
    for i in range(n):
        m.ring((0.02 * math.sin(i * 2), 0.02 * math.cos(i * 3), 0.04 + 0.075 * i), 0.30 - 0.012 * i, 0.042, None, tex)
    return m


def hook():
    m, iron = Model(), (0.26, 0.26, 0.34)
    m.rod((0, -0.06, 0.32), (0, 0.06, 0.32), 0.17, (0.62, 0.20, 0.14), round=0.02)
    m.limb((0, 0, 0.16), (0, 0, 0.0), 0.035, color=iron)
    for i in range(7):
        a, b = math.radians(90 - i * 38), math.radians(90 - (i + 1) * 38)
        m.limb((0.12 * math.cos(a), 0, -0.12 + 0.12 * math.sin(a)), (0.12 * math.cos(b), 0, -0.12 + 0.12 * math.sin(b)), 0.036 - 0.003 * i, 0.033 - 0.003 * i, iron, spec=0.6)
    return m


def ladder(tall=3.6):
    m, c = Model(), (0.66, 0.46, 0.27)
    for x in (-0.24, 0.24):
        m.limb((x, 0, 0), (x * 0.8, 0, tall), 0.035, 0.028, c)
    for i in range(int(tall / 0.33)):
        m.limb((-0.24, 0, 0.3 + i * 0.33), (0.24, 0, 0.3 + i * 0.33), 0.022, color=c)
    return m


def lorry(st, x0, x1, y, tag):
    """The tail of a loaded lorry, backed in."""
    w = x1 - x0
    st.quad((x0, y, 1.05), (w, 0, 0), (0, 0, 1.75), tailboard(w, 1.75), tag, n=(0, 1, 0))
    for x in (x0, x1):
        st.quad((x, y, 1.05), (0, -5.5, 0), (0, 0, 1.75), planks((0.20, 0.42, 0.52), 8, 0.35), tag, n=(-1 if x == x0 else 1, 0, 0))
    m, iron = Model(), (0.17, 0.15, 0.22)
    m.box((w / 2, -0.25, 0.92), (w / 2 + 0.03, 0.30, 0.10), None, (0.20, 0.17, 0.24), round=0.02)
    for x in (0.0, w):
        m.limb((x, 0.02, 1.0), (x, 0.02, 3.05), 0.06, 0.06, (0.95, 0.72, 0.18))
        m.blob((x, 0.02, 3.12), 0.10, None, (0.86, 0.16, 0.12))
    for s in (0.36, w - 0.36):
        m.rod((s - 0.19, -0.9, 0.52), (s + 0.19, -0.9, 0.52), 0.52, iron, round=0.06)
        m.box((s, -0.05, 0.62), (0.30, 0.02, 0.24), None, (0.12, 0.10, 0.18), round=0.01)
        m.blob((s, 0.0, 0.90), (0.10, 0.05, 0.06), None, (1.0, 0.26, 0.14), emit=0.75)
    m.box((w / 2, 0.10, 0.62), (0.36, 0.015, 0.11), None, (0.95, 0.78, 0.24), round=0.01)
    m.limb((0.15, 0.05, 0.42), (w - 0.15, 0.05, 0.42), 0.05, 0.05, iron)
    for i in range(11):
        x = 0.12 + i * (w - 0.24) / 10
        m.limb((x, 0.05, 1.02), (x, 0.06, 0.84), 0.022, 0.035, ((0.90, 0.20, 0.15), (0.98, 0.75, 0.2), (0.12, 0.45, 0.45))[i % 3])
    st.model(m, (x0, y, 0), tag)
    c, r = heap((x0 + x1) / 2, y - 2.0, 1.15, w * 0.62, 2.5, 21)
    keep = (c[:, 0] > x0 + 0.1) & (c[:, 0] < x1 - 0.1) & (c[:, 1] < y - 0.1)
    c = c[keep] + vec(0, 0, 2.55)
    st.balls(c, r[keep], paint_nuts(len(c), GREEN[:3] + HUSK[:1], 22), tag, seed=22)


def scene():
    st = Set()
    wide = (-10.0, 26.0)
    st.quad((wide[0], 12, 0), (wide[1] - wide[0], 0, 0), (0, -(12 - WALL), 0), floor(wide[0], 12), 1, n=(0, 0, 1))
    wall = tin(5)
    top = 4.5
    shift = lambda tex, du: (lambda u, v: tex(u + du, v))
    st.quad((wide[0], WALL, 0), (GATE[0] - wide[0], 0, 0), (0, 0, top), wall, 2, n=(0, 1, 0))
    st.quad((GATE[1], WALL, 0), (wide[1] - GATE[1], 0, 0), (0, 0, top), shift(wall, GATE[1] + 10), 2, n=(0, 1, 0))
    st.quad((GATE[0], WALL, GATE[2]), (GATE[1] - GATE[0], 0, 0), (0, 0, top - GATE[2]), shift(wall, 5), 2, n=(0, 1, 0))
    st.quad((-3.5, WALL - 6, -1.0), (13, 0, 0), (0, 0, 7.5), sky_card(13, 7.5), 9, glow=1.0, n=(0, 1, 0))
    st.quad((GATE[1] - 0.6, WALL + 0.16, 0.05), (2.9, 0, 0), (0, 0, GATE[2]), tin(9, (0.52, 0.30, 0.20)), 3, n=(0, 1, 0))    # sliding door
    st.quad((wide[0], WALL, top), (wide[1] - wide[0], 0, 0), (0, 7, 2.6), tin(13, (0.24, 0.28, 0.36), (0.34, 0.18, 0.18), 0.26), 4, n=(0, 0.35, -0.94))
    wood = (0.40, 0.25, 0.19)
    for x in (-11.0, -5.6, -0.2, 5.2, 10.6, 16.0, 21.4, 26.8):                                 # posts, ties and rafters
        m = Model()
        m.box((0, 0, 2.6), (0.13, 0.13, 2.6), None, wood, round=0.03)
        m.limb((0, 0, 3.3), (1.0, 0, 4.25), 0.07, 0.07, wood)
        m.limb((0, 0, 3.3), (-1.0, 0, 4.25), 0.07, 0.07, wood)
        m.box((0, 0, 0.12), (0.24, 0.22, 0.14), None, (0.42, 0.38, 0.42), round=0.03)
        st.model(m, (x, -13.6, 0), 5)
    m = Model()
    m.box((8, 0, 4.32), (19, 0.12, 0.13), None, wood, round=0.02)
    st.model(m, (0, -13.6, 0), 5)
    m = Model()
    m.box((8, 0, 4.02), (19, 0.10, 0.12), None, (0.34, 0.21, 0.18), round=0.02)
    st.model(m, (0, -7.0, 0), 5)
    # coconuts
    for args, pal, tag in (((8.4, -12.6, 3.5, 4.3, 3.5, 1), HUSK, 10), ((21.6, -12.4, 3.0, 4.0, 3.2, 2), GREEN, 11),
                           ((-8.4, -12.2, 2.9, 3.4, 3.2, 3), HUSK, 12), ((13.5, -14.2, 1.9, 2.4, 1.6, 4), GREEN, 13)):
        c, r = heap(*args)
        st.balls(c, r, paint_nuts(len(c), pal, args[5]), tag, seed=args[5])
    rng = np.random.default_rng(12)
    c = np.stack([rng.uniform(-8, 24, 46), -7.75 - rng.random(46) ** 2 * 1.2, np.full(46, 0.14)], 1)      # strays
    c = c[(c[:, 0] < GATE[0] - 0.6) | (c[:, 0] > GATE[1])]
    st.balls(c, 0.145, paint_nuts(len(c), HUSK + GREEN[:1], 5), 14, seed=5)
    lorry(st, 14.7, 17.3, -9.6, 20)
    b, pan = balance()
    st.model(b, (12.0, -8.7, 0), 21)
    c = pan + np.array([(0, 0, 0.13), (0.2, 0.08, 0.13), (-0.2, 0.06, 0.13), (0.05, 0.22, 0.13), (0.1, 0.1, 0.36), (-0.1, 0.08, 0.36), (0, 0.08, 0.58)], np.float32)
    st.balls(c + vec(12.0, -8.7, 0), 0.145, paint_nuts(7, HUSK, 8), 21, seed=8)
    # sacks, crates, rope, ladder
    n = 0
    for x, y, rows in ((-3.0, -8.9, (3, 2, 1)), (18.9, -8.9, (3, 2, 1)), (6.0, -8.75, (2, 1))):
        for k, count in enumerate(rows):
            for i in range(count):
                n += 1
                st.model(sack(n), (x + (i + k * 0.5) * 0.93 + 0.05 * math.sin(n * 5), y - 0.05 * k, k * 0.35), 30, turn=8 * math.sin(n * 3))
    for x, y in ((0.05, -9.2), (21.9, -8.5), (4.9, -9.6)):
        n += 1
        st.model(sack(n, False), (x, y, 0), 30, turn=20 * math.sin(n))
    for x, y, z, t in ((-5.0, -8.6, 0, 6), (-4.95, -8.65, 0.52, -4), (13.55, -8.9, 0, 5), (23.4, -8.5, 0, 0), (23.3, -8.55, 0.52, 7)):
        st.model(crate(), (x, y, z), 31, turn=t)
        c = np.array([(x + dx, y + dy, z + 0.42) for dx in (-0.24, 0, 0.24) for dy in (-0.12, 0.14)], np.float32)
        st.balls(c, 0.125, paint_nuts(6, HUSK, 9), 31, seed=int(x * 7 + 80))
    st.model(coil(), (5.0, -8.4, 0), 32)
    st.model(coil(4), (18.2, -8.3, 0), 32)
    st.model(ladder(3.3).turned(rx(24)), (19.7, -9.3, 0.0), 33)
    # overhead
    for x, y, z in BULBS:
        st.model(shade_lamp(), (x, y, z), 40)
    for x, z in ((7.6, 2.95), (13.1, 3.0)):
        st.model(hook(), (x, -7.0, z), 41)
        st.model(rope((x, -7.0, z + 0.45), (x, -7.0, 5.4)), (0, 0, 0), 41)
    st.model(rope((13.1, -7.0, 3.4), (16.4, -7.0, 4.1), 0.5), (0, 0, 0), 41)
    st.model(rope((-4.4, -7.0, 4.0), (-1.9, -7.0, 4.0), 0.55), (0, 0, 0), 41)
    st.quad((-6.1, -13.35, 1.22), (5.4, 0, 0), (0, 0, 3.05), hoarding(5.4, 3.05), 42, n=(0, 1, 0))
    return st


def holes(P):
    """0..1: does the line from P to the sun pass through a hole in the roof?"""
    t = (ROOF - P[..., 2]) / SUN[2]
    x, y = P[..., 0] + SUN[0] * t, P[..., 1] + SUN[1] * t
    out = np.zeros(x.shape, np.float32)
    for hx, hy, r in HOLES:
        out = np.maximum(out, np.clip((r - np.hypot(x - hx, (y - hy) * 0.8)) / (0.12 + 0.05 * r) + 0.5, 0, 1))
    return out


def spill(P):
    """0..1: the low sun reaching in through the gate and along the floor."""
    t = np.maximum(P[..., 1] - WALL, 0)
    x, z = P[..., 0] - 0.10 * t, P[..., 2] + 0.16 * t
    soft = 0.10 + 0.085 * t
    return (np.clip((x - GATE[0]) / soft + 0.5, 0, 1) * np.clip((GATE[1] - 0.5 - x) / soft + 0.5, 0, 1) * np.clip((GATE[2] - z) / soft + 0.5, 0, 1)).astype(np.float32)


def light(st, g, s):
    """Dusk: orange through the gate and the roof, lamps coming on, violet and teal everywhere else."""
    h, w = g.z.shape
    x, y, z = g.pos[..., 0], g.pos[..., 1], g.pos[..., 2]
    ground = g.tag == 1
    g.alb = np.clip(stir(g.alb, 0.10, 70 * s, 3), 0.03, 1)
    rgb = ambient(g, (0.36, 0.37, 0.56), (0.11, 0.22, 0.38), (0.32, 0.12, 0.20))
    rgb += g.alb * (planes(facing(g, (-0.5, 0.55, 0.65), 0.1), 3) * g.ao * ~ground)[..., None] * rgb3(0.30, 0.27, 0.36)
    front = np.clip((y + 9.5) / 7, 0, 1) * ground                                    # keep the fighters' floor readable
    rgb += g.alb * rgb3(0.25, 0.20, 0.17) * front[..., None]
    sun = shadows(st, g, SUN, 45, skip=(4, 9)) * planes(facing(g, SUN, 0.1), 3) * holes(g.pos)
    calm = np.where(ground & (y > -7.5), 0.34, 1.0)
    rgb += g.alb * (sun * calm)[..., None] * rgb3(4.2, 2.15, 0.78)
    gate = ((GATE[0] + GATE[1]) / 2, WALL + 1.0, 1.9)
    low = unit((-0.10, -1.0, 0.16))
    rgb += g.alb * (shadows(st, g, low, 45, skip=(4, 9)) * spill(g.pos) * np.where(ground, 0.62, facing(g, low, 0.3)))[..., None] * rgb3(1.45, 0.88, 0.36)
    rgb += g.alb * planes(lamp(g, gate, 3.6, 0.35), 4, 0.5)[..., None] * rgb3(1.8, 0.78, 0.30)
    for b in BULBS:
        rgb += g.alb * lamp(g, (b[0], b[1], b[2] - 0.12), 2.6, 0.2)[..., None] * rgb3(1.35, 0.92, 0.40)
    rgb += g.alb * (lamp(g, (-3.4, -12.3, 4.3), 2.6, 0.5) * (g.tag == 42))[..., None] * rgb3(1.7, 1.12, 0.60)          # he lights his own face
    rgb += g.alb * (lamp(g, (15.6, -7.6, 3.6), 2.2, 0.4) * (g.tag == 20))[..., None] * rgb3(0.9, 0.62, 0.36)
    rim = np.clip(g.nor @ unit((-0.75, -0.35, 0.55)), 0, 1) * (1 - np.clip((g.nor * g.look).sum(axis=2), 0, 1)) ** 1.5
    rgb += (0.15 + g.alb) * rim[..., None] * rgb3(0.95, 0.45, 0.20) * 0.7 * (~ground)[..., None]
    far = np.clip((-y - 9) / 9, 0, 1)[..., None] * (0.34 - 0.24 * (g.tag == 42)[..., None])
    haze = rgb3(0.11, 0.18, 0.31) + rgb3(0.66, 0.27, 0.08) * np.exp(-((x - 2.6) / 4.5) ** 2)[..., None]
    rgb = rgb * (1 - far) + haze * far
    rgb = np.where(g.emit[..., None] > 0.5, g.alb * 1.05, rgb)
    line = edges(g)[..., None] * 0.42 * (g.tag != 9)[..., None]
    rgb = rgb * (1 - line) + rgb3(0.09, 0.055, 0.17) * line
    beam = shafts(g, holes, 17.0, 31.5, 48, smooth=2.5 * s)
    dust = 0.65 + 0.7 * oil.noise((h, w), 50 * s, 8)
    rgb = screen(rgb, np.clip(beam * 2.6 * dust * (1 - 0.6 * (g.tag == 42)), 0, 0.62)[..., None] * rgb3(1.0, 0.52, 0.22))
    p = g.cam.project(np.array([gate, *BULBS], np.float32))
    rgb = screen(rgb, halo((h, w), p[0, 0], p[0, 1], 230 * s, 1.8)[..., None] * rgb3(0.50, 0.22, 0.07))
    for q in p[1:]:
        rgb = screen(rgb, (halo((h, w), q[0], q[1], 26 * s, 1.5) * 0.75 + halo((h, w), q[0], q[1], 110 * s, 2) * 0.28)[..., None] * rgb3(1.0, 0.70, 0.30))
    Y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    rgb = rgb * (1 - 0.30 * np.clip(0.12 - Y, 0, 1) / 0.12) * (1 - 0.25 * np.clip(Y - 0.86, 0, 1) / 0.14)
    return grade(bite(rgb, 14 * s, 0.45), sat=1.04)


def godown(s=1.0, painted=True):
    st = scene()
    g = st.film(camera(s))
    rgb = light(st, g, s)
    if not painted:
        return rgb
    y = g.pos[..., 1]
    focus = np.where(g.tag == 1, 0.10, np.clip(1.15 - np.clip(-y - 9.5, 0, 9) / 9, 0.35, 1))
    focus[np.isin(g.tag, (42, 20))] = 1.0
    focus[g.tag == 9] = 0.45
    letters = 0.32 * np.isin(g.tag, (42, 20)).astype(np.float32)
    out = brush(rgb, oil.blur(focus.astype(np.float32), 2 * s), scale=s, seed=3)
    return out * (1 - letters[..., None]) + rgb * letters[..., None]


def near(s=1.0, painted=True):
    """The clutter in front: ropes and bulbs along the top, coconuts and crates along the bottom. Returns rgb, alpha."""
    w, h = int(2700 * s), int(720 * s)
    st = Set()
    from bake.sdf import View
    from bake.stage import Ortho
    scale = 230 * s
    cam = Ortho(View(270, 6), (w, h), scale, 0, h)                      # x in metres from the left edge, z up from the bottom
    rng = np.random.default_rng(31)
    wide, tall = w / scale, h / scale
    clumps = ((0.0, 1.5, 0.19), (3.1, 0.75, 0.13), (5.2, 1.2, 0.16), (8.6, 0.8, 0.13), (10.4, 1.2, 0.19), (11.7, 0.9, 0.18))
    c, r = [], []
    for x0, half, top in clumps:
        for x in np.arange(x0 - half, x0 + half, 0.16):
            z = top * (1 - ((x - x0) / half) ** 2)
            for k in range(3):
                c.append((x + rng.normal(0, 0.03), -0.2 * k, z - 0.12 - 0.13 * k))
                r.append(rng.uniform(0.12, 0.155))
    st.balls(np.array(c), np.array(r), paint_nuts(len(c), HUSK, 2), 1, seed=2)
    for x, t in ((4.1, 4), (7.35, -5)):
        st.model(crate(0.95, 0.34, 0.4), (x, 0, -0.15), 2, turn=t)
    st.model(sack(3), (6.45, 0, -0.20), 2)
    st.model(sack(4), (2.1, 0, -0.21), 2)
    m = Model()
    for a, b, sag in ((-0.2, 2.2, 0.20), (2.2, 5.3, 0.26), (5.3, 7.7, 0.16), (7.7, 12.0, 0.30)):
        m.merge(rope((a, 0, tall + 0.10), (b, 0, tall + 0.10), sag, 0.026))
    for x, drop in ((2.2, 0.36), (7.7, 0.30)):
        m.merge(rope((x, 0, tall - drop), (x, 0, tall + 0.3), 0, 0.03))
        m.blob((x, 0, tall - drop), 0.05, None, (0.7, 0.54, 0.33))
    st.model(m, (0, 0, 0), 3)
    bulbs = ((0.95, 0.30), (4.55, 0.27), (9.6, 0.32))
    for x, drop in bulbs:
        st.model(shade_lamp(0.8), (x, 0, tall - drop), 4)
    g = st.film(cam)
    rgb = ambient(g, (0.30, 0.26, 0.50), (0.16, 0.15, 0.30), (0.20, 0.10, 0.18))
    rim = np.clip(g.nor @ unit((-0.5, -0.45, 0.75)), 0, 1)
    rgb += (0.15 + g.alb) * planes(rim, 3)[..., None] * rgb3(0.62, 0.30, 0.16) * 0.8
    rgb = np.where(g.emit[..., None] > 0.5, rgb3(1.0, 0.86, 0.5), rgb)
    alpha = g.seen.astype(np.float32)
    rgb = grade(rgb, (0.05, 0.04, 0.10))
    out, a = oil.paint(rgb, alpha, strokes=(round(26 * s), round(13 * s), round(7 * s)), seed=5, fuss=0.2, accent=0.03, relief=0.2)
    soft = 2.6 * s                                                       # out of focus
    fat = oil.blur(a, soft)
    out = oil.blur(out * a[..., None], soft) / np.maximum(fat, 1e-3)[..., None]
    for x, drop in bulbs:
        q = cam.project(vec(x, 0, tall - drop))[0]
        glow = halo((h, w), q[0], q[1], 34 * s, 1.8) * np.clip(1 - np.hypot(*np.ogrid[-q[1]:h - q[1], -q[0]:w - q[0]]) / (150 * s), 0, 1)
        k = glow * 0.62
        out = (out * fat[..., None] * (1 - k[..., None]) + rgb3(1.0, 0.74, 0.34) * k[..., None]) / np.maximum(fat * (1 - k) + k, 1e-3)[..., None]
        fat = fat * (1 - k) + k
    return np.clip(out, 0, 1), np.clip(fat, 0, 1)
