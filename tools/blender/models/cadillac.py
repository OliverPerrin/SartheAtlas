"""Cadillac V-Series.R.

What makes it a V-Series.R: a sheer front corner drawn by one upright blade of
light that kinks back up the wing, a low flat nose with a row of lamps in its
lip, a diagonal strap bridging the gap behind each front wheel, knife edged
sidepods, a floating triangular blade over each rear pod, a square roof scoop
running back into a long pale spine and full fin, and a stepped, slatted tail.
"""
import math

import bmesh
from mathutils import Vector

from kit import parts, wheels
from kit.build import Body
from kit.shapes2d import half_smooth, oval, rounded, smooth, stroke, sym, through
from kit.surface import Surface

L = 5.1
FA, RA, R = 1.113, 4.261, 0.355

SPEC = {
    "id": "cadillac",
    "L": L,
    "axles": (FA, RA),
    "wheel": (R, 0.78),
    "tris": 10000,
    "outline": [(0.152, 0), (0.156, 0.12), (0.167, 0.25), (0.185, 0.38), (0.21, 0.51), (0.25, 0.63), (0.3, 0.76), (0.345, 0.865), (0.385, 0.922), (0.44, 0.955), (0.52, 0.974), (0.65, 0.986), (0.85, 0.997), (1.1, 1.0), (1.4, 0.998), (1.6, 0.99), (1.75, 0.95), (1.9, 0.905), (2.05, 0.893), (2.2, 0.902), (2.4, 0.918), (2.7, 0.937), (3.0, 0.953), (3.3, 0.972), (3.6, 0.99), (3.9, 0.998), (4.3, 1.0), (4.6, 0.988), (4.8, 0.965), (4.93, 0.94), (4.99, 0.91), (5.0, 0.8), (5.005, 0.5), (5.005, 0.1), (5.005, 0)],
    "outline_sigma": 0.012,
    "tip": 0.1,
    "lower": [
        {"name": "hem", "inset": [(("f", 0), 0.06), (("f", 0.7), 0.05), (("f", 0.9), 0.045), (0.6, 0.02), (1.0, 0.006), (1.7, 0.02), (2.0, 0.13), (2.6, 0.13), (3.0, 0.09), (3.3, 0.03), (3.6, 0.015), (4.4, 0.02), (4.9, 0.02), (("r", 0), 0.0)], "y": [(("f", 0), 0.17), (0.6, 0.165), (1.2, 0.2), (1.6, 0.2), (2.0, 0.17), (3.0, 0.16), (3.5, 0.13), (4.2, 0.13), (4.6, 0.3), (("r", 0), 0.32)]},
        {"name": "low", "inset": [(("f", 0), 0.035), (("f", 0.7), 0.03), (("f", 0.9), 0.025), (0.6, 0.008), (1.0, 0.002), (1.7, 0.02), (2.0, 0.1), (2.6, 0.095), (3.0, 0.06), (3.3, 0.018), (3.6, 0.008), (("r", 0), 0.0)], "y": [(("f", 0), 0.27), (0.6, 0.28), (1.2, 0.33), (1.6, 0.33), (2.0, 0.3), (3.0, 0.3), (3.5, 0.3), (4.2, 0.33), (4.6, 0.39), (("r", 0), 0.4)]},
        {"name": "mid", "inset": [(("f", 0), 0.004), (("f", 0.9), 0.006), (0.6, 0.0), (1.7, 0.01), (2.0, 0.04), (2.6, 0.035), (3.2, 0.012), (3.6, 0.0), (("r", 0), 0.0)], "y": [(("f", 0), 0.352), (("f", 0.4), 0.36), (("f", 0.7), 0.385), (("f", 0.9), 0.4), (0.6, 0.44), (1.0, 0.5), (1.6, 0.48), (1.85, 0.44), (2.4, 0.44), (3.0, 0.45), (3.6, 0.46), (4.2, 0.5), (4.6, 0.5), (("r", 0), 0.48)]},
        {"name": "shoulder", "inset": [(("f", 0), 0.004), (("f", 0.9), 0.004), (0.5, 0.01), (1.0, 0.008), (1.5, 0.008), (1.8, 0.0), (3.2, 0.0), (3.6, 0.004), (4.2, 0.012), (4.7, 0.01), (("r", 0.9), 0.004), (("r", 0), 0.0)], "y": [(("f", 0), 0.43), (("f", 0.2), 0.436), (("f", 0.4), 0.444), (("f", 0.6), 0.455), (("f", 0.8), 0.472), (("f", 0.9), 0.485), (0.46, 0.52), (0.55, 0.578), (0.65, 0.64), (0.8, 0.695), (1.0, 0.733), (1.15, 0.738), (1.4, 0.728), (1.6, 0.7), (1.72, 0.6), (1.85, 0.52), (2.0, 0.507), (2.4, 0.518), (3.0, 0.548), (3.5, 0.576), (3.7, 0.62), (3.9, 0.67), (4.2, 0.7), (4.5, 0.692), (4.8, 0.665), (4.95, 0.645), (("r", 0.9), 0.7), (("r", 0.84), 0.7), (("r", 0.8), 0.655), (("r", 0.67), 0.64), (("r", 0.62), 0.545), (("r", 0.3), 0.54), (("r", 0.2), 0.52), (("r", 0), 0.515)], "sharp": [(("f", 0), 0.7), (("f", 0.9), 0.7), (0.55, 0.0), (1.7, 0), (1.95, 0.65), (3.3, 0.65), (3.75, 0)]},
    ],
    "upper": [
        {"name": "crown", "z": [(0, 0.6), (0.3, 0.7), (0.38, 0.86), (0.5, 0.905), (0.7, 0.925), (0.9, 0.945), (1.1, 0.955), (1.38, 0.95), (1.6, 0.86), (1.75, 0.8), (2.0, 0.81), (2.2, 0.822), (2.6, 0.85), (3.0, 0.868), (3.3, 0.885), (3.6, 0.9), (3.9, 0.925), (4.3, 0.93), (4.7, 0.9), (5.0, 0.882)], "y": [(0.14, 0.43), (0.22, 0.462), (0.3, 0.502), (0.38, 0.545), (0.5, 0.612), (0.6, 0.67), (0.7, 0.715), (0.8, 0.748), (0.9, 0.772), (1.0, 0.787), (1.1, 0.792), (1.3, 0.788), (1.38, 0.78), (1.5, 0.64), (1.6, 0.54), (1.7, 0.514), (1.8, 0.511), (1.95, 0.522), (2.2, 0.546), (2.6, 0.578), (3.0, 0.628), (3.3, 0.692), (3.6, 0.762), (3.9, 0.8), (4.2, 0.814), (4.5, 0.807), (4.8, 0.775), (5.0, 0.745)], "sigma": 0.022},
        {"name": "top", "z": [(0, 0.5), (0.3, 0.57), (0.4, 0.68), (0.5, 0.71), (0.7, 0.705), (1.1, 0.7), (1.5, 0.71), (1.75, 0.745), (2.0, 0.765), (2.4, 0.758), (2.7, 0.742), (3.0, 0.722), (3.15, 0.725), (3.4, 0.775), (3.7, 0.79), (3.95, 0.82), (4.3, 0.86), (4.7, 0.85), (5.0, 0.842)], "y": [(0.14, 0.43), (0.22, 0.463), (0.3, 0.512), (0.38, 0.565), (0.5, 0.645), (0.6, 0.69), (0.7, 0.722), (0.8, 0.744), (0.9, 0.778), (1.0, 0.797), (1.1, 0.803), (1.25, 0.795), (1.35, 0.76), (1.45, 0.685), (1.55, 0.615), (1.7, 0.57), (1.85, 0.562), (2.0, 0.57), (2.2, 0.588), (2.5, 0.615), (2.8, 0.652), (3.0, 0.677), (3.15, 0.685), (3.4, 0.665), (3.7, 0.665), (3.95, 0.72), (4.15, 0.775), (4.3, 0.785), (4.5, 0.755), (4.7, 0.705), (4.85, 0.67), (5.0, 0.65)], "sharp": [(0.5, 0), (0.8, 0.6), (1.3, 0.6), (1.5, 0), (2.0, 0.5), (2.6, 0.7), (3.0, 0.7), (3.2, 0.0), (5.0, 0.3)]},
        {"name": "valley", "z": [(0, 0.4), (0.4, 0.5), (0.7, 0.525), (1.1, 0.54), (1.5, 0.58), (1.8, 0.62), (2.4, 0.63), (2.8, 0.59), (3.1, 0.595), (3.4, 0.645), (3.65, 0.64), (4.0, 0.635), (4.3, 0.64), (4.6, 0.658), (4.8, 0.68), (5.0, 0.698)], "y": [(0.14, 0.43), (0.22, 0.462), (0.3, 0.492), (0.4, 0.527), (0.5, 0.557), (0.6, 0.585), (0.7, 0.608), (0.9, 0.636), (1.1, 0.649), (1.3, 0.652), (1.5, 0.628), (1.7, 0.6), (2.0, 0.598), (2.4, 0.605), (2.8, 0.628), (3.1, 0.652), (3.4, 0.69), (3.65, 0.705), (4.0, 0.74), (4.25, 0.765), (4.45, 0.745), (4.7, 0.675), (4.85, 0.65), (5.0, 0.642)], "sharp": [(3.2, 0), (3.5, 0.6), (4.9, 0.6)]},
        {"name": "hip", "z": [(0, 0.3), (0.5, 0.36), (0.9, 0.4), (1.1, 0.42), (1.3, 0.45), (1.5, 0.475), (1.8, 0.49), (2.2, 0.497), (2.5, 0.49), (2.8, 0.455), (3.0, 0.43), (3.3, 0.45), (3.6, 0.55), (3.9, 0.585), (4.3, 0.6), (4.7, 0.64), (5.0, 0.662)], "y": [(0.14, 0.43), (0.22, 0.462), (0.3, 0.488), (0.4, 0.518), (0.5, 0.545), (0.6, 0.57), (0.7, 0.593), (0.9, 0.627), (1.1, 0.646), (1.3, 0.655), (1.5, 0.64), (1.7, 0.612), (2.0, 0.602), (2.4, 0.61), (2.8, 0.628), (3.1, 0.635), (3.4, 0.638), (3.8, 0.628), (4.1, 0.612), (4.4, 0.588), (4.7, 0.566), (5.0, 0.56)], "sharp": [(1.4, 0), (1.8, 0.5), (3.0, 0.4), (3.4, 0)]},
        {"name": "pane", "z": [(0, 0.23), (0.9, 0.3), (1.1, 0.33), (1.25, 0.37), (1.4, 0.41), (1.6, 0.448), (1.8, 0.468), (2.2, 0.475), (2.5, 0.466), (2.8, 0.43), (3.0, 0.395), (3.4, 0.325), (3.8, 0.26), (4.2, 0.22), (4.6, 0.27), (5.0, 0.33)], "y": [(0.14, 0.43), (0.22, 0.462), (0.3, 0.488), (0.4, 0.517), (0.5, 0.544), (0.7, 0.592), (0.9, 0.632), (1.1, 0.658), (1.25, 0.672), (1.4, 0.69), (1.6, 0.715), (1.8, 0.735), (2.1, 0.75), (2.5, 0.752), (2.8, 0.745), (3.0, 0.735), (3.4, 0.7), (3.8, 0.65), (4.1, 0.607), (4.4, 0.58), (4.7, 0.563), (5.0, 0.558)], "sigma": 0.02},
        {"name": "rail", "z": [(0, 0.15), (0.9, 0.2), (1.1, 0.22), (1.25, 0.265), (1.4, 0.31), (1.6, 0.348), (1.8, 0.375), (2.0, 0.39), (2.3, 0.396), (2.6, 0.385), (2.8, 0.36), (3.0, 0.33), (3.4, 0.268), (3.8, 0.205), (4.2, 0.165), (4.6, 0.17), (5.0, 0.18)], "y": [(0.14, 0.43), (0.22, 0.461), (0.3, 0.486), (0.4, 0.515), (0.5, 0.542), (0.7, 0.591), (0.9, 0.634), (1.1, 0.675), (1.2, 0.698), (1.3, 0.735), (1.4, 0.775), (1.5, 0.812), (1.6, 0.848), (1.7, 0.88), (1.8, 0.905), (2.0, 0.932), (2.3, 0.945), (2.6, 0.94), (2.8, 0.925), (3.0, 0.902), (3.4, 0.822), (3.8, 0.716), (4.1, 0.625), (4.4, 0.576), (4.7, 0.552), (5.0, 0.543)], "sigma": 0.02},
        {"name": "roof", "z": [(0, 0.08), (0.9, 0.1), (1.2, 0.13), (1.4, 0.17), (1.6, 0.205), (1.8, 0.235), (2.1, 0.265), (2.4, 0.272), (2.7, 0.255), (3.0, 0.21), (3.4, 0.16), (3.8, 0.115), (4.2, 0.08), (5.0, 0.08)], "y": [(0.14, 0.43), (0.22, 0.46), (0.3, 0.485), (0.4, 0.514), (0.5, 0.541), (0.7, 0.591), (0.9, 0.636), (1.05, 0.671), (1.15, 0.7), (1.2, 0.722), (1.3, 0.773), (1.4, 0.824), (1.5, 0.869), (1.6, 0.91), (1.7, 0.947), (1.8, 0.977), (1.9, 0.997), (2.0, 1.01), (2.2, 1.026), (2.5, 1.026), (2.7, 1.015), (3.0, 0.975), (3.4, 0.878), (3.8, 0.757), (4.1, 0.654), (4.4, 0.584), (4.7, 0.548), (5.0, 0.533)], "sigma": 0.02},
        {"name": "centre", "z": [(0, 0)], "y": [(0.14, 0.43), (0.22, 0.46), (0.3, 0.485), (0.4, 0.514), (0.5, 0.541), (0.7, 0.591), (0.9, 0.637), (1.05, 0.673), (1.15, 0.704), (1.2, 0.733), (1.3, 0.79), (1.4, 0.845), (1.5, 0.892), (1.6, 0.935), (1.7, 0.972), (1.8, 1.0), (1.9, 1.019), (2.0, 1.031), (2.2, 1.046), (2.5, 1.045), (2.7, 1.035), (3.0, 1.0), (3.4, 0.905), (3.8, 0.78), (4.1, 0.668), (4.4, 0.588), (4.7, 0.547), (5.0, 0.531)], "sigma": 0.02},
    ],
}


