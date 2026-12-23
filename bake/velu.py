"""Voltage Star Velu, for the city and the brawl. Run: python -m bake.velu [sheet] [animation ...]

velu(pose) takes every key of bake.rig.pose_joints plus these, all optional and all safe to mix():
    air                 1 = hang the body from its hips at 0.89 m instead of planting a foot
    palm_l palm_r       0 fist .. 1 flat open hand;  point_*  index finger out;  thumb_*  thumb out
    big_l big_r         extra hand size (0.4 = 40% bigger);  long_*  stretch the arm;  kick_*  stretch the leg
    tow tow_l tow_r     where the towel ends point: 0 hangs, 90 ahead, 180 up, 250 streams behind, 340 down the back
    curl curl_l curl_r  bend along the towel ends
    fly                 how far the open shirt blows back, degrees
    drop                lets the folded lungi down (0.9 = ankles);  flare  spins it out;  swing  drags the hem back, metres
    tall                extra quiff
"""
from __future__ import annotations

import functools
import math
import sys

import numpy as np

from bake.dress import GOLD, SKINS, checks, head, legs
from bake.rig import AHEAD, DOWN, RIGHT, SIDES, Body, mix, pose_joints
from bake.sdf import Model, ry, unit, vec

SKIN, SHIRT, VEST, RED = SKINS[0], (0.98, 0.68, 0.10), (0.93, 0.90, 0.82), (0.86, 0.13, 0.10)
LUNGI = checks((0.05, 0.42, 0.50), (0.08, 0.55, 0.60), (0.92, 0.88, 0.66))
FLAP = checks((0.09, 0.52, 0.58), (0.14, 0.66, 0.68), (0.97, 0.92, 0.72), 0.06)
BELT, FRINGE = (0.90, 0.85, 0.66), (0.99, 0.82, 0.36)
BODY = Body(shoulder_w=0.275, chest=0.28, thigh=0.41, shin=0.41, neck=0.08)


# -- the model ---------------------------------------------------------------

def _torso(m, j):
    """Barrel chest, narrow waist, open shirt over a vest."""
    R, F = j.Rt, j.Rt @ AHEAD
    vest, shirt = np.array(VEST, np.float32), np.array(SHIRT, np.float32)

    def body(p):
        front = (p[:, 0] > 0) & (np.abs(p[:, 1]) < 0.066 + 0.12 * np.clip(p[:, 2] + 0.05, 0, 1))
        return np.where(front[:, None], vest, shirt)
    m.blob(j.waist + R @ vec(0, 0, 0.03), (0.122, 0.158, 0.20), R, body, k=0.04)
    m.blob(j.chest + R @ vec(0.020, 0, 0.09), (0.165, 0.250, 0.20), R, body, k=0.06)
    m.blob(j.chest + R @ vec(0.075, 0, 0.12), (0.118, 0.205, 0.125), R, body, k=0.05)
    m.limb(j.throat + R @ vec(0, -0.19, -0.035), j.throat + R @ vec(0, 0.19, -0.035), 0.092, 0.092, SHIRT, k=0.05)
    light = tuple(min(1.0, c * 1.12 + 0.03) for c in SHIRT)
    for _, y in SIDES:
        m.cone(j.throat + R @ vec(0.115, y * 0.098, -0.02), j.pelvis + R @ vec(0.150, y * 0.118, 0.10), 0.034, 0.048, flat=0.6, axis=F, color=SHIRT, k=0.015)
        m.limb(j.throat + R @ vec(0.02, y * 0.110, 0.062), j.throat + R @ vec(0.140, y * 0.086, -0.050), 0.036, 0.022, light, k=0.01)


def _shirt_tails(m, j, g):
    R, back = j.Rt, 14 + g("fly")
    for _, y in SIDES:
        a = j.waist + R @ vec(-0.070, y * 0.105, 0.02)
        turn = R @ ry(back)
        b = a + turn @ vec(0, y * 0.02, -0.20 - 0.0007 * g("fly"))
        m.cone(a, b, 0.075, 0.098, flat=0.34, axis=turn @ AHEAD, color=SHIRT, k=0.03)


def _hand(m, j, g, s, y):
    """A big cartoon hand. Local axes: -z along the fingers, +x to the thumb, -y*side to the palm."""
    z, Rf = 1.18 + g("big_" + s), getattr(j, "Rf_" + s)
    flat, point, thumb = g("palm_" + s), max(g("palm_" + s), g("point_" + s)), max(g("palm_" + s), g("thumb_" + s))
    at = lambda x, inward, down: getattr(j, "ha_" + s) + Rf @ vec(x * z, -y * inward * z, -down * z)
    m.blob(at(0, 0, 0.052), (0.053 * z, (0.045 - 0.012 * flat) * z, 0.056 * z), Rf, SKIN, k=0.02)
    for n, x in enumerate((0.038, 0.013, -0.012, -0.036)):
        out = point if n == 0 else flat
        a = math.radians(105 * (1 - out))
        fan = 1 + 0.75 * out
        size = 0.0195 - 0.0012 * n + 0.004 * (n == 0) * out
        k1 = (x * fan, 0.004 + 0.040 * math.sin(a), 0.088 + 0.045 * math.cos(a))
        b = a * 1.75
        k2 = (x * (fan + 0.35 * out), k1[1] + 0.050 * math.sin(b), k1[2] + (0.050 + 0.012 * (n in (0, 1)) * out) * math.cos(b))
        m.limb(at(x, 0.004, 0.085), at(*k1), size * z, size * z, SKIN, k=0.008)
        m.limb(at(*k1), at(*k2), size * z, size * 0.82 * z, SKIN, k=0.006)
    m.limb(at(0.034, 0.012, 0.030), at(0.058 + 0.022 * thumb, 0.030 * (1 - 0.6 * thumb), 0.062 - 0.010 * thumb), 0.024 * z, 0.021 * z, SKIN, k=0.012)
    tip = (0.112, 0.014, 0.066) if thumb > 0.5 else (0.030, 0.056, 0.092)
    m.limb(at(0.058 + 0.022 * thumb, 0.030 * (1 - 0.6 * thumb), 0.062 - 0.010 * thumb), at(*tip), 0.021 * z, 0.017 * z, SKIN, k=0.01)
    return at(0.03, 0, 0.12)


