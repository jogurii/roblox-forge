#!/usr/bin/env python3
"""
board_vs_studio_check.py — Hard visual gate between approved HTML option boards and Roblox Studio Play captures.

Subcommands:
  audit   <boards_dir>                           Verify every HTML board resolves all local image/media refs (exit 1 on any missing).
  render  <board.html> <out.png> [--width W] [--height H]   Render the real HTML board to PNG via headless Chrome/Edge.
  compare <board_img> <studio_img> <out.png> [--title T]    Composite a side-by-side APPROVED BOARD vs LIVE STUDIO image.

Example:
  python board_vs_studio_check.py audit assets/milestone1/task-5/boards/pick-page-src/site/boards
  python board_vs_studio_check.py render board-6-mix-background.html board6_ref.png --width 1280 --height 1400
  python board_vs_studio_check.py compare board6_ref.png studio_shop.jpg side_by_side.png --title "Board 6 vs Studio"
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

BROWSER_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_browser() -> str | None:
    for path in BROWSER_CANDIDATES:
        if pathlib.Path(path).exists():
            return path
    return None


def audit_boards(boards_dir: pathlib.Path) -> int:
    htmls = sorted(boards_dir.rglob("*.html")) if boards_dir.is_dir() else [boards_dir]
    results = []
    broken_files = 0
    for html in htmls:
        txt = html.read_text(encoding="utf-8", errors="ignore")
        refs = re.findall(
            r"""["']([^"'<>`\r\n]+\.(?:png|jpg|jpeg|svg|webp|gif|mp4|webm|mp3|wav|ogg))["']""",
            txt,
            re.I,
        )
        refs += re.findall(r"""const\s+(?:IMG|CRE)\s*=\s*["']([^"']+)["']""", txt)
        refs = list(dict.fromkeys(refs))
        missing = []
        for r in refs:
            if r.startswith(("http://", "https://", "data:")) or "${" in r or "+" in r:
                continue
            target = (html.parent / r).resolve()
            if not target.exists():
                missing.append(r)
        if missing:
            broken_files += 1
        rel = str(html.relative_to(boards_dir)) if boards_dir.is_dir() else html.name
        results.append({"file": rel, "refs": len(refs), "missing": len(missing), "sample": missing[:3]})

    summary = {
        "checked": len(results),
        "ok": len(results) - broken_files,
        "broken": broken_files,
        "failures": [r for r in results if r["missing"] > 0],
    }
    print(json.dumps(summary, indent=2))
    return 1 if broken_files > 0 else 0


def render_board(html_path: pathlib.Path, out_path: pathlib.Path, width: int, height: int) -> int:
    if not html_path.exists():
        print(json.dumps({"ok": False, "error": f"HTML not found: {html_path}"}))
        return 1
    # Fail fast if the board itself has broken image paths
    if audit_boards(html_path) != 0:
        print(json.dumps({"ok": False, "error": "Board has broken local asset references; fix or use intact site/boards copy."}))
        return 1
    browser = find_browser()
    if not browser:
        print(json.dumps({"ok": False, "error": "No Chrome or Edge found for headless rendering."}))
        return 1
    out_path.parent.mkdir(parents=True, exist_ok=True)
    uri = html_path.resolve().as_uri()
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        f"--window-size={width},{height}",
        "--virtual-time-budget=3500",
        f"--screenshot={out_path.resolve()}",
        uri,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0 or not out_path.exists():
        print(json.dumps({"ok": False, "rc": proc.returncode, "stderr": proc.stderr[-300:]}))
        return 1
    im = Image.open(out_path)
    print(json.dumps({"ok": True, "out": str(out_path.resolve()), "size": list(im.size)}))
    return 0


def compare_images(board_img: pathlib.Path, studio_img: pathlib.Path, out_path: pathlib.Path, title: str) -> int:
    for p in (board_img, studio_img):
        if not p.exists():
            print(json.dumps({"ok": False, "error": f"Missing image: {p}"}))
            return 1
    left = Image.open(board_img).convert("RGB")
    right = Image.open(studio_img).convert("RGB")

    target_h = 640
    lw = max(1, int(left.width * (target_h / left.height)))
    rw = max(1, int(right.width * (target_h / right.height)))
    left = left.resize((lw, target_h), Image.Resampling.LANCZOS)
    right = right.resize((rw, target_h), Image.Resampling.LANCZOS)

    header_h = 54
    gap = 18
    pad = 16
    canvas_w = pad * 2 + lw + gap + rw
    canvas_h = header_h + target_h + pad

    canvas = Image.new("RGB", (canvas_w, canvas_h), (24, 28, 52))
    draw = ImageDraw.Draw(canvas)
    try:
        font_lg = ImageFont.truetype("arialbd.ttf", 22)
        font_sm = ImageFont.truetype("arialbd.ttf", 16)
    except Exception:
        font_lg = ImageFont.load_default()
        font_sm = ImageFont.load_default()

    draw.text((pad, 10), title, fill=(255, 224, 96), font=font_lg)
    draw.text((pad, 34), "APPROVED HTML BOARD", fill=(160, 220, 255), font=font_sm)
    draw.text((pad + lw + gap, 34), "LIVE ROBLOX STUDIO PLAY", fill=(140, 245, 165), font=font_sm)

    canvas.paste(left, (pad, header_h))
    canvas.paste(right, (pad + lw + gap, header_h))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=92)
    print(json.dumps({"ok": True, "out": str(out_path.resolve()), "size": [canvas_w, canvas_h]}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Hard visual gate for HTML Board vs Roblox Studio Play.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_aud = sub.add_parser("audit", help="Verify HTML boards have zero broken local image links.")
    p_aud.add_argument("boards_dir", type=pathlib.Path)

    p_ren = sub.add_parser("render", help="Render an HTML board to PNG via headless Chrome/Edge.")
    p_ren.add_argument("html_path", type=pathlib.Path)
    p_ren.add_argument("out_path", type=pathlib.Path)
    p_ren.add_argument("--width", type=int, default=1280)
    p_ren.add_argument("--height", type=int, default=1200)

    p_cmp = sub.add_parser("compare", help="Build a side-by-side APPROVED BOARD vs LIVE STUDIO image.")
    p_cmp.add_argument("board_img", type=pathlib.Path)
    p_cmp.add_argument("studio_img", type=pathlib.Path)
    p_cmp.add_argument("out_path", type=pathlib.Path)
    p_cmp.add_argument("--title", type=str, default="Board vs Studio Match Check")

    args = ap.parse_args()
    if args.cmd == "audit":
        return audit_boards(args.boards_dir)
    if args.cmd == "render":
        return render_board(args.html_path, args.out_path, args.width, args.height)
    if args.cmd == "compare":
        return compare_images(args.board_img, args.studio_img, args.out_path, args.title)
    return 1


if __name__ == "__main__":
    sys.exit(main())
