"""Worked example: five static props for one brick kit (crate stack, stone lantern, fence, rock cluster, barrel).

python brick_props.py <out_folder>          then: forge_cli.py brick-kit <out_folder> <kit_out> --tiling
One design unit is one stud and one panel (tile = 1), so sizes read straight against a 5-stud player.
What makes a prop look finished at the same triangle cost: real size next to the player, blocks turned a few
degrees instead of stacked square, two or three shades per material, and small accents (moss, pebbles, rope).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from brick_builder import Spec  # noqa: E402

PALETTE = {
    "wood": [0.80, 0.56, 0.33], "woodl": [0.90, 0.70, 0.45], "woodd": [0.58, 0.38, 0.21],
    "iron": [0.33, 0.35, 0.40], "ironl": [0.50, 0.53, 0.58],
    "rock": [0.68, 0.68, 0.73], "rockl": [0.82, 0.82, 0.86], "rockd": [0.52, 0.52, 0.59],
    "moss": [0.47, 0.76, 0.36], "mossd": [0.30, 0.60, 0.30], "grass": [0.40, 0.82, 0.38],
    "rope": [0.86, 0.76, 0.58], "paper": [0.99, 0.94, 0.82], "flame": [1.0, 0.74, 0.30],
    "roof": [0.80, 0.22, 0.20], "roofd": [0.62, 0.15, 0.15], "pink": [1.0, 0.55, 0.76], "yellow": [1.0, 0.86, 0.25],
}


def spec(name, tall, note):
    return Spec(name, units_tall=tall, height_studs=tall, tile=1.0, colors=dict(PALETTE), note=note)


def pebbles(s, spots, color="rockd"):
    for i, (x, y, w, turn) in enumerate(spots):
        s.part(f"Peb{i}", (x, y, w * 0.4), (w, w * 0.85, w * 0.8), color, rot=(0, 0, turn), tiles=False)


def tuft(s, name, x, y, h=0.9):
    for i, (dx, lean, c) in enumerate(((-0.18, -14, "grass"), (0.0, 4, "moss"), (0.2, 16, "grass"))):
        s.part(f"{name}{i}", (x + dx, y, h * 0.45), (0.18, 0.18, h * (0.8 + 0.15 * i)), c, rot=(0, lean, 0), tiles=False)


def crate_box(s, name, cx, cy, z0, w, turn, body="wood"):
    """A crate: panelled body, dark corner posts, rim, lid slats and a diagonal brace on the front."""
    h = w
    s.part(name, (cx, cy, z0 + h / 2), (w, w, h), body, rot=(0, 0, turn))
    import math
    t = math.radians(turn)
    rot = lambda x, y: (cx + x * math.cos(t) - y * math.sin(t), cy + x * math.sin(t) + y * math.cos(t))
    e = w / 2
    for i, (x, y) in enumerate(((-e, -e), (e, -e), (e, e), (-e, e))):
        px, py = rot(x, y)
        s.part(f"{name}Post{i}", (px, py, z0 + h / 2), (0.32, 0.32, h + 0.06), "woodd", rot=(0, 0, turn), tiles=False)
    for i, z in enumerate((z0 + 0.14, z0 + h - 0.14)):
        s.part(f"{name}Rim{i}", (cx, cy, z), (w + 0.1, w + 0.1, 0.24), "woodd", rot=(0, 0, turn), tiles=False)
    fx, fy = rot(0, -e - 0.05)
    s.part(f"{name}Brace", (fx, fy, z0 + h / 2), (w * 1.18, 0.14, 0.26), "woodl", rot=(0, 45, turn), tiles=False)
    for i in range(3):
        sx, sy = rot(-w / 3 + i * w / 3, 0)
        s.part(f"{name}Slat{i}", (sx, sy, z0 + h + 0.06), (w / 3 - 0.08, w - 0.2, 0.12),
               ("woodl", "wood", "woodl")[i], rot=(0, 0, turn), tiles=False)


def crates():
    s = spec("CrateStack", 4.9, "Two turned crates, a rope round the big one, a sack wedge and pebbles.")
    crate_box(s, "Big", 0, 0, 0, 2.7, 6)
    crate_box(s, "Small", 0.25, 0.15, 2.82, 1.9, -15, body="woodl")
    s.part("RopeA", (0, -0.02, 1.1), (2.86, 2.86, 0.16), "rope", rot=(0, 0, 6), tiles=False)
    s.part("RopeKnot", (1.0, -1.5, 1.1), (0.34, 0.22, 0.34), "rope", rot=(0, 0, 6), tiles=False)
    s.part("Sack", (-1.95, -0.35, 0.55), (1.1, 1.3, 1.1), "rope", rot=(0, 0, -20))
    s.part("SackTop", (-1.95, -0.35, 1.25), (0.7, 0.8, 0.45), "rope", shape="wedge", rot=(0, 0, 70), tiles=False)
    s.part("SackTie", (-1.95, -0.35, 1.08), (0.8, 0.9, 0.12), "woodd", rot=(0, 0, -20), tiles=False)
    pebbles(s, ((1.75, -1.2, 0.42, 20), (-1.0, -1.75, 0.34, -10), (1.6, 1.3, 0.3, 40)))
    tuft(s, "Tuft", -1.5, 1.35)
    return s


def lantern():
    s = spec("StoneLantern", 5.6, "Stone shrine lantern: stepped base, warm Neon light behind paper, red roof.")
    s.part("Base", (0, 0, 0.3), (2.6, 2.6, 0.6), "rockd", rot=(0, 0, 4))
    s.part("Base2", (0, 0, 0.8), (1.9, 1.9, 0.45), "rock", rot=(0, 0, -3))
    s.part("Pillar", (0, 0, 1.95), (0.95, 0.95, 1.9), "rockl", rot=(0, 0, 2))
    s.part("PillarBand", (0, 0, 2.3), (1.1, 1.1, 0.18), "rockd", rot=(0, 0, 2), tiles=False)
    s.part("Shelf", (0, 0, 3.0), (1.9, 1.9, 0.3), "rockd", rot=(0, 0, 2), tiles=False)
    s.part("Shelf2", (0, 0, 3.12), (1.75, 1.75, 0.22), "rockl", tiles=False)
    s.part("Light", (0, 0, 3.75), (1.05, 1.05, 1.05), "flame", tiles=False, emit=2.0)
    for i, (x, y, sx, sy) in enumerate(((0, -0.58, 1.1, 0.08), (0, 0.58, 1.1, 0.08), (0.58, 0, 0.08, 1.1))):
        s.part(f"Paper{i}", (x, y, 3.75), (sx, sy, 1.1), "paper", tiles=False, mirror=i == 2)
    for x in (-0.6, 0.6):
        for y in (-0.6, 0.6):
            s.part("Frame", (x, y, 3.75), (0.17, 0.17, 1.2), "woodd", tiles=False)
    s.part("Lintel", (0, 0, 4.4), (1.5, 1.5, 0.16), "woodd", tiles=False)
    s.part("Roof", (0, 0, 4.62), (2.6, 2.6, 0.3), "roof", rot=(0, 0, 45))
    s.part("RoofRise", (0, 0, 5.05), (2.0, 2.0, 0.6), "roofd", shape="spike", rot=(0, 0, 45), tiles=False)
    s.part("Knob", (0, 0, 5.45), (0.3, 0.3, 0.3), "roof", tiles=False)
    s.part("Moss", (-0.55, -0.35, 0.65), (1.1, 0.9, 0.16), "moss", rot=(0, 0, 12), studs=True, tiles=False)
    s.part("Moss2", (0.75, 0.6, 1.08), (0.6, 0.5, 0.12), "mossd", rot=(0, 0, -8), tiles=False)
    pebbles(s, ((1.55, -0.9, 0.4, 15), (-1.5, 0.95, 0.33, -25), (1.2, 1.45, 0.28, 5)))
    tuft(s, "Tuft", -1.45, -1.1, 0.8)
    return s


def fence():
    s = spec("ShrineFence", 3.5, "8-stud fence bay: three slightly leaning posts, planks in two tints, a vine.")
    posts = ((-3.75, 0, 3.1, -2), (0.05, 0.04, 3.3, 1.5), (3.8, -0.03, 3.0, 3))
    for i, (x, y, h, lean) in enumerate(posts):
        s.part(f"Post{i}", (x, y, h / 2), (0.62, 0.62, h), "woodd", rot=(0, lean, 0))
        s.part(f"Cap{i}", (x + lean * 0.01, y, h + 0.18), (0.78, 0.78, 0.36), "roof", rot=(0, lean, 0), tiles=False)
    for b, (x0, x1) in enumerate(((-3.75, 0.05), (0.05, 3.8))):
        mid, ln = (x0 + x1) / 2, x1 - x0 - 0.2
        for r, (z, tilt, col) in enumerate(((1.0, 1.2, "wood"), (2.2, -1.4, "woodl"))):
            s.part(f"Rail{b}{r}", (mid, -0.36, z + 0.05 * b), (ln, 0.2, 0.42), col, rot=(0, tilt + b, 0))
        for k in range(4):
            px = x0 + 0.65 + k * (x1 - x0 - 1.3) / 3
            s.part(f"Picket{b}{k}", (px, -0.24, 1.35 + 0.08 * (k % 2)), (0.36, 0.14, 2.0 + 0.16 * (k % 2)),
                   ("woodl", "wood")[(k + b) % 2], tiles=False)
            s.part(f"PicketTip{b}{k}", (px, -0.24, 2.47 + 0.16 * (k % 2)), (0.36, 0.14, 0.3),
                   ("woodl", "wood")[(k + b) % 2], shape="spike", tiles=False)
    for i, (dz, dx) in enumerate(((0.6, 0.0), (1.2, 0.18), (1.8, -0.1), (2.4, 0.12))):
        s.part(f"Vine{i}", (0.05 + dx, -0.42, dz), (0.34, 0.22, 0.34), ("moss", "mossd")[i % 2], rot=(0, 0, 20 * i),
               tiles=False)
    s.part("Leaf", (0.35, -0.5, 2.0), (0.3, 0.12, 0.2), "grass", shape="wedge", rot=(0, 30, 0), tiles=False)
    tuft(s, "TuftA", -3.3, -0.55, 0.8)
    tuft(s, "TuftB", 3.35, -0.5, 0.7)
    s.part("Flower", (-1.9, -0.6, 0.5), (0.3, 0.3, 0.14), "pink", rot=(0, 0, 45), tiles=False)
    s.part("FlowerStem", (-1.9, -0.6, 0.25), (0.08, 0.08, 0.5), "mossd", tiles=False)
    return s


def rocks():
    s = spec("RockCluster", 3.9, "Big boulder, a smaller one leaning on it, mossy top, pebbles and flowers.")
    s.part("Main", (0, 0, 1.1), (3.3, 2.9, 2.2), "rock", rot=(0, 0, 12))
    s.part("MainTop", (0.15, 0.15, 2.55), (2.5, 2.2, 0.9), "rockl", rot=(0, 0, -8))
    s.part("Crown", (0.45, 0.35, 3.25), (1.3, 1.1, 0.5), "rockl", rot=(0, 0, 22))
    s.part("Side", (2.35, 0.7, 0.85), (2.4, 2.2, 1.7), "rockd", rot=(0, 0, -20))
    s.part("SideTop", (2.45, 0.75, 1.85), (1.6, 1.5, 0.4), "rock", rot=(0, 0, 4), tiles=False)
    s.part("Lean", (-2.2, 0.5, 0.75), (2.0, 1.8, 1.5), "rock", rot=(0, -10, 25))
    s.part("Small", (1.0, -1.75, 0.45), (1.2, 1.0, 0.9), "rockl", rot=(0, 0, 35))
    s.part("Crack", (-0.5, -1.55, 1.3), (0.12, 0.1, 1.2), "rockd", rot=(0, 18, 12), tiles=False)
    s.part("Moss", (0.0, 0.1, 3.05), (2.0, 1.6, 0.2), "moss", rot=(0, 0, -8), studs=True, tiles=False)
    s.part("MossDrip", (-0.6, -1.0, 2.65), (0.5, 0.18, 0.7), "mossd", rot=(0, 0, -8), tiles=False)
    s.part("MossSide", (2.5, 0.8, 2.1), (1.0, 0.8, 0.14), "mossd", rot=(0, 0, 4), tiles=False)
    pebbles(s, ((1.95, -1.7, 0.5, 25), (-1.3, -2.1, 0.4, -15), (3.9, -0.4, 0.36, 40), (-3.5, -0.6, 0.3, 10)))
    for i, (x, y, c) in enumerate(((-0.6, -2.05, "yellow"), (1.1, -2.1, "pink"))):
        s.part(f"FlowerStem{i}", (x, y, 0.3), (0.08, 0.08, 0.6), "mossd", tiles=False)
        s.part(f"Flower{i}", (x, y, 0.62), (0.3, 0.3, 0.14), c, rot=(0, 0, 45), tiles=False)
    tuft(s, "Tuft", -2.2, -1.6, 0.85)
    return s


def octagon(s, name, pos, width, height, color, turn=0.0, tiles=True, top=False):
    """Eight-sided block: four width x 0.414 width bars at 0, 45, 90 and 135 degrees. The bars leave small notches
    at the corners, hidden from the side; top=True fills them with two turned squares for a face seen from above."""
    # every piece a hair taller than the last: tops in one plane z-fight in Roblox and render black here
    for k, a in enumerate((0, 45, 90, 135)):
        s.part(f"{name}_{k}", pos, (width, width * 0.414, height + 0.012 * k), color, rot=(0, 0, a + turn),
               tiles=tiles and k % 2 == 0)
    if top:
        for k, a in enumerate((22.5, 67.5)):
            s.part(f"{name}_fill{k}", pos, (width * 0.765, width * 0.765, height + 0.012 * (4 + k)), color,
                   rot=(0, 0, a + turn), tiles=False)


def barrel():
    s = spec("Barrel", 3.3, "Eight-sided barrel with iron hoops and a studded lid, a tipped bucket beside it.")
    for i, (z, h, w) in enumerate(((0.55, 1.1, 2.0), (1.55, 0.9, 2.2), (2.5, 1.0, 2.0))):
        octagon(s, f"Stave{i}", (0, 0, z), w, h, ("wood", "woodl", "wood")[i], turn=3)
    for i, (z, w) in enumerate(((0.35, 2.08), (1.55, 2.3), (2.75, 2.08))):
        octagon(s, f"Hoop{i}", (0, 0, z), w, 0.2, "iron", turn=3, tiles=False)
    octagon(s, "Lid", (0, 0, 3.05), 1.7, 0.14, "woodd", turn=3, tiles=False, top=True)
    s.part("LidCap", (0, 0, 3.17), (0.9, 0.9, 0.12), "wood", studs=True, tiles=False)
    s.part("Tap", (0, -0.98, 0.9), (0.22, 0.3, 0.22), "ironl", tiles=False)
    s.part("Bucket", (1.75, -0.6, 0.45), (0.9, 1.0, 0.9), "woodl", rot=(70, 0, 25))
    s.part("BucketBand", (1.75, -0.6, 0.45), (0.94, 0.3, 0.94), "iron", rot=(70, 0, 25), tiles=False)
    pebbles(s, ((-1.4, -0.9, 0.36, 30), (1.3, 1.1, 0.3, -20)))
    tuft(s, "Tuft", -1.2, 0.9, 0.75)
    return s


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for make in (crates, lantern, fence, rocks, barrel):
        s = make()
        s.save(os.path.join(out, s.name.lower() + ".json"))
        print(s.name, s.report())
