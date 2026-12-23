"""The other five people: Kamala, Amma, Kesavan, a Husk Boy and the twin. All invented."""
from __future__ import annotations

import numpy as np

from bake.faces import (GOLD, HAIR, RED, WHITE, Sitter, aviators, backdrop, moustache, quiff, shirt)
from bake.faces_clay import Clay, spline
from bake.faces_head import SIDES, Face, head, neck, pose
from bake.faces_paint import c3, ramp
from bake.sdf import View, rx, ry, rz, vec

LASH = [(0.02, 0.01, 0.05), (0.06, 0.03, 0.10)]
GREY = [(0.10, 0.09, 0.22), (0.20, 0.22, 0.38), (0.42, 0.46, 0.55), (0.78, 0.76, 0.72), (1.0, 0.94, 0.82)]
TEALS = [(0.04, 0.06, 0.22), (0.02, 0.20, 0.32), (0.02, 0.42, 0.44), (0.16, 0.66, 0.58), (0.72, 0.90, 0.66)]
JASMINE = [(0.36, 0.38, 0.58), (0.60, 0.66, 0.72), (0.92, 0.90, 0.80), (1.0, 0.98, 0.90)]


def parted(c: Clay, st, grey=lambda n, y: False, seed=1, bun=0.40, flowers=0, mat="hair", loose=2):
    """Hair parted in the middle and drawn back over the ears into a bun."""
    rng = np.random.default_rng(seed)
    c.blob((-0.22, 0, 0.38), (0.97, 0.80, 0.86), mat=mat, k=0.0)
    b = vec(-1.12, 0, 0.18)
    front = [(0.64, 0.015, 0.88), (0.57, 0.40, 0.76), (0.36, 0.69, 0.42), (-0.12, 0.835, 0.14), (-0.70, 0.62, 0.06)]
    crown = [(-0.62, 0.015, 1.12), (-0.66, 0.34, 1.02), (-0.70, 0.62, 0.72), (-0.86, 0.60, 0.42), (-1.02, 0.34, 0.26)]
    for y in (-1, 1):
        for n in range(11):
            u = n / 10
            pts = [np.array(p) * (1 - u) + np.array(q) * u for p, q in zip(front, crown)]
            pts = [vec(p[0], y * p[1], p[2]) * (1.0 + rng.normal(0, 0.006)) + vec(0, 0, 0.02) for p in pts] + [b + vec(0.1, y * 0.12, 0)]
            m = "grey" if grey(n, y) else mat
            c.curve(pts, (0.035, 0.075, 0.085, 0.085, 0.075, 0.04), mat=m, k=0.03, n=18)
            st.append((c._p(pts), 0.08, 12, (mat, "grey")))
        for n in range(loose):
            z = rng.uniform(-0.1, 0.1)
            pts = [(0.55, y * 0.52, 0.62), (0.52, y * 0.74, 0.30 + z), (0.36, y * 0.80, -0.05 + z), (0.42, y * 0.76, -0.30 + z)]
            c.curve(pts, (0.02, 0.022, 0.016, 0.005), mat=mat, k=0.01, n=12)
    c.blob(b + vec(-0.16, 0, 0), (0.34 * bun / 0.4, bun, bun), mat=mat, k=0.03)
    for n in range(5):
        a = np.linspace(0, 2 * np.pi, 9) + n
        ring = [b + vec(-0.10 - 0.05 * n, np.cos(t) * bun * (1.02 - 0.17 * n), np.sin(t) * bun * (1.02 - 0.17 * n)) for t in a]
        c.curve(ring, 0.085, mat=mat, k=0.03, n=20)
        st.append((c._p(ring), 0.08, 8, (mat,)))
    for n in range(flowers):
        t = n / flowers * 2 * np.pi
        for d in (0.0, 0.5):
            c.blob(b + vec(0.02 + rng.normal(0, 0.03), np.cos(t + d * 0.15) * (bun + 0.09 + d * 0.13), np.sin(t + d * 0.15) * (bun + 0.09 + d * 0.13)),
                   (0.075, 0.075, 0.075), mat="flower", k=0.0)


