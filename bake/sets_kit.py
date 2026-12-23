"""What the painted sets share: a stage that takes heaps of coconuts, real lamps, dusty light, and a looser brush.

    st = Set()                                # a bake.stage.Stage, plus balls()
    cam = Eye(eye, target, size, focal, centre=(cx, cy))
    g = st.film(cam)                          # G: what every pixel shows, unlit
    rgb = ambient(g, sky, side, ground)       # then add light, all as (h,w,3) floats
    rgb += g.alb * sunlight(st, g, to_sun)[..., None] * colour
    rgb += g.alb * lamp(g, at, reach)[..., None] * colour
    out = brush(grade(rgb), focus)            # oil paint

World axes: x runs right along the picture, +y comes towards the viewer, z is up. Metres.
"""
from __future__ import annotations

import math
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np

from bake import oil, sdf
from bake.sdf import FAR, View, unit, vec
from bake.stage import Lens, Ortho, Stage, paint_big

PAPER = (0.96, 0.90, 0.74)


def rgb3(*v):
    return np.array(v if len(v) > 1 else v[0], np.float32)


@dataclass
class Eye(Lens):
    """A Lens whose optical centre may sit anywhere in (or outside) the picture, like a shift lens:
    look level, and move the horizon with `centre` instead of tilting."""
    centre: tuple = None

    def __post_init__(self):
        super().__post_init__()
        if self.centre is None:
            self.centre = (self.size[0] / 2, self.size[1] / 2)

    def rays(self, x0, y0, x1, y1):
        r, u, a = self.axes
        cx, cy = self.centre
        X, Y = np.meshgrid((np.arange(x0, x1) + 0.5 - cx) / self.focal, (cy - np.arange(y0, y1) - 0.5) / self.focal)
        X, Y = X.astype(np.float32), Y.astype(np.float32)
        return vec(*self.eye)[None, :], X.ravel()[:, None] * r + Y.ravel()[:, None] * u + a

    def project(self, P):
        r, u, a = self.axes
        Q = np.atleast_2d(P) - vec(*self.eye)
        d = np.maximum(Q @ a, 0.05)
        return np.stack([self.centre[0] + Q @ r / d * self.focal, self.centre[1] - Q @ u / d * self.focal, d], 1)


def _frame(cam, at):
    """Screen axes, viewing direction, pixels per metre and depth of a model standing at `at`."""
    if isinstance(cam, Lens):
        r, u, a = cam.axes
        to = at - vec(*cam.eye)
        d = float(to @ a)
        return r, u, a, unit(to), cam.focal / max(d, 0.05), d
    r, u, a = cam.view.basis
    return r, u, a, a, cam.scale, float(at @ a)


