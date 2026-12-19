"""
sfx_layer: build polished game SFX by stacking layers, and assemble a "sound board" (finalists per game moment).

Recipe (JSON): {"name": "catch_success_A", "kind": "jingle", "drive": 1.3, "layers": [
    {"file": "lib/Accept Boing Crunch.wav", "gain_db": 0, "offset_ms": 0, "pitch": 1.0,
     "start_ms": 0, "len_ms": null, "hp_hz": null, "lp_hz": null, "reverse": false},
    {"synth": "thump", "freq": 70, "len_ms": 140, "gain_db": -8},       # felt low end ("HD" weight)
    {"synth": "click", "len_ms": 12, "gain_db": -14, "offset_ms": 0}]}   # crisp transient
`pitch` resamples (cartoon-style: higher = shorter). `drive` > 1 adds gentle tanh saturation. Output: 44.1 kHz mono 16-bit,
cleaned for its kind (sfx_post) and loudness-matched (loudest 50 ms window at LOUD_TARGET_DB, peak <= -1 dBFS).

Board (JSON): {"moments": [{"id": "01_button_click", "kind": "ui", "takes": [{"file": ..., "label": ..., "licence": ...}],
                            "blends": [recipe, ...]}]}  ->  out_dir/<id>/*.wav + board_report.json + index.html

Usage: python forge_cli.py sfx-layer recipe.json out.wav [--base DIR]
       python forge_cli.py sfx-board board.json out_dir [--base DIR]
Self-check: python sfx_layer.py --self-test
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from scipy import signal

SR = 44100
LOUD_TARGET_DB = -9.0  # loudest 50 ms window (RMS) of every finished sound, so a board compares like with like


def _load(path: Path) -> np.ndarray:
    import sfx_post
    a, sr = sfx_post.read_wav(path)
    if sr != SR:
        a = signal.resample_poly(a, SR, sr)
    return a


def _pitch(a: np.ndarray, factor: float) -> np.ndarray:
    if abs(factor - 1.0) < 1e-3:
        return a
    n = max(2, int(round(a.size / factor)))
    return np.interp(np.linspace(0, a.size - 1, n), np.arange(a.size), a)


def _filt(a: np.ndarray, hp: Optional[float], lp: Optional[float]) -> np.ndarray:
    if hp:
        a = signal.sosfilt(signal.butter(2, hp / (SR / 2), "highpass", output="sos"), a)
    if lp:
        a = signal.sosfilt(signal.butter(2, min(lp, SR / 2 - 100) / (SR / 2), "lowpass", output="sos"), a)
    return a


def _synth(layer: Dict[str, Any], seed: int) -> np.ndarray:
    kind = layer["synth"]
    n = int(SR * layer.get("len_ms", 120) / 1000)
    t = np.arange(n) / SR
    if kind == "thump":  # pitch-dropping sine with fast decay: the felt low end under impacts/rewards
        f0 = float(layer.get("freq", 70))
        f = np.linspace(f0 * 1.8, f0, n)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * (6000 / max(40, layer.get("len_ms", 120))))
    if kind == "click":  # band-limited noise burst: crisp transient
        rng = np.random.default_rng(seed)
        x = signal.sosfilt(signal.butter(2, [2500 / (SR / 2), 9000 / (SR / 2)], "bandpass", output="sos"),
                           rng.standard_normal(n))
        return x / (np.abs(x).max() + 1e-9) * np.exp(-t * 400)
    raise ValueError(f"unknown synth layer {kind!r} (thump, click)")


def render(recipe: Dict[str, Any], out_path: Path, base: Path = Path(".")) -> Dict[str, Any]:
    import sfx_post
    parts = []
    for i, L in enumerate(recipe["layers"]):
        if "synth" in L:
            x = _synth(L, i)
        else:
            x = _load(base / L["file"])
            s0 = int(SR * L.get("start_ms", 0) / 1000)
            x = x[s0:s0 + int(SR * L["len_ms"] / 1000)] if L.get("len_ms") else x[s0:]
            if L.get("reverse"):
                x = x[::-1].copy()
            x = _pitch(x, float(L.get("pitch", 1.0)))
            x = _filt(x, L.get("hp_hz"), L.get("lp_hz"))
            x = x / (np.abs(x).max() + 1e-9)
        parts.append((int(SR * L.get("offset_ms", 0) / 1000), x * 10 ** (L.get("gain_db", 0) / 20)))
    n = max(o + x.size for o, x in parts)
    mix = np.zeros(n)
    for o, x in parts:
        mix[o:o + x.size] += x
    drive = float(recipe.get("drive", 1.0))
    if drive > 1.0:
        mix = np.tanh(mix * drive / (np.abs(mix).max() + 1e-9))
    mix = sfx_post.clean(mix, SR, recipe.get("kind", "other"))
    mix = loudness_match(mix)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sfx_post.write_wav(out_path, mix, SR)
    return {"file": str(out_path), "dur_s": round(mix.size / SR, 3), **sfx_post.quality_flags(mix, SR)}


def loudness_match(a: np.ndarray, target_db: float = LOUD_TARGET_DB, max_push_db: float = 6.0) -> np.ndarray:
    """Bring the loudest 50 ms window to target_db. Spiky sounds (clicks) hit the -1 dBFS ceiling first, so allow up to
    `max_push_db` beyond peak-normalised level and round the peaks with a soft (tanh) limiter instead of scaling down,
    which left clicks ~12 dB quieter than everything else in testing."""
    ceil = 10 ** (-1 / 20)
    win = max(1, min(a.size, int(0.05 * SR)))
    rms = np.sqrt(np.convolve(a ** 2, np.ones(win) / win, mode="valid").max() + 1e-12)
    peak = np.abs(a).max() + 1e-12
    gain = min(10 ** (target_db / 20) / rms, (ceil / peak) * 10 ** (max_push_db / 20))
    a = a * gain
    over = np.abs(a) > 0.5 * ceil  # soft knee from -7 dBFS up
    if over.any():
        knee = 0.5 * ceil
        s = np.sign(a[over])
        a[over] = s * (knee + (ceil - knee) * np.tanh((np.abs(a[over]) - knee) / (ceil - knee)))
    return a


def _slug(s: str, n: int = 60) -> str:
    return re.sub(r"\s+", "_", re.sub(r"[^A-Za-z0-9 ._-]+", "", s)).strip("._")[:n]


def board(board_spec: Dict[str, Any], out_dir: str, base: Path = Path(".")) -> Dict[str, Any]:
    """Copy each moment's takes (cleaned + loudness-matched) and render its blends into out_dir/<moment>/."""
    import sfx_post
    out = Path(out_dir)
    report, notes = {"moments": []}, {}
    for m in board_spec["moments"]:
        mdir = out / m["id"]
        mdir.mkdir(parents=True, exist_ok=True)
        files = []
        for t in m.get("takes", []):
            a = _pitch(_load(base / t["file"]), float(t.get("pitch", 1.0)))
            a = loudness_match(sfx_post.clean(a, SR, m.get("kind", "other")))
            dst = mdir / f'{t.get("prefix", "take")}_{_slug(t.get("label") or Path(t["file"]).stem)}.wav'
            sfx_post.write_wav(dst, a, SR)
            notes[dst.name] = f'{t.get("source", "")} | {t.get("licence", "")}'.strip(" |")
            files.append({"file": dst.relative_to(out).as_posix(), "from": t["file"], "licence": t.get("licence")})
        for r in m.get("blends", []):
            dst = mdir / f'blend_{_slug(r["name"])}.wav'
            res = render({**r, "kind": r.get("kind", m.get("kind", "other"))}, dst, base)
            notes[dst.name] = "blend: " + " + ".join(
                (L.get("synth") or Path(L["file"]).stem[:28]) for L in r["layers"]) + (
                f'  [{", ".join(res["flags"])}]' if res["flags"] else "")
            files.append({"file": dst.relative_to(out).as_posix(), "recipe": r,
                          "licence": "blend of: " + ", ".join(sorted({L.get("licence", "synth") for L in r["layers"]}))})
        report["moments"].append({"id": m["id"], "kind": m.get("kind"), "files": files})
    (out / "board_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    page = sfx_post.build_audition_page(out, notes=notes, title=board_spec.get("title", "Sound board"))
    return {"out_dir": str(out), "moments": len(report["moments"]),
            "files": sum(len(m["files"]) for m in report["moments"]), "page": str(page)}


def _selftest() -> None:
    import sfx_post
    d = Path(tempfile.mkdtemp())
    t = np.arange(int(0.3 * 48000)) / 48000
    sfx_post.write_wav(d / "pop.wav", 0.4 * np.sin(2 * np.pi * 900 * t) * np.exp(-t * 20), 48000)
    rec = {"name": "t", "kind": "hit", "drive": 1.3, "layers": [
        {"file": "pop.wav", "pitch": 1.2}, {"synth": "thump", "freq": 70, "len_ms": 120, "gain_db": -8},
        {"synth": "click", "len_ms": 10, "gain_db": -14}]}
    r = render(rec, d / "out.wav", d)
    assert not r["flags"] and 0.05 < r["dur_s"] < 0.8, r
    b = board({"moments": [{"id": "01_x", "kind": "ui", "takes": [{"file": "pop.wav", "prefix": "lib"}],
                            "blends": [rec]}]}, str(d / "board"), d)
    assert b["files"] == 2 and Path(b["page"]).exists()
    print(json.dumps({"selftest": "ok"}))


if __name__ == "__main__":
    if {"--self-test", "--selftest"} & set(sys.argv):
        _selftest()
