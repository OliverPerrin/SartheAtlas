"""Alpine A424.

What makes it an A424: the arrowhead nose, a dark triangle running up to the
screen between two bare wings; triangular lamps drawn like the sign on the
badge; a wide-open mouth over a swept splitter; the flank folded into one long
crease from the number panel to the rear wheel; and a tail whose lights are an
arrow of red line pointing in under a tall fin.
"""
import math

import numpy as np

from kit import parts, wheels
from kit.build import Body
from kit.shapes2d import half_smooth, rounded, smooth, sym, through

L = 5.1
FA, RA, R = 1.109, 4.257, 0.355

# Height of the deck's rear edge across the car.
TAIL = [(0, 0.25, 0.45, 0.55, 0.65, 0.8, 0.9, 0.93), (0.436, 0.462, 0.482, 0.51, 0.565, 0.65, 0.704, 0.72)]

SPEC = {
    "id": "alpine",
    "L": L,
    "axles": (FA, RA),
    "wheel": (R, 0.78),
    "tris": 9500,
    "outline": [(0.086, 0), (0.099, 0.1), (0.13, 0.2), (0.165, 0.3), (0.202, 0.4), (0.24, 0.5), (0.275, 0.58), (0.335, 0.69), (0.41, 0.8), (0.475, 0.878), (0.54, 0.934), (0.62, 0.968), (0.75, 0.986), (0.92, 0.994), (1.109, 0.998), (1.4, 0.994), (2.0, 0.988), (2.6, 0.985), (3.3, 0.985), (3.7, 0.989), (4.1, 0.998), (4.4, 0.996), (4.7, 0.985), (4.92, 0.974), (4.982, 0.965), (4.998, 0.935), (5.004, 0.86), (5.006, 0.7), (5.008, 0.4), (5.009, 0)],
    "outline_sigma": 0.012,
    "sigma": 0.022,
    "lower": [
        {"name": "hem", "inset": [(("f", 0), 0.09), (("f", 0.5), 0.07), (("f", 0.68), 0.02), (0.5, 0.008), (1.0, 0.008), (4.6, 0.01), (("r", 0.8), 0.02), (("r", 0), 0.03)], "y": [(("f", 0), 0.13), (("f", 0.3), 0.14), (("f", 0.6), 0.1), (("f", 0.8), 0.06), (0.6, 0.055), (1.5, 0.09), (3.9, 0.09), (4.2, 0.19), (4.6, 0.285), (("r", 0.8), 0.285), (("r", 0), 0.29)]},
        {"name": "low", "inset": [(("f", 0), 0.17), (("f", 0.5), 0.15), (("f", 0.66), 0.06), (("f", 0.8), 0.006), (0.6, 0.0), (1.4, 0.0), (4.5, 0.002), (("r", 0.8), 0.008), (("r", 0), 0.012)], "y": [(("f", 0), 0.25), (("f", 0.6), 0.26), (0.6, 0.25), (1.1, 0.3), (1.6, 0.2), (3.9, 0.2), (4.3, 0.33), (4.7, 0.36), (("r", 0), 0.36)]},
        {"name": "mid", "inset": [(("f", 0), 0.012), (("f", 0.6), 0.012), (0.6, 0.002), (1.4, 0.0), (("r", 0), 0.0)], "y": [(("f", 0), 0.35), (("f", 0.3), 0.366), (("f", 0.5), 0.388), (("f", 0.7), 0.418), (("f", 0.9), 0.452), (0.62, 0.462), (0.8, 0.45), (1.1, 0.5), (1.5, 0.5), (1.75, 0.485), (2.0, 0.482), (2.5, 0.48), (3.3, 0.48), (3.6, 0.48), (3.9, 0.47), (4.28, 0.5), (4.65, 0.47), (("r", 0.9), 0.47), (("r", 0.5), 0.42), (("r", 0), 0.42)], "sharp": [(("f", 0), 0.9), (("f", 0.9), 0.8), (0.7, 0), (1.6, 0), (1.8, 0.7), (3.2, 0.7), (3.45, 0)]},
        {"name": "shoulder", "inset": [(("f", 0), 0.0), (("f", 0.6), 0.004), (0.55, 0.012), (0.7, 0.022), (1.0, 0.024), (1.4, 0.02), (1.65, 0.014), (1.75, 0.03), (2.0, 0.036), (2.8, 0.034), (3.1, 0.026), (3.5, 0.016), (4.1, 0.026), (4.7, 0.026), (("r", 0.93), 0.012), (("r", 0.8), 0.01), (("r", 0), 0.006)], "y": [(("f", 0), 0.366), (("f", 0.3), 0.383), (("f", 0.5), 0.405), (("f", 0.7), 0.44), (("f", 0.9), 0.49), (0.6, 0.555), (0.7, 0.62), (0.8, 0.658), (0.95, 0.686), (1.1, 0.696), (1.3, 0.69), (1.45, 0.675), (1.55, 0.64), (1.65, 0.565), (1.72, 0.52), (1.85, 0.522), (2.5, 0.524), (2.9, 0.53), (3.1, 0.565), (3.25, 0.6), (3.4, 0.62), (3.6, 0.655), (3.9, 0.7), (4.1, 0.716), (4.35, 0.716), (4.6, 0.7), (4.8, 0.69), *((("r", z), y) for z, y in zip(*TAIL))]},
    ],
    "upper": [
        {"name": "crown", "z": [(0, 0.5), (0.3, 0.6), (0.4, 0.72), (0.5, 0.82), (0.6, 0.87), (0.8, 0.91), (1.1, 0.92), (1.45, 0.915), (1.65, 0.925), (1.8, 0.91), (2.8, 0.905), (3.2, 0.9), (4.0, 0.918), (4.7, 0.912), (5.0, 0.9)], "y": [(0.09, 0.368), (0.2, 0.402), (0.3, 0.452), (0.4, 0.518), (0.5, 0.58), (0.6, 0.637), (0.7, 0.68), (0.8, 0.702), (0.95, 0.716), (1.1, 0.722), (1.3, 0.717), (1.45, 0.706), (1.52, 0.68), (1.6, 0.614), (1.68, 0.552), (1.75, 0.546), (2.0, 0.55), (2.8, 0.55), (2.9, 0.558), (3.0, 0.58), (3.1, 0.605), (3.2, 0.63), (3.3, 0.652), (3.45, 0.683), (3.6, 0.716), (3.8, 0.75), (4.0, 0.765), (4.25, 0.768), (4.5, 0.755), (4.7, 0.738), (4.9, 0.725), (5.0, 0.712)]},
        {"name": "saddle", "z": [(0, 0.45), (0.3, 0.54), (0.4, 0.63), (0.5, 0.72), (0.6, 0.76), (0.8, 0.775), (1.1, 0.775), (1.45, 0.79), (1.65, 0.8), (1.8, 0.78), (2.8, 0.77), (4.0, 0.765), (4.7, 0.77), (5.0, 0.77)], "y": [(0.09, 0.368), (0.2, 0.404), (0.3, 0.452), (0.4, 0.514), (0.5, 0.574), (0.6, 0.628), (0.7, 0.673), (0.8, 0.7), (0.95, 0.716), (1.1, 0.724), (1.3, 0.719), (1.45, 0.704), (1.52, 0.676), (1.6, 0.61), (1.68, 0.556), (1.75, 0.552), (2.0, 0.556), (2.8, 0.557), (2.88, 0.572), (3.0, 0.604), (3.2, 0.655), (3.4, 0.706), (3.6, 0.75), (3.8, 0.776), (4.0, 0.784), (4.25, 0.785), (4.5, 0.77), (4.65, 0.746), (4.8, 0.71), (4.9, 0.675), (5.0, 0.645)]},
        {"name": "top", "z": [(0, 0.38), (0.3, 0.48), (0.5, 0.59), (0.6, 0.625), (0.8, 0.63), (1.1, 0.618), (1.4, 0.64), (1.55, 0.7), (1.68, 0.72), (1.8, 0.68), (2.8, 0.66), (3.2, 0.66), (3.9, 0.625), (4.1, 0.612), (4.4, 0.612), (4.7, 0.62), (5.0, 0.62)], "y": [(0.09, 0.368), (0.2, 0.405), (0.3, 0.45), (0.4, 0.504), (0.5, 0.558), (0.6, 0.612), (0.7, 0.662), (0.8, 0.692), (0.95, 0.714), (1.1, 0.727), (1.3, 0.722), (1.42, 0.702), (1.5, 0.665), (1.6, 0.594), (1.68, 0.562), (1.8, 0.56), (2.0, 0.563), (2.8, 0.564), (2.88, 0.578), (3.0, 0.608), (3.2, 0.658), (3.4, 0.708), (3.6, 0.752), (3.8, 0.775), (4.0, 0.782), (4.25, 0.782), (4.45, 0.766), (4.6, 0.732), (4.75, 0.662), (4.85, 0.613), (4.95, 0.572), (5.0, 0.552)], "sharp": [(0.5, 0), (0.8, 0.6), (1.4, 0.6), (1.6, 0)]},
        {"name": "valley", "z": [(0, 0.3), (0.3, 0.38), (0.5, 0.47), (0.8, 0.525), (1.1, 0.53), (1.5, 0.55), (1.8, 0.53), (2.2, 0.53), (2.8, 0.53), (3.2, 0.52), (3.6, 0.51), (4.3, 0.5), (4.7, 0.49), (5.0, 0.48)], "y": [(0.09, 0.368), (0.2, 0.404), (0.3, 0.441), (0.4, 0.468), (0.6, 0.507), (0.8, 0.54), (1.0, 0.57), (1.1, 0.582), (1.4, 0.584), (1.7, 0.574), (2.5, 0.572), (3.0, 0.572), (3.5, 0.568), (4.0, 0.556), (4.3, 0.543), (4.6, 0.52), (4.8, 0.503), (5.0, 0.49)]},
        {"name": "foot", "z": [(0, 0.25), (0.3, 0.33), (0.5, 0.41), (1.0, 0.45), (1.2, 0.36), (1.3, 0.345), (1.4, 0.36), (1.5, 0.385), (1.6, 0.41), (1.8, 0.452), (2.0, 0.48), (2.3, 0.494), (2.6, 0.488), (2.8, 0.467), (3.0, 0.433), (3.3, 0.38), (3.6, 0.345), (4.0, 0.34), (5.0, 0.36)], "y": [(0.09, 0.368), (0.2, 0.404), (0.3, 0.441), (0.45, 0.472), (0.65, 0.512), (0.9, 0.552), (1.1, 0.584), (1.3, 0.591), (1.6, 0.592), (2.5, 0.59), (3.0, 0.59), (3.3, 0.586), (3.6, 0.577), (4.0, 0.561), (4.4, 0.515), (4.8, 0.486), (5.0, 0.474)], "sharp": [(1.15, 0), (1.4, 0.6), (2.6, 0.6), (3.3, 0)]},
        {"name": "hip", "z": [(0, 0.2), (0.5, 0.33), (1.0, 0.36), (1.2, 0.31), (1.3, 0.312), (1.4, 0.33), (1.5, 0.353), (1.6, 0.377), (1.7, 0.4), (1.8, 0.42), (2.0, 0.442), (2.3, 0.452), (2.6, 0.448), (2.8, 0.43), (3.0, 0.395), (3.2, 0.352), (3.4, 0.312), (3.6, 0.28), (3.8, 0.25), (4.0, 0.24), (5.0, 0.24)], "y": [(0.09, 0.368), (0.2, 0.404), (0.3, 0.441), (0.45, 0.476), (0.65, 0.515), (0.9, 0.554), (1.1, 0.584), (1.2, 0.602), (1.3, 0.643), (1.4, 0.68), (1.5, 0.712), (1.6, 0.737), (1.7, 0.757), (1.8, 0.77), (2.0, 0.782), (2.3, 0.785), (2.6, 0.78), (2.8, 0.765), (3.0, 0.745), (3.2, 0.722), (3.4, 0.694), (3.6, 0.655), (3.8, 0.612), (4.0, 0.57), (4.4, 0.508), (4.8, 0.472), (5.0, 0.458)], "sigma": 0.02},
        {"name": "rail", "z": [(0, 0.12), (0.5, 0.22), (1.0, 0.23), (1.2, 0.21), (1.4, 0.245), (1.6, 0.3), (1.8, 0.322), (2.0, 0.332), (2.3, 0.336), (2.6, 0.33), (2.8, 0.31), (3.0, 0.28), (3.2, 0.245), (3.4, 0.212), (3.6, 0.18), (3.8, 0.16), (4.0, 0.15), (5.0, 0.15)], "y": [(0.09, 0.368), (0.2, 0.404), (0.3, 0.441), (0.45, 0.476), (0.65, 0.515), (0.9, 0.552), (1.1, 0.584), (1.17, 0.602), (1.25, 0.655), (1.3, 0.695), (1.4, 0.76), (1.5, 0.813), (1.6, 0.852), (1.7, 0.884), (1.8, 0.907), (2.0, 0.934), (2.3, 0.947), (2.6, 0.942), (2.8, 0.92), (3.0, 0.886), (3.2, 0.853), (3.4, 0.803), (3.6, 0.744), (3.8, 0.683), (4.0, 0.614), (4.2, 0.56), (4.5, 0.505), (4.8, 0.466), (5.0, 0.448)], "sigma": 0.02},
        {"name": "roof", "z": [(0, 0.06), (0.5, 0.11), (1.0, 0.12), (1.3, 0.135), (1.6, 0.175), (2.0, 0.2), (2.6, 0.2), (3.0, 0.165), (3.5, 0.12), (4.0, 0.09), (5.0, 0.09)], "y": [(0.09, 0.367), (0.2, 0.403), (0.3, 0.44), (0.45, 0.475), (0.65, 0.515), (0.9, 0.548), (1.1, 0.586), (1.15, 0.608), (1.2, 0.65), (1.3, 0.738), (1.4, 0.81), (1.5, 0.862), (1.6, 0.9), (1.7, 0.93), (1.8, 0.955), (2.0, 0.985), (2.3, 1.003), (2.6, 1.0), (2.8, 0.983), (3.0, 0.95), (3.2, 0.922), (3.4, 0.874), (3.6, 0.815), (3.8, 0.755), (3.87, 0.733), (3.96, 0.655), (4.05, 0.622), (4.2, 0.582), (4.5, 0.512), (4.8, 0.464), (5.0, 0.445)], "sigma": 0.02},
        {"name": "centre", "z": [(0, 0)], "y": [(0.09, 0.367), (0.2, 0.403), (0.3, 0.44), (0.45, 0.475), (0.65, 0.516), (0.9, 0.548), (1.1, 0.588), (1.14, 0.608), (1.2, 0.664), (1.25, 0.714), (1.3, 0.758), (1.4, 0.83), (1.5, 0.881), (1.6, 0.918), (1.7, 0.948), (1.8, 0.972), (1.9, 0.99), (2.0, 1.003), (2.2, 1.016), (2.4, 1.02), (2.6, 1.016), (2.8, 1.0), (3.0, 0.97), (3.2, 0.935), (3.4, 0.887), (3.6, 0.828), (3.8, 0.765), (3.87, 0.742), (3.96, 0.665), (4.05, 0.63), (4.2, 0.588), (4.5, 0.515), (4.8, 0.464), (5.0, 0.445)], "sigma": 0.02},
    ],
}


