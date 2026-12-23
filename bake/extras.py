"""Townspeople, Kaapi Kamala and the cow, for the city. Run: python -m bake.extras [sheet[:anim,anim] ...]"""
from __future__ import annotations

import math
import sys

import numpy as np

from bake import sheet
from bake.dress import GOLD, HAIR, SKINS, arms, checks, legs, torso, trousers
from bake.rig import AHEAD, SIDES, UP, Body, mix, pose_joints
from bake.sdf import Model, rx, ry, rz, unit, vec

WHITE, INK = (0.96, 0.94, 0.88), (0.09, 0.07, 0.15)
MIDDLE = 0.95                       # height a tumbling body turns about, as cast.py promises


# -- parts dress.py lacks ---------------------------------------------------

def head(m, j, skin, hair=HAIR, size=1.34, brow=None, moustache=0.0, joy=0.0, eye=1.25, frown=0.0, neck=1.0):
    """dress.head with bigger eyes, moods and no fixed hairstyle.

    joy 0..1 opens a grin. Returns (face point, q, r): q(x, y, up) places things on the head."""
    H, z = j.Rh, size
    h = j.head + H @ vec(0.01, 0, 0.035)
    q = lambda x, y, up: h + H @ vec(x * z, y * z, up * z)
    r = lambda *v: tuple(c * z for c in v)
    m.limb(j.throat + j.Rt @ vec(0, 0, -0.02), q(-0.012, 0, -0.07), 0.070 * neck, 0.066 * neck, skin, k=0.03)
    m.blob(q(0, 0, 0.02), r(0.112, 0.096, 0.122), H, skin, k=0.02)
    m.blob(q(0.034, 0, -0.060), r(0.086, 0.080, 0.074), H, skin, k=0.05)
    m.blob(q(0.078, 0, -0.108 - 0.012 * joy), r(0.036, 0.040, 0.028), H, skin, k=0.03)
    m.limb(q(0.100, 0, 0.026), q(0.142, 0, -0.022), 0.017 * z, 0.027 * z, skin, k=0.02)
    for y in (-1, 1):
        m.blob(q(-0.005, y * 0.100, -0.004), r(0.026, 0.017, 0.038), H, skin, k=0.01)
        m.blob(q(0.064, y * 0.056, -0.034), r(0.034, 0.030, 0.028), H, skin, k=0.03)
    if hair is not None:
        m.blob(q(-0.046, 0, 0.062), r(0.118, 0.110, 0.116), H, hair, spec=0.5)
    dark = brow or HAIR
    for y in (-1, 1):
        up = 0.016 * joy
        m.limb(q(0.114, y * 0.016, 0.062 + up - 0.016 * frown), q(0.096, y * 0.074, 0.066 + up), 0.012 * z, 0.009 * z, dark, k=0.01)
        m.blob(q(0.100, y * 0.043, 0.018), r(0.016, 0.022 * eye, 0.017 * eye), H @ rz(y * 14), (0.98, 0.95, 0.88))
        m.blob(q(0.114, y * 0.042, 0.017), r(0.008, 0.011 * eye, 0.012 * eye), H @ rz(y * 14), (0.08, 0.05, 0.06))
        if moustache:
            w = moustache
            m.limb(q(0.132, y * 0.006, -0.050), q(0.108, y * 0.058, -0.064), 0.021 * z * w, 0.017 * z * w, dark, k=0.01)
            m.limb(q(0.108, y * 0.058, -0.064), q(0.090, y * 0.090, -0.070), 0.016 * z * w, 0.006 * z, dark, k=0.01)
    if joy > 0.3:
        m.blob(q(0.104, 0, -0.092), r(0.022, 0.044, 0.012 + 0.020 * joy), H, (0.45, 0.08, 0.10))
        m.blob(q(0.113, 0, -0.080), r(0.016, 0.036, 0.010), H, (0.99, 0.97, 0.90))
    else:
        m.limb(q(0.106, -0.026, -0.090), q(0.106, 0.026, -0.090), 0.012 * z, 0.012 * z, (0.58, 0.24, 0.20), k=0.01)
    return tuple(float(v) for v in q(0.06, 0, 0)), q, r


def warm(m, skin):
    """Let skin keep some of its own colour in shadow, or small faces turn to mud."""
    glow = 0.34 if skin is SKINS[1] else 0.20
    for p in m.prims:
        if p.color is skin:
            p.emit = glow
    return m


def folds(color, dark=0.84, tint=(0.96, 0.97, 1.06), n=9):
    """Cloth with soft upright folds."""
    a = np.float32(color)
    b = np.clip(a * dark * np.float32(tint), 0, 1).astype(np.float32)
    return lambda p: np.where((np.sin(np.arctan2(p[:, 1], p[:, 0]) * n) > 0.35)[:, None], b, a)


def spectacles(m, j, q, z, rim=INK, lens=(0.80, 0.93, 0.95), big=1.0):
    for y in (-1, 1):
        R = j.Rh @ rz(y * 14)
        m.blob(q(0.118, y * 0.048, 0.014), (0.010 * z, 0.044 * z * big, 0.042 * z * big), R, lens, spec=1.6, emit=0.25)
        m.ring(q(0.121, y * 0.048, 0.014), 0.044 * z * big, 0.011 * z, R @ ry(90), rim)
        m.blob(q(0.129, y * 0.045, 0.010), (0.007 * z, 0.013 * z, 0.016 * z), R, INK)
        m.limb(q(0.104, y * 0.088, 0.024), q(0.0, y * 0.106, 0.020), 0.009 * z, 0.009 * z, rim)


def reach(j, s, target, pole, share=1.0):
    """Two-bone arm: put hand s ('l' or 'r') at target, elbow towards pole. share blends from the pose."""
    a, b = j.body.upper, j.body.fore
    sh = getattr(j, "sh_" + s)
    goal = getattr(j, "ha_" + s) * (1 - share) + vec(*target) * share
    d = goal - sh
    D = float(np.clip(np.linalg.norm(d), 0.08, a + b - 0.004))
    u = unit(d)
    p = unit(vec(*pole) - u * float(vec(*pole) @ u))
    along = (a * a - b * b + D * D) / (2 * D)
    el = sh + u * along + p * math.sqrt(max(0.0, a * a - along * along))
    ha = sh + u * D
    z = unit(el - ha)
    x = unit(j.Rt @ AHEAD - z * float((j.Rt @ AHEAD) @ z) + z * 1e-4)
    setattr(j, "el_" + s, el)
    setattr(j, "ha_" + s, ha)
    setattr(j, "Rf_" + s, np.stack([x, np.cross(z, x), z], axis=1).astype(np.float32))


def on(j, x, y, z):
    """A point given from the chest, in the torso's own axes."""
    return j.chest + j.Rt @ vec(x, y, z)


def palm(j, s, out=0.05):
    return getattr(j, "ha_" + s) + getattr(j, "Rf_" + s) @ vec(0, 0, -out)


