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
  prints JSON: read it. All 37 commands and their arguments: [references/cli_commands.md](references/cli_commands.md).
- **Blender:** not needed. The CLI runs Blender headless for rigging, decimation, FBX export and 3D icon
  renders. Use `blender-mcp` only for hand edits in a live Blender window.
- **Uploads publish to the user's Roblox account.** Confirm before the first upload in a session, and never
  read or print `~/.roblox_forge/.env`.
- **Style:** if the project names a style profile (`references/styles/*.md`), follow it. Otherwise don't
  copy another game's look; derive the style from the user's reference (Phase 1).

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
- Design the first minute and the core loop with `roblox-game-design` + `roblox-player-psychology`;
  forge's genre patterns are in [references/viral_blueprint.md](references/viral_blueprint.md).
- Plan desktop, phone and console UI from the start, not as an afterthought.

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
  with `roblox-building` and `roblox-lighting`.
- Architecture, saves, remotes and economy: `roblox-architecture`, `roblox-data`, `roblox-networking`,
  `roblox-security`, `roblox-simulator-economy`. Forge-only patterns (offline progress, steal/trade locks,
  poly budgets): [references/production_systems.md](references/production_systems.md).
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
3. **Local AI (Tier 2):** `image-to-3d`, `rig-mesh` (decimate to `<= 8,000` tris and rig), `text-to-motion`, `sfx-batch --mode tier2` (Stable Audio Open; commercial OK under USD 1M revenue).
4. **Code (Tier 1):** stud/voxel Parts + `Motor6D`, `vfx-tex`, `vfx-flipbook`, `vfx-mesh`, `sfx --preset`, `luau-anims`.

**Creatures, pets and mounts in the brick-built look** (chunky blocks, panel insets, studs, Neon accents) skip the
ladder: design them as part lists and build them from Parts with `scripts/creatures/`
([references/brick_creatures.md](references/brick_creatures.md)). Smooth AI meshes read as vinyl toys, and
voxelising them gives blobs. Brick lettering for banners/stickers: `forge_cli.py brick-word "THROW!" out_dir --style chunky|stacked`.
Uploads: images go up as type `Image` (the id is the real Image id); `--ids-file` records `name | image id | source`.

```powershell
python <skill-dir>/scripts/forge_cli.py image-to-3d concept.png assets/rigs/ --name HeroBoss --quality hero --rig boss_titan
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
- Sound set: follow [references/audio_workflow.md](references/audio_workflow.md) (palette and key first,
  `sfx-batch` takes with clean-up and a listening page, owner picks, licence per file, then upload).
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
- Studio skills: `rbx-device-simulator-lua` (device screenshots), `rbx-unit-test`, `rbx-debug`,
  `rbx-perf-profiling`, `rbx-luau-heap-profiling`, `rbx-scene-analysis`, `rbx-network-simulator`.
- Look check: new vs approved reference side by side, in the report, before telling the owner it matches.
- Checkpoints without git or Rojo: `save_place`, then `python <skill-dir>/scripts/rbxl_sources.py <place.rbxl> <out>`
  and `diff -ruN` two snapshots for review.
- Before publishing: `roblox-publish-checklist`. Return Studio to Edit mode when done.

## Reference files

| File | Use for |
|---|---|
| [task_loop.md](references/task_loop.md) | Task loop, approved register, helper contract, Phase 1b checklist, Studio gotchas |
| [cli_commands.md](references/cli_commands.md) | Every CLI command and argument |
| [asset_sourcing.md](references/asset_sourcing.md) | Reuse vs Studio generation vs local AI vs code |
| [brick_creatures.md](references/brick_creatures.md) | Brick-built creatures: spec format, render, Parts builder |
| [skill_orchestration.md](references/skill_orchestration.md) | Which skill or tool owns each step |
| [reference_driven_workflow.md](references/reference_driven_workflow.md) | Turning a reference into measured targets |
| [viral_blueprint.md](references/viral_blueprint.md) | Genre patterns, default timings, device targets |
| [map_building.md](references/map_building.md) | Greybox, sightlines, modular placement |
| [production_systems.md](references/production_systems.md) | Poly budgets, offline progress, steal/trade locks |
| [icon_and_thumbnail_specs.md](references/icon_and_thumbnail_specs.md) | Icon, thumbnail and HUD icon specs |
| [vfx_auras_and_abilities.md](references/vfx_auras_and_abilities.md) | Auras, mutations, ability beats |
| [tier2_local_ai_guide.md](references/tier2_local_ai_guide.md) | Installing and running the local AI models |
| [audio_workflow.md](references/audio_workflow.md) | Building a matching sound set: sources, licences, takes, listening page |
| [option_boards_workflow.md](references/option_boards_workflow.md) | Owner picks every small detail: checklist, live option boards, mixing, pick page + Copy fallback |
| [styles/](references/styles/) | Per-project style profiles (e.g. `bright-simulator-hud.md`) |
