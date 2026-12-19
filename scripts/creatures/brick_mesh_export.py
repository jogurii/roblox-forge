"""Headless Blender: turn a brick spec into one textured mesh per rig group, ready for Roblox MeshParts.

<python with bpy> brick_mesh_export.py <spec.json> <out_dir> [--texture 1024] [--blocks path] [--lite]
Builds the creature with block_creature.py's blocks (this folder's, or a project's own copy via --blocks), joins every rig group (spec "group"/"group_m") into one
mesh, bakes colours and the panel pattern into one texture per set (head, body, legs, tails), scales to studs and
writes <name>.glb, <name>_<set>.png, pivots.json (Roblox space: x = -spec x, y = up, z = spec y; studs) and
report.json, then renders mesh_front.png, mesh_left.png and mesh_q34.png of the baked result.
--lite: deletes faces buried inside another box of the same rig group (overlapping lumps and chain joints) and
builds studs as plain 8-sided cylinders.
--no-bevel: sharp box edges. Bevels are about three quarters of the triangles; the panel texture still draws each
block's border, so at play distance the difference is small. Check mesh_q34.png before shipping it. Only faces wholly inside one box go, so nothing visible opens up, and only
within a group, so a joint that bends still has its faces.
"""
import argparse
import inspect
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("spec")
ap.add_argument("out_dir")
ap.add_argument("--texture", type=int, default=1024)
ap.add_argument("--blocks", default=os.path.join(HERE, "block_creature.py"))
ap.add_argument("--lite", action="store_true")
ap.add_argument("--no-bevel", action="store_true")
_a = ap.parse_args(argv)
LITE = _a.lite
NO_BEVEL = _a.no_bevel
tool, spec_path, out_dir, TEX = _a.blocks, os.path.abspath(_a.spec), os.path.abspath(_a.out_dir), _a.texture
os.makedirs(out_dir, exist_ok=True)

src = open(tool, encoding="utf-8").read()
sys.argv = ["block_creature.py", spec_path, out_dir]
ns = {"__name__": "block_creature_head"}
exec(compile(src.split("# ---------- scene ----------")[0], tool, "exec"), ns)
bpy, Vector, Euler, specs = ns["bpy"], ns["Vector"], ns["Euler"], ns["specs"]
spec = specs[0]
scene = bpy.context.scene
name = spec["name"]
tu = spec.get("tile", 2.0)

N_MAT_ARGS = len(inspect.signature(ns["material"]).parameters)

def lite_studs(pos, size, rot, mat, tu, scale):
    nx, ny = max(1, round(size[0] / tu)), max(1, round(size[1] / tu))
    E = Euler([math.radians(r) for r in rot])
    R = E.to_matrix()
    for i in range(nx):
        for j in range(ny):
            local = Vector((-size[0] / 2 + (i + 0.5) * size[0] / nx, -size[1] / 2 + (j + 0.5) * size[1] / ny,
                            size[2] / 2 + 0.1 * tu)) * scale
            bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.3 * tu * scale, depth=0.2 * tu * scale,
                                                location=Vector(pos) + R @ local, rotation=E)
            bpy.context.active_object.data.materials.append(mat)


def drop_buried_faces(objs):
    """Delete faces whose every vertex lies inside one box occluder of the same group (not the face's own box)."""
    import bmesh
    import numpy as np
    occ = [(o, np.array(o["occ"]) - 1e-3, np.array(o.matrix_world.inverted())) for o in objs if "occ" in o]
    removed = 0
    for o in objs:
        me = o.data
        n = len(me.vertices)
        if not n or not me.polygons:
            continue
        co = np.empty(n * 3); me.vertices.foreach_get("co", co)
        w = np.array(o.matrix_world)
        pts = np.c_[co.reshape(-1, 3), np.ones(n)] @ w.T
        lv = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", lv)
        ls = np.empty(len(me.polygons), int); me.polygons.foreach_get("loop_start", ls)
        hidden = np.zeros(len(me.polygons), bool)
        for oc, half, inv in occ:
            if oc is o:
                continue
            loc = (pts @ inv.T)[:, :3]
            inside = (np.abs(loc) < half).all(axis=1)
            if inside.any():
                hidden |= np.minimum.reduceat(inside[lv].astype(np.int8), ls).astype(bool)
        if hidden.any():
            bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(hidden)[0]], context="FACES")
            bm.to_mesh(me); bm.free()
            removed += int(hidden.sum())
    return removed


