"""Everything flat in the city, drawn as one map seen from straight above: x to the right, y down.

Ground(x0, y0, x1, y1) covers that window of the district; .lay(stage) puts it on the Stage as tag 0.
Colours are 0..255 as they should look in the sun (see city_kit.tone).
"""
from __future__ import annotations

import math

import numpy as np
import pygame

from bake.city_kit import CLOTH, CREAM, GOLD, KEY, RED, TEAL, dim, lettering, mix
from mass.city import layout as L

Q = 24                                    # pixels per metre of the map
WORLD = (-44.0, -44.0, 244.0, 244.0)      # a little more than the picture shows


def _lattice(seed, n=512):
    return np.random.default_rng(seed).random((n, n)).astype(np.float32)


_GRIDS = {}


def wn(x, y, cell, seed=0, cell_y=None):
    """Smooth 0..1 noise fixed to the world, so any window of it matches its neighbours."""
    g = _GRIDS.setdefault(seed, _lattice(seed))
    u, v = (x + 60) / cell, (y + 60) / (cell_y or cell)
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = (u - i).astype(np.float32), (v - j).astype(np.float32)
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    i0, j0, i1, j1 = i % 512, j % 512, (i + 1) % 512, (j + 1) % 512
    return (g[j0, i0] * (1 - fu) + g[j0, i1] * fu) * (1 - fv) + (g[j1, i0] * (1 - fu) + g[j1, i1] * fu) * fv


def _road_gap(x, y):
    """Metres outside the carriageway (negative inside), with rounded corners, and the distance along the kerb."""
    dy = np.min([np.abs(y - r) for r in L.ALONG_X], axis=0) - L.ROAD
    dy = np.where(x > 164 - 0.01, 99.0, dy)
    dx = np.min([np.abs(x - r) for r in L.ALONG_Y], axis=0) - L.ROAD
    R = 2.4
    d = np.minimum(dx, dy)
    corner = (dx > 0) & (dy > 0) & (dx < R) & (dy < R)
    d = np.where(corner, R - np.hypot(R - dx, R - dy), d)
    return d, np.where(dx < dy, y, x), dx, dy


def _lerp(a, b, t):
    return a + (b - a) * np.clip(t, 0, 1)[..., None]


def _rgb(*c):
    return np.array(c, np.float32)


