"""Fine-detail modelling clay for portraits (bake time only).

bake/sdf.py is tuned for whole figures; a head that fills the screen needs soft
cuts (eye sockets, lip lines, wrinkles), eyelids and locks of hair. Same axes
as sdf: faces look along +x, +y is their right-hand side, z is up. Units here
are decimetres, so a head is about 2.3 tall.

    c = Clay(); c.blob(...); c.cut_curve(...); c.curve(...)
    look = render(c, View(215, 4), (460, 600), 128, (0.5, 0.45), lights=[...])
"""
from __future__ import annotations

import math
import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

import numpy as np

from bake.sdf import View, unit, vec


def spline(pts, n=10):
    """Smooth curve through the given points."""
    p = np.asarray(pts, np.float32)
    if len(p) == 2:
        t = np.linspace(0, 1, n)[:, None]
        return (p[0] * (1 - t) + p[1] * t).astype(np.float32)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for u in np.linspace(0, len(p) - 1 - 1e-6, n):
        i, f = int(u), u - int(u)
        a, b, c, d = q[i], q[i + 1], q[i + 2], q[i + 3]
        out.append(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3))
    return np.array(out, np.float32)


@dataclass
class Op:
    kind: str
    mat: str
    k: float
    cut: bool
    c: np.ndarray            # bounding sphere
    R: float
    d: dict


@dataclass
class Clay:
    ops: list = field(default_factory=list)
    rot: np.ndarray = field(default_factory=lambda: np.eye(3, dtype=np.float32))
    at: np.ndarray = field(default_factory=lambda: np.zeros(3, np.float32))

    def frame(self, rot=None, at=(0, 0, 0)):
        """Everything added from now on is turned by rot, then moved to at."""
        self.rot = np.eye(3, dtype=np.float32) if rot is None else rot
        self.at = vec(*at)
        return self

    def _p(self, p):
        return (np.asarray(p, np.float32) @ self.rot.T + self.at).astype(np.float32)

    def limb(self, a, b, ra, rb=None, mat="skin", k=0.08, cut=False):
        rb = ra if rb is None else rb
        a, b = self._p(a), self._p(b)
        self.ops.append(Op("limb", mat, k, cut, (a + b) / 2, float(np.linalg.norm(a - b)) / 2 + max(ra, rb),
                           dict(a=a, b=b, ra=ra, rb=rb)))

    def blob(self, c, r, rot=None, mat="skin", k=0.08, cut=False):
        r = (r, r, r) if np.isscalar(r) else r
        rot = self.rot if rot is None else self.rot @ rot
        c = self._p(c)
        self.ops.append(Op("blob", mat, k, cut, c, float(max(r)), dict(c=c, r=np.array(r, np.float32), rot=rot)))

    def box(self, c, half, rot=None, mat="skin", k=0.0, round=0.05, cut=False):
        rot = self.rot if rot is None else self.rot @ rot
        c = self._p(c)
        self.ops.append(Op("box", mat, k, cut, c, float(np.linalg.norm(half)),
                           dict(c=c, half=np.array(half, np.float32) - round, rot=rot, round=round)))

    def cap(self, c, R, n, off=0.0, mat="skin", k=0.03, round=0.012):
        """The part of a ball on the side of a plane that n points to: an eyelid."""
        c = self._p(c)
        self.ops.append(Op("cap", mat, k, False, c, R, dict(c=c, r=R, n=(self.rot @ unit(n)).astype(np.float32), off=off, round=round)))

    def curve(self, pts, radii, mat="hair", k=0.02, n=10, cut=False, smooth=True):
        """A lock, cord or crease along points; radii are spread along it."""
        p = self._p(spline(pts, n) if smooth else np.asarray(pts, np.float32))
        radii = [radii, radii] if np.isscalar(radii) else radii
        r = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(radii)), radii).astype(np.float32)
        lo, hi = p.min(0), p.max(0)
        c = (lo + hi) / 2
        self.ops.append(Op("curve", mat, k, cut, c, float(np.linalg.norm(p - c, axis=1).max() + r.max()), dict(p=p, r=r)))

    def moved(self, rot, at=(0, 0, 0)):
        """A turned and moved copy of the whole sculpture."""
        import copy
        out, off = Clay(), vec(*at)
        for o in self.ops:
            q = copy.copy(o)
            q.d = dict(o.d)
            q.c = rot @ o.c + off
            for key in ("a", "b", "c"):
                if key in q.d:
                    q.d[key] = rot @ q.d[key] + off
            if "p" in q.d:
                q.d["p"] = q.d["p"] @ rot.T + off
            if "rot" in q.d:
                q.d["rot"] = rot @ q.d["rot"]
            if "n" in q.d:
                q.d["n"] = rot @ q.d["n"]
            out.ops.append(q)
        return out

    def add(self, other):
        self.ops += other.ops
        return self


