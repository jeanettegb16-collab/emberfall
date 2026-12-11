# Batch J review — Windows SDL / pixel renderer

- [Color and grayscale comparison](environment-color-grayscale.png): Ashen Gate, Foundry, Ember Spire, Furnace, top to bottom. The grayscale plate emphasizes the Gate's masonry massing, the Foundry's horizontal catwalk and equipment, the Spire's high shafts and diagonal light, and the Furnace's low combustion mass.
- Transition filmstrips, left to right then top to bottom: [Gate → Foundry](transition-1390.png), [Foundry → Spire](transition-2990.png), [Spire → Condensate Works](transition-4480.png). The full captures include 19 consecutive samples at 15 Hz for each crossing.
- [Raw performance report](profile.json). Both routes reached victory through all three Warden phases on native Windows SDL using ordinary action inputs and isolated saves. Scripted victory times: 90.75 s upper, 97.60 s lower. These are regression runs, not first-time human completion estimates.

| Capped workload | p95 render | p95 full work | p95 frame interval |
|---|---:|---:|---:|
| Typical | 4.86 ms | 7.09 ms | 17.77 ms |
| Stress | 5.48 ms | 8.03 ms | 17.85 ms |

Stress adds eight enemies, 22 visible projectile lights and recurring sparks to a Foundry view with multiple spotlights, noise-driven fog, and Subtle CRT. Uncapped traversal had isolated render/present outliers up to 75.77 ms despite both route p95s staying under 5.8 ms. The harness does not attribute those outliers; do not read the capped sample as a hard frame-time guarantee. The route profiler substitutes audio; regional playback, crossfade and teardown were exercised separately with the native mixer.

Reproduce from the game directory:

```bat
python -B -m unittest discover -s tests
set EMBERFALL_TEST=1
python -B main.py
set EMBERFALL_TEST=
python -B verify_runtime.py --output "%TEMP%\emberfall-j-review"
```

Open `transitions.html` in that output directory for looping traversal playback. The filmstrips are a compact record, not a replacement for inspecting the moving scene. Subjective atmosphere, readability and difficulty still benefit from human playtesting.
