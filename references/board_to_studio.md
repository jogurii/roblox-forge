# From approved board to Studio, without drift

Why designs change on the way into Studio: picks travel as words ("green float"), each hand-off to a
new agent loses detail and the gaps get filled with guesses, HTML and Roblox use different units, fonts
and easing, the map adds light, camera and old assets, and "done" was judged on "it works", not "it
matches the pick". These three steps close those gaps. Use them for every UI, art, motion or sound pick.

## 0. Same-Pixels Rule & All-Aspects Detail Inventory (Stop Drift at the Source)
- **Same-Pixels Rule:** HTML/CSS can fake textures, embossed studs, 3D bevels, and 45° chamfers that raw Roblox `Frame`s cannot draw. Translating fake CSS into raw `Frame + UIGradient + UIStroke` guarantees Studio will look worse and different from the board. For any approved UI, pattern, icon, or VFX: **generate the real 2× PNG / 9-slice `SliceCenter` / flipbook asset FIRST**, render those **exact PNGs** on `active-board.html`, and upload those **exact same PNGs** to Studio. Same pixels = zero drift.
- **All-Aspects Detail Inventory (UI, sub-menus, cutscenes, animation, rigging, maps, VFX, SFX):** Before building any creative area, list **every small detail** in `active-board.html` (main + hidden/nested sub-menus, empty/locked/confirm states, all 6 button states, rig joints/pivots, animation transitions, cutscene camera/beats, patterns/backgrounds, and SFX) with ★ Recommended options + why. Never silently guess unasked details.
- **Anti-Hallucination Edit Protocol:** Store all locked picks in ONE `design-manifest.json` (asset IDs, `SliceCenter`, hex colors, timings, easing, fonts, single owner module). Before editing any script, read the manifest + the target script first — never edit from memory, and never stack patches onto individual screens when a single shared owner module (`BrickUI` / `ForgeMotion`) should own the style.

## 1. Build spec (numbers, not words)
- Boards keep each option's values in one data object (colours, sizes, durations, easing, fonts), so the
  numbers can be read back exactly.
- After the owner picks, write `build-spec-<topic>.json` (project folder, next to the boards): one entry
  per pick with `pick` (e.g. "B9-H2"), `what`, `values` (hex colours, px at the board's base size,
  seconds, easing name, font), `board` (file + card code) and `ref` (screenshot path of the picked card).
- The spec is the only source the builder uses. Anything the spec does not say is a question for the
  owner, never a builder's ruling. A value the builder had to change (engine limit) is listed in its
  report with the reason.

## 2. Web to Roblox translation table
| Board (HTML/CSS) | Roblox |
|---|---|
| px at the board's base size | Offset px at the project's base UI size, then the project's UIScale/Style scale; check on each device size |
| `border: Npx solid` | UIStroke, Thickness N, ApplyStrokeMode Border |
| text outline (`-webkit-text-stroke`, text-shadow ring) | UIStroke on the TextLabel, ApplyStrokeMode Contextual |
| `border-radius` | UICorner (offset px, or scale for "~10 % corners") |
| bottom `box-shadow` (brick base) | a darker copy of the frame offset down by the same px, behind it |
| `linear-gradient` | UIGradient (Color + Rotation) |
| `opacity: a` | Transparency = 1 - a |
| `backdrop-filter: blur` / dim | Lighting BlurEffect (Size) + a dark full-screen Frame |
| CSS easing `cubic-bezier(.2,.8,.2,1)` / ease-out | TweenInfo EasingStyle Cubic or Quint, Out |
| "pop with bounce" / back easing | EasingStyle Back, Out |
| `steps()` sprite animation | ImageRectOffset flipbook on one shared ticker (ForgeMotion) |
| web fonts | Roblox fonts: name the pair in the spec (e.g. Luckiest Guy -> Enum.Font.LuckiestGuy, Fredoka 600 -> FredokaOne); never assume another |
| CSS `transition` on hover | MouseEnter/Leave + SelectionGained/Lost (gamepad) tween, one owner per property |

Add project-specific pairs to the project's style profile when found.

## 2b. Readability and portraits

- Check text contrast in code with `Color3:GetContrastRatio` (4.5 or more for body text, WCAG); for text on a
  changing background, `Color3:GetContrastingColor(dark, light)` picks the readable one.
- `ViewportFrame` portraits fit the model's bounding box with padding, so ears and tails are never clipped.
- Run every HUD icon through the same 2D recipe (outline, saturation) and match the 3D style of the game.

## 3. Builder brief, no-raw-Frame-art rule, and automated match gate
- **Never build UI from a 1-line JSON summary alone.** Before writing Luau, run `scripts/board_vs_studio_check.py audit <boards_dir>` to verify every board's assets resolve (`missing=0`), then render and visually inspect the actual HTML board via `scripts/board_vs_studio_check.py render <board.html> <ref.png>`.
- **No crude raw-`Frame` art:** Complex curved or illustrated UI shapes (scalloped awnings, pointed picket fences, swaying grass blades, starbursts, custom silhouettes) MUST be built either as crisp 2× PNG layers (via FigCraft / PhotoCraft / Pillow / SVG→PNG) or native 2026 Roblox vector/gradient primitives (`Path2D`, `UIGradient.Type` Radial/Conical, `UIShadow`, `StyleSheets`) — never crude stacked flat rectangles.
- The brief names the build spec file, the intact HTML board file (verify `missing=0` first), and card codes, at most 3 picks per dispatch.
- Before wiring a combined look (a whole menu, the HUD), render it once in Studio in a dev-only preview (a DevSheets ScreenGui) and show the owner the side-by-side composite from `scripts/board_vs_studio_check.py compare <board_ref.png> <studio_play.jpg> <out.png>`. Wire it into the game only after the owner says it matches.
- Done = the project's verify skill passes AND `board_vs_studio_check.py compare` produces a side-by-side image (Studio screenshot next to the rendered HTML board card) that has been inspected directly, with every difference named. A difference not in the spec is a bug, not a style choice.
