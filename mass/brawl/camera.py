"""Follows Velu, leans towards the fight, and punches in on the big moments."""
import functools

import pygame

from mass.brawl.space import FLOOR, LANE, PPM, SCROLL, clamp
from mass.scene import SIZE


@functools.lru_cache(maxsize=1)
def _spare():
    return pygame.Surface(SIZE).convert()


def magnify(screen, focus, zoom):
    """fx.punch_in at a third of the price, cheap enough for every frame: it scales straight onto the screen.
    A small kick lasts a few frames, so it can do without smoothing."""
    w, h = int(SIZE[0] / zoom), int(SIZE[1] / zoom)
    x, y = clamp(int(focus[0] - w / 2), 0, SIZE[0] - w), clamp(int(focus[1] - h / 2), 0, SIZE[1] - h)
    spare = _spare()
    spare.blit(screen, (0, 0), (x, y, w, h))
    scale = pygame.transform.smoothscale if zoom > 1.2 else pygame.transform.scale
    scale(spare.subsurface((0, 0, w, h)), SIZE, screen)


class Camera:
    def __init__(self, x):
        self.scroll = clamp(x * PPM - SIZE[0] / 2, 0, SCROLL)
        self._lean, self._lean_left = 0.0, 0.0
        self._zoom, self._left, self._ease, self._at = 1.0, 0.0, 1.0, (0, 0, 0)

    def lean(self, metres, seconds):
        """Look towards something flying off."""
        self._lean, self._lean_left = metres, seconds

    def kick(self, zoom, at, hold=0.1, ease=0.18):
        """Punch in on a world point, then ease back."""
        if zoom >= self.zoom:
            self._zoom, self._left, self._ease, self._at = zoom, hold + ease, ease, at

    @property
    def zoom(self) -> float:
        return 1 + (self._zoom - 1) * clamp(self._left / self._ease, 0, 1)

    def update(self, sim, dt):
        self._left = max(0.0, self._left - dt)
        self._lean_left -= dt
        you = sim.you
        near = [f.x for f in sim.foes if f.alive and abs(f.x - you.x) < 7]
        middle = you.x + (clamp(sum(near) / len(near) - you.x, -2.4, 2.4) * 0.6 if near else you.face * 0.6)
        if self._lean_left > 0:
            middle += self._lean
        goal = clamp(middle, you.x - 2.7, you.x + 2.7) * PPM - SIZE[0] / 2
        self.scroll += (clamp(goal, 0, SCROLL) - self.scroll) * min(1.0, 4.5 * dt)

    def place(self, x, y, z=0.0, shake=(0, 0)):
        """World metres to screen pixels."""
        return x * PPM - round(self.scroll) + shake[0], FLOOR + y * LANE - z * PPM + shake[1]

    def finish(self, screen):
        """Magnify the drawn world if there is a kick on."""
        zoom = self.zoom
        if zoom > 1.015:
            magnify(screen, self.place(*self._at), zoom)
