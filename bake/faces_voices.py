"""The five voices in Velu's head, as quick near-abstract studies."""
from __future__ import annotations

import math

import numpy as np
import pygame

from bake.faces import GOLD, Sitter, aviators, backdrop, moustache, shirt
from bake.faces_clay import Clay, spline
from bake.faces_head import Face, head, neck, pose
from bake.faces_paint import c3, ramp, smooth
from bake.sdf import View, rx, ry, rz, vec

NOWHERE = dict(eyes=[], brows=[], tip=vec(9, 9, 9), mouth=0.0)
BLUES = [(0.03, 0.04, 0.16), (0.04, 0.12, 0.32), (0.08, 0.30, 0.56), (0.32, 0.60, 0.78), (0.78, 0.90, 0.92)]
NAVY = [(0.01, 0.02, 0.10), (0.02, 0.05, 0.20), (0.04, 0.12, 0.36), (0.14, 0.32, 0.56)]
FIRE = [(0.40, 0.03, 0.14), (0.74, 0.12, 0.06), (0.98, 0.42, 0.03), (1.0, 0.70, 0.10), (1.0, 0.90, 0.38), (1.0, 0.98, 0.74)]
VIOLET = [(0.08, 0.02, 0.18), (0.22, 0.05, 0.36), (0.42, 0.14, 0.58), (0.70, 0.38, 0.78), (0.96, 0.78, 0.92)]
GREENS = [(0.05, 0.07, 0.14), (0.08, 0.17, 0.20), (0.18, 0.34, 0.25), (0.46, 0.56, 0.32), (0.78, 0.80, 0.50), (0.96, 0.96, 0.76)]
PAPER = [(0.30, 0.28, 0.36), (0.62, 0.58, 0.48), (0.94, 0.88, 0.66), (1.0, 0.97, 0.84)]


def logic() -> Sitter:
    """A thin blue clerk, coming apart in tidy squares."""
    f = Face(age=0.3, weight=0.0, brow=0.8, jaw=0.76, chin=0.78, nose=1.26, nose_w=0.8, hook=0.8, lips=0.62, lid=(20, 20), gaze=(20, -2),
             hair_brow=0.6, brow_in=(0.4, 0.2), brow_mid=(0.8, 0.7), smile=(-0.5, -0.5), wide=0.78, neck=0.66, ear=1.1)
    c, R, st, at = Clay(), pose(turn=-4, nod=-6), [], vec(0.02, 0, 0.15)
    c.frame(R, at)
    info = head(c, f)
    c.blob((-0.24, 0, 0.36), (0.93, 0.79, 0.83), mat="hair", k=0.0)
    for y in (-1, 1):                                                  # square spectacles with nothing behind them
        o, Q = vec(0.985, y * 0.33, -0.01), rz(y * 12)
        c.box(o, (0.022, 0.235, 0.17), rot=Q, mat="frame", round=0.02)
        c.box(o + Q @ vec(0.015, 0, 0), (0.016, 0.20, 0.135), rot=Q, mat="lens", round=0.012)
        c.curve([o + Q @ vec(0, y * 0.22, 0.06), (0.5, y * 0.72, 0.07), (0.0, y * 0.82, 0.08)], 0.018, mat="frame", k=0.0, n=8)
    c.frame(None, (0, 0, 0.05))
    neck(c, f, wide=0.74, cloth="shirt", bones=0.4)
    shirt(c, "shirt", open_=0.0)
    c.curve([(0.42, 0, -1.70), (0.62, 0, -1.95), (0.80, 0.0, -2.7)], (0.07, 0.10, 0.17), mat="tie", k=0.0, n=8)
    lens = lambda r, s, L, P: ramp(np.floor((P[..., 2] * 2.2 + P[..., 1] * 1.4) % 1.0 * 3) / 2, [(0.30, 0.62, 0.80), (0.74, 0.92, 0.96), (0.98, 1.0, 0.98)])

    def back(p):
        w, h = p.w, p.h
        p.splash([(0.04, 0.10, 0.28), (0.05, 0.20, 0.42), (0.10, 0.34, 0.56), (0.03, 0.06, 0.20)], (w * 0.60, h * 0.42), (w * 0.36, h * 0.42), 90, (46, 96), (2.2, 4.2), 0.0, 0.05, 0.4)

    def after(p, r, s, k):
        for _ in range(230):
            x = p.w * (0.03 + 0.42 * p.rng.random() ** 0.75)
            y = round(p.h * (0.16 + 0.70 * p.rng.random()) / 22) * 22
            size = int((5 + 15 * x / (p.w * 0.5)) * p.rng.uniform(0.6, 1.2))
            col = np.clip(np.array(BLUES[p.rng.integers(1, 5)] if p.rng.random() < 0.93 else (0.95, 0.55, 0.2)) * 255 * p.rng.uniform(0.85, 1.1), 0, 255)
            pygame.draw.rect(p.paint, (*(int(v) for v in col), 240), (round(x / 22) * 22, y, size, size))
    return Sitter(c, info, View(217, 0), [(0.70, 0.55, 0.50), (-0.86, 0.25, -0.42), (-0.75, 0.05, 0.60)], skin=BLUES,
                  coats=dict(hair=(NAVY, 0.6), brow=NAVY, lash=NAVY, frame=NAVY, tie=NAVY, lens=lens, shirt=[(0.10, 0.18, 0.40), (0.24, 0.42, 0.64), (0.62, 0.78, 0.86), (0.96, 0.98, 0.95)]),
                  rim=(0.86, 0.97, 1.0), fill=(0.05, 0.20, 0.46), under=(0.06, 0.05, 0.30), blush=0.0, centre=(0.52, 0.49), scale=134, strands=st, back=back, after=after,
                  extra=dict(rot=R, at=at, fade=lambda x, y, n: smooth(0.10, 0.42, x + 0.55 * (n - 0.5))))


