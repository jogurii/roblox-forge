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
    p.add_argument("--texture-size", type=int, default=1024, help="with --views-dir: bake colours into a texture this size (0 = one colour per face)")
    p.add_argument("--palette", default=None, help="comma-separated hex colours to snap every face to, instead of k-means")
    p.add_argument("--render", type=int, default=640, help="before/after render size in px, 0 = skip")
    p.add_argument("--views-dir", default=None, help="folder with view_front/view_side/view_back PNGs (sheet-split output) to take colours from")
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


VIEW_NAMES = {"front": ("front",), "back": ("back",), "side": ("side", "left", "right", "left_side", "right_side")}


def load_view(path: Path):
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[::-1, :, :3].copy()
    k = max(2, min(h, w) // 200)
    border = np.concatenate([px[:k].reshape(-1, 3), px[-k:].reshape(-1, 3), px[:, :k].reshape(-1, 3), px[:, -k:].reshape(-1, 3)])
    bins = (border * 16).astype(int)
    keys, counts = np.unique(bins, axis=0, return_counts=True)
    bg = border[(bins == keys[counts.argmax()]).all(axis=1)].mean(axis=0)
    # background = bg-coloured pixels connected to the border, so a white body on a light grey sheet stays in
    from scipy import ndimage
    near = np.abs(px - bg).max(axis=2) < 0.055
    lab, _ = ndimage.label(near)
    edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    mask = ndimage.binary_fill_holes(~np.isin(lab, edge[edge > 0]))
    mask = ndimage.binary_opening(mask, iterations=1)
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    return {"px": px, "mask": mask, "box": (xs.min(), ys.min(), xs.max(), ys.max()), "name": path.stem}


def view_colors(obj, views_dir: Path, report: dict, return_cams: bool = False):
    """Colour per face projected from orthographic turnaround views; faces no view can see are filled from neighbours."""
    found = {}
    for key, aliases in VIEW_NAMES.items():
        for al in aliases:
            f = views_dir / f"view_{al}.png"
            if f.is_file():
                v = load_view(f)
                if v:
                    found[key] = v
                break
    if not found:
        raise SystemExit(f"no view_front/view_side/view_back PNGs in {views_dir}")
    me = obj.data
    co = np.array([v.co[:] for v in me.vertices])
    mn, mx = co.min(0), co.max(0)

    def mapping(view, u_axis, u_sign, t=(1.0, 1.0, 0.0, 0.0)):
        x0, y0, x1, y1 = view["box"]
        u = co[:, u_axis] * u_sign
        umin, umax = u.min(), u.max()
        sx, sy, ox, oy = t
        cx, cy, bw, bh = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0

        def to_px(p):
            uu = p[u_axis] * u_sign
            ix = x0 + (uu - umin) / max(umax - umin, 1e-9) * bw
            iy = y0 + (mx[2] - p[2]) / max(mx[2] - mn[2], 1e-9) * bh
            return int(round(cx + (ix - cx) * sx + ox * bw)), int(round(cy + (iy - cy) * sy + oy * bh))

        def vec(P, exact=False):
            ix = x0 + (P[:, u_axis] * u_sign - umin) / max(umax - umin, 1e-9) * bw
            iy = y0 + (mx[2] - P[:, 2]) / max(mx[2] - mn[2], 1e-9) * bh
            fx, fy = cx + (ix - cx) * sx + ox * bw, cy + (iy - cy) * sy + oy * bh
            return (fx, fy) if exact else (np.rint(fx).astype(int), np.rint(fy).astype(int))
        to_px.vec = vec
        return to_px

    def aligned(view, u_axis, u_sign):
        """Generated meshes rarely match the drawing's proportions exactly: search scale and offset per view
        for the best outline overlap, so colours land on the parts they belong to."""
        t = [1.0, 1.0, 0.0, 0.0]
        best = iou(view, mapping(view, u_axis, u_sign, t))
        for step_s, step_o in ((0.08, 0.05), (0.04, 0.025), (0.02, 0.012)):
            improved = True
            while improved:
                improved = False
                for k, st in ((0, step_s), (1, step_s), (2, step_o), (3, step_o)):
                    for sign in (-1, 1):
                        c = list(t)
                        c[k] += sign * st
                        f = iou(view, mapping(view, u_axis, u_sign, c))
                        if f > best + 1e-4:
                            best, t, improved = f, c, True
        return mapping(view, u_axis, u_sign, t), best, [round(v, 3) for v in t]

    def iou(view, to_px):
        x0, y0, x1, y1 = view["box"]
        g = 96
        grid = np.zeros((g, g), bool)
        sx, sy = (g - 1) / max(x1 - x0, 1), (g - 1) / max(y1 - y0, 1)
        me.calc_loop_triangles()
        P = np.array([[(to_px(v.co)[0] - x0) * sx, (to_px(v.co)[1] - y0) * sy] for v in me.vertices])
        gy, gx = np.mgrid[0:g, 0:g]
        for lt in me.loop_triangles:
            a_, b_, c_ = P[list(lt.vertices)]
            lo = np.floor(np.minimum(np.minimum(a_, b_), c_)).astype(int).clip(0, g - 1)
            hi = np.ceil(np.maximum(np.maximum(a_, b_), c_)).astype(int).clip(0, g - 1)
            X, Y = gx[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1], gy[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1]
            d = (b_[1] - c_[1]) * (a_[0] - c_[0]) + (c_[0] - b_[0]) * (a_[1] - c_[1])
            if abs(d) < 1e-9:
                continue
            l1 = ((b_[1] - c_[1]) * (X - c_[0]) + (c_[0] - b_[0]) * (Y - c_[1])) / d
            l2 = ((c_[1] - a_[1]) * (X - c_[0]) + (a_[0] - c_[0]) * (Y - c_[1])) / d
            inside = (l1 >= -0.05) & (l2 >= -0.05) & (1 - l1 - l2 >= -0.05)
            grid[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1] |= inside
        sub = view["mask"][y0:y1 + 1, x0:x1 + 1]
        yy = (np.arange(g) / (g - 1) * (sub.shape[0] - 1)).astype(int)
        xx = (np.arange(g) / (g - 1) * (sub.shape[1] - 1)).astype(int)
        ref = sub[yy][:, xx]
        return float((grid & ref).sum() / max((grid | ref).sum(), 1))

    cams = []
    if "front" in found:
        m, f, _t = aligned(found["front"], 0, 1)
        cams.append(("front", found["front"], Vector((0, -1, 0)), m, f))
    if "back" in found:
        m, f, _t = aligned(found["back"], 0, -1)
        cams.append(("back", found["back"], Vector((0, 1, 0)), m, f))
    if "side" in found:
        sv = found["side"]
        a_map, ia, _ = aligned(sv, 1, -1)
        b_map, ib, _ = aligned(sv, 1, 1)
        near_map = a_map if ia >= ib else b_map
        cams.append(("side", sv, Vector((-1, 0, 0)) if ia >= ib else Vector((1, 0, 0)), near_map, max(ia, ib)))
        def mirrored(p, f=near_map):
            return f(Vector((-p[0], p[1], p[2])))
        mirrored.vec = lambda P, exact=False, f=near_map: f.vec(P * np.array([-1.0, 1.0, 1.0]), exact)
        cams.append(("side_mirrored", sv, Vector((1, 0, 0)) if ia >= ib else Vector((-1, 0, 0)), mirrored, max(ia, ib)))
    report["view_fit"] = {c[0]: round(c[4], 2) for c in cams if c[0] != "side_mirrored"}
    if return_cams:
        return cams

    bvh = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())
    diag = float(np.linalg.norm(mx - mn))
    cols = [None] * len(me.polygons)
    for p in me.polygons:
        n = p.normal
        order = sorted(cams, key=lambda c: -n.dot(c[2]))
        for _nm, view, d, to_px, _fit in order:
            if n.dot(d) < 0.15:
                break
            origin = p.center + n * diag * 0.002
            if bvh.ray_cast(origin, d, diag * 2)[0] is not None:
                continue
            ix, iy = to_px(p.center)
            h, w = view["mask"].shape
            x0, x1, y0, y1 = max(ix - 2, 0), min(ix + 3, w), max(iy - 2, 0), min(iy + 3, h)
            if x0 >= x1 or y0 >= y1:
                continue
            m = view["mask"][y0:y1, x0:x1]
            if not m.any():
                continue
            cols[p.index] = np.median(view["px"][y0:y1, x0:x1][m], axis=0)
            break
    nbr = {}
    for p in me.polygons:
        for ek in p.edge_keys:
            nbr.setdefault(ek, []).append(p.index)
    adj = [[] for _ in me.polygons]
    for fs in nbr.values():
        for i in fs:
            adj[i].extend(j for j in fs if j != i)
    missing = sum(c is None for c in cols)
    for _ in range(50):
        todo = [i for i, c in enumerate(cols) if c is None]
        if not todo:
            break
        for i in todo:
            got = [cols[j] for j in adj[i] if cols[j] is not None]
            if got:
                cols[i] = np.median(np.array(got), axis=0)
    report["faces_coloured_from_neighbours"] = missing
    return np.array([c if c is not None else np.array([0.7, 0.7, 0.7]) for c in cols])


