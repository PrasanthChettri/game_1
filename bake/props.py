"""Loose things and explosions: the sheets props, fx and brawl_props.

    python -m bake.props                     # everything
    python -m bake.props fx                  # one sheet
    python -m bake.props fx:boom props:cart  # some animations, the rest stay as they were

props sit on z=0 at the origin; the ones that fly (coconut, mango, banana, idli) turn about their
own middle, one radius up, so they rest on the ground when drawn at z=0. brawl_props turn about the
anchor itself. fx are painted in screen pixels about the anchor.
"""
from __future__ import annotations

from bake import sheet                      # first: it limits numpy's threads

import functools
import math
import os
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np
import pygame

from bake import oil
from bake.sdf import Model, rx, ry, rz, unit, vec
from mass.cast import SHEETS

LIGHT = unit((-0.60, 0.68, 0.45))           # right, up, towards us: the same sun as the sprites


def spun(axis, degrees):
    """Rotation about any axis."""
    x, y, z = unit(axis)
    a = math.radians(degrees)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]], np.float32)
    return (np.eye(3, dtype=np.float32) + math.sin(a) * K + (1 - math.cos(a)) * (K @ K)).astype(np.float32)


def noise3(p, seed=0, wrap=(32, 32, 32)):
    """Smooth 0..1 noise at points (..., 3); it repeats every `wrap` cells."""
    g = np.random.default_rng(seed).random(wrap).astype(np.float32)
    i = np.floor(p).astype(np.int32)
    f = (p - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    out = 0
    for corner in range(8):
        c = (corner & 1, corner >> 1 & 1, corner >> 2 & 1)
        w = 1.0
        for k in range(3):
            w = w * (f[..., k] if c[k] else 1 - f[..., k])
        out = out + w * g[tuple((i[..., k] + c[k]) % wrap[k] for k in range(3))]
    return out


def ramp(t, stops):
    """Colour at t along ((t, rgb), ...)."""
    at = [s[0] for s in stops]
    return np.stack([np.interp(t, at, [s[1][c] for s in stops]) for c in range(3)], -1).astype(np.float32)


def rise(a, b, t):
    """Smooth 0..1 as t goes from a to b."""
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# -- smoke and fireballs ---------------------------------------------------------

@dataclass
class Puff:
    """One rolling ball of smoke, made of lumps. Fixed for a whole animation; only its state moves."""
    way: np.ndarray           # where it heads: right, down, towards us
    size: float               # share of the full size
    late: float               # 0..1, how far behind the others it is
    bite: float               # 0..1, how much its dissolving side strays from the middle of the cloud
    warm: float               # hotter or cooler than its neighbours
    axis: np.ndarray          # it rolls about this
    lumps: np.ndarray         # (n, 4) x, y, z, radius in puff radii
    seed: int


def make_puffs(n, seed, spread=(1.0, 1.0), up=0.0, lumps=9):
    """n puffs in rings, seen from the front: over half round the edge. up tips them upwards on screen."""
    rng = np.random.default_rng(seed)
    edge = round(n * 0.56)
    inner = max(1, round((n - edge) * 0.8))
    rings = [(edge, 0.94), (inner, 0.56), (n - edge - inner, 0.12)]
    out = []
    for many, far0 in rings:
        turn = rng.uniform(0, math.tau)
        for k in range(many):
            a = turn + (k + rng.uniform(-0.22, 0.22)) / many * math.tau
            far = far0 * rng.uniform(0.90, 1.08)
            way = vec(math.cos(a) * far * spread[0], math.sin(a) * far * spread[1] - up * far, math.sqrt(max(0.0, 1.02 - far * far)) * 0.8)
            axis = unit((way[1], -way[0], rng.uniform(-0.2, 0.2) + 1e-3))
            parts = [(0, 0, 0, 0.86)]
            for j in range(lumps):
                z = 1 - 2 * (j + 0.5) / lumps
                b = j * 2.39996 + rng.uniform(-0.3, 0.3)
                w = math.sqrt(1 - z * z)
                parts.append((w * math.cos(b) * 0.62, w * math.sin(b) * 0.62, z * 0.62, rng.uniform(0.42, 0.62)))
            out.append(Puff(way, rng.uniform(0.82, 1.16), rng.random(), rng.random(), rng.uniform(-1, 1), axis,
                            np.array(parts, np.float32), seed * 100 + len(out)))
    return out


def smoke_shot(state, size, zoom, smoke, fire=None, warp=3.0, seed=0, sun=0.30, heart=(0, 0), crag=0.42):
    """Shade puffs. state is [(puff, centre xyz, radius, roll degrees, heat, holes 0..1)] in final pixels.

    smoke = (light, middle, shadow, bounce) colours; fire = colour stops by heat; sun = how much is lit;
    crag = how dark the creases are.
    Holes grow as a bite taken from each puff on the side facing `heart`; shrink the puffs at the same
    time and the cloud breaks into separate curls, the way hand-drawn smoke does.
    Returns (rgb, mask) at zoom times the size, the anchor in the middle.
    """
    W, H = size[0] * zoom, size[1] * zoom
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    X, Y = (X + 0.5 - W / 2) / zoom, (Y + 0.5 - H / 2) / zoom
    X = X + (oil.noise((H, W), 9 * zoom, 5) - 0.5) * warp * 2 + (oil.noise((H, W), 4 * zoom, 6) - 0.5) * warp
    Y = Y + (oil.noise((H, W), 9 * zoom, 7) - 0.5) * warp * 2 + (oil.noise((H, W), 4 * zoom, 8) - 0.5) * warp
    top = np.full((H, W), -1e6, np.float32)
    normal = np.zeros((H, W, 3), np.float32)
    heat = np.zeros((H, W), np.float32)
    for puff, c, radius, roll, warmth, holes in state:
        if radius < 0.8:
            continue
        R = spun(puff.axis, roll)
        reach = radius * 1.25 + warp * 1.5
        x0, x1 = (int(np.clip((c[0] + s * reach) * zoom + W / 2, 0, W)) for s in (-1, 1))
        y0, y1 = (int(np.clip((c[1] + s * reach) * zoom + H / 2, 0, H)) for s in (-1, 1))
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        box = (slice(y0, y1), slice(x0, x1))
        dx, dy = X[box] - c[0], Y[box] - c[1]
        dz = np.sqrt(np.maximum(0, radius ** 2 - dx ** 2 - dy ** 2))
        skin = np.stack([dx, dy, dz], -1) / radius @ R        # the same bit of paint stays on the same bit of smoke
        grain = noise3(skin * 1.7 + 16, puff.seed) * 0.65 + noise3(skin * 4.1 + 16, puff.seed + 1) * 0.35
        solid = np.ones(dx.shape, bool)
        if holes > 0:
            side = math.atan2(heart[1] - c[1], heart[0] - c[0]) + (puff.bite - 0.5) * 1.6
            far = radius * (1.62 - 1.34 * holes)
            gap = np.hypot(dx - math.cos(side) * far, dy - math.sin(side) * far)
            solid = gap > radius * (0.30 + 0.78 * holes + (grain - 0.5) * 0.55)
        for lx, ly, lz, lr in puff.lumps:
            p = R @ vec(lx, ly, lz) * radius
            r = lr * radius
            ex, ey = dx - p[0], dy - p[1]
            d2 = ex * ex + ey * ey
            ez = np.sqrt(np.maximum(0, r * r - d2))
            z = c[2] + p[2] + ez
            win = (d2 < r * r) & solid & (z > top[box])
            if not win.any():
                continue
            top[box][win] = z[win]
            lump = np.stack([ex, -ey, ez], -1)[win] / r
            whole = np.stack([dx, -dy, dz], -1)[win] / radius
            normal[box][win] = lump * 0.42 + whole * 0.58
            heat[box][win] = (warmth + (grain - 0.5) * 0.55)[win] - 0.10 * lump[:, 2]
    mask = (top > -1e5).astype(np.float32)
    if not mask.any():
        return normal, mask
    low = top[mask > 0].min()
    solid_top = np.where(mask > 0, top, low)
    span = max(6.0, float(solid_top.max() - low))
    near = oil.blur(solid_top, 3.0 * zoom)
    crease = np.clip((near - solid_top) / span * 4.0, 0, 1) * mask
    ys, xs = np.nonzero(mask)
    cx, cy = X[ys, xs].mean(), Y[ys, xs].mean()
    big = max(8.0, float(np.hypot(X[ys, xs] - cx, Y[ys, xs] - cy).max()))
    ball = np.stack([(X - cx) / big, -(Y - cy) / big, np.full_like(X, 0.45)], -1)
    normal = normal + ball * 0.55
    normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-5)
    lit = np.clip(normal @ LIGHT * 0.80 + sun, 0, 1)
    lit = np.clip(lit + (oil.noise((H, W), 7 * zoom, seed + 3) - 0.5) * 0.16, 0, 1)
    lit = lit * 0.35 + np.floor(lit * 3 + 0.5) / 3 * 0.65
    light, middle, shadow, bounce = smoke
    rgb = ramp(lit, ((0.0, shadow), (0.45, middle), (1.0, light)))
    away = np.clip(normal @ unit((0.75, -0.55, 0.0)), 0, 1)[..., None] ** 1.5
    rgb = rgb * (1 - away * 0.55) + np.array(bounce, np.float32) * away * 0.55
    rgb = rgb * (1 - crag * crease[..., None])
    if fire:
        T = heat + 0.34 * crease + (lit - 0.45) * 0.20
        w = rise(0.10, 0.36, T)[..., None]
        rgb = rgb * (1 - w) + ramp(T, fire) * w
    return np.clip(rgb, 0, 1) * mask[..., None], mask


