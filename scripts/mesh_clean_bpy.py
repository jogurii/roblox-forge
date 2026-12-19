"""Runs inside Blender / bpy. Called by mesh_clean.py; prints one line `MESH_CLEAN_JSON {...}`.

Turns a heavy textured AI mesh (Meshy, Tripo, Hunyuan, TripoSR) into a Roblox-ready low-poly mesh:
merge by distance -> drop loose junk -> symmetrize -> decimate to a triangle budget -> dissolve degenerates
-> recolour to N flat colours (one palette texture, so it stays one MeshPart) -> shade smooth by angle.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy  # must come first: the bpy wheel only exposes bmesh and mathutils after it loads
import bmesh
import numpy as np
from mathutils import Matrix, Vector, kdtree
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("mesh")
    p.add_argument("out_dir")
    p.add_argument("--name", default="CleanMesh")
    p.add_argument("--tris", type=int, default=7000)
    p.add_argument("--colors", type=int, default=6)
    p.add_argument("--symmetry", choices=["x+", "x-", "none"], default="x+")
    p.add_argument("--merge", type=float, default=0.0005, help="merge distance as a fraction of the bounding-box diagonal")
    p.add_argument("--min-island", type=int, default=12, help="drop disconnected pieces with fewer faces than this")
    p.add_argument("--smooth-angle", type=float, default=30.0)
    p.add_argument("--despeckle", type=int, default=2)
    p.add_argument("--render", type=int, default=640, help="before/after render size in px, 0 = skip")
    return p.parse_args(argv)


def tri_count(me) -> int:
    return sum(len(p.vertices) - 2 for p in me.polygons)


def import_mesh(path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext = path.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        raise SystemExit(f"unsupported mesh type: {ext}")
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise SystemExit("no mesh objects in file")
    for o in bpy.context.scene.objects:
        o.select_set(False)
        if o.type == "MESH":
            for m in list(o.modifiers):
                o.modifiers.remove(m)
            o.parent = None
    for o in [o for o in bpy.context.scene.objects if o.type != "MESH"]:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return obj


def center_on_ground(obj):
    me = obj.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    mn, mx = co.min(0), co.max(0)
    shift = Vector((-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2]))
    me.transform(Matrix.Translation(shift))
    obj.location = (0, 0, 0)
    return float(np.linalg.norm(mx - mn)), (mx - mn)


def base_image(obj):
    for slot in obj.material_slots:
        mat = slot.material
        if not (mat and mat.use_nodes):
            continue
        for n in mat.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                links = n.inputs["Base Color"].links
                if links and links[0].from_node.type == "TEX_IMAGE" and links[0].from_node.image:
                    return links[0].from_node.image
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                return n.image
    return None


def build_sampler(src):
    """Return f(point) -> sRGB colour of the original mesh's surface nearest to that point."""
    me = src.data
    me.calc_loop_triangles()
    bvh = BVHTree.FromObject(src, bpy.context.evaluated_depsgraph_get())
    img = base_image(src)
    uv = me.uv_layers.active.data if me.uv_layers.active else None
    tri_of_poly = {}
    for lt in me.loop_triangles:
        tri_of_poly.setdefault(lt.polygon_index, []).append(lt)
    pix = None
    if img is not None and uv is not None:
        w, h = img.size
        pix = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(pix)
        pix = pix.reshape(h, w, 4)
        if img.colorspace_settings.name not in ("sRGB", "Non-Color") or img.is_float:
            pix[..., :3] = lin_to_srgb(pix[..., :3])
    mat_cols = []
    for slot in src.material_slots:
        c = (0.7, 0.7, 0.7)
        mat = slot.material
        if mat and mat.use_nodes:
            for n in mat.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    c = tuple(lin_to_srgb(np.array(n.inputs["Base Color"].default_value[:3])))
        mat_cols.append(c)
    cattr = me.color_attributes.active_color if me.color_attributes else None

    def sample(p):
        loc, _n, fi, _d = bvh.find_nearest(p)
        if fi is None:
            return (0.5, 0.5, 0.5)
        poly = me.polygons[fi]
        if pix is not None:
            for lt in tri_of_poly.get(fi, []):
                a, b, c = (me.vertices[i].co for i in lt.vertices)
                uva, uvb, uvc = (Vector((*uv[l].uv, 0)) for l in lt.loops)
                t = barycentric_transform(loc, a, b, c, uva, uvb, uvc)
                if t is None:
                    continue
                h, w = pix.shape[:2]
                x = int((t.x % 1.0) * (w - 1))
                y = int((t.y % 1.0) * (h - 1))
                return tuple(pix[y, x, :3])
        if cattr is not None and cattr.domain == "CORNER":
            cs = [cattr.data[l].color_srgb for l in poly.loop_indices]
            return tuple(sum(c[i] for c in cs) / len(cs) for i in range(3))
        if mat_cols:
            return mat_cols[min(poly.material_index, len(mat_cols) - 1)]
        return (0.7, 0.7, 0.7)

    return sample, img is not None


