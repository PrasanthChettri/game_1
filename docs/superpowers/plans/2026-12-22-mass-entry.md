# MASS ENTRY: plan for parallel agents

**Goal:** turn the running skeleton into the slice described in `docs/superpowers/specs/2026-12-22-mass-entry-design.md`.
**Architecture:** contracts are done and tested. Each agent owns some files and fills them in; everyone else's work appears as stand-ins until it lands.
**Tech:** pygame-ce 2.5.8 (game), numpy (offline baking only), pytest.

---

## Rules for every agent

**Read first:** the design spec, `CONTEXT.md` (use its words), `mass/cast.py`, `mass/scene.py`, then the files your brief names.

1. **Edit only the files your brief says you own.** Eleven other agents are working in this folder right now. If a shared file (`mass/cast.py`, `scene.py`, `ui.py`, `fx.py`, `assets.py`, `audio.py`, `script.py`, `story.py`, `app.py`, `iso.py`, `slowmo.py`, `city/layout.py`, `bake/sdf.py`, `oil.py`, `stage.py`, `sheet.py`, `rig.py`, `dress.py`, `tools/`, `tests/conftest.py`, `test_core.py`, `test_playthrough.py`) has a bug or lacks something, work around it in your own file and say so in your report. New helper files are fine inside the folder you own.
2. Never leave your files broken: others import them. Write complete, working versions.
3. Python is `.venv/Scripts/python.exe`, run from the project root. **No installs, no downloads, no git, nothing outside this project and your scratch folder.** Do not delete files you did not create. Stop only processes you started.
4. **Speed:** at most 3 worker processes at a time, `OMP_NUM_THREADS=1`, under about 2 GB a process: twelve agents share 28 threads and 32 GB. Aim for commands under a minute; while iterating, bake one frame or one animation, not the sheet. Run anything longer in the background.
5. **Look at your work.** Save test images to your scratch folder and open them with the Read tool. Judge them hard, fix, repeat. Art that has not been looked at is not done. Look at game-size (1x) as well as enlarged.
6. Game code: use a seeded `random.Random`, never the clock, inside `update`, or the playthrough test becomes flaky. `enter()` also runs after a pause or a talk, so it must not reset anything. Keep pytest to a few seeds and seconds; put long seed sweeps in a script that runs seeds in parallel. Measure speed with `time.process_time`, since the machine is busy; it will be measured again when it is quiet.
7. `tests/test_assets.py` checks whatever has been baked. If the playthrough fails inside someone else's scene, report it, do not fix it. A sheet may be half replaced for a moment while its owner bakes: just run again.
8. Code style: short modules, plain names, docstrings that say what a caller needs. No speculative options.
9. Report back in under 300 words: what is finished, what you checked and how, known flaws, and anything a shared file needs.

## Art direction (all bakers)

Chennai hand-painted cinema banner meets Disco Elysium: confident, visible brush strokes; big simple planes of light and dark; **shadows are violet, teal or wine, never black or grey**; light is hot and low. Skin takes odd colours: orange and pink in the light, teal and violet in shadow. The world is dusty, sun-bleached and a bit muted (ochre, terracotta, faded turquoise) so that **Velu's yellow, teal and red, the signs, and the action pop**. Silhouettes must read instantly at game size. Exaggerate shapes; caricature with affection.

The look to match: Velu in `bake/velu.py`, the street in `SCRATCH/street.png` (made by `SCRATCH/street.py`), a whole screen in `SCRATCH/mock.png`. (`SCRATCH` is given in your prompt.)

Never: real actors' likenesses or film titles, gods, temples or religious symbols, party symbols, caste marks, mockery of any community, weapons beyond sticks and coconuts, blood, or sexualised figures. Everyone has a warm brown skin tone of some kind (`dress.SKINS`), under the paint.

Indian-script signs: **always** use `mass.ui.sign_font(language, size)`; a plain font scrambles the letters silently. Only use words you are certain are spelled correctly, keep them short, and look at the result.

