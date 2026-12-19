"""Blender side of mesh-reshape: scale parts of a mesh with a soft edge, then optionally lower the triangle
count for bigger flat facets. Run through mesh_reshape.py."""
import bpy  # noqa: F401  (must load before numpy in Blender's bundled Python)
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_clean_bpy import import_mesh  # noqa: E402


def reshape(me, regions):
    co = np.array([v.co[:] for v in me.vertices])
    mn, mx = co.min(0), co.max(0)
    size = mx - mn
    f = (co - mn) / size
    moved = {}
    for r in regions:
        c, h = np.array(r["center"], float), np.array(r["half"], float)
        s = np.array(r.get("scale", [1, 1, 1]), float)
        core = float(r.get("core", 0.5))
        d = np.sqrt((((f - c) / h) ** 2).sum(1))
        t = np.clip((1 - d) / max(1 - core, 1e-6), 0, 1)
        w = t * t * (3 - 2 * t)
        pivot = mn + c * size
        if "pivot" in r:
            pivot = mn + np.array(r["pivot"], float) * size
        co = co + w[:, None] * (co - pivot) * (s - 1)
        moved[r.get("name", f"region{len(moved)}")] = int((w > 0).sum())
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    return moved


def lower_and_rebake(src, tris, symmetric, size, tex_path, report):
    """Fewer, bigger facets without losing painted detail: decimate a copy, give it fresh UVs and bake the
    original's colour onto it (decimating a textured mesh directly tears its UV seams)."""
    import bmesh
    dst = src.copy()
    dst.data = src.data.copy()
    bpy.context.collection.objects.link(dst)
    bm = bmesh.new()
    bm.from_mesh(dst.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5 * max(src.dimensions))
    bm.to_mesh(dst.data)
    bm.free()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = dst
    dst.select_set(True)
    mod = dst.modifiers.new("decimate", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = tris / tri_count(dst.data)
    mod.use_symmetry = symmetric
    mod.symmetry_axis = "X"
    bpy.ops.object.modifier_apply(modifier=mod.name)
    while dst.data.uv_layers:
        dst.data.uv_layers.remove(dst.data.uv_layers[0])
    dst.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new("baked", size, size)
    mat = bpy.data.materials.new("Baked")
    mat.use_nodes = True
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.nodes.active = tex
    dst.data.materials.clear()
    dst.data.materials.append(mat)
    for slot in src.material_slots:
        snt = slot.material.node_tree
        b = next(n for n in snt.nodes if n.type == "BSDF_PRINCIPLED")
        link = next((l for l in snt.links if l.to_socket == b.inputs["Base Color"]), None)
        out = next(n for n in snt.nodes if n.type == "OUTPUT_MATERIAL")
        emit = snt.nodes.new("ShaderNodeEmission")
        if link:
            snt.links.new(link.from_socket, emit.inputs["Color"])
        else:
            emit.inputs["Color"].default_value = b.inputs["Base Color"].default_value
        snt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 4
    sc.render.bake.use_selected_to_active = True
    sc.render.bake.cage_extrusion = 0.02 * max(src.dimensions)
    sc.render.bake.margin = 6
    bpy.ops.object.select_all(action="DESELECT")
    src.select_set(True)
    dst.select_set(True)
    bpy.context.view_layer.objects.active = dst
    bpy.ops.object.bake(type="EMIT")
    img.filepath_raw = str(tex_path)
    img.file_format = "PNG"
    img.save()
    img.pack()
    bpy.data.objects.remove(src, do_unlink=True)
    report["texture_png"] = str(tex_path)
    return dst


def tri_count(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    src, spec_p, out_dir, name = Path(argv[0]), Path(argv[1]), Path(argv[2]), argv[3]
    spec = json.loads(spec_p.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    obj = import_mesh(src)
    me = obj.data
    report = {"mesh": str(src), "tris_in": tri_count(me)}
    report["vertices_moved"] = reshape(me, spec.get("regions", []))
    tris = int(spec.get("tris", 0))
    if tris and tri_count(me) > tris:
        obj = lower_and_rebake(obj, tris, bool(spec.get("symmetric", True)), int(spec.get("texture_size", 1024)),
                               out_dir / f"{name}_texture.png", report)
        me = obj.data
    for p in me.polygons:
        p.use_smooth = False
    report["tris_out"] = tri_count(me)
    glb = out_dir / f"{name}.glb"
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(glb), use_selection=True, export_format="GLB")
    report["glb"] = str(glb)
    print("MESH_RESHAPE_JSON " + json.dumps(report))


if __name__ == "__main__":
    main()