def _base(x, y):
    """Colour of bare ground at each point: earth, road, footpath, sand or sea."""
    big, mid, small, fine = wn(x, y, 11, 1), wn(x, y, 3.4, 2), wn(x, y, 1.1, 3), wn(x, y, 0.35, 4)
    out = _lerp(_rgb(206, 170, 130), _rgb(182, 138, 108), big * 1.5 - 0.35)
    out = _lerp(out, _rgb(226, 200, 158), (mid - 0.62) * 3.2)
    grass = np.clip((wn(x, y, 6.5, 9) * 0.65 + small * 0.35 - 0.56) * 6, 0, 1)
    market = (x > 50) & (x < 92) & (y > 108) & (y < 150)
    yard = (x > 108) & (x < 150) & (y > 108) & (y < 150)
    grass = np.where(market | yard, grass * 0.12, grass)
    out = _lerp(out, _lerp(_rgb(150, 152, 92), _rgb(112, 128, 80), mid), grass * 0.8)
    out = _lerp(out, _rgb(156, 116, 96), yard * 0.45)
    out = out * (0.96 + 0.08 * small)[..., None]

    d, along, dx, dy = _road_gap(x, y)
    walk = (d < L.WALK - L.ROAD) & (x < L.SHORE)
    # footpath: slabs, each a slightly different stone
    gx, gy = np.floor(x / 1.5), np.floor(y / 1.5)
    h = np.abs(np.sin(gx * 12.9898 + gy * 78.233) * 43758.5453) % 1.0
    slab = _lerp(_rgb(214, 194, 164), _rgb(188, 166, 146), h)
    slab = np.where((h > 0.93)[..., None], _rgb(164, 132, 116), slab)
    slab = slab * (0.95 + 0.10 * mid)[..., None]
    seam = (np.minimum(x % 1.5, 1.5 - x % 1.5) < 0.05) | (np.minimum(y % 1.5, 1.5 - y % 1.5) < 0.05)
    slab = np.where(seam[..., None], slab * 0.74, slab)
    lost = np.clip((wn(x, y, 2.6, 12) - 0.74) * 14, 0, 1)
    slab = _lerp(slab, out * 0.94, lost)
    edge = np.clip((d - (L.WALK - L.ROAD) + 0.35 + (small - 0.5) * 0.9) * 3, 0, 1)
    out = np.where(walk[..., None], _lerp(slab, out, edge * (x < 164)), out)
    # painted kerb stones, worn away in places
    kerb = (d > 0) & (d < 0.42) & (x < L.SHORE)
    stripe = np.where(((np.floor(along / 1.25) % 2) == 0)[..., None], _rgb(238, 224, 198), _rgb(78, 66, 88))
    worn = np.clip((wn(x, y, 5, 14) - 0.42) * 4, 0, 0.86)
    out = np.where(kerb[..., None], _lerp(stripe, _rgb(176, 158, 144), worn), out)
    out = np.where(((d > -0.16) & (d <= 0) & (x < 165))[..., None], _rgb(92, 78, 92), out)

    # the carriageway
    road = d <= -0.16
    tar = _lerp(_rgb(126, 114, 118), _rgb(104, 95, 108), big * 1.6 - 0.3)
    tar = _lerp(tar, _rgb(148, 132, 126), (mid - 0.60) * 2.6)
    lane = np.minimum(np.abs(np.abs(dx + L.ROAD) - L.LANE), np.where(dy < 0, np.abs(np.abs(dy + L.ROAD) - L.LANE), 9))
    wheel = np.exp(-((np.abs(lane) - 0.85) / 0.35) ** 2)
    tar = _lerp(tar, _rgb(92, 84, 98), wheel * 0.28)
    tar = _lerp(tar, _rgb(196, 158, 126), np.clip((d + 1.5 + (small - 0.5) * 1.6) * 0.8, 0, 0.62))
    tar = tar * (0.965 + 0.07 * fine)[..., None]
    out = np.where(road[..., None], tar, out)

    # beach and sea
    shore = L.SEA + 0.6 + (wn(y, y * 0, 9, 21) - 0.5) * 3.4 + (wn(y, y * 0, 2.6, 22) - 0.5) * 1.0
    s = x - shore
    sandy = np.clip((x - 164.6 - (small - 0.5) * 2.4 - (mid - 0.5) * 2) * 0.9, 0, 1) * (x > 164)
    sandy = np.where(x < L.SHORE, sandy * 0.75, 1.0)
    sand = _lerp(_rgb(234, 208, 164), _rgb(216, 180, 140), big * 1.4 - 0.2)
    dunes = np.sin((x * 0.8 + wn(x, y, 4, 24) * 7 + y * 0.25) * 1.9)
    sand = sand * (1 + 0.035 * dunes * (mid > 0.4))[..., None]
    sand = _lerp(sand, _rgb(170, 140, 126), (s + 5.2 + (small - 0.5) * 1.6) / 2.2)
    sand = _lerp(sand, _rgb(160, 164, 166), (s + 1.6) / 1.6 * 0.6)
    out = np.where((x > 164)[..., None], _lerp(out, sand, sandy), out)
    sea = _lerp(_rgb(126, 204, 188), _rgb(38, 152, 158), s / 7)
    sea = _lerp(sea, _rgb(20, 104, 134), (s - 6) / 16)
    sea = _lerp(sea, _rgb(40, 70, 124), (s - 20) / 26 * 0.8)
    swell = wn(x, y, 2.3, 25, 9.0) * 0.6 + wn(x, y, 1.0, 26, 4.2) * 0.4
    sea = _lerp(sea, _rgb(20, 74, 118), (0.44 - swell) * 4.2 * np.clip(s / 8, 0.1, 1))
    sea = _lerp(sea, _rgb(120, 208, 200), (swell - 0.63) * 5.5)
    sea = _lerp(sea, _rgb(255, 226, 170), (swell - 0.735) * 9 * np.clip(s / 14, 0, 1))
    breaker = np.zeros_like(s)
    for at, wide, k in ((0.0, 0.55, 1.0), (2.7, 0.42, 0.95), (6.4, 0.40, 0.8), (11.5, 0.34, 0.6)):
        wander = (wn(x * 0 + at * 9, y, 7, 27) - 0.5) * 2.2 + (wn(x * 0 + at * 9, y, 1.7, 28) - 0.5) * 0.7
        gaps = np.clip(wn(x * 0 + at * 5, y, 5.5, 29) * 3.2 - (0.2 if at == 0 else 0.95), 0, 1)
        breaker = np.maximum(breaker, np.clip(1.5 - np.abs(s - at - wander * (at > 0)) / (wide * (0.5 + gaps)), 0, 1) * k * gaps)
    lace = np.clip((wn(x, y, 0.7, 30) - 0.56) * 7, 0, 1) * np.clip(1 - np.abs(s - 1.6) / 2.0, 0, 1)
    sea = _lerp(sea, _rgb(250, 246, 230), np.maximum(breaker, lace * 0.75))
    return np.where((s > -0.25)[..., None], sea, out)


