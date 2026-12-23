# Glossary

Words this project uses, and the ones it avoids.

- **Mass**: crowd-pleasing swagger, 0 to 100. Filled by style and stunts in the city and the brawl, emptied by a punch dialogue. Not weight. (Avoid: energy, rage, XP.)
- **Style**: Velu's showing-off move. It earns mass and leaves him open while it lasts. (Avoid: taunt, emote. Foes *taunt*.)
- **Punch dialogue**: the special attack. Velu says a line and the words do the damage. (Avoid: ultimate, super.)
- **City**: the open-world mode, seen from the painted isometric camera. (Avoid: overworld, map.)
- **Brawl**: the side-on fight mode, with depth. A **Fight** is the description of one brawl: arena, waves, boss.
- **Velu**: the player. (Avoid: player, character. `you` in code is Velu's body in a scene; `Hero` is what he carries between scenes.)
- **Husk Boys**: Coconut Kesavan's gang. On foot a **husk** (thin) or **tank** (large); their vehicle is a **jeep**. (Avoid: goon, enemy. Collectively, in a brawl, **foes**.)
- **Throw**: Peppu's shooting: a **coconut** before the BGM, a **fan** of five half shells after it. What lies on the floor to be picked up is a **heap**. (Avoid: ammo, bullet, gun.)
- **Parry**: meet a blow at the last moment. A swing leaves the foe dazed; a coconut goes back to its thrower. (Avoid: block, counter.)
- **Dazed**: seeing stars, and taking double. (Avoid: stunned.)
- **Husk, thrower, charger**: the three kinds of foe in Reel 5: one swings, one throws, one runs. A **guard** is any of them who has not noticed Peppu yet.
- **Extra**: a civilian. Extras are never hurt: they dive clear, or fly, land on their feet and are delighted. (Avoid: ped, NPC.)
- **Borrow**: take a vehicle. (Avoid: steal, hijack.)
- **Goal**: one step of the mission. **Bark**: a short line above someone's head. **Notice**: the statutory warning in the corner.
- **Sheet**: a baked sprite sheet listed in `mass/cast.py`. **Painting**: a baked full picture. **Stand-in**: what is drawn until those exist.
- **Reel**: one of the eight parts of the Godot game, each with its own camera and genre. (Avoid: level, stage.)
- **Eye-level sheet**: a sheet painted from head height for the first-person reels, listed in `bake/eye.py`; its name ends in `_eye`.
- **Golden**: how the Godot game looks once Peppu has his BGM back. Before that the film is flat grey.
- **Bake**: paint art or synthesise sound offline into `assets/`. The game itself never needs numpy.
