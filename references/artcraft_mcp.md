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
