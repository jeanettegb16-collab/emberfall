# Foundry art direction — review gate

The new plates are standalone render studies, not a gameplay or renderer replacement. They share Batch E's 1690 world-pixel camera origin, authored floor and catwalks, Cinder Knight, Wick and Bulwark positions. Gameplay coordinates are never rescaled. The old [Batch E atmosphere frame](foundry-review/4-atmosphere.png) remains the full-resolution baseline.

| Plate | Rendering | What to look for / trade-off |
|---|---|---|
| [Pixel](art-review/pixel.png) | 640×360 native, nearest-neighbor 2× output. Hand-selected value clusters; no high-frequency procedural texture. | Armor, ledges and masonry use the same grid. The silhouette and route should read first, but the large recesses can feel underworked. |
| [Detailed procedural](art-review/procedural.png) | 1280×720 environment with full directional material tiles; original sprite pixels retain hard edges. | More surface relief and a clearer distinction between iron and masonry up close. Fine detail can compete with sprites and make the catwalk read more like a background ornament. |
| [Hybrid](art-review/hybrid.png) | 1280×720 environment; surface response sampled at lower density and blended into the same base palette, with 2× nearest sprites and HUD. | Keeps the material depth without giving mortar and surface wear equal weight. Judge whether the fine architecture lines still feel like a different medium from the actors. |

[Character pose sheet](art-review/poses.png): Knight idle, stride and committed strike; Wick ritual pose and Bulwark planted stance. These are original component-built pose tests, not a shipped animation cycle. The Cinder Knight has a stepped sallet, slanted shoulder, articulated greaves and a red-brown torn mantle; the Wick leads with a slender lit staff and hood, while the Bulwark carries its mass behind a shield. One weapon treatment is shown; the complete weapon set and broader enemy roster are follow-up work after approval. The frame uses a restrained HUD study, not replacement HUD logic or an accessibility pass.

## Composition rules

- Borrow principles, not artwork: Blasphemous and The Last Faith use strong masonry rhythm and foreground values; Dark Devotion benefits from enclosed shadow masses opposed to concentrated firelight; Dead Cells demonstrates why the silhouette and anticipation pose must survive a busy scene. EMBERFALL should have its own oxidized olive stone, soot and warm slag rather than imitate specific scenes.
- The furnace is an opening with a rear cavity, individual voussoirs, two recessed frames, jambs and a broken radial course. The slag channels below it are short irregular shapes fed by the mouth, not an orange strip. A distant arcade and interrupted pipe runs establish a second and third depth layer. Catwalks take their height and ends from the collision data, with shadowed beams and diagonal brackets reaching the floor.
- Surface light uses bounded furnace falloff, stronger source-facing bevels and a shadow reduction behind the left pier. Detailed and hybrid reuse Batch E's height/normal/roughness/emissive response cache on component faces. This plate uses authored occlusion and static illumination, not a new dynamic lighting backend. Cool-grey recesses hold quieter values; orange is reserved for the source and nearby reflections.
- Judge at 1× and normal playing size. A bright trim line should mean a surface you can stand on; bright silhouettes and warm pixels in the furnace should not have equal priority. In a moving playtest, check if the Wick's windup remains visible and whether players mistake support beams for platforms. These stills do not establish either result.

**Provisional recommendation:** review the **hybrid** next to pixel first. It is the best compromise on paper, but approval should come from looking at the plates, not from how many maps the renderer uses. The component joints, poses and material hierarchy are more deliberately authored than Batch E; this is still below polished commercial art in animation coverage, bespoke damaged masonry and material transitions. Do not propagate any of the three styles across the game without approval.

## Reproduction

```text
python preview_art_direction.py
python preview_art_direction.py --window
python -m unittest discover -s tests -v
```

The viewer switches with **1 / 2 / 3**, closes with **Esc**, and displays exported static plates. Its display pacing is not a gameplay renderer benchmark. The Batch E timings remain the dynamic-render baseline; profile a playable integration only after approval. No new dependencies or external art assets.
