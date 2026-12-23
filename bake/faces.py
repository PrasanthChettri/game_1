"""Oil portraits of the cast. Run: python -m bake.faces velu kamala ... (no names = everybody)

Each sitter is modelled in clay (faces_head.py), lit, translated into strong
non-local colour (tint) and painted (faces_paint.py). Everybody here is invented.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field

import numpy as np

from bake import oil
from bake.faces_clay import Clay, Relief, render, spline
from bake.faces_head import SIDES, Face, head, neck, pose
from bake.faces_paint import Canvas, bigger, c3, flow_of, lerp, lum, ramp, smooth
from bake.sdf import View, rx, ry, rz, unit, vec, view_light
from mass.assets import path

SIZE = (460, 600)


@dataclass
class Sitter:
    clay: Clay
    info: dict                              # what head() returned
    view: View
    lights: list                            # key, rim, fill: directions relative to the camera (right, up, back)
    skin: list                              # colours from shadow to light
    coats: dict                             # material -> colours from shadow to light, or (colours, shine)
    rim: tuple = (0.30, 0.85, 0.85)
    fill: tuple = (0.05, 0.42, 0.45)        # colour of the shadows that face the fill light
    under: tuple = (0.45, 0.08, 0.22)       # colour of the shadows that face down
    shine: tuple = (1.0, 0.93, 0.72)
    iris: tuple = (0.34, 0.17, 0.07)
    scale: float = 132.0
    centre: tuple = (0.47, 0.50)
    stubble: float = 0.0
    blush: float = 1.0
    back: object = None                     # paints the background on a Canvas
    after: object = None                    # last strokes by hand
    strands: list = field(default_factory=list)
    extra: dict = field(default_factory=dict)


# -- colour -----------------------------------------------------------------------
def tint(r: Relief, s: Sitter, seed=0):
    """What the painter sees: every plane of the relief turned into colour."""
    h, w = r.alpha.shape
    k = max(1.0, h / 720)
    K, R, F = r.lit[..., 0], r.lit[..., 1], r.lit[..., 2]
    n, ao = r.normal, r.ao
    wob = oil.noise((h, w), 16 * k, seed) - 0.5
    L = 0.05 + 0.82 * K ** 0.85 + 0.22 * F * (1 - K) + 0.07 * n[..., 2]
    L = L * (0.42 + 0.58 * ao)
    steps = 7
    L = 0.45 * L + 0.55 * np.floor(L * steps + 0.5 + wob * 0.9) / steps
    rng = np.random.default_rng(seed)
    lock = (rng.random(int(r.op.max()) + 2) - 0.5).astype(np.float32)[r.op]
    out = np.zeros((h, w, 3), np.float32)

    key = c3(unit(s.lights[0]))
    half = unit(key + vec(0, 0, 1))
    spec = np.clip(n @ half, 0, 1)
    gate = smooth(0.03, 0.3, K)

    skin = r.is_("skin", "lid", "lip")
    P = (r.pos - s.extra.get("at", vec(0, 0, 0))) @ s.extra.get("rot", np.eye(3, dtype=np.float32))    # head coordinates
    x, y, z = P[..., 0], np.abs(P[..., 1]), P[..., 2]
    c = ramp(L, s.skin)
    dark = 1 - smooth(0.10, 0.42, K)
    toward = np.clip(F, 0, 1) * dark
    broken = smooth(0.30, 0.62, oil.noise((h, w), 34 * k, seed + 2))     # cool paint dragged over warm, never flat
    c = lerp(c, c3(s.fill) * (0.22 + 1.5 * (F * ao)[..., None]), np.clip(toward * 1.5, 0, 0.85) * (0.50 + 0.50 * broken))
    band = smooth(0.02, 0.12, K) * smooth(0.42, 0.20, K)                 # blood in the skin where light turns to shadow
    c = lerp(c, c3(0.74, 0.10, 0.13) * (0.5 + 1.2 * L[..., None]), band * 0.55)
    c = lerp(c, c3(s.under) * (0.35 + 0.9 * L[..., None]) + c * 0.3, np.clip(-n[..., 1] - 0.15, 0, 1) * dark * 0.7)
    tip = s.info["tip"]
    red = np.exp(-((x - tip[0]) ** 2 + (y * 0.9) ** 2 + (z - tip[2]) ** 2) / 0.05)
    red += 0.9 * np.exp(-((x - 0.62) ** 2 + (y - 0.46) ** 2 + (z + 0.32) ** 2) / 0.045)
    red += 0.9 * smooth(0.70, 0.80, y) * smooth(-0.45, -0.3, z) * (1 - smooth(0.25, 0.4, z))
    red = np.clip(red, 0, 1) * s.blush
    c = c * lerp(np.ones_like(c), c3(1.14, 0.74, 0.80), red * 0.75)
    c = c * lerp(np.ones_like(c), c3(1.05, 1.05, 0.82), smooth(0.25, 0.6, z) * 0.6)
    beard = smooth(-0.35, -0.6, z) * smooth(-1.35, -1.1, z) * smooth(-0.1, 0.15, x) * s.stubble
    c = lerp(c, lum(c)[..., None] * c3(0.62, 0.95, 1.10) + 0.01, beard * 0.55)
    c = lerp(c, c * c3(1.05, 0.52, 0.56), r.is_("lip").astype(np.float32) * 0.85)
    c = c + (spec ** 34 * gate * 0.55)[..., None] * c3(s.shine)
    out[skin] = c[skin]
    for name in r.mats:
        if name in ("skin", "lid", "lip", "eye"):
            continue
        m = r.is_(name)
        if not m.any():
            continue
        coat = s.coats[name]
        if callable(coat):
            out[m] = coat(r, s, L, P)[m]
            continue
        stops, shine = coat if np.isscalar(coat[1]) else (coat, 0.0)
        c = ramp(np.clip(L + lock * (0.16 if name in ("hair", "tash", "husk") else 0.0), 0, 1), stops)
        c = c + toward[..., None] * c3(s.fill) * 0.28 * (0.3 + lum(c)[..., None])
        c = c + (spec ** 22 * (0.25 + 0.75 * gate) * shine)[..., None] * c3(s.shine)
        out[m] = c[m]
    edge = np.clip(R * 1.25, 0, 1) * smooth(0.95, 0.35, n[..., 2])
    hold = np.where(r.is_("hair", "brow", "tash"), 0.65, 0.85) * (~r.is_("eye"))
    out = lerp(out, c3(s.rim) * (0.55 + 0.45 * edge[..., None]) + out * 0.15, edge * hold)
    out = np.clip(out, 0, 1)
    eye = r.is_("eye")
    if eye.any():
        out[eye] = eyes(r, s, L)[eye]
    return out


def eyes(r: Relief, s: Sitter, L):
    out = ramp(np.clip(L * 1.15 + 0.10, 0, 1), [(0.10, 0.09, 0.20), (0.28, 0.32, 0.42), (0.70, 0.66, 0.60), (0.98, 0.93, 0.80)])
    for ec, rad, look in s.info["eyes"]:
        q = r.pos - ec
        near = (np.linalg.norm(q, axis=2) < rad * 1.2)
        ang = np.degrees(np.arccos(np.clip((q / np.maximum(np.linalg.norm(q, axis=2, keepdims=True), 1e-6)) @ look, -1, 1)))
        up = (q @ vec(0, 0, 1)) / rad
        iris = c3(s.iris) * (0.55 + 0.9 * np.clip(0.35 - up, 0, 1.2))[..., None]
        out = np.where((near & (ang < 31))[..., None], c3(0.05, 0.03, 0.07), out)
        out = np.where((near & (ang < 26))[..., None], iris, out)
        out = np.where((near & (ang < 12.5))[..., None], c3(0.02, 0.01, 0.04), out)
        shade = smooth(0.62, 0.95, up / max(0.3, math.sin(math.radians(30))))
        out = np.where(near[..., None], lerp(out, out * c3(0.35, 0.28, 0.45), shade * 0.8), out)
    return out


def glints(p: Canvas, r: Relief, s: Sitter, k, size=1.0, at=(-0.30, 0.42)):
    """The wet highlight that makes an eye alive, where the iris can be seen."""
    import pygame
    right, up, ahead = s.view.basis
    for ec, rad, look in s.info["eyes"]:
        spot = ec + unit(look + right * at[0] * 0.55 + up * at[1] * 0.75 - ahead * 0.35) * rad
        x, y = r.project(spot)[0] * k
        jx, jy = int(np.clip(x / k, 0, r.op.shape[1] - 1)), int(np.clip(y / k, 0, r.op.shape[0] - 1))
        if not r.is_("eye")[max(0, jy - 1):jy + 2, max(0, jx - 1):jx + 2].any():
            continue
        q, x, y = 2.1 * k * size, float(x), float(y)
        pygame.draw.ellipse(p.paint, (255, 250, 232, 255), (x - q, y - q * 0.9, 2 * q, 1.8 * q))


# -- painting ----------------------------------------------------------------------
def portrait(s: Sitter, q=1, seed=3, workers=3, relief=None, size=SIZE, ground=None):
    """Render and paint a sitter. q is render detail (1 or 2). A ground colour makes an opaque picture that fills size."""
    W, H = size
    right, up, ahead = s.view.basis
    lights = [unit(right * a + up * b - ahead * c) for a, b, c in s.lights]
    r = relief or render(s.clay, s.view, (W * q, H * q), s.scale * q, s.centre, lights, workers, 16 * q)
    k = 2 // q                                          # render pixel -> canvas pixel
    seen = tint(r, s, seed)
    big = lambda a: bigger(a, k)
    target, mask = big(seen), np.clip(big(r.alpha), 0, 1)
    normal, pos = big(r.normal), big(r.pos)
    h, w = mask.shape
    p = Canvas(w, h, seed, ground)
    if s.back:
        s.back(p)
    form = np.concatenate([normal * 0.9, target * 0.8], 2)
    angle, sure = flow_of(form, 9)
    across = np.arctan2(normal[..., 0], normal[..., 1])                # along the roll of the form (y down)
    drift = oil.noise((h, w), 150, seed + 5) * 2.4 - 0.6
    flow = np.where(sure > 2e-5, angle, np.where(np.hypot(normal[..., 0], normal[..., 1]) > 0.25, across, drift))
    tan = big(r.tangent)
    hairy = np.hypot(tan[..., 0], tan[..., 1]) > 1e-4
    flow = np.where(hairy, np.arctan2(-tan[..., 1], tan[..., 0]), flow)

    yy = np.arange(h, dtype=np.float32)[:, None] / h
    xx = np.arange(w, dtype=np.float32)[None, :] / w
    fade = smooth(1.0, 0.86, yy + 0.10 * (oil.noise((h, w), 60, 8) - 0.5)) * smooth(0.0, 0.07, xx) * smooth(1.0, 0.93, xx)
    if s.extra.get("wide_fade") or ground:
        fade = np.ones_like(fade) if ground else np.maximum(fade, smooth(1.0, 0.93, yy) * smooth(0.0, 0.03, xx) * smooth(1.0, 0.97, xx))
    if "fade" in s.extra:
        fade = fade * s.extra["fade"](xx, yy, oil.noise((h, w), 44, seed + 21))
    face = focus(r, s, k)
    thing = {n: big(r.is_(n)) for n in r.mats}
    fine = thing.get("eye", np.zeros((h, w), bool))
    near = oil.blur(np.maximum(face, big(r.is_("skin", "lip", "lid").astype(np.float32)) * 0.7), 12)
    p.cover(target, mask, flow, (52, 30), fuss=0.16, aspect=2.8, jitter=0.06, wild=0.07, dry=0.4, fade=fade, turn=0.45, cut=0.30)
    p.cover(target, mask, flow, (17, 10), fuss=0.15 + 0.13 * (1 - near), aspect=3.8, jitter=0.05, wild=0.035, dry=0.3, fade=fade, turn=0.25,
            first=False, detail=0.30 * face, cut=0.17)
    if s.strands:
        strands(p, r, s, target, k)
    eyebrows(p, r, s, target, k)
    p.cover(target, mask * (face > 0.35), flow, (6,), fuss=0.13, aspect=3.2, jitter=0.03, wild=0.0, dry=0.2, turn=0.15,
            first=False, detail=0.8 * face, cut=0.13, fade=fade)
    p.cover(target, mask * (face > 0.8), flow, (4,), fuss=0.10, aspect=2.6, jitter=0.02, wild=0.0, dry=0.1, turn=0.1,
            first=False, detail=face, cut=0.10)
    soft_eye = oil.blur(oil.blur(fine.astype(np.float32), 1.5), 1.5)
    p.blend(target, soft_eye * 0.85)
    glints(p, r, s, k)
    if s.after:
        s.after(p, r, s, k)
    return p.finish(relief=0.38)


def focus(r: Relief, s: Sitter, k):
    """1 around the eyes, less round the mouth and nose, 0 elsewhere: where the painter looks hardest."""
    h, w = r.alpha.shape
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    f = np.zeros((h, w), np.float32)
    rot, at = s.extra.get("rot", np.eye(3, dtype=np.float32)), s.extra.get("at", vec(0, 0, 0))
    spots = [(ec, 0.34, 1.0) for ec, _, _ in s.info["eyes"]]
    spots += [(rot @ s.info["tip"] + at, 0.30, 0.65), (rot @ vec(0.92, 0, s.info["mouth"]) + at, 0.42, 0.7)]
    for P, rad, amount in s.info.get("spots", spots):
        x, y = r.project(P)[0]
        d = np.hypot(X - x, (Y - y) * 1.15) / (rad * r.scale)
        f = np.maximum(f, amount * smooth(1.35, 0.75, d))
    return bigger(f, k)


def eyebrows(p: Canvas, r: Relief, s: Sitter, target, k):
    """Short hairs that break up the edge of each eyebrow."""
    ahead = s.view.basis[2]
    for path_ in s.info["brows"]:
        P = spline(path_, 30)
        q = r.project(P) * k
        for i in np.repeat(np.arange(1, 27), 2):
            x, y = q[i] + p.rng.normal(0, 1.6 * k, 2)
            jx, jy = int(np.clip(x / k, 0, r.op.shape[1] - 1)), int(np.clip(y / k, 0, r.op.shape[0] - 1))
            if not r.is_("brow")[jy, jx] or float(P[i] @ ahead) + 9.0 > r.depth[jy, jx] + 0.2:
                continue
            d = q[min(29, i + 2)] - q[i - 1]
            d = d / max(1e-5, float(np.hypot(*d)))
            long = p.rng.uniform(8, 15) * k * (1 - 0.35 * i / 27)
            tip = (x + d[0] * long, y + d[1] * long - long * p.rng.uniform(0.15, 0.55) * (1 - i / 34))
            c = target[int(np.clip(y, 0, p.h - 1)), int(np.clip(x, 0, p.w - 1))] * p.rng.uniform(0.5, 1.7)
            p.line([(x, y), ((x + tip[0]) / 2, (y + tip[1]) / 2 - 1), tip], 3.2 * k, c, bristles=2, alpha=235)


def strands(p: Canvas, r: Relief, s: Sitter, target, k):
    """Long bristly strokes along the locks, coloured by what lies under them."""
    h, w = target.shape[:2]
    rng = p.rng
    for pts, width, many, mats in s.strands:
        P = spline(pts, 26)
        base = r.project(P) * k
        deep = P @ s.view.basis[2] + 9.0
        ok = r.is_(*mats)
        for _ in range(many):
            off = rng.normal(0, width * 0.42 * r.scale * k, 2)
            a, b = sorted(rng.random(2))
            if b - a < 0.35:
                a, b = max(0, a - 0.2), min(1, b + 0.25)
            i0, i1 = int(a * 25), int(b * 25) + 1
            q = base[i0:i1] + off * np.linspace(1, 0.55, i1 - i0)[:, None]
            ix, iy = np.clip(q[:, 0].astype(int), 0, w - 1), np.clip(q[:, 1].astype(int), 0, h - 1)
            jy, jx = np.clip(iy // k, 0, ok.shape[0] - 1), np.clip(ix // k, 0, ok.shape[1] - 1)
            good = ok[jy, jx] & (deep[i0:i1] < r.depth[jy, jx] + 0.22)      # not the hair behind the head
            if good.mean() < 0.6 or len(q) < 4:
                continue
            col = target[iy, ix][good]
            v = lum(col)
            pick = col[np.argsort(v)[int(rng.uniform(0.2, 0.85) * (len(v) - 1))]] * rng.uniform(0.6, 1.3)
            p.line(q, rng.uniform(5, 11) * k / 2 * 1.2, pick, bristles=int(rng.integers(3, 7)), alpha=215)


# -- hair, moustaches, clothes -----------------------------------------------------------
HAIR = [(0.022, 0.012, 0.060), (0.045, 0.025, 0.120), (0.060, 0.060, 0.200), (0.080, 0.160, 0.300), (0.420, 0.360, 0.420)]
WHITE = [(0.20, 0.17, 0.38), (0.34, 0.38, 0.58), (0.66, 0.66, 0.68), (0.95, 0.88, 0.72), (1.0, 0.97, 0.86)]
YELLOW = [(0.28, 0.08, 0.24), (0.52, 0.20, 0.16), (0.86, 0.46, 0.06), (1.0, 0.74, 0.12), (1.0, 0.92, 0.46)]
RED = [(0.20, 0.02, 0.18), (0.42, 0.03, 0.16), (0.76, 0.08, 0.10), (0.96, 0.22, 0.10), (1.0, 0.56, 0.28)]
GOLD = ([(0.22, 0.08, 0.16), (0.46, 0.22, 0.10), (0.84, 0.54, 0.12), (1.0, 0.82, 0.32), (1.0, 0.96, 0.70)], 0.9)


def moustache(c: Clay, s_info, size=1.0, wide=1.0, curl=1.0, thick=1.0, mat="tash", locks=7, strands_=None, droop=0.0, lift=0.0):
    """Locks fanning from under the nose; curl lifts the tips."""
    top = s_info["tip"][2] - 0.13 + lift
    mz = s_info["mouth"] + lift
    for i, y in SIDES:
        for n in range(locks):
            u = n / (locks - 1)
            z0 = top - 0.02 - u * (top - mz - 0.02) * 1.0
            reach = 1 - 0.38 * abs(u - 0.35)
            pts = [(1.00 - 0.02 * u, y * (0.015 + 0.02 * u), z0),
                   (0.985, y * 0.17 * wide, z0 - 0.045 - 0.02 * u),
                   (0.88, y * 0.36 * wide * reach, mz + 0.035 - 0.055 * u - 0.05 * droop),
                   (0.76, y * 0.53 * wide * reach, mz + 0.055 + 0.13 * curl * (1 - u * 0.5) - 0.12 * droop),
                   (0.70, y * 0.60 * wide * reach, mz + 0.06 + 0.34 * curl * (1 - u * 0.55) - 0.30 * droop)]
            t = 0.052 * thick * size
            c.curve(pts, (t * 0.75, t * 1.15, t * 1.1, t * 0.6, 0.008), mat=mat, k=0.012, n=14)
            if strands_ is not None:
                strands_.append((c._p(pts), 0.05, 5, (mat,)))


def shirt(c: Clay, mat, collar=None, open_=0.45, lean=0.0, z=0.0):
    """Shirt collar with pointed wings, and the fronts, round an open neck."""
    m = collar or mat
    for y in (-1, 1):
        w = 0.24 + open_ * 0.40
        neck_ = [(-0.72 + lean, 0, -1.10 + z), (-0.60 + lean, y * 0.44, -1.14 + z), (-0.28 + lean, y * 0.68, -1.28 + z), (0.12 + lean, y * (0.44 + w * 0.3), -1.50 + z),
                 (0.36 + lean, y * w * 0.72, -1.76 + z)]
        c.curve(neck_, (0.11, 0.12, 0.12, 0.10, 0.07), mat=m, k=0.05, n=16)
        c.blob((0.20 + lean, y * (w + 0.18), -1.72 + z), (0.055, 0.17, 0.37), rot=rx(y * 34) @ ry(-24) @ rz(y * 28), mat=m, k=0.03)
        c.curve([(0.30 + lean, y * (w + 0.02), -1.80 + z), (0.46 + lean, y * (w * 0.8 + 0.02), -2.20 + z), (0.52 + lean, y * w * 0.62, -2.9 + z)], (0.09, 0.09, 0.09), mat=mat, k=0.08, n=10)


def velu(drop=0.30, loose=5) -> Sitter:
    """drop slides the aviators down his nose; about 0 wears them properly."""
    f = Face(age=0.18, weight=0.22, brow=1.15, jaw=1.10, chin=1.12, nose=1.0, hook=0.6, nose_w=1.0, lips=1.05,
             lid=(19, 25), low=(10, 10), gaze=(24, 5), slant=7, eye=1.08, hair_brow=1.35,
             brow_in=(-0.55, -0.65), brow_mid=(0.05, 0.75), brow_out=(0.1, 0.35), smile=(0.1, 0.45))
    c, R, st = Clay(), pose(turn=-6, nod=5, tilt=-5), []
    at = vec(0.06, 0, 0.0)
    c.frame(R, at)
    info = head(c, f)
    quiff(c, st, loose=loose)
    moustache(c, info, 1.05, 1.10, 1.15, 1.05, strands_=st)
    aviators(c, info, drop=drop, push=0.05)
    c.frame()
    neck(c, f, wide=1.12, cloth="shirt")
    c.blob((0.10, 0, -2.35), (0.62, 0.55, 0.95), mat="vest", k=0.05)
    shirt(c, "shirt", open_=0.7)
    towel = [(-0.75, 0.75, -2.7), (-0.62, 0.95, -1.75), (-0.10, 1.05, -1.36), (0.42, 0.98, -1.80), (0.62, 0.86, -2.9)]
    for d in (-0.16, 0.0, 0.17):
        c.curve([(a, b + d, z + 0.02 - abs(d) * 0.3) for a, b, z in towel], (0.14, 0.15, 0.15, 0.15, 0.16), mat="towel", k=0.03, n=16)
    chain = [(-0.60, 0.0, -1.22), (-0.30, 0.62, -1.36), (0.18, 0.46, -1.66), (0.40, 0.0, -1.92), (0.18, -0.46, -1.66), (-0.30, -0.62, -1.36), (-0.60, 0.0, -1.22)]
    c.curve(chain, 0.034, mat="gold", k=0.0, n=30)
    return Sitter(
        c, info, View(218, 1), [(0.72, 0.62, 0.42), (-0.86, 0.30, -0.42), (-0.75, 0.05, 0.62)],
        skin=[(0.10, 0.030, 0.17), (0.26, 0.055, 0.22), (0.55, 0.13, 0.17), (0.86, 0.33, 0.12), (0.99, 0.60, 0.26), (1.0, 0.86, 0.56)],
        coats=dict(hair=(HAIR, 0.55), tash=(HAIR, 0.35), brow=(HAIR, 0.1), lash=[(0.02, 0.01, 0.05), (0.06, 0.03, 0.10)], shirt=YELLOW, vest=WHITE,
                   towel=RED, gold=GOLD, frame=GOLD, lens=lens_coat, eye=None),
        rim=(0.30, 0.88, 0.82), fill=(0.03, 0.46, 0.50), stubble=0.6, centre=(0.47, 0.515), scale=128,
        strands=st, back=velu_back, extra=dict(rot=R, at=at))


def lens_coat(r, s, L, P):
    """Dark glass with a hot horizon in it."""
    n = r.normal
    up = n[..., 1] + 0.35 * n[..., 0]
    c = ramp(np.clip(up * 0.9 + 0.5, 0, 1), [(0.0, (0.55, 0.20, 0.10)), (0.32, (0.95, 0.50, 0.16)), (0.42, (0.16, 0.05, 0.16)),
                                             (0.60, (0.03, 0.05, 0.12)), (0.80, (0.05, 0.22, 0.30)), (1.0, (0.35, 0.75, 0.75))])
    return c


def quiff(c: Clay, st, height=1.0, mat="hair", seed=4, loose=5):
    """Velu's hair: a wave breaking forwards, swept back at the sides."""
    rng = np.random.default_rng(seed)
    c.blob((-0.24, 0, 0.42), (0.95, 0.80, 0.84), mat=mat, k=0.0)
    h = height
    for n in range(15):
        y = -0.60 + 1.20 * n / 14
        b = 1 - 0.50 * (abs(y + 0.10) / 0.70) ** 2 + rng.normal(0, 0.05)
        j = rng.normal(0, 0.025, 4)
        pts = [(0.66 - 0.26 * y * y, y, 0.76), (0.94 - 0.34 * y * y, y - 0.03, 0.98 + 0.12 * h * b), (1.03 - 0.4 * y * y + j[0], y - 0.09, 1.24 + 0.30 * h * b + j[1]),
               (0.72 + j[2], y * 0.95 - 0.12, 1.34 + 0.48 * h * b + j[1]), (0.18, y * 0.95 - 0.08, 1.26 + 0.36 * h * b + j[3]), (-0.45, y * 0.98, 1.10 + 0.10 * h), (-1.05, y * 0.8, 0.55)]
        r_ = rng.uniform(0.8, 1.15)
        c.curve(pts, (0.05, 0.10 * r_, 0.12 * r_, 0.13 * r_, 0.13, 0.12, 0.05), mat=mat, k=0.03, n=22)
        st.append((c._p(pts), 0.12, 20, (mat,)))
    for n in range(loose):                                              # locks the wind has pulled out
        y = rng.uniform(-0.45, 0.4)
        lift = rng.uniform(0.02, 0.16)
        pts = [(0.90, y, 1.30 + 0.25 * h), (0.62, y - 0.05, 1.50 + 0.42 * h + lift), (0.10, y - 0.08, 1.46 + 0.42 * h + lift * 1.6), (-0.50, y - 0.1, 1.36 + 0.34 * h + lift * 2.2)]
        c.curve(pts, (0.05, 0.05, 0.035, 0.006), mat=mat, k=0.02, n=16)
        st.append((c._p(pts), 0.03, 5, (mat,)))
    for y in (-1, 1):
        for n in range(9):
            z = 0.70 - 0.115 * n + rng.normal(0, 0.015)
            pts = [(0.48 - 0.055 * n, y * (0.60 + 0.013 * n), z + 0.06), (0.12 - 0.05 * n, y * 0.79, z + 0.13), (-0.45, y * 0.79, z + 0.10), (-1.0 + 0.03 * n, y * 0.42, z - 0.10 + rng.normal(0, 0.03))]
            c.curve(pts, (0.03, 0.06, 0.075, 0.025), mat=mat, k=0.035, n=12)
            st.append((c._p(pts), 0.07, 9, (mat,)))
        for d in (0.0, 0.07):
            c.curve([(0.26 - d, y * 0.71, 0.38), (0.21 - d, y * 0.75, 0.05), (0.26 - d * 1.2, y * 0.735, -0.38 + d)], (0.05, 0.05, 0.02), mat=mat, k=0.02)