def kmeans(x: np.ndarray, k: int, iters: int = 30, seed: int = 7):
    rng = np.random.default_rng(seed)
    k = min(k, len(x))
    cent = [x[rng.integers(len(x))]]
    for _ in range(1, k):
        d = np.min(((x[:, None, :] - np.array(cent)[None]) ** 2).sum(-1), axis=1)
        cent.append(x[rng.choice(len(x), p=d / d.sum())] if d.sum() > 0 else x[rng.integers(len(x))])
    cent = np.array(cent)
    for _ in range(iters):
        lab = ((x[:, None, :] - cent[None]) ** 2).sum(-1).argmin(1)
        new = np.array([x[lab == j].mean(0) if np.any(lab == j) else cent[j] for j in range(k)])
        if np.allclose(new, cent, atol=1e-5):
            break
        cent = new
    return cent, lab


def lin_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def render(obj, out_png: Path, size: int, dims):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w") if not scene.world else scene.world
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.44, 0.48, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    for o in [o for o in scene.objects if o.type in ("CAMERA", "LIGHT")]:
        bpy.data.objects.remove(o, do_unlink=True)
    ext = max(dims)
    target = Vector((0, 0, dims[2] * 0.45))
    cam_d = bpy.data.cameras.new("cam")
    cam_d.lens = 50
    cam = bpy.data.objects.new("cam", cam_d)
    scene.collection.objects.link(cam)
    cam.location = target + Vector((ext * 1.3, -ext * 2.1, ext * 0.9))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    sun_d = bpy.data.lights.new("sun", "SUN")
    sun_d.energy = 3.0
    sun = bpy.data.objects.new("sun", sun_d)
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    scene.collection.objects.link(sun)
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o is not obj
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