def mass() -> Sitter:
    """A golden blaze in sunglasses."""
    f = Face(age=0.0, brow=1.3, jaw=1.18, chin=1.25, hair_brow=1.9, brow_in=(-0.9, -0.9), brow_mid=(0.5, 0.9), brow_out=(0.9, 1.0), smile=(0.5, 0.9), neck=1.1)
    c, R, st, at, rng = Clay(), pose(turn=-4, nod=-8, tilt=-4), [], vec(0, 0, -0.1), np.random.default_rng(12)
    c.frame(R, at)
    info = head(c, f)
    info["eyes"], info["brows"] = [], []
    for n in range(60):
        a, b = rng.uniform(0, 6.283), rng.uniform(0.15, 1.5)
        base = vec(-0.20 + 0.80 * math.cos(b) * math.cos(a), 0.72 * math.cos(b) * math.sin(a), 0.42 + 0.70 * math.sin(b))
        if base[0] > 0.52 and base[2] < 0.86:
            continue
        lift, sway = rng.uniform(0.5, 1.4) * (0.55 + 0.45 * math.sin(b)), rng.normal(0, 0.15, 2)
        out = vec(math.cos(a) * 0.42 - 0.12, math.sin(a) * 0.42, 0) * rng.uniform(0.5, 1.2)
        flame(c, st, [base, base + out * 0.55 + vec(*sway, lift * 0.32), base + out * 0.75 + vec(*-sway, lift * 0.68), base + out * 0.6 + vec(*sway * 1.6, lift)], rng.uniform(0.09, 0.17))
    moustache(c, info, 1.35, 1.35, 2.0, 1.0, strands_=st, mat="flame", lift=0.04)
    aviators(c, info, drop=-0.015, push=0.055)
    c.frame()
    neck(c, f, wide=1.05, bones=0.4)
    for n in range(34):
        y, x, lift = rng.uniform(-1.9, 1.9), rng.uniform(-0.6, 0.35), rng.uniform(0.35, 1.0)
        z = -1.72 - 0.22 * abs(y)
        flame(c, st, [(x, y, z - 0.25), (x + 0.1, y * 1.06, z + lift * 0.3), (x, y * 1.12 + 0.08, z + lift * 0.7), (x - 0.05, y * 1.10, z + lift)], 0.16)

    def back(p):
        w, h = p.w, p.h
        p.splash([(0.30, 0.03, 0.14), (0.52, 0.05, 0.12), (0.20, 0.03, 0.18)], (w * 0.5, h * 0.46), (w * 0.40, h * 0.42), 80, (50, 100), (2.2, 4), -1.57, 0.35, 0.5)
        for i in range(44):
            a, d = i / 44 * 6.283, p.rng.uniform(0.62, 0.90)
            p.dab(w * 0.5 + math.cos(a) * w * 0.42 * d, h * 0.42 + math.sin(a) * h * 0.38 * d, a, p.rng.uniform(18, 46), p.rng.uniform(130, 230), FIRE[1 + i % 4], 0.6)
    lens = lambda r, s, L, P: ramp(np.clip(r.normal[..., 1] * 0.9 + 0.35 * r.normal[..., 0] + 0.5, 0, 1),
                                   [(0.0, (0.90, 0.30, 0.04)), (0.26, (0.30, 0.03, 0.08)), (0.45, (0.06, 0.01, 0.06)), (0.70, (0.10, 0.02, 0.07)), (0.84, (0.95, 0.55, 0.10)), (1.0, (1.0, 0.95, 0.70))])
    ember = [(0.22, 0.01, 0.08), (0.42, 0.04, 0.06), (0.74, 0.16, 0.04), (1.0, 0.56, 0.10)]
    return Sitter(c, info, View(214, -4), [(0.45, 0.30, 0.85), (-0.85, 0.35, -0.42), (-0.70, 0.0, 0.62)], skin=FIRE,
                  coats=dict(flame=lambda r, s, L, P: ramp(np.clip(0.42 + 0.7 * L - 0.35 * r.along, 0, 1), FIRE), brow=ember, lash=ember, frame=GOLD, lens=lens),
                  rim=(1.0, 0.94, 0.55), fill=(0.88, 0.20, 0.04), under=(0.62, 0.04, 0.10), blush=0.0, centre=(0.50, 0.50), scale=118, strands=st, back=back, extra=dict(rot=R, at=at))


