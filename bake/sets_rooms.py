"""Two rooms, 1280x720 each: the FLASHBACK (rain indoors, one idli) and the TWIN (one bulb, too much batter)."""
from __future__ import annotations

import copy
import math

import numpy as np
import pygame

from bake import oil
from bake.dress import HAIR, arms, head, legs, torso, trousers
from bake.rig import AHEAD, Body, pose_joints
from bake.sdf import Model, rx, ry, rz, unit, vec
from bake.sets_godown import field, planks, sack
from bake.sets_kit import (Eye, Set, ambient, bite, brush, cube, edges, facing, grade, halo, lamp, rgb3, screen, soften, stir)
from bake.sets_reveal import ramp
from bake.stage import drawn

W, H = 1280, 720
SKIN = (0.62, 0.36, 0.21)


def scaled(model, f):
    """The same model, f times the size."""
    out = Model()
    for p in model.prims:
        q = copy.copy(p)
        q.a, q.b, q.k, q.bound = p.a * f, p.b * f, p.k * f, p.bound * f
        q.r = tuple(v if p.kind in ("cone", "tube") and i == 2 else v * f for i, v in enumerate(p.r))
        if callable(p.color):
            q.color = lambda P, c=p.color: c(P / f)
        out.prims.append(q)
    return out


def sit(j, z, knees=0.33, feet=0.30):
    """Fold a standing skeleton down on the floor, legs crossed, pelvis at height z."""
    move = vec(0, 0, z) - vec(0, 0, j.pelvis[2])
    for k, v in vars(j).items():
        if isinstance(v, np.ndarray) and v.shape == (3,) and not k.startswith("toe"):
            setattr(j, k, v + move)
    for s, y in (("l", -1), ("r", 1)):
        setattr(j, "kn_" + s, j.pelvis + vec(knees, y * 0.34, 0.03))
        setattr(j, "an_" + s, j.pelvis + vec(feet + 0.05 * (y > 0), -y * 0.10, -0.03))
        setattr(j, "toe_" + s, unit((0.35, -y, 0)))
    return j


def wall_of(color, stain, seed):
    big, mid, fine = field(70, seed), field(22, seed + 1), field(6, seed + 2)

    def tex(u, v):
        n, m, f = big(u + 9, v + 9, 40), mid(u + 9, v + 9, 50), fine(u + 9, v + 9, 70)
        run = np.clip((mid(u * 3 + 5, v * 0.25 + 5, 60) - 0.52) * 4, 0, 1) * np.clip(v / 2.6, 0, 1)
        k = np.clip(np.clip(0.9 - v / 0.9, 0, 1) + run * 0.7 + (n - 0.6) * 1.4, 0, 1)[:, None] * 0.75
        return (rgb3(color) * (1 - k) + rgb3(stain) * k) * (0.80 + 0.28 * m + 0.10 * f)[:, None]
    return tex


# -- the flashback ---------------------------------------------------------------
SEPIA = ((0.0, (0.085, 0.040, 0.085)), (0.18, (0.21, 0.095, 0.125)), (0.42, (0.52, 0.27, 0.22)), (0.68, (0.84, 0.56, 0.37)), (1.0, (1.0, 0.90, 0.68)))
ROSE = ((0.0, (0.10, 0.045, 0.11)), (0.25, (0.32, 0.17, 0.25)), (0.55, (0.72, 0.45, 0.48)), (1.0, (1.0, 0.84, 0.80)))
LANTERN = (0.10, -0.42, 0.27)
LEAKS = ((-1.62, 0.55, 0.34), (1.72, 0.10, 0.30), (0.62, -1.25, 0.26), (-0.42, -1.55, 0.24), (1.35, 1.05, 0.20))      # x, y, size of the pot


