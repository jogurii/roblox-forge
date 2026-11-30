#!/usr/bin/env python3
"""
blender_rig_forge.py — Zero-Credit Blender Auto-Rig, Keyframe Animation & 3D Studio Icon Script Generator.
Part of RobloxForge (local zero-credit toolkit).

Generates self-contained Blender Python (`bpy`) scripts that execute directly inside:
  - `blender-mcp` (`execute_blender_code`)
  - OR headless Blender CLI (`blender --background --python <script.py>`)

Features:
  1. 3 Roblox-calibrated Armature Templates (Z-up in Blender -> exported with axis_forward='-Z',
     axis_up='Y', global_scale=0.01 for exact 1:1 Roblox Stud scale!):
       - `biped_r15`  : Exact 15-bone Roblox R15 bone names & hierarchy
       - `quadruped`  : 19-bone creature rig (Root -> Pelvis/Spine/Chest/Neck/Head/Tail + 4 legs)
       - `boss_titan` : Heavy gladiator boss rig with dedicated `WeaponBone` on RightHand
  2. 6 Smooth 60fps Procedural Keyframe Animation Presets:
       `idle`, `walk`, `run`, `attack_slam`, `throw_pitch`, `victory_bounce`
  3. Automatic mesh skinning (`ARMATURE_AUTO` with envelope fallback) + Roblox-safe FBX export.
  4. Transparent 3-point studio lighting 3D Icon / Thumbnail renderer (`render_icon`).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

RIG_PRESETS = ("biped_r15", "quadruped", "boss_titan")
ANIM_PRESETS = ("idle", "walk", "run", "attack_slam", "throw_pitch", "victory_bounce")


def generate_rig_and_anim_script(
    asset_name: str,
    rig_type: str = "biped_r15",
    anim_preset: str = "idle",
    export_dir: str = "./assets/rigs",
    build_proxy_mesh: bool = False,
    render_icon_path: str | None = None,
    height_studs: float = 5.5,
    input_mesh_path: str | None = None,
    max_tris: int = 8000,
) -> str:
    """Return an executable Blender Python script that imports (optional) mesh, optimizes tris/normals, rigs, animates, and exports a Roblox-ready FBX."""
    if rig_type not in RIG_PRESETS:
        raise ValueError(f"Unknown rig_type {rig_type!r}. Choose from {RIG_PRESETS}")
    if anim_preset not in ANIM_PRESETS:
        raise ValueError(f"Unknown anim_preset {anim_preset!r}. Choose from {ANIM_PRESETS}")

    export_fbx = str((Path(export_dir).resolve() / f"{asset_name}_{rig_type}_{anim_preset}.fbx"))
    icon_code_path = repr(str(Path(render_icon_path).resolve())) if render_icon_path else "None"
    in_mesh_code = repr(str(Path(input_mesh_path).resolve())) if input_mesh_path else "None"

    return f'''import bpy, bmesh, math, os
from mathutils import Vector

ASSET_NAME = {asset_name!r}
RIG_TYPE = {rig_type!r}
ANIM_PRESET = {anim_preset!r}
EXPORT_FBX = {export_fbx!r}
RENDER_ICON_PATH = {icon_code_path}
INPUT_MESH_PATH = {in_mesh_code}
BUILD_PROXY = {bool(build_proxy_mesh)!r}
TARGET_HEIGHT = {float(height_studs):.3f}
MAX_TRIS = {int(max_tris)}

os.makedirs(os.path.dirname(EXPORT_FBX), exist_ok=True)

if INPUT_MESH_PATH and os.path.isfile(INPUT_MESH_PATH):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    ext = os.path.splitext(INPUT_MESH_PATH)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=INPUT_MESH_PATH)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=INPUT_MESH_PATH)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=INPUT_MESH_PATH)
    # Normalize imported mesh scale, floor alignment (Z-up), outward normals & Roblox poly budget!
    imported = [o for o in bpy.data.objects if o.type == 'MESH']
    if imported:
        lo_z = min((o.matrix_world @ Vector(c)).z for o in imported for c in o.bound_box)
        hi_z = max((o.matrix_world @ Vector(c)).z for o in imported for c in o.bound_box)
        cur_h = max(0.01, hi_z - lo_z)
        sc = TARGET_HEIGHT / cur_h
        for o in imported:
            o.scale = (o.scale.x * sc, o.scale.y * sc, o.scale.z * sc)
        bpy.context.view_layer.update()
        lo_z2 = min((o.matrix_world @ Vector(c)).z for o in imported for c in o.bound_box)
        for o in imported:
            o.location.z -= lo_z2
        bpy.ops.object.select_all(action='DESELECT')
        for o in imported:
            o.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        total_tris = sum(max(0, len(p.vertices) - 2) for o in imported for p in o.data.polygons)
        if MAX_TRIS > 0 and total_tris > MAX_TRIS:
            ratio = max(0.05, min(1.0, MAX_TRIS / float(total_tris)))
            for o in imported:
                mod = o.modifiers.new(name="_RobloxDecimate", type='DECIMATE')
                mod.ratio = ratio
                bpy.context.view_layer.objects.active = o
                bpy.ops.object.modifier_apply(modifier=mod.name)
        for o in imported:
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.mesh.normals_make_consistent(inside=False)
            bpy.ops.object.mode_set(mode='OBJECT')

# 1. Inspect existing mesh objects in scene (or build a clean voxel proxy if requested / empty)
scene_meshes = [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith('_Studio')]

if BUILD_PROXY or not scene_meshes:
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    # Build crisp beveled character blockout matching target height (Z-up, facing -Y)
    def _box(name, loc, dim, rgba):
        mesh = bpy.data.meshes.new(name + "_M")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=dim, verts=bm.verts)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(dim) * 0.12, segments=1, affect='EDGES')
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        obj.location = loc
        mat = bpy.data.materials.new(name + "_Mat")
        mat.use_nodes = True
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgba
        obj.data.materials.append(mat)
        bpy.context.collection.objects.link(obj)
        return obj

    s = TARGET_HEIGHT / 5.5
    if RIG_TYPE == "quadruped":
        parts = [
            _box("Body", (0, 0, 2.2*s), (1.8*s, 3.2*s, 1.4*s), (0.88, 0.54, 0.22, 1)),
            _box("Head", (0, -2.1*s, 3.0*s), (1.4*s, 1.4*s, 1.3*s), (0.94, 0.62, 0.26, 1)),
            _box("Tail", (0, 2.0*s, 2.4*s), (0.5*s, 1.3*s, 0.5*s), (0.72, 0.38, 0.16, 1)),
            _box("LegFL", (-0.65*s, -1.1*s, 0.9*s), (0.55*s, 0.55*s, 1.8*s), (0.65, 0.36, 0.14, 1)),
            _box("LegFR", ( 0.65*s, -1.1*s, 0.9*s), (0.55*s, 0.55*s, 1.8*s), (0.65, 0.36, 0.14, 1)),
            _box("LegBL", (-0.65*s,  1.1*s, 0.9*s), (0.55*s, 0.55*s, 1.8*s), (0.65, 0.36, 0.14, 1)),
            _box("LegBR", ( 0.65*s,  1.1*s, 0.9*s), (0.55*s, 0.55*s, 1.8*s), (0.65, 0.36, 0.14, 1)),
        ]
    else:
        parts = [
            _box("Torso", (0, 0, 3.0*s), (2.0*s, 1.0*s, 2.0*s), (0.24, 0.58, 0.92, 1)),
            _box("Head",  (0, 0, 4.7*s), (1.3*s, 1.3*s, 1.3*s), (0.96, 0.80, 0.62, 1)),
            _box("ArmL",  (-1.55*s, 0, 3.0*s), (0.85*s, 0.85*s, 2.0*s), (0.92, 0.36, 0.32, 1)),
            _box("ArmR",  ( 1.55*s, 0, 3.0*s), (0.85*s, 0.85*s, 2.0*s), (0.92, 0.36, 0.32, 1)),
            _box("LegL",  (-0.55*s, 0, 1.0*s), (0.85*s, 0.85*s, 2.0*s), (0.22, 0.28, 0.42, 1)),
            _box("LegR",  ( 0.55*s, 0, 1.0*s), (0.85*s, 0.85*s, 2.0*s), (0.22, 0.28, 0.42, 1)),
        ]
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = ASSET_NAME + "_Mesh"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    scene_meshes = [joined]

# Compute combined mesh bounds so armature auto-fits ANY user-sculpted mesh!
min_co = Vector((1e9, 1e9, 1e9))
max_co = Vector((-1e9, -1e9, -1e9))
for m in scene_meshes:
    for corner in m.bound_box:
        wc = m.matrix_world @ Vector(corner)
        min_co.x = min(min_co.x, wc.x); max_co.x = max(max_co.x, wc.x)
        min_co.y = min(min_co.y, wc.y); max_co.y = max(max_co.y, wc.y)
        min_co.z = min(min_co.z, wc.z); max_co.z = max(max_co.z, wc.z)

cx = (min_co.x + max_co.x) * 0.5
cy = (min_co.y + max_co.y) * 0.5
z0 = min_co.z
H = max(0.5, max_co.z - min_co.z)
W = max(0.5, max_co.x - min_co.x)
D = max(0.5, max_co.y - min_co.y)

# Remove old armature if re-running
for o in list(bpy.data.objects):
    if o.type == 'ARMATURE':
        bpy.data.objects.remove(o, do_unlink=True)

# 2. Build Roblox-compatible Armature
arm_data = bpy.data.armatures.new(ASSET_NAME + "_Armature")
arm_obj = bpy.data.objects.new(ASSET_NAME + "_Rig", arm_data)
bpy.context.collection.objects.link(arm_obj)
bpy.context.view_layer.objects.active = arm_obj
bpy.ops.object.mode_set(mode='EDIT')

eb = arm_data.edit_bones
def add_bone(name, head, tail, parent_name=None, connect=False):
    b = eb.new(name)
    b.head = Vector(head)
    b.tail = Vector(tail)
    if (b.tail - b.head).length < 0.01:
        b.tail = b.head + Vector((0, 0, 0.2))
    if parent_name and parent_name in eb:
        b.parent = eb[parent_name]
        b.use_connect = connect
    return b

if RIG_TYPE == "quadruped":
    hip_z = z0 + H * 0.56
    add_bone("Root",      (cx, cy, z0),              (cx, cy, hip_z))
    add_bone("Pelvis",    (cx, cy + D*0.22, hip_z),  (cx, cy + D*0.02, hip_z + H*0.03), "Root")
    add_bone("Spine",     (cx, cy + D*0.02, hip_z + H*0.03), (cx, cy - D*0.18, hip_z + H*0.06), "Pelvis", True)
    add_bone("Chest",     (cx, cy - D*0.18, hip_z + H*0.06), (cx, cy - D*0.32, hip_z + H*0.12), "Spine", True)
    add_bone("Neck",      (cx, cy - D*0.32, hip_z + H*0.12), (cx, cy - D*0.42, z0 + H*0.82), "Chest", True)
    add_bone("Head",      (cx, cy - D*0.42, z0 + H*0.82),    (cx, cy - D*0.54, z0 + H*0.95), "Neck", True)
    add_bone("Tail1",     (cx, cy + D*0.26, hip_z + H*0.02), (cx, cy + D*0.44, hip_z + H*0.06), "Pelvis")
    add_bone("Tail2",     (cx, cy + D*0.44, hip_z + H*0.06), (cx, cy + D*0.58, hip_z + H*0.10), "Tail1", True)
    for tag, sx, sy, par in [
        ("FL", -W*0.32, -D*0.26, "Chest"), ("FR", W*0.32, -D*0.26, "Chest"),
        ("BL", -W*0.32,  D*0.24, "Pelvis"), ("BR", W*0.32,  D*0.24, "Pelvis"),
    ]:
        add_bone(tag + "_Upper", (cx+sx, cy+sy, hip_z),       (cx+sx, cy+sy, z0 + H*0.28), par)
        add_bone(tag + "_Lower", (cx+sx, cy+sy, z0 + H*0.28), (cx+sx, cy+sy, z0 + H*0.06), tag + "_Upper", True)
        add_bone(tag + "_Paw",   (cx+sx, cy+sy, z0 + H*0.06), (cx+sx, cy+sy - D*0.08, z0), tag + "_Lower", True)
else:
    # Exact Roblox R15 Bone Hierarchy (+ WeaponBone for boss_titan)
    pelvis_z = z0 + H * 0.40
    chest_z  = z0 + H * 0.72
    sh_x     = W * 0.34
    hip_x    = W * 0.16
    add_bone("HumanoidRootPart", (cx, cy, z0),             (cx, cy, pelvis_z))
    add_bone("LowerTorso",       (cx, cy, pelvis_z),       (cx, cy, z0 + H*0.52), "HumanoidRootPart")
    add_bone("UpperTorso",       (cx, cy, z0 + H*0.52),    (cx, cy, chest_z),     "LowerTorso", True)
    add_bone("Head",             (cx, cy, chest_z),        (cx, cy, z0 + H*0.98), "UpperTorso", True)
    for side, sgn in (("Left", -1.0), ("Right", 1.0)):
        add_bone(f"{{side}}UpperArm", (cx + sgn*sh_x, cy, chest_z - H*0.04), (cx + sgn*sh_x, cy, z0 + H*0.52), "UpperTorso")
        add_bone(f"{{side}}LowerArm", (cx + sgn*sh_x, cy, z0 + H*0.52),      (cx + sgn*sh_x, cy, z0 + H*0.38), f"{{side}}UpperArm", True)
        add_bone(f"{{side}}Hand",     (cx + sgn*sh_x, cy, z0 + H*0.38),      (cx + sgn*sh_x, cy, z0 + H*0.32), f"{{side}}LowerArm", True)
        add_bone(f"{{side}}UpperLeg", (cx + sgn*hip_x, cy, pelvis_z),        (cx + sgn*hip_x, cy, z0 + H*0.21), "LowerTorso")
        add_bone(f"{{side}}LowerLeg", (cx + sgn*hip_x, cy, z0 + H*0.21),     (cx + sgn*hip_x, cy, z0 + H*0.06), f"{{side}}UpperLeg", True)
        add_bone(f"{{side}}Foot",     (cx + sgn*hip_x, cy, z0 + H*0.06),     (cx + sgn*hip_x, cy - D*0.18, z0), f"{{side}}LowerLeg", True)
    if RIG_TYPE == "boss_titan":
        add_bone("WeaponBone", (cx + sh_x, cy - D*0.10, z0 + H*0.35), (cx + sh_x, cy - D*0.55, z0 + H*0.55), "RightHand")

bpy.ops.object.mode_set(mode='OBJECT')

# 3. Skin all scene meshes to the Armature (Automatic Weights w/ Envelope fallback)
bpy.ops.object.select_all(action='DESELECT')
for m in scene_meshes:
    m.select_set(True)
arm_obj.select_set(True)
bpy.context.view_layer.objects.active = arm_obj
try:
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
except Exception:
    bpy.ops.object.parent_set(type='ARMATURE_ENVELOPE')

# 4. Author Smooth 60 FPS Procedural Keyframe Animation
scene = bpy.context.scene
scene.render.fps = 60
bpy.ops.object.mode_set(mode='POSE')
pb = arm_obj.pose.bones
for b in pb:
    b.rotation_mode = 'XYZ'

def kf_rot(bone_name, frame, rx_deg, ry_deg, rz_deg):
    b = pb.get(bone_name)
    if not b: return
    b.rotation_euler = (math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg))
    b.keyframe_insert(data_path="rotation_euler", frame=frame)

def kf_loc(bone_name, frame, lx, ly, lz):
    b = pb.get(bone_name)
    if not b: return
    b.location = (lx, ly, lz)
    b.keyframe_insert(data_path="location", frame=frame)

if ANIM_PRESET == "idle":
    end_f = 60
    for f, b_ang, lift in [(1, 0, 0.0), (30, 5, 0.06*H), (60, 0, 0.0)]:
        kf_rot("UpperTorso", f, b_ang, 0, 0); kf_rot("Chest", f, b_ang, 0, 0)
        kf_loc("LowerTorso", f, 0, 0, lift);  kf_loc("Pelvis", f, 0, 0, lift)
        kf_rot("Head", f, -b_ang*0.6, 0, math.sin(f*0.1)*4)
        kf_rot("LeftUpperArm", f, 4 + b_ang, 0, 8); kf_rot("RightUpperArm", f, 4 + b_ang, 0, -8)
        kf_rot("Tail1", f, 0, 0, 14 if f == 30 else -14)
elif ANIM_PRESET in ("walk", "run"):
    is_run = (ANIM_PRESET == "run")
    end_f = 32 if is_run else 48
    amp = 42 if is_run else 26
    mid = end_f // 2
    q1, q3 = end_f // 4, (end_f * 3) // 4
    for f, sgn in [(1, 0), (q1, 1), (mid, 0), (q3, -1), (end_f, 0)]:
        bob = (0.05*H if is_run else 0.025*H) * abs(sgn)
        kf_loc("LowerTorso", f, 0, 0, bob); kf_loc("Pelvis", f, 0, 0, bob)
        kf_rot("UpperTorso", f, 10 if is_run else 3, 0, sgn * 8)
        kf_rot("LeftUpperLeg", f,  sgn*amp, 0, 0); kf_rot("RightUpperLeg", f, -sgn*amp, 0, 0)
        kf_rot("LeftLowerLeg", f, -max(0, -sgn)*amp*0.8, 0, 0); kf_rot("RightLowerLeg", f, -max(0, sgn)*amp*0.8, 0, 0)
        kf_rot("LeftUpperArm", f, -sgn*amp*0.85, 0, 6); kf_rot("RightUpperArm", f, sgn*amp*0.85, 0, -6)
        # Quadruped diagonal gait
        kf_rot("FL_Upper", f,  sgn*amp, 0, 0); kf_rot("BR_Upper", f,  sgn*amp, 0, 0)
        kf_rot("FR_Upper", f, -sgn*amp, 0, 0); kf_rot("BL_Upper", f, -sgn*amp, 0, 0)
elif ANIM_PRESET == "attack_slam":
    end_f = 42
    for f, torso_x, arm_x, lift in [(1, 0, 0, 0), (14, -22, 145, 0.10*H), (22, 34, -45, -0.06*H), (32, 16, -15, -0.02*H), (42, 0, 0, 0)]:
        kf_loc("LowerTorso", f, 0, 0, lift); kf_loc("Pelvis", f, 0, 0, lift)
        kf_rot("UpperTorso", f, torso_x, 0, 0); kf_rot("Chest", f, torso_x, 0, 0)
        kf_rot("RightUpperArm", f, arm_x, 0, -14); kf_rot("LeftUpperArm", f, arm_x*0.85, 0, 14)
        kf_rot("WeaponBone", f, arm_x*0.25, 0, 0)
elif ANIM_PRESET == "throw_pitch":
    end_f = 40
    for f, waist_z, r_arm_x, r_arm_z in [(1, 0, 0, 0), (16, -34, 148, -22), (24, 38, -58, 12), (40, 0, 0, 0)]:
        kf_rot("UpperTorso", f, 8 if f == 24 else -6, 0, waist_z)
        kf_rot("RightUpperArm", f, r_arm_x, 0, r_arm_z)
        kf_rot("RightLowerArm", f, 36 if f == 16 else 8, 0, 0)
        kf_rot("LeftUpperArm", f, 30 if f == 16 else -25, 0, 18)
else: # victory_bounce
    end_f = 48
    for f, hop, arm_x in [(1, 0, 0), (12, 0.22*H, 155), (24, 0, 40), (36, 0.18*H, 150), (48, 0, 0)]:
        kf_loc("LowerTorso", f, 0, 0, hop); kf_loc("Pelvis", f, 0, 0, hop)
        kf_rot("LeftUpperArm", f, arm_x, 0, 22); kf_rot("RightUpperArm", f, arm_x, 0, -22)
        kf_rot("Head", f, -12 if hop > 0 else 4, 0, 0)

scene.frame_start = 1
scene.frame_end = end_f
if arm_obj.animation_data and arm_obj.animation_data.action:
    act = arm_obj.animation_data.action
    fcurves = []
    if hasattr(act, "fcurves"):
        fcurves = list(act.fcurves)
    elif hasattr(act, "layers"):
        # Blender 5.0+ Layered / Slotted Action API
        for layer in act.layers:
            for strip in getattr(layer, "strips", []):
                for bag in getattr(strip, "channelbags", []):
                    fcurves.extend(getattr(bag, "fcurves", []))
    for fcu in fcurves:
        for kp in fcu.keyframe_points:
            kp.interpolation = 'BEZIER'
            kp.handle_left_type = 'AUTO_CLAMPED'
            kp.handle_right_type = 'AUTO_CLAMPED'

bpy.ops.object.mode_set(mode='OBJECT')

# 5. Export Roblox-Calibrated Rigged FBX (0.01 scale, -Z forward, Y up, baked animation!)
bpy.ops.object.select_all(action='DESELECT')
arm_obj.select_set(True)
for m in scene_meshes:
    m.select_set(True)
bpy.context.view_layer.objects.active = arm_obj

bpy.ops.export_scene.fbx(
    filepath=EXPORT_FBX,
    use_selection=True,
    global_scale=0.01,
    apply_unit_scale=True,
    axis_forward='-Z',
    axis_up='Y',
    object_types={{'ARMATURE', 'MESH'}},
    use_mesh_modifiers=True,
    mesh_smooth_type='FACE',
    add_leaf_bones=False,
    bake_anim=True,
    bake_anim_use_all_bones=True,
    bake_anim_use_nla_strips=False,
    bake_anim_use_all_actions=False,
    bake_anim_step=1.0,
    path_mode='COPY',
    embed_textures=True,
)
print("EXPORTED_RIGGED_FBX:", EXPORT_FBX)

# 6. Optional Transparent 3D Studio Icon Render (Zero-Credit Item/Champion Thumbnail!)
if RENDER_ICON_PATH:
    os.makedirs(os.path.dirname(RENDER_ICON_PATH), exist_ok=True)
    scene.frame_set(1)
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    # Add clean 3-point studio lights + hero camera
    cam_data = bpy.data.cameras.new("_StudioCam")
    cam_data.lens = 45
    cam_obj = bpy.data.objects.new("_StudioCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    dist = max(H, W, D) * 2.15
    cam_pos = Vector((cx + dist * 0.45, cy - dist * 0.92, z0 + H * 0.62))
    target = Vector((cx, cy, z0 + H * 0.50))
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (target - cam_pos).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam_obj

    light_scale = (dist / 8.0) ** 2
    for lname, lpos, energy in [
        ("_StudioKey", (cx + dist, cy - dist, z0 + H * 2.0), 1400 * light_scale),
        ("_StudioFill", (cx - dist, cy - dist * 0.6, z0 + H * 1.2), 750 * light_scale),
        ("_StudioRim", (cx, cy + dist, z0 + H * 1.8), 1100 * light_scale),
    ]:
        ld = bpy.data.lights.new(lname, type='AREA')
        ld.energy = energy
        ld.size = max(H, 2.0) * 1.2
        lo = bpy.data.objects.new(lname, ld)
        lo.location = lpos
        lo.rotation_euler = (target - Vector(lpos)).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(lo)

    scene.render.filepath = RENDER_ICON_PATH
    bpy.ops.render.render(write_still=True)
    print("RENDERED_STUDIO_ICON:", RENDER_ICON_PATH)
'''


def generate_bvh_to_r15_retarget_script(
    bvh_path: str,
    export_fbx: str,
    asset_name: str = "RetargetedR15",
    height_studs: float = 5.5,
) -> str:
    """
    Generate a standalone Blender Python script (`bpy`) that imports any HumanML3D/MoMask/Mixamo `.bvh`,
    builds a Roblox R15 armature, retargets bone rotations via world-space Copy Rotation constraints,
    bakes keyframes cleanly, and exports a Roblox-scale animated `.fbx`.
    """
    bvh_abs = str(Path(bvh_path).resolve())
    fbx_abs = str(Path(export_fbx).resolve())
    return f'''import bpy, math, os
from mathutils import Vector

BVH_PATH = {bvh_abs!r}
EXPORT_FBX = {fbx_abs!r}
ASSET_NAME = {asset_name!r}
TARGET_HEIGHT = {float(height_studs):.3f}

os.makedirs(os.path.dirname(EXPORT_FBX), exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

bpy.ops.import_anim.bvh(filepath=BVH_PATH, axis_forward='-Z', axis_up='Y', update_scene_fps=True, update_scene_duration=True)
src_rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
src_rig.name = "SourceBVH"

scene = bpy.context.scene
f_start = int(scene.frame_start)
f_end = int(scene.frame_end)

# Normalize BVH source rig scale to TARGET_HEIGHT so COPY_LOCATION hip travel matches Roblox studs
scene.frame_set(f_start)
src_zs = [(src_rig.matrix_world @ b.head_local).z for b in src_rig.data.bones]
src_h = max(0.01, (max(src_zs) - min(src_zs)) if src_zs else 1.0)
if abs(src_h - TARGET_HEIGHT) > 0.05:
    sc = TARGET_HEIGHT / src_h
    src_rig.scale = (src_rig.scale.x * sc, src_rig.scale.y * sc, src_rig.scale.z * sc)
    bpy.context.view_layer.update()

# Build clean Roblox R15 Armature matching target height (Z-up)
arm_data = bpy.data.armatures.new(ASSET_NAME + "_R15_Data")
r15_rig = bpy.data.objects.new(ASSET_NAME + "_R15", arm_data)
bpy.context.collection.objects.link(r15_rig)
bpy.context.view_layer.objects.active = r15_rig
bpy.ops.object.mode_set(mode='EDIT')

H = TARGET_HEIGHT
W = H * 0.42
eb = arm_data.edit_bones
def add_bone(name, head, tail, parent=None):
    b = eb.new(name)
    b.head = Vector(head)
    b.tail = Vector(tail)
    if parent and parent in eb:
        b.parent = eb[parent]
    return b

pelvis_z = H * 0.40
chest_z  = H * 0.72
sh_x, hip_x = W * 0.34, W * 0.16
add_bone("HumanoidRootPart", (0, 0, 0),        (0, 0, pelvis_z))
add_bone("LowerTorso",       (0, 0, pelvis_z), (0, 0, H * 0.54), "HumanoidRootPart")
add_bone("UpperTorso",       (0, 0, H * 0.54), (0, 0, chest_z),  "LowerTorso")
add_bone("Head",             (0, 0, chest_z),  (0, 0, H * 0.98), "UpperTorso")
for side, sgn in (("Left", -1.0), ("Right", 1.0)):
    add_bone(f"{{side}}UpperArm", (sgn * sh_x, 0, chest_z - H * 0.04), (sgn * sh_x, 0, H * 0.52), "UpperTorso")
    add_bone(f"{{side}}LowerArm", (sgn * sh_x, 0, H * 0.52),           (sgn * sh_x, 0, H * 0.38), f"{{side}}UpperArm")
    add_bone(f"{{side}}Hand",     (sgn * sh_x, 0, H * 0.38),           (sgn * sh_x, 0, H * 0.32), f"{{side}}LowerArm")
    add_bone(f"{{side}}UpperLeg", (sgn * hip_x, 0, pelvis_z),          (sgn * hip_x, 0, H * 0.21), "LowerTorso")
    add_bone(f"{{side}}LowerLeg", (sgn * hip_x, 0, H * 0.21),          (sgn * hip_x, 0, H * 0.06), f"{{side}}UpperLeg")
    add_bone(f"{{side}}Foot",     (sgn * hip_x, 0, H * 0.06),          (sgn * hip_x, -W * 0.25, 0), f"{{side}}LowerLeg")

bpy.ops.object.mode_set(mode='POSE')

# Bone map covering MoMask/HumanML3D (template.bvh) & Mixamo naming conventions
BONE_MAP = {{
    "LowerTorso": ("Hips",),
    "UpperTorso": ("Spine2", "Spine1", "Spine"),
    "Head": ("Head", "Neck"),
    "LeftUpperArm": ("LeftArm",),
    "LeftLowerArm": ("LeftForeArm",),
    "LeftHand": ("LeftHand",),
    "RightUpperArm": ("RightArm",),
    "RightLowerArm": ("RightForeArm",),
    "RightHand": ("RightHand",),
    "LeftUpperLeg": ("LeftUpLeg",),
    "LeftLowerLeg": ("LeftLeg",),
    "LeftFoot": ("LeftFoot",),
    "RightUpperLeg": ("RightUpLeg",),
    "RightLowerLeg": ("RightLeg",),
    "RightFoot": ("RightFoot",),
}}

src_names = set(src_rig.pose.bones.keys())
for r15_bone, candidates in BONE_MAP.items():
    pb = r15_rig.pose.bones.get(r15_bone)
    if not pb:
        continue
    match = next((c for c in candidates if c in src_names), None)
    if not match:
        continue
    con = pb.constraints.new('COPY_ROTATION')
    con.target = src_rig
    con.subtarget = match
    con.target_space = 'WORLD'
    con.owner_space = 'WORLD'
    if r15_bone == "LowerTorso":
        loc = pb.constraints.new('COPY_LOCATION')
        loc.target = src_rig
        loc.subtarget = match
        loc.target_space = 'WORLD'
        loc.owner_space = 'WORLD'

bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='DESELECT')
r15_rig.select_set(True)
bpy.context.view_layer.objects.active = r15_rig
bpy.ops.object.mode_set(mode='POSE')
bpy.ops.pose.select_all(action='SELECT')
bpy.ops.nla.bake(
    frame_start=f_start,
    frame_end=f_end,
    only_selected=True,
    visual_keying=True,
    clear_constraints=True,
    use_current_action=True,
    bake_types={{'POSE'}},
)
bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='DESELECT')
r15_rig.select_set(True)
bpy.ops.export_scene.fbx(
    filepath=EXPORT_FBX,
    use_selection=True,
    global_scale=0.01,
    apply_unit_scale=True,
    axis_forward='-Z',
    axis_up='Y',
    object_types={{'ARMATURE'}},
    add_leaf_bones=False,
    bake_anim=True,
    bake_anim_use_all_bones=True,
    bake_anim_step=1.0,
)
print("EXPORTED_RETARGETED_R15_FBX:", EXPORT_FBX)
'''


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate Blender Auto-Rig & 60fps FBX Animation script for Roblox")
    ap.add_argument("asset_name", help="Name of character/boss/creature")
    ap.add_argument("--rig", choices=RIG_PRESETS, default="biped_r15")
    ap.add_argument("--anim", choices=ANIM_PRESETS, default="idle")
    ap.add_argument("--export-dir", default="./assets/rigs")
    ap.add_argument("--proxy-mesh", action="store_true", help="Create a blockout mesh if scene has none")
    ap.add_argument("--render-icon", default=None, help="Optional path to render a 512x512 transparent 3D icon PNG")
    ap.add_argument("--height", type=float, default=5.5, help="Target height in Roblox studs")
    ap.add_argument("--out-script", default=None, help="Write generated bpy script to this .py path")
    args = ap.parse_args()

    code = generate_rig_and_anim_script(
        asset_name=args.asset_name,
        rig_type=args.rig,
        anim_preset=args.anim,
        export_dir=args.export_dir,
        build_proxy_mesh=args.proxy_mesh,
        render_icon_path=args.render_icon,
        height_studs=args.height,
    )
    if args.out_script:
        out_p = Path(args.out_script)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(code, encoding="utf-8")
        print(json.dumps({"script_path": str(out_p.resolve()), "rig": args.rig, "anim": args.anim}, indent=2))
    else:
        print(code)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
