"""ai-paint: local Hunyuan3D-2 Paint (turbo) textures an existing mesh from one reference image, then the
texture is calibrated and snapped to the sheet's palette so it stays flat low-poly colour.

Runs on an 8 GB card (models swap between CPU and GPU, fp16 UNet, a PyTorch stand-in for the compiled
rasterizer, so no CUDA toolkit). About a minute on an RTX 3060 Ti. The painter sees the mesh itself, so it
colours the front well; tail tips seen from behind, ropes and lettering still come out faded or invented:
follow with `mesh-paint` for those parts.

Weights (about 11 GB, once, into HF_HOME): tencent/Hunyuan3D-2 folders hunyuan3d-delight-v2-0 and
hunyuan3d-paint-v2-0-turbo, without hunyuan3d-paint-v2-0-turbo/unet/diffusion_pytorch_model.bin.

Usage:
    python forge_cli.py ai-paint assets/creature/Creature.glb sheets/creature_views/view_front.png assets/creature/ai/ \
        --name Creature --palette "#F2F2EF,#C8202A,#8C1A22,#1E1E1E"
Self-check: palette_share in the report (a colour at 0 means the snap missed it), and <name>_aipaint.glb is
the unsnapped result to compare against.
"""
import json
from pathlib import Path
from typing import Any, Dict

import ai_local_bridge as bridge


def ai_paint(mesh: str, image: str, out_dir: str, name: str = "Model", palette: str = None,
             texture_size: int = 1024, timeout: float = 1800.0) -> Dict[str, Any]:
    src, img = Path(mesh).resolve(), Path(image).resolve()
    for p in (src, img):
        if not p.is_file():
            return {"ok": False, "error": f"not found: {p}"}
    status = bridge.check_tier2_status()
    hy = status["backends"]["hunyuan3d"]
    py = status.get("tier2_python")
    if not (hy.get("ready") and py):
        return {"ok": False, "error": "local Hunyuan3D is not installed; see `forge_cli.py setup-guide`"}
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cmd = [py, str(Path(__file__).with_name("paint_mesh_job.py")), hy["repo_path"], str(src), str(img), str(out),
           name, "--texture-size", str(texture_size)]
    if palette:
        cmd += ["--palette", palette]
    proc = bridge._run_isolated_gpu_job(cmd, min_free_vram_mb=6500, cwd=Path(hy["repo_path"]), timeout_sec=timeout)
    line = next((l for l in proc.stdout.splitlines() if l.startswith("PAINT_MESH_JSON ")), None)
    if proc.returncode != 0 or not line:
        err = (proc.stderr or proc.stdout)[-700:]
        if "local_files_only" in err or "LocalEntryNotFoundError" in err or "snapshot" in err.lower():
            err = ("Hunyuan3D-2 Paint weights are not downloaded (about 11 GB); ask the owner before fetching "
                   "hunyuan3d-delight-v2-0 and hunyuan3d-paint-v2-0-turbo from tencent/Hunyuan3D-2. " + err[-300:])
        return {"ok": False, "error": err}
    report = json.loads(line[len("PAINT_MESH_JSON "):])
    report["ok"] = True
    share = report.get("palette_share", {})
    missing = [k for k, v in share.items() if k.startswith("#") and v == 0]
    if missing:
        report["warning"] = f"no texel snapped to {missing}; check the palette against the reference image"
    report["next"] = f"mesh-paint {report.get('glb', report['raw_glb'])} paint.json {out / 'painted'} --name {name}"
    return report
