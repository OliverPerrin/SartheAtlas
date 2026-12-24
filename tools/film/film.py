"""The home page's race film: one lap of the clock in nine shots.

Every shot stands at a real place on the circuit, in the light of its own hours.
The cars run at the speeds of the site's lap model. Frames are saved as light
(EXR, with distance), so that grade.py can set exposure and haze afterwards.

  Blender -b --factory-startup -P tools/film/film.py -- <assets> <out>
      --shot pits|chicane|... [--tall] [--scale 0.5] [--samples 48]
      [--frames 0,53,107 | --from 0 --to 108] [--still 2.2]
      [--rear]    what the onboard car's mirror shows, small, for dials.py

<assets> holds laps.json, cars/, photo/, tex/, trees.blend and font.ttf: see README.md.
"""
import json
import math
import os
import sys
import time

# Cycles fills the graphics memory with paths in flight; a million is as fast, and leaves the Mac usable.
os.environ.setdefault("CYCLES_CONCURRENT_STATES_MAX", str(2**20))

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cockpit  # noqa: E402
import dress  # noqa: E402
import drive  # noqa: E402
import driver  # noqa: E402
import people  # noqa: E402
import place  # noqa: E402
import shade  # noqa: E402
import wet  # noqa: E402
from shade import smooth  # noqa: E402
from shots import FPS, SECONDS, SHOTS  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1 :]
ASSETS, OUT = argv[0], argv[1]


def opt(name, default=None):
    return argv[argv.index("--" + name) + 1] if "--" + name in argv else default


TALL = "--tall" in argv
SCALE, SAMPLES = float(opt("scale", "1")), int(opt("samples", "48"))
SHOT = SHOTS[opt("shot")]
REAR = "--rear" in argv
if REAR:
    # From the small camera on the roof: the car is a car again, and nobody sits in it.
    turned = lambda v, k, t: (v.inside(0, k, *cockpit.REAR), v.inside(0, k, cockpit.REAR.x - 10, 0, cockpit.REAR.z - 10 * math.tan(cockpit.DOWN)), cockpit.REAR_LENS * 20.25 / 36 * 720 / 176, 9.0)
    SHOT = {**{k: v for k, v in SHOT.items() if k != "cockpit"}, "camera": turned, "stop": 90, "shake": 0.3}
SECONDS = SHOT.get("seconds", SECONDS)
FRAMES = round(FPS * SECONDS)
shade.Nodes.wet = "rain" in SHOT
START = SHOT.get("start", 0)  # frames of the action that pass before the film cuts to it
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
COL = scene.collection
circuit = place.Circuit(f"{HERE}/../../public/data/twin", f"{ASSETS}/photo")
LAPS = json.load(open(f"{ASSETS}/laps.json"))
tex = f"{ASSETS}/tex"


line = drive.Line(circuit, LAPS, place.between, place.soften)
seconds = (np.arange(-1, START + FRAMES + 1)) / FPS  # one spare frame at each end, for blur


# ---------------------------------------------------------------- the scene
centre = SHOT["eyes"]
eye_xy = [circuit.spot(s, 0)[0][:2] for s in centre]
road = place.Road(circuit, tex, SHOT["road"][0], SHOT["road"][1], centre, lambda s: line.off(s)[0], fine=SHOT.get("fine", 140))
place.land(circuit, tex, eye_xy, SHOT.get("land", 1400))
houses = place.buildings(circuit, eye_xy, SHOT.get("houses", 700))

garage, field = {}, []
for i, (file, cls, start, lane) in enumerate(SHOT["cars"]):
    if file not in garage:
        garage[file] = dress.Car(f"{ASSETS}/cars/{file}.glb", file)
    car = garage[file]
    field.append((car.place(), drive.Ride(line, cls, start, lane, seconds, car.hubs, i, SHOT.get("room", 1.05), SHOT.get("pace", 1.0), slide=SHOT.get("slide", 0.0))))
    r = field[-1][1]
    print(f"CAR {file} {r.v.min() * 3.6:.0f}-{r.v.max() * 3.6:.0f} km/h, {abs(r.side).max():.1f} g, kerb {r.kerbs * 1000:.0f} mm", flush=True)


