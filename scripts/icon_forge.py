#!/usr/bin/env python3
"""
icon_forge.py — Local Zero-Credit Roblox UI Icon, Game Thumbnail & VFX Flipbook Processor.
Part of RobloxForge (local zero-credit toolkit).

Capabilities:
  1. Remove solid/gradient backgrounds cleanly using OpenCV FloodFill + GrabCut + edge alpha matting
     (no heavy rembg download required; handles dark/light/colored backgrounds with zero white fringe).
  2. Auto-trim, square-center with configurable padding, and optionally add a Roblox front-page
     comic dark outline stroke + subtle drop shadow.
  3. Pack a folder of VFX PNG frames into a Roblox ParticleEmitter Flipbook sprite sheet
     (Grid2x2 / Grid4x4 / Grid8x8 at 1024x1024).
  4. Grade & resize 16:9 Roblox Game Thumbnails (1920x1080) with punchy saturation/contrast.
"""

from __future__ import annotations

import argparse
import glob
import math
import os
from pathlib import Path
from typing import Tuple

import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter


def _parse_hex_rgb(hex_color: str) -> Tuple[int, int, int]:
    s = hex_color.strip().lstrip("#")
    if len(s) != 6:
        raise ValueError(f"Expected 6-digit hex color (e.g. #10121a), got {hex_color!r}")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _estimate_border_color(bgr: np.ndarray) -> np.ndarray:
    """Sample all 4 image edges to get the dominant background color in Lab/BGR."""
    h, w = bgr.shape[:2]
    strip = max(2, min(h, w) // 40)
    border_pixels = np.concatenate(
        [
            bgr[:strip, :, :].reshape(-1, 3),
            bgr[h - strip :, :, :].reshape(-1, 3),
            bgr[:, :strip, :].reshape(-1, 3),
            bgr[:, w - strip :, :].reshape(-1, 3),
        ],
        axis=0,
    )
    return np.median(border_pixels, axis=0).astype(np.float32)


def _detect_chroma_key(bgr: np.ndarray) -> str | None:
    """Detect whether the border is a high-saturation green/magenta chroma key or low-luma dark backdrop."""
    bg_bgr = _estimate_border_color(bgr).astype(np.uint8)
    hsv = cv2.cvtColor(bg_bgr.reshape(1, 1, 3), cv2.COLOR_BGR2HSV)[0, 0]
    h, s, v = int(hsv[0]), int(hsv[1]), int(hsv[2])
    if s >= 120 and v >= 120:
        if 135 <= h <= 168:
            return "magenta"
        if 42 <= h <= 82:
            return "green"
    return None


def _remove_bg_rembg(bgr: np.ndarray) -> np.ndarray | None:
    """Optional neural background segmentation via `rembg` inside ROBLOX_FORGE_AI_DIR if available."""
    try:
        import rembg  # type: ignore
        rgba_in = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGBA)
        out = rembg.remove(Image.fromarray(rgba_in))
        return cv2.cvtColor(np.array(out), cv2.COLOR_RGBA2BGRA)
    except Exception:
        return None


