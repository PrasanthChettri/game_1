"""The market street where Velu makes his entry: golden hour, seen side-on, one lane running off into the haze."""
from __future__ import annotations

import math

import numpy as np
import pygame

from bake import oil
from bake.rig import pose_joints
from bake.dress import SKINS, arms, head, legs, torso, wrap
from bake.sdf import Model, rx, ry, rz, unit, vec
from bake.sets_godown import coil, crate, field, paint_nuts, rope, sack
from bake.sets_kit import (Eye, Set, ambient, bite, brush, edges, facing, grade, halo, lamp, planes, rgb3, screen, shadows, stir)
from bake.stage import drawn
from mass.ui import font, sign_font

W, H = 1920, 720
VX, HORIZON = 650.0, 306.0                       # where the lane vanishes
FOCAL, TALL = 2000.0, 2.03                       # eye height; 150 px per metre at y=0, on row 610
EYE = (VX / 150, FOCAL / 150, TALL)
FRONT = -4.0                                     # the row of shops facing us
LANE = (EYE[0] - 1.75, EYE[0] + 1.70)
SUN = unit((-0.66, 0.50, 0.62))
CREAM, YELLOW, RED, BLUE, TEAL, GREEN = (250, 236, 206), (255, 208, 60), (196, 40, 32), (30, 62, 128), (22, 112, 112), (40, 110, 60)


def camera(s=1.0):
    return Eye(EYE, (EYE[0], 0, TALL), (int(W * s), int(H * s)), FOCAL * s, centre=(VX * s, HORIZON * s))


# -- drawn things ------------------------------------------------------------------
def words(text, size, color, language=None):
    f = sign_font(language, int(size)) if language else font("poster", int(size))
    return f.render(text, True, color) if f else font("poster", int(size)).render("", True, color)


def board(w, h, back, rows, edge=YELLOW):
    """A painted name board. rows: (text, language, size m, colour, x m or None for centred, y m, widest m)."""
    def draw(s, p):
        s.fill(back)
        pygame.draw.rect(s, edge, s.get_rect(), int(0.05 * p))
        for text, language, size, color, x, y, room in rows:
            drop, im = (words(text, size * p, c, language) for c in ((24, 16, 30), color))
            if im.get_width() > room * p:
                drop, im = (pygame.transform.smoothscale(i, (int(room * p), i.get_height())) for i in (drop, im))
            at = ((s.get_width() - im.get_width()) / 2 if x is None else x * p, y * p)
            s.blit(drop, (at[0] + 0.02 * p, at[1] + 0.025 * p))
            s.blit(im, at)
    return drawn(w, h, draw, 110)


def poster(kind):
    """Voltage Star, as the wall sees him. 1.1 x 1.6 m."""
    def draw(s, p):
        w, h = s.get_size()
        back, ray = (((230, 178, 48), (244, 206, 90)), ((36, 104, 122), (60, 140, 146)), ((150, 40, 84), (186, 66, 98)))[kind % 3]
        s.fill(back)
        q = lambda x, y: (w * 0.5 + x * p, h * 0.46 + y * p)
        for i in range(0, 18, 2):
            a = i / 18 * 2 * math.pi
            pygame.draw.polygon(s, ray, [q(0, 0), q(2 * math.cos(a), 2 * math.sin(a)), q(2 * math.cos(a + 0.35), 2 * math.sin(a + 0.35))])
        skin, light, dark = (150, 78, 46), (228, 138, 76), (30, 18, 40)
        shirt = ((190, 36, 40), (240, 176, 40), (240, 176, 40))[kind % 3]
        pygame.draw.ellipse(s, shirt, (*q(-0.52, 0.30), 1.04 * p, 0.8 * p))
        pygame.draw.polygon(s, skin, [q(-0.14, 0.15), q(0.16, 0.15), q(0.09, 0.56), q(-0.07, 0.56)])
        pygame.draw.ellipse(s, skin, (*q(-0.25, -0.34), 0.50 * p, 0.66 * p))
        pygame.draw.ellipse(s, light, (*q(-0.23, -0.28), 0.34 * p, 0.58 * p))
        pygame.draw.polygon(s, dark, [q(-0.28, -0.08), q(-0.31, -0.30), q(-0.20, -0.46), q(0.05, -0.56), q(0.34, -0.60), q(0.42, -0.47), q(0.30, -0.36), q(0.28, -0.08), q(0.22, -0.20), q(-0.20, -0.22)])
        for x in (-0.13, 0.12):
            pygame.draw.ellipse(s, dark, (*q(x - 0.11, -0.12), 0.22 * p, 0.15 * p))
            pygame.draw.line(s, (250, 220, 150), q(x - 0.05, -0.08), q(x + 0.03, -0.09), max(1, int(0.02 * p)))
        for x in (-1, 1):
            pygame.draw.polygon(s, dark, [q(0, 0.07), q(x * 0.12, 0.05), q(x * 0.31, -0.08), q(x * 0.24, 0.09), q(x * 0.10, 0.135), q(0, 0.115)])
        head_, foot = (("VOLTAGE STAR", "ENTRY!"), ("VOLTAGE STAR", "100th DAY"), ("SECOND HALF", "SOON"))[kind % 3]
        for text, size, y, color in ((head_, 0.19, 0.03, CREAM), (foot, 0.36, 1.13, YELLOW if kind % 3 else RED)):
            im = words(text, size * p, color)
            if im.get_width() > w * 0.94:
                im = pygame.transform.smoothscale(im, (int(w * 0.94), im.get_height()))
            sh = im.copy()
            sh.fill((24, 16, 30, 255), special_flags=pygame.BLEND_RGBA_MULT)
            s.blit(sh, ((w - im.get_width()) / 2 + 3, y * p + 3))
            s.blit(im, ((w - im.get_width()) / 2, y * p))
        pygame.draw.rect(s, (236, 224, 196), s.get_rect(), max(2, int(0.03 * p)))
    return drawn(1.1, 1.6, draw, 150)


