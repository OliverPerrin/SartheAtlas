"""Path-traced stills of what is under each car's skin.

  Blender -b -P tools/blender/stills.py -- <out> <id>... [--views engine,cockpit] [--size 1920x1080] [--samples 96] [--detail 1.4]

The inside views stand exactly where the app's cameras do (layouts.mjs), so the
site can fade a still in over its live model. `engine` stands on its own.
Run layouts.mjs first; build.mjs does. Writes <out>/<id>-<view>.png.
"""
import importlib
import math
import os
import sys
import time

# Cycles fills the graphics memory with paths in flight; fewer leave room for the car.
os.environ.setdefault("CYCLES_CONCURRENT_STATES_MAX", str(2**20))

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
sys.dont_write_bytecode = True

import insides  # noqa: E402
from kit import output  # noqa: E402
from kit.build import Body, Kit, bl, reset  # noqa: E402
from kit.engine import Engine, part  # noqa: E402
from kit.finish import finished  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1 :]
opt = {}
while len(argv) > 2 and argv[-2].startswith("--"):
    opt[argv[-2][2:]] = argv[-1]
    argv = argv[:-2]
OUT, CARS = argv[0], argv[1:]
VIEWS = opt.get("views", "engine,powertrain,cockpit,pedals,running").split(",")
W, H = (int(v) for v in opt.get("size", "1920x1080").split("x"))
SAMPLES, DETAIL = int(opt.get("samples", "96")), float(opt.get("detail", "1.4"))
AFTER = opt.get("after", "")  # python to run before rendering, for trying things out
os.makedirs(OUT, exist_ok=True)

# How strong the lamps are for each view, against the engine on its stand.
LIGHT = {"cockpit": 0.75, "pedals": 0.6, "running": 0.62}
SECTION = (".core", ".cut")
INSIDE = ("chassis", "cockpit", "floor", "engine", "gearbox", "fuel", "hybrid", "cooling", "suspension", "brakes")


def shown(name, view):
    """Which parts are in the picture."""
    root = name.split(".")[0]
    if name.endswith(SECTION):
        return False
    if view == "engine":
        return root == "bench"
    if root == "bench":
        return False
    if root == "wheel":
        return view.startswith(("cockpit", "pedals"))
    return root in INSIDE


def mirrored(groups, gt):
    """Corner and sidepod parts are built on the right; the app draws the left."""
    out = {}
    for key, g in groups.items():
        out[key] = g
        root = key[0].split(".")[0]
        if root == "suspension" or (root == "cooling" and not gt):
            flip = np.array([1, 1, -1], np.float32)
            n = len(g["p"])
            out[key] = {"p": np.concatenate([g["p"], g["p"] * flip]), "n": np.concatenate([g["n"], g["n"] * flip]), "uv": np.concatenate([g["uv"], g["uv"]]), "i": np.concatenate([g["i"], g["i"][:, ::-1] + n])}
    return out


