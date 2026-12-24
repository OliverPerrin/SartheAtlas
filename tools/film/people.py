"""The terraces and the people behind the rail. Metres, +X forward, turns in radians.

Call load(assets) once, then crowd(seats, wet, seed, near=False), marshal(kind,
place, turn, wet) and truck(place, turn, wet). Seats are ((x,y,z), turn) at
foot level. Optionally add a third item, True for seated or False for standing.
stands(circuit, eye, reach) builds treads and returns seats within reach of
the camera positions in eye (same convention as place.buildings).
For 'rail', put the barrier 0.45 m ahead, top at rail_height (default 1.09 m).
The keys follow the scene clock (24 fps), including shutter samples.

To make people.blend, run Blender -b --factory-startup --disable-autoexec
-P tools/film/people.py -- <source> <assets>. Only the head uses outside data.
From https://github.com/makehumancommunity/makehuman at
a8bc2d54ff0ac92e78ff71431b1023eda42bf482, take makehuman/data/3dobjs/base.obj
and makehuman/data/targets/macrodetails/{name}.target for the names in FACES.
Each file's header releases it under CC0 (MakeHuman hm08, September 2020).
Put each in its own subdirectory of <source>, named after the file stem.
"""

import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from shade import Nodes, boxes, flat, mesh, quads, smooth

KINDS = ("watch", "wave", "fold", "rail", "radio", "crouch")
POSES = (
    "lap",
    "folded",
    "phone",
    "drink",
    "point",
    "clap",
    "rest",
    "lap",
    "phone",
    "folded",
    "drink",
    "rest",
    "pocket",
    "point",
    "rest",
    "phone",
    "clap",
    "folded",
    "drink",
    "pocket",
    "rest",
    "folded",
    "flag",
    "rest",
)
COATS = (
    "15171a",
    "242833",
    "11161b",
    "2e333b",
    "434545",
    "29354b",
    "242628",
    "3b4133",
    "4f5348",
    "19263b",
    "45413e",
    "62666b",
    "292d32",
    "862636",
    "bb912e",
    "465f79",
    "366269",
    "b9b8ae",
    "9e4626",
    "bdbab5",
)
FACES = [
    f"{a}-{b}-{c}" for a, c in (("caucasian", "young"), ("asian", "young"), ("african", "young"), ("caucasian", "old")) for b in ("male", "female")
]


def rgb(h):
    return (np.array(list(bytes.fromhex(h))) / 255) ** 2.2


def load(assets):
    """Only read the meshes a shot uses."""
    global library, models
    library, models = str(Path(assets) / "people.blend"), {}


def fetch(names, wet):
    prefix = "rain." if wet else "dry."
    missing = sorted({prefix + n for n in names} - models.keys())
    if missing:
        with bpy.data.libraries.load(library, link=False) as (_, here):
            here.meshes = missing.copy()
        models.update(zip(missing, here.meshes))
    return [models[prefix + n] for n in names]


def put(data, place, turn):
    o = bpy.data.objects.new(data.name, data)
    o.location, o.rotation_euler.z = place, turn
    bpy.context.scene.collection.objects.link(o)
    return o


def marshal(kind, place, turn, wet=True, rail_height=1.09):
    """Rail height is measured from the soles. Only the arm follows it."""
    index = KINDS.index(kind) if isinstance(kind, str) else kind
    data = fetch(KINDS, wet)[index]
    if KINDS[index] == "rail" and rail_height != 1.09:
        data = data.copy()
        weight = np.empty(len(data.vertices), np.float32)
        data.attributes["rail"].data.foreach_get("value", weight)
        points = np.empty((len(weight), 3), np.float32)
        for part in [data.vertices] + [k.data for k in data.shape_keys.key_blocks]:
            part.foreach_get("co", points.ravel())
            points[:, 2] += (rail_height - 1.09) * weight
            part.foreach_set("co", points.ravel())
    return put(data, place, turn)


def truck(place, turn, wet=True):
    return put(fetch(["truck"], wet)[0], place, turn)


