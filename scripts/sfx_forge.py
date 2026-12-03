#!/usr/bin/env python3
"""
sfx_forge.py — Mixed Tier 1 / Tier 2 Game Sound Effects Generator for Roblox.
Part of RobloxForge v2.0 (local zero-credit toolkit).

Modes:
  - tier1 (Zero GPU / Zero Downloads): Pure NumPy + SciPy procedural synth -> normalized WAV/OGG/MP3 via ffmpeg.
  - tier2 (Local AI, opt-in only): Stable Audio Open 1.0 (diffusers) inside `.venv_ai` (CUDA GPU).
          Stability AI Community Licence: commercial use OK under USD 1M yearly revenue.
  - auto  (Default): Tier 1 procedural synth (commercial-safe). Tier 2 runs only with `--mode tier2`.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from scipy import signal

SAMPLE_RATE = 44100

SFX_PRESETS = (
    "coin",
    "click",
    "hit",
    "explosion",
    "whoosh",
    "laser",
    "powerup",
    "boss_slam",
    "roar",
    "shine",
    "error",
)


def _find_ffmpeg() -> Optional[str]:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    winget_glob = Path.home() / "AppData/Local/Microsoft/WinGet/Packages"
    if winget_glob.is_dir():
        for p in winget_glob.rglob("ffmpeg.exe"):
            return str(p)
    return None


def _env_ad(n: int, attack_s: float, sr: int = SAMPLE_RATE, curve: float = 2.0) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / sr
    atk_n = max(1, int(attack_s * sr))
    env = np.ones(n, dtype=np.float64)
    if atk_n < n:
        env[:atk_n] = np.linspace(0.0, 1.0, atk_n)
        decay_t = np.linspace(0.0, 1.0, n - atk_n)
        env[atk_n:] = np.power(np.clip(1.0 - decay_t, 0.0, 1.0), curve)
    else:
        env = np.linspace(0.0, 1.0, n)
    return env * np.exp(-0.4 * t)


def _bandpass(x: np.ndarray, low_hz: float, high_hz: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    nyq = sr * 0.5
    lo = max(20.0, min(low_hz, nyq - 200.0)) / nyq
    hi = max(lo + 0.01, min(high_hz, nyq - 50.0)) / nyq
    sos = signal.butter(4, [lo, hi], btype="bandpass", output="sos")
    return signal.sosfilt(sos, x)


def _lowpass(x: np.ndarray, cutoff_hz: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    nyq = sr * 0.5
    wc = max(20.0, min(cutoff_hz, nyq - 50.0)) / nyq
    sos = signal.butter(4, wc, btype="lowpass", output="sos")
    return signal.sosfilt(sos, x)


def _sweep(f0: float, f1: float, dur: float, wave_type: str = "sine", sr: int = SAMPLE_RATE) -> np.ndarray:
    n = max(64, int(dur * sr))
    t = np.linspace(0.0, dur, n, endpoint=False)
    freqs = np.linspace(f0, f1, n)
    phase = 2.0 * np.pi * np.cumsum(freqs) / sr
    if wave_type == "square":
        return np.sign(np.sin(phase))
    if wave_type == "saw":
        return signal.sawtooth(phase)
    if wave_type == "tri":
        return signal.sawtooth(phase, width=0.5)
    return np.sin(phase)


def synthesize_preset(preset: str, duration: Optional[float] = None, pitch_mult: float = 1.0, seed: Optional[int] = None) -> np.ndarray:
    """Synthesize a crisp, punchy Roblox game SFX waveform (float64 mono in [-1, 1])."""
    if preset not in SFX_PRESETS:
        raise ValueError(f"Unknown SFX preset {preset!r}. Choose from {SFX_PRESETS}")

    rng = np.random.default_rng(seed)
    sr = SAMPLE_RATE

    if preset == "coin":
        dur = duration or 0.42
        n1 = int(0.08 * sr)
        n2 = max(128, int((dur - 0.08) * sr))
        t1 = np.arange(n1) / sr
        t2 = np.arange(n2) / sr
        a = (np.sin(2 * np.pi * 987.77 * pitch_mult * t1) + 0.25 * np.sin(4 * np.pi * 987.77 * pitch_mult * t1)) * _env_ad(n1, 0.004, sr, 1.4)
        b = (np.sin(2 * np.pi * 1318.51 * pitch_mult * t2) + 0.30 * np.sin(4 * np.pi * 1318.51 * pitch_mult * t2)) * _env_ad(n2, 0.004, sr, 2.2)
        wav = np.concatenate([a, b])

    elif preset == "click":
        dur = duration or 0.09
        n = int(dur * sr)
        tone = _sweep(1450 * pitch_mult, 680 * pitch_mult, dur, "tri", sr)
        noise = _bandpass(rng.standard_normal(n), 1800, 5500, sr) * 0.35
        wav = (tone * 0.75 + noise) * _env_ad(n, 0.002, sr, 3.2)

    elif preset == "hit":
        dur = duration or 0.28
        n = int(dur * sr)
        thud = _sweep(210 * pitch_mult, 52 * pitch_mult, dur, "sine", sr) * 0.85
        crack = _bandpass(rng.standard_normal(n), 450, 3800, sr) * _env_ad(n, 0.002, sr, 4.5) * 0.65
        wav = np.tanh((thud * _env_ad(n, 0.002, sr, 2.5) + crack) * 1.6)

    elif preset == "explosion":
        dur = duration or 1.15
        n = int(dur * sr)
        sub = _sweep(120 * pitch_mult, 28 * pitch_mult, dur, "sine", sr) * _env_ad(n, 0.005, sr, 1.8)
        rumble = _lowpass(rng.standard_normal(n), 420, sr) * _env_ad(n, 0.008, sr, 2.0)
        debris = _bandpass(rng.standard_normal(n), 600, 3200, sr) * _env_ad(n, 0.004, sr, 3.5) * 0.45
        wav = np.tanh((sub * 0.9 + rumble * 1.1 + debris) * 1.45)

    elif preset == "whoosh":
        dur = duration or 0.45
        n = int(dur * sr)
        noise = rng.standard_normal(n)
        # Rising then falling bandpass sweep via windowed slices
        low = _lowpass(noise, 1900 * pitch_mult, sr)
        hi = _bandpass(noise, 900 * pitch_mult, 4600 * pitch_mult, sr)
        t = np.linspace(0.0, 1.0, n)
        belly = np.sin(np.pi * t) ** 1.6
        wav = (low * 0.55 + hi * 0.55) * belly

    elif preset == "laser":
        dur = duration or 0.34
        n = int(dur * sr)
        beam = _sweep(1800 * pitch_mult, 190 * pitch_mult, dur, "saw", sr)
        harm = _sweep(3600 * pitch_mult, 380 * pitch_mult, dur, "sine", sr) * 0.4
        wav = _lowpass(beam + harm, 4800, sr) * _env_ad(n, 0.003, sr, 1.8)

    elif preset == "powerup":
        dur = duration or 0.72
        notes = [523.25, 659.25, 783.99, 1046.50, 1318.51]
        seg_dur = dur / len(notes)
        segs = []
        for idx, freq in enumerate(notes):
            sn = max(64, int(seg_dur * sr))
            st = np.arange(sn) / sr
            f = freq * pitch_mult
            tone = np.sin(2 * np.pi * f * st) * 0.75 + np.sin(2 * np.pi * f * 2.0 * st) * 0.25
            curve = 1.2 if idx < len(notes) - 1 else 2.2
            segs.append(tone * _env_ad(sn, 0.004, sr, curve))
        wav = np.concatenate(segs)

    elif preset == "boss_slam":
        dur = duration or 0.95
        n = int(dur * sr)
        # Heavy monster drop + shockwave crunch + sub-bass boom
        drop = _sweep(190 * pitch_mult, 32 * pitch_mult, dur, "sine", sr) * _env_ad(n, 0.004, sr, 1.5)
        grit = _lowpass(rng.standard_normal(n), 700, sr) * _env_ad(n, 0.003, sr, 2.2)
        metallic = _bandpass(_sweep(520 * pitch_mult, 140 * pitch_mult, dur * 0.5, "saw", sr), 280, 2200, sr)
        metallic_pad = np.pad(metallic * _env_ad(len(metallic), 0.002, sr, 2.8), (0, max(0, n - len(metallic))))[:n]
        wav = np.tanh((drop * 1.1 + grit * 0.95 + metallic_pad * 0.5) * 1.55)

    elif preset == "roar":
        dur = duration or 1.25
        n = int(dur * sr)
        t = np.arange(n) / sr
        growl_f = (145 - 55 * (t / dur)) * pitch_mult + 18 * np.sin(2 * np.pi * 24 * t)
        phase = 2 * np.pi * np.cumsum(growl_f) / sr
        vocal = signal.sawtooth(phase) * 0.6 + np.sin(phase * 0.5) * 0.5
        breath = _bandpass(rng.standard_normal(n), 320, 2400, sr) * 0.55
        env = np.sin(np.pi * np.linspace(0, 1, n)) ** 0.75
        wav = np.tanh(_lowpass(vocal + breath, 2600, sr) * env * 1.4)

    elif preset == "shine":
        dur = duration or 0.68
        n = int(dur * sr)
        t = np.arange(n) / sr
        sparkle = np.zeros(n, dtype=np.float64)
        for mult, amp, ph in [(1.0, 0.45, 0.0), (1.5, 0.35, 0.06), (2.0, 0.3, 0.12), (3.0, 0.2, 0.18)]:
            idx0 = int(ph * sr)
            if idx0 < n:
                rem = n - idx0
                st = np.arange(rem) / sr
                f = 1174.66 * mult * pitch_mult
                sparkle[idx0:] += np.sin(2 * np.pi * f * st) * amp * _env_ad(rem, 0.01, sr, 2.1)
        wav = sparkle

    else:  # error
        dur = duration or 0.32
        n1 = int(dur * 0.45 * sr)
        n2 = max(64, int(dur * 0.55 * sr))
        t1 = np.arange(n1) / sr
        t2 = np.arange(n2) / sr
        a = signal.sawtooth(2 * np.pi * 220 * pitch_mult * t1) * _env_ad(n1, 0.004, sr, 1.8)
        b = signal.sawtooth(2 * np.pi * 165 * pitch_mult * t2) * _env_ad(n2, 0.004, sr, 2.2)
        wav = _lowpass(np.concatenate([a, b]), 1600, sr)

    peak = float(np.max(np.abs(wav))) if len(wav) else 1.0
    if peak > 1e-6:
        wav = wav / peak * 0.89  # -1 dBFS ceiling
    return wav


def _infer_preset_from_prompt(prompt: str) -> str:
    p = (prompt or "").lower()
    if any(k in p for k in ("slam", "stomp", "smash", "ogre", "club", "quake")):
        return "boss_slam"
    if any(k in p for k in ("roar", "growl", "beast", "monster", "hyena")):
        return "roar"
    if any(k in p for k in ("explod", "explosion", "boom", "blast")):
        return "explosion"
    if any(k in p for k in ("coin", "cash", "money", "gold", "collect", "orb")):
        return "coin"
    if any(k in p for k in ("whoosh", "throw", "swipe", "swing", "dash", "wind")):
        return "whoosh"
    if any(k in p for k in ("laser", "zap", "beam", "plasma", "shoot")):
        return "laser"
    if any(k in p for k in ("power", "level", "upgrade", "evolve", "win", "victory")):
        return "powerup"
    if any(k in p for k in ("shine", "sparkle", "magic", "crystal", "shiny", "aura")):
        return "shine"
    if any(k in p for k in ("error", "fail", "locked", "deny")):
        return "error"
    if any(k in p for k in ("hit", "punch", "thud", "impact", "bonk")):
        return "hit"
    return "click"


def _write_wav_int16(path: Path, samples: np.ndarray, sr: int = SAMPLE_RATE) -> None:
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def generate_sfx(
    output_path: str,
    preset: Optional[str] = None,
    prompt: Optional[str] = None,
    duration: Optional[float] = None,
    pitch_mult: float = 1.0,
    mode: str = "auto",
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Generate a Roblox-ready audio asset (.ogg / .mp3 / .wav).
    - mode="tier1": Always pure NumPy/SciPy procedural synthesis (+ ffmpeg transcode).
    - mode="tier2": Requires local Stable Audio Open (diffusers + cached weights) in `.venv_ai`.
    - mode="auto":  Tier 1 procedural synthesis; Tier 2 is opt-in (GPU minutes, gated weights).
    """
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    ext = out.suffix.lower() or ".ogg"

    import ai_local_bridge

    status = ai_local_bridge.check_tier2_status()
    sa_ready = bool(status.get("backends", {}).get("stable_audio", {}).get("ready"))

    used_tier = "tier1_procedural"
    tier2_note = None

    if mode == "tier2" and not sa_ready:
        raise RuntimeError(
            "Tier 2 Stable Audio Open is not ready (diffusers + licence-gated weights). Run `python scripts/forge_cli.py setup-guide` "
            "or use `--mode auto` / `--mode tier1` for instant procedural SFX."
        )

    if prompt and mode == "tier2" and sa_ready:
        try:
            ai_res = ai_local_bridge.run_tier2_stable_audio(
                prompt=prompt,
                output_path=str(out),
                duration=duration or 2.5,
            )
            ai_res["mode_requested"] = mode
            ai_res["license"] = "Stable Audio Open: Stability AI Community Licence (commercial OK under USD 1M revenue)"
            return ai_res
        except Exception as exc:
            if mode == "tier2":
                raise
            tier2_note = f"Tier 2 Stable Audio fallback to Tier 1: {exc}"

    chosen_preset = preset or (_infer_preset_from_prompt(prompt or "") if prompt else "click")
    samples = synthesize_preset(chosen_preset, duration=duration, pitch_mult=pitch_mult, seed=seed)

    if ext == ".wav":
        _write_wav_int16(out, samples, SAMPLE_RATE)
    else:
        ffmpeg = _find_ffmpeg()
        if not ffmpeg:
            fallback_wav = out.with_suffix(".wav")
            _write_wav_int16(fallback_wav, samples, SAMPLE_RATE)
            return {
                "output_path": str(fallback_wav),
                "tier_used": used_tier,
                "preset": chosen_preset,
                "duration_sec": round(len(samples) / SAMPLE_RATE, 3),
                "note": "ffmpeg not found; wrote lossless .wav instead.",
            }
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            tmp_wav = Path(tf.name)
        try:
            _write_wav_int16(tmp_wav, samples, SAMPLE_RATE)
            cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(tmp_wav)]
            if ext == ".ogg":
                cmd += ["-c:a", "libvorbis", "-q:a", "6"]
            elif ext == ".mp3":
                cmd += ["-c:a", "libmp3lame", "-b:a", "192k"]
            cmd.append(str(out))
            subprocess.run(cmd, check=True)
        finally:
            if tmp_wav.exists():
                tmp_wav.unlink()

    res: Dict[str, Any] = {
        "output_path": str(out),
        "tier_used": used_tier,
        "mode_requested": mode,
        "preset": chosen_preset,
        "duration_sec": round(len(samples) / SAMPLE_RATE, 3),
        "sample_rate": SAMPLE_RATE,
    }
    if tier2_note:
        res["note"] = tier2_note
    return res