def _arms(m, j, g):
    tips = []
    for s, y in SIDES:
        sh, el, ha, Rf = (getattr(j, n + s) for n in ("sh_", "el_", "ha_", "Rf_"))
        m.limb(sh, el, 0.082, 0.062, SKIN, k=0.02)
        m.limb(sh, sh * 0.7 + el * 0.3, 0.108, 0.102, SHIRT, k=0.05)
        m.tube(sh * 0.75 + el * 0.25, sh * 0.42 + el * 0.58, 0.104, 0.118, color=SHIRT, k=0.03)
        m.limb(el, ha, 0.062, 0.045, SKIN, k=0.02)
        m.blob(el * 0.7 + ha * 0.3, (0.068, 0.068, 0.100), Rf, SKIN, k=0.03)
        m.ring(ha + Rf @ vec(0, 0, 0.022), 0.054, 0.020, Rf, GOLD, spec=0.9)
        tips.append(_hand(m, j, g, s, y))
    return tips


def _lungi(m, j, g):
    """Folded at the knee, one cloth: the checks run on across every piece."""
    R, hem, flare = j.R, 0.86 + g("drop"), g("flare")
    F, drag = R @ AHEAD, R @ vec(-g("swing"), 0, 0)

    def piece(a, b, ra, rb, tex, flat, k, round=0.012):
        off = R.T @ (a - j.pelvis)
        p = m.tube(a, b, ra, rb, flat=flat, axis=F, color=lambda q: tex(q + off), k=k, round=round)
        p.rot = R
    piece(j.pelvis + R @ vec(0, 0, 0.13), j.pelvis + R @ vec(0, 0, -0.12), 0.148, 0.190, LUNGI, 0.84, 0.0)
    ends = []
    for s, y in SIDES:
        hip, kn, an = (getattr(j, n + s) for n in ("hip_", "kn_", "an_"))
        f = min(hem, 1.0)
        end = hip * (1 - f) + kn * f + drag + R @ vec(0, y * 0.10, 0.05) * flare
        piece(hip + R @ vec(0, 0, 0.06), end, 0.150, 0.172 * (1 + 0.45 * flare), LUNGI, 0.94, 0.11, 0.02)
        if hem > 1:
            low = kn * (2 - hem) + an * (hem - 1) + drag
            piece(kn * 1.05 - an * 0.05, low, 0.165, 0.178, LUNGI, 0.94, 0.11, 0.02)
            end = low
        ends.append(end)
    gap = float(np.linalg.norm(ends[0] - ends[1]))
    if gap > 0.24:                          # cloth stretched between the thighs, so it stays a skirt
        for t in (0.36, 0.64) if gap > 0.4 else (0.5,):
            mid = ends[0] * (1 - t) + ends[1] * t
            top = j.pelvis + R @ vec(0, 0, -0.03)
            piece(top, top * 0.10 + mid * 0.90, 0.13, 0.135, LUNGI, 0.94, 0.12, 0.02)
    s, y = max(SIDES, key=lambda e: g("leg_" + e[0]))
    up = math.radians(max(0.0, g("leg_" + s)) * 0.85)
    length = 0.33 + 0.30 * g("drop")
    a = j.pelvis + R @ vec(0.130, 0.02, 0.09)
    b = j.pelvis + R @ vec(0.165 + length * math.sin(up) * 0.95, y * 0.055 * min(1, up * 2), 0.075 - length * math.cos(up)) + drag * 0.5
    piece(a, b, 0.10, 0.140, FLAP, 0.32, 0.01)
    m.tube(j.pelvis + R @ vec(0, 0, 0.092), j.pelvis + R @ vec(0, 0, 0.155), 0.158, 0.150, flat=0.84, axis=F, color=BELT, k=0.01, round=0.02)


def _towel(m, j, g):
    """Round the neck, one end longer than the other."""
    R = j.Rt
    sh = j.throat + R @ vec(0, 0, 0.055)
    m.limb(sh + R @ vec(-0.012, -0.10, 0), sh + R @ vec(-0.012, 0.10, 0), 0.058, 0.058, RED, k=0.03)
    for s, y in SIDES:
        aim, bend = g("tow") + g("tow_" + s), g("curl") + g("curl_" + s)
        t = min(1.0, max(0.0, (aim - 60) / 90))
        behind = t * t * (3 - 2 * t)
        long = (0.125 if s == "l" else 0.18) * (1 + 0.25 * behind)
        top = sh + R @ vec(0, y * 0.10, -0.004)
        lip = (j.chest + R @ vec(0.186, y * 0.128, 0.15)) * (1 - behind) + (j.throat + R @ vec(-0.115, y * 0.115, 0.045)) * behind
        m.cone(top, lip, 0.056, 0.054, flat=0.36, axis=R @ (AHEAD * 0.8 + vec(0, 0, 0.6)), color=RED, k=0.02)
        for n, (size, wide) in enumerate(((long, 0.056), (long, 0.066), (0.035, 0.070))):
            turn = R @ ry(-(aim + bend * n))
            nxt = lip + turn @ DOWN * size + R @ vec(0, y * 0.010, 0)
            m.cone(lip, nxt, wide - 0.006, wide, flat=0.30, axis=turn @ AHEAD, color=RED if n < 2 else FRINGE, k=0.02 if n < 2 else 0.004)
            lip = nxt


