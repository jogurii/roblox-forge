"""mesh-reshape: correct part proportions the outline fit cannot see, and lower the triangle count for bigger
flat facets without losing the painted texture.

Image-to-3D keeps the outline but redraws what is inside it: a cartoon head comes out narrow and realistic,
cheeks flat. Compare the sheet and the mesh on the same grid (the sheet with `sheet-split`, the mesh with
`mesh-paint - --grid`), then scale those parts. Coordinates are fractions of the mesh's box (x left to right,
y front to back, z up), as in mesh-paint.

Spec:
  {"regions": [{"name": "head", "center": [0.5, 0.14, 0.62], "half": [0.2, 0.2, 0.24],
                "scale": [1.28, 1.0, 1.06], "pivot": [0.5, 0.16, 0.55], "core": 0.55}],
   "tris": 3000, "symmetric": true, "texture_size": 1024}
A region is an ellipsoid (center, half sizes); vertices inside `core` of it move fully, the rest fade out.
"tris" decimates a copy, gives it fresh UVs and bakes the old colours onto it (decimating a textured mesh
directly tears the texture at its UV seams).

Usage:
    python forge_cli.py mesh-reshape assets/creature/fit/Creature.glb reshape.json assets/creature/shaped/ --name Creature
Self-check: vertices_moved per region (0 means the box missed the part), tris_out, and the same-height
comparison with the sheet in front, side, back, 3/4 and top.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict

import ai_local_bridge

HERE = Path(__file__).resolve().parent


def reshape(mesh: str, spec: str, out_dir: str, name: str = "Reshaped", timeout: float = 1800.0) -> Dict[str, Any]:
    src, sp = Path(mesh).resolve(), Path(spec).resolve()
    for p in (src, sp):
        if not p.is_file():
            return {"ok": False, "error": f"not found: {p}"}
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    runner = ai_local_bridge.find_blender_runner()
    if not runner:
        return {"ok": False, "error": "no headless Blender or bpy found; run forge_cli.py doctor"}
    script = str(HERE / "mesh_reshape_bpy.py")
    args = [str(src), str(sp), str(out), name]
    cmd = ([runner["executable"], "--background", "--python", script, "--"] if runner["kind"] == "blender_cli"
           else [runner["executable"], script]) + args
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(out))
    line = next((l for l in proc.stdout.splitlines() if l.startswith("MESH_RESHAPE_JSON ")), None)
    if not line:
        return {"ok": False, "returncode": proc.returncode, "error": (proc.stderr or proc.stdout)[-800:]}
    report = json.loads(line[len("MESH_RESHAPE_JSON "):])
    report["ok"] = True
    missed = [k for k, v in report.get("vertices_moved", {}).items() if v == 0]
    if missed:
        report["ok"] = False
        report["warning"] = f"no vertices inside {missed}: check center and half against the --grid views"
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mesh"); ap.add_argument("spec"); ap.add_argument("output_dir")
    ap.add_argument("--name", default="Reshaped")
    a = ap.parse_args()
    print(json.dumps(reshape(a.mesh, a.spec, a.output_dir, a.name), indent=2))
