"""Draws a Picture: the godown, marks on the floor, shadows, and everyone from back to front."""
import functools
import math
import random

import pygame

from mass import assets, ui
from mass.brawl.space import FLOOR, LANE, PPM, SCROLL, clamp
from mass.scene import SIZE

NEAR_SCROLL = 2700 - SIZE[0]
SHADE = (34, 18, 54)                 # shadows are violet
# When a brush stroke follows Velu's hand: anim -> (stroke, x, z of its middle in metres)
STROKES = {"light1": ("slap", 0.45, 1.20), "light2": ("back", 0.15, 1.12), "light3": ("kick", 0.05, 1.05),
           "heavy": ("huge", 0.50, 1.00), "launch": ("rise", 0.05, 1.20)}


def draw(screen, picture, camera, shake=(0, 0), now=0.0):
    """now is real time, for things that move while the fight is stopped."""
    _backdrop(screen, camera.scroll, shake)
    place = lambda x, y, z=0.0: camera.place(x, y, z, shake)      # noqa: E731
    _marks(screen, picture, place, now)
    for a in picture.actors:
        if a.z < 6:
            _shadow(screen, a, place)
    for a in picture.actors:
        _actor(screen, a, place, picture.still, now)
    if picture.stars:
        _stars(screen, place(*picture.stars), now)


def draw_near(screen, camera, shake=(0, 0)):
    """The dark shapes nearest the viewer."""
    x = -round(camera.scroll * NEAR_SCROLL / SCROLL) + shake[0] * 2
    for strip, y in _near_strips():
        screen.blit(strip, (x, y + shake[1]))


# -- the set -----------------------------------------------------------------------
def _backdrop(screen, scroll, shake):
    img = assets.painting("godown")
    x = -clamp(round(scroll) - shake[0], 0, SCROLL)
    if shake[1]:
        screen.blit(img, (x, 0))                                  # so that shaking never shows the edge
    screen.blit(img, (x, shake[1]))


@functools.lru_cache(maxsize=1)
def _near_strips():
    """Only the rows that hold anything: the middle of that painting is empty."""
    img, strips = assets.painting("godown_near"), []
    for top, bottom in ((0, 360), (360, 720)):
        r = img.subsurface((0, top, img.get_width(), bottom - top)).get_bounding_rect(8)
        if r.h:
            strips.append((img.subsurface((0, top + r.y, img.get_width(), r.h)), top + r.y))
    return strips