def amma():
    j = sit(pose_joints(dict(lean=20, nod=20, turn=8, twist=-6, arm_r=62, out_r=10, elb_r=26, arm_l=38, out_l=14, elb_l=58), Body(shoulder_w=0.20)), 0.17)
    m, sari, dark = Model(), (0.80, 0.42, 0.40), (0.52, 0.20, 0.24)
    edge = lambda p: np.where((np.abs(p[:, 2]) < 0.03)[:, None], rgb3(0.95, 0.75, 0.42), rgb3(sari))
    m.blob(j.pelvis + vec(0.12, 0, -0.03), (0.46, 0.50, 0.17), None, sari, k=0.0)
    m.blob(j.pelvis + vec(-0.02, 0, 0.06), (0.26, 0.29, 0.22), None, sari, k=0.10)
    for s in ("l", "r"):
        m.limb(getattr(j, "hip_" + s), getattr(j, "kn_" + s) + vec(0, 0, 0.02), 0.13, 0.105, sari, k=0.08)
    for i in range(7):                                                                   # folds of cotton on the floor
        a = -1.9 + i * 0.62
        m.limb(j.pelvis + vec(0.02, 0, 0.10), j.pelvis + vec(0.12 + 0.50 * math.cos(a), 0.54 * math.sin(a), -0.14), 0.035, 0.045, sari if i % 2 else dark, k=0.06)
    torso(m, j, sari, wide=0.86)
    arms(m, j, SKIN, dark, sleeve=0.50, thick=0.80, bangle=(0.95, 0.72, 0.30))
    R = j.Rt
    m.cone(j.throat + R @ vec(-0.03, -0.15, 0.03), j.pelvis + R @ vec(-0.16, 0.10, 0.06), 0.085, 0.13, flat=0.42, axis=R @ AHEAD, color=sari, k=0.05)          # the end of the sari over her shoulder
    m.cone(j.throat + R @ vec(-0.10, -0.14, 0.02), j.pelvis + R @ vec(-0.25, -0.17, -0.10), 0.07, 0.12, flat=0.36, axis=R @ AHEAD, color=edge, k=0.02)
    head(m, j, SKIN, quiff=0, moustache=0, size=1.16)
    q = lambda x, y, z: j.head + j.Rh @ vec(x, y, z)
    m.blob(q(-0.155, 0, 0.0), (0.085, 0.10, 0.09), j.Rh, (0.16, 0.11, 0.16), k=0.02, spec=0.4)
    m.limb(q(-0.05, 0, 0.15), q(-0.14, 0, 0.06), 0.03, 0.03, (0.42, 0.36, 0.40), k=0.03)                                                         # grey coming
    for i in range(9):
        a = i / 9 * 2 * math.pi
        m.blob(q(-0.115, 0.098 * math.cos(a), 0.09 * math.sin(a)), 0.024, None, (1.0, 0.95, 0.84))
    return m


def boy():
    j = sit(pose_joints(dict(lean=8, nod=-16, turn=-6, arm_l=30, out_l=16, elb_l=62, arm_r=34, out_r=16, elb_r=60), Body(shoulder_w=0.19, spine=0.27, chest=0.20)), 0.15)
    m = Model()
    legs(m, j, SKIN, thick=0.86, sandal=SKIN)
    m.blob(j.pelvis + vec(0.02, 0, 0.0), (0.20, 0.22, 0.15), None, (0.40, 0.30, 0.34))
    for s in ("l", "r"):
        m.limb(getattr(j, "hip_" + s), getattr(j, "hip_" + s) * 0.45 + getattr(j, "kn_" + s) * 0.55, 0.125, 0.12, (0.40, 0.30, 0.34), k=0.06)
    torso(m, j, (0.92, 0.82, 0.64), wide=0.88, belly=0.02)
    arms(m, j, SKIN, (0.92, 0.82, 0.64), sleeve=0.68, thick=0.80)
    head(m, j, SKIN, quiff=0.75, moustache=0, size=1.72, neck=0.7)
    return scaled(m, 0.66)


def pot(r, clay=True):
    m, c = Model(), (0.62, 0.32, 0.22) if clay else (0.62, 0.62, 0.68)
    m.blob((0, 0, r * 0.80), (r, r, r * 0.80), None, c, spec=0.3 if clay else 1.4)
    m.tube((0, 0, r * 1.40), (0, 0, r * 1.72), r * 0.60, r * 0.72, color=c, k=0.03, round=0.012)
    m.rod((0, 0, r * 1.68), (0, 0, r * 1.75), r * 0.58, (0.20, 0.12, 0.17), round=0.004)
    return m


def lantern():
    m, iron = Model(), (0.36, 0.22, 0.20)
    m.rod((0, 0, 0), (0, 0, 0.09), 0.095, iron, round=0.02, spec=0.6)
    m.blob((0, 0, 0.20), (0.068, 0.068, 0.095), None, (1.0, 0.86, 0.52), emit=1.0)
    m.rod((0, 0, 0.29), (0, 0, 0.34), 0.055, iron, round=0.02)
    m.tube((0, 0, 0.33), (0, 0, 0.40), 0.05, 0.03, color=iron)
    for s in (-1, 1):
        m.limb((s * 0.095, 0, 0.05), (s * 0.095, 0, 0.32), 0.010, color=iron)
    pts = [vec(0.095 * math.cos(a), 0, 0.33 + 0.16 * math.sin(a)) for a in np.linspace(0, math.pi, 7)]
    for p, q in zip(pts, pts[1:]):
        m.limb(p, q, 0.007, color=iron)
    return m


