"""The home page's picture of the circuit, rendered one light at a time.

Every light is its own image of the same frame, so the page can add them up
in any mix and move smoothly through 24 hours (src/components/HeroScene.tsx).
The place is a stand-in for the run down from the bridge to the Esses: right
in character, not measured. The sky is left clear; the page draws it.

  Blender -b -P tools/hero/scene.py -- <cars folder> <out folder>
      [--frame wide|tall] [--scale 0.25] [--samples 64] [--only dome,lamps]
      [--font file.ttf]
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1 :]
CARS, OUT = argv[0], argv[1]


def opt(name, default):
    return argv[argv.index("--" + name) + 1] if "--" + name in argv else default


FRAME = opt("frame", "wide")
SCALE = float(opt("scale", "1"))
SAMPLES = int(opt("samples", "256"))
ONLY = [x for x in opt("only", "").split(",") if x]
FONT = opt("font", "")
os.makedirs(OUT, exist_ok=True)
random.seed(24)
rng = np.random.default_rng(24)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
COL = scene.collection


# ---------------------------------------------------------------- the ground
ROAD = np.array(
    # y away from the camera, x of the middle, height
    [[-40, 9.5, -1.3], [-10, 6.6, -0.35], [0, 5.9, 0.0], [12, 5.6, 0.45], [28, 6.4, 1.2],
     [50, 8.4, 2.5], [80, 9.6, 4.6], [110, 7.0, 6.9], [140, 1.0, 8.9], [170, -7.5, 10.2],
     [210, -20, 11.0], [270, -40, 11.0], [340, -62, 10.4], [700, -160, 8.0]], float)
HALF = 6.0


def spline(xs, ys, x):
    """Monotone cubic through the keys."""
    h = np.diff(xs)
    d = np.diff(ys) / h
    m = np.concatenate([[d[0]], np.where(d[:-1] * d[1:] > 0, 2 * d[:-1] * d[1:] / (d[:-1] + d[1:] + 1e-9), 0), [d[-1]]])
    i = np.clip(np.searchsorted(xs, x) - 1, 0, len(h) - 1)
    t = (x - xs[i]) / h[i]
    return ((1 + 2 * t) * (1 - t) ** 2 * ys[i] + t * (1 - t) ** 2 * h[i] * m[i]
            + t * t * (3 - 2 * t) * ys[i + 1] + t * t * (t - 1) * h[i] * m[i + 1])


def road_x(y):
    return spline(ROAD[:, 0], ROAD[:, 1], np.asarray(y, float))


def road_z(y):
    return spline(ROAD[:, 0], ROAD[:, 2], np.asarray(y, float))


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lumps(x, y, scale, seed=0):
    r = np.random.default_rng(seed)
    out = np.zeros_like(x, float)
    for k in range(5):
        a, p, q = r.uniform(0, 6.28), r.uniform(0, 6.28), 2 ** (k * 0.6)
        out += np.sin((x * math.cos(a) + y * math.sin(a)) / scale * q + p) / q
    return out / 2.4


def ground(x, y):
    """Height of the land: level beside the road, banks further out."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = x - road_x(y)
    z = road_z(y)
    left = smooth(23, 44, -d) * 2.6 * smooth(20, 70, y) - smooth(40, 160, -d) * 5.5
    right = smooth(13, 40, d) * 4.4 * smooth(10, 60, y)
    rough = lumps(x, y, 9, 3) * 0.22 * smooth(9, 20, np.abs(d)) + lumps(x, y, 60, 5) * 0.9 * smooth(20, 70, np.abs(d))
    return z + left + right + rough - 0.03


def mesh(name, verts, faces, mat, uv=None, smooth_=True, colour=None):
    me = bpy.data.meshes.new(name)
    verts = np.asarray(verts, np.float32)
    faces = np.asarray(faces, np.int32)
    n = faces.shape[1]
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, n, dtype=np.int32))
    if uv is not None:
        layer = me.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", np.asarray(uv, np.float32)[faces.ravel()].ravel())
    if colour is not None:
        attr = me.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", np.asarray(colour, np.float32).ravel())
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.full(len(faces), smooth_))
    if mat:
        me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    COL.objects.link(o)
    return o


def grid(us, vs, fn, name, mat, **kw):
    u, v = np.meshgrid(us, vs, indexing="ij")
    p = fn(u, v)
    idx = np.arange(u.size).reshape(u.shape)
    f = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
    uv = np.stack([u.ravel(), v.ravel()], -1)
    return mesh(name, np.stack([c.ravel() for c in p], -1), f, mat, uv=uv, **kw)


