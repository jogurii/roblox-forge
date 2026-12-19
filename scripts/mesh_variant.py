"""mesh-variant: palette-swap variants (Golden, Shadow, Bloom...) of one mesh-clean mesh, plus a lineup render.

Usage (through the CLI):
  forge_cli.py mesh-variant assets/creature/Creature.glb assets/creature/Creature_palette.png assets/creature/variants --variants golden shadow bloom
  forge_cli.py mesh-variant Creature.glb Creature_palette.png out --map my_variants.json
The mesh keeps one MeshPart and one TextureID per variant: only the palette PNG changes (or, for a texture
baked by mesh-clean --views-dir, <variant>_texture.png, recoloured slot by slot), so every variant has the
same shape as the approved base. Writes <variant>_palette.png per variant, variants.json (hex per palette cell, the
ForgeVFX aura theme and glow colours for the variant) and lineup.png (base + each variant, same camera).
Custom variants: a JSON object {"name": {"ramp": ["#dark", "#mid", "#light"], "aura": "SolarGold", "glow": "#hex"}}
or {"name": {"colors": ["#hex per palette cell"]}}.
Self-check: lineup.png shows the base and each variant with the same silhouette and visibly different colours.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ai_local_bridge

PRESETS: Dict[str, Dict[str, Any]] = {
    "golden": {"ramp": ["#5a3a0a", "#e8a91e", "#fff2b0"], "aura": "SolarGold", "glow": "#ffd24a"},
    "shadow": {"ramp": ["#120a1f", "#4b2a7a", "#b9a3e3"], "aura": "CosmicVoid", "glow": "#8a5cff"},
    "frost": {"ramp": ["#0f3550", "#5fb6e0", "#eefaff"], "aura": "Lightning", "glow": "#9be7ff"},
    "bloom": {"ramp": ["#3d0b3a", "#e055b5", "#ffe0f6"], "aura": "Fractured", "glow": "#ff7ad9"},
    "ember": {"ramp": ["#2a0a05", "#d2461e", "#ffd27a"], "aura": "Oblivion", "glow": "#ff6a2a"},
    "toxic": {"ramp": ["#0d2a0a", "#59c22b", "#e9ff9a"], "aura": "Lightning", "glow": "#8cff4a"},
}


def _hex(c: str):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _lum(rgb) -> float:
    r, g, b = (v / 255 for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _ramp(stops: List[str], t: float):
    cols = [_hex(s) for s in stops]
    t = min(max(t, 0.0), 1.0) * (len(cols) - 1)
    i = min(int(t), len(cols) - 2)
    f = t - i
    return tuple(round(cols[i][k] + (cols[i + 1][k] - cols[i][k]) * f) for k in range(3))


def read_palette(png: Path) -> List[tuple]:
    from PIL import Image

    im = Image.open(png).convert("RGB")
    cell = im.height
    return [im.getpixel((i * cell + cell // 2, cell // 2)) for i in range(im.width // cell)]


def write_palette(colors: List[tuple], cell: int, dst: Path) -> None:
    from PIL import Image

    im = Image.new("RGB", (cell * len(colors), cell))
    for i, c in enumerate(colors):
        im.paste(tuple(c), (i * cell, 0, (i + 1) * cell, cell))
    im.save(dst)


def variant_colors(base: List[tuple], spec: Dict[str, Any]) -> List[tuple]:
    if "colors" in spec:
        cols = [_hex(c) for c in spec["colors"]]
        if len(cols) != len(base):
            raise ValueError(f"'colors' has {len(cols)} entries, the palette has {len(base)} cells")
        return cols
    lums = [_lum(c) for c in base]
    lo, hi = min(lums), max(lums)
    span = (hi - lo) or 1.0
    return [_ramp(spec["ramp"], 0.08 + 0.9 * (l - lo) / span) for l in lums]


def recolour_texture(tex_png: Path, base: List[tuple], cols: List[tuple], dst: Path) -> None:
    """A mesh-clean texture baked from views holds palette colours plus anti-aliased blends of two of them at
    edges. Each pixel is read as a mix of its two nearest base colours and rebuilt from the same mix of the
    variant's colours, so edges stay smooth."""
    import numpy as np
    from PIL import Image

    px = np.asarray(Image.open(tex_png).convert("RGB")).astype(np.float64)
    b = np.array(base, dtype=np.float64)
    v = np.array(cols, dtype=np.float64)
    d = ((px[:, :, None, :] - b[None, None]) ** 2).sum(-1)
    order = np.argsort(d, axis=-1)
    i, j = order[..., 0], order[..., 1]
    a_, c_ = b[i], b[j]
    seg = c_ - a_
    t = np.clip(((px - a_) * seg).sum(-1) / np.maximum((seg * seg).sum(-1), 1e-9), 0, 1)[..., None]
    out = (1 - t) * v[i] + t * v[j]
    Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8), "RGB").save(dst)