def velu(pose: dict):
    """The approved look: open yellow shirt, white vest, folded teal lungi, red towel, aviators, quiff, moustache."""
    g = lambda name: float(pose.get(name, 0.0))
    j, m = pose_joints(pose, BODY, plant=g("air") < 0.5), Model()
    for s, _ in SIDES:                      # rubber limbs for blows that overshoot
        for a, b, c, more in (("sh_", "el_", "ha_", g("long_" + s)), ("hip_", "kn_", "an_", g("kick_" + s))):
            if more:
                A, B, C = (getattr(j, n + s) for n in (a, b, c))
                setattr(j, b + s, A + (B - A) * (1 + more))
                setattr(j, c + s, A + (C - A) * (1 + more))
    legs(m, j, SKIN, thick=1.1)
    _lungi(m, j, g)
    _torso(m, j)
    _shirt_tails(m, j, g)
    tips = _arms(m, j, g)
    face = head(m, j, SKIN, glasses=(0.04, 0.10, 0.16), size=1.34, quiff=1.2 + g("tall"), moustache=1.2)
    _towel(m, j, g)
    m.ring(j.throat + j.Rt @ vec(0.075, 0, -0.058), 0.100, 0.012, j.Rt @ ry(38), GOLD, spec=1.0)
    sharp = [(face, 0.17)]
    for (s, _), tip in zip(SIDES, tips):
        if max(g("palm_" + s), g("point_" + s), g("thumb_" + s)) > 0.5:
            sharp.append((tuple(float(v) for v in tip), 0.11))
    return m, sharp


# -- posing helpers ----------------------------------------------------------

def reach(pose, s, frame, spot, pole=(-0.3, 1.0, -0.6), grip=0.09):
    """The pose with one hand put on a spot. frame: 'head', 'chest' or 'hips'; spot and pole
    (which way the elbow points) are (ahead, outward, up) in that frame, metres."""
    y = dict(SIDES)[s]
    j = pose_joints(pose, BODY, plant=pose.get("air", 0) < 0.5)
    at, R = {"head": (j.head, j.Rh), "chest": (j.chest, j.Rt), "hips": (j.pelvis, j.R)}[frame]
    flip = vec(1, y, 1)
    d = j.Rt.T @ (at + R @ (vec(*spot) * flip) - getattr(j, "sh_" + s))
    pole, up, fore = vec(*pole) * flip, BODY.upper, BODY.fore + grip
    far = min(float(np.linalg.norm(d)), (up + fore) * 0.995)
    far = max(far, abs(up - fore) * 1.05)
    d = unit(d)
    out = unit(pole - d * float(pole @ d))
    c = (up * up + far * far - fore * fore) / (2 * up * far)
    u = d * c + out * math.sqrt(max(0.0, 1 - c * c))
    bend = 180 - math.degrees(math.acos(max(-1.0, min(1.0, (up * up + fore * fore - far * far) / (2 * up * fore)))))
    z = -u
    x = unit(d - u * float(d @ u))
    M = np.stack([x, np.cross(z, x), z], 1)
    swing, lift, spin = (math.degrees(v) for v in (math.atan2(M[0, 2], M[2, 2]), -math.asin(max(-1.0, min(1.0, float(M[1, 2])))), math.atan2(M[1, 0], M[1, 1])))
    return {**pose, "arm_" + s: -swing, "out_" + s: y * lift, "tw_" + s: y * spin, "elb_" + s: bend}


def mirror(pose):
    """Left for right."""
    other = {"_l": "_r", "_r": "_l"}
    out = {}
    for k, v in pose.items():
        if k[-2:] in other:
            out[k[:-2] + other[k[-2:]]] = v
        else:
            out[k] = -v if k in ("twist", "side", "turn", "tilt", "roll", "yaw") else v
    return out


def far(a, b, t=1.2):
    """Past b, coming from a: the overshoot."""
    return mix(a, b, t)


# -- key poses ---------------------------------------------------------------

IDLE = dict(twist=8, lean=-5, arm_l=12, out_l=24, elb_l=35, arm_r=-6, out_r=26, elb_r=28, leg_l=14, leg_r=-14,
            knee_l=6, knee_r=4, open_l=9, open_r=9, turn=-6, nod=-4)
PUNCH = dict(twist=-38, lean=14, arm_r=92, out_r=4, elb_r=4, arm_l=40, out_l=20, elb_l=105, leg_l=38, knee_l=38,
             leg_r=-34, knee_r=10, turn=30, nod=4, open_l=6, open_r=8)
KICK = dict(lean=-24, twist=10, leg_r=98, knee_r=4, open_r=8, leg_l=-4, knee_l=12, arm_l=50, out_l=50, elb_l=70,
            arm_r=-30, out_r=60, elb_r=40, toe_r=-10)


def _swagger(breath, twirl):
    """Weight on one hip, fist on the other, thumb at the moustache."""
    p = dict(twist=14, lean=-9 - 2.5 * breath, side=5, leg_l=20, leg_r=-13, knee_l=16, knee_r=2, open_l=15, open_r=11,
             turn=-10, nod=-5 - 3 * breath, tilt=-6, z=0.0, thumb_l=1, tow=6 + 4 * breath, tow_r=4 * breath, fly=6 * breath)
    p = reach(p, "r", "hips", (-0.03, 0.235, 0.10), pole=(-0.45, 1.0, 0.1), grip=0.05)
    return reach(p, "l", "head", (0.150 + 0.012 * twirl, 0.070 + 0.055 * twirl, -0.050 + 0.035 * twirl), pole=(0.3, 1.0, -0.15), grip=0.12)


