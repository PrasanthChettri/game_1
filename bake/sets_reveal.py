"""The hero arrives one body part at a time: THE FOOT and THE HAND, 1280x720 each."""
from __future__ import annotations

import math

import numpy as np

from bake import oil
from bake.sdf import Model, rx, ry, rz, unit, vec
from bake.sets_kit import (Eye, Set, ambient, bite, brush, edges, facing, grade, halo, planes, rgb3, screen, soften, stir)

W, H = 1280, 720
SKIN, GOLD = (0.62, 0.35, 0.20), (1.0, 0.70, 0.20)
HEAT = ((0.0, (0.10, 0.05, 0.20)), (0.22, (0.17, 0.17, 0.34)), (0.40, (0.42, 0.16, 0.22)), (0.58, (0.80, 0.33, 0.16)),
        (0.78, (0.98, 0.62, 0.28)), (1.0, (1.0, 0.90, 0.66)))


def ramp(x, stops):
    """Colour by lightness: how a banner painter turns light into orange and shade into violet."""
    at = [s for s, _ in stops]
    return np.stack([np.interp(x, at, [c[i] for _, c in stops]) for i in range(3)], -1).astype(np.float32)


def burst(shape, x, y, seed, warm, cool, rays=26, s=1.0):
    """Light exploding from a point behind the hero. Near abstract."""
    h, w = shape
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = (X - x) / (w * 0.5), (Y - y) / (w * 0.5)
    r, a = np.hypot(dx, dy), np.arctan2(dy, dx)
    rng = np.random.default_rng(seed)
    beam = np.interp((a + math.pi) / (2 * math.pi) * rays * 4 % (rays * 4), np.arange(rays * 4 + 1), np.append(b := rng.random(rays * 4), b[0]))
    n = oil.noise((h, w), 150 * s, seed)
    t = np.clip(r * 0.86 + (0.5 - beam) * 0.34 * np.clip(r * 2, 0, 1) + (n - 0.5) * 0.30, 0, 1)
    return ramp(t, tuple(zip(np.linspace(0, 1, len(warm) + len(cool)), (*warm, *cool)))), r, a


def sample(img, X, Y):
    h, w = img.shape[:2]
    return img[np.clip(Y, 0, h - 1).astype(int), np.clip(X, 0, w - 1).astype(int)]


def flesh(g, key, fill, rim, seed=0, warm=1.0):
    """Light a close-up: hot planes from `key`, teal and violet away from it, a burning edge from `rim`."""
    k = planes(np.clip(facing(g, key, 0.15) * (0.35 + 0.65 * g.ao), 0, 1), 4, 0.5, seed, g.z.shape[0] / 16)
    away = 1 - np.clip((g.nor * g.look).sum(axis=2), 0, 1)
    edge = np.clip(g.nor @ unit(rim), 0, 1) * away ** 0.9
    rgb = ambient(g, (0.30, 0.36, 0.62), (0.16, 0.24, 0.44), (0.62, 0.20, 0.24))
    rgb += g.alb * facing(g, fill, 0.2)[..., None] * rgb3(0.10, 0.34, 0.42) * g.ao[..., None]
    rgb += g.alb * k[..., None] * rgb3(1.75, 1.18, 0.66) * warm
    rgb += (0.16 + g.alb) * edge[..., None] * rgb3(1.7, 0.78, 0.26)
    return rgb, k


