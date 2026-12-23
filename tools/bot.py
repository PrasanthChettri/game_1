"""Plays the game through the same Actions a keyboard makes. Used by the tests and tools/shots.py.

It relies only on this much of each scene:
  City   .you.x/.y  .riding  .goal  .target()  .nearest_ride()
  Brawl  .you.x/.y  .hero.mass  .foes (each .x .y .alive .threat)
"""
from __future__ import annotations

import math
import random

from mass.actions import Actions
from mass.city import layout


class Bot:
    def __init__(self, seed=0, skill=0.8):
        self.rng, self.skill = random.Random(seed), skill
        self.t = 0
        self.last = set()
        self.stuck = [0.0, (0, 0), 0]

    def __call__(self, scene) -> Actions:
        self.t += 1
        play = getattr(self, "on_" + type(scene).__name__.lower(), None)
        want = play(scene) if play else self.click()
        pressed = want - self.last
        self.last = want
        return Actions(frozenset(want), frozenset(pressed))

    def click(self):
        return {("confirm", "light")[self.t // 24 % 2]} if self.t % 24 < 3 else set()

    # -- the city ------------------------------------------------------------
    @staticmethod
    def steer(dx, dy):
        """Keys that push towards a world direction."""
        kx, ky = dx - dy, dx + dy
        a = round(math.atan2(ky, kx) / (math.pi / 4)) % 8
        return {0: {"right"}, 1: {"right", "down"}, 2: {"down"}, 3: {"down", "left"}, 4: {"left"},
                5: {"left", "up"}, 6: {"up"}, 7: {"up", "right"}}[a]

    def on_city(self, city):
        at = (city.you.x, city.you.y)
        goal = city.target()
        if goal is None:
            return set()
        far = math.dist(at, goal) > 25 or city.goal.kind == "wreck"
        if far and not city.riding:
            goal = city.nearest_ride() or goal
            if math.dist(at, goal) < 2.6 and self.t % 20 == 0:
                return {"use"}
        if self.t % 60 == 0:
            moved = math.dist(at, self.stuck[1])
            self.stuck = [moved, at, 45 if moved < 0.8 else 0]
        if self.stuck[2] > 0:
            self.stuck[2] -= 1
            return self.rng.choice([{"up"}, {"down"}, {"left"}, {"right"}]) if self.stuck[2] == 44 else self.last
        step = goal
        if math.dist(at, goal) > 12:
            for p in layout.route(at, goal):
                if math.dist(at, p) > 5:
                    step = p
                    break
        return self.steer(step[0] - at[0], step[1] - at[1])

    # -- the brawl --------------------------------------------------------------
    def on_brawl(self, brawl):
        foes = [f for f in brawl.foes if f.alive]
        if not foes:
            return set()
        you = brawl.you
        foe = min(foes, key=lambda f: abs(f.x - you.x) + 2 * abs(f.y - you.y))
        dx, dy = foe.x - you.x, foe.y - you.y
        danger = any(f.threat and abs(f.x - you.x) < 2.6 for f in foes)
        if danger and self.rng.random() < self.skill * 0.25:
            return {"dodge", "left" if dx > 0 else "right"}
        if brawl.hero.mass >= 100 and self.t % 30 == 0:
            return {"special"}
        want = set()
        if abs(dy) > 0.12:
            want.add("down" if dy > 0 else "up")
        if abs(dx) > 0.95:
            want.add("right" if dx > 0 else "left")
        elif self.t % 9 < 3:
            want = {"right" if dx > 0 else "left", self.rng.choice(("light", "light", "light", "heavy", "launch"))}
        return want
