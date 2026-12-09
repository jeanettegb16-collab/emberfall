# Batch I — Release captures

Windows SDL, pygame-ce 2.5.8, 1280×720. These are game frames captured along the scripted keyboard routes, not separate art mockups. Each row holds the same simulation state, camera and animation time. Open the PNGs at original size to compare scanlines.

| Scene | Existing lighting | Directional | + Atmospheric beams | + Subtle CRT |
|---|---|---|---|---|
| Ashen Gate | [Original](upper-gate-01-original.png) | [Directional](upper-gate-02-directional.png) | [Atmosphere](upper-gate-03-atmosphere.png) | [Complete](upper-gate-04-crt.png) |
| Foundry catwalk | [Original](upper-foundry-01-original.png) | [Directional](upper-foundry-02-directional.png) | [Atmosphere](upper-foundry-03-atmosphere.png) | [Complete](upper-foundry-04-crt.png) |
| Lower works, Gearhammer hit | [Original](lower-clash-01-original.png) | [Directional](lower-clash-02-directional.png) | [Atmosphere](lower-clash-03-atmosphere.png) | [Complete](lower-clash-04-crt.png) |
| Ember Spire | [Original](upper-spire-01-original.png) | [Directional](upper-spire-02-directional.png) | [Atmosphere](upper-spire-03-atmosphere.png) | [Complete](upper-spire-04-crt.png) |
| Furnace approach | [Original](upper-furnace-01-original.png) | [Directional](upper-furnace-02-directional.png) | [Atmosphere](upper-furnace-03-atmosphere.png) | [Complete](upper-furnace-04-crt.png) |
| Warden attack | [Original](upper-warden-01-original.png) | [Directional](upper-warden-02-directional.png) | [Atmosphere](upper-warden-03-atmosphere.png) | [Complete](upper-warden-04-crt.png) |

The direct-only pass tested the pools and cool shadows; it lowered the Foundry midtone from 36 to 27 (8-bit luminance). Adding golden beams brings its 90th percentile back to 60 vs. 55 originally, while keeping its lower decile darker (18 vs. 26). In the Warden attack frame, the final pass stays at the original median of 29 but separates the dark/bright regions (p10/p90 17/54 vs. 24/47). The Subtle filter barely changes those quantiles and leaves HUD text pixel-identical. These are capture measurements, not a substitute for a manual readability pass. CRT uses scanlines, restrained grading and a slight vignette, without temporal smearing or chromatic separation; the scene already has localized source glow.

## Runtime results

| Backend | Typical p95 render / work / interval | Stress p95 render / work / interval | Worst stress interval |
|---|---:|---:|---:|
| [Pixel, atmosphere + Subtle CRT](pixel-profile.json) | 3.39 / 3.91 / 17.20 ms | 4.50 / 6.28 / 17.77 ms | 19.71 ms |
| [Legacy](legacy-profile.json) | 2.09 / 2.87 / 17.33 ms | 2.43 / 3.26 / 17.48 ms | 19.88 ms |

Work is simulation, rendering and flip, excluding the cap. Stress adds eight enemies, 22 visible projectiles and repeated particle bursts. First pixel render after the title prep was 12.74 ms (2.90 ms with warmed caches); the cold prep costs ~1.17 s at title. This is one Windows SDL timing sample; neither the cap nor the driver guarantees every interval is under 16.67 ms.

Both routes and both backends reached ordinary Warden victory and wrote a finished save. In this run the upper route reached the arena in 15.25 s with 158 sparks and the dash relic; the lower route took 24.42 s with 201 sparks, an optional armor fight/cache, and the Ember Heart picked up later in the Spire. Both were able to afford a first Forge upgrade en route. The Warden used all three phases; the scripted completions are not intended as typical first-time play times. The upper route still allows players to avoid non-boss combat; this preserves the optional exploration and evasion route.

Repeat with `python -B verify_runtime.py --output <separate-directory>`. Add `EMBERFALL_RENDERER=legacy` for a legacy pass. All verification saves are temporary.
