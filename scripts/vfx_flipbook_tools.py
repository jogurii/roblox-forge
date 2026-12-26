#!/usr/bin/env python3
"""Video-to-flipbook keying, density-ramp color grading, and VFX texture audit for RobloxForge.

Adapted from MIT-licensed concepts and keying math in kanaworksai-hue/effekseer-vfx-skill
(vfxkit/video.py and vfxkit/texture_audit.py). Targets Roblox ParticleEmitter FlipbookLayout
(2x2, 4x4, 8x8 up to 1024x1024) with straight-alpha RGBA output and strict border-touch checks.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

FPS = 24

ELEMENT_RAMPS: dict[str, list[tuple[float, tuple[int, int, int]]]] = {
    "fire": [(0.0, (48, 8, 2)), (0.35, (210, 48, 8)), (0.72, (255, 168, 36)), (1.0, (255, 250, 228))],
    "ice": [(0.0, (10, 32, 72)), (0.38, (46, 148, 232)), (0.76, (164, 234, 255)), (1.0, (245, 253, 255))],
    "lightning": [(0.0, (24, 18, 86)), (0.4, (92, 138, 255)), (0.75, (196, 228, 255)), (1.0, (255, 255, 255))],
    "poison": [(0.0, (12, 38, 10)), (0.4, (56, 178, 38)), (0.76, (176, 246, 72)), (1.0, (240, 255, 210))],
    "dark": [(0.0, (16, 4, 28)), (0.42, (98, 24, 168)), (0.76, (192, 92, 255)), (1.0, (246, 224, 255))],
    "holy": [(0.0, (68, 42, 8)), (0.38, (232, 178, 42)), (0.75, (255, 236, 146)), (1.0, (255, 254, 240))],
    "water": [(0.0, (8, 38, 64)), (0.4, (28, 132, 206)), (0.76, (132, 222, 248)), (1.0, (240, 252, 255))],
    "wind": [(0.0, (28, 52, 48)), (0.42, (118, 204, 186)), (0.78, (206, 246, 236)), (1.0, (248, 255, 252))],
}


def _find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("ffmpeg not found on PATH")
    return exe


def _decode_frames(video: Path, tmp: Path, fps: int = FPS) -> list[Path]:
    cmd = [_find_ffmpeg(), "-v", "error", "-i", str(video), "-vf", f"fps={fps}", str(tmp / "f_%05d.png")]
    subprocess.run(cmd, check=True)
    files = sorted(tmp.glob("f_*.png"))
    if not files:
        raise RuntimeError(f"no frames decoded from {video}")
    return files


def _key_black_frame(path: Path, floor: float, gain: float, dehaze: float) -> np.ndarray:
    img = np.asarray(Image.open(path).convert("RGB"), np.float32) / 255.0
    h, w = img.shape[:2]
    b = max(2, int(min(h, w) * 0.06))
    ring = np.concatenate(
        [img[:b].reshape(-1, 3), img[-b:].reshape(-1, 3), img[:, :b].reshape(-1, 3), img[:, -b:].reshape(-1, 3)]
    )
    haze = np.median(ring, axis=0) * dehaze
    img = np.clip((img - haze) / np.maximum(1.0 - haze, 1e-3), 0.0, 1.0)
    alpha = np.clip((img.max(axis=-1) - floor) / max(1.0 - floor, 1e-3) * gain, 0.0, 1.0) ** 0.9
    rgb = np.clip(img * gain / np.maximum(alpha, 1e-3)[..., None], 0.0, 1.0) * (alpha[..., None] > 0.002)
    return np.dstack([rgb, alpha])


def _save_contact_sheet(sheet: Image.Image, path: Path, width: int = 1024, bg: tuple[int, int, int] = (95, 120, 150)) -> None:
    back = Image.new("RGBA", sheet.size, bg + (255,))
    back.alpha_composite(sheet)
    h = round(width * sheet.height / sheet.width)
    path.parent.mkdir(parents=True, exist_ok=True)
    back.convert("RGB").resize((width, h), Image.Resampling.LANCZOS).save(path, quality=88)


def video_to_flipbook(
    video: str | Path,
    output: str | Path,
    grid: int = 4,
    sheet_size: int = 1024,
    start: int = -1,
    end: int = -1,
    floor: float = 0.06,
    gain: float = 1.3,
    dehaze: float = 1.0,
    pad: float = 1.06,
    radius: float = 0.38,
    feather: float = 0.12,
    mask_power: float = 2.0,
    gutter: int = 6,
    contact_sheet: str | Path | None = None,
) -> dict[str, Any]:
    """Convert a black-background VFX clip into a straight-alpha Roblox ParticleEmitter flipbook."""
    src = Path(video)
    out = Path(output)
    if not src.is_file():
        raise FileNotFoundError(f"video not found: {src}")
    if grid not in (2, 4, 8):
        raise ValueError("grid must be 2, 4, or 8 for Roblox ParticleEmitter.FlipbookLayout")
    if sheet_size < 128 or sheet_size > 1024 or sheet_size % grid != 0:
        raise ValueError("sheet_size must be 128..1024 and divisible by grid")

    cell = sheet_size // grid
    if gutter < 2 or cell - 2 * gutter < 16:
        raise ValueError(f"gutter {gutter} is too large for cell size {cell}")

    n = grid * grid
    tmp = Path(tempfile.mkdtemp(prefix="rforge-vfb-"))
    try:
        files = _decode_frames(src, tmp, FPS)
        cover = np.array(
            [float((np.asarray(Image.open(f).convert("L"), np.float32) / 255.0 > floor + 0.04).mean()) for f in files]
        )
        active = np.where(cover > max(cover.max() * 0.02, 1e-4))[0]
        s = start if start >= 0 else (int(active[0]) if len(active) else 0)
        e = end if end >= 0 else (int(active[-1]) if len(active) else len(files) - 1)
        if s < 0 or e >= len(files) or e <= s:
            raise ValueError(f"invalid frame span {s}..{e} for clip with {len(files)} frames")

        pick = [round(s + i * (e - s) / max(n - 1, 1)) for i in range(n)]
        keyed = [_key_black_frame(files[i], floor, gain, dehaze) for i in pick]
        h, w = keyed[0].shape[:2]

        union = np.zeros((h, w), dtype=bool)
        for fr in keyed:
            union |= fr[..., 3] > 0.03
        ys, xs = np.where(union)
        if not len(xs):
            raise ValueError("no visible pixels in picked span; lower --floor or check the clip")

        cy, cx = (ys.min() + ys.max()) / 2.0, (xs.min() + xs.max()) / 2.0
        half = max((xs.max() - xs.min()) / 2.0, (ys.max() - ys.min()) / 2.0) * pad
        half = min(half, w / 2.0, h / 2.0)
        cy = float(np.clip(cy, half, h - half))
        cx = float(np.clip(cx, half, w - half))
        crop_box = (int(cx - half), int(cy - half), int(cx + half), int(cy + half))

        inner = cell - 2 * gutter
        wob = 0.04
        limit = 0.5 - 1.5 / inner
        eff_radius = min(radius, limit - wob - feather / 2.0)

        yy, xx = np.mgrid[0:inner, 0:inner].astype(np.float32) / max(inner - 1, 1)
        rad = (np.abs(xx - 0.5) ** mask_power + np.abs(yy - 0.5) ** mask_power) ** (1.0 / mask_power)
        theta = np.arctan2(yy - 0.5, xx - 0.5)

        sheet = Image.new("RGBA", (sheet_size, sheet_size), (0, 0, 0, 0))
        for k, fr in enumerate(keyed):
            im = Image.fromarray((fr * 255.0 + 0.5).astype(np.uint8)).crop(crop_box).resize((inner, inner), Image.Resampling.LANCZOS)
            arr = np.asarray(im, np.float32).copy()
            ph = k * 0.07
            wobble = wob * (0.47 * np.sin(5 * theta + 1.3 + ph) + 0.33 * np.sin(9 * theta + 4.1 - ph * 1.7) + 0.2 * np.sin(17 * theta + 0.6 + ph * 2.3))
            mask = np.clip((eff_radius + wobble - rad) / max(feather, 1e-4) + 0.5, 0.0, 1.0)
            arr[..., 3] *= mask * mask * (3.0 - 2.0 * mask)
            sheet.paste(Image.fromarray(arr.astype(np.uint8)), ((k % grid) * cell + gutter, (k // grid) * cell + gutter))

        alpha = np.asarray(sheet)[..., 3]
        bad_cells = []
        for k in range(n):
            r0, c0 = (k // grid) * cell, (k % grid) * cell
            border_max = max(
                int(alpha[r0 : r0 + 2, c0 : c0 + cell].max()),
                int(alpha[r0 + cell - 2 : r0 + cell, c0 : c0 + cell].max()),
                int(alpha[r0 : r0 + cell, c0 : c0 + 2].max()),
                int(alpha[r0 : r0 + cell, c0 + cell - 2 : c0 + cell].max()),
            )
            if border_max > 0:
                bad_cells.append(k)
        if bad_cells:
            raise ValueError(f"cell borders not transparent in cells {bad_cells[:8]}: raise --gutter or lower --radius")

        out.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(out)
        if contact_sheet:
            _save_contact_sheet(sheet, Path(contact_sheet))

        return {
            "ok": True,
            "video": str(src),
            "output": str(out.resolve()),
            "grid": f"{grid}x{grid}",
            "flipbook_layout": f"Grid{grid}x{grid}",
            "sheet_size": [sheet_size, sheet_size],
            "cell_size": cell,
            "frames_total": len(files),
            "frame_span": [s, e],
            "picked_frames": pick,
            "contact_sheet": str(Path(contact_sheet).resolve()) if contact_sheet else None,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _eval_ramp(stops: list[tuple[float, tuple[int, int, int]]], x: np.ndarray) -> np.ndarray:
    out = np.zeros(x.shape + (3,), dtype=np.float32)
    for idx in range(len(stops) - 1):
        p0, c0 = stops[idx]
        p1, c1 = stops[idx + 1]
        t = np.clip((x - p0) / max(p1 - p0, 1e-5), 0.0, 1.0)
        sel = (x >= p0) & (x <= p1 if idx == len(stops) - 2 else x < p1)
        for ch in range(3):
            out[..., ch] = np.where(sel, (c0[ch] + (c1[ch] - c0[ch]) * t) / 255.0, out[..., ch])
    return out


def grade_flipbook(
    sheet_path: str | Path,
    output: str | Path,
    element: str = "fire",
    grid: int = 4,
    erode: float = 0.0,
    fade_tail: float = 0.25,
    cool_tail: float = 0.0,
) -> dict[str, Any]:
    """Recolor a flipbook by density ramp (dark rim -> body -> light -> hot core) and fade the tail."""
    if element not in ELEMENT_RAMPS:
        raise ValueError(f"unknown element {element!r}; choose from {sorted(ELEMENT_RAMPS)}")
    src = Path(sheet_path)
    out = Path(output)
    arr = np.asarray(Image.open(src).convert("RGBA"), np.float32) / 255.0
    h, w = arr.shape[:2]
    cell_h, cell_w = h // grid, w // grid
    alpha = arr[..., 3].copy()
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    if erode > 0.0:
        alpha = np.clip((alpha - erode) / max(1.0 - erode, 1e-3), 0.0, 1.0)
    density = np.clip(alpha * (0.5 + 0.5 * lum), 0.0, 1.0)
    rgb = _eval_ramp(ELEMENT_RAMPS[element], density)

    n = grid * grid
    if fade_tail > 0.0 or cool_tail > 0.0:
        tail_start = int(n * (1.0 - max(fade_tail, cool_tail)))
        for k in range(tail_start, n):
            r0, c0 = (k // grid) * cell_h, (k % grid) * cell_w
            prog = (k - tail_start + 1) / max(n - tail_start, 1)
            if fade_tail > 0.0:
                alpha[r0 : r0 + cell_h, c0 : c0 + cell_w] *= max(0.0, 1.0 - prog)
            if cool_tail > 0.0:
                smoke = np.array([0.22, 0.22, 0.25], dtype=np.float32)
                mix = min(1.0, prog * cool_tail)
                rgb[r0 : r0 + cell_h, c0 : c0 + cell_w] = rgb[r0 : r0 + cell_h, c0 : c0 + cell_w] * (1.0 - mix) + smoke * mix

    res = np.dstack([np.clip(rgb, 0.0, 1.0), np.clip(alpha, 0.0, 1.0)])
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((res * 255.0 + 0.5).astype(np.uint8)).save(out)
    return {
        "ok": True,
        "input": str(src.resolve()),
        "output": str(out.resolve()),
        "element": element,
        "grid": f"{grid}x{grid}",
        "fade_tail": fade_tail,
        "cool_tail": cool_tail,
    }


def _cell_metrics(im: Image.Image) -> dict[str, Any]:
    rgba = np.asarray(im.convert("RGBA"), np.float32) / 255.0
    a = rgba[..., 3] if rgba[..., 3].min() < 0.999 else rgba[..., :3].mean(axis=2)
    mask = a > (8.0 / 255.0)
    ys, xs = np.where(mask)
    weight = float(a.sum())
    h, w = a.shape
    touches_border = bool(mask[0, :].any() or mask[-1, :].any() or mask[:, 0].any() or mask[:, -1].any())
    small = {}
    for sz in (64, 32):
        sub = np.asarray(im.convert("RGBA").resize((sz, sz), Image.Resampling.LANCZOS), np.float32) / 255.0
        sa = sub[..., 3] if sub[..., 3].min() < 0.999 else sub[..., :3].mean(axis=2)
        small[str(sz)] = round(float((sa > 0.1).mean()), 4)
    return {
        "coverage": round(float(mask.mean()), 4),
        "bbox": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1] if len(xs) else None,
        "centroid": [
            round(float((a * np.indices((h, w))[1]).sum() / weight / w), 4),
            round(float((a * np.indices((h, w))[0]).sum() / weight / h), 4),
        ] if weight > 0 else None,
        "touches_border": touches_border,
        "small_coverage": small,
    }


def audit_vfx_texture(image_path: str | Path, grid: int | None = None) -> dict[str, Any]:
    """Audit a VFX texture or flipbook sheet for border clipping, empty cells, and small-size readability."""
    src = Path(image_path)
    im = Image.open(src).convert("RGBA")
    w, h = im.size
    warnings: list[str] = []
    if w > 1024 or h > 1024:
        warnings.append(f"size {w}x{h} exceeds Roblox 1024x1024 texture cap")
    if grid is None:
        m = _cell_metrics(im)
        if m["touches_border"]:
            warnings.append("visible pixels touch image border (will show hard quad edge on ParticleEmitter)")
        if m["coverage"] < 0.01:
            warnings.append("texture is nearly empty (<1% coverage)")
        return {"ok": not warnings, "path": str(src.resolve()), "size": [w, h], "metrics": m, "warnings": warnings}

    cw, ch = w // grid, h // grid
    border_cells: list[int] = []
    empty_cells: list[int] = []
    cells = []
    for k in range(grid * grid):
        r0, c0 = (k // grid) * ch, (k % grid) * cw
        cm = _cell_metrics(im.crop((c0, r0, c0 + cw, r0 + ch)))
        cells.append({"cell": k, **cm})
        if cm["touches_border"]:
            border_cells.append(k)
        if cm["coverage"] < 0.002:
            empty_cells.append(k)
    if border_cells:
        warnings.append(f"cells touching border: {border_cells}")
    if len(empty_cells) > (grid * grid) // 2:
        warnings.append(f"more than half of flipbook cells are empty: {empty_cells}")
    return {
        "ok": not warnings,
        "path": str(src.resolve()),
        "size": [w, h],
        "grid": f"{grid}x{grid}",
        "border_cells": border_cells,
        "empty_cells": empty_cells,
        "warnings": warnings,
        "cells": cells,
    }


def make_first_frame(image_path: str | Path, output: str | Path, size: int = 1024, scale: float = 0.72) -> dict[str, Any]:
    """Place a generated element image on pure black at a centered scale for image-to-video VFX clips."""
    src = Path(image_path)
    out = Path(output)
    im = Image.open(src).convert("RGBA")
    target = int(size * scale)
    im.thumbnail((target, target), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (size, size), (0, 0, 0))
    x = (size - im.width) // 2
    y = (size - im.height) // 2
    canvas.paste(im, (x, y), im)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return {"ok": True, "input": str(src.resolve()), "output": str(out.resolve()), "size": [size, size], "scale": scale}
