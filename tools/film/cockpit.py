"""The inside of the Ferrari 499P, for the shot that looks out from it.

The site's cars have a tidy cabin that is made to be looked into. A real one, seen from the camera
that races with it, is another thing: a black cave behind the driver's right ear, a low arch of
glass at the far end, and in between a mirror that is a television, notes on the roof, cables, a
fan and whatever else the crew has fastened there. So this one is laid out from what such a
camera sees. Places are given as points of a picture 1920 wide and 1080 high, and how far ahead
in the car (in metres, from the middle between the axles) the thing is: `seen` turns that into
a place in the car. Everything was made by eye from race footage; none of it is traced or copied.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from shade import Nodes, flat, mesh, quads, smooth
from wheel import Wheel

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "blender"))

# The camera, in the car's axes: x ahead, y left, z up. It looks a little to the left, and level.
EYE, YAW, LENS = Vector((-0.28, -0.145, 0.81)), math.radians(7.5), 30.0
# The camera on the roof whose picture the mirror shows: where it is, how far it looks down, its lens.
REAR, DOWN, REAR_LENS = Vector((-0.55, 0.0, 1.235)), math.radians(4.5), 23.0
RATIO = 10.5  # turns of the steering wheel for one of the front wheels
FILL = 0.30  # watts of light in the cabin for every unit of the sky's


def seen(px, py, x):
    """Where in the car the camera sees the point (px, py) of its picture, `x` ahead."""
    f = LENS / 36 * 1920
    px, py, x = np.broadcast_arrays(*(np.asarray(v, float) for v in (px, py, x)))
    right, up = (px - 960) / f, (540 - py) / f
    way = np.stack([math.cos(YAW) + right * math.sin(YAW), math.sin(YAW) - right * math.cos(YAW), up], -1)
    return np.array(EYE) + way * ((x - EYE.x) / way[..., 0])[..., None]


def shown(p):
    """The other way round: where in the picture a place in the car is."""
    d = np.asarray(p, float) - np.array(EYE)
    deep = np.maximum(d[..., 0] * math.cos(YAW) + d[..., 1] * math.sin(YAW), 1e-3)
    right = d[..., 0] * math.sin(YAW) - d[..., 1] * math.cos(YAW)
    f = LENS / 36 * 1920
    return 960 + f * right / deep, 540 - f * d[..., 2] / deep


def curve(points, n, closed=False):
    """A smooth line through the points, as `n` points evenly apart."""
    p = np.asarray(points, float)
    q = np.concatenate([p[-1:], p, p[:2]]) if closed else np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    t = np.linspace(0, 1, 24, endpoint=False)[:, None, None]
    a, b, c, d = q[:-3], q[1:-2], q[2:-1], q[3:]
    # Through the points, and gentle where they are unevenly spaced.
    line = 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
    line = line.transpose(1, 0, 2).reshape(-1, p.shape[1])
    line = np.concatenate([line, line[:1] if closed else p[-1:]])
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    at = np.linspace(0, far[-1], n, endpoint=not closed)
    return np.stack([np.interp(at, far, line[:, i]) for i in range(p.shape[1])], -1)


def within(px, py, outline):
    """Which points lie inside an outline."""
    o = np.asarray(outline, float)
    inside = np.zeros(np.shape(px), bool)
    for (ax, ay), (bx, by) in zip(o, np.roll(o, -1, 0)):
        if ay != by:
            inside ^= ((ay > py) != (by > py)) & (px < (bx - ax) * (py - ay) / (by - ay) + ax)
    return inside


class Cockpit:
    """`body` is the car's root, whose axes are x ahead, y left, z up; `parts` its own objects."""

    # The opening the driver looks through, the lower edge of the glass's dark band, the door's window.
    OPENING = [(398, 1000), (398, 800), (398, 640), (400, 520), (412, 430), (446, 366), (512, 322), (640, 296), (960, 285), (1200, 274), (1335, 276), (1424, 306), (1484, 372), (1514, 470), (1530, 620), (1560, 800), (1580, 1000), (980, 1060)]
    ARCH = [(330, 575), (430, 538), (520, 509), (620, 487), (760, 466), (900, 456), (1100, 452), (1250, 458), (1400, 479), (1515, 514), (1610, 555)]
    WINDOW = [(1800, 338), (1814, 304), (1880, 272), (2100, 196), (2480, 90), (2560, 200), (2560, 900), (2400, 1010), (2050, 880), (1856, 806), (1808, 776), (1796, 700)]

    def __init__(self, design, body, parts):
        from kit.finish import finished

        assert design == "ferrari", "only the Ferrari's cabin is built"
        self.body, self.made = body, []
        for o in parts:
            kind = o.name.split(".")[0]
            # The film's cars carry a plain cabin for looks from outside, and black glass round the
            # panes that hides their edges: neither is there for whoever sits inside.
            if kind.startswith(("chassis__", "cockpit__")) or kind == "body__frit":
                o.hide_render = True
            if kind == "body__glass":
                # The door's window is so close that its pane, and what lies on it, is a blur: it is left out.
                import bmesh

                b = bmesh.new()
                b.from_mesh(o.data)
                bmesh.ops.delete(b, geom=[f for f in b.faces if f.calc_center_median().x < 0.6], context="FACES")
                b.to_mesh(o.data)
                b.free()
            for slot in o.material_slots:
                if slot.material and slot.material.name.split(".")[0] in ("shell", "carbon", "trim", "accent", "number", "decal"):
                    slot.material = self.lined(slot.material)
        look = {n: self.carried(finished(n)) for n in ("carbon", "rubber", "plastic", "suede", "alloy", "steel", "braid")}
        look.update(
            bare=self.bare(),
            aramid=self.aramid("cabin aramid", (0.010, 0.009, 0.008), (0.135, 0.088, 0.062)),
            seat=self.aramid("cabin seat", (0.007, 0.007, 0.006), (0.040, 0.035, 0.016)),
            lip=flat("cabin lip", (0.17, 0.125, 0.10), 0.7),
            black=flat("cabin black", (0.012, 0.012, 0.013), 0.42),
            gloss=flat("cabin gloss", (0.006, 0.006, 0.007), 0.16),
            red=flat("cabin red", (0.13, 0.009, 0.008), 0.45),
        )
        self.look = look
        # The steering wheel turns about its column, which slopes down ahead of the driver.
        rake = math.radians(16)
        self.hub, self.column = Vector((0.66, 0.205, 0.621)), Vector((math.cos(rake), 0, -math.sin(rake)))
        self.shell(parts)
        self.glass()
        self.dash()
        self.gear()
        self.near()
        self.wheel = Wheel(body, self)
        # What little light a camera needs to see anything at all in here.
        d = bpy.data.lights.new("cabin", "AREA")
        d.shape, d.size, d.size_y, d.color = "RECTANGLE", 0.5, 0.4, (0.93, 0.97, 1.0)
        self.fill = bpy.data.objects.new("cabin", d)
        bpy.context.scene.collection.objects.link(self.fill)
        self.fill.parent, self.fill.location = body, (-0.30, -0.28, 0.90)
        self.fill.rotation_euler = (Vector((0.5, 0.1, 0.80)) - self.fill.location).to_track_quat("-Z", "Y").to_euler()
        self.fill.visible_camera = self.fill.visible_transmission = self.fill.visible_glossy = False
        self.day = 1.0
        self.turn(0.0)

    # ------------------------------------------------------------ tools
    def put(self, name, v, f, mat, **kw):
        o = mesh("cabin " + name, v, f, self.look.get(mat, mat) if isinstance(mat, str) else mat, **kw)
        o.parent = self.body
        self.made.append(o)
        return o

    def tube(self, name, path, thick, mat, sides=10, n=None, closed=False):
        """A hose or cable along a line; `thick` is its radius, or one for every point."""
        p = curve(path, n or max(8, len(path) * 8), closed)
        d = np.gradient(p, axis=0) if not closed else np.roll(p, -1, 0) - np.roll(p, 1, 0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        u = np.zeros_like(p)
        u[0] = np.cross(d[0], (0, 0, 1) if abs(d[0][2]) < 0.9 else (0, 1, 0))
        for i in range(1, len(p)):
            u[i] = u[i - 1] - d[i] * (u[i - 1] @ d[i])
            u[i] /= np.linalg.norm(u[i])
        u[0] /= np.linalg.norm(u[0])
        w = np.cross(d, u)
        a = np.linspace(0, 2 * np.pi, sides, endpoint=False)[None, :, None]
        r = np.broadcast_to(np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, np.size(thick)), np.atleast_1d(thick)) if np.size(thick) != len(p) else thick, len(p))[:, None, None]
        v = p[:, None] + r * (np.cos(a) * u[:, None] + np.sin(a) * w[:, None])
        return self.wrap(name, v, mat, closed)

    def wrap(self, name, rings, mat, closed=False):
        """A skin over rings of points."""
        v = np.concatenate([rings, rings[:, :1]], 1)
        if closed:
            v = np.concatenate([v, v[:1]])
        return self.put(name, v.reshape(-1, 3), quads(*v.shape[:2]), mat)

    def lathe(self, name, at, axis, profile, mat, sides=64):
        """Turned round an axis: pairs of radius and height."""
        a = np.asarray(axis, float) / np.linalg.norm(axis)
        u = np.cross(a, (0, 0, 1) if abs(a[2]) < 0.9 else (0, 1, 0))
        u /= np.linalg.norm(u)
        w, t = np.cross(a, u), np.linspace(0, 2 * np.pi, sides, endpoint=False)[:, None]
        return self.wrap(name, np.stack([np.asarray(at) + a * h + r * (np.cos(t) * u + np.sin(t) * w) for r, h in profile]), mat)

    def block(self, name, at, size, mat, axes=None, edge=0.004):
        """A box with worn edges; `axes` are the rows ahead, left and up of its own."""
        import bmesh

        b = bmesh.new()
        bmesh.ops.create_cube(b, size=1.0)
        for v in b.verts:
            v.co = Vector(np.array(v.co) * np.array(size))
        bmesh.ops.bevel(b, geom=list(b.edges), offset=min(edge, min(size) * 0.45), segments=4, affect="EDGES", profile=0.5)
        me = bpy.data.meshes.new("cabin " + name)
        b.to_mesh(me)
        b.free()
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        me.materials.append(self.look[mat] if isinstance(mat, str) else mat)
        o = bpy.data.objects.new("cabin " + name, me)
        bpy.context.scene.collection.objects.link(o)
        m = Matrix(np.asarray(axes, float).T.tolist()).to_4x4() if axes is not None else Matrix.Identity(4)
        o.parent, o.matrix_basis = self.body, Matrix.Translation(Vector(at)) @ m
        self.made.append(o)
        return o

    def on(self, px, py, off=0.0):
        """The place on the cabin's skin behind a point of the picture, `off` metres in front of it."""
        e = Vector(EYE)
        d = (Vector(seen(px, py, 1.0)) - e).normalized()
        hit = self.skin.ray_cast(e, d)[0]
        return np.array(hit - d * off) if hit else seen(px, py, 0.4)

    def sticker(self, name, corners, image, off=0.0015, power=1.0, n=24):
        """A picture stuck on the skin: its corners in the camera's picture, from the top left, clockwise."""
        a, b, c, d = np.array(corners, float)
        s, t = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
        p = (a * (1 - s)[..., None] + b * s[..., None]) * (1 - t)[..., None] + (d * (1 - s)[..., None] + c * s[..., None]) * t[..., None]
        v = np.array([self.on(x, y, off) for x, y in p.reshape(-1, 2)])
        q = Nodes("cabin " + name)
        pic = q.image(image, q.uv(), extend="CLIP")
        q.pbr(Base_Color=q.mix(power, (0, 0, 0), pic.outputs[0]), Roughness=0.62, Alpha=pic.outputs[1])
        return self.put(name, v, quads(n, n, flip=True), q.mat, uv=np.stack([s.ravel(), 1 - t.ravel()], -1))

    # ------------------------------------------------------------ what it is made of
    def bare(self):
        """The tub's inside: laminate straight from the mould, dull, with a hint of its weave."""
        n = Nodes("cabin bare")
        p = n.add("ShaderNodeTexCoord").outputs["Object"]
        old = n.noise(p, 7, 5, 0.62)
        c = n.mix(old, (0.008, 0.008, 0.009), (0.022, 0.021, 0.020))
        return n.pbr(Base_Color=c, Roughness=n.math("ADD", 0.38, n.math("MULTIPLY", old, 0.25)), Normal=n.bump(n.noise(p, 210, 3), 0.25, 0.0012))

    def aramid(self, name, dark, light):
        """Carbon and aramid woven together, dull and a little dirty."""
        from kit.finish import tile, weave

        n = Nodes(name)
        p = n.add("ShaderNodeTexCoord").outputs["Object"]
        w = n.add("ShaderNodeTexImage", {"Vector": n.scaled(p, 105, 105, 105)}, projection="BOX", projection_blend=0.05)
        w.image = tile("twill", weave())
        w = n.split(w.outputs[0])
        old = n.noise(p, 13, 5, 0.65)
        c = n.mix(w[1], dark, light)
        c = n.mix(n.math("MULTIPLY", old, 0.75), c, tuple(0.5 * a + 0.3 * b for a, b in zip(dark, light)))
        return n.pbr(Base_Color=c, Roughness=n.math("ADD", 0.34, n.math("MULTIPLY", old, 0.2)), Normal=n.bump(w[0], 0.35, 0.0006))

    @staticmethod
    def carried(m):
        """The patterns of the stills lie still in the world, where this car would drive through them."""
        t = m.node_tree
        here = [n for n in t.nodes if n.type == "NEW_GEOMETRY" and n.outputs["Position"].is_linked]
        if here:
            own = t.nodes.new("ShaderNodeTexCoord").outputs["Object"]
            for link in [x for n in here for x in n.outputs["Position"].links]:
                t.links.new(own, link.to_socket)
        return m

    def lined(self, m):
        """The same paint outside, bare carbon inside."""
        name = m.name + " lined"
        if name in bpy.data.materials:
            return bpy.data.materials[name]
        m = m.copy()
        m.name = name
        t = m.node_tree
        out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
        paint = out.inputs["Surface"].links[0].from_socket
        side, bare, either = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeBsdfPrincipled"), t.nodes.new("ShaderNodeMixShader")
        bare.inputs["Base Color"].default_value, bare.inputs["Roughness"].default_value = (0.014, 0.0145, 0.016, 1), 0.55
        t.links.new(side.outputs["Backfacing"], either.inputs[0])
        t.links.new(paint, either.inputs[1])
        t.links.new(bare.outputs[0], either.inputs[2])
        t.links.new(either.outputs[0], out.inputs["Surface"])
        return m

    # ------------------------------------------------------------ the cave
    def shell(self, parts):
        """The tub from inside: from the opening in front it widens to just within the car's own skin."""
        v, f = [], []
        for o in parts:
            if o.name.split(".")[0] in ("body__shell", "body__frit", "body__glass", "body__carbon", "body__dark"):
                f += [tuple(i + len(v) for i in q.vertices) for q in o.data.polygons]
                v += [tuple(o.matrix_basis @ q.co) for q in o.data.vertices]
        car = BVHTree.FromPolygons(v, f)
        n, middle = 720, 0.76
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        way = np.stack([np.cos(a), np.sin(a)], -1)  # left, up
        edge = seen(*curve(self.OPENING, 900, closed=True).T, 0.50)[:, 1:]
        centre = np.array([(edge[:, 0].min() + edge[:, 0].max()) / 2, middle])
        turn = np.unwrap(np.arctan2(edge[:, 1] - centre[1], edge[:, 0] - centre[0]))
        long = np.linalg.norm(edge - centre, axis=1)
        order = np.argsort(turn % (2 * np.pi))
        near = np.interp(a, (turn % (2 * np.pi))[order], long[order], period=2 * np.pi)

        def room(x):
            """How far it is to the car's skin, all round."""
            out = np.empty(n)
            for i, (y, z) in enumerate(way):
                hit = car.ray_cast(Vector((x, 0, middle)), Vector((0, y, z)))
                out[i] = hit[3] - 0.022 if hit[0] else 0.5
            out = np.clip(out, 0.12, 0.5)
            for _ in range(3):
                out = np.convolve(np.concatenate([out[-12:], out, out[:12]]), np.ones(25) / 25, "valid")
            return out

        at = np.linspace(0.44, -0.70, 24)
        wide = np.stack([room(x) for x in at])
        wide = np.stack([np.convolve(np.pad(w, 2, "edge"), np.ones(5) / 5, "valid") for w in wide.T], -1)
        rings = []
        # The lip of the opening, then round a cove into the walls.
        for x, more in ((0.545, 0.010), (0.538, 0.002), (0.53, 0.0), (0.505, 0.0), (0.498, 0.002), (0.494, 0.008), (0.492, 0.020)):
            rings.append(np.concatenate([np.full((n, 1), x), centre + way * (near + more)[:, None]], 1))
        for t in np.linspace(0.06, 1, 40):
            x = 0.492 - 0.10 * (1 - math.sqrt(1 - t * t))
            out = np.maximum(np.array([np.interp(-x, -at, w) for w in wide.T]), near + 0.03)
            r = (near + 0.02) * (1 - t) + out * t
            rings.append(np.concatenate([np.full((n, 1), x), (centre * (1 - t)) + np.array([0, middle]) * t + way * r[:, None]], 1))
        for x in np.arange(0.386, -0.70, -0.006):
            out = np.maximum(np.array([np.interp(-x, -at, w) for w in wide.T]), near + 0.03 if x > 0.2 else 0)
            rings.append(np.concatenate([np.full((n, 1), x), np.array([0, middle]) + way * out[:, None]], 1))
        rings.append(np.concatenate([np.full((n, 1), -0.72), np.array([0, middle]) + way * 0.01], 1))
        v = np.stack(rings)
        rows = len(v)
        v = np.concatenate([v, v[:, :1]], 1)
        faces = quads(rows, n + 1)
        self.skin = BVHTree.FromPolygons([tuple(p) for p in v.reshape(-1, 3)], [tuple(q) for q in faces])
        flat_ = v.reshape(-1, 3)
        # Out of either door: the same window, mirrored.
        ring = curve(self.WINDOW, 220, closed=True)
        px, py = shown(np.stack([flat_[:, 0], -np.abs(flat_[:, 1]), flat_[:, 2]], -1))
        out = within(px, py, ring) & (flat_[:, 0] < 0.485) & (flat_[:, 0] > EYE.x + 0.06)
        faces = faces[~out[faces].all(1)]
        px, py = shown(flat_)
        ply = within(px, py, curve([(250, 560), (270, 300), (420, 150), (600, 100), (655, 290), (500, 318), (430, 368), (396, 470), (392, 640), (300, 700)], 90, closed=True))
        lip = np.zeros(len(flat_), bool)
        lip[: 5 * (n + 1)] = True
        kind = np.where(lip[faces].all(1), 2, np.where(ply[faces].any(1), 1, 0))
        o = self.put("shell", flat_, faces, "bare")
        o.data.materials.append(self.look["aramid"])
        o.data.materials.append(self.look["lip"])
        o.data.polygons.foreach_set("material_index", kind.astype(np.int32))
        o.data.update()
        # A seal round each window, and the painted edge of the door beyond it.
        seal = np.array([self.on(x, y) for x, y in ring if x < 2540])
        for side, name in ((1, "right"), (-1, "left")):
            p = seal * [1, side, 1]
            self.tube("seal " + name, p[::3], 0.0085, "black", n=240, closed=True)
            self.tube("door edge " + name, (p + [0.004, -side * 0.0135, 0])[::3], 0.0042, "red", n=240, closed=True)

    def glass(self):
        """The dark band round the top of the windscreen, through which next to nothing is seen."""
        low = curve(self.ARCH, 120)
        t = np.linspace(0, 1, 30)[:, None]
        py = low[None, :, 1] * (1 - t) + 215 * t
        px = np.broadcast_to(low[None, :, 0], py.shape)
        x = np.full(px.shape, 0.80)
        for _ in range(6):
            x = 0.80 - 0.9 * seen(px, py, x)[..., 1] ** 2
        q = Nodes("cabin band")
        # Clearest at its lower edge, black a hand higher up, where the roof begins behind it.
        up = q.math("SUBTRACT", 1.0, q.math("MULTIPLY", q.split(q.uv())[1], 3.4), clamp=True)
        see = q.add("ShaderNodeBsdfTransparent", {"Color": q.mix(up, (0.0, 0.0, 0.0), (0.040, 0.034, 0.045))}).outputs[0]
        shine = q.add("ShaderNodeBsdfGlossy", {"Color": (1, 1, 1, 1), "Roughness": 0.12}).outputs[0]
        q.t.nodes.remove(q.b)
        q.t.links.new(q.add("ShaderNodeMixShader", {0: 0.025, 1: see, 2: shine}).outputs[0], q.t.nodes["Material Output"].inputs["Surface"])
        self.put("band", seen(px, py, x).reshape(-1, 3), quads(30, 120), q.mat, uv=np.stack(np.broadcast_arrays(np.linspace(0, 1, 120), t), -1).reshape(-1, 2))

    # ------------------------------------------------------------ what is in it
    def dash(self):
        look = self.look
        rows = [
            (1.17, [(330, 730), (640, 732), (770, 712), (805, 682), (840, 664), (1000, 656), (1150, 658), (1195, 674), (1225, 712), (1330, 735), (1640, 740)]),
            (1.14, [(330, 716), (640, 714), (765, 696), (800, 664), (838, 647), (1000, 639), (1150, 641), (1198, 656), (1228, 694), (1330, 718), (1640, 722)]),
            (1.12, [(330, 718), (640, 715), (766, 697), (802, 666), (840, 649), (1000, 641), (1150, 643), (1196, 658), (1226, 696), (1330, 720), (1640, 724)]),
            (1.00, [(330, 735), (640, 728), (762, 714), (800, 692), (840, 676), (1000, 668), (1150, 670), (1190, 684), (1226, 716), (1330, 738), (1640, 745)]),
            (0.86, [(330, 765), (640, 757), (770, 735), (810, 722), (850, 714), (1000, 710), (1130, 712), (1180, 726), (1230, 748), (1330, 765), (1640, 775)]),
            (0.80, [(330, 800), (640, 795), (770, 790), (810, 788), (850, 786), (1000, 785), (1130, 787), (1180, 792), (1230, 798), (1330, 802), (1640, 810)]),
            (0.74, [(330, 960), (640, 960), (770, 960), (810, 960), (850, 960), (1000, 960), (1130, 960), (1180, 960), (1230, 960), (1330, 960), (1640, 960)]),
        ]
        fine = [np.concatenate([curve(line, 200), np.full((200, 1), x)], 1) for x, line in rows]
        sheet = np.stack([curve(np.stack(fine)[:, i], 60) for i in range(200)], 1)
        self.put("dash", seen(*sheet.reshape(-1, 3).T), quads(60, 200), "suede")
        top = [p for p in rows[1][1] if 700 < p[0] < 1300]
        self.tube("dash edge", [seen(x, y + 1, 1.135) for x, y in top], 0.0055, "rubber", n=90)
        # The flat box between wheel and fan: its lid shines like water under a wet sky.
        a, b = seen(784, 800, 0.735), seen(1138, 800, 0.735)
        c = seen(960, 712, 0.735)
        self.block("box", ((0.735 + 0.055), (a[1] + b[1]) / 2, (a[2] + c[2]) / 2 - 0.03), (0.11, a[1] - b[1], c[2] - a[2] + 0.06), "black", edge=0.0035)
        self.block("lid", ((0.735 + 0.055), (a[1] + b[1]) / 2, c[2] + 0.002), (0.112, a[1] - b[1] + 0.004, 0.005), "gloss", edge=0.002)
        # The fan in its housing.
        at, axis = seen(1296, 822, 0.70), np.array([-0.90, -0.10, 0.42])
        self.lathe("fan", at, axis, [(0.100, -0.07), (0.100, -0.012), (0.0985, -0.010), (0.0965, -0.010), (0.0965, 0.010), (0.0955, 0.013), (0.0915, 0.013), (0.0905, 0.016), *[(0.0900 - 0.0016 * (i % 2), 0.017 + 0.0024 * i) for i in range(8)], (0.0860, 0.041), (0.076, 0.046), (0.0745, 0.0445), (0.060, 0.0465), (0.0592, 0.0482), (0.045, 0.0505), (0.0442, 0.0492), (0.030, 0.0512), (0.0001, 0.052)], "plastic", 128)
        for i in range(6):
            t = i / 6 * 2 * math.pi + 0.3
            u = np.cross(axis, (0, 0, 1)) / np.linalg.norm(np.cross(axis, (0, 0, 1)))
            w = np.cross(axis / np.linalg.norm(axis), u)
            self.lathe("fan screw", at + axis / np.linalg.norm(axis) * 0.0425 + 0.080 * (math.cos(t) * u + math.sin(t) * w), axis, [(0.0036, -0.002), (0.0036, 0.0022), (0.0028, 0.003), (0.0001, 0.0024)], "steel", 16)

    def gear(self):
        """What is fastened in front of the driver: mirror, monitor, a small camera, cables."""
        look = self.look

        def face(name, corners, x, grow, thick, mat, edge):
            """A flat box whose front fills four corners of the picture, from the top left, clockwise."""
            a, b, c, d = (seen(*p, x) for p in corners)
            left, up = (a + d - b - c) / 2, (a + b - c - d) / 2
            wide, high = np.linalg.norm(left), np.linalg.norm(up)
            left, up = left / wide, up / high
            back = np.cross(left, up)
            back /= np.linalg.norm(back)
            up = np.cross(back, left)
            middle = (a + b + c + d) / 4
            self.block(name, middle + back * (thick / 2 + 0.0006), (thick, wide + 2 * grow, high + 2 * grow), mat, (back, left, up), edge)
            return middle, left * wide, up * high, back

        def picture(name, place, mat, round_, n=40):
            """The lit part of a display, with round corners."""
            middle, left, up, back = place
            t = np.linspace(0, 2 * np.pi, 4 * n, endpoint=False) + 1e-4
            w, h = np.linalg.norm(left) / 2, np.linalg.norm(up) / 2
            c, s = np.cos(t), np.sin(t)
            corner = np.stack([np.sign(c) * (w - round_) + round_ * c, np.sign(s) * (h - round_) + round_ * s], -1)
            v = np.concatenate([[(0, 0)], corner])
            f = np.stack([np.zeros(4 * n, int), 1 + (np.arange(4 * n) + 1) % (4 * n), 1 + np.arange(4 * n)], -1)
            p = middle - back * 0.0004 + v[:, :1] * left / (2 * w) + v[:, 1:] * up / (2 * h)
            return self.put(name, p, f, mat, uv=np.stack([0.5 - v[:, 0] / (2 * w), 0.5 + v[:, 1] / (2 * h)], -1), soft=False)

        n = Nodes("cabin monitor")
        fade = n.split(n.uv())
        self.idle = n.pbr(Base_Color=(0.05, 0.045, 0.016, 1), Roughness=0.14, Coat_Weight=1.0, Coat_Roughness=0.06, Emission_Color=n.mix(fade[0], (0.32, 0.27, 0.10), (0.05, 0.045, 0.03)))
        self.asleep = n.b.inputs["Emission Strength"]
        # The mirror shows what a camera on the roof sees behind the car.
        place = face("mirror", [(862, 382), (1342, 357), (1342, 444), (868, 468)], 0.56, 0.0065, 0.030, "gloss", 0.012)
        q = Nodes("cabin mirror")
        self.rear = q.add("ShaderNodeTexImage", {"Vector": q.uv()}, extension="EXTEND")
        q.pbr(Base_Color=(0.004, 0.004, 0.004, 1), Roughness=0.10, Emission_Color=self.rear.outputs[0], Emission_Strength=1.0)
        self.behind = q.b.inputs["Emission Strength"]
        picture("mirror picture", place, q.mat, 0.0085)
        # The radar's monitor beside it: dark unless a car is close behind.
        place = face("monitor", [(588, 372), (752, 361), (754, 452), (592, 461)], 0.58, 0.0105, 0.034, "black", 0.007)
        self.block("monitor hood", place[0] + place[2] * 0.5 + np.array([-0.004, 0, 0.0165]), (0.05, np.linalg.norm(place[1]) + 0.03, 0.013), "black", edge=0.004)
        picture("monitor picture", place, self.idle, 0.002)
        for i in range(6):
            p = seen(598 + 27 * i, 351 - 1.9 * i, 0.555)
            self.lathe("monitor key", p, (-1, 0, 0), [(0.0028, 0), (0.0028, 0.002), (0.0001, 0.0024)], "rubber", 12)
        # The bar both hang from.
        self.tube("bar", [seen(470, 338, 0.60), seen(700, 322, 0.60), seen(1000, 312, 0.60), seen(1300, 302, 0.60), seen(1460, 330, 0.60)], 0.0085, "carbon", n=60)
        for px, py in ((640, 326), (742, 322), (905, 330), (1110, 318), (1290, 312)):
            self.block("clamp", seen(px, py, 0.585), (0.02, 0.020, 0.030), "black", edge=0.003)
            self.lathe("clamp screw", seen(px, py - 6, 0.573), (-1, 0, 0), [(0.0036, 0), (0.0036, 0.002), (0.0022, 0.0026), (0.0001, 0.0014)], "steel", 14)
        # A camera on the dash that watches the driver.
        back, left, up = np.array([0.90, 0.42, 0.10]), None, None
        back /= np.linalg.norm(back)
        left = np.cross((0, 0, 1), back)
        left /= np.linalg.norm(left)
        up = np.cross(back, left)
        at = seen(1440, 643, 0.72)
        self.block("camera", at, (0.048, 0.034, 0.033), "plastic", (back, left, up), 0.003)
        self.block("camera plate", at + up * 0.0175, (0.040, 0.028, 0.004), "alloy", (back, left, up), 0.0015)
        self.lathe("camera lens", at + left * 0.017 - back * 0.006 + up * 0.003, left, [(0.0125, 0), (0.0125, 0.011), (0.0115, 0.012), (0.0115, 0.018), (0.0100, 0.0185), (0.0085, 0.015), (0.0001, 0.0135)], "gloss", 32)
        self.tube("camera foot", [at - up * 0.016, seen(1436, 690, 0.725), seen(1452, 724, 0.735)], 0.0042, "alloy")
        self.tube("camera foot", [seen(1452, 706, 0.73), seen(1476, 742, 0.70), seen(1496, 768, 0.68)], 0.0034, "alloy")
        # Cables: from the camera, up the pillar, and in a knot at its foot.
        dice = np.random.default_rng(3)
        for i, r in enumerate((0.0033, 0.0024, 0.0040, 0.0019, 0.0028)):
            line = [(1512 - 4 * i, 416 + 9 * i), (1520 - 3 * i, 480), (1524 + 2 * i, 545), (1532 + 3 * i, 610), (1545 + 3 * i, 680), (1556 - 6 * i, 745), (1530 - 14 * i, 800)]
            self.tube("pillar cable", [seen(px + dice.normal(0, 2.2), py, 0.482 - 0.004 * i) for px, py in line], r, "rubber", n=70)
        for py in (470, 530, 596, 668, 730):
            px = float(np.interp(py, [470, 545, 610, 680, 745], [1514, 1524, 1536, 1549, 1552]))
            self.block("cable tie", seen(px + 3, py, 0.479), (0.009, 0.0125, 0.0045), "black", edge=0.002)
        for i in range(6):
            # Slack in the wires, gathered in loops that lie on one another.
            px, py, wide = 1512 + 7 * i, 772 - 6 * i, 26 + 5 * i
            loop = [(px - wide, py + 26), (px - wide * 0.9, py - 34 - 6 * i), (px + dice.uniform(-6, 6), py - 62 - 7 * i), (px + wide * 0.8, py - 30), (px + wide, py + 30)]
            self.tube("slack", [seen(*q, 0.60 - 0.012 * i + 0.01 * math.sin(j + i)) for j, q in enumerate(loop)], dice.uniform(0.0013, 0.0026), ("rubber", "black", "braid")[i % 3], n=40, sides=8)
        for px, py, mat in ((1488, 716, "alloy"), (1510, 742, "black"), (1532, 706, "black"), (1548, 768, "alloy")):
            self.lathe("plug", seen(px, py, 0.57), dice.normal(0, 1, 3), [(0.0001, -0.014), (0.0062, -0.013), (0.0062, 0.002), (0.0052, 0.003), (0.0052, 0.012), (0.0001, 0.013)], mat, 20)
        self.tube("left cable", [seen(418, 470, 0.485), seen(424, 540, 0.50), seen(452, 562, 0.52), seen(478, 596, 0.55), seen(470, 650, 0.56), seen(430, 700, 0.52)], 0.0021, "rubber", n=60)

    def near(self):
        """What the camera looks past: the shell of the seat, a box beside it, the door's strap, an air hose."""
        def panel(name, line, x, mat, lean, deep=0.16, n=120):
            """A slab with a rounded top edge along `line`; it leans back towards the camera."""
            top = curve(line, n)
            rows = []
            for h, back in ((0.0, 0.050), (-0.003, 0.030), (0.0, 0.012), (-0.002, 0.004), (-0.008, -0.002), (-0.020, -0.005 - 0.02 * lean), (-deep, -0.005 - deep * lean)):
                rows.append(seen(*top.T, x) + np.array([back, 0, h]))
            return self.put(name, np.concatenate(rows), quads(len(rows), n), mat)

        panel("seat", [(-300, 822), (0, 846), (300, 853), (620, 866), (840, 884), (918, 900), (944, 926), (925, 970), (880, 1040), (820, 1130), (780, 1300)], -0.045, "seat", 0.55)
        panel("bin", [(800, 1300), (905, 1040), (955, 935), (1000, 898), (1090, 874), (1300, 858), (1500, 846), (1640, 828), (1740, 830), (1815, 858), (1870, 910), (1960, 970), (2300, 1040)], 0.00, "black", 0.30)
        self.block("label", seen(1016, 872, -0.02), (0.004, 0.024, 0.016), flat("cabin label", (0.15, 0.15, 0.14), 0.6), (np.array([0.8, 0.0, -0.6]), np.array([0, 1.0, 0]), np.array([0.6, 0, 0.8])), 0.002)
        cap = flat("cabin cap", (0.075, 0.030, 0.026), 0.25)
        for px, py in ((1326, 884), (1372, 881)):
            self.lathe("cap", seen(px, py, -0.012), (-0.35, 0.1, 0.93), [(0.0040, -0.01), (0.0040, 0.0005), (0.0030, 0.0018), (0.0001, 0.002)], cap, 28)
        self.block("floor", (0.05, 0, 0.50), (1.6, 1.0, 0.02), "bare", edge=0.002)
        self.tube("strap", [seen(1720, 850, 0.20), seen(1764, 735, 0.24), seen(1806, 655, 0.26), seen(1862, 622, 0.24), seen(1935, 652, 0.20), seen(2010, 760, 0.16)], 0.0066, "black", n=70)
        # Struts and lamps under the roof.
        self.tube("strut", [seen(1512, 30, 0.22), seen(1545, 62, 0.23), seen(1574, 92, 0.24)], 0.0028, "steel")
        self.lathe("strut end", seen(1576, 92, 0.238), (0.2, -0.5, -0.4), [(0.0001, -0.007), (0.006, -0.006), (0.006, 0.005), (0.0001, 0.006)], "alloy", 20)
        self.lathe("roof lamp", self.on(1806, 212, 0.006), (-0.6, 0.6, -0.5), [(0.013, -0.01), (0.013, 0.010), (0.010, 0.013), (0.009, 0.010), (0.0001, 0.009)], "alloy", 32)
        # The hose that blows on the driver hangs loose, and swings in the corners.
        p = np.array([seen(850, -330, 0.02), seen(868, -170, 0.075), seen(905, -50, 0.105), seen(928, 28, 0.115)])
        turns = 26
        s = np.linspace(0, turns, turns * 10 + 1)
        self.hose = self.tube("hose", p, 0.0235 + 0.0019 * np.sin(2 * np.pi * s), flat("cabin hose", (0.13, 0.125, 0.115), 0.55), sides=36, n=len(s))
        self.root = Vector(p[0])

    # ------------------------------------------------------------ frame by frame
    def notes(self, folder):
        """The map of the circuit and the starting drill, drawn by dials.py, on the roof."""
        self.sticker("map", [(396, 168), (616, 118), (640, 278), (420, 318)], f"{folder}/map.png", power=0.62)
        self.sticker("drill", [(716, 72), (1352, 58), (1362, 236), (716, 246)], f"{folder}/drill.png", power=1.0)

    def light(self, sky):
        """`sky` is how bright the sky is that comes in through the glass."""
        self.fill.data.energy = FILL * sky
        self.day = sky

    def show(self, folder, k):
        """The displays in frame `k`, drawn by dials.py: as bright as a screen is that one can read by day."""
        import json

        if not hasattr(self, "revs"):
            self.revs = json.load(open(f"{folder}/revs.json"))
            self.notes(folder)
        for node, name in ((self.wheel.screen, f"{k:04d}"), (self.rear, f"rear-{k:04d}")):
            if os.path.exists(f"{folder}/{name}.png"):
                old = node.image
                node.image = bpy.data.images.load(f"{folder}/{name}.png")
                if old and old.users == 0:
                    bpy.data.images.remove(old)
        self.wheel.bright.default_value = 0.25 * self.day
        self.asleep.default_value = 0.10 * self.day
        self.behind.default_value = 0.62 * self.day
        # The lamps over the display fill up as the revs climb, and all go blue at the change.
        for i, lamp in enumerate(self.wheel.lights):
            lamp.default_value = 5.0 * self.day if self.revs[k] > 0.78 + 0.17 * i / len(self.wheel.lights) else 0.0
        for lamp in self.wheel.sides:
            lamp.default_value = 0.0

    def turned(self, angle):
        """Where the steering wheel stands with the front wheels at `angle`, to the left."""
        return Matrix.Translation(self.hub) @ Matrix.Rotation(-angle * RATIO, 4, self.column) @ Matrix.Translation(-self.hub)

    def turn(self, angle):
        self.wheel.turn(angle)
        # The hose swings outwards.
        self.hose.matrix_basis = Matrix.Translation(self.root) @ Matrix.Rotation(-angle * 2.0, 4, "X") @ Matrix.Translation(-self.root)
