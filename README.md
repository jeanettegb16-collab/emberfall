# EMBERFALL

A keyboard-and-mouse 2D action platformer. Cross the Ashen Gate, choose an upper or lower route through the Foundry Ruins, climb the Ember Spire, and defeat the Furnace Warden. All runtime art and sound are generated locally; review assets are not required to play.

## Launch on Windows

```bat
python -m pip install pygame-ce
run.bat
```

Install the dependency once, then double-click `run.bat` or run `python main.py` from the project. The game opens at 1280×720 and targets 60 FPS. The pixel renderer prepares its cached world on the title's **Preparing the ash road** screen, before you take control.

- `run.bat pixel off` or `run.bat pixel strong` selects a different CRT preset. The default is `subtle`; text and menus stay sharp in every preset.
- `run.bat legacy` selects the original renderer and bypasses lighting/CRT. It uses the same save and level geometry.
- When running Python directly, set `EMBERFALL_RENDERER=pixel|legacy` or `EMBERFALL_CRT=off|subtle|strong` (choose one value). For visual comparison use `EMBERFALL_LIGHTING=original|directional|atmospheric`; the pixel default is `atmospheric`.

## Play

| Key | Action |
|---|---|
| A / D or Left / Right | Move |
| W / Space | Jump; hold for height, press again in the air |
| Shift | Dodge; costs stamina and briefly grants invulnerability |
| S | Crouch or drop through a catwalk |
| Left click / Ctrl + left click | Light attack / heavy attack |
| Right click (hold) | Guard from the front; blocked hits cost stamina |
| E or 1 / 2 / 3 | Cycle or select a weapon |
| F | Rest at a brazier: refill health and stamina, set checkpoint, and save |
| Esc | Pause; open the Forge, Inventory, Controls or Settings |
| Up / Down, Enter | Navigate and confirm menu choices |

**Cinder Blade** chains quick cuts into a strong finisher. **Gearhammer** breaks armor but needs longer openings. **Twin Sparks** trades single-hit damage for reach and a lunge. The upper Foundry catwalk offers a dodge relic; the lower works offer an optional armored cache. Spend sparks in the Forge and watch for the Warden's exposed core before committing to a heavy attack.

Progress is stored in `savegame.json` beside `main.py`. Save by resting, choosing **Save & Quit to Title**, or defeating the Warden. Closing the window does not autosave. Enter after death retries at your brazier; Enter after victory starts a fresh run without replacing the finished save until you save again. Older numbered checkpoints migrate on Continue. Back up the JSON before starting a new run if you want to keep both.

## Verify

```bat
python -B -m unittest discover -s tests
python -B verify_runtime.py --output "%TEMP%\emberfall-review"
```

The regression suite uses isolated saves. The runtime verification uses normal gameplay inputs for both routes and Warden victory, captures matched presentation modes, and records frame timing. To repeat the legacy pass, set `EMBERFALL_RENDERER=legacy` and use a separate output directory. See [release captures and results](batch-i-review/README.md) and [development status](DEVELOPMENT_STATUS.md).

The current in-game audio is unchanged; the externally developed soundtrack is not bundled. The game supports keyboard input and uses one authored, branching level.
