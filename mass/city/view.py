"""Draws the street: the painting, then everybody on it from back to front, with buildings redrawn over
whoever is behind them. Reads the World and changes nothing in it."""
from __future__ import annotations

import functools
import math

import pygame

from mass import assets, iso, ui
from mass.cast import CITY
from mass.city import occluders, space
from mass.city.world import KAMALA
from mass.scene import SIZE

SHADOW = (34, 26, 66)
SCREEN = pygame.Rect(0, 0, *SIZE)
FADE = 2.0                       # seconds a wreck takes to go


@functools.lru_cache(maxsize=64)
def blob(step: int) -> pygame.Surface:
    """A soft violet shadow lying to the right of someone's feet. step is its size out of 10."""
    w, h = int(44 * step / 10) + 6, int(19 * step / 10) + 4
    big = pygame.Surface((w * 4, h * 4), pygame.SRCALPHA)
    big.fill((*SHADOW, 0))
    for i in range(6):
        k = i / 6
        pygame.draw.ellipse(big, (*SHADOW, 30 + 24 * i), pygame.Rect(0, 0, w * 4, h * 4).inflate(-w * 2.4 * k, -h * 2.4 * k))
    return pygame.transform.smoothscale(big, (w, h))


class View:
    def __init__(self, world):
        self.w = world
        self.ground = occluders.ground()
        self.all = occluders.load()

    def draw(self, screen) -> None:
        w, cam = self.w, self.w.camera
        ox, oy = w.fx.offset
        self.cx = max(0, min(iso.PICTURE[0] - SIZE[0], cam.x + ox))
        self.cy = max(0, min(iso.PICTURE[1] - SIZE[1], cam.y + oy))
        screen.blit(self.ground, (0, 0), (self.cx, self.cy, *SIZE))
        self.screen = screen
        near = pygame.Rect(self.cx, self.cy, *SIZE)
        self.tall = [o for o in self.all if o.rect.colliderect(near)]
        self.hidden = []                              # (image, rect, occluders) of Velu, where something covers him
        cars = [v for v in w.vehicles if self._near(v.x, v.y, v.z, 260)]
        folk = [b for b in w.bodies() if self._near(b.x, b.y, b.z, 90)]
        for v in cars:
            self._car_shadow(v)
        for b in folk:
            self._blob(b.x, b.y, b.z)
        for paint, *what in self._in_order(cars, folk):
            paint(*what)
        self._silhouette()
        w.fx.draw_world(screen, self.place)
        self._sky_high(folk)
        w.fx.draw_screen(screen)

    # -- where things go -----------------------------------------------------------
    def place(self, x, y, z=0.0) -> tuple:
        """World metres -> screen pixels."""
        px, py = iso.project(x, y, z)
        return round(px - self.cx), round(py - self.cy)

    def _near(self, x, y, z, pad) -> bool:
        """On screen, or its shadow is."""
        sx, sy = self.place(x, y)
        return -pad < sx < SIZE[0] + pad and -pad < sy < SIZE[1] + pad + z * iso.LIFT

    def _in_order(self, cars, folk) -> list:
        """Everything to draw, back to front. Long vehicles are compared along their length, not by their middles."""
        jobs, lines = [], []

        def key(x, y, z):
            mine = x + y + 0.8 * z
            for v, theirs, c, s in lines:
                if abs(v.x - x) > v.reach + 3 or abs(v.y - y) > v.reach + 3:
                    continue
                k = c - s
                u = ((x - y) - (v.x - v.y)) / k if abs(k) > 0.25 else 0.0
                u = max(-v.reach, min(v.reach, u))
                front = x + y + 0.8 * (z - v.z) > v.x + v.y + u * (c + s)
                mine = max(mine, theirs + 0.02) if front else min(mine, theirs - 0.02)
            return mine

        for v in sorted(cars, key=lambda v: -v.length):
            k = key(v.x, v.y, v.z)
            lines.append((v, k, math.cos(v.heading), math.sin(v.heading)))
            jobs.append((k, len(jobs), self._car, v))
        for b in folk:
            jobs.append((key(b.x, b.y, b.z), len(jobs), self._body, b))
        for p in self.w.props.all:
            if (p.whole or p.kind == "cart") and self._near(p.x, p.y, 0, 70):
                jobs.append((p.x + p.y if p.whole else p.x + p.y - 2, len(jobs), self._prop, p))
        for b in self.w.props.loose:
            if self._near(b[1], b[2], b[3], 20):
                jobs.append((b[1] + b[2] + 0.8 * b[3], len(jobs), self._loose, b))
        for x, y in space.layout.COWS:
            if self._near(x, y, 0, 80):
                jobs.append((key(x, y, 0), len(jobs), self._cow, x, y))
        if self._near(*KAMALA, 0, 80):
            jobs.append((sum(KAMALA), len(jobs), self._kamala))
        jobs.sort(key=lambda j: j[:2])
        return [j[2:] for j in jobs]

    # -- one thing at a time ---------------------------------------------------------
    def stamp(self, img, sx, sy, points, z, velu=False) -> None:
        """Blit at a screen position, then put back whatever stands in front of it."""
        r = img.get_rect(topleft=(sx, sy))
        if not r.colliderect(SCREEN):
            return
        self.screen.blit(img, r)
        r.move_ip(self.cx, self.cy)                   # into picture pixels
        cover = []
        for o in self.tall:
            if o.rect.colliderect(r) and o.hides(points, z):
                part = o.rect.clip(r)
                self.screen.blit(o.img, (part.x - self.cx, part.y - self.cy), part.move(-o.rect.x, -o.rect.y))
                cover.append(o)
        if velu and cover:
            self.hidden.append((img, r, cover))

    def _sprite(self, sheet, anim, t, x, y, z, heading=0.0, points=None, velu=False) -> None:
        img, (ox, oy) = assets.sheet(sheet).frame(anim, t, heading)
        sx, sy = self.place(x, y, z)
        self.stamp(img, sx + ox, sy + oy, points or ((x, y),), z, velu)

    def _blob(self, x, y, z) -> None:
        floor = space.floor(x, y)
        img = blob(max(5, 10 - int((z - floor) * 0.5)))
        sx, sy = self.place(x, y, floor)
        self.stamp(img, sx - img.get_width() // 2 + 5, sy - img.get_height() // 2 + 1, ((x, y),), floor)

    def _car_shadow(self, v) -> None:
        floor = 0.0 if v.mode == "flip" else space.floor(v.x, v.y)
        if v.mode == "wreck" and v.z > 0.5:
            return
        img, (ox, oy) = assets.sheet(v.kind).frame("shadow", 0.0, v.heading)
        sx, sy = self.place(v.x, v.y, floor)
        self.stamp(img, sx + ox, sy + oy, v.spots(), floor)

    def _car(self, v) -> None:
        w, mine = self.w, v is self.w.ride
        if v.mode == "wheels":
            anim = "velu" if mine and v.kind == "auto" else "empty" if v.driver is None and v.kind == "auto" else "drive"
        else:
            anim = v.mode
        self._sprite(v.kind, anim, v.t, v.x, v.y, v.z, v.heading, v.spots(), mine)
        if mine and v.kind != "auto":                 # he drives from the roof. He has never explained how
            self._sprite("velu_city", "idle", w.you.clock, v.x, v.y, v.z + v.height * 0.93, v.heading, v.spots(), True)

    def _body(self, b) -> None:
        self._sprite(b.sheet, b.anim, b.clock, b.x, b.y, b.z, b.heading, None, b is self.w.you)

    def _cow(self, x, y) -> None:
        self._blob(x, y, 0)
        self._sprite("cow_city", "idle", self.w.fx.time + x, x, y, 0.0, (x * 0.7 + y) % math.tau)

    def _kamala(self) -> None:
        self._sprite("kamala_city", "pour", self.w.fx.time, *KAMALA, 0.0)

    def _prop(self, p) -> None:
        self._sprite("props", p.kind if p.whole else "cart_broken", 0.0, p.x, p.y, 0.0)

    def _loose(self, b) -> None:
        if b[7] > 0.8 or int(b[7] * 12) % 2:          # blink before going
            self._sprite("props", b[0], b[8], b[1], b[2], b[3])

    # -- over the top --------------------------------------------------------------
    def _silhouette(self) -> None:
        """Velu glows through whatever he is behind."""
        for img, r, cover in self.hidden:
            veil = pygame.Surface(r.size, pygame.SRCALPHA)
            for o in cover:
                part = o.rect.clip(r)
                veil.blit(o.img, (part.x - r.x, part.y - r.y), part.move(-o.rect.x, -o.rect.y))
            veil.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
            veil.blit(_glow(img), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            self.screen.blit(veil, (r.x - self.cx, r.y - self.cy))

    def _sky_high(self, folk) -> None:
        """People above the top of the screen get a marker with their altitude."""
        used = []
        for b in folk:
            sx, sy = self.place(b.x, b.y, b.z)
            if b.flying and sy < 6 and 0 < sx < SIZE[0]:
                if any(abs(sx - u) < 58 for u in used):
                    continue
                used.append(sx)
                pygame.draw.polygon(self.screen, ui.INK, ((sx, 4), (sx - 15, 25), (sx + 15, 25)))
                pygame.draw.polygon(self.screen, ui.GOLD, ((sx, 8), (sx - 10, 22), (sx + 10, 22)))
                tag = ui.label(f"{b.z:.0f} m", "caps", 20, ui.CREAM, ui.INK)
                self.screen.blit(tag, tag.get_rect(midtop=(sx, 27)))


@functools.lru_cache(maxsize=256)
def _glow(img) -> pygame.Surface:
    """A sprite's shape in one flat colour, half see-through."""
    out = img.copy()
    out.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
    out.fill((*ui.GOLD, 0), special_flags=pygame.BLEND_RGBA_ADD)
    out.fill((255, 255, 255, 165), special_flags=pygame.BLEND_RGBA_MULT)
    return out
