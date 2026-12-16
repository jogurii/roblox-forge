# PhotoCraft & FigCraft MCP Integration (ArtCraft Ecosystem)

Both **PhotoCraft** (layered raster editor) and **FigCraft** (vector/UI layout editor) are pure-Rust, local-first tools with native `stdio` MCP servers.

## When to use which tool
- **Blockbench (`Blockbench_5.2.4_portable.exe` / native `.bbmodel` JSON)**: Chunky brick-stud, voxel, LEGO-style, and pixel-art 3D models (cubes, coins, creatures, hero props) with crisp `Nearest` pixel-art UV atlases (~150–500 tris, exports `.glb`/`.fbx` to Roblox Studio).
- **PhotoCraft MCP (`photocraft-cli mcp` / `photocraft-cli run`)**: 2D raster polish — unified HUD sticker icons, game thumbnails, badges, coin stamps, bevel/emboss layer styles, outer ink outlines, gradient maps, and polishing 2D VFX textures (replaces brittle hand-coded Pillow composites).
- **FigCraft MCP (`figcraft-cli mcp`)**: static UI layout mockups, auto-layout HUD frames (e.g. phone HUD, Profile Card), vector icons, and design-token component kits (exports clean PNGs/JSON specs).
- **Blender (`bpy`) + Roblox Studio**: Smooth/beveled 3D models, Cycles studio renders, shader-baked VFX flipbooks, and real-time 60 fps `ViewportFrame` / `ParticleEmitter` / Mesh VFX.

## Local Install Paths (Windows)
- Blockbench: `E:\ArtCraft\Blockbench\Blockbench_5.2.4_portable.exe`
- PhotoCraft: `E:\ArtCraft\PhotoCraft\photocraft.exe` & `photocraft-cli.exe`
- FigCraft: `E:\ArtCraft\FigCraft\figcraft-0.19.0-windows-x64-portable\figcraft.exe` & `figcraft-cli.exe`

## Headless vs Live Bridge MCP Setup
- **Headless mode** (no GUI window needed; great for scripted batch assets):
  - `photocraft-cli.exe mcp`
  - `figcraft-cli.exe mcp`
- **Live Bridge mode** (watch edits live in the open desktop app):
  - Launch app with `--control 7990 --control-token-file <token>`, then run `<tool>-cli.exe mcp --bridge 127.0.0.1:7990 --control-token-file <token>`.
- Register in Claude Code / Antigravity MCP config as a standard `stdio` server pointing at `photocraft-cli.exe` / `figcraft-cli.exe` with `["mcp"]`.

## Zero-Redundancy UI & Ecosystem Map (Single Owner per Job)
Do not mix overlapping tools for the same step. Each tool in the local stack owns one clear job:

| Job | Primary Owner | Handoff / QA |
|---|---|---|
| Reference video DNA & 4K 60 fps game trailers/Shorts | **`kinearc`** (+ `yt-dlp`) | Exports `STYLE.md` measurements for Phase 1, or final 4K promos |
| Chunky LEGO / voxel 3D models (cubes, creatures, coins) | **`Blockbench`** (+ Luau `Kit.*`) | `.glb`/`.fbx` or part-list Luau specs → Studio |
| 2D base art, thumbnails, VFX textures | **`ComfyUI`** (`D:\ComfyUI`) | Auto-unloads VRAM → hand off to `PhotoCraft` for polish |
| 2D raster polish (sticker icons, outlines, bevels, badges) | **`PhotoCraft` MCP** | Exports clean 2× PNGs → `roblox-forge` Open Cloud upload |
| UI layout, auto-layout frames, design tokens & 9-slice specs | **`FigCraft` MCP** (default, 100% free & local) | Exports PNGs/JSON → clean Luau `ScreenGui` + `ForgeCompatAudit ≥ 95` |
| Smooth 3D, auto-rigging, decimation & VFX flipbooks | **`Blender`** (`bpy` headless / `blender-mcp`) | Exports FBX/flipbook PNGs → Studio |
| Live place edits, HTML Review Boards, Playtests & QA | **`Roblox_Studio` MCP** + **`roblox-forge`** | `board_vs_studio_check.py`, `RunUnitTest`, 60 fps `video_capture`, `ForgeCompatAudit` |

### Why Figma + FrameWisp is NOT required
- **Default path (`FigCraft` MCP → `PhotoCraft` → `roblox-forge` Luau):** 100% free, local, unlimited, and fully AI-scriptable end-to-end with `Shared.Strings` localization, gamepad focus, and `ForgeCompatAudit ≥ 95`.
- **FrameWisp** only works inside Figma.com (not inside FigCraft) and uses a manual 6-character code with a daily free cap. Treat it strictly as an optional manual path if the owner chooses to design a hero screen in Figma — never add it as a `roblox-forge` dependency. If a screen is ever imported from FrameWisp, strip any auto-injected FrameWisp animation scripts immediately, wire our own `Strings` + `InputController` + `SpringUI`, and run `ForgeCompatAudit ≥ 95`.
