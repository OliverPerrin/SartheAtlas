"""Ambient occlusion, raw export for pack.mjs and preview renders."""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Vector

# name: (colour, metallic, roughness, extras) for preview renders only; the app
# has its own table in src/three/modelMaterials.ts.
LOOKS = {
    "shell": ((0.7, 0.72, 0.74), 0.0, 0.28, {"coat": 1}),
    "glass": ((0.012, 0.016, 0.018), 0.0, 0.04, {}),
    "frit": ((0.006, 0.006, 0.007), 0.0, 0.12, {}),
    "trim": ((0.018, 0.019, 0.021), 0.0, 0.5, {}),
    "carbon": ((0.02, 0.021, 0.023), 0.1, 0.32, {"coat": 0.6}),
    "dark": ((0.005, 0.005, 0.006), 0.0, 0.9, {}),
    "mesh": ((0.02, 0.021, 0.023), 0.2, 0.6, {}),
    "chrome": ((0.62, 0.64, 0.66), 1.0, 0.18, {}),
    "steel": ((0.45, 0.46, 0.48), 1.0, 0.34, {}),
    "alloy": ((0.5, 0.51, 0.52), 1.0, 0.42, {}),
    "cast": ((0.3, 0.31, 0.32), 0.8, 0.62, {}),
    "magnesium": ((0.2, 0.19, 0.16), 0.7, 0.6, {}),
    "titanium": ((0.36, 0.31, 0.27), 1.0, 0.36, {}),
    "exhaust": ((0.42, 0.3, 0.2), 1.0, 0.35, {}),
    "inconel": ((0.26, 0.15, 0.09), 1.0, 0.4, {}),
    "goldfoil": ((0.7, 0.42, 0.08), 1.0, 0.38, {}),
    "anodised_black": ((0.012, 0.013, 0.015), 0.9, 0.35, {}),
    "silicone_black": ((0.009, 0.009, 0.01), 0.0, 0.42, {}),
    "braid": ((0.11, 0.12, 0.13), 0.6, 0.55, {}),
    "heads": ((0.4, 0.018, 0.012), 0.0, 0.5, {}),
    "wire": ((0.02, 0.021, 0.023), 0.0, 0.6, {}),
    "water": ((0.03, 0.2, 0.6), 0.0, 0.4, {}),
    "cutface": ((0.5, 0.02, 0.015), 0.0, 0.5, {}),
    "hv": ((0.85, 0.19, 0.01), 0.0, 0.42, {}),
    "board": ((0.33, 0.18, 0.06), 0.0, 0.85, {}),
    "suede": ((0.01, 0.01, 0.012), 0.0, 1.0, {}),
    "kevlar": ((0.45, 0.3, 0.05), 0.0, 0.5, {}),
    "green": ((0.01, 0.3, 0.06), 0.0, 0.45, {}),
    "blue": ((0.01, 0.09, 0.5), 0.0, 0.45, {}),
    "fins": ((0.09, 0.095, 0.1), 0.7, 0.55, {}),
    "led_green": ((0.02, 0.5, 0.05), 0.0, 0.3, {"emit": (0.05, 1.0, 0.1), "power": 1}),
    "led_red": ((0.5, 0.02, 0.02), 0.0, 0.3, {"emit": (1.0, 0.03, 0.03), "power": 1}),
    "led_blue": ((0.02, 0.1, 0.6), 0.0, 0.3, {"emit": (0.05, 0.2, 1.0), "power": 1}),
    "gold": ((0.72, 0.5, 0.16), 1.0, 0.36, {}),
    "foil": ((0.68, 0.69, 0.7), 1.0, 0.4, {}),
    "anodised_blue": ((0.02, 0.09, 0.5), 0.9, 0.3, {}),
    "anodised_red": ((0.5, 0.03, 0.03), 0.9, 0.3, {}),
    "silicone_blue": ((0.01, 0.05, 0.42), 0.0, 0.4, {}),
    "rubber": ((0.014, 0.014, 0.015), 0.0, 0.8, {}),
    "plastic": ((0.02, 0.021, 0.023), 0.0, 0.45, {}),
    "white": ((0.65, 0.66, 0.66), 0.0, 0.4, {}),
    "red": ((0.55, 0.02, 0.02), 0.0, 0.4, {}),
    "yellow": ((0.75, 0.5, 0.02), 0.0, 0.4, {}),
    "orange": ((0.8, 0.22, 0.02), 0.0, 0.4, {}),
    "lens": ((0.5, 0.55, 0.6), 0.0, 0.03, {"alpha": 0.16}),
    "lamp_black": ((0.01, 0.01, 0.012), 0.1, 0.3, {}),
    "reflector": ((0.75, 0.77, 0.8), 1.0, 0.12, {}),
    "lamp_front": ((0.9, 0.95, 1.0), 0.0, 0.2, {"emit": (0.85, 0.93, 1.0), "power": 3}),
    "lamp_rear": ((0.6, 0.01, 0.02), 0.0, 0.2, {"emit": (1.0, 0.02, 0.03), "power": 1.4}),
    "lens_rear": ((0.12, 0.004, 0.006), 0.0, 0.08, {}),
    "amber": ((0.9, 0.45, 0.05), 0.0, 0.3, {"emit": (1.0, 0.5, 0.05), "power": 0.6}),
    "rim": ((0.2, 0.17, 0.14), 0.9, 0.3, {}),
    "rim_dark": ((0.05, 0.05, 0.053), 0.8, 0.4, {}),
    "nut": ((0.45, 0.02, 0.02), 0.9, 0.3, {}),
    "caliper": ((0.35, 0.02, 0.02), 0.2, 0.35, {"coat": 0.6}),
    "pad": ((0.09, 0.085, 0.08), 0.0, 0.8, {}),
    "bell": ((0.06, 0.06, 0.065), 0.8, 0.4, {}),
    "carbon_disc": ((0.045, 0.045, 0.047), 0.3, 0.5, {}),
    "tyre": ((0.012, 0.012, 0.013), 0.0, 0.75, {}),
    "sidewall": ((0.014, 0.014, 0.015), 0.0, 0.7, {}),
    "disc": ((0.32, 0.32, 0.33), 1.0, 0.38, {}),
    "fabric": ((0.02, 0.02, 0.022), 0.0, 0.95, {}),
    "belt": ((0.55, 0.05, 0.03), 0.0, 0.8, {}),
    "screen": ((0.02, 0.05, 0.08), 0.0, 0.2, {"emit": (0.1, 0.3, 0.45), "power": 0.6}),
    "repeater": ((0.06, 0.05, 0.015), 0.0, 0.2, {"emit": (0.8, 0.6, 0.12), "power": 0.15}),
    "cage": ((0.55, 0.56, 0.57), 0.0, 0.4, {}),
    "ground": ((0.07, 0.07, 0.075), 0.0, 0.6, {}),
}


