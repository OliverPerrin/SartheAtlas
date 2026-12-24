"""Endurance wheel. Dimensions in mm, right and up as seen by the driver,
with positive depth towards the driver. All the lettering is Blender's own type.
"""

from math import cos, pi, sin

import bpy
import numpy as np
from mathutils import Matrix, Vector
from shade import Nodes, flat, mesh, quads


def grip(z):
    """Centre of the rubber section under the glove, measured from the wheel axis."""
    return np.interp(z, [-98, -80, -60, -40, -20, 0, 20, 40, 60], [108, 116, 124, 130, 133, 134, 133, 130, 127])


def corners(points, steps=5):
    """Ease each corner of the milling path by its own setback."""
    p = np.asarray(points, float)
    c = p[:, :2]
    ends = []
    for shift in (1, -1):
        d = np.roll(c, shift, 0) - c
        ends.append(c + d * (p[:, 2:] / np.linalg.norm(d, axis=1, keepdims=True)))
    t = np.linspace(0, 1, steps)[None, :, None]
    q = ends[0][:, None] * (1 - t)**2 + 2 * c[:, None] * t * (1 - t) + ends[1][:, None] * t**2
    return q.reshape(-1, 2)


def rect(x, y, w, h, r, angle=0):
    c, s = cos(angle), sin(angle)
    return corners([(i * w / 2, j * h / 2, r) for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))], 4) @ [[c, s], [-s, c]] + (x, y)


