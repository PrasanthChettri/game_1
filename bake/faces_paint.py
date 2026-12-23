"""The portrait painter: light mapped to strong, non-local colour, then laid down in confident strokes.

    target = tint(relief, scheme, coats)      # (h,w,3): what the painter "sees"
    p = Canvas(w, h, seed); p.splash(...); p.cover(target, mask, flow, ...); p.hair(...)
    rgb, alpha = p.finish()
"""
from __future__ import annotations

import functools
import math

import numpy as np
import pygame

from bake import oil

TURNS = 40


def c3(*v):
    return np.array(v if len(v) > 1 else v[0], np.float32)


def ramp(x, stops):
    """Dark-to-light colour map; stops are evenly spaced colours or (position, colour) pairs."""
    if len(stops[0]) == 2:
        at, cols = zip(*stops)
    else:
        at, cols = np.linspace(0, 1, len(stops)), stops
    cols = np.asarray(cols, np.float32)
    return np.stack([np.interp(x, at, cols[:, i]) for i in range(3)], -1).astype(np.float32)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    t = t[..., None] if isinstance(t, np.ndarray) and t.ndim == 2 else t
    return a * (1 - t) + np.asarray(b, np.float32) * t


def lum(rgb):
    return rgb @ c3(0.30, 0.59, 0.11)


# -- brushes --------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def _stamps(width, length, variant, dry):
    """One bristled stroke at every angle: [(paint, relief)]."""
    rng = np.random.default_rng(width * 7919 + length * 31 + variant)
    L, W = max(4, length), max(2, width)
    x, y = np.linspace(0, 1, L, dtype=np.float32), np.linspace(-1, 1, W, dtype=np.float32)
    n = max(3, W // 3)
    hair = np.interp(np.linspace(0, n - 1, W), np.arange(n), rng.random(n)).astype(np.float32)
    fine = rng.random(W).astype(np.float32)
    tone = 0.88 + 0.12 * (0.75 * hair + 0.25 * fine)
    start = 0.10 * rng.random(W) + 0.05 * hair
    stop = 1 - (0.10 + 0.28 * dry) * (0.6 * (1 - hair) + 0.4 * rng.random(W))
    a = np.clip((x[None] - start[:, None]) * L / 2.0, 0, 1) * np.clip((stop[:, None] - x[None]) * L / 3.5, 0, 1)
    a *= np.clip((1.02 - np.abs(y))[:, None] * W / 2.4, 0, 1)
    worn = oil.noise((W, L), max(3, W * 0.22), variant + width)
    worn = 0.5 * worn + 0.5 * np.repeat(rng.random((W, 1)), L, 1)
    a *= np.clip(1 - dry * smooth(0.45, 0.95, worn * 0.55 + x[None] * 0.55) * 1.6, 0, 1)
    ridge = 0.40 + 0.36 * hair + 0.10 * fine
    ridge = ridge + 0.35 * smooth(0.72, 0.96, np.abs(y))                 # paint pushed out to the sides
    bump = np.clip(ridge[:, None] * (0.8 + 0.4 * smooth(0.8, 0.95, x))[None], 0, 1)
    paint = oil.to_surface(np.repeat((tone[:, None] * np.ones((1, L), np.float32))[..., None], 3, 2), a)
    relief = oil.to_surface(np.repeat(bump[..., None], 3, 2), a * 0.9)
    return [(pygame.transform.rotate(paint, 360 * i / TURNS), pygame.transform.rotate(relief, 360 * i / TURNS)) for i in range(TURNS)]


def flow_of(img, sigma, extra=None):
    """Angle (radians, x right, y down) along the edges and folds of a many-channel image, and how sure it is."""
    jxx = jyy = jxy = 0
    for ch in range(img.shape[2]):
        gy, gx = np.gradient(oil.blur(img[..., ch], max(0.8, sigma * 0.35)))
        jxx, jyy, jxy = jxx + gx * gx, jyy + gy * gy, jxy + gx * gy
    jxx, jyy, jxy = oil.blur(jxx, sigma), oil.blur(jyy, sigma), oil.blur(jxy, sigma)
    angle = 0.5 * np.arctan2(2 * jxy, jxx - jyy) + math.pi / 2
    sure = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2)
    return angle, sure


