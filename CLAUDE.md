# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

An over-the-top South Indian action-film comedy, in two builds that share one set of baked art and sound:

- `mass/`: **MASS ENTRY**, the finished pygame-ce slice (hero: Velu). Frozen as a reference for feel, timing and numbers while it is ported.
- `godot/`: **HOT P**, the Godot 4.8 game being built (hero: Peppu), planned as eight "reels" of different genres. Only `reels/reel_05_spy/` exists so far.
- `bake/`: offline numpy tools that paint every picture and synthesise every sound into `assets/`. Never shipped.

`plan.md` has the roadmap and what is ticked off; its section 2 is a *target* layout, so many files it names do not exist yet. `story/story.md` is the Godot game's screenplay. `docs/superpowers/specs/` has the pygame slice's design.

**Read `CONTEXT.md` before naming anything or writing text.** It is the glossary, including words to avoid (say *extra*, not NPC; *foes*, not enemies; *borrow*, not steal).

## Commands

Run from the project root with the venv's Python (3.14). `run.bat` creates the venv with `requirements.txt` only; tests and baking also need `requirements-dev.txt`.

```bash
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt

.venv/Scripts/python.exe main.py                       # play the pygame game (or run.bat)
Godot_v4.8-stable_win64 --path godot                   # play the Godot game

# all tests (see the note below on --deselect)
.venv/Scripts/python.exe -m pytest -q --deselect tests/test_audio.py::test_the_mixer_can_open_everything
.venv/Scripts/python.exe -m pytest -q tests/test_city.py                                 # one file
.venv/Scripts/python.exe -m pytest -q tests/test_core.py::test_slow_motion_and_freeze    # one test
.venv/Scripts/python.exe -m pytest -q tests/test_godot.py                                # the Godot port's checks, headless
```

There is no linter or build step.

- **Plain `pytest` shows about 74 false failures** (`mixer not initialized`). `test_the_mixer_can_open_everything` calls `audio.start()` and then `pygame.mixer.quit()`, leaving `mass.audio._on` true for every later test. Each file passes on its own. Drop the `--deselect` once that test resets the flag.
- `REQUIRE_ART=1` makes missing art fail instead of skip (PowerShell: `$env:REQUIRE_ART = "1"`).
- `test_godot.py` finds Godot through `$GODOT`, PATH or winget's folder, and skips if there is none. Godot can print a script error and still exit 0, so when running it by hand look for `ERROR` in the output.

### Looking at the result

```bash
# a bot plays the pygame game, headless, and saves frames plus a contact sheet (all.png)
.venv/Scripts/python.exe -m tools.shots OUT_DIR --until Brawl --every 2 --seconds 40

# the same for a Godot scene; needs a real window and an OUT_DIR that exists (absolute path). Leak errors as it
# exits are harmless. tools/pace.tscn reports frame hitches instead
Godot_v4.8-stable_win64_console --path godot --fixed-fps 60 res://tools/film.tscn -- res://reels/reel_05_spy/corridor.tscn OUT_DIR 5,10,20
```

### Baking

Each baker is a module, e.g. `python -m bake.velu velu_city run`. Argument syntax differs between them (`bake.props fx:boom`, `bake.foes tank_brawl attack`, `bake.city all WORKDIR`), so read the module's docstring first. Full bakes are slow: redo single animations while iterating, and look at the picture afterwards. Finished animations are cached in `bake/.cache/`, which lets one be redone without repainting its sheet.

## Architecture

### The asset pipeline

```
mass/cast.py (contract) -> bake/* -> assets/ -> mass/ (pygame)
                                       |
                                       +-> python -m bake.export_godot -> godot/assets/ + cast.json
                                       +-> python -m tools.golden      -> godot/tests/golden.json
```

