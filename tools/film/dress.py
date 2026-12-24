"""Cars, sky and what people put around a race track, for the film."""
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector
from shade import Nodes, boxes, flat, lit, mesh, quads, smooth

LOOK = {  # roughness, metal, coat
    "shell": (0.32, 0.12, 1.0), "carbon": (0.42, 0.0, 0.6), "tyre": (0.82, 0, 0), "sidewall": (0.72, 0, 0), "frit": (0.12, 0, 0),
}
BEAM = (0.86, 0.93, 1.0)
SPILL = {"lamp_rear": 0.10, "lamp_front": 0.25}
WARM = (1.0, 0.90, 0.66)  # the class colour of LMGT3 lamps is yellow by the rules


class Car:
    """One design, loaded once and placed as often as a shot needs it."""

    def __init__(self, path, name):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        self.parts = [o for o in bpy.data.objects if o not in before]
        self.name, self.used = name, False
        self.lamps = {}
        self.gt = name.split("-")[0] in ("mclaren", "corvette", "porsche", "vantage", "ford")
        done = {}
        for o in self.parts:
            if o.type != "MESH":
                continue
            for slot in o.material_slots:
                m = slot.material
                if m and m.name not in done:
                    done[m.name] = 1
                    self.dress(m, m.name.split(".")[0])
        self.rims()
        front = [o for o in self.parts if o.name.split(".")[0] == "lights__lamp_front"]
        points = np.concatenate([[(o.matrix_world @ v.co)[:] for v in o.data.vertices] for o in front])
        self.heads = [Vector(points[points[:, 1] * side > 0].mean(0)) for side in (-1, 1)]
        self.beams = []

    def rims(self):
        """The four hubs, and the parts that turn or steer with each: (which wheel, whether it spins)."""
        self.corner = {}
        for o in self.parts:
            kind = o.name.split("__")[0]
            if o.type != "MESH" or kind not in ("wheel", "brakes"):
                continue
            at = o.matrix_world.to_translation()
            self.corner[o.name] = ((0 if at.x > 0 else 2) + (0 if at.y > 0 else 1), kind == "wheel" or any(w in o.name for w in ("bell", "carbon_disc")))
            # Any turn or size the part came with goes into its shape, so that its own angles start at nought.
            o.data = o.data.copy()
            o.data.transform(Matrix.Translation(-at) @ o.matrix_world)
            o.parent = None
            o.matrix_world = Matrix.Translation(at)
        bpy.context.view_layer.update()
        self.hubs = [None] * 4
        for o in self.parts:
            if o.name in self.corner and o.name.startswith("wheel"):
                w = self.corner[o.name][0]
                self.hubs[w] = tuple(o.matrix_world.to_translation())

    def dress(self, m, name):
        b = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None)
        if not b:
            return
        base = b.inputs["Base Color"]
        if name in LOOK:
            for key, v in zip(("Roughness", "Metallic", "Coat Weight"), LOOK[name]):
                b.inputs[key].default_value = v
            b.inputs["Coat Roughness"].default_value = 0.03
        if name == "carbon":
            base.default_value = (0.018, 0.019, 0.021, 1)
        if Nodes.wet:
            self.soak(m, b, name)
        if name in ("sidewall", "tyre") and base.links:
            # Rubber that has run a few stints: grey dust on the shoulder, no bright rings.
            wall = m.node_tree.nodes.new("ShaderNodeMix")
            wall.data_type, wall.blend_type = "RGBA", "MULTIPLY"
            wall.inputs[0].default_value, wall.inputs[7].default_value = 1, (0.42, 0.41, 0.40, 1) if name == "sidewall" else (0.8, 0.8, 0.8, 1)
            m.node_tree.links.new(base.links[0].from_socket, wall.inputs[6])
            m.node_tree.links.new(wall.outputs[2], base)
        if name == "mesh":
            base.default_value = (0.02, 0.021, 0.023, 1)
        if name in ("glass", "lens"):
            base.default_value = (0.02, 0.026, 0.03, 1) if name == "glass" else (0.6, 0.65, 0.7, 1)
            b.inputs["Roughness"].default_value = 0.02
            b.inputs["Alpha"].default_value = 0.8 if name == "glass" else 0.14
        if name in ("lamp_front", "lamp_rear", "amber", "carbon_disc"):
            b.inputs["Emission Color"].default_value = {
                "lamp_front": (*(WARM if self.gt else BEAM), 1), "lamp_rear": (1.0, 0.012, 0.03, 1), "amber": (1, 0.45, 0.04, 1), "carbon_disc": (1.0, 0.16, 0.02, 1),
            }[name]
            # What the camera sees of a lamp and what the lamp throws on the road are set apart.
            new, link = m.node_tree.nodes.new, m.node_tree.links.new
            path, power, spill = new("ShaderNodeLightPath"), new("ShaderNodeMath"), new("ShaderNodeMapRange")
            spill.inputs["To Min"].default_value, spill.inputs["To Max"].default_value = SPILL.get(name, 1.0), 1.0
            power.operation = "MULTIPLY"
            link(path.outputs["Is Camera Ray"], spill.inputs["Value"])
            link(spill.outputs[0], power.inputs[0])
            if name == "carbon_disc":
                # Hottest where the pads run, dark towards the bell, and never even all round.
                at, turned, far, heat, spots = new("ShaderNodeTexCoord"), new("ShaderNodeVectorMath"), new("ShaderNodeVectorMath"), new("ShaderNodeMapRange"), new("ShaderNodeTexNoise")
                turned.operation, turned.inputs[1].default_value = "MULTIPLY", (1, 0, 1)
                far.operation = "LENGTH"
                heat.interpolation_type = "SMOOTHSTEP"
                heat.inputs[1].default_value, heat.inputs[2].default_value, heat.inputs[3].default_value, heat.inputs[4].default_value = 0.105, 0.178, 0.02, 1.0
                spots.inputs["Scale"].default_value, spots.inputs["Detail"].default_value = 14, 3
                link(at.outputs["Object"], turned.inputs[0])
                link(turned.outputs[0], far.inputs[0])
                link(far.outputs["Value"], heat.inputs[0])
                link(at.outputs["Object"], spots.inputs["Vector"])
                warm, uneven = new("ShaderNodeMath"), new("ShaderNodeMath")
                warm.operation = uneven.operation = "MULTIPLY"
                link(heat.outputs[0], uneven.inputs[0])
                link(spots.outputs[0], uneven.inputs[1])
                link(uneven.outputs[0], warm.inputs[0])
                link(power.outputs[0], warm.inputs[1])
                link(warm.outputs[0], b.inputs["Emission Strength"])
            else:
                link(power.outputs[0], b.inputs["Emission Strength"])
            power.inputs[1].default_value = 0
            self.lamps.setdefault(name, []).append(power.inputs[1])
            if name == "lamp_front":
                self.spills = [*getattr(self, "spills", []), spill.inputs["To Min"]]

    def soak(self, m, b, name):
        """Rain on the car: beads that the wind draws out, and rubber washed black."""
        if name in ("tyre", "sidewall"):
            b.inputs["Roughness"].default_value = 0.34
            b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value, b.inputs["Coat IOR"].default_value = 0.6, 0.12, 1.33
        if name not in ("shell", "carbon", "glass"):
            return
        t = m.node_tree
        new, link = t.nodes.new, t.links.new
        at, wide, bead, ramp, bump = new("ShaderNodeTexCoord"), new("ShaderNodeMapping"), new("ShaderNodeTexVoronoi"), new("ShaderNodeMapRange"), new("ShaderNodeBump")
        wide.inputs["Scale"].default_value = (0.35, 1.0, 1.0)
        bead.inputs["Scale"].default_value, bead.inputs["Randomness"].default_value = 150, 1
        ramp.interpolation_type = "SMOOTHSTEP"
        ramp.inputs[1].default_value, ramp.inputs[2].default_value, ramp.inputs[3].default_value, ramp.inputs[4].default_value = 0.12, 0.42, 1.0, 0.0
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.35, 0.002
        link(at.outputs["Object"], wide.inputs[0])
        link(wide.outputs[0], bead.inputs["Vector"])
        link(bead.outputs["Distance"], ramp.inputs[0])
        link(ramp.outputs[0], bump.inputs["Height"])
        link(bump.outputs[0], b.inputs["Coat Normal" if name != "glass" else "Normal"])

    def place(self):
        """Another car of this design: its body, and each part of a wheel with (which wheel, spins)."""
        body = bpy.data.objects.new(self.name, None)
        bpy.context.scene.collection.objects.link(body)
        wheels = []
        for o in self.parts:
            if o.type != "MESH":
                continue
            q = o if not self.used else o.copy()
            if self.used:
                bpy.context.scene.collection.objects.link(q)
            world = o.matrix_world.copy() if not self.used else self.rest[o.name]
            if not self.used:
                self.rest = getattr(self, "rest", {})
                self.rest[o.name] = world
            q.parent = body
            q.matrix_parent_inverse = Matrix()
            q.matrix_basis = world
            if o.name in self.corner:
                wheels.append((q, *self.corner[o.name]))
        self.used = True
        for head in self.heads:
            for power, size, blend in ((1100, 54, 1.0), (6400, 15, 1.0)):
                d = bpy.data.lights.new("beam", "SPOT")
                d.energy, d.spot_size, d.spot_blend, d.shadow_soft_size = power, math.radians(size), blend, 0.07
                d.color = WARM if self.gt else BEAM
                o = bpy.data.objects.new("beam", d)
                bpy.context.scene.collection.objects.link(o)
                o.parent = body
                o.matrix_basis = Matrix.Translation(head + Vector((0.22, 0, 0.02))) @ Matrix.Rotation(math.radians(-90 + (4.0 if size > 40 else 1.6)), 4, "Y")
                self.beams.append((d, power))
        return body, wheels

    def light(self, field, k, dark, rain=False):
        """Lamps burn all race; brakes glow and brake lights rise with the pedal."""
        mine = [r for (body, _), r in field if body.name.split(".")[0] == self.name]
        brake = max((r.brake[min(k, len(r.brake) - 1)] for r in mine), default=0)
        # A headlamp that looks into the lens blinds it, most of all when the day is grey.
        # The road shows a part of that: enough for its long streaks.
        front = 2600 if rain else 420
        for b in self.lamps.get("lamp_front", []):
            b.default_value = front
        for b in getattr(self, "spills", []):
            b.default_value = SPILL["lamp_front"] * 420 * (1.5 if rain else 1) / front
        for b in self.lamps.get("lamp_rear", []):
            b.default_value = (14 + 70 * brake) * (1 - 0.72 * dark) + (260 + 700 * dark) * rain
        for b in self.lamps.get("carbon_disc", []):
            b.default_value = 15 * brake ** 2
        for d, power in self.beams:
            d.energy = power * max(0.06 + 0.94 * dark, 0.7 * rain)


