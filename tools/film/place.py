"""The real circuit, built in Blender around one camera.

Ground, road, rails, trees and buildings come from the model the site itself
draws (public/data/twin, from IGN's laser scan and photographs). Close to the
road this adds what a scan does not hold: grain in the asphalt, blades of grass,
kerbs with a height, posts and wire.

x points east and y north, in metres from the track's origin; z is up.
"""
import math
import os

import bpy
import numpy as np
from drive import KERB, KERBED
from shade import Nodes, boxes, flat, lit, mesh, quads, smooth
from twin import load

TREES = ["broad_a", "broad_b", "broad_c", "pine_a", "pine_b", "fir_a", "bush_a", "bush_b"]


def soften(a, sigma):
    """Runs a gaussian along the lap, which closes on itself."""
    r = int(sigma * 3) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    return sum(w * np.roll(a, i, 0) for i, w in zip(range(-r, r + 1), k))


def between(a, at):
    """Smooth curve through the values of a closed run, at fractional indices."""
    n = len(a)
    i = np.floor(at).astype(int)
    t = (at - i).reshape(-1, *[1] * (a.ndim - 1))
    p, q, r, s = (a[(i + k) % n] for k in (-1, 0, 1, 2))
    return q + 0.5 * t * (r - p + t * (2 * p - 5 * q + 4 * r - s + t * (3 * (q - r) + s - p)))


class Circuit:
    def __init__(self, twin, photos):
        self.photos = photos
        self.info, self.data = info, _ = load(twin)
        lap, road = info["lap"], self.data["road"]
        self.length, self.n = lap["length"], lap["parts"] * lap["stations"]
        self.across = np.array(lap["across"])
        place = road["place"].reshape(-1, 4).astype(float)
        self.middle, self.side = soften(place[:, :2], 1.2), soften(place[:, 2:], 1.2)
        self.side /= np.linalg.norm(self.side, axis=1, keepdims=True)
        h = road["height"].reshape(-1, len(self.across)) / 100
        calm = soften(h, 2.2)
        near = np.abs(self.across) < 9
        self.height = np.where(near, calm, soften(h, 0.8))
        pair = lambda key, k: road[key].reshape(-1, 2) / k
        self.edge, self.kerb = soften(pair("edge", 20), 4), pair("kerb", 255)
        self.reach, self.rail, self.fence = pair("reach", 7), soften(pair("rail", 6), 6), pair("fence", 30)
        t = info["tiles"]
        self.tiles = t
        self.ground = self.data["ground"]
        self.strips = {}

    # ---- where things are
    def index(self, s):
        return np.atleast_1d(np.asarray(s, float)) / self.length * self.n

    def spot(self, s, o):
        """x, north and height at `s` metres round the lap, `o` metres right of its middle."""
        i = self.index(s)
        o = np.broadcast_to(np.asarray(o, float), i.shape)
        c, d = between(self.middle, i), between(self.side, i)
        row = between(self.height, i)
        k = np.clip(np.searchsorted(self.across, o) - 1, 0, len(self.across) - 2)
        t = np.clip((o - self.across[k]) / (self.across[k + 1] - self.across[k]), 0, 1)
        r = np.arange(len(o))
        z = row[r, k] * (1 - t) + row[r, k + 1] * t
        return np.stack([c[:, 0] + d[:, 0] * o, -(c[:, 1] + d[:, 1] * o), z], -1)

    def along(self, x, north, guess):
        """The other way round: metres along and across for a point near `guess`."""
        s = guess
        for _ in range(6):
            i = self.index(s)
            c, d = between(self.middle, i)[0], between(self.side, i)[0]
            way = np.array([d[1], -d[0]])
            off = np.array([x, -north]) - c
            s += float(off @ way)
        return s, float(off @ d)

    def land(self, x, north):
        """Height of the open ground."""
        t = self.tiles
        u = (np.asarray(x, float) - t["west"]) / t["width"] * t["cells"]
        v = (-np.asarray(north, float) - t["north"]) / t["depth"] * t["cells"]
        rows, columns = self.ground.shape
        u, v = np.clip(u, 0, columns - 1.001), np.clip(v, 0, rows - 1.001)
        i, j = u.astype(int), v.astype(int)
        a, b = u - i, v - j
        g = self.ground
        return (g[j, i] * (1 - a) + g[j, i + 1] * a) * (1 - b) + (g[j + 1, i] * (1 - a) + g[j + 1, i + 1] * a) * b

    def distance(self, x, north):
        """Metres from the lap's middle, for many points."""
        out = np.full(len(x), 1e9)
        for k in range(0, self.n, 200):
            m = self.middle[k:k + 200:2]
            near = (np.abs(x - m[:, 0].mean()) < 700) & (np.abs(north + m[:, 1].mean()) < 700)
            if near.any():
                d = np.hypot(x[near, None] - m[None, :, 0], north[near, None] + m[None, :, 1]).min(1)
                out[near] = np.minimum(out[near], d)
        return out

    def strip(self, part):
        """The photograph of one sixteenth of the road, as light."""
        if part not in self.strips:
            image = bpy.data.images.load(f"{self.photos}/road-{part}.jpg")
            w, h = image.size
            p = np.empty(w * h * 4, np.float32)
            image.pixels.foreach_get(p)
            bpy.data.images.remove(image)
            p = p.reshape(h, w, 4)[::-1, :, :3]
            self.strips[part] = np.where(p < 0.04045, p / 12.92, ((p + 0.055) / 1.055) ** 2.4)
        return self.strips[part]

    def seen(self, s, o):
        """The colour of the photograph beside the road."""
        parts = self.info["lap"]["parts"]
        f = (np.asarray(s, float) / self.length % 1) * parts
        part = np.minimum(f.astype(int), parts - 1)
        out = np.zeros((*np.shape(s), 3), np.float32)
        for p in np.unique(part):
            image = self.strip(int(p))
            h, w = image.shape[:2]
            m = part == p
            i = np.clip((f[m] - p) * w, 0, w - 1).astype(int)
            j = np.clip((o[m] / 64 + 0.5) * h, 0, h - 1).astype(int)
            out[m] = image[j, i]
        return out