def _on_hip(p, s):
    return reach(p, s, "hips", (-0.03, 0.235, 0.10), pole=(-0.45, 1.0, 0.1), grip=0.05)


_RUN = (
    dict(lean=3, twist=26, turn=-20, nod=-6, leg_r=52, knee_r=12, toe_r=-22, leg_l=-34, knee_l=52, toe_l=45,
         arm_l=62, out_l=14, elb_l=96, arm_r=-62, out_r=18, elb_r=78, z=0.03, tow=248, curl=-16, fly=52, swing=0.05),
    dict(lean=7, twist=15, turn=-10, nod=-8, leg_r=36, knee_r=46, leg_l=-14, knee_l=108, toe_l=55,
         arm_l=34, out_l=16, elb_l=88, arm_r=-34, out_r=20, elb_r=74, z=0.0, tow=262, curl=14, fly=66, swing=0.02),
    dict(lean=5, twist=-4, turn=4, nod=-6, leg_r=-6, knee_r=14, leg_l=44, knee_l=112, toe_l=30,
         arm_l=-12, out_l=20, elb_l=82, arm_r=14, out_r=18, elb_r=84, z=0.0, tow=256, curl=26, fly=58, swing=0.03),
    dict(lean=2, twist=-20, turn=16, nod=-5, leg_r=-42, knee_r=10, toe_r=50, leg_l=74, knee_l=78, toe_l=-5,
         arm_l=-50, out_l=18, elb_l=78, arm_r=54, out_r=14, elb_r=94, z=0.09, tow=240, curl=4, fly=46, swing=0.06),
)


def _runs():
    return list(_RUN) + [mirror(p) for p in _RUN]


_FLAT = dict(pitch=-90, z=0.075, arm_l=20, out_l=78, elb_l=30, arm_r=12, out_r=66, elb_r=20, leg_l=4, knee_l=4, open_l=16,
             leg_r=30, knee_r=62, open_r=12, toe_l=20, toe_r=30, nod=-4, palm_l=1, palm_r=1, tow=20, tow_l=150, fly=0, lean=0)
_SLAP_WIND = dict(twist=62, lean=-8, side=-4, turn=-52, nod=2, arm_r=-22, out_r=104, elb_r=52, tw_r=30, palm_r=1, big_r=0.25,
                  arm_l=58, out_l=24, elb_l=58, palm_l=0, leg_l=34, knee_l=30, leg_r=-20, knee_r=26, open_l=10, open_r=14, x=-0.06, tow=20, fly=10)
_SLAP = dict(twist=-46, lean=14, turn=36, nod=4, arm_r=92, out_r=34, elb_r=2, palm_r=1, big_r=0.55, long_r=0.10,
             arm_l=-34, out_l=46, elb_l=66, leg_l=46, knee_l=44, leg_r=-40, knee_r=6, open_l=8, open_r=12, x=0.10,
             tow=240, curl=20, fly=48, swing=0.05)
_SLAP_THRU = dict(twist=-84, lean=20, side=4, turn=66, nod=8, arm_r=84, out_r=-28, elb_r=38, palm_r=1, big_r=0.35,
                  arm_l=-52, out_l=58, elb_l=40, leg_l=50, knee_l=54, leg_r=-42, knee_r=10, open_l=8, open_r=12, x=0.13,
                  tow=215, curl=40, fly=60, swing=0.07)


# -- the city ----------------------------------------------------------------

def _style_beats(face):
    """Shared by both style() animations: flip the towel, twirl, adjust, point at the sky."""
    ready = dict(twist=22, lean=8, turn=-14, nod=10, leg_l=18, knee_l=26, leg_r=-16, knee_r=22, open_l=14, open_r=14, tow=0)
    grab = reach({**ready}, "r", "chest", (0.22, 0.10, -0.02), pole=(-0.4, 1, -0.2))
    grab = _on_hip(grab, "l")
    fling = _on_hip(dict(twist=-14, lean=-10, turn=6, nod=-8, leg_l=22, knee_l=10, leg_r=-20, knee_r=2, open_l=16, open_r=14,
                         arm_r=128, out_r=26, elb_r=18, tow_r=118, curl_r=-26, tow_l=8, fly=20), "l")
    over = _on_hip(dict(twist=-24, lean=-13, side=5, turn=14, nod=-10, leg_l=24, knee_l=8, leg_r=-22, knee_r=2, open_l=17, open_r=14,
                        arm_r=186, out_r=34, elb_r=62, tw_r=-20, tow_r=225, curl_r=38, tow_l=16, fly=26), "l")
    base = dict(twist=16, lean=-12, side=7, turn=-12, nod=-8, tilt=-8, leg_l=24, knee_l=22, leg_r=-14, knee_r=2, open_l=18, open_r=13,
                tow_r=338, tow_l=4, thumb_l=1)
    twirl = _on_hip(reach(base, "l", "head", (0.150, 0.075, -0.045), pole=(0.35, 1.0, 0.25), grip=0.12), "r")
    flick = _on_hip(reach({**base, "nod": -14, "lean": -15}, "l", "head", (0.165, 0.185, 0.045), pole=(0.35, 1.0, 0.3), grip=0.12), "r")
    base = dict(twist=-10, lean=4, side=-4, turn=8, nod=16, tilt=5, leg_l=20, knee_l=14, leg_r=-20, knee_r=6, open_l=15, open_r=16,
                tow_r=338, tow_l=2)
    shades = _on_hip(reach({**base, "point_r": 1}, "r", "head", (0.175, 0.105, 0.045), pole=(0.25, 1.0, 0.25), grip=0.15), "l")
    coil = _on_hip(dict(twist=40, lean=22, turn=-26, nod=14, leg_l=34, knee_l=62, leg_r=-20, knee_r=58, open_l=20, open_r=22,
                        arm_r=-22, out_r=30, elb_r=70, point_r=1, tow_r=330, tow_l=14, fly=0), "l")
    sky = _on_hip(dict(twist=-20, lean=-14, side=-12, turn=10, nod=-20, leg_l=30, knee_l=4, leg_r=-26, knee_r=2, open_l=24, open_r=24,
                       arm_r=166, out_r=22, elb_r=0, point_r=1, big_r=0.45, long_r=0.12, tow_r=262, curl_r=-10, tow_l=28, fly=36, tall=0.15), "l")
    return dict(ready=ready, grab=grab, fling=fling, over=over, twirl=twirl, flick=flick, shades=shades, coil=coil, sky=sky)


