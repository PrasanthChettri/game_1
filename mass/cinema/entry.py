"""The hero's entry: the bazaar, the wind, one body part at a time, and one slap."""
from __future__ import annotations

import functools
import math
import random
from typing import NamedTuple

import pygame

from mass import assets, audio, script, ui
from mass.cinema import parts
from mass.fx import Fx, letterbox, punch_in, veil
from mass.scene import SIZE, Scene

BAR = 74                               # height of the cinema bars; subtitles sit in the lower one
PLACE = 190                            # how far it has panned while the place card is up
VIEW = 400                             # where the camera settles on the bazaar painting
VELU = (872, 624)                      # feet, in painting pixels
FOES = (                               # sheet, feet, where he crosses the rooftops, where in the sky he ends up
    ("husk_brawl", (1028, 630), 420, (690, 150)),
    ("tank_brawl", (1322, 612), 610, (930, 96)),
    ("husk_brawl", (1476, 628), 300, (1120, 206)),
)
WHO = {"husk": 0, "husk2": 2}
HIT = 0.5                              # seconds the slap hangs in the air
SPLIT = 0.16                           # between one man taking off and the next
LOOK_UP = 0.62                         # from the first man taking off to the camera whipping up after them
WHIP = 0.2
FLIGHT = 1.35                          # from the rooftops to a star in the sky


class Beat(NamedTuple):
    kind: str                          # place, say, wind, reveal, face, street, slap, after
    seconds: float
    i: int = 0


def _read(words: str) -> float:
    return 1.0 + len(words) / 26


BEATS = (
    Beat("place", 3.5),
    *(Beat("say", _read(words) + (0.7 if len(words) < 25 else 0), i) for i, (_, words) in enumerate(script.ENTRY_BEFORE)),
    Beat("wind", 2.7, 0), Beat("wind", 3.5, 1),
    *(Beat("reveal", s, i) for i, s in enumerate((1.7, 1.25, 0.95, 0.65))),
    Beat("face", 5.4, len(script.ENTRY_REVEAL) - 1),
    Beat("street", math.inf), Beat("slap", 4.0), Beat("after", 4.4),
)


