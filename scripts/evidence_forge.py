"""evidence_forge.py: make review evidence from videos and screenshots (labelled sheets, side-by-side, frame grabs).

  forge_cli.py evidence contact clip.mp4 sheet.jpg --frames 12 [--cols 4] [--width 480]
  forge_cli.py evidence side before.png after.png out.jpg --labels "Before" "After" [--height 720]
  forge_cli.py evidence grid a.png b.png c.png d.png out.jpg --labels A B C D [--cols 2] [--cell 640]
  forge_cli.py evidence frames clip.mp4 out_dir --times 0.5 1.5 3 [--width 960]
Every subcommand prints one compact JSON line. Needs ffmpeg (video) and Pillow.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageDraw, ImageFont


def _ffmpeg() -> str:
    import sfx_forge
    exe = sfx_forge._find_ffmpeg()
    if not exe:
        raise RuntimeError("ffmpeg not found")
    return exe


def _ffprobe(ff: str) -> Optional[str]:
    p = Path(ff).with_name(Path(ff).name.replace("ffmpeg", "ffprobe"))
    return str(p) if p.is_file() else None


def duration(video: str) -> float:
    ff = _ffmpeg()
    probe = _ffprobe(ff)
    if probe:
        out = subprocess.run([probe, "-v", "error", "-select_streams", "v:0", "-show_entries", "format=duration",
                              "-of", "default=nw=1:nk=1", video], capture_output=True, text=True).stdout.strip()
        try:
            return float(out)
        except ValueError:
            pass
    err = subprocess.run([ff, "-i", video], capture_output=True, text=True).stderr
    import re
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    if not m:
        raise RuntimeError("cannot read video duration")
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


def grab_frame(video: str, t: float, dst: Path, width: Optional[int] = None) -> None:
    """One frame at t seconds. -map 0:v:0 skips the extra mjpeg cover stream Studio mp4s carry."""
    cmd = [_ffmpeg(), "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-map", "0:v:0", "-frames:v", "1"]
    if width:
        cmd += ["-vf", f"scale={width}:-2"]
    cmd += [str(dst)]
    subprocess.run(cmd, check=True, capture_output=True)


def _font(size: int):
    for name in ("arialbd.ttf", "DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _label(im: Image.Image, text: str, size: int) -> Image.Image:
    """Image with a plain dark label strip above it."""
    f = _font(size)
    strip = size + 14
    out = Image.new("RGB", (im.width, im.height + strip), (24, 24, 32))
    ImageDraw.Draw(out).text((8, 6), text, font=f, fill=(255, 255, 255))
    out.paste(im.convert("RGB"), (0, strip))
    return out


def _sheet(tiles: List[Image.Image], cols: int, pad: int = 8) -> Image.Image:
    cols = max(1, min(cols, len(tiles)))
    rows = -(-len(tiles) // cols)
    cw, ch = max(t.width for t in tiles), max(t.height for t in tiles)
    sheet = Image.new("RGB", (cols * cw + (cols + 1) * pad, rows * ch + (rows + 1) * pad), (12, 12, 16))
    for i, t in enumerate(tiles):
        sheet.paste(t, (pad + (i % cols) * (cw + pad), pad + (i // cols) * (ch + pad)))
    return sheet


def _save(im: Image.Image, out: str) -> str:
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(p, quality=90) if p.suffix.lower() in (".jpg", ".jpeg") else im.save(p)
    return str(p.resolve())


def contact(video: str, out: str, frames: int = 12, cols: int = 4, width: int = 480) -> Dict[str, Any]:
    dur = duration(video)
    times = [dur * (i + 0.5) / frames for i in range(frames)]
    tiles = []
    with tempfile.TemporaryDirectory() as td:
        for i, t in enumerate(times):
            fp = Path(td) / f"f{i}.png"
            grab_frame(video, t, fp, width)
            tiles.append(_label(Image.open(fp).copy(), f"{t:.2f} s", max(14, width // 22)))
    sheet = _sheet(tiles, cols)
    return {"out": _save(sheet, out), "frames": frames, "duration_s": round(dur, 2), "size": list(sheet.size), "times": [round(t, 2) for t in times]}


def grid(images: List[str], out: str, labels: Optional[List[str]] = None, cols: int = 2, cell: int = 640) -> Dict[str, Any]:
    labels = labels or [Path(p).stem for p in images]
    if len(labels) != len(images):
        raise ValueError("need one label per image")
    tiles = []
    for p, lb in zip(images, labels):
        im = Image.open(p).convert("RGB")
        im.thumbnail((cell, cell))
        tiles.append(_label(im, lb, max(14, cell // 22)))
    sheet = _sheet(tiles, cols)
    return {"out": _save(sheet, out), "images": len(images), "size": list(sheet.size)}


def side(images: List[str], out: str, labels: Optional[List[str]] = None, height: int = 720) -> Dict[str, Any]:
    """2+ images at the SAME height (aspect kept), left to right, each with a label."""
    if len(images) < 2:
        raise ValueError("side needs 2 or more images")
    labels = labels or [Path(p).stem for p in images]
    if len(labels) != len(images):
        raise ValueError("need one label per image")
    tiles = []
    for p, lb in zip(images, labels):
        im = Image.open(p).convert("RGB")
        im = im.resize((max(1, round(im.width * height / im.height)), height), Image.LANCZOS)
        tiles.append(_label(im, lb, max(14, height // 28)))
    sheet = _sheet(tiles, len(tiles))
    return {"out": _save(sheet, out), "images": len(images), "size": list(sheet.size)}


def frames(video: str, out_dir: str, times: List[float], width: Optional[int] = None) -> Dict[str, Any]:
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    files = []
    stem = Path(video).stem
    for t in times:
        fp = d / f"{stem}_{t:06.2f}s.png"
        grab_frame(video, t, fp, width)
        files.append(str(fp.resolve()))
    return {"frames": files}
