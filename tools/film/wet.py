"""Rain: the water cars throw up, and how it gets into the picture.

`Spray` plans the water of a shot, has tools/film/spray work it out once, and
gives Blender one cloud for every frame. Its numbers were set by eye against
film of Hypercars in heavy rain: the cloud climbs to four times the car's height
within two lengths, hides whatever follows, and hangs in the air for seconds.
"""
import json
import math
import os
import subprocess

import bpy
import numpy as np
from drive import Ride
from mathutils import Matrix, Vector
from shade import Nodes, mesh, quads, smooth

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = 4  # steps of the air for each frame of the film
LEAD = 2.6  # seconds of racing before the first frame, so that its cloud is there


def shape(hubs, gt):
    """The body as boxes, the air it throws and the water: back, front, left, right, bottom, top.

    `hubs` are x ahead, y left; here right is positive.
    """
    front, rear = hubs[0][0], hubs[2][0]
    wide = abs(hubs[0][1]) + 0.17
    tail, nose = rear - (0.95 if not gt else 0.85), front + (0.75 if not gt else 0.85)
    roof = 1.02 if not gt else 1.2
    body = [
        [tail + 0.1, nose, -wide, wide, 0.08, 0.52 if not gt else 0.72],
        [rear - 0.5, rear + 0.6, -wide, wide, 0.5, 0.72 if not gt else 0.9],
        [rear + 0.3, front - 0.75, -0.55, 0.55, 0.5, roof],
        [front - 0.8, front - 0.2, -0.5, 0.5, 0.5, roof - 0.2],
        [tail - 0.1, tail + 0.2, -0.9, 0.9, roof - 0.12, roof],
    ]
    fans = [
        # The hollow behind the car: air dragged along, thrown up by wing and floor.
        {"room": [tail - 1.0, tail, -0.95, 0.95, 0.05, 1.05], "push": [0.36, 0, 0.95], "rate": 80, "gust": 0.30},
        {"room": [tail - 0.5, tail + 0.1, -0.9, 0.9, 0.9, 2.0], "push": [0.10, 0, 0.75], "rate": 60, "gust": 0.18},
        # What the wheels push out sideways.
        *({"room": [front - 1.3, front - 0.3, *sorted((side * (wide - 0.05), side * (wide + 0.3))), 0.04, 0.5], "push": [0.22, side * 0.10, 0.05], "rate": 18, "gust": 0.12} for side in (-1, 1)),
        *({"room": [rear - 0.9, rear - 0.2, *sorted((side * (wide - 0.05), side * (wide + 0.25))), 0.04, 0.7], "push": [0.25, side * 0.08, 0.10], "rate": 18, "gust": 0.12} for side in (-1, 1)),
    ]
    jets = [{"room": [tail - 0.6, tail + 0.05, -0.55, 0.55, 0.04, 0.32], "water": 0.08}]
    for side in (-1, 1):
        lane = sorted((side * (wide - 0.38), side * (wide + 0.02)))
        jets += [
            {"room": [tail - 0.7, tail + 0.1, *lane, 0.03, 0.62], "water": 0.16},
            {"room": [front - 1.1, front - 0.35, *sorted((side * (wide - 0.02), side * (wide + 0.16))), 0.02, 0.34], "water": 0.03},
            {"room": [rear - 0.8, rear - 0.3, *sorted((side * (wide - 0.02), side * (wide + 0.14))), 0.02, 0.4], "water": 0.035},
            {"room": [front - 0.35, front + 0.05, *lane, 0.70, 0.84], "water": 0.012},
        ]
    # Heavy drops: up and back in an arc from the rear tyres, low and outwards from the front ones.
    tails = []
    for side in (-1, 1):
        tails.append({"room": [tail - 0.15, tail + 0.15, *sorted((side * (wide - 0.36), side * wide)), 0.06, 0.55],
                      "ahead": [0.30, 0.75], "right": sorted((side * -0.02, side * 0.07)), "up": [0.03, 0.34], "water": 0.10})
        tails.append({"room": [front - 0.6, front - 0.35, *sorted((side * (wide - 0.02), side * (wide + 0.08))), 0.03, 0.22],
                      "ahead": [0.35, 0.70], "right": sorted((side * 0.02, side * 0.15)), "up": [0.01, 0.09], "water": 0.020})
    return body, fans, jets, tails


