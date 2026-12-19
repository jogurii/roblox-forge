"""Runs inside Blender / bpy for mesh_variant.py: renders the mesh once per palette PNG with the same camera.

Args: mesh jobs.json out_dir size, where jobs.json is [[name, palette_png], ...]; writes lineup_<name>.png.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy  # must come first: the bpy wheel only exposes bmesh and mathutils after it loads

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mesh_clean_bpy import center_on_ground, import_mesh, render


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    mesh, jobs_file, out_dir, size = argv[0], argv[1], Path(argv[2]), int(argv[3])
    obj = import_mesh(Path(mesh))
    _diag, dims = center_on_ground(obj)
    tex = None
    for slot in obj.material_slots:
        if slot.material and slot.material.use_nodes:
            tex = next((n for n in slot.material.node_tree.nodes if n.type == "TEX_IMAGE"), None)
            if tex:
                break
    if tex is None:
        raise SystemExit("mesh has no image texture; run mesh-clean first")
    tex.interpolation = "Closest"
    for name, png in json.loads(Path(jobs_file).read_text(encoding="utf-8")):
        tex.image = bpy.data.images.load(png, check_existing=False)
        render(obj, out_dir / f"lineup_{name}.png", size, dims)


main()
