"""A poseable skeleton. Costumes in bake/people.py hang primitives on its joints."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from bake.sdf import rx, ry, rz, vec

DOWN, UP, AHEAD, RIGHT = vec(0, 0, -1), vec(0, 0, 1), vec(1, 0, 0), vec(0, 1, 0)


@dataclass
class Body:
    """Bone lengths in metres."""
    thigh: float = 0.43
    shin: float = 0.43
    hip_w: float = 0.10
    spine: float = 0.30
    chest: float = 0.24
    neck: float = 0.10
    shoulder_w: float = 0.22
    upper: float = 0.29
    fore: float = 0.26
    ankle: float = 0.07       # height of the ankle above the sole


class Joints:
    """Joint positions (vectors) and frames (3x3, columns = local x,y,z)."""


SIDES = (("l", -1), ("r", 1))


def pose_joints(pose: dict, body: Body = Body(), plant=True) -> Joints:
    """Solve a pose. All angles in degrees, all optional.

    x, z            move the whole body (metres; z lifts it off the ground)
    yaw pitch roll  turn the whole body (pitch leans forward, for dives and falls)
    lean twist side bend the torso forward / turn the shoulders / tip sideways
    nod turn tilt   the same for the head (nod looks down)
    arm_l arm_r     swing the arm forward;   out_l out_r   lift it sideways
    tw_l tw_r       spin the arm about itself;  elb_l elb_r  bend the elbow
    leg_l leg_r     swing the leg forward;  open_l open_r  spread it sideways
    knee_l knee_r   bend the knee;          toe_l toe_r    point the toes down
    With plant=True the lowest foot is put on the ground before z is applied.
    """
    g = lambda name, default=0.0: float(pose.get(name, default))
    j = Joints()
    j.body = body
    j.R = rz(g("yaw")) @ ry(g("pitch")) @ rx(g("roll"))
    hip_z = body.thigh + body.shin + body.ankle
    j.pelvis = vec(0, 0, 0)
    j.Rt = j.R @ rz(g("twist")) @ ry(g("lean")) @ rx(g("side"))
    j.waist = j.pelvis + j.Rt @ (UP * body.spine * 0.45)
    j.chest = j.pelvis + j.Rt @ (UP * body.spine)
    j.throat = j.chest + j.Rt @ (UP * body.chest)
    j.Rh = j.Rt @ rz(g("turn")) @ ry(g("nod")) @ rx(g("tilt"))
    j.head = j.throat + j.Rt @ (UP * body.neck * 0.5) + j.Rh @ (UP * (body.neck * 0.5 + 0.11))
    for s, y in SIDES:
        sh = j.throat + j.Rt @ vec(0, y * body.shoulder_w, -0.045)
        Ru = j.Rt @ ry(-g("arm_" + s)) @ rx(y * g("out_" + s, 8)) @ rz(y * g("tw_" + s))
        Rf = Ru @ ry(-g("elb_" + s, 12))
        el = sh + Ru @ (DOWN * body.upper)
        ha = el + Rf @ (DOWN * body.fore)
        hip = j.pelvis + j.R @ vec(0, y * body.hip_w, -0.02)
        Rl = j.R @ ry(-g("leg_" + s)) @ rx(y * g("open_" + s, 4))
        Rs = Rl @ ry(g("knee_" + s))
        kn = hip + Rl @ (DOWN * body.thigh)
        an = kn + Rs @ (DOWN * body.shin)
        toe = Rs @ ry(g("knee_" + s) * -1 + g("leg_" + s) + g("toe_" + s)) @ AHEAD
        for name, v in (("sh", sh), ("el", el), ("ha", ha), ("hip", hip), ("kn", kn), ("an", an),
                        ("toe", toe), ("Ru", Ru), ("Rf", Rf), ("Rl", Rl), ("Rs", Rs)):
            setattr(j, f"{name}_{s}", v)
    points = [k for k, v in vars(j).items() if isinstance(v, np.ndarray) and v.shape == (3,) and not k.startswith("toe")]
    lift = -min(j.an_l[2], j.an_r[2]) + body.ankle if plant else hip_z
    shift = vec(g("x"), 0, lift + g("z"))
    for k in points:
        setattr(j, k, getattr(j, k) + shift)
    return j


def mix(a: dict, b: dict, t: float) -> dict:
    """Blend two poses."""
    defaults = {"out_l": 8, "out_r": 8, "elb_l": 12, "elb_r": 12, "open_l": 4, "open_r": 4}
    return {k: a.get(k, defaults.get(k, 0)) * (1 - t) + b.get(k, defaults.get(k, 0)) * t for k in {*a, *b}}
