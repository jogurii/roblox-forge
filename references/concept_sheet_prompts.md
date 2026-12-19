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
5. **Split the views** with `forge_cli.py sheet-split sheet.png views/ --names front side back three_quarter`
   (check `boxes.png`) when the generator accepts several views (multi-image or multiview input); otherwise
   give it the 3/4 view. Keep the full sheet in the project as the reference.
6. Write the body plan from the approved sheet, then `image-to-3d` → `mesh-clean` → `rig-mesh`, with a
   lineup render after each step. The stage prompts and the body plan format are in
   [model_pipeline_prompts.md](model_pipeline_prompts.md).

## Turnaround prompt template

Fill the `<...>` parts. Keep the style block word for word across every member of a family and change only
the subject block, so ten pets still read as one set.

```text
Character turnaround sheet of <subject, e.g. "a forest guardian deer">, for a 3D game model.
Subject: <body shape, proportions, signature detail, describing only parts the picked concept has>.
Views: front, left side, back, and 3/4 front, all orthographic, same scale, standing on one shared ground
line, evenly spaced with clear gaps between views.
Pose: neutral <"A-pose, arms 45 degrees down" for bipeds | "standing square" for four legs | "body laid out
straight" for serpents>, <only if it has tails, wings or tentacles: "spread so none overlaps the body">,
mouth closed, eyes open.
Style: <style block, e.g. "low-poly faceted look, large flat colour areas, no texture detail, chunky
readable shapes, toy-like proportions">.
Palette: <"white #f2efe9, light grey #c9c6c2, deep red #8e1b2c, bright red #d23a48, gold #e8b33a">.
Lighting: flat, even studio light, no cast shadows, no rim glow.
Background: plain light grey, nothing else in the frame.
Same design in every view: identical markings, colours and number of tails, horns and ears.
No text, labels, arrows or frames inside the views.
```

For a multi-colour palette strip, ask for it as a separate row under the views, never overlapping them.

## Sheet check (before any 3D)

- Same design in every view: count tails, horns, ears, spikes, eyes; compare markings side to side.
- Orthographic: no foreshortening, the side view's head and tail sit on the same height as the front's.
- Readable silhouette: gaps between legs, between tails, between arms and body. Shapes that touch in the
  image get fused in the mesh.
- Nothing important hidden in every view (a feature only visible from above needs a top view).
- Lighting flat enough that shadows will not be read as dark colour patches by `mesh-clean`.
- Colours match the palette; off-palette colours become extra clusters after recolouring.

## Where to generate

The owner's image tool, or local ComfyUI through `comfy_bridge.py run` (templates in
`D:\ComfyUI\workflows\roblox_forge\`). Record the tool and its licence next to the sheet, as for every asset.
