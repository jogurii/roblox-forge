"""Headless Blender: a folder of brick prop specs to one mesh per prop, all sharing one baked texture.

<python with bpy> brick_kit_export.py <out_dir> <spec.json|folder> [...] [--name Kit] [--texture 1024] [--bevel] [--blocks path]
Each spec is one static prop in the block_creature.py format (groups are ignored). Writes per prop
<Prop>.glb (no material; set TextureID to the uploaded <Kit>.png) and, when it has parts with "emit" >= 0.25,
<Prop>_glow.glb for a Neon MeshPart. Pivots sit at the prop's bottom centre. Faces buried inside other boxes are
dropped and studs are 8-sided; box bevels are off unless --bevel or the spec says "bevel": true.
Writes <Kit>.png, kit.json (triangles, size in studs, glow colour per prop) and kit_lineup.png (all props
with the baked texture next to a 5-stud player).
--tiling: no baked atlas. Each prop becomes one mesh per colour (<Prop>/<Prop>_<colour>.glb) whose UVs repeat
the panel tile, so panels stay sharp at any prop size. Each colour gets one small opaque panel tile
(tiles/panel_<rrggbb>.png, 128 px) used as TextureID by every piece of that colour across the kit.
kit.json lists each piece with its colour and tile.
"""
import argparse
import glob
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("out_dir")
ap.add_argument("specs", nargs="+")
ap.add_argument("--name", default="Kit")
ap.add_argument("--texture", type=int, default=1024)
ap.add_argument("--bevel", action="store_true")
ap.add_argument("--tiling", action="store_true")
ap.add_argument("--blocks", default=os.path.join(HERE, "block_creature.py"))
a = ap.parse_args(argv)
out_dir = os.path.abspath(a.out_dir)
os.makedirs(out_dir, exist_ok=True)
paths = []
for p in a.specs:
    paths += sorted(glob.glob(os.path.join(p, "*.json"))) if os.path.isdir(p) else [p]
paths = [os.path.abspath(p) for p in paths]

src = open(a.blocks, encoding="utf-8").read()
sys.argv = ["block_creature.py", paths[0], out_dir]
ns = {"__name__": "block_creature_head"}
exec(compile(src.split("# ---------- scene ----------")[0], a.blocks, "exec"), ns)
bpy, Vector = ns["bpy"], ns["Vector"]
scene = bpy.context.scene
sys.path.insert(0, HERE)
from brick_lite import drop_buried_faces, lite_studs  # noqa: E402


def build_prop(spec):
    s = spec["height_studs"] / spec["units_tall"]
    tu = spec.get("tile", 2.0)
    bevel = a.bevel or spec.get("bevel", False)
    body, glow, glow_col = [], [], None
    for p in spec["parts"]:
        if p["name"].startswith("Preview"):
            continue  # board-only context such as the water around a shore piece; renders show it, the game mesh does not
        c = spec["colors"][p["color"]] if isinstance(p["color"], str) else p["color"]
        tiles, emit = p.get("tiles", True), p.get("emit", 0)
        mat = ns["material"](c, tiles, emit)
        variants = [(p["pos"], p.get("rot", [0, 0, 0]))]
        if p.get("mirror"):
            x, y, z = p["pos"]
            rx, ry, rz = p.get("rot", [0, 0, 0])
            variants.append(([-x, y, z], [rx, -ry, -rz]))
        for pos, rot in variants:
            wpos = [v * s for v in pos]
            ob = ns["block"](p["name"], wpos, p["size"], rot, mat, tiles, p.get("shape", "box"), tu, s)
            for m in list(ob.modifiers):
                if m.type == "BEVEL":
                    if bevel:
                        m.segments = 1
                    else:
                        ob.modifiers.remove(m)
            ob["col"], ob["tiled"] = list(c), bool(tiles)
            ob["cname"] = p["color"] if isinstance(p["color"], str) else "c%d" % (hash(tuple(c)) % 1000)
            if emit >= 0.25:
                glow.append(ob)
                glow_col = glow_col or c
                continue
            if p.get("shape", "box") == "box":
                ob["occ"] = [v * s / 2 for v in p["size"]]
            body.append(ob)
            if p.get("studs"):
                for st in lite_studs(wpos, p["size"], rot, ns["material"](c, False, 0), tu, s):
                    st["col"], st["tiled"], st["cname"] = list(c), False, ob["cname"]
                    body.append(st)
    return body, glow, glow_col


