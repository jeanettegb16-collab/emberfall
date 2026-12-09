# EMBERFALL

A complete 2D side-scrolling hack & slash, built from scratch in Python + pygame.
No game engine: the game loop, physics, combat engine, enemy AI, level system,
rendering and audio are all implemented in this project. All graphics and sound
are generated procedurally at startup - there are no external asset files.

## Story
The world burned and only the ember road remains. You are the last Cinder
Knight, walking the ash from the Ashen Gate to the Ember Spire, fighting the
things the fire left behind - until you face the Furnace Warden in his arena.

## Run it (Windows)
```bat
pip install pygame
python main.py
```
- Window: 1280x720 at 60 FPS (fixed-timestep simulation, delta-time based).
- Progress autosaves to `savegame.json` when you rest at a brazier or defeat the boss.

## Controls
| Key | Action |
|---|---|
| A / D or arrows | move |
| W / Space / Up | jump (hold for higher) |
| Shift | dash (grants i-frames) |
| J | light attack - chain into combos, buffer during recovery |
| K | heavy / special attack |
| L or Tab | switch weapon (1/2/3 select directly) |
| E | rest at brazier: full heal + checkpoint + save |
| Esc | pause menu (Forge upgrades, inventory, settings, controls) |

## Weapons
- **Cinder Blade** - fast 3-hit combo. Finisher on a grounded enemy *executes*:
  +60% damage and grants i-frames.
- **Gearhammer** - slow, huge knockback. *Armor break*: full damage vs armored
  foes and staggers them even mid-attack.
- **Twin Sparks** - long thrusts that lunge you forward and grant brief
  i-frames during startup.

Every attack has data-defined damage, startup/active/recovery windows,
hitbox size, knockback, stun and stamina cost (`data.py`).

## Enemies
Ashling (melee), Skitter (fast hopper), Bulwark (armored - use the hammer),
Wick Caster (ranged ember bolts, keeps distance), Herald (elite: dash strike
or radial burst). The boss **Furnace Warden** has three phases with distinct
attack sets (slam + shockwaves, sweep, fireball volley, charge, ember ring,
summons) and clear telegraphs.

## Systems
Health / stamina, healing items, checkpoints & respawn, spark currency,
upgrade forge (max HP, damage, stamina regen, damage reduction - all feed
directly into combat math), relic passives found in the level, inventory,
pause/settings/main menu, game over and victory screens, save/load.

## Architecture
| File | Responsibility |
|---|---|
| `main.py` | app entry, fixed-timestep loop, input manager, scene/state machine, integration, headless test harness |
| `data.py` | all data-driven definitions: weapons/attacks, enemies, upgrades, level geometry |
| `player.py` | player controller: movement, buffering, dash, attack state machine |
| `combat.py` | hit resolution, armor/execute/upgrade damage math |
| `enemies.py` | shared AI state machine + 5 archetypes + multi-phase boss |
| `level.py` | geometry, entity collision integration, hazards, pickups, parallax rendering |
| `fx.py` | particles, weapon trails, damage numbers, screen shake |
| `audio.py` | fully procedural SFX + music loop, independent volume/mute |
| `hud.py` | HUD and all menu screens (all values read live from state) |
| `savegame.py` | JSON save/load |

## Automated test
```bat
set EMBERFALL_TEST=1
python main.py
```
Runs a 25-second scripted playthrough headless: movement, jumping, combos,
weapon switching, dash, enemy engagement, boss fight, death/respawn,
save/load roundtrip and the victory sequence. Saves screenshots to
`shot_*.png`. Prints `ALL TESTS PASSED` on success.

## Known limitations
- Single hand-built level (by design: deliberate areas rather than procedural corridors).
- Audio is synthesized loops/bursts; no positional mixing.
- No controller support (keyboard only).