def generate_sfx_batch(jobs_path: str, out_dir: str, takes: int = 3, seed: int = 1234,
                       mode: str = "auto", audition: bool = True) -> Dict[str, Any]:
    """
    Render a whole sound list for the owner to judge.
    jobs file (JSON list): {"name": "ui_click", "kind": "ui", "prompt": "...", "duration": 1.0}
                       or  {"name": "coin", "kind": "pickup", "preset": "coin"}.
    kind (ui|hit|pickup|cry|whoosh|jingle|ambience|music|other) caps the cleaned length.
    Prompt jobs use Stable Audio Open (one model load, `takes` variations) when mode is tier2;
    otherwise they fall back to the preset matched from the prompt. Every take is cleaned
    (trim, fade, peak -1 dBFS) and flagged (silent/clipped); index.html is the listening page.
    """
    import ai_local_bridge
    import sfx_post

    jobs = json.loads(Path(jobs_path).read_text(encoding="utf-8-sig"))
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report: Dict[str, Any] = {"items": [], "mode": mode, "takes": takes, "seed": seed}

    ai_jobs = [j for j in jobs if j.get("prompt") and not j.get("preset") and mode == "tier2"]
    ai_files: Dict[str, List[str]] = {}
    if ai_jobs:
        status = ai_local_bridge.check_tier2_status()
        sa = status.get("backends", {}).get("stable_audio", {})
        if not sa.get("ready"):
            raise RuntimeError(f"Tier 2 Stable Audio Open not ready: {sa.get('next_step')}")
        t0 = time.time()
        for r in ai_local_bridge.run_tier2_stable_audio_batch(ai_jobs, str(out), takes=takes, seed=seed):
            ai_files[r["name"]] = r["files"]
        report["ai_s"] = round(time.time() - t0, 1)
        report["license_note"] = "Stable Audio Open: Stability AI Community Licence (commercial OK under USD 1M yearly revenue)."

    for j, job in enumerate(jobs):
        name, kind = job["name"], job.get("kind", "other")
        if name in ai_files:
            files = [Path(f) for f in ai_files[name]]
            source = "stable_audio"
        else:
            preset = job.get("preset") or _infer_preset_from_prompt(job.get("prompt") or "")
            files = []
            for k in range(takes):
                f = out / f"{name}_{k + 1}.wav"
                pitch = float(job.get("pitch", 1.0)) * (1.0 + 0.06 * (k - (takes - 1) / 2))  # spread takes
                _write_wav_int16(f, synthesize_preset(preset, duration=job.get("duration"), pitch_mult=pitch,
                                                      seed=seed + 31 * j + k), SAMPLE_RATE)
                files.append(f)
            source = f"tier1:{preset}"
        takes_rep = []
        for f in files:
            q = sfx_post.clean_wav(f, kind=kind)
            takes_rep.append({"file": f.name, **q})
        report["items"].append({"name": name, "kind": kind, "source": source,
                                "prompt": job.get("prompt"), "preset": job.get("preset"), "takes": takes_rep})

    (out / "batch_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    page = sfx_post.build_audition_page(out, title=f"Sound audition: {out.name}") if audition else None
    flagged = [t["file"] for it in report["items"] for t in it["takes"] if t["flags"]]
    return {"out_dir": str(out), "sounds": len(jobs), "files": sum(len(i["takes"]) for i in report["items"]),
            "flagged": flagged, "ai_s": report.get("ai_s"), "page": str(page) if page else None}


def main() -> int:
    ap = argparse.ArgumentParser(description="Mixed Tier 1/Tier 2 Roblox SFX Generator")
    ap.add_argument("output", help="Output audio path (.ogg, .mp3, or .wav)")
    ap.add_argument("--preset", choices=SFX_PRESETS, default=None)
    ap.add_argument("--prompt", default=None, help="Text prompt (Tier 2 Stable Audio Open with --mode tier2, else Tier 1 matching synth)")
    ap.add_argument("--duration", type=float, default=None)
    ap.add_argument("--pitch", type=float, default=1.0)
    ap.add_argument("--mode", choices=["auto", "tier1", "tier2"], default="auto")
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()

    res = generate_sfx(
        output_path=args.output,
        preset=args.preset,
        prompt=args.prompt,
        duration=args.duration,
        pitch_mult=args.pitch,
        mode=args.mode,
        seed=args.seed,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
