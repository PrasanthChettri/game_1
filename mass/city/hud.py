"""What is painted on the glass in the city: the objective, the way there, the small map, meters, prompts and hints."""
from __future__ import annotations

import functools
import math

import pygame

from mass import iso, script, ui
from mass.actions import LABEL
from mass.city import layout, occluders, space, velu
from mass.scene import SIZE

MAP = (232, 131)
MAP_AT = (SIZE[0] - MAP[0] - 26, 24)
NAMES = {"auto": "the auto", "lorry": "the lorry", "jeep": "the jeep", "sedan": "the saloon", "bus": "the bus"}


class Coach:
    """One-line hints, each shown the first time it is any use, until it is done or has been read."""
    READ = 5.0
    LIST = (                                    # name, keys, words, when it helps, which presses count as done
        ("walk", ("up", "left", "down", "right"), "Walk. Two keys together follow the road", lambda w: not w.ride and w.you.state == "free", ()),
        ("dodge", ("dodge",), "Dodge", lambda w: any(h.state == "tell" for h in w.gang.husks), ("dodge",)),
        ("sky", ("launch",), "Slap the jeep into the sky (25 MASS)", lambda w: w.hero.mass >= velu.JEEP_PRICE and _jeep_near(w, 7), ("launch", "heavy")),
        ("mass", ("style",), "Not enough MASS. Do some STYLE", lambda w: w.asked_for_mass, ("style",)),
        ("slap", ("light",), "Slap. They enjoy it", lambda w: _folk_near(w, 3.0) > 0, ("light",)),
        ("style", ("style",), "Do STYLE where people can see", lambda w: _folk_near(w, velu.FANS) >= 2, ("style",)),
        ("launch", ("launch",), "Send someone to the next district", lambda w: _folk_near(w, 3.0) > 0, ("launch",)),
        ("horn", ("horn",), "Horn. Mandatory", lambda w: w.ride and w.ride.speed > 6, ("horn",)),
        ("ramp", (), "A ramp. You know what to do", lambda w: w.ride and _ramp_ahead(w.ride), ()),
        ("brake", ("dodge",), "Handbrake", lambda w: w.ride and w.ride.speed > 11, ("dodge",)),
        ("bail", ("use",), "Roll out. It will manage without you", lambda w: w.ride and w.ride.speed > 9, ("use",)),
    )

    def __init__(self):
        self.left = {name: self.READ for name, *_ in self.LIST}
        self.now = None
        self.walked = 0.0

    def update(self, w, actions, dt: float) -> None:
        if w.you.state == "free" and actions.axis() != (0, 0):
            self.walked += dt
            if self.walked > 1.2:
                self.left["walk"] = 0.0
        for name, _, _, _, done in self.LIST:
            if done and actions.hit(*done) and (name != "bail" or w.ride):
                if self.now == name or name in ("slap", "style", "launch"):
                    self.left[name] = 0.0
        if "style" in actions.pressed:
            w.asked_for_mass = False
        if self.now and self.left[self.now] > 0 and self._helps(self.now, w):
            self.left[self.now] -= dt
            return
        self.now = next((n for n, *_ in self.LIST if self.left[n] > 0 and self._helps(n, w)), None)

    def _helps(self, name, w) -> bool:
        return bool(next(test for n, _, _, test, _ in self.LIST if n == name)(w))


def _jeep_near(w, reach) -> bool:
    return not w.ride and any(w.gang.crewed(v) and v.gap(w.you.x, w.you.y) < reach for v in w.vehicles)


def _folk_near(w, reach) -> int:
    return 0 if w.ride else sum(e.calm and math.dist((e.x, e.y), (w.you.x, w.you.y)) < reach for e in w.extras)


def _ramp_ahead(v) -> bool:
    for r in layout.RAMPS:
        a, d = math.atan2(r.y - v.y, r.x - v.x), math.dist((r.x, r.y), (v.x, v.y))
        if d < 26 and abs(space.wrap(a - v.heading)) < 0.7 and abs(space.wrap(math.radians(r.heading) - a)) < 1.2:
            return True
    return False