def _dist(o: Op, P, tangent=False):
    d = o.d
    if o.kind == "limb":
        pa, ba = P - d["a"], d["b"] - d["a"]
        h = np.clip((pa @ ba) / max(1e-9, float(ba @ ba)), 0, 1)
        return np.sqrt(((pa - h[:, None] * ba) ** 2).sum(1)) - (d["ra"] + (d["rb"] - d["ra"]) * h)
    if o.kind == "blob":
        q, r = (P - d["c"]) @ d["rot"], d["r"]
        a = q / r
        k0 = np.sqrt((a * a).sum(1))
        a = a / r
        return k0 * (k0 - 1) / np.maximum(np.sqrt((a * a).sum(1)), 1e-6)
    if o.kind == "box":
        q = np.abs((P - d["c"]) @ d["rot"]) - d["half"]
        return np.sqrt((np.maximum(q, 0) ** 2).sum(1)) + np.minimum(q.max(1), 0) - d["round"]
    if o.kind == "cap":
        q = P - d["c"]
        a, b, k = np.sqrt((q * q).sum(1)) - d["r"], d["off"] - q @ d["n"], d["round"]
        h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
        return b + (a - b) * h + k * h * (1 - h)
    A, B = d["p"][:-1], d["p"][1:]
    ba = B - A
    pa = P[:, None, :] - A[None]
    h = np.clip((pa * ba).sum(2) / np.maximum((ba * ba).sum(1), 1e-9), 0, 1)
    e = np.sqrt(((pa - h[..., None] * ba) ** 2).sum(2)) - (d["r"][:-1] + (d["r"][1:] - d["r"][:-1]) * h)
    if tangent:
        i = e.argmin(1)
        return e[np.arange(len(P)), i], ba[i], (d.get("first", 0) + i + h[np.arange(len(P)), i]) / d.get("of", len(A))
    return e.min(1)


class _Pack:
    """Some ops with their bounds in arrays, so far ones can be skipped quickly."""

    def __init__(self, ops):
        self.ops = ops
        self.C = np.array([o.c for o in ops], np.float32).reshape(-1, 3)
        self.R = np.array([o.R for o in ops], np.float32)
        self.k = np.array([o.k for o in ops], np.float32)
        self.solid = any(not o.cut for o in ops)

    def gaps(self, P):
        """How near each op could possibly come to this cluster of points."""
        m = P.mean(0)
        rad = math.sqrt(float(((P - m) ** 2).sum(1).max()))
        return np.sqrt(((self.C - m) ** 2).sum(1)) - self.R - rad


def _field(pack, P):
    d = np.full(len(P), 50.0, np.float32)
    top = 50.0
    for o, gap in zip(pack.ops, pack.gaps(P).tolist()):
        if gap > (o.k if o.cut else top + o.k):
            continue
        e, k = _dist(o, P), o.k
        if o.cut:
            if k > 0:
                h = np.clip(0.5 - 0.5 * (d + e) / k, 0, 1)
                d = d + (-e - d) * h + k * h * (1 - h)
            else:
                d = np.maximum(d, -e)
        elif k > 0:
            h = np.clip(0.5 + 0.5 * (d - e) / k, 0, 1)
            d = d + (e - d) * h - k * h * (1 - h)
        else:
            d = np.minimum(d, e)
        top = float(d.max())
    return d


