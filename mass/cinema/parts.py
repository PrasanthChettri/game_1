"""Pieces the cinema screens share: held skip, key caps, menus, the controls page, zooms and the audience."""
from __future__ import annotations

import functools
import math
import random

import pygame

from mass import audio, script, ui
from mass.actions import LABEL
from mass.fx import veil
from mass.scene import SIZE

HOLD = 1.0                       # seconds of holding confirm that skip a cinematic


def clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def ease(t: float) -> float:
    """0..1 -> 0..1, quick at first and settling."""
    return 1 - (1 - clamp(t)) ** 3


class Hold:
    """Notices confirm being held. Only counts from a press made in this scene."""

    def __init__(self):
        self.time = None

    def update(self, actions, dt: float) -> bool:
        """True once, when it has been held long enough."""
        if actions.hit("confirm"):
            self.time = 0.0
        elif "confirm" not in actions.held:
            self.time = None
        if self.time is None:
            return False
        before, self.time = self.time, self.time + dt
        return before < HOLD <= self.time

    @property
    def share(self) -> float:
        """0..1, staying 0 for an ordinary press."""
        return 0.0 if self.time is None else clamp((self.time - 0.25) / (HOLD - 0.25))


def cap(screen, action: str, center, size=20, share=0.0) -> pygame.Rect:
    """A key cap with nothing beside it. share fills it from the left as a key is held."""
    text = ui.label(LABEL[action], "caps", size, ui.INK)
    r = pygame.Rect(0, 0, max(text.get_width() + 14, size + 12), size + 12)
    r.center = center
    pygame.draw.rect(screen, (120, 104, 84), r.move(0, 3), border_radius=6)
    pygame.draw.rect(screen, ui.CREAM, r, border_radius=6)
    if share > 0:
        pygame.draw.rect(screen, ui.ORANGE, (r.x, r.y, int(r.w * share), r.h), border_radius=6)
    screen.blit(text, text.get_rect(center=(r.centerx, r.centery + size // 12)))
    return r


def advance_mark(screen, t: float, share: float, right: int, y: int) -> None:
    """The ENTER cap in a corner, with a nudging arrow; it fills up while confirm is held."""
    r = cap(screen, "confirm", (right - 58, y), 15, share)
    x, y = r.right + 14, y + round(2 * math.sin(t * 6))
    pygame.draw.polygon(screen, ui.GOLD, ((x - 6, y - 4), (x + 6, y - 4), (x, y + 6)))


def fill_with(screen, img, zoom=1.0, focus=(0.5, 0.5), offset=(0, 0)) -> None:
    """Cover the screen with img, magnified about a point of it (given as shares of its size)."""
    w, h = img.get_size()
    base = min(w / SIZE[0], h / SIZE[1])
    cw, ch = min(w, SIZE[0] * base / zoom), min(h, SIZE[1] * base / zoom)
    x = max(0, min(w - cw, focus[0] * w - cw / 2 - offset[0] * base / zoom))
    y = max(0, min(h - ch, focus[1] * h - ch / 2 - offset[1] * base / zoom))
    pygame.transform.smoothscale(img.subsurface((int(x), int(y), int(cw), int(ch))), SIZE, screen)


@functools.lru_cache(maxsize=4)
def vignette(color=(14, 8, 26), strength=210) -> pygame.Surface:
    """Dark corners, thin in the middle."""
    small = pygame.Surface((64, 36), pygame.SRCALPHA)
    for y in range(36):
        for x in range(64):
            d = math.hypot((x - 31.5) / 36, (y - 17.5) / 21)
            small.set_at((x, y), (*color, int(strength * clamp((d - 0.45) / 0.75) ** 1.4)))
    return pygame.transform.smoothscale(small, SIZE)


@functools.lru_cache(maxsize=4)
def bolt(seed: int, size=(420, 720)) -> pygame.Surface:
    """A forked stroke of painted lightning."""
    r = random.Random(seed)
    img = pygame.Surface(size, pygame.SRCALPHA)

    def fork(x, y, width, end):
        points = [(x, y)]
        while y < end:
            x, y = x + r.uniform(-46, 46), y + r.uniform(26, 62)
            points.append((x, y))
            if width > 5 and r.random() < 0.3:
                fork(x, y, width * 0.45, y + r.uniform(80, 230))
        for color, extra in (((150, 110, 230, 90), 16), ((222, 196, 255, 200), 5), ((255, 252, 236, 255), 0)):
            for i, (a, b) in enumerate(zip(points, points[1:])):
                w = max(1, (width + extra) * (1 - 0.7 * i / len(points)))
                dx, dy = b[0] - a[0], b[1] - a[1]
                n = math.hypot(dx, dy) or 1
                nx, ny = -dy / n * w / 2, dx / n * w / 2
                pygame.draw.polygon(img, color, ((a[0] - nx, a[1] - ny), (a[0] + nx, a[1] + ny),
                                                 (b[0] + nx * 0.8, b[1] + ny * 0.8), (b[0] - nx * 0.8, b[1] - ny * 0.8)))
    fork(size[0] / 2, -10, 9, size[1])
    return img


# -- menus ------------------------------------------------------------------------
class Menu:
    """Up and down move a brush stroke; confirm picks. items: ((words, name), ...)."""

    def __init__(self, items, size=34, gap=52):
        self.items, self.size, self.gap, self.at = tuple(items), size, gap, 0
        self.t = 0.0                    # since the stroke last moved

    def update(self, actions, dt: float):
        """The name of the item picked, or None."""
        self.t += dt
        step = actions.hit("down", "right") - actions.hit("up", "left")
        if step:
            self.at, self.t = (self.at + step) % len(self.items), 0.0
            audio.play("blip", 0.7)
        if actions.hit("confirm"):
            audio.play("select")
            return self.items[self.at][1]
        return None

    @property
    def width(self) -> int:
        return max(ui.font("poster", self.size).size(words)[0] for words, _ in self.items)

    def draw(self, screen, x: int, y: int) -> None:
        """Left edge and top of the first line."""
        for i, (words, _) in enumerate(self.items):
            here, top = i == self.at, y + i * self.gap
            text = ui.label(words, "poster", self.size, ui.CREAM if here else (214, 196, 168), ui.INK)
            if here:
                stroke = ui.swash((text.get_width() + 84, self.size + 30), ui.RED, 255, i)
                shown = int(stroke.get_width() * ease(self.t / 0.18))
                screen.blit(stroke, (x - 42, top - 9), (0, 0, shown, stroke.get_height()))
            screen.blit(text, (x + (12 if here else 0) * ease(self.t / 0.18), top))


def controls_page(screen, share=1.0) -> None:
    """script.CONTROLS as key caps on dark paint. share 0..1 slides it in."""
    veil(screen, (20, 12, 30), int(150 * clamp(share)))
    left = 230 - int(60 * (1 - ease(share)))
    screen.blit(ui.swash((SIZE[0] - 220, 640), (26, 18, 36), 244, 3), (left - 120, 34))
    head = ui.poster(next(words for words, name in script.MENU if name == "controls"), 54)
    screen.blit(head, (left, 66))
    y = 168
    for keys, words in script.CONTROLS:
        x = left + 4
        for action in keys.split():
            r = cap(screen, action, (0, -100), 21)
            r = cap(screen, action, (x + r.w // 2, y + 12), 21)
            x = r.right + 8
        screen.blit(ui.label(words, "body", 23), (left + 200, y - 2))
        y += 49
    cap(screen, "confirm", (left + 760, 598), 18)


# -- the audience --------------------------------------------------------------------
def _head(img, color, q, cx, cy, s):
    """One person from behind, in a flat colour: shoulders, ears, some hair and perhaps an arm in the air."""
    def poly(points):
        pygame.draw.polygon(img, color, [(cx + a * s, cy + b * s) for a, b in points])

    def dot(a, b, w, h):
        pygame.draw.ellipse(img, color, (cx + (a - w / 2) * s, cy + (b - h / 2) * s, w * s, h * s))
    dot(0, 0, 58, 72)                                           # the head, and its ears
    dot(-30, 4, 12, 20)
    dot(30, 4, 12, 20)
    poly(((-15, 20), (15, 20), (20, 52), (66, 68), (78, 100), (82, 260), (-82, 260), (-78, 100), (-66, 68), (-20, 52)))
    kind = q.randrange(7)
    if kind == 0:                                               # a bun with flowers
        dot(0, -34, 34, 28)
        for k in range(7):
            dot(-21 + 7 * k, -25 - 5 * math.sin(k / 6 * math.pi), 11, 11)
    elif kind in (1, 2):                                        # a tribute to the hero's hair
        dot(0, -20, 62, 48)
        dot(12, -42, 52, 34)
        poly(((-10, -58), (18, -68), (46, -64), (36, -54), (50, -46), (30, -30), (-20, -36)))
    elif kind == 3:                                             # a cap, sideways
        dot(0, -14, 64, 50)
        poly(((8, -20), (52, -16), (52, -9), (8, -6)))
    elif kind == 4:                                             # curls
        for k in range(9):
            a = math.pi * (0.95 + 1.1 * k / 8)
            dot(31 * math.cos(a), -4 + 36 * math.sin(a), 24, 24)
    act = q.random()
    for side in ((-1, 1) if act < 0.22 else (q.choice((-1, 1)),) if act < 0.6 else ()):
        lean, up = side * q.uniform(2, 34), -q.uniform(66, 120)
        elbow, hand = (side * 88, -4), (side * 66 + lean, up)
        for (x0, y0), (x1, y1), w0, w1 in (((side * 66, 84), elbow, 17, 13), (elbow, hand, 13, 9)):
            n = math.hypot(x1 - x0, y1 - y0)
            nx, ny = -(y1 - y0) / n, (x1 - x0) / n
            poly(((x0 + nx * w0, y0 + ny * w0), (x1 + nx * w1, y1 + ny * w1), (x1 - nx * w1, y1 - ny * w1), (x0 - nx * w0, y0 - ny * w0)))
            dot(x1, y1, 2 * w1, 2 * w1)
        dot(hand[0], hand[1] - 6, 25, 30)
        for k in range(4):                                      # fingers
            f = -0.5 + 0.33 * k
            tip = (hand[0] - 5 + 4 * k + 19 * f, hand[1] - 36 + 5 * abs(k - 1.6))
            poly(((hand[0] - 9 + 5 * k, hand[1] - 10), (hand[0] - 1 + 5 * k, hand[1] - 10), (tip[0] + 3, tip[1]), (tip[0] - 3, tip[1])))
            dot(*tip, 6.5, 6.5)
        if act < 0.07:                                          # a towel, whirling
            top, low = [], []
            for k in range(13):
                x, y = hand[0] - 6 + 11 * k, hand[1] - 16 - 2.2 * k + 11 * math.sin(k * 0.75)
                top.append((x, y - 7 - k))
                low.append((x + 3, y + 7 + k))
            poly(top + low[::-1])


@functools.lru_cache(maxsize=8)
def _row(seed: int, scale: float, glow: tuple) -> pygame.Surface:
    """A strip of the audience, lit along the top edges by the screen."""
    w, h = 1440, int(330 * scale)
    img = pygame.Surface((w * 2, h * 2), pygame.SRCALPHA)
    for color, drop in ((glow, 0.0), ((17, 10, 26), 3.0)):
        q, x = random.Random(seed), -30.0
        while x < w + 60:
            s = scale * q.uniform(0.9, 1.1)
            _head(img, color, q, x * 2, (h - 164 * scale + q.uniform(-14, 12) * scale + drop) * 2, s * 2)
            x += q.uniform(104, 142) * scale
    return pygame.transform.smoothscale(img, (w, h))


def audience(screen, t: float, share=1.0, glow=(250, 150, 70), wild=1.0) -> None:
    """Rows of heads along the bottom of the screen, jumping. share 0..1 raises them into view."""
    for i, (scale, speed) in enumerate(((0.62, 7.4), (0.9, 6.1))):
        row = _row(11 + i, scale, glow if i == 0 else tuple(int(c * 0.72) for c in glow))
        hop = abs(math.sin(t * speed + i)) * 13 * wild
        sway = 24 * math.sin(t * 1.3 + i * 2)
        y = SIZE[1] - 0.76 * row.get_height() - 26 + 48 * i - hop + (1 - ease(share)) * (row.get_height() + 60)
        screen.blit(row, (sway - 80, y))


@functools.lru_cache(maxsize=32)
def headline(text: str, size: int, fill=ui.GOLD, low=ui.ORANGE, depth=7) -> pygame.Surface:
    """ui.poster for very large words, with smooth edges."""
    img = ui.poster(text, size * 2, fill, low, ui.INK, depth * 2)
    return pygame.transform.smoothscale(img, (img.get_width() // 2, img.get_height() // 2))


def slam(screen, img, center, t: float) -> None:
    """Draw img landing on center: t seconds since it was thrown at the screen."""
    if t < 0:
        return
    pop = 1 + 0.9 * (1 - ease(t / 0.14))
    if pop > 1.01:
        img = pygame.transform.smoothscale(img, (int(img.get_width() * pop), int(img.get_height() * pop)))
    screen.blit(img, img.get_rect(center=center))
