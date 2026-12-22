"""Renders the site's moon from NASA's CGI Moon Kit maps (colour and height).

  Blender -b -P tools/film/moon.py -- <colour map> <height map> <out.png> [size]

Maps: https://science.nasa.gov/svs/cgi-moon-kit/ (lroc_color_2k.jpg, ldem_16_uint.tif).
"""
import math
import sys

import bpy
from mathutils import Vector

colour, height, out, *rest = sys.argv[sys.argv.index("--") + 1 :]
size = int(rest[0]) if rest else 640
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=128, radius=1)
moon = bpy.context.object
bpy.ops.object.shade_smooth()
mat = bpy.data.materials.new("moon")
mat.use_nodes = True
t = mat.node_tree
b = t.nodes["Principled BSDF"]
b.inputs["Roughness"].default_value = 1
b.inputs["Specular IOR Level"].default_value = 0
b.inputs["Diffuse Roughness"].default_value = 1
c = t.nodes.new("ShaderNodeTexImage")
c.image = bpy.data.images.load(colour)
h = t.nodes.new("ShaderNodeTexImage")
h.image = bpy.data.images.load(height)
h.image.colorspace_settings.name = "Non-Color"
h.interpolation = "Cubic"
bump = t.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 1
bump.inputs["Distance"].default_value = 0.085
# The maria read darker by eye than the calibrated map has them.
grade = t.nodes.new("ShaderNodeBrightContrast")
grade.inputs["Contrast"].default_value = 0.22
grade.inputs["Bright"].default_value = 0.1
t.links.new(c.outputs[0], grade.inputs[0])
t.links.new(grade.outputs[0], b.inputs["Base Color"])
t.links.new(h.outputs[0], bump.inputs["Height"])
t.links.new(bump.outputs[0], b.inputs["Normal"])
moon.data.materials.append(mat)
# The map is centred on the side that faces the Earth; tilted as it stands
# over France in June.
moon.rotation_euler = (0, 0, math.radians(180))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = 2.02
tilt = math.radians(24)
cam.location = (0, -5, 0)
cam.location = Vector((-5, 0, 0))
cam.rotation_euler = (math.radians(90), 0, math.radians(-90))
scene.collection.objects.link(cam)
scene.camera = cam
view = cam.rotation_euler.to_matrix()
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle = 4.2, math.radians(0.5)
phase = math.radians(52)
to = view @ Vector((-math.sin(phase) * math.cos(tilt), -math.sin(phase) * math.sin(tilt), math.cos(phase)))
sun.rotation_euler = to.to_track_quat("Z", "Y").to_euler()
scene.collection.objects.link(sun)
world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.65, 1, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.012
scene.world = world
r = scene.render
r.engine = "CYCLES"
scene.cycles.samples = 96
r.resolution_x = r.resolution_y = size
r.film_transparent = True
scene.view_settings.view_transform = "Standard"
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGBA"
r.filepath = out
bpy.ops.render.render(write_still=True)