---

## Agent VELU: the hero
**Owns:** `bake/velu.py`, sheets `velu_city`, `velu_brawl`. **Read:** `bake/rig.py`, `dress.py`, `sheet.py`, `sdf.py`.
Animate Velu for every animation in `cast.SHEETS`. Keep the costume; you may refine the model (bigger chest, better hands, towel and lungi that swing with the motion, a bolder silhouette).
- Poses carry the comedy. Strong lines of action, held key poses, wind-up and follow-through. Heavy hits overshoot absurdly. Use `rig.mix` between key poses with uneven spacing, never even in-betweens.
- `contact` frames in the contract must be the extended, hitting pose.
- `run` (city): chest out, big strides, towel flying. `idle`: slow breathing swagger, a thumb at the moustache. `style` (both): flips the towel, twirls the moustache, adjusts the aviators, ends pointing at the sky; it must read at 60 px. `roll`/`dodge`: a spin, not a somersault with broken limbs. `tumble`: spinning in the air, anchored so the body turns about its middle at 0.95 m.
- Brawl: `light1` slap, `light2` backhand, `light3` high kick, `heavy` huge haymaker with a full body turn, `launch` rising uppercut, `special` plants his feet, folds the lungi, sweeps an arm and points at the viewer with a raised finger, holding the last pose. `win`: folded arms, slow nod. `fall` ends flat on the ground; `getup` starts there.
**Done when** both sheets are baked, their contact sheets look right in all headings, and frame counts match the contract.

## Agent FOES: the Husk Boys and Kesavan
**Owns:** `bake/foes.py`, sheets `husk_city`, `husk_brawl`, `tank_brawl`, `kesavan_brawl`, `kesavan_rage_brawl`. **Read:** as VELU, plus `bake/velu.py`.
- **Husk Boys** wear half a coconut shell as a helmet (hairy brown husk, a tuft on top), a moss-green shirt or a banian, a folded brown lungi, and carry a stick. `husk` is wiry and twitchy, `tank` is enormous and round with a tiny shell on a big head. Expressive, silly, never frightening. Their colours are husk brown and moss green so they never blur with Velu.
- **Coconut Kesavan**: a mountain of a man, about 2.2 m. Bald as a coconut with three tufts like a coconut's three eyes, a moustache of magnificent width, dark glasses, thick gold chains, a huge belly under an open white shirt, a white veshti with a gold border to the ankles, coconut-shell knuckledusters. In `rage` the shirt bursts and flies off; `kesavan_rage_brawl` is the same man shirtless (belly, chest hair, chains).
- `attack`: frames 0-4 are a huge, readable wind-up; frame 6 lands. `throw`: a cricket-bowler wind-up letting go at frame 7. `windup`: scrapes a foot like a bull. `charge`: belly first. `stomp`: knee to chest, slams at frame 6. `dazed`: wobbling, knees together. `laugh`: hands on belly, whole body shaking. `tumble`: spins about the body's middle at 0.95 m with limbs flung wide. `down`: flat out. `taunt`: beckoning, thigh-slapping. `fall` ends flat on his back, belly up.
**Done when** all five sheets are baked, checked and match the contract.

## Agent EXTRAS: townspeople and the cow
**Owns:** `bake/extras.py`, sheets `man_city`, `woman_city`, `student_city`, `uncle_city`, `kamala_city`, `cow_city`. **Read:** as VELU, plus `bake/velu.py`.
- `man`: shirt and white veshti. `woman`: bright cotton sari, jasmine in a bun, handbag. `student`: uniform shirt, backpack, spectacles. `uncle`: pot belly, checked shirt, trousers pulled very high, umbrella or newspaper. Clearly different silhouettes and colours from each other, Velu and the Husk Boys.
- `tumble` is joyful, arms wide, spinning about the body's middle at 0.95 m above the anchor. `land`: gymnast's finish. `cheer`: jumping, arms up, whistling.
- `kamala_city`: Kaapi Kamala, a solid no-nonsense woman of fifty in a teal sari and apron, pouring coffee from tumbler to tumbler a metre apart in a long arc. One heading, facing down-left (+y), standing behind a counter (her legs are never seen).
- `cow_city`: a big, serene white-grey zebu cow with a hump, painted horns and a bell. `idle` chews and flicks an ear. She must look immovable.
**Done when** all six sheets are baked, checked in all headings and match the contract.