# -- the foot ------------------------------------------------------------------------
def foot_model():
    """A left foot about one unit long, heel at x=-0.42, toes at x=0.62; the big toe is on the viewer's side (+y)."""
    m = Model()
    s = SKIN
    m.limb((-0.34, 0, 0.21), (-0.24, 0, 0.24), 0.135, 0.13, s)                                     # heel
    m.limb((-0.20, -0.02, 0.21), (0.24, -0.06, 0.155), 0.125, 0.105, s, k=0.10)                      # outer edge
    m.limb((-0.18, 0.05, 0.27), (0.27, 0.10, 0.175), 0.115, 0.105, s, k=0.10)                        # arch
    m.limb((-0.16, 0.01, 0.42), (0.26, 0.05, 0.215), 0.115, 0.085, s, k=0.10)                        # instep
    m.blob((0.27, 0.115, 0.165), (0.12, 0.095, 0.095), None, s, k=0.07)                              # ball
    m.limb((-0.215, 0, 0.42), (-0.40, -0.05, 1.05), 0.118, 0.165, s, k=0.10)                         # shin
    m.limb((-0.40, -0.05, 1.05), (-0.56, -0.10, 1.75), 0.18, 0.24, s, k=0.10)
    m.limb((-0.335, 0, 0.30), (-0.44, -0.03, 0.82), 0.048, 0.07, s, k=0.07)                          # the tendon behind
    m.blob((-0.205, 0.105, 0.435), (0.058, 0.042, 0.058), None, s, k=0.05)                           # ankle bone
    for i, (x, y, L, r) in enumerate(((0.38, 0.140, 0.25, 0.080), (0.385, 0.030, 0.235, 0.056), (0.365, -0.050, 0.20, 0.051), (0.335, -0.120, 0.170, 0.047), (0.29, -0.185, 0.140, 0.046))):
        spread = (0.10, 0.03, -0.04, -0.11, -0.20)[i]
        a = vec(x - 0.10, y - spread * 0.05, 0.175)
        b = vec(x + L * 0.42, y + spread * L * 0.4, 0.190 if i else 0.170)
        c = vec(x + L, y + spread * L, 0.135)
        m.limb(a, b, r * 0.95, r * 0.92, s, k=0.035)
        m.limb(b, c, r * 0.92, r, s, k=0.020)
        m.blob(c + vec(r * 0.42, 0, r * 0.62), (r * 0.62, r * 0.62, r * 0.26), ry(28), (0.86, 0.60, 0.48), k=0.008, spec=0.9)   # nail
        m.limb(vec(x - 0.22, y * 0.8, 0.232 - 0.006 * i), a + vec(0.05, 0, 0.055), 0.016, 0.018, s, k=0.04)                        # sinew
    for p, q in (((-0.13, 0.085, 0.43), (0.05, 0.135, 0.30)), ((0.05, 0.135, 0.30), (0.17, 0.10, 0.275)), ((-0.26, 0.10, 0.62), (-0.13, 0.085, 0.43))):
        m.limb(p, q, 0.013, 0.012, s, k=0.035)                                                         # veins
    sole, strap = (0.24, 0.12, 0.10), (0.36, 0.15, 0.09)
    path = ((-0.38, 0, 0.17), (-0.20, 0, 0.155), (0.0, -0.01, 0.17), (0.18, -0.01, 0.20), (0.36, -0.005, 0.215), (0.52, 0.02, 0.19))
    for (p, q), (pq, qq) in zip(zip(path, path[1:]), (((0.0), (0.0)),) * 5):
        for z, c, dw in ((0.045, sole, 0.012), (0.082, (0.66, 0.40, 0.22), 0.0)):
            m.cone((p[0], p[1], z), (q[0], q[1], z), p[2] + dw, q[2] + dw, flat=0.16, axis=(0, 0, 1), color=c, k=0.0)
    def band(x, mid, wide, tall, lean, r):                                                          # leather over the foot, side to side
        pts = [vec(x + lean * math.cos(q), mid + wide * math.sin(q), 0.09 + tall * max(-0.1, math.cos(q))) for q in np.linspace(-1.68, 1.68, 13)]
        for shift in (-1, 0, 1):
            for p, q in zip(pts, pts[1:]):
                m.limb(p + vec(shift * r * 1.5, 0, -abs(shift) * r * 0.2), q + vec(shift * r * 1.5, 0, -abs(shift) * r * 0.2), r, r, strap if shift else (0.52, 0.24, 0.12), k=0.006, spec=0.5)
        return pts
    band(0.20, 0.020, 0.205, 0.225, -0.02, 0.026)
    back = band(-0.06, 0.012, 0.190, 0.385, 0.05, 0.026)
    m.box(back[9] + vec(0, 0.030, 0.012), (0.066, 0.016, 0.052), rx(-38), GOLD, round=0.012, spec=1.5)
    loop = [vec(0.03, 0.045, 0.440), vec(0.17, 0.060, 0.345), vec(0.32, 0.080, 0.275), vec(0.425, 0.085, 0.230), vec(0.445, 0.085, 0.09)]
    for p, q in zip(loop, loop[1:]):
        m.limb(p, q, 0.027, 0.025, strap, k=0.01, spec=0.5)
    m.blob(loop[2] + vec(0, 0, 0.018), (0.046, 0.046, 0.026), None, GOLD, k=0.0, spec=1.5)
    return m


