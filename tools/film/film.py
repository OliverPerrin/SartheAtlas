"""The home page's race film: one lap of the clock in nine shots.

Every shot stands at a real place on the circuit, in the light of its own hours.
The cars run at the speeds of the site's lap model. Frames are saved as light
(EXR, with distance), so that grade.py can set exposure and haze afterwards.

  Blender -b --factory-startup -P tools/film/film.py -- <assets> <out>
      --shot pits|chicane|... [--tall] [--scale 0.5] [--samples 48]
      [--frames 0,53,107 | --from 0 --to 108] [--still 2.2]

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
import dress  # noqa: E402
import place  # noqa: E402
from shade import smooth  # noqa: E402
from shots import FPS, SECONDS, SHOTS  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1 :]
ASSETS, OUT = argv[0], argv[1]


def opt(name, default=None):
    return argv[argv.index("--" + name) + 1] if "--" + name in argv else default


TALL = "--tall" in argv
SCALE, SAMPLES = float(opt("scale", "1")), int(opt("samples", "48"))
SHOT = SHOTS[opt("shot")]
FRAMES = round(FPS * SECONDS)
START = SHOT.get("start", 0)  # frames of the action that pass before the film cuts to it
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
COL = scene.collection
circuit = place.Circuit(f"{HERE}/../../public/data/twin", f"{ASSETS}/photo")
LAPS = json.load(open(f"{ASSETS}/laps.json"))
tex = f"{ASSETS}/tex"


# ---------------------------------------------------------------- where the cars are
class Line:
    """The driving line, and one class of car on it."""

    def __init__(self, laps):
        self.length = laps["length"]
        self.x, self.z = np.array(laps["x"]), np.array(laps["z"])
        self.n = len(self.x)
        # Its place across the scanned road, which has its own middle.
        s = np.arange(self.n) / self.n * circuit.length
        i = circuit.index(s)
        c, d = place.between(circuit.middle, i), place.between(circuit.side, i)
        self.offset = place.soften(((self.x - c[:, 0]) * d[:, 0] + (self.z - c[:, 1]) * d[:, 1])[:, None], 1.5)[:, 0]
        self.cars = {k: {q: np.array(v) for q, v in car.items()} for k, car in laps["cars"].items()}

    def off(self, s):
        """Metres right of the road's middle, and never off the road."""
        i = np.atleast_1d(np.asarray(s, float)) / circuit.length * self.n
        o = place.between(self.offset[:, None], i)[:, 0]
        e = place.between(circuit.edge, circuit.index(s))
        return np.clip(o, -e[:, 0] + 1.1, e[:, 1] - 1.1)

    def travel(self, cls, start, t):
        """Metres round the lap `t` seconds after `start`."""
        car = self.cars[cls]
        grid = np.arange(self.n + 1) / self.n * circuit.length
        lap = car["time"][-1]
        t0 = np.interp(start % circuit.length, grid, car["time"])
        now = t0 + t
        return np.interp(now % lap, car["time"], grid) + np.floor(now / lap) * circuit.length + start // 1 * 0

    def at(self, key, cls, s):
        car = self.cars[cls][key][: self.n]
        return float(place.between(car[:, None], np.atleast_1d(s / circuit.length * self.n))[0, 0])


line = Line(LAPS)
seconds = (np.arange(-1, START + FRAMES + 1)) / FPS  # one spare frame at each end, for blur