## Agent PROPS: small things and explosions
**Owns:** `bake/props.py`, sheets `props`, `fx`, `brawl_props`. **Read:** `bake/sheet.py`, `sdf.py`, `oil.py`, `mass/cast.py`, `assets.py`, and `mass/fx.py` for how `fx` frames are used.
- `props`: as named in the contract. `cart`: a four-wheeled wooden pushcart heaped with fruit under a cloth. `cart_broken`: the same, flattened. `pots`: a stack of clay pots.
- `fx` (pixels, centre-anchored, draw these as brushwork): `boom` a rolling film fireball about 320 px with orange, magenta and violet smoke; `dust` about 90 px; `smoke` about 110 px; `hit` a jagged painted impact star about 150 px; `fire` about 60 px. These appear constantly, so make them lovely. They can be built from sdf blobs or drawn as strokes, then through `oil.paint`; put them through `sheet`'s cache format or write the atlas in the same format.
- `brawl_props` are centre-anchored: `coconut` whole and husky, `half` broken open with white flesh, `shell` a helmet flying off.
**Done when** all three sheets are baked, looked at over both light and dark ground, and match the contract.

## Agent VEHICLES
**Owns:** `bake/vehicles.py`, sheets `auto`, `lorry`, `jeep`, `sedan`, `bus`. **Read:** as VELU, plus `mass/city/layout.py`.
Build each from rounded boxes, rods and tubes at the exact sizes in `cast.SHEETS` (length along +x, wheels on z=0, centred). Bake with `camera="vehicle"`.
- **auto**: three wheels, yellow over green, black canvas top, open sides, a slogan on the back. `velu` has Velu at the handlebar, elbow out, towel flying (import his model from `bake/velu.py`, seated pose); `drive` has a driver in khaki; `empty` has nobody.
- **lorry**: a decorated goods lorry in orange, blue and yellow with painted panels, tassels, HORN PLEASE on the back. A glorious thing. **jeep**: the Husk Boys' white utility vehicle, coconuts piled on the roof rack, brown stripe. **sedan**: a rounded 1960s-style saloon. **bus**: a red and cream town bus with a row of windows and a destination board.
- Lettering: `sdf.Model.box` takes a colour function of local points, so a drawn image can be sampled onto a panel.
- `shadow` is made for you by `sheet` (it calls `build("shadow", 0)` and needs the normal model back). `flip`: 16 frames of one full, wild barrel roll about the long axis with some pitch, lifted so it turns about the vehicle's middle; add spinning wheels. `wreck`: crushed, scorched, wonky wheels.
**Done when** all five sheets are baked, checked in at least 8 headings, and match the contract.

