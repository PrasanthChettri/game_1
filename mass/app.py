"""The window and the loop: fixed 60 updates a second, drawn as often as the screen allows."""
from __future__ import annotations

import pygame

from mass import assets, audio
from mass.actions import Actions, Keyboard
from mass.cinema.pause import Pause
from mass.scene import DT, SIZE, Scene


class Game:
    """Holds the current scene. Tests drive tick() directly, with no window."""

    def __init__(self, first: Scene):
        self.scene = first
        first.enter()

    def tick(self, actions: Actions) -> bool:
        """One 60th of a second. True if the scene changed."""
        nxt = Pause(self.scene) if actions.hit("pause") and self.scene.pausable else self.scene.update(actions, DT)
        if nxt is None or nxt is self.scene:
            return False
        self.scene = nxt
        audio.quiet()                            # engines never drone on under a talk or the pause menu
        nxt.enter()
        return True


def run() -> None:
    pygame.init()
    screen = pygame.display.set_mode(SIZE, pygame.SCALED | pygame.RESIZABLE, vsync=1)
    pygame.display.set_caption("MASS ENTRY")
    audio.start()
    from mass import story                      # imported late so the window appears first
    from mass.cinema.title import loading

    def progress(share):
        pygame.event.pump()
        loading(screen, share)
        pygame.display.flip()

    progress(0.0)
    assets.preload(progress)
    game, keys, clock, owed = Game(story.begin()), Keyboard(), pygame.time.Clock(), 0.0
    while True:
        owed = min(owed + clock.tick(120) / 1000, 4 * DT)
        events = pygame.event.get()
        if any(e.type == pygame.QUIT for e in events):
            return
        actions = keys.read(events)
        if actions.hit("full"):
            pygame.display.toggle_fullscreen()
        if actions.hit("mute"):
            audio.toggle_mute()
        if owed < DT and actions.pressed:
            owed = DT                            # never lose a key press to a short frame
        while owed >= DT:
            owed -= DT
            if game.tick(actions):
                keys.release()
                actions = Actions()
            else:
                actions = Actions(actions.held)
        game.scene.draw(screen)
        pygame.display.flip()
