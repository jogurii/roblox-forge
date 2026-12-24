"""
music_forge: original instrumental game music with ACE Music, through the optional local-ai-forge skill.

Jobs JSON: [{"name": "hub_theme", "caption": "...", "bpm": 120, "key": "C Major", "duration": 60}, ...]
Usage: python forge_cli.py music jobs.json out_dir [--takes 2] [--seed 1234] [--where pc|colab]
Each take -> out_dir/<name>_<k>.wav (stereo, 48 kHz from the model) + listening page. Loop them with `sfx-loop --bpm --bars`.
Prompting: describe style, instruments, tempo, key and mood; never name another game, franchise or composer.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def generate(jobs_path: str, out_dir: str, takes: int = 2, seed: int = 1234, where: str = "pc") -> Dict[str, Any]:
    import ai_local_bridge
    import local_ai_forge
    import sfx_post
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    jobs, notes = [], {}
    for j in json.loads(Path(jobs_path).read_text(encoding="utf-8-sig")):
        extra = [f"{j['bpm']} BPM"] if j.get("bpm") else []
        extra += [j["key"]] if j.get("key") else []
        jobs.append({"name": j["name"], "kind": "music", "prompt": ", ".join(["Instrumental, no vocals. " + j["caption"], *extra]),
                     "duration": j.get("duration", 60), "takes": takes, "seed": seed})
        notes.update({f"{j['name']}_{k + 1}.wav": j["caption"][:120] for k in range(takes)})
    res = local_ai_forge.run(jobs, out, where, ai_local_bridge._ai_paths()["base"] / "gpu_slot.lock")
    page = sfx_post.build_audition_page(out, notes=notes, title=f"Music takes: {out.name}")
    return {"out_dir": str(out), "tracks": len(res["files"]), "minutes": res["minutes"], "model": res["models"][0],
            "licence": "; ".join(res["licence"].values()), "page": str(page)}
