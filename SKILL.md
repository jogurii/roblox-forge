---
name: roblox-forge
description: >-
  Roblox asset and production pipeline plus the build plan for a whole game. Local CLI makes UI icons,
  thumbnails, VFX textures, flipbooks and meshes, sound effects, image-to-3D meshes, auto-rigs and
  animations, brick-built creatures from part lists, uploads them through Open Cloud, and exports drop-in Luau modules (cross-platform UI kit,
  VFX, pacing, phone/tablet/console/desktop UI audit, playtest bot). Also routes each step to the right
  Roblox skill or Studio tool. Use when making or importing Roblox assets, polishing a game for every
  device, deconstructing a reference video, or planning a new game or a big upgrade. Not for one script
  fix or one domain question: load that domain skill (roblox-gui, roblox-data, roblox-networking...) directly.
---

# RobloxForge

Forge owns three things: the **asset pipeline** (`scripts/forge_cli.py`), the **Forge Luau modules**, and the
**build plan** below. Everything else is owned by a domain skill or a Studio tool: see
[references/skill_orchestration.md](references/skill_orchestration.md) and load the owner instead of
improvising engine rules. When forge's summaries and a domain skill disagree, the domain skill wins.

## Before you start

- **Studio:** call `list_roblox_studios`, pass its `studio_id` on every call, and check `get_studio_state`
  before editing. Follow `roblox-studio-workflow` for how to edit and prove changes.
- **CLI:** `python <skill-dir>/scripts/forge_cli.py doctor` on a new device. Use the Python that has
  `requirements.txt` installed and **no `-I` flag** (isolated mode hides the packages). Every command
  prints JSON: read it. All 46 commands and their arguments: [references/cli_commands.md](references/cli_commands.md).
- **ComfyUI Local Visual Hub:** optional; for 2D thumbnails, Reveal Card art, VFX textures, upscaling (`4x-UltraSharp`), and local video gen, use `python <skill-dir>/scripts/comfy_bridge.py status|run <workflow.json> --out <dir> --prompt "..."` (auto-unloads VRAM after every job so it never collides with other GPU jobs). Bring your own workflow JSON.
- **Blender:** not needed. The CLI runs Blender headless for rigging, decimation, FBX export and 3D icon
  renders. Use `blender-mcp` only for hand edits in a live Blender window.
- **Uploads publish to the user's Roblox account.** Confirm before the first upload in a session, and never
  read or print `~/.roblox_forge/.env`.
- **Style:** if the project names a style profile (`references/styles/*.md`), follow it. Otherwise don't
  copy another game's look; derive the style from the user's reference (Phase 1).

## Consistency first
Consistency is the weak spot of AI work, so it is checked, not assumed. It comes before novelty.
- **Find the family before making anything.** Every new thing belongs to an existing set: cubes, creatures,
  icons, buttons, panels, sounds, motion, words. List that set's rules first (part skeleton, sizes, palette,
  materials, outline, fonts, corner radius, timings and easing, sound key and instruments, naming) from the
  real files (specs, style profile, Style/ToyPop values, approved renders), not from memory.
- **Same build, change only the signature.** A new member reuses the family's construction (copy the spec of
  the closest member) and changes only what makes it itself (colour, emblem, one detail). No new shapes,
  techniques or styles unless the owner asked for a new family.
- **Side by side before it is shown.** Put the new piece next to existing members (lineup, HUD, board) and
  check it reads as one family. Flat drawings next to 3D renders, a different camera or light, another font,
  or other timing are defects.
- **Every option and every recommendation is consistent.** Options on a board only differ in the thing being
  asked; everything else matches what is already approved. Each recommendation says how it fits the family
  (or what it would break) as part of its reason.
- **Inconsistency found = stop and fix first,** also when nobody asked: name it to the owner with the
  side-by-side.