# -- drawing ------------------------------------------------------------------
def draw(screen, w, goal, target, done: int, coach: Coach, place, roam: float) -> None:
    """goal is a Goal or None; done counts jeeps flattened for it; roam is seconds of free roam so far."""
    t = w.fx.time
    _objective(screen, goal, done, roam)
    if target:
        _way(screen, w, target, place, t, goal.kind == "wreck")
    _map(screen, w, target, t)
    ui.bar(screen, (118, 612, 236, 12), w.hero.health / 100, ui.RED if w.hero.health > 30 or t % 0.5 < 0.25 else ui.CREAM)
    pulse = int(t * 17) % 12                          # twelve steps, so the meter's lettering stays cached
    ui.mass_meter(screen, w.hero.mass, pulse / 12 * math.tau / 9, prompt="")
    _prompts(screen, w, coach)


def _objective(screen, goal, done, roam) -> None:
    if goal is None and roam > 9:
        return
    text = goal.text if goal else script.ROAM
    img = ui.label(text, "bold", 23, ui.CREAM)
    extra = 34 * goal.count + 10 if goal and goal.count else 0
    screen.blit(ui.swash((img.get_width() + extra + 80, 60), ui.INK, 215, 0), (14, 14))
    screen.blit(img, (48, 30))
    for i in range(goal.count if goal else 0):
        x, y = 48 + img.get_width() + 22 + 34 * i, 45
        flat = i < done
        pygame.draw.rect(screen, ui.GOLD if flat else ui.DIM, (x - 11, y - (2 if flat else 6), 24, 7 if flat else 12), border_radius=3)
        if flat:
            pygame.draw.line(screen, ui.RED, (x - 12, y - 10), (x + 13, y + 10), 4)
            pygame.draw.line(screen, ui.RED, (x + 13, y - 10), (x - 12, y + 10), 4)
        else:
            pygame.draw.circle(screen, ui.DIM, (x - 5, y + 7), 4)
            pygame.draw.circle(screen, ui.DIM, (x + 7, y + 7), 4)


@functools.lru_cache(maxsize=72)
def _arrow(step: int, color) -> pygame.Surface:
    """A brushed arrow pointing `step` * 5 degrees round from the right."""
    big = pygame.Surface((220, 220), pygame.SRCALPHA)
    shape = [(196, 110), (104, 40), (120, 88), (28, 78), (22, 104), (26, 138), (120, 134), (106, 182)]
    pygame.draw.polygon(big, ui.INK, [(110 + (x - 110) * 1.16, 110 + (y - 110) * 1.2) for x, y in shape])
    pygame.draw.polygon(big, color, shape)
    light = tuple(min(255, int(c * 1.18) + 14) for c in color)
    pygame.draw.polygon(big, light, [(186, 106), (108, 50), (124, 92), (40, 86), (36, 98), (128, 104)])
    return pygame.transform.rotozoom(big, -step * 5, 0.3)


def _way(screen, w, target, place, t, hunting) -> None:
    """An arrow over the target, or on the edge of the screen towards it, with the distance."""
    sx, sy = place(*target, 2.6)
    metres = math.dist(target, (w.you.x, w.you.y))
    color = ui.RED if hunting else ui.GOLD
    if 60 < sx < SIZE[0] - 60 and 90 < sy < SIZE[1] - 70:
        if metres < 4:
            return
        img = _arrow(18, color)
        r = img.get_rect(center=(sx, sy - 26 + 7 * math.sin(t * 5)))
        words = r.centerx, r.top - 12
    else:
        px, py = place(w.you.x, w.you.y, 1.0)
        a = math.atan2(sy - py, sx - px)
        c, s = math.cos(a), math.sin(a)
        k = min((SIZE[0] / 2 - 96) / max(1e-6, abs(c)), (SIZE[1] / 2 - 92) / max(1e-6, abs(s)))
        k += 5 * math.sin(t * 6)
        img = _arrow(round(math.degrees(a) / 5) % 72, color)
        cx, cy = SIZE[0] / 2 + c * k, SIZE[1] / 2 + s * k
        if cx > MAP_AT[0] - 40 and cy < MAP_AT[1] + MAP[1] + 40:                # keep off the map
            cx, cy = (MAP_AT[0] - 52, cy) if abs(s) > abs(c) else (cx, MAP_AT[1] + MAP[1] + 62)
        if cx < 480:                                                             # nor on the meters
            cy = min(cy, 540)
        r = img.get_rect(center=(cx, cy))
        words = r.centerx - c * 44, r.centery - s * 40
    screen.blit(img, r)
    tag = ui.label(f"{metres:.0f} m", "caps", 20, ui.CREAM, ui.INK)
    screen.blit(tag, tag.get_rect(center=words))


