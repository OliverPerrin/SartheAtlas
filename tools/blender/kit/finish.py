"""Path-traced finishes for the stills: what each named material is made of.

The names are the ones the kit and src/three/modelMaterials.ts share. Parts have
no texture coordinates of their own, so everything here is worked out from the
place on the car: grain and wear in the shader, weaves as small tiles made on
the spot and laid on from three sides.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "..", "film"))
from shade import Nodes  # noqa: E402

ART = os.path.join(HERE, "..", "art")


# --- tiles -------------------------------------------------------------------------
def tile(name, a):
    """A repeating picture from an array, rows from the bottom."""
    known = bpy.data.images.get(name)
    if known:
        return known
    a = np.atleast_3d(a)
    if a.shape[2] == 1:
        a = np.repeat(a, 3, 2)
    h, w = a.shape[:2]
    im = bpy.data.images.new(name, w, h, float_buffer=True, is_data=True)
    im.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 1))], 2).astype(np.float32).ravel())
    im.pack()
    return im


def weave(n=256, over=2, step=1, cells=4):
    """Height and warp mask of a woven cloth: over two and under two is a twill."""
    y, x = np.mgrid[0:n, 0:n] / n * cells
    cx, cy = np.floor(x).astype(int), np.floor(y).astype(int)
    warp = (cx + cy * step) % (2 * over) < over
    fx, fy = x - cx - 0.5, y - cy - 0.5
    across = np.where(warp, fx, fy)
    # Each tow is a flat pillow that dives at the ends of its float.
    run = np.where(warp, y - cx * step, x - cy * step)
    fall = ((run + (0 if step == 1 else 0)) % (2 * over)) / over
    dive = np.abs(np.where(fall < 1, fall, fall - 1) - 0.5) * 2
    high = np.sqrt(np.clip(1 - (across * 2) ** 2 * 0.92, 0, 1)) * 0.75 + (1 - dive**4) * 0.25
    thread = 0.03 * np.sin(across * 2 * np.pi * 9)
    return np.stack([high + thread, warp.astype(float), np.zeros_like(high)], -1)


class Finish(Nodes):
    """Shorthand on top of Nodes for things that depend on where on the car we are."""

    def __init__(self, name):
        super().__init__(name)
        self.p = self.position()

    def grain(self, scale, detail=3, rough=0.6):
        return self.noise(self.p, scale, detail, rough)

    def smudge(self, scale=9.0, lo=0.35, hi=0.7):
        """Large soft patches, 0 to 1."""
        return self.ramp(self.noise(self.p, scale, 5, 0.62), [(lo, 0.0), (hi, 1.0)])

    def edge(self, radius=0.0012, k=7.0):
        """1 along sharp edges, where hands and tools have rubbed."""
        soft = self.add("ShaderNodeBevel", {"Radius": radius}, samples=4).outputs[0]
        true = self.add("ShaderNodeNewGeometry").outputs["Normal"]
        dot = self.add("ShaderNodeVectorMath", {0: soft, 1: true}, operation="DOT_PRODUCT").outputs["Value"]
        e = self.math("MULTIPLY", self.math("SUBTRACT", 1.0, dot), k, clamp=True)
        return self.math("MULTIPLY", e, self.ramp(self.noise(self.p, 160, 4, 0.7), [(0.35, 0.25), (0.62, 1.0)]))

    def crease(self, distance=0.02, lo=0.25, hi=0.9):
        """1 in corners and gaps, where dirt stays."""
        ao = self.add("ShaderNodeAmbientOcclusion", {"Distance": distance}, samples=6, only_local=False).outputs["AO"]
        return self.ramp(ao, [(lo, 1.0), (hi, 0.0)])

    def box(self, image, scale):
        n = self.add("ShaderNodeTexImage", {"Vector": self.scaled(self.p, scale, scale, scale)}, projection="BOX", projection_blend=0.02)
        n.image = image
        return n.outputs[0]

    def dirt(self, colour, amount=0.6, tone=(0.030, 0.024, 0.018), distance=0.02):
        """The colour with a film of old oil and dust worked into its corners."""
        c = self.crease(distance)
        f = self.math("MULTIPLY", c, self.math("MULTIPLY", self.ramp(self.noise(self.p, 34, 5, 0.65), [(0.3, 0.35), (0.7, 1.0)]), amount))
        return self.mix(f, colour, tone), f


# --- finishes -------------------------------------------------------------------------
MADE = {}


def finish(*names):
    def keep(f):
        for n in names:
            MADE[n] = f
        return f

    return keep


CAST = {
    # base, how deep the sand grain is, roughness
    "cast": ((0.40, 0.405, 0.41), 0.55, 0.56),
    "magnesium": ((0.215, 0.205, 0.18), 0.5, 0.6),
}


@finish(*CAST)
def cast(name):
    """Sand-cast metal: grain, soft lumps, corners polished by handling."""
    n = Finish(name)
    base, deep, rough = CAST[name]
    patch = n.smudge(11)
    c = n.mix(patch, tuple(v * 0.66 for v in base), tuple(v * 1.15 for v in base))
    c = n.mix(n.math("MULTIPLY", n.edge(0.0016), 0.6), c, tuple(min(0.72, v * 1.9) for v in base))
    c, d = n.dirt(c, 0.8, distance=0.03)
    fine, lumps = n.grain(900, 3, 0.6), n.grain(120, 4, 0.62)
    height = n.math("ADD", n.math("MULTIPLY", fine, 0.7), n.math("MULTIPLY", lumps, 1.3))
    r = n.math("ADD", n.math("MULTIPLY", patch, -0.1), n.math("ADD", rough + 0.05, n.math("MULTIPLY", d, 0.25)))
    n.pbr(Base_Color=c, Metallic=0.88, Roughness=r, Normal=n.bump(height, deep, 0.0018))
    return n.mat


MACHINED = {
    # base, roughness, how strong the tool lines are
    "alloy": ((0.60, 0.61, 0.62), 0.27, 0.35),
    "steel": ((0.44, 0.445, 0.455), 0.30, 0.25),
    "chrome": ((0.62, 0.63, 0.65), 0.10, 0.06),
    "nut": ((0.32, 0.03, 0.028), 0.26, 0.2),
    "disc": ((0.36, 0.365, 0.37), 0.32, 0.5),
}


@finish(*MACHINED)
def machined(name):
    """Turned and milled metal: fine tool lines, fingerprints, dull patches."""
    n = Finish(name)
    base, rough, lines = MACHINED[name]
    patch = n.smudge(26, 0.3, 0.75)
    c = n.mix(patch, tuple(v * 0.86 for v in base), tuple(min(0.9, v * 1.06) for v in base))
    c, d = n.dirt(c, 0.6, distance=0.012)
    cut = n.noise(n.scaled(n.p, 90, 2600, 2600), 1.0, 2, 0.5)
    r = n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", cut, 0.5), lines), n.math("ADD", rough, n.math("MULTIPLY", n.math("ADD", patch, d), 0.12)), clamp=True)
    n.pbr(Base_Color=c, Metallic=1.0, Roughness=r, Normal=n.bump(cut, lines * 0.18, 0.0002))
    return n.mat


HOT = {
    # the bare metal, and how far it has been cooked
    "exhaust": ((0.50, 0.47, 0.43), 0.95),
    "titanium": ((0.47, 0.44, 0.41), 0.35),
    "inconel": ((0.36, 0.32, 0.285), 1.0),
}


@finish(*HOT)
def cooked(name):
    """Stainless, titanium and inconel coloured by heat: straw, bronze, violet, blue
    and at last a dull grey, in bands that wander along the pipe."""
    n = Finish(name)
    base, heat = HOT[name]
    wander = n.math("ADD", n.math("MULTIPLY", n.noise(n.p, 7.5, 2, 0.45), 0.86), n.math("MULTIPLY", n.noise(n.p, 70, 4, 0.65), 0.14))
    tint = n.ramp(wander, [(0.36, base), (0.43, (0.50, 0.43, 0.31)), (0.48, (0.37, 0.27, 0.18)), (0.515, (0.235, 0.17, 0.175)), (0.545, (0.16, 0.19, 0.255)), (0.59, (0.30, 0.30, 0.295)), (0.66, (0.40, 0.385, 0.36)), (0.74, (0.23, 0.205, 0.185))])
    c = n.mix(heat, base, tint)
    c, d = n.dirt(c, 0.5, (0.05, 0.035, 0.025), 0.012)
    brush = n.noise(n.scaled(n.p, 700, 700, 700), 1.0, 2, 0.5)
    r = n.math("ADD", 0.2 if name != "inconel" else 0.33, n.math("MULTIPLY", n.smudge(40, 0.3, 0.8), 0.18))
    n.pbr(Base_Color=c, Metallic=1.0, Roughness=r, Normal=n.bump(brush, 0.07, 0.0002))
    return n.mat


ANODISED = {
    "gold": ((0.46, 0.27, 0.075), 0.30),
    "anodised_blue": ((0.018, 0.07, 0.33), 0.28),
    "anodised_red": ((0.33, 0.016, 0.018), 0.28),
    "anodised_black": ((0.020, 0.021, 0.023), 0.36),
    "bell": ((0.035, 0.036, 0.039), 0.38),
    "rim": ((0.050, 0.050, 0.054), 0.30),
    "rim_dark": ((0.022, 0.022, 0.024), 0.42),
}


@finish(*ANODISED)
def anodised(name):
    n = Finish(name)
    base, rough = ANODISED[name]
    patch = n.smudge(30)
    c = n.mix(n.math("MULTIPLY", n.edge(0.0008, 6), 0.55), n.mix(patch, tuple(v * 0.85 for v in base), base), (0.45, 0.45, 0.46))
    c, d = n.dirt(c, 0.5, distance=0.012)
    r = n.math("ADD", rough, n.math("MULTIPLY", n.grain(220, 4), 0.14))
    n.pbr(Base_Color=c, Metallic=0.9, Roughness=r)
    return n.mat


@finish("heads")
def crackle(name):
    """Wrinkle paint baked on to a cam cover, worn to metal on its edges."""
    n = Finish(name)
    v = n.add("ShaderNodeTexVoronoi", {"Vector": n.mix(0.004, n.p, n.add("ShaderNodeTexNoise", {"Vector": n.p, "Scale": 420.0}).outputs[1]), "Scale": 430.0}, feature="DISTANCE_TO_EDGE").outputs[0]
    ridges = n.ramp(v, [(0.0, 0.0), (0.12, 1.0)])
    worn = n.edge(0.0014, 5)
    c = n.mix(ridges, (0.055, 0.004, 0.0035), n.mix(n.smudge(18), (0.16, 0.0055, 0.005), (0.21, 0.008, 0.007)))
    c = n.mix(worn, c, (0.5, 0.48, 0.46))
    c, _ = n.dirt(c, 0.6, distance=0.025)
    n.pbr(Base_Color=c, Metallic=n.math("MULTIPLY", worn, 0.9), Roughness=0.46, Normal=n.bump(ridges, 0.6, 0.0009), Specular_IOR_Level=0.4)
    return n.mat


@finish("foil", "goldfoil")
def foil(name):
    """Reflective heat tape: flat facets with hard creases, pressed on by hand."""
    n = Finish(name)
    base = (0.66, 0.67, 0.68) if name == "foil" else (0.62, 0.40, 0.14)
    warp = n.mix(0.03, n.p, n.add("ShaderNodeTexNoise", {"Vector": n.p, "Scale": 30.0, "Detail": 3.0}).outputs[1])
    crease = n.math("ADD", n.add("ShaderNodeTexVoronoi", {"Vector": warp, "Scale": 34.0}, feature="F1").outputs[0], n.math("MULTIPLY", n.add("ShaderNodeTexVoronoi", {"Vector": warp, "Scale": 95.0}, feature="F1").outputs[0], 0.5))
    c = n.mix(n.smudge(22), tuple(v * 0.72 for v in base), base)
    c, _ = n.dirt(c, 0.55, (0.09, 0.055, 0.03), 0.015)
    n.pbr(Base_Color=c, Metallic=1.0, Roughness=n.math("ADD", 0.17, n.math("MULTIPLY", n.grain(260, 3), 0.16)), Normal=n.bump(crease, 0.8, 0.011))
    return n.mat


@finish("carbon")
def carbon(name):
    """2 x 2 twill under lacquer. The two tow directions catch the light in turn."""
    n = Finish(name)
    w = n.split(n.box(tile("twill", weave()), 78.0))
    c = n.mix(w[1], (0.0065, 0.0068, 0.0072), (0.046, 0.047, 0.050))
    c = n.mix(n.math("MULTIPLY", n.smudge(7), 0.2), c, (0.022, 0.0225, 0.023))
    dust = n.math("MULTIPLY", n.smudge(5, 0.45, 0.8), 0.045)
    c = n.mix(dust, c, (0.30, 0.27, 0.23))
    n.pbr(Base_Color=c, Metallic=0.0, Roughness=n.mix(w[1], (0.42,) * 3, (0.30,) * 3), Specular_IOR_Level=0.38, Normal=n.bump(w[0], 0.7, 0.0009),
          Coat_Weight=0.7, Coat_Roughness=n.math("ADD", 0.05, n.math("MULTIPLY", n.smudge(16), 0.12)), Coat_Normal=n.bump(n.grain(60, 2), 0.05, 0.001))
    return n.mat


@finish("kevlar")
def aramid(name):
    """The fuel cell's skin: aramid and carbon woven together, resin over it."""
    n = Finish(name)
    w = n.split(n.box(tile("twill", weave()), 66.0))
    c = n.mix(w[1], (0.013, 0.013, 0.014), n.mix(n.smudge(30), (0.25, 0.165, 0.040), (0.33, 0.225, 0.065)))
    c, _ = n.dirt(c, 0.6, distance=0.03)
    n.pbr(Base_Color=c, Roughness=0.5, Normal=n.bump(w[0], 0.5, 0.0009), Coat_Weight=0.35, Coat_Roughness=0.25)
    return n.mat