def drape(m, j, cloth, border=None, hem=1.86, wide=1.0, flare=1.0):
    """A long wrapped cloth in one piece: dress.wrap with the gap between the legs filled and a border."""
    F, R, w = j.R @ AHEAD, j.R, wide
    m.tube(j.pelvis + R @ vec(0, 0, 0.13), j.pelvis + R @ vec(0, 0, -0.12), 0.150 * w, 0.195 * w, flat=0.85, axis=F, color=cloth)
    ends = {}
    for s, _ in SIDES:
        hip, kn, an = getattr(j, "hip_" + s), getattr(j, "kn_" + s), getattr(j, "an_" + s)
        end = hip * (1 - hem) + kn * hem if hem <= 1 else kn
        m.tube(hip + R @ vec(0, 0, 0.06), end, 0.150 * w, 0.160 * w, flat=0.92, axis=F, color=cloth, k=0.11, round=0.02)
        lo = hip
        if hem > 1:
            lo, end = kn, kn * (2 - hem) + an * (hem - 1)
            m.tube(kn * 1.05 - an * 0.05, end, 0.155 * w, 0.165 * w * flare, flat=0.92, axis=F, color=cloth, k=0.11, round=0.02)
        ends[s] = (end, unit(end - lo))
    if hem > 1:                                           # one sheet across both legs, not two trouser legs
        a, b = (ends[s][0] - ends[s][1] * 0.15 for s in "lr")
        for q, r in (((j.kn_l, j.kn_r), 0.140), ((j.kn_l * 0.5 + a * 0.5, j.kn_r * 0.5 + b * 0.5), 0.140), ((a, b), 0.140)):
            m.limb(*q, r * w, color=cloth, k=0.10)
    if border is not None:
        r = (0.165 * flare if hem > 1 else 0.160) * w
        for s in "lr":
            end, d = ends[s]
            m.tube(end - d * 0.055, end + d * 0.012, r * 1.02, r * 1.06, flat=0.92, axis=F, color=border, k=0.02, round=0.02)
        if hem > 1:
            a, b = (ends[s][0] - ends[s][1] * 0.025 for s in "lr")
            m.limb(a, b, 0.045, color=border, k=0.05)


def ribbon(m, at, R, fly, phase, color, border, length=0.95, n=6):
    """The loose end of a sari: hangs down the back at fly=0, streams out behind at fly=1, with a wave running down it."""
    step = length / n
    for i in range(n):
        u = (i + 0.5) / n
        drop = 86 - 74 * fly + 26 * fly * math.sin(phase - 4.4 * u) + 10 * fly * u          # degrees below the horizon
        d = R @ vec(-math.cos(math.radians(drop)), 0.10 * fly, -math.sin(math.radians(drop)))
        nrm = unit(np.cross(d, R @ vec(0, 1, 0)))
        wide = 0.080 + 0.085 * u
        m.cone(at, at + d * step, wide, wide + 0.014, flat=0.36, axis=nrm, color=color, k=0.03 if i else 0.02)
        at = at + d * step
    m.tube(at, at + d * 0.05, wide * 1.12, wide * 1.12, flat=0.40, axis=nrm, color=border, k=0.0)


# -- ways of moving, shared by everyone --------------------------------------

def gait(f, n=8, stride=26, knee=46, swing=24, elbow=20, rise=0.0, bend=6, sway=5, **more):
    """One frame of a walk or run cycle; the right heel lands on frame 0."""
    p = 2 * math.pi * f / n
    out = dict(twist=-sway * 1.6 * math.cos(p), side=sway * 0.5 * math.sin(p), z=rise * abs(math.sin(p + 0.35)) ** 0.8)
    for s, q in (("r", p), ("l", p + math.pi)):
        c = math.cos(q)
        out["leg_" + s] = stride * c + stride * 0.15
        out["knee_" + s] = bend + knee * max(0.0, -math.sin(q + 0.35)) ** 0.9
        out["toe_" + s] = 30 * max(0.0, -math.cos(q + 0.5)) - 16 * max(0.0, c) ** 3
        out["arm_" + s] = -swing * c
        out["elb_" + s] = elbow
    out["turn"] = -out["twist"] * 0.8
    for k, v in more.items():
        out[k] = out.get(k, 0) + v if k in ("lean", "side", "twist", "z", "arm_l", "arm_r") else v
    return out


STAR = dict(arm_l=0, arm_r=0, out_l=118, out_r=118, elb_l=6, elb_r=6, leg_l=4, leg_r=-4, open_l=36, open_r=36,
            knee_l=8, knee_r=8, toe_l=30, toe_r=30, nod=-14, lean=-6)
SQUAT = dict(lean=26, leg_l=66, leg_r=66, knee_l=104, knee_r=104, open_l=18, open_r=18, out_l=62, out_r=62, arm_l=26, arm_r=26, nod=-14)
FINISH = dict(lean=-9, out_l=152, out_r=152, elb_l=4, elb_r=4, leg_l=3, leg_r=-3, open_l=5, open_r=5, nod=-16, knee_l=2, knee_r=2)
LAND = (mix(SQUAT, STAR, 0.12), SQUAT, mix(SQUAT, FINISH, 0.80), FINISH)


def hop(f, n=8):
    """0..1 height and squash of a jump on the spot: two frames crouched, then a long float."""
    t = (f % n) / n
    if t < 0.25:
        return 0.0, math.sin(math.pi * (t + 0.06) / 0.31)
    u = (t - 0.25) / 0.75
    return 4 * u * (1 - u), 0.0


def spun(m, j, sharp, turn, axis):
    """Tumble: turn the finished body about its middle."""
    R = _about(axis, turn)
    pv = vec(0, 0, MIDDLE)
    return m.turned(R, pv), [(pv + R @ (vec(*p) - pv), r) for p, r in sharp]


def _about(axis, deg):
    x, y, z = unit(vec(*axis))
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]], np.float32)
    return (np.eye(3, dtype=np.float32) + s * K + (1 - c) * K @ K).astype(np.float32)


def floating(pose):
    """A pose hung in the air with the body's middle at MIDDLE."""
    return dict(pose, z=MIDDLE - 0.93)


# -- man: lilac shirt, white veshti he hitches up to run, yellow cloth bag ----

MAN = Body(shoulder_w=0.225, chest=0.25, thigh=0.43, shin=0.43, neck=0.09)
LILAC, VESHTI, HEMLINE = (0.60, 0.42, 0.80), (0.99, 0.97, 0.90), (0.30, 0.24, 0.62)


def cloth_bag(m, at, down, across, size=1.0):
    """A shopping bag hanging from a hand."""
    x = unit(down * -1)
    y = unit(across - x * float(across @ x))
    R = np.stack([np.cross(y, x), y, x], axis=1).astype(np.float32)
    s = size
    for y_ in (-1, 1):
        m.limb(at, at + R @ vec(0, y_ * 0.07 * s, -0.13 * s), 0.013, color=(0.80, 0.28, 0.14))
    c = at + R @ vec(0, 0, -0.27 * s)
    tex = lambda p: np.where((np.abs(p[:, 2] + 0.01) < 0.035)[:, None], np.float32((0.80, 0.22, 0.14)), np.float32((0.98, 0.80, 0.30)))
    m.box(c, (0.052 * s, 0.13 * s, 0.15 * s), R, tex, round=0.045)


