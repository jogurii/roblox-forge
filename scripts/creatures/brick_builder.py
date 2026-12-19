"""Write brick-built creature specs (block_creature.py format) from a few volume primitives.

    from brick_builder import Spec, V
    s = Spec("Fox", units_tall=24, height_studs=6, colors={"fur": [0.95, 0.95, 0.93]})
    s.lump("Body", (0, 0, 9), (6, 14, 6), "fur")                       # stepped, rounded block
    s.chain("Tail", [V(0, 7, 10), V(0, 11, 18)], [1.2, 3, 0.8], "fur")  # tapered tail along a curve
    s.save("fox.json"); print(s.report())

Axes as in block_creature.py: x = side, -y = front (face), z = up. Sizes and positions in design units.
Self-check: python brick_builder.py
"""
import json
import math


class V(tuple):
    def __new__(cls, x, y, z):
        return super().__new__(cls, (float(x), float(y), float(z)))

    def __add__(self, o): return V(self[0] + o[0], self[1] + o[1], self[2] + o[2])
    def __sub__(self, o): return V(self[0] - o[0], self[1] - o[1], self[2] - o[2])
    def __mul__(self, k): return V(self[0] * k, self[1] * k, self[2] * k)
    __rmul__ = __mul__
    def dot(self, o): return self[0] * o[0] + self[1] * o[1] + self[2] * o[2]
    def cross(self, o): return V(self[1] * o[2] - self[2] * o[1], self[2] * o[0] - self[0] * o[2], self[0] * o[1] - self[1] * o[0])
    def length(self): return math.sqrt(self.dot(self))
    def norm(self):
        n = self.length()
        return self * (1.0 / n) if n else V(0, 0, 1)


def frame_rot(z_dir, roll=0.0, x_hint=None):
    """Euler XYZ degrees of a frame whose local +z points along z_dir (spike apex, chain length)."""
    z = V(*z_dir).norm()
    hint = V(*(x_hint or ((1, 0, 0) if abs(z[0]) < 0.9 else (0, 1, 0))))
    x = (hint - z * hint.dot(z)).norm()
    if roll:
        y0 = z.cross(x)
        c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
        x = (x * c + y0 * s).norm()
    y = z.cross(x)
    R = [[x[0], y[0], z[0]], [x[1], y[1], z[1]], [x[2], y[2], z[2]]]   # columns are the local axes
    b = -math.asin(max(-1.0, min(1.0, R[2][0])))
    a = math.atan2(R[2][1], R[2][2])
    c_ = math.atan2(R[1][0], R[0][0])
    return [round(math.degrees(a), 3), round(math.degrees(b), 3), round(math.degrees(c_), 3)]