class Ground:
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0 = max(WORLD[0], math.floor(x0)), max(WORLD[1], math.floor(y0))
        self.x1, self.y1 = min(WORLD[2], math.ceil(x1)), min(WORLD[3], math.ceil(y1))
        w, h = int((self.x1 - self.x0) * Q), int((self.y1 - self.y0) * Q)
        pix = np.empty((h, w, 3), np.uint8)
        xs = self.x0 + (np.arange(w, dtype=np.float32) + 0.5) / Q
        for j in range(0, h, 384):
            ys = self.y0 + (np.arange(j, min(h, j + 384), dtype=np.float32) + 0.5) / Q
            X, Y = np.meshgrid(xs, ys)
            pix[j:j + 384] = np.clip(_base(X, Y), 0, 255)
        self.s = pygame.image.frombuffer(pix.tobytes(), (w, h), "RGB").copy()
        self.r = np.random.default_rng(77)
        _roads(self)
        _yards(self)
        _fields(self)
        _beach(self)
        self.pix = np.frombuffer(pygame.image.tobytes(self.s, "RGB"), np.uint8).reshape(h, w, 3)
        self.s = None

    # -- drawing in world metres. alpha 0..255 -----------------------------
    def xy(self, x, y):
        return (x - self.x0) * Q, (y - self.y0) * Q

    def _seen(self, x, y, r):
        return self.x0 - r < x < self.x1 + r and self.y0 - r < y < self.y1 + r

    def poly(self, pts, c, a=255):
        q = np.array([self.xy(*p) for p in pts])
        lo, hi = np.floor(q.min(0)).astype(int) - 1, np.ceil(q.max(0)).astype(int) + 2
        if hi[0] < 0 or hi[1] < 0 or lo[0] > self.s.get_width() or lo[1] > self.s.get_height():
            return
        if a >= 255:
            pygame.draw.polygon(self.s, c, q.tolist())
            return
        t = pygame.Surface((hi - lo).tolist(), pygame.SRCALPHA)
        pygame.draw.polygon(t, (*c[:3], int(a)), (q - lo).tolist())
        self.s.blit(t, lo.tolist())

    def rect(self, x0, y0, x1, y1, c, a=255, turn=0.0):
        self.poly(_turn([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], turn), c, a)

    def line(self, p, q, c, w=0.1, a=255):
        d = np.subtract(q, p)
        n = np.array((-d[1], d[0])) / max(1e-6, math.hypot(*d)) * w / 2
        self.poly([np.add(p, n), np.add(q, n), np.subtract(q, n), np.subtract(p, n)], c, a)

    def path(self, pts, c, w=0.1, a=255):
        for p, q in zip(pts, pts[1:]):
            self.line(p, q, c, w, a)

    def disc(self, x, y, r, c, a=255, ry=None, wob=0.0, turn=0.0):
        if not self._seen(x, y, max(r, ry or r)):
            for _ in range(14 if wob else 0):
                self.r.random()
            return
        k = [1 + wob * (self.r.random() - 0.5) for _ in range(14)] if wob else [1] * 22
        self.poly(_turn([(x + math.cos(i / len(k) * 6.2832) * r * v, y + math.sin(i / len(k) * 6.2832) * (ry or r) * v)
                         for i, v in enumerate(k)], turn), c, a)

    def words(self, text, x, y, height, c, a=255, font="impact.ttf", lang=None, turn=0.0, stretch=1.0):
        """Lettering on the ground, centred. turn=0 reads along +x (down-right on screen)."""
        if not self._seen(x, y, 14):
            return
        img = lettering(text, 96, c, font, lang)
        k = height * Q / img.get_height()
        img = pygame.transform.smoothscale(img, (int(img.get_width() * k * stretch), int(height * Q)))
        img = pygame.transform.rotate(img, -turn)
        img.set_alpha(a)
        X, Y = self.xy(x, y)
        self.s.blit(img, (X - img.get_width() / 2, Y - img.get_height() / 2))

    # -- as a texture ----------------------------------------------------------
    def sample(self, x, y):
        wob = (wn(x, y, 0.9, 40) - 0.5) * 0.16
        i = np.clip((x + wob - self.x0) * Q - 0.5, 0, self.pix.shape[1] - 1.001)
        j = np.clip((y - wob - self.y0) * Q - 0.5, 0, self.pix.shape[0] - 1.001)
        a, b = i.astype(int), j.astype(int)
        fi, fj = (i - a)[:, None], (j - b)[:, None]
        p = self.pix
        c = ((p[b, a] * (1 - fi) + p[b, a + 1] * fi) * (1 - fj) + (p[b + 1, a] * (1 - fi) + p[b + 1, a + 1] * fi) * fj) / 255
        return np.clip((c.astype(np.float32) - (0.030, 0.016, 0.0)) / KEY ** 0.92, 0, 1.25).astype(np.float32)

    def lay(self, st, step=40.0):
        """Tiles that overlap a hair, so no crack shows and no single ray bundle is huge."""
        for x in np.arange(self.x0, self.x1, step):
            for y in np.arange(self.y0, self.y1, step):
                x1, y1 = min(self.x1, x + step + 0.1), min(self.y1, y + step + 0.1)
                st.quad((x, y1, 0), (x1 - x, 0, 0), (0, y - y1, 0),
                        lambda u, v, x=x, y1=y1: self.sample(x + u, y1 - v), 0, n=(0, 0, 1))


def _turn(pts, deg):
    if not deg:
        return pts
    p = np.array(pts, float)
    c, a = p.mean(0), math.radians(deg)
    q = p - c
    return np.stack([q[:, 0] * math.cos(a) - q[:, 1] * math.sin(a), q[:, 0] * math.sin(a) + q[:, 1] * math.cos(a)], 1) + c


# -- roads and footpaths ---------------------------------------------------------
PAINT, YELLOW = (236, 224, 196), (236, 196, 104)


