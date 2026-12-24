# forge_cli.py command reference

All 46 commands, read from the CLI's own argument parser (2026-12-01). Run as:

```powershell
python <skill-dir>/scripts/forge_cli.py <command> [args]
```

Use the Python that has `requirements.txt` installed. Do **not** add `-I` (isolated mode): it hides user
site-packages, and the CLI then fails with `No module named 'cv2'`. Every command prints JSON; read it
instead of assuming success. `--mode auto` uses Tier 2 local AI when ready and falls back to Tier 1.

## Setup and status

| Command | Arguments | What it does |
|---|---|---|
| `doctor` | none | Checks Python packages, ffmpeg, Open Cloud key, headless Blender, Kinearc and Tier 2 models. Run first on a new device. |
| `tier2-status` | none | GPU, VRAM and which Tier 2 repos are ready. |
| `setup-guide` | none | Prints install commands for the Tier 2 stack (8 GB GPU). |
| `registry` | none | Lists every asset already uploaded (cached by SHA-256). |

## 2D: icons, thumbnails, flipbooks

| Command | Arguments | What it does |
|---|---|---|
| `icon` | `input output` `--size 512` `--padding 0.09` `--bg-mode auto\|flood\|chroma\|grabcut\|ai` `--no-grabcut` `--no-bg-remove` `--tolerance 24` `--outline N` `--outline-color "#10121a"` `--shadow` `--punch-holes` | Cuts out the background, trims, outlines and exports a square UI icon PNG. |
| `icon-utility` | `bag\|gear\|shop_basket output` `--size 256` | Crisp white top-bar glyphs on transparent background. |
| `thumbnail` | `input output` `--width 1920` `--height 1080` | Crops and colour-grades a 16:9 game thumbnail. |
| `flipbook` | `input_dir output` `--grid 2\|4\|8` `--size 1024` `--remove-bg` | Packs your own frames into a ParticleEmitter flipbook sheet. |

## VFX

| Command | Arguments | What it does |
|---|---|---|
| `vfx-tex` | `preset output` `--size 512` `--seed 42` | White+alpha texture. Presets: `shockwave_ring`, `slash_arc`, `magic_circle`, `star_flare`, `lightning_streak`, `aura_wisps`, `fracture_cracks`, `wind_ribbon`. |
| `vfx-flipbook` | `preset output` `--grid 2\|4\|8` `--size 1024` `--seed 42` | Procedural animated sheet. Presets: `lightning_arc`, `plasma_burst`, `slash_sweep`, `aura_flames`, `void_vortex`. |
| `vfx-mesh` | `preset output_dir` `--name VfxMesh` `--scale 6.0` | UV-unwrapped FBX via headless Blender. Presets: `tornado_cone`, `slash_crescent`, `shockwave_torus`, `impact_crown`, `dome_barrier`, `orbital_halo`. |

## Sound

