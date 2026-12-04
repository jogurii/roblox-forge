#!/usr/bin/env python3
"""
open_cloud_uploader.py — Free Roblox Open Cloud Assets API v1 Uploader + SHA-256 Asset Registry.
Part of RobloxForge (local zero-credit toolkit).

Uploads Images (Decal/PNG), 3D Models (FBX/GLB), and Audio directly to your Roblox account
using your own free Roblox Open Cloud API key (zero third-party credits).

Configuration (put in `~/.roblox_forge/.env`, a project `.env`, or environment variables):
    ROBLOX_OPEN_CLOUD_API_KEY=<your_api_key_with_assets_read_write>
    ROBLOX_USER_ID=<your_numeric_user_id>
    # Optional if uploading to a Group instead of User:
    # ROBLOX_GROUP_ID=<your_numeric_group_id>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, Optional

import requests

FORGE_DIR = Path(__file__).resolve().parent
GLOBAL_CONFIG_DIR = Path.home() / ".roblox_forge"
REGISTRY_PATH = Path(os.environ.get("ROBLOX_FORGE_REGISTRY") or (GLOBAL_CONFIG_DIR / "asset_registry.json" if (GLOBAL_CONFIG_DIR / ".env").is_file() else FORGE_DIR / "asset_registry.json"))
ENV_PATH = FORGE_DIR / ".env"


def _candidate_env_paths() -> list[Path]:
    paths: list[Path] = []
    if os.environ.get("ROBLOX_FORGE_ENV"):
        paths.append(Path(os.environ["ROBLOX_FORGE_ENV"]))
    paths.extend([
        Path.cwd() / ".env",
        Path.cwd() / "roblox_forge" / ".env",
        FORGE_DIR / ".env",
        GLOBAL_CONFIG_DIR / ".env",
    ])
    return paths

ASSETS_ENDPOINT = "https://apis.roblox.com/assets/v1/assets"

EXT_TO_TYPE = {
    # Images upload as "Image": the returned assetId IS the Image id (no Decal -> Image step). A "Decal" upload returns a
    # Decal id and the real Image id needs InsertService in Studio (see STUDIO_IMAGE_ID_SNIPPET) or legacy-asset:manage.
    ".png": ("Image", "image/png"),
    ".jpg": ("Image", "image/jpeg"),
    ".jpeg": ("Image", "image/jpeg"),
    ".bmp": ("Image", "image/bmp"),
    ".tga": ("Image", "image/tga"),
    ".webp": ("Decal", "image/webp"),
    ".fbx": ("Model", "model/fbx"),
    ".glb": ("Model", "model/gltf-binary"),
    ".rbxm": ("Animation", "model/x-rbxm"),
    ".rbxmx": ("Animation", "model/x-rbxmx"),
    ".ogg": ("Audio", "audio/ogg"),
    ".mp3": ("Audio", "audio/mpeg"),
    ".wav": ("Audio", "audio/wav"),
}


STUDIO_IMAGE_ID_SNIPPET = (
    "-- Studio command bar / execute_luau: Decal id -> Image id\n"
    "local m = game:GetService('InsertService'):LoadAsset(DECAL_ID)\n"
    "local d = m:FindFirstChildWhichIsA('Decal', true)\n"
    "print(d.Texture)  -- rbxassetid://<Image id>; use this one for ImageLabel.Image and flipbook sheets"
)


def write_ids_file(records: list, path: str) -> str:
    """Write/merge a markdown table  name | image id | source  (one row per name; later rows replace earlier)."""
    p = Path(path)
    rows: Dict[str, tuple] = {}
    if p.is_file():
        for line in p.read_text(encoding="utf-8-sig").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 3 and cells[1].startswith("rbxassetid://"):
                rows[cells[0]] = (cells[1], cells[2])
    for r in records:
        img = r.get("image_rbxassetid") or ""
        if img:
            rows[r["name"]] = (img, Path(r.get("source_file", "")).as_posix())
    out = ["| Name | Image ID | Source |", "|---|---|---|"] + [f"| {n} | {i} | {s} |" for n, (i, s) in sorted(rows.items())]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    return str(p.resolve())


def resolve_decal_to_image(decal_id: str | int, api_key: Optional[str] = None) -> Dict[str, Any]:
    """
    Attempt to extract the underlying Image ID from a Roblox Decal ID via Open Cloud Asset Delivery v1.
    Requires the API key to have `legacy-asset:manage` scope; otherwise provides a working `rbxthumb://` URI.
    """
    did = str(decal_id).strip()
    key = api_key or get_credentials().get("api_key")
    rbxthumb_uri = f"rbxthumb://type=Asset&id={did}&w=420&h=420"

    if not key:
        return {"decal_id": did, "image_id": None, "rbxthumb": rbxthumb_uri, "status": "no_api_key"}

    url = f"https://apis.roblox.com/asset-delivery-api/v1/assetId/{did}"
    try:
        resp = requests.get(url, headers={"x-api-key": key}, timeout=15)
        if resp.status_code != 200:
            return {
                "decal_id": did,
                "image_id": None,
                "rbxthumb": rbxthumb_uri,
                "status": f"http_{resp.status_code}",
                "note": "Add `legacy-asset:manage` scope to your Open Cloud API key for auto XML Image ID extraction, or use `rbxthumb` / Studio InsertService.",
            }
        body = resp.text
        if resp.headers.get("content-type", "").startswith("application/json"):
            loc = resp.json().get("location")
            if loc:
                body = requests.get(loc, timeout=15).text
        matches = re.findall(r"(?:id=|rbxassetid://)(\d+)", body)
        filtered = [m for m in matches if m != did]
        if filtered:
            img_id = filtered[0]
            return {
                "decal_id": did,
                "image_id": img_id,
                "image_rbxassetid": f"rbxassetid://{img_id}",
                "rbxthumb": rbxthumb_uri,
                "status": "resolved",
            }
    except Exception as exc:
        return {"decal_id": did, "image_id": None, "rbxthumb": rbxthumb_uri, "status": f"error: {exc}"}

    return {"decal_id": did, "image_id": None, "rbxthumb": rbxthumb_uri, "status": "not_found"}


def load_local_env() -> Dict[str, str]:
    """Load key=value pairs from project, skill, or global `~/.roblox_forge/.env` without overriding process env."""
    loaded: Dict[str, str] = {}
    for env_file in _candidate_env_paths():
        if not env_file.is_file():
            continue
        for raw_line in env_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k not in loaded:
                loaded[k] = v
            if k not in os.environ and v:
                os.environ[k] = v
    return loaded


def get_credentials() -> Dict[str, Optional[str]]:
    load_local_env()
    api_key = os.environ.get("ROBLOX_OPEN_CLOUD_API_KEY") or os.environ.get("ROBLOX_API_KEY")
    user_id = os.environ.get("ROBLOX_USER_ID")
    group_id = os.environ.get("ROBLOX_GROUP_ID")
    return {
        "api_key": api_key.strip() if api_key else None,
        "user_id": user_id.strip() if user_id else None,
        "group_id": group_id.strip() if group_id else None,
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_registry() -> Dict[str, Any]:
    if not REGISTRY_PATH.is_file():
        return {"assets": {}}
    try:
        return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"assets": {}}


def save_registry(reg: Dict[str, Any]) -> None:
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY_PATH.write_text(json.dumps(reg, indent=2), encoding="utf-8")


def upload_asset(
    file_path: str,
    display_name: Optional[str] = None,
    description: str = "Uploaded via RobloxForge local toolkit",
    asset_type: Optional[str] = None,
    force: bool = False,
    poll_timeout_sec: float = 90.0,
) -> Dict[str, Any]:
    """
    Upload a PNG/JPG/FBX/GLB/OGG/MP3 file to Roblox Open Cloud Assets API v1
    and return the resulting `rbxassetid://<id>` (using SHA-256 cache unless force=True).
    """
    p = Path(file_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Asset file not found: {p}")

    ext = p.suffix.lower()
    inferred_type, mime = EXT_TO_TYPE.get(ext, (None, mimetypes.guess_type(str(p))[0] or "application/octet-stream"))
    final_type = asset_type or inferred_type
    if not final_type:
        raise ValueError(f"Unsupported file extension {ext!r}. Specify --asset-type (Decal, Model, Audio).")

    file_hash = sha256_file(p)
    reg = load_registry()
    if not force and file_hash in reg.get("assets", {}):
        cached = dict(reg["assets"][file_hash])
        # an old Decal-only record does not satisfy an Image request: upload as Image to get the real Image id
        if not (final_type == "Image" and cached.get("asset_type") == "Decal" and not cached.get("image_id")):
            cached["from_cache"] = True
            return cached

    creds = get_credentials()
    if not creds["api_key"]:
        raise RuntimeError(
            "Missing ROBLOX_OPEN_CLOUD_API_KEY. Create ~/.roblox_forge/.env from .env.example "
            "with your free Roblox Creator Hub Open Cloud key (permissions: assets:read, assets:write)."
        )
    if not creds["user_id"] and not creds["group_id"]:
        raise RuntimeError(
            "Missing ROBLOX_USER_ID (or ROBLOX_GROUP_ID) in environment or ~/.roblox_forge/.env."
        )

    creator: Dict[str, str] = (
        {"groupId": str(creds["group_id"])} if creds["group_id"] else {"userId": str(creds["user_id"])}
    )
    name_clean = (display_name or p.stem)[:50]
    request_payload = {
        "assetType": final_type,
        "displayName": name_clean,
        "description": description[:1000],
        "creationContext": {"creator": creator},
    }

    headers = {"x-api-key": creds["api_key"]}

    def _post(payload: Dict[str, Any]):
        with p.open("rb") as fh:
            files = {
                "request": (None, json.dumps(payload), "application/json"),
                "fileContent": (p.name, fh, mime),
            }
            return requests.post(ASSETS_ENDPOINT, headers=headers, files=files, timeout=60)

    resp = _post(request_payload)
    if final_type == "Image" and resp.status_code == 400 and "assettype" in resp.text.lower():
        final_type = "Decal"  # the API rejected Image: fall back to Decal (+ Studio / legacy-asset resolution below)
        request_payload["assetType"] = "Decal"
        resp = _post(request_payload)

    if resp.status_code not in (200, 201, 202):
        hint = ""
        if final_type == "Animation":
            hint = (
                " Note: Roblox Open Cloud Assets API v1 primarily supports Decal/Audio/Model; "
                "for Animations, import the baked `.fbx` via Studio 3D Importer / Animation Clip Editor "
                "or register KeyframeSequences in-game via `ForgeAnimations.luau`."
            )
        raise RuntimeError(f"Open Cloud upload failed ({resp.status_code}): {resp.text[:500]}{hint}")

    op_data = resp.json()
    op_path = op_data.get("path")
    asset_id = None

    # Poll operation if async
    if op_data.get("done") and op_data.get("response"):
        asset_id = op_data["response"].get("assetId")
    elif op_path:
        poll_url = f"https://apis.roblox.com/assets/v1/{op_path.lstrip('/')}"
        deadline = time.time() + poll_timeout_sec
        while time.time() < deadline:
            time.sleep(2.0)
            pr = requests.get(poll_url, headers=headers, timeout=30)
            if pr.status_code != 200:
                continue
            pd = pr.json()
            if pd.get("done"):
                if pd.get("error"):
                    raise RuntimeError(f"Open Cloud operation error: {pd['error']}")
                asset_id = (pd.get("response") or {}).get("assetId")
                break
        if not asset_id:
            raise TimeoutError(f"Open Cloud operation timed out after {poll_timeout_sec}s: {op_path}")

    if not asset_id:
        raise RuntimeError(f"Upload returned no assetId: {op_data}")

    record: Dict[str, Any] = {
        "name": name_clean,
        "asset_type": final_type,
        "asset_id": str(asset_id),
        "rbxassetid": f"rbxassetid://{asset_id}",
        "source_file": str(p),
        "sha256": file_hash,
        "uploaded_at": int(time.time()),
        "from_cache": False,
    }
    if final_type == "Image":
        record["image_id"] = str(asset_id)
        record["image_rbxassetid"] = f"rbxassetid://{asset_id}"
    elif final_type == "Decal":
        res_info = resolve_decal_to_image(str(asset_id), creds["api_key"])
        if res_info.get("image_rbxassetid"):
            record["image_id"] = res_info["image_id"]
            record["image_rbxassetid"] = res_info["image_rbxassetid"]
        else:
            record["rbxthumb"] = res_info["rbxthumb"]
            record["image_resolution_note"] = (res_info.get("note") or res_info.get("status")) + " | Studio fallback: forge_cli.py studio-image-id-snippet"

    reg.setdefault("assets", {})[file_hash] = record
    save_registry(reg)
    return record


def main() -> int:
    ap = argparse.ArgumentParser(description="Upload PNG/FBX/Audio/Animation to Roblox Open Cloud with SHA-256 caching")
    ap.add_argument("file", help="Path to local PNG, JPG, FBX, GLB, OGG, MP3, WAV, RBXM, or RBXMX")
    ap.add_argument("--name", help="Roblox asset display name")
    ap.add_argument("--desc", default="Uploaded via RobloxForge local toolkit")
    ap.add_argument("--asset-type", choices=["Image", "Decal", "Model", "Audio", "Animation"], default=None)
    ap.add_argument("--force", action="store_true", help="Ignore local SHA-256 cache and re-upload")
    ap.add_argument("--ids-file", default=None, help="Also write/merge a markdown table: name | image id | source")
    args = ap.parse_args()

    res = upload_asset(args.file, display_name=args.name, description=args.desc, asset_type=args.asset_type, force=args.force)
    if args.ids_file:
        res["ids_file"] = write_ids_file([res], args.ids_file)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