def build(detail=1.0, shell_only=False):
    body = Body(SPEC, detail)
    if not shell_only:
        details(body)
    wheels.tyre(body.kit, R, 0.34)
    wheels.rim(body.kit, w=0.34, style="plain", count=11, dish=0.05, width=0.02)
    wheels.brake(body.kit, carbon=True)
    return body.finish()


# The front wing panel behind the wheel: it keeps its height, runs inboard as a
# strap and falls to the floor as a board.
FENDER = {
    "outline": [(0.152, 0), (0.156, 0.12), (0.167, 0.25), (0.185, 0.38), (0.21, 0.51), (0.25, 0.63), (0.3, 0.76), (0.345, 0.865), (0.385, 0.922), (0.44, 0.955), (0.52, 0.974), (0.65, 0.986), (0.85, 0.997), (1.1, 1.0), (1.4, 0.998), (1.8, 0.992), (2.2, 0.985), (4.0, 0.985), (4.93, 0.94), (4.99, 0.91), (5.0, 0.8), (5.005, 0.5), (5.005, 0.1), (5.005, 0)],
    "hem": {"inset": [(0.6, 0.02), (1.0, 0.006), (4.4, 0.006), (("r", 0), 0.0)]},
    "low": {"inset": [(0.6, 0.008), (1.0, 0.002), (4.4, 0.002), (("r", 0), 0.0)]},
    "mid": {"inset": 0.0},
    "shoulder": {"inset": 0.008, "y": [(0.8, 0.695), (1.0, 0.733), (1.15, 0.738), (1.4, 0.728), (1.6, 0.712), (2.2, 0.66), (("r", 0), 0.5)], "sharp": 0.0},
    "crown": {"z": [(0.9, 0.945), (1.1, 0.955), (5.0, 0.945)], "y": [(0.9, 0.772), (1.0, 0.787), (1.1, 0.792), (1.3, 0.788), (1.5, 0.774), (1.8, 0.75), (5.0, 0.7)]},
    "top": {"z": 0.76, "y": [(0.9, 0.79), (1.1, 0.803), (1.3, 0.798), (1.5, 0.787), (1.8, 0.772), (5.0, 0.7)], "sharp": 0.0},
    "valley": {"z": 0.6, "y": [(0.9, 0.79), (1.3, 0.79), (1.8, 0.772), (5.0, 0.7)], "sharp": 0.0},
    "hip": {"z": 0.5, "y": [(0.9, 0.77), (1.3, 0.785), (1.8, 0.768), (5.0, 0.7)]},
}
# The blade over the rear pod: level from its tip out to the crest of the wing.
BLADE = {
    "top": {"z": [(2.9, 0.8), (3.6, 0.82), (4.4, 0.86)], "y": [(2.9, 0.785), (3.2, 0.782), (3.6, 0.782), (3.9, 0.806), (4.2, 0.818), (4.5, 0.8), (5.0, 0.73)], "sharp": 0.0},
    "crown": {"y": [(2.9, 0.75), (3.3, 0.752), (3.6, 0.764), (3.9, 0.8), (4.2, 0.814), (4.5, 0.807), (4.8, 0.775), (5.0, 0.745)]},
    "valley": {"z": 0.62, "y": [(2.9, 0.79), (3.6, 0.795), (4.0, 0.8), (5.0, 0.73)], "sharp": 0.0},
    "hip": {"z": 0.5, "y": [(2.9, 0.79), (3.6, 0.795), (5.0, 0.73)], "sharp": 0.0},
}
# Lamp points, placed by front view (z, y) or side view (s, y).
LAMP = [("f", 0.818, 0.558), ("f", 0.852, 0.638), ("f", 0.9, 0.668), ("s", 0.6, 0.682), ("s", 0.646, 0.68), ("s", 0.436, 0.482), ("s", 0.466, 0.262), ("f", 0.9, 0.238), ("f", 0.812, 0.432), ("f", 0.884, 0.458), ("f", 0.888, 0.55)]


