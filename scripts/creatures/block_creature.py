"""Headless Blender: build brick-built creatures from JSON part specs and render review shots.

Single creature:  argv: <spec.json> <out_dir>
    renders hero.png, front.png, back34.png, scale.png (next to a 5-stud block player)
Lineup:           argv: lineup <out.png> <spec1.json> <spec2.json> ...
    every creature at its real in-game size (height_studs), left to right, with a player for scale
Camera (single creature, hero + icon shots; every option is optional, default = the old fixed camera). Flags go BEFORE the
spec path, or use a top-level "camera" object in the spec with the same keys without "--cam-" (pitch, yaw, dist, target_z, res):
    --cam-pitch DEG   camera height angle above horizontal (0 = level, 90 = straight down)
    --cam-yaw DEG     0 = straight at the front (-y), + moves the camera toward -x (the creature's right side), - toward +x
    --cam-dist N      distance in design units (default: fit from height / width)
    --cam-target-z F  look-at height as a fraction of units_tall (icon default 0.42, hero 0.45)
    --cam-res WxH     render size in pixels (default 900x900)

Spec format (one JSON file per creature, see example_frog.json):
  units_tall / height_studs set the scale; tile = panel size in units.
  part: name, pos [x,y,z], size [x,y,z], color (key in colors or [r,g,b]),
        shape box|wedge|spike, rot [deg x,y,z], tiles (default true), studs, emit, mirror, group.
  optional top-level "icon": true -> icon mode: no floor, transparent background, one icon.png (menu icons, turntables).
  optional top-level "ground_color" [r,g,b]: floor colour in lineup mode (e.g. meadow grass for props).
  Axes: x = side, -y = front (face), z = up. mirror:true adds a copy at -x with rot y/z negated.
  wedge: right-triangle prism, full height at +y, slope down to -y.  spike: pyramid, apex at +z.
"""
import json
import math
import os
import sys

import bpy  # first: with the bpy wheel, bmesh only imports after bpy
import bmesh
import numpy as np
from mathutils import Euler, Vector

def _take_flags(argv):
    """Pull --cam-* flags out of argv; return (remaining argv, dict)."""
    rest, opts, i = [], {}, 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--cam-") and i + 1 < len(argv):
            opts[a[6:].replace("-", "_")] = argv[i + 1]
            i += 2
        else:
            rest.append(a)
            i += 1
    return rest, opts

sys.argv, CAM_FLAGS = _take_flags(sys.argv)
LINEUP = sys.argv[-1] != "" and "lineup" in sys.argv
if LINEUP:
    k = sys.argv.index("lineup")
    out_png, spec_paths = sys.argv[k + 1], sys.argv[k + 2:]
    out_dir = os.path.dirname(out_png)
else:
    spec_paths, out_dir = [sys.argv[-2]], sys.argv[-1]
os.makedirs(out_dir, exist_ok=True)
specs = [json.load(open(p, encoding="utf-8-sig")) for p in spec_paths]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- panel tile texture (grayscale, multiplied by part colour) ----------
T = 256
yy, xx = np.mgrid[0:T, 0:T] / (T - 1)
edge = np.minimum.reduce([xx, yy, 1 - xx, 1 - yy])
tile = np.ones((T, T), dtype=np.float32)
tile[edge < 0.025] = 0.72                                   # thin seam between blocks
ix0, ix1 = 0.24, 0.76                                       # recessed square in the middle of each face
inner = (xx > ix0) & (xx < ix1) & (yy > ix0) & (yy < ix1)
tile[inner] = 0.91
band = 0.035
tile[inner & ((yy > ix1 - band) | (xx < ix0 + band))] = 0.80
tile[inner & ((yy < ix0 + band) | (xx > ix1 - band))] = 1.0
img = bpy.data.images.new("PanelTile", T, T, alpha=False)
img.pixels = np.dstack([tile, tile, tile, np.ones_like(tile)]).ravel().tolist()
img.filepath_raw = os.path.join(out_dir, "panel_tile.png")
img.file_format = "PNG"
img.save()

mats = {}
def material(c, tiles, emit):
    key = (tuple(c), tiles, emit)
    if key in mats:
        return mats[key]
    c = [x ** 2.2 for x in c]   # spec colours are sRGB (same as Roblox Color3); Blender wants linear
    m = bpy.data.materials.new(f"m{len(mats)}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Specular IOR Level"].default_value = 0.45
    rgb = nt.nodes.new("ShaderNodeRGB")
    rgb.outputs[0].default_value = (*c, 1)
    if tiles:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        nt.links.new(rgb.outputs[0], mix.inputs[6])
        nt.links.new(tn.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    else:
        nt.links.new(rgb.outputs[0], bsdf.inputs["Base Color"])
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*c, 1)
        bsdf.inputs["Emission Strength"].default_value = emit
    mats[key] = m
    return m