class Entry(Scene):
    def __init__(self, then):
        self.then = then
        self.at, self.t = 0, 0.0        # the beat, and seconds into it
        self.now = 0.0                  # slowed-down seconds, for everything on the street
        self.fx, self.hold = Fx(3), parts.Hold()
        self.fruit = []                 # [x, height, depth, speed across, speed up, anim, turn] of what has left the cart
        self.rng = r = random.Random(8)
        self.papers = [[r.uniform(0, 1500), r.uniform(60, 640), r.uniform(0.5, 1.5), r.uniform(0, 7), r.uniform(3, 9),
                        r.choice(((236, 220, 180), (222, 190, 130), (226, 150, 130), (120, 150, 90), (240, 232, 210))),
                        r.uniform(6, 16)] for _ in range(34)]
        self.dust = [[r.uniform(-300, 1500), r.uniform(330, 600), r.uniform(0.6, 1.4), r.randrange(3)] for _ in range(9)]

    @property
    def beat(self) -> Beat:
        return BEATS[self.at]

    def enter(self):
        self._music()

    def _music(self) -> None:
        kind = self.beat.kind
        if kind in ("place", "say"):
            audio.music("street")
        elif kind == "face":
            audio.music("title", 60)
        elif kind in ("wind", "reveal", "slap"):
            audio.music(None, 900 if kind == "wind" else 80)

    # -- every tick --------------------------------------------------------------
    def update(self, actions, dt):
        if self.hold.update(actions, dt):
            return self._leave()
        beat, before = self.beat, self.t
        if before == 0.0:
            self._music()
        self.t += dt
        pace = self._pace()
        self.now += dt * pace
        self.fx.update(dt * pace, dt)
        self._blow(dt * pace)
        for when, happen in self._cues(beat):
            if before <= when < self.t:
                happen()
        slapped = beat.kind == "street" and actions.hit("light", "heavy", "launch")
        if self.t >= beat.seconds or slapped or actions.hit("confirm"):
            if self.at + 1 >= len(BEATS):
                return self._leave()
            self.at, self.t = self.at + 1, 0.0
        return None

    def _leave(self):
        audio.duck(1.0)
        return self.then()

    def _pace(self) -> float:
        """How fast time runs on the street."""
        kind, i = self.beat.kind, self.beat.i
        if kind == "wind":
            return 1.0 if i == 0 else 1 - 0.82 * parts.clamp(self.t / 0.9)
        if kind == "street":
            return 0.22
        if kind == "slap":
            start = self._contact()
            return 0.0 if start <= self.t < start + HIT else 1.0
        return 1.0

    def _wind(self) -> float:
        kind, i = self.beat.kind, self.beat.i
        if kind == "wind":
            return parts.clamp(self.t / 2.4) if i == 0 else 1.0
        return {"place": 0.02, "say": 0.02, "after": max(0.05, 1 - self.t)}.get(kind, 1.0)

    @staticmethod
    def _contact() -> float:
        return assets.sheet("velu_brawl").contact("light1")

    def _crossing(self, i) -> float:
        """When, in the slap, man i comes up over the rooftops."""
        return self._contact() + HIT + LOOK_UP + WHIP * 0.5 + 0.22 * i

    def _blow(self, dt) -> None:
        w = self._wind()
        for p in self.papers:
            p[0] += dt * (18 + 900 * w * w) * p[2]
            p[1] += dt * (10 + 120 * w * math.sin(self.now * 3 * p[2] + p[3]))
            p[3] += dt * p[4] * (0.3 + w)
            if p[0] > SIZE[0] + 60:
                p[0] = -60.0
            p[1] = 60 + (p[1] - 60) % 580
        for f in self.fruit:
            f[0], f[1], f[4] = f[0] + f[3] * dt, f[1] + f[4] * dt, f[4] - 1000 * dt
            f[6] += dt * min(1.0, abs(f[3]) / 60)
            if f[1] < 0:
                f[1], f[4] = 0.0, -0.35 * f[4] if f[4] < -90 else 0.0
                f[3] = f[3] * 0.6 + 45 * w
        for d in self.dust:
            d[0] += dt * 1300 * w * d[2]
            if d[0] > SIZE[0] + 100:
                d[0] = -620.0

    def _cues(self, beat):
        """(seconds, what happens) for this beat."""
        fx, play, kind = self.fx, audio.play, beat.kind
        if kind == "place":
            return ((0.7, lambda: (play("dhan", 0.7), fx.shake(5, 0.25))), (1.5, lambda: self._whack(1)),
                    (2.7, lambda: self._whack(1)))
        if kind == "say" and beat.i == 2:
            return ((0.55, lambda: self._whack(0)),)
        if kind == "wind":
            return ((0.0, lambda: play("wind", 0.6 + 0.4 * beat.i)),)
        if kind == "reveal":
            return ((0.0, self._stab), (0.0, lambda: play("whoosh", 0.8)))
        if kind == "face":
            words = len(self._credits())
            return ((0.0, self._stab), (0.0, lambda: fx.streaks(0.9)),
                    (0.95, lambda: (play("thud"), fx.shake(5, 0.2))),
                    (1.45, lambda: (play("boom"), play("dhan"), fx.shake(18, 0.5), fx.flash(seconds=0.35, strength=240))),
                    (1.9, lambda: (play("cheer"), fx.confetti(90))), (2.5, lambda: play("whistle")),
                    *((2.15 + 0.2 * k, lambda: play("blip", 0.6)) for k in range(words)),
                    (3.0, lambda: fx.confetti(80)), (3.6, lambda: play("whistle", 0.8)), (4.0, lambda: fx.confetti(60)))
        if kind == "street":
            return ((0.0, lambda: fx.flash(seconds=0.25)), (0.05, lambda: play("wind", 0.7)))
        if kind == "slap":
            hit = self._contact()
            go = [(hit + HIT + SPLIT * i, lambda i=i: (play("launch"), self._dust_at(i))) for i in range(3)]
            shine = [(self._crossing(i) + FLIGHT, lambda i=i: play("glass", 0.35 + 0.1 * i)) for i in range(3)]
            return ((0.0, lambda: play("whoosh")), (hit, self._slap), (hit + HIT + LOOK_UP, lambda: play("whoosh")), *go, *shine)
        if kind == "after":
            return ((0.0, lambda: play("style", 0.8)), (3.1, lambda: play("coconut")), (3.42, lambda: play("coconut", 0.4)))
        return ()

    def _stab(self) -> None:
        audio.play("dhan")
        self.fx.flash(seconds=0.16, strength=235)
        self.fx.shake(14, 0.28)

    def _whack(self, who) -> None:
        """Somebody hits the cart. Fruit is upset."""
        audio.play("crash", 0.5)
        self.fx.shake(4, 0.2)
        r = self.rng
        for _ in range(6):
            self.fruit.append([r.uniform(1090, 1290), 170.0, r.uniform(590, 634), r.uniform(-150, 150), r.uniform(220, 420),
                               r.choice(("mango", "mango", "banana")), r.uniform(0, 1)])

    def _slap(self) -> None:
        audio.play("slap")
        audio.play("heavy")
        self.fx.flash(seconds=0.2, strength=255)
        self.fx.shake(20, 0.45)
        self.fx.slam(script.NOISE[0], screen=(650, 210), size=120, life=1.1, tilt=6)

    def _dust_at(self, i) -> None:
        x, y = FOES[i][1]
        self.fx.puff(x, y, 0, 6, spread=50, scale=1.5)
        self.fx.shake(9, 0.25)

    # -- the picture ----------------------------------------------------------------
    def draw(self, screen):
        kind = self.beat.kind
        if kind in ("reveal", "face"):
            self._draw_reveal(screen)
        else:
            up = parts.clamp((self.t - self._contact() - HIT - LOOK_UP) / WHIP) if kind == "slap" else 0.0
            if up < 1:
                self._draw_street(screen)
            if up > 0:
                self._draw_sky(screen, up)
        self.fx.draw_screen(screen)
        if self.hold.share > 0:
            parts.cap(screen, "confirm", (SIZE[0] - 70, 36), 16, self.hold.share)

    def _camera(self) -> float:
        if self.beat.kind == "place":
            s = parts.clamp(self.t / self.beat.seconds)
            return PLACE * s * s * (3 - 2 * s)
        if self.beat.kind == "say" and self.beat.i == 0:
            return PLACE + (VIEW - PLACE) * parts.ease(self.t / 1.5)
        return VIEW

    def _draw_street(self, screen):
        beat, t = self.beat, self.t
        kind = beat.kind
        ox, oy = self.fx.offset
        cam = self._camera() - ox
        screen.fill((20, 14, 28))
        screen.blit(assets.painting("bazaar"), (-cam, oy))
        wind = self._wind()
        if kind in ("wind", "street", "slap"):
            glow = _glow(8 if kind != "wind" else int(8 * parts.clamp((beat.i + t / beat.seconds) / 2)))
            screen.blit(glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        self._draw_dust(screen, wind, 0)

        def place(x, y, z):
            return x - cam, y - z + oy
        for x, high, depth, _, _, anim, turn in self.fruit:
            if high < 40:
                screen.blit(_shadow(30), (x - cam - 15, depth + oy - 13))
            img = _fruit(anim, assets.sheet("props").index(anim, turn))
            screen.blit(img, (x - cam - img.get_width() / 2, depth - high - img.get_height() + oy))
        cast = [(FOES[i][1][1], i) for i in range(3)] if kind != "after" else []
        if kind in ("street", "slap", "after"):
            cast.append((VELU[1], "velu"))
        for _, who in sorted(cast, key=lambda c: c[0]):
            self._draw_velu(screen, cam, oy) if who == "velu" else self._draw_foe(screen, who, cam, oy)
        self._draw_papers(screen, wind)
        self._draw_dust(screen, wind, 1)
        self.fx.draw_world(screen, place)
        if kind == "slap":
            for i in range(3):                           # they leave in front of the noise they made
                self._draw_leaving(screen, i, t - self._contact() - HIT - SPLIT * i, cam, oy)
            start = self._contact()
            if start <= t < start + HIT:
                punch_in(screen, (VELU[0] + 70 - VIEW, 400), 1.34 - 0.10 * (t - start) / HIT)
        if kind == "after":
            self._draw_shell(screen, oy)
        bars = {"place": parts.ease(t / 0.8), "street": 1 - parts.ease(t / 0.4), "slap": 0.0, "after": parts.ease(t / 0.5)}
        letterbox(screen, bars.get(kind, 1.0), BAR)
        if kind == "place":
            self._draw_card(screen)
        elif kind == "say":
            self._subtitle(screen, *script.ENTRY_BEFORE[beat.i])
        elif kind == "wind":
            who, words = script.ENTRY_WIND[beat.i]
            if beat.i:                                    # even the subtitles have slowed down
                spread = words.split()
                words = " ".join(spread[:1 + int(t / 0.36)])
            self._subtitle(screen, who, words, full=script.ENTRY_WIND[beat.i][1])
        elif kind == "street":
            ui.key(screen, "light", script.ENTRY_PROMPT, (470, 214 + round(5 * math.sin(t * 6))), 30, "bold")
        elif kind == "after":
            if t > 1.1:
                self._subtitle(screen, *script.ENTRY_AFTER)
            veil(screen, (0, 0, 0), int(255 * parts.clamp((t - beat.seconds + 0.45) / 0.4)))
        if kind == "place":
            veil(screen, (0, 0, 0), int(255 * (1 - parts.clamp(t / 0.6))))

    def _draw_foe(self, screen, i, cam, oy):
        sheet_name, (x, y), *_ = FOES[i]
        sheet, beat, t = assets.sheet(sheet_name), self.beat, self.t
        anim, clock, left = "idle", self.now + i * 0.37, x > 1150
        speaker = {"say": script.ENTRY_BEFORE, "wind": script.ENTRY_WIND}.get(beat.kind)
        if speaker and WHO.get(speaker[beat.i][0]) == i:
            anim = "taunt" if beat.kind == "say" else "idle"
        if beat.kind == "place" and i == 1 and t > 1.0:
            anim, clock = "attack", (t - 1.5 + sheet.contact("attack")) % 1.2
        if beat.kind == "say" and beat.i == 2 and i == 0:
            start = 0.55 - sheet.contact("attack")
            if t > start:
                anim, clock = "attack", t - start
        if beat.kind == "wind":
            left = True                                  # they have all turned to look
        shiver = 0
        if beat.kind in ("street", "slap"):
            left, shiver = True, round(1.6 * math.sin(t * 60 + i * 2))
        if beat.kind == "slap":
            since = t - self._contact()
            if since >= 0 and i == 0 or since >= HIT:
                anim, clock = "hurt", 0.08
            if since >= HIT + SPLIT * i:
                return
        screen.blit(_shadow(150 if i == 1 else 110), (x - cam - (75 if i == 1 else 55), y + oy - 13))
        img, off = sheet.frame(anim, clock, flip=left)
        screen.blit(img, (x - cam + off[0] + shiver, y + oy + off[1]))

    @staticmethod
    def _draw_leaving(screen, i, gone, cam, oy):
        if gone >= 0:
            name, (x, y), *_ = FOES[i]
            img, off = assets.sheet(name).frame("tumble", gone * 1.3)
            screen.blit(img, (x - cam + 190 * gone + off[0], y + oy - 1500 * gone + off[1]))

    def _draw_sky(self, screen, up):
        """The camera has whipped up after them: over the rooftops they go, each ending as a star."""
        if up < 1:                                       # mid-whip: the street drops away and the sky falls in
            screen.blit(screen.copy(), (0, int(SIZE[1] * up)))
        ox, oy = self.fx.offset
        drop = int(SIZE[1] * (up - 1))
        screen.blit(_sky(), (ox, drop + oy))
        for i in range(3):
            s = (self.t - self._crossing(i)) / FLIGHT
            if s >= 1:
                _twinkle(screen, FOES[i][3], (s - 1) * FLIGHT / 0.5)
            elif s > 0:
                self._draw_flight(screen, i, s)
        screen.blit(_rooftops(), (ox, drop + oy + SIZE[1] - _rooftops().get_height()))
        if up < 1:
            r = random.Random(int(self.t * 60))
            for _ in range(26):
                x, y = r.randrange(SIZE[0]), r.randrange(-300, SIZE[1])
                pygame.draw.line(screen, (250, 224, 176), (x, y), (x, y + r.randint(140, 460)), r.randint(1, 4))

    def _draw_flight(self, screen, i, s):
        name, _, start, sky = FOES[i]
        e = 1 - (1 - s) ** 1.8
        a, b, c = (1 - e) ** 2, 2 * e * (1 - e), e * e
        x = a * start + b * (start + (sky[0] - start) * 0.45) + c * sky[0]
        y = a * 860 - b * 190 + c * sky[1]
        size = max(0.035, 0.9 * (1 - e) ** 1.15)
        img, _ = assets.sheet(name).frame("tumble", self.t * 1.3 + i * 0.2)
        w, h = max(2, int(img.get_width() * size)), max(2, int(img.get_height() * size))
        screen.blit(pygame.transform.smoothscale(img, (w, h)), (x - w / 2, y - h / 2))

    def _draw_velu(self, screen, cam, oy):
        sheet, t, kind = assets.sheet("velu_brawl"), self.t, self.beat.kind
        anim, clock = "idle", t
        if kind == "slap":
            hit = self._contact()
            clock = t if t < hit else hit + 0.01 if t < hit + HIT else t - HIT
            anim = "light1"
            if sheet.done(anim, clock):
                anim = "idle"
        elif kind == "after" and t > 0.25:
            anim, clock = "style", t - 0.25
        x, y = VELU
        screen.blit(_shadow(120), (x - cam - 60, y + oy - 13))
        img, off = sheet.frame(anim, clock)
        screen.blit(img, (x - cam + off[0], y + oy + off[1]))

    def _draw_shell(self, screen, oy):
        """One helmet comes back."""
        t = self.t - 3.1
        if t < -0.7:
            return
        x, floor = VELU[0] - VIEW + 215, 632
        if t < 0:
            y = floor - 14 - 760 * (1 - ((t + 0.7) / 0.7) ** 2)
        else:
            y = floor - 14 - 60 * max(0.0, math.sin(min(t, 0.32) / 0.32 * math.pi)) - 10 * max(0.0, math.sin(parts.clamp((t - 0.32) / 0.16) * math.pi))
        img, off = assets.sheet("brawl_props").frame("shell", min(t, 0.5) + 0.7)
        screen.blit(_shadow(60), (x - 30, floor - 8 + oy))
        screen.blit(img, (x + off[0] + 24 * parts.clamp(t / 0.5), y + off[1] + oy))

    def _draw_papers(self, screen, wind):
        if wind < 0.04:
            return
        many = int(len(self.papers) * parts.clamp(wind * 1.4))
        for x, y, near, a, _, color, s in self.papers[:many]:
            s *= near
            c, d, flat = math.cos(a) * s, math.sin(a) * s, 0.35 + 0.65 * abs(math.sin(a * 0.7))
            quad = ((x + c, y + d * flat), (x - d * 0.75, y + c * 0.75 * flat), (x - c, y - d * flat), (x + d * 0.75, y - c * 0.75 * flat))
            pygame.draw.polygon(screen, tuple(int(v * (0.62 + 0.38 * flat)) for v in color), quad)

    def _draw_dust(self, screen, wind, layer):
        if wind < 0.1:
            return
        for i, (x, y, near, kind) in enumerate(self.dust):
            if i % 2 == layer:
                img = _gust(kind)
                img.set_alpha(int(150 * parts.clamp(wind)))
                screen.blit(img, (x, y))

    def _draw_card(self, screen):
        t = self.t - 0.7
        if t < 0:
            return
        name, caption = script.ENTRY_CARD
        parts.slam(screen, parts.headline(name, 86, depth=8), (376, 500), t)
        if t > 0.9:
            text = ui.label(caption, "italic", 25, ui.CREAM)
            back = ui.swash((text.get_width() + 90, 56), ui.INK, 230, 1)
            shown = int(back.get_width() * parts.ease((t - 0.9) / 0.4))
            screen.blit(back, (72, 556), (0, 0, shown, 56))
            screen.blit(text, (110, 568), (0, 0, max(0, shown - 38), 60))

    def _subtitle(self, screen, who, words, full=None):
        speaker = script.WHO[who]
        name = ui.label(speaker.name, "caps", 17, speaker.color)
        text = ui.label(words, "body", 27, ui.CREAM)
        wide = ui.font("body", 27).size(full or words)[0]
        screen.blit(name, name.get_rect(midtop=(SIZE[0] // 2, SIZE[1] - BAR + 9)))
        screen.blit(text, ((SIZE[0] - wide) // 2, SIZE[1] - BAR + 30))

    # -- one body part at a time ----------------------------------------------------------
    def _draw_reveal(self, screen):
        beat, t = self.beat, self.t
        name, caption = script.ENTRY_REVEAL[beat.i]
        focus = {"reveal_foot": (0.5, 0.62), "reveal_hand": (0.5, 0.5), "reveal_hair": (0.5, 0.42)}.get(name, (0.42, 0.42))
        again = any(n == name for n, _ in script.ENTRY_REVEAL[:beat.i])
        close = 1.45 if again else 1.05
        frozen = min(t, 1.45) if beat.kind == "face" else t
        zoom = close + 0.75 * (1 - parts.ease(frozen / 0.2)) + 0.07 * frozen
        parts.fill_with(screen, assets.painting(name), zoom, focus, self.fx.offset)
        if beat.kind == "face":                          # too big for the cinema bars
            self._draw_name(screen)
            return
        letterbox(screen, 1.0, BAR)
        if t > min(0.45, beat.seconds * 0.4):
            text = ui.label(caption, "caps", 30, ui.CREAM)
            screen.blit(text, text.get_rect(center=(SIZE[0] // 2, SIZE[1] - BAR // 2)))

    @staticmethod
    def _credits():
        return script.ENTRY_CREDIT[2].split()

    def _draw_name(self, screen):
        t = self.t
        x = 946
        star, name, _ = script.ENTRY_CREDIT
        parts.slam(screen, parts.headline(star, 58, ui.CREAM, (240, 190, 120), 5), (x, 156), t - 0.95)
        parts.slam(screen, parts.headline(name, 230, ui.GOLD, ui.RED, 14), (x, 304), t - 1.45)
        words = self._credits()
        f = ui.font("bold", 27)
        gap = f.size(" ")[0] + 4
        wide = sum(f.size(w)[0] for w in words) + gap * (len(words) - 1)
        left = x - wide / 2
        if t > 2.05:
            screen.blit(ui.swash((wide + 100, 58), ui.INK, 225, 2), (left - 50, 434))
        for k, w in enumerate(words):
            if t > 2.15 + 0.2 * k:
                screen.blit(ui.label(w, "bold", 27, ui.GOLD if w == name else ui.CREAM), (left, 445))
            left += f.size(w)[0] + gap
        parts.audience(screen, t, (t - 1.7) / 0.5)


# -- small painted things ------------------------------------------------------------------
@functools.lru_cache(maxsize=8)
def _shadow(width: int) -> pygame.Surface:
    small = pygame.Surface((width * 2, 52), pygame.SRCALPHA)
    for k in range(6):
        inset = k * width // 10
        pygame.draw.ellipse(small, (34, 16, 48, 30 + 26 * k), (inset, k * 3, width * 2 - 2 * inset, 52 - 6 * k))
    return pygame.transform.smoothscale(small, (width, 26))


@functools.lru_cache(maxsize=16)
def _fruit(anim: str, index: int) -> pygame.Surface:
    """The city's fruit, nearer."""
    sheet = assets.sheet("props")
    img, _ = sheet.frame(anim, (index + 0.5) / sheet.spec.anims[anim].fps)
    return pygame.transform.smoothscale_by(img, 1.9) if sheet.baked else pygame.transform.smoothscale(img, (28, 28))


@functools.lru_cache(maxsize=9)
def _glow(step: int) -> pygame.Surface:
    """Light pouring in from the left, where he is coming from."""
    small = pygame.Surface((32, 18))
    for y in range(18):
        for x in range(32):
            d = parts.clamp(1 - math.hypot(x / 30, (y - 9) / 17)) ** 1.6 * step / 8
            small.set_at((x, y), (int(84 * d), int(50 * d), int(16 * d)))
    return pygame.transform.smoothscale(small, SIZE)


@functools.lru_cache(maxsize=3)
def _gust(kind: int) -> pygame.Surface:
    """Dust drawn out by the wind, as one dry brush stroke."""
    return ui.swash((520 + 90 * kind, 34 + 26 * kind), ((236, 204, 150), (222, 178, 128), (244, 224, 184))[kind], 62, kind).copy()


@functools.lru_cache(maxsize=1)
def _sky() -> pygame.Surface:
    """Golden hour, all the way up, in broad strokes."""
    r = random.Random(21)
    img = pygame.Surface(SIZE)
    bands = ((0.0, (46, 96, 118)), (0.3, (98, 138, 136)), (0.52, (214, 158, 118)), (0.74, (246, 184, 92)), (1.0, (252, 214, 132)))

    def tone(v):
        for (v0, c0), (v1, c1) in zip(bands, bands[1:]):
            if v <= v1:
                k = (v - v0) / (v1 - v0)
                return [a + (b - a) * k for a, b in zip(c0, c1)]
        return bands[-1][1]
    for y in range(SIZE[1]):
        img.fill(tone(y / SIZE[1]), (0, y, SIZE[0], 1))

    def stroke(x, y, long, wide, color, lean=0.0):
        pts = [(x + u * long, y + v * wide + u * long * lean) for u, v in ((0, 0), (0.12, -0.8), (0.7, -1), (1, -0.1), (0.8, 0.8), (0.1, 0.9))]
        pygame.draw.polygon(img, [max(0, min(255, c)) for c in color], pts)
    for _ in range(4600):
        x, y = r.uniform(-160, SIZE[0]), r.uniform(-10, SIZE[1] + 10)
        lift = r.uniform(-13, 13)
        base = tone(max(0, min(1, y / SIZE[1] + r.uniform(-0.04, 0.04))))
        stroke(x, y, r.uniform(70, 250), r.uniform(2, 8), [c + lift + r.uniform(-7, 7) for c in base], r.uniform(-0.07, 0.07))
    for cx, cy, wide in ((210, 200, 300), (900, 340, 400), (1160, 128, 230), (520, 88, 170)):      # clouds, lit from below
        puffs = [(cx + wide * u, cy - 0.12 * wide * math.cos(u * 3) * q, wide * q * 0.2)
                 for u, q in ((r.uniform(-0.45, 0.45), r.uniform(0.35, 1)) for _ in range(9))]
        for _ in range(420):
            px, py, size = r.choice(puffs)
            a, d = r.random() * math.tau, r.random() ** 0.5 * size
            x, y = px + 1.5 * math.cos(a) * d, min(cy + 0.05 * wide, py + 0.7 * math.sin(a) * d)
            lit = parts.clamp((y - py) / size * 0.8 + 0.5)
            color = [a0 + (b0 - a0) * lit + r.uniform(-9, 9) for a0, b0 in zip((146, 122, 146), (255, 216, 156))]
            stroke(x - 20, y, r.uniform(22, 64), r.uniform(3, 8), color, r.uniform(-0.25, 0.25))
    return pygame.transform.smoothscale(pygame.transform.smoothscale(img, (960, 540)), SIZE)


@functools.lru_cache(maxsize=1)
def _rooftops() -> pygame.Surface:
    """What the town keeps on its roofs, against the light."""
    r, k = random.Random(5), 2
    w, h = SIZE[0], 250
    img = pygame.Surface((w * k, h * k), pygame.SRCALPHA)

    def box(color, x, y, bw, bh):
        pygame.draw.rect(img, color, (x * k, y * k, bw * k, bh * k))

    def line(color, a, b, wide=2):
        pygame.draw.line(img, color, (a[0] * k, a[1] * k), (b[0] * k, b[1] * k), wide * k)
    for low, rim, dark in ((96, (246, 176, 110), (150, 88, 104)), (160, (240, 140, 80), (62, 34, 70))):
        x = -30
        while x < w:
            bw, top = r.randint(110, 210), low + r.randint(-26, 30)
            box(rim, x, top - 3, bw, 4)
            box(dark, x, top, bw, h)
            box(rim, x - 5, top + 10, bw + 10, 3)
            box(dark, x - 5, top + 13, bw + 10, 5)
            what, m = r.randrange(5), x + bw * r.uniform(0.3, 0.6)
            if what == 0:                                    # a water tank on legs
                for leg in (-16, 14):
                    box(dark, m + leg, top - 22, 4, 24)
                pygame.draw.rect(img, dark, ((m - 24) * k, (top - 62) * k, 48 * k, 42 * k), border_radius=7 * k)
                box(dark, m - 9, top - 68, 18, 8)
                line(rim, (m - 23, top - 56), (m - 23, top - 26))
            elif what == 1:                                  # a dish
                line(dark, (m, top), (m, top - 30), 4)
                pygame.draw.circle(img, dark, (m * k, (top - 40) * k), 20 * k)
                pygame.draw.circle(img, rim, (m * k, (top - 40) * k), 20 * k, 2 * k, draw_top_left=True)
                line(dark, (m, top - 40), (m - 26, top - 58), 2)
            elif what == 2:                                  # washing
                for post in (-46, 46):
                    line(dark, (m + post, top), (m + post, top - 42), 3)
                line(dark, (m - 46, top - 40), (m + 46, top - 40), 1)
                for q in range(5):
                    tint = ((196, 84, 70), (222, 160, 80), (84, 122, 128), (178, 90, 120))[r.randrange(4)]
                    box(tint, m - 40 + 17 * q, top - 40, 13, r.randint(18, 30))
            elif what == 3:                                  # an aerial, with crows
                line(dark, (m, top), (m, top - 66), 3)
                for q in range(4):
                    line(dark, (m - 22 + 3 * q, top - 64 + 9 * q), (m + 22 - 3 * q, top - 64 + 9 * q), 2)
                for q in (-14, 8):
                    pygame.draw.ellipse(img, dark, ((m + q) * k, (top - 73) * k, 13 * k, 9 * k))
                    pygame.draw.circle(img, dark, ((m + q + 12) * k, (top - 73) * k), 4 * k)
            for _ in range(14):                              # loose brushwork on the walls
                c = r.uniform(-8, 12)
                y = r.uniform(top + 22, h)
                line([max(0, min(255, v + c)) for v in dark], (x + r.uniform(4, bw * 0.5), y), (x + r.uniform(bw * 0.5, bw - 4), y + r.uniform(-4, 4)), r.randint(2, 6))
            x += bw + r.choice((0, 0, 8, 22))
    return pygame.transform.smoothscale(img, (w, h))


def _twinkle(screen, at, t) -> None:
    if not 0 <= t < 1:
        return
    s = math.sin(math.pi * parts.clamp(t)) ** 0.6
    x, y = at
    for long, wide, color in ((44, 6, (255, 214, 120)), (30, 3.4, (255, 255, 246))):
        for turn in (0, math.pi / 4):
            k = s * (1 if turn == 0 else 0.45)
            pts = []
            for q in range(8):
                a = turn + t * 0.8 + q * math.pi / 4
                r = long * k if q % 2 == 0 else wide * k
                pts.append((x + math.cos(a) * r, y + math.sin(a) * r))
            pygame.draw.polygon(screen, color, pts)
