# Concept sheets for image-to-3D

Use before `image-to-3d`, Meshy, Tripo or any other image-to-3D tool for a creature, pet, mount, character or
hero prop. A single front image leaves the back and sides to the generator's guess, and that is where wrong
backs, merged legs and lost tails come from. A turnaround sheet gives it every side of one design.

## Order: cheap picks first, then the turnaround

1. **Brief** from the approved register: subject, the family it belongs to, its one signature detail, palette
   (hex values from the style profile), triangle budget and rig preset.
2. **Concept takes:** 3-4 single 3/4 views that differ only in the thing being decided (silhouette, signature
   detail, colour split). Put them on an option board; the owner picks one. Turnarounds of designs nobody
   picked are wasted work.
3. **Turnaround** of the picked take, with the template below.
4. **Sheet check** (below). A sheet that fails goes back to step 3, never on to 3D.
5. **Split the views** with `forge_cli.py sheet-split sheet.png views/ --names front left back three_quarter`
   (check `boxes.png`). All views keep one scale and ground line. Keep the full sheet as the reference.
6. Write the body plan from the approved sheet, then the shape: `views-to-3d views/ out/` (local Hunyuan3D-2mv,
   free, shape only) or a paid multi-image generator; then `mesh-clean --views-dir views/` → `rig-mesh`, with
   a lineup render after each step. The stage prompts and the body plan format are in
   [model_pipeline_prompts.md](model_pipeline_prompts.md).

## Turnaround prompt template

Fill the `<...>` parts. Keep the style block word for word across every member of a family and change only
the subject block, so ten pets still read as one set.

```text
Character turnaround sheet of <subject, e.g. "a forest guardian deer">, for a 3D game model.
Subject: <body shape, proportions, signature detail, describing only parts the picked concept has>.
Views in one row: front, left side (the subject facing left), back, and 3/4 front, all orthographic, same
scale, standing on one shared ground line, evenly spaced with clear gaps between views.
Pose: neutral <"A-pose, arms 45 degrees down" for bipeds | "standing square" for four legs | "body laid out
straight" for serpents>, <only if it has tails, wings or tentacles: "spread so none overlaps the body">,
mouth closed, eyes open.
Style: <style block, e.g. "low-poly faceted look, large flat colour areas, no texture detail, chunky
readable shapes, toy-like proportions">.
Colours only: <"white #f2efe9, deep red #8e1b2c, bright red #d23a48, gold #e8b33a">.
Accessories: <charms, tags, banners, badges> are blank, no writing or symbols on them.
Lighting: bright flat even light with very soft shading, white areas stay white, no cast shadows, no rim glow.
Background: plain light grey, nothing else in the frame.
Same design in every view: identical markings, colours and number of tails, horns and ears.
No text, labels, arrows or frames anywhere.
```

Image generators write fake lettering on any charm, tag or scroll unless told not to; at low poly it turns
into a smudge. A hex list in the prompt keeps reruns and later family members on the same colours.

## Detail sheet (optional, after the turnaround is approved)

The labelled presentation sheet (panels, close-ups, palette swatches with hex codes) helps the owner judge
the design and records the palette, but it never goes into `sheet-split` or a 3D generator: labels, frames,
dark panels and close-ups at other scales break both. Generate it with the approved turnaround as the
reference image:

```text
Model reference sheet for the <subject> in the reference image, same design and colours exactly. Dark
charcoal background with thin panel borders. Panels: head front close-up, head side close-up, <one of each
repeated part: one tail | one wing | one horn>, <one hand or paw>, and a colour palette strip with each swatch
labelled by name and hex code: <same hex list as the turnaround>. Title at the top: "<name>, low poly model
reference". Same style, flat colours. Every part whole inside its panel, none cut off by a border.
<Charms, tags, banners> stay blank as in the turnaround, no writing or symbols on them.
```

## Sheet check (before any 3D)

- Same design in every view: count tails, horns, ears, spikes, eyes; compare markings side to side.
- Orthographic: no foreshortening, the side view's head and tail sit on the same height as the front's.
- Readable silhouette: gaps between legs, between tails, between arms and body. Shapes that touch in the
  image get fused in the mesh.
- Nothing important hidden in every view (a feature only visible from above needs a top view).
- Lighting flat enough that shadows will not be read as dark colour patches by `mesh-clean`.
- No lettering on charms, tags or banners; no labels or frames on the sheet.
- Colours match the palette; off-palette colours become extra clusters after recolouring.

## Where to generate

The owner's image tool, or local ComfyUI through `comfy_bridge.py run` (templates in
`D:\ComfyUI\workflows\roblox_forge\`). Record the tool and its licence next to the sheet, as for every asset.
