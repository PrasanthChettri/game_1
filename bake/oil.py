"""Turns flat renders into oil paintings by laying down real brush strokes (bake time only).

shade()  lights a Shot the way a Chennai cinema-banner painter would: hot key,
         cold violet/teal shadows, no black.
paint()  repaints any image with layered, bristled strokes and paint relief.
"""
from __future__ import annotations

import functools
import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np
import pygame

ANGLES = 24
VARIANTS = 5


def to_surface(rgb, alpha=None):
    """(h,w,3) floats 0..1, optional (h,w) alpha -> a pygame Surface with alpha."""
    h, w = rgb.shape[:2]
    a = np.ones((h, w), np.float32) if alpha is None else alpha
    data = np.dstack([np.clip(rgb, 0, 1), np.clip(a, 0, 1)])
    return pygame.image.frombuffer((data * 255 + 0.5).astype(np.uint8).tobytes(), (w, h), "RGBA").copy()


def to_arrays(surface):
    w, h = surface.get_size()
    raw = np.frombuffer(pygame.image.tobytes(surface, "RGBA"), np.uint8).reshape(h, w, 4)
    return raw[..., :3].astype(np.float32) / 255, raw[..., 3].astype(np.float32) / 255


def save(path, rgb, alpha=None):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    pygame.image.save(to_surface(rgb, alpha), path)


def blur(img, sigma):
    """Separable gaussian; works on (h,w) and (h,w,c)."""
    if sigma <= 0.3:
        return img
    r = max(1, int(sigma * 2.5))
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-x * x / (2 * sigma * sigma))
    k /= k.sum()
    out = img
    for axis in (0, 1):
        pad = [(0, 0)] * img.ndim
        pad[axis] = (r, r)
        padded = np.pad(out, pad, mode="edge")
        acc = np.zeros_like(out)
        n = out.shape[axis]
        for i, kv in enumerate(k):
            acc += kv * np.take(padded, range(i, i + n), axis=axis) if axis else kv * padded[i:i + n]
        out = acc
    return out