def _roads(g):
    r = g.r
    lo, hi = -44.0, 244.0
    clear = lambda t, k=10.5: all(abs(t - q) > k for q in L.ALONG_X)
    # dark squares where the road was dug up and refilled
    for _ in range(230):
        axis, road = r.integers(2), L.ALONG_X[r.integers(3)]
        t, off, w, h = lo + r.random() * (hi - lo), (r.random() - 0.5) * 9, 0.8 + r.random() * 3.2, 0.6 + r.random() * 1.5
        c = ((92, 84, 100), (110, 100, 110), (146, 132, 128))[r.integers(3)]
        x, y = (t, road + off) if axis else (road + off, t)
        w, h = (w, h) if axis else (h, w)
        if x < 160:
            g.rect(x - w, y - h, x + w, y + h, c, 105, (r.random() - 0.5) * 9)
    for road in L.ALONG_X:
        end = 163.0
        t = lo
        while t < hi:
            wear = 120 + r.random() * 120
            if clear(t + 1.5) and r.random() < 0.93:
                if t + 3 < end:
                    g.rect(t, road - 0.13, t + 3, road + 0.13, YELLOW, wear)
                g.rect(road - 0.13, t, road + 0.13, t + 3, YELLOW, wear)
            t += 6.0
        for s in (-1, 1):                                    # broken edge lines
            t = lo
            while t < hi:
                l, a = 4 + r.random() * 9, 60 + r.random() * 90
                if clear(t) and clear(t + l) and clear(t + l / 2):
                    if t + l < end:
                        g.rect(t, road + s * 5.2 - 0.07, t + l, road + s * 5.2 + 0.07, PAINT, a)
                    g.rect(road + s * 5.2 - 0.07, t, road + s * 5.2 + 0.07, t + l, PAINT, a)
                t += l + 1.5 + r.random() * 4
    # zebra crossings, each stripe worn differently
    for a in L.ALONG_Y:
        for b in L.ALONG_X:
            for side in (-1, 1):
                for i in range(9):
                    o, wear = -5.1 + i * 1.2, 130 + r.random() * 115
                    cut = r.random() * 0.5
                    y0, y1 = sorted((b + side * 7.0, b + side * (9.6 - cut)))
                    g.rect(a + o, y0, a + o + 0.62, y1, PAINT, wear)
                    x0, x1 = sorted((a + side * 7.0, a + side * (9.6 - cut)))
                    if x1 < 163:
                        g.rect(x0, b + o, x1, b + o + 0.62, PAINT, wear)
    # cracks
    for _ in range(190):
        axis, road = r.integers(2), L.ALONG_X[r.integers(3)]
        t, off = lo + r.random() * (hi - lo), (r.random() - 0.5) * 10
        p = np.array((t, road + off) if axis else (road + off, t))
        a = r.random() * 6.28
        pts = [p]
        for _ in range(int(4 + r.integers(7))):
            a += (r.random() - 0.5) * 1.5
            p = p + np.array((math.cos(a), math.sin(a))) * (0.4 + 0.5 * r.random())
            pts.append(p)
        if all(q[0] < 163 for q in pts):
            g.path(pts, (72, 64, 82), 0.07, 190)
    # manholes and grates
    for _ in range(40):
        axis, road = r.integers(2), L.ALONG_X[r.integers(3)]
        t, off = lo + r.random() * (hi - lo), (r.random() - 0.5) * 7
        x, y = (t, road + off) if axis else (road + off, t)
        if x < 160:
            g.disc(x, y, 0.55, (128, 112, 112))
            g.disc(x, y, 0.45, (84, 74, 90))
            for i in range(-2, 3):
                g.line((x - 0.32, y + i * 0.15), (x + 0.32, y + i * 0.15), (120, 106, 112), 0.05)
    # tyre marks: somebody was late for his own entry
    for x, y, a, bend, n in ((86, 101, 0.1, 0.05, 26), (103, 120, 1.6, -0.045, 24), (100, 93, -1.2, 0.09, 22), (60, 97, 0.0, 0.02, 20),
                             (118, 103, 0.2, -0.03, 24), (156, 92, 1.4, 0.05, 24), (161, 128, -1.5, -0.04, 22), (44, 118, 1.5, 0.05, 24),
                             (95, 157, -0.2, -0.06, 26), (39, 72, -1.5, 0.05, 22), (128, 44, 0.05, 0.05, 22), (146, 159, 3.0, 0.07, 26)):
        for s in (-0.75, 0.75):
            p, h, pts = np.array((x, y), float), a, []
            p = p + s * np.array((-math.sin(h), math.cos(h)))
            for _ in range(n):
                pts.append(p)
                p = p + 0.55 * np.array((math.cos(h), math.sin(h)))
                h += bend
            for i, (p, q) in enumerate(zip(pts, pts[1:])):
                g.line(p, q, (62, 54, 72), 0.24, 150 * math.sin((i + 1) / n * math.pi))
    # oil under parked vehicles, spills
    for _ in range(80):
        axis, road = r.integers(2), L.ALONG_X[r.integers(3)]
        t, off = lo + r.random() * (hi - lo), (3 + r.random() * 2) * (1 if r.random() < 0.5 else -1)
        x, y = (t, road + off) if axis else (road + off, t)
        if x < 160:
            g.disc(x, y, 0.4 + r.random() * 0.9, (76, 68, 90), 90, wob=0.6)
    # puddles hold the evening sky
    for x, y, s in ((69, 104.6, 1.3), (95.2, 84, 1.1), (104.8, 131, 1.5), (128, 95, 1.2), (47, 63, 1.2), (153.2, 116, 1.2), (88, 153, 1.4),
                    (120, 163, 1.3), (37.4, 100.6, 1.0), (112, 47, 1.2), (66, 46.8, 1.1), (153, 146, 1.3), (47, 139, 1.2), (101, 170, 1.4),
                    (139, 104.8, 1.1), (83, 37.4, 1.1), (147, 37.2, 1.0), (57, 163, 1.2)):
        g.disc(x, y, s * 1.35, (88, 78, 94), 170, s * 0.85, 0.35, 20)
        g.disc(x, y, s, (120, 168, 184), 255, s * 0.6, 0.35, 20)
        g.disc(x + 0.15, y - 0.1, s * 0.62, (184, 208, 204), 255, s * 0.30, 0.4, 20)
        g.disc(x + 0.3, y - 0.15, s * 0.3, (252, 220, 170), 255, s * 0.12, 0.4, 20)
    # words for drivers
    for text, x, y, turn in (("SLOW", 62, 97, 0), ("SLOW", 138, 103, 180), ("HORN PLEASE", 97, 74, -90), ("HERO XING", 97, 121, -90),
                             ("SLOW", 45, 72, 90), ("SLOW", 155, 112, -90), ("STOP POSING", 124, 97, 0), ("SLOW", 120, 45, 180)):
        g.words(text, x, y, 1.5, PAINT, 165, turn=turn, stretch=0.9)
    # litter, leaves and coconut fibre along the kerbs
    for _ in range(1500):
        axis, road, s = r.integers(2), L.ALONG_X[r.integers(3)], 1 if r.random() < 0.5 else -1
        t, off = lo + r.random() * (hi - lo), s * (5.0 + abs(r.normal()) * 1.6)
        x, y = (t, road + off) if axis else (road + off, t)
        c = ((176, 150, 78), (140, 140, 72), (214, 196, 160), (190, 88, 60), (108, 130, 82))[r.integers(5)]
        w, turn = 0.07 + r.random() * 0.13, r.random() * 180
        if x < 166:
            g.rect(x - w, y - 0.05, x + w, y + 0.05, c, 220, turn)


