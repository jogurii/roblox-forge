"""sheet-split: cut a turnaround / concept sheet on a plain background into one image per view.

Usage (through the CLI):
  forge_cli.py sheet-split creature_sheet.png assets/creature/views --names front side back three_quarter
Takes the background colour as the most common colour along the image border, keeps the tallest row of
figures (a palette strip or caption row under the views is skipped), splits that row at empty columns, and
writes each view on a square canvas of the background colour at one shared scale and ground line (view_<name>.png), plus boxes.png
showing what was cut.
Self-check: boxes.png has one box per view, in the same left-to-right order as --names.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _runs(mask_1d, min_gap: int, min_len: int) -> List[Tuple[int, int]]:
    runs, start, gap = [], None, 0
    for i, on in enumerate(mask_1d):
        if on:
            if start is None:
                start = i
            gap = 0
        elif start is not None:
            gap += 1
            if gap >= min_gap:
                end = i - gap + 1
                if end - start >= min_len:
                    runs.append((start, end))
                start, gap = None, 0
    if start is not None and len(mask_1d) - start >= min_len:
        runs.append((start, len(mask_1d) - gap))
    return runs


def split(sheet: str, out_dir: str, names: Optional[List[str]] = None, threshold: int = 28,
          pad: float = 0.08, size: int = 1024) -> Dict[str, Any]:
    import numpy as np
    from PIL import Image, ImageDraw

    src = Path(sheet).resolve()
    if not src.is_file():
        return {"ok": False, "error": f"sheet not found: {src}"}
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    h, w = a.shape[:2]
    k = max(2, min(h, w) // 200)
    border = np.concatenate([a[:k].reshape(-1, 3), a[-k:].reshape(-1, 3),
                             a[:, :k].reshape(-1, 3), a[:, -k:].reshape(-1, 3)])
    bins = border // 16
    keys, counts = np.unique(bins, axis=0, return_counts=True)
    top = keys[counts.argmax()]
    bg = border[(bins == top).all(axis=1)].mean(axis=0)
    mask = np.abs(a - bg).max(axis=2) > threshold

    rows = _runs(mask.mean(axis=1) > 0.002, min_gap=max(3, h // 80), min_len=h // 20)
    if not rows:
        return {"ok": False, "error": "no figures found; is the background plain?"}
    y0, y1 = max(rows, key=lambda r: r[1] - r[0])
    band = mask[y0:y1]
    cols = _runs(band.mean(axis=0) > 0.002, min_gap=max(3, w // 100), min_len=w // 40)
    if not cols:
        return {"ok": False, "error": "no separate views found in the main row"}

    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    names = list(names or [])
    bg_t = tuple(int(v) for v in bg)
    views = []
    preview = im.copy()
    d = ImageDraw.Draw(preview)
    spans = []
    for x0, x1 in cols:
        ys = np.where(band[:, x0:x1].any(axis=1))[0]
        spans.append((x0, x1, y0 + int(ys[0]), y0 + int(ys[-1]) + 1))
    # one scale and one ground line for every view, so multi-view generators see the views as one object
    side = int(max(max(x1 - x0, by1 - by0) for x0, x1, by0, by1 in spans) * (1 + 2 * pad))
    ground = max(by1 for *_, by1 in spans)
    for i, (x0, x1, by0, by1) in enumerate(spans):
        crop = im.crop((x0, by0, x1, by1))
        canvas = Image.new("RGB", (side, side), bg_t)
        top = (side + max(b1 - b0 for *_, b0, b1 in spans)) // 2 - (ground - by0)
        canvas.paste(crop, ((side - crop.width) // 2, top))
        canvas = canvas.resize((size, size), Image.LANCZOS)
        name = names[i] if i < len(names) else f"{i + 1}"
        dst = out / f"view_{name}.png"
        canvas.save(dst)
        d.rectangle([x0, by0, x1, by1], outline=(255, 40, 120), width=max(2, w // 400))
        d.text((x0 + 6, by0 + 6), name, fill=(255, 40, 120))
        views.append({"name": name, "box": [int(x0), by0, int(x1), by1], "file": str(dst)})
    preview.save(out / "boxes.png")
    report: Dict[str, Any] = {"ok": True, "views": views, "boxes": str(out / "boxes.png"),
                              "background": "#%02x%02x%02x" % bg_t}
    if names and len(names) != len(views):
        report["ok"] = False
        report["warning"] = f"found {len(views)} views but {len(names)} names; check boxes.png"
    return report