| Command | Arguments | What it does |
|---|---|---|
| `sfx` | `output` `--preset coin\|click\|hit\|explosion\|whoosh\|laser\|powerup\|boss_slam\|roar\|shine\|error` `--prompt "text"` `--duration S` `--pitch 1.0` `--seed N` `--mode auto\|tier1\|tier2\|colab` | `.ogg`/`.wav`/`.mp3`. Tier 1 = procedural presets; `tier2` (this PC) and `colab` make it from `--prompt` with the optional `local-ai-forge` skill; `auto` stays Tier 1. |
| `sfx-batch` | `jobs.json` `out_dir` `--takes 3` `--seed 1234` `--mode auto\|tier1\|tier2\|colab` | Whole sound list in one go: one AI model load (tier2 on this PC, colab on a Colab GPU; needs `local-ai-forge`) or presets (tier1), N takes each, trimmed/faded/normalised, silent/clipped flagged, `batch_report.json` + `index.html` listening page. See `audio_workflow.md`. |
| `sfx-audition` | `folder` | Writes `index.html` (play, Keep/Maybe/No, notes, copy picks) for any folder of `.wav/.ogg/.mp3`. |
| `sfx-reference` | `source` `out_dir` `--start S` `--end S` `--top 40` | Measures a reference gameplay clip's SFX (length, brightness, sub/body/presence/air split) into `reference_report.json`, exports the strongest events as snippets with a listening page. Rough when music/voice are mixed in. |
| `sfx-library` | `index\|search\|pick` `root` `[out_dir] queries...` `--max-dur S` `--kind` `--limit 60` `--rebuild` | Indexes a local library (any ffmpeg format: 24-bit, float, 96-192 kHz), searches pack/file names (every word of a query must match), and `pick` copies matches as cleaned 44.1 kHz/16-bit previews with a listening page and `library_picks.json` (source paths for licence records). |
| `sfx-layer` | `recipe.json` `output.wav` `--base DIR` | One layered SFX: file layers (gain, offset, pitch, trim, reverse, high/low-pass) plus synth `thump` (felt low end) and `click` (crisp transient), optional `drive` saturation; cleaned for its kind and loudness-matched. |
| `sfx-board` | `board.json` `out_dir` `--base DIR` | Sound board: per game moment, copies finalists (cleaned, loudness-matched to the loudest-50 ms target) and renders blend recipes into `<moment>/`, with `board_report.json` (sources, licences, recipes) and a listening page. |
| `sfx-loop` | `source` `output` `--length S` `--xfade S` `--start S` `--bpm N --bars N` `--preview` | Seamless stereo loop for ambience/music: equal-power crossfade of the tail over the head (music: searches +-5 % around bars*60/bpm and a start near `--start` for the best-matching seam, because generated music drifts from the requested tempo; reports `effective_bpm`; `--no-search` to cut exactly; 40 ms fade); reports `seam_jump` (~1 = inaudible); `--preview` writes the loop twice to hear the seam. |
| `music` | `jobs.json` `out_dir` `--takes 2` `--seed 1234` `--where pc\|colab` | Original instrumental music with ACE Music through the optional `local-ai-forge` skill. On an 8 GB GPU: 2-3 min per 60 s take after loading. Jobs: `name, caption, bpm, key, duration`. Writes stereo WAVs + listening page; loop with `sfx-loop --bpm --bars`. |
| `voice-babble` | `text` `output` `--f0 400` `--speed 1.0` `--density 2.2` `--seed 3` | Cozy vowel-blip NPC "speech" made in code (no real voice, language-free); f0 sets the character (high ~520, mid ~380, low ~240). |
| `voice-toonify` | `source` `output` `--pitch 1.33` `--tempo 1.08` | Makes a voice clip toony: pitch and formants up together (ffmpeg rubberband), brighter; use it to build a character's reference voice. |
| `voice-lines` | `lines.json` `characters.json` `out_dir` `--takes 2` `--seed 7` | Chatterbox (MIT, `<AI dir>/.venv_tts`) performs each line in its character's reference voice (`voice_ref`, `exaggeration`, `cfg` per character); peak-limited to -1 dBFS; Perth AI watermark kept; listening page. |

## Review evidence

| Command | Arguments | What it does |
|---|---|---|
| `evidence contact` | `video out` `--frames 12` `--cols 4` `--width 480` | Labelled grid of evenly spaced video frames. |
| `evidence side` | `images... out` `--labels` `--height 720` | Two or more images side by side at the same height. |
| `evidence grid` | `images... out` `--labels` `--cols 2` `--cell 640` | Labelled sheet of images. |
| `evidence frames` | `video out_dir` `--times 1.5 3.0` `--width` | Saves the frames at the given seconds. |

## 3D meshes, rigs and animation

