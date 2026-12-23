"""Lettering, painted panels, meters and key prompts, shared by every scene."""
from __future__ import annotations

import functools
import math
import os

import pygame

from mass.actions import LABEL
from mass.assets import path

# The palette. Warm paint on cold shadow.
INK = (24, 20, 34)
NIGHT = (30, 36, 50)
TEAL = (38, 112, 116)
CREAM = (240, 226, 196)
DIM = (168, 158, 140)
GOLD = (248, 190, 60)
ORANGE = (232, 112, 40)
RED = (200, 44, 34)
MAGENTA = (184, 48, 104)
LEAF = (96, 140, 60)

_FACES = {"poster": ("impact.ttf", "impact"), "body": ("georgia.ttf", "georgia"), "italic": ("georgiai.ttf", "georgia"),
          "bold": ("georgiab.ttf", "georgia"), "caps": ("bahnschrift.ttf", "arialnarrow")}
_WINDOWS = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts")


@functools.lru_cache(maxsize=None)
def font(face: str = "body", size: int = 22) -> pygame.font.Font:
    """face: poster (shouting), body, italic, bold (reading), caps (labels)."""
    if not pygame.font.get_init():
        pygame.font.init()
    file, fallback = _FACES[face]
    file = os.path.join(_WINDOWS, file)
    return pygame.font.Font(file, size) if os.path.exists(file) else pygame.font.SysFont(fallback, size)


SCRIPTS = {"tamil": "Taml", "telugu": "Telu", "malayalam": "Mlym", "kannada": "Knda"}


@functools.lru_cache(maxsize=None)
def sign_font(language: str, size: int, bold: bool = True):
    """Font for Indian scripts. Always use this: without set_script() the letters come out scrambled.
    Returns None where no such font is installed."""
    if not pygame.font.get_init():
        pygame.font.init()
    file = os.path.join(_WINDOWS, "Nirmala.ttc")
    if not os.path.exists(file):
        return None
    f = pygame.font.Font(file, size)
    f.set_script(SCRIPTS[language])
    f.bold = bold
    return f


@functools.lru_cache(maxsize=1024)
def label(text: str, face="body", size=22, color=CREAM, edge=None, edge_px=2) -> pygame.Surface:
    """One line of text, optionally outlined."""
    f = font(face, size)
    core = f.render(text, True, color)
    if edge is None:
        return core
    out = pygame.Surface((core.get_width() + 2 * edge_px, core.get_height() + 2 * edge_px), pygame.SRCALPHA)
    rim = f.render(text, True, edge)
    for k in range(12):
        a = k / 12 * 2 * math.pi
        out.blit(rim, (edge_px + round(math.cos(a) * edge_px), edge_px + round(math.sin(a) * edge_px)))
    out.blit(core, (edge_px, edge_px))
    return out