@functools.lru_cache(maxsize=1)
def _small_map() -> pygame.Surface:
    """The painting, small, in a rough painted frame."""
    w, h = MAP
    out = pygame.Surface((w + 24, h + 24), pygame.SRCALPHA)
    out.blit(ui.swash((w + 24, h + 24), ui.INK, 255, 1), (0, 0))
    pygame.draw.rect(out, ui.INK, (7, 7, w + 10, h + 10), border_radius=5)
    img = pygame.transform.smoothscale(occluders.ground(), MAP)
    img.fill((206, 200, 214), special_flags=pygame.BLEND_RGB_MULT)
    out.blit(img, (12, 12))
    return out


def _map(screen, w, target, t) -> None:
    x0, y0 = MAP_AT
    screen.blit(_small_map(), (x0 - 12, y0 - 12))

    def spot(x, y):
        px, py = iso.project(x, y)
        return (x0 + max(3, min(MAP[0] - 3, px * MAP[0] / iso.PICTURE[0])), y0 + max(3, min(MAP[1] - 3, py * MAP[1] / iso.PICTURE[1])))

    def dot(p, color, r):
        pygame.draw.circle(screen, ui.INK, p, r + 2)
        pygame.draw.circle(screen, color, p, r)

    for cow in layout.COWS:
        dot(spot(*cow), ui.CREAM, 2)
    for v in w.vehicles:
        if w.gang.crewed(v):
            dot(spot(v.x, v.y), ui.RED, 3 + (t % 0.6 < 0.3))
    if target:
        dot(spot(*target), ui.GOLD, 4 + (t % 0.8 < 0.4))
    x, y = spot(w.you.x, w.you.y)
    a = math.atan2(*reversed(_screen_way(w.you.heading)))
    pts = [(x + math.cos(a + k) * r, y + math.sin(a + k) * r) for k, r in ((0, 9), (2.5, 7), (math.pi, 3), (-2.5, 7))]
    pygame.draw.polygon(screen, ui.INK, [(x + (px - x) * 1.5, y + (py - y) * 1.5) for px, py in pts])
    pygame.draw.polygon(screen, (90, 230, 220), pts)


def _screen_way(heading) -> tuple:
    c, s = math.cos(heading), math.sin(heading)
    return c - s, (c + s) / 2


def _prompts(screen, w, coach) -> None:
    y = 664
    if coach.now:
        _, keys, words, _, _ = next(h for h in coach.LIST if h[0] == coach.now)
        _hint(screen, keys, words, (700, y))
        y -= 54
    if not w.ride and w.you.state == "free":
        v = velu.boardable(w)
        if v:
            ui.key(screen, "use", f"Borrow {NAMES[v.kind]}", (700, y))


def _hint(screen, keys, words, center) -> None:
    if len(keys) == 1:
        ui.key(screen, keys[0], words, center, 22)
        return
    text = ui.label(words, "body", 22, ui.CREAM, ui.INK)
    caps = [ui.label(LABEL[k], "caps", 22, ui.INK) for k in keys]
    wide = 40 * len(caps) + text.get_width() + 8
    x, y = int(center[0] - wide / 2), int(center[1] - 17)
    screen.blit(ui.swash((wide + 70, 64), ui.INK, 190, len(words)), (x - 35, y - 15))
    for cap in caps:
        pygame.draw.rect(screen, (120, 104, 84), (x, y + 3, 34, 34), border_radius=6)
        pygame.draw.rect(screen, ui.CREAM, (x, y, 34, 34), border_radius=6)
        screen.blit(cap, cap.get_rect(center=(x + 17, y + 17)))
        x += 40
    screen.blit(text, (x + 8, y + (34 - text.get_height()) // 2))
