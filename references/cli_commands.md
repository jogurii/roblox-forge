# forge_cli.py command reference

All 28 commands, read from the CLI's own argument parser (2026-12-01). Run as:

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
| `sfx` | `output` `--preset coin\|click\|hit\|explosion\|whoosh\|laser\|powerup\|boss_slam\|roar\|shine\|error` `--prompt "text"` `--duration S` `--pitch 1.0` `--seed N` `--mode auto\|tier1\|tier2` | `.ogg`/`.wav`/`.mp3`. Tier 1 = procedural presets; Tier 2 = Stable Audio Open from `--prompt`, only with `--mode tier2` (gated weights, commercial OK under USD 1M revenue); `auto` stays Tier 1. |
| `sfx-batch` | `jobs.json` `out_dir` `--takes 3` `--seed 1234` `--mode auto\|tier1\|tier2` | Whole sound list in one go: Stable Audio Open loaded once (tier2) or presets (tier1), N takes each, trimmed/faded/normalised, silent/clipped flagged, `batch_report.json` + `index.html` listening page. See `audio_workflow.md`. |
| `sfx-audition` | `folder` | Writes `index.html` (play, Keep/Maybe/No, notes, copy picks) for any folder of `.wav/.ogg/.mp3`. |

## 3D meshes, rigs and animation

| Command | Arguments | What it does |
|---|---|---|
| `image-to-3d` | `image output_dir` `--name` `--rig biped_r15\|quadruped\|boss_titan` `--quality auto\|fast\|hero` `--backend auto\|triposr\|hunyuan3d\|zerogpu` `--mode` | Image to mesh (`fast` TripoSR, `hero` Hunyuan3D-2mini), then rigged. |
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
| `upload` | `file` `--name` `--desc` `--asset-type Decal\|Model\|Audio\|Animation` `--force` | Uploads one file; skips files already uploaded unless `--force`. Needs `~/.roblox_forge/.env`. |
| `asset-to-studio` | `inputs...` `--out AssetManifest.luau` | Uploads files/folders, then writes `AssetManifest.luau` (resolves Decal IDs to Image IDs). |
| `resolve-decal` | `decal_id` | Finds the real Image ID (or `rbxthumb://`) behind a Decal ID. |

Uploads are outward-facing: they publish to the user's Roblox account. Confirm with the user before the
first upload in a session, and never read or print the `.env` key.
