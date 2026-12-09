# Furnace Warden

Cross the lit sill to start the encounter. The left side is open: retreating 115 px past the sill resets the Warden and clears his projectiles. The final brazier is outside the encounter; death and Retry restore a fresh fight. Right-side collision remains visible.

The Warden keeps 650 HP but no longer flinches to player swings. Intro and phase changes are protected; active and neutral states take 30% base damage, recovery takes 185%. The recovery ring and `CORE EXPOSED` text identify the punish window without requiring color recognition. Phase thresholds at 66% and 33% are marked on the health bar. Transitions clear earlier volleys before the next phase opens.

| Tell | Response |
|---|---|
| Raised arm and two low arrows | Jump the slam and ground waves; land near the exposed core. |
| Framed forward sweep | Move outside the shown box or dash through the swing. |
| Low shoulder and floor chevrons | Jump clear or dash across the charge; close during its long recovery. |
| Three lines from the core | Reposition out of the projectile fan. |
| Radial pips around the core | Move between spokes or dash through the initial burst. |

Phase one alternates slam and sweep. Phase two opens with charge, adds a volley and revisits earlier attacks. Phase three opens with ring and combines the previous moves. The patterns are deterministic for learning and testing. Summoned adds were removed so the player can read the Warden directly.

Windows Pygame verification used normal inputs from New Game through both Foundry routes, followed by a scripted recovery-punish strategy with Gearhammer. Upper: victory in 33.0 s from activation to finishing blow, 55 HP left; lower: 34.93 s, 80 HP left. These runs establish reachability and one viable strategy, not equal weapon viability or first-time readability. The regression suite separately covers death/retry, voluntary retreat, protected phases, and guarded versus recovery damage.
