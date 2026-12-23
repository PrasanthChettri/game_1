"""Paints the studio vault for the first-person reels: tileable walls, floor and ceiling, stage blood, and Peppu's own hands.

    python -m bake.vault            # everything, into assets/vault/
    python -m bake.vault wall       # only these

Every picture is drawn flat with pygame, then repainted in oil. Walls run on sideways without a seam;
the floor and ceiling run on both ways. Scale: PPM pixels to the metre.
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace

import numpy as np

from bake import oil, sdf, velu            # oil first: it tells pygame there is no window
import pygame

from mass.assets import path

PPM, ZOOM = 64, 2
S = PPM * ZOOM                             # drawing pixels per metre
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "godot", "assets", "fonts", "Anton-Regular.ttf")
HIGH = 3.4                                 # metres from floor to ceiling
CREAM, RED, INK = (214, 200, 164), (176, 44, 34), (30, 26, 38)
rng = np.random.default_rng


def canvas(w, h, colour):
    pygame.font.init()
    s = pygame.Surface((round(w * S), round(h * S)))
    s.fill(colour)
    return s


def box(s, x, y, w, h, colour, border=0):
    pygame.draw.rect(s, colour, (round(x * S), round(y * S), round(w * S), round(h * S)), border)


def words(s, text, x, y, tall, colour, tilt=0):
    img = pygame.font.Font(FONT, round(tall * S)).render(text, True, colour)
    img = pygame.transform.rotate(img, tilt)
    s.blit(img, img.get_rect(center=(round(x * S), round(y * S))))


def mottled(s, seed, amount=0.16, cell=70):
    """Pixels, with stains that wrap round sideways and downwards."""
    rgb = oil.to_arrays(s)[0].copy()
    h, w = rgb.shape[:2]
    stain = wrap(oil.noise((h + cell * 2, w + cell * 2), cell, seed)[..., None], cell * 2, cell * 2)
    return np.clip(rgb * (1 - amount + 2 * amount * stain), 0, 1)


def wrap(img, over_x, over_y=0):
    """Cut an image back by its overlap, fading the far edge into the near one so that the two meet."""
    if over_x:
        k = np.linspace(0, 1, over_x, dtype=np.float32)[None, :, None]
        near = img[:, -over_x:] * (1 - k) + img[:, :over_x] * k
        img = np.concatenate([near, img[:, over_x:-over_x]], 1)
    return wrap(img.swapaxes(0, 1), over_y).swapaxes(0, 1) if over_y else img


def paint(flat, seed, both=False, strokes=(22, 11, 5)):
    """Oil-paint a picture that repeats, so that it still does."""
    over = 64
    h, w = flat.shape[:2]
    wide = np.take(np.take(flat, range(w + over), 1, mode="wrap"), range(h + over * both), 0, mode="wrap")
    out, _ = oil.paint(wide, strokes=strokes, seed=seed, jitter=0.05, accent=0.03, relief=0.30, fuss=0.09)
    out = wrap(out, over, over * both)
    return oil.shrink(out, np.ones(out.shape[:2], np.float32), ZOOM)[0]


def shaded(rgb, top=0.45, bottom=0.40):
    """Darker where a wall meets the ceiling and the floor."""
    y = np.linspace(0, HIGH, rgb.shape[0], dtype=np.float32)[:, None, None]
    return rgb * (1 - top * np.exp(-y / 0.35)) * (1 - bottom * np.exp(-(HIGH - y) / 0.30))


# -- the vault: where Fresh P keeps other people's background scores ------------------------
def _reel(s, x, y, r, colour):
    at = (round(x * S), round(y * S))
    pygame.draw.circle(s, INK, at, round((r + 0.025) * S))
    pygame.draw.circle(s, colour, at, round(r * S))
    for k in range(5):
        a = k * 2 * np.pi / 5 + x
        pygame.draw.circle(s, INK, (at[0] + round(np.cos(a) * r * 0.55 * S), at[1] + round(np.sin(a) * r * 0.55 * S)), round(r * 0.20 * S))
    pygame.draw.circle(s, INK, at, round(r * 0.14 * S))


def _shelf(s, x, seed):
    r = rng(seed)
    box(s, x, 0.62, 2.5, 2.35, (44, 46, 60))
    for row in range(3):
        y = 0.70 + row * 0.76
        for k in range(4):
            if r.random() < 0.86:
                tin = ((168, 170, 168), (190, 150, 70), (120, 142, 146), (172, 84, 52))[r.integers(4)]
                _reel(s, x + 0.36 + k * 0.60, y + 0.35, 0.26, tin)
        box(s, x, y + 0.65, 2.5, 0.09, (128, 96, 62))
    box(s, x - 0.06, 0.58, 0.10, 2.44, (128, 96, 62))
    box(s, x + 2.46, 0.58, 0.10, 2.44, (128, 96, 62))


def _poster(s, x, y, name, back, title, stamp=""):
    box(s, x - 0.04, y - 0.04, 1.18, 1.68, INK)
    box(s, x, y, 1.10, 1.60, back)
    face = pygame.image.load(path("faces", name + ".png"))
    k = 1.10 * S / face.get_width()
    face = pygame.transform.smoothscale(face, (round(1.10 * S), round(face.get_height() * k)))
    s.blit(face, (round(x * S), round((y + 0.04) * S)), (0, 0, face.get_width(), round(1.24 * S)))
    box(s, x, y + 1.26, 1.10, 0.34, INK)
    words(s, title, x + 0.55, y + 1.43, 0.23, (248, 190, 60))
    if stamp:
        words(s, stamp, x + 0.55, y + 0.86, 0.42, (214, 30, 26), 18)


def wall():
    w = 16.0
    s = canvas(w, HIGH, (150, 148, 128))
    box(s, 0, 2.2, w, 1.2, (44, 88, 92))
    box(s, 0, 2.14, w, 0.09, (196, 142, 52))
    for k in range(8):                                        # steel panels
        box(s, k * 2.0, 0, 0.035, HIGH, (70, 70, 76))
        box(s, k * 2.0 + 0.035, 0, 0.025, HIGH, (196, 192, 170))
        for y in (0.25, 1.1, 1.95, 2.45, 3.1):
            pygame.draw.circle(s, (84, 82, 82), (round((k * 2 + 0.14) * S), round(y * S)), round(0.03 * S))
    box(s, 0, 0.16, w, 0.11, (156, 74, 44))                   # pipes along the top
    box(s, 0, 0.16, w, 0.035, (214, 128, 76))
    box(s, 0, 0.33, w, 0.06, (92, 104, 110))
    _shelf(s, 0.5, 1)
    _poster(s, 3.65, 0.55, "velu", (52, 116, 118), "HOT P", "FIRED")
    words(s, "NO MASS", 6.4, 0.88, 0.62, RED)
    words(s, "BEYOND THIS POINT", 6.4, 1.52, 0.30, INK)
    _shelf(s, 8.0, 2)
    words(s, "SILENCE!", 12.0, 0.86, 0.56, INK)
    words(s, "REALISM IN PROGRESS", 12.0, 1.42, 0.27, RED)
    _poster(s, 14.2, 0.55, "twin", (112, 110, 112), "FRESH P")
    return shaded(paint(mottled(s, 3), 11))


def tunnel():
    """Brick, for the basement under the projection rooms."""
    w, r = 16.0, rng(5)
    s = canvas(w, HIGH, (54, 34, 44))
    for row in range(17):
        for k in range(40):
            c = r.uniform(0.75, 1.15)
            colour = tuple(int(min(255, v * c)) for v in ((168, 82, 52), (146, 66, 54), (182, 104, 60))[r.integers(3)])
            x = (k * 0.4 + 0.2 * (row % 2)) % w
            for wrapped in (x, x - w):
                box(s, wrapped + 0.012, row * 0.2 + 0.012, 0.376, 0.176, colour)
    box(s, 0, 0.30, w, 0.16, (60, 104, 104))
    box(s, 0, 0.30, w, 0.05, (126, 176, 164))
    for k in range(4):
        box(s, k * 4.0 + 1.9, 0.24, 0.12, 0.28, (190, 140, 60))
    words(s, "PHYSICS ENDS HERE", 3.9, 1.45, 0.62, CREAM, 3)
    _poster(s, 7.4, 0.95, "kesavan", (150, 60, 40), "BASS BAWA")
    words(s, "99 FLOPS", 8.0, 0.66, 0.24, CREAM, -4)
    words(s, "TO THE CLIMAX  >>>", 11.6, 1.4, 0.62, (248, 190, 60), -2)
    _poster(s, 14.3, 0.75, "velu", (184, 48, 104), "S.T.D.")
    return shaded(paint(mottled(s, 8, 0.22), 21))


def floor():
    r = rng(2)
    s = canvas(4, 4, INK)
    for i in range(8):
        for k in range(8):
            c = r.uniform(0.88, 1.08)
            tile = (166, 150, 122) if (i + k) % 2 else (72, 74, 88)
            box(s, i * 0.5 + 0.008, k * 0.5 + 0.008, 0.484, 0.484, tuple(int(v * c) for v in tile))
    return paint(mottled(s, 4, 0.24, 64), 31, both=True)


def ceiling():
    s = canvas(4, 4, (74, 68, 78))
    for k in range(8):
        box(s, 0, k * 0.5, 4, 0.03, (34, 30, 42))
    for x in (0.0, 2.0):
        box(s, x, 0, 0.30, 4, (106, 78, 58))
        box(s, x, 0, 0.05, 4, (160, 120, 84))
    return paint(mottled(s, 6, 0.2, 64), 41, both=True)


def crate():
    s = canvas(1, 1, (168, 118, 66))
    for k in range(5):
        box(s, 0, k * 0.2, 1, 0.018, (74, 46, 34))
    for x, y, w, h in ((0, 0, 1, 0.11), (0, 0.89, 1, 0.11), (0, 0, 0.11, 1), (0.89, 0, 0.11, 1)):
        box(s, x, y, w, h, (202, 150, 88))
        box(s, x, y, w, h, (90, 58, 40), 3)
    words(s, "MANGO", 0.5, 0.41, 0.26, RED)
    words(s, "EXPORT QUALITY", 0.5, 0.66, 0.105, INK)
    return paint(mottled(s, 9, 0.12, 64), 51, strokes=(14, 7, 4))


def shutter():
    """The way out: 8 metres of rolling steel."""
    s = canvas(8, HIGH, (138, 142, 146))
    for k in range(17):
        box(s, 0, k * 0.2, 8, 0.05, (84, 88, 98))
        box(s, 0, k * 0.2 + 0.05, 8, 0.035, (196, 198, 194))
    words(s, "ROCKET TALKIES", 4, 1.25, 0.95, RED)
    words(s, "THIS WAY. HURRY. INTERVAL IS IN MINUTES.", 4, 2.15, 0.34, INK)
    return shaded(paint(mottled(s, 12), 61))


def blood():
    """Four splats in a square, 256 pixels each: bright red, wet, and fooling nobody. Returns (rgb, alpha)."""
    side = 512                                 # drawn at twice the size
    s = pygame.Surface((side * 2, side * 2), pygame.SRCALPHA)
    s.fill((214, 6, 16, 0))
    for k in range(4):
        dice, mid = rng(70 + k), np.array([side * (k % 2 + 0.5), side * (k // 2 + 0.5)])
        size = (92, 74, 104, 60)[k]
        shapes = [(mid + dice.normal(0, size * 0.34, 2), size * dice.uniform(0.5, 0.85)) for _ in range(9)]
        for i in range(17):                    # fingers, each thinning out to a drop
            way = 2 * np.pi * (i + dice.uniform(-0.35, 0.35)) / 17
            far, fat = dice.uniform(1.2, 2.25) * size, dice.uniform(0.09, 0.2) * size
            for step in np.linspace(0.3, 1, 26):
                shapes.append((mid + far * step * np.array([np.cos(way), np.sin(way)]), fat * (1.25 - step)))
            shapes.append((mid + far * np.array([np.cos(way), np.sin(way)]), fat * dice.uniform(0.6, 1.1)))
        for _ in range(13):                    # and some that got away
            way, far = dice.uniform(0, 2 * np.pi), min(dice.uniform(1.8, 2.7) * size, side * 0.45)
            shapes.append((mid + far * np.array([np.cos(way), np.sin(way)]), dice.uniform(4, 13)))
        for grow, shift, colour in ((1, 0, (188, 0, 22)), (0.86, -3, (240, 10, 16))):       # a darker rim below
            for at, r in shapes:
                pygame.draw.circle(s, colour, (at + (0, shift)).tolist(), max(2, r * grow))
        for at, r in shapes[:9:3]:             # where the lamp shows in it
            pygame.draw.ellipse(s, (255, 150, 138), (*(at - (r * 0.55, r * 0.6)).tolist(), r * 0.55, r * 0.2))
    rgb, a = oil.to_arrays(s)
    rgb, a = oil.paint(rgb, a, strokes=(16, 8, 5), seed=7, jitter=0.03, accent=0.0, relief=0.25, loose=0.5)
    return oil.shrink(rgb, a, 2)


# -- the only part of himself that Peppu can see ----------------------------------------------
HANDS = {"open": (55, dict(palm_r=1)), "fist": (20, dict())}      # name -> (turned about the forearm, pose)


def hand(name):
    """A right hand held up in front of the camera, 360 pixels to the metre. Returns (rgb, alpha)."""
    turn, pose = HANDS[name]
    R, wrist, elbow = sdf.rz(turn) @ sdf.ry(180), sdf.vec(0, 0, 0), sdf.vec(-0.07, 0.17, -0.55)
    m, j = sdf.Model(), SimpleNamespace(Rf_r=R, ha_r=wrist)
    m.limb(elbow, wrist, 0.082, 0.047, velu.SKIN, k=0.02)
    m.tube(elbow, elbow * 0.62, 0.135, 0.112, color=velu.SHIRT, k=0.02)
    m.ring(elbow * 0.06, 0.058, 0.018, R, velu.GOLD, spec=0.9)
    velu._hand(m, j, lambda key: float(pose.get(key, 0.0)), "r", 1)
    shot = sdf.render(m, sdf.View(0, 12), (360, 520), 720, (0.42, 0.42))
    rgb, a = oil.paint(oil.shade(shot, seed=7), shot.alpha, strokes=(20, 10, 5), seed=7)
    return oil.shrink(rgb, a, 2)


PICTURES = dict(wall=wall, tunnel=tunnel, floor=floor, ceiling=ceiling, crate=crate, shutter=shutter, blood=blood)


def make(name):
    img = hand(name[5:]) if name.startswith("hand_") else PICTURES[name]()
    oil.save(path("vault", name + ".png"), *(img if isinstance(img, tuple) else (img, None)))
    return name


if __name__ == "__main__":
    every = [*PICTURES, *(f"hand_{n}" for n in HANDS)]
    with ProcessPoolExecutor(8) as pool:
        for finished in pool.map(make, sys.argv[1:] or every):
            print(finished, "done", flush=True)