# -- the blocks ------------------------------------------------------------------
def kolam(g, x, y, r, style=0, c=(250, 244, 226), warm=None):
    """A doorstep drawing in rice flour: loops around a grid of dots."""
    if not g._seen(x, y, r):
        return
    if warm:
        for i in range(8):
            a = i / 8 * 6.283
            g.disc(x + math.cos(a) * r * 0.55, y + math.sin(a) * r * 0.55, r * 0.17, warm[i % len(warm)], 215)
    n, m = ((8, 0.42), (6, 0.36), (12, 0.30))[style % 3]
    for k, (rad, amp) in enumerate(((0.62, m), (0.34, m * 0.6))):
        pts = [((x + r * (rad + amp * math.cos(n * t)) * math.cos(t)), (y + r * (rad + amp * math.cos(n * t)) * math.sin(t)))
               for t in np.linspace(0, 6.2832, 14 * n)]
        g.path(pts, c, 0.075, 235)
    for i in range(n):
        a = (i + 0.5) / n * 6.283
        g.disc(x + math.cos(a) * r * 0.72, y + math.sin(a) * r * 0.72, 0.07, c)
    g.disc(x, y, r * 0.10, c)


def _scatter(g, n, x0, y0, x1, y1, colors, w=(0.08, 0.22), thin=0.35, a=230):
    r = g.r
    for _ in range(n):
        x, y, s = x0 + r.random() * (x1 - x0), y0 + r.random() * (y1 - y0), w[0] + r.random() * (w[1] - w[0])
        turn, c = r.random() * 180, colors[r.integers(len(colors))]
        if any(b.x0 - 0.2 < x < b.x1 + 0.2 and b.y0 - 0.2 < y < b.y1 + 0.2 for b in L.BUILDINGS):
            continue
        g.rect(x - s, y - s * thin, x + s, y + s * thin, c, a, turn)


def _mat(g, x, y, w, h, c, heap, turn=0.0, seed=0):
    """A woven mat with something drying on it."""
    r = np.random.default_rng(seed)
    g.poly(_turn([(x - w - 0.15, y - h - 0.15), (x + w + 0.15, y - h - 0.15), (x + w + 0.15, y + h + 0.15), (x - w - 0.15, y + h + 0.15)], turn), dim(c, 0.72))
    g.rect(x - w, y - h, x + w, y + h, c, 255, turn)
    a = math.radians(turn)
    for _ in range(int(w * h * 60)):
        u, v = (r.random() * 2 - 1) * w * 0.86, (r.random() * 2 - 1) * h * 0.84
        X, Y = x + u * math.cos(a) - v * math.sin(a), y + u * math.sin(a) + v * math.cos(a)
        k = 0.16 + 0.1 * r.random()
        g.rect(X - k, Y - 0.06, X + k, Y + 0.06, dim(heap[r.integers(len(heap))], 0.85 + 0.3 * r.random()), 255, r.random() * 180)


CHILLI = ((204, 44, 32), (176, 30, 34), (226, 78, 40), (150, 26, 40))


