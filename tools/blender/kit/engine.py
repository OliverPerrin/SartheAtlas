"""One parametric racing engine: flat, inline or vee, blown or not.

Frame: the crankshaft runs along x through the origin, the drives at the front
(+x) and the clutch at the back. Banks are built upright and turned about the
crank, so a cylinder's own axis is "up" and `out` is the side its exhaust
leaves by. Assemblies that lift off in the teardown are separate parts:

  engine            crankcase, banks, drives, plumbing
  engine.core       crank, rods, pistons, valves and cams, seen once opened
  engine.cut        the crankcase and banks again, halved for the section view
  engine.cover1/2   cam covers with their coils
  engine.intake     plenum or airbox lid
  engine.sump       oil pan
  engine.hot1/2     headers, turbocharger and pipes of each bank

Proportions come from each engine's published bore, stroke and bank angle;
castings, ports and pipe runs are representative.
"""
import contextlib
import math

import numpy as np

from . import shapes2d as sh
from .build import _contains
from .surface import catmull

TAU = 2 * math.pi


@contextlib.contextmanager
def part(k, name):
    old, k.default_part = k.default_part, name
    yield
    k.default_part = old


# --- helpers shared with the other internals ---------------------------------
def hull(circles, n=20):
    """The outline of a belt round some circles (u, v, r)."""
    pts = sorted({(round(u + r * math.cos(TAU * i / n), 5), round(v + r * math.sin(TAU * i / n), 5)) for u, v, r in circles for i in range(n)})

    def half(ps):
        out = []
        for p in ps:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]

    return half(pts) + half(pts[::-1])


def studs(k, points, d, r=0.004, h=None, material="steel", **kw):
    """Hexagon heads, cheap enough to use by the hundred."""
    d = np.array(d, float) / np.linalg.norm(d)
    h = r * 1.3 if h is None else h
    for p in points:
        k.lathe([(-r * 0.2, r), (h * 0.8, r), (h, r * 0.75), (h, 0)], tuple(p), tuple(d), material, n=6, angle=20, **kw)


def around(poly, pitch):
    """Points every pitch along a closed outline."""
    p = np.array(poly + poly[:1], float)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    n = max(3, int(round(d[-1] / pitch)))
    t = np.arange(n) / n * d[-1]
    return [(float(np.interp(q, d, p[:, 0])), float(np.interp(q, d, p[:, 1]))) for q in t]


def belt(k, circles, x, width=0.022, thick=0.004, material="rubber", **kw):
    """A toothed belt or poly-vee round pulleys lying in the plane x."""
    outer = hull(circles, 28)
    inner = sh.inset(sh.ccw(outer), thick)
    outer = sh.ccw(outer)
    rings = [[(x - width / 2, a[1], a[0]), (x + width / 2, a[1], a[0]), (x + width / 2, b[1], b[0]), (x - width / 2, b[1], b[0])] for a, b in zip(outer, inner)]
    k.loft(rings + rings[:1], material, caps=False, **kw)


def pulley(k, c, r, width=0.026, material="anodised_black", hub="alloy", axis=(1, 0, 0), spokes=0, **kw):
    a = np.array(axis, float)
    a0 = np.array(c, float) - a * width / 2
    k.lathe([(0, r * 0.35), (0, r * 1.05), (0.002, r * 1.05), (0.003, r * 0.96), (width - 0.003, r * 0.96), (width - 0.002, r * 1.05), (width, r * 1.05), (width, r * 0.82), (width * 0.7, r * 0.8), (width * 0.7, r * 0.35)], tuple(a0), axis, material, n=32, **kw)
    k.cyl(tuple(a0 + a * width * 0.4), tuple(a0 + a * width * 1.15), r * 0.36, hub, n=18, **kw)
    k.bolt(tuple(a0 + a * width * 1.15), axis, max(0.004, r * 0.14), washer=False, **kw)


def clamp(k, c, d, r, material="steel", w=0.012, **kw):
    """A V-band: ring, tee bolt and trunnions."""
    d = np.array(d, float) / np.linalg.norm(d)
    c = np.array(c, float)
    k.ring(tuple(c - d * w / 2), tuple(d), r * 1.09, r * 0.98, w, material, n=26, **kw)
    ref = np.array((0, 1, 0)) if abs(d[1]) < 0.8 else np.array((1, 0, 0))
    u = np.cross(d, ref)
    u /= np.linalg.norm(u)
    v = np.cross(u, d)
    p = c + v * r * 1.16
    k.cyl(tuple(p - u * 0.013), tuple(p + u * 0.016), 0.0032, "steel", n=8, **kw)
    k.cyl(tuple(p + u * 0.014), tuple(p + u * 0.02), 0.0055, "steel", n=6, **kw)


def pipe(k, pts, r, material="alloy", sleeves=(0, 1), sleeve="silicone_black", n=18, per=7, **kw):
    """A rigid pipe with silicone sleeves and tee-bolt clamps at its ends."""
    line = catmull([tuple(p) for p in pts], per) if len(pts) > 2 else np.array(pts, float)
    k.tube(line, r, material, n=n, smooth=False, **kw)
    for e in sleeves:
        a, b = (line[0], line[1]) if e == 0 else (line[-1], line[-2])
        d = (b - a) / np.linalg.norm(b - a)
        k.lathe([(-0.02, 0.0), (-0.02, r * 1.1), (0.032, r * 1.1), (0.032, r)], tuple(a), tuple(d), sleeve, n=n, **kw)
        clamp(k, a - d * 0.012, d, r * 1.1, w=0.009, **kw)
        clamp(k, a + d * 0.023, d, r * 1.1, w=0.009, **kw)


def loom(k, pts, r=0.006, ties=0.07, material="wire", **kw):
    """A wrapped cable bundle with ties."""
    line = catmull([tuple(p) for p in pts], 6) if len(pts) > 2 else np.array(pts, float)
    k.tube(line, r, material, n=7, smooth=False, **kw)
    if ties:
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        for q in np.arange(ties / 2, d[-1], ties):
            i = min(len(line) - 2, int(np.searchsorted(d, q)) - 1)
            p = [float(np.interp(q, d, line[:, j])) for j in range(3)]
            t = line[i + 1] - line[i]
            if np.linalg.norm(t) > 1e-6:
                k.lathe([(-0.002, r * 0.9), (-0.002, r * 1.22), (0.002, r * 1.22), (0.002, r * 0.9)], tuple(p), tuple(t), "plastic", n=8, **kw)


def braided(k, pts, r=0.008, fittings="anodised_blue", **kw):
    k.hose(pts, r, "braid", fittings=fittings, n=9, **kw)


def plug(k, p, d, size=0.012, colour="plastic", tail=None, **kw):
    """An electrical connector, optionally with its wire."""
    d = np.array(d, float) / np.linalg.norm(d)
    p = np.array(p, float)
    k.cyl(tuple(p), tuple(p + d * size * 1.8), size * 0.62, colour, n=10, **kw)
    k.cyl(tuple(p + d * size * 0.5), tuple(p + d * size * 1.0), size * 0.75, "plastic", n=10, **kw)
    if tail is not None:
        loom(k, [tuple(p + d * size * 1.7), tuple(p + d * size * 3.2), tuple(tail)], 0.0028, 0, **kw)


def turbo(k, c, r=0.04, turn=0.0, out=90.0, feed=-90.0, wrap="foil", face=1, tilt=0.0, **kw):
    """A turbocharger with its shaft along x, the compressor at the `face` end.
    `out` is where the compressor delivers and `feed` where exhaust arrives, in
    degrees about the shaft from +z towards +y. Returns the ports in the
    engine's frame: inlet, delivery, feed, outlet, each (point, direction)."""
    ports = {}
    cy, sy = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))

    k.mark("engine", "turbo", c)

    def world(p, point=True):
        x, y, z = p[0] * face, p[1], p[2]
        x, y = x * ct - y * st, x * st + y * ct
        x, z = x * cy + z * sy, -x * sy + z * cy
        return tuple(np.array((x, y, z)) + (np.array(c) if point else 0))

    W = lambda *p: world(p)

    def turned(profile, material, n=26, a=(0, 0, 0)):
        k.lathe(profile, W(*a), world((1, 0, 0), False), material, n=n, **kw)

    def volute(x, r0, small, big, exit_deg, material, length):
        """The snail: a tube that grows round the wheel and leaves at a tangent."""
        e = math.radians(exit_deg)
        pts, rs = [], []
        for i in range(19):
            f = i / 18
            t = e - (1 - f) * math.radians(335) - math.pi / 2
            q = small + (big - small) * f
            R = r0 + q * 0.62
            pts.append(W(x, R * math.sin(t), R * math.cos(t)))
            rs.append(q)
        t = e - math.pi / 2
        q = np.array((x, (r0 + big * 0.62) * math.sin(t), (r0 + big * 0.62) * math.cos(t)))
        way = np.array((0, math.sin(e), math.cos(e)))
        for d in (0.5, 1.0):
            pts.append(W(*(q + way * length * d)))
            rs.append(big * (1.0 + 0.06 * d))
        k.tube(pts, rs, material, n=16, smooth=False, **kw)
        return W(*(q + way * length)), world(tuple(way), False), big * 1.06

    # Bearing housing with its oil and water unions.
    turned([(-0.05, 0), (-0.05, r * 0.95), (-0.036, r * 0.9), (-0.028, r * 0.62), (0.016, r * 0.6), (0.026, r * 0.98), (0.034, r * 1.0), (0.034, 0)], "cast")
    for a, d in (((-0.006, r * 0.6, 0), (0, 1, 0)), ((-0.006, -r * 0.6, 0), (0, -1, 0)), ((0.004, 0, r * 0.6), (0, 0, 1))):
        k.fitting(W(*a), np.array(world(d, False)), 0.0062, "anodised_blue", **kw)
    # Turbine: iron volute, vee-band to the bearing housing, outlet.
    ports["feed"] = volute(-r * 1.75, r * 0.92, r * 0.28, r * 0.62, feed + 180, wrap, r * 1.15)
    turned([(-r * 2.5, 0), (-r * 2.5, r * 0.98), (-r * 1.05, r * 1.12), (-r * 1.0, 0)], wrap)
    turned([(-r * 3.15, r * 0.8), (-r * 3.15, r * 1.04), (-r * 3.0, r * 1.04), (-r * 2.95, r * 0.9), (-r * 2.4, r * 0.94)], "inconel")
    clamp(k, W(-r * 1.04 - 0.004, 0, 0), world((1, 0, 0), False), r * 1.06, **kw)
    ports["outlet"] = (W(-r * 3.15, 0, 0), world((-1, 0, 0), False), r * 0.92)
    # Compressor: machined alloy volute, backplate bolts, inlet cone and wheel.
    ports["delivery"] = volute(r * 1.5, r * 1.02, r * 0.24, r * 0.56, out, "alloy", r * 1.0)
    turned([(r * 0.86, 0), (r * 0.86, r * 1.42), (r * 1.05, r * 1.42), (r * 1.2, r * 1.2), (r * 2.05, r * 1.02), (r * 2.4, r * 0.92), (r * 2.95, r * 0.96), (r * 3.0, r * 1.0), (r * 3.1, r * 0.96), (r * 3.1, r * 0.84), (r * 2.3, r * 0.74), (r * 2.05, r * 0.7)], "alloy", n=32)
    studs(k, [W(r * 0.88, r * 1.3 * math.sin(t), r * 1.3 * math.cos(t)) for t in np.linspace(0, TAU, 9)[:-1]], world((-1, 0, 0), False), 0.0035, **kw)
    turned([(r * 2.0, r * 0.7), (r * 2.02, 0)], "dark", n=18)
    k.lathe([(0, r * 0.2), (r * 0.35, r * 0.17), (r * 0.5, 0)], W(r * 2.02, 0, 0), world((1, 0, 0), False), "alloy", n=12, **kw)
    for i in range(9):
        t = TAU * i / 9
        a, b = 0.2 * r, 0.68 * r
        ring = lambda q, x, w: [W(x, q * math.sin(t + w) + 0, q * math.cos(t + w)) for w in (-0.02, 0.02)]
        k.loft([ring(a, r * 2.05, 0) + ring(a, r * 2.38, 0)[::-1], ring(b, r * 2.05, 0.35) + ring(b, r * 2.36, 0.35)[::-1]], "alloy", **{**kw, "angle": 20})
    ports["inlet"] = (W(r * 3.1, 0, 0), world((1, 0, 0), False), r * 0.96)
    # Wastegate actuator: a canister on a bracket working a rod.
    s = 1 if math.sin(math.radians(out)) < 0.2 else -1
    can = np.array((r * 0.5, s * r * 1.75, r * 0.9))
    k.lathe([(0, 0), (0, 0.012), (0.003, 0.021), (0.02, 0.023), (0.022, 0.025), (0.026, 0.025), (0.028, 0.023), (0.042, 0.019), (0.044, 0.006), (0.044, 0)], W(*can), world((1, 0, 0), False), "anodised_black", n=18, **kw)
    k.cyl(W(*can), W(-r * 2.1, can[1] * 0.78, can[2] * 0.8), 0.0028, "steel", n=8, **kw)
    k.cyl(W(-r * 2.1, can[1] * 0.72, can[2] * 0.72), W(-r * 2.1, can[1] * 0.45, can[2] * 0.4), 0.005, "steel", n=8, **kw)
    return ports