def make_variants(mesh: str, palette_png: str, out_dir: str, variants: Optional[List[str]] = None,
                  map_json: Optional[str] = None, render: int = 420, timeout: float = 900.0) -> Dict[str, Any]:
    mesh_p, pal_p = Path(mesh).resolve(), Path(palette_png).resolve()
    for p in (mesh_p, pal_p):
        if not p.is_file():
            return {"ok": False, "error": f"file not found: {p}"}
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    specs: Dict[str, Dict[str, Any]] = {}
    for name in variants or ([] if map_json else ["golden", "shadow", "bloom"]):
        if name not in PRESETS:
            return {"ok": False, "error": f"unknown variant '{name}'; presets: {sorted(PRESETS)}"}
        specs[name] = PRESETS[name]
    if map_json:
        specs.update(json.loads(Path(map_json).read_text(encoding="utf-8")))
    base = read_palette(pal_p)
    from PIL import Image

    cell = Image.open(pal_p).height
    tex_p = pal_p.with_name(pal_p.name.replace("_palette.png", "_texture.png"))
    baked = tex_p.is_file() and tex_p != pal_p
    manifest: Dict[str, Any] = {"base": {"palette_png": str(pal_p), "colors": ["#%02x%02x%02x" % c for c in base]}}
    if baked:
        manifest["base"]["texture_png"] = str(tex_p)
    for name, spec in specs.items():
        cols = variant_colors(base, spec)
        dst = out / f"{name}_palette.png"
        write_palette(cols, cell, dst)
        manifest[name] = {"palette_png": str(dst), "colors": ["#%02x%02x%02x" % c for c in cols],
                          "aura": spec.get("aura"), "glow": spec.get("glow")}
        if baked:
            tdst = out / f"{name}_texture.png"
            recolour_texture(tex_p, base, cols, tdst)
            manifest[name]["texture_png"] = str(tdst)
    (out / "variants.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    report: Dict[str, Any] = {"ok": True, "variants": list(specs), "manifest": str(out / "variants.json")}
    if render:
        runner = ai_local_bridge.find_blender_runner()
        if not runner:
            report["render_error"] = "no headless Blender or bpy found; palettes were written without a lineup"
            return report
        key = "texture_png" if baked else "palette_png"
        jobs = [["base", manifest["base"][key]]] + [[n, manifest[n][key]] for n in specs]
        job_file = out / "_lineup_jobs.json"
        job_file.write_text(json.dumps(jobs), encoding="utf-8")
        script = str(HERE / "mesh_variant_bpy.py")
        args = [str(mesh_p), str(job_file), str(out), str(render)]
        cmd = ([runner["executable"], "--background", "--python", script, "--"] if runner["kind"] == "blender_cli"
               else [runner["executable"], script]) + args
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(out))
        job_file.unlink(missing_ok=True)
        shots = [out / f"lineup_{n}.png" for n, _ in jobs]
        if not all(s.is_file() for s in shots):
            report["render_error"] = (proc.stderr or proc.stdout)[-600:]
            return report
        from PIL import ImageDraw

        ims = [Image.open(s).convert("RGB") for s in shots]
        sheet = Image.new("RGB", (sum(i.width for i in ims), ims[0].height + 30), (24, 24, 28))
        x = 0
        d = ImageDraw.Draw(sheet)
        for (n, _), im in zip(jobs, ims):
            sheet.paste(im, (x, 30))
            d.text((x + 8, 9), n, fill=(235, 235, 235))
            x += im.width
        sheet.save(out / "lineup.png")
        for s in shots:
            s.unlink()
        report["lineup"] = str(out / "lineup.png")
    return report