def details(b):
    k = b.kit
    # The front wheel's window runs on into a gap between the wing panel, which
    # stands off the car, and the leading edge of the sidepod.
    lead = through([(1.515, 0.632), (1.58, 0.72), (1.655, 0.8), (1.78, 0.856), (1.92, 0.876), (2.06, 0.889)], 4)
    gap = rounded([(0.765, 0.668), (0.79, 0.81), (0.832, 0.95), (1.312, 0.955), (1.355, 0.905)], [0.012, 0.1, 0.02, 0.02, 0.0]) + [(1.355, 1.2), (2.3, 1.2), (2.08, 0.93)] + lead[::-1] + through([(1.47, 0.655), (1.38, 0.682), (1.3, 0.694), (1.1, 0.694), (0.9, 0.682)], 4)
    front = [(0.72, 0.1), (0.706, 0.2), (0.695, 0.3), (0.697, 0.42), (0.725, 0.53), (0.785, 0.625), (0.88, 0.705), (0.98, 0.742), (1.1, 0.755), (1.21, 0.738), (1.3, 0.685), (1.38, 0.61), (1.44, 0.52), (1.472, 0.42), (1.485, 0.3), (1.475, 0.2), (1.46, 0.1)]
    b.arch(FA, R, 0.38, poly=through(front, 3), z0=0.7, roof=False, liner=0.62)
    b.cut("top", gap, (0.0, 1.3)).free()
    _edge(b, lead, 0.02, 0.05)
    inner = through([(0.79, 0.67), (0.9, 0.682), (1.1, 0.694), (1.3, 0.694), (1.38, 0.682), (1.47, 0.655), (1.514, 0.633)], 5)
    k.loft([[b.xyz(s, b.top(s, z - 0.003) - d, z - e) for s, z in inner] for d, e in ((0.0, 0.002), (0.006, 0.0), (0.05, 0.004), (0.22, 0.03))], "shell", caps=False, closed_ring=False, mirror=True, angle=40)
    _fender(b, through(front, 3))

    # Rear wheel: opening in the flank and a hole over the tyre, half covered by
    # the blade that flies from beside the engine cover out to the wing.
    rear = [(3.86, 0.05), (3.872, 0.2), (3.885, 0.32), (3.9, 0.42), (3.94, 0.535), (4.0, 0.62), (4.09, 0.688), (4.2, 0.718), (4.3, 0.715), (4.4, 0.685), (4.5, 0.62), (4.57, 0.53), (4.612, 0.42), (4.615, 0.3), (4.58, 0.2), (4.52, 0.1)]
    b.arch(RA, R, 0.38, poly=through(rear, 3), z0=0.62, roof=False, liner=0.6)
    hole = [(3.93, 0.76), (3.965, 0.675), (4.03, 0.655), (4.29, 0.655), (4.41, 0.69), (4.5, 0.775), (4.55, 0.86), (4.5, 0.888), (4.33, 0.9), (4.15, 0.88), (4.0, 0.83)]
    b.opening("top", smooth(hole, 4), depth=0.05, floor=None, wall="shell", lip=0.006, span=(0.55, 1.0))
    _blade(b)

    _tail(b)
    _cabin(b)
    _nose(b)
    _deck(b)
    _flank(b)
    _front_wing(b)
    _rear_wing(b)
    _mirror(b)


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
    P, _ = Surface(spec).grid(0.045, 0.045)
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