class Set(Stage):
    """A Stage that also holds loose balls, and hands back its layers unlit."""

    def __init__(self):
        super().__init__()
        self.loose = []
        self._ao = None

    def balls(self, centres, radius, colours, tag=0, seed=0, eyes=True, rough=0.18):
        """Coconuts: centres (n,3), one radius or (n,), colours (n,3). `eyes` gives each its three dark dots."""
        centres = np.atleast_2d(np.asarray(centres, np.float32))
        n = len(centres)
        radius = np.broadcast_to(np.asarray(radius, np.float32), (n,)).copy()
        colours = np.broadcast_to(np.asarray(colours, np.float32), (n, 3)).copy()
        self.loose.append((centres, radius, colours, tag, seed, eyes, rough))

    def _draw(self, cam, depth_only=False):
        layers = super()._draw(cam, depth_only)
        z = layers if depth_only else layers[0]
        for group in self.loose:
            self._spill(cam, group, z, None if depth_only else layers[1:])
        return layers

    def _spill(self, cam, group, z, layers):
        centres, radius, colours, tag, seed, eyes, rough = group
        h, w = z.shape
        rng = np.random.default_rng(seed)
        spin = rng.normal(size=(len(centres), 3, 3)).astype(np.float32)
        c = cam.project(centres)
        r_, u_, a_ = cam.axes if isinstance(cam, Lens) else cam.view.basis
        px = np.full(len(centres), getattr(cam, "scale", 0.0)) if not isinstance(cam, Lens) else cam.focal / c[:, 2]
        for i in np.argsort(c[:, 2]):
            s = px[i] * radius[i]
            x0, x1 = max(0, int(c[i, 0] - s)), min(w, int(c[i, 0] + s) + 2)
            y0, y1 = max(0, int(c[i, 1] - s)), min(h, int(c[i, 1] + s) + 2)
            if x0 >= x1 or y0 >= y1 or c[i, 2] < 0.1:
                continue
            nx = (np.arange(x0, x1, dtype=np.float32) + 0.5 - c[i, 0]) / s
            ny = (c[i, 1] - np.arange(y0, y1, dtype=np.float32) - 0.5) / s
            nx, ny = np.meshgrid(nx, ny)
            rr = nx * nx + ny * ny
            nz = np.sqrt(np.clip(1 - rr, 0, 1))
            d = c[i, 2] - nz * radius[i]
            spot = z[y0:y1, x0:x1]
            win = (rr < 1) & (d < spot)
            if not win.any():
                continue
            spot[win] = d[win]
            if layers is None:
                continue
            alb, nor, tags, emit, spec = layers
            N = nx[win][:, None] * r_ + ny[win][:, None] * u_ - nz[win][:, None] * a_
            q, _ = np.linalg.qr(spin[i])
            L = N @ q
            swirl = np.arctan2(L[:, 1], L[:, 0])
            hair = 1 - rough * 0.5 + rough * np.sin(swirl * 9 + 3 * np.sin(L[:, 2] * 5 + i))
            col = colours[i] * hair[:, None]
            if eyes:
                for k in range(3):
                    a = k * 2.094
                    e = unit((0.34 * math.cos(a), 0.34 * math.sin(a), 0.94))
                    col = np.where((L @ e > 0.985)[:, None], colours[i] * 0.22, col)
            alb[y0:y1, x0:x1][win] = col
            nor[y0:y1, x0:x1][win] = N
            tags[y0:y1, x0:x1][win] = tag
            emit[y0:y1, x0:x1][win] = 0
            spec[y0:y1, x0:x1][win] = 0.05
            if self._ao is not None:
                self._ao[y0:y1, x0:x1][win] = 1

    def _stamp(self, cam, m, at, tag, z, layers):
        """Ray march one model seen from where it really stands, so wide pictures stay true."""
        h, w = z.shape
        r, u, a, to, scale, base = _frame(cam, at)
        if isinstance(cam, Lens) and base < 0.1:
            return
        ka = float(to @ a)
        flat = lambda q: (float(q @ r) - float(q @ a) / ka * float(to @ r), float(q @ u) - float(q @ a) / ka * float(to @ u))
        px, py = cam.project(at)[0][:2]
        ends = np.array([(*flat(q), p.bound * 1.08) for p in m.prims for q in (p.a, p.b)])
        x0 = max(0, int(px + (ends[:, 0] - ends[:, 2]).min() * scale) - 2)
        x1 = min(w, int(px + (ends[:, 0] + ends[:, 2]).max() * scale) + 3)
        y0 = max(0, int(py - (ends[:, 1] + ends[:, 2]).max() * scale) - 2)
        y1 = min(h, int(py - (ends[:, 1] - ends[:, 2]).min() * scale) + 3)
        if x0 >= x1 or y0 >= y1:
            return
        X, Y = np.meshgrid((np.arange(x0, x1, dtype=np.float32) + 0.5 - px) / scale, (py - np.arange(y0, y1, dtype=np.float32) - 0.5) / scale)
        reach = max(float(np.abs(np.concatenate([p.a, p.b])).max()) + p.bound for p in m.prims) * 2 + 1
        P0 = (X.ravel()[:, None] * r + Y.ravel()[:, None] * u - to * reach).astype(np.float32)
        f = sdf._Field(m, P0, to)
        busy = np.nonzero(np.any(f.near, axis=0))[0]
        if not len(busy):
            return
        P1 = P0[busy]
        f = sdf._Field(m, P1, to)
        t, hit = sdf._march(f, P1, to, reach * 2.4)
        rows = np.nonzero(hit)[0]
        if not len(rows):
            return
        P = P1[rows] + t[rows, None] * to
        yy, xx = busy[rows] // (x1 - x0) + y0, busy[rows] % (x1 - x0) + x0
        d = base + (t[rows] - reach) * ka
        win = d < z[yy, xx]
        yy, xx, d, P, rows = yy[win], xx[win], d[win], P[win], rows[win]
        z[yy, xx] = d
        if layers is None or not len(P):
            return
        grad = np.zeros((len(P), 3), np.float32)
        for s in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)):
            s = vec(*s)
            grad += f.dist(P + s * 0.004, rows)[:, None] * s
        N = grad / np.maximum(np.linalg.norm(grad, axis=1, keepdims=True), 1e-6)
        ao = np.ones(len(P), np.float32)
        for reach_, weight in ((0.04, 0.4), (0.11, 0.35), (0.24, 0.25)):
            ao -= weight * np.clip(1 - f.dist(P + N * reach_, rows) / reach_, 0, 1)
        alb, nor, tags, emit, spec = layers
        color, sp, em, _ = f.material(P, rows)
        alb[yy, xx], nor[yy, xx], tags[yy, xx], emit[yy, xx], spec[yy, xx] = color, N, tag, em, sp
        if self._ao is not None:
            self._ao[yy, xx] = np.clip(ao, 0, 1)

    def film(self, cam, sky=(0, 0, 0)):
        """Every pixel's colour, normal, distance and place, not yet lit."""
        w, h = cam.size
        self._ao = np.ones((h, w), np.float32)
        z, alb, nor, tags, emit, spec = self._draw(cam)
        ao, self._ao = self._ao, None
        seen = z < FAR
        P0, D = cam.rays(0, 0, w, h)
        pos = (P0 + np.where(seen, z, 0).ravel()[:, None] * D).reshape(h, w, 3).astype(np.float32)
        zz = np.where(seen, z, z[seen].max() if seen.any() else 0).astype(np.float32)
        alb[~seen] = sky
        near = np.zeros((h, w), np.float32)
        s = cam.focal / float(np.median(zz)) if isinstance(cam, Lens) else cam.scale
        for m_ in (0.25, 0.9):
            near += np.clip((zz - soften(zz, m_ * s * 0.5)) / (m_ * 1.1), 0, 1) * 0.5
        eye = vec(*cam.eye) if isinstance(cam, Lens) else None
        if eye is None:
            look = np.broadcast_to(-cam.view.basis[2], pos.shape)
        else:
            look = eye - pos
            look = look / np.maximum(np.linalg.norm(look, axis=2, keepdims=True), 1e-6)
        return SimpleNamespace(cam=cam, z=zz, seen=seen, alb=np.clip(alb, 0.03, 1), nor=nor, tag=tags, emit=emit, spec=spec,
                               pos=pos, ao=np.clip(ao * (1 - 0.8 * near), 0, 1), look=look)