def sari(c: Clay, lean=0.0, folds=6, hem="hem"):
    """A cotton sari: pleats over the sitter's left shoulder, falling across to the right."""
    c.blob((0.14, 0.05, -2.45), (0.72, 1.05, 0.88), mat="sari", k=0.10)
    for n in range(folds):
        u = n / (folds - 1)
        a = [(-0.70, -1.02 + 0.30 * u, -1.62 + 0.16 * u), (-0.16, -1.04 + 0.46 * u, -1.38 + 0.03 * u), (0.38, -0.80 + 0.50 * u, -1.78 - 0.02 * u),
             (0.66, -0.20 + 0.62 * u, -2.18 - 0.05 * u), (0.62, 0.55 + 0.7 * u, -2.62 + 0.05 * u)]
        c.curve(a, (0.12, 0.12, 0.11, 0.12, 0.14), mat=hem if n == folds - 1 else "sari", k=0.035, n=18)


def earrings(c: Clay, info, y, drop=0.0):
    c.blob((-0.06, y * 0.86, -0.33), (0.05, 0.05, 0.05), mat="gold", k=0.0)
    c.blob((-0.06, y * 0.87, -0.46 - drop), (0.085, 0.085, 0.075), mat="gold", k=0.02)
    for n in range(6):
        t = n / 6 * 6.283
        c.blob((-0.06 + 0.075 * np.cos(t), y * 0.87 + 0.075 * np.sin(t), -0.555 - drop), 0.024, mat="gold", k=0.0)


def chain(c: Clay, r=0.034, low=-1.98, wide=0.62, bead=0, mat="gold"):
    pts = [(-0.60, 0.0, -1.16), (-0.30, wide, -1.34), (0.22, wide * 0.80, -1.68), (0.50, 0.0, low), (0.22, -wide * 0.80, -1.68), (-0.30, -wide, -1.34), (-0.60, 0.0, -1.16)]
    c.curve(pts, r, mat=mat, k=0.0, n=34)
    if bead:
        from bake.faces_clay import spline
        for p in spline(pts, bead)[1:-1]:
            c.blob(p, r * 1.75, mat=mat, k=0.0)


def kamala() -> Sitter:
    f = Face(age=0.55, weight=0.62, brow=0.72, jaw=0.96, chin=0.95, cheek=1.0, nose=0.90, nose_w=1.08, hook=0.15, lips=1.12,
             lid=(17, 15), low=(12, 12), gaze=(27, 3), slant=3, eye=1.08, hair_brow=0.85,
             brow_in=(-0.10, -0.05), brow_mid=(0.05, 1.15), brow_out=(-0.25, 0.35), smile=(-0.55, -0.35), wide=0.96, neck=0.98)
    c, R, st, at = Clay(), pose(turn=-8, nod=-3, tilt=5), [], vec(0.0, 0, 0.0)
    c.frame(R, at)
    info = head(c, f)
    parted(c, st, grey=lambda n, y: y == 1 and n in (1, 2), seed=2, bun=0.46, flowers=26)
    for y in (-1, 1):
        earrings(c, info, y)
    c.blob(info["tip"] + vec(-0.10, 0.165, 0.0), 0.030, mat="gold", k=0.0)
    c.frame()
    neck(c, f, wide=0.98, cloth="blouse")
    sari(c)
    chain(c, 0.026, -1.86, 0.60)
    return Sitter(
        c, info, View(217, 2), [(-0.42, 0.72, 0.78), (0.86, 0.30, -0.50), (0.78, 0.0, 0.55)],
        skin=[(0.11, 0.04, 0.20), (0.27, 0.08, 0.24), (0.56, 0.18, 0.18), (0.82, 0.38, 0.17), (0.96, 0.62, 0.34), (1.0, 0.86, 0.62)],
        coats=dict(hair=(HAIR, 0.35), grey=(GREY, 0.4), brow=(HAIR, 0.1), lash=LASH, gold=GOLD, flower=(JASMINE, 0.0),
                   blouse=[(0.22, 0.03, 0.20), (0.46, 0.05, 0.22), (0.78, 0.16, 0.24), (0.96, 0.46, 0.32)],
                   sari=(TEALS, 0.1), hem=GOLD),
        rim=(1.0, 0.55, 0.16), fill=(0.04, 0.44, 0.42), blush=0.8, centre=(0.505, 0.455), scale=131, strands=st,
        back=lambda p: backdrop(p, [(0.36, 0.09, 0.12), (0.62, 0.20, 0.08), (0.22, 0.05, 0.18), (0.80, 0.36, 0.08)],
                                [(0.98, 0.74, 0.30), (0.10, 0.55, 0.52), (1.0, 0.88, 0.58)], -1.25, side=0.84),
        extra=dict(rot=R, at=at))