def _fender(b, arch):
    k = b.kit
    bm = _sheet(b, FENDER, 1.2, 2.3)
    bm = b.trim_mesh(bm, "top", rounded([(1.359, 1.2), (1.359, 0.9), (1.645, 0.572), (1.775, 0.566), (1.645, 0.845), (1.585, 0.955), (1.64, 0.978), (2.3, 0.975), (2.3, 1.2)], [0, 0, 0.012, 0.012, 0.1, 0.0, 0, 0, 0]))
    wheel = [p for p in arch if p[0] > 1.36 and p[1] > 0.19]
    side = [(1.359, 1.0), (2.0, 1.0), (2.0, 0.735), (1.61, 0.735), (1.63, 0.7), (1.8, 0.482), (2.075, 0.2), (1.476, 0.2)] + wheel[::-1] + [(1.359, 0.62)]
    bm = b.trim_mesh(bm, "side", side)
    bm = b.trim_mesh(bm, "side", [(1.61, 0.72), (2.0, 0.72), (2.0, 1.0), (1.61, 1.0)], (0.945, 1.3), "DIFFERENCE")
    low = b.trim_mesh(bm.copy(), "side", rounded([(1.525, 0.465), (1.79, 0.465), (1.79, 0.235), (1.5, 0.235)], 0.008))
    slot = b.trim_mesh(bm.copy(), "top", rounded([(1.385, 0.805), (1.52, 0.805), (1.52, 0.855), (1.385, 0.855)], 0.006))
    for patch, shift in ((low, (0, 0.0015, 0)), (slot, (0, 0, 0.0015))):
        for v in patch.verts:
            v.co += Vector((shift[0], -shift[1], shift[2]))
        k.add(patch, "trim", mirror=True)
    k.add(b.thicken(bm, Vector((0, 0.016, -0.014))), "shell", "body", mirror=True, angle=35)
    # Upright vanes between the strap and the sidepod, and the board's inner skin.
    for s0, z0, s1, z1 in ((1.54, 0.8, 1.69, 0.79), (1.57, 0.7, 1.665, 0.7)):
        rings = []
        for f in (0.0, 0.5, 1.0):
            s, z = s0 + (s1 - s0) * f, z0 + (z1 - z0) * f
            y = 0.754 + (b.top(s1 + 0.04, z1) - 0.012 - 0.754) * f
            rings.append([b.xyz(s + d, y, z + e) for d, e in ((0, 0), (0.012, 0.005), (0.09, 0.002), (0.09, -0.002), (0.012, -0.005))])
        k.loft(rings, "carbon", mirror=True, angle=30)
    k.loft([[b.xyz(s0, y, 0.972), b.xyz(s0, y, 0.93), b.xyz(s1, y, 0.955), b.xyz(s1, y, 0.972)] for y, s0, s1 in ((0.74, 1.5, 1.58), (0.6, 1.5, 1.69), (0.482, 1.5, 1.78), (0.35, 1.5, 1.91), (0.205, 1.5, 2.05))], "carbon", mirror=True, angle=30)


def _blade(b):
    bm = _sheet(b, BLADE, 2.95, 4.6)
    edge = [(3.085, 0.566), (3.3, 0.6), (3.44, 0.628), (3.6, 0.676), (3.8, 0.745), (4.0, 0.822), (4.18, 0.88), (4.3, 0.905)]
    bm = b.trim_mesh(bm, "top", edge + [(4.32, 0.93), (4.1, 0.929), (3.9, 0.924), (3.7, 0.91), (3.6, 0.9)])
    b.kit.add(b.thicken(bm, Vector((0, 0.003, -0.01))), "shell", "body", mirror=True, angle=35)


def _edge(b, line, drop, back):
    """A rolled lip under a leading edge, going dark behind."""
    k = b.kit
    pts = [(s, b.top(s, z - 0.003), z) for s, z in line]
    n = len(pts)
    rows = [[], [], [], [], []]
    for i, (s, y, z) in enumerate(pts):
        a, c = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        t = math.hypot(c[0] - a[0], c[2] - a[2])
        ns, nz = (c[2] - a[2]) / t, -(c[0] - a[0]) / t
        for r, (d, e) in zip(rows, ((0, 0), (0.25 * drop, -0.004), (0.7 * drop, -0.003), (drop, 0.004), (drop + 0.01, back))):
            r.append(b.xyz(s + ns * e, y - d, z + nz * e))
    k.loft(rows, "shell", caps=False, closed_ring=False, mirror=True, angle=60)
    k.loft([rows[-1], [(x - 0.12, 0.16, z - 0.0) for x, y, z in rows[-1]]], "dark", caps=False, closed_ring=False, mirror=True)


def _tail(b):
    """The deck ends in a thick stepped lip over an open, slatted tail."""
    k = b.kit
    b.cut("top", [(4.952, -0.1), (4.952, 0.872), (5.2, 0.872), (5.2, -0.1)], (0.35, 1.3)).free()
    b.cut("rear", [(-0.1, 0.45), (0.872, 0.45), (0.872, 0.0), (-0.1, 0.0)], (4.9, 5.2)).free()
    zs = [0, 0.1, 0.2, 0.3, 0.42, 0.54, 0.62, 0.645, 0.66, 0.67, 0.68, 0.69, 0.705, 0.76, 0.82, 0.84, 0.855, 0.868]
    top = [(z, b.top(4.948, z)) for z in zs]
    k.loft([[b.xyz(4.95, y + 0.0, z) for z, y in top], [b.xyz(4.962, y - 0.003, z) for z, y in top], [b.xyz(4.964, y - 0.01, z) for z, y in top], [b.xyz(4.964, y - 0.036, z + (0.012 if 0.63 < z < 0.7 else 0)) for z, y in top], [b.xyz(4.9, y - 0.04, z + (0.012 if 0.63 < z < 0.7 else 0)) for z, y in top], [b.xyz(4.6, y - 0.05, z) for z, y in top]], "shell", caps=False, closed_ring=False, mirror=True, angle=40)
    # Inner face of the wing's trailing edge, and the slats that cross the tail.
    parts.panel(b, [(4.62, 0.33), (4.62, 0.69), (4.96, 0.66), (4.965, 0.33)], 0.872, 0.008, "carbon", part="body")
    parts.panel(b, [(4.62, 0.33), (4.62, 0.52), (4.94, 0.5), (4.945, 0.33)], 0.605, 0.006, "carbon", part="body")
    for i, y in enumerate((0.605, 0.553, 0.502, 0.45, 0.4, 0.35)):
        parts.blade(b, [(0.705 if i < 2 else 0.605, 4.79, y + 0.004, 0.155, -3), (0.872, 4.79, y + 0.004, 0.155, -3)], "carbon", part="body", thick=0.06, camber=0.03, n=5)
    k.loft([[b.xyz(4.66, y if y < 0.4 else b.top(4.66, z) - 0.03, z) for z in (0.0, 0.2, 0.4, 0.6, 0.66, 0.76, 0.87)] for y in (0.33, 0.6)], "dark", caps=False, closed_ring=False, mirror=True)
    for i in range(14):
        y = 0.37 + 0.0225 * i
        edge = [(z, b.hit("rear", z, y)[0][0] + 0.002) for z in (0.877, 0.89, 0.903, 0.915)]
        k.loft([[b.xyz(s, y + h + (z - 0.877) * 0.13, z) for z, s in edge] for h in (0.0, 0.01)], "dark", caps=False, closed_ring=False, mirror=True)