def soften(img, sigma):
    """oil.blur, but quick for big radii."""
    if sigma < 6:
        return oil.blur(img, sigma)
    k = max(1, int(sigma // 3))
    h, w = img.shape[:2]
    H, W = -(-h // k), -(-w // k)
    pad = [(0, H * k - h), (0, W * k - w)] + [(0, 0)] * (img.ndim - 2)
    small = np.pad(img, pad, mode="edge").reshape(H, k, W, k, *img.shape[2:]).mean(axis=(1, 3))
    small = oil.blur(small.astype(np.float32), sigma / k)
    return resize(small, H * k, W * k)[:h, :w]


def resize(img, h, w):
    """Bilinear."""
    H, W = img.shape[:2]
    y = np.clip((np.arange(h) + 0.5) * H / h - 0.5, 0, H - 1)
    x = np.clip((np.arange(w) + 0.5) * W / w - 0.5, 0, W - 1)
    yi, xi = np.minimum(y.astype(int), max(H - 2, 0)), np.minimum(x.astype(int), max(W - 2, 0))
    y1, x1 = np.minimum(yi + 1, H - 1), np.minimum(xi + 1, W - 1)
    ex = (slice(None),) * 2 + (None,) * (img.ndim - 2)
    fy = (y - yi).astype(np.float32)[:, None][ex] if img.ndim > 2 else (y - yi).astype(np.float32)[:, None]
    fx = (x - xi).astype(np.float32)[None, :][ex] if img.ndim > 2 else (x - xi).astype(np.float32)[None, :]
    top = img[yi][:, xi] * (1 - fx) + img[yi][:, x1] * fx
    low = img[y1][:, xi] * (1 - fx) + img[y1][:, x1] * fx
    return (top * (1 - fy) + low * fy).astype(np.float32)


# -- light -----------------------------------------------------------------------
def ambient(g, sky, side, ground, strength=1.0):
    """Coloured air: from above, from the picture plane, and bounced off the ground."""
    up = np.clip(g.nor[..., 2:3], 0, 1)
    down = np.clip(-g.nor[..., 2:3], 0, 1)
    mid = 1 - up - down
    air = rgb3(sky) * up + rgb3(side) * mid + rgb3(ground) * down
    return g.alb * air * (0.25 + 0.75 * g.ao[..., None]) * strength


def shadows(st, g, to_sun, res=40.0, soft=1.0, skip=()):
    """0..1: which pixels the sun reaches. skip: tags that let light through (a roof, a painted sky)."""
    to_sun = unit(to_sun)
    st = without(st, skip)
    pts = [np.stack([o, o + u, o + v, o + u + v]) for o, u, v, *_ in st.quads]
    pts += [np.stack([p.a + at, p.b + at]) for m, at, _ in st.models for p in m.prims] + [b[0] for b in st.loose]
    pts = np.concatenate(pts)
    sv = View(math.degrees(math.atan2(-to_sun[1], -to_sun[0])), math.degrees(math.asin(to_sun[2])))
    r, u, _ = sv.basis
    sx, sy = pts @ r, pts @ u
    res = min(res, 5000 / max(np.ptp(sx) + 4, np.ptp(sy) + 4))
    size = (int((np.ptp(sx) + 4) * res), int((np.ptp(sy) + 4) * res))
    cam = Ortho(sv, size, res, (2 - sx.min()) * res, (sy.max() + 2) * res)
    return _pcf(cam, st._draw(cam, depth_only=True), g, soft, 0.05 + 1.2 / res)


def _pcf(cam, depth, g, soft, bias):
    h, w = g.z.shape
    q = cam.project(g.pos.reshape(-1, 3) + g.nor.reshape(-1, 3) * 0.05)
    H, W = depth.shape
    out = np.zeros(h * w, np.float32)
    taps = [(0, 0)] + [(math.cos(k * 2.4) * math.sqrt(k / 8), math.sin(k * 2.4) * math.sqrt(k / 8)) for k in range(1, 9)]
    for ox, oy in taps:
        ix = np.clip((q[:, 0] + ox * soft * 2).astype(int), 0, W - 1)
        iy = np.clip((q[:, 1] + oy * soft * 2).astype(int), 0, H - 1)
        out += q[:, 2] < depth[iy, ix] + bias
    return (out / len(taps)).reshape(h, w)


def facing(g, to_sun, wrap=0.0):
    return np.clip((g.nor @ unit(to_sun) + wrap) / (1 + wrap), 0, 1)


def planes(lit, bands=3, mix=0.65, seed=0, cell=14):
    """Break smooth light into the flat planes a painter would mix."""
    wob = (oil.noise(lit.shape, cell, seed) - 0.5) * 0.22
    x = np.clip(lit + wob * (lit > 0.02), 0, 1)
    return lit * (1 - mix) + np.floor(x * bands + 0.5) / bands * mix


def lamp(g, at, reach, wrap=0.25):
    """Light from a point, 0..1 at the lamp and fading over `reach` metres. Multiply by cube() for shadows."""
    d = vec(*at) - g.pos
    dist = np.linalg.norm(d, axis=2)
    n = (d / np.maximum(dist, 1e-4)[..., None] * g.nor).sum(axis=2)
    return np.clip((n + wrap) / (1 + wrap), 0, 1) / (1 + (dist / reach) ** 2 * 3) * np.clip(1.5 - dist / reach / 4, 0, 1)


def without(st, skip):
    """The same set, minus some tags."""
    out = Set()
    out.quads, out.models, out.loose = ([q for q in items if q[k] not in skip] for items, k in ((st.quads, 5), (st.models, 2), (st.loose, 3)))
    return out


def cube(st, g, at, skip=(), soft=1.5, size=640):
    """0..1: which pixels a lamp at `at` can see. skip: tags that throw no shadow, such as the lamp itself."""
    st, at = without(st, skip), vec(*at)
    P = (g.pos + g.nor * 0.03).reshape(-1, 3)
    d = P - at
    side = np.argmax(np.abs(d), axis=1)
    out = np.ones(len(P), np.float32)
    for axis in range(3):
        for sign in (-1, 1):
            i = np.nonzero((side == axis) & (np.sign(d[:, axis]) == sign))[0]
            if not len(i):
                continue
            ahead = np.zeros(3)
            ahead[axis] = sign
            if axis == 2:
                ahead[1] = 0.001
            cam = Lens(tuple(at), tuple(at + ahead), (size, size), size * 0.48)
            depth = st._draw(cam, depth_only=True)
            q = cam.project(P[i])
            seen = np.zeros(len(i), np.float32)
            for k in range(12):
                ox, oy = math.cos(k * 2.4) * math.sqrt(k / 12) * soft * 2, math.sin(k * 2.4) * math.sqrt(k / 12) * soft * 2
                x, y = np.clip((q[:, 0] + ox).astype(int), 0, size - 1), np.clip((q[:, 1] + oy).astype(int), 0, size - 1)
                seen += (q[:, 2] < depth[y, x] * 1.015 + 0.03) / 12
            out[i] = seen
    return out.reshape(g.z.shape)


def shafts(g, inside, near, far, steps=40, seed=0, smooth=3.0, down=2):
    """Dusty light: how much of each view ray lies `inside(P) -> 0..1`, between two distances."""
    h, w = g.z.shape
    P0, D = g.cam.rays(0, 0, w, h)
    D = D.reshape(h, w, 3)[::down, ::down]
    z = g.z[::down, ::down]
    H, W = z.shape
    rng = np.random.default_rng(seed)
    acc = np.zeros((H, W), np.float32)
    jit = rng.random((H, W)).astype(np.float32)
    for k in range(steps):
        t = near + (k + jit) / steps * (far - near)
        P = P0.reshape(-1, 3)[0] + t[..., None] * D
        acc += inside(P) * (t < z) / steps
    return resize(oil.blur(acc, smooth), H * down, W * down)[:h, :w]


def edges(g, near=0.06, width=0.7):
    """Where one thing ends in front of another, for drawn outlines."""
    e = np.zeros(g.z.shape, np.float32)
    lz = np.log(np.maximum(g.z, 0.1)) * float(np.median(g.z))
    for ax in (0, 1):
        for s in (1, -1):
            d = np.abs(lz - np.roll(lz, s, ax))
            n = 1 - (g.nor * np.roll(g.nor, s, ax)).sum(axis=2)
            e = np.maximum(e, np.maximum(np.clip((d - near) / 0.15, 0, 1), np.clip((n - 0.5) / 0.8, 0, 1) * 0.5))
    e[0], e[-1], e[:, 0], e[:, -1] = 0, 0, 0, 0
    return oil.blur(e, width)


def screen(rgb, light):
    """Lay light over a picture without burning it out."""
    return 1 - (1 - np.clip(rgb, 0, 1)) * (1 - np.clip(light, 0, 1))


def halo(shape, x, y, r, power=2.0):
    """A soft round glow, 1 at the middle."""
    Y, X = np.ogrid[0:shape[0], 0:shape[1]]
    return (1 / (1 + ((X - x) ** 2 + (Y - y) ** 2) / (r * r)) ** power).astype(np.float32)


def stir(rgb, amount=0.10, cell=60, seed=0):
    """Broken colour: let hue drift warm and cool across flat areas, as mixed paint does."""
    h, w = rgb.shape[:2]
    a = oil.noise((h, w), cell, seed) + 0.6 * oil.noise((h, w), cell * 0.37, seed + 1) - 0.8
    b = oil.noise((h, w), cell * 0.7, seed + 2) - 0.5
    warm, cool = rgb3(1.0, 0.1, -0.8), rgb3(-0.6, 0.55, 0.35)
    return rgb * (1 + amount * (a[..., None] * warm * 1.4 + b[..., None] * cool * 1.4))


def bite(rgb, radius, amount=0.4):
    """Local contrast, so things in shadow still have shape."""
    return np.maximum(rgb + amount * (rgb - soften(rgb, radius)), rgb * 0.45)


def grade(rgb, dark=(0.055, 0.045, 0.105), gamma=0.92, sat=1.10, knee=0.72):
    """Film it: no black, no burnt white, rich colour."""
    x = np.maximum(rgb, 0)
    x = np.where(x > knee, knee + (1 - knee) * (1 - np.exp(-(x - knee) / (1 - knee))), x) ** gamma
    grey = x.mean(axis=2, keepdims=True)
    x = grey + (x - grey) * sat
    return np.clip(rgb3(dark) * (1 - np.clip(x, 0, 1)) + np.clip(x, 0, 1), 0, 1)


# -- paint -----------------------------------------------------------------------
def brush(rgb, focus, strokes=(38, 20, 10, 5), seed=0, scale=1.0, loose=5.0, fuss=0.11, jitter=0.035, accent=0.035,
          relief=0.24, keep=0.50, workers=3, edge=0.85):
    """Oil paint over a finished picture. focus (h,w) 0..1: 1 gets small careful strokes, 0 broad calm ones."""
    f = np.clip(focus, 0, 1).astype(np.float32)
    calm = oil.blur(rgb, loose * scale)
    src = rgb * f[..., None] + calm * (1 - f[..., None])
    lum = src @ rgb3(0.35, 0.5, 0.15)
    gy, gx = np.gradient(oil.blur(lum, 0.7))
    e = np.clip(oil.blur(np.hypot(gx, gy), 1.0) * 16 - 0.06, 0, 1) * f
    kw = dict(strokes=tuple(max(2, round(s * scale)) for s in strokes), detail=e * edge, keep=e * keep, seed=seed,
              fuss=fuss, jitter=jitter, accent=accent, relief=relief)
    if max(rgb.shape[:2]) <= 800:
        return oil.paint(src, **kw)[0]
    return paint_big(src, workers=workers, **kw)


def to_jpg(name, rgb):
    """Write assets/paint/<name> in one step, so nobody reads half a file."""
    import pygame
    from mass.assets import path
    os.makedirs(path("paint"), exist_ok=True)
    stem, ext = os.path.splitext(name)
    tmp = path("paint", f"{stem}.tmp{ext}")
    pygame.image.save(oil.to_surface(rgb).convert(24) if ext == ".jpg" else oil.to_surface(*rgb), tmp)
    os.replace(tmp, path("paint", name))
