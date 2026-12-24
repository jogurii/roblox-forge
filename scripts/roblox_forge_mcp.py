#!/usr/bin/env python3
"""
roblox_forge_mcp.py — Local Zero-Credit MCP Server for RobloxForge (Universal Skill).

Register in your MCP client config (`mcp_config.json`):
{
  "mcpServers": {
    "roblox-forge": {
      "command": "python",
      "args": ["/absolute/path/to/roblox-forge/scripts/roblox_forge_mcp.py"]
    }
  }
}
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
if str(FORGE_DIR) not in sys.path:
    sys.path.insert(0, str(FORGE_DIR))

from mcp.server.fastmcp import FastMCP

import ai_local_bridge
import blender_rig_forge
import compat_forge
import forge_cli
import icon_forge
import luau_keyframe_forge
import open_cloud_uploader
import sfx_forge
import ui_forge
import vfx_forge

mcp = FastMCP("roblox-forge")


@mcp.tool()
def forge_doctor() -> str:
    """Check RobloxForge dependencies, Open Cloud configuration status, and local asset cache."""
    return json.dumps(forge_cli.run_doctor(), indent=2)


@mcp.tool()
def forge_process_icon(
    input_path: str,
    output_path: str,
    size: int = 512,
    outline_px: int = 0,
    outline_hex: str = "#10121a",
    drop_shadow: bool = False,
    remove_bg: bool = True,
    tolerance: float = 24.0,
    bg_mode: str = "auto",
    punch_holes: bool = False,
) -> str:
    """Remove background cleanly without eroding dark ink outlines (`bg_mode='auto'|'flood'|'chroma'|'ai'`), trim, center, and export a crisp transparent PNG icon."""
    res = icon_forge.process_ui_icon(
        input_path=input_path,
        output_path=output_path,
        size=size,
        remove_bg=remove_bg,
        tolerance=tolerance,
        use_grabcut=(bg_mode == "grabcut"),
        outline_px=outline_px,
        outline_hex=outline_hex,
        drop_shadow=drop_shadow,
        punch_holes=punch_holes,
        bg_mode=bg_mode,
    )
    return json.dumps(res, indent=2)


@mcp.tool()
def forge_pack_flipbook(input_dir: str, output_path: str, grid: int = 4, sheet_size: int = 1024, remove_bg: bool = False) -> str:
    """Pack a folder of sequential VFX frames into a Roblox ParticleEmitter Flipbook sprite sheet (2x2, 4x4, or 8x8)."""
    res = icon_forge.pack_vfx_flipbook(input_dir, output_path, grid=grid, sheet_size=sheet_size, remove_bg=remove_bg)
    return json.dumps(res, indent=2)


@mcp.tool()
def forge_grade_thumbnail(input_path: str, output_path: str, width: int = 1920, height: int = 1080) -> str:
    """Center-crop and punchily color-grade an image into a 16:9 Roblox Game Thumbnail PNG."""
    res = icon_forge.grade_thumbnail(input_path, output_path, width=width, height=height)
    return json.dumps(res, indent=2)


@mcp.tool()
def forge_upload_asset(file_path: str, display_name: str = "", asset_type: str = "", force: bool = False) -> str:
    """Upload a local PNG, FBX, GLB, Audio (OGG/MP3/WAV), or Animation (RBXM/RBXMX) file to Roblox via free Open Cloud Assets API v1 with SHA-256 caching."""
    res = open_cloud_uploader.upload_asset(
        file_path=file_path,
        display_name=display_name or None,
        asset_type=asset_type or None,
        force=force,
    )
    return json.dumps(res, indent=2)


@mcp.tool()
def forge_resolve_decal(decal_id: str) -> str:
    """Resolve a Roblox Decal ID to its underlying Image asset ID (`legacy-asset:manage` scope) or working `rbxthumb://` URI."""
    return json.dumps(open_cloud_uploader.resolve_decal_to_image(decal_id), indent=2)


@mcp.tool()
def forge_generate_sfx(
    output_path: str,
    preset: str = "",
    prompt: str = "",
    duration: float = 0.0,
    pitch_mult: float = 1.0,
    mode: str = "auto",
) -> str:
    """Generate a Roblox-ready SFX audio file (.ogg/.wav/.mp3). mode='auto'|'tier1' uses the procedural synth; 'tier2' (this PC) and 'colab' use the local-ai-forge skill and need a prompt."""
    res = sfx_forge.generate_sfx(
        output_path=output_path,
        preset=preset or None,
        prompt=prompt or None,
        duration=duration if duration > 0 else None,
        pitch_mult=pitch_mult,
        mode=mode,
    )
    return json.dumps(res, indent=2)


@mcp.tool()
def forge_image_to_3d(
    image_path: str,
    output_dir: str,
    asset_name: str = "GeneratedModel",
    rig_type: str = "biped_r15",
    quality: str = "auto",
    backend: str = "auto",
    mode: str = "auto",
) -> str:
    """
    Convert an image to a 3D mesh with one optional local model; raises with the options when none is ready:
    - quality='hero' or backend='pixal3d': Pixal3D on this PC. backend='pixal3d-colab': the same on a Colab GPU. quality='fast' or backend='triposr': TripoSR. backend='hunyuan3d': Hunyuan3D-2mini.
    - quality='auto': whichever of the two is installed.
    - backend='zerogpu': uploads the image to a public Hugging Face Space; ask the user first.
    - mode='tier1': a placeholder body, not a model of the image.
    """
    res = ai_local_bridge.image_to_3d(
        image_path=image_path,
        output_dir=output_dir,
        asset_name=asset_name,
        mode=mode,
        rig_type=rig_type,
        quality=quality,
        backend=backend,
    )
    return json.dumps(res, indent=2)


@mcp.tool()
def forge_auto_rig(
    mesh_path: str,
    output_dir: str,
    asset_name: str = "RiggedModel",
    rig_type: str = "biped_r15",
    anim_preset: str = "idle",
    height_studs: float = 5.5,
    max_tris: int = 8000,
    mode: str = "auto",
) -> str:
    """Auto-rig any 3D mesh (.glb/.obj/.fbx) using Mixed Tier 1+2: uses local UniRig if installed, or generates a Blender script that imports the mesh, decimates to `max_tris`, recalculates outward normals, fits bones, auto-skins weights, animates, and exports FBX."""
    res = ai_local_bridge.auto_rig_mesh(
        mesh_path=mesh_path,
        output_dir=output_dir,
        asset_name=asset_name,
        rig_type=rig_type,
        anim_preset=anim_preset,
        height_studs=height_studs,
        max_tris=max_tris,
        mode=mode,
    )
    return json.dumps(res, indent=2)


@mcp.tool()
def forge_text_to_motion(
    prompt: str,
    output_path: str,
    anim_name: str = "CustomMotion",
    motion_length_sec: float = 2.0,
    custom_spec_json: str = "",
    mode: str = "auto",
) -> str:
    """Generate character motion from text using Mixed Tier 1+2: uses local MoMask (.bvh) if installed, or compiles custom pose JSON / prompt-matched R15 KeyframeSequence to .rbxmx XML."""
    res = ai_local_bridge.text_to_motion(
        prompt=prompt,
        output_path=output_path,
        anim_name=anim_name,
        motion_length_sec=motion_length_sec,
        custom_spec_json=custom_spec_json or None,
        mode=mode,
    )
    return json.dumps(res, indent=2)


@mcp.tool()
def forge_export_anim_rbxmx(preset_name: str, output_path: str) -> str:
    """Export a built-in R15 KeyframeSequence preset (ThrowWindup, ThrowPitch, VictoryBounce, AttackSlam, CarryHold) as a .rbxmx XML file for Open Cloud Animation upload."""
    return json.dumps(luau_keyframe_forge.export_preset_to_rbxmx(preset_name, output_path), indent=2)


@mcp.tool()
def forge_tier2_status() -> str:
    """Inspect Tier 1 + optional Tier 2 local AI GPU, CUDA venv, and open-source repo readiness."""
    return json.dumps(ai_local_bridge.check_tier2_status(), indent=2)


@mcp.tool()
def forge_blender_rig_script(
    asset_name: str,
    rig_type: str = "biped_r15",
    anim_preset: str = "idle",
    build_proxy_mesh: bool = False,
    render_icon_path: str = "",
    height_studs: float = 5.5,
) -> str:
    """Generate a ready-to-run Blender Python script (`bpy`) that auto-rigs a character (biped_r15, quadruped, boss_titan), animates 60fps keyframes, and exports Roblox-scale FBX + optional transparent 3D icon."""
    return blender_rig_forge.generate_rig_and_anim_script(
        asset_name=asset_name,
        rig_type=rig_type,
        anim_preset=anim_preset,
        build_proxy_mesh=build_proxy_mesh,
        render_icon_path=render_icon_path or None,
        height_studs=height_studs,
    )


@mcp.tool()
def forge_luau_animations() -> str:
    """Return the zero-upload `ForgeAnimations` Luau ModuleScript that builds & registers real Roblox KeyframeSequences locally via KeyframeSequenceProvider."""
    return luau_keyframe_forge.generate_forge_animations_luau()


@mcp.tool()
def forge_generate_vfx_texture(preset: str, output_path: str, size: int = 512, seed: int = 42) -> str:
    """Generate a white+alpha procedural VFX texture (shockwave_ring, slash_arc, magic_circle, star_flare, lightning_streak, aura_wisps, fracture_cracks, wind_ribbon)."""
    return json.dumps(vfx_forge.generate_vfx_texture(preset, output_path, size=size, seed=seed), indent=2)


@mcp.tool()
def forge_generate_vfx_flipbook(preset: str, output_path: str, grid: int = 4, sheet_size: int = 1024, seed: int = 42) -> str:
    """Generate an animated ParticleEmitter Flipbook sprite sheet offline (lightning_arc, plasma_burst, slash_sweep, aura_flames, void_vortex)."""
    return json.dumps(vfx_forge.generate_vfx_flipbook(preset, output_path, grid=grid, sheet_size=sheet_size, seed=seed), indent=2)


@mcp.tool()
def forge_generate_vfx_mesh(preset: str, output_dir: str, mesh_name: str = "VfxMesh", scale_studs: float = 6.0) -> str:
    """Build and export a UV-unwrapped Roblox-scale 3D VFX mesh FBX via headless bpy (tornado_cone, slash_crescent, shockwave_torus, impact_crown, dome_barrier, orbital_halo)."""
    return json.dumps(vfx_forge.build_vfx_mesh(preset, output_dir, mesh_name=mesh_name, scale_studs=scale_studs), indent=2)


@mcp.tool()
def forge_luau_vfx() -> str:
    """Return the ForgeVFX.luau Aura, Mutation & Multi-Beat Superpower Ability client controller module."""
    return vfx_forge.generate_forge_vfx_luau()


@mcp.tool()
def forge_luau_pacing() -> str:
    """Return the ForgePacing.luau ScreenVeil, Smooth Bobbing, Sway & Living Ambience client module."""
    return vfx_forge.generate_forge_pacing_luau()


@mcp.tool()
def forge_luau_compat() -> str:
    """Return the ForgeCompatAudit.luau Desktop/Mobile/Console compatibility calculator script for Studio `execute_luau`."""
    return compat_forge.generate_compat_audit_luau()


@mcp.tool()
def forge_luau_ui() -> str:
    """Return the ForgeUI.luau Scale + UIAspectRatioConstraint + CoreUISafeInsets + SelectionGroup cross-platform UI toolkit module."""
    return ui_forge.generate_forge_ui_luau()


@mcp.tool()
def forge_asset_manifest() -> str:
    """Compile all cached Open Cloud uploaded assets into a typed AssetManifest.luau module with InsertService Image resolution."""
    return ui_forge.generate_asset_manifest_luau(open_cloud_uploader.load_registry())


@mcp.tool()
def forge_list_registry() -> str:
    """List all locally cached Roblox Open Cloud asset IDs (`rbxassetid://...`) in asset_registry.json."""
    return json.dumps(open_cloud_uploader.load_registry(), indent=2)


if __name__ == "__main__":
    mcp.run()
