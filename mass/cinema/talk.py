"""Conversations: a painted column of text beside oil portraits."""
from __future__ import annotations

import bisect
import functools
import math
import random

import pygame

from mass import assets, audio, script, ui
from mass.cinema import parts
from mass.fx import Fx, veil
from mass.scene import SIZE, Scene

COLUMN_X, TEXT_X, TEXT_W = 810, 864, 372
FLOOR = 646                       # the newest words end here
TOP = 26                          # and the oldest fade out here
FACE_X, FACE_H = 400, 672         # where a speaker stands, and how tall
PUNCHES = (0.10, 0.42, 0.74)      # when the three zooms land
ZOOMED = 1.12                     # when the text may start after them
CPS = 46.0                        # letters a second


def spoken(text: str) -> bool:
    return not text.startswith("[")


class Block:
    """One remark in the column: a name, then wrapped words that can be shown letter by letter."""

    def __init__(self, line, cps=CPS):
        who = script.WHO[line.who]
        aside = who.inner or not spoken(line.text)
        f = ui.font("italic" if aside else "body", 20)
        tag = f"[{line.check}] " if line.check else ""
        words = tag + (line.text if aside else f"\u201c{line.text}\u201d")
        self.rows = ui.wrap(words, f, TEXT_W)
        self.font, self.step = f, f.get_linesize() + 2
        self.head = 25
        self.size = (max(f.size(r)[0] for r in self.rows), self.head + self.step * len(self.rows))
        self.height = self.size[1] + 14
        self.img = pygame.Surface((TEXT_W + 8, self.height), pygame.SRCALPHA)
        self.img.blit(ui.label(who.name, "bold", 19, who.color), (0, 0))
        done = 0                              # letters of the whole remark laid down so far
        tint = (214, 116, 88) if "Fail" in tag else (150, 190, 120) if "Success" in tag else ui.DIM
        for i, row in enumerate(self.rows):
            y, cut = self.head + i * self.step, max(0, min(len(row), len(tag) - done))
            if cut:
                self.img.blit(f.render(row[:cut], True, tint), (0, y))
            if cut < len(row):
                self.img.blit(f.render(row[cut:], True, ui.CREAM), (f.size(row[:cut])[0], y))
            done += len(row) + 1
        self.times = self._times(" ".join(self.rows), len(tag), cps)

    @staticmethod
    def _times(text, tag, cps):
        """When each letter appears. The full stops are where the jokes are, so wait at them."""
        at, out = 0.0, []
        for i, c in enumerate(text):
            out.append(at)
            after = text[i + 1:i + 2]
            if i < tag:
                at += 0.4 / tag
            elif c == "." and (after == "." or text[i - 1:i] == "."):
                at += 0.26
            elif c in ".!?" and after == " ":
                at += 0.30
            elif c in ",:" and after == " ":
                at += 0.12
            else:
                at += 1 / cps
        return out

    @property
    def length(self) -> float:
        return self.times[-1] + 0.02

    def letters(self, t: float) -> int:
        return bisect.bisect_right(self.times, t)

    def draw(self, screen, x, y, letters=None, alpha=255) -> None:
        self.img.set_alpha(int(alpha))
        if letters is None or letters >= len(self.times):
            screen.blit(self.img, (x, y))
            return
        screen.blit(self.img, (x, y), (0, 0, TEXT_W + 8, self.head))
        for i, row in enumerate(self.rows):
            if letters <= 0:
                break
            top = self.head + i * self.step
            wide = TEXT_W + 8 if letters >= len(row) else self.font.size(row[:letters])[0]
            screen.blit(self.img, (x, y + top), (0, top, wide, self.step))
            letters -= len(row) + 1