def door_card(w, h):
    """Rain at dusk, banana leaves, a wet yard."""
    def draw(s, p):
        W_, H_ = s.get_size()
        for y in range(H_):
            t = y / H_
            c = [a + (b - a) * t for a, b in zip((206, 158, 172), (238, 196, 184))] if t < 0.62 else (150, 104, 118)
            pygame.draw.line(s, tuple(int(v) for v in c), (0, y), (W_, y))
        for x, y, a, l in ((0.10, 0.62, -70, 1.3), (0.18, 0.62, -100, 1.5), (0.05, 0.62, -40, 1.1), (0.30, 0.64, -115, 1.0), (0.92, 0.6, -120, 1.2), (0.98, 0.6, -85, 1.4)):
            d = (math.cos(math.radians(a)) * l * p, math.sin(math.radians(a)) * l * p)
            n = (-d[1] * 0.13, d[0] * 0.13)
            b = (x * W_, y * H_)
            pygame.draw.polygon(s, (128, 78, 96), [b, (b[0] + d[0] * 0.5 + n[0], b[1] + d[1] * 0.5 + n[1]), (b[0] + d[0], b[1] + d[1] + 0.2 * p), (b[0] + d[0] * 0.5 - n[0], b[1] + d[1] * 0.5 - n[1])])
    return drawn(w, h, draw, 90)