def dab(canvas, x, y, angle, width, length, color, alpha=1.0, pick=0):
    """One loaded brush stroke on a pygame surface; angle in radians, y down."""
    brush = oil._brush(max(2, int(width)), max(4, int(length)))
    stamp = brush[pick % oil.VARIANTS][round(-angle / math.tau * oil.ANGLES) % oil.ANGLES][0].copy()
    stamp.fill((*(int(255 * min(1, max(0, c))) for c in color), int(255 * alpha)), special_flags=pygame.BLEND_RGBA_MULT)
    canvas.blit(stamp, (x - stamp.get_width() / 2, y - stamp.get_height() / 2))


def frayed(rgb, mask, zoom, n, width, length, curl=1.25, alpha=0.6, seed=0):
    """Loose strokes that trail off the outline, so smoke has no hard edge. For finish(under=...)."""
    soft = oil.blur(mask, 2.0 * zoom)
    gy, gx = np.gradient(soft)
    ys, xs = np.nonzero((soft > 0.38) & (soft < 0.66))
    tint = oil.blur(rgb * mask[..., None], 2.5 * zoom) / np.maximum(oil.blur(mask, 2.5 * zoom), 1e-3)[..., None]

    def lay(canvas):
        rng = np.random.default_rng(seed + 50)
        for k in rng.permutation(len(xs))[:n]:
            x, y = xs[k], ys[k]
            a = math.atan2(-gy[y, x], -gx[y, x]) + curl
            dab(canvas, x, y, a, width * rng.uniform(0.7, 1.2) * zoom, length * rng.uniform(0.6, 1.3) * zoom, tint[y, x], alpha, int(k))
    return lay