class Options:
    """The numbered things Velu could say."""

    def __init__(self, choice):
        f = ui.font("body", 20)
        self.step = f.get_linesize() + 2
        self.rows = [ui.wrap(f"{i + 1}.  {words}", f, TEXT_W - 8) for i, (words, _) in enumerate(choice.options)]
        self.height = 14 + sum(self.step * len(r) + 14 for r in self.rows)
        self.size = (max(f.size(s)[0] for r in self.rows for s in r), self.height)

    def draw(self, screen, x, y, at, t) -> None:
        y += 14
        for i, rows in enumerate(self.rows):
            high = self.step * len(rows)
            shown = parts.ease((t - 0.07 * i) / 0.22)
            if shown > 0:
                if i == at:
                    screen.blit(ui.swash((TEXT_W + 56, high + 22), (166, 52, 26), 255, i), (x - 30, y - 10))
                for k, row in enumerate(rows):
                    img = ui.label(row, "body", 20, (255, 240, 206) if i == at else (242, 134, 62))
                    screen.blit(img, (x + 30 * (1 - shown), y + k * self.step))
            y += high + 14


@functools.lru_cache(maxsize=2)
def _ragged(size) -> pygame.Surface:
    """A mask that ends a portrait in dry brush strokes instead of the straight edge of its picture."""
    r, (w, h) = random.Random(1), size
    mask = pygame.Surface(size, pygame.SRCALPHA)
    mask.fill((255, 255, 255, 255))
    for along, side in ((h, "left"), (h, "right"), (w, "top")):
        i, start = 0, 10.0
        while i < along:
            wide = r.randint(2, 5)
            start = max(0.0, min(30.0, start + r.uniform(-9, 9)))
            for d in range(int(start) + 16):
                a = int(255 * parts.clamp((d - start) / 16))
                x, y, rw, rh = {"left": (d, i, 1, wide), "right": (w - 1 - d, i, 1, wide), "top": (i, d, wide, 1)}[side]
                mask.fill((255, 255, 255, a), (x, y, rw, rh), special_flags=pygame.BLEND_RGBA_MULT)
            i += wide
    return mask


