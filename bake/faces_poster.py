"""The film poster and the two heroic close-ups. Run: python -m bake.faces_poster title reveal_face reveal_hair"""
from __future__ import annotations

import math
import sys

import numpy as np

from bake import oil, sdf
from bake.faces import portrait, sitter, tint, velu
from bake.faces_clay import render
from bake.faces_paint import bigger, c3, lerp, lum, ramp, smooth
from bake.sdf import View, rx, ry, rz, unit, view_light
from mass.assets import path

W, H = 1280, 720
FIRE = [(0.0, (0.30, 0.03, 0.20)), (0.25, (0.70, 0.10, 0.12)), (0.5, (0.98, 0.42, 0.06)), (0.75, (1.0, 0.78, 0.22)), (1.0, (1.0, 0.98, 0.80))]


def grid():
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    return X, Y


def put(img, rgb, a, x, y):
    """Paste rgb over img with its middle at (x, y), clipped to the picture."""
    h, w = a.shape
    x0, y0 = int(x - w / 2), int(y - h / 2)
    cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    cut = np.s_[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
    img[cy0:cy1, cx0:cx1] = lerp(img[cy0:cy1, cx0:cx1], rgb[cut], a[cut])


def thing(model, view, px, scale, light=None):
    shot = sdf.render(model, view, (px, px), scale, (0.5, 0.5), light=light or view_light(view, 0.4, 0.7, 0.6))
    return oil.shade(shot, ink=0.5), shot.alpha


def fireball(img, x, y, r, seed):
    X, Y = grid()
    n = oil.noise((H, W), r * 0.30, seed) * 0.6 + oil.noise((H, W), r * 0.12, seed + 1) * 0.4
    heat = 1.25 - np.hypot(X - x, (Y - y) * 1.1) / r + (n - 0.5) * 1.1
    return lerp(img, ramp(np.clip(heat, 0, 1), FIRE), smooth(0.02, 0.22, heat))


def poster_back():
    """Sky, villain, vehicles, coconuts and cow: everything behind Velu."""
    from bake import extras, vehicles
    X, Y = grid()
    cloud = oil.noise((H, W), 190, 3) * 0.6 + oil.noise((H, W), 70, 4) * 0.4
    t = np.clip(Y / 560 + (cloud - 0.5) * 0.5, 0, 1)
    img = ramp(t, [(0.0, (0.07, 0.05, 0.22)), (0.3, (0.24, 0.07, 0.34)), (0.55, (0.62, 0.14, 0.32)), (0.8, (0.95, 0.42, 0.16)), (1.0, (1.0, 0.76, 0.32))])
    ray = np.sin(np.arctan2(Y - 560, X - 780) * 22) * 0.5 + 0.5
    img = lerp(img, img * 1.25 + 0.05, smooth(0.5, 0.8, ray) * smooth(620, 300, Y) * 0.5)
    img = lerp(img, c3(0.06, 0.12, 0.24), smooth(640, 250, X) * 0.55)                     # quiet on the left
    # Kesavan, as large as the weather
    s = sitter("kesavan")
    right, up, ahead = s.view.basis
    r = render(s.clay, s.view, (560, 560), 176, (0.47, 0.56), [unit(right * a + up * b - ahead * c) for a, b, c in s.lights], 5, 24)
    seen = tint(r, s, 5)
    face = ramp(np.clip(lum(seen) * 1.35, 0, 1), [(0.0, (0.16, 0.03, 0.26)), (0.3, (0.50, 0.08, 0.32)), (0.6, (0.92, 0.34, 0.16)), (1.0, (1.0, 0.86, 0.46))])
    face = face * 0.72 + seen * 0.28
    fy, fx = np.mgrid[0:560, 0:560].astype(np.float32)
    put(img, face, r.alpha * smooth(470, 330, fy + 60 * (oil.noise((560, 560), 60, 7) - 0.5)), 1075, 262)
    # the road
    road = smooth(596, 612, Y + 10 * (cloud - 0.5))
    img = lerp(img, ramp(np.clip((X - 200) / 900 + (cloud - 0.5) * 0.4, 0, 1), [(0.05, 0.08, 0.18), (0.22, 0.10, 0.26), (0.72, 0.28, 0.16)]), road)
    img = fireball(img, 1130, 520, 190, 11)
    m, _ = vehicles.build("lorry", "drive", 0)
    put(img, *thing(m.turned(ry(-24) @ rx(16)), View(232, 6), 420, 38), 1150, 480)
    img = fireball(img, 1235, 590, 95, 15)
    m, _ = vehicles.build("auto", "velu" if False else "empty", 0)
    put(img, *thing(m.turned(ry(-22) @ rx(-12)), View(232, -4), 320, 74), 372, 400)
    for i in range(9):                                                                   # dust where it left the ground
        put(img, np.zeros((26, 150, 3), np.float32) + c3(0.95, 0.60, 0.30), np.full((26, 150), 0.14, np.float32), 170 + 12 * i, 470 + 9 * i)
    rng = np.random.default_rng(6)
    for i in range(34):                                                                  # coconuts, raining
        x, y, rad = rng.uniform(560, 1275), rng.uniform(-5, 560), rng.uniform(9, 25)
        if i % 6 == 0:
            x, y = rng.uniform(40, 560), rng.uniform(280, 400)
        yy, xx = np.mgrid[-1.3:1.3:64j, -1.3:1.3:64j].astype(np.float32)
        d = np.hypot(xx, yy)
        lit = np.clip(0.5 + 0.5 * xx - 0.45 * yy, 0, 1) * (0.8 + 0.4 * oil.noise((64, 64), 5, i))
        size = max(8, int(rad * 2.6))
        pick = np.linspace(0, 63, size).astype(int)
        put(img, ramp(lit, [(0.14, 0.04, 0.16), (0.36, 0.16, 0.12), (0.74, 0.44, 0.18), (1.0, 0.80, 0.42)])[pick][:, pick], smooth(1.05, 0.95, d)[pick][:, pick], x, y)
    m, _ = extras.cow("idle", 0)
    put(img, *thing(m, View(232, 6), 330, 104), 1130, 640)
    return np.clip(img, 0, 1)


def title():
    img = poster_back()
    back, _ = oil.paint(img, strokes=(30, 13, 6), seed=4, jitter=0.05, accent=0.03, relief=0.3, fuss=0.13, keep=0.25)
    s = velu(drop=-0.015)
    s.extra["wide_fade"] = True
    s.scale, s.centre = 150, (0.595, 0.545)
    big = oil.to_surface(bigger(back.astype(np.float32), 2))
    s.back = lambda p: p.paint.blit(big, (0, 0))
    return portrait(s, 1, seed=7, workers=5, size=(W, H), ground=(0.1, 0.1, 0.2))


def blast_lens(r, s, L, P):
    """An explosion, twice, in the aviators."""
    u, v = (np.abs(P[..., 1]) - 0.335) / 0.27, (P[..., 2] + 0.03) / 0.20
    h, w = u.shape
    n = oil.noise((h, w), 26, 5) * 0.6 + oil.noise((h, w), 11, 6) * 0.4
    heat = 1.10 - np.hypot(u * 1.05, (v + 0.15) * 1.0) + (n - 0.5) * 1.0
    sky = ramp(np.clip(v * 0.5 + 0.5, 0, 1), [(0.03, 0.02, 0.09), (0.16, 0.04, 0.18), (0.05, 0.10, 0.24), (0.30, 0.62, 0.70)])
    c = lerp(sky, ramp(np.clip(heat, 0, 1), FIRE), smooth(0.05, 0.30, heat))
    c = np.where((v < -0.62)[..., None], c3(0.05, 0.01, 0.08), c)
    return lerp(c, c3(1.0, 0.95, 0.85), smooth(0.05, 0.0, np.abs(v - 0.9 * u - 0.75)) * 0.6)


def reveal_face():
    s = velu(drop=-0.015)
    s.coats["lens"] = blast_lens
    s.view, s.scale, s.centre = View(203, 0), 262, (0.335, 0.56)
    s.lights = [(0.80, 0.42, 0.46), (-0.86, 0.30, -0.42), (-0.75, 0.05, 0.62)]

    def back(p):
        w, h = p.w, p.h
        p.splash([(0.03, 0.14, 0.24), (0.04, 0.26, 0.34), (0.10, 0.06, 0.26)], (w * 0.4, h * 0.5), (w * 0.9, h * 0.9), 260, (110, 200), (2.4, 4.4), -0.5, 0.25, 0.3)
        p.splash([(0.92, 0.36, 0.07), (0.80, 0.14, 0.16), (1.0, 0.66, 0.16), (0.60, 0.08, 0.20)], (w * 0.84, h * 0.5), (w * 0.26, h * 0.9), 170, (90, 170), (2.6, 4.6), -0.5, 0.18, 0.35)
        p.spatter([(1.0, 0.7, 0.2), (0.9, 0.2, 0.15)], (w * 0.7, h * 0.4), (w * 0.6, h * 0.8), 120, (3, 13))
    s.back = back
    return portrait(s, 1, seed=5, workers=5, size=(W, H), ground=(0.05, 0.12, 0.2))


def reveal_hair():
    s = velu(loose=16)
    s.view, s.scale, s.centre = View(28, 3), 262, (0.47, 0.90)
    s.lights = [(0.62, 0.42, -0.40), (-0.70, 0.45, -0.42), (-0.60, -0.1, 0.70)]
    s.rim = (1.0, 0.66, 0.20)

    def back(p):
        w, h = p.w, p.h
        cx, cy = w * 0.66, h * 0.36
        for rad, col, n in ((0.62, (0.62, 0.10, 0.22), 90), (0.50, (0.82, 0.20, 0.14), 80), (0.38, (0.95, 0.42, 0.08), 70), (0.27, (1.0, 0.64, 0.16), 50), (0.16, (1.0, 0.84, 0.40), 30), (0.06, (1.0, 0.98, 0.84), 16)):
            for i in range(n):
                a = i / n * 6.283 + p.rng.normal(0, 0.05)
                d = w * rad * p.rng.uniform(0.75, 1.1)
                p.dab(cx + math.cos(a) * d, cy + math.sin(a) * d, a, 130 if rad > 0.2 else 90, 330 if rad > 0.2 else 170, np.array(col) * p.rng.uniform(0.85, 1.1), 0.3)
    s.back = back
    return portrait(s, 1, seed=6, workers=5, size=(W, H), ground=(0.50, 0.10, 0.20))


def main(names):
    for n in names or ("title", "reveal_face", "reveal_hair"):
        rgb, _ = globals()[n]()
        oil.save(path("paint", n + ".jpg"), rgb)
        print("painted", n, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
