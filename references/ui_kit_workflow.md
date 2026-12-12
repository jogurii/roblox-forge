# UI Kit First Workflow (Step 0 -> Same-Pixels Studio Match)

Pure Luau `Frame + UIGradient + UIStroke + UICorner` produces generic flat rectangles that look like every other simulator. Worse, designing in fake CSS on an HTML board and then "translating" it into flat Roblox `Frame`s guarantees Studio will look different from what the owner approved.

This workflow eliminates both AI-slop and HTML-vs-Studio drift by locking **real PNG assets + an All-Aspects Detail Inventory + one JSON manifest** before touching Studio code.

## Step 0: Direction Brainstorm (in `active-board.html`)
Present **3–4 genuinely original UI Kit sheets** rooted in the game's physical world (never generic dark-glass simulator clones, never copying reference games). CSS mockups are allowed **only in Step 0** to compare overall directions fast. Each sheet must show all 5 connected layers together:
1. **Material & Silhouette DNA:** Physical surface (molded studs, brushed metal, chamfered toy packaging, enamel pins, recessed LCD wells, etc.), corner geometry, outline weight, and specular highlight.
2. **9-Slice Surface Swatches (`SliceCenter`):** Panel Shell + Header + Close `X`, Default / Selected / Locked Cards, Semantic Buttons (`Buy`, `Equip`, `Use`, `Danger`, `Disabled`), Active/Inactive Tabs.
3. **Small Interactive Controls:** Toggle Switch (ON/OFF), Slider / Volume / Progress Bar, Badges/Pills (`NEW!`, `x8`, rarity/element tags), Tooltips & Confirm Dialogs.
4. **Unified Icon Pack Style:** Every HUD + menu icon shares ONE camera angle, ONE material, and ONE outline weight — zero mixed emoji/flat/3D mismatches.
5. **Micro-Interaction + SFX Spec:** Hover, Press, Independent Icon Hop, Open/Close, Row Cascade, Error Shake, and matching SFX.

## Step 1: Same-Pixels PNG Lock + All-Aspects Detail Inventory (MANDATORY BEFORE STUDIO)
Once the owner picks a Step 0 direction (e.g. `K1`):
1. **Same-Pixels Rule (Zero CSS-to-Frame Drift):**
   - Generate the **actual 2× PNG assets FIRST** (9-slice panels, buttons, toggles, bars, badges, tileable backgrounds/patterns, unified icons) with exact `SliceCenter` rects.
   - Display those **exact PNG files** inside `active-board.html` (including 9-slice stretch proofs at phone + desktop sizes) — **never CSS-faked studs, bevels, or chamfers**.
   - Roblox Studio will upload and render those **exact same PNG files** (`ScaleType.Slice` / `Tile`), making visual drift physically impossible.
2. **All-Aspects Detail Inventory (Zero Silent Guessing):**
   - Present a complete clickable checklist on `active-board.html` covering **every small detail** of the feature before coding:
     - **Every screen & hidden/nested sub-menu:** main HUD, all panels, confirm modals (`ReleaseConfirm`), onboarding/pickers (`StarterPicker`), empty states, locked states, error/toast banners, tooltips.
     - **Every interactive state:** idle, hover, press, selected/active, disabled, attention/badge pulse (mouse, touch, gamepad).
     - **Patterns, backgrounds, transitions & SFX:** tileable textures, drift direction/speed, backdrop dim/blur, open/close/tab timing, and paired audio cues.
   - Every item gets **★ Recommended + one-line why** and can be tweaked/copied by the owner.

## Step 2: Single Locked Manifest (`design-manifest.json`) + Upload
- Write EVERY approved pick into **one** machine-readable file (`design-manifest.json`): PNG path, uploaded `rbxassetid://`, `SliceCenter`, `SliceScale`, hex colors, durations, easing, fonts, and the single owner module.
- Confirm with the owner before uploading new PNGs to Roblox Open Cloud.

## Step 3: Single-Owner Implementation & Anti-Hallucination Edit Protocol
- **Read before editing (never from memory):** Before editing any script, read `design-manifest.json` and the target script first. Never invent hex colors, sizes, timings, or asset IDs from memory.
- **One visual owner (`BrickUI` / `GameUI`):** All 9-slice skinning, buttons, toggles, bars, and motion live in ONE shared module. Individual screens call that module — never stack patches or hand-build raw unskinned buttons/panels.
- **No silent shortcuts:** If an engine limit forces any change from the manifest, stop and report it with a side-by-side comparison.

## Step 4: Verify & Side-by-Side Proof in `active-board.html`
- Run `static_checks.luau` (including single-owner UI check), `ForgeCompatAudit >= 95 (0 FAIL)`, `ForgeLayoutCheck (0 failures)`, and `board_vs_studio_check.py audit` + `render` + `compare` (Real-PNG Board vs Live Studio Play).
- Visually inspect the rendered proof PNG before linking `active-board.html`.