def join(obs, label):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.convert(target="MESH")
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = label
    return ob


props = []
for path in paths:
    spec = json.load(open(path, encoding="utf-8-sig"))
    body, glow, glow_col = build_prop(spec)
    bpy.ops.object.select_all(action="DESELECT")
    for o in body + glow:
        o.select_set(True)
    bpy.context.view_layer.objects.active = (body + glow)[0]
    bpy.ops.object.convert(target="MESH")
    buried = drop_buried_faces(body)
    pieces = []
    if a.tiling:
        keys = {}
        for o in body:
            keys.setdefault((o["cname"], o["tiled"]), []).append(o)
        for (cn, tiled), obs in keys.items():
            col, label = list(obs[0]["col"]), f'{spec["name"]}_{cn}' + ("" if tiled else "_plain")
            pieces.append({"ob": join(obs, label), "color": col, "panels": tiled, "file": label})
        main = None
    else:
        main = join(body, spec["name"])
    gl = join(glow, spec["name"] + "_glow") if glow else None
    allobs = [pc["ob"] for pc in pieces] + ([main] if main else []) + ([gl] if gl else [])
    pts = [o.matrix_world @ v.co for o in allobs for v in o.data.vertices]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    base = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    for o in allobs:
        scene.cursor.location = base
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        o.location = o.location - base
    props.append({"panel_studs": spec.get("tile", 2.0) * spec["height_studs"] / spec["units_tall"], "name": spec["name"], "main": main, "pieces": pieces, "glow": gl, "glow_color": glow_col, "buried": buried,
                  "size": [round(v, 2) for v in (hi - lo)]})

