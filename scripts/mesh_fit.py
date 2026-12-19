"""mesh-fit: pull a generated mesh's proportions onto the drawn turnaround. Image-to-3D models guess a plausible
body instead of measuring the drawing, so tails come out thinner, legs shorter or a belly lower than drawn.
For each view (front, side, back from sheet-split) the mesh outline is matched elastically to the drawn one and
every vertex moves to where its view says it belongs, at one scale for all views; front and back set left-right,
the side sets front-back, all three set height. A mirrored mesh stays mirrored. UVs stay, so a painted texture
moves with the surface.

Run it after mesh-clean (and ai-paint / mesh-paint if used) and before rig-mesh. Parts that overlap in a view
(stacked tails seen from the side) all move with that view's outline, so compare the three views afterwards.

Usage:
    python forge_cli.py mesh-fit assets/creature/Creature.glb sheets/creature_views/ assets/creature/fit/ --name Creature
Self-check: outline_fit_per_pass should rise in every view (about 0.85 to 0.95 is typical); max_move_of_size
above about 0.08 means the mesh and the sheet disagree on more than proportions.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict

import ai_local_bridge

HERE = Path(__file__).resolve().parent


def fit(mesh: str, views_dir: str, out_dir: str, name: str = "Fitted", iters: int = 2, strength: float = 1.0,
        views: str = None, timeout: float = 1800.0) -> Dict[str, Any]:
    src, vd = Path(mesh).resolve(), Path(views_dir).resolve()
    if not src.is_file():
        return {"ok": False, "error": f"mesh not found: {src}"}
    if not (vd / "view_front.png").is_file():
        return {"ok": False, "error": f"no view_front.png in {vd}; run sheet-split with --names front left back"}
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    runner = ai_local_bridge.find_blender_runner()
    if not runner:
        return {"ok": False, "error": "no headless Blender or bpy found; run forge_cli.py doctor"}
    script = str(HERE / "mesh_fit_bpy.py")
    args = [str(src), str(vd), str(out), name, "--iters", str(iters), "--strength", str(strength)]
    if views:
        args += ["--views", views]
    cmd = ([runner["executable"], "--background", "--python", script, "--"] if runner["kind"] == "blender_cli"
           else [runner["executable"], script]) + args
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(out))
    line = next((l for l in proc.stdout.splitlines() if l.startswith("MESH_FIT_JSON ")), None)
    if not line:
        return {"ok": False, "returncode": proc.returncode, "error": (proc.stderr or proc.stdout)[-800:]}
    report = json.loads(line[len("MESH_FIT_JSON "):])
    report["ok"] = True
    passes = report["outline_fit_per_pass"]
    worse = [v for v in passes[0] if passes[-1].get(v, 0) < passes[0][v] - 0.005]
    if worse:
        report["warning"] = f"outline got worse in {worse}: the sheet's views disagree there; try --strength 0.5"
    elif report["max_move_of_size"] > 0.08:
        report["warning"] = "large moves: check the three views for stretched parts before rigging"
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mesh"); ap.add_argument("views_dir"); ap.add_argument("output_dir")
    ap.add_argument("--name", default="Fitted"); ap.add_argument("--iters", type=int, default=2)
    ap.add_argument("--strength", type=float, default=1.0)
    ap.add_argument("--views", help="comma list from front,back,side; default all")
    a = ap.parse_args()
    print(json.dumps(fit(a.mesh, a.views_dir, a.output_dir, a.name, a.iters, a.strength, a.views), indent=2))