def curve(o, path, values, frames, action):
    """One animated channel, straight between frames."""
    for k in range(values.shape[1]):
        c = action.fcurve_ensure_for_datablock(o, path, index=k)
        c.keyframe_points.add(len(frames))
        c.keyframe_points.foreach_set("co", np.stack([frames, values[:, k]], -1).ravel())
        c.keyframe_points.foreach_set("interpolation", np.ones(len(frames), np.int32))
        c.update()


frames = np.arange(-1, START + FRAMES + 1).astype(float)


def moving(o):
    action = bpy.data.actions.new(o.name)
    o.animation_data_create().action = action
    return action


def animate(o, matrices):
    o.rotation_mode = "QUATERNION"
    q = [m.to_quaternion() for m in matrices]
    for a, b in zip(q, q[1:]):
        if a.dot(b) < 0:
            b.negate()
    action = moving(o)
    curve(o, "location", np.array([m.to_translation() for m in matrices]), frames, action)
    curve(o, "rotation_quaternion", np.array(q), frames, action)


for (body, wheels), r in field:
    animate(body, [
        Matrix.Translation(p) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(pitch, 4, "Y") @ Matrix.Rotation(roll, 4, "X")
        for p, turn, pitch, roll in zip(r.p, r.turn, r.pitch, r.roll)
    ])
    for o, w, turning in wheels:
        # Angles, not quaternions: at speed a wheel turns more than once between two frames.
        o.rotation_mode = "XYZ"
        action = moving(o)
        hub = np.tile(np.array(o.location), (len(frames), 1))
        hub[:, 2] += r.gap[w]
        curve(o, "location", hub, frames, action)
        still = np.zeros(len(frames))
        curve(o, "rotation_euler", np.stack([still, r.spin[w] if turning else still, r.steer if w < 2 else still], -1), frames, action)
        o.cycles.use_motion_blur = True
        o.cycles.motion_steps = 5 if turning else 1

# ---------------------------------------------------------------- the camera
cam = bpy.data.cameras.new("camera")
eye = bpy.data.objects.new("camera", cam)
COL.objects.link(eye)
scene.camera = eye
W, H = (720, 176) if REAR else (1080, 1920) if TALL else (2560, 1440)
cam.sensor_fit = "VERTICAL"
cam.sensor_height = 20.25
cam.clip_start, cam.clip_end = 0.08, 20000
cam.dof.use_dof = True


class View:
    """What a shot's camera may ask about."""

    circuit, line, tall = circuit, line, TALL

    def __init__(self):
        self.cars = [r for _, r in field]

    def spot(self, s, o, up=0.0):
        return Vector(circuit.spot(s, o)[0]) + Vector((0, 0, up))

    def car(self, i, k, ahead=0.0, right=0.0, up=0.6):
        """A point fixed to a car at frame index k."""
        r = self.cars[i]
        a = r.turn[k]
        return Vector(r.p[k]) + Vector((math.cos(a) * ahead + math.sin(a) * right, math.sin(a) * ahead - math.cos(a) * right, up))

    def inside(self, i, k, ahead=0.0, right=0.0, up=0.6):
        """A point on the car itself, springs and all."""
        r = self.cars[i]
        turn = Matrix.Rotation(r.turn[k], 4, "Z") @ Matrix.Rotation(r.pitch[k], 4, "Y") @ Matrix.Rotation(r.roll[k], 4, "X")
        return Vector(r.p[k]) + turn @ Vector((ahead, -right, up))

    def behind(self, s, side, by):
        """A place `by` metres behind the rail, and the turn that faces the road from there."""
        spot = circuit.spot(s, side * (extras.rail(s, side) + by))[0]
        return tuple(spot), extras.heading(s) + side * math.pi / 2

    def glide(self, i, k, ahead=0.0, right=0.0, up=0.6):
        """A point on the car's path: a camera there moves with the car, not with its springs."""
        return Vector(self.cars[i].glide(k, ahead, right, up))


