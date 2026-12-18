# RobloxForge — Universal Viral Roblox Game Builder & Asset Pipeline

A zero-credit AI agent skill and CLI (plus an optional MCP server) for designing, building, polishing, and shipping Roblox experiences across **Desktop, Mobile, and Console**.

Supports a **Mixed Tier 1 + Tier 2 architecture**:
- **Tier 1 (Zero AI Downloads / Zero GPU Required):** Works everywhere out of the box — transparent UI icons (`forge_cli.py icon`), `1920×1080` thumbnails, `ParticleEmitter` flipbooks, procedural SFX + `ffmpeg` (`.ogg`/`.mp3`/`.wav`), Blender auto-rigging & polygon decimation (`<= 8,000` tris), `.rbxmx` & zero-upload `KeyframeSequence`s, free Open Cloud uploads (`Decal`, `Model`, `Audio`, `Animation`), optional HuggingFace ZeroGPU (`gradio_client`), and live Studio Playtest bots.
- **Tier 2 (Optional Free Local AI, see [Credits](#credits-and-third-party-licenses) for model licenses):** Automatically activates when installed under `ROBLOX_FORGE_AI_DIR` (keeps large weights off your OS/OneDrive drive!), guarded by a cross-process GPU VRAM lock:
  - **`TripoSR`** (`fast` 3D mesh) & **`Hunyuan3D-2mini`** (`hero` 3D mesh)
  - **`UniRig`** (universal neural rigging + skin weights + automatic `src.inference.merge` texture preservation)
  - **`MoMask`** (`text-to-motion` `.bvh` -> auto-baked Roblox R15 `.fbx` via headless `bpy` / `blender`)
  - **`Stable Audio Open 1.0`** (text-to-SFX, opt-in with `--mode tier2`; Stability AI Community Licence)
  - **`ACE-Step 1.5`** (instrumental music, `music`) and **`Chatterbox`** (NPC voice lines, `voice-lines`), both MIT
  - Sound workflow tools: `sfx-batch`, `sfx-board`, `sfx-layer`, `sfx-loop`, `sfx-library`, `sfx-reference`, `voice-babble`, `voice-toonify`

### What Apps Do You Need Open?
- **Roblox Studio:** **Yes** — open your target place with Studio MCP enabled so the AI can build maps, write scripts, run `PlaytestBot`, and capture screenshots. *(Offline icon, 3D mesh, audio, and Open Cloud uploads work without Studio open.)*
- **Blender:** **No need** — rigging, polygon decimation (`<= 8,000` tris), transparent 3D icon renders, and `MoMask` `.bvh -> R15 .fbx` baking execute automatically headless via `bpy` (inside `ROBLOX_FORGE_AI_DIR\.venv_ai`) or `blender --background` (`blender-mcp` is purely optional if you want live viewport tweaks).

---

## What's Inside

- `SKILL.md` — 6-phase build plan; forge owns assets, Forge modules and the plan, domain skills own the rest
- `references/`
  - [cli_commands.md](references/cli_commands.md) — All 26 CLI commands with arguments
  - [asset_sourcing.md](references/asset_sourcing.md) — Reuse → Studio generation → local AI → code
  - [styles/](references/styles/) — Per-project style profiles (`bright-simulator-hud.md`)
  - [viral_blueprint.md](references/viral_blueprint.md) — Core retention loops, onboarding chevrons, spring timings, & cross-platform targets
  - [icon_and_thumbnail_specs.md](references/icon_and_thumbnail_specs.md) — `512×512` Store Icons, `1920×1080` Thumbnails, & HUD icon proportions
  - [map_building.md](references/map_building.md) — Concept greybox, sightlines, grid/pivot snapping, Z-fighting fixes, & prop variants
  - [production_systems.md](references/production_systems.md) — DataStore/ProfileStore session locks, offline progress, anti-exploit, monetization, `AnalyticsService`, Audio API buses, & 3D poly budgets
  - [reference_driven_workflow.md](references/reference_driven_workflow.md) — Extracting style & motion specs from user screenshots/videos (with Kinearc)
  - [skill_orchestration.md](references/skill_orchestration.md) — Which domain skill, Studio `rbx-*` skill or tool owns each step
  - [tier2_local_ai_guide.md](references/tier2_local_ai_guide.md) — Off-C:-drive `ROBLOX_FORGE_AI_DIR` setup, VRAM safety lock, & hardware guide
  - [vfx_auras_and_abilities.md](references/vfx_auras_and_abilities.md) — 4-layer Auras, Egg/Pet Mutations, Superpower Abilities, & 3D VFX meshes
- `scripts/` — `forge_cli.py`, `roblox_forge_mcp.py`, `ai_local_bridge.py`, `icon_forge.py`, `ui_forge.py`, `vfx_forge.py`, `compat_forge.py`, `sfx_forge.py`, `blender_rig_forge.py`, `luau_keyframe_forge.py`, `open_cloud_uploader.py`
- `requirements.txt`, `.env.example`, `.gitignore`, `LICENSE`

---

## Quick Start

1. **Install lightweight Tier 1 dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
   *(Install `ffmpeg` on `PATH` for `.ogg`/`.mp3` encoding.)*
2. **Configure free Roblox Open Cloud uploads globally (`~/.roblox_forge/.env`):**
   ```env
   ROBLOX_OPEN_CLOUD_API_KEY=<your_key>
   ROBLOX_USER_ID=<your_numeric_user_id>
   # Optional: keep Tier 2 AI models off your C: / OneDrive drive
   # ROBLOX_FORGE_AI_DIR=/path/to/RobloxForge_AI
   ```
3. **Install into your AI tool:** clone or copy this folder into your agent's skills folder, for example `~/.claude/skills/roblox-forge`, `~/.kiro/skills/roblox-forge`, `~/.gemini/config/skills/roblox-forge` or `~/.agents/skills/roblox-forge`. A symlink works too if you want one copy shared by several tools.
4. **MCP server (optional, off by default):** it keeps a ~1.6 GB Python process alive in every AI session, so the skill runs `forge_cli.py` on demand instead. To turn it on anyway, add this to your MCP client's config:
   ```json
   {
     "mcpServers": {
       "roblox-forge": {
         "command": "python",
         "args": ["/path/to/roblox-forge/scripts/roblox_forge_mcp.py"]
       }
     }
   }
   ```
5. **Verify environment (`Tier 1 + Tier 2`):**
   ```bash
   python scripts/forge_cli.py doctor
   ```
   Use plain `python`, not `python -I`: isolated mode hides user site-packages and the CLI fails with `No module named 'cv2'`.

## Credits and third-party licenses

RobloxForge's own code is MIT. It bundles no third-party code or model weights: Tier 2 downloads them only when you ask, and each keeps its own license. Check a model's license before shipping its output in a game.

| Tool | Used for | License |
|---|---|---|
| [TripoSR](https://github.com/VAST-AI-Research/TripoSR) (VAST AI, Stability AI) | fast image-to-3D, local or via the `stabilityai/TripoSR` Hugging Face Space | MIT |
| [Hunyuan3D-2 / 2mini](https://github.com/Tencent-Hunyuan/Hunyuan3D-2) (Tencent) | hero image-to-3D | Tencent Hunyuan 3D 2.0 Community License: not valid in the EU, UK or South Korea; large products need a separate Tencent license; see its LICENSE |
| [UniRig](https://github.com/VAST-AI-Research/UniRig) (VAST AI) | auto-rigging and skin weights | MIT |
| [MoMask](https://github.com/EricGuo5513/momask-codes) (Guo et al., CVPR 2024) | text-to-motion | code MIT; checkpoints trained on HumanML3D / AMASS (research terms) |
| [Stable Audio Open 1.0](https://huggingface.co/stabilityai/stable-audio-open-1.0) (Stability AI) | text-to-SFX, opt-in with `--mode tier2` | **Stability AI Community Licence: commercial use OK under USD 1M yearly revenue**; gated download |
| [ACE-Step 1.5](https://github.com/ACE-Step/ACE-Step-1.5) | instrumental music (`music`), own venv | MIT |
| [Chatterbox](https://github.com/resemble-ai/chatterbox) (Resemble AI) | NPC voice lines (`voice-lines`), own venv; outputs carry an inaudible Perth watermark | MIT |
| [rembg](https://github.com/danielgatis/rembg) | optional background removal | MIT (default u2net model Apache-2.0) |
| [Blender](https://www.blender.org) (`bpy`), [FFmpeg](https://ffmpeg.org) | rigging, renders, audio encoding | GPL / LGPL-GPL, run as separate programs |
| OpenCV, NumPy, SciPy, Pillow, requests, gradio_client, mcp, PyTorch | Tier 1 and Tier 2 runtime | Apache-2.0 / BSD / MIT-CMU / MIT |
| [Roblox Open Cloud](https://create.roblox.com/docs/cloud) | asset uploads | Roblox Terms of Use |

RobloxForge is not affiliated with or endorsed by Roblox Corporation. "Roblox" is a trademark of Roblox Corporation.

## License

MIT — see [LICENSE](LICENSE).
