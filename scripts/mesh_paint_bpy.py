"""Headless Blender side of mesh-paint: paint parts of a textured mesh by rule instead of by projection.

Run with: python mesh_paint_bpy.py <mesh.glb|fbx> <spec.json|-> <out_dir> <name> [--grid]
Coordinates in the spec are fractions of the mesh's bounding box (x left to right, y front to back,
z bottom to top), the same frame rig-chains uses, so a chains.json entry can carry its own "tip" paint.
"""
import bpy  # noqa: F401  (must load before numpy in Blender's bundled Python)
import json
import math
import sys
from pathlib import Path

import numpy as np
from mathutils import Vector


def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float64)


def load(path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.suffix.lower() in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    else:
        bpy.ops.import_scene.fbx(filepath=str(path))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if len(meshes) != 1:
        raise SystemExit(f"mesh-paint expects one mesh, found {len(meshes)}")
    obj = meshes[0]
    img = None
    for slot in obj.material_slots:
        if slot.material and slot.material.use_nodes:
            img = next((n.image for n in slot.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None)
            if img:
                break
    if img is None or not obj.data.uv_layers:
        raise SystemExit("mesh-paint needs a textured, UV-mapped mesh (mesh-clean --views-dir output)")
    return obj, img


def bbox(obj):
    pts = np.array([(obj.matrix_world @ v.co)[:] for v in obj.data.vertices])
    return pts.min(0), pts.max(0)


def texels(obj, size):
    """World position, normal and pixel index (row 0 = top of the PNG) of every texel a face covers."""
    me = obj.data
    uvd = me.uv_layers.active.data
    mw = obj.matrix_world
    nm = mw.to_3x3().inverted().transposed()
    vco = np.array([(mw @ v.co)[:] for v in me.vertices])
    gy, gx = np.mgrid[0:size, 0:size]
    pos, nrm, idx = [], [], []
    for p in me.polygons:
        li = list(p.loop_indices)
        uv = np.array([uvd[i].uv[:] for i in li]) * size - 0.5
        wp = vco[[me.loops[i].vertex_index for i in li]]
        n = np.array((nm @ p.normal).normalized()[:])
        for k in range(1, len(li) - 1):
            tri_uv, tri_p = uv[[0, k, k + 1]], wp[[0, k, k + 1]]
            lo = np.floor(tri_uv.min(0)).astype(int).clip(0, size - 1)
            hi = np.ceil(tri_uv.max(0)).astype(int).clip(0, size - 1)
            X = gx[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1].ravel()
            Y = gy[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1].ravel()
            a_, b_, c_ = tri_uv
            den = (b_[1] - c_[1]) * (a_[0] - c_[0]) + (c_[0] - b_[0]) * (a_[1] - c_[1])
            if abs(den) < 1e-12:
                continue
            l1 = ((b_[1] - c_[1]) * (X - c_[0]) + (c_[0] - b_[0]) * (Y - c_[1])) / den
            l2 = ((c_[1] - a_[1]) * (X - c_[0]) + (a_[0] - c_[0]) * (Y - c_[1])) / den
            l3 = 1 - l1 - l2
            ins = (l1 >= -0.05) & (l2 >= -0.05) & (l3 >= -0.05)
            if not ins.any():
                continue
            w = np.stack([l1[ins], l2[ins], l3[ins]], 1).clip(0, 1)
            w /= w.sum(1, keepdims=True)
            pos.append(w @ tri_p)
            nrm.append(np.repeat(n[None], ins.sum(), 0))
            idx.append((size - 1 - Y[ins]) * size + X[ins])
    return np.concatenate(pos), np.concatenate(nrm), np.concatenate(idx)


def frac(f, mn, mx):
    return mn + np.asarray(f, dtype=np.float64) * (mx - mn)


def chain_copies(c, mn, mx):
    """Same copies as rig_chains_bpy.chain_copies: fan around the start point, then an optional mirror. The mirror is
    across the mesh's centre in x (rig-chains mirrors across x = 0; rig-mesh output is centred, so they agree)."""
    a, b = frac(c["from"], mn, mx), frac(c["to"], mn, mx)
    fan = int(c.get("fan", 1))
    spread = math.radians(float(c.get("spread", 0)))
    axis = {"x": 0, "y": 1, "z": 2}[c.get("fan_axis", "y")]
    copies = []
    for j in range(fan):
        ang = 0.0 if fan == 1 else -spread / 2 + spread * j / (fan - 1)
        R = np.eye(3)
        i, k = [n for n in range(3) if n != axis]
        ca, sa = math.cos(ang), math.sin(ang)
        R[i, i], R[i, k], R[k, i], R[k, k] = ca, (sa if axis == 1 else -sa), (-sa if axis == 1 else sa), ca
        copies.append((c["name"] + (str(j + 1) if fan > 1 else ""), a, a + R @ (b - a)))
    if c.get("mirror"):
        cx = mn[0] + mx[0]
        out = []
        for nm, s0, e0 in copies:
            out.append((nm + "_L", s0, e0))
            out.append((nm + "_R", s0 * [-1, 1, 1] + [cx, 0, 0], e0 * [-1, 1, 1] + [cx, 0, 0]))
        copies = out
    return copies


def paint_tips(px, pos, idx, chains, mn, mx, report):
    """Base colour along each chain, its colour at the tip, with a toothed edge like painted fur."""
    diag = float(np.linalg.norm(mx - mn))
    copies = [(c, nm, a, b) for c in chains if c.get("tip") for nm, a, b in chain_copies(c, mn, mx)]
    if not copies:
        return
    best = np.full(len(pos), np.inf)
    owner = np.full(len(pos), -1)
    ts = np.zeros((len(copies), len(pos)))
    phis = np.zeros((len(copies), len(pos)))
    for k, (c, _nm, a, b) in enumerate(copies):
        ax = b - a
        L = np.linalg.norm(ax)
        ax = ax / L
        rel = pos - a
        t = rel @ ax / L
        radial = rel - np.outer(rel @ ax, ax)
        d = np.linalg.norm(radial, axis=1) / diag
        u = np.cross(ax, [0, 0, 1.0] if abs(ax[2]) < 0.9 else [1.0, 0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(ax, u)
        phis[k] = np.arctan2(radial @ v, radial @ u)
        ts[k] = t
        rad = float(c.get("radius", 0.07))
        cand = (d < rad) & (t > 0.05) & (t < 1.6) & (d < best)
        best[cand] = d[cand]
        owner[cand] = k
    painted = {}
    for k, (c, nm, _a, _b) in enumerate(copies):
        sel = owner == k
        if not sel.any():
            painted[nm] = 0
            continue
        tip = c["tip"]
        t = ts[k][sel]
        tmax = np.percentile(t, 99.5)
        s = t / max(tmax, 1e-6)
        start = float(tip.get("from", 0.25))
        frac_tip = float(tip.get("fraction", 0.3))
        teeth = int(tip.get("teeth", 5))
        depth = float(tip.get("depth", 0.06))
        saw = np.abs(((phis[k][sel] * teeth / (2 * math.pi)) % 1.0) - 0.5) * 2
        edge = 1 - frac_tip + depth * (saw - 0.5) * 2
        body = s >= start
        if tip.get("base"):
            px[idx[sel][body]] = hex_rgb(tip["base"])
        red = s >= edge
        px[idx[sel][red]] = hex_rgb(tip["color"])
        painted[nm] = int(sel.sum())
    report["tip_texels"] = painted


def paint_bands(px, pos, idx, bands, mn, mx, report):
    """A ring of rope or strap around a part: twisted stripes of the given colours."""
    diag = float(np.linalg.norm(mx - mn))
    out = {}
    for b in bands:
        cen = frac(b["center"], mn, mx)
        n = np.asarray(b["normal"], dtype=np.float64)
        n /= np.linalg.norm(n)
        R = float(b["radius"]) * diag
        r = float(b["thickness"]) * diag
        rel = pos - cen
        h = rel @ n
        radial = rel - np.outer(h, n)
        rl = np.linalg.norm(radial, axis=1)
        tube = np.hypot(rl - R, h)
        sel = tube < r * float(b.get("reach", 1.6))
        if b.get("front_only"):
            sel &= rel[:, 1] < float(b["front_only"]) * (mx[1] - mn[1])
        u = np.cross(n, [0, 0, 1.0] if abs(n[2]) < 0.9 else [1.0, 0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        theta = np.arctan2(radial @ v, radial @ u)
        psi = np.arctan2(h, rl - R)
        cols = [hex_rgb(c) for c in b["colors"]]
        f = theta * int(b.get("stripes", 14)) / (2 * math.pi) + psi * float(b.get("twist", 1.0)) / (2 * math.pi)
        k = np.floor(f * len(cols)).astype(int) % len(cols)
        for j, c in enumerate(cols):
            m = sel & (k == j)
            px[idx[m]] = c
        out[b.get("name", "band")] = int(sel.sum())
    report["band_texels"] = out


def paint_decals(px, pos, nrm, idx, decals, mn, mx, base_dir, report):
    """An image laid on the part of the surface that faces the given way inside a box (front: x, z)."""
    from PIL import Image
    out = {}
    for d in decals:
        im = np.asarray(Image.open(base_dir / d["image"]).convert("RGBA")).astype(np.float64)
        H, W = im.shape[:2]
        x0, z0, x1, z1 = d["box"]
        fx = (pos[:, 0] - mn[0]) / (mx[0] - mn[0])
        fy = (pos[:, 1] - mn[1]) / (mx[1] - mn[1])
        fz = (pos[:, 2] - mn[2]) / (mx[2] - mn[2])
        sel = (fx >= x0) & (fx <= x1) & (fz >= z0) & (fz <= z1) & (nrm[:, 1] < -float(d.get("facing", 0.3)))
        if "depth" in d:
            sel &= (fy >= d["depth"][0]) & (fy <= d["depth"][1])
        cx = ((fx[sel] - x0) / (x1 - x0) * (W - 1)).round().astype(int).clip(0, W - 1)
        cy = ((z1 - fz[sel]) / (z1 - z0) * (H - 1)).round().astype(int).clip(0, H - 1)
        c = im[cy, cx]
        a = c[:, 3:4] / 255.0
        px[idx[sel]] = px[idx[sel]] * (1 - a) + c[:, :3] * a
        out[d.get("name", "decal")] = int(sel.sum())
    report["decal_texels"] = out


def emission_scene(obj, res):
    sc = bpy.context.scene
    for slot in obj.material_slots:
        nt = slot.material.node_tree
        tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
        em = nt.nodes.new("ShaderNodeEmission")
        o = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs[0], o.inputs["Surface"])
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "CYCLES"
    if sc.render.engine == "CYCLES":
        sc.cycles.samples = 4
    sc.view_settings.view_transform = "Standard"
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.68, 0.7, 0.72, 1)
    sc.render.resolution_x = sc.render.resolution_y = res


def render_views(obj, out_dir: Path, stem: str, grid: bool, res=768):
    """Front and side (head to the left, like a turnaround sheet). With grid, lines every 0.1 of the box."""
    from PIL import Image, ImageDraw
    emission_scene(obj, res)
    mn, mx = bbox(obj)
    ctr = (mn + mx) / 2
    ext = float((mx - mn).max()) * 1.08
    sc = bpy.context.scene
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = ext
    sc.collection.objects.link(cam)
    sc.camera = cam
    files = []
    for view, d, hz in (("front", Vector((0, -1, 0)), 0), ("side", Vector((1, 0, 0)), 1)):
        cam.location = Vector(ctr[:]) + d * ext * 3
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        p = out_dir / f"{stem}_{view}.png"
        sc.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        if grid:
            im = Image.open(p).convert("RGB")
            dr = ImageDraw.Draw(im)
            for i in range(11):
                f = i / 10
                hv = mn[hz] + f * (mx[hz] - mn[hz])
                x = (hv - ctr[hz]) / ext * res + res / 2
                vv = mn[2] + f * (mx[2] - mn[2])
                y = res / 2 - (vv - ctr[2]) / ext * res
                col = (40, 90, 220) if i % 5 else (220, 40, 160)
                dr.line([(x, 0), (x, res)], fill=col, width=1)
                dr.line([(0, y), (res, y)], fill=col, width=1)
                dr.text((x + 2, 2), f"{f:.1f}", fill=col)
                dr.text((2, y - 12), f"{f:.1f}", fill=col)
            dr.text((res - 150, res - 16), f"{view}: {'x' if hz == 0 else 'y'} across, z up", fill=(0, 0, 0))
            im.save(p)
        files.append(str(p))
    return files


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    src, spec_arg, out_dir, name = Path(argv[0]), argv[1], Path(argv[2]), argv[3]
    grid = "--grid" in argv[4:]
    out_dir.mkdir(parents=True, exist_ok=True)
    obj, img = load(src)
    if grid:
        print("MESH_PAINT_JSON " + json.dumps({"grid": render_views(obj, out_dir, f"{name}_grid", True)}))
        return
    spec_path = Path(spec_arg)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    size = img.size[0]
    px = np.array(img.pixels[:]).reshape(size, size, 4)[::-1, :, :3].reshape(-1, 3) * 255.0
    mn, mx = bbox(obj)
    pos, nrm, idx = texels(obj, size)
    report = {"texture_size": size, "texels": int(len(np.unique(idx)))}
    paint_tips(px, pos, idx, spec.get("chains", []), mn, mx, report)
    paint_bands(px, pos, idx, spec.get("bands", []), mn, mx, report)
    paint_decals(px, pos, nrm, idx, spec.get("decals", []), mn, mx, spec_path.parent, report)
    from PIL import Image
    tex_png = out_dir / f"{name}_texture.png"
    Image.fromarray(np.clip(np.rint(px), 0, 255).astype(np.uint8).reshape(size, size, 3), "RGB").save(tex_png)
    # the imported image is packed inside the GLB, so reloading from a path would bring the old pixels back
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(px, 0, 255).reshape(size, size, 3)[::-1] / 255.0
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    glb = out_dir / f"{name}.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", use_selection=False)
    report.update({"glb": str(glb), "texture_png": str(tex_png),
                   "preview": render_views(obj, out_dir, f"{name}_preview", False)})
    print("MESH_PAINT_JSON " + json.dumps(report))


if __name__ == "__main__":
    main()