def ground_kind(photo):
    """How much a colour looks like grass, like gravel and like paint."""
    r, g, b = photo.T
    high = photo.max(1) + 1e-4
    sat, bright = (high - photo.min(1)) / high, photo.mean(1)
    paint = np.maximum(smooth(1.12, 1.35, g / (r + 1e-3)) * smooth(0.95, 1.15, b / (r + 1e-3)), smooth(1.15, 1.5, b / (r + 1e-3)) * smooth(0.3, 0.5, sat))
    paint = np.maximum(paint, smooth(0.62, 0.78, sat) * smooth(0.2, 0.3, bright))
    grass = np.maximum(smooth(0.96, 1.06, g / (r + 1e-3)) * smooth(0.2, 0.42, sat), smooth(0.32, 0.45, sat) * (bright < 0.21))
    gravel = smooth(0.30, 0.42, sat) * smooth(0.19, 0.27, bright) * (r >= g) * (1 - paint)
    return np.stack([grass * (1 - gravel) * (1 - paint), gravel, paint], -1)


def pure(photo):
    """The paint a painted strip was given: green, blue or yellow."""
    r, g, b = photo.T
    pots = np.array([(0.038, 0.150, 0.088), (0.045, 0.150, 0.36), (0.60, 0.43, 0.035)])
    pick = np.where(r > b * 1.4, 2, np.where(b > g * 1.12, 1, 0))
    return pots[pick] * (0.85 + 0.3 * (photo.mean(1) / 0.25).clip(0, 1))[:, None]


# ---------------------------------------------------------------- surfaces
def asphalt(tex):
    """Racing asphalt. Most of what it shows runs along the road, because at speed only that survives the blur."""
    n = Nodes("asphalt")
    uv = n.uv()
    across, along, _ = n.split(uv)
    off = n.math("SUBTRACT", across, n.point("line"))
    away = n.math("ABSOLUTE", off)
    band = lambda middle, wide: n.math("EXPONENT", n.math("MULTIPLY", n.math("POWER", n.math("DIVIDE", n.math("SUBTRACT", away, middle), wide), 2.0), -1.0))
    run = lambda x, y, detail=3, rough=0.55: n.noise(n.scaled(uv, x, y), 1.0, detail, rough)

    # The stone and tar themselves: grain, blotches, lanes laid on different days.
    fine = n.scaled(uv, 0.42, 0.42)
    grain = n.mix(1.0, n.image(f"{tex}/asphalt_track/Diffuse.jpg", fine).outputs[0], (61.0, 78.0, 84.0), "MULTIPLY")
    base = n.mix(1.0, n.mix(0.75, (1.0, 1.0, 1.0), grain), (0.098, 0.099, 0.102), "MULTIPLY")
    lanes = n.add("ShaderNodeTexBrick", {"Vector": n.add("ShaderNodeCombineXYZ", {"X": along, "Y": n.math("ADD", across, 1.95)}).outputs[0],
                                         "Color1": (0.80, 0.80, 0.80, 1), "Color2": (1.16, 1.16, 1.15, 1), "Mortar": (0.42, 0.42, 0.43, 1),
                                         "Scale": 1.0, "Mortar Size": 0.014, "Mortar Smooth": 0.4, "Brick Width": 74.0, "Row Height": 3.9}).outputs[0]
    base = n.mix(1.0, base, lanes, "MULTIPLY")
    for size, low, high in ((0.25, 0.86, 1.15), (6.5, 0.93, 1.07)):
        base = n.mix(1.0, base, n.ramp(n.noise(uv, size, 3), [(0.3, low), (0.7, high)]), "MULTIPLY")

    # Rubber: a dark band where everyone drives, two tracks in it, and single tyres that strayed.
    wander = n.math("MULTIPLY_ADD", run(0.0, 0.015), 0.5, 0.75)
    laid = n.math("ADD", n.math("MULTIPLY", band(0.0, 2.1), 0.42), n.math("MULTIPLY", band(0.84, 0.36), 0.42))
    laid = n.math("MULTIPLY", laid, wander)
    ribbons = n.math("MULTIPLY", n.ramp(run(3.4, 0.010, 2), [(0.44, 0.0), (0.62, 1.0)]), n.math("MULTIPLY_ADD", band(0.0, 3.4), 0.46, 0.05))
    hair = n.math("MULTIPLY", n.ramp(run(17.0, 0.022, 2, 0.7), [(0.42, 0.0), (0.68, 1.0)]), n.math("MULTIPLY_ADD", band(0.0, 3.0), 0.26, 0.05))
    rubber = n.math("MINIMUM", n.math("ADD", laid, n.math("ADD", ribbons, hair)), 0.92)
    base = n.mix(rubber, base, (0.022, 0.022, 0.024))
    # Crumbs of tyre collect where nobody drives.
    crumbs = n.math("MULTIPLY", n.ramp(n.noise(uv, 34, 2, 0.6), [(0.66, 0.0), (0.70, 1.0)]), n.ramp(n.math("DIVIDE", away, 7.0), [(0.32, 0.0), (0.62, 0.8)]))
    base = n.mix(crumbs, base, (0.018, 0.018, 0.019))

    rough = n.image(f"{tex}/asphalt_track/Rough.jpg", fine, True).outputs[0]
    rough = n.math("MULTIPLY_ADD", rough, 0.22, n.math("MULTIPLY_ADD", rubber, -0.24, 0.60))
    stones = n.add("ShaderNodeTexVoronoi", {"Vector": uv, "Scale": 95.0}).outputs["Distance"]
    normal = n.add("ShaderNodeNormalMap", {"Color": n.image(f"{tex}/asphalt_track/nor_gl.jpg", fine, True).outputs[0], "Strength": 0.7}, uv_map="UVMap")
    small = n.add("ShaderNodeBump", {"Height": stones, "Strength": 0.22, "Distance": 0.003, "Normal": normal.outputs[0]})
    big = n.add("ShaderNodeBump", {"Height": n.noise(uv, 0.7, 3), "Strength": 0.2, "Distance": 0.02, "Normal": small.outputs[0]})
    if n.wet:
        base = soaked(n, uv, base, big.outputs[0], band, run)
    return n.pbr(Base_Color=base, Roughness=rough, Normal=big.outputs[0], Specular_IOR_Level=0.5)


