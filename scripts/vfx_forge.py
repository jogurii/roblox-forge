#!/usr/bin/env python3
"""
vfx_forge.py — Procedural 2D VFX Textures, Animated Flipbooks, 3D VFX Meshes (bpy), & Luau Aura/Ability System.
Part of RobloxForge (Zero-Credit Tier 1 + Headless Blender VFX Pipeline).

Generates clean white/luminance-alpha RGBA textures (tint any element via ColorSequence + LightEmission=1):
  - Texture presets : shockwave_ring, slash_arc, magic_circle, star_flare, lightning_streak,
                      aura_wisps, fracture_cracks, wind_ribbon
  - Flipbook presets: lightning_arc, plasma_burst, slash_sweep, aura_flames, void_vortex
  - 3D VFX meshes   : tornado_cone, slash_crescent, shockwave_torus, impact_crown, dome_barrier, orbital_halo
  - Luau module     : ForgeVFX (Auras, Egg/Pet Mutations, Multi-Beat Abilities, LOD & Low-GFX)
"""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image

VFX_TEXTURE_PRESETS = (
    "shockwave_ring",
    "slash_arc",
    "magic_circle",
    "star_flare",
    "lightning_streak",
    "aura_wisps",
    "fracture_cracks",
    "wind_ribbon",
)

VFX_FLIPBOOK_PRESETS = (
    "lightning_arc",
    "plasma_burst",
    "slash_sweep",
    "aura_flames",
    "void_vortex",
)

VFX_MESH_PRESETS = (
    "tornado_cone",
    "slash_crescent",
    "shockwave_torus",
    "impact_crown",
    "dome_barrier",
    "orbital_halo",
)