def _city_punch():
    return [mix(IDLE, _SLAP_WIND, 0.55), far(IDLE, _SLAP_WIND, 1.06), mix(_SLAP_WIND, _SLAP, 0.55), far(_SLAP_WIND, _SLAP, 1.02),
            _SLAP_THRU, mix(_SLAP_THRU, IDLE, 0.5)]


def _spin(yaws, deep):
    """A whirl on one foot: everything flies outwards."""
    out = []
    for yaw, k in zip(yaws, deep):
        whirl = dict(yaw=yaw, lean=16, side=14, twist=-18, turn=-10, nod=4, arm_l=20, out_l=92, elb_l=22, arm_r=-10, out_r=84, elb_r=26,
                     palm_l=1, palm_r=1, leg_l=30, knee_l=62, open_l=18, leg_r=-24, knee_r=58, open_r=26, toe_r=30,
                     tow=226, tow_l=20, curl=22, fly=62, flare=1.0)
        calm = dict(IDLE, yaw=yaw, lean=10, knee_l=30, knee_r=28)
        out.append(mix(calm, whirl, k))
    return out


def _roll():
    return _spin((-22, 34, 104, 186, 262, 318, 352, 360), (0.45, 0.9, 1.0, 1.0, 1.0, 0.85, 0.5, 0.15))


def _tumble():
    """Spread-eagled, turning head over heels about his middle."""
    out = []
    for f in range(8):
        a = 2 * math.pi * f / 8
        s, c = math.sin(a), math.cos(a)
        out.append(dict(air=1, z=0.06, pitch=45.0 * f + 10 * s, roll=16 * s, yaw=18 * c, lean=-10 + 8 * s, nod=-8, turn=20 * c,
                        arm_l=150 + 35 * s, out_l=40, elb_l=30 + 22 * c, arm_r=140 - 35 * s, out_r=46, elb_r=30 - 22 * c,
                        leg_l=30 + 34 * s, knee_l=34 + 26 * c, open_l=24, leg_r=14 - 34 * s, knee_r=44 - 26 * c, open_r=26,
                        toe_l=30, toe_r=30, palm_l=1, palm_r=1, tow=120 + 60 * s, tow_l=30 * c, curl=30 * c, fly=40 + 30 * s, flare=0.4))
    return out


def _land():
    """The hero landing. Knees hate it."""
    low = dict(lean=58, twist=-26, turn=14, nod=-34, leg_l=88, knee_l=118, open_l=16, leg_r=-6, knee_r=104, open_r=34, toe_r=46,
               arm_r=52, out_r=12, elb_r=6, arm_l=-62, out_l=66, elb_l=14, palm_l=1, tow=212, curl=18, fly=50, flare=0.5)
    deep = {**low, "lean": 66, "nod": -10, "tow": 170, "fly": 80, "flare": 0.8}
    look = {**low, "lean": 52, "nod": -52, "tow": 285, "fly": 20, "flare": 0.1, "curl": 0}
    return [deep, low, look, mix(look, IDLE, 0.62)]


def _city():
    b = _style_beats(None)
    ready = b["ready"]
    return dict(
        idle=[_swagger(0.5 - 0.5 * math.cos(2 * math.pi * f / 6), max(0.0, math.sin(2 * math.pi * f / 6))) for f in range(6)],
        run=_runs(),
        punch=_city_punch(),
        style=[mix(ready, b["grab"], 0.8), b["fling"], b["over"], mix(b["over"], b["twirl"], 0.75), b["twirl"], b["flick"],
               b["shades"], far(b["twirl"], b["shades"], 1.08), b["coil"], far(b["coil"], b["sky"], 1.10), b["sky"], far(b["coil"], b["sky"], 0.98)],
        roll=_roll(),
        tumble=_tumble(),
        land=_land(),
    )


# -- the brawl ---------------------------------------------------------------

_GUARD = dict(twist=26, lean=-6, side=3, turn=-20, nod=-3, leg_l=26, knee_l=20, leg_r=-22, knee_r=10, open_l=12, open_r=14,
              arm_l=46, out_l=24, elb_l=70, arm_r=-8, out_r=36, elb_r=60, palm_l=1, tow=6)


def _walk():
    """Arms carried wide, as if holding two invisible melons."""
    a = dict(twist=16, lean=-9, side=4, turn=-13, nod=-5, leg_r=30, knee_r=6, toe_r=-18, leg_l=-26, knee_l=14, toe_l=26,
             arm_l=26, out_l=38, elb_l=34, arm_r=-28, out_r=40, elb_r=30, open_l=10, open_r=10, tow=8, tow_l=10, z=0.0, swing=0.02)
    b = dict(twist=11, lean=-7, side=5, turn=-9, nod=-2, leg_r=20, knee_r=24, leg_l=-24, knee_l=46, toe_l=40,
             arm_l=18, out_l=40, elb_l=36, arm_r=-18, out_r=42, elb_r=32, open_l=10, open_r=10, tow=14, tow_l=4)
    c = dict(twist=0, lean=-9, side=1, turn=0, nod=-4, leg_r=-2, knee_r=4, leg_l=16, knee_l=60, toe_l=16,
             arm_l=0, out_l=42, elb_l=34, arm_r=0, out_r=42, elb_r=34, open_l=12, open_r=10, tow=6, z=0.0)
    d = dict(twist=-10, lean=-11, side=-3, turn=8, nod=-6, leg_r=-16, knee_r=2, toe_r=18, leg_l=36, knee_l=36, toe_l=-8,
             arm_l=-16, out_l=40, elb_l=32, arm_r=16, out_r=40, elb_r=34, open_l=10, open_r=10, tow=2, tow_r=8, z=0.02)
    half = [a, b, c, d]
    return half + [mirror(p) for p in half]