def shape_verts(shape, s):
    hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
    if shape == "wedge":
        v = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz)]
        f = [(0, 3, 2, 1), (0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5)]
    elif shape == "spike":
        v = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz), (0, 0, hz)]
        f = [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    else:
        v = [(x, y, z) for z in (-hz, hz) for y in (-hy, hy) for x in (-hx, hx)]
        f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return v, f

def block(name, pos, size, rot, mat, tiles, shape, tile_units, scale):
    """size/pos are in design units; geometry is scaled by `scale`, panel UVs stay in units."""
    me = bpy.data.meshes.new(name)
    v, f = shape_verts(shape, size)
    bm = bmesh.new()
    bv = [bm.verts.new(p) for p in v]
    for face in f:
        bm.faces.new([bv[i] for i in face])
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    uvl = bm.loops.layers.uv.new("UVMap")
    for fc in bm.faces:
        n = fc.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [i for i in range(3) if i != ax]
        ea, eb = size[a], size[b]
        na, nb = max(1, round(ea / tile_units)), max(1, round(eb / tile_units))
        for l in fc.loops:
            p = l.vert.co
            l[uvl].uv = ((p[a] + ea / 2) / ea * na, (p[b] + eb / 2) / eb * nb)
    for vert in bm.verts:
        vert.co *= scale
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = Euler([math.radians(r) for r in rot])
    me.materials.append(mat)
    if shape == "box" and min(size) > 0.25:
        m = ob.modifiers.new("bevel", "BEVEL")
        m.width = min(0.07, min(size) * 0.12) * scale
        m.segments = 2
        m.limit_method = "NONE"
    return ob

def studs(pos, size, rot, mat, tile_units, scale):
    nx, ny = max(1, round(size[0] / tile_units)), max(1, round(size[1] / tile_units))
    E = Euler([math.radians(r) for r in rot])
    R = E.to_matrix()
    for i in range(nx):
        for j in range(ny):
            local = Vector((-size[0] / 2 + (i + 0.5) * size[0] / nx, -size[1] / 2 + (j + 0.5) * size[1] / ny, size[2] / 2 + 0.1 * tile_units)) * scale
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.3 * tile_units * scale, depth=0.2 * tile_units * scale,
                                                location=Vector(pos) + R @ local, rotation=E)
            ob = bpy.context.active_object
            ob.data.materials.append(mat)
            m = ob.modifiers.new("bevel", "BEVEL")
            m.width, m.segments = 0.04 * scale, 2
            bpy.ops.object.shade_smooth()

def build(spec, offset=(0, 0, 0), scale=1.0):
    cols = spec["colors"]
    tu = spec.get("tile", 2.0)
    for p in spec["parts"]:
        c = cols[p["color"]] if isinstance(p["color"], str) else p["color"]
        tiles = p.get("tiles", True)
        mat = material(c, tiles, p.get("emit", 0))
        variants = [(p["pos"], p.get("rot", [0, 0, 0]))]
        if p.get("mirror"):
            x, y, z = p["pos"]
            rx, ry, rz = p.get("rot", [0, 0, 0])
            variants.append(([-x, y, z], [rx, -ry, -rz]))
        for k, (pos, rot) in enumerate(variants):
            wpos = [pos[i] * scale + offset[i] for i in range(3)]
            block(p["name"] + ("_R" if k else ""), wpos, p["size"], rot, mat, tiles, p.get("shape", "box"), tu, scale)
            if p.get("studs"):
                studs(wpos, p["size"], rot, material(c, False, 0), tu, scale)

def player(at_x, s):
    """Classic 5-stud block player, scaled by s (design units per stud)."""
    skin, shirt, pants = [1.0, 0.80, 0.25], [0.2, 0.45, 0.85], [0.18, 0.2, 0.28]
    for (n, p, sz, c) in [("LegL", [0.5, 0, 1.0], [1, 1, 2], pants), ("LegR", [-0.5, 0, 1.0], [1, 1, 2], pants),
                          ("Torso", [0, 0, 3.0], [2, 1, 2], shirt), ("ArmL", [1.5, 0, 3.0], [1, 1, 2], skin),
                          ("ArmR", [-1.5, 0, 3.0], [1, 1, 2], skin), ("Head", [0, 0, 4.6], [1.2, 1.2, 1.2], skin)]:
        block("Fig" + n, [p[0] * s + at_x, p[1] * s, p[2] * s], [x * s for x in sz], (0, 0, 0), material(c, False, 0), False, "box", 99, 1.0)