def amma() -> Sitter:
    f = Face(age=0.86, weight=0.36, brow=0.60, jaw=0.84, chin=0.84, cheek=1.08, nose=0.82, nose_w=0.96, hook=0.1, lips=0.84,
             lid=(23, 23), low=(8, 8), gaze=(29, 2), slant=-4, eye=1.16, hair_brow=0.58,
             brow_in=(1.15, 1.15), brow_mid=(0.25, 0.25), brow_out=(-0.65, -0.65), smile=(0.50, 0.50), wide=0.98, neck=0.84)
    c, R, st, at = Clay(), pose(turn=2, nod=9, tilt=-10), [], vec(0.06, -0.02, -0.06)
    c.frame(R, at)
    info = head(c, f)
    parted(c, st, grey=lambda n, y: False, seed=6, bun=0.38, mat="grey", loose=4)
    c.blob((-0.06, 0.87, -0.36), 0.045, mat="gold", k=0.0)
    c.frame()
    neck(c, f, wide=0.86, cloth="blouse")
    sari(c, folds=7, hem="hem")
    chain(c, 0.020, -1.80, 0.54)
    return Sitter(
        c, info, View(213, 3), [(0.46, 0.40, 0.80), (-0.86, 0.40, -0.44), (-0.80, 0.10, 0.50)],
        skin=[(0.13, 0.05, 0.24), (0.32, 0.09, 0.27), (0.64, 0.21, 0.20), (0.92, 0.45, 0.19), (1.0, 0.70, 0.36), (1.0, 0.90, 0.66)],
        coats=dict(hair=(GREY, 0.2), grey=(GREY, 0.25), brow=(GREY[:4], 0.0), lash=LASH, gold=GOLD,
                   blouse=[(0.12, 0.08, 0.28), (0.16, 0.16, 0.42), (0.30, 0.36, 0.55), (0.80, 0.60, 0.48)],
                   sari=([(0.24, 0.05, 0.26), (0.46, 0.10, 0.30), (0.76, 0.26, 0.34), (0.96, 0.52, 0.42), (1.0, 0.82, 0.66)], 0.0), hem=GOLD),
        rim=(0.42, 0.56, 0.95), fill=(0.16, 0.24, 0.56), under=(0.70, 0.24, 0.12), blush=0.9, centre=(0.49, 0.455), scale=132, strands=st,
        back=lambda p: backdrop(p, [(0.10, 0.09, 0.28), (0.20, 0.10, 0.34), (0.08, 0.16, 0.38), (0.38, 0.14, 0.36)],
                                [(0.98, 0.58, 0.28), (0.90, 0.34, 0.30), (1.0, 0.80, 0.50)], 1.25, side=0.80),
        extra=dict(rot=R, at=at))


