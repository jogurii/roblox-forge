"""Worked example: five static props for one brick kit (crate, lantern, fence, rock, tree), sharing one palette.

python brick_props.py <out_folder>          then: forge_cli.py brick-kit <out_folder> <kit_out> --name TownKit
Design units with tile = 2; height_studs sets each prop's size next to a 5-stud player.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from brick_builder import Spec  # noqa: E402

PALETTE = {"wood": [0.72, 0.47, 0.27], "wood_dark": [0.47, 0.29, 0.17], "iron": [0.30, 0.32, 0.36],
           "stone": [0.62, 0.64, 0.66], "stone_dark": [0.46, 0.48, 0.51], "moss": [0.42, 0.66, 0.30],
           "leaf": [0.33, 0.70, 0.31], "leaf_dark": [0.22, 0.52, 0.24], "flame": [1.0, 0.72, 0.25],
           "paper": [0.96, 0.92, 0.82], "red": [0.80, 0.20, 0.18]}


def spec(name, units, studs_tall, note):
    return Spec(name, units_tall=units, height_studs=studs_tall, tile=2.0, colors=dict(PALETTE), note=note)


def crate():
    s = spec("Crate", 6.0, 3.0, "Wooden crate with dark corner posts and an iron band.")
    s.part("Box", (0, 0, 2.9), (5.6, 5.6, 5.4), "wood")
    for x in (-2.75, 2.75):
        for y in (-2.75, 2.75):
            s.part("Post", (x, y, 2.9), (0.9, 0.9, 5.8), "wood_dark", tiles=False)
    s.part("BandF", (0, -2.85, 2.9), (4.8, 0.3, 0.8), "iron", tiles=False)
    s.part("BandB", (0, 2.85, 2.9), (4.8, 0.3, 0.8), "iron", tiles=False)
    s.part("BandL", (2.85, 0, 2.9), (0.3, 4.8, 0.8), "iron", tiles=False, mirror=True)
    s.part("Lid", (0, 0, 5.95), (5.0, 5.0, 0.5), "wood", studs=True)
    return s


def lantern():
    s = spec("Lantern", 14.0, 7.0, "Shrine lantern: stone foot, wooden post, paper box with a warm Neon light.")
    s.part("Foot", (0, 0, 0.6), (4.4, 4.4, 1.2), "stone")
    s.part("FootTop", (0, 0, 1.5), (3.2, 3.2, 0.6), "stone_dark", tiles=False)
    s.part("Post", (0, 0, 5.0), (1.4, 1.4, 6.4), "wood_dark")
    s.part("Shelf", (0, 0, 8.4), (3.8, 3.8, 0.5), "wood_dark", tiles=False)
    for x in (-1.45, 1.45):
        for y in (-1.45, 1.45):
            s.part("Frame", (x, y, 10.0), (0.4, 0.4, 2.8), "wood_dark", tiles=False)
    s.part("Light", (0, 0, 10.0), (2.4, 2.4, 2.6), "flame", tiles=False, emit=2.0)
    for name, pos, size in (("PaperF", (0, -1.45, 10.0), (2.5, 0.15, 2.6)), ("PaperB", (0, 1.45, 10.0), (2.5, 0.15, 2.6)),
                            ("PaperL", (1.45, 0, 10.0), (0.15, 2.5, 2.6))):
        s.part(name, pos, size, "paper", tiles=False, mirror=name == "PaperL")
    s.part("Roof", (0, 0, 11.75), (4.6, 4.6, 0.7), "red")
    s.part("RoofTop", (0, 0, 13.0), (3.2, 3.2, 1.8), "red", shape="spike", tiles=False)
    return s


def fence():
    s = spec("Fence", 6.0, 3.0, "One 8-stud fence piece: two posts, two rails; tiles end to end.")
    for x in (-3.4, 3.4):
        s.part("Post", (x, 0, 2.6), (1.2, 1.2, 5.2), "wood_dark")
        s.part("Cap", (x, 0, 5.6), (1.2, 1.2, 0.8), "wood_dark", shape="spike", tiles=False)
    s.part("RailTop", (0, 0, 4.1), (6.0, 0.7, 0.9), "wood", tiles=False)
    s.part("RailLow", (0, 0, 1.9), (6.0, 0.7, 0.9), "wood", tiles=False)
    return s


def rock():
    s = spec("Rock", 6.0, 3.0, "Stepped boulder with a mossy top.")
    s.lump("Main", (0, 0, 2.1), (6.4, 5.2, 4.2), "stone")
    s.lump("Side", (2.6, 1.2, 1.4), (3.4, 3.2, 2.8), "stone_dark")
    s.lump("Front", (-1.8, -1.9, 1.0), (2.6, 2.2, 2.0), "stone_dark")
    s.part("Moss", (-0.3, -0.2, 4.35), (4.6, 3.6, 0.5), "moss", studs=True)
    return s


def tree():
    s = spec("Tree", 22.0, 11.0, "Chunky tree: stepped trunk and three stacked leaf blocks.")
    s.part("Root", (0, 0, 0.7), (3.4, 3.4, 1.4), "wood_dark")
    s.part("Trunk", (0, 0, 5.0), (2.4, 2.4, 7.4), "wood")
    s.part("Branch", (1.8, 0, 7.4), (2.0, 1.2, 1.2), "wood", rot=(0, -25, 0), tiles=False)
    s.lump("LeafLow", (0, 0, 11.0), (10.0, 10.0, 4.2), "leaf_dark")
    s.lump("LeafMid", (0.4, -0.3, 14.6), (8.0, 8.0, 3.6), "leaf")
    s.lump("LeafTop", (-0.2, 0.2, 17.8), (5.4, 5.4, 3.0), "leaf")
    s.part("Crown", (-0.2, 0.2, 19.6), (3.6, 3.6, 0.6), "leaf", studs=True)
    return s


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for make in (crate, lantern, fence, rock, tree):
        s = make()
        s.save(os.path.join(out, s.name.lower() + ".json"))
        print(s.name, s.report())
