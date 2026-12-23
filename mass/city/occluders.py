"""Buildings and trees cut out of the city painting, to draw again over whoever walks behind them.

Uses assets/city/occluders.json when it is there. Until then the shapes come from layout.py.
"""
from __future__ import annotations

import functools
import json
import os

import pygame

from mass import assets, iso
from mass.city import layout, space


class Occluder:
    def __init__(self, img, x, y, box, h):
        self.img, self.rect = img, img.get_rect(topleft=(x, y))      # in picture pixels
        self.x0, self.y0, self.x1, self.y1 = box
        self.h = h

    def hides(self, points, z) -> bool:
        """Is something standing on these ground points, at height z, behind this?"""
        if z >= self.h:
            return False
        x1, y1 = self.x1, self.y1
        for x, y in points:
            if x < x1 and y < y1:
                return True
        return False


@functools.lru_cache(maxsize=1)
def ground() -> pygame.Surface:
    """The city painting; while it is not painted yet, a block-out is drawn on the stand-in."""
    img = assets.painting("city")
    if not os.path.exists(assets.path("city", "picture.jpg")):
        _block_out(img)
    return img


@functools.lru_cache(maxsize=1)
def load() -> tuple:
    file = assets.path("city", "occluders.json")
    try:
        with open(file, encoding="utf-8") as f:
            table = json.load(f)
        found = tuple(Occluder(pygame.image.load(assets.path("city", o["img"])).convert_alpha(), o["x"], o["y"], o["box"], o["h"])
                      for o in table)
        if found:
            return found
    except (OSError, ValueError, KeyError, TypeError, pygame.error):
        pass                                          # not baked, or half way through being baked
    return tuple(_from_layout())


def _outline(x0, y0, x1, y1, h) -> list:
    """The six corners of a box as the camera sees it."""
    p = iso.project
    return [p(x0, y0, h), p(x1, y0, h), p(x1, y0), p(x1, y1), p(x0, y1), p(x0, y1, h)]


def _from_layout():
    picture = ground()
    boxes = [(b.x0, b.y0, b.x1, b.y1, b.h) for b in layout.BUILDINGS if b.kind != "stall"]
    boxes += [(b.x0, b.y1 - 0.9, b.x1, b.y1, 1.1) for b in layout.BUILDINGS if b.kind == "stall"]
    r = space.PALM_R
    boxes += [(x - r, y - r, x + r, y + r, space.PALM_H) for x, y in layout.PALMS]
    whole = picture.get_rect()
    for x0, y0, x1, y1, h in boxes:
        pts = _outline(x0, y0, x1, y1, h)
        left, top = int(min(p[0] for p in pts)), int(min(p[1] for p in pts))
        rect = pygame.Rect(left, top, int(max(p[0] for p in pts)) - left + 2, int(max(p[1] for p in pts)) - top + 2)
        area = rect.clip(whole)
        if area.w < 2 or area.h < 2:
            continue
        mask = pygame.Surface(area.size, pygame.SRCALPHA)
        pygame.draw.polygon(mask, (255, 255, 255, 255), [(x - area.x, y - area.y) for x, y in pts])
        mask.blit(picture, (0, 0), area, special_flags=pygame.BLEND_RGB_MULT)
        yield Occluder(mask, area.x, area.y, (x0, y0, x1, y1), h)


def _block_out(img) -> None:
    """Roads, walls and trees as flat shapes, so the streets can be read before they are painted."""
    p, poly = iso.project, pygame.draw.polygon

    def flat(x0, y0, x1, y1, color):
        poly(img, color, [p(x0, y0), p(x1, y0), p(x1, y1), p(x0, y1)])

    img.fill((158, 104, 66))
    flat(layout.SHORE, -100, layout.SEA, 300, (206, 160, 96))
    flat(layout.SEA, -100, 400, 400, (38, 104, 100))
    for half, color in ((layout.WALK, (182, 150, 104)), (layout.ROAD, (102, 84, 78))):
        for r in layout.ALONG_X:
            flat(-120, r - half, layout.SHORE - 1, r + half, color)
        for r in layout.ALONG_Y:
            flat(r - half, -120, r + half, 340, color)
    for r in layout.RAMPS:
        w = space._Wedge(r)
        pts = []
        for u, v, z in ((0, -1, 0), (r.length, -1, r.height), (r.length, 1, r.height), (0, 1, 0)):
            v *= r.width / 2
            pts.append(p(r.x + w.c * u - w.s * v, r.y + w.s * u + w.c * v, z))
        poly(img, (236, 110, 140), pts)
    tints = {"shop": (190, 120, 90), "house": (176, 84, 60), "lodge": (124, 142, 120), "cinema": (196, 86, 96),
             "godown": (134, 104, 72), "stall": (214, 70, 54), "market": (220, 160, 60), "cutout": (230, 170, 50)}
    for b in sorted(layout.BUILDINGS, key=lambda b: b.x1 + b.y1):
        c = tints.get(b.kind, (150, 120, 90))
        top = [p(b.x0, b.y0, b.h), p(b.x1, b.y0, b.h), p(b.x1, b.y1, b.h), p(b.x0, b.y1, b.h)]
        poly(img, tuple(int(k * 0.62) for k in c), [p(b.x1, b.y0, b.h), p(b.x1, b.y1, b.h), p(b.x1, b.y1), p(b.x1, b.y0)])
        poly(img, tuple(int(k * 0.8) for k in c), [p(b.x0, b.y1, b.h), p(b.x1, b.y1, b.h), p(b.x1, b.y1), p(b.x0, b.y1)])
        poly(img, c, top)
    for x, y in layout.PALMS:
        (ax, ay), (bx, by) = p(x, y), p(x, y, space.PALM_H)
        pygame.draw.line(img, (84, 62, 50), (ax, ay), (bx, by), 8)
        pygame.draw.ellipse(img, (84, 124, 54), (bx - 46, by - 26, 92, 46))
