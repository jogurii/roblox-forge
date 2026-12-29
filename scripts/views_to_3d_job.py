"""GPU child for views-to-3d: Hunyuan3D-2mv shape from front/left/back views. Run with the Tier-2 venv python."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage


def cut_out(path: Path, tol: float) -> Image.Image:
    """Alpha from the plain sheet background: only background-coloured pixels connected to the border are removed,
    so white or grey areas inside the subject stay."""
    rgb = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bg = np.median(border, axis=0)
    near = np.abs(rgb - bg).max(axis=2) < tol
    lab, _ = ndimage.label(near)
    edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    background = np.isin(lab, edge[edge > 0])
    subject = ndimage.binary_opening(~background, iterations=1)
    subject = ndimage.binary_fill_holes(subject)
    alpha = (subject * 255).astype(np.uint8)
    out = np.dstack([rgb.astype(np.uint8), alpha])
    return Image.fromarray(out, "RGBA")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("repo")
    p.add_argument("out_glb")
    p.add_argument("--front", required=True)
    p.add_argument("--left")
    p.add_argument("--back")
    p.add_argument("--right")
    p.add_argument("--tol", type=float, default=14.0)
    p.add_argument("--steps", type=int, default=50)
    p.add_argument("--octree", type=int, default=256)
    p.add_argument("--seed", type=int, default=12345)
    a = p.parse_args()

    sys.path.insert(0, a.repo)
    import torch
    from huggingface_hub import snapshot_download
    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline

    out = Path(a.out_glb)
    images = {}
    for key in ("front", "left", "back", "right"):
        f = getattr(a, key)
        if f:
            images[key] = cut_out(Path(f), a.tol)
            images[key].save(out.with_name(f"{out.stem}_input_{key}.png"))
    # Its own loader fetches the whole folder, which holds the same 4.9 GB weights twice.
    sub = "hunyuan3d-dit-v2-mv"
    weights = snapshot_download("tencent/Hunyuan3D-2mv", allow_patterns=[f"{sub}/config.yaml", f"{sub}/model.fp16.safetensors"])
    pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(weights, subfolder=sub, variant="fp16")
    mesh = pipe(image=images, num_inference_steps=a.steps, octree_resolution=a.octree, num_chunks=8000,
                generator=torch.manual_seed(a.seed), output_type="trimesh")[0]
    mesh.export(str(out))
    print("VIEWS_TO_3D_JSON " + json.dumps({"glb": str(out), "views": list(images), "faces": int(len(mesh.faces))}))


if __name__ == "__main__":
    main()
