"""The trees of the circuit, gathered into one Blender library.

Pines and firs are Poly Haven's (CC0). The broadleaved trees are grown here,
branch by branch towards points scattered through a lobed crown, and carry leaf
clusters from Poly Haven's tree_small_02 (CC0).

  Blender -b --factory-startup -P tools/scenery/trees.py -- <poly haven folder> <trees.blend>
"""
import math
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

SOURCE, OUT = sys.argv[sys.argv.index("--") + 1 :][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
COL = bpy.context.scene.collection


def take(asset, names):
    """Objects from a downloaded file. Nothing in it is run."""
    with bpy.data.libraries.load(f"{SOURCE}/{asset}/{asset}.blend", link=False) as (there, here):
        here.objects = [n for n in names if n in there.objects]
    for o in here.objects:
        o.location = (0, 0, 0)
        o.modifiers.clear()
    return here.objects


def crown(rng, height, width, base):
    """Points for the branches to reach: more of them near the surface."""
    lobes = [(Vector((0, 0, base + (height - base) * 0.55)), width * 0.40, (height - base) * 0.47)]
    count = rng.integers(6, 9)
    for k in range(count):
        a = 2 * math.pi * (k + rng.uniform(-0.3, 0.3)) / count
        z = rng.uniform(0.22, 0.72)
        r = width * 0.27 * math.sin(math.pi * min(1, 0.25 + z * 0.9))
        lobes.append((Vector((math.cos(a) * r, math.sin(a) * r, base + (height - base) * z)),
                      width * rng.uniform(0.20, 0.27), (height - base) * rng.uniform(0.18, 0.27)))
    points = []
    while len(points) < 2300:
        centre, wide, tall = lobes[rng.integers(len(lobes))]
        d = Vector(rng.normal(size=3)).normalized() * rng.uniform(0.35, 1) ** 0.4
        p = centre + Vector((d.x * wide, d.y * wide, d.z * tall))
        if p.z > base * 0.85:
            points.append(p)
    return points


def grow(rng, height, width, base):
    step, reach, kill = 0.34, 3.6, 0.62
    nodes, parent = [Vector((0, 0, 0))], [-1]
    lean = Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 1))
    while nodes[-1].z < base * 1.05:
        nodes.append(nodes[-1] + (lean + Vector(rng.normal(size=3)) * 0.05).normalized() * step)
        parent.append(len(nodes) - 2)
    targets = crown(rng, height, width, base)
    alive = np.ones(len(targets), bool)
    for _ in range(140):
        tree = KDTree(len(nodes))
        for i, p in enumerate(nodes):
            tree.insert(p, i)
        tree.balance()
        pull = {}
        for t in np.flatnonzero(alive):
            _, i, d = tree.find(targets[t])
            if d < kill:
                alive[t] = False
            elif d < reach or len(nodes) < 60:
                pull.setdefault(i, Vector()).__iadd__((targets[t] - nodes[i]).normalized())
        if not pull:
            break
        for i, way in pull.items():
            way = way.normalized() + Vector(rng.normal(size=3)) * 0.16 + Vector((0, 0, 0.06))
            nodes.append(nodes[i] + way.normalized() * step)
            parent.append(i)
    return nodes, parent


def radii(parent, thick):
    children = [[] for _ in parent]
    for i, p in enumerate(parent):
        if p >= 0:
            children[p].append(i)
    r = np.zeros(len(parent))
    for i in range(len(parent) - 1, -1, -1):
        r[i] = (sum(r[c] ** 2.25 for c in children[i])) ** (1 / 2.25) if children[i] else 0.011
    return np.maximum(r * thick / r[0], 0.008), children


def wood(nodes, parent, r, name, material):
    """A tapering tube along every branch."""
    verts, faces, uvs = [], [], []
    for i, p in enumerate(parent):
        if p < 0 or r[i] < 0.0085 and i % 2:
            continue
        a, b = nodes[p], nodes[i]
        way = (b - a).normalized()
        side = way.orthogonal().normalized()
        other = way.cross(side)
        sides = 12 if r[i] > 0.12 else 7 if r[i] > 0.04 else 4
        flare = 1 + 0.9 * math.exp(-a.z * 2.2)
        start = len(verts)
        for end, (c, rad, k) in enumerate(((a, min(r[p], r[i] * 1.35), flare), (b + way * r[i] * 0.35, r[i], 1 + 0.9 * math.exp(-b.z * 2.2)))):
            for s in range(sides):
                t = 2 * math.pi * s / sides
                verts.append(c + (side * math.cos(t) + other * math.sin(t)) * rad * k)
        for s in range(sides):
            n = (s + 1) % sides
            faces.append((start + s, start + n, start + sides + n, start + sides + s))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.materials.append(material)
    return me