- `mass/cast.py` is the single contract for every sheet, painting and sound: frame counts, fps, looping, headings, contact frames, sizes. Bakers make exactly that, both games read exactly that, and `tests/test_assets.py` and `test_audio.py` check it. Eye-level (`_eye`) sheets are only for Godot, so their contract is in `bake/eye.py`.
- A sprite cell is `[x, y, w, h, ox, oy]`, where `ox, oy` is the offset from the anchor on the ground between the feet. Blows land on the sheet's `contact` frame, not on a number in the game code.
- `mass/assets.py` draws labelled stand-ins for art that is missing, so the pygame game always runs.
- Never edit `godot/assets/` by hand; change the source and re-export. The one exception is `godot/assets/fonts/`, which exists only there. The exporter refuses to run if any art is missing, and turns music into OGG.
- `golden.json` records what the pygame build does (cells, timings, punch dialogue timing, slow motion) and `godot/tests/run.gd` compares the port with it. After re-baking a sheet or changing `cast.py`, `slowmo.py`, `brawl/speech.py` or the punch dialogues, run both the export and `tools.golden`.
- After an export, let Godot import what changed: open the project in the editor once, or run `Godot_v4.8-stable_win64_console --headless --path godot --import`. Just running the game reads the new cell tables but keeps the old imported pictures, so sprites come out scrambled, and the tests do not notice.
- So `mass/` is frozen as a game but is still live data: `cast.py` and `brawl/moves.py` feed Godot through `cast.json`. Other numbers in GDScript were copied by hand from the file named in the script's header comment.

### pygame (`mass/`)

- Everything on screen is a `Scene` (`scene.py`). `update()` runs at a fixed 60 a second and returns the next scene, or None to stay. `story.py` is the only place that knows scene order; scenes are handed callbacks for what comes next. (`Brawl` importing `Talk` late, for the boss's lines, is the one exception.)
- `enter()` runs again after every pause and Talk, so it must never reset state.
- `Hero` (health, mass, stats) is what carries over between the city and a brawl.
- Logic is separate from drawing. In the city, `world.py` steps everything and `view.py` only reads it. In the brawl, `sim.py` has no drawing or sound: it emits `events`, which `juice.py` turns into effects and sound, and each frame is drawn from a `picture.py` snapshot, which is how the last blow can be replayed.
- Input is named `Actions` (`actions.py`). `tools/bot.py` plays through the same actions, so tests can play the whole game; its docstring lists the scene attributes it relies on.
- `update()` must be repeatable: seeded `random.Random`, never the global `random` or the clock. `slowmo.GameTime` separates game time from real time for slow motion and hit-stop.
- `city/layout.py` is used by both physics and `bake/city.py`. Moving a footprint, road or ramp means repainting the city and its occluders. `iso.py` is the same camera as `bake/stage.py`'s `iso_cam()`.
- All text is in `script.py`, apart from the brawl's few extra lines in `brawl/lines.py`.
- Indian-script lettering must go through `ui.sign_font()`; a plain font scrambles the letters silently. `ui.py` uses Windows fonts, while Godot bundles open ones.

### Godot (`godot/`)

- Autoloads: `Controls` (`core/controls.gd`, actions for keyboard, mouse and gamepad, set up in code rather than in project settings) and `Sound` (`core/audio_mgr.gd`).
- `SpriteAtlas` reads the baked tables. `PaintedSprite` is a `Sprite3D` that shows whichever painted heading the camera should see. pygame's (x, y, z up) is Godot's (x, z, y up), and headings run from +X towards +Z.
- City sheets were painted from 30 degrees above and look wrong at head height. First-person and chase reels need `_eye` sheets.
- In reel 5, `corridor.gd` is the referee (rules, turns, blows, coconuts, story) and the other scripts are the people, the coconut, the blood, the set and the hud. The world renders into a 426x240 `SubViewport` with the hud at full size on top; `golden` switches the film from grey to colour once the BGM is back.
- A scene with a `rehearse()` method plays itself; tests, `film.tscn` and `pace.tscn` call it.
- `tests/rules.gd` checks each rule of the fight on an empty set. `tests/playthrough.gd` measures balance: the bot must win using everything, and lose when it only slaps. Retune the foes against both.

## Content rules

- Parody the genre's habits, never real stars or film titles. No jokes about caste, religion or accent; no gods, temples or party symbols.
- Blood: none in MASS ENTRY. HOT P has bright red, plainly fake stage blood (`blood.gd`), never on extras or the cow, and no gore.
- HOT P never prints key prompts during play or comic words (DISHYUM!) when a blow lands. The user finds both tacky.
- Extras are never hurt: they dive clear, or fly, land on their feet and are delighted.
- Art looks like hand-painted Chennai cinema banners: visible brush strokes, hot low light, and shadows in violet, teal or wine, never black or grey.