# build like block_creature.build, but remember each object's rig group
for p in spec["parts"]:
    c = spec["colors"][p["color"]] if isinstance(p["color"], str) else p["color"]
    tiles = p.get("tiles", True)
    extra = (p.get("metallic", 0.0), p.get("roughness", 0.42), p.get("transmission", 0.0))[:N_MAT_ARGS - 3]
    mat = ns["material"](c, tiles, p.get("emit", 0), *extra)
    stud_mat = ns["material"](c, False, 0, *extra)
    variants = [(p["pos"], p.get("rot", [0, 0, 0]), p.get("group", "Body"))]
    if p.get("mirror"):
        x, y, z = p["pos"]
        rx, ry, rz = p.get("rot", [0, 0, 0])
        variants.append(([-x, y, z], [rx, -ry, -rz], p.get("group_m", p.get("group", "Body"))))
    for k, (pos, rot, grp) in enumerate(variants):
        before = set(scene.objects)
        ob = ns["block"](p["name"] + ("_R" if k else ""), pos, p["size"], rot, mat, tiles, p.get("shape", "box"), tu, 1.0)
        for m in list(ob.modifiers):
            if m.type == "BEVEL":
                if NO_BEVEL:
                    ob.modifiers.remove(m)
                else:
                    m.segments = 1
        if p.get("shape", "box") == "box":
            ob["occ"] = [v / 2 for v in p["size"]]
        if p.get("studs"):
            (lite_studs if LITE else ns["studs"])(pos, p["size"], rot, stud_mat, tu, 1.0)
        for o in set(scene.objects) - before:
            o["grp"] = grp

bpy.ops.object.select_all(action="DESELECT")
for o in scene.objects:
    o.select_set(True)
bpy.context.view_layer.objects.active = next(iter(scene.objects))
bpy.ops.object.convert(target="MESH")

pivots = spec.get("pivots", {})
groups = {}
for o in list(scene.objects):
    groups.setdefault(o["grp"], []).append(o)
BURIED = sum(drop_buried_faces(obs) for obs in groups.values()) if LITE else 0
joined = {}
for g, obs in groups.items():
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = g
    piv = pivots.get(g)
    if piv is None:
        piv = list(sum((ob.matrix_world @ Vector(c) for c in ob.bound_box), Vector()) / 8)
    scene.cursor.location = piv
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    joined[g] = ob


def set_of(g):
    if g.startswith("Tail"): return "tails"
    if g.startswith("Leg"): return "legs"
    if g in ("Head", "Mouth", "Ear_L", "Ear_R", "Tongue", "Teeth") or g.startswith("Face"): return "head"
    return "body"


sets = {}
for g, ob in joined.items():
    sets.setdefault(set_of(g), []).append(ob)

scene.render.engine = "CYCLES"
scene.cycles.samples = 8
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
except Exception as e:
    print("GPU setup failed, using CPU:", e)

