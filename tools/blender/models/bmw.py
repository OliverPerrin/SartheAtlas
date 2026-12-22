"""BMW M Hybrid V8.

What makes it an M Hybrid V8: two enormous angular kidneys, outlined and joined
at the middle of a blunt nose; sunken lamps, slanted bars of light above a block
of small lenses; tall slab wings with square windows over the tyres; a box
section scoop on the roof and a long fin; an intake standing open at the front
of each rear wing; and a tail cut away in a deep V, crossed by thin red lines.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from kit import parts, wheels
from kit.build import Body
from kit.shapes2d import half_smooth, inset, oval, rounded, smooth, stroke, sym, through
from kit.surface import Surface

L = 5.1
FA, RA, R = 1.08, 4.228, 0.355

SPEC = {
    "id": "bmw",
    "L": L,
    "axles": (FA, RA),
    "wheel": (R, 0.78),
    "tris": 9800,
    "sigma": 0.024,
    "outline": [(0.118, 0), (0.134, 0.07), (0.152, 0.15), (0.177, 0.27), (0.202, 0.4), (0.225, 0.52), (0.246, 0.61), (0.27, 0.68), (0.31, 0.755), (0.37, 0.82), (0.45, 0.873), (0.55, 0.918), (0.65, 0.947), (0.78, 0.968), (0.95, 0.98), (1.1, 0.985), (1.35, 0.983), (1.48, 0.972), (1.58, 0.957), (1.75, 0.955), (2.0, 0.956), (2.6, 0.957), (3.0, 0.96), (3.3, 0.967), (3.45, 0.98), (3.6, 0.992), (3.9, 1.0), (4.3, 1.0), (4.6, 0.992), (4.8, 0.985), (4.93, 0.978), (4.968, 0.955), (4.976, 0.88), (4.98, 0.5), (4.98, 0.1), (4.98, 0)],
    "outline_sigma": 0.01,
    "tip": 0.1,
    "lower": [
        {"name": "hem", "inset": [(("f", 0), -0.01), (("f", 0.2), -0.035), (("f", 0.5), -0.055), (("f", 0.7), -0.06), (("f", 0.82), -0.06), (("f", 0.9), -0.035), (0.62, -0.01), (0.78, 0.004), (1.5, 0.005), (4.6, 0.012), (4.9, 0.012), (("r", 0), 0.0)], "y": [(("f", 0), 0.165), (0.7, 0.15), (1.5, 0.155), (4.0, 0.155), (4.5, 0.19), (4.9, 0.195), (("r", 0), 0.2)]},
        {"name": "low", "inset": [(("f", 0), -0.012), (("f", 0.2), -0.042), (("f", 0.5), -0.065), (("f", 0.7), -0.07), (("f", 0.82), -0.07), (("f", 0.9), -0.04), (0.62, -0.012), (0.78, 0.0), (4.6, 0.003), (("r", 0), 0.0)], "y": [(("f", 0), 0.265), (0.7, 0.27), (2.2, 0.25), (3.3, 0.25), (4.2, 0.28), (4.6, 0.32), (("r", 0), 0.32)]},
        {"name": "mid", "inset": [(("f", 0), -0.01), (("f", 0.2), -0.022), (("f", 0.5), -0.035), (("f", 0.82), -0.037), (("f", 0.9), -0.022), (0.65, 0.0), (("r", 0), 0.0)], "y": [(("f", 0), 0.36), (("f", 0.5), 0.385), (("f", 0.8), 0.395), (0.6, 0.45), (1.0, 0.48), (1.6, 0.42), (2.0, 0.36), (2.4, 0.345), (3.2, 0.345), (3.5, 0.42), (4.2, 0.5), (4.6, 0.45), (4.9, 0.44), (("r", 0.8), 0.42), (("r", 0.6), 0.38), (("r", 0), 0.4)], "sharp": [(2.15, 0), (2.4, 0.7), (3.2, 0.7), (3.4, 0)]},
        {"name": "shoulder", "inset": 0.0, "y": [(("f", 0), 0.445), (("f", 0.1), 0.474), (("f", 0.25), 0.5), (("f", 0.48), 0.532), (("f", 0.6), 0.527), (("f", 0.7), 0.517), (("f", 0.76), 0.537), (("f", 0.82), 0.576), (("f", 0.87), 0.608), (0.55, 0.637), (0.65, 0.66), (0.8, 0.69), (1.0, 0.708), (1.3, 0.7), (1.5, 0.68), (1.63, 0.6), (1.8, 0.548), (2.2, 0.545), (3.1, 0.545), (3.3, 0.55), (3.6, 0.57), (3.74, 0.62), (3.86, 0.7), (4.0, 0.71), (4.3, 0.712), (4.5, 0.68), (4.7, 0.62), (4.85, 0.588), (("r", 0.92), 0.6), (("r", 0.86), 0.612), (("r", 0.8), 0.6), (("r", 0.72), 0.51), (("r", 0.64), 0.42), (("r", 0.42), 0.448), (("r", 0.28), 0.48), (("r", 0), 0.488)], "sharp": [(("f", 0), 0.6), (("f", 0.72), 0.6), (0.5, 0.0), (4.9, 0.0), (("r", 0.9), 0.5), (("r", 0), 0.5)]},
    ],
    "upper": [
        {"name": "crown", "z": [(0, 0.6), (0.3, 0.7), (0.38, 0.79), (0.5, 0.865), (0.65, 0.91), (0.8, 0.93), (1.0, 0.942), (1.3, 0.942), (1.6, 0.93), (1.75, 0.915), (2.0, 0.912), (3.2, 0.917), (3.4, 0.925), (3.6, 0.945), (4.0, 0.955), (4.4, 0.95), (4.7, 0.945), (5.0, 0.935)], "y": [(0.11, 0.445), (0.2, 0.505), (0.24, 0.525), (0.28, 0.545), (0.35, 0.58), (0.45, 0.628), (0.55, 0.662), (0.65, 0.698), (0.8, 0.742), (0.9, 0.76), (1.0, 0.768), (1.1, 0.771), (1.3, 0.76), (1.45, 0.742), (1.54, 0.72), (1.64, 0.665), (1.74, 0.615), (1.9, 0.603), (2.5, 0.602), (3.3, 0.603), (3.55, 0.607), (3.7, 0.63), (3.86, 0.768), (3.95, 0.775), (4.2, 0.783), (4.35, 0.773), (4.5, 0.742), (4.6, 0.708), (4.7, 0.662), (4.8, 0.628), (4.95, 0.615)], "sharp": [(0.6, 0), (0.9, 0.5), (1.5, 0.5), (1.7, 0.3), (3.6, 0.3), (3.9, 0.5), (4.4, 0.5), (4.7, 0)]},
        {"name": "top", "z": [(0, 0.5), (0.3, 0.58), (0.4, 0.62), (0.6, 0.645), (1.1, 0.655), (1.5, 0.67), (1.7, 0.76), (2.0, 0.79), (3.1, 0.79), (3.4, 0.78), (3.6, 0.74), (3.9, 0.67), (4.2, 0.66), (4.5, 0.7), (4.7, 0.8), (5.0, 0.83)], "y": [(0.11, 0.445), (0.2, 0.505), (0.24, 0.525), (0.28, 0.548), (0.35, 0.585), (0.45, 0.632), (0.55, 0.668), (0.65, 0.704), (0.8, 0.75), (0.95, 0.775), (1.1, 0.782), (1.3, 0.776), (1.45, 0.757), (1.54, 0.735), (1.64, 0.69), (1.76, 0.628), (1.9, 0.613), (2.5, 0.612), (3.2, 0.613), (3.55, 0.615), (3.7, 0.64), (3.86, 0.766), (3.95, 0.777), (4.2, 0.788), (4.35, 0.772), (4.5, 0.712), (4.6, 0.665), (4.7, 0.64), (4.8, 0.622), (4.95, 0.605)], "sharp": [(0.6, 0), (0.9, 0.75), (1.5, 0.75), (1.7, 0.2), (3.6, 0.2), (3.9, 0.75), (4.3, 0.75), (4.6, 0)]},
        {"name": "valley", "z": [(0, 0.4), (0.4, 0.5), (0.6, 0.54), (0.8, 0.57), (1.1, 0.59), (1.5, 0.6), (1.7, 0.65), (2.0, 0.64), (3.0, 0.63), (3.3, 0.65), (3.5, 0.69), (3.7, 0.64), (3.9, 0.605), (4.2, 0.585), (4.5, 0.6), (4.7, 0.655), (5.0, 0.7)], "y": [(0.11, 0.445), (0.2, 0.5), (0.24, 0.518), (0.28, 0.532), (0.35, 0.558), (0.45, 0.595), (0.55, 0.63), (0.65, 0.665), (0.8, 0.71), (0.95, 0.735), (1.1, 0.742), (1.3, 0.735), (1.45, 0.717), (1.6, 0.69), (1.7, 0.655), (1.8, 0.625), (1.95, 0.618), (2.5, 0.617), (3.2, 0.62), (3.5, 0.63), (3.65, 0.655), (3.78, 0.71), (3.92, 0.757), (4.1, 0.765), (4.3, 0.74), (4.5, 0.65), (4.7, 0.55), (4.85, 0.505), (5.0, 0.49)]},
        {"name": "hip", "z": [(0, 0.3), (0.4, 0.42), (0.7, 0.48), (1.1, 0.53), (1.5, 0.55), (1.7, 0.545), (1.9, 0.53), (2.4, 0.52), (2.7, 0.5), (2.9, 0.46), (3.1, 0.44), (3.3, 0.5), (3.6, 0.58), (3.9, 0.56), (4.2, 0.545), (4.5, 0.55), (4.7, 0.59), (5.0, 0.63)], "y": [(0.11, 0.445), (0.2, 0.488), (0.24, 0.507), (0.3, 0.525), (0.4, 0.546), (0.5, 0.567), (0.7, 0.605), (0.9, 0.628), (1.1, 0.64), (1.3, 0.643), (1.5, 0.64), (1.7, 0.628), (1.9, 0.622), (2.4, 0.622), (2.8, 0.625), (3.1, 0.63), (3.3, 0.632), (3.6, 0.628), (3.9, 0.615), (4.2, 0.59), (4.5, 0.525), (4.7, 0.46), (4.85, 0.43), (5.0, 0.418)]},
        {"name": "pane", "z": [(0, 0.23), (0.7, 0.35), (1.1, 0.4), (1.3, 0.412), (1.5, 0.428), (1.7, 0.447), (1.9, 0.462), (2.3, 0.473), (2.6, 0.457), (2.9, 0.38), (3.1, 0.345), (3.4, 0.34), (3.8, 0.34), (4.2, 0.36), (4.6, 0.4), (5.0, 0.42)], "y": [(0.11, 0.445), (0.2, 0.478), (0.24, 0.494), (0.3, 0.513), (0.4, 0.537), (0.5, 0.558), (0.7, 0.598), (0.9, 0.627), (1.1, 0.648), (1.3, 0.662), (1.5, 0.675), (1.6, 0.685), (1.7, 0.7), (1.9, 0.718), (2.3, 0.722), (2.6, 0.722), (2.9, 0.725), (3.1, 0.72), (3.4, 0.685), (3.7, 0.65), (4.0, 0.615), (4.3, 0.567), (4.6, 0.503), (4.8, 0.463), (5.0, 0.445)]},
        {"name": "rail", "z": [(0, 0.15), (0.9, 0.23), (1.2, 0.285), (1.4, 0.325), (1.6, 0.364), (1.8, 0.387), (2.0, 0.405), (2.3, 0.42), (2.6, 0.408), (2.8, 0.357), (3.0, 0.308), (3.2, 0.265), (3.5, 0.24), (3.8, 0.22), (4.2, 0.22), (5.0, 0.28)], "y": [(0.11, 0.445), (0.15, 0.457), (0.2, 0.468), (0.3, 0.498), (0.5, 0.549), (0.7, 0.592), (0.9, 0.624), (1.1, 0.65), (1.2, 0.663), (1.3, 0.685), (1.4, 0.712), (1.5, 0.745), (1.6, 0.78), (1.7, 0.815), (1.8, 0.842), (1.9, 0.86), (2.1, 0.872), (2.3, 0.875), (2.6, 0.87), (2.8, 0.86), (3.0, 0.838), (3.2, 0.8), (3.5, 0.74), (3.8, 0.685), (4.2, 0.6), (4.5, 0.535), (4.8, 0.487), (5.0, 0.475)]},
        {"name": "roof", "z": [(0, 0.08), (0.9, 0.12), (1.2, 0.17), (1.4, 0.215), (1.6, 0.26), (1.8, 0.295), (2.0, 0.322), (2.3, 0.343), (2.6, 0.328), (2.8, 0.272), (3.0, 0.218), (3.2, 0.175), (3.5, 0.14), (3.8, 0.12), (5.0, 0.14)], "y": [(0.11, 0.445), (0.15, 0.457), (0.2, 0.466), (0.3, 0.495), (0.5, 0.545), (0.7, 0.589), (0.9, 0.621), (1.1, 0.65), (1.2, 0.672), (1.3, 0.71), (1.4, 0.76), (1.5, 0.81), (1.6, 0.857), (1.7, 0.902), (1.8, 0.94), (1.9, 0.967), (2.0, 0.985), (2.2, 1.0), (2.4, 1.0), (2.6, 0.992), (2.8, 0.97), (3.0, 0.93), (3.2, 0.868), (3.5, 0.79), (3.8, 0.72), (4.2, 0.615), (4.5, 0.545), (4.8, 0.495), (5.0, 0.486)]},
        {"name": "centre", "z": [(0, 0)], "y": [(0.11, 0.445), (0.15, 0.457), (0.2, 0.465), (0.3, 0.494), (0.5, 0.544), (0.7, 0.588), (0.9, 0.62), (1.1, 0.65), (1.2, 0.678), (1.28, 0.715), (1.35, 0.757), (1.4, 0.79), (1.5, 0.85), (1.6, 0.902), (1.7, 0.948), (1.8, 0.993), (1.9, 1.03), (2.0, 1.054), (2.1, 1.07), (2.2, 1.076), (2.4, 1.072), (2.6, 1.06), (2.8, 1.035), (3.0, 0.995), (3.2, 0.93), (3.4, 0.872), (3.6, 0.818), (3.8, 0.765), (4.0, 0.705), (4.2, 0.645), (4.4, 0.588), (4.6, 0.54), (4.8, 0.502), (5.0, 0.487)]},
    ],
}


def build(detail=1.0, shell_only=False):
    body = Body(SPEC, detail)
    if not shell_only:
        details(body)
    wheels.tyre(body.kit, R, 0.34)
    wheels.rim(body.kit, w=0.34, style="plain", count=10, dish=0.05, width=0.024)
    wheels.brake(body.kit, carbon=True)
    return body.finish()


# The outer panel of the front wing, standing proud of the sidepod behind it.
FENDER = {
    "outline": [(0.118, 0), (0.134, 0.07), (0.152, 0.15), (0.177, 0.27), (0.202, 0.4), (0.225, 0.52), (0.246, 0.61), (0.27, 0.68), (0.31, 0.755), (0.37, 0.82), (0.45, 0.873), (0.55, 0.918), (0.65, 0.947), (0.78, 0.968), (0.95, 0.98), (1.1, 0.985), (1.35, 0.983), (1.6, 0.979), (1.8, 0.973), (4.93, 0.978), (4.968, 0.955), (4.976, 0.88), (4.98, 0.5), (4.98, 0.1), (4.98, 0)],
    "shoulder": {"y": [(1.0, 0.708), (1.3, 0.7), (1.6, 0.688), (2.0, 0.65)]},
    "crown": {"z": [(1.0, 0.942), (2.0, 0.93)], "y": [(1.0, 0.768), (1.1, 0.771), (1.3, 0.76), (1.45, 0.745), (1.6, 0.728), (1.75, 0.7), (2.0, 0.65)]},
    "top": {"y": [(1.0, 0.776), (1.3, 0.776), (1.45, 0.757), (1.6, 0.735), (1.75, 0.705), (2.0, 0.65)]},
}
# The hood of the rear wing, whose front edge forms the mouth of an intake.
HOOD = {
    "shoulder": {"y": [(3.2, 0.655), (3.5, 0.68), (3.8, 0.7), (4.0, 0.71), (4.3, 0.712)]},
    "crown": {"y": [(3.2, 0.7), (3.45, 0.735), (3.6, 0.757), (3.86, 0.769), (3.95, 0.775), (4.2, 0.783)], "sharp": 0.4},
    "top": {"y": [(3.2, 0.7), (3.45, 0.738), (3.6, 0.759), (3.86, 0.768), (3.95, 0.777), (4.2, 0.788)], "sharp": 0.5},
    "valley": {"y": [(3.2, 0.7), (3.45, 0.7), (3.6, 0.718), (3.8, 0.742), (3.92, 0.757), (4.1, 0.765)]},
}
KIDNEY = [(0.033, 0.342), (0.033, 0.398), (0.054, 0.428), (0.125, 0.466), (0.29, 0.493), (0.47, 0.517), (0.55, 0.514), (0.68, 0.492), (0.625, 0.35), (0.597, 0.303), (0.553, 0.28), (0.34, 0.268), (0.095, 0.257)]
# Lamp points, placed by front view (z, y) or side view (s, y).
POCKET = [("f", 0.712, 0.325), ("f", 0.738, 0.415), ("f", 0.762, 0.445), ("f", 0.808, 0.582), ("s", 0.688, 0.655), ("s", 0.612, 0.465), ("s", 0.545, 0.315), ("f", 0.875, 0.283), ("f", 0.78, 0.262), ("f", 0.738, 0.278)]


def details(b):
    k = b.kit
    _nose(b)
    # Front wheel: plain opening, square window over the tyre.
    front = [(0.716, 0.05), (0.708, 0.15), (0.698, 0.25), (0.698, 0.4), (0.718, 0.5), (0.765, 0.59), (0.835, 0.667), (0.92, 0.716), (1.0, 0.736), (1.1, 0.739), (1.2, 0.718), (1.29, 0.66), (1.37, 0.57), (1.425, 0.46), (1.452, 0.35), (1.458, 0.25), (1.455, 0.05)]
    b.arch(FA, R, 0.38, poly=through(front, 3), z0=0.7, roof=False, liner=0.62)
    hole = rounded([(0.798, 0.63), (0.8, 0.9), (1.37, 0.912), (1.37, 0.634)], 0.012)
    _recess(b, "top", hole, lambda s, z: 0.06, (0.55, 1.0), floor=False)
    _fender(b)
    # Rear wheel: the opening, the window and the hood with its intake.
    rear = [(3.862, 0.05), (3.86, 0.2), (3.852, 0.32), (3.872, 0.44), (3.91, 0.535), (3.965, 0.62), (4.05, 0.683), (4.16, 0.716), (4.28, 0.716), (4.38, 0.69), (4.47, 0.63), (4.54, 0.54), (4.582, 0.43), (4.592, 0.32), (4.58, 0.22), (4.55, 0.05)]
    b.arch(RA, R, 0.38, poly=through(rear, 3), z0=0.62, roof=False, liner=0.6)
    hole = rounded([(3.985, 0.718), (3.985, 0.94), (4.566, 0.936), (4.566, 0.85), (4.43, 0.762), (4.32, 0.718)], [0.012, 0.012, 0.012, 0.02, 0.05, 0.05])
    _recess(b, "top", hole, lambda s, z: 0.06, (0.5, 1.0), floor=False)
    _hood(b)
    _tail(b)
    _cabin(b)
    _deck(b)
    _flank(b)
    _front_wing(b)
    _rear_wing(b)
    _mirror(b)


def _recess(b, view, poly, depth, span, floor=True):
    """A hole with a rolled edge whose walls, and floor, are painted like the body."""
    v = b._view(view)
    patch = b.cut(view, poly, span)
    far = lambda co: v.look * depth(*v.coords(co))
    b.kit.add(b._walls(patch, [(v.look * 0.0015, 0.003), (v.look * 0.004, 0.004), (far, 0.005)]), "shell", "body", mirror=True, angle=50)
    if not floor:
        return patch.free()
    for q in patch.verts:
        q.co += far(q.co)
    b.kit.add(patch, "shell", "body", mirror=True, angle=30)


def _sheet(b, changes, s0, s1):
    """Part of a second surface, the body with some of its rows moved."""
    spec = {**SPEC, "outline": changes.get("outline", SPEC["outline"])}
    for side in ("lower", "upper"):
        rows = []
        for r in SPEC[side]:
            r = {**r, **changes.get(r["name"], {})}
            for f in ("z", "y", "sharp"):
                if side == "upper" and isinstance(r.get(f), (int, float)):
                    r[f] = [(0, r[f]), (L, r[f])]
            rows.append(r)
        spec[side] = rows
    P, _ = Surface(spec).grid(0.05, 0.05)
    bm = bmesh.new()
    cols = [i for i in range(len(P)) if s0 <= P[i, 0, 0] <= s1 and P[i, 0, 2] > 0.5]
    grid = {(i, j): bm.verts.new(b.p(*P[i, j])) for i in cols for j in range(P.shape[1])}
    for i, n in zip(cols, cols[1:]):
        for j in range(P.shape[1] - 1):
            bm.faces.new([grid[i, j], grid[n, j], grid[n, j + 1], grid[i, j + 1]])
    bm.normal_update()
    if max(bm.faces, key=lambda f: abs(f.normal.y)).normal.y > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    return bm


def _fender(b):
    bm = _sheet(b, FENDER, 1.25, 1.95)
    edge = [(1.47, 0.158), (1.47, 0.3), (1.462, 0.4), (1.43, 0.5), (1.385, 0.58), (1.385, 0.9), (1.6, 0.9), (1.605, 0.725), (1.655, 0.688), (1.706, 0.622), (1.71, 0.58), (1.64, 0.362), (1.547, 0.158)]
    bm = b.trim_mesh(bm, "side", rounded(edge, [0, 0, 0, 0, 0, 0, 0, 0.03, 0.04, 0.03, 0.03, 0.02, 0]), (0.92, 1.3))
    b.kit.add(b.thicken(bm, Vector((0, 0.014, -0.004))), "shell", "body", mirror=True, angle=35)


def _hood(b):
    k = b.kit
    # The flank gives way to the hood; its top runs on beneath as the intake floor.
    b.cut("side", [(3.298, 0.556), (3.325, 0.515), (3.366, 0.478), (3.42, 0.45), (3.845, 0.45), (3.845, 0.85), (3.7, 0.85), (3.68, 0.575), (3.3, 0.575)], (0.9, 1.3)).free()
    side = [(3.5, 0.85), (3.46, 0.737), (3.369, 0.648), (3.369, 0.478), (3.42, 0.45), (3.845, 0.45), (3.845, 0.85)]
    curve = through([(3.443, 0.938), (3.454, 0.9), (3.48, 0.86), (3.532, 0.82), (3.605, 0.78), (3.662, 0.738), (3.705, 0.69), (3.75, 0.64), (3.8, 0.605)], 3)
    sheet = _sheet(b, HOOD, 3.2, 3.95)
    tree = BVHTree.FromBMesh(sheet)
    bm = b.trim_mesh(b.trim_mesh(sheet.copy(), "side", side), "top", [(3.3, 1.05), (3.3, 0.99), (3.366, 0.984), (3.396, 0.972), (3.42, 0.956)] + curve + [(3.845, 0.595), (3.845, 1.05)])
    k.add(b.thicken(bm, Vector((0, 0.014, -0.016))), "shell", "body", mirror=True, angle=35)
    joint = b.trim_mesh(sheet, "side", stroke([(3.64, 0.755), (3.64, 0.45)], 0.004), (0.9, 1.3))
    for v in joint.verts:
        v.co += Vector((0, -0.0015, 0.0005))
    k.add(joint, "trim", "body", mirror=True)
    # Its black lip, showing ahead of the painted edge, and the slot in the flank.
    rings = []
    edge = [((3.369 + 0.091 * f, 0.648 + 0.089 * f), "side", 1.0) for f in (0.0, 0.3, 0.6)] + [(q, "top", min(1.0, max(0.0, (q[1] - 0.77) / 0.09))) for q in curve if q[1] > 0.77]
    for (u, v), kind, f in edge:
        origin, look = (b.p(u, v, 1.4), (0, 1, 0)) if kind == "side" else (b.p(u, 1.3, v), (0, 0, -1))
        at, no, *_ = tree.ray_cast(Vector(origin), Vector(look))
        no = no if no.dot(Vector(look)) < 0 else -no
        ahead = Vector((1, 0, 0)) - no * no.x
        at = at - no * 0.004
        rings.append([(q.x, q.z, -q.y) for q in (at + ahead * 0.026 * f, at - ahead * 0.02, at - ahead * 0.02 - no * 0.008, at + ahead * 0.026 * f - no * 0.008)])
    k.loft(rings, "trim", mirror=True, angle=30)
    parts.panel(b, [(3.27, 0.556), (3.33, 0.45), (3.7, 0.45), (3.7, 0.57), (3.29, 0.57)], 0.945, 0.004, "dark", part="body")


def _pt(b, q):
    kind, u, v = q
    return b.hit("front" if kind == "f" else "side", u, v)[0]


def _nose(b):
    k = b.kit
    # Under the kidneys the nose is open down to the front wing.
    under = [(0, 0.326), (0.02, 0.326), (0.086, 0.236), (0.34, 0.247), (0.585, 0.259), (0.6, 0.25), (0.612, 0.17), (0.612, 0.0), (0, 0.0)]
    b.opening("front", sym(rounded(under, [0, 0.01, 0.02, 0, 0.01, 0.01, 0, 0, 0])), depth=0.4, floor=None, wall="carbon", lip=0.004, span=(-0.2, 0.5))
    # The kidneys: deep ducts, each in a raised frame with a line of light inside.
    shape = rounded(KIDNEY, [0.015, 0.015, 0.02, 0.05, 0.1, 0.06, 0.06, 0.012, 0.08, 0.04, 0.04, 0.1, 0.015])
    face = _fit(b, inset(shape, -0.008))
    b.opening("front", shape, depth=0.26, floor="dark", wall="trim", lip=0.003, span=(-0.2, 0.6))
    ring = lambda d, ds: [b.xyz(face(z, y) + ds, y, z) for z, y in inset(shape, d)]
    k.loft([ring(-0.017, 0.014), ring(-0.017, -0.004), ring(-0.012, -0.012), ring(-0.002, -0.012), ring(0.004, -0.006), ring(0.004, 0.03)], "shell", caps=False, mirror=True, angle=35)
    k.loft([ring(0.0042, -0.002), ring(0.009, 0.0), ring(0.009, 0.012), ring(0.0042, 0.014)], "lamp_front", caps=False, part="lights", mirror=True, angle=35)
    parts.panel(b, [(0.2, 0.27), (0.2, 0.455), (0.38, 0.5), (0.38, 0.27)], 0.115, 0.01, "carbon", part="body")
    k.box(b.xyz(0.2, 0.372, 0.08), (0.04, 0.01, 0.08), "carbon", bevel=0.003, mirror=True)
    parts.shelf(b, [(0.2, 0.12), (0.22, 0.55), (0.4, 0.55), (0.4, 0.12)], 0.33, 0.008, "carbon", part="body")
    # Lamps: a sunken pocket, bars and round lenses above, a block of small ones below.
    view = b.frame((0.45, 0.45, 0.85), (1, -0.1, -0.7))
    flat = lambda q: view.coords(Vector(b.p(*_pt(b, q))))
    pocket = [flat(q) for q in POCKET]
    upper = [("f", 0.755, 0.434), ("f", 0.8, 0.6), ("s", 0.72, 0.68), ("s", 0.617, 0.462), ("f", 0.886, 0.44)]
    lower = [("f", 0.69, 0.3), ("f", 0.72, 0.425), ("f", 0.888, 0.437), ("f", 0.888, 0.26), ("f", 0.75, 0.24)]
    deep = 0.036
    b.opening(view, rounded(pocket, [0.03, 0.02, 0.02, 0.01, 0.006, 0.01, 0.03, 0.03, 0.03, 0.03]), depth=deep, floor=[("lamp_black", [flat(q) for q in upper]), ("lamp_black", [flat(q) for q in lower]), ("shell", None)], wall="shell", lip=0.004, part="lights")
    for low, high, w in ((0.784, 0.836, 0.0075), (0.822, 0.866, 0.0085), (0.852, 0.888, 0.0065)):
        a, c = flat(("f", low + 0.004, 0.443)), flat(("f", high + 0.004, 0.592 + 0.2 * (high - 0.836)))
        bar = b.patch(view, stroke([a, c], 2 * w))
        for v in bar.verts:
            v.co += view.look * (deep - 0.012)
        k.add(b.thicken(bar, view.look * 0.01), "lamp_front", "lights", mirror=True, angle=30)
    for j, (z0, z1) in enumerate(((0.918, 0.911), (0.942, 0.934))):
        for i in range(4):
            _bead(b, view, z0 + (z1 - z0) * i / 3, 0.592 - 0.035 * i + 0.006 * j, 0.0085, deep - 0.004)
    for z0, z1, y0, y1 in ((0.757, 0.745, 0.386, 0.285), (0.78, 0.768, 0.39, 0.29), (0.823, 0.812, 0.403, 0.302), (0.842, 0.833, 0.407, 0.308), (0.86, 0.853, 0.41, 0.312)):
        for i in range(6):
            _bead(b, view, z0 + 0.007 + (z1 - z0) * i / 5, y0 + (y1 - y0) * i / 5, 0.0072, deep - 0.003)
    # A small dive plane round the corner below.
    parts.canard(b, [(0.27, 0.212), (0.34, 0.213), (0.42, 0.222), (0.52, 0.245)], out=0.035, thick=0.005, lift=0.022, material="shell")
    b.seam("top", [(0.99, -0.05), (0.99, 0.5), (0.995, 0.628)], 0.004, 0.006, span=(0.4, 0.9))


def _fit(b, points):
    """A smooth surface s(z, y) through the nose under an outline."""
    pts = [(z, y) for (z0, y0), (z1, y1) in zip(points, points[1:] + points[:1]) for z, y in ((z0, y0), ((z0 + z1) / 2, (y0 + y1) / 2))]
    terms = lambda z, y: [z ** i * y ** j for i in range(4) for j in range(4 - i)]
    hits = [(z, y, b.hit("front", z, y)) for z, y in pts]
    c = np.linalg.lstsq(np.array([terms(z, y) for z, y, h in hits if h]), np.array([h[0][0] for *_, h in hits if h]), rcond=None)[0]
    return lambda z, y: float(np.dot(c, terms(z, y)))


def _bead(b, view, z, y, r, depth):
    """One round lens on the floor of a lamp."""
    s, y, z = b.hit("front", z, y)[0]
    d = view.look
    p = Vector(b.p(s, y, z)) + d * depth
    b.kit.lathe([(0.0, r), (0.0035, r * 0.6), (0.005, 0)], (p.x, p.z, -p.y), (-d.x, -d.z, d.y), "lamp_front", n=10, part="lights", mirror=True)


def _tail(b):
    """The deck ends in a deep V. Outboard of it the tail is open, a dark mesh
    crossed by red lines, inside a painted frame that runs round under the wheel."""
    k = b.kit
    b.cut("top", [(4.935, -0.1), (4.935, 0.905), (5.2, 0.905), (5.2, -0.1)], (0.35, 1.3)).free()
    b.cut("rear", [(-0.1, 0.45), (0.3, 0.44), (0.5, 0.41), (0.64, 0.39), (0.7, 0.44), (0.82, 0.57), (0.905, 0.58), (0.905, 0.53), (0.966, 0.5), (0.966, 0.0), (-0.1, 0.0)], (4.88, 5.2)).free()
    zs = [0, 0.12, 0.24, 0.36, 0.48, 0.58, 0.62, 0.64, 0.66, 0.7, 0.74, 0.78, 0.81, 0.83, 0.86, 0.9]
    top = [(z, b.top(4.932, z)) for z in zs]
    k.loft([[b.xyz(4.934, y, z) for z, y in top], [b.xyz(4.946, y - 0.003, z) for z, y in top], [b.xyz(4.947, y - 0.014, z) for z, y in top], [b.xyz(4.91, y - 0.02, z) for z, y in top], [b.xyz(4.6, y - 0.035, z) for z, y in top]], "shell", caps=False, closed_ring=False, mirror=True, angle=40)
    screen = [(0.625, 0.12), (0.625, 0.4), (0.8, 0.58), (0.9, 0.595), (0.965, 0.5), (0.97, 0.26), (0.95, 0.215)]
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(b.p(4.84, y, z)) for z, y in screen])
    bm.normal_update()
    if bm.faces[:][0].normal.x > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    b._uv_box(bm, b.views["rear"])
    k.add(bm, "mesh", "body", mirror=True)
    line = lambda pts: k.tube([b.xyz(4.9 + 0.03 * (z - 0.6), y, z) for z, y in pts], 0.0055, "lamp_rear", n=6, smooth=False, part="lights", mirror=True)
    line([(0.685, 0.475), (0.767, 0.475), (0.897, 0.617)])
    line([(0.767, 0.475), (0.848, 0.471), (0.968, 0.402)])
    line([(0.632, 0.415), (0.794, 0.415), (0.902, 0.53)])
    line([(0.794, 0.415), (0.97, 0.322)])
    # Painted corner plate, and the frame running in under the opening.
    k.loft([[b.xyz(s, y, z) for z, y in ((0.9, 0.53), (0.9, 0.612), (0.972, 0.612), (0.972, 0.497))] for s in (4.935, 4.955)], "shell", mirror=True, angle=30)
    path = [(0.985, 0.3), (0.984, 0.25), (0.975, 0.215), (0.955, 0.198), (0.88, 0.178), (0.74, 0.145), (0.615, 0.115)]
    rings = []
    for z, y in path:
        s0 = 4.6 + 0.12 * (0.985 - z) / 0.37
        rings.append([b.xyz(s0, y, z), b.xyz(4.9, y + 0.004, z), b.xyz(4.962, y + 0.006, z), b.xyz(4.968, y + 0.018, z - 0.01), b.xyz(4.955, y + 0.026, z - 0.016), b.xyz(s0 + 0.05, y + 0.02, z - 0.012)])
    k.loft(rings, "shell", mirror=True, angle=35, sub=2)


def _cabin(b):
    k = b.kit
    # Screen: narrow for its height, framed by broad white pillars.
    glass = [(1.325, 0), (1.332, 0.1), (1.352, 0.19), (1.4, 0.27), (1.5, 0.332), (1.62, 0.382), (1.71, 0.404), (1.752, 0.398), (1.79, 0.36), (1.826, 0.292), (1.8, 0.19), (1.775, 0.09), (1.768, 0)]
    pane = [(1.372, 0), (1.38, 0.1), (1.402, 0.18), (1.45, 0.245), (1.54, 0.3), (1.64, 0.345), (1.7, 0.362), (1.745, 0.33), (1.778, 0.272), (1.752, 0.18), (1.728, 0.09), (1.722, 0)]
    b.glass("top", sym(half_smooth(glass)), pane=sym(half_smooth(pane)), span=(0.6, 1.2), seal=True)
    # Side window, swept up at the front, over a panel of fine gauze.
    side = rounded([(1.955, 0.722), (1.942, 0.765), (2.03, 0.915), (2.1, 0.956), (2.3, 0.963), (2.5, 0.957), (2.572, 0.945), (2.588, 0.9), (2.58, 0.79), (2.55, 0.718)], [0.015, 0.03, 0.08, 0.06, 0.1, 0.06, 0.03, 0.05, 0.05, 0.02])
    b.glass("side", side, frit=0.026, span=(0.28, 0.7), seal=True)
    b.recolour("side", rounded([(1.9, 0.652), (1.925, 0.71), (2.565, 0.707), (2.6, 0.69), (2.575, 0.65)], 0.01), "mesh", span=(0.4, 0.6))
    # Joints: roof hatch, door, engine cover and its small hatches.
    b.seam("top", through([(1.972, 0.402), (2.03, 0.34), (2.16, 0.2), (2.32, 0.115), (2.47, 0.112), (2.57, 0.2), (2.622, 0.32)]), 0.0035, 0.005, span=(0.8, 1.2))
    b.seam("side", [(2.625, 0.99), (2.63, 0.85), (2.622, 0.74), (2.6, 0.64)], 0.004, 0.006, span=(0.28, 0.7))
    b.seam("top", through([(2.635, -0.05), (2.635, 0.15), (2.63, 0.32)]), 0.004, 0.006, span=(0.8, 1.2))
    b.seam("side", through([(1.885, 0.64), (1.92, 0.76), (1.977, 0.873)]), 0.0035, 0.005, span=(0.28, 0.7))
    for tri in ([(2.89, 0.77), (3.0, 0.872), (3.035, 0.86), (3.035, 0.7), (3.0, 0.695), (2.905, 0.74)], [(3.055, 0.78), (3.17, 0.705), (3.155, 0.69), (3.055, 0.695)]):
        b.seam("side", rounded(tri + tri[:1], 0.0), 0.003, 0.004, span=(0.1, 0.7))
    # The coupling on the flank of the engine cover: a black ring round a socket.
    (s, y, z), no = b.hit("side", 2.82, 0.838)
    a = (-no[0], no[1], no[2])
    k.lathe([(-0.006, 0.078), (0.003, 0.076), (0.004, 0.072), (0.004, 0.047), (-0.004, 0.046)], b.xyz(s, y, z), a, "trim", n=36, mirror=True)
    k.lathe([(-0.002, 0.046), (0.001, 0.045), (0.001, 0.024), (-0.004, 0.022)], b.xyz(s, y, z), a, "alloy", n=30, mirror=True)
    k.lathe([(-0.0015, 0.024), (-0.0015, 0.0)], b.xyz(s, y, z), a, "dark", n=20, mirror=True)
    # Roof: a vent over the screen and the scoop, a flat box open at the front.
    b.opening("top", sym(rounded([(1.835, 0), (1.838, 0.07), (1.885, 0.055), (1.882, 0)], [0, 0.006, 0.006, 0])), depth=0.02, floor="dark", wall="trim", lip=0.003, span=(0.8, 1.2))
    crest = [(2.65, 0.152, 0.99, 1.133), (2.72, 0.152, 0.98, 1.13), (2.88, 0.147, 0.94, 1.086), (3.0, 0.132, 0.9, 1.04), (3.15, 0.108, 0.85, 0.978), (3.35, 0.065, 0.8, 0.902), (3.5, 0.035, 0.76, 0.855), (3.62, 0.012, 0.74, 0.82)]
    parts.spine(b, crest, material="shell", power=6.0, n=11)
    arc = lambda f, y0, y1: [(0.152 * f * math.cos(math.pi / 2 * i / 11) ** 0.33, y0 + (y1 - y0) * math.sin(math.pi / 2 * i / 11) ** 0.33) for i in range(12)]
    rings = [[b.xyz(s, y, z) for z, y in ring] for s, ring in ((2.655, arc(1.0, 0.99, 1.1335)), (2.63, arc(1.0, 0.99, 1.132)), (2.624, arc(0.97, 0.99, 1.127)), (2.63, arc(0.94, 0.99, 1.122)), (2.69, arc(0.91, 0.99, 1.117)))]
    k.loft(rings, "shell", caps=False, closed_ring=False, mirror=True, angle=60)
    k.loft([[b.xyz(s, y, z) for z, y in arc(0.94, 0.98, 1.121) + [(0, 0.98)]] for s in (2.665, 2.7)], "dark", mirror=True)
    k.box(b.xyz(2.77, 1.15, 0), (0.1, 0.09, 0.07), "trim", bevel=0.012)
    k.loft([[b.xyz(s, y, z) for s, z in ((2.69 - e, 0.045), (2.75 - e, 0.055), (2.83 + e, 0.05), (2.83 + e, 0.0), (2.69 - e, 0.0))] for y, e in ((1.185, -0.01), (1.2, 0.01), (1.225, 0.005))], "trim", mirror=True, angle=30)
    # The fin runs down to the end of the deck, cut out behind for the wing.
    fin = [(2.98, 1.02), (3.17, 1.133), (4.0, 1.136), (4.98, 1.14), (4.985, 1.11), (4.86, 1.075), (4.8, 1.03), (4.79, 0.955), (4.8, 0.85), (4.825, 0.755), (4.925, 0.65), (4.93, 0.478), (4.6, 0.525), (4.4, 0.57), (3.9, 0.7), (3.4, 0.85)]
    parts.panel(b, rounded(fin, [0.01, 0.03, 0, 0.004, 0.01, 0.03, 0.03, 0.03, 0.03, 0.03, 0.02, 0, 0, 0, 0, 0]), 0.0, 0.014, "shell", part="body", bevel=0.004, mirror=False)
    parts.panel(b, [(4.748, 1.1355), (4.754, 1.1355), (4.663, 0.665), (4.6, 0.545), (4.594, 0.545), (4.657, 0.665)], 0.0, 0.018, "trim", part="body", mirror=False)
    parts.wiper(b, 1.29, 0.36)
    parts.aerial(b, 1.95, 0.12, -0.16)
    parts.aerial(b, 1.21, 0.1, 0.1, puck=False)


def _deck(b):
    k = b.kit
    # Exhaust: a flat pipe under a swept cowl, blowing down a dark strip.
    strip = rounded([(3.9, 0.15), (3.9, 0.33), (4.02, 0.335), (4.785, 0.285), (4.785, 0.16), (4.5, 0.132), (4.02, 0.14)], [0.004, 0.004, 0.02, 0.006, 0.006, 0.05, 0.02])
    b.opening("top", strip, depth=lambda s, z: 0.004 + 0.055 * max(0.0, (4.27 - s) / 0.3) ** 1.5, floor="dark", wall="dark", lip=0.003, span=(0.4, 0.9))
    cowl = rounded([(4.03, 0.09), (4.03, 0.33), (3.9, 0.372), (3.78, 0.41), (3.715, 0.4), (3.705, 0.29), (3.73, 0.215), (3.872, 0.168), (3.872, 0.09)], [0.004, 0.006, 0.1, 0.05, 0.04, 0.06, 0.06, 0.01, 0.004])
    bm = b.patch("top", cowl, span=(0.4, 0.95))
    for v in bm.verts:
        f = min(1.0, max(0.0, (L / 2 - v.co.x - 3.705) / 0.22))
        v.co.z += 0.002 + 0.024 * f * f * (3 - 2 * f)
    k.add(b.thicken(bm, Vector((0, 0, -0.009))), "shell", "body", mirror=True, angle=35)
    y0, lean = b.top(4.03, 0.248) - 0.015, (b.top(4.03, 0.31) - b.top(4.03, 0.19)) / 0.12
    b.exhausts.append((3.92, y0, 0.248, 0.033))
    pipe = lambda s, w, h: [b.xyz(s, y0 + lean * u + v, 0.248 + u) for u, v in rounded([(-w, -h), (w, -h), (w, h), (-w, h)], h * 0.8, 4)]
    k.loft([pipe(3.9, 0.058, 0.02), pipe(4.055, 0.058, 0.02), pipe(4.057, 0.055, 0.017), pipe(4.05, 0.053, 0.015), pipe(3.95, 0.053, 0.015)], "exhaust", caps=False, part="engine", mirror=True, angle=40)
    k.loft([pipe(3.97, 0.053, 0.015), pipe(3.971, 0.002, 0.001)], "dark", caps=False, part="engine", mirror=True)
    # A small blister with an open back beside the fin.
    rings = []
    for s, w, h in ((4.32, 0.004, 0.0), (4.35, 0.022, 0.012), (4.42, 0.03, 0.024), (4.48, 0.031, 0.027)):
        rings.append([b.xyz(s, b.top(s, 0.098) - 0.006 + (h + 0.006) * math.sin(math.pi * i / 10) ** 0.7, 0.098 + w * math.cos(math.pi * i / 10)) for i in range(11)])
    k.loft(rings, "shell", caps=False, closed_ring=False, sub=2, mirror=True, angle=50)
    k.loft([rings[-1], [(x + 0.003, y - 0.003, 0.098 + (z - 0.098) * 0.88) for x, y, z in rings[-1]]], "trim", caps=False, closed_ring=False, mirror=True)
    k.loft([[(x + 0.02, y - 0.003, 0.098 + (z - 0.098) * 0.88) for x, y, z in rings[-1]], [(x + 0.02, y - 0.03, z) for x, y, z in rings[-1]]], "dark", caps=False, closed_ring=False, mirror=True)
    # Gills in the engine cover, their back edges lifted.
    for s in (3.5, 3.57, 3.64):
        arc = through([(s, 0.0), (s + 0.004, 0.07), (s + 0.02, 0.125), (s + 0.05, 0.17)], 3)
        b.opening("top", [(s, -0.05)] + arc + [(a + 0.018 - 0.012 * z / 0.17, z) for a, z in arc][::-1] + [(s + 0.018, -0.05)], depth=0.02, floor="dark", wall="trim", lip=0.0, span=(0.5, 1.2))
    b.seam("top", [(4.56, -0.05), (4.565, 0.13), (4.6, 0.3), (4.66, 0.52)], 0.004, 0.006, span=(0.4, 0.9))


def _flank(b):
    k = b.kit
    # Sidepod: a tray of louvres beside the door and the panel joints.
    tray = rounded([(2.21, 0.525), (2.21, 0.69), (2.57, 0.69), (2.57, 0.525)], 0.006)
    b.opening("top", tray, depth=0.03, floor="dark", wall="shell", lip=0.003, span=(0.5, 0.8))
    parts.slats(b, "top", tray, 4, material="shell", depth=0.012, width=0.86, turn=11, part="body", along="u")
    b.seam("side", through([(1.72, 0.553), (2.0, 0.54), (2.6, 0.535), (3.1, 0.54), (3.31, 0.55)]), 0.003, 0.005, span=(0.6, 1.2))
    for s in (1.86, 2.08, 2.26, 2.4, 2.54, 2.72):
        b.fasteners("side", [(s, 0.527), (s + 0.001, 0.527)], 1)
    b.seam("top", [(2.64, 0.6), (2.64, 0.545), (3.0, 0.54), (3.03, 0.56), (3.03, 0.77), (2.96, 0.83), (2.64, 0.6)], 0.0035, 0.005, span=(0.5, 0.8))
    b.seam("side", [(3.64, 0.45), (3.64, 0.39), (3.655, 0.372), (3.85, 0.372)], 0.004, 0.006, span=(0.8, 1.2))
    b.fasteners("side", [(3.665, 0.392), (3.79, 0.392)], 2)
    b.seam("top", [(1.0, 0.918), (1.0, 1.02)], 0.004, 0.006, span=(0.68, 0.9))
    b.seam("side", [(3.39, 0.49), (3.46, 0.405)], 0.004, 0.006, span=(0.8, 1.2))
    # The undercut: a crisp edge sloping down at both ends, the wall falling inwards.
    under = rounded([(2.09, 0.12), (2.262, 0.326), (2.31, 0.343), (3.25, 0.343), (3.294, 0.326), (3.462, 0.12)], [0, 0.03, 0.03, 0.03, 0.03, 0])
    _recess(b, "side", under, lambda s, y: 0.012 + 0.1 * min(1.0, max(0.0, (0.343 - y) / 0.13)) ** 0.8, (0.7, 1.3))
    # In it a gauze covered box, then the floor with its raised edge.
    box = lambda z: [b.xyz(s, y, z + dz) for s, y, dz in ((2.55, 0.14, 0.02), (2.55, 0.262, -0.03), (3.08, 0.262, -0.03), (3.2, 0.235, -0.025), (3.3, 0.14, 0.02))]
    k.loft([box(0.8), box(0.9)], "carbon", mirror=True, angle=30)
    edge = through([(1.4, 0.74), (1.42, 0.86), (1.5, 0.93), (1.7, 0.945), (2.05, 0.955), (2.25, 0.962), (2.8, 0.965), (3.3, 0.965), (3.86, 0.965)], 3)
    rings = [[b.xyz(s, 0.158, 0.6), b.xyz(s, 0.157, z - 0.02), b.xyz(s, 0.152, z - 0.004), b.xyz(s, 0.142, z), b.xyz(s, 0.115, z - 0.006), b.xyz(s, 0.105, z - 0.03), b.xyz(s, 0.1, 0.6)] for s, z in edge]
    k.loft(rings, "carbon", part="floor", mirror=True, angle=35)
    for s0, s1 in ((1.42, 1.67), (3.62, 3.86)):
        k.box(b.xyz((s0 + s1) / 2, 0.08, 0.8), (s1 - s0, 0.045, 0.24), "carbon", bevel=0.01, part="floor", mirror=True)
    parts.floor(b, 1.4, 4.3, [(1.4, 0.5), (1.6, 0.8), (2.0, 0.93), (3.8, 0.94), (3.87, 0.62), (4.3, 0.62)], y=0.075)


def _front_wing(b):
    k = b.kit
    # A broad plane, thick in the middle, its corners swept back.
    parts.blade(b, [(0, 0.005, 0.155, 0.6, 0), (0.25, 0.012, 0.155, 0.6, 0), (0.45, 0.036, 0.153, 0.6, 0), (0.6, 0.068, 0.15, 0.6, 0), (0.75, 0.112, 0.146, 0.58, 0), (0.86, 0.155, 0.142, 0.55, 0), (0.94, 0.205, 0.138, 0.5, 0), (0.985, 0.26, 0.135, 0.44, 0), (1.0, 0.33, 0.135, 0.36, 0)], thick=0.07, camber=0.012, sub=2, part="floor")
    parts.panel(b, rounded([(0.26, 0.3), (0.42, 0.33), (0.4, 0.15), (0.24, 0.15)], 0.006), 0.115, 0.016, part="body", bevel=0.005)
    # The tub behind, a keel running back between the wheels.
    rings = []
    for s, w, y0, y1 in ((0.44, 0.17, 0.25, 0.4), (0.6, 0.24, 0.21, 0.44), (0.85, 0.3, 0.17, 0.5), (1.15, 0.36, 0.12, 0.55), (1.5, 0.48, 0.1, 0.55), (1.95, 0.62, 0.08, 0.5)):
        rings.append([b.xyz(s, y, z) for z, y in ((0, y0), (w * 0.5, y0 + 0.012), (w * 0.85, y0 + 0.06), (w, y0 + 0.14), (w, y1), (0, y1))])
    k.loft(rings, "carbon", sub=2, mirror=True, angle=40)
    # Wishbones, pushrod and track rod.
    for a, c, r in (((0.9, 0.5, 0.3), (1.08, 0.52, 0.66), 0.014), ((1.3, 0.5, 0.38), (1.11, 0.52, 0.66), 0.014), ((0.87, 0.27, 0.27), (1.08, 0.23, 0.66), 0.014), ((1.35, 0.27, 0.38), (1.11, 0.23, 0.66), 0.014), ((1.03, 0.56, 0.32), (1.1, 0.27, 0.64), 0.012), ((0.95, 0.37, 0.28), (0.97, 0.39, 0.68), 0.01)):
        k.tube([b.xyz(*a), b.xyz(*c)], r, "carbon" if r > 0.01 else "steel", n=8, squash=0.55, mirror=True)


def _rear_wing(b):
    k = b.kit
    # Two straight elements between plates that grow out of the flanks.
    parts.blade(b, [(0, 4.81, 0.985, 0.2, 2), (0.975, 4.81, 0.985, 0.2, 2)], "shell", thick=0.11, camber=0.06, n=16)
    parts.blade(b, [(0, 4.985, 1.012, 0.105, 22), (0.975, 4.985, 1.012, 0.105, 22)], "shell", thick=0.1, camber=0.05)
    plate = rounded([(4.788, 1.06), (4.79, 1.134), (5.088, 1.136), (5.088, 0.8), (5.075, 0.728), (4.985, 0.685), (4.972, 0.66), (4.972, 0.59), (4.835, 0.59), (4.808, 0.7), (4.79, 0.86)], [0.02, 0.008, 0.008, 0.04, 0.03, 0.02, 0.02, 0, 0, 0.05, 0.08])
    parts.panel(b, plate, 0.985, 0.014, "shell", part="wing", bevel=0.004, bend=lambda s, y: 0.012 * max(0.0, min(1.0, (y - 0.62) / 0.3)) - 0.006)
    # Gearbox, crash box with its loop, arms and driveshafts.
    k.box(b.xyz(4.42, 0.36, 0), (0.4, 0.26, 0.26), "cast", bevel=0.03)
    k.box(b.xyz(4.74, 0.345, 0), (0.34, 0.085, 0.13), "carbon", bevel=0.01)
    parts.rain_light(b, 4.905, 0.345, w=0.085, h=0.065, rows=(4, 4))
    k.tube([b.xyz(4.915, 0.335, 0.075), b.xyz(4.95, 0.29, 0.075), b.xyz(4.95, 0.275, 0.05), b.xyz(4.95, 0.275, 0.0)], 0.008, "steel", n=8, mirror=True)
    k.cyl(b.xyz(RA, 0.355, 0.12), b.xyz(RA, 0.355, 0.62), 0.021, "steel", n=14, mirror=True)
    for a, c, r in (((4.5, 0.46, 0.13), (4.24, 0.5, 0.63), 0.014), ((4.02, 0.46, 0.16), (4.21, 0.5, 0.63), 0.014), ((4.52, 0.3, 0.13), (4.24, 0.22, 0.63), 0.014), ((4.02, 0.3, 0.16), (4.21, 0.22, 0.63), 0.014), ((4.86, 0.36, 0.08), (4.87, 0.3, 0.5), 0.006), ((4.88, 0.295, 0.33), (4.88, 0.385, 0.48), 0.006)):
        k.tube([b.xyz(*a), b.xyz(*c)], r, "steel", n=8, squash=0.7, mirror=True)
    # Diffuser: a broad ramp with sloping shoulders between tall plates.
    n = 10
    roofline = [(4.1 + 0.85 * i / n, 0.06 + 0.23 * (i / n) ** 1.35) for i in range(n + 1)]
    rings = []
    for s, y in roofline:
        rings.append([b.xyz(s, y, 0), b.xyz(s, y, 0.53), b.xyz(s, 0.05 + (y - 0.05) * 0.35, 0.605), b.xyz(s, 0.062 + (y - 0.05) * 0.35, 0.612), b.xyz(s, y + 0.014, 0.54), b.xyz(s, y + 0.014, 0)])
    k.loft(rings, "carbon", part="floor", mirror=True, angle=30)
    parts.panel(b, [(4.45, 0.06), (4.52, 0.2), (4.6, 0.36), (4.72, 0.4), (4.94, 0.4), (4.955, 0.1), (4.9, 0.075)], 0.612, 0.01, part="floor")
    for z in (0.16, 0.36):
        parts.panel(b, roofline[2::2] + [(4.95, 0.13), (4.85, 0.08), (4.45, 0.05)], z, 0.006, part="floor")
    k.loft([[b.xyz(s, y, z) for z in (0.0, 0.3, 0.6)] for s, y in ((4.6, 0.42), (4.9, 0.3))], "dark", caps=False, closed_ring=False, part="body", mirror=True)


def _mirror(b):
    """A black wedge, pointed outboard, on an arm reaching back from the wing."""
    k = b.kit
    plan = lambda tuck, d: inset(rounded([(1.5 + tuck, 0.925), (1.595 + tuck * 0.6, 0.76 + tuck), (1.66, 0.768 + tuck), (1.758, 0.972)], [0.012, 0.035, 0.02, 0.006], 4), d)
    rings = [[b.xyz(s, y, z) for s, z in plan(tuck, d)] for y, tuck, d in ((0.758, 0.045, 0.012), (0.764, 0.04, 0.002), (0.835, 0.0, 0.0), (0.842, 0.0, 0.006))]
    k.loft(rings, "trim", mirror=True, angle=40)
    a, c, n = (1.68, 0.812), (1.75, 0.956), (0.0018, -0.00087)
    glass = [(a[0] + n[0], 0.772, a[1] + n[1]), (c[0] + n[0], 0.772, c[1] + n[1]), (c[0] + n[0], 0.832, c[1] + n[1]), (a[0] + n[0], 0.832, a[1] + n[1])]
    k.loft([[b.xyz(*q) for q in glass], [b.xyz(s + n[0], y, z + n[1]) for s, y, z in glass]], "chrome", mirror=True, angle=20)
    y = b.top(1.47, 0.925)
    k.tube([b.xyz(1.45, y - 0.012, 0.925), b.xyz(1.475, y + 0.012, 0.925), b.xyz(1.54, 0.78, 0.91), b.xyz(1.6, 0.785, 0.89)], 0.013, "trim", n=8, squash=0.6, mirror=True)
