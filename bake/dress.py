"""Costume parts that hang on a posed skeleton (bake/rig.py). Mix, match, or copy and change.

    j = pose_joints(pose, body); m = Model()
    legs(m, j, skin); wrap(m, j, cloth); torso(m, j, shirt); arms(m, j, skin, shirt)
    face = head(m, j, skin, hair)
    return m, [(face, 0.17)]            # what bake/sheet.py wants: the face stays sharp

A colour may be a triple or a function of local points, e.g. checks().
"""
from __future__ import annotations

import numpy as np

from bake.rig import AHEAD, SIDES, Joints
from bake.sdf import Model, ry, rz, vec

HAIR = (0.075, 0.060, 0.115)
GOLD = (1.0, 0.77, 0.25)
SKINS = ((0.62, 0.36, 0.21), (0.52, 0.30, 0.18), (0.70, 0.44, 0.28), (0.44, 0.25, 0.16))


def checks(a, b, line, size=0.075, around=0.17):
    """Woven lungi checks. around = radius used to unroll the cloth."""
    a, b, line = (np.array(c, np.float32) for c in (a, b, line))

    def tex(p):
        u, v = np.arctan2(p[:, 1], p[:, 0]) * around / size, p[:, 2] / size
        out = np.where(((np.floor(u).astype(int) ^ np.floor(v).astype(int)) & 1)[:, None] == 1, a, b)
        return np.where(((u % 2 < 0.22) | (v % 2 < 0.22))[:, None], line, out)
    return tex


def legs(m: Model, j: Joints, skin, thick=1.0, sandal=(0.34, 0.16, 0.09), shoe=None):
    """Bare legs and sandals, or shoes if a shoe colour is given."""
    t = thick
    for s, _ in SIDES:
        hip, kn, an, Rs, toe = (getattr(j, n + s) for n in ("hip_", "kn_", "an_", "Rs_", "toe_"))
        m.limb(hip, kn, 0.088 * t, 0.066 * t, skin, k=0.02)
        m.limb(kn, an, 0.064 * t, 0.042 * t, skin, k=0.02)
        m.blob((kn * 0.68 + an * 0.32) - Rs @ vec(0.028, 0, 0), (0.060 * t, 0.056 * t, 0.115), Rs, skin, k=0.03)
        m.limb(an + vec(0, 0, -0.03) - toe * 0.03, an + toe * 0.15 + vec(0, 0, -0.045), 0.040, 0.034, shoe or skin, k=0.02)
        m.limb(an + vec(0, 0, -0.062) - toe * 0.05, an + toe * 0.18 + vec(0, 0, -0.062), 0.032, 0.040, shoe or sandal)
        if not shoe:
            m.limb(an + toe * 0.05 + vec(0, -0.045, -0.030), an + toe * 0.09 + vec(0, 0.045, -0.025), 0.012, color=(0.24, 0.10, 0.06))


def trousers(m: Model, j: Joints, color, thick=1.0):
    t = thick
    m.cone(j.pelvis + j.R @ vec(0, 0, 0.10), j.pelvis + j.R @ vec(0, 0, -0.06), 0.14 * t, 0.16 * t, flat=0.82, axis=j.R @ AHEAD, color=color)
    for s, _ in SIDES:
        hip, kn, an = (getattr(j, n + s) for n in ("hip_", "kn_", "an_"))
        m.limb(hip, kn, 0.105 * t, 0.085 * t, color, k=0.05)
        m.tube(kn * 1.02 - hip * 0.02, kn * 0.06 + an * 0.94, 0.084 * t, 0.078 * t, color=color, k=0.03)


