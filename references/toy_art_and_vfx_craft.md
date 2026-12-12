# Toy Art Direction & Pro VFX Craft Standard

Every hero prop (catching cubes, coins, collectibles, creatures, boss gear), HUD icon, and VFX in a RobloxForge game must look cohesive and studio-grade — never like mixed-style AI slop or a beginner prototype.

## Pick Your Tool by Art Style (Zero Redundancy)
Choose the authoring tool from the **creator's chosen art style** first — never force smooth Blender bevels onto a chunky brick-stud game, and never use flat 90° raw Studio parts for a smooth stylized game.

| Game Style / Task | Primary Tool | Why & Output |
|---|---|---|
| **Chunky Brick-Stud / Voxel / LEGO / Pixel-Art** (cubes, coins, creatures, hero props) | **Blockbench** (`.bbmodel` → `.glb` / `.fbx`) | Crisp boxy geometry (~150–500 tris, 10× lighter on phones), `Nearest` pixel-art UV textures, stepped brick hooks (crowns, wing-fins, armor) — zero "too-smooth 3D model" drift. |
| **Smooth Stylized / Toy-Vinyl / Beveled Hard-Surface / Organic** | **Blender** (`blender-image-to-3d` / `bpy` → `.glb` / `.fbx`) | Multi-segment beveled edges, recessed seams, sculpted forms, baked normal/AO maps, clean LODs. |
| **Studio Lighting Renders, Turntables & Shader-Baked VFX Flipbooks** | **Blender Cycles** (`bpy`) | Used for *both* Blockbench (`Closest`/flat shading) and Blender assets — real studio light & custom 4×4/8×8 VFX flipbooks. |
| **2D HUD Sticker Icons, Coin Stamps, Badges & Thumbnails** | **PhotoCraft CLI/MCP** (`photocraft-cli`) | Unified color vibrance, crisp Toy-Pop outer ink outlines, bevel/emboss polish so every HUD icon looks drawn by one artist. |
| **New UI Screen Mockups & Design-Token Layouts** | **FigCraft CLI/MCP** (`figcraft-cli`) | Clean auto-layout mockups (e.g. phone HUD, Profile Card, Shop banners) before coding Luau. |
| **Big World Terrain, Islands, Bridges & Live 60 fps Gameplay** | **Roblox Studio** (`Part` + `MaterialVariant` + `MeshPart`) | Fast streaming, clean collisions, live 60 fps `RenderStepped` & `ParticleEmitter`/`Beam`/`Trail` VFX. |

## Hard Anti-Slop & Anti-Beginner Rules
1. **Match geometry to the chosen style:**
   - *Brick-Stud / Voxel style:* Author native `.bbmodel` files in Blockbench with crisp pixel-art brick-stud UV atlases and **stepped blocky details** (no smooth pointy cones or soft vinyl bevels that clash with studs).
   - *Smooth Stylized / Hard-Surface style:* Author clean **beveled edges**, recessed seams, and deliberate silhouette hooks in Blender (`MeshPart` / `.glb`), never raw 90° untextured Roblox `Part` blocks.
2. **No generic built-in Roblox particle textures:** Never use default Roblox sparkles (`rbxassetid://243660364`) as a hero effect. Author custom stylized textures/flipbooks (`vfx_forge.py` or Blender shader-baked 4×4/8×8 flipbooks) + `Beam`/`Trail` ribbons + `Highlight` accents.
3. **No robotic linear `math.sin` idle loops:** Use toy-charm motion — anticipation, spring overshoot (`ForgeMotion` / `Spring`), subtle squash-and-stretch, weighted inertia, and distinct physical behavior per item.
4. **No fake HTML/WebGL approximations of Studio materials:** If the owner is judging real in-game materials, lighting, or 60 fps VFX, render in Blender Cycles (with `Closest` filtering for Blockbench pixel-art) or capture real 60 fps Roblox Studio Play video — never untextured raw WebGL boxes.
5. **Unified 2D HUD pass:** Run all HUD icons in a family through the exact same PhotoCraft recipe (vibrance + matching ink stroke) so no icon feels out-of-place.

## Consistency & Hook Checklist (Before Building Any Family)
1. **Lock ONE hero first:** Design and get owner approval on ONE hero piece (e.g. Starter Cube + Coin) before building the other 7.
2. **Shared DNA + Unique Hook:** Every item in a family shares the exact same silhouette proportions, texture resolution, stud size, and saturation band — while each tier has a memorable silhouette/mechanical hook (not just color + glow).
3. **Reference-First:** Keep 2–3 real reference images/games pinned for silhouette, collectibility, and VFX timing.

## Verified External Companion Repos & Tools (Free / MIT)
- **Blockbench** (`blockbench.net`, free/open-source) — native `.bbmodel` chunky voxel/brick-stud modeling & pixel-art UV texturing.
- `majidmanzarpour/blender-game-skills` (`blender-image-to-3d`) — reference-image-to-3D gated Blender game asset pipeline.
- `wad4444/refx` — clean client-side Roblox VFX replication library (Luau).
- `VuxSussy/EasyVFX` — open-source Roblox Studio multi-layer VFX runtime & effect recipes.
