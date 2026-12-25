# EMBERFALL

A keyboard-and-mouse 2D action platformer. Cross the Ashen Gate, choose an upper or lower route through the Foundry Ruins, climb the Ember Spire, and defeat the Furnace Warden. The game loads editable runtime artwork from `art/`; procedural art is a fallback. The review gallery is not used by the game.

## Run the game

The only dependency is [pygame-ce](https://pyga.me/):

```bash
python -m pip install pygame-ce
python main.py
```

### Windows

Double-click `run.bat`, or from the project folder:

```bat
python -m pip install pygame-ce
run.bat
```

Install the dependency once, then double-click `run.bat` or run `python main.py` from the project. The game opens at 1280×720 and targets 60 FPS. The pixel renderer prepares its cached world on the title's **Preparing the ash road** screen, before you take control.

- Choose **Settings > CRT** from the title or pause menu. Subtle is the default; Off and Strong are also available. Your selection persists separately from game progress in `display.json`. `run.bat off` and `run.bat strong` supply a startup override.
- When running Python directly, set `EMBERFALL_CRT=off|subtle|strong` (choose one value). For visual comparison use `EMBERFALL_LIGHTING=original|directional|atmospheric`; the pixel default is `atmospheric`.

## Edit the artwork

Open a PNG under [`art/`](art/README.md), edit and save it, then press **F5** in the game. The [artist guide](art/README.md) covers importing new PNGs, replacing animations, resolution, and anchors.

## Audio

All sound is synthesized at startup; no audio files are needed. The title screen is silent by design — music and ambience begin when you start a run (New Game or Continue). Menu sounds play on keypress. The title menu has a **Test Sound** option that plays a loud burst at full volume, and a status line under the menu shows whether audio is on and which output device it uses (e.g. `audio: OK -> Altavoces (Logitech G733 Gaming Headset)`). If you hear nothing in-game, run Test Sound first: if it is also silent, check the Windows volume mixer for the Python process, your default output device, and any headset software mute. The device name comes from the optional [pycaw](https://pypi.org/project/pycaw/) package (`python -m pip install pycaw`); without it the game still plays but the status line omits the device name.

## Play

| Key | Action |
|---|---|
| A / D or Left / Right | Move |
| W / Space | Jump; hold for height, press again in the air |
| Shift | Dodge; costs stamina and briefly grants invulnerability |
| S | Crouch or drop through a catwalk |
| Left click / Ctrl + left click | Light attack / heavy attack |
| Right click (hold) | Guard from the front; blocked hits cost stamina |
| E or 1-4 | Cycle or select a weapon |
| F | Rest at a brazier: refill health, stamina and energy, set checkpoint, and save |
| Esc | Pause; open the Forge, Inventory, Controls or Settings |
| Up / Down, Enter | Navigate and confirm menu choices |

**Cinder Blade** chains quick cuts into a strong finisher. **Gearhammer** breaks armor but needs longer openings. **Twin Sparks** trades single-hit damage for reach and a lunge. **Arc-Caster** aims at the cursor: spend 18 energy on a quick bolt or 42 on a slower, charged shot. Energy only recharges after a firing delay; the caster trades melee damage and armor breaking for reach. The upper Foundry catwalk offers a dodge relic; the lower works offer an optional armored cache. Spend sparks in the Forge and watch for the Warden's exposed core before committing to a heavy attack.

Progress is stored in `savegame.json` beside `main.py`. Save by resting, choosing **Save & Quit to Title**, or defeating the Warden. Closing the window does not autosave. Enter after death retries at your brazier; Enter after victory starts a fresh run without replacing the finished save until you save again. Older numbered checkpoints migrate on Continue. Back up the JSON before starting a new run if you want to keep both.

## Verify

```bat
python -B -m unittest discover -s tests
python -B verify_runtime.py --output "%TEMP%\emberfall-review"
```

The regression suite uses isolated saves. The runtime verification uses normal gameplay inputs for both routes and Warden victory, captures matched presentation modes, and records frame timing. The pixel-art renderer is the only production renderer. See [Batch J captures and results](batch-j-review/README.md) and [development status](DEVELOPMENT_STATUS.md).

The soundtrack is unchanged; the externally developed soundtrack is not bundled. The game supports keyboard-and-mouse input and uses one authored, branching level.
