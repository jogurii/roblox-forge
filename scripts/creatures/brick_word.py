"""Brick-built words (HUD banners, stickers): 5x7 brick-pixel font -> part-list spec -> block_creature.py render.

Usage (through the CLI):  forge_cli.py brick-word "THROW!" out_dir --style chunky --color orange
  chunky  = letters of merged bricks (runs of up to 4), studs on exposed tops, ONE colour per word
  stacked = wide plates (lighter top band with 2 studs), each letter tilted a few degrees, cycling colours
Writes <out_dir>/<slug>_<style>.json (the spec), <slug>_<style>/icon.png (transparent render) and
<slug>_<style>_sticker.png (white rim + dark outline, cropped) unless --no-sticker. Needs headless Blender/bpy
(same finder as vfx-mesh) and Pillow. Characters: A-Z 0-9 and ! ? . , + - : ' space (lowercase is upper-cased).
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent

_G = {  # 5 wide x 7 tall; "X" = brick
 "A": ".XXX. X...X X...X XXXXX X...X X...X X...X", "B": "XXXX. X...X X...X XXXX. X...X X...X XXXX.",
 "C": ".XXXX X.... X.... X.... X.... X.... .XXXX", "D": "XXXX. X...X X...X X...X X...X X...X XXXX.",
 "E": "XXXXX X.... X.... XXXX. X.... X.... XXXXX", "F": "XXXXX X.... X.... XXXX. X.... X.... X....",
 "G": ".XXXX X.... X.... X.XXX X...X X...X .XXXX", "H": "X...X X...X X...X XXXXX X...X X...X X...X",
 "I": "XXXXX ..X.. ..X.. ..X.. ..X.. ..X.. XXXXX", "J": "..XXX ...X. ...X. ...X. ...X. X..X. .XX..",
 "K": "X...X X..X. X.X.. XX... X.X.. X..X. X...X", "L": "X.... X.... X.... X.... X.... X.... XXXXX",
 "M": "X...X XX.XX X.X.X X.X.X X...X X...X X...X", "N": "X...X XX..X X.X.X X..XX X...X X...X X...X",
 "O": ".XXX. X...X X...X X...X X...X X...X .XXX.", "P": "XXXX. X...X X...X XXXX. X.... X.... X....",
 "Q": ".XXX. X...X X...X X...X X.X.X X..X. .XX.X", "R": "XXXX. X...X X...X XXXX. X.X.. X..X. X...X",
 "S": ".XXXX X.... X.... .XXX. ....X ....X XXXX.", "T": "XXXXX ..X.. ..X.. ..X.. ..X.. ..X.. ..X..",
 "U": "X...X X...X X...X X...X X...X X...X .XXX.", "V": "X...X X...X X...X X...X X...X .X.X. ..X..",
 "W": "X...X X...X X...X X.X.X X.X.X XX.XX X...X", "X": "X...X X...X .X.X. ..X.. .X.X. X...X X...X",
 "Y": "X...X X...X .X.X. ..X.. ..X.. ..X.. ..X..", "Z": "XXXXX ....X ...X. ..X.. .X... X.... XXXXX",
 "0": ".XXX. X...X X..XX X.X.X XX..X X...X .XXX.", "1": "..X.. .XX.. ..X.. ..X.. ..X.. ..X.. .XXX.",
 "2": ".XXX. X...X ....X ...X. ..X.. .X... XXXXX", "3": "XXXX. ....X ....X .XXX. ....X ....X XXXX.",
 "4": "...X. ..XX. .X.X. X..X. XXXXX ...X. ...X.", "5": "XXXXX X.... XXXX. ....X ....X X...X .XXX.",
 "6": ".XXX. X.... X.... XXXX. X...X X...X .XXX.", "7": "XXXXX ....X ...X. ..X.. ..X.. ..X.. ..X..",
 "8": ".XXX. X...X X...X .XXX. X...X X...X .XXX.", "9": ".XXX. X...X X...X .XXXX ....X ....X .XXX.",
 "!": "X X X X X . X", "?": ".XXX. X...X ....X ...X. ..X.. ..... ..X..", ".": ". . . . . . X",
 ",": "... ... ... ... ... .X. X..", "+": "..... ..X.. ..X.. XXXXX ..X.. ..X.. .....", "-": "..... ..... ..... XXXXX ..... ..... .....",
 ":": ". . X . . X .", "'": "X X . . . . .", " ": "... ... ... ... ... ... ...",
}
FONT: Dict[str, List[str]] = {k: v.split(" ") for k, v in _G.items()}

COLORS = {"orange": [1.0, 0.58, 0.08], "green": [0.25, 0.80, 0.28], "red": [0.95, 0.30, 0.28], "yellow": [1.0, 0.76, 0.12],
          "blue": [0.20, 0.50, 1.0], "purple": [0.62, 0.36, 0.95], "pink": [1.0, 0.45, 0.70], "white": [0.96, 0.96, 0.96]}
LIGHT = {"red": [1.0, 0.55, 0.52], "yellow": [1.0, 0.92, 0.50], "blue": [0.52, 0.76, 1.0], "green": [0.58, 0.95, 0.62],
         "orange": [1.0, 0.78, 0.45], "purple": [0.80, 0.65, 1.0], "pink": [1.0, 0.72, 0.85], "white": [1, 1, 1]}


def _color(c: str):
    """Colour name or '#rrggbb' -> [r,g,b] 0-1."""
    if c in COLORS:
        return COLORS[c]
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", c)
    if not m:
        raise ValueError(f"unknown colour {c!r}: use one of {sorted(COLORS)} or #rrggbb")
    h = m.group(1)
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def _lighter(rgb):
    return [min(1.0, v + (1 - v) * 0.5) for v in rgb]


def _glyphs(word: str):
    out = []
    for ch in word.upper():
        if ch not in FONT:
            raise ValueError(f"no brick glyph for {ch!r}")
        out.append(FONT[ch])
    return out


def _spec(name, parts, h, cols):
    return {"name": name, "icon": True, "height_studs": 2.0, "units_tall": h, "tile": 2.0, "colors": cols, "parts": parts}


def chunky_spec(word: str, color: str = "orange") -> Dict[str, Any]:
    rgb = _color(color)
    cell, gap, maxrun = 2.0, 1.6, 4
    gl = _glyphs(word)
    total = sum(len(g[0]) * cell for g in gl) + gap * cell * (len(gl) - 1)
    x0, parts, n = -total / 2, [], 0
    for g in gl:
        for r, row in enumerate(g):
            c = 0
            while c < len(row):
                if row[c] != "X":
                    c += 1
                    continue
                exp = r == 0 or g[r - 1][c] != "X"
                e = c
                while e + 1 < len(row) and row[e + 1] == "X" and (e + 1 - c) < maxrun and \
                        (r == 0 or g[r - 1][e + 1] != "X") == exp:
                    e += 1
                w = (e - c + 1) * cell
                n += 1
                parts.append({"name": f"B{n}", "pos": [x0 + c * cell + w / 2, 0, (6 - r) * cell + cell / 2],
                              "size": [w, 3.0, cell], "color": "w", "studs": exp, "tiles": False})
                c = e + 1
        x0 += len(g[0]) * cell + gap * cell
    return _spec(f"{word} chunky", parts, 14.0, {"w": rgb})


def stacked_spec(word: str, colors: Optional[List[str]] = None) -> Dict[str, Any]:
    names = colors or ["red", "yellow", "blue", "green"]
    cw, ch_, depth, gap, maxrun = 2.0, 2.0, 2.4, 1.5, 2
    gl = _glyphs(word)
    cols = {}
    pal = []
    for i, nm in enumerate(names):
        base = _color(nm)
        light = LIGHT.get(nm, _lighter(base))
        cols[f"c{i}"], cols[f"c{i}L"] = base, light
        pal.append((f"c{i}", f"c{i}L"))
    total = sum(len(g[0]) * cw for g in gl) + gap * cw * (len(gl) - 1)
    x0, parts, n = -total / 2, [], 0
    for li, g in enumerate(gl):
        w = len(g[0]) * cw
        cx, cz = x0 + w / 2, 7 * ch_ / 2 + [0.0, 1.0, -0.6, 0.8, -0.9, 0.5, -0.4][li % 7]
        th = [3.5, -4.0, 2.5, -3.0, 4.0, -2.5, 3.0][li % 7]
        a = math.radians(th)
        base, light = pal[li % len(pal)]
        for r, row in enumerate(g):
            c = 0
            while c < len(row):
                if row[c] != "X":
                    c += 1
                    continue
                e = c
                while e + 1 < len(row) and row[e + 1] == "X" and (e + 1 - c) < maxrun:
                    e += 1
                exp = r == 0 or all(g[r - 1][k] != "X" for k in range(c, e + 1))
                pw = (e - c + 1) * cw
                lx = (c + (e - c + 1) / 2 - len(row) / 2) * cw + (0.12 if (r + li) % 2 else -0.12)
                lz = (3 - r) * ch_
                for zo, h, col, st in [(-0.25, ch_ - 0.5, base, False), (ch_ / 2 - 0.25, 0.5, light, True)]:
                    z = lz + zo
                    n += 1
                    parts.append({"name": f"P{n}", "pos": [round(cx + lx * math.cos(a) + z * math.sin(a), 3), 0,
                                  round(cz - lx * math.sin(a) + z * math.cos(a), 3)],
                                  "size": [pw - 0.08, depth, h], "color": col, "rot": [0, th, 0], "studs": st and exp, "tiles": False})
                c = e + 1
        x0 += w + gap * cw
    return _spec(f"{word} stacked", parts, 16.0, cols)


def _width(spec) -> float:
    return max(abs(p["pos"][0]) + max(p["size"]) / 2 for p in spec["parts"])


def sticker(src: Path, dst: Path, size: int = 1500, white_px: int = 34, dark_px: int = 13) -> None:
    """Transparent render -> cropped sticker: white rim + dark (#1f1f4f) outline around the silhouette."""
    from PIL import Image, ImageFilter
    im = Image.open(src).convert("RGBA")
    im = im.crop(im.getbbox())
    inner = size - 2 * (white_px + dark_px) - 4
    k = inner / max(im.size)
    im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ox, oy = (size - im.width) // 2, (size - im.height) // 2
    alpha = Image.new("L", (size, size), 0)
    alpha.paste(im.split()[3], (ox, oy))
    hard = alpha.point(lambda a: 255 if a > 40 else 0)
    white = hard.filter(ImageFilter.MaxFilter(2 * white_px + 1))
    dark = white.filter(ImageFilter.MaxFilter(2 * dark_px + 1))
    canvas.paste((31, 31, 79, 255), (0, 0), dark)
    canvas.paste((255, 255, 255, 255), (0, 0), white)
    canvas.alpha_composite(im, (ox, oy))
    canvas.crop(canvas.getbbox()).save(dst)


def _runner_cmd(script: Path, args: List[str]) -> List[str]:
    sys.path.insert(0, str(HERE.parent))
    import ai_local_bridge
    r = ai_local_bridge.find_blender_runner()
    if not r:
        raise RuntimeError("no headless Blender / bpy found (run forge_cli.py doctor)")
    if r["kind"] == "blender_cli":
        return [r["executable"], "--background", "--python", str(script), "--"] + args
    return [r["executable"], str(script)] + args


def make_word(word: str, out_dir: str, style: str = "chunky", color: str = "orange", colors: Optional[List[str]] = None,
              pitch: float = 11.0, yaw: float = 6.0, res: str = "2000x800", no_sticker: bool = False) -> Dict[str, Any]:
    spec = chunky_spec(word, color) if style == "chunky" else stacked_spec(word, colors)
    slug = re.sub(r"[^a-z0-9]+", "", word.lower()) or "word"
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    key = f"{slug}_{style}"
    spec_path = out / f"{key}.json"
    spec_path.write_text(json.dumps(spec, indent=1), encoding="utf-8")
    render_dir = out / key
    render_dir.mkdir(exist_ok=True)
    dist = _width(spec) * 1.6 * 3.4
    cam = ["--cam-pitch", str(pitch), "--cam-yaw", str(yaw), "--cam-dist", f"{dist:.2f}", "--cam-target-z", "0.5" if style == "chunky" else "0.45", "--cam-res", res]
    cmd = _runner_cmd(HERE / "block_creature.py", cam + [str(spec_path), str(render_dir)])
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd=str(render_dir))
    icon = render_dir / "icon.png"
    res_d: Dict[str, Any] = {"word": word, "style": style, "spec": str(spec_path), "render": str(icon) if icon.is_file() else None,
                             "parts": len(spec["parts"])}
    if not icon.is_file():
        res_d["error"] = (proc.stderr or proc.stdout)[-400:]
        return res_d
    if not no_sticker:
        st = out / f"{key}_sticker.png"
        sticker(icon, st)
        res_d["sticker"] = str(st)
    return res_d