def ride(cls, start, lane, wander):
    """Place, heading, lean and wheel angle of a car at every frame."""
    s = np.array([line.travel(cls, start, t) for t in seconds])
    drift = lane + 0.12 * np.sin(seconds * 1.3 + wander)
    e = place.between(circuit.edge, circuit.index(s))
    o = np.clip(line.off(s) + drift, -e[:, 0] + 1.05, e[:, 1] - 1.05)
    p = circuit.spot(s, o)
    ahead = circuit.spot(s + 1.6, np.clip(line.off(s + 1.6) + drift, -e[:, 0] + 1.05, e[:, 1] - 1.05))
    behind = circuit.spot(s - 1.6, np.clip(line.off(s - 1.6) + drift, -e[:, 0] + 1.05, e[:, 1] - 1.05))
    way = ahead - behind
    turn = np.unwrap(np.arctan2(way[:, 1], way[:, 0]))
    climb = np.arctan2(way[:, 2], np.hypot(way[:, 0], way[:, 1]))
    left, right = circuit.spot(s, o - 0.8), circuit.spot(s, o + 0.8)
    bank = np.arctan2(left[:, 2] - right[:, 2], 1.6)
    v = np.array([line.at("speed", cls, x) for x in s])
    pull = np.gradient(v, seconds)
    corner = v * np.gradient(turn, seconds)
    shake = np.sin(seconds * 41 + wander * 7) * 0.4 + np.sin(seconds * 67 + wander * 3) * 0.3
    return {
        "s": s, "p": p + np.stack([0 * s, 0 * s, 0.004 * shake * np.minimum(v / 60, 1)], -1), "turn": turn,
        "pitch": -climb - pull * 0.0009 + 0.0009 * shake,
        "roll": -bank - corner * 0.0010 + 0.0008 * np.roll(shake, 3),
        "v": v, "brake": np.array([line.at("brake", cls, x) for x in s]),
    }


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
    field.append((garage[file].place(), ride(cls, start, lane, i * 1.7)))


def curve(o, path, values, frames, action):
    """One animated channel, straight between frames."""
    for k in range(values.shape[1]):
        c = action.fcurve_ensure_for_datablock(o, path, index=k)
        c.keyframe_points.add(len(frames))
        c.keyframe_points.foreach_set("co", np.stack([frames, values[:, k]], -1).ravel())
        c.keyframe_points.foreach_set("interpolation", np.ones(len(frames), np.int32))
        c.update()


frames = np.arange(-1, START + FRAMES + 1).astype(float)


def animate(o, matrices):
    o.rotation_mode = "QUATERNION"
    q = [m.to_quaternion() for m in matrices]
    for a, b in zip(q, q[1:]):
        if a.dot(b) < 0:
            b.negate()
    action = bpy.data.actions.new(o.name)
    o.animation_data_create().action = action
    curve(o, "location", np.array([m.to_translation() for m in matrices]), frames, action)
    curve(o, "rotation_quaternion", np.array(q), frames, action)


for (body, wheels), r in field:
    poses = [
        Matrix.Translation(p) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(pitch, 4, "Y") @ Matrix.Rotation(roll, 4, "X")
        for p, turn, pitch, roll in zip(r["p"], r["turn"], r["pitch"], r["roll"])
    ]
    animate(body, poses)
    # Fast wheels only have to look like a blur; more would alias.
    rate = np.minimum(r["v"] / 0.35 / FPS, 2.1)
    spin = np.cumsum(rate) + 0.7
    bend = np.clip(np.gradient(r["turn"]) / np.maximum(np.gradient(r["s"]), 0.1) * 3.1 * 1.1, -0.3, 0.3)
    for o, front, turning in wheels:
        hub = o.location.copy()
        rest = o.rotation_quaternion.copy() if o.rotation_mode == "QUATERNION" else o.rotation_euler.to_quaternion()
        animate(o, [
            Matrix.Translation(hub) @ (Matrix.Rotation(b if front else 0, 4, "Z") @ Matrix.Rotation(a if turning else 0, 4, "Y") @ rest.to_matrix().to_4x4())
            for a, b in zip(spin, bend)
        ])
        o.cycles.use_motion_blur = True
        o.cycles.motion_steps = 3 if turning else 1

# ---------------------------------------------------------------- the camera
cam = bpy.data.cameras.new("camera")
eye = bpy.data.objects.new("camera", cam)
COL.objects.link(eye)
scene.camera = eye
W, H = (720, 1280) if TALL else (1600, 900)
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
        a = r["turn"][k]
        return Vector(r["p"][k]) + Vector((math.cos(a) * ahead + math.sin(a) * right, math.sin(a) * ahead - math.cos(a) * right, up))