@functools.lru_cache(maxsize=12)
def _cut_out(name: str) -> pygame.Surface:
    img = assets.painting(name).copy()
    img.blit(_ragged(img.get_size()), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return img


@functools.lru_cache(maxsize=72)
def _face(name: str, height: int, look: str, tilt: int) -> pygame.Surface:
    """A portrait at a size. look: '' as painted, 'back' standing behind someone, 'dark' only an outline."""
    img = _cut_out(name)
    img = pygame.transform.smoothscale(img, (round(img.get_width() * height / img.get_height()), height))
    tint = {"back": (92, 84, 132), "dark": (34, 26, 52)}.get(look)
    if tint:
        img.fill((*tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return pygame.transform.rotate(img, tilt) if tilt else img


@functools.lru_cache(maxsize=2)
def _memory(name: str) -> pygame.Surface:
    """A painting as it is remembered: browner, and a little bigger so it can drift."""
    img = pygame.transform.smoothscale(assets.painting(name), (1376, 774))
    old = pygame.transform.grayscale(img)
    old.fill((255, 226, 182), special_flags=pygame.BLEND_RGB_MULT)
    old.set_alpha(120)
    img.blit(old, (0, 0))
    return img


class Talk(Scene):
    """Plays script Lines and Choices over `behind` (drawn once, never updated), then goes to then()."""

    def __init__(self, lines, behind: Scene, then):
        self.lines, self.behind, self.then = list(lines), behind, then
        self.at = 0                       # the item being said
        self.pick = 0                     # the option under the brush, at a Choice
        self.own = -1                     # the item that is what the player just chose to say
        self.t = self.age = 0.0           # seconds in this item; in this talk
        self.words = 0.0                  # how far the typing has got, in seconds
        self.fx, self.hold = Fx(5), parts.Hold()
        self.said = []                    # Blocks, oldest first; the last may still be typing
        self.options = None
        self.slide = 0.0                  # pixels the column still has to scroll up
        self.place, self.before, self.cut = None, None, 0.0    # backdrop, the last one, seconds to cross-fade
        self.stage, self.was, self.stood = ((None, None), (None, None), 0.0)
        self.struck = -9.0                # when lightning last hit
        self._old = None                  # the darkened picture of `behind`
        self._begun = False

    # -- state --------------------------------------------------------------------
    @property
    def item(self):
        return self.lines[min(self.at, len(self.lines) - 1)] if self.lines else None

    @property
    def typing(self) -> bool:
        return self.options is None and bool(self.said) and self.words < self.said[-1].length

    def _calm(self) -> float:
        """How loud the music should be now."""
        line = self.item
        if isinstance(line, script.Line) and line.cue == "zoom":
            return 0.25
        return 0.35 if self.place == "flashback" else 0.6

    def enter(self):
        speakers = {x.who for x in self.lines if isinstance(x, script.Line)}
        if any(isinstance(x, script.Line) and x.cue == "phone" for x in self.lines):
            audio.music(None)             # a phone rings best in silence
        elif "kamala" in speakers:
            audio.music("stall")
        audio.duck(self._calm())

    def _begin(self) -> None:
        """Start the item at self.at: its words, who stands there, and its cue."""
        self._begun, self.t, self.words, self.options = True, 0.0, 0.0, None
        item = self.item
        if isinstance(item, script.Choice):
            self.options, self.pick = Options(item), 0
            self.slide += self.options.height
            self._stand(("face_velu", ""), None)
            return
        who = script.WHO[item.who]
        slow = item.who == "bgm" or self.place == "flashback" and who.inner
        self.said.append(Block(item, 22 if slow else CPS))
        self.slide += self.said[-1].height
        if self.at == self.own:
            self.words = 99.0
        self._backdrop(item)
        if self.place == "twin" and item.who == "unknown":
            self._stand(None, None)       # the painting already shows as much of him as anyone may see
        elif self.place == "flashback" and who.inner:
            self._stand(None, None)
        elif item.who == "unknown":
            self._stand((who.face, "dark"), None)
        elif who.inner:
            self._stand(("face_velu", "back"), (who.face, ""))
        else:
            self._stand((who.face, "") if who.face else None, None)
        cue = item.cue
        if cue in ("pour", "laugh", "phone"):
            audio.play(cue)
        elif cue == "dhan":
            self._dhan()
        elif cue == "back":
            audio.play("rip")
            self.fx.flash((255, 244, 214), 0.12, 160)
        audio.duck(self._calm())

    def _stand(self, front, voice) -> None:
        if (front, voice) != self.stage:
            self.was, self.stage, self.stood = self.stage, (front, voice), 0.0

    def _backdrop(self, line) -> None:
        place = self.place
        if line.cue == "flashback":
            place = "flashback"
        elif line.cue == "back":
            place = None
        elif place != "flashback":
            place = "twin" if line.who == "twin" or line.who == "unknown" and line.cue != "phone" else None
        if place != self.place:
            self.before, self.place = self.place, place
            self.cut = 1.4 if place == "flashback" else 0.0

    def _dhan(self) -> None:
        audio.play("dhan")
        self.fx.shake(9, 0.3)
        self.fx.flash((190, 120, 230), 0.22, 120)

    def _strike(self, loud=1.0) -> None:
        audio.play("thunder", loud)
        self.struck = self.age
        self.fx.flash((226, 214, 255), 0.3, 210)
        self.fx.shake(12, 0.45)

    def _wait(self) -> float:
        """Seconds of staging before the words start."""
        return {"zoom": ZOOMED, "phone": 1.5, "flashback": 1.3, "pour": 0.9, "dhan": 0.25}.get(self.item.cue, 0.12)

    # -- every tick ------------------------------------------------------------------
    def update(self, actions, dt):
        if self.at >= len(self.lines):
            return self._leave()
        if not self._begun:
            self._begin()
        self.age, self.t, self.stood = self.age + dt, self.t + dt, self.stood + dt
        self.slide *= math.exp(-14 * dt)
        self.cut = max(0.0, self.cut - dt)
        self.fx.update(dt, dt)
        skip = self.hold.update(actions, dt)
        if self.options is not None:
            return self._choose(actions)
        if skip:
            return self._skip()
        line, block = self.item, self.said[-1]
        if self.at == self.own:                   # Velu's own words, already read: they move on by themselves
            if actions.hit("confirm") or self.t > (0.55 if spoken(line.text) else 1.9):
                return self._next()
            return None
        if line.cue == "zoom":
            for at in PUNCHES:
                if self.t - dt < at <= self.t and self.words == 0:
                    self._strike(0.6 + at / 2)
        was_typing = self.typing
        if actions.hit("confirm"):
            if not was_typing:
                return self._next()
            self.words = block.length
        elif self.t > self._wait():
            self._type(block, dt)
        if was_typing and not self.typing and line.cue == "thunder":
            self._strike()                        # the sky waits for the end of the sentence
        return None

    def _type(self, block, dt) -> None:
        a, b = block.letters(self.words) if self.words else 0, block.letters(self.words + dt)
        self.words += dt
        text = " ".join(block.rows)
        for i in range(a, min(b, len(text))):
            if i % 3 == 0 and text[i].isalnum():
                audio.play("typewriter", 0.35)
            if self.item.cue == "dhan" and i and text[i - 2:i] == ". ":
                self._dhan()

    def _choose(self, actions):
        n = len(self.item.options)
        step = actions.hit("down") - actions.hit("up")
        if step:
            self.pick = (self.pick + step) % n
            audio.play("blip", 0.7)
        for i, name in enumerate(("one", "two", "three")[:n]):
            if actions.hit(name):
                self.pick = i
                break
        else:
            if not actions.hit("confirm"):
                return None
        audio.play("select")
        words, answer = self.item.options[self.pick]
        self.lines[self.at:self.at + 1] = [script.Line("velu", words), *answer]
        self.own = self.at
        self._begin()
        return None

    def _next(self):
        self.at += 1
        if self.at >= len(self.lines):
            return self._leave()
        self._begin()
        return None

    def _skip(self):
        """Confirm was held: run on to the next choice, or out."""
        self.words = 99.0
        while self.at + 1 < len(self.lines):
            self.at += 1
            line = self.lines[self.at]
            if isinstance(line, script.Choice):
                self._begin()
                return None
            self.said.append(Block(line))
            self._backdrop(line)
        return self._leave()

    def _leave(self):
        audio.duck(1.0)
        return self.then()

    # -- the picture ---------------------------------------------------------------------
    def draw(self, screen):
        if self._old is None:
            self._shoot(screen)
        ox, oy = self.fx.offset
        opening = parts.ease(self.age / 0.4)
        self._draw_place(screen, opening, ox, oy)
        self._draw_faces(screen, ox, oy)
        line = self.item
        if isinstance(line, script.Line) and self._begun:
            if line.cue == "pour":
                _pour(screen, self.t, ox, oy)
            elif line.cue == "phone":
                _ring(screen, self.t)
        self.fx.draw_screen(screen)
        self._draw_column(screen, SIZE[0] - (SIZE[0] - COLUMN_X) * opening)

    def _shoot(self, screen) -> None:
        self.behind.draw(screen)
        self._sharp = screen.copy()
        soft = pygame.transform.smoothscale(pygame.transform.smoothscale(self._sharp, (SIZE[0] // 3, SIZE[1] // 3)), SIZE)
        soft.fill((132, 112, 156), special_flags=pygame.BLEND_RGB_MULT)
        soft.blit(parts.vignette(), (0, 0))
        self._old = soft.convert()

    def _place_image(self, place):
        """(surface, x, y) for a backdrop."""
        if place is None:
            return self._old, 0, 0
        if place == "flashback":
            return _memory("flashback"), -230 - min(40.0, self.age % 1000 * 2), -27
        return assets.painting("twin"), -190, 0

    def _draw_place(self, screen, opening, ox, oy):
        if self.place is None and self.before is None and opening < 1:
            screen.blit(self._sharp, (0, 0))
            self._old.set_alpha(int(255 * opening))
            screen.blit(self._old, (0, 0))
            self._old.set_alpha(None)
        else:
            mix = 1.0 if self.cut <= 0 else 1 - self.cut / 1.4
            for place, alpha in (((self.before, 255),) if mix < 1 else ()) + ((self.place, int(255 * mix)),):
                img, x, y = self._place_image(place)
                if x + ox:
                    screen.fill((16, 12, 22))
                img.set_alpha(alpha if alpha < 255 else None)
                screen.blit(img, (x + ox, y + oy))
                img.set_alpha(None)
        since = self.age - self.struck
        if since < 0.34 and int(since * 30) % 3 != 2:
            k = int(self.struck * 60)
            screen.blit(parts.bolt(k % 3), (60 + k * 97 % 380, 0))

    def _draw_faces(self, screen, ox, oy):
        line = self.item
        zoom = isinstance(line, script.Line) and line.cue == "zoom" and self._begun
        if zoom:
            stage = sum(self.t >= at for at in PUNCHES)
            if stage:
                veil(screen, ((90, 20, 60), (16, 70, 84), (120, 26, 20))[stage - 1], 120)
                size, tilt = ((900, 5), (1180, -6), (1560, 0))[stage - 1]
                img = _face(self.stage[0][0], size, "", tilt)
                sx, sy = img.get_size()
                screen.blit(img, (FACE_X + ox - int(sx * 0.58), 330 + oy - int(sy * 0.53)))
                return
        k = parts.ease(self.stood / 0.32)
        same = [p for p in self.stage if p and p in self.was]
        if k < 1:
            for i, p in enumerate(self.was):
                if p and p not in same:
                    self._face_at(screen, p, i, 1 - k, -70 * k if i == 0 else 90 * k, ox, oy)
        for i, p in enumerate(self.stage):
            if p:
                arrive = 0 if p in same else (1 - k) * (-130 if i == 0 else 160)
                self._face_at(screen, p, i, 1 if p in same else k, arrive, ox, oy)

    def _face_at(self, screen, who, layer, alpha, dx, ox, oy):
        name, look = who
        line = self.item
        x, high, dy = FACE_X, FACE_H, 0.0
        if look == "back":
            x, high = 236, 640
        elif layer == 1:                                  # a voice floats; it has no feet
            x, high, dy = 540, 610, -16 + 7 * math.sin(self.age * 1.7)
        else:
            high += round(4 + 4 * math.sin(self.age * 1.9))
            if self.typing and self.t > self._wait():
                dy = -3 * abs(math.sin(self.words * 11))
            if isinstance(line, script.Line) and line.cue == "laugh":
                dy = -20 * abs(math.sin(self.t * 13)) * parts.clamp(1.6 - self.t * 0.55)
        if self.place == "flashback" and high > 500:
            x, high = 300, 520
        img = _face(name, high, look, 0)
        img.set_alpha(int(255 * parts.clamp(alpha)))
        screen.blit(img, (int(x + dx + ox - img.get_width() / 2), int(SIZE[1] + 28 + dy + oy - high)))

    def _draw_column(self, screen, x):
        screen.blit(ui.column(), (x, 0))
        x += TEXT_X - COLUMN_X
        y = FLOOR + self.slide
        clip = screen.get_clip()
        screen.set_clip((0, 0, SIZE[0], FLOOR + 14))
        if self.options is not None:
            y -= self.options.height
            self.options.draw(screen, x, y, self.pick, self.t)
        for i in range(len(self.said) - 1, -1, -1):
            block = self.said[i]
            y -= block.height
            if y + block.height < 0:
                break
            newest = i == len(self.said) - 1 and self.options is None
            fade = parts.clamp((y + block.height - TOP) / 90) * (1.0 if newest else 0.62)
            letters = block.letters(self.words) if newest and self.typing else None
            if newest and self.typing and self.words == 0:
                letters = 0
            if fade > 0:
                block.draw(screen, x, y, letters, 255 * fade)
        screen.set_clip(clip)
        if self._begun and not self.typing:
            parts.advance_mark(screen, self.age, self.hold.share, TEXT_X + TEXT_W + 14, 688)
        elif self.hold.share > 0:
            parts.cap(screen, "confirm", (TEXT_X + TEXT_W - 44, 688), 15, self.hold.share)


# -- small bits of staging ------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _tumbler() -> pygame.Surface:
    """A steel tumbler, tipped by whoever draws it."""
    k, img = 3, pygame.Surface((96 * 3, 110 * 3), pygame.SRCALPHA)
    pygame.draw.polygon(img, (64, 52, 86), [(a * k, b * k) for a, b in ((8, 8), (88, 8), (76, 104), (20, 104))])
    for x0, x1, color in ((14, 34, (150, 140, 160)), (34, 46, (246, 226, 190)), (46, 66, (176, 150, 140)), (66, 78, (120, 90, 104))):
        pygame.draw.polygon(img, color, [(x * k, y * k) for x, y in
                                         ((x0, 14), (x1, 14), (48 + (x1 - 48) * 0.72, 98), (48 + (x0 - 48) * 0.72, 98))])
    pygame.draw.ellipse(img, (232, 214, 190), (6 * k, 2 * k, 84 * k, 18 * k))
    pygame.draw.ellipse(img, (92, 48, 30), (13 * k, 5 * k, 70 * k, 12 * k))
    return pygame.transform.smoothscale(img, (72, 82))


@functools.lru_cache(maxsize=1)
def _pouring() -> pygame.Surface:
    return pygame.transform.rotozoom(_tumbler(), 116, 1.0)


def _pour(screen, t, ox, oy):
    """A metre of coffee, from one tumbler to the other, without looking."""
    rise = parts.ease(t / 0.35) * (1 - parts.ease((t - 2.5) / 0.4))
    if rise <= 0:
        return
    top, low = (668 + ox, int(560 - 470 * rise) + oy), (700 + ox, 628 + oy)
    fall = parts.clamp((t - 0.35) / 0.3)
    dry = parts.clamp((t - 2.1) / 0.3)
    points = []
    for i in range(33):
        s = i / 32
        if dry <= s <= fall:
            x = top[0] - 25 + 57 * math.sqrt(s) + 1.6 * math.sin(s * 26 - t * 30)
            points.append((x, top[1] + 27 + (low[1] - top[1] - 59) * s, 7.5 - 3.5 * s + 0.8 * math.sin(s * 40 - t * 44)))
    if len(points) > 1:
        for color, k, dx in (((54, 24, 24), 1.35, 0), ((142, 78, 40), 1.0, 0), ((226, 164, 96), 0.35, -1.5)):
            left = [(x + dx - w * k, y) for x, y, w in points]
            right = [(x + dx + w * k, y) for x, y, w in points]
            pygame.draw.polygon(screen, color, left + right[::-1])
    screen.blit(_pouring(), _pouring().get_rect(center=top))
    screen.blit(_tumbler(), _tumbler().get_rect(center=low))


def _ring(screen, t):
    """Arcs leaving a phone nobody can see."""
    for start in (0.0, 0.18, 0.75, 0.93):
        s = (t - start) / 0.55
        if 0 < s < 1:
            r = int(60 + 190 * s)
            for side in (0, math.pi):
                pygame.draw.arc(screen, ui.GOLD, (FACE_X - r, 380 - r, 2 * r, 2 * r), side - 0.5, side + 0.5, max(2, int(9 * (1 - s))))
