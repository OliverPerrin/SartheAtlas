"""Studio pictures of the cars, for every page that names one.

  Blender -b --factory-startup -P tools/film/portraits.py -- <cars> <out> ferrari-50 [more...]
      [--views front,side,wide] [--samples 64] [--scale 1]

<cars> holds the cars saved by export-car.js. `front` and `wide` stand in the dark with
their own light on the floor, so they need no frame on a black page; `side` has no
background at all and shows every car at one scale. Pictures that exist are skipped.
"""
import math
import os
import sys
import time

os.environ.setdefault("CYCLES_CONCURRENT_STATES_MAX", str(2**20))

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dress  # noqa: E402
from shade import Nodes  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1 :]
opt = {}
while len(argv) > 2 and argv[-2].startswith("--"):
    opt[argv[-2][2:]] = argv[-1]
    argv = argv[:-2]
CARS, OUT, names = argv[0], argv[1], argv[2:]
VIEWS = opt.get("views", "front,side").split(",")
SCALE, SAMPLES = float(opt.get("scale", "1")), int(opt.get("samples", "64"))
os.makedirs(OUT, exist_ok=True)

# view: size, where the camera stands, what it looks at, lens
VIEW = {
    "front": ((1280, 800), (7.6, -5.0, 1.30), (0.05, 0.0, 0.50), 60),
    "wide": ((2560, 1100), (8.6, -6.0, 1.02), (0.0, 0.0, 0.52), 62),
    "side": ((1280, 380), (0.0, -30.0, 0.95), (0.0, 0.0, 0.60), 196),
}


def area(name, at, look, size, power, colour=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", size[0], size[1], power, colour
    o = bpy.data.objects.new(name, d)
    o.location = at
    o.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    o.visible_camera = False
    return o


def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    world = bpy.data.worlds.new("dark")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.0016, 0.0018, 0.0022, 1)
    n = Nodes("floor")
    # Polished concrete: it holds the car's reflection close to the wheels and loses it further out.
    n.pbr(Base_Color=(0.011, 0.0112, 0.012, 1), Roughness=n.ramp(n.noise(n.position(), 1.6, 6, 0.6), [(0.3, 0.17), (0.7, 0.27)]), Specular_IOR_Level=0.34)
    bpy.ops.mesh.primitive_plane_add(size=160)
    floor = bpy.context.object
    floor.data.materials.append(n.mat)
    lamps = [
        area("ceiling", (-0.3, 0.7, 4.3), (0, 0, 0.3), (7.4, 1.5), 330),
        area("edge", (0.0, 4.6, 2.5), (0, 0, 0.7), (8.5, 0.55), 330, (0.90, 0.95, 1.0)),
        area("flank", (0.6, -5.6, 2.9), (0.0, 0, 0.55), (8.0, 0.42), 210, (1.0, 0.97, 0.93)),
        area("nose", (3.9, 0.3, 4.4), (2.2, 0, 0.4), (0.8, 3.4), 120, (1.0, 0.97, 0.93)),
    ]
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "METAL"
    r, c = scene.render, scene.cycles
    r.engine, c.device, c.samples = "CYCLES", "GPU", SAMPLES
    c.use_adaptive_sampling, c.adaptive_threshold = True, 0.015
    c.use_denoising, c.denoiser, c.denoising_use_gpu = True, "OPENIMAGEDENOISE", True
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 7, 3, 4, 16
    c.sample_clamp_indirect, c.caustics_reflective, c.caustics_refractive = 12, False, False
    scene.view_settings.view_transform, scene.view_settings.look = "AgX", "AgX - Punchy"
    r.image_settings.file_format, r.image_settings.color_depth = "PNG", "8"
    cam = bpy.data.cameras.new("camera")
    eye = bpy.data.objects.new("camera", cam)
    scene.collection.objects.link(eye)
    scene.camera = eye
    return scene, eye, floor, lamps


for name in names:
    todo = [v for v in VIEWS if not os.path.exists(f"{OUT}/{name}-{v}.png")]
    if not todo:
        continue
    scene, eye, floor, lamps = studio()
    car = dress.Car(f"{CARS}/{name}.glb", name)
    car.place()
    for lamp, power in car.beams:
        lamp.energy = 0
    for part, power in (("lamp_front", 26), ("lamp_rear", 9), ("amber", 0), ("carbon_disc", 0)):
        for socket in car.lamps.get(part, []):
            socket.default_value = power
    for view in todo:
        t0 = time.time()
        (w, h), at, look, lens = VIEW[view]
        alone = view == "side"
        eye.location = at
        eye.rotation_euler = (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        eye.data.lens, eye.data.clip_end = lens, 400
        floor.visible_camera = not alone
        scene.render.film_transparent = alone
        scene.view_settings.exposure = 0.9 if alone else 0.55
        scene.render.image_settings.color_mode = "RGBA" if alone else "RGB"
        scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = int(w * SCALE), int(h * SCALE), 100
        scene.render.filepath = f"{OUT}/{name}-{view}.part.png"
        bpy.ops.render.render(write_still=True)
        os.replace(scene.render.filepath, f"{OUT}/{name}-{view}.png")
        print("PICTURE", name, view, f"{time.time() - t0:.1f}s", flush=True)