def plaster(color, seed):
    """Old limewash: damp from below, sun-bleached above, patches where it fell off."""
    big, mid, fine = field(70, seed), field(24, seed + 1), field(6, seed + 2)

    def tex(u, v):
        n, m, f = big(u + 20, v + 20, 30), mid(u + 20, v + 20, 40), fine(u + 20, v + 20, 60)
        out = rgb3(color) * (0.82 + 0.26 * m + 0.10 * f)[:, None]
        damp = np.clip(1.0 - v / 1.1 + (m - 0.5) * 1.6, 0, 1)[:, None] * 0.55
        out = out * (1 - damp) + rgb3(0.46, 0.34, 0.33) * damp
        bare = np.clip((n - 0.74 + 0.10 * (f - 0.5)) * 9, 0, 1)[:, None] * 0.55
        return out * (1 - bare) + rgb3(0.62, 0.34, 0.24) * bare
    return tex


def goods(kind, w, h):
    """The back wall of a shop: shelves crammed with one kind of thing."""
    def draw(s, p):
        r = np.random.default_rng(kind + 3)
        s.fill((66, 44, 58))
        bright = ((206, 60, 60), (236, 170, 60), (60, 140, 140), (230, 120, 140), (120, 80, 150), (240, 226, 190), (90, 140, 70))
        rows = int(h / 0.52)
        for i in range(rows):
            y = (i + 1) * h / rows * p
            x = 0.05 * p
            while x < w * p:
                c = bright[int(r.integers(7))]
                if kind == 0:                                        # bolts of cloth
                    b = r.uniform(0.10, 0.17) * p
                    pygame.draw.rect(s, c, (x, y - 0.44 * p, b, 0.44 * p))
                    pygame.draw.rect(s, tuple(v // 2 for v in c), (x + b * 0.7, y - 0.44 * p, b * 0.3, 0.44 * p))
                elif kind == 1:                                      # tins and jars
                    b, t = r.uniform(0.12, 0.22) * p, r.uniform(0.2, 0.36) * p
                    pygame.draw.rect(s, c, (x, y - t, b * 0.9, t))
                    pygame.draw.rect(s, (230, 220, 190), (x, y - t * 0.65, b * 0.9, t * 0.3))
                else:                                                # vegetables in baskets
                    b = r.uniform(0.34, 0.5) * p
                    c = ((220, 60, 40), (110, 150, 60), (240, 160, 50), (120, 60, 120))[int(r.integers(4))]
                    for _ in range(16):
                        pygame.draw.circle(s, tuple(int(v * r.uniform(0.75, 1.1)) if v < 230 else v for v in c), (x + b * (0.1 + 0.8 * r.random()), y - p * (0.16 + 0.12 * r.random())), int(0.055 * p))
                    pygame.draw.rect(s, (150, 104, 60), (x, y - 0.17 * p, b * 0.95, 0.17 * p))
                x += b + 0.02 * p
            pygame.draw.rect(s, (112, 72, 52), (0, y - 0.03 * p, w * p, 0.06 * p))
    return drawn(w, h, draw, 80)


def shutter(w, h, seed):
    """A folding wooden window."""
    def draw(s, p):
        c = ((44, 104, 104), (128, 62, 44), (62, 92, 70))[seed % 3]
        s.fill((236, 216, 180))
        W_, H_ = s.get_size()
        pygame.draw.rect(s, (40, 26, 46), (0.08 * p, 0.08 * p, W_ - 0.16 * p, H_ - 0.16 * p))
        for k in (0, 1):
            x = 0.08 * p + k * (W_ - 0.16 * p) / 2
            pygame.draw.rect(s, c, (x + 2, 0.08 * p, (W_ - 0.16 * p) / 2 - 4, H_ - 0.16 * p))
            for i in range(int(H_ / (0.09 * p)) - 2):
                pygame.draw.line(s, tuple(v // 2 for v in c), (x + 0.06 * p, (0.16 + i * 0.09) * p), (x + (W_ - 0.16 * p) / 2 - 0.06 * p, (0.16 + i * 0.09) * p), max(1, int(0.02 * p)))
    return drawn(w, h, draw, 80)


# -- models ------------------------------------------------------------------------
def bananas(n=6, ripe=True):
    """A hanging stem of bananas; the origin is its top."""
    m = Model()
    c = ((0.92, 0.70, 0.14), (0.80, 0.66, 0.16)) if ripe else ((0.48, 0.58, 0.16), (0.60, 0.62, 0.18))
    m.limb((0, 0, 0.10), (0, 0, -0.15 * n), 0.035, 0.02, (0.40, 0.42, 0.18))
    for i in range(n):
        z, big = -0.10 - 0.145 * i, 1 - 0.07 * abs(i - n * 0.4)
        for k in range(8):
            a = k / 8 * 2 * math.pi + i * 0.5
            d = vec(math.cos(a), math.sin(a), 0)
            m.limb(vec(0, 0, z) + d * 0.04, vec(0, 0, z - 0.02) + d * 0.15 * big, 0.026, 0.036, c[(k + i) % 2], k=0.0)
            m.limb(vec(0, 0, z - 0.02) + d * 0.15 * big, vec(0, 0, z + 0.09) + d * 0.20 * big, 0.036, 0.014, c[(k + i) % 2], k=0.02)
    m.blob((0, 0, -0.15 * n - 0.10), (0.05, 0.05, 0.10), None, (0.42, 0.10, 0.22))
    return m


def wheel(r=0.36):
    m, iron, wood = Model(), (0.20, 0.17, 0.26), (0.60, 0.30, 0.18)
    m.ring((0, 0, 0), r, 0.032, rx(90), iron)
    m.ring((0, 0, 0), r - 0.05, 0.022, rx(90), wood)
    for i in range(8):
        a = i * math.pi / 4
        m.limb((0, 0, 0), ((r - 0.05) * math.cos(a), 0, (r - 0.05) * math.sin(a)), 0.018, color=wood)
    m.rod((0, -0.06, 0), (0, 0.08, 0), 0.06, (0.86, 0.64, 0.22), round=0.02)
    return m


def cart(st, x, y, tag):
    """The fruit cart. There is always a fruit cart."""
    m, wood = Model(), (0.36, 0.46, 0.44)
    m.box((0, 0, 0.80), (0.86, 0.46, 0.045), None, (0.62, 0.40, 0.24), round=0.015)
    m.box((0, 0.45, 0.88), (0.88, 0.025, 0.10), None, wood, round=0.012)
    for sx in (-1, 1):
        m.box((sx * 0.86, 0, 0.88), (0.025, 0.46, 0.10), None, wood, round=0.012)
        m.limb((sx * 0.62, 0.36, 0.78), (sx * 0.62, 0.36, 0.36), 0.035, color=(0.42, 0.26, 0.18))
        m.limb((sx * 0.62, -0.36, 0.78), (sx * 0.62, -0.36, 0.36), 0.035, color=(0.42, 0.26, 0.18))
    m.limb((0.86, 0.30, 0.82), (1.25, 0.30, 0.98), 0.026, color=(0.42, 0.26, 0.18))
    m.limb((0.86, -0.30, 0.82), (1.25, -0.30, 0.98), 0.026, color=(0.42, 0.26, 0.18))
    m.limb((1.25, 0.32, 0.98), (1.25, -0.32, 0.98), 0.028, color=(0.42, 0.26, 0.18))
    m.limb((-0.30, -0.30, 0.8), (-0.30, -0.30, 2.45), 0.022, color=(0.86, 0.80, 0.66))
    st.model(m, (x, y, 0), tag)
    for sx in (-0.62, 0.62):
        for sy in (0.44, -0.40):
            st.model(wheel(), (x + sx, y + sy, 0.36), tag)
    st.quad((x - 0.88, y + 0.478, 0.79), (1.76, 0, 0), (0, 0, 0.19), board(1.76, 0.19, (22, 112, 112), [("SWEET LIKE MY EMI", None, 0.15, YELLOW, None, 0.0, 1.7)]), tag + 1, n=(0, 1, 0))
    rng = np.random.default_rng(3)
    piles = ((-0.56, ((0.98, 0.62, 0.12), (0.96, 0.48, 0.12)), 0.078, 0.36), (0.02, ((0.80, 0.14, 0.12), (0.66, 0.10, 0.16)), 0.066, 0.42), (0.56, ((0.60, 0.70, 0.18), (0.78, 0.74, 0.22)), 0.074, 0.34))
    for cx, pal, r, tall in piles:
        c = []
        for k in range(8):
            z = k * r * 1.35
            half = 0.29 * (1 - z / (tall + 0.10))
            if half < 0.04:
                break
            for gx in np.arange(-half, half + 0.01, r * 1.9):
                for gy in np.arange(-half * 1.35, half * 1.35 + 0.01, r * 1.9):
                    c.append((x + cx + gx + rng.normal(0, 0.008), y + gy + rng.normal(0, 0.008), 0.845 + r + z))
        st.balls(np.array(c), r, paint_nuts(len(c), pal, int(cx * 10 + 30)), tag, seed=int(cx * 10 + 40), eyes=False, rough=0.08)
    cloth = Model()                                                          # striped umbrella
    top, n = vec(-0.30, -0.30, 2.50), 12
    stripe = lambda p: np.where((np.floor(np.arctan2(p[:, 1], p[:, 0]) / (2 * math.pi) * n).astype(int) % 2 == 0)[:, None], rgb3(0.86, 0.20, 0.16), rgb3(0.95, 0.88, 0.72))
    cloth.blob(top - vec(0, 0, 0.18), (1.05, 1.05, 0.42), None, stripe)
    cloth.box(top - vec(0, 0, 0.98), (1.4, 1.4, 0.80), None, (0.5, 0.1, 0.1), cut=True)
    cloth.blob(top + vec(0, 0, 0.26), 0.05, None, (0.95, 0.75, 0.3))
    st.model(cloth, (x, y, 0), tag)
    st.model(bananas(4), (x + 0.42, y + 0.25, 1.98), tag)
    m = Model()
    m.limb((-0.30, -0.30, 2.30), (0.42, 0.25, 2.06), 0.014, color=(0.5, 0.4, 0.3))
    st.model(m, (x, y, 0), tag)


def basket(st, x, y, z, palette, seed, r=0.045, wide=0.30, tag=50):
    m = Model()
    weave = lambda p: rgb3(0.66, 0.46, 0.26) * (0.72 + 0.34 * ((np.sin(np.arctan2(p[:, 1], p[:, 0]) * 22) * np.sin(p[:, 2] * 110)) > 0))[:, None]
    m.tube((0, 0, 0), (0, 0, 0.24), wide * 0.78, wide, color=weave, round=0.02)
    m.ring((0, 0, 0.24), wide - 0.01, 0.026, None, (0.56, 0.36, 0.20))
    st.model(m, (x, y, z), tag)
    rng = np.random.default_rng(seed)
    n = int(1.1 * (wide / r) ** 2)
    a, d = rng.random(n) * 2 * math.pi, np.sqrt(rng.random(n)) * wide * 0.92
    c = np.stack([x + d * np.cos(a), y + d * np.sin(a), z + 0.25 + 0.55 * (wide - d) * rng.uniform(0.75, 1.0, n)], 1)
    st.balls(c, r, paint_nuts(n, palette, seed), tag, seed=seed, eyes=False, rough=0.1)


def person(kind, pose):
    """Somebody far off in the lane."""
    j, m = pose_joints(pose), Model()
    skin, cloth = SKINS[kind % 4], ((0.92, 0.88, 0.78), (0.76, 0.22, 0.34), (0.25, 0.42, 0.50))[kind % 3]
    legs(m, j, skin)
    wrap(m, j, cloth, hem=1.8)
    torso(m, j, ((0.45, 0.58, 0.66), (0.90, 0.60, 0.25), (0.86, 0.84, 0.76))[kind % 3])
    arms(m, j, skin, (0.6, 0.6, 0.6))
    head(m, j, skin, quiff=0, moustache=0)
    if kind == 1:                                                            # a basket on her head
        m.tube(j.head + vec(0, 0, 0.17), j.head + vec(0, 0, 0.40), 0.20, 0.30, color=(0.62, 0.42, 0.24))
    return m


def bicycle():
    m, c = Model(), (0.10, 0.30, 0.30)
    for x in (-0.52, 0.52):
        m.ring((x, 0, 0.34), 0.32, 0.018, rx(90), (0.16, 0.14, 0.22))
    for a, b in (((-0.52, 0.34), (-0.12, 0.82)), ((-0.12, 0.82), (0.34, 0.80)), ((-0.52, 0.34), (0, 0.32)), ((0, 0.32), (-0.14, 0.92)), ((0, 0.32), (0.34, 0.80)), ((0.52, 0.34), (0.32, 0.98))):
        m.limb((a[0], 0, a[1]), (b[0], 0, b[1]), 0.02, color=c)
    m.limb((0.32, -0.24, 1.0), (0.32, 0.24, 1.0), 0.018, color=(0.6, 0.6, 0.66))
    m.blob((-0.15, 0, 0.95), (0.13, 0.08, 0.04), None, (0.40, 0.20, 0.14))
    return m


# -- the street ----------------------------------------------------------------------
def road(x0, y1):
    big, mid, fine = field(80, 23), field(26, 24), field(5, 25)

    def tex(u, v):
        x, y = u + x0, y1 - v
        n, m, f = big(u + 40, v + 40, 20), mid(u + 40, v + 40, 26), fine(u + 40, v + 40, 44)
        out = rgb3(0.74, 0.54, 0.36) * (0.82 + 0.22 * m + 0.10 * f)[:, None]
        tar = np.clip((n - 0.40) * 5 + (m - 0.5), 0, 1)[:, None] * 0.62
        out = out * (1 - tar) + rgb3(0.47, 0.42, 0.46) * (0.85 + 0.25 * m)[:, None] * tar
        for k in (-0.9, 0.75):                                              # cart ruts running up the lane
            rut = np.clip(1 - np.abs(x - EYE[0] - k - 0.2 * np.sin(y * 0.6)) / 0.12, 0, 1) * (y < -1.0)
            out = out * (1 - 0.22 * rut)[:, None]
        litter = (f > 0.93) & (m > 0.55)
        return np.where(litter[:, None], rgb3(0.86, 0.74, 0.50), out)
    return tex


def awning(st, x0, x1, y, z, reach, drop, a, b, tag, along="x", stripe=0.30):
    """A cloth roof on bamboo. along='x': hangs off the front row; along='y': off a side of the lane, reach may be negative."""
    a, b = rgb3(a), rgb3(b)
    mid = field(20, tag)

    def tex(u, v):
        c = np.where((u % (2 * stripe) < stripe)[:, None], a, b) * (0.80 + 0.34 * mid(u + 3, v + 3, 40))[:, None]
        edge = v < 0.05
        return np.where(edge[:, None], c * 0.6, c)
    fringe = lambda u, v: np.dstack([np.where((u % (2 * stripe) < stripe)[:, None], a, b)[None], (v > 0.10 * np.abs(np.sin(u / stripe * math.pi * 2)))[None, :, None]])[0].astype(np.float32)
    if along == "x":
        n = unit((0, drop, reach))
        st.quad((x0, y + reach, z - drop), (x1 - x0, 0, 0), (0, -reach, drop), tex, tag, n=n)
        st.quad((x0, y + reach, z - drop - 0.24), (x1 - x0, 0, 0), (0, 0, 0.24), fringe, tag, n=(0, 1, 0))
    else:
        n = unit((drop * np.sign(reach), 0, abs(reach)))
        st.quad((y + reach, x0, z - drop), (0, x1 - x0, 0), (-reach, 0, drop), tex, tag, n=n)
        st.quad((y + reach, x0, z - drop - 0.22), (0, x1 - x0, 0), (0, 0, 0.22), fringe, tag, n=(np.sign(reach), 0, 0))


def shop(st, x0, x1, color, sign, kind, cloth, tag, seed, opening=(0.35, 2.55), upper=True):
    """One shopfront in the front row: plinth, dark room full of goods, name board, awning, first floor."""
    w, y = x1 - x0, FRONT
    wall = plaster(color, seed)
    lo, hi = opening
    st.block((x0, y, 0), (x1, y + 0.45, 0.24), top=(0.66, 0.56, 0.52), y=(0.52, 0.42, 0.44), x=(0.50, 0.40, 0.42), tag=tag)
    st.quad((x0, y, 0), (lo, 0, 0), (0, 0, hi), wall, tag, n=(0, 1, 0))
    st.quad((x1 - lo, y, 0), (lo, 0, 0), (0, 0, hi), wall, tag, n=(0, 1, 0))
    st.quad((x0, y, hi), (w, 0, 0), (0, 0, 8 - hi), lambda u, v: wall(u, v + hi), tag, n=(0, 1, 0))
    st.quad((x0, y - 2.0, 0.24), (w, 0, 0), (0, 0, hi), goods(kind, w, hi), tag + 1, n=(0, 1, 0))
    st.quad((x0 + lo, y, 0.24), (0, -2.0, 0), (0, 0, hi), (0.42, 0.34, 0.42), tag + 1, n=(1, 0, 0))
    st.quad((x1 - lo, y, 0.24), (0, -2.0, 0), (0, 0, hi), (0.42, 0.34, 0.42), tag + 1, n=(-1, 0, 0))
    st.quad((x0, y, 0.24), (w, 0, 0), (0, -2.0, 0), (0.46, 0.34, 0.36), tag + 1, n=(0, 0, 1))
    st.quad((x0 + 0.15, y + 0.10, 2.98), (w - 0.3, 0, 0), (0, 0, 0.86), sign, tag + 2, n=(0, 1, 0))
    st.block((x0 + 0.13, y, 2.95), (x1 - 0.13, y + 0.09, 3.88), top=(0.4, 0.3, 0.3), x=(0.3, 0.2, 0.25), tag=tag)
    awning(st, x0 + 0.1, x1 - 0.1, y, 2.92, 1.35, 0.42, *cloth, tag + 3)
    for x in (x0 + 0.14, x1 - 0.14):
        m = Model()
        m.limb((0, 0, 0), (0, 0, 2.52), 0.032, color=(0.62, 0.48, 0.28))
        st.model(m, (x, y + 1.30, 0), tag + 3)
    if upper:
        n = max(1, int(w / 2.3))
        for i in range(n):
            cx = x0 + (i + 0.5) * w / n
            st.quad((cx - 0.55, y + 0.03, 4.15), (1.1, 0, 0), (0, 0, 1.4), shutter(1.1, 1.4, seed + i), tag, n=(0, 1, 0))


def scene():
    st = Set()
    st.quad((-8, 9, 0), (32, 0, 0), (0, -75, 0), road(-8, 9), 1, n=(0, 0, 1))
    shop(st, -2.6, LANE[0], (0.36, 0.60, 0.60), board(4.78, 0.86, RED, [("TAILOR TIGHT-FIT", None, 0.52, YELLOW, 1.52, 0.10, 2.95)]), 0,
         ((0.20, 0.44, 0.46), (0.86, 0.80, 0.64)), 10, 1)
    shop(st, LANE[1], 10.55, (0.84, 0.56, 0.44), board(4.2, 0.86, GREEN, [("GREENS & GRAVY", None, 0.46, YELLOW, 1.95, 0.14, 2.15), ("காய்கறி", "tamil", 0.36, CREAM, 0.62, 0.16, 1.25)]), 2,
         ((0.76, 0.24, 0.20), (0.88, 0.74, 0.52)), 20, 2)
    # a wall of posters, then a tea shop at the right edge
    wall = plaster((0.52, 0.50, 0.64), 5)
    st.quad((10.55, FRONT, 0), (2.75, 0, 0), (0, 0, 8), wall, 30, n=(0, 1, 0))
    st.block((10.55, FRONT, 0), (13.3, FRONT + 0.3, 0.24), top=(0.62, 0.54, 0.52), y=(0.5, 0.42, 0.44), tag=30)
    for i, (x, z, k) in enumerate(((10.68, 1.35, 0), (11.84, 1.30, 1), (10.72, 3.05, 1), (11.88, 3.0, 2))):
        st.quad((x, FRONT + 0.02, z), (1.1, 0, 0.03 * (-1) ** i), (-0.044 * (-1) ** i, 0, 1.6), poster(k), 31, n=(0, 1, 0))
    st.quad((13.05, FRONT + 0.02, 1.2), (0.22, 0, 0), (0, 0, 1.4), poster(0)[:, 100:130], 31, n=(0, 1, 0))
    shop(st, 13.3, 18.0, (0.90, 0.72, 0.40), board(4.4, 0.86, BLUE, [("XEROX &", None, 0.34, CREAM, 0.16, 0.03, 1.2), ("COFFIN BOX", None, 0.44, YELLOW, 0.16, 0.33, 1.5)]), 1,
         ((0.30, 0.30, 0.50), (0.90, 0.66, 0.34)), 40, 6)
    # the lane, both sides, running away
    rng = np.random.default_rng(6)
    tint = ((0.90, 0.68, 0.46), (0.50, 0.66, 0.62), (0.80, 0.52, 0.48), (0.86, 0.80, 0.62), (0.56, 0.54, 0.68))
    fabric = ((0.90, 0.60, 0.22), (0.72, 0.22, 0.24), (0.24, 0.50, 0.50), (0.90, 0.84, 0.66), (0.42, 0.52, 0.30), (0.66, 0.30, 0.44))
    for side, x, n in ((0, LANE[0], 1), (1, LANE[1], -1)):
        y = FRONT
        k = side
        while y > -58:
            deep, tall = rng.uniform(4.0, 6.0), rng.uniform(5.0, 8.4) if y < -8 else 9.0
            c = tint[(k * 2 + side) % 5]
            st.quad((x, y, 0), (0, -deep, 0), (0, 0, tall), plaster(c, 40 + k + 9 * side), 60, n=(n, 0, 0))
            for j in range(2):
                yy = y - (j + 0.2) * deep / 2
                st.quad((x + 0.02 * n, yy, 0.2), (0, -deep * 0.36, 0), (0, 0, 2.1), (0.17, 0.12, 0.22), 61, n=(n, 0, 0))
                st.quad((x + 0.03 * n, yy - 0.2, 4.0), (0, -1.1, 0), (0, 0, 1.3), shutter(1.1, 1.3, k + j), 60, n=(n, 0, 0))
            q = int(rng.integers(6))
            awning(st, y - deep + 0.3, y - 0.3, x, 2.75 + rng.uniform(-0.1, 0.25), n * rng.uniform(0.75, 1.15), 0.42, fabric[q], fabric[(q + 3) % 6], 62, "y", 0.35)
            if rng.random() < 0.75:                                          # a sign sticking out
                back = (RED, BLUE, TEAL, GREEN)[int(rng.integers(4))]
                word, lang = ((("ചായ", "malayalam"), ("பூ", "tamil"), ("పండ్లు", "telugu"), ("ಹೂವು", "kannada"))[(k + side * 2) % 4])
                st.quad((x + n * 0.05 - (0.95 if n < 0 else 0), y - 1.4, 3.25), (0.95, 0, 0), (0, 0, 0.62), board(0.95, 0.62, back, [(word, lang, 0.34, CREAM, None, 0.03, 0.85)]), 63, n=(0, 1, 0))
            y -= deep + rng.uniform(0, 0.4)
            k += 1
    for i, (dx, y, pal) in enumerate(((-1.28, -5.4, ((0.80, 0.14, 0.10),)), (-1.25, -6.6, ((0.93, 0.66, 0.16),)), (1.25, -5.6, ((0.40, 0.56, 0.18),)), (1.28, -7.0, ((0.95, 0.52, 0.14),)), (-1.25, -9.0, ((0.60, 0.20, 0.40),)), (1.2, -9.6, ((0.9, 0.8, 0.5),)))):
        basket(st, EYE[0] + dx, y, 0, pal, 60 + i, wide=0.34)
    for kind, x, y, t, p in ((1, -0.45, -15.0, 90, dict(leg_l=18, leg_r=-16, knee_r=20, arm_l=10)), (0, 0.55, -21.0, -90, dict(leg_l=-14, leg_r=18, knee_l=22)),
                             (2, -0.7, -27.0, 90, dict(leg_l=12, leg_r=-12)), (0, 0.9, -12.0, 170, dict(arm_l=40, elb_l=70, twist=10))):
        st.model(person(kind, p), (EYE[0] + x, y, 0), 64, turn=t)
    for i, y in enumerate((-9.0, -14.5, -21.0, -29.0)):                      # bunting across the lane
        r = np.random.default_rng(i)
        for k in range(13):
            t = (k + 0.5) / 13
            x, z = LANE[0] + (LANE[1] - LANE[0]) * t, 4.35 + 0.2 * (i % 2) - 1.6 * t * (1 - t)
            c = fabric[int(r.integers(6))]
            tri = lambda u, v, c=c: np.dstack([np.broadcast_to(rgb3(c), (len(u), 3))[None], (np.abs(u - 0.11) < v * 0.40)[None, :, None]])[0].astype(np.float32)
            st.quad((x, y, z - 0.27), (0.22, 0, 0), (0, 0, 0.27), tri, 65, n=(0, 1, 0))
        st.model(rope((LANE[0], y, 4.35 + 0.2 * (i % 2)), (LANE[1], y, 4.35 + 0.2 * (i % 2)), 0.4, 0.014), (0, 0, 0), 65)
    # goods on the front steps
    for i, (x, z, pal, r) in enumerate(((6.5, 0.24, ((0.85, 0.20, 0.12), (0.72, 0.12, 0.10)), 0.05), (7.25, 0.24, ((0.48, 0.18, 0.40), (0.36, 0.12, 0.32)), 0.06), (9.95, 0.24, ((0.88, 0.60, 0.30), (0.78, 0.46, 0.26)), 0.055))):
        basket(st, x, FRONT + 0.22, z, pal, 70 + i, r)
    st.model(sack(8, False), (1.95, FRONT + 0.35, 0.05), 51, turn=12)
    st.model(crate(), (13.0, FRONT + 0.60, 0), 51, turn=-6)
    basket(st, 13.0, FRONT + 0.55, 0.5, ((0.93, 0.66, 0.16), (0.95, 0.55, 0.12)), 77, 0.06)
    for i, (x, z) in enumerate(((6.55, 2.42), (7.15, 2.46), (9.55, 2.44), (10.1, 2.42))):
        st.model(bananas(6 + i % 2, i % 3 != 1), (x, FRONT + 1.05, z), 52, turn=20 * i)
    # shirts on a rail outside the tailor
    m = Model()
    m.limb((-2.3, 0, 2.30), (2.3, 0, 2.30), 0.02, color=(0.6, 0.48, 0.3))
    for i, x in enumerate(np.arange(-2.0, 1.9, 0.44)):
        c = ((0.86, 0.30, 0.34), (0.90, 0.82, 0.62), (0.24, 0.46, 0.56), (0.52, 0.30, 0.52), (0.36, 0.52, 0.36))[i % 5]
        m.tube((x, 0, 2.17), (x, 0, 1.52 + 0.06 * (i % 3)), 0.15, 0.185, flat=0.34, axis=(0, 1, 0), color=c, k=0.0, round=0.03)
        for s in (-1, 1):
            m.tube((x + s * 0.12, 0, 2.13), (x + s * 0.27, 0, 1.86), 0.062, 0.078, flat=0.5, axis=(0, 1, 0), color=c, k=0.05, round=0.02)
        m.limb((x, 0, 2.18), (x, 0, 2.30), 0.008, color=(0.5, 0.5, 0.6))
    st.model(m, (0.1, FRONT + 1.0, 0.06), 53)
    st.model(bicycle(), (0.3, FRONT + 0.85, 0), 54, turn=4)
    cart(st, 8.52, -2.75, 70)
    # the electricity pole and its opinions
    m, iron = Model(), (0.38, 0.34, 0.42)
    m.limb((0, 0, 0), (0, 0, 6.5), 0.10, 0.075, iron)
    for z in (4.05, 4.55):
        m.box((0, 0, z), (0.62, 0.05, 0.045), None, iron, round=0.01)
        for x in (-0.55, -0.3, 0.3, 0.55):
            m.blob((x, 0, z + 0.10), (0.04, 0.04, 0.07), None, (0.86, 0.80, 0.70))
    m.box((0.02, 0.13, 3.35), (0.17, 0.08, 0.24), None, (0.62, 0.60, 0.52), round=0.02)
    for i in range(5):
        m.ring((0.02 * math.sin(i * 3), 0.10, 3.86 + 0.02 * i), 0.20 + 0.025 * math.sin(i * 2.1), 0.011, rx(90 + 9 * i) @ ry(12 * math.sin(i * 1.7)), (0.10, 0.08, 0.16))
    px, py = LANE[1] + 0.22, FRONT + 0.95
    st.model(m, (px, py, 0), 80)
    for i, (dx, z, x2, z2, sag) in enumerate(((-0.55, 4.18, -4.0, 4.35, 0.35), (-0.3, 4.18, -4.0, 4.05, 0.50), (0.3, 4.18, 18.0, 4.25, 0.55), (0.55, 4.18, 18.0, 4.5, 0.38), (0.1, 3.9, 10.6, 3.95, 0.16), (-0.1, 3.95, 1.0, 3.95, 0.30))):
        st.model(rope((px + dx, py, z), (x2, py - 0.1 * i, z2), sag, 0.013, (0.12, 0.09, 0.18)), (0, 0, 0), 81)
    st.quad((-30, -80, -5), (80, 0, 0), (0, 0, 45), (1.0, 0.86, 0.56), 9, glow=1.0, n=(0, 1, 0))
    return st


def light(st, g, s):
    """Golden hour: hot raking sun from the left, violet under every awning, gold dust filling the lane."""
    h, w = g.z.shape
    x, y, z = g.pos[..., 0], g.pos[..., 1], g.pos[..., 2]
    ground = g.tag == 1
    g.alb = np.clip(stir(g.alb, 0.10, 60 * s, 4), 0.03, 1)
    rgb = ambient(g, (0.46, 0.44, 0.68), (0.27, 0.31, 0.56), (0.52, 0.27, 0.26))
    # tall things out of the picture on the left throw broken shade over the road
    u, v = x - y * SUN[0] / SUN[1] * 0.0 - z * SUN[0] / SUN[2], y - z * SUN[1] / SUN[2]
    fringe = (oil.noise((256, 256), 9, 7)[np.clip(((v + 8) * 13).astype(int) % 256, 0, 255), np.clip(((u + 8) * 9).astype(int) % 256, 0, 255)] - 0.5) * 1.5
    shade = 1 - 0.85 * np.clip((np.sin(u * 0.62 + v * 0.35 + 1.9) + fringe * 0.7 - 0.05) * 2.5, 0, 1) * np.clip((y + 3.6) * 1.2, 0, 1)
    sun = shadows(st, g, SUN, 60, skip=(9, 81)) * planes(facing(g, SUN, 0.05), 3, 0.5, 2) * shade
    lane = np.clip((-y - 5) / 6, 0, 1) * ((x > LANE[0] - 0.02) & (x < LANE[1] + 0.02))
    rgb += g.alb * (sun * np.where(ground, 0.86, 1.0) * (1 - 0.4 * lane))[..., None] * rgb3(1.95, 1.18, 0.50)
    rgb += g.alb * (np.clip(g.nor @ unit((0, -0.9, 0.35)), 0, 1) * lane)[..., None] * rgb3(1.6, 1.0, 0.45)
    for at, reach, k in (((0.0, FRONT - 1.0, 2.3), 1.5, 1.2), ((8.3, FRONT - 1.0, 2.35), 1.6, 1.5), ((15.0, FRONT - 1.0, 2.3), 1.4, 1.2)):
        rgb += g.alb * lamp(g, at, reach, 0.3)[..., None] * rgb3(1.15, 0.66, 0.30) * k
    rim = np.clip(g.nor @ unit((-0.4, -0.7, 0.5)), 0, 1) * (1 - np.clip((g.nor * g.look).sum(axis=2), 0, 1)) ** 1.5
    rgb += (0.15 + g.alb) * (rim * ~ground)[..., None] * rgb3(1.0, 0.56, 0.24) * 0.6
    far = 1 - np.exp(-np.clip(-y - 5.0, 0, 90) / 25)
    gold = rgb3(1.02, 0.70, 0.36) * (0.62 + 0.38 * far[..., None]) + rgb3(0, 0.02, 0.10) * (1 - far[..., None])
    rgb = rgb * (1 - far[..., None]) + gold * far[..., None]
    rgb = np.where(g.tag[..., None] == 9, rgb3(1.04, 0.80, 0.46) * (1.0 - 0.06 * np.clip(z / 20, 0, 1)[..., None]), rgb)
    line = edges(g)[..., None] * 0.45 * (1 - far[..., None]) * (g.tag != 9)[..., None]
    rgb = rgb * (1 - line) + rgb3(0.12, 0.06, 0.18) * line
    glow = halo((h, w), VX * s, (HORIZON - 40) * s, 170 * s, 1.7)
    rgb = screen(rgb, glow[..., None] * rgb3(0.60, 0.36, 0.12))
    Y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    X = np.linspace(-1, 1, w, dtype=np.float32)[None, :, None]
    rgb = rgb * (1 - 0.25 * np.clip(Y - 0.85, 0, 1) / 0.15) * (1 - 0.22 * np.clip(np.abs(X) - 0.6, 0, 1) / 0.4)
    return grade(bite(rgb, 14 * s, 0.40), sat=1.05)


def bazaar(s=1.0, painted=True):
    st = scene()
    g = st.film(camera(s))
    rgb = light(st, g, s)
    if not painted:
        return rgb
    y = g.pos[..., 1]
    focus = np.where(g.tag == 1, 0.12, np.clip(1.1 - np.clip(-y - 6, 0, 30) / 26, 0.45, 1)).astype(np.float32)
    focus[(g.tag >= 70) & (g.tag < 80)] = 1.0
    out = brush(rgb, oil.blur(focus, 2 * s), scale=s, seed=9)
    letters = 0.32 * np.isin(g.tag, (12, 22, 42, 31, 71)).astype(np.float32)[..., None]
    return out * (1 - letters) + rgb * letters