def aviators(c: Clay, info, drop=0.0, push=0.0, mat="lens"):
    """Gold-framed aviators; drop slides them down the nose."""
    tip = info["tip"]
    z0 = 0.0 - drop
    x0 = 0.93 + push + 0.10 * min(1, drop * 3)
    for y in (-1, 1):
        R = rz(y * 16) @ ry(8)
        o = vec(x0 - 0.02, y * 0.335, z0)
        shape = [(-0.255, 0.10), (-0.10, 0.165), (0.12, 0.165), (0.265, 0.10), (0.285, -0.03), (0.20, -0.19), (0.02, -0.235), (-0.15, -0.175), (-0.24, -0.04)]
        rim = [o + R @ vec(0.02 - 0.05 * (a / 0.28) ** 2, y * a, b) for a, b in shape]
        c.curve(rim + rim[:1], 0.017, mat="frame", k=0.0, n=28)
        c.blob(o + R @ vec(-0.035, y * 0.015, -0.03), (0.055, 0.268, 0.200), rot=R, mat=mat, k=0.0)
        c.curve([rim[3] + vec(0, 0, 0.0), (0.62, y * 0.70, z0 * 0.8 + 0.08), (0.02, y * 0.82, 0.06)], 0.018, mat="frame", k=0.0, n=8)
    c.curve([(x0 + 0.02, -0.10, z0 + 0.10), (x0 + 0.05, 0, z0 + 0.12), (x0 + 0.02, 0.10, z0 + 0.10)], 0.016, mat="frame", k=0.0, n=6)
    c.curve([(x0 + 0.01, -0.16, z0 + 0.165), (x0 + 0.03, 0, z0 + 0.175), (x0 + 0.01, 0.16, z0 + 0.165)], 0.014, mat="frame", k=0.0, n=6)


