"""
sfx_post: clean-up, quality gate and listening page for generated game audio.

Every generated take goes through `clean_wav` (mono, trim silence, cap length, fades,
peak-normalise) and `quality_flags` (silent / clipped / too short). `build_audition_page`
writes an index.html where the owner plays every take and marks Keep / Maybe / No.

Self-check: python sfx_post.py --self-test
"""
from __future__ import annotations

import html
import json
import sys
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

# Length caps per sound kind (seconds). A UI click must not be 1 s of room tone.
KIND_MAX_S = {"ui": 0.35, "hit": 0.8, "pickup": 0.9, "cry": 1.6, "whoosh": 1.0, "jingle": 2.5,
              "ambience": 30.0, "music": 600.0, "other": 3.0}
SILENT_RMS_DB = -45.0
TARGET_PEAK_DB = -1.0


def _read_via_ffmpeg(path: Path) -> Tuple[np.ndarray, int]:
    """Float / exotic WAVs (format 3, WAVE_FORMAT_EXTENSIBLE float) that the wave module rejects."""
    import subprocess
    import tempfile
    import sfx_forge
    ff = sfx_forge._find_ffmpeg()
    if not ff:
        raise RuntimeError(f"cannot read {path}: not 16/24/32-bit PCM and ffmpeg not found")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "pcm.wav"
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(path), "-sample_fmt", "s16", str(tmp)], check=True)
        return read_wav(tmp)


def read_wav(path: Path) -> Tuple[np.ndarray, int]:
    try:
        with wave.open(str(path)) as w:
            n, sr, ch, sw = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
            raw = w.readframes(n)
    except wave.Error:
        return _read_via_ffmpeg(path)
    if sw == 2:
        a = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    elif sw == 3:  # 24-bit PCM (pro libraries): sign-extend 3-byte little-endian samples
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        a = np.where(v & 0x800000, v - 0x1000000, v).astype(np.float64) / 8388608.0
    elif sw == 4:
        a = np.frombuffer(raw, dtype="<i4").astype(np.float64) / 2147483648.0
    else:
        raise ValueError(f"unsupported sample width {sw} in {path}")
    return a.reshape(-1, ch).mean(axis=1), sr


