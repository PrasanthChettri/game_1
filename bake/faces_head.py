"""One detailed, invented head with parameters, in portrait clay (bake/faces_clay.py).

    c = Clay(); eyes = head(c, Look(age=0.6, weight=0.4, ...))

Units are decimetres; the origin is between the ears at eye height, the face
looks along +x and +y is the sitter's right-hand side.
Pairs are (sitter's left, sitter's right).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from bake.faces_clay import Clay
from bake.sdf import rx, ry, rz, unit, vec

SIDES = ((0, -1), (1, 1))


@dataclass
class Face:
    age: float = 0.2            # 0 smooth .. 1 deeply lined
    weight: float = 0.25        # 0 gaunt .. 1 very fleshy
    brow: float = 1.0           # size of the brow ridge
    jaw: float = 1.0            # width of the jaw
    chin: float = 1.0
    cheek: float = 1.0          # cheekbones
    nose: float = 1.0           # length
    nose_w: float = 1.0
    hook: float = 0.3           # bump on the bridge
    lips: float = 1.0
    lid: tuple = (26, 26)       # how far the upper lids are open, degrees
    low: tuple = (13, 13)       # the same for the lower lids
    gaze: tuple = (0.0, 0.0)    # eyes right / up, degrees
    slant: float = 6.0          # outer eye corners up, degrees
    eye: float = 1.0            # size of the eyes
    brow_in: tuple = (0.0, 0.0)     # height of inner ends of the eyebrows
    brow_mid: tuple = (0.0, 0.0)
    brow_out: tuple = (0.0, 0.0)
    hair_brow: float = 1.0      # thickness of the eyebrows
    smile: tuple = (0.0, 0.0)   # corners of the mouth up
    wide: float = 1.0           # mouth width
    open: float = 0.0           # mouth open
    neck: float = 1.0
    ear: float = 1.0


def head(c: Clay, f: Face):
    """Sculpt the head. Returns {"eyes": [(centre, radius, gaze)], ...} in head coordinates."""
    W, A = f.weight, f.age
    # -- skull and big planes
    c.blob((-0.16, 0, 0.36), (0.98, 0.77, 0.82), k=0)
    c.blob((0.34, 0, 0.46), (0.52, 0.60, 0.50), k=0.20)
    c.blob((0.30, 0, -0.30), (0.50, 0.48 + 0.10 * W, 0.62), k=0.20)
    jw = 0.56 * f.jaw + 0.13 * W
    for i, y in SIDES:
        c.limb((-0.06, y * 0.62, 0.0), (0.0, y * jw, -0.62), 0.13, 0.13 + 0.05 * W, k=0.16)
        c.limb((0.0, y * jw, -0.62), (0.66, y * 0.17, -1.02), 0.13 + 0.06 * W, 0.14 + 0.03 * W, k=0.18)
        c.limb((0.10, y * 0.40, -0.60), (0.60, y * 0.14, -0.86), 0.24, 0.20, k=0.20)
        c.limb((0.66, y * 0.40, -0.20), (0.20, y * 0.66, -0.08), 0.115 * f.cheek, 0.05, k=0.17)       # cheekbone
        c.blob((0.55, y * (0.38 + 0.08 * W), -0.46), (0.24 + 0.12 * W, 0.20 + 0.10 * W, 0.26 + 0.05 * W), k=0.14)
        if W > 0.4:
            c.blob((0.36, y * (0.46 + 0.10 * W), -0.74), (0.30, 0.20 + 0.10 * W, 0.22), k=0.14)       # jowls
        c.limb((0.83, y * 0.10, 0.20), (0.56, y * 0.56, 0.21), 0.105 * f.brow, 0.075 * f.brow, k=0.12)  # brow ridge
        c.blob((0.10, y * 0.735, 0.30), (0.35, 0.06, 0.26), k=0.14, cut=True)                           # temple
        if W < 0.35:
            c.blob((0.34, y * 0.74, -0.48), (0.30, 0.10, 0.22), k=0.16, cut=True)                       # hollow cheek
    c.blob((0.80, 0, -1.03), (0.17 * f.chin, 0.20 * f.chin, 0.15 * f.chin), k=0.14)
    if W > 0.5:
        c.blob((0.42, 0, -1.12), (0.45, 0.44, 0.20 * W), k=0.16)                                       # double chin
    # -- eye sockets
    for i, y in SIDES:
        c.blob((0.92, y * 0.33, 0.01), (0.19, 0.23, 0.145), k=0.10, cut=True)
        c.blob((0.90, y * 0.18, 0.04), (0.10, 0.08, 0.10), k=0.08, cut=True)
    # -- nose
    L, nw = f.nose, f.nose_w
    tip = vec(0.85 + 0.27 * L, 0, -0.20 - 0.17 * L)
    c.limb((0.86, 0, 0.16), (0.95, 0, 0.02), 0.075, 0.060 * nw, k=0.09)
    c.curve([(0.94, 0, 0.06), (1.00 + 0.06 * f.hook, 0, -0.10), tip + vec(-0.05, 0, 0.03)], (0.060 * nw, 0.072 * nw, 0.095 * nw), mat="skin", k=0.07)
    c.limb((0.82, 0, 0.06), (0.86, 0, tip[2] + 0.02), 0.07, 0.17 * nw, k=0.10)
    c.blob(tip, (0.115, 0.115 * nw, 0.10), k=0.05)
    for i, y in SIDES:
        c.blob(tip + vec(-0.15, y * 0.145 * nw, -0.030), (0.125, 0.070 * nw, 0.085), rot=rz(-y * 12), k=0.045)
        c.limb((0.88, y * 0.13 * nw, 0.02), tip + vec(-0.18, y * 0.12 * nw, 0.02), 0.05, 0.06, k=0.08)
        c.blob(tip + vec(-0.07, y * 0.078 * nw, -0.108), (0.075, 0.038 * nw, 0.045), rot=rz(-y * 20), k=0.03, cut=True)
        c.curve([tip + vec(-0.11, y * 0.225 * nw, 0.05), tip + vec(-0.20, y * 0.240 * nw, 0.04), tip + vec(-0.27, y * 0.215 * nw, -0.06)],
                0.010, mat="skin", k=0.05, cut=True)
    c.limb(tip + vec(-0.04, 0, -0.085), tip + vec(-0.24, 0, -0.13), 0.035, 0.045, k=0.04)
    # -- mouth
    base = tip[2] - 0.13
    mz, mw, op = base - 0.21, 0.27 * f.wide, f.open
    c.blob((0.64, 0, mz + 0.02), (0.30, 0.37, 0.27), k=0.12)
    corner = [vec(0.755, y * mw, mz + 0.10 * f.smile[i] - 0.4 * op * 0.3) for i, y in SIDES]
    for i, y in SIDES:
        up = vec(0.935, y * 0.055, mz + 0.045 + 0.03 * op)
        c.curve([vec(0.930, 0, mz + 0.030 + 0.03 * op), up, vec(0.885, y * mw * 0.6, mz + 0.03 + 0.05 * f.smile[i]), corner[i]],
                (0.052 * f.lips, 0.056 * f.lips, 0.040 * f.lips, 0.012), mat="lip", k=0.035)
        c.curve([vec(0.920, 0, mz - 0.075 - op), vec(0.900, y * mw * 0.45, mz - 0.070 - op * 0.92 + 0.02 * f.smile[i]), corner[i]],
                (0.066 * f.lips, 0.062 * f.lips, 0.012), mat="lip", k=0.035)
        c.blob(corner[i] + vec(0.035, y * 0.05, -0.01), (0.05, 0.035, 0.06), k=0.08, cut=True)
        c.curve([corner[i] + vec(0.03, y * 0.055, 0.03), corner[i] + vec(-0.02, y * 0.10, -0.04 - 0.04 * A)], 0.004 + 0.010 * A, mat="skin", k=0.07, cut=True)
    line = [corner[0] + vec(0.03, 0, 0), vec(0.935, -mw * 0.5, mz - 0.018 + 0.02 * f.smile[0]), vec(0.975, 0, mz - 0.028),
            vec(0.935, mw * 0.5, mz - 0.018 + 0.02 * f.smile[1]), corner[1] + vec(0.03, 0, 0)]
    if op > 0.02:
        c.blob((0.92, 0, mz - 0.02 - op * 0.5), (0.30, mw * 0.86, 0.02 + op * 0.52), mat="mouth", k=0.03, cut=True)
        c.blob((0.62, 0, mz - op * 0.5), (0.16, mw * 1.0, 0.10 + op * 0.6), mat="mouth", k=0)
        for n in range(-4, 5):
            a = n * 0.27
            c.box((0.66 + 0.24 * math.cos(a), 0.27 * math.sin(a) * f.wide, mz - 0.025), (0.030, 0.034, 0.055), rot=rz(math.degrees(a)), mat="tooth", k=0.0, round=0.02)
        c.blob((0.78, 0, mz - 0.08 - op * 0.85), (0.18, mw * 0.6, 0.07), mat="tongue", k=0)
    else:
        c.curve(line, 0.013, mat="lip", k=0.030, n=16, cut=True)
    c.blob((0.92, 0, mz - 0.185 - op), (0.10, 0.18, 0.045), k=0.07, cut=True)                            # under the lip
    c.curve([(0.975, 0, base + 0.02), (0.99, 0, mz + 0.09)], 0.022, mat="skin", k=0.05, cut=True)        # philtrum
    # -- ears
    e = f.ear
    for i, y in SIDES:
        E = lambda x, z, out=0.0: (-0.10 + x * e, y * (0.735 + 0.03 * W + out * e), -0.06 + z * e)
        c.blob(E(0.02, 0.02), (0.13 * e, 0.06, 0.20 * e), k=0.05)
        c.curve([E(0.09, 0.03, 0.03), E(0.10, 0.17, 0.05), E(-0.02, 0.27, 0.09), E(-0.15, 0.18, 0.12), E(-0.15, -0.02, 0.10), E(-0.06, -0.18, 0.06)],
                (0.030, 0.038, 0.042, 0.042, 0.036, 0.030), mat="skin", k=0.03, n=16)
        c.curve([E(-0.05, 0.14, 0.07), E(-0.08, 0.02, 0.09), E(-0.03, -0.10, 0.07)], 0.026, mat="skin", k=0.03)
        c.blob(E(0.01, -0.22, 0.05), (0.075 * e, 0.045, 0.085 * e), k=0.04)
        c.blob(E(0.03, 0.0, 0.10), (0.055 * e, 0.08, 0.080 * e), k=0.04, cut=True)
        c.blob(E(0.115, -0.03, 0.03), (0.035, 0.035, 0.055), k=0.03)
    # -- age and expression lines
    for i, y in SIDES:
        s = f.smile[i]
        fold = 0.010 + 0.020 * A + 0.014 * W + 0.012 * max(0, s)
        c.curve([(0.93, y * 0.25 * nw, tip[2] + 0.03), (0.86, y * (0.36 + 0.04 * s), tip[2] - 0.15), (0.74, y * (0.42 + 0.05 * s), mz - 0.03 - 0.05 * A)],
                (fold * 0.8, fold, fold * 0.4), mat="skin", k=0.085, n=12, cut=True)
        if s > 0.2:
            c.blob((0.72, y * 0.44, -0.30), (0.17, 0.17, 0.14 + 0.02 * s), k=0.10)
        if A > 0.3:
            c.curve([(0.86, y * 0.20, -0.17), (0.86, y * 0.34, -0.215), (0.74, y * 0.50, -0.15)], 0.012 * A, mat="skin", k=0.05, cut=True)
            for n in range(3):                                                                          # crow's feet
                c.curve([(0.62, y * 0.585, 0.00 - 0.05 * n), (0.46, y * 0.69, 0.07 - 0.10 * n)], 0.009 * A, mat="skin", k=0.035, cut=True)
            c.curve([(0.62, y * 0.30, -0.88), (0.44, y * 0.44, -0.80)], 0.02 * A, mat="skin", k=0.08, cut=True)
    if A > 0.25:
        for n, z in enumerate((0.43, 0.56, 0.69)):
            lift = 0.022 * (f.brow_in[0] + f.brow_in[1])
            line_ = []
            for u in np.linspace(-0.44, 0.44, 13):
                v = z + lift * math.cos(u * 3.4) - 0.10 * u * u + 0.010 * math.sin(u * 17 + n * 2)
                line_.append((0.34 + 0.52 * math.sqrt(max(0.05, 1 - (u / 0.60) ** 2 - ((v - 0.46) / 0.50) ** 2)) + 0.004, u, v))
            c.curve(line_, (0.002, 0.014 * A, 0.016 * A, 0.014 * A, 0.002), mat="skin", k=0.040, smooth=False, cut=True)
    frown = -min(f.brow_in)
    if frown > 0.2 or A > 0.5:
        for y in (-1, 1):
            c.curve([(0.96, y * 0.055, 0.30), (0.965, y * 0.050, 0.15)], 0.010 + 0.016 * max(0, frown), mat="skin", k=0.05, cut=True)
    # -- eyes
    out = {"eyes": [], "brows": [], "tip": tip, "mouth": mz, "corner": corner}
    for i, y in SIDES:
        r = 0.150 * f.eye
        ec = vec(0.665, y * 0.325, 0.0)
        R = rz(y * 7) @ rx(-y * f.slant)
        for deg, sgn, mat in ((f.lid[i], 1, "lid"), (-f.low[i], -1, "lid")):
            a = math.radians(deg)
            n = R @ vec(-math.sin(a) * sgn, 0, math.cos(a) * sgn)
            c.cap(ec, r + 0.024, n, 0.0, mat=mat, k=0.035, round=0.014)
        arc = [ec + R @ vec(math.cos(b) * (r + 0.045) * math.cos(t), math.sin(b) * (r + 0.045), math.cos(b) * (r + 0.045) * math.sin(t))
               for t, b in ((math.radians(f.lid[i] + 24), v) for v in (-1.0, -0.5, 0, 0.5, 1.0))]
        c.curve(arc, 0.010 + 0.004 * A, mat="skin", k=0.03, n=12, cut=True)
        bag = [ec + R @ vec(math.cos(b) * (r + 0.05), math.sin(b) * (r + 0.06), -0.10 - 0.05 * math.cos(b)) for b in (-0.9, -0.3, 0.3, 0.9)]
        c.curve(bag, (0.012, 0.030 + 0.035 * A, 0.030 + 0.035 * A, 0.012), mat="skin", k=0.05)
        c.blob(ec, r, mat="eye", k=0)
        look = rz(f.gaze[0]) @ ry(-f.gaze[1]) @ vec(1, 0, 0)
        out["eyes"].append((c._p(ec), r, c.rot @ look))
        lash = [ec + R @ vec(math.cos(b) * (r + 0.026) * math.cos(t), math.sin(b) * (r + 0.026), math.cos(b) * (r + 0.026) * math.sin(t))
                for t, b in ((math.radians(f.lid[i] - 1), v) for v in (-1.2, -0.6, 0, 0.6, 1.25))]
        c.curve(lash, (0.008, 0.017, 0.019, 0.017, 0.008), mat="lash", k=0.0, n=12)
        # -- eyebrow: overlapping short locks
        bi, bm, bo = 0.10 * f.brow_in[i], 0.10 * f.brow_mid[i], 0.10 * f.brow_out[i]
        t = 0.034 * f.hair_brow
        path = [vec(0.955, y * 0.115, 0.185 + bi), vec(0.945, y * 0.27, 0.255 + bm), vec(0.80, y * 0.46, 0.260 + bm * 0.6 + bo * 0.5), vec(0.60, y * 0.60, 0.185 + bo)]
        out["brows"].append(c._p(path))
        for dz, dx, s0 in ((0.0, 0.0, 1.0), (0.028, -0.012, 0.8), (-0.024, 0.006, 0.7)):
            c.curve([p + vec(dx, 0, dz) for p in path], (t * s0 * 0.9, t * s0 * 1.25, t * s0, t * 0.25), mat="brow", k=0.012, n=12)
    return out


def neck(c: Clay, f: Face, wide=1.0, lean=0.0, cloth=None, low=-2.45, bones=0.86):
    """Neck, collar bones and shoulders, in body coordinates. cloth names the material of the shoulders."""
    n, W = f.neck, f.weight
    c.limb((-0.22, 0, -0.55), (-0.34 + lean, 0, -1.65), 0.50 * n, 0.58 * n, k=0.14)
    for y in (-1, 1):
        c.limb((-0.12, y * 0.55 * n, -0.55), (0.14 + lean, y * 0.13, -1.56), 0.09, 0.075, k=0.12)
        c.limb((-0.45, y * 0.42 * n, -0.95), (-0.45 + lean, y * 1.25 * wide, -1.72), 0.26, 0.24, k=0.24)
    c.blob((0.17 + 0.08 * n, 0, -1.20), (0.08, 0.07, 0.11), k=0.12)
    m = cloth or "skin"
    c.blob((-0.30 + lean, 0, low), (0.80 + 0.2 * W, 1.75 * wide, 0.86), mat=m, k=0.14)
    for y in (-1, 1):
        c.blob((-0.38 + lean, y * 1.62 * wide, -2.14), (0.55, 0.56, 0.60), mat=m, k=0.20)
        c.curve([(0.17 + lean, y * 0.17, -1.63), (0.24 + lean, y * 0.50, -1.70), (0.12 + lean, y * bones * wide, -1.70)], (0.07, 0.055, 0.03), mat="skin", k=0.12)
    c.blob((0.24 + lean, 0, -1.60), (0.08, 0.08, 0.08), k=0.08, cut=True)


def pose(turn=0.0, nod=0.0, tilt=0.0):
    """Head rotation: turn towards the sitter's right, nod down, tilt to the right."""
    return rz(turn) @ ry(nod) @ rx(tilt)