class Spray:
    """The water of one shot. `folder` keeps what was worked out."""

    def __init__(self, circuit, line, shot, hubs, seconds, frames, fps, folder, cell=0.1):
        os.makedirs(folder, exist_ok=True)
        self.folder, self.shown = folder, []
        lead = round(LEAD * fps) * STEPS
        total = lead + (frames - 1) * STEPS + 1
        t = (np.arange(total) - lead) / (fps * STEPS)
        rain = shot["rain"]
        cars = []
        for i, (file, cls, start, lane) in enumerate(shot["cars"]):
            r = Ride(line, cls, start, lane, t, hubs[file], i, shot.get("room", 1.05), shot.get("pace", 1.0), seconds, shot.get("slide", 0.0))
            a, b = circuit.spot(r.s - 1, 0), circuit.spot(r.s + 1, 0)
            along = np.arctan2(b[:, 1] - a[:, 1], b[:, 0] - a[:, 0])
            body, fans, jets, tails = shape(hubs[file], cls == "LMGT3")
            for j in jets + tails:
                j["water"] *= 1.2 * rain.get("water", 1.0)
            o = np.array([circuit.along(x, y, s)[1] for (x, y), s in zip(r.p[::8, :2], r.s[::8])])
            cars.append({
                "fine": i in rain.get("fine", [0]), "s": r.s, "o": np.interp(np.arange(total), np.arange(total)[::8], o), "v": r.v,
                "hubs": [list(h) for h in hubs[file]], "gt": cls == "LMGT3", "yaw": -((r.turn - along + math.pi) % (2 * math.pi) - math.pi), "body": body, "fans": fans, "jets": jets, "tails": tails,
            })
        low, high = min(c["s"][0] for c in cars) - 9, max(c["s"][-1] for c in cars) + 9
        left, right = min(c["o"].min() for c in cars) - 13, max(c["o"].max() for c in cars) + 13
        s = np.arange(low - 20, high + 20, 0.5)
        m, r1, l4, r4 = (circuit.spot(s, o) for o in (0, 1, -4, 4))
        road = np.concatenate([m, r1[:, :2] - m[:, :2], ((r4 - l4)[:, 2] / 8)[:, None]], 1)
        plan = {
            "cell": cell, "steps": STEPS, "frames": frames, "lead": lead, "fps": fps, "wind": rain.get("wind", [0.4, 1.2]),
            "wide": [[low, high], [left, right], [0, 13]], "fine": [[-40, 5], [-6, 6], [0, 7.2]],
            "fade": rain.get("fade", 3.2), "merge": rain.get("merge", 0.2), "torn": rain.get("torn", 0.75), "curl": rain.get("curl", 0.35), "spread": rain.get("spread", 0.42),
            "road_start": s[0], "road_step": 0.5, "road": road, "cars": cars,
        }
        text = json.dumps(plan, default=lambda v: np.round(np.asarray(v, float), 4).tolist())
        path = f"{folder}/plan.json"
        if not os.path.exists(path) or open(path).read() != text or not os.path.exists(f"{folder}/done"):
            for f in os.listdir(folder):
                if f.endswith((".blocks", ".vdb", "done")):
                    os.remove(f"{folder}/{f}")
            open(path, "w").write(text)
            print("SPRAY", len(cars), "cars", flush=True)
            subprocess.run([f"{HERE}/spray/target/release/spray", path, folder], check=True)
            open(f"{folder}/done", "w").close()
        self.material(rain)

    def material(self, rain):
        n = Nodes("spray")
        n.t.nodes.remove(n.b)
        v = n.add("ShaderNodeVolumePrincipled", {"Color": (1.0, 1.0, 1.0, 1), "Density": rain.get("thick", 1.0), "Anisotropy": rain.get("ahead", 0.1)})
        n.t.links.new(v.outputs[0], n.t.nodes["Material Output"].inputs["Volume"])
        self.mat = n.mat

    def show(self, frame):
        """Puts the water of one frame into the scene."""
        import openvdb

        for o in self.shown:
            data = o.data
            bpy.data.objects.remove(o)
            bpy.data.volumes.remove(data)
        self.shown = []
        for name in sorted(f for f in os.listdir(self.folder) if f.startswith(f"{frame:04d}-") and f.endswith(".blocks")):
            path = f"{self.folder}/{name[:-7]}.vdb"
            if not os.path.exists(path):
                raw = np.fromfile(f"{self.folder}/{name}", np.uint8)
                count, cell = int(raw[:4].view(np.uint32)[0]), float(raw[4:8].view(np.float32)[0])
                if not count:
                    continue
                grid = openvdb.FloatGrid()
                grid.name, grid.gridClass, grid.saveFloatAsHalf = "density", openvdb.GridClass.FOG_VOLUME, True
                grid.transform = openvdb.createLinearTransform(cell)
                size = 12 + 2 * 32**3
                for k in range(count):
                    b = raw[8 + k * size : 8 + (k + 1) * size]
                    water = b[12:].view(np.uint16).reshape(32, 32, 32).astype(np.float32) * (8 / 65535)
                    grid.copyFromArray(water, ijk=tuple(int(q) for q in b[:12].view(np.int32)), tolerance=1e-4)
                openvdb.write(path, [grid])
            data = bpy.data.volumes.new("spray")
            data.filepath = path
            data.materials.append(self.mat)
            o = bpy.data.objects.new("spray", data)
            # The clouds fit together like bricks. Where two faces lie in exactly the same place, a ray that
            # leaves one cloud never gets into the next, and a hard-edged piece is missing from the spray.
            o.location = [0.007 * len(self.shown) * f for f in (1.0, 0.7, 0.45)]
            bpy.context.scene.collection.objects.link(o)
            self.shown.append(o)


