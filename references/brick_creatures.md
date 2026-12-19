# Brick-built creatures (pets, monsters, mounts)

The look of viral Roblox pet and creature games: chunky blocks, a recessed square panel on every big face,
round studs on top surfaces, flat bold colours, Neon only on elemental accents (flames, bolts, gems, glowing spots).
Built from native Parts, so it is cheap, animatable with `Motor6D`, recolourable for variants, and needs exactly
one uploaded image (the panel tile) for a whole roster.

**No AI model is involved.** Each creature is a hand-designed part list (JSON). Concept art from an image
generator is still useful for character, colours and features, but it is read by eye, not converted.

## Why not the other routes (tried on a real project)
- **Image-to-3D (Hunyuan3D, 2mini and 2mv multi-view) + projection painting:** good, faithful smooth meshes, but
  smooth and round reads as a vinyl toy, not a Roblox creature. The owner rejected it: "the skin is so smooth".
- **Voxelising that smooth mesh into cubes:** a round design cut into cubes becomes a shapeless blob with noisy
  colour. Block creatures must be *designed* in blocks, not converted.
- **Studio `generate_mesh`:** same smooth-mesh problem, plus no control over panels and studs.

## Pipeline
Files are in `scripts/creatures/` of this skill.

1. **Brief:** name, element, personality, in-game height in studs (vary sizes: some knee-high, some taller than
   the player), 2–4 signature features (sprout, flame mane, tusks, antlers...).
2. **Design the spec** (`<name>.json`, see format below). Start from `example_frog.json`. Design in panel units
   (tile = 2 units, creature ~10–25 units tall) and lay out body → head → face → legs → features → accents.
3. **Render and iterate** (headless Blender, Cycles, ~30 s per creature):
   ```powershell
   <python with bpy> scripts/creatures/block_creature.py <spec.json> <out_dir>      # hero, front, back34, scale (next to a 5-stud player)
   <python with bpy> scripts/creatures/block_creature.py lineup <out.png> <spec1.json> <spec2.json> ...   # all at real size
   <python with bpy> scripts/creatures/block_creature.py <icon_spec.json> <out_dir>   # spec "icon": true -> transparent icon.png
   <python with bpy> scripts/creatures/turntable_flipbook.py <spec.json> <out_dir> [frames=12] [px=256]   # turning sprite sheet for UI chips
   ```
   Run as `python -c "import bpy, runpy, sys; sys.argv=['x', ...]; runpy.run_path(r'<script>', run_name='__main__')"`.
   The Tier 2 venv has `bpy`. Read the renders yourself before showing anyone: look for gaps (black slits under
   overhangs), faces hidden behind features, washed-out colour, and a silhouette that reads at a glance.
