"""Lets the bot play and photographs what happens, without a window.

    python -m tools.shots OUT_DIR --until Brawl --every 2 --seconds 40
    python -m tools.shots OUT_DIR --only City --every 1 --seconds 30 --seed 3

--until starts saving once that scene is reached; --only saves nothing but that scene.
Also writes OUT_DIR/all.png, a contact sheet of everything saved.
"""
from __future__ import annotations

import argparse
import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from mass.scene import SIZE


def montage(images, out, across=4, width=480):
    h = width * SIZE[1] // SIZE[0]
    page = pygame.Surface((across * width, math.ceil(len(images) / across) * h))
    for i, img in enumerate(images):
        page.blit(pygame.transform.smoothscale(img, (width, h)), (i % across * width, i // across * h))
    pygame.image.save(page, out)


def film(game, bot, out, seconds=30.0, every=2.0, until=None, only=None, limit=600.0):
    """Play `game` with `bot`; save a frame every `every` seconds for `seconds` once `until` is reached."""
    os.makedirs(out, exist_ok=True)
    screen = pygame.display.get_surface() or pygame.display.set_mode(SIZE)
    saved, began = [], None
    for tick in range(int(limit * 60)):
        name = type(game.scene).__name__
        if began is None and (until or only or name) == name:
            began = tick
        if began is not None:
            if tick - began > seconds * 60:
                break
            if (tick - began) % max(1, int(every * 60)) == 0 and only in (None, name):
                game.scene.draw(screen)
                pygame.image.save(screen, os.path.join(out, f"{len(saved):03d}_{name}.png"))
                saved.append(screen.copy())
        game.tick(bot(game.scene))
    if saved:
        montage(saved, os.path.join(out, "all.png"))
    return saved


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out")
    p.add_argument("--until")
    p.add_argument("--only")
    p.add_argument("--every", type=float, default=2.0)
    p.add_argument("--seconds", type=float, default=30.0)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    pygame.init()
    pygame.display.set_mode(SIZE)
    from mass import story
    from mass.app import Game
    from tools.bot import Bot
    print(len(film(Game(story.begin()), Bot(a.seed), a.out, a.seconds, a.every, a.until, a.only)), "frames saved to", a.out)
