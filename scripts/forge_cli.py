#!/usr/bin/env python3
"""
forge_cli.py — Unified CLI for RobloxForge (local zero-credit toolkit).

Usage:
  python scripts/forge_cli.py doctor
  python scripts/forge_cli.py icon raw.png out_icon.png --size 512 --outline 6 --shadow
  python scripts/forge_cli.py flipbook ./frames_dir out_sheet.png --grid 4 --size 1024
  python scripts/forge_cli.py thumbnail raw_thumb.png out_thumb.png
  python scripts/forge_cli.py upload out_icon.png --name "ShopIcon"
  python scripts/forge_cli.py registry
  python scripts/forge_cli.py blender-rig WarHyena --rig quadruped --anim walk --out-script ./rig.py
  python scripts/forge_cli.py luau-anims --out ./ForgeAnimations.luau
  python scripts/forge_cli.py playtest-bot --out ./ForgePlaytestBot.luau
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
if str(FORGE_DIR) not in sys.path:
    sys.path.insert(0, str(FORGE_DIR))

import ai_local_bridge
import blender_rig_forge
import compat_forge
import icon_forge
import luau_keyframe_forge
import open_cloud_uploader
import sfx_forge
import ui_forge
import vfx_forge
import vfx_flipbook_tools


def run_doctor() -> dict:
    deps = {}
    for mod in ("PIL", "cv2", "numpy", "scipy", "requests", "mcp"):
        try:
            __import__(mod)
            deps[mod] = True
        except Exception:
            deps[mod] = False

    creds = open_cloud_uploader.get_credentials()
    reg = open_cloud_uploader.load_registry()
    tier2 = ai_local_bridge.check_tier2_status()
    return {
        "toolkit": "RobloxForge v2.0 (Universal Mixed Tier 1 + Tier 2 Toolkit)",
        "scripts_dir": str(FORGE_DIR),
        "cwd": str(Path.cwd()),
        "python_deps": deps,
        "all_tier1_deps_ok": all(deps.values()),
        "ffmpeg_found": sfx_forge._find_ffmpeg() is not None,
        "open_cloud_configured": bool(creds["api_key"] and (creds["user_id"] or creds["group_id"])),
        "open_cloud_registry": str(open_cloud_uploader.REGISTRY_PATH),
        "cached_assets_count": len(reg.get("assets", {})),
        "blender_runner": ai_local_bridge.find_blender_runner(),
        "kinearc": ai_local_bridge.find_kinearc_scripts(),
        "tier2_local_ai": tier2,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="forge_cli.py", description="RobloxForge Local Zero-Credit Asset & Rig CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="Check Python deps, Open Cloud config, and local asset cache")
    sub.add_parser("registry", help="List all cached uploaded Roblox asset IDs")

    p_icon = sub.add_parser("icon", help="Remove background, trim, outline & export Roblox UI icon PNG")
    p_icon.add_argument("input")
    p_icon.add_argument("output")
    p_icon.add_argument("--size", type=int, default=512)
    p_icon.add_argument("--padding", type=float, default=0.09)
    p_icon.add_argument("--no-bg-remove", action="store_true")
    p_icon.add_argument("--tolerance", type=float, default=24.0)
    p_icon.add_argument("--no-grabcut", action="store_true")
    p_icon.add_argument("--bg-mode", choices=["auto", "flood", "chroma", "grabcut", "ai"], default="auto")
    p_icon.add_argument("--outline", type=int, default=0)
    p_icon.add_argument("--outline-color", default="#10121a")
    p_icon.add_argument("--shadow", action="store_true")
    p_icon.add_argument("--punch-holes", action="store_true", help="Punch enclosed background holes (e.g. basket handles)")

    p_flip = sub.add_parser("flipbook", help="Pack VFX frames into Roblox ParticleEmitter Flipbook sprite sheet")
    p_flip.add_argument("input_dir")
    p_flip.add_argument("output")
    p_flip.add_argument("--grid", type=int, default=4, choices=[2, 4, 8])
    p_flip.add_argument("--size", type=int, default=1024)
    p_flip.add_argument("--remove-bg", action="store_true")

    p_thumb = sub.add_parser("thumbnail", help="Crop & color-grade 16:9 Roblox Game Thumbnail (1920x1080)")
    p_thumb.add_argument("input")
    p_thumb.add_argument("output")
    p_thumb.add_argument("--width", type=int, default=1920)
    p_thumb.add_argument("--height", type=int, default=1080)

    p_util = sub.add_parser("icon-utility", help="Generate supersampled transparent white CoreUI-style glyphs (bag, gear, shop_basket)")
    p_util.add_argument("preset", choices=["bag", "gear", "shop_basket"])
    p_util.add_argument("output")
    p_util.add_argument("--size", type=int, default=256)

    p_up = sub.add_parser("upload", help="Upload PNG/FBX/Audio/RBXMX to Roblox Open Cloud (SHA-256 cached)")
    p_up.add_argument("file")
    p_up.add_argument("--name", default=None)
    p_up.add_argument("--desc", default="Uploaded via RobloxForge local toolkit")
    p_up.add_argument("--asset-type", choices=["Image", "Decal", "Model", "Audio", "Animation"], default=None)
    p_up.add_argument("--force", action="store_true")

    p_dec = sub.add_parser("resolve-decal", help="Resolve a Roblox Decal ID to its underlying Image ID or rbxthumb")
    p_dec.add_argument("decal_id")

    p_sfx = sub.add_parser("sfx", help="Generate game SFX (.ogg/.wav/.mp3) using Mixed Tier 1/Tier 2")
    p_sfx.add_argument("output")
    p_sfx.add_argument("--preset", choices=sfx_forge.SFX_PRESETS, default=None)
    p_sfx.add_argument("--prompt", default=None)
    p_sfx.add_argument("--duration", type=float, default=None)
    p_sfx.add_argument("--pitch", type=float, default=1.0)
    p_sfx.add_argument("--mode", choices=["auto", "tier1", "tier2", "colab"], default="auto")
    p_sfx.add_argument("--seed", type=int, default=None)

    p_sfxb = sub.add_parser("sfx-batch", help="Render a sound list (JSON) with N takes each, cleaned + flagged, plus a listening page")
    p_sfxb.add_argument("jobs", help='JSON list: [{"name","kind","prompt"|"preset","duration"}]')
    p_sfxb.add_argument("out_dir")
    p_sfxb.add_argument("--takes", type=int, default=3)
    p_sfxb.add_argument("--seed", type=int, default=1234)
    p_sfxb.add_argument("--mode", choices=["auto", "tier1", "tier2", "colab"], default="auto")

    p_aud = sub.add_parser("sfx-audition", help="Write index.html listening page (Keep/Maybe/No + notes) for a folder of audio")
    p_aud.add_argument("folder")

    p_ref = sub.add_parser("sfx-reference", help="Measure the SFX character of a reference gameplay clip (targets + event snippets)")
    p_ref.add_argument("source", help="video or audio file")
    p_ref.add_argument("out_dir")
    p_ref.add_argument("--start", type=float, default=0.0)
    p_ref.add_argument("--end", type=float, default=None)
    p_ref.add_argument("--top", type=int, default=40)

    p_lay = sub.add_parser("sfx-layer", help="Render one layered SFX from a JSON recipe (files + synth thump/click)")
    p_lay.add_argument("recipe")
    p_lay.add_argument("output")
    p_lay.add_argument("--base", default=".", help="folder the recipe's file paths are relative to")

    p_brd = sub.add_parser("sfx-board", help="Build a sound board: finalists + blends per game moment, with a listening page")
    p_brd.add_argument("board")
    p_brd.add_argument("out_dir")
    p_brd.add_argument("--base", default=".")

    p_mus = sub.add_parser("music", help="Original instrumental music with ACE Music (local-ai-forge skill); N takes per job + listening page")
    p_mus.add_argument("jobs")
    p_mus.add_argument("out_dir")
    p_mus.add_argument("--takes", type=int, default=2)
    p_mus.add_argument("--where", choices=["pc", "colab"], default="pc")
    p_mus.add_argument("--seed", type=int, default=1234)

    p_vb = sub.add_parser("voice-babble", help="Cozy vowel-blip NPC voice for a line of text (made in code, any language)")
    p_vb.add_argument("text")
    p_vb.add_argument("output")
    p_vb.add_argument("--f0", type=float, default=400.0, help="base pitch Hz (high ~520, mid ~380, low ~240)")
    p_vb.add_argument("--speed", type=float, default=1.0)
    p_vb.add_argument("--density", type=float, default=2.2, help="letters per blip (lower = more blips)")
    p_vb.add_argument("--seed", type=int, default=3)

    p_vt = sub.add_parser("voice-toonify", help="Make a voice clip toony: pitch + formants up together (ffmpeg rubberband)")
    p_vt.add_argument("source")
    p_vt.add_argument("output")
    p_vt.add_argument("--pitch", type=float, default=1.33)
    p_vt.add_argument("--tempo", type=float, default=1.08)

    p_vl = sub.add_parser("voice-lines", help="Chatterbox (MIT) performs NPC lines in each character's reference voice")
    p_vl.add_argument("lines")
    p_vl.add_argument("characters")
    p_vl.add_argument("out_dir")
    p_vl.add_argument("--takes", type=int, default=2)
    p_vl.add_argument("--seed", type=int, default=7)

    p_loop = sub.add_parser("sfx-loop", help="Seamless stereo loop (ambience/music) with equal-power crossfade; bar-snapped with --bpm/--bars")
    p_loop.add_argument("source")
    p_loop.add_argument("output")
    p_loop.add_argument("--length", type=float, default=None)
    p_loop.add_argument("--xfade", type=float, default=None)
    p_loop.add_argument("--start", type=float, default=0.0)
    p_loop.add_argument("--bpm", type=float, default=None)
    p_loop.add_argument("--bars", type=int, default=None)
    p_loop.add_argument("--preview", action="store_true")
    p_loop.add_argument("--no-search", action="store_true", help="music: cut exactly bars*60/bpm at --start (no seam search)")

    p_lib = sub.add_parser("sfx-library", help="Index / search a local sound library and copy matches into a listening page")
    p_lib.add_argument("action", choices=["index", "search", "pick"])
    p_lib.add_argument("root", help="library folder (e.g. an unzipped Sonniss GDC bundle)")
    p_lib.add_argument("rest", nargs="*", help="search: queries...  pick: out_dir then queries...")
    p_lib.add_argument("--max-dur", type=float, default=None)
    p_lib.add_argument("--kind", default="other")
    p_lib.add_argument("--limit", type=int, default=60)
    p_lib.add_argument("--rebuild", action="store_true")

    p_3d = sub.add_parser("image-to-3d", help="Image to 3D mesh with one optional local model; stops with the options when none is ready")
    p_3d.add_argument("image")
    p_3d.add_argument("output_dir")
    p_3d.add_argument("--name", default="GeneratedModel")
    p_3d.add_argument("--rig", choices=blender_rig_forge.RIG_PRESETS, default="biped_r15")
    p_3d.add_argument("--quality", choices=["auto", "fast", "hero"], default="auto", help="fast=TripoSR, hero=Pixal3D, auto=Pixal3D when it is ready, else whichever is installed")
    p_3d.add_argument("--backend", choices=["auto", "pixal3d", "pixal3d-colab", "triposr", "hunyuan3d", "zerogpu"], default="auto", help="pixal3d and pixal3d-colab use the optional local-ai-forge skill; zerogpu uploads the image to a public Hugging Face Space")
    p_3d.add_argument("--faces", type=int, default=8000, help="Pixal3D only: triangles in the finished mesh")
    p_3d.add_argument("--mode", choices=["auto", "tier1", "tier2"], default="auto", help="tier1 makes a placeholder body only")

    p_br = sub.add_parser("brick-render", help="Render a brick creature spec from front/left/back/top/3-4 for checking")
    p_br.add_argument("spec")
    p_br.add_argument("output_dir")
    p_br.add_argument("--views", default="front,left,back,top,q34")
    p_br.add_argument("--samples", type=int, default=48)
    p_br.add_argument("--blocks", default=None, help="a project's own block_creature.py (default: the skill's)")

    p_bc = sub.add_parser("brick-compare", help="Sheet views vs brick renders at equal height with a silhouette overlay")
    p_bc.add_argument("views_dir", help="folder with view_front/left/back.png")
    p_bc.add_argument("render_dir", help="folder with front/left/back.png from brick-render")
    p_bc.add_argument("out_png")
    p_bc.add_argument("--views", default="front,left,back")

    p_be = sub.add_parser("brick-export", help="Brick creature to one textured mesh per rig group + pivots for Motor6Ds")
    p_be.add_argument("spec")
    p_be.add_argument("output_dir")
    p_be.add_argument("--texture", type=int, default=1024)
    p_be.add_argument("--blocks", default=None)
    p_be.add_argument("--lite", action="store_true", help="drop faces buried inside other boxes, 8-sided studs")
    p_be.add_argument("--no-bevel", action="store_true", help="sharp box edges, about 3/4 fewer triangles")

    p_bk = sub.add_parser("brick-kit", help="Static brick prop specs to one mesh each sharing one baked texture")
    p_bk.add_argument("specs", nargs="+", help="prop spec files or folders of them")
    p_bk.add_argument("output_dir")
    p_bk.add_argument("--name", default="Kit")
    p_bk.add_argument("--texture", type=int, default=1024)
    p_bk.add_argument("--bevel", action="store_true", help="keep box edge bevels (hero props seen up close)")
    p_bk.add_argument("--tiling", action="store_true", help="one mesh per colour repeating a small panel tile per colour; sharp at any size")
    p_bk.add_argument("--blocks", default=None)

    p_mr = sub.add_parser("mesh-reshape", help="Scale parts (head, muzzle) by box regions and lower triangles with a texture rebake")
    p_mr.add_argument("mesh")
    p_mr.add_argument("spec", help="JSON: regions[] {center, half, scale, pivot, core}, tris, symmetric")
    p_mr.add_argument("output_dir")
    p_mr.add_argument("--name", default="Reshaped")

    p_mf = sub.add_parser("mesh-fit", help="Pull a generated mesh's proportions onto the turnaround views (front/side/back outlines)")
    p_mf.add_argument("mesh")
    p_mf.add_argument("views_dir", help="folder from sheet-split with view_front/left/back.png")
    p_mf.add_argument("output_dir")
    p_mf.add_argument("--name", default="Fitted")
    p_mf.add_argument("--iters", type=int, default=2)
    p_mf.add_argument("--strength", type=float, default=1.0, help="0..1, how far each pass moves toward the sheet")
    p_mf.add_argument("--views", help="comma list from front,back,side (default all); leave side out when it stretches the body")

    p_ap = sub.add_parser("ai-paint", help="Local Hunyuan3D-2 Paint: texture an existing mesh from one reference image, snapped to a palette (8 GB OK)")
    p_ap.add_argument("mesh")
    p_ap.add_argument("image", help="reference view, usually the sheet's front view (background is cut out)")
    p_ap.add_argument("output_dir")
    p_ap.add_argument("--name", default="Model")
    p_ap.add_argument("--palette", help='hex list from the detail sheet, e.g. "#F2F2EF,#C8202A"')
    p_ap.add_argument("--texture-size", type=int, default=1024)

    p_mp = sub.add_parser("mesh-paint", help="Paint parts by rule on a textured mesh: chain tips, twisted rope stripes, decals; --grid to read coordinates")
    p_mp.add_argument("mesh")
    p_mp.add_argument("spec", help="paint JSON (chains[].tip, bands[], decals[]); '-' with --grid")
    p_mp.add_argument("output_dir")
    p_mp.add_argument("--name", default="Painted")
    p_mp.add_argument("--grid", action="store_true", help="only render front and side views with a 0.1 grid of the box")

    p_mc = sub.add_parser("mesh-clean", help="Heavy AI mesh -> low-poly Roblox mesh: merge, drop junk, symmetrize, decimate, N flat colours, smooth by angle")
    p_mc.add_argument("mesh")
    p_mc.add_argument("output_dir")
    p_mc.add_argument("--name", default="CleanMesh")
    p_mc.add_argument("--tris", type=int, default=7000, help="triangle budget after decimation")
    p_mc.add_argument("--colors", type=int, default=6, help="number of flat colours in the palette")
    p_mc.add_argument("--symmetry", choices=["x+", "x-", "none"], default="x+", help="mirror the +X or -X half across X; none for asymmetric models")
    p_mc.add_argument("--merge", type=float, default=0.0005, help="merge distance as a fraction of the bounding-box diagonal")
    p_mc.add_argument("--min-island", type=int, default=12, help="drop disconnected pieces with fewer faces than this")
    p_mc.add_argument("--smooth-angle", type=float, default=30.0)
    p_mc.add_argument("--render", type=int, default=640, help="before/after render size in px, 0 = skip renders")
    p_mc.add_argument("--texture-size", type=int, default=1024, help="with --views-dir: bake view colours into a texture this size; 0 = one flat colour per face")
    p_mc.add_argument("--palette", default=None, help="snap colours to these hex values, e.g. '#F2F2EF,#C8202A,#8C1A22,#1E1E1E' (from the detail sheet)")
    p_mc.add_argument("--views-dir", default=None, help="sheet-split output folder: take colours from view_front/side/back PNGs (for untextured meshes)")

    p_mv = sub.add_parser("mesh-variant", help="Palette-swap variants (golden, shadow, bloom...) of a mesh-clean mesh + lineup render")
    p_mv.add_argument("mesh")
    p_mv.add_argument("palette_png")
    p_mv.add_argument("output_dir")
    p_mv.add_argument("--variants", nargs="+", default=None, help="presets: golden shadow frost bloom ember toxic")
    p_mv.add_argument("--map", default=None, help="JSON of custom variants (ramp or colors per palette cell)")
    p_mv.add_argument("--render", type=int, default=420, help="lineup render size per model in px, 0 = skip")

    p_v3 = sub.add_parser("views-to-3d", help="Local free shape from split turnaround views with Hunyuan3D-2mv (front/left/back)")
    p_v3.add_argument("views_dir", help="sheet-split output folder with view_front/view_left/view_back PNGs")
    p_v3.add_argument("output_dir")
    p_v3.add_argument("--name", default="Model")
    p_v3.add_argument("--steps", type=int, default=50)
    p_v3.add_argument("--octree", type=int, default=256, help="shape resolution; 380 needs more VRAM than 8 GB cards have")
    p_v3.add_argument("--seed", type=int, default=12345)
    p_v3.add_argument("--tol", type=float, default=14.0, help="background cut-out tolerance (0-255)")

    p_ss = sub.add_parser("sheet-split", help="Cut a turnaround sheet on a plain background into one image per view")
    p_ss.add_argument("sheet")
    p_ss.add_argument("output_dir")
    p_ss.add_argument("--names", nargs="+", default=None, help="view names left to right, e.g. front side back three_quarter")
    p_ss.add_argument("--threshold", type=int, default=28, help="colour distance from the background that counts as figure")
    p_ss.add_argument("--size", type=int, default=1024, help="square output size per view in px")

    p_rc = sub.add_parser("rig-chains", help="Add tail/tentacle/ear/wing bone chains with a looping sway to a rig or plain mesh")
    p_rc.add_argument("mesh")
    p_rc.add_argument("chains_json")
    p_rc.add_argument("output_dir")
    p_rc.add_argument("--name", default="ChainRig")
    p_rc.add_argument("--render", type=int, default=420, help="sway preview size per frame in px, 0 = skip")
    p_rc.add_argument("--force", action="store_true", help="skip the check that every chain runs along real geometry")
    p_rc.add_argument("--texture", default=None, help="palette PNG to relink when the input FBX lost its texture path")

    p_autorig = sub.add_parser("rig-mesh", help="Auto-rig any .glb/.obj/.fbx mesh using Mixed Tier 2 (UniRig) or Tier 1 Blender auto-fitter")
    p_autorig.add_argument("mesh")
    p_autorig.add_argument("output_dir")
    p_autorig.add_argument("--name", default="RiggedModel")
    p_autorig.add_argument("--rig", choices=blender_rig_forge.RIG_PRESETS, default="biped_r15")
    p_autorig.add_argument("--anim", choices=blender_rig_forge.ANIM_PRESETS, default="idle")
    p_autorig.add_argument("--height", type=float, default=5.5)
    p_autorig.add_argument("--max-tris", type=int, default=8000, help="Auto-decimate imported 3D meshes down to this triangle budget")
    p_autorig.add_argument("--mode", choices=["auto", "tier1", "tier2"], default="auto")

    p_t2m = sub.add_parser("text-to-motion", help="Generate animation from text prompt using Mixed Tier 2 (MoMask) or Tier 1 .rbxmx compiler")
    p_t2m.add_argument("prompt")
    p_t2m.add_argument("output")
    p_t2m.add_argument("--name", default="CustomMotion")
    p_t2m.add_argument("--duration", type=float, default=2.0)
    p_t2m.add_argument("--spec-json", default=None, help="Optional path to custom multi-joint keyframe JSON spec")
    p_t2m.add_argument("--mode", choices=["auto", "tier1", "tier2"], default="auto")

    p_rig = sub.add_parser("blender-rig", help="Generate Blender auto-rig + 60fps FBX animation Python script")
    p_rig.add_argument("asset_name")
    p_rig.add_argument("--rig", choices=blender_rig_forge.RIG_PRESETS, default="biped_r15")
    p_rig.add_argument("--anim", choices=blender_rig_forge.ANIM_PRESETS, default="idle")
    p_rig.add_argument("--export-dir", default="./assets/rigs")
    p_rig.add_argument("--proxy-mesh", action="store_true")
    p_rig.add_argument("--render-icon", default=None)
    p_rig.add_argument("--height", type=float, default=5.5)
    p_rig.add_argument("--out-script", default=None)

    p_anim = sub.add_parser("luau-anims", help="Export zero-upload ForgeAnimations KeyframeSequence Luau module")
    p_anim.add_argument("--out", default=None)

    p_rbxmx = sub.add_parser("export-anim-rbxmx", help="Export built-in R15 animation preset as .rbxmx XML for Open Cloud Animation upload")
    p_rbxmx.add_argument("preset", choices=list(luau_keyframe_forge.PY_ANIM_PRESETS.keys()))
    p_rbxmx.add_argument("output")

    p_bot = sub.add_parser("playtest-bot", help="Export ForgePlaytestBot Client automation harness")
    p_bot.add_argument("--out", default=None)

    p_vtex = sub.add_parser("vfx-tex", help="Generate procedural white+alpha VFX texture (aura, slash, shockwave, runes, lightning)")
    p_vtex.add_argument("preset", choices=vfx_forge.VFX_TEXTURE_PRESETS)
    p_vtex.add_argument("output")
    p_vtex.add_argument("--size", type=int, default=512)
    p_vtex.add_argument("--seed", type=int, default=42)

    p_vfb = sub.add_parser("vfx-flipbook", help="Generate procedural animated ParticleEmitter Flipbook sheet (2x2/4x4/8x8)")
    p_vfb.add_argument("preset", choices=vfx_forge.VFX_FLIPBOOK_PRESETS)
    p_vfb.add_argument("output")
    p_vfb.add_argument("--grid", type=int, default=4, choices=[2, 4, 8])
    p_vfb.add_argument("--size", type=int, default=1024)
    p_vfb.add_argument("--seed", type=int, default=42)

    p_vvfb = sub.add_parser("vfx-video-flipbook", help="Key a black-background AI video clip into a Roblox ParticleEmitter flipbook sheet")
    p_vvfb.add_argument("video")
    p_vvfb.add_argument("output")
    p_vvfb.add_argument("--grid", type=int, default=4, choices=[2, 4, 8])
    p_vvfb.add_argument("--size", type=int, default=1024)
    p_vvfb.add_argument("--start", type=int, default=-1)
    p_vvfb.add_argument("--end", type=int, default=-1)
    p_vvfb.add_argument("--floor", type=float, default=0.06)
    p_vvfb.add_argument("--gain", type=float, default=1.3)
    p_vvfb.add_argument("--gutter", type=int, default=6)
    p_vvfb.add_argument("--contact", default=None, help="Optional mid-grey JPG contact sheet preview")

    p_vgrade = sub.add_parser("vfx-grade", help="Density-ramp recolor an elemental flipbook sheet and fade its tail")
    p_vgrade.add_argument("sheet")
    p_vgrade.add_argument("output")
    p_vgrade.add_argument("--element", default="fire", choices=sorted(vfx_flipbook_tools.ELEMENT_RAMPS.keys()))
    p_vgrade.add_argument("--grid", type=int, default=4, choices=[2, 4, 8])
    p_vgrade.add_argument("--erode", type=float, default=0.0)
    p_vgrade.add_argument("--fade-tail", type=float, default=0.25)
    p_vgrade.add_argument("--cool-tail", type=float, default=0.0)

    p_vaudit = sub.add_parser("vfx-audit", help="Audit a VFX texture or flipbook for border clipping, empty cells, and small-size readability")
    p_vaudit.add_argument("image")
    p_vaudit.add_argument("--grid", type=int, default=None, choices=[2, 4, 8])

    p_vff = sub.add_parser("vfx-first-frame", help="Place a generated VFX image on pure black for image-to-video generation")
    p_vff.add_argument("image")
    p_vff.add_argument("output")
    p_vff.add_argument("--size", type=int, default=1024)
    p_vff.add_argument("--scale", type=float, default=0.72)

    p_vmesh = sub.add_parser("vfx-mesh", help="Generate UV-unwrapped 3D VFX Mesh FBX (tornado, slash, shockwave, dome) via headless bpy")
    p_vmesh.add_argument("preset", choices=vfx_forge.VFX_MESH_PRESETS)
    p_vmesh.add_argument("output_dir")
    p_vmesh.add_argument("--name", default="VfxMesh")
    p_vmesh.add_argument("--scale", type=float, default=6.0)

    p_vluau = sub.add_parser("vfx-luau", help="Export ForgeVFX.luau Aura, Mutation & Ability client FX controller")
    p_vluau.add_argument("--out", default=None)

    p_pluau = sub.add_parser("pacing-luau", help="Export ForgePacing.luau ScreenVeil, Bobbing & Living Ambience controller")
    p_pluau.add_argument("--out", default=None)

    p_cluau = sub.add_parser("compat-luau", help="Export ForgeCompatAudit.luau Desktop/Mobile/Console compatibility calculator")
    p_cluau.add_argument("--out", default=None)

    p_uiuau = sub.add_parser("ui-luau", help="Export ForgeUI.luau Scale-driven cross-platform UI toolkit")
    p_uiuau.add_argument("--out", default=None)

    p_a2s = sub.add_parser("asset-to-studio", help="Batch-upload files/dir to Open Cloud & export AssetManifest.luau")
    p_a2s.add_argument("inputs", nargs="*", help="Asset files or folders to upload before building manifest")
    p_a2s.add_argument("--out", default=None, help="Output AssetManifest.luau path")
    p_a2s.add_argument("--ids-file", default=None, help="Also write/merge a markdown table: name | image id | source")
    p_up.add_argument("--ids-file", default=None, help="Also write/merge a markdown table: name | image id | source")
    sub.add_parser("studio-image-id-snippet", help="Print the Studio Luau that turns a Decal id into its Image id (fallback when no legacy-asset:manage)")

    p_bw = sub.add_parser("brick-word", help="Brick-built word (HUD banner / sticker): 5x7 brick font, styles chunky|stacked, via headless Blender")
    p_bw.add_argument("word")
    p_bw.add_argument("out_dir")
    p_bw.add_argument("--style", choices=["chunky", "stacked"], default="chunky")
    p_bw.add_argument("--color", default="orange", help="chunky: one colour name or #rrggbb")
    p_bw.add_argument("--colors", nargs="+", default=None, help="stacked: letter colours cycled (names or #rrggbb), default red yellow blue green")
    p_bw.add_argument("--pitch", type=float, default=11.0, help="camera height angle in degrees")
    p_bw.add_argument("--yaw", type=float, default=6.0, help="camera side angle in degrees (0 = straight on)")
    p_bw.add_argument("--res", default="2000x800")
    p_bw.add_argument("--no-sticker", action="store_true", help="skip the white rim + dark outline sticker")

    p_ev = sub.add_parser("evidence", help="Review evidence: contact sheet of a video, side-by-side images, labelled grid, frame grabs")
    ev = p_ev.add_subparsers(dest="ev_cmd", required=True)
    e1 = ev.add_parser("contact", help="mp4 -> labelled grid of N evenly spaced frames")
    e1.add_argument("video"); e1.add_argument("out")
    e1.add_argument("--frames", type=int, default=12); e1.add_argument("--cols", type=int, default=4); e1.add_argument("--width", type=int, default=480)
    e2 = ev.add_parser("side", help="2+ images -> labelled side-by-side at the same height")
    e2.add_argument("images", nargs="+", help="images then the output path as the LAST argument")
    e2.add_argument("--labels", nargs="+", default=None); e2.add_argument("--height", type=int, default=720)
    e3 = ev.add_parser("grid", help="images -> labelled sheet (last positional = output path)")
    e3.add_argument("images", nargs="+")
    e3.add_argument("--labels", nargs="+", default=None); e3.add_argument("--cols", type=int, default=2); e3.add_argument("--cell", type=int, default=640)
    e4 = ev.add_parser("frames", help="extract frames at given times (seconds)")
    e4.add_argument("video"); e4.add_argument("out_dir")
    e4.add_argument("--times", nargs="+", type=float, required=True); e4.add_argument("--width", type=int, default=None)

    sub.add_parser("tier2-status", help="Inspect optional Tier 2 local AI GPU/repos readiness")
    sub.add_parser("setup-guide", help="Print recommended local AI install commands for an 8 GB GPU")

    args = ap.parse_args(argv)

    if args.cmd == "doctor":
        print(json.dumps(run_doctor(), indent=2))
    elif args.cmd == "registry":
        print(json.dumps(open_cloud_uploader.load_registry(), indent=2))
    elif args.cmd == "icon":
        res = icon_forge.process_ui_icon(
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
        print(json.dumps(res, indent=2))
    elif args.cmd == "icon-utility":
        res = icon_forge.generate_utility_icon(args.preset, args.output, size=args.size)
        print(json.dumps(res, indent=2))
    elif args.cmd == "flipbook":
        res = icon_forge.pack_vfx_flipbook(
            args.input_dir, args.output, grid=args.grid, sheet_size=args.size, remove_bg=args.remove_bg
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "thumbnail":
        res = icon_forge.grade_thumbnail(args.input, args.output, width=args.width, height=args.height)
        print(json.dumps(res, indent=2))
    elif args.cmd == "upload":
        res = open_cloud_uploader.upload_asset(
            args.file, display_name=args.name, description=args.desc, asset_type=args.asset_type, force=args.force
        )
        if args.ids_file:
            res["ids_file"] = open_cloud_uploader.write_ids_file([res], args.ids_file)
        print(json.dumps(res, indent=2))
    elif args.cmd == "studio-image-id-snippet":
        print(open_cloud_uploader.STUDIO_IMAGE_ID_SNIPPET)
    elif args.cmd == "resolve-decal":
        print(json.dumps(open_cloud_uploader.resolve_decal_to_image(args.decal_id), indent=2))
    elif args.cmd == "sfx":
        res = sfx_forge.generate_sfx(
            args.output,
            preset=args.preset,
            prompt=args.prompt,
            duration=args.duration,
            pitch_mult=args.pitch,
            mode=args.mode,
            seed=args.seed,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "sfx-batch":
        res = sfx_forge.generate_sfx_batch(args.jobs, args.out_dir, takes=args.takes, seed=args.seed, mode=args.mode)
        print(json.dumps(res, indent=2))
    elif args.cmd == "sfx-audition":
        import sfx_post
        print(json.dumps({"page": str(sfx_post.build_audition_page(Path(args.folder)))}))
    elif args.cmd == "sfx-reference":
        import sfx_reference
        print(json.dumps(sfx_reference.run(args.source, args.out_dir, start=args.start, end=args.end, top=args.top), indent=1))
    elif args.cmd == "sfx-layer":
        import sfx_layer
        rec = json.loads(Path(args.recipe).read_text(encoding="utf-8-sig"))
        print(json.dumps(sfx_layer.render(rec, Path(args.output), Path(args.base)), indent=1))
    elif args.cmd == "sfx-board":
        import sfx_layer
        spec = json.loads(Path(args.board).read_text(encoding="utf-8-sig"))
        print(json.dumps(sfx_layer.board(spec, args.out_dir, Path(args.base)), indent=1))
    elif args.cmd == "music":
        import music_forge
        print(json.dumps(music_forge.generate(args.jobs, args.out_dir, takes=args.takes, seed=args.seed, where=args.where), indent=1))
    elif args.cmd == "voice-babble":
        import voice_forge
        print(json.dumps(voice_forge.babble_to_file(args.text, args.output, f0=args.f0, speed=args.speed,
                                                    density=args.density, seed=args.seed)))
    elif args.cmd == "voice-toonify":
        import voice_forge
        print(json.dumps(voice_forge.toonify(args.source, args.output, pitch=args.pitch, tempo=args.tempo)))
    elif args.cmd == "voice-lines":
        import voice_forge
        print(json.dumps(voice_forge.lines(args.lines, args.characters, args.out_dir, takes=args.takes,
                                           seed=args.seed), indent=1))
    elif args.cmd == "sfx-loop":
        import sfx_loop
        print(json.dumps(sfx_loop.run(args.source, args.output, length=args.length, xfade=args.xfade, start=args.start,
                                      bpm=args.bpm, bars=args.bars, preview=args.preview,
                                      search=not args.no_search), indent=1))
    elif args.cmd == "sfx-library":
        import sfx_library
        if args.action == "index":
            d = sfx_library.index(args.root, rebuild=args.rebuild)
            print(json.dumps({"count": d["count"], "index": str(Path(args.root) / sfx_library.INDEX_NAME)}))
        elif args.action == "search":
            hits = sfx_library.search(args.root, args.rest, max_dur=args.max_dur, limit=args.limit)
            print(json.dumps([{"path": h["path"], "dur_s": h["dur_s"]} for h in hits], indent=0))
        else:
            if not args.rest:
                raise SystemExit("pick needs: out_dir query [query...]")
            print(json.dumps(sfx_library.pick(args.root, args.rest[0], args.rest[1:], max_dur=args.max_dur,
                                              kind=args.kind, limit=args.limit), indent=1))
    elif args.cmd == "image-to-3d":
        res = ai_local_bridge.image_to_3d(
            args.image,
            args.output_dir,
            asset_name=args.name,
            mode=args.mode,
            rig_type=args.rig,
            quality=args.quality,
            backend=args.backend,
            faces=args.faces,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "brick-render":
        import brick_tools
        print(json.dumps(brick_tools.render(args.spec, args.output_dir, args.views, args.samples, args.blocks), indent=2))
    elif args.cmd == "brick-compare":
        import brick_tools
        print(json.dumps(brick_tools.compare(args.views_dir, args.render_dir, args.out_png, args.views), indent=2))
    elif args.cmd == "brick-export":
        import brick_tools
        print(json.dumps(brick_tools.export(args.spec, args.output_dir, args.texture, args.blocks, args.lite, args.no_bevel), indent=2))
    elif args.cmd == "brick-kit":
        import brick_tools
        print(json.dumps(brick_tools.kit(args.specs, args.output_dir, args.name, args.texture, args.bevel, args.blocks, args.tiling), indent=2))
    elif args.cmd == "mesh-reshape":
        import mesh_reshape
        print(json.dumps(mesh_reshape.reshape(args.mesh, args.spec, args.output_dir, name=args.name), indent=2))
    elif args.cmd == "mesh-fit":
        import mesh_fit
        print(json.dumps(mesh_fit.fit(args.mesh, args.views_dir, args.output_dir, name=args.name,
                                      iters=args.iters, strength=args.strength, views=args.views), indent=2))
    elif args.cmd == "ai-paint":
        import ai_paint
        print(json.dumps(ai_paint.ai_paint(args.mesh, args.image, args.output_dir, name=args.name,
                                           palette=args.palette, texture_size=args.texture_size), indent=2))
    elif args.cmd == "mesh-paint":
        import mesh_paint
        print(json.dumps(mesh_paint.paint(args.mesh, args.spec, args.output_dir, name=args.name, grid=args.grid), indent=2))
    elif args.cmd == "mesh-clean":
        import mesh_clean
        print(json.dumps(mesh_clean.clean(args.mesh, args.output_dir, name=args.name, tris=args.tris, colors=args.colors,
                                          symmetry=args.symmetry, merge=args.merge, min_island=args.min_island,
                                          smooth_angle=args.smooth_angle, render=args.render,
                                          views_dir=args.views_dir, palette=args.palette,
                                          texture_size=args.texture_size), indent=2))
    elif args.cmd == "mesh-variant":
        import mesh_variant
        print(json.dumps(mesh_variant.make_variants(args.mesh, args.palette_png, args.output_dir, variants=args.variants,
                                                    map_json=args.map, render=args.render), indent=2))
    elif args.cmd == "views-to-3d":
        from views_to_3d import views_to_3d
        print(json.dumps(views_to_3d(args.views_dir, args.output_dir, name=args.name, steps=args.steps,
                                     octree=args.octree, seed=args.seed, tol=args.tol), indent=2))
    elif args.cmd == "sheet-split":
        import sheet_split
        print(json.dumps(sheet_split.split(args.sheet, args.output_dir, names=args.names, threshold=args.threshold,
                                           size=args.size), indent=2))
    elif args.cmd == "rig-chains":
        import rig_chains
        print(json.dumps(rig_chains.add_chains(args.mesh, args.chains_json, args.output_dir, name=args.name,
                                               render=args.render, force=args.force,
                                               texture=args.texture), indent=2))
    elif args.cmd == "rig-mesh":
        res = ai_local_bridge.auto_rig_mesh(
            args.mesh,
            args.output_dir,
            asset_name=args.name,
            rig_type=args.rig,
            anim_preset=args.anim,
            height_studs=args.height,
            max_tris=args.max_tris,
            mode=args.mode,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "text-to-motion":
        spec_str = Path(args.spec_json).read_text(encoding="utf-8") if args.spec_json else None
        res = ai_local_bridge.text_to_motion(
            args.prompt,
            args.output,
            anim_name=args.name,
            motion_length_sec=args.duration,
            custom_spec_json=spec_str,
            mode=args.mode,
        )
        print(json.dumps(res, indent=2))
    elif args.cmd == "export-anim-rbxmx":
        res = luau_keyframe_forge.export_preset_to_rbxmx(args.preset, args.output)
        print(json.dumps(res, indent=2))
    elif args.cmd == "tier2-status":
        print(json.dumps(ai_local_bridge.check_tier2_status(), indent=2))
    elif args.cmd == "setup-guide":
        print(json.dumps(ai_local_bridge.generate_setup_commands(), indent=2))
    elif args.cmd == "blender-rig":
        code = blender_rig_forge.generate_rig_and_anim_script(
            asset_name=args.asset_name,
            rig_type=args.rig,
            anim_preset=args.anim,
            export_dir=args.export_dir,
            build_proxy_mesh=args.proxy_mesh,
            render_icon_path=args.render_icon,
            height_studs=args.height,
        )
        if args.out_script:
            p = Path(args.out_script)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(code, encoding="utf-8")
            print(json.dumps({"script_path": str(p.resolve()), "rig": args.rig, "anim": args.anim}, indent=2))
        else:
            print(code)
    elif args.cmd == "brick-word":
        sys.path.insert(0, str(FORGE_DIR / "creatures"))
        import brick_word
        print(json.dumps(brick_word.make_word(args.word, args.out_dir, style=args.style, color=args.color, colors=args.colors,
                                              pitch=args.pitch, yaw=args.yaw, res=args.res, no_sticker=args.no_sticker), indent=2))
    elif args.cmd == "evidence":
        import evidence_forge as ef
        if args.ev_cmd == "contact":
            res = ef.contact(args.video, args.out, args.frames, args.cols, args.width)
        elif args.ev_cmd == "frames":
            res = ef.frames(args.video, args.out_dir, args.times, args.width)
        else:
            *imgs, out = args.images
            res = (ef.side if args.ev_cmd == "side" else ef.grid)(imgs, out, args.labels, **({"height": args.height} if args.ev_cmd == "side" else {"cols": args.cols, "cell": args.cell}))
        print(json.dumps(res))
    elif args.cmd == "luau-anims":
        src = luau_keyframe_forge.generate_forge_animations_luau()
        if args.out:
            p = Path(args.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
            print(json.dumps({"written": str(p.resolve()), "bytes": len(src)}, indent=2))
        else:
            print(src)
    elif args.cmd == "playtest-bot":
        src = luau_keyframe_forge.generate_playtest_bot_luau()
        if args.out:
            p = Path(args.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
            print(json.dumps({"written": str(p.resolve()), "bytes": len(src)}, indent=2))
        else:
            print(src)
    elif args.cmd == "vfx-tex":
        print(json.dumps(vfx_forge.generate_vfx_texture(args.preset, args.output, size=args.size, seed=args.seed), indent=2))
    elif args.cmd == "vfx-flipbook":
        print(json.dumps(vfx_forge.generate_vfx_flipbook(args.preset, args.output, grid=args.grid, sheet_size=args.size, seed=args.seed), indent=2))
    elif args.cmd == "vfx-video-flipbook":
        print(json.dumps(vfx_flipbook_tools.video_to_flipbook(
            args.video, args.output, grid=args.grid, sheet_size=args.size, start=args.start, end=args.end,
            floor=args.floor, gain=args.gain, gutter=args.gutter, contact_sheet=args.contact,
        ), indent=2))
    elif args.cmd == "vfx-grade":
        print(json.dumps(vfx_flipbook_tools.grade_flipbook(
            args.sheet, args.output, element=args.element, grid=args.grid, erode=args.erode,
            fade_tail=args.fade_tail, cool_tail=args.cool_tail,
        ), indent=2))
    elif args.cmd == "vfx-audit":
        print(json.dumps(vfx_flipbook_tools.audit_vfx_texture(args.image, grid=args.grid), indent=2))
    elif args.cmd == "vfx-first-frame":
        print(json.dumps(vfx_flipbook_tools.make_first_frame(args.image, args.output, size=args.size, scale=args.scale), indent=2))
    elif args.cmd == "vfx-mesh":
        print(json.dumps(vfx_forge.build_vfx_mesh(args.preset, args.output_dir, mesh_name=args.name, scale_studs=args.scale), indent=2))
    elif args.cmd == "vfx-luau":
        src = vfx_forge.generate_forge_vfx_luau()
        if args.out:
            p = Path(args.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
            print(json.dumps({"written": str(p.resolve()), "bytes": len(src)}, indent=2))
        else:
            print(src)
    elif args.cmd == "pacing-luau":
        src = vfx_forge.generate_forge_pacing_luau()
        if args.out:
            p = Path(args.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
            print(json.dumps({"written": str(p.resolve()), "bytes": len(src)}, indent=2))
        else:
            print(src)
    elif args.cmd == "compat-luau":
        src = compat_forge.generate_compat_audit_luau()
        if args.out:
            p = Path(args.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
            print(json.dumps({"written": str(p.resolve()), "bytes": len(src)}, indent=2))
        else:
            print(src)
    elif args.cmd == "ui-luau":
        src = ui_forge.generate_forge_ui_luau()
        if args.out:
            p = Path(args.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
            print(json.dumps({"written": str(p.resolve()), "bytes": len(src)}, indent=2))
        else:
            print(src)
    elif args.cmd == "asset-to-studio":
        uploaded = []
        for raw_in in args.inputs:
            inp = Path(raw_in)
            files = sorted(inp.glob("*")) if inp.is_dir() else [inp]
            for f in files:
                if f.is_file() and f.suffix.lower() in open_cloud_uploader.EXT_TO_TYPE:
                    uploaded.append(open_cloud_uploader.upload_asset(str(f)))
        reg = open_cloud_uploader.load_registry()
        src = ui_forge.generate_asset_manifest_luau(reg)
        ids_file = open_cloud_uploader.write_ids_file(uploaded, args.ids_file) if args.ids_file else None
        result = {"ids_file": ids_file, "uploaded_count": len(uploaded), "total_registry_assets": len(reg.get("assets", {}))}
        if args.out:
            p = Path(args.out)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
            result["manifest_written"] = str(p.resolve())
        else:
            result["manifest_luau"] = src
        print(json.dumps(result, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