def main():
    a = parse_args()
    src_path = Path(a.mesh).resolve()
    out = Path(a.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    obj = import_mesh(src_path)
    diag, dims = center_on_ground(obj)
    report = {"input": str(src_path), "tris_in": tri_count(obj.data), "verts_in": len(obj.data.vertices)}

    src = obj.copy()
    src.data = obj.data.copy()
    src.name = "source_reference"
    bpy.context.scene.collection.objects.link(src)
    if a.render:
        render(src, out / "before.png", a.render, dims)
    sample, textured = build_sampler(src)
    report["colour_source"] = "texture" if textured else "materials/vertex colours"

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    merged = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=diag * a.merge)
    report["merged_verts"] = merged - len(bm.verts)
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.faces.ensure_lookup_table()
    seen, islands = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, isl = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            isl.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        islands.append(isl)
    junk = [f for isl in islands if len(isl) < a.min_island for f in isl]
    report["islands"] = len(islands)
    report["junk_islands_removed"] = sum(1 for isl in islands if len(isl) < a.min_island)
    if junk:
        bmesh.ops.delete(bm, geom=junk, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if a.symmetry != "none":
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.symmetrize(direction="POSITIVE_X" if a.symmetry == "x+" else "NEGATIVE_X", threshold=diag * 0.001)
        bpy.ops.mesh.remove_doubles(threshold=diag * a.merge)
        bpy.ops.object.mode_set(mode="OBJECT")

    now = tri_count(obj.data)
    if now > a.tris:
        mod = obj.modifiers.new("dec", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = a.tris / now
        mod.use_collapse_triangulate = True
        if a.symmetry != "none":
            mod.use_symmetry = True
            mod.symmetry_axis = "X"
        bpy.ops.object.modifier_apply(modifier=mod.name)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=diag * 0.0002)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    me = obj.data

    cols = []
    for p in me.polygons:
        vs = [me.vertices[i].co for i in p.vertices]
        c = p.center
        pts = [c] + [c.lerp(v, 0.6) for v in vs]
        s = np.array([sample(q) for q in pts], dtype=np.float64)
        cols.append(np.median(s, axis=0))
    cols = np.array(cols)
    pal, lab = kmeans(cols, a.colors)

    nbr = [set() for _ in me.polygons]
    edge_faces = {}
    for p in me.polygons:
        for ek in p.edge_keys:
            edge_faces.setdefault(ek, []).append(p.index)
    for fs in edge_faces.values():
        for i in fs:
            nbr[i].update(j for j in fs if j != i)
    for _ in range(a.despeckle):
        new = lab.copy()
        for i, ns in enumerate(nbr):
            if ns and all(lab[j] != lab[i] for j in ns):
                new[i] = np.bincount([lab[j] for j in ns]).argmax()
        lab = new

    if a.symmetry != "none":
        kd = kdtree.KDTree(len(me.polygons))
        for p in me.polygons:
            kd.insert(p.center, p.index)
        kd.balance()
        keep_pos = a.symmetry == "x+"
        for p in me.polygons:
            if (p.center.x < 0) == keep_pos:
                m = Vector((-p.center.x, p.center.y, p.center.z))
                _co, j, _d = kd.find(m)
                lab[p.index] = lab[j]

    used = sorted(set(int(v) for v in lab), key=lambda j: -int(np.sum(lab == j)))
    remap = {old: new for new, old in enumerate(used)}
    lab = np.array([remap[int(v)] for v in lab])
    pal = pal[used]
    n = len(pal)
    cell = 8
    img = bpy.data.images.new(f"{a.name}_palette", width=n * cell, height=cell, alpha=False)
    px = np.zeros((cell, n * cell, 4), dtype=np.float32)
    for j, c in enumerate(pal):
        px[:, j * cell:(j + 1) * cell, :3] = c
        px[:, j * cell:(j + 1) * cell, 3] = 1
    img.pixels.foreach_set(px.ravel())
    img.update()
    pal_png = out / f"{a.name}_palette.png"
    img.filepath_raw = str(pal_png)
    img.file_format = "PNG"
    img.save()

    for uvl in list(me.uv_layers):
        me.uv_layers.remove(uvl)
    uvl = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        u = (lab[p.index] + 0.5) / n
        for li in p.loop_indices:
            uvl.data[li].uv = (u, 0.5)
    for nm in [ca.name for ca in me.color_attributes]:
        me.color_attributes.remove(me.color_attributes[nm])

    mat = bpy.data.materials.new(f"{a.name}_mat")
    mat.use_nodes = True
    bsdf = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.8
    me.materials.clear()
    me.materials.append(mat)
    for p in me.polygons:
        p.material_index = 0

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(a.smooth_angle))
    obj.name = me.name = a.name

    if a.render:
        render(obj, out / "after.png", a.render, dims)
    bpy.data.objects.remove(src, do_unlink=True)

    glb = out / f"{a.name}.glb"
    fbx = out / f"{a.name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(glb), use_selection=True, export_format="GLB")
    bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True, mesh_smooth_type="OFF",
                             path_mode="COPY", embed_textures=True, add_leaf_bones=False)
    report.update({
        "tris_out": tri_count(me), "verts_out": len(me.vertices), "colours": n,
        "palette": ["#%02x%02x%02x" % tuple(int(round(v * 255)) for v in c) for c in pal],
        "share": [round(float(np.mean(lab == j)), 3) for j in range(n)],
        "symmetry": a.symmetry, "size": [round(float(v), 3) for v in dims],
        "glb": str(glb), "fbx": str(fbx), "palette_png": str(pal_png),
        "before": str(out / "before.png") if a.render else None,
        "after": str(out / "after.png") if a.render else None,
    })
    print("MESH_CLEAN_JSON " + json.dumps(report))


if __name__ == "__main__":
    main()
