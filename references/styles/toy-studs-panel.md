# Style profile: Toy Studs with panel detail

A brick-toy world built from plain Roblox parts that never looks flat or cheap, and stays light enough for
phones. Use it when a project picks a chunky brick look for maps, props and buildings. Proven on a
12,000-part island (2026-12).

## The look
- **Smooth plastic + a panel grid texture.** Every block is `SmoothPlastic` with one shared
  `MaterialVariant`: a recessed-panel grid image, tinted by the part's own colour. One image for the whole
  game, so it costs almost no memory. Make 2–3 variants by tile size (e.g. 1, 2 and 4 studs per panel) and
  match the panel size to the part's scale so everything reads as one set.
- **Studs only on trim.** Roof ridges, post caps, fence posts, curb tops, path edges. Studs on every top
  face is busy and costs parts.
- **Warm pastel palette** for buildings (cream walls, coral roofs, butter trim); richer greens and browns for
  nature. No Neon; lights glow only at night.
- **Where the detail goes:** plants, rocks, ground and paths get the panel texture; house walls can stay
  plain pastel so homes read as cosy and calm. Texture on everything is too busy and hides creatures.
- **Built-in realistic materials** (grass, brick, pebble) clash with the toy look and go muddy at distance.

## Nature props (the "never flat" recipe)
- **3–4 shapes per type** (tall, lean, twin, young tree; slab, standing, mossy, cluster rock) plus a seed
  that reshuffles the leaf blocks. Pick the shape and seed from the position so rebuilds are identical.
- **Roots:** 3–5 stepped buttress roots of different lengths, each a tall block against the trunk plus a
  thick, lower wedge that dips into the ground; a slightly wider step at the trunk foot; a darker-grass
  patch under it. A single thin wedge reads as a plank; a soil square reads as a doormat.
- **Light from above for free:** shade each leaf block by height (darker underneath and inside, lighter on
  top) and rocks lighter on top, darker at the base. Only colours change, no extra parts.
- **Ground contact:** sink rocks slightly, add one or two pebbles or a tuft at the base (no collision, no
  shadow).
- **Moss only on top faces.**

## Part budgets (per model)
| Model | Budget |
|---|---|
| Tree | 20–27 |
| Giant tree (55 tall) | ~46 |
| Bush | 12 |
| Rock | 10–14 |
| Grass clump | ~34 |
| Flower bunch | ~21 |

Put the budgets in a unit test so a prop that grows over its budget fails.

## Making a prop lighter without making it worse
1. Remove blocks you can't see from outside (inner leaves, roots under roots).
2. Make the remaining blocks a little bigger so the silhouette stays full.
3. Replace multi-part spikes with one wedge.
4. Compare old and new side by side in Play at normal camera distance before switching. If a version
   looks thinner, keep more pieces (grass kept two thirds of its blades).
5. Very small scaled pieces z-fight against themselves; keep a minimum scale (e.g. 0.5).

## Performance rules
- Identical blocks (same size, colour, material) are drawn together: reuse a small fixed set of sizes.
- Decoration: `CanCollide`, `CanTouch`, `CanQuery` off and `CastShadow` off.
- Streaming on; whole village target set early (e.g. under 12,500 parts) and checked by a test.
- Bake the busiest props into one mesh each only if measurements show the need (needs an asset upload,
  ask the owner first).
