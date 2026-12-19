# Lead Game Designer & Retention Checkpoints

Official structured gate checklist for thinking through game ideas, core loops, retention, economy math, pre-mortem risks, and long-term LiveOps scalability — without duplicating the 6 domain skills (`roblox-game-design`, `roblox-player-psychology`, `roblox-growth-design`, `roblox-simulator-economy`, `roblox-monetization`, `roblox-analytics`).

## When to Run Each Checkpoint (Trigger Matrix)

| Checkpoint | Trigger (When it MUST run) | Skip When | Required Skills |
|---|---|---|---|
| **A. Concept & Market Gate** | New game idea, major redesign/pivot, or new core loop | Small bugfixes, art/UI polish, isolated refactors | `roblox-game-design`, `roblox-player-psychology`, `roblox-growth-design` |
| **B. Feature & Pre-Mortem Gate** | Before building any new gameplay feature, progression tier, social system, or Robux offer | Pure visual tweaks or text/bug fixes | `roblox-game-design`, `roblox-player-psychology`, `roblox-monetization` |
| **C. Economy & Math Gate** | Any change to currencies, prices, idle or base income, drop rates, RNG/pity, or milestone costs | Non-economy features | `roblox-simulator-economy`, `roblox-player-psychology` |
| **D. Milestone Playtest & First-Minute Gate** | After completing a playable loop or milestone, BEFORE moving to the next major feature | Mid-task WIP edits | `roblox-analytics`, `roblox-studio-workflow` |
| **E. Pre-Launch & LiveOps Gate** | Before publishing, soft-launch, or shipping a major content update | Local prototype milestones | `roblox-growth-design`, `roblox-publish-checklist` |

---

## Checkpoint A — Concept & Market Gate
Run before writing a new spec or approving a major pivot.

- [ ] **Live Market Scan:** Research 2–3 currently successful Roblox games in the same genre (`search_web` + `kinearc` breakdown on reference clips). Record what hooks players in the first 30 seconds and what keeps them returning on D7.
- [ ] **3-Layer Loop Defined:**
  - *Moment-to-moment (10–30s):* Core verb feels inherently fun even with zero rewards.
  - *Session loop (15–30m):* Clear short-term goals, escalating excitement, visible power/status growth.
  - *Long-term meta (D7 / D30 / D90+):* Collections, rare flexes, cooperative events, mastery, and modular expansion slots (`Chapter 1..N`, new routes/worlds).
- [ ] **First 60 Seconds Timeline Locked:**
  - `0–5s`: Spawn directly in-world with immediate visual curiosity (no wall of text/logo).
  - `5–10s`: Player performs the core verb.
  - `10–30s`: First juicy reward lands (guaranteed win / peak-end beat).
  - `30–45s`: Open an incomplete loop (*Zeigarnik* + *endowed progress* — never start at 0%).
  - `45–60s`: Show a visible aspirational goal or rare flex in the world.
- [ ] **Viral / Shareable Hook:** One concrete 5–10 second visual moment players naturally clip for Roblox Moments / TikTok.
- [ ] **Bartle & Platform Check:** Serves Achievers, Explorers, and Socializers without forcing PvP griefing; designed **Phone-first** (thumb ergonomics + readable UI at small sizes).

---

## Checkpoint B — Feature & Pre-Mortem Gate
Run before coding any new gameplay, progression, social, or shop feature.