class Parts:
    """Join the small turned and milled parts in one mesh. A row is a closed ring."""

    def __init__(self):
        self.v, self.f, self.mats, self.indices, self.soft = [], [], [], [], []

    def loft(self, mat, rows, caps=True):
        n, k, start = len(rows), len(rows[0]), len(self.v)
        self.v.extend(np.reshape(rows, (-1, 3)))
        f = quads(n, k + 1, flip=True)
        self.f.extend((start + f // (k + 1) * k + f % (k + 1) % k).tolist())
        self.soft.extend([True] * len(f))
        if caps:
            self.f.extend([list(reversed(range(start, start + k))), list(range(start + (n - 1) * k, start + n * k))])
            self.soft.extend([False, False])
        if mat not in self.mats:
            self.mats.append(mat)
        self.indices.extend([self.mats.index(mat)] * (len(self.f) - len(self.indices)))

    def lathe(self, mat, centre, profile, segments=24, axis=(0, 0, 1), caps=True):
        """Pairs of radius and height along the spindle."""
        a = np.asarray(axis, float)
        a /= np.linalg.norm(a)
        u = np.cross(np.eye(3)[np.argmin(abs(a))], a)
        u /= np.linalg.norm(u)
        t = np.arange(segments)[:, None] * (2 * pi / segments)
        circle = u * np.cos(t) + np.cross(a, u) * np.sin(t)
        self.loft(mat, [centre + a * h + r * circle for r, h in profile], caps)

    def plate(self, mat, p, back, front, bevel):
        d = np.roll(p, -1, 0) - np.roll(p, 1, 0)
        inward = np.stack((-d[:, 1], d[:, 0]), 1) / np.linalg.norm(d, axis=1, keepdims=True)
        path = [(back, bevel), (back + bevel, 0), (front - bevel, 0), (front - bevel * .25, bevel * .25), (front, bevel)]
        self.loft(mat, [np.column_stack((p + inward * inset, np.full(len(p), z))) for z, inset in path])

    def make(self, name, body):
        me = bpy.data.meshes.new(name)
        me.from_pydata(np.asarray(self.v) / 1000, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", np.array(self.indices, np.int32))
        me.polygons.foreach_set("use_smooth", np.array(self.soft, bool))
        me.update()
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        o.parent = body
        return o


def frame(p, black, alloy, case):
    # From the flat above the rev lights, round the thumb opening to the heel.
    half = [(63, 95, 6), (85, 81, 6), (116, 85, 7), (131, 71, 4), (139, 55, 2),
            (119, 41, 1), (110, 51, 5), (82, 50, 8), (80, 15, 6), (96, 12, 4),
            (95, -12, 3), (78, -17, 8), (85, -64, 11), (116, -65, 2), (105, -83, 3),
            (57, -62, 13)]
    outline = corners(half + [(0, -83, 9)] + [(-x, y, r) for x, y, r in reversed(half)])[::-1]
    p.plate(case, outline * .974, -27, -4, 2.2)
    p.plate(alloy, outline, -6, -.45, .68)
    p.plate(black, outline * (.993, .987), -.6, 0, .18)
    # The raised instrument case continues back from the polished edge.
    p.plate(alloy, rect(0, 47.5, 139, 94, 8), -25, -5, 3.1)
    # A long bevel across the top catches the windscreen even with the column raked.
    edge = corners([(92.8, -5, .6), (92.8, .05, .3), (94.5, .1, .6), (103, -27, 1.8),
                    (101, -31, 1), (91, -31, 1)])[::-1]
    ends = [(-83, 14), (-67, 1), (-61, 0), (61, 0), (67, 1), (83, 14)]
    p.loft(alloy, [np.column_stack((np.full(len(edge), x), edge - (drop, 0))) for x, drop in ends])
    p.plate(case, rect(0, 41, 135, 97, 9), -34, -24, 4)
    p.lathe(case, (0, 0, 0), [(27, -81), (27, -55), (32, -52), (32, -39), (44, -28), (44, -24)], 48)
    p.lathe(alloy, (0, 0, 0), [(31, -57), (32, -56), (32, -54), (31, -53)], 48)

    suede = Nodes("Moulded grip")
    grain = suede.noise(suede.add("ShaderNodeTexCoord").outputs["Object"], 1200, 2)
    rubber = suede.pbr(Base_Color=(.026, .025, .024, 1), Roughness=.7, Normal=suede.bump(grain, .24, .00026))
    for side in (-1, 1):
        y = np.r_[[-105, -104, -101, -98], np.linspace(-94, 45, 42), 50, 56, 61][:, None]
        t = np.arange(32) * (2 * pi / 32)
        radius = np.interp(y, [-105, -104, -101, -98, -94, -48, 0, 35, 50, 56, 61],
                           [2, 6, 10, 12, 13, 14, 15.5, 13, 12, 10, 3])
        x = side * grip(y) + radius * np.cos(t)
        depth = -4 - .14 * np.maximum(-50 - y, 0) - (radius + 2) * np.sin(t) - np.clip(y - 38, 0, 14)
        slope = .69 * np.clip((y - 30) / 14, 0, 1) - .44 * np.clip((-y - 78) / 20, 0, 1)
        p.loft(rubber, np.stack((x, y + side * slope * radius * np.cos(t), depth), -1))
        p.plate(rubber, rect(side * 112, -.5, 44, 25, 8), -18, 5, 4)
        for h, w in ((28, 45), (-47, 51)):
            p.plate(case, rect(side * 80, h, w, 31, 6, side * .07), -40, -36, 1.5)
            p.plate(black, rect(side * 48, h * .72, 58, 13, 5, side * h * .011), -45, -39, 2)
        # Thumb wheels. The two upper ones sit diagonally across the horns.
        for x, h, a in ((124, 57, side * .62), (87, 0, pi / 2), (86, 32, pi / 2)):
            x *= side
            p.plate(case, rect(x, h, 20, 7, 1, a), -.2, 1, .4)
            for i in range(-2, 3):
                p.plate(black, rect(x + 3.2 * i * cos(a), h + 3.2 * i * sin(a), 3, 5, .7, a), .5, 3.6, .65)


class Wheel:
    def __init__(self, body, cockpit):
        self.cockpit = cockpit
        col = cockpit.column
        right = Vector((0, -1, 0))
        self.base = Matrix((right, right.cross(col), -col)).transposed().to_4x4()
        self.base.translation = cockpit.hub
        self.printed = []
        black = flat("Satin black", (.016, .017, .019), .41, .29)
        case = flat("Wheel casting", (.006, .007, .009), .33, .48)
        alloy = flat("Cut aluminium", (.88, .91, .95), .19, .86)
        key = flat("Push switch", (.024, .025, .026), .42)
        p = Parts()
        frame(p, black, alloy, case)
        inks = [flat("Wheel ink", c, .36, .12) for c in
                [(.86, .89, .91), (1, .6, .025), (.91, .14, .04), (.67, .98, .08), (.31, .15, 1)]]

        def label(word, x, y, ink=0, size=4.1, z=.09):
            font = bpy.data.curves.new("Print", "FONT")
            font.body, font.size, font.resolution_u = word, size / 1000, 2
            font.align_x, font.align_y = "CENTER", "CENTER"
            font.materials.append(inks[ink])
            o = bpy.data.objects.new(word, font)
            bpy.context.scene.collection.objects.link(o)
            o.parent = body
            self.printed.append((o, Matrix.Translation(Vector((x, y, z)) / 1000)))

        # Raised switch guards, silk-screened rings and the rubber buttons inside.
        for side, bank in [(-1, [("RA", 0), ("FCY", 1), ("SCR", 0), ("FLA", 1), ("WIPER", 4), ("NEUTRAL", 3)]),
                           (1, [("ST", 2), ("PIT", 2), ("OK", 3), ("DRI", 4), ("MARKER", 0), ("FUEL", 3)])]:
            for (word, ink), (x, y, tx, ty) in zip(bank, [(106, 71, 116, 80), (83, 63, 83, 75), (69, 43, 69, 55),
                                                          (69, 16, 69, 28), (66, -16, 50, -9), (68, -41, 68, -53)]):
                at = (x * side, y, 0)
                p.lathe(inks[ink], at, [(9.7, -.2), (9.7, .47), (8.5, .55)], 32)
                p.lathe(case, at, [(8.6, .35), (8.6, 3.7), (7.8, 4.6), (6.4, 4.6), (6.3, 2.5)], 32)
                p.lathe(alloy, at, [(8.5, 3.8), (8.2, 4.25), (7.68, 4.68)], 32, caps=False)
                p.lathe(key, at, [(5.85, 2), (5.85, 6.6), (5.3, 7.25), (4.5, 7.35)])
                label(word, tx * side, ty, ink)

        for x, y, word, rgb in [(-38, -46, "PEDAL", (.21, .72, .004)), (0, -65, "ENGINE", (.86, .88, .89)),
                                (38, -46, "STRATEGY", (.88, .011, .016))]:
            mat = flat(word, rgb, .32, .13, Coat_Weight=.28)
            p.lathe(case, (x, y, 0), [(14, 0), (14, 3), (13, 4)], 36)
            p.lathe(mat, (x, y, 0), [(13, 2), (13, 10), (12.4, 10.9), (11, 11)], 36)
            p.plate(mat, rect(x, y, 8, 24, 3), 10, 17, 1.6)
            p.plate(case, rect(x, y + 11.2, 7, 4.8, 1.8), 16, 17.3, .46)
            label("12", x, y + 11.2, 0, 3.6, 17.45)
            label(word, x, y + 16.5, 2 if x == 0 else 3)
        p.lathe(case, (0, -19, 0), [(17, 0), (17, 9), (16, 11), (14, 11)], 60)
        p.lathe(inks[1], (0, -19, 0), [(13.7, 10), (13.7, 11.3), (12.9, 12)], 48)
        for i in range(12):
            a = i * pi / 6
            label(str(i or 12), 19.7 * sin(a), 19.7 * cos(a) - 19, 0 if i else 2)
            p.plate(case, rect(16.6 * sin(a), 16.6 * cos(a) - 19, 4, 2, .65, -a), 3, 9, .7)
        p.plate(inks[2], rect(0, -3, 2.2, 4, .6), 9, 11.7, .6)

        # A replaceable, edge-to-edge LCD under a very slightly proud surround.
        p.plate(case, rect(0, 47, 115, 73, 1.4), -.5, 1.6, .65)
        n = Nodes("Wheel LCD")
        self.screen = n.add("ShaderNodeTexImage", {"Vector": n.uv()}, extension="EXTEND")
        self.bright = n.b.inputs["Emission Strength"]
        mat = n.pbr(Base_Color=(.003, .004, .007, 1), Roughness=.29, Specular_IOR_Level=.19,
                    Emission_Color=self.screen, Emission_Strength=0)
        display = mesh("Wheel LCD", [(-.056, .012, .0017), (.056, .012, .0017), (.056, .082, .0017), (-.056, .082, .0017)],
                       [(0, 1, 2, 3)], mat, [(0, 0), (1, 0), (1, 1), (0, 1)])
        display.parent = body

        def lamp(x, y, colour):
            n = Nodes("Wheel LED")
            mat = n.pbr(Base_Color=(.014, .017, .018, 1), Roughness=.21, Emission_Color=(*colour, 1))
            p.lathe(case, (x, y, 0), [(2.55, -.1), (2.55, .8), (2, 1.1)], 16)
            p.lathe(mat, (x, y, 0), [(1.84, 1), (1.8, 1.5), (1.25, 2.05), (.6, 2.2)], 16)
            return n.b.inputs["Emission Strength"]

        colours = [(0.05, 1, .086)] * 4 + [(1, .58, .01)] * 4 + [(1, .025, .009)] * 4
        self.lights = [lamp((i - 5.5) * 6.8, 88.5, rgb) for i, rgb in enumerate(colours)]
        self.sides = [lamp(side * 65.5, 61 + 6.25 * i, (.025, .33, 1)) for side in (-1, 1) for i in range(5)]
        self.parts = (p.make("Wheel", body), display)
        self.turn(0)

    def turn(self, angle):
        m = self.cockpit.turned(angle) @ self.base
        for o in self.parts:
            o.matrix_basis = m
        for o, at in self.printed:
            o.matrix_basis = m @ at
