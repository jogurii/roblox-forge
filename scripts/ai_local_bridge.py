#!/usr/bin/env python3
"""
ai_local_bridge.py — Mixed Tier 1 + Tier 2 Local AI Orchestrator & Dispatcher.
Part of RobloxForge v2.0 (local zero-credit toolkit).

Architecture:
  - Tier 1 (Zero downloads / Zero GPU required):
      Works out-of-the-box anywhere using OpenCV/Pillow, NumPy/SciPy + ffmpeg, Blender proxy rigs,
      Luau KeyframeSequenceProvider / .rbxmx XML export, and Open Cloud uploads.
  - Tier 2 (Optional Local AI or Free ZeroGPU HF Space):
      Auto-detects installed free open-source AI repos inside `$ROBLOX_FORGE_AI_DIR/repos/` + `$ROBLOX_FORGE_AI_DIR/.venv_ai/`:
        * 3D Mesh + Textures : TripoSR (~6 GB VRAM) / Hunyuan3D-2 (~6-8 GB low-VRAM) / Free HF ZeroGPU (`gradio_client`)
        * Universal Auto-Rig : UniRig (8 GB VRAM — bipeds, quadrupeds, bosses, objects)
        * Text-to-Motion     : MoMask (<8 GB VRAM) / HY-Motion-1.0 (offload/ZeroGPU) -> Blender FBX + .rbxmx
  - Sound effects and music: the optional local-ai-forge skill (see local_ai_forge.py).
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

FORGE_DIR = Path(__file__).resolve().parent
if str(FORGE_DIR) not in sys.path:
    sys.path.insert(0, str(FORGE_DIR))

import local_ai_forge  # noqa: E402


def get_ai_base_dir() -> Path:
    """Resolve Tier 2 storage root cleanly off system/repo drives when configured via ROBLOX_FORGE_AI_DIR."""
    import open_cloud_uploader

    open_cloud_uploader.load_local_env()
    env_dir = os.environ.get("ROBLOX_FORGE_AI_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path.home() / ".roblox_forge" / "ai").resolve()


def _ai_paths() -> Dict[str, Path]:
    base = get_ai_base_dir()
    return {
        "base": base,
        "local_ai": base / "repos",
        "venv": base / ".venv_ai",
        "cache": base / "cache",
        "hf_home": base / "cache" / "huggingface",
        "torch_home": base / "cache" / "torch",
        "uv_cache": base / "cache" / "uv",
    }


def _ai_subprocess_env() -> Dict[str, str]:
    p = _ai_paths()
    env = os.environ.copy()
    env["HF_HOME"] = str(p["hf_home"])
    env["TORCH_HOME"] = str(p["torch_home"])
    env["XDG_CACHE_HOME"] = str(p["cache"])
    env["UV_CACHE_DIR"] = str(p["uv_cache"])
    env["PIP_CACHE_DIR"] = str(p["cache"] / "pip")
    env["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
    env.setdefault("HF_HUB_DISABLE_XET", "1")
    return env


REPO_SPECS: Dict[str, Dict[str, Any]] = {
    "triposr": {
        "repo": "https://github.com/VAST-AI-Research/TripoSR.git",
        "dir": "TripoSR",
        "purpose": "Fast Image-to-3D mesh (~6 GB VRAM, 1-2s per mesh)",
        "image_to_3d_weights": ("stabilityai/TripoSR", "model.ckpt"),
        "vram_gb": 6,
    },
    "hunyuan3d": {
        "repo": "https://github.com/Tencent-Hunyuan/Hunyuan3D-2.git",
        "dir": "Hunyuan3D-2",
        "purpose": "High-detail Image/Text-to-3D + PBR textures (~6-8 GB VRAM w/ low_vram / 2mini)",
        "image_to_3d_weights": ("tencent/Hunyuan3D-2mini", "hunyuan3d-dit-v2-mini/model.fp16.safetensors"),
        "vram_gb": 8,
    },
    "unirig": {
        "repo": "https://github.com/VAST-AI-Research/UniRig.git",
        "dir": "UniRig",
        "purpose": "Universal AI Auto-Rigging + skin weights (8 GB VRAM; bipeds, quadrupeds, bosses)",
        "vram_gb": 8,
    },
    "momask": {
        "repo": "https://github.com/EricGuo5513/momask-codes.git",
        "dir": "momask-codes",
        "purpose": "Text-to-3D Human Motion BVH/FBX (<8 GB VRAM local)",
        "vram_gb": 6,
    },
}


def find_ai_python() -> Optional[Path]:
    """Locate the isolated CUDA Python executable in `<AI_BASE_DIR>/.venv_ai` if created."""
    venv_dir = _ai_paths()["venv"]
    candidates = [
        venv_dir / "Scripts" / "python.exe",
        venv_dir / "bin" / "python",
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


def detect_gpu() -> Dict[str, Any]:
    smi = shutil.which("nvidia-smi")
    if not smi:
        return {"has_nvidia_gpu": False, "gpu_name": None, "vram_mb": 0, "free_vram_mb": 0}
    try:
        out = subprocess.check_output(
            [smi, "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader"],
            text=True,
            timeout=5,
        ).strip()
        first = out.splitlines()[0] if out else ""
        parts = [p.strip() for p in first.split(",")]
        name = parts[0] if parts else None
        vram_mb = int("".join(ch for ch in (parts[1] if len(parts) > 1 else "0") if ch.isdigit()) or "0")
        free_mb = int("".join(ch for ch in (parts[2] if len(parts) > 2 else "0") if ch.isdigit()) or "0")
        return {"has_nvidia_gpu": True, "gpu_name": name, "vram_mb": vram_mb, "free_vram_mb": free_mb}
    except Exception:
        return {"has_nvidia_gpu": False, "gpu_name": None, "vram_mb": 0, "free_vram_mb": 0}


class InsufficientVramError(RuntimeError):
    """Raised when current free GPU VRAM is below a Tier 2 model's safe floor."""