def _cabin(b):
    k = b.kit
    # Black glass from belt to roof, under a painted cap that narrows to the front.
    cap = through([(1.752, 0.125), (1.8, 0.205), (1.9, 0.282), (2.02, 0.328), (2.2, 0.352), (2.5, 0.358), (2.72, 0.345)], 3)
    side = [(1.75, 0.7), (2.0, 0.695), (2.4, 0.697), (2.7, 0.7), (2.87, 0.71), (2.86, 0.76), (2.8, 0.87)] + [(s, b.top(s, z)) for s, z in cap][::-1]
    door = rounded([(1.9, 0.725), (2.2, 0.72), (2.5, 0.722), (2.585, 0.76), (2.56, 0.9), (2.48, 0.945), (2.2, 0.955), (1.98, 0.945), (1.88, 0.9)], [0.03, 0.1, 0.05, 0.04, 0.05, 0.05, 0.1, 0.06, 0.04], 5)
    b.glass("side", side, pane=door, span=(0.1, 0.7), seal=False)
    base = [(1.157, 0), (1.16, 0.05), (1.172, 0.1), (1.215, 0.19), (1.28, 0.262), (1.4, 0.35), (1.5, 0.403), (1.6, 0.436), (1.69, 0.455), (1.753, 0.464)]
    crest = [(1.753, 0.126), (1.728, 0.07), (1.716, 0.03), (1.714, 0)]
    pane = [(1.23, 0), (1.235, 0.08), (1.27, 0.17), (1.35, 0.25), (1.48, 0.325), (1.6, 0.365), (1.668, 0.36), (1.692, 0.3), (1.688, 0.2), (1.665, 0.08), (1.66, 0)]
    b.glass("top", sym(through(base, 4) + through(crest, 3)), pane=sym(half_smooth(pane)), span=(0.6, 1.2), seal=False)
    # Door and roof joints.
    b.seam("side", through([(1.86, 0.955), (1.838, 0.85), (1.832, 0.74), (1.84, 0.66), (1.875, 0.625)]), 0.004, 0.006, span=(0.28, 0.7))
    b.seam("side", through([(2.62, 0.96), (2.66, 0.85), (2.665, 0.74), (2.64, 0.665), (2.58, 0.628)]), 0.004, 0.006, span=(0.28, 0.7))
    b.seam("top", through([(2.655, -0.05), (2.655, 0.15), (2.65, 0.27), (2.63, 0.34)]), 0.004, 0.006, span=(0.8, 1.2))
    b.seam("top", through([(2.6, 0.24), (2.45, 0.19), (2.25, 0.17), (2.12, 0.21), (2.06, 0.3)]), 0.003, 0.005, span=(0.8, 1.2))
    b.opening("side", oval(2.945, 0.878, 0.026, 0.045, 20, 0.35), depth=0.04, floor="dark", wall="trim", lip=0.003, span=(0.15, 0.6))
    # Roof: a small vent, two strakes and the scoop, three slots in a square mouth.
    b.opening("top", sym(rounded([(1.765, 0), (1.765, 0.045), (1.86, 0.085), (1.862, 0)], [0, 0.006, 0.006, 0])), depth=0.02, floor="dark", wall="trim", lip=0.003, span=(0.8, 1.2))
    line = [2.13 + 0.47 * i / 10 for i in range(11)]
    parts.panel(b, [(s, b.top(s, 0.225) - 0.008) for s in line] + through([(2.15, 1.045), (2.3, 1.062), (2.45, 1.082), (2.585, 1.1), (2.6, 1.06)], 3)[::-1], 0.225, 0.007, "shell", part="body", bevel=0.002)
    crest = [(2.6, 0.165, 1.0, 1.14), (2.67, 0.165, 0.99, 1.152), (2.85, 0.162, 0.95, 1.122), (3.0, 0.155, 0.92, 1.086), (3.2, 0.142, 0.87, 1.028), (3.4, 0.124, 0.81, 0.952), (3.6, 0.1, 0.745, 0.868), (3.8, 0.072, 0.69, 0.785), (4.05, 0.035, 0.62, 0.69)]
    parts.spine(b, crest, material="shell", power=7.0, n=11)
    lip = lambda f, y0, y1: [(0.165 * f * math.cos(math.pi / 2 * i / 11) ** 0.28, y0 + (y1 - y0) * math.sin(math.pi / 2 * i / 11) ** 0.28) for i in range(12)]
    rings = [[b.xyz(s, y, z) for z, y in ring] for s, ring in ((2.605, lip(1.0, 1.0, 1.1405)), (2.583, lip(1.0, 1.0, 1.137)), (2.577, lip(0.97, 1.0, 1.131)), (2.583, lip(0.93, 1.0, 1.125)), (2.64, lip(0.9, 1.0, 1.12)))]
    k.loft(rings, "shell", caps=False, closed_ring=False, mirror=True, angle=60)
    k.loft([[b.xyz(s, y, z) for z, y in lip(0.93, 0.99, 1.124) + [(0, 0.99)]] for s in (2.61, 2.65)], "dark", mirror=True)
    for z in (0.052,):
        parts.panel(b, [(2.585, 1.03), (2.582, 1.128), (2.66, 1.13), (2.66, 1.03)], z, 0.007, "shell", part="body")
    for z in (0.0,):
        k.box(b.xyz(2.755, 1.17, z), (0.15, 0.07, 0.055), "trim", bevel=0.01)
        k.box(b.xyz(2.79, 1.213, z), (0.1, 0.03, 0.12), "trim", bevel=0.008)
        k.box(b.xyz(2.735, 1.225, z), (0.03, 0.025, 0.09), "lamp_black", bevel=0.004)
    # The fin, straight topped, reaching over the wing.
    fin = [(2.83, 1.1), (2.86, 1.143), (3.6, 1.14), (4.4, 1.135), (5.125, 1.13), (5.13, 1.04), (4.99, 1.02), (4.8, 1.0), (4.79, 0.92), (4.83, 0.75), (4.93, 0.525), (4.86, 0.51), (4.4, 0.56), (3.9, 0.72), (3.4, 0.9)]
    parts.panel(b, rounded(fin, [0.01, 0.02, 0, 0, 0.006, 0.006, 0.02, 0.02, 0.05, 0.05, 0.002, 0, 0, 0, 0]), 0.0, 0.014, "shell", part="body", bevel=0.004, mirror=False)
    parts.wiper(b, 1.2, 0.42)
    parts.aerial(b, 2.42, 0.25, -0.12)
    parts.aerial(b, 2.42, 0.12, 0.12)


def _pt(b, q):
    kind, u, v = q
    return b.hit("front" if kind == "f" else "side", u, v)[0]