@finish("braid")
def braid(name):
    n = Finish(name)
    w = n.split(n.box(tile("plain", weave(over=1)), 330.0))
    c = n.mix(w[1], (0.055, 0.058, 0.062), (0.16, 0.165, 0.17))
    c, _ = n.dirt(c, 0.5, distance=0.01)
    n.pbr(Base_Color=c, Metallic=0.55, Roughness=0.42, Normal=n.bump(w[0], 0.7, 0.0006))
    return n.mat


CLOTH = {"fabric": ((0.016, 0.016, 0.018), 210.0), "belt": ((0.27, 0.018, 0.020), 260.0), "suede": ((0.013, 0.013, 0.015), 900.0)}


@finish(*CLOTH)
def cloth(name):
    n = Finish(name)
    base, scale = CLOTH[name]
    w = n.split(n.box(tile("plain", weave(over=1)), scale))
    c = n.mix(w[0], tuple(v * 0.45 for v in base), tuple(v * 1.25 for v in base))
    c = n.mix(n.math("MULTIPLY", n.smudge(20, 0.4, 0.8), 0.06), c, (0.35, 0.32, 0.28))
    n.pbr(Base_Color=c, Roughness=0.92, Specular_IOR_Level=0.2, Normal=n.bump(w[0], 0.6, 0.0007), Sheen_Weight=0.35, Sheen_Roughness=0.4)
    return n.mat


