# Batch D — material studies

[Contact sheet](MATERIAL_CONTACT.png): twelve original materials, two deterministic seeds per material, each repeated 2×2 at 80 px per tile. The preview uses a fixed directional light to expose height and roughness differences; it is not the in-game lighting implementation.

```powershell
.\.venv\Scripts\python.exe preview_materials.py --window --output MATERIAL_CONTACT.png
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- `material_ops.py`: periodic scalar fields and composition. Coherent value noise feeds fBm and directional grain; warped Voronoi distances and staggered mortar shape fractures and stone; periodic bar distances shape grates and plank seams. Smooth thresholds, ramps and masks separate the large shapes from grain.
- `material_recipes.py`: swatch palettes and per-material masks, separate from code that rasterizes or renders them. Rust follows seams, soot collects in patches, and emissive color is confined to molten metal and fractures. No external samples or textures.
- `materials.py`: pixel-centered compilation with wrapped height derivatives. A tile stores immutable, row-major 8-bit albedo RGB, height, normal RGB (signed components encoded 0–255), roughness, and emissive RGB: **11 bytes/texel**. `generate()` caches 32 requests. Build only the variants needed by the scene at preparation time, and retain converted Pygame surfaces alongside the render assets. `surface()` creates a new surface, so do not call it from the frame loop.
- `preview_materials.py`: reproducible export and optional Windows/Pygame window. The PNG is a study artifact, not a runtime asset.

## Measurements and limits

Native Windows run: 24×80 px tiles generated in **3.259 s**; their raw maps use **1,689,600 bytes**; the contact-sheet surface uses **4,124,160 bytes**; its PNG is **469,687 bytes**. These are payload sizes, not process working-set measurements. Regressions check periodic field sampling on both axes, seeded repeatability, map values, and distinct variants. The preview and unchanged game both opened through native SDL. No live lighting or texture compositing was introduced, so these figures do not replace the recorded gameplay frame-time baseline. Batch E should test swatches in scene lighting and profile typical and stress cases before any rollout. The contact sheet is available for human visual review; automated checks do not establish artistic quality.
