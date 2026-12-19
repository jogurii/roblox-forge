"""mesh-paint: paint parts of a textured mesh by rule where projection from the sheet cannot be trusted.

Rules in one JSON, coordinates as fractions of the mesh's box (x left to right, y front to back, z up):
  chains[].tip   colour the far end of each chain (tails, ears) with a toothed edge; same entries as rig-chains
  bands[]        twisted stripes on a ring such as a rope collar or a strap
  decals[]       an image laid on the front-facing surface inside a box (a charm, a badge, an emblem)
--grid renders front and side views with lines every 0.1 of the box, for reading those numbers.

Example:
  python mesh_paint.py assets/creature/Creature.glb paint.json assets/creature/painted --name Creature
  python mesh_paint.py assets/creature/Creature.glb - assets/creature/grid --grid
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict

HERE = Path(__file__).resolve().parent

import ai_local_bridge


def paint(mesh: str, spec: str, out_dir: str, name: str = "Painted", grid: bool = False,
          timeout: float = 900.0) -> Dict[str, Any]:
    src = Path(mesh).resolve()
    if not src.is_file():
        return {"ok": False, "error": f"mesh not found: {src}"}
    if not grid and not Path(spec).is_file():
        return {"ok": False, "error": f"paint spec not found: {spec}"}
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    runner = ai_local_bridge.find_blender_runner()
    if not runner:
        return {"ok": False, "error": "no headless Blender or bpy found; run forge_cli.py doctor"}
    script = str(HERE / "mesh_paint_bpy.py")
    args = [str(src), str(Path(spec).resolve()) if not grid else "-", str(out), name] + (["--grid"] if grid else [])
    cmd = ([runner["executable"], "--background", "--python", script, "--"] if runner["kind"] == "blender_cli"
           else [runner["executable"], script]) + args
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(out))
    line = next((l for l in proc.stdout.splitlines() if l.startswith("MESH_PAINT_JSON ")), None)
    if not line:
        return {"ok": False, "returncode": proc.returncode, "error": (proc.stderr or proc.stdout)[-800:]}
    report = json.loads(line[len("MESH_PAINT_JSON "):])
    report["ok"] = True
    empty = [k for part in ("tip_texels", "band_texels", "decal_texels")
             for k, v in report.get(part, {}).items() if v == 0]
    if empty:
        report["ok"] = False
        report["warning"] = f"nothing painted for {empty}: check their numbers against the --grid views"
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mesh"); ap.add_argument("spec"); ap.add_argument("output_dir")
    ap.add_argument("--name", default="Painted"); ap.add_argument("--grid", action="store_true")
    a = ap.parse_args()
    print(json.dumps(paint(a.mesh, a.spec, a.output_dir, a.name, a.grid), indent=2))