def build(detail=1.0, shell_only=False):
    body = Body(SPEC, detail)
    if not shell_only:
        details(body)
        wheels.tyre(body.kit, R, 0.34)
        wheels.rim(body.kit, w=0.34, style="plain", count=12, dish=0.055, width=0.014)
        wheels.brake(body.kit, carbon=True)
    return body.finish()


def details(b):
    k = b.kit
    # Behind the rear wheel the flank stops above a wake plate that turns under.
    under = [(0.0, 0.287), (0.004, 0.262), (0.022, 0.225), (0.06, 0.18), (0.12, 0.142), (0.2, 0.112), (0.3, 0.093), (0.38, 0.087)]
    for grow, material in ((0.0, "carbon"), (0.014, "dark")):
        rings = [[b.xyz(4.62 + 0.35 * f, y + grow * (d / 0.38), (b.side(min(4.96, 4.62 + 0.35 * f), 0.3) or 0.97) - d - grow) for d, y in under] for f in (0, 0.33, 0.66, 1)]
        k.loft(rings, material, closed_ring=False, caps=False, mirror=True, angle=45, part="floor")
    k.loft([[b.xyz(4.97, y, 0.965 - d), b.xyz(4.97, y + 0.014 * (d / 0.38), 0.965 - d - 0.014)] for d, y in under], "carbon", closed_ring=False, caps=False, mirror=True, part="floor")

    # Wheel wings, open over the tyre behind a sloping floor.
    front = [(0.712, 0.1), (0.703, 0.2), (0.702, 0.3), (0.715, 0.43), (0.76, 0.55), (0.84, 0.632), (0.95, 0.688), (1.1, 0.709), (1.22, 0.699), (1.33, 0.65), (1.41, 0.57), (1.455, 0.47), (1.47, 0.35), (1.47, 0.1)]
    n = len(k.pieces)
    b.arch(FA, R, 0.37, poly=through(front, 4), z0=0.75, wall="carbon", roof=False, liner=0.56)
    rear = [(3.885, 0.1), (3.883, 0.22), (3.888, 0.35), (3.91, 0.46), (3.955, 0.56), (4.02, 0.635), (4.11, 0.69), (4.2, 0.712), (4.28, 0.714), (4.38, 0.703), (4.48, 0.66), (4.56, 0.585), (4.607, 0.49), (4.62, 0.4), (4.62, 0.29), (4.62, 0.1)]
    b.arch(RA, R, 0.38, poly=through(rear, 4), z0=0.75, wall="carbon", roof=False, liner=0.56)
    _drop(b, k.pieces[n:], "carbon", lambda s, y, z: s > 4.5 and y < 0.286)
    over = rounded([(0.615, 0.664), (1.19, 0.668), (1.27, 0.695), (1.33, 0.76), (1.425, 0.952), (1.25, 0.962), (1.05, 0.95), (0.83, 0.918), (0.755, 0.89), (0.7, 0.79)], [0.02, 0.05, 0.05, 0.05, 0.012, 0.05, 0.1, 0.05, 0.04, 0.1], 4)
    b.opening("top", over, depth=lambda s, z: 0.02 + 0.05 * _ramp(s, 0.63, 0.8), floor=None, wall="shell", span=(0.3, 1.0))
    parts.ramp(b, over, 0.62, 0.82, 0.004, 0.09)
    aft = rounded([(3.975, 0.712), (4.2, 0.698), (4.43, 0.698), (4.475, 0.74), (4.562, 0.925), (4.35, 0.93), (4.07, 0.925), (4.02, 0.86)], [0.03, 0.05, 0.03, 0.04, 0.02, 0.1, 0.05, 0.05], 4)
    b.opening("top", aft, depth=0.05, floor=None, wall="shell", span=(0.4, 1.0))
    parts.ramp(b, aft, 3.97, 4.09, 0.02, 0.07)

    _flank(b)
    # Under the leading edge of the rear wing: the radiator intake.
    gap = b.frame((3.2, 0.57, 0.95), (0.0, -0.42, -0.9))
    way = math.copysign(1, _at(b, gap, [(3.3, 0.57, 0.95)])[0][0])
    mouth = [(s, y, b.side(s, y)) for s, y in ((2.92, 0.545), (3.02, 0.577), (3.14, 0.606), (3.25, 0.62), (3.315, 0.609), (3.38, 0.56), (3.44, 0.507), (3.3, 0.504), (3.05, 0.518))]
    b.opening(gap, rounded(_at(b, gap, mouth), [0.004, 0.06, 0.06, 0.03, 0.03, 0.03, 0.004, 0.05, 0.05], 4), depth=lambda u, v: 0.004 + 0.13 * _ramp(u * way, -0.24, 0.1), floor=[("dark", [(0.02 * way, -1), (0.02 * way, 1), (way, 1), (way, -1)]), ("shell", None)], wall="shell", span=(-0.2, 0.25), lip=0.003)
    # Four blades slashed across the shoulder.
    _louvre(b, [(2.125, 0.612), (2.31, 0.785), (2.83, 0.915), (2.61, 0.607)], 4)

    _cabin(b)
    _nose(b)
    _lamps(b)
    _splitter(b)
    _mirrors(b)
    _roof(b)
    _tail(b)
    parts.floor(b, 0.6, 4.4, [(0.6, 0.6), (1.45, 0.62), (1.55, 0.95), (3.8, 0.965), (3.9, 0.6), (4.4, 0.6)])
    parts.shelf(b, [(1.5, 0.8), (1.5, 0.995), (3.6, 0.995), (3.87, 0.98), (3.87, 0.8)], 0.075, 0.014)
    parts.wiper(b, 1.215, 0.3)
    parts.aerial(b, 0.98, 0.42, -0.19, puck=False)
    parts.aerial(b, 1.81, 0.15, -0.17, puck=False)