def material(name):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    base, metal, rough, extra = LOOKS.get(name, ((0.8, 0.0, 0.8), 0, 0.5, {}))
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*base, 1)
    b["Metallic"].default_value = metal
    b["Roughness"].default_value = rough
    if extra.get("coat"):
        b["Coat Weight"].default_value = extra["coat"]
        b["Coat Roughness"].default_value = 0.05
    if extra.get("emit"):
        b["Emission Color"].default_value = (*extra["emit"], 1)
        b["Emission Strength"].default_value = extra["power"]
    if extra.get("alpha"):
        b["Alpha"].default_value = extra["alpha"]
        mat.surface_render_method = "BLENDED"
    return mat


def objects(groups):
    """Blender objects from finished arrays, one per (part, material)."""
    out = {}
    for (part, name), g in groups.items():
        me = bpy.data.meshes.new(f"{part}/{name}")
        p = g["p"]
        n, t = len(p), len(g["i"])
        me.vertices.add(n)
        me.vertices.foreach_set("co", np.stack([p[:, 0], -p[:, 2], p[:, 1]], -1).astype(np.float32).ravel())
        me.loops.add(t * 3)
        me.loops.foreach_set("vertex_index", g["i"].ravel().astype(np.int32))
        me.polygons.add(t)
        me.polygons.foreach_set("loop_start", np.arange(0, t * 3, 3, dtype=np.int32))
        me.update(calc_edges=True)
        me.validate()
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        nn = g["n"]
        me.normals_split_custom_set_from_vertices(np.stack([nn[:, 0], -nn[:, 2], nn[:, 1]], -1).tolist())
        me.materials.append(material(name))
        obj = bpy.data.objects.new(f"{part}/{name}", me)
        bpy.context.scene.collection.objects.link(obj)
        out[part, name] = obj
    return out


NO_AO = {"glass", "lens", "lamp_front", "lamp_rear", "amber", "screen", "repeater", "number", "led_green", "led_red", "led_blue"}


def bake_all(groups):
    """Occlusion for the car, and for one wheel and brake standing alone."""
    loose = {k: v for k, v in groups.items() if k[0] in ("wheel", "brakes")}
    bake_ao({k: v for k, v in groups.items() if k not in loose})
    for part in ("wheel", "brakes"):
        some = {k: v for k, v in loose.items() if k[0] == part}
        if some:
            bake_ao(some, distance=0.15, ground=False)