def man(anim, f):
    n, t = 8, 2 * math.pi * f / 8
    folded, joy, swing = anim in ("run", "tumble", "land", "cheer"), 0.0, vec(0, 0, -1)
    pose, turn = {}, 0.0
    if anim == "idle":
        b = math.sin(2 * math.pi * f / 4)
        pose = dict(lean=-3 + b, twist=6, arm_r=4, out_r=14, elb_r=10, arm_l=-10, out_l=40, elb_l=96, leg_l=8, leg_r=-6,
                    open_l=7, open_r=7, turn=(-18, -18, 14, 14)[f], nod=-2)
    elif anim == "walk":
        pose = gait(f, stride=24, knee=34, swing=26, elbow=18, sway=6, lean=2, out_l=14, out_r=14)
        swing = unit(vec(-0.32 * math.cos(t), 0, -1))
    elif anim == "run":
        pose = gait(f, stride=46, knee=78, swing=52, elbow=70, rise=0.10, bend=14, sway=10, lean=14, nod=-10, out_r=22)
        joy, swing = 0.8, unit(vec(-0.9, 0, -0.35 + 0.3 * math.sin(2 * t)))
    elif anim == "tumble":
        pose, joy, turn = floating(dict(STAR, turn=10)), 1.0, 45 * f
    elif anim == "land":
        pose, joy = LAND[f], (0.4, 0.6, 1, 1)[f]
    elif anim == "cheer":
        up, sq = hop(f)
        pose = mix(dict(out_l=158, out_r=60, elb_l=12, leg_l=4 + 26 * up, leg_r=-4 - 30 * up, knee_l=6 + 50 * up, knee_r=6 + 80 * up, open_l=12, open_r=12, nod=-12, lean=-8 * up), SQUAT, sq * 0.7)
        pose.update(z=0.50 * up, out_l=(120, 95, 135, 165, 178, 172, 160, 145)[f], toe_l=30 * up, toe_r=40 * up)
    j, m = pose_joints(pose, MAN, plant=anim != "tumble"), Model()
    R = j.Rt
    if anim == "run":                                     # one fist holds the veshti up
        reach(j, "l", j.pelvis + j.R @ vec(0.21, -0.10, 0.05), R @ vec(-0.4, -1, 0))
    if anim == "idle":
        reach(j, "l", on(j, -0.02, -0.225, -0.20), R @ vec(-0.5, -1, 0))
    if anim == "cheer":                                   # two fingers in the mouth: a cinema-hall whistle
        reach(j, "r", j.head + j.Rh @ vec(0.19, 0.05, -0.075), R @ vec(0.1, 1, -0.4))
    skin = SKINS[1]
    legs(m, j, skin)
    drape(m, j, folds(VESHTI, 0.86), HEMLINE, hem=0.92 if folded else 1.86, wide=1.0 if folded else 0.94, flare=1.05)
    if folded:
        m.tube(j.pelvis + j.R @ vec(0.14, 0, 0.12), j.pelvis + j.R @ vec(0.17, 0, -0.20), 0.11, 0.14, flat=0.3, axis=j.R @ AHEAD, color=(0.90, 0.88, 0.84), k=0.02)
    torso(m, j, LILAC)
    for side in (-1, 1):                                  # collar
        m.limb(j.throat + R @ vec(0.02, side * 0.10, 0.055), j.throat + R @ vec(0.125, side * 0.045, -0.045), 0.034, 0.020, (0.76, 0.62, 0.92), k=0.01)
    m.limb(on(j, 0.165, 0, 0.16), on(j, 0.13, 0, -0.16), 0.014, color=(0.86, 0.76, 0.95), k=0.01)
    arms(m, j, skin, LILAC, sleeve=0.80)
    face, q, r = head(m, j, skin, moustache=1.0, joy=joy if anim != "cheer" else 0.0)
    m.blob(q(0.026, 0.026, 0.138), r(0.100, 0.090, 0.046), j.Rh @ rx(-16) @ ry(-10), HAIR, k=0.05, spec=0.6)
    m.blob(q(0.075, 0.050, 0.128), r(0.050, 0.052, 0.034), j.Rh @ rx(-20), HAIR, k=0.03, spec=0.6)
    if anim in ("tumble", "land"):
        swing = j.Rf_r @ vec(0, 0, -1) if anim == "tumble" else (j.Rf_r @ vec(0, 0, -1), vec(-0.2, 0.2, -1), vec(0, 0, -1), vec(0, 0, -1))[f]
    if anim == "cheer":
        cloth_bag(m, j.el_l * 0.5 + j.ha_l * 0.5, unit(vec(0.1, -0.2, -1)), R @ AHEAD)
    else:
        cloth_bag(m, palm(j, "r"), vec(*unit(swing)), R @ AHEAD if anim != "tumble" else R @ AHEAD)
    sharp = [(face, 0.17)]
    warm(m, skin)
    return spun(m, j, sharp, turn, (0.75, 1, 0.1)) if anim == "tumble" else (m, sharp)


# -- woman: magenta sari with a gold border, jasmine in a bun, handbag --------

WOMAN = Body(shoulder_w=0.185, chest=0.225, thigh=0.41, shin=0.41, neck=0.10, spine=0.28, upper=0.27, fore=0.25, hip_w=0.10)
SARI, SARI_LIT, ZARI, BLOUSE = (0.90, 0.10, 0.46), (0.98, 0.26, 0.55), (1.0, 0.74, 0.16), (0.10, 0.36, 0.62)