def flame(c, st, pts, r):
    c.curve(pts, (r, r * 1.05, r * 0.6, 0.008), mat="flame", k=0.05, n=12)
    st.append((c._p(pts), r * 0.8, 4, ("flame",)))


def sentiment() -> Sitter:
    """A hand, one idli, and steam with feelings."""
    c = Clay().frame(ry(-6), (-0.10, 0, 0.10))
    c.limb((-2.6, -0.25, -2.9), (-1.05, 0.0, -0.72), 0.50, 0.29, k=0)
    c.blob((-0.35, 0.0, -0.44), (0.80, 0.56, 0.25), k=0.18)
    c.blob((-0.45, 0.40, -0.36), (0.46, 0.27, 0.25), rot=rz(18), k=0.12)
    for y, long, low in ((0.42, 0.95, 0.0), (0.14, 1.06, -0.03), (-0.15, 1.0, -0.01), (-0.42, 0.82, 0.05)):
        c.curve([(0.15, y, -0.46), (0.15 + 0.52 * long, y * 1.08, -0.50 + low), (0.15 + 0.95 * long, y * 1.04, -0.34 + low), (0.15 + 1.32 * long, y * 0.98, -0.06 + low)],
                (0.165, 0.150, 0.132, 0.098), mat="skin", k=0.06, n=14)
    c.curve([(-0.62, 0.46, -0.32), (-0.18, 0.80, -0.14), (0.20, 0.90, 0.02), (0.48, 0.86, 0.20)], (0.22, 0.17, 0.14, 0.095), mat="skin", k=0.10, n=14)
    c.blob((0.18, -0.02, 0.02), (0.80, 0.68, 0.24), mat="idli", k=0.0)
    c.blob((0.18, -0.02, 0.10), (0.56, 0.48, 0.26), mat="idli", k=0.12)
    d = vec(1.55, 0.25, 2.18) / 2.69
    e1, e2 = np.cross(d, vec(0, 1, 0)), vec(0, 1, 0)
    for n in range(5):
        o = vec(-1.05, 0.0, -0.72) - d * (0.28 + 0.15 * n)
        c.curve([o + (e1 * math.cos(a) + e2 * math.sin(a)) * (0.335 + 0.05 * n) for a in np.linspace(0, 6.283, 15)], 0.048, mat="gold" if n % 2 else "glass", k=0.0, n=30)
    c.limb((-3.2, -0.35, -3.7), (-1.98, -0.12, -2.02), 0.80, 0.56, mat="sari", k=0.0)

    def back(p):
        backdrop(p, [(0.24, 0.03, 0.18), (0.44, 0.05, 0.20), (0.32, 0.04, 0.26), (0.62, 0.10, 0.24)], [(0.98, 0.52, 0.36), (0.90, 0.26, 0.32), (1.0, 0.76, 0.48)], 0.85, side=0.82, centre=(0.52, 0.42))

    def steam(p, r, s, k):
        x0, y0 = r.project(vec(0.10, 0, 0.42))[0] * k
        u = r.scale * k
        for wide, alpha, many, col in ((0.42, 60, 9, (0.96, 0.50, 0.46)), (0.28, 95, 8, (1.0, 0.68, 0.58)), (0.15, 175, 6, (1.0, 0.86, 0.76)), (0.05, 240, 3, (1.0, 0.98, 0.92))):
            for y in (-1, 1):
                for _ in range(5):
                    j = p.rng.normal(0, 0.04, 6)
                    pts = [(0.02 * y, 0.02, 0), (y * (0.36 + j[0]), 0.42, 0), (y * (0.86 + j[1]), 1.02 + j[2], 0), (y * (0.98 + j[3]), 1.58, 0), (y * 0.62, 1.98 + j[4], 0), (y * 0.20, 1.86 + j[5], 0), (y * 0.02, 1.52, 0)]
                    p.line(np.array([(x0 + a * u, y0 - b * u) for a, b, _ in spline(pts, 44)]), wide * u * p.rng.uniform(0.6, 1), col, bristles=many, alpha=alpha, wobble=0.7, shade=0.10)
    return Sitter(c, dict(NOWHERE, spots=[(vec(0.3, 0, 0.1), 1.3, 0.55)]), View(-90, 20), [(0.42, 0.78, 0.46), (-0.80, 0.40, -0.45), (-0.80, -0.20, 0.50)],
                  skin=[(0.24, 0.02, 0.20), (0.48, 0.04, 0.20), (0.80, 0.16, 0.24), (0.98, 0.42, 0.36), (1.0, 0.74, 0.60), (1.0, 0.92, 0.80)],
                  coats=dict(idli=[(0.52, 0.30, 0.52), (0.78, 0.56, 0.66), (0.98, 0.86, 0.80), (1.0, 0.97, 0.90), (1.0, 1.0, 0.96)], gold=GOLD,
                             glass=([(0.10, 0.02, 0.18), (0.10, 0.20, 0.32), (0.06, 0.48, 0.46), (0.60, 0.92, 0.76)], 0.9), sari=[(0.20, 0.02, 0.22), (0.44, 0.03, 0.26), (0.72, 0.10, 0.28), (0.96, 0.36, 0.32)]),
                  rim=(1.0, 0.72, 0.42), fill=(0.46, 0.08, 0.42), under=(0.40, 0.02, 0.22), blush=0.0, centre=(0.47, 0.66), scale=112, back=back, after=steam, extra=dict(wide_fade=True))


