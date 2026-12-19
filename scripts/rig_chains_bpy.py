"""Runs inside Blender / bpy for rig_chains.py; prints one line `RIG_CHAINS_JSON {...}`.

Adds bone chains (tails, tentacles, ears, wings, hair) to a rigged FBX/GLB from rig-mesh, or to a plain mesh
(a Root bone is created), re-skins with automatic weights, keys a looping follow-through sway on every chain
and exports a Roblox FBX with the same settings as rig-mesh.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy  # must come first: the bpy wheel only exposes bmesh and mathutils after it loads
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_clean_bpy import render


def load(path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext = path.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path), automatic_bone_orientation=False)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        raise SystemExit(f"unsupported mesh type: {ext}")
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    if not meshes:
        raise SystemExit("no mesh objects in file")
    return meshes, (arms[0] if arms else None)


def world_bbox(meshes):
    pts = [m.matrix_world @ Vector(c) for m in meshes for c in m.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def frac_to_world(f, mn, mx):
    return Vector((mn.x + f[0] * (mx.x - mn.x), mn.y + f[1] * (mx.y - mn.y), mn.z + f[2] * (mx.z - mn.z)))


def chain_copies(spec, mn, mx):
    """Yield (suffix, start, end) for each copy: fan around the start point, optional mirror across X."""
    a, b = frac_to_world(spec["from"], mn, mx), frac_to_world(spec["to"], mn, mx)
    fan = int(spec.get("fan", 1))
    spread = math.radians(float(spec.get("spread", 0)))
    axis = {"x": "X", "y": "Y", "z": "Z"}[spec.get("fan_axis", "y")]
    copies = []
    for j in range(fan):
        ang = 0.0 if fan == 1 else -spread / 2 + spread * j / (fan - 1)
        rot = Matrix.Rotation(ang, 3, axis)
        copies.append((f"{j + 1}" if fan > 1 else "", a, a + rot @ (b - a)))
    if spec.get("mirror"):
        out = []
        for suf, s, e in copies:
            out.append((f"{suf}_L", s, e))
            out.append((f"{suf}_R", Vector((-s.x, s.y, s.z)), Vector((-e.x, e.y, e.z))))
        copies = out
    return copies


def geometry_check(meshes, chains_spec, mn, mx):
    """Each chain copy must run along real geometry: a tail chain where the model has no tail is refused."""
    verts, polys = [], []
    for m in meshes:
        base = len(verts)
        verts += [m.matrix_world @ v.co for v in m.data.vertices]
        polys += [[base + i for i in p.vertices] for p in m.data.polygons]
    bvh = BVHTree.FromPolygons(verts, polys)
    diag = (mx - mn).length
    results = []
    for c in chains_spec:
        reach = float(c.get("radius", 0.06)) * diag
        for suf, s, e in chain_copies(c, mn, mx):
            pts = [s.lerp(e, k / 8) for k in range(9)]
            hits = [bvh.find_nearest(p)[0] for p in pts]
            near = sum(1 for p, h in zip(pts, hits) if h is not None and (h - p).length <= reach)
            results.append({"chain": f"{c['name']}{suf}", "covered": round(near / len(pts), 2)})
    return results


def relink_textures(src: Path, texture):
    """rig-mesh's UniRig FBX can reference its palette image with an empty path: point every image that
    loaded no pixels at --texture, or at a PNG of the same name next to the input or in a sibling folder."""
    out = []
    for im in bpy.data.images:
        if im.size[0] > 0:
            continue
        if texture:
            found = [texture] if texture.is_file() else []
        elif (src.parent / f"{im.name}.png").is_file():
            found = [src.parent / f"{im.name}.png"]
        else:
            found = sorted((p / f"{im.name}.png" for p in src.parent.parent.iterdir()
                            if p.is_dir() and (p / f"{im.name}.png").is_file()), key=lambda f: -f.stat().st_mtime)
        f = found[0] if found else None
        if f:
            im.filepath = str(f)
            im.reload()
            out.append({"image": im.name, "file": str(f), "other_candidates": [str(c) for c in found[1:]]})
        else:
            out.append({"image": im.name, "file": None})
    return out


def rest_turn(arm, meshes, chains):
    """Swing whole chains about their start before animating ("rest_turn": {"toward": [x, y, z], "deg": d}),
    then keep that as the new rest shape: fans a stack of tails that overlap in one view without remodelling.
    The _R copy of a mirrored chain turns toward the mirrored direction."""
    todo = [ch for ch in chains if ch["spec"].get("rest_turn")]
    if not todo:
        return []
    stash = arm.animation_data.action if arm.animation_data else None
    if stash:
        arm.animation_data.action = None
    mw = arm.matrix_world
    done = []
    for ch in todo:
        rt = ch["spec"]["rest_turn"]
        root = arm.data.bones[ch["bones"][0]]
        tip = arm.data.bones[ch["bones"][-1]]
        d = (mw @ tip.tail_local) - (mw @ root.head_local)
        want = Vector(rt["toward"])
        if ch["bones"][0].rsplit("_", 1)[0].endswith("_R"):
            want.x = -want.x
        axis = d.cross(want)
        if axis.length < 1e-9:
            continue
        q = Quaternion(axis.normalized(), math.radians(float(rt["deg"])))
        m3 = (mw @ root.matrix_local).to_3x3().normalized()
        pb = arm.pose.bones[root.name]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (m3.inverted() @ q.to_matrix() @ m3).to_quaternion()
        done.append(root.name.rsplit("_", 1)[0])
    bpy.context.view_layer.update()
    for m in meshes:
        mods = [md for md in m.modifiers if md.type == "ARMATURE"]
        bpy.ops.object.select_all(action="DESELECT")
        m.select_set(True)
        bpy.context.view_layer.objects.active = m
        for md in mods:
            bpy.ops.object.modifier_apply(modifier=md.name)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    for m in meshes:
        m.modifiers.new("Armature", "ARMATURE").object = arm
    if stash:
        arm.animation_data.action = stash
    return done


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    src, spec_path, out_dir, name, render_px = Path(argv[0]), Path(argv[1]), Path(argv[2]), argv[3], int(argv[4])
    force = "--force" in argv[5:]
    texture = Path(argv[argv.index("--texture") + 1]) if "--texture" in argv[5:] else None
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    meshes, arm = load(src)
    relinked = relink_textures(src, texture)
    mn, mx = world_bbox(meshes)
    coverage = geometry_check(meshes, spec["chains"], mn, mx)
    missing = [c for c in coverage if c["covered"] < 0.7]
    if missing and not force:
        print("RIG_CHAINS_JSON " + json.dumps({"refused": True, "coverage": coverage, "missing": missing}))
        return
    scene = bpy.context.scene
    scene.render.fps = int(spec.get("fps", 30))
    created_root = False
    if arm is None:
        arm_data = bpy.data.armatures.new(f"{name}_Armature")
        arm = bpy.data.objects.new(f"{name}_Armature", arm_data)
        scene.collection.objects.link(arm)
        created_root = True
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    inv = arm.matrix_world.inverted()
    removed = []
    for nm in spec.get("remove_bones", []):
        b = eb.get(nm)
        if b is None:
            continue
        for d in [b] + list(b.children_recursive):
            removed.append(d.name)
        for d in reversed([b] + list(b.children_recursive)):
            eb.remove(d)
    if created_root:
        r = eb.new("Root")
        r.head = inv @ Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
        r.tail = inv @ Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z + (mx.z - mn.z) * 0.35))
    chains = []
    for c in spec["chains"]:
        segs = int(c.get("segments", 4))
        parent = eb.get(c.get("parent", "")) or eb.get("Root") or next(iter(eb), None)
        for suf, s, e in chain_copies(c, mn, mx):
            prev, names = parent, []
            for i in range(segs):
                bn = eb.new(f"{c['name']}{suf}_{i + 1}")
                bn.head = inv @ s.lerp(e, i / segs)
                bn.tail = inv @ s.lerp(e, (i + 1) / segs)
                bn.parent = prev
                bn.use_connect = i > 0
                prev = bn
                names.append(bn.name)
            chains.append({"spec": c, "bones": names})
    diag = (mx - mn).length
    reach = {bn: float(ch["spec"].get("radius", 0.06)) * diag for ch in chains for bn in ch["bones"]}
    chain_of = {bn: ci for ci, ch in enumerate(chains) for bn in ch["bones"]}
    bpy.ops.object.mode_set(mode="OBJECT")

    total = sum(len(m.data.vertices) for m in meshes)
    skinned = sum(1 for m in meshes for v in m.data.vertices if any(g.weight > 0.01 for g in v.groups))
    keep = not created_root and skinned >= 0.9 * total
    if not keep:
        for m in meshes:
            for mod in [md for md in m.modifiers if md.type == "ARMATURE"]:
                m.modifiers.remove(mod)
            m.vertex_groups.clear()
            m.parent = None
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    weighted = sum(1 for m in meshes for v in m.data.vertices if any(g.weight > 0.01 for g in v.groups))
    segs = [(bn.name, arm.matrix_world @ bn.head_local, arm.matrix_world @ bn.tail_local) for bn in arm.data.bones]

    def bone_dists(p):
        out = []
        for nm, h, t in segs:
            ht = t - h
            u = max(0.0, min(1.0, (p - h).dot(ht) / max(ht.length_squared, 1e-12)))
            d = (p - (h + ht * u)).length
            if nm in reach and d > reach[nm]:
                continue
            out.append((d, nm))
        out.sort()
        # a vertex follows one chain only: blending two neighbouring tails tears both
        own = next((chain_of[nm] for _d, nm in out if nm in chain_of), None)
        out = [(d, nm) for d, nm in out if chain_of.get(nm, own) == own]
        return out[:3] or [(1.0, segs[0][0])]

    blend_all = not keep and weighted < 0.5 * total
    chain_bones = [(nm, h, t) for nm, h, t in segs if nm in reach]

    def near_chain(p):
        for nm, h, t in chain_bones:
            ht = t - h
            u = max(0.0, min(1.0, (p - h).dot(ht) / max(ht.length_squared, 1e-12)))
            if (p - (h + ht * u)).length <= reach[nm]:
                return True
        return False

    filled = 0
    for m in meshes:
        if blend_all:
            m.vertex_groups.clear()
        gone = {g.index for g in m.vertex_groups if g.name in removed}
        groups = {g.name: g for g in m.vertex_groups}
        for v in m.data.vertices:
            redo = keep and (near_chain(m.matrix_world @ v.co) or any(g.group in gone and g.weight > 0.01 for g in v.groups))
            if redo:
                for g in list(v.groups):
                    m.vertex_groups[g.group].remove([v.index])
            if blend_all or redo or not any(g.weight > 0.01 for g in v.groups):
                near = bone_dists(m.matrix_world @ v.co)
                ws = [(1.0 / max(d, 1e-4) ** 4, nm) for d, nm in near]
                tot = sum(w for w, _ in ws)
                for w, nm in ws:
                    if w / tot < 0.02:
                        continue
                    vg = groups.get(nm) or m.vertex_groups.new(name=nm)
                    groups[nm] = vg
                    vg.add([v.index], w / tot, "REPLACE")
                filled += 1
        for g in [g for g in m.vertex_groups if g.name in removed]:
            m.vertex_groups.remove(g)

    turned = rest_turn(arm, meshes, chains)

    if arm.animation_data is None:
        arm.animation_data_create()
    act = arm.animation_data.action
    if act is None:
        act = bpy.data.actions.new(f"{name}_Sway")
        arm.animation_data.action = act
        f0, f1 = 1, int(round(float(spec.get("loop", 2.0)) * scene.render.fps)) + 1
    else:
        f0, f1 = (int(v) for v in act.frame_range)
    length = max(f1 - f0, 2)
    step = int(spec.get("key_step", 2))
    for ci, ch in enumerate(chains):
        c = ch["spec"]
        amp = math.radians(float(c.get("amp", 15)))
        cycles = max(1, round(length / (float(c.get("period", 1.0)) * scene.render.fps)))
        lag = float(c.get("phase", 0.6))
        axis = {"x": 0, "y": 1, "z": 2}[c.get("axis", "x")]
        offset = ci * float(c.get("copy_offset", 0.45))
        for i, bn in enumerate(ch["bones"]):
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "XYZ"
            grow = 1.0 + 0.2 * i
            for f in range(f0, f1 + 1, step):
                t = (f - f0) / length
                rot = [0.0, 0.0, 0.0]
                rot[axis] = amp * grow * math.sin(2 * math.pi * cycles * t - i * lag - offset)
                pb.rotation_euler = rot
                pb.keyframe_insert("rotation_euler", frame=f)
    scene.frame_start, scene.frame_end = f0, f1

    out_dir.mkdir(parents=True, exist_ok=True)
    stills = []
    if render_px:
        mn2, mx2 = world_bbox(meshes)
        dims = mx2 - mn2
        for m in meshes:
            m.location -= Vector(((mn2.x + mx2.x) / 2, (mn2.y + mx2.y) / 2, mn2.z))
        arm.location -= Vector(((mn2.x + mx2.x) / 2, (mn2.y + mx2.y) / 2, mn2.z))
        for k, f in enumerate((f0, f0 + length // 4, f0 + length // 2)):
            scene.frame_set(f)
            p = out_dir / f"_still_{k}.png"
            render(meshes[0], p, render_px, dims)
            stills.append(str(p))
        for m in meshes:
            m.location += Vector(((mn2.x + mx2.x) / 2, (mn2.y + mx2.y) / 2, mn2.z))
        arm.location += Vector(((mn2.x + mx2.x) / 2, (mn2.y + mx2.y) / 2, mn2.z))
        scene.frame_set(f0)

    fbx = out_dir / f"{name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(fbx), use_selection=True, global_scale=0.01, apply_unit_scale=True,
        axis_forward="-Z", axis_up="Y", object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=True,
        mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=True, bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False, bake_anim_step=1.0,
        path_mode="COPY", embed_textures=True)
    print("RIG_CHAINS_JSON " + json.dumps({
        "fbx": str(fbx), "bones_total": len(arm.data.bones), "chain_bones": sum(len(c["bones"]) for c in chains),
        "chains": [c["bones"][0].rsplit("_", 1)[0] for c in chains], "created_root": created_root,
        "kept_existing_weights": keep, "rest_turned": turned, "relinked_textures": relinked, "removed_bones": len(removed),
        "heat_weighted_share": round(weighted / max(total, 1), 3), "distance_weighted_vertices": filled,
        "frames": [f0, f1], "fps": scene.render.fps, "stills": stills, "coverage": coverage,
        "forced_missing": missing if force else []}))


main()
