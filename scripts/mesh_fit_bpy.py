"""Blender side of mesh-fit: move a generated mesh's vertices so its outline in each view matches the drawn
turnaround. Run through mesh_fit.py."""
import bpy  # noqa: F401  (must load before numpy in Blender's bundled Python)
import json
import sys
from pathlib import Path

import numpy as np
from mathutils import kdtree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_clean_bpy import import_mesh, view_colors, silhouette_warp  # noqa: E402


def view_target(me, cam, scale):
    """Where each vertex should sit in this view's two world axes, read from the sheet after an elastic outline
    match. One world-per-pixel scale for every view keeps the drawing's proportions (sheet-split cuts all views
    at one scale), so a body drawn wider than tall comes out wider than tall."""
    name, view, _d, to_px, _fit = cam
    co = np.array([v.co[:] for v in me.vertices])
    lookup, before, _after = silhouette_warp(me, view, to_px.vec)
    fx, fy = to_px.vec(co, exact=True)
    tx, ty = lookup(fx, fy)
    h = 1e-3
    jx = [(to_px.vec(co[:1] + np.eye(3)[k] * h, exact=True)[0][0] - fx[0]) / h for k in range(3)]
    axis = int(np.argmax(np.abs(jx)))
    sign = 1.0 if jx[axis] > 0 else -1.0
    x0, y0, x1, y1 = view["box"]
    u = co[:, axis] * sign
    u_c = (u.min() + u.max()) / 2
    zmax = co[:, 2].max()
    target = np.full_like(co, np.nan)
    target[:, axis] = sign * (u_c + (tx - (x0 + x1) / 2) * scale)
    target[:, 2] = zmax - (ty - y0) * scale
    return target, before


def mirror_pairs(co, tol):
    kd = kdtree.KDTree(len(co))
    for i, p in enumerate(co):
        kd.insert(p, i)
    kd.balance()
    pair = np.full(len(co), -1)
    for i, p in enumerate(co):
        _q, j, dist = kd.find((-p[0], p[1], p[2]))
        if dist <= tol:
            pair[i] = j
    return pair


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    src, views_dir, out_dir, name = Path(argv[0]), Path(argv[1]), Path(argv[2]), argv[3]
    iters = int(argv[argv.index("--iters") + 1]) if "--iters" in argv else 2
    strength = float(argv[argv.index("--strength") + 1]) if "--strength" in argv else 1.0
    only = set(argv[argv.index("--views") + 1].split(",")) if "--views" in argv else None
    out_dir.mkdir(parents=True, exist_ok=True)
    obj = import_mesh(src)
    me = obj.data
    report = {"mesh": str(src), "views_dir": str(views_dir)}
    co0 = np.array([v.co[:] for v in me.vertices])
    diag = float(np.linalg.norm(co0.max(0) - co0.min(0)))
    pair = mirror_pairs(co0, diag * 2e-3)
    symmetric = float((pair >= 0).mean()) > 0.9
    report["symmetric"] = symmetric
    history = []
    for it in range(iters + 1):
        rep = {}
        cams = [c for c in view_colors(obj, views_dir, rep, return_cams=True)
                if c[0] != "side_mirrored" and (only is None or c[0] in only)]
        co = np.array([v.co[:] for v in me.vertices])
        front = next((c for c in cams if c[0] == "front"), cams[0])
        fx0, fy0, fx1, fy1 = front[1]["box"]
        scale = (co[:, 2].max() - co[:, 2].min()) / max(fy1 - fy0, 1)
        sums, counts, fits = np.zeros_like(co), np.zeros_like(co), {}
        for cam in cams:
            t, before = view_target(me, cam, scale)
            fits[cam[0]] = round(before, 3)
            ok = ~np.isnan(t)
            sums[ok] += t[ok]
            counts[ok] += 1
        history.append(fits)
        if it == iters:
            break
        target = np.where(counts > 0, sums / np.maximum(counts, 1), co)
        d = (target - co) * strength
        if symmetric:
            dp = d[np.where(pair >= 0, pair, np.arange(len(co)))]
            d = np.stack([(d[:, 0] - dp[:, 0]) / 2, (d[:, 1] + dp[:, 1]) / 2, (d[:, 2] + dp[:, 2]) / 2], 1)
        new = co + d
        me.vertices.foreach_set("co", new.ravel())
        me.update()
    co = np.array([v.co[:] for v in me.vertices])
    report["outline_fit_per_pass"] = history
    report["max_move_of_size"] = round(float(np.linalg.norm(co - co0, axis=1).max() / diag), 3)
    report["mean_move_of_size"] = round(float(np.linalg.norm(co - co0, axis=1).mean() / diag), 4)
    glb = out_dir / f"{name}.glb"
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(glb), use_selection=True, export_format="GLB")
    report["glb"] = str(glb)
    print("MESH_FIT_JSON " + json.dumps(report))


if __name__ == "__main__":
    main()