def spec_bounds(spec):
    xs = [abs(p["pos"][0]) + max(p["size"]) / 2 for p in spec["parts"]]
    return max(xs)

# ---------- scene ----------
world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.62, 0.80, 1.0, 1)
bg.inputs[1].default_value = 0.55
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), math.radians(-12), math.radians(-35)))
sun = bpy.context.active_object
sun.data.energy = 2.4
sun.data.angle = math.radians(8)

scene.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
except Exception as e:
    print("GPU setup failed:", e)
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.view_settings.view_transform = "Standard"
cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 70
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

def ground(tile_world, color=(0.74, 0.75, 0.77)):
    g = block("Ground", (0, 0, -0.5 * tile_world), (240, 240, 1), (0, 0, 0), material(list(color), True, 0), True, "box", 1, tile_world)
    g.modifiers.clear()

def cam_settings(spec, default_dir, default_dist, default_tz, default_res=(900, 900)):
    """Resolve the optional camera (flags beat the spec's "camera" object beat the defaults)."""
    c = dict(spec.get("camera", {}))
    c.update({k: v for k, v in CAM_FLAGS.items()})
    direction, dist, tz, res = default_dir, default_dist, default_tz, default_res
    if "pitch" in c or "yaw" in c:
        p, y = math.radians(float(c.get("pitch", 15))), math.radians(float(c.get("yaw", 0)))
        direction = (-math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))
    if "dist" in c:
        dist = float(c["dist"])
    if "target_z" in c:
        tz = float(c["target_z"])
    if "res" in c:
        w, h = str(c["res"]).lower().split("x")
        res = (int(w), int(h))
    return direction, dist, tz, res

def shoot(path, target, direction, dist):
    t = Vector(target)
    cam.location = t + Vector(direction).normalized() * dist
    cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)

if not LINEUP:
    spec = specs[0]
    tu = spec.get("tile", 2.0)
    build(spec)
    icon_mode = bool(spec.get("icon"))          # icons: no floor, transparent background, hero shot only
    if icon_mode:
        scene.render.film_transparent = True
    else:
        ground(tu * 4)
    H = spec["units_tall"]
    W = spec_bounds(spec)
    if icon_mode:
        d, dist, tz, res = cam_settings(spec, (-0.55, -1.0, 0.45), max(H, W * 1.6) * 3.4, 0.42)
        scene.render.resolution_x, scene.render.resolution_y = res
        shoot(os.path.join(out_dir, "icon.png"), (0, 0, H * tz), d, dist)
        sys.exit(0)
    d, dist, tz, res = cam_settings(spec, (-0.8, -1.0, 0.65), max(H, W * 1.6) * 4.2, 0.45)
    scene.render.resolution_x, scene.render.resolution_y = res
    shoot(os.path.join(out_dir, "hero.png"), (0, 0, H * tz), d, dist)
    shoot(os.path.join(out_dir, "front.png"), (0, 0, H * 0.48), (0, -1, 0.12), max(H, W * 1.6) * 4.0)
    shoot(os.path.join(out_dir, "back34.png"), (0, 0, H * 0.45), (0.9, 0.9, 0.6), max(H, W * 1.6) * 4.2)
    s = H / spec["height_studs"]
    px = W + 3.5 * s
    player(px, s)
    shoot(os.path.join(out_dir, "scale.png"), (px / 2, 0, 5 * s * 0.45), (-0.35, -1.0, 0.3), (px + 4 * s) * 2.6)
else:
    # everything in studs here
    x = 0.0
    for spec in specs:
        s = spec["height_studs"] / spec["units_tall"]
        half = spec_bounds(spec) * s
        x += half
        build(spec, offset=(x, 0, 0), scale=s)
        x += half + 1.2
    player(x + 1.0, 1.0)
    total = x + 2.5
    ground(2.0, next((sp["ground_color"] for sp in specs if sp.get("ground_color")), (0.74, 0.75, 0.77)))
    scene.render.resolution_x, scene.render.resolution_y = 1800, 760
    cam_data.lens = 85
    tallest = max([5.0] + [sp["height_studs"] for sp in specs])   # keep tall props (trees) in frame
    shoot(out_png, (total / 2, 0, max(2.4, tallest * 0.45)), (-0.1, -1.0, 0.22), max(total * 2.75, tallest * 7.5))
print("BLOCK_DONE", out_dir)
