"""The Husk Boys (husk, tank) and Coconut Kesavan, for the city and the brawl.

    python -m bake.foes                          # all five sheets
    python -m bake.foes tank_brawl attack idle   # redo some animations of one sheet
Set ROUGH=1 to paint the brawl at half the detail, about four times as fast; WORKERS=n for more processes.

Poses are dicts for bake/rig.py plus the extra keys listed at FACE_AND_BODY. Every model is
stood on the ground (or hung in the air) by place(), so poses never need to care where feet end up.
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np

from bake import sdf, sheet
from bake.dress import GOLD, HAIR, SKINS, checks
from bake.rig import AHEAD, DOWN, RIGHT, SIDES, UP, Body, mix, pose_joints
from bake.sdf import Model, rx, ry, rz, unit, vec

# -- colours ----------------------------------------------------------------------
MOSS, MOSS_LIGHT = (0.40, 0.54, 0.19), (0.54, 0.66, 0.28)
BANIAN = (0.93, 0.88, 0.72)
BROWN_CLOTH = checks((0.27, 0.17, 0.15), (0.37, 0.24, 0.19), (0.84, 0.72, 0.50), 0.10)
BROWN_FLAP = checks((0.34, 0.21, 0.17), (0.46, 0.30, 0.22), (0.92, 0.80, 0.58), 0.08)
WHITE, CREASE = (0.95, 0.92, 0.84), (0.80, 0.78, 0.76)
SHELL_RIM = (0.98, 0.92, 0.76)
WOOD = (0.80, 0.60, 0.32)
MOUTH, TONGUE = (0.30, 0.05, 0.08), (0.86, 0.34, 0.32)
LENS = (0.05, 0.05, 0.11)

# Pose keys beyond the skeleton's own:
FACE_AND_BODY = dict(
    wrist=0.0,       # stick: 0 square to the forearm, 90 in line with it
    swing=0.0,       # stick: turned sideways
    yell=0.0,        # mouth open 0..1
    wide=0.0,        # eyes popping 0..1
    shut=0.0,        # eyes shut when over 0.5
    gaze=0.0,        # pupils towards the right-hand side -1..1
    brow=0.0,        # +1 furious, -1 worried
    tongue=0.0,      # tongue out 0..1
    hand_l=0.0, hand_r=0.0,          # open hand when over 0.5, else a fist
    curl_l=0.0, curl_r=0.0,          # fingers folding 0..1
    belly=0.0, belly_z=0.0,          # belly pushed forward / up, metres
    puff=0.0,        # chest swelling, metres
    flap=0.0,        # cloth and tails swinging back, metres
    trail=None,      # the pose a moment ago: paints a stroke along the way the stick came
    tuft=0.0,        # hair, tufts and moustache tips swinging back -1..1
    tip=0.0,         # the whole body tipped onto its back, degrees
    roll_=0.0,       # the whole body tipped to its right
    face=0.0,        # the whole body turned towards its right
    skew=0.0,        # helmet or glasses knocked sideways, degrees
)


def fibres(p):
    """Hairy coconut husk: streaks running down from the crown."""
    a = np.arctan2(p[:, 1], p[:, 0])
    v = np.sin(a * 17 + 2.2 * np.sin(p[:, 2] * 38)) + 0.8 * np.sin(a * 31 + p[:, 2] * 55)
    dark, mid, pale = (np.array(c, np.float32) for c in ((0.36, 0.25, 0.15), (0.56, 0.42, 0.24), (0.78, 0.63, 0.38)))
    return np.where((v > 0.75)[:, None], pale, np.where((v < -0.55)[:, None], dark, mid))


class _QuickField(sdf._Field):
    """sdf._Field, but which rays pass near which primitive is worked out per 3 cm cell, not per ray."""
    CELL = 0.03

    def __init__(self, model, P0, direction):
        self.prims, self.n = model.prims, len(P0)
        u = unit(np.cross(direction, (0.31, 0.17, 0.93)))
        v = np.cross(direction, u)
        x, y = P0 @ u, P0 @ v
        x0, y0 = (float(x.min()), float(y.min())) if len(P0) else (0.0, 0.0)
        ix, iy = ((x - x0) / self.CELL).astype(np.int32), ((y - y0) / self.CELL).astype(np.int32)
        wide, tall = (int(ix.max()) + 1, int(iy.max()) + 1) if len(P0) else (1, 1)
        cx = x0 + (np.arange(wide * tall) % wide + 0.5) * self.CELL
        cy = y0 + (np.arange(wide * tall) // wide + 0.5) * self.CELL
        cell = iy * wide + ix
        self.near = []
        for p in self.prims:
            ax, ay, bx, by = float(p.a @ u), float(p.a @ v), float(p.b @ u), float(p.b @ v)
            dx, dy = bx - ax, by - ay
            h = np.clip(((cx - ax) * dx + (cy - ay) * dy) / max(1e-9, dx * dx + dy * dy), 0, 1)
            reach = p.bound + p.k + 0.02 + self.CELL * 0.71
            self.near.append(((cx - ax - h * dx) ** 2 + (cy - ay - h * dy) ** 2 < reach * reach)[cell])


def quicken():
    """Use the quick field in this process. Only the bake workers call it.
    The picture is the same but for a handful of edge pixels, and half as slow to make."""
    sdf._Field = _QuickField
    if os.environ.get("ROUGH"):
        sheet.LOOK["brawl"] = dict(zoom=1, strokes=(12, 6, 3), ink=0.6)


# -- standing, lying and flying --------------------------------------------------------
def _lowest(p):
    """Height of the lowest point of a primitive."""
    z = min(p.a[2], p.b[2])
    if p.kind == "limb":
        return min(p.a[2] - p.r[0], p.b[2] - p.r[1])
    if p.kind == "blob":
        row = (0, 0, 1) if p.rot is None else p.rot[2]
        return z - math.sqrt(sum((c * r) ** 2 for c, r in zip(row, p.r)))
    if p.kind == "box":
        row = (0, 0, 1) if p.rot is None else p.rot[2]
        return z - sum(abs(c) * r for c, r in zip(row, p.r[:3]))
    if p.kind == "ring":
        nz = 1.0 if p.rot is None else p.rot[2][2]
        return z - p.r[0] * math.sqrt(max(0.0, 1 - nz * nz)) - p.r[1]
    ax = unit(p.b - p.a)
    spread = 1 - ax[2] ** 2
    if p.kind in ("cone", "tube"):
        spread -= (1 - p.r[2] ** 2) * p.axis[2] ** 2
    return min(p.a[2] - p.r[0] * math.sqrt(max(0.0, spread)), p.b[2] - p.r[1 if p.kind != "rod" else 0] * math.sqrt(max(0.0, spread)))


def place(m, j, pose, face, radius, middle):
    """Turn the finished figure as a whole, then stand it on z=0, or with pose['air'] hang it in
    the air with its middle 0.95 m up. Returns what bake/sheet.py wants."""
    g = lambda k: float(pose.get(k, 0.0))
    R = pose.get("R")
    if R is None:
        R = rz(g("face")) @ ry(-g("tip")) @ rx(g("roll_"))
    pivot = middle if pose.get("air") else j.pelvis
    m = m.turned(R, pivot)
    if pose.get("air"):
        off = vec(g("x"), 0, 0.95 + g("z")) - pivot
    else:
        low = min(_lowest(p) for p in m.prims if not p.cut and not getattr(p, "loose", False))
        off = vec(g("x") - pivot[0], -pivot[1], g("z") - low)
    face = R @ (vec(*face) - pivot) + pivot + off
    return Model().merge(m, off), [(tuple(float(v) for v in face), radius)]


def loose(p):
    """Mark something that must not hold the body up: a stick, a coconut, a flying rag."""
    p.loose = True
    return p


# -- parts ------------------------------------------------------------------------
def legs(m, j, skin, t, sandal=(0.34, 0.16, 0.09)):
    """Bare legs and sandals, right at any angle (dress.legs assumes he is upright)."""
    for s, _ in SIDES:
        hip, kn, an, Rs, toe = (getattr(j, n + s) for n in ("hip_", "kn_", "an_", "Rs_", "toe_"))
        side = Rs @ RIGHT
        up = np.cross(toe, side)
        m.limb(hip, kn, 0.088 * t, 0.066 * t, skin, k=0.02)
        m.limb(kn, an, 0.064 * t, 0.042 * t, skin, k=0.02)
        m.blob((kn * 0.68 + an * 0.32) - Rs @ vec(0.026 * t, 0, 0), (0.060 * t, 0.056 * t, 0.115), Rs, skin, k=0.03)
        f = 0.75 + 0.25 * t
        m.limb(an - up * 0.03 - toe * 0.03, an + toe * 0.17 * f - up * 0.042, 0.044 * f, 0.040 * f, skin, k=0.02)
        m.limb(an - up * 0.064 - toe * 0.06, an + toe * 0.20 * f - up * 0.064, 0.034 * f, 0.046 * f, sandal)
        m.limb(an + toe * 0.07 - side * 0.045 * f - up * 0.028, an + toe * 0.11 + side * 0.045 * f - up * 0.022, 0.013 * f, color=(0.24, 0.10, 0.06))


def lungi(m, j, w, flap=0.0, cloth=BROWN_CLOTH, front=BROWN_FLAP, belt=(0.92, 0.84, 0.60), hem=0.92):
    """Folded at the knee, tied under the belly."""
    R = j.R
    F = R @ AHEAD
    m.tube(j.pelvis + R @ vec(0, 0, 0.13), j.pelvis + R @ vec(0, 0, -0.12), 0.150 * w, 0.190 * w, flat=0.86, axis=F, color=cloth)
    for s, _ in SIDES:
        hip, kn, Rl = getattr(j, "hip_" + s), getattr(j, "kn_" + s), getattr(j, "Rl_" + s)
        end = hip * (1 - hem) + kn * hem - F * flap * 0.5
        m.tube(hip + Rl @ vec(0, 0, 0.06), end, 0.150 * w, 0.175 * w, flat=0.92, axis=F, color=cloth, k=0.11, round=0.02)
    m.tube(j.pelvis + R @ vec(0.135 * w, 0.03, 0.09), j.pelvis + R @ vec(0.180 * w - flap * 0.4, 0.05, -0.27), 0.10 * w, 0.14 * w, flat=0.30, axis=F, color=front, k=0.01)
    m.tube(j.pelvis + R @ vec(0, 0, 0.095), j.pelvis + R @ vec(0, 0, 0.15), 0.160 * w, 0.152 * w, flat=0.86, axis=F, color=belt, k=0.01, round=0.02)


def hand(m, ha, Rf, y, t, skin, spread=0.0, curl=0.0):
    """A fist, or with spread > 0.5 an open palm with fingers that can fold (curl 0..1)."""
    if spread <= 0.5:
        fist = ha + Rf @ vec(0, 0, -0.05 * t)
        m.blob(fist, (0.066 * t, 0.058 * t, 0.068 * t), Rf, skin, k=0.02)
        for i in range(3):
            m.limb(fist + Rf @ vec((0.034 - i * 0.034) * t, -y * 0.038 * t, -0.040 * t), fist + Rf @ vec((0.036 - i * 0.034) * t, y * 0.030 * t, -0.050 * t), 0.017 * t, color=skin, k=0.008)
        m.limb(fist + Rf @ vec(0.03 * t, -y * 0.03 * t, 0.03 * t), fist + Rf @ vec(0.064 * t, -y * 0.015 * t, -0.026 * t), 0.022 * t, 0.019 * t, skin, k=0.01)
        return
    palm = ha + Rf @ vec(0, 0, -0.050 * t)
    m.blob(palm, (0.056 * t, 0.032 * t, 0.060 * t), Rf, skin, k=0.02)
    for i in range(4):
        fan = (i - 1.5) * 16 * (1 - 0.5 * curl)
        root = palm + Rf @ vec((1.5 - i) * 0.030 * t, 0, -0.045 * t)
        bend = math.radians(95 * curl)
        d = rx(0) @ vec(-math.sin(math.radians(fan)), -y * math.sin(bend), -math.cos(bend) * math.cos(math.radians(fan)))
        m.limb(root, root + Rf @ d * (0.082 - 0.006 * abs(i - 1.4)) * t, 0.019 * t, 0.015 * t, skin, k=0.008)
    m.limb(palm + Rf @ vec(0.035 * t, 0, 0.015 * t), palm + Rf @ vec(0.095 * t, -y * 0.01 * t, -0.030 * t), 0.021 * t, 0.017 * t, skin, k=0.01)


def arms(m, j, pose, skin, t, shirt=None, sleeve=0.55, grow=1.0):
    """Bare or short-sleeved arms with cartoon hands (grow scales the hands)."""
    for s, y in SIDES:
        sh, el, ha, Ru, Rf = (getattr(j, n + s) for n in ("sh_", "el_", "ha_", "Ru_", "Rf_"))
        m.limb(sh, el, 0.074 * t, 0.056 * t, skin, k=0.03)
        if shirt is not None:
            m.limb(sh, sh * 0.7 + el * 0.3, 0.096 * t, 0.092 * t, shirt, k=0.05)
            m.tube(sh * 0.75 + el * 0.25, sh * (1 - sleeve) + el * sleeve, 0.096 * t, 0.114 * t, color=shirt, k=0.03)
        m.limb(el, ha, 0.057 * t, 0.042 * t, skin, k=0.02)
        m.blob(el * 0.7 + ha * 0.3, (0.060 * t, 0.060 * t, 0.095), Rf, skin, k=0.03)
        hand(m, ha, Rf, y, t * grow, skin, pose.get("hand_" + s, 0), pose.get("curl_" + s, 0))


def grip(j, pose, t, grow=1.0):
    """Where the right fist holds a stick, and which way the stick points."""
    d = j.Rf_r @ rz(-pose.get("swing", 0)) @ ry(pose.get("wrist", 0)) @ AHEAD
    return j.ha_r + j.Rf_r @ vec(0.012, 0, -0.055 * t * grow), d


def smear(m, path, r):
    """One dry brush stroke along the path of something fast, thickest where it is now."""
    n = len(path) - 1
    for i in range(n):
        a, b = (i / n) ** 1.5, ((i + 1) / n) ** 1.5
        loose(m.limb(path[i], path[i + 1], 0.004 + r * a, 0.004 + r * b, (0.98, 0.90, 0.68), k=0.0, emit=0.75))


class Head:
    """A caricature head: shares its local coordinates with every part put on it."""

    def __init__(self, j, size, forward=0.0):
        self.H, self.z = j.Rh, size
        self.at = j.head + j.Rh @ vec(0.01 + forward, 0, 0.035 + 0.075 * (size - 1.28))

    def q(self, x, y, up):
        return self.at + self.H @ vec(x * self.z, y * self.z, up * self.z)

    def r(self, *v):
        return tuple(c * self.z for c in v)


def skull(m, j, h, skin, neck=1.0, nose=1.0, ears=1.0, jowl=0.0):
    q, r, H, z = h.q, h.r, h.H, h.z
    m.limb(j.throat + j.Rt @ vec(0, 0, -0.02), q(-0.012, 0, -0.07), 0.075 * neck, 0.070 * neck, skin, k=0.03)
    m.blob(q(0, 0, 0.02), r(0.112, 0.096, 0.122), H, skin, k=0.02)
    m.blob(q(0.034, 0, -0.062), r(0.086 + jowl * 0.3, 0.080 + jowl, 0.074 + jowl * 0.3), H, skin, k=0.05)
    m.blob(q(0.080, 0, -0.112), r(0.036, 0.042, 0.030), H, skin, k=0.03)
    if jowl:
        m.blob(q(0.030, 0, -0.135), r(0.085, 0.085 + jowl, 0.042), H, skin, k=0.03)
    n = nose
    m.limb(q(0.100, 0, 0.030), q(0.128 + 0.018 * n, 0, -0.020), 0.016 * z, 0.022 * z * n, skin, k=0.02)
    m.blob(q(0.126 + 0.022 * n, 0, -0.026), r(0.026 * n, 0.026 * n, 0.023 * n), H, tuple(c * f for c, f in zip(skin, (1.18, 0.98, 0.95))), k=0.015)
    for y in (-1, 1):
        m.blob(q(0.124, y * 0.024 * n, -0.030), r(0.014, 0.014, 0.013), H, skin, k=0.012)
        m.blob(q(-0.008, y * (0.096 + 0.014 * ears), 0.0), r(0.014 + 0.012 * ears, 0.016, 0.026 + 0.012 * ears), H @ rz(-y * 28), skin, k=0.01)
        m.blob(q(0.062, y * 0.057, -0.032), r(0.034, 0.032, 0.030), H, skin, k=0.03)


def eyes(m, h, pose, big=1.0, brows=1.0):
    """Goggling eyes: the comedy lives here."""
    q, r, H, z = h.q, h.r, h.H, h.z
    wide, anger, gaze = pose.get("wide", 0), pose.get("brow", 0), pose.get("gaze", 0)
    b = big * (1 + 0.35 * wide)
    for y in (-1, 1):
        lift = 0.054 + 0.020 * wide
        m.limb(q(0.116, y * 0.016, lift - 0.016 * anger), q(0.096, y * 0.074, lift + 0.012 * anger), 0.013 * z * brows, 0.009 * z * brows, HAIR, k=0.004)
        if pose.get("shut", 0) > 0.5:
            m.limb(q(0.118, y * 0.022, 0.012), q(0.112, y * 0.044, 0.004), 0.008 * z, color=HAIR)
            m.limb(q(0.112, y * 0.044, 0.004), q(0.094, y * 0.066, 0.012), 0.008 * z, color=HAIR)
            continue
        m.blob(q(0.098, y * 0.043, 0.016), r(0.022, 0.030 * b, 0.026 * b), H @ rz(y * 16), (0.97, 0.94, 0.86), spec=0.5, emit=0.45)
        m.blob(q(0.117, y * 0.041 + gaze * 0.011, 0.014), r(0.009, 0.0115, 0.0125), H @ rz(y * 16), (0.09, 0.05, 0.05))


def mouth(m, h, pose, x=0.106, up=-0.090, wide=1.0):
    q, r, H, z = h.q, h.r, h.H, h.z
    o, out = max(0.0, pose.get("yell", 0)), pose.get("tongue", 0)
    if o < 0.12:
        m.limb(q(x, -0.026 * wide, up), q(x, 0.026 * wide, up + 0.004), 0.010 * z, color=(0.50, 0.18, 0.16), k=0.006)
    else:
        m.blob(q(x - 0.004, 0, up - 0.022 * o), r(0.024, 0.036 * wide * (0.7 + 0.4 * o), 0.012 + 0.040 * o), H, MOUTH)
        m.limb(q(x + 0.012, -0.020 * wide, up + 0.012 * o), q(x + 0.012, 0.020 * wide, up + 0.012 * o), 0.0095 * z, color=(0.97, 0.93, 0.82))
    if out > 0.1:
        m.limb(q(x + 0.006, 0.006, up - 0.012 - 0.02 * o), q(x + 0.022 + 0.03 * out, 0.016, up - 0.030 - 0.050 * out), 0.015 * z, 0.019 * z, TONGUE, k=0.004)


def helmet(m, h, radius, up, pose, back=0.0, seed=0):
    """Half a coconut shell worn as a helmet. Add it to the model FIRST: hollowing it out carves everything before it."""
    q, z = h.q, h.z
    H = h.H @ ry(-7 + back) @ rx(pose.get("skew", 0))
    c, R = q(-0.012, 0, up), radius * z
    sway = pose.get("tuft", 0)
    m.blob(c, (R * 1.04, R, R * 1.02), H, fibres, k=0, spec=0.05)
    m._add("box", c - H @ vec(0, 0, R * 0.92), c - H @ vec(0, 0, R * 0.92), (R * 1.3, R * 1.3, R * 0.80, 0.0), H, (0, 0, 0), 0.0, cut=True, bound=R * 2.1)
    m.ring(c - H @ vec(0, 0, R * 0.11), R * 0.985, 0.019 * z, H, SHELL_RIM)
    top = c + H @ vec(0, 0, R * 0.96)
    for i, (a, lean, tall) in enumerate(((0, 10, 1.25), (72, 38, 0.95), (150, 44, 1.0), (215, 40, 0.9), (290, 42, 1.05))):
        d = H @ rz(a + seed) @ vec(math.sin(math.radians(lean)), 0, math.cos(math.radians(lean))) - h.H @ AHEAD * 0.7 * sway
        m.limb(top - H @ vec(0, 0, 0.02), top + unit(d) * 0.080 * z * tall, 0.021 * z, 0.005 * z, (0.80, 0.66, 0.40), k=0.012)
    for i in range(9):                                       # stray hairs so the outline is fuzzy
        a, el = math.radians(i * 40 + 17 + seed), math.radians(12 + 23 * (i % 3))
        n = H @ vec(math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))
        m.limb(c + n * R * 0.95, c + n * R * 1.16 + H @ vec(0, 0, -0.012), 0.009 * z, 0.003 * z, (0.62, 0.43, 0.22))


# -- the Husk Boys ------------------------------------------------------------------
BODIES = {
    "husk": Body(thigh=0.42, shin=0.43, spine=0.28, chest=0.22, neck=0.12, shoulder_w=0.195, upper=0.30, fore=0.28, hip_w=0.085),
    "city": Body(thigh=0.40, shin=0.40, spine=0.28, chest=0.23, neck=0.10, shoulder_w=0.225, upper=0.29, fore=0.27, hip_w=0.10),
    "tank": Body(thigh=0.34, shin=0.34, spine=0.40, chest=0.30, neck=0.05, shoulder_w=0.39, upper=0.34, fore=0.29, hip_w=0.17),
}


def _thin_torso(m, j, wide, puff):
    """Skinny chest: an open moss-green shirt over a banian."""
    R, F = j.Rt, j.Rt @ AHEAD
    a, b = np.array(BANIAN, np.float32), np.array(MOSS, np.float32)

    def cloth(p):
        front = (p[:, 0] > 0) & (np.abs(p[:, 1]) < 0.052 + 0.10 * np.clip(p[:, 2] + 0.05, 0, 1))
        return np.where(front[:, None], a, b)
    m.blob(j.waist + R @ vec(0, 0, 0.03), (0.108, 0.138 * wide, 0.20), R, cloth, k=0.04)
    m.blob(j.chest + R @ vec(0.010 + puff * 0.5, 0, 0.08), (0.128 + puff, 0.200 * wide + puff, 0.18), R, cloth, k=0.06)
    m.limb(j.throat + R @ vec(0, -0.14 * wide, -0.03), j.throat + R @ vec(0, 0.14 * wide, -0.03), 0.078, 0.078, MOSS, k=0.05)
    for y in (-1, 1):
        m.cone(j.throat + R @ vec(0.088, y * 0.078, -0.02), j.pelvis + R @ vec(0.125, y * 0.100, 0.06), 0.030, 0.046, flat=0.6, axis=F, color=MOSS, k=0.015)
        m.limb(j.throat + R @ vec(0.02, y * 0.098, 0.052), j.throat + R @ vec(0.112, y * 0.074, -0.052), 0.034, 0.022, MOSS_LIGHT, k=0.01)


def _round_torso(m, j, pose, skin):
    """The tank: one enormous belly escaping from a green banian."""
    R = j.Rt
    fat, high, puff = pose.get("belly", 0), pose.get("belly_z", 0), pose.get("puff", 0)
    s, g, trim = (np.array(c, np.float32) for c in (skin, MOSS, BANIAN))
    dark = s * 0.45

    def belly(p):
        edge = -0.075 + 0.05 * np.sin(p[:, 1] * 9)
        navel = (p[:, 0] > 0) & (np.hypot(p[:, 1], p[:, 2] + 0.165) < 0.030)
        out = np.where((p[:, 2] > edge)[:, None], g, s)
        out = np.where((np.abs(p[:, 2] - edge) < 0.017)[:, None], trim, out)
        return np.where(navel[:, None], dark, out)

    def chest(p):
        scoop = (np.abs(p[:, 1]) < 0.15) & (p[:, 2] > 0.055 + 2.2 * p[:, 1] ** 2) & (p[:, 0] > -0.05)
        rim = (np.abs(p[:, 1]) < 0.165) & (p[:, 2] > 0.036 + 2.2 * p[:, 1] ** 2) & (p[:, 0] > -0.05)
        hole = np.abs(p[:, 1]) > 0.255
        out = np.where((rim | (np.abs(p[:, 1]) > 0.238))[:, None], trim, g)
        return np.where((scoop | hole)[:, None], s, out)
    m.blob(j.waist + R @ vec(0.075 + fat, 0, 0.03 + high), (0.375 + fat * 0.4, 0.40, 0.355), R, belly, k=0.05)
    m.blob(j.chest + R @ vec(0.02 + puff * 0.6, 0, 0.12), (0.255 + puff, 0.355 + puff, 0.24), R, chest, k=0.08)
    for y in (-1, 1):
        m.blob(j.throat + R @ vec(0.0, y * 0.27, -0.05), (0.15, 0.16, 0.135), R, skin, k=0.07)


def thug(pose, kind="husk"):
    """A Husk Boy. kind: 'husk' (brawl), 'city' (the same man, chunkier so he reads when tiny) or 'tank'."""
    j, m = pose_joints(pose, BODIES[kind], plant=False), Model()
    big = kind == "tank"
    skin = (0.60, 0.37, 0.25) if big else SKINS[1]
    size, t, grow = {"husk": (1.36, 0.80, 1.35), "city": (1.72, 1.12, 1.25), "tank": (1.62, 1.72, 1.0)}[kind]
    h = Head(j, size, 0.05 if big else 0.02)
    if big:
        helmet(m, h, 0.078, 0.112, pose, seed=20)
    else:
        helmet(m, h, 0.140, 0.080, pose, back=-5)
    legs(m, j, skin, t)
    lungi(m, j, 1.75 if big else (1.12 if kind == "city" else 0.92), pose.get("flap", 0), hem=0.98 if big else 0.90)
    if big:
        _round_torso(m, j, pose, skin)
    else:
        _thin_torso(m, j, 1.22 if kind == "city" else 1.0, pose.get("puff", 0))
    arms(m, j, pose, skin, t, None if big else MOSS, grow=grow)
    skull(m, j, h, skin, neck=1.9 if big else 0.72, nose=1.05 if big else 1.35, ears=0.9 if big else 1.9, jowl=0.030 if big else -0.008)
    q, z = h.q, h.z
    if not big:
        m.blob(q(-0.045, 0, 0.0), h.r(0.085, 0.092, 0.075), h.H, HAIR, k=0.01)
    eyes(m, h, pose, 0.80 if big else 1.12, 1.35 if big else 1.0)
    mouth(m, h, pose, 0.112 if big else 0.102, wide=1.3 if big else 1.0)
    lift = 0.03 * pose.get("yell", 0)
    for y in (-1, 1):
        if big:                                              # a walrus
            m.limb(q(0.134, y * 0.008, -0.052 + lift * 0.4), q(0.118, y * 0.060, -0.082 + lift), 0.026 * z, 0.019 * z, HAIR, k=0.01)
            m.limb(q(0.118, y * 0.060, -0.082 + lift), q(0.108, y * 0.078, -0.118 + lift), 0.018 * z, 0.006 * z, HAIR, k=0.01)
        else:                                                # a very optimistic one
            m.limb(q(0.128, y * 0.008, -0.056 + lift * 0.4), q(0.106, y * 0.056, -0.068 + lift), 0.011 * z, 0.008 * z, HAIR, k=0.006)
            m.limb(q(0.106, y * 0.056, -0.068 + lift), q(0.098, y * 0.072, -0.052 + lift), 0.008 * z, 0.004 * z, HAIR, k=0.006)
    at, d = grip(j, pose, t, grow)
    if pose.get("hold"):
        coconut(m, j.ha_r + j.Rf_r @ vec(0.03, 0, -0.17), 0.125, j.Rf_r)
    if not pose.get("empty"):
        if big:                                              # the stalk of a palm frond, thick end out
            loose(m.limb(at - d * 0.16, at + d * 0.30, 0.036, 0.044, WOOD))
            loose(m.cone(at + d * 0.28, at + d * 0.78, 0.050, 0.092, flat=0.55, axis=j.Rf_r @ RIGHT, color=(0.66, 0.62, 0.28), k=0.03))
        else:
            r = 0.034 if kind == "city" else 0.024
            loose(m.limb(at - d * 0.26, at + d * 0.72, r * 0.9, r * 1.15, WOOD))
            loose(m.blob(at + d * 0.72, (r * 1.6, r * 1.6, r * 1.6), None, (0.62, 0.42, 0.20), k=0.01))
    if pose.get("trail"):
        ends = []
        for i in range(8):
            p = mix({k: v for k, v in pose["trail"].items() if np.isscalar(v)}, {k: v for k, v in pose.items() if np.isscalar(v)}, i / 7)
            at, d = grip(pose_joints(p, BODIES[kind], plant=False), p, t, grow)
            ends.append(at + d * (0.62 if big else 0.60))
        smear(m, ends, 0.105 if big else 0.060)
    face = q(0.05, 0, 0)
    return place(m, j, pose, face, 0.16 if kind == "husk" else 0.20, j.waist + j.Rt @ vec(0.05 if big else 0, 0, 0.10))


# -- Coconut Kesavan ----------------------------------------------------------------
BOSS_BODY = Body(thigh=0.43, shin=0.43, spine=0.42, chest=0.33, neck=0.06, shoulder_w=0.41, upper=0.36, fore=0.31, hip_w=0.17)
BOSS_SKIN, BOSS_FLUSH = SKINS[0], (0.62, 0.345, 0.215)


def _veshti(m, j, w, flap):
    """White, gold-bordered, down to the ankles; a web between the legs keeps it one cloth."""
    R = j.R
    F = R @ AHEAD
    m.tube(j.pelvis + R @ vec(0, 0, 0.14), j.pelvis + R @ vec(0, 0, -0.14), 0.155 * w, 0.185 * w, flat=0.88, axis=F, color=WHITE)
    knees, ankles = (j.kn_l + j.kn_r) / 2, (j.an_l + j.an_r) / 2
    m.cone(j.pelvis + R @ vec(0, 0, -0.06), knees, 0.16 * w, 0.115 * w, flat=0.85, axis=F, color=WHITE, k=0.12)
    m.cone(knees, knees * 0.35 + ankles * 0.65 - F * flap * 0.6, 0.115 * w, 0.085 * w, flat=0.85, axis=F, color=WHITE, k=0.12)
    for s, _ in SIDES:
        hip, kn, an, Rl = (getattr(j, n + s) for n in ("hip_", "kn_", "an_", "Rl_"))
        end = kn * 0.14 + an * 0.86 - F * flap
        m.tube(hip + Rl @ vec(0, 0, 0.06), kn, 0.150 * w, 0.140 * w, flat=0.94, axis=F, color=WHITE, k=0.11, round=0.02)
        m.tube(kn * 1.05 - an * 0.05, end, 0.138 * w, 0.150 * w, flat=0.94, axis=F, color=WHITE, k=0.10, round=0.02)
        d = unit(end - kn)
        m.tube(end - d * 0.052, end + d * 0.010, 0.1500 * w, 0.156 * w, flat=0.94, axis=F, color=GOLD, k=0.0, round=0.015, spec=0.5)
    # the pleats down the front, gold-edged
    low = j.pelvis + R @ vec(0.215 * w * 0.9 - flap * 0.5, 0.06, -0.50)
    m.tube(j.pelvis + R @ vec(0.150 * w, 0.03, 0.08), low, 0.085 * w, 0.110 * w, flat=0.26, axis=F, color=WHITE, k=0.02)
    m.limb(j.pelvis + R @ vec(0.180 * w, 0.075 * w, 0.06), low + R @ vec(0.012, 0.085 * w, 0.0), 0.016, 0.020, GOLD, k=0.004, spec=0.5)
    m.tube(j.pelvis + R @ vec(0, 0, -0.050), j.pelvis + R @ vec(0, 0, 0.040), 0.196 * w, 0.196 * w, flat=0.88, axis=F, color=(0.08, 0.40, 0.33), k=0.01, round=0.02)


def _boss_torso(m, j, pose, skin, shirt):
    """The belly, the chest hair, and (sometimes) an open white shirt around them."""
    R, F = j.Rt, j.Rt @ AHEAD
    fat, high, puff = pose.get("belly", 0), pose.get("belly_z", 0), pose.get("puff", 0)
    s, w = np.array(skin, np.float32), np.array(WHITE, np.float32)
    fur = s * 0.34 + np.array((0.02, 0.01, 0.04), np.float32)

    def hair(p, out, up):
        """A curly mat on the chest that narrows to a line down the belly."""
        x, z = p[:, 1], p[:, 2] - up
        curls = 0.030 * np.sin(x * 95 + 3 * np.sin(z * 60)) * np.sin(z * 88)
        near = (p[:, 0] > 0) & (np.abs(x) + curls < np.where(z > 0, 0.105, 0.016 + 0.09 * np.exp(z * 11)))
        return np.where(near[:, None], fur, out)

    def belly(p):
        navel = (p[:, 0] > 0) & (np.hypot(p[:, 1], p[:, 2] + 0.07) < 0.034)
        out = np.where(navel[:, None], s * 0.4, hair(p, np.broadcast_to(s, p.shape), 0.27))
        if shirt:
            open_ = (p[:, 0] > 0.02) & (np.abs(p[:, 1]) < 0.235 + 0.10 * np.clip(-p[:, 2], 0, 1))
            out = np.where(open_[:, None], out, w)
        return out

    def chest(p):
        out = hair(p, np.broadcast_to(s, p.shape), -0.05)
        if shirt:
            open_ = (p[:, 0] > 0) & (np.abs(p[:, 1]) < 0.165)
            out = np.where(open_[:, None], out, w)
        return out
    m.blob(j.waist + R @ vec(0.110 + fat, 0, 0.015 + high), (0.415 + fat * 0.4, 0.43, 0.375), R, belly, k=0.05)
    m.blob(j.chest + R @ vec(0.03 + puff * 0.6, 0, 0.13), (0.275 + puff, 0.385 + puff, 0.26), R, chest, k=0.07)
    top = WHITE if shirt else skin
    for y in (-1, 1):
        m.blob(j.throat + R @ vec(0.0, y * 0.28, -0.05), (0.165, 0.17, 0.15), R, top, k=0.07)
        if not shirt:
            m.blob(j.chest + R @ vec(0.215 + puff * 1.4, y * 0.165, 0.10), (0.095, 0.135, 0.095), R, skin, k=0.05)
        else:
            flap = pose.get("flap", 0)
            a = j.throat + R @ vec(0.165, y * 0.160, -0.015)
            b = j.chest + R @ vec(0.285 + puff, y * 0.215, 0.02)
            c = j.waist + R @ vec(0.350 + fat - flap * 0.3, y * 0.330, -0.05 + high)
            d = j.pelvis + R @ vec(0.20 - flap * 1.4, y * (0.42 + flap * 0.4), -0.13 + abs(flap) * 0.3)
            m.cone(a, b, 0.042, 0.050, flat=0.55, axis=F, color=WHITE, k=0.02)
            m.cone(b, c, 0.050, 0.055, flat=0.6, axis=F, color=WHITE, k=0.02)
            m.cone(c, d, 0.055, 0.100, flat=0.45, axis=F, color=WHITE, k=0.03)
            m.limb(j.throat + R @ vec(-0.02, y * 0.150, 0.095), j.throat + R @ vec(0.215, y * 0.130, -0.075), 0.050, 0.030, (1.0, 0.97, 0.90), k=0.012)
    if shirt:
        flap = pose.get("flap", 0)
        m.cone(j.waist + R @ vec(-0.16, 0, -0.02), j.pelvis + R @ vec(-0.27 - flap, 0, 0.13 + abs(flap) * 0.3), 0.30, 0.31, flat=0.35, axis=F, color=WHITE, k=0.05)
    _chains(m, j, ((R.T @ (j.waist - j.throat) + vec(0.110 + fat, 0, 0.015 + high), (0.415 + fat * 0.4, 0.43, 0.375)),
                   (R.T @ (j.chest - j.throat) + vec(0.03 + puff * 0.6, 0, 0.13), (0.275 + puff, 0.385 + puff, 0.26))))


def _chains(m, j, body):
    """Three gold chains, draped over whatever ellipsoids the chest is made of."""
    def on_skin(y, z):
        x = 0.06
        for c, (a, b, h) in body:
            x = max(x, c[0] + a * math.sqrt(max(0.0, 1 - (y / b) ** 2 - ((z - c[2]) / h) ** 2)))
        return j.throat + j.Rt @ vec(x + 0.016, y, z)
    for wide, drop, r in ((0.125, 0.17, 0.017), (0.150, 0.28, 0.023), (0.165, 0.40, 0.018)):
        pts = [on_skin(-wide * math.cos(a) * (1 - 0.25 * math.sin(a)), 0.035 - drop * math.sin(a)) for a in np.linspace(0, math.pi, 9)]
        for a, b in zip(pts, pts[1:]):
            m.limb(a, b, r, color=GOLD, spec=1.0)
    m.blob(on_skin(0, 0.035 - 0.40 - 0.045), (0.026, 0.052, 0.056), j.Rt, GOLD, spec=1.2)


def _boss_head(m, j, pose, skin):
    h = Head(j, 1.58, 0.07)
    q, r, H, z = h.q, h.r, h.H, h.z
    skull(m, j, h, skin, neck=2.1, nose=1.35, ears=1.0, jowl=0.030)
    m.blob(q(-0.012, 0, 0.055), r(0.118, 0.103, 0.118), H, skin, k=0.03, spec=0.7)       # a well-polished coconut
    sway = pose.get("tuft", 0)
    for x, y in ((0.045, -0.046), (0.045, 0.046), (-0.050, 0.0)):                         # its three eyes
        root = q(x, y, 0.160 - 0.30 * abs(y) - (0.012 if x > 0 else 0))
        for a, lean in ((0, 6), (60, 34), (180, 34), (300, 34)):
            d = H @ rz(a) @ vec(math.sin(math.radians(lean)), 0, math.cos(math.radians(lean))) - H @ AHEAD * sway * 0.8
            m.limb(root, root + unit(d) * 0.062 * z, 0.016 * z, 0.004 * z, HAIR, k=0.008)
    mouth(m, h, pose, 0.112, -0.098, wide=1.5)
    o = pose.get("yell", 0)
    # the moustache: out past the ears, then up
    for y in (-1, 1):
        up = 0.020 * o
        lag = sway
        pts = ((0.144, 0.003, -0.050 + up * 0.5, 0.017), (0.138, 0.062, -0.064 + up, 0.022), (0.122, 0.135, -0.062 + up, 0.021),
               (0.104, 0.205, -0.032 + up - 0.020 * lag, 0.016), (0.094, 0.250, 0.018 + up - 0.045 * lag, 0.011),
               (0.098, 0.245, 0.062 + up - 0.060 * lag, 0.007), (0.106, 0.218, 0.066 + up - 0.055 * lag, 0.005))
        back = (0, 0, 0.01, 0.04, 0.085, 0.13, 0.14)
        spots = [q(a - max(0, lag) * k, y * b, c) for (a, b, c, _), k in zip(pts, back)]
        for (p0, p1, n0, n1) in zip(spots, spots[1:], pts, pts[1:]):
            m.limb(p0, p1, n0[3] * z, n1[3] * z, HAIR, k=0.012, spec=0.7)
        anger = pose.get("brow", 0.4)
        m.limb(q(0.128, y * 0.014, 0.066 - 0.012 * anger), q(0.104, y * 0.088, 0.072 + 0.018 * anger), 0.017 * z, 0.010 * z, HAIR, k=0.008)
    S = H @ rx(pose.get("skew", 0))
    c = q(0, 0, 0.018)
    for y in (-1, 1):
        m.blob(c + S @ vec(0.128 * z, y * 0.048 * z, 0), r(0.018, 0.048, 0.038), S @ rz(y * 14), LENS, spec=1.8)
        m.ring(c + S @ vec(0.124 * z, y * 0.048 * z, 0), 0.0445 * z, 0.0065 * z, S @ rz(y * 14) @ ry(90), GOLD, spec=0.9)
        m.limb(c + S @ vec(0.112 * z, y * 0.092 * z, 0.012 * z), c + S @ vec(0.0, y * 0.112 * z, 0.006 * z), 0.007 * z, color=GOLD, spec=0.8)
    m.limb(c + S @ vec(0.140 * z, -0.012 * z, 0.006), c + S @ vec(0.140 * z, 0.012 * z, 0.006), 0.009 * z, color=GOLD, spec=0.8)
    return h


def coconut(m, at, radius, R=None):
    loose(m.blob(at, (radius * 1.10, radius, radius), R, fibres, spec=0.05))
    for i in range(7):
        a, el = math.radians(i * 51), math.radians(-50 + 37 * (i % 4))
        n = vec(math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))
        n = n if R is None else R @ n
        loose(m.limb(at + n * radius * 0.9, at + n * radius * 1.22, 0.010, 0.003, (0.66, 0.47, 0.25)))


def boss(pose, shirt=True):
    """Coconut Kesavan. pose['hold'] puts a coconut in his right hand, pose['orbit'] = degrees
    sends small ones round his head, pose['bare'] leaves the shell off his right fist, pose['burst'] = seconds since his shirt gave up."""
    j, m = pose_joints(pose, BOSS_BODY, plant=False), Model()
    f = min(1.0, max(0.0, pose.get("flush", 0.0 if shirt else 1.0)))
    skin = tuple(a * (1 - f) + b * f for a, b in zip(BOSS_SKIN, BOSS_FLUSH))
    t = 1.70
    legs(m, j, skin, 1.45)
    _veshti(m, j, 1.85, pose.get("flap", 0))
    _boss_torso(m, j, pose, skin, shirt)
    arms(m, j, pose, skin, t, WHITE if shirt else None, sleeve=0.62)
    for s, y in SIDES:                                       # half-shell knuckledusters
        ha, Rf = getattr(j, "ha_" + s), getattr(j, "Rf_" + s)
        if s == "r" and pose.get("bare"):
            m.ring(ha + Rf @ vec(0, 0, 0.045), 0.052 * t, 0.016, Rf, GOLD, spec=0.9)
            continue
        if pose.get("hand_" + s, 0) > 0.5:
            c, D = ha + Rf @ vec(0, y * 0.045 * t, -0.055 * t), Rf @ rx(-y * 90) @ rx(180)
        else:
            c, D = ha + Rf @ vec(0.0, 0, -0.098 * t), Rf @ rx(180)
        m.blob(c + D @ vec(0, 0, 0.020), (0.108, 0.108, 0.082), D, fibres, k=0, spec=0.05)
        m.ring(c, 0.102, 0.017, D, SHELL_RIM)
        m.ring(ha + Rf @ vec(0, 0, 0.045), 0.052 * t, 0.016, Rf, GOLD, spec=0.9)
    h = _boss_head(m, j, pose, skin)
    if pose.get("hold"):
        coconut(m, j.ha_r + j.Rf_r @ vec(0.03, -0.02, -0.30), 0.150, j.Rf_r)
    if pose.get("orbit") is not None:
        for i in range(3):
            a = math.radians(pose["orbit"] + i * 120)
            coconut(m, h.q(-0.01, 0, 0.225) + vec(math.cos(a) * 0.30, math.sin(a) * 0.30, 0.03 * math.sin(a * 2)), 0.062)
    if pose.get("burst") is not None:
        _rags(m, j, pose["burst"])
    if pose.get("steam"):
        for y in (-1, 1):
            for i in range(3):
                a = pose["steam"] + i * 0.33
                a -= math.floor(a)
                loose(m.blob(h.q(0.17 + 0.20 * a, y * (0.05 + 0.07 * a), -0.06 - 0.01 * a), 0.022 + 0.10 * a * (1.25 - a), None, (0.93, 0.93, 0.95), k=0.02))
    return place(m, j, pose, h.q(0.06, 0, 0), 0.22, j.waist + j.Rt @ vec(0.08, 0, 0.08))


def _rags(m, j, t):
    """Pieces of shirt and buttons leaving in all directions."""
    rng = np.random.default_rng(5)
    mid = j.chest + j.Rt @ vec(0.05, 0, 0.08)
    size = 1.0 if t < 0.3 else max(0.0, 1 - (t - 0.3) * 4)
    if size < 0.2:
        return
    # (where to, how fast, half length, half width): two sleeves, two fronts, the back, scraps
    for a, el, speed, long_, wide in ((-150, 40, 1.9, 0.25, 0.15), (25, 48, 1.7, 0.24, 0.14), (75, 12, 1.5, 0.20, 0.16), (165, 62, 2.1, 0.28, 0.19),
                                      (-70, 25, 1.6, 0.20, 0.13), (120, 5, 1.9, 0.12, 0.09), (-15, 20, 2.3, 0.11, 0.08), (200, 15, 2.2, 0.12, 0.08)):
        a, el = math.radians(a), math.radians(el)
        d = vec(math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))
        p = mid + d * (0.46 + speed * t) + vec(0, 0, -1.6 * t * t)
        turn = rz(rng.uniform(0, 360)) @ rx(rng.uniform(-50, 50) + 420 * t) @ ry(rng.uniform(-40, 40))
        long_, wide = long_ * size, wide * size
        # three overlapping flaps at different slants make one crumpled cloth
        loose(m.blob(p, (long_ * 0.6, wide, 0.026), turn, WHITE, k=0.0))
        loose(m.blob(p + turn @ vec(long_ * 0.55, 0.02, 0.05), (long_ * 0.5, wide * 0.8, 0.024), turn @ ry(-38), WHITE, k=0.05))
        loose(m.blob(p - turn @ vec(long_ * 0.5, 0.03, 0.03), (long_ * 0.5, wide * 0.65, 0.024), turn @ ry(-32) @ rx(25), WHITE, k=0.05))
    for i in range(6):                                       # the buttons get there first
        a = math.radians(i * 60 - 60)
        p = mid + vec(math.cos(a), math.sin(a), 0.4 + 0.2 * (i % 2)) * (0.45 + 2.8 * t)
        loose(m.rod(p, p + vec(0.012, 0.006, 0.018), 0.030, (0.96, 0.80, 0.42), spec=0.8))


# -- animation ----------------------------------------------------------------------
def keyed(f, *keys):
    """The pose at frame f. keys are (frame, pose); frames in between are blended."""
    for (f0, a), (f1, b) in zip(keys, keys[1:]):
        if f <= f1:
            return mix(a, b, (f - f0) / (f1 - f0)) if f0 < f < f1 else dict(a if f <= f0 else b)
    return dict(keys[-1][1])


def swing(f, n, lag=0.0):
    """-1..1, one full turn over a loop of n frames."""
    return math.sin(2 * math.pi * (f / n + lag))


def gait(f, n, reach, lift, crouch=8.0):
    """Legs of a walk or run cycle: reach = half the stride, lift = knee bend while a leg travels forward."""
    out = {}
    for s, lag in (("r", 0.0), ("l", 0.5)):
        a, b = swing(f, n, lag), swing(f, n, lag + 0.25)
        out["leg_" + s] = crouch / 2 + reach * a + 0.35 * lift * max(0.0, b)
        out["knee_" + s] = crouch + lift * max(0.0, b) ** 0.8 + 0.12 * lift * max(0.0, -b)
        out["toe_" + s] = -14 * max(0.0, a) + 12 * max(0.0, -a)
    return out


def about(axis, deg):
    """Rotation by deg about any axis."""
    x, y, z = (float(v) for v in unit(axis))
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return (np.eye(3) + s * K + (1 - c) * K @ K).astype(np.float32)


TOWARDS_US = (0.5, 0.866, 0.0)        # from the brawl's stage to its camera


def shift(pose, **by):
    """The same pose with some numbers added to."""
    return dict(pose, **{k: pose.get(k, 0) + v for k, v in by.items()})


# the thin one -----------------------------------------------------------------------
HUSK = dict(lean=12, twist=10, side=0, nod=-2, turn=26, arm_r=42, out_r=16, elb_r=66, wrist=40, arm_l=24, out_l=28, elb_l=88,
            leg_l=30, knee_l=38, open_l=10, leg_r=-6, knee_r=34, open_r=10, wide=0.35, brow=0.2)
HUSK_UP = dict(HUSK, lean=-26, twist=48, turn=-14, nod=6, arm_r=188, out_r=14, elb_r=40, wrist=122, arm_l=96, out_l=6, elb_l=8, hand_l=1,
               leg_l=88, knee_l=62, toe_l=-20, leg_r=-6, knee_r=14, open_l=4, wide=0.9, yell=0.9, brow=1, flap=0.03)
HUSK_HIT = dict(HUSK, lean=34, twist=-42, turn=40, nod=-22, arm_r=114, out_r=2, elb_r=4, wrist=80, arm_l=-50, out_l=40, elb_l=30, hand_l=1,
                leg_l=58, knee_l=60, leg_r=-48, knee_r=6, toe_r=36, open_l=6, open_r=6, x=0.10, wide=0.7, yell=0.8, brow=1, tuft=0.9)
HUSK_FLAT = dict(tip=90, face=-34, lean=0, twist=0, turn=58, nod=-6, arm_r=2, out_r=142, elb_r=6, wrist=92, arm_l=6, out_l=112, elb_l=10,
                 hand_l=1, leg_l=46, knee_l=92, open_l=12, toe_l=-40, leg_r=4, knee_r=6, open_r=20, toe_r=-52, shut=1, tongue=1, yell=0.35, wide=0)


def _husk(anim, f):
    if anim == "idle":
        jit = (0, 1, 0, -1, 1, -1)[f]
        return dict(shift(HUSK, lean=2 * jit, elb_r=5 * jit, wrist=9 * jit, elb_l=-6 * jit, side=2 * swing(f, 6)),
                    knee_l=38 + 9 * swing(f, 3), knee_r=34 + 9 * swing(f, 3), leg_l=30 + 5 * swing(f, 3), gaze=(1, 1, 0.2, -1, -1, 0.3)[f],
                    turn=(34, 34, 26, 8, 4, 22)[f], wide=(0.3, 0.3, 0.6, 0.9, 0.5, 0.3)[f], shut=0, tuft=0.25 * jit)
    if anim == "walk":                                       # tiptoeing up on somebody who can see him perfectly well
        p = dict(HUSK, **gait(f, 8, 32, 80, 18))
        return dict(p, lean=18 + 3 * swing(f, 4), twist=12 * swing(f, 8), arm_r=40 - 10 * swing(f, 8), arm_l=50 + 16 * swing(f, 8),
                    elb_l=70, hand_l=1, curl_l=0.5, wrist=10 + 8 * swing(f, 4), gaze=0.6, tuft=0.3 * swing(f, 4), flap=0.02 * swing(f, 4))
    if anim == "attack":
        dip = dict(HUSK, lean=30, twist=24, arm_r=20, elb_r=60, wrist=0, knee_l=66, leg_l=52, knee_r=60, leg_r=20, wide=0.8, tongue=0.8, brow=0.6)
        high = shift(HUSK_UP, lean=-9, twist=8, leg_l=10, arm_r=10, elb_r=8, wrist=8, nod=-6)
        fly = dict(HUSK_HIT, lean=6, twist=0, arm_r=142, elb_r=26, wrist=30, leg_l=78, knee_l=30, leg_r=-26, knee_r=20, x=0.05, z=0.05)
        deep = shift(HUSK_HIT, lean=12, twist=-14, arm_r=-16, wrist=4, x=0.05, knee_l=12, leg_l=8)
        p = keyed(f, (0, dip), (1, mix(dip, HUSK_UP, 0.7)), (2, HUSK_UP), (3, high), (4, shift(high, side=-4, lean=-4, wrist=12)),
                     (5, fly), (6, HUSK_HIT), (7, deep), (8, shift(deep, lean=-6, arm_r=6)), (9, mix(deep, HUSK, 0.65)))
        return dict(p, trail={5: high, 6: fly}.get(f))
    if anim == "hurt":
        ow = dict(HUSK, lean=-34, side=-6, twist=26, turn=26, nod=-34, arm_r=96, out_r=50, elb_r=22, wrist=-20, arm_l=84, out_l=66, elb_l=14, hand_l=1,
                  leg_l=44, knee_l=18, toe_l=-26, leg_r=-16, knee_r=26, wide=1.3, yell=1.0, brow=-1, tuft=-0.9, x=-0.06, puff=-0.02)
        return keyed(f, (0, ow), (1, shift(ow, lean=-9, nod=-8, x=-0.05, arm_l=14, arm_r=14)), (2, mix(ow, HUSK, 0.45)), (3, mix(ow, HUSK, 0.8)))
    if anim in ("tumble", "down", "getup"):
        return _knocked(anim, f, HUSK, HUSK_FLAT)
    # taunt: come here, come here; then the kabaddi thigh slap
    call = dict(HUSK, lean=-6, twist=-22, turn=30, nod=-12, arm_l=92, out_l=-4, elb_l=6, tw_l=-85, hand_l=1, arm_r=-14, elb_r=118, wrist=-36,
                leg_l=26, knee_l=12, leg_r=-10, knee_r=18, tongue=1, yell=0.45, brow=0.8, wide=0.4)
    slap = dict(HUSK, lean=16, twist=30, turn=16, nod=4, side=8, arm_r=12, out_r=30, elb_r=112, wrist=-30, arm_l=30, out_l=14, elb_l=30, hand_l=1,
                leg_l=92, knee_l=88, open_l=26, leg_r=-4, knee_r=22, yell=0.9, brow=1, wide=0.6)
    up = shift(slap, arm_l=70, out_l=30, side=-6)
    return [call, dict(call, curl_l=1, nod=-4), call, dict(call, curl_l=1, nod=-4),
            up, slap, shift(up, z=0.03), dict(slap, wide=0.9)][f]


# the round one ----------------------------------------------------------------------
TANK = dict(lean=-4, twist=8, turn=30, nod=4, arm_r=26, out_r=32, elb_r=62, wrist=42, arm_l=6, out_l=42, elb_l=42,
            leg_l=16, knee_l=14, open_l=12, leg_r=-10, knee_r=12, open_r=12, brow=0.5)
TANK_UP = dict(TANK, lean=-24, twist=14, turn=22, nod=12, arm_r=176, out_r=20, elb_r=46, wrist=40, arm_l=172, out_l=20, elb_l=44, belly=0.05, belly_z=0.03,
               leg_l=78, knee_l=80, open_l=20, leg_r=-4, knee_r=10, yell=1, brow=1, wide=0.7, puff=0.02)
TANK_HIT = dict(TANK, lean=40, twist=-12, turn=34, nod=-26, arm_r=102, out_r=4, elb_r=4, wrist=72, arm_l=92, out_l=6, elb_l=10, belly=-0.02, belly_z=-0.05,
                leg_l=54, knee_l=66, open_l=18, leg_r=-34, knee_r=22, open_r=16, toe_r=24, x=0.10, yell=0.9, brow=1, tuft=0.9)
TANK_FLAT = dict(tip=90, face=-36, lean=0, turn=56, nod=-4, arm_r=2, out_r=128, elb_r=6, wrist=92, arm_l=4, out_l=104, elb_l=8, hand_l=1, belly=-0.03,
                 leg_l=16, knee_l=20, open_l=26, toe_l=-50, leg_r=8, knee_r=10, open_r=28, toe_r=-50, shut=1, tongue=1, yell=0.4)


def _tank(anim, f):
    if anim == "idle":
        a, b = swing(f, 6), swing(f, 6, 0.25)
        return dict(shift(TANK, lean=2 * a, out_r=3 * b, out_l=3 * b, elb_r=4 * a), belly=0.018 * a, belly_z=0.016 * b, puff=0.014 * a, side=2 * b,
                    shut=1.0 if f == 4 else 0.0, gaze=0.5)
    if anim == "walk":
        a, b = swing(f, 8), swing(f, 8, 0.25)
        return dict(TANK, **dict(gait(f, 8, 24, 44, 8), side=-10 * b, tilt=8 * b, twist=16 * a, arm_l=6 + 26 * a, arm_r=34 - 18 * a, out_l=46, out_r=38,
                    belly=0.02 * swing(f, 4), belly_z=0.028 * swing(f, 4, 0.1), flap=0.02 * swing(f, 4), tuft=0.4 * swing(f, 4)))
    if anim == "attack":
        dip = dict(TANK, lean=22, arm_r=36, arm_l=34, elb_r=40, elb_l=40, knee_l=44, leg_l=36, knee_r=40, leg_r=12, belly_z=-0.04, brow=1)
        high = shift(TANK_UP, lean=-7, leg_l=12, belly=0.02, arm_r=10, arm_l=10)
        fly = dict(TANK_HIT, lean=6, arm_r=136, arm_l=132, elb_r=22, elb_l=24, wrist=34, leg_l=70, knee_l=34, leg_r=-20, belly=0.05, belly_z=0.06, x=0.05, z=0.03)
        deep = shift(TANK_HIT, lean=9, arm_r=-9, wrist=15, arm_l=-8, belly_z=-0.03, knee_l=12, leg_l=6, x=0.02)
        p = keyed(f, (0, dip), (1, mix(dip, TANK_UP, 0.65)), (2, TANK_UP), (3, high), (4, shift(high, side=5, lean=-3, z=0.0)),
                     (5, fly), (6, TANK_HIT), (7, deep), (8, shift(deep, lean=-6, belly_z=0.06)), (9, mix(deep, TANK, 0.65)))
        return dict(p, trail={5: high, 6: fly}.get(f))
    if anim == "hurt":
        ow = dict(TANK, lean=-20, twist=20, nod=-26, arm_r=70, out_r=70, elb_r=24, arm_l=70, out_l=72, elb_l=18, hand_l=1, leg_l=30, knee_l=10, toe_l=-20,
                  yell=0.9, wide=1.3, brow=-1, belly=-0.07, belly_z=0.03, x=-0.05, tuft=-0.9)
        return keyed(f, (0, ow), (1, dict(shift(ow, lean=-5, x=-0.03), belly=0.07, belly_z=-0.03)), (2, dict(mix(ow, TANK, 0.45), belly=-0.03)),
                     (3, dict(mix(ow, TANK, 0.8), belly=0.02)))
    if anim in ("tumble", "down", "getup"):
        return _knocked(anim, f, TANK, TANK_FLAT)
    # taunt: a drum solo on his own belly, then "come"
    up = dict(TANK, lean=-14, turn=34, nod=-4, arm_l=52, out_l=50, elb_l=70, hand_l=1, arm_r=10, out_r=30, elb_r=112, wrist=60, belly=0.03, yell=0.5, brow=0.7)
    hit = dict(up, arm_l=44, out_l=14, elb_l=58, tw_l=-20, belly=-0.05, belly_z=0.05, yell=0.8, nod=-10)
    call = dict(TANK, lean=-10, twist=-18, turn=36, nod=0, arm_l=88, out_l=4, elb_l=8, tw_l=-85, hand_l=1, arm_r=10, out_r=30, elb_r=112, wrist=60, brow=1, belly=0.02)
    return [up, hit, dict(up, belly_z=-0.03), hit, dict(up, belly_z=0.02), call, dict(call, curl_l=1, nod=8), call][f]


def _knocked(anim, f, stand, flat):
    """Flying, lying and getting up again: the same story for both sizes."""
    big = stand is TANK
    if anim == "tumble":
        w = swing(f, 10, 0.1), swing(f, 5), swing(f, 5, 0.4)
        return dict(air=True, R=about(TOWARDS_US, -36 * f) @ rz(44 + 14 * w[0]), turn=0, nod=-12, lean=-8, side=6 * w[0],
                    arm_l=20 + 20 * w[1], out_l=112 + 16 * w[2], elb_l=22 + 20 * w[1], arm_r=16 - 20 * w[2], out_r=104 - 18 * w[1], elb_r=20, wrist=60, hand_l=1,
                    leg_l=22 + 24 * w[2], open_l=40 + 8 * w[1], knee_l=36 - 28 * w[2], leg_r=10 - 26 * w[1], open_r=42, knee_r=34 + 28 * w[1],
                    toe_l=20, toe_r=20, yell=1.0, wide=1.4, brow=-1, belly=0.03 * w[1] * big, belly_z=0.03 * w[2] * big, tuft=0.6 * w[1])
    if anim == "down":
        return dict(flat)
    sit = dict(stand, tip=44, face=-12, lean=40, twist=0, turn=30, nod=14, arm_r=14, out_r=34, elb_r=50, wrist=20, arm_l=-14, out_l=40, elb_l=10,
               leg_l=44 if not big else 38, knee_l=58, open_l=16, toe_l=-20, leg_r=36, knee_r=8, open_r=18, toe_r=-50, wide=0.9, brow=-0.6, yell=0.25, skew=16, shut=0, gaze=-0.8, x=-0.10)
    squat = dict(stand, lean=34, nod=-8, side=-6, leg_l=74, knee_l=104, leg_r=30, knee_r=112, toe_r=26, arm_l=60, out_l=60, elb_l=10, hand_l=1,
                 arm_r=54, out_r=34, elb_r=20, wrist=40, skew=16, wide=0.9, brow=-0.4)
    wobble = dict(stand, lean=-10, side=8, tilt=-14, nod=6, knee_l=8, leg_l=10, skew=12, wide=1.0, brow=-0.5, arm_l=40, out_l=70, elb_l=20, hand_l=1)
    return keyed(f, (0, flat), (1, dict(mix(flat, sit, 0.45), shut=0, tongue=0)), (2, sit), (3, dict(sit, tilt=16, turn=8, gaze=0.8, shut=0)), (4, squat),
                 (5, wobble), (6, mix(wobble, stand, 0.75)))


def _city(anim, f):
    """The thin one again, with everything pushed further because he is only 55 pixels tall."""
    if anim == "idle":
        a = swing(f, 4)
        return dict(HUSK, turn=(20, 34, 8, -14)[f], nod=0, lean=10 + 3 * a, knee_l=34 + 10 * a, knee_r=30 + 10 * a, wrist=16 + 8 * a, out_r=26, arm_r=50, wide=0.6)
    if anim == "run":                                        # stick overhead, knees to the ears
        return dict(HUSK, **dict(gait(f, 8, 46, 84, 14), lean=20, twist=16 * swing(f, 8), turn=0, nod=-14, arm_r=158 + 10 * swing(f, 4), out_r=30, elb_r=34, wrist=8 + 16 * swing(f, 4),
                    arm_l=70 + 34 * swing(f, 8), out_l=34, elb_l=40, hand_l=1, yell=1, wide=0.8, flap=0.05, tuft=1, z=0.05 * abs(swing(f, 8, 0.1))))
    if anim == "punch":
        up = shift(HUSK_UP, lean=6, out_r=16)
        fly = dict(mix(up, HUSK_HIT, 0.45), z=0.04)
        p = keyed(f, (0, mix(HUSK, up, 0.6)), (1, up), (2, fly), (3, HUSK_HIT), (4, shift(HUSK_HIT, lean=10, arm_r=-24)), (5, mix(HUSK_HIT, HUSK, 0.65)))
        return dict(p, trail={2: up, 3: fly}.get(f))
    if anim == "tumble":
        return dict(_knocked("tumble", f, HUSK, HUSK_FLAT), R=ry(-45 * f) @ rx(16 * swing(f, 8)), yell=1)
    if anim == "down":
        return dict(HUSK_FLAT, face=0, turn=0, nod=0)
    a = swing(f, 6)                                          # taunt: hopping about, stick in the air, "come, come"
    return dict(HUSK, lean=-6, twist=-10, turn=0, nod=-10, arm_r=172, out_r=24 + 14 * a, elb_r=14, wrist=40, arm_l=88, out_l=10, elb_l=10 + 60 * (f % 2), hand_l=1,
                leg_l=62 if f in (0, 1, 2) else 8, knee_l=70 if f in (0, 1, 2) else 12, leg_r=4 if f in (0, 1, 2) else 60, knee_r=12 if f in (0, 1, 2) else 72,
                z=(0, 0.09, 0.03)[f % 3], yell=0.8, tongue=1, side=7 * a)


# the boss ---------------------------------------------------------------------------
BOSS = dict(lean=0, twist=6, turn=22, nod=2, arm_r=10, out_r=36, elb_r=40, arm_l=0, out_l=42, elb_l=36, leg_l=13, knee_l=8, open_l=10, leg_r=-11, knee_r=8,
            open_r=10, brow=0.5)
FLEX = dict(BOSS, lean=-12, nod=-14, turn=26, arm_r=92, out_r=84, elb_r=92, arm_l=92, out_l=84, elb_l=92, yell=1.0, brow=1, puff=0.03, belly=0.03)
BOSS_FLAT = dict(tip=90, face=-36, lean=0, turn=48, nod=-4, arm_r=2, out_r=112, elb_r=8, arm_l=4, out_l=104, elb_l=8, hand_l=1, hand_r=1, belly=-0.03,
                 leg_l=10, knee_l=14, open_l=20, toe_l=-52, leg_r=6, knee_r=8, open_r=22, toe_r=-52, yell=0.5, tongue=1, skew=14, brow=-0.6)


def _boss(anim, f):
    if anim == "idle":
        a, b = swing(f, 8), swing(f, 8, 0.2)
        return dict(shift(BOSS, lean=-2 * a, out_r=4 * a, out_l=4 * a, elb_r=5 * b, nod=2 * b), belly=0.022 * a, belly_z=0.016 * b, puff=0.016 * a, tuft=0.18 * b,
                    flap=0.012 * b)
    if anim == "walk":
        a, b = swing(f, 8), swing(f, 8, 0.25)
        return dict(BOSS, **dict(gait(f, 8, 25, 34, 6), side=-7 * b, tilt=5 * b, lean=-6, twist=16 * a, arm_l=2 + 32 * a, arm_r=6 - 32 * a, belly=0.02 + 0.02 * swing(f, 4),
                    belly_z=0.026 * swing(f, 4, 0.1), flap=0.05 + 0.02 * a, tuft=0.4 * swing(f, 4)))
    if anim == "throw":                                      # right arm over medium, from the godown end
        hold = dict(BOSS, hold=True)
        rub = dict(hold, lean=10, twist=-6, nod=14, arm_r=48, out_r=4, elb_r=92, arm_l=52, out_l=8, elb_l=78, hand_l=1, brow=1)
        coil = dict(hold, lean=-10, twist=36, turn=-8, nod=-8, arm_r=-10, out_r=20, elb_r=16, arm_l=130, out_l=10, elb_l=20, hand_l=1, leg_l=74, knee_l=66, open_l=8,
                    leg_r=-8, knee_r=12, belly=0.05, yell=0.4, flap=0.04)
        back = shift(coil, lean=-12, twist=14, arm_r=-74, arm_l=30, leg_l=20, side=-4)
        over = dict(hold, lean=2, twist=6, turn=12, nod=-10, arm_r=-176, out_r=14, elb_r=6, arm_l=70, out_l=20, elb_l=30, hand_l=1, leg_l=50, knee_l=16, leg_r=-30, knee_r=14,
                    x=0.08, belly=0.03, yell=0.8, flap=0.08, tuft=0.5)
        away = dict(BOSS, lean=30, twist=-40, turn=44, nod=-24, arm_r=-248, out_r=2, elb_r=2, hand_r=1, arm_l=-40, out_l=40, elb_l=40, hand_l=1, leg_l=46, knee_l=44, leg_r=-42, knee_r=10,
                    toe_r=30, x=0.14, yell=1, brow=1, belly_z=0.03, flap=0.12, tuft=1)
        done = shift(away, lean=16, twist=-10, arm_r=-66, belly_z=-0.07, x=0.02)
        rest = dict(BOSS, arm_r=BOSS["arm_r"] - 360)
        p = keyed(f, (0, rub), (1, dict(rub, elb_r=100, nod=18, side=3)), (2, mix(rub, coil, 0.7)), (3, coil), (4, back), (5, shift(back, lean=-3, arm_r=-30)),
                     (6, over), (7, away), (8, done), (9, shift(done, lean=-4)), (10, mix(done, rest, 0.5)), (11, mix(done, rest, 0.85)))
        return dict(p, hold=f < 7, bare=True)
    if anim == "windup":                                     # a bull with a moustache
        k = f / 8
        leg = ((10, 74), (24, 58), (16, 22), (-8, 10), (-30, 8), (-46, 10), (-44, 34), (-16, 66))[f]
        low = 5 * swing(f, 8)
        return dict(BOSS, lean=46 + low, twist=-4, turn=24, nod=-20 - low, arm_r=-28, out_r=44, elb_r=78, arm_l=-24, out_l=46, elb_l=78, leg_l=44, knee_l=42, open_l=12,
                    leg_r=leg[0], knee_r=leg[1], toe_r=20 if 2 <= f <= 5 else 40, belly=0.02, belly_z=-0.04 + 0.015 * swing(f, 4), brow=1.2, yell=0.2, steam=k + 0.001, tuft=0.35 * swing(f, 8),
                    flap=0.02 + 0.03 * (f in (3, 4, 5)))
    if anim == "charge":
        a = swing(f, 8)
        return dict(BOSS, **dict(gait(f, 8, 44, 62, 12), lean=-20, twist=8 * a, turn=20, nod=16, side=3 * a, arm_r=-58 + 12 * a, out_r=42, elb_r=20, arm_l=-58 - 12 * a, out_l=46, elb_l=20,
                    belly=0.17 + 0.03 * swing(f, 4), belly_z=0.05 + 0.03 * swing(f, 4, 0.25), yell=1, brow=1.2, flap=0.17 + 0.03 * swing(f, 4), tuft=1.1, z=0.07 * abs(swing(f, 8, 0.12)), tip=-10))
    if anim == "stomp":
        dip = dict(BOSS, lean=16, leg_l=34, knee_l=46, leg_r=20, knee_r=48, arm_r=30, arm_l=30, belly_z=-0.05, brow=1)
        knee = dict(FLEX, lean=-10, leg_r=112, knee_r=104, open_r=16, toe_r=10, leg_l=-2, knee_l=8, open_l=6, side=6, yell=0.6, flap=0.03)
        top = shift(knee, lean=-9, leg_r=12, arm_r=14, arm_l=14, belly_z=0.04, z=0.03)
        fall = dict(knee, lean=8, leg_r=70, knee_r=50, arm_r=120, arm_l=120, belly_z=0.07, z=0.06, yell=1)
        land = dict(BOSS, lean=26, nod=-20, leg_r=50, knee_r=34, open_r=20, leg_l=-14, knee_l=50, open_l=22, arm_r=34, out_r=56, elb_r=24, arm_l=34, out_l=60, elb_l=24, belly_z=-0.10,
                    belly=0.02, yell=1, brow=1.2, flap=-0.05, tuft=-1.0, x=0.06)
        return keyed(f, (0, dip), (1, mix(dip, knee, 0.55)), (2, knee), (3, top), (4, shift(top, lean=-2, side=2)), (5, fall), (6, land),
                     (7, shift(land, lean=6, knee_r=16, leg_r=8, knee_l=10, belly_z=-0.02)), (8, dict(mix(land, BOSS, 0.45), belly_z=0.04)), (9, mix(land, BOSS, 0.85)))
    if anim == "dazed":
        a, b = swing(f, 8), swing(f, 8, 0.25)
        return dict(BOSS, lean=8 + 9 * b, side=11 * a, turn=18 + 12 * b, nod=10 - 8 * b, tilt=16 * swing(f, 8, -0.15), arm_r=16 + 14 * b, out_r=22 - 8 * a, elb_r=14, arm_l=16 + 14 * b,
                    out_l=26 + 8 * a, elb_l=14, hand_l=1, hand_r=1, curl_l=0.4, curl_r=0.4, leg_l=28, knee_l=44 + 7 * a, open_l=-7, leg_r=14, knee_r=46 - 7 * a, open_r=-7, yell=0.35, tongue=1, brow=-1,
                    skew=16, orbit=f * 45, belly_z=0.02 * a, tuft=0.3 * a, x=0.03 * a)
    if anim == "hurt":
        ow = dict(BOSS, lean=-18, twist=20, nod=-24, arm_r=60, out_r=68, elb_r=30, arm_l=60, out_l=70, elb_l=26, leg_l=28, knee_l=10, toe_l=-18, yell=1, brow=-1, belly=-0.08,
                  belly_z=0.03, tuft=-1, skew=10, x=-0.05, flap=-0.05)
        return keyed(f, (0, ow), (1, dict(shift(ow, lean=-5, x=-0.03), belly=0.08, belly_z=-0.03)), (2, dict(mix(ow, BOSS, 0.45), belly=-0.03)), (3, dict(mix(ow, BOSS, 0.8), belly=0.02)))
    if anim == "laugh":
        k = f % 2
        return dict(BOSS, lean=-15 - 4 * k + 5 * swing(f, 8), nod=-20 - 7 * k, turn=28, twist=6 * swing(f, 8), arm_r=24 + 4 * k, out_r=10, elb_r=42, tw_r=-48, arm_l=24 + 4 * k, out_l=12, elb_l=42, tw_l=-48,
                    hand_l=1, hand_r=1, leg_l=22, knee_l=20 + 8 * k, leg_r=-6, knee_r=20 + 8 * k, open_l=14, open_r=14, yell=0.75 + 0.35 * k, brow=0.2, belly=0.03 * (1 - 2 * k), belly_z=0.05 * k - 0.02,
                    puff=0.02, tuft=0.9 * (1 - 2 * k) * 0.6, flap=0.02 * (1 - 2 * k))
    if anim == "rage":
        first, last = _boss("idle", 0), dict(_boss("idle", 0), flush=1.0)
        hug = dict(BOSS, lean=30, nod=22, arm_r=40, out_r=6, elb_r=96, tw_r=-30, arm_l=40, out_l=8, elb_l=96, tw_l=-30, leg_l=34, knee_l=44, leg_r=14, knee_r=46, brow=1.2, belly=-0.05, yell=0.1, flush=0.35)
        swell = shift(hug, lean=-6, puff=0.06, belly=0.10, flush=0.3, elb_r=6, elb_l=6)
        open_ = dict(FLEX, lean=-18, nod=-26, arm_r=70, out_r=88, elb_r=16, arm_l=70, out_l=88, elb_l=16, puff=0.09, belly=0.10, yell=1.2, flush=1, leg_l=26, knee_l=22, leg_r=-20, knee_r=20, open_l=16, open_r=16, tuft=-1)
        flex = dict(FLEX, flush=1, belly=0.02)
        p = keyed(f, (0, first), (1, mix(first, hug, 0.7)), (2, hug), (3, dict(swell, side=-4)), (4, dict(shift(swell, puff=0.03, belly=0.04), side=4)), (5, open_),
                  (6, shift(open_, lean=-5, nod=-4)), (7, shift(open_, side=3)), (8, mix(open_, flex, 0.7)), (9, flex), (10, shift(flex, elb_r=12, elb_l=12, belly=0.02)), (11, flex), (12, mix(flex, last, 0.6)), (13, last))
        if 5 <= f <= 11:
            p["burst"] = (f - 5) / 12 + 0.03
        return p
    # fall: argues with gravity, loses
    ow = _boss("hurt", 1)
    teeter = [dict(BOSS, lean=-16 + 5 * k, tip=8 + 2 * k, nod=-10, twist=0, turn=26, arm_r=90 + 100 * k, out_r=64, elb_r=8, arm_l=270 - 100 * k, out_l=64, elb_l=8, hand_l=1, hand_r=1, leg_l=30 + 14 * k, knee_l=20,
                   leg_r=-4, knee_r=8, toe_r=34, toe_l=-10, yell=1, brow=-1, skew=8, tuft=0.5 * (-1) ** k, belly=0.03 * (-1) ** k) for k in range(4)]
    tip1 = dict(BOSS_FLAT, tip=34, lean=-6, arm_r=150, arm_l=150, out_r=40, out_l=40, leg_l=30, leg_r=10, yell=1.1, tongue=0, x=-0.05)
    tip2 = dict(BOSS_FLAT, tip=70, arm_r=140, arm_l=140, out_r=50, out_l=50, leg_l=34, leg_r=20, yell=1.1, tongue=0)
    bounce = dict(BOSS_FLAT, lean=14, z=0.16, arm_r=50, arm_l=50, out_r=50, out_l=50, leg_l=44, leg_r=36, belly=0.08, yell=1.1)
    return keyed(f, (0, ow), (1, teeter[0]), (2, teeter[1]), (3, teeter[2]), (4, teeter[3]), (5, dict(tip1, tip=22)), (6, dict(tip1, tip=46)), (7, dict(tip2, tip=78)),
                 (8, dict(BOSS_FLAT, belly=-0.08, leg_l=24, leg_r=18)), (9, bounce), (10, dict(BOSS_FLAT, belly=-0.06)), (11, BOSS_FLAT))


# -- the five sheets -----------------------------------------------------------------
def husk_city(anim, frame):
    quicken()
    return thug(_city(anim, frame), "city")


def husk_brawl(anim, frame):
    quicken()
    return thug(_husk(anim, frame), "husk")


def tank_brawl(anim, frame):
    quicken()
    return thug(_tank(anim, frame), "tank")


def kesavan_brawl(anim, frame):
    quicken()
    return boss(_boss(anim, frame), shirt=not (anim == "rage" and frame >= 5))


def kesavan_rage_brawl(anim, frame):
    quicken()
    return boss(_boss(anim, frame), shirt=False)


BUILDERS = dict(husk_city=husk_city, husk_brawl=husk_brawl, tank_brawl=tank_brawl, kesavan_brawl=kesavan_brawl, kesavan_rage_brawl=kesavan_rage_brawl)

if __name__ == "__main__":
    for name in sys.argv[1:2] or list(BUILDERS):
        sheet.bake(name, BUILDERS[name], only=sys.argv[2:] or None, workers=int(os.environ.get("WORKERS", 3)))
        print(name, "done", flush=True)