def _nose(b):
    k = b.kit
    # Lamps: a black panel folded round the corner, a blade of light down its edge.
    view = b.frame((0.45, 0.45, 0.88), (1, -0.1, -0.85))
    flat = lambda q: view.coords(Vector(b.p(*q)))
    corner = [flat(_pt(b, q)) for q in LAMP]
    b.opening(view, rounded(corner, 0.006), depth=0.005, floor="lamp_black", wall="lamp_black", lip=0.002, part="lights")
    line = [flat(_pt(b, q)) for q in (("s", 0.612, 0.665), ("s", 0.451, 0.482), ("s", 0.48, 0.275))]
    glow = b.patch(view, stroke(line, 0.018))
    for v in glow.verts:
        v.co -= view.look * 0.004
    k.add(b.thicken(glow, view.look * 0.006), "lamp_front", "lights", mirror=True, angle=30)
    for z, y in ((0.908, 0.628), (0.912, 0.605), (0.914, 0.57), (0.914, 0.548), (0.914, 0.512), (0.914, 0.49), (0.908, 0.433), (0.908, 0.413), (0.908, 0.383), (0.908, 0.363), (0.906, 0.332), (0.906, 0.312), (0.904, 0.282)):
        _bead(b, z, y, 0.006, 0.01)
    for z, y in ((0.838, 0.418), (0.87, 0.42), (0.87, 0.384), (0.87, 0.346)):
        _bead(b, z, y, 0.014, 0.01)
    # Second lamp on the inner leg: two blocks of six.
    quad = [(0.71, 0.4), (0.778, 0.4), (0.812, 0.25), (0.742, 0.25)]
    b.opening("front", rounded(quad, 0.004), depth=0.016, floor="lamp_black", wall="lamp_black", lip=0.003, lens="lens", part="lights", span=(-0.2, 1.0))
    for i in range(6):
        y = 0.387 - 0.023 * i - (0.006 if i > 2 else 0)
        for j in (0, 1):
            _bead(b, 0.732 + 0.0245 * j + (0.387 - y) * 0.22, y, 0.0095, 0.011)
    # Six round lamps in the lip and the meshed nostrils above.
    b.opening("front", rounded([(0.402, 0.383), (0.408, 0.424), (0.642, 0.44), (0.636, 0.399)], 0.004), depth=0.02, floor="lamp_black", wall="lamp_black", lip=0.003, part="lights", span=(-0.2, 1.0))
    for i in range(6):
        _bead(b, 0.426 + 0.0386 * i, 0.4035 + 0.0026 * i, 0.0155, 0.01)
    b.opening("front", rounded([(0.622, 0.468), (0.645, 0.508), (0.848, 0.532), (0.862, 0.526), (0.862, 0.487), (0.85, 0.479)], [0.006, 0.006, 0.01, 0.01, 0.01, 0.01]), depth=0.03, floor="mesh", wall="trim", lip=0.004, span=(-0.2, 1.0))
    # Under the lip the car is open between the two legs.
    mouth = [(0, 0.345), (0.2, 0.35), (0.4, 0.36), (0.54, 0.369), (0.585, 0.33), (0.612, 0.26), (0.64, 0.19), (0.65, 0.0), (0, 0.0)]
    b.opening("front", sym(rounded(mouth, [0, 0.05, 0.05, 0.03, 0.04, 0.05, 0.03, 0, 0])), depth=0.4, floor=None, wall="carbon", lip=0.005, span=(-0.2, 0.6))
    # Joints of the bonnet and the badge plate.
    b.seam("top", through([(0.17, 0.362), (0.35, 0.366), (0.6, 0.374), (0.83, 0.382)]), 0.004, 0.006, span=(0.35, 0.8))
    b.seam("top", through([(0.83, -0.05), (0.83, 0.2), (0.83, 0.382), (0.832, 0.53), (0.838, 0.68)]), 0.004, 0.006, span=(0.35, 0.8))
    b.seam("top", through([(0.83, 0.382), (1.0, 0.43), (1.15, 0.475), (1.25, 0.505), (1.3, 0.55), (1.31, 0.69)]), 0.004, 0.006, span=(0.35, 0.8))
    b.opening("top", rounded([(1.462, 0.468), (1.53, 0.478), (1.492, 0.6), (1.408, 0.6)], 0.006), depth=0.08, floor="dark", wall="trim", lip=0.003, span=(0.4, 0.8))
    # Hinge strip at the front of the wheel window.
    for z in (0.71, 0.8, 0.9):
        k.box(b.xyz(0.775 + 0.05 * (z - 0.71) / 0.19, b.top(0.74, z) - 0.004, z), (0.03, 0.016, 0.03), "trim", bevel=0.004, mirror=True)


def _bead(b, z, y, r, depth):
    """One round lens in a lamp."""
    s = b.hit("front", z, y)[0][0] + depth
    b.kit.lathe([(-0.004, r), (0.001, r * 0.9), (0.004, r * 0.55), (0.0055, 0)], b.xyz(s, y, z), (1, 0, 0), "lamp_front", n=10, part="lights", mirror=True)


def _deck(b):
    k = b.kit
    # Exhaust trough: a cowl rises ahead of it, the pipe blows out from beneath.
    hole = rounded([(3.76, 0.29), (3.76, 0.445), (3.87, 0.455), (4.02, 0.462), (4.4, 0.435), (4.43, 0.4), (4.42, 0.27), (4.37, 0.245), (4.0, 0.262)], [0.004, 0.004, 0.05, 0.05, 0.03, 0.03, 0.03, 0.03, 0.05])
    b.opening("top", hole, depth=lambda s, z: 0.015 + 0.13 * max(0.0, (4.42 - s) / 0.55) if s > 3.88 else 0.15, floor="dark", wall="dark", lip=0.004, span=(0.4, 0.9))
    rings = []
    for s, w, h in ((3.5, 0.05, 0.0), (3.56, 0.072, 0.02), (3.68, 0.088, 0.046), (3.8, 0.096, 0.058), (3.885, 0.098, 0.06)):
        c = 0.366 + 0.02 * max(0, (3.6 - s) / 0.1)
        rings.append([b.xyz(s, b.top(s, c + w * math.copysign(abs(math.cos(a)) ** 0.55, math.cos(a))) - 0.008 + h * math.sin(a) ** 0.55, c + w * math.copysign(abs(math.cos(a)) ** 0.55, math.cos(a))) for a in [math.pi * i / 14 for i in range(15)]])
    k.loft(rings, "shell", caps=False, closed_ring=False, sub=3, mirror=True, angle=50)
    k.loft([rings[-1], [(x + 0.004, y - 0.005, 0.366 + (z - 0.366) * 0.94) for x, y, z in rings[-1]], [(x + 0.1, 0.54, 0.366 + (z - 0.366) * 0.7) for x, y, z in rings[-1]]], "dark", caps=False, closed_ring=False, mirror=True, angle=40)
    b.exhausts.append((3.72, 0.588, 0.37, 0.033))
    ring = lambda s, a, c, y=0.588: [b.xyz(s, y + c * math.sin(t), 0.37 + a * math.cos(t)) for t in [2 * math.pi * i / 24 for i in range(24)]]
    k.loft([ring(3.7, 0.052, 0.03), ring(3.93, 0.052, 0.03), ring(3.933, 0.049, 0.027), ring(3.92, 0.047, 0.025), ring(3.7, 0.047, 0.025)], "exhaust", caps=False, part="engine", mirror=True, angle=40)
    k.loft([ring(3.8, 0.047, 0.025)[:], ring(3.801, 0.002, 0.001)], "dark", caps=False, part="engine", mirror=True)
    # Small slot in the sidepod, and fine slats over the deck and wing channel.
    b.opening("top", rounded([(2.96, 0.595), (3.1, 0.595), (3.1, 0.64), (2.96, 0.64)], 0.006), depth=0.015, floor="dark", wall="trim", lip=0.002, span=(0.5, 0.9))
    for i in range(9):
        s = 4.5 + 0.042 * i
        z0 = 0.175 + 0.004 * i
        _rib(b, s, 0.016, [z0 + (0.6 - z0) * j / 7 for j in range(8)])
    for i in range(8):
        s = 4.58 + 0.04 * i
        _rib(b, s, 0.014, [0.69 + 0.168 * j / 5 for j in range(6)])
    b.seam("top", through([(4.44, 0.0), (4.44, 0.17), (4.6, 0.165), (4.94, 0.2)]), 0.004, 0.006, span=(0.4, 0.9))
    b.seam("top", [(4.44, 0.17), (4.45, 0.4), (4.46, 0.655), (4.52, 0.75), (4.56, 0.87)], 0.004, 0.006, span=(0.4, 0.95))
    k.lathe([(-0.004, 0.0), (-0.004, 0.022), (0.003, 0.02), (0.003, 0.013), (-0.002, 0.012), (-0.002, 0)], b.xyz(4.36, b.top(4.36, 0.11) + 0.001, 0.11), (0, 1, 0), "steel", n=18, mirror=True)