def kesavan() -> Sitter:
    f = Face(age=0.55, weight=1.0, brow=1.25, jaw=1.10, chin=1.10, cheek=1.15, nose=1.0, nose_w=1.45, hook=0.1, lips=1.15,
             lid=(16, 18), low=(8, 8), gaze=(18, -2), slant=8, eye=1.0, hair_brow=1.7,
             brow_in=(-0.8, -0.8), brow_mid=(0.5, 0.9), brow_out=(0.7, 0.8), smile=(1.2, 1.35), wide=1.36, open=0.24, neck=1.30, ear=1.05)
    c, R, st, at = Clay(), pose(turn=-6, nod=-8, tilt=6), [], vec(0.02, 0, 0.0)
    c.frame(R, at)
    info = head(c, f)
    # three tufts, like the three eyes of a coconut
    rng = np.random.default_rng(3)
    for (x, y, z), lean in (((0.42, 0.0, 1.05), (0.25, 0.0)), ((-0.18, 0.44, 1.05), (-0.05, 0.30)), ((-0.18, -0.44, 1.05), (-0.05, -0.30))):
        for n in range(11):
            a, s = rng.uniform(0, 6.28), rng.uniform(0.05, 0.22)
            p0 = vec(x + 0.05 * np.cos(a), y + 0.05 * np.sin(a), z)
            p1 = p0 + vec(np.cos(a) * s * 0.6 + lean[0] * 0.4, np.sin(a) * s * 0.6 + lean[1] * 0.4, 0.22)
            p2 = p0 + vec(np.cos(a) * s * 1.5 + lean[0], np.sin(a) * s * 1.5 + lean[1], rng.uniform(0.28, 0.48))
            c.curve([p0, p1, p2], (0.05, 0.045, 0.008), mat="hair", k=0.015, n=8)
            st.append((c._p([p0, p1, p2]), 0.03, 3, ("hair",)))
    moustache(c, info, 1.45, 1.75, 1.25, 1.0, strands_=st, locks=8, lift=0.075)
    round_glasses(c, info)
    c.frame()
    neck(c, f, wide=1.30, cloth="shirt")
    c.blob((0.18, 0, -2.45), (0.86, 0.62, 0.95), mat="skin", k=0.08)
    shirt(c, "shirt", open_=0.95, lean=0.02, z=-0.06)
    for r_, low_, beads in ((0.040, -1.98, 34), (0.060, -2.24, 26)):
        pts = [(-0.30, 0.74, -1.32), (0.42, 0.60, -1.70), (0.86, 0.36, low_ + 0.16), (1.02, 0.0, low_), (0.86, -0.36, low_ + 0.16), (0.42, -0.60, -1.70), (-0.30, -0.74, -1.32)]
        c.curve(pts, r_ * 0.8, mat="gold", k=0.0, n=30)
        for p in spline(pts, beads):
            c.blob(p, r_ * 1.5, mat="gold", k=0.0)
    return Sitter(
        c, info, View(216, -7), [(0.35, -0.42, 0.80), (-0.80, 0.55, -0.35), (-0.72, 0.60, 0.42)],
        skin=[(0.13, 0.03, 0.18), (0.30, 0.06, 0.20), (0.58, 0.15, 0.12), (0.88, 0.38, 0.09), (0.98, 0.66, 0.20), (0.98, 0.92, 0.50)],
        coats=dict(hair=(HAIR, 0.3), tash=(HAIR, 0.45), brow=(HAIR, 0.1), lash=LASH, gold=GOLD, frame=GOLD, shirt=(WHITE, 0.0), lens=dark_lens,
                   tooth=[(0.36, 0.22, 0.32), (0.72, 0.60, 0.46), (1.0, 0.92, 0.70)], mouth=[(0.10, 0.01, 0.06), (0.28, 0.02, 0.07), (0.45, 0.05, 0.08)],
                   tongue=[(0.24, 0.03, 0.10), (0.62, 0.12, 0.16), (0.88, 0.30, 0.26)]),
        rim=(0.80, 0.24, 0.72), fill=(0.22, 0.10, 0.44), under=(0.95, 0.55, 0.12), stubble=0.35, centre=(0.49, 0.455), scale=122, strands=st,
        back=lambda p: backdrop(p, [(0.10, 0.20, 0.10), (0.18, 0.34, 0.10), (0.06, 0.12, 0.16), (0.40, 0.48, 0.08)],
                                [(0.92, 0.80, 0.16), (0.50, 0.08, 0.40), (0.98, 0.50, 0.12)], -0.55, side=0.86),
        extra=dict(rot=R, at=at))


