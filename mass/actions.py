"""Input as named actions, so a test bot can play exactly what a keyboard plays."""
from __future__ import annotations

from dataclasses import dataclass

import pygame

KEYS = {
    pygame.K_w: "up", pygame.K_UP: "up", pygame.K_s: "down", pygame.K_DOWN: "down",
    pygame.K_a: "left", pygame.K_LEFT: "left", pygame.K_d: "right", pygame.K_RIGHT: "right",
    pygame.K_j: "light", pygame.K_k: "heavy", pygame.K_l: "launch", pygame.K_i: "special",
    pygame.K_q: "style", pygame.K_SPACE: "dodge", pygame.K_e: "use", pygame.K_h: "horn",
    pygame.K_RETURN: "confirm", pygame.K_KP_ENTER: "confirm", pygame.K_ESCAPE: "pause",
    pygame.K_1: "one", pygame.K_2: "two", pygame.K_3: "three",
    pygame.K_m: "mute", pygame.K_F11: "full",
}
# What to print on a key prompt for each action.
LABEL = {"up": "W", "down": "S", "left": "A", "right": "D", "light": "J", "heavy": "K", "launch": "L",
         "special": "I", "style": "Q", "dodge": "SPACE", "use": "E", "horn": "H", "confirm": "ENTER",
         "pause": "ESC", "one": "1", "two": "2", "three": "3", "mute": "M", "full": "F11"}


@dataclass(frozen=True)
class Actions:
    held: frozenset = frozenset()
    pressed: frozenset = frozenset()       # went down this tick

    def axis(self) -> tuple:
        """(x, y) from -1 to 1: x right, y down the screen."""
        return (("right" in self.held) - ("left" in self.held), ("down" in self.held) - ("up" in self.held))

    def hit(self, *names) -> bool:
        """Was any of these pressed this tick?"""
        return any(n in self.pressed for n in names)


NOTHING = Actions()


class Keyboard:
    def __init__(self):
        self.down: set = set()

    def read(self, events) -> Actions:
        pressed = set()
        for e in events:
            if e.type == pygame.KEYDOWN and e.key in KEYS and not getattr(e, "repeat", False):
                self.down.add(KEYS[e.key])
                pressed.add(KEYS[e.key])
            elif e.type == pygame.KEYUP and e.key in KEYS:
                self.down.discard(KEYS[e.key])
            elif e.type == pygame.WINDOWFOCUSLOST:
                self.down.clear()
        return Actions(frozenset(self.down), frozenset(pressed))

    def release(self) -> None:
        """Forget held keys, so a key held in one scene does nothing in the next."""
        self.down.clear()