def remove_background_rgba(
    bgr: np.ndarray,
    tolerance: float = 24.0,
    use_grabcut: bool = False,
    feather_px: float = 0.8,
    punch_holes: bool = False,
    bg_mode: str = "auto",
) -> np.ndarray:
    """
    Remove background from an opaque BGR image and return clean BGRA with zero halo or eroded dark outlines.

    Modes:
      - `auto`: uses high-precision chroma spill removal on magenta/green keys, else border-safe CIE Lab
        flood-fill (GrabCut is skipped on dark backgrounds so dark outlines/wheels are never eaten!).
      - `flood`: strictly border-connected Lab flood-fill + anti-aliased alpha fringe decontamination.
      - `chroma`: strong HSV + Lab key removal + color spill suppression (ideal for `#FF00FF` / `#00FF00`).
      - `grabcut`: legacy flood-fill + OpenCV GrabCut (only recommended for textured light backgrounds).
      - `ai`: attempts neural `rembg` foreground segmentation with clean fallback to `auto`.
    """
    mode = (bg_mode or "auto").strip().lower()
    if mode == "ai":
        ai_out = _remove_bg_rembg(bgr)
        if ai_out is not None:
            return ai_out
        mode = "auto"

    h, w = bgr.shape[:2]
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    bg_bgr = _estimate_border_color(bgr)
    bg_lab = cv2.cvtColor(bg_bgr.reshape(1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)[0, 0]
    chroma = _detect_chroma_key(bgr)

    if mode == "chroma" or (mode == "auto" and chroma is not None):
        # Precision chroma-key matte (never touches black ink outlines, white pages, or metallic highlights)
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
        bg_hsv = cv2.cvtColor(bg_bgr.reshape(1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2HSV)[0, 0]
        dh = np.minimum(np.abs(hsv[:, :, 0] - float(bg_hsv[0])), 180.0 - np.abs(hsv[:, :, 0] - float(bg_hsv[0])))
        dist = np.linalg.norm(lab - bg_lab.reshape(1, 1, 3), axis=2)
        bg_candidate = ((dh <= 18.0) & (hsv[:, :, 1] >= 75.0) & (hsv[:, :, 2] >= 75.0)) | (dist <= max(14.0, tolerance * 0.7))
        bg_candidate = bg_candidate.astype(np.uint8)
        use_gc = False
    else:
        # Perceptual distance from dominant border color (conservative on dark backdrops to protect outlines/wheels)
        is_dark_bg = float(bg_lab[0]) < 35.0
        eff_tol = min(tolerance, 16.0) if is_dark_bg else tolerance
        dist = np.linalg.norm(lab - bg_lab.reshape(1, 1, 3), axis=2)
        bg_candidate = (dist <= eff_tol).astype(np.uint8)
        use_gc = bool(use_grabcut and mode == "grabcut" and not is_dark_bg)

    # Connected component flood-fill strictly from image perimeter so internal details stay 100% solid
    flood = np.zeros((h + 2, w + 2), dtype=np.uint8)
    seed_mask = bg_candidate.copy()
    seeds = []
    step_x = max(1, w // 16)
    step_y = max(1, h // 16)
    for x in range(0, w, step_x):
        seeds.append((x, 0))
        seeds.append((x, h - 1))
    for y in range(0, h, step_y):
        seeds.append((0, y))
        seeds.append((w - 1, y))

    for sx, sy in seeds:
        if seed_mask[sy, sx] == 1 and flood[sy + 1, sx + 1] == 0:
            cv2.floodFill(seed_mask, flood, (sx, sy), 2)

    is_bg = (seed_mask == 2)
    if punch_holes:
        tight_dist = np.linalg.norm(lab - bg_lab.reshape(1, 1, 3), axis=2)
        tight_bg = (tight_dist <= max(10.0, tolerance * 0.45)) & (~is_bg)
        n_h, lbl_h, st_h, _ = cv2.connectedComponentsWithStats(tight_bg.astype(np.uint8), connectivity=8)
        min_hole = max(64, int(h * w * 0.004))
        for lid in range(1, n_h):
            if st_h[lid, cv2.CC_STAT_AREA] >= min_hole:
                is_bg = is_bg | (lbl_h == lid)
    fg_mask = (~is_bg).astype(np.uint8)

    if use_gc and 0.02 < (fg_mask.mean()) < 0.96:
        gc_mask = np.full((h, w), cv2.GC_PR_FGD, dtype=np.uint8)
        gc_mask[is_bg] = cv2.GC_PR_BGD
        kernel_erode = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        sure_bg = cv2.erode(is_bg.astype(np.uint8), kernel_erode, iterations=2)
        sure_fg = cv2.erode(fg_mask, kernel_erode, iterations=2)
        gc_mask[sure_bg == 1] = cv2.GC_BGD
        gc_mask[sure_fg == 1] = cv2.GC_FGD

        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)
        try:
            cv2.grabCut(bgr, gc_mask, None, bgd_model, fgd_model, 3, cv2.GC_INIT_WITH_MASK)
            fg_mask = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 1, 0).astype(np.uint8)
        except cv2.error:
            pass

    # Keep main connected components (> 0.15% image area) so thin floating parts/wheels are never dropped
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(fg_mask, connectivity=8)
    min_area = max(12, int(h * w * 0.0012))
    clean_fg = np.zeros_like(fg_mask)
    for lbl in range(1, num_labels):
        if stats[lbl, cv2.CC_STAT_AREA] >= min_area:
            clean_fg[labels == lbl] = 1
    if clean_fg.sum() > 0:
        fg_mask = clean_fg

    # Smooth anti-aliased edge feathering + color decontamination + chroma spill removal
    alpha = (fg_mask * 255).astype(np.uint8)
    if feather_px > 0:
        k = max(3, int(round(feather_px * 2)) * 2 + 1)
        alpha = cv2.GaussianBlur(alpha, (k, k), feather_px)
        core = cv2.erode(fg_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)), iterations=1)
        alpha[core == 1] = 255
        alpha[alpha < 22] = 0

    out_bgr = bgr.astype(np.float32)
    if chroma == "magenta":
        # Suppress residual pink/magenta anti-aliased edge tint
        edge_r = (alpha > 0) & (alpha < 255)
        rb_avg = (out_bgr[edge_r, 0] + out_bgr[edge_r, 2]) * 0.5
        spill = out_bgr[edge_r, 1] < rb_avg * 0.82
        out_bgr[edge_r, 0][spill] = np.minimum(out_bgr[edge_r, 0][spill], out_bgr[edge_r, 1][spill] * 1.1)
        out_bgr[edge_r, 2][spill] = np.minimum(out_bgr[edge_r, 2][spill], out_bgr[edge_r, 1][spill] * 1.1)
    edge_band = (alpha > 0) & (alpha < 250)
    if np.any(edge_band):
        a_norm = (alpha[edge_band].astype(np.float32) / 255.0)[:, None]
        decontam = (out_bgr[edge_band] - (1.0 - a_norm) * bg_bgr[None, :]) / np.maximum(a_norm, 0.30)
        out_bgr[edge_band] = np.clip(decontam, 0, 255)

    bgra = np.dstack([out_bgr.astype(np.uint8), alpha])
    return bgra