baked = {}
for sname, obs in sets.items():
    for ob in obs:
        me = ob.data
        src_uv = me.uv_layers.get("UVMap") or me.uv_layers[0]
        src_uv.active_render = True
        atlas = me.uv_layers.new(name="Atlas")
        me.uv_layers.active = atlas
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new(f"{name}_{sname}", TEX, TEX)
    mats = {m for ob in obs for m in ob.data.materials}
    for m in mats:
        nt = m.node_tree
        for n in [n for n in nt.nodes if n.name == "BakeTarget"]:
            nt.nodes.remove(n)
        t = nt.nodes.new("ShaderNodeTexImage")
        t.name, t.image = "BakeTarget", img
        nt.nodes.active = t
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=6, use_clear=True)
    img.filepath_raw = os.path.join(out_dir, f"{name}_{sname}.png")
    img.file_format = "PNG"
    img.save()
    baked[sname] = img

# swap to one baked material per set, keep only the atlas UVs, scale to studs
s = spec["height_studs"] / spec["units_tall"]
report = {"meshes": {}, "textures": {k: f"{name}_{k}.png" for k in baked}}
for sname, obs in sets.items():
    m = bpy.data.materials.new(f"{name}_{sname}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.42
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = baked[sname]
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    for ob in obs:
        me = ob.data
        me.materials.clear()
        me.materials.append(m)
        for uv in [u for u in me.uv_layers if u.name != "Atlas"]:
            me.uv_layers.remove(uv)
        me.uv_layers["Atlas"].active_render = True
        for poly in me.polygons:
            poly.use_smooth = False
        report["meshes"][ob.name] = {"tris": sum(len(p.vertices) - 2 for p in me.polygons), "texture": sname}
for ob in joined.values():
    ob.location = ob.location * s
    ob.scale = (s, s, s)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
report["mesh_count"] = len(joined)
report["tris_total"] = sum(v["tris"] for v in report["meshes"].values())
report["tris_max"] = max(v["tris"] for v in report["meshes"].values())
report["lite"] = {"buried_faces_removed": BURIED, "bevel": not NO_BEVEL} if LITE else False
report["studio"] = {"RenderFidelity": "Automatic", "CollisionFidelity": "Box",
                    "CanCollide/CanTouch/CanQuery": "false on every MeshPart; collide with one invisible root box"}
piv_out = {g: [round(-ob.location.x, 4), round(ob.location.z, 4), round(ob.location.y, 4)] for g, ob in joined.items()}
json.dump(piv_out, open(os.path.join(out_dir, "pivots.json"), "w"), indent=1)
json.dump(report, open(os.path.join(out_dir, "report.json"), "w"), indent=1)
bpy.ops.export_scene.gltf(filepath=os.path.join(out_dir, f"{name}.glb"), export_format="GLB", use_selection=False)

# check renders of the baked meshes
world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.78, 0.82, 0.88, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.9
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(45), math.radians(-10), math.radians(-30)))
bpy.context.active_object.data.energy = 2.6
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(60), 0, math.radians(150)))
bpy.context.active_object.data.energy = 0.8
scene.cycles.samples = 32
scene.cycles.use_denoising = True
scene.view_settings.view_transform = "Standard"
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 768
lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
for o in joined.values():
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        lo = Vector(map(min, lo, w)); hi = Vector(map(max, hi, w))
mid, ext = (lo + hi) / 2, hi - lo
cd = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cd)
scene.collection.objects.link(cam)
scene.camera = cam
for fname, d, span, ortho in (("mesh_front", (0, -1, 0), max(ext.x, ext.z), True),
                              ("mesh_left", (1, 0, 0), max(ext.y, ext.z), True),
                              ("mesh_q34", (-0.75, -1.0, 0.45), None, False)):
    dv = Vector(d).normalized()
    cd.type = "ORTHO" if ortho else "PERSP"
    cd.lens = 60
    cam.location = mid + dv * (ext.length * (3 if ortho else 2.3))
    cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
    if ortho:
        cd.ortho_scale = span * 1.08
    cd.clip_end = ext.length * 10
    scene.render.filepath = os.path.join(out_dir, fname + ".png")
    bpy.ops.render.render(write_still=True)
print("MESH_EXPORT_JSON", json.dumps({k: report[k] for k in ("mesh_count", "tris_total", "tris_max", "lite")}))