def _near(pack, c, R, ray, margin):
    """Ops (and pieces of locks) that a beam of parallel rays of radius R through c could touch."""
    v = pack.C - c
    off = np.linalg.norm(v - np.outer(v @ ray, ray), axis=1) < pack.R + R + pack.k + margin
    out = []
    for i in np.nonzero(off)[0]:
        o = pack.ops[i]
        if o.kind == "curve":
            p, r, n = o.d["p"], o.d["r"], len(o.d["p"]) - 1
            A, B = p[:-1], p[1:]
            mid, reach = (A + B) / 2 - c, np.linalg.norm(B - A, axis=1) / 2 + np.maximum(r[:-1], r[1:])
            j = np.nonzero(np.linalg.norm(mid - np.outer(mid @ ray, ray), axis=1) < reach + R + o.k + margin)[0]
            if not len(j):
                continue
            j = np.arange(j[0], j[-1] + 1)
            q = p[j[0]:j[-1] + 2]
            m = (q.min(0) + q.max(0)) / 2
            o = Op("curve", o.mat, o.k, o.cut, m, float((np.linalg.norm(q - m, axis=1) + r[j[0]:j[-1] + 2]).max()),
                   dict(id=o.d["id"], p=q, r=r[j[0]:j[-1] + 2], first=int(j[0]), of=n))
        out.append(o)
    return _Pack(out)


def _band(job):
    """Render rows y0..y1. Returns flat arrays for the pixels that were hit."""
    ops, view, size, scale, centre, lights, y0, y1, tile = job
    w, h = size
    right, up, ahead = view.basis
    ops = _Pack(ops)
    got = []
    for ty in range(y0, y1, tile):
        for tx in range(0, w, tile):
            xs, ys = np.arange(tx, min(w, tx + tile)), np.arange(ty, min(y1, ty + tile))
            X, Y = np.meshgrid((xs + 0.5 - centre[0] * w) / scale, (centre[1] * h - ys - 0.5) / scale)
            P0 = (X.ravel()[:, None] * right + Y.ravel()[:, None] * up - ahead * 9.0).astype(np.float32)
            mid = P0.mean(0)
            rad = tile * 0.75 / scale
            near = _near(ops, mid, rad, ahead, 0.02)
            if not near.solid:
                continue
            t, live, hit = np.zeros(len(P0), np.float32), np.arange(len(P0)), np.zeros(len(P0), bool)
            for _ in range(80):
                d = _field(near, P0[live] + t[live, None] * ahead)
                hit[live[d < 0.0015]] = True
                t[live] += np.maximum(d, 0.0015) * 0.85
                live = live[(d >= 0.0015) & (t[live] < 18)]
                if not len(live):
                    break
            i = np.nonzero(hit)[0]
            if not len(i):
                continue
            P = P0[i] + t[i, None] * ahead
            grad = np.zeros_like(P)
            for s in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)):
                s = vec(*s)
                grad += _field(near, P + s * 0.007)[:, None] * s
            N = grad / np.maximum(np.linalg.norm(grad, axis=1, keepdims=True), 1e-6)
            wide = _near(ops, mid, rad, ahead, 0.9)
            ao = np.ones(len(P), np.float32)
            for reach, weight in ((0.05, 0.26), (0.13, 0.26), (0.30, 0.26), (0.70, 0.22)):
                ao -= weight * np.clip(1 - _field(wide, P + N * reach) / reach, 0, 1)
            lit = np.zeros((len(P), len(lights)), np.float32)
            pc = P.mean(0)
            pr = float(np.linalg.norm(P - pc, axis=1).max()) + 0.05
            for li, L in enumerate(lights):
                ndl = N @ L
                j = np.nonzero(ndl > 0.0)[0]
                if not len(j):
                    continue
                block = _near(ops, pc, pr, L, 0.12)
                S, u, res = P[j] + N[j] * 0.025, np.full(len(j), 0.03, np.float32), np.ones(len(j), np.float32)
                live = np.arange(len(j))
                for _ in range(44 if li == 0 else 22):
                    d = _field(block, S[live] + u[live, None] * L)
                    res[live] = np.minimum(res[live], np.clip(0.5 + 9 * d / u[live], 0, 1))
                    u[live] += np.clip(d, 0.015 if li == 0 else 0.05, 0.6)
                    live = live[(res[live] > 0.01) & (u[live] < 7)]
                    if not len(live):
                        break
                lit[j, li] = ndl[j] * res * res * (3 - 2 * res)
            best, which = np.full(len(P), 99.0, np.float32), np.zeros(len(P), np.int32)
            tan, along = np.zeros_like(P), np.zeros(len(P), np.float32)
            for o, gap in zip(near.ops, near.gaps(P).tolist()):
                if o.cut or gap > 0.3:
                    continue
                if o.kind == "curve":
                    e, T, a = _dist(o, P, True)
                else:
                    e, T, a = _dist(o, P), None, None
                win = e < best
                best[win], which[win] = e[win], o.d["id"]
                tan[win] = T[win] if T is not None else 0
                along[win] = a[win] if a is not None else 0
            yy, xx = i // len(xs) + ty, i % len(xs) + tx
            got.append((yy, xx, P, np.stack([N @ right, N @ up, -(N @ ahead)], 1), t[i], lit, ao, which,
                        np.stack([tan @ right, tan @ up], 1), along))
    if not got:
        return None
    return [np.concatenate(z) for z in zip(*got)]