def velu_back(p: Canvas):
    w, h = p.w, p.h
    backdrop(p, [(0.03, 0.15, 0.24), (0.03, 0.30, 0.36), (0.10, 0.07, 0.26), (0.02, 0.42, 0.44)], [(0.96, 0.44, 0.08), (0.82, 0.14, 0.18), (1.0, 0.72, 0.20)], -0.95, side=0.78)


def backdrop(p: Canvas, deep, hot, angle, side=0.78, centre=(0.48, 0.42)):
    """A dense, dark patch of paint behind the head, ragged at the edges, with one hot corner."""
    w, h = p.w, p.h
    cx, cy = w * centre[0], h * centre[1]
    p.splash(deep, (cx, cy), (w * 0.44, h * 0.44), 70, (60, 110), (2.4, 4.6), angle, 0.28, 0.6)
    p.splash(deep, (cx, cy), (w * 0.30, h * 0.34), 60, (60, 120), (2.0, 3.4), angle, 0.35, 0.3)
    p.splash(hot, (w * side, h * 0.36), (w * 0.17, h * 0.30), 20, (34, 74), (2.4, 4.4), angle, 0.22, 0.5)
    p.splash([deep[-1], hot[1]], (w * (1 - side), h * 0.52), (w * 0.22, h * 0.36), 10, (22, 46), (3, 6), angle, 0.25, 0.7)
    p.spatter(list(hot) + [deep[-1]], (cx, cy), (w * 0.62, h * 0.62), 70, (2, 9))


PEOPLE = ("velu", "kamala", "amma", "kesavan", "husk", "twin")
VOICES = ("logic", "mass", "sentiment", "bgm", "physics")


def sitter(name) -> Sitter:
    from bake import faces_cast, faces_voices
    return velu() if name == "velu" else getattr(faces_voices if name in VOICES else faces_cast, name)()


def main(names):
    for n in names or PEOPLE + VOICES:
        rgb, a = portrait(sitter(n), q=2)
        oil.save(path("faces", n + ".png"), rgb, a)
        print("painted", n, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
