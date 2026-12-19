"""mesh-clean: heavy AI mesh -> Roblox-ready low-poly mesh with a flat colour palette, headless.

Usage (through the CLI):
  forge_cli.py mesh-clean creature_meshy.glb assets/creature/ --name Creature --tris 7000 --colors 6
Writes <name>.glb, <name>.fbx (palette texture embedded), <name>_palette.png, before.png, after.png and
compare.png (before | after), and prints a JSON report (triangles in/out, palette hex + share per colour).
Untextured meshes (local Hunyuan3D shape only): pass --views-dir with sheet-split's view_front/view_side/
view_back PNGs and each face takes its colour from the view that sees it best, with occlusion checked;
view_fit in the report says how well each view's outline matches the mesh (1.0 = exact).
Self-check: run it on any textured .glb and confirm tris_out <= --tris and compare.png looks like the source.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ai_local_bridge


def _compare(before: Path, after: Path, dst: Path, report: Dict[str, Any]) -> None:
    from PIL import Image, ImageDraw

    a, b = Image.open(before).convert("RGB"), Image.open(after).convert("RGB")
    h = max(a.height, b.height)
    sheet = Image.new("RGB", (a.width + b.width, h + 40), (24, 24, 28))
    sheet.paste(a, (0, 40))
    sheet.paste(b, (a.width, 40))
    d = ImageDraw.Draw(sheet)
    d.text((10, 12), f"before  {report['tris_in']:,} tris", fill=(235, 235, 235))
    d.text((a.width + 10, 12), f"after  {report['tris_out']:,} tris  {report['colours']} colours", fill=(235, 235, 235))
    x = a.width + b.width - 18 * len(report["palette"]) - 10
    for i, hx in enumerate(report["palette"]):
        d.rectangle([x + i * 18, 10, x + i * 18 + 14, 24], fill=hx)
    sheet.save(dst)


def clean(mesh: str, out_dir: str, name: str = "CleanMesh", tris: int = 7000, colors: int = 6,
          symmetry: str = "x+", merge: float = 0.0005, min_island: int = 12, smooth_angle: float = 30.0,
          render: int = 640, views_dir: str = None, palette: str = None, texture_size: int = 1024, timeout: float = 900.0) -> Dict[str, Any]:
    src = Path(mesh).resolve()
    if not src.is_file():
        return {"ok": False, "error": f"mesh not found: {src}"}
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    runner = ai_local_bridge.find_blender_runner()
    if not runner:
        return {"ok": False, "error": "no headless Blender or bpy found; run forge_cli.py doctor"}
    args = [str(src), str(out), "--name", name, "--tris", str(tris), "--colors", str(colors),
            "--symmetry", symmetry, "--merge", str(merge), "--min-island", str(min_island),
            "--smooth-angle", str(smooth_angle), "--render", str(render)]
    if palette:
        args += ["--palette", palette]
    args += ["--texture-size", str(texture_size)]
    if views_dir:
        vd = Path(views_dir).resolve()
        if not vd.is_dir():
            return {"ok": False, "error": f"views folder not found: {vd}"}
        args += ["--views-dir", str(vd)]
    script = str(HERE / "mesh_clean_bpy.py")
    cmd = ([runner["executable"], "--background", "--python", script, "--"] if runner["kind"] == "blender_cli"
           else [runner["executable"], script]) + args
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(out))
    line = next((l for l in proc.stdout.splitlines() if l.startswith("MESH_CLEAN_JSON ")), None)
    if not line:
        return {"ok": False, "returncode": proc.returncode, "error": (proc.stderr or proc.stdout)[-800:]}
    report = json.loads(line[len("MESH_CLEAN_JSON "):])
    if report.get("before") and report.get("after"):
        cmp_png = out / "compare.png"
        _compare(Path(report["before"]), Path(report["after"]), cmp_png, report)
        report["compare"] = str(cmp_png)
    report["ok"] = report["tris_out"] <= tris
    fits = report.get("view_fit", {})
    if fits and min(fits.values()) < 0.5:
        report["warning"] = (f"a view matches the mesh outline poorly ({fits}); its colours may land on the wrong "
                             "parts. Check compare.png, and that the sheet views are orthographic and in one pose")
    if report.get("colour_source") not in ("texture", "views"):
        report["note"] = "the source has no base colour texture, so the palette comes from its material colours"
    if not report["ok"]:
        report["warning"] = f"tris_out {report['tris_out']} is over the budget {tris}"
    return report