def wrap(m: Model, j: Joints, cloth, flap=None, belt=(0.90, 0.85, 0.66), hem=0.86, wide=1.0):
    """Lungi or veshti. hem 0.86 = folded at the knee; 1.85 = down to the ankles."""
    F, R, w = j.R @ AHEAD, j.R, wide
    m.tube(j.pelvis + R @ vec(0, 0, 0.13), j.pelvis + R @ vec(0, 0, -0.12), 0.150 * w, 0.190 * w, flat=0.82, axis=F, color=cloth)
    for s, _ in SIDES:
        hip, kn, an = getattr(j, "hip_" + s), getattr(j, "kn_" + s), getattr(j, "an_" + s)
        end = hip * (1 - hem) + kn * hem if hem <= 1 else kn
        m.tube(hip + vec(0, 0, 0.06), end, 0.150 * w, 0.170 * w, flat=0.92, axis=F, color=cloth, k=0.11, round=0.02)
        if hem > 1:
            m.tube(kn * 1.05 - an * 0.05, kn * (2 - hem) + an * (hem - 1), 0.165 * w, 0.175 * w, flat=0.92, axis=F, color=cloth, k=0.11, round=0.02)
    if flap is not None:
        m.tube(j.pelvis + R @ vec(0.135 * w, 0.03, 0.09), j.pelvis + R @ vec(0.175 * w, 0.03, -0.24), 0.10, 0.135, flat=0.30, axis=F, color=flap, k=0.01)
    m.tube(j.pelvis + R @ vec(0, 0, 0.095), j.pelvis + R @ vec(0, 0, 0.15), 0.158 * w, 0.150 * w, flat=0.82, axis=F, color=belt, k=0.01, round=0.02)


def torso(m: Model, j: Joints, shirt, vest=None, belly=0.0, wide=1.0):
    """Chest and shoulders. vest shows between the edges of an open shirt; belly in metres."""
    R, F = j.Rt, j.Rt @ AHEAD
    body = shirt
    if vest is not None:
        a, b = np.array(vest, np.float32), np.array(shirt, np.float32)

        def body(p):
            front = (p[:, 0] > 0) & (np.abs(p[:, 1]) < 0.060 + 0.12 * np.clip(p[:, 2] + 0.05, 0, 1))
            return np.where(front[:, None], a, b)
    m.blob(j.waist + R @ vec(belly * 0.55, 0, 0.03), (0.125 + belly * 0.7, 0.160 * wide + belly * 0.4, 0.20 + belly * 0.2), R, body, k=0.04)
    m.blob(j.chest + R @ vec(0.018, 0, 0.09), (0.155 + belly * 0.2, 0.235 * wide, 0.20), R, body, k=0.06)
    m.limb(j.throat + R @ vec(0, -0.17 * wide, -0.03), j.throat + R @ vec(0, 0.17 * wide, -0.03), 0.085, 0.085, shirt, k=0.05)
    if vest is not None:
        light = tuple(min(1.0, c * 1.12 + 0.03) for c in shirt)
        for y in (-1, 1):
            m.cone(j.throat + R @ vec(0.10, y * 0.085, -0.02), j.pelvis + R @ vec(0.145 + belly, y * 0.105, 0.10), 0.032, 0.045, flat=0.6, axis=F, color=shirt, k=0.015)
            m.limb(j.throat + R @ vec(0.02, y * 0.105, 0.060), j.throat + R @ vec(0.125, y * 0.080, -0.050), 0.034, 0.022, light, k=0.01)


def arms(m: Model, j: Joints, skin, shirt=None, sleeve=0.62, thick=1.0, bangle=None):
    t = thick
    for s, y in SIDES:
        sh, el, ha, Rf = (getattr(j, n + s) for n in ("sh_", "el_", "ha_", "Rf_"))
        m.limb(sh, el, 0.072 * t, 0.056 * t, skin, k=0.02)
        if shirt is not None:
            m.limb(sh, sh * 0.7 + el * 0.3, 0.098 * t, 0.092 * t, shirt, k=0.05)
            m.tube(sh * 0.75 + el * 0.25, sh * (1 - sleeve) + el * sleeve, 0.094 * t, 0.106 * t, color=shirt, k=0.03)
        m.limb(el, ha, 0.057 * t, 0.042 * t, skin, k=0.02)
        m.blob(el * 0.7 + ha * 0.3, (0.060 * t, 0.060 * t, 0.095), Rf, skin, k=0.03)
        fist = ha + Rf @ vec(0, 0, -0.05)
        m.blob(fist, (0.062 * t, 0.055 * t, 0.066 * t), Rf, skin, k=0.02)
        m.limb(fist + Rf @ vec(0.03, -y * 0.03, 0.03), fist + Rf @ vec(0.058, -y * 0.015, -0.028), 0.021, 0.018, skin, k=0.01)
        if bangle is not None:
            m.ring(ha + Rf @ vec(0, 0, 0.02), 0.050 * t, 0.018, Rf, bangle, spec=0.9)