## Agent WORLD: the painted city
**Owns:** `bake/city.py` (split into more `bake/city_*.py` if it grows), `assets/city/`. **Read:** `bake/stage.py`, `oil.py`, `sdf.py`, `mass/city/layout.py`, `mass/iso.py`, `SCRATCH/street.py`, `street.png`, `preview.png` (a block-out of the whole district).
Paint `assets/city/picture.jpg`, 6144x3456, from `layout.py`. Camera: `Ortho(sdf.ISO, size, CITY_SCALE, iso.OX, iso.OY)`; a crop is the same camera with the origin moved.
- **Footprints, heights, ramps, palms and roads are fixed** (physics uses them). Everything on, in and around them is yours. Keep decoration that people would bump into within 0.4 m of a wall, or flat on the ground.
- Buildings are full of life: stained pastel walls, balconies with washing, shutters, tiled roofs, water tanks, dish antennas, tangled wires, painted wall adverts, name boards using the names in `layout.py`, film posters for Voltage Star. The cinema gets an extravagant facade with a giant hoarding; the `cutout` is a 9.5 m painted figure of Velu. The stall's open counter faces the road on its +y side, with a bench, a boiler, hanging bananas and a warm bulb; Kamala's sprite stands inside at (73, 88.3), so leave that space open and export the stall as **two** occluders: the back wall and shelves (box ending at y <= 87.4) and the counter, roof and front posts (box from y 89.3 to 90.2). Otherwise the stall is drawn over her. The godown is a big corrugated shed with a gate on its +x side, coconuts everywhere and Kesavan's face on a sign.
- Ground: worn asphalt with patches, zebra crossings, faded lane dashes, paved footpaths with broken slabs, red earth, kolam patterns at doorsteps, puddles, tyre marks. The empty blocks need interest that is flat or very low: paddy fields in the west, red chillies drying on mats, a cricket pitch and bunting in the south, fishing nets, boats and foam on the beach, a sea with real colour. Ramps must look climbable and inviting.
- Fix what was wrong in `street.png`: flat ground had too many small, busy strokes (use broader, calmer strokes there, fine ones on signs and edges), the earth was too orange, palm fronds were stubby.
- The four coconut or fruit piles, crates, carts, pots and parked vehicles in `layout.py` are sprites: do not paint them.
- **Memory:** one `Stage.render` at a time; measure a quarter-size one first. Only you may go up to 5 GB, in that one process. Parallelise the painting (`paint_big`), not the rendering. The shadow map is cached on the Stage.
- **Occluders:** for each building, palm and anything else tall, cut its pixels out of the finished painting with a slightly soft mask to `assets/city/occ/<n>.png`, and list them in `assets/city/occluders.json` as `{"img": "occ/3.png", "x": left, "y": top, "box": [x0, y0, x1, y1], "h": height}` (picture pixels; metres). The game redraws these over anyone standing behind them.
**Done when** the picture and occluders exist, you have looked at the whole and at 1280x720 crops of every landmark, and no seams, wrong scripts or floating objects remain. Save a good early version of the picture as soon as you have one; others are waiting to see it.

## Agent SETS: stages for the brawl and the story
**Owns:** `bake/sets.py`; paintings `godown`, `godown_near`, `bazaar`, `reveal_foot`, `reveal_hand`, `flashback`, `twin`. **Read:** `bake/stage.py`, `oil.py`, `sdf.py`, `dress.py`, `velu.py`, `SCRATCH/street.py`.
These are the pictures the camera lingers on, so compose them like oil paintings: one strong light, deep coloured shadow, depth in layers.
- `godown` (2400x720): inside Kesavan's coconut godown at dusk. Mountains of coconuts, sacks, a weighing scale, a parked lorry's tail, ropes, hanging bulbs, corrugated walls, shafts of dusty orange light through holes in the roof against violet and teal dark. **Fighters stand between y=470 (back) and y=678 (front) and are about 300 px tall, at 150 px per metre**, so the floor must run from about y=440 to the bottom, uncluttered and mid-toned; keep busy detail above. Every 1280-wide slice must work.
- `godown_near` (2700x720, transparent): dark, soft, out-of-focus silhouettes framing the front: hanging ropes and bulbs at the very top, coconut heaps and crates along the bottom 70 px only. It scrolls faster than the rest. Nothing may cover the fighters.
- `bazaar` (1920x720): a narrow market street at golden hour, seen side-on: shops with awnings, banana bunches, film posters, wires, haze at the far end. Paint a fruit pushcart into the scene around x=1050 to 1250, standing behind the actors' strip: the Husk Boys are bullying its owner, who is only heard. Actors stand at y=560 to 660, same scale, so keep that strip clear.
- `reveal_foot`, `reveal_hand` (1280x720): heroic extreme close-ups for the entry. A sandalled foot landing in a puddle with frozen splash; a fist closing, gold bangle flaring in the sun. Expressive, almost abstract backgrounds.
- `flashback` (1280x720): sepia and rose. Rain, a leaking tiled roof, pots catching drips, Amma's back and a small boy by a lamp, one idli between them. Played completely straight.
- `twin` (1280x720): a dim room, one hanging bulb, a huge steel vessel of idli batter, and a man in a white suit seen from behind or half in shadow, with Velu's quiff and an even bigger moustache in silhouette.
**Done when** all seven exist at the right size and hold up at full size.

