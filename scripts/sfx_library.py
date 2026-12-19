"""
sfx_library: index a local sound library (Sonniss GDC bundles, Kenney/CC0 packs, your own recordings),
search it by words in pack/file names, and copy matches into an audition folder (44.1 kHz 16-bit previews,
cleaned) with a listening page. Reads any format ffmpeg reads (24-bit, float, 96 kHz, FLAC, OGG...).

Usage:
  python forge_cli.py sfx-library index  <library-folder>
  python forge_cli.py sfx-library search <library-folder> "cartoon pop" "coin" --max-dur 3
  python forge_cli.py sfx-library pick   <library-folder> assets/sfx/audition-lib "cartoon" "ui" --max-dur 3 --kind ui
Self-check: python sfx_library.py --self-test
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

AUDIO_EXT = {".wav", ".flac", ".ogg", ".mp3", ".aif", ".aiff"}
INDEX_NAME = "_forge_library_index.json"


def _ffprobe() -> str:
    import sfx_forge
    ff = sfx_forge._find_ffmpeg()
    if not ff:
        raise RuntimeError("ffmpeg not found")
    probe = Path(ff).with_name("ffprobe" + Path(ff).suffix)
    return str(probe) if probe.exists() else "ffprobe"


def index(root: str, rebuild: bool = False) -> Dict[str, Any]:
    """Write <root>/_forge_library_index.json: pack (top folder), file, duration, rate, channels."""
    rootp = Path(root)
    idx_path = rootp / INDEX_NAME
    if idx_path.exists() and not rebuild:
        return json.loads(idx_path.read_text(encoding="utf-8"))
    probe = _ffprobe()
    items = []
    for f in sorted(rootp.rglob("*")):
        if f.suffix.lower() not in AUDIO_EXT or not f.is_file():
            continue
        try:
            out = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration:stream=sample_rate,channels",
                                  "-of", "json", str(f)], capture_output=True, text=True, timeout=30)
            meta = json.loads(out.stdout or "{}")
            st = (meta.get("streams") or [{}])[0]
            dur = float((meta.get("format") or {}).get("duration") or 0)
        except Exception:
            st, dur = {}, 0.0
        rel = f.relative_to(rootp)
        items.append({"path": rel.as_posix(), "pack": rel.parts[0] if len(rel.parts) > 1 else "",
                      "name": f.stem, "dur_s": round(dur, 3), "sr": int(st.get("sample_rate") or 0),
                      "ch": int(st.get("channels") or 0)})
    data = {"root": str(rootp), "count": len(items), "items": items}
    idx_path.write_text(json.dumps(data, indent=0), encoding="utf-8")
    return data


def _words(s: str) -> List[str]:
    return [w for w in re.split(r"[^a-z0-9]+", s.lower()) if w]


def search(root: str, queries: List[str], max_dur: Optional[float] = None, min_dur: float = 0.0,
           limit: int = 60) -> List[Dict[str, Any]]:
    """A file matches a query when every word of the query appears in its pack or file name.
    Files matching more queries rank higher."""
    data = index(root)
    qs = [_words(q) for q in queries if q.strip()]
    hits = []
    for it in data["items"]:
        hay = set(_words(it["pack"] + " " + it["name"]))
        score = sum(1 for q in qs if q and all(any(h.startswith(w) for h in hay) for w in q))
        if not score:
            continue
        if max_dur is not None and it["dur_s"] > max_dur:
            continue
        if it["dur_s"] < min_dur:
            continue
        hits.append({**it, "score": score})
    hits.sort(key=lambda h: (-h["score"], h["dur_s"]))
    return hits[:limit]


def _safe_name(s: str, n: int) -> str:
    """Windows-safe folder/file name: no odd characters, single spaces, no trailing space or dot (Windows drops them)."""
    s = re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9 ._-]+", "", s))[:n]
    return s.strip(" .")


def pick(root: str, out_dir: str, queries: List[str], max_dur: Optional[float] = None, kind: str = "other",
         limit: int = 60) -> Dict[str, Any]:
    """Copy matches as cleaned 44.1 kHz / 16-bit previews into out_dir/<pack>/ and build the listening page."""
    import sfx_forge
    import sfx_post
    ff = sfx_forge._find_ffmpeg()
    hits = search(root, queries, max_dur=max_dur, limit=limit)
    out = Path(out_dir)
    notes, written = {}, []
    for h in hits:
        pack = _safe_name(h["pack"], 48) or "library"
        dst = out / pack / (_safe_name(h["name"], 80) + ".wav")
        dst.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(Path(root) / h["path"]), "-ar", "44100",
                        "-sample_fmt", "s16", str(dst)], check=True)
        q = sfx_post.clean_wav(dst, kind=kind)
        notes[dst.name] = f'{h["pack"]} ({h["dur_s"]} s)' + (f'  [{", ".join(q["flags"])}]' if q["flags"] else "")
        written.append({"file": dst.relative_to(out).as_posix(), "source": h["path"], "pack": h["pack"]})
    (out / "library_picks.json").write_text(json.dumps({"root": root, "queries": queries, "files": written},
                                                       indent=1), encoding="utf-8")
    page = sfx_post.build_audition_page(out, notes=notes, title=f"Library picks: {', '.join(queries)}")
    return {"out_dir": str(out), "files": len(written), "page": str(page)}


def _selftest() -> None:
    import numpy as np
    import sfx_post
    d = Path(tempfile.mkdtemp())
    assert _safe_name("Organic UI and Building Games SFX", 11) == "Organic UI"
    (d / "Cartoon Pack").mkdir()
    t = np.arange(22050) / 44100
    sfx_post.write_wav(d / "Cartoon Pack" / "Cartoon Pop Bright.wav", 0.5 * np.sin(2 * np.pi * 800 * t), 44100)
    sfx_post.write_wav(d / "Cartoon Pack" / "Long Drone.wav", 0.1 * np.sin(2 * np.pi * 80 * np.arange(441000) / 44100), 44100)
    assert index(str(d), rebuild=True)["count"] == 2
    hits = search(str(d), ["cartoon pop"], max_dur=3)
    assert [h["name"] for h in hits] == ["Cartoon Pop Bright"], hits
    res = pick(str(d), str(d / "aud"), ["cartoon"], max_dur=3, kind="ui")
    assert res["files"] == 1 and Path(res["page"]).exists()
    print(json.dumps({"selftest": "ok"}))


if __name__ == "__main__":
    if {"--self-test", "--selftest"} & set(sys.argv):
        _selftest()
