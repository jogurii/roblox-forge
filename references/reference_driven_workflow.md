# Reference-Driven Game Design & Polish Workflow

Use this workflow whenever a user shares **reference images, gameplay screenshots, videos, or game links/descriptions** and asks to either **build a new Roblox game** or **upgrade an existing one**.

## Step 0: Get the Reference

- Screenshots or clips the user attached: use them directly.
- A video link: download it with the `yt-dlp` skill (ask the user first; downloads need permission), into the project's `assets/` folder.
- Then measure it with the `kinearc` skill: `extract_full_motion.py` (timing, cuts), `measure_shapes_colors.py` (HUD proportions, palette), `extract_audio_style.py` (mix, quiet space). Write the numbers down; they become the project's style profile (`styles/<name>.md`).

## Step 1: Deconstruct the Reference (Before Coding)

Inspect visual frames / clips and write down concrete observations instead of vague adjectives:

| Axis | Questions to Answer from Reference | Concrete Roblox Targets |
| :--- | :--- | :--- |
| **1. Geometry & Surfaces** | SmoothPlastic modern stylized, PBR realistic MeshParts, classic 6-face Studs, or stylized voxel blockouts? | `Material`, `TopSurface`/`BottomSurface`, `MeshPart`, cel/highlight outlines (`DepthMode.Occluded`) |
| **2. Lighting & Palette** | Bright daylight toybox, dramatic sunset arena, neon cyber night, foggy horror? Dominant 3-color palette? | `Lighting.ClockTime`, `Brightness`, `OutdoorAmbient`, `Atmosphere`, `BloomEffect`, `ColorCorrectionEffect` |
| **3. Camera & Feel** | Over-the-shoulder action, top-down isometric, lock-on boss cam, snappy FOV surges? | `Workspace.CurrentCamera`, `CameraMaxZoomDistance`, `TweenService`, `PopperCam` anti-clip collision rules |
| **4. UI Choreography** | Clean minimal HUD, bouncy toy modals, dark esports chrome? How do modals appear & swap? | Scale springs (`0.78 -> 1.00` `Back.Out`), drawer slides, `BlackSwap`/`BlinkCut` camera transitions, `UIScale` |
| **5. Gameplay Loop & Kinematics** | Core 30-second verb (collect -> upgrade -> challenge -> reward)? Wind-up & impact timing? | `Motor6D` 60fps procedural rigs or `KeyframeSequence` tracks, server-authoritative remotes, danger telegraphs |
| **6. VFX & Audio Punch** | Flipbook explosions, ground shockwave rings, trail ribbons, chimes/impacts? | `ParticleEmitter.FlipbookLayout`, `Beam`/`Trail`, normalized `.ogg` SFX (`sfx_forge`) |

## Step 2: Respect Project Scope & Style Lock

- **New Game:** Establish `StarterGui`, `ReplicatedStorage`, `ServerScriptService`, `StarterPlayerScripts`, lighting, and map blocks cleanly with modular scripts (server authority + client juice).
- **Existing Game Upgrade:** Audit existing scripts & workspace **first** (`script_grep`, `search_game_tree`, `get_console_output`). Never wipe working progression systems or override an established surface aesthetic unless the user asks for a full re-theme.

## Step 3: Camera & Collision Hygiene (`PopperCam` Best Practices)

Third-person Roblox cameras clip or zoom awkwardly if world floor/wall colliders are sloppy:
- Large walkable floors/terrains/bedrock walls: `CanCollide = true` (so `PopperCam` stays outside geometry and players never fall through).
- Small decorative props, grass tufts, fences, rails, particles, signage, floating VFX parts: `CanCollide = false`, `CanQuery = false` (so camera rays never snap forward onto small objects).

## Step 4: Live Studio Evidence Gate

Follow `roblox-studio-workflow` (verification ladder and evidence report). Forge adds two checks:
1. `ForgeCompatAudit` (`compat-luau`) across Phone, Tablet, Console and Desktop.
2. `ForgePlaytestBot` (`playtest-bot`) driven through `execute_luau` to cycle every modal, drawer and menu.

Capture `screen_capture` at hero angles and during active effects, inspect the images, and return Studio
to Edit mode when done.
