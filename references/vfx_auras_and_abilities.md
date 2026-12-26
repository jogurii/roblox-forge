# Custom Auras, Egg/Pet Mutations & Superpower Ability VFX Guide

Build front-page visual effects inspired by **Steal An Egg** (rarity & mutation auras), **Steal a Superpower!** (multi-beat elemental combat abilities), and **Sol's RNG** (layered character auras) across Desktop, Mobile, and Console.

---

## 1. The 4-Layer Viral Aura Formula (Character / Egg / Pet)

> **Pro VFX Quality Gate (no beginner glows):** Never ship a single-layer glow or fake 2D HTML dot preview. Every hero effect must combine (1) **Core Silhouette** (Blender low-poly ribbon/ring/slash mesh or shader-baked 4×4/8×8 flipbook), (2) **Color-Temperature Gradient** (`ColorSequence`: bright core → rich mid → cool rim + `LightEmission`), and (3) **Physical / Behavioral Characteristic** (moving parts, counter-rotating cores, orbiting moonlets, breathing louvers, inertia) + bounded secondary sparks (`Rate = 0` + `:Emit()`). Always judge real VFX inside Roblox Studio Play mode at 60 fps, never by flat CSS circles.

> **True 60 FPS Turning Rule:** For slow turns (e.g. 4 s/turn = 240 frames at 60 fps), sprite-sheet flipbooks can never hit 60 fps inside Roblox's 1024×1024 texture cap. Use **live 3D `ViewportFrame` / 3D models driven by `RenderStepped`** in Roblox (and **live Three.js WebGL** in HTML previews) for true 60 fps turning. Keep flipbooks only for fast 2D particle bursts (`ParticleEmitter.FlipbookLayout`).

Top Roblox auras never look rich from a single particle emitter alone. Stack **4 cheap layers** cleanly:

1. **Ground Anchor Layer:** Spinning glowing `magic_circle` / neon ring on the floor (`Decal` on flat non-colliding `Part` or rotating `Beam` quad) — grounds the rarity visually in the hub.
2. **Core Volumetric Particles:** 1–2 `ParticleEmitter`s (`aura_wisps` + `star_flare` or `plasma_burst` flipbook) with `LightEmission = 1`, `LightInfluence = 0`, smooth bell-curve `Size`, and soft fade-in/out `Transparency`.
3. **3D Orbiting Mesh / Halo Layer:** Client-side `RenderStepped` orbiting shards, wings, or headless-generated 3D `orbital_halo` / `tornado_cone` meshes (`CanCollide = false, CanQuery = false, CastShadow = false`).
4. **Shader & Lighting Silhouette:** `Highlight` (`DepthMode.Occluded`, low `FillTransparency = 0.88`, crisp `OutlineColor`) + optional `PointLight` (only for Epic/Mythic units on non-Low-GFX). Watch the client **255 Highlight cap**!

### Mutation Variants (*Steal An Egg* / *Brainrot* Style)
- **Fractured / Corrupted:** Apply `fracture_cracks` texture overlay + crimson/gold pulsing `Highlight` outline + sudden micro-shake burst on hatch/mutate.
- **Galaxy / Cosmic:** `void_vortex` flipbook + deep indigo/magenta `ColorSequence` + orbiting spheres.
- **Rainbow / Mythic:** Client `RenderStepped` `Color3.fromHSV((os.clock() * 0.25) % 1, 0.85, 1)` on `Highlight` + trail/orb accent (never replicate color ticks from server!).

---

## 2. Multi-Beat Superpower Abilities (*Cast → Telegraph → Impact*)

Never fire damage + particles on frame `0` with no anticipation:

| Phase | Timing | Visual & Audio Layer | Server vs Client Split |
| :--- | :--- | :--- | :--- |
| **1. Wind-Up / Cast** | `0.15–0.45s` | Character cast animation (`MoMask`/`ForgeAnimations`) + floor warning ring (`shockwave_ring`) + rising charge chime (`sfx_forge`) | Client plays instant local feedback + sends intent remote (`{ skillId, aimPos }`) |
| **2. Travel / Slash** | `0.15–0.30s` | 3D `slash_crescent` or `tornado_cone` mesh tweened along path + scrolling `wind_ribbon` `Beam` / `Trail` | Server checks cooldown, distance, stamina & spawns authoritative hit check; broadcasts `FireAllClients` |
| **3. Impact & Hit-Stop** | Instant + `0.35s` | Expanding `shockwave_torus` + `lightning_arc` / `plasma_burst` flipbook `:Emit(20)` + `0.06s` hit-stop + FOV surge (`PlayCameraTrauma`) + sub-bass boom (`sfx_forge`) | Rendered locally per client (culled cleanly beyond `160` studs!) |
| **4. Recovery** | `0.25–0.40s` | Smoke fadeout, `Debris:AddItem` / pool reset, UI cooldown radial sweep | Server unlocks movement / next cast |

---

## 3. CLI Commands (`vfx_forge`)

Full arguments: [cli_commands.md](cli_commands.md). Effect code rules: `roblox-animation-vfx`.