def process_ui_icon(
    input_path: str,
    output_path: str,
    size: int = 512,
    padding_ratio: float = 0.04,
    remove_bg: bool = True,
    tolerance: float = 24.0,
    use_grabcut: bool = False,
    outline_px: int = 0,
    outline_hex: str = "#10121a",
    drop_shadow: bool = False,
    punch_holes: bool = False,
    bg_mode: str = "auto",
) -> dict:
    """Convert raw art into a crisp square transparent Roblox UI Icon PNG."""
    raw = cv2.imread(input_path, cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise FileNotFoundError(f"Could not read image: {input_path}")

    if raw.ndim == 3 and raw.shape[2] == 4 and int(raw[:, :, 3].min()) < 245:
        bgra = raw
    else:
        bgr = raw[:, :, :3] if raw.ndim == 3 else cv2.cvtColor(raw, cv2.COLOR_GRAY2BGR)
        if remove_bg:
            bgra = remove_background_rgba(
                bgr,
                tolerance=tolerance,
                use_grabcut=use_grabcut,
                punch_holes=punch_holes,
                bg_mode=bg_mode,
            )
        else:
            bgra = np.dstack([bgr, np.full(bgr.shape[:2], 255, dtype=np.uint8)])

    # Trim transparent bounding box
    alpha = bgra[:, :, 3]
    ys, xs = np.where(alpha > 16)
    if len(xs) == 0 or len(ys) == 0:
        raise ValueError("Image became completely transparent after background removal; try lowering --tolerance.")
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    crop_bgra = bgra[y0:y1, x0:x1]

    # Convert to PIL RGBA for high-quality Lanczos resize & optional stroke/shadow
    crop_rgba = cv2.cvtColor(crop_bgra, cv2.COLOR_BGRA2RGBA)
    pil_fg = Image.fromarray(crop_rgba, mode="RGBA")

    extra_margin = outline_px + (int(size * 0.03) if drop_shadow else 0)
    usable = max(32, int(round(size * (1.0 - padding_ratio * 2.0))) - extra_margin * 2)
    scale = min(usable / pil_fg.width, usable / pil_fg.height)
    new_w = max(1, int(round(pil_fg.width * scale)))
    new_h = max(1, int(round(pil_fg.height * scale)))
    pil_fg = pil_fg.resize((new_w, new_h), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ox = (size - new_w) // 2
    oy = (size - new_h) // 2

    # Optional crisp Roblox comic outline stroke
    if outline_px > 0:
        fg_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        fg_layer.paste(pil_fg, (ox, oy), pil_fg)
        a_np = np.array(fg_layer.getchannel("A"))
        k = outline_px * 2 + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        dilated = cv2.dilate(a_np, kernel, iterations=1)
        dilated = cv2.GaussianBlur(dilated, (3, 3), 0.6)
        r, g, b = _parse_hex_rgb(outline_hex)
        stroke_img = Image.new("RGBA", (size, size), (r, g, b, 255))
        stroke_img.putalpha(Image.fromarray(dilated, mode="L"))

        if drop_shadow:
            sh_offset = max(3, int(round(size * 0.022)))
            sh_blur = max(2, int(round(size * 0.018)))
            sh = Image.new("RGBA", (size, size), (0, 0, 0, 150))
            sh_alpha = stroke_img.getchannel("A").filter(ImageFilter.GaussianBlur(sh_blur))
            sh.putalpha(sh_alpha)
            canvas.alpha_composite(sh, dest=(0, sh_offset))

        canvas.alpha_composite(stroke_img)
        canvas.alpha_composite(fg_layer)
    else:
        if drop_shadow:
            sh_offset = max(3, int(round(size * 0.022)))
            sh_blur = max(2, int(round(size * 0.018)))
            fg_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            fg_layer.paste(pil_fg, (ox, oy), pil_fg)
            sh = Image.new("RGBA", (size, size), (0, 0, 0, 140))
            sh.putalpha(fg_layer.getchannel("A").filter(ImageFilter.GaussianBlur(sh_blur)))
            canvas.alpha_composite(sh, dest=(0, sh_offset))
        canvas.paste(pil_fg, (ox, oy), pil_fg)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    canvas.save(output_path, format="PNG", optimize=True)
    return {
        "output": os.path.abspath(output_path),
        "size": [size, size],
        "trimmed_src": [x1 - x0, y1 - y0],
        "outline_px": outline_px,
    }


def pack_vfx_flipbook(
    input_dir: str,
    output_path: str,
    grid: int = 4,
    sheet_size: int = 1024,
    remove_bg: bool = False,
) -> dict:
    """Pack sequential PNG frames into a Roblox ParticleEmitter Flipbook sprite sheet (2x2, 4x4, or 8x8)."""
    if grid not in (2, 4, 8):
        raise ValueError("Roblox ParticleEmitter FlipbookLayout requires grid in {2, 4, 8}.")
    frames = sorted(
        glob.glob(os.path.join(input_dir, "*.png")) + glob.glob(os.path.join(input_dir, "*.jpg"))
    )
    if not frames:
        raise FileNotFoundError(f"No PNG/JPG frames found in {input_dir}")

    needed = grid * grid
    cell = sheet_size // grid
    sheet = Image.new("RGBA", (sheet_size, sheet_size), (0, 0, 0, 0))

    # Evenly sample if more frames than cells
    if len(frames) > needed:
        indices = [int(round(i * (len(frames) - 1) / (needed - 1))) for i in range(needed)]
        picked = [frames[i] for i in indices]
    else:
        picked = frames[:needed]

    for idx, fpath in enumerate(picked):
        r, c = divmod(idx, grid)
        raw = cv2.imread(fpath, cv2.IMREAD_UNCHANGED)
        if raw is None:
            continue
        if remove_bg and (raw.ndim < 3 or raw.shape[2] < 4 or int(raw[:, :, 3].min()) >= 245):
            bgr = raw[:, :, :3] if raw.ndim == 3 else cv2.cvtColor(raw, cv2.COLOR_GRAY2BGR)
            bgra = remove_background_rgba(bgr, tolerance=24.0, use_grabcut=False)
            img = Image.fromarray(cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGBA), mode="RGBA")
        else:
            img = Image.open(fpath).convert("RGBA")
        img = img.resize((cell, cell), Image.Resampling.LANCZOS)
        sheet.paste(img, (c * cell, r * cell), img)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    sheet.save(output_path, format="PNG", optimize=True)
    return {
        "output": os.path.abspath(output_path),
        "flipbook_layout": f"Enum.ParticleFlipbookLayout.Grid{grid}x{grid}",
        "sheet_size": [sheet_size, sheet_size],
        "frames_packed": len(picked),
    }


def grade_thumbnail(
    input_path: str,
    output_path: str,
    width: int = 1920,
    height: int = 1080,
    vibrance: float = 1.18,
    contrast: float = 1.08,
    sharpness: float = 1.15,
) -> dict:
    """Center-crop and color-grade an image into a crisp 16:9 Roblox Game Thumbnail."""
    img = Image.open(input_path).convert("RGB")
    target_ratio = width / float(height)
    src_ratio = img.width / float(img.height)
    if src_ratio > target_ratio:
        new_w = int(round(img.height * target_ratio))
        x0 = (img.width - new_w) // 2
        img = img.crop((x0, 0, x0 + new_w, img.height))
    else:
        new_h = int(round(img.width / target_ratio))
        y0 = (img.height - new_h) // 2
        img = img.crop((0, y0, img.width, y0 + new_h))

    img = img.resize((width, height), Image.Resampling.LANCZOS)
    img = ImageEnhance.Color(img).enhance(vibrance)
    img = ImageEnhance.Contrast(img).enhance(contrast)
    img = ImageEnhance.Sharpness(img).enhance(sharpness)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    img.save(output_path, format="PNG", optimize=True)
    return {"output": os.path.abspath(output_path), "size": [width, height]}


def generate_utility_icon(kind: str, output_path: str, size: int = 256) -> dict:
    """
    Generate crisp 4x-supersampled transparent white CoreUI-matching Topbar glyphs
    (`bag` backpack, `gear` 8-tooth cogwheel) or simple cel-shaded simulator icons (`shop_basket`)
    with zero background-removal artifacts or blocky Frame geometry.
    """
    from PIL import ImageDraw

    s4 = size * 4
    img = Image.new("RGBA", (s4, s4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    kind_l = kind.strip().lower()

    if kind_l == "bag":
        white = (255, 255, 255, 255)
        cut = (0, 0, 0, 0)
        cx = s4 // 2
        hw, hh = int(s4 * 0.28), int(s4 * 0.22)
        d.rounded_rectangle([cx - hw // 2, int(s4 * 0.14), cx + hw // 2, int(s4 * 0.14) + hh], radius=hh // 2, fill=white)
        ihw, ihh = int(s4 * 0.13), int(s4 * 0.10)
        d.rounded_rectangle([cx - ihw // 2, int(s4 * 0.195), cx + ihw // 2, int(s4 * 0.195) + ihh], radius=ihh // 2, fill=cut)
        bw, top_y, bot_y = int(s4 * 0.56), int(s4 * 0.28), int(s4 * 0.85)
        d.rounded_rectangle([cx - bw // 2, top_y, cx + bw // 2, bot_y], radius=int(s4 * 0.12), fill=white)
        seam_y = int(s4 * 0.45)
        d.rounded_rectangle([cx - int(bw * 0.40), seam_y, cx + int(bw * 0.40), seam_y + int(s4 * 0.032)], radius=int(s4 * 0.015), fill=cut)
        px0, py0, px1, py1 = cx - int(s4 * 0.17), int(s4 * 0.55), cx + int(s4 * 0.17), int(s4 * 0.77)
        d.rounded_rectangle([px0, py0, px1, py1], radius=int(s4 * 0.045), fill=cut)
        pad = int(s4 * 0.034)
        d.rounded_rectangle([px0 + pad, py0 + pad, px1 - pad, py1 - pad], radius=int(s4 * 0.024), fill=white)

    elif kind_l == "gear":
        white = (255, 255, 255, 255)
        cut = (0, 0, 0, 0)
        cx, cy = s4 * 0.5, s4 * 0.5
        r_outer = s4 * 0.42
        r_ring = s4 * 0.305
        r_hole = s4 * 0.145
        for i in range(8):
            ang = math.radians(i * 45.0)
            da_base = 0.22
            da_tip = 0.145
            pts = [
                (cx + math.cos(ang - da_base) * (r_ring * 0.92), cy + math.sin(ang - da_base) * (r_ring * 0.92)),
                (cx + math.cos(ang - da_tip) * r_outer, cy + math.sin(ang - da_tip) * r_outer),
                (cx + math.cos(ang + da_tip) * r_outer, cy + math.sin(ang + da_tip) * r_outer),
                (cx + math.cos(ang + da_base) * (r_ring * 0.92), cy + math.sin(ang + da_base) * (r_ring * 0.92)),
            ]
            d.polygon(pts, fill=white)
        d.ellipse([cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring], fill=white)
        d.ellipse([cx - r_hole, cy - r_hole, cx + r_hole, cy + r_hole], fill=cut)

    elif kind_l == "shop_basket":
        ink = (16, 18, 26, 255)
        red = (232, 46, 62, 255)
        red_hi = (255, 102, 114, 255)
        red_dk = (166, 22, 36, 255)
        stroke = max(10, int(s4 * 0.044))
        cx, cy = s4 * 0.5, s4 * 0.55
        # Soft inner shadow under handle + crisp silver/white arched handle matching 3D cartoon style
        d.arc([cx - s4 * 0.24, cy - s4 * 0.44, cx + s4 * 0.24, cy - s4 * 0.02], start=192, end=348, fill=ink, width=int(s4 * 0.115))
        d.arc([cx - s4 * 0.24, cy - s4 * 0.44, cx + s4 * 0.24, cy - s4 * 0.02], start=197, end=343, fill=(224, 232, 248, 255), width=int(s4 * 0.056))
        # Tapered trapezoid basket body with thick cartoon black ink outline
        body_pts = [(cx - s4 * 0.37, cy - s4 * 0.10), (cx + s4 * 0.37, cy - s4 * 0.10), (cx + s4 * 0.27, cy + s4 * 0.33), (cx - s4 * 0.27, cy + s4 * 0.33)]
        body_out = [(cx - s4 * 0.37 - stroke, cy - s4 * 0.10 - stroke * 0.4), (cx + s4 * 0.37 + stroke, cy - s4 * 0.10 - stroke * 0.4), (cx + s4 * 0.27 + stroke, cy + s4 * 0.33 + stroke), (cx - s4 * 0.27 - stroke, cy + s4 * 0.33 + stroke)]
        d.polygon(body_out, fill=ink)
        d.polygon(body_pts, fill=red)
        # 3 sculpted vertical ribs + subtle highlight edge
        for rx in (-0.155, 0.0, 0.155):
            bx = cx + s4 * rx
            d.rounded_rectangle([bx - s4 * 0.032, cy + s4 * 0.015, bx + s4 * 0.032, cy + s4 * 0.26], radius=int(s4 * 0.022), fill=red_dk)
        # Chunky bright red top rim lip + top specular stripe
        rim_box = [cx - s4 * 0.42, cy - s4 * 0.17, cx + s4 * 0.42, cy - s4 * 0.025]
        d.rounded_rectangle([rim_box[0] - stroke, rim_box[1] - stroke, rim_box[2] + stroke, rim_box[3] + stroke], radius=int(s4 * 0.075), fill=ink)
        d.rounded_rectangle(rim_box, radius=int(s4 * 0.055), fill=red_hi)
        d.rounded_rectangle([rim_box[0] + int(s4 * 0.05), rim_box[1] + int(s4 * 0.022), rim_box[2] - int(s4 * 0.12), rim_box[1] + int(s4 * 0.055)], radius=int(s4 * 0.02), fill=(255, 168, 176, 255))
        # Subtle playful -7 deg rotation + auto-trim to exact 4% margin!
        img = img.rotate(7, resample=Image.Resampling.BICUBIC, expand=True)
        alpha = np.array(img.getchannel("A"))
        ys, xs = np.where(alpha > 16)
        if len(xs) > 0 and len(ys) > 0:
            crop = img.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
            usable = int(round(size * 0.92))
            sc = min(usable / crop.width, usable / crop.height)
            cw, ch = max(1, int(round(crop.width * sc))), max(1, int(round(crop.height * sc)))
            resized = crop.resize((cw, ch), Image.Resampling.LANCZOS)
            out_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            out_img.paste(resized, ((size - cw) // 2, (size - ch) // 2), resized)
            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
            out_img.save(output_path, format="PNG", optimize=True)
            return {"output": os.path.abspath(output_path), "preset": kind_l, "size": [size, size]}
    else:
        raise ValueError(f"Unknown utility icon preset: {kind!r}. Choose bag, gear, or shop_basket.")

    out_img = img.resize((size, size), Image.Resampling.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    out_img.save(output_path, format="PNG", optimize=True)
    return {"output": os.path.abspath(output_path), "preset": kind_l, "size": [size, size]}


def main() -> int:
    ap = argparse.ArgumentParser(description="RobloxForge Icon, Thumbnail & VFX Flipbook Processor")
    sub = ap.add_subparsers(dest="cmd", required=True)


    p_icon = sub.add_parser("icon", help="Remove background, trim, outline & export square Roblox UI icon PNG")
    p_icon.add_argument("input", help="Input PNG/JPG path")
    p_icon.add_argument("output", help="Output PNG path")
    p_icon.add_argument("--size", type=int, default=512)
    p_icon.add_argument("--padding", type=float, default=0.04)
    p_icon.add_argument("--no-bg-remove", action="store_true")
    p_icon.add_argument("--tolerance", type=float, default=24.0)
    p_icon.add_argument("--no-grabcut", action="store_true")
    p_icon.add_argument("--bg-mode", choices=["auto", "flood", "chroma", "grabcut", "ai"], default="auto")
    p_icon.add_argument("--punch-holes", action="store_true")
    p_icon.add_argument("--outline", type=int, default=0, help="Comic outline thickness in px (e.g. 6)")
    p_icon.add_argument("--outline-color", default="#10121a")
    p_icon.add_argument("--shadow", action="store_true", help="Add soft drop shadow")

    p_flip = sub.add_parser("flipbook", help="Pack PNG frames into Roblox ParticleEmitter Flipbook sprite sheet")
    p_flip.add_argument("input_dir", help="Folder containing sequential frames")
    p_flip.add_argument("output", help="Output 1024x1024 PNG sprite sheet")
    p_flip.add_argument("--grid", type=int, default=4, choices=[2, 4, 8])
    p_flip.add_argument("--size", type=int, default=1024)
    p_flip.add_argument("--remove-bg", action="store_true")

    p_thumb = sub.add_parser("thumbnail", help="Crop & color-grade 16:9 Roblox Game Thumbnail")
    p_thumb.add_argument("input")
    p_thumb.add_argument("output")
    p_thumb.add_argument("--width", type=int, default=1920)
    p_thumb.add_argument("--height", type=int, default=1080)

    args = ap.parse_args()
    if args.cmd == "icon":
        res = process_ui_icon(
            args.input,
            args.output,
            size=args.size,
            padding_ratio=args.padding,
            remove_bg=not args.no_bg_remove,
            tolerance=args.tolerance,
            use_grabcut=not args.no_grabcut,
            outline_px=args.outline,
            outline_hex=args.outline_color,
            drop_shadow=args.shadow,
            punch_holes=args.punch_holes,
            bg_mode=args.bg_mode,
        )
    elif args.cmd == "flipbook":
        res = pack_vfx_flipbook(args.input_dir, args.output, grid=args.grid, sheet_size=args.size, remove_bg=args.remove_bg)
    else:
        res = grade_thumbnail(args.input, args.output, width=args.width, height=args.height)

    import json
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