def _ramp(x, a, b):
    return max(0.0, min(1.0, (x - a) / (b - a)))


def _drop(b, pieces, material, test):
    """Removes the faces of finished pieces whose middle passes test(s, y, z)."""
    import bmesh

    for obj, _, name, *_ in pieces:
        if name != material:
            continue
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        mid = [(f, f.calc_center_median()) for f in bm.faces]
        bmesh.ops.delete(bm, geom=[f for f, c in mid if test(b.L / 2 - c.x, c.z, -c.y)], context="FACES")
        bm.to_mesh(obj.data)
        bm.free()


def _at(b, view, points):
    """Outline in a view from points (s, y, z) in space."""
    return [tuple(view.coords(b.p(*q))) for q in points]


def _flank(b):
    """The folded flank: under one long crease the side leans in behind the number
    panel, then comes back out along a line that climbs to the rear wheel."""
    import bmesh
    from mathutils import Vector

    crease, foot = 0.483, 0.2
    a, c = (2.5, 0.212), (3.42, crease)
    valley = lambda s: a[1] + (c[1] - a[1]) * _ramp(s, a[0], c[0])
    deep = lambda s: 0.135 * (1 - _ramp(s, a[0], c[0]))

    def depth(co):
        s, y = b.L / 2 - co.x, co.z
        v = valley(s)
        f = (crease - y) / max(1e-4, crease - v) if y > v else (y - foot) / max(1e-4, v - foot)
        return Vector((0, 1, 0)) * (deep(s) * max(0.0, min(1.0, f)))

    patch = b.cut("side", [(2.035, crease), (2.285, foot), (3.62, foot), (3.42, crease)], span=(0.5, 1.2))
    for p, q in ((a, c), ((2.0, a[1]), a), ((2.5, foot), (3.42, 0.34)), *(((s, 0), (s, 1)) for s in np.linspace(2.1, 3.4, 14))):
        ds, dy = q[0] - p[0], q[1] - p[1]
        bmesh.ops.bisect_plane(patch, geom=patch.verts[:] + patch.edges[:] + patch.faces[:], plane_co=(b.L / 2 - p[0], 0, p[1]), plane_no=(dy, 0, ds))
    b.kit.add(b._walls(patch, [(lambda co: depth(co) * 0.5, 0.0), (depth, 0.0)]), "carbon", mirror=True, angle=40)
    for v in patch.verts:
        v.co += depth(v.co)
    b.kit.add(patch, "shell", mirror=True, angle=25)
    # Number panel, sill and the diagonal blade ahead of the rear wheel in carbon.
    b.recolour("side", [(1.4, 0.0), (1.4, 0.43), (2.03, 0.43), (2.03, 0.485), (2.036, 0.485), (2.29, 0.199), (3.62, 0.199), (3.415, 0.486), (3.53, 0.486), (3.735, 0.255), (3.95, 0.25), (3.95, 0.0)], "carbon", span=(0.5, 1.2))
    b.seam("side", [(1.655, 0.545), (1.66, 0.43)], 0.004, 0.005, span=(0.6, 1.2))
    b.seam("side", [(1.47, 0.43), (2.03, 0.43)], 0.003, 0.003, span=(0.6, 1.2))