def flashback(s=1.0, painted=True):
    w, h = int(W * s), int(H * s)
    cam = Eye((0.10, 5.2, 1.30), (0.10, 0, 1.30), (w, h), 1480 * s, centre=(W / 2 * s, 232 * s))
    st = Set()
    big, mid = field(80, 61), field(20, 62)

    def floor(u, v):
        n, m = big(u + 9, v + 9, 30), mid(u + 9, v + 9, 44)
        return rgb3(0.56, 0.33, 0.27) * (0.78 + 0.26 * m + 0.18 * n)[:, None]
    st.quad((-6, 4.6, 0), (12, 0, 0), (0, -7.0, 0), floor, 1, n=(0, 0, 1))
    mud, back = wall_of((0.70, 0.50, 0.42), (0.40, 0.25, 0.26), 71), -2.4
    door = (-2.30, -1.20, 2.02)
    st.quad((-6, back, 0), (door[0] + 6, 0, 0), (0, 0, 3), mud, 2, n=(0, 1, 0))
    st.quad((door[1], back, 0), (6 - door[1], 0, 0), (0, 0, 3), lambda u, v: mud(u + 4, v), 2, n=(0, 1, 0))
    st.quad((door[0], back, door[2]), (door[1] - door[0], 0, 0), (0, 0, 1), mud, 2, n=(0, 1, 0))
    st.quad((-4.0, back - 1.6, -0.3), (4.4, 0, 0), (0, 0, 3.4), door_card(4.4, 3.4), 9, glow=1.0, n=(0, 1, 0))
    frame = Model()
    for x in door[:2]:
        frame.box((x, 0.03, 1.0), (0.055, 0.07, 1.02), None, (0.36, 0.20, 0.18), round=0.01)
    frame.box((sum(door[:2]) / 2, 0.03, door[2]), (0.66, 0.08, 0.06), None, (0.36, 0.20, 0.18), round=0.01)
    st.model(frame, (0, back, 0), 3)
    slope = unit((0, 0.42, 1))
    fine = field(9, 65)

    def tiles(u, v):                                                                       # half-round clay tiles, from below, with gaps
        row = (v / 0.30).astype(int)
        c = rgb3(0.44, 0.23, 0.20) * (0.62 + 0.42 * np.abs(np.sin(u / 0.20 * math.pi)) + 0.35 * (fine(u, v, 30) - 0.5))[:, None]
        return np.where((v % 0.30 < 0.04)[:, None], c * 0.35, c) * (0.9 + 0.1 * (row % 2))[:, None]
    st.quad((-6, back - 0.02, 2.45), (12, 0, 0), (0, 5.5, 5.5 * 0.42), tiles, 4, n=-slope)
    wood = (0.34, 0.19, 0.17)
    rafters = Model()
    for x in np.arange(-3.4, 3.8, 0.85):
        rafters.limb((x, back, 2.40), (x, back + 4.0, 2.40 + 4.0 * 0.42), 0.045, 0.05, wood)
    rafters.limb((-5, back + 0.9, 2.70), (5, back + 0.9, 2.70), 0.065, 0.065, wood)
    st.model(rafters, (0, 0, 0), 4)
    # a shelf, a hanging cloth, a trunk: all they have
    shelf = Model()
    shelf.box((0, 0.13, 0), (0.62, 0.14, 0.02), None, wood, round=0.008)
    for i, (x, r) in enumerate(((-0.45, 0.10), (-0.18, 0.075), (0.05, 0.085))):
        shelf.merge(pot(r, i != 1), (x, 0.13, 0.02))
    st.model(shelf, (1.45, back, 1.45), 5)
    cloth = Model()
    cloth.limb((-0.62, 0, 0.02), (0.62, 0, 0.0), 0.010, color=(0.5, 0.36, 0.3))
    cloth.tube((-0.22, 0, 0.02), (-0.24, 0, -0.62), 0.19, 0.22, flat=0.16, axis=(0, 1, 0), color=(0.82, 0.62, 0.52), round=0.01)
    cloth.tube((0.26, 0, 0.02), (0.27, 0, -0.46), 0.15, 0.16, flat=0.18, axis=(0, 1, 0), color=(0.62, 0.36, 0.38), round=0.01)
    st.model(cloth, (0.05, back + 0.12, 1.92), 5)
    trunk = Model()
    trunk.box((0, 0, 0.23), (0.48, 0.27, 0.23), None, (0.42, 0.28, 0.30), round=0.03)
    trunk.box((0, 0, 0.33), (0.49, 0.28, 0.012), None, (0.26, 0.15, 0.18), round=0.005)
    trunk.box((0, 0.28, 0.30), (0.05, 0.015, 0.06), None, (0.9, 0.66, 0.32), round=0.005)
    st.model(trunk, (2.15, back + 0.42, 0), 5, turn=-4)
    # them
    st.model(amma(), (-0.92, 0.05, 0), 20, turn=-26)
    st.model(boy(), (0.98, 0.0, 0), 21, turn=166)
    st.model(lantern(), (LANTERN[0], LANTERN[1], 0), 22)
    plate = Model()
    plate.rod((0, 0, 0), (0, 0, 0.018), 0.20, (0.80, 0.58, 0.32), round=0.008, spec=0.8)
    plate.ring((0, 0, 0.022), 0.195, 0.014, None, (0.92, 0.70, 0.40), spec=0.8)
    plate.blob((0, 0, 0.045), (0.092, 0.092, 0.036), None, (1.0, 0.97, 0.90))
    plate.tube((0.34, -0.02, 0), (0.34, -0.02, 0.055), 0.035, 0.050, color=(0.74, 0.70, 0.72), spec=1.0)
    st.model(plate, (0.12, 0.22, 0.0), 23)
    for i, (x, y, r) in enumerate(LEAKS):
        st.model(pot(r * 0.72, i not in (1, 4)), (x, y, 0), 24)
    g = st.film(cam)
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    g.alb = np.clip(stir(g.alb, 0.06, 70 * s, 3), 0.03, 1)
    rgb = ambient(g, (0.22, 0.17, 0.27), (0.17, 0.13, 0.22), (0.24, 0.12, 0.13), 0.72)
    warm = lamp(g, LANTERN, 1.25, 0.12) * cube(st, g, LANTERN, skip=(22, 4, 9), soft=2.2)
    rgb += g.alb * warm[..., None] * rgb3(3.5, 2.25, 1.15)
    rgb += g.alb * (g.tag == 23)[..., None] * rgb3(0.62, 0.42, 0.24)                                    # the idli must be seen
    day = ((door[0] + door[1]) / 2, back - 0.5, 1.45)
    cold = lamp(g, day, 1.9, 0.10) * (g.pos[..., 1] > back + 0.02)
    rgb += g.alb * cold[..., None] * rgb3(0.72, 0.62, 0.90)
    away = 1 - np.clip((g.nor * g.look).sum(axis=2), 0, 1)
    rim = np.clip(g.nor @ unit((-0.55, -0.75, 0.35)), 0, 1) * away ** 1.4 * np.isin(g.tag, (20, 21, 24, 5))
    rgb += (0.2 + g.alb) * rim[..., None] * rgb3(0.62, 0.50, 0.66)
    wet = (g.tag == 1) * np.clip((big(g.pos[..., 0] + 9.4, g.pos[..., 1] + 9.7, 34) - 0.50) * 5, 0, 1)                       # puddles on the floor
    flip = np.clip(2 * cam.project(np.stack([g.pos[..., 0], g.pos[..., 1], 0 * X], -1).reshape(-1, 3))[:, 1].reshape(h, w) - Y, 0, h - 1)
    up = rgb[np.clip(flip - 60 * s, 0, h - 1).astype(int), X.astype(int)]
    rgb = rgb * (1 - 0.45 * wet[..., None]) + (soften(up.astype(np.float32), 3 * s) * 0.55 + rgb3(0.05, 0.04, 0.06)) * 0.45 * wet[..., None]
    rgb = np.where(g.emit[..., None] > 0.5, g.alb * np.where(g.tag == 9, 0.86, 1.2)[..., None], rgb)
    ink = edges(g, 0.06, 0.9 * s)[..., None] * 0.45 * (g.tag != 9)[..., None]
    rgb = rgb * (1 - ink) + rgb3(0.11, 0.05, 0.11) * ink
    p = cam.project(np.array([LANTERN, day], np.float32))
    rgb = screen(rgb, (halo((h, w), p[0, 0], p[0, 1] + 14 * s, 44 * s, 1.5) * 0.55 + halo((h, w), p[0, 0], p[0, 1], 230 * s, 1.8) * 0.34)[..., None] * rgb3(1.0, 0.70, 0.40))
    rgb = screen(rgb, halo((h, w), p[1, 0], p[1, 1], 170 * s, 1.6)[..., None] * rgb3(0.26, 0.20, 0.26))
    # rain outside, rain inside
    sheet = pygame.Surface((w, h), pygame.SRCALPHA)
    rng = np.random.default_rng(5)
    for _ in range(330):
        x, y, l = rng.random() * w, rng.random() * h, (14 + 40 * rng.random()) * s
        pygame.draw.line(sheet, (255, 236, 232, int(60 + 120 * rng.random())), (x, y), (x - l * 0.16, y + l), max(1, round(1.3 * s)))
    rain = oil.to_arrays(sheet)[1] * (g.tag == 9)
    rgb = screen(rgb, rain[..., None] * rgb3(0.9, 0.8, 0.8))
    sheet.fill((0, 0, 0, 0))
    for i, (x, y, r) in enumerate(LEAKS):
        top, low = cam.project(np.array([(x, y, 2.45 + (y - back) * 0.42), (x, y, r * 1.15)], np.float32))[:, :2].astype(float)
        n = int(8 + 4 * rng.random())
        for k in range(n):
            t = ((k + rng.random() * 0.6) / n) ** 0.75
            q = [float(v) for v in top + (low - top) * t]
            l = (8 + 34 * t) * s
            pygame.draw.line(sheet, (255, 240, 226, 215), (q[0], min(q[1], low[1]) - l), (q[0], min(q[1], low[1])), max(1, round(2.4 * s)))
        for k in range(9):
            a = math.pi * (0.12 + 0.76 * rng.random())
            l = (12 + 20 * rng.random()) * s
            q = low + np.array((math.cos(a) * l, -math.sin(a) * l * 0.8))
            pygame.draw.circle(sheet, (255, 240, 226, 235), (float(q[0]), float(q[1])), max(1.0, 2.1 * s))
    drip = oil.blur(oil.to_arrays(sheet)[1], 0.6 * s)
    lit = 0.45 + 0.75 * halo((h, w), p[0, 0], p[0, 1], 420 * s, 1.0)
    rgb = screen(rgb, np.clip(drip * lit, 0, 1)[..., None] * rgb3(1.0, 0.86, 0.76))
    # memory has only two colours
    rgb = grade(bite(rgb, 16 * s, 0.35), dark=(0.05, 0.03, 0.06), sat=1.0)
    lum = np.clip(rgb @ rgb3(0.35, 0.50, 0.15) * 1.10, 0, 1)
    cool = np.clip((rgb[..., 2] - rgb[..., 0]) * 3.2 + 0.55, 0, 1)[..., None]
    rgb = rgb * 0.22 + 0.78 * (ramp(lum, SEPIA) * (1 - cool) + ramp(lum, ROSE) * cool)
    edge = np.clip(np.hypot((X / w - 0.5) * 1.35, (Y / h - 0.56) * 1.35) - 0.42, 0, 1)[..., None]
    rgb = rgb * (1 - 0.75 * edge) + rgb3(0.10, 0.045, 0.085) * 0.75 * edge
    if not painted:
        return rgb
    focus = np.full((h, w), 0.35, np.float32)
    focus[np.isin(g.tag, (20, 21, 22, 23))] = 1.0
    focus[np.isin(g.tag, (24, 5, 3))] = 0.7
    focus = np.maximum(focus, np.clip(drip * 2, 0, 1))
    return brush(rgb, oil.blur(focus, 3 * s), strokes=(44, 22, 11, 5), scale=s, seed=12, accent=0.012, jitter=0.03)