class Screen:
    """The windscreen from inside, in the rain. Drops land on it, the wind pushes them up the
    glass, the wiper takes them away once a second, and new ones land behind it.

    `parts` are the car's own objects, whose axes are its own: x ahead, y left, z up.
    """

    SWEEP, BEAT = math.radians(47), 1.15  # half the wiper's angle; seconds there and back

    def __init__(self, parts, body):
        named = lambda n: next(o for o in parts if o.name.split(".")[0] == n)
        glass, self.wiper = named("body__glass"), named("body__rubber")
        # The pane runs on under the black border, which `cockpit` takes away: so does the rain on it.
        v, sides = [], []
        for o in (glass, named("body__frit")):
            sides += [tuple(i + len(v) for i in q.vertices) for q in o.data.polygons if q.center.x > 0.6]
            v += [tuple(o.matrix_basis @ q.co) for q in o.data.vertices]
        v = np.array(v)
        # The pane as a height over the car's floor plan, so that it can be laid out finely.
        from mathutils.bvhtree import BVHTree

        tree = BVHTree.FromPolygons([tuple(p) for p in v], sides)
        rows, columns = 260, 420
        x, y = np.meshgrid(np.linspace(0.6, v[:, 0].max(), rows), np.linspace(v[:, 1].min(), v[:, 1].max(), columns), indexing="ij")
        hits = [tree.ray_cast(Vector((a, b, 3)), Vector((0, 0, -1)))[0] for a, b in zip(x.ravel(), y.ravel())]
        there = np.array([h is not None for h in hits])
        p = np.array([tuple(h) if h is not None else (a, b, 0) for h, a, b in zip(hits, x.ravel(), y.ravel())])
        faces = quads(rows, columns, flip=True)
        faces = faces[there[faces].all(1)]
        w = np.array([self.wiper.matrix_basis @ q.co for q in self.wiper.data.vertices])
        tip = w[w[:, 0] < w[:, 0].min() + 0.02].mean(0)
        self.arm = self.take(named("body__trim"), lambda p: abs(p.y) < 0.0125 and w[:, 0].min() - 0.002 < p.x < 1.306 and p.z > 0.707)
        a = np.array([self.arm.matrix_basis @ q.co for q in self.arm.data.vertices])
        foot = a[a[:, 0] > a[:, 0].max() - 0.02].mean(0)
        self.foot, self.long = foot, float(np.linalg.norm(tip - foot))
        along = (tip - foot) / self.long
        self.normal = np.cross(along, (0, 1, 0))
        self.normal *= np.sign(self.normal[2])
        across = np.cross(self.normal, along)
        from_foot = p - foot
        u, t = from_foot @ across, from_foot @ along
        self.angle, self.reach = np.arctan2(u, t), np.hypot(u, t)
        self.rng = np.random.default_rng(8)
        self.o = mesh("water on the screen", p + np.array(self.normal) * 0.002, faces, self.water(), uv=np.stack([u, t], -1), points={"age": np.zeros((len(p), 3))})
        self.o.parent, self.body = body, body
        self.rest = [(o, o.matrix_basis.copy()) for o in (self.wiper, self.arm)]
        for m in glass.data.materials:
            b = m.node_tree.nodes.get("Principled BSDF") if m else None
            if b:
                b.inputs["Alpha"].default_value = 0.05
        self.show(0.0)

    @staticmethod
    def take(o, where):
        """Cuts the faces that lie `where` out of an object, as one of their own."""
        import bmesh

        q = o.copy()
        q.data = o.data.copy()
        bpy.context.scene.collection.objects.link(q)
        for thing, keep in ((q, True), (o, False)):
            b = bmesh.new()
            b.from_mesh(thing.data)
            gone = [f for f in b.faces if all(where(o.matrix_basis @ v.co) for v in f.verts) != keep]
            bmesh.ops.delete(b, geom=gone, context="FACES")
            b.to_mesh(thing.data)
            b.free()
        return q

    def water(self):
        n = Nodes("water on the screen")
        uv, age = n.uv(), n.split(n.point("age"))
        height = 0.0
        for size, stretch, slow, least, most, share in ((110.0, 0.5, 1.1, 0.14, 0.34, 0.07), (260.0, 0.65, 0.9, 0.14, 0.38, 0.14), (620.0, 0.85, 0.7, 0.14, 0.40, 0.24)):
            # A `share` of the pattern's cells holds a drop, that lands at a time of its own: most are blown off at once.
            at = n.add("ShaderNodeMapping", {"Vector": uv, "Scale": (1.0, stretch, 1.0)}).outputs[0]
            cell = n.add("ShaderNodeTexVoronoi", {"Vector": at, "Scale": size, "Randomness": 0.95})
            dice = n.split(cell.outputs["Color"])
            born = n.math("MULTIPLY", dice[0], slow)
            grown = n.math("MULTIPLY", n.math("SUBTRACT", age[0], born), 9.0, clamp=True)
            grown = n.math("MULTIPLY", grown, n.math("LESS_THAN", dice[2], share))
            wide = n.math("MULTIPLY", n.math("MULTIPLY_ADD", n.math("POWER", dice[1], 2.0), most - least, least), grown)
            dome = n.math("SUBTRACT", 1.0, n.math("DIVIDE", cell.outputs["Distance"], n.math("MAXIMUM", wide, 0.001)))
            dome = n.math("MULTIPLY", n.math("POWER", n.math("MAXIMUM", dome, 0.0), 0.7), n.math("MULTIPLY", wide, 0.42 / size))
            height = n.math("MAXIMUM", height, dome)
        # Behind the blade a thin film is left, in streaks along its way, that dries in a moment.
        film = n.noise(n.add("ShaderNodeCombineXYZ", {0: n.math("MULTIPLY", age[1], 260.0), 1: n.math("MULTIPLY", age[2], 1.5)}).outputs[0], 1.0, 2)
        film = n.math("MULTIPLY", film, n.math("MULTIPLY", n.math("EXPONENT", n.math("MULTIPLY", age[0], -7.0)), 0.0012))
        wet = n.math("MULTIPLY", n.math("MULTIPLY", height, 1 / 0.0003, clamp=True), 0.55)
        normal = n.add("ShaderNodeBump", {"Height": n.math("ADD", height, film), "Strength": 1.0, "Distance": 1.0}).outputs[0]
        drop = n.add("ShaderNodeBsdfRefraction", {"Color": (0.97, 0.98, 1.0, 1), "Roughness": 0.10, "IOR": 1.33, "Normal": normal}).outputs[0]
        shine = n.add("ShaderNodeBsdfGlossy", {"Color": (1, 1, 1, 1), "Roughness": 0.03, "Normal": normal}).outputs[0]
        drop = n.add("ShaderNodeMixShader", {0: 0.05, 1: drop, 2: shine}).outputs[0]
        clear = n.add("ShaderNodeMixShader", {0: n.math("MULTIPLY", film, 90.0, clamp=True), 1: n.add("ShaderNodeBsdfTransparent", {"Color": (0.93, 0.95, 0.95, 1)}).outputs[0], 2: shine}).outputs[0]
        n.t.nodes.remove(n.b)
        n.t.links.new(n.add("ShaderNodeMixShader", {0: wet, 1: clear, 2: drop}).outputs[0], n.t.nodes["Material Output"].inputs["Surface"])
        return n.mat

    def swing(self, t):
        """The wiper's angle: quick in the middle, a moment's rest at either end."""
        return self.SWEEP * np.clip(1.12 * np.cos(2 * np.pi * np.asarray(t, float) / self.BEAT), -1, 1)

    def show(self, t):
        """The glass and the wiper `t` seconds into the shot."""
        ago = np.arange(0, 2.4, 0.008)
        path = self.swing(t - ago)
        age = np.full(len(self.angle), 2.4)
        # From the oldest pass to the newest, each clears what it crosses.
        for a, b, when in list(zip(path[1:], path[:-1], ago[:-1]))[::-1]:
            low, high = min(a, b) - 0.004, max(a, b) + 0.004
            age[(self.angle >= low) & (self.angle <= high)] = when
        edge = smooth(self.long * 0.985, self.long * 1.0, self.reach) + smooth(0.06, 0.05, self.reach)
        age = age + (2.4 - age) * np.clip(edge, 0, 1)
        colour = np.stack([age, self.reach, self.angle, np.ones_like(age)], -1).astype(np.float32)
        self.o.data.color_attributes["age"].data.foreach_set("color", colour.ravel())
        self.o.data.update()
        turn = Matrix.Translation(self.foot) @ Matrix.Rotation(-float(self.swing(t)), 4, Vector(self.normal)) @ Matrix.Translation(-Vector(self.foot))
        for o, rest in self.rest:
            o.matrix_basis = turn @ rest
