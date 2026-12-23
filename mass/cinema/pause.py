"""Pause menu over the frozen scene."""
from __future__ import annotations

from mass import audio, script, ui
from mass.cinema import parts
from mass.fx import veil
from mass.scene import SIZE, Scene


class Pause(Scene):
    """Resume, controls, mute, quit. Leaves `under` exactly as it was."""
    pausable = False

    def __init__(self, under: Scene):
        self.under = under
        self.reading = False                # the controls page is up
        self.t = 0.0
        self._still = None                  # the frozen picture
        words = {name: text for text, name in script.MENU}
        self.menu = parts.Menu((("RESUME", "resume"), (words["controls"], "controls"), ("SOUND: ON", "mute"),
                                (words["quit"], "quit")), 38, 62)

    def enter(self):
        audio.duck(0.3)

    def update(self, actions, dt):
        self.t += dt
        if self.reading:
            self.reading = not actions.hit("confirm", "pause")
            return None
        if actions.hit("pause"):
            return self._back()
        picked = self.menu.update(actions, dt)
        if picked == "resume":
            return self._back()
        if picked == "controls":
            self.reading, self.t = True, 0.0
        elif picked == "mute":
            audio.toggle_mute()
            audio.duck(0.3)
        elif picked == "quit":
            raise SystemExit
        return None

    def _back(self):
        audio.duck(1.0)
        return self.under

    def draw(self, screen):
        if self._still is None:
            self.under.draw(screen)
            veil(screen, (30, 16, 46), 150)
            screen.blit(parts.vignette(), (0, 0))
            self._still = screen.copy()
        screen.blit(self._still, (0, 0))
        if self.reading:
            parts.controls_page(screen, self.t / 0.25)
            return
        items = [(("SOUND: OFF" if audio._muted else "SOUND: ON") if name == "mute" else text, name) for text, name in self.menu.items]
        self.menu.items = tuple(items)
        parts.slam(screen, parts.headline("PAUSED", 112, ui.CREAM, ui.GOLD, 9), (SIZE[0] // 2, 196), self.t + 0.05)
        x = (SIZE[0] - self.menu.width) // 2
        screen.blit(ui.swash((self.menu.width + 190, 310), (24, 14, 34), 225, 1), (x - 95, 304))
        self.menu.draw(screen, x, 334)
