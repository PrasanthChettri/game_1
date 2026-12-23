"""How a punch dialogue looks: time stopped, violet dark, Velu's portrait, and the words landing one by one."""
import functools

import pygame

from mass import assets, fx, ui
from mass.brawl.space import clamp
from mass.scene import SIZE

DARK, BAND = (40, 14, 66), (120, 26, 96)
LEFT, WIDE, MIDDLE = 452, 790, 352       # where the words go


@functools.lru_cache(maxsize=16)
def _layout(words):
    """[(surface, centre x, centre y)] for a tuple of Words, set in centred lines."""
    size = 62
    while True:
        items = [ui.poster(w.text, int(size * 1.95), ui.GOLD, ui.ORANGE, ui.INK, 10) if w.big
                 else ui.poster(w.text, size, ui.CREAM, (226, 196, 170), ui.INK, 5) for w in words]
        drop = {img: 0 if w.big else int(size * 0.17) for w, img in zip(words, items)}      # so that baselines agree
        rows, row, used = [], [], 0
        ended = False
        for w, img in zip(words, items):
            if row and (ended or used + img.get_width() + 14 > WIDE):
                rows.append(row)
                row, used = [], 0
            ended = w.text[-1] in ".?!"                              # a new sentence takes a new line
            row.append(img)
            used += img.get_width() + 14
        rows.append(row)
        tall = [max(i.get_height() for i in r) for r in rows]
        if sum(tall) <= 440 and max(sum(i.get_width() + 14 for i in r) for r in rows) <= WIDE + 30 or size <= 34:
            break
        size -= 6
    y, out = MIDDLE - sum(tall) / 2, []
    for r, h in zip(rows, tall):
        x = LEFT + (WIDE - sum(i.get_width() + 14 for i in r)) / 2
        for img in r:
            out.append((img, x + img.get_width() / 2, y + h - img.get_height() / 2 - (drop[img] if h > size * 1.8 else 0)))
            x += img.get_width() + 14
        y += h
    return out


def prepare(line):
    """Letter the whole line now, so that no word stutters as it lands."""
    _layout(tuple(line.words))


def ease(t):
    t = clamp(t, 0, 1)
    return 1 - (1 - t) ** 3


def draw(screen, speech, now):
    """Everything over the frozen fight. now is real time, for the breathing."""
    t = speech.t
    fx.veil(screen, DARK, int(205 * ease(t / 0.25)))
    band = ui.swash((1320, 400), BAND, 150, 1)
    slide = ease((t - 0.05) / 0.3)
    screen.blit(band, (1280 - int(1300 * slide), 160))
    fx.letterbox(screen, ease(t / 0.2), 62)
    face = assets.painting("face_velu")
    x = -500 + 484 * ease((t - 0.1) / 0.3) + t * 9
    screen.blit(face, (int(x), SIZE[1] - 62 - face.get_height() + 24), (0, 0, face.get_width(), face.get_height() - 24))
    for word, (img, cx, cy) in zip(speech.words, _layout(tuple(speech.words))):
        age = t - word.at
        if age < 0:
            break
        span, peak = (0.13, 1.5) if word.big else (0.07, 0.7)
        if age < span:
            k = 1 + peak * (1 - age / span)
            img = pygame.transform.scale(img, (int(img.get_width() * k), int(img.get_height() * k)))
        screen.blit(img, img.get_rect(center=(cx, cy)))
