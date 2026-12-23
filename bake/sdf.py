"""A small orthographic ray marcher for soft 3D models (bake time only, needs numpy).

Build a Model out of blended primitives, then render() it from a View. Every
sprite in the game starts here, so the hero in the city and the hero in the
brawl are the same model seen by two cameras.

Axes: z is up, characters and vehicles face +x, and +y is their right-hand side.
Units are metres. Colours are 0..1 sRGB triples.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

FAR = 1e3


def vec(*v):
    return np.array(v if len(v) > 1 else v[0], dtype=np.float32)


def unit(v):
    v = np.asarray(v, dtype=np.float32)
    return v / max(1e-9, float(np.linalg.norm(v)))


def rx(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float32)


def ry(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float32)


def rz(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=np.float32)


@dataclass
class Prim:
    kind: str
    a: np.ndarray                 # centre, or start of a segment
    b: np.ndarray                 # end of a segment (== a for blobs)
    r: tuple                      # radii / half sizes, by kind
    rot: np.ndarray | None        # columns are the local axes in model space
    color: object                 # (r,g,b) or a function of local points -> (n,3)
    k: float                      # blend distance with what came before it
    spec: float = 0.15            # shininess
    emit: float = 0.0             # 1 = ignores lighting
    cut: bool = False             # carve this shape out instead of adding it
    bound: float = 0.0            # radius around segment a-b that contains it


@dataclass
class Model:
    prims: list = field(default_factory=list)

    def _add(self, *args, **kw):
        p = Prim(*args, **kw)
        self.prims.append(p)
        return p

    def limb(self, a, b, ra, rb=None, color=(1, 1, 1), k=0.02, **mat):
        """Tapered capsule from a to b."""
        rb = ra if rb is None else rb
        return self._add("limb", vec(a), vec(b), (ra, rb), None, color, k, bound=max(ra, rb), **mat)

    def blob(self, c, r, rot=None, color=(1, 1, 1), k=0.02, **mat):
        """Ellipsoid with radii r=(rx,ry,rz) in its local axes."""
        r = (r, r, r) if np.isscalar(r) else tuple(r)
        return self._add("blob", vec(c), vec(c), r, rot, color, k, bound=max(r), **mat)

    def box(self, c, half, rot=None, color=(1, 1, 1), k=0.0, round=0.02, **mat):
        """Rounded box with half sizes half=(hx,hy,hz)."""
        half = tuple(half)
        return self._add("box", vec(c), vec(c), (*half, round), rot, color, k,
                         bound=float(np.linalg.norm(half)), **mat)

    def rod(self, a, b, r, color=(1, 1, 1), k=0.0, round=0.01, **mat):
        """Flat-ended cylinder from a to b (wheels, drums, poles)."""
        return self._add("rod", vec(a), vec(b), (r, round), None, color, k, bound=r * 1.5, **mat)

    def ring(self, c, R, r, rot=None, color=(1, 1, 1), k=0.0, **mat):
        """Torus lying in its local xy plane."""
        return self._add("ring", vec(c), vec(c), (R, r), rot, color, k, bound=R + r, **mat)

    def cone(self, a, b, ra, rb, flat=1.0, axis=(1, 0, 0), color=(1, 1, 1), k=0.02, **mat):
        """Tapered capsule squashed along `axis` by `flat` (cloth, skirts, torsos)."""
        p = self._add("cone", vec(a), vec(b), (ra, rb, flat), None, color, k, bound=max(ra, rb), **mat)
        p.axis = unit(axis)
        return p

    def tube(self, a, b, ra, rb, flat=1.0, axis=(1, 0, 0), color=(1, 1, 1), k=0.0, round=0.012, **mat):
        """Like cone(), but cut off flat at both ends: hems, sleeves, buckets."""
        p = self._add("tube", vec(a), vec(b), (ra, rb, flat, round), None, color, k,
                      bound=max(ra, rb) * 1.45, **mat)
        p.axis = unit(axis)
        return p

    def merge(self, other: "Model", offset=(0, 0, 0), rot=None):
        """Copy another model in, rotated then moved."""
        import copy
        off = vec(offset)
        R = np.eye(3, dtype=np.float32) if rot is None else rot
        for p in other.prims:
            q = copy.copy(p)
            q.a, q.b = R @ p.a + off, R @ p.b + off
            q.rot = R if p.rot is None else R @ p.rot
            if p.kind in ("cone", "tube"):
                q.axis = R @ p.axis
            self.prims.append(q)
        return self

    def turned(self, rot, pivot=(0, 0, 0)):
        """A rotated copy, about `pivot`."""
        pv = vec(pivot)
        return Model().merge(self, pv - rot @ pv, rot)


def _local(p: Prim, P):
    q = P - p.a
    return q if p.rot is None else q @ p.rot


def _dist(p: Prim, P):
    if p.kind in ("limb", "cone"):
        pa, ba = P - p.a, p.b - p.a
        scale = 1.0
        if p.kind == "cone" and p.r[2] != 1.0:
            scale = min(1.0, p.r[2])
            along = pa @ p.axis
            pa = pa + np.outer(along * (1.0 / p.r[2] - 1.0), p.axis)
        h = np.clip((pa @ ba) / max(1e-9, float(ba @ ba)), 0, 1)
        d = np.linalg.norm(pa - h[:, None] * ba, axis=1) - (p.r[0] + (p.r[1] - p.r[0]) * h)
        return d * scale
    if p.kind == "blob":
        q, r = _local(p, P), np.array(p.r, dtype=np.float32)
        k0 = np.linalg.norm(q / r, axis=1)
        k1 = np.linalg.norm(q / (r * r), axis=1)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)
    if p.kind == "box":
        q = np.abs(_local(p, P)) - (np.array(p.r[:3], dtype=np.float32) - p.r[3])
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(axis=1), 0) - p.r[3]
    if p.kind == "rod":
        pa, ba = P - p.a, p.b - p.a
        L = float(np.linalg.norm(ba))
        ax = ba / max(L, 1e-9)
        t = pa @ ax
        radial = np.linalg.norm(pa - t[:, None] * ax, axis=1)
        qx = radial - (p.r[0] - p.r[1])
        qy = np.abs(t - L / 2) - (L / 2 - p.r[1])
        return (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
                + np.minimum(np.maximum(qx, qy), 0) - p.r[1])
    if p.kind == "tube":
        pa, ba = P - p.a, p.b - p.a
        ra, rb, flat, rnd = p.r
        if flat != 1.0:
            pa = pa + np.outer((pa @ p.axis) * (1.0 / flat - 1.0), p.axis)
        L = float(np.linalg.norm(ba))
        ax = ba / max(L, 1e-9)
        t = pa @ ax
        radial = np.linalg.norm(pa - t[:, None] * ax, axis=1)
        wide = ra + (rb - ra) * np.clip(t / L, 0, 1)
        slope = 1.0 / math.hypot(1.0, (rb - ra) / L)
        qx = (radial - wide) * slope + rnd
        qy = np.abs(t - L / 2) - L / 2 + rnd
        return (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
                + np.minimum(np.maximum(qx, qy), 0) - rnd) * min(1.0, flat)
    if p.kind == "ring":
        q = _local(p, P)
        return np.hypot(np.hypot(q[:, 0], q[:, 1]) - p.r[0], q[:, 2]) - p.r[1]
    raise ValueError(p.kind)


class _Field:
    """The model's distance field, restricted to a bundle of parallel rays.

    Parallel rays never leave their column, so each primitive only ever matters
    to the rays that pass near it. Finding those once makes marching cheap.
    """

    def __init__(self, model, P0, direction):
        self.prims, self.n = model.prims, len(P0)
        flat = P0 - np.outer(P0 @ direction, direction)
        self.near = []
        for p in self.prims:
            a = p.a - direction * float(p.a @ direction)
            b = p.b - direction * float(p.b @ direction)
            ba = b - a
            h = np.clip(((flat - a) @ ba) / max(1e-9, float(ba @ ba)), 0, 1)
            gap = np.linalg.norm(flat - a - h[:, None] * ba, axis=1)
            self.near.append(gap < p.bound + p.k + 0.02)

    def dist(self, P, rows):
        """Distance for points P, where rows says which ray each belongs to."""
        d = np.full(len(P), FAR, dtype=np.float32)
        for p, near in zip(self.prims, self.near):
            i = np.nonzero(near[rows])[0]
            if not len(i):
                continue
            e, cur = _dist(p, P[i]), d[i]
            if p.cut:
                d[i] = np.maximum(cur, -e)
            elif p.k > 0:
                h = np.clip(0.5 + 0.5 * (cur - e) / p.k, 0, 1)
                d[i] = np.where(cur >= FAR, e, cur + (e - cur) * h - p.k * h * (1 - h))
            else:
                d[i] = np.minimum(cur, e)
        return d

    def material(self, P, rows):
        best = np.full(len(P), FAR, dtype=np.float32)
        color = np.zeros((len(P), 3), dtype=np.float32)
        spec, emit = np.zeros(len(P), np.float32), np.zeros(len(P), np.float32)
        which = np.full(len(P), -1, np.int32)
        for n, (p, near) in enumerate(zip(self.prims, self.near)):
            if p.cut:
                continue
            i = np.nonzero(near[rows])[0]
            if not len(i):
                continue
            e = _dist(p, P[i])
            win = e < best[i]
            j = i[win]
            if not len(j):
                continue
            best[j] = e[win]
            color[j] = p.color(_local(p, P[j])) if callable(p.color) else p.color
            spec[j], emit[j], which[j] = p.spec, p.emit, n
        return color, spec, emit, which


def _march(field_, P0, direction, tmax, steps=48, eps=0.002, start=0.0):
    n = len(P0)
    t = np.full(n, start, dtype=np.float32)
    hit = np.zeros(n, dtype=bool)
    live = np.arange(n)
    for _ in range(steps):
        if not len(live):
            break
        d = field_.dist(P0[live] + t[live, None] * direction, live)
        hit[live[d < eps]] = True
        t[live] += np.maximum(d, eps) * 0.92
        live = live[(d >= eps) & (t[live] < tmax)]
    return t, hit


@dataclass
class View:
    """Camera looking along compass angle `az`, tilted down by `el` (degrees)."""
    az: float
    el: float

    @property
    def basis(self):
        a, e = math.radians(self.az), math.radians(self.el)
        flat = (math.cos(a), math.sin(a))
        right = vec(-flat[1], flat[0], 0.0)
        ahead = vec(flat[0] * math.cos(e), flat[1] * math.cos(e), -math.sin(e))
        up = vec(flat[0] * math.sin(e), flat[1] * math.sin(e), math.cos(e))
        return right, up, ahead


ISO = View(225, 30)          # the city camera; matches mass/iso.py
SIDE = View(240, 8)          # the brawl camera: facing right, turned towards us
SUN = unit((-0.45, 0.60, 0.95))   # direction *to* the city sun, in world space


def view_light(view, right, up, back):
    """A light direction given relative to the camera: back=1 is from the viewer."""
    r, u, a = view.basis
    return unit(r * right + u * up - a * back)


@dataclass
class Shot:
    """What render() returns. All arrays are (h, w[, c]) floats."""
    albedo: np.ndarray
    alpha: np.ndarray
    normal: np.ndarray       # in camera space: right, up, towards viewer
    depth: np.ndarray        # metres along the view from the model origin; FAR where empty
    lit: np.ndarray          # 0..1 key light after shadows
    ao: np.ndarray
    rim: np.ndarray
    spec: np.ndarray
    emit: np.ndarray
    part: np.ndarray         # index of the primitive seen, -1 for none
    rgb: np.ndarray = None


def render(model, view=SIDE, size=(320, 340), scale=150.0, anchor=(0.5, 0.94),
           light=None, rim_light=None, shadows=True):
    """Ray march the model. `anchor` is where the model origin lands in the image (0..1)."""
    w, h = size
    right, up, ahead = view.basis
    xs = (np.arange(w, dtype=np.float32) + 0.5 - anchor[0] * w) / scale
    ys = (anchor[1] * h - np.arange(h, dtype=np.float32) - 0.5) / scale
    X, Y = np.meshgrid(xs, ys)
    reach = max(float(np.abs(np.concatenate([p.a, p.b])).max()) + p.bound for p in model.prims) * 2 + 1
    P0 = X.ravel()[:, None] * right + Y.ravel()[:, None] * up - ahead * reach
    P0 = P0.astype(np.float32)
    f = _Field(model, P0, ahead)
    busy = np.nonzero(np.any(f.near, axis=0))[0]
    f = _Field(model, P0[busy], ahead)
    t, hit = _march(f, P0[busy], ahead, reach * 2.2)
    rows = np.nonzero(hit)[0]
    P = P0[busy][rows] + t[rows, None] * ahead
    px = busy[rows]

    e = 0.004
    grad = np.zeros((len(P), 3), np.float32)
    for s in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)):
        s = vec(*s)
        grad += f.dist(P + s * e, rows)[:, None] * s
    N = grad / np.maximum(np.linalg.norm(grad, axis=1, keepdims=True), 1e-6)

    light = view_light(view, -0.55, 0.75, 0.55) if light is None else unit(light)
    rim_light = view_light(view, 0.9, 0.35, -0.55) if rim_light is None else unit(rim_light)
    key = np.clip(N @ light, 0, 1)
    if shadows and len(P):
        start = P + N * 0.02
        fs = _Field(model, start, light)
        facing = np.nonzero(key > 0.02)[0]
        if len(facing):
            sub = _Field(model, start[facing], light)
            _, blocked = _march(sub, start[facing], light, reach, steps=28, eps=0.004, start=0.01)
            key[facing[blocked]] *= 0.12
    ao = np.ones(len(P), np.float32)
    for dist_, weight in ((0.04, 0.45), (0.11, 0.35), (0.24, 0.2)):
        gap = f.dist(P + N * dist_, rows)
        ao -= weight * np.clip(1 - gap / dist_, 0, 1)
    color, spec, emit, part = f.material(P, rows)
    facing_us = np.clip(-(N @ ahead), 0, 1)
    rim = np.clip(N @ rim_light, 0, 1) * (1 - facing_us) ** 1.2
    half = unit(light - ahead)
    shine = spec * np.clip(N @ half, 0, 1) ** 28

    def grid(v, fill=0.0):
        shape = (h * w,) if v.ndim == 1 else (h * w, v.shape[1])
        out = np.full(shape, fill, dtype=np.float32 if v.dtype != np.int32 else np.int32)
        out[px] = v
        return out.reshape((h, w) if v.ndim == 1 else (h, w, v.shape[1]))

    cam_n = np.stack([N @ right, N @ up, -(N @ ahead)], axis=1).astype(np.float32)
    return Shot(grid(color), grid(np.ones(len(P), np.float32)), grid(cam_n), grid(t[rows] - reach, FAR),
                grid(key.astype(np.float32)), grid(np.clip(ao, 0, 1)), grid(rim.astype(np.float32)),
                grid(shine.astype(np.float32)), grid(emit), grid(part, -1))


def ground_shadow(model, view=ISO, size=(96, 96), scale=28.284, anchor=(0.5, 0.8), light=SUN):
    """Coverage (0..1) of the model's shadow on the z=0 plane, in image space."""
    w, h = size
    right, up, ahead = view.basis
    xs = (np.arange(w, dtype=np.float32) + 0.5 - anchor[0] * w) / scale
    ys = (anchor[1] * h - np.arange(h, dtype=np.float32) - 0.5) / scale
    X, Y = np.meshgrid(xs, ys)
    P = X.ravel()[:, None] * right + Y.ravel()[:, None] * up
    P = P - ahead * (P[:, 2] / ahead[2])[:, None]
    P = (P + vec(0, 0, 0.005)).astype(np.float32)
    f = _Field(model, P, unit(light))
    busy = np.nonzero(np.any(f.near, axis=0))[0]
    out = np.zeros(w * h, np.float32)
    if len(busy):
        sub = _Field(model, P[busy], unit(light))
        _, hit = _march(sub, P[busy], unit(light), 40.0, steps=40, eps=0.006)
        out[busy[hit]] = 1.0
    return out.reshape(h, w)