def tiling_export():
    # Studio check (2026-12-19): a MeshPart texture shows its own RGB and ignores MeshPart.Color, and a
    # SurfaceAppearance hid script-built meshes, so each colour gets its own small opaque panel tile.
    import numpy as np
    tile = np.array(ns["tile"], dtype=np.float32)
    step = max(1, tile.shape[0] // 128)
    tile = tile[::step, ::step]
    os.makedirs(os.path.join(out_dir, "tiles"), exist_ok=True)
    tiles = {}

    def tile_for(col):
        key = "".join(f"{int(round(c * 255)):02x}" for c in col[:3])
        if key not in tiles:
            px = np.ones((tile.shape[0], tile.shape[1], 4), np.float32)
            for k in range(3):
                px[..., k] = np.clip(col[k] * tile, 0, 1)
            img = bpy.data.images.new("panel_" + key, tile.shape[1], tile.shape[0], alpha=False)
            img.colorspace_settings.name = "Non-Color"
            img.pixels = px[::-1].ravel().tolist()
            img.filepath_raw = os.path.join(out_dir, "tiles", f"panel_{key}.png")
            img.file_format = "PNG"
            img.save()
            tiles[key] = f"tiles/panel_{key}.png"
        return tiles[key]

    report = {"mode": "tiling", "props": {}}
    for p in props:
        os.makedirs(os.path.join(out_dir, p["name"]), exist_ok=True)
        entry = {"size_studs": p["size"], "buried_faces_removed": p["buried"], "pieces": []}
        for pc in p["pieces"]:
            me = pc["ob"].data
            for poly in me.polygons:
                poly.use_smooth = False
            pc["tris"] = sum(len(q.vertices) - 2 for q in me.polygons)
            entry["pieces"].append({"file": f'{p["name"]}/{pc["file"]}.glb', "color": [round(v, 3) for v in pc["color"]],
                                    "TextureID": tile_for(pc["color"]) if pc["panels"] else None, "tris": pc["tris"]})
            bpy.ops.object.select_all(action="DESELECT")
            pc["ob"].select_set(True)
            bpy.ops.export_scene.gltf(filepath=os.path.join(out_dir, p["name"], pc["file"] + ".glb"),
                                      export_format="GLB", use_selection=True, export_materials="NONE")
        entry["tris"] = sum(pc["tris"] for pc in p["pieces"])
        entry["meshes"] = len(p["pieces"])
        if p["glow"]:
            g = p["glow"].data
            entry["glow"] = {"file": f'{p["name"]}/{p["name"]}_glow.glb', "color": p["glow_color"], "material": "Neon",
                             "tris": sum(len(q.vertices) - 2 for q in g.polygons)}
            bpy.ops.object.select_all(action="DESELECT")
            p["glow"].select_set(True)
            bpy.ops.export_scene.gltf(filepath=os.path.join(out_dir, p["name"], p["name"] + "_glow.glb"),
                                      export_format="GLB", use_selection=True, export_materials="NONE")
            entry["meshes"] += 1
        report["props"][p["name"]] = entry
    tris = [v["tris"] + v.get("glow", {}).get("tris", 0) for v in report["props"].values()]
    report["tris_total"], report["tris_max"] = sum(tris), max(tris)
    report["tiles"] = sorted(tiles.values())
    report["studio"] = {"TextureID": "upload each tiles/panel_<colour>.png once and set it on every piece that "
                                     "names it; pieces without TextureID take MeshPart.Color only",
                        "RenderFidelity": "Automatic", "CollisionFidelity": "Box",
                        "small clutter": "CanCollide/CanTouch/CanQuery false, CastShadow false"}
    json.dump(report, open(os.path.join(out_dir, "kit.json"), "w"), indent=1)
    return report


if a.tiling:
    report = tiling_export()
    PX_PER_STUD = None
else:
    # one atlas for every prop
    mains = [p["main"] for p in props]
    for ob in mains:
        me = ob.data
        (me.uv_layers.get("UVMap") or me.uv_layers[0]).active_render = True
        me.uv_layers.active = me.uv_layers.new(name="Atlas")
    bpy.ops.object.select_all(action="DESELECT")
    for ob in mains:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = mains[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv_area = area3d = 0.0
    for ob in mains:
        me = ob.data
        uvs = me.uv_layers["Atlas"].data
        for poly in me.polygons:
            area3d += poly.area
            pts = [uvs[i].uv for i in poly.loop_indices]
            uv_area += abs(sum(pts[i].x * pts[i - 1].y - pts[i - 1].x * pts[i].y for i in range(len(pts)))) / 2
    PX_PER_STUD = round(math.sqrt(uv_area / max(area3d, 1e-9)) * a.texture, 1)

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
    img = bpy.data.images.new(a.name, a.texture, a.texture)
    for m in {m for ob in mains for m in ob.data.materials}:
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = img
        m.node_tree.nodes.active = t
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=4, use_clear=True)
    img.filepath_raw = os.path.join(out_dir, a.name + ".png")
    img.file_format = "PNG"
    img.save()

    kit_mat = bpy.data.materials.new(a.name)
    kit_mat.use_nodes = True
    bsdf = next(n for n in kit_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.42
    tn = kit_mat.node_tree.nodes.new("ShaderNodeTexImage")
    tn.image = img
    kit_mat.node_tree.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    report = {"texture": a.name + ".png", "props": {}}
    for p in props:
        me = p["main"].data
        me.materials.clear()
        me.materials.append(kit_mat)
        for uv in [u for u in me.uv_layers if u.name != "Atlas"]:
            me.uv_layers.remove(uv)
        for poly in me.polygons:
            poly.use_smooth = False
        entry = {"tris": sum(len(q.vertices) - 2 for q in me.polygons), "size_studs": p["size"],
                 "buried_faces_removed": p["buried"], "file": p["name"] + ".glb"}
        if p["glow"]:
            g = p["glow"].data
            gm = bpy.data.materials.new(p["name"] + "_glow")
            gm.use_nodes = True
            gb = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            lin = [v ** 2.2 for v in p["glow_color"]]
            gb.inputs["Base Color"].default_value = (*lin, 1)
            gb.inputs["Emission Color"].default_value = (*lin, 1)
            gb.inputs["Emission Strength"].default_value = 2.0
            g.materials.clear()
            g.materials.append(gm)
            entry["glow"] = {"file": p["name"] + "_glow.glb", "tris": sum(len(q.vertices) - 2 for q in g.polygons),
                             "color": p["glow_color"], "material": "Neon"}
        report["props"][p["name"]] = entry
        for ob, fname in [(p["main"], p["name"])] + ([(p["glow"], p["name"] + "_glow")] if p["glow"] else []):
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.ops.export_scene.gltf(filepath=os.path.join(out_dir, fname + ".glb"), export_format="GLB",
                                      use_selection=True, export_materials="NONE")
    tris = [v["tris"] + v.get("glow", {}).get("tris", 0) for v in report["props"].values()]
    report["tris_total"], report["tris_max"] = sum(tris), max(tris)
    report["px_per_stud"] = PX_PER_STUD
    report["px_per_panel_min"] = round(PX_PER_STUD * min(p["panel_studs"] for p in props), 1)
    report["studio"] = {"TextureID": f"upload {a.name}.png once, use it on every prop",
                        "RenderFidelity": "Automatic", "CollisionFidelity": "Box",
                        "small clutter": "CanCollide/CanTouch/CanQuery false, CastShadow false"}
    json.dump(report, open(os.path.join(out_dir, "kit.json"), "w"), indent=1)


# lineup with a 5-stud player
world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.78, 0.82, 0.88, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.9
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(45), math.radians(-10), math.radians(-30)))
bpy.context.active_object.data.energy = 2.6
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(60), 0, math.radians(150)))
bpy.context.active_object.data.energy = 0.8
x = 0.0
for p in props:
    w = p["size"][0]
    x += w / 2
    for ob in [pc["ob"] for pc in p["pieces"]] + ([p["main"]] if p["main"] else []) + ([p["glow"]] if p["glow"] else []):
        ob.location.x += x
    x += w / 2 + 1.5