class Sky:
    """Sun, sky, cloud and stars at any hour of the race."""

    def __init__(self, scene, table, shot):
        self.table = np.array(table)
        w = bpy.data.worlds.new("sky")
        scene.world = w
        w.use_nodes = True
        t = w.node_tree
        self.t = t
        new, link = t.nodes.new, t.links.new
        n = self.sky = new("ShaderNodeTexSky")
        n.sky_type = "MULTIPLE_SCATTERING"
        n.sun_disc = True
        n.sun_size = math.radians(shot.get("sun", 0.8))
        n.aerosol_density = shot.get("dust", 1.0)
        back = t.nodes["Background"]
        way = new("ShaderNodeTexCoord").outputs["Generated"]
        sep = new("ShaderNodeSeparateXYZ")
        link(way, sep.inputs[0])

        def m(op, a, b=0.0, c=None):
            q = new("ShaderNodeMath")
            q.operation = op
            for i, v in enumerate((a, b) if c is None else (a, b, c)):
                if isinstance(v, (int, float)):
                    q.inputs[i].default_value = v
                else:
                    link(v, q.inputs[i])
            return q.outputs[0]

        # Clouds lie in a sheet overhead, so they close up towards the horizon.
        lift = m("ADD", m("MAXIMUM", sep.outputs[2], 0.0), 0.10)
        flat_ = new("ShaderNodeCombineXYZ")
        link(m("DIVIDE", sep.outputs[0], lift), flat_.inputs[0])
        link(m("DIVIDE", sep.outputs[1], lift), flat_.inputs[1])
        self.drift = flat_.inputs[2]
        a = new("ShaderNodeTexNoise")
        a.inputs["Scale"].default_value, a.inputs["Detail"].default_value, a.inputs["Roughness"].default_value = 0.55, 9, 0.56
        a.inputs["Distortion"].default_value = 0.35
        link(flat_.outputs[0], a.inputs["Vector"])
        cover = shot.get("cloud", 0.5)
        r = new("ShaderNodeMapRange")
        r.interpolation_type = "SMOOTHSTEP"
        r.inputs[1].default_value, r.inputs[2].default_value = 0.70 - cover * 0.32, 0.92 - cover * 0.30
        link(a.outputs[0], r.inputs[0])
        fade = new("ShaderNodeMapRange")
        fade.interpolation_type = "SMOOTHSTEP"
        fade.inputs[1].default_value, fade.inputs[2].default_value = 0.0, 0.10
        link(sep.outputs[2], fade.inputs[0])
        amount = m("MULTIPLY", m("MULTIPLY", r.outputs[0], fade.outputs[0]), 0.86)
        # Bright towards the sun, grey underneath.
        dot = new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        link(way, dot.inputs[0])
        self.sunward = dot.inputs[1]
        glow = m("POWER", m("MAXIMUM", dot.outputs["Value"], 0.0), 6.0)
        self.cloud = [new("ShaderNodeMix") for _ in range(2)]
        c = self.cloud[0]
        c.data_type = "RGBA"
        link(glow, c.inputs[0])
        thick = self.cloud[1]
        thick.data_type, thick.blend_type = "RGBA", "MULTIPLY"
        thick.inputs[0].default_value = 1
        link(c.outputs[2], thick.inputs[6])
        shade = new("ShaderNodeValToRGB")
        e = shade.color_ramp.elements
        e[0].position, e[0].color = 0.25, (1, 1, 1, 1)
        e[1].position, e[1].color = 1.0, (0.48, 0.5, 0.55, 1)
        link(r.outputs[0], shade.inputs[0])
        link(shade.outputs[0], thick.inputs[7])
        mix = new("ShaderNodeMix")
        mix.data_type = "RGBA"
        link(amount, mix.inputs[0])
        link(n.outputs[0], mix.inputs[6])
        link(thick.outputs[2], mix.inputs[7])
        # Stars, for the hours when the sun is far below.
        stars = new("ShaderNodeTexVoronoi")
        stars.inputs["Scale"].default_value = 190
        link(way, stars.inputs["Vector"])
        point = m("LESS_THAN", stars.outputs["Distance"], 0.035)
        bright = new("ShaderNodeSeparateColor")
        link(stars.outputs["Color"], bright.inputs[0])
        self.stars = m("MULTIPLY", m("MULTIPLY", point, m("POWER", bright.outputs[0], 6.0)), 0.0)
        self.star = self.stars.node.inputs[1]
        night = new("ShaderNodeMix")
        night.data_type, night.blend_type = "RGBA", "ADD"
        night.inputs[0].default_value = 1
        link(mix.outputs[2], night.inputs[6])
        link(self.stars, night.inputs[7])
        # Towns glow under the night sky.
        haze = new("ShaderNodeMix")
        haze.data_type, haze.blend_type = "RGBA", "ADD"
        haze.inputs[0].default_value = 1
        low = m("POWER", m("SUBTRACT", 1.0, m("MINIMUM", m("ABSOLUTE", sep.outputs[2]), 1.0)), 9.0)
        warm = new("ShaderNodeMix")
        warm.data_type = "RGBA"
        link(low, warm.inputs[0])
        self.town = warm.inputs[7]
        warm.inputs[6].default_value = (0, 0, 0, 1)
        link(night.outputs[2], haze.inputs[6])
        link(warm.outputs[2], haze.inputs[7])
        link(haze.outputs[2], back.inputs[0])
        self.lid = None
        if "rain" in shot:
            # One low lid of cloud. Its belly shows overhead; towards the horizon rain hides it.
            low_ = new("ShaderNodeCombineXYZ")
            over = m("ADD", m("MAXIMUM", sep.outputs[2], 0.0), 0.16)
            link(m("DIVIDE", sep.outputs[0], over), low_.inputs[0])
            link(m("DIVIDE", sep.outputs[1], over), low_.inputs[1])
            belly = new("ShaderNodeTexNoise")
            belly.inputs["Scale"].default_value, belly.inputs["Detail"].default_value, belly.inputs["Roughness"].default_value, belly.inputs["Distortion"].default_value = 0.8, 8, 0.55, 0.5
            link(low_.outputs[0], belly.inputs["Vector"])
            tone = new("ShaderNodeMapRange")
            tone.interpolation_type = "SMOOTHSTEP"
            tone.inputs[1].default_value, tone.inputs[2].default_value, tone.inputs[3].default_value, tone.inputs[4].default_value = 0.30, 0.72, 0.70, 1.18
            link(belly.outputs[0], tone.inputs[0])
            seen = m("SUBTRACT", 1.0, m("EXPONENT", m("MULTIPLY", m("MAXIMUM", sep.outputs[2], 0.0), -5.0)))
            pattern = m("ADD", m("MULTIPLY", seen, tone.outputs[0]), m("MULTIPLY", m("SUBTRACT", 1.0, seen), 0.97))
            pattern = m("MULTIPLY", pattern, m("ADD", m("MULTIPLY", glow, 0.18), 1.0))
            lid = new("ShaderNodeVectorMath")
            lid.operation = "SCALE"
            link(pattern, lid.inputs["Scale"])
            self.lid = lid.inputs[0]
            link(lid.outputs[0], back.inputs[0])
        w.cycles.sampling_method, w.cycles.sample_map_resolution = "MANUAL", 2048

    def set(self, hour):
        bearing, height = (np.interp(hour, np.arange(241) / 10, self.table[:, k]) for k in (0, 1))
        # North comes round between midnight and two.
        i = min(int(hour * 10), 239)
        if abs(self.table[i + 1, 0] - self.table[i, 0]) > 180:
            bearing = 0.0
        self.bearing, self.height = float(bearing), float(height)
        self.sky.sun_elevation, self.sky.sun_rotation = math.radians(self.height), math.radians(self.bearing)
        a, e = math.radians(self.bearing), math.radians(self.height)
        self.sunward.default_value = (math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(max(e, -0.05)))
        self.dark = float(smooth(3.0, -4.0, self.height))
        # What a white cloud sends down at this height of the sun: measured from the sky itself.
        at = [-15, -9, -6, -4, -2, 0, 2, 5, 10, 20, 40, 65]
        near = [(0.002, 0.004, 0.008), (0.005, 0.011, 0.024), (0.03, 0.035, 0.06), (0.22, 0.14, 0.16), (0.9, 0.42, 0.3), (7, 2.6, 1.0), (26, 13, 4.6), (52, 34, 17), (72, 58, 38), (80, 74, 62), (78, 78, 76), (76, 78, 80)]
        away = [(0.0006, 0.002, 0.006), (0.001, 0.005, 0.015), (0.006, 0.014, 0.036), (0.03, 0.04, 0.085), (0.16, 0.12, 0.2), (1.1, 0.75, 0.75), (4.6, 3.0, 2.4), (10, 8, 6.6), (18, 16.5, 15), (30, 30, 30), (44, 45, 47), (52, 54, 57)]
        for k, table in ((6, away), (7, near)):
            self.cloud[0].inputs[k].default_value = (*[float(np.interp(self.height, at, [c[j] for c in table])) for j in range(3)], 1)
        self.drift.default_value = hour * 0.35
        if self.lid:
            self.lid.default_value = [float(np.interp(self.height, at, [c[j] for c in away])) * tint for j, tint in enumerate((0.76, 0.755, 0.76))]
        k = float(smooth(-4, -12, self.height))
        self.town.default_value = (0.012 * k, 0.009 * k, 0.008 * k, 1)
        self.star.default_value = 0.35 * float(smooth(-6, -13, self.height))


