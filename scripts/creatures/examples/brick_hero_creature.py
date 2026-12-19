"""Worked example: a hero creature (a many-tailed fox) measured from a turnaround sheet, built with brick_builder.

python brick_hero_creature.py <out.json> [expression]      expression: a name in brick_builder.EXPRESSIONS (default elegant)
Sheet fractions (0..1 of the sheet's box) are turned into design units: H = 24 units tall,
front width 1.049 H, side depth 1.131 H; fx: left to right in the front view, fy: snout to tail tip, fz: up.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from brick_builder import Spec, V, frame_rot  # noqa: E402

H = 24.0
X = lambda fx: (fx - 0.5) * 1.049 * H
Y = lambda fy: (fy - 0.45) * 1.131 * H
Z = lambda fz: fz * H

s = Spec("HeroCreature", units_tall=H, height_studs=6.5, tile=2.0, note="Many-tailed fox, measured from a turnaround sheet.",
         colors={"fur": [0.95, 0.95, 0.93], "shade": [0.85, 0.85, 0.84], "red": [0.78, 0.13, 0.16],
                 "dark": [0.5, 0.08, 0.11], "black": [0.1, 0.1, 0.1], "iris": [0.25, 0.12, 0.08],
                 "white": [1.0, 1.0, 0.97], "paper": [0.98, 0.95, 0.86]})

# body: chest, belly, rump, neck
s.lump("Chest", (0, -5.6, 9.6), (6.2, 5.0, 6.0), "fur")
s.lump("Belly", (0, -0.3, 9.5), (5.6, 9.0, 5.4), "fur")
s.lump("Rump", (0, 5.0, 9.7), (5.9, 4.8, 5.2), "fur")
s.lump("Neck", (0, -6.6, 12.6), (4.8, 3.8, 4.2), "fur")
s.part("BackStuds", (0, 0.2, 12.3), (2, 6, 0.4), "fur", studs=True)
s.part("ChestFluffMid", (0, -8.4, 7.6), (2.0, 1.6, 2.6), "fur", shape="spike", rot=[160, 0, 0], tiles=False)
s.part("ChestFluff", (1.5, -8.2, 8.1), (1.8, 1.5, 2.2), "fur", shape="spike", rot=[160, 0, 12], tiles=False, mirror=True)

# legs: shoulder or thigh, a bent chain down to the paw, paw with toes, elbow tuft
for side, name, top_c, top_s, pts, paw_y in (
        (1.9, "Front", (-4.8, 8.2), (2.9, 3.6, 3.6), [(-4.7, 7.6), (-4.5, 4.0), (-5.6, 1.4)], -6.1),
        (2.1, "Back", (5.2, 7.8), (3.1, 4.8, 5.0), [(4.6, 6.2), (7.4, 3.6), (6.2, 1.4)], 5.6)):
    g, gm = ("Leg_FL", "Leg_FR") if name == "Front" else ("Leg_BL", "Leg_BR")
    k = dict(mirror=True, group=g, group_m=gm)
    s.lump(f"Upper{name}", (side, *top_c), top_s, "fur", **k)
    s.chain(f"Lower{name}", [(side, y, z) for y, z in pts], [1.35, 1.2, 1.2], "fur", segs=3, overlap=1.5, **k)
    s.lump(f"Paw{name}", (side, paw_y, 0.7), (2.9, 3.6, 1.4), "fur", **k)
    for i, dx in enumerate((-0.85, 0.0, 0.85)):
        s.part(f"Toe{name}{i}", (side + dx, paw_y - 1.95, 0.45), (0.75, 0.6, 0.9), "shade", tiles=False, **k)
s.part("ElbowTuft", (2.3, -3.4, 5.9), (1.2, 1.2, 1.7), "fur", shape="spike", rot=frame_rot((0, 1, -0.35)), tiles=False,
       mirror=True, group="Leg_FL", group_m="Leg_FR")
s.part("ChestTuft", (2.4, -7.6, 9.4), (1.4, 1.4, 1.8), "fur", shape="spike", rot=frame_rot((0.5, -0.5, -0.7)), tiles=False, mirror=True)

# head
s.lump("Head", (0, -7.0, 14.7), (7.2, 6.4, 5.6), "fur", group="Head")
s.lump("Muzzle", (0, -10.6, 12.8), (3.4, 3.6, 2.2), "fur", group="Head")
s.part("Bridge", (0, -10.3, 14.4), (2.3, 3.0, 1.2), "fur", shape="wedge", group="Head")
s.part("Nose", (0, -12.45, 13.35), (1.3, 0.5, 0.8), "black", tiles=False, group="Head")
s.part("CheekFluff", (4.0, -7.8, 13.2), (1.8, 2.6, 2.8), "fur", shape="spike", rot=[0, 115, 0], tiles=False, mirror=True, group="Head")
s.part("CheekFluffLow", (3.4, -8.2, 12.1), (1.5, 2.0, 2.2), "fur", shape="spike", rot=[0, 140, 0], tiles=False, mirror=True, group="Head")
s.part("HeadStuds", (0, -6.2, 17.6), (2, 2, 0.4), "fur", studs=True, group="Head")
face = -10.2
STYLE = sys.argv[2] if len(sys.argv) > 2 else "elegant"
HEAD_POSE = s.face(STYLE, (2.4, face, 14.95), 2.4, 1.8, face, (0, -12.44, 12.35), 1.5)
s.part("FlameMark", (0, face - 0.08, 16.6), (0.6, 0.14, 1.5), "red", tiles=False, group="Head")
s.part("FlameSide", (0.8, face - 0.08, 16.45), (0.4, 0.14, 1.1), "red", rot=[0, 20, 0], tiles=False, mirror=True, group="Head")
s.part("CheekMark", (3.05, face - 0.08, 13.35), (1.3, 0.14, 0.3), "red", rot=[0, 14, 0], tiles=False, mirror=True, group="Head")
s.part("CheekMark2", (3.15, face - 0.08, 12.85), (0.9, 0.14, 0.26), "red", rot=[0, 14, 0], tiles=False, mirror=True, group="Head")
s.part("Ear", (2.9, -5.9, 18.9), (3.4, 1.8, 4.6), "fur", shape="spike", rot=[-12, 10, 0], tiles=False, mirror=True,
       group="Ear_L", group_m="Ear_R")
s.part("EarInner", (2.86, -6.75, 18.5), (2.2, 0.4, 3.4), "red", shape="spike", rot=[-12, 10, 0], tiles=False, mirror=True,
       group="Ear_L", group_m="Ear_R")

# shimenawa rope, charm and paper streamers
s.ring("Rope", (0, Y(0.27), Z(0.50)), (0, -0.49, 0.87), 3.75, 1.4, ["red", "white"], n=16, roll=40)
s.part("Cord", (0, -8.35, 9.7), (0.3, 0.3, 1.6), "dark", tiles=False)
s.part("CharmFrame", (0, -8.5, 7.35), (2.5, 0.3, 3.4), "red", tiles=False)
s.part("Charm", (0, -8.68, 7.35), (2.0, 0.2, 2.9), "paper", tiles=False)
s.part("CharmFlame", (0, -8.8, 7.55), (0.45, 0.1, 1.5), "red", tiles=False)
s.part("CharmFlameSide", (0.45, -8.8, 7.3), (0.28, 0.1, 0.95), "red", rot=[0, 18, 0], tiles=False, mirror=True)
for i, (dx, z) in enumerate(((0, 8.7), (0.45, 7.9), (0, 7.1))):
    s.part(f"Shide{i}", (1.75 + dx, -8.45, z), (0.8, 0.15, 0.85), "white", tiles=False, mirror=True)

# nine tails, all the same length, fanned evenly and split into two depth layers so none hide behind another.
# (angle from straight up in the front view, how far it leans back, layer group)
root = V(0, 6.6, 11.0)
TAIL_LEN = 14.6
tails = [(0, 0.5, "Tail0", False, 1.0), (24, 0.85, "Tail1", True, 1.0), (46, 0.45, "Tail2", True, 1.0),
         (69, 0.8, "Tail3", True, 0.95), (93, 0.45, "Tail4", True, 0.9)]
for ang, back, g, mir, k_len in tails:
    a = math.radians(ang)
    d = V(math.sin(a), back, math.cos(a)).norm()
    start = root + V(math.sin(a) * 0.8, 0, math.cos(a) * 0.5)
    tip = start + d * TAIL_LEN * k_len
    sag = -1.8 if ang > 80 else (-0.6 if ang > 60 else 0.0)
    mid = (start + tip) * 0.5 + V(0, 0, sag)
    s.chain(g, [start, mid, tip], [0.9, 1.6, 1.95, 1.95, 1.5], "fur", segs=6, bands=[(0.7, "red")], tip="red",
            teeth=5, flat=0.85, overlap=1.3, round_frac=0.12, group=g, mirror=mir, group_m=g + "_R" if mir else None)
s.lump("TailRoot", (0, 6.6, 11.0), (3.2, 2.8, 3.0), "fur", group="Tail0")

s.pivots = {"Body": [0, 0, 9.5], "Head": [0, -6.4, 12.4], "Mouth": [0, -12.4, 12.4],
            "Ear_L": [2.6, -6.0, 17.0], "Ear_R": [-2.6, -6.0, 17.0],
            "Leg_FL": [1.9, -4.8, 9.4], "Leg_FR": [-1.9, -4.8, 9.4], "Leg_BL": [2.1, 5.2, 9.6], "Leg_BR": [-2.1, 5.2, 9.6]}
for g in ["Tail0"] + [f"Tail{i}" for i in range(1, 5)] + [f"Tail{i}_R" for i in range(1, 5)]:
    s.pivots[g] = list(root)
if any(HEAD_POSE):
    s.pose_groups(["Head", "Mouth", "Ear_L", "Ear_R"], s.pivots["Head"], HEAD_POSE)
s.save(sys.argv[1])
print(json.dumps(s.report()))