def finish(rgb, mask, zoom, strokes, opacity=1.0, seed=0, over=None, under=None, feather=0.0, **how):
    """Paint a shot, lay loose strokes under and over it, shrink it, and cut the cell out.

    feather softens the outline over about that many final pixels.
    """
    how = dict(dict(accent=0.0, jitter=0.05, relief=0.36, fuss=0.11), **how)
    H, W = mask.shape
    out, a = oil.paint(rgb, mask, strokes=strokes, seed=seed, **how)
    if feather:
        a = a * rise(0.22, 0.80, oil.blur(mask, feather * zoom))
    a = a * opacity
    if over or under:
        canvas = pygame.Surface((W, H), pygame.SRCALPHA)
        if under:
            for lay in under if isinstance(under, tuple) else (under,):
                lay(canvas)
        canvas.blit(oil.to_surface(out, a), (0, 0))
        if over:
            over(canvas)
        out, a = oil.to_arrays(canvas)
    out, a = oil.shrink(out, a, zoom)
    edge = max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max())
    assert edge < 0.02, f"paint runs off the canvas ({edge:.2f})"
    return sheet._pack8(out, a, (-(W // zoom) // 2, -(H // zoom) // 2))


FIRE = ((0.00, (0.30, 0.13, 0.38)), (0.20, (0.52, 0.12, 0.38)), (0.36, (0.82, 0.17, 0.27)), (0.52, (0.97, 0.38, 0.09)),
        (0.72, (1.00, 0.67, 0.13)), (0.92, (1.00, 0.90, 0.46)), (1.15, (1.00, 0.98, 0.84)))
SOOT = ((0.93, 0.55, 0.45), (0.50, 0.27, 0.48), (0.21, 0.15, 0.37), (0.16, 0.36, 0.47))
SAND = ((1.00, 0.92, 0.74), (0.84, 0.60, 0.44), (0.47, 0.28, 0.42), (0.44, 0.42, 0.56))
HAZE = ((1.00, 0.76, 0.62), (0.62, 0.43, 0.58), (0.24, 0.17, 0.38), (0.15, 0.38, 0.48))


@functools.lru_cache(maxsize=None)
def _puffs(*args):
    return make_puffs(*args)


def boom(i):
    """A film fireball: flash, billow, and a violet afterthought."""
    t = i / 13
    grown = (0.46, 0.70, 0.85, 0.94, 0.99, 1.03, 1.06, 1.09, 1.12, 1.15, 1.18, 1.21, 1.24, 1.26)[i]
    heat = (1.30, 1.12, 0.96, 0.84, 0.74, 0.64, 0.54, 0.44, 0.35, 0.26, 0.18, 0.11, 0.05, 0.0)[i]
    holes = (0, 0, 0, 0, 0, 0, 0, 0.10, 0.20, 0.30, 0.38, 0.45, 0.52, 0.58)[i]
    small = (1, 1, 1, 1, 1, 1, 1, 0.99, 0.95, 0.88, 0.79, 0.68, 0.55, 0.42)[i]
    lift = 34 * t ** 1.3
    state = []
    for p in _puffs(21, 53, (1.0, 0.94), 0.04):
        far = float(np.hypot(p.way[0], p.way[1]))
        g = grown * (1 - 0.14 * p.late * (1 - t))
        c = (p.way[0] * 100 * g, p.way[1] * 100 * g - lift * (0.7 + 0.6 * p.late), p.way[2] * 80 * g)
        r = 50 * p.size * (0.52 + 0.48 * min(1, grown)) * (1.16 - 0.28 * far) * small ** (0.35 + 2.6 * p.late + 0.9 * (1 - far))
        eaten = np.clip(holes * (1.35 - 0.2 * far - 0.35 * p.late), 0, 1)
        state.append((p, c, r, 24 * i * (1 - i / 40), heat + 0.14 * p.warm - 0.18 * far, eaten))
    rgb, mask = smoke_shot(state, (440, 440), 2, SOOT, FIRE, 4.0, i, 0.24, (6, 34 - lift))
    rng = np.random.default_rng(4)
    sparks = [((k + rng.uniform(-0.4, 0.4)) / 20 * math.tau, rng.uniform(0.82, 1.10), rng.uniform(5, 10), rng.integers(0, 5)) for k in range(20)]

    def streaks(canvas):
        if i > 6:
            return
        out = (0.62, 0.86, 1.00, 1.08, 1.13, 1.16, 1.18)[i]
        long = (90, 84, 62, 44, 30, 20, 13)[i]
        for a, far, wide, pick in sparks:
            d = 148 * out * far
            color = ramp(np.float32(1.1 - 0.11 * i), FIRE)
            dab(canvas, 440 + math.cos(a) * d * 2, 440 + math.sin(a) * d * 2 + i * i * 1.5, a, wide, long * far, color, 1.0, pick)

    solid = (1, 1, 1, 1, 1, 1, 1, 0.99, 0.97, 0.94, 0.90, 0.85, 0.78, 0.68)[i]
    loose = frayed(rgb, mask, 2, (0, 20, 40, 50, 60, 70, 80, 90, 100, 100, 100, 90, 80, 60)[i], 6.0, 22, 1.2, 0.7, i)
    return finish(rgb, mask, 2, (34, 18, 9), solid, i, under=(streaks, loose), feather=1.2)


def dust(i):
    """Dry earth kicked up and out."""
    t = i / 7
    grown = (0.46, 0.70, 0.87, 0.99, 1.08, 1.15, 1.20, 1.24)[i]
    holes = (0, 0, 0.08, 0.20, 0.31, 0.41, 0.50, 0.57)[i]
    small = (1, 1, 1, 0.96, 0.87, 0.75, 0.61, 0.46)[i]
    state = []
    for p in _puffs(11, 31, (1.0, 0.36), 0.26, 5):
        far = abs(float(p.way[0]))
        g = grown * (1 - 0.2 * p.late * (1 - t))
        c = (p.way[0] * 37 * g, p.way[1] * 36 * g + 9 - 9 * t, p.way[2] * 14 * g)
        r = 15 * p.size * (0.56 + 0.44 * min(1, grown)) * (1.18 - 0.30 * far) * small ** (0.5 + 1.8 * p.late + 0.6 * (1 - far))
        state.append((p, c, r, 30 * i, 0, np.clip(holes * (1.15 - 0.2 * far) - 0.06 * p.late, 0, 1)))
    rgb, mask = smoke_shot(state, (160, 130), 4, SAND, None, 1.8, i, 0.20, (3, 22), 0.22)
    loose = frayed(rgb, mask, 4, (26, 34, 40, 44, 44, 40, 34, 24)[i], 3.6, 11, 1.25, 0.6, i)
    return finish(rgb, mask, 4, (30, 16, 9), (0.90, 0.90, 0.89, 0.87, 0.83, 0.77, 0.69, 0.57)[i], i, under=loose, feather=1.3)


def smoke(i):
    """A plume rolling upwards."""
    t = i / 9
    holes = (0, 0, 0, 0.07, 0.17, 0.26, 0.35, 0.43, 0.50, 0.57)[i]
    small = (1, 1, 1, 1, 0.97, 0.90, 0.81, 0.70, 0.57, 0.43)[i]
    state = []
    for p in _puffs(11, 37, (0.92, 1.0), 0.0, 6):
        g = 0.50 + 0.56 * rise(-0.1, 0.8, t)
        climb = 24 - 50 * (t ** 0.8) - 14 * p.late * t
        c = (p.way[0] * 30 * g + 5 * math.sin(t * 4 + p.late * 6), p.way[1] * 30 * g + climb, p.way[2] * 18 * g)
        r = 20 * p.size * (0.62 + 0.42 * rise(-0.1, 0.7, t)) * small ** (0.45 + 1.7 * p.late)
        state.append((p, c, r, 22 * i, 0, np.clip(holes * (1.15 - 0.2 * p.late), 0, 1)))
    rgb, mask = smoke_shot(state, (180, 200), 4, HAZE, None, 2.2, i, 0.25, (6, 46 - 52 * t), 0.28)
    loose = frayed(rgb, mask, 4, (26, 32, 38, 44, 48, 48, 44, 40, 34, 26)[i], 4.6, 14, 1.25, 0.6, i)
    return finish(rgb, mask, 4, (34, 18, 10), (0.80, 0.86, 0.88, 0.87, 0.84, 0.79, 0.72, 0.64, 0.54, 0.42)[i], i, under=loose, feather=1.6)


# -- the impact star ---------------------------------------------------------------

def hit(i):
    """DISHYUM: a jagged star that bursts open and flies apart."""
    zoom, n = 4, 12
    S = 236 * zoom
    rng = np.random.default_rng(8)
    ang = (np.arange(n) + rng.uniform(-0.27, 0.27, n)) / n * math.tau
    long = np.where(np.arange(n) % 2, rng.uniform(0.58, 0.76, n), rng.uniform(0.86, 1.06, n))
    dent = rng.uniform(0.34, 0.44, n)
    reach = (66, 78, 82, 85, 87)[i] * zoom
    fat = (1.0, 1.0, 0.94, 0.80, 0.62)[i]
    hole = (0.0, 0.0, 0.42, 0.70, 0.86)[i]

    def star(size, turn=0.0, off=(0, 0), thin=1.0):
        pts = []
        for k in range(n):
            a, b = ang[k] + turn, (ang[k] + (ang[(k + 1) % n] - ang[k]) % math.tau / 2) + turn
            pts.append((S / 2 + off[0] + math.cos(a) * long[k] * size, S / 2 + off[1] + math.sin(a) * long[k] * size))
            pts.append((S / 2 + off[0] + math.cos(b) * dent[k] * size * thin, S / 2 + off[1] + math.sin(b) * dent[k] * size * thin))
        return pts

    img = pygame.Surface((S, S), pygame.SRCALPHA)
    coats = (((66, 24, 92), 1.10, (3, 5), 1.10), ((214, 34, 96), 1.02, (0, 0), 1.06), ((250, 104, 24), 0.90, (0, 0), 1.0),
             ((255, 190, 40), 0.72, (-2, -3), 1.0), ((255, 246, 206), (0.60, 0.50, 0.40, 0, 0)[i], (-3, -4), 1.0))
    for color, size, off, thin in coats:
        if size:
            pygame.draw.polygon(img, color, star(reach * size, 0, (off[0] * zoom, off[1] * zoom), thin * fat))
    if hole:
        pygame.draw.polygon(img, (0, 0, 0, 0), star(reach * hole, 0.10, (0, 0), 1.5))
    rgb, mask = oil.to_arrays(img)
    mask = (mask > 0.5).astype(np.float32)

    def flecks(canvas):
        r = np.random.default_rng(3)
        for k in range(15):
            a = r.uniform(0, math.tau)
            d = reach * r.uniform(0.85, 1.12) * (0.75, 0.95, 1.02, 1.06, 1.08)[i]
            color = ((1.0, 0.93, 0.62), (1.0, 0.62, 0.12), (0.88, 0.20, 0.42))[k % 3]
            dab(canvas, S / 2 + math.cos(a) * d, S / 2 + math.sin(a) * d, a, r.uniform(9, 16) * fat, (74, 84, 64, 46, 30)[i], color, 1.0, k)

    return finish(rgb, mask, zoom, (26, 14, 8), (1, 1, 1, 0.96, 0.85)[i], i, under=flecks, accent=0.0, fuss=0.07)


# -- a flame that loops --------------------------------------------------------------

def fire(i):
    """Three tongues that share a bed. The noise climbs a whole number of cells, so frame 8 is frame 0."""
    zoom, W, H = 5, 92, 100
    t = i / 8
    Y, X = np.mgrid[0:H * zoom, 0:W * zoom].astype(np.float32)
    x, y = (X + 0.5) / zoom - W / 2, H / 2 - (Y + 0.5) / zoom       # pixels, y up from the anchor
    flow = lambda k, cells, seed: noise3(np.stack([x / k + 8, y / k - t * cells + 40, np.full_like(x, 0.5)], -1), seed, (32, cells, 4))
    lick = flow(10.0, 4, 2) * 0.62 + flow(5.5, 8, 3) * 0.38
    bed = 1 - np.hypot(x / 24, (y + 19) / 11) + (lick - 0.52) * 0.3
    parts = [bed * 0.85]
    for at, tall, wide, beat in ((-1, 63, 16.5, 0.0), (-14, 41, 11.0, 0.37), (13, 46, 11.5, 0.68)):
        tall = tall * (1 + 0.10 * math.sin((t + beat) * math.tau))
        up = (y + 30) / tall
        lean = (flow(19.0, 4, 5 + int(beat * 10)) - 0.5) * 20 * np.clip(up, 0, 1.3) + 2.5 * math.sin((t + beat) * math.tau) * up
        shape = np.interp(up, (-0.10, 0.0, 0.06, 0.15, 0.30, 0.5, 0.75, 1.0, 1.15, 1.3), (-1.0, 0.25, 0.66, 0.92, 1.0, 0.80, 0.46, 0.05, -0.5, -1.6))
        parts.append(shape * wide / 16 - np.abs(x - at * (1 - 0.35 * up) + lean) / 16 + (lick - 0.52) * (0.20 + 0.85 * np.clip(up, 0, 1.3)))
    body = np.log(sum(np.exp(np.clip(b, -4, 4) * 9) for b in parts)) / 9 - 0.04       # tongues melt into each other
    mask = (body > 0).astype(np.float32)
    T = 0.30 + body * 1.02 - 0.16 * np.clip((y + 30) / 60, 0, 1)
    T = T * 0.25 + np.floor(T * 6 + 0.5) / 6 * 0.75
    rgb = ramp(T, FIRE) * mask[..., None]
    return finish(rgb, mask, zoom, (24, 13, 7), 0.97, i, fuss=0.09, relief=0.3)


# -- things ---------------------------------------------------------------------------

HUSK = ((0.44, 0.25, 0.15), (0.72, 0.47, 0.24), (0.96, 0.74, 0.42))         # dark, middle, pale
SHELL = ((0.33, 0.19, 0.10), (0.54, 0.34, 0.17), (0.76, 0.54, 0.29))        # the Husk Boys' helmets, as in bake/foes.py
STRAW, FLESH, RIM = (0.90, 0.68, 0.38), (0.97, 0.94, 0.86), (0.95, 0.86, 0.66)
WOOD, WOOD_OLD = (0.74, 0.50, 0.29), (0.50, 0.32, 0.22)
BRICK, CREAM = (0.70, 0.30, 0.24), (0.84, 0.78, 0.66)
MANGO, LIME, RUBY = (0.99, 0.66, 0.10), (0.48, 0.66, 0.16), (0.86, 0.16, 0.16)
CLAY = (0.80, 0.38, 0.20)


def fibres(dark, mid, pale, eyes=()):
    """Hairy husk: streaks running from pole to pole, and a coconut's three eyes if their directions are given."""
    dark, mid, pale = (np.array(c, np.float32) for c in (dark, mid, pale))

    def tex(p):
        n = p / np.maximum(np.linalg.norm(p, axis=1, keepdims=True), 1e-5)
        a = np.arctan2(n[:, 1], n[:, 0])
        v = np.sin(a * 13 + 2.0 * np.sin(n[:, 2] * 6)) + 0.8 * np.sin(a * 23 + n[:, 2] * 9)
        out = np.where((v > 0.70)[:, None], pale, np.where((v < -0.60)[:, None], dark, mid))
        for e in eyes:
            out = np.where((n @ e > 0.955)[:, None], np.array((0.12, 0.06, 0.12), np.float32), out)
        return out
    return tex


def stripes(a, b, size, axis=0):
    a, b = np.array(a, np.float32), np.array(b, np.float32)
    return lambda p: np.where((np.floor(p[:, axis] / size + 0.5).astype(int) & 1)[:, None] == 0, a, b)


def hairs(m, r, n, color, low=-1.0, high=1.0, shape=(1, 1, 1), seed=1):
    """Stray hairs so the outline is fuzzy, between two heights (in radii)."""
    rng = np.random.default_rng(seed)
    for k in range(n):
        z = low + (high - low) * (k + 0.5) / n
        a, w = k * 2.39996, math.sqrt(max(0.0, 1 - z * z))
        d = vec(math.cos(a) * w, math.sin(a) * w, z) * vec(*shape) * r
        side = vec(-math.sin(a), math.cos(a), rng.uniform(-0.6, 0.6)) * r * rng.uniform(-0.20, 0.20)
        m.limb(d * 0.96, d * rng.uniform(1.10, 1.22) + side, r * 0.034, r * 0.012, color, k=r * 0.03, spec=0)


def tuft(m, r, foot, n=9, tall=1.42, color=STRAW):
    for k in range(n):
        a = k * 2.4
        lean = 0.22 + 0.32 * (k % 3) / 2
        m.limb((math.cos(a) * r * 0.14, math.sin(a) * r * 0.14, r * foot),
               (math.cos(a) * r * lean, math.sin(a) * r * lean, r * (tall - 0.12 * (k % 2))), r * 0.10, r * 0.03, color, k=r * 0.06, spec=0)


def coconut_model(r, fuzz=16):
    """Whole and hairy, a tuft at one end and three eyes at the other, middle at the origin."""
    m, shape = Model(), (0.94, 0.90, 1.06)
    m.blob((0, 0, 0), tuple(c * r for c in shape), None, fibres(*HUSK, eyes=[rz(120 * k) @ ry(150) @ vec(0, 0, 1) for k in range(3)]), spec=0.05)
    hairs(m, r, fuzz, HUSK[2], -0.55, 0.8, shape)
    tuft(m, r, 0.93)
    return m


def half_model(r):
    """Half a coconut, open side up +z: husk, dark shell, thick white flesh."""
    husk = fibres(*HUSK)

    def layers(p):
        d = np.linalg.norm(p, axis=1)[:, None] / r
        wob = (noise3(p / r * 4 + 16, 9)[:, None] - 0.5) * 0.06
        rind = np.where(d + wob > 0.95, husk(p), np.array((0.30, 0.15, 0.11), np.float32))
        return np.where(d + wob > 0.86, rind, np.array(FLESH, np.float32)).astype(np.float32)

    m = Model()
    m.blob((0, 0, 0), r, None, layers, spec=0.12)
    m.box((0, 0, r * 1.05), (r * 1.3, r * 1.3, r * 0.90), None, cut=True)
    for k, size in enumerate((0.20, 0.13, 0.24, 0.12, 0.17)):          # the crack is not a clean one
        a = k / 5 * math.tau + 0.4 * (k % 2)
        m.blob((math.cos(a) * r * 1.0, math.sin(a) * r * 1.0, r * 0.22), r * size, cut=True)
    m.blob((0, 0, r * 0.12), (r * 0.62, r * 0.62, r * 0.60), cut=True)
    hairs(m, r, 12, HUSK[2], -0.9, -0.05)
    return m


def shell_model(r):
    """A Husk Boy's helmet: half a hairy shell, dome up, a pale rim and a tuft on top."""
    husk = fibres(*SHELL)

    def layers(p):
        d = np.linalg.norm(p, axis=1)[:, None] / r
        return np.where(d > 0.90, husk(p), np.array((0.86, 0.72, 0.52), np.float32)).astype(np.float32)

    m = Model()
    m.blob((0, 0, 0), r, None, layers, spec=0.08)
    m.box((0, 0, -r), (r * 1.4, r * 1.4, r * 0.88), None, cut=True)
    m.blob((0, 0, -r * 0.08), r * 0.82, cut=True)
    m.ring((0, 0, -r * 0.11), r * 0.95, r * 0.07, None, RIM)
    hairs(m, r, 14, SHELL[2], 0.05, 0.85)
    tuft(m, r, 0.90, 9, 1.46, (0.80, 0.60, 0.33))
    return m


def mango_model(r):
    m = Model()

    def skin(p):
        t = np.clip(p[:, 0] / r * 0.6 + 0.45, 0, 1)
        return ramp(t, ((0, (0.60, 0.68, 0.14)), (0.35, (1.0, 0.76, 0.12)), (1, (0.98, 0.40, 0.12))))

    m.blob((0, 0, 0), (r * 1.18, r * 0.84, r * 0.82), None, skin, spec=0.35)
    m.blob((-r * 0.55, 0, r * 0.14), (r * 0.62, r * 0.66, r * 0.62), None, (0.80, 0.74, 0.14), k=r * 0.4, spec=0.35)
    m.limb((-r * 1.05, 0, r * 0.30), (-r * 1.32, 0, r * 0.52), r * 0.09, r * 0.07, (0.34, 0.20, 0.12))
    m.blob((-r * 1.30, r * 0.32, r * 0.55), (r * 0.40, r * 0.18, r * 0.06), rz(-50), LIME, k=0)
    return m


def banana_model(r, fingers=3):
    """A small hand of bananas, middle near the origin."""
    m = Model()
    for f in range(fingers):
        tip = (f - (fingers - 1) / 2)
        pts = []
        for s in np.linspace(-1, 1, 6):
            a = s * 1.05
            pts.append(vec(math.sin(a) * r * 1.05, tip * r * (0.50 + 0.16 * s), r * 0.80 - math.cos(a) * r * 1.20 + abs(tip) * r * 0.12))
        for k in range(5):
            w = (0.20, 0.27, 0.29, 0.28, 0.22, 0.13)
            m.limb(pts[k], pts[k + 1], r * w[k], r * w[k + 1], (1.0, 0.83, 0.16), k=r * 0.06 if k else 0.0, spec=0.2)
        m.blob(pts[-1], r * 0.12, None, (0.26, 0.16, 0.10), k=0)
    m.blob((-r * 0.92, 0, r * 0.28), (r * 0.24, r * 0.60, r * 0.20), None, (0.52, 0.56, 0.16), k=r * 0.05)
    return m


IDLI_SPIN = (0.78, -0.62, 0.0)


def idli_model(r):
    """The steamed rice cake at the heart of the plot."""
    m = Model()

    def crumb(p):
        n = noise3(p / r * 7 + 16, 4)[:, None]
        return np.array((1.0, 0.97, 0.90), np.float32) * (0.90 + 0.12 * n)

    m.blob((0, 0, 0), (r, r, r * 0.46), None, crumb, spec=0.12)
    m.blob((0, 0, r * 0.12), (r * 0.70, r * 0.70, r * 0.42), None, crumb, k=r * 0.2, spec=0.12)
    dab_ = vec(r * 0.18, r * 0.10, r * 0.44)
    for R in (np.eye(3, dtype=np.float32), spun(IDLI_SPIN, 180)):       # a dab of chutney each side: half a turn looks the same
        m.blob(R @ dab_, (r * 0.36, r * 0.27, r * 0.14), R, (0.40, 0.62, 0.22), k=0.0)
    return m


def wheel(m, at, r, R=None):
    """A spoked cart wheel, axle along local y."""
    R = np.eye(3, dtype=np.float32) if R is None else R
    at = vec(*at)
    m.ring(at, r, r * 0.13, R @ rx(90), (0.24, 0.17, 0.24))
    for k in range(4):
        d = R @ ry(45 * k + 12) @ vec(r, 0, 0)
        m.limb(at - d, at + d, r * 0.07, r * 0.07, (0.80, 0.34, 0.16), k=0)
    m.rod(at - R @ vec(0, r * 0.22, 0), at + R @ vec(0, r * 0.22, 0), r * 0.24, (0.86, 0.62, 0.20))


def heap(m, x, y, z, wide, deep, r, color, layers=3, seed=0):
    """A greengrocer's pyramid."""
    rng = np.random.default_rng(seed)
    c = np.array(color)
    for k in range(layers):
        nx, ny = max(1, round(wide / r / 2) - k), max(1, round(deep / r / 2) - k)
        for a in range(nx):
            for b in range(ny):
                p = (x + (a - (nx - 1) / 2) * r * 2 + rng.uniform(-0.1, 0.1) * r, y + (b - (ny - 1) / 2) * r * 2, z + r * (0.8 + 1.45 * k))
                m.blob(p, r * rng.uniform(0.98, 1.12), None, tuple(np.clip(c * rng.uniform(0.85, 1.1), 0, 1)), k=0, spec=0.35)


def cart():
    m = Model()
    for x in (-0.66, 0.66):
        m.limb((x, -0.52, 0.31), (x, 0.52, 0.31), 0.035, 0.035, WOOD_OLD)
        for y in (-0.52, 0.52):
            wheel(m, (x, y, 0.31), 0.29)
    m.box((0, 0, 0.66), (1.00, 0.56, 0.05), None, WOOD, round=0.015)
    paint = stripes((0.16, 0.50, 0.54), (0.24, 0.62, 0.62), 0.25)
    m.box((0, 0.57, 0.76), (1.02, 0.035, 0.13), None, paint, round=0.015)
    m.box((0, -0.57, 0.76), (1.02, 0.035, 0.13), None, paint, round=0.015)
    m.box((1.01, 0, 0.76), (0.035, 0.58, 0.13), None, (0.86, 0.30, 0.16), round=0.015)
    m.box((0, 0.60, 0.84), (1.03, 0.02, 0.030), None, (0.95, 0.80, 0.40), round=0.01)
    heap(m, 0.62, 0.02, 0.74, 0.62, 1.00, 0.105, RUBY, 3, 1)
    heap(m, 0.00, 0.02, 0.74, 0.62, 1.00, 0.105, MANGO, 3, 2)
    heap(m, -0.62, 0.02, 0.74, 0.60, 1.00, 0.105, LIME, 3, 3)
    for x, y in ((-0.95, -0.50), (0.95, -0.50), (-0.95, 0.50), (0.95, 0.50)):
        m.limb((x, y, 0.70), (x, y, 1.76), 0.028, 0.028, WOOD_OLD)
    tilt = rx(-7) @ ry(3)
    cloth = stripes(CREAM, BRICK, 0.27)
    m.box((0, 0, 1.80), (1.12, 0.66, 0.030), tilt, cloth, round=0.02)
    m.blob((0, 0, 1.80), (0.9, 0.5, 0.09), tilt, cloth, k=0.05)
    for k in range(9):                                       # scalloped hem on the two sides we see
        x = -1.0 + 0.25 * k
        c = CREAM if round(x / 0.27) % 2 == 0 else BRICK
        m.blob(vec(0, 0, 1.80) + tilt @ vec(x, 0.665, -0.07), (0.125, 0.022, 0.10), tilt, c, k=0)
    for k in range(5):
        m.blob(vec(0, 0, 1.80) + tilt @ vec(1.12, -0.52 + 0.26 * k, -0.07), (0.022, 0.13, 0.10), tilt, CREAM if k % 2 else BRICK, k=0)
    for x in (-0.55, 0.45):                                  # bananas hung from the front
        for k in range(4):
            a = (k - 1.5)
            m.limb((x + a * 0.04, 0.58, 1.62), (x + a * 0.13, 0.68, 1.46), 0.045, 0.055, (0.98, 0.80, 0.16), k=0)
            m.limb((x + a * 0.13, 0.68, 1.46), (x + a * 0.11, 0.66, 1.30), 0.055, 0.030, (0.98, 0.80, 0.16), k=0.02)
        m.limb((x, 0.58, 1.74), (x, 0.58, 1.60), 0.035, 0.05, (0.44, 0.46, 0.16))
    m.limb((-1.02, -0.40, 0.72), (-1.34, -0.40, 0.92), 0.028, 0.028, WOOD_OLD)
    m.limb((-1.02, 0.40, 0.72), (-1.34, 0.40, 0.92), 0.028, 0.028, WOOD_OLD)
    m.limb((-1.34, -0.44, 0.92), (-1.34, 0.44, 0.92), 0.032, 0.032, WOOD)
    return m


def cart_broken():
    """The same cart after an argument with an autorickshaw. Same footprint, same origin."""
    m = Model()
    m.box((-0.48, 0.02, 0.16), (0.52, 0.55, 0.045), rx(5) @ ry(-13), WOOD, round=0.015)
    m.box((0.50, -0.04, 0.17), (0.50, 0.55, 0.045), rz(9) @ rx(-7) @ ry(15), WOOD, round=0.015)
    paint = stripes((0.16, 0.50, 0.54), (0.24, 0.62, 0.62), 0.25)
    m.box((-0.42, 0.72, 0.07), (0.62, 0.13, 0.03), rz(-9), paint, round=0.015)
    m.box((0.82, 0.66, 0.08), (0.40, 0.12, 0.03), rz(28) @ rx(8), paint, round=0.015)
    m.box((1.12, -0.10, 0.12), (0.035, 0.42, 0.12), rz(-20) @ ry(50), (0.86, 0.30, 0.16), round=0.015)
    wheel(m, (0.98, 0.36, 0.09), 0.28, rx(84))
    wheel(m, (-1.02, 0.50, 0.24), 0.28, rz(24) @ rx(38))
    wheel(m, (-0.86, -0.62, 0.10), 0.28, rx(80))
    wheel(m, (0.52, -0.78, 0.24), 0.28, rz(-30) @ rx(-42))
    cloth = stripes(CREAM, BRICK, 0.20)
    for x, y, z, a, b, turn in ((-0.20, -0.16, 0.34, 0.50, 0.36, 20), (0.22, -0.22, 0.38, 0.46, 0.34, -25), (0.02, 0.10, 0.31, 0.44, 0.24, 60),
                                (-0.52, -0.02, 0.28, 0.34, 0.28, -10), (0.46, 0.10, 0.27, 0.30, 0.22, 35)):
        m.blob((x, y, z), (a, b, 0.10), rz(turn) @ rx(9), cloth, k=0.05)
    for a, b in (((-1.10, 0.10, 0.06), (-0.10, 0.52, 0.42)), ((0.30, 0.44, 0.05), (1.22, 0.16, 0.36)), ((-0.30, -0.80, 0.05), (0.62, -0.50, 0.30))):
        m.limb(a, b, 0.030, 0.026, WOOD_OLD, k=0)
    rng = np.random.default_rng(6)
    for k in range(38):
        a, d = rng.uniform(0, math.tau), rng.uniform(0.55, 1.18)
        c = (RUBY, MANGO, LIME, MANGO)[k % 4]
        m.blob((math.cos(a) * d * 1.12, math.sin(a) * d * 0.90, 0.095), 0.10, None, tuple(np.clip(np.array(c) * rng.uniform(0.85, 1.1), 0, 1)), k=0, spec=0.35)
    for x, y, a in ((0.20, 0.86, 10), (-0.75, 0.94, -40)):
        m.merge(banana_model(0.17), (x, y, 0.10), rz(a) @ rx(80))
    return m


def crate():
    """A slatted crate, coconuts to the brim."""
    m = Model()
    s, h = 0.44, 0.62
    m.box((0, 0, 0.28), (s - 0.05, s - 0.05, 0.27), None, (0.20, 0.13, 0.17), round=0.01)
    for k in range(3):
        z = 0.11 + k * 0.205
        tone = (0.84, 0.62, 0.38) if k % 2 else (0.76, 0.53, 0.31)
        m.box((0, s, z), (s + 0.03, 0.025, 0.080), ry((-1.5, 1, -0.5)[k]), tone, round=0.01)
        m.box((s, 0, z), (0.025, s + 0.03, 0.080), rx((1, -1.5, 1)[k]), tone, round=0.01)
        m.box((0, -s, z), (s + 0.03, 0.025, 0.080), None, WOOD, round=0.01)
        m.box((-s, 0, z), (0.025, s + 0.03, 0.080), None, WOOD, round=0.01)
    for x, y in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        m.box((x * (s + 0.01), y * (s + 0.01), h / 2 + 0.01), (0.055, 0.055, h / 2 + 0.02), None, (0.66, 0.43, 0.25), round=0.012)
    rng = np.random.default_rng(2)
    for x, y, z in ((0.22, 0.22, 0.62), (0.22, -0.22, 0.62), (-0.22, 0.22, 0.62), (-0.22, -0.22, 0.62), (0.02, 0.03, 0.86)):
        m.merge(coconut_model(0.205, 0), (x, y, z), rz(rng.uniform(0, 360)) @ rx(rng.uniform(20, 160)))
    return m


def pot(m, at, r, color=CLAY, band=None, rot=None):
    """A round water pot; at is the point it stands on."""
    one = Model()

    def clay(p):
        c = np.tile(np.array(color, np.float32), (len(p), 1))
        if band is not None:
            z = p[:, 2] / r
            c[(z > 0.16) & (z < 0.42)] = band
        return c

    one.blob((0, 0, r * 0.86), (r, r, r * 0.88), None, clay, spec=0.25)
    one.tube((0, 0, r * 1.55), (0, 0, r * 1.98), r * 0.44, r * 0.52, color=color, k=r * 0.14)
    one.ring((0, 0, r * 1.98), r * 0.56, r * 0.12, None, tuple(min(1, c * 1.12) for c in color), k=r * 0.05)
    one.rod((0, 0, r * 1.94), (0, 0, r * 2.03), r * 0.46, (0.20, 0.09, 0.15))
    m.merge(one, at, rot)


def pots():
    m = Model()
    white = (0.95, 0.86, 0.68)
    pot(m, (-0.34, -0.26, 0), 0.31, (0.70, 0.31, 0.18))
    pot(m, (0.34, -0.26, 0), 0.32, CLAY, white)
    pot(m, (-0.30, 0.32, 0), 0.32, (0.84, 0.42, 0.22), white)
    pot(m, (0.36, 0.36, 0), 0.27, (0.66, 0.28, 0.18))
    pot(m, (-0.02, -0.18, 0.58), 0.27, (0.86, 0.45, 0.24))
    pot(m, (0.03, -0.15, 1.08), 0.19, (0.76, 0.34, 0.20), white, rx(-6) @ ry(5))
    pot(m, (0.02, 0.68, 0.12), 0.16, (0.88, 0.48, 0.26), None, rx(-72) @ ry(8))
    return m


def _loose(make, r, axis, step, rest=1.0):
    """Frame builder for a thing that turns about its middle, at the height where it lies on the ground."""
    return lambda i: Model().merge(make(r), (0, 0, r * rest), spun(axis, step * i))


EYE = vec(0.495, 0.857, 0.139)                                # from a brawl prop towards the camera
OPEN = spun((-0.866, 0.5, 0), 58)                             # leans an open half round to face it

THINGS = {                                                   # (sheet, animation): (model for frame i, brush)
    ("props", "coconut"): (_loose(lambda r: coconut_model(r, 8), 0.21, (0.8, -0.5, 0.25), 45), dict(zoom=5, strokes=(10, 6, 4))),
    ("props", "mango"): (_loose(mango_model, 0.18, (0.3, 0.5, 0.8), 90), dict(zoom=5, strokes=(10, 6, 4))),
    ("props", "banana"): (_loose(banana_model, 0.26, (0.4, 0.3, 0.85), 90), dict(zoom=5, strokes=(9, 6, 4))),
    ("props", "idli"): (_loose(idli_model, 0.21, IDLI_SPIN, 45), dict(zoom=5, strokes=(10, 6, 4))),
    ("props", "cart"): (lambda i: cart(), dict(zoom=4, strokes=(13, 7, 4), ink=0.5)),
    ("props", "cart_broken"): (lambda i: cart_broken(), dict(zoom=4, strokes=(13, 7, 4), ink=0.5)),
    ("props", "crate"): (lambda i: crate(), dict(zoom=4, strokes=(13, 7, 4), ink=0.5)),
    ("props", "pots"): (lambda i: pots(), dict(zoom=4, strokes=(13, 7, 4), ink=0.5)),
    ("brawl_props", "coconut"): (lambda i: coconut_model(0.165, 34).turned(spun((0.75, 0.5, 0.35), 45 * i)),
                                 dict(zoom=4, strokes=(13, 7, 4))),
    ("brawl_props", "half"): (lambda i: half_model(0.18).turned(spun(EYE, 90 * i) @ OPEN), dict(zoom=4, strokes=(13, 7, 4))),
    ("brawl_props", "shell"): (lambda i: shell_model(0.18).turned(spun(EYE, 90 * i) @ spun((-0.866, 0.5, 0), -18)), dict(zoom=4, strokes=(13, 7, 4))),
}
EFFECTS = dict(boom=boom, dust=dust, smoke=smoke, hit=hit, fire=fire)


def frame(job):
    """Paint one frame: (sheet, animation, number) -> a cell."""
    name, anim, i = job
    if name == "fx":
        return EFFECTS[anim](i)
    make, look = THINGS[name, anim]
    camera = "brawl" if name == "brawl_props" else "person"
    return sheet._pack8(*sheet.shoot(make(i), camera, look=dict(accent=0.008, fuss=0.08, **look), seed=i * 7))


def main(wanted=(), workers=3):
    names = ("props", "fx", "brawl_props")
    todo = [(n, a) for n in names for a in SHEETS[n].anims if not wanted or n in wanted or f"{n}:{a}" in wanted]
    jobs = [(n, a, i) for n, a in todo for i in range(SHEETS[n].anims[a].frames)]
    with ProcessPoolExecutor(workers) as ex:
        done = {}
        for (n, a, i), cell in zip(jobs, ex.map(frame, jobs)):
            row = done.setdefault((n, a), [])
            row.append(cell)
            if len(row) == SHEETS[n].anims[a].frames:
                os.makedirs(os.path.join(sheet.CACHE, n), exist_ok=True)
                with open(os.path.join(sheet.CACHE, n, a + ".pkl"), "wb") as f:
                    pickle.dump([row], f)
    for n in {n for n, _ in todo}:
        if all(os.path.exists(os.path.join(sheet.CACHE, n, a + ".pkl")) for a in SHEETS[n].anims):
            sheet.write(n)


if __name__ == "__main__":
    main(sys.argv[1:])
