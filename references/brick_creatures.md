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
