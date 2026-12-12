# Architecture and Furnace Warden redesign

These are individual 1280×720 gameplay frames from the native Windows SDL upper-route run, with atmospheric lighting and Subtle CRT. Grayscale is a conversion of the exact same frame, not a separately tuned render.

| Area | Captures | Readable without color |
|---|---|---|
| Ashen Gate | [Color](ashen-gate.png) · [Grayscale](ashen-gate-grayscale.png) | Open sky over the jagged skyline and ruined masonry |
| Foundry | [Color](foundry.png) · [Grayscale](foundry-grayscale.png) | Low ceiling framing horizontal pipe runs and machinery |
| Ember Spire | [Color](ember-spire.png) · [Grayscale](ember-spire-grayscale.png) | Tall window shafts and suspended structures |
| Furnace | [Color](furnace.png) · [Grayscale](furnace-grayscale.png) | Enclosed, dark pressure chamber framed by vessels and a lit center |

**Warden:** [Slam windup](warden-telegraph.png) · [Active volley](furnace.png) · [Exposed core](warden-recover.png). The mech reference informed the armored silhouette and braced tool arm; the runtime draws its own cached pixel poses. Attack timings and hitboxes are unchanged.

**Verification:** 63 automated tests passed. Both native scripted routes reached victory through all three phases. Capped stress p95 was 4.71 ms rendering, 9.69 ms full work, and 17.52 ms presented frame interval. See [raw profile](profile.json). To reproduce, run `python -B verify_runtime.py --output <dedicated-directory>`; it also writes traversal playback for checking gatehouse occlusion in motion. Human playtesting remains a separate check.