- [ ] **Role in the Loop:** State explicitly which metric this feature moves (`PTR`, `First-Play Bounce`, `D1`, `Session Length`, `D7/D30`, `Social Density`, or `Fair Conversion`). If it moves none, cut or rethink it.
- [ ] **10-Point Pre-Mortem Stress Test** (answer each in 1 line; fix any "fail" before coding):
  1. *First-minute clarity:* Can a 10-year-old on a phone understand it without reading a paragraph?
  2. *D7 boredom test:* Is this still interesting after doing it 50 times?
  3. *AFK / Macro / Alt-account exploit:* Can bots, autoclickers, or alt accounts break rarity or farm infinite currency?
  4. *Hoarding / Inflation risk:* Does it add currency without a matching sink?
  5. *Social density (12-player server):* Does it bring players together or isolate them?
  6. *Phone-thumb & low-end device budget:* Touch targets `>= 44 px`, zero UI overlap, low draw calls?
  7. *Fair monetization check:* Honest odds/timers, visible pity, zero pay-to-win wall blocking core fun?
  8. *Flex / Status payoff:* Can other players *see* the achievement in the world?
  9. *6-month scalability:* Can we add new worlds/rarities/events via data tables without rewriting code?
  10. *Save & rollback safety:* Schema versioned, backward-compatible, server-authoritative?
- [ ] **Owner Gate:** Creative/UX choices shown on `active-board.html` (with ★ Recommended + live preview) and approved before implementation.

---

## Checkpoint C — Economy & Progression Math Gate
Run whenever currencies, prices, drop odds, pity, or income curves are designed or tuned. **Never guess numbers by feel.**

- [ ] **Python Simulation Executed:** Run a short Python script (deterministic + 1,000-player Monte Carlo for RNG/pity) modeling 4 archetypes: `Casual F2P (15m/day)`, `Core F2P (45m/day)`, `Hardcore F2P (2h/day)`, and `Fair Spender`.
- [ ] **Compact Pacing Table Reported:** Show exact simulated numbers at `5 min`, `30 min`, `2 hr`, `D7`, and `D30`:
  - Time to first reward (`<= 30s`) and first upgrade (`<= 3 min`).
  - Time to each major milestone / route unlock (flag any dead zone or choke point).
  - **Sink-to-Faucet ratio** (confirm currency does not inflate into meaninglessness by D7).
  - **RNG & Pity spread:** Median, 90th percentile, and worst-case pity attempts for every rare or boss drop.
- [ ] **Fairness Guard:** Confirm luck/boost caps are respected and F2P players can reach all core content without hitting a hard paywall.

---

## Checkpoint D — Milestone Playtest & First-Minute Gate
Run after finishing a playable loop/milestone, **before** starting the next major feature (prevents half-baked scope creep).

- [ ] **Live Input Playtest Gate:** Playtest the First 60 Seconds + core loop in Play Solo using Studio MCP (`character_navigation`, `user_keyboard_input`, `user_mouse_input`) recorded with `video_capture`; visually verify timing, camera, and responsiveness.
- [ ] **Audio Self-Listen Gate:** Listen directly to all new SFX/BGM/voice takes via multimodal `read_file` before approval.
- [ ] **Device & Performance Gates:** `ForgeLayoutCheck` (`0` overlap/clip across phone, tablet, console, desktop), `ForgeMotionCheck` (`0` hitches), `ForgePerfCheck` (no frame-time regression).
- [ ] **Funnel Instrumentation Check (`roblox-analytics`):** Key onboarding & economy events exist for: `join -> first_action -> first_reward -> first_upgrade -> return_trigger -> purchase`.

---

## Checkpoint E — Pre-Launch & LiveOps Cadence Gate
Run before publishing, soft-launch, or shipping a major content update.

- [ ] **Packaging Audit (`roblox-growth-design`):** Icon and 3–5 thumbnails are readable at small mobile sizes, show real in-game appeal, and strictly match the first 60 seconds (high PTR, low First-Play Bounce).
- [ ] **First 4 Weeks LiveOps Calendar Locked:**
  - *Hourly / Daily:* Scheduled world events (e.g. a boss event, an hourly rare spawn, streaks with 1 forgiven day).
  - *Weekly (Weeks 1–4):* Lightweight content/event beats planned ahead so D7/D30 retention does not cliff-drop.
- [ ] **A/B Experiment Backlog Ready:** 1–3 falsifiable hypotheses (`If Y changes because evidence Z, metric X moves without harming counter-metric G`).
- [ ] **Release Hygiene (`roblox-publish-checklist`):** All dev-only test hooks stripped/guarded, save migrations verified, Studio returned to Edit mode.