@contextlib.contextmanager
def gpu_slot_lock(timeout_sec: float = 300.0) -> Iterator[None]:
    """
    Exclusive cross-process lock ensuring strictly ONE Tier 2 GPU job runs at a time,
    preventing two 6-8 GB models from colliding and crashing an 8 GB GPU.
    """
    lock_path = _ai_paths()["base"] / "gpu_slot.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "a+")
    start = time.monotonic()
    try:
        while True:
            try:
                if os.name == "nt":
                    import msvcrt

                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() - start > timeout_sec:
                    raise TimeoutError(f"Timed out waiting for active GPU AI job to finish ({lock_path})")
                time.sleep(0.5)
        yield
    finally:
        try:
            if os.name == "nt":
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        fh.close()


def _kill_proc_tree(proc: subprocess.Popen[str]) -> None:
    """Forcefully reap child process tree so zero zombie GPU memory ever leaks."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def _extract_glb_images(glb: Path, out_dir: Path) -> List[str]:
    """Write a GLB's embedded images next to a rig whose FBX may reference them by name only."""
    import struct
    data = glb.read_bytes()
    if data[:4] != b"glTF":
        return []
    jlen = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + jlen])
    bin_off = 20 + jlen + 8
    written = []
    for i, im in enumerate(doc.get("images", [])):
        bv = doc["bufferViews"][im["bufferView"]] if "bufferView" in im else None
        if bv is None:
            continue
        start = bin_off + bv.get("byteOffset", 0)
        ext = ".png" if im.get("mimeType", "image/png") == "image/png" else ".jpg"
        dst = out_dir / f"{im.get('name') or f'image_{i}'}{ext}"
        dst.write_bytes(data[start:start + bv["byteLength"]])
        written.append(str(dst))
    return written


def _run_isolated_gpu_job(
    cmd: List[str],
    min_free_vram_mb: int = 4200,
    cwd: Optional[Path] = None,
    timeout_sec: float = 300.0,
) -> subprocess.CompletedProcess[str]:
    """
    Safely serialize, preflight-check free VRAM, run an ephemeral GPU child process,
    and guarantee full process exit & VRAM release before returning.
    """
    with gpu_slot_lock(timeout_sec=timeout_sec):
        gpu = detect_gpu()
        if gpu["has_nvidia_gpu"] and gpu["free_vram_mb"] < min_free_vram_mb:
            raise InsufficientVramError(
                f"Free VRAM too low ({gpu['free_vram_mb']} MB free vs {min_free_vram_mb} MB needed). "
                "Close heavy GPU windows or use `--mode auto` to fall back cleanly to ZeroGPU / Tier 1."
            )
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd) if cwd else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=_ai_subprocess_env(),
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout_sec)
            return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)
        except BaseException:
            _kill_proc_tree(proc)
            raise


def _check_gradio_client() -> bool:
    try:
        import importlib.util

        return importlib.util.find_spec("gradio_client") is not None
    except Exception:
        return False


