# Reel 5: deeper combat

Approved 2026-12-23. Still the Phase 1 proof of concept: the same corridor, not a full mission.

**Problem.** A bot that mostly mashes slap clears the corridor in 42-49 s and ends with 92-100 health.
Nothing needs a defence, and nothing can be done from further than an arm's length.

## Peppu

| Action | Mouse and keys | Keys only | Pad |
|---|---|---|---|
| Throw | left click (hold to go on) | U | RT |
| Parry | right click | O | LB |
| Slap / heavy / launch | E / Q / R | J / K / L | X / Y / B |
| Dodge | Space | Space | A |
| Punch dialogue | F | I | RB |

- **Throw.** The left hand, while walking or running. Aimed left and right by the crosshair; height is found for him.
  Grey film: one whole coconut, and a Husk Boy who has not noticed Peppu is out cold at once, quietly.
  Golden film: five half shells in a fan. Each throw costs one coconut. He starts with 3 and can carry 8.
- **Coconuts come from** a parry (1), a knockout by hand (1), and a smashed crate, which leaves a heap of 3 on the floor.
- **Parry.** 0.24 s, only against what is in front of him; a miss leaves him open until 0.60 s. A stick swing: the foe is
  dazed. A coconut: it goes back to whoever threw it and knocks him out. A charge cannot be parried.
- **Dodge.** A longer dash that the camera leans into. Passes through all three attacks. In the last instant: slow motion and mass.
- A foe in the air takes extra from a coconut. A **dazed** foe takes double from anything.

## Foes

- **Husk**: walks up and swings. Yellow `!`.
- **Thrower**: keeps 5 to 9 m away, needs a clear line, throws coconuts that can be seen coming. Yellow `!`.
- **Charger**: stops, red `!!`, then runs in a line. Slaps and coconuts do not stop him. Whether he meets a wall or
  runs out of breath, he ends up dazed.
- Throwers wait for their own turns, so there can be a coconut in the air during a swing.
- In the grey film guards look one way, or turn about; Peppu can come up behind them.
- Crates stacked two high are cover. Two of the foes' coconuts, or one blow of Peppu's, break one crate.

## On the screen

- No control prompts during play. (Pause and the end card still say which key goes on.)
- No words when a blow lands: no DISHYUM, STRIKE, TOINGG, FRESH JUICE or MISSED, and no quips from whoever was hit.
  The warnings stay, because they are how attacks are read. So do the crew's radio and the punch dialogue itself.
- **Blood**: bright red and plainly fake, like paint. A burst and drops at each blow, and splats that stay on floor and
  walls. It keeps its colour in the grey film. Never from extras, the cow or crates.
- A crosshair and the number of coconuts.

## Done when

1. `godot/tests/rules.gd` passes: parry in time, too late and facing away; a returned coconut meets its thrower; a dodge
   goes through a coconut; a charge ignores a parry and ends dazed; a hit in the air counts extra; no coconut passes through a
   wall, a crate or a foe at a low frame rate; nothing is thrown at zero; an unaware guard drops at once and the next stays unaware.
2. A bot that only slaps loses at least 5 of 6 seeds. A bot that uses everything wins 6 of 6 and is hurt on the way.
3. Before and after films have been looked at, in both halves.

Left out: a tank, a painted coconut gun, the gun-barrel intro, gadgets, new hit sounds (later, as the user asked).

## Order

Controls and words out, blood, coconut, thrower, parry, charger, layout, bot, tuning.
