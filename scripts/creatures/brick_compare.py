"""Put turnaround-sheet views next to brick renders at equal height, with a silhouette overlay per view.

python brick_compare.py <views_dir> <render_dir> <out.png> [--views front,left,back]
views_dir holds view_<v>.png (plain background or alpha; sheet-split writes these); render_dir holds <v>.png from
brick_render.py. Overlay colours: grey = both, red = only in the sheet, blue = only in the model.
Prints one JSON line with the outline overlap and width/height per view. The overlap says where proportions differ;
judge likeness by eye, since a model can match the outline and still look wrong inside it.
"""
import argparse
import json

import numpy as np
from PIL import Image, ImageDraw


def _grow(seed, allowed):
    m = seed & allowed
    while True:
        g = m.copy()
        g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
        g &= allowed
        if (g == m).all():
            return m
        m = g


def sheet_mask(img):
    a = np.asarray(img.convert("RGBA")).astype(np.float32)
    if a[..., 3].min() < 250:
        return a[..., 3] > 128
    rgb = a[..., :3]
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    near = np.abs(rgb - np.median(border, axis=0)).max(axis=2) < 14
    seed = np.zeros_like(near)
    seed[0], seed[-1], seed[:, 0], seed[:, -1] = near[0], near[-1], near[:, 0], near[:, -1]
    return ~_grow(seed, near)


def _crop(mask, img):
    ys, xs = np.nonzero(mask)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    return mask[box[1]:box[3], box[0]:box[2]], img.crop(box)


def _fit(mask, img, h):
    w = max(1, round(mask.shape[1] * h / mask.shape[0]))
    m = np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).resize((w, h), Image.NEAREST)) > 127
    return m, img.resize((w, h), Image.LANCZOS)


def compare(views_dir, render_dir, out_png, views=("front", "left", "back"), H=360):
    rows, stats = [], {}
    for v in views:
        s_img = Image.open(f"{views_dir}/view_{v}.png").convert("RGBA")
        r_img = Image.open(f"{render_dir}/{v}.png").convert("RGBA")
        sm, si = _fit(*_crop(sheet_mask(s_img), s_img), H)
        rm, ri = _fit(*_crop(np.asarray(r_img)[..., 3] > 128, r_img), H)
        W = max(sm.shape[1], rm.shape[1])
        A = np.zeros((H, W), bool); B = np.zeros((H, W), bool)
        A[:, (W - sm.shape[1]) // 2:(W - sm.shape[1]) // 2 + sm.shape[1]] = sm
        B[:, (W - rm.shape[1]) // 2:(W - rm.shape[1]) // 2 + rm.shape[1]] = rm
        ov = np.full((H, W, 3), 255, np.uint8)
        ov[A & B] = (150, 150, 150); ov[A & ~B] = (225, 60, 60); ov[B & ~A] = (60, 90, 225)
        iou = float((A & B).sum() / max(1, (A | B).sum()))
        stats[v] = {"overlap": round(iou, 3), "w_h_sheet": round(sm.shape[1] / H, 3), "w_h_model": round(rm.shape[1] / H, 3)}
        rows.append((v, si, ri, Image.fromarray(ov), iou))
    widths = [max(r[k].width for r in rows) for k in (1, 2, 3)]
    sheet = Image.new("RGB", (sum(widths) + 80, len(rows) * (H + 30) + 10), "white")
    d = ImageDraw.Draw(sheet)
    for i, (v, si, ri, ov, iou) in enumerate(rows):
        y, x = 10 + i * (H + 30), 10
        for k, im in enumerate((si, ri, ov)):
            if im.mode == "RGBA":
                im = Image.alpha_composite(Image.new("RGBA", im.size, (205, 210, 218, 255)), im).convert("RGB")
            sheet.paste(im, (x, y + 20))
            d.text((x, y + 4), f"{v}: " + ("sheet", "model", f"overlay {iou:.2f}")[k], fill=(0, 0, 0))
            x += widths[k] + 30
    sheet.save(out_png)
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("views_dir"); ap.add_argument("render_dir"); ap.add_argument("out_png")
    ap.add_argument("--views", default="front,left,back")
    a = ap.parse_args()
    print(json.dumps(compare(a.views_dir, a.render_dir, a.out_png, tuple(a.views.split(",")))))
