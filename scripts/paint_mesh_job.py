"""GPU child for paint-mesh: Hunyuan3D-2 Paint (turbo) textures an existing mesh from one reference image.

Runs inside the AI venv. Works on 8 GB cards: both diffusion models are offloaded to the CPU between steps,
the UNet loads from the fp16 safetensors (the repo's loader wants the 7 GB fp32 .bin), and the compiled CUDA
rasterizer is replaced by the PyTorch one in hy3d_raster_shim, so no CUDA toolkit is needed.

python paint_mesh_job.py <hunyuan3d-2 repo> <mesh.glb> <image.png> <out_dir> <name> [--palette "#hex,..."]
Prints PAINT_MESH_JSON {...}.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def snap_texture(img, hexes, out_size):
    """Shading-aware snap of every texel to the palette, then average down so edges stay smooth."""
    import numpy as np
    from PIL import Image

    pal = np.array([[int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)] for h in hexes])

    def lin(c):
        c = np.clip(c, 0, 1)
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    a = np.asarray(img.convert("RGB")).astype(np.float64) / 255
    # painted textures come out washed toward grey: stretch saturation so the strongest colours reach the
    # palette's, otherwise a faded crimson reads as the darker red
    flat_px = a.reshape(-1, 3)
    mx, mn = flat_px.max(1), flat_px.min(1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    pmx, pmn = pal.max(1), pal.min(1)
    coloured = sat > 0.15
    gain = 1.0
    if coloured.sum() > 100:
        gain = max(1.0, float(((pmx - pmn) / np.maximum(pmx, 1e-6)).max() / np.percentile(sat[coloured], 98)))
    grey = mx[:, None]
    flat_px = np.clip(grey - (grey - flat_px) * gain, 0, 1)
    # and brightness: baked shading darkens coloured areas, so their brightest reach the brightest saturated
    # palette colour (a darker palette red still wins where the painted red really is darker)
    psat = (pmx - pmn) / np.maximum(pmx, 1e-6)
    vgain = 1.0
    if coloured.sum() > 100 and (psat > 0.3).any():
        vgain = max(1.0, float(pmx[psat > 0.3].max() / max(np.percentile(mx[coloured], 95), 1e-6)))
        flat_px[coloured] = np.clip(flat_px[coloured] * vgain, 0, 1)
    a = flat_px.reshape(a.shape)
    x, pl = lin(a.reshape(-1, 3)), lin(pal)
    cost = np.empty((len(x), len(pl)))
    for j, pc in enumerate(pl):
        s = np.clip(x @ pc / max(pc @ pc, 1e-9), 0.2, 1.1)
        cost[:, j] = np.linalg.norm(x - s[:, None] * pc, axis=1) + 0.15 * np.clip(1 - s, 0, None)
    lab = cost.argmin(1)
    flat = (pal[lab] * 255).reshape(a.shape).astype(np.uint8)
    share = {h: round(float((lab == j).mean()), 3) for j, h in enumerate(hexes)}
    share["saturation_gain"] = round(gain, 2)
    share["brightness_gain"] = round(vgain, 2)
    return Image.fromarray(flat).resize((out_size, out_size), Image.LANCZOS), share


def save_with_texture(mesh, image, glb):
    """Writing into the loaded material leaves trimesh's cached texture in the GLB; build a fresh one."""
    import trimesh
    mat = trimesh.visual.material.PBRMaterial(baseColorTexture=image, metallicFactor=0.0, roughnessFactor=1.0)
    out = mesh.copy()
    out.visual = trimesh.visual.TextureVisuals(uv=mesh.visual.uv, material=mat)
    out.export(str(glb))