# -- the twin ----------------------------------------------------------------------
BULB = (-1.25, -0.35, 2.42)


def twin_man():
    """A white suit, a colder quiff, and a moustache you can see from behind."""
    j = pose_joints(dict(lean=-4, twist=0, turn=16, nod=-5, arm_l=-30, out_l=14, elb_l=62, tw_l=74, arm_r=-30, out_r=14, elb_r=62, tw_r=74, leg_l=2, leg_r=-2, open_l=7, open_r=7),
                    Body(shoulder_w=0.265, chest=0.28, thigh=0.45, shin=0.45, neck=0.10))
    m, suit, crease = Model(), (0.90, 0.88, 0.86), (0.72, 0.70, 0.74)
    trousers(m, j, suit)
    torso(m, j, suit, wide=1.05)
    R, F = j.Rt, j.Rt @ AHEAD
    m.tube(j.waist + R @ vec(0, 0, 0.08), j.pelvis + R @ vec(-0.01, 0, -0.27), 0.185, 0.245, flat=0.78, axis=F, color=suit, k=0.05, round=0.02)         # jacket skirt
    m.box(j.pelvis + R @ vec(-0.195, 0, -0.16), (0.012, 0.006, 0.13), R @ ry(9), (0.10, 0.09, 0.18), k=0.0, round=0.004)                                 # its vent
    m.limb(j.throat + R @ vec(-0.105, 0, -0.02), j.pelvis + R @ vec(-0.165, 0, -0.03), 0.006, color=crease, k=0.0)
    arms(m, j, SKIN, suit, sleeve=0.99, thick=1.04)
    for s in ("l", "r"):                                                                       # sleeves to the wrist, then a line of cuff
        el, ha = getattr(j, "el_" + s), getattr(j, "ha_" + s)
        m.limb(getattr(j, "sh_" + s), el, 0.100, 0.082, suit, k=0.05)
        m.tube(el, el * 0.12 + ha * 0.88, 0.082, 0.070, color=suit, k=0.04)
        m.tube(el * 0.13 + ha * 0.87, el * 0.05 + ha * 0.95, 0.060, 0.060, color=(1.0, 0.97, 0.9), k=0.0)
        m.ring(ha + getattr(j, "Rf_" + s) @ vec(0, 0, 0.035), 0.062, 0.010, getattr(j, "Rf_" + s), (1.0, 0.76, 0.3))
    m.tube(j.throat + R @ vec(-0.01, 0, -0.03), j.throat + R @ vec(0.0, 0, 0.055), 0.115, 0.098, color=(0.97, 0.95, 0.92), k=0.01)
    head(m, j, SKIN, quiff=1.30, moustache=2.6, glasses=(0.05, 0.03, 0.08), size=1.30)
    return m, (j.ha_l + j.ha_r) / 2


