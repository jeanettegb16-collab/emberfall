# Batch E — Foundry lighting review

**Review gate:** This is an opt-in, fixed-camera art study, not a renderer rollout. `main.py` still launches the original game. No GPU dependency or soundtrack work was introduced.

## Review views

1. [Original game rendering](foundry-review/1-original.png)
2. [Procedural materials, no scene light field](foundry-review/2-materials.png) — base material relief is still present.
3. [Procedural materials with dynamic lighting](foundry-review/3-lighting.png)
4. [Complete atmospheric composition](foundry-review/4-atmosphere.png)
5. [Moving-light animation](foundry-review/moving-light.html) ([sprite sheet](foundry-review/moving-light.png)) — open the HTML locally in a browser. Pause and scrub to compare the same stone and steel under different light directions.

The four captures share camera, collision geometry, pickups, and actor positions. The Wick is posed in its windup. The art aims to lead the eye along the catwalk into the furnace arch: muted cool lancets and buttresses behind it; warm light and cast shadows on the masonry and grate; brighter rims on traversable edges. Fog, smoke, and embers stay behind actors and telegraphs. The distant layers are composed for this camera; scrolling parallax and dynamic shadow casting from actors are not implemented in this study.

```powershell
.\.venv\Scripts\python.exe preview_foundry.py --benchmark --seconds -1
```

Press **1–4** to switch views in the preview, **Esc** to close. Omit `--seconds` for export only. The benchmark rewrites the PNGs and JSON in its output directory; pass `--output` to keep the checked-in review unchanged.

## What the materials do

The offline-style preparation step evaluates the normal map for directional relief, uses height to reduce light in recesses, uses roughness to tune specular intensity and width, and keeps masked emissive pixels visible even without incident light. The furnace and crucible emit into the surrounding scene via explicit area-local lights; this is artist-placed spill, not general bounce lighting. In the scene, mostly static architecture uses baked directional responses; a sample cover block follows the moving light via cached direction bins. The animation isolates the two materials and interpolates between bins. A reusable low-resolution light field adds attenuated colored lights, with extruded occluder silhouettes. Its smooth upsample and RGB multiplication are followed by emission, edge accents, and the independent atmosphere pass.

## Profiling on Windows SDL, 1280×720

[Raw stage timings](foundry-review/profile.json), 120 measured render calls per case after warm-up. Typical: three static sources, one moving light, two enemies and 38 environmental motes. Stress: eight extra lights, eight total visible/posed enemy sprites, 22 projectiles and 110 motes. Stress changes the render workload, not AI or physics workload. Frame pacing below is a separate native preview loop, not gameplay timing.

| Render case | p50 | p95 |
|---|---:|---:|
| Original at matching Foundry camera | 2.60 ms | 3.21 ms |
| 320×180 light buffer, typical | 4.42 ms | 5.95 ms |
| 320×180 light buffer, stress | 5.32 ms | 7.38 ms |
| 640×360 light buffer, typical | 4.17 ms | 6.18 ms |
| 640×360 light buffer, stress | 4.97 ms | 5.43 ms |

The **full-resolution resolve and atmospheric composites** were the largest median costs, not the light-field build. Static caching cut the latter from 0.45 to 0.09 ms median at 320×180; pixels match the uncached path. Whole-frame differences between reduced resolutions were not consistent enough to claim a speedup from smaller buffers. Native capped preview: **16.56 ms p50 / 17.18 ms p95** including flip. Cold prep: **1.28 s**; entire profiling process with both configurations: **104.5 MiB peak**; review PNGs: **1.58 MB**. The recorded Batch A opening baseline remains **2.72 ms p95 render / 17.17 ms p95 frame interval / ~60 MiB peak** and is not an equivalent workload. No GPU migration is justified by this study; remeasure in live scrolling gameplay if rollout is approved.

Objective checks cover shadow attenuation, directional material changes, cached/uncached equivalence, four distinct images and identical fixture geometry. The screenshots and animation are provided for artistic assessment; these checks cannot determine whether the scene feels polished or whether the fight remains readable at speed.