| Command | Arguments | What it does |
|---|---|---|
| `image-to-3d` | `image output_dir` `--name` `--rig biped_r15\|quadruped\|boss_titan` `--quality auto\|fast\|hero` `--backend auto\|pixal3d\|pixal3d-colab\|triposr\|hunyuan3d\|zerogpu` `--faces 8000` `--mode` | Image to mesh with the one installed model (`fast` TripoSR, `hero` Hunyuan3D-2mini). Stops and lists the options when none is ready. `--backend zerogpu` uploads the image to a public Hugging Face Space, so ask the owner first. `--mode tier1` makes a placeholder body only. Rig the mesh with `rig-mesh`. |
| `mesh-clean` | `mesh output_dir` `--name` `--tris 7000` `--colors 6` `--symmetry x+\|x-\|none` `--merge 0.0005` `--min-island 12` `--smooth-angle 30` `--render 640` `--views-dir views/` `--texture-size 1024` `--palette "#hex,..."` | Heavy AI mesh to low poly: merge, drop junk, symmetrize, decimate, N flat colours on one palette texture, smooth by angle. Writes GLB, FBX, palette PNG and `compare.png`. Shape-only mesh (local Hunyuan3D): `--views-dir` bakes an anti-aliased texture (baked at 2x, overlapping views blended) from the `sheet-split` views, each view warped elastically onto the mesh outline so markings land on their parts (`outline_fit_before_after_warp`); `--palette` snaps to the detail sheet's hex values; `--texture-size 0` gives one flat colour per face instead. |
| `ai-paint` | `mesh image output_dir` `--name` `--palette "#hex,..."` `--texture-size 1024` | Local Hunyuan3D-2 Paint (turbo) textures an existing mesh from one reference view (background cut out), then stretches saturation and brightness and snaps to the palette. Runs on 8 GB (CPU/GPU model swap, fp16 UNet, PyTorch rasterizer, no CUDA toolkit); about a minute. Needs the delight and paint-turbo weights (about 11 GB) once. Good on the face and front; tail tips seen from behind, ropes and lettering come out faded or invented, so follow with `mesh-paint`. Writes `<name>.glb`, `<name>_texture.png`, and the unsnapped `<name>_aipaint.glb`. |
| `mesh-fit` | `mesh views_dir output_dir` `--name` `--iters 2` `--strength 1.0` `--views front,back,side` | Moves a generated mesh's vertices so its front, side and back outlines match the sheet-split views, at one scale for all views (keeps the drawing's proportions). Mirrored meshes stay mirrored; UVs stay, so a painted texture follows. About 5 minutes. Reports `outline_fit_per_pass` and `max_move_of_size`; warns when a view gets worse. Leave `side` out when it stretches the body (the sheet's side and 3/4 views often disagree). Outlines only: it cannot see a head or muzzle inside them. Run before rig-mesh. |
| `mesh-reshape` | `mesh spec output_dir` `--name` | Scales parts by soft ellipsoid regions in box fractions (`regions[]`: center, half, scale, pivot, core), e.g. widen a head the generator made too narrow. `"tris"` lowers the triangle count on a copy with fresh UVs and bakes the old texture onto it, keeping painted detail with bigger facets. Warns when a region moves no vertices. |
| `brick-render` | `spec output_dir` `--views` `--samples` `--blocks` | Renders a brick creature spec orthographic front/left/back/top plus a 3/4 view with the `block_creature.py` look, transparent background. |
| `brick-compare` | `views_dir render_dir out_png` `--views` | Sheet views next to `brick-render` views at equal height with a silhouette overlay (red = sheet only, blue = model only); prints overlap and width/height per view. |
| `brick-export` | `spec output_dir` `--texture` `--blocks` `--lite` `--no-bevel` | Joins a brick creature into one textured mesh per rig group (GLB), bakes panels and colours into four textures, writes `pivots.json` for the Motor6Ds and preview renders of the meshes. `--lite` drops buried faces and uses 8-sided studs; `--no-bevel` drops edge bevels (worked example: 13.7k to 4.1k triangles). |
| `brick-kit` | `specs... output_dir` `--tiling` `--name` `--texture` `--bevel` `--blocks` | Static brick props (spec files or folders) to meshes with pivots at the bottom centre. `--tiling`: one mesh per colour repeating a 128 px panel tile per colour (sharp at any size; tiles shared across the kit). Default: one mesh per prop on one baked atlas, with pixels-per-panel check. Glow parts as `_glow` meshes; parts named `Preview...` are skipped (board context only); `kit.json` with triangles, meshes and size in studs; `kit_lineup.png` next to a 5-stud player. Warns above 2,500 triangles. |
| `mesh-paint` | `mesh spec output_dir` `--name` `--grid` | Paints parts by rule on a textured mesh: `chains[].tip` (base colour along a chain, tip colour with a toothed edge; same entries as rig-chains), `bands[]` (twisted stripes on a ring such as a rope collar), `decals[]` (an image on the front-facing surface inside a box). Coordinates are fractions of the mesh box; `--grid` renders front and side views with a 0.1 grid to read them. Writes `<name>.glb`, `<name>_texture.png`, preview renders. |
| `mesh-variant` | `mesh palette_png output_dir` `--variants golden shadow frost bloom ember toxic` `--map custom.json` `--render 420` | Palette-swap variants of a `mesh-clean` mesh: one PNG per variant, `variants.json` (hex, ForgeVFX aura theme, glow colour) and `lineup.png`. Same mesh, so same shape. |
| `sheet-split` | `sheet output_dir` `--names front left back three_quarter` `--threshold 28` `--size 1024` | Cuts a turnaround sheet on a plain background into square per-view images, plus `boxes.png` showing the cuts. |
| `views-to-3d` | `views_dir output_dir` `--name` `--steps 50` `--octree 256` `--seed` `--tol 14` | Local, free shape from `sheet-split` views (front, left, back) with Hunyuan3D-2mv; cuts the background off each view and saves the cut-outs it used. Shape only: colour it with `mesh-clean --views-dir`. |
| `rig-chains` | `mesh chains_json output_dir` `--name` `--render 420` `--force` `--texture palette.png` | Adds bone chains (fan for many tails, mirror for pairs) with a looping follow-through sway to a `rig-mesh` FBX or a plain mesh; writes FBX and `sway.png`. Refuses a chain with no geometry along it (no tails on the mesh, no tail bones); `--force` only for real parts thinner than the radius. Keeps the input rig's skin weights outside the chains; `remove_bones` in the JSON drops a rig bone first; relinks a lost palette texture.. A chain's `rest_turn` (`{"toward": [0,1,0], "deg": 20}`) swings it about its start and keeps that as the new rest shape, to fan parts that overlap in one view. |
| `rig-mesh` | `mesh output_dir` `--name` `--rig ...` `--anim idle\|walk\|run\|attack_slam\|throw_pitch\|victory_bounce` `--height 5.5` `--max-tris 8000` `--mode` | Scales to studs, decimates, fixes normals, rigs (UniRig or Blender fitter), exports FBX. |
| `text-to-motion` | `prompt output` `--name` `--duration 2.0` `--spec-json path` `--mode` | MoMask motion baked to R15, or Tier 1 `.rbxmx` from a keyframe spec. |
| `blender-rig` | `asset_name` `--rig` `--anim` `--export-dir ./assets/rigs` `--proxy-mesh` `--render-icon` `--height 5.5` `--out-script` | Writes a Blender script for rig + 60 fps FBX animation (and optional 3D icon render). |
| `export-anim-rbxmx` | `ThrowWindup\|ThrowPitch\|VictoryBounce\|AttackSlam\|CarryHold output` | Built-in R15 preset as `.rbxmx` for Open Cloud Animation upload. |
| `luau-anims` | `--out path` | `ForgeAnimations` module: KeyframeSequences built in code, no upload needed. |

## Drop-in Luau modules

| Command | Arguments | Module |
|---|---|---|
| `ui-luau` | `--out path` | `ForgeUI.luau`: scale-driven cross-platform UI kit. |
| `vfx-luau` | `--out path` | `ForgeVFX.luau`: auras, mutations, ability FX. |
| `pacing-luau` | `--out path` | `ForgePacing.luau`: screen veils, bobbing, sway, ambience. |
| `compat-luau` | `--out path` | `ForgeCompatAudit.luau`: phone/tablet/console/desktop UI audit and score. |
| `playtest-bot` | `--out path` | `ForgePlaytestBot.luau`: cycles UI states for automated playtests. |

Without `--out` these print the module source.

## Upload to Roblox (Open Cloud)

| Command | Arguments | What it does |
|---|---|---|
| `upload` | `file` `--name` `--desc` `--asset-type Image\|Decal\|Model\|Audio\|Animation` `--force` `--ids-file ids.md` | Uploads one file; skips files already uploaded unless `--force`. PNG/JPG/BMP/TGA upload as **Image** (the returned id IS the Image id, no Studio step; per the Open Cloud assets guide, 2026-12-04; not yet confirmed live on our key, so a rejected Image upload falls back to Decal). `--ids-file` writes/merges a table `name | image id | source`. Needs `~/.roblox_forge/.env`. |
| `asset-to-studio` | `inputs...` `--out AssetManifest.luau` | Uploads files/folders, then writes `AssetManifest.luau` (resolves Decal IDs to Image IDs). |
| `studio-image-id-snippet` | none | Prints the Studio Luau (InsertService:LoadAsset, read `Decal.Texture`) that turns a Decal id into its Image id. Fallback for old Decal uploads; `rbxthumb://` is only 420x420 and breaks sprite sheets. |
| `resolve-decal` | `decal_id` | Finds the real Image ID (or `rbxthumb://`) behind a Decal ID. |

Uploads are outward-facing: they publish to the user's Roblox account. Confirm with the user before the
first upload in a session, and never read or print the `.env` key.

## Brick words and review evidence

| Command | Arguments | What it does |
|---|---|---|
| `brick-word` | `word out_dir` `--style chunky\|stacked` `--color orange` (chunky) `--colors red blue ...` (stacked) `--pitch 11` `--yaw 6` `--res 2000x800` `--no-sticker` | Brick-built lettering (A-Z 0-9 ! ? . , + - : '): writes the part-list spec, a transparent render and a sticker PNG (white rim + dark outline). Needs headless Blender. Example: `forge_cli.py brick-word "THROW!" assets/words --style chunky --color orange` |
| `evidence contact` | `video out.jpg` `--frames 12` `--cols 4` `--width 480` | Video -> grid of evenly spaced frames, each labelled with its time. Uses `-map 0:v:0` so Studio mp4 cover streams do not break it. |
| `evidence side` | `img1 img2 ... out.jpg` `--labels "Before" "After"` `--height 720` | Images side by side at the same height, labelled. |
| `evidence grid` | `img1 img2 ... out.jpg` `--labels A B C` `--cols 2` `--cell 640` | Labelled sheet of images. |
| `evidence frames` | `video out_dir` `--times 0.5 1.5 3` `--width 960` | Extracts single frames at the given seconds. |

`block_creature.py` takes optional camera flags (`--cam-pitch --cam-yaw --cam-dist --cam-target-z --cam-res`, or a `camera` object in the spec); without them the camera is unchanged.