@functools.lru_cache(maxsize=512)
def poster(text: str, size=96, fill=GOLD, low=ORANGE, edge=INK, depth=7) -> pygame.Surface:
    """Film-poster lettering: two-tone fill, thick outline, solid block shadow."""
    f = font("poster", size)
    core = f.render(text, True, (255, 255, 255))
    w, h = core.get_size()
    ramp = pygame.Surface((1, 2), pygame.SRCALPHA)
    ramp.set_at((0, 0), (*fill, 255))
    ramp.set_at((0, 1), (*low, 255))
    core.blit(pygame.transform.smoothscale(ramp, (w, h)), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    e = max(2, size // 18)
    out = pygame.Surface((w + 2 * e + depth, h + 2 * e + depth), pygame.SRCALPHA)
    rim = f.render(text, True, edge)
    for d in range(depth, -1, -1):
        for k in range(12 if d in (0, depth) else 4):
            a = k / (12 if d in (0, depth) else 4) * 2 * math.pi
            out.blit(rim, (e + d + round(math.cos(a) * e), e + d + round(math.sin(a) * e)))
    out.blit(core, (e, e))
    return out


def wrap(text: str, f: pygame.font.Font, width: int) -> list:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and f.size(trial)[0] > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


@functools.lru_cache(maxsize=256)
def swash(size: tuple, color=INK, alpha=225, variant=0) -> pygame.Surface:
    """A painted brush stroke to sit behind text."""
    file = path("ui", f"swash{variant % 4}.png")
    if os.path.exists(file):
        img = pygame.transform.smoothscale(pygame.image.load(file).convert_alpha(), size)
    else:
        img = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.rect(img, (255, 255, 255, 255), img.get_rect(), border_radius=size[1] // 3)
    img.fill((*color, alpha), special_flags=pygame.BLEND_RGBA_MULT)
    return img


@functools.lru_cache(maxsize=8)
def column(size=(470, 720)) -> pygame.Surface:
    """The dark painted column that dialogue scrolls in."""
    file = path("ui", "column.png")
    if os.path.exists(file):
        return pygame.transform.smoothscale(pygame.image.load(file).convert_alpha(), size)
    img = pygame.Surface(size, pygame.SRCALPHA)
    img.fill((18, 18, 28, 228))
    return img


def key(screen, action: str, words: str, center: tuple, size=24, face="body") -> pygame.Rect:
    """A key cap with words beside it, centred on `center`."""
    cap = label(LABEL[action], "caps", size, INK)
    text = label(words, face, size, CREAM, INK)
    cw, ch = max(cap.get_width() + 16, size + 12), size + 12
    w = cw + 10 + text.get_width()
    x, y = int(center[0] - w / 2), int(center[1] - ch / 2)
    back = swash((w + 70, ch + 30), INK, 190, len(words))
    screen.blit(back, (x - 35, y - 15))
    pygame.draw.rect(screen, (120, 104, 84), (x, y + 3, cw, ch), border_radius=6)
    pygame.draw.rect(screen, CREAM, (x, y, cw, ch), border_radius=6)
    screen.blit(cap, cap.get_rect(center=(x + cw // 2, y + ch // 2)))
    screen.blit(text, (x + cw + 10, y + (ch - text.get_height()) // 2))
    return pygame.Rect(x, y, w, ch)


def bar(screen, rect, share: float, color, back=INK, ghost: float = 0.0) -> None:
    """A hand-painted bar. ghost is where the value was a moment ago."""
    r = pygame.Rect(rect)
    screen.blit(swash((r.w + 36, r.h + 26), back, 235, 1), (r.x - 18, r.y - 13))
    share = max(0.0, min(1.0, share))
    if ghost > share:
        screen.blit(swash((r.w, r.h + 6), CREAM, 200, 2), (r.x, r.y - 3), (0, 0, int(r.w * min(1, ghost)), r.h + 6))
    if share > 0:
        screen.blit(swash((r.w, r.h + 6), color, 255, 2), (r.x, r.y - 3), (0, 0, max(3, int(r.w * share)), r.h + 6))


def mass_meter(screen, mass: float, t: float, at=(36, 640), width=300, prompt="PUNCH DIALOGUE") -> None:
    """The MASS meter: same place and look in the city and the brawl.
    prompt is what `special` does when it is full; pass "" where it does nothing."""
    full = mass >= 100
    pulse = 0.5 + 0.5 * math.sin(t * 9)
    color = tuple(int(a + (b - a) * pulse) for a, b in zip(GOLD, CREAM)) if full else GOLD
    word = poster("MASS", 38, color, ORANGE, INK, 4)
    screen.blit(word, (at[0], at[1] - 6))
    bar(screen, (at[0] + word.get_width() + 14, at[1] + 10, width, 20), mass / 100, color)
    if full and prompt:
        key(screen, "special", prompt, (at[0] + word.get_width() + 14 + width / 2, at[1] - 26), 20, "bold")