def terraces(circuit, eye, reach):
    """Style 5 in buildings.rs is one quad per stand, low edge facing the track."""
    eyes = np.atleast_2d(eye)[:, :2]
    info, d, t = circuit.info, circuit.data["buildings"], circuit.tiles
    slopes, solid = [], []
    for tile, (faces, corners) in enumerate(zip(info["building_runs"], info["corner_runs"])):
        if not faces["count"]:
            continue
        x = t["west"] + (tile % t["columns"]) * t["width"]
        y = t["north"] + (tile // t["columns"]) * t["depth"]
        if np.linalg.norm(eyes - [x + 250, -y - 250], axis=1).min() > reach + 580:
            continue
        a = corners["start"]
        p = d["place"][a : a + corners["count"]]
        pos = np.stack([x - 128 + p[:, 0] / 64, -(y - 128 + p[:, 2] / 64), p[:, 1] / 64 - 100], 1)
        start = faces["start"] // 3
        triangles = d["index"][start : start + faces["count"] // 3]
        seats = (p[:, 3] & 15) == 5
        solid.append(pos[triangles[~seats[triangles[:, 0]]]])
        for q in pos[seats].reshape(-1, 4, 3):
            order = q[:, 2].argsort()
            low, high = q[order[:2]], q[order[2:]]
            along = low[1] - low[0]
            side = unit(along)
            run = high.mean(0) - low.mean(0)
            back = unit(run * [1, 1, 0])
            width, depth = np.linalg.norm(along), np.linalg.norm(run[:2])
            local = (eyes - low.mean(0)[:2]) @ np.stack([side[:2], back[:2]], 1)
            closest = np.clip(local, [-width / 2, 0], [width / 2, depth])
            if np.linalg.norm(local - closest, axis=1).min() <= reach:
                slopes.append((low.mean(0), side, back, width, depth, run[2]))
    if not slopes:
        return
    triangles = np.concatenate(solid)
    low, high = triangles.min(1), triangles.max(1)
    for origin, side, back, width, depth, rise in slopes:
        radius = width * 0.5 + depth + 2
        nearby = ((low < origin + radius) & (high > origin - radius)).all(1)
        walls = (triangles[nearby] - origin) @ np.stack([side, back, Z], 1)
        yield origin, side, back, width, depth, rise, walls


def clear(points, walls):
    """Leave room for arms, flag tips and umbrellas, including at posts and roof edges."""
    free = np.ones(len(points), bool)
    # Broad phase in the stand's frame. Test projected edge normals as well for diagonal walls.
    margin = np.array([0.88, 1.07])
    for tri in walls:
        lo, hi = tri.min(0), tri.max(0)
        possible = (points[:, 2] + 2.56 >= lo[2]) & (points[:, 2] < hi[2])
        if not possible.any():
            continue
        for k in (0, 1):
            possible &= (points[:, k] >= lo[k] - margin[k]) & (points[:, k] <= hi[k] + margin[k])
        idx = np.flatnonzero(possible & free)
        if len(idx):
            normals = (tri - np.roll(tri, 1, 0))[:, [1, 0]] * [1, -1]
            span = tri[:, :2] @ normals.T
            extent = abs(normals) @ margin
            q = points[idx, :2] @ normals.T
            free[idx] &= ((q < span.min(0) - extent) | (q > span.max(0) + extent)).any(1)
    return free


def stands(circuit, eye, reach, seed=31):
    """Build stepped treads over the measured slope, leaving aisles between blocks."""
    steps, frames, chairs, seats = [], [], [], []
    for origin, side, back, width, depth, rise, walls in terraces(circuit, eye, reach):
        turn = np.arctan2(-back[1], -back[0])
        rows = round(depth / 0.8)
        pitch, up = depth / rows, rise / rows
        columns = int((width - 1.8) / 0.5) + 1
        if columns < 2:
            continue
        # One seed per structure keeps the same gaps when the next camera sees it.
        rng = np.random.default_rng([seed, *np.abs(np.round(origin * 64)).astype(int)])
        col, row = np.meshgrid(np.arange(columns), np.arange(rows))
        u = (col - (columns - 1) * 0.5) * 0.5
        v = (row + 0.5) * pitch
        z = (row + 1) * up + 0.024
        grid = np.stack([u, v, z], -1)
        usable = clear(grid.reshape(-1, 3), walls).reshape(u.shape)

        def at(x, y, h, origin=origin, side=side, back=back):
            return origin + x * side + y * back + h * Z

        half = width / 2
        aisle = (col + 12) % 29 < 2
        groups = rng.random(u.shape)
        occupied = (groups > 0.068) & (np.roll(groups, 1, axis=1) > 0.035)
        sitting = rng.random(u.shape) < (0.55 + 0.24 * np.cos(0.92 * row + 0.23 * col))
        for j in range(rows):
            h = z[j, 0]
            steps.append((at(0, v[j, 0], h - up * 0.5 - 0.022), (pitch * 0.5, half, up * 0.5 + 0.022), turn))
            # Two low risers between treads where people climb the aisle.
            for k in np.flatnonzero(aisle[j]):
                steps.append((at(u[j, k], v[j, k] + 0.25 * pitch, h + up * 0.25), (0.25 * pitch, 0.25, up * 0.25), turn))
            occupied_row = usable[j] & ~aisle[j]
            for first, last in np.flatnonzero(np.diff(np.r_[False, occupied_row, False])).reshape(-1, 2):
                mid = (u[j, first] + u[j, last - 1]) * 0.5
                frames.append((at(mid, v[j, 0] + 0.191, h + 0.34), (0.034, (last - first) * 0.25, 0.046), turn))
                for k in range(first, last, 4):
                    frames.append((at(u[j, k], v[j, 0] + 0.191, h + 0.166), (0.038, 0.036, 0.166), turn))
            for k in np.flatnonzero(occupied_row):
                a = u[j, k]
                chairs.append((at(a, v[j, k] + 0.173, h + 0.398), (0.164, 0.214, 0.029), turn))
                chairs.append((at(a, v[j, k] + 0.328, h + 0.546), (0.024, 0.21, 0.143), turn))
                if occupied[j, k]:
                    sit = bool(sitting[j, k])
                    feet = at(a + rng.uniform(-0.016, 0.016), v[j, k] - (0.183 if sit else 0.106) + rng.uniform(-0.023, 0.023), h)
                    seats.append((feet, turn, sit))
        # Step the side guard up with the terrace; keep the access aisles clear.
        for side_x in (-half + 0.09, half - 0.09):
            for j in range(rows):
                h = z[j, 0]
                frames.append((at(side_x, v[j, 0] - 0.5 * pitch, h + 0.5), (0.019, 0.019, 0.54 + up), turn))
                frames.append((at(side_x, v[j, 0], h + 1.015), (0.5 * pitch, 0.021, 0.023), turn))
        for h in (0.52, 1.04):
            frames.append((at(0, 0.033, h + up), (0.023, half, 0.023), turn))
        for x in np.linspace(-half + 0.11, half - 0.11, int(width / 2) + 1):
            frames.append((at(x, 0.033, 0.54 + up), (0.025, 0.025, 0.54), turn))
    if steps:
        boxes(steps, flat("terrace", (0.188, 0.18, 0.171)), "terrace")
        boxes(frames, flat("guardrail", (0.28, 0.29, 0.3), 0.42, 0.67), "guardrail")
        boxes(chairs, flat("seats", (0.038, 0.076, 0.134), 0.52), "seats")
    return seats


def crowd(seats, wet=True, seed=7, near=False):
    """Return one instancer per pose. Check neighbouring seats even across rows."""
    rng, taken, choices = np.random.default_rng(seed), {}, []
    flag_at = rng.integers(300)
    for p, turn, *sit in seats:
        x, y, z = np.floor(p).astype(int)
        avoid = set()
        for i in range(x - 1, x + 2):
            for j in range(y - 1, y + 2):
                for k in range(z - 1, z + 2):
                    avoid.update(taken.get((i, j, k), ()))
        lo, hi = ((0, 12) if sit[0] else (12, 24)) if sit else (0, 24)
        pool = [i for i in range(lo, hi) if i != 22]
        if wet and rng.random() < 0.79:
            pool = [i for i in pool if i not in (6, 20)]
        if len(choices) >= flag_at and hi == 24 and 22 not in avoid:
            i = 22
            flag_at = len(choices) + rng.integers(210, 391)
        else:
            i = int(rng.choice([i for i in pool if i not in avoid] or pool))
        taken.setdefault((x, y, z), []).append(i)
        choices.append((p, turn, i))
    names = [f"{'near' if near else 'far'}.{i:02}" for _, _, i in choices]
    rows = {}
    for (p, turn, i), data in zip(choices, fetch(names, wet)):
        w = rng.uniform(0.94, 1.05)
        scale = (w, w, rng.uniform(0.93, 1.07))
        tint = rgb(rng.choice(COATS)) * rng.uniform(0.55, 1.1 if wet else 1.4)
        rows.setdefault(data, []).append((p, (0, 0, turn + rng.uniform(-0.29, 0.29)), scale, tint))
    return [stand(data, *zip(*rows[data])) for data in rows]


def stand(data, points, turns, sizes, colours):
    """Instance the evaluated figure. A linked copy would deform once per seat in Cycles."""
    seats = bpy.data.meshes.new("seats")
    seats.from_pydata(points, [], [])
    for k, values in (("turn", turns), ("size", sizes), ("jersey", colours)):
        a = seats.attributes.new(k, "FLOAT_VECTOR", "POINT")
        a.data.foreach_set("vector", np.asarray(values, np.float32).ravel())
    o = put(seats, (0, 0, 0), 0)
    tree = bpy.data.node_groups.new("stand", "GeometryNodeTree")
    tree.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    add, link = tree.nodes.new, tree.links.new
    source = add("GeometryNodeObjectInfo")
    source.inputs["Object"].default_value = bpy.data.objects.new(data.name, data)
    source.inputs["As Instance"].default_value = True
    copies = add("GeometryNodeInstanceOnPoints")
    link(add("NodeGroupInput").outputs[0], copies.inputs["Points"])
    link(source.outputs["Geometry"], copies.inputs["Instance"])
    for k, socket in (("turn", "Rotation"), ("size", "Scale")):
        read = add("GeometryNodeInputNamedAttribute")
        read.data_type = "FLOAT_VECTOR"
        read.inputs["Name"].default_value = k
        link(read.outputs["Attribute"], copies.inputs[socket])
    link(copies.outputs[0], add("NodeGroupOutput").inputs[0])
    o.modifiers.new("crowd", "NODES").node_group = tree
    return o


# ---------------------------------------------------------------- tailoring
X, Y, Z = np.eye(3)
BLACK, WHITE, METAL = "191b20", "d5d4cb", "87898a"
ORANGE, TAPE, YELLOW = "f3611e", "a5aba4", "f8c407"


def unit(v):
    return v / np.linalg.norm(v)


def rotation(angle, axis="Z"):
    return np.array(Matrix.Rotation(angle, 3, axis)).T


def power(a, p):
    return np.sign(a) * abs(a) ** p


def finish(kind):
    if kind in finishes:
        return finishes[kind]
    n = Nodes(kind)
    colour = n.point("dye")
    if kind in ("coat", "shirt", "poncho"):
        tint = n.add("ShaderNodeAttribute", attribute_type="INSTANCER", attribute_name="jersey").outputs["Color"]
        colour = n.mix(1, colour, tint, "MULTIPLY")
    rough = {
        "metal": 0.33,
        "glass": 0.1,
        "lamp": 0.11,
        "raincoat": 0.72,
        "coat": 0.61,
        "poncho": 0.54,
        "skin": 0.52,
        "tape": 0.51,
        "paint": 0.34,
        "wet": 0.27,
        "beacon": 0.18,
        "windscreen": 0.09,
    }.get(kind, 0.78)
    vec = n.add("ShaderNodeTexCoord").outputs["Object"]
    if kind in ("coat", "raincoat", "shirt", "canvas", "poncho", "tape", "skin", "hair", "wet", "paint"):
        # Blotches are larger than a stitch. A few water tracks cut across the weave.
        weave = n.noise(vec, 550, 2)
        tone = n.noise(vec, 23 if kind != "skin" else 84, 3)
        colour = n.mix(0.37, colour, tone, "MULTIPLY")
        bump = weave
        if kind in ("coat", "raincoat", "poncho"):
            streaks = n.noise(n.scaled(vec, 1, 1, 0.075), 112, 2)
            runs = n.ramp(streaks, [(0.58, 1.0), (0.73, 0.53)])
            colour = n.mix(0.7, colour, runs, "MULTIPLY")
            drops = n.add("ShaderNodeTexVoronoi", {"Vector": vec, "Scale": 116}).outputs["Distance"]
            bead = n.ramp(drops, [(0.0, 1.0), (0.14, 0.0)])
            rough = n.math("SUBTRACT", rough, n.math("MULTIPLY", bead, 0.42))
            bump = n.math("ADD", weave, n.math("MULTIPLY", bead, 2.2))
            n.pbr(Sheen_Weight=0.075, Sheen_Roughness=0.75, Specular_IOR_Level=0.29)
        if kind in ("paint", "wet"):
            _, _, z = n.split(vec)
            grime = n.math("MULTIPLY", n.ramp(z, [(0.2, 0.87), (0.89, 0.44), (1.0, 0.15)]), tone)
            colour = n.mix(grime, colour, (0.093, 0.073, 0.052))
            rough = n.math("ADD", rough, n.math("MULTIPLY", grime, 0.46))
        n.pbr(Normal=n.bump(bump, 0.33, 0.00082))
    if kind == "poncho":
        colour = n.mix(0.63, colour, (0.55, 0.56, 0.528))
        n.pbr(Alpha=0.82)
    if kind == "tape":
        n.pbr(Metallic=0.18, Sheen_Weight=0.22)
    if kind == "windscreen":
        n.pbr(Alpha=0.58, Coat_Weight=0.34)
    if kind == "lamp":
        n.pbr(Emission_Color=(1, 0.9, 0.75, 1), Emission_Strength=2.4)
    if kind == "beacon":
        n.pbr(Emission_Color=(1, 0.25, 0.008, 1), Emission_Strength=5)
    if kind == "skin":
        n.pbr(Subsurface_Weight=0.31, Subsurface_Scale=0.0028, Specular_IOR_Level=0.32)
    if kind == "wet":
        n.pbr(Coat_Weight=0.22, Coat_Roughness=0.29)
    finishes[kind] = n.pbr(Base_Color=colour, Roughness=rough, Metallic=0.85 if kind == "metal" else 0.18 if kind == "tape" else 0)
    return n.mat


class Form:
    """Keep each figure in one shared mesh, including its keys."""

    def __init__(self):
        self.v, self.f, self.col, self.mat, self.slots, self.groups = [], [], [], [], [], {}
        self.count = 0
        self.phase = 0

    def add(self, v, f, dye, kind="canvas"):
        v = np.asarray(v).reshape(-1, 3)
        f = np.asarray(f)
        if f.shape[1] == 4:
            f = f[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
        self.v.append(v.copy())
        self.f.append(f + self.count)
        self.count += len(v)
        c = rgb(dye) if isinstance(dye, str) else dye
        self.col.append(np.broadcast_to(c, v.shape))
        if kind not in self.slots:
            self.slots.append(kind)
        self.mat.append(np.full(len(f), self.slots.index(kind), np.int32))

    def sheet(self, v, dye, kind="canvas", loop=False, flip=False):
        rows, cols = v.shape[:2]
        f = quads(rows, cols + loop, not flip)
        if loop:
            f = (f // (cols + 1)) * cols + f % (cols + 1) % cols
        self.add(v, f, dye, kind)
        return v

    def turn(self, start, origin, matrix, offset=0):
        for v in self.v[start:]:
            v[:] = (v - origin) @ matrix + origin + offset

    def tube(self, path, radii, dye, kind="canvas", n=10, axis=None, squash=1.0, shape=1.0, crease=0):
        """Parallel rings round a bent limb. Folds run on the bias and bunch at joints."""
        path = np.asarray(path, float)
        d = np.gradient(path, axis=0)
        if axis is None:
            axis = np.eye(3)[np.argmin(np.max(abs(d / np.linalg.norm(d, axis=1)[:, None]), axis=0))]
        b = np.cross(d, axis)
        b /= np.linalg.norm(b, axis=1)[:, None]
        a = np.cross(b, d)
        a /= np.linalg.norm(a, axis=1)[:, None]
        u = np.arange(n) * (2 * pi / n)
        t = np.linspace(0, 1, len(path))[:, None]
        r = np.broadcast_to(radii, (len(path),))[:, None]
        if crease:
            u = u + self.phase
            phi = 2 * pi * t * crease + self.phase + 2.7 * np.sin(2 * u + 5 * t) + 1.6 * np.sin(u - 9 * t)
            r = r * (
                1
                + 0.026 * np.sin(7 * u + t * 4)
                + 0.022 * np.cos(4 * u - t * 7)
                + 0.046 * np.sin(phi)
                - 0.029 * np.cos(phi * 2 + 1.7)
                + 0.018 * np.sin(12 * u + 8 * t)
                + 0.012 * np.sin(17 * u + 21 * t + np.cos(phi))
            )
            u = u - self.phase
        v = (
            path[:, None]
            + (a[:, None] * (power(np.cos(u), shape) * squash)[..., None] + b[:, None] * power(np.sin(u), shape)[None, :, None]) * r[..., None]
        )
        self.sheet(v, dye, kind, True)
        j = np.arange(1, n - 1)
        ends = np.stack([np.zeros_like(j), j + 1, j], 1)
        self.add(np.concatenate([v[0], v[-1]]), np.vstack([ends, ends[:, ::-1] + n]), dye, kind)
        return v

    def rod(self, p, q, r, dye=BLACK, kind="canvas", n=10):
        return self.tube([p, q], r, dye, kind, n)

    def ball(self, p, size, dye, kind="canvas", n=12, shape=1.0):
        u = np.arange(n)[None, :] * (2 * pi / n)
        t = np.linspace(-1.565, 1.565, n // 2 + 1)[:, None]
        v = np.stack(np.broadcast_arrays(np.cos(u) * np.cos(t), np.sin(u) * np.cos(t), np.sin(t)), -1)
        return self.sheet(p + power(v, shape) * size, dye, kind, True)

    def box(self, p, half, dye=BLACK, kind="canvas", bevel=0.002):
        """A flat box with narrow shoulders to catch soft skylight."""
        x, y, z = half
        r = min(bevel, x * 0.45, y * 0.45, z * 0.45)
        v = []
        for h, inset in ((-z, r), (-z + r, 0), (z - r, 0), (z, r)):
            v.append(
                [
                    (sx * (x - inset - i * r), sy * (y - inset - (1 - i) * r), h)
                    for sx, sy, j in [(1, 1, 0), (-1, 1, 1), (-1, -1, 0), (1, -1, 1)]
                    for i in (j, 1 - j)
                ]
            )
        v = np.array(v) + p
        self.sheet(v, dye, kind, True)
        for row, sign in [(v[0], -1), (v[-1], 1)]:
            self.add(row, np.array([[0, j, j + 1] for j in range(1, 7)])[:, ::sign], dye, kind)

    def make(self, name):
        o = mesh(name, np.concatenate(self.v), np.concatenate(self.f), points={"dye": np.concatenate(self.col)})
        for kind in self.slots:
            o.data.materials.append(finish(kind))
        o.data.polygons.foreach_set("material_index", np.concatenate(self.mat))
        return o


def heads(source):
    """Read just the face topology and eye centres. Keep the target offsets in head space."""
    verts, groups = [], {}
    for line in (source / "base/base.obj").read_text().splitlines():
        if line.startswith("v "):
            verts.append([float(line.split()[i]) for i in (3, 1, 2)])
        if line.startswith("g "):
            group = groups.setdefault(line.split()[1], [])
        if line.startswith("f "):
            group.append([int(s.split("/")[0]) - 1 for s in line.split()[1:]])
    v = np.array(verts)
    f = np.array(groups["body"])
    f = f[v[f, 2].min(1) > 5.89]
    keep, index = np.unique(f.ravel(), return_inverse=True)
    variants = []
    for name in FACES:
        a = np.loadtxt(source / name / (name + ".target"))
        p = v.copy()
        p[a[:, 0].astype(int)] += a[:, [3, 1, 2]]
        eye = p[groups["joint-l-eye"]].mean((0, 1))
        variants.append(np.vstack([p[keep], eye]) - [eye[0] - 0.65, 0, eye[2]])
    return np.array(variants) * 0.1, index.reshape(-1, 4)


def face(b, i, skin, hair, female, far):
    people, faces = head_data
    race = (0, 0, 1, 0, 3, 2, 0, 0, 1, 3, 0, 2)[i % 12]
    part = 0.59 + (i % 5) * 0.09
    v = people[2 * race + female] * part + people[female] * (1 - part)
    v *= [1, 0.97 + 0.025 * (i % 4), 1.03 - 0.019 * (i % 3)]
    v, eye = v[:-1], v[-1]
    x, y, z = v.T
    # Ease the neckline into the tailored collar below the hinge of the jaw.
    v[:, :2] *= (1 - 0.34 * smooth(-0.087, -0.132, z) * smooth(0.093, 0.048, x))[:, None]
    side = abs(y)
    # Move the jaw and cheekbones independently of the eye centres.
    jaw = smooth(-0.022, -0.095, z) * smooth(-0.058, 0.015, x)
    nose = np.exp(-(((z + 0.031) / 0.024) ** 2) - (y / 0.016) ** 2) * smooth(0.077, 0.097, x)
    cheek = np.exp(-(((z + 0.027) / 0.032) ** 2) - ((side - 0.046) / 0.025) ** 2) * smooth(0.012, 0.06, x)
    age = (i in (4, 9, 16, 21)) + 0.28 * (i % 4 == 0)
    y += jaw * y * 0.16 * cos(i * 4.8) + 0.002 * sin(i) * nose + cheek * y * 0.083 * sin(2.17 * i)
    x += nose * 0.008 * cos(2.9 * i) + jaw * 0.006 * sin(i * 5.2) + cheek * 0.004 * cos(i)
    z -= jaw * 0.006 * cos(3 * i) + cheek * 0.003 * age
    mouth = np.exp(-(((z + 0.068) / 0.016) ** 2)) * smooth(0.068, 0.084, x)
    z += mouth * ((0.004 * sin(i * 1.72) + 0.001) * smooth(0.009, 0.028, side) + 0.055 * y)
    # Narrow the aperture, especially under the brow facing the light.
    lids = np.exp(-(((side - 0.031) / 0.016) ** 4) - (z / 0.012) ** 2) * smooth(0.051, 0.073, x)
    z -= lids * (0.0009 + 0.0012 * smooth(-0.002, 0.003, z) + 0.00038 * sin(i))
    x += 0.0016 * lids
    lip = np.exp(-(((z + 0.066) / 0.008) ** 2) - (y / 0.025) ** 4) * (x > 0.079)
    brow = np.exp(-(((z - 0.018 + 17 * (side - 0.032) ** 2) / 0.004) ** 2) - ((side - 0.032) / 0.023) ** 6) * (x > 0.057)
    sockets = np.exp(-((z / 0.013) ** 2) - ((side - 0.032) / 0.019) ** 2) * (x > 0.047)
    blush = np.exp(-(((z + 0.025) / 0.024) ** 2) - ((side - 0.042) / 0.025) ** 2) * (x > 0.05)
    c = rgb(skin) * (1 - 0.56 * sockets[:, None] - lip[:, None] * [0.12, 0.53, 0.48] - blush[:, None] * [0.01, 0.18, 0.12])
    c *= 1 - (0.45 * b.wet * cheek + 0.7 * nose)[:, None] * [0.016, 0.39, 0.32]
    c *= 1 - age * np.exp(-(((z + 0.013) / 0.005) ** 2) - ((side - 0.034) / 0.022) ** 2)[:, None] * 0.21
    beard = np.zeros_like(x)
    if not female:
        beard = smooth(-0.02, -0.052, z + 0.9 * (side - 0.05)) * smooth(0.029, 0.056, x) * smooth(-0.047, -0.076, z)
        beard = np.maximum(beard, np.exp(-(((z + 0.055) / 0.006) ** 2) - (y / 0.026) ** 4) * (x > 0.075))
        beard *= (1 - lip) * (0.24, 0.49, 0.77)[i % 3]
    beard *= 0.87 + 0.12 * np.cos(1700 * y + 730 * x) * np.sin(2300 * z)
    w = np.maximum(beard, brow)[:, None]
    b.add(v, faces, c * (1 - w) + rgb(hair) * w, "skin")
    for s in (-1, 1):
        p = eye * [1, s, 1]
        b.ball(p, 0.0152, "a89787", "glass", 10 if far else 24)
        b.ball(p + X * 0.014 - Z * 0.0011, (0.0025, 0.0065, 0.0065), "2d231e", "glass")
        if not far:
            b.ball(p + X * 0.0155 - Z * 0.0011, (0.001, 0.0034, 0.0034), "090706", "glass")
            b.ball(p + [0.0163, 0.001, 0.002], 0.00085, "dfdbd5", "glass", 6)
            # Shallow arc of lashes above each iris.
            u = np.linspace(-1, 1, 13)
            lid = np.stack([0.0167 - 0.0045 * u * u, 0.013 * u, 0.002 - 0.003 * u * u], 1) + p
            b.tube(lid, 0.00072, "392721", "hair", 5, X)
            # Follow the actual brow ridge, including the older heads.
            arc = []
            for a in np.linspace(0.013, 0.052, 11):
                h = 0.015 + 0.003 * sin(i + s) - 14 * (a - 0.032) ** 2
                d = (y - s * a) ** 2 + (z - h) ** 2 + (x < 0.05)
                j = d.argsort()[:4]
                arc.append([np.average(x[j], weights=1 / (d[j] + 1e-6)) + 0.001, s * a, h])
            b.tube(arc, np.linspace(0.0032, 0.0008, 11), hair, "hair", 6)
    if not female and i % 3 == 2 and not far:
        # Roughened offset shell along jaw and chin.
        f = faces[beard[faces].mean(1) > 0.27]
        p = v + unit_rows(v + [0, 0, 0.045]) * (0.0005 + 0.002 * beard[:, None])
        b.add(p, f, rgb(hair) * 0.63 + c * 0.21, "hair")


def unit_rows(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-8)


def head(b, i, at, wet, crew, skin, female, coat, kind, far):
    start = len(b.v)
    hood = wet and (i % 4 != 1 if not crew else i % 2 == 0)
    cap = (not hood and (crew or wet or i % 4 != 0)) or (hood and i % 3 == 0)
    hair = ("281e1b", "51362a", "191617", "865c3a", "7a736a", "211c19", "423023", "b38850", "251a12", "9a9489", "44332e", "201b1c")[i % 12]
    face(b, i, skin, hair, female, far)
    colour = ("222532", "494a50", "99232c", "223448", "c9cbcc")[i % 5] if not crew else (ORANGE if wet or i in (0, 4) else BLACK)
    if not hood:
        t = np.linspace(0, 1, 13)[:, None]
        a = np.arange(40)[None, :] * pi / 20
        edge = -0.63 + 1.18 * smooth(-0.38, 0.9, np.cos(a)) + 0.05 * np.cos(7 * a + i)
        phi = edge + (pi / 2 - edge) * t
        r = np.cos(phi) * (1 + 0.038 * np.sin(15 * a + 4 * t) + 0.027 * np.sin(8 * a - 7 * t))
        v = np.stack([0.108 * r * np.cos(a) - 0.006, 0.086 * r * np.sin(a), 0.127 * np.sin(phi)], -1)
        if cap:
            v[:, :, 2] = np.minimum(v[:, :, 2], 0.041)
            v[:, :, :2] *= 0.95
        b.sheet(v, hair, "hair", True)
        if not far and not cap:
            # Individual wisps break the hairline under grazing light.
            for j in range(120):
                root = v[:8, j // 3].copy()
                root += (v[:8, (j // 3 + 1) % 40] - root) * (j % 3) / 3
                root += unit_rows(root) * (0.003 + 0.005 * sin(i + 11 * j))
                root[:, 1] += np.linspace(-0.015, 0.016, 8)
                root[0, 2] -= 0.012 * abs(sin(j + i))
                b.tube(root, [0.00025, 0.001, 0.002, 0.003, 0.004, 0.004, 0.003, 0.001], rgb(hair) * (0.84 + 0.33 * cos(i + 7 * j)), "hair", 4, Y)
        if female and not crew:
            # Tie back longer hair below the cap. Loose strands follow the ears.
            for s in (-1, 1):
                for j in range(3 if far else 13):
                    f = j / (3 if far else 13)
                    q = [
                        [-0.021, s * 0.066, 0.032],
                        [-0.061 + 0.081 * f, s * 0.074, -0.023],
                        [-0.063 + 0.065 * f, s * 0.079, -0.078],
                        [-0.083 + 0.084 * f, s * 0.089, -0.139 + 0.024 * sin(i + j)],
                    ]
                    b.tube(q, [0.008, 0.011, 0.006, 0.001], rgb(hair) * (0.84 + 0.3 * cos(j + i)), "hair", 5)
            b.tube(
                [[-0.075, 0, -0.021], [-0.127, 0, -0.028], [-0.144, 0.016, -0.069], [-0.151, 0.025, -0.145]],
                [0.037, 0.026, 0.033, 0.014],
                hair,
                "hair",
                12,
                Y,
            )
    if cap:
        crown = b.tube(
            [[-0.004, 0, z] for z in [0.021, 0.028, 0.066, 0.093, 0.112, 0.122, 0.126]],
            [0.09, 0.091, 0.088, 0.077, 0.057, 0.032, 0.004],
            colour,
            "canvas",
            24,
            X,
            1.21,
            0.88,
        )
        if not far:
            for j in range(0, 24, 4):
                b.tube(crown[:, j], 0.0014, rgb(colour) * 0.72, "canvas", 5)
        y = np.linspace(-1, 1, 19)[None, :]
        t = np.array([0, 1, 1, 0, 0])[:, None]
        z = np.array([0, 0, 0.004, 0.004, 0])[:, None]
        b.sheet(np.stack(np.broadcast_arrays(0.052 + t * (0.125 - 0.083 * y**2), 0.079 * y, 0.033 - 0.018 * y**2 - 0.012 * t + z), -1), colour)
        b.ball([0, 0, 0.126], (0.008, 0.008, 0.005), colour)
    if hood:
        a = np.arange(36)[None, :] * pi / 18
        t = np.linspace(0, 1, 24)[:, None]
        phi = t * 2.27
        r = np.sin(phi) * (1 + 0.03 * np.sin(7 * a + 6 * t) + 0.018 * np.cos(13 * a - 6 * t))
        z = 0.151 * r * np.sin(a) - 0.022 - 0.058 * np.maximum(0, -np.sin(a)) ** 2
        x = -0.152 * np.cos(phi) + 0.025 * t + 0.019 * t * np.sin(a)
        v = np.stack([x, r * 0.127 * np.cos(a), z], -1)
        b.sheet(v, coat, kind, True, True)
        b.tube(np.vstack([v[-1], v[-1, 0]]), 0.005, coat, kind, 6, X)
        for s in (-1, 1):
            b.ball([-0.055, s * 0.046, -0.127], (0.096, 0.092, 0.097), coat, kind)
    if crew:
        for s in (-1, 1):
            y = s * (0.123 if hood else 0.084)
            b.ball([-0.015, y, -0.012], (0.049, 0.027, 0.061), BLACK, "canvas", 16, 0.74)
            b.ball([-0.015, y + s * 0.021, -0.012], (0.044, 0.02, 0.055), "373a3c", "paint", 16, 0.73)
            b.box([-0.015, y + s * 0.041, -0.011], (0.019, 0.003, 0.004), YELLOW)
            b.rod([-0.015, y + s * 0.039, -0.008], [-0.018, y + s * 0.027, 0.066], 0.005, METAL, "metal")
        a = np.linspace(0, pi, 23)
        b.tube(np.stack([a * 0 - 0.017, (abs(y) + 0.034) * np.cos(a), 0.029 + 0.105 * np.sin(a)], 1), 0.008, BLACK, "canvas", 8, X, 2.3)
    elif not wet and i % 3 == 1:
        b.rod([0.095, -0.035, 0], [0.095, 0.035, 0], 0.003)
        for s in (-1, 1):
            b.ball([0.091, s * 0.036, -0.002], (0.009, 0.033, 0.022), "24262a", "glass", 16, 0.76)
            b.rod([0.091, s * 0.063, 0.005], [-0.021, s * 0.078, 0.014], 0.003)
    b.turn(
        start,
        np.zeros(3),
        rotation(0.05 * sin(i * 1.53), "X") @ rotation(0.06 + 0.064 * wet + 0.048 * cos(i), "Y") @ rotation(0.38 * sin(3.7 * i)),
        at,
    )


def hand(b, p, d, side, skin, pose, glove):
    """Index to little finger, with a separate opposed thumb round a grip."""
    hold = pose in ("wave", "flag", "fold", "drink", "phone", "radio", "umbrella")
    wide = pose in ("drink", "radio", "phone")
    down = pose in ("rail", "lap", "crouch")
    f = X if hold or down else unit(X + 0.82 * Z) if pose == "clap" else d
    if pose == "folded":
        f = unit(-0.51 * X - side * Y + 0.17 * Z)
    if pose == "point":
        f = unit(0.7 * X + side * 0.71 * Y + 0.12 * Z)
    normal = -Z if down else -X if pose == "folded" else unit(-side * Y - 0.49 * X) if pose == "rest" else -side * Y
    across = unit(np.cross(f, normal))
    normal = unit(np.cross(across, f))
    m = np.stack([f, normal, across])
    dye, kind = ("484741", "canvas") if glove else (skin, "skin")
    start = len(b.v)
    b.ball([0, 0, 0], (0.054, 0.026 if glove else 0.021, 0.044 if glove else 0.04), dye, kind, 14, 0.82)
    for j in range(4):
        a = (j - 1.5) * 0.021 * side
        curl = 0.018 if pose == "point" and j == 0 else 1.48 if hold or pose == "point" else 0.14 if pose == "clap" else 0.24 + 0.085 * j
        length = [0.077, 0.084, 0.078, 0.063][j] * (1.13 if wide else 1.0)
        q = [0.038 if not hold else 0.022, 0, a]
        path = [q]
        for k, w in enumerate((0.46, 0.31, 0.23)):
            angle = curl * (k + 0.17)
            q = q + length * w * np.array([cos(angle), sin(angle), 0.035 * (j - 1.5) * side])
            path.append(q)
        b.tube(path, np.array([0.012, 0.011, 0.0095, 0.007]) * (1.17 if glove else 1), dye, kind, 7, Z)
        b.ball(q, 0.008, dye, kind, 6)
    b.tube(
        [
            [-0.023, 0.004, -0.025 * side],
            [-0.015, 0.033, -0.045 * side],
            [0.016, 0.054 if hold else 0.031, -0.042 * side],
            [0.036, 0.056 if hold else 0.032, -0.031 * side],
        ],
        [0.021, 0.017, 0.013, 0.009],
        dye,
        kind,
        8,
        Z,
    )
    if glove:
        b.box([0, -0.025, 0], (0.023, 0.004, 0.031), "222425")
    if pose == "rail":
        # The thumb lies along the top flange. Fingers curl past its outside edge.
        for part in b.v[start:]:
            part[:, 1] = np.minimum(part[:, 1], 0.026 + np.maximum(0, part[:, 0] - 0.052) * 0.58)
    b.turn(start, np.zeros(3), m, p)
    return p + normal * (0.038 if wide else 0.029) + f * 0.017


def trouser(b, path, r, cloth, pants, s, crew):
    """Tension across the kneecap, stacking over the boot and behind the bent knee."""
    t = np.linspace(0, 9, 72)[:, None]
    u = np.arange(26)[None, :] * pi / 13
    c = np.stack([np.interp(t[:, 0], np.arange(10), v) for v in np.array(path).T], 1)
    c[1:-1] = 0.25 * c[:-2] + 0.5 * c[1:-1] + 0.25 * c[2:]
    axis = unit_rows(np.gradient(c, axis=0))
    x = unit_rows(np.cross(Y, axis))
    y = np.cross(axis, x)
    radius = np.interp(t, np.arange(10), r)
    front = np.cos(u)
    compression = 1 - axis[16] @ axis[-8]
    phase = b.phase + s
    radius = radius + 0.0035 * np.cos(5 * u + t * 0.48 + phase)
    for k in range(4):
        line = 1.4 + k * 0.43 + 0.24 * np.cos(2 * u + phase + 1.3 * k)
        radius += 0.008 * fold(t - line, 0.146)
    for k in range(3):
        line = 4.1 + 0.95 * k + 0.48 * np.cos(u + 2.2 * k + phase)
        radius += 0.010 * fold(t - line, 0.27) * (0.2 + smooth(0.53, -0.9, front) * (0.65 + 0.55 * compression))
    radius += 0.008 * fold(t - 7.6 - 0.5 * np.sin(u - 0.29 * phase), 0.26)
    v = c[:, None] + (x[:, None] * power(front, 0.86)[..., None] + 0.92 * y[:, None] * power(np.sin(u), 0.86)[..., None]) * radius[..., None]
    dye = rgb(pants) * np.ones_like(v)
    if crew:
        dirt = np.exp(-(((t - 5.2) / 1.08) ** 2)) * smooth(0.15, 0.98, front)
        dirt += 0.7 * (1 - smooth(1.0, 2.2, t))
        dye *= 1 - (dirt[..., None] * [0.36, 0.19, 0.02])
        if b.wet:
            dye *= 1 - 0.18 * smooth(5, 7, t)[..., None] * smooth(-0.24, 0.75, front)[..., None]
    v[:, :, 2] = np.maximum(0.001, v[:, :, 2])
    b.sheet(v, dye.reshape(-1, 3), cloth, True)
    return v


def legs(b, hip, i, seated, crouch, crew, pants, cloth, bulk, n):
    for s in (-1, 1):
        foot = np.array([s * 0.098 * sin(2 * i + 1), s * (0.143 + 0.043 * cos(i)), 0])
        knee = np.array([0.04 + s * 0.031 * sin(i + 1), s * 0.107, 0.493])
        if seated:
            knee = np.array([0.043, s * (0.144 + 0.037 * cos(i)), 0.516])
        if crouch:
            foot = np.array([0.083 if s > 0 else -0.362, s * 0.18, 0])
            knee = np.array([0.193 if s > 0 else 0.056, s * 0.16, 0.49 if s > 0 else 0.073])
        h = hip + Y * s * 0.086
        ankle = foot + Z * 0.117
        a = len(b.v)
        sole = foot + X * 0.045
        b.tube(
            [sole + Z * z for z in (0, 0.012, 0.034, 0.04)],
            [0.049, 0.054, 0.054, 0.05],
            BLACK if crew or i % 3 else WHITE,
            "canvas",
            16,
            X,
            2.52,
            0.65,
        )
        b.tube(
            [sole + X * x + Z * z for x, z in [(0, 0.032), (0, 0.057), (-0.021, 0.083), (-0.046, 0.12), (-0.046, 0.154)]],
            [0.051, 0.052, 0.05, 0.049, 0.044],
            BLACK if crew else ("28272a", "5a5651", "373946", "b5b3ab")[i % 4],
            "canvas",
            16,
            X,
            np.array([2.52, 2.49, 2.04, 1.36, 1.15])[:, None],
            0.72,
        )
        if n > 12:
            for j in range(4):
                bottom = foot + X * (0.046 + j * 0.014) + Z * (0.125 - j * 0.011)
                b.rod(bottom - Y * 0.032, bottom + Y * 0.032, 0.003, "74716b", "canvas", 6)
        b.turn(a, foot, rotation(s * (0.16 + 0.13 * sin(i))))
        if crew:
            shin = knee - ankle
            boot = b.tube(
                [
                    ankle - 0.054 * Z,
                    ankle,
                    ankle + 0.07 * shin,
                    ankle + 0.15 * shin,
                    ankle + 0.25 * shin,
                    ankle + 0.36 * shin,
                    ankle + 0.438 * shin,
                    ankle + 0.445 * shin,
                    ankle + 0.471 * shin,
                ],
                [0.053, 0.061, 0.065, 0.062, 0.069, 0.077, 0.082, 0.087, 0.086],
                "212224",
                "canvas",
                24,
                Y,
            )
            trim(b, boot[-2:], "323336", "canvas")
            trim(b, boot[2:4], "171819", "canvas")
            if not crouch or s > 0:
                for j in range(2, 7):
                    pt = boot[j, 18]
                    b.rod(pt - Y * 0.026 + X * 0.001, pt + Y * 0.026 + X * 0.001, 0.003, "454443", "canvas", 6)
        first = 0.385 if crew else 0
        a = ankle + (knee - ankle) * first
        path = [
            a - Z * 0.023,
            a,
            0.72 * a + 0.28 * knee,
            0.3 * a + 0.7 * knee,
            0.1 * a + 0.9 * knee,
            knee,
            0.89 * knee + 0.11 * h,
            0.63 * knee + 0.37 * h,
            0.32 * knee + 0.68 * h,
            h + Z * 0.02,
        ]
        r = np.array([0.065, 0.072, 0.076, 0.076, 0.079, 0.085, 0.085, 0.092, 0.096, 0.088]) * bulk
        if crew:
            r[:2] = [0.046, 0.056]
        v = trouser(b, path, r, cloth, pants, s, crew)
        if crew:
            trim(b, v[19:27])
            b.box(0.48 * knee + 0.52 * h + Y * s * 0.091, (0.056, 0.012, 0.067), pants, cloth)
            b.box(0.48 * knee + 0.52 * h + Y * s * 0.102 + Z * 0.042, (0.057, 0.007, 0.017), "da4309", cloth)


def fold(x, width):
    """A rolled edge of cloth with a hollow directly below it."""
    u = x / width
    return np.exp(-u * u) - 0.76 * np.exp(-((u + 1.27) ** 2))


def trim(b, v, dye=TAPE, kind="tape", loop=True, depth=0.002):
    """Cut the trim from the draped surface so it follows every crease."""
    delta = np.roll(v, -1, 1) - np.roll(v, 1, 1) if loop else np.gradient(v, axis=1)
    normal = unit_rows(np.cross(delta, np.gradient(v, axis=0)))
    outside = v + normal * depth
    b.sheet(outside, dye, kind, loop)
    for j in (0, -1):
        b.sheet(np.stack([v[j], outside[j]]), dye, kind, loop)
    return outside


def torso(b, hip, lean, bulk, female, crew, coat, kind, tee, poncho, n):
    """Tailor the front and back as one piece. Leave two openings for set-in sleeves."""
    j = np.arange(65)[:, None]
    a = np.arange(40)[None, :] * pi / 20
    u = power(np.cos(a), 0.84)
    w = power(np.sin(a), 0.84)

    def profile(values):
        return np.interp(j, [0, 2, 9, 15, 20, 24, 33, 43, 51, 57, 61, 64], values)

    h = profile([-0.068, -0.055, 0.018, 0.082, 0.121, 0.151, 0.23, 0.328, 0.427, 0.508, 0.531, 0.55])
    h += (0.091 if hip[2] < 0.62 else 0.033 if crew else 0) * (1 - smooth(0, 18, j))
    half = profile([0.167, 0.181, 0.178, 0.171, 0.156, 0.172, 0.163, 0.167, 0.175, 0.163, 0.126, 0.078])
    depth = profile([0.12, 0.129, 0.126, 0.125, 0.114, 0.133, 0.121, 0.128, 0.121, 0.087, 0.077, 0.066])
    if not crew:
        half += 0.012 * (1 - smooth(14, 30, j))
        depth += 0.008 * (1 - smooth(14, 30, j))
    if poncho:
        h -= 0.093 * (1 - smooth(0, 32, j))
        half += 0.097 * (1 - smooth(0, 42, j))
        depth += 0.043 * (1 - smooth(0, 36, j))
    if tee:
        depth *= 0.923
    waist = (1 - smooth(23, 52, j)) * smooth(3, 22, j)
    half = half * (1 + (bulk - 1) * (0.4 + waist)) - 0.014 * female * waist
    depth *= 1 + (bulk - 1) * (0.5 + waist)
    # Lines of tension converge under the raised arm and at the side seams.
    side = abs(w)
    phase = b.phase
    h = h - 0.024 * side * smooth(50, 58, j) + 0.006 * w * cos(phase)
    sag = 0.021 * (1 - side) * smooth(13, 22, j) * (1 - smooth(24, 38, j))
    if crew:
        h -= sag
    relief = 0.004 * np.cos(8 * a + 2 * h + phase) * (1 - smooth(42, 59, j))
    for k in range(3):
        centre = 0.302 - 0.052 * k + (0.067 + 0.029 * k) * (side - 0.69) + w * 0.041 * sin(phase + 3 * k)
        relief += (0.013 - 0.002 * k) * fold(h - centre, 0.017 + 0.005 * k) * (0.18 + 0.82 * side)
    for k in range(4):
        centre = 0.028 + k * 0.042 + 0.025 * np.sin(3 * a + k + phase)
        relief += 0.010 * fold(h - centre, 0.012 + 0.002 * k) * (0.55 + 0.45 * np.cos(a * 3 + k))
    relief += 0.007 * fold(side - 0.45 - 0.79 * (h - 0.38), 0.095) * smooth(0.2, 0.4, h)
    if tee:
        relief *= 0.65
    depth = depth + 0.018 * female * (u > 0) * np.exp(-(((h - 0.373) / 0.071) ** 2))
    x = (depth + relief) * u + lean * h + 0.009 * smooth(0.346, 0.55, h)
    y = (half + relief) * w
    z = h + 0.006 * np.sin(a * 4 + phase) * (1 - smooth(0, 13, j))
    v = hip + np.stack([x, y, z], -1)
    b.holes = {}
    first = b.count + (v.size // 3 if poncho else 0)
    ids = np.arange(65 * 40).reshape(65, 40)
    faces = quads(65, 41, True)
    faces = ((faces // 41) * 40 + faces % 41 % 40).reshape(64, 40, 4)
    keep = np.ones((64, 40), bool)
    for s in (-1, 1):
        mid = 10 if s == 1 else 30
        lo, hi = mid - 3, mid + 3
        keep[43:57, lo:hi] = False
        ring = np.r_[ids[50:43:-1, lo], ids[43, lo:hi], ids[43:57, hi], ids[57, hi:lo:-1], ids[57:50:-1, lo]]
        if s < 0:
            ring = np.roll(ring, -20)
        b.holes[s] = (first + ring, v.reshape(-1, 3)[ring])
    dye = rgb(coat) * np.ones_like(v)
    if poncho:
        inner = hip + (v - hip) * [0.68, 0.72, 0.97]
        b.sheet(inner, "28323d", "canvas", True)
    if b.wet:
        dye *= (1 - 0.26 * smooth(0.393, 0.507, z) - 0.12 * (1 - smooth(0, 0.08, z)))[..., None]
    b.add(v, faces[keep], dye.reshape(-1, 3), kind)
    trim(b, v[:3], coat, kind)
    if crew:
        trim(b, v[27:33])
        trim(b, v[14:19], BLACK, "canvas", depth=0.004)
        p = v[16, 0] + X * 0.008
        b.box(p, (0.008, 0.034, 0.021), "41403d", "metal")
        b.box(p + X * 0.008, (0.004, 0.021, 0.013), BLACK)
        for k in (3, 15, 23, 35):
            trim(b, v[32:60, k : k + 3])
    if not tee:
        b.tube(v[:, 0] + 0.003 * X, 0.005, "8d3519" if crew else "29292b", "canvas", 6, Y)
        b.box(v[-4, 0] + X * 0.009, (0.006, 0.006, 0.017), METAL, "metal")
        for s in (-1, 1):
            if crew:
                q = trim(b, v[35:46, s * np.arange(1, 6) if s > 0 else np.arange(-5, 0)], "cc471c", kind, False, 0.007)
                q = trim(b, q[-4:], ORANGE, kind, False, 0.005)
                b.ball(q[1, 2] + X * 0.004, 0.005, METAL, "metal")
            else:
                q = v[11:25, s * 4] + X * 0.004
                b.tube(q, 0.004, BLACK, "canvas", 6, X)
    shoulder = hip + [lean * 0.48, 0, 0.48]
    base = shoulder + [0.019 + lean * 0.071, 0, 0.065]
    if tee:
        b.tube(np.vstack([v[-1], v[-1, 0]]), 0.007, coat, kind, 8, Z)
    else:
        # Collar rolled down at the zip, high at the nape.
        t = np.linspace(0, 1, 10)[:, None]
        q = v[-1] + t[..., None] * np.stack([0.016 * u + 0.007, 0.013 * w, (0.067 if b.wet else 0.044) - 0.021 * u - 0.012 * (u > 0.96)], -1)
        q += 0.004 * np.sin(3 * a + 5 * t)[..., None] * X
        b.sheet(q, coat, kind, True)
        b.tube(np.vstack([q[-1], q[-1, 0]]), 0.004, coat, kind, 6, Z)
        lining = q.copy()
        lining[:, :, :2] = (lining[:, :, :2] - base[:2]) * 0.94 + base[:2]
        b.sheet(lining, "4b352d" if crew else "252527", "canvas", True, True)
    if not crew and n > 12 and b.index in (3, 8, 11, 14, 17):
        p = v[31, 0] + [0.025, 0.009, 0]
        strap = "862629" if tee else "343947"
        for s in (-1, 1):
            b.tube([base + Y * s * 0.077, v[53, s * 3] + X * 0.01, v[43, s * 2] + X * 0.02, p], 0.006, strap, "canvas", 6, X, 0.42)
        b.box(p - Z * 0.052, (0.004, 0.039, 0.054), WHITE, "paint")
        b.box(p - Z * 0.021 + X * 0.005, (0.001, 0.037, 0.014), strap)
        b.box(p - Z * 0.078 + X * 0.005, (0.001, 0.02, 0.008), "5d6060")
    return shoulder


def sleeve(b, s, a, elbow, wrist, coat, kind, crew, tee, bulk):
    """Round the shoulder, then gather excess length on the inside of the elbow."""
    indices, opening = b.holes[s]
    upper, lower = unit(elbow - a), unit(wrist - elbow)
    bend = unit(np.cross(upper, lower))

    # Carry the grain of the fabric from the armhole, rotating it with the arm.
    def carry(direction, way, vector):
        axis = np.cross(direction, way)
        return vector + np.cross(axis, vector) + np.cross(axis, np.cross(axis, vector)) / (1 + direction @ way)

    along = carry(Y * s, upper, X)
    angle = np.arange(40) * pi / 20
    around = np.cos(angle)[:, None] * along + np.sin(angle)[:, None] * np.cross(upper, along)
    end = carry(upper, lower, around)
    j = np.arange(61)[:, None]
    t = j / 60
    f = smooth(0.37, 0.61, t)
    centre = (a + 0.121 * upper) + (elbow - a - 0.121 * upper) * t / 0.43
    centre = centre * (1 - f) + (elbow + (wrist - elbow) * (t - 0.43) / 0.57) * f
    normal = unit_rows(around[None] * (1 - f[..., None]) + end[None] * f[..., None])
    # Concave side buckles. The outside stays taut over the point of the elbow.
    inside = around @ np.cross(bend, upper)
    turn = 1 - upper @ lower
    r = np.interp(t, [0, 0.19, 0.35, 0.46, 0.62, 0.84, 0.94, 1], [0.071, 0.066, 0.062, 0.062, 0.063, 0.052, 0.052, 0.039]) * bulk
    theta = angle + b.phase + s
    r = r + 0.003 * np.cos(6 * theta + t * 2)
    for k in range(4):
        line = 0.304 + 0.085 * k + 0.05 * np.cos(theta + 1.82 * k)
        r += 0.012 * fold(t - line, 0.028) * (0.26 + 0.74 * smooth(-0.85, 0.52, inside)) * min(1.35, turn + 0.37)
    r += 0.008 * fold(t - 0.9 + 0.04 * np.cos(3 * theta), 0.036)
    r += 0.006 * fold(t - 0.78 - 0.074 * np.cos(theta), 0.04)
    v = centre[:, None] + normal * r[..., None]
    f = np.linspace(0, 1, 12)[1:-1, None, None]
    # The sleeve cap spans the shoulder point, with a short seam in the armpit.
    cap = a + around * 0.082 * bulk
    cap[:, 1] += s * 0.016
    bridge = (1 - f) ** 2 * opening + 2 * f * (1 - f) * cap + f * f * v[0]
    v = np.concatenate([bridge, v[:13] if tee else v])
    dye = rgb(coat) * np.ones_like(v)
    if b.wet:
        dye *= (1 - 0.27 * smooth(a[2] - 0.086, a[2] + 0.013, v[:, :, 2]) - 0.15 * smooth(0.83, 1, np.linspace(0, 1, len(v)))[:, None])[..., None]
    start = b.count
    b.sheet(v, dye.reshape(-1, 3), kind, True)
    # Stitch the two open boundaries, sharing vertices and normals.
    f = np.stack([indices, np.roll(indices, -1), start + np.roll(np.arange(40), -1), start + np.arange(40)], 1)
    b.f.append(f[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3))
    b.mat.append(np.full(80, b.slots.index(kind), np.int32))
    if crew:
        trim(b, v[47:54])
    hem = trim(b, v[-4:], coat, kind, depth=0.002)
    if not tee:
        b.sheet(np.stack([hem[-1], wrist + 0.73 * (hem[-1] - wrist)]), coat, kind, True)
        b.tube(
            [wrist - 0.017 * lower, wrist + 0.011 * lower, wrist + 0.022 * lower], [0.033, 0.036, 0.03], "373839" if crew else "212326", "canvas", 16
        )


def radio(b, p):
    b.box(p, (0.026, 0.034, 0.067), BLACK, "canvas", 0.009)
    b.box(p + [0.026, 0, 0.026], (0.002, 0.023, 0.015), "636e5c", "glass")
    for j in range(6):
        b.box(p + [0.026, 0, -0.008 - j * 0.008], (0.003, 0.024, 0.002), "393c3e")
    b.rod(p + [0, -0.021, 0.06], p + [0, -0.022, 0.17], 0.005)
    b.rod(p + [0, 0.02, 0.06], p + [0, 0.02, 0.081], 0.011)


def props(b, pose, p, i, at):
    if pose == "drink":
        b.tube([p + z * Z for z in (-0.065, 0.066, 0.069, 0.074)], [0.029, 0.04, 0.043, 0.041], "b38a53", "paint", 20)
        b.rod(p + 0.073 * Z, p + 0.079 * Z, 0.042, WHITE, "paint", 20)
    if pose == "phone":
        q = at + X * 0.366 - Z * 0.028
        b.box(q, (0.007, 0.079, 0.039), "202228", "paint", 0.006)
        b.box(q - X * 0.007, (0.001, 0.073, 0.034), "4e5861", "glass")
        for y in (0.044, 0.063):
            b.rod(q + [0, y, 0.022], q + [0.01, y, 0.022], 0.008, "161820", "glass")
    if pose == "radio":
        radio(b, p)
    if pose == "umbrella":
        top = p + [-0.068, 0.098, 0.94 if i == 6 else 0.768]
        shaft = unit(top - p)
        b.rod(p, top + 0.031 * shaft, 0.007, METAL, "metal")
        b.rod(p - shaft * 0.118, p + shaft * 0.052, 0.015)
        for j in range(8):
            u = np.linspace(0, 1, 7)[None, :]
            t = np.linspace(0.004, 1, 9)[:, None]
            a = (u + j) * pi / 4
            r = t * 0.503 * (1 - 0.058 * np.sin(pi * u))
            v = np.stack([r * np.cos(a), r * np.sin(a), -0.185 * t**1.72 + 0.02 * t * np.sin(pi * u)], -1) + top
            b.sheet(v, "333b49" if i == 6 else ("9c2931" if j % 2 else "c0bdb4"), "raincoat", flip=True)
            b.tube(v[:, 0] - Z * 0.004, 0.003, METAL, "metal", 5)
            b.rod(top - 0.303 * shaft, v[5, 0], 0.003, METAL, "metal", 5)
    if pose == "fold":
        d = unit([0.32, -0.12, -0.95])
        b.rod(p - 0.18 * d, p + 0.845 * d, 0.012, "b19368")
        b.tube([p + t * d for t in (0.08, 0.18, 0.42, 0.68, 0.819)], [0.02, 0.048, 0.041, 0.034, 0.023], YELLOW, "canvas", 16, Y, 1, 0.88, 3)
    if pose == "flag":
        b.rod(p - 0.137 * Z, p + 0.838 * Z, 0.009, WHITE)
        u, t = np.meshgrid(np.linspace(0, 0.46, 17), np.linspace(0, 0.29, 7))
        v = np.stack([0.21 * u + 0.038 * np.sin(22 * u + t * 4) * u / 0.46, -u, 0.82 - t - 0.19 * u + 0.018 * np.sin(17 * u)], -1) + p
        for j, c in enumerate(("214989", "deded4", "a92828")):
            b.sheet(v[:, 5 * j : 5 * j + 6], c)
    if pose == "wave":
        b.pivot, b.pole = p, b.count
        b.rod(p - 0.173 * Z, p + 0.96 * Z, 0.013, "c8ac7f", "canvas", 16)
        b.rod(p - 0.18 * Z, p - 0.08 * Z, 0.017)
        b.cloth = b.count
        u, t = np.meshgrid(np.linspace(0, 0.87, 33), np.linspace(0.356, 0.947, 24))
        b.sheet(p + np.stack([0 * u, -u, t], -1), YELLOW)
        b.end = b.count


def arms(b, i, shoulder, at, pose, seated, crew, skin, coat, kind, tee, bulk, n):
    for s in (-1, 1):
        a = shoulder + Y * s * 0.167 * bulk - Z * 0.018
        action = pose
        if pose in ("point", "drink", "wave", "rail", "radio", "fold", "umbrella", "flag") and s > 0:
            action = "lap" if seated else "rest"
        if action == "rest" and not seated and (i + s) % 4 == 1:
            action = "pocket"
        if action == "pocket" and i == 19 and s < 0:
            action = "rest"
        if action == "rest" and seated:
            action = "lap"
        target = {
            "lap": [0.008 + 0.046 * sin(s * i + 1), s * (0.131 + 0.032 * cos(i)), 0.624],
            "rest": a + [0.091 + 0.122 * sin(i * s + 1), s * 0.046, -0.632],
            "point": a + [0.577, 0.321 * s, 0.066],
            "drink": shoulder + [0.304, s * 0.172, -0.208],
            "phone": at + [0.352, s * 0.098, -0.028],
            "folded": shoulder + [0.164, -s * 0.156, -0.239 + s * 0.051],
            "clap": shoulder + [0.374, s * 0.147, -0.05 + s * 0.027],
            "pocket": shoulder + [0.046, s * 0.102, -0.463],
            "watch": shoulder + [0.212, s * 0.049, -0.362 + s * 0.024],
            "wave": shoulder + [0.362, -0.451, 0.141],
            "rail": [0.45, -0.19, 1.116],
            "fold": shoulder + [0.27, -0.182, -0.293],
            "radio": at + [0.155, -0.085, -0.085],
            "crouch": [0.284, s * 0.167, 0.582 if s > 0 else 0.437],
            "umbrella": shoulder + [0.224, -0.137, 0.084 if i == 6 else -0.035],
            "flag": shoulder + [0.28, -0.173, -0.061],
        }
        p = np.asarray(target[action])
        d = unit(p - a)
        pole = np.array([-0.34, s * 0.37, -1])
        if action in ("rest", "pocket", "folded", "watch"):
            pole = np.array([-1, s * 0.55, -0.4])
        if action == "folded":
            pole = np.array([0.33, s * 0.23, -1.0])
        l = np.linalg.norm(p - a)
        elbow = (p + a) / 2 + unit(pole - d * (pole @ d)) * np.sqrt(max(0.002, 0.337**2 - l * l * 0.25))
        if action == "folded":
            elbow = shoulder + [0.118 + s * 0.017, s * 0.183, -0.295 + s * 0.027]
        f = unit(p - elbow)
        wrist = p - f * 0.042
        if action == "rail":
            wrist = p - X * 0.076 + Z * 0.028
            f = unit(wrist - elbow)
        path = [
            a - 0.049 * unit(elbow - a),
            a,
            0.82 * a + 0.18 * elbow,
            0.4 * a + 0.6 * elbow,
            0.08 * a + 0.92 * elbow,
            elbow,
            0.85 * elbow + 0.15 * wrist,
            0.57 * elbow + 0.43 * wrist,
            0.15 * elbow + 0.85 * wrist,
            wrist,
            wrist + f * 0.018,
        ]
        axis = unit(np.cross(elbow - a, wrist - elbow))
        start = b.count
        if action == "wave":
            b.arm = start
        sleeve(b, s, a, elbow, wrist, coat, kind, crew, tee, bulk)
        if tee:
            b.tube(path[2:], np.array([0.057, 0.054, 0.044, 0.045, 0.046, 0.042, 0.031, 0.029, 0.027]) * bulk, skin, "skin", 18, axis)
            b.ball(elbow, 0.046 * bulk, skin, "skin", 14)
        if action == "rail":
            b.tube([wrist, p - X * 0.04, p], [0.033, 0.029, 0.024], "393937", "canvas", 12, Y)
        if action == "pocket":
            # The wrist disappears behind the welt.
            b.tube([wrist, p - X * 0.023, p - X * 0.033 - Z * 0.05], [0.029, 0.023, 0.019], skin, "skin", 10, X)
            b.rod(wrist - 0.042 * f, wrist - 0.027 * f, 0.034, BLACK)
        else:
            if action == "wave":
                b.glove = b.count
            grip = hand(b, p, f, s, skin, action, crew)
            if s < 0:
                props(b, action, grip, i, at)
        if action == "clap":
            b.groups[s] = start, b.count, elbow, p
        if action == "rail":
            b.groups["rail"] = start, b.count, elbow, p


def person(i, wet, crew, far=False):
    b = Form()
    b.index = i
    b.wet = wet
    b.phase = 2.7 * i
    pose = KINDS[i] if crew else "umbrella" if wet and i in (6, 20) else POSES[i]
    seated = not crew and i < 12
    crouch = pose == "crouch"
    female = int(i in ((2, 4) if crew else (1, 3, 5, 8, 10, 12, 16, 19, 21, 23)))
    skin = ("c18a6b", "ebb59b", "cd9371", "d39476", "be8363", "734737", "ac6b4c", "ce9977", "d7a079", "bc8367", "e7ad92", "593526")[i % 12]
    bulk = 0.965 + 0.084 * cos(i * 4.24) + 0.04 * wet - female * 0.065 + 0.021 * crew
    tee = not wet and not crew and i % 3 != 0 and pose != "pocket"
    poncho = wet and not crew and i in (0, 5, 13, 21)
    coat = ORANGE if crew else "ffffff"
    kind = ("raincoat" if wet else "canvas") if crew else ("poncho" if poncho else "coat" if wet else "shirt")
    pants = ORANGE if crew else ("293443", "27282d", "3c5063", "59564e", "1a1b1c")[i % 5]
    hip = np.array(
        [
            -0.36 if seated else -0.175 if crouch else -0.025,
            (0.023 if seated else 0.048) * sin(i * 4 + 0.65),
            0.54 if seated else 0.517 if crouch else 0.925,
        ]
    )
    lean = 0.35 + 0.22 * sin(i * 5) if seated else 0.512 if crouch else 0.22 if pose == "rail" else 0.07 + 0.08 * cos(i)
    n = 12 if far else 22
    legs(b, hip, i, seated, crouch, crew, pants, kind if crew else "canvas", bulk, n)
    shoulder = torso(b, hip, lean, bulk, female, crew, coat, kind, tee, poncho, n)
    at = shoulder + [0.075 + lean * 0.105, 0, 0.223 - 0.051 * lean - 0.016 * wet]
    b.tube([shoulder, at - [0.03, 0, 0.091], at - [0.021, 0, 0.033]], [0.074, 0.058, 0.057], skin, "skin", 16, Y)
    if crew and pose != "radio":
        radio(b, hip + [0.133 + lean * 0.12, 0.136, 0.132])
        b.tube(
            [
                hip + [0.133 + lean * 0.12, 0.133, 0.147],
                shoulder + [0.166, 0.118, -0.179],
                shoulder + [0.134, 0.101, -0.046],
                shoulder + [0.044, 0.112, 0.052],
            ],
            0.004,
            BLACK,
        )
    b.head = b.count
    head(b, i, at, wet, crew, skin, female, coat, kind, far)
    b.neck = at - Z * 0.104 - X * 0.038
    b.stop = b.count
    arms(b, i, shoulder, at, pose, seated, crew, skin, coat, kind, tee, bulk, n)
    b.hip = hip
    return b


# ---------------------------------------------------------------- motion
def flag(v, b, phase):
    """The hoist follows the staff. The fly lags and drops between strokes."""
    p = b.pivot
    angle = 0.52 + 0.78 * sin(phase)
    arm = np.array([0.042 * cos(phase), -0.084 * sin(phase), 0.083 * cos(phase - 0.4)])
    part = v[b.arm : b.pole]
    part += (1 - smooth(0.095, 0.56, np.linalg.norm(part - p, axis=1)))[:, None] * arm
    glove = v[b.glove : b.pole]
    glove[:] = (glove - p - arm) @ rotation(0.53 * angle, "X") + p + arm
    rod = v[b.pole : b.cloth]
    rod[:] = (rod - p) @ rotation(angle, "X") + p + arm
    cloth = v[b.cloth : b.end]
    u, t = p[1] - cloth[:, 1], cloth[:, 2] - p[2]
    # Integrate short strips to keep the free edge from stretching on reversals.
    base = np.stack([u * 0, -t * sin(angle), t * cos(angle)], 1)
    reach = u / 12
    for j in range(12):
        q = (j + 0.5) * reach
        lag = phase - 3.1 * q
        a = 0.52 + 0.78 * np.sin(lag)
        across = -0.82 * np.cos(lag) * np.cos(a)
        down = -0.54 - 0.72 * np.cos(lag) * np.sin(a)
        ripple = 0.32 * np.sin(17 * q + 5 * t - phase * 2) + 0.18 * np.sin(30 * q - 11 * t - phase)
        base += reach[:, None] * unit_rows(np.stack([0.55 + ripple, across + ripple, down + 0.36 * ripple], 1))
    cloth[:] = p + arm + base


def animate(b, o, i, far):
    v = np.concatenate(b.v)
    # Rest the weight on one leg and let the opposite shoulder drop.
    shoulder = b.hip + 0.48 * Z
    tilt = 0.078 * sin(1.86 * i + 0.94)
    amount = smooth(b.hip[2] - 0.16, shoulder[2], v[:, 2])
    if "rail" in b.groups:
        start, end, elbow, p = b.groups["rail"]
        amount[start:end] *= smooth(0.14, 0.35, np.linalg.norm(v[start:end] - p, axis=1))
    offset = Y * (0.034 * sin(i * 1.3 + 0.42))
    v += amount[:, None] * ((v - shoulder) @ rotation(tilt, "X") + shoulder + offset - v)
    b.neck = (b.neck - shoulder) @ rotation(tilt, "X") + shoulder + offset
    if hasattr(b, "pole"):
        # Keep the grip rigid as the elbow follows the shoulder.
        b.pivot = (b.pivot - shoulder) @ rotation(tilt, "X") + shoulder + offset
        v[b.glove :] = (v[b.glove :] - b.pivot) @ rotation(-tilt, "X") + b.pivot
    o.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
    weights = np.zeros((len(v), 3), np.float32)
    weights[:, 0] = smooth(0.161, b.hip[2] + 0.33, v[:, 2])
    weights[b.head : b.stop, 1] = 1
    for key, (start, end, elbow, p) in b.groups.items():
        part = v[start:end]
        w = smooth(0, 0.26, (part - elbow) @ unit(p - elbow))
        if key == "rail":
            contact = 1 - smooth(0.11, 0.51, np.linalg.norm(part - p, axis=1))
            weights[start:end, 0] *= 1 - contact
            reach = np.zeros(len(v), np.float32)
            reach[start:end] = contact
            o.data.attributes.new("rail", "FLOAT", "POINT").data.foreach_set("value", reach)
        else:
            weights[start:end, 2] = -key * w
    if far:
        # Simplify before adding keys. Keep joint weights on the collapsed vertices.
        a = o.data.attributes.new("weights", "FLOAT_VECTOR", "POINT")
        a.data.foreach_set("vector", weights.ravel())
        mod = o.modifiers.new("distance", "DECIMATE")
        mod.ratio = 2390 / len(o.data.polygons)
        graph = bpy.context.evaluated_depsgraph_get()
        data = bpy.data.meshes.new_from_object(o.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
        old = o.data
        o.modifiers.clear()
        o.data = data
        bpy.data.meshes.remove(old)
        data.name = o.name
        v = np.empty((len(data.vertices), 3), np.float32)
        weights = np.empty_like(v)
        data.vertices.foreach_get("co", v.ravel())
        a = data.attributes["weights"]
        a.data.foreach_get("vector", weights.ravel())
        data.attributes.remove(a)
        assert len(data.polygons) <= 2500

    o.shape_key_add(name="rest")

    def key(name, points, frames, values):
        k = o.shape_key_add(name=name, from_mix=False)
        k.data.foreach_set("co", np.asarray(points, np.float32).ravel())
        k.slider_min = -1
        for frame, value in zip(frames, values):
            k.value = float(value)
            k.keyframe_insert("value", frame=int(frame))
        k.value = 0

    frames = np.arange(-16, 257, 4)
    phase = i * 2.412
    shift = np.sin(frames * (0.043 + 0.003 * (i % 6)) + phase)
    key("shift", v + weights[:, 0:1] * [0.012, 0.029, -0.004], frames, shift)
    a = 0.24 * np.sin(frames * 0.069 + phase) + 0.51 * np.tanh(np.sin(frames * 0.058 - 1.1 + 0.18 * cos(i)) * 2)
    for s in (-1, 1):
        turn = rotation(s * 0.455) @ rotation(0.056, "Y")
        key("follow" + str(s), v + weights[:, 1:2] * ((v - b.neck) @ turn + b.neck - v), frames, np.maximum(0, a * s))
    if 1 in b.groups:
        frames = np.arange(-10, 255, 2)
        key("clap", v + weights[:, 2:3] * [0, 0.126, 0], frames, (0.5 + 0.5 * np.cos(frames * (0.66 + 0.011 * i) + i)) ** 0.7)
    if hasattr(b, "pole"):
        frames = np.arange(-16, 257, 2)
        for j in range(12):
            points = v.copy()
            flag(points, b, j * pi / 6)
            d = abs((frames / 2 - j + 6) % 12 - 6)
            key(f"wave{j}", points, frames, np.maximum(0, 1 - d))


# ---------------------------------------------------------------- recovery
def recovery(wet):
    """A tilt tray, complete with winch, wheel chocks and a pair of work lights."""
    b = Form()
    paint = "wet" if wet else "paint"
    yellow, dark, steel, rubber = "ecb122", "30343a", "999d9d", "17191b"

    def panel(p, size, c=yellow, m=paint, r=0.04):
        b.box(p, size, c, m, r)

    panel([0, 0, 0.567], [3.24, 0.48, 0.152], dark, "metal")
    panel([-0.918, 0, 1.015], [2.973, 1.17, 0.079], steel, "metal")
    for j in range(17):
        panel([-0.9, 0.125 * (j - 8), 1.097], [2.96, 0.014, 0.006], "747b7d", "metal")
    # Cab corners and screen slope back under the visor.
    for h, z, w in ((0.336, 1.317, 1.083), (0.105, 2.618, 1.061)):
        panel([2.929, 0, z], [0.849, w, h], r=0.088)
    # Recessed cab with a dark rear bulkhead, seats and steering column.
    panel([2.112, 0, 2.074], [0.057, 1.01, 0.51], BLACK)
    panel([3.357, 0, 1.694], [0.313, 1.004, 0.092], "24282d")
    panel([2.846, 0, 2.503], [0.729, 1.018, 0.024], BLACK)
    for s in (-1, 1):
        panel([2.465, s * 0.531, 1.945], [0.09, 0.279, 0.341], "3f4246", "canvas", 0.078)
        panel([2.454, s * 0.531, 2.29], [0.092, 0.193, 0.117], "484b4e", "canvas", 0.08)
        panel([2.708, s * 0.531, 1.697], [0.264, 0.262, 0.062], "303439", "canvas")
        b.add(
            [[2.25, s * 1.019, 1.644], [3.684, s * 1.019, 1.644], [3.456, s * 1.019, 2.495], [2.25, s * 1.019, 2.495]],
            [[0, 1, 2, 3]],
            "19282f",
            "windscreen",
        )
    hub = np.array([3.127, 0.54, 1.903])
    b.rod([3.453, 0.54, 1.63], hub, 0.053)
    u = np.linspace(0, 2 * pi, 40)
    rim = hub + 0.223 * (np.cos(u)[:, None] * Y + np.sin(u)[:, None] * unit(X + 0.64 * Z))
    b.tube(rim, 0.021, BLACK, "canvas", 10, unit(Z - 0.64 * X))
    for j in (0, 19, 29):
        b.rod(hub, rim[j], 0.022)
    centre = np.array([3.66, 0, 2.087])
    rot = rotation(-0.26, "Y")
    v = centre + np.array([[0, -1.016, -0.495], [0, 1.016, -0.495], [0, 1.016, 0.495], [0, -1.016, 0.495]]) @ rot
    b.add(v, [[0, 1, 2, 3]], "213038", "windscreen")
    for i in range(4):
        b.rod(v[i - 1], v[i], 0.036, BLACK)
    panel([3.792, 0, 1.286], [0.046, 0.79, 0.308], BLACK)
    for j in range(8):
        panel([3.844, 0, 1.045 + 0.067 * j], [0.018, 0.757, 0.012], "505257", "metal")
    panel([3.58, 0, 0.722], [0.314, 1.086, 0.24], dark)
    panel([3.897, 0, 0.65], [0.009, 0.536, 0.096], BLACK)
    panel([3.913, 0, 0.674], [0.007, 0.242, 0.054], WHITE)
    panel([3.54, 0, 2.57], [0.224, 1.099, 0.039], dark)
    panel([2.932, 0, 2.817], [0.156, 0.95, 0.034], BLACK)
    panel([2.932, 0, 2.897], [0.147, 0.48, 0.054], steel, "metal")
    for j in range(7):
        panel([1.82, 0, 1.24 + 0.118 * j], [0.031, 1.064, 0.022], steel, "metal")

    panel([-3.61, 0, 0.462], [0.081, 1.12, 0.067], steel, "metal")
    for s in (-1, 1):
        panel([2.21, s * 0.995, 2.076], [0.13, 0.084, 0.55])
        panel([2.48, s * 1.015, 2.076], [0.028, 0.04, 0.51], BLACK)
        k = len(b.v)
        panel([3.588, s * 1.013, 2.08], [0.079, 0.063, 0.542])
        b.turn(k, [3.588, 0, 2.08], rotation(-0.26, "Y"))
        panel([2.925, s * 1.088, 1.626], [0.818, 0.013, 0.033], dark)
        panel([2.277, s * 1.097, 1.475], [0.12, 0.026, 0.037], BLACK)
        panel([2.114, s * 1.085, 1.325], [0.006, 0.01, 0.312], dark)
        panel([3.603, s * 1.09, 1.347], [0.008, 0.01, 0.291], dark)
        panel([3.678, s * 1.092, 1.211], [0.053, 0.021, 0.036], "df600d", "glass")
        panel([3.925, s * 0.785, 0.773], [0.045, 0.242, 0.114], BLACK)
        for j in range(2):
            panel([3.971, s * (0.671 + 0.193 * j), 0.79], [0.016, 0.082, 0.071], "d4d5c7", "lamp")
        panel([3.981, s * 0.994, 0.783], [0.016, 0.034, 0.079], "f68608", "glass")
        panel([3.921, s * 0.892, 0.542], [0.012, 0.121, 0.031], steel, "glass")
        b.rod([3.836, s * 0.859, 1.592], [3.802, s * 0.457, 1.75], 0.015)
        b.rod([3.807, s * 0.129, 1.761], [3.804, s * 0.912, 1.761], 0.018)
        b.tube([[3.503, s * 1.01, 2.465], [3.503, s * 1.297, 2.451], [3.503, s * 1.301, 1.725], [3.503, s * 1.068, 1.637]], 0.024, BLACK)
        for z, h in [(2.165, 0.199), (1.871, 0.08)]:
            panel([3.521, s * 1.291, z], [0.087, 0.134, h], BLACK, r=0.058)
            panel([3.437, s * 1.291, z], [0.006, 0.114, h - 0.01], steel, "glass")
        panel([2.928, s * 0.677, 2.741], [0.082, 0.049, 0.069], BLACK)
        panel([2.932, s * 0.703, 2.899], [0.144, 0.216, 0.062], "ec7309", "beacon")
        for j in range(5):
            panel([3.077, s * (0.537 + j * 0.083), 2.896], [0.009, 0.007, 0.054], "b55b04", "glass")
        panel([1.819, s * 1.074, 1.594], [0.069, 0.058, 0.535], yellow)
        panel([1.805, s * 1.062, 2.159], [0.088, 0.087, 0.067], BLACK)
        panel([1.719, s * 1.062, 2.159], [0.012, 0.079, 0.057], WHITE, "glass")
        panel([-0.918, s * 1.17, 1.041], [2.966, 0.037, 0.094])
        for j in range(12):
            x = -3.638 + j * 0.49
            panel([x, s * 1.209, 1.072], [0.215, 0.004, 0.023], TAPE, "tape")
            if j % 2:
                panel([x, s * 1.211, 0.996], [0.047, 0.008, 0.021], "de730f", "glass")
        panel([-0.087, s * 0.793, 0.633], [1.116, 0.3, 0.284], dark, "metal")
        for x in (-0.642, 0.466):
            panel([x, s * 1.103, 0.626], [0.534, 0.018, 0.229], "64696a", "metal")
            panel([x, s * 1.126, 0.709], [0.089, 0.011, 0.041], BLACK)
            panel([x, s * 1.142, 0.709], [0.058, 0.007, 0.029], steel, "metal")
        panel([-3.19, s * 0.939, 0.651], [0.352, 0.159, 0.189], BLACK)
        panel([-3.715, s * 0.894, 0.817], [0.042, 0.239, 0.069], "9c1511", "glass")
        for x in (2.706, -2.12):
            hub = [x, s * 0.943, 0.451]
            b.tube(
                [hub + Y * s * t for t in (-0.168, -0.157, -0.118, 0.111, 0.147, 0.161)],
                [0.356, 0.419, 0.451, 0.451, 0.425, 0.36],
                rubber,
                "canvas",
                48,
                X,
            )
            for t in (-0.087, -0.027, 0.027, 0.087):
                b.rod(hub + Y * (t - 0.018), hub + Y * (t + 0.018), 0.453, "222326", "canvas", 48)
            for t, r, c, m in [
                (0.164, 0.299, BLACK, "canvas"),
                (0.174, 0.276, steel, "metal"),
                (0.182, 0.234, "676d6e", "metal"),
                (0.196, 0.142, steel, "metal"),
                (0.218, 0.092, dark, "metal"),
            ]:
                b.rod(hub + Y * s * 0.144, hub + Y * s * t, r, c, m, 40)
            for j in range(10):
                radial = X * cos(j * pi / 5) + Z * sin(j * pi / 5)
                p = hub + radial * 0.198 + Y * s * 0.183
                b.rod(p, p + Y * s * 0.005, 0.037, BLACK, "canvas", 16)
                p = hub + radial * 0.116 + Y * s * 0.189
                b.rod(p, p + Y * s * 0.018, 0.014, dark, "metal", 6)
            a = np.linspace(-0.07, pi + 0.07, 35)
            arch = np.stack([np.cos(a), a * 0, np.sin(a)], 1)
            b.sheet(
                np.stack([hub + arch * r + Y * s * t for r, t in ((0.517, -0.228), (0.517, 0.213), (0.466, 0.213), (0.466, -0.228))]), dark, paint
            )
            panel([x - 0.511, s * 0.933, 0.354], [0.022, 0.211, 0.185], BLACK)
        for j in range(2):
            panel([3.441, s * 0.997, 0.543 + 0.233 * j], [0.176, 0.118, 0.028], steel, "metal")
        panel([1.59, s * 0.31, 1.239], [0.133, 0.043, 0.139], dark)
        for j in range(2):
            panel([1.323 - j * 0.233, s * 0.831, 1.17], [0.11, 0.142, 0.072], yellow)
    b.rod([1.59, -0.284, 1.257], [1.59, 0.284, 1.257], 0.104, steel, "metal", 32)
    b.rod([1.48, 0, 1.191], [0.975, 0, 1.113], 0.012, METAL, "metal")
    b.rod([2.48, -0.968, 2.72], [2.315, -0.968, 3.284], 0.009)
    return b


def build(source, assets):
    global head_data, finishes
    bpy.ops.wm.read_factory_settings(use_empty=True)
    finishes = {}
    head_data = heads(source)
    for wet in (True, False):
        prefix = "rain." if wet else "dry."
        for level in ("far", "near", "marshal"):
            for i in range(6 if level == "marshal" else 24):
                suffix = KINDS[i] if level == "marshal" else f"{level}.{i:02}"
                b = person(i, wet, level == "marshal", level == "far")
                o = b.make(prefix + suffix)
                animate(b, o, i, level == "far")
                print(o.name, len(o.data.polygons), flush=True)
        recovery(wet).make(prefix + "truck")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(assets / "people.blend"), compress=True)


if __name__ == "__main__":
    build(*map(Path, sys.argv[sys.argv.index("--") + 1 :]))