# Expression presets for Spec.face. Each is plain data: copy one, change numbers, or pass your own dict.
# eyes: expr_eye keywords for both eyes, or {"R": {...}, "L": {...}} for one-sided looks (R = the creature's +x side).
#   lid 0..1 (upper lid coverage), slant (deg, negative lifts the outer corner), liner (red flick length in eye
#   widths), iris (scale), look (-1..1 glance toward +x), brow (raise in eye heights, angle: positive = outer end up),
#   under (red under-liner on or off)
# mouth: line | smile | smirk | frown | open; mouth_side for smirk; pose: head tilt [x, y, z] (x < 0 lifts the chin)
EXPRESSIONS = {
    "neutral": {"eyes": {"lid": 0.12, "liner": 0.3, "brow": (0.35, 0)}, "mouth": "line"},
    "cheerful": {"eyes": {"lid": 0.0, "liner": 0.3, "iris": 1.05, "brow": (0.5, -6)}, "mouth": "smile"},
    "elegant": {"eyes": {"slant": -4, "lid": 0.34, "liner": 1.0, "iris": 0.95, "brow": (0.4, 8), "under": False},
                "mouth": "line", "pose": [-7, 0, 0]},
    "cocky": {"eyes": {"R": {"slant": -8, "lid": 0.48, "liner": 0.6, "iris": 0.9, "look": 0.7, "brow": (0.3, -8),
                             "under": False},
                       "L": {"slant": -8, "lid": 0.15, "liner": 0.6, "iris": 0.9, "look": 0.7, "brow": (0.75, 16),
                             "under": False}},
              "mouth": "smirk", "mouth_side": "R", "mouth_width": 1.3, "pose": [-4, 7, 0]},
    "sleepy": {"eyes": {"lid": 0.62, "liner": 0.2, "iris": 0.9, "brow": (0.3, -4), "under": False}, "mouth": "line",
               "pose": [6, 0, 0]},
    "angry": {"eyes": {"slant": -6, "lid": 0.3, "liner": 0.4, "iris": 0.8, "brow": (0.12, 24)}, "mouth": "frown"},
    "surprised": {"eyes": {"lid": 0.0, "liner": 0.2, "iris": 0.65, "brow": (0.85, 0)}, "mouth": "open",
                  "pose": [-4, 0, 0]},
    "sad": {"eyes": {"slant": 6, "lid": 0.22, "liner": 0.0, "iris": 1.0, "brow": (0.45, -18)}, "mouth": "frown",
            "pose": [5, 0, 0]},
    "determined": {"eyes": {"lid": 0.22, "liner": 0.5, "iris": 0.9, "brow": (0.2, 14)}, "mouth": "line"},
}