PAINTED = {
    # colour, roughness, coat, grain of the surface (0 flat, 1 orange peel)
    "white": ((0.35, 0.355, 0.362), 0.42, 0.25, 0.6),
    "cage": ((0.25, 0.255, 0.263), 0.40, 0.3, 0.8),
    "caliper": ((0.30, 0.013, 0.014), 0.32, 0.5, 0.4),
    "red": ((0.36, 0.014, 0.014), 0.38, 0.2, 0.5),
    "yellow": ((0.55, 0.32, 0.02), 0.42, 0.1, 0.3),
    "orange": ((0.60, 0.13, 0.012), 0.42, 0.1, 0.3),
    "green": ((0.012, 0.20, 0.05), 0.42, 0.1, 0.3),
    "blue": ((0.012, 0.07, 0.34), 0.42, 0.1, 0.3),
    "cutface": ((0.40, 0.022, 0.016), 0.5, 0.0, 0.2),
    "water": ((0.02, 0.13, 0.38), 0.35, 0.3, 0.2),
    "trim": ((0.012, 0.0125, 0.0135), 0.5, 0.0, 0.5),
    "frit": ((0.005, 0.005, 0.006), 0.12, 0.5, 0.0),
    "lamp_black": ((0.008, 0.008, 0.009), 0.3, 0.2, 0.0),
    "shell": ((0.22, 0.225, 0.235), 0.35, 0.8, 0.2),
}


