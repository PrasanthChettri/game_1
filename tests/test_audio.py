"""The baked sounds must match the contract in mass/cast.py, and the tools that make them must be in time and in tune."""
import os
import wave

import numpy as np
import pygame
import pytest

from bake import audio_dsp as dsp, audio_effects, audio_instruments as band, audio_music
from mass import audio
from mass.assets import path
from mass.cast import LOOPS, MUSIC, SOUNDS

FILES = SOUNDS + LOOPS + tuple("music_" + m for m in MUSIC)
CIRCLES = LOOPS + tuple("music_" + m for m in MUSIC)


def db(x):
    return 20 * np.log10(x + 1e-12)


def load(name):
    """Samples as (channels, n) in -1..1."""
    with wave.open(path("audio", name + ".wav")) as f:
        assert f.getsampwidth() == 2 and f.getframerate() == 44100
        data = np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, f.getnchannels()).T
    return data.astype(np.float32) / 32768


def seam_step(x):
    """How big the jump from the last sample to the first is, beside the jumps found all through the sound."""
    round_trip = np.abs(np.diff(x, axis=1, append=x[:, :1])).max(0)
    return round_trip[-1] / np.quantile(round_trip, 0.999)


@pytest.mark.parametrize("name", FILES)
def test_sound(name):
    x = load(name)
    seconds, peak, rms = x.shape[1] / 44100, np.abs(x).max(), np.sqrt(np.square(x, dtype=np.float64).mean())
    assert np.abs(x.mean(1)).max() < 0.01, "off centre"
    if name.startswith("music_"):
        assert len(x) == 2 and 25 <= seconds <= 60
        assert db(peak) <= -1 and -19 <= db(rms) <= -17
        assert np.abs(x[0] - x[1]).max() > 0.01, "stereo in name only"
    else:
        assert len(x) == 1 and seconds <= 6
        assert -6 <= db(peak) <= -2.5 and db(rms) > -30


@pytest.mark.parametrize("name", CIRCLES)
def test_loop_joins_without_a_click(name):
    x = load(name)
    assert seam_step(x) < 1.5
    size = 2205                                     # and it neither fades out nor in: both sides are about as loud
    before, after = (np.sqrt(np.square(s).mean()) for s in (x[:, -size:], x[:, :size]))
    assert abs(db(before) - db(after)) < 15


@pytest.mark.parametrize("name", SOUNDS)
def test_one_shots_start_and_end_quietly(name):
    x = load(name)[0]
    assert abs(x[0]) < 0.02 and abs(x[-1]) < 0.02


def test_seam_check_notices_a_cut():
    x = load("music_stall")
    loudest = int(np.abs(x[0]).argmax())
    assert seam_step(np.roll(x, -loudest - 1, axis=1)[:, 20000:]) > 1.5


def test_folder_size():
    folder = path("audio")
    assert sum(os.path.getsize(os.path.join(folder, f)) for f in os.listdir(folder)) < 60e6


def test_the_mixer_can_open_everything():
    audio.start()
    try:
        for name in SOUNDS + LOOPS:
            assert pygame.mixer.Sound(path("audio", name + ".wav")).get_length() > 0
        for name in MUSIC:
            pygame.mixer.music.load(path("audio", f"music_{name}.wav"))
    finally:
        pygame.mixer.music.unload()
        pygame.mixer.quit()


def test_everything_in_the_contract_can_be_made():
    assert set(audio_effects.EFFECTS) == set(SOUNDS)
    assert set(audio_effects.LOOPS) == set(LOOPS)
    assert set(audio_music.MUSIC) == set(MUSIC)


# -- the tools --------------------------------------------------------------------------
def test_reading_a_tune():
    notes = band.read("1 - 5, | . 7# 1'~", "kapi", 60)
    assert [(n.at, n.long, n.midi, n.how) for n in notes] == [(0, 2, 60, ""), (2, 1, 55, ""), (4, 1, 71, ""), (5, 1, 72, "~")]
    with pytest.raises(ValueError):
        band.read("1 . -", "major", 60)


def test_chords():
    assert sorted(m % 12 for m in audio_music.chord("Bbm6", 57)) == [1, 5, 7, 10]
    assert all(57 <= m < 69 for m in audio_music.chord("Bbm6", 57))
    assert audio_music.root_of("Eb5", 33) == 39


def test_a_track_is_a_circle():
    t = audio_music.Track("test", 1, 4, 100)
    t.put("x", np.ones(150, np.float32), 3)
    left = t.buses["x"][0]
    assert left[:50].min() > 0.9 and left[300:].min() > 0.9 and not left[50:300].any()


@pytest.mark.parametrize("play", [band.reed, band.flute, band.whistler])
def test_tunes_are_in_tune(play):
    x = play(band.read("5 - - -", "major", 62), 11025)[11025:11025 * 3]
    spectrum = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 18))
    f = np.fft.rfftfreq(1 << 18, 1 / 44100)
    near = (f > 415) & (f < 466)                    # A, 440 hertz
    centre = (f[near] * spectrum[near] ** 2).sum() / (spectrum[near] ** 2).sum()
    assert abs(1200 * np.log2(centre / 440)) < 15
    assert spectrum[near].max() > 5 * spectrum[f < 380].max()


def test_limiter_keeps_its_promise():
    x = dsp.dice("limit").normal(0, 0.5, (2, 44100)).astype(np.float32)
    assert dsp.peak_db(dsp.limit(x, -1.5)) <= -1.49
