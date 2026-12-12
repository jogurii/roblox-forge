"""ComfyUI Local API Bridge (shared by roblox-forge & kinearc).

Usage:
  python comfy_bridge.py status
  python comfy_bridge.py run <workflow_api.json> --out <out_dir> [--prompt "..."] [--seed 42] [--timeout 180]
"""
import argparse, json, os, sys, time, urllib.request, urllib.parse, uuid

DEFAULT_URL = "http://127.0.0.1:8188"
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_json(url, data=None, timeout=15):
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8") if data is not None else None,
        headers={"Content-Type": "application/json"} if data is not None else {},
    )
    with _OPENER.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def cmd_status(base_url):
    try:
        stats = http_json(f"{base_url}/system_stats", timeout=5)
        devs = stats.get("devices", [])
        gpu = devs[0] if devs else {}
        print(json.dumps({
            "ok": True,
            "url": base_url,
            "comfyui_version": stats.get("system", {}).get("comfyui_version"),
            "gpu": gpu.get("name"),
            "vram_total_mb": round(gpu.get("vram_total", 0) / (1024 * 1024)),
            "vram_free_mb": round(gpu.get("vram_free", 0) / (1024 * 1024)),
        }, indent=2))
    except Exception as e:
        print(json.dumps({"ok": False, "url": base_url, "error": str(e)}))
        sys.exit(1)


def patch_workflow(wf, prompt_text=None, seed=None):
    for node_id, node in wf.items():
        inputs = node.get("inputs", {})
        cls = node.get("class_type", "")
        if prompt_text and cls in ("CLIPTextEncode", "CLIPTextEncodeFlux"):
            if "text" in inputs and "negative" not in str(node.get("_meta", {}).get("title", "")).lower():
                inputs["text"] = prompt_text
        if seed is not None and "seed" in inputs and isinstance(inputs["seed"], (int, float)):
            inputs["seed"] = int(seed)
    return wf


def cmd_run(args):
    with open(args.workflow, "r", encoding="utf-8-sig") as f:
        wf = json.load(f)
    wf = patch_workflow(wf, prompt_text=args.prompt, seed=args.seed)
    client_id = str(uuid.uuid4())
    queued = http_json(f"{args.url}/prompt", {"prompt": wf, "client_id": client_id})
    pid = queued["prompt_id"]
    deadline = time.time() + args.timeout
    hist = None
    while time.time() < deadline:
        h = http_json(f"{args.url}/history/{pid}")
        if pid in h:
            hist = h[pid]
            break
        time.sleep(0.8)
    if not hist:
        print(json.dumps({"ok": False, "error": "timeout", "prompt_id": pid}))
        sys.exit(1)
    os.makedirs(args.out, exist_ok=True)
    saved = []
    for _nid, out_node in hist.get("outputs", {}).items():
        for key in ("images", "gifs", "videos"):
            for item in out_node.get(key, []):
                fn = item["filename"]
                qs = urllib.parse.urlencode({
                    "filename": fn,
                    "subfolder": item.get("subfolder", ""),
                    "type": item.get("type", "output"),
                })
                dest = os.path.join(args.out, fn)
                with _OPENER.open(f"{args.url}/view?{qs}", timeout=60) as resp, open(dest, "wb") as out_f:
                    out_f.write(resp.read())
                saved.append(dest)
    if args.free_vram:
        try:
            http_json(f"{args.url}/free", {"unload_models": True, "free_memory": True}, timeout=10)
        except Exception:
            pass
    print(json.dumps({"ok": True, "prompt_id": pid, "files": saved, "vram_freed": bool(args.free_vram)}, indent=2))


def main():
    p = argparse.ArgumentParser(description="ComfyUI Local API Bridge")
    p.add_argument("--url", default=DEFAULT_URL)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    r = sub.add_parser("run")
    r.add_argument("workflow")
    r.add_argument("--out", required=True)
    r.add_argument("--prompt", default=None)
    r.add_argument("--seed", type=int, default=None)
    r.add_argument("--timeout", type=int, default=240)
    r.add_argument("--no-free-vram", dest="free_vram", action="store_false", default=True)
    args = p.parse_args()
    if args.cmd == "status":
        cmd_status(args.url)
    else:
        cmd_run(args)


if __name__ == "__main__":
    main()
