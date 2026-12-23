"""Sound. Safe to call from anywhere: with no sound card, or a missing file, calls do nothing."""
from __future__ import annotations

import functools
import os

import pygame

from mass.assets import path

_on = False
_muted = False
_playing = None
_loops = {}


def start() -> None:
    global _on
    try:
        pygame.mixer.init(44100, -16, 2, 512)
        pygame.mixer.set_num_channels(32)
        _on = True
    except pygame.error:
        _on = False


@functools.lru_cache(maxsize=None)
def _sound(name):
    file = path("audio", name + ".wav")
    return pygame.mixer.Sound(file) if _on and os.path.exists(file) else None


def play(name: str, volume: float = 1.0, pan: float = 0.0) -> None:
    """One shot. pan: -1 left .. 1 right."""
    s = _sound(name) if _on and not _muted else None
    if s:
        ch = s.play()
        if ch:
            v = max(0.0, min(1.0, volume))
            ch.set_volume(v * min(1, 1 - pan), v * min(1, 1 + pan))


def loop(name: str, volume: float) -> None:
    """Keep a loop running at this volume; 0 stops it. Call every frame."""
    if not _on:
        return
    volume = 0.0 if _muted else volume
    ch = _loops.get(name)
    if volume <= 0.01:
        if ch:
            ch.stop()
            del _loops[name]
        return
    if not ch or not ch.get_busy():
        s = _sound(name)
        ch = s.play(-1) if s else None
        if not ch:
            return
        _loops[name] = ch
    ch.set_volume(min(1.0, volume))


def quiet() -> None:
    """Stop every running loop (engines) when a scene ends."""
    for ch in _loops.values():
        ch.stop()
    _loops.clear()


def music(name, fade_ms: int = 500) -> None:
    """Switch the background track; None for silence. Asking for the current track does nothing."""
    global _playing
    if not _on or name == _playing:
        return
    _playing = name
    file = path("audio", f"music_{name}.wav")
    if name is None or not os.path.exists(file):
        pygame.mixer.music.fadeout(fade_ms)
        return
    pygame.mixer.music.load(file)
    pygame.mixer.music.set_volume(0.0 if _muted else 0.55)
    pygame.mixer.music.play(-1, fade_ms=fade_ms)


def duck(level: float) -> None:
    """Music volume 0..1, for dialogue and freeze frames."""
    if _on:
        pygame.mixer.music.set_volume(0.0 if _muted else 0.55 * level)


def toggle_mute() -> bool:
    global _muted
    _muted = not _muted
    if _on:
        pygame.mixer.music.set_volume(0.0 if _muted else 0.55)
        if _muted:
            quiet()
    return _muted
