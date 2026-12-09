# EMBERFALL overhaul roadmap

Keep the Pygame engine, Cinder Knight and ruined foundry identity. Depth comes from weapon choice, terrain, stamina, deliberate commitment, and optional exploration rather than more enemies or features. Verify batches independently and commit locally, without touching unrelated changes or pushing.

| Batch | Deliverable |
|---|---|
| A | Combat foundations; original baseline `4597601`, implementation `51d4d5f`. |
| B | Four-stage greybox, two Foundry routes, deliberate rewards, safe checkpoint migration. |
| C | Warden staging, readable attacks and recovery, and ordinary-input completion and retry. |
| D | Composable seeded procedural materials, contact sheets and generation/caching measurements. |
| E | Representative software lighting and atmosphere prototype, off/on screenshots and profiling. **Pause for approval before expanding the renderer.** No backend migration without separate approval. |
| E2 | [Foundry art-direction studies](ART_DIRECTION.md): pixel, detailed procedural, and hybrid. **Await approval of a revised visual direction before rollout.** Batch E materials and lighting remain available. |
| F | Apply the approved art direction to all areas; repeat readability and performance checks. |
| G | Combat feel, effects, interface and contextual onboarding. |
| H | Theory-led musical prototypes approved; soundtrack production and integration deferred to the separate MusicLab workstream. |
| I | End-to-end route/boss playtesting, theatrical lighting and CRT presentation, regression/performance checks, and release preparation. [Release evidence](batch-i-review/README.md). |

## Graphics performance reference (Batches D–F)

Batch A, Windows SDL/Pygame, 1280×720, opening combat: **2.72 ms p95 render**, **17.17 ms p95 frame interval**, **~60 MiB peak process working set** (timing and memory from separate live runs). This is a typical-scene reference, not a stress test. Profile both typical scenes and a documented worst case with multiple simultaneous dynamic lights, atmospheric effects/particles and active enemies. Record render and full-frame p50/p95 (and spikes), memory, startup/generation time, asset sizes, quality level and scene workload. Separate software rendering cost from frame cap and display pacing. Target stable 60 FPS; profile before proposing a GPU backend.

## Batch H — Original music, not randomized scale playback

Write a composition brief and preserve editable scores or event sources for every cue. Specify its tonal center, scale and modal characteristics; tempo, meter and rhythmic structure; harmonic progression and voice leading; melodic motives and thematic development; instrumentation, register and articulation; phrase structure, dynamics and arrangement; tension, resolution and loop seams or endings. Create an original EMBERFALL leitmotif and deliberately vary it across exploration, combat, Warden and victory. Use meaningful silence, contrasting instrumental roles, controlled dissonance and purposeful development. Descriptive mood words alone are not composition instructions.

Investigate offline synthesis/rendering such as FluidSynth and suitable high-quality, redistribution-licensed SoundFonts; verify licenses before bundling. Retain editable composition sources and reproducible rendering scripts. Prefer rendered OGG/WAV without new runtime dependencies where practical. Preserve independent music, ambience and SFX controls in integration. Consider synchronized adaptive stems only once the underlying compositions are approved.

Render three prototypes for review **before implementing the complete soundtrack**: (1) melancholic exploration, (2) industrial Foundry atmosphere, (3) dramatic Warden encounter. Include briefs and listenable renders. Objective signal/loop validation does not replace human aesthetic evaluation. Do not start audio implementation during earlier batches.