def _yards(g):
    r = g.r
    grass = ((128, 142, 78), (150, 156, 88), (104, 124, 74))
    # tufts where nobody walks
    for x0, y0, x1, y1, n in ((51, 64, 91, 80, 420), (109, 51, 149, 72, 320), (51, 15, 91, 20, 60), (109, 14, 149, 20, 60), (15, 51, 21, 91, 160),
                              (109, 109, 124, 149, 90), (51, 167, 91, 220, 700), (109, 167, 149, 200, 420), (109, 200, 160, 230, 200)):
        for _ in range(n):
            x, y = x0 + r.random() * (x1 - x0), y0 + r.random() * (y1 - y0)
            c, l, a = grass[r.integers(3)], 0.2 + r.random() * 0.25, r.random() * 6.28
            for k in range(3):
                g.line((x, y), (x + math.cos(a + k * 1.1) * l, y + math.sin(a + k * 1.1) * l), c, 0.09, 225)

    # courtyard behind the stall: trodden paths, chalk hopscotch, chillies, kolams at the doors
    for pts in (((79, 70), (72, 71), (64, 72), (63, 80), (64.5, 91)), ((72, 63), (72, 74)), ((56, 64), (58, 72), (63, 77)), ((79, 78), (79, 91))):
        g.path(pts, (222, 192, 152), 1.5, 90)
        g.path(pts, (232, 206, 166), 0.8, 90)
    for i, (dx, dy) in enumerate(((0, 0), (1, 0), (2, -0.5), (2, 0.5), (3, 0), (4, -0.5), (4, 0.5))):
        x, y = 66.4 + dx, 67.4 + dy
        g.path(((x, y), (x + 0.95, y), (x + 0.95, y + 0.95), (x, y + 0.95), (x, y)), PAINT, 0.08, 220)
    _mat(g, 70.5, 71.6, 1.6, 1.1, (206, 176, 118), CHILLI, 8, 1)
    _mat(g, 59, 68.6, 1.3, 0.9, (196, 160, 110), ((232, 214, 170), (214, 190, 140)), -14, 2)
    kolam(g, 71.5, 64.6, 1.15, 0, warm=(RED, GOLD))
    kolam(g, 56, 65.8, 1.1, 1)
    kolam(g, 72, 85.3, 0.9, 2)
    kolam(g, 116.5, 63.6, 1.1, 1, warm=((226, 120, 160), GOLD))
    kolam(g, 131, 62.6, 1.1, 0)
    kolam(g, 127.5, 118.4, 1.1, 2, warm=(GOLD, (110, 170, 120)))
    kolam(g, 142.5, 118.4, 1.1, 1)
    kolam(g, 28.5, 118.4, 1.1, 0, warm=(RED, GOLD, CREAM))
    kolam(g, 85.5, 92.6, 1.25, 0, warm=(GOLD, (226, 120, 160)))
    kolam(g, 57, 34.8, 1.2, 2, warm=(RED, GOLD))
    kolam(g, 129, 34.8, 1.2, 1)
    # in front of the stall: spilt coffee and decades of heroes
    g.disc(74.6, 91.6, 0.7, (150, 104, 80), 130, 0.45, 0.6)
    g.disc(71.2, 92.4, 0.5, (140, 98, 78), 110, 0.35, 0.6)

    # cinema forecourt
    g.rect(137.3, 77, 149, 91, (204, 178, 146), 150)
    for i in range(4):
        g.rect(138.4 + i * 2.6, 78, 138.55 + i * 2.6, 83.5, PAINT, 190)
    g.words("NO PARKING. EXCEPT HERO", 143.2, 85.6, 0.85, PAINT, 200)
    _scatter(g, 420, 111, 90.2, 150, 94, (RED, GOLD, (236, 120, 160), CREAM, TEAL, (240, 150, 60)), (0.05, 0.13), 0.6)      # confetti
    _scatter(g, 160, 137, 77, 149, 91, (RED, GOLD, CREAM, (236, 120, 160)), (0.05, 0.12), 0.6)

    # market square: worn stone in the middle, straw, peel and petals
    for i in range(12):
        for j in range(12):
            x, y = 56.5 + i * 2.1, 114.5 + j * 2.0
            if r.random() < 0.75 and x < 80:
                c = mix((214, 188, 150), (180, 150, 128), r.random())
                g.rect(x, y, x + 1.95, y + 1.85, c, 110)
    _scatter(g, 700, 55, 113, 92, 138, ((226, 196, 110), (206, 172, 96), (190, 160, 100)), (0.12, 0.34), 0.14)
    _scatter(g, 300, 55, 113, 80, 138, ((120, 150, 70), (214, 90, 50), (150, 60, 110), (240, 200, 70)), (0.06, 0.14), 0.6)
    _scatter(g, 160, 68.5, 112.6, 77, 115, ((246, 170, 40), (240, 120, 40), (250, 240, 220), (220, 70, 110)), (0.06, 0.12), 0.8)
    _scatter(g, 80, 54.6, 122, 57.6, 130, ((236, 178, 60), (214, 140, 50)), (0.08, 0.16), 0.8)
    for x, y, s in ((69, 122, 1.4), (62.5, 128.5, 1.1)):
        g.disc(x, y, s, (150, 122, 108), 120, s * 0.6, 0.5)
        g.disc(x, y, s * 0.7, (128, 164, 176), 235, s * 0.36, 0.4)
        g.disc(x + 0.2, y - 0.1, s * 0.3, (226, 214, 190), 235, s * 0.14, 0.4)

    # Kesavan's yard: fibre, husks and lorry tracks
    _scatter(g, 1300, 110, 109, 124, 149, ((150, 104, 66), (176, 128, 80), (124, 84, 62), (196, 158, 104)), (0.12, 0.36), 0.2)
    _scatter(g, 420, 148.2, 122, 152, 147, ((150, 104, 66), (176, 128, 80), (196, 158, 104)), (0.10, 0.30), 0.2)
    _scatter(g, 260, 124, 147.2, 149, 151, ((150, 104, 66), (176, 128, 80), (196, 158, 104)), (0.10, 0.30), 0.2)
    for s in (132.6, 135.4):
        g.path([(148.2, s), (151, s + 0.2), (155, s - 0.6), (158, s - 2.4)], (108, 78, 74), 0.4, 120)
    for s in (-0.9, 0.9):
        g.path([(110.5 + s, 150), (112.5 + s, 140), (119 + s, 131), (120.5 + s, 121), (118 + s, 110)], (128, 92, 82), 0.45, 120)
    g.words("NO COCONUT, NO ENTRY", 151.0, 134, 0.62, PAINT, 190, turn=-90)

    # north lots
    _scatter(g, 200, 51, 33.4, 91, 36, (RED, CREAM, GOLD), (0.05, 0.12), 0.6)

    # the fans' function ground: red carpet, confetti, a chalk circle for the hero
    g.rect(61.8, 186.2, 66.2, 214, (170, 40, 44), 235)
    g.rect(62.1, 186.2, 62.35, 214, GOLD, 235)
    g.rect(65.65, 186.2, 65.9, 214, GOLD, 235)
    _scatter(g, 1500, 53, 169, 91, 200, (RED, GOLD, CREAM, (236, 110, 150), TEAL, (240, 150, 60)), (0.06, 0.15), 0.6)
    for pts in (((91, 173.5), (76, 173.5), (66, 175.5)), ((71, 168), (72, 176), (71.5, 190))):
        g.path(pts, (226, 196, 154), 1.8, 90)
    for i in range(3):                                      # arrows that beg you to use the ramp
        x = 68.4 + i * 2.2
        g.poly([(x, 171.9), (x + 1.1, 171.9), (x + 2.0, 173.5), (x + 1.1, 175.1), (x, 175.1), (x + 0.9, 173.5)], (250, 206, 70), 225)
        x = 70.6 + i * 2.2
        g.poly([(x, 127.4), (x + 1.1, 127.4), (x + 2.0, 129), (x + 1.1, 130.6), (x, 130.6), (x + 0.9, 129)], (250, 206, 70), 215)
        y = 148.8 - i * 2.2
        g.poly([(174.4, y), (174.4, y - 1.1), (176, y - 2.0), (177.6, y - 1.1), (177.6, y), (176, y - 0.9)], (232, 84, 50), 215)

    # south-east lot: a cricket pitch, chillies by the hundredweight, the potter
    g.disc(133, 183.5, 12.5, (150, 156, 96), 70, 12.5)
    for i in range(44):
        a0, a1 = i / 44 * 6.283, (i + 0.55) / 44 * 6.283
        g.line((133 + 12.5 * math.cos(a0), 183.5 + 12.5 * math.sin(a0)), (133 + 12.5 * math.cos(a1), 183.5 + 12.5 * math.sin(a1)), PAINT, 0.16, 220)
    g.rect(123, 182, 143, 185, (226, 196, 148), 235)
    g.rect(124, 182.5, 142, 184.5, (236, 210, 164), 235)
    for x, s in ((124.2, 1), (141.8, -1)):
        g.line((x, 181.6), (x, 185.4), PAINT, 0.13)
        g.line((x + s * 1.2, 181.6), (x + s * 1.2, 185.4), PAINT, 0.13)
        for k in (-0.25, 0, 0.25):
            g.disc(x, 183.5 + k, 0.09, (120, 74, 60))
    for k, (x, y, w, h, t) in enumerate(((114, 184, 2.6, 1.7, 6), (119.5, 189.5, 2.4, 1.7, -8), (113, 190, 2.2, 1.5, 12), (113.6, 196.5, 2.6, 1.7, -4),
                                         (120.6, 196.4, 2.4, 1.6, 10), (128, 201, 2.6, 1.8, -6), (122, 203.5, 2.2, 1.5, 5))):
        _mat(g, x, y, w, h, (210, 182, 124), CHILLI if k % 4 != 3 else ((240, 190, 60), (226, 164, 50)), t, k + 20)
    for x, y in L.POTS:
        g.disc(x, y, 1.3, (170, 104, 78), 90, 1.1, 0.5)
    for x, y in L.CRATES:
        g.disc(x, y, 1.4, (142, 100, 80), 90, 1.2, 0.5)