def _louvre(b, quad, count):
    """A slanted grid of slots over the shoulder: dark, with painted blades."""
    b.opening("top", rounded(quad, 0.01), depth=0.045, floor="dark", wall="shell", span=(0.4, 0.9))
    (a, c, d, e) = quad
    mix = lambda p, q, t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
    for i in range(count):
        t0, t1 = (i + 0.24) / count, (i + 0.98) / count
        near = [mix(a, e, t0), mix(a, e, t1)]
        far = [mix(c, d, t0), mix(c, d, t1)]
        rings = []
        for f in (0.0, 0.25, 0.5, 0.75, 1.0):
            p, q = mix(near[0], far[0], f), mix(near[1], far[1], f)
            yp, yq = b.top(*p) - 0.03, b.top(*q) - 0.001
            m = mix(p, q, 0.55)
            ym = b.top(*m) - 0.007
            rings.append([b.xyz(p[0], yp, p[1]), b.xyz(m[0], ym, m[1]), b.xyz(q[0], yq, q[1]), b.xyz(q[0], yq - 0.004, q[1]), b.xyz(m[0], ym - 0.004, m[1]), b.xyz(p[0], yp - 0.004, p[1])])
        b.kit.loft(rings, "shell", mirror=True, angle=40)


def _cabin(b):
    """A round canopy under a painted cap, with the door window in its own frame."""
    # The cap's edge runs in one line from the screen to the back of the door.
    cap = through([(1.468, 0.0), (1.474, 0.08), (1.502, 0.16), (1.552, 0.24)] + [(s, b.side(s, y)) for s, y in ((1.64, 0.862), (1.74, 0.866), (1.85, 0.868), (2.0, 0.87))], 5)
    brow = b.cut("top", [(1.468, -0.05)] + cap + [(2.0, -0.05)], span=(0.75, 1.2))
    side = [(1.5, 0.64), (1.6, 0.645), (1.7, 0.648), (1.9, 0.653), (2.3, 0.66), (2.38, 0.677), (2.5, 0.742), (2.64, 0.838), (2.625, 0.872), (2.3, 0.874), (2.0, 0.87), (1.5, 0.9)]
    window = rounded([(1.998, 0.712), (1.998, 0.838), (2.5, 0.842), (2.5, 0.8), (2.44, 0.785), (2.36, 0.728), (2.29, 0.7)], [0.03, 0.02, 0.02, 0.01, 0.02, 0.02, 0.02])
    b.glass("side", side, pane=window, span=(0.2, 0.52), seal=False)
    edge = half_smooth([(1.19, 0), (1.197, 0.08), (1.222, 0.17), (1.27, 0.25), (1.36, 0.315), (1.5, _foot(b, 1.5, 0.642)), (1.62, _foot(b, 1.62, 0.665)), (1.72, _foot(b, 1.72, 0.68)), (1.85, 0.43)], 3)
    screen = [q for q in edge if q[0] < 1.71] + [(1.72, _foot(b, 1.72, 0.68)), (1.72, 0.0)]
    pane = [(1.205, 0), (1.213, 0.09), (1.242, 0.18), (1.3, 0.25), (1.4, 0.308), (1.52, 0.348), (1.66, 0.376), (1.66, 0.34), (1.58, 0.295), (1.5, 0.22), (1.45, 0.13), (1.435, 0)]
    b.glass("top", sym(screen), pane=sym(pane), span=(0.55, 1.2), seal=False)
    b._join(brow)
    # Demister windows in the cowl at the foot of the screen.
    for cell in ([(1.142, 0.01), (1.144, 0.075), (1.186, 0.08), (1.182, 0.01)], [(1.146, 0.085), (1.162, 0.15), (1.206, 0.16), (1.188, 0.09)], [(1.166, 0.16), (1.2, 0.225), (1.242, 0.225), (1.21, 0.168)]):
        b.recolour("top", rounded(cell, 0.006), "frit", span=(0.5, 0.9))
    # Frame round the opening in the door.
    frame = rounded([(1.95, 0.672), (1.95, 0.868), (2.545, 0.872), (2.548, 0.79), (2.46, 0.745), (2.37, 0.685), (2.3, 0.664)], [0.04, 0.02, 0.02, 0.02, 0.02, 0.03, 0.02])
    _band(b, "side", frame, window, "trim", 0.006, (0.2, 0.55))
    b.seam("top", through([(1.9, -0.02), (1.902, 0.1), (1.89, 0.24), (1.855, 0.385)]), 0.004, 0.005, span=(0.7, 1.2))
    b.seam("side", through([(2.565, 1.02), (2.568, 0.9), (2.566, 0.75), (2.56, 0.6)]), 0.004, 0.005, span=(0.08, 0.6))
    # Door handle rail and hinge arm, vents behind the door, fuel coupling.
    for y0, y1 in ((0.637, 0.634),):
        b.kit.tube([b.xyz(s, y, b.side(s, y) + d) for s, y, d in ((1.84, y0, 0.0), (1.85, y0, 0.014), (1.98, y1, 0.014), (1.99, y1, 0.0))], 0.006, "alloy", n=6, mirror=True)
    for s, y0, y1 in ((2.75, 0.592, 0.722), (2.87, 0.61, 0.735)):
        b.opening("side", rounded([(s - 0.013, y0), (s - 0.013, y1), (s + 0.013, y1), (s + 0.013, y0)], 0.008), depth=0.03, floor="dark", wall="shell", span=(0.2, 0.6))
    b.opening("top", rounded([(2.955, 0.528), (2.955, 0.572), (3.075, 0.572), (3.075, 0.528)], 0.006), depth=0.012, floor="trim", wall="shell", span=(0.4, 0.8))