@finish(*PAINTED)
def painted(name):
    n = Finish(name)
    base, rough, coat, peel = PAINTED[name]
    chip = n.math("MULTIPLY", n.edge(0.0012, 4), n.ramp(n.noise(n.p, 70, 4, 0.7), [(0.55, 0.0), (0.66, 0.8)]))
    c = n.mix(n.smudge(8), tuple(v * 0.92 for v in base), base)
    c = n.mix(chip, c, (0.32, 0.32, 0.33))
    c, d = n.dirt(c, 0.55, (0.05, 0.042, 0.034), 0.03)
    r = n.math("ADD", rough, n.math("MULTIPLY", n.math("ADD", d, n.smudge(24)), 0.1))
    n.pbr(Base_Color=c, Roughness=r, Coat_Weight=coat, Coat_Roughness=0.14, Normal=n.bump(n.grain(420, 2), 0.05 * peel, 0.0006))
    return n.mat


SOFT = {
    # colour, roughness, grain
    "rubber": ((0.011, 0.011, 0.012), 0.62, 0.25),
    "tyre": ((0.0125, 0.0125, 0.0135), 0.74, 0.7),
    "silicone_black": ((0.010, 0.010, 0.011), 0.40, 0.15),
    "silicone_blue": ((0.010, 0.040, 0.24), 0.38, 0.15),
    "plastic": ((0.015, 0.0155, 0.017), 0.42, 0.3),
    "wire": ((0.013, 0.013, 0.014), 0.55, 0.4),
    "hv": ((0.62, 0.135, 0.010), 0.44, 0.15),
    "pad": ((0.045, 0.042, 0.038), 0.85, 0.6),
    "board": ((0.24, 0.14, 0.055), 0.8, 0.6),
    "dark": ((0.0035, 0.0035, 0.004), 0.9, 0.0),
    "carbon_disc": ((0.040, 0.041, 0.044), 0.42, 0.4),
}