def euler_to_mat(rot):
    a, b, c = [math.radians(v) for v in rot]
    Rx = [[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]
    Ry = [[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]]
    Rz = [[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]]
    return mat_mul(Rz, mat_mul(Ry, Rx))


def mat_mul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def mat_vec(A, v):
    return V(*(sum(A[i][k] * v[k] for k in range(3)) for i in range(3)))


def mat_to_euler(R):
    b = -math.asin(max(-1.0, min(1.0, R[2][0])))
    a = math.atan2(R[2][1], R[2][2])
    c = math.atan2(R[1][0], R[0][0])
    return [round(math.degrees(a), 3), round(math.degrees(b), 3), round(math.degrees(c), 3)]


def bezier(p0, p1, p2, t):
    return p0 * ((1 - t) ** 2) + p1 * (2 * (1 - t) * t) + p2 * (t * t)


class Spec:
    def __init__(self, name, units_tall, height_studs, tile=2.0, colors=None, note=""):
        self.name, self.units_tall, self.height_studs, self.tile = name, units_tall, height_studs, tile
        self.colors = dict(colors or {})
        self.parts = []
        self.note = note
        self.pivots = {}

    def part(self, name, pos, size, color, shape="box", rot=None, mirror=False, tiles=True, studs=False, emit=0.0,
             group="Body", group_m=None):
        p = {"name": name, "pos": [round(v, 3) for v in pos], "size": [round(max(v, 0.05), 3) for v in size],
             "color": color, "group": group}
        if shape != "box": p["shape"] = shape
        if rot and any(abs(r) > 1e-6 for r in rot): p["rot"] = [round(r, 3) for r in rot]
        if mirror: p["mirror"] = True
        if mirror and group_m: p["group_m"] = group_m
        if not tiles: p["tiles"] = False
        if studs: p["studs"] = True
        if emit: p["emit"] = emit
        self.parts.append(p)
        return p

    def lump(self, name, pos, size, color, round_=None, rot=None, **kw):
        """A block with stepped edges (three overlapping boxes), so big volumes read round, not flat."""
        sx, sy, sz = size
        c = round_ if round_ is not None else min(size) * 0.17
        if c <= 0.05 or min(size) <= 2.5 * c:
            return [self.part(name, pos, size, color, rot=rot, **kw)]
        out = [self.part(name + "_x", pos, (sx, sy - 2 * c, sz - 2 * c), color, rot=rot, **kw),
               self.part(name + "_y", pos, (sx - 2 * c, sy, sz - 2 * c), color, rot=rot, **kw),
               self.part(name + "_z", pos, (sx - 2 * c, sy - 2 * c, sz), color, rot=rot, **kw)]
        return out

    def chain(self, name, pts, radii, color, segs=6, bands=(), tip=None, teeth=0, flat=1.0, group="Body",
              mirror=False, group_m=None, round_frac=0.2, overlap=1.12):
        """Tapered limb along a quadratic curve (2 or 3 points). radii: profile sampled evenly along the length.
        bands: [(t_from, colour)] colour changes along the length; teeth: spikes pointing back at the first band;
        tip: colour of a spike that caps the end (the last segment)."""
        pts = [V(*p) for p in pts]
        if len(pts) == 2:
            pts = [pts[0], (pts[0] + pts[1]) * 0.5, pts[1]]
        curve = lambda t: bezier(pts[0], pts[1], pts[2], t)
        def radius(t):
            x = t * (len(radii) - 1)
            i = min(int(x), len(radii) - 2)
            return radii[i] + (radii[i + 1] - radii[i]) * (x - i)
        def colour(t):
            c = color
            for t0, cc in bands:
                if t >= t0: c = cc
            return c
        kw = dict(group=group, mirror=mirror, group_m=group_m)
        n = segs + (1 if tip else 0)
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            p0, p1 = curve(t0), curve(t1)
            d = (p1 - p0).norm()
            L = (p1 - p0).length()
            tm = (t0 + t1) / 2
            r = radius(tm)
            rot = frame_rot(d)
            if tip and i == n - 1:
                rr = radius(t0)
                self.part(f"{name}_tip", (p0 + p1) * 0.5, (2 * rr, 2 * rr * flat, L * 1.15), tip, shape="spike",
                          rot=rot, tiles=False, **kw)
                continue
            self.lump(f"{name}_{i}", (p0 + p1) * 0.5, (2 * r, 2 * r * flat, L * overlap), colour(tm),
                      round_=2 * r * round_frac, rot=rot, **kw)
        if teeth and bands:
            tb = bands[0][0]
            b = curve(tb)
            d = (curve(min(1, tb + 0.02)) - curve(max(0, tb - 0.02))).norm()
            r = radius(tb)
            x = V(*((1, 0, 0) if abs(d[0]) < 0.9 else (0, 1, 0)))
            u = (x - d * x.dot(d)).norm()
            w = d.cross(u)
            h = r * 1.3
            for k in range(teeth):
                a = 2 * math.pi * k / teeth
                off = (u * math.cos(a) + w * math.sin(a) * flat) * (r * 0.62)
                base = b + off
                self.part(f"{name}_tooth{k}", base - d * (h / 2), (r * 0.8, r * 0.8, h), bands[0][1], shape="spike",
                          rot=frame_rot(d * -1), tiles=False, **kw)

    def ring(self, name, center, normal, radius, thick, colors, n=14, roll=40, group="Body", arc=(0, 360), tiles=False):
        """Rope or collar: n blocks around a circle, colours cycling, each rolled for a twisted look."""
        c, nrm = V(*center), V(*normal).norm()
        x = V(*((1, 0, 0) if abs(nrm[0]) < 0.9 else (0, 1, 0)))
        u = (x - nrm * x.dot(nrm)).norm()
        w = nrm.cross(u)
        a0, a1 = map(math.radians, arc)
        seg = (a1 - a0) / n
        for k in range(n):
            a = a0 + seg * (k + 0.5)
            p = c + (u * math.cos(a) + w * math.sin(a)) * radius
            tang = (u * -math.sin(a) + w * math.cos(a)).norm()
            L = radius * abs(seg) * 1.25
            self.part(f"{name}_{k}", p, (thick, thick, L), colors[k % len(colors)], rot=frame_rot(tang, roll, x_hint=nrm),
                      tiles=tiles, group=group)

    def eye(self, name, center, w, h, slant=0.0, colors=None, face_y=None, group="Head"):
        """Brick creature eye on the face plane (y = face_y, faces -y): white, iris, pupil, shine, lash, lid line, flick.
        center is the right eye (+x); the left one is mirrored."""
        col = {"white": "white", "iris": "iris", "pupil": "black", "lash": "black", "lid": "red", "flick": "red"}
        col.update(colors or {})
        cx, cy, cz = center
        fy = cy if face_y is None else face_y
        rot = [0, slant, 0]
        k = dict(mirror=True, tiles=False, group=group)
        self.part(name + "White", (cx, fy - 0.06, cz), (w, 0.14, h), col["white"], rot=rot, **k)
        self.part(name + "Iris", (cx - w * 0.08, fy - 0.15, cz - h * 0.04), (w * 0.44, 0.1, h * 0.74), col["iris"], **k)
        self.part(name + "Pupil", (cx - w * 0.08, fy - 0.21, cz - h * 0.06), (w * 0.26, 0.08, h * 0.46), col["pupil"], **k)
        self.part(name + "Shine", (cx - w * 0.18, fy - 0.26, cz + h * 0.16), (w * 0.15, 0.06, w * 0.15), col["white"],
                  emit=0.6, **k)
        self.part(name + "Lash", (cx + w * 0.12, fy - 0.1, cz + h * 0.52), (w * 0.9, 0.16, h * 0.13), col["lash"],
                  rot=[0, slant - 5, 0], **k)
        self.part(name + "Lid", (cx + w * 0.05, fy - 0.08, cz - h * 0.55), (w * 0.85, 0.14, h * 0.11), col["lid"],
                  rot=[0, slant - 4, 0], **k)
        self.part(name + "Flick", (cx + w * 0.68, fy - 0.08, cz + h * 0.5), (w * 0.5, 0.14, h * 0.13), col["flick"],
                  rot=[0, slant - 34, 0], **k)

    def octagon(self, name, pos, width, height, color, turn=0.0, tiles=True, top=False, **kw):
        """Eight-sided block for round things (barrels, pads, buoys): four width x 0.414 width bars at 0, 45, 90 and
        135 degrees. top=True fills the corner notches with two turned squares for a face seen from above. Each piece
        is a hair taller than the last, because tops in one plane z-fight in Roblox and render black."""
        for k, a in enumerate((0, 45, 90, 135)):
            self.part(f"{name}_{k}", pos, (width, width * 0.414, height + 0.012 * k), color, rot=(0, 0, a + turn),
                      tiles=tiles and k % 2 == 0, **kw)
        if top:
            for k, a in enumerate((22.5, 67.5)):
                self.part(f"{name}_fill{k}", pos, (width * 0.765, width * 0.765, height + 0.012 * (4 + k)), color,
                          rot=(0, 0, a + turn), tiles=False, **kw)

    def sided(self, name, side, pos, size, color, rot=(0, 0, 0), **kw):
        """side 'R' = +x as given, 'L' = mirrored copy only, 'both' = mirrored pair."""
        if side == "both":
            return self.part(name, pos, size, color, rot=list(rot), mirror=True, **kw)
        if side == "L":
            return self.part(name + "_L", (-pos[0], pos[1], pos[2]), size, color, rot=[rot[0], -rot[1], -rot[2]], **kw)
        return self.part(name + "_R", pos, size, color, rot=list(rot), **kw)

    def expr_eye(self, name, center, w, h, face_y, side="both", slant=0.0, lid=0.0, liner=0.4, iris=1.0, look=0.0,
                 brow=None, under=True, colors=None, group="Head"):
        """Expressive brick creature eye. center = the +x eye; side picks which eye(s) to build.
        lid: 0..1 of the eye covered by a fur-coloured upper lid (0.4 = half-lidded, calm or smug).
        liner: length of the red flick past the outer corner, in eye widths. iris: iris scale.
        look: glance of iris and pupil toward world +x (-1..1, same for both eyes).
        brow: None, or (raise in eye heights, angle in degrees; positive = outer end up)."""
        col = {"white": "white", "iris": "iris", "pupil": "black", "lash": "black", "liner": "red", "lidfur": "fur",
               "brow": "black"}
        col.update(colors or {})
        sides = ["R", "L"] if side == "both" else [side]
        for sd in sides:
            sg = 1 if sd == "R" else -1
            cx, _, cz = center
            fy = face_y
            k = dict(tiles=False, group=group)
            P = lambda dx, dy, dz: (cx + dx, fy + dy, cz + dz)      # built for the +x eye, then sided
            def put(nm, pos, size, color, rot=(0, 0, 0), **kk):
                self.sided(f"{name}{nm}", sd, pos, size, color, rot, **k, **kk)
            sl = [0, slant, 0]
            put("White", P(0, -0.06, 0), (w, 0.14, h), col["white"], sl)
            gx = look * w * 0.22 * sg                                 # world glance, mirrored back into +x space
            iw, ih = w * 0.44 * iris, h * 0.74 * iris
            put("Iris", P(-w * 0.06 + gx, -0.15, -h * 0.04), (iw, 0.1, ih), col["iris"])
            put("Pupil", P(-w * 0.06 + gx, -0.21, -h * 0.06), (iw * 0.55, 0.08, ih * 0.6), col["pupil"])
            edge = h / 2 - h * lid                                    # z of the lid's lower edge, from the centre
            if lid > 0.02:
                put("Lid", P(0, -0.3, h / 2 - h * lid / 2 + 0.02), (w * 1.08, 0.12, h * lid + 0.04), col["lidfur"], sl)
            shine_z = min(h * 0.16, edge - h * 0.16)
            if shine_z > -h * 0.3:
                put("Shine", P(-w * 0.16 + gx, -0.26, shine_z), (w * 0.14, 0.06, w * 0.14), col["white"], emit=0.6)
            put("Lash", P(w * 0.04, -0.34, edge), (w * 1.02, 0.14, h * 0.14), col["lash"], sl)
            if under:
                put("UnderLiner", P(w * 0.06, -0.08, -h * 0.55), (w * 0.8, 0.14, h * 0.1), col["liner"],
                    [0, slant - 6, 0])
            if liner > 0:
                L = w * liner
                ang = math.radians(slant - 26)
                ox, oz = w / 2 + L / 2 * math.cos(-ang), edge + L / 2 * math.sin(-ang)
                put("Liner", P(ox - w * 0.05, -0.34, oz), (L, 0.14, h * 0.14), col["liner"], [0, slant - 26, 0])
            if brow:
                raise_, ang = brow
                put("Brow", P(w * 0.05, -0.1, h / 2 + h * raise_), (w * 0.75, 0.14, h * 0.1), col["brow"], [0, -ang, 0])

    def mouth(self, name, center, width, style="line", face_y=None, side="R", colors=None, group="Mouth"):
        """style: line (closed, composed), smile (both corners up), smirk (one corner up on `side`)."""
        col = {"mouth": "dark"}
        col.update(colors or {})
        cx, cy, cz = center
        fy = cy if face_y is None else face_y
        k = dict(tiles=False, group=group)
        if style == "smirk":
            self.part(name, (cx - width * 0.08, fy, cz), (width * 0.75, 0.12, width * 0.12), col["mouth"], **k)
            self.sided(name + "Corner", side, (cx + width * 0.42, fy, cz + width * 0.1), (width * 0.38, 0.12, width * 0.12),
                       col["mouth"], (0, -30, 0), **k)
            return
        if style == "open":
            self.part(name, (cx, fy, cz - width * 0.05), (width * 0.45, 0.12, width * 0.4), col["mouth"], **k)
            return
        self.part(name, (cx, fy, cz), (width, 0.12, width * 0.12), col["mouth"], **k)
        if style == "frown":
            self.sided(name + "Corner", "both", (cx + width * 0.62, fy, cz - width * 0.1), (width * 0.4, 0.12, width * 0.12),
                       col["mouth"], (0, 28, 0), **k)
        if style == "smile":
            self.sided(name + "Corner", "both", (cx + width * 0.62, fy, cz + width * 0.1), (width * 0.4, 0.12, width * 0.12),
                       col["mouth"], (0, -28, 0), **k)

    def face(self, expression, eye_center, eye_w, eye_h, face_y, mouth_center, mouth_w, overrides=None, group=None):
        """Eyes and mouth from a preset name in EXPRESSIONS or a dict in the same shape; returns the preset's head
        pose (Euler degrees) for pose_groups or an animation. overrides: eye keys applied to both eyes.
        group: put the face parts in their own rig group (e.g. "Face_smug") so the game can swap expression sets."""
        e = EXPRESSIONS[expression] if isinstance(expression, str) else expression
        eyes = e.get("eyes", {})
        gk = {"group": group} if group else {}
        if "R" in eyes or "L" in eyes:
            for sd in ("R", "L"):
                kw = dict(eyes.get(sd, {}), **(overrides or {}))
                self.expr_eye("Eye", eye_center, eye_w, eye_h, face_y, side=sd, **kw, **gk)
        else:
            self.expr_eye("Eye", eye_center, eye_w, eye_h, face_y, **dict(eyes, **(overrides or {})), **gk)
        self.mouth("Mouth", mouth_center, mouth_w * e.get("mouth_width", 1.0), e.get("mouth", "line"),
                   side=e.get("mouth_side", "R"), **({"group": group} if group else {}))
        return list(e.get("pose", [0, 0, 0]))

    def pose_groups(self, groups, pivot, rot):
        """Rotate every part of the given rig groups about pivot (Euler XYZ degrees), e.g. to raise the chin.
        Mirrored parts in those groups are split into explicit pairs first, since a tilt breaks the symmetry."""
        groups = set(groups)
        out = []
        for p in self.parts:
            if p.get("mirror") and (p.get("group") in groups or p.get("group_m", p.get("group")) in groups):
                a = {k: v for k, v in p.items() if k not in ("mirror", "group_m")}
                b = dict(a)
                b["name"] = p["name"] + "_R"
                b["pos"] = [-p["pos"][0], p["pos"][1], p["pos"][2]]
                r = p.get("rot", [0, 0, 0])
                b["rot"] = [r[0], -r[1], -r[2]]
                b["group"] = p.get("group_m", p.get("group"))
                out += [a, b]
            else:
                out.append(p)
        self.parts = out
        R = euler_to_mat(rot)
        pv = V(*pivot)
        for p in self.parts:
            if p.get("group", "Body") not in groups:
                continue
            d = V(*p["pos"]) - pv
            p["pos"] = [round(v, 3) for v in pv + mat_vec(R, d)]
            p["rot"] = mat_to_euler(mat_mul(R, euler_to_mat(p.get("rot", [0, 0, 0]))))
        for g in groups:
            if g in self.pivots:
                self.pivots[g] = [round(v, 3) for v in pv + mat_vec(R, V(*self.pivots[g]) - pv)]

    def roblox_part_count(self):
        n = 0
        for p in self.parts:
            per = 4 if p.get("shape") == "spike" else 1
            if p.get("studs"):
                per += max(1, round(p["size"][0] / self.tile)) * max(1, round(p["size"][1] / self.tile))
            n += per * (2 if p.get("mirror") else 1)
        return n

    def bounds(self):
        lo, hi = [1e9] * 3, [-1e9] * 3
        for p in self.parts:
            R = euler_to_mat(p.get("rot") or (0, 0, 0))
            hx, hy, hz = [v / 2 for v in p["size"]]
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        c = mat_vec(R, (sx * hx, sy * hy, sz * hz))
                        pts = [(p["pos"][0] + c[0], p["pos"][1] + c[1], p["pos"][2] + c[2])]
                        if p.get("mirror"):
                            pts.append((-pts[0][0], pts[0][1], pts[0][2]))
                        for q in pts:
                            for i in range(3):
                                lo[i], hi[i] = min(lo[i], q[i]), max(hi[i], q[i])
        return lo, hi

    def coplanar_faces(self, tol=0.004, min_area=0.05):
        """Pairs of boxes whose faces lie in one plane, face the same way and overlap by more than min_area
        without a third box covering the spot. They z-fight in Roblox and show black seams in renders.
        Covers boxes turned only about z (compared in a shared frame when both turn the same) and skips
        faces on the ground (z = 0)."""
        boxes = []
        for p in self.parts:
            if p.get("shape", "box") != "box":
                continue
            rx, ry, rz = p.get("rot") or (0, 0, 0)
            if abs(rx) > 0.01 or abs(ry) > 0.01:
                continue
            for k, x in enumerate([p["pos"][0], -p["pos"][0]] if p.get("mirror") else [p["pos"][0]]):
                boxes.append((p["name"], (x, p["pos"][1], p["pos"][2]), p["size"], -rz if k else rz))

        def frame(c, a):
            t = math.radians(-a)
            return (c[0] * math.cos(t) - c[1] * math.sin(t), c[0] * math.sin(t) + c[1] * math.cos(t), c[2])

        def inside(pt, c, sz, a):
            q, cc = frame(pt, a), frame(c, a)
            return all(abs(q[k] - cc[k]) < sz[k] / 2 - tol for k in range(3))

        hits = []
        for i in range(len(boxes)):
            n1, c1, s1, a1 = boxes[i]
            for j in range(i + 1, len(boxes)):
                n2, c2, s2, a2 = boxes[j]
                same = abs((a1 - a2 + 180) % 360 - 180) < 0.01
                axes = (0, 1, 2) if same else (2,)
                f1, f2 = (frame(c1, a1), frame(c2, a1)) if same else (c1, c2)
                for ax in axes:
                    others = [k for k in range(3) if k != ax]
                    if same:
                        ov = [min(f1[k] + s1[k] / 2, f2[k] + s2[k] / 2) - max(f1[k] - s1[k] / 2, f2[k] - s2[k] / 2)
                              for k in others]
                        if min(ov) <= 0 or ov[0] * ov[1] < min_area:
                            continue
                    elif math.dist([c1[k] for k in others], [c2[k] for k in others]) >= \
                            (max(s1[0], s1[1]) + max(s2[0], s2[1])) * 0.35:
                        continue
                    found = False
                    for d in (-1, 1):
                        plane = f1[ax] + d * s1[ax] / 2
                        if abs(plane - (f2[ax] + d * s2[ax] / 2)) >= tol or (ax == 2 and abs(plane) < tol):
                            continue
                        mid = [(c1[k] + c2[k]) / 2 for k in range(3)]
                        if ax == 2:
                            mid[2] = plane
                        else:
                            m = list(frame(mid, a1)); m[ax] = plane
                            t = math.radians(a1)
                            mid = [m[0] * math.cos(t) - m[1] * math.sin(t), m[0] * math.sin(t) + m[1] * math.cos(t), m[2]]
                        if not any(inside(mid, c3, s3, a3) for n3, c3, s3, a3 in boxes if n3 not in (n1, n2)):
                            hits.append(f"{n1} / {n2}")
                            found = True
                            break
                    if found:
                        break
        return hits

    def report(self):
        lo, hi = self.bounds()
        missing = sorted({p["color"] for p in self.parts if isinstance(p["color"], str)} - set(self.colors))
        out = {"spec_parts": len(self.parts), "roblox_parts": self.roblox_part_count(),
               "size_units": [round(hi[i] - lo[i], 1) for i in range(3)], "missing_colors": missing}
        cop = self.coplanar_faces()
        if cop:
            out["coplanar_faces"] = cop[:6] + ([f"... {len(cop) - 6} more"] if len(cop) > 6 else [])
        return out

    def to_dict(self):
        d = {"name": self.name, "height_studs": self.height_studs, "units_tall": self.units_tall, "tile": self.tile,
             "note": self.note, "colors": self.colors, "parts": self.parts}
        if self.pivots: d["pivots"] = self.pivots
        return d

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=1)