def noise(shape, cell, seed=0):
    """Smooth 0..1 value noise with blobs about `cell` pixels wide."""
    h, w = shape
    rng = np.random.default_rng(seed)
    gh, gw = int(h / cell) + 3, int(w / cell) + 3
    g = rng.random((gh, gw)).astype(np.float32)
    y, x = np.arange(h) / cell, np.arange(w) / cell
    yi, xi = y.astype(int), x.astype(int)
    fy, fx = (y - yi)[:, None], (x - xi)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a, b = g[yi][:, xi], g[yi][:, xi + 1]
    c, d = g[yi + 1][:, xi], g[yi + 1][:, xi + 1]
    return ((a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy).astype(np.float32)


def shade(shot, key=(1.30, 1.08, 0.74), shadow=(0.46, 0.50, 0.74), bounce=(0.75, 0.34, 0.26),
          rim=(1.0, 0.58, 0.24), rim_power=1.0, bands=3, ink=0.6, seed=0):
    """Light a Shot. Returns (h,w,3) floats."""
    h, w = shot.alpha.shape
    if not (shot.alpha > 0).any():
        return np.zeros((h, w, 3), np.float32)
    wob = (noise((h, w), 11, seed) - 0.5) * 0.18
    lit = np.clip(shot.lit * 1.15 + wob * (shot.lit > 0.02), 0, 1)
    if bands:                                      # paint planes, not smooth gradients
        step = np.floor(lit * bands + 0.5) / bands
        lit = lit * 0.3 + step * 0.7
    lit = lit[..., None]
    ao = (0.5 + 0.5 * shot.ao)[..., None]
    up = np.clip(shot.normal[..., 1:2], 0, 1)
    under = np.clip(-shot.normal[..., 1:2], 0, 1)
    side = np.clip(shot.normal[..., 0:1], 0, 1)
    base = np.clip(shot.albedo, 0.045, 1)
    grey = base.mean(axis=2, keepdims=True)
    cold = (base * 0.85 + grey * 0.15) * np.array(shadow, np.float32) * (0.85 + 0.5 * up)
    cold = cold + np.array((0.010, 0.030, 0.045), np.float32)
    cold = cold + base * np.array(bounce, np.float32) * under * 0.45
    cold = cold + (0.03 + 0.20 * grey) * np.array((0.05, 0.42, 0.46), np.float32) * side      # teal air on the far side
    hot = base * np.array(key, np.float32) + np.array((0.035, 0.018, 0.0), np.float32)
    rgb = (cold * (1 - lit) + hot * lit) * ao
    rgb = rgb + np.array(rim, np.float32) * (shot.rim * rim_power)[..., None] * (0.22 + 0.78 * base)
    rgb = rgb + shot.spec[..., None] * np.array((1.0, 0.95, 0.8), np.float32)
    e = shot.emit[..., None]
    rgb = rgb * (1 - e) + base * e
    if ink:
        back = shot.depth[shot.alpha > 0].max() + 0.5
        d = np.where(shot.alpha > 0, shot.depth, back)
        edge = np.zeros((h, w), np.float32)
        for ax in (0, 1):
            edge = np.maximum(edge, np.abs(d - np.roll(d, 1, ax)))
            edge = np.maximum(edge, np.abs(d - np.roll(d, -1, ax)))
        line = blur(np.clip((edge - 0.05) / 0.10, 0, 1), 0.7)[..., None]
        rgb = rgb * (1 - ink * line) + np.array((0.10, 0.07, 0.17), np.float32) * ink * line
    return np.clip(rgb, 0, 1)


@functools.lru_cache(maxsize=None)
def _brush(width, length):
    """Bristled brush stamps: [variant][angle] -> (white stamp with alpha, relief stamp)."""
    rng = np.random.default_rng(width * 1000 + length)
    out = []
    for _ in range(VARIANTS):
        L, W = max(3, length), max(2, width)
        rows = rng.random(W).astype(np.float32)
        rows = 0.5 + 0.5 * rows
        starts, ends = rng.random(W) * 0.22, 1 - rng.random(W) * 0.35
        x = np.linspace(0, 1, L, dtype=np.float32)
        y = np.abs(np.linspace(-1, 1, W, dtype=np.float32))
        a = np.zeros((W, L), np.float32)
        for i in range(W):
            body = np.clip((x - starts[i]) * 14, 0, 1) * np.clip((ends[i] - x) * 10, 0, 1)
            grit = 0.88 + 0.12 * np.interp(x, np.linspace(0, 1, 9), rng.random(9))
            a[i] = body * grit * np.clip((1.10 - y[i]) * 6, 0, 1)
        rows = np.convolve(np.pad(rows, 1, mode="edge"), (0.25, 0.5, 0.25), "valid")
        relief = rows[:, None] * (0.75 + 0.25 * (1 - x))[None, :]
        white = to_surface(np.ones((W, L, 3), np.float32), a)
        bump = to_surface(np.repeat(relief[..., None], 3, 2), a)
        out.append([(pygame.transform.rotate(white, 360 * i / ANGLES), pygame.transform.rotate(bump, 360 * i / ANGLES))
                    for i in range(ANGLES)])
    return out


def _flow(lum, sigma, seed):
    """Direction (radians) strokes should follow: along edges, drifting where it is flat."""
    s = blur(lum, max(0.8, sigma * 0.4))
    gy, gx = np.gradient(s)
    jxx, jyy, jxy = blur(gx * gx, sigma), blur(gy * gy, sigma), blur(gx * gy, sigma)
    along = 0.5 * np.arctan2(2 * jxy, jxx - jyy) + math.pi / 2
    strength = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2)
    drift = noise(lum.shape, max(12, sigma * 9), seed + 7) * math.pi * 1.4 - 0.4
    keep = np.clip(strength * 9000, 0, 1)
    return np.where(keep > 0.25, along, drift)


