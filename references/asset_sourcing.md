# Asset sourcing: reuse, then Studio, then local AI, then code

Before making any asset, go down this ladder and stop at the first step that gives a good result.
Each step is cheaper or more reliable than the one below it.

| Step | Use when | Tools |
|---|---|---|
| 1. Reuse | The place, the user's inventory, their group or the Creator Store already has a fitting asset | Studio MCP `search_asset` (scope `auto`), then `insert_asset` |
| 2. Generate in Studio | You need a new mesh, texture, material, model, scene, avatar or animation and Studio is connected | Studio MCP `generate_*` tools (below) |
| 3. Local AI (Tier 2) | Studio generation is unavailable or wrong, you need an offline or batch job, or you need a file (FBX/GLB) to edit | `forge_cli.py image-to-3d`, `rig-mesh`, `text-to-motion`, `sfx --mode tier2`, `music` |
| 4. Build from code (Tier 1) | Stud/voxel style, VFX textures, simple SFX, or everything else failed | Parts + `Motor6D`, `vfx-tex`, `vfx-flipbook`, `vfx-mesh`, `sfx --preset`, `luau-anims` |

For **audio and music**, use the dedicated Audio Sourcing Ladder in `references/audio_workflow.md` (VST3 `Surge XT` + `pedalboard` + dry one-shots for BGM/motifs/harmonic UI, recordings/CC0/AI foley for physical sounds).

## Step 1: reuse

- `search_asset` with `scope: "auto"` checks the universe, its group, the user's inventory, then the Creator Store.
  Set `assetType` (`Model`, `Mesh`, `MeshPart`, `Image`, `Audio`, `Package`...) when you know it.
- Inserted assets are untrusted until inspected: list every Script inside before running anything.
- If a result's `creatorId` differs from the place owner, name both owners and ask before inserting.

## Step 2: Studio generation (Roblox cloud, no local GPU)

| Need | Tool | Key arguments |
|---|---|---|
| Textured mesh from text | `generate_mesh` | `textPrompt`, `size {x,y,z}`, `maxTriangles` (12-20000), `segmentation` `auto\|none\|explicit` + `partNames` (max 8), `async` |
| Re-texture an existing MeshPart/Model | `generate_texture` | `textPrompt`, `instance_path`, `model` `Fast\|Quality`, optional `hintImage`. Replaces the source in place. |
| Tiling surface material | `generate_material` | `materialId`, `baseMaterial`, `materialPattern` `Regular\|Organic`, `materialDescription`. Set both `Material` and `MaterialVariant` on parts. |
| Parametric model from primitives (stud style fits) | `generate_procedural_model` | `prompt` (user's own words; name the attributes to expose), `segmentation`, `attachedImageUri`, `async` (default to true) |
| A whole area of models | `generate_scene` | `textPrompt` and/or `images`, `boundingBoxPosition`, `boundingBoxSize`, `useMeshGen` |
| R15 animation, or R6 to R15 upscale | `generate_animation` | `textPrompt` (user's exact words), `duration` 1-30 s, `instance_path` of the rig, or `inputAssetId` |
| New rigged R15 avatar | `generate_avatar` | `textPrompt`, `avatarName`, `pipelineName` `npc\|modesty`, `dynamicHead`, `r15Plus`, `async` |
| Rig an existing model | `auto_setup_avatar` | |
| Split a mesh into parts | `segment_mesh` | |

- Long jobs: pass `async: true`, keep working, and call `wait_job_finished` only when the result is needed.
- After generation, read back the result (`inspect_instance`, `screen_capture`) before building on it.
- For hero creatures in a stud/LEGO style, `generate_procedural_model` usually beats a neural mesh.

## Step 3: local AI (Tier 2)

See `tier2_local_ai_guide.md` and `cli_commands.md`. Typical chains:

- Concept image to rigged creature: `image-to-3d concept.png out/`, then `rig-mesh` with `--rig quadruped`.
- Any GLB/OBJ/FBX (from Studio, a store or Blender) to rigged FBX: `rig-mesh mesh.glb out/ --rig biped_r15 --max-tris 8000`.
- Text to humanoid motion: `text-to-motion "heavy club smash" out/Slam.rbxmx`.
- Get the FBX into Studio: Studio's `rbx-import-asset` skill (Open Cloud upload, then insert), or `forge_cli.py upload --asset-type Model` and `insert_asset`.

## Step 4: build from code (Tier 1)

Stud/voxel characters from Parts + `Motor6D`, procedural VFX textures and flipbooks, preset SFX, and
code-built KeyframeSequences (`luau-anims`). No uploads, so nothing can fail moderation.

## 2D art (icons, thumbnails, hand-painted VFX frames)

Claude Code has no built-in image generator. In order:
1. The user's own art or screenshots.
2. An image-generation tool, only if one is connected in this session.
3. Procedural art (`vfx-tex`, `vfx-flipbook`, `icon-utility`) or a 3D render (`blender-rig --render-icon`).

Then always finish with `icon` / `thumbnail` / `flipbook --remove-bg`.

## After any upload

- New assets can show blank or invisible until moderation passes, or until the place is granted access
  (asset privacy). Read the Output error before assuming the file is broken.
- Record IDs with `asset-to-studio` so `AssetManifest.luau` stays the single list of IDs.