def woman(anim, f):
    t, joy, turn, fly = 2 * math.pi * f / 8, 0.15, 0.0, 0.0      # fly: how far the sari's loose end streams back
    hem = 1.88
    if anim == "idle":
        b = math.sin(2 * math.pi * f / 4)
        pose = dict(side=4, lean=-2 + b, twist=-6, arm_l=20, out_l=16, elb_l=86, leg_l=3, leg_r=-3, open_l=3, open_r=6,
                    turn=(16, 16, 10, 4)[f], tilt=(-6, -8, -6, -3)[f], nod=-3)
    elif anim == "walk":
        pose = gait(f, stride=20, knee=28, swing=24, elbow=22, sway=8, out_l=12, out_r=18)
        pose.update(elb_l=88, arm_l=16 + 5 * math.sin(2 * t), fly=0)
        fly = 0.25 + 0.08 * math.sin(2 * t)
    elif anim == "run":
        pose = gait(f, stride=36, knee=66, swing=40, elbow=70, rise=0.08, bend=12, sway=9, lean=12, nod=-8)
        fly, joy, hem = 0.9 + 0.12 * math.sin(2 * t + 1), 0.8, 1.55
    elif anim == "tumble":
        pose, joy, turn, fly, hem = floating(dict(STAR, open_l=24, open_r=24, out_l=104, out_r=104)), 1.0, -45 * f, 0.9, 1.6
    elif anim == "land":
        pose, joy, fly, hem = dict(LAND[f]), 1.0, (0.7, 0.3, 0.2, 0.15)[f], (1.6, 1.7, 1.8, 1.86)[f]
        pose["leg_l"], pose["leg_r"] = pose["leg_l"] * 0.8 + 4, pose["leg_r"] * 0.8 - 4
    else:
        up, sq = hop(f)
        pose = mix(dict(out_l=150, out_r=150, elb_l=30, elb_r=30, leg_l=4, leg_r=-4 - 14 * up, knee_l=6 + 26 * up, knee_r=6 + 60 * up, nod=-10, lean=-7 * up), SQUAT, sq * 0.55)
        pose.update(z=0.38 * up, toe_l=30 * up, toe_r=36 * up)
        joy, fly = 1.0, 0.2 + 0.4 * up
    pose.pop("fly", None)
    j, m = pose_joints(pose, WOMAN, plant=anim != "tumble"), Model()
    R, F = j.Rt, j.Rt @ AHEAD
    if anim == "idle":
        reach(j, "r", on(j, 0.0, 0.20, -0.17), R @ vec(-0.6, 1, 0))
    if anim == "run":                                     # a fistful of sari, so that the feet can get on with it
        reach(j, "r", j.pelvis + j.R @ vec(0.20, 0.13, -0.10), R @ vec(-0.7, 1, 0))
    if anim == "cheer":                                   # claps over her head
        gap = 0.05 + 0.20 * (0.5 + 0.5 * math.cos(2 * t))
        for s, y in SIDES:
            reach(j, s, j.head + R @ vec(0.06, y * gap, 0.36), R @ vec(-0.2, y, 0))
    skin = SKINS[2]
    legs(m, j, skin, 0.86, sandal=(0.75, 0.45, 0.12))
    drape(m, j, folds(SARI, 0.80), ZARI, hem=hem, wide=1.02, flare=1.18 if hem > 1.7 else 1.0)
    m.blob(j.pelvis + j.R @ vec(-0.03, 0, -0.02), (0.165, 0.195, 0.16), j.R, SARI, k=0.08)
    if hem > 1.5:                                         # pleats
        lo = (j.an_l + j.an_r) * 0.5 + j.R @ vec(0.15, 0, 0.12)
        for y, c in ((-0.045, SARI_LIT), (0.02, (0.78, 0.06, 0.40)), (0.08, SARI_LIT)):
            m.limb(j.pelvis + j.R @ vec(0.13, y * 0.5, 0.05), lo + j.R @ vec(0, y * 1.5, 0), 0.026, 0.045, c, k=0.03)
    m.blob(j.waist + R @ vec(0.0, 0, 0.03), (0.125, 0.150, 0.17), R, SARI, k=0.04)
    m.blob(j.chest + R @ vec(0.03, 0, 0.07), (0.142, 0.182, 0.165), R, SARI, k=0.06)
    m.limb(j.throat + R @ vec(0, -0.13, -0.035), j.throat + R @ vec(0, 0.13, -0.035), 0.074, color=BLOUSE, k=0.04)
    arms(m, j, skin, BLOUSE, sleeve=0.58, thick=0.84, bangle=GOLD)
    # the loose end: over the left shoulder, then down the back or out on the wind
    sh = j.throat + R @ vec(0, -0.120, 0.050)
    m.cone(on(j, 0.15, 0.10, -0.12), sh + R @ vec(0.06, 0, -0.02), 0.075, 0.070, flat=0.45, axis=F, color=SARI_LIT, k=0.03)
    m.limb(on(j, 0.165, 0.02, -0.13), sh + R @ vec(0.075, 0.065, -0.02), 0.020, color=ZARI, k=0.01)
    m.limb(sh + R @ vec(-0.08, 0, -0.02), sh + R @ vec(0.06, 0, -0.01), 0.070, color=SARI_LIT, k=0.03)
    ribbon(m, sh + R @ vec(-0.09, 0, -0.01), R, fly, 2 * t, SARI_LIT, ZARI)
    face, q, r = head(m, j, skin, joy=joy, eye=1.35, size=1.30, neck=0.86)
    m.blob(q(0.005, 0.0, 0.122), r(0.092, 0.088, 0.034), j.Rh @ ry(-14), HAIR, k=0.05, spec=0.6)
    m.blob(q(-0.170, 0, 0.040), r(0.082, 0.092, 0.092), j.Rh, HAIR, k=0.02, spec=0.6)
    flower = lambda p: np.where((np.sin(np.arctan2(p[:, 1], p[:, 0]) * 9) > -0.45)[:, None], np.float32((1, 0.99, 0.92)), np.float32((0.86, 0.88, 0.62)))
    m.ring(q(-0.140, 0, 0.044), 0.092 * 1.3, 0.034 * 1.3, j.Rh @ ry(78), flower)
    m.limb(q(-0.20, 0.05, -0.02), q(-0.17, 0.075, -0.17), 0.038, 0.026, (1, 0.99, 0.92))
    for y in (-1, 1):
        m.blob(q(0.0, y * 0.112, -0.050), 0.020 * 1.3, color=GOLD, spec=0.9)
    # handbag in the crook of the left arm
    grip = j.el_l * 0.45 + j.ha_l * 0.55
    down = vec(0, 0, -1) if anim in ("idle", "walk") else unit(vec(-0.7, 0, -0.7)) if anim == "run" else unit(grip - j.sh_l) if anim == "tumble" else vec(0.1, -0.25, -1)
    x = unit(down * -1)
    y = unit(F - x * float(F @ x))
    B = np.stack([np.cross(y, x), y, x], axis=1).astype(np.float32)
    m.ring(grip + B @ vec(0, 0, -0.05), 0.075, 0.013, B @ ry(90) , (0.40, 0.18, 0.08))
    m.box(grip + B @ vec(0, 0, -0.20), (0.060, 0.135, 0.095), B, (0.99, 0.62, 0.12), round=0.04, spec=0.5)
    m.box(grip + B @ vec(0, 0, -0.15), (0.066, 0.138, 0.040), B, (0.80, 0.38, 0.08), round=0.03, spec=0.5)
    sharp = [(face, 0.16)]
    warm(m, skin)
    return spun(m, j, sharp, turn, (1, -0.35, 0.35)) if anim == "tumble" else (m, sharp)


# -- student: lanky, mop of hair, round spectacles, a backpack bigger than he is

STUDENT = Body(shoulder_w=0.180, chest=0.22, thigh=0.44, shin=0.45, neck=0.13, spine=0.26, upper=0.29, fore=0.28, hip_w=0.085)
SKY, NAVY, PACK = (0.62, 0.82, 0.96), (0.13, 0.17, 0.42), (1.0, 0.42, 0.10)