def bead(k, p, d, r, material, w=0.0032, **kw):
    """The raised ring a tungsten weld leaves round a pipe."""
    k.lathe([(-w, r * 0.985), (-w * 0.45, r + w * 0.34), (w * 0.45, r + w * 0.34), (w, r * 0.985)], tuple(p), tuple(d), material, n=18, angle=0, **kw)


def probe(k, p, d, along, **kw):
    """An exhaust temperature probe: boss, nut and a thin braided lead."""
    p, d, along = np.array(p, float), np.array(d, float), np.array(along, float)
    k.cyl(tuple(p - d * 0.003), tuple(p + d * 0.006), 0.0058, "steel", n=12, **kw)
    k.cyl(tuple(p + d * 0.006), tuple(p + d * 0.012), 0.0050, "steel", n=6, **kw)
    k.cyl(tuple(p + d * 0.012), tuple(p + d * 0.022), 0.0022, "steel", n=8, **kw)
    k.tube([tuple(p + d * 0.021), tuple(p + d * 0.034), tuple(p + d * 0.042 - along * 0.02), tuple(p + d * 0.036 - along * 0.05)], 0.0016, "braid", n=5, **kw)


def flange(k, p, d, r, material="steel", thick=0.008, holes=4, **kw):
    """A round joint: two plates and their bolts."""
    d = np.array(d, float) / np.linalg.norm(d)
    p = np.array(p, float)
    k.ring(tuple(p - d * thick), tuple(d), r * 1.45, r * 0.96, thick * 0.9, material, n=24, **kw)
    k.ring(tuple(p + d * 0.001), tuple(d), r * 1.45, r * 0.96, thick * 0.9, material, n=24, **kw)
    ref = np.array((0.0, 1, 0)) if abs(d[1]) < 0.8 else np.array((1.0, 0, 0))
    u = np.cross(d, ref)
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    studs(k, [tuple(p + d * thick + (u * math.cos(t) + v * math.sin(t)) * r * 1.24) for t in np.linspace(0, TAU, holes + 1)[:-1]], d, 0.004, **kw)


# --- the engine ------------------------------------------------------------------
DEFAULTS = {
    "kind": "V",
    "cylinders": 8,
    "angle": 90,
    "bore": 0.094,
    "stroke": 0.075,
    "gap": 0.014,
    "stagger": 0.012,
    "turbo": None,  # None, "outboard", "valley" or "single"
    "cover": "magnesium",
    "block": "cast",
    "plenum": "carbon",
    "wrap": "foil",
    "header": "exhaust",
    "sleeve": "silicone_black",
    "throws": None,
    "tips": None,  # where the exhaust leaves, engine frame: [(x, y, z)] per bank
    "coil": "plastic",
    "scavenge": 1,
}

THROWS = {("F", 3): (0, 240, 120), ("V", 3): (0, 120, 240), ("I", 6): (0, 120, 240, 240, 120, 0), ("V", 4): (0, 180, 180, 0), ("V", 6): (0, 120, 240, 240, 120, 0)}


