"""Photograph the tree library from every side, for the site's distant trees.

    Blender -b --factory-startup -P tools/scenery/impostors.py -- <trees.blend> <folder>

Writes one EXR per tree and view with its colour, its normals, where each point
lies and how shut in it is. `atlas.py` lays them out as the site's two sheets.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

library, folder = sys.argv[sys.argv.index("--") + 1 :][:2]
os.makedirs(folder, exist_ok=True)
# The order is the site's: see TREES in src/three/twin.ts.
NAMES = ["broad_a", "broad_b", "broad_c", "pine_a", "pine_b", "fir_a", "bush_a", "bush_b"]
VIEWS = [("side", 512, [4], [0], 48), ("far", 160, [6, 6, 6, 1], [12, 36, 62, 90], 24)]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
with bpy.data.libraries.load(library) as (source, target):
    target.objects = [n for n in NAMES if n in source.objects]
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.get_devices()
for device in prefs.devices:
    device.use = device.type != "CPU"
scene.cycles.device = "GPU"
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 2
scene.cycles.transparent_max_bounces = 24
scene.render.film_transparent = True
scene.render.use_persistent_data = True
scene.view_settings.view_transform = "Raw"
scene.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
scene.render.image_settings.color_depth = "16"
layer = bpy.context.view_layer
layer.use_pass_diffuse_color = True
layer.use_pass_normal = True
layer.use_pass_position = True
layer.use_pass_ambient_occlusion = True
world = bpy.data.worlds.new("w")
scene.world = world
world.light_settings.distance = 1.6

data = bpy.data.cameras.new("eye")
data.type = "ORTHO"
eye = bpy.data.objects.new("eye", data)
scene.collection.objects.link(eye)
scene.camera = eye
sizes = {}
for name in NAMES:
    tree = bpy.data.objects[name]
    scene.collection.objects.link(tree)
    tree.matrix_world = Matrix.Identity(4)
    bpy.context.view_layer.update()
    corners = [Vector(c) for c in tree.bound_box]
    high = max(c.z for c in corners)
    wide = max(max(abs(c.x), abs(c.y)) for c in corners)
    side = max(high, 2 * wide) * 1.03
    sizes[name] = {"high": high, "wide": wide, "side": side}
    data.ortho_scale = side
    # These conifers were photographed in the open. In a wood they stand fuller:
    # a second one, turned, fills the gaps.
    twin = None
    if name.startswith(("pine", "fir")):
        twin = bpy.data.objects.new(name + "_twin", tree.data)
        twin.matrix_world = Matrix.Rotation(1.9, 4, "Z") @ Matrix.Diagonal((0.95, 0.95, 0.93, 1))
        scene.collection.objects.link(twin)
    middle = Vector((0, 0, high / 2))
    for kind, pixels, turns, heights, samples in VIEWS:
        scene.render.resolution_x = scene.render.resolution_y = pixels
        scene.cycles.samples = samples
        for row, up in enumerate(heights):
            count = turns[row]
            for turn in range(count):
                a, e = math.tau * turn / count, math.radians(up)
                # Turn 0 looks north from the south side, then round to the east.
                way = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
                eye.location = middle + way * 60
                eye.rotation_euler = (math.pi / 2 - e, 0, a)
                scene.render.filepath = os.path.join(folder, f"{name}-{kind}-{up}-{turn}.exr")
                bpy.ops.render.render(write_still=True)
    scene.collection.objects.unlink(tree)
    if twin:
        bpy.data.objects.remove(twin)
json.dump(sizes, open(os.path.join(folder, "sizes.json"), "w"))
print("impostors done")