def _rib(b, s, w, zs):
    """A dark slot between two slats, lying on the deck."""
    b.kit.loft([[b.xyz(s + d, b.top(s + d, z) + 0.002, z) for z in zs] for d in (0.0, w)], "dark", caps=False, closed_ring=False, mirror=True, angle=60)


def _flank(b):
    k = b.kit
    # Second board, leaning in to the corner of the sidepod.
    corners = lambda d: ([b.xyz(1.8, 0.478, 0.972 - d), b.xyz(1.95, 0.472, 0.945 - d), b.xyz(2.115, 0.462, 0.9 - d)], [b.xyz(2.08, 0.19, 0.985 - d), b.xyz(2.25, 0.19, 0.98 - d), b.xyz(2.43, 0.19, 0.968 - d)])
    a, c = corners(0.0), corners(0.012)
    k.loft([a[0] + c[0][::-1], a[1] + c[1][::-1]], "carbon", mirror=True, angle=30)
    # Shut line of the lower side panel and its access hatch.
    b.seam("side", through([(2.12, 0.485), (2.5, 0.495), (3.0, 0.525), (3.4, 0.552)]), 0.003, 0.005, span=(0.6, 1.2))
    b.panel("side", rounded([(2.7, 0.215), (2.92, 0.215), (2.92, 0.295), (2.7, 0.295)], 0.015), gap=0.003, depth=0.005, span=(0.6, 1.2))
    b.seam("top", through([(2.06, 0.5), (2.1, 0.6), (2.08, 0.7), (2.04, 0.79), (2.05, 0.88)]), 0.004, 0.006, span=(0.45, 0.8))
    b.seam("side", through([(4.68, 0.3), (4.7, 0.5), (4.69, 0.66), (4.66, 0.79)]), 0.004, 0.006, span=(0.7, 1.2))
    # Floor: a tray along the undercut, its edge turned up, and the flat bottom.
    edge = through([(1.43, 0.8), (1.45, 0.9), (1.52, 0.972), (1.7, 0.99), (2.2, 0.99), (3.0, 0.988), (3.5, 0.985), (3.86, 0.985)], 4)
    rings = []
    for s, z in edge:
        i = 0.62
        rings.append([b.xyz(s, 0.13, i), b.xyz(s, 0.128, z - 0.07), b.xyz(s, 0.14, z - 0.02), b.xyz(s, 0.144, z - 0.004), b.xyz(s, 0.136, z), b.xyz(s, 0.108, z - 0.012), b.xyz(s, 0.098, z - 0.05), b.xyz(s, 0.09, i)])
    k.loft(rings, "carbon", part="floor", mirror=True, angle=35)
    parts.floor(b, 1.4, 4.3, [(1.4, 0.5), (1.6, 0.8), (2.0, 0.93), (3.8, 0.94), (3.87, 0.62), (4.3, 0.62)], y=0.06)


def _front_wing(b):
    k = b.kit
    # A broad plane with turned down tips, a second element inside, dive planes.
    parts.blade(b, [(0, 0.125, 0.168, 0.5, 1), (0.35, 0.125, 0.168, 0.5, 1), (0.55, 0.128, 0.166, 0.52, 1), (0.7, 0.132, 0.15, 0.57, 0), (0.82, 0.155, 0.136, 0.58, 0), (0.91, 0.19, 0.13, 0.55, 0), (0.965, 0.24, 0.128, 0.51, 0), (0.993, 0.31, 0.128, 0.45, 0), (1.0, 0.4, 0.128, 0.36, 0)], thick=0.055, camber=0.02, sub=2, part="floor")
    parts.blade(b, [(0.12, 0.36, 0.205, 0.2, 6), (0.35, 0.36, 0.207, 0.2, 8), (0.6, 0.38, 0.215, 0.18, 8)], thick=0.09, camber=0.05, sub=2, part="floor")
    parts.panel(b, rounded([(0.3, 0.36), (0.46, 0.4), (0.44, 0.17), (0.27, 0.17)], 0.006), 0.12, 0.02, part="body", bevel=0.006)
    k.tube([b.xyz(0.36, 0.2, 0.39), b.xyz(0.4, 0.38, 0.47)], 0.012, "carbon", n=8, squash=0.5, mirror=True)
    curl = lambda s, z: 0.06 * max(0.0, (z - 0.88) / 0.13) ** 2 + 0.02 * max(0.0, (s - 0.25) / 0.25)
    dive = through([(0.225, 0.775), (0.205, 0.84), (0.225, 0.91), (0.275, 0.965), (0.36, 1.0), (0.48, 1.012), (0.6, 1.005)], 3) + [(0.6, 0.97), (0.45, 0.95), (0.34, 0.88), (0.29, 0.775)]
    parts.shelf(b, dive, 0.222, 0.007, "shell", part="body", bend=curl)
    k.cyl(b.xyz(0.27, 0.13, 0.905), b.xyz(0.27, 0.225, 0.905), 0.004, "steel", n=8, mirror=True)
    # Lower legs of the wings, dark at the foot.
    parts.panel(b, [(0.52, 0.12), (0.52, 0.175), (0.71, 0.18), (0.73, 0.12)], 0.965, 0.01, part="body")
    # The tub behind, a keel running back between the wheels.
    rings = []
    for s, w, y0, y1 in ((0.44, 0.17, 0.25, 0.36), (0.6, 0.24, 0.21, 0.42), (0.85, 0.3, 0.17, 0.5), (1.15, 0.34, 0.12, 0.55), (1.5, 0.46, 0.09, 0.55), (1.95, 0.62, 0.07, 0.5)):
        rings.append([b.xyz(s, y, z) for z, y in ((0, y0), (w * 0.5, y0 + 0.012), (w * 0.85, y0 + 0.06), (w, y0 + 0.14), (w, y1), (0, y1))])
    k.loft(rings, "carbon", sub=2, mirror=True, angle=40)
    # Wishbones, pushrod and track rod.
    for a, c, r in (((0.93, 0.5, 0.3), (1.12, 0.52, 0.66), 0.014), ((1.33, 0.5, 0.38), (1.15, 0.52, 0.66), 0.014), ((0.9, 0.27, 0.27), (1.12, 0.23, 0.66), 0.014), ((1.38, 0.27, 0.38), (1.15, 0.23, 0.66), 0.014), ((1.06, 0.56, 0.32), (1.13, 0.27, 0.64), 0.012), ((0.98, 0.37, 0.28), (1.0, 0.39, 0.68), 0.01)):
        k.tube([b.xyz(*a), b.xyz(*c)], r, "carbon" if r > 0.01 else "steel", n=8, squash=0.55, mirror=True)
    # Duct floor climbing from behind the wheel into the sidepod.
    k.loft([[b.xyz(s, y, z) for s, y, z in ((1.47, 0.3, 0.45), (1.47, 0.3, 0.92))], [b.xyz(s, y, z) for s, y, z in ((1.75, 0.41, 0.5), (1.75, 0.41, 0.94))], [b.xyz(s, y, z) for s, y, z in ((2.05, 0.46, 0.5), (2.05, 0.46, 0.88))]], "carbon", caps=False, closed_ring=False, mirror=True, sub=2)


