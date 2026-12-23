"""The film's name as carved, cracked, painted 3D lettering. Run: python -m bake.faces_logo"""
from __future__ import annotations

import math

import numpy as np
import pygame

from bake import oil
from bake.faces_paint import Canvas, c3, lerp, ramp, smooth
from mass.assets import path
from mass.ui import font

W, H = 1800, 720                      # painted at twice the final size


def far(mask):
    """Distance in pixels from every set pixel to the nearest unset one (jump flooding)."""
    h, w = mask.shape
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    sx, sy = np.where(mask, 1e6, X).astype(np.float32), np.where(mask, 1e6, Y).astype(np.float32)
    best = np.where(mask, 1e12, 0).astype(np.float64)
    step = 256
    while step:
        for dy in (-step, 0, step):
            for dx in (-step, 0, step):
                if not dx and not dy:
                    continue
                ax, ay = np.roll(sx, (dy, dx), (0, 1)), np.roll(sy, (dy, dx), (0, 1))
                d = (ax - X).astype(np.float64) ** 2 + (ay - Y) ** 2
                win = d < best
                best, sx, sy = np.where(win, d, best), np.where(win, ax, sx), np.where(win, ay, sy)
        step //= 2
    return np.sqrt(best).astype(np.float32)


def word(text, quad, size=420):
    """Impact lettering stretched into a four-sided shape: corners top-left, top-right, bottom-right, bottom-left."""
    f = font("poster", size)
    glyphs = [f.render(ch, True, (255, 255, 255)) for ch in text]
    rows = np.concatenate([oil.to_arrays(g)[1] for g in glyphs], 1)
    used = np.nonzero(rows.max(1) > 0.5)[0]
    gap = np.zeros((used[-1] - used[0] + 1, 16), np.float32)
    parts = []
    for g in glyphs:
        a = oil.to_arrays(g)[1][used[0]:used[-1] + 1]
        cols = np.nonzero(a.max(0) > 0.5)[0]
        parts += [a[:, cols[0]:cols[-1] + 1], gap]
    a = np.concatenate(parts[:-1], 1)
    src = np.array([(0, 0), (1, 0), (1, 1), (0, 1)], float)
    M = []
    for (u, v), (x, y) in zip(src, quad):                       # screen -> letter homography
        M.append([x, y, 1, 0, 0, 0, -u * x, -u * y, u])
        M.append([0, 0, 0, x, y, 1, -v * x, -v * y, v])
    M = np.array(M)
    h = np.append(np.linalg.solve(M[:, :8], M[:, 8]), 1)
    Y, X = np.mgrid[0:H, 0:W].astype(np.float64)
    q = h[6] * X + h[7] * Y + 1
    u, v = (h[0] * X + h[1] * Y + h[2]) / q, (h[3] * X + h[4] * Y + h[5]) / q
    iu, iv = (u * a.shape[1]).astype(int), (v * a.shape[0]).astype(int)
    ok = (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
    return np.where(ok, a[np.clip(iv, 0, a.shape[0] - 1), np.clip(iu, 0, a.shape[1] - 1)], 0) > 0.5, v


def cracks(mask, seed, count, reach):
    """Branching cracks, and chips knocked off the edges."""
    rng = np.random.default_rng(seed)
    s, chip = pygame.Surface((W, H)), pygame.Surface((W, H))
    gy, gx = np.gradient(oil.blur(mask.astype(np.float32), 3))
    ys, xs = np.nonzero(np.hypot(gx, gy) > 0.08)

    def walk(x, y, a, n, w):
        for _ in range(n):
            a += rng.normal(0, 0.55)
            step = rng.uniform(10, 26)
            nx, ny = x + math.cos(a) * step, y + math.sin(a) * step
            pygame.draw.line(s, (255, 255, 255), (x, y), (nx, ny), max(1, int(w)))
            x, y, w = nx, ny, w * 0.90
            if rng.random() < 0.20 and n > 4:
                walk(x, y, a + rng.choice((-1, 1)) * rng.uniform(0.6, 1.2), n // 2, w * 0.7)
    for _ in range(count):
        i = rng.integers(len(xs))
        x, y = xs[i], ys[i]
        a = math.atan2(gy[y, x], gx[y, x])
        walk(x, y, a, int(rng.integers(5, reach)), rng.uniform(4, 8))
        if rng.random() < 0.8:
            r = rng.uniform(9, 26)
            pygame.draw.polygon(chip, (255, 255, 255), [(x + math.cos(t) * r * rng.uniform(0.5, 1.2), y + math.sin(t) * r * rng.uniform(0.5, 1.2))
                                                        for t in np.linspace(0, 6.28, 7)[:-1]])
    return oil.to_arrays(s)[0][..., 0], oil.to_arrays(chip)[0][..., 0] > 0.5


def slab(mask, v, seed, lean, depth, faces, sides):
    """Light one word: carved front with a bevel, thick sides running back along `lean`."""
    crack, chip = cracks(mask, seed, 26, 13)
    solid = mask & ~chip
    d = far(solid)
    bevel = 20.0
    height = np.minimum(d, bevel) / bevel
    inner = smooth(bevel + 5, bevel + 9, d) * -0.22                       # a sunk panel inside a raised rim
    z = np.sqrt(np.clip(height * (2 - height), 0, 1)) + inner
    z = z - oil.blur(crack, 1.2) * 0.75 + (oil.noise(mask.shape, 26, seed) - 0.5) * 0.16 + (oil.noise(mask.shape, 7, seed + 1) - 0.5) * 0.05
    gy, gx = np.gradient(oil.blur(z, 1.3))
    nx, ny = -gx * 17, -gy * 17
    nz = 1 / np.sqrt(nx * nx + ny * ny + 1)
    light = (nx * -0.50 + ny * -0.72 + 0.62) * nz
    hot = np.clip(light, 0, 1.3)
    front = ramp(np.clip(v, 0, 1), faces)
    rgb = front * (0.24 + 0.98 * hot)[..., None]
    rgb = lerp(rgb, c3(1.0, 0.95, 0.74), smooth(0.86, 1.08, light) * 0.85)
    rgb = lerp(rgb, c3(0.34, 0.03, 0.20) * (0.6 + hot[..., None]), smooth(0.40, 0.12, light) * 0.80)
    worn = smooth(0.60, 0.68, oil.noise(mask.shape, 34, seed + 5) * 0.5 + oil.noise(mask.shape, 11, seed + 6) * 0.35 + 0.30 * oil.blur(crack, 7) * 2)
    rgb = lerp(rgb, c3(0.20, 0.40, 0.46) * (0.35 + 1.0 * hot[..., None]), worn * 0.80)   # bare stone where the paint has flaked
    rgb = lerp(rgb, c3(0.10, 0.02, 0.14), np.clip(oil.blur(crack, 1.0) * 1.5, 0, 1))
    out, a = np.zeros((H, W, 3), np.float32), solid.copy()
    out[solid] = rgb[solid]
    ey, ex = np.gradient(oil.blur(solid.astype(np.float32), 4))
    for i in range(1, depth):                                             # the thickness of the stone
        dx, dy = int(round(lean[0] * i)), int(round(lean[1] * i))
        there = np.roll(solid, (dy, dx), (0, 1)) & ~a
        if not there.any():
            continue
        sx, sy = np.roll(ex, (dy, dx), (0, 1))[there], np.roll(ey, (dy, dx), (0, 1))[there]
        n = np.maximum(np.hypot(sx, sy), 1e-5)
        lit = np.clip((sx * 0.5 + sy * 0.15) / n * 0.7 + 0.42, 0.05, 1)
        t = i / depth
        out[there] = ramp(lit * (1 - 0.55 * t), sides)
        a |= there
    return out, a, solid


def bolt(points, width):
    """A lightning bolt as a mask: jagged, thick in the middle, pointed at the ends."""
    s = pygame.Surface((W, H))
    left, right, n = [], [], len(points)
    for i, (x, y) in enumerate(points):
        a = points[max(0, i - 1)]
        b = points[min(n - 1, i + 1)]
        d = np.array(b, float) - a
        d = np.array([-d[1], d[0]]) / np.linalg.norm(d)
        w = width * math.sin(math.pi * (0.06 + 0.88 * (i / (n - 1)) ** 0.8)) if 0 < i < n - 1 else 0
        left.append((x + d[0] * w, y + d[1] * w))
        right.append((x - d[0] * w, y - d[1] * w))
    pygame.draw.polygon(s, (255, 255, 255), left + right[::-1])
    return oil.to_arrays(s)[0][..., 0] > 0.5


def logo():
    gold = [(0.0, (1.0, 0.93, 0.45)), (0.35, (1.0, 0.72, 0.12)), (0.70, (0.96, 0.36, 0.06)), (1.0, (0.76, 0.08, 0.10))]
    red = [(0.0, (1.0, 0.52, 0.16)), (0.45, (0.94, 0.20, 0.08)), (1.0, (0.62, 0.03, 0.16))]
    side1 = [(0.07, 0.03, 0.15), (0.26, 0.04, 0.22), (0.56, 0.08, 0.20), (0.90, 0.30, 0.14)]
    side2 = [(0.05, 0.04, 0.16), (0.04, 0.16, 0.28), (0.03, 0.36, 0.42), (0.20, 0.66, 0.60)]
    m1, v1 = word("MASS", [(70, 62), (1190, 22), (1130, 392), (96, 366)])
    m2, v2 = word("ENTRY", [(560, 420), (1706, 356), (1722, 652), (540, 632)])
    a_rgb, a_all, a_front = slab(m1, v1, 11, (-0.34, 0.62), 62, gold, side1)
    b_rgb, b_all, b_front = slab(m2, v2, 23, (-0.34, 0.62), 54, red, side2)
    zig = bolt([(1660, 6), (1420, 150), (1500, 176), (1240, 316), (1330, 346), (820, 470), (930, 490), (330, 700)], 30)
    zig_d = far(zig)

    rgb, a = np.zeros((H, W, 3), np.float32), np.zeros((H, W), bool)
    ink = c3(0.075, 0.035, 0.13)
    letters = a_all | b_all
    rim = oil.blur((letters | zig).astype(np.float32), 9) > 0.10
    rgb[rim], a = ink, a | rim
    rgb[a_all] = a_rgb[a_all]
    shade = oil.blur(np.roll(b_all, (-8, 10), (0, 1)).astype(np.float32), 12)
    rgb[a_all] = lerp(rgb, ink, np.clip(shade * 1.2, 0, 0.8))[a_all]
    flash = ramp(np.clip(zig_d / 17, 0, 1), [(0.0, (0.10, 0.62, 0.72)), (0.35, (0.62, 0.95, 0.88)), (0.6, (1.0, 0.99, 0.84)), (1.0, (1.0, 1.0, 0.96))])
    glow = oil.blur(zig.astype(np.float32), 26)
    rgb[a_all] = np.clip(rgb + glow[..., None] * c3(0.10, 0.75, 0.80) * 0.9, 0, 1)[a_all]
    near = (oil.blur(zig.astype(np.float32), 5) > 0.12) & ~zig
    rgb[near] = c3(0.05, 0.14, 0.30)
    a |= near
    rgb[zig] = flash[zig]
    a |= zig
    ring = (oil.blur(b_all.astype(np.float32), 6) > 0.10) & ~b_all
    rgb[ring], a = ink, a | ring
    rgb[b_all] = np.clip(b_rgb + glow[..., None] * c3(0.10, 0.75, 0.80) * 0.7, 0, 1)[b_all]

    mask = a.astype(np.float32)
    p = Canvas(W, H, 5)
    rng = np.random.default_rng(8)
    path_ = [(1660, 6), (1420, 150), (1240, 316), (820, 470), (330, 700)]
    for i in range(70):                                                  # dark storm paint with sparks in it, behind everything
        t = rng.random() * 3.999
        q = np.array(path_[int(t)]) * (1 - t % 1) + np.array(path_[int(t) + 1]) * (t % 1)
        x, y = q + rng.normal(0, 1, 2) * (90, 50)
        c = (c3(0.03, 0.28, 0.38), c3(0.10, 0.06, 0.26), c3(0.04, 0.46, 0.52), c3(0.24, 0.05, 0.28))[rng.integers(4)]
        p.dab(np.clip(x, 90, W - 90), np.clip(y, 50, H - 50), -0.42 + rng.normal(0, 0.18), rng.uniform(22, 60), rng.uniform(120, 210), c, 0.6)
    gy, gx = np.gradient(oil.blur(oil.blur(rgb @ c3(0.3, 0.6, 0.1), 2), 3))
    flow = np.arctan2(gy, gx) + math.pi / 2
    p.cover(rgb, mask, flow, (26, 14), fuss=0.14, aspect=2.6, jitter=0.05, wild=0.04, dry=0.3, cut=0.22)
    p.cover(rgb, mask, flow, (8, 5), fuss=0.12, aspect=3.0, jitter=0.03, wild=0.0, dry=0.2, cut=0.14, first=False)
    p.blend(rgb, mask * 0.34)
    for _ in range(46):                                                  # chips of stone thrown off by the strike
        t = rng.random() * 3.999
        q = np.array(path_[int(t)]) * (1 - t % 1) + np.array(path_[int(t) + 1]) * (t % 1) + rng.normal(0, 1, 2) * (130, 90)
        r = rng.uniform(4, 15)
        poly = [(q[0] + math.cos(b) * r * rng.uniform(0.5, 1.3), q[1] + math.sin(b) * r * rng.uniform(0.5, 1.3)) for b in np.linspace(0, 6.28, 6)[:-1]]
        if min(min(pt) for pt in poly) < 6 or max(pt[0] for pt in poly) > W - 6 or max(pt[1] for pt in poly) > H - 6:
            continue
        c = (c3(1.0, 0.76, 0.2), c3(0.94, 0.3, 0.1), c3(0.2, 0.6, 0.62), c3(0.5, 0.08, 0.2))[rng.integers(4)]
        pygame.draw.polygon(p.paint, (18, 9, 33, 255), [(x + 3, y + 4) for x, y in poly])
        pygame.draw.polygon(p.paint, tuple(int(k * 255) for k in c) + (255,), poly)
    return p.finish(relief=0.35)


if __name__ == "__main__":
    oil.save(path("paint", "logo.png"), *logo())