def _foot(b, s, y):
    """How far out the cabin side stands at a height, inside the front wings."""
    lo, hi = 0.25, 0.48
    for _ in range(20):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if b.top(s, m) > y else (lo, m)
    return lo


def _band(b, view, outer, inner, material, lift, span):
    """A raised frame between two outlines."""
    from mathutils import Vector

    patch = b.cut(view, outer, span, keep=True)
    patch = b.trim_mesh(patch, view, inner, span, "DIFFERENCE")
    look = b._view(view).look
    for v in patch.verts:
        v.co -= look * lift
    b.thicken(patch, Vector(look) * (lift + 0.004))
    b.kit.add(patch, material, mirror=True, angle=30)


def _nose(b):
    """The dark arrow up the middle, two cooling nostrils, and the mouth."""
    k = b.kit
    arrow = [(0.142, 0), (0.15, 0.035), (0.19, 0.062), (0.3, 0.078), (0.45, 0.1), (0.6, 0.142), (0.8, 0.222), (1.0, 0.31), (1.115, 0.366), (1.262, 0.276), (1.235, 0.22), (1.18, 0.14), (1.158, 0.0)]
    b.recolour("top", sym(arrow), "carbon", span=(0.3, 0.64))
    b.seam("top", [(0.6, -0.02), (0.6, 0.142)], 0.004, 0.005, span=(0.3, 0.7))
    b.seam("top", [(1.0, 0.31), (0.75, 0.38), (0.5, 0.42), (0.3, 0.42)], 0.003, 0.004, span=(0.42, 0.7))
    b.opening("top", rounded([(0.89, 0.2), (0.91, 0.175), (0.985, 0.17), (1.005, 0.2), (0.985, 0.232), (0.91, 0.228)], 0.012), depth=lambda s, z: 0.003 + 0.03 * _ramp(s, 0.89, 1.0), floor="dark", wall="carbon", span=(0.3, 0.7))
    # Below the lip everything is carbon.
    b.recolour("front", sym([(0, 0.35), (0.3, 0.364), (0.5, 0.384), (0.672, 0.408), (0.675, 0.365), (0.8, 0.374), (0.8, -0.05), (0, -0.05)]), "carbon", span=(-0.2, 0.7))
    b.recolour("side", [(0.2, -0.05), (0.2, 0.374), (0.42, 0.374), (0.74, 0.388), (0.74, -0.05)], "carbon", span=(0.8, 1.2))
    b.opening("front", rounded([(0.625, 0.33), (0.655, 0.35), (0.782, 0.362), (0.795, 0.3), (0.795, 0.19), (0.77, 0.165), (0.705, 0.168), (0.66, 0.22)], [0.03, 0.02, 0.015, 0.02, 0.03, 0.02, 0.03, 0.05]), depth=0.25, floor="dark", wall="carbon", span=(-0.2, 0.75))
    b.opening("front", rounded([(0.335, 0.33), (0.315, 0.352), (0.575, 0.38), (0.558, 0.345), (0.525, 0.325), (0.37, 0.314)], 0.008), depth=0.04, floor="mesh", wall="alloy", span=(-0.2, 0.7), lip=0.003)
    b.opening("front", sym([(0, 0.335), (0.185, 0.34), (0.195, 0.3), (0.165, 0.215), (0.125, 0.15), (0, 0.145)]), depth=0.3, floor="dark", wall="carbon", span=(-0.2, 0.7))
    # Two struts lean in from the lip to the splitter.
    k.loft([[b.xyz(s, y, z + w) for s, w in ((0.13 + d, -0.004), (0.145 + d, -0.013), (0.33 + d, -0.013), (0.33 + d, 0.013), (0.145 + d, 0.013), (0.13 + d, 0.004))] for y, z, d in ((0.355, 0.158, 0.0), (0.28, 0.115, 0.01), (0.2, 0.08, 0.02), (0.125, 0.056, 0.03))], "carbon", mirror=True, angle=30)
    k.box(b.xyz(0.3, 0.25, 0), (0.12, 0.12, 0.09), "cast", bevel=0.02)
    parts.tow_strap(b, 0.17, 0.165, 0.0, 0.05, 1)


