# Map Concept, Modular Placement & Prop Variation Workflow

Use this blueprint whenever designing or upgrading any Roblox map — keeping it readable at thumbnail/TikTok scale, lag-free across Desktop/Mobile/Console, and visually alive without copy-paste monotony.

---

## 1. Concept & Macro Layout (`Greybox -> Sightlines -> Color Zones`)

Never place tiny props before the macro flow walks cleanly:
1. **Player Scale Standard:** Humanoid `~5 studs` tall | Doorways `4w × 7h` | Walkable paths `>= 6–10 studs` wide | Ceilings `10–14+ studs` high | Stalls/counters `3.5–4 studs`.
   - **Ask early whether buildings can be entered.** A house sized to look right from outside (15 tall, 16 × 14) is a solid prop: the default camera sits 12–15 studs behind the player and hits the walls inside. An enterable starter home that fits furniture is about 28 × 22 outside, 12-stud ceiling, 6 × 9 open doorway. Indoors, fade the roof fully and the wall between camera and player mostly (~0.5 s, client only), and give each room one soft warm light.
   - **Check the whole plot for the full game, not the first test.** Place every later piece (home upgrades, all habitats, garden, pond, paths) on the plot in a layout board before building the first piece, or the first build gets moved twice.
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

---

## 5. Z-Fighting at Scale (the "+0.02 offset" is not enough)

A map built from hundreds of blocks z-fights in places nobody placed by hand. Rules that held up on a
12,000-part brick island:
- **Neighbours never share a plane.** When generated pieces sit side by side (fills, bands, columns, tiles),
  give each a slightly different size or offset (e.g. `0.011 × (i % 5)` studs) so no two faces land within
  0.015 of each other. Also keep them off the grid lines of whatever they sit on (old ground rows often have
  edges on a 2-stud grid).
- **Rotate stacked columns a little.** Cliff columns turned ±2–3° alternately never share a face and read as
  hand-laid.
- **Overlap joints instead of butting them.** Two plates that meet end to end: lengthen one by 0.3 and shift
  it so the joint is buried. Matching widths on overlapping plates z-fight on the sides: make one 0.04 narrower.
- **Same colour, no texture = invisible.** Coplanar faces with the same colour and no MaterialVariant don't
  flicker visibly; an automatic check may skip them. Textured (panel) faces always flicker.
- **Near-parallel curved faces flicker too.** Curved roads built from short rotated segments overlap at
  slightly different angles: check per sample point, not per face centre.
- **Automate it.** A unit test that scans every visible part pair (transparency < 0.9) for coplanar,
  overlapping faces (rotation-aware, 0.01 tolerance) and fails with the pair names and position. Run it
  after every rebuild; it finds hundreds of spots a screenshot never shows.

## 6. Gaps, Holes and Pokes (scan finer than the gap)

- **Coarse scans miss small defects.** A 1.5-stud grid missed 0.1-stud grooves beside ramp walls, thin slits
  beside hole fills and a 1-stud terrace corner poking through a ramp top. Scan walkways at about
  0.2 × 0.3 studs and the edges of every fill/ramp at 0.1.
- **Raycast what you mean.** For "is there solid ground", use `RespectCanCollide = true` so tree crowns
  above don't count as terrace. For "what does the camera see", skip see-through parts and foliage models.
- **A slit is long, a dent is not.** Flag a low spot with high ground on two opposite sides only if the slit
  continues for about a stud; a 0.2-deep dent at an open cliff rim or a grass lip over a concave corner is
  not a hole.
- **Fill holes tucked under the edge.** A fill block reaches ~1 stud under the terrace it meets and only
  ~0.3 toward open ground, so it never sticks out of a cliff face. Removing something after filling (a stray
  end cap) can reopen a hole: run one more fill pass after any removal.
- **Ramp ends.** A diagonal ramp meeting a stepped terrace leaves corners poking above the slope and a
  hairline at the landing. Cover the last stretch with a thin plate in two steps (steeper, then gentle onto
  the landing) that clears the highest terrace corner under it, and let the side walls overlap the walkway
  by ~0.2.
- **One height per surface.** Sand or paving built from slabs at two slightly different heights shows black
  lines at grazing angles; give each surface type one top height.

## 7. Placement With Care (nothing should look dropped)

