"""The interval card, and the retake card after a lost fight."""
from __future__ import annotations

import functools
import math
import random

import pygame

from mass import audio, script, ui
from mass.cinema import parts
from mass.fx import Fx, veil
from mass.scene import SIZE, Scene

INKS = (ui.GOLD, (236, 128, 60), (110, 196, 176), (226, 110, 150), (240, 214, 160))


@functools.lru_cache(maxsize=2)
def _slide(seed: int, dark: tuple, light: tuple, middle: tuple) -> pygame.Surface:
    """A hand-painted sunburst, as shown between reels since for ever."""
    r = random.Random(seed)
    img = pygame.Surface(SIZE)
    img.fill(dark)
    cx, cy = middle
    for i in range(36):
        a = i / 36 * math.tau
        pygame.draw.polygon(img, light if i % 2 else dark, ((cx, cy), *(
            (cx + math.cos(a + s) * 1500, cy + math.sin(a + s) * 1500) for s in (-0.088, 0.088))))
    for _ in range(5200):                              # brush strokes, running out along the rays
        a, d = r.random() * math.tau, r.uniform(30, 1200) * r.uniform(0.4, 1)
        x, y = cx + math.cos(a) * d, cy + math.sin(a) * d
        if not img.get_rect().collidepoint(x, y):
            continue
        lift = r.uniform(-14, 17)
        color = [max(0, min(255, c + lift + r.uniform(-8, 8))) for c in img.get_at((int(x), int(y)))[:3]]
        long, wide = r.uniform(40, 130), r.uniform(4, 12)
        b = a + r.uniform(-0.05, 0.05)
        dx, dy = math.cos(b), math.sin(b)
        pygame.draw.polygon(img, color, [(x + dx * u * long - dy * v * wide, y + dy * u * long + dx * v * wide)
                                         for u, v in ((0, -0.5), (0.1, -0.9), (0.8, -0.8), (1, -0.1), (0.85, 0.7), (0.06, 1))])
    img = pygame.transform.smoothscale(pygame.transform.smoothscale(img, (SIZE[0] * 3 // 4, SIZE[1] * 3 // 4)), SIZE)
    img.blit(parts.vignette((20, 6, 20), 230), (0, 0))
    return img


def _projector(screen, t: float, start=2.2) -> None:
    """Old film: a jumpy lamp, scratches and hairs, worst in the first seconds."""
    tick = int(t * 24)
    r = random.Random(tick * 7919)
    bad = max(0.12, 1 - t / start)
    lamp = r.random()
    if lamp < 0.5 * bad:
        veil(screen, (255, 236, 200), int(110 * bad * r.random()))
    elif lamp > 1 - 0.55 * bad:
        veil(screen, (10, 4, 12), int(170 * bad * r.random()))
    for _ in range(r.randrange(1 + int(5 * bad))):
        x = r.randrange(SIZE[0])
        pygame.draw.line(screen, (250, 236, 210), (x, 0), (x + r.randint(-6, 6), SIZE[1]), 1)
    for _ in range(r.randrange(1 + int(8 * bad))):
        x, y = r.randrange(SIZE[0]), r.randrange(SIZE[1])
        pygame.draw.lines(screen, (24, 12, 20), False, [(x + 9 * j, y + r.randint(-9, 9)) for j in range(r.randint(2, 5))], 2)


class Interval(Scene):
    """INTERVAL, the numbers, and what to do next."""
    pausable = False
    WORDS, NUMBERS, NOTES = 1.0, 2.6, 5.4      # when each part starts

    def __init__(self, hero, streets, again):
        self.hero, self.streets, self.again = hero, streets, again
        self.t = 0.0
        self.menu = parts.Menu(script.INTERVAL_MENU, 32, 50)
        self.fx = Fx(9)
        self._happened = 0

    def enter(self):
        audio.duck(1.0)
        audio.music("interval")

    @property
    def ready(self) -> bool:
        """Everything has been counted, so confirm now picks from the menu."""
        return self.t >= self.NOTES

    def _moments(self):
        lines = len(script.STAT_LINES)
        return [(self.WORDS + 0.22 * i, "word") for i in range(len(script.INTERVAL_WORDS))] + \
               [(self.NUMBERS + 0.42 * i, "number") for i in range(lines)] + [(self.NOTES, "notes")]

    def update(self, actions, dt):
        was = self.ready
        self.t += dt
        if not was and actions.hit("confirm"):
            self.t = self.NOTES
        moments = self._moments()
        while self._happened < len(moments) and moments[self._happened][0] <= self.t:
            kind, first = moments[self._happened][1], self._happened == 0
            if kind == "word":
                audio.play("dhan" if first else "thud", 1.0 if first else 0.6)
                self.fx.shake(14 if first else 5, 0.3)
            elif kind == "number":
                audio.play("blip")
            else:
                audio.play("cheer", 0.7)
                self.fx.confetti(70)
            self._happened += 1
        self.fx.update(dt, dt)
        if not was:
            return None
        picked = self.menu.update(actions, dt)
        if picked == "quit":
            raise SystemExit
        return self.streets() if picked == "streets" else self.again() if picked == "again" else None

    def draw(self, screen):
        t = self.t
        ox, oy = self.fx.offset
        weave = round(1.5 * math.sin(t * 7.3) + math.sin(t * 17.1))            # the film rattles in the gate
        screen.fill((14, 6, 14))
        screen.blit(_slide(4, (112, 26, 36), (150, 52, 36), (640, 150)), (ox, oy + weave))
        self._draw_words(screen, t, ox, oy + weave)
        self._draw_numbers(screen, t)
        if t > self.NOTES:
            self._draw_notes(screen, t - self.NOTES)
            shown = parts.ease((t - self.NOTES) / 0.3)
            back = ui.swash((self.menu.width + 150, 190), (30, 12, 26), 215, 3)
            x = SIZE[0] - 86 - self.menu.width + int(60 * (1 - shown))
            screen.blit(back, (x - 74, 492))
            self.menu.draw(screen, x, 514)
        self.fx.draw_screen(screen)
        _projector(screen, t)

    def _draw_words(self, screen, t, ox, oy):
        big, *others = script.INTERVAL_WORDS
        parts.slam(screen, parts.headline(big[0], 132, ui.CREAM, ui.GOLD, 10), (640 + ox, 104 + oy), t - self.WORDS)
        images = [_sign(words, language, INKS[i]) for i, (words, language) in enumerate(others)]
        images = [img for img in images if img]
        gap = 44
        x = (SIZE[0] - sum(i.get_width() for i in images) - gap * (len(images) - 1)) / 2
        for k, img in enumerate(images):
            parts.slam(screen, img, (x + img.get_width() / 2 + ox, 214 + oy), t - self.WORDS - 0.22 * (k + 1))
            x += img.get_width() + gap

    def _draw_numbers(self, screen, t):
        start = parts.ease((t - self.NUMBERS + 0.3) / 0.35)
        if start <= 0:
            return
        back = ui.swash((570, 400), (30, 12, 26), 215, 0)
        screen.blit(back, (56, 276), (0, 0, int(570 * start), 400))
        for i, (name, words, form) in enumerate(script.STAT_LINES):
            s = (t - self.NUMBERS - 0.42 * i) / 0.55
            if s <= 0:
                continue
            y = 318 + 52 * i
            value = self.hero.stats.get(name, 0) * parts.ease(s)
            screen.blit(ui.label(words, "body", 25), (112, y + 3))
            number = form.format(value)
            size = ui.font("poster", 34).size(number)
            screen.blit(ui.font("poster", 34).render(number, True, ui.GOLD if s >= 1 else ui.CREAM), (570 - size[0], y - 4))

    def _draw_notes(self, screen, t):
        y = 292
        for i, words in enumerate(script.INTERVAL_NOTES):
            f = ui.font("italic", 23)
            for row in ui.wrap(words, f, 500):
                shown = parts.ease((t - 0.25 * i) / 0.3)
                if shown > 0:
                    img = ui.label(row, "italic", 23, ui.CREAM, (60, 14, 28))
                    screen.blit(img, (706 + 40 * (1 - shown), y))
                y += 29
            y += 18


@functools.lru_cache(maxsize=8)
def _sign(words: str, language: str, color: tuple):
    """INTERVAL as the sign painters write it. None where the letters cannot be drawn."""
    f = ui.sign_font(language, 92)
    if f is None:
        return None
    core, rim = f.render(words, True, color), f.render(words, True, ui.INK)
    e = 8
    img = pygame.Surface((core.get_width() + 2 * e + 8, core.get_height() + 2 * e + 8), pygame.SRCALPHA)
    for d in (8, 4, 0):
        for k in range(16):
            a = k / 16 * math.tau
            img.blit(rim, (e + d + round(math.cos(a) * e), e + d + round(math.sin(a) * e)))
    img.blit(core, (e, e))
    img = img.subsurface(img.get_bounding_rect()).copy()
    return pygame.transform.smoothscale(img, (img.get_width() // 2, img.get_height() // 2))


# -- one more take --------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _slate() -> pygame.Surface:
    """The board of the clapper, painted, without its arm."""
    r, k = random.Random(2), 2
    w, h = 640, 330
    img = pygame.Surface((w * k, h * k), pygame.SRCALPHA)
    pygame.draw.rect(img, (24, 20, 34), (0, 0, w * k, h * k), border_radius=10 * k)
    pygame.draw.rect(img, (44, 58, 72), (8 * k, 8 * k, (w - 16) * k, (h - 16) * k), border_radius=6 * k)
    for _ in range(420):
        x, y, long = r.uniform(14, w - 90), r.uniform(14, h - 16), r.uniform(20, 76)
        c = r.uniform(-9, 12)
        pygame.draw.line(img, (44 + c, 58 + c, 74 + c * 1.4), (x * k, y * k), ((x + long) * k, (y + r.uniform(-3, 3)) * k), r.randint(2, 6))
    for y in (74, 226):
        pygame.draw.line(img, (206, 196, 172), (22 * k, y * k), ((w - 22) * k, (y + 1) * k), 3 * k)
    return pygame.transform.smoothscale(img, (w, h))


@functools.lru_cache(maxsize=1)
def _stick() -> pygame.Surface:
    """The striped arm. Its hinge is at the left end."""
    k, w, h = 2, 652, 56
    img = pygame.Surface((w * k, h * k), pygame.SRCALPHA)
    pygame.draw.rect(img, ui.CREAM, (0, 0, w * k, h * k))
    for i in range(-1, 8):
        x = i * 94
        pygame.draw.polygon(img, (34, 26, 42), [(a * k, b * k) for a, b in ((x, h), (x + 47, h), (x + 87, 0), (x + 40, 0))])
    pygame.draw.rect(img, (24, 20, 34), (0, 0, w * k, h * k), 4 * k)
    pygame.draw.circle(img, (206, 160, 70), (22 * k, h // 2 * k), 10 * k)
    return pygame.transform.smoothscale(img, (w, h))


class Retake(Scene):
    """CUT! The director explains. Then the clapper, and the fight again."""
    pausable = False
    CLAP = 0.42                                # from the board snapping to the fight starting

    def __init__(self, take: int, then):
        self.take, self.then = take, then
        self.at, self.t = "cut", 0.0            # cut, board, clap
        self.fx = Fx(take)

    def enter(self):
        audio.music(None, 80)

    def update(self, actions, dt):
        if self.t == 0.0:
            if self.at == "cut":
                audio.play("rip")
                audio.play("whistle", 0.7)
                self.fx.shake(16, 0.4)
                self.fx.flash(seconds=0.2, strength=230)
            elif self.at == "board":
                audio.play("whoosh", 0.6)
            else:
                audio.play("slap")
                self.fx.shake(12, 0.25)
        self.t += dt
        self.fx.update(dt, dt)
        if self.at == "clap":
            return self.then() if self.t >= self.CLAP else None
        if actions.hit("confirm"):
            self.at, self.t = "board" if self.at == "cut" else "clap", 0.0
        elif self.at == "cut" and self.t > 1.7:
            self.at, self.t = "board", 0.0
        return None

    def draw(self, screen):
        ox, oy = self.fx.offset
        screen.fill((10, 14, 20))
        screen.blit(_slide(6, (24, 58, 66), (32, 78, 82), (640, 420)), (ox, oy))
        cut, plea, again, number = script.RETAKE
        if self.at == "cut":
            parts.slam(screen, parts.headline(cut, 190, ui.CREAM, ui.RED, 14), (640 + ox, 350 + oy), self.t)
        else:
            self._draw_board(screen, plea, again, number.format(n=self.take), ox, oy)
        self.fx.draw_screen(screen)

    def _draw_board(self, screen, plea, again, number, ox, oy):
        rise = parts.ease(self.t / 0.4) if self.at == "board" else 1.0
        x, y = 320 + ox, 268 + oy + int(520 * (1 - rise))
        wait = 1.6 * math.sin(self.t * 2.4)
        lift = 15 + wait if self.at == "board" else 15 * (1 - parts.clamp(self.t / 0.07))
        arm, a = pygame.transform.rotozoom(_stick(), lift, 1.0), math.radians(lift)
        dx, dy = _stick().get_width() / 2 - 8, -_stick().get_height() / 2     # from the hinge to the middle of the arm
        screen.blit(_slate(), (x, y))
        screen.blit(pygame.transform.smoothscale(_stick(), (652, 40)), (x - 6, y - 14))
        screen.blit(arm, arm.get_rect(center=(x + 2 + dx * math.cos(a) + dy * math.sin(a), y - 12 - dx * math.sin(a) + dy * math.cos(a))))
        head = ui.label(script.TITLE, "poster", 38, (226, 216, 190))
        screen.blit(head, (x + 30, y + 26))
        img = parts.headline(number, 104, ui.CREAM, ui.GOLD, 7)
        parts.slam(screen, img, (x + 320, y + 152), self.t - 0.45 if self.at == "board" else 1.0)
        f = ui.font("italic", 24)
        for i, row in enumerate(ui.wrap(plea, f, 580)):
            text = ui.label(row, "italic", 24, ui.CREAM)
            screen.blit(text, text.get_rect(midtop=(x + 320, y + 238 + 32 * i)))
        if self.at == "board" and self.t > 0.7:
            ui.key(screen, "confirm", again, (640, 664), 26, "bold")