- **UI Kit First + Same-Pixels Rule (before building any HUD or menu):** lock one original Art UI Kit Sheet in `active-board.html`, then generate the **real 2× 9-slice `SliceCenter` PNGs** and preview those exact PNGs on the board before uploading the same PNGs to Studio — never translate fake CSS into flat `Frame`s: [references/ui_kit_workflow.md](references/ui_kit_workflow.md).
- **All-Aspects Detail Inventory + Locked Manifest (zero silent guessing or hallucination):** before building any creative system (UI + hidden sub-menus, cutscenes, animation, rigging, maps, VFX, SFX), present every small detail on `active-board.html` with ★ Recommended picks, save all approved values into one `design-manifest.json`, and read that manifest + target script before any edit: [references/board_to_studio.md](references/board_to_studio.md).
- **Per-Task Craft Research Gate (NEVER invent generic motion/VFX/SFX from scratch):** before designing or coding *any* creative task (unboxing, cutscene, animation, VFX, SFX, cinematics, UI transitions), FIRST check which domain skills apply (`antialgorithm` when starting a new mechanic/theme/family, `game-feel`, `roblox-animation-vfx`, `roblox-camera`, `roblox-audio`, `motion-design`, `shot-director`, `screenplay-and-scene-writing`, `comfyui-workflow`) AND research 2–3 real hit-game references via `search_web` (or user-provided clips/links; do not depend on direct TikTok/YouTube scraping where TLS/bot-gates fail). Extract concrete timing, anticipation, squash-stretch, hit-stop, camera punch, and audio-layer beats into a short **Reference Breakdown** on `active-board.html` before building: [references/reference_driven_workflow.md](references/reference_driven_workflow.md).

## The owner picks every creative choice
Forge makes options; the owner chooses. Nothing creative goes into the place until the owner has seen or
heard it and said yes. This covers sounds and music, UI look, models (creatures, trees, flowers, props), map
layout, placement and composition.
- **Show options, not a finished build:** 2-4 takes per sound on a listening page (`sfx-batch` writes one),
  lineup renders for models, a top-down sketch for a layout, mockups for UI. Record the pick and why.
- **Every small detail, visual, mixable:** checklist of all small decisions, live option boards in the real
  context at real speed, one question per layer with a live "your mix" row, never re-ask a pick, a Copy box
  as save fallback: [references/option_boards_workflow.md](references/option_boards_workflow.md), kit in
  `scripts/pick_page/`.
- **No silent stand-ins:** a store asset, an old-project asset or a quick preset may be a placeholder only,
  named as one in the report and on a list to replace. Never reuse assets from an older version of the game
  (sounds, UI, props, map pieces) unless the owner picked them again.
- **One family per sense:** sounds share a palette and key, models share proportions and materials, UI shares
  one style profile. Things from many sources that don't belong together are a defect even if each is fine.
- **Use the whole pipeline:** try the local AI tier and internet sources (licence checked) before settling for
  a preset, and say which tiers were tried. A tool that was never run can't be judged or improved.
