"""Loading, title and certificate screens."""
from __future__ import annotations

import functools
import math
import os
import random

import pygame

from mass import assets, audio, script, ui
from mass.cast import PAINTINGS
from mass.cinema import parts
from mass.fx import Fx, veil
from mass.scene import SIZE, Scene


# -- loading ---------------------------------------------------------------------------
def loading(screen, share: float) -> None:
    """One picture of the loading screen, share 0..1 of the way through."""
    share = parts.clamp(share)
    screen.fill((26, 18, 34))
    screen.blit(parts.vignette((10, 6, 16), 255), (0, 0))
    word = ui.poster(script.TITLE, 74, ui.GOLD, ui.ORANGE, ui.INK, 6)
    screen.blit(word, word.get_rect(center=(SIZE[0] // 2, 262)))
    left, wide, y = 330, 620, 432
    ui.bar(screen, (left, y, wide, 20), share, ui.GOLD, (62, 40, 60))
    _coconut(screen, left + wide * share, y - 27, 27, share * wide / 27)
    joke = script.LOADING[min(len(script.LOADING) - 1, int(share * len(script.LOADING)))]
    text = ui.label(joke + "...", "italic", 27, ui.CREAM)
    screen.blit(text, text.get_rect(center=(SIZE[0] // 2, 506)))


def _coconut(screen, x, y, r, turn) -> None:
    """Rolling along, with the three-eyed look coconuts have."""
    pygame.draw.circle(screen, (44, 24, 34), (x, y), r + 3)
    pygame.draw.circle(screen, (128, 78, 42), (x, y), r)
    pygame.draw.circle(screen, (166, 108, 58), (x - r * 0.22, y - r * 0.26), r * 0.62)
    for k in range(14):
        a = turn + k / 14 * math.tau
        b = a + 0.5
        pygame.draw.line(screen, (88, 50, 34), (x + math.cos(a) * r * 0.95, y + math.sin(a) * r * 0.95),
                         (x + math.cos(b) * r * 0.62, y + math.sin(b) * r * 0.62), 2)
    for k in range(3):
        a = turn + k / 3 * math.tau
        pygame.draw.circle(screen, (44, 24, 34), (x + math.cos(a) * r * 0.32, y + math.sin(a) * r * 0.32), 4)


# -- the title ----------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _logo() -> pygame.Surface:
    if not os.path.exists(assets.path(PAINTINGS["logo"][0])):
        return parts.headline(script.TITLE, 120, depth=10)
    return pygame.transform.smoothscale(assets.painting("logo"), (600, 240))


@functools.lru_cache(maxsize=1)
def _poster() -> pygame.Surface:
    """The title painting with a soft beam from the projector across it."""
    small = pygame.Surface((80, 45))
    for y in range(45):
        for x in range(80):
            a = math.atan2(y + 6, 84 - x)
            d = max(0.0, math.cos((a - 0.42) * 5.2)) ** 3 * 0.8 + max(0.0, math.cos((a - 0.95) * 9)) ** 3 * 0.45
            d *= 1 - math.hypot(80 - x, y) / 110
            d = max(0.0, d)
            small.set_at((x, y), (int(74 * d), int(50 * d), int(24 * d)))
    img = assets.painting("title").copy()
    img.blit(pygame.transform.smoothscale(small, img.get_size()), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    return img


class Title(Scene):
    """The poster, moving a little, and the menu."""
    pausable = False
    LAND = 0.7                                  # when the logo hits

    def __init__(self, then):
        self.then = then
        self.t = 0.0
        self.menu = parts.Menu(script.MENU, 38, 58)
        self.reading = None                     # seconds the controls page has been up, or None
        self.fx = Fx(2)
        r = random.Random(4)
        self.motes = [(r.uniform(0, 1400), r.uniform(0, 760), r.uniform(8, 40), r.uniform(0, 7), r.choice((2, 2, 3, 4)))
                      for _ in range(70)]

    def enter(self):
        audio.duck(1.0)
        audio.music("title")

    def update(self, actions, dt):
        before, self.t = self.t, self.t + dt
        if before < self.LAND <= self.t:
            audio.play("dhan")
            audio.play("thunder", 0.6)
            self.fx.flash(seconds=0.3, strength=220)
            self.fx.shake(13, 0.4)
        self.fx.update(dt, dt)
        if self.reading is not None:
            self.reading += dt
            if actions.hit("confirm", "pause"):
                self.reading = None
            return None
        picked = self.menu.update(actions, dt)
        if picked == "start":
            return self.then()
        if picked == "controls":
            self.reading = 0.0
        elif picked == "quit":
            raise SystemExit
        return None

    def draw(self, screen):
        t = self.t
        zoom = 1.05 + 0.025 * math.sin(t * 0.21)
        focus = (0.5 + 0.02 * math.sin(t * 0.17), 0.5 + 0.015 * math.sin(t * 0.23))
        parts.fill_with(screen, _poster(), zoom, focus, self.fx.offset)
        for x, y, speed, turn, size in self.motes:
            px = (x + speed * t + 14 * math.sin(t * 0.8 + turn)) % 1320 - 20
            py = (y - speed * 0.5 * t + 9 * math.sin(t * 1.1 + turn)) % 760 - 20
            glow = 0.5 + 0.5 * math.sin(t * 1.6 + turn)
            screen.fill((210 + 40 * glow, 170 + 50 * glow, 100 + 60 * glow), (px, py, size, size))
        if self.reading is not None:
            parts.controls_page(screen, self.reading / 0.25)
            self.fx.draw_screen(screen)
            return
        logo = _logo()
        parts.slam(screen, logo, (46 + logo.get_width() // 2, 26 + logo.get_height() // 2), t - self.LAND)
        if t > self.LAND + 0.5:
            words = ui.label(script.TAGLINE, "italic", 26, ui.CREAM, ui.INK)
            words.set_alpha(int(255 * parts.clamp((t - self.LAND - 0.5) / 0.4)))
            screen.blit(words, (92, 40 + logo.get_height()))
        self.menu.draw(screen, 92, 470)
        self._draw_billing(screen)
        self.fx.draw_screen(screen)
        if t < 0.6:
            veil(screen, (0, 0, 0), int(255 * (1 - t / 0.6)))

    @staticmethod
    def _draw_billing(screen):
        parts_of = [ui.label(words, "caps", 17, (236, 220, 188), ui.INK) for words in script.BILLING.split("  ")]
        x = (SIZE[0] - sum(p.get_width() for p in parts_of) - 22 * (len(parts_of) - 1)) // 2
        screen.blit(ui.swash((SIZE[0] - 60, 46), (18, 10, 26), 190, 2), (30, 667))
        for p in parts_of:
            screen.blit(p, (x, 678))
            x += p.get_width() + 22


# -- the certificate ----------------------------------------------------------------------------
PAPER = (820, 560)


def _moustache(img, color, cx, cy, s) -> None:
    """The emblem of the board: magnificent, curled at both ends."""
    for side in (-1, 1):
        top, low = [], []
        for i in range(25):
            u = i / 24
            x = cx + side * 124 * u * s
            mid = cy + (20 * math.sin(u * 2.7) - 62 * u ** 3.4) * s
            fat = (8 + 13 * math.sin(math.pi * min(1.0, u * 1.25)) - 6.5 * u) * s
            top.append((x, mid - fat))
            low.append((x, mid + fat))
        pygame.draw.polygon(img, color, top + low[::-1])
        pygame.draw.circle(img, color, (cx + side * 117 * s, cy - 52 * s), 10 * s)


@functools.lru_cache(maxsize=1)
def _document() -> pygame.Surface:
    """The certificate on yellowed paper, not yet stamped."""
    r, k = random.Random(12), 2
    w, h = PAPER
    ink = (74, 34, 44)
    img = pygame.Surface((w * k, h * k))
    img.fill((226, 200, 146))
    for _ in range(1500):                          # brushed and handled
        x, y, long = r.uniform(-40, w), r.uniform(0, h), r.uniform(20, 130)
        c = r.uniform(-11, 11)
        pygame.draw.line(img, (226 + c, 200 + c, 146 + c * 1.3), (x * k, y * k), ((x + long) * k, (y + r.uniform(-8, 8)) * k), r.randint(3, 14))
    stain = pygame.Surface((w * k, h * k), pygame.SRCALPHA)
    for ring in range(3):                          # somebody's coffee
        pygame.draw.circle(stain, (142, 84, 40, 34 + 18 * ring), ((w - 118) * k, (h - 96) * k), (62 - 2 * ring) * k, (9 - 3 * ring) * k)
    for _ in range(80):
        x, y = r.uniform(0, w), r.choice((r.uniform(0, 26), r.uniform(h - 26, h)))
        pygame.draw.circle(stain, (150, 96, 44, 22), (x * k, y * k), r.uniform(12, 46) * k)
    for _ in range(50):
        x, y = r.choice((r.uniform(0, 20), r.uniform(w - 20, w))), r.uniform(0, h)
        pygame.draw.circle(stain, (150, 96, 44, 22), (x * k, y * k), r.uniform(12, 46) * k)
    img.blit(stain, (0, 0))
    for y in (h / 3, 2 * h / 3):                   # it has been folded in a shirt pocket
        pygame.draw.line(img, (196, 166, 114), (0, y * k), (w * k, (y + 2) * k), 3)
        pygame.draw.line(img, (240, 220, 172), (0, y * k + 4), (w * k, (y + 2) * k + 4), 3)
    for inset, line in ((22, 5), (32, 2)):
        pygame.draw.rect(img, ink, (inset * k, inset * k, (w - 2 * inset) * k, (h - 2 * inset) * k), line * k // 2 + 1)
    _moustache(img, ink, w // 2 * k, 92 * k, 0.62 * k)
    board, certified, contents, *claims = script.CERTIFICATE
    y = 128
    for words, face, size, gap in ((board, "bold", 30, 60), (certified, "body", 27, 62), (contents, "body", 19, 62),
                                   *((c, "italic", 21, 34) for c in claims)):
        text = ui.font(face, size * k).render(words, True, ink)
        img.blit(text, text.get_rect(midtop=(w // 2 * k, y * k)))
        y += gap
        if words in (board, contents):
            pygame.draw.line(img, ink, ((w // 2 - 150) * k, (y - 14) * k), ((w // 2 + 150) * k, (y - 14) * k), 2)
    out = pygame.Surface((w * k, h * k), pygame.SRCALPHA)
    out.blit(img, (0, 0))
    for side in range(4):                          # torn edges
        n = 260
        for i in range(n):
            u, deep = i / n, (r.uniform(0, 3) if r.random() < 0.9 else r.uniform(4, 10)) * k
            x, y = ((u * w * k, 0), (u * w * k, h * k), (0, u * h * k), (w * k, u * h * k))[side]
            pygame.draw.circle(out, (0, 0, 0, 0), (x, y), deep)
    return pygame.transform.smoothscale(out, PAPER)


@functools.lru_cache(maxsize=1)
def _stamp() -> pygame.Surface:
    """A big rubber M, badly inked."""
    r, k, size = random.Random(3), 2, 230
    img = pygame.Surface((size * k, size * k), pygame.SRCALPHA)
    red, c = (188, 30, 38, 225), size // 2 * k
    pygame.draw.circle(img, red, (c, c), 108 * k, 8 * k)
    pygame.draw.circle(img, red, (c, c), 92 * k, 3 * k)
    letter = ui.font("poster", 130 * k).render("M", True, red[:3])
    img.blit(letter, letter.get_rect(center=(c, c + 2 * k)))
    for _ in range(700):
        x, y = r.uniform(0, size * k), r.uniform(0, size * k)
        pygame.draw.line(img, (0, 0, 0, 0), (x, y), (x + r.uniform(3, 26), y + r.uniform(-3, 3)), r.randint(1, 3))
    img.fill((255, 255, 255, 222), special_flags=pygame.BLEND_RGBA_MULT)
    return pygame.transform.rotozoom(img, 14, 0.84 / k)


class Certificate(Scene):
    """Slapped on the table, read, and stamped."""
    pausable = False
    STAMP, LONG = 1.5, 9.0                      # when the stamp lands; when the film starts by itself

    def __init__(self, then):
        self.then, self.t, self.fx = then, 0.0, Fx(6)

    def enter(self):
        audio.music(None)

    def update(self, actions, dt):
        before, self.t = self.t, self.t + dt
        if before < 0.18 <= self.t:
            audio.play("thud", 0.7)
            self.fx.shake(5, 0.2)
        if before < self.STAMP <= self.t:
            audio.play("heavy")
            self.fx.shake(13, 0.3)
        self.fx.update(dt, dt)
        return self.then() if actions.hit("confirm") or self.t > self.LONG else None

    def draw(self, screen):
        ox, oy = self.fx.offset
        screen.blit(_table(), (0, 0))
        fall = parts.ease(self.t / 0.2)
        page = _laid()
        if fall < 1:
            k = 1 + 0.5 * (1 - fall)
            page = pygame.transform.smoothscale(page, (int(page.get_width() * k), int(page.get_height() * k)))
        screen.blit(page, page.get_rect(center=(640 + ox, 356 + oy)))
        t = self.t - self.STAMP
        if t > -0.12:
            img, k = _stamp(), 1 + 1.6 * parts.clamp(-t / 0.12)
            if k > 1.01:
                img = pygame.transform.smoothscale(img, (int(img.get_width() * k), int(img.get_height() * k)))
            screen.blit(img, img.get_rect(center=(588 + ox, 536 + oy)))
        if t > 0.8:
            parts.advance_mark(screen, self.t, 0.0, SIZE[0] - 26, SIZE[1] - 32)
        self.fx.draw_screen(screen)


@functools.lru_cache(maxsize=1)
def _laid() -> pygame.Surface:
    """The document, slightly crooked, with its shadow."""
    page = pygame.transform.rotozoom(_document(), -1.8, 1.0)
    dark = page.copy()
    dark.fill((22, 8, 34, 130), special_flags=pygame.BLEND_RGBA_MULT)
    out = pygame.Surface((page.get_width() + 24, page.get_height() + 24), pygame.SRCALPHA)
    out.blit(dark, (18, 20))
    out.blit(page, (4, 2))
    return out


@functools.lru_cache(maxsize=1)
def _table() -> pygame.Surface:
    """A government desk, painted teal some time ago."""
    r = random.Random(7)
    img = pygame.Surface(SIZE)
    img.fill((34, 62, 68))
    for _ in range(2400):
        x, y, long = r.uniform(-120, SIZE[0]), r.uniform(0, SIZE[1]), r.uniform(60, 260)
        c = r.uniform(-9, 11)
        pygame.draw.line(img, (34 + c * 1.2, 62 + c, 68 + c), (x, y), (x + long, y + r.uniform(-5, 5)), r.randint(2, 9))
    img.blit(parts.vignette((12, 8, 26), 240), (0, 0))
    return img