def bench(car, lay):
    """The engine by itself on a build stand, its pipes ending at their flanges."""
    k = Kit(car + ".bench", detail=DETAIL)
    e = lay["engine"]
    spec = dict(kind=e["config"], cylinders=e["cylinders"], angle=e["bankAngle"], **insides.CARS.get(car, {}).get("engine", {}))
    engine = Engine(k, {**spec, "tips": None, "cooler": None, "via": None})
    with part(k, "engine"):
        engine.build()
        x = engine.xs[len(engine.xs) // 2]
        low = -0.27
        for z in (0.165, -0.165):
            k.cyl((x, low + 0.03, z), (x, -0.062, z), 0.017, "anodised_black", n=20)
            k.box((x, low + 0.02, z), (engine.x1 * 2 + 0.16, 0.036, 0.036), "anodised_black", bevel=0.004)
            for q in (engine.x1 + 0.05, engine.x0 - 0.05):
                k.cyl((q, low - 0.004, z), (q, low + 0.004, z), 0.024, "rubber", n=20)
        for q in (engine.x1 + 0.02, engine.x0 - 0.02):
            k.box((q, low + 0.02, 0), (0.036, 0.034, 0.36), "anodised_black", bevel=0.004)
        # From the clutch housing flange down to the frame.
        for z in (0.1, -0.1):
            k.tube([(engine.x0 - 0.014, -0.02, z), (engine.x0 - 0.02, low + 0.03, z * 1.2)], 0.0125, "anodised_black", n=14)
    groups = {("bench" + p[6:], m): g for (p, m), g in k.finish().items() if not p.endswith(SECTION)}
    return groups, engine, low - 0.004


def area(name, at, look, size, power, colour=(1, 1, 1), spread=180):
    light = bpy.data.lights.new(name, "AREA")
    light.shape, light.size, light.size_y = "RECTANGLE", *size
    light.energy, light.color, light.spread = power, colour, math.radians(spread)
    o = bpy.data.objects.new(name, light)
    o.location = at
    o.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def studio(at, target, view, span):
    """Softboxes placed about the camera: a broad one overhead, a long strip behind
    the subject for its edges, and a weak fill. `span` is how big the subject is."""
    at, target = Vector(at), Vector(target)
    way = target - at
    way.z = 0
    way.normalize()
    side = Vector((-way.y, way.x, 0))
    up = Vector((0, 0, 1))
    s = span
    area("key", target - way * 0.5 * s + side * 1.1 * s + up * 1.9 * s, target, (1.7 * s, 1.1 * s), 150 * s * s, (1.0, 0.965, 0.92))
    area("top", target + way * 0.5 * s + up * 2.2 * s, target, (2.6 * s, 0.7 * s), 110 * s * s, (0.95, 0.975, 1.0))
    area("rim", target + way * 1.7 * s - side * 1.0 * s + up * 0.9 * s, target, (0.35 * s, 2.2 * s), 90 * s * s, (0.80, 0.89, 1.0))
    area("rim2", target + way * 1.2 * s + side * 1.9 * s + up * 0.7 * s, target, (0.3 * s, 1.8 * s), 55 * s * s, (1.0, 0.93, 0.85))
    area("fill", at - way * 0.6 * s - side * 1.4 * s + up * 0.5 * s, target, (1.6 * s, 1.2 * s), 26 * s * s, (0.9, 0.95, 1.0))


def ground(y, centre):
    """Dark painted concrete, a little polished."""
    from kit.finish import Finish

    me = bpy.data.meshes.new("ground")
    x, z = centre[0], centre[1]
    me.from_pydata([(x - 14, z - 14, y), (x + 14, z - 14, y), (x + 14, z + 14, y), (x - 14, z + 14, y)], [], [(0, 1, 2, 3)])
    n = Finish("floor paint")
    wear = n.smudge(1.6, 0.3, 0.75)
    c = n.mix(wear, (0.012, 0.013, 0.0145), (0.019, 0.0205, 0.0225))
    n.pbr(Base_Color=c, Roughness=n.math("ADD", 0.36, n.math("MULTIPLY", n.math("ADD", wear, n.grain(26, 5)), 0.14)), Normal=n.bump(n.grain(240, 3), 0.06, 0.001))
    me.materials.append(n.mat)
    o = bpy.data.objects.new("ground", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def setup():
    scene = bpy.context.scene
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except TypeError:
            continue
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            break
    scene.render.engine = "CYCLES"
    c, r = scene.cycles, scene.render
    c.device = "GPU"
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = SAMPLES, True, 0.02
    c.use_denoising, c.denoiser, c.denoising_use_gpu = True, "OPENIMAGEDENOISE", True
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 7, 3, 5
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 8
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    r.image_settings.file_format = "PNG"
    r.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = float(opt.get("exposure", "0"))
    world = bpy.data.worlds.new("studio")
    world.use_nodes = True
    nodes, wire = world.node_tree.nodes, world.node_tree.links.new
    room = nodes["Background"]
    room.inputs[0].default_value, room.inputs[1].default_value = (0.030, 0.036, 0.045, 1), 0.55
    # The room lights the car, but behind it the picture is simply dark.
    dark, seen, either = nodes.new("ShaderNodeBackground"), nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeMixShader")
    dark.inputs[0].default_value = (0.0012, 0.0013, 0.0016, 1)
    wire(seen.outputs["Is Camera Ray"], either.inputs[0])
    wire(room.outputs[0], either.inputs[1])
    wire(dark.outputs[0], either.inputs[2])
    wire(either.outputs[0], nodes["World Output"].inputs[0])
    scene.world = world
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    cam.data.sensor_fit = "VERTICAL"
    cam.data.clip_start, cam.data.clip_end = 0.012, 60
    cam.data.dof.use_dof = True
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, cam


for car in CARS:
    t = time.time()
    reset()
    module = importlib.import_module(f"models.{car}")
    lay = insides.layout(car)
    gt = lay["category"] == "LMGT3"
    groups = module.build(DETAIL)
    wanted = {k: v for k, v in groups.items() if shown(k[0], "cockpit")}
    wanted = output.stand(wanted, module.SPEC)
    wanted.update(mirrored(insides.build(car, module.SPEC, list(Body.last.exhausts), DETAIL), gt))
    stand, engine, low = bench(car, lay)
    wanted.update(stand)
    scene, cam = setup()
    objects = {}
    for key, g in wanted.items():
        o = output.objects({key: g})[key]
        o.data.materials.clear()
        o.data.materials.append(finished(key[1], gt, lay["tyres"]))
        if key[1] in ("screen", "sidewall"):
            tri = g["i"].ravel()
            o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", g["uv"][tri].astype(np.float32).ravel())
        objects[key] = o
    print(f"{car}: built in {time.time() - t:.0f} s", flush=True)
    for view in VIEWS:
        t = time.time()
        for (name, _), o in objects.items():
            o.hide_render = not shown(name, view)
        for o in [o for o in bpy.data.objects if o.type == "LIGHT" or o.name.startswith("ground")]:
            bpy.data.objects.remove(o)
        if view == "engine":
            # Three quarters from the front, close enough to read the castings.
            half = max(engine.x1 + 0.09, 0.27)
            high = max(p["p"][:, 1].max() for (name, _), p in stand.items() if name in ("bench", "bench.cover1", "bench.intake"))
            target = np.array([0.03, (high + low) / 2 + 0.015, 0.0])
            way = np.array([0.80, 0.40, 0.72])
            place = target + way / np.linalg.norm(way) * max(half * 4.95, (high - low) * 3.25)
            fov, floor, span = 24, low, 1.0
        else:
            c = lay["cameras"][view]
            place, target, fov, floor, span = np.array(c["position"]), np.array(c["target"]), c["fov"], 0.0, 1.9 if view in ("powertrain", "running") else 1.5
        eye, look = bl(*map(float, place)), bl(*map(float, target))
        ground(floor, (look.x, look.y))
        studio(eye, look, view, span)
        for o in bpy.data.objects:
            if o.type == "LIGHT":
                o.data.energy *= LIGHT.get(view, 1)
        if view.startswith("pedals"):
            # The footwell is a cave: an inspection lamp just above the lens.
            area("lamp", eye + Vector((0, 0, 0.05)), look, (0.16, 0.05), 2.4 if gt else 4.5, (1.0, 0.95, 0.88))
        cam.location = eye
        cam.rotation_euler = (look - eye).to_track_quat("-Z", "Y").to_euler()
        cam.data.angle_y = math.radians(fov)
        cam.data.dof.focus_distance = (look - eye).length * 0.97
        cam.data.dof.aperture_fstop = 11 if view != "engine" else 9
        if AFTER:
            exec(AFTER)
        scene.render.filepath = os.path.join(OUT, f"{car}-{view}.png")
        bpy.ops.render.render(write_still=True)
        print(f"STILL {car} {view} {time.time() - t:.0f} s", flush=True)