def clothe(rng, nodes, parent, children, r, leaves, spacing):
    """Leaf clusters along the thin wood, turned to the light."""
    place = []
    middle = Vector((0, 0, sum(p.z for p in nodes) / len(nodes)))
    for i, p in enumerate(nodes):
        if r[i] > 0.05 or parent[i] < 0:
            continue
        for _ in range(3 if not children[i] else spacing):
            out = (p - middle).normalized() * 0.8 + Vector((0, 0, 0.7)) + Vector(rng.normal(size=3)) * 0.55
            turn = out.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z")
            at = p + Vector(rng.normal(size=3)) * 0.16
            place.append((rng.integers(len(leaves)), Matrix.Translation(at) @ turn @ Matrix.Scale(rng.uniform(2.3, 3.7), 4)))
    return place


def joined(name, parts):
    """One mesh from several, each with its matrix."""
    verts, loops, starts, mats, uvs = [], [], [], [], []
    slots, offset, corner = [], 0, 0
    for me, m in parts:
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        m = np.array(m, np.float32)
        verts.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3])
        li = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", li)
        loops.append(li + offset)
        ls = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_start", ls)
        starts.append(ls + corner)
        mi = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mi)
        lookup = []
        for x in me.materials:
            if x not in slots:
                slots.append(x)
            lookup.append(slots.index(x))
        mats.append(np.array(lookup)[mi])
        uv = np.zeros(len(me.loops) * 2, np.float32)
        if me.uv_layers:
            me.uv_layers[0].data.foreach_get("uv", uv)
        uvs.append(uv)
        offset += n
        corner += len(me.loops)
    me = bpy.data.meshes.new(name)
    v, l, s = np.concatenate(verts), np.concatenate(loops), np.concatenate(starts)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(len(l))
    me.loops.foreach_set("vertex_index", l)
    me.polygons.add(len(s))
    me.polygons.foreach_set("loop_start", s)
    me.polygons.foreach_set("material_index", np.concatenate(mats))
    me.polygons.foreach_set("use_smooth", np.ones(len(s), bool))
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate(uvs))
    for x in slots:
        me.materials.append(x)
    me.update(calc_edges=True)
    return me


def bark(like):
    """The trunk's own photographed bark, laid on by position so it needs no seams."""
    m = like.copy()
    m.name = "broad_bark"
    t = m.node_tree
    at = t.nodes.new("ShaderNodeTexCoord")
    size = t.nodes.new("ShaderNodeMapping")
    size.inputs["Scale"].default_value = (0.55, 0.55, 0.28)
    t.links.new(at.outputs["Object"], size.inputs["Vector"])
    for n in t.nodes:
        if n.type == "TEX_IMAGE":
            n.projection = "BOX"
            n.projection_blend = 0.3
            t.links.new(size.outputs["Vector"], n.inputs["Vector"])
    return m


def tinted(material, colour):
    """The same material with its picture multiplied by a colour."""
    t = material.node_tree
    for n in t.nodes:
        if n.type == "BSDF_PRINCIPLED" and n.inputs["Base Color"].links:
            link = n.inputs["Base Color"].links[0]
            source = link.from_socket
            many = t.nodes.new("ShaderNodeVectorMath")
            many.operation = "MULTIPLY"
            many.inputs[1].default_value = colour
            t.links.new(source, many.inputs[0])
            t.links.new(many.outputs[0], n.inputs["Base Color"])


leaf = take("tree_small_02", [f"tree_small_02_leaves_{k}_LOD1" for k in "abc"])
trunk = take("tree_small_02", ["tree_small_02_trunk"])[0]
skin = bark(trunk.data.materials[0])
shapes = [("broad_a", 5, 15.0, 11.5, 2.4, 0.23), ("broad_b", 12, 18.0, 10.0, 3.2, 0.24), ("broad_c", 31, 10.5, 8.6, 1.6, 0.15),
          ("bush_a", 7, 3.4, 3.8, 0.25, 0.05), ("bush_b", 19, 2.4, 3.4, 0.2, 0.04)]
for name, seed, height, width, base, thick in shapes:
    rng = np.random.default_rng(seed)
    nodes, parent = grow(rng, height, width, base)
    r, children = radii(parent, thick)
    place = clothe(rng, nodes, parent, children, r, leaf, 1)
    me = joined(name, [(wood(nodes, parent, r, name + "_wood", skin), Matrix.Identity(4))] + [(leaf[k].data, m) for k, m in place])
    o = bpy.data.objects.new(name, me)
    COL.objects.link(o)
    print(name, len(nodes), "nodes", len(place), "clusters", len(me.polygons), "faces", [round(d, 1) for d in o.dimensions])
wanted = {
    "pine_tree_01": {f"pine_tree_01_{k}_LOD2": f"pine_{k}" for k in "abc"},
    "fir_tree_01": {"fir_tree_01_a_LOD1": "fir_a", "fir_tree_01_c_LOD1": "fir_b"},
}
for asset, names in wanted.items():
    for o in take(asset, list(names)):
        o.name = names[o.name]
        COL.objects.link(o)
        print(o.name, [m.name for m in o.data.materials])
        for m in o.data.materials:
            # The photographed pine is in its dry season; the race is in June.
            if "pine" in asset and not m.get("done") and any(w in m.name for w in ("twig", "leaves", "needle", "branch")):
                tinted(m, (0.62, 1.12, 0.45))
                m["done"] = True
for o in [*leaf, trunk]:
    bpy.data.objects.remove(o)
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