## Agent FACES: portraits and poster art
**Owns:** `bake/faces.py`; paintings `face_*` (11), `title`, `logo`, `reveal_hair`, `reveal_face`. **Read:** `bake/dress.py`, `velu.py`, `oil.py`, `sdf.py`, `mass/script.py` (who they are and what they say), `mass/ui.py`.
Expressionist oil portraits in the spirit of Disco Elysium and Chennai banner painters. This is the art people will remember.
- `face_velu`, `kamala`, `amma`, `kesavan`, `husk`, `twin` (460x600, transparent, loose brushy edges, head and shoulders, three-quarter view): model a detailed head in sdf (brow, eyelids, nose, lips, wrinkles, hair masses), light it dramatically, then paint with big strokes and **strong non-local colour** (map light to dark through orange, rose, viridian, violet). Splash abstract colour behind the head. Each needs a clear feeling: Velu smouldering, Kamala unimpressed (fifty, grey streak, sari), Amma heartbreakingly kind (sixties), Kesavan gloating, the Husk Boy confused under his shell, the twin a colder Velu with a much bigger moustache and a white collar.
- `face_logic`, `mass`, `sentiment`, `bgm`, `physics` (460x600, transparent): Velu's inner voices as near-abstract figures. Logic: a thin blue clerk dissolving at the edges. Mass: a golden blaze with sunglasses. Amma Sentiment: a rose-red hand offering an idli, or a heart like a steamer. Background Score: a violet figure whose head is a drum and horn. Physics: a tired green government officer buried in files, an apple mid-fall.
- `title` (1280x720): the film poster. Velu huge, chest up, looking past us; Kesavan's face looming in the sky; a flying auto, an exploding lorry, coconuts raining, the cow calm in the middle of it all. Leave the lower left 560x300 fairly quiet for the menu and the upper left for the logo.
- `logo` (900x360, transparent): MASS ENTRY as carved, cracked, painted 3D lettering with a lightning bolt, fit for a film of 1995.
- `reveal_hair` (1280x720): the quiff from behind, wind-blown, sun flaring through. `reveal_face`: the full face, aviators reflecting an explosion, moustache magnificent, space at the right for a name card.
**Done when** all fifteen exist at the right size and each reads at half size as well as full.