def dark_lens(r, s, L, P):
    n = r.normal
    return ramp(np.clip(n[..., 1] * 0.8 + 0.25 * n[..., 0] + 0.5, 0, 1),
                [(0.0, (0.95, 0.62, 0.12)), (0.22, (0.70, 0.18, 0.10)), (0.36, (0.10, 0.02, 0.10)), (0.75, (0.05, 0.02, 0.10)), (0.86, (0.55, 0.16, 0.50)), (1.0, (0.90, 0.60, 0.85))])


def round_glasses(c: Clay, info):
    """Small round dark glasses that leave the eyebrows free to act."""
    for y in (-1, 1):
        R = rz(y * 14) @ ry(4)
        o = vec(0.965, y * 0.33, 0.0)
        ring = [o + R @ vec(0.0, 0.215 * np.cos(t), 0.205 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 13)]
        c.curve(ring, 0.020, mat="frame", k=0.0, n=26)
        c.blob(o + R @ vec(-0.04, 0, 0), (0.06, 0.205, 0.195), rot=R, mat="lens", k=0.0)
        c.curve([o + R @ vec(-0.02, y * 0.215, 0.03), (0.55, y * 0.74, 0.05), (0.02, y * 0.86, 0.06)], 0.020, mat="frame", k=0.0, n=8)
    c.curve([(0.985, -0.12, 0.03), (1.03, 0, 0.07), (0.985, 0.12, 0.03)], 0.020, mat="frame", k=0.0, n=8)


def husk() -> Sitter:
    f = Face(age=0.08, weight=0.05, brow=0.70, jaw=0.80, chin=0.82, cheek=1.0, nose=1.16, nose_w=0.92, hook=0.9, lips=0.95,
             lid=(38, 30), low=(21, 17), gaze=(22, 7), slant=-3, eye=1.26, hair_brow=0.85,
             brow_in=(1.5, 1.1), brow_mid=(1.3, -0.35), brow_out=(0.2, -0.9), smile=(0.1, -0.75), wide=0.84, open=0.12, neck=0.74, ear=1.38)
    c, R, st, at = Clay(), pose(turn=-4, nod=-2, tilt=9), [], vec(0.04, 0, 0.02)
    c.frame(R, at)
    info = head(c, f)
    shell(c, st)
    for y in (-1, 1):                                                  # a moustache that has not quite arrived
        for n in range(16):
            u = n / 15 + np.random.default_rng(n).normal(0, 0.03)
            p = vec(0.965 - 0.12 * u * u, y * (0.03 + 0.27 * u), info["tip"][2] - 0.185 - 0.055 * u)
            c.curve([p, p + vec(0.015, y * 0.045, -0.055)], (0.008, 0.003), mat="tash", k=0.0, n=4)
        c.curve([(0.42, y * 0.62, 0.46), (0.34, y * 0.72, 0.18), (0.30, y * 0.74, -0.12)], (0.07, 0.05, 0.01), mat="hair", k=0.02)
    c.frame()
    neck(c, f, wide=0.80, cloth="shirt")
    c.blob((0.02, 0, -2.25), (0.62, 0.42, 0.75), mat="skin", k=0.05)
    shirt(c, "shirt", open_=0.45, lean=0.0)
    return Sitter(
        c, info, View(214, 0), [(0.30, 0.80, 0.62), (-0.90, 0.10, -0.40), (-0.70, -0.10, 0.60)],
        skin=[(0.10, 0.05, 0.20), (0.24, 0.09, 0.22), (0.52, 0.20, 0.16), (0.80, 0.42, 0.18), (0.96, 0.66, 0.34), (1.0, 0.88, 0.58)],
        coats=dict(hair=(HAIR, 0.3), tash=(HAIR, 0.0), brow=(HAIR, 0.1), lash=LASH,
                   husk=([(0.12, 0.04, 0.14), (0.26, 0.10, 0.14), (0.48, 0.25, 0.12), (0.74, 0.47, 0.20), (0.96, 0.78, 0.42)], 0.0),
                   rimhusk=([(0.30, 0.16, 0.24), (0.60, 0.42, 0.34), (0.90, 0.80, 0.58), (1.0, 0.95, 0.80)], 0.0),
                   shirt=([(0.07, 0.09, 0.17), (0.12, 0.22, 0.18), (0.28, 0.42, 0.16), (0.56, 0.64, 0.24), (0.86, 0.86, 0.48)], 0.0),
                   tooth=[(0.36, 0.26, 0.36), (0.74, 0.64, 0.52), (1.0, 0.94, 0.78)], mouth=[(0.09, 0.01, 0.07), (0.26, 0.03, 0.08), (0.42, 0.06, 0.10)],
                   tongue=[(0.24, 0.03, 0.10), (0.60, 0.14, 0.18), (0.84, 0.32, 0.28)]),
        rim=(0.62, 0.86, 0.36), fill=(0.10, 0.30, 0.50), blush=1.3, stubble=0.0, centre=(0.48, 0.48), scale=130, strands=st,
        back=lambda p: backdrop(p, [(0.09, 0.20, 0.24), (0.16, 0.28, 0.20), (0.10, 0.12, 0.26), (0.30, 0.40, 0.18)],
                                [(0.90, 0.62, 0.24), (0.62, 0.24, 0.14), (0.98, 0.80, 0.42)], 0.9, side=0.80),
        extra=dict(rot=R, at=at))