def soaked(n, uv, base, normal, band, run):
    """Rain on the road. Water stands in the hollows, tyres press it out of their tracks, and what
    is left shines along the road in strips, because that is the way everything here has moved."""
    hollow = n.noise(n.scaled(uv, 0.30, 0.055), 1.0, 5, 0.6)
    tracks = n.math("MULTIPLY", band(0.84, 0.40), 0.10)
    pool = n.ramp(n.math("SUBTRACT", hollow, tracks), [(0.50, 0.0), (0.60, 1.0)])
    strips = n.ramp(run(1.9, 0.010, 4, 0.62), [(0.36, 0.0), (0.64, 1.0)])
    base = n.mix(1.0, base, n.mix(pool, (0.50, 0.50, 0.51), (0.30, 0.31, 0.32)), "MULTIPLY")
    # A thin skin still shows the stones under it; standing water shows only rings and wind.
    rough = n.math("MULTIPLY_ADD", strips, 0.13, 0.10)
    rough = n.math("MULTIPLY", rough, n.math("MULTIPLY_ADD", pool, -0.8, 1.0))
    rings = n.add("ShaderNodeTexVoronoi", {"Vector": uv, "Scale": 7.0}).outputs["Distance"]
    rings = n.math("MULTIPLY", n.math("SINE", n.math("MULTIPLY", rings, 60.0)), n.math("EXPONENT", n.math("MULTIPLY", rings, -7.0)))
    still = n.add("ShaderNodeBump", {"Height": n.math("ADD", n.math("MULTIPLY", rings, 0.35), n.noise(uv, 5.0, 3)), "Strength": 0.10, "Distance": 0.01}).outputs[0]
    skin = n.add("ShaderNodeBump", {"Height": n.noise(n.scaled(uv, 9.0, 3.5), 1.0, 4, 0.6), "Strength": 0.12, "Distance": 0.008}).outputs[0]
    lie = n.add("ShaderNodeMix", {0: 0.10, 4: skin, 5: normal}, data_type="VECTOR").outputs[1]
    lie = n.add("ShaderNodeMix", {0: pool, 4: lie, 5: still}, data_type="VECTOR").outputs[1]
    n.film(rough, lie)
    return base