def student(anim, f):
    t, joy, turn, lag = 2 * math.pi * f / 8, 0.0, 0.0, 0.0       # lag: how far the backpack bounces
    if anim == "idle":
        b = (0, 0.5, 1, 0.5)[f]
        pose = dict(lean=7 - 2 * b, nod=(-4, -2, 6, 0)[f], leg_l=5, leg_r=-4, open_l=6, open_r=6, z=0, turn=(-8, -4, 0, -6)[f], knee_l=6 * b)
        lag = 0.02 * b
    elif anim == "walk":
        pose = gait(f, stride=27, knee=44, swing=0, elbow=100, sway=5, lean=9, nod=-6, arm_l=20, arm_r=20)
        lag = 0.03 * math.sin(2 * t + 0.5)
    elif anim == "run":
        pose = gait(f, stride=50, knee=84, swing=58, elbow=88, rise=0.13, bend=14, sway=9, lean=16, nod=-14, out_l=26, out_r=26)
        lag, joy = 0.08 * math.sin(2 * t), 0.8
    elif anim == "tumble":
        pose, joy, turn = floating(dict(STAR, open_l=44, open_r=30, leg_l=20, leg_r=-26, knee_r=40, out_l=100, out_r=128)), 1.0, 45 * f
        lag = 0.07
    elif anim == "land":
        pose, joy, lag = dict(LAND[f]), 1.0, (0.12, -0.05, 0.05, 0.0)[f]
    else:
        up, sq = hop(f)
        pose = mix(dict(out_l=160, out_r=160, elb_l=40 - 30 * up, elb_r=40 - 30 * up, leg_l=4 + 62 * up, leg_r=-4 - 34 * up, knee_l=8 + 84 * up, knee_r=8 + 74 * up, nod=-14, lean=-10 * up), SQUAT, sq * 0.8)
        pose.update(z=0.56 * up, toe_l=20, toe_r=40 * up)
        joy, lag = 1.0, 0.10 * (0.5 - up)
    j, m = pose_joints(pose, STUDENT, plant=anim != "tumble"), Model()
    R, F = j.Rt, j.Rt @ AHEAD
    if anim in ("idle", "walk"):                          # thumbs under the straps
        for s, y in SIDES:
            reach(j, s, on(j, 0.17, y * 0.115, 0.06), R @ vec(-0.25, y, -0.7))
    if anim == "idle" and f == 2:                         # pushes the spectacles back up
        reach(j, "r", j.head + j.Rh @ vec(0.20, 0.035, -0.03), R @ vec(0.1, 0.9, -0.6))
    skin = SKINS[0]
    legs(m, j, skin, 0.8, shoe=(0.98, 0.96, 0.92))
    trousers(m, j, NAVY, 0.80)
    torso(m, j, SKY, wide=0.80)
    m.tube(j.pelvis + R @ vec(0, 0, 0.08), j.pelvis + R @ vec(0, 0, 0.125), 0.138, 0.136, flat=0.85, axis=F, color=(0.45, 0.22, 0.10), k=0.01)
    m.cone(j.throat + R @ vec(0.115, 0, -0.045), on(j, 0.175, 0, -0.10), 0.024, 0.044, flat=0.5, axis=F, color=(0.62, 0.08, 0.20), k=0.0)
    for side in (-1, 1):
        m.limb(j.throat + R @ vec(0.02, side * 0.08, 0.055), j.throat + R @ vec(0.11, side * 0.04, -0.035), 0.030, 0.018, WHITE, k=0.01)
    arms(m, j, skin, SKY, sleeve=0.66, thick=0.78)
    P = R @ ry(-6)
    c = on(j, -0.275, 0, 0.02 + lag)
    m.box(c, (0.135, 0.195, 0.255), P, PACK, round=0.09)
    m.box(c + P @ vec(-0.13, 0, -0.09), (0.050, 0.150, 0.115), P, (0.98, 0.62, 0.16), round=0.045)
    m.box(c + P @ vec(-0.02, 0, 0.215), (0.13, 0.180, 0.030), P, (0.78, 0.22, 0.08), round=0.028)
    m.limb(c + P @ vec(0.0, 0.22, -0.17), c + P @ vec(0.0, 0.225, 0.03), 0.045, 0.040, (0.20, 0.72, 0.78), spec=0.8)
    m.limb(c + P @ vec(0.0, 0.225, 0.05), c + P @ vec(0.0, 0.225, 0.08), 0.028, color=WHITE)
    for y in (-1, 1):
        m.limb(j.throat + R @ vec(-0.12, y * 0.105, 0.04 + lag * 0.5), j.throat + R @ vec(0.075, y * 0.110, 0.035), 0.030, color=PACK, k=0.01)
        m.limb(j.throat + R @ vec(0.075, y * 0.110, 0.035), on(j, 0.135, y * 0.135, 0.00), 0.030, color=PACK, k=0.01)
        m.limb(on(j, 0.135, y * 0.135, 0.0), on(j, -0.06, y * 0.165, -0.13), 0.026, color=PACK, k=0.01)
    face, q, r = head(m, j, skin, joy=joy, eye=1.0, size=1.36, neck=0.80)
    mop = 0.35 * lag
    for x, y, up, s in ((0.045, 0.0, 0.140, 0.080), (0.075, 0.062, 0.112, 0.056), (0.070, -0.062, 0.116, 0.058), (-0.02, 0.080, 0.112, 0.070),
                        (-0.02, -0.080, 0.112, 0.070), (-0.06, 0.0, 0.150, 0.085), (-0.115, 0.05, 0.075, 0.068), (-0.115, -0.05, 0.075, 0.068), (-0.105, 0.0, 0.0, 0.066)):
        m.blob(q(x, y, up + mop), r(s, s, s * 0.88), j.Rh, HAIR, k=0.025, spec=0.4)
    m.limb(q(-0.04, 0.02, 0.21 + mop), q(-0.10, 0.03, 0.265 + mop * 2), 0.030, 0.010, HAIR, k=0.03)
    spectacles(m, j, q, 1.36, big=1.08)
    sharp = [(face, 0.17)]
    warm(m, skin)
    return spun(m, j, sharp, turn, (-0.25, 1, 0.0)) if anim == "tumble" else (m, sharp)


# -- uncle: belly, checked shirt, trousers to the ribs, a black umbrella -------

UNCLE = Body(shoulder_w=0.215, chest=0.21, thigh=0.36, shin=0.37, neck=0.05, spine=0.32, upper=0.27, fore=0.25, hip_w=0.105)
KHAKI, GREY = (0.50, 0.13, 0.17), (0.80, 0.80, 0.84)
PLAID = checks((0.99, 0.96, 0.86), (0.74, 0.86, 0.80), (0.16, 0.40, 0.62), 0.085, 0.24)
BELT = 0.27                          # height of the belt above the hips: proudly under the ribs


def umbrella(m, grip, up, opened):
    """opened 0..1. Add it before anything else: opening it carves away what is inside the dome."""
    up = unit(up)
    x = unit(np.cross(up, vec(0.31, 0.9, 0.2)))
    R = np.stack([x, np.cross(up, x), up], axis=1).astype(np.float32)
    wood, black = (0.62, 0.32, 0.12), (0.12, 0.11, 0.22)
    if opened:
        top = grip + up * 0.72
        panel = lambda p: np.where(((np.floor(np.arctan2(p[:, 1], p[:, 0]) / math.pi * 4) % 2) == 0)[:, None], np.float32(black), np.float32((0.22, 0.20, 0.36)))
        m.blob(top - up * 0.26, (0.54, 0.54, 0.28), R, panel, k=0.0, spec=0.5)
        m.blob(top - up * 0.30, (0.52, 0.52, 0.27), R, cut=True)
        m.box(top - up * 0.70, (0.80, 0.80, 0.42), R, cut=True)
        for i in range(8):
            a = math.pi / 4 * i
            m.blob(top - up * 0.30 + R @ vec(0.56 * math.cos(a), 0.56 * math.sin(a), 0), (0.16, 0.16, 0.085), R, cut=True)
        m.box(top - up * 0.055 + R @ vec(0.24, 0.13, 0), (0.09, 0.09, 0.03), R @ rz(20) @ ry(24), (0.86, 0.24, 0.20), round=0.02)
        m.limb(grip - up * 0.10, top + up * 0.09, 0.016, color=(0.70, 0.70, 0.78))
    else:
        m.limb(grip - up * 0.10, grip - up * 0.62, 0.052, 0.026, black, spec=0.5)
        m.limb(grip - up * 0.62, grip - up * 0.76, 0.012, color=(0.75, 0.72, 0.70))
        m.limb(grip - up * 0.10, grip + up * 0.02, 0.018, color=wood)
    end = grip - up * 0.12 if opened else grip + up * 0.05
    curl = -1 if opened else 1
    m.limb(grip, end, 0.024, color=wood)
    m.limb(end, end + R @ vec(0.06, 0, 0.045 * curl), 0.024, color=wood, k=0.01)
    m.limb(end + R @ vec(0.06, 0, 0.045 * curl), end + R @ vec(0.12, 0, -0.005 * curl), 0.024, color=wood, k=0.01)