def ladle():
    m, steel = Model(), (0.70, 0.72, 0.80)
    m.limb((0, 0, 0.42), (0, 0, -0.42), 0.014, color=steel, spec=1.2)
    m.blob((0, 0, -0.47), (0.095, 0.095, 0.075), None, steel, spec=1.2)
    m.blob((0, 0, -0.415), (0.080, 0.080, 0.022), None, (1.0, 0.96, 0.88), k=0.01)
    m.limb((0.075, 0, -0.44), (0.082, 0, -0.62), 0.016, 0.007, (1.0, 0.96, 0.88), k=0.02)
    m.blob((0.082, 0, -0.74), (0.016, 0.016, 0.026), None, (1.0, 0.96, 0.88), k=0.0)
    return m


def vessel(r=1.12, tall=1.42):
    """Enough batter for a whole second half."""
    m, steel, batter = Model(), (0.62, 0.65, 0.74), (1.0, 0.95, 0.85)
    m.tube((0, 0, 0.04), (0, 0, tall), r * 0.90, r, color=steel, round=0.05, spec=1.2)
    for z in (0.32, 0.98):
        m.ring((0, 0, z), r * (0.905 + 0.10 * z / tall) + 0.005, 0.030, None, (0.72, 0.74, 0.82), spec=1.4)
    m.ring((0, 0, tall), r + 0.035, 0.060, None, (0.78, 0.80, 0.88), spec=1.6)
    m.blob((0, 0, tall + 0.03), (r * 0.98, r * 0.98, 0.20), None, batter, k=0.02)
    rng = np.random.default_rng(6)
    for i in range(16):                                                                   # fermenting
        a, d = rng.random() * 6.28, r * 0.82 * math.sqrt(rng.random())
        m.blob((d * math.cos(a), d * math.sin(a), tall + 0.14 + 0.09 * (1 - d / r)), rng.uniform(0.06, 0.17), None, batter, k=0.07)
    for a, l in ((62, 0.62), (74, 0.30), (98, 0.92), (113, 0.42), (30, 0.34), (134, 0.55), (150, 0.26)):             # and escaping
        d = vec(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        m.limb(d * (r - 0.06) + vec(0, 0, tall + 0.10), d * (r + 0.085) + vec(0, 0, tall - 0.02), 0.07, 0.065, batter, k=0.06)
        m.limb(d * (r + 0.085) + vec(0, 0, tall - 0.02), d * (r + 0.045 - 0.06 * l) + vec(0, 0, tall - l), 0.060, 0.036, batter, k=0.05)
        m.blob(d * (r + 0.050 - 0.06 * l) + vec(0, 0, tall - l), 0.052, None, batter, k=0.04)
    for a in (8, 172):
        d = vec(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        m.ring(d * (r + 0.13) + vec(0, 0, tall - 0.26), 0.13, 0.030, rz(a) @ rx(90), (0.70, 0.60, 0.40), spec=1.2)
    return m


def steamer(n):
    """A tower of idli trays."""
    m = Model()
    for i in range(n):
        m.rod((0, 0, i * 0.115), (0, 0, i * 0.115 + 0.022), 0.25, (0.62, 0.64, 0.72), round=0.008, spec=1.2)
        for k in range(6):
            a = k * math.pi / 3 + i * 0.4
            m.blob((0.155 * math.cos(a), 0.155 * math.sin(a), i * 0.115 + 0.036), (0.068, 0.068, 0.028), None, (0.98, 0.94, 0.86))
    m.limb((0, 0, 0), (0, 0, n * 0.115 + 0.08), 0.014, color=(0.6, 0.6, 0.68))
    m.ring((0, 0, n * 0.115 + 0.11), 0.038, 0.011, rx(90), (0.7, 0.7, 0.76))
    return m


def telephone():
    m, red, dark = Model(), (0.80, 0.08, 0.10), (0.14, 0.08, 0.14)
    m.box((0, 0, 0.055), (0.125, 0.105, 0.055), None, red, round=0.03, spec=1.2)
    m.box((0, -0.02, 0.125), (0.085, 0.05, 0.03), None, red, k=0.05, round=0.02, spec=1.2)
    m.rod((0, 0.085, 0.075), (0, 0.112, 0.085), 0.060, (0.95, 0.88, 0.72), round=0.006)
    m.rod((0, 0.108, 0.083), (0, 0.118, 0.087), 0.030, dark, round=0.004)
    m.limb((0.20, 0.10, 0.045), (0.40, 0.13, 0.045), 0.020, color=red, spec=1.2)
    for x, y in ((0.20, 0.10), (0.40, 0.13)):
        m.blob((x, y, 0.035), (0.042, 0.042, 0.035), None, red, k=0.02, spec=1.2)
    for i in range(9):
        t = i / 8
        m.blob((0.12 + 0.09 * t, 0.06 + 0.05 * t, 0.03 + 0.012 * (i % 2)), 0.012, None, dark)
    return m


def twin(s=1.0, painted=True):
    w, h = int(W * s), int(H * s)
    cam = Eye((0, 6.0, 1.36), (0, 0, 1.36), (w, h), 1260 * s, centre=(W / 2 * s, 372 * s))
    st = Set()
    big, mid = field(80, 81), field(20, 82)

    def floor(u, v):
        n, m = big(u + 9, v + 9, 30), mid(u + 9, v + 9, 44)
        out = rgb3(0.46, 0.44, 0.50) * (0.74 + 0.30 * m + 0.20 * n)[:, None]
        return np.where(((u % 0.9 < 0.025) | (v % 0.9 < 0.025))[:, None], out * 0.55, out)
    st.quad((-7, 5.4, 0), (14, 0, 0), (0, -8.4, 0), floor, 1, n=(0, 0, 1))
    st.quad((-7, -3.0, 0), (14, 0, 0), (0, 0, 5), wall_of((0.34, 0.50, 0.48), (0.30, 0.22, 0.30), 91), 2, n=(0, 1, 0))
    st.quad((-7, -2.985, 0), (14, 0, 0), (0, 0, 1.15), wall_of((0.44, 0.24, 0.28), (0.26, 0.16, 0.24), 95), 2, n=(0, 1, 0))
    st.model(vessel(), (-1.35, -0.75, 0), 10)
    for x, y, n in ((-3.35, -1.5, 13), (-2.95, -2.3, 17), (0.42, -2.3, 15), (1.0, -2.45, 11), (3.35, -2.0, 16)):
        st.model(steamer(n), (x, y, 0), 11)
    for i, (x, y, z) in enumerate(((3.0, -0.9, 0), (3.6, -1.2, 0), (3.25, -1.05, 0.34))):
        st.model(sack(i + 3), (x, y, z), 12, turn=6 * i)
    stool = Model()
    stool.rod((0, 0, 0.50), (0, 0, 0.54), 0.27, (0.46, 0.26, 0.20), round=0.01)
    for a in (45, 135, 225, 315):
        d = vec(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        stool.limb(d * 0.27, d * 0.18 + vec(0, 0, 0.5), 0.022, color=(0.38, 0.20, 0.17))
    st.model(stool, (0.52, 0.35, 0), 13)
    st.model(telephone(), (0.44, 0.35, 0.54), 14, turn=-8)
    man, hands = twin_man()
    at = vec(1.25, 2.15, 0)
    st.model(man, at, 20, turn=188)
    st.model(ladle().turned(rx(0) @ ry(24)), at + rz(188) @ hands + vec(0, 0.07, 0.0), 21)
    lampshade = Model()
    lampshade.limb((0, 0, 0.12), (0, 0, 2.2), 0.012, color=(0.08, 0.06, 0.12))
    lampshade.tube((0, 0, 0.13), (0, 0, 0.09), 0.035, 0.045, color=(0.2, 0.14, 0.16))
    lampshade.blob((0, 0, 0), (0.062, 0.062, 0.085), None, (1.0, 0.94, 0.72), emit=1.0)
    st.model(lampshade, BULB, 30)
    g = st.film(cam)
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    g.alb = np.clip(stir(g.alb, 0.08, 70 * s, 5), 0.03, 1)
    rgb = ambient(g, (0.13, 0.16, 0.30), (0.075, 0.12, 0.235), (0.16, 0.07, 0.15))
    rgb += g.alb * (facing(g, (0.75, 0.55, 0.25), 0.1) * g.ao)[..., None] * rgb3(0.035, 0.10, 0.17) * 1.6
    beam = lamp(g, BULB, 1.75, 0.10) * cube(st, g, BULB, skip=(30,), soft=1.8)
    rgb += g.alb * beam[..., None] * rgb3(3.3, 2.15, 1.0)
    away = 1 - np.clip((g.nor * g.look).sum(axis=2), 0, 1)
    him = np.isin(g.tag, (20, 21))
    rim = np.clip(g.nor @ unit((-0.85, -0.50, 0.30)), 0, 1) * away ** 1.1 * him
    rgb += (0.12 + g.alb) * rim[..., None] * rgb3(2.0, 1.15, 0.45)
    cold = np.clip(g.nor @ unit((0.85, -0.35, 0.45)), 0, 1) * away ** 1.8 * np.isin(g.tag, (20, 21, 12))
    rgb += (0.10 + g.alb) * cold[..., None] * rgb3(0.12, 0.42, 0.52)
    half = unit(vec(*BULB) - vec(1.55, 2.15, 1.7))
    shine = np.clip(((2 * (g.nor * g.look).sum(axis=2, keepdims=True) * g.nor - g.look) @ half), 0, 1) ** 14 * np.clip(g.spec, 0, 1)
    rgb += shine[..., None] * rgb3(0.85, 0.56, 0.26) * (0.3 + beam[..., None])
    rgb = np.where(g.emit[..., None] > 0.5, g.alb * 1.3, rgb)
    ink = edges(g, 0.06, 0.9 * s)[..., None] * 0.45
    rgb = rgb * (1 - ink) + rgb3(0.06, 0.04, 0.12) * ink
    p = cam.project(np.array([BULB], np.float32))[0]
    air = (halo((h, w), p[0], p[1], 210 * s, 1.35) * 0.50 + halo((h, w), p[0], p[1], 34 * s, 1.4) * 0.75) * np.where(him, 0.16, 1.0)
    smoke = 0.65 + 0.7 * oil.noise((h, w), 85 * s, 6) * oil.noise((h, w), 38 * s, 7) * 2
    rgb = screen(rgb, np.clip(air * smoke, 0, 1)[..., None] * rgb3(1.0, 0.64, 0.27))
    steam = np.clip(1 - np.abs(X - p[0] + 20 * s * np.sin(Y / (46 * s))) / (190 * s), 0, 1) * np.clip((340 * s - Y) / (170 * s), 0, 1) * np.clip(Y / (120 * s), 0, 1)
    rgb = screen(rgb, (steam * oil.noise((h, w), 44 * s, 9) * 0.24 * ~him)[..., None] * rgb3(0.9, 0.7, 0.5))
    vign = np.clip(np.hypot((X / w - 0.42) * 1.25, (Y / h - 0.45) * 1.25) - 0.40, 0, 1)[..., None]
    rgb = rgb * (1 - 0.8 * vign) + rgb3(0.035, 0.05, 0.105) * 0.8 * vign
    rgb = grade(bite(rgb, 16 * s, 0.4), dark=(0.04, 0.04, 0.095), sat=1.08)
    if not painted:
        return rgb
    focus = np.full((h, w), 0.30, np.float32)
    focus[him | np.isin(g.tag, (14, 30))] = 1.0
    focus[np.isin(g.tag, (10, 11))] = 0.75
    return brush(rgb, oil.blur(focus, 3 * s), strokes=(44, 22, 11, 5), scale=s, seed=15, accent=0.03)
