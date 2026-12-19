"""Headless Blender: render a brick spec from fixed angles for checking it against a turnaround sheet.

<python with bpy> brick_render.py <spec.json> <out_dir> [--views front,left,back,top,q34] [--samples 48] [--blocks path]
front/left/back/top are orthographic with a transparent background (left = the creature faces screen-left, like a
turnaround side view); q34 is a perspective 3/4 view from the front-left. Uses the blocks and materials of
block_creature.py (this folder's, or a project's own copy via --blocks), so the look matches its renders.
"""
import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("spec")
ap.add_argument("out_dir")
ap.add_argument("--views", default="front,left,back,top,q34")
ap.add_argument("--samples", type=int, default=48)
ap.add_argument("--blocks", default=os.path.join(HERE, "block_creature.py"))
a = ap.parse_args(argv)
spec_path, out_dir = os.path.abspath(a.spec), os.path.abspath(a.out_dir)
os.makedirs(out_dir, exist_ok=True)

src = open(a.blocks, encoding="utf-8").read()
sys.argv = ["block_creature.py", spec_path, out_dir]
ns = {"__name__": "block_creature_head"}
exec(compile(src.split("# ---------- scene ----------")[0], a.blocks, "exec"), ns)
bpy, Vector = ns["bpy"], ns["Vector"]
ns["build"](ns["specs"][0])

scene = bpy.context.scene
world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.78, 0.82, 0.88, 1)
bg.inputs[1].default_value = 0.9
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(45), math.radians(-10), math.radians(-30)))
bpy.context.active_object.data.energy = 2.6
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(60), 0, math.radians(150)))
bpy.context.active_object.data.energy = 0.8
scene.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
except Exception as e:
    print("GPU setup failed, rendering on CPU:", e)
scene.cycles.samples = a.samples
scene.cycles.use_denoising = True
scene.view_settings.view_transform = "Standard"
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 768

lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
for o in scene.objects:
    if o.type == "MESH":
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
mid, ext = (lo + hi) / 2, hi - lo
cd = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cd)
scene.collection.objects.link(cam)
scene.camera = cam
VIEWS = {"front": ((0, -1, 0), max(ext.x, ext.z)), "left": ((1, 0, 0), max(ext.y, ext.z)),
         "back": ((0, 1, 0), max(ext.x, ext.z)), "top": ((0, 0, 1), max(ext.x, ext.y)),
         "q34": ((-0.75, -1.0, 0.45), None)}
done = []
for v in [x.strip() for x in a.views.split(",") if x.strip()]:
    d, span = VIEWS[v]
    dv = Vector(d).normalized()
    cd.type = "ORTHO" if span else "PERSP"
    cd.lens = 60
    cam.location = mid + dv * ext.length * (3 if span else 2.3)
    cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
    if span:
        cd.ortho_scale = span * 1.08
    cd.clip_end = ext.length * 10
    scene.render.filepath = os.path.join(out_dir, v + ".png")
    bpy.ops.render.render(write_still=True)
    done.append(v)
print("BRICK_RENDER_JSON", {"views": done, "size_units": [round(x, 2) for x in ext]}.__repr__().replace("'", '"'))