## Agent CITY: the open street
**Owns:** `mass/city/` except `layout.py`; `tests/test_city.py`. **Read:** `mass/fx.py`, `ui.py`, `assets.py`, `audio.py`, `slowmo.py`, `iso.py`, `script.py`, `city/layout.py`, `tools/bot.py`, `tools/shots.py`.
Replace the stub `City`. Keep `City(hero, goals, on_goal)`, `.hero` (story.py reassigns it), `.you`, `.riding`, `.goal`, `.target()`, `.nearest_ride()`; the bot uses them. The scene is re-entered after talks and after the brawl.
**Feel comes first: every collision should be funny.**
- *On foot:* screen-relative 8-way movement (`iso.push`), quick to start and stop, about 5.5 m/s. `light` slaps, `heavy` sends people twice as far, `launch` sends them straight up for a long time. Launched people `tumble` with low gravity and a shadow on the ground. `dodge` rolls. `style` earns mass, more for each extra within 9 m (they stop, `cheer`, confetti flies).
- *Vehicles:* arcade handling. Keys give the direction you want; the vehicle turns towards it at a rate that depends on speed; sideways grip is high, and low with the handbrake, so it drifts. The auto is twitchy (top about 15 m/s), the lorry slow to start but unstoppable, the jeep fast; sedans and buses in between. Several circles along the length make a good collision shape. Ramps give real air time in low gravity with slow motion, speed lines and a notice; landing bounces and shakes. Velu's vehicle always wins an argument: what it hits at speed goes flying with the `flip` animation and ends as a `wreck` with `boom`, fire and smoke.
- *Borrowing:* `use` near any vehicle; the driver hops out and thanks him. Leaving a moving vehicle means rolling out while it carries on and explodes. Anything that blows up within 14 m while Velu walks away from it scores `no_look`.
- *Extras* (about 26) stroll the footpaths, dive clear of vehicles most of the time, and when hit fly, `land`, `cheer`, bark and walk on. *Traffic* (10 to 14) keeps left in its lane, turns at junctions, stops for obstacles, honks, and re-enters from beyond the picture. *The cow* cannot be moved: a vehicle that hits her stops dead and Velu sails over her; the score is kept (`stats["cow"]`, `script.COW`).
- *Traffic must never jam for good:* cows stand on road centre lines and parked vehicles at the kerb, both just clear of the lanes; traffic and jeeps keep to lanes (`layout.route` already does) and go round or reverse if blocked.
- *Husk Boys* appear once the `jeeps` goal starts: up to two jeeps at a time chase along `layout.route`, ram, and drop husks who attack on foot one at a time. Jeeps are flattened by ramming, by landing on them, or by `heavy`/`launch` on foot for 25 mass (he slaps a jeep into the sky). A jeep that hits the cow is wrecked and counts. One or two still chase during the `godown` goal. When Velu's health runs out: a short "CUT!" and he is back at the stall, health full, mass halved.
- *Smashing* carts, crates and pots throws `props` sprites and bits everywhere and barks.
- *Drawing:* camera follows with look-ahead, clamped to the picture; only draw what is near. Sort by depth; use `assets/city/occluders.json` (see WORLD) to redraw buildings over anyone behind them: a point is in front of a box if x >= x1 or y >= y1, or if it is flying higher than the box. When Velu is hidden show a tinted silhouette. Cope with the file not existing yet. Kamala's sprite stands at (73, 88.3).
- *HUD:* objective on a swash top left; a painted arrow and distance towards the target; small map from the city painting, top right, with dots; mass meter (`prompt=""`: there is no punch dialogue in the city); health; context prompts; one-line teaching hints the first time each thing is possible. After the last goal, `script.ROAM`.
- Keep `hero.stats` up to date (`launched`, `highest` in metres, `borrowed`, `cow`, `style`).
**Tests:** you can walk to the stall; borrow, drive and leave a vehicle without ending inside a wall anywhere on the map; the cow never moves; a ramp gives over a second of air; a hit extra ends up on their feet; three wrecked jeeps complete the goal; the bot finishes all three goals within 6 simulated minutes (3 seeds in pytest, 10 or more in your sweep); `update` averages under 3 ms and `draw` under 8 ms headless.
**Done when** those pass, `tests/test_playthrough.py` passes, and you have looked at screenshots of driving, a launch, a flip, the cow, an explosion and Velu behind a building.