# -- marks on the floor ---------------------------------------------------------------
def _marks(screen, p, place, now):
    if p.lane:
        x, y, face = p.lane
        sx, sy = place(x, y)
        end = SIZE[0] + 40 if face > 0 else -40
        w = abs(end - sx)
        if w > 80:
            glow = 95 + 25 * (int(now * 10) % 3)
            band = ui.swash((int(w) // 40 * 40, 64), ui.RED, glow, 1)
            screen.blit(band, (min(sx, end), sy - 34))
            for i in range(4):
                ax = sx + face * (110 + 130 * i + (now * 260) % 130)
                pygame.draw.polygon(screen, ui.GOLD, ((ax, sy - 16), (ax + face * 26, sy), (ax, sy + 16), (ax + face * 9, sy)))
    for x, y, left, falling in p.aims:
        sx, sy = place(x, y)
        near = 1 - clamp(left / 1.0, 0, 1)
        blob = _blob(int(40 + 60 * near) // 6 * 6, 130)
        screen.blit(blob, blob.get_rect(center=(sx, sy)))
        r = int(34 + 70 * (1 - near))
        color = ui.RED if left < 0.35 else ui.ORANGE
        pygame.draw.ellipse(screen, color, (sx - r, sy - r * 0.45, 2 * r, r * 0.9), 4 if falling else 3)
    screen.set_clip((0, FLOOR - 26, SIZE[0], SIZE[1]))               # waves stay on the floor
    for x, y, r, share in p.rings:
        sx, sy = place(x, y)
        for k, color, wide in ((1.0, ui.CREAM, 5), (0.93, ui.ORANGE, 9), (0.82, SHADE, 5)):
            rx, ry = r * k * PPM, r * k * LANE / 1.2
            box = pygame.Rect(sx - rx, sy - ry, 2 * rx, 2 * ry)
            if rx > 12 and ry > 12:
                pygame.draw.ellipse(screen, color, box, max(2, int(wide * (1.3 - share) * (1 + 0.35 * r))))
    screen.set_clip(None)


@functools.lru_cache(maxsize=64)
def _blob(w, alpha):
    """A soft pool of shadow, w pixels across."""
    n = 48
    dot = pygame.Surface((n, n), pygame.SRCALPHA)
    for i in range(n // 2, 0, -1):
        pygame.draw.circle(dot, (*SHADE, int(alpha * min(1.0, 2.0 * (1 - i / (n / 2))))), (n // 2, n // 2), i)
    return pygame.transform.smoothscale(dot, (max(4, w), max(3, int(w * 0.30))))


@functools.lru_cache(maxsize=3)
def _halo(step):
    """Light around a coconut that can hurt, or be slapped: they are thrown in front of a mountain of coconuts."""
    n = 120 + 14 * step
    dot = pygame.Surface((60, 60), pygame.SRCALPHA)
    for i in range(30, 0, -1):
        k = 1 - i / 30
        pygame.draw.circle(dot, (255, int(190 + 60 * k), int(70 + 150 * k), int(235 * k)), (30, 30), i)
    return pygame.transform.smoothscale(dot, (n, n))


def _shadow(screen, a, place):
    if a.fade < 0.3:
        return
    sx, sy = place(a.x, a.y)
    if not -200 < sx < SIZE[0] + 200:
        return
    wide = 60 if a.sheet == "brawl_props" else 190 if a.anim in ("down", "fall") else 240 if "kesavan" in a.sheet else 165
    high = max(0.0, a.z)
    blob = _blob(max(12, int(wide * (1 - 0.13 * high)) // 8 * 8), max(40, int(165 - 26 * high)) // 10 * 10)
    screen.blit(blob, blob.get_rect(center=(sx, sy)))


# -- people and coconuts ------------------------------------------------------------------
@functools.lru_cache(maxsize=96)
def _glowing(sheet, anim, index, left):
    s = assets.sheet(sheet)
    img, off = s.frame(anim, (index + 0.5) / s.spec.anims[anim].fps, flip=left)
    img = img.copy()
    img.fill((105, 78, 48), special_flags=pygame.BLEND_RGB_ADD)
    return img, off


@functools.lru_cache(maxsize=96)
def _turned(sheet, anim, index, left, step):
    """A frame spun about the body's middle (0.95 m up), step twenty-fourths of a turn."""
    s = assets.sheet(sheet)
    img, (ox, oy) = s.frame(anim, (index + 0.5) / s.spec.anims[anim].fps, flip=left)
    mid = pygame.Vector2(img.get_width() / 2 + ox, img.get_height() / 2 + oy + 0.95 * PPM)
    out = pygame.transform.rotozoom(img, step * 15, 1.0)
    mid = mid.rotate(-step * 15)
    return out, (mid.x - out.get_width() / 2, mid.y - 0.95 * PPM - out.get_height() / 2)


def _actor(screen, a, place, still, now):
    sx, sy = place(a.x, a.y, a.z)
    if not -320 < sx < SIZE[0] + 320 or sy < -260 or a.fade <= 0.02:
        return
    s = assets.sheet(a.sheet)
    i = s.index(a.anim, a.t)
    if a.spin:
        img, (ox, oy) = _turned(a.sheet, a.anim, i, a.left, round(a.spin * 24) % 24)
    elif a.hot:
        img, (ox, oy) = _glowing(a.sheet, a.anim, i, a.left)
        if still:
            sx += 6 * math.sin(now * 150)
    else:
        img, (ox, oy) = s.frame(a.anim, a.t, flip=a.left)
    if a.glow:
        halo = _halo(int(now * 12) % 3)
        screen.blit(halo, halo.get_rect(center=(sx, sy)))
    speed = math.hypot(a.vx, a.vz)
    if not still and a.fade == 1 and (speed > 7 and a.anim == "tumble" or a.sheet == "brawl_props" and speed > 9 or a.anim == "charge"):
        for k in (3, 2, 1):                                        # where he was a moment ago
            vx = (-9 if a.left else 9) if a.anim == "charge" else a.vx
            img.set_alpha(105 - 26 * k)
            screen.blit(img, (sx + ox - vx * PPM * 0.016 * k, sy + oy + a.vz * PPM * 0.016 * k))
    img.set_alpha(int(255 * a.fade))
    screen.blit(img, (sx + ox, sy + oy))
    img.set_alpha(255)
    if a.sheet == "velu_brawl" and a.anim in STROKES:
        _stroke(screen, a, s, sx, sy)


def _stroke(screen, a, sheet, sx, sy):
    since = a.t - sheet.contact(a.anim) + 0.045
    if 0 <= since < 0.19:
        kind, x, z = STROKES[a.anim]
        img = _brush(kind, int(since / 0.19 * 5), a.left)
        screen.blit(img, img.get_rect(center=(sx + (-x if a.left else x) * PPM, sy - z * PPM)))


# kind -> (radius x, radius y, first and last angle in degrees with 0 = right and 90 = up, bristle width in pixels)
_ARCS = {"slap": (100, 34, 175, 362, 30), "back": (100, 34, 170, -8, 30), "kick": (125, 118, -82, 22, 40),
         "huge": (140, 56, 150, 372, 56), "rise": (92, 132, -78, 58, 46)}


@functools.lru_cache(maxsize=64)
def _brush(kind, step, left):
    """A dry-brush arc in hot colours. step 0..4: laid on, then breaking up."""
    rx, ry, a0, a1, wide = _ARCS[kind]
    r = random.Random(kind)
    w, h = 2 * rx + 2 * wide, 2 * ry + 2 * wide
    img = pygame.Surface((w, h), pygame.SRCALPHA)
    shown = (0.62, 1.0, 1.0, 1.0, 1.0)[step]
    gone = (0.0, 0.0, 0.3, 0.55, 0.78)[step]
    alpha = (255, 245, 210, 160, 95)[step]
    for _ in range(wide):
        off = r.uniform(-0.5, 0.5) * wide
        start, stop = gone + r.uniform(-0.05, 0.22), shown - r.uniform(0, 0.12)
        color = r.choice((ui.CREAM, ui.CREAM, ui.GOLD, ui.GOLD, ui.ORANGE, (252, 236, 180)))
        n, pts = 14, []
        for i in range(n + 1):
            s = start + (stop - start) * i / n
            th = math.radians(a0 + (a1 - a0) * s)
            swell = math.sin(math.pi * clamp(s, 0, 1) ** 0.7)
            pts.append((w / 2 + math.cos(th) * (rx + off * swell), h / 2 - math.sin(th) * (ry + off * swell)))
        if stop > start + 0.04:
            pygame.draw.lines(img, (*color, alpha), False, pts, r.choice((2, 3, 3, 4, 5)))
    return pygame.transform.flip(img, True, False) if left else img


def _stars(screen, at, now):
    for i in range(4):
        a = now * 5 + i * math.tau / 4
        x, y, big = at[0] + 78 * math.cos(a), at[1] + 20 * math.sin(a), 13 + 4 * math.sin(a)
        pts = [(x + math.cos(k * math.pi / 5 - 1.57 + a) * big * (1 if k % 2 == 0 else 0.45),
                y + math.sin(k * math.pi / 5 - 1.57 + a) * big * (1 if k % 2 == 0 else 0.45)) for k in range(10)]
        pygame.draw.polygon(screen, ui.INK, [(px + 2, py + 3) for px, py in pts])
        pygame.draw.polygon(screen, ui.GOLD, pts)
