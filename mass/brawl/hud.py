"""Velu's face and health, the boss's name and health, mass, the combo count, and what to press."""
import functools

import pygame

from mass import assets, ui
from mass.actions import LABEL
from mass.brawl import lines
from mass.brawl.space import clamp, toward
from mass.scene import SIZE

FACE = {"face_velu": (122, 196, 300, 300), "face_kesavan": (130, 106, 300, 300)}      # where the face is, in each portrait
LESSONS = (("light", "Slap"), ("heavy", "Heavy"), ("launch", "Send him up"), ("dodge", "Dodge"), ("style", "STYLE"))


@functools.lru_cache(maxsize=8)
def _portrait(name, size, left=False):
    """A face cut out of its portrait, on a dab of paint."""
    face = assets.painting(name).subsurface(FACE[name])
    face = pygame.transform.smoothscale(face, (size, size))
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (size // 2, size // 2), size // 2 - 3)
    face.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    out = pygame.Surface((size + 12, size + 12), pygame.SRCALPHA)
    pygame.draw.circle(out, (*ui.INK, 255), (size // 2 + 6, size // 2 + 6), size // 2 + 5)
    pygame.draw.circle(out, (*(ui.MAGENTA if left else ui.TEAL), 255), (size // 2 + 6, size // 2 + 6), size // 2 + 1)
    out.blit(pygame.transform.flip(face, left, False), (6, 6))
    return out


class Hud:
    def __init__(self, hero):
        self.ghost, self.boss_ghost = hero.health, 1.0
        self.count, self.pop = 0, 0.0
        self.learnt = set()
        self.tip, self.tip_left, self.tips_seen = None, 0.0, {}
        self.time = 0.0

    def hear(self, actions):
        self.learnt |= actions.pressed

    def advise(self, name):
        """Show the tip about this the first twice it matters."""
        if self.tips_seen.get(name, 0) < 2:
            self.tips_seen[name] = self.tips_seen.get(name, 0) + 1
            self.tip, self.tip_left = lines.TIPS[name], 2.4

    def update(self, sim, dt):
        self.time += dt
        self.ghost = max(sim.hero.health, toward(self.ghost, sim.hero.health, 28 * dt))
        if sim.boss:
            share = sim.boss.health / sim.boss.full
            self.boss_ghost = max(share, toward(self.boss_ghost, share, 0.22 * dt))
        if sim.combo != self.count:
            self.pop = 0.14 if sim.combo > self.count else 0.0
            self.count = sim.combo
        self.pop = max(0.0, self.pop - dt)
        self.tip_left -= dt

    def draw(self, screen, sim, camera):
        self._velu(screen, sim)
        if sim.boss and sim.phase != "boss":
            self._boss(screen, sim)
        ui.mass_meter(screen, sim.hero.mass, round(self.time * 8) / 8)
        if self.count >= 2:
            self._combo(screen, sim)
        self._far_away(screen, sim, camera)
        if self.tip and self.tip_left > 0:
            ui.key(screen, *self.tip, (640, 118), 28, "bold")
        elif sim.wave == 0 and sim.phase in ("enter", "fight"):
            self._lessons(screen)

    def _velu(self, screen, sim):
        ui.bar(screen, (118, 52, 300, 20), sim.hero.health / 100, ui.RED if sim.hero.health <= 30 else ui.LEAF, ghost=self.ghost / 100)
        screen.blit(_portrait("face_velu", 84), (20, 14))
        screen.blit(ui.poster("VELU", 26, ui.CREAM, ui.GOLD, ui.INK, 3), (116, 14))

    def _boss(self, screen, sim):
        boss = sim.boss
        color = ui.ORANGE if boss.open else ui.RED
        ui.bar(screen, (690, 52, 472, 20), boss.health / boss.full, color, ghost=self.boss_ghost)
        name = ui.poster("COCONUT KESAVAN", 26, ui.CREAM, ui.ORANGE, ui.INK, 3)
        screen.blit(name, (1164 - name.get_width(), 14))
        screen.blit(_portrait("face_kesavan", 84, True), (1168, 14))
        if not boss.raging:
            pygame.draw.rect(screen, ui.CREAM, (690 + 236, 46, 3, 32))

    def _combo(self, screen, sim):
        number = ui.poster(str(self.count), 96, ui.CREAM, ui.GOLD)
        if self.pop > 0:
            k = 1 + 3.2 * self.pop
            number = pygame.transform.scale(number, (int(number.get_width() * k), int(number.get_height() * k)))
        screen.blit(number, number.get_rect(center=(1150, 172)))
        word = ui.poster("HITS", 32, ui.GOLD, ui.ORANGE, ui.INK, 3)
        screen.blit(word, word.get_rect(center=(1150, 238)))
        left = clamp(sim.combo_left / 2.4, 0, 1)
        screen.fill(ui.INK, (1096, 260, 108, 7))
        screen.fill(ui.GOLD, (1098, 262, int(104 * left), 3))

    @staticmethod
    def _far_away(screen, sim, camera):
        """Small signs for whoever has left the picture, mostly upwards."""
        for f in sim.foes:
            if not f.alive and f.state != "air":
                continue
            sx, sy = camera.place(f.x, f.y, f.z + 0.95)
            if sy < -30:
                sign, at = f"{f.z:.1f} m UP", (clamp(sx, 90, SIZE[0] - 90), 112)
                pygame.draw.polygon(screen, ui.GOLD, ((at[0], at[1] - 32), (at[0] - 13, at[1] - 14), (at[0] + 13, at[1] - 14)))
            elif sx < -40 or sx > SIZE[0] + 40:
                left = sx < 0
                away = (-sx if left else sx - SIZE[0]) / 150
                sign, at = f"{away:.0f} m" if away >= 1 else "", (60 if left else SIZE[0] - 60, clamp(sy, 200, 560))
                tip = at[0] - 44 if left else at[0] + 44
                back = tip + 18 if left else tip - 18
                pygame.draw.polygon(screen, ui.RED if f.threat else ui.GOLD, ((tip, at[1]), (back, at[1] - 13), (back, at[1] + 13)))
            else:
                continue
            word = ui.label(sign, "caps", 20, ui.CREAM, ui.INK)
            screen.blit(word, word.get_rect(center=at))

    def _lessons(self, screen):
        """The keys, along the bottom; one disappears once it has been tried."""
        x = 540
        for action, words in LESSONS:
            if action not in self.learnt:
                w = max(ui.label(LABEL[action], "caps", 18, ui.INK).get_width() + 16, 30) + 10 \
                    + ui.label(words, "body", 18, ui.CREAM, ui.INK).get_width()
                ui.key(screen, action, words, (x + w / 2, 688), 18)
                x += w + 40