@dataclass
class Relief:
    """What render() returns; all (h, w[, c])."""
    alpha: np.ndarray
    pos: np.ndarray          # model space
    normal: np.ndarray       # camera space: right, up, towards us
    depth: np.ndarray
    lit: np.ndarray          # one channel per light, shadows included
    ao: np.ndarray
    op: np.ndarray           # which piece, -1 = none
    mat: np.ndarray          # index into mats, -1 = none
    mats: list
    tangent: np.ndarray      # direction of a lock on screen (right, up); 0 elsewhere
    along: np.ndarray        # 0..1 from root to tip of a lock
    view: View = None
    scale: float = 1.0
    centre: tuple = (0.5, 0.5)

    def is_(self, *names):
        out = np.zeros(self.mat.shape, bool)
        for n in names:
            if n in self.mats:
                out |= self.mat == self.mats.index(n)
        return out

    def project(self, P):
        """Model points -> pixel positions."""
        r, u, _ = self.view.basis
        h, w = self.alpha.shape
        P = np.atleast_2d(np.asarray(P, np.float32))
        return np.stack([self.centre[0] * w + P @ r * self.scale, self.centre[1] * h - P @ u * self.scale], 1)


def render(clay: Clay, view: View, size, scale, centre=(0.5, 0.5), lights=((0, 0, 1),), workers=3, tile=16) -> Relief:
    """Ray march the clay. centre is where the model origin lands (0..1). lights are directions to each light."""
    w, h = size
    mats = []
    for n, o in enumerate(clay.ops):
        o.d["id"] = n
        if o.mat not in mats:
            mats.append(o.mat)
    lights = [unit(L) for L in lights]
    step = max(tile, math.ceil(h / (workers * 5) / tile) * tile)
    jobs = [(clay.ops, view, size, scale, centre, lights, y, min(h, y + step), tile) for y in range(0, h, step)]
    if workers > 1:
        os.environ["OMP_NUM_THREADS"] = "1"
        with ProcessPoolExecutor(workers) as ex:
            parts = [p for p in ex.map(_band, jobs) if p]
    else:
        parts = [p for p in map(_band, jobs) if p]
    yy, xx, P, N, t, lit, ao, which, tan, along = [np.concatenate(z) for z in zip(*parts)]

    def grid(v, fill=0.0):
        out = np.full((h, w) + v.shape[1:], fill, np.int32 if v.dtype == np.int32 else np.float32)
        out[yy, xx] = v
        return out
    table = np.array([mats.index(o.mat) for o in clay.ops], np.int32)
    return Relief(grid(np.ones(len(yy), np.float32)), grid(P), grid(N), grid(t, 99.0), grid(lit), grid(np.clip(ao, 0, 1)),
                  grid(which, -1), grid(table[which], -1), mats, grid(tan), grid(along), view, scale, centre)
