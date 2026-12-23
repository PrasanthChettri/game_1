# Godot 4 Migration & 8-Reel Production Plan

> **Goal:** Move **MASS ENTRY / HOT P** from `pygame-ce` to **Godot 4** so the game gets **real 3D cameras, shaders, smooth genre transitions, gamepad support, bundled fonts, and commercial Steam/Deck exports** — while keeping **100% of `bake/` and `assets/`**.
>
> **Story companion:** [story/story.md](story/story.md) (*HOT P: The 8-Reel Runaway Climax* — Peppu Dishkyaoun / S.T.D.)

---

## 1. What We Keep, Port, Convert, and Drop

| Path / System | Action | Details |
|---|---|---|
| `bake/` (12.2k lines Python) | **Keep as offline tool** | Continues painting textures, sprites, portraits, and baking SFX/music. **Never ship `bake/` or `bake/.cache/` (294 MB).** |
| `assets/sprites/*.png + *.json` (94.6 MB) | **Reuse directly** | JSON contract is `anim -> dir -> frame -> [x, y, w, h, ox, oy]`. One small GDScript loader turns these into `Sprite2D` / `Sprite3D` frames with ground-anchor pivots and 16/48 heading lookup. |
| `assets/faces/*`, `assets/paint/*`, `assets/ui/*` (6.3 MB) | **Reuse directly** | All 11 portraits, title/logo, reveal cards, UI brush swashes, and dialogue column drop straight in. |
| `assets/city/picture.jpg` + `occ/*.png` + `occluders.json` (33.7 MB) | **Reuse for Reel 1–3** | Or use `mass/city/layout.py` dimensions to extrude a low-poly 3D version of Kuzhambupuram for dynamic Crazy Taxi / chase cameras (see Risk #1). |
| `assets/audio/*.wav` (54.2 MB) | **Convert music → OGG** | Keep short SFX as WAV; convert `music_*.wav` (6.5–8.2 MB each) to OGG Vorbis for streaming and smaller download size. |
| `mass/` (8.2k lines Python) | **Port logic selectively** | Port mechanics, tuning, and invariants into GDScript. Don't do a blind line-for-line copy — Godot replaces the loop, renderer, input, audio mixer, and UI widgets natively. |
| `mass/ui.py` Windows fonts | **Replace** | Drop hardcoded `C:/Windows/Fonts/{impact,georgia,bahnschrift,Nirmala.ttc}`. Bundle open-licensed fonts (e.g., *Anton/Oswald*, *Libre Baskerville*, *Noto Sans Tamil/Telugu/Malayalam/Kannada*) for legal redistribution + macOS/Linux/Steam Deck support. |
| Chutney / Coconut POC script | **Drop text, keep system** | Reuse the dialogue/cue/choice engine; replace lines with [story/story.md](story/story.md). *(Shortcut: reuse `kesavan_brawl` sprite as Bass Bawa's Act I villain costume!)* |
| `tests/` + `tools/bot.py` | **Keep during transition** | Keep `pygame-ce` copy frozen as a reference for game feel, timing, and physics numbers while porting. |

---

## 2. Target Repo Layout

```text
block_pain/
├── bake/                   # Offline Python art & audio factory (unchanged)
│   └── export_godot.py     # New small script: converts music WAV->OGG & syncs assets -> godot/assets/
├── story/
│   └── story.md            # Screenplay & 8-reel design bible
├── mass/                   # Frozen pygame-ce vertical slice (reference only during port)
├── plan.md                 # This file
└── godot/                  # New Godot 4 project (MIT, GDScript)
    ├── project.godot
    ├── assets/             # Synced from ../assets (music as .ogg, bundled open fonts)
    ├── core/
    │   ├── game_state.gd   # Autoload: Hero (health, mass, stats), current reel, timer, budget, crew flags
    │   ├── reel_router.gd  # Autoload: scene transitions, clapperboard retake ("TAKE N"), save/checkpoints
    │   ├── audio_mgr.gd    # Autoload: SFX pool, panning, music crossfade, dialogue ducking, volume buses
    │   ├── sprite_atlas.gd # Parses exact [x,y,w,h,ox,oy] JSON tables for Sprite2D / Sprite3D
    │   └── crew_talk.gd    # Walkie-talkie/Codec/Disco-style portrait panel + cues + choices
    ├── shaders/
    │   ├── retro_lowres.gdshader  # PS1/N64 feel (subtle vertex snap / dithering / pixelation)
    │   ├── codec_crt.gdshader     # Green CRT scanlines for Reel 3 (Metal Gear)
    │   └── grade_toggle.gdshader  # Golden-hour <-> flat grey "fired at Interval" swap
    ├── ui/                 # HUD bars, MASS meter, punch dialogue overlay, options, pause, fonts
    └── reels/
        ├── reel_01_city/   # GTA Vice City (Isometric)
        ├── reel_02_taxi/   # Crazy Taxi (reuses city!)
        ├── reel_03_mgs/    # Metal Gear Solid stealth (reuses city!)
        ├── reel_04_mario/  # Super Mario 2D platformer
        ├── reel_05_spy/    # GoldenEye FPS (shared ray/3D corridor kit)
        ├── reel_06_doom/   # Doom fast FPS (same 3D corridor kit!)
        ├── reel_07_crash/  # Crash Bandicoot 3rd-person bridge chase
        └── reel_08_tekken/ # Tekken 1v1 live finale inside Rocket Talkies
```

---

## 3. Visual Strategy: Cohesive Oil-Painted 3D (Fast to Build)

Do **not** model realistic 3D characters from scratch. It breaks your visual identity and multiplies dev time by 10x.

- **Characters & Vehicles:** Use your existing baked oil-painted sheets as **`Sprite3D` billboards** (16 headings for characters, 48 headings for vehicles — already baked!). They automatically turn toward the camera using the nearest heading frame, like classic *Doom*, *Paper Mario*, and *Cult of the Lamb*.
- **3D Environments:** Build simple low-poly geometry (corridors, ramps, bridges, skyscrapers, vault rooms) wrapped in **tileable oil-painted textures** generated by `bake/` (plus new prop signs for the studio backlot).
- **Per-Reel Camera & Shader Presets:**
  - **Reel 1–2 (Vice City / Crazy Taxi):** Warm golden-hour grade + bloom.
  - **Reel 3 (Metal Gear):** Desaturated flat grey (`grade_toggle`) + green CRT codec overlay + projected ground vision cones.
  - **Reel 4 (Mario):** Orthographic 2D side camera + parallax plywood backdrops.
  - **Reel 5 (GoldenEye):** `SubViewport` at `426×240` upscaled nearest + gun-barrel iris intro + wristwatch pause screen.
  - **Reel 6 (Doom):** Same `SubViewport` at `426×240` + faster movement + heavy shake + reacting bottom-center Peppu mugshot.
  - **Reel 7 (Crash):** Backward-facing chase `Camera3D` + subtle PS1 vertex jitter + speed lines + spinning wood crates.
  - **Reel 8 (Tekken):** Cinemascope bars + live `SubViewportTexture` on the **Rocket Talkies** cinema screen projecting the fight 0.5s delayed!

---

## 4. Phased Roadmap (With Go/No-Go Gates)

### Phase 0 — Setup & Asset Pipeline *(~2–3 days)*
- [x] Install **Godot 4.x** (standard GDScript build) and initialize `godot/`.
- [x] Write `bake/export_godot.py` to copy `assets/` → `godot/assets/`, convert `music_*.wav` → `.ogg` (via ffmpeg/soundfile), and skip `bake/.cache/`.
- [x] Download and bundle open-licensed fonts (display/poster, serif body/italic, caps, and **Noto Sans** for Tamil/Telugu/Malayalam/Kannada) into `godot/assets/fonts/`.
- [x] Write `sprite_atlas.gd` and confirm `velu_city`, `velu_brawl`, `auto`, and `kesavan_brawl` render with exact ground-anchor alignment and heading flipping.
- **Done when:** A spinning `auto` and running `velu_city` billboard render cleanly inside a lit Godot 3D test room at 60+ fps.

### Phase 1 — Weekend 3D Proof-of-Concept *(Go/No-Go Gate!)* *(~3–5 days)*
> Build the **riskiest** part *before* porting the existing game.
- [x] Prototype **one short 3D corridor slice** (Reel 5/6 **GoldenEye → Doom** OR Reel 7 **Crash bridge chase**) using `velu_city` / `husk_brawl` / `cow_city` / `props` sprites in a simple painted 3D level.
- [x] Wire up `SubViewport` low-res scaling, basic SFX, hit-stop, screen shake, and one `MASS` **Punch Dialogue** trigger.
- [ ] Test with **both keyboard and gamepad**. *(Mapping is tested with simulated events; a person with a real pad still has to try it.)*
- **Built:** `godot/reels/reel_05_spy/` (GoldenEye turning into Doom when Peppu takes back his BGM). Play it with `Godot_v4.8-stable_win64 --path godot` (the name winget puts on PATH); check it with `pytest tests/test_godot.py`.
- **Deeper combat (2026-12-23):** throwing coconuts, parry, a dodge that matters, throwers and chargers, cover, stage blood. See `docs/superpowers/specs/2026-12-23-reel-5-combat-design.md`. Hit sounds are still to be redone.
- **Go/No-Go check:** Does it look genuinely unique (oil-painted sprites in retro 3D), feel snappy at 60 fps, and feel fast to edit? If **yes**, commit to Godot. If **no**, pivot back to fake 2.5D raycaster in `pygame-ce`.

### Phase 2 — Shared Core Systems *(~1 week)*
- [ ] **`game_state.gd`:** Health, `mass` (0–100), stats, budget counter, Interval countdown timer, current reel, crew flags.
- [ ] **Unified `InputMap`:** Keyboard (`WASD`/arrows + `J/K/L/I/Q/Space/E/H/Esc`) **plus** full Xbox/PS/Steam Deck gamepad mapping.
- [ ] **`audio_mgr.gd`:** Separate `Master` / `Music` / `SFX` buses, stereo panning, music crossfade, dialogue ducking, mute.
- [ ] **`crew_talk.gd`:** Reusable portrait + scrolling column + choices + cue hooks (`zoom`, `thunder`, `dhan`, `laugh`, `phone`, `codec`).
- [ ] **Menus & Shipping Basics:** Pause, **Options** (volume sliders, fullscreen/windowed, basic controls), `"CUT! TAKE N"` retake card, minimal JSON save/checkpoint between reels.
- **Done when:** You can transition cleanly between two dummy reels, trigger dialogue, pause, adjust volume, save/load, and use a controller end-to-end.

### Phase 3 — Port Existing Slice (Reel 1 City + Reel 8 Base Brawl) *(~1.5–2 weeks)*
- [ ] **Reel 1 (GTA Vice City):** Decide city representation (see Risk #1 below), port driving/borrowing/ramps/traffic/extras/cow/husks/stunts/mini-map/wrecking 3 rented jeeps.
- [ ] **Reel 8 base (Tekken/Brawl):** Port combat (`light1-3`, `heavy`, `launch`, `dodge`, `style`, `special` punch dialogue), hit-stop, slow-mo, triple-angle replay, **fixing the combo/`THARU MAARU` overlap** from the pygame build.
- [ ] Swap in new HUD lettering for **Peppu Dishkyaoun (`HOT P` / `S.T.D.`)** + Producer budget counter.
- **Done when:** Reel 1 flows smoothly into a test fight with parity (or better feel) than the `pygame-ce` build.

### Phase 4 — Build the New Reels *(~3–6 weeks, keep each 2–5 min!)*
Build in **asset-reuse order** so each reel teaches you the next:
1. **Reel 2 — Crazy Taxi** *(reuses Reel 1 City):* Add giant floating overhead arrow, countdown timer, `+TIME` stunt bonuses, crew pickup/dropoff markers, and frantic walkie-talkie lines.
2. **Reel 3 — Metal Gear Solid** *(reuses Reel 1 City):* Desaturated `grade_toggle` shader, guard patrols + vision cones, cardboard fruit-crate hide, coconut throw distraction, `!` alert sting, codec dialogue variant, whispered Punch Dialogue.
3. **Reel 4 — Super Mario Bros.** *(2D side view):* Rooftop/catwalk plywood stage, jump/stomp physics, bouncing boom mics & umbrellas, `?`-blocks (tickets/idlis/`MASS`), cutout flagpole exit onto Moustache Bank roof.
4. **Reel 5 — GoldenEye 007** *(expands Phase 1 POC):* Gun-barrel iris intro, wristwatch pause gag, security cameras, non-lethal spy gadgets (flash-pistol, coconut decoy), keycard vault doors, steal BGM & Slow-Mo drives.
5. **Reel 6 — Doom** *(same 3D scene/kit as Reel 5):* Heavy-metal nadaswaram drop, fast circle-strafing arena, reacting bottom-center Peppu mugshot, Coconut Scattergun / Boom-Mic Cannon / Punch-Dialogue BFG.
6. **Reel 7 — Crash Bandicoot:** Coastal bridge running toward camera, giant flaming film reel/boulder chasing, lane dodge/jump/duck, **Style Spin** smashing fruit crates, jump **The Cow**, crash straight into Rocket Talkies at `00:01`.
7. **Reel 8 — Tekken Finale:** Upgrade ported Brawl with split health bars, round announcer (`"ROUND 1 — ACTION!"`), delayed rear `SubViewportTexture` cinema screen, Bawa's clapperboard `"CUT!"` interrupts, Double `MASS` colliding Punch Dialogues, letterbox-bar grab, **The Cow** cameo, ripping the leaked final page → launching Bawa into the scrolling End Credits.

### Phase 5 — Narrative, Audio & Juice Pass *(~1–2 weeks)*
- [ ] Write final dialogue for Reels 1–8 from [story/story.md](story/story.md) (consistent spelling: lock `Dishkyaoun` vs `Dishyaoun`).
- [ ] Bake new assets in `bake/`:
  - New portraits/variants: `Director Appa`, `Producer Panic`, `Fresh P`, `Bass Bawa` (can reuse `kesavan` in Act I + coatless/sharp variant in Act II/III), `Censor Officer`, Doom mugshot expressions.
  - New audio: Heavy-metal nadaswaram (Reel 6), stealth bassline + `!` sting (Reel 3), taxi arcade rush (Reel 2), mouth-SFX gag pack, `"ROUND 1 / ACTION / K.O."` announcer (synthesized or recorded), bass-heavy Bawa theme song.
  - New textures: Tileable oil-painted vault walls, plywood scaffolding, bridge planks, green-screen backdrop, cinema seats/carpet.
- [ ] Add `S.T.D.` / `HOT P` backlot posters + Epilogue sunrise lighting + Post-Credits stinger.

### Phase 6 — Demo First, Then Full Steam Launch *(~2–3 weeks)*
- [ ] **Ship a FREE demo before finishing all 8 reels to gold** — e.g., **Reels 1–3** (or **Reel 1 + Reel 5/6 teaser** = ~15–20 min) on **itch.io + Steam Demo / Next Fest**.
- [ ] Record 15-second clippable moments (Entry boom-mic slap, S.T.D. poster gag, MGS fruit-box `!`, GoldenEye gun-barrel → Doom nadaswaram drop, Crash Cow jump, Tekken End Credits launch) for Reddit/Shorts/Reels/streamers.
- [ ] Check Steam shipping items:
  - Standalone exports (Windows first; Linux/Steam Deck next).
  - Clean-PC test (no Python, no Windows fonts assumed).
  - Audit licenses (all fonts open-licensed, zero real trademarks/stars/titles).
  - Honest Steam AI disclosure if any AI-generated assets/copy ship.
- [ ] Polish remaining reels to **45–75 min** tight, replayable runtime (plus chapter/reel select + Arcade score attack!), launch at **$7.99–$11.99** with regional pricing.

---

## 5. Key Risks & Practical Decisions

1. **City representation (Reel 1–3): Painted 2D vs. Low-Poly 3D?**
   - *Option A (Fastest):* Keep the gorgeous baked `city/picture.jpg` + `occluders.json` in an isometric 2D scene for Reels 1–3. Zero art rebuild.
   - *Option B (Cooler camera swings):* Extrude boxes from `mass/city/layout.py` in Godot 3D and wrap them in oil-painted textures so **Crazy Taxi** can actually tilt/swing into a 3rd-person chase cam.
   - **Recommendation:** Start with **Option A** for Reels 1–3 (faster to ship the demo, preserves your best painting!), and only upgrade Reel 2 to 3D if Phase 1 proves low-poly oil-painted exteriors look just as strong.
2. **Scope creep across 8 genres:**
   - Rule: **Every non-core reel gets ONE iconic mechanic and lasts 2–5 minutes.** No inventory trees, no skill trees, no side quests, no 30-level campaigns.
3. **Asset bloat & RAM:**
   - Current `assets/` is **201.8 MB** (~471 MB decoded RGBA). Convert music to OGG, enable VRAM texture compression in Godot for 3D textures, and load each reel's big assets **per scene** (unload previous reel instead of preloading the entire game at boot).
4. **Sprite angle (found in Phase 0):** the city sheets were painted from 30° above. At head height people still pass, but vehicles show their roofs and sink into the floor. First-person and chase reels (2 if it goes 3D, 5, 6, 7) need eye-level sheets: `bake/eye.py` makes them from the same models (three sheets in about 90 s on 14 processes; `husk_eye`, `velu_eye`, `cow_eye` exist).
5. **One-bug carryover guard:**
   - Verify all baked sheets/paintings pass completeness checks before running `export_godot.py` (analogous to `REQUIRE_ART=1 pytest`).

---

## 6. First 3 Concrete Tasks to Start Today

1. Run **Godot 4** and verify it launches cleanly on this machine.
2. Write `bake/export_godot.py` (copy sprites/paint/faces/ui + convert `music_*.wav` → `.ogg` + copy open fonts).
3. Build the **Phase 1 weekend POC**: one low-res oil-painted 3D hallway using `velu_city` + `husk_brawl` billboards, keyboard + gamepad move, and a single `MASS` Punch Dialogue blast.