def write_wav(path: Path, a: np.ndarray, sr: int) -> None:
    pcm = np.clip(a * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def _db(x: float) -> float:
    return float(20.0 * np.log10(max(x, 1e-9)))


def quality_flags(a: np.ndarray, sr: int) -> Dict[str, Any]:
    peak = float(np.abs(a).max()) if a.size else 0.0
    rms = float(np.sqrt(np.mean(a ** 2))) if a.size else 0.0
    flags = []
    if _db(rms) < SILENT_RMS_DB:
        flags.append("silent")
    clipped = int((np.abs(a) > 0.999).sum())
    if clipped > 3:
        flags.append("clipped")
    if a.size < int(0.03 * sr):
        flags.append("too_short")
    return {"peak_db": round(_db(peak), 1), "rms_db": round(_db(rms), 1), "clipped_samples": clipped,
            "dur_s": round(a.size / sr, 3), "flags": flags}


def clean(a: np.ndarray, sr: int, kind: str = "other", gate_db: float = -40.0,
          fade_in_s: float = 0.003, fade_out_s: float = 0.04) -> np.ndarray:
    """Trim lead/tail below gate (relative to peak), cap to the kind's max length, fade, normalise."""
    if a.size == 0:
        return a
    a = a - float(np.mean(a))  # remove DC offset
    peak = float(np.abs(a).max())
    if peak <= 0:
        return a
    # Envelope over 5 ms windows so single quiet samples don't split the sound.
    win = max(1, int(0.005 * sr))
    env = np.convolve(np.abs(a), np.ones(win) / win, mode="same")
    on = np.where(env > peak * 10 ** (gate_db / 20.0))[0]
    if on.size:
        start = max(0, on[0] - int(0.002 * sr))
        end = min(a.size, on[-1] + int(0.02 * sr))
        a = a[start:end]
    cap = int(KIND_MAX_S.get(kind, KIND_MAX_S["other"]) * sr)
    if a.size > cap:
        a = a[:cap]
        fade_out_s = max(fade_out_s, min(0.12, 0.25 * cap / sr))
    fi, fo = min(a.size, int(fade_in_s * sr)), min(a.size, int(fade_out_s * sr))
    if fi > 1:
        a[:fi] *= np.linspace(0.0, 1.0, fi)
    if fo > 1:
        a[-fo:] *= np.linspace(1.0, 0.0, fo) ** 2
    peak = float(np.abs(a).max())
    if peak > 0:
        a = a * (10 ** (TARGET_PEAK_DB / 20.0) / peak)
    return a


STEREO_KINDS = ("ambience", "music")


def _clean_stereo(src: Path, dst: Path, kind: str) -> Dict[str, Any]:
    """Ambience/music keep their stereo width: no trimming (beds are continuous), peak -1 dBFS, light fades."""
    import sfx_loop
    a = sfx_loop.read_stereo(src)
    sr = sfx_loop.SR
    raw = quality_flags(a.mean(axis=1), sr)
    if "silent" not in raw["flags"]:
        a = a - a.mean(axis=0)
        cap = int(KIND_MAX_S.get(kind, 600) * sr)
        a = a[:cap]
        f = min(a.shape[0] // 4, int(0.05 * sr))
        if f > 1:
            a[:f] *= np.linspace(0, 1, f)[:, None]
            a[-f:] *= np.linspace(1, 0, f)[:, None]
        a = a * (10 ** (TARGET_PEAK_DB / 20) / (np.abs(a).max() + 1e-9))
    sfx_loop.write_stereo(dst, a)
    raw["clean_dur_s"] = round(a.shape[0] / sr, 3)
    raw["channels"] = 2
    return raw


def clean_wav(src: Path, dst: Optional[Path] = None, kind: str = "other") -> Dict[str, Any]:
    """Clean `src` (in place unless `dst`), return quality report of the RAW take plus the cleaned length.
    One-shot SFX become mono (positional 3D sounds need mono); ambience and music stay stereo."""
    if kind in STEREO_KINDS:
        return _clean_stereo(Path(src), Path(dst or src), kind)
    a, sr = read_wav(src)
    raw = quality_flags(a, sr)
    out = clean(a, sr, kind) if "silent" not in raw["flags"] else a
    write_wav(dst or src, out, sr)
    raw["clean_dur_s"] = round(out.size / sr, 3)
    return raw


def build_audition_page(root: Path, notes: Optional[Dict[str, str]] = None, title: str = "Sound audition") -> Path:
    """index.html listing every audio file under root's subfolders, with Keep/Maybe/No + notes, exportable."""
    root = Path(root)
    notes = dict(notes or {})
    for rep in root.rglob("batch_report.json"):
        for it in json.loads(rep.read_text(encoding="utf-8")).get("items", []):
            for take in it.get("takes", []):
                notes.setdefault(take["file"], f'{it.get("prompt") or it.get("preset") or ""}'
                                 + (f'  [{", ".join(take["flags"])}]' if take.get("flags") else ""))
    groups: Dict[str, List[Path]] = {}
    for f in sorted(root.rglob("*")):
        if f.suffix.lower() in (".wav", ".ogg", ".mp3") and f.is_file():
            groups.setdefault(f.parent.relative_to(root).as_posix() or ".", []).append(f)
    parts = []
    for g, files in groups.items():
        parts.append(f"<h2>{html.escape(g)}</h2><div class=grid>")
        for f in files:
            rel = f.relative_to(root).as_posix()
            hint = notes.get(f.name, notes.get(rel, ""))
            bad = " bad" if "[" in hint else ""
            parts.append(f'<div class="card{bad}" data-id="{html.escape(rel)}"><div class=name>{html.escape(f.stem)}</div>'
                         f'<div class=hint>{html.escape(hint)}</div><audio controls preload=none src="{html.escape(rel)}"></audio>'
                         '<div class=pick><button data-v=keep>Keep</button><button data-v=maybe>Maybe</button>'
                         '<button data-v=no>No</button></div><input placeholder="note (optional)"></div>')
        parts.append("</div>")
    page = _PAGE.replace("{{TITLE}}", html.escape(title)).replace("{{BODY}}", "\n".join(parts))
    out = root / "index.html"
    out.write_text(page, encoding="utf-8")
    return out


_PAGE = """<!doctype html><meta charset=utf-8><title>{{TITLE}}</title><style>
body{font:15px system-ui,sans-serif;margin:24px;background:#f6f4ef;color:#222;max-width:1200px}
h2{margin:28px 0 10px;text-transform:uppercase;font-size:13px;letter-spacing:.08em;color:#666}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:12px}
.card{background:#fff;border:1px solid #ddd;border-radius:10px;padding:12px}.card.bad{opacity:.6}
.name{font-weight:600}.hint{font-size:12px;color:#777;min-height:16px;margin:2px 0 6px}
audio{width:100%;height:34px}.pick{display:flex;gap:6px;margin:8px 0 6px}
.pick button{flex:1;padding:6px;border:1px solid #ccc;border-radius:6px;background:#fafafa;cursor:pointer}
.pick button.on[data-v=keep]{background:#cdeccd;border-color:#5a5}.pick button.on[data-v=maybe]{background:#f6e7b8;border-color:#c93}
.pick button.on[data-v=no]{background:#f3c9c9;border-color:#c55}
input{width:100%;box-sizing:border-box;padding:5px;border:1px solid #ddd;border-radius:6px}
#bar{position:sticky;top:0;background:#f6f4ef;padding:8px 0;z-index:2}#bar button{padding:8px 14px;border-radius:8px;border:1px solid #888;background:#fff;cursor:pointer}
</style><div id=bar><h1>{{TITLE}}</h1><p>Play each take, mark Keep / Maybe / No, add a note, then copy your picks and paste them back to your AI.</p>
<button id=copy>Copy my picks</button> <span id=msg></span></div>
{{BODY}}
<script>
const KEY='audition:'+location.pathname;const st=JSON.parse(localStorage.getItem(KEY)||'{}');
document.querySelectorAll('.card').forEach(c=>{const id=c.dataset.id;const s=st[id]||{};const inp=c.querySelector('input');
 if(s.note)inp.value=s.note;c.querySelectorAll('.pick button').forEach(b=>{if(b.dataset.v===s.v)b.classList.add('on');
 b.onclick=()=>{c.querySelectorAll('.pick button').forEach(x=>x.classList.remove('on'));b.classList.add('on');st[id]={...(st[id]||{}),v:b.dataset.v};localStorage.setItem(KEY,JSON.stringify(st));};});
 inp.oninput=()=>{st[id]={...(st[id]||{}),note:inp.value};localStorage.setItem(KEY,JSON.stringify(st));};
 c.querySelector('audio').addEventListener('play',e=>document.querySelectorAll('audio').forEach(a=>{if(a!==e.target)a.pause();}));});
document.getElementById('copy').onclick=async()=>{const lines=Object.entries(st).filter(([k,v])=>v.v||v.note).map(([k,v])=>`${k}: ${v.v||'-'}${v.note?' - '+v.note:''}`);
 const t=lines.join('\\n')||'(no picks yet)';try{await navigator.clipboard.writeText(t);document.getElementById('msg').textContent='Copied '+lines.length+' picks';}catch(e){prompt('Copy this:',t);}};
</script>"""


def _selftest() -> None:
    import tempfile
    sr = 44100
    t = np.arange(int(1.0 * sr)) / sr
    tone = np.where((t > 0.3) & (t < 0.4), np.sin(2 * np.pi * 900 * t), 0.0) * 0.5
    out = clean(tone.copy(), sr, "ui")
    assert out.size < 0.2 * sr, out.size / sr                      # silence trimmed
    assert abs(_db(np.abs(out).max()) - TARGET_PEAK_DB) < 0.2         # normalised
    assert "silent" in quality_flags(np.zeros(sr) + 1e-5, sr)["flags"]
    assert "clipped" in quality_flags(np.ones(100), sr)["flags"]
    d = Path(tempfile.mkdtemp())
    (d / "g").mkdir()
    write_wav(d / "g" / "a.wav", tone, sr)
    rep = clean_wav(d / "g" / "a.wav", kind="ui")
    assert rep["clean_dur_s"] < 0.2 and not rep["flags"]
    page = build_audition_page(d)
    assert "a.wav" in page.read_text(encoding="utf-8")
    print(json.dumps({"selftest": "ok"}))


if __name__ == "__main__":
    if {"--self-test", "--selftest"} & set(sys.argv):
        _selftest()
