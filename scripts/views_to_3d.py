"""views-to-3d: local, free shape from a split turnaround sheet with Hunyuan3D-2mv (front + left + back views).

The output has shape only; colour it with `mesh-clean --views-dir <same views folder>`.
Views come from `sheet-split --names front left back ...`, which keeps one scale and ground line for all views.
"left" is the view where the subject faces image-left, as in Hunyuan's own examples.

Usage:
    python forge_cli.py views-to-3d sheets/creature_views/ assets/creature/ --name Creature
Self-check: the report lists the views used and the face count; `<name>_input_<view>.png` shows each cut-out
the model saw (a background left in, or a body part cut away, shows up there first).
"""
import json
from pathlib import Path
from typing import Any, Dict

import ai_local_bridge as bridge

VIEW_FILES = {"front": ("front",), "left": ("left", "side", "left_side"), "back": ("back",), "right": ("right",)}


def views_to_3d(views_dir: str, out_dir: str, name: str = "Model", steps: int = 50, octree: int = 256,
                seed: int = 12345, tol: float = 14.0, timeout: float = 1500.0) -> Dict[str, Any]:
    vd = Path(views_dir).resolve()
    found = {}
    for key, aliases in VIEW_FILES.items():
        for al in aliases:
            f = vd / f"view_{al}.png"
            if f.is_file():
                found[key] = f
                break
    if "front" not in found:
        return {"ok": False, "error": f"no view_front.png in {vd}; run sheet-split with --names front left back"}
    status = bridge.check_tier2_status()
    hy = status["backends"]["hunyuan3d"]
    py = status.get("tier2_python")
    if not (hy.get("ready") and py):
        return {"ok": False, "error": "local Hunyuan3D is not installed; see `forge_cli.py setup-guide`"}
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    glb = out / f"{name}_shape.glb"
    cmd = [py, str(Path(__file__).with_name("views_to_3d_job.py")), hy["repo_path"], str(glb),
           "--steps", str(steps), "--octree", str(octree), "--seed", str(seed), "--tol", str(tol)]
    for key, f in found.items():
        cmd += [f"--{key}", str(f)]
    proc = bridge._run_isolated_gpu_job(cmd, min_free_vram_mb=5200, cwd=Path(hy["repo_path"]), timeout_sec=timeout)
    line = next((l for l in proc.stdout.splitlines() if l.startswith("VIEWS_TO_3D_JSON ")), None)
    if proc.returncode != 0 or not line:
        return {"ok": False, "error": (proc.stderr or proc.stdout)[-600:]}
    report = json.loads(line[len("VIEWS_TO_3D_JSON "):])
    report["ok"] = True
    report["inputs"] = [str(out / f"{name}_shape_input_{k}.png") for k in report["views"]]
    if len(found) < 3:
        report["warning"] = f"only {', '.join(found)} found; front, left and back give a far better shape"
    report["next"] = f"mesh-clean {glb} {out} --name {name} --views-dir {vd}"
    return report