class Extras:
    """Boards, a bridge, floodlights and flags."""

    def __init__(self, circuit, road, line, assets):
        self.c, self.road, self.line, self.assets = circuit, road, line, assets
        self.glowing, self.floods = [], []
        self.steel = flat("mast", (0.35, 0.36, 0.37), 0.45, 0.8)
        self.black = flat("rubber", (0.014, 0.014, 0.015), 0.7)

    def heading(self, s):
        a, b = self.c.spot([s - 0.5, s + 0.5], 0)
        return math.atan2(b[1] - a[1], b[0] - a[0])

    def rail(self, s, side):
        return float(np.interp(s, self.road.s, self.road.barrier[:, (side + 1) // 2]))

    def boards(self, side, start, end, names, high=0.86, lift=0.14):
        """Painted boards on the rail: `names` are rows of boards.png."""
        rows = {"atlas": 0, "red": 1, "blue": 2, "orange": 3, "hypercar": 4, "lmp2": 5, "lmgt3": 6, "white": 7}
        n = Nodes("boards")
        c = n.image(f"{self.assets}/boards.png", n.uv(), extend="EXTEND").outputs[0]
        mat = n.pbr(Base_Color=c, Roughness=0.42)
        long, v, f, uv = 6.0, [], [], []
        for k in range(int((end - start) / long)):
            s = start + (k + np.linspace(0.004, 0.996, 5)) * long
            o = np.array([self.rail(x, side) for x in s]) - 0.09
            p = self.c.spot(s, side * o)
            row = rows[names[k % len(names)]]
            v.append(np.concatenate([p + [0, 0, lift], p + [0, 0, lift + high]]))
            u = np.linspace(0, 1, 5) if side > 0 else np.linspace(1, 0, 5)
            # Read from the road: left to right as a driver on the other side sees it.
            u = 1 - u if side > 0 else 1 - u
            uv.append(np.concatenate([np.stack([u, np.full(5, 1 - (row + 0.98) / 8)], -1), np.stack([u, np.full(5, 1 - (row + 0.02) / 8)], -1)]))
            f.append(np.array([[i, i + 1, i + 6, i + 5] for i in range(4)]) + k * 10)
        mesh("boards", np.concatenate(v), np.concatenate(f), mat, uv=np.concatenate(uv), soft=False)

    def arch(self, s):
        """A tyre standing across the road."""
        p = self.c.spot(s, 0)[0]
        base = Matrix.Translation(p - np.array([0, 0, 0.8])) @ Matrix.Rotation(self.heading(s) - math.pi / 2, 4, "Z")

        def lathe(profile, mat, steps=110):
            prof = np.asarray(profile, float)
            a, k = np.meshgrid(np.linspace(0, math.pi, steps), np.arange(len(prof)), indexing="ij")
            v = np.stack([prof[k, 0] * np.cos(a), prof[k, 1], prof[k, 0] * np.sin(a)], -1).reshape(-1, 3)
            o = mesh("arch", v, quads(steps, len(prof)), mat)
            o.matrix_world = base

        r0, r1, w = 12.6, 16.2, 2.6
        lathe([(r0, -w * 0.7), (r0 + 0.35, -w * 0.92), (r1 - 0.9, -w), (r1 - 0.25, -w * 0.86), (r1, -w * 0.7), (r1, w * 0.7), (r1 - 0.25, w * 0.86), (r1 - 0.9, w), (r0 + 0.35, w * 0.92), (r0, w * 0.7), (r0, -w * 0.7)], self.black)
        gold = flat("arch band", (0.85, 0.52, 0.02), 0.45, emit=(1.0, 0.62, 0.08))
        letters = flat("arch letters", (0.85, 0.84, 0.80), 0.45, emit=(1.0, 0.93, 0.8))
        self.glowing += [(gold, 5.0), (letters, 5.0)]
        for face in (-1, 1):
            for r in (r0 + 0.45, r1 - 0.72):
                lathe([(r, face * (w + 0.03)), (r + 0.16, face * (w + 0.03))], gold)
        tread = []
        for i in range(56):
            a = math.pi * (i + 0.5) / 56
            for j, off in enumerate((-1.2, 0, 1.2)):
                b = boxes([((0, 0, 0), (0.1, 0.5, 0.34), 0)], self.black, "tread")
                b.matrix_world = base @ Matrix.Translation((math.cos(a + j % 2 * 0.03) * (r1 + 0.07), off, math.sin(a + j % 2 * 0.03) * (r1 + 0.07))) @ Matrix.Rotation(-a, 4, "Y")
        font = bpy.data.fonts.load(f"{self.assets}/font.ttf")
        words = "SARTHE  ATLAS"
        widths = {"I": 0.55, " ": 0.55, "L": 0.86, "T": 0.95, "E": 0.95, "R": 1.04}
        total, r = sum(widths.get(c, 1.05) for c in words), (r0 + r1) / 2 - 0.66
        for face in (-1, 1):
            run = 0.0
            for ch in words:
                wide = widths.get(ch, 1.05)
                a = (total / 2 - run - wide / 2) * 1.66 / r
                run += wide
                if ch == " ":
                    continue
                t = bpy.data.curves.new("letter", "FONT")
                t.body, t.font, t.size, t.align_x, t.extrude = ch, font, 2.1, "CENTER", 0.03
                t.materials.append(letters)
                o = bpy.data.objects.new("letter", t)
                bpy.context.scene.collection.objects.link(o)
                turn = base @ (Matrix.Rotation(math.pi, 4, "Z") if face > 0 else Matrix())
                o.matrix_world = turn @ Matrix.Translation((-math.sin(a) * r, -w - 0.06, math.cos(a) * r)) @ Matrix.Rotation(-a, 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "X")

    def line_gantry(self, s):
        """The bridge of lights over the start and finish line."""
        x, y, z = self.c.spot(s, 0)[0]
        left, right = self.rail(s, -1) + 0.6, self.rail(s, 1) + 0.6
        base = Matrix.Translation((x, y, z)) @ Matrix.Rotation(self.heading(s) - math.pi / 2, 4, "Z")
        frame = [((-left, 0, 3.4), (0.22, 0.22, 3.6), 0), ((right, 0, 3.4), (0.22, 0.22, 3.6), 0)]
        wide = (left + right) / 2
        middle = (right - left) / 2
        frame += [((middle, d, h), (wide, 0.09, 0.09), 0) for d in (-0.6, 0.6) for h in (6.4, 7.7)]
        frame += [((middle - wide + 0.8 + k * 1.6, d, 7.05), (0.05, 0.05, 0.65), 0) for k in range(int(wide * 2 / 1.6)) for d in (-0.6, 0.6)]
        boxes(frame, self.steel, "gantry").matrix_world = base
        # Chequers across it, either side of the name.
        light, dark = flat("chequer light", (0.8, 0.8, 0.78), 0.45), flat("chequer dark", (0.015, 0.015, 0.018), 0.45)
        cells = {0: [], 1: []}
        for i in range(int(wide * 2 / 0.44)):
            for j in range(3):
                cells[(i + j) % 2].append(((middle - wide + 0.22 + i * 0.44, 0, 6.6 + j * 0.44), (0.22, 0.68, 0.22), 0))
        boxes(cells[0], light, "chequers").matrix_world = base
        boxes(cells[1], dark, "chequers").matrix_world = base
        # And the line itself.
        e = self.c.edge[int(self.c.index(s)[0]) % self.c.n]
        white = flat("finish line", (0.7, 0.7, 0.68), 0.5)
        o = np.array([-e[0], e[1]])
        v = np.concatenate([self.c.spot([s - 0.45] * 2, o), self.c.spot([s + 0.45] * 2, o)]) + [0, 0, 0.012]
        mesh("finish line", v, [[0, 1, 3, 2]], white)

    def masts(self, side, stations, away=4.0, tall=16, power=26000, aim=0.0):
        """Floodlights over the road."""
        glass = flat("flood", (0.8, 0.8, 0.8), 0.4, emit=(1.0, 0.94, 0.84))
        self.glowing.append((glass, 420))
        for s in stations:
            p = Vector(self.c.spot(s, side * (self.rail(s, side) + away))[0])
            boxes([((p.x, p.y, p.z + tall / 2), (0.11, 0.11, tall / 2), 0)], self.steel, "mast")
            top = p + Vector((0, 0, tall))
            look = (Vector(self.c.spot(s, aim)[0]) - top).to_track_quat("-Z", "Y").to_matrix().to_4x4()
            for j in range(4):
                lamp = boxes([((-1.05 + j * 0.7, 0, 0), (0.28, 0.2, 0.06), 0)], glass, "flood")
                lamp.matrix_world = Matrix.Translation(top) @ look
            d = bpy.data.lights.new("flood", "SPOT")
            d.energy, d.spot_size, d.spot_blend, d.shadow_soft_size, d.color = 0, math.radians(125), 0.7, 0.4, (1.0, 0.93, 0.82)
            o = bpy.data.objects.new("flood", d)
            o.matrix_world = Matrix.Translation(top + (look.to_3x3() @ Vector((0, 0, -0.4)))) @ look
            bpy.context.scene.collection.objects.link(o)
            # No two lamps on a mast row burn quite alike.
            self.floods.append((d, power * (0.85 + 0.3 * abs(math.sin(s * 12.9)))))

    def panels(self, side, stations, colour=(0.02, 1.0, 0.18)):
        """The marshals' light panels, green while the road is clear."""
        m = flat("panel", (0.02, 0.02, 0.02), 0.5, emit=colour)
        self.glowing.append((m, 60))
        for s in stations:
            x, y, z = self.c.spot(s, side * (self.rail(s, side) + 0.35))[0]
            boxes([((x, y, z + 1.6), (0.04, 0.04, 1.6), 0)], self.steel, "pole")
            boxes([((x, y, z + 2.9), (0.05, 0.42, 0.3), self.heading(s))], m, "panel")

    def light(self, dark):
        for m, power in self.glowing:
            lit(m, power * dark)
        for d, power in self.floods:
            d.energy = power * dark
