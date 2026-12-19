"""Pure PyTorch stand-in for Hunyuan3D-2's compiled custom_rasterizer_kernel.

The original is a CUDA extension that needs nvcc to build. This runs the same per-triangle rasterization with
the same pixel-centre, depth-quantization and perspective-correct barycentric rules, batched on the GPU, so
the paint pipeline works on a machine without the CUDA toolkit. Only rasterize_image is used by texgen.
"""
import torch

MAXINT = 2147483647
_CHUNK = 6_000_000


def _screen(V, width, height):
    w = V[:, 3]
    sx = (V[:, 0] / w * 0.5 + 0.5) * (width - 1) + 0.5
    sy = (0.5 + 0.5 * V[:, 1] / w) * (height - 1) + 0.5
    sz = V[:, 2] / w * 0.49999 + 0.5
    return sx, sy, sz


def _bary(ax, ay, bx, by, cx, cy, px, py):
    area = (cx - ax) * (by - ay) - (bx - ax) * (cy - ay)
    beta = ((cx - ax) * (py - ay) - (px - ax) * (cy - ay))
    gamma = ((px - ax) * (by - ay) - (bx - ax) * (py - ay))
    ok = area != 0
    inv = torch.where(ok, 1.0 / torch.where(ok, area, torch.ones_like(area)), torch.zeros_like(area))
    beta, gamma = beta * inv, gamma * inv
    alpha = 1.0 - beta - gamma
    bad = ~ok
    return (torch.where(bad, -torch.ones_like(alpha), alpha), torch.where(bad, -torch.ones_like(beta), beta),
            torch.where(bad, -torch.ones_like(gamma), gamma))


def rasterize_image(V, F, D, width, height, occlusion_truncation, use_depth_prior):
    dev = V.device
    V = V.float()
    F = F.long()
    sx, sy, sz = _screen(V, width, height)
    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    ax, ay, az = sx[a], sy[a], sz[a]
    bx, by, bz = sx[b], sy[b], sz[b]
    cx, cy, cz = sx[c], sy[c], sz[c]
    xmin = torch.minimum(ax, torch.minimum(bx, cx))
    xmax = torch.maximum(ax, torch.maximum(bx, cx))
    ymin = torch.minimum(ay, torch.minimum(by, cy))
    ymax = torch.maximum(ay, torch.maximum(by, cy))
    # C++ casts the float minimum to int (toward zero) and loops while px < max + 1
    x0 = torch.trunc(xmin).long()
    y0 = torch.trunc(ymin).long()
    span = torch.maximum(torch.ceil(xmax + 1).long() - x0, torch.ceil(ymax + 1).long() - y0).clamp(min=1)
    onscreen = (xmax >= 0) & (ymax >= 0) & (xmin < width) & (ymin < height)

    big = MAXINT * MAXINT + (MAXINT - 1)
    zbuf = torch.full((height * width,), big, dtype=torch.int64, device=dev)
    prior = D.reshape(-1).float().to(dev) if use_depth_prior else None

    size = 1
    while True:
        lo = size // 2
        sel = torch.nonzero(onscreen & (span > lo) & (span <= size)).flatten()
        if len(sel):
            oy, ox = torch.meshgrid(torch.arange(size, device=dev), torch.arange(size, device=dev), indexing="ij")
            ox, oy = ox.reshape(1, -1), oy.reshape(1, -1)
            per = max(1, _CHUNK // (size * size))
            for s in range(0, len(sel), per):
                f = sel[s:s + per]
                PX = x0[f, None] + ox
                PY = y0[f, None] + oy
                inside = (PX >= 0) & (PX < width) & (PY >= 0) & (PY < height)
                inside &= (PX.float() < xmax[f, None] + 1) & (PY.float() < ymax[f, None] + 1)
                px, py = PX.float() + 0.5, PY.float() + 0.5
                al, be, ga = _bary(ax[f, None], ay[f, None], bx[f, None], by[f, None], cx[f, None], cy[f, None], px, py)
                inside &= (al >= 0) & (al <= 1) & (be >= 0) & (be <= 1) & (ga >= 0) & (ga <= 1)
                depth = al * az[f, None] + be * bz[f, None] + ga * cz[f, None]
                pix = PY * width + PX
                if prior is not None:
                    thres = prior[pix.clamp(0, height * width - 1)] * 0.49999 + 0.5 + occlusion_truncation
                    inside &= ~(depth < thres)
                token = (depth * (2 << 17)).long() * MAXINT + (f[:, None] + 1)
                zbuf.scatter_reduce_(0, pix[inside], token[inside], reduce="amin")
        if size >= max(width, height) * 2 or not bool((onscreen & (span > size)).any()):
            break
        size *= 2

    fid = zbuf % MAXINT
    hit = fid != (MAXINT - 1)
    findices = torch.where(hit, fid, torch.zeros_like(fid)).to(torch.int32).reshape(height, width)
    bary = torch.zeros((height * width, 3), dtype=torch.float32, device=dev)
    idx = torch.nonzero(hit).flatten()
    if len(idx):
        f = fid[idx] - 1
        px = (idx % width).float() + 0.5
        py = (idx // width).float() + 0.5
        tri = F[f]
        Vt = V[tri]
        vx = (Vt[..., 0] / Vt[..., 3] * 0.5 + 0.5) * (width - 1) + 0.5
        vy = (0.5 + 0.5 * Vt[..., 1] / Vt[..., 3]) * (height - 1) + 0.5
        al, be, ga = _bary(vx[:, 0], vy[:, 0], vx[:, 1], vy[:, 1], vx[:, 2], vy[:, 2], px, py)
        w = torch.stack([al / Vt[:, 0, 3], be / Vt[:, 1, 3], ga / Vt[:, 2, 3]], 1)
        w = w / w.sum(1, keepdim=True)
        bary[idx] = w
    return [findices, bary.reshape(height, width, 3)]


def build_hierarchy(*args, **kwargs):
    raise NotImplementedError("build_hierarchy is not used by Hunyuan3D-2 texgen")


build_hierarchy_with_feat = build_hierarchy