# -- the west: paddy ---------------------------------------------------------------
def _fields(g):
    r = g.r
    lo = -30.0
    g.rect(lo, 108.6, 33.4, 149.4, (164, 128, 96))
    kinds = {"wet": ((132, 176, 176), (104, 150, 78)), "young": ((116, 150, 128), (122, 168, 66)),
             "green": ((96, 128, 66), (128, 162, 62)), "ripe": ((176, 150, 70), (226, 192, 88))}
    plots = ((lo, 109.6, -9, 128, "green"), (-8, 109.6, 2.4, 119.4, "wet"), (-8, 120.4, 2.4, 131, "young"), (3.4, 109.8, 12.6, 119, "young"),
             (13.6, 109.8, 24.8, 118.4, "ripe"), (3.4, 120, 13, 130, "wet"), (14, 119.4, 32, 126.2, "green"),
             (lo, 129, -9, 149, "ripe"), (-8, 132, 5.4, 149, "green"), (6.4, 131, 19.6, 139.6, "ripe"), (6.4, 140.6, 19.6, 149, "wet"),
             (20.6, 135.6, 32.4, 149, "young"))
    for x0, y0, x1, y1, kind in plots:
        water, leaf = kinds[kind]
        jig = lambda: (r.random() - 0.5) * 0.7
        g.poly([(x0 + jig(), y0 + jig()), ((x0 + x1) / 2, y0 + jig()), (x1 + jig(), y0 + jig()), (x1 + jig(), (y0 + y1) / 2), (x1 + jig(), y1 + jig()),
                ((x0 + x1) / 2, y1 + jig()), (x0 + jig(), y1 + jig()), (x0 + jig(), (y0 + y1) / 2)], water)
        if kind in ("wet", "young"):                         # sky in the water
            for _ in range(int((x1 - x0) * (y1 - y0) / 9)):
                x, y = x0 + 1 + r.random() * (x1 - x0 - 2), y0 + 1 + r.random() * (y1 - y0 - 2)
                g.disc(x, y, 0.8 + r.random(), ((186, 212, 204), (244, 214, 168), (108, 150, 170))[r.integers(3)], 130, 0.3 + 0.3 * r.random(), 0.4, -45)
        step = {"wet": 0.95, "young": 0.72, "green": 0.55, "ripe": 0.55}[kind]
        y = y0 + 0.6
        while y < y1 - 0.4:
            x = x0 + 0.6
            while x < x1 - 0.4:
                X, Y, c = x + (r.random() - 0.5) * 0.2, y + (r.random() - 0.5) * 0.2, dim(leaf, 0.78 + 0.45 * r.random())
                k = 0.17 + 0.12 * r.random() + (0.06 if kind in ("green", "ripe") else 0)
                if g._seen(X, Y, 1):
                    g.line((X - k, Y - k), (X + k * 0.4, Y + k * 0.4), c, 0.15)
                    g.line((X + k, Y - k), (X, Y + k * 0.3), dim(c, 1.15), 0.12)
                x += step
            y += step
    g.path([(33.5, 119), (24, 118.9), (13.2, 119.5), (2.9, 119.8), (-8.6, 120)], (210, 176, 134), 0.9, 230)
    g.path([(33.5, 130.6), (30, 130.5), (30, 134.8), (20, 134.8), (20, 149.5)], (210, 176, 134), 1.0, 230)
    g.rect(25.2, 111, 32.6, 118.6, (204, 168, 126))
    g.rect(19.8, 126.4, 30.6, 135.2, (204, 168, 126))
    kolam(g, 28.5, 117.9, 0.8, 0, warm=(RED, GOLD))
    for x, y in L.PALMS:
        if x < 34 and 108 < y < 149:
            g.disc(x, y, 1.1, (188, 150, 112), 255, 1.0, 0.4)