def shell(c: Clay, st, seed=5):
    """Half a coconut shell worn as a helmet: hairy, slightly too small, with a tuft."""
    rng = np.random.default_rng(seed)
    R = ry(-9)
    o = vec(-0.12, 0, 0.47)
    c.cap(o, 1.06, R @ vec(0, 0, 1), 0.0, mat="husk", k=0.0, round=0.05)
    t = np.linspace(0, 2 * np.pi, 17)
    ring = [o + R @ vec(1.03 * np.cos(a), 1.03 * np.sin(a), 0.0) for a in t]
    c.curve(ring, 0.055, mat="rimhusk", k=0.0, n=40)
    for n in range(95):
        a, b = rng.uniform(0, 6.283), rng.uniform(0.02, 1.35)
        path = []
        for u in np.linspace(0, 1, 5):
            bb, aa = b - 0.42 * (u - 0.5), a + rng.normal(0, 0.05)
            rad = 1.075 + 0.05 * u + (0.08 * max(0, u - 0.6) if n % 4 == 0 else 0)
            path.append(o + R @ vec(np.cos(bb) * np.cos(aa), np.cos(bb) * np.sin(aa), np.sin(bb)) * rad)
        c.curve(path, (0.016, 0.034, 0.030, 0.022, 0.005), mat="husk", k=0.012, n=8)
    for n in range(260):                                               # painted fibres between the modelled ones
        a, b = rng.uniform(0, 6.283), rng.uniform(0.0, 1.45)
        path = []
        for u in np.linspace(0, 1, 4):
            bb, a = b - 0.34 * (u - 0.5), a + rng.normal(0, 0.05)
            path.append(o + R @ vec(np.cos(bb) * np.cos(a), np.cos(bb) * np.sin(a), np.sin(bb)) * 1.08)
        st.append((c._p(path), 0.02, 2, ("husk",)))
    top = o + R @ vec(0, 0, 1.04)
    for n in range(22):
        a, s = rng.uniform(0, 6.283), rng.uniform(0.05, 0.34)
        pts = [top, top + vec(np.cos(a) * s * 0.4, np.sin(a) * s * 0.4, 0.20), top + vec(np.cos(a) * s * 1.2 - 0.08, np.sin(a) * s * 1.2, rng.uniform(0.28, 0.50))]
        c.curve(pts, (0.05, 0.035, 0.006), mat="husk", k=0.01, n=8)
        st.append((c._p(pts), 0.03, 3, ("husk",)))