view = View()
matrices, lenses, focus = [], [], []
hand = np.random.default_rng(5).normal(size=(3, len(seconds) + 80))
hand = np.stack([0.8 * drive.run_soft(h, 9) * 5.6 + 0.2 * drive.run_soft(h, 1.6) * 2.4 for h in hand])[:, 40:-40]
seen = [SHOT["camera"](view, k, t / SECONDS) for k, t in enumerate(seconds)]
if "chase" in SHOT:
    # Somebody holds this camera: the pan comes a little after the car, and the focus later still.
    seen = drive.chase(seen, 1 / FPS, SHOT["chase"], SHOT.get("late", 0.0))
for k, (at, look, lens, sharp) in enumerate(seen):
    shake = SHOT.get("shake", 1.0) / max(lens, 20) * 0.055
    jitter = Vector(hand[:, k])
    way = (look - at).normalized() + jitter * shake
    stand = way.to_track_quat("-Z", "Y").to_matrix().to_4x4()
    if "mount" in SHOT or "rides" in SHOT:
        # A camera on a car leans with it.
        stand = Matrix.Rotation(view.cars[SHOT.get("mount", SHOT.get("rides"))].roll[k], 4, way) @ stand
    matrices.append(Matrix.Translation(at) @ stand)
    lenses.append(lens)
    focus.append((sharp - at).length if isinstance(sharp, Vector) else sharp)
animate(eye, matrices)
# What sound.py needs to know: where everything is, how fast, and who is on the brakes.
places = lambda rows: [[round(float(x), 3) for x in np.atleast_1d(row)] for row in rows][1 + START : -1]
json.dump({
    "shot": SHOT["name"], "fps": FPS, "rain": "rain" in SHOT, "replay": "replay" in SHOT, "ears": SHOT["ears"] if "ears" in SHOT else "onboard" if "mount" in SHOT else "helicopter" if "replay" in SHOT else "beside" if "rides" in SHOT else "trackside" if "rain" in SHOT else None, "eye": places([m.translation for m in matrices]), "way": places([-(m.to_3x3() @ Vector((0, 0, 1))) for m in matrices]), "lens": places(lenses),
    "cars": [{"file": file, "class": cls, "place": places(r.p), "speed": places(r.v), "pull": places(r.pull), "side": places(r.side), "brake": places(r.brake)} for (file, cls, *_), (_, r) in zip(SHOT["cars"], field)],
}, open(f"{OUT}/cues-{SHOT['name']}.json", "w"))
if "--cues" in argv:
    sys.exit()
# `lens` is for a full frame 36 mm wide; the picture keeps its height when it is tall.
lens_mm = np.array(lenses) * 20.25 / 20.25
if TALL:
    lens_mm = lens_mm * SHOT.get("tall", 0.8)
action = bpy.data.actions.new("lens")
cam.animation_data_create().action = action
curve(cam, "lens", lens_mm[:, None], frames, action)
curve(cam, "dof.focus_distance", np.array(focus)[:, None], frames, action)
cam.dof.aperture_fstop = SHOT.get("stop", 4.0)
# A sliding lens: the picture moves right by this part of its width, clear of the page's title.
ASIDE = 0 if TALL else SHOT.get("aside", 0)
cam.shift_x = -ASIDE * W / H

views = []
for m, l in list(zip(matrices, lens_mm))[:: 12]:
    way = -(m.to_3x3() @ Vector((0, 0, 1)))
    half = math.atan(20.25 * (0.5 + abs(ASIDE)) * (W / H) / l) * 1.15
    views.append(((m.translation.x, m.translation.y), math.atan2(way.y, way.x), half))
open_ = SHOT.get("clear")
place.trees(circuit, f"{ASSETS}/trees.blend", views, SHOT.get("wood", 2600), (lambda x, y: open_(view, x, y)) if open_ else (lambda x, y: True))
extras = dress.Extras(circuit, road, line, ASSETS)
if "extras" in SHOT:
    SHOT["extras"](extras, view)
if "people" in SHOT:
    people.load(ASSETS)
    SHOT["people"](people, view, eye_xy, "rain" in SHOT)
    beacon = bpy.data.materials.get("beacon")
    if beacon:
        shade.lit(beacon, 90)

