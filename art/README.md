# Editing EMBERFALL artwork

**Edit a PNG here, save it, then press F5 in EMBERFALL.** This is the production art directory, not the review gallery. You can reload at the title, paused during a fight, or while playing. F5 does not restart the run or write a save. If a manifest or referenced image is broken, the running game keeps the last good art, and the console identifies the problem. To deliberately use the procedural fallback for a slot, remove its entry from the manifest instead of deleting its referenced PNG.

| What to edit | Where to start |
| --- | --- |
| Knight, weapons, enemies, Warden | [Character manifest](characters/manifest.json), [Knight layers](characters/knight/), [Warden frames](characters/warden/) |
| Four areas and traversable doorways | [Backgrounds](scenes/zone/), [gatehouses](scenes/gatehouse/), [terrain](scenes/foreground/) |
| Environmental animation, effects, pickups, HUD | [Scene manifest](scenes/manifest.json), [props](scenes/props/), [effects](scenes/fx/), [HUD](scenes/hud/) |
| Fire, smoke, clouds and fog | [Fire](scenes/fire/), [smoke](scenes/smoke/), [cloud](scenes/cloud.png), [fog](scenes/fog/) |

## Your first Warden edit

1. Find `recover_core3` in the character manifest. Open the listed PNG in your editor. It's a full transparent source frame, facing right; there is nothing to crop or downscale.
2. Paint it, then save under the same filename as RGBA PNG. Press **F5** while the game is open. The new art appears during recovery, when the Warden exposes its core.
3. For a replacement sequence, add PNGs beside the original or in a new subdirectory. Put their paths in `frames` in the order you want and give each frame one positive `durations` entry. Remove an old frame by removing its path and corresponding duration. Paths are relative to the manifest, not the project root. Use `/` as the separator.

## Animation and dimensions

- **`canvas`**: actual PNG size `[width, height]`. All frames in a clip share the same canvas. Character clips inherit the actor canvas by default; to resize one sequence, set `canvas` in that clip and update `anchor` and `display`. In the scene manifest, `canvas` is on the slot.
- **`anchor`**: attachment point in PNG pixels, measured from the upper-left. Characters use a foot anchor and mirror automatically when facing left. Keep the feet on this point in each frame. Scene slots drawn at explicit coordinates or fit to a UI rectangle use the layout's attachment instead.
- **`display`**: display size; nearest-neighbor scaling keeps pixel edges sharp. Character and HUD sizes are presentation/world-screen pixels. Backgrounds, terrain, atmosphere and machinery are in the 640×360 compositor's pixels (shown at 2×). Double `canvas` and `anchor` but leave `display` alone to increase the source resolution without increasing the on-screen size. World strips should retain the same displayed dimensions unless you intend to leave gaps or overlap neighboring imagery.
- **`frames`, `durations`, `loop`**: ordered file paths, per-frame seconds, and whether time-based playback loops. Some events, notably attack and recovery, use the gameplay phase's normalized progress instead of elapsed art time. Durations give relative weights within that phase. More frames do not create more hits, change invulnerability, or stretch the phase. The Knight's optional `<weapon>_startup`, `<weapon>_active` and `<weapon>_recovery` clips replace the full visual sequence of that phase; leave them absent to use the named pose clips.
- **Knight layers**: body frames are in `knight/body/`; weapon overlays are in `knight/weapon/<weapon>/<direction>/`. The character manifest's `weapon_path` declares how the renderer looks up overlays by frame name. A new body frame can be a single composite PNG; if it has no matching weapon overlay the game draws it as-is. A custom overlay must match the body frame's canvas.

## Import a new decoration without Python

Save `props/custom-sign.png` under `art/scenes/`, add a `props/custom-sign` slot under `slots`, and place it using `meta.decor`. For example, the slot definition is:

```json
"props/custom-sign": {
  "canvas": [48, 32],
  "clip": {"frames": ["props/custom-sign.png"], "durations": [1], "anchor": [24, 32]}
}
```

Then add `{"slot": "props/custom-sign", "at": [210, 290]}` to the `decor` array inside `meta` (create the array if absent). The position uses the native scene coordinates at half world scale. Reload and walk past the sign. This creates decoration, not a new actor or collider. Use the same slot to import an animated prop by supplying multiple frames.

The main environment backgrounds and terrain are composite plates, so some architectural details share a PNG rather than having separate layered files. Live text and counters, combat range markers, lighting, CRT, and UI layout are still drawn from game or renderer state. Repainting PNGs does not change those rules. The exporters are for rebuilding a procedural baseline into a fresh directory, not part of the painting workflow.