def main():
    argv = sys.argv[1:]
    repo, mesh_p, image_p, out_dir, name = (Path(argv[0]), Path(argv[1]), Path(argv[2]), Path(argv[3]), argv[4])
    hexes = argv[argv.index("--palette") + 1].split(",") if "--palette" in argv else None
    out_size = int(argv[argv.index("--texture-size") + 1]) if "--texture-size" in argv else 1024
    sys.path[:0] = [str(repo), str(repo / "hy3dgen" / "texgen" / "custom_rasterizer"), str(HERE / "hy3d_raster_shim")]
    out_dir.mkdir(parents=True, exist_ok=True)

    import torch
    import trimesh
    from PIL import Image
    from safetensors.torch import load_file
    from hy3dgen.texgen import Hunyuan3DPaintPipeline

    # the UNet loader (the model folder's own unet/modules.py) torch.loads the 7 GB fp32 .bin; the fp16
    # safetensors beside it holds the same weights, so read that when the .bin was not downloaded
    torch_load = torch.load

    def load_bin_or_safetensors(f, *a, **kw):
        if isinstance(f, (str, Path)) and str(f).endswith("diffusion_pytorch_model.bin") and not Path(f).is_file():
            st = Path(f).with_suffix(".safetensors")
            if st.is_file():
                # it also carries IP-adapter layers this UNet code does not define; every weight it needs is there
                return {k: v for k, v in load_file(str(st)).items()
                        if "image_proj_model" not in k and "_ip." not in k}
        return torch_load(f, *a, **kw)

    torch.load = load_bin_or_safetensors

    # the paint pipeline is the repo's own hunyuanpaint/pipeline.py on disk; newer diffusers ask for this flag
    import diffusers
    plain = diffusers.DiffusionPipeline.from_pretrained.__func__

    def with_local_code(cls, *a, **kw):
        if "custom_pipeline" in kw and Path(str(kw["custom_pipeline"])).is_dir():
            kw.setdefault("trust_remote_code", True)
        return plain(cls, *a, **kw)

    diffusers.DiffusionPipeline.from_pretrained = classmethod(with_local_code)

    t0 = time.time()
    from huggingface_hub import snapshot_download
    local = snapshot_download("tencent/Hunyuan3D-2", local_files_only=True,
                              allow_patterns=["hunyuan3d-delight-v2-0/*", "hunyuan3d-paint-v2-0-turbo/*"])
    # a local folder keeps from_pretrained from fetching the 7 GB fp32 UNet the safetensors already covers
    pipe = Hunyuan3DPaintPipeline.from_pretrained(local)
    # accelerate's enable_model_cpu_offload needs a newer torch than this venv has: park each model on the CPU
    # and bring it to the GPU only for its own step, so the two never share 8 GB
    class OnGPU:
        def __init__(self, model):
            self.model = model

        def __call__(self, *a, **kw):
            self.model.pipeline.to("cuda")
            try:
                return self.model(*a, **kw)
            finally:
                self.model.pipeline.to("cpu")
                torch.cuda.empty_cache()

        def __getattr__(self, k):
            return getattr(self.model, k)

    for key in ("delight_model", "multiview_model"):
        pipe.models[key].pipeline.to("cpu")
        pipe.models[key] = OnGPU(pipe.models[key])
    torch.cuda.empty_cache()
    mesh = trimesh.load(str(mesh_p), force="mesh")
    image = Image.open(image_p)
    if image.mode != "RGBA" or image.getextrema()[3][0] == 255:
        from views_to_3d_job import cut_out
        image = cut_out(image_p, 14.0)
    textured = pipe(mesh, image=image)
    raw_glb = out_dir / f"{name}_aipaint.glb"
    textured.export(str(raw_glb))
    tex = textured.visual.material.baseColorTexture if hasattr(textured.visual.material, "baseColorTexture") \
        else textured.visual.material.image
    raw_png = out_dir / f"{name}_aipaint_texture.png"
    tex.save(raw_png)
    report = {"raw_glb": str(raw_glb), "raw_texture": str(raw_png), "seconds": round(time.time() - t0),
              "peak_vram_mb": round(torch.cuda.max_memory_allocated() / 2 ** 20)}
    if hexes:
        flat, share = snap_texture(tex, hexes, out_size)
        flat_png = out_dir / f"{name}_texture.png"
        flat.save(flat_png)
        glb = out_dir / f"{name}.glb"
        save_with_texture(textured, flat, glb)
        report.update({"glb": str(glb), "texture_png": str(flat_png), "palette_share": share})
    print("PAINT_MESH_JSON " + json.dumps(report))


if __name__ == "__main__":
    main()