def _lamps(b):
    """A triangle standing on its long side: two projectors stacked in the high
    outer corner and rows of small lit triangles running down to the point."""
    lamp = b.frame((0.46, 0.53, 0.8), (0.7, -0.3, -0.65))

    def on(points):
        out = []
        for z, y in points:
            s = b.hit("front", z, y)[0][0]
            out.append((s, y, z))
        return _at(b, lamp, out)

    rim = [(0.507, 0.426), (0.6, 0.436), (0.75, 0.454), (0.88, 0.468), (0.922, 0.478), (0.93, 0.505), (0.932, 0.58), (0.915, 0.63), (0.86, 0.633), (0.785, 0.615), (0.71, 0.585), (0.62, 0.508)]
    hole = [(0.54, 0.44), (0.62, 0.449), (0.75, 0.466), (0.87, 0.48), (0.905, 0.489), (0.912, 0.51), (0.914, 0.575), (0.9, 0.61), (0.855, 0.613), (0.79, 0.597), (0.72, 0.569), (0.63, 0.497)]
    outer, inner = rounded(on(rim), 0.008), rounded(on(hole), 0.006)
    b.recolour(lamp, outer, "trim", span=(-0.2, 0.2))
    b.opening(lamp, inner, depth=0.045, floor="lamp_black", wall="lamp_black", lip=0.003, part="lights", span=(-0.2, 0.2))

    def lit(points, d0, d1, material="lamp_front"):
        """A solid standing in the lamp between two depths."""
        rings = []
        flat = on(points)
        for d in (d1, d0):
            ring = []
            for u, v in flat:
                q = b.p(*b.hit(lamp, u, v, start=-0.2)[0]) + lamp.look * d
                ring.append((q.x, q.z, -q.y))
            rings.append(ring)
        b.kit.loft(rings, material, part="lights", mirror=True, angle=30)

    # Projectors, over and under a thin shelf.
    for lo, hi, z0, z1 in ((0.563, 0.589, 0.765, 0.893), (0.524, 0.547, 0.745, 0.893)):
        lit([(z0 - 0.012, lo - 0.006), (z1 + 0.008, lo - 0.004), (z1 + 0.008, hi + 0.006), (z0 + 0.004, hi + 0.002)], 0.03, 0.044, "reflector")
        m = (z0 + z1) / 2
        for a, c in ((z0 + 0.004, m - 0.006), (m + 0.006, z1 - 0.002)):
            lit([(a, lo + 0.005), (c, lo + 0.006), (c, hi - 0.006), (a + 0.004, hi - 0.007)], 0.02, 0.031)
    lit([(0.7, 0.551), (0.91, 0.5535), (0.91, 0.558), (0.706, 0.556)], 0.004, 0.042, "alloy")
    # Lit triangles along the foot in two courses, point up and point down by turns.
    foot = lambda z: 0.441 + (z - 0.54) * 0.121
    for i in range(13):
        z = 0.572 + i * 0.0262
        for j, h in ((0, 0.017), (1, 0.015)):
            if j and i < 3:
                continue
            lo = foot(z) + 0.004 + j * 0.019
            tri = [(z - 0.0118, lo), (z + 0.0118, lo + 0.0014), (z, lo + h)]
            if (i + j) % 2:
                tri = [(z - 0.0118, lo + h), (z, lo), (z + 0.0118, lo + h + 0.0014)]
            lit(tri, 0.004, 0.012)


def _splitter(b):
    """A swept black wing: highest either side of the middle, falling to the tips."""
    rings = []
    for z, sl, yl, yb in [(0.0, 0.0, 0.136, 0.08), (0.15, 0.012, 0.137, 0.08), (0.3, 0.036, 0.146, 0.082), (0.42, 0.072, 0.14, 0.078), (0.52, 0.107, 0.12, 0.068), (0.62, 0.132, 0.096, 0.056), (0.72, 0.15, 0.078, 0.05), (0.82, 0.166, 0.066, 0.046), (0.92, 0.186, 0.058, 0.042), (0.975, 0.215, 0.054, 0.04), (0.992, 0.26, 0.052, 0.04)]:
        up = 0.05 * max(0.0, 1 - z / 0.7)
        sec = [(sl, yl - 0.006), (sl + 0.008, yl), (sl + 0.07, yl + up * 0.1), (sl + 0.15, yl + up * 0.5), (sl + 0.24, yl + up), (0.79, yl + up * 0.6), (0.79, yb), (sl + 0.24, yb), (sl + 0.14, yb + (yl - yb) * 0.08), (sl + 0.07, yb + (yl - yb) * 0.32), (sl + 0.022, yb + (yl - yb) * 0.68)]
        rings.append([b.xyz(s, y, z) for s, y in sec])
    b.kit.loft(rings, "carbon", part="floor", mirror=True, sub=3, angle=35)
    # Dive planes, one over the other, tied by rods.
    for y0, ds, dz in ((0.325, 0.55, 0.32), (0.212, 0.16, 0.1)):
        poly = rounded([(0.385, 0.78), (0.345, 0.88), (0.33, 0.975), (0.35, 1.0), (0.46, 1.004), (0.478, 0.985), (0.47, 0.88)], [0, 0.02, 0.02, 0.012, 0.012, 0.012, 0])
        parts.shelf(b, poly, y0, 0.006, part="body", bend=lambda s, z, ds=ds, dz=dz: ds * (s - 0.4) + dz * (z - 0.93))
    b.kit.tube([b.xyz(0.37, 0.33, 0.968), b.xyz(0.37, 0.21, 0.97), b.xyz(0.36, 0.055, 0.972)], 0.0045, "steel", n=6, mirror=True)


def _mirrors(b):
    """A pod with a pointed back to the wind, on a long flat stalk off the wing."""
    k = b.kit
    face = rounded([(0.787, 0.712), (0.787, 0.794), (0.95, 0.786), (0.958, 0.765), (0.945, 0.712)], [0.014, 0.012, 0.016, 0.016, 0.018], 3)
    zc, yc = 0.872, 0.75
    rings = []
    for s, f, shift in ((1.6, 0.05, 0.02), (1.63, 0.42, 0.018), (1.665, 0.76, 0.008), (1.7, 0.95, 0.0), (1.735, 1.0, 0.0), (1.738, 0.92, 0.0), (1.728, 0.9, 0.0)):
        rings.append([b.xyz(s + 0.42 * (z - zc) * f, yc + (y - yc) * (0.35 + 0.65 * f), zc + shift + (z - zc) * f) for z, y in face])
    k.loft(rings, "carbon", mirror=True, angle=40, sub=2)
    k.loft([[b.xyz(1.729 + e + 0.42 * (z - zc) * 0.88, yc + (y - yc) * 0.88, zc + (z - zc) * 0.88) for z, y in face] for e in (0.0, 0.003)], "chrome", mirror=True)
    root = b.top(1.565, 0.8)
    k.loft([[b.xyz(s + u, y, z + w) for u, w in ((-0.03, 0), (-0.012, 0.008), (0.022, 0.005), (0.034, 0), (0.022, -0.005), (-0.012, -0.008))] for s, y, z in ((1.555, root - 0.02, 0.792), (1.57, root + 0.02, 0.8), (1.62, 0.68, 0.835), (1.66, 0.722, 0.862))], "carbon", mirror=True, angle=50)