- **Bigger picture:** while doing one piece, look at what it sits next to (does the sound fit the UI's feel,
  the prop fit the map's scale) and report gaps you see, even ones nobody asked about.

## Build plan

Run the phases that apply. For an existing game, inventory first (`search_game_tree`, `script_grep`,
`get_console_output`) and never break working saves or progression. Work task by task with an owner gate per
task: [references/task_loop.md](references/task_loop.md) (brief, checkpoint, implement, evidence, review, gate).

### Phase 1: Reference and blueprint
- Get the reference: attached images/clips, or a video link via the `yt-dlp` skill (ask first).
- Measure it with `kinearc` (timing, cuts, HUD proportions, palette, audio mix) and write the numbers down
  as the project's style profile. See [references/reference_driven_workflow.md](references/reference_driven_workflow.md).
- For UI/HUD/menu/shop visual references (screenshots, sites, or stills), optionally run `extract-taste`
  (and `refine-taste` for owner iterations in the browser) to measure exact palette shares, hex values,
  type scale, and button states into `taste/<slug>/` before locking the UI Kit Sheet or `references/styles/`.
- Design the first minute and the core loop with `roblox-game-design` + `roblox-player-psychology`;
  forge's genre patterns are in [references/viral_blueprint.md](references/viral_blueprint.md). When inventing open creative choices for a new game, mechanic, creature family, world theme, or title, run `antialgorithm` first so option boards offer genuinely distinct concepts rather than generic simulator clones (once a family is approved, Consistency First wins).
- **Lead Designer & Retention Checkpoints (A–E):** run the structured gates in [references/lead_designer_checkpoints.md](references/lead_designer_checkpoints.md) automatically at their triggers — **A** (new game/pivot), **B** (new gameplay/social/shop feature + 10-point Pre-Mortem), **C** (economy/RNG/price change + Python D0–D30 simulation), **D** (milestone playtest & first-minute check before moving on), **E** (pre-launch packaging & 4-week LiveOps calendar).
- Plan desktop, phone and console UI from the start, not as an afterthought. Most players are on phones:
  design for touch and a low-end phone first, then scale up.
- **Lock the KPI targets** with the owner before anything is built, and write them in the project's
  `design-manifest.json`: D1 and D7 retention, average session length, first-minute drop-off, payer
  conversion. Checkpoints D and E and the soft launch in Phase 7 grade against these numbers; without them a
  playtest has no pass or fail.

### Phase 1a: Greybox prototype (core loop proven before any art)
Assets, option boards and polish are expensive; spend them only on a loop that is already fun.
- Build the core loop with plain Parts, default UI and placeholder sounds: the moment-to-moment verb, one
  reward, one upgrade. No custom art, no option boards yet.
- Playtest it: the owner plus 2-5 people who have never seen it. Watch without explaining. Record whether
  they understand the goal within 10 seconds, what they do in the first minute, and whether they ask to keep
  playing.
- **Gate:** the owner says the greybox is fun as it is, or the concept goes back to Phase 1 (change the loop
  or pivot). Never fix a dull loop with art or VFX.
- Keep the greybox place as a checkpoint; later phases replace its parts, they don't rebuild the logic.

### Phase 1b: Decide before you build
Each item skipped here came back as a rejected round later. Get these approved first (checklist in
[references/task_loop.md](references/task_loop.md)):
- **Approved register:** every creative pick with the path of the approved file. Briefs cite those files;
  reports show new vs approved side by side. A mock gives style and motion, not layout.
- **Layout per device** from measured Roblox UI (top bar row, safe insets, touch jump and stick) and the
  12-size device matrix.
- **Interaction states** for every button (hover, focus, press, release, idle, attention) on mouse, touch, gamepad.
- **Icon pipeline** (high-res, smooth edges, upload OK) instead of emoji or live-3D stand-ins.
- **Economy table** (time to each milestone) shown to the owner before systems are built.

### Phase 2: World and systems
- Map layout, scale, sightlines and prop variation: [references/map_building.md](references/map_building.md)
  (also z-fighting at scale, gap and hole scans, placement rules, path networks and the map review walk).
- Brick-toy look that never reads flat (panel texture, nature recipe, part budgets):
  [references/styles/toy-studs-panel.md](references/styles/toy-studs-panel.md).
- Swaying grass, leaves and flowers, brush reactions and weather wind:
  [references/living_world_motion.md](references/living_world_motion.md).
  with `roblox-building` and `roblox-lighting`.
- Architecture, saves, remotes and economy: `roblox-architecture`, `roblox-data`, `roblox-networking`,
  `roblox-security`, `roblox-simulator-economy`. Forge-only patterns (offline progress, steal/trade locks,
  poly budgets): [references/production_systems.md](references/production_systems.md).
- **The server owns every outcome.** The client sends intent only; the server checks type, range, distance,
  cooldown and rate before acting, and reads prices from its own data. For movement and combat, load Studio
  `rbx-server-authority` and build on Server Authority instead of hand-written speed or teleport checks.
- **Saves:** ProfileStore (or `UpdateAsync` with a session lock), never `SetAsync` for player data, every
  DataStore call in `pcall` with retry. **Purchases:** `ProcessReceipt` grants after a durable save and once per
  `PurchaseId`; audit with Studio `rbx-process-receipt-misuse`. Both are proven in Phase 6's data and purchase gate.
- Robux offers: look for fair shop chances in every system, and apply the fair shop rule in
  `production_systems.md` §4 (honest timers, visible odds, no pay-to-skip core fun).

### Phase 3: Assets
Go down the sourcing ladder and stop at the first good result
([references/asset_sourcing.md](references/asset_sourcing.md)):

Every rung produces options for the owner, not a final pick (see "The owner picks every creative choice").

1. **Reuse:** `search_asset` then `insert_asset` (inspect scripts inside before running anything), or
   licence-checked free packs (CC0 first). Store and pack assets from many authors rarely match each other.
2. **Generate in Studio:** `generate_mesh`, `generate_texture`, `generate_material`,
   `generate_procedural_model`, `generate_scene`, `generate_animation`, `generate_avatar` (use `async` for long jobs).
3. **Local AI (Tier 2):** `image-to-3d`, `rig-mesh` (decimate to `<= 8,000` tris and rig), `text-to-motion`, `sfx-batch --mode tier2` and `music` (through the optional `local-ai-forge` skill; `--mode colab` / `--where colab` use a Colab GPU).
   For a game or a big upgrade that needs several AI assets, note each one in `ai-assets.json` in the project while building,
   with a placeholder of the same name in Studio, and make them together; meshes wait until their picture is approved
   (`references/asset-list.md` in the `local-ai-forge` skill). Then run `rig-mesh`, conversion and upload as usual.

**Image-to-3D models (local or Meshy/Tripo)** are for smooth looks, not brick ones; read "When to use this
route" in the prompt pack before promising likeness. Start from an approved turnaround sheet, not one image
([references/concept_sheet_prompts.md](references/concept_sheet_prompts.md)). Run every generated mesh
through `mesh-clean` before rigging: merge by distance, drop loose junk, symmetrize, decimate to the budget,
dissolve degenerates, recolour to N flat colours on one palette texture (one MeshPart), smooth by angle.
Check its `compare.png` and palette against the sheet; use `--symmetry none` for asymmetric models
(one-sided hair, a weapon in one hand), since mirroring copies one half over the other.
Run it stage by stage with the prompt pack in
[references/model_pipeline_prompts.md](references/model_pipeline_prompts.md): the body plan counted from the
approved sheet decides the rig preset, every chain and every variant, and a prompt that contradicts it (nine
tails on a model without tails) stops for the owner instead of being built.
The full chain: `sheet-split` (views at one scale) → `views-to-3d` (local Hunyuan3D-2mv, free, shape only) or a
paid image-to-3D → `mesh-clean` (`--views-dir` for shape-only meshes) → optionally `ai-paint` (local
Hunyuan3D-2 Paint repaints that mesh from the front view, snapped to the palette; best on the face) →
`mesh-paint` for parts projection and AI paint both get wrong → `mesh-fit` (pulls the generated
proportions onto the sheet's outlines; the texture moves with it; `--views front,back` when the side view
stretches the body) → `mesh-reshape` (scales parts the outline cannot see, such as a head drawn wider, and
lowers triangles for bigger facets with a texture rebake). Judge likeness from front, side, back, 3/4 and top
at equal height: outline scores stay high while a head or muzzle is still wrong (tail and ear tips, rope or strap stripes, a charm or badge; `--grid` gives the numbers)
→ `rig-mesh` (body) → `rig-chains` for parts with a free end (tails, tentacles, ears, wings, hair; not a neck that carries
a head) → `mesh-variant` for mutations. Variants only swap the palette PNG, so every Golden/Shadow/Bloom
member keeps the approved shape; pair each with the ForgeVFX aura named in its `variants.json`.
4. **Code (Tier 1):** stud/voxel Parts + `Motor6D`, `vfx-tex`, `vfx-flipbook`, `vfx-mesh`, `sfx --preset`, `luau-anims`.

**Creatures, pets and mounts in the brick-built look** (chunky blocks, panel insets, studs, Neon accents) skip the
ladder: design them as part lists and build them from Parts with `scripts/creatures/`
([references/brick_creatures.md](references/brick_creatures.md)). Smooth AI meshes read as vinyl toys, and
voxelising them gives blobs. Hero creatures matched to a turnaround sheet use `creatures/brick_builder.py` (volume
helpers and an expression system with presets or free parameters), then `brick-render`, `brick-compare` and
`brick-export` (one mesh per rig group; `--lite --no-bevel` for creatures shown in numbers). Props and scenery for a brick game: `brick-kit --tiling`
(meshes that repeat a small panel tile per colour), built at real size with turned pieces, shades and accents. Brick lettering for banners/stickers: `forge_cli.py brick-word "THROW!" out_dir --style chunky|stacked`.
Uploads: images go up as type `Image` (the id is the real Image id); `--ids-file` records `name | image id | source`.

```powershell
python <skill-dir>/scripts/forge_cli.py image-to-3d concept.png assets/rigs/ --name HeroBoss
python <skill-dir>/scripts/forge_cli.py mesh-clean meshy_creature.glb assets/creature/ --name Creature --tris 7000 --colors 6
# local generators give shape only: bake a 1024 texture from the split views, snapped to the sheet's palette
python <skill-dir>/scripts/forge_cli.py mesh-clean hunyuan_creature.glb assets/creature/ --name Creature --views-dir sheets/creature_views/ --palette "#F2F2EF,#C8202A,#8C1A22,#1E1E1E"
python <skill-dir>/scripts/forge_cli.py ai-paint assets/creature/Creature.glb sheets/creature_views/view_front.png assets/creature/ai/ --name Creature --palette "#F2F2EF,#C8202A,#8C1A22,#1E1E1E"
python <skill-dir>/scripts/forge_cli.py mesh-fit assets/creature/painted/Creature.glb sheets/creature_views/ assets/creature/fit/ --name Creature
python <skill-dir>/scripts/forge_cli.py mesh-reshape assets/creature/fit/Creature.glb reshape.json assets/creature/shaped/ --name Creature
python <skill-dir>/scripts/forge_cli.py mesh-paint assets/creature/Creature.glb assets/creature/paint.json assets/creature/painted/ --name Creature
python <skill-dir>/scripts/forge_cli.py rig-mesh assets/rigs/mesh.glb assets/rigs/ --name Creature --rig quadruped --anim walk
python <skill-dir>/scripts/forge_cli.py sfx assets/sfx/slam.ogg --prompt "heavy timber club smash" --mode auto
```

Bring FBX files into Studio with Studio's `rbx-import-asset` skill, or `upload --asset-type Model` then `insert_asset`.

### Phase 4: UI, icons and packaging
- UI rules come from `roblox-gui` and `roblox-input`. Forge adds the drop-in kit:
  `forge_cli.py ui-luau --out <path>/ForgeUI.luau`.
- Icons: art on solid white `#FFFFFF` or magenta `#FF00FF` (never dark behind dark outlines), then
  `icon raw.png out.png --size 512 --bg-mode auto --no-grabcut`. Thumbnails: `thumbnail raw.png out.png`.
  Game icon or logo concept: `logo-design` skill. Specs: [references/icon_and_thumbnail_specs.md](references/icon_and_thumbnail_specs.md).
- Upload and record IDs: `asset-to-studio assets/icons --out <path>/AssetManifest.luau`
  (resolves Decal IDs to Image IDs).

### Phase 5: Feel, VFX and audio
- Effects code: `roblox-animation-vfx`; impact feel: `game-feel`; mix: `roblox-audio`.
- Sound set & music: follow the Audio Sourcing Ladder in [references/audio_workflow.md](references/audio_workflow.md) (palette, key and signature motif first; VST3 `Surge XT` + `pedalboard` + audited dry one-shots for BGM, motifs and harmonic UI/reward SFX; real recordings/CC0/AI foley for physical sounds; audition page, licence per file, upload, and real-time mid carving on the Roblox Audio API).
- **Multimodal Audio Self-Listen Gate:** before putting generated SFX, BGM, or voice takes on `active-board.html` (or uploading to Studio), listen to the candidate WAV/OGG files directly via multimodal `read_file` (or `gemini-api-cli` when audio reading is unavailable in the host) and reject any take with clipped tails, hiss/noise-suppression artifacts, dead silence, or an off-family vibe. Only clean, vetted takes reach the owner's board.
- Forge adds auras, mutations and multi-beat abilities ([references/vfx_auras_and_abilities.md](references/vfx_auras_and_abilities.md)),
  the `ForgeVFX` controller (`vfx-luau`) and `ForgePacing` (`pacing-luau`: screen veils, bobbing, sway, ambience).
- Keep effects client-side, distance-culled and pooled; give attacks a readable wind-up before impact.

### Phase 6: Prove it
Follow `roblox-studio-workflow`'s verification ladder and report what ran and what didn't. Forge adds:
- **UI gate (pass/fail, required for any UI change):** `scripts/luau/ForgeLayoutCheck.luau` on every size of the
  device matrix, panels closed and each open (no overlap, nothing clipped incl. studs and shadows, nothing under
  Roblox UI, touch targets >= 44 px), plus `python <skill-dir>/scripts/ui_placeholder_lint.py <sources>`.
  A good audit score alone has let overlaps through. It also fails `TOO_CLOSE` items (`minGap`, default 4 px):
  mark each HUD button/chip with attribute `LayoutItem = true`; `topbarGuis` option checks the top-bar inset.
- **Motion gate (anything that moves):** build motion on `scripts/luau/ForgeMotion.luau` (one shared ticker, one
  tween owner per property, pause when hidden, reduced-effects provider; presets pop, squash, brickBuild, coinFly,
  odometer, easedFlipbook, drift). Prove it with `ForgeMotionCheck.luau` (per-frame samples: max/median step,
  hitches > 3x median, backwards, held frames: 0 hitches) and `ForgePerfCheck.luau` (dt avg/worst, ticker CPU ms,
  ViewportFrame/instance counts, motion on vs reduced). Measure with Studio in FRONT and no other Roblox client
  running (else ~15 fps). Visual claims need pixels: a flipbook "fps" number once passed while the image never
  loaded; check `IsLoaded` + a zoomed frame. Proven in a real game (2026-12-04).
- Evidence: `forge_cli.py evidence contact|side|grid|frames` makes labelled contact sheets of Studio videos and side-by-side
  before/after images (see `references/cli_commands.md`).
- `ForgeCompatAudit` (`compat-luau`): UI score across Phone, Tablet, Console and Desktop.
- `ForgePlaytestBot` (`playtest-bot`): cycles every modal, drawer and menu, including gamepad focus.
- **Live Input Playtest Gate (gameplay, controls, catching, cutscenes):** do not rely on static screenshots alone for interactive mechanics or cinematics. During Play Solo, drive real player input with Studio MCP's `character_navigation`, `user_keyboard_input`, and `user_mouse_input` while recording with `video_capture`, then inspect the frames/video to verify camera timing, hit-stop, input responsiveness, and cutscene pacing before handing off.
- Studio skills: `rbx-device-simulator-lua` (device screenshots), `rbx-unit-test`, `rbx-debug`,
  `rbx-perf-profiling`, `rbx-luau-heap-profiling`, `rbx-scene-analysis`, `rbx-network-simulator`.
- Look check: new vs approved reference side by side, in the report, before telling the owner it matches.
- **Pick match gate (every owner pick the change touches):** read the `build-spec-<topic>.json` values back from
  the place with `execute_luau` (colours, sizes, durations, easing, font) and list spec vs place in a table, then a
  Studio capture next to the picked board card as one picture; name every difference. A difference not in the spec
  is a bug. Combined looks (a whole menu, the HUD) go through a dev-only DevSheets preview the owner approves before
  wiring. Details: [references/board_to_studio.md](references/board_to_studio.md). Put these gates in the
  project's own verify skill too (`make-verify-skill`), so they run every time.
- Checkpoints without git or Rojo: `save_place`, then `python <skill-dir>/scripts/rbxl_sources.py <place.rbxl> <out>`
  and `diff -ruN` two snapshots for review.
- **Data and purchase gate (required before any public test; saves and Robux are the mistakes players never
  forgive):** in a multi-client Team Test or two published test servers, prove: (1) join, leave and rejoin
  quickly on another server, then confirm no rollback and no duplicated item; (2) shut a server down while it is
  saving, then confirm the last durable save loads; (3) DataStore errors (budget exhausted or a forced `pcall`
  failure) retry and never write empty data; (4) one developer product bought twice in a row and once with the
  server killed mid-grant is granted exactly once per `PurchaseId`. Audit receipts with Studio
  `rbx-process-receipt-misuse`. Fire every remote with wrong types, NaN, negative, huge and out-of-range values
  and confirm the server rejects each one.
- **Mesh import gate (every new or changed model, after upload):** insert the uploaded model in a test place and
  read back with `execute_luau`: MeshPart count (a `mesh-clean` mesh must stay one MeshPart), `TextureID` set and
  `ContentProvider` load status of the texture, `Size` in studs against the design size, the bones and
  `AnimationController`/`Animator` for rigs, and the triangle count against the budget. Play each animation
  once with `video_capture` (sway loops without a pop at the loop point, no torn faces), and capture each variant
  next to the base in the same light. List spec vs place in a table, like the pick match gate.
- Before publishing: `roblox-publish-checklist`. Return Studio to Edit mode when done.

### Phase 7: Soft launch, then LiveOps
Publishing is the start of the loop. Never put ads or influencer money into a game before its retention is
proven.
- **Soft launch:** public, no promotion, about 1-2 weeks (a community rule of thumb, not a Roblox number). Watch
  server stability, moderation reports, crashes and errors (`get_console_output` in test servers, the Creator
  Hub error report), and the funnel from `AnalyticsService` (`production_systems.md` §6).
- **Grade against the Phase 1 KPI targets** and decide with the owner: promote (targets met), fix and re-test
  (first minute, mobile controls and tutorial length are the usual culprits), or pivot (back to Phase 1).
  Show the numbers next to the targets; don't summarise them as "good".
- **LiveOps loop:** measure, change, release, measure again. Tune values live and run A/B tests with Studio
  `rbx-configs-experimentation` (ConfigService) instead of republishing for every number. Plan the 4-week
  calendar from Checkpoint E. Updates add variety (new places, mechanics, social moments), not only longer
  grinds; check each content update against Checkpoint B.
- After each update, rerun the Phase 6 data and purchase gate if saves, the economy or the shop changed.

## Reference files

| File | Use for |
|---|---|
| [task_loop.md](references/task_loop.md) | Task loop, approved register, helper contract, Phase 1b checklist, Studio gotchas |
| [lead_designer_checkpoints.md](references/lead_designer_checkpoints.md) | Official 5-checkpoint Lead Designer & Retention gates (A–E: Market, Pre-Mortem, Python Economy Sim, Milestone Playtest, Pre-Launch LiveOps) |
| [cli_commands.md](references/cli_commands.md) | Every CLI command and argument |
| [asset_sourcing.md](references/asset_sourcing.md) | Reuse vs Studio generation vs local AI vs code |
| [model_pipeline_prompts.md](references/model_pipeline_prompts.md) | Stage prompts concept to animated model, body plan format, rules that block parts the model lacks |
| [concept_sheet_prompts.md](references/concept_sheet_prompts.md) | Concept takes and turnaround sheet prompts before image-to-3D, sheet check |
| [brick_creatures.md](references/brick_creatures.md) | Brick-built creatures: spec format, render, Parts builder |
| [skill_orchestration.md](references/skill_orchestration.md) | Which skill or tool owns each step |
| [reference_driven_workflow.md](references/reference_driven_workflow.md) | Turning a reference into measured targets |
| [viral_blueprint.md](references/viral_blueprint.md) | Genre patterns, default timings, device targets |
| [map_building.md](references/map_building.md) | Greybox, sightlines, placement, z-fighting at scale, gap scans, path networks, review walk |
| [living_world_motion.md](references/living_world_motion.md) | Foliage sway, brush reactions, weather wind, cost and smoothness checks |
| [production_systems.md](references/production_systems.md) | Poly budgets, offline progress, steal/trade locks |
| [icon_and_thumbnail_specs.md](references/icon_and_thumbnail_specs.md) | Icon, thumbnail and HUD icon specs |
| [vfx_auras_and_abilities.md](references/vfx_auras_and_abilities.md) | Auras, mutations, ability beats |
| [tier2_local_ai_guide.md](references/tier2_local_ai_guide.md) | Installing and running the local AI models |
| [audio_workflow.md](references/audio_workflow.md) | Building a matching sound set: sources, licences, takes, listening page |
| [board_to_studio.md](references/board_to_studio.md) | Approved pick to Studio: build spec, web-to-Roblox table, preview, match check |
| [option_boards_workflow.md](references/option_boards_workflow.md) | Owner picks every small detail: checklist, live option boards, mixing, single active-board cleanup |
| [artcraft_mcp.md](references/artcraft_mcp.md) | PhotoCraft & FigCraft MCP setup: layered 2D raster polish & auto-layout UI mockups |
| [toy_art_and_vfx_craft.md](references/toy_art_and_vfx_craft.md) | Anti-beginner 3D toy art direction, beveled MeshPart & custom VFX craft gates |
| [styles/](references/styles/) | Per-project style profiles (`bright-simulator-hud.md`, `toy-studs-panel.md`) |
