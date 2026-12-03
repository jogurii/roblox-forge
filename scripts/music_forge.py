"""
music_forge: original instrumental game music with ACE-Step 1.5 (MIT licence), run locally in its own venv.

Install (once, all on the AI drive; nothing on C:):
  git clone https://github.com/ACE-Step/ACE-Step-1.5.git <ROBLOX_FORGE_AI_DIR>/repos/ACE-Step-1.5
  cd there; set UV_CACHE_DIR / UV_PYTHON_INSTALL_DIR / HF_HOME to the AI drive; `uv sync`
  Models (~10 GB) download into the repo's checkpoints/ on first use.

Jobs JSON: [{"name": "hub_theme", "caption": "...", "bpm": 120, "key": "C Major", "duration": 60}, ...]
Usage: python forge_cli.py music jobs.json out_dir [--takes 2] [--steps 8] [--seed 1234]
Each take -> out_dir/<name>_<k>.wav (stereo, 48 kHz from the model) + listening page. Loop them with `sfx-loop --bpm --bars`.
Prompting: describe style, instruments, tempo, key and mood; never name another game, franchise or composer.
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List

RUNNER = r'''
import json, os, sys, glob, shutil
spec = json.load(open(sys.argv[1], encoding="utf-8"))
root = spec["repo"]; sys.path.insert(0, root); os.chdir(root)
from acestep.handler import AceStepHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music
h = AceStepHandler()
msg, ok = h.initialize_service(project_root=root, config_path=spec.get("model", "acestep-v15-turbo"), device="auto",
                               offload_to_cpu=spec.get("offload", True))
if not ok:
    print("@@ERROR@@" + str(msg)); sys.exit(2)
out = spec["out"]; res = []
for j, job in enumerate(spec["jobs"]):
    tmp = os.path.join(out, "_tmp_" + job["name"]); os.makedirs(tmp, exist_ok=True)
    p = GenerationParams(task_type="text2music", caption=job["caption"], lyrics="[Instrumental]", instrumental=True,
                         bpm=job.get("bpm"), keyscale=job.get("key", ""), timesignature=str(job.get("timesig", "4")),
                         duration=float(job.get("duration", 60)), inference_steps=int(spec.get("steps", 8)),
                         seed=spec["seed"] + j, thinking=False, use_cot_metas=False, use_cot_caption=False,
                         use_cot_language=False)
    c = GenerationConfig(batch_size=spec["takes"], use_random_seed=False,
                         seeds=[spec["seed"] + 100 * j + k for k in range(spec["takes"])], audio_format="wav")
    r = generate_music(h, None, p, c, save_dir=tmp)
    if not r.success:
        print("@@ERROR@@" + str(r.error)); sys.exit(3)
    files = []
    for k, a in enumerate(r.audios):
        src = a.get("path") or a.get("audio_path")
        dst = os.path.join(out, f"{job['name']}_{k + 1}.wav"); shutil.move(src, dst); files.append(dst)
    shutil.rmtree(tmp, ignore_errors=True)
    res.append({"name": job["name"], "files": files}); print("done", job["name"], flush=True)
print("@@RESULT@@" + json.dumps(res))
'''


def find_acestep() -> Dict[str, Any]:
    import ai_local_bridge
    repo = ai_local_bridge._ai_paths()["local_ai"] / "ACE-Step-1.5"
    py = repo / ".venv" / "Scripts" / "python.exe"
    if not py.exists():
        py = repo / ".venv" / "bin" / "python"
    return {"repo": repo, "python": py, "ready": repo.is_dir() and py.exists()}


def generate(jobs_path: str, out_dir: str, takes: int = 2, steps: int = 8, seed: int = 1234,
             timeout_sec: float = 7200.0) -> Dict[str, Any]:
    import ai_local_bridge
    import sfx_post
    env = find_acestep()
    if not env["ready"]:
        raise RuntimeError(f"ACE-Step 1.5 not installed at {env['repo']} (see music_forge.py docstring)")
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    jobs: List[Dict[str, Any]] = json.loads(Path(jobs_path).read_text(encoding="utf-8-sig"))
    spec = out / "_music_jobs.json"
    runner = out / "_music_runner.py"
    spec.write_text(json.dumps({"repo": str(env["repo"]), "out": str(out), "jobs": jobs, "takes": takes,
                                "steps": steps, "seed": seed}), encoding="utf-8")
    runner.write_text(RUNNER, encoding="utf-8")
    t0 = time.time()
    try:
        proc = ai_local_bridge._run_isolated_gpu_job([str(env["python"]), str(runner), str(spec)],
                                                     min_free_vram_mb=3500, cwd=env["repo"], timeout_sec=timeout_sec)
    finally:
        for f in (spec, runner):
            if f.exists():
                f.unlink()
    line = [l for l in proc.stdout.splitlines() if l.startswith("@@RESULT@@")]
    if proc.returncode != 0 or not line:
        err = [l for l in proc.stdout.splitlines() if l.startswith("@@ERROR@@")]
        raise RuntimeError(f"ACE-Step failed: {(err[-1] if err else proc.stderr[-800:])}")
    res = json.loads(line[-1][len("@@RESULT@@"):])
    notes = {Path(f).name: next(j["caption"][:120] for j in jobs if j["name"] == r["name"]) for r in res for f in r["files"]}
    page = sfx_post.build_audition_page(out, notes=notes, title=f"Music takes: {out.name}")
    return {"out_dir": str(out), "tracks": sum(len(r["files"]) for r in res), "seconds": round(time.time() - t0, 1),
            "licence": "ACE-Step 1.5 (MIT): commercial use allowed", "page": str(page)}
