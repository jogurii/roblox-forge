# Tier 2 Local AI Guide (Free Local Models + Off-C:-Drive Setup)

Tier 2 models are free to download and **100% optional**: **Tier 1** works everywhere with zero AI model downloads.
They are not all open source, and some limit commercial use. Check before shipping their output in a game:
- **Sound effects, music and Pixal3D (`image-to-3d`)** come from the optional [local-ai-forge](https://github.com/jogurii/local-ai-forge) skill, installed next to this one. It picks the model for the GPU, runs it on this PC or on Google Colab, and lists each model's licence. `sfx --mode auto` never uses it; pass `--mode tier2` or `--mode colab`.
- **Chatterbox** (Resemble AI, `chatterbox-tts`): MIT licence, commercial OK; runs in its own venv `<AI dir>/.venv_tts`
  (Python 3.11). Its Perth watermarker needs `pkg_resources`: install `setuptools<81` into that venv if loading fails
  with `'NoneType' object is not callable`. Used by `voice-lines`.
- **Hunyuan3D-2 / 2mini**: Tencent Hunyuan 3D 2.0 Community License. Not valid in the EU, UK or South Korea; large products need a separate Tencent license; acceptable-use policy applies.
- **MoMask**: code MIT; pretrained checkpoints are trained on HumanML3D (built from AMASS, research terms).
- **TripoSR**, **UniRig**: MIT.

---

## Offloading Storage Off Your System (`C:`) Drive

AI models + CUDA PyTorch + HuggingFace checkpoints typically need **12–25 GB total**. If your `C:` drive is tight (or your workspace lives inside OneDrive), store everything on a secondary drive by setting `ROBLOX_FORGE_AI_DIR` in your `~/.roblox_forge/.env` (or environment variable):

```env
ROBLOX_FORGE_AI_DIR=D:\RobloxForge_AI
```

`ai_local_bridge.py` automatically places `.venv_ai/`, `repos/`, `HF_HOME`, `TORCH_HOME`, `UV_CACHE_DIR`, and `PIP_CACHE_DIR` inside `ROBLOX_FORGE_AI_DIR` — keeping **0 GB** of model weights or Python caches on `C:` or inside OneDrive!

---

## Safe Multi-Model GPU Scheduling (8 GB VRAM)

You **do not** keep multiple AI models loaded in VRAM at once. Every Tier 2 step runs with:
1. **Cross-Process GPU Lock (`gpu_slot.lock`):** Strictly serializes Tier 2 GPU jobs so two 6–8 GB models can never run concurrently.
2. **Pre-Flight Free-VRAM Check (`nvidia-smi`):** Checks actual free VRAM before spawning a model. If Roblox Studio + Blender leave too little free VRAM, the job is refused. `rig-mesh` and `text-to-motion` in `--mode auto` then use Tier 1; `image-to-3d` stops with the reason. The check happens once, before loading, so closing other GPU apps still matters.
3. **Ephemeral Child Process & Tree Reap:** Each GPU model launches in `.venv_ai` and **terminates cleanly right when finished**, returning 100% of VRAM (`~6–8 GB`) before the next step (e.g., Mesh → Auto-Rig → Motion → SFX).
4. **Cloud only when asked:** `image-to-3d --backend zerogpu` uploads the image to a public Hugging Face Space through `gradio_client`. No other mode sends an image anywhere.

Run anytime to inspect paths and generate ready-to-paste install commands:
```powershell
python <skill-dir>/scripts/forge_cli.py tier2-status
python <skill-dir>/scripts/forge_cli.py setup-guide
```

---

## Estimated Disk Space Breakdown (Tier 2 Components)

| Component | Est. Disk Usage | Fits 8 GB VRAM GPU (e.g. RTX 3060 Ti)? | Notes |
| :--- | :--- | :--- | :--- |
| **Isolated CUDA venv (`uv` Python 3.11 + PyTorch cu124)** | **~4.5 – 6.0 GB** | Shared by all models below | Zero conflict with system Python |
| **`TripoSR`** (`VAST-AI-Research/TripoSR`) | **~2.0 – 3.0 GB** | **Yes (~6 GB VRAM, 1–2s/mesh)** | Best fast Image-to-3D starter |
| **`MoMask`** (`EricGuo5513/momask-codes`) | **~2.5 – 4.0 GB** | **Yes (4–6 GB VRAM or CPU)** | Best local text-to-human-motion (`.bvh` → R15 FBX) |
| **`Hunyuan3D-2`** *(Optional)* | **~8 – 12 GB** | Low-VRAM / `2mini` only (8 GB tight) | Higher detail 3D + PBR textures |
| **`UniRig`** *(Optional)* | **~4 – 6 GB** | **8 GB minimum** (strict `spconv-cu121`) | Only needed for organic non-standard AI creatures |

- **Starter set (`PyTorch CUDA` + `TripoSR` + `MoMask`):** **~9 – 13 GB total** (recommend **25 GB+ free** headroom for downloads/unpacking).
- **Full Stack (+ `Hunyuan3D-2` + `UniRig`):** **~21 – 31 GB total**.

---

## Which Model to Use & Why

1. **Image → 3D Mesh:** optional. Studio `generate_mesh`, Blender and brick builds need no local model. With one, **`TripoSR`** is the light choice (MIT, about 6 GB VRAM) and **`Hunyuan3D-2mini`** gives more detail; check its licence limits above. With front, left and back drawings, `views-to-3d` (Hunyuan3D-2mv) follows the design better than a single image. `tier2-status` shows `image_to_3d_ready` only when the weights are on disk.
2. **Auto-Rigging:** Use **Tier 1 Blender Auto-Fitter (`forge_auto_rig`)** for biped R15, quadruped beasts, and gladiator bosses — it executes headless automatically (0 GB VRAM) via `blender --background` or `.venv_ai` `bpy`, decimates to `<= 8,000` tris, renders icons, and exports FBX. Use **`UniRig`** for irregular organic silhouettes; `ai_local_bridge.py` automatically runs `src.inference.merge` after skinning so PBR textures are preserved when present.
3. **Motion:** Use **`MoMask`** for custom humanoid text-to-motion — it generates `.bvh` and automatically bakes a Roblox R15 `.fbx` headless via `bpy` / `blender` without requiring Blender GUI open. For stylized creatures or non-humanoids, use **Tier 1 `Motor6D` loops** or explicit **`custom_spec_json` keyframes** (`text-to-motion`).
4. **Audio:** Use **Tier 1 `sfx_forge`** for instant UI clicks, coins, powerups, and lasers (`0.05s`, 0 VRAM), and **`local-ai-forge`** (`--mode tier2` or `colab`, `sfx-batch` for many sounds with one model load) for raw layers and takes the owner auditions; build polished cartoon SFX by layering (see `audio_workflow.md`).