- **Nothing stands on a path.** No hill, house, tree or rock over any path piece, stepping stones included.
- **Buildings get room.** No tree trunk or crown within ~3 studs of a house; hills keep ~5 studs from paths,
  homes, fences and water.
- **Props fit their holders.** A planter needs plants sized for it (a full bush pokes through the rail);
  ground clumps must not be wider than the hilltop they sit on.
- **Composition beats scatter.** A formula scatter reads as random. Give each area a focal point, a clearing,
  a path through it, groups of 3–5 instead of even spacing, and a reason to walk there.
- **Leftover blockout markers.** Labels, marker cubes, flat zone sheets and debug pads from the greybox must
  be removed (or hidden) in the dress pass; add a test that fails if any come back.
- **Deterministic builds.** Seed variation from position, and sort dictionary keys before iterating (`pairs`
  order is not stable), so every rebuild gives the identical map and test results are repeatable.

## 8. Ground and Path Networks

- Design the plaza, roads, ramp landings and plot spurs as **one connected network**: roads flow into the
  plaza through open mouths with a joint band, never ending against a curb.
- **One edge kit everywhere** (same curb size, colour and studs on every road, plaza and landing, a post at
  every curb end). Mixed edges are what makes a map look generated.
- A rounded-square plaza keeps a clean edge in blocks; a round plaza turns into a staircase of short curbs
  at eye height.
- When a road meets a ramp at a sharp angle, put a small paved square in line with the ramp end and bend the
  road into the square, not into the ramp (a direct bend becomes a hairpin). Keep every joint under ~9°.
- Walking-time tests (spawn to goal in N seconds) pin road shapes: change curves on a board first.

## 8a. Brick-Style Water Players Can Swim In

Studded Part plates give the toy look, but Parts don't let a player swim. Keep the plates as decoration and put
invisible Terrain water under them:
- Fill `Enum.Material.Water` with `Terrain:FillBlock` from about y -16 up to just under the plate tops (-0.1),
  under every sea and enclosed-pool cell, plus the open sea out to the map edge. Merge cells into rectangles first.
  One FillBlock per rectangle, with `task.wait()` every ~200.
- Hide it: `WaterTransparency = 1`, `WaterReflectance = 0`, `WaterWaveSize = 0`, `WaterWaveSpeed = 0`.
- Make the old solid sea Part `CanCollide = false` (keep `CanQuery` if scripts raycast for it by name).
- The solid sea Part was often the only floor under the island. Thin beach sand over nothing lets a swimmer slip
  under it and fall out of the map. Put invisible, solid floor blocks under every land cell (top = water level).
- Swimmers can't climb a vertical edge. Two invisible steps in the first two water rows (about -1.0 and -2.2)
  let them stand up and walk out.
- Test in Play: swim out, swim back, walk onto the beach, and do the same in each enclosed pool. With
  StreamingEnabled, Terrain streams too, so a client teleport right after Play starts can drop through water
  that hasn't loaded. Call `Player:RequestStreamAroundAsync` or wait before the test.
- Water that is only knee deep (lagoons, rivers on a 1-stud bed) can't be swum in; deepen the bed if it should be.

## 9. Map Review Walk (before calling any map change done)

- Walk the whole map, not only what changed: ~14 fixed spots at player eye height (arrival, each zone,
  each ramp top and foot, each landmark, a plot front, the beach) plus one aerial shot. Take the photos in
  Play mode.
- List every problem seen, with its photo, even the ones out of scope. The owner will find what you skip.
- Label rough work honestly on boards ("blockout", "placeholder") so nobody mistakes it for final.
- Turn every defect the owner had to point out into an automatic check (see sections 5–7).


## 10. Universal Build–Audit–Compose Workflow (Zero Whack-a-Mole, Low Token Cost)

Never fix visual or placement defects one screenshot at a time or rebuild the entire map on every tiny tweak. Use this general workflow for any Roblox build (maps, roads, junctions, interiors, props, or modular kits):