def silhouette_warp(me, view, vec, factor: int = 4, iters: int = 160, sigma: float = 3.0):
    """Elastic 2D match of the mesh outline (as this view projects it) onto the drawn outline. Generated meshes
    never match the drawing exactly: a wider tail fan or a smaller head shifts every marking unless the lookup
    follows the outline. Returns (lookup(ix, iy) -> warped full-res pixel coords, fit before, fit after)."""
    from scipy import ndimage
    h, w = view["mask"].shape
    H, W = h // factor, w // factor
    co = np.array([v.co[:] for v in me.vertices])
    ix, iy = vec(co)
    P = np.stack([ix / factor, iy / factor], 1)
    M = np.zeros((H, W), bool)
    gy, gx = np.mgrid[0:H, 0:W]
    me.calc_loop_triangles()
    for lt in me.loop_triangles:
        a_, b_, c_ = P[list(lt.vertices)]
        lo = np.floor(np.minimum(np.minimum(a_, b_), c_)).astype(int)
        hi = np.ceil(np.maximum(np.maximum(a_, b_), c_)).astype(int)
        lo = np.clip(lo, 0, [W - 1, H - 1]); hi = np.clip(hi, 0, [W - 1, H - 1])
        X, Y = gx[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1], gy[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1]
        d = (b_[1] - c_[1]) * (a_[0] - c_[0]) + (c_[0] - b_[0]) * (a_[1] - c_[1])
        if abs(d) < 1e-9:
            continue
        l1 = ((b_[1] - c_[1]) * (X - c_[0]) + (c_[0] - b_[0]) * (Y - c_[1])) / d
        l2 = ((c_[1] - a_[1]) * (X - c_[0]) + (a_[0] - c_[0]) * (Y - c_[1])) / d
        M[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1] |= (l1 >= -0.1) & (l2 >= -0.1) & (1 - l1 - l2 >= -0.1)
    S = view["mask"][::factor, ::factor][:H, :W]

    def sdf(m):
        return np.clip(ndimage.distance_transform_edt(~m) - ndimage.distance_transform_edt(m), -12, 12).astype(np.float64)
    F, Mv = sdf(M), sdf(S)
    gFy, gFx = np.gradient(F)
    gMy, gMx = np.gradient(Mv)
    uy = np.zeros((H, W)); ux = np.zeros((H, W))

    def fit(uy_, ux_):
        Sw = ndimage.map_coordinates(S.astype(float), [gy + uy_, gx + ux_], order=1, mode="nearest") > 0.5
        return float((Sw & M).sum() / max((Sw | M).sum(), 1))
    before = fit(uy, ux)
    lim = 0.2 * max(H, W)
    for _ in range(iters):
        cy, cx = gy + uy, gx + ux
        Sw = ndimage.map_coordinates(Mv, [cy, cx], order=1, mode="nearest")
        gy_ = 0.5 * (gFy + ndimage.map_coordinates(gMy, [cy, cx], order=1, mode="nearest"))
        gx_ = 0.5 * (gFx + ndimage.map_coordinates(gMx, [cy, cx], order=1, mode="nearest"))
        diff = F - Sw
        den = gx_ ** 2 + gy_ ** 2 + diff ** 2 + 1e-6
        uy = ndimage.gaussian_filter(np.clip(uy + diff * gy_ / den, -lim, lim), sigma)
        ux = ndimage.gaussian_filter(np.clip(ux + diff * gx_ / den, -lim, lim), sigma)
    after = fit(uy, ux)

    def lookup(ix_, iy_):
        q = [np.clip(iy_ / factor, 0, H - 1), np.clip(ix_ / factor, 0, W - 1)]
        dy = ndimage.map_coordinates(uy, q, order=1, mode="nearest") * factor
        dx = ndimage.map_coordinates(ux, q, order=1, mode="nearest") * factor
        return ix_ + dx, iy_ + dy
    return lookup, before, after


