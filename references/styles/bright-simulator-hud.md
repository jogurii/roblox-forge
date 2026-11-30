# Style profile: bright simulator HUD

**Use only when the project picks this style** (its `AGENTS.md` or the user names it). This is one measured
look for bright throw/collect simulators, not a rule for every Roblox game. For other genres, measure the
reference with Kinearc and write a new profile next to this one (`styles/<name>.md`).

Measured from a popular throw-and-collect simulator at `1920x1080` and on iPhone. Use the measurements, not the art:
no copied icons, names or layouts beyond these proportions.

## Top-bar utility circles (`Bag`, `Gear`)
- Parent row inside `TopbarSafeInsets`, anchored to the Unibar baseline: `AnchorPoint(0, 1)`,
  `Position = UDim2.new(0, 8, 1, -2)`. Gives `44x44` circles at `Y = 12..56` on 1080p, `36x36` when `vp.Y <= 480`.
- Dark charcoal `#101114`, `BackgroundTransparency = 0.20`, no bright border.
- Glyphs from `forge_cli.py icon-utility bag|gear` at `0.56` scale inside the circle (not Frame rectangles).

## Side rail and hotbar cards (`Index`, `Shop`, `Evolve`, hotbar slots)
- Dark glass: `#0E1014`, `BackgroundTransparency = 0.35`, `UICorner(0.22, 0)`.
- White inner rim `1.6px` `#E6EEFF` at `Transparency = 0.42`, plus a solid `2.4px` black outer `UIStroke`.
- Size `UDim2.fromScale(0.14, 0.14)` + `UIAspectRatioConstraint(1)` + `UISizeConstraint(Min 48, Max 92)`.
- Icons trimmed with `--padding 0.04`, shown at `UDim2.fromScale(0.92, 0.88)` (fills about 82-86% of the card).
- Caption `UDim2.new(1.30, 0, 0.28, 0)`, `TextScaled`, thick black outline.
- Keep the centre `65%` of the screen clear.

## Currency numbers
- Bottom-left. Power `#8CF4FF -> #1498FF`, Cash `#A6FF76 -> #2EE834`, `UIGradient.Rotation = 90`, `3px` black stroke.
- Leave `>= 10px` before any dial/gear button. On mobile keep them read-only and about `50px` tall, and never
  put interactive buttons inside the thumbstick area.

## Shine, hover and store
- Metallic shine only on primary CTAs (`EQUIP BEST`, `SELL ALL`, purchase): a `Size(1,1)` overlay with the
  same `UICorner`, animating `UIGradient.Offset` at `Rotation = 24`. Never `ClipsDescendants` on a rounded
  card (square bleed), and never on every button.
- Hover `1.00 -> 1.06` (`0.11s Quad.Out`), press `0.93` (`0.06s`), release `Back.Out` (`0.18s`).
- Store: horizontal cards, `ScrollingDirection = X`, `SortOrder = LayoutOrder`.
- Turntable `ViewportFrame`: `BackgroundTransparency = 1`, `LightDirection = Vector3.new(-0.35, -0.65, 1)`,
  `Ambient = Color3.fromRGB(238, 242, 255)` (front-lit, no black silhouettes), continuous orbit
  `(os.clock() * speed) % (2*math.pi)`, `-22°` header stripes, black strokes on every label.

## Console
- `Selectable = true` on every interactive card, `SelectionGroup = true` per panel, `B`/Back closes modals.