```powershell
# 1. Instant white+alpha VFX textures (<0.2s offline)
python <skill-dir>/scripts/forge_cli.py vfx-tex shockwave_ring assets/vfx/ring.png --size 512
python <skill-dir>/scripts/forge_cli.py vfx-tex magic_circle assets/vfx/rune.png --size 512
python <skill-dir>/scripts/forge_cli.py vfx-tex wind_ribbon assets/vfx/ribbon.png --size 512

# 2. Procedural 4x4 animated ParticleEmitter flipbooks (<0.5s offline)
python <skill-dir>/scripts/forge_cli.py vfx-flipbook lightning_arc assets/vfx/lightning_4x4.png --grid 4 --size 1024
python <skill-dir>/scripts/forge_cli.py vfx-flipbook plasma_burst assets/vfx/plasma_4x4.png --grid 4 --size 1024

# 3. Headless 3D VFX Mesh FBX via Blender/bpy (no Blender GUI required!)
python <skill-dir>/scripts/forge_cli.py vfx-mesh tornado_cone assets/vfx/meshes --name VoidTornado --scale 8
python <skill-dir>/scripts/forge_cli.py vfx-mesh slash_crescent assets/vfx/meshes --name CrescentWave --scale 7

# 4. Drop-in Aura + Ability + Mutation Luau controller
python <skill-dir>/scripts/forge_cli.py vfx-luau --out ./src/ReplicatedStorage/Modules/ForgeVFX.luau

# 5. AI Video-to-Flipbook pipeline (Wan 2.2 black-bg clip -> clean Roblox ParticleEmitter sheet)
python <skill-dir>/scripts/forge_cli.py vfx-first-frame raw_flame.png first_frame.png --size 1024 --scale 0.72
python <skill-dir>/scripts/forge_cli.py vfx-video-flipbook flame_clip.mp4 assets/vfx/flame_4x4.png --grid 4 --size 1024 --contact preview_sheet.jpg
python <skill-dir>/scripts/forge_cli.py vfx-grade assets/vfx/flame_4x4.png assets/vfx/flame_4x4_graded.png --element fire --grid 4 --fade-tail 0.25 --cool-tail 0.4
python <skill-dir>/scripts/forge_cli.py vfx-audit assets/vfx/flame_4x4_graded.png --grid 4
```

### VFX Brief Structure & Independent 9-Rubric Review
Before authoring a hero ability or mutation aura, lock a short VFX brief with:
- **4-role palette**: `core` (white-hot center), `body` (saturated midtone), `dark` (rim/smoke contrast), `matter` (debris/sparks).
- **Beats**: frame-numbered timing (`anticipation -> contact [2-5 frames brightest] -> body -> secondary -> dissipation`).
- **Layer plan**: map each layer to a concrete Roblox primitive (`ParticleEmitter`, `Beam`, `Trail`, `MeshPart`, `Highlight`, `PointLight`) and its exit behavior.

Before shipping, run `vfx-audit` (ensuring `border_cells == []` so no quad edge clips on a `ParticleEmitter`) and judge the Play-mode Studio filmstrip independently with the `vfx-review` skill (9 criteria scored `0-3`: `read`, `timing`, `layering`, `shape_change`, `motion`, `placement`, `tail`, `identity`, `coherence`) without showing the reviewer your recipe or code.

---

## 4. What Separates Good VFX from Top-1% Front-Page Parity

0. **Clients make the effects.** The server fires one light `RemoteEvent` (effect id, CFrame, scale, variant); each
   client spawns, pools and culls the effect itself. Never create particles on the server. Pool effects that fire
   often (coin arcs, aura ticks, rapid hits) so phones don't stall on garbage collection. Pair flipbooks with small
   mesh pieces (shockwave rings, brick debris, slashes) on eased scale and transparency, plus `Beam`/`Trail`
   ribbons that fade with a `NumberSequence`.

1. **Lighting & Post-Processing Calibration:** Tune `Lighting.Brightness`, `BloomEffect`, `ColorCorrectionEffect`, and `Atmosphere` inside your actual game map before judging particle brightness.
2. **`PreloadAsync` & Flipbook Resolution:** Keep flipbooks at `512–1024px`, limit overlapping translucent layers (`Overdraw`) on phones, and call `ContentProvider:PreloadAsync` on skill/aura textures during load.
3. **Art-Directed Flipbooks:** For hand-painted ink slashes or bespoke elemental spirits, get frames from the user or a connected image tool ([asset_sourcing.md](asset_sourcing.md) "2D art") and pack with `forge_cli.py flipbook --remove-bg`. Otherwise use the procedural `vfx-flipbook` presets.
4. **Live Studio Iteration:** Playtest in Studio (`Phone` + `Desktop`), check **Stats → GPU Fill Rate**, and inspect timing frames with `screen_capture` / Kinearc.
5. **Bright / Pastel Backdrop & Theme Calibration (2D / Web / Stylized Games):** Stacking `ADD` blend layers works on dark 3D arenas, but washes out to pure white on bright or pastel backgrounds. On light scenes, place splash flipbooks and halos *behind* sprites in `NORMAL` blend mode with warm tinting, keep additive flares brief (`160-240 ms`) and moderate alpha (`0.55-0.75`), and replace generic fantasy `magic_circle` runes with art-style-matched geometry (sunbursts, petals, geometric emblems) whenever the game is cozy or cultural. Visually inspect mid-burst screenshots before shipping.