# -- the beach ------------------------------------------------------------------------
def _net(g, x, y, w, h, turn, c):
    """A fishing net spread to dry."""
    a = math.radians(turn)
    P = lambda u, v: (x + (u * math.cos(a) - v * math.sin(a)), y + (u * math.sin(a) + v * math.cos(a)))
    edge = [P(math.cos(t) * w * (1 + 0.12 * math.sin(3 * t)), math.sin(t) * h * (1 + 0.1 * math.cos(4 * t))) for t in np.linspace(0, 6.283, 26)]
    g.poly(edge, c, 80)
    n = 13
    for i in range(-n, n + 1):
        t = i / n
        s = math.sqrt(max(0, 1 - t * t))
        g.line(P(t * w, -s * h), P(t * w, s * h), dim(c, 0.72), 0.07, 215)
        g.line(P(-s * w, t * h), P(s * w, t * h), dim(c, 0.72), 0.07, 215)
    g.path(edge + edge[:1], dim(c, 0.55), 0.14)
    for p in edge[::2]:
        g.disc(*p, 0.17, (244, 196, 70))


def _beach(g):
    r = g.r
    for _ in range(26):                                      # wandering footprints
        x, y, a = 169 + r.random() * 17, 45 + r.random() * 120, r.random() * 6.28
        for i in range(22):
            x, y, a = x + 0.62 * math.cos(a), y + 0.62 * math.sin(a), a + (r.random() - 0.5) * 0.3
            if 167.5 < x < 188.5:
                s = 0.16 if i % 2 else -0.16
                g.disc(x - s * math.sin(a), y + s * math.cos(a), 0.17, (182, 146, 118), 170, 0.10, 0, math.degrees(a))
    for x, y0, y1 in ((179.3, 103.2, 116), (184.3, 112.2, 124), (178.3, 125.2, 131)):       # where boats were dragged
        for s in (-0.5, 0.5):
            g.path([(x + s, y0), (x + s + 0.3, (y0 + y1) / 2), (x + s, y1)], (188, 152, 122), 0.3, 170)
    _net(g, 173.5, 101.2, 3.4, 2.2, 30, (70, 150, 150))
    _net(g, 180.2, 87.5, 3.6, 2.4, -20, (214, 116, 66))
    _net(g, 172.6, 125.6, 2.6, 1.8, 60, (84, 120, 160))
    _net(g, 183.5, 135, 3.4, 2.3, 10, (70, 150, 150))
    silver = ((206, 212, 206), (176, 188, 194), (232, 226, 206))
    _mat(g, 176, 86.5, 1.8, 1.3, (190, 150, 104), silver, 0, 40)
    _mat(g, 176.5, 113.6, 1.7, 1.2, (196, 160, 112), silver, 15, 41)
    g.words("MASS", 181, 72, 3.6, (178, 140, 114), 235, "segoeprb.ttf", turn=-90, stretch=1.0)     # written in the sand with a stick
    g.disc(181, 78.5, 0.9, (178, 140, 114), 120)
    _scatter(g, 260, 168, 45, 187, 170, (CREAM, (236, 190, 170), (150, 120, 104), (120, 140, 90)), (0.05, 0.12), 0.6)
    for y in np.arange(60, 160, 1.1):                         # the tide line: weed and husks
        x = 185.6 + math.sin(y * 0.4) * 0.9 + r.random() * 0.8
        g.rect(x - 0.2, y - 0.07, x + 0.2, y + 0.07, ((104, 112, 74), (130, 96, 78), (150, 128, 88))[r.integers(3)], 210, r.random() * 180)
    for x, y in ((190.5, 74), (188.6, 140)):
        for i in range(9):
            g.disc(x + r.random() * 2, y + r.random() * 3, 0.12, CLOTH[i % len(CLOTH)])