def crown(seed=4):
    """The frozen splash: a ragged crown thrown out around the foot, and the drops that got away (centres, radii)."""
    m, rng = Model(), np.random.default_rng(seed)
    water, at, size, ring = (0.55, 0.62, 0.66), [], [], []
    n = 30
    for i in range(n):
        a = (i + rng.uniform(-0.3, 0.3)) / n * 2 * math.pi
        tall = 0.12 + 0.24 * rng.random() ** 1.4 + 0.22 * abs(math.cos(a)) ** 3
        if math.sin(a) > 0.2:                                                # keep the toes in view
            tall *= 1 - 0.62 * math.sin(a)
        out, side = vec(math.cos(a), math.sin(a), 0), vec(-math.sin(a), math.cos(a), 0) * rng.uniform(-0.12, 0.12)
        base = vec(0.10 + 0.74 * math.cos(a), 0.42 * math.sin(a), -0.03)
        reach = tall * rng.uniform(0.55, 0.95)
        pts = [base + out * reach * q ** 1.7 + side * q + vec(0, 0, tall * 1.15 * (1.25 * q - 0.25 * q * q)) for q in (0, 0.3, 0.55, 0.78, 1.0)]
        for p, q, ra, rb in zip(pts, pts[1:], (0.058, 0.036, 0.023, 0.015), (0.036, 0.023, 0.015, 0.008)):
            m.limb(p, q, ra, rb, water, k=0.045)
        ring.append(pts)
        for _ in range(int(rng.integers(2, 7))):
            q = rng.uniform(1.02, 1.75)
            p = base + out * reach * q ** 1.6 + side * q * 2 + vec(0, 0, tall * 1.2 * q) + rng.normal(0, 0.035, 3)
            if p[2] > 0.03 and p[1] < 0.62:
                at.append(p)
                size.append(0.006 + 0.020 * rng.random() ** 2.5)
    for one, two in zip(ring, ring[1:] + ring[:1]):                          # the sheet joining the tongues, sagging between them
        for k, r in ((0, 0.050), (1, 0.030), (2, 0.017)):
            mid = (one[k] + two[k]) / 2 - vec(0, 0, 0.02 * k)
            m.limb(one[k], mid, r, r * 0.8, water, k=0.05)
            m.limb(mid, two[k], r * 0.8, r, water, k=0.05)
    return m, np.array(at), np.array(size)


