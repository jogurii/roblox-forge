"""
voice_forge: character voices for game NPCs.

  babble   cozy vowel-blip "speech" made in code (no real voice, works in every language): text -> wav
  toonify  make any voice clip toony: pitch and voice size (formants) up together, brighter, a bit faster
  lines    Chatterbox (Resemble AI, MIT licence) performs a list of lines in a character's reference voice,
           N takes each, plus a listening page. Runs in its own venv (<AI dir>/.venv_tts); Chatterbox's
           inaudible AI watermark (Perth) stays on.

Characters file (JSON): {"pip": {"f0": 520, "speed": 1.15, "density": 2.2, "seed": 3,
                                  "voice_ref": "voices/pip_ref.wav", "exaggeration": 0.9, "cfg": 0.35}}
Lines file (JSON):      [{"name": "pip_hello", "character": "pip", "text": "Hey, you made it!"}]

Usage:
  python forge_cli.py voice-babble "Hey, you made it!" out.wav --f0 520 [--speed 1.15 --density 2.2 --seed 3]
  python forge_cli.py voice-toonify in.wav out.wav [--pitch 1.33 --tempo 1.08]
  python forge_cli.py voice-lines lines.json characters.json out_dir [--takes 2]
Self-check: python voice_forge.py --self-test
Notes: F5-TTS weights are non-commercial (tests only). Never clone a real person's voice without consent; build
reference voices from Chatterbox output + toonify, or from a consenting voice actor.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from scipy import signal

SR = 44100
VOWELS = {"a": (850, 1250, 2600), "e": (420, 2200, 2900), "i": (320, 2700, 3300), "o": (520, 900, 2500), "u": (360, 820, 2400)}


# ---------------------------------------------------------------- babble
def _blip(vowel: str, pitch: float, dur: float, rng: np.random.Generator) -> np.ndarray:
    n = max(64, int(dur * SR))
    t = np.arange(n) / SR
    contour = pitch * (1 + 0.12 * np.sin(np.pi * t / dur) * rng.choice([1, -1]))   # small bounce up or down
    phase = 2 * np.pi * np.cumsum(contour) / SR
    src = signal.sawtooth(phase) * 0.6 + np.sin(phase) * 0.4
    y = np.zeros(n)
    for k, fr in enumerate(VOWELS[vowel]):
        bw = 90 + 40 * k
        sos = signal.butter(2, [max(60, fr - bw) / (SR / 2), min(SR / 2 - 100, fr + bw) / (SR / 2)], "bandpass", output="sos")
        y += signal.sosfilt(sos, src) * (1.0, 0.55, 0.25)[k]
    att, rel = min(n // 4, int(0.008 * SR)), min(n // 2, int(0.03 * SR))
    env = np.ones(n)
    if att > 1:
        env[:att] = np.linspace(0, 1, att)
    if rel > 1:
        env[-rel:] = np.linspace(1, 0, rel)
    click = signal.sosfilt(signal.butter(2, [2500 / (SR / 2), 7000 / (SR / 2)], "bandpass", output="sos"),
                           rng.standard_normal(n)) * np.exp(-t * 300) * 0.25
    return (y + click) * env


def babble(text: str, f0: float = 400.0, speed: float = 1.0, density: float = 2.2, seed: int = 3) -> np.ndarray:
    """One vowel blip per ~`density` letters, pitched around f0, pauses at punctuation. Returns mono float audio."""
    rng = np.random.default_rng(seed)
    parts: List[np.ndarray] = []
    for w in text.split():
        letters = [c for c in w.lower() if c.isalpha()]
        vs = [c for c in letters if c in VOWELS] or ["a"]
        lift = 1.15 if w.endswith(("!", "?")) else 1.0
        for i in range(max(1, round(len(letters) / density))):
            parts += [_blip(vs[i % len(vs)], f0 * rng.uniform(0.92, 1.12) * lift, rng.uniform(0.065, 0.09) / speed, rng),
                      np.zeros(int(0.018 * SR / speed))]
        pause = 0.2 if w[-1] in ".!?" else (0.1 if w[-1] in ",;:" else 0.04)
        parts.append(np.zeros(int(pause * SR / speed)))
    y = np.concatenate(parts) if parts else np.zeros(SR // 10)
    return y / (np.abs(y).max() + 1e-9) * 0.85


def babble_to_file(text: str, out: str, **kw) -> Dict[str, Any]:
    import sfx_post
    y = babble(text, **kw)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sfx_post.write_wav(Path(out), y, SR)
    return {"output": out, "dur_s": round(len(y) / SR, 2)}


# ---------------------------------------------------------------- toonify
def toonify(src: str, out: str, pitch: float = 1.33, tempo: float = 1.08) -> Dict[str, Any]:
    """Pitch + formants up together (sounds like a small animated character, not a sped-up adult)."""
    import sfx_forge
    ff = sfx_forge._find_ffmpeg()
    if not ff:
        raise RuntimeError("ffmpeg not found")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    af = (f"rubberband=pitch={pitch}:formant=shifted:tempo={tempo},equalizer=f=3500:t=q:w=1:g=3,"
          f"equalizer=f=200:t=q:w=1:g=-3,loudnorm=I=-16:TP=-1.5")
    r = subprocess.run([ff, "-y", "-loglevel", "error", "-i", src, "-af", af, "-ar", str(SR), out],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg toonify failed (needs an ffmpeg build with rubberband): " + r.stderr[-300:])
    return {"output": out, "pitch": pitch, "tempo": tempo}


# ---------------------------------------------------------------- lines (Chatterbox)
RUNNER = r'''
import json, os, sys
spec = json.load(open(sys.argv[1], encoding="utf-8"))
import torch, torchaudio as ta
from chatterbox.tts import ChatterboxTTS
m = ChatterboxTTS.from_pretrained(device="cuda" if torch.cuda.is_available() else "cpu")
res = []
for j, job in enumerate(spec["jobs"]):
    files = []
    for k in range(spec["takes"]):
        torch.manual_seed(spec["seed"] + 101 * j + k)
        kw = {"exaggeration": job["exaggeration"], "cfg_weight": job["cfg"]}
        if job.get("voice_ref"):
            kw["audio_prompt_path"] = job["voice_ref"]
        wav = m.generate(job["text"], **kw)
        peak = float(wav.abs().max())
        if peak > 0.89:
            wav = wav * (0.89 / peak)   # Chatterbox can exceed full scale: keep -1 dBFS headroom
        p = os.path.join(spec["out"], f"{job['name']}_{k + 1}.wav"); ta.save(p, wav, m.sr); files.append(p)
    res.append({"name": job["name"], "files": files}); print("done", job["name"], flush=True)
print("@@RESULT@@" + json.dumps(res))
'''


def find_tts_python() -> Optional[Path]:
    import ai_local_bridge
    base = ai_local_bridge._ai_paths()["base"]
    for p in (base / ".venv_tts" / "Scripts" / "python.exe", base / ".venv_tts" / "bin" / "python"):
        if p.exists():
            return p
    return None


def lines(lines_path: str, characters_path: str, out_dir: str, takes: int = 2, seed: int = 7,
          timeout_sec: float = 3600.0) -> Dict[str, Any]:
    import ai_local_bridge
    import sfx_post
    py = find_tts_python()
    if not py:
        raise RuntimeError("No <AI dir>/.venv_tts with chatterbox-tts found (see voice_forge.py docstring / tier2 guide)")
    chars = json.loads(Path(characters_path).read_text(encoding="utf-8"))
    base_dir = Path(characters_path).resolve().parent
    jobs = []
    for ln in json.loads(Path(lines_path).read_text(encoding="utf-8")):
        c = chars.get(ln.get("character", ""), {})
        ref = c.get("voice_ref")
        if ref and not Path(ref).is_absolute():
            ref = str(base_dir / ref)
        jobs.append({"name": ln["name"], "text": ln["text"], "voice_ref": ref,
                     "exaggeration": float(ln.get("exaggeration", c.get("exaggeration", 0.6))),
                     "cfg": float(ln.get("cfg", c.get("cfg", 0.4)))})
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    spec, runner = out / "_voice_jobs.json", out / "_voice_runner.py"
    spec.write_text(json.dumps({"jobs": jobs, "takes": takes, "seed": seed, "out": str(out)}), encoding="utf-8")
    runner.write_text(RUNNER, encoding="utf-8")
    try:
        proc = ai_local_bridge._run_isolated_gpu_job([str(py), str(runner), str(spec)], min_free_vram_mb=3500,
                                                     timeout_sec=timeout_sec)
    finally:
        for f in (spec, runner):
            if f.exists():
                f.unlink()
    line = [l for l in proc.stdout.splitlines() if l.startswith("@@RESULT@@")]
    if proc.returncode != 0 or not line:
        raise RuntimeError("Chatterbox failed: " + proc.stderr[-800:] + (
            "\nHint: 'pkg_resources' missing -> install 'setuptools<81' into .venv_tts (Perth watermarker needs it)."
            if "pkg_resources" in proc.stderr or "NoneType" in proc.stderr else ""))
    res = json.loads(line[-1][len("@@RESULT@@"):])
    notes = {Path(f).name: next(j["text"][:110] for j in jobs if j["name"] == r["name"]) for r in res for f in r["files"]}
    page = sfx_post.build_audition_page(out, notes=notes, title=f"Voice lines: {out.name}")
    return {"out_dir": str(out), "files": sum(len(r["files"]) for r in res), "page": str(page),
            "licence": "Chatterbox (MIT); outputs carry Perth AI watermark"}


def _selftest() -> None:
    y = babble("Hey, you made it! Okay.", f0=500, seed=1)
    assert 0.5 < len(y) / SR < 4.0 and np.isfinite(y).all() and np.abs(y).max() <= 0.86
    fast = babble("Hey, you made it! Okay.", f0=500, speed=2.6, density=1.1, seed=1)   # very short blips must not crash
    assert np.isfinite(fast).all()
    assert len(babble("Hi.", f0=300)) < len(babble("Hello there, my good friend.", f0=300))
    print(json.dumps({"selftest": "ok"}))


if __name__ == "__main__":
    if {"--self-test", "--selftest"} & set(sys.argv):
        _selftest()
