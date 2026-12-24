"""Mesh construction in Blender: solids, the car body and its openings, export.

Frame: the app's, x forward, y up, z right, metres. A Kit collects pieces as
(part, material) groups; pieces made on the right side are mirrored when the
kit is finished. Cars use stations from the nose instead of x (see Body).
"""
import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

from . import shapes2d as sh
from .surface import Surface, catmull, gauss

DARK = "dark"


def bl(x, y, z):
    return Vector((x, -z, y))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _object(mesh, name="piece"):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _boolean(mesh, cutter, operation):
    a = _object(mesh.copy(), "a")
    b = _object(cutter, "b")
    m = a.modifiers.new("b", "BOOLEAN")
    m.object, m.operation, m.solver = b, operation, "EXACT"
    out = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    tmp = a.data
    bpy.data.objects.remove(a)
    bpy.data.meshes.remove(tmp)
    bpy.data.objects.remove(b)
    return out


def _knife(mesh, prism, inside):
    """Cuts mesh along the walls of a prism and splits it into (inside, outside)
    bmeshes; inside(centre) decides for each face. Unlike a boolean this never has
    to guess which side of an open surface is solid."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    for f in bm.faces:
        f.material_index = 0
        f.select = False
    n = len(bm.faces)
    bm.from_mesh(prism)
    bm.faces.ensure_lookup_table()
    for f in bm.faces[n:]:
        f.material_index = 1
    bpy.data.meshes.remove(prism)
    me = bpy.data.meshes.new("cut")
    me.materials.append(None)
    me.materials.append(None)
    bm.to_mesh(me)
    bm.free()
    obj = _object(me, "cut")
    bpy.context.view_layer.objects.active = obj
    me.polygons.foreach_set("select", np.arange(len(me.polygons)) >= n)
    me.edges.foreach_set("select", np.zeros(len(me.edges), bool))
    me.vertices.foreach_set("select", np.zeros(len(me.vertices), bool))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    ebm = bmesh.from_edit_mesh(me)
    for f in ebm.faces:
        f.select_set(f.material_index == 1)
    ebm.select_flush_mode()
    bmesh.update_edit_mesh(me)
    bpy.ops.mesh.intersect(mode="SELECT_UNSELECT", separate_mode="NONE", threshold=1e-6, solver="EXACT")
    bpy.ops.object.mode_set(mode="OBJECT")
    halves = []
    for want in (True, False):
        bm = bmesh.new()
        bm.from_mesh(me)
        # The middle of a concave face can lie outside it; a triangle's cannot.
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3 and f.material_index == 0])
        drop = [f for f in bm.faces if f.material_index == 1 or bool(inside(f.calc_center_median())) != want]
        bmesh.ops.delete(bm, geom=drop, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
        halves.append(bm)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(me)
    return halves


def _contains(poly, u, v):
    hit = False
    for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1]):
        if (b > v) != (d > v) and u < (c - a) * (v - b) / (d - b) + a:
            hit = not hit
    return hit


class Kit:
    """Collects pieces. x0 converts car stations: x = x0 - s."""

    def __init__(self, name, x0=0.0, detail=1.0):
        self.name = name
        self.x0 = x0
        self.detail = detail
        self.pieces = []  # (object, part, material, mirror, follow)
        self.default_part = "body"
        self.offset = Matrix.Identity(4)
        self.marks = {}  # {system: {word: (x, y, z)}}, where the app's labels point

    # --- registering --------------------------------------------------------
    def add(self, bm, material, part=None, mirror=False, angle=35, follow=False, name=None):
        if isinstance(bm, bmesh.types.BMesh):
            mesh = bpy.data.meshes.new(name or material)
            bm.to_mesh(mesh)
            bm.free()
        else:
            mesh = bm
        if not len(mesh.polygons):
            print(f"WARNING {self.name}: empty piece {name or ''} ({part or self.default_part}/{material})")
            return None
        mesh.materials.clear()
        mesh.polygons.foreach_set("material_index", np.zeros(len(mesh.polygons), np.int32))
        mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
        if angle and not follow:
            mesh.set_sharp_from_angle(angle=math.radians(angle))
        if not follow and self.offset != Matrix.Identity(4):
            mesh.transform(self.offset)
        obj = _object(mesh, name or material)
        self.pieces.append([obj, part or self.default_part, material, mirror, follow])
        return obj

    def at(self, x=0, y=0, z=0, rx=0, ry=0, rz=0, scale=1.0):
        """Context: pieces added inside are moved. Angles in degrees about app axes."""
        kit = self

        class Moved:
            def __enter__(self):
                self.old = kit.offset
                rot = Matrix.Rotation(math.radians(rx), 4, Vector((1, 0, 0))) if rx else Matrix.Identity(4)
                if ry:
                    rot = Matrix.Rotation(math.radians(ry), 4, Vector((0, 0, 1))) @ rot
                if rz:
                    rot = Matrix.Rotation(math.radians(rz), 4, Vector((0, -1, 0))) @ rot
                kit.offset = self.old @ Matrix.Translation(bl(x, y, z)) @ rot @ Matrix.Scale(scale, 4)

            def __exit__(self, *a):
                kit.offset = self.old

        return Moved()

    def mark(self, system, word, p):
        """A labelled point. Of several, the one nearest the usual camera (+z) stays."""
        v = self.offset @ Vector(bl(*p))
        q = [round(float(a), 4) for a in (v.x, v.z, -v.y)]
        known = self.marks.setdefault(system, {})
        if word not in known or q[2] > known[word][2]:
            known[word] = q

    # --- solids ---------------------------------------------------------------
    def box(self, c, size, material, bevel=0.004, rot=(0, 0, 0), segments=2, **kw):
        """Centre and size in app axes (x, y, z); rot in degrees about them."""
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        for v in bm.verts:
            v.co = Vector((v.co.x * size[0], v.co.y * size[2], v.co.z * size[1]))
        b = min(bevel, min(size) * 0.45)
        if b > 0:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, segments=segments, profile=0.6, affect="EDGES", clamp_overlap=True)
        self._place(bm, c, rot)
        return self.add(bm, material, angle=50, **kw)

    def _place(self, bm, c, rot=(0, 0, 0)):
        m = Matrix.Translation(bl(*c))
        for angle, axis in ((rot[1], (0, 0, 1)), (rot[2], (0, -1, 0)), (rot[0], (1, 0, 0))):
            if angle:
                m = m @ Matrix.Rotation(math.radians(angle), 4, Vector(axis))
        bm.transform(m)

    @staticmethod
    def _basis(direction):
        d = Vector(direction).normalized()
        ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        return d, u, d.cross(u).normalized()

    def lathe(self, profile, a, axis, material, n=32, sweep=360, start=0, closed=False, **kw):
        """Turns (distance along axis, radius) points about the line from a along axis."""
        n = max(6, int(n * min(1, self.detail + 0.25)))
        bm = bmesh.new()
        o = bl(*a)
        d, u, w = self._basis(bl(*axis))
        full = abs(sweep) >= 359.9
        count = n if full else n + 1
        rings = []
        for h, r in profile:
            if r < 1e-6:
                rings.append([bm.verts.new(o + d * h)] * count)
                continue
            rings.append([bm.verts.new(o + d * h + (u * math.cos(t) + w * math.sin(t)) * r) for t in [math.radians(start + sweep * i / n) for i in range(count)]])
        pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if closed else [])
        for r0, r1 in pairs:
            for i in range(n if full else n):
                j = (i + 1) % count
                quad = [r0[i], r0[j], r1[j], r1[i]]
                quad = [v for k, v in enumerate(quad) if v not in quad[:k]]
                if len(quad) > 2:
                    try:
                        bm.faces.new(quad)
                    except ValueError:
                        pass
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return self.add(bm, material, **{"angle": 40, **kw})

    def cyl(self, a, b, r, material, n=24, bevel=None, r2=None, **kw):
        """A cylinder (or cone) from a to b with softened ends."""
        va, vb = Vector(a), Vector(b)
        h = (vb - va).length
        r2 = r if r2 is None else r2
        c = min(r * 0.18, h * 0.2, 0.004) if bevel is None else min(bevel, h * 0.45, r * 0.9)
        prof = [(0, 0), (0, max(0, r - c)), (c, r), (h - c, r2), (h, max(0, r2 - c)), (h, 0)]
        return self.lathe(prof, a, tuple(vb - va), material, n=n, **kw)

    def ring(self, a, axis, outer, inner, width, material, n=36, bevel=0.002, **kw):
        c = min(bevel, width * 0.3, (outer - inner) * 0.3)
        p = [(0, inner + c), (0, outer - c), (c, outer), (width - c, outer), (width, outer - c), (width, inner + c), (width - c, inner), (c, inner)]
        return self.lathe(p, a, axis, material, n=n, closed=True, **kw)

    def ball(self, c, r, material, squash=(1, 1, 1), n=16, **kw):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=n, v_segments=max(6, n // 2), radius=r)
        for v in bm.verts:
            v.co = Vector((v.co.x * squash[0], v.co.y * squash[2], v.co.z * squash[1])) + bl(*c)
        return self.add(bm, material, **{"angle": 0, **kw})

    def tube(self, pts, r, material, n=10, smooth=True, per=6, caps=True, squash=1.0, closed=False, **kw):
        """Sweeps a circle along points. r may be a list, one radius per point."""
        n = n if n < 6 else max(5, int(round(n * min(1, 0.4 + 0.6 * self.detail))))
        p = [tuple(q) for q in pts]
        rs = list(r) if isinstance(r, (list, tuple)) else [r] * len(p)
        data = [(*q, k) for q, k in zip(p, rs)]
        if smooth and len(p) > 2:
            per = max(2, int(per * min(1, 0.4 + 0.6 * self.detail)))
            if closed:
                line = catmull([data[-2], data[-1]] + data + [data[0], data[1]], per)[2 * per : (2 + len(data)) * per]
            else:
                line = catmull(data, per)
        else:
            line = np.array(data)
        q = [bl(*v[:3]) for v in line]
        m = len(q)
        bm = bmesh.new()
        rings = []
        u = None
        for i in range(m):
            if closed:
                t = q[(i + 1) % m] - q[i - 1]
            else:
                t = q[min(m - 1, i + 1)] - q[max(0, i - 1)]
            t = t.normalized()
            if u is None:
                _, u, _ = self._basis(t)
            u = (u - t * u.dot(t)).normalized()
            w = t.cross(u)
            rad = max(1e-5, line[i][3])
            rings.append([bm.verts.new(q[i] + (u * math.cos(k) + w * math.sin(k) * squash) * rad) for k in [2 * math.pi * j / n for j in range(n)]])
        for r0, r1 in zip(rings, rings[1:] + ([rings[0]] if closed else [])):
            for j in range(n):
                bm.faces.new([r0[j], r0[(j + 1) % n], r1[(j + 1) % n], r1[j]])
        if caps and not closed:
            bm.faces.new(rings[0][::-1])
            bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return self.add(bm, material, **{"angle": 50, **kw})

    def hose(self, pts, r, material="rubber", ribs=0, fittings=None, clamps=None, n=12, **kw):
        """A flexible line. ribs = pitch of the corrugations; fittings and clamps
        are the materials of the end nuts and band clamps."""
        line = catmull([tuple(p) for p in pts], 10) if len(pts) > 2 else np.array(pts, float)
        if ribs:
            d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
            m = int(d[-1] / ribs) * 4
            q = np.stack([np.interp(np.linspace(0, d[-1], m + 1), d, line[:, k]) for k in range(3)], -1)
            rs = [r * (1.0 if i % 4 in (1, 2) else 0.84) for i in range(m + 1)]
            self.tube(q, rs, material, n=n, smooth=False, **kw)
        else:
            self.tube(line, r, material, n=n, smooth=False, **kw)
        ends = ((line[0], line[1] - line[0]), (line[-1], line[-2] - line[-1]))
        for p, d in ends:
            d = d / (np.linalg.norm(d) or 1)
            if fittings:
                self.fitting(p, d, r, fittings, **kw)
            if clamps:
                self.ring(tuple(p + d * r * 0.5), tuple(d), r * 1.12, r * 0.98, r * 0.45, clamps, n=20, **kw)
                _, u, _ = self._basis(bl(*d))
                off = Vector((u.x, u.z, -u.y)) * r * 1.2
                self.box(tuple(np.array(p) + d * r * 0.72 + np.array(off)), (r * 0.4, r * 0.4, r * 0.5), clamps, bevel=0.001, **kw)

    def fitting(self, p, d, r, material="anodised_blue", **kw):
        """An aircraft-style hose end: socket, hexagonal nut and collar."""
        p, d = np.array(p, float), np.array(d, float)
        self.lathe([(0, 0), (0, r * 1.18), (r * 1.6, r * 1.18), (r * 1.7, r * 1.05), (r * 1.7, 0)], tuple(p), tuple(d), material, n=14, **kw)
        self.lathe([(0, 0), (0, r * 1.45), (r * 0.9, r * 1.45), (r * 0.9, 0)], tuple(p - d * r * 0.9), tuple(d), "steel", n=6, angle=20, **kw)

    def bolt(self, p, d, r=0.005, material="steel", washer=True, **kw):
        p, d = np.array(p, float), np.array(d, float) / np.linalg.norm(d)
        if washer:
            self.lathe([(0, 0), (0, r * 1.5), (r * 0.25, r * 1.5), (r * 0.25, 0)], tuple(p), tuple(d), material, n=12, angle=30, **kw)
        self.lathe([(0, 0), (0, r), (r * 1.05, r), (r * 1.25, r * 0.8), (r * 1.25, 0)], tuple(p + d * r * 0.2), tuple(d), material, n=6, angle=20, **kw)

    def bolts(self, points, d, r=0.004, material="steel", **kw):
        for p in points:
            self.bolt(p, d, r, material, **kw)

    def plate(self, poly, plane, at, thick, material, bevel=0.0015, bend=None, **kw):
        """A flat panel: poly in a plane ("side" = x,y; "top" = x,z; "front" = z,y),
        centred on `at` along the plane's normal. bend(u, v) offsets the normal."""
        p = sh.ccw(poly)
        axes = {"side": lambda u, v, d: bl(u, v, d), "top": lambda u, v, d: bl(u, d, v), "front": lambda u, v, d: bl(d, v, u)}[plane]
        b = min(bevel, thick * 0.4)
        bm = bmesh.new()
        loops = []
        inner = sh.inset(p, b) if b else p
        for depth, shape in ((-thick / 2, inner), (-thick / 2 + b, p), (thick / 2 - b, p), (thick / 2, inner)):
            loops.append([bm.verts.new(axes(u, v, at + depth + (bend(u, v) if bend else 0))) for u, v in shape])
        for l0, l1 in zip(loops, loops[1:]):
            for i in range(len(p)):
                j = (i + 1) % len(p)
                bm.faces.new([l0[i], l0[j], l1[j], l1[i]])
        bm.faces.new(loops[0][::-1])
        bm.faces.new(loops[-1])
        bm.normal_update()  # new faces have no normal, and concave ones need it
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return self.add(bm, material, **{"angle": 30, **kw})

    def loft(self, rings, material, caps=True, closed_ring=True, sub=0, **kw):
        """Skins rings of (x, y, z) points, all with the same count."""
        rs = [np.array(r, float) for r in rings]
        if sub:
            stack = np.stack(rs)  # rings x points x 3
            stack = np.stack([catmull(stack[:, i], sub) for i in range(stack.shape[1])], 1)
            rs = list(stack)
        bm = bmesh.new()
        vs = [[bm.verts.new(bl(*p)) for p in r] for r in rs]
        n = len(vs[0])
        for a, b in zip(vs, vs[1:]):
            for i in range(n if closed_ring else n - 1):
                j = (i + 1) % n
                try:
                    bm.faces.new([a[i], a[j], b[j], b[i]])
                except ValueError:
                    pass
        if caps and closed_ring:
            bm.faces.new(vs[0][::-1])
            bm.faces.new(vs[-1])
            bm.normal_update()  # new faces have no normal, and concave ones need it
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return self.add(bm, material, **{"angle": 40, **kw})

    def pod(self, c, size, material, power=2.6, n=20, taper=None, rot=(0, 0, 0), **kw):
        """A superellipsoid: mirror shells, tanks, moulded housings."""
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=n, v_segments=max(8, n * 2 // 3), radius=1)
        for v in bm.verts:
            x, y, z = v.co
            k = (abs(x) ** power + abs(y) ** power + abs(z) ** power) ** (-1 / power)
            x, y, z = x * k, y * k, z * k
            if taper:
                f = 1 + taper * x
                y, z = y * f, z * f
            v.co = Vector((x * size[0] / 2, y * size[2] / 2, z * size[1] / 2))
        self._place(bm, c, rot)
        return self.add(bm, material, **{"angle": 0, **kw})

    # --- finishing --------------------------------------------------------------
    def finish(self):
        """Mirrors the right-hand pieces and joins everything by (part, material)."""
        groups = {}
        for obj, part, material, mirror, follow in self.pieces:
            me = obj.data
            data = _arrays(me)
            if material not in TEXTURED:
                data["uv"][:] = 0
            groups.setdefault((part, material), []).append(data)
            if mirror:
                groups[(part, material)].append(_mirrored(data))
            bpy.data.objects.remove(obj)
            bpy.data.meshes.remove(me)
        self.pieces = []
        return {k: _merge(v) for k, v in groups.items()}


# The materials whose UVs the app uses (the same list is in pack.mjs).
TEXTURED = {"shell", "sidewall", "belt", "screen", "repeater", "label", "decal", "dash"}


def _arrays(me):
    """Corner-indexed arrays of a mesh: positions, normals, uv, triangles."""
    me.calc_loop_triangles()
    nl, nv, nt = len(me.loops), len(me.vertices), len(me.loop_triangles)
    co = np.empty(nv * 3, np.float32)
    me.vertices.foreach_get("co", co)
    vi = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", vi)
    nrm = np.empty(nl * 3, np.float32)
    me.corner_normals.foreach_get("vector", nrm)
    tri = np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get("loops", tri)
    uv = np.zeros((nl, 2), np.float32)
    if me.uv_layers.active:
        flat = np.empty(nl * 2, np.float32)
        me.uv_layers.active.data.foreach_get("uv", flat)
        uv = flat.reshape(-1, 2)
    p = co.reshape(-1, 3)[vi]
    n = nrm.reshape(-1, 3)
    # Blender (x, -z, y) back to the app's frame.
    P = np.stack([p[:, 0], p[:, 2], -p[:, 1]], -1)
    N = np.stack([n[:, 0], n[:, 2], -n[:, 1]], -1)
    return {"p": P, "n": N, "uv": uv.copy(), "i": tri.reshape(-1, 3)}


def _mirrored(d):
    flip = np.array([1, 1, -1], np.float32)
    uv = d["uv"].copy()
    # Livery layout: the right side is (1 - t, v / 2), the left (t, 0.5 + v / 2).
    uv[:, 0] = 1 - uv[:, 0]
    uv[:, 1] = uv[:, 1] + 0.5
    return {"p": d["p"] * flip, "n": d["n"] * flip, "uv": uv, "i": d["i"][:, ::-1]}


def _merge(items):
    out = {k: np.concatenate([d[k] for d in items]) for k in ("p", "n", "uv")}
    base = 0
    idx = []
    for d in items:
        idx.append(d["i"] + base)
        base += len(d["p"])
    i = np.concatenate(idx)
    # Weld corners that agree in position, normal and uv.
    key = np.concatenate([np.round(out["p"] * 20000), np.round(out["n"] * 60), np.round(out["uv"] * 8192)], 1).astype(np.int32)
    _, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.reshape(-1)
    out = {k: v[first] for k, v in out.items()}
    i = inverse[i]
    good = (i[:, 0] != i[:, 1]) & (i[:, 1] != i[:, 2]) & (i[:, 0] != i[:, 2])
    out["i"] = i[good]
    return out


# --- the car body ------------------------------------------------------------
class View:
    """A plane to draw on. native "side", "top", "front", "rear", or a frame:
    origin (s, y, z), the direction looked along and which way is up."""

    def __init__(self, body, name=None, origin=None, look=None, up=(0, 1, 0)):
        self.body = body
        self.name = name
        if name is None:
            self.o = Vector(body.p(*origin))
            self.d = Vector((-look[0], -look[2], look[1])).normalized()
            v = Vector((-up[0], -up[2], up[1]))
            self.v = (v - self.d * v.dot(self.d)).normalized()
            self.u = self.v.cross(self.d).normalized()
            # u runs outboard, or rearward when that is ambiguous.
            ref = Vector((0, -1, 0)) if abs(self.u.y) > 0.35 else Vector((-1, 0, 0))
            if self.u.dot(ref) < 0:
                self.u = -self.u

    def point(self, u, v, depth):
        b = self.body
        if self.name == "side":
            return b.p(u, v, depth)
        if self.name == "top":
            return b.p(u, depth, v)
        if self.name in ("front", "rear"):
            return b.p(depth, v, u)
        return self.o + self.u * u + self.v * v + self.d * depth

    def coords(self, co):
        """(u, v) of a Blender point in this view."""
        s, y, z = self.body.L / 2 - co.x, co.z, -co.y
        if self.name:
            return {"side": (s, y), "top": (s, z)}.get(self.name, (z, y))
        q = co - self.o
        return q.dot(self.u), q.dot(self.v)

    @property
    def look(self):
        return {"side": Vector((0, 1, 0)), "top": Vector((0, 0, -1)), "front": Vector((-1, 0, 0)), "rear": Vector((1, 0, 0))}.get(self.name) or self.d

    def span(self):
        b = self.body
        return {"side": (0.25, 1.3), "top": (0.3, 1.6), "front": (-0.2, b.L * 0.3), "rear": (b.L * 0.75, b.L + 0.2)}.get(self.name, (-0.25, 0.25))


class Body:
    """The shell of a car and everything cut from it."""

    last = None  # the body most recently built, for the insides to fit

    def __init__(self, spec, detail=1.0):
        Body.last = self
        self.exhausts = []
        self.spec = spec
        self.L = spec["L"]
        self.kit = Kit(spec["id"], x0=self.L / 2, detail=detail)
        self.surface = Surface(spec)
        P, UV = self.surface.grid(spec.get("ds", 0.022), spec.get("ds", 0.022))
        nc, nr = P.shape[:2]
        bm = bmesh.new()
        layer = bm.loops.layers.uv.new("UVMap")
        grid = {}
        for i in range(nc):
            for j in range(nr):
                grid[i, j] = bm.verts.new(self.p(*P[i, j]))
        for i in range(nc - 1):
            for j in range(nr - 1):
                keys = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                f = bm.faces.new([grid[k] for k in keys])
                for loop, k in zip(f.loops, keys):
                    t, v = UV[k]
                    loop[layer].uv = (1 - t, v * 0.5)
        # Columns that run into the centreline at the nose and tail collapse there.
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=2e-5)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
        bm.normal_update()
        # Outward: the face nearest the flank should look to the right (-y).
        flank = max(bm.faces, key=lambda f: -f.calc_center_median().y)
        if flank.normal.y > 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
            bm.normal_update()
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.normal_update()
        bm.verts.ensure_lookup_table()
        # (part, material) -> mesh: the painted shell and every area given another
        # material. All of them are cut together.
        self.skins = {}
        self.shell = bpy.data.meshes.new("shell")
        bm.to_mesh(self.shell)
        self.hem = np.array([self.p(*q) for q in P[:, 0]])
        self._reduce(spec.get("tris", 9000) * detail / len(bm.faces))
        # The fine surface keeps normals and livery positions for all that is cut from it.
        self.base_co = [v.co.copy() for v in bm.verts]
        self.base_no = [v.normal.copy() for v in bm.verts]
        self.base_tri = [tuple(v.index for v in f.verts) for f in bm.faces]
        self.base_v = [0.0] * len(bm.verts)
        for f in bm.faces:
            for loop in f.loops:
                self.base_v[loop.vert.index] = loop[layer].uv[1]
        self.tree = BVHTree.FromPolygons(self.base_co, self.base_tri)
        bm.free()
        self.views = {n: View(self, n) for n in ("side", "top", "front", "rear")}

    def _reduce(self, ratio):
        """Thins the shell where it is flat; its shading comes from the fine surface."""
        if ratio >= 1:
            return
        obj = _object(self.shell, "s")
        m = obj.modifiers.new("d", "DECIMATE")
        m.ratio = ratio
        out = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(obj)
        bpy.data.meshes.remove(self.shell)
        for v in out.vertices:
            if abs(v.co.y) < 3e-4:
                v.co.y = 0
        self.shell = out

    @property
    def shell(self):
        return self.skins["body", "shell"]

    @shell.setter
    def shell(self, mesh):
        self.skins["body", "shell"] = mesh

    def _skin(self, bm, material, part, follow=True):
        """Adds a patch that can be cut again later. follow = shaded like the body."""
        key = (part or self.kit.default_part, material) if follow else (part or self.kit.default_part, material, "own")
        if key not in self.skins:
            self.skins[key] = bpy.data.meshes.new(material)
        old = self.skins[key]
        bm.from_mesh(old)
        old.clear_geometry()
        bm.to_mesh(old)
        bm.free()

    # --- frames ---------------------------------------------------------------
    def p(self, s, y, z):
        return Vector((self.L / 2 - s, -z, y))

    def xyz(self, s, y, z):
        """Car station to the app frame, for Kit solids."""
        return (self.L / 2 - s, y, z)

    def frame(self, origin, look, up=(0, 1, 0)):
        return View(self, None, origin, look, up)

    def _view(self, v):
        return self.views[v] if isinstance(v, str) else v

    def hit(self, view, u, v, start=None):
        """The point (s, y, z) and normal of the shell seen at (u, v)."""
        view = self._view(view)
        far = {"side": 3, "top": 3, "front": -2, "rear": self.L + 2}.get(view.name, -1 if start is None else start)
        o = view.point(u, v, far)
        loc, no, *_ = self.tree.ray_cast(o, view.look)
        if loc is None:
            return None
        return (self.L / 2 - loc.x, loc.z, -loc.y), (-no.x, no.z, -no.y)

    def top(self, s, z=0.0):
        """Height of the body at a station, the same on either side."""
        h = self.hit("top", s, max(0.004, abs(z)))
        return h[0][1] if h else 0.0

    def side(self, s, y):
        """Half width of the body at a station and height."""
        h = self.hit("side", s, y)
        return h[0][2] if h else 0.0

    def level(self, y, z, s0=0.0, s1=1.2):
        """The station where the nose reaches height y at half width z."""
        for i in range(30):
            m = (s0 + s1) / 2
            s0, s1 = (m, s1) if self.top(m, z) < y else (s0, m)
        return (s0 + s1) / 2

    # --- cutting ---------------------------------------------------------------
    def _prism(self, view, poly, span):
        a, b = span or view.span()
        p = sh.ccw(poly)
        bm = bmesh.new()
        lo = [bm.verts.new(view.point(u, v, a)) for u, v in p]
        hi = [bm.verts.new(view.point(u, v, b)) for u, v in p]
        n = len(p)
        for i in range(n):
            bm.faces.new([lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]])
        caps = [bm.faces.new(lo[::-1]), bm.faces.new(hi)]
        bm.normal_update()  # new faces have no normal, and concave ones need it
        bmesh.ops.triangulate(bm, faces=caps)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new("prism")
        bm.to_mesh(me)
        bm.free()
        return me

    def _test(self, view, poly, span):
        lo, hi = span or view.span()
        o, d = view.point(0, 0, 0), view.look
        sign = 1 if (view.point(0, 0, 1) - o).dot(d) > 0 else -1

        def inside(c):
            if not lo - 1e-5 <= (c - o).dot(d) * sign <= hi + 1e-5:
                return False
            return _contains(poly, *view.coords(c))

        return inside

    def _split(self, mesh, view, poly, span):
        poly = [(float(u), float(v)) for u, v in poly]
        return _knife(mesh, self._prism(view, poly, span), self._test(view, poly, span))

    def cut(self, view, poly, span=None, keep=False):
        """Removes what the outline covers and returns it as a bmesh."""
        view = self._view(view)
        test = self._test(view, poly, span)
        us, vs = [q[0] for q in poly], [q[1] for q in poly]
        box = (min(us) - 0.01, max(us) + 0.01, min(vs) - 0.01, max(vs) + 0.01)
        lo, hi = span or view.span()
        out = bmesh.new()
        for key, mesh in list(self.skins.items()):
            if not len(mesh.polygons) or not self._near(mesh, view, box):
                continue
            patch, rest = self._split(mesh, view, poly, span)
            if not keep and patch.faces:
                mesh.clear_geometry()
                rest.to_mesh(mesh)
            rest.free()
            tmp = bpy.data.meshes.new("t")
            patch.to_mesh(tmp)
            patch.free()
            out.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
        if len(self.skins) > 1:
            bmesh.ops.remove_doubles(out, verts=out.verts[:], dist=1e-5)
        out.normal_update()
        if not out.faces:
            print(f"WARNING {self.spec['id']}: cut hits nothing near {tuple(round(float(c), 3) for c in poly[0])}")
        return out

    @staticmethod
    def _near(mesh, view, box):
        for v in mesh.vertices:
            a, b = view.coords(v.co)
            if box[0] <= a <= box[1] and box[2] <= b <= box[3]:
                return True
        # A large face may span the outline without a vertex inside it.
        return any(box[0] <= max(q) and min(q) <= box[1] for q in [[view.coords(mesh.vertices[i].co)[0] for i in p.vertices] for p in mesh.polygons if p.area > 1e-3])

    def patch(self, view, poly, span=None):
        """A copy of the untouched surface inside an outline."""
        view = self._view(view)
        if not hasattr(self, "whole"):
            self.whole = bpy.data.meshes.new("whole")
            bm = bmesh.new()
            vs = [bm.verts.new(c) for c in self.base_co]
            for t in {frozenset(t): t for t in self.base_tri}.values():
                bm.faces.new([vs[i] for i in t])
            bm.to_mesh(self.whole)
            bm.free()
        inside, rest = self._split(self.whole, view, poly, span)
        rest.free()
        return inside

    def thicken(self, bm, offset):
        """Closes a patch into a thin solid, the second skin moved by offset."""
        rim = [(e.verts[0], e.verts[1]) for e in bm.edges if len(e.link_faces) == 1]
        faces = [list(f.verts) for f in bm.faces]
        low = {v: bm.verts.new(v.co + offset) for v in list(bm.verts)}
        for f in faces:
            bm.faces.new([low[v] for v in reversed(f)])
        for a, c in rim:
            bm.faces.new([a, c, low[c], low[a]])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return bm

    def trim_mesh(self, bm, view, poly, span=None, op="INTERSECT"):
        """The part of a patch inside (or outside) an outline."""
        me = bpy.data.meshes.new("t")
        bm.to_mesh(me)
        bm.free()
        inside, rest = self._split(me, self._view(view), poly, span or (-9, 9))
        bpy.data.meshes.remove(me)
        keep, drop = (inside, rest) if op == "INTERSECT" else (rest, inside)
        drop.free()
        return keep

    def _rim(self, patch):
        """Boundary edges of a patch, without the ones on the centreline or along
        the bottom edge of the body."""
        out = []
        for e in patch.edges:
            if len(e.link_faces) != 1 or all(abs(v.co.y) < 1e-4 for v in e.verts):
                continue
            m = np.array((e.verts[0].co + e.verts[1].co) / 2)
            a, d = self.hem[:-1], np.diff(self.hem, axis=0)
            t = np.clip(((m - a) * d).sum(1) / np.maximum(1e-12, (d * d).sum(1)), 0, 1)
            if np.linalg.norm(a + d * t[:, None] - m, axis=1).min() < 1.5e-3:
                continue
            out.append(e)
        return out

    def _walls(self, patch, steps, out=False):
        """Rings hung from the patch boundary. steps = [(depth, shrink)]: depth is a
        vector or a function of the vertex position, shrink moves each ring toward
        the inside of the opening. The walls face into the opening, or with out=True
        away from the patch, as the edges of a panel do: the painted ones show dark
        from behind."""
        rim = self._rim(patch)
        on_rim = set(rim)
        verts = {v for e in rim for v in e.verts}
        inward = {}
        for v in verts:
            acc = Vector()
            for e in v.link_edges:
                if e not in on_rim:
                    continue
                f = e.link_faces[0]
                t = (e.verts[1].co - e.verts[0].co).normalized()
                side = f.normal.cross(t)
                c = f.calc_center_median() - e.verts[0].co
                if side.dot(c) < 0:
                    side = -side
                acc += side
            if abs(v.co.y) < 1e-4:
                acc.y = 0
            inward[v] = acc.normalized() if acc.length > 1e-9 else acc
        # Every edge the way its own face runs round it, so the walls all agree.
        ends = []
        for e in rim:
            loop = next(q for q in e.link_faces[0].loops if q.edge == e)
            a, b = loop.vert, loop.link_loop_next.vert
            ends.append((b, a) if out else (a, b))
        bm = bmesh.new()
        prev = {v: bm.verts.new(v.co) for v in verts}
        for depth, shrink in steps:
            cur = {v: bm.verts.new(v.co + (depth(v.co) if callable(depth) else depth) + inward[v] * shrink) for v in verts}
            for a, b in ends:
                bm.faces.new([prev[a], prev[b], cur[b], cur[a]])
            prev = cur
        return bm

    def opening(self, view, poly, depth=0.06, floor="dark", wall="shell", lip=0.005, span=None, part=None, taper=0.0, back=None, lens=None):
        """A real hole with a rolled edge, walls and (optionally) a floor behind it.
        depth may be a function of (u, v): NACA ducts, ramps. floor is a material,
        None, or [(material, outline or None)] for a floor of several materials.
        lens is the material of a cover flush with the body."""
        view = self._view(view)
        patch = self.cut(view, poly, span)
        if not patch.faces:
            patch.free()
            return
        d = view.look
        far = (lambda co: d * max(lip, depth(*view.coords(co)))) if callable(depth) else d * depth
        inner = "trim" if wall == "shell" else wall
        if lip:
            self.kit.add(self._walls(patch, [(d * lip * 0.35, lip * 0.75), (d * lip, lip)]), wall, part, mirror=True, angle=60)
            walls = self._walls(patch, [(d * lip, lip), (far, lip + taper)])
            # Drop the first strip: it only led down to the lip.
            n = len(self._rim(patch))
            walls.faces.ensure_lookup_table()
            bmesh.ops.delete(walls, geom=walls.faces[:n], context="FACES")
        else:
            walls = self._walls(patch, [(far, taper)])
        self.kit.add(walls, inner, part, mirror=True, angle=40)
        if lens:
            cover = patch.copy()
            for v in cover.verts:
                v.co += d * 0.0015
            self._uv_box(cover, view)
            self.kit.add(cover, lens, part, mirror=True, follow=True)
        if floor:
            if back is not None:
                far = d * back
            for v in patch.verts:
                v.co += far(v.co) if callable(far) else far
            self._uv_box(patch, view)
            todo = [(floor, None)] if isinstance(floor, str) else floor
            for i, (name, outline) in enumerate(todo):
                last = i == len(todo) - 1
                piece = patch if last else self.trim_mesh(patch.copy(), view, outline, span or (-9, 9))
                if not last:
                    patch = self.trim_mesh(patch, view, outline, span or (-9, 9), "DIFFERENCE")
                self.kit.add(piece, name, part, mirror=True, angle=30)
        else:
            patch.free()

    def _uv_box(self, bm, view, scale=10.0):
        """UVs in view metres (scaled), for grilles and carbon weave."""
        layer = bm.loops.layers.uv.verify()
        o = view.point(0, 0, 0)
        eu = view.point(1, 0, 0) - o
        ev = view.point(0, 1, 0) - o
        for f in bm.faces:
            for l in f.loops:
                q = l.vert.co - o
                l[layer].uv = (q.dot(eu) * scale, q.dot(ev) * scale)

    def panel(self, view, poly, gap=0.005, depth=0.012, material=None, lift=0.0, span=None, part=None, fasteners=0):
        """A separate panel with a shut line all round it. material None keeps the livery."""
        view = self._view(view)
        patch = self.cut(view, poly, span)
        if not patch.faces:
            patch.free()
            return
        d = view.look
        gully = self._walls(patch, [(d * depth, 0.0)])
        self.kit.add(gully, "dark", part, mirror=True)
        inner = self.trim_mesh(patch.copy(), view, sh.inset(poly, gap), span)
        edge = self._walls(inner, [(d * 0.002, -0.001), (d * depth, -0.001)], out=True)
        self.kit.add(edge, "shell" if material is None else material, part, mirror=True, angle=60)
        base = patch.copy()
        for v in base.verts:
            v.co += d * depth
        self.kit.add(base, "dark", part, mirror=True)
        patch.free()
        if lift:
            for v in inner.verts:
                v.co -= d * lift
        if material is None:
            self._join(inner)
        else:
            self._uv_box(inner, view)
            self._skin(inner, material, part)
        if fasteners:
            self.fasteners(view, sh.inset(poly, 0.022), fasteners)

    def _join(self, bm):
        self._skin(bm, "shell", "body")

    def seam(self, view, line, width=0.005, depth=0.01, span=None, closed=False):
        """A shut line along a polyline."""
        self.opening(view, sh.stroke(line, width, closed), depth=depth, floor="dark", wall="dark", lip=0, span=span)

    def recolour(self, view, poly, material, span=None, part=None):
        """Gives the area inside the outline another material, flush with the shell."""
        view = self._view(view)
        patch = self.cut(view, poly, span)
        self._uv_box(patch, view)
        self._skin(patch, material, part)

    def glass(self, view, poly, span=None, frit=0.03, pane=None, seal=True, material="glass", sink=0.003, part="body"):
        """A window: pane, black border and the rubber round it. pane is the outline
        of the clear area when it is not simply the window less its border."""
        view = self._view(view)
        patch = self.cut(view, poly, span)
        if not patch.faces:
            patch.free()
            return
        d = view.look
        if seal:
            self.kit.add(self._walls(patch, [(-d * 0.0015, 0.004), (d * sink, 0.009)]), "trim", part, mirror=True, angle=60)
        for v in patch.verts:
            v.co += d * sink
        if frit or pane:
            inner = pane or sh.inset(poly, frit)
            border = self.trim_mesh(patch.copy(), view, inner, span, "DIFFERENCE")
            self._skin(border, "frit", part)
            patch = self.trim_mesh(patch, view, inner, span)
        self.kit.add(patch, material, part, mirror=True, follow=True)

    def emboss(self, view, poly, amount, bevel=0.02, span=None, material=None, part=None):
        """Raises (positive) or sinks (negative) an area by `amount`, over `bevel`."""
        view = self._view(view)
        patch = self.cut(view, poly, span)
        if not patch.faces:
            patch.free()
            return
        d = view.look
        inner_poly = sh.inset(poly, bevel)
        ring = self.trim_mesh(patch.copy(), view, inner_poly, span, "DIFFERENCE")
        inner = self.trim_mesh(patch, view, inner_poly, span)
        inside = BVHTree.FromBMesh(inner)
        move = -d * amount
        for v in ring.verts:
            hit = inside.find_nearest(v.co, 0.002)
            if hit[0] is not None:
                v.co += move
        for v in inner.verts:
            v.co += move
        if material is None:
            self._join(inner)
            self._skin(ring, "shell", "body", follow=False)
        else:
            self._uv_box(inner, view)
            self._skin(inner, material, part)
            self._skin(ring, material, part, follow=False)

    def paint(self, bm, part=None, angle=35):
        """Livery-painted geometry whose normals are its own."""
        return self.kit.add(bm, "shell", part or "body", mirror=True, angle=angle)

    def decal(self, view, poly, material, lift=0.0015, span=None, part=None, box=None, both=True):
        """A film on the surface. box = (u0, v0, u1, v1) sets its picture frame."""
        view = self._view(view)
        patch = self.cut(view, poly, span, keep=True)
        us, vs = [p[0] for p in poly], [p[1] for p in poly]
        u0, v0, u1, v1 = box or (min(us), min(vs), max(us), max(vs))
        layer = patch.loops.layers.uv.verify()
        o = view.point(0, 0, 0)
        eu, ev = view.point(1, 0, 0) - o, view.point(0, 1, 0) - o
        patch.normal_update()
        for v in patch.verts:
            v.co += v.normal * lift
        for f in patch.faces:
            for l in f.loops:
                q = l.vert.co - o
                l[layer].uv = ((q.dot(eu) - u0) / (u1 - u0), (q.dot(ev) - v0) / (v1 - v0))
        return self.kit.add(patch, material, part, mirror=both, follow=True)

    def fasteners(self, view, poly, count, r=0.006):
        for u, v in sh.along(poly + [poly[0]], count + 1)[:-1]:
            h = self.hit(view, u, v)
            if h and h[0][2] > 0.015:
                (s, y, z), (ns, ny, nz) = h
                n = np.array([-ns, ny, nz])
                p = np.array(self.xyz(s, y, z))
                self.kit.lathe([(0, 0), (0, r), (r * 0.25, r * 0.85), (r * 0.3, 0)], tuple(p), tuple(n), "steel", n=10, mirror=True)

    def arch(self, s, y, r, lip=0.03, poly=None, wall="shell", z0=0.45, liner=0.6, front=None, rear=None, roof=True):
        """A wheel opening with a returned edge and a liner behind it. poly replaces
        the plain arch: a list of (s, y) running over the wheel, front to rear.
        roof False leaves the liner open above, for wings with a hole over the tyre."""
        top = poly or sh.arc(s, y, r, 180, 0, 40)
        f, b = front if front is not None else top[0][0], rear if rear is not None else top[-1][0]
        shape = [(f, -0.05)] + list(top) + [(b, -0.05)]
        patch = self.cut("side", shape, (z0, 1.4))
        d = Vector((0, 1, 0))
        # A flange standing in from the edge, square to the flank.
        flat = lambda k: (lambda co: d * k)
        self.kit.add(self._walls(patch, [(flat(0.003), 0.003), (flat(lip), 0.004)]), wall, "body", mirror=True, angle=60)
        patch.free()
        # Liner: a dark tunnel round the tyre, closed on the inboard side.
        k = 1.05
        pts = [(s + (u - s) * k, y + (v - y) * k) for u, v in [(f, 0.07)] + list(top) + [(b, 0.07)]]
        outer = float(self.surface.o.z.max()) - lip - 0.05
        # Never through the top of the wing, where there is any above.
        def under(u, v, z):
            top = self.top(u, z)
            return max(0.07, min(v, top - 0.015) if top > 0.1 else v)
        low = [q for q in pts if q[1] < y + r * 0.35]
        runs = [pts] if roof else [[q for q in low if q[0] < s], [q for q in low if q[0] > s]]
        for run in runs:
            self.kit.loft([[self.xyz(u, under(u, v, z), z) for u, v in run] for z in (outer, (outer + liner) / 2, liner)], "dark", caps=False, closed_ring=False, part="body", mirror=True)
        bm = bmesh.new()
        f = bm.faces.new([bm.verts.new(self.p(u, under(u, v, liner), liner)) for u, v in pts])
        bm.normal_update()  # new faces have no normal, and concave ones need it
        bmesh.ops.triangulate(bm, faces=[f])
        self.kit.add(bm, "dark", "body", mirror=True)

    def finish(self):
        """Shell normals come from the uncut surface, so cuts leave no trace."""
        for (part, material, *own), mesh in self.skins.items():
            if not len(mesh.polygons):
                continue
            mesh.materials.clear()
            mesh.polygons.foreach_set("material_index", np.zeros(len(mesh.polygons), np.int32))
            if own:
                mesh.set_sharp_from_angle(angle=math.radians(50))
            self.kit.pieces.append([_object(mesh, material), part, material, True, not own])
        for obj, part, material, mirror, follow in self.kit.pieces:
            if follow or material == "shell":
                self._borrow(obj.data, follow, material == "shell")
        return self.kit.finish()

    def _borrow(self, me, normals, livery):
        """Normals and livery coordinates of the fine surface, at the nearest point."""
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        found, vs = [], []
        for v in me.vertices:
            loc, no, i, dist = self.tree.find_nearest(v.co)
            a, b, c = self.base_tri[i]
            pa, pb, pc = self.base_co[a], self.base_co[b], self.base_co[c]
            v0, v1, v2 = pb - pa, pc - pa, loc - pa
            d00, d01, d11, d20, d21 = v0.dot(v0), v0.dot(v1), v1.dot(v1), v2.dot(v0), v2.dot(v1)
            den = d00 * d11 - d01 * d01
            if abs(den) < 1e-14:
                k1 = k2 = 0.0
            else:
                k1, k2 = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
            k0 = 1 - k1 - k2
            n = self.base_no[a] * k0 + self.base_no[b] * k1 + self.base_no[c] * k2
            found.append(n.normalized() if n.length > 1e-9 else no)
            vs.append(self.base_v[a] * k0 + self.base_v[b] * k1 + self.base_v[c] * k2)
        if livery:
            layer = me.uv_layers.active or me.uv_layers.new(name="UVMap")
            vi = np.empty(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", vi)
            u = np.array([0.5 + v.co.x / self.L for v in me.vertices])
            layer.data.foreach_set("uv", np.stack([np.clip(u, 0, 1), np.array(vs)], -1)[vi].astype(np.float32).ravel())
        if normals:
            me.normals_split_custom_set_from_vertices(found)