def paint(rgb, alpha=None, strokes=(16, 8, 4), detail=None, seed=0, jitter=0.06, accent=0.05,
          relief=0.35, loose=1.0, aspect=2.4, keep=0.0, under=None, fuss=0.12):
    """Repaint an image with brush strokes.

    strokes   brush widths in pixels, broad to fine
    detail    optional (h,w) 0..1 map: where it is high, fine strokes always land
    jitter    per-stroke colour wobble;  accent  share of strokes in a wild colour
    relief    how much the paint ridges catch the light
    loose     how far strokes may spill over the silhouette (in brush widths)
    keep      0..1 (number or (h,w) map) of the original blended back, for faces and lettering
    fuss      how wrong a spot must be before a finer stroke fixes it (higher = looser painting)
    under     optional underpainting colour that shows through gaps (opaque images)
    Returns (rgb, alpha) as float arrays.
    """
    h, w = rgb.shape[:2]
    opaque = alpha is None
    mask = np.ones((h, w), np.float32) if opaque else alpha
    canvas = pygame.Surface((w, h), pygame.SRCALPHA)
    bumps = pygame.Surface((w, h), pygame.SRCALPHA)
    bumps.fill((128, 128, 128, 255))
    if opaque:
        fill = blur(rgb, strokes[0]) if under is None else np.broadcast_to(np.array(under, np.float32), rgb.shape)
        canvas.blit(to_surface(fill), (0, 0))
    rng = np.random.default_rng(seed)
    lum = (rgb * np.array((0.3, 0.59, 0.11), np.float32)).sum(axis=2)
    lum = np.where(mask > 0, lum, 0)
    for layer, width in enumerate(strokes):
        width = int(width)
        length = max(4, int(width * aspect))
        soft = max(0.6, width * 0.35)
        cover = blur(mask, soft)
        ref = blur(rgb * mask[..., None], soft) / np.maximum(cover, 1e-3)[..., None]
        flow = _flow(lum, max(1.5, width * 0.8), seed + layer)
        gap = max(1.5, width * (0.62 if layer == 0 else 0.7))
        gx, gy = np.meshgrid(np.arange(gap / 2, w, gap), np.arange(gap / 2, h, gap))
        pts = np.stack([gx.ravel(), gy.ravel()], 1) + (rng.random((gx.size, 2)) - 0.5) * gap * 1.3
        ix = np.clip(pts[:, 0].astype(int), 0, w - 1)
        iy = np.clip(pts[:, 1].astype(int), 0, h - 1)
        want = mask[iy, ix] > 0.5
        if layer:
            have, _ = to_arrays(canvas)
            err = np.abs(have - ref).sum(axis=2)
            err = blur(err, width * 0.5)
            need = err[iy, ix] > fuss
            if detail is not None:
                need |= detail[iy, ix] > rng.random(len(ix)) * 0.9 + 0.05
            want &= need
        ix, iy, pts = ix[want], iy[want], pts[want]
        order = rng.permutation(len(ix))
        ix, iy, pts = ix[order], iy[order], pts[order]
        n = len(ix)
        cols = ref[iy, ix] * (1 + (rng.random((n, 1)) - 0.5) * jitter * 3) + (rng.random((n, 3)) - 0.5) * jitter * 1.6
        if accent:
            wild = np.array([(0.10, 0.52, 0.55), (0.62, 0.14, 0.40), (0.95, 0.45, 0.12), (0.28, 0.22, 0.55)], np.float32)
            pick = rng.random(n) < accent * (1.0 if layer else 1.6)
            cols[pick] = cols[pick] * 0.55 + wild[rng.integers(0, len(wild), pick.sum())] * 0.45
        cols = (np.clip(cols, 0, 1) * 255).astype(np.uint8)
        ang = flow[iy, ix] + (rng.random(n) - 0.5) * (1.1 if layer == 0 else 0.6)
        slot = np.round(-ang / (2 * math.pi) * ANGLES).astype(int) % ANGLES
        variants = rng.integers(0, VARIANTS, n)
        brush = _brush(width, length)
        for (cx, cy), c, s, v in zip(pts, cols, slot, variants):
            stamp, bump = brush[v][s]
            tinted = stamp.copy()
            tinted.fill((int(c[0]), int(c[1]), int(c[2]), 255), special_flags=pygame.BLEND_RGBA_MULT)
            at = (cx - stamp.get_width() / 2, cy - stamp.get_height() / 2)
            canvas.blit(tinted, at)
            bumps.blit(bump, at)
    out, a = to_arrays(canvas)
    if not np.isscalar(keep):
        keep = keep[..., None]
    if np.any(keep):
        out = out * (1 - keep) + rgb * keep
    if relief:
        height = blur(to_arrays(bumps)[0][..., 0], max(0.7, strokes[-1] * 0.12))
        gy, gx = np.gradient(height)
        out = out * (1 + np.clip((gx * 0.7 + gy * 1.0) * -relief * 2.4, -0.28, 0.32))[..., None]
    if opaque:
        a = np.ones((h, w), np.float32)
    else:
        spill = np.clip(blur(mask, max(0.8, strokes[-1] * 0.45 * loose)) * 2.6 - 0.25, 0, 1)
        a = a * spill
    return np.clip(out, 0, 1), a


def shrink(rgb, alpha, factor):
    """Box-filter down by an integer factor without dark fringes."""
    h, w = alpha.shape
    h, w = h // factor * factor, w // factor * factor
    a = alpha[:h, :w].reshape(h // factor, factor, w // factor, factor)
    c = (rgb[:h, :w] * alpha[:h, :w, None]).reshape(h // factor, factor, w // factor, factor, 3)
    sa = a.mean(axis=(1, 3))
    return c.mean(axis=(1, 3)) / np.maximum(sa, 1e-3)[..., None], sa