def uncle(anim, f):
    t, joy, turn = 2 * math.pi * f / 8, 0.0, 0.0
    opened, up, breath = anim in ("tumble", "land", "cheer"), UP, 0.0
    if anim == "idle":
        breath = (0, 0.6, 1, 0.4)[f]
        pose = dict(lean=-9, leg_l=7, leg_r=-4, open_l=9, open_r=9, turn=(-14, 0, 14, 0)[f], nod=2)
    elif anim == "walk":
        pose = gait(f, stride=24, knee=34, swing=26, elbow=16, sway=9, lean=-9, nod=4, out_l=22, out_r=20)
        up = unit(vec(0.55 * math.cos(t), 0, 1))
        breath = 0.4 * math.sin(2 * t)
    elif anim == "run":
        pose = gait(f, stride=38, knee=70, swing=46, elbow=60, rise=0.07, bend=16, sway=13, lean=-2, nod=-8, out_l=34, out_r=30)
        joy, breath = 0.7, 0.8 * math.sin(2 * t + 1)
    elif anim == "tumble":
        pose, joy, turn = floating(dict(STAR, open_l=32, open_r=32, out_r=100, out_l=96)), 1.0, 45 * f
    elif anim == "land":
        pose, joy = dict(LAND[f]), 1.0
    else:
        h, sq = hop(f)
        pose = mix(dict(out_l=140, out_r=150, elb_r=4, elb_l=20, leg_l=6, leg_r=-6, knee_l=10 + 40 * h, knee_r=10 + 40 * h, open_l=10 + 22 * h, open_r=10 + 22 * h, nod=-10, lean=-8), SQUAT, sq * 0.6)
        pose.update(z=0.32 * h, toe_l=24 * h, toe_r=24 * h)
        joy, breath = 1.0, 1.0 - 2 * h
    if anim == "tumble":
        pose["z"] += 0.10                                 # shorter legs: keep the belly at MIDDLE
    j, m = pose_joints(pose, UNCLE, plant=anim != "tumble"), Model()
    R, F = j.Rt, j.Rt @ AHEAD
    if anim == "idle":                                    # both hands on the umbrella, like a man inspecting a building site
        reach(j, "r", j.pelvis + vec(0.30, 0.13, 0.13), R @ vec(-0.5, 1, 0))
        reach(j, "l", j.pelvis + vec(-0.17, -0.13, 0.10), R @ vec(-0.6, -1, 0))
    if anim == "run":                                     # newspaper on his head
        reach(j, "l", j.head + j.Rh @ vec(0.02, -0.13, 0.17), R @ vec(0, -1, 0))
        up = unit(vec(-0.75, 0, 0.7 + 0.2 * math.sin(2 * t)))
    if opened:
        out = j.Rf_r @ vec(0, 0, -1)
        up = {"tumble": out, "land": unit(out + UP * 0.5), "cheer": unit(out * 0.6 + UP)}[anim]
    umbrella(m, palm(j, "r"), up, opened)
    skin, belly = SKINS[2], 0.17 + 0.014 * breath
    legs(m, j, skin, 0.95, shoe=(0.36, 0.16, 0.10))
    trousers(m, j, KHAKI, 1.10)

    def dressed(line):
        """Shirt above the belt line, trousers below, in one colour function."""
        def tex(p):
            c = np.where((p[:, 2] > line)[:, None], PLAID(p), np.float32(KHAKI))
            belt = np.abs(p[:, 2] - line) < 0.026
            c = np.where(belt[:, None], np.float32((0.24, 0.10, 0.09)), c)
            return np.where((belt & (np.abs(p[:, 1]) < 0.035) & (p[:, 0] > 0))[:, None], np.float32(GOLD), c).astype(np.float32)
        return tex
    w = j.waist + R @ vec(belly * 0.60, 0, 0.03)
    m.blob(w, (0.135 + belly * 0.75, 0.185 + belly * 0.42, 0.225 + belly * 0.2), R, dressed(BELT - UNCLE.spine * 0.45 - 0.03), k=0.05)
    m.blob(j.chest + R @ vec(0.015, 0, 0.07), (0.165, 0.225, 0.18), R, dressed(BELT - UNCLE.spine - 0.07), k=0.07)
    m.limb(j.throat + R @ vec(0, -0.16, -0.035), j.throat + R @ vec(0, 0.16, -0.035), 0.084, color=(0.95, 0.72, 0.58), k=0.05)
    for side in (-1, 1):
        m.limb(j.throat + R @ vec(0.02, side * 0.10, 0.050), j.throat + R @ vec(0.13, side * 0.050, -0.045), 0.034, 0.020, (0.98, 0.93, 0.84), k=0.01)
    m.limb(on(j, 0.17, 0.10, 0.12), on(j, 0.185, 0.10, 0.06), 0.014, color=(0.10, 0.25, 0.62))         # pen in the pocket
    arms(m, j, skin, PLAID, sleeve=0.72, thick=0.98)
    face, q, r = head(m, j, skin, hair=None, brow=GREY, moustache=1.35, joy=joy, frown=0 if joy else 0.7, size=1.38)
    for y in (-1, 1):
        m.blob(q(-0.045, y * 0.094, 0.026), r(0.066, 0.030, 0.052), j.Rh, GREY, k=0.02)
    m.blob(q(-0.100, 0, 0.012), r(0.036, 0.090, 0.056), j.Rh, GREY, k=0.02)
    m.limb(q(0.01, -0.05, 0.142), q(-0.02, 0.06, 0.140), 0.008, color=GREY, k=0.01)      # the last loyal hairs
    spectacles(m, j, q, 1.38, rim=(0.30, 0.13, 0.08), big=0.86)
    if anim == "run":
        page = lambda p: np.where(((np.floor(p[:, 0] * 34) % 2 == 0) & (np.abs(p[:, 1]) < 0.15))[:, None], np.float32((0.45, 0.45, 0.52)), np.float32((0.97, 0.95, 0.88)))
        m.box(q(0.01, 0, 0.165), (0.16, 0.20, 0.014), j.Rh @ rx(6 * math.sin(2 * t)), page, round=0.01)
    sharp = [(face, 0.18)]
    warm(m, skin)
    return spun(m, j, sharp, turn, (1, 0.45, 0.15)) if anim == "tumble" else (m, sharp)


# -- Kaapi Kamala: one heading, pouring a metre of coffee ----------------------

KAMALA = Body(shoulder_w=0.240, chest=0.235, thigh=0.38, shin=0.38, neck=0.06, spine=0.30, upper=0.34, fore=0.32, hip_w=0.12)
TEAL, TEAL_LIT, APRON, STEEL = (0.03, 0.50, 0.50), (0.10, 0.66, 0.62), (0.97, 0.90, 0.74), (0.86, 0.89, 0.95)


