"""Short hand for meshes and shaders in Blender."""
import math

import bpy
import numpy as np


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mesh(name, verts, faces, mat=None, uv=None, soft=True, points=None, normals=None):
    """A mesh from arrays. `points` holds named colours, one per vertex."""
    me = bpy.data.meshes.new(name)
    verts, faces = np.asarray(verts, np.float32), np.asarray(faces, np.int32)
    n = faces.shape[1]
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, n, dtype=np.int32))
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32)[faces.ravel()].ravel())
    for key, values in (points or {}).items():
        values = np.asarray(values, np.float32)
        attribute = me.color_attributes.new(key, "FLOAT_COLOR", "POINT")
        attribute.data.foreach_set("color", np.concatenate([values, np.ones((len(values), 4 - values.shape[1]), np.float32)], 1).ravel())
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.full(len(faces), soft))
    if mat:
        me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def quads(rows, columns, flip=False):
    """Faces of a sheet of rows x columns points."""
    i = np.arange(rows * columns).reshape(rows, columns)
    f = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    return f[:, ::-1] if flip else f


def boxes(items, mat, name="boxes", uv=False):
    """Many boxes in one mesh: (centre, half size, turn about z)."""
    corner = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float)
    face = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    v, f = [], []
    for i, (c, h, a) in enumerate(items):
        p = corner * h
        ca, sa = math.cos(a), math.sin(a)
        v.append(np.stack([p[:, 0] * ca - p[:, 1] * sa, p[:, 0] * sa + p[:, 1] * ca, p[:, 2]], -1) + c)
        f.append(face + i * 8)
    return mesh(name, np.concatenate(v), np.concatenate(f), mat, soft=False) if items else None


class Nodes:
    wet = False  # whether it rains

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
            self.t.links.new(v.outputs[2] if v.bl_idname == "ShaderNodeMix" else v.outputs[0], n.inputs[k])
        else:
            n.inputs[k].default_value = v

    def pbr(self, **kw):
        for k, v in kw.items():
            self.set(self.b, k.replace("_", " "), v)
        return self.mat

    def film(self, rough=0.2, normal=None, amount=1.0):
        """A skin of water over whatever the material is."""
        kw = {"Coat_Weight": amount, "Coat_Roughness": rough, "Coat_IOR": 1.33}
        if normal is not None:
            kw["Coat_Normal"] = normal
        return self.pbr(**kw)

    def ramp(self, fac, stops):
        n = self.add("ShaderNodeValToRGB", {"Fac": fac})
        e = n.color_ramp.elements
        while len(e) > 1:
            e.remove(e[0])
        grey = lambda c: (c, c, c, 1) if isinstance(c, (int, float)) else (*c, 1)
        e[0].position, e[0].color = stops[0][0], grey(stops[0][1])
        for p, c in stops[1:]:
            e.new(p).color = grey(c)
        return n.outputs[0]

    def noise(self, vec, scale, detail=5, rough=0.55):
        return self.add("ShaderNodeTexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough}).outputs[0]

    def math(self, op, a, b=0.0, c=None, clamp=False):
        n = self.add("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b) if c is None else (a, b, c)):
            self.set(n, i, v)
        return n.outputs[0]

    def mix(self, fac, a, b, how="MIX"):
        n = self.add("ShaderNodeMix", data_type="RGBA", blend_type=how)
        for key, v in ((0, fac), (6, a), (7, b)):
            self.set(n, key, (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v)
        return n.outputs[2]

    def position(self):
        return self.add("ShaderNodeNewGeometry").outputs["Position"]

    def uv(self):
        return self.add("ShaderNodeUVMap", uv_map="UVMap").outputs[0]

    def scaled(self, vec, x, y, z=1.0, turn=0.0):
        return self.add("ShaderNodeMapping", {"Vector": vec, "Scale": (x, y, z), "Rotation": (0, 0, turn)}).outputs[0]

    def split(self, vec):
        return self.add("ShaderNodeSeparateXYZ", {"Vector": vec}).outputs

    def point(self, name):
        return self.add("ShaderNodeAttribute", attribute_name=name).outputs["Color"]

    def image(self, path, vec, data=False, extend="REPEAT"):
        n = self.add("ShaderNodeTexImage", {"Vector": vec}, extension=extend)
        n.image = bpy.data.images.load(path, check_existing=True)
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        return n

    def bump(self, height, strength=0.5, distance=0.02):
        return self.add("ShaderNodeBump", {"Height": height, "Strength": strength, "Distance": distance}).outputs[0]


def flat(name, colour, rough=0.6, metal=0.0, emit=None, power=0.0, **kw):
    n = Nodes(name)
    n.pbr(Base_Color=(*colour, 1), Roughness=rough, Metallic=metal, **kw)
    if emit:
        n.pbr(Emission_Color=(*emit, 1), Emission_Strength=power)
    return n.mat


def lit(mat, power):
    """How strongly a material shines."""
    mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = power