def _roof(b):
    """Airbox, the dark spine that carries it back, camera and fin."""
    k = b.kit
    def arch(s, half, base, top, power, rake=0.0, n=9):
        ring = []
        for i in range(n + 1):
            t = math.pi / 2 * i / n
            h = math.sin(t) ** (2 / power)
            ring.append(b.xyz(s - rake * h, base + (top - base) * h, half * (1 - 0.13 * h * min(1.0, power / 7)) * math.cos(t) ** (2 / power)))
        return ring

    mouth = (2.025, 0.114, 0.995, 1.09, 8, 0.04)
    keys = [mouth, (2.2, 0.114, 0.99, 1.1, 8, 0.03), (2.4, 0.114, 0.99, 1.106, 8), (2.6, 0.114, 0.985, 1.107, 7), (2.75, 0.112, 0.975, 1.099, 6), (2.9, 0.108, 0.95, 1.068, 5), (3.1, 0.102, 0.905, 1.005, 4), (3.3, 0.092, 0.85, 0.938, 3.2), (3.5, 0.074, 0.775, 0.874, 2.8), (3.7, 0.052, 0.7, 0.815, 2.6), (3.85, 0.03, 0.65, 0.765, 2.4), (3.97, 0.01, 0.62, 0.715, 2.2)]
    k.loft([arch(*q) for q in keys], "carbon", closed_ring=False, caps=False, sub=4, mirror=True, angle=40)
    k.loft([arch(*mouth), arch(2.021, 0.108, 0.998, 1.085, 8, 0.04), arch(2.026, 0.1, 1.0, 1.079, 8, 0.04), arch(2.2, 0.095, 1.0, 1.07, 6)], "carbon", closed_ring=False, caps=False, mirror=True, angle=40)
    k.loft([[b.xyz(s, y, z) for z, y in ((0, 0.99), (0.11, 0.99), (0.11, 1.09), (0, 1.09))] for s in (2.19, 2.195)], "dark", mirror=True)
    # Two cooling slots each side, high on the spine.
    for cut in ([(3.36, 0.1), (3.395, 0.098), (3.49, 0.19), (3.42, 0.183)], [(3.5, 0.09), (3.535, 0.09), (3.655, 0.18), (3.58, 0.18)]):
        b.opening("top", rounded(cut, 0.008), depth=0.04, floor="dark", wall="carbon", span=(0.5, 1.2))
    # Camera.
    k.box(b.xyz(2.6, 1.118, 0), (0.09, 0.05, 0.05), "trim", bevel=0.01)
    k.pod(b.xyz(2.59, 1.158, 0), (0.24, 0.056, 0.084), "plastic", power=3, n=18)
    # The fin reaches back over the wing and holds it from above.
    slot = [(4.862, 0.985), (4.862, 1.0), (4.848, 1.022), (4.82, 1.034), (4.768, 1.034), (4.738, 1.022), (4.723, 0.995), (4.72, 0.96)]
    fin = [(2.72, 1.112), (3.5, 1.122), (4.3, 1.13), (4.9, 1.137), (4.94, 1.128), (4.955, 1.1), (4.955, 0.965), (4.862, 0.955)] + slot + [(4.72, 0.45), (4.3, 0.5), (3.6, 0.72), (2.72, 1.0)]
    parts.panel(b, fin, 0.0, 0.018, part="wing", bevel=0.005, mirror=False)
    k.box(b.xyz(4.91, 1.0, 0), (0.08, 0.05, 0.045), "carbon", bevel=0.012, part="wing")