if __name__ == "__main__":
    s = Spec("Check", 10, 3, colors={"a": [1, 1, 1], "b": [1, 0, 0]})
    s.lump("Body", (0, 0, 3), (4, 6, 3), "a")
    s.chain("Tail", [(0, 3, 4), (0, 6, 8)], [0.5, 1.0, 0.3], "a", segs=3, bands=[(0.6, "b")], tip="b", teeth=4)
    s.ring("Rope", (0, -2, 5), (0, -0.6, 0.8), 2, 0.6, ["a", "b"], n=8)
    # a frame must send local +z where asked
    import itertools
    for d in [(0, 0, 1), (1, 0, 0), (0, 1, 0), (0.3, -0.5, 0.8), (-1, 0.2, -0.1)]:
        a, b, c = [math.radians(v) for v in frame_rot(d, roll=30)]
        Rx = [[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]
        Ry = [[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]]
        Rz = [[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]]
        mm = lambda A, B: [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
        R = mm(Rz, mm(Ry, Rx))
        zc = V(R[0][2], R[1][2], R[2][2])
        assert (zc - V(*d).norm()).length() < 2e-4, (d, zc)
    t = Spec("Flat", 4, 2, colors={"a": [1, 1, 1]})
    t.part("A", (0, 0, 1), (2, 2, 1), "a")
    t.part("B", (0.5, 0, 1), (2, 2, 1), "a", rot=(0, 0, 45))
    t.part("C", (5, 0, 1), (2, 2, 1.2), "a")
    t.part("D", (0, 0, 2.0), (1, 1, 1), "a")
    assert t.coplanar_faces() == ["A / B"], t.coplanar_faces()
    b = Spec("Bounds", 2, 2, tile=1.0, colors={"a": [1, 1, 1]})
    b.part("Log", (0, 0, 0.55), (5.5, 1.1, 1.1), "a", rot=(0, 0, 90))
    assert b.report()["size_units"] == [1.1, 5.5, 1.1], b.report()["size_units"]
    t = Spec("Rails", 4, 2, colors={"a": [1, 1, 1]})
    t.part("RailA", (-1.8, -0.36, 1), (3.9, 0.2, 0.4), "a")
    t.part("RailB", (1.8, -0.36, 1), (3.9, 0.2, 0.4), "a")
    t.part("SlatA", (0, 3, 1), (1, 1, 0.2), "a", rot=(0, 0, 30))
    t.part("SlatB", (1.1, 3, 1), (1, 1, 0.2), "a", rot=(0, 0, 30))
    t.part("Lid0", (6, 0, 1), (2, 0.8, 0.2), "a")
    t.part("Lid45", (6, 0, 1), (2, 0.8, 0.2), "a", rot=(0, 0, 45))
    assert t.coplanar_faces() == ["RailA / RailB", "Lid0 / Lid45"], t.coplanar_faces()
    for ex in EXPRESSIONS:
        f = Spec("Face", 10, 3, colors={k: [0, 0, 0] for k in ("fur", "white", "iris", "black", "red", "dark")})
        f.face(ex, (2, -3, 6), 2, 1.6, -3, (0, -4, 4), 1.4)
        assert not f.report()["missing_colors"], (ex, f.report())
    r = s.report()
    assert r["spec_parts"] == 3 + 3 * 3 + 1 + 4 + 8 and not r["missing_colors"], r
    print("self-check ok", r)
