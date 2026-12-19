"""
sfx_loop: make a seamless loop (ambience beds, music) from a longer recording or AI take, keeping stereo.

Takes `length` seconds starting at `start` plus `xfade` extra seconds, and fades that extra tail (equal-power) over the
loop's head, so the end flows into the start with no click or gap. For music give --bpm and --bars: the loop length
snaps to whole bars and the crossfade is short (default 40 ms) so the beat stays tight.
`--preview` also writes <out>_preview.wav = the loop played twice, to hear the seam.

Usage: python forge_cli.py sfx-loop src.wav out.wav --length 24 --xfade 1.5 [--start 5] [--preview]
       python forge_cli.py sfx-loop music.wav loop.wav --bpm 110 --bars 8 [--start 0.5] [--preview]
Self-check: python sfx_loop.py --self-test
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

SR = 44100


def read_stereo(path: Path) -> np.ndarray:
    import sfx_forge
    ff = sfx_forge._find_ffmpeg()
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "s.wav"
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(path), "-ar", str(SR), "-ac", "2", "-sample_fmt", "s16",
                        str(tmp)], check=True)
        with wave.open(str(tmp)) as w:
            a = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64) / 32768.0
    return a.reshape(-1, 2)


def write_stereo(path: Path, a: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


def make_loop(a: np.ndarray, length: float, xfade: float, start: float = 0.0) -> np.ndarray:
    n, x, s = int(length * SR), int(xfade * SR), int(start * SR)
    if s + n + x > a.shape[0]:
        raise ValueError(f"source too short: need {(s + n + x) / SR:.2f} s from start, have {a.shape[0] / SR:.2f} s")
    body = a[s:s + n].copy()
    tail = a[s + n:s + n + x]
    if x > 0:
        t = np.linspace(0, np.pi / 2, x)[:, None]
        body[:x] = body[:x] * np.sin(t) + tail * np.cos(t)  # equal-power: the tail fades out over the rising head
    peak = np.abs(body).max()
    return body * (10 ** (-1 / 20) / peak) if peak > 0 else body


def seam_jump(loop: np.ndarray) -> float:
    """Sample step across the wrap point relative to typical step size (1.0 ~ invisible, > 4 suspicious)."""
    m = loop.mean(axis=1)
    typical = np.median(np.abs(np.diff(m))) + 1e-9
    return float(abs(m[0] - m[-1]) / typical)


def _features(m: np.ndarray, hop: int = 512, n_fft: int = 2048, bands: int = 48):
    """Log band-energy frames (L2-normalised) + onset strength, for musical self-similarity."""
    from scipy import signal as sig
    f, _, z = sig.stft(m, SR, nperseg=n_fft, noverlap=n_fft - hop)
    mag = np.abs(z)
    edges = np.geomspace(60, 12000, bands + 1)
    fb = np.stack([mag[(f >= lo) & (f < hi)].sum(0) for lo, hi in zip(edges[:-1], edges[1:])], 1)
    F = np.log1p(fb * 100)
    onset = np.maximum(0, np.diff(F, axis=0, prepend=F[:1])).sum(1)
    F = F / (np.linalg.norm(F, axis=1, keepdims=True) + 1e-9)
    return F, onset / (onset.max() + 1e-9), hop


def find_music_loop(a: np.ndarray, bpm: float, bars: int, start_hint: float = 0.0, beats_per_bar: int = 4,
                    tempo_tol: float = 0.05) -> Dict[str, float]:
    """Find the loop (start, length) near `bars` at about `bpm` whose end best matches its start.
    Generated music rarely holds the requested tempo exactly, so a fixed bars*60/bpm cut lands mid-phrase.
    Score = similarity of the bar that follows the loop end with the bar that follows the start (that is what the
    listener hears across the seam), plus a bonus for starting on a strong onset (a downbeat)."""
    F, onset, hop = _features(a.mean(axis=1))
    fps = SR / hop
    bar_f = int(round(beats_per_bar * 60.0 / bpm * fps))
    L0 = bars * bar_f
    Ls = range(int(L0 * (1 - tempo_tol)), int(L0 * (1 + tempo_tol)) + 1)
    s_lo = max(0, int((start_hint - 60.0 / bpm * beats_per_bar) * fps))
    s_hi = int((start_hint + 2 * 60.0 / bpm * beats_per_bar) * fps)
    best = (-1e9, 0, L0)
    for L in Ls:
        n = F.shape[0] - L - bar_f
        if n <= s_lo:
            continue
        sim = np.einsum("ij,ij->i", F[:n + bar_f], F[L:L + n + bar_f])
        win = np.convolve(sim, np.ones(bar_f) / bar_f, mode="valid")  # mean similarity over one bar
        hi = min(s_hi, win.size - 1)
        if hi <= s_lo:
            continue
        cand = win[s_lo:hi] + 0.15 * onset[s_lo:hi]
        i = int(cand.argmax())
        if cand[i] > best[0]:
            best = (float(cand[i]), s_lo + i, L)
    score, s, L = best
    return {"start_s": s / fps, "length_s": L / fps, "score": round(score, 3),
            "effective_bpm": round(bars * beats_per_bar * 60.0 / (L / fps), 2)}


def run(src: str, out: str, length: Optional[float] = None, xfade: Optional[float] = None, start: float = 0.0,
        bpm: Optional[float] = None, bars: Optional[int] = None, beats_per_bar: int = 4,
        preview: bool = False, search: bool = True) -> Dict[str, Any]:
    a = read_stereo(Path(src))
    found = None
    if bpm and bars:
        length = bars * beats_per_bar * 60.0 / bpm
        xfade = 0.04 if xfade is None else xfade
        if search:
            found = find_music_loop(a, bpm, bars, start, beats_per_bar)
            start, length = found["start_s"], found["length_s"]
    if length is None:
        raise ValueError("give --length, or --bpm with --bars")
    xfade = 1.5 if xfade is None else xfade
    loop = make_loop(a, length, xfade, start)
    write_stereo(Path(out), loop)
    res = {"output": out, "length_s": round(loop.shape[0] / SR, 3), "xfade_s": xfade, "seam_jump": round(seam_jump(loop), 2)}
    if found:
        res.update({"start_s": round(found["start_s"], 3), "effective_bpm": found["effective_bpm"],
                    "seam_match": found["score"]})
    if preview:
        pv = Path(out).with_name(Path(out).stem + "_preview.wav")
        write_stereo(pv, np.concatenate([loop, loop]))
        res["preview"] = str(pv)
    return res


def _selftest() -> None:
    t = np.arange(int(12 * SR)) / SR
    rng = np.random.default_rng(1)
    src = np.stack([0.3 * np.sin(2 * np.pi * 220 * t) + 0.05 * rng.standard_normal(t.size)] * 2, axis=1)
    loop = make_loop(src, 8.0, 1.0, 1.0)
    assert loop.shape == (8 * SR, 2)
    assert seam_jump(loop) < 25, seam_jump(loop)
    d = Path(tempfile.mkdtemp())
    write_stereo(d / "src.wav", src)
    r = run(str(d / "src.wav"), str(d / "loop.wav"), bpm=120, bars=4, preview=True)
    r = run(str(d / "src.wav"), str(d / "loop.wav"), bpm=120, bars=4, preview=True, search=False)
    assert abs(r["length_s"] - 8.0) < 0.01 and Path(r["preview"]).exists()
    # music drifting from the requested tempo: clicks every 0.52 s (115.4 BPM) while we ask for 120 -> search finds ~115
    m = np.zeros(int(30 * SR))
    for k, tk in enumerate(np.arange(0.2, 29.5, 0.52)):
        i = int(tk * SR)
        m[i:i + 2000] += (1.0 if k % 4 == 0 else 0.4) * np.sin(2 * np.pi * (600 + 200 * (k % 4)) * np.arange(2000) / SR) * np.exp(-np.arange(2000) / 400)
    f = find_music_loop(np.stack([m, m], 1), 120, 4, 1.0)
    assert abs(f["effective_bpm"] - 115.4) < 1.5, f
    print(json.dumps({"selftest": "ok"}))


if __name__ == "__main__":
    if {"--self-test", "--selftest"} & set(sys.argv):
        _selftest()