def bake_from_views(obj, cams, size: int, palette, ncolors: int, symmetry: str, despeckle: int, report: dict,
                    ss: int = 2):
    """Texture instead of one colour per face, so eyes and markings stay as sharp as the drawing whatever the
    triangle count. Baked at ss x the size with flat palette colours, then averaged down: edges come out
    anti-aliased instead of stair-stepped."""
    pal, lab = _bake_core(obj, cams, size * ss, size, palette, ncolors, symmetry, despeckle, report)
    big = pal[lab]
    rgb = big.reshape(size, ss, size, ss, 3).mean(axis=(1, 3))
    return pal, lab[::ss, ::ss], rgb


def _bake_core(obj, cams, size: int, margin_size: int, palette, ncolors: int, symmetry: str, despeckle: int,
               report: dict):
    me = obj.data
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for uvl in list(me.uv_layers):
        me.uv_layers.remove(uvl)
    me.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=4.0 / margin_size, area_weight=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    me = obj.data
    uvd = me.uv_layers.active.data
    co = np.array([v.co[:] for v in me.vertices])
    diag = float(np.linalg.norm(co.max(0) - co.min(0)))
    bvh = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())
    nf = len(me.polygons)

    mirror_of = np.arange(nf)
    if symmetry != "none":
        kd = kdtree.KDTree(nf)
        for p in me.polygons:
            kd.insert(p.center, p.index)
        kd.balance()
        keep_pos = symmetry == "x+"
        for p in me.polygons:
            if (p.center.x < 0) == keep_pos:
                mirror_of[p.index] = kd.find(Vector((-p.center.x, p.center.y, p.center.z)))[1]

    score = np.full((nf, len(cams)), -1.0)
    for p in me.polygons:
        n = p.normal
        probes = [p.center] + [p.center.lerp(me.vertices[i].co, 0.7) for i in p.vertices]
        for ci, cam in enumerate(cams):
            d = cam[2]
            nd = n.dot(d)
            if nd < 0.1:
                continue
            free = sum(1 for q in probes if bvh.ray_cast(q + n * diag * 0.002, d, diag * 2)[0] is None)
            if free * 2 >= len(probes):
                # side views of fanned parts (tails, wings) rarely match the generated shape, so front and back
                # win unless the face really points sideways
                score[p.index, ci] = nd * (0.6 if cam[0].startswith("side") else 1.0)

    warps, fits = {}, {}
    for cam in cams:
        if cam[0] == "side_mirrored":
            continue
        warps[cam[0]], b0, b1 = silhouette_warp(me, cam[1], cam[3].vec)
        fits[cam[0]] = [round(b0, 2), round(b1, 2)]
    warps["side_mirrored"] = warps.get("side")
    report["outline_fit_before_after_warp"] = fits

    tex_idx, pos, fidx = [], [], []
    gy, gx = np.mgrid[0:size, 0:size]
    for p in me.polygons:
        li = list(p.loop_indices)
        uv = np.array([uvd[i].uv[:] for i in li]) * size - 0.5
        wp = np.array([me.vertices[me.loops[i].vertex_index].co[:] for i in li])
        lo = np.floor(uv.min(0)).astype(int).clip(0, size - 1)
        hi = np.ceil(uv.max(0)).astype(int).clip(0, size - 1)
        X, Y = gx[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1].ravel(), gy[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1].ravel()
        a_, b_, c_ = uv
        den = (b_[1] - c_[1]) * (a_[0] - c_[0]) + (c_[0] - b_[0]) * (a_[1] - c_[1])
        if abs(den) < 1e-12:
            continue
        l1 = ((b_[1] - c_[1]) * (X - c_[0]) + (c_[0] - b_[0]) * (Y - c_[1])) / den
        l2 = ((c_[1] - a_[1]) * (X - c_[0]) + (a_[0] - c_[0]) * (Y - c_[1])) / den
        l3 = 1 - l1 - l2
        ins = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
        if not ins.any():
            continue
        w = np.stack([l1[ins], l2[ins], l3[ins]], 1).clip(0, 1)
        w /= w.sum(1, keepdims=True)
        tex_idx.append(Y[ins] * size + X[ins])
        pos.append(w @ wp)
        fidx.append(np.full(int(ins.sum()), p.index))
    tex_idx, pos, fidx = np.concatenate(tex_idx), np.concatenate(pos), np.concatenate(fidx)

    other = mirror_of[fidx] != fidx
    pos = np.where(other[:, None], pos * np.array([-1.0, 1.0, 1.0]), pos)
    sfid = mirror_of[fidx]
    # every view that sees a face contributes, weighted by how squarely it sees it, so the colour does not
    # jump where one view hands over to the next
    from scipy import ndimage
    csum = np.zeros((len(pos), 3))
    wsum = np.zeros(len(pos))
    for ci, cam in enumerate(cams):
        wt = score[sfid, ci]
        sel = np.where(wt > 0)[0]
        if not len(sel):
            continue
        view = cam[1]
        h, w_ = view["mask"].shape
        ix, iy = cam[3].vec(pos[sel], exact=True)
        if warps.get(cam[0]) is not None:
            ix, iy = warps[cam[0]](ix, iy)
        rx, ry = np.rint(ix).astype(int), np.rint(iy).astype(int)
        inb = (rx >= 0) & (rx < w_) & (ry >= 0) & (ry < h)
        sel, ix, iy, rx, ry = sel[inb], ix[inb], iy[inb], rx[inb], ry[inb]
        hit = view["mask"][ry, rx]
        sel, ix, iy = sel[hit], ix[hit], iy[hit]
        c = np.stack([ndimage.map_coordinates(view["px"][:, :, k], [iy, ix], order=1, mode="nearest")
                      for k in range(3)], 1)
        w8 = wt[sel] ** 4
        csum[sel] += c * w8[:, None]
        wsum[sel] += w8
    colour = np.where(wsum[:, None] > 0, csum / np.maximum(wsum, 1e-12)[:, None], np.nan)
    found = ~np.isnan(colour[:, 0])
    report["texels_from_views"] = round(float(found.mean()), 3)

    if palette:
        pal, lab_f = snap_to_palette(colour[found], palette)
    else:
        pick = colour[found][:: max(1, found.sum() // 40000)]
        pal, _ = kmeans(pick, ncolors)
        d = ((colour[found][:, None, :] - pal[None]) ** 2).sum(-1)
        lab_f = d.argmin(1)
    lab = np.full(size * size, -1)
    lab[tex_idx[found]] = lab_f
    lab = lab.reshape(size, size)
    covered = np.zeros(size * size, bool)
    covered[tex_idx] = True
    covered = covered.reshape(size, size)

    def neighbours(L):
        P = np.pad(L, 1, constant_values=-1)
        return np.stack([P[1 + dy:1 + dy + size, 1 + dx:1 + dx + size] for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                         if dy or dx])
    k = len(pal)
    for _ in range(despeckle):
        nb = neighbours(lab)
        counts = np.stack([(nb == j).sum(0) for j in range(k)])
        best = counts.argmax(0)
        flip = (lab >= 0) & (counts.max(0) >= 5) & (best != lab)
        lab = np.where(flip, best, lab)
    for _ in range(size // 32):
        empty = lab < 0
        if not empty.any():
            break
        nb = neighbours(lab)
        counts = np.stack([(nb == j).sum(0) for j in range(k)])
        fill = empty & (counts.max(0) > 0)
        lab = np.where(fill, counts.argmax(0), lab)
    lab = np.where(lab < 0, 0, lab)
    report["texture_holes_filled"] = round(float((covered & ~np.isin(np.arange(size * size), tex_idx[found]).reshape(size, size)).mean()), 4)
    return pal, lab


def to_linear(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def snap_to_palette(cols: np.ndarray, hexes: list):
    """Each face takes the palette colour that best explains it as that colour under some shading
    (shade 0.2-1.1 of it), with a small cost for darker shading, so shaded white stays white while a real
    dark red still beats shaded crimson."""
    pal = np.array([[int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)] for h in hexes])
    x, pl = to_linear(cols), to_linear(pal)
    cost = np.empty((len(x), len(pl)))
    for j, pc in enumerate(pl):
        s = np.clip(x @ pc / max(pc @ pc, 1e-9), 0.2, 1.1)
        cost[:, j] = np.linalg.norm(x - s[:, None] * pc, axis=1) + 0.15 * np.clip(1 - s, 0, None)
    return pal, cost.argmin(axis=1)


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
        mod.ratio = a.tris / now * 0.985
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

    baked = bool(a.views_dir and a.texture_size > 0)
    if baked:
        cams = view_colors(obj, Path(a.views_dir), report, return_cams=True)
        report["colour_source"] = "views (baked texture)"
        hexes = [h.strip() for h in a.palette.split(",") if h.strip()] if a.palette else None
        pal, lab, rgb = bake_from_views(obj, cams, a.texture_size, hexes, a.colors, a.symmetry, a.despeckle, report)
        me = obj.data
        if hexes:
            report["palette_source"] = "given"
        n = len(pal)
        tex_img = bpy.data.images.new(f"{a.name}_texture", width=a.texture_size, height=a.texture_size, alpha=False)
        px = np.ones((a.texture_size, a.texture_size, 4), dtype=np.float32)
        px[..., :3] = rgb
        tex_img.pixels.foreach_set(px.ravel())
        tex_img.update()
        tex_png = out / f"{a.name}_texture.png"
        tex_img.filepath_raw = str(tex_png)
        tex_img.file_format = "PNG"
        tex_img.save()
        cell = 8
        strip = bpy.data.images.new(f"{a.name}_palette", width=n * cell, height=cell, alpha=False)
        spx = np.ones((cell, n * cell, 4), dtype=np.float32)
        for j, c in enumerate(pal):
            spx[:, j * cell:(j + 1) * cell, :3] = c
        strip.pixels.foreach_set(spx.ravel())
        strip.update()
        pal_png = out / f"{a.name}_palette.png"
        strip.filepath_raw = str(pal_png)
        strip.file_format = "PNG"
        strip.save()
        lab = lab.ravel()
        report["texture_png"] = str(tex_png)
        for nm in [ca.name for ca in me.color_attributes]:
            me.color_attributes.remove(me.color_attributes[nm])
        mat = bpy.data.materials.new(f"{a.name}_mat")
        mat.use_nodes = True
        bsdf = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = tex_img
        tex.interpolation = "Linear"
        mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.8
        me.materials.clear()
        me.materials.append(mat)
        for p in me.polygons:
            p.material_index = 0
    else:
        if a.views_dir:
            cols = view_colors(obj, Path(a.views_dir), report)
            report["colour_source"] = "views"
        else:
            cols = []
            for p in me.polygons:
                vs = [me.vertices[i].co for i in p.vertices]
                c = p.center
                pts = [c] + [c.lerp(v, 0.6) for v in vs]
                s = np.array([sample(q) for q in pts], dtype=np.float64)
                cols.append(np.median(s, axis=0))
            cols = np.array(cols)
        if a.palette:
            pal, lab = snap_to_palette(cols, [h.strip() for h in a.palette.split(",") if h.strip()])
            report["palette_source"] = "given"
        else:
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