def bake_inside(groups):
    """Occlusion for the cabin and machinery, each lot baked apart from what it is
    later drawn without: opened castings, their contents, and neighbours."""
    lots = {}
    for key in groups:
        part = key[0]
        lot = "cabin" if part.split(".")[0] in ("chassis", "cockpit") else "drive" if part.split(".")[0] in ("engine", "gearbox") and not part.endswith((".core", ".cut")) else part
        lots.setdefault(lot, {})[key] = groups[key]
    for lot, some in lots.items():
        bake_ao(some, distance=0.3 if lot == "cabin" else 0.14, samples=16, ground=False, floor=0.22)


def bake_ao(groups, distance=0.45, samples=24, ground=True, floor=0.3):
    """Adds "ao" (0..1 per vertex): open surfaces 1, creases and cavities dark."""
    scene = bpy.context.scene
    objs = objects({k: v for k, v in groups.items() if k[1] not in ("glass", "lens")})
    if ground:
        me = bpy.data.meshes.new("ground")
        me.from_pydata([(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [], [(0, 1, 2, 3)])
        plane = bpy.data.objects.new("ground", me)
        scene.collection.objects.link(plane)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.device = "CPU"
    scene.world = scene.world or bpy.data.worlds.new("w")
    scene.world.light_settings.distance = distance
    scene.render.bake.target = "VERTEX_COLORS"
    scene.render.bake.use_clear = True
    todo = [(k, o) for k, o in objs.items() if k[1] not in NO_AO]
    bpy.ops.object.select_all(action="DESELECT")
    for _, o in todo:
        attr = o.data.color_attributes.new("ao", "FLOAT_COLOR", "POINT")
        o.data.color_attributes.active_color = attr
        o.data.color_attributes.render_color_index = 0
        o.select_set(True)
    bpy.context.view_layer.objects.active = todo[0][1]
    bpy.ops.object.bake(type="AO")
    for k, o in todo:
        c = np.empty(len(o.data.vertices) * 4, np.float32)
        o.data.color_attributes["ao"].data.foreach_get("color", c)
        a = c.reshape(-1, 4)[:, 0]
        groups[k]["ao"] = np.clip(floor + (1 - floor) * np.minimum(1, a * 1.08) ** 0.9, 0, 1)
    for o in objs.values():
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
    if ground:
        bpy.data.objects.remove(plane)
    return groups


def lighten(groups, ratios, default=0.25):
    """Decimated copy of the groups for the distant model."""
    out = {}
    for key, obj in objects(groups).items():
        ratio = ratios.get(key[1], default)
        n = len(obj.data.polygons)
        if ratio <= 0 or n < 40:
            if ratio > 0:
                out[key] = groups[key]
            bpy.data.objects.remove(obj)
            continue
        weld = obj.modifiers.new("w", "WELD")
        weld.merge_threshold = 0.0004
        dec = obj.modifiers.new("d", "DECIMATE")
        dec.ratio = ratio
        me = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(obj)
        src = groups[key]
        from mathutils.kdtree import KDTree

        kd = KDTree(len(src["p"]))
        for i, p in enumerate(src["p"]):
            kd.insert(p, i)
        kd.balance()
        me.calc_loop_triangles()
        tri = np.array([t.vertices for t in me.loop_triangles], np.int32).reshape(-1, 3)
        pos = np.array([(v.co.x, v.co.z, -v.co.y) for v in me.vertices], np.float32)
        near = np.array([kd.find(p)[1] for p in pos], np.int32)
        out[key] = {"p": pos, "i": tri, **{k: src[k][near] for k in ("n", "uv", "ao") if k in src}}
        # The two halves of the livery meet on the centreline: split it there.
        if key[1] == "shell":
            out[key] = _split_centre(out[key])
    return out


def _split_centre(g):
    side = g["p"][g["i"]].mean(1)[:, 2] >= 0
    parts = []
    for flag in (True, False):
        tri = g["i"][side == flag]
        used, inv = np.unique(tri, return_inverse=True)
        d = {k: g[k][used].copy() for k in ("p", "n", "uv", "ao") if k in g}
        wrong = (d["uv"][:, 1] > 0.5) == flag
        # Right (1 - t, v/2) and left (t, 0.5 + v/2) are the same point seen from either side.
        d["uv"][wrong, 0] = 1 - d["uv"][wrong, 0]
        d["uv"][wrong, 1] += -0.5 if flag else 0.5
        d["i"] = inv.reshape(-1, 3)
        parts.append(d)
    base = len(parts[0]["p"])
    return {**{k: np.concatenate([parts[0][k], parts[1][k]]) for k in parts[0] if k != "i"}, "i": np.concatenate([parts[0]["i"], parts[1]["i"] + base])}


def save(groups, path, marks=None):
    """Raw arrays plus a JSON index; pack.mjs turns them into a GLB. `marks` are
    points the app's labels lead to."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    head = []
    blob = bytearray()

    def put(a, kind):
        off = len(blob)
        blob.extend(np.ascontiguousarray(a, kind).tobytes())
        return [off, int(a.size)]

    tris = 0
    for (part, name), g in sorted(groups.items()):
        ao = g.get("ao", np.ones(len(g["p"]), np.float32))
        head.append({"name": f"{part}/{name}", "position": put(g["p"], np.float32), "normal": put(g["n"], np.float32), "uv": put(g["uv"], np.float32), "ao": put(ao, np.float32), "index": put(g["i"], np.uint32)})
        tris += len(g["i"])
    with open(path + ".bin", "wb") as f:
        f.write(blob)
    with open(path + ".json", "w") as f:
        json.dump({"groups": head, "marks": marks or {}}, f)
    print(f"{os.path.basename(path)}: {tris} triangles in {len(head)} groups")


def stand(groups, spec):
    """For previews: the single wheel and brake copied to the four corners."""
    out = {k: v for k, v in groups.items() if k[0] not in ("wheel", "brakes")}
    x0 = spec["L"] / 2
    for (part, name), g in groups.items():
        if part not in ("wheel", "brakes"):
            continue
        copies = []
        for s in spec["axles"]:
            for side in (1, -1):
                p, n, uv = g["p"].copy(), g["n"].copy(), g["uv"]
                i = g["i"]
                if side < 0:
                    # Mirrored, as a left-hand wheel is.
                    p[:, 2] *= -1
                    n[:, 2] *= -1
                    i = i[:, ::-1]
                    if name == "sidewall":  # so the maker's name still reads
                        uv = np.stack([1 - uv[:, 0], uv[:, 1]], 1)
                p += np.array([x0 - s, spec["wheel"][0], side * spec["wheel"][1]], np.float32)
                copies.append({"p": p, "n": n, "uv": uv, "i": i})
        base = np.cumsum([0] + [len(c["p"]) for c in copies])
        out[part, name] = {k: np.concatenate([c[k] for c in copies]) for k in ("p", "n", "uv")}
        out[part, name]["i"] = np.concatenate([c["i"] + b for c, b in zip(copies, base)])
    return out


VIEWS = {
    "f34": ((7.4, -6.4, 1.6), 30, (0, 0, 0.5)),
    "r34": ((-7.4, -6.2, 1.9), 30, (0, 0, 0.5)),
    "side": ((0, -22, 0.75), 13.5, (0, 0, 0.62)),
    "front": ((22, 0, 0.75), 7.2, (0, 0, 0.62)),
    "rear": ((-22, 0, 0.75), 7.2, (0, 0, 0.62)),
    "top": ((0, 0, 24), 12.6, (0, 0, 0)),
    "hi": ((5.6, -4.8, 4.2), 32, (0.1, 0, 0.4)),
    "nose": ((5.4, -2.6, 1.15), 26, (1.5, -0.2, 0.5)),
    "tail": ((-5.6, -2.6, 1.3), 26, (-1.6, -0.2, 0.6)),
}


def render(groups, out_dir, views, size=(1200, 750), ground=True, lights=1.0):
    scene = bpy.context.scene
    objs = objects(groups)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = 24
    try:
        scene.eevee.use_raytracing = True
    except AttributeError:
        pass
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    w = bpy.data.worlds.new("studio")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.45, 0.5, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.5
    scene.world = w
    if ground:
        me = bpy.data.meshes.new("g")
        me.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(material("ground"))
        scene.collection.objects.link(bpy.data.objects.new("g", me))
    for loc, energy, sx, sy in (((1, -5.5, 4.4), 520, 7, 1.6), ((0, 0, 6.5), 620, 7, 2.2), ((-3, 6, 3.6), 420, 7, 1.4), ((7, -1, 3), 260, 3, 1.4), ((-7.5, -1, 3), 260, 3, 1.4)):
        light = bpy.data.lights.new("l", "AREA")
        light.shape = "RECTANGLE"
        light.energy, light.size, light.size_y = energy * lights, sx, sy
        o = bpy.data.objects.new("l", light)
        o.location = loc
        o.rotation_euler = (Vector((0, 0, 0.5)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(o)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.clip_end = 100
    cam.data.clip_start = 0.02
    scene.collection.objects.link(cam)
    scene.camera = cam
    os.makedirs(out_dir, exist_ok=True)
    for name in views:
        loc, fov, target = VIEWS[name] if isinstance(name, str) else name[1:]
        label = name if isinstance(name, str) else name[0]
        cam.location = loc
        cam.data.angle = math.radians(fov)
        d = Vector(target) - Vector(loc)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler() if abs(d.normalized().z) < 0.999 else (0, 0, 0)
        scene.render.filepath = os.path.join(out_dir, f"{label}.png")
        bpy.ops.render.render(write_still=True)
    return objs