class Canvas:
    def __init__(self, w, h, seed=0, ground=None):
        """ground is a colour for an opaque picture, None for a transparent one."""
        self.w, self.h = w, h
        self.rng = np.random.default_rng(seed)
        self.paint = pygame.Surface((w, h), pygame.SRCALPHA)
        self.bumps = pygame.Surface((w, h), pygame.SRCALPHA)
        self.bumps.fill((110, 110, 110, 255))
        if ground is not None:
            self.paint.fill((*(int(v * 255) for v in ground), 255))
        self.opaque = ground is not None

    def dab(self, x, y, angle, width, length, color, dry=0.35, alpha=255):
        """One straight stroke centred on (x, y)."""
        width, length = max(2, int(width)), max(4, int(length))
        if length > 24:
            length = int(round(length / 8) * 8)
        i = int(round(-angle / (2 * math.pi) * TURNS)) % TURNS
        stamp, bump = _stamps(width, length, int(self.rng.integers(0, 3)), round(dry, 1))[i]
        c = np.clip(np.asarray(color) * 1.06, 0, 1) * 255
        t = stamp.copy()
        t.fill((int(c[0]), int(c[1]), int(c[2]), int(alpha)), special_flags=pygame.BLEND_RGBA_MULT)
        at = (x - stamp.get_width() / 2, y - stamp.get_height() / 2)
        self.paint.blit(t, at)
        self.bumps.blit(bump, at)

    def line(self, pts, width, color, bristles=5, alpha=235, taper=True, wobble=0.4, shade=0.25):
        """A long curved stroke through pixel points, made of separate bristles."""
        pts = np.asarray(pts, np.float32)
        d = np.gradient(pts, axis=0)
        n = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-5)
        s = np.linspace(0, 1, len(pts))
        body = np.sqrt(np.clip(np.minimum(s * 5, (1 - s) * 1.6), 0.02, 1)) if taper else np.ones(len(pts))
        pad = int(width) + 4
        x0, y0 = np.floor(pts.min(0)).astype(int) - pad
        x1, y1 = np.ceil(pts.max(0)).astype(int) + pad
        if x1 <= x0 or y1 <= y0 or x1 - x0 > 4000:
            return
        layer = pygame.Surface((x1 - x0, y1 - y0), pygame.SRCALPHA)
        bump = pygame.Surface((x1 - x0, y1 - y0), pygame.SRCALPHA)
        thick = max(1, int(round(width / max(1, bristles) * 1.5)))
        for b in self.rng.permutation(bristles):
            off = ((b + 0.5) / bristles - 0.5) * width
            drift = np.cumsum(self.rng.normal(0, wobble * 0.3, len(pts)))
            q = pts + n * (off * body + drift * body)[:, None] - (x0, y0)
            k = 1 + (self.rng.random() - 0.5) * 2 * shade
            col = np.clip(np.asarray(color) * k, 0, 1) * 255
            a, z = int(self.rng.integers(0, max(1, len(q) // 7))), len(q) - int(self.rng.integers(0, max(1, len(q) // 6)))
            if z - a < 2:
                continue
            pygame.draw.lines(layer, (int(col[0]), int(col[1]), int(col[2]), alpha), False, q[a:z].tolist(), thick)
            g = int(70 + 150 * self.rng.random())
            pygame.draw.lines(bump, (g, g, g, 230), False, q[a:z].tolist(), thick)
        self.paint.blit(layer, (x0, y0))
        self.bumps.blit(bump, (x0, y0))

    def cover(self, target, mask, flow, widths, fuss=0.10, aspect=3.2, jitter=0.05, wild=0.04, wild_colors=(), dry=0.35,
              detail=None, turn=0.35, density=0.62, first=True, fade=None, cut=0.16):
        """Paint target wherever mask is set, broad strokes to fine ones.

        fuss   how wrong a spot must look before another stroke goes on it
        cut    how different the colour may get along a stroke before it is cut short
        detail (h,w) 0..1: where finer strokes should always go
        fade   (h,w) 0..1 chance that a stroke is laid at all (loose edges)
        flow   (h,w) angle for strokes
        """
        h, w = self.h, self.w
        rng = self.rng
        wild_colors = np.asarray(wild_colors or [(0.05, 0.45, 0.50), (0.60, 0.10, 0.35), (0.95, 0.40, 0.10)], np.float32)
        for n, width in enumerate(widths):
            ref = _soft(target, mask, width * 0.22)
            gap = max(1.6, width * density)
            gx, gy = np.meshgrid(np.arange(gap / 2, w, gap), np.arange(gap / 2, h, gap))
            pts = np.stack([gx.ravel(), gy.ravel()], 1) + (rng.random((gx.size, 2)) - 0.5) * gap * 1.4
            ix, iy = np.clip(pts[:, 0].astype(int), 0, w - 1), np.clip(pts[:, 1].astype(int), 0, h - 1)
            want = mask[iy, ix] > 0.5
            if n or not first:
                have, a = oil.to_arrays(self.paint)
                wrong = np.abs(have - ref).sum(2) + (1 - a) * 2
                wrong = oil.blur(wrong, width * 0.35)[iy, ix]
                limit = fuss if np.isscalar(fuss) else fuss[iy, ix]
                need = wrong > limit
                if detail is not None:
                    need |= (wrong > limit * 0.35) & (rng.random(len(ix)) < detail[iy, ix])
                want &= need
            if fade is not None:
                want &= rng.random(len(ix)) < fade[iy, ix]
            ix, iy, pts = ix[want], iy[want], pts[want]
            col = ref[iy, ix]
            ang = flow[iy, ix] + rng.normal(0, turn * (1.0 if n == 0 else 0.6), len(ix))
            ux, uy = np.cos(ang), np.sin(ang)
            reach = np.full(len(ix), aspect * width / 2, np.float32)
            for f in (1.0, 0.8, 0.6, 0.42, 0.28):                     # stop strokes at edges
                r = aspect * width / 2 * f
                for s in (-1, 1):
                    jx = np.clip((pts[:, 0] + ux * r * s).astype(int), 0, w - 1)
                    jy = np.clip((pts[:, 1] + uy * r * s).astype(int), 0, h - 1)
                    bad = (np.abs(ref[jy, jx] - col).sum(1) > cut * (1.5 if n == 0 else 1)) | (mask[jy, jx] < 0.3)
                    reach = np.where(bad, np.minimum(reach, r * 0.86), reach)
            order = np.argsort(rng.random(len(ix)) - 0.35 * lum(col))    # darks first, lights last
            for i in order:
                c = col[i] * (1 + rng.normal(0, jitter)) + rng.normal(0, jitter * 0.55, 3)
                if rng.random() < wild:
                    v = lum(col[i])
                    k = wild_colors[rng.integers(len(wild_colors))]
                    c = c * 0.45 + k * (0.35 + v) / max(0.15, 0.35 + lum(k)) * 0.55
                self.dab(pts[i, 0], pts[i, 1], ang[i], width * rng.uniform(0.8, 1.15), max(width * 1.15, reach[i] * 2), c, dry)

    def splash(self, colors, centre, spread, count=60, width=(40, 90), aspect=(2.5, 5), angle=0.0, wander=0.5, dry=0.6, order=None, round_=0.0):
        """Abstract background strokes scattered about centre. round_ bends them into a halo."""
        rng = self.rng
        colors = np.asarray(colors, np.float32)
        for i in range(count):
            u = rng.normal(0, 0.5, 2)
            x, y = centre[0] + u[0] * spread[0], centre[1] + u[1] * spread[1]
            a = angle + rng.normal(0, wander)
            if round_:
                a = a * (1 - round_) + round_ * (math.atan2(y - centre[1], x - centre[0]) + math.pi / 2)
            c = colors[min(len(colors) - 1, int((i / count if order else rng.random()) * len(colors)))]
            w = rng.uniform(*width)
            self.dab(x, y, a, w, w * rng.uniform(*aspect), c * rng.uniform(0.82, 1.15) + rng.normal(0, 0.02, 3), dry)

    def spatter(self, colors, centre, spread, count=60, size=(2, 9)):
        rng = self.rng
        colors = np.asarray(colors, np.float32)
        for _ in range(count):
            x, y = centre[0] + rng.normal() * spread[0] / 2, centre[1] + rng.normal() * spread[1] / 2
            c = np.clip(colors[rng.integers(len(colors))] * rng.uniform(0.8, 1.2), 0, 1) * 255
            r = rng.uniform(*size) * rng.random() ** 1.5 + 1
            box = pygame.Rect(0, 0, int(r * 2 * rng.uniform(0.8, 1.6)) + 1, int(r * 2) + 1)
            box.center = (int(x), int(y))
            pygame.draw.ellipse(self.paint, (int(c[0]), int(c[1]), int(c[2]), 255), box)
            pygame.draw.ellipse(self.bumps, (200, 200, 200, 255), box)

    def blend(self, rgb, amount):
        """Mix an exact picture back in where amount (h,w) says so, for eyes and lettering."""
        self.paint.blit(oil.to_surface(rgb, np.clip(amount, 0, 1)), (0, 0))

    def finish(self, relief=0.5, shrink=2, soft=0.8):
        rgb, a = oil.to_arrays(self.paint)
        if relief:
            b = oil.blur(oil.to_arrays(self.bumps)[0][..., 0], soft)
            gy, gx = np.gradient(b)
            light = np.clip((gx * 0.75 + gy * 1.0) * -relief * 2.6, -0.22, 0.30)
            rgb = rgb * (1 + light)[..., None] + np.clip(light, 0, 1)[..., None] * 0.10
        rgb = np.clip(rgb, 0, 1)
        if shrink > 1:
            rgb, a = oil.shrink(rgb, a, shrink)
        return np.clip(rgb, 0, 1), (np.ones_like(a) if self.opaque else np.clip(a, 0, 1))


def _soft(img, mask, sigma):
    """Blur that does not let the outside of the mask bleed in."""
    if sigma < 0.6:
        return img
    m = oil.blur(mask, sigma)
    out = oil.blur(img * mask[..., None], sigma) / np.maximum(m, 1e-3)[..., None]
    return np.where(mask[..., None] > 0.5, out, img)


def bigger(a, k):
    """Enlarge a render k times, smoothly."""
    if k == 1:
        return a
    if a.dtype == np.int32 or a.dtype == bool:
        return np.repeat(np.repeat(a, k, 0), k, 1)
    h, w = a.shape[:2]
    y = np.clip((np.arange(h * k) + 0.5) / k - 0.5, 0, h - 1)
    x = np.clip((np.arange(w * k) + 0.5) / k - 0.5, 0, w - 1)
    yi, xi = np.minimum(y.astype(int), h - 2), np.minimum(x.astype(int), w - 2)
    fy, fx = (y - yi).astype(np.float32), (x - xi).astype(np.float32)
    fy = fy[:, None, None] if a.ndim == 3 else fy[:, None]
    fx = fx[None, :, None] if a.ndim == 3 else fx[None, :]
    top = a[yi][:, xi] * (1 - fx) + a[yi][:, xi + 1] * fx
    low = a[yi + 1][:, xi] * (1 - fx) + a[yi + 1][:, xi + 1] * fx
    return top * (1 - fy) + low * fy