def tumbler(m, at, up, r=0.052, tall=0.13):
    up = unit(up)
    m.tube(at - up * tall * 0.5, at + up * tall * 0.5, r * 0.80, r * 1.05, color=STEEL, spec=1.6)
    m.ring(at + up * tall * 0.5, r * 1.05, 0.010, _facing(up), (1.0, 1.0, 0.96), spec=1.6)


def _facing(z):
    x = unit(np.cross(z, vec(0.3, 0.9, 0.1)))
    return np.stack([x, np.cross(z, x), z], axis=1).astype(np.float32)


def kamala(anim, f):
    high = (0.10, 0.45, 0.80, 0.97, 1.0, 1.0, 0.97, 0.80, 0.48, 0.18)[f]      # how high the pouring hand is
    pose = dict(lean=-3 - 3 * high, side=-7 * high, twist=6, leg_l=3, leg_r=-3, open_l=7, open_r=7,
                turn=-40, nod=4 - 4 * high, tilt=5)       # she looks at you, not at the coffee
    j, m = pose_joints(pose, KAMALA), Model()
    R, F = j.Rt, j.Rt @ AHEAD
    # her right hand (left on screen) climbs overhead; the left stays low and far out, so the coffee falls clear of her
    top = vec(0.36 - 0.18 * high, 0.24 + 0.14 * high, 1.20 + 0.78 * high)
    low = vec(0.52 + 0.04 * high, 0.10 + 0.04 * high, 1.00 - 0.12 * high)
    reach(j, "r", top, vec(-0.5, 1, -0.2))
    reach(j, "l", low, vec(-0.2, -1, -0.5))
    skin = SKINS[0]
    legs(m, j, skin, 1.0)
    drape(m, j, folds(TEAL, 0.80), ZARI, hem=1.88, wide=1.30, flare=1.1)
    m.blob(j.pelvis + j.R @ vec(-0.02, 0, 0.02), (0.22, 0.29, 0.22), j.R, TEAL, k=0.08)
    m.blob(j.waist + R @ vec(0.03, 0, 0.03), (0.21, 0.255, 0.21), R, TEAL, k=0.05)
    m.blob(j.chest + R @ vec(0.03, 0, 0.08), (0.190, 0.250, 0.185), R, TEAL, k=0.06)
    m.limb(j.throat + R @ vec(0, -0.15, -0.04), j.throat + R @ vec(0, 0.15, -0.04), 0.088, color=(0.92, 0.42, 0.14), k=0.04)
    arms(m, j, skin, (0.92, 0.42, 0.14), sleeve=0.66, thick=1.16, bangle=GOLD)
    # sari end over the left shoulder, tucked in at the waist: she is working
    sh = j.throat + R @ vec(0, -0.13, 0.055)
    m.cone(on(j, 0.17, 0.12, -0.10), sh + R @ vec(0.05, 0, -0.02), 0.085, 0.080, flat=0.45, axis=F, color=TEAL_LIT, k=0.03)
    m.limb(on(j, 0.20, 0.02, -0.10), sh + R @ vec(0.075, 0.08, -0.02), 0.022, color=ZARI, k=0.01)
    m.cone(sh + R @ vec(-0.02, 0, 0), on(j, -0.20, 0.05, -0.20), 0.080, 0.10, flat=0.4, axis=F, color=TEAL_LIT, k=0.03)
    # apron
    m.cone(on(j, 0.225, 0, -0.10), j.pelvis + j.R @ vec(0.26, 0, -0.42), 0.140, 0.235, flat=0.28, axis=F, color=APRON, k=0.02)
    m.box(j.pelvis + j.R @ vec(0.305, 0.05, -0.16), (0.012, 0.085, 0.060), j.R, (0.86, 0.36, 0.20), round=0.01)
    m.tube(j.pelvis + j.R @ vec(0.02, 0, 0.09), j.pelvis + j.R @ vec(0.02, 0, 0.15), 0.262, 0.256, flat=0.90, axis=F, color=(0.86, 0.36, 0.20), k=0.01)
    face, q, r = head(m, j, skin, hair=HAIR, frown=0.9, size=1.44, eye=1.15, neck=1.1)
    silver = (0.62, 0.62, 0.72)                            # a tight grey bun, high up, daring anyone to mention it
    m.blob(q(-0.090, 0, 0.205), r(0.062, 0.066, 0.056), j.Rh, silver, k=0.01, spec=0.5)
    m.ring(q(-0.082, 0, 0.170), 0.066, 0.016, j.Rh @ ry(-20), (0.90, 0.30, 0.16))
    for y in (-1, 1):
        m.blob(q(0.0, y * 0.112, -0.050), 0.026, color=GOLD, spec=0.9)
    m.blob(q(0.128, 0.026, -0.022), 0.012, color=GOLD, spec=0.9)
    # coffee
    a, b = palm(j, "r"), palm(j, "l")
    tip = unit(vec(0.95, 0.10, 0.10 - 0.35 * high))
    tumbler(m, a + vec(0.03, 0.02, 0.02), tip)
    tumbler(m, b + vec(0.03, 0, 0.04), vec(-0.15, 0.05, 1), 0.066, 0.10)
    start, end = a + vec(0.03, 0.02, 0.02) + tip * 0.07, b + vec(0.03, -0.01, 0.07)
    n, last = 9, start
    for i in range(1, n + 1):
        u = i / n
        p = start + (end - start) * vec(u, u, 0) + vec(0.16 * high * 4 * u * (1 - u), 0, float(end[2] - start[2]) * (0.15 * u + 0.85 * u * u))
        p = p + vec(0, 0.012 * math.sin(u * 9 + f * 2.2) * high, 0)
        foam = (1.0, 0.86, 0.62) if (i + f) % 3 == 0 else (0.88, 0.56, 0.28)
        m.limb(last, p, 0.032 - 0.006 * u, 0.032 - 0.006 * u, foam, k=0.008, spec=0.6, emit=0.6)
        last = p
    m.blob(end, (0.052, 0.052, 0.022), color=(0.97, 0.84, 0.62), emit=0.3)
    warm(m, skin)
    turn = rz(90)                                          # she faces +y: down-left on screen
    m = m.turned(turn)
    return m, [(turn @ vec(*face), 0.19)]


# -- the cow -------------------------------------------------------------------

HIDE, SMOKE, PINK = (0.90, 0.87, 0.82), (0.60, 0.60, 0.70), (0.70, 0.46, 0.46)