## Agent BRAWL: the fight
**Owns:** `mass/brawl/`, `tests/test_brawl.py`. **Read:** `mass/fx.py`, `ui.py`, `assets.py`, `audio.py`, `slowmo.py`, `script.py`, `cinema/talk.py` (constructor only), `tools/bot.py`, `tools/shots.py`.
Replace the stub `Brawl`. Keep `Brawl(hero, fight, on_done)`, `.hero`, `.you.x/.y`, `.foes` (each `.x .y .alive .threat`; `threat` = about to hit). Call `on_done(FightResult(won, hero))` exactly once.
Space: x in metres 0 to 16 (150 px each); depth y 0 (back) to 1.6 (front); height z. Feet are drawn at `(x*150 - scroll, 470 + y*130 - z*150)`. Backdrop `godown` scrolls 0 to 1120 px; `godown_near` (2700 wide) scrolls faster so both reach their ends together. Draw back to front by y, with a soft shadow under everyone.
**Feel comes first: hit-stop, shake, `hit` sprites, slammed noises (`script.NOISE`), bodies that fly far too far.**
- `light` x3 chains (slap, backhand, kick); `heavy` sends a foe spinning across the arena, bowling others over and bouncing off the ends; `launch` sends one up, and `light` keeps juggling them for as long as you can (gravity is low, foes comment on it); `dodge` has i-frames, and a dodge at the last instant gives slow motion and mass; `style` is risky and pays well, more with foes near, and some foes stop to watch; `special` at 100 mass is the **punch dialogue**: time stops, the screen darkens to violet, Velu's portrait slides in, a line from `script.PUNCH_DIALOGUES` lands word by word (capitals slammed huge), then a shockwave throws everyone. This is the best moment in the game. Buffer inputs by about 0.12 s; let hits cancel into dodge.
- *Husk Boys attack one by one* (at most two in wave 2). The rest circle and `taunt`: that is the joke, so make it obvious. Wind-ups are clear. The tank shrugs off light hits. Wave lines from `script.WAVE_LINES`. Velu recovers 20 health between waves.
- *Kesavan:* `Talk(script.BOSS_INTRO, behind=self, then=lambda: self)` before the fight and `BOSS_RAGE` at half health with the `rage` animation. Attacks, all with fair tells: `throw` (coconuts arc in; hitting one sends it back for big damage and dazes him), `charge` (sidestep it and he hits the wall, dazed), `stomp` (shockwave on the floor, coconuts fall on marked spots), `laugh` when he hurts Velu (free hits). Armoured except when dazed or recovering. Phase two is faster and doubles up.
- *The end:* the last blow freezes, replays three times with `script.REPLAY` captions at different zooms, then he flies up through the roof, light falls in, coconuts rain, he lands on `fall`, says `BOSS_DOWN`, `win` pose, confetti, `script.FINISH`.
- HUD: Velu's face, health, boss bar with name, mass meter, combo count with `script.COMBO`, key hints during the first wave.
- Tune so a first-time player usually wins within three takes.
**Tests:** every foe can be reached and beaten; nobody leaves the arena; a dodge avoids a hit; a reflected coconut hurts Kesavan; the punch dialogue empties mass and hits everyone; losing reports `won=False` once and winning `won=True` once; over 20 seeds in your sweep (3 in pytest) the bot (skill 0.8) wins 50 to 95 per cent of fights in 60 to 240 simulated seconds and never gets stuck; `update` under 2 ms, `draw` under 9 ms headless.
**Done when** those pass, `tests/test_playthrough.py` passes, and you have looked at screenshots of a combo, a juggle, the punch dialogue, each boss attack, the replay and the ending.