cabin = hands_on = screen = None
if "cockpit" in SHOT:
    body, parts = field[SHOT["mount"]][0][0], [o for o in field[SHOT["mount"]][0][0].children if o.type == "MESH"]
    cabin = cockpit.Cockpit(SHOT["cockpit"], body, parts)
    hands_on = driver.Driver(body, cabin)
    if "rain" in SHOT:
        screen = wet.Screen(parts, body)
spray = None
if "rain" in SHOT and "--dry" not in argv:
    spray = wet.Spray(circuit, line, SHOT, {n: c.hubs for n, c in garage.items()}, seconds, FRAMES, FPS, f"{ASSETS}/spray/{SHOT['name']}", float(opt("cell", "0.1")))

# ---------------------------------------------------------------- the light
sky = dress.Sky(scene, LAPS["sun"], SHOT)
# Everything has to fit in the graphics memory at once.
for image in bpy.data.images:
    side, limit = max(image.size), 1024 if "Diffuse" not in image.filepath and any(w in image.name.lower() for w in ("twig", "leaves", "bark", "trunk", "dead", "branch")) else 4096
    if side > limit:
        image.scale(max(1, image.size[0] * limit // side), max(1, image.size[1] * limit // side))
print("TEXTURES", sum(i.size[0] * i.size[1] * 4 for i in bpy.data.images) // 2**20, "MB", [(i.name, i.size[0]) for i in bpy.data.images if i.size[0] > 2000][:12], flush=True)
counts = sorted(((len(m.loops) - 2 * len(m.polygons), m.name, m.users) for m in bpy.data.meshes), reverse=True)
print("TRIANGLES", sum(c[0] for c in counts), counts[:16], flush=True)
print("SCENE", SHOT["name"], len(scene.objects), "objects", flush=True)

prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "METAL"
r, c = scene.render, scene.cycles
r.engine = "CYCLES"
c.device = "GPU"
c.samples, c.use_adaptive_sampling, c.adaptive_threshold, c.adaptive_min_samples = SAMPLES, True, 0.03, 12
c.use_denoising, c.denoiser, c.denoising_use_gpu = True, "OPENIMAGEDENOISE", True
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 5, 2, 3, 2, 24
if spray:
    # Light finds its way through spray by going from drop to drop: with one bounce it looks like smoke.
    c.max_bounces, c.volume_bounces = 12, int(opt("bounces", "8"))
    spray.mat.node_tree.nodes["Principled Volume"].inputs["Density"].default_value *= float(opt("thick", "1"))
c.sample_clamp_direct, c.sample_clamp_indirect = 0, SHOT.get("clamp", 40)
c.caustics_reflective = c.caustics_refractive = False
c.use_light_tree = True
if spray:
    # Blender 5.3's own way through a cloud leaves single samples of plus or minus 60,000 on Metal, in most
    # frames with spray; the denoiser makes a green or teal blob of each. Marching through it leaves none.
    # Steps of eight cells come as near to the truth as steps of four, by bench.py, in a tenth less time.
    c.volume_biased, c.volume_step_rate = True, 8
r.resolution_x, r.resolution_y, r.resolution_percentage = int(W * SCALE), int(H * SCALE), 100
r.fps = FPS
r.use_motion_blur, r.motion_blur_shutter = True, SHOT.get("shutter", 0.4)
r.use_persistent_data = False  # keeping the scene between frames took 5 GB and doubled the time on a 16 GB Mac
r.film_transparent = "rain" not in SHOT  # the sky is saved on its own, so that haze can go in front of it
layer = scene.view_layers[0]
layer.use_pass_z = True
layer.use_pass_mist = True
layer.use_pass_environment = True
if spray:
    # On its own, so that grade.py can set how light the water is.
    layer.cycles.use_pass_volume_direct = layer.cycles.use_pass_volume_indirect = True
scene.world.mist_settings.start, scene.world.mist_settings.depth, scene.world.mist_settings.falloff = 0, 4000, "LINEAR"
scene.view_settings.view_transform = "Raw"
f = r.image_settings
f.media_type = "MULTI_LAYER_IMAGE"
f.file_format, f.color_depth, f.exr_codec = "OPEN_EXR_MULTILAYER", "16", "DWAA"

for pair in filter(None, (opt("set") or "").split(",")):
    # Any setting of the renderer, for trying things out: --set use_light_tree=False
    key, value = pair.split("=")
    holder = c if hasattr(c, key) else layer.cycles
    setattr(holder, key, type(getattr(holder, key))(json.loads(value.lower())))
def ready(k):
    """Puts everything where it is in frame `k`, and lights it."""
    hour = SHOT["hours"][0] + (SHOT["hours"][1] - SHOT["hours"][0]) * k / FRAMES
    sky.set(hour)
    dark = sky.dark
    place.glow(houses, SHOT.get("windows", 3.5) * dark)
    extras.light(dark)
    for car in garage.values():
        car.light(field, START + k + 1, dark, "rain" in SHOT)
    if screen:
        screen.show((START + k) / FPS)
    if cabin:
        angle = float(field[SHOT["mount"]][1].steer[START + k + 1])
        cabin.turn(angle)
        hands_on.turn(angle)
        hands_on.move((START + k) / FPS)
        if sky.lid:
            cabin.light(float(np.mean(sky.lid.default_value)))
        cabin.show(f"{ASSETS}/dials/{SHOT['name']}", k)
    if spray:
        spray.show(START + k)
    scene.frame_set(START + k)
    return hour


def bench(path):
    """Tries settings against each other on the same frames: see bench.py."""
    plan, first = json.load(open(path)), {}
    homes = {"cycles": c, "render": r, "prefs": prefs, "layer": layer.cycles}

    def put(key, value):
        home, name = key.split(".")
        if home == "hide":
            for o in scene.objects:
                if o.name.startswith(name):
                    o.hide_render = value
            return
        if home == "plain":
            # A surface without any pattern, to see what its pattern costs.
            for o in scene.objects:
                if o.name.startswith(name) and o.type == "MESH":
                    if value:
                        first[o.name] = o.data.materials[0]
                        o.data.materials[0] = shade.flat("plain", (0.05, 0.05, 0.05), 0.2)
                    elif o.name in first:
                        o.data.materials[0] = first.pop(o.name)
            return
        if home == "freeze":
            # Without the blur of its own motion.
            for o in scene.objects:
                if o.name.startswith(tuple(name.split("+"))):
                    o.cycles.use_motion_blur = not value
            return
        first.setdefault(key, getattr(homes[home], name))
        setattr(homes[home], name, value)

    for k in plan["frames"]:
        ready(k)
        for v in plan["variants"]:
            for key, value in v.get("set", {}).items():
                put(key, value)
            times = []
            for run in range(v.get("runs", 2)):  # the first pays for building the program on the graphics card
                r.filepath = f"{OUT}/{v['name']}-{k:04d}.exr"
                t0 = time.time()
                bpy.ops.render.render(write_still=True)
                times.append(round(time.time() - t0, 1))
            print("BENCH", v["name"], k, times, flush=True)
            for key in v.get("set", {}):
                put(key, False if key.startswith(("hide.", "freeze.", "plain.")) else first[key])


if sky.lid:
    # How light the rain in the air is, for grade.py: the sky itself may never be in the picture.
    sky.set(sum(SHOT["hours"]) / 2)
    json.dump([round(v, 4) for v in sky.lid.default_value], open(f"{OUT}/air-{SHOT['name']}.json", "w"))
if opt("bench"):
    bench(opt("bench"))
    sys.exit()
wanted = [int(x) for x in opt("frames").split(",")] if opt("frames") else range(int(opt("from", "0")), int(opt("to", str(FRAMES))))
for k in wanted:
    path = f"{OUT}/{'rear' if REAR else SHOT['name']}{'-tall' if TALL else ''}-{k:04d}.exr"
    if os.path.exists(path) and "--again" not in argv:
        continue
    t0 = time.time()
    hour = ready(k)
    r.filepath = path[:-4] + ".part.exr"
    bpy.ops.render.render(write_still=True)
    os.replace(r.filepath, path)
    print("FRAME", k, f"{hour:.2f}h", f"{time.time() - t0:.1f}s", flush=True)
