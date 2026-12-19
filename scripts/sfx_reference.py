"""
sfx_reference: measure the sound-effect character of a reference gameplay clip (video or audio).

Finds the sound events (spectral-flux onsets), measures each one (length to -20 dB, brightness centroid,
energy split sub / body / presence / air) and summarises the strongest ones as targets. Exports the
strongest events as short .wav snippets plus a listening page, so the owner can confirm they are SFX
and not music or voice. Music and commentary bleed into gameplay clips: treat the numbers as rough targets.

Usage:  python forge_cli.py sfx-reference clip.mp4 assets/sfx/reference/<name> [--start 0 --end 360 --top 40]
Self-check: python sfx_reference.py --self-test
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
from scipy import signal

SR = 44100
BANDS = {"sub<150": (0, 150), "body150-2k": (150, 2000), "pres2-6k": (2000, 6000), "air>6k": (6000, 22050)}


def _load(path: Path, start: float = 0.0, end: Optional[float] = None) -> np.ndarray:
    import sfx_forge
    ffmpeg = sfx_forge._find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found")
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "ref.wav"
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-ss", str(start)]
        if end:
            cmd += ["-to", str(end)]
        subprocess.run(cmd + ["-i", str(path), "-ac", "1", "-ar", str(SR), str(wav)], check=True)
        with wave.open(str(wav)) as w:
            return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64) / 32768.0


def analyse(a: np.ndarray, sr: int = SR, top: int = 40) -> Dict[str, Any]:
    hop, win = 512, 2048
    f, _, z = signal.stft(a, sr, nperseg=win, noverlap=win - hop)
    flux = np.maximum(0, np.diff(np.log1p(np.abs(z) * 50), axis=1)).sum(0)
    flux = (flux - np.median(flux)) / (np.percentile(flux, 99) + 1e-9)
    peaks, _ = signal.find_peaks(flux, height=0.35, distance=max(1, int(0.12 * sr / hop)))
    events = []
    for p in peaks:
        i0 = p * hop
        seg = a[i0:i0 + int(0.6 * sr)]
        if seg.size < 0.1 * sr:
            continue
        env = np.convolve(np.abs(seg), np.ones(220) / 220, "same")
        ip, pk = int(env.argmax()), float(env.max())
        below = np.where(env[ip:] < pk * 0.1)[0]
        dur = (ip + (below[0] if below.size else env.size - ip)) / sr
        n = min(seg.size, int(0.25 * sr))
        spec = np.abs(np.fft.rfft(seg[:n] * np.hanning(n)))
        ff = np.fft.rfftfreq(n, 1 / sr)
        tot = spec.sum() + 1e-12
        ev = {"t": round(i0 / sr, 2), "strength": round(float(flux[p]), 2), "peak_ms": round(ip / sr * 1000, 1),
              "dur_s": round(dur, 3), "centroid_hz": int((spec * ff).sum() / tot)}
        ev.update({k: round(float(spec[(ff >= lo) & (ff < hi)].sum() / tot), 2) for k, (lo, hi) in BANDS.items()})
        events.append(ev)
    events.sort(key=lambda e: -e["strength"])
    best = events[:top]
    keys = ["peak_ms", "dur_s", "centroid_hz", *BANDS]
    summary = {k: {"p25": round(float(np.percentile([e[k] for e in best], 25)), 3),
                   "median": round(float(np.median([e[k] for e in best])), 3),
                   "p75": round(float(np.percentile([e[k] for e in best], 75)), 3)} for k in keys} if best else {}
    rms = float(np.sqrt(np.mean(a ** 2))) if a.size else 0.0
    return {"events_found": len(events), "mix_rms_db": round(20 * np.log10(max(rms, 1e-9)), 1),
            "summary_strongest": summary, "events": events}


def run(src: str, out_dir: str, start: float = 0.0, end: Optional[float] = None, top: int = 40,
        snippets: int = 12) -> Dict[str, Any]:
    import sfx_post
    out = Path(out_dir)
    (out / "events").mkdir(parents=True, exist_ok=True)
    a = _load(Path(src), start, end)
    res = analyse(a, SR, top)
    res.update({"source": Path(src).name, "start_s": start, "end_s": end,
                "note": "gameplay clips mix music/voice with SFX: rough targets; confirm snippets by ear"})
    for i, e in enumerate(res["events"][:snippets]):
        i0 = int((e["t"]) * SR)
        sfx_post.write_wav(out / "events" / f"ev{i + 1:02d}_{e['t'] + start:.2f}s.wav",
                           a[max(0, i0 - int(0.02 * SR)):i0 + int(0.7 * SR)], SR)
    (out / "reference_report.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    page = sfx_post.build_audition_page(out, title=f"Reference events: {Path(src).name}")
    return {"out_dir": str(out), "events_found": res["events_found"], "summary_strongest": res["summary_strongest"],
            "page": str(page)}


def _selftest() -> None:
    t = np.arange(int(3 * SR)) / SR
    a = np.zeros_like(t)
    for s in (0.5, 1.5, 2.5):  # three short bright pings
        m = (t >= s) & (t < s + 0.15)
        a[m] += np.sin(2 * np.pi * 3000 * t[m]) * np.exp(-(t[m] - s) * 30)
    r = analyse(a + np.random.default_rng(0).normal(0, 1e-4, a.size), SR, top=10)
    assert r["events_found"] >= 3, r["events_found"]
    assert 2000 < r["summary_strongest"]["centroid_hz"]["median"] < 4000
    print(json.dumps({"selftest": "ok", "events": r["events_found"]}))


if __name__ == "__main__":
    if {"--self-test", "--selftest"} & set(sys.argv):
        _selftest()
