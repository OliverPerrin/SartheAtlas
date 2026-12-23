"""Wall tiles for the circuit's buildings: one bay wide, one storey high.

    Blender -b --factory-startup -P tools/scenery/facades.py -- <poly haven folder> <folder>

Each tile is modelled with depth (reveals, sills, open shutters) and rendered
straight on under an even sky, so its own small shadows are in the picture.
Two sheets come out, eight tiles across: the colour, and what glows after dark.
The order is the site's: see FACADES in src/three/twinShaders.ts.
"""
import math
import os
import random
import sys

import bpy

source, folder = sys.argv[sys.argv.index("--") + 1 :][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
CELL, PIXELS, ACROSS = 4.0, 256, 8
glass = []
random.seed(4)


def material(name, colour, picture=None, size=2.0, rough=0.8, keep=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Base Color"].default_value = (*colour, 1)
    if picture:
        at = t.nodes.new("ShaderNodeTexCoord")
        fit = t.nodes.new("ShaderNodeMapping")
        fit.inputs["Scale"].default_value = (1 / size,) * 3
        image = t.nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(os.path.join(source, picture, "Diffuse.jpg"), check_existing=True)
        image.projection = "BOX"
        # `keep` is how much of the photograph's own hue stays.
        hue = t.nodes.new("ShaderNodeHueSaturation")
        hue.inputs["Saturation"].default_value = keep
        many = t.nodes.new("ShaderNodeVectorMath")
        many.operation = "MULTIPLY"
        many.inputs[1].default_value = colour
        t.links.new(at.outputs["Object"], fit.inputs[0])
        t.links.new(fit.outputs[0], image.inputs[0])
        t.links.new(image.outputs[0], hue.inputs["Color"])
        t.links.new(hue.outputs[0], many.inputs[0])
        t.links.new(many.outputs[0], b.inputs["Base Color"])
    return m


# The site tints each wall, so what is painted stays near white here.
render_ = material("render", (1.62, 1.62, 1.62), "beige_wall_001", 2.4, keep=0.25)
rough = material("rough", (1.3, 1.3, 1.3), "plastered_wall_04", 2.2)
stone = material("stone", (1.15, 1.12, 1.05), "sandstone_blocks_04", 3.0, keep=0.45)
metal = material("metal", (4.6, 4.6, 4.7), "box_profile_metal_sheet", 2.6, 0.5, keep=0.0)
concrete = material("concrete", (1.35, 1.35, 1.35), "concrete_wall_008", 3.2)
white = material("white", (0.82, 0.82, 0.80), rough=0.4)
grey = material("grey", (0.22, 0.23, 0.25), rough=0.5)
dark = material("dark", (0.02, 0.022, 0.026), rough=0.5)
trim = material("trim", (0.62, 0.60, 0.55))
pane = material("pane", (0.045, 0.06, 0.075), rough=0.05)
lit = material("lit", (0.30, 0.30, 0.31), rough=0.3)
shutter = [material(f"shutter{i}", c) for i, c in enumerate([(0.62, 0.66, 0.68), (0.23, 0.33, 0.40), (0.42, 0.24, 0.17)])]
wood = material("wood", (0.20, 0.11, 0.06))
seat = [material(f"seat{i}", c) for i, c in enumerate([(0.55, 0.56, 0.58), (0.05, 0.13, 0.36)])]
cloth = [material(f"cloth{i}", c) for i, c in enumerate(
    [(0.62, 0.05, 0.04), (0.04, 0.10, 0.34), (0.75, 0.75, 0.74), (0.03, 0.03, 0.035), (0.72, 0.50, 0.05), (0.16, 0.30, 0.18), (0.42, 0.42, 0.45), (0.70, 0.24, 0.06)])]
skin = material("skin", (0.52, 0.32, 0.22))
hair = [material(f"hair{i}", c) for i, c in enumerate([(0.02, 0.015, 0.012), (0.07, 0.04, 0.02), (0.30, 0.20, 0.10), (0.25, 0.24, 0.23)])] + cloth[:4]


class Tile:
    """Metres from the left and the floor of one bay; +y towards the eye."""

    def __init__(self, index, width, height):
        self.o = ((index % ACROSS) * CELL, -(index // ACROSS) * CELL)
        self.k = (CELL / width, CELL / height)
        self.w, self.h = width, height

    def box(self, x, z, w, h, out, m, back=-0.6, glow=False):
        """A block from (x, z), reaching from `back` to `out`."""
        bpy.ops.mesh.primitive_cube_add(size=1)
        b = bpy.context.object
        b.scale = (w, out - back, h)
        b.location = (x + w / 2, -(out + back) / 2, z + h / 2)
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
        b.data.materials.append(m)
        b.scale = (self.k[0], 1, self.k[1])
        b.location = (self.o[0], 0, self.o[1])
        if glow:
            glass.append(b)
        return b

    def wall(self, m, holes=()):
        """The wall with openings (x, z, w, h) left out."""
        xs = sorted({0, self.w, *[v for x, _, w, _ in holes for v in (x, x + w)]})
        for a, b in zip(xs, xs[1:]):
            cuts = sorted((z, z + h) for x, z, w, h in holes if x <= a + 1e-6 and x + w >= b - 1e-6)
            floor = 0
            for low, high in [*cuts, (self.h, self.h)]:
                if low > floor + 1e-6:
                    self.box(a, floor, b - a, low - floor, 0, m)
                floor = high

    def window(self, x, z, w, h, frame=white, bars=1, deep=0.2, sill=True):
        self.box(x, z, w, h, -deep - 0.04, pane, glow=True)
        f = 0.07
        for i in range(bars + 2):
            self.box(x + (w - f) * i / (bars + 1), z, f, h, -deep, frame)
        for zz in (z, z + h - f):
            self.box(x, zz, w, f, -deep, frame)
        if sill:
            self.box(x - 0.08, z - 0.1, w + 0.16, 0.1, 0.09, trim)

    def leaves(self, x, z, w, h, m):
        for at in (x - w / 2 - 0.05, x + w + 0.05):
            self.box(at, z, w / 2, h, 0.06, m)
            for i in range(int(h / 0.12)):
                self.box(at + 0.05, z + 0.05 + i * 0.12, w / 2 - 0.1, 0.05, 0.075, m)


tiles = []


def tile(width, height):
    t = Tile(len(tiles), width, height)
    tiles.append(t)
    return t


# 0-7 houses: blank, two windows with shutters, a roller blind, a door, a garage, a French window, rough render
t = tile(3.3, 2.7); t.wall(render_)
for m in shutter[:2]:
    t = tile(3.3, 2.7); t.wall(render_, [(1.1, 0.9, 1.1, 1.35)]); t.window(1.1, 0.9, 1.1, 1.35); t.leaves(1.1, 0.9, 1.1, 1.35, m)
t = tile(3.3, 2.7); t.wall(render_, [(0.95, 0.95, 1.4, 1.25)]); t.window(0.95, 0.95, 1.4, 1.25); t.box(0.95, 1.6, 1.4, 0.6, -0.1, white)
t = tile(3.3, 2.7); t.wall(render_, [(1.15, 0, 1.0, 2.2)]); t.box(1.15, 0, 1.0, 2.2, -0.2, wood); t.box(1.3, 1.45, 0.7, 0.5, -0.18, pane, glow=True); t.box(1.0, 0, 1.3, 0.12, 0.5, trim); t.box(1.0, 2.25, 1.3, 0.1, 0.45, trim)
t = tile(3.3, 2.7); t.wall(render_, [(0.45, 0, 2.4, 2.1)]); t.box(0.45, 0, 2.4, 2.1, -0.2, white)
for i in range(1, 5): t.box(0.45, i * 0.42 - 0.02, 2.4, 0.03, -0.185, grey)
t = tile(3.3, 2.7); t.wall(render_, [(0.8, 0.05, 1.7, 2.15)]); t.window(0.8, 0.05, 1.7, 2.15, sill=False); t.leaves(0.8, 0.05, 1.7, 2.15, shutter[0])
t = tile(3.3, 2.7); t.wall(rough)
# 8-11 flats: windows, a balcony, an entrance; sheds: a wide metal door
t = tile(3.4, 2.8); t.wall(render_, [(0.8, 0.9, 1.8, 1.3)]); t.window(0.8, 0.9, 1.8, 1.3, bars=2); t.box(0, 0, 3.4, 0.12, 0.05, concrete)
t = tile(3.4, 2.8); t.wall(render_, [(0.6, 0.1, 2.2, 2.1)]); t.window(0.6, 0.1, 2.2, 2.1, bars=2, sill=False); t.box(0.2, -0.0, 3.0, 0.16, 0.9, concrete)
for i in range(16): t.box(0.22 + i * 0.19, 0.16, 0.03, 0.95, 0.88, grey, 0.84)
t.box(0.2, 1.1, 3.0, 0.05, 0.9, grey, 0.82)
t = tile(3.4, 2.8); t.wall(render_, [(0.5, 0, 2.4, 2.4)]); t.window(0.5, 0, 2.4, 2.4, frame=grey, bars=3, sill=False); t.box(0.2, 2.45, 3.0, 0.16, 0.9, concrete)
t = tile(3.4, 2.6); t.wall(rough, [(0.4, 0, 2.6, 2.15)]); t.box(0.4, 0, 2.6, 2.15, -0.15, metal)
# 12-15 halls: cladding, cladding with a strip of glass, a roller door, a shop front
t = tile(6, 4.6); t.wall(metal); t.box(0, 0, 6, 0.5, 0.03, concrete)
t = tile(6, 4.6); t.wall(metal, [(0, 2.9, 6, 1.0)]); t.window(0, 2.9, 6, 1.0, frame=grey, bars=4, sill=False); t.box(0, 0, 6, 0.5, 0.03, concrete)
t = tile(6, 4.6); t.wall(metal, [(1.0, 0, 4.0, 4.0)]); t.box(1.0, 0, 4.0, 4.0, -0.2, white)
for i in range(1, 20): t.box(1.0, i * 0.2, 4.0, 0.03, -0.19, grey)
t.box(0, 0, 1, 0.5, 0.03, concrete); t.box(5, 0, 1, 0.5, 0.03, concrete)
t = tile(6, 4.6); t.wall(metal, [(0, 0.15, 6, 2.9)]); t.window(0, 0.15, 6, 2.9, frame=grey, bars=3, sill=False); t.box(0, 3.1, 6, 0.5, 0.3, grey)
# 16-17 stone: plain, arched window
t = tile(4.5, 4.5); t.wall(stone)
t = tile(4.5, 4.5); t.wall(stone, [(1.6, 1.0, 1.3, 2.7)]); t.window(1.6, 1.0, 1.3, 2.7, frame=trim, bars=2)
for i in range(9):
    a = math.pi * i / 8
    for s in (0, 1): t.box(2.25 + math.cos(a) * 0.65 - 0.12, 3.05 + math.sin(a) * 0.65 - 0.12, 0.24, 0.24, 0.05, trim)
# 18-19 a stand, six seats by five rows: empty, and on race day
for crowd in (False, True):
    t = tile(3.3, 4.0)
    for row in range(5):
        z = row * 0.8
        t.box(0, z, 3.3, 0.8, -0.35, concrete)
        t.box(0, z, 3.3, 0.10, 0.12, concrete)
        for k in range(6):
            x = 0.05 + k * 0.55
            t.box(x + 0.04, z + 0.12, 0.44, 0.42, -0.1, seat[0 if (k + row) % 7 else 1])
            if crowd and random.random() < 0.86:
                top = random.choice(cloth)
                dx = random.uniform(-0.03, 0.03)
                t.box(x + 0.07 + dx, z + 0.10, 0.38, 0.42, 0.10, top)
                t.box(x + 0.17 + dx, z + 0.54, 0.18, 0.21, 0.12, skin)
                t.box(x + 0.155 + dx, z + 0.68, 0.21, 0.10, 0.14, random.choice(hair))
# 20-22 the pits: an open garage, the glazed boxes above, the parapet
t = tile(5.6, 4.0); t.wall(white, [(0.35, 0, 4.9, 3.3)])
t.box(0.35, 0, 4.9, 3.3, -0.5, lit, glow=True); t.box(0.35, 0, 0.9, 2.2, -0.42, cloth[0]); t.box(4.2, 0, 1.05, 2.2, -0.42, cloth[1])
t.box(1.7, 0, 2.2, 1.0, -0.3, grey); t.box(0.35, 3.0, 4.9, 0.3, -0.1, grey); t.box(0, 3.4, 5.6, 0.45, 0.12, cloth[1])
t = tile(5.6, 4.0); t.wall(white, [(0, 0.9, 5.6, 2.4)]); t.window(0, 0.9, 5.6, 2.4, frame=grey, bars=3, sill=False); t.box(0, 0.1, 5.6, 0.7, 0.35, white); t.box(0, 3.4, 5.6, 0.25, 0.5, white)
t = tile(5.6, 4.0); t.wall(white); t.box(0, 1.0, 5.6, 0.06, 0.1, grey); t.box(0, 3.2, 5.6, 0.8, 0.2, cloth[1])
# 23 plain panels
t = tile(5, 3); t.wall(white); t.box(0, 0, 0.05, 3, 0.02, trim); t.box(0, 0, 5, 0.06, 0.02, trim)

down = math.ceil(len(tiles) / ACROSS)
data = bpy.data.cameras.new("eye")
data.type = "ORTHO"
data.ortho_scale = ACROSS * CELL
eye = bpy.data.objects.new("eye", data)
eye.location = (ACROSS * CELL / 2, -20, CELL - down * CELL / 2)
eye.rotation_euler = (math.pi / 2, 0, 0)
scene.collection.objects.link(eye)
scene.camera = eye
r = scene.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y = ACROSS * PIXELS, down * PIXELS
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.get_devices()
for device in prefs.devices:
    device.use = device.type != "CPU"
scene.cycles.device = "GPU"
scene.cycles.samples = 256
scene.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
back = world.node_tree.nodes["Background"]
back.inputs[0].default_value = (1, 1, 1, 1)
back.inputs[1].default_value = 1.05
r.filepath = os.path.join(folder, "facades-colour.png")
bpy.ops.render.render(write_still=True)
# Again, with only the windows and the open garages alight.
back.inputs[1].default_value = 0
glow = bpy.data.materials.new("glow")
glow.use_nodes = True
b = glow.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0, 0, 0, 1)
b.inputs["Emission Color"].default_value = (1, 1, 1, 1)
b.inputs["Emission Strength"].default_value = 1
black = material("black", (0, 0, 0))
for o in scene.objects:
    if o.type == "MESH":
        o.data.materials.clear()
        o.data.materials.append(glow if o in glass else black)
scene.cycles.samples = 32
r.filepath = os.path.join(folder, "facades-glow.png")
bpy.ops.render.render(write_still=True)
print("facades", len(tiles), r.resolution_x, r.resolution_y)