def cow(anim, f):
    m, t = Model(), 2 * math.pi * f / 8
    walk = anim == "walk"
    chew = math.sin(2 * t)                                 # two chews a loop
    ear = (0, 0, 0, 0, 0, 34, -10, 18)[f] if not walk else 6 * math.sin(2 * t)
    tail = 0.10 * math.sin(t)
    nod = 0.030 * math.cos(2 * t) if walk else 0.008 * math.sin(t)
    bob = 0.012 * math.cos(2 * t) if walk else 0.0
    # four legs like temple pillars, minus the temple
    for x, y, hind, ph in ((0.46, -0.20, 0, 0.0), (0.46, 0.20, 0, math.pi), (-0.62, -0.20, 1, math.pi * 1.5), (-0.62, 0.20, 1, math.pi * 0.5)):
        c, s = math.cos(t + ph), math.sin(t + ph)
        step, lift = (0.17 * c, 0.10 * max(0.0, -s)) if walk else (0, 0)
        top = vec(x, y * 0.95, 0.86 + bob)
        foot = vec(x + step + (0.02 if not hind else -0.04), y * 1.10, 0.08 + lift)
        knee = (top + foot) * 0.5 + vec((0.05 if not hind else -0.07) + 0.05 * (lift > 0), 0, 0.02 + lift * 0.4)
        m.limb(top, knee, 0.185 if hind else 0.160, 0.096, HIDE, k=0.08)
        m.limb(knee, foot, 0.088, 0.074, SMOKE, k=0.05)
        m.tube(foot + vec(0.01, 0, -0.02), foot + vec(0.02, 0, -0.08), 0.082, 0.104, color=(0.20, 0.15, 0.22), k=0.01)
    up = vec(0, 0, bob)
    m.limb(vec(-0.60, 0, 1.02) + up, vec(0.42, 0, 0.98) + up, 0.325, 0.340, HIDE, k=0.08)
    m.blob(vec(-0.10, 0, 0.90) + up, (0.56, 0.375, 0.33), color=HIDE, k=0.08)
    m.blob(vec(-0.66, 0, 1.12) + up, (0.24, 0.27, 0.20), color=HIDE, k=0.08)
    m.blob(vec(0.40, 0, 1.36) + up, (0.225, 0.135, 0.215), ry(-16), SMOKE, k=0.09)          # the hump
    m.blob(vec(0.30, 0, 1.52) + up, (0.12, 0.10, 0.09), ry(-30), SMOKE, k=0.09)
    hd = vec(1.00, 0, 1.30 + nod) + up
    m.cone(vec(0.44, 0, 1.06) + up, hd + vec(-0.06, 0, -0.02), 0.29, 0.155, flat=0.72, axis=(0, 1, 0), color=HIDE, k=0.08)
    m.cone(vec(0.86, 0, 1.00) + up, vec(0.62, 0, 0.66) + up, 0.07, 0.10, flat=0.38, axis=(0, 1, 0), color=(0.86, 0.82, 0.82), k=0.06)   # dewlap
    m.cone(vec(0.62, 0, 0.66) + up, vec(0.42, 0, 0.62) + up, 0.10, 0.09, flat=0.40, axis=(0, 1, 0), color=(0.86, 0.82, 0.82), k=0.06)
    # head: long, calm, slightly down
    H = ry(38)
    at = lambda x, y, z: hd + H @ vec(x, y, z)
    m.blob(at(0.02, 0, 0.02), (0.17, 0.130, 0.140), H, HIDE, k=0.05)
    m.limb(at(0.08, 0, 0.0), at(0.27, 0, -0.01), 0.110, 0.082, HIDE, k=0.04)
    m.blob(at(0.31, 0, 0.0), (0.075, 0.092, 0.078), H, (0.42, 0.34, 0.42), k=0.02, spec=0.5)
    m.blob(at(0.25 + 0.01 * chew, 0.030 * chew, -0.085), (0.105, 0.062, 0.036), H, (0.80, 0.72, 0.72), k=0.02)
    for i, (y, z) in enumerate(((0.9, -0.2), (0.6, 0.15), (1.0, 0.35))):                      # lunch
        o = at(0.29, 0.05, -0.075) + vec(0, 0.030 * chew, 0)
        m.limb(o, o + vec(0.05 * i, y * 0.15, z * 0.15 - 0.03 + 0.03 * chew), 0.018, 0.012, (0.34, 0.68, 0.14))
    for y in (-1, 1):
        m.blob(at(0.365, y * 0.038, 0.020), (0.018, 0.020, 0.016), H, (0.14, 0.08, 0.14))
        m.blob(at(0.090, y * 0.108, 0.045), (0.042, 0.026, 0.034), H, (0.10, 0.06, 0.10), spec=1.5)
        m.limb(at(0.045, y * 0.112, 0.082), at(0.135, y * 0.105, 0.066), 0.020, color=(0.80, 0.76, 0.78), k=0.01)   # heavy, contented lids
        flick = ear * (1 if y > 0 else 0.15)
        E = rx(-y * (18 - flick))
        root = at(-0.055, y * 0.125, 0.02)
        m.blob(root + E @ vec(0, y * 0.135, -0.02), (0.045, 0.155, 0.070), E @ rz(-y * 16), HIDE, k=0.03)
        m.blob(root + E @ vec(0.030, y * 0.145, -0.02), (0.026, 0.110, 0.045), E @ rz(-y * 16), PINK)
        # horns: painted blue, yellow and red, brass tips
        p0 = at(-0.05, y * 0.070, 0.115)
        p1, p2, p3 = (p0 + vec(*v) for v in ((0.02, y * 0.140, 0.080), (0.03, y * 0.190, 0.260), (0.07, y * 0.120, 0.410)))
        m.limb(p0, p1, 0.050, 0.044, (0.08, 0.34, 0.78), k=0.01, spec=0.6)
        m.limb(p1, p2, 0.044, 0.034, (0.98, 0.72, 0.10), k=0.008, spec=0.6)
        m.limb(p2, p3, 0.034, 0.020, (0.90, 0.16, 0.12), k=0.008, spec=0.6)
        m.blob(p3, 0.034, color=GOLD, spec=1.2)
    # rope, beads and bell
    N = ry(62)
    beads = lambda p: np.where((np.sin(np.arctan2(p[:, 1], p[:, 0]) * 11) > 0)[:, None], np.float32((0.92, 0.22, 0.14)), np.float32((0.98, 0.76, 0.18)))
    m.ring(vec(0.74, 0, 1.06) + up, 0.225, 0.030, N, beads)
    swing = 0.05 * math.sin(2 * t) if walk else 0.012 * math.sin(2 * t)
    b = vec(0.86, swing, 0.80) + up
    m.tube(b, b - vec(0.0, 0, 0.13), 0.050, 0.092, color=(0.98, 0.70, 0.18), spec=1.5)
    m.blob(b - vec(0, 0, 0.14), 0.030, color=(0.40, 0.22, 0.10))
    # tail
    r0, r1 = vec(-0.86, 0, 1.18) + up, vec(-0.99, tail * 0.7, 0.85) + up
    r2 = vec(-0.97, tail * 2.0, 0.52) + up
    m.limb(r0, r1, 0.045, 0.028, HIDE, k=0.03)
    m.limb(r1, r2, 0.028, 0.022, HIDE, k=0.02)
    m.cone(r2, r2 + vec(-0.02, tail * 0.9, -0.20), 0.048, 0.060, color=(0.18, 0.13, 0.20), k=0.02)
    return m, [(tuple(float(v) for v in at(0.10, 0, 0.03)), 0.30)]


WHO = dict(man_city=man, woman_city=woman, student_city=student, uncle_city=uncle, kamala_city=kamala, cow_city=cow)

if __name__ == "__main__":
    for arg in sys.argv[1:] or WHO:
        name, _, anims = arg.partition(":")
        sheet.bake(name, WHO[name], only=anims.split(",") if anims else None)
        print(name, anims or "all", "done", flush=True)
