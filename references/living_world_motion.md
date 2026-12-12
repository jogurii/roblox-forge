# Living world: foliage sway, brush and weather that never feel cheap

How to make grass, leaves, flowers and bushes move in the wind and react to players without looking
looped or costing frame time. Proven on a brick island (2026-12): 0 hitches over 278 sampled frames, no
measurable frame-time change.

## What makes motion feel cheap
- Everything moving in sync, or one sine wave on repeat.
- Stems that stay still while the flower head moves.
- Motion that snaps on or off at a distance edge.
- Different results at 30 and 60 fps.

## The recipe
- **Two layers:** a slow sway plus a faster flutter, summed. Each plant (and each group of blades inside a
  clump, e.g. three groups) gets its own phase and speed.
- **Travelling gusts:** a noise field that moves across the map in the wind direction, so gusts visibly roll
  through instead of everything pulsing together.
- **Tips lag behind:** the top of a tree crown follows the trunk a little later.
- **Move whole pieces from the ground:** a flower bunch rotates as one unit about its base, so stem and head
  stay joined. Group plant parts by their nearest Model, so nested plants (in hills, planters) move too.
- **Brush:** when a character or creature walks through grass, the clump bends away fast and returns slowly
  with one small overshoot. Use the exact damped-spring solution (not Euler steps) so it behaves the same at
  15, 60 or 240 fps. Anything tagged as a mover (players, wild creatures) can trigger it.
- **Fade, don't snap:** motion fades out over the outer half of each range.
- **Weather hooks:** one wind-strength value the weather system can raise (windy, storm gusts in waves) or
  lower; rain can droop grass slightly.

## Cost rules
- Client only, never the server, no network traffic.
- The engine pays roughly 2.3 µs per moved part per frame, so move fewer parts: per-kind ranges (grass and
  flowers ~18–30 studs, bushes ~40, trees ~60), and smaller ranges on low graphics quality.
- Update every in-range group every frame (halving to every other frame makes far motion step at 30 Hz).
- Move with `workspace:BulkMoveTo` (or CFrame in one batch), remember each part's rest CFrame, and restore
  exactly when turned off. Ground, rocks and moss never move: tag only plant parts.

## Checks
- Unit test: every plant part is in a sway group; no ground, rock or moss part is.
- Smoothness: sample positions of ~100+ moving parts every frame while walking through grass; flag only
  isolated jumps (a step more than ~2.5× both neighbours), since gust speed-ups legitimately beat a
  "3× median" rule.
- Frame time with the effect on and off, with Studio focused (unfocused Studio is capped near 15 fps and
  makes clips look choppy).
- Turn-off test: every part returns exactly to its rest position.