# ---------------------------------------------------------------- materials
class Nodes:
    """Short hand for wiring a shader."""

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.t = self.mat.node_tree
        self.b = self.t.nodes["Principled BSDF"]

    def add(self, kind, inputs=None, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (inputs or {}).items():
            self.set(n, k, v)
        return n

    def set(self, n, k, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, n.inputs[k])
        elif isinstance(v, bpy.types.Node):
            self.t.links.new(v.outputs[0], n.inputs[k])
        else:
            n.inputs[k].default_value = v

    def pbr(self, **kw):
        for k, v in kw.items():
            self.set(self.b, k.replace("_", " "), v)
        return self.mat

    def ramp(self, fac, stops):
        n = self.add("ShaderNodeValToRGB", {"Fac": fac})
        e = n.color_ramp.elements
        while len(e) > 1:
            e.remove(e[0])
        e[0].position, e[0].color = stops[0][0], (*stops[0][1], 1)
        for p, c in stops[1:]:
            e.new(p).color = (*c, 1)
        return n

    def noise(self, vec, scale, detail=6, rough=0.55):
        return self.add("ShaderNodeTexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough})

    def math(self, op, a, b=0.0):
        n = self.add("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, bpy.types.Node):
                self.t.links.new(v.outputs[0], n.inputs[i])
            elif isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n

    def mix(self, fac, a, b):
        n = self.add("ShaderNodeMix", data_type="RGBA")
        for key, v in ((0, fac), (6, a), (7, b)):
            if isinstance(v, bpy.types.Node):
                out = v.outputs[2] if v.bl_idname == "ShaderNodeMix" else v.outputs[0]
                self.t.links.new(out, n.inputs[key])
            elif isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, n.inputs[key])
            else:
                n.inputs[key].default_value = v if key == 0 else (*v, 1)
        return n.outputs[2]


def flat(name, colour, rough=0.6, metal=0.0, emit=None, power=0.0, **kw):
    n = Nodes(name)
    n.pbr(Base_Color=(*colour, 1), Roughness=rough, Metallic=metal, **kw)
    if emit:
        n.pbr(Emission_Color=(*emit, 1), Emission_Strength=power)
    return n.mat


def asphalt():
    n = Nodes("asphalt")
    pos = n.add("ShaderNodeNewGeometry").outputs["Position"]
    uv = n.add("ShaderNodeUVMap", uv_map="UVMap").outputs[0]
    sep = n.add("ShaderNodeSeparateXYZ", {"Vector": uv})
    across = sep.outputs["X"]
    # Uneven patches, old seams and the darker line the cars take.
    big = n.noise(pos, 0.16, 5)
    streak = n.noise(n.add("ShaderNodeMapping", {"Vector": pos, "Scale": (2.6, 0.05, 1)}), 1.0, 5)
    base = n.ramp(big, [(0.3, (0.045, 0.046, 0.048)), (0.7, (0.075, 0.075, 0.076))])
    off = n.math("ABSOLUTE", n.math("SUBTRACT", across, 1.4))
    line = n.ramp(n.math("DIVIDE", off, 3.0), [(0.0, (0.5, 0.5, 0.5)), (0.55, (0.72, 0.72, 0.72)), (1.0, (1, 1, 1))])
    worn = n.add("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    worn.inputs[0].default_value = 1
    n.t.links.new(base.outputs[0], worn.inputs[6])
    n.t.links.new(line.outputs[0], worn.inputs[7])
    marks = n.ramp(streak, [(0.42, (0, 0, 0)), (0.62, (1, 1, 1))])
    dark = n.mix(n.math("MULTIPLY", marks, 0.45), worn, (0.022, 0.022, 0.024))
    grit = n.noise(pos, 130, 3, 0.7)
    stones = n.add("ShaderNodeTexVoronoi", {"Vector": pos, "Scale": 95})
    bump = n.add("ShaderNodeBump", {"Height": n.math("ADD", grit, n.math("MULTIPLY", stones, 0.6)), "Strength": 0.35, "Distance": 0.004})
    rough = n.ramp(big, [(0.3, (0.62, 0.62, 0.62)), (0.75, (0.82, 0.82, 0.82))])
    return n.pbr(Base_Color=dark, Roughness=rough, Normal=bump, Specular_IOR_Level=0.45)


def paint(name, colour, wear=0.35, rough=0.55):
    n = Nodes(name)
    pos = n.add("ShaderNodeNewGeometry").outputs["Position"]
    w = n.ramp(n.noise(pos, 7, 8, 0.7), [(0.45, (0, 0, 0)), (0.68, (1, 1, 1))])
    c = n.mix(n.math("MULTIPLY", w, wear), colour, (0.05, 0.05, 0.052))
    return n.pbr(Base_Color=c, Roughness=rough)


def grass():
    n = Nodes("grass")
    pos = n.add("ShaderNodeNewGeometry").outputs["Position"]
    a = n.noise(pos, 0.07, 5)
    b = n.noise(pos, 2.1, 6, 0.7)
    c1 = n.ramp(a, [(0.32, (0.050, 0.085, 0.020)), (0.5, (0.085, 0.115, 0.030)), (0.7, (0.150, 0.140, 0.055))])
    c2 = n.mix(n.math("MULTIPLY", b, 0.7), c1, (0.030, 0.045, 0.012))
    bump = n.add("ShaderNodeBump", {"Height": n.noise(pos, 24, 5, 0.8), "Strength": 0.9, "Distance": 0.06})
    return n.pbr(Base_Color=c2, Roughness=0.95, Normal=bump, Specular_IOR_Level=0.1)


def leaf(name, dark, light, through=0.45):
    """Leaves let light through, which is what a low sun shows."""
    n = Nodes(name)
    rnd = n.add("ShaderNodeObjectInfo").outputs["Random"]
    tint = n.add("ShaderNodeAttribute", attribute_name="tint").outputs["Color"]
    c = n.mix(rnd, dark, light)
    mul = n.add("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    mul.inputs[0].default_value = 1
    n.t.links.new(c, mul.inputs[6])
    n.t.links.new(tint, mul.inputs[7])
    col = mul.outputs[2]
    n.pbr(Base_Color=col, Roughness=0.6, Specular_IOR_Level=0.25)
    trans = n.add("ShaderNodeBsdfTranslucent", {"Color": col})
    mixer = n.add("ShaderNodeMixShader", {"Fac": through})
    n.t.links.new(n.b.outputs[0], mixer.inputs[1])
    n.t.links.new(trans.outputs[0], mixer.inputs[2])
    n.t.links.new(mixer.outputs[0], n.t.nodes["Material Output"].inputs[0])
    return n.mat


# ---------------------------------------------------------------- the road
M_ASPHALT, M_WHITE = asphalt(), paint("white line", (0.78, 0.78, 0.76), 0.45)
M_RED, M_KERB = paint("kerb red", (0.62, 0.03, 0.035), 0.3), paint("kerb white", (0.8, 0.8, 0.78), 0.3)
M_GRASS = grass()
M_STEEL = flat("rail", (0.36, 0.37, 0.38), 0.42, 0.85)
M_DARK = flat("dark", (0.02, 0.02, 0.022), 0.6)
M_RUBBER = flat("tyre arch", (0.014, 0.014, 0.015), 0.72)
M_BONE = flat("bone", (0.72, 0.71, 0.68), 0.5)
CLS = [flat("cls red", (1.0, 0.014, 0.047), 0.4), flat("cls blue", (0.028, 0.198, 1.0), 0.4), flat("cls orange", (1.0, 0.254, 0.014), 0.4)]

far = np.concatenate([np.arange(-14, 60, 0.35), np.arange(60, 200, 1.0), np.arange(200, 420, 4.0)])


def ribbon(lo, hi, lift, name, mat, ys=far, steps=2):
    return grid(ys, np.linspace(lo, hi, steps), lambda y, d: (road_x(y) + d, y, road_z(y) + lift), name, mat)


# UVs carry the distance across the road for the racing line.
road = grid(far, np.linspace(-HALF, HALF, 13), lambda y, d: (road_x(y) + d, y, road_z(y) + 0.004 * (HALF - np.abs(d))), "road", M_ASPHALT)
uv = road.data.uv_layers[0].data
flat_uv = np.empty(len(uv) * 2, np.float32)
uv.foreach_get("uv", flat_uv)
uv.foreach_set("uv", flat_uv.reshape(-1, 2)[:, ::-1].ravel())
ribbon(-HALF + 0.15, -HALF + 0.3, 0.012, "edge left", M_WHITE)
ribbon(HALF - 0.3, HALF - 0.15, 0.012, "edge right", M_WHITE)


def kerb(side, y0, y1, width=1.15):
    """Red and white ramps with a rolled outer edge."""
    ys = np.arange(y0, y1, 1.6)
    prof = np.array([[0, 0.0], [0.1, 0.03], [0.55, 0.062], [0.95, 0.055], [1.0, -0.05]])
    for i, y in enumerate(ys):
        seg = np.linspace(y, y + 1.6, 5)
        end = smooth(0, 5, min(y - y0 + 1, y1 - y))
        s, k = np.meshgrid(seg, np.arange(len(prof)), indexing="ij")
        off = prof[k, 0] * width + HALF
        verts = np.stack([road_x(s) + side * off, s, road_z(s) + prof[k, 1] * end + 0.004], -1).reshape(-1, 3)
        idx = np.arange(s.size).reshape(s.shape)
        f = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
        if side < 0:
            f = f[:, ::-1]
        mesh("kerb", verts, f[:, ::-1], M_RED if i % 2 else M_KERB)


kerb(-1, 15, 58)
kerb(1, 64, 128)
kerb(-1, 132, 190)

# ---------------------------------------------------------------- the land
near_x = np.concatenate([np.arange(-60, -12, 1.0), np.arange(-12, 30, 0.4), np.arange(30, 90, 1.5)])
grid(near_x, np.concatenate([np.arange(-14, 60, 0.5), np.arange(60, 230, 1.6)]),
     lambda x, y: (x, y, ground(x, y) - 0.06 * (np.abs(x - road_x(y)) < HALF + 0.9)), "near land", M_GRASS)
grid(np.arange(-620, 620, 9.0), np.arange(-14, 1100, 9.0),
     lambda x, y: (x, y, ground(x, y) - 0.5 - 1.2 * ((x > -60) & (x < 90) & (y < 230))), "far land", M_GRASS)


def gravel():
    n = Nodes("gravel")
    pos = n.add("ShaderNodeNewGeometry").outputs["Position"]
    v = n.add("ShaderNodeTexVoronoi", {"Vector": pos, "Scale": 26})
    c = n.mix(n.noise(pos, 0.5, 5), (0.30, 0.25, 0.185), (0.46, 0.40, 0.31))
    c = n.mix(n.math("MULTIPLY", v.outputs["Distance"], 0.5), c, (0.14, 0.115, 0.085))
    rake = n.add("ShaderNodeTexWave", {"Vector": n.add("ShaderNodeMapping", {"Vector": pos, "Rotation": (0, 0, 0.12)}), "Scale": 1.4, "Distortion": 2.0, "Detail": 2})
    h = n.math("ADD", n.math("MULTIPLY", rake, 1.4), v.outputs["Distance"])
    return n.pbr(Base_Color=c, Roughness=0.95, Specular_IOR_Level=0.15, Normal=n.add("ShaderNodeBump", {"Height": h, "Strength": 0.8, "Distance": 0.05}))


M_GRAVEL = gravel()
trap = np.arange(9, 92, 0.6)


def trap_edge(y, k):
    """From a strip of grass by the kerb out to the barrier."""
    end = smooth(9, 24, y) * (1 - smooth(74, 92, y))
    return road_x(y) - (9.6 + k * (12.4 * end + 0.05))


grid(trap, np.linspace(0, 1, 26), lambda y, k: (trap_edge(y, k), y, ground(trap_edge(y, k), y) + 0.05 + 0.03 * lumps(trap_edge(y, k), y, 1.2, 6)), "gravel", M_GRAVEL)


def blades(x0, x1, y0, y1, count, tall, mat, keep):
    """Loose grass, thick enough to break the edge of the kerb."""
    x, y = rng.uniform(x0, x1, count), y0 + (y1 - y0) * rng.uniform(0, 1, count) ** 1.6
    ok = keep(x, y)
    x, y = x[ok], y[ok]
    n = len(x)
    clump = 0.55 + 0.6 * (lumps(x, y, 0.8, 9) * 0.5 + 0.5)
    h = tall * clump * rng.uniform(0.5, 1.25, n)
    a, lean = rng.uniform(0, 6.28, n), rng.uniform(0.1, 0.8, n)
    w = rng.uniform(0.0022, 0.0045, n) * (1 + y * 0.05)
    z = ground(x, y)
    c, s = np.cos(a), np.sin(a)
    side = np.stack([-s * w, c * w, 0 * w], -1)
    base = np.stack([x, y, z - 0.01], -1)
    mid = base + np.stack([c * h * lean * 0.3, s * h * lean * 0.3, h * 0.6], -1)
    tip = base + np.stack([c * h * lean, s * h * lean, h * (1.05 - lean * 0.35)], -1)
    v = np.stack([base - side, base + side, mid + side * 0.7, mid - side * 0.7, tip], 1).reshape(-1, 3)
    i = np.arange(n)[:, None] * 5
    f = np.concatenate([i + [0, 1, 2], i + [0, 2, 3], i + [3, 2, 4]])
    dry = rng.uniform(0, 1, n) ** 3
    t = np.stack([0.75 + dry * 1.5, 0.85 + dry * 0.65, 0.7 + dry * 0.8, np.ones(n)], -1) * rng.uniform(0.6, 1.2, (n, 1))
    tint = np.repeat(t, 5, 0)
    tint[0::5] *= 0.35
    tint[1::5] *= 0.35
    mesh("blades", v, f, mat, colour=tint, smooth_=False)


M_BLADE = leaf("blade", (0.075, 0.115, 0.028), (0.075, 0.115, 0.028), 0.4)
blades(-26, 0.2, 0.6, 60, 520000, 0.085, M_BLADE, lambda x, y: (x < road_x(y) - HALF - np.where((y > 13) & (y < 60), 1.15, 0.12)) & ~((x < road_x(y) - 9.6) & (x > trap_edge(y, 1.0)) & (y > 9)))
blades(12.2, 34, 14, 70, 160000, 0.12, M_BLADE, lambda x, y: x > road_x(y) + HALF + 0.35)


# ---------------------------------------------------------------- trees
def tree(seed, height, spread, trunk_h, mat, bark, leaves, size, pine=False):
    r = np.random.default_rng(seed)
    clumps = []
    if pine:
        for k in range(120):
            t = r.uniform(0, 1) ** 0.85
            z = height * (0.4 + 0.59 * t)
            reach = spread * (1.06 - t) ** 0.75 * r.uniform(0.1, 1.05)
            a = r.uniform(0, 6.28)
            clumps.append((reach * math.cos(a), reach * math.sin(a), z - reach * 0.12, spread * r.uniform(0.16, 0.36), 0.5))
    else:
        for k in range(70):
            u, a = r.uniform(-0.35, 1), r.uniform(0, 6.28)
            ring = math.sqrt(max(0, 1 - u * u)) * r.uniform(0.55, 1.0)
            mid = trunk_h + (height - trunk_h) * 0.5
            clumps.append((spread * ring * math.cos(a), spread * ring * math.sin(a), mid + (height - trunk_h) * 0.46 * u * r.uniform(0.7, 1),
                           spread * r.uniform(0.24, 0.42), 0.75))
    clumps = np.array(clumps)
    pick = r.integers(0, len(clumps), leaves)
    c = clumps[pick]
    d = r.normal(size=(leaves, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    rad = c[:, 3:4] * (r.uniform(0.25, 1.05, (leaves, 1)) ** 0.6 + r.normal(size=(leaves, 1)) * 0.14)
    p = c[:, :3] + d * rad * np.stack([np.ones(leaves), np.ones(leaves), c[:, 4]], -1)
    # Leaves face out and up, with plenty of disorder.
    nrm = d + r.normal(size=(leaves, 3)) * 0.7 + [0, 0, 0.35]
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    up = r.normal(size=(leaves, 3))
    a = np.cross(nrm, up)
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(nrm, a)
    s = size * r.uniform(0.6, 1.3, (leaves, 1))
    v = np.stack([p - a * s * 0.5, p + b * s * 0.42, p + a * s * 0.5, p - b * s * 0.42], 1).reshape(-1, 3)
    i = np.arange(leaves)[:, None] * 4
    deep = 0.45 + 0.75 * smooth(0.1, 1.0, np.linalg.norm(p[:, :2], axis=1) / spread * 0.6 + (p[:, 2] / height) * 0.55)
    shade = (deep * r.uniform(0.7, 1.25, leaves))[:, None] * np.array([[1, 1, 1]])
    shade[:, 0] *= r.uniform(0.85, 1.25, leaves)
    tint = np.repeat(np.concatenate([shade, np.ones((leaves, 1))], 1), 4, 0)
    o = mesh("tree", v, i + [0, 1, 2, 3], mat, colour=tint, smooth_=False)
    # Trunk and a few limbs.
    def limb(p0, p1, r0, r1):
        p0, p1 = np.array(p0, float), np.array(p1, float)
        ax = p1 - p0
        ax /= np.linalg.norm(ax)
        e = np.cross(ax, [0.3, 0.9, 0.1])
        e /= np.linalg.norm(e)
        g = np.cross(ax, e)
        an = np.linspace(0, 2 * math.pi, 8)[:-1]
        ring = np.cos(an)[:, None] * e + np.sin(an)[:, None] * g
        return np.concatenate([p0 + ring * r0, p1 + ring * r1])
    parts = [limb([0, 0, -0.4], [0, 0, height * (0.9 if pine else 0.62)], 0.022 * height, 0.006 * height)]
    for q in clumps[r.permutation(len(clumps))[:14]]:
        z0 = q[2] * r.uniform(0.5, 0.75)
        parts.append(limb([0, 0, z0], [q[0] * 0.85, q[1] * 0.85, q[2]], 0.008 * height, 0.002 * height))
    f = []
    for k in range(len(parts)):
        for j in range(7):
            f.append([k * 14 + j, k * 14 + (j + 1) % 7, k * 14 + 7 + (j + 1) % 7, k * 14 + 7 + j])
    w = mesh("wood", np.concatenate(parts), f, bark)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    w.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.join()
    COL.objects.unlink(o)
    return o.data


BARK = flat("bark", (0.07, 0.05, 0.036), 0.9)
L_OAK = leaf("oak", (0.030, 0.052, 0.012), (0.075, 0.098, 0.022))
L_PINE = leaf("pine", (0.016, 0.034, 0.014), (0.034, 0.054, 0.020), 0.25)
kinds = [tree(s, 15 + s, 5.2 + s * 0.4, 3.0, L_OAK, BARK, 22000, 0.36) for s in range(4)]
pines = [tree(20 + s, 21 + s * 2, 3.6, 8, L_PINE, BARK, 22000, 0.34, True) for s in range(3)]
bush = [tree(40 + s, 3.2, 2.0, 0.2, L_OAK, BARK, 5000, 0.2) for s in range(2)]


def plant(x, y, data, k=1.0):
    o = bpy.data.objects.new("t", data)
    o.location = (x, y, float(ground(x, y)) - 0.2)
    o.rotation_euler = (0, 0, random.uniform(0, 6.28))
    s = k * random.uniform(0.8, 1.2)
    o.scale = (s, s, s * random.uniform(0.92, 1.12))
    COL.objects.link(o)


# The wood on the right comes down to the fence. The left is open towards the fair.
count = 0
while count < 230:
    y = random.uniform(34, 330)
    d = random.uniform(19, 19 + 70)
    x = float(road_x(y)) + d
    if d < 27 and random.random() < 0.3:
        continue
    plant(x, y, random.choice(pines if random.random() < 0.55 else kinds), 0.9 + 0.2 * random.random())
    count += 1
for _ in range(170):
    # Behind the bridge and along the far side.
    y = random.uniform(215, 420)
    x = float(road_x(y)) - random.uniform(16, 210)
    if -150 < x < -40 and y < 330:
        continue
    plant(x, y, random.choice(kinds + pines), 0.62)
for _ in range(420):
    a = math.radians(random.uniform(-44, 34))
    r = random.uniform(520, 900)
    plant(r * math.sin(a), r * math.cos(a), random.choice(kinds + pines), 0.95)
for _ in range(60):
    y = random.uniform(30, 190)
    plant(float(road_x(y)) + random.uniform(15.5, 19), y, random.choice(bush), 1.0)
for _ in range(26):
    y = random.uniform(120, 230)
    plant(float(road_x(y)) - random.uniform(34, 80), y, random.choice(kinds), 0.5)


# ---------------------------------------------------------------- fences
def tube(points, radius, mat, name="tube", closed=False, sides=6):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions = "3D"
    c.bevel_depth = radius
    c.bevel_resolution = max(0, sides // 4)
    s = c.splines.new("POLY")
    s.points.add(len(points) - 1)
    s.points.foreach_set("co", np.concatenate([np.asarray(points, float), np.ones((len(points), 1))], 1).ravel())
    s.use_cyclic_u = closed
    c.materials.append(mat)
    o = bpy.data.objects.new(name, c)
    COL.objects.link(o)
    return o


def boxes(items, mat, name="boxes"):
    """Many boxes in one mesh: (centre, half size, turn about z)."""
    corner = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float)
    face = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    v, f = [], []
    for i, (c, h, a) in enumerate(items):
        p = corner * h
        ca, sa = math.cos(a), math.sin(a)
        p = np.stack([p[:, 0] * ca - p[:, 1] * sa, p[:, 0] * sa + p[:, 1] * ca, p[:, 2]], -1)
        v.append(p + c)
        f.append(face + i * 8)
    return mesh(name, np.concatenate(v), np.concatenate(f), mat, smooth_=False)


def heading(y):
    return -math.atan2(float(road_x(y + 0.5) - road_x(y - 0.5)), 1.0)


def fence(side, off, y0, y1, screens):
    ys = np.arange(y0, y1, 1.0)
    x = road_x(ys) + side * off
    z = ground(x, ys)
    # Three W-beam rails.
    prof = np.array([[0, 0], [0.05, 0.05], [0.0, 0.11], [0.05, 0.17], [0, 0.22], [0.05, 0.27], [0, 0.31]])
    for lift in (0.12, 0.45, 0.78):
        s, k = np.meshgrid(np.arange(len(ys)), np.arange(len(prof)), indexing="ij")
        v = np.stack([x[s] - side * prof[k, 0], ys[s], z[s] + lift + prof[k, 1]], -1).reshape(-1, 3)
        idx = np.arange(s.size).reshape(s.shape)
        mesh("armco", v, np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4), M_STEEL)
    posts = []
    for y in np.arange(y0, y1, 4.0):
        px = float(road_x(y)) + side * (off + 0.35)
        pz = float(ground(px, y))
        posts.append(((px, y, pz + 1.9), (0.045, 0.045, 1.95), 0))
    boxes(posts, M_STEEL, "posts")
    if screens:
        px = road_x(ys) + side * (off + 0.35)
        pz = ground(px, ys)
        s, k = np.meshgrid(np.arange(len(ys)), [0, 1], indexing="ij")
        v = np.stack([px[s], ys[s], pz[s] + np.where(k == 0, 1.05, 3.7)], -1).reshape(-1, 3)
        uvs = np.stack([s.ravel() * 1.0, np.where(k == 0, 0, 2.65).ravel()], -1)
        idx = np.arange(s.size).reshape(s.shape)
        mesh("wire", v, np.stack([idx[:-1, 0], idx[1:, 0], idx[1:, 1], idx[:-1, 1]], -1), M_WIRE, uv=uvs)
        for lift in (1.9, 2.8, 3.7):
            tube(np.stack([px, ys, pz + lift], -1), 0.012, M_STEEL, "cable")


def wire():
    """Catch fencing: at this distance a mesh is a veil, not lines."""
    n = Nodes("wire")
    n.pbr(Base_Color=(0.3, 0.31, 0.32, 1), Metallic=0.8, Roughness=0.45)
    clear = n.add("ShaderNodeBsdfTransparent")
    m = n.add("ShaderNodeMixShader", {"Fac": 0.13})
    n.t.links.new(clear.outputs[0], m.inputs[1])
    n.t.links.new(n.b.outputs[0], m.inputs[2])
    n.t.links.new(m.outputs[0], n.t.nodes["Material Output"].inputs[0])
    return n.mat


M_WIRE = wire()
fence(1, 11.6, 22, 200, True)
fence(-1, 22.6, 14, 96, True)
fence(-1, 13.2, 104, 200, True)

# Boards on the rail, in the three class colours.
for i, y in enumerate(np.arange(58, 118, 4.0)):
    px = float(road_x(y)) + 11.45
    boxes([((px, y, float(ground(px, y)) + 0.62), (0.02, 1.96, 0.44), heading(y))], (CLS + [M_BONE])[(i // 3) % 4 if i % 3 else 3], "board")


# ---------------------------------------------------------------- the bridge
BY = 146.0
bx, bz = float(road_x(BY)), float(road_z(BY))
BRIDGE = Matrix.Translation((bx, BY, bz - 0.6)) @ Matrix.Rotation(heading(BY) * 0.6, 4, "Z")


def lathe(profile, a0, a1, steps, mat, name):
    """Turns (radius, along) about the road's direction: a standing tyre."""
    prof = np.asarray(profile, float)
    s, k = np.meshgrid(np.linspace(a0, a1, steps), np.arange(len(prof)), indexing="ij")
    v = np.stack([prof[k, 0] * np.cos(s), prof[k, 1], prof[k, 0] * np.sin(s)], -1).reshape(-1, 3)
    idx = np.arange(s.size).reshape(s.shape)
    o = mesh(name, v, np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4), mat)
    o.matrix_world = BRIDGE
    return o


R0, R1, W = 10.4, 13.6, 2.6
lathe([(R0, -W * 0.7), (R0 + 0.35, -W * 0.92), (R1 - 0.9, -W), (R1 - 0.25, -W * 0.86), (R1, -W * 0.7), (R1, W * 0.7), (R1 - 0.25, W * 0.86), (R1 - 0.9, W), (R0 + 0.35, W * 0.92), (R0, W * 0.7), (R0, -W * 0.7)],
      0, math.pi, 90, M_RUBBER, "arch")
M_BRIDGE_LIT = flat("bridge band", (0.95, 0.62, 0.03), 0.45, emit=(1.0, 0.62, 0.08), power=0.0)
for r, w, m in ((R0 + 0.42, 0.14, M_BRIDGE_LIT), (R1 - 0.62, 0.14, M_BRIDGE_LIT)):
    lathe([(r, -W - 0.02), (r + w, -W - 0.02)], 0, math.pi, 90, m, "band")
# Tread blocks on the crown.
blocks = []
for i in range(46):
    a = math.pi * (i + 0.5) / 46
    for j, off in enumerate((-1.2, 0, 1.2)):
        blocks.append((a + (j % 2) * 0.03, off))
for a, off in blocks:
    c = Vector((math.cos(a) * (R1 + 0.06), off, math.sin(a) * (R1 + 0.06)))
    b = boxes([((0, 0, 0), (0.09, 0.5, 0.36), 0)], M_RUBBER, "tread")
    b.matrix_world = BRIDGE @ Matrix.Translation(c) @ Matrix.Rotation(-a, 4, "Y")
if FONT:
    font = bpy.data.fonts.load(FONT)
    words = "SARTHE  ATLAS"
    M_LETTER = flat("letters", (0.86, 0.85, 0.82), 0.45, emit=(1.0, 0.95, 0.85), power=0.0)
    widths = {"I": 0.55, " ": 0.55, "L": 0.86, "T": 0.95, "E": 0.95, "R": 1.04}
    total = sum(widths.get(c, 1.05) for c in words)
    run = 0.0
    r = (R0 + R1) / 2 - 0.62
    for ch in words:
        w = widths.get(ch, 1.05)
        a = math.pi / 2 + (total / 2 - run - w / 2) * 1.52 / r
        run += w
        if ch == " ":
            continue
        t = bpy.data.curves.new("letter", "FONT")
        t.body, t.font, t.size, t.align_x, t.extrude = ch, font, 1.95, "CENTER", 0.03
        t.materials.append(M_LETTER)
        o = bpy.data.objects.new("letter", t)
        COL.objects.link(o)
        o.matrix_world = (BRIDGE @ Matrix.Translation((math.cos(a) * r, -W - 0.05, math.sin(a) * r))
                          @ Matrix.Rotation(-(a - math.pi / 2), 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "X"))
else:
    M_LETTER = M_BONE

# ---------------------------------------------------------------- the fair
WHEEL = Vector((-84.0 if FRAME == "wide" else -47.0, 268.0, 0))
WR = 25.0
hub = Vector((WHEEL.x, WHEEL.y, float(ground(WHEEL.x, WHEEL.y)) + WR + 4))
M_FRAME = flat("wheel frame", (0.75, 0.76, 0.78), 0.45, 0.2)
glows = {
    "warm": flat("glow warm", (0.5, 0.4, 0.25), 0.5, emit=(1.0, 0.55, 0.2), power=0.0),
    "white": flat("glow white", (0.5, 0.5, 0.5), 0.5, emit=(1.0, 0.86, 0.68), power=0.0),
    "red": flat("glow red", (0.4, 0.05, 0.06), 0.5, emit=(1.0, 0.03, 0.07), power=0.0),
    "blue": flat("glow blue", (0.05, 0.12, 0.4), 0.5, emit=(0.06, 0.25, 1.0), power=0.0),
    "orange": flat("glow orange", (0.4, 0.18, 0.03), 0.5, emit=(1.0, 0.3, 0.03), power=0.0),
}
turn = Matrix.Translation(hub) @ Matrix.Rotation(math.radians(-14), 4, "Z")


def wheel_tube(pts, radius, mat):
    o = tube(pts, radius, mat, "wheel")
    o.matrix_world = turn
    return o


for off in (-0.9, 0.9):
    an = np.linspace(0, 2 * math.pi, 97)
    wheel_tube(np.stack([WR * np.cos(an), np.full(97, off), WR * np.sin(an)], -1), 0.16, M_FRAME)
    wheel_tube(np.stack([WR * 0.9 * np.cos(an), np.full(97, off), WR * 0.9 * np.sin(an)], -1), 0.09, M_FRAME)
SPOKES = 24
for i in range(SPOKES):
    a = 2 * math.pi * i / SPOKES
    e = np.array([math.cos(a), 0, math.sin(a)])
    for off in (-0.9, 0.9):
        wheel_tube(np.array([e * 1.2 + [0, off, 0], e * WR + [0, off, 0]]), 0.055, M_FRAME)
    # A strip of lamps on each spoke, in the class colours by thirds.
    wheel_tube(np.array([e * 4 + [0, -1.05, 0], e * WR * 0.97 + [0, -1.05, 0]]), 0.1, glows[("red", "blue", "orange")[i * 3 // SPOKES]])
    cab = Vector((math.cos(a) * (WR + 0.2), 0, math.sin(a) * (WR + 0.2) - 1.3))
    b = boxes([((0, 0, 0), (0.85, 0.8, 0.95), 0)], M_BONE, "cabin")
    b.matrix_world = turn @ Matrix.Translation(cab)
    g = boxes([((0, 0, 0.1), (0.7, 0.84, 0.42), 0)], glows["warm"], "cabin light")
    g.matrix_world = turn @ Matrix.Translation(cab)
an = np.linspace(0, 2 * math.pi, 97)
wheel_tube(np.stack([WR * 1.012 * np.cos(an), np.full(97, -1.05), WR * 1.012 * np.sin(an)], -1), 0.14, glows["white"])
for sx in (-1, 1):
    for off in (-3, 3):
        wheel_tube(np.array([[0, off * 0.4, 0], [sx * 11, off, -WR - 4]]), 0.4, M_FRAME)

# Fair stalls, tents and flags on the bank.
tent_colours = [flat(f"tent{i}", c, 0.7, emit=c, power=0.0) for i, c in enumerate([(0.7, 0.68, 0.62), (0.55, 0.04, 0.05), (0.05, 0.12, 0.45), (0.65, 0.22, 0.04), (0.6, 0.55, 0.4), (0.08, 0.2, 0.12)])]


def tent(x, y, size, mat):
    n = 10
    rows = []
    for k in range(5):
        t = k / 4
        an = np.linspace(0, 2 * math.pi, n + 1)[:-1]
        rows.append(np.stack([np.cos(an) * size * math.cos(t * 1.5), np.sin(an) * size * 0.8 * math.cos(t * 1.5), np.full(n, size * 0.75 * math.sin(t * 1.5))], -1))
    v = np.concatenate(rows) + [x, y, float(ground(x, y)) - 0.05]
    f = [[k * n + j, k * n + (j + 1) % n, (k + 1) * n + (j + 1) % n, (k + 1) * n + j] for k in range(4) for j in range(n)]
    mesh("tent", v, f, mat)


for _ in range(70):
    y = random.uniform(95, 235)
    tent(float(road_x(y)) - random.uniform(34, 84), y, random.uniform(1.1, 2.2), random.choice(tent_colours))
stalls = []
for _ in range(60):
    x, y = random.uniform(-150, -44), random.uniform(215, 300)
    stalls.append((x, y))
for i, (x, y) in enumerate(stalls):
    z = float(ground(x, y))
    boxes([((x, y, z + 1.5), (random.uniform(1.6, 3.4), 1.6, 1.5), 0)], random.choice(tent_colours), "stall")
    boxes([((x, y - 1.7, z + 2.6), (1.5, 0.1, 0.2), 0)], random.choice(list(glows.values())), "stall light")
flag_poles = []
for i in range(14):
    y = 100 + i * 9.0
    x = float(road_x(y)) - 28 - (i % 3) * 3
    z = float(ground(x, y))
    flag_poles.append(((x, y, z + 3.4), (0.03, 0.03, 3.4), 0))
    us, vs = np.linspace(0, 1, 13), np.linspace(0, 1, 5)
    ph = random.uniform(0, 6)
    grid(us, vs, lambda u, v: (x + 1.5 * u, y + 0.3 * np.sin(u * 7 + ph) * u, z + 6.7 - 0.95 * v - 0.42 * u * u + 0.08 * np.sin(u * 9 + ph)), "flag", (CLS + [M_BONE])[i % 4])
boxes(flag_poles, M_FRAME, "poles")

# People along the fence: a hundred paces off they are a head and a coat.
coats = [flat(f"coat{i}", c, 0.85) for i, c in enumerate([(0.05, 0.05, 0.06), (0.35, 0.03, 0.04), (0.04, 0.08, 0.22), (0.4, 0.39, 0.36), (0.12, 0.13, 0.1), (0.4, 0.17, 0.05)])]


def people(spots, mats):
    """Standing figures: legs, a coat with shoulders, a head."""
    prof = np.array([[0.09, 0.0], [0.1, 0.3], [0.13, 0.48], [0.15, 0.62], [0.2, 0.8], [0.17, 0.85], [0.055, 0.87], [0.085, 0.92], [0.085, 0.97], [0.03, 1.0]])
    n = 7
    an = np.linspace(0, 2 * math.pi, n + 1)[:-1]
    for m, mat in enumerate(mats):
        v, f = [], []
        for x, y, tall, a, which in spots:
            if which != m:
                continue
            ring = np.stack([np.cos(an)[None] * prof[:, :1] * 1.15, np.sin(an)[None] * prof[:, :1] * 0.7, np.repeat(prof[:, 1:], n, 1)], -1)
            ca, sa = math.cos(a), math.sin(a)
            q = ring.reshape(-1, 3) * [1, 1, tall]
            q = np.stack([q[:, 0] * ca - q[:, 1] * sa, q[:, 0] * sa + q[:, 1] * ca, q[:, 2]], -1)
            at = sum(len(z) for z in v)
            v.append(q + [x, y, float(ground(x, y))])
            f += [[at + k * n + j, at + k * n + (j + 1) % n, at + (k + 1) * n + (j + 1) % n, at + (k + 1) * n + j] for k in range(len(prof) - 1) for j in range(n)]
        if v:
            mesh("people", np.concatenate(v), f, mat)


spots = []
for _ in range(900):
    y = random.uniform(58, 205)
    x = float(road_x(y)) - (14.2 if y > 104 else 24.6) - random.random() ** 1.9 * 17
    spots.append((x, y, random.uniform(1.5, 1.88), random.uniform(-0.6, 0.6), random.randrange(len(coats))))
people(spots, coats)

# ---------------------------------------------------------------- floodlights
M_FLOOD = flat("flood", (0.8, 0.8, 0.8), 0.4, emit=(1.0, 0.93, 0.8), power=0.0)
floods = []
for side, y, off, tall in ((1, 62, 16, 17), (1, 118, 16, 18), (-1, 98, 25, 18), (-1, 172, 17, 19), (1, 176, 15, 18), (1, 30, 17, 16)):
    x = float(road_x(y)) + side * off
    z = float(ground(x, y))
    tube([(x, y, z - 0.5), (x, y, z + tall)], 0.13, M_STEEL, "mast")
    aim = Vector((float(road_x(y - 12)), y - 12, float(road_z(y - 12))))
    at = Vector((x, y, z + tall))
    look = (aim - at).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    for j in range(4):
        lamp = boxes([((-0.9 + j * 0.6, 0, 0), (0.24, 0.17, 0.05), 0)], M_FLOOD, "flood")
        lamp.matrix_world = Matrix.Translation(at) @ look
    boxes([((x, y, z + tall + 0.1), (1.3, 0.12, 0.1), 0)], M_DARK, "bar")
    d = bpy.data.lights.new("floodlight", "SPOT")
    d.energy, d.spot_size, d.spot_blend, d.shadow_soft_size = 11000, math.radians(98), 0.6, 0.35
    d.color = (1.0, 0.91, 0.78)
    o = bpy.data.objects.new("floodlight", d)
    o.matrix_world = Matrix.Translation(at + (aim - at).normalized() * 0.4) @ look
    COL.objects.link(o)
    floods.append(o)
# Two more stand outside the frame and catch the cars from the side.
for x, y, e in ((-13.0, 2.5, 3600), (19.0, 5.0, 2600)):
    d = bpy.data.lights.new("floodlight", "SPOT")
    d.energy, d.spot_size, d.spot_blend, d.shadow_soft_size, d.color = e, math.radians(80), 0.9, 0.5, (1.0, 0.92, 0.8)
    o = bpy.data.objects.new("floodlight", d)
    at = Vector((x, y, 8.5))
    o.matrix_world = Matrix.Translation(at) @ (Vector((3.2, 12, 0.6)) - at).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    COL.objects.link(o)
    floods.append(o)
fair = []
for x, y, e, c in ((-84, 250, 42000, (1.0, 0.6, 0.35)), (-56, 236, 18000, (1.0, 0.4, 0.3)), (-116, 246, 18000, (0.45, 0.55, 1.0))):
    d = bpy.data.lights.new("fair", "POINT")
    d.energy, d.shadow_soft_size, d.color = e, 4, c
    o = bpy.data.objects.new("fair", d)
    o.location = (x, y, float(ground(x, y)) + 9)
    COL.objects.link(o)
    fair.append(o)


# ---------------------------------------------------------------- the cars
LOOK = {  # name: (roughness, metallic, coat)
    "shell": (0.34, 0.1, 1.0), "carbon": (0.42, 0.0, 0.5), "tyre": (0.8, 0, 0), "sidewall": (0.72, 0, 0), "frit": (0.12, 0, 0),
}
lamps = []


def dress(mat, name):
    n = mat.node_tree
    b = next((x for x in n.nodes if x.type == "BSDF_PRINCIPLED"), None)
    if not b:
        return
    base = b.inputs["Base Color"]
    if name in LOOK:
        b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value, b.inputs["Coat Weight"].default_value = LOOK[name]
        b.inputs["Coat Roughness"].default_value = 0.03
    if name == "carbon":
        base.default_value = (0.018, 0.019, 0.021, 1)
    if name == "mesh":
        base.default_value = (0.02, 0.021, 0.023, 1)
    if name in ("glass", "lens"):
        base.default_value = (0.02, 0.026, 0.03, 1) if name == "glass" else (0.6, 0.65, 0.7, 1)
        b.inputs["Roughness"].default_value = 0.02
        b.inputs["Alpha"].default_value = 0.82 if name == "glass" else 0.14
    if name in ("lamp_front", "lamp_rear", "amber"):
        b.inputs["Emission Color"].default_value = {"lamp_front": (0.86, 0.93, 1.0, 1), "lamp_rear": (1.0, 0.01, 0.03, 1), "amber": (1, 0.45, 0.04, 1)}[name]
        b.inputs["Emission Strength"].default_value = 0
        lamps.append((b, {"lamp_front": 120, "lamp_rear": 30, "amber": 6}[name]))
    # Road dirt low on the bodywork takes the showroom off it.


beams = []


def car(file, y, off, yaw, steer=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(CARS, file + ".glb"))
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(file, None)
    COL.objects.link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
        if o.type == "MESH":
            for m in o.data.materials:
                if m and not m.get("dressed"):
                    dress(m, m.name.split(".")[0])
                    m["dressed"] = 1
    x = float(road_x(y)) + off
    slope = math.atan2(float(road_z(y + 1) - road_z(y - 1)), 2)
    # Cars face the camera, nose down the hill.
    root.matrix_world = Matrix.Translation((x, y, float(road_z(y)) + 0.03)) @ Matrix.Rotation(heading(y) + math.radians(-90 + yaw), 4, "Z") @ Matrix.Rotation(slope, 4, "Y")
    bpy.context.view_layer.update()
    front = next(o for o in new if o.name.startswith("lights__lamp_front"))
    pts = np.array([v.co for v in front.data.vertices])
    pts = np.array([front.matrix_world.to_3x3() @ Vector(p) for p in []]) if False else pts
    inv = root.matrix_world.inverted() @ front.matrix_world
    local = np.array([inv @ Vector(p) for p in pts[:: max(1, len(pts) // 400)]])
    for side in (-1, 1):
        half = local[local[:, 1] * side > 0]
        c = half.mean(0)
        d = bpy.data.lights.new("beam", "SPOT")
        d.energy, d.spot_size, d.spot_blend, d.shadow_soft_size = 900, math.radians(70), 1.0, 0.09
        d.color = (0.87, 0.93, 1.0)
        o = bpy.data.objects.new("beam", d)
        o.parent = root
        o.matrix_local = Matrix.Translation((c[0] + 0.25, c[1], c[2])) @ Matrix.Rotation(math.radians(-90 + 5), 4, "Y").to_4x4() @ Matrix.Rotation(0, 4, "Z")
        COL.objects.link(o)
        beams.append(o)
    return root


lead = car("ferrari-50", 9.4, -3.35 if FRAME == "wide" else -3.9, 9)
car("oreca-25", 20.5, 1.2, 5)
car("mclaren-10", 33.0, -2.6, 3)


def copy(root, y, off, yaw):
    """Traffic further back reuses the same cars."""
    new = bpy.data.objects.new("copy", None)
    COL.objects.link(new)
    for o in list(root.children_recursive):
        if o.type not in ("MESH", "LIGHT"):
            continue
        d = o.copy()
        d.parent = new
        d.matrix_parent_inverse = Matrix()
        d.matrix_local = root.matrix_world.inverted() @ o.matrix_world
        COL.objects.link(d)
        if o.type == "LIGHT":
            beams.append(d)
    slope = math.atan2(float(road_z(y + 1) - road_z(y - 1)), 2)
    new.matrix_world = Matrix.Translation((float(road_x(y)) + off, y, float(road_z(y)) + 0.03)) @ Matrix.Rotation(heading(y) + math.radians(-90 + yaw), 4, "Z") @ Matrix.Rotation(slope, 4, "Y")


bpy.context.view_layer.update()
others = [o for o in scene.objects if o.type == "EMPTY" and o.name.startswith(("oreca", "mclaren"))]
copy(others[0], 74, 1.4, 0)
copy(lead, 88, -1.0, 0)
copy(others[1], 126, 0.6, 0)

# ---------------------------------------------------------------- the camera
cam = bpy.data.cameras.new("cam")
co = bpy.data.objects.new("cam", cam)
COL.objects.link(co)
scene.camera = co
if FRAME == "wide":
    W_, H_ = 2304, 1296
    co.location = (0.35, 0.2, 0.98)
    pitch, yaw, cam.angle = 2.7, 1.5, math.radians(56)
else:
    W_, H_ = 1080, 1920
    co.location = (0.35, -1.6, 1.15)
    pitch, yaw, cam.angle = 6.5, 7.5, math.radians(74)
cam.sensor_fit = "HORIZONTAL" if FRAME == "wide" else "VERTICAL"
if FRAME != "wide":
    cam.sensor_height = 36
    cam.lens = 18 / math.tan(math.radians(74) / 2)
co.rotation_euler = (math.radians(90 + pitch), 0, math.radians(-yaw))
cam.dof.use_dof = True
cam.dof.focus_distance = 7.4
cam.dof.aperture_fstop = 4.0
print("CAMERA", FRAME, "yaw", yaw, "pitch", pitch, "fov", math.degrees(cam.angle_x), math.degrees(cam.angle_y))

# The camera runs with the cars, so the road under them blurs and the
# distance stays sharp.
blur = 0.34
for o in [co] + [x for x in scene.objects if x.type == "EMPTY" and x.parent is None and (x.name.startswith(("ferrari", "oreca", "mclaren", "copy")))]:
    y = o.location.y
    d = Vector((float(road_x(y - 1) - road_x(y)), -1.0, float(road_z(y - 1) - road_z(y))))
    at = o.location.copy()
    o.location = at - d * blur
    o.keyframe_insert("location", frame=0)
    o.location = at + d * blur
    o.keyframe_insert("location", frame=2)
    o.location = at
scene.frame_set(1)
for o in scene.objects:
    if o.type == "MESH" and o.name.startswith("wheel__"):
        # One corner's worth of turning about its own axle.
        o.rotation_mode = "QUATERNION"
        q = o.rotation_quaternion.copy()
        for f, a in ((0, -0.55), (2, 0.55)):
            o.rotation_quaternion = q @ Matrix.Rotation(a, 4, "Y").to_quaternion()
            o.keyframe_insert("rotation_quaternion", frame=f)
        o.rotation_quaternion = q
scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = 0.5

# ---------------------------------------------------------------- the lights
world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
wt = world.node_tree
bg = wt.nodes["Background"]
geo = wt.nodes.new("ShaderNodeTexCoord")
sep = wt.nodes.new("ShaderNodeSeparateXYZ")
wt.links.new(geo.outputs["Generated"], sep.inputs[0])


def world_dome():
    """An even sky, a little brighter towards the horizon, nothing below."""
    r = wt.nodes.new("ShaderNodeValToRGB")
    e = r.color_ramp.elements
    e[0].position, e[0].color = 0.0, (0.0, 0.0, 0.0, 1)
    e[1].position, e[1].color = 1.0, (0.62, 0.62, 0.62, 1)
    e.new(0.485).color = (0.25, 0.25, 0.25, 1)
    e.new(0.505).color = (1, 1, 1, 1)
    e.new(0.62).color = (0.82, 0.82, 0.82, 1)
    m = wt.nodes.new("ShaderNodeMath")
    m.operation = "MULTIPLY_ADD"
    m.inputs[1].default_value = m.inputs[2].default_value = 0.5
    wt.links.new(sep.outputs["Z"], m.inputs[0])
    wt.links.new(m.outputs[0], r.inputs[0])
    return r.outputs[0]


def world_side(az):
    """The glow left on one side of the sky when the sun is just below it."""
    d = wt.nodes.new("ShaderNodeVectorMath")
    d.operation = "DOT_PRODUCT"
    a = math.radians(az)
    d.inputs[1].default_value = Vector((math.sin(a), math.cos(a), 0.06)).normalized()
    wt.links.new(geo.outputs["Generated"], d.inputs[0])
    p = wt.nodes.new("ShaderNodeMath")
    p.operation = "POWER"
    c = wt.nodes.new("ShaderNodeMath")
    c.operation = "MAXIMUM"
    c.inputs[1].default_value = 0
    wt.links.new(d.outputs["Value"], c.inputs[0])
    wt.links.new(c.outputs[0], p.inputs[0])
    p.inputs[1].default_value = 5
    # Close to the horizon only.
    f = wt.nodes.new("ShaderNodeMapRange")
    f.inputs[1].default_value, f.inputs[2].default_value, f.inputs[3].default_value, f.inputs[4].default_value = 0.0, 0.55, 1.0, 0.12
    wt.links.new(sep.outputs["Z"], f.inputs[0])
    m = wt.nodes.new("ShaderNodeMath")
    m.operation = "MULTIPLY"
    wt.links.new(p.outputs[0], m.inputs[0])
    wt.links.new(f.outputs[0], m.inputs[1])
    up = wt.nodes.new("ShaderNodeMath")
    up.operation = "GREATER_THAN"
    up.inputs[1].default_value = -0.01
    wt.links.new(sep.outputs["Z"], up.inputs[0])
    n = wt.nodes.new("ShaderNodeMath")
    n.operation = "MULTIPLY"
    wt.links.new(m.outputs[0], n.inputs[0])
    wt.links.new(up.outputs[0], n.inputs[1])
    return n.outputs[0]


DOME, WEST, EAST = world_dome(), world_side(-20), world_side(26)
sun = bpy.data.lights.new("sun", "SUN")
so = bpy.data.objects.new("sun", sun)
COL.objects.link(so)

# Where each sun stands: degrees from straight ahead, degrees up, softness.
SUNS = {
    "sun1600": (-138, 50, 0.6), "sun1830": (-100, 28, 0.8), "sun2015": (-62, 13, 1.0), "sun2130": (-24, 4.2, 1.4),
    "sun0620": (30, 5.0, 1.4), "sun0730": (62, 15, 1.0), "sun1000": (108, 38, 0.7), "sun1350": (165, 62, 0.6),
}
PASSES = ["dome", "west", "east", *SUNS, "lamps", "track", "matte"]


def light(name):
    """Turns on exactly one kind of light."""
    for link in list(bg.inputs["Color"].links):
        wt.links.remove(link)
    bg.inputs["Strength"].default_value = 0
    sun.energy = 0
    for b, power in lamps:
        b.inputs["Emission Strength"].default_value = power if name == "lamps" else 0
    for o in beams:
        o.hide_render = name != "lamps"
    for o in floods + fair:
        o.hide_render = name != "track"
    on = name == "track"
    for key, m in glows.items():
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = {"warm": 9, "white": 12, "red": 22, "blue": 26, "orange": 16}[key] if on else 0
    for m in tent_colours:
        m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.4 if on else 0
    M_FLOOD.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 160 if on else 0
    M_BRIDGE_LIT.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 3.2 if on else 0
    if FONT:
        M_LETTER.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 3.0 if on else 0
    if name in ("dome", "west", "east"):
        wt.links.new({"dome": DOME, "west": WEST, "east": EAST}[name], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1 if name == "dome" else 2.2
    if name in SUNS:
        az, el, soft = SUNS[name]
        a, e = math.radians(az), math.radians(el)
        d = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
        so.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        sun.energy, sun.angle = 4.0, math.radians(soft)


# ---------------------------------------------------------------- rendering
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.get_devices()
for d in prefs.devices:
    d.use = True
r = scene.render
r.engine = "CYCLES"
c = scene.cycles
c.device = "GPU"
c.samples = SAMPLES
c.use_adaptive_sampling = True
c.adaptive_threshold = 0.02
c.use_denoising = True
c.denoiser = "OPENIMAGEDENOISE"
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces, c.transmission_bounces = 6, 3, 3, 12, 3
c.sample_clamp_indirect = 6
c.caustics_reflective = c.caustics_refractive = False
r.resolution_x, r.resolution_y = int(W_ * SCALE), int(H_ * SCALE)
r.film_transparent = True
r.use_persistent_data = True
scene.view_settings.view_transform = "Raw"
r.image_settings.file_format = "OPEN_EXR"
r.image_settings.color_depth = "16"
r.image_settings.color_mode = "RGBA"

for name in ONLY or PASSES:
    if name == "matte":
        # Distance, for haze: near is 0, a kilometre off is 1.
        light("dome")
        veil = flat("veil", (0, 0, 0), 1)
        t = veil.node_tree
        view = t.nodes.new("ShaderNodeCameraData")
        g = t.nodes.new("ShaderNodeNewGeometry")
        s = t.nodes.new("ShaderNodeSeparateXYZ")
        t.links.new(g.outputs["Position"], s.inputs[0])
        far_ = t.nodes.new("ShaderNodeMath")
        far_.operation = "DIVIDE"
        far_.inputs[1].default_value = 1000
        t.links.new(view.outputs["View Distance"], far_.inputs[0])
        root = t.nodes.new("ShaderNodeMath")
        root.operation = "SQRT"
        t.links.new(far_.outputs[0], root.inputs[0])
        high = t.nodes.new("ShaderNodeMath")
        high.operation = "DIVIDE"
        high.inputs[1].default_value = 40
        t.links.new(s.outputs["Z"], high.inputs[0])
        comb = t.nodes.new("ShaderNodeCombineXYZ")
        t.links.new(root.outputs[0], comb.inputs[0])
        t.links.new(high.outputs[0], comb.inputs[1])
        em = t.nodes.new("ShaderNodeEmission")
        t.links.new(comb.outputs[0], em.inputs[0])
        t.links.new(em.outputs[0], t.nodes["Material Output"].inputs[0])
        bpy.context.view_layer.material_override = veil
        c.use_denoising = False
        c.samples = 48
        bg.inputs["Strength"].default_value = 0
    else:
        light(name)
    r.filepath = os.path.join(OUT, f"{FRAME}-{name}.exr")
    bpy.ops.render.render(write_still=True)
    print("PASS", name, flush=True)
