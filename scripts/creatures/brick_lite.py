"""Triangle savers shared by brick_mesh_export.py and brick_kit_export.py (run inside Blender)."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector


def lite_studs(pos, size, rot, mat, tu, scale):
    """Studs as plain 8-sided cylinders, no bevel. Same placement as block_creature.studs."""
    nx, ny = max(1, round(size[0] / tu)), max(1, round(size[1] / tu))
    R = Euler([math.radians(r) for r in rot]).to_matrix()
    made = []
    for i in range(nx):
        for j in range(ny):
            local = Vector((-size[0] / 2 + (i + 0.5) * size[0] / nx, -size[1] / 2 + (j + 0.5) * size[1] / ny,
                            size[2] / 2 + 0.1 * tu)) * scale
            bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.3 * tu * scale, depth=0.2 * tu * scale,
                                                location=Vector(pos) + R @ local,
                                                rotation=[math.radians(r) for r in rot])
            ob = bpy.context.active_object
            ob.data.materials.append(mat)
            made.append(ob)
    return made


def drop_buried_faces(objs):
    """Delete faces whose every vertex lies inside one box occluder of the same list (not the face's own box).
    An occluder is an object with an "occ" property: its half size in local units, after conversion to mesh."""
    occ = [(o, np.array(o["occ"]) - 1e-3, np.array(o.matrix_world.inverted())) for o in objs if "occ" in o]
    removed = 0
    for o in objs:
        me = o.data
        n = len(me.vertices)
        if not n or not me.polygons:
            continue
        co = np.empty(n * 3)
        me.vertices.foreach_get("co", co)
        pts = np.c_[co.reshape(-1, 3), np.ones(n)] @ np.array(o.matrix_world).T
        lv = np.empty(len(me.loops), int)
        me.loops.foreach_get("vertex_index", lv)
        ls = np.empty(len(me.polygons), int)
        me.polygons.foreach_get("loop_start", ls)
        hidden = np.zeros(len(me.polygons), bool)
        for oc, half, inv in occ:
            if oc is o:
                continue
            inside = (np.abs((pts @ inv.T)[:, :3]) < half).all(axis=1)
            if inside.any():
                hidden |= np.minimum.reduceat(inside[lv].astype(np.int8), ls).astype(bool)
        if hidden.any():
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(hidden)[0]], context="FACES")
            bm.to_mesh(me)
            bm.free()
            removed += int(hidden.sum())
    return removed