class Engine:
    def __init__(self, k, spec):
        self.k = k
        self.s = {**DEFAULTS, **spec}
        s = self.s
        self.kind = s["kind"]
        self.m = s["cylinders"] if self.kind == "I" else s["cylinders"] // 2
        self.half = 0.0 if self.kind == "I" else s["angle"] / 2
        self.sides = (0,) if self.kind == "I" else (1, -1)
        self.B, self.S = s["bore"], s["stroke"]
        self.pitch = self.B + s["gap"]
        self.xs = [((self.m - 1) / 2 - i) * self.pitch for i in range(self.m)]
        self.rod = self.S * 1.78
        self.deck = self.S / 2 + self.rod + 0.03
        self.head = self.deck + 0.064
        self.top = self.head + 0.028
        self.W = self.B / 2 + 0.03  # half width of a head
        self.cam = self.B * 0.44
        self.stag = 0 if self.kind == "I" else s["stagger"] / 2
        self.x1 = self.m * self.pitch / 2 + 0.012
        self.x0 = -self.x1
        self.throws = s["throws"] or THROWS[self.kind, self.m]
        # Hot vees breathe out into the valley and in from the outside.
        self.hot_in = s["turbo"] == "valley"

    # A point in a bank: x along the crank, h up the cylinder, w towards the exhaust.
    def angle(self, side):
        return math.radians(self.half * side)

    def out(self, side):
        o = side or 1
        return -o if self.hot_in else o

    def at(self, side, x, h, w=0.0):
        a, z = self.angle(side), w * self.out(side)
        return (x + self.stag * side, h * math.cos(a) - z * math.sin(a), h * math.sin(a) + z * math.cos(a))

    def way(self, side, h, w):
        a, z = self.angle(side), w * self.out(side)
        return (0.0, h * math.cos(a) - z * math.sin(a), h * math.sin(a) + z * math.cos(a))

    def bank(self, side):
        return self.k.at(x=self.stag * side, rx=self.half * side)

    def build(self):
        self.crankcase()
        for i, side in enumerate(self.sides):
            self.block_bank(side)
            self.cover(side, f"engine.cover{i + 1}")
            wide = -self.W if self.hot_in else self.W
            self.k.mark("engine", "cylinder", self.at(side, self.xs[self.m // 2], self.deck * 0.72, wide))
            self.k.mark("engine", "cam covers", self.at(side, self.xs[0] * 0.5, self.top + 0.02))
        fine, self.k.detail = self.k.detail, self.k.detail * 0.45
        with part(self.k, "engine.core"):
            self.rotating()
            for side in self.sides:
                self.valvetrain(side)
        self.k.detail = fine
        with part(self.k, "engine.cut"):
            self.section()
        self.front()
        with part(self.k, "engine.sump"):
            self.sump()
        self.dressing()
        kind = self.s["turbo"]
        if kind:
            getattr(self, f"turbo_{kind}")()
        elif self.kind == "F":
            self.flat_intake()
            self.headers()
        else:
            self.airbox()
            self.headers()
        return self

    # --- castings -------------------------------------------------------------
    def case_outline(self, grow=0.0):
        rail = 0.105 + grow
        c = [(rail - 0.012, -0.06, 0.012 + grow), (-rail + 0.012, -0.06, 0.012 + grow), (0, 0.005, 0.082 + grow)]
        for side in self.sides:
            a = self.angle(side)
            h = 0.12 if self.kind != "F" else 0.1
            c.append((h * math.sin(a), h * math.cos(a), self.B / 2 + 0.012 + grow))
        return hull(c, 24)

    def crankcase(self):
        k, mat = self.k, self.s["block"]
        long = self.x1 - self.x0
        body = self.case_outline()
        k.plate(body, "front", 0, long, mat, bevel=0.005)
        ribs = [self.x1 - 0.006 - i * self.pitch for i in range(self.m + 1)]
        for x in ribs:
            k.plate(self.case_outline(0.007), "front", x, 0.011, mat, bevel=0.003)
        # Rail to the bedplate, with its bolts.
        k.box((0, -0.066, 0), (long + 0.012, 0.014, 0.236), mat, bevel=0.003)
        k.box((0, -0.0755, 0), (long + 0.012, 0.003, 0.238), "steel", bevel=0)
        for z in (0.108, -0.108):
            studs(k, [(x, -0.059, z) for x in np.linspace(self.x0 + 0.02, self.x1 - 0.02, self.m * 2 + 2)], (0, 1, 0), 0.0045)
        for o in (1, -1):
            # Oil gallery, main cross bolts, core plugs and mounts down each side.
            y = -0.028
            k.tube([(self.x0 + 0.004, y, o * 0.106), (self.x1 - 0.004, y, o * 0.106)], 0.0095, mat, n=10)
            for x in ribs:
                studs(k, [(x, 0.0, o * 0.103), (x, -0.046, o * 0.108)], (0, 0.1, o), 0.0065)
            for x in self.xs[:: 2 if self.m > 3 else 1]:
                k.lathe([(0, 0), (0, 0.013), (0.004, 0.0145), (0.006, 0.0145), (0.006, 0.011), (0.003, 0.01), (0.003, 0)], (x, 0.026, o * 0.094), (0, 0.18, o), "steel", n=16)
            x = self.xs[len(self.xs) // 2]
            k.plate([(x - 0.045, -0.055), (x + 0.045, -0.055), (x + 0.03, 0.03), (x - 0.03, 0.03)], "side", o * 0.122, 0.014, "alloy")
            k.plate(sh.rounded([(x - 0.035, 0.1), (x + 0.035, 0.1), (x + 0.035, 0.18), (x - 0.035, 0.18)], 0.01), "top", -0.035, 0.012, "alloy") if o > 0 else k.plate(sh.rounded([(x - 0.035, -0.18), (x + 0.035, -0.18), (x + 0.035, -0.1), (x - 0.035, -0.1)], 0.01), "top", -0.035, 0.012, "alloy")
            k.cyl((x, -0.06, o * 0.165), (x, -0.012, o * 0.165), 0.02, "rubber", n=18)
            k.bolt((x, -0.012, o * 0.165), (0, 1, 0), 0.008)
        # Bellhousing flange at the back.
        ring = hull([(0, 0, 0.132), (0.08, 0.08, 0.055), (-0.08, 0.08, 0.055)], 28)
        k.plate(ring, "front", self.x0 - 0.008, 0.016, mat, bevel=0.002)
        studs(k, [(self.x0 + 0.001, v, u) for u, v in around(sh.inset(sh.ccw(ring), 0.009), 0.055)], (1, 0, 0), 0.0055)
        # Starter, low on the right beside the flange.
        k.cyl((self.x0 + 0.005, 0.045, 0.128), (self.x0 + 0.115, 0.045, 0.128), 0.029, "anodised_black", n=20)
        k.cyl((self.x0 + 0.115, 0.045, 0.128), (self.x0 + 0.125, 0.045, 0.128), 0.024, "alloy", n=20)
        k.cyl((self.x0 + 0.02, 0.087, 0.128), (self.x0 + 0.08, 0.087, 0.128), 0.0155, "alloy", n=16)
        k.bolt((self.x0 + 0.08, 0.087, 0.128), (1, 0, 0), 0.005, "anodised_red")

    def scallop(self, r, base, ends=0.012, cut=None):
        """Outline (x, w) of a row of cylinders seen from above."""
        n = 12 * self.m
        xs = np.linspace(self.x0 + ends, self.x1 - ends, n)
        w = []
        for x in xs:
            d = min(abs(x - c) for c in self.xs)
            w.append(max(base, math.sqrt(max(0, r * r - d * d))))
        far = [(float(x), v) for x, v in zip(xs, w)]
        near = [(float(x), -v) for x, v in zip(xs, w)][::-1]
        return far, near

    def block_bank(self, side):
        k, mat, W, B = self.k, self.s["block"], self.W, self.B
        o = self.out(side)
        lo = 0.075
        with self.bank(side):
            far, near = self.scallop(B / 2 + 0.017, B / 2 - 0.004)
            k.plate(far + near, "top", (lo + self.deck) / 2, self.deck - lo, mat, bevel=0.003)
            # Joint face, and studs' bosses between the cylinders.
            deck = sh.rrect(self.x0 + 0.004, -W + 0.004, self.x1 - 0.004, W - 0.004, 0.018)
            k.plate(deck, "top", self.deck - 0.007, 0.014, mat, bevel=0.0025)
            k.plate(deck, "top", self.deck + 0.0008, 0.0026, "steel", bevel=0)
            for i in range(self.m + 1):
                x = self.x1 - 0.012 - i * (self.x1 - self.x0 - 0.024) / self.m
                for z in (W - 0.013, -W + 0.013):
                    k.cyl((x, lo + 0.02, z), (x, self.deck - 0.01, z), 0.0095, mat, n=10, bevel=0)
            for x in self.xs:
                k.lathe([(0, 0), (0, 0.011), (0.003, 0.0125), (0.005, 0.0125), (0.005, 0.009), (0.002, 0.0085), (0.002, 0)], (x, lo + (self.deck - lo) * 0.45, o * (B / 2 + 0.0155)), (0, 0, o), "steel", n=14)
            # Head.
            head = sh.rrect(self.x0 + 0.002, -W, self.x1 - 0.002, W, 0.016)
            k.plate(head, "top", (self.deck + 0.002 + self.head) / 2, self.head - self.deck - 0.002, mat, bevel=0.003)
            wide = sh.rrect(self.x0, -W - 0.006, self.x1, W + 0.006, 0.02)
            k.plate(wide, "top", (self.head + self.top) / 2, self.top - self.head, mat, bevel=0.003)
            h = self.deck + 0.031
            for i in range(self.m + 1):
                x = self.x1 - 0.008 - i * (self.x1 - self.x0 - 0.016) / self.m
                for z in (W, -W):
                    k.box((x, (self.deck + self.head) / 2, z), (0.012, self.head - self.deck, 0.012), mat, bevel=0.003)
            for x in self.xs:
                # Exhaust port: a flange on two nuts. Intake port opposite.
                k.plate(sh.rounded([(x - 0.036, h - 0.012), (x, h - 0.029), (x + 0.036, h + 0.012), (x, h + 0.029)], 0.011), "side", o * (W + 0.005), 0.01, "steel")
                studs(k, [(x - 0.026, h - 0.011, o * (W + 0.01)), (x + 0.026, h + 0.011, o * (W + 0.01))], (0, 0, o), 0.0048, 0.01, "gold")
                k.plate(sh.rrect(x - B * 0.36, h - 0.027, x + B * 0.36, h + 0.027, 0.014), "side", -o * (W + 0.005), 0.01, "alloy")
                studs(k, [(x + a, h + b, -o * (W + 0.01)) for a in (-B * 0.32, B * 0.32) for b in (-0.019, 0.019)], (0, 0, -o), 0.0036)
            # Water rail over the intake side, threaded bosses at the ends.
            for x, d in ((self.x1 - 0.002, 1), (self.x0 + 0.002, -1)):
                for z in (-0.02, 0.028):
                    k.cyl((x, h, z), (x + d * 0.007, h, z), 0.012, "alloy", n=14)
                    studs(k, [(x + d * 0.007, h, z)], (d, 0, 0), 0.0065)

    def cover_profile(self, grow=0.0):
        """Section of a cam cover: a hump over each camshaft, a trough between."""
        W, c, r = self.W + 0.004 + grow, self.cam, 0.031 + grow
        y = 0.012
        left = [(-c + r * math.cos(t), y + r * math.sin(t) * 1.1) for t in np.radians(np.linspace(170, 38, 9))]
        return [(-W, -0.001), (-W, 0.009), (-W + 0.004, 0.012)] + left + [(-u, v) for u, v in left[::-1]] + [(W - 0.004, 0.012), (W, 0.009), (W, -0.001)]

    def cover(self, side, name):
        k, W = self.k, self.W
        mat = self.s["cover"]
        o = self.out(side)
        long = self.x1 - self.x0 - 0.004
        with part(k, name), self.bank(side), k.at(y=self.top + 0.003):
            prof = self.cover_profile()
            k.plate(prof, "front", 0, long, mat, bevel=0.008, angle=50)
            k.plate(sh.rrect(self.x0 + 0.001, -W - 0.006, self.x1 - 0.001, W + 0.006, 0.02), "top", -0.0008, 0.0024, "rubber", bevel=0)
            k.plate(sh.rrect(self.x0, -W - 0.008, self.x1, W + 0.008, 0.02), "top", 0.004, 0.007, mat, bevel=0.002)
            n = self.m + 2
            for x in np.linspace(self.x0 + 0.018, self.x1 - 0.018, n):
                for z in (W + 0.001, -W - 0.001):
                    k.cyl((x, 0.002, z), (x, 0.0125, z), 0.0078, mat, n=10, bevel=0.001)
                    studs(k, [(x, 0.0125, z)], (0, 1, 0), 0.0042)
            # Ribs across the humps.
            for x in [q + self.pitch / 2 for q in self.xs] + [self.xs[-1] - self.pitch / 2]:
                x = min(self.x1 - 0.014, max(self.x0 + 0.014, x))
                k.plate(self.cover_profile(0.0024), "front", x, 0.005, mat, bevel=0.001)
            trough = 0.021
            for x in self.xs:
                self.coil(x, trough)
            loom(k, [(self.x0 - 0.02, 0.028, 0.013), (self.xs[-1], 0.036, 0.014), (0, 0.037, 0.014), (self.xs[0], 0.036, 0.014)], 0.005, 0.05)
            # Filler or breather, and a boss at the front of each camshaft.
            x = self.xs[0] + self.pitch * 0.36
            if side >= 0:
                k.lathe([(0, 0), (0, 0.019), (0.01, 0.019), (0.012, 0.022), (0.024, 0.022), (0.026, 0.019), (0.026, 0)], (x, 0.04, -o * self.cam), (0, 1, 0), "anodised_red" if mat != "heads" else "anodised_black", n=20)
            else:
                k.fitting((x, 0.045, -o * self.cam), np.array((0, 1.0, 0)), 0.009, "anodised_blue")
            for z in (self.cam, -self.cam):
                k.cyl((self.x1 - 0.006, 0.012, z), (self.x1 + 0.006, 0.012, z), 0.024, mat, n=20)
                k.cyl((self.x0 + 0.006, 0.012, z), (self.x0 - 0.004, 0.012, z), 0.022, mat, n=20)

    def coil(self, x, y):
        k, mat = self.k, self.s["coil"]
        k.box((x, y + 0.012, 0), (0.03, 0.024, 0.026), mat, bevel=0.004)
        k.box((x - 0.022, y + 0.004, 0), (0.018, 0.007, 0.015), mat, bevel=0.002)
        studs(k, [(x - 0.024, y + 0.0075, 0)], (0, 1, 0), 0.0036)
        k.box((x + 0.004, y + 0.018, 0.017), (0.014, 0.01, 0.014), "plastic", bevel=0.002)
        k.box((x - 0.001, y + 0.0245, -0.002), (0.02, 0.003, 0.016), mat, bevel=0.001)
        for z in (-0.0065, 0.0045):
            k.box((x - 0.001, y + 0.0262, z), (0.018, 0.0012, 0.0016), "plastic", bevel=0)

    # --- moving parts -----------------------------------------------------------
    def crank_point(self, i, side=0):
        t = math.radians(self.throws[i] + (180 if self.kind == "F" and side < 0 else 0))
        return self.S / 2 * math.cos(t), self.S / 2 * math.sin(t)

    def rotating(self):
        k, B, S = self.k, self.B, self.S
        steel = "steel"
        k.lathe([(0, 0), (0, 0.022), (0.01, 0.024), (self.x1 - self.x0 + 0.05, 0.024), (self.x1 - self.x0 + 0.07, 0.019), (self.x1 - self.x0 + 0.1, 0.019), (self.x1 - self.x0 + 0.1, 0)], (self.x0 - 0.03, 0, 0), (1, 0, 0), steel, n=24)
        flat = self.kind == "F"
        for i, x in enumerate(self.xs):
            for side in (1, -1) if flat else (0,):
                y, z = self.crank_point(i, side)
                cx = x + (self.stag * side * 1.0 if flat else 0)
                wide = 0.011 if flat else 0.019
                k.cyl((cx - wide, y, z), (cx + wide, y, z), 0.0225, "chrome", n=22, bevel=0.001)
                t = math.atan2(z, y)
                for d in (-1, 1):
                    web = [(0.026 * math.cos(q) + S / 2, 0.026 * math.sin(q)) for q in np.radians(np.linspace(-80, 80, 9))]
                    web += [(-0.072 * math.cos(q), -0.072 * math.sin(q)) for q in np.radians(np.linspace(-58, 58, 13))]
                    poly = [(u * math.sin(t) + v * math.cos(t), u * math.cos(t) - v * math.sin(t)) for u, v in web]
                    k.plate(poly, "front", cx + d * (wide + 0.0065), 0.0125, steel, bevel=0.002)
        for i, x in enumerate(self.xs):
            for side in self.sides:
                self.piston_set(i, x, side)
        # Flywheel and clutch.
        k.lathe([(0, 0.02), (0, 0.098), (0.004, 0.101), (0.012, 0.101), (0.012, 0.094), (0.016, 0.09), (0.016, 0.03)], (self.x0 - 0.046, 0, 0), (1, 0, 0), steel, n=48)
        for i in range(48):
            t = TAU * i / 48
            k.box((self.x0 - 0.0385, 0.1025 * math.cos(t), 0.1025 * math.sin(t)), (0.009, 0.005, 0.0055), steel, bevel=0, rot=(math.degrees(t), 0, 0))

    def piston_set(self, i, x, side):
        k, B = self.k, self.B
        a = self.angle(side)
        y, z = self.crank_point(i, side if self.kind == "F" else 0)
        # Along the cylinder and across it, in the bank's frame.
        up, across = y * math.cos(a) + z * math.sin(a), -y * math.sin(a) + z * math.cos(a)
        pin = up + math.sqrt(self.rod**2 - across**2)
        with self.bank(side):
            px = x
            r = B / 2 - 0.0012
            crown = pin + 0.03
            prof = [(crown - 0.0015, 0), (crown - 0.0015, r * 0.55), (crown, r * 0.62), (crown, r)]
            for g in (0.005, 0.0095, 0.014):
                prof += [(crown - g, r), (crown - g, r - 0.0022), (crown - g - 0.0016, r - 0.0022), (crown - g - 0.0016, r)]
            prof += [(crown - 0.02, r), (crown - 0.0215, r * 0.97), (crown - 0.048, r * 0.965), (crown - 0.05, r * 0.94), (crown - 0.05, r * 0.86), (crown - 0.012, r * 0.8), (crown - 0.012, 0)]
            k.lathe(prof, (px, 0, 0), (0, 1, 0), "alloy", n=30)
            k.cyl((px - r * 0.82, pin, 0), (px + r * 0.82, pin, 0), 0.0105, "chrome", n=14)
            # Rod: big end, small end and an I-section shank.
            dy, dz = pin - up, -across
            t = math.degrees(math.atan2(dz, dy))
            long = self.rod
            with k.at(px, up, across, rx=t):
                k.ring((-0.0095, 0, 0), (1, 0, 0), 0.032, 0.0228, 0.019, "titanium", n=26)
                k.ring((-0.0095, long, 0), (1, 0, 0), 0.0175, 0.0106, 0.019, "titanium", n=20)
                shank = [(-0.0155, 0.026), (0.0155, 0.026), (0.0085, long - 0.014), (-0.0085, long - 0.014)]
                k.plate(shank, "front", 0, 0.0055, "titanium", bevel=0.001)
                for o in (1, -1):
                    k.loft([[(q, 0.026, o * 0.0155), (-q, 0.026, o * 0.0155), (-q, 0.026, o * 0.012), (q, 0.026, o * 0.012)] for q in (0.0085,)] + [[(q, long - 0.014, o * 0.0088), (-q, long - 0.014, o * 0.0088), (-q, long - 0.014, o * 0.006), (q, long - 0.014, o * 0.006)] for q in (0.0085,)], "titanium")
                    k.cyl((0, -0.028, o * 0.0275), (0, 0.022, o * 0.0275), 0.0055, "steel", n=8)

    def valvetrain(self, side):
        k, B = self.k, self.B
        tilt = 12
        with self.bank(side):
            y = self.top + 0.013
            for o in (1, -1):
                k.cyl((self.x0 - 0.006, y, o * self.cam), (self.x1 + 0.03, y, o * self.cam), 0.0115, "steel", n=16)
                k.lathe([(0, 0), (0, 0.034), (0.003, 0.036), (0.011, 0.036), (0.014, 0.034), (0.014, 0.014), (0.018, 0.012), (0.018, 0)], (self.x1 + 0.004, y, o * self.cam), (1, 0, 0), "steel", n=30)
                for i, x in enumerate(self.xs):
                    for d in (-1, 1):
                        q = x + d * B * 0.21
                        t = math.radians(self.throws[i] / 2 + (55 if o > 0 else -40))
                        nose = (self.cam * o + 0.0085 * math.sin(t), y + 0.0085 * math.cos(t), 0.0105)
                        k.plate(hull([(self.cam * o, y, 0.0165), nose], 20), "front", q, 0.012, "chrome", bevel=0.0008)
                        # Valve, spring, retainer and bucket, tilted from the bore.
                        foot = np.array((q, self.deck + 0.004, o * B * 0.2))
                        head = np.array((q, y - 0.02, o * self.cam))
                        way = (head - foot) / np.linalg.norm(head - foot)
                        long = float(np.linalg.norm(head - foot))
                        rv = B * (0.178 if o == -self.out(side) else 0.155)
                        k.lathe([(0, 0), (0, rv), (0.0025, rv), (0.011, 0.005), (0.018, 0.0032), (long, 0.0032), (long, 0)], tuple(foot), tuple(way), "titanium", n=18)
                        k.lathe([(long - 0.012, 0), (long - 0.012, 0.0135), (long, 0.0145), (long + 0.003, 0.0145), (long + 0.003, 0)], tuple(foot), tuple(way), "chrome", n=16)
                        ribs = []
                        for j in range(5):
                            h = long - 0.044 + j * 0.0066
                            ribs += [(h, 0.0105), (h + 0.0017, 0.0128), (h + 0.0034, 0.0105), (h + 0.0045, 0.0085)]
                        k.lathe(ribs, tuple(foot), tuple(way), "gold", n=14)
                for x in [q + self.pitch / 2 for q in self.xs] + [self.xs[-1] - self.pitch / 2]:
                    x = min(self.x1 - 0.012, max(self.x0 + 0.012, x))
                    k.box((x, y - 0.002, o * self.cam), (0.017, 0.03, 0.044), "alloy", bevel=0.004)
                    studs(k, [(x, y + 0.013, o * self.cam + d * 0.016) for d in (-1, 1)], (0, 1, 0), 0.0038)

    # --- section view -----------------------------------------------------------
    def section(self):
        """The castings with the near half of the right-hand bank taken away."""
        k, mat, W, B = self.k, self.s["block"], self.W, self.B
        red = "cutface"
        for side in self.sides:
            near = side >= 0
            lo = 0.075
            with self.bank(side):
                o = self.out(side) if side else 1
                # Removed: the half facing out and down, towards the camera.
                keep = -1 if side == 0 else -side
                if not near:
                    continue
                r = B / 2 + 0.0105
                comb = [(self.x0 + 0.012, 0.0)]
                edge = []
                last = self.x0 + 0.012
                for x in self.xs[::-1]:
                    edge.append((last, x - r))
                    comb += [(x - r * math.cos(t), r * math.sin(t)) for t in np.linspace(0, math.pi, 13)]
                    last = x + r
                edge.append((last, self.x1 - 0.012))
                comb += [(self.x1 - 0.012, 0.0)]
                far, _ = self.scallop(B / 2 + 0.017, B / 2 - 0.004)
                poly = [(u, keep * v) for u, v in comb + [(x, w) for x, w in far[::-1]]]
                k.plate(poly, "top", (lo + self.deck) / 2, self.deck - lo, mat, bevel=0)
                for a, b in edge:
                    k.box(((a + b) / 2, (lo + self.deck) / 2, -keep * 0.0006), (b - a, self.deck - lo, 0.0014), red, bevel=0)
                for x in self.xs:
                    # Wet liner with a blue water jacket behind it.
                    k.lathe([(lo - 0.012, B / 2), (lo - 0.012, B / 2 + 0.0042), (self.deck - 0.006, B / 2 + 0.0042), (self.deck - 0.006, B / 2 + 0.007), (self.deck, B / 2 + 0.007), (self.deck, B / 2)], (x, 0, 0), (0, 1, 0), "chrome", n=24, sweep=180, start=self._start(keep), closed=True)
                    k.lathe([(lo + 0.004, r - 0.0006), (self.deck - 0.008, r - 0.0006)], (x, 0, 0), (0, 1, 0), "water", n=24, sweep=180, start=self._start(keep))
                # Half head: a red face with ports and chambers let into it.
                hw = W / 2
                k.box((0, (self.deck + self.head) / 2 + 0.001, keep * (hw + 0.004)), (self.x1 - self.x0 - 0.004, self.head - self.deck, W - 0.008), mat, bevel=0)
                k.box((0, (self.head + self.top) / 2, keep * (hw + 0.007)), (self.x1 - self.x0, self.top - self.head, W - 0.002), mat, bevel=0)
                face = [(self.x0 + 0.002, self.deck)]
                for x in self.xs[::-1]:
                    face += [(x - B * 0.46, self.deck), (x - B * 0.3, self.deck + 0.013), (x + B * 0.3, self.deck + 0.013), (x + B * 0.46, self.deck)]
                face += [(self.x1 - 0.002, self.deck), (self.x1 - 0.002, self.head), (self.x0 + 0.002, self.head)]
                k.plate(face, "side", keep * 0.0035, 0.0016, red, bevel=0)
                for x in self.xs:
                    k.cyl((x, self.deck + 0.012, keep * 0.002), (x, self.head + 0.03, keep * 0.002), 0.0085, "white", n=12)
                    k.cyl((x, self.deck + 0.004, keep * 0.002), (x, self.deck + 0.016, keep * 0.002), 0.006, "steel", n=10)
        # Crankcase: the left half with its main bearing webs.
        body = [p for p in sh.ccw(self.case_outline())]
        left = [(min(u, -0.0), v) for u, v in body]
        skin = 0.012
        inner = sh.inset(body, skin)
        x_in = self.x1 - 0.012
        half = [p for p in body if p[0] <= 0]
        rings = lambda x: [(x, v, u) for u, v in half]
        inn = [p for p in inner if p[0] <= 0]
        k.loft([rings(self.x0), rings(self.x1)], mat, caps=False, closed_ring=False)
        k.loft([[(self.x0, v, u) for u, v in inn], [(self.x1, v, u) for u, v in inn]], mat, caps=False, closed_ring=False)
        web = sh.ccw([(u, v) for u, v in left])
        for i in range(self.m + 1):
            x = self.x1 - 0.006 - i * self.pitch
            x = max(self.x0 + 0.008, min(self.x1 - 0.008, x))
            wall = _bite(web, 0.0262)
            k.plate(wall, "front", x, 0.0135, mat, bevel=0)
            k.ring((x - 0.0085, 0, 0), (1, 0, 0), 0.0275, 0.0243, 0.017, "gold", n=26)
            for v in (0.036, -0.036):
                k.cyl((x, v * 1.0, -0.036), (x, v * 1.9, -0.036), 0.0055, "steel", n=8)
        for side in self.sides:
            if side < 0:
                self.block_bank(side)
        k.plate(hull([(0, 0, 0.132), (0.08, 0.08, 0.055), (-0.08, 0.08, 0.055)], 28), "front", self.x0 - 0.008, 0.012, mat)

    def _start(self, keep):
        # About +y a lathe starts at -z and turns towards -x.
        return -90 if keep < 0 else 90

    # --- outside ------------------------------------------------------------------
    def front(self):
        """Timing cover, damper, belts and the pumps they turn."""
        k = self.k
        x = self.x1 + 0.003
        mat = self.s["cover"] if self.s["cover"] not in ("carbon", "heads") else "magnesium"
        # One casting low down round the crank, and one up the face of each bank.
        cases = [(hull([(0, 0, 0.081), (0.07, -0.055, 0.027), (-0.07, -0.055, 0.027)], 24), 0.027)]
        tops = []
        for side in self.sides:
            foot = self.at(side, 0, self.deck * 0.36)
            ring = [(foot[2], foot[1], 0.058)]
            for w in (self.cam, -self.cam):
                p = self.at(side, 0, self.top + 0.004, w)
                ring.append((p[2], p[1], 0.037))
            tops += ring[1:]
            cases.append((hull(ring, 24), 0.022))
            # Webs from the crank out to each cam drive.
            for u, v, _ in ring[1:]:
                du, dv = u - foot[2], v - foot[1]
                k.box((x + 0.0215, foot[1] + dv * 0.46, foot[2] + du * 0.46), (0.008, math.hypot(du, dv) * 0.7, 0.006), mat, bevel=0.0025, rot=(math.degrees(math.atan2(du, dv)), 0, 0))
        cases = [(sh.ccw(p), t) for p, t in cases]
        for i, (poly, thick) in enumerate(cases):
            k.plate(poly, "front", x + 0.0045, 0.009, mat, bevel=0.002)
            k.plate(sh.inset(poly, 0.0065), "front", x + thick / 2, thick, mat, bevel=0.006, angle=45)
            others = [sh.inset(q, 0.002) for j, (q, _) in enumerate(cases) if j != i]
            for u, v in around(sh.inset(poly, 0.002), 0.042):
                if any(_contains(q, u, v) for q in others):
                    continue
                k.cyl((x + 0.001, v, u), (x + 0.0135, v, u), 0.0078, mat, n=12, bevel=0.001)
                k.bolt((x + 0.0135, v, u), (1, 0, 0), 0.0041)
        for u, v, r in tops:
            k.lathe([(0, 0.0325), (0.008, 0.0325), (0.011, 0.029), (0.014, 0.0285), (0.0155, 0.019), (0.0135, 0.018), (0.0135, 0)], (x + 0.02, v, u), (1, 0, 0), mat, n=30)
            studs(k, [(x + 0.028, v + 0.0245 * math.sin(t), u + 0.0245 * math.cos(t)) for t in np.linspace(0.4, 0.4 + TAU, 6)[:-1]], (1, 0, 0), 0.0034, 0.0085)
        for u, v, _ in tops[::2]:
            plug(k, (x + 0.0335, v, u), (1, 0.25, 0), 0.0085, tail=(x + 0.02, v * 0.72, u * 0.72))
        k.plate(hull([(0.035, 0.105 if self.kind != "F" else 0.09, 0.023), (0.012, 0.06, 0.026)], 20), "front", x + 0.02, 0.014, "alloy", bevel=0.003)
        nose = x + 0.03
        k.lathe([(0, 0.016), (0, 0.066), (0.002, 0.068)] + [q for i in range(5) for q in ((0.004 + i * 0.0045, 0.068), (0.0062 + i * 0.0045, 0.0645))] + [(0.027, 0.068), (0.029, 0.066), (0.029, 0.05), (0.022, 0.047), (0.022, 0.024), (0.032, 0.022), (0.032, 0)], (nose, 0, 0), (1, 0, 0), "anodised_black", n=40)
        k.bolt((nose + 0.032, 0, 0), (1, 0, 0), 0.011, washer=False)
        # Alternator high on the left, water pump low on the right, oil pumps
        # along the sill.
        wide = 0.155 if self.kind != "F" else 0.17
        alt = (wide * -1, 0.0 if self.kind == "F" else -0.03, 0.026)
        wp = (0.118, 0.072 if self.kind == "I" else 0.02, 0.034)
        idler = (0.035, 0.105 if self.kind != "F" else 0.09, 0.02)
        mid = nose + 0.014
        belt(k, [(0, 0, 0.069), alt, idler, wp], mid, 0.02)
        pulley(k, (mid, alt[1], alt[0]), 0.025)
        pulley(k, (mid, wp[1], wp[0]), 0.033)
        pulley(k, (mid, idler[1], idler[0]), 0.0185)
        self.alternator((mid - 0.03, alt[1], alt[0]))
        self.water_pump((mid - 0.02, wp[1], wp[0]))
        self.oil_pumps()

    def alternator(self, p):
        k = self.k
        x, y, z = p
        k.lathe([(0, 0), (0, 0.03), (0.006, 0.05), (0.018, 0.053), (0.02, 0.05), (0.052, 0.05), (0.054, 0.053), (0.068, 0.05), (0.078, 0.03), (0.078, 0)], (x, y, z), (-1, 0, 0), "alloy", n=30)
        for i in range(12):
            t = TAU * i / 12
            k.box((x - 0.072, y + 0.036 * math.sin(t), z + 0.036 * math.cos(t)), (0.012, 0.012, 0.0045), "dark", bevel=0, rot=(-math.degrees(t), 0, 0))
            k.box((x - 0.036, y + 0.051 * math.sin(t), z + 0.051 * math.cos(t)), (0.03, 0.0035, 0.006), "alloy", bevel=0, rot=(-math.degrees(t) + 90, 0, 0))
        k.box((x - 0.01, y + 0.05, z * 0.86), (0.014, 0.03, 0.05), "alloy", bevel=0.004)
        k.bolt((x - 0.08, y + 0.02, z - 0.02), (-1, 0, 0), 0.005, "gold")
        loom(k, [(x - 0.084, y + 0.02, z - 0.02), (x - 0.12, y + 0.035, z - 0.015), (x - 0.2, y + 0.02, z * 0.82)], 0.0062, 0.06)

    def water_pump(self, p):
        k = self.k
        x, y, z = p
        k.cyl((x, y, z), (x - 0.03, y, z), 0.026, "alloy", n=20)
        pts, rs = [], []
        for i in range(14):
            t = math.radians(-150 + i * 24)
            q = 0.012 + 0.0075 * i / 13
            pts.append((x - 0.045, y + 0.034 * math.sin(t), z + 0.034 * math.cos(t)))
            rs.append(q)
        k.tube(pts, rs, "cast", n=12, smooth=False)
        k.cyl((x - 0.028, y, z), (x - 0.066, y, z), 0.036, "cast", n=24)
        studs(k, [(x - 0.028, y + 0.031 * math.sin(t), z + 0.031 * math.cos(t)) for t in np.linspace(0, TAU, 7)[:-1]], (1, 0, 0), 0.0036)
        self.water_in = (x - 0.066, y - 0.012, z + 0.03)
        k.tube([(x - 0.05, y, z + 0.02), (x - 0.052, y - 0.004, z + 0.055), (x - 0.03, y - 0.01, z + 0.085)], 0.02, "cast", n=14)
        self.coolant = (x - 0.03, y - 0.01, z + 0.085)

    def oil_pumps(self):
        """The dry sump stack: one pressure and several scavenge stages in a row,
        turned from the crank by a toothed belt."""
        k = self.k
        y, z = -0.052, -0.165
        x = self.x1 + 0.012
        belt(k, [(0, 0, 0.03), (z, y, 0.028)], x + 0.062, 0.014, 0.0035)
        pulley(k, (x + 0.062, y, z), 0.0265, 0.017, "anodised_red")
        k.cyl((x, y, z), (x + 0.055, y, z), 0.014, "steel", n=14)
        stages = 5 if self.m > 3 else 4
        k.mark("engine", "circuit", (x - 0.05, y, z - 0.03))
        w = min(0.05, (self.x1 - self.x0 - 0.05) / stages)
        self.scavenge = []
        for i in range(stages):
            a = x - i * w
            k.plate(sh.rrect(z - 0.032, y - 0.036, z + 0.032, y + 0.036, 0.016), "front", a - w / 2 + 0.002, w - 0.005, "alloy" if i else "anodised_black", bevel=0.003)
            k.plate(sh.rrect(z - 0.035, y - 0.039, z + 0.035, y + 0.039, 0.017), "front", a, 0.005, "alloy", bevel=0.001)
            k.fitting((a - w / 2, y + 0.034, z), np.array((0, 1.0, 0)), 0.0085, "anodised_blue")
            self.scavenge.append((a - w / 2, y - 0.036, z))
        end = x - stages * w
        k.plate(sh.rrect(z - 0.035, y - 0.039, z + 0.035, y + 0.039, 0.017), "front", end, 0.007, "alloy", bevel=0.001)
        studs(k, [(end - 0.004, y + v, z + u) for u in (-0.023, 0.023) for v in (-0.027, 0.027)], (-1, 0, 0), 0.0045)
        for q in (x - 0.01, end + 0.02):
            k.box((q, y + 0.012, z + 0.045), (0.02, 0.03, 0.05), "alloy", bevel=0.005)

    def sump(self):
        k = self.k
        top, deep = -0.077, 0.05
        prof = [(-0.115, 0), (0.115, 0), (0.115, -0.012), (0.082, -deep), (-0.082, -deep), (-0.115, -0.012)]
        
        with k.at(y=top):
            k.plate(sh.rounded(prof, [0.002, 0.002, 0.01, 0.014, 0.014, 0.01]), "front", 0, self.x1 - self.x0, "magnesium", bevel=0.005)
            k.box((0, -0.006, 0), (self.x1 - self.x0 + 0.012, 0.01, 0.24), "magnesium", bevel=0.003)
            for x in np.linspace(self.x0 + 0.03, self.x1 - 0.03, self.m * 2 + 1):
                k.box((x, -deep - 0.003, 0), (0.005, 0.008, 0.15), "magnesium", bevel=0.0015)
            for z in (0.1125, -0.1125):
                studs(k, [(x, -0.011, z) for x in np.linspace(self.x0 + 0.03, self.x1 - 0.03, self.m * 2 + 1)], (0, -1, 0), 0.0042)
            for x in self.scavenge[1:]:
                k.cyl((x[0], -0.028, -0.09), (x[0], -0.028, -0.112), 0.0125, "magnesium", n=14)
                k.fitting((x[0], -0.028, -0.112), np.array((0, 0, -1.0)), 0.0085, "anodised_blue")

    def dressing(self):
        """Lines and wiring that make an engine look installed."""
        k = self.k
        y0 = -0.077 - 0.028
        for x, y, z in self.scavenge[1:]:
            braided(k, [(x, y0, -0.122), (x, y0 - 0.004, -0.148), (x, y - 0.02, z - 0.004), (x, y - 0.002, z)], 0.0085, None)
        # Main loom along the back of the block and down to the sensors.
        y = 0.07 if self.kind != "F" else 0.02
        z = -0.13 if self.kind != "I" else -0.1
        if self.kind != "F":
            for x in self.xs:
                studs(k, [(x + self.pitch * 0.3, 0.03, -0.1)], (0, 0.2, -1), 0.006, 0.012, "gold")
                plug(k, (x + self.pitch * 0.3, 0.031, -0.112), (0, 0.2, -1), 0.0085, tail=(x + self.pitch * 0.3 - 0.03, y, z - 0.012))
            loom(k, [(self.x1 - 0.02, y - 0.03, z), (self.xs[0], y, z - 0.012), (0, y + 0.004, z - 0.014), (self.x0 + 0.03, y, z - 0.012), (self.x0 - 0.02, y + 0.06, z + 0.02)], 0.0085, 0.045)
        # Oil filter standing off the front left of the block.
        x = self.x0 + 0.07
        k.cyl((x, -0.02, -0.112), (x, -0.02, -0.135), 0.024, "alloy", n=20)
        k.lathe([(0, 0), (0, 0.03), (0.004, 0.034), (0.008, 0.034), (0.01, 0.031), (0.066, 0.031), (0.074, 0.026), (0.076, 0)], (x, -0.02, -0.135), (0, 0, -1), "anodised_blue", n=26)
        for i in range(6):
            k.ring((x, -0.02, -0.155 - i * 0.008), (0, 0, -1), 0.0335, 0.03, 0.003, "anodised_blue", n=26, bevel=0)

    # --- naturally aspirated intakes ----------------------------------------------
    def airbox(self):
        """A trumpet and throttle for every cylinder under one carbon airbox."""
        k, B = self.k, self.B
        r = B * 0.27
        h = self.deck + 0.031
        high = self.at(1 if self.kind != "I" else 0, 0, self.top + 0.045, self.W)[1]
        inner = self.at(1 if self.kind != "I" else 0, 0, self.top, -self.W)
        deck = max(inner[1] + 0.03, self.at(self.sides[0], 0, h, -self.W)[1] + 0.09)
        zs = []
        for side in self.sides:
            for x in self.xs:
                a = np.array(self.at(side, x, h, -self.W - 0.01))
                d = np.array(self.way(side, 0, -1))
                z = a[2] + d[2] * 0.03
                z = math.copysign(max(abs(z), r * 1.35), side)
                top = np.array((a[0], deck, z))
                k.tube([tuple(a), tuple(a + d * 0.022), (a[0], (a[1] + deck) / 2 + 0.01, z), (a[0], deck - 0.03, z)], [r, r, r, r], "carbon" if self.s["plenum"] == "carbon" else "alloy", n=18, per=5)
                # Throttle body, its spindle, and the injector above the port.
                k.cyl((a[0], deck - 0.034, z), (a[0], deck - 0.004, z), r * 1.16, "alloy", n=20, bevel=0.002)
                zs.append(z)
                with part(k, "engine.core"):
                    k.lathe([(0, r * 0.98), (0.03, r), (0.048, r * 1.12), (0.058, r * 1.36), (0.061, r * 1.5), (0.0625, r * 1.5), (0.059, r * 1.32), (0.045, r * 1.04), (0.0, r * 0.9)], tuple(top), (0, 1, 0), "carbon", n=26)
                q = a + d * 0.018
                up = np.array((0, 1.0, 0)) * 0.6 + d * -0.5
                self.injector(tuple(q + np.array((0, r * 0.7, 0))), tuple(up))
            z = zs[-1]
            k.cyl((self.x0 + 0.0, deck - 0.019, z), (self.x1 + 0.012, deck - 0.019, z), 0.0042, "steel", n=8)
            # Fuel rail over the injectors.
            a = np.array(self.at(side, 0, h, -self.W - 0.01)) + np.array(self.way(side, 0, -1)) * 0.018
            up = np.array((0, 0.6, 0)) - np.array(self.way(side, 0, -1)) * 0.5
            rail = a + np.array((0, r * 0.7, 0)) + up / np.linalg.norm(up) * 0.056
            k.cyl((self.xs[-1] - 0.035, rail[1], rail[2]), (self.xs[0] + 0.035, rail[1], rail[2]), 0.0095, "anodised_red", n=14)
            braided(k, [(self.xs[-1] - 0.036, rail[1], rail[2]), (self.xs[-1] - 0.075, rail[1], rail[2] * 0.8), (self.x0 - 0.04, rail[1] - 0.05, 0.02 * (side or 1))], 0.006, "anodised_blue")
        self.deck_y = deck
        half = max(abs(z) for z in zs) + r * 1.5 + 0.014
        self.box_half = half
        x0, x1 = self.x0 + 0.004, self.x1 + 0.006
        # Base plate stays; the lid lifts away and shows the trumpets.
        k.plate(sh.rrect(x0, -half, x1, half, 0.03), "top", deck, 0.008, "carbon", bevel=0.002)
        with part(k, "engine.intake"):
            self.lid(x0, x1, half, deck + 0.005, self.s.get("lid", 0.12))
            studs(k, [(u, deck + 0.013, v) for u, v in around(sh.rrect(x0 + 0.006, -half + 0.006, x1 - 0.006, half - 0.006, 0.026), 0.07)], (0, 1, 0), 0.0042, material="alloy")

    def lid(self, x0, x1, half, y, high):
        """A moulded carbon lid. `mouth` in the spec faces it: "front", "rear" or
        "up", where the duct from the roof, grille or flank arrives."""
        k = self.k
        mouth = self.s.get("mouth", "front")
        mat = self.s["plenum"]
        k.mark("engine", "airbox", ((x0 + x1) / 2, y + high * 0.8, half * 0.5))
        k.plate(sh.rrect(x0, -half, x1, half, 0.03), "top", y + 0.004, 0.006, mat, bevel=0.0015)
        rings = []
        n = 11
        for i in range(n):
            f = i / (n - 1)
            x = x0 + 0.006 + (x1 - x0 - 0.012) * f
            g = f if mouth == "front" else 1 - f
            end = min(1, min(f, 1 - f) / 0.1)
            soft = math.sqrt(1 - (1 - end) ** 2)
            top = high * (0.62 + 0.38 * g) * (0.75 + 0.25 * soft)
            w = (half - 0.008) * (0.93 + 0.07 * soft)
            rings.append([(x, y + 0.004 + v, u) for u, v in _dome(w, top, 0.55)])
        k.loft(rings, mat, angle=60)
        for f in (0.3, 0.5, 0.7):
            x = x0 + (x1 - x0) * f
            g = f if mouth == "front" else 1 - f
            k.loft([[(x + d, y + 0.004 + v, u) for u, v in _dome((half - 0.006), high * (0.62 + 0.38 * g) + 0.003, 0.55)] for d in (-0.006, 0.006)], mat, angle=30)
        if mouth in ("front", "rear"):
            o = 1 if mouth == "front" else -1
            xm = x1 if o > 0 else x0
            hm = high * 0.86
            ring = lambda x, w, h, r: [(x, y + 0.012 + v, u) for u, v in sh.rrect(-w, 0, w, h, r, 5)]
            k.loft([ring(xm - o * 0.03, half * 0.86, hm, 0.03), ring(xm + o * 0.03, half * 0.8, hm, 0.03)], mat, angle=40)
            k.loft([ring(xm + o * 0.0305, half * 0.76, hm * 0.94, 0.026), ring(xm + o * 0.031, half * 0.76, hm * 0.94, 0.026)], "mesh", angle=40)
            self.inlet = (xm + o * 0.03, y + 0.012 + hm / 2, 0.0)
        else:
            r = half * 0.62
            xm = x0 + (x1 - x0) * 0.5
            k.lathe([(0, r * 1.12), (0.03, r * 1.02), (0.05, r), (0.055, r * 1.04), (0.06, r), (0.06, r * 0.9), (0.03, r * 0.9)], (xm, y + high * 0.86, 0), (0, 1, 0), mat, n=32)
            k.lathe([(0.04, 0), (0.04, r * 0.9)], (xm, y + high * 0.86, 0), (0, 1, 0), "mesh", n=24)
            self.inlet = (xm, y + high * 0.86 + 0.06, 0.0)

    def injector(self, p, d, long=0.05):
        k = self.k
        k.lathe([(0, 0), (0, 0.005), (0.012, 0.005), (0.012, 0.0085), (0.034, 0.0085), (0.036, 0.0055), (long, 0.0055), (long, 0)], p, d, "plastic", n=10)
        q = np.array(p) + np.array(d) / np.linalg.norm(d) * 0.026
        k.box(tuple(q + np.array((0.012, 0, 0))), (0.014, 0.009, 0.009), "plastic", bevel=0.001)

    def flat_intake(self):
        """The boxer's: two runners' logs above the banks, a carbon airbox between
        them and a trunk to each side of the engine lid."""
        k, B = self.k, self.B
        r = B * 0.25
        h = self.deck + 0.031
        rise = 0.17
        for side in self.sides:
            z = side * (h - 0.05)
            for x in self.xs:
                a = np.array(self.at(side, x, h, -self.W - 0.01))
                k.tube([tuple(a), (a[0], a[1] + 0.03, a[2]), (a[0], rise - 0.035, z), (a[0], rise, z)], r, "alloy", n=16, per=5)
                k.lathe([(0, r), (0, r * 1.2), (0.026, r * 1.2), (0.026, r)], (a[0], a[1] + 0.03, a[2]), (0, 1, 0), "silicone_black", n=18)
                for q in (0.004, 0.022):
                    clamp(k, (a[0], a[1] + 0.03 + q, a[2]), (0, 1, 0), r * 1.2, w=0.007)
                self.injector((a[0] + 0.0, a[1] + 0.018, a[2] - side * r * 0.9), (0, 0.8, -side * 0.55))
            q = self.at(side, 0, h, -self.W)
            k.cyl((self.xs[-1] - 0.04, q[1] + 0.062, q[2] - side * (r * 0.9 + 0.029)), (self.xs[0] + 0.04, q[1] + 0.062, q[2] - side * (r * 0.9 + 0.029)), 0.0095, "anodised_red", n=14)
            log = [(self.x0 + 0.0, rise + 0.03, z), (0, rise + 0.032, z), (self.x1 - 0.005, rise + 0.03, z)]
            k.tube(log, [0.043, 0.047, 0.044], "carbon", n=22, per=6)
            for x in (self.x0 - 0.001, self.x1 - 0.004):
                k.pod((x, rise + 0.03, z), (0.05, 0.088, 0.088), "carbon", power=2.2)
        with part(k, "engine.intake"):
            y = rise + 0.045
            zi = h - 0.05 - 0.03
            k.mark("engine", "airbox", (0, y + 0.06, zi * 0.5))
            self.box_half = zi
            rings = []
            for f in np.linspace(0, 1, 11):
                x = self.x0 + 0.03 + (self.x1 - self.x0 - 0.05) * f
                end = min(1, min(f, 1 - f) / 0.14)
                soft = math.sqrt(1 - (1 - end) ** 2)
                rings.append([(x, y - 0.045 + v, u) for u, v in _dome(zi * (0.86 + 0.14 * soft), 0.13 * (0.7 + 0.3 * soft), 0.5)])
            k.loft(rings, "carbon", angle=60)
            k.plate(sh.rrect(self.x0 + 0.03, -zi - 0.004, self.x1 - 0.02, zi + 0.004, 0.03), "top", y - 0.045, 0.008, "carbon", bevel=0.002)
            studs(k, [(u, y - 0.038, v) for u, v in around(sh.rrect(self.x0 + 0.036, -zi + 0.002, self.x1 - 0.026, zi - 0.002, 0.026), 0.06)], (0, 1, 0), 0.0042, material="alloy")
            # The single butterfly and its twin black trunks.
            x = self.x0 + 0.03
            k.cyl((x + 0.01, y + 0.02, 0), (x - 0.05, y + 0.02, 0), 0.052, "alloy", n=30)
            k.box((x - 0.022, y + 0.02, 0.066), (0.05, 0.05, 0.04), "plastic", bevel=0.006)
            clamp(k, (x - 0.052, y + 0.02, 0), (1, 0, 0), 0.053)
            k.pod((x - 0.1, y + 0.022, 0), (0.12, 0.115, 0.26), "plastic", power=3)
            for side in (1, -1):
                k.hose([(x - 0.1, y + 0.03, side * 0.1), (x - 0.1, y + 0.045, side * 0.2), (x - 0.06, y + 0.07, side * 0.3), (x + 0.02, y + 0.1, side * 0.36)], 0.05, "plastic", ribs=0.016, clamps="steel", n=18)
        self.inlet = (self.x0 - 0.07, y + 0.05, 0.0)

    # --- exhaust ------------------------------------------------------------------
    def headers(self, target=None, r=0.0215):
        """Equal-length pipes from each bank into a collector, then the tailpipe."""
        k, mat = self.k, self.s["header"]
        h = self.deck + 0.031
        for i, side in enumerate(self.sides):
            with part(k, f"engine.hot{i + 1}"):
                n = np.array(self.way(side, 0, 1))
                o = side or 1
                mid = np.array(self.at(side, 0, h, self.W + 0.01))
                merge = self.s.get("merge")
                if target:
                    c = np.array(target(o))
                elif merge and self.kind == "V":
                    c = np.array((merge[0], merge[1], o * max(merge[2], abs(mid[2]) + 0.01)))
                elif self.kind == "F":
                    c = np.array((self.x0 - 0.06, mid[1] - 0.075, mid[2] - o * 0.03))
                else:
                    c = np.array((self.x0 - 0.05, max(-0.05, mid[1] - 0.15), mid[2] + o * 0.045))
                self.collect(side, c, n, r, mat)
                self.tail(o, c, mat)

    def collect(self, side, c, n, r, mat, axis=(-1, 0, 0), xs=None, reach=0.05):
        """Pipes from the ports of one bank to a merge at c, flowing along axis."""
        k = self.k
        o = side or 1
        h = self.deck + 0.031
        xs = xs or self.xs
        axis = np.array(axis, float) / np.linalg.norm(axis)
        m = len(xs)
        ref = np.array((0, 1.0, 0)) if abs(axis[1]) < 0.8 else np.array((1.0, 0, 0))
        u = np.cross(axis, ref)
        u /= np.linalg.norm(u)
        v = np.cross(u, axis)
        ring = r * (1.18 if m == 3 else 1.44) if m > 2 else r * 1.02
        slots = [ring * (u * math.cos(t) + v * math.sin(t)) for t in [TAU * (q + 0.5) / m + 0.3 for q in range(m)]]
        # The pipes from the far end take the outer places.
        slots.sort(key=lambda s: -(s @ n))
        for j, x in enumerate(sorted(xs, key=lambda q: -abs(q - c[0]))):
            a = np.array(self.at(side, x, h, self.W + 0.01))
            b = c + slots[j]
            run = abs(x - c[0])
            p1 = a + n * (reach + 0.012 * j)
            back = b - axis * min(0.14, 0.05 + run * 0.3)
            pts = [a, a + n * 0.018, p1]
            way = back - p1
            if np.linalg.norm(way) > 0.1:
                bend = p1 + axis * min(0.05, run * 0.3) + n * 0.014 + np.array((0, (back[1] - p1[1]) * 0.35, 0))
                pts.append(bend)
            pts += [back, b]
            k.tube([tuple(p) for p in pts], r, mat, n=14, per=6)
            k.lathe([(0, r), (0, r * 1.18), (0.007, r * 1.12), (0.007, r)], tuple(a), tuple(n), "steel", n=14)
            for q, d in ((a + n * 0.0085, n), (b - axis * 0.004, axis), (a + n * 0.034, n)):
                bead(k, q, d, r, mat)
            probe(k, a + n * 0.026 + np.cross(n, (1.0, 0, 0)) * r, np.cross(n, (1.0, 0, 0)), n)
        R = ring + r
        k.mark("engine", "exhaust", c + axis * 0.02)
        k.lathe([(-0.004, R * 1.02), (0.012, R * 1.03), (0.02, R * 0.98), (0.075, r * 1.55), (0.105, r * 1.5)], tuple(c), tuple(axis), mat, n=26)
        clamp(k, c + axis * 0.1, axis, r * 1.55, w=0.01)
        k.fitting(tuple(c + axis * 0.05 + v * r * 1.8), v, 0.007, "gold")
        return c + axis * 0.105

    def tail(self, o, c, mat):
        """The pipe from a collector to where this car's exhaust leaves."""
        k = self.k
        tips = self.s["tips"]
        start = c + np.array((-0.105, 0, 0))
        if not tips:
            return
        tip = np.array(tips if not isinstance(tips[0], (tuple, list)) else tips[0 if o > 0 else -1], float)
        if not isinstance(tips[0], (tuple, list)):
            tip[2] *= o
        via = self.s.get("via")
        pts = [start, start + np.array((-0.05, 0, 0))]
        for p in via or ():
            pts.append(np.array((p[0], p[1], p[2] * o)))
        lead = self.s.get("lead", (-0.1, 0, 0))
        pts += [tip - np.array((lead[0], lead[1], lead[2] * o)), tip]
        k.tube([tuple(p) for p in pts], 0.0335, mat, n=18, per=8)

    # --- turbocharged layouts ----------------------------------------------------
    def log_plenum(self, side, y_off=0.0):
        """A tapered charge plenum along a bank's intake side with one runner a cylinder."""
        k, B = self.k, self.B
        h = self.deck + 0.031
        r = B * 0.23
        n = np.array(self.way(side, 0, -1))
        up = np.array((0, 1.0, 0))
        a0 = np.array(self.at(side, 0, h, -self.W - 0.01))
        if self.hot_in or self.kind == "I":
            c = a0 + n * 0.075 + up * (0.045 if self.kind == "I" else 0.06)
        else:
            z = max(0.062, abs(a0[2]) - 0.03) * (side or 1)
            c = np.array((a0[0], max(a0[1] + 0.12, self.at(side, 0, self.top + 0.02, -self.W)[1] + 0.03), z))
        for x in self.xs:
            a = np.array(self.at(side, x, h, -self.W - 0.01))
            b = np.array((a[0], c[1], c[2]))
            k.tube([tuple(a), tuple(a + n * 0.024), tuple(b - (b - a - n * 0.024) * 0.35), tuple(b)], r, "alloy", n=16, per=5)
            q = a + n * 0.02 + up * r * 0.75 if not self.kind == "I" else a + n * 0.014 + up * r * 0.8
            d = up * 0.75 - n * 0.4
            self.injector(tuple(q), tuple(d))
        rail = np.array(self.at(side, 0, h, -self.W - 0.01)) + n * 0.02 + up * r * 0.78 + (up * 0.75 - n * 0.4) / math.hypot(0.75, 0.4) * 0.056
        k.cyl((self.xs[-1] - 0.035, rail[1], rail[2]), (self.xs[0] + 0.035, rail[1], rail[2]), 0.0095, "anodised_red", n=14)
        return c

    def plenum_body(self, c, x0, x1, r=0.046, big=1.12, material=None):
        k = self.k
        mat = material or self.s["plenum"]
        # Flattened tube with domed ends, a weld bead and sensor bosses.
        n = 9
        rings = []
        for i in range(n):
            f = i / (n - 1)
            x = x0 + (x1 - x0) * f
            end = min(1, min(f, 1 - f) / 0.1)
            soft = math.sqrt(max(0.02, 1 - (1 - end) ** 2))
            q = r * (1 + (big - 1) * f) * (0.55 + 0.45 * soft)
            rings.append([(x, c[1] + q * math.sin(t), c[2] + q * 0.92 * math.cos(t)) for t in np.linspace(0, TAU, 25)[:-1]])
        k.loft(rings, mat, angle=60)
        plug(k, (x0 + (x1 - x0) * 0.3, c[1] + r * 1.0, c[2]), (0, 1, 0), 0.01)

    def throttle(self, p, d, r=0.034):
        """An electronic throttle on a plenum's mouth. Returns where the pipe joins."""
        k = self.k
        d = np.array(d, float) / np.linalg.norm(d)
        p = np.array(p, float)
        k.cyl(tuple(p - d * 0.01), tuple(p + d * 0.05), r * 1.18, "alloy", n=26, bevel=0.002)
        k.ring(tuple(p + d * 0.002), tuple(d), r * 1.42, r * 1.1, 0.008, "alloy", n=26)
        ref = np.array((0, 1.0, 0)) if abs(d[1]) < 0.8 else np.array((0, 0, 1.0))
        k.box(tuple(p + d * 0.027 + ref * r * 1.35), (0.05, 0.034, 0.05), "plastic", bevel=0.006)
        k.cyl(tuple(p + d * 0.027 - ref * r * 1.1), tuple(p + d * 0.027 - ref * r * 1.5), 0.012, "steel", n=12)
        return p + d * 0.05

    def turbo_outboard(self):
        """Exhausts outside, a turbocharger low beside each bank, charge air in the vee."""
        k = self.k
        inline = self.kind == "I"
        size = self.s.get("size", 0.036)
        h = self.deck + 0.031
        plen = []
        self.charge = []
        for i, side in enumerate(self.sides):
            c = self.log_plenum(side)
            plen.append(c)
        # Plenums meet at a throttle each; both face the front.
        with part(k, "engine.intake"):
            for c in plen:
                x1 = self.x1 + 0.0
                self.plenum_body(c, self.x0 + 0.01, x1, 0.046 if not inline else 0.05)
                self.charge.append(self.throttle((x1 - 0.006, c[1], c[2]), (1, 0, 0)))
            if len(plen) == 2:
                y = plen[0][1]
                k.cyl((0, y, plen[0][2]), (0, y, plen[1][2]), 0.018, "alloy", n=16)
        groups = [(0, None)] if not inline else [(0, self.xs[:3]), (0, self.xs[3:])]
        if not inline:
            groups = [(s, None) for s in self.sides]
        self.turbos = []
        for i, (side, xs) in enumerate(groups):
            with part(k, f"engine.hot{(i + 1) if not inline else 1}"):
                n = np.array(self.way(side, 0, 1))
                o = side or 1
                mid = np.array(self.at(side, 0, h, self.W + 0.01))
                if inline:
                    x = sum(xs) / 3
                    place = np.array((x - 0.02, mid[1] - 0.24, mid[2] + 0.1))
                    axis = np.array((0, -1.0, 0.05))
                    c = np.array((x - 0.055, mid[1] - 0.1, mid[2] + 0.075))
                    end = self.collect(side, c, n, 0.019, self.s["header"], axis, xs, reach=0.03)
                    turn, feed, out = 0, 90, 60
                else:
                    drop = self.s.get("drop", -0.08)
                    place = np.array((self.x0 - 0.02, drop, mid[2] + o * 0.05))
                    c = np.array((self.x0 + 0.01, drop + 0.115, mid[2] + o * 0.05 + o * 0.03))
                    end = self.collect(side, c, n, 0.0195, self.s["header"], (-0.45, -1.0, 0), reach=0.042)
                    turn, feed, out = 0, 90 if o > 0 else 90, 75 if o > 0 else 105
                p = turbo(k, tuple(place), size, turn=turn, out=out, feed=feed, wrap=self.s["wrap"])
                fp, fd, fr = p["feed"]
                k.tube([tuple(end), tuple((np.array(end) + np.array(fp)) / 2 + np.array((0, 0.0, o * 0.004))), tuple(np.array(fp) - np.array(fd) * 0.0)], 0.029, self.s["header"], n=16)
                flange(k, fp, fd, 0.026, holes=4)
                self.turbos.append((o, p))
                self.after(o, p)
                self.wastegate(np.array(end), o)
        self.charge_pipes()

    def wastegate(self, p, o):
        """An external gate teed off the collector, with its own dump pipe."""
        k = self.k
        a = p + np.array((0.035, 0.0, o * 0.035))
        k.tube([tuple(p), tuple(p + np.array((0.02, 0.0, o * 0.02))), tuple(a)], 0.0155, self.s["header"], n=12)
        d = np.array((0.4, 0.75, o * 0.35))
        d /= np.linalg.norm(d)
        k.lathe([(-0.012, 0), (-0.012, 0.019), (0.016, 0.02), (0.018, 0.027), (0.024, 0.027), (0.026, 0.02), (0.03, 0.02), (0.032, 0.03), (0.05, 0.03), (0.054, 0.026), (0.058, 0.01), (0.058, 0)], tuple(a), tuple(d), "steel", n=22)
        k.lathe([(0.0325, 0.0305), (0.0495, 0.0305)], tuple(a), tuple(d), "anodised_red", n=22)
        k.fitting(tuple(a + d * 0.058), d, 0.004, "anodised_blue")

    def after(self, o, ports):
        """Turbine outlet to the tailpipe."""
        k = self.k
        p, d, r = ports["outlet"]
        p, d = np.array(p), np.array(d)
        clamp(k, p + d * 0.004, d, r * 1.05)
        tips = self.s["tips"]
        if not tips:
            k.tube([tuple(p), tuple(p + d * 0.06), tuple(p + d * 0.14 + np.array((0, 0.02, 0)))], [r, r, r * 1.05], self.s["header"], n=18)
            return
        tip = np.array(tips if not isinstance(tips[0], (tuple, list)) else tips[0 if o > 0 else -1], float)
        if not isinstance(tips[0], (tuple, list)):
            tip[2] *= o
        if self.s["turbo"] == "single" and abs(tip[2]) > 0.05:
            # One turbine, two outlets: the pipe forks on its way to them.
            fork = np.array((tip[0] + 0.2, tip[1] - 0.035, 0.0))
            k.tube([tuple(q) for q in (p, p + d * 0.06, fork + np.array((0.07, -0.03, 0)), fork)], r, self.s["header"], n=18, per=8)
            for s in (1, -1):
                end = tip * np.array((1, 1, s))
                k.tube([tuple(q) for q in (fork + np.array((0.03, -0.008, 0)), fork + np.array((-0.05, 0.012, s * 0.03)), end + np.array((0.06, 0, 0)), end)], r * 0.7, self.s["header"], n=16, per=8)
            return
        lead = self.s.get("lead", (-0.12, 0, 0))
        pts = [p, p + d * 0.06]
        for q in self.s.get("via") or ():
            pts.append(np.array((q[0], q[1], q[2] * o)))
        pts += [tip - np.array((lead[0], lead[1], lead[2] * o)), tip]
        k.tube([tuple(q) for q in pts], r, self.s["header"], n=18, per=8)

    def charge_pipes(self):
        """Compressor to cooler and cooler back to throttle; coolers sit outboard."""
        k = self.k
        cool = self.s.get("cooler")  # (x, y, z) of the right-hand cooler's inner face
        for i, (o, p) in enumerate(self.turbos):
            q, d, r = p["delivery"]
            q, d = np.array(q), np.array(d)
            throat = self.charge[min(i, len(self.charge) - 1)]
            if cool:
                c = np.array((cool[0], cool[1], cool[2] * o))
                pipe(k, [q, q + d * 0.05, c + np.array((-0.02, 0.02, -o * 0.1)), c], 0.026, "alloy", sleeve=self.s["sleeve"])
                if self.kind != "I" or i == 0:
                    e = c + np.array((0.12, 0.05, 0))
                    pipe(k, [throat, throat + np.array((0.06, 0.01, o * 0.01)), (e + throat) / 2 + np.array((0.07, 0.04, 0)), e], 0.031, "alloy", sleeve=self.s["sleeve"])
            else:
                pipe(k, [q, q + d * 0.045, q + d * 0.075 + np.array((0.07, 0.0, o * 0.03)), q + np.array((0.2, 0.03, o * 0.05))], 0.026, "alloy", sleeve=self.s["sleeve"])
            if not cool and (self.kind != "I" or i == 0):
                pipe(k, [throat, throat + np.array((0.05, 0, 0)), throat + np.array((0.09, -0.02, o * 0.06)), throat + np.array((0.08, -0.06, o * 0.16))], 0.031, "alloy", sleeve=self.s["sleeve"])
            q, d, r = p["inlet"]
            q, d = np.array(q), np.array(d)
            k.lathe([(0, r * 0.95), (0, r * 1.08), (0.03, r * 1.08), (0.03, r)], tuple(q), tuple(d), "silicone_black", n=22)
            clamp(k, q + d * 0.018, d, r * 1.08, w=0.009)
            k.tube([tuple(q + d * 0.03), tuple(q + d * 0.08 + np.array((0, 0.02, o * 0.01))), tuple(q + d * 0.13 + np.array((0, 0.07, o * 0.035)))], [r * 1.02, r * 1.05, r * 1.2], "carbon", n=20, caps=False)
            a, b = q + d * 0.08 + np.array((0, 0.02, o * 0.01)), q + d * 0.13 + np.array((0, 0.07, o * 0.035))
            e = (b - a) * 0.6 + np.array((0, 0.03, 0))
            e /= np.linalg.norm(e)
            R = r * 1.2
            k.lathe([(-0.004, R * 0.97), (0.012, R * 1.03), (0.024, R * 1.16), (0.03, R * 1.3), (0.033, R * 1.3), (0.028, R * 1.12), (0.014, R * 0.98)], tuple(b), tuple(e), "carbon", n=30)
            k.lathe([(0.012, 0), (0.012, R * 0.99)], tuple(b), tuple(e), "mesh", n=22)

    def turbo_valley(self):
        """Exhausts into the vee and both turbochargers between the banks."""
        k = self.k
        h = self.deck + 0.031
        size = self.s.get("size", 0.036)
        self.charge = []
        for side in self.sides:
            c = self.log_plenum(side)
            self.plenum_body(c, self.x0 + 0.01, self.x1 - 0.0, 0.042)
            self.charge.append(self.throttle((self.x1 - 0.006, c[1], c[2]), (1, 0, 0), 0.03))
        self.turbos = []
        y = self.at(1, 0, h, self.W)[1] + self.s.get("lift", 0.1)
        # One behind the other for a narrow vee, side by side in a wide one.
        spots = [(-0.02, y, 0.062, 1), (-0.02, y, -0.062, -1)] if self.s["angle"] > 100 else [(self.pitch * 0.95, y, 0.012, 1), (-self.pitch * 0.95, y, -0.012, -1)]
        for i, (x, ty, z, o) in enumerate(spots):
            with part(k, f"engine.hot{i + 1}"):
                n = np.array(self.way(o, 0, 1))
                p = turbo(k, (x, ty, z), size, out=90 - o * 62, feed=90, wrap=self.s["wrap"])
                fp, fd, fr = p["feed"]
                c = np.array(fp) - np.array(fd) * 0.02
                axis = np.array(fd, float)
                merge = np.array((fp[0], self.at(1, 0, h, self.W)[1] + 0.012, z * 0.9))
                for x0 in self.xs:
                    a = np.array(self.at(o, x0, h, self.W + 0.01))
                    k.tube([tuple(a), tuple(a + n * 0.02), tuple((a + n * 0.03) * 0.45 + merge * 0.55), tuple(merge + np.array((0, 0.02, 0)))], 0.0185, self.s["header"], n=12, per=5)
                k.tube([tuple(merge), tuple((merge + c) / 2), tuple(c)], [0.028, 0.027, 0.026], self.s["header"], n=16)
                self.turbos.append((o, p))
                self.after(o, p)
        self.shield(y)
        self.charge_pipes()

    def shield(self, y):
        """The foil heat shield over a hot vee, which comes off with the covers."""
        k = self.k
        with part(k, "engine.intake"):
            rings = []
            w = 0.15 if self.s["angle"] > 100 else 0.085
            for x in np.linspace(self.x0 + 0.02, 0.0 if self.s["angle"] > 100 else self.x1 - 0.06, 5):
                rings.append([(x, y + 0.02 + 0.055 * math.sin(t), w * math.cos(t)) for t in np.linspace(0.12, math.pi - 0.12, 15)] + [(x, y + 0.017 + 0.0545 * math.sin(t), (w - 0.003) * math.cos(t)) for t in np.linspace(math.pi - 0.12, 0.12, 15)])
            k.loft(rings, "goldfoil", angle=30)
            m = len(rings[0]) // 2
            for r in (rings[0], rings[-1]):
                k.tube([(p[0], p[1] - 0.0004, p[2]) for p in r[:m]], 0.0032, "goldfoil", n=8, smooth=False)
            for j in (0, m - 1):
                k.tube([r[j] for r in rings], 0.0032, "goldfoil", n=8, smooth=False)
            for r in (rings[1], rings[3]):
                k.tube([(p[0], p[1] + 0.0004, p[2]) for p in r[:m]], 0.0018, "goldfoil", n=6, smooth=False)
            for r in (rings[0], rings[2], rings[-1]):
                for j in (2, m - 3):
                    p, mid = np.array(r[j]), np.array((r[j][0], y + 0.02, 0.0))
                    d = (p - mid) / np.linalg.norm(p - mid)
                    k.lathe([(0, 0), (0, 0.011), (0.0012, 0.011), (0.0012, 0)], tuple(p + d * 0.0004), tuple(d), "steel", n=18)
                    k.bolt(tuple(p + d * 0.0014), tuple(d), 0.0042, washer=False)

    def turbo_single(self):
        """One large turbocharger over the clutch housing, fed by both banks."""
        k = self.k
        h = self.deck + 0.031
        plen = [self.log_plenum(side) for side in self.sides]
        self.charge = []
        with part(k, "engine.intake"):
            for c in plen:
                self.plenum_body(c, self.x0 + 0.01, self.x1, 0.044)
            y = plen[0][1]
            self.k.pod((self.x1 + 0.012, y, 0), (0.09, 0.1, abs(plen[0][2]) * 2 + 0.09), self.s["plenum"], power=3)
            self.charge.append(self.throttle((self.x1 + 0.05, y, 0), (1, 0, 0), 0.042))
        size = self.s.get("size", 0.046)
        place = (self.x0 - 0.16, self.s.get("lift", 0.21), 0.03)
        self.turbos = []
        with part(k, "engine.hot1"):
            p = turbo(k, place, size, out=20, feed=-90, wrap=self.s["wrap"])
        fp, fd, fr = p["feed"]
        ends = []
        for i, side in enumerate(self.sides):
            with part(k, f"engine.hot{i + 1}"):
                n = np.array(self.way(side, 0, 1))
                mid = np.array(self.at(side, 0, h, self.W + 0.01))
                c = np.array((self.x0 - 0.02, mid[1] - 0.05, mid[2] + side * 0.035))
                end = self.collect(side, c, n, 0.0195, self.s["header"], (-1, 0, 0))
                m = np.array(fp) - np.array(fd) * 0.04
                k.tube([tuple(end), tuple(end + np.array((-0.06, 0.0, -side * 0.02))), tuple(m + np.array((0, -0.03, side * 0.09))), tuple(m)], 0.027, self.s["header"], n=16, per=8)
                if side > 0:
                    k.tube([tuple(m), tuple(np.array(fp))], 0.031, self.s["header"], n=16)
                    flange(k, fp, fd, 0.031)
        with part(k, "engine.hot1"):
            self.turbos.append((1, p))
            self.after(1, p)
            self.wastegate(np.array(fp) - np.array(fd) * 0.05, -1)
            self.charge_pipes()


def _dome(w, h, sharp=0.5, n=9):
    """Half a rounded box, flat at the bottom: airbox and duct sections."""
    p = 2 / max(0.2, sharp)
    pts = []
    for t in np.linspace(0, math.pi, 2 * n + 1):
        c, s = math.cos(t), math.sin(t)
        pts.append((math.copysign(abs(c) ** (2 / p), c) * w, s ** (2 / p) * h))
    return pts


def _bite(poly, r):
    """A left-hand half section with a bearing bore taken out of its flat side."""
    out = []
    for u, v in poly:
        if u > -1e-6 and abs(v) < r * 1.02:
            continue
        out.append((u, v))
    # The straight edge at u = 0 runs from low to high in an anticlockwise loop.
    lows = [i for i, (u, v) in enumerate(out) if u > -1e-6 and v < 0]
    arc = [(-r * math.cos(t), r * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 11)]
    if not lows:
        return out
    i = max(lows, key=lambda j: out[j][1])
    nxt = out[(i + 1) % len(out)]
    return out[: i + 1] + (arc if nxt[1] > out[i][1] else arc[::-1]) + out[i + 1 :]