def head(m: Model, j: Joints, skin, hair=HAIR, size=1.28, quiff=1.0, moustache=1.0, glasses=None, neck=1.0, mouth=(0.60, 0.25, 0.20)):
    """A caricature head. quiff and moustache scale those parts (0 = none). hair=None is bald.
    glasses is a lens colour. Returns the face point, for bake/sheet.py's sharp list."""
    R, H, z = j.Rt, j.Rh, size
    h = j.head + H @ vec(0.01, 0, 0.035)
    q = lambda x, y, up: h + H @ vec(x * z, y * z, up * z)
    r = lambda *v: tuple(c * z for c in v)
    m.limb(j.throat + R @ vec(0, 0, -0.02), q(-0.012, 0, -0.07), 0.075 * neck, 0.072 * neck, skin, k=0.03)
    m.blob(q(0, 0, 0.02), r(0.112, 0.094, 0.122), H, skin, k=0.02)
    m.blob(q(0.034, 0, -0.062), r(0.084, 0.078, 0.074), H, skin, k=0.05)
    m.blob(q(0.080, 0, -0.110), r(0.036, 0.040, 0.028), H, skin, k=0.03)
    m.limb(q(0.100, 0, 0.030), q(0.140, 0, -0.022), 0.017 * z, 0.026 * z, skin, k=0.02)
    for y in (-1, 1):
        m.blob(q(0.128, y * 0.020, -0.028), r(0.014, 0.013, 0.012), H, skin, k=0.012)
        m.blob(q(-0.005, y * 0.098, -0.004), r(0.024, 0.015, 0.036), H, skin, k=0.01)
        m.blob(q(0.062, y * 0.055, -0.030), r(0.034, 0.030, 0.028), H, skin, k=0.03)
    if hair is not None:
        m.blob(q(-0.032, 0, 0.060), r(0.122, 0.108, 0.115), H, hair, spec=0.5)
        if quiff:
            f = quiff
            m.blob(q(0.040, 0.012, 0.115 + 0.027 * f), r(0.105, 0.092, 0.050 * f), H @ ry(-24), hair, k=0.05, spec=0.6)
            m.blob(q(0.100, 0.022, 0.135 + 0.047 * f), r(0.058, 0.066, 0.038 * f), H @ ry(-46), hair, k=0.04, spec=0.6)
        for y in (-1, 1):
            m.limb(q(0.012, y * 0.100, 0.04), q(0.022, y * 0.096, -0.050), 0.017 * z, 0.010 * z, hair, k=0.01)
    dark = hair or HAIR
    for y in (-1, 1):
        m.limb(q(0.112, y * 0.018, 0.062), q(0.096, y * 0.070, 0.066), 0.011 * z, 0.008 * z, dark, k=0.01)
        if moustache:
            w = moustache
            m.limb(q(0.132, y * 0.006, -0.050), q(0.108, y * 0.058, -0.066), 0.021 * z * w, 0.017 * z * w, dark, k=0.01)
            m.limb(q(0.108, y * 0.058, -0.066), q(0.088, y * 0.092 * w, -0.066 + 0.034 * w), 0.016 * z * w, 0.005 * z, dark, k=0.01)
        if glasses is not None:
            m.blob(q(0.110, y * 0.044, 0.018), r(0.018, 0.043, 0.036), H @ rz(y * 14), glasses, spec=1.8)
            m.limb(q(0.102, y * 0.082, 0.030), q(0.0, y * 0.104, 0.022), 0.007 * z, 0.007 * z, (1.0, 0.80, 0.35), spec=0.8)
        else:
            m.blob(q(0.104, y * 0.042, 0.022), r(0.014, 0.022, 0.015), H @ rz(y * 14), (0.95, 0.92, 0.86))
            m.blob(q(0.114, y * 0.042, 0.021), r(0.008, 0.010, 0.012), H @ rz(y * 14), (0.10, 0.06, 0.05))
    if glasses is not None:
        m.limb(q(0.126, -0.02, 0.036), q(0.126, 0.02, 0.036), 0.008 * z, 0.008 * z, (1.0, 0.80, 0.35), spec=0.8)
    m.limb(q(0.106, -0.024, -0.088), q(0.106, 0.024, -0.088), 0.012 * z, 0.012 * z, mouth, k=0.01)
    return tuple(float(v) for v in q(0.06, 0, 0))