_BACK_WIND = dict(twist=-70, lean=8, side=-4, turn=54, nod=4, arm_r=74, out_r=-42, elb_r=84, palm_r=1, big_r=0.2,
                  arm_l=-30, out_l=44, elb_l=60, leg_l=36, knee_l=38, leg_r=-26, knee_r=20, open_l=10, open_r=12, x=0.08, tow=30, fly=16)
_BACKHAND = dict(twist=34, lean=4, side=-6, turn=-30, nod=2, arm_r=84, out_r=68, elb_r=2, palm_r=1, big_r=0.5, long_r=0.12,
                 arm_l=-20, out_l=62, elb_l=78, leg_l=42, knee_l=34, leg_r=-36, knee_r=6, open_l=12, open_r=14, x=0.16,
                 tow=118, curl=24, fly=40, swing=-0.03)
_BACK_THRU = dict(twist=82, lean=-14, side=-10, turn=-70, nod=-6, arm_r=30, out_r=98, elb_r=10, palm_r=1, big_r=0.3,
                  arm_l=20, out_l=48, elb_l=80, leg_l=34, knee_l=14, leg_r=-34, knee_r=16, open_l=12, open_r=16, x=0.14,
                  tow=60, curl=46, fly=30, swing=-0.05)

_CHAMBER = dict(twist=-16, lean=-10, turn=12, leg_r=92, knee_r=122, toe_r=-10, open_r=6, leg_l=-2, knee_l=18, open_l=8,
                arm_l=48, out_l=44, elb_l=86, arm_r=-20, out_r=46, elb_r=70, x=0.10, tow=14, fly=10)
_HIGH = dict(twist=24, lean=-46, side=-6, turn=-14, nod=26, leg_r=124, knee_r=0, toe_r=-66, open_r=4, kick_r=0.10, leg_l=-14, knee_l=6, open_l=10,
             toe_l=26, arm_l=66, out_l=64, elb_l=34, palm_l=1, arm_r=-44, out_r=66, elb_r=18, palm_r=1, x=0.20, tow=205, curl=24, fly=40, swing=-0.05)

_HAY_COIL = dict(twist=74, lean=10, side=-8, turn=-58, nod=6, arm_r=-64, out_r=52, elb_r=78, big_r=0.45, arm_l=70, out_l=20, elb_l=26, palm_l=1,
                 leg_l=54, knee_l=66, leg_r=-22, knee_r=54, open_l=12, open_r=20, x=-0.14, tow=12, fly=0)
_HAY = dict(twist=-52, lean=26, turn=40, nod=2, arm_r=92, out_r=36, elb_r=0, big_r=0.85, long_r=0.22, arm_l=-62, out_l=50, elb_l=36,
            leg_l=62, knee_l=58, leg_r=-54, knee_r=2, toe_r=30, open_l=10, open_r=12, x=0.42, tow=248, curl=16, fly=66, swing=0.08)
_HAY_OVER = dict(twist=-108, lean=38, side=8, turn=80, nod=14, arm_r=70, out_r=-26, elb_r=34, big_r=0.5, arm_l=-70, out_l=74, elb_l=20, palm_l=1,
                 leg_l=66, knee_l=84, leg_r=-50, knee_r=16, toe_r=40, open_l=14, open_r=16, x=0.50, tow=200, curl=44, fly=80, swing=0.10)

_UPPER_LOW = dict(twist=52, lean=34, side=-6, turn=-40, nod=-14, arm_r=-34, out_r=22, elb_r=64, big_r=0.4, arm_l=60, out_l=26, elb_l=60,
                  leg_l=62, knee_l=104, leg_r=0, knee_r=92, toe_r=20, open_l=16, open_r=22, x=-0.02, tow=24, fly=0)
_UPPER = dict(twist=-34, lean=-6, turn=28, nod=-24, arm_r=136, out_r=16, elb_r=6, big_r=0.75, long_r=0.16, arm_l=-36, out_l=44, elb_l=60,
              leg_l=24, knee_l=10, toe_l=36, leg_r=-22, knee_r=4, toe_r=46, open_l=10, open_r=12, x=0.18, tow=338, curl=14, fly=-10, swing=0.02)
_UPPER_FLY = dict(twist=-52, lean=-16, side=-6, turn=40, nod=-36, arm_r=176, out_r=8, elb_r=0, big_r=0.6, long_r=0.18, arm_l=-28, out_l=34, elb_l=36,
                  leg_l=78, knee_l=104, toe_l=30, leg_r=-20, knee_r=16, toe_r=60, open_l=8, open_r=8, x=0.22, z=0.30, tow=352, curl=8, fly=-12, tall=0.2)