@finish(*SOFT)
def moulded(name):
    """Rubber, hose and plastic, a little dusty on top."""
    n = Finish(name)
    base, rough, grain = SOFT[name]
    up = n.split(n.add("ShaderNodeNewGeometry").outputs["Normal"])[2]
    dust = n.math("MULTIPLY", n.math("MULTIPLY", n.ramp(up, [(0.2, 0.0), (0.95, 1.0)]), n.smudge(18, 0.3, 0.75)), 0.055)
    c = n.mix(dust, n.mix(n.smudge(24), tuple(v * 0.75 for v in base), tuple(v * 1.2 for v in base)), (0.42, 0.39, 0.34))
    n.pbr(Base_Color=c, Roughness=n.math("ADD", rough, n.math("MULTIPLY", n.grain(90, 4), 0.14)), Specular_IOR_Level=0.45, Normal=n.bump(n.grain(900, 2), grain * 0.4, 0.0003))
    return n.mat


@finish("fins")
def fins(name):
    """A radiator matrix: folded louvres between the tubes."""
    n = Finish(name)
    _, y, z = n.split(n.p)[:3]
    wave = n.math("ABSOLUTE", n.math("SINE", n.math("ADD", n.math("MULTIPLY", y, 2400.0), n.math("MULTIPLY", z, 900.0))))
    c = n.mix(wave, (0.010, 0.0105, 0.011), (0.20, 0.205, 0.21))
    n.pbr(Base_Color=c, Metallic=0.8, Roughness=0.42, Normal=n.bump(wave, 0.8, 0.0008))
    return n.mat