def twin() -> Sitter:
    f = Face(age=0.30, weight=0.10, brow=1.25, jaw=1.10, chin=1.15, cheek=1.15, nose=1.02, hook=0.6, nose_w=0.98, lips=0.85,
             lid=(15, 15), low=(9, 9), gaze=(25, 2), slant=11, eye=1.02, hair_brow=1.30,
             brow_in=(-0.8, -0.8), brow_mid=(0.0, 0.1), brow_out=(0.6, 0.9), smile=(-0.1, 0.0))
    c, R, st, at = Clay(), pose(turn=-3, nod=7, tilt=0), [], vec(0.06, 0, 0.0)
    c.frame(R, at)
    info = head(c, f)
    quiff(c, st, height=1.05, seed=9, loose=1)
    moustache(c, info, 1.25, 1.95, 1.75, 1.0, strands_=st, locks=8, lift=0.05)
    c.frame()
    neck(c, f, wide=1.14, cloth="shirt")
    c.blob((0.16, 0, -2.40), (0.66, 0.56, 0.95), mat="collar", k=0.05)
    c.curve([(0.44, 0, -1.62), (0.72, 0, -1.86), (0.86, 0.0, -2.5)], (0.10, 0.12, 0.17), mat="black", k=0.02, n=8)          # tie
    c.blob((0.42, 0, -1.58), (0.10, 0.12, 0.10), mat="black", k=0.02)
    for y in (-1, 1):                                                  # a high white collar, sharp lapels with dark piping
        c.curve([(-0.74, 0, -0.98), (-0.60, y * 0.46, -1.02), (-0.24, y * 0.64, -1.12), (0.16, y * 0.44, -1.32), (0.36, y * 0.12, -1.50)], (0.12, 0.13, 0.13, 0.12, 0.07), mat="collar", k=0.05, n=16)
        c.blob((0.36, y * 0.30, -1.60), (0.05, 0.13, 0.24), rot=rx(y * 46) @ ry(-24) @ rz(y * 20), mat="collar", k=0.03)
        edge = [(-0.40, y * 0.92, -1.30), (0.12, y * 0.92, -1.56), (0.50, y * 0.72, -1.96), (0.80, y * 0.26, -2.75)]
        c.curve(edge, (0.10, 0.14, 0.17, 0.17), mat="shirt", k=0.05, n=14)
        c.curve([(a + 0.09, b - y * 0.13, z + 0.03) for a, b, z in edge], 0.028, mat="black", k=0.0, n=14)
        c.curve([(0.30, y * 0.84, -1.70), (0.36, y * 1.10, -1.82), (0.50, y * 0.98, -2.02), (0.66, y * 0.62, -2.60)], 0.022, mat="black", k=0.0, n=14)
    return Sitter(
        c, info, View(218, -2), [(-0.72, 0.52, 0.46), (0.88, 0.10, -0.45), (0.80, -0.20, 0.55)],
        skin=[(0.06, 0.03, 0.13), (0.15, 0.08, 0.22), (0.31, 0.19, 0.27), (0.50, 0.35, 0.33), (0.70, 0.56, 0.45), (0.90, 0.88, 0.74)],
        coats=dict(hair=(HAIR, 0.45), tash=(HAIR, 0.5), brow=(HAIR, 0.1), lash=LASH, shirt=(WHITE, 0.0), collar=(WHITE, 0.0),
                   black=[(0.05, 0.01, 0.07), (0.16, 0.02, 0.10), (0.36, 0.04, 0.10), (0.60, 0.10, 0.12)]),
        rim=(1.0, 0.16, 0.10), fill=(0.42, 0.03, 0.10), under=(0.36, 0.02, 0.14), shine=(0.86, 0.96, 1.0), iris=(0.30, 0.42, 0.44),
        stubble=0.3, blush=0.25, centre=(0.47, 0.515), scale=128, strands=st,
        back=lambda p: backdrop(p, [(0.26, 0.02, 0.08), (0.46, 0.04, 0.08), (0.12, 0.02, 0.12), (0.66, 0.08, 0.08)],
                                [(0.92, 0.18, 0.10), (0.06, 0.20, 0.30), (0.98, 0.46, 0.20)], -0.75, side=0.80),
        extra=dict(rot=R, at=at))
