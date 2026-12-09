# Level greybox

```text
Ashen Gate   [Gate brazier] — Ashling — [broken span / safe basin]
                                                            |
Foundry      [fork] ┬─ raised catwalk — Wick lane — Soot Wing ─┐
                    └─ low cover — optional Bulwark + cache ───┴─ [Cooling shrine]
                                                                       |
Spire       [cover] ┬─ raised flank — Ember Heart — side drop ─┐       |
                    └─ Skitter, spike channel, Wick fire ──────┴─ Herald landing
                                                                       |
Furnace                         [quiet approach / final brazier] — arena threshold
```

- The first gap has a solid recovery floor. Falling short costs time rather than a life. The Foundry catwalk spills into the lower route if missed; no encounter blocks progression with a clear gate.
- The upper Foundry route trades exposure to horizontal projectiles for Soot Wing's dash discount. The lower works offer cover and a 44-spark one-time Bulwark bonus on top of the ordinary drop. Both routes can reach a first Forge purchase around the Cooling Shrine without farming. The Spire has a separate vertical route; the Foundry choice does not lock it.
- The Furnace threshold is on walkable floor, after the last brazier. Boss combat itself is unchanged for this batch.
- Map authoring lives in `data.py`: solids, one-way platforms, hazard rectangles, and spawn feet coordinates. Greybox cues and area labels are not final art.
- Save migration: the original zero-based brazier indexes 0–1 map to `gate`, 2–3 to `shrine`, and 4–5 to `furnace`. New saves prioritize the stable `checkpoint_id`; unknown IDs fall back to the gate. Coins, relics and heals retain their existing pickup IDs. One-time encounter bonuses are tracked separately in `encounter_rewards`.

## Runtime verification

`python -m unittest discover -s tests -v` exercises normal-input upper and lower routes, the cache bypass, safe fall recovery, old checkpoint saves, and new checkpoint/reward persistence. Route tests end at the trigger; they are not Warden completion evidence. On a native Windows/Pygame display, fixed 60 Hz simulated input reached the arena on both routes: upper 15.32 s (130 shrine sparks, Soot Wing), lower with optional combat 28.88 s (171 shrine sparks, cache). The scripted choices and times are not estimates for a first-time player. Render-only p95 was about 3.1 ms in these passes; they did not measure wall-clock frame pacing.