## Agent CINEMA: title, entry, talk, interval
**Owns:** `mass/cinema/`, `tests/test_cinema.py`. **Read:** `mass/script.py`, `story.py`, `app.py`, `ui.py`, `fx.py`, `assets.py`, `audio.py`, `slowmo.py`, `cast.py`, `tools/shots.py`, `SCRATCH/mock.png`.
Replace the stubs; keep every constructor and the `loading(screen, share)` function as `story.py` and `app.py` use them. `confirm` always advances and never skips two things at once; holding it for a second skips a cinematic.
- **Loading / Certificate:** `script.LOADING` jokes with a painted bar; the certificate as a yellowed, stamped, slightly crooked document (clearly a joke board, not a copy of a real one).
- **Title:** `title` painting drifting slowly with dust and light, `logo`, menu with a brush-stroke cursor, controls page built from `script.CONTROLS` with key caps, quit (raise `SystemExit`).
- **Entry:** the showpiece, 30 to 40 seconds. On `bazaar` with `husk_brawl`, `velu_brawl` sprites: letterbox, the place card, Husk Boys torment a cart, the dialogue, the wind rises (papers, dust, everything slows), then the reveals: each `reveal_*` painting punched in with a flash, a zoom and a `dhan`, captions deadpan, faster and faster. Freeze on the face, name card, rows of audience heads in silhouette along the bottom throwing confetti and whistling. Back to the street for a playable moment: `ui.key` shows `light`; one slap launches all three over the rooftops, each leaving a twinkle. Then his line.
- **Talk:** inspired by Disco Elysium. Painted column on the right with history scrolling up, newest at the bottom; names in coloured capitals; inner voices in italics with their `[check: result]` tag and their portrait; a large portrait of the current speaker on the left that slides and breathes, over `behind` darkened; text types out with `typewriter`, `confirm` completes it, then advances; `Choice`s as numbered orange lines picked with up/down and confirm or 1 to 3. Do all `Line.cue`s: `zoom` is three quick punch-ins on the portrait with thunder and lightning, `flashback` cross-fades to that painting in sepia and `back` returns, `phone`, `pour`, `laugh`, `dhan`, `thunder`. When `behind` is a live scene do not update it.
- **Interval:** projector flicker, INTERVAL in five scripts (`ui.sign_font`), stats counting up, notes, menu. `twin` painting for the last lines of `INTERVAL_CALL` (the `unknown` and `twin` speakers).
- **Retake:** a clapperboard with the take number, the director's lines. **Pause:** resume, controls, mute, back to title is not needed, quit.
**Tests:** every scene can be reached, advanced and left with `confirm` alone; each choice in `BRIEFING` works; one press never skips two lines; no text overflows its box for any line in `script.py`; the `Pause` scene returns to the scene it covered; `draw` under 8 ms.
**Done when** those pass, `tests/test_playthrough.py` passes, and you have looked at every screen, including each beat of the entry.

## Agent SOUND
**Owns:** `bake/audio.py`, `assets/audio/`, `tests/test_audio.py`. **Read:** `mass/cast.py` (`SOUNDS`, `LOOPS`, `MUSIC`), `mass/audio.py`, `mass/script.py`.
Synthesise everything with numpy to 16-bit WAV, 44.1 kHz (music stereo; effects mono is fine), named `<name>.wav` and `music_<name>.wav`.
- Effects: big, daft, analogue. `slap` and `punch` are the classic over-dubbed film "dishyum"; every `whoosh` is unreasonable; `dhan` is the orchestral stab after a reveal; `laugh` is a formant-synth villain; `horn_lorry` is a musical multi-tone horn; `cheer` and `whistle` are a cinema crowd on first day first show; `meter_full` announces a punch dialogue. Engines are seamless loops.
- Music, seamless loops of 25 to 60 s, built around South Indian film percussion: kuthu grooves (fast 6/8 folk drumming with parai- and thavil-like hits, layered claps, chanted "hey!"), nadaswaram-like reed leads with slides and shakes, bass, brass stabs. Original melodies only. `title` heroic; `street` strolling and sunny; `chase` frantic; `stall` gentle veena-like plucks and flute; `brawl` heavy kuthu; `boss` slower, menacing, huge drums; `interval` cheesy lounge.
- Nobody can listen to it for you, so measure: no clipping, similar loudness within each group (music about -18 dBFS RMS, effects peaking near -3 dBFS), loop ends that join without a click, spectrograms you have looked at, tempo and pitches as intended.
**Tests:** every name in the contract exists, is the right format and length, does not clip, is not silent, and loops join smoothly.
**Done when** those pass and total size is under 60 MB.
