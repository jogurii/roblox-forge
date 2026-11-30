# Viral Roblox Game Design & Optimization Blueprint

Reference targets synthesized from high-performing Roblox hits (top steal, grow, survival and throw-and-collect simulators).
The timing numbers below are starting defaults measured from collection/simulator games. For another genre,
or when the user gives a reference, measure that reference with Kinearc and use its numbers instead.
Design depth lives in `roblox-game-design` and `roblox-player-psychology`; code rules in the domain skills.

## 1. Core Loop & Viral Retention Hooks

- **Zero-Wait First 5 Seconds:** Spawn players directly looking at an unmistakable landmark + glowing **3D floor chevron path** to their first action (`Collect` / `Hatch` / `Buy` / `Train`). Avoid blocking newcomers behind multi-page text tutorials.
- **Readable "Envy Window":** Make other players' achievements physically visible in the world (oversized carried prizes, glass-walled bases, glowing aura variants, giant floating `$/s` tags). Social visibility turns neighbors into organic competition.
- **Anticipation -> RNG Spike -> Flex Loop:**
  1. Quick tactile loop (`10–25s` cycle): active skill input (`Timing Bar`, `Dodge`, `Sneak`, `Tap Multiplier`) → collectible reward.
  2. Unpredictable rarity/mutation roll (`Normal`, `Shiny`, `Golden`, `Crystal`, `Cosmic`, `Titan Scale`) with staged reveal tension (`3x` shake risers + audio escalation + bright flash reveal).
  3. Immediate visible payoff: auto-equips or patrols base generating rolling cash (`$/s`), plus offline-progress hook where fitting.

## 2. Audio & Cinematics Timing Standards

- **Transient Punch & Breathing Room (`tactile-wood` vs `crisp-glass`):**
  - Maintain **`~50%` quiet ambient space** (`Steal An Egg` measured `50.6%` quiet space / `23.92 dB` crest) and keep background music restrained (`-20` to `-26 dB`, or toggleable) so gameplay SFX jump cleanly out of the mix.
  - Layer **low sub-impact (`60–200 Hz`)** with **high-mid UI/reward sparkle (`700–1450 Hz`)** on hits, catches, hatches, and slams.
- **Exact ScreenVeil, Motion & Cutscene Pacing Timings (`kinearc`-measured — never rush transitions!):**
  - Modal Pop: scale **`0.78 -> 1.00`** `Back.Out` over **`0.24s`** (never tween from `0.0`).
  - Hover / Button Press Bop: `1.06x` scale (`0.14s`).
  - **Mechanical State Swap (`BlackSwap`):** **`384–654 ms` total** (`0.105s` fade in → **`0.16–0.43s` solid dark hold** hiding teleport/camera/HUD swaps → `0.135s` fade out). Never snap cameras raw on a single frame!
  - **In-Cutscene Shot Change (`BlinkCut`):** **`139 ms`** (`17 ms` in → `87 ms` black hold → `52 ms` out).
  - **Euphoric Post-Reveal Return (`WhiteReturn`):** **`1,619 ms` (`1.6s`)** (`0.14s` flash in → **`0.66s` bright hold** → **`0.84s` slow dreamy dissolve back into base**).
  - **Landing & Cutscene Rhythm:** Pause **`0.28s`** after a projectile/impact lands before wiping; start reveals with **`3–5s` quiet slow orbit** (`silence_fraction ~67%`) before escalation; and **hold on `Tap to continue`** so players savor rare rewards instead of snapping back immediately.
  - Rolling Currency Counters: `0.62s` smooth interpolation (`Quad.Out`) — never snap huge numbers silently.
  - Boss / Action Attacks: **`0.55–0.65s` readable wind-up** (with floor AoE telegraph) → **`0.35–0.45s` snap impact + screen trauma** → **`0.40s` recovery**.

## 3. Desktop, Mobile & Console Optimization Standards

- **Server-Client Authority Split (Zero Lag Animation):**
  - Server owns currency, cooldowns, inventory, anti-exploit distance/rate checks, and broadcasts lightweight events.
  - Client renders **all 60fps `Motor6D` limb cycles, foot trails, particle bursts, UI springs, damage popups, and sound effects** locally inside `RunService.RenderStepped` (with `math.clamp(dt, 0, 0.05)`). Never spam server `Model:PivotTo()` every heartbeat for animated rigs!
- **World Streaming & Camera Hygiene:**
  - Enable `Workspace.StreamingEnabled = true` (`ModelStreamingBehavior = Improved`) for medium/large maps; mark essential hub/teleport anchors cleanly.
  - Disable `CastShadow` on small repeating props, stud grass tiles, fences, and decorative trim.
  - **`PopperCam` Anti-Clip:** Large walkable ground/walls = `CanCollide = true`; small foliage, debris, fences, and VFX parts = `CanCollide = false, CanQuery = false`.
- **Cross-Platform Input & UI:**
  - **Mobile-First:** Test `Phone` Device Emulator first; keep center `65%` clear; touch buttons `>= 44×44px` (`Scale` sizing + `UIAspectRatioConstraint`); stay outside `GuiService:GetGuiInset()` and bottom thumbstick/jump areas.
  - **Console (Gamepad):** Set `Selectable = true` on every interactive menu card/tab/close button, bind `B`/`Circle` to close modals (`ContextActionService` / `UserInputService`), verify focus navigation reaches every purchase/equip action.
  - **Low-GFX Toggle:** Include a 1-click Settings toggle cutting particle `Rate` by `60%`, disabling non-essential `Highlight`/glow trails, and reducing debris for low-end phones.

---

## 4. Smooth Bobbing, Camera Glide & Living World Ambience (`ForgePacing.luau`)

Even before the player presses a button, the world should feel alive, calm, and tactile (`python <skill-dir>/scripts/forge_cli.py pacing-luau`):

1. **Smooth Idle Bobbing & Slow Orbit (`ForgeBob` tag):**
   - Tag carried collectibles, floating shop tokens, eggs/cubes, crystals, and pedestal prizes with `ForgeBob` (`BobAmp ~ 0.32`, `BobFreq ~ 2.1`, `SpinSpeed ~ 0.55`) so they gently hover and rotate smoothly inside client `RenderStepped` (distance-culled at `180` studs).
2. **Organic Environmental Sway (`ForgeSway` tag):**
   - Tag flags, arena banners, hanging lanterns, and stylized foliage tufts with `ForgeSway` (`SwayDeg ~ 3.2`, `SwayFreq ~ 1.4`) for subtle wind life without physics replication overhead.
3. **Atmospheric Motes & Soft Lighting Crossfades:**
   - Spawn ultra-low-rate (`4–6/s`, `Lifetime 4–7s`) warm dust/petal/ember motes (`CreateAmbientMotes`) in plazas/arenas + quiet positional wind/crowd/shrine ambience (`-22` to `-26 dB`), and use `TweenZoneMood` (`1.5s` `Sine.InOut`) when transitioning between biomes instead of popping `Lighting` colors instantly.
4. **Damped Camera Glide (`LerpCamera`):**
   - Smooth orbital throws (`~960 ms` wind-up swoop → `350 ms` chase lock), cutscene orbits, and zoom recovery using exponential damping `1 - math.exp(-k * math.clamp(dt, 0, 0.05))` so `30fps` mobile and `120fps` desktop feel equally silky.
