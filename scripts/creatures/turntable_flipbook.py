"""Turntable flipbook of a brick-built model: N frames of one full turn, plus a sprite sheet for a Roblox ImageLabel.
Pre-rendered frames are smooth on phones and cheaper than live ViewportFrames (shop chips, selectors, inventory).
Run with a Python that has `bpy` (see brick_creatures.md):
  python turntable_flipbook.py <spec.json> <out_dir> [frames=12] [px=256] [cols=4]
Writes <out_dir>/f00.png.. (transparent, px x px) and <out_dir>/sheet.png (cols per row, left->right, top->bottom).
In Roblox: frame i -> ImageRectOffset = ((i % cols) * px, (i // cols) * px), ImageRectSize = (px, px). Upload the
sheet and use its real Image ID (an rbxthumb link is resized to 420 px and breaks the grid).
Self-check: the last line prints frames, sheet size and empty_frames (must be 0).
Uses block_creature.py (same folder) in icon mode: same camera and light as the menu icons."""
import json
import math
import os
import runpy
import sys
import tempfile

import bpy
from PIL import Image

spec_path, out_dir = sys.argv[1], sys.argv[2]
frames = int(sys.argv[3]) if len(sys.argv) > 3 else 12
px = int(sys.argv[4]) if len(sys.argv) > 4 else 256
cols = int(sys.argv[5]) if len(sys.argv) > 5 else 4
os.makedirs(out_dir, exist_ok=True)
renderer = os.path.join(os.path.dirname(os.path.abspath(__file__)), "block_creature.py")

spec = json.load(open(spec_path, encoding="utf-8"))
spec["icon"] = True
tmp = tempfile.mkdtemp()
tmp_spec = os.path.join(tmp, "spec.json")
json.dump(spec, open(tmp_spec, "w", encoding="utf-8"))

sys.argv = ["x", tmp_spec, tmp]
try:
    runpy.run_path(renderer, run_name="__main__")  # builds the scene, shoots icon.png, then sys.exit(0)
except SystemExit:
    pass

scene = bpy.context.scene
pivot = bpy.data.objects.new("Pivot", None)
scene.collection.objects.link(pivot)
for ob in list(scene.objects):
    if ob.type == "MESH" and ob.parent is None:
        ob.parent = pivot
scene.render.resolution_x = scene.render.resolution_y = px * 2  # 2x, then LANCZOS down: smooth edges
scene.cycles.samples = 64

paths = []
for i in range(frames):
    pivot.rotation_euler = (0, 0, 2 * math.pi * i / frames)
    p = os.path.join(out_dir, f"f{i:02d}.png")
    scene.render.filepath = p
    bpy.ops.render.render(write_still=True)
    paths.append(p)

rows = math.ceil(frames / cols)
sheet = Image.new("RGBA", (cols * px, rows * px), (0, 0, 0, 0))
empty = 0
for i, p in enumerate(paths):
    im = Image.open(p).convert("RGBA").resize((px, px), Image.LANCZOS)
    im.save(p)
    if im.getbbox() is None:
        empty += 1
    sheet.alpha_composite(im, ((i % cols) * px, (i // cols) * px))
sheet.save(os.path.join(out_dir, "sheet.png"))
print(f"FLIPBOOK_DONE frames={frames} sheet={sheet.size} empty_frames={empty} out={out_dir}")
