"""Impact effects shared by the city and the brawl: paint puffs, flying bits, slammed words, shake.

World effects take positions in whatever space the caller uses; draw_world() is given
place(x, y, z) -> (screen x, screen y). Feed update() game time and real time, so slow
motion slows the debris but not the lettering.
"""
from __future__ import annotations

import functools
import math
import random

import pygame

from mass import assets, ui
from mass.scene import SIZE

LIMIT = 260                 # most loose bits alive at once


@functools.lru_cache(maxsize=256)
def _sized(img_key, scale_step, spin_step):
    return pygame.transform.rotozoom(_WORDS[img_key], spin_step, scale_step / 20)


_WORDS = {}


class Fx:
    def __init__(self, seed: int = 1):
        self.rng = random.Random(seed)
        self._sprites, self._bits, self._words, self._barks, self._paper = [], [], [], [], []
        self._shake = [0.0, 0.0, 1.0]         # power, left, total
        self._flash = None
        self._notice = None
        self._streaks = 0.0
        self.offset = (0, 0)                  # add to the camera every frame
        self.time = 0.0

    # -- in the world --------------------------------------------------------
    def sprite(self, anim, x, y, z=0.0, scale=1.0, vel=(0, 0, 0), delay=0.0) -> None:
        """Play one of the 'fx' sheet's animations once: boom, dust, smoke, hit, fire."""
        self._sprites.append([anim, x, y, z, -delay, scale, vel])

    def puff(self, x, y, z=0.0, n=5, anim="dust", spread=1.0, scale=1.0) -> None:
        r = self.rng
        for _ in range(n):
            a = r.random() * math.tau
            self.sprite(anim, x + math.cos(a) * spread * r.random(), y + math.sin(a) * spread * r.random(), z,
                        scale * r.uniform(0.6, 1.2), (math.cos(a) * spread, math.sin(a) * spread, r.uniform(0.2, 1)),
                        r.random() * 0.08)

    def bits(self, x, y, z, n, colors, speed=6.0, up=6.0, gravity=14.0, size=4, floor=0.0) -> None:
        """Solid flecks that fly, fall and bounce once: splinters, coconut husk, glass, flowers."""
        r = self.rng
        for _ in range(min(n, LIMIT - len(self._bits))):
            a, s = r.random() * math.tau, speed * r.uniform(0.3, 1)
            self._bits.append([x, y, z, math.cos(a) * s, math.sin(a) * s, up * r.uniform(0.4, 1.1), gravity,
                               r.choice(colors), max(2, int(size * r.uniform(0.6, 1.5))), r.uniform(0.7, 1.4), floor])

    def slam(self, text, x=None, y=None, z=0.0, size=64, fill=ui.GOLD, low=ui.ORANGE, life=0.75, tilt=None,
             screen=None) -> None:
        """Hand-lettered noise (DISHYUM!). Give a world position, or screen=(px, py)."""
        key = (text, size, fill, low)
        if key not in _WORDS:
            _WORDS[key] = ui.poster(text, size, fill, low)
        tilt = self.rng.choice((-1, 1)) * self.rng.uniform(4, 14) if tilt is None else tilt
        self._words.append([key, (x, y, z), screen, 0.0, life, round(tilt)])
        del self._words[:-7]

    def say(self, text, follow, life=None) -> None:
        """A bark above someone. follow is (x, y, z) or a function returning it."""
        life = life or 1.3 + 0.045 * len(text)
        self._barks = [b for b in self._barks if b[1] is not follow][-4:]
        self._barks.append([text, follow, 0.0, life])

    # -- on the glass ----------------------------------------------------------
    def shake(self, power: float, seconds: float = 0.35) -> None:
        if power >= self._shake[0] * self._shake[1] / self._shake[2]:
            self._shake = [power, seconds, seconds]

    def flash(self, color=(255, 244, 214), seconds=0.15, strength=200) -> None:
        self._flash = [color, seconds, seconds, strength]

    def streaks(self, seconds: float) -> None:
        """Speed lines from the edges of the screen."""
        self._streaks = max(self._streaks, seconds)

    def confetti(self, n=90) -> None:
        """Torn paper thrown by the audience from below the screen."""
        r = self.rng
        for _ in range(n):
            self._paper.append([r.uniform(0, SIZE[0]), SIZE[1] + r.uniform(0, 60), r.uniform(-140, 140),
                                r.uniform(-1050, -450), r.random() * 6, r.uniform(-9, 9),
                                r.choice((ui.CREAM, ui.GOLD, ui.MAGENTA, ui.TEAL, ui.ORANGE)), r.randint(5, 10)])
        del self._paper[:-240]

    def notice(self, text: str, seconds=3.2) -> None:
        """The small statutory warning in the corner. Ignored while one is showing."""
        if not self._notice:
            self._notice = [text, seconds, seconds]

    # -- every frame -------------------------------------------------------------
    def update(self, dt: float, real_dt: float) -> None:
        self.time += real_dt
        sheet = assets.sheet("fx")
        for s in self._sprites:
            s[4] += dt
            for i in range(3):
                s[1 + i] += s[6][i] * dt
        self._sprites = [s for s in self._sprites if s[4] < sheet.length(s[0])]
        for b in self._bits:
            b[5] -= b[6] * dt
            b[0], b[1], b[2] = b[0] + b[3] * dt, b[1] + b[4] * dt, b[2] + b[5] * dt
            if b[2] < b[10]:
                b[2], b[5], b[3], b[4] = b[10], -b[5] * 0.35, b[3] * 0.5, b[4] * 0.5
            b[9] -= dt
        self._bits = [b for b in self._bits if b[9] > 0]
        for w in self._words:
            w[3] += real_dt
        self._words = [w for w in self._words if w[3] < w[4]]
        for b in self._barks:
            b[2] += real_dt
        self._barks = [b for b in self._barks if b[2] < b[3]]
        for p in self._paper:
            p[3] = min(p[3] + 900 * real_dt, 150)
            p[0] += (p[2] + 40 * math.sin(self.time * 3 + p[4])) * real_dt
            p[1] += p[3] * real_dt
            p[4] += p[5] * real_dt
        self._paper = [p for p in self._paper if p[1] < SIZE[1] + 90]
        power, left, total = self._shake
        if left > 0:
            self._shake[1] = left - real_dt
            k = power * max(0.0, left / total)
            self.offset = (round(self.rng.uniform(-k, k)), round(self.rng.uniform(-k, k)))
        else:
            self._shake, self.offset = [0.0, 0.0, 1.0], (0, 0)
        for name in ("_flash", "_notice"):
            v = getattr(self, name)
            if v:
                v[1] -= real_dt
                if v[1] <= 0:
                    setattr(self, name, None)
        self._streaks = max(0.0, self._streaks - real_dt)

    def draw_world(self, screen, place) -> None:
        sheet = assets.sheet("fx")
        for x, y, z, *_, color, size, left, _floor in self._bits:
            sx, sy = place(x, y, z)
            s = size if left > 0.25 else max(1, int(size * left * 4))
            screen.fill(color, (sx - s // 2, sy - s // 2, s, s))
        for anim, x, y, z, t, scale, _ in self._sprites:
            if t < 0:
                continue
            img, (ox, oy) = sheet.frame(anim, t)
            sx, sy = place(x, y, z)
            if abs(scale - 1) > 0.08:
                step = max(1, round(scale * 5))
                img = _scaled(anim, sheet.index(anim, t), step)
                ox, oy = ox * step / 5, oy * step / 5
            screen.blit(img, (sx + ox, sy + oy))
        for key, at, fixed, t, life, tilt in self._words:
            px, py = fixed or place(*at)
            pop = 1.9 - 0.9 * min(1.0, t / 0.09) if t < 0.09 else 1.0 + 0.10 * (t / life)
            img = _sized(key, round(pop * 20), tilt)
            fade = min(1.0, (life - t) / 0.18)
            img.set_alpha(int(255 * fade))
            screen.blit(img, img.get_rect(center=(px, py - 26 * t / life)))
        for text, follow, t, life in self._barks:
            sx, sy = place(*(follow() if callable(follow) else follow))
            self._bark(screen, text, sx, sy, min(1.0, t / 0.08, (life - t) / 0.15))

    @staticmethod
    def _bark(screen, text, sx, sy, fade):
        img = _bark_image(text)
        img.set_alpha(int(255 * max(0.0, fade)))
        r = img.get_rect(midbottom=(sx, sy))
        r.clamp_ip(screen.get_rect().inflate(-12, -12))
        screen.blit(img, r)

    def draw_screen(self, screen) -> None:
        if self._streaks > 0:
            screen.blit(_streak_frame(int(self.time * 24) % 3), (0, 0))
        for x, y, _, _, a, _, color, s in self._paper:
            c, d = math.cos(a) * s, math.sin(a) * s
            pygame.draw.polygon(screen, color, ((x + c, y + d * 0.5), (x - d * 0.6, y + c * 0.4), (x - c, y - d * 0.5), (x + d * 0.6, y - c * 0.4)))
        if self._flash:
            color, left, total, strength = self._flash
            veil(screen, color, int(strength * left / total))
        if self._notice:
            text, left, total = self._notice
            img = ui.label(text, "caps", 19, ui.CREAM, ui.INK)
            img.set_alpha(int(255 * min(1, left / 0.4, (total - left) / 0.2 + 0.05)))
            screen.blit(img, (SIZE[0] - img.get_width() - 26, SIZE[1] - 40))


@functools.lru_cache(maxsize=512)
def _scaled(anim, index, step):
    sheet = assets.sheet("fx")
    img, _ = sheet.frame(anim, (index + 0.5) / sheet.spec.anims[anim].fps)
    return pygame.transform.smoothscale(img, (max(1, img.get_width() * step // 5), max(1, img.get_height() * step // 5)))


@functools.lru_cache(maxsize=128)
def _bark_image(text):
    f = ui.font("bold", 18)
    lines = ui.wrap(text, f, 250)
    w = max(f.size(s)[0] for s in lines)
    h = f.get_linesize() * len(lines)
    img = ui.swash((w + 54, h + 30), ui.INK, 225, len(text)).copy()
    for i, s in enumerate(lines):
        line = ui.label(s, "bold", 18, ui.CREAM)
        img.blit(line, ((img.get_width() - line.get_width()) // 2, 15 + i * f.get_linesize()))
    return img


@functools.lru_cache(maxsize=3)
def _streak_frame(i):
    r = random.Random(i)
    img = pygame.Surface(SIZE, pygame.SRCALPHA)
    cx, cy = SIZE[0] / 2, SIZE[1] / 2
    for _ in range(70):
        a, near, wide = r.random() * math.tau, r.uniform(0.62, 0.95), r.uniform(0.004, 0.02)
        far = 1.5
        pts = [(cx + math.cos(a) * cx * near * 1.2, cy + math.sin(a) * cy * near * 1.2)]
        for s in (-wide, wide):
            pts.append((cx + math.cos(a + s) * cx * far, cy + math.sin(a + s) * cy * far))
        pygame.draw.polygon(img, (*ui.CREAM, r.randint(60, 150)), pts)
    return img


@functools.lru_cache(maxsize=16)
def _sheet_of(color):
    s = pygame.Surface(SIZE)
    s.fill(color)
    return s


def veil(screen, color=ui.INK, alpha=120) -> None:
    """Tint the whole screen."""
    if alpha > 0:
        s = _sheet_of(tuple(color))
        s.set_alpha(min(255, alpha))
        screen.blit(s, (0, 0))


def letterbox(screen, share=1.0, height=74) -> None:
    """Cinema bars; share 0..1 slides them in."""
    h = int(height * share)
    screen.fill((8, 6, 12), (0, 0, SIZE[0], h))
    screen.fill((8, 6, 12), (0, SIZE[1] - h, SIZE[0], h))


def punch_in(screen, focus, zoom: float) -> None:
    """Magnify the finished frame about a screen point. For freeze frames, not every frame."""
    if zoom <= 1.01:
        return
    w, h = int(SIZE[0] / zoom), int(SIZE[1] / zoom)
    x = max(0, min(SIZE[0] - w, int(focus[0] - w / 2)))
    y = max(0, min(SIZE[1] - h, int(focus[1] - h / 2)))
    screen.blit(pygame.transform.smoothscale(screen.subsurface((x, y, w, h)).copy(), SIZE), (0, 0))
