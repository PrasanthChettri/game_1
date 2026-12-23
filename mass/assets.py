"""Loads what bake/ painted. Anything not painted yet gets a labelled stand-in, so the game always runs."""
from __future__ import annotations

import functools
import json
import math
import os

import pygame

from mass.cast import CITY, FLAT, PAINTINGS, SHEETS, VEHICLES, Spec

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def path(*parts) -> str:
    return os.path.join(ROOT, *parts)


@functools.lru_cache(maxsize=None)
def painting(name: str) -> pygame.Surface:
    """A full painting by its name in cast.PAINTINGS."""
    file, size, clear = PAINTINGS[name]
    if os.path.exists(path(file)):
        img = pygame.image.load(path(file))
        return img.convert_alpha() if clear else img.convert()
    img = pygame.Surface(size, pygame.SRCALPHA) if clear else pygame.Surface(size)
    if not clear:
        img.fill((92, 104, 98))
        for x in range(-size[1], size[0], 160):
            pygame.draw.line(img, (104, 116, 108), (x, size[1]), (x + size[1], 0), 40)
    elif name.startswith("face_"):
        img.fill((70, 84, 92, 255))
    if size[0] < 3000:
        label = pygame.font.Font(None, 40).render(name, True, (220, 210, 180))
        img.blit(label, label.get_rect(center=(size[0] // 2, size[1] // 3)))
    return img


class Sheet:
    """frame() gives a surface and the offset from the anchor pixel to its top-left corner."""

    def __init__(self, name: str, spec: Spec):
        self.name, self.spec = name, spec
        self._flips = {}
        self.baked = os.path.exists(path("sprites", name + ".json"))
        if self.baked:
            with open(path("sprites", name + ".json"), encoding="utf-8") as f:
                table = json.load(f)
            atlas = pygame.image.load(path("sprites", name + ".png")).convert_alpha()
            self._cells = {a: [[(atlas.subsurface(c[:4]) if c[2] else _BLANK(), (c[4], c[5])) for c in row]
                               for row in rows] for a, rows in table.items()}

    def dirs(self, anim: str) -> int:
        return self.spec.anims[anim].dirs or self.spec.dirs

    def index(self, anim: str, t: float) -> int:
        """Which frame shows at t seconds."""
        a = self.spec.anims[anim]
        i = int(max(0.0, t) * a.fps)
        return i % a.frames if a.loop else min(i, a.frames - 1)

    def length(self, anim: str) -> float:
        return self.spec.anims[anim].seconds

    def done(self, anim: str, t: float) -> bool:
        return not self.spec.anims[anim].loop and t >= self.length(anim)

    def contact(self, anim: str) -> float:
        """Seconds from the start of anim to the moment the blow lands."""
        a = self.spec.anims[anim]
        return a.contact / a.fps

    def frame(self, anim: str, t: float = 0.0, heading: float = 0.0, flip: bool = False):
        n = self.dirs(anim)
        d = round(heading / (2 * math.pi) * n) % n
        i = self.index(anim, t)
        img, off = self._cells[anim][d][i] if self.baked else self._stand_in(anim, d, i)
        if not flip:
            return img, off
        key = (anim, d, i)
        if key not in self._flips:
            self._flips[key] = (pygame.transform.flip(img, True, False), (-off[0] - img.get_width(), off[1]))
        return self._flips[key]

    @functools.lru_cache(maxsize=4096)
    def _stand_in(self, anim, d, i):
        s, a = self.spec, self.spec.anims[anim]
        th = d / self.dirs(anim) * 2 * math.pi
        if s.scale == FLAT:
            r = int(s.size[0] / 2 * (0.4 + 0.6 * (i + 1) / a.frames))
            img = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
            pygame.draw.circle(img, (*s.tint, 170), (r, r), r)
            return img, (-r, -r)
        if self.name in VEHICLES:
            return self._stand_in_box(anim, th, i)
        w, h = max(8, int(s.size[0] * s.scale)), max(8, int(s.size[1] * s.scale * 0.87 if s.scale == CITY else s.size[1] * s.scale))
        img = pygame.Surface((w + 12, h + 4), pygame.SRCALPHA)
        bob = int(3 * math.sin(i / a.frames * 2 * math.pi) * s.scale / CITY)
        pygame.draw.ellipse(img, s.tint, (6, h * 0.22 + bob, w, h * 0.78 - bob))
        pygame.draw.circle(img, tuple(int(c * 0.7) for c in s.tint), (w // 2 + 6, int(h * 0.16) + bob + 2), int(h * 0.14) + 1)
        dx, dy = (math.cos(th) - math.sin(th), (math.cos(th) + math.sin(th)) / 2) if s.scale == CITY else (1, 0)
        pygame.draw.line(img, (255, 255, 255), (w // 2 + 6, h // 2), (w // 2 + 6 + dx * w * 0.4, h // 2 + dy * w * 0.4), 3)
        if "tumble" in anim or anim in ("down", "fall", "roll", "dodge"):
            img = pygame.transform.rotate(img, 90 if anim in ("down", "fall") else -360 * i / a.frames)
        if s.scale != CITY:
            img.blit(pygame.font.Font(None, 26).render(anim, True, (255, 255, 255)), (4, h // 2))
        lift = h // 2 if img.get_height() != h + 4 else 0
        return img, (-img.get_width() // 2, -img.get_height() + 2 - (lift if "tumble" in anim else 0))

    def _stand_in_box(self, anim, th, i):
        l, w, h = self.spec.size
        if anim == "shadow":
            h = 0.01
        c, s = math.cos(th), math.sin(th)
        pts = []
        for z in (0, h):
            for a, b in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
                x, y = a * l / 2 * c - b * w / 2 * s, a * l / 2 * s + b * w / 2 * c
                pts.append(((x - y) * 24, (x + y) * 12 - z * 29.4))
        x0, y0 = min(p[0] for p in pts) - 2, min(p[1] for p in pts) - 2
        x1, y1 = max(p[0] for p in pts) + 2, max(p[1] for p in pts) + 2
        img = pygame.Surface((int(x1 - x0), int(y1 - y0)), pygame.SRCALPHA)
        q = [(p[0] - x0, p[1] - y0) for p in pts]
        tint = (20, 20, 50) if anim == "shadow" else (60, 50, 50) if anim == "wreck" else self.spec.tint
        if anim == "shadow":
            pygame.draw.polygon(img, (*tint, 90), q[:4])
        else:
            for k in range(4):
                shade = 0.55 + 0.12 * k
                face = [q[k], q[(k + 1) % 4], q[(k + 1) % 4 + 4], q[k + 4]]
                pygame.draw.polygon(img, tuple(int(v * shade) for v in tint), face)
            pygame.draw.polygon(img, tint, q[4:])
            pygame.draw.line(img, (255, 255, 255), ((q[4][0] + q[6][0]) / 2, (q[4][1] + q[6][1]) / 2),
                             ((q[4][0] + q[5][0]) / 2, (q[4][1] + q[5][1]) / 2), 3)
        if anim == "flip":
            img = pygame.transform.rotate(img, 360 * i / 16)
            return img, (-img.get_width() // 2, -img.get_height() // 2 - 20)
        return img, (int(x0), int(y0))


def _BLANK():
    return pygame.Surface((1, 1), pygame.SRCALPHA)


@functools.lru_cache(maxsize=None)
def sheet(name: str) -> Sheet:
    return Sheet(name, SHEETS[name])


def preload(progress=lambda share: None) -> None:
    """Load everything up front. progress() gets 0..1 between files."""
    jobs = [(painting, n) for n in PAINTINGS] + [(sheet, n) for n in SHEETS]
    for i, (load, name) in enumerate(jobs):
        load(name)
        progress((i + 1) / len(jobs))