def foot(s=1.0, painted=True):
    w, h = int(W * s), int(H * s)
    cam = Eye((0.10, 4.4, 0.78), (0.10, 0, 0.78), (w, h), 2900 * s, centre=(610 * s, 118 * s))
    pose = rz(42)
    leg = foot_model().turned(pose)
    splash, at, size = crown()
    dry = Set()
    dry.model(leg, tag=2)
    g = dry.film(cam)
    key, fill, rim = (-0.62, 0.42, 0.66), (0.8, 0.5, 0.1), (0.75, -0.45, 0.55)
    warm = ((1.0, 0.93, 0.70), (1.0, 0.72, 0.32), (0.90, 0.42, 0.20), (0.62, 0.20, 0.26))
    cool = ((0.32, 0.13, 0.32), (0.10, 0.20, 0.30), (0.06, 0.10, 0.20))
    back, r, a = burst((h, w), 905 * s, 150 * s, 5, warm, cool, 22, s)
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    shore = 118 * s
    rng = np.random.default_rng(8)
    for x0, x1, tall, near_ in ((560, 680, 70, 0.30), (1030, 1100, 60, 0.26), (420, 575, 98, 0.50), (1090, 1190, 92, 0.46), (-10, 440, 170, 0.80), (1175, 1290, 170, 0.72)):
        wall = np.clip((X / s - x0) / 5, 0, 1) * np.clip((x1 - X / s) / 5, 0, 1) * np.clip((Y / s - (150 - tall)) / 4, 0, 1)      # the street, far behind
        cloth = np.clip((Y / s - 88) / 6, 0, 1) * np.clip((112 - Y / s) / 4, 0, 1)
        c = rgb3(0.24, 0.13, 0.30) * near_ + rgb3(0.92, 0.46, 0.22) * (1 - near_)
        c = c * (1 - cloth[..., None] * 0.55) + rgb3(*rng.uniform((0.4, 0.15, 0.15), (0.8, 0.5, 0.4))) * cloth[..., None] * 0.55
        back = back * (1 - wall[..., None] * near_) + c * wall[..., None] * near_
    lit, k = flesh(g, key, fill, rim, 3)
    tone = ramp(np.clip(lit.mean(axis=2) * 1.35, 0, 1), HEAT)
    skin = (np.abs(g.alb - rgb3(SKIN)).sum(axis=2) < 0.05)[..., None]
    lit = np.where(skin, lit * 0.5 + tone * 0.5, lit)
    lit += (g.spec * np.clip((g.nor * unit(unit(key) + vec(0, 1, 0))).sum(axis=2), 0, 1) ** 24)[..., None] * rgb3(1.6, 1.3, 0.9)
    ink = edges(g, 0.05, 1.0 * s)[..., None] * 0.55
    lit = lit * (1 - ink) + rgb3(0.12, 0.05, 0.16) * ink
    rgb = np.where(g.seen[..., None], lit, back)
    # the puddle: everything again, upside down, shaken by rings
    flip = np.diag(np.array((1, 1, -1), np.float32))
    wet = Set()
    wet.model(Model().merge(leg, rot=flip), tag=2)
    gm = wet.film(cam)
    under, _ = flesh(gm, (-0.62, 0.42, -0.66), (0.8, 0.5, -0.1), (0.75, -0.45, -0.55), 3)
    sky = sample(back, X, 2 * shore + 90 * s - Y * 0.75)
    mirror = np.where(gm.seen[..., None], under * 0.8, sky)
    P0, D = cam.rays(0, 0, w, h)
    D = D.reshape(h, w, 3)
    t = np.where(D[..., 2] < -1e-4, -P0[0, 2] / np.minimum(D[..., 2], -1e-4), 60)
    gx, gy = P0[0, 0] + t * D[..., 0], P0[0, 1] + t * D[..., 1]
    rr = np.hypot((gx - 0.10) / 1.0, (gy - 0.0) / 0.62)
    wave = np.sin(rr * 21 + 2.0 * oil.noise((h, w), 90 * s, 2)) * np.clip(1.9 - rr, 0, 1) * np.clip((rr - 0.45) * 4, 0, 1)
    wave += (oil.noise((h, w), 26 * s, 3) - 0.5) * 0.9
    pool = sample(mirror, X + wave * 12 * s, Y + wave * 9 * s)
    pool = soften(pool.astype(np.float32), 1.2 * s) * rgb3(0.80, 0.86, 0.98) + rgb3(0.02, 0.04, 0.07)
    pool = screen(pool, (np.clip(wave - 0.62, 0, 1) * 1.7)[..., None] * rgb3(1.0, 0.74, 0.42))
    pool = pool * (1 - 0.40 * np.clip(-wave, 0, 1)[..., None])
    grain = oil.noise((512, 512), 11, 11)
    lie = lambda k, q=0: grain[(gy * k + 200 + q).astype(int) % 512, (gx * k + 200 + q).astype(int) % 512]
    mud = np.clip((lie(16) + 0.6 * lie(43, 90) - 0.92) * 3.5 + np.clip(rr - 1.25, 0, 1.2) * 1.6 - np.clip(1.25 - rr, 0, 1) * 3, 0, 1)
    mud = soften(mud.astype(np.float32), 2.5 * s)[..., None] * 0.9
    path = np.exp(-((X - 905 * s) / ((120 + 0.35 * (Y / s - 118)) * s)) ** 2)[..., None]                    # the sun lies along the wet road
    earth = (rgb3(0.40, 0.20, 0.23) + rgb3(0.75, 0.42, 0.14) * path) * (0.75 + 0.45 * soften(lie(60).astype(np.float32), 1.2 * s))[..., None]
    pool = screen(np.clip(pool, 0, 1), path * np.clip(0.55 + wave * 0.5, 0, 1)[..., None] * rgb3(0.62, 0.40, 0.16))
    floor = pool * (1 - mud) + earth * mud
    ground = np.clip((Y - shore - 26 * s + 34 * s * (oil.noise((h, w), 130 * s, 21) - 0.5)) / (60 * s), 0, 1)[..., None]
    shadow = np.exp(-((np.hypot((gx - 0.12) / 0.62, (gy + 0.02) / 0.30)) ** 4))[..., None] * 0.55
    floor = floor * (1 - shadow) + rgb3(0.08, 0.07, 0.17) * shadow
    rgb = np.where(g.seen[..., None], rgb, back * (1 - ground) + floor * ground)
    # water in the air: see-through in the middle, bright at the rims
    for solid in (0.40, 0.25):
        air = Set()
        if solid == 0.40:
            air.model(splash, tag=3)
        else:
            air.balls(at, size, (0.55, 0.62, 0.66), 3, eyes=False)
        ga = air.film(cam)
        show = (ga.seen & (ga.z < np.where(g.seen, g.z, 1e9)))[..., None]
        n = ga.nor
        away = 1 - np.clip((n * ga.look).sum(axis=2), 0, 1)
        bend = sample(rgb, X + n[..., 0] * 70 * s, Y - n[..., 2] * 60 * s)
        glint = np.clip(n @ unit((-0.4, 0.62, 0.68)), 0, 1) ** 26 * 1.5 + np.clip(n @ unit((0.72, 0.12, 0.62)), 0, 1) ** 8 * 0.75
        body = bend * (1 - solid * 0.55) + rgb3(0.30, 0.50, 0.58) * solid * 0.50
        body = body * (1 - 0.28 * np.clip(-n[..., 2:3] + 0.2, 0, 1)) + away[..., None] ** 1.8 * rgb3(1.0, 0.72, 0.42) * 0.50
        body = screen(np.clip(body, 0, 1), np.clip(glint * 1.25, 0, 1)[..., None] * rgb3(1.0, 0.95, 0.82))
        rgb = np.where(show, body, rgb)
    rgb = screen(rgb, halo((h, w), 905 * s, 150 * s, 210 * s, 1.6)[..., None] * rgb3(0.60, 0.40, 0.18))
    vign = 1 - 0.35 * np.clip(np.hypot((X / w - 0.5) * 1.5, (Y / h - 0.5) * 1.3) - 0.45, 0, 1)
    rgb = grade(bite(rgb, 16 * s, 0.4) * vign[..., None], sat=1.08)
    if not painted:
        return rgb
    focus = np.where(g.seen, 1.0, 0.18)
    near = np.exp(-((X - 620 * s) / (620 * s)) ** 4 - ((Y - 500 * s) / (240 * s)) ** 4)
    focus = np.maximum(focus, near).astype(np.float32)
    return brush(stir(rgb, 0.08, 80 * s, 6), oil.blur(focus, 3 * s), strokes=(54, 27, 13, 6), scale=s, seed=4, accent=0.045)


