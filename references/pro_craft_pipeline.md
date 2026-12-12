# Pro Craft Pipeline — VFX, Cutscenes, Animation, Rigs, SFX & Unified UI

Anti-beginner-mockup standards for every craft pillar in a RobloxForge game. Every system below replaces basic prototype patterns with studio-grade Roblox Studio techniques.

## 1. VFX (Client-Side 3-Layer + Flipbooks + Mesh VFX)
- **Never replicate particles from the server.** Server sends a lightweight `RemoteEvent` (effect id, CFrame, scale, variant); each client spawns, pools, and culls locally.
- **Custom Flipbooks over default sparkles:** Bake 4×4 or 8×8 sprite sheets (`FlipbookLayout`, `FlipbookMode = OneShot` for impacts/catches or `Loop` for auras). Set `Rate = 0` for scripted bursts and trigger via `:Emit(count)`.
- **Mesh VFX + Beams/Trails:** Pair flipbooks with low-poly custom `.glb`/`.fbx` meshes (shockwave rings, brick-shatter debris, crescent slashes) driven by ease-out scale/transparency curves, plus `Beam`/`Trail` ribbons with `NumberSequence` alpha fades.
- **Pooling:** Pool high-frequency effects (coin arcs, aura ticks, rapid hits) to avoid mobile GC spikes.
- **Companion refs:** `wad4444/refx` (client VFX replication), `VuxSussy/EasyVFX` (modular recipes).

## 2. Cutscenes & Cinematics (Camera Rig + Dynamic FOV + Spring Inertia)
- **No stiff linear 2-point `TweenService` camera pans.**
- **Camera Rig workflow:** Animate a dedicated `CameraRigPart` (via Moon Animator 2, Blender camera export, or multi-knot spline track in Luau) and bind `CurrentCamera.CameraType = Scriptable` on `RenderStepped`.
- **Dynamic FOV & Spring Polish:** Animate `FieldOfView` (dolly-in / dramatic zoom) alongside the rig, and pass camera position/shake through a **Luau Spring** for organic weight, inertia, and trauma shake.
- **100% Client-Side + Safe Restore:** Always run cutscenes in a `LocalScript`, sync SFX/VFX to timeline markers, and guarantee restoring `CameraType = Custom` on completion, skip, or character respawn.

## 3. Animation & Movement Rigs (Blockbench → `Motor6D` + `BindToSimulation` + `IKControl`)
- **Author by style:** Build chunky brick-stud creatures/props in **Blockbench** (`.bbmodel` with clean bone/pivot groups: `Root → Body → Head / Limbs / Tail / Hinged Lid`) or smooth rigs in **Blender** (`blender-image-to-3d`).
- **Studio Rigging:** Bind parts via `Motor6D` joints + `AnimationController`/`Animator`.
- **Layer Procedural Life:** Inject breathing, turn-leaning, squash-and-stretch hops, and spring recoil into `Motor6D.Transform` inside `RunService:BindToSimulation()` so procedural motion stacks cleanly *on top of* keyframed animations without fighting them.
- **Native `IKControl`:** Use Roblox's built-in `IKControl` (`LookAt` for curious creatures turning their heads toward the player; `Position` for Titan feet planting on uneven terrain) instead of rigid robotic loops.

## 4. SFX & Audio (New Roblox Audio API Sub-Mix Bus + 3-Layer Foley)
- **Upgrade from legacy single `Sound` spam to the new Audio API node-graph:**
  `[AudioPlayer: Click Transient] + [AudioPlayer: Body/Mallet] + [AudioPlayer: Short Tail]`
  `──> [AudioEqualizer] ──> [AudioPitchShifter] ──> [AudioFader] ──> [AudioEmitter]`
- **Parallel Summing:** Wire all 3 stems into one shared `AudioEqualizer` (carve muddy 300–500 Hz low-mids) and one `AudioPitchShifter` (randomize pitch `0.96–1.04` per trigger so rapid UI clicks or catches never sound robotic).
- **Spatial Realism:** Route world SFX to `AudioEmitter` with `SoundService.AcousticSimulationEnabled` for automatic wall occlusion and space reverb.
- **Musical Cohesion:** Lock UI & reward chimes to one musical key/scale (e.g., C major pentatonic) with short tails (`<= 250 ms`).

## 5. Unified UI & HUD (Zero AI-Slop Mix-and-Match)
- **Design one visual master first (FigCraft / HTML Board):** Lock desktop + phone proportions, safe insets, top-bar height harmony, and icon framing *before* coding Luau.
- **One unified 2D sticker recipe (PhotoCraft):** Run EVERY 2D HUD icon (Rail icons, Coin, Cubes, Badges) through the exact same vibrance + outer ink outline recipe, and match their 3D source style (all Blockbench for a brick-stud game).
- **Use modern 2026 Roblox UI primitives & real art layers (never raw `Frame` rectangle art):**
  - `StyleSheet` / `StyleRule` / `StyleDerive` / `StyleLink` + `@Name` queries for consistent theme tokens and accessibility overrides.
  - `UIShadow` for crisp toy drop shadows; `UIGradient.Type` (`Linear` / `Radial` / `Conical` / `Elliptical`) for glows and starbursts; `Path2D` or crisp 2× PNGs for curved scallops, grass blades, fences, and illustrated watermarks.
  - `Color3:GetContrastRatio(b)` (aim `>= 4.5` for body text) and `ClipsDescendants` (now clips rotated children and `Path2D`).
  - Reactive UI & motion companion repos (verified on GitHub): `elttob/Fusion`, `centau/vide`, `leo-prad/Twinkle`, `lopi-py/figblox`, `EgoMoose/figma-to-roblox-ui`.
  - Verified Roblox Studio AI skill references: `brockmartin/roblox-game-skill`, `TabooHarmony/roblox-brain`, `EL4CTEO/roblox-skills`, `AshExplained/roblox-skills`, `nonlooped/roblox-suite`.
- **Framing checks:** ViewportFrame portraits (like the `TEAM` button) must auto-fit bounding-box padding so ears/heads are never clipped.
- **Hard automated gate (`scripts/board_vs_studio_check.py`):** NEVER build from a JSON summary alone. Run `audit` on the HTML boards (`missing=0`), `render` the real HTML board to PNG, and generate a `compare` side-by-side PNG next to the live Studio Play screenshot + `ForgeCompatAudit` + `ForgeLayoutCheck` + `ForgePerfCheck`.
