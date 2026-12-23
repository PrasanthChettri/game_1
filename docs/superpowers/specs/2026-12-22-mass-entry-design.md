# MASS ENTRY: design of the first slice

A 2.5D open-street action comedy in pygame-ce. You are Voltage Star Velu, hero of an over-the-top South Indian action film, in the invented town of Kuzhambupuram. Saints Row's freedom, Disco Elysium's brush.

## Decisions
| Topic | Decision | From |
|---|---|---|
| Camera | Painted isometric city; side-on brawls with depth lanes | User |
| Scope | Small slice: one district, a handful of vehicles, one mission, one brawl with a boss | User |
| Art | Oil-painted, inspired by Disco Elysium and hand-painted Chennai cinema banners. All made in code | User, approved |
| Engine | pygame-ce 2.5.8 on Python 3.14, 1280x720, 60 updates a second. numpy only offline, to bake art and sound | `pygame` has no build for 3.14 |
| Tone | Parody of genre habits (physics, entries, punch dialogues, fruit carts, the villain's laugh). No real stars or film titles; no jokes about caste, religion or accent | Assumption, stated to user |
| Harm | Extras are never hurt. Husk Boys fly, land and complain | Assumption |

Out of scope for this slice: police or wanted level, guns, shops, saving, gang territory, a second mission, gamepads.

## The slice, start to end
1. **Title**, then the parody **certificate**.
2. **Entry**: Husk Boys cancel chutney in the bazaar. Wind. Velu is revealed one body part at a time, freeze-frame, title card, then the player's one slap launches three men.
3. **City, goal 1**: walk to Kaapi Kamala's coffee stall.
4. **Talk**: Kesavan has locked up every coconut; Velu's Amma ate a dry idli. His inner voices interrupt.
5. **City, goal 2**: flatten three Husk jeeps, by ramming, ramps, or slapping them.
6. **City, goal 3**: get to the godown by the beach.
7. **Brawl**: two waves of Husk Boys who attack one by one, then Coconut Kesavan in two phases. The last blow replays from three angles.
8. **Phone call** and twin twist, then the **INTERVAL** card with stats. After it, free roam.
Losing a brawl gives a "one more take" card and restarts the brawl as it began.

## What ties the two modes together
One **mass** meter. In the city: style (more with extras watching), launches, near misses, air time, wrecks, walking away from an explosion without looking back. In the brawl: hits, style, perfect dodges. At 100, a **punch dialogue** flattens the room. It carries over from city to brawl.

## Structure
- `mass/`: the game. `scene.py` holds the seams (Scene, Hero, Fight, FightResult, Goal). `story.py` is the only place that knows scene order. `cast.py` is the contract for every sprite, painting and sound.
- `bake/`: offline tools. `sdf.py` ray-marches soft 3D models, `rig.py` poses them, `dress.py` clothes them, `stage.py` builds sets, `oil.py` paints strokes, `sheet.py` packs sprites.
- `assets/`: what `bake/` made. Missing files get labelled stand-ins, so the game always runs.
- `tools/bot.py` plays the game through the same named actions as the keyboard.

Game time is separate from real time (`slowmo.py`) for slow motion and hit-stop. Logic never needs a window.

## Done means
- A bot plays from the title to the interval headless, by winning the fight. Losing leads to a retake and back in.
- Every sheet, painting and sound in `cast.py` exists and matches its contract.
- Screenshots of every scene have been looked at, including mid-launch and the punch dialogue.
- In a real window the city and brawl hold 60 frames a second on this machine.
- `run.bat` starts the game from a clean checkout.