def verge(tex):
    """Whatever lies beside the road: the photograph, with the grain of what it shows."""
    n = Nodes("verge")
    pos = n.position()
    seen, kind = n.point("seen"), n.split(n.point("kind"))
    grass = n.image(f"{tex}/grass_ground/Diffuse.jpg", n.scaled(pos, 0.5, 0.5)).outputs[0]
    stones = n.image(f"{tex}/gravel_ground_01/Diffuse.jpg", n.scaled(pos, 0.8, 0.8)).outputs[0]
    tar = n.image(f"{tex}/asphalt_track/Diffuse.jpg", n.scaled(pos, 0.42, 0.42)).outputs[0]
    # Each texture over its own mean leaves only its grain.
    grain = n.mix(1.0, tar, (61.0, 78.0, 84.0), "MULTIPLY")
    grain = n.mix(kind[0], grain, n.mix(1.0, grass, (6.4, 8.5, 20.6), "MULTIPLY"))
    grain = n.mix(kind[1], grain, n.mix(1.0, stones, (3.4, 4.4, 7.0), "MULTIPLY"))
    c = n.mix(1.0, seen, grain, "MULTIPLY")
    patchy = n.ramp(n.noise(pos, 0.35, 6, 0.65), [(0.3, 0.72), (0.7, 1.25)])
    c = n.mix(n.math("MULTIPLY", kind[0], 0.8), c, n.mix(1.0, c, patchy, "MULTIPLY"))
    worn = n.ramp(n.noise(pos, 5, 8, 0.72), [(0.42, 1.0), (0.72, 0.45)])
    c = n.mix(kind[2], c, n.mix(1.0, c, worn, "MULTIPLY"))
    lumps = n.math("MULTIPLY", n.noise(pos, 14, 5, 0.75), n.math("MULTIPLY_ADD", kind[0], 0.9, n.math("MULTIPLY", kind[1], 0.6)))
    if n.wet:
        soft = n.math("MAXIMUM", kind[0], kind[1])
        c = n.mix(1.0, c, n.mix(soft, (0.45, 0.45, 0.46), (0.62, 0.62, 0.58)), "MULTIPLY")
        n.film(n.math("MULTIPLY_ADD", soft, 0.30, 0.14), amount=n.math("MULTIPLY_ADD", soft, -0.75, 1.0))
    return n.pbr(Base_Color=c, Roughness=0.93,
                 Specular_IOR_Level=0.25, Normal=n.bump(lumps, 0.9, 0.07))


def paint(name, colour, wear=0.3):
    n = Nodes(name)
    w = n.ramp(n.noise(n.position(), 6, 8, 0.72), [(0.46, 0.0), (0.7, 1.0)])
    if n.wet:
        n.film(0.14)
        colour = tuple(c * 0.75 for c in colour)
    return n.pbr(Base_Color=n.mix(n.math("MULTIPLY", w, wear), colour, (0.055, 0.055, 0.057)), Roughness=0.5)


def wire():
    """Woven wire, thinner than a pixel at any distance the film looks from."""
    n = Nodes("wire")
    n.pbr(Base_Color=(0.32, 0.33, 0.34, 1), Metallic=0.7, Roughness=0.45)
    m = n.add("ShaderNodeMixShader", {"Fac": 0.055, 1: n.add("ShaderNodeBsdfTransparent").outputs[0], 2: n.b.outputs[0]})
    n.t.links.new(m.outputs[0], n.t.nodes["Material Output"].inputs[0])
    return n.mat


def blade():
    n = Nodes("blade")
    c = n.point("tint")
    n.pbr(Base_Color=c, Roughness=0.55, Specular_IOR_Level=0.3)
    m = n.add("ShaderNodeMixShader", {"Fac": 0.42, 1: n.b.outputs[0], 2: n.add("ShaderNodeBsdfTranslucent", {"Color": c}).outputs[0]})
    n.t.links.new(m.outputs[0], n.t.nodes["Material Output"].inputs[0])
    return n.mat