def bgm() -> Sitter:
    """A violet figure with a drum for a face and a horn for a hat."""
    c, R, o0 = Clay(), rz(4) @ ry(-6) @ rx(7), vec(0.05, 0, -0.10)
    neck(c, Face(weight=0.1, neck=0.86), wide=1.05, cloth="suit", bones=0.3)
    shirt(c, "suit", open_=0.4)
    c.frame(R, o0)
    c.blob((-0.05, 0, 0), (1.06, 0.98, 0.98), mat="wood", k=0.0)
    c.box((1.62, 0, 0), (0.80, 1.5, 1.5), mat="wood", k=0.03, cut=True)
    c.blob((0.76, 0, 0), (0.07, 0.76, 0.76), mat="drum", k=0.0)
    ring = lambda x, rad: [(x, rad * math.cos(a), rad * math.sin(a)) for a in np.linspace(0, 6.2832, 25)]
    c.curve(ring(0.80, 0.78), 0.075, mat="rope", k=0.0, n=40)
    c.curve(ring(-0.45, 0.93), 0.050, mat="gold", k=0.0, n=40)
    for n in range(36):
        a, b = n / 36 * 6.2832, (n + (1 if n % 2 else -1)) / 36 * 6.2832
        c.curve([(0.78, 0.83 * math.cos(a), 0.83 * math.sin(a)), (0.15, 1.0 * math.cos((a + b) / 2), 1.0 * math.sin((a + b) / 2)), (-0.45, 0.96 * math.cos(b), 0.96 * math.sin(b))], 0.022, mat="rope", k=0.0, n=8)
    for y in (-1, 1):
        c.blob((-0.05, y * 1.02, 0.02), (0.33, 0.05, 0.33), mat="gold", k=0.0)
    c.curve([(-0.25, 0.1, 0.80), (-0.40, 0.08, 1.30), (-0.10, -0.08, 1.62), (0.42, -0.36, 1.70), (0.86, -0.62, 1.84), (1.02, -0.70, 1.90)], (0.12, 0.11, 0.13, 0.20, 0.36, 0.58), mat="gold", k=0.0, n=20)
    c.blob((1.42, -0.94, 2.06), 0.62, mat="gold", k=0.04, cut=True)

    def drum(r, s, L, P):
        d = np.linalg.norm(((r.pos - o0) @ R)[..., 1:], axis=-1)
        pale = ramp(L, [(0.40, 0.18, 0.40), (0.76, 0.52, 0.56), (1.0, 0.86, 0.66), (1.0, 0.98, 0.86)])
        return np.where((d < 0.30)[..., None], ramp(L, [(0.03, 0.01, 0.09), (0.09, 0.03, 0.18), (0.24, 0.12, 0.40), (0.60, 0.40, 0.70)]), pale)

    def back(p):
        w, h = p.w, p.h
        p.splash([(0.12, 0.04, 0.26), (0.22, 0.05, 0.36), (0.08, 0.06, 0.24), (0.34, 0.06, 0.40)], (w * 0.5, h * 0.45), (w * 0.42, h * 0.44), 110, (50, 104), (2.2, 4.2), -0.4, 0.35, 0.45)
        for n in range(6):                                             # the horn's opinion, in rings
            for a in np.arange(-1.45, 0.75, 0.17):
                x, y = w * 0.70 + math.cos(a) * w * (0.16 + 0.085 * n), h * 0.23 + math.sin(a) * w * (0.16 + 0.085 * n)
                if 20 < x < w - 24 and 24 < y < h - 20:
                    p.dab(x, y, a + 1.57, 20 - n, 78, [(1.0, 0.52, 0.22), (0.92, 0.18, 0.46), (0.62, 0.16, 0.66)][n % 3], 0.5)
    return Sitter(c, dict(NOWHERE, spots=[(R @ vec(0.86, 0, 0) + o0, 0.9, 0.5)]), View(212, 2), [(0.55, 0.62, 0.62), (-0.85, 0.20, -0.45), (-0.75, 0.0, 0.60)], skin=VIOLET,
                  coats=dict(suit=(VIOLET, 0.1), wood=([(0.16, 0.02, 0.16), (0.36, 0.05, 0.18), (0.64, 0.16, 0.16), (0.90, 0.40, 0.18)], 0.5), drum=drum,
                             rope=[(0.30, 0.08, 0.26), (0.70, 0.36, 0.30), (1.0, 0.78, 0.46), (1.0, 0.94, 0.74)], gold=GOLD),
                  rim=(0.98, 0.42, 0.74), fill=(0.22, 0.10, 0.60), under=(0.42, 0.02, 0.34), blush=0.0, centre=(0.47, 0.545), scale=112, back=back)


