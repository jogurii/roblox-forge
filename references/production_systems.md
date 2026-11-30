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
| **Hero Organic Bosses, Weapons, Statues** | **Tier 2:** `image-to-3d` (`--quality hero` `Hunyuan3D-2mini` or `--quality fast` `TripoSR`) → **`rig-mesh`** (`blender_rig_forge` auto-decimate or `UniRig`) → `.fbx` | Target **`<= 8,000` tris** (Roblox Studio importer hard limit per mesh is 10,000–20,000 depending on mode). Recalculate normals outward; `global_scale = 0.01`, `-Z` forward, `Y` up. |
| **Props, Folios & Environment Kits** | Shared Blender modular kits / parts + `MaterialVariant`s | **`<= 1,500–2,500` tris** per prop; `CollisionFidelity = Box` or `Hull` (NEVER `PreciseConvexDecomposition` on repeated scenery); `RenderFidelity = Automatic`; `DoubleSided = false`. |

---

## 2. Persistence, Session Locking & Offline Progress

- **DataStore Reliability:** Wrap all `GetAsync` / `SetAsync` / `UpdateAsync` calls in `pcall` + exponential retry backoff; detect Studio API-disabled (`StudioAccessToApisNotAllowed`) cleanly with an in-memory session fallback so local Playtests never crash.
- **Session Locking:** Use `ProfileStore` (or `UpdateAsync` lock stamps + `game:BindToClose()` flushing) before granting trades, hatches, or currency so server-hopping cannot duplicate items.
- **Offline Progress Formula (*"GROWS OFFLINE"* Pattern):**
  - Save `lastSeenUnix = os.time()` inside the player profile on save & `PlayerRemoving`.
  - On load: `elapsed = math.clamp(os.time() - lastSeenUnix, 0, MAX_OFFLINE_SEC)` (e.g. `12–24h` cap) → compute accrued cash/growth server-side and display a juicy **"WELCOME BACK! +$XX"** reward popup.

---

## 3. Server Security & Exploit Hardening

- **Zero Client Trust:** Never accept price, currency delta, rarity, damage, or cooldown bypass from client remotes. Client sends *intent only* (`{ action = "buy", itemId = "egg_3" }`); server validates `typeof(...)`, ownership, proximity (`magnitude <= maxReach + latencyBuffer`), and per-player token-bucket rate limits.
- **Steal / Raid / Trade Integrity:** When a game allows stealing or trading units between bases:
  - Lock the item atomically on the server (`ownerLock`) the moment the heist/trade starts so two exploiters cannot pick up the same unit in the same frame.
  - Validate player walkspeed & max travel distance on heist completion rather than letting teleport scripts complete instantly.
- **Compliance (`PolicyService`):** Always check `PolicyService:GetPolicyInfoForPlayerAsync(player).ArePaidRandomItemsRestricted` before showing Robux-purchased paid lootboxes/eggs to restricted accounts.

---

## 4. Viral Retention, Social Hooks & Monetization

- **Social Co-Play Multiplier:** Expose visible server incentives like **`Friend Boost: +10% per Friend`** right below main currency (`Steal a Brainrot` pattern) to incentivize organic friend invites.
- **Event FOMO & Rare Drop Broadcasts:**
  - Timed server/live events (e.g., *Blood Moon*, *Lucky 2x Hour*, *Admin Weather*) with countdown timers visible cleanly on HUD/Discovery thumbnails.
  - Server-wide chat/banner celebration when any player hits a Mythic/Secret/Shiny variant + **pity bar** ensuring casual players hit an exciting milestone before churning.
- **Idempotent Robux Purchases:** Store processed `PurchaseId`s in the player save inside `MarketplaceService.ProcessReceipt` and return `Enum.ProductPurchaseDecision.PurchaseGranted` ONLY after durable save confirmation.

---

## 5. Multi-Player Audio Mix (`SoundGroups` & Spatial Culling)

- **Bus Separation (`SoundService`):** Create `MasterGroup` → `MusicGroup` (ducked `-18` to `-24 dB` or lowered dynamically during big reveals) + `SFXGroup` (`-2` dB). Wire 1-click Music/SFX toggles in Settings UI.
- **Spatial Culling:** Keep shared world/combat SFX parented cleanly to 3D `Attachment` / `BasePart` with `RollOffMinDistance = 12`, `RollOffMaxDistance = 65` so distant players never clip mobile device speakers.

---

## 6. Analytics, Leaderboards, Localization & Release Gate

- **FTUE Funnel Telemetry (`AnalyticsService`):** Track `LogOnboardingFunnelStepEvent` across steps `1..5` (`Joined -> Entered Base -> First Action/Hatch -> First Upgrade -> Rebirth/Raid`) + `LogEconomyEvent` for cash sources/sinks.
- **Cross-Server Leaderboards:** Use `OrderedDataStore` refreshed cleanly every `60–120s` (never per player tick!) + surface top earners visibly in the hub.
- **Localization-Safe UI:** Enable `AutoLocalize = true` where appropriate, wrap text containers with `AutomaticSize` / `TextScaled` + `UITextSizeConstraint`, and keep `15–20%` extra horizontal margin in pills/headers so Spanish/Portuguese/Indonesian strings never overflow.
- **Pre-Publish Checklist:** Set sane `Workspace.FallenPartsDestroyHeight`, confirm `RespectFilteringEnabled`, strip any Studio-only free-grant test hooks, and verify mobile + console + desktop Playtests pass with `0` console errors.
