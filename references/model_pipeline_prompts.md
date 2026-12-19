# Prompt pack: concept to animated Roblox model

Short prompts the owner types, one per stage, and what Claude does with each. They work for any subject:
a human, a four-legged pet, a serpent, a winged creature, a blob, a prop. Write them in any language.
Everything in `<angle brackets>` is filled from the project, never from an example in this file.

## When to use this route
Image-to-3D suits smooth looks: stylized or semi-realistic creatures, vinyl-toy pets, low-poly smooth models,
props. It does not suit brick, voxel or panel-and-stud looks; build those from part lists
([brick_creatures.md](brick_creatures.md)). Converting a generated mesh to blocks gives a blob.

What a test of a many-tailed creature on local Hunyuan3D-2mv (8 GB card) showed, so the owner can set expectations first:
- The generator keeps the outline and redraws what is inside it. A cartoon head came out narrow and realistic,
  with a long muzzle; tails that overlap on the sheet came out as one merged mass. Ask for a sheet where every
  repeated part is drawn apart in every view.
- `mesh-fit` and `mesh-reshape` close part of that gap, once. Each further pass trades one view for another, and
  three rounds made the model worse than the raw mesh. Run one fit and one reshape at most; if the owner still
  says it does not look like the sheet, regenerate from a clearer sheet or change route. Do not keep nudging.
- Outline overlap scores stayed above 0.9 while the owner saw a different character. Show front, side, back, 3/4
  and top at equal height, rendered with light, after every stage, and let the owner judge.
- Colour from projection or `ai-paint` is good on the face side and weak on the back and on parts hidden in the
  views. Plan `mesh-paint` rules for tips, stripes and badges from the start.

## Rules Claude follows at every stage

- **The body plan is the source of truth.** Counts of legs, arms, tails, wings, ears, tentacles and other
  parts come from the approved sheet, written once as the body plan (stage 2). Rig presets, chains and
  variants are derived from it. An example in this file or a number in a prompt never adds a part.
- **A prompt that contradicts the body plan stops the stage.** "Give it 9 tails" for a model whose body plan
  has none is a design change: say what conflicts, ask the owner, and if they want it, go back to stage 1
  for a new sheet. Never rig or animate a part the mesh does not have; `rig-chains` refuses it anyway.
- **Rig preset from body type:** `biped` → `biped_r15`; `quadruped` → `quadruped`; a large boss biped →
  `boss_titan`. No preset fits `serpent`, `aquatic`, `blob` or `prop`: say so, and rig such bodies with chains
  from a Root (`rig-chains` on the plain mesh) or leave them static.
- **Chains only for parts with a free end** listed in the body plan: tails, tentacles, ears, wings, hair,
  antennae, capes. A neck carries a head and belongs to the body rig.
- **Show before moving on:** every stage ends with its picture (board, `boxes.png`, `compare.png`,
  `sway.png`, `lineup.png`) and the owner's yes.

## Body plan (saved in `design-manifest.json` under `body_plan`)

```json
{
  "subject": "<short name>",
  "source": "<path of the approved sheet>",
  "body_type": "<biped | quadruped | serpent | winged | aquatic | blob | prop>",
  "legs": 0, "arms": 0, "tails": 0, "wings": 0, "ears": 0, "tentacles": 0,
  "free_parts": ["<other parts with a free end, e.g. cape, antennae, hair strands>"],
  "asymmetric": false,
  "notes": "<anything a count cannot say: one horn broken, tail split at the tip>"
}
```

Every count is read off the sheet, view by view. A part seen in only one view is listed in `notes` and asked
about, not guessed.

## Stage prompts

**1. Concepts**
> Make 4 concept options for `<subject>` in our `<family / style profile>` style. Vary only `<the thing to
> decide: silhouette | signature detail | colour split>`.

Claude: writes 4 single-view image prompts from the brief and the family's style block
([concept_sheet_prompts.md](concept_sheet_prompts.md)), puts the results on the option board, records the pick.

**2. Turnaround and body plan**
> Write the turnaround prompt for the concept I picked, then write its body plan.

Claude: fills the turnaround template from the picked concept, runs the sheet check, then counts the parts on
the approved sheet into the body plan and shows it to the owner as a short list ("biped, 2 arms, 2 legs,
0 tails, 2 ears, cape") for a yes.

**3. Mesh**
> Turn this sheet into a Roblox mesh: `<triangle budget>` triangles, `<N>` colours.

Claude: `sheet-split --names front left back three_quarter` (check `boxes.png`), then the shape with
`views-to-3d` (local Hunyuan3D-2mv, free; check the `_input_` cut-outs) or a paid image-to-3D, then `mesh-clean` with the budget and colour count
(`--views-dir` with the split views when the generator gave shape only, as local Hunyuan3D-2mini/2mv do),
`--symmetry none` when the body plan says `asymmetric`. Then `ai-paint` on that mesh with the front view and
the palette, `mesh-fit` with the same views folder (image-to-3D guesses proportions; this pulls them onto the
drawing; `--views front,back` if the body comes out long and flat), `mesh-reshape` for parts inside the outline
(read the sheet and the `--grid` render on the same grid; a cartoon head often needs 1.2 to 1.3 times the width)
and to lower triangles for the sheet's facet size. For face markings, crop the sheet's front view at the
face's box fractions, snap it to the palette, and lay it with a `mesh-paint` decal (alpha from the subject
mask, edges faded): the drawn face replaces the painter's guess. Test tail or limb turns by the mean outline
fit over front, side, back and 3/4, never by one view: on the test creature every turn lowered the mean, and `mesh-paint` for tail and ear tips, ropes or straps, and any charm or badge (AI paint fades
the back and invents lettering). Shows the sheet next to the model in front, side and back views rendered
with light and flat shading: an unlit render looks like a sticker and hides how close the model is.

**4. Rig and animate**
> Rig and animate it. Make the motion lively.

Claude, from the body plan only:
1. Picks the rig preset from `body_type` and runs `rig-mesh` with an animation that fits it.
2. Writes `chains.json` with one entry per free part in the body plan, using its count for `fan` or `mirror`
   (two ears = one entry with `"mirror": true`; five tentacles = `"fan": 5`; zero tails = no tail entry).
   Places `from`/`to` by looking at the `compare.png` views and the mesh bounds, and picks amplitude and period
   by size: small light parts swing wider and faster than big heavy ones.
3. Runs `rig-chains` on the `rig-mesh` FBX. Body weights stay as they are; when `rig-mesh` (UniRig) gave
   several tails one shared chain, list that chain's first bone in `remove_bones`. UniRig names and counts
   bones differently on every run (one run gave the test creature one tail chain and ears, the next two tail chains
   and no ears), so read this run's bone tree before writing `chains.json`, and add ear chains from the body
   plan when it gave none. Leave `rest_turn` out by default: turning tails back to match the side view
   shortened them in the front and back views of the test creature and made the model less like its sheet. Use it
   only for a few degrees, and only after comparing all three views with the sheet before and after. A refusal means a `from`/`to` is off the mesh: fix the position; never add `--force` to
   get past it unless the part is real but thinner than its radius.
4. Shows `sway.png` and the body animation, and names any stretched area.

**5. Variants**
> Make `<variant names or count>` variants.

Claude: `mesh-variant` with the named presets or a `--map` built from the style profile; shows `lineup.png`
and pairs each variant with the aura in `variants.json`.

**6. Into Studio**
> Put it in the game.

Claude: uploads with confirmation, inserts it, and runs the Phase 6 mesh import gate.
