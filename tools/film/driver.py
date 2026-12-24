"""The view over the driver's shoulder. Dimensions for the tailoring are in mm.

The gloves are cut on the wheel, in a frame pointing forward down the column,
out towards each grip and up the wheel. The sleeves are cut on the bent arm.
"""

from math import cos, pi, sin, tanh

import numpy as np
from mathutils import Matrix
from shade import Nodes, flat, mesh, quads, smooth
from wheel import Parts, grip


SEAT = 240


def unit(x):
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def curve(points, steps):
    """Catmull-Rom through the sections of a piece of cloth."""
    p = np.array(points, float)
    d = np.gradient(p, axis=0)
    t = np.arange(steps)[None, :, None] / steps
    a, b = p[:-1, None], p[1:, None]
    v = a + (b - a) * t**2 * (3 - 2 * t) + t * (1 - t) * ((1 - t) * d[:-1, None] - t * d[1:, None])
    return np.vstack((v.reshape(-1, p.shape[1]), p[-1]))


def rounded(x, power):
    return np.sign(x) * abs(x) ** power


def fabric(name, colour, rough=0.69, nap=0.12):
    n = Nodes("Driver " + name)
    # Use the cloth's rest position, so the grain stays with it as the elbow bends.
    p = n.point("cut")
    yarn = n.noise(p, 1450, 2)
    dye = np.array(colour)
    c = n.mix(yarn, tuple(dye * 0.58), tuple(dye * 1.42))
    return n.pbr(Base_Color=c, Roughness=rough, Sheen_Weight=nap, Normal=n.bump(yarn, 0.38, 0.00035))


def materials():
    return [
        fabric("black", (0.009, 0.009, 0.011)),
        fabric("charcoal", (0.031, 0.032, 0.036)),
        fabric("scarlet", (0.57, 0.008, 0.009)),
        fabric("palm", (0.018, 0.017, 0.016), 0.82),
        fabric("binding", (0.29, 0.025, 0.012)),
        fabric("silicone", (0.053, 0.054, 0.056), 0.36, 0),
        fabric("suit", (0.49, 0.006, 0.008), 0.63),
        fabric("piping", (0.94, 0.57, 0.016)),
        fabric("thread", (0.25, 0.004, 0.005)),
    ]


BLACK, GREY, RED, PALM, EDGE, RUBBER, SUIT, GOLD, THREAD = range(9)