@finish("mesh")
def gauze(name):
    n = Finish(name)
    w = n.split(n.box(tile("plain", weave(over=1)), 150.0))
    n.pbr(Base_Color=n.mix(w[0], (0.004, 0.004, 0.005), (0.12, 0.123, 0.128)), Metallic=0.6, Roughness=0.45, Normal=n.bump(w[0], 0.8, 0.001))
    return n.mat


GLOW = {"led_green": (0.05, 1.0, 0.12), "led_red": (1.0, 0.03, 0.03), "led_blue": (0.06, 0.2, 1.0), "lamp_front": (0.85, 0.93, 1.0), "lamp_rear": (1.0, 0.02, 0.03), "amber": (1.0, 0.45, 0.05), "repeater": (0.42, 0.31, 0.06)}


@finish(*GLOW)
def lamp(name):
    n = Finish(name)
    c = GLOW[name]
    n.pbr(Base_Color=(*[v * 0.35 for v in c], 1), Roughness=0.25, Emission_Color=(*c, 1), Emission_Strength=1.2 if name.startswith("led") else 0.4)
    return n.mat


@finish("glass", "lens", "lens_rear")
def glass(name):
    n = Finish(name)
    n.pbr(Base_Color=(0.02, 0.025, 0.028, 1) if name == "glass" else (0.6, 0.65, 0.7, 1), Roughness=0.03, Alpha=0.35 if name == "glass" else 0.16)
    return n.mat


@finish("reflector")
def mirror(name):
    n = Finish(name)
    n.pbr(Base_Color=(0.8, 0.81, 0.83, 1), Metallic=1.0, Roughness=0.08)
    return n.mat


def picture(name, file, emit=0.0, rough=0.7):
    """A finish read from one of the pictures in art/, laid on by the part's own coordinates."""
    n = Finish(name)
    c = n.image(os.path.join(ART, file), n.uv(), extend="EXTEND").outputs[0]
    n.pbr(Base_Color=c if not emit else (0.01, 0.01, 0.012, 1), Roughness=rough)
    if emit:
        n.pbr(Emission_Color=c, Emission_Strength=emit, Coat_Weight=0.6, Coat_Roughness=0.08)
    else:
        n.pbr(Normal=n.bump(n.grain(900, 2), 0.2, 0.0003))
    return n.mat


def finished(name, gt=False, tyres="Michelin"):
    """The named material, made once."""
    # Not the bare name: output.material has a plain preview under that.
    key = f"still {name}" + (f" {gt}" if name == "screen" else f" {tyres}" if name == "sidewall" else "")
    known = bpy.data.materials.get(key)
    if known:
        return known
    if name == "screen":
        return picture(key, f"screen-{'gt' if gt else 'prototype'}.jpg", 1.6, 0.25)
    if name == "sidewall":
        return picture(key, f"sidewall-{tyres.lower()}.jpg")
    make = MADE.get(name)
    if not make:
        print("WARNING no finish for", name)
        make = MADE["plastic"]
    mat = make(name)
    mat.name = key
    return mat