ns["player"](x + 1.0, 1.0)
x += 3.0
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.view_settings.view_transform = "Standard"
scene.render.film_transparent = False
scene.render.resolution_x, scene.render.resolution_y = 1600, 700
top = max(p["size"][2] for p in props + [{"size": [0, 0, 5]}])
cd = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cd)
scene.collection.objects.link(cam)
scene.camera = cam
cd.type = "ORTHO"
tgt = Vector((x / 2, 0, top / 2))
cam.location = tgt + Vector((-0.35, -1.0, 0.55)).normalized() * (x + 20)
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
cd.clip_end = 1000
bpy.context.view_layer.update()
inv = cam.matrix_world.inverted()
corners = [inv @ (o.matrix_world @ Vector(c)) for o in scene.objects if o.type == "MESH" for c in o.bound_box]
x0, x1 = min(c.x for c in corners), max(c.x for c in corners)
y0, y1 = min(c.y for c in corners), max(c.y for c in corners)
cam.location = cam.matrix_world @ Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0))
cd.ortho_scale = max(x1 - x0, (y1 - y0) * 1600 / 700) * 1.06
scene.render.filepath = os.path.join(out_dir, "kit_lineup.png")
bpy.ops.render.render(write_still=True)
print("KIT_EXPORT_JSON", json.dumps({"props": {k: v["tris"] + v.get("glow", {}).get("tris", 0)
                                               for k, v in report["props"].items()},
                                     "tris_total": report["tris_total"], "texture": report.get("texture", report.get("tiles")),
                                     "mode": report.get("mode", "atlas"),
                                     "meshes": {k: v.get("meshes", 1 + bool(v.get("glow")))
                                                for k, v in report["props"].items()},
                                     "px_per_stud": report.get("px_per_stud"),
                                     "px_per_panel_min": report.get("px_per_panel_min")}))
