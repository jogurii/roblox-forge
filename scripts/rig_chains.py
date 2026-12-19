"""rig-chains: add bone chains (tails, tentacles, ears, wings, hair) with a looping follow-through sway.

Usage (through the CLI):
  forge_cli.py rig-chains assets/creature/Creature_rigged.fbx assets/creature/chains.json assets/creature/rig --name Creature
Input is a rig-mesh FBX (chains are parented to its bones; its skin weights are kept and only vertices within a
chain's radius are re-weighted, each to one chain so neighbouring tails never pull on each other) or a plain mesh
(a Root bone is created). chains.json:
  {"loop": 2.0, "chains": [
    {"name": "Tail", "parent": "Pelvis", "from": [0.5, 0.9, 0.5], "to": [0.5, 1.0, 0.85], "segments": 4,
     "fan": 9, "spread": 150, "fan_axis": "y", "axis": "x", "amp": 18, "period": 1.0, "phase": 0.6},
    {"name": "Ear", "parent": "Head", "from": [0.4, 0.1, 0.9], "to": [0.38, 0.12, 1.0], "segments": 2,
     "mirror": true, "amp": 6, "radius": 0.04}]}
from/to are fractions of the mesh bounding box: x 0..1 left to right, y 0..1 front (-Y) to back, z 0..1 ground
to top. fan makes N copies rotated across `spread` degrees around fan_axis at the start point; mirror makes
_L/_R copies across X. radius (fraction of the bounding-box diagonal, default 0.06) limits which vertices a
chain may move, so a tail does not drag the body with it. Each bone swings on `axis` with amplitude growing toward the tip and a phase lag per
bone, so the motion travels down the chain; copies are offset so nine tails never move in lockstep.
Before any bone is made, every chain copy must run along real geometry (70% of points within its radius of
the surface), otherwise nothing is written and the report names the chain: nine tail chains on a model with no
tails are refused. --force skips that check for parts that are real but thinner than the radius.
"rest_turn": {"toward": [0, 1, 0], "deg": 20} on a chain swings it about its start toward that direction and
keeps the result as the new rest shape (the _R copy of a mirrored chain turns toward the mirrored direction):
it fans tails that overlap in one view without remodelling.
"remove_bones": ["bone_11"] at the top level deletes a rig-mesh bone and its children first (UniRig gives nine
tails one shared chain); their vertices are re-weighted. A texture that lost its path in the input FBX is
relinked from --texture or a PNG of the same name next to the input or in a sibling folder.
Writes <name>.fbx and sway.png (three frames of the loop). Self-check: sway.png shows the chains in three
different positions with no torn or stretched faces. Vertices automatic (heat) weights miss get a smooth
blend of their three nearest bones; when heat weighting fails on most of the mesh, every vertex is blended
that way (reported as distance_weighted_vertices).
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


def add_chains(mesh: str, chains_json: str, out_dir: str, name: str = "ChainRig", render: int = 420,
               force: bool = False, texture: str = None, timeout: float = 900.0) -> Dict[str, Any]:
    src, spec = Path(mesh).resolve(), Path(chains_json).resolve()
    for p in (src, spec):
        if not p.is_file():
            return {"ok": False, "error": f"file not found: {p}"}
    try:
        chains = json.loads(spec.read_text(encoding="utf-8")).get("chains")
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"chains file is not valid JSON: {exc}"}
    if not chains:
        return {"ok": False, "error": "chains file has no 'chains' list"}
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    runner = ai_local_bridge.find_blender_runner()
    if not runner:
        return {"ok": False, "error": "no headless Blender or bpy found; run forge_cli.py doctor"}
    script = str(HERE / "rig_chains_bpy.py")
    args = [str(src), str(spec), str(out), name, str(render)] + (["--force"] if force else [])
    if texture:
        args += ["--texture", str(Path(texture).resolve())]
    cmd = ([runner["executable"], "--background", "--python", script, "--"] if runner["kind"] == "blender_cli"
           else [runner["executable"], script]) + args
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(out))
    line = next((l for l in proc.stdout.splitlines() if l.startswith("RIG_CHAINS_JSON ")), None)
    if not line:
        return {"ok": False, "returncode": proc.returncode, "error": (proc.stderr or proc.stdout)[-800:]}
    report = json.loads(line[len("RIG_CHAINS_JSON "):])
    lost = [t["image"] for t in report.get("relinked_textures", []) if not t["file"]]
    unsure = [t for t in report.get("relinked_textures", []) if t.get("other_candidates")]
    if unsure:
        report["warning"] = (f"several PNGs named {unsure[0]['image']} were found; used the newest "
                             f"({unsure[0]['file']}). Pass --texture if that is not the mesh's own texture")
    if lost:
        report["warning"] = (f"texture {', '.join(lost)} has no pixels and no PNG of that name was found; the FBX will "
                             "be untextured. Pass --texture <palette.png>")
    if report.get("refused"):
        names = ", ".join(c["chain"] for c in report["missing"])
        return {"ok": False, "coverage": report["coverage"],
                "error": (f"no geometry along {names}: the model has no part there. Recount the parts on the approved "
                          "sheet (body plan) and fix from/to, or drop the chain. --force only if the part is real "
                          "but thin, e.g. a whisker.")}
    stills = [Path(p) for p in report.pop("stills", [])]
    if stills and all(p.is_file() for p in stills):
        from PIL import Image

        ims = [Image.open(p).convert("RGB") for p in stills]
        sheet = Image.new("RGB", (sum(i.width for i in ims), ims[0].height))
        x = 0
        for im in ims:
            sheet.paste(im, (x, 0))
            x += im.width
        sheet.save(out / "sway.png")
        for p in stills:
            p.unlink()
        report["sway"] = str(out / "sway.png")
    report["ok"] = True
    if report.get("heat_weighted_share", 1) < 0.5:
        report["warning"] = ("automatic weights failed on most of the mesh, so all of it uses distance blending; "
                             "check sway.png for stretched areas near the chain roots")
    return report
