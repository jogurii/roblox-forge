# Skill and tool routing

`roblox-forge` owns the asset pipeline, the drop-in Forge modules and the overall build plan. Engine rules
and code patterns belong to the domain skills below: load the one that owns the step instead of following
forge's summaries. If a listed skill is not available in this session, say so and use the Roblox docs
(`rbx-docs-search`) instead of memory.

Project skills (in the Roblox project's `.agents/skills`) are listed by name. Studio skills (`rbx-*`) come
from the Studio MCP server: load them with `get_roblox_skill` (list them with `list_roblox_skills`).

## By domain

| Domain | Load | Notes |
|---|---|---|
| Any Luau code | `roblox-luau-core`, `roblox-luau-patterns`, `roblox-luau-types` | Syntax, lifecycle/cleanup, types |
| Project structure, client/server split | `roblox-architecture` | Where code goes, load order |
| Editing a place and proving it works | `roblox-studio-workflow` | Source of truth, verification ladder, evidence report |
| UI, HUD, menus, shops | `roblox-gui` | Safe insets, scale sizing, gamepad selection |
| Input on all devices | `roblox-input`, Studio `rbx-input-action-system` | Input Action System |
| Camera | `roblox-camera` | |
| Maps, props, geometry | `roblox-building` | Plus `map_building.md` here for layout |
| Lighting and atmosphere | `roblox-lighting` | |
| Characters, Humanoid, respawn | `roblox-characters` | |
| Animations, particles, beams, tweens | `roblox-animation-vfx` | Plus `vfx_auras_and_abilities.md` here |
| Game feel (shake, hit-stop, squash) | `game-feel` | |
| Audio | `roblox-audio` | |
| Physics, projectiles, constraints | `roblox-physics` | |
| NPCs and bosses | `roblox-npc-ai` | |
| Player saves | `roblox-data` | ProfileStore, session locks, migrations |
| Leaderboards, cross-server, MemoryStore | `roblox-server-data` | |
| Remotes and exploit defence | `roblox-networking`, `roblox-security` | |
| Economy curves, rebirth, egg odds | `roblox-simulator-economy` | |
| Game design, FTUE, retention | `roblox-game-design`, `roblox-player-psychology` | Plus `viral_blueprint.md` here |
| Growth, CCU, thumbnails CTR | `roblox-growth-design` | Plus `icon_and_thumbnail_specs.md` here |
| Purchases | `roblox-monetization`, Studio `rbx-process-receipt-misuse` | |
| Analytics | `roblox-analytics`, Studio `rbx-instrument-analytics` | |
| Live config, A/B tests | Studio `rbx-configs-experimentation` | |
| Open Cloud, API keys, permissions | `roblox-cloud`, Studio `rbx-open-cloud-usage`, `rbx-permissions` | |
| Translation | `roblox-localization` | |
| Rojo, Wally, linting, CI | `roblox-tooling` | |
| Release | `roblox-publish-checklist` | |

## Testing and diagnosis (Studio skills)

| Need | Load |
|---|---|
| Unit tests for ModuleScripts | `rbx-unit-test` |
| Breakpoints and live debugging | `rbx-debug` |
| Phone / tablet / console screenshots | `rbx-device-simulator-lua` |
| Lag, packet loss, 3G/4G | `rbx-network-simulator` |
| CPU/GPU frame spikes | `rbx-perf-profiling` |
| Memory leaks (Luau heap) | `rbx-luau-heap-profiling` |
| Instance counts, draw calls, scene memory | `rbx-scene-analysis` |
| Import FBX/glTF into Studio | `rbx-import-asset` |

## Other tools and skills

| Need | Use |
|---|---|
| Download a reference gameplay video | `yt-dlp` skill (ask before downloading) |
| Measure timing, colours and audio from a video, or render 4K 60 fps game trailers/Shorts | `kinearc` skill (`extract_full_motion.py`, `measure_shapes_colors.py`, `extract_audio_style.py`, `kinearc_cli.py`); add `captions` if exporting separate green-screen/ProRes alpha captions for After Effects |
| Extract exact UI/HUD palette, type scale & button states from a screenshot/site | `extract-taste` + `refine-taste` skills (feeds UI Kit Sheet & `references/styles/`) |
| Original creative choices for a new game, mechanic twist, creature family, theme, or title | `antialgorithm` skill (use for open choices before locking a family; Consistency First wins once a family is approved) |
| Interactive offline visual simulator or spatial/economy "what-if" explainer | `visualize` skill |
| Chunky brick/voxel 3D, 2D raster polish, or local UI layout mockups | `references/artcraft_mcp.md` (`Blockbench`, `PhotoCraft` MCP, `FigCraft` MCP, default local UI pipeline; no Figma/FrameWisp needed) |
| Stylized fake-3D rotatable pixel-art prop/turntable (retro mini-games or companion web art only, not Roblox 3D meshes) | `sprite-stacking` skill |
| Scroll-driven promotional landing page or devlog showcase for the game | `scrolltide-ai-studio` skill |
| Web research on current patterns | The session's web search tool, or `rbx-docs-search` for Roblox docs |
| Game icon or logo design | `logo-design` skill, then `forge_cli.py icon` / `thumbnail` |
| Hand edits in a live Blender window | `blender-mcp` (needs Blender open with the add-on). Rigging and decimation don't need it: the CLI runs Blender headless. |
| New assets | `asset_sourcing.md` (reuse, then Studio generation, then local AI, then code) |
