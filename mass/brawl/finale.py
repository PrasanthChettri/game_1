"""The end of the fight: the last blow again from three angles, then the roof, the light, and the landing."""
import functools
import random

import pygame

from mass import audio, fx, script, ui
from mass.brawl import stage
from mass.brawl.camera import magnify
from mass.brawl.picture import Actor
from mass.brawl.space import EDGE, GRAVITY, LENGTH, clamp, sign
from mass.scene import SIZE

KEEP = 0.62                          # game seconds of recording before the blow
AFTER = 0.30                         # and after it
SLOW = 0.55                          # replays run at this speed
UP, SILENCE, RAIN = 0.9, 1.5, 1.3    # seconds: leaving through the roof, nothing, coconuts


class Finale:
    """update() returns True when it is all over. draw() draws the whole screen, HUD excepted."""

    def __init__(self, sim, camera, juice):
        self.sim, self.camera, self.juice, self.fx = sim, camera, juice, juice.fx
        self.beat, self.t = "blow", 0.0
        self.tape, self.cut = [], 0          # (seconds from the blow, Picture, scroll)
        self.angle = 0
        self.blow = sim.last_blow
        self.rng = random.Random(5)
        self.rain, self.light = [], 0.0
        self.landed = False
        sim.clock.freeze(0.32)
        sim.clock.slow(0.22, 1.6, 0.3)
        self.boss, self.you = sim.boss, sim.you
        self.boss.vx, self.boss.vz = self.blow.way * 1.6, 3.0
        self.boss.anim, self.boss.t, self.boss.rate = "hurt", 0.12, 0.0

    def record(self, tape):
        """Take the scene's recording of the last moments before the blow."""
        self.tape = [(-KEEP + (i + 1) / 60, p, s) for i, (p, s) in enumerate(list(tape)[-round(KEEP * 60):])]
        short = KEEP - len(self.tape) / 60
        self.tape = [(t + short, p, s) for t, p, s in self.tape]

    def _go(self, beat):
        self.beat, self.t = beat, 0.0

    # -- time -----------------------------------------------------------------------
    def update(self, dt, game_dt, picture) -> bool:
        """dt real, game_dt after slow motion; picture is the live one."""
        self.t += dt
        return bool(getattr(self, "_" + self.beat)(dt, game_dt, picture))

    def _blow(self, dt, game_dt, picture):
        self._spin(game_dt)
        if game_dt > 0:
            last = self.tape[-1][0] if self.tape else 0.0
            self.tape.append((last + game_dt, picture, self.camera.scroll))
            if self.tape[-1][0] >= AFTER:
                self._cut_to(0)

    def _spin(self, dt):
        b = self.boss
        b.vz -= GRAVITY * dt * 0.3
        b.x = clamp(b.x + b.vx * dt, EDGE + 0.6, LENGTH - EDGE - 0.6)
        b.z += b.vz * dt
        b.spin -= self.blow.way * 0.9 * dt

    def _cut_to(self, angle):
        self.angle = angle
        self._go("replay")
        self.clock = self.tape[0][0]
        self.struck = False
        self.fx.flash((255, 250, 235), 0.12, 230)
        audio.play("dhan", 0.9)

    def _replay(self, dt, game_dt, picture):
        before, slow = self.clock, SLOW * (0.35 if -0.03 < self.clock < 0.10 else 1.0)
        self.clock += dt * slow
        if before < 0 <= self.clock and not self.struck:
            self.struck = True
            b = self.blow
            self.fx.sprite("hit", b.x - b.way * 0.3, b.y, 1.4, 2.0)
            self.fx.shake(14, 0.3)
            self.juice.noise(b.x - b.way * 0.9, b.y, 2.45, word=script.NOISE[self.angle], life=1.0)
            audio.play("heavy")
        if self.clock >= self.tape[-1][0] + 0.02:
            if self.angle + 1 < len(script.REPLAY):
                self._cut_to(self.angle + 1)
            else:
                self._leave()

    def _leave(self):
        """Up."""
        b = self.boss
        b.vz, b.vx = 15.0, 0.0
        self.sim.clock.slow(1.0, 0.0)
        self._go("up")
        self.fx.flash((255, 250, 235), 0.12, 230)
        self.fx.shake(14, 0.4)
        self.fx.streaks(0.6)
        self.fx.puff(b.x, b.y, 0.0, 9, spread=1.4, scale=1.4)
        audio.play("launch")
        self.fx.say(script.BARK["husk_flying"][2], b.mouth)

    def _up(self, dt, game_dt, picture):
        b = self.boss
        b.z += b.vz * dt
        b.spin -= self.blow.way * 1.9 * dt
        if b.z > 5.2 and not self.light:
            self.light = 0.01
            x = b.x
            self.fx.shake(24, 0.8)
            self.fx.flash((255, 226, 160), 0.35, 220)
            self.juice.noise(x, b.y, 3.1, word="PALAAR!", life=1.0)
            self.fx.bits(x, b.y, 4.4, 40, ((120, 84, 60), (176, 96, 58), (90, 70, 84)), 5, 2, size=9)
            for name in ("crash", "glass", "boom"):
                audio.play(name)
        if self.light:
            self.light = min(1.0, self.light + dt * 2.5)
        if self.t > UP:
            self._go("silence")
            stats = self.sim.hero.stats
            stats["launched"] += 1
            stats["highest"] = max(stats["highest"], 41.0)
            self.you.face = sign(b.x - self.you.x)
            self.you.enter("win", "style")
            audio.music(None, 300)

    def _silence(self, dt, game_dt, picture):
        """Nothing happens. He has time to fix his glasses."""
        self.light = 1.0
        self.boss.z = 60.0
        if self.t > SILENCE:
            self.you.enter("win", "win")
            self._go("coconuts")

    def _coconuts(self, dt, game_dt, picture):
        r = self.rng
        if r.random() < 0.35:
            x = self.boss.x + r.uniform(-2.8, 2.8)
            self.rain.append([clamp(x, 0.5, LENGTH - 0.5), r.uniform(0.0, 1.6), 6.2, r.uniform(-1, 1), -4.0, r.random(), 0])
        if self.t > RAIN:
            b = self.boss
            b.x = clamp(self.you.x + self.you.face * 2.5, EDGE + 1.2, LENGTH - EDGE - 1.2)
            b.y, b.z, b.vz, b.face = self.you.y - 0.25 if self.you.y > 0.5 else self.you.y + 0.25, 7.0, -9.0, -self.you.face
            b.spin, b.sheet = 0.0, "kesavan_rage_brawl"
            b.play("hurt", 0.0, fresh=True)
            self._go("landing")

    def _landing(self, dt, game_dt, picture):
        b = self.boss
        if not self.landed:
            b.vz -= 16 * dt
            b.z += b.vz * dt
            if b.z <= 0:
                b.z, self.landed = 0.0, True
                b.play("fall", 1.0, fresh=True)
                self._quake(b, 24, "boom")
                self.t = 0.0
            return
        flat = b.art.length("fall") * 0.8
        if b.t - dt < flat <= b.t:
            self._quake(b, 15, "thud")
            for c in self.rain:
                c[4], c[6] = 2.6, 0                                   # everything on the floor jumps
        if self.t > flat + 0.5:
            self.fx.say(script.BOSS_DOWN, b.mouth, 3.0)
            self._go("finish")

    def _quake(self, b, power, sound):
        self.fx.shake(power, 0.6)
        self.fx.puff(b.x, b.y, 0.0, 14, spread=2.0, scale=1.7)
        self.juice.scatter(b.x, b.y, 0.2, 6, ("half", "shell", "coconut"), 4, 6)
        audio.play(sound)

    def _finish(self, dt, game_dt, picture):
        if self.t - dt < 1.5 <= self.t:
            self.fx.confetti(140)
            self.fx.shake(10, 0.3)
            for name in ("dhan", "cheer", "whistle"):
                audio.play(name)
        if self.t - dt < 2.6 <= self.t:
            self.fx.confetti(90)
        return self.t > 5.2

    def tick(self, dt):
        """The falling coconuts, whichever beat it is."""
        for c in self.rain:
            c[4] -= 13 * dt
            c[2] += c[4] * dt
            c[0] = clamp(c[0] + c[3] * dt, 0.3, LENGTH - 0.3)
            c[5] += dt * min(1.0, abs(c[3]) + abs(c[4]) * 0.2)
            if c[2] < 0.15 and c[4] < 0:
                if c[6] < 2:
                    self.juice.sound("coconut", c[0], 0.5)
                c[2], c[4], c[3], c[6] = 0.15, (-c[4] * 0.38 if c[6] < 3 else 0.0), c[3] * 0.7, c[6] + 1

    def actors(self):
        return [Actor("brawl_props", "coconut", c[5], c[0], c[1], c[2]) for c in self.rain]

    # -- pictures ----------------------------------------------------------------------
    @property
    def replaying(self) -> bool:
        return self.beat == "replay"

    def draw_replay(self, screen, now):
        """The recording, seen close, then from the other side, then from the cheap seats."""
        i = 0
        while i + 1 < len(self.tape) and self.tape[i + 1][0] <= self.clock:
            i += 1
        _, picture, scroll = self.tape[i]
        live, self.camera.scroll = self.camera.scroll, scroll
        shake = self.fx.offset
        stage.draw(screen, picture._replace(lane=None, aims=(), stars=None), self.camera, shake, now)
        place = lambda x, y, z=0.0: self.camera.place(x, y, z, shake)      # noqa: E731
        b = self.blow
        focus = place(b.x - b.way * 0.4, b.y, 1.15)
        near = clamp(1 + self.clock / KEEP, 0, 1)
        if self.angle == 0:
            magnify(screen, focus, 1.35 + 0.15 * near)
        elif self.angle == 1:
            magnify(screen, focus, 2.05 + 0.25 * near)
            screen.blit(pygame.transform.flip(screen, True, False), (0, 0))
        else:
            _balcony(screen)
        self.camera.scroll = live
        self._words(screen, focus)

    def _words(self, screen, focus):
        if self.angle < 2:
            fx.letterbox(screen, 1.0, 58)
        if self.struck:
            noise = ui.poster(script.NOISE[self.angle], 112)
            screen.blit(pygame.transform.rotate(noise, (8, -8, 5)[self.angle]), ((60, 700, 480)[self.angle], (110, 100, 76)[self.angle]))
        caption = ui.poster(script.REPLAY[self.angle], 54, ui.CREAM, ui.GOLD)
        screen.blit(caption, (52, 588 if self.angle < 2 else 30))
        if int(self.t * 3) % 2 == 0:
            pygame.draw.circle(screen, ui.RED, (1176, 32), 9)
        screen.blit(ui.label("REPLAY", "caps", 20, ui.CREAM, ui.INK), (1192, 20))

    def draw_light(self, screen, shake):
        """The sun, coming in where he went out."""
        if self.light:
            x = self.camera.place(self.hole, 0.8, 0, shake)[0]
            shaft = _shaft(int(self.light * 5))
            screen.blit(shaft, (x - shaft.get_width() // 2, 0), special_flags=pygame.BLEND_RGB_ADD)

    @property
    def hole(self) -> float:
        return self._hole if self.beat in ("coconuts", "landing", "finish", "silence") else self._mark()

    def _mark(self):
        self._hole = self.boss.x
        return self._hole

    def draw_card(self, screen):
        """script.FINISH, once the confetti is up."""
        if self.beat == "finish" and self.t > 1.5:
            k = clamp((self.t - 1.5) / 0.14, 0, 1)
            card = _card()
            if k < 1:
                card = pygame.transform.scale(card, (int(card.get_width() * (2 - k)), int(card.get_height() * (2 - k))))
            screen.blit(card, card.get_rect(center=(SIZE[0] // 2, 158)))


@functools.lru_cache(maxsize=1)
def _card():
    main, _, small = script.FINISH.partition("(")
    top = ui.poster(main.strip(), 120)
    low = ui.poster("(" + small, 46, ui.CREAM, ui.GOLD, ui.INK, 5)
    img = pygame.Surface((max(top.get_width(), low.get_width()), top.get_height() + low.get_height()), pygame.SRCALPHA)
    img.blit(top, ((img.get_width() - top.get_width()) // 2, 0))
    img.blit(low, ((img.get_width() - low.get_width()) // 2, top.get_height() - 6))
    return img


@functools.lru_cache(maxsize=6)
def _shaft(step):
    """A slab of dusty sunlight, to be added to the picture. step 0..5 of brightness."""
    r, small = random.Random(2), pygame.Surface((170, 90))
    for i in range(24, 0, -1):
        k = (1 - i / 24) * step / 5
        top, low = 12 + i * 0.9, 34 + i * 1.6
        pygame.draw.polygon(small, (int(92 * k), int(66 * k), int(30 * k)), ((85 - top, 0), (85 + top, 0), (85 + low, 90), (85 - low, 90)))
    for _ in range(int(9 * step / 5)):                                    # streaks where the dust is thick
        x, w = r.uniform(-20, 20), r.uniform(1, 3)
        pygame.draw.polygon(small, (int(118 * step / 5), int(88 * step / 5), int(44 * step / 5)),
                            ((85 + x * 0.6, 0), (85 + (x + w) * 0.6, 0), (85 + (x + w) * 2, 90), (85 + x * 2, 90)))
    return pygame.transform.smoothscale(small, (1020, SIZE[1]))


@functools.lru_cache(maxsize=1)
def _heads():
    """The balcony: the backs of a row of excited heads, some with their arms up."""
    r = random.Random(11)
    img = pygame.Surface((SIZE[0], 230), pygame.SRCALPHA)
    for row, (y, color) in enumerate(((104, (34, 20, 48)), (150, (18, 11, 28)))):
        for i in range(-1, 13):
            x, big = i * 108 + row * 54 + r.randint(-14, 14), r.randint(36, 46)
            top = y + r.randint(-14, 14)
            pygame.draw.circle(img, color, (x, top), big)
            pygame.draw.ellipse(img, color, (x - big * 1.7, top + big * 0.6, big * 3.4, 190))
            if r.random() < 0.4:
                side = r.choice((-1, 1))
                pygame.draw.line(img, color, (x + side * big * 1.2, top + 60), (x + side * big * 1.5, top - 62), 22)
                pygame.draw.circle(img, color, (x + side * int(big * 1.5), top - 66), 17)
    return img


def _balcony(screen):
    """Turn the finished frame into a cinema screen seen over other people's heads."""
    small = pygame.transform.smoothscale(screen, (944, 531))
    screen.fill((14, 9, 22))
    screen.fill((66, 46, 58), (164, 52, 952, 539))
    screen.blit(small, (168, 56))
    screen.blit(_heads(), (0, SIZE[1] - 230))