def _special():
    """Plant, let the lungi down, fold it up again like a threat, sweep, and point."""
    lift = dict(twist=18, lean=-12, turn=-12, nod=-6, leg_r=74, knee_r=88, open_r=26, leg_l=-2, knee_l=6, open_l=8,
                arm_l=26, out_l=58, elb_l=40, arm_r=16, out_r=62, elb_r=40, tow=20, drop=0.35)
    plant = dict(yaw=10, twist=6, lean=6, nod=6, leg_r=32, knee_r=44, open_r=26, leg_l=-28, knee_l=40, open_l=26,
                 arm_l=6, out_l=56, elb_l=34, arm_r=6, out_r=58, elb_r=34, tow=348, fly=-10, drop=0.85, flare=0.3)
    stoop = dict(yaw=22, lean=44, nod=-30, leg_r=22, knee_r=34, open_r=24, leg_l=-20, knee_l=30, open_l=24, tow=34, drop=0.85, swing=-0.05)
    stoop = reach(reach(stoop, "r", "hips", (0.30, 0.16, -0.36), pole=(-0.6, 1, 0)), "l", "hips", (0.30, 0.16, -0.36), pole=(-0.6, 1, 0))
    whip = dict(yaw=30, lean=2, nod=-6, leg_r=20, knee_r=14, open_r=24, leg_l=-20, knee_l=12, open_l=24, tow=10, drop=0.25, flare=0.9, swing=-0.10)
    whip = reach(reach(whip, "r", "hips", (0.34, 0.20, 0.10), pole=(-0.5, 1, 0.3)), "l", "hips", (0.34, 0.20, 0.10), pole=(-0.5, 1, 0.3))
    tuck = dict(yaw=36, lean=-6, nod=4, leg_r=20, knee_r=6, open_r=22, leg_l=-20, knee_l=6, open_l=22, tow=4)
    tuck = reach(reach(tuck, "r", "hips", (0.17, 0.10, 0.13), pole=(-0.2, 1, 0)), "l", "hips", (0.17, 0.10, 0.13), pole=(-0.2, 1, 0))
    legs_ = dict(leg_r=22, knee_r=10, open_r=24, leg_l=-22, knee_l=6, open_l=24)
    sweep1 = _on_hip(dict(legs_, yaw=30, twist=-52, lean=4, turn=36, nod=2, arm_r=88, out_r=-30, elb_r=30, palm_r=1, big_r=0.2, tow=20, fly=14), "l")
    sweep2 = _on_hip(dict(legs_, yaw=34, twist=36, lean=-10, turn=-24, nod=-6, arm_r=70, out_r=96, elb_r=6, palm_r=1, big_r=0.4, long_r=0.08, tow=70, curl=30, fly=30), "l")
    cock = _on_hip(dict(legs_, yaw=38, twist=30, lean=-8, turn=-20, nod=2, arm_r=96, out_r=52, elb_r=118, point_r=1, big_r=0.4, tow=30), "l")
    point = _on_hip(dict(legs_, yaw=40, twist=-22, lean=10, turn=20, nod=8, arm_r=74, out_r=6, elb_r=62, point_r=1, big_r=1.0, long_r=0.10,
                         tow=12, tow_l=10, fly=20, tall=0.15), "l")
    return [mix(IDLE, lift, 0.85), plant, stoop, mix(stoop, whip, 0.75), whip, tuck, sweep1, sweep2, cock,
            far(cock, point, 1.12), mix(cock, point, 0.96), point]


def _hurt():
    snap = dict(twist=30, lean=-26, side=8, turn=26, nod=-30, arm_l=70, out_l=54, elb_l=30, arm_r=30, out_r=66, elb_r=40, palm_l=1, palm_r=1,
                leg_l=34, knee_l=14, leg_r=-26, knee_r=30, open_l=10, open_r=16, x=-0.10, tow=112, curl=20, fly=-10, swing=-0.05)
    return [mix(IDLE, snap, 0.75), far(IDLE, snap, 1.15), mix(snap, {**IDLE, "lean": 14, "nod": 16}, 0.55), mix(snap, IDLE, 0.85)]


def _fall():
    hit = dict(pitch=-14, lean=-24, twist=16, nod=26, arm_l=96, out_l=36, elb_l=14, arm_r=80, out_r=44, elb_r=18, palm_l=1, palm_r=1,
               leg_l=44, knee_l=20, leg_r=8, knee_r=30, open_l=12, open_r=14, x=-0.10, z=0.04, tow=100, curl=10, fly=-10)
    air = dict(air=1, pitch=-62, z=0.10, x=-0.30, lean=-14, nod=24, arm_l=112, out_l=36, elb_l=10, arm_r=98, out_r=42, elb_r=14, palm_l=1, palm_r=1,
               leg_l=52, knee_l=16, leg_r=34, knee_r=28, open_l=16, open_r=20, tow=84, curl=12, fly=-10, flare=0.4)
    slam = {**_FLAT, "x": -0.42, "z": 0.06, "leg_l": 58, "knee_l": 40, "leg_r": 70, "knee_r": 60, "arm_l": 60, "arm_r": 56, "nod": 10, "flare": 0.5}
    bounce = {**_FLAT, "x": -0.50, "z": 0.24, "pitch": -96, "lean": -16, "leg_l": 34, "knee_l": 40, "leg_r": 22, "knee_r": 50, "arm_l": 70, "arm_r": 60, "flare": 0.3}
    end = {**_FLAT, "x": -0.55}
    return [mix(IDLE, hit, 0.8), mix(hit, {**air, "air": 0}, 0.4), air, mix(air, {**slam, "air": 1, "z": -0.66}, 0.7), slam, bounce,
            {**end, "leg_r": 44, "knee_r": 70}, end]