def find_blender_runner() -> Optional[Dict[str, str]]:
    """
    Locate a headless Blender runner so users never have to open Blender GUI manually:
      1. Desktop Blender (`blender --background --python <script>`)
      2. Headless `bpy` wheel inside `.venv_ai` or active Python (`python <script>`)
    """
    exe = shutil.which("blender")
    if not exe and os.name == "nt":
        bf = Path("C:/Program Files/Blender Foundation")
        if bf.is_dir():
            cands = sorted(bf.glob("*/blender.exe"), reverse=True)
            if cands:
                exe = str(cands[0])
    if exe:
        return {"kind": "blender_cli", "executable": exe}

    ai_py = find_ai_python()
    for candidate in ([ai_py] if ai_py else []) + [Path(sys.executable)]:
        try:
            probe = subprocess.run(
                [str(candidate), "-c", "import bpy; print(bpy.app.version_string)"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if probe.returncode == 0 and probe.stdout.strip():
                return {"kind": "headless_bpy", "executable": str(candidate), "bpy_version": probe.stdout.strip()}
        except Exception:
            continue
    return None


def run_blender_script(script_path: Path, timeout_sec: float = 180.0) -> Dict[str, Any]:
    """Execute a generated `bpy` script headless via Blender CLI or `.venv_ai` `bpy` without GUI."""
    runner = find_blender_runner()
    if not runner:
        return {"executed": False, "reason": "No local `blender` executable or `bpy` Python package found."}

    if runner["kind"] == "blender_cli":
        cmd = [runner["executable"], "--background", "--python", str(script_path)]
    else:
        cmd = [runner["executable"], str(script_path)]

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(script_path.parent),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env=_ai_subprocess_env(),
        )
        return {
            "executed": proc.returncode == 0,
            "kind": runner["kind"],
            "executable": runner["executable"],
            "returncode": proc.returncode,
            "stdout_tail": proc.stdout[-400:],
            "stderr_tail": proc.stderr[-400:] if proc.returncode != 0 else "",
        }
    except Exception as exc:
        return {"executed": False, "kind": runner["kind"], "error": str(exc)}


def find_kinearc_scripts() -> Dict[str, Any]:
    """Locate sibling Kinearc skill scripts used for video micro-frame analysis when present."""
    env_dir = os.environ.get("KINEARC_DIR")
    for root in (
        *([Path(env_dir).expanduser() / "scripts"] if env_dir else []),
        FORGE_DIR.parents[1] / "kinearc" / "scripts",
        Path.home() / ".gemini/config/skills/kinearc/scripts",
        Path.home() / ".agents/skills/kinearc/scripts",
        Path.home() / ".claude/skills/kinearc/scripts",
    ):
        if (root / "extract_full_motion.py").is_file():
            return {"ready": True, "scripts_dir": str(root)}
    return {"ready": False, "scripts_dir": None}


def _weights_present(repo_id: str, filename: str) -> bool:
    snapshots = _ai_paths()["hf_home"] / "hub" / f"models--{repo_id.replace('/', '--')}" / "snapshots"
    return any(snapshots.glob(f"*/{filename}"))


def _weights_command(backend: str) -> str:
    repo_id, filename = REPO_SPECS[backend]["image_to_3d_weights"]
    include = f"{Path(filename).parent.as_posix()}/config.yaml {filename}" if "/" in filename else f"config.yaml {filename}"
    return f"$env:HF_HOME = '{_ai_paths()['hf_home']}'; uvx --from huggingface_hub hf download {repo_id} {include}"


def check_tier2_status() -> Dict[str, Any]:
    ai_py = find_ai_python()
    gpu = detect_gpu()
    paths = _ai_paths()
    local_ai_dir = paths["local_ai"]

    backends: Dict[str, Dict[str, Any]] = {}
    for key, spec in REPO_SPECS.items():
        repo_path = local_ai_dir / spec["dir"]
        cloned = repo_path.is_dir()
        ready = bool(ai_py and cloned)
        backends[key] = {
            "installed_repo": cloned,
            "repo_path": str(repo_path),
            "ready": ready,
            "vram_gb_required": spec["vram_gb"],
            "purpose": spec["purpose"],
        }
        if "image_to_3d_weights" in spec:
            backends[key]["image_to_3d_ready"] = ready and _weights_present(*spec["image_to_3d_weights"])

    return {
        "mode_default": "auto (rig-mesh and text-to-motion use Tier 2 where ready, else Tier 1; image-to-3d uses one named backend or stops)",
        "tier1_ready": True,
        "tier2_base_dir": str(paths["base"]),
        "tier2_venv_ready": ai_py is not None,
        "tier2_python": str(ai_py) if ai_py else None,
        "free_zerogpu_gradio_client": _check_gradio_client(),
        "gpu": gpu,
        "local_ai_dir": str(local_ai_dir),
        "backends": backends,
        "audio_blockers": {kind: local_ai_forge.blockers(kind) for kind in ("sfx", "music")},
        "pixal3d_blockers": local_ai_forge.blockers("model3d"),
    }


def generate_setup_commands(backends: Optional[List[str]] = None) -> Dict[str, Any]:
    """Return exact zero-cost PowerShell commands using `uv` to install optional Tier 2 AI tools cleanly into ROBLOX_FORGE_AI_DIR."""
    chosen = backends or ["triposr", "momask"]
    paths = _ai_paths()
    py_exe = paths["venv"] / "Scripts" / "python.exe"
    cmds = [
        f"$env:ROBLOX_FORGE_AI_DIR = '{paths['base']}'",
        f"$env:HF_HOME = '{paths['hf_home']}'",
        f"$env:TORCH_HOME = '{paths['torch_home']}'",
        f"$env:UV_CACHE_DIR = '{paths['uv_cache']}'",
        f"$env:PIP_CACHE_DIR = '{paths['cache'] / 'pip'}'",
        f"mkdir -Force '{paths['local_ai']}', '{paths['hf_home']}', '{paths['torch_home']}', '{paths['uv_cache']}'",
        f"uv venv --python 3.11 '{paths['venv']}'",
        f"uv pip install --python '{py_exe}' torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124",
    ]
    for b in chosen:
        if b in REPO_SPECS:
            spec = REPO_SPECS[b]
            if spec.get("repo"):
                cmds.append(f"git clone {spec['repo']} '{paths['local_ai'] / spec['dir']}'")
            if "image_to_3d_weights" in spec:
                cmds.append(_weights_command(b))
    return {
        "ai_base_dir": str(paths["base"]),
        "recommended_for_8gb_vram": ["triposr", "momask"],
        "optional_universally_rig_any_creature_8gb": ["unirig"],
        "optional_high_detail_mesh_8gb_low_vram": ["hunyuan3d"],
        "install_commands_powershell": cmds,
        "optional_sfx_and_music": local_ai_forge.HOME_URL,
        "optional_zerogpu_cloud_bridge": "pip install gradio_client",
    }


def select_3d_backend(
    asset_name: str = "GeneratedModel",
    quality: str = "auto",
    backend: str = "auto",
    mode: str = "auto",
    status: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Pick the one backend image-to-3d will run. It never moves on to another one by itself:
      - mode="tier1" -> "tier1_proxy", a placeholder body made in Blender, not a model of the image
      - backend="zerogpu" -> uploads the image to a public Hugging Face Space, only when asked by name
      - backend="pixal3d-colab" -> Pixal3D on a Colab GPU through local-ai-forge, only when asked by name
      - backend or quality names a model (fast = triposr, hero = pixal3d) -> that model or an error
      - otherwise -> Pixal3D when local-ai-forge has it ready on this PC, else an installed triposr or hunyuan3d
    """
    if mode == "tier1":
        return "tier1_proxy"
    st = status or check_tier2_status()
    if backend == "zerogpu":
        if mode == "tier2":
            raise RuntimeError("`--mode tier2` is local only and `--backend zerogpu` is a cloud service. Drop one of them.")
        if not st.get("free_zerogpu_gradio_client"):
            raise RuntimeError("`--backend zerogpu` needs `pip install gradio_client`.")
        return "zerogpu"

    if backend == "pixal3d-colab":
        blocked = local_ai_forge.blockers("model3d", "colab")
        if blocked:
            raise RuntimeError(f"Pixal3D on Colab is not ready: {'; '.join(blocked)}")
        return backend

    ready = [b for b in ("triposr", "hunyuan3d") if st["backends"][b].get("image_to_3d_ready")]
    wanted = backend if backend != "auto" else {"fast": "triposr", "hero": "pixal3d"}.get(quality)
    blocked = st.get("pixal3d_blockers") or []
    if wanted in (None, "pixal3d") and not blocked:
        return "pixal3d"
    if wanted == "pixal3d":
        raise RuntimeError(f"Pixal3D is not ready on this PC: {'; '.join(blocked)}. `--backend pixal3d-colab` runs it on a Colab GPU.")
    if wanted is None and ready:
        hero_cues = ("boss", "hero", "titan", "dragon", "king", "queen", "legend", "mythic", "weapon", "character")
        preferred = "hunyuan3d" if any(k in (asset_name or "").lower() for k in hero_cues) else "triposr"
        return preferred if preferred in ready else ready[0]
    if wanted in ready:
        return wanted

    if wanted is None:
        raise RuntimeError(
            f"No local model is ready for image-to-3d. Best option: Pixal3D through local-ai-forge ({'; '.join(blocked)}). "
            "Without local AI: use Studio's `generate_mesh`, build it in Blender or from bricks, or import a mesh from another tool. "
            "From front/left/back views, `views-to-3d` is another local option. "
            "`--backend zerogpu` uploads the image to a public Hugging Face Space; `--mode tier1` only makes a placeholder body."
        )
    missing = wanted
    if st["backends"][missing]["ready"]:
        fix = f"The {missing} weights are not downloaded. Get them with: {_weights_command(missing)}"
    else:
        fix = f"{missing} is not installed. See `forge_cli.py setup-guide`."
    raise RuntimeError(f"{fix} Or use `--backend pixal3d` through local-ai-forge ({local_ai_forge.HOME_URL}).")


def image_to_3d(
    image_path: str,
    output_dir: str,
    asset_name: str = "GeneratedModel",
    mode: str = "auto",
    rig_type: str = "biped_r15",
    quality: str = "auto",
    backend: str = "auto",
    faces: int = 8000,
) -> Dict[str, Any]:
    """
    Turn an image into a 3D mesh with the single backend `select_3d_backend` picks.
    If that backend fails, this raises with the reason instead of trying a different one.
    """
    img = Path(image_path).resolve()
    if not img.is_file():
        raise FileNotFoundError(f"Input image not found: {img}")
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    status = check_tier2_status()
    chosen = select_3d_backend(asset_name=asset_name, quality=quality, backend=backend, mode=mode, status=status)
    ai_py = status.get("tier2_python")

    if chosen.startswith("pixal3d"):
        job = {"name": "model", "kind": "model3d", "image": str(img), "faces": faces}
        with tempfile.TemporaryDirectory() as tmp:
            res = local_ai_forge.run([job], tmp, "colab" if chosen.endswith("colab") else "pc", _ai_paths()["base"] / "gpu_slot.lock")
            glb = out_dir / f"{asset_name}.glb"
            shutil.move(str(Path(tmp) / res["files"][0]), glb)
        return {"tier_used": f"local_ai_forge:{chosen}", "mode_requested": mode, "glb_path": str(glb), "faces": faces, "licence": res["licence"]}

    if chosen == "triposr":
        repo = Path(status["backends"]["triposr"]["repo_path"])
        proc = _run_isolated_gpu_job(
            [ai_py, str(repo / "run.py"), str(img), "--output-dir", str(out_dir)],
            min_free_vram_mb=4400,
            cwd=repo,
            timeout_sec=300.0,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"triposr failed: {proc.stderr[-600:]}")
        return {
            "tier_used": "tier2_triposr",
            "mode_requested": mode,
            "output_dir": str(out_dir),
            "stdout_tail": proc.stdout[-300:],
        }

    if chosen == "hunyuan3d":
        repo = Path(status["backends"]["hunyuan3d"]["repo_path"])
        out_glb = out_dir / f"{asset_name}_hunyuan3d.glb"
        hy_code = (
            f"import os, sys; os.environ['HF_HUB_OFFLINE'] = '1'; sys.path.insert(0, {str(repo)!r}); "  # its loader would also fetch an unused 3.8 GB .ckpt
            "from PIL import Image; from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline; "
            "pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained('tencent/Hunyuan3D-2mini', subfolder='hunyuan3d-dit-v2-mini', variant='fp16'); "
            f"img = Image.open({str(img)!r}).convert('RGBA'); mesh = pipe(image=img)[0]; mesh.export({str(out_glb)!r})"
        )
        proc = _run_isolated_gpu_job([ai_py, "-c", hy_code], min_free_vram_mb=5200, cwd=repo, timeout_sec=420.0)
        if proc.returncode != 0 or not out_glb.is_file():
            raise RuntimeError(f"hunyuan3d failed: {proc.stderr[-600:]}")
        return {"tier_used": "tier2_hunyuan3d_2mini", "mode_requested": mode, "glb_path": str(out_glb)}

    if chosen == "zerogpu":
        from gradio_client import Client, handle_file

        space_id = "stabilityai/TripoSR"
        raw_res = Client(space_id).predict(handle_file(str(img)), True, 0.85, 256, api_name="/run")
        copied_files: List[str] = []
        for item in raw_res if isinstance(raw_res, (list, tuple)) else [raw_res]:
            if isinstance(item, str) and os.path.isfile(item):
                dest = out_dir / f"{asset_name}_{Path(item).name}"
                shutil.copy2(item, dest)
                copied_files.append(str(dest))
        if not copied_files:
            raise RuntimeError(f"zerogpu ({space_id}) returned no mesh file: {str(raw_res)[:300]}")
        return {"tier_used": f"zerogpu_cloud:{space_id}", "mode_requested": mode, "files": copied_files, "output_dir": str(out_dir)}

    import blender_rig_forge

    script_path = out_dir / f"tier1_{asset_name}_{rig_type}.py"
    icon_out = out_dir / f"{asset_name}_3DIcon.png"
    fbx_out = out_dir / f"{asset_name}_{rig_type}_idle.fbx"
    code = blender_rig_forge.generate_rig_and_anim_script(
        asset_name=asset_name,
        rig_type=rig_type,
        anim_preset="idle",
        export_dir=str(out_dir),
        build_proxy_mesh=True,
        render_icon_path=str(icon_out),
    )
    script_path.write_text(code, encoding="utf-8")
    b_exec = run_blender_script(script_path)
    return {
        "tier_used": "tier1_blender_proxy_rig",
        "placeholder": True,
        "mode_requested": mode,
        "blender_script": str(script_path),
        "fbx_path": str(fbx_out) if fbx_out.is_file() else None,
        "icon_png": str(icon_out) if icon_out.is_file() else None,
        "blender_executed": b_exec.get("executed", False),
        "blender_runner": b_exec.get("kind"),
        "note": (
            "Placeholder body, not a model of the image. Auto-executed headless Blender/bpy to generate rigged FBX & 3D icon."
            if b_exec.get("executed")
            else "Placeholder body, not a model of the image. Generated the Blender auto-rig + proxy script; run it via blender-mcp, or use `Roblox_Studio` MCP `generate_mesh` for a real mesh."
        ),
    }


def auto_rig_mesh(
    mesh_path: str,
    output_dir: str,
    asset_name: str = "RiggedModel",
    rig_type: str = "biped_r15",
    anim_preset: str = "idle",
    height_studs: float = 5.5,
    max_tris: int = 8000,
    mode: str = "auto",
) -> Dict[str, Any]:
    """
    Mixed Tier 1 / Tier 2 Auto-Rigging Dispatcher for ANY 3D mesh (.glb/.obj/.fbx):
      - Tier 2 Local (`UniRig`): Neural universal skeleton + vertex weight prediction (8 GB VRAM, needs spconv+UniRig).
      - Tier 1 Fallback: Generates a Blender `bpy` script that imports `mesh_path`, auto-fits a
        Roblox R15 / Quadruped / BossTitan armature from world bounds, skins w/ ARMATURE_AUTO,
        bakes 60fps animations, and exports a Roblox-scale `.fbx`.
    """
    mp = Path(mesh_path).resolve()
    if not mp.is_file():
        raise FileNotFoundError(f"Input mesh not found: {mp}")
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    status = check_tier2_status()
    unirig_ready = bool(status["backends"]["unirig"]["ready"])

    if mode == "tier2" and not unirig_ready:
        raise RuntimeError(
            "Tier 2 UniRig is not installed in `$ROBLOX_FORGE_AI_DIR/repos/UniRig` + `.venv_ai`. "
            "Run `python scripts/forge_cli.py setup-guide` or use `--mode auto` / `--mode tier1`."
        )

    if mode in ("auto", "tier2") and unirig_ready:
        ai_py = Path(status["tier2_python"])
        unirig_repo = Path(status["backends"]["unirig"]["repo_path"])
        run_py = unirig_repo / "run.py"
        out_fbx = out_dir / f"{asset_name}_unirig.fbx"
        skel_fbx = out_dir / f"{asset_name}_skeleton.fbx"
        npz_tmp = out_dir / "_unirig_tmp"
        if run_py.is_file():
            ts = time.strftime("%Y_%m_%d_%H_%M_%S")
            skel_in_dir = npz_tmp / "skel_in"
            skin_in_dir = npz_tmp / "skin_in"
            skel_npz_dir = npz_tmp / "skel_npz"
            skin_npz_dir = npz_tmp / "skin_npz"
            skel_in_dir.mkdir(parents=True, exist_ok=True)
            skin_in_dir.mkdir(parents=True, exist_ok=True)
            skel_npz_dir.mkdir(parents=True, exist_ok=True)
            skin_npz_dir.mkdir(parents=True, exist_ok=True)

            staged_mesh = skel_in_dir / f"{asset_name}{mp.suffix.lower()}"
            shutil.copy2(mp, staged_mesh)
            skel_work_fbx = skin_in_dir / f"{asset_name}_skel.fbx"
            raw_skin_fbx = npz_tmp / f"{asset_name}_skin_raw.fbx"
            merged_marker = npz_tmp / "_merged.flag"

            unirig_script = npz_tmp / "_run_unirig.py"
            unirig_script.write_text(
                "\n".join(
                    [
                        "import shutil, subprocess, sys",
                        "from pathlib import Path",
                        f"repo = Path({str(unirig_repo)!r})",
                        "py = sys.executable",
                        f"staged_mesh = {str(staged_mesh)!r}",
                        f"skel_in_dir = {str(skel_in_dir)!r}",
                        f"skin_in_dir = {str(skin_in_dir)!r}",
                        f"skel_npz_dir = {str(skel_npz_dir)!r}",
                        f"skin_npz_dir = {str(skin_npz_dir)!r}",
                        f"skel_work_fbx = Path({str(skel_work_fbx)!r})",
                        f"skel_fbx_out = Path({str(skel_fbx)!r})",
                        f"raw_skin_fbx = Path({str(raw_skin_fbx)!r})",
                        f"out_fbx = Path({str(out_fbx)!r})",
                        f"merged_marker = Path({str(merged_marker)!r})",
                        f"ts = {ts!r}",
                        "base_extract = ['--config=configs/data/quick_inference.yaml','--require_suffix=obj,fbx,FBX,dae,glb,gltf,vrm','--force_override=true','--num_runs=1','--id=0',f'--time={ts}','--faces_target_count=50000']",
                        "subprocess.run([py,'-m','src.data.extract',*base_extract,f'--input_dir={skel_in_dir}',f'--output_dir={skel_npz_dir}'], cwd=str(repo), check=True)",
                        "subprocess.run([py,'run.py','--task=configs/task/quick_inference_skeleton_articulationxl_ar_256.yaml','--seed=12345',f'--input_dir={skel_in_dir}',f'--output={skel_work_fbx}',f'--npz_dir={skel_npz_dir}'], cwd=str(repo), check=True)",
                        "shutil.copy2(skel_work_fbx, skel_fbx_out)",
                        "subprocess.run([py,'-m','src.data.extract',*base_extract,f'--input_dir={skin_in_dir}',f'--output_dir={skin_npz_dir}'], cwd=str(repo), check=True)",
                        "subprocess.run([py,'run.py','--task=configs/task/quick_inference_unirig_skin.yaml','--seed=12345',f'--input_dir={skin_in_dir}',f'--output={raw_skin_fbx}',f'--npz_dir={skin_npz_dir}','--data_name=raw_data.npz'], cwd=str(repo), check=True)",
                        "if not raw_skin_fbx.is_file():",
                        "    raise RuntimeError('UniRig skinning produced no FBX output (model may have <4 predicted bones; use --mode auto for Tier 1 fallback).')",
                        "merge_proc = subprocess.run([py,'-m','src.inference.merge','--require_suffix=obj,fbx,FBX,dae,glb,gltf,vrm','--num_runs=1','--id=0',f'--source={raw_skin_fbx}',f'--target={staged_mesh}',f'--output={out_fbx}'], cwd=str(repo))",
                        "if merge_proc.returncode == 0 and out_fbx.is_file() and out_fbx.stat().st_size > 1024:",
                        "    merged_marker.write_text('ok', encoding='utf-8')",
                        "else:",
                        "    shutil.copy2(raw_skin_fbx, out_fbx)",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            try:
                proc = _run_isolated_gpu_job(
                    [str(ai_py), str(unirig_script)],
                    min_free_vram_mb=5200,
                    cwd=unirig_repo,
                    timeout_sec=420.0,
                )
                if proc.returncode == 0 and out_fbx.is_file():
                    textures_preserved = merged_marker.is_file()
                    images = _extract_glb_images(mp, out_dir) if mp.suffix.lower() == ".glb" else []
                    shutil.rmtree(npz_tmp, ignore_errors=True)
                    return {
                        "tier_used": "tier2_unirig",
                        "mode_requested": mode,
                        "skeleton_fbx": str(skel_fbx) if skel_fbx.is_file() else None,
                        "rigged_fbx": str(out_fbx),
                        "textures_preserved": textures_preserved,
                        "texture_files": images,
                        "texture_note": "UniRig's FBX can keep the material but lose the image path; rig-chains relinks "
                                        "it (or pass --texture), check the render before upload",
                    }
                if mode == "tier2":
                    raise RuntimeError(f"UniRig execution failed:\n{proc.stdout[-400:]}\n{proc.stderr[-800:]}")
            except Exception as exc:
                if mode == "tier2":
                    raise RuntimeError(f"UniRig execution failed: {exc}")

    # Tier 1 Universal Blender Auto-Fitter + Armature Auto Skinning + 60fps FBX Export
    import blender_rig_forge

    script_path = out_dir / f"rig_{asset_name}_{rig_type}_{anim_preset}.py"
    icon_out = out_dir / f"{asset_name}_3DIcon.png"
    expected_fbx = out_dir / f"{asset_name}_{rig_type}_{anim_preset}.fbx"
    code = blender_rig_forge.generate_rig_and_anim_script(
        asset_name=asset_name,
        rig_type=rig_type,
        anim_preset=anim_preset,
        export_dir=str(out_dir),
        build_proxy_mesh=False,
        render_icon_path=str(icon_out),
        height_studs=height_studs,
        input_mesh_path=str(mp),
        max_tris=max_tris,
    )
    script_path.write_text(code, encoding="utf-8")
    b_exec = run_blender_script(script_path)
    return {
        "tier_used": "tier1_blender_auto_fitter",
        "mode_requested": mode,
        "input_mesh": str(mp),
        "blender_script": str(script_path),
        "rigged_fbx": str(expected_fbx) if expected_fbx.is_file() else None,
        "expected_fbx": str(expected_fbx),
        "icon_png": str(icon_out) if icon_out.is_file() else None,
        "blender_executed": b_exec.get("executed", False),
        "blender_runner": b_exec.get("kind"),
        "note": (
            "Auto-executed headless Blender/bpy to decimate, rig, skin, animate, and export Roblox-scale FBX."
            if b_exec.get("executed")
            else "Execute `blender_script` via `blender-mcp` (`execute_blender_code`) to auto-rig, skin, animate, and export Roblox-scale FBX."
        ),
    }


def _infer_motion_preset(prompt: str) -> str:
    p = (prompt or "").lower()
    if any(k in p for k in ("slam", "smash", "club", "smash ground", "stomp", "attack")):
        return "AttackSlam"
    if any(k in p for k in ("throw", "pitch", "toss", "launch")):
        return "ThrowPitch"
    if any(k in p for k in ("windup", "aim", "charge", "hold")):
        return "ThrowWindup"
    if any(k in p for k in ("carry", "lift")):
        return "CarryHold"
    return "VictoryBounce"


def text_to_motion(
    prompt: str,
    output_path: str,
    anim_name: str = "CustomMotion",
    motion_length_sec: float = 2.0,
    custom_spec_json: Optional[str] = None,
    mode: str = "auto",
) -> Dict[str, Any]:
    """
    Mixed Tier 1 / Tier 2 Text-to-Motion Animation Generator:
      - Tier 2 Local (`MoMask`): Generates 3D human motion `.bvh` from text (<8 GB VRAM).
      - Tier 1 Fallback / AI Pose Compiler: Compiles explicit LLM-authored multi-joint keyframe JSON
        (or prompt-matched R15 preset) straight into a valid `.rbxmx` XML `KeyframeSequence`
        ready for Open Cloud `Animation` upload OR `KeyframeSequenceProvider` preview!
    """
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    status = check_tier2_status()
    momask_ready = bool(status["backends"]["momask"]["ready"])

    if mode == "tier2" and not momask_ready:
        raise RuntimeError(
            "Tier 2 MoMask is not installed in `$ROBLOX_FORGE_AI_DIR/repos/momask-codes` + `.venv_ai`. "
            "Run `python scripts/forge_cli.py setup-guide` or use `--mode auto` / `--mode tier1`."
        )

    if mode in ("auto", "tier2") and momask_ready:
        ai_py = Path(status["tier2_python"])
        momask_repo = Path(status["backends"]["momask"]["repo_path"])
        gen_py = momask_repo / "gen_t2m.py"
        if gen_py.is_file():
            frames = max(20, min(196, int(motion_length_sec * 20)))
            ext_tag = f"{anim_name}_{int(time.time())}"
            gen_argv = [
                str(gen_py),
                "--gpu_id",
                "0",
                "--name",
                "t2m_nlayer8_nhead6_ld384_ff1024_cdp0.1_rvq6ns",
                "--use_res_model",
                "--text_prompt",
                prompt,
                "--motion_length",
                str(frames),
                "--repeat_times",
                "1",
                "--ext",
                ext_tag,
            ]
            # NumPy >= 1.24 removed `numpy.core.umath_tests` + `np.float`/`np.int` aliases;
            # Matplotlib >= 3.9 breaks `ax.lines = []` inside MoMask's preview plot helper (not needed for BVH export).
            momask_shim = (
                "import sys, types, runpy, numpy as np; "
                "np.float = float; np.int = int; np.bool = bool; np.complex = complex; np.object = object; np.str = str; "
                "m = types.ModuleType('numpy.core.umath_tests'); "
                "m.matrix_multiply = np.matmul; "
                "sys.modules['numpy.core.umath_tests'] = m; "
                "import utils.plot_script as ups; "
                "ups.plot_3d_motion = lambda *a, **k: None; "
                f"sys.argv = {gen_argv!r}; "
                f"runpy.run_path({str(gen_py)!r}, run_name='__main__')"
            )
            cmd = [str(ai_py), "-c", momask_shim]
            proc = _run_isolated_gpu_job(cmd, min_free_vram_mb=3200, cwd=momask_repo, timeout_sec=300.0)
            if proc.returncode == 0:
                anim_gen_dir = momask_repo / "generation" / ext_tag / "animations" / "0"
                ik_bvhs = sorted(anim_gen_dir.glob("*_ik.bvh")) if anim_gen_dir.is_dir() else []
                any_bvhs = ik_bvhs or (sorted(anim_gen_dir.glob("*.bvh")) if anim_gen_dir.is_dir() else [])
                bvh_dest = out.with_suffix(".bvh")
                retarget_script = out.with_name(f"retarget_{anim_name}_to_r15.py")
                out_fbx = out.with_name(f"{anim_name}_R15.fbx")
                if any_bvhs:
                    shutil.copy2(any_bvhs[0], bvh_dest)
                    import blender_rig_forge

                    retarget_code = blender_rig_forge.generate_bvh_to_r15_retarget_script(
                        bvh_path=str(bvh_dest),
                        export_fbx=str(out_fbx),
                        asset_name=anim_name,
                    )
                    retarget_script.write_text(retarget_code, encoding="utf-8")
                    b_exec = run_blender_script(retarget_script)
                else:
                    b_exec = {"executed": False}
                shutil.rmtree(momask_repo / "generation" / ext_tag, ignore_errors=True)
                return {
                    "tier_used": "tier2_momask",
                    "mode_requested": mode,
                    "prompt": prompt,
                    "bvh_path": str(bvh_dest) if any_bvhs else None,
                    "blender_retarget_script": str(retarget_script) if any_bvhs else None,
                    "r15_fbx": str(out_fbx) if out_fbx.is_file() else None,
                    "expected_r15_fbx": str(out_fbx) if any_bvhs else None,
                    "blender_executed": b_exec.get("executed", False),
                    "blender_runner": b_exec.get("kind"),
                    "stdout_tail": proc.stdout[-400:],
                    "note": (
                        "Generated `.bvh` and auto-baked Roblox R15 `.fbx` cleanly via headless Blender/bpy."
                        if b_exec.get("executed") and out_fbx.is_file()
                        else "Execute `blender_retarget_script` via `blender-mcp` (`execute_blender_code`) to bake `.bvh` cleanly into Roblox R15 `.fbx`."
                    ),
                }
            if mode == "tier2":
                raise RuntimeError(f"MoMask execution failed: {proc.stderr[-400:]}")

    # Tier 1: Compile custom multi-joint JSON spec OR closest preset into .rbxmx XML KeyframeSequence
    import luau_keyframe_forge

    if custom_spec_json:
        spec = json.loads(custom_spec_json)
        xml_text = luau_keyframe_forge.spec_to_rbxmx_xml(anim_name, spec)
        out.write_text(xml_text, encoding="utf-8")
        return {
            "tier_used": "tier1_custom_keyframe_compiler",
            "mode_requested": mode,
            "prompt": prompt,
            "rbxmx_path": str(out),
            "bytes": len(xml_text),
        }

    preset = _infer_motion_preset(prompt)
    res = luau_keyframe_forge.export_preset_to_rbxmx(preset, str(out))
    res.update({
        "tier_used": "tier1_preset_rbxmx",
        "mode_requested": mode,
        "prompt": prompt,
        "note": "To author bespoke non-preset animations in Tier 1, pass `custom_spec_json` with keyframe poses.",
    })
    return res


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Mixed Tier 1 / Tier 2 AI Bridge Status & Setup")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="Inspect Tier 1 + Tier 2 local AI readiness")
    sub.add_parser("setup-guide", help="Print recommended local AI install commands for an 8 GB GPU")

    args = ap.parse_args()
    if args.cmd == "status":
        print(json.dumps(check_tier2_status(), indent=2))
    elif args.cmd == "setup-guide":
        print(json.dumps(generate_setup_commands(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
