# Reference-Driven Game Design & Polish Workflow

Use this workflow whenever a user shares **reference images, gameplay screenshots, videos, or game links/descriptions** and asks to either **build a new Roblox game** or **upgrade an existing one**.

## Step 0: Get the Reference

Get and measure it as in SKILL.md Phase 1 (`yt-dlp` with permission, then `kinearc`); the numbers become the
project's style profile (`styles/<name>.md`) and the approved files go in the approved register ([task_loop.md](task_loop.md)).
A reference gives style and motion; plan the layout for real Roblox screens.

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

Existing game: inventory first and never wipe working progression or an established look unless the user asks
for a re-theme (SKILL.md "Build plan").

## Step 3: Camera & Collision Hygiene (`PopperCam` Best Practices)

Third-person Roblox cameras clip or zoom awkwardly if world floor/wall colliders are sloppy:
- Large walkable floors/terrains/bedrock walls: `CanCollide = true` (so `PopperCam` stays outside geometry and players never fall through).
- Small decorative props, grass tufts, fences, rails, particles, signage, floating VFX parts: `CanCollide = false`, `CanQuery = false` (so camera rays never snap forward onto small objects).

## Step 4: Live Studio Evidence Gate

SKILL.md Phase 6, including the side-by-side with the reference and the UI gate.

## Step 5: Per-Task Craft Research Gate (Animations, Cutscenes, VFX, SFX, Cinematics)

Do **not** stop at a Phase 1 whole-game reference. Whenever you start a specific creative task (e.g., an unboxing cutscene, capture animation, reveal card, boss intro, coin burst, or SFX set), **never invent generic placeholder motion from memory**:

1. **Load the matching domain skills first** (`game-feel`, `roblox-animation-vfx`, `roblox-camera`, `roblox-audio`, `motion-design`).
2. **Research 2–3 real hit-game references via `search_web`** (GDC talks, animation/VFX breakdowns, YouTube/TikTok creator breakdowns, or user-shared clips). *Tool reality check:* prefer `search_web` + text/frame breakdowns over direct TikTok/YouTube video scraping, which often fails on Windows TLS or anti-bot gates.
3. **Extract concrete craft beats** — never vague adjectives:
   - **Anticipation & Squash/Stretch:** exact compression/stretch ratios, lean angles, pause before impact.
   - **Tempo & Tension Curve:** escalating rhythm (slow → tighter → freeze/hit-stop → release) instead of linear/even timing.
   - **Hit-Stop & Micro-Shake:** exact freeze duration (`60–120 ms`) + damped camera recoil/FOV punch.
   - **Secondary Motion & VFX Layers:** anticipation glow/cracks/sparks → impact flash/shockwave → lingering confetti/particles → settle overshoot.
   - **Audio Sync:** build-up riser/clicks → silent micro-gap (`40–80 ms`) → punchy impact pop → celebratory tail.
4. **Show the Reference Breakdown + visual options on `active-board.html`** before coding in Studio so the owner sees *why* the motion feels great and can lock or tweak the beats.