def _alpha_to_white_rgba(alpha_f: np.ndarray, edge_glow: float = 0.0) -> Image.Image:
    """Convert normalized [0..1] energy intensity into pure-white premultiplied-friendly RGBA for Roblox LightEmission."""
    a = np.clip(alpha_f, 0.0, 1.0)
    if edge_glow > 0:
        blur = cv2.GaussianBlur(a.astype(np.float32), (0, 0), max(1.0, edge_glow))
        a = np.clip(np.maximum(a, blur * 0.72), 0.0, 1.0)
    h, w = a.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[:, :, 0] = 255
    rgba[:, :, 1] = 255
    rgba[:, :, 2] = 255
    rgba[:, :, 3] = np.clip(np.round(a * 255.0), 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")


def _grid_polar(size: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    nx = (x - (size - 1) * 0.5) / (size * 0.5)
    ny = (y - (size - 1) * 0.5) / (size * 0.5)
    r = np.sqrt(nx * nx + ny * ny)
    theta = np.arctan2(ny, nx)
    return nx, ny, r, theta


def _draw_lightning_chain(
    canvas: np.ndarray,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    thickness: float,
    rng: np.random.Generator,
    jitter: float,
    branches: int = 2,
    depth: int = 5,
) -> None:
    pts: List[Tuple[float, float]] = [p0, p1]
    disp = jitter
    for _ in range(depth):
        new_pts: List[Tuple[float, float]] = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            mx = (a[0] + b[0]) * 0.5
            my = (a[1] + b[1]) * 0.5
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(dx, dy) + 1e-6
            px, py = -dy / ln, dx / ln
            off = float(rng.normal(0.0, disp))
            new_pts.append((mx + px * off, my + py * off))
            new_pts.append(b)
        pts = new_pts
        disp *= 0.54

    ip = np.array([(int(round(x)), int(round(y))) for x, y in pts], dtype=np.int32)
    cv2.polylines(canvas, [ip], False, 1.0, max(1, int(round(thickness))), lineType=cv2.LINE_AA)
    if branches > 0 and len(pts) > 6:
        for _ in range(branches):
            idx = int(rng.integers(len(pts) // 4, (len(pts) * 3) // 4))
            bx, by = pts[idx]
            ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0]) + float(rng.choice([-1.0, 1.0])) * float(rng.uniform(0.35, 0.95))
            blen = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * float(rng.uniform(0.28, 0.52))
            _draw_lightning_chain(
                canvas,
                (bx, by),
                (bx + math.cos(ang) * blen, by + math.sin(ang) * blen),
                max(1.0, thickness * 0.55),
                rng,
                jitter * 0.45,
                branches=0,
                depth=4,
            )


def _render_vfx_array(preset: str, size: int = 512, seed: int = 42, phase: float = 0.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    nx, ny, r, theta = _grid_polar(size)

    if preset == "shockwave_ring":
        rad = 0.72 + 0.08 * math.sin(phase * math.pi)
        outer = np.exp(-((r - rad) ** 2) / (2.0 * (0.045 ** 2)))
        inner = np.exp(-((r - (rad - 0.14)) ** 2) / (2.0 * (0.085 ** 2))) * 0.55
        noise = cv2.GaussianBlur(rng.uniform(0.6, 1.15, (size, size)).astype(np.float32), (0, 0), size * 0.015)
        edge_mask = np.clip(1.0 - np.maximum(0.0, r - 0.96) * 20.0, 0.0, 1.0)
        return np.clip((outer + inner) * noise * edge_mask, 0.0, 1.0)

    if preset == "slash_arc":
        rot = theta - phase * 2.0 * math.pi
        ang = np.arctan2(np.sin(rot), np.cos(rot))
        taper = np.clip(np.cos(ang * 0.72), 0.0, 1.0) ** 1.6
        arc_r = 0.68 - 0.10 * (ang ** 2)
        thick = 0.045 + 0.11 * taper
        arc = np.exp(-((r - arc_r) ** 2) / (2.0 * (thick ** 2))) * taper
        core = np.exp(-((r - (arc_r + 0.03)) ** 2) / (2.0 * (0.018 ** 2))) * taper
        return np.clip(arc * 0.85 + core * 0.65, 0.0, 1.0)

    if preset == "magic_circle":
        img = np.zeros((size, size), dtype=np.float32)
        c = size // 2
        for rad_n, thk in ((0.88, 6), (0.80, 2), (0.64, 4), (0.36, 3), (0.16, 2)):
            cv2.circle(img, (c, c), int(rad_n * c), 1.0, max(1, int(thk * size / 512)), lineType=cv2.LINE_AA)
        # Draw inscribed hexagram / dual triangles
        for offset in (0.0, math.pi / 3.0):
            tri = []
            for k in range(3):
                a = offset + phase * 2.0 * math.pi + k * (2.0 * math.pi / 3.0)
                tri.append((int(c + math.cos(a) * 0.79 * c), int(c + math.sin(a) * 0.79 * c)))
            cv2.polylines(img, [np.array(tri, dtype=np.int32)], True, 0.92, max(1, int(3 * size / 512)), lineType=cv2.LINE_AA)
        # Runic perimeter ticks
        for k in range(24):
            a = k * (2.0 * math.pi / 24.0) + phase
            p_in = (int(c + math.cos(a) * 0.67 * c), int(c + math.sin(a) * 0.67 * c))
            p_out = (int(c + math.cos(a) * 0.77 * c), int(c + math.sin(a) * 0.77 * c))
            w = max(1, int((4 if k % 3 == 0 else 2) * size / 512))
            cv2.line(img, p_in, p_out, 0.85, w, lineType=cv2.LINE_AA)
        glow = cv2.GaussianBlur(img, (0, 0), max(2.0, size * 0.012))
        return np.clip(img + glow * 0.65, 0.0, 1.0)

    if preset == "star_flare":
        core = np.exp(-(r ** 2) / (2.0 * (0.11 ** 2)))
        rays_h = np.exp(-((np.abs(ny) / 0.032) ** 1.3)) * np.exp(-((np.abs(nx) / 0.82) ** 1.8))
        rays_v = np.exp(-((np.abs(nx) / 0.032) ** 1.3)) * np.exp(-((np.abs(ny) / 0.82) ** 1.8))
        dx1 = (nx + ny) * 0.7071
        dy1 = (nx - ny) * 0.7071
        diag1 = np.exp(-((np.abs(dy1) / 0.022) ** 1.4)) * np.exp(-((np.abs(dx1) / 0.48) ** 2.0)) * 0.65
        diag2 = np.exp(-((np.abs(dx1) / 0.022) ** 1.4)) * np.exp(-((np.abs(dy1) / 0.48) ** 2.0)) * 0.65
        halo = np.exp(-(r ** 2) / (2.0 * (0.28 ** 2))) * 0.55
        return np.clip(core + rays_h + rays_v + diag1 + diag2 + halo, 0.0, 1.0)

    if preset == "lightning_streak":
        canvas = np.zeros((size, size), dtype=np.float32)
        margin = int(size * 0.08)
        _draw_lightning_chain(
            canvas,
            (size * 0.5 + float(rng.uniform(-0.08, 0.08)) * size, margin),
            (size * 0.5 + float(rng.uniform(-0.12, 0.12)) * size, size - margin),
            thickness=max(2.0, size * 0.012),
            rng=rng,
            jitter=size * 0.14,
            branches=3,
            depth=5,
        )
        glow = cv2.GaussianBlur(canvas, (0, 0), max(2.0, size * 0.024))
        return np.clip(canvas * 0.95 + glow * 0.9, 0.0, 1.0)

    if preset == "aura_wisps":
        base = np.exp(-(r ** 2) / (2.0 * (0.36 ** 2)))
        swirl = 0.5 + 0.5 * np.sin(theta * 5.0 + r * 6.5 - phase * 2.0 * math.pi)
        noise = cv2.GaussianBlur(rng.uniform(0.0, 1.0, (size, size)).astype(np.float32), (0, 0), size * 0.045)
        noise = (noise - noise.min()) / max(1e-5, float(noise.max() - noise.min()))
        wisps = base * (0.45 + 0.55 * swirl) * (0.45 + 0.75 * noise)
        fade = np.clip(1.0 - np.maximum(0.0, r - 0.85) * 6.5, 0.0, 1.0)
        return np.clip(wisps * fade, 0.0, 1.0)

    if preset == "fracture_cracks":
        canvas = np.zeros((size, size), dtype=np.float32)
        c = size * 0.5
        spokes = 7
        for i in range(spokes):
            a = (i / spokes) * 2.0 * math.pi + float(rng.uniform(-0.25, 0.25))
            end = (c + math.cos(a) * size * 0.44, c + math.sin(a) * size * 0.44)
            _draw_lightning_chain(canvas, (c, c), end, max(2.0, size * 0.014), rng, size * 0.06, branches=2, depth=4)
        glow = cv2.GaussianBlur(canvas, (0, 0), max(1.5, size * 0.014))
        return np.clip(canvas + glow * 0.7, 0.0, 1.0)

    if preset == "wind_ribbon":
        # Tileable horizontal motion streaks for scrolling Beams & Trails
        raw = rng.uniform(0.0, 1.0, (size, size)).astype(np.float32)
        horiz = cv2.GaussianBlur(raw, (max(3, (size // 6) | 1), max(3, (size // 42) | 1)), 0)
        horiz = (horiz - horiz.min()) / max(1e-5, float(horiz.max() - horiz.min()))
        v_env = np.exp(-((np.abs(ny) / 0.55) ** 2.4))
        band = np.clip((horiz ** 1.8) * 1.45, 0.0, 1.0) * v_env
        return np.clip(band, 0.0, 1.0)

    raise ValueError(f"Unknown VFX texture preset {preset!r}. Choose from {VFX_TEXTURE_PRESETS}")


def generate_vfx_texture(
    preset: str,
    output_path: str,
    size: int = 512,
    seed: int = 42,
) -> Dict[str, Any]:
    """Generate a crisp pure-white + alpha procedural VFX texture ready for Roblox LightEmission=1."""
    if preset not in VFX_TEXTURE_PRESETS:
        raise ValueError(f"Unknown preset {preset!r}. Choose from {VFX_TEXTURE_PRESETS}")
    arr = _render_vfx_array(preset, size=size, seed=seed, phase=0.0)
    img = _alpha_to_white_rgba(arr, edge_glow=size * 0.008)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    img.save(output_path, format="PNG", optimize=True)
    return {
        "output": os.path.abspath(output_path),
        "preset": preset,
        "size": [size, size],
        "roblox_tip": "Upload via `forge_cli.py upload` -> use `image_rbxassetid` with LightEmission=1 and ColorSequence tint.",
    }


def generate_vfx_flipbook(
    preset: str,
    output_path: str,
    grid: int = 4,
    sheet_size: int = 1024,
    seed: int = 42,
) -> Dict[str, Any]:
    """Generate a procedural animated VFX flipbook sprite sheet (2x2, 4x4, or 8x8) in < 1 second offline."""
    if preset not in VFX_FLIPBOOK_PRESETS:
        raise ValueError(f"Unknown flipbook preset {preset!r}. Choose from {VFX_FLIPBOOK_PRESETS}")
    if grid not in (2, 4, 8):
        raise ValueError("Roblox ParticleEmitter FlipbookLayout requires grid in {2, 4, 8}.")

    total = grid * grid
    cell = sheet_size // grid
    sheet = Image.new("RGBA", (sheet_size, sheet_size), (0, 0, 0, 0))

    for i in range(total):
        t = i / max(1, total - 1)
        r_idx, c_idx = divmod(i, grid)
        nx, ny, rad, theta = _grid_polar(cell)
        rng = np.random.default_rng(seed + i * 31)

        if preset == "lightning_arc":
            frame = _render_vfx_array("lightning_streak", size=cell, seed=seed + i * 17, phase=t)
            fade = math.sin(min(1.0, t + 0.08) * math.pi * 0.92)
            frame *= max(0.35, fade)
        elif preset == "plasma_burst":
            ring_r = 0.14 + 0.74 * (t ** 0.72)
            thick = 0.05 + 0.06 * (1.0 - t)
            ring = np.exp(-((rad - ring_r) ** 2) / (2.0 * (thick ** 2)))
            sparks = np.exp(-(rad ** 2) / (2.0 * ((0.18 * (1.0 - t) + 0.04) ** 2))) * (1.0 - t)
            turb = cv2.GaussianBlur(rng.uniform(0.55, 1.15, (cell, cell)).astype(np.float32), (0, 0), cell * 0.02)
            frame = np.clip((ring * (1.0 - t * 0.65) + sparks) * turb, 0.0, 1.0)
        elif preset == "slash_sweep":
            frame = _render_vfx_array("slash_arc", size=cell, seed=seed + i, phase=t * 0.65) * (1.0 - 0.35 * t)
        elif preset == "aura_flames":
            # Rising undulating tongue of energy that loops smoothly
            y_norm = (ny + 1.0) * 0.5  # 0 top .. 1 bottom
            width_env = np.exp(-((nx / (0.28 + 0.22 * y_norm)) ** 2))
            wave = np.sin(ny * 7.0 + t * 2.0 * math.pi) * 0.12
            x_wavy = nx + wave * (1.0 - y_norm)
            flame = np.exp(-((x_wavy / 0.26) ** 2)) * np.exp(-(((y_norm - 0.65) / 0.48) ** 2))
            n = cv2.GaussianBlur(rng.uniform(0.5, 1.2, (cell, cell)).astype(np.float32), (0, 0), cell * 0.03)
            frame = np.clip(flame * width_env * n, 0.0, 1.0)
        else:  # void_vortex
            arms = 0.5 + 0.5 * np.cos(theta * 4.0 + rad * 9.0 - t * 2.0 * math.pi)
            hole = np.clip((rad - 0.12) * 5.0, 0.0, 1.0) * np.exp(-((rad / 0.72) ** 2.4))
            frame = np.clip((arms ** 1.6) * hole * 1.15, 0.0, 1.0)

        tile = _alpha_to_white_rgba(frame, edge_glow=cell * 0.01)
        sheet.paste(tile, (c_idx * cell, r_idx * cell), tile)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    sheet.save(output_path, format="PNG", optimize=True)
    return {
        "output": os.path.abspath(output_path),
        "preset": preset,
        "flipbook_layout": f"Enum.ParticleFlipbookLayout.Grid{grid}x{grid}",
        "sheet_size": [sheet_size, sheet_size],
        "frames": total,
    }


def generate_vfx_mesh_script(
    preset: str,
    export_fbx: str,
    mesh_name: str = "VfxMesh",
    scale_studs: float = 6.0,
) -> str:
    """Generate a headless Blender `bpy` script building a UV-unwrapped Roblox-scale 3D VFX mesh FBX."""
    if preset not in VFX_MESH_PRESETS:
        raise ValueError(f"Unknown 3D VFX mesh preset {preset!r}. Choose from {VFX_MESH_PRESETS}")
    fbx_abs = str(Path(export_fbx).resolve())
    return f'''import bpy, bmesh, math, os
from mathutils import Vector

PRESET = {preset!r}
EXPORT_FBX = {fbx_abs!r}
MESH_NAME = {mesh_name!r}
S = {float(scale_studs):.3f}

os.makedirs(os.path.dirname(EXPORT_FBX), exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

mesh = bpy.data.meshes.new(MESH_NAME + "_Mesh")
bm = bmesh.new()
uv_layer = bm.loops.layers.uv.new("UVMap")

def add_ring_strip(rings_pts, closed_u=True):
    rows = []
    for v_idx, ring in enumerate(rings_pts):
        row = [bm.verts.new(p) for p in ring]
        rows.append(row)
    n_v = len(rows)
    n_u = len(rows[0])
    for v_i in range(n_v - 1):
        v0 = v_i / max(1, n_v - 1)
        v1 = (v_i + 1) / max(1, n_v - 1)
        max_u = n_u if closed_u else n_u - 1
        for u_i in range(max_u):
            u_next = (u_i + 1) % n_u
            u0 = u_i / max(1, n_u if closed_u else n_u - 1)
            u1 = (u_i + 1) / max(1, n_u if closed_u else n_u - 1)
            f = bm.faces.new((rows[v_i][u_i], rows[v_i][u_next], rows[v_i + 1][u_next], rows[v_i + 1][u_i]))
            uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

if PRESET == "tornado_cone":
    rings = []
    segs = 32
    for j in range(10):
        t = j / 9.0
        r = S * (0.14 + 0.42 * (t ** 1.15))
        z = t * S * 1.45
        twist = t * 1.6
        rings.append([(math.cos(twist + 2 * math.pi * i / segs) * r, math.sin(twist + 2 * math.pi * i / segs) * r, z) for i in range(segs)])
    add_ring_strip(rings, closed_u=True)
elif PRESET == "shockwave_torus":
    rings = []
    segs_u = 36
    segs_v = 12
    R, r_minor = S * 0.45, S * 0.08
    for j in range(segs_v + 1):
        phi = 2 * math.pi * j / segs_v
        ring = []
        for i in range(segs_u):
            th = 2 * math.pi * i / segs_u
            rad = R + r_minor * math.cos(phi)
            z = r_minor * 0.45 * math.sin(phi) + r_minor * 0.45
            ring.append((rad * math.cos(th), rad * math.sin(th), z))
        rings.append(ring)
    add_ring_strip(rings, closed_u=True)
elif PRESET == "slash_crescent":
    rings = []
    segs_u = 28
    span = math.radians(150.0)
    for j, (r_in_sc, z_sc) in enumerate([(0.32, 0.0), (0.48, 0.04), (0.55, 0.0), (0.44, -0.04)]):
        ring = []
        for i in range(segs_u):
            t = i / (segs_u - 1)
            ang = -span * 0.5 + span * t
            taper = math.sin(t * math.pi)
            rad = S * (0.28 + (r_in_sc - 0.28) * taper)
            ring.append((math.sin(ang) * rad, -math.cos(ang) * rad, z_sc * S * taper))
        rings.append(ring)
    add_ring_strip(rings, closed_u=False)
elif PRESET == "impact_crown":
    rings = []
    segs = 32
    for j, (r_sc, z_sc, spike) in enumerate([(0.22, 0.0, 0.0), (0.38, 0.22, 0.24), (0.50, 0.48, 0.42)]):
        ring = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            sp = 1.0 if (i % 2 == 0) else 0.42
            rad = S * r_sc * (1.0 + 0.15 * sp)
            z = S * (z_sc + spike * sp)
            ring.append((rad * math.cos(a), rad * math.sin(a), z))
        rings.append(ring)
    add_ring_strip(rings, closed_u=True)
elif PRESET == "dome_barrier":
    rings = []
    segs_u = 32
    for j in range(9):
        t = j / 8.0
        elev = t * (math.pi * 0.5)
        r = S * 0.5 * math.cos(elev)
        z = S * 0.5 * math.sin(elev)
        rings.append([(math.cos(2 * math.pi * i / segs_u) * r, math.sin(2 * math.pi * i / segs_u) * r, z) for i in range(segs_u)])
    add_ring_strip(rings, closed_u=True)
else:  # orbital_halo
    rings = []
    segs = 32
    for j, (r_sc, z_sc) in enumerate([(0.42, 0.0), (0.52, 0.0), (0.52, 0.08), (0.42, 0.08)]):
        rings.append([(math.cos(2 * math.pi * i / segs) * S * r_sc, math.sin(2 * math.pi * i / segs) * S * r_sc, S * z_sc) for i in range(segs)])
    add_ring_strip(rings, closed_u=True)

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new(MESH_NAME, mesh)
bpy.context.collection.objects.link(obj)
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

bpy.ops.export_scene.fbx(
    filepath=EXPORT_FBX,
    use_selection=True,
    global_scale=0.01,
    apply_unit_scale=True,
    axis_forward='-Z',
    axis_up='Y',
    object_types={{'MESH'}},
    mesh_smooth_type='FACE',
)
print("EXPORTED_VFX_MESH:", EXPORT_FBX)
'''


def build_vfx_mesh(
    preset: str,
    output_dir: str,
    mesh_name: str = "VfxMesh",
    scale_studs: float = 6.0,
) -> Dict[str, Any]:
    """Generate and automatically run headless Blender/bpy to export a Roblox-scale 3D VFX Mesh FBX."""
    import ai_local_bridge

    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    fbx_path = out_dir / f"{mesh_name}_{preset}.fbx"
    script_path = out_dir / f"vfx_{mesh_name}_{preset}.py"
    code = generate_vfx_mesh_script(preset, str(fbx_path), mesh_name=mesh_name, scale_studs=scale_studs)
    script_path.write_text(code, encoding="utf-8")
    b_exec = ai_local_bridge.run_blender_script(script_path)
    return {
        "preset": preset,
        "blender_script": str(script_path),
        "fbx_path": str(fbx_path) if fbx_path.is_file() else None,
        "blender_executed": b_exec.get("executed", False),
        "blender_runner": b_exec.get("kind"),
        "roblox_import_tip": "Import FBX via Studio Asset Manager / Open Cloud Model -> enable DoubleSided=true & Neon/ForceField material.",
    }


def generate_forge_vfx_luau() -> str:
    """Return a clean client-side Aura, Mutation, & Multi-Beat Superpower Ability VFX module for Roblox."""
    return '''--!strict
--[[
  ForgeVFX.luau — Viral Aura, Egg/Pet Mutation & Superpower Ability Client FX Controller
  Place in ReplicatedStorage/Modules/ForgeVFX.luau
  Features:
    - Multi-layer Auras (Floor Ring + Core Wisps + Orbiting Halos + Highlight guard)
    - Egg / Pet Mutation Overlays (Fractured, Cosmic, SolarGold, RainbowMythic)
    - Multi-Beat Superpower Abilities (Wind-up Telegraph -> Cast Dash/Beam/Slash -> Shockwave + Screen Trauma)
    - Distance LOD culling & User Low-GFX toggle support (mobile/console safe)
]]

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Debris = game:GetService("Debris")

local ForgeVFX = {}
ForgeVFX.LowGFX = false
ForgeVFX.MaxRenderDistance = 160

export type AuraTheme = {
	Primary: Color3,
	Secondary: Color3,
	HighlightOutline: Color3?,
	OrbitCount: number?,
	RateScale: number?,
}

ForgeVFX.Themes = {
	Oblivion = {
		Primary = Color3.fromRGB(168, 70, 255),
		Secondary = Color3.fromRGB(255, 65, 165),
		HighlightOutline = Color3.fromRGB(210, 120, 255),
		OrbitCount = 3,
		RateScale = 1.0,
	},
	Lightning = {
		Primary = Color3.fromRGB(85, 225, 255),
		Secondary = Color3.fromRGB(255, 248, 150),
		HighlightOutline = Color3.fromRGB(140, 240, 255),
		OrbitCount = 2,
		RateScale = 1.0,
	},
	SolarGold = {
		Primary = Color3.fromRGB(255, 200, 55),
		Secondary = Color3.fromRGB(255, 110, 35),
		HighlightOutline = Color3.fromRGB(255, 230, 115),
		OrbitCount = 2,
		RateScale = 0.9,
	},
	CosmicVoid = {
		Primary = Color3.fromRGB(70, 130, 255),
		Secondary = Color3.fromRGB(190, 90, 255),
		HighlightOutline = Color3.fromRGB(110, 195, 255),
		OrbitCount = 3,
		RateScale = 1.1,
	},
	Fractured = {
		Primary = Color3.fromRGB(255, 70, 110),
		Secondary = Color3.fromRGB(255, 195, 75),
		HighlightOutline = Color3.fromRGB(255, 95, 130),
		OrbitCount = 2,
		RateScale = 0.85,
	},
} :: { [string]: AuraTheme }

local activeAuras: { [Instance]: { Folder: Folder, Conn: RBXScriptConnection, Highlight: Highlight? } } = {}

local function getCameraDist(pos: Vector3): number
	local cam = workspace.CurrentCamera
	return cam and (cam.CFrame.Position - pos).Magnitude or 0
end

local function makeRingPart(color: Color3, size: Vector3, transparency: number): Part
	local p = Instance.new("Part")
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Material = Enum.Material.Neon
	p.Color = color
	p.Size = size
	p.Transparency = transparency
	return p
end

function ForgeVFX.ClearAura(target: Instance)
	local entry = activeAuras[target]
	if entry then
		entry.Conn:Disconnect()
		entry.Folder:Destroy()
		if entry.Highlight then
			entry.Highlight:Destroy()
		end
		activeAuras[target] = nil
	end
end

function ForgeVFX.ApplyAura(target: Model, themeName: string, textureId: string?)
	ForgeVFX.ClearAura(target)
	local root = target.PrimaryPart or target:FindFirstChild("HumanoidRootPart") or target:FindFirstChildWhichIsA("BasePart")
	if not root or not root:IsA("BasePart") then
		return
	end
	local theme = ForgeVFX.Themes[themeName] or ForgeVFX.Themes.Oblivion

	local fxFolder = Instance.new("Folder")
	fxFolder.Name = "_ForgeAuraFX"
	fxFolder.Parent = target

	local att = Instance.new("Attachment")
	att.Name = "AuraCore"
	att.Parent = root

	local emitter = Instance.new("ParticleEmitter")
	emitter.Name = "AuraWisps"
	emitter.Texture = textureId or "rbxasset://textures/particles/sparkles_main.dds"
	emitter.Color = ColorSequence.new(theme.Primary, theme.Secondary)
	emitter.LightEmission = 1
	emitter.LightInfluence = 0
	emitter.Rate = math.round((ForgeVFX.LowGFX and 8 or 20) * (theme.RateScale or 1))
	emitter.Lifetime = NumberRange.new(0.8, 1.35)
	emitter.Speed = NumberRange.new(1.5, 4.0)
	emitter.SpreadAngle = Vector2.new(35, 35)
	emitter.Size = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.35),
		NumberSequenceKeypoint.new(0.5, 0.95),
		NumberSequenceKeypoint.new(1, 0),
	})
	emitter.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.25, 0.15),
		NumberSequenceKeypoint.new(1, 1),
	})
	emitter.Parent = att

	-- Grounded glowing aura halo + orbiting shards rendered client-side (zero server replication lag)
	local floorRing = makeRingPart(theme.Primary, Vector3.new(0.18, 6.4, 6.4), 0.38)
	floorRing.Shape = Enum.PartType.Cylinder
	floorRing.Parent = fxFolder

	local orbitCount = ForgeVFX.LowGFX and 1 or (theme.OrbitCount or 2)
	local orbiters: { Part } = {}
	for i = 1, orbitCount do
		local orb = makeRingPart(if i % 2 == 0 then theme.Secondary else theme.Primary, Vector3.new(0.45, 0.45, 0.45), 0.15)
		orb.Shape = Enum.PartType.Ball
		orb.Parent = fxFolder
		table.insert(orbiters, orb)
	end

	local hl: Highlight? = nil
	if not ForgeVFX.LowGFX and theme.HighlightOutline then
		local h = Instance.new("Highlight")
		h.DepthMode = Enum.HighlightDepthMode.Occluded
		h.FillTransparency = 0.88
		h.FillColor = theme.Primary
		h.OutlineColor = theme.HighlightOutline
		h.OutlineTransparency = 0.25
		h.Parent = target
		hl = h
	end

	local t0 = os.clock()
	local conn = RunService.RenderStepped:Connect(function()
		if not root.Parent then
			ForgeVFX.ClearAura(target)
			return
		end
		local dist = getCameraDist(root.Position)
		local visible = dist <= ForgeVFX.MaxRenderDistance
		emitter.Enabled = visible and not ForgeVFX.LowGFX
		if not visible then
			floorRing.Transparency = 1
			for _, orb in ipairs(orbiters) do
				orb.Transparency = 1
			end
			return
		end

		local elapsed = os.clock() - t0
		local pulse = 1 + 0.08 * math.sin(elapsed * 3.5)
		floorRing.Transparency = 0.42
		floorRing.Size = Vector3.new(0.14, 6.2 * pulse, 6.2 * pulse)
		floorRing.CFrame = CFrame.new(root.Position - Vector3.new(0, 2.7, 0))
			* CFrame.Angles(0, elapsed * 1.4, math.pi * 0.5)

		for idx, orb in ipairs(orbiters) do
			local ang = elapsed * 2.6 + (idx - 1) * (math.pi * 2 / math.max(1, #orbiters))
			local radius = 2.6
			local bob = math.sin(elapsed * 3.2 + idx) * 0.65
			orb.Transparency = 0.12
			orb.CFrame = CFrame.new(root.Position + Vector3.new(math.cos(ang) * radius, bob, math.sin(ang) * radius))
		end
	end)

	activeAuras[target] = { Folder = fxFolder, Conn = conn, Highlight = hl }
end

function ForgeVFX.PlayShockwave(position: Vector3, themeName: string, radiusStuds: number?, duration: number?)
	if getCameraDist(position) > ForgeVFX.MaxRenderDistance then
		return
	end
	local theme = ForgeVFX.Themes[themeName] or ForgeVFX.Themes.Lightning
	local radius = radiusStuds or 14
	local dur = duration or 0.42

	local ring = makeRingPart(theme.Primary, Vector3.new(0.25, 1.5, 1.5), 0.15)
	ring.Shape = Enum.PartType.Cylinder
	ring.CFrame = CFrame.new(position) * CFrame.Angles(0, 0, math.pi * 0.5)
	ring.Parent = workspace

	local core = makeRingPart(theme.Secondary, Vector3.new(2.2, 2.2, 2.2), 0.1)
	core.Shape = Enum.PartType.Ball
	core.CFrame = CFrame.new(position)
	core.Parent = workspace

	local tw = TweenInfo.new(dur, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	TweenService:Create(ring, tw, {
		Size = Vector3.new(0.15, radius * 2, radius * 2),
		Transparency = 1,
	}):Play()
	TweenService:Create(core, tw, {
		Size = Vector3.new(radius * 0.75, radius * 0.75, radius * 0.75),
		Transparency = 1,
	}):Play()

	Debris:AddItem(ring, dur + 0.05)
	Debris:AddItem(core, dur + 0.05)
end

function ForgeVFX.PlayCameraTrauma(intensity: number, duration: number?)
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local dur = duration or 0.28
	local startFov = cam.FieldOfView
	TweenService:Create(cam, TweenInfo.new(0.08, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
		FieldOfView = math.min(92, startFov + intensity * 6),
	}):Play()
	task.delay(0.09, function()
		if workspace.CurrentCamera then
			TweenService:Create(workspace.CurrentCamera, TweenInfo.new(dur, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
				FieldOfView = startFov,
			}):Play()
		end
	end)
end

return ForgeVFX
'''


def generate_forge_pacing_luau() -> str:
    """Return ForgePacing.luau: measured ScreenVeil holds, smooth bobbing/sway, living ambience, & camera glide."""
    return '''--!strict
--[[
  ForgePacing.luau — Smooth Scene Veils, Cutscene Breathing Room, Idle Bobbing & Living Ambience
  Place in ReplicatedStorage/Modules/ForgePacing.luau
  Prevents "too-fast" hard-snap scene cuts and adds organic world life across Desktop, Mobile & Console:
    - ScreenVeil.BlackSwap   (384-654 ms: smooth fade in -> solid hold -> fade out around teleports/cams)
    - ScreenVeil.BlinkCut    (139 ms: 17ms in -> 87ms hold -> 52ms out for shot changes inside cutscenes)
    - ScreenVeil.WhiteReturn (1,619 ms: 139ms in -> 662ms glowing hold -> 836ms dreamy reward dissolve)
    - LivingWorld bobbing & sway via CollectionService tags (`ForgeBob`, `ForgeSway`) in RenderStepped
    - Ambient air motes (`CreateAmbientMotes`) + smooth Lighting zone crossfades (`TweenZoneMood`)
    - Exponential damped camera glide (`LerpCamera`) + `WaitTapToContinue` reward pause
]]

local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local ForgePacing = {}
ForgePacing.LowGFX = false

local veilGui: ScreenGui? = nil
local veilFrame: Frame? = nil
local veilBusy = false

local function ensureVeil(): Frame
	if veilFrame and veilFrame.Parent then
		return veilFrame
	end
	local player = Players.LocalPlayer
	local gui = Instance.new("ScreenGui")
	gui.Name = "_ForgeScreenVeil"
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 999
	gui.ResetOnSpawn = false
	gui.Parent = player:WaitForChild("PlayerGui")

	local frame = Instance.new("Frame")
	frame.Name = "Veil"
	frame.Size = UDim2.fromScale(1, 1)
	frame.BackgroundColor3 = Color3.new(0, 0, 0)
	frame.BackgroundTransparency = 1
	frame.BorderSizePixel = 0
	frame.Active = false
	frame.ZIndex = 999
	frame.Parent = gui

	veilGui = gui
	veilFrame = frame
	return frame
end

local function runVeil(
	color: Color3,
	inSec: number,
	holdSec: number,
	outSec: number,
	onHidden: (() -> ())?
)
	while veilBusy do
		task.wait(0.03)
	end
	veilBusy = true
	local ok, err = pcall(function()
		local f = ensureVeil()
		f.BackgroundColor3 = color
		f.BackgroundTransparency = 1

		local twIn = TweenService:Create(
			f,
			TweenInfo.new(inSec, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
			{ BackgroundTransparency = 0 }
		)
		twIn:Play()
		twIn.Completed:Wait()

		if onHidden then
			onHidden()
		end
		if holdSec > 0 then
			task.wait(holdSec)
		end

		local twOut = TweenService:Create(
			f,
			TweenInfo.new(outSec, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut),
			{ BackgroundTransparency = 1 }
		)
		twOut:Play()
		twOut.Completed:Wait()
	end)
	veilBusy = false
	if not ok then
		warn("[ForgePacing] ScreenVeil error:", err)
	end
end

function ForgePacing.BlackSwap(onHidden: (() -> ())?, holdSec: number?)
	runVeil(Color3.new(0, 0, 0), 0.105, holdSec or 0.22, 0.135, onHidden)
end

function ForgePacing.BlinkCut(onHidden: (() -> ())?)
	runVeil(Color3.new(0, 0, 0), 0.017, 0.087, 0.052, onHidden)
end

function ForgePacing.WhiteReturn(onHidden: (() -> ())?, holdSec: number?, outSec: number?)
	runVeil(Color3.new(1, 1, 1), 0.139, holdSec or 0.662, outSec or 0.836, onHidden)
end

function ForgePacing.SettlePause(sec: number?)
	task.wait(sec or 0.28)
end

function ForgePacing.WaitTapToContinue(minViewSec: number?, maxAutoSec: number?)
	task.wait(minViewSec or 1.1)
	local done = false
	local conns: { RBXScriptConnection } = {}
	table.insert(conns, UserInputService.InputBegan:Connect(function(input, gp)
		if gp then
			return
		end
		if input.UserInputType == Enum.UserInputType.MouseButton1
			or input.UserInputType == Enum.UserInputType.Touch
			or input.KeyCode == Enum.KeyCode.Space
			or input.KeyCode == Enum.KeyCode.ButtonA
		then
			done = true
		end
	end))
	local t0 = os.clock()
	local limit = maxAutoSec or 6.0
	while not done and (os.clock() - t0) < limit do
		task.wait(0.05)
	end
	for _, c in ipairs(conns) do
		c:Disconnect()
	end
end

-- Exponential damping camera glide: smooths abrupt FOV/CFrame jumps cleanly across 30-120fps
function ForgePacing.LerpCamera(cam: Camera, targetCF: CFrame, dt: number, damping: number?, targetFov: number?)
	local alpha = 1 - math.exp(-(damping or 6.5) * math.clamp(dt, 0, 0.05))
	cam.CFrame = cam.CFrame:Lerp(targetCF, alpha)
	if targetFov then
		cam.FieldOfView = cam.FieldOfView + (targetFov - cam.FieldOfView) * alpha
	end
end

type BobEntry = { Inst: Instance, BaseCF: CFrame, Amp: number, Freq: number, Spin: number, Phase: number }
type SwayEntry = { Inst: Instance, BaseCF: CFrame, Deg: number, Freq: number, Phase: number }

local bobEntries: { [Instance]: BobEntry } = {}
local swayEntries: { [Instance]: SwayEntry } = {}
local livingConn: RBXScriptConnection? = nil

local function getBaseCF(inst: Instance): CFrame?
	if inst:IsA("Model") then
		return inst:GetPivot()
	elseif inst:IsA("BasePart") then
		return inst.CFrame
	end
	return nil
end

local function setBaseCF(inst: Instance, cf: CFrame)
	if inst:IsA("Model") then
		inst:PivotTo(cf)
	elseif inst:IsA("BasePart") then
		inst.CFrame = cf
	end
end

local function registerBob(inst: Instance)
	local cf = getBaseCF(inst)
	if not cf then
		return
	end
	bobEntries[inst] = {
		Inst = inst,
		BaseCF = cf,
		Amp = (inst:GetAttribute("BobAmp") :: number?) or 0.32,
		Freq = (inst:GetAttribute("BobFreq") :: number?) or 2.1,
		Spin = (inst:GetAttribute("SpinSpeed") :: number?) or 0.55,
		Phase = math.random() * math.pi * 2,
	}
end

local function registerSway(inst: Instance)
	local cf = getBaseCF(inst)
	if not cf then
		return
	end
	swayEntries[inst] = {
		Inst = inst,
		BaseCF = cf,
		Deg = (inst:GetAttribute("SwayDeg") :: number?) or 3.2,
		Freq = (inst:GetAttribute("SwayFreq") :: number?) or 1.4,
		Phase = math.random() * math.pi * 2,
	}
end

function ForgePacing.StartLivingWorld()
	if livingConn then
		return
	end
	for _, inst in ipairs(CollectionService:GetTagged("ForgeBob")) do
		registerBob(inst)
	end
	for _, inst in ipairs(CollectionService:GetTagged("ForgeSway")) do
		registerSway(inst)
	end
	CollectionService:GetInstanceAddedSignal("ForgeBob"):Connect(registerBob)
	CollectionService:GetInstanceRemovedSignal("ForgeBob"):Connect(function(i) bobEntries[i] = nil end)
	CollectionService:GetInstanceAddedSignal("ForgeSway"):Connect(registerSway)
	CollectionService:GetInstanceRemovedSignal("ForgeSway"):Connect(function(i) swayEntries[i] = nil end)

	local t0 = os.clock()
	livingConn = RunService.RenderStepped:Connect(function()
		local elapsed = os.clock() - t0
		local cam = workspace.CurrentCamera
		local camPos = cam and cam.CFrame.Position or Vector3.zero

		for inst, entry in pairs(bobEntries) do
			if not inst.Parent then
				bobEntries[inst] = nil
			elseif (entry.BaseCF.Position - camPos).Magnitude <= 180 then
				local y = math.sin(elapsed * entry.Freq + entry.Phase) * entry.Amp
				local yaw = elapsed * entry.Spin
				setBaseCF(inst, entry.BaseCF * CFrame.new(0, y, 0) * CFrame.Angles(0, yaw, 0))
			end
		end

		if ForgePacing.LowGFX then
			return
		end
		for inst, entry in pairs(swayEntries) do
			if not inst.Parent then
				swayEntries[inst] = nil
			elseif (entry.BaseCF.Position - camPos).Magnitude <= 140 then
				local ang = math.rad(math.sin(elapsed * entry.Freq + entry.Phase) * entry.Deg)
				setBaseCF(inst, entry.BaseCF * CFrame.Angles(ang * 0.5, 0, ang))
			end
		end
	end)
end

function ForgePacing.CreateAmbientMotes(centerPos: Vector3, bounds: Vector3, colorA: Color3?, colorB: Color3?, rate: number?): Part
	local host = Instance.new("Part")
	host.Name = "_ForgeAmbientMotes"
	host.Anchored = true
	host.CanCollide = false
	host.CanQuery = false
	host.CanTouch = false
	host.CastShadow = false
	host.Transparency = 1
	host.Size = bounds
	host.Position = centerPos
	host.Parent = workspace

	local pe = Instance.new("ParticleEmitter")
	pe.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	pe.Color = ColorSequence.new(colorA or Color3.fromRGB(255, 240, 195), colorB or Color3.fromRGB(255, 200, 120))
	pe.LightEmission = 0.8
	pe.Rate = ForgePacing.LowGFX and math.max(1, math.round((rate or 5) * 0.4)) or (rate or 5)
	pe.Lifetime = NumberRange.new(4, 7)
	pe.Speed = NumberRange.new(0.4, 1.4)
	pe.Acceleration = Vector3.new(0.3, 0.25, -0.2)
	pe.SpreadAngle = Vector2.new(180, 180)
	pe.Size = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0),
		NumberSequenceKeypoint.new(0.35, 0.22),
		NumberSequenceKeypoint.new(1, 0),
	})
	pe.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.3, 0.35),
		NumberSequenceKeypoint.new(1, 1),
	})
	pe.Parent = host
	return host
end

function ForgePacing.TweenZoneMood(ambient: Color3, outdoor: Color3, fogColor: Color3?, durationSec: number?)
	local dur = durationSec or 1.5
	local tw = TweenInfo.new(dur, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut)
	TweenService:Create(Lighting, tw, {
		Ambient = ambient,
		OutdoorAmbient = outdoor,
	}):Play()
	if fogColor then
		local atmo = Lighting:FindFirstChildOfClass("Atmosphere")
		if atmo then
			TweenService:Create(atmo, tw, { Color = fogColor, Decay = fogColor }):Play()
		end
	end
end

return ForgePacing
'''


def main() -> int:
    ap = argparse.ArgumentParser(description="RobloxForge Procedural VFX Texture, Flipbook & 3D Mesh CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_tex = sub.add_parser("texture", help="Generate procedural white/alpha VFX texture")
    p_tex.add_argument("preset", choices=VFX_TEXTURE_PRESETS)
    p_tex.add_argument("output")
    p_tex.add_argument("--size", type=int, default=512)
    p_tex.add_argument("--seed", type=int, default=42)

    p_fb = sub.add_parser("flipbook", help="Generate animated VFX flipbook PNG")
    p_fb.add_argument("preset", choices=VFX_FLIPBOOK_PRESETS)
    p_fb.add_argument("output")
    p_fb.add_argument("--grid", type=int, default=4, choices=[2, 4, 8])
    p_fb.add_argument("--size", type=int, default=1024)
    p_fb.add_argument("--seed", type=int, default=42)

    p_m = sub.add_parser("mesh", help="Generate & export headless bpy 3D VFX Mesh FBX")
    p_m.add_argument("preset", choices=VFX_MESH_PRESETS)
    p_m.add_argument("output_dir")
    p_m.add_argument("--name", default="VfxMesh")
    p_m.add_argument("--scale", type=float, default=6.0)

    p_luau = sub.add_parser("luau", help="Print or write ForgeVFX.luau Aura & Ability controller")
    p_luau.add_argument("--out", default=None)

    p_pacing = sub.add_parser("pacing", help="Print or write ForgePacing.luau ScreenVeil, Bobbing & Living Ambience controller")
    p_pacing.add_argument("--out", default=None)

    args = ap.parse_args()
    if args.cmd == "texture":
        print(json.dumps(generate_vfx_texture(args.preset, args.output, size=args.size, seed=args.seed), indent=2))
    elif args.cmd == "flipbook":
        print(json.dumps(generate_vfx_flipbook(args.preset, args.output, grid=args.grid, sheet_size=args.size, seed=args.seed), indent=2))
    elif args.cmd == "mesh":
        print(json.dumps(build_vfx_mesh(args.preset, args.output_dir, mesh_name=args.name, scale_studs=args.scale), indent=2))
    elif args.cmd == "luau":
        src = generate_forge_vfx_luau()
        if args.out:
            p = Path(args.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
            print(json.dumps({"written": str(p.resolve()), "bytes": len(src)}, indent=2))
        else:
            print(src)
    elif args.cmd == "pacing":
        src = generate_forge_pacing_luau()
        if args.out:
            p = Path(args.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
            print(json.dumps({"written": str(p.resolve()), "bytes": len(src)}, indent=2))
        else:
            print(src)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