def _getup():
    """A kip-up, because standing up normally is for other people."""
    end = {**_FLAT, "x": -0.55}
    tuck = dict(air=1, pitch=-118, x=-0.52, z=-0.62, lean=38, nod=30, leg_l=112, knee_l=70, leg_r=118, knee_r=82, open_l=8, open_r=10,
                arm_l=150, out_l=24, elb_l=80, arm_r=150, out_r=24, elb_r=80, palm_l=1, palm_r=1, tow=70)
    kip = dict(air=1, pitch=-52, x=-0.34, z=-0.22, lean=-30, nod=-20, leg_l=34, knee_l=36, leg_r=20, knee_r=44, open_l=12, open_r=14,
               arm_l=160, out_l=34, elb_l=24, arm_r=160, out_r=34, elb_r=24, palm_l=1, palm_r=1, tow=100, fly=10, flare=0.4)
    crouch = dict(x=-0.10, lean=30, nod=-26, leg_l=66, knee_l=96, leg_r=18, knee_r=92, toe_r=20, open_l=18, open_r=24,
                  arm_l=30, out_l=56, elb_l=30, arm_r=-20, out_r=60, elb_r=30, palm_l=1, tow=190, curl=20, fly=50, flare=0.5)
    b = _style_beats(None)
    return [end, tuck, kip, crouch, mix(crouch, b["shades"], 0.8), b["shades"], mix(b["shades"], IDLE, 0.7)]


def _win():
    """Folded arms and one very slow nod."""
    out = []
    for f in range(10):
        n = (0, 0, 0.15, 0.6, 1, 1, 0.8, 0.45, 0.15, 0)[f]
        p = dict(yaw=14, twist=6, lean=-11 - 2 * n, nod=-12 + 26 * n, turn=-4, leg_l=18, knee_l=5, leg_r=-16, knee_r=3, open_l=18, open_r=17,
                 tow=2, tow_r=338, palm_l=1, fly=6)
        p = reach(p, "r", "chest", (0.235, -0.115, 0.045), pole=(0.25, 1.0, -0.75), grip=0.06)
        out.append(reach(p, "l", "chest", (0.260, -0.150, 0.125), pole=(0.25, 1.0, -0.6), grip=0.09))
    return out


def _brawl():
    b = _style_beats(None)
    return dict(
        idle=[_swagger(0.5 - 0.5 * math.cos(2 * math.pi * f / 8), max(0.0, math.sin(2 * math.pi * (f - 2) / 8))) for f in range(8)],
        walk=_walk(),
        light1=[far(IDLE, _SLAP_WIND, 0.95), mix(_SLAP_WIND, _SLAP, 0.55), far(_SLAP_WIND, _SLAP, 1.03), _SLAP_THRU, mix(_SLAP_THRU, _BACK_WIND, 0.6)],
        light2=[far(_SLAP_THRU, _BACK_WIND, 1.1), mix(_BACK_WIND, _BACKHAND, 0.5), far(_BACK_WIND, _BACKHAND, 1.03), _BACK_THRU, mix(_BACK_THRU, IDLE, 0.45)],
        light3=[mix(_BACK_THRU, _CHAMBER, 0.6), _CHAMBER, mix(_CHAMBER, _HIGH, 0.6), _HIGH, far(_CHAMBER, _HIGH, 1.08), mix(_HIGH, _CHAMBER, 0.65), mix(_CHAMBER, IDLE, 0.7)],
        heavy=[mix(IDLE, _HAY_COIL, 0.7), far(IDLE, _HAY_COIL, 1.08), {**mix(_HAY_COIL, _HAY, 0.25), "yaw": -95, "flare": 0.8, "tow": 230},
               {**mix(_HAY_COIL, _HAY, 0.4), "yaw": -205, "flare": 1.0, "tow": 236}, {**mix(_HAY_COIL, _HAY, 0.6), "yaw": -300, "flare": 0.8, "tow": 240},
               {**_HAY, "yaw": -360, "flare": 0.3}, {**_HAY_OVER, "yaw": -360}, {**far(_HAY, _HAY_OVER, 1.06), "yaw": -360, "tow": 150, "curl": 20},
               {**mix(_HAY_OVER, IDLE, 0.62), "yaw": -360}],
        launch=[mix(IDLE, _UPPER_LOW, 0.7), far(IDLE, _UPPER_LOW, 1.05), mix(_UPPER_LOW, _UPPER, 0.5), _UPPER, _UPPER_FLY,
                {**_UPPER_FLY, "z": 0.34, "tow": 330, "fly": 20}, {**mix(_UPPER_FLY, _UPPER_LOW, 0.7), "z": 0.0, "tow": 200, "flare": 0.5}, mix(_UPPER_LOW, IDLE, 0.65)],
        dodge=_roll(),
        style=[mix(b["ready"], b["grab"], 0.8), mix(b["grab"], b["fling"], 0.6), b["fling"], b["over"], mix(b["over"], b["twirl"], 0.7), b["twirl"], b["flick"],
               mix(b["flick"], b["shades"], 0.75), b["shades"], far(b["twirl"], b["shades"], 1.06), b["coil"], far(b["coil"], b["sky"], 1.10), b["sky"], far(b["coil"], b["sky"], 0.98)],
        special=_special(),
        hurt=_hurt(),
        fall=_fall(),
        getup=_getup(),
        win=_win(),
    )


@functools.lru_cache(maxsize=None)
def poses(sheet_name):
    """anim -> list of poses, for 'velu_city' or 'velu_brawl'."""
    return _city() if sheet_name == "velu_city" else _brawl()


def build_city(anim, frame):
    return velu(poses("velu_city")[anim][frame])


def build_brawl(anim, frame):
    return velu(poses("velu_brawl")[anim][frame])


if __name__ == "__main__":
    from bake import sheet
    which, only = sys.argv[1:2], sys.argv[2:] or None
    for name, build in (("velu_city", build_city), ("velu_brawl", build_brawl)):
        if not which or name in which:
            sheet.bake(name, build, only=only)
