# Map Concept, Modular Placement & Prop Variation Workflow

Use this blueprint whenever designing or upgrading any Roblox map — keeping it readable at thumbnail/TikTok scale, lag-free across Desktop/Mobile/Console, and visually alive without copy-paste monotony.

---

## 1. Concept & Macro Layout (`Greybox -> Sightlines -> Color Zones`)

Never place tiny props before the macro flow walks cleanly:
1. **Player Scale Standard:** Humanoid `~5 studs` tall | Doorways `4w × 7h` | Walkable paths `>= 6–10 studs` wide | Ceilings `10–14+ studs` high | Stalls/counters `3.5–4 studs`.
2. **Sightline Landmarks (5-Second Hook):** Position the player spawn facing the primary goal landmark (portal arch, arena gate, boss shrine, drop zone) down an unobstructed sightline corridor with an **animated floor chevron trail** to step 1.
3. **Progression Color-Zoning:** Give every stage, island, or biome a **distinct 2-color palette & lighting identity** (e.g., Sunny Stud Meadow → Amber Canyon → Crimson Lava Keep → Icy Peak) so progression reads immediately in thumbnails and clips.
4. **Greybox Playtest First:** Walk/jump between spawns, shops, and arenas in Studio Play mode (`start_stop_play`) before detailing geometry.

---

## 2. Precision Placement, Grid Snap & Zero Z-Fighting

- **Bottom-Center Pivots (`Model.WorldPivot`):** Build every prop, building, stall, and tile inside a named `Model` with its pivot flush at bottom-center (`Y = 0` relative floor contact). Place and rotate cleanly via `model:PivotTo(CFrame)` — never scatter loose ungrouped parts at guessed world coordinates.
- **Snap & Alignment:** Snap structural parts, floor tiles, paths, and walls to clean **`0.25 / 0.5 / 1.0` stud grid multiples** (and `4`-stud multiples for Terrain voxels / classic Stud tiling).
- **Kill Z-Fighting & Seams:** Never place two coplanar surfaces on the exact same plane (e.g. a rug `Top` at exact floor `Y`). Offset floor trims/pads slightly upward (`+0.02 to +0.05 studs`) or seat plinths into floors cleanly without protruding past cliff/wall outer bounds.
- **Perimeter Sealing & Bedrock:** Back walkable open areas with solid `CanCollide = true` bedrock/wall colliders flushed tightly to playable edges, and set `Workspace.FallenPartsDestroyHeight` below lowest intended pits.

---

## 3. Environmental Variants & Natural Scatter Rules

Avoid flat, identical copy-paste rows:
1. **Build `3–4` Silhouettes per Prop Type:** For trees, rocks, bushes, pillars, fences, or ruins, define `3–4` distinct variants (e.g., short/tall/twin-canopy trees; broad/jagged/mossy boulders).
2. **Deterministic Procedural Scatter (Raycast + Jitter):**
   - Vary **Y rotation (`0–360°`)**, subtle tilt (`±2–6°` for foliage/rocks, `0°` for structures), **scale (`0.82x–1.22x`)**, and subtle **RGB value shift (`±6–12`)**.
   - **Always raycast down** onto the floor/terrain before placing (`workspace:Raycast(Vector3.new(x, yTop, z), Vector3.new(0, -depth, 0))`) and sink rocks/roots `~0.15–0.3` studs into the ground so nothing hovers on slopes.
   - Keep central traversal corridors (`>= 12` studs wide around paths, spawn rings, doors, and NPC stalls) cleanly clear of clutter.
3. **Shared Instances & Low Draw Calls:** Reuse modular parts / shared `MeshPart` assets (`<= 1,500–2,500` tris) + `MaterialVariant`s rather than spamming dozens of unique CSG unions (`GeometryService` / Unions only sparingly).
4. **Collision & Shadow Hygiene:**
   - Large floors/walls/cliffs/bedrock = `CanCollide = true`.
   - Grass tufts, pebbles, fences, trim, leaves, lanterns, VFX = `CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false` (keeps `PopperCam` smooth and mobile GPU draw fast).

---

## 4. Safe Studio Generation Checkpoints

- **Parent Last & Batch Large Maps:** Construct each zone/room model off-tree (`Instance.new` → configure all properties → parent to `Model`), and for large procedural maps (`>500` parts), insert in logical region chunks with `task.wait()` between chunks so Studio never freezes.
- **Readback & Multi-Angle Visual Check:** After building a map zone, run `screen_capture` from at least **3 angles** (player spawn POV, wide overhead layout view, and horizon/edge seam check) to verify zero floating props, clipped walkways, or protruding bedrock.