# -- the hand ------------------------------------------------------------------------
def fist():
    """A fist about one unit wide, fingers and thumb towards the viewer (+y), forearm running down -z."""
    m, s = Model(), SKIN
    m.box((0.0, -0.02, -0.10), (0.41, 0.20, 0.36), None, s, round=0.17)
    m.blob((-0.02, -0.10, 0.12), (0.42, 0.20, 0.26), None, s, k=0.10)
    m.blob((0.30, 0.10, -0.32), (0.17, 0.17, 0.24), None, s, k=0.10)                                 # heel of the hand
    for i, (x, r, up, out) in enumerate(((-0.315, 0.116, 0.02, 0.0), (-0.105, 0.120, 0.055, 0.02), (0.105, 0.114, 0.035, 0.0), (0.300, 0.100, -0.03, -0.04))):
        knuckle = vec(x, -0.17 + out, 0.24 + up)
        pip = vec(x * 0.97, 0.27 + out, 0.285 + up)
        dip = vec(x * 0.94, 0.36 + out, -0.015 + up * 0.5)
        tip = vec(x * 0.90, 0.17 + out, -0.10)
        m.limb(knuckle, pip, r * 1.02, r * 1.0, s, k=0.045)
        m.limb(pip, dip, r * 0.98, r * 0.92, s, k=0.030)
        m.limb(dip, tip, r * 0.90, r * 0.80, s, k=0.030)
        m.blob(knuckle + vec(0, -0.03, 0.03), (r * 1.05, r * 1.0, r * 0.95), None, s, k=0.05)
        m.blob(pip + vec(0, 0.02, 0.03), (r * 0.94, r * 0.86, r * 0.80), None, s, k=0.04)              # the bony corner
        for z in (0.135, 0.165):                                                                       # creases across the joint
            m.limb(pip + vec(-r * 0.6, 0.108, z - 0.24), pip + vec(r * 0.6, 0.108, z - 0.24), 0.006, color=(0.32, 0.14, 0.12), k=0.0)
    m.limb((-0.34, 0.02, -0.38), (-0.44, 0.27, -0.14), 0.165, 0.125, s, k=0.09)                       # thumb
    m.limb((-0.44, 0.27, -0.14), (-0.235, 0.475, -0.045), 0.122, 0.112, s, k=0.035)
    m.limb((-0.235, 0.475, -0.045), (0.045, 0.485, -0.105), 0.110, 0.092, s, k=0.030)
    m.blob((-0.235, 0.50, -0.01), (0.105, 0.09, 0.095), None, s, k=0.04)
    m.blob((0.060, 0.560, -0.085), (0.072, 0.026, 0.056), rz(-6) @ ry(10), (0.74, 0.44, 0.32), k=0.012, spec=0.6)
    m.limb((0.0, -0.02, -0.42), (0.0, -0.04, -0.78), 0.225, 0.195, s, k=0.13)                          # wrist
    m.limb((0.0, -0.04, -0.78), (0.0, -0.10, -1.55), 0.205, 0.335, s, k=0.10)
    m.limb((0.0, -0.10, -1.55), (0.0, -0.14, -2.6), 0.335, 0.36, s, k=0.12)
    m.blob((-0.16, -0.02, -1.55), (0.22, 0.24, 0.50), None, s, k=0.12)
    for x, y in ((-0.045, 0.150), (0.055, 0.155)):                                                     # sinews of the wrist
        m.limb((x * 1.2, y, -0.46), (x, y + 0.02, -0.88), 0.022, 0.016, s, k=0.07)
        m.limb((x, y + 0.02, -0.88), (x * 1.5, y + 0.04, -1.25), 0.014, 0.008, s, k=0.08)
    for p, q in (((0.13, 0.13, -0.50), (0.10, 0.17, -0.95)), ((0.10, 0.17, -0.95), (0.18, 0.24, -1.45)), ((0.10, 0.17, -0.95), (-0.08, 0.26, -1.5)), ((-0.13, 0.17, -0.98), (-0.20, 0.24, -1.5))):
        m.limb(p, q, 0.010, 0.012, s, k=0.05)
    return m