def _rear_wing(b):
    k = b.kit
    # A straight wing of two pieces between the plates, hung on the fin.
    parts.blade(b, [(0, 4.84, 0.915, 0.19, 5), (0.9, 4.84, 0.915, 0.19, 5)], "shell", thick=0.11, camber=0.06, n=16)
    parts.blade(b, [(0, 5.015, 0.95, 0.105, 16), (0.9, 5.015, 0.95, 0.105, 16)], "shell", thick=0.1, camber=0.05)
    for z in (0.33, 0.62):
        k.tube([b.xyz(4.985, 0.945, z), b.xyz(4.985, 0.975, z), b.xyz(5.02, 0.99, z), b.xyz(5.05, 0.965, z)], 0.006, "trim", n=8, squash=0.6, mirror=True)
    plate = rounded([(4.75, 0.885), (4.84, 1.15), (5.09, 1.15), (5.092, 0.865), (5.0, 0.755), (4.99, 0.70), (4.76, 0.74), (4.775, 0.8)], [0.02, 0.015, 0.01, 0.02, 0.05, 0.01, 0.01, 0.05])
    parts.panel(b, plate, 0.907, 0.013, "shell", part="wing", bevel=0.004, bend=lambda s, y: -0.03 * max(0.0, (0.87 - y) / 0.1))
    # Gearbox, crash box, arms and driveshafts under the deck.
    k.box(b.xyz(4.45, 0.38, 0), (0.4, 0.24, 0.26), "cast", bevel=0.03)
    k.box(b.xyz(4.78, 0.4, 0), (0.34, 0.11, 0.15), "carbon", bevel=0.012)
    parts.rain_light(b, 4.96, 0.4, w=0.09, h=0.08, rows=(4, 4, 4))
    k.cyl(b.xyz(RA, 0.355, 0.12), b.xyz(RA, 0.355, 0.62), 0.021, "steel", n=14, mirror=True)
    for a, c, r in (((4.52, 0.46, 0.13), (4.27, 0.5, 0.63), 0.014), ((4.05, 0.46, 0.16), (4.24, 0.5, 0.63), 0.014), ((4.55, 0.3, 0.13), (4.27, 0.22, 0.63), 0.014), ((4.05, 0.3, 0.16), (4.24, 0.22, 0.63), 0.014), ((4.55, 0.42, 0.13), (4.45, 0.36, 0.63), 0.01)):
        k.tube([b.xyz(*a), b.xyz(*c)], r, "steel", n=8, squash=0.6, mirror=True)
    # Diffuser: a level tray out to a plate each side, boxes beyond them.
    n = 10
    line = [(4.15 + 0.85 * i / n, 0.06 + 0.23 * (i / n) ** 1.4) for i in range(n + 1)]
    k.loft([[b.xyz(s, y, 0), b.xyz(s, y, 0.612), b.xyz(s, y + 0.016, 0.612), b.xyz(s, y + 0.016, 0)] for s, y in line], "carbon", part="floor", mirror=True, angle=30)
    parts.panel(b, line[::2] + [(5.005, 0.375), (5.005, 0.1), (4.95, 0.07), (4.5, 0.05)], 0.612, 0.01, part="floor")
    parts.panel(b, line[2::2] + [(5.0, 0.12), (4.9, 0.08), (4.5, 0.05)], 0.33, 0.006, part="floor")
    k.loft([[b.xyz(s, 0.05, 0), b.xyz(s, 0.05, 0.09), b.xyz(s, y + 0.005, 0.09), b.xyz(s, y + 0.005, 0)] for s, y in line[4:]], "carbon", part="floor", mirror=True, angle=30)
    k.loft([[b.xyz(4.7, 0.5, 0.15), b.xyz(4.7, 0.375, 0.61)], [b.xyz(4.95, 0.485, 0.18), b.xyz(4.96, 0.375, 0.61)]], "carbon", caps=False, closed_ring=False, part="body", mirror=True)
    rings = []
    for s, y in ((4.6, 0.1), (4.7, 0.108), (4.85, 0.12), (4.97, 0.13), (5.0, 0.135)):
        o = b.side(min(s, 4.9), 0.42) + 0.004
        rings.append([b.xyz(s, 0.325, 0.615), b.xyz(s, 0.325, o), b.xyz(s, y + 0.06, o + 0.006), b.xyz(s, y, o - 0.02), b.xyz(s, y - 0.01, 0.615)])
    k.loft([[(x, y, z) for x, y, z in r] + [(x, y + dy, z + dz) for (x, y, z), dy, dz in zip(r[::-1], (0.01, 0.01, 0.0, -0.01, -0.01), (0, -0.008, -0.012, -0.012, 0))] for r in rings], "carbon", part="floor", mirror=True, angle=30)
    k.loft([[b.xyz(4.62, 0.09, z), b.xyz(4.62, 0.33, z)] for z in (0.61, 0.95)], "dark", caps=False, closed_ring=False, part="floor", mirror=True)


def _mirror(b):
    """A low black shell, round in front and cut square, on a post on the strap."""
    k = b.kit
    rings = []
    for s, z, w, up, down in ((1.462, 0.925, 0.006, 0.004, 0.004), (1.475, 0.925, 0.036, 0.018, 0.014), (1.505, 0.927, 0.062, 0.029, 0.024), (1.56, 0.93, 0.079, 0.037, 0.032), (1.64, 0.934, 0.083, 0.04, 0.038), (1.715, 0.936, 0.083, 0.04, 0.04), (1.722, 0.936, 0.079, 0.036, 0.036), (1.708, 0.936, 0.075, 0.032, 0.032)):
        sweep = 0.2 * min(1.0, (s - 1.46) / 0.2)
        rings.append([b.xyz(s - sweep * w * math.copysign(abs(math.cos(a)) ** 0.7, math.cos(a)), 0.852 + (up if math.sin(a) > 0 else down) * math.copysign(abs(math.sin(a)) ** 0.7, math.sin(a)), z + w * math.copysign(abs(math.cos(a)) ** 0.7, math.cos(a))) for a in [2 * math.pi * i / 20 for i in range(20)]])
    k.loft(rings[:6], "carbon", mirror=True, angle=50, caps=False, sub=2)
    k.loft(rings[5:], "carbon", mirror=True, angle=30, caps=False)
    k.loft([[(x + 0.004 * n, y, z) for x, y, z in rings[-1]] for n in (0, 1)], "chrome", mirror=True, angle=20)
    k.loft([[b.xyz(s, y, z) for s, z in ((s0, 0.905), (s0 + 0.02, 0.915), (s1, 0.913), (s1 + 0.01, 0.905), (s1, 0.897), (s0 + 0.02, 0.895))] for y, s0, s1 in ((0.76, 1.5, 1.6), (0.822, 1.52, 1.64))], "carbon", mirror=True, angle=40)
