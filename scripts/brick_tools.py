"""brick-render, brick-compare, brick-export: check and ship brick creatures written with creatures/brick_builder.py.

    python forge_cli.py brick-render  creature.json renders/ --views front,left,back,q34
    python forge_cli.py brick-compare sheet_views/ renders/ compare.png
    python forge_cli.py brick-export  creature.json mesh/ --texture 1024 --lite
    python forge_cli.py brick-kit     props/ kit_out/ --name TownKit

brick-render: orthographic front/left/back/top plus a 3/4 view with the block_creature.py look.
brick-compare: sheet and model at equal height with a silhouette overlay (red = sheet only, blue = model only).
brick-export: one textured mesh per rig group (head, each leg, each tail...), panels and colours baked into four
textures, pivots.json for the Motor6D joints. About 20 MeshParts instead of hundreds of Parts.
brick-kit: a folder of static prop specs, one mesh each, all sharing one baked texture.
Pass --blocks to use a project's own block_creature.py instead of this skill's copy.
Self-check: each command prints JSON; brick-export also writes mesh_front/mesh_left/mesh_q34.png of the baked
meshes, which should look like the brick-render views.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import ai_local_bridge

HERE = Path(__file__).resolve().parent
CREATURES = HERE / "creatures"


def _run_bpy(script: str, args: List[str], tag: str, cwd: Path, timeout: float) -> Dict[str, Any]:
    runner = ai_local_bridge.find_blender_runner()
    if not runner:
        return {"ok": False, "error": "no headless Blender or bpy found; run forge_cli.py doctor"}
    path = str(CREATURES / script)
    cmd = ([runner["executable"], "--background", "--python", path, "--"] if runner["kind"] == "blender_cli"
           else [runner["executable"], path]) + args
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(cwd))
    line = next((l for l in proc.stdout.splitlines() if l.startswith(tag + " ")), None)
    if not line:
        return {"ok": False, "returncode": proc.returncode, "error": (proc.stderr or proc.stdout)[-800:]}
    out = json.loads(line[len(tag) + 1:])
    out["ok"] = True
    return out


def render(spec: str, out_dir: str, views: str = "front,left,back,top,q34", samples: int = 48,
           blocks: Optional[str] = None, timeout: float = 1200.0) -> Dict[str, Any]:
    sp, out = Path(spec).resolve(), Path(out_dir).resolve()
    if not sp.is_file():
        return {"ok": False, "error": f"not found: {sp}"}
    out.mkdir(parents=True, exist_ok=True)
    args = [str(sp), str(out), "--views", views, "--samples", str(samples)] + (["--blocks", str(Path(blocks).resolve())] if blocks else [])
    res = _run_bpy("brick_render.py", args, "BRICK_RENDER_JSON", out, timeout)
    if res.get("ok"):
        res["files"] = [str(out / f"{v}.png") for v in res["views"]]
    return res


def compare(views_dir: str, render_dir: str, out_png: str, views: str = "front,left,back") -> Dict[str, Any]:
    import sys
    sys.path.insert(0, str(CREATURES))
    import brick_compare
    missing = [str(p) for v in views.split(",") for p in (Path(views_dir) / f"view_{v}.png", Path(render_dir) / f"{v}.png")
               if not p.is_file()]
    if missing:
        return {"ok": False, "error": f"missing: {missing}"}
    stats = brick_compare.compare(views_dir, render_dir, out_png, tuple(views.split(",")))
    return {"ok": True, "views": stats, "image": str(Path(out_png).resolve())}


def export(spec: str, out_dir: str, texture: int = 1024, blocks: Optional[str] = None, lite: bool = False, no_bevel: bool = False,
           timeout: float = 1800.0) -> Dict[str, Any]:
    sp, out = Path(spec).resolve(), Path(out_dir).resolve()
    if not sp.is_file():
        return {"ok": False, "error": f"not found: {sp}"}
    out.mkdir(parents=True, exist_ok=True)
    args = [str(sp), str(out), "--texture", str(texture)] + (["--blocks", str(Path(blocks).resolve())] if blocks else [])
    args += (["--lite"] if lite else []) + (["--no-bevel"] if no_bevel else [])
    res = _run_bpy("brick_mesh_export.py", args, "MESH_EXPORT_JSON", out, timeout)
    if res.get("ok"):
        res["out_dir"] = str(out)
        if res.get("tris_max", 0) > 20000:
            res["warning"] = "one mesh is over 20k triangles; split that group or lower bevels"
    return res


def kit(specs: List[str], out_dir: str, name: str = "Kit", texture: int = 1024, bevel: bool = False,
        blocks: Optional[str] = None, tiling: bool = False, timeout: float = 2400.0) -> Dict[str, Any]:
    paths = [str(Path(p).resolve()) for p in specs]
    missing = [p for p in paths if not Path(p).exists()]
    if missing:
        return {"ok": False, "error": f"not found: {missing}"}
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    args = [str(out)] + paths + ["--name", name, "--texture", str(texture)] + (["--bevel"] if bevel else []) + (["--tiling"] if tiling else [])
    args += ["--blocks", str(Path(blocks).resolve())] if blocks else []
    res = _run_bpy("brick_kit_export.py", args, "KIT_EXPORT_JSON", out, timeout)
    if res.get("ok"):
        res["out_dir"] = str(out)
        if (res.get("px_per_panel_min") or 99) < 24:
            res["texture_warning"] = ("panels get fewer than 24 px: use --tiling (panels repeat, "
                                      "sharp at any size) or raise --texture")
        heavy = [k for k, v in res["props"].items() if v > 2500]
        if heavy:
            res["warning"] = f"over 2,500 triangles: {heavy}; split them or drop detail"
    return res