class Cloth:
    def __init__(self, side):
        self.side = side
        self.vertices, self.sections = [], []

    def add(self, v, colour):
        rows, cols = v.shape[:2]
        self.vertices.append(v.reshape(-1, 3))
        self.sections.append((rows, cols, colour))

    def seam(self, line, radius, colour, axis=None):
        # Crimp the binding where the thread goes over the edge.
        if colour == EDGE:
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
            d = np.linspace(0, s[-1], 3 * len(line))
            line = np.stack([np.interp(d, s, col) for col in line.T], 1)
            radius = radius * (1 + 0.18 * np.sin(3.8 * d[:, None, None]))
        t = unit(np.gradient(line, axis=0))
        a = unit(np.cross(t, np.eye(3)[np.abs(t).max(0).argmin()] if axis is None else axis))
        b = np.cross(t, a)
        angle = np.arange(6)[:, None] * (2 * pi / 6)
        self.add(line[:, None] + radius * (a[:, None] * np.cos(angle) + b[:, None] * np.sin(angle)), colour)

    def make(self, name, body, dyes, v):
        # Join the last column to the first. Only positions change on later frames.
        faces, indices, start = [], [], 0
        for rows, cols, colour in self.sections:
            f = quads(rows, cols + 1, flip=self.side > 0)
            faces.append(start + f // (cols + 1) * cols + f % (cols + 1) % cols)
            indices.append(np.broadcast_to(colour, (rows - 1, cols)).ravel())
            start += rows * cols
        o = mesh(name, v, np.concatenate(faces), points={"cut": v})
        o.parent = body
        for mat in dyes:
            o.data.materials.append(mat)
        o.data.polygons.foreach_set("material_index", np.concatenate(indices).astype(np.int32))
        return o


def fit(p):
    # Flatten the glove where it bears on the suede and where the shift paddle lies behind it.
    x, y, z = p.transpose(2, 0, 1)
    d = y - grip(z)
    r = np.hypot((x - 4) / 17.5, d / 15.5)
    stretch = np.maximum(0, 0.983 / r - 1)
    x += (x - 4) * stretch
    y += d * stretch
    x[:] = np.minimum(x, 35.8 + np.maximum(y - 126, 0))
    return p


def digit(cloth, sections, thumb=False):
    """Each section gives a joint centre, depth and half breadth. The seam turns
    round the fingertip between the back and the grippy side of the glove."""
    p = curve(sections, 7)
    centre = p[:, :3]
    tangent = unit(np.gradient(centre, axis=0))
    outward = unit(np.cross((0, 0, 1), tangent))
    if thumb:
        outward = unit(np.cross(tangent, (0, 1, 0)))
    across = np.cross(tangent, outward)
    a = np.arange(32) * (2 * pi / 32)
    u, v = rounded(np.cos(a), 0.83), rounded(np.sin(a), 0.83)
    k = np.arange(len(p))[:, None] / 7
    # Shallow pleats between the padded knuckle and first bend.
    ridges = np.exp(-((k - 2.8) / 0.82) ** 4) * np.maximum(0, u) ** 2
    depth = p[:, 3:4] * u + ridges * (0.75 + 0.86 * np.cos(12 * k + 1.3 * v))
    q = centre[:, None] + depth[..., None] * outward[:, None] + (p[:, 4:5] * v)[..., None] * across[:, None]
    if thumb:
        q[:, :, 1] -= 10
    else:
        q[:, :, 1] += grip(q[:, :, 2])
        q[:, :, 0] += 4
    fit(q)
    colour = np.where(u < -.18, PALM, np.where(u < .37, THREAD, RED))
    colour = np.where((k[:-1] > 4.25) & (k[:-1] < 4.65) & (u > 0.65), THREAD, colour)
    cloth.add(q, colour)
    cloth.seam(np.vstack((q[:-1, 6], q[::-1, -6])), 0.9, EDGE)
    for i in (13, 15, 17, 19):
        cloth.seam(q[28:-8, i], 0.44, RUBBER)


def glove(side):
    cloth = Cloth(side)
    # Heel, palm and knuckle line. Tip the wrist back from the tops of the knuckles.
    p = curve([
        (-100, 159, -46, 25, 29, 0.46), (-86, 158, -39, 27, 32, 0.46),
        (-72, 157, -32, 28, 35, 0.44), (-54, 156, -22, 30, 40, 0.38),
        (-37, 157, -10, 30, 44, 0.29), (-23, 163, -2, 26, 47, 0.19),
        (-12, 171, 3, 18, 46, 0.10), (-2, 175, 5, 11, 44, 0.06),
        (4, 175, 5, 8.5, 41, 0), (7, 175, 5, 1, 34, 0),
    ], 6)
    x, y, z, width, height, slope = p.T[:, :, None]
    a = np.arange(64) * (2 * pi / 64)
    u, v = rounded(np.cos(a), 0.83), rounded(np.sin(a), 0.83)
    t = np.arange(len(p))[:, None] / 6
    fold = 1.45 * np.sin(9 * t + 3 * v + side) * np.exp(-((t - 1.8) / 1.23) ** 2)
    bulge = np.cos((z + height * v - 16) * 0.28) * smooth(4, 7, t) * 1.45
    back = y - 14 + (width + fold + bulge) * u + 4 * v * smooth(1, 4, t)
    q = fit(np.stack((x - height * slope * v, back, z + height * v), -1))
    dye = np.where(u < -.08, PALM, RED)
    dye = np.where((t[:-1] > 2.4) & (t[:-1] < 5.5) & (u > .15), SUIT, dye)
    dye = np.where((t[:-1] >= 3.5) & (t[:-1] < 3.75) & (u > .6), THREAD, dye)
    cloth.add(q, dye)
    for i in (16, 47):
        cloth.seam(q[:50, i], 1.05, EDGE)
    for i in (15, 33):
        cloth.seam(q[i, np.arange(-14, 15)], 0.68, THREAD)
    # Index through little finger. The index sits on the paddle, the shorter
    # little finger turns in earlier. A slightly looser hold on the right.
    for i, (h, w, reach) in enumerate([(39, 11.7, 6), (16, 11.8, -2), (-7, 11, 1), (-28, 9.8, 11)]):
        h += side * (2 - 0.6 * i)
        end = reach + (2 - side * 2 if i == 0 else 0)
        digit(cloth, [
            (-18, 27, h - 6, 9, w), (-6, 29, h - 2, 14, w + 0.5),
            (5, 29, h, 11.9, w), (15, 25, h + 1, 10.8, w * 0.94),
            (22, 17, h, 11.1, w * 0.92), (25, 5, h - 1, 9.2, w * 0.87),
            (24, -8, h - 2, 8.8, w * 0.86), (20 + end * 0.22, -19, h - 3, 9, w * 0.83),
            (10 + end * 0.67, -26 + end * 0.27, h - 4, 8, w * 0.8),
            (4 + end, -28 + end * 0.33, h - 4, 6, w * 0.64),
            (1 + end, -28 + end * 0.32, h - 4, 0.2, 0.25),
        ])
    # The thumb crosses the face of the wheel, clear of the bank of switches.
    digit(cloth, [
        (-81, 157, -34, 7, 8), (-60, 143, -18, 19, 19), (-45, 133, -4, 19, 20),
        (-35, 126, 10, 16.5, 16), (-29, 120, 19, 14.1, 13),
        (-25, 113, 26 + side * 2, 12.5, 12), (-23, 107, 32 + side * 4, 12, 12),
        (-21, 103, 37 + side * 4, 10.7, 10), (-20, 101, 40 + side * 4, 7, 7),
        (-19, 100, 42 + side * 4, 0.3, 0.3),
    ], True)
    return cloth


def sleeve(side, wrist, up):
    """Solve the elbow on the circle where the upper arm meets the forearm.
    Round off the bend and twist the lower sleeve with the wrist."""
    shoulder = np.array([41, SEAT + side * 180, 590])
    reach = wrist - shoulder
    length = np.linalg.norm(reach)
    direction = reach / length
    pole = np.array([0, side * (0.44 + 0.05 * side), -1])
    down = unit(pole - direction * (pole @ direction))
    along = (length**2 + 323**2 - 284**2) / (2 * length)
    elbow = shoulder + along * direction + np.sqrt(max(0, 323**2 - along**2)) * down
    arm, fore = unit(elbow - shoulder), unit(wrist - elbow)
    bend = np.arccos(np.clip(arm @ fore, -1, 1))

    # Distance from elbow, negative on the upper arm. The inside of the bend
    # compresses, gathering the cloth into a fan of short diagonal folds.
    d = np.r_[-323 - 69 * np.cos(np.arange(10) * pi / 20), np.linspace(-323, 229, 165)][:, None]
    arc = np.where(abs(d) < 96, 48 + d**2 / 192, abs(d))
    centre = elbow + (arm + fore) * d * 0.5 + (fore - arm) * arc * 0.5
    tangent = unit(arm + fore + (fore - arm) * np.clip(d / 96, -1, 1))
    top = (1 - smooth(0, 243, d)) * [0, 0, 1] + smooth(0, 243, d) * up
    outside = unit(np.cross(top, tangent)) * side
    top = np.cross(tangent, outside) * side
    a = np.arange(72) * (2 * pi / 72)
    u, v = np.cos(a), np.sin(a)
    width = np.interp(d, [-323, -260, -150, -60, 0, 57, 120, 170, 205, 229], [77, 75, 65, 60, 56, 61, 55, 49, 40, 33])
    crease = 0.156 * d + side * 3 * u + np.sin(2 * a + 0.05 * d) + 0.5 * side
    gathers = (np.cos(crease) - 0.57 * np.cos(2 * crease)) * (1.2 + (1 + v) * 2.2) * bend * np.exp(-(d / 83) ** 2)
    gathers += np.sin(d * 0.239 + 3 * u - v + side) * (2.7 + bend) * np.exp(-((d - 169) / 37) ** 2)
    folds = 1.8 * np.sin(5 * a - 0.031 * d) + 1.4 * np.cos(9 * a + 0.018 * d + side)
    quilt = np.abs(np.sin(pi * d / 84) * np.sin(4 * a)) ** 0.45
    cap = np.sqrt(np.maximum(.0001, 1 - (np.minimum(d + 323, 0) / 69)**2))
    r = (width + gathers + folds + 2.3 * quilt) * cap
    cloth = Cloth(side)
    q = centre[:, None] + (r * u)[..., None] * outside[:, None] + (r * v)[..., None] * top[:, None]
    cloth.add(q, np.where(np.arange(72) == 12, GOLD, SUIT))
    for i in (0, 9, 18, 27):
        cloth.seam(q[4:158:2, i], 0.54, THREAD, top[0])

    # Flared gauntlet over the suit, tight elastic gathers at the wrist.
    back = unit(np.cross(up, fore)) * side
    high = side * np.cross(fore, back)
    d, w, h = curve([
        (-108, 54, 55), (-111, 56, 57), (-109, 58, 59), (-105, 58, 59),
        (-91, 55, 56), (-61, 46, 48), (-34, 36, 41), (-23, 34, 39),
        (-14, 32, 38), (-6, 32, 39), (3, 33, 40), (10, 33, 40), (12, 31, 38), (10, 27, 31)
    ], 5).T[:, :, None]
    wrinkle = (1.2 * np.cos(5 * a + d / 19) + np.sin(9 * a - d / 23)) * smooth(-15, -80, d)
    wrinkle += (1.55 * np.sin(d * 0.69 + 1.3 * v + side) + 0.45 * np.cos(12 * a)) * np.exp(-((d + 11) / 21) ** 2)
    centre = wrist + d * fore
    q = centre[:, None] + ((w + wrinkle) * u)[..., None] * back + ((h + wrinkle) * v)[..., None] * high
    dye = np.where((u > 0.4) & (d[:-1] < -28), SUIT, RED)
    hem = (d[:-1] > -104) & (d[:-1] < -94)
    panel = (d[:-1] < -24) & (v > 0.68) & (u > -0.1)
    dye = np.where(hem | panel, BLACK, dye)
    cloth.add(q, dye)
    for i in (10, 37, 56):
        cloth.seam(np.vstack((q[i], q[i, 0])), 0.85, EDGE if i == 10 else BLACK, fore)
    cloth.seam(q[10:64, 18], 0.9, EDGE, back)
    cloth.seam(q[15:37, 9], 0.75, THREAD, back)
    return cloth


def leg(side):
    """The thighs on the seat bolster and knees tucked below the rim."""
    x, y, z, w, h = curve([
        (180, 83, 238, 82, 83), (310, 79, 289, 75, 76), (455, 75, 354, 70, 70),
        (515, 77, 366, 65, 65), (558, 78, 357, 60, 58), (597, 75, 330, 57, 48),
        (647, 71, 295, 54, 45), (760, 66, 250, 51, 48), (907, 63, 185, 39, 38),
    ], 6).T[:, :, None]
    a = np.arange(48) * (2 * pi / 48)
    u, v = np.cos(a), np.sin(a)
    fold = 3.2 * np.sin(x / 8 + 4 * u + side) * np.exp(-((x - 477) / 64) ** 2) + 1.9 * np.sin(6 * a + x / 32)
    q = np.stack((x + 0 * u, SEAT + side * (y + (w + fold) * u), z + (h + fold) * v), -1)
    cloth = Cloth(side)
    cloth.add(q, np.where(np.arange(48) == 5, GOLD, SUIT))
    return cloth


# Heights above the helmet centre, front and back extents, half widths.
SHELL = curve([
    (-142, 158, -83, 88), (-139, 165, -91, 96), (-129, 169, -99, 104),
    (-106, 167, -117, 112), (-84, 160, -131, 120), (-56, 152, -139, 126),
    (-35, 155, -143, 130), (-9, 154, -145, 131), (17, 152, -144, 131),
    (48, 145, -138, 127), (73, 134, -128, 119), (96, 119, -114, 105),
    (117, 92, -95, 84), (134, 63, -67, 58), (143, 31, -34, 30), (146, 1, -1, 1),
], 5)


def shell(a, h, offset=0):
    """The jaw juts out ahead, the rim rises behind to clear the neck restraint."""
    front, back, width = [np.interp(h, SHELL[:, 0], v) for v in SHELL.T[1:]]
    c, s = np.cos(a), np.sin(a)
    x = (front + back) * .5 + ((front - back) * .5 + offset) * c
    y = (width + offset) * s
    z = h + (1 - c) * 19 * smooth(-58, -145, h)
    return np.stack(np.broadcast_arrays(x, y, z), -1)


def helmet(body):
    p = Parts()
    white, red, dark = (.73, .74, .71), (.62, .006, .009), (.006, .009, .017)
    n = Nodes("Clear over racing colours")
    # Signed distance to the sweep round the crown, stored with the shell.
    bands = n.ramp(n.split(n.point("paint"))[0], [
        (0, dark), (.177, red), (.198, white), (.35, dark), (.361, white), (.373, red),
        (.418, dark), (.446, white), (.572, dark), (.583, white), (.594, dark), (.776, red),
        (.801, white), (.815, dark), (.824, white),
    ])
    bands.node.color_ramp.interpolation = "CONSTANT"
    paint = n.pbr(Base_Color=bands, Roughness=.28, Metallic=.15, Coat_Weight=1, Coat_Roughness=.078)
    a = np.arange(144) * (2 * pi / 144)
    q = shell(a, SHELL[:, :1])
    x, y, z = q.transpose(2, 0, 1)
    line = .52 + (z + .54 * x - 16 - .0023 * x**2 + .0017 * y**2) / 343
    p.loft(paint, q)
    seal = flat("Helmet edge", (.006, .006, .008), .53)
    plastic = flat("Visor hardware", (.011, .012, .014), .27, .25)
    metal = flat("Post", (.39, .41, .43), .21, .91)
    titanium = flat("Titanium", (.16, .17, .2), .25, .83)
    ceramic = flat("Pivot cap", (.32, .38, .51), .27, .47)
    p.loft(seal, [shell(a, h, r) for h, r in [(-146, 0), (-145, 3), (-142, 4), (-136, 2), (-135, -.5)]])

    # The visor overlaps its gasket. Keep its long reflection continuous round the temples.
    glass = flat("Smoked mirror", (.44, .49, .5), .056, .98, Coat_Weight=.87, Coat_Roughness=.043)
    brow = flat("Sun strip", (.77, .78, .74), .26, Coat_Weight=.65, Coat_Roughness=.1)

    def shield(t, v, r):
        # A rounded lobe at each hinge and a deep screen in front of the eyes.
        angle = t * (1.84 - .18 * (2 * v - 1)**4)
        ears = smooth(.91, 1.84, abs(angle))
        low = -53 + 16 * ears
        high = 58 - 44 * ears
        h = low + (high - low) * v
        lip = 1 - smooth(1, 1.072, abs(2 * v - 1))
        return shell(angle, h, (r + 10 * (1 - ears)) * lip + 1.8 * np.sin(v * pi))

    pieces = []
    for mat, width, low, high, r in [(seal, 1.016, -.039, 1.039, 3.9), (glass, 1, 0, 1, 4.8),
                                     (brow, .76, .8, .971, 5.4)]:
        t = np.linspace(-width, width, 105)
        v = np.linspace(low, high, 26 if mat == glass else 12)[:, None]
        if mat == seal:
            v = np.vstack((low, -.017, -.006, v[1:-1], 1.006, 1.017, high))
        surface = shield(t, v, r)
        o = mesh(mat.name, surface.reshape(-1, 3) / 1000, quads(len(v), len(t), True), mat)
        o.parent = body
        pieces.append(o)

    for side in (-1, 1):
        axis = (-.105, side, 0)
        at = (-19, 130 * side, -13)
        p.lathe(plastic, at, [(24, -6), (24, 5), (23, 7), (21, 8)], 56, axis)
        p.lathe(metal, at, [(21, 7.7), (20.8, 8.4), (20, 8.8)], 56, axis)
        p.lathe(ceramic, at, [(19.6, 8.4), (19.3, 9), (17, 9.6)], 56, axis)
        p.lathe(plastic, at, [(8, 9.4), (7.8, 10), (7, 10.2)], 36, axis)
        p.lathe(titanium, at, [(5, 10), (5, 10.4)], 6, axis)

        # Snap and folded pull tab on the outermost tear-off.
        stud = shell(side * 1.2, -17, 14)
        normal = (.33, side * .94, 0)
        p.lathe(plastic, stud, [(8, -2), (8, 4), (7, 4.8)], 32, normal)
        p.lathe(metal, stud, [(4, 4.7), (4, 5.5), (3, 5.9)], 24, normal)
        tab = np.array([[0, 2, 0], [-9, 8, -2], [-27, 14, -6], [-33, 17, -2], [-37, 22, 3]])
        p.loft(titanium, [stud + u * [1, side, 1] + np.array([(0, 0, -5), (0, .8, -5), (0, .8, 5), (0, 0, 5)])
                           for u in curve(tab, 3)])

        # Recessed radio socket below the visor, then the tether post further back.
        at = shell(side * 1.31, -77)
        axis = (.18, side * .95, -.24)
        p.lathe(seal, at, [(21, -7), (21, 2), (19, 4)], 48, axis)
        p.lathe(titanium, at, [(18, 3), (17, 6), (15, 7)], 48, axis)
        p.lathe(plastic, at, [(14, 6), (14, 10), (12, 11)], 48, axis)
        p.lathe(metal, at, [(9, 11), (9, 12), (7.5, 12)], 32, axis)
        p.lathe(seal, at, [(7, 11.8), (7, 12.1)], 32, axis)
        for i in range(5):
            b = 2 * pi * i / 5
            p.lathe(titanium, at + (4 * cos(b), 0, 4 * sin(b)), [(.8, 9), (.8, 14)], 8, axis)
        at = shell(side * 2.22, -70)
        axis = (-.55, side * .82, -.16)
        p.lathe(seal, at, [(17, -4), (17, 1), (16, 3)], 36, axis)
        p.lathe(metal, at, [(14, 2), (13, 5), (8, 6), (8, 10), (12, 10.5), (12, 13), (11, 14)], 36, axis)
        p.lathe(plastic, at, [(4.5, 14), (4, 14.3)], 6, axis)

    # Inlet collar, clamp and ribbed tail of the air fitting.
    at = (-24, 0, 140)
    p.lathe(plastic, at, [(36, -9), (35, 0), (30, 5), (24, 7), (23, 21), (20, 23)], 48)
    p.lathe(titanium, at, [(24, 8), (24, 13), (23, 14)], 48)
    p.lathe(seal, at, [(21, 17), (21, 25), (19, 25.5), (17, 24), (17, 22)], 48)
    o = p.make("Helmet", body)
    attr = o.data.color_attributes.new("paint", "FLOAT_COLOR", "POINT")
    values = np.zeros((len(p.v), 4), np.float32)
    values[:line.size, 0] = line.ravel()
    attr.data.foreach_set("color", values.ravel())
    return [o] + pieces


def shoulders(body, dyes, offset):
    cloth = Cloth(1)
    a = np.arange(80) * (2 * pi / 80)
    u, v = rounded(np.cos(a), .84), rounded(np.sin(a), .84)
    x, z, depth, width = curve([
        (157, 140, 89, 156), (140, 227, 104, 161), (99, 376, 112, 158),
        (68, 496, 118, 183), (40, 560, 107, 190), (31, 611, 89, 186),
        (29, 641, 72, 159), (27, 656, 56, 113), (26, 659, 42, 57),
    ], 6).T[:, :, None]
    fold = 2 * np.sin(9 * a + z / 21) + 1.7 * np.cos(21 * a - z / 16)
    q = np.stack((x + (depth + fold) * u, SEAT + (width + fold) * v, z + 0 * u), -1)
    cloth.add(q, SUIT)
    for i in (-4, 4, 12, -12):
        cloth.seam(q[:, i], 1.1, THREAD)
    # Raised collar, balaclava and the soft skirt under the helmet.
    for profile, dye in [
        ([(604, 91), (634, 99), (661, 95), (667, 91), (662, 84)], SUIT),
        ([(601, 75), (648, 81), (673, 90), (697, 102), (730, 94)], BLACK),
    ]:
        z, r = curve(profile, 4).T[:, :, None]
        r = r + 1.35 * np.sin(12 * a + z / 8)
        q = np.stack((34 + r * u, SEAT + r * v * .92, z + 3 * np.cos(5 * a)), -1)
        cloth.add(q, dye)
        cloth.seam(np.vstack((q[11], q[11, 0])), 1.15, THREAD if dye == SUIT else GREY)
    torso = cloth.make("Shoulders", body, dyes, np.concatenate(cloth.vertices) / 1000)
    torso.location = offset

    p = Parts()
    carbon = flat("Neck restraint", (.011, .012, .014), .38, .24, Coat_Weight=.35)
    metal = flat("Harness slide", (.25, .255, .26), .34, .81)
    n = Nodes("Belt webbing")
    yarn = n.noise(n.add("ShaderNodeTexCoord").outputs["Object"], 1700, 2)
    belt = n.pbr(Base_Color=(.014, .014, .016, 1), Roughness=.64, Sheen_Weight=.25, Normal=n.bump(yarn, .42, .0003))
    a = np.arange(20) * (2 * pi / 20)
    u, v = rounded(np.cos(a), .34), rounded(np.sin(a), .34)

    def strip(mat, path, width, thickness):
        centre = curve(path, 5)
        centre[:, 1] = SEAT + side * centre[:, 1]
        normal = unit(np.cross(np.gradient(centre, axis=0), [0, 1, 0]))
        p.loft(mat, centre[:, None] + (width * u[:, None]) * [0, 1, 0] + thickness * v[:, None] * normal[:, None])

    # A rigid fork sits between the shoulder pads and the harness webbing.
    p.loft(carbon, [np.stack((-93 - 20 * u + .0019 * y**2, y + SEAT + 0 * u, 656 + 47 * v), -1)
                    for y in np.linspace(-114, 114, 20)])
    for side in (-1, 1):
        strip(carbon, [(-90, 86, 684), (-60, 102, 657), (-17, 119, 648), (46, 121, 650),
                       (96, 116, 630), (137, 99, 567), (162, 91, 496)], 36, 13)
        path = [(-184, 87, 619), (-112, 110, 638), (-52, 124, 662), (4, 123, 669), (53, 119, 667),
                (108, 117, 642), (155, 102, 568), (185, 89, 478), (210, 64, 369), (241, 32, 280)]
        strip(belt, path, 27, 3)
        for edge in (-24, 24):
            strip(carbon, [(x + 2, y + edge, z + 1.6) for x, y, z in path], 1.2, 1.1)
        for h in (535, 498):
            x = 174 + (535 - h) * .31
            p.lathe(metal, (x, SEAT + side * 94, h), [(4, -33), (4, 33)], 12, (0, 1, 0))
        for y in (64, 124):
            p.lathe(metal, (180, SEAT + side * y, 516), [(4, -23), (4, 23)], 12, (-.31, 0, 1))
    p.make("HANS and harness", body).location = offset
    return belt


def tethers(m):
    """Short sliding straps between the moving helmet and the fixed yoke."""
    a = np.arange(12) * (2 * pi / 12)
    for side in (-1, 1):
        post = shell(side * 2.22, -70) + np.array([-4.5, side * 6, -1.3])
        start = np.array(m.to_3x3()) @ post + np.array(m.translation) * 1000
        end = np.array([-79, SEAT + side * 106, 661])
        path = curve([start, start + (-21, side * 3, -7), end + (-23, side * 6, 15), end], 6)
        tangent = unit(np.gradient(path, axis=0))
        across = unit(np.cross([0, 1, 0], tangent))
        normal = np.cross(tangent, across)
        yield (path[:, None] + 8 * rounded(np.cos(a), .4)[:, None] * across[:, None]
               + 1.8 * rounded(np.sin(a), .4)[:, None] * normal[:, None])


class Driver:
    def __init__(self, body, cockpit):
        self.cockpit = cockpit
        self.arms = []
        self.head = helmet(body)
        self.time = self.yaw = 0
        # Keep the seat aligned with the column if the whole driving position moves.
        hub = np.array(cockpit.hub)
        self.offset = (hub - [.62, .24, .60]) * [1, 1, 0]
        dyes = materials()
        belt = shoulders(body, dyes, self.offset)
        p = Parts()
        for strap in tethers(self.pose()):
            p.loft(belt, strap)
        self.straps = p.make("Sliding tethers", body)
        self.straps.location = self.offset
        self.move(0)
        x = np.array(cockpit.column)
        z = np.cross(x, [0, 1, 0])
        for side in (1, -1):
            axes = np.array([x, [0, side, 0], z])
            knee = leg(side)
            leg_obj = knee.make("Knee", body, dyes, np.concatenate(knee.vertices) / 1000)
            leg_obj.location = self.offset
            hand = glove(side)
            points = np.concatenate(hand.vertices) @ axes / 1000 + hub
            obj = hand.make("Glove", body, dyes, points)
            wrist = np.array([-86, 144, -39]) @ axes + hub * 1000
            arm = sleeve(side, wrist - self.offset * 1000, z)
            suit = arm.make("Sleeve", body, dyes, np.concatenate(arm.vertices) / 1000)
            suit.location = self.offset
            self.arms.append((side, obj, suit, wrist, z))

    def turn(self, angle):
        self.yaw = .14 * tanh(26 * angle)
        self.move(self.time)
        m = self.cockpit.turned(angle)
        rotation = np.array(m.to_3x3())
        for side, obj, suit, wrist, up in self.arms:
            obj.matrix_basis = m
            at = rotation @ wrist + (np.array(m.translation) - self.offset) * 1000
            arm = sleeve(side, at, rotation @ up)
            points = np.concatenate(arm.vertices) / 1000
            suit.data.vertices.foreach_set("co", points.astype(np.float32).ravel())
            suit.data.update()

    def pose(self):
        t = self.time
        nod = .005 * sin(9 * t) + .003 * sin(23 * t)
        rise = .0017 * sin(12 * t) + .0008 * sin(33 * t)
        m = Matrix.Translation((.047, (SEAT - 5) / 1000, .798 + rise))
        m @= Matrix.Rotation(self.yaw, 4, 'Z') @ Matrix.Rotation(.065 + nod, 4, 'Y')
        m @= Matrix.Rotation(-.19 * self.yaw, 4, 'X')
        return m

    def move(self, t):
        self.time = t
        m = self.pose()
        placed = Matrix.Translation(self.offset) @ m
        for o in self.head:
            o.matrix_basis = placed
        v = np.array(list(tethers(m)), np.float32) / 1000
        self.straps.data.vertices.foreach_set("co", v.ravel())
        self.straps.data.update()