4. **Upload the panel tile once** (confirm with the user first): `forge_cli.py upload scripts/creatures/panel_tile.png
   --name PanelTile --asset-type Decal`, then resolve the Decal to its Image ID in Studio
   (`InsertService:LoadAsset(decalId)` → the Decal's `Texture`).
5. **Convert to Luau:** `python scripts/creatures/specs_to_luau.py <specs_dir> CreatureSpecs.luau rbxassetid://<imageId>`.

**Loading big generated modules into Studio without pasting them:** serve the output folder with
`python -m http.server 8765 --bind 127.0.0.1`, set `HttpService.HttpEnabled = true` in the (test) place, then in
`execute_luau` set `ModuleScript.Source = HttpService:GetAsync("http://127.0.0.1:8765/<file>.luau")`. Saves pasting
tens of KB through the MCP call. Turn HttpEnabled back off afterwards in a real place. Note: `execute_luau` cannot
write `Lighting.Technology` (needs RobloxScript capability); set it by hand in Properties.
6. **Put both modules in Studio** (`CreatureSpecs` + `CreatureBlockBuilder.luau`, same folder) with `multi_edit`.
   Studio's assistant HTTP allowlist blocks fetching from localhost; don't change that setting, paste instead.
7. **Build and review:** `require(Builder).build(name, CFrame)` → Model facing -Z, feet on the pivot, all parts
   welded to an invisible anchored `Root`. Screenshot one capture at a time. Delete review folders before saving.

## Spec format
```json
{ "name": "Mossbit", "height_studs": 2.5, "units_tall": 11.6, "tile": 2.0,
  "colors": { "moss": [0.56, 0.78, 0.50] },
  "parts": [ {"name": "Body", "pos": [0, 0.6, 1.8], "size": [8, 7, 3.6], "color": "moss"} ] }
```
- Axes: x = side, **-y = front (face)**, z = up, feet at z = 0. Units: `height_studs / units_tall` studs each.
- Part keys: `pos`, `size`, `color` (palette key or `[r,g,b]`), `shape` `box` | `wedge` | `spike` (pyramid, apex +z),
  `rot` [deg x,y,z] (Blender XYZ order), `tiles` (panel texture, default true), `studs` (on top face, one per tile),
  `emit` (≥ 0.25 becomes Neon), `mirror` (adds a copy at -x with rot y/z negated).
- **Colours are sRGB**, the same numbers as Roblox `Color3`. The renderer converts to linear for Blender.
  (Feeding sRGB values straight into Blender washes oranges out to beige.)

## Design rules that worked
- Big head (chibi), readable from the front: layered face plates in front of the head face, each ~0.1–0.15 units
  further out: eye white → iris → pupil → small Neon shine dot offset up-inward. Brows as thin dark bars,
  tilted to set mood (outer end up = cheeky/angry, flat = calm).
- One body colour + one darker accent + one light belly/muzzle colour + one feature colour. Flat, saturated.
- Panels only on big blocks (`tiles` false for eyes, toes, spots, thin plates).
- Studs on 1–2 top surfaces (head, back), not everywhere.
- Avoid ledges under overhangs (a head wider than the block below casts a black slit): match widths.
- Pointed bits (ears, flames, tusk tips, crystals) are `spike`s; zig-zag bolts are thin boxes alternating ±30°.
- Size spread for a roster, e.g. 1.8, 2.2, 2.5, 3.5, 4.5, 5.5, 6.5, 8 studs next to a 5-stud player.

## Roblox facts the builder relies on
- **MaterialVariant panels tile from a block corner** (not the centre). A block whose sides are whole multiples of
  `StudsPerTile` gets clean panels; otherwise a sliver at one edge. `specs_to_luau.py` therefore picks, per block,
  the shared `Forge_Panel_<hundredths>` variant (all using the one image) that fits it best in whole panels.
  The image is greyscale and tinted by `Part.Color`.
- **CornerWedgePart** apex sits above its local (+X, -Z) corner; a centred pyramid = 4 of them, each turned so the
  apex meets the centre. **WedgePart** is high at +Z, sloping down to -Z.
- Cylinder parts have their axis on local X (studs are rotated 90° about Z).
- Spec → Roblox axes: `(x, y, z) → (-x, z, y)`, a proper rotation, so mirrored parts stay correct.
- Part counts land around 40–85 per creature (welds not counted). Weld to one root; rig with `Motor6D` per limb
  group when animation is needed.

## Big creatures from a turnaround sheet (`brick_builder.py`)
Hand-placing a few dozen boxes works for small creatures. A hero creature that has to match a reference sheet
needs a few hundred, so write a short Python script with `creatures/brick_builder.py` that outputs the spec.
Worked example: `creatures/examples/brick_hero_creature.py` (a many-tailed fox, 241 spec parts).

- `lump(name, pos, size, color)`: three overlapping boxes that read as one rounded block. Use these for the body,
  head, upper legs and paws, so limbs are as thick as the body needs instead of one block wide.
- `chain(name, points, radii, color, segs, bands, tip, teeth, ...)`: lumps along a curve for tails, necks and legs,
  with colour bands, a spike tip and a toothed edge where colours meet.
- `ring()` (ropes, collars), `sided()` (one-sided part), `mirror=True` and `group=` (rig group) on every part.
- `pose_groups(groups, pivot, rot)`: rotates whole rig groups, e.g. to raise the chin.
- Measure from the sheet: read each feature's position as a fraction of the sheet's box (front for x, side for y,
  height for z) and convert with one scale, as the example's `X/Y/Z` helpers do.
- Long repeated features (tails, spines, tentacles) get the same length and an even fan, split into two depth
  layers by alternating how far back they lean. Placing each tip where it appears on the sheet makes them short
  and stacked, because a front or side view hides depth and the sheet's views rarely agree in 3D.

### Expressions
`face(expression, eye_center, eye_w, eye_h, face_y, mouth_center, mouth_w)` builds the eyes and mouth and returns
a head tilt for `pose_groups`. `expression` is a preset name from `brick_builder.EXPRESSIONS` (neutral, cheerful,
elegant, cocky, sleepy, angry, surprised, sad, determined) or your own dict in the same shape:

```python
{"eyes": {"slant": -4, "lid": 0.34, "liner": 1.0, "iris": 0.95, "look": 0.0, "brow": (0.4, 8), "under": False},
 "mouth": "line", "pose": [-7, 0, 0]}
```
- `lid` (0 to 1) is the biggest lever: about a third closed reads calm or aloof, wide open reads happy or shocked.
- `brow` is (height above the eye, angle). A positive angle lifts the outer end (stern, angry); a negative one
  lifts the inner end (sad, worried).
- `liner` is the length of the coloured flick past the outer corner; long reads elegant, none reads soft.
- `iris` below 1 with `look` pushes the gaze sideways, which reads aloof or smug.
- `mouth`: line, smile, smirk (with `mouth_side`), frown, open. `pose` x below 0 lifts the chin.
- One-sided looks (a raised brow, a wink): give `"eyes": {"R": {...}, "L": {...}}`.
- Several expression sets on one head: call `face(..., group="Face_smug")` per set and hide all but one in game.
  The mesh export keeps each face group as its own small mesh, so swapping is a visibility toggle.
Pick the creature's default expression with the owner from a sheet of presets rendered on its own head.

### Check against the sheet and ship as meshes
```powershell
python scripts/forge_cli.py brick-render creature.json renders/              # front, left, back, top, 3/4
python scripts/forge_cli.py brick-compare sheet_views/ renders/ compare.png  # equal height + silhouette overlay
python scripts/forge_cli.py brick-export creature.json mesh/                  # one textured mesh per rig group
```
- `brick-compare` reads `view_front/left/back.png` (from `sheet-split`). Grey is shared, red is sheet only, blue
  is model only. The overlap number finds proportion errors; it does not prove likeness, so judge the 3/4 and top
  views by eye as well. Expect around 0.7 to 0.8 for a good brick version of a smooth sheet.
- A creature over about 150 Parts should ship as `brick-export` meshes: the worked example's 591 Parts become 18 meshes
  (13.7k triangles) with four 1024 px textures (head, body, legs, tails) and `pivots.json` for the `Motor6D`s,
  in Roblox axes and studs. It also renders `mesh_front/left/q34.png`; compare them with `brick-render` to confirm
  the bake kept panels and colours.
- `--lite` deletes faces buried inside other boxes of the same group and uses 8-sided studs. `--no-bevel` drops
  the edge bevels, which are most of the triangles. Worked example: 13.7k triangles full, 11.3k with `--lite`, 4.1k with
  both. At play distance the three look nearly the same; up close the no-bevel edges are sharper. Use full for
  shop and inventory close-ups, `--lite --no-bevel` for creatures that follow players around in numbers.
- In Studio set every MeshPart to RenderFidelity Automatic and CollisionFidelity Box, with CanCollide, CanTouch
  and CanQuery off; one invisible root box handles collision. `report.json` lists these under `studio`.
- `--blocks <path>` uses a project's own `block_creature.py` when it has drifted from the skill's copy.

## Props and scenery kits (`brick-kit`)
Static props in a brick game use the same spec format and builder, so they match the creatures. Worked example:
`creatures/examples/brick_props.py` (crate stack, stone lantern, 8-stud fence bay, rock cluster, barrel).

```powershell
python scripts/creatures/examples/brick_props.py props/
python scripts/forge_cli.py brick-kit props/ kit_out/ --tiling
```

### What makes a prop look finished (measured against a shipped game's set)
A first kit at the same triangle cost looked like toys next to the game's own props. The difference was
composition, not detail budget:
- **Real size.** Design with one unit = one stud and check against the 5-stud player: a tree around 20 studs,
  a rock 7 to 8 wide, a fence bay 8 long. Toy-sized props read as cheap.
- **Turned pieces.** Half or more of the blocks turned a few degrees (yaw for clumps and stones, a lean for
  posts and branches). Everything square and centred reads as a placeholder.
- **Two or three shades per material** (`rock`, `rockl`, `rockd`) instead of one colour each.
- **Small accents**: moss with studs, pebbles, a grass tuft, flowers, rope, a vine.
- `report()` lists `coplanar_faces`: blocks whose faces lie in one plane, face the same way and overlap.
  They z-fight in Roblox and render as black patches. Shorten one, or make it a hair taller (0.01).
- `report()` `size_units` is the true box extent (rotated corners), so read sizes straight against the player.
- Round things (barrels, lily pads, buoys) use `s.octagon(name, pos, width, height, color, top=True)`; the builder
  has no cylinder shape.
- Parts named `Preview...` show context on the board (the water around a shore piece) and are left out of the
  `brick-kit` meshes.

### Two export modes
| | `--tiling` (default for props) | atlas (no flag) |
|---|---|---|
| Meshes per prop | one per colour (about 8 to 14) | one, plus `_glow` |
| Texture | one 128 px panel tile per colour (`tiles/panel_<rrggbb>.png`), shared by the whole kit | one baked atlas for the kit |
| Panels on big props | sharp at any size (the tile repeats) | blur once a panel gets under 24 px |
| In Studio | `TextureID` = the piece's tile | `TextureID` = the atlas |

- Tiling suits anything larger than a crate and any kit that keeps growing. The example kit needs 8 tiles in
  all, and a new prop in the same palette needs no new upload. Pieces without panels (`_plain`) take only
  `Color`.
- Checked in Studio: UVs beyond 0 to 1 repeat on a MeshPart, and an opaque tile gives crisp panels in the
  right colour. A texture on a MeshPart shows its own RGB and ignores `MeshPart.Color`, so one shared
  transparent overlay does not work. A SurfaceAppearance (Overlay alpha or `Color` tint) would allow one
  shared texture, but it made script-built test meshes vanish; try it again only on uploaded meshes.
- Atlas suits a handful of small props: one mesh each, but `kit.json` reports `px_per_panel_min` and warns
  under 24 px. A shipped game's nature set (20-stud trees) got 8 px per panel at 1024 in one atlas.
- Glow parts (`emit` 0.25 or more) become `<Prop>_glow.glb`, a Neon MeshPart in the colour `kit.json` gives.
- Buried faces are dropped and studs are 8-sided. Box bevels are off unless `--bevel` or the spec sets
  `"bevel": true`.
- Budgets: small clutter 100 to 400 triangles, normal props up to about 1,000, landmarks up to 2,500
  (`brick-kit` warns above that). The example kit is 264 to 472 per prop.
- Keep one-box floors, walls and platforms as Parts with the panel MaterialVariant; a mesh gains nothing there.
  Props of about 10 to 30 Parts are also fine left as Parts; convert the heavy ones (a 236-Part campfire).
- Props whose length changes (fences of any length, stairs, bridges) can be built with Studio's
  `generate_procedural_model` instead, so they stretch without new meshes.
- In Studio: RenderFidelity Automatic, CollisionFidelity Box; for small clutter also CanCollide, CanTouch,
  CanQuery and CastShadow off. Check `kit_lineup.png` (props next to a 5-stud player) before uploading.