0. **Fresh Research Before Every Design or Polish Pass (Mandatory):**
   - Before drafting options on a BEFORE board or writing build code for *any* specific map task (layout, cliffs, footpaths, props, lighting, buildings), run fresh web research on current stylized/LEGO/cozy-3D game environment best practices for that exact task.
   - Cite concrete design principles (e.g., Rule of Triangles, staggered setbacks, multi-tier elevation, pathway hierarchy, buttress engineering) directly on the BEFORE board so options are grounded in craft, not guesswork.
   - **Strict 90° Grid + Zero-Flicker Partitioning (Preferred for AI-built LEGO/Toy-Brick maps):** Avoid free-angle diagonal ramps cutting across orthogonal terrain rows or trig-curved cliff/beach bands that create seam glitches. Snap terrain, cliffs, ramps, roads, and curbs to a strict 4-stud / 8-stud orthogonal grid, break the "grid trap" with **asymmetric stepped coastlines, staggered plot setbacks, 3–4 elevation tiers, and offshore islets**, and partition touching boxes strictly non-overlapping (or offset layered surfaces by `>= 0.04` studs) so `Flicker_Test` stays at **0 pairs**.

1. **Universal Defect Scanner (run before asking the owner to review):**
   Keep one fast (~2 s) automated `WorldAudit` test that scans the *entire* build for universal defect classes — catching problems the owner never had to mention:
   - **Prop-vs-Structure clipping:** Check *every* prop/decor bounding box (including small plants, tufts, lamps, benches, signs — not only trees/rocks) against all walkable and structural surfaces (`Path`, `Paving`, `Curb`, `CurbPost`, `CliffBand`, `Wall`, `Stairs`, `Door`).
   - **Prop-on-Prop stacking:** Flag unintended overlapping props (e.g. mismatched-scale flowers or tufts stacked on the same spot, or overlapping non-cluster props).
   - **Full-width junction seam scan:** Never check only road centerlines. Sample across the *full width* (left edge, center, right edge) of every road-to-plaza mouth, ramp apron, bridge head, and doorway to catch green/void gaps, jagged triangular notches, or overhanging trim/joint bands.
   - **Directional prop orientation:** Any prop with a hero front (flowers, bushes with berries, fruit trees, benches, signs, shopfronts, lanterns) must have its forward vector dot-product `>= 0.35` toward the nearest walkable path, clearing, or sightline (never backwards or sideways).
   - **Universal support / no floating parts:** Raycast straight down from the bottom of *every* grounded part (every individual grass blade, flower stem, lamp post, sign post, bench leg, rock, tree trunk) against solid ground/structures. If any blade or post hangs past its dune/planter/ledge (`gap > 0.25` studs), fail immediately.
   - **Path alignment & `SurfaceGui` facing:** When a map uses an orthogonal/grid style, assert axis-aligned `LookVector` on all paths/boardwalks so point-to-point helpers (`CFrame.lookAt`) never slip in unintended diagonals or disconnected stubs. For `SurfaceGui` signs/labels (remember: `NormalId.Front` faces `-Z`, `Back` faces `+Z`), verify text faces the approaching player and reads right-side up.
2. **Smart Semantic Composer (how to assemble things cleanly):**
   Replace scattered ad-hoc `CFrame` drops with one shared `Place` / `Compose` helper:
   - **Auto-clearance:** Before parenting a prop, test `GetPartBoundsInBox` against roads/curbs/walls/existing props; nudge outward along the surface normal or skip if blocked.
   - **Auto-facing:** Compute yaw toward the nearest road segment, clearing center, or landmark (+ small ±15–25° organic jitter) instead of random `0..2π`.
   - **Cluster recipes:** Assemble Big–Medium–Small groups (hero anchor + supporting medium + base details tucked at roots/corners) from reusable recipes so every zone looks hand-composed and balanced across all quadrants.
   - **Budget-neutral repeated zones (`×N`):** When dressing repeated zones (player plots, bases, arenas, stalls), clear placeholder foliage/clutter first and budget `per-zone × N` so detailed builds stay well inside the place's part budget.
3. **Batch-fix by root cause + fast zone-only iteration:**
   - Never hard-code "move prop #4 by 2 studs"; fix the generator rule so *every* instance on the map fixes itself at once.
   - While iterating, rebuild **only the touched zone/module** (<1 s) and re-run `WorldAudit` until it reports **0 defects**.
   - Run **one** full-map rebuild + **one** full Play test suite + **one** visual review pass at the end before saving.
   - **Close-up (5–8 studs) & straight top-down junction inspection:** Wide 30-stud and low-angle shots hide floating blades, curb clips, backwards signs, and crooked/disconnected path joins. Before handing off to the owner, capture and inspect at least **one close-up photo at 5–8 studs** for every new/modified prop or sign, plus **one straight top-down overhead shot** of every new/modified path, ramp, bridge, or zone junction.