view = View()
matrices, lenses, focus = [], [], []
for k, t in enumerate(seconds):
    at, look, lens, sharp = SHOT["camera"](view, k, t / SECONDS)
    shake = SHOT.get("shake", 1.0) / max(lens, 20) * 0.030
    jitter = Vector((math.sin(t * 5.1) + 0.6 * math.sin(t * 11.3 + 1), math.sin(t * 4.3 + 2) + 0.6 * math.sin(t * 13.1), math.sin(t * 6.1 + 4) + 0.5 * math.sin(t * 9.7)))
    way = (look - at).normalized() + jitter * shake
    matrices.append(Matrix.Translation(at) @ way.to_track_quat("-Z", "Y").to_matrix().to_4x4())
    lenses.append(lens)
    focus.append((sharp - at).length if isinstance(sharp, Vector) else sharp)
animate(eye, matrices)
# `lens` is for a full frame 36 mm wide; the picture keeps its height when it is tall.
lens_mm = np.array(lenses) * 20.25 / 20.25
if TALL:
    lens_mm = lens_mm * SHOT.get("tall", 0.8)
action = bpy.data.actions.new("lens")
cam.animation_data_create().action = action
curve(cam, "lens", lens_mm[:, None], frames, action)
curve(cam, "dof.focus_distance", np.array(focus)[:, None], frames, action)
cam.dof.aperture_fstop = SHOT.get("stop", 4.0)

views = []
for m, l in list(zip(matrices, lens_mm))[:: 12]:
    way = -(m.to_3x3() @ Vector((0, 0, 1)))
    half = math.atan(20.25 / 2 * (W / H) / l) * 1.15
    views.append(((m.translation.x, m.translation.y), math.atan2(way.y, way.x), half))
open_ = SHOT.get("clear")
place.trees(circuit, f"{ASSETS}/trees.blend", views, SHOT.get("wood", 2600), (lambda x, y: open_(view, x, y)) if open_ else (lambda x, y: True))
extras = dress.Extras(circuit, road, line, ASSETS)
if "extras" in SHOT:
    SHOT["extras"](extras, view)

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
c.sample_clamp_direct, c.sample_clamp_indirect = 0, SHOT.get("clamp", 40)
c.caustics_reflective = c.caustics_refractive = False
c.use_light_tree = True
r.resolution_x, r.resolution_y, r.resolution_percentage = int(W * SCALE), int(H * SCALE), 100
r.fps = FPS
r.use_motion_blur, r.motion_blur_shutter = True, SHOT.get("shutter", 0.5)
r.use_persistent_data = False  # keeping the scene between frames took 5 GB and doubled the time on a 16 GB Mac
r.film_transparent = True  # the sky is saved on its own, so that haze can go in front of it
layer = scene.view_layers[0]
layer.use_pass_z = True
layer.use_pass_mist = True
layer.use_pass_environment = True
scene.world.mist_settings.start, scene.world.mist_settings.depth, scene.world.mist_settings.falloff = 0, 4000, "LINEAR"
scene.view_settings.view_transform = "Raw"
f = r.image_settings
f.media_type = "MULTI_LAYER_IMAGE"
f.file_format, f.color_depth, f.exr_codec = "OPEN_EXR_MULTILAYER", "16", "DWAA"

wanted = [int(x) for x in opt("frames").split(",")] if opt("frames") else range(int(opt("from", "0")), int(opt("to", str(FRAMES))))
for k in wanted:
    path = f"{OUT}/{SHOT['name']}{'-tall' if TALL else ''}-{k:04d}.exr"
    if os.path.exists(path) and "--again" not in argv:
        continue
    t0 = time.time()
    hour = SHOT["hours"][0] + (SHOT["hours"][1] - SHOT["hours"][0]) * k / FRAMES
    sky.set(hour)
    dark = sky.dark
    place.glow(houses, SHOT.get("windows", 3.5) * dark)
    extras.light(dark)
    for car in garage.values():
        car.light(field, START + k + 1, dark)
    r.filepath = path[:-4] + ".part.exr"
    scene.frame_set(START + k)
    bpy.ops.render.render(write_still=True)
    os.replace(r.filepath, path)
    print("FRAME", k, f"{hour:.2f}h", f"{time.time() - t0:.1f}s", flush=True)
