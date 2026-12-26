# Production Systems, Security, Monetization & 3D Asset Guardrails

Forge-specific production patterns. The domain skills own the engine rules and code: saves `roblox-data`,
remotes and exploits `roblox-networking` / `roblox-security`, purchases `roblox-monetization`, audio
`roblox-audio`, analytics `roblox-analytics`, leaderboards `roblox-server-data`, release
`roblox-publish-checklist`. When this file and a domain skill disagree, the domain skill wins.

---

## 1. 3D Model Strategy, Polygon Budgets & Importer Settings

Never upload raw high-poly neural meshes (`50k–200k` tris) straight into Roblox Studio:

| Aesthetic / Asset Type | Recommended Tooling | Poly Budget & Studio Settings |
| :--- | :--- | :--- |
| **Stylized Stud / Voxel Games** *(Steal An Egg, Brainrot, Garden style)* | **Tier 1:** Crisp 6-face `Stud` Parts + `Motor6D` / `WeldConstraint` + `CelOutline` (`Highlight`, `DepthMode.Occluded`) | Avoid blurry neural meshes on chunky block characters; `CastShadow = false` on small grass/trim props. |
| **Hero Organic Bosses, Weapons, Statues** | **Tier 2:** Studio `generate_mesh`, `views-to-3d` or `image-to-3d` (optional local models) → **`rig-mesh`** (`blender_rig_forge` auto-decimate or `UniRig`) → `.fbx` | Target **`<= 8,000` tris** (Roblox Studio importer hard limit per mesh is 10,000–20,000 depending on mode). Recalculate normals outward; `global_scale = 0.01`, `-Z` forward, `Y` up. |
| **Props, Folios & Environment Kits** | Shared Blender modular kits / parts + `MaterialVariant`s | **`<= 1,500–2,500` tris** per prop; `CollisionFidelity = Box` or `Hull` (NEVER `PreciseConvexDecomposition` on repeated scenery); `RenderFidelity = Automatic`; `DoubleSided = false`. |

---

## 2. Persistence, Session Locking & Offline Progress

- **Saves, retries and session locks:** follow `roblox-data` (ProfileStore). Forge adds only the offline formula below.
- **Offline Progress Formula (*"GROWS OFFLINE"* Pattern):**
  - Save `lastSeenUnix = os.time()` inside the player profile on save & `PlayerRemoving`.
  - On load: `elapsed = math.clamp(os.time() - lastSeenUnix, 0, MAX_OFFLINE_SEC)` (e.g. `12–24h` cap) → compute accrued cash/growth server-side and display a juicy **"WELCOME BACK! +$XX"** reward popup.

---

## 3. Server Security & Exploit Hardening

- **Remotes:** intent only from the client, server validates everything: follow `roblox-networking` and `roblox-security`.
- **Steal / Raid / Trade Integrity:** When a game allows stealing or trading units between bases:
  - Lock the item atomically on the server (`ownerLock`) the moment the heist/trade starts so two exploiters cannot pick up the same unit in the same frame.
  - Validate player walkspeed & max travel distance on heist completion rather than letting teleport scripts complete instantly.
- **Compliance (`PolicyService`):** Always check `PolicyService:GetPolicyInfoForPlayerAsync(player).ArePaidRandomItemsRestricted` before showing Robux-purchased paid lootboxes/eggs to restricted accounts.

---

## 4. Viral Retention, Social Hooks & Monetization

- **Social Co-Play Multiplier:** Expose visible server incentives like **`Friend Boost: +10% per Friend`** right below main currency (`Steal a Brainrot` pattern) to incentivize organic friend invites.
- **Events and rare-drop moments:**
  - Timed server events (a lucky hour, special weather) with honest countdowns that match the real end time.
  - A server-wide banner when someone hits a very rare variant, plus a **pity bar** so casual players reach an exciting
    milestone. Show the pity progress; never hide odds.
- **Fair shop rule:** every Robux offer must look and feel fair. No fake timers, no "only N left" that isn't true,
  no pay-to-skip on things that feel like core fun, no paid random items for players whose policy restricts them.
  Check offers with `roblox-player-psychology` (dark-pattern audit) and build purchases with `roblox-monetization`.
- **Purchases:** grant only after a durable save, idempotent by `PurchaseId`: `roblox-monetization` and Studio `rbx-process-receipt-misuse`.

---

## 5. Multi-Player Audio Mix (Audio API buses, mid carving & distance curves)

Build new audio on the Audio API (`AudioPlayer`, `AudioEmitter`, `AudioListener`, `AudioEqualizer`, `AudioFader`,
`Wire`, `AudioDeviceOutput`). Roblox discourages `Sound`, `SoundGroup` and `SoundEffect` for new work. Engine rules
belong to `roblox-audio` and Studio `get_best_practices` (query "Audio API"); forge adds only these targets.
- **Buses & real-time mid carving:** one `AudioFader` per bus (`Music`, `SFX`, `UI`, `Ambience`) wired into a `Master`
  fader, then into `AudioDeviceOutput`. 2D sounds (UI, music): `AudioPlayer` → `Wire` → bus fader. 3D sounds:
  `AudioPlayer` → `AudioEmitter` on the part; the camera's `AudioListener` → `Wire` → `SFX` fader. Place an
  `AudioEqualizer` before the `Music` fader so reward jingles, cutscenes, and key UI events carve `MidGain` (`-6` to
  `-10 dB`) while leaving `LowGain` at `0 dB` (full details in `audio_workflow.md` §5); reserve heavy full-bus dips
  (`-12` to `-18 dB`) only for major reveals or voice cutscenes. SFX sits near `-2 dB`. Settings UI toggles drive the
  bus faders' `Volume`.
- **Distance:** give shared world and combat emitters a distance curve (`AudioEmitter:SetDistanceAttenuation`,
  full volume to about 12 studs, silent by about 65) so distant players never clip phone speakers.
- **Existing games on `Sound`/`SoundGroup`:** keep them working; move a system to the Audio API only when that
  system is being rebuilt, and say so in the report.

---

## 6. Analytics, Leaderboards, Localization & Release Gate

- **FTUE Funnel Telemetry (`AnalyticsService`):** Track `LogOnboardingFunnelStepEvent` across steps `1..5` (`Joined -> Entered Base -> First Action/Hatch -> First Upgrade -> Rebirth/Raid`) + `LogEconomyEvent` for cash sources/sinks.
- **Cross-Server Leaderboards:** Use `OrderedDataStore` refreshed cleanly every `60–120s` (never per player tick!) + surface top earners visibly in the hub.
- **Localization-Safe UI:** Enable `AutoLocalize = true` where appropriate, wrap text containers with `AutomaticSize` / `TextScaled` + `UITextSizeConstraint`, and keep `15–20%` extra horizontal margin in pills/headers so Spanish/Portuguese/Indonesian strings never overflow.
- **Release:** `roblox-publish-checklist`.