def bangle():
    m = Model()
    ridges = lambda p: rgb3(GOLD) * (0.86 + 0.20 * (np.sin(np.arctan2(p[:, 1], p[:, 0]) * 34) > 0))[:, None]
    tilt = ry(9) @ rx(-10)
    m.ring((0.0, -0.03, -0.80), 0.292, 0.058, tilt, GOLD, spec=2.0)
    for dz, r in ((0.062, 0.022), (-0.062, 0.022)):
        m.ring(vec(0.0, -0.03, -0.80) + tilt @ vec(0, 0, dz), 0.300, r, tilt, ridges, spec=2.0)
    return m


def hand(s=1.0, painted=True):
    w, h = int(W * s), int(H * s)
    cam = Eye((0, 5.0, 0), (0, 0, 0), (w, h), 1960 * s, centre=(W / 2 * s, H / 2 * s))
    pose = ry(27) @ rz(24) @ rx(4)
    at = (0.24, 0, 0.17)
    st = Set()
    st.model(fist().turned(pose), at, 2)
    st.model(bangle().turned(pose), at, 3)
    sleeve = Model()
    yellow = (0.98, 0.66, 0.10)
    sleeve.tube((0, -0.10, -1.62), (0.0, -0.14, -3.0), 0.46, 0.62, color=yellow, round=0.06)
    sleeve.ring((0, -0.10, -1.65), 0.445, 0.045, None, (1.0, 0.76, 0.20), k=0.03)
    for i in range(6):
        a = i * 1.05
        sleeve.limb((0.46 * math.cos(a), -0.10 + 0.46 * math.sin(a), -1.7), (0.60 * math.cos(a + 0.3), -0.14 + 0.60 * math.sin(a + 0.3), -2.9), 0.04, 0.07, yellow, k=0.08)
    st.model(sleeve.turned(pose), at, 4)
    g = st.film(cam)
    key, fill, rim = (-0.48, 0.52, 0.70), (0.55, 0.65, -0.35), (0.80, -0.30, 0.30)
    lit, k = flesh(g, key, fill, rim, 5)
    tone = ramp(np.clip(lit.mean(axis=2) * 1.35, 0, 1), HEAT)
    lit = np.where((g.tag == 2)[..., None], lit * 0.5 + tone * 0.5, lit)
    # gold: reflects a painted sky rather than taking light
    n, look = g.nor, g.look
    refl = 2 * (n * look).sum(axis=2, keepdims=True) * n - look
    band = np.clip(0.5 + 0.5 * refl[..., 2] + 0.18 * np.sin(refl[..., 0] * 7), 0, 1)
    metal = ramp(band, ((0, (0.16, 0.05, 0.14)), (0.34, (0.46, 0.17, 0.10)), (0.50, (0.95, 0.52, 0.10)), (0.66, (1.0, 0.80, 0.30)), (0.80, (1.0, 0.97, 0.80)), (0.88, (0.95, 0.62, 0.18)), (1.0, (1.0, 0.88, 0.50))))
    lit = np.where((g.tag == 3)[..., None], metal * (0.55 + 0.45 * g.ao[..., None]), lit)
    lit += (g.spec * np.clip((n * unit(unit(key) + vec(0, 1, 0))).sum(axis=2), 0, 1) ** 26 * (g.tag == 2))[..., None] * rgb3(0.8, 0.62, 0.42)
    ink = edges(g, 0.05, 1.0 * s)[..., None] * 0.55
    lit = lit * (1 - ink) + rgb3(0.13, 0.04, 0.16) * ink
    p = cam.project((pose @ vec(-0.235, 0.18, -0.80) + vec(*at))[None])[0]                                 # where the flare sits
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    warm = ((1.0, 0.92, 0.66), (1.0, 0.66, 0.24), (0.92, 0.34, 0.16), (0.70, 0.13, 0.20))
    cool = ((0.36, 0.08, 0.30), (0.08, 0.22, 0.32), (0.04, 0.12, 0.20))
    back, r, a = burst((h, w), 800 * s, 250 * s, 9, warm, cool, 30, s)
    lines = np.clip(np.sin(a * 41 + 3 * np.sin(a * 7)) - 0.62, 0, 1) * np.clip(r * 1.6 - 0.45, 0, 1)          # speed lines
    back = screen(back, lines[..., None] * rgb3(1.0, 0.55, 0.22) * 0.9)
    rgb = np.where(g.seen[..., None], lit, back)
    d = np.hypot(X - p[0], Y - p[1]) / s
    b = np.arctan2(Y - p[1], X - p[0])
    star = sum(np.exp(-(np.abs(d * np.sin(b - q)) / (2.2 + 0.012 * L)) ** 1.2) * np.clip(1 - np.abs(d * np.cos(b - q)) / L, 0, 1) ** 1.4
               for q, L in ((0.10, 560), (0.10 + math.pi / 2, 330), (0.10 + math.pi / 4, 190), (0.10 - math.pi / 4, 190)))
    flare = np.clip(star * 1.1 + halo((h, w), p[0], p[1], 34 * s, 1.5) * 1.1 + halo((h, w), p[0], p[1], 150 * s, 2) * 0.42, 0, 1)
    rgb = screen(rgb, flare[..., None] * rgb3(1.0, 0.84, 0.52))
    vign = 1 - 0.35 * np.clip(np.hypot((X / w - 0.5) * 1.5, (Y / h - 0.5) * 1.3) - 0.45, 0, 1)
    rgb = grade(bite(rgb, 16 * s, 0.4) * vign[..., None], sat=1.08)
    if not painted:
        return rgb
    focus = np.maximum(np.where(g.seen, 1.0, 0.10), np.clip(flare * 1.5, 0, 1)).astype(np.float32)
    return brush(stir(rgb, 0.08, 80 * s, 6), oil.blur(focus, 3 * s), strokes=(54, 27, 13, 6), scale=s, seed=7, accent=0.045)