def physics() -> Sitter:
    """A tired green officer up to his chin in files, and an apple."""
    f = Face(age=0.9, weight=0.5, brow=0.8, jaw=0.9, chin=0.86, nose=1.08, nose_w=1.22, lips=0.8, lid=(10, 8), low=(6, 6), gaze=(22, -8), slant=-9, eye=1.12, hair_brow=1.35,
             brow_in=(1.0, 1.0), brow_out=(-0.9, -0.9), smile=(-0.9, -0.9), wide=0.9, neck=0.95, ear=1.15)
    c, R, st, at, rng = Clay(), pose(turn=-4, nod=10, tilt=9), [], vec(0.06, 0, -0.04), np.random.default_rng(21)
    c.frame(R, at)
    info = head(c, f)
    for y in (-1, 1):
        for n in range(6):
            z = 0.42 - 0.11 * n
            c.curve([(0.16 - 0.03 * n, y * 0.76, z + 0.05), (-0.25, y * 0.82, z + 0.05), (-0.75, y * 0.62, z), (-1.05, y * 0.25, z - 0.05)], (0.03, 0.085, 0.10, 0.06), mat="tash", k=0.03, n=12)
    moustache(c, info, 1.05, 0.95, -0.4, 1.15, strands_=st, droop=0.9)
    c.frame()
    neck(c, f, wide=0.92, cloth="shirt", bones=0.4)
    shirt(c, "shirt", open_=0.1)
    view = View(214, 3)
    right, _, ahead = view.basis
    near = vec(-ahead[0], -ahead[1], 0)
    for sx, sy, z, count in ((-1.50, 0.75, -2.75, 13), (1.42, 0.95, -2.75, 9), (0.0, 1.75, -3.05, 6)):
        for n in range(count):
            thick, Q = rng.uniform(0.07, 0.15), rz(34 + rng.normal(0, 9))
            half = (0.46, rng.uniform(0.52, 0.62) * (1.35 if sx == 0 else 1), thick)
            o = right * (sx + rng.normal(0, 0.06)) + near * sy + vec(0, 0, z + thick)
            c.box(o, (half[0] * 0.96, half[1] * 0.95, thick * 0.8), rot=Q, mat="paper", round=0.01)
            for d in (-1, 1):
                c.box(o + vec(0, 0, d * (thick - 0.018)), (half[0] * 1.02, half[1] * 1.02, 0.020), rot=Q, mat=("cover", "cover2", "cover3")[(n * 2 + count) % 3], round=0.012)
            if n % 3:
                c.box(o + Q @ vec(0, rng.uniform(-0.15, 0.15), 0), (half[0] * 1.04, 0.035, thick * 1.10), rot=Q, mat="tape", round=0.012)
            z += thick * 2 + 0.006
    a = right * 0.52 + near * 0.75 + vec(0, 0, 1.80)
    c.blob(a, (0.27, 0.27, 0.25), mat="apple", k=0.0)
    c.curve([a + vec(0, 0, 0.18), a + right * 0.05 + vec(0, 0, 0.30), a + right * 0.12 + vec(0, 0, 0.40)], 0.022, mat="tape", k=0.0, n=6)

    def back(p):
        backdrop(p, [(0.06, 0.16, 0.16), (0.10, 0.26, 0.20), (0.05, 0.12, 0.18), (0.20, 0.34, 0.18)], [(0.74, 0.80, 0.42), (0.40, 0.56, 0.28), (0.92, 0.90, 0.62)], -1.5)
        for n in range(9):
            p.dab(p.w * (0.60 + 0.03 * p.rng.normal()), p.h * (0.05 + 0.012 * n), -1.57, 15, 110, (0.94, 0.94, 0.70) if n % 2 else (0.86, 0.22, 0.12), 0.7)
    tash = [(0.06, 0.09, 0.14), (0.20, 0.28, 0.26), (0.50, 0.56, 0.42), (0.84, 0.86, 0.66)]
    return Sitter(c, info, view, [(0.30, 0.78, 0.56), (-0.86, 0.10, -0.45), (-0.75, 0.0, 0.60)], skin=GREENS,
                  coats=dict(tash=tash, brow=tash, lash=NAVY, paper=PAPER, shirt=[(0.10, 0.14, 0.22), (0.26, 0.38, 0.34), (0.62, 0.70, 0.50), (0.92, 0.92, 0.74)],
                             cover=[(0.04, 0.10, 0.14), (0.05, 0.26, 0.22), (0.14, 0.48, 0.32), (0.50, 0.74, 0.44)], cover2=[(0.20, 0.08, 0.14), (0.44, 0.22, 0.12), (0.76, 0.50, 0.18), (0.96, 0.78, 0.40)],
                             cover3=[(0.10, 0.10, 0.22), (0.16, 0.28, 0.38), (0.32, 0.52, 0.54), (0.70, 0.82, 0.70)], tape=[(0.30, 0.02, 0.10), (0.66, 0.06, 0.08), (0.94, 0.24, 0.12)],
                             apple=([(0.24, 0.01, 0.12), (0.56, 0.02, 0.08), (0.90, 0.10, 0.06), (1.0, 0.40, 0.14), (1.0, 0.80, 0.4)], 1.0)),
                  rim=(0.86, 0.96, 0.56), fill=(0.05, 0.24, 0.28), under=(0.20, 0.10, 0.16), blush=0.25, iris=(0.20, 0.26, 0.14), centre=(0.47, 0.50), scale=112,
                  strands=st, back=back, extra=dict(rot=R, at=at, wide_fade=True))