# ---------------------------------------------------------------- the road
class Road:
    """The road and what lines it, from `start` to `end` metres round the lap."""

    def __init__(self, circuit, tex, start, end, eye, line, fine=140, seed=7):
        self.c, self.tex, self.rng = circuit, tex, np.random.default_rng(seed)
        self.line = line
        # Close to the camera a point every 40 cm; further on they thin out.
        s, out = start, []
        while s < end:
            out.append(s)
            near = min(abs(s - e) for e in eye)
            s += 0.4 if near < fine * 0.5 else 0.8 if near < fine else 2.0 if near < fine * 4 else 4.0
        self.s = np.array(out)
        self.eye = eye
        self.steel = flat("rail", (0.42, 0.43, 0.44), 0.42, 0.8)
        self.white = paint("white line", (0.72, 0.72, 0.70), 0.4)
        self.surface()
        self.kerbs()
        self.rails()

    def at(self, o):
        """Points for offsets of shape (stations, columns)."""
        s = np.repeat(self.s[:, None], o.shape[1], 1)
        return self.c.spot(s.ravel(), o.ravel()), s

    def surface(self):
        c, s = self.c, self.s
        i = c.index(s)
        edge = between(c.edge, i)
        reach = between(c.reach, i)
        self.edges = edge
        k = np.linspace(0, 1, 15)
        o = -edge[:, :1] * (1 - k) + edge[:, 1:] * k
        p, along = self.at(o)
        best = np.array([self.line(x) for x in s])
        mesh("road", p, quads(*o.shape), asphalt(self.tex), uv=np.stack([o.ravel(), along.ravel()], -1),
             points={"line": np.repeat(best[:, None], 3 * o.shape[1], 1).reshape(-1, 3)})
        for side in (-1, 1):
            e = edge[:, (side + 1) // 2][:, None]
            for lo, hi in ((0.05, 0.2),):
                o = side * (e - hi + np.array([[0, hi - lo]]))
                p, along = self.at(o)
                p[:, 2] += 0.006
                mesh("line", p, quads(*o.shape, flip=side < 0), self.white)
        # Both sides, out to where the photograph of the strip ends.
        step = np.concatenate([np.arange(0, 10, 0.25), np.arange(10, 20, 0.5), np.arange(20, 26.5, 1.0)])
        mat = verge(self.tex)
        for side in (-1, 1):
            w = (side + 1) // 2
            e, r = edge[:, w][:, None], np.minimum(reach[:, w][:, None], 31.9)
            o = np.minimum(e + step[None] * (31.9 - e) / step[-1], np.maximum(r, e + 0.5))
            p, along = self.at(side * o)
            photo = c.seen(along, side * np.maximum(o, e + 0.35)).reshape(-1, 3)
            kind = ground_kind(photo)
            # One point's guess is worth less than its neighbours' together.
            kind = kind.reshape(*o.shape, 3)
            for axis in (0, 1):
                kind = (np.roll(kind, 1, axis) + 2 * kind + np.roll(kind, -1, axis)) / 4
            grass, gravel, painted = kind.reshape(-1, 3).T
            bright = photo.mean(1)
            # Shade in the photograph is not shade in the film.
            floor = np.where(grass > 0.5, 0.075, 0.05)
            photo = photo * np.maximum(1, floor / np.maximum(bright, 0.012))[:, None]
            tone = np.array([0.92, 1.0, 0.72])
            photo = photo * (1 - grass[:, None]) + (photo * 0.55 + bright.clip(0.05, 0.16)[:, None] * tone * 0.45) * grass[:, None]
            photo = photo * (1 - painted[:, None]) + pure(photo) * painted[:, None]
            dip = 0.05 * (np.abs(o - e) < 1.05) * (between(c.kerb, i)[:, w][:, None] > 0.4)
            p[:, 2] -= dip.ravel()
            # Ground is never as flat as a survey has it.
            away = (o - e).ravel()
            p[:, 2] += 0.03 * (1 - painted) * np.maximum(grass, gravel) * smooth(1.0, 4, away) * (np.sin(p[:, 0] * 1.1 + np.sin(p[:, 1] * 0.7) * 2) + np.sin(p[:, 1] * 1.3 + p[:, 0]))
            mesh("verge", p, quads(*o.shape, flip=side < 0), mat, points={"seen": photo, "kind": np.stack([grass, gravel, painted], -1)})
            self.blades(side, e)

    def blades(self, side, e):
        """Loose grass near the camera, thick enough to break every edge."""
        c, rng = self.c, self.rng
        for eye in self.eye:
            count = 230000
            s = eye + rng.normal(0, 26, count)
            i = np.clip(np.searchsorted(self.s, s), 0, len(self.s) - 1)
            o = e[i, 0] + 0.12 + 14 * rng.random(count) ** 1.8 + 1.1 * (between(c.kerb, c.index(s))[:, (side + 1) // 2] > 0.4)
            photo = c.seen(s, side * (o + 0.15))
            ok = ground_kind(photo)[:, 0] > 0.45
            s, o, photo = s[ok], o[ok], photo[ok]
            n = len(s)
            if not n:
                continue
            p = c.spot(s, side * o)
            clump = 0.6 + 0.4 * np.sin(p[:, 0] * 3.1 + np.sin(p[:, 1] * 2.2)) * np.sin(p[:, 1] * 2.7)
            h = (0.05 + 0.10 * smooth(0.2, 5, o - e[np.clip(np.searchsorted(self.s, s), 0, len(self.s) - 1), 0])) * clump * rng.uniform(0.6, 1.5, n)
            a, lean, w = rng.uniform(0, 6.28, n), rng.uniform(0.1, 0.9, n), rng.uniform(0.003, 0.007, n)
            ca, sa = np.cos(a), np.sin(a)
            across = np.stack([-sa * w, ca * w, 0 * w], -1)
            foot = p - [0, 0, 0.02]
            mid = foot + np.stack([ca * h * lean * 0.3, sa * h * lean * 0.3, h * 0.6 + 0.02], -1)
            tip = foot + np.stack([ca * h * lean, sa * h * lean, h * (1.05 - lean * 0.35) + 0.02], -1)
            v = np.stack([foot - across, foot + across, mid + across * 0.7, mid - across * 0.7, tip], 1).reshape(-1, 3)
            k = np.arange(n)[:, None] * 5
            f = np.concatenate([k + [0, 1, 2], k + [0, 2, 3], k + [3, 2, 4]])
            dry = rng.random(n) ** 2.5
            tint = (np.array([0.075, 0.105, 0.028]) * (1 - dry[:, None]) + np.array([0.26, 0.22, 0.10]) * dry[:, None]) * rng.uniform(0.6, 1.3, (n, 1))
            tint = np.repeat(tint, 5, 0)
            tint[0::5] *= 0.4
            tint[1::5] *= 0.4
            if not hasattr(self, "leaf"):
                self.leaf = blade()
            mesh("blades", v, f, self.leaf, soft=False, points={"tint": tint})

    def kerbs(self):
        c = self.c
        colours = {"red": (0.55, 0.03, 0.03), "yellow": (0.78, 0.55, 0.03), "green": (0.04, 0.26, 0.13), "blue": (0.03, 0.17, 0.52)}
        mats = {k: paint(f"kerb {k}", v, 0.35) for k, v in colours.items()}
        white = paint("kerb white", (0.74, 0.74, 0.72), 0.35)
        profile = KERB
        block = 1.25
        for w, side in ((0, -1), (1, 1)):
            stations = np.arange(math.ceil(self.s[0] / block), math.floor(self.s[-1] / block)) * block
            on = between(c.kerb, c.index(stations + block / 2))[:, w] > KERBED
            edge = np.interp(stations, self.s, self.edges[:, w])
            groups = {}
            run = 0
            while run < len(stations):
                if not on[run]:
                    run += 1
                    continue
                end = run
                while end < len(stations) and on[end]:
                    end += 1
                # The photograph says which colour this kerb has.
                mid = np.repeat(stations[run:end, None], 3, 1)
                photo = c.seen(mid, side * (edge[run:end, None] + np.array([[0.4, 0.7, 1.0]]))).reshape(-1, 3)
                sat = (photo.max(1) - photo.min(1)) / (photo.max(1) + 1e-4)
                q = photo[sat > np.quantile(sat, 0.7)].mean(0)
                name = "blue" if q[2] > q[0] * 1.15 and q[2] > q[1] else "green" if q[1] > q[0] * 1.12 else "yellow" if q[1] > q[2] * 1.5 and q.mean() > 0.13 else "red"
                for k in range(run, end):
                    if end - run >= 5:
                        groups.setdefault(name if k % 2 else "white", []).append((k, min(1.0, 0.25 * (1 + min(k - run, end - 1 - k)))))
                run = end
            for name, items in groups.items():
                v, f = [], []
                for q, (k, rise) in enumerate(items):
                    t = np.linspace(0, 1, 4)
                    s = np.repeat(stations[k] + t * block, len(profile))
                    o = np.tile(profile[:, 0], 4) + np.interp(s, self.s, self.edges[:, w])
                    p = c.spot(s, side * o)
                    p[:, 2] += np.tile(profile[:, 1], 4) * np.where(np.tile(profile[:, 1], 4) > 0, rise, 1)
                    v.append(p)
                    f.append(quads(4, len(profile), flip=side < 0) + q * 4 * len(profile))
                mesh("kerb", np.concatenate(v), np.concatenate(f), white if name == "white" else mats[name])

    def rails(self):
        c = self.c
        s = self.s[:: 1]
        i = c.index(s)
        rail, fence = between(c.rail, i), c.fence[np.round(i).astype(int) % c.n]
        self.barrier = rail
        profile = np.array([[0, 0], [0.05, 0.05], [0.0, 0.11], [0.05, 0.17], [0, 0.22], [0.05, 0.27], [0, 0.31]])
        thread = wire()
        for w, side in ((0, -1), (1, 1)):
            for lift in (0.12, 0.45, 0.78):
                o = side * (rail[:, w][:, None] - profile[None, :, 0])
                p, _ = self.at(o)
                p[:, 2] += lift + np.tile(profile[:, 1], len(s))
                mesh("armco", p, quads(*o.shape, flip=side > 0), self.steel)
            stations = np.arange(math.ceil(s[0] / 4), math.floor(s[-1] / 4)) * 4.0
            o = np.interp(stations, s, rail[:, w]) + 0.16
            tall = np.interp(stations, s, soften(fence[:, w].astype(float), 6)) > 1.6
            p = c.spot(stations, side * o)
            turn = np.arctan2(*np.gradient(p[:, :2], axis=0).T[::-1])
            boxes([((x, y, z + (1.8 if t else 0.5)), (0.045, 0.03, 1.95 if t else 0.6), a) for (x, y, z), t, a in zip(p, tall, turn)], self.steel, "posts")
            high = np.interp(s, stations, tall.astype(float)) > 0.5
            o = side * (rail[:, w] + 0.12)
            low = c.spot(s, o)
            for run in np.split(np.arange(len(s)), np.flatnonzero(np.diff(high.astype(int))) + 1):
                if not high[run[0]] or len(run) < 2:
                    continue
                q = low[run]
                v = np.stack([q + [0, 0, 1.05], q + [0, 0, 3.7]], 1).reshape(-1, 3)
                mesh("wire", v, quads(len(run), 2), thread)
                for lift in (1.9, 2.8, 3.68):
                    v = np.stack([q + [0, 0, lift], q + [0, 0, lift + 0.025]], 1).reshape(-1, 3)
                    mesh("cable", v, quads(len(run), 2), self.steel)


# ---------------------------------------------------------------- what stands around
def land(circuit, tex, eye, reach):
    """The ground beyond the strip, in the colours of the photograph."""
    t = circuit.tiles
    cells = t["cells"]
    rows, columns = circuit.ground.shape
    x = t["west"] + np.arange(columns) * t["width"] / cells
    north = -(t["north"] + np.arange(rows) * t["depth"] / cells)
    gx, gy = np.meshgrid(x, north)
    gone = circuit.distance(gx.ravel(), gy.ravel()).reshape(gx.shape)
    z = circuit.ground - 1.6 * (1 - smooth(21, 27, gone))
    middle = (t["west"] + t["width"] * t["columns"] / 2, -(t["north"] + t["depth"] * t["rows"] / 2))
    for j in range(t["rows"]):
        for i in range(t["columns"]):
            cx, cy = t["west"] + (i + 0.5) * t["width"], -(t["north"] + (j + 0.5) * t["depth"])
            if min(math.hypot(cx - e[0], cy - e[1]) for e in eye) > reach + 380:
                continue
            a, b = np.s_[j * cells:(j + 1) * cells + 1], np.s_[i * cells:(i + 1) * cells + 1]
            v = np.stack([gx[a, b], gy[a, b], z[a, b]], -1).reshape(-1, 3)
            u, w = np.meshgrid(np.linspace(0, 1, cells + 1), np.linspace(1, 0, cells + 1))
            n = Nodes("land")
            pos = n.position()
            photo = f"{circuit.photos}/ground-{j * t['columns'] + i}.jpg"
            if os.path.exists(photo):
                c = n.image(photo, n.uv(), extend="EXTEND").outputs[0]
            else:
                wide = n.add("ShaderNodeMapping", {"Vector": pos, "Scale": (1 / 24000, 1 / 24000, 1), "Location": (0.5 - middle[0] / 24000, 0.5 - middle[1] / 24000, 0)})
                c = n.image(f"{circuit.photos}/around.jpg", wide.outputs[0], extend="EXTEND").outputs[0]
            c = n.mix(0.35, c, n.mix(1.0, c, n.ramp(n.noise(pos, 1.1, 6, 0.7), [(0.3, 0.55), (0.7, 1.5)]), "MULTIPLY"))
            if n.wet:
                c = n.mix(1.0, c, (0.62, 0.62, 0.58), "MULTIPLY")
            mat = n.pbr(Base_Color=c, Roughness=0.95, Specular_IOR_Level=0.1, Normal=n.bump(n.noise(pos, 3, 5, 0.8), 0.7, 0.15))
            mesh("land", v, quads(cells + 1, cells + 1), mat, uv=np.stack([u.ravel(), w.ravel()], -1))
    # On to the horizon.
    size = 12000
    n = Nodes("country")
    c = n.image(f"{circuit.photos}/around.jpg", n.uv(), extend="EXTEND").outputs[0]
    far = np.array([[-size, -size, -14], [size, -size, -14], [size, size, -14], [-size, size, -14]], float) + [*middle, 0]
    mesh("country", far, [[0, 1, 2, 3]], n.pbr(Base_Color=c, Roughness=1, Specular_IOR_Level=0), uv=[[0, 0], [1, 0], [1, 1], [0, 1]])


def trees(circuit, library, views, reach=900, thin=lambda x, y: True, seed=3):
    """Every tree the scan found that a camera can see, or that can shade what it sees.

    `views` holds (place, direction, half angle) of the camera through the shot.
    """
    with bpy.data.libraries.load(library, link=False) as (there, here):
        here.objects = [n for n in TREES if n in there.objects]
    models = {o.name: o for o in here.objects}
    for o in models.values():
        for m in o.data.materials:
            leafy(m)
    info, d, t = circuit.info, circuit.data["trees"], circuit.tiles
    count = 0
    rng = np.random.default_rng(seed)
    for tile, run in enumerate(info["tree_runs"]):
        a = np.s_[run["start"]:run["start"] + run["count"]]
        x = t["west"] + (tile % t["columns"]) * t["width"] + d["x"][a]
        y = -(t["north"] + (tile // t["columns"]) * t["depth"] + d["z"][a])
        high = d["high"][a]
        keep = np.zeros(len(x), bool)
        for (px, py), way, half in views:
            dx, dy = x - px, y - py
            far = np.hypot(dx, dy)
            turn = np.abs((np.arctan2(dy, dx) - way + math.pi) % (2 * math.pi) - math.pi)
            keep |= (far < reach) & ((turn < half + np.arctan2(14, np.maximum(far, 1))) | (far < 70))
        for k in np.flatnonzero(keep):
            if high[k] < 1.2 or not thin(x[k], y[k]):
                continue
            far = min(math.hypot(x[k] - v[0][0], y[k] - v[0][1]) for v in views[::4])
            few = 1 if far < 500 else 2 if far < 1000 else 5
            if k % few:
                continue
            pick = rng.random()
            kind = d["kind"][a][k]
            name = TREES[int(pick * 3) if kind == 0 else 3 + int(pick * 2) if kind == 1 else 5 if kind == 2 else 6 + int(pick * 2)]
            model = models[name]
            tall, wide = model.dimensions.z, max(model.dimensions.x, model.dimensions.y)
            sy = high[k] / tall
            sx = float(np.clip(d["wide"][a][k] / wide, sy * 0.7, sy * 1.5))
            o = bpy.data.objects.new("tree", model.data)
            o.location = (x[k], y[k], d["y"][a][k] - 0.2)
            o.rotation_euler = (0, 0, rng.uniform(0, 6.28))
            sx *= (1, 1.2, 0, 0, 1.6)[few - 1]
            o.scale = (sx, sx, sy)
            tint = np.array([d[c][a][k] for c in ("red", "green", "blue")]) / 127
            o.color = (*tint, 1)
            bpy.context.scene.collection.objects.link(o)
            count += 1
    print("TREES", count, flush=True)


def leafy(mat):
    """Lets each tree take its own colour from the photograph, and light through its leaves."""
    if not mat or mat.get("done"):
        return
    mat["done"] = 1
    t = mat.node_tree
    b = next((n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not b or not any(w in mat.name for w in ("twig", "leaves")):
        return
    socket = b.inputs["Base Color"]
    if not socket.links:
        return
    colour = socket.links[0].from_socket
    m = t.nodes.new("ShaderNodeMix")
    m.data_type, m.blend_type = "RGBA", "MULTIPLY"
    m.inputs[0].default_value = 0.8
    info = t.nodes.new("ShaderNodeObjectInfo")
    t.links.new(colour, m.inputs[6])
    t.links.new(info.outputs["Color"], m.inputs[7])
    t.links.new(m.outputs[2], socket)


def buildings(circuit, eye, reach, skip=lambda x, y: False):
    """Every building, with the walls the site gives them."""
    info, d, t = circuit.info, circuit.data["buildings"], circuit.tiles
    sheet, glow = f"{circuit.photos}/facades-colour.jpg", f"{circuit.photos}/facades-glow.jpg"
    parts = {}
    for tile, (faces, corners) in enumerate(zip(info["building_runs"], info["corner_runs"])):
        x0 = t["west"] + (tile % t["columns"]) * t["width"]
        z0 = t["north"] + (tile // t["columns"]) * t["depth"]
        if not faces["count"] or min(math.hypot(x0 + 250 - e[0], -z0 - 250 - e[1]) for e in eye) > reach + 380:
            continue
        place = d["place"][corners["start"]:corners["start"] + corners["count"]]
        p = np.stack([x0 - 128 + place[:, 0] / 64, -(z0 - 128 + place[:, 2] / 64), place[:, 1] / 64 - 100], -1)
        code = place[:, 3]
        bay = d["uv"][corners["start"]:corners["start"] + corners["count"]] / 128 - 16
        f = d["index"][faces["start"] // 3:(faces["start"] + faces["count"]) // 3]
        style = code[f[:, 0]] & 15
        for k in np.unique(style):
            parts.setdefault(int(k), []).append((p, code, bay, f[style == k]))
    mats = []
    for style, pieces in parts.items():
        v, uv, own, faces, at = [], [], [], [], 0
        for p, code, bay, f in pieces:
            used, back = np.unique(f, return_inverse=True)
            v.append(p[used])
            uv.append(bay[used] / ([6.0, 5.0] if style == 5 else [1, 1]))
            own.append(np.stack([(code[used] >> 8) / 255, ((code[used] >> 4) & 15) / 15, 0 * used], -1))
            faces.append(back.reshape(-1, 3) + at)
            at += len(used)
        mat, shine = walls(style, sheet, glow)
        mats.append(shine)
        mesh(f"buildings {style}", np.concatenate(v), np.concatenate(faces), mat, uv=np.concatenate(uv), soft=False, points={"own": np.concatenate(own)})
    return [m for m in mats if m]


def walls(style, sheet, glow):
    n = Nodes(f"wall {style}")
    if style == 15:
        return n.pbr(Base_Color=n.mix(n.noise(n.position(), 0.4, 6), (0.16, 0.15, 0.14), (0.34, 0.33, 0.31)), Roughness=0.8), None
    uv = n.split(n.uv())
    cu, cv = n.math("FLOOR", uv[0]), n.math("FLOOR", uv[1])
    fu, fv = n.math("FRACT", uv[0]), n.math("FRACT", uv[1])
    own = n.split(n.point("own"))
    dice = n.add("ShaderNodeTexWhiteNoise", {"Vector": n.add("ShaderNodeCombineXYZ", {0: cu, 1: cv, 2: own[0]}).outputs[0]}).outputs[0]
    # Which picture of the sheet a bay shows: by storey, then by chance.
    ground = {0: 1, 1: 8, 2: 7, 3: 15, 4: 16, 5: 19, 6: 20, 7: 23}.get(style, 0)
    above = {0: 1, 1: 9, 2: 7, 3: 12, 4: 17, 5: 19, 6: 21, 7: 23}.get(style, 0)
    blank = {0: 0, 1: 0, 2: 7, 3: 12, 4: 16, 5: 18, 6: 22, 7: 23}.get(style, 0)
    first = n.math("LESS_THAN", cv, 0.5)
    tile = n.math("MULTIPLY_ADD", first, ground - above, above)
    top = n.math("GREATER_THAN", cv, 1.5) if style == 6 else n.math("GREATER_THAN", dice, 0.86 if style == 5 else 0.62)
    tile = n.math("MULTIPLY_ADD", top, n.math("SUBTRACT", blank, tile), tile)
    x = n.math("DIVIDE", n.math("ADD", n.math("MODULO", tile, 8.0), n.math("MULTIPLY_ADD", fu, 0.98, 0.01)), 8.0)
    row = n.math("FLOOR", n.math("DIVIDE", tile, 8.0))
    y = n.math("SUBTRACT", 1.0, n.math("DIVIDE", n.math("ADD", row, n.math("SUBTRACT", 1.0, n.math("MULTIPLY_ADD", fv, 0.98, 0.01))), 3.0))
    at = n.add("ShaderNodeCombineXYZ", {0: x, 1: y}).outputs[0]
    c = n.image(sheet, at).outputs[0]
    dirt = n.ramp(n.noise(n.position(), 0.9, 6, 0.65), [(0.3, 0.72), (0.7, 1.05)])
    c = n.mix(1.0, c, dirt, "MULTIPLY")
    lamp = n.math("MULTIPLY", n.split(n.image(glow, at, True).outputs[0])[0], 1.0 if style == 6 else n.math("GREATER_THAN", dice, 0.45))
    n.pbr(Base_Color=c, Roughness=0.7, Emission_Color=n.mix(lamp, (0.0, 0.0, 0.0), (1.0, 0.72, 0.42)), Emission_Strength=0.0)
    return n.mat, n.mat


def glow(mats, power):
    for m in mats:
        lit(m, power)