def _tail(b):
    """Wings that fall to a low deck; the red line follows their edge and points
    in as an arrow. Below it the tail is open to the wheels and gearbox."""
    k = b.kit
    # Under the arrow the bodywork is only a skin round an open tail.
    b.opening("rear", [(-0.1, 0.1), (-0.1, 0.428), (0.3, 0.438), (0.47, 0.452), (0.6, 0.485), (0.66, 0.497), (0.86, 0.503), (0.795, 0.284), (0.8, 0.1)], depth=0.02, floor=None, wall="carbon", span=(4.8, 5.2), lip=0)
    b.opening("rear", rounded([(0.822, 0.306), (0.945, 0.306), (0.952, 0.518), (0.886, 0.518)], 0.008), depth=0.2, floor="dark", wall="carbon", span=(4.8, 5.2), lip=0.002)
    b.opening("rear", rounded([(0.9, 0.665), (0.876, 0.532), (0.665, 0.514), (0.655, 0.528)], [0.02, 0.012, 0.006, 0.006]), depth=0.16, floor="dark", wall="shell", span=(4.75, 5.2), lip=0.003)
    red = [[(0.928, 0.728), (0.9, 0.7), (0.8, 0.64), (0.66, 0.558), (0.592, 0.52), (0.565, 0.53), (0.54, 0.535), (0.505, 0.512), (0.445, 0.485), (0.52, 0.489), (0.545, 0.484), (0.495, 0.463), (0.58, 0.468), (0.63, 0.49), (0.8, 0.505), (0.8, 0.514), (0.65, 0.502), (0.642, 0.512), (0.72, 0.565), (0.8, 0.613), (0.903, 0.678)],
           [(0.915, 0.684), (0.905, 0.679), (0.879, 0.53), (0.862, 0.498), (0.871, 0.497), (0.889, 0.528)],
           [(0.962, 0.531), (0.89, 0.526), (0.89, 0.536), (0.962, 0.541)]]
    for shape in red:
        k.plate(shape, "front", b.L / 2 - 5.012, 0.01, "lamp_rear", part="lights", mirror=True, bevel=0.0015)
    # The deck rolls over into the rear face along the same line.
    edge = lambda z: float(np.interp(z, TAIL[0], TAIL[1]))
    over = [(z, edge(z)) for z in np.linspace(0, 0.9, 19)]
    b.cut("rear", [(-0.1, edge(0))] + over + [(0.925, 0.722), (0.94, 1.0), (-0.1, 1.0)], span=(4.968, 5.2)).free()
    rings = []
    for z in [z for z, _ in over] + [0.925]:
        y0, y1 = b.top(4.968, z), edge(z)
        rings.append([b.xyz(4.966, y0, z), b.xyz(4.985, y0 + (y1 - y0) * 0.5 + 0.002, z), b.xyz(5.0, y1 + 0.003, z), b.xyz(5.007, y1 - 0.002, z), b.xyz(5.008, y1 - 0.012, z)])
    k.loft(rings, "shell", closed_ring=False, caps=False, mirror=True, angle=50)
    # The deck kicks up into a black lip between the arrows.
    lip = []
    for z, up in ((0.2, 0.0), (0.26, 0.024), (0.34, 0.052), (0.46, 0.05), (0.54, 0.035), (0.6, 0.004)):
        y = edge(z)
        lip.append([b.xyz(4.93, b.top(4.93, z) - 0.004, z), b.xyz(4.97, y + up * 0.5, z), b.xyz(5.006, y + up, z), b.xyz(5.012, y + up, z), b.xyz(5.012, y - 0.004 - 0.4 * up, z)])
    k.loft(lip, "carbon", closed_ring=False, caps=False, mirror=True, angle=35, sub=2)

    # Inside: bulkhead, gearbox with its springs, wishbones, carbon side boxes.
    k.loft([[b.xyz(s, y, z) for z, y in ((0, 0.46), (0.6, 0.46), (0.6, 0.12), (0, 0.12))] for s in (4.6, 4.55)], "dark", mirror=True)
    k.box(b.xyz(4.76, 0.355, 0), (0.32, 0.12, 0.16), "cast", bevel=0.02, part="engine")
    for z in (0.032, 0.0):
        k.cyl(b.xyz(4.9, 0.335, z), b.xyz(4.9, 0.405, z), 0.014, "steel", n=12, part="engine", mirror=z > 0)
    for a, c in (((4.82, 0.4, 0.09), (4.52, 0.44, 0.58)), ((4.86, 0.385, 0.1), (4.5, 0.38, 0.6)), ((4.86, 0.325, 0.1), (4.45, 0.3, 0.6)), ((4.7, 0.33, 0.1), (4.36, 0.29, 0.6))):
        k.tube([b.xyz(*a), b.xyz(*c)], 0.013, "carbon", n=8, squash=0.6, mirror=True)
    k.tube([b.xyz(4.7, 0.392, 0.1), b.xyz(4.55, 0.392, 0.6)], 0.016, "steel", n=10, mirror=True)
    parts.panel(b, [(4.62, 0.15), (4.62, 0.49), (4.99, 0.486), (4.985, 0.3), (4.985, 0.06), (4.75, 0.075)], 0.602, 0.008, part="floor")
    k.loft([[b.xyz(s, y, z) for z, y in ((0.44, 0.45), (0.602, 0.484), (0.602, 0.296), (0.44, 0.296))] for s in (4.965, 4.972)], "carbon", mirror=True)
    k.box(b.xyz(4.95, 0.35, 0), (0.05, 0.1, 0.17), "carbon", bevel=0.006)
    parts.rain_light(b, 4.98, 0.352)
    parts.tow_strap(b, 4.98, 0.285, 0.075, 0.05, -1)
    parts.diffuser(b, 4.38, 4.99, 0.6, 0.055, 0.285, strakes=(0.24, 0.405), power=1.35)
    keel = [(4.3, 0.24, 0.05), (4.6, 0.23, 0.055), (4.85, 0.21, 0.07), (4.985, 0.2, 0.082)]
    k.loft([[b.xyz(s, 0.29, h), b.xyz(s, 0.18, h), b.xyz(s, y + 0.03, h * 0.6), b.xyz(s, y, 0), b.xyz(s, 0.29, 0)] for s, h, y in keel], "carbon", part="floor", mirror=True, angle=40)

    # White cowls over the exhausts, each with a shield running down the deck.
    b.recolour("top", rounded([(3.84, 0.012), (4.26, 0.03), (4.23, 0.125), (3.99, 0.192), (3.84, 0.19)], [0.0, 0.03, 0.05, 0.08, 0.03]), "white", span=(0.3, 0.9))
    zc = 0.1
    hump = lambda s, h, top, f=1.0, d=0.0: [b.xyz(s, (b.top(s, zc + h * x) - 0.012) * (1 - g) + (top - d) * g, zc + h * f * x) for t in (math.pi * j / 10 for j in range(11)) for x, g in [(-math.copysign(abs(math.cos(t)) ** 0.5, math.cos(t)), abs(math.sin(t)) ** 0.45)]]
    k.loft([hump(s, h, y) for s, h, y in ((3.79, 0.05, 0.752), (3.83, 0.076, 0.75), (3.87, 0.086, 0.748), (3.915, 0.089, 0.745), (3.962, 0.089, 0.74))], "white", closed_ring=False, caps=False, sub=2, mirror=True, angle=40)
    k.loft([hump(3.962, 0.089, 0.74), hump(3.97, 0.089, 0.739, 0.96, 0.003), hump(3.966, 0.089, 0.74, 0.86, 0.012), hump(3.9, 0.086, 0.738, 0.84, 0.014)], "white", closed_ring=False, caps=False, mirror=True, angle=40)
    k.loft([hump(3.915, 0.086, 0.738, 0.86, 0.01), hump(3.91, 0.086, 0.738, 0.86, 0.01)], "dark", mirror=True)
    parts.exhaust(b, 3.88, 3.95, 0.692, zc, 0.024, material="inconel")

    # Wing: main plane and flap between tall endplates that lean out from the body.
    parts.blade(b, [(z, 4.85, 0.932, 0.19, 5) for z in (0, 0.5, 0.965)], thick=0.12, camber=0.05)
    parts.blade(b, [(z, 5.028, 0.964, 0.085, 26) for z in (0, 0.5, 0.965)], thick=0.11, camber=0.06)
    for z in (0.32, 0.64):
        parts.panel(b, [(4.99, 0.94), (5.0, 0.972), (5.05, 0.99), (5.095, 1.003), (5.085, 0.985), (5.04, 0.95)], z, 0.006, "alloy")
    bow = [(0.6, 0.905), (0.73, 0.93), (0.8, 0.949), (0.868, 0.969), (0.885, 0.972), (1.2, 0.974)]

    def lean(s, y):
        z = next((z0 + (z1 - z0) * (y - y0) / (y1 - y0) for (y0, z0), (y1, z1) in zip(bow, bow[1:]) if y0 <= y <= y1), bow[0][1])
        return z - 0.972

    plate = [(4.64, 0.735), (4.655, 0.775), (4.72, 0.85), (4.79, 0.95), (4.85, 1.055), (4.895, 1.13), (4.91, 1.141), (5.09, 1.141), (5.1, 1.13), (5.1, 0.878), (5.05, 0.83), (5.004, 0.782), (4.994, 0.7), (4.8, 0.7)]
    _skin(b, plate, 0.972, 0.012, lean)
    parts.panel(b, [(5.094, 0.957), (5.107, 0.957), (5.107, 1.132), (5.094, 1.132)], 0.976, 0.018, "alloy", bevel=0.002)
    parts.panel(b, [(5.094, 0.893), (5.107, 0.893), (5.107, 0.948), (5.094, 0.948)], 0.976, 0.018, "lamp_rear", part="lights", bevel=0.002)


def _skin(b, poly, z, thick, bend, step=0.05):
    """An endplate with a bow in it: the plate is cut into strips so it can bend."""
    import bmesh

    bm = bmesh.new()
    vs = [bm.verts.new((b.L / 2 - s, 0, y)) for s, y in poly]
    bm.faces.new(vs)
    lo, hi = min(p[1] for p in poly), max(p[1] for p in poly)
    for axis, a, c in ((2, lo, hi), (0, b.L / 2 - max(p[0] for p in poly), b.L / 2 - min(p[0] for p in poly))):
        n = max(1, math.ceil((c - a) / step))
        for i in range(1, n):
            co = [0, 0, 0]
            no = [0, 0, 0]
            co[axis], no[axis] = a + (c - a) * i / n, 1
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
    for v in bm.verts:
        v.co.y = -(z - thick / 2 + bend(b.L / 2 - v.co.x, v.co.z))
    from mathutils import Vector

    b.thicken(bm, Vector((0, -thick, 0)))
    b.kit.add(bm, "carbon", "wing", mirror=True, angle=35)
