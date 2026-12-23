"""Transmission, driveshafts, suspension, cooling, fuel and hybrid assemblies.

Everything here is placed in the car's frame. `c` is a Fit: the packaging the
app uses (axles, engine and gearbox positions) plus the real skin, so nothing
grows out through the bodywork. Corner parts are built on the right and
mirrored by the app.
"""
import math

import numpy as np

from . import shapes2d as sh
from .engine import TAU, belt, braided, clamp, flange, hull, loom, part, pipe, plug, studs
from .surface import catmull


class Fit:
    """Where things go in one car, and how much room there is."""

    def __init__(self, k, body, lay):
        self.k, self.body, self.lay = k, body, lay
        self.L = body.L
        self.gt = lay["category"] == "LMGT3"
        self.front, self.rear = lay["frontX"], lay["rearX"]
        self.wz, self.wr, self.tyre = lay["wheelZ"], lay["wheelR"], lay["tyreW"]
        self.floor = 0.085 if self.gt else 0.06

    def top(self, x, z=0.0):
        return self.body.top(self.L / 2 - x, z)

    def side(self, x, y):
        return self.body.side(self.L / 2 - x, y)

    def ends(self, x, y, z=0.05, way=1, step=0.02):
        """The last x towards an end of the car where the skin still covers y."""
        while abs(x) > 1.2 and (self.top(x, z) or 0) < y:
            x -= way * step
        return x

    def under(self, x, z, y, gap=0.03):
        """y, or as high as the skin allows."""
        t = self.top(x, z)
        return min(y, t - gap) if t else y


def ribbed(k, c, d, r0, r1, long, waves=5, material="rubber", **kw):
    """A constant-velocity joint's boot."""
    prof = [(0, r0 * 0.6), (0, r0)]
    for i in range(waves):
        f = (i + 0.5) / waves
        q = r0 + (r1 - r0) * f
        prof += [(long * (f - 0.25 / waves), q * 1.06), (long * (f + 0.25 / waves), q * 0.8)]
    prof += [(long, r1), (long, r1 * 0.6)]
    k.lathe(prof, tuple(c), tuple(d), material, n=22, angle=30, **kw)


def driveshaft(k, a, b, r=0.0155, joint=0.046):
    """Tripod joints with boots, joined by a bar."""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    k.cyl(tuple(a), tuple(b), r, "steel", n=16)
    for p, w in ((a, d), (b, -d)):
        k.lathe([(-0.005, 0), (-0.005, joint * 0.92), (0.0, joint), (0.045, joint), (0.05, joint * 0.9), (0.05, 0.02)], tuple(p), tuple(w), "steel", n=26)
        ribbed(k, p + w * 0.05, w, joint * 0.92, r * 1.5, 0.075)
        for q, rr in ((0.053, joint * 0.98), (0.122, r * 1.55)):
            k.ring(tuple(p + w * q), tuple(w), rr + 0.0012, rr - 0.004, 0.006, "steel", n=22, bevel=0)


def rod_end(k, p, d, axis, r=0.013, material="steel"):
    """A spherical bearing in its eye, with the bolt through a clevis."""
    p, d, axis = np.array(p, float), np.array(d, float), np.array(axis, float)
    d, axis = d / np.linalg.norm(d), axis / np.linalg.norm(axis)
    k.ring(tuple(p - axis * r * 0.45), tuple(axis), r * 1.35, r * 0.85, r * 0.9, material, n=20, bevel=0.001)
    k.ball(tuple(p), r * 0.92, "chrome", n=12)
    k.cyl(tuple(p - axis * r * 1.9), tuple(p + axis * r * 1.9), r * 0.42, "steel", n=10)
    studs(k, [tuple(p + axis * r * 1.75)], axis, r * 0.75)
    studs(k, [tuple(p - axis * r * 1.75)], -axis, r * 0.75)
    k.cyl(tuple(p + d * r * 1.1), tuple(p + d * r * 3.0), r * 0.62, material, n=12)
    k.cyl(tuple(p + d * r * 2.2), tuple(p + d * r * 2.9), r * 0.95, "steel", n=6)


def link(k, a, b, r=0.011, material="anodised_black", squash=1.0, axis_a=(1, 0, 0), axis_b=None, ends=0.013):
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    k.tube([tuple(a + d * ends * 2), tuple(b - d * ends * 2)], r, material, n=16, squash=squash, smooth=False)
    rod_end(k, a, d, axis_a, ends)
    rod_end(k, b, -d, axis_b or axis_a, ends)


def coilover(k, a, b, spring="red", body="gold", coils=7, r=0.031, can=None, wire=0.0056):
    """Damper with its coil, perches and a remote reservoir."""
    a, b = np.array(a, float), np.array(b, float)
    long = np.linalg.norm(b - a)
    d = (b - a) / long
    at = lambda t: a + d * long * t
    k.cyl(tuple(at(0.05)), tuple(at(0.62)), 0.0225, body, n=22)
    k.cyl(tuple(at(0.6)), tuple(at(0.95)), 0.0075, "chrome", n=14)
    for t in (0.18, 0.2):
        k.ring(tuple(at(t)), tuple(d), r + 0.007, 0.0225, 0.007, "anodised_black" if t < 0.19 else "alloy", n=30)
    k.lathe([(0, 0), (0, 0.016), (0.004, r + 0.007), (0.012, r + 0.007), (0.012, 0)], tuple(at(0.92)), tuple(d), "alloy", n=30)
    for t in (0.0, 1.0):
        w = d if t == 0 else -d
        ref = np.array((0, 0, 1.0)) if abs(d[2]) < 0.8 else np.array((1.0, 0, 0))
        axis = np.cross(w, np.cross(ref, w))
        rod_end(k, at(t), w, axis, 0.0125, "alloy")
    # The coil.
    ref = np.array((0, 0, 1.0)) if abs(d[2]) < 0.8 else np.array((1.0, 0, 0))
    u = np.cross(d, ref)
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    n = coils * 14
    pts = []
    for i in range(n + 1):
        f = i / n
        t = 0.235 + (0.91 - 0.235) * f
        q = TAU * coils * f
        pts.append(tuple(at(t) + (u * math.cos(q) + v * math.sin(q)) * r))
    k.tube(pts, wire, spring, n=7, smooth=False)
    if can is not None:
        can = np.array(can, float)
        k.cyl(tuple(can), tuple(can + np.array((0.12, 0, 0))), 0.0185, body, n=20)
        k.cyl(tuple(can + np.array((0.12, 0, 0))), tuple(can + np.array((0.135, 0, 0))), 0.014, "anodised_black", n=16)
        braided(k, [tuple(at(0.1) + u * 0.022), tuple((at(0.1) + can) / 2 + np.array((0, 0.03, 0))), tuple(can)], 0.0055, "anodised_red")


# --- transmission -------------------------------------------------------------
def gear(k, c, axis, teeth, r, width, material="steel", bore=0.018, **kw):
    """A spur gear with straight flanks, dished between hub and rim."""
    c, axis = np.array(c, float), np.array(axis, float)
    add = r * 2 / teeth
    root = r - add * 1.15
    ref = np.array((0, 1.0, 0)) if abs(axis[1]) < 0.8 else np.array((1.0, 0, 0))
    u = np.cross(axis, ref)
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    out = []
    for i in range(teeth):
        t = TAU * i / teeth
        w = TAU / teeth
        for q, f in ((root, 0.02), (r + add, 0.17), (r + add, 0.37), (root, 0.52)):
            out.append((q, t + w * f))
    at = lambda q, t, h: tuple(c + axis * h + (u * math.cos(t) + v * math.sin(t)) * q)
    rings = [[at(q, t, h) for q, t in out] for h in (-width / 2, width / 2)]
    face = lambda h, s: [[at(q, t, h) for q, t in out], [at(root * 0.9, t, h) for q, t in out], [at(root * 0.86, t, h - s * width * 0.22) for q, t in out], [at(bore * 1.7, t, h - s * width * 0.22) for q, t in out], [at(bore * 1.6, t, h) for q, t in out], [at(bore, t, h) for q, t in out]]
    k.loft(rings, material, caps=False, **{"angle": 25, **kw})
    for h, s in ((-width / 2, -1), (width / 2, 1)):
        prof = [(h, root * 0.99), (h, root * 0.88), (h - s * width * 0.2, root * 0.84), (h - s * width * 0.2, bore * 1.7), (h, bore * 1.6), (h, bore)]
        k.lathe(prof, tuple(c), tuple(axis), material, n=30, **{"angle": 25, **kw})


def case_section(w, y0, y1, r=0.03, flare=1.0):
    """Rounded box in the front plane (z, y); flare widens the bottom."""
    p = sh.rrect(-w, y0, w, y1, min(r, w * 0.6, (y1 - y0) * 0.4), 5)
    mid = (y0 + y1) / 2
    return [(u * (flare if v < mid else 1), v) for u, v in p]


def casing(k, stations, material, ribs=(), cut=False, sub=4):
    """A gearbox case lofted through (x, half width, y0, y1, radius[, flare])."""
    sec = [[(s[0], v, u) for u, v in case_section(*s[1:])] for s in stations]
    if not cut:
        k.loft(sec, material, sub=sub, angle=40)
        for x in ribs:
            w = _between(stations, x)
            k.loft([[(x + d, v, u) for u, v in case_section(w[0] + g, w[1] - g, w[2] + g, w[3], w[4])] for d, g in ((-0.009, 0.001), (-0.0055, 0.0075), (0.0055, 0.0075), (0.009, 0.001))], material, angle=35)
        return
    # The far half as a shell, with the cut edge picked out in red.
    half = lambda grow: [[(x, v, u) for u, v in _open_half(case_section(w - grow, a + grow, b - grow, r, f))] for x, w, a, b, r, f in (_pad(s) for s in _dense(stations, 24))]
    outer, inner = half(0.0), half(0.011)
    k.loft(outer, material, caps=False, closed_ring=False)
    k.loft(inner, material, caps=False, closed_ring=False)
    for i in (0, -1):
        k.loft([[r[i] for r in outer], [r[i] for r in inner]], "cutface", caps=False, closed_ring=False)
    for e in (0, -1):
        k.loft([outer[e], inner[e]], "cutface", caps=False, closed_ring=False)


def _pad(s):
    return tuple(s) + (1.0,) if len(s) == 5 else tuple(s)


def _between(stations, x):
    st = sorted((_pad(s) for s in stations), key=lambda s: s[0])
    xs = [s[0] for s in st]
    return [float(np.interp(x, xs, [s[i] for s in st])) for i in range(1, 6)]


def _dense(stations, n):
    xs = np.linspace(stations[0][0], stations[-1][0], n)
    return [(float(x), *_between(stations, float(x))) for x in xs]


def _open_half(poly, n=22):
    """The part of a closed section with z < 0, resampled from bottom to top."""
    left = [p for p in poly if p[0] <= 1e-9]
    lo, hi = min(v for _, v in poly), max(v for _, v in poly)
    left.sort(key=lambda p: math.atan2(p[1] - (lo + hi) / 2, -p[0] + 1e-9))
    pts = [(0.0, lo)] + left + [(0.0, hi)]
    return [tuple(p) for p in sh.along(pts, n)] if hasattr(sh, "along") else pts


def gearbox(c, spec):
    """Case, clutch housing, differential and controls, and the shafts to the
    wheels. `x_in` is the engine's rear face; the box runs away from it."""
    k, l = c.k, c.lay["layout"]
    x_in, x_out = spec["x_in"], spec["x_out"]
    way = 1 if x_out > x_in else -1
    axle = np.array((spec.get("diff_x", c.rear), spec.get("diff_y", 0.315), 0.0))
    mat = spec.get("case", "magnesium")
    span = abs(x_out - x_in)
    # Heights follow the engine's crank at one end and the axle at the other.
    crank = l["engineY"] if spec.get("on_engine", True) else 0.3
    st = spec.get("stations")
    if not st:
        if c.gt:
            st = [(0.0, 0.17, crank - 0.17, crank + 0.17, 0.12), (0.07, 0.165, crank - 0.165, crank + 0.16, 0.11), (0.13, 0.115, 0.13, 0.42, 0.05), (span * 0.5, 0.11, 0.135, 0.43, 0.04), (span * 0.85, 0.115, 0.14, 0.43, 0.04), (span, 0.09, 0.17, 0.4, 0.04)]
        else:
            top = c.under(x_in, 0.1, crank + 0.33)
            st = [(0.0, 0.17, crank - 0.13, top, 0.06), (0.09, 0.165, crank - 0.12, top - 0.02, 0.06), (span * 0.32, 0.12, 0.09, 0.45, 0.04), (span * 0.6, 0.115, 0.1, 0.45, 0.04), (span * 0.8, 0.105, 0.14, 0.44, 0.035), (span, 0.08, 0.17, 0.4, 0.03)]
    st = [(x_in + way * s[0], *s[1:]) for s in st]
    ribs = [x_in + way * span * f for f in ((0.3, 0.44, 0.58, 0.72, 0.86) if span > 0.5 else (0.36, 0.52, 0.68, 0.84))]
    wide = lambda x: _between(st, x)
    with part(k, "gearbox"):
        casing(k, st, mat, ribs)
        # Flange to the engine.
        w = _pad(st[0])
        fl = case_section(w[1] + 0.01, w[2] - 0.01, w[3] + 0.01, w[4], w[5])
        k.plate(fl, "front", x_in + way * 0.006, 0.012, mat, bevel=0.002)
        from .engine import around

        studs(k, [(x_in + way * 0.012, v, u) for u, v in around(sh.inset(sh.ccw(fl), 0.008), 0.06)], (way, 0, 0), 0.0055)
        k.mark("gearbox", "clutch", (x_in + way * 0.05, crank, st[0][1] + 0.005))
        # Side covers over the gear cassette.
        for side in (1, -1):
            xm = x_in + way * span * 0.46
            q = wide(xm)
            z = side * (q[0] + 0.004)
            half = min(0.13, span * 0.17)
            cov = sh.rounded([(xm - half, q[1] + 0.05), (xm + half, q[1] + 0.05), (xm + half, q[2] - 0.05), (xm + half * 0.4, q[2] - 0.03), (xm - half, q[2] - 0.05)], 0.03)
            k.plate(cov, "side", z, 0.012, mat, bevel=0.003)
            k.mark("gearbox", "cassette", (xm, (q[1] + q[2]) / 2, z + side * 0.008))
            studs(k, [(u, v, z + side * 0.006) for u, v in around(sh.inset(sh.ccw(cov), 0.009), 0.05)], (0, 0, side), 0.0045)
            k.lathe([(0, 0), (0, 0.02), (0.006, 0.02), (0.008, 0.012), (0.012, 0.012), (0.012, 0)], (xm, q[2] - 0.09, z + side * 0.006), (0, 0, side), "anodised_blue", n=18)
            if spec.get("no_diff"):
                continue
            # Differential side plate, bearing housing and output flange.
            q = wide(axle[0])
            z = side * (q[0] - 0.004)
            R = min(0.105, (q[2] - q[1]) / 2 - 0.02)
            k.lathe([(0, 0), (0, R), (0.012, R), (0.018, R * 0.93), (0.022, R * 0.74), (0.045, R * 0.6), (0.05, 0.052), (0.066, 0.05), (0.066, 0)], (axle[0], axle[1], z), (0, 0, side), mat, n=34)
            studs(k, [(axle[0] + (R - 0.009) * math.cos(t), axle[1] + (R - 0.009) * math.sin(t), z + side * 0.012) for t in np.linspace(0, TAU, 11)[:-1]], (0, 0, side), 0.005)
            for t in np.linspace(0, TAU, 7)[:-1]:
                k.box((axle[0] + R * 0.72 * math.cos(t), axle[1] + R * 0.72 * math.sin(t), z + side * 0.024), (R * 0.42, 0.006, 0.03), mat, bevel=0.002, rot=(0, 0, math.degrees(t)))
            a = np.array((axle[0], axle[1], z + side * 0.066))
            b = np.array((c.rear, c.wr, side * (c.wz - 0.1)))
            driveshaft(k, a, b)
            k.mark("gearbox", "final drive", (axle[0], axle[1] + R * 0.6, z + side * 0.03))
            k.mark("gearbox", "output", (a + b) / 2)
        # Shift actuator, barrel sensor, breather and oil lines on top.
        xs = x_in + way * span * 0.5
        q = wide(xs)
        k.mark("gearbox", "shift actuator", (xs, q[2] + 0.05, 0.05))
        k.cyl((xs - 0.075, q[2] + 0.03, 0.045), (xs + 0.05, q[2] + 0.03, 0.045), 0.0215, "anodised_black", n=22)
        k.cyl((xs + 0.05, q[2] + 0.03, 0.045), (xs + 0.09, q[2] + 0.03, 0.045), 0.0085, "chrome", n=14)
        k.box((xs + 0.09, q[2] + 0.022, 0.045), (0.018, 0.05, 0.016), "alloy", bevel=0.004)
        k.box((xs - 0.03, q[2] + 0.055, 0.045), (0.07, 0.022, 0.036), "alloy", bevel=0.004)
        for d in (-0.05, -0.012):
            plug(k, (xs + d, q[2] + 0.066, 0.045), (0, 1, 0), 0.0085, tail=(xs + d - 0.02, q[2] + 0.05, -0.01))
        k.lathe([(0, 0), (0, 0.03), (0.02, 0.03), (0.022, 0.024), (0.04, 0.022), (0.04, 0)], (xs - 0.02, q[2] - 0.006, -0.05), (0, 1, 0), "alloy", n=22)
        plug(k, (xs - 0.02, q[2] + 0.034, -0.05), (0, 1, 0), 0.0095, "plastic", tail=(xs + 0.03, q[2] + 0.03, -0.02))
        loom(k, [(x_in + way * 0.02, wide(x_in)[2] + 0.006, -0.03), (x_in + way * span * 0.25, wide(x_in + way * span * 0.25)[2] + 0.012, -0.03), (xs, q[2] + 0.012, -0.012), (x_in + way * span * 0.8, wide(x_in + way * span * 0.8)[2] + 0.012, -0.02)], 0.0075, 0.05)
        # Oil pump, filter and lines low on the left.
        xf = x_in + way * span * 0.3
        q = wide(xf)
        k.cyl((xf - 0.04, q[1] + 0.07, -q[0] - 0.026), (xf + 0.05, q[1] + 0.07, -q[0] - 0.026), 0.026, "anodised_red", n=22)
        k.cyl((xf + 0.05, q[1] + 0.07, -q[0] - 0.026), (xf + 0.07, q[1] + 0.07, -q[0] - 0.026), 0.018, "alloy", n=18)
        top = min(q[2] + 0.02, 0.5)
        out = 0.03 if spec.get("no_diff") else 0.05  # a box inside the cabin has a tunnel close round it
        braided(k, [(xf - 0.04, q[1] + 0.07, -q[0] - 0.026), (xf - 0.1, q[1] + 0.1, -q[0] - out), (xf - 0.1, top - 0.04, -q[0] - out + 0.01), (xf - 0.04, top, -q[0] + 0.05)], 0.0085, "anodised_blue")
        braided(k, [(xf + 0.07, q[1] + 0.07, -q[0] - 0.026), (xf + 0.12, q[1] + 0.12, -q[0] - out + 0.005), (xf + 0.09, top - 0.03, -q[0] - 0.02), (xf + 0.03, top, -q[0] + 0.06)], 0.0085, "anodised_blue")
        if spec.get("cooler", True) and not spec.get("on_top"):
            x = x_in + way * span * (0.78 if span > 0.5 else 0.72)
            q = wide(x)
            y = c.under(x, 0.12, q[2] + 0.075, 0.06)
            core(k, (x, y, 0), 0.22, 0.05, 0.16, (0, 0, 0), flat=True)
            for z in (0.07, -0.07):
                k.box((x, (y + q[2]) / 2 - 0.01, z), (0.012, max(0.02, y - q[2]), 0.012), "alloy", bevel=0.002)
        if not c.gt:
            _tail(c, spec, st, x_out)
    # Shafts and gears for the opened box, and its halved case.
    fine, k.detail = k.detail, k.detail * 0.6
    with part(k, "gearbox.core"):
        _gears(c, spec, st, x_in, x_out, way, axle)
    with part(k, "gearbox.cut"):
        casing(k, st, mat, cut=True)
    k.detail = fine


def _tail(c, spec, st, x_out):
    """Prototype: the carbon crash structure and wing pylon foot behind the box."""
    k = c.k
    w = _pad(st[-1])
    end = c.ends(-c.L / 2 + 0.1, w[3] + 0.03, way=-1)
    if x_out - end > 0.05:
        k.loft([[(x, v, u) for u, v in sh.rrect(-a, y0, a, y1, 0.02, 4)] for x, a, y0, y1 in ((x_out, w[1] + 0.004, w[2], w[3]), (x_out - 0.02, w[1] + 0.004, w[2], w[3]), (end, w[1] * 0.72, w[2] + 0.05, w[3] - 0.01))], "carbon", sub=2)
    x = min(st[-2][0], st[-1][0]) + 0.02
    for z in (0.045, -0.045):
        k.plate([(x - 0.09, w[3] - 0.01), (x + 0.1, w[3] - 0.01), (x + 0.03, c.under(x, 0.05, w[3] + 0.16)), (x - 0.05, c.under(x - 0.05, 0.05, w[3] + 0.16))], "side", z, 0.01, "carbon")


def _gears(c, spec, st, x_in, x_out, way, axle):
    k = c.k
    n = spec.get("gears", 6)
    span = abs(x_out - x_in)
    mid = [_between(st, x_in + way * span * f) for f in (0.3, 0.7)]
    y0, y1 = max(m[1] for m in mid), min(m[2] for m in mid)
    up, lo = y0 + (y1 - y0) * 0.68, y0 + (y1 - y0) * 0.34
    gap = up - lo
    # Clutch pack in its basket.
    x = x_in + way * 0.03
    cy = c.lay["layout"]["engineY"] if spec.get("on_engine", True) else lo
    k.lathe([(0, 0.03), (0, 0.078), (0.005, 0.082), (0.036, 0.082), (0.04, 0.076), (0.04, 0.03)], (x, cy, 0), (way, 0, 0), "steel", n=34)
    for i in range(4):
        k.ring((x + way * (0.006 + i * 0.0085), cy, 0), (way, 0, 0), 0.0835, 0.03, 0.004, "carbon_disc", n=34, bevel=0)
    for i in range(18):
        t = TAU * i / 18
        k.box((x + way * 0.043, cy + 0.045 * math.sin(t), 0.045 * math.cos(t)), (0.003, 0.004, 0.045), "steel", bevel=0, rot=(-math.degrees(t), 0, 0))
    if spec.get("transverse"):
        # Bevel pair turns the drive across the car; the cluster lies on z.
        z0 = min(m[0] for m in mid) - 0.02
        xc = x_in + way * span * 0.36
        k.cyl((x, cy, 0), (xc - way * 0.03, cy, 0), 0.016, "steel", n=16)
        bevel(k, (xc - way * 0.045, cy, 0), (way, 0, 0), 0.034, 0.02, 17)
        bevel(k, (xc, cy, -0.03), (0, 0, 1), 0.055, 0.022, 29)
        shafts = [np.array((xc, cy, 0.0)), np.array((xc + way * 0.088, cy + 0.035, 0.0))]
        axis = np.array((0, 0, 1.0))
        run = np.linspace(-z0 + 0.012, z0 - 0.012, n)
        gap = float(np.linalg.norm(shafts[1] - shafts[0]))
        long = z0
    else:
        a, b = x_in + way * span * 0.26, axle[0] - way * 0.09
        if (b - a) * way < 0.14:
            a, b = x_in + way * 0.1, x_in + way * span * 0.85
        shafts = [np.array(((a + b) / 2, up, 0.0)), np.array(((a + b) / 2, lo, 0.0))]
        axis = np.array((float(way), 0, 0))
        long = abs(b - a) / 2
        run = np.linspace(-long + 0.02, long - 0.02, n)
        k.cyl((x, cy, 0), (a, lo, 0), 0.015, "steel", n=16)
    for s in shafts:
        k.cyl(tuple(s - axis * (long + 0.015)), tuple(s + axis * (long + 0.015)), 0.0165, "chrome", n=18)
        for e in (-1, 1):
            k.ring(tuple(s + axis * e * (long + 0.004)), tuple(axis), 0.034, 0.0165, 0.013, "alloy", n=24)
    wide = min(0.017, (run[1] - run[0]) * 0.62)
    for i, r in enumerate(run):
        f = 0.32 + 0.33 * i / max(1, n - 1)
        for j, q in ((0, f), (1, 1 - f)):
            t = max(13, int(round(q * 58)))
            gear(k, shafts[j] + axis * r, axis, t, gap * q * 0.985, wide)
        if i % 2 == 0 and i + 1 < n:
            m = shafts[1] + axis * (r + run[i + 1]) / 2
            k.ring(tuple(m - axis * 0.004), tuple(axis), 0.036, 0.017, 0.008, "gold", n=20)
            k.box(tuple(m + np.array((0, 0.044, 0))), (0.008, 0.05, 0.02), "alloy", bevel=0.002)
    if spec.get("no_diff"):
        return
    # Final drive and differential.
    R = 0.092
    ax = np.array((0, 0, 1.0))
    if spec.get("transverse"):
        gear(k, axle + ax * 0.045, ax, 44, R, 0.024)
    else:
        bevel(k, tuple(axle + np.array((-way * 0.088, 0, 0))), (way, 0, 0), 0.028, 0.026, 13)
        bevel(k, tuple(axle + ax * 0.03), (0, 0, 1), R, 0.026, 39)
    k.lathe([(-0.045, 0.02), (-0.045, 0.045), (-0.035, 0.058), (0.035, 0.058), (0.045, 0.045), (0.045, 0.02)], tuple(axle), (0, 0, 1), "alloy", n=26)
    studs(k, [tuple(axle + np.array((0.05 * math.cos(t), 0.05 * math.sin(t), 0.044))) for t in np.linspace(0, TAU, 9)[:-1]], (0, 0, 1), 0.0045)


def bevel(k, p, d, r, w, teeth, material="steel"):
    """A cone gear, its teeth as ridges."""
    k.lathe([(0, 0), (0, r), (w * 0.3, r), (w, r * 0.72), (w, 0)], tuple(p), tuple(d), material, n=teeth, angle=20)
    p, d = np.array(p, float), np.array(d, float)
    ref = np.array((0, 1.0, 0)) if abs(d[1]) < 0.8 else np.array((1.0, 0, 0))
    u = np.cross(d, ref)
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    for i in range(teeth):
        t = TAU * i / teeth
        e = u * math.cos(t) + v * math.sin(t)
        a, b = p + d * w * 0.25 + e * r * 1.0, p + d * w * 1.0 + e * r * 0.72
        k.tube([tuple(a), tuple(b)], [r * 0.055, r * 0.04], material, n=5, smooth=False)


def final_drive(c):
    """A separate axle for cars with the gearbox behind the engine."""
    k = c.k
    x, y = c.rear, 0.31
    with part(k, "gearbox"):
        k.pod((x, y, 0), (0.25, 0.24, 0.24), "cast", power=2.6, n=26)
        k.lathe([(0, 0), (0, 0.055), (0.03, 0.06), (0.09, 0.085), (0.09, 0)], (x + 0.17, y, 0), (-1, 0, 0), "cast", n=28)
        k.lathe([(0, 0), (0, 0.095), (0.008, 0.097), (0.03, 0.09), (0.04, 0.07), (0.04, 0)], (x - 0.09, y, 0), (-1, 0, 0), "alloy", n=32)
        studs(k, [(x - 0.1, y + 0.088 * math.sin(t), 0.088 * math.cos(t)) for t in np.linspace(0, TAU, 11)[:-1]], (-1, 0, 0), 0.005)
        for i in range(6):
            k.box((x, y - 0.115, -0.075 + i * 0.03), (0.17, 0.02, 0.005), "cast", bevel=0)
        for s in (1, -1):
            k.lathe([(0, 0), (0, 0.075), (0.012, 0.075), (0.03, 0.055), (0.06, 0.05), (0.06, 0)], (x, y, s * 0.105), (0, 0, s), "cast", n=28)
            driveshaft(k, (x, y, s * 0.165), (c.rear, c.wr, s * (c.wz - 0.1)))
            k.mark("gearbox", "final drive", (x, y + 0.05, s * 0.12))
            k.mark("gearbox", "output", (x, y, s * 0.36))
            k.box((x + 0.06, y + 0.115, s * 0.09), (0.05, 0.06, 0.05), "alloy", bevel=0.006)


def torque_tube(c, x0, x1, y0, y1):
    """Front engine to rear transaxle: a carbon tube on bearings."""
    k = c.k
    with part(k, "gearbox"):
        k.tube([(x0, y0, 0), (x1, y1, 0)], 0.052, "carbon", n=26, smooth=False)
        for x, y, w in ((x0, y0, 1), (x1, y1, -1)):
            k.lathe([(0, 0.02), (0, 0.1), (0.01, 0.1), (0.016, 0.07), (0.05, 0.056), (0.09, 0.053)], (x, y, 0), (-w, 0, 0), "alloy", n=30)
            studs(k, [(x - w * 0.01, y + 0.088 * math.sin(t), 0.088 * math.cos(t)) for t in np.linspace(0, TAU, 9)[:-1]], (-w, 0, 0), 0.005)


def propshaft(c, x0, x1, y0, y1):
    k = c.k
    with part(k, "gearbox"):
        m = (x0 + x1) / 2
        ym = (y0 + y1) / 2
        k.tube([(x0, y0, 0), (x1, y1, 0)], 0.04, "carbon", n=24, smooth=False)
        for x, y, w in ((x0, y0, -1), (x1, y1, 1)):
            k.lathe([(0, 0), (0, 0.062), (0.014, 0.062), (0.02, 0.045), (0.07, 0.042)], (x, y, 0), (w, 0, 0), "steel", n=26)
            studs(k, [(x + w * 0.0, y + 0.052 * math.sin(t), 0.052 * math.cos(t)) for t in np.linspace(0, TAU, 7)[:-1]], (-w, 0, 0), 0.006)
        k.ring((m - 0.015, ym, 0), (1, 0, 0), 0.075, 0.041, 0.03, "rubber", n=28)
        k.box((m, ym + 0.05, 0), (0.05, 0.03, 0.2), "alloy", bevel=0.005)


# --- suspension -----------------------------------------------------------------
def suspension(c, front, spec):
    """One corner: arms, upright, spring and damper, steering or toe link, and
    this side's half of the shared bar."""
    k = c.k
    x = c.front if front else c.rear
    way = 1 if front else -1
    gt = c.gt
    # The driver's feet reach the axle in some cars: their arms meet the tub further out.
    feet = gt and front and c.lay["cockpit"]["pedals"][0] + 0.2 > x - 0.24
    inz = spec.get("in_front" if front else "in_rear", (0.52 if feet else 0.44 if front else 0.4) if gt else (0.245 if front else 0.15))
    out = c.wz - 0.115
    lo, up = 0.175, (0.5 if gt else 0.485)
    arm = "anodised_black" if not gt else spec.get("arm", "anodised_black")
    flat = 1.0 if gt else 0.45
    r = 0.0135 if gt else 0.016
    name = f"suspension.{'front' if front else 'rear'}"
    with part(k, name):
        ball_lo, ball_up = (x + 0.004, lo, out), (x - way * 0.012, up, out - 0.02)
        for (py, base), ball, wide in (((lo + 0.004, 0.2), ball_lo, r), ((up - 0.02, 0.165), ball_up, r * 0.9)):
            for d in (1, -1):
                link(k, (x + d * base, py, inz), ball, wide, arm, squash=flat, axis_a=(1, 0, 0), axis_b=(0, 1, 0))
            k.box((x, ball[1], out - 0.05), (0.05, 0.022, 0.06), "alloy", bevel=0.006)
            for d in (1, -1):
                k.box((x + d * base, py, inz - 0.018), (0.052, 0.044, 0.022), "alloy", bevel=0.005)
                studs(k, [(x + d * base + e, py + 0.012, inz - 0.007) for e in (-0.018, 0.018)], (0, 0, 1), 0.0042)
        upright(k, x, c.wr, out, lo, up, way)
        if front:
            k.mark("suspension", "wishbone", (x + 0.07, up - 0.01, (inz + out) / 2))
            k.mark("suspension", "upright", (x, c.wr + 0.09, out + 0.012))
        # Steering arm at the front, toe link at the back.
        tx = x + way * (0.125 if front else 0.13)
        link(k, (tx, 0.225 if front else 0.26, inz + (0.0 if not gt else -0.02)), (tx - way * 0.02, 0.235 if front else 0.262, out - 0.008), 0.0095, "steel", axis_a=(0, 1, 0))
        k.box((x + way * 0.065, 0.24, out - 0.004), (0.1, 0.026, 0.02), "alloy", bevel=0.006)
        if front:
            # Rack: this half of it, with its gaiter.
            y = 0.225
            zr = inz - (0.0 if not gt else 0.02)
            k.cyl((tx, y, 0), (tx, y, zr - 0.09), 0.0235, "alloy", n=22)
            ribbed(k, (tx, y, zr - 0.095), (0, 0, 1), 0.024, 0.014, 0.075, 5)
            k.box((tx, y + 0.004, 0.05), (0.06, 0.06, 0.05), "cast", bevel=0.008)
            for q in (0.1, zr - 0.13):
                k.ring((tx, y, q), (0, 0, 1), 0.031, 0.0235, 0.016, "alloy", n=22)
            if gt:
                k.cyl((tx - 0.055, y + 0.02, 0.03), (tx - 0.055, y + 0.02, 0.15), 0.031, "anodised_black", n=22)
        kind = spec.get("kind") or ("coilover" if gt else "pushrod")
        if kind == "coilover":
            _coilover_corner(c, x, way, inz, out, lo, up, spec, front)
        else:
            _pushrod_corner(c, x, way, inz, out, lo, up, spec, front)
        # Brake cooling: a carbon drum behind the disc and its hose.
        k.lathe([(0, 0.062), (0, 0.15), (0.006, 0.165), (0.03, 0.17), (0.03, 0.166), (0.008, 0.16), (0.004, 0.148), (0.004, 0.062)], (x, c.wr, out + 0.028), (0, 0, 1), "carbon", n=40)
        ha = np.array((x + way * 0.1, c.wr + 0.01, out + 0.02))
        far = x + 0.42 if front else x + 0.36
        k.hose([tuple(ha), tuple(ha + np.array((0.06, 0.0, -0.06))), (x + 0.24, 0.3, (inz + out) / 2 + 0.05), (far, 0.27, (inz + out) / 2 + 0.03)], 0.04, "rubber", ribs=0.017, clamps="steel", n=16)
        braided(k, [(x - way * 0.09, c.wr + 0.13, out + 0.01), (x - way * 0.12, 0.47, out - 0.12), (x - way * 0.15, up + 0.01, inz + 0.04), (x - way * 0.17, up + 0.015, inz - 0.03)], 0.0045, "anodised_red")


def upright(k, x, y, z, lo, up, way):
    """A billet upright: webbed plate, bearing barrel, hub and drive pegs."""
    outline = [(x - 0.045, lo - 0.012), (x + 0.045, lo - 0.012), (x + 0.082, y - 0.05), (x + 0.082, y + 0.05), (x + 0.03, up + 0.014), (x - 0.04, up + 0.014), (x - 0.082, y + 0.05), (x - 0.082, y - 0.05)]
    k.plate(sh.rounded(outline, 0.02), "side", z + 0.002, 0.034, "alloy", bevel=0.004)
    for py in ((lo + y - 0.06) / 2 + 0.004, (up + y + 0.06) / 2 - 0.002):
        for d in (-1, 1):
            k.plate(sh.rounded([(x + d * 0.007, py - 0.026), (x + d * 0.04, py - 0.022), (x + d * 0.036, py + 0.026), (x + d * 0.007, py + 0.03)], 0.006), "side", z - 0.0155, 0.003, "dark", bevel=0)
    k.lathe([(-0.034, 0.03), (-0.034, 0.058), (-0.03, 0.062), (0.03, 0.062), (0.034, 0.056), (0.05, 0.05), (0.05, 0.024)], (x, y, z), (0, 0, 1), "alloy", n=34)
    k.cyl((x, y, z + 0.04), (x, y, z + 0.075), 0.044, "steel", n=30)
    for t in np.linspace(0, TAU, 7)[:-1]:
        k.cyl((x + 0.033 * math.cos(t), y + 0.033 * math.sin(t), z + 0.07), (x + 0.033 * math.cos(t), y + 0.033 * math.sin(t), z + 0.088), 0.0055, "steel", n=10)
    plug(k, (x + 0.05, y + 0.062, z - 0.012), (0, 0.4, -1), 0.008, tail=(x + 0.05, y + 0.1, z - 0.08))


def _coilover_corner(c, x, way, inz, out, lo, up, spec, front):
    k = c.k
    top = c.under(x - way * 0.02, inz + 0.1, 0.74, 0.05)
    a = (x + 0.03, lo + 0.035, out - 0.15)
    b = (x + 0.03, top, inz + 0.085)
    coilover(k, a, b, spec.get("spring", "red"), spec.get("damper", "gold"), can=(x - 0.18, up + 0.09, inz - 0.02), r=0.034)
    k.box((x + 0.03, lo + 0.012, out - 0.15), (0.07, 0.026, 0.05), "alloy", bevel=0.005)
    k.box((b[0], top + 0.012, b[2]), (0.11, 0.02, 0.09), "alloy", bevel=0.006)
    studs(k, [(b[0] + e, top + 0.022, b[2] + f) for e in (-0.042, 0.042) for f in (-0.03, 0.03)], (0, 1, 0), 0.005)
    # Anti-roll bar with a blade and drop link.
    # Behind the front axle, unless that is where the driver's feet are.
    turn = way if not front or c.lay["cockpit"]["pedals"][0] + 0.2 <= x - 0.24 else -way
    bx = x - turn * 0.24
    y = 0.3
    if front:
        k.mark("suspension", "pushrod", a)
        k.mark("suspension", "torsion", (np.array(a) + np.array(b)) / 2)
        k.mark("suspension", "anti-roll", (bx, y, 0.2))
    k.cyl((bx, y, 0), (bx, y, inz + 0.02), 0.0125, "steel", n=16)
    k.ring((bx, y, inz - 0.05), (0, 0, 1), 0.024, 0.0125, 0.022, "alloy", n=20)
    e = (bx + turn * 0.13, y - 0.02, inz + 0.05)
    k.tube([(bx, y, inz + 0.02), (bx + turn * 0.03, y, inz + 0.045), e], [0.0115, 0.011, 0.009], "steel", n=12, squash=0.5)
    link(k, e, (e[0] + turn * 0.02, lo + 0.03, inz + 0.1), 0.006, "steel", ends=0.009)


def _pushrod_corner(c, x, way, inz, out, lo, up, spec, front):
    """Rod to a rocker on the tub or gearbox, working a damper, a torsion bar or
    coil, and the third element across the car."""
    k = c.k
    y = c.under(x, inz * 0.8, spec.get("rocker_y", 0.56 if front else 0.52), 0.065)
    pivot = np.array((x - way * 0.03, y, inz - 0.05))
    eye = pivot + np.array((0, 0.0, 0.062))
    if spec.get("pull") and front:
        foot, eye = (x, up - 0.03, out - 0.04), pivot + np.array((0, -0.05, 0.05))
        link(k, tuple(foot), tuple(eye), 0.0105, "titanium", axis_a=(1, 0, 0))
    else:
        link(k, (x, lo + 0.035, out - 0.055), tuple(eye), 0.0125, "anodised_black", squash=0.6)
    if front:
        k.mark("suspension", "pushrod", (np.array((x, lo + 0.035, out - 0.055)) + eye) / 2)
        k.mark("suspension", "torsion", pivot - np.array((way * 0.15, 0, 0)))
        k.mark("suspension", "anti-roll", (x + way * 0.075, y - 0.03, 0.06))
    # Rocker: two plates about a bearing on a torsion bar's axis.
    arm = pivot + np.array((0, 0.055, -0.012))
    for e in (-0.012, 0.012):
        k.plate(hull([(pivot[2], pivot[1], 0.024), (eye[2], eye[1], 0.013), (arm[2], arm[1], 0.013)], 18), "front", float(pivot[0]) + e, 0.006, "titanium", bevel=0.001)
    k.cyl(tuple(pivot - np.array((0.026, 0, 0))), tuple(pivot + np.array((0.026, 0, 0))), 0.0165, "alloy", n=18)
    if spec.get("torsion", True):
        end = 0.24
        if front and not c.gt:
            end = min(end, max(0.08, pivot[0] - c.lay["cockpit"]["dash"][0] - 0.1))
        k.cyl(tuple(pivot), tuple(pivot - np.array((way * end, 0, 0))), 0.0115, "steel", n=16)
        k.lathe([(0, 0), (0, 0.022), (0.03, 0.022), (0.034, 0.016), (0.04, 0)], tuple(pivot - np.array((way * (end - 0.01), 0, 0))), (-way, 0, 0), "alloy", n=18)
        k.cyl(tuple(arm), (arm[0], arm[1] - 0.012, 0.055), 0.0165, spec.get("damper", "gold"), n=18)
        k.cyl((arm[0], arm[1] - 0.012, 0.055), (arm[0], arm[1] - 0.014, 0.0), 0.0065, "chrome", n=12)
        rod_end(k, arm, (0, 0, -1), (1, 0, 0), 0.011)
    else:
        coilover(k, tuple(arm), (x - way * 0.24, y - 0.01, 0.075), spec.get("spring", "yellow"), spec.get("damper", "gold"), r=0.026, coils=8, wire=0.0046)
    # Side damper lying back along the tub or box, or forward along the nose
    # where the driver sits so far ahead that it would reach into the cockpit.
    tight = front and not c.gt and pivot[0] - 0.44 < c.lay["cockpit"]["dash"][0] + 0.06
    if tight:
        b = pivot + np.array((0.24, -0.012, -0.03))
        b[1] = c.under(b[0], b[2], b[1], 0.05)
        k.cyl(tuple(b), tuple(b + (arm + np.array((0.05, -0.02, 0)) - b) * 0.62), 0.0185, spec.get("damper", "gold"), n=20)
        k.cyl(tuple(b), tuple(arm + np.array((0, -0.03, 0.0))), 0.0062, "chrome", n=12)
        rod_end(k, b, arm - b, (0, 0, 1), 0.011)
    else:
        b = pivot + np.array((-way * 0.24, -0.012, 0.012 if not front else -0.03))
        k.cyl(tuple(b), tuple(b + (arm + np.array((-way * 0.05, -0.02, 0)) - b) * 0.62), 0.0185, spec.get("damper", "gold"), n=20)
        k.cyl(tuple(b), tuple(arm + np.array((0, -0.03, 0.0))), 0.0062, "chrome", n=12)
        rod_end(k, b, arm - b, (0, 0, 1), 0.011)
        braided(k, [tuple(b + np.array((0, 0.018, 0))), tuple(b + np.array((-way * 0.03, 0.05, -0.02))), tuple(b + np.array((-way * 0.1, 0.03, -0.05)))], 0.005, "anodised_red")
        k.cyl(tuple(b + np.array((-way * 0.1, 0.03, -0.05))), tuple(b + np.array((-way * 0.2, 0.03, -0.05))), 0.0165, spec.get("damper", "gold"), n=18)
    # Anti-roll bar: tee and blades.
    bx = x + way * 0.075
    k.cyl((bx, y - 0.03, 0), (bx, y - 0.03, max(0.05, inz - 0.07)), 0.0105, "titanium", n=16)
    link(k, (bx, y - 0.03, max(0.05, inz - 0.07)), tuple(pivot + np.array((0.012 * way, 0.03, 0.0))), 0.0052, "steel", ends=0.008)


# --- cooling ---------------------------------------------------------------------
def core(k, p, w, h, d, rot, flat=False, rows=None, tank="alloy"):
    """A radiator: finned matrix between side tanks. Width runs along z, or for a
    flat cooler the matrix lies level (w across, d fore and aft, h thick)."""
    if flat:
        k.box(p, (d, h * 0.86, w), "fins", bevel=0.001, rot=rot)
        for z in (-1, 1):
            k.box((p[0], p[1], p[2] + z * (w / 2 + 0.01)), (d + 0.01, h, 0.024), tank, bevel=0.005, rot=rot)
        k.fitting((p[0] + d * 0.3, p[1], p[2] - w / 2 - 0.02), np.array((0, 0, -1.0)), 0.0085, "anodised_blue")
        k.fitting((p[0] - d * 0.3, p[1], p[2] - w / 2 - 0.02), np.array((0, 0, -1.0)), 0.0085, "anodised_blue")
        return
    with k.at(*p, rx=rot[0], ry=rot[1], rz=rot[2]):
        k.box((0, 0, 0), (d * 0.86, h, w), "fins", bevel=0.001)
        n = rows or max(8, int(h / 0.0125))
        for i in range(n + 1):
            y = -h / 2 + h * i / n
            k.box((0, y, 0), (d * 0.9, 0.0022, w), "alloy", bevel=0)
        for z in (-1, 1):
            k.pod((0, 0, z * (w / 2 + 0.018)), (d * 1.12, h * 1.02, 0.05), tank, power=5, n=20)
        for y in (-1, 1):
            k.box((0, y * (h / 2 + 0.003), 0), (d * 1.05, 0.006, w + 0.03), tank, bevel=0.001)


def fan(k, p, r, rot):
    with k.at(*p, rx=rot[0], ry=rot[1], rz=rot[2]):
        k.lathe([(-0.018, r * 1.02), (-0.018, r * 1.08), (0.018, r * 1.05), (0.018, r * 1.0)], (0, 0, 0), (1, 0, 0), "plastic", n=40)
        k.lathe([(-0.02, 0), (-0.02, r * 0.3), (0.012, r * 0.32), (0.016, r * 0.28), (0.016, 0)], (0, 0, 0), (1, 0, 0), "plastic", n=26)
        for i in range(9):
            t = TAU * i / 9
            q = lambda a, w, x: (x, a * math.sin(t + w), a * math.cos(t + w))
            k.loft([[q(r * 0.3, -0.16, -0.008), q(r * 0.3, 0.16, 0.008), q(r * 0.3, 0.17, 0.0095), q(r * 0.3, -0.15, -0.0065)], [q(r * 0.95, 0.12, -0.01), q(r * 0.95, 0.42, 0.006), q(r * 0.95, 0.43, 0.0075), q(r * 0.95, 0.13, -0.0085)]], "plastic", angle=30)
        for t in (0.4, 2.5, 4.6):
            k.tube([(-0.019, r * 0.25 * math.sin(t), r * 0.25 * math.cos(t)), (-0.017, r * 1.03 * math.sin(t), r * 1.03 * math.cos(t))], 0.0045, "plastic", n=6, smooth=False)


def cooling_gt(c, spec, engine_port):
    """The radiator behind the grille with its duct, fans and pipes to the engine."""
    k = c.k
    x = spec.get("rad_x", c.L / 2 - 0.4)
    y, w, h = spec.get("rad_y", 0.33), spec.get("rad_w", 0.84), spec.get("rad_h", 0.36)
    w = min(w, 2 * min(c.side(x, 0.35) or 0.6, (c.side(c.L / 2 - 0.12, 0.3) or 0.5) + 0.03) - 0.2)
    lean = spec.get("lean", 28)
    k.mark("cooling", "radiator", (x, y + h * 0.3, w * 0.2))
    k.mark("cooling", "inlet duct", (c.L / 2 - 0.2, 0.37, 0.25))
    with part(k, "cooling"):
        core(k, (x, y, 0), w, h, 0.055, (0, 0, lean))
        t = math.radians(lean)
        up, back = np.array((-math.sin(t), math.cos(t), 0)), np.array((-math.cos(t), -math.sin(t), 0))
        at = lambda u, z, d=0.0: tuple(np.array((x, y, z)) + up * u + back * d)
        # Carbon duct from the grille to the matrix.
        half = w / 2 + 0.045
        mouth = c.L / 2 - 0.12
        lip = min(0.36, c.top(mouth, half - 0.03) - 0.03) if c.top(mouth, half - 0.03) else 0.3
        for s in (1, -1):
            a, b = at(-h / 2 - 0.012, s * half), at(h / 2 + 0.012, s * half)
            k.loft([[a, b, (b[0], b[1], s * (half - 0.006)), (a[0], a[1], s * (half - 0.006))], [(mouth, 0.12, s * (half - 0.03)), (mouth, lip, s * (half - 0.03)), (mouth, lip, s * (half - 0.036)), (mouth, 0.12, s * (half - 0.036))]], "carbon")
        for e, my in ((1, lip), (-1, 0.12)):
            a = at(e * (h / 2 + 0.012), 0)
            k.loft([[(a[0], a[1], half), (a[0], a[1], -half), (a[0], a[1] - 0.005, -half), (a[0], a[1] - 0.005, half)], [(mouth, my, half - 0.03), (mouth, my, -half + 0.03), (mouth, my - 0.005, -half + 0.03), (mouth, my - 0.005, half - 0.03)]], "carbon")
        for z in (-w * 0.25, w * 0.25):
            fan(k, at(0.0, z, 0.062), min(h * 0.45, w * 0.23), (0, 0, lean))
        # Hoses: hot across the top, cold low down.
        sl = spec.get("hose", "silicone_blue")
        far = np.array(engine_port, float)
        behind = far[0] < 0.2
        nosed = c.lay["architecture"]["fuelLocation"] == "front"
        wall = c.lay["cockpit"]["pedals"][0] + 0.2
        for i, (z, e) in enumerate(((0.5, 1), (-0.5, -1))):
            a = np.array(at(e * h * 0.36, z * (w + 0.07)))
            q = 1 if z > 0 else -1
            pts = [a, a + np.array((-0.06, 0.0, q * 0.02))]
            if behind:
                # Down past the front bulkhead and through the centre tunnel.
                rear = c.lay["layout"]["fuelX"] - 0.2 if not nosed else c.lay["cabin"]["roof"] - 0.55
                b = far + np.array((0, -0.05 * i, 0))
                if nosed:
                    pts += [(c.front - 0.05, 0.2, q * 0.34), (wall + 0.17, 0.17, q * 0.3)]
                else:
                    pts += [(max(c.front + 0.02, wall + 0.2), 0.2, q * 0.28)]
                pts += [(wall + 0.05, 0.167, q * 0.1)]
                pts += [(wall - 0.1, 0.165, q * 0.075), (rear + 0.2, 0.165, q * 0.075)]
                if nosed:
                    pts += [(rear - 0.12, 0.17, q * 0.2), (c.rear + 0.05, 0.16, q * 0.23), b + np.array((-0.1, -0.02, q * 0.03)) if i else b + np.array((0.06, 0.02, q * 0.05))]
                else:
                    pts += [(rear - 0.02, 0.15, q * 0.09), b + np.array((0.08, 0.0, 0.0))]
                pts += [b]
                pts = pts if i == 0 or not nosed else pts[:-2] + [b + np.array((0.06, -0.02, -0.04)), b]
            else:
                b = far + np.array((0, -0.04 * i, -0.03 * i))
                pts += [a * 0.4 + b * 0.6 + np.array((0, 0.03, q * 0.03)), b]
            pipe(k, [tuple(p) for p in pts], 0.021, "alloy" if behind else sl, sleeve=sl, n=14)
        # Header tank.
        tx = spec.get("tank", None)
        if tx:
            header_tank(k, tx)


def header_tank(k, p):
    x, y, z = p
    k.cyl((x, y - 0.09, z), (x, y + 0.09, z), 0.055, "alloy", n=30, bevel=0.012)
    k.cyl((x, y + 0.09, z), (x, y + 0.11, z), 0.026, "alloy", n=24)
    k.cyl((x, y + 0.11, z), (x, y + 0.124, z), 0.031, "anodised_red", n=20)
    k.box((x - 0.05, y, z), (0.02, 0.12, 0.03), "alloy", bevel=0.003)
    k.tube([(x, y - 0.088, z), (x, y - 0.15, z), (x + 0.05, y - 0.2, z * 0.9)], 0.013, "silicone_blue", n=12)


def _pod(c, spec):
    """Where the sidepod's cores stand: centre, size and yaw."""
    x = spec.get("rad_x", c.lay["cabin"]["to"] + 0.18)
    y, h, w = spec.get("rad_y", 0.31), spec.get("rad_h", 0.34), spec.get("rad_w", 0.44)
    z = min(spec.get("rad_z", 0.66), (c.side(x, y) or 0.9) - 0.2)
    return x, y, z, h, w, spec.get("yaw", 38)


def pod_port(c, spec):
    """Where the charge air pipe meets the cooler in the sidepod."""
    x, y, z, h, w, lean = _pod(c, spec)
    t = math.radians(lean)
    return (x - math.sin(t) * w / 2 - math.cos(t) * 0.1, y + h * 0.2, z - math.cos(t) * w / 2 + math.sin(t) * 0.06)


def cooling_proto(c, spec, engine_port):
    """The right-hand sidepod: radiator, charge or oil cooler, carbon ducts."""
    k = c.k
    x, y, z, h, w, lean = _pod(c, spec)
    k.mark("cooling", "radiator", (x, y + h * 0.4, z))
    k.mark("cooling", "inlet duct", (x + 0.35, 0.4, z))
    with part(k, "cooling"):
        core(k, (x, y, z), w, h, 0.06, (0, lean, 0))
        t = math.radians(lean)
        # Width runs along z turned by the yaw about y.
        run = np.array((math.sin(t), 0, math.cos(t)))
        nose = np.array((math.cos(t), 0, -math.sin(t)))
        at = lambda u, v, d=0.0: np.array((x, y, z)) + run * u + np.array((0, v, 0)) + nose * d
        inlet = x + 0.62
        zi0, zi1 = 0.42, min(0.8, (c.side(inlet, 0.3) or 0.85) - 0.05)
        ring = lambda a, b, y0, y1: [(*a[:1], y0, a[2]), (*b[:1], y0, b[2]), (*b[:1], y1, b[2]), (*a[:1], y1, a[2])]
        a, b = at(-w / 2 - 0.03, 0, 0.035), at(w / 2 + 0.03, 0, 0.035)
        # Duct: open tray and walls from the mouth to the matrix.
        mouth = ((inlet, 0, zi0), (inlet, 0, zi1))
        for y0, y1, m0 in ((y - h / 2 - 0.012, y - h / 2 - 0.007, 0.1), (y + h / 2 + 0.007, y + h / 2 + 0.012, 0.38)):
            k.loft([ring(a, b, y0, y1), ring(*[np.array(q) for q in mouth], m0, m0 + 0.005)], "carbon")
        for q, m in ((a, mouth[0]), (b, mouth[1])):
            k.loft([[(q[0], y - h / 2, q[2]), (q[0], y + h / 2, q[2]), (q[0], y + h / 2, q[2] - 0.005), (q[0], y - h / 2, q[2] - 0.005)], [(m[0], 0.1, m[2]), (m[0], 0.38, m[2]), (m[0], 0.38, m[2] - 0.005), (m[0], 0.1, m[2] - 0.005)]], "carbon")
        if spec.get("second", True):
            # A second, thinner core in tandem for charge air or oil.
            p = at(0, 0, -0.075)
            core(k, tuple(p), w * 0.92, h * 0.86, 0.05, (0, lean, 0), tank="alloy")
        far = np.array(engine_port, float)
        sl = spec.get("hose", "silicone_black")
        a = at(-w / 2 - 0.02, h * 0.34, -0.02)
        pipe(k, [tuple(a), tuple(a + np.array((-0.05, 0.01, -0.05))), tuple(far + np.array((0.04, 0.12, 0.07))), tuple(far + np.array((-0.02, 0.1, 0.0)))], 0.02, "alloy", sleeve=sl, n=14)
        a = at(-w / 2 - 0.02, -h * 0.36, -0.02)
        pipe(k, [tuple(a), tuple(a + np.array((-0.05, 0.0, -0.05))), tuple(far + np.array((0.05, -0.02, 0.06))), tuple(far)], 0.02, "alloy", sleeve=sl, n=14)
        if spec.get("header", True):
            tx = c.lay["cabin"]["to"] - 0.2
            header_tank(k, (tx, c.under(tx, 0.4, 0.5, 0.16), 0.4))


# --- fuel ---------------------------------------------------------------------------
def fuel(c, spec):
    """The bladder in its composite box, collector, pumps and filler."""
    k, l = c.k, c.lay
    front = l["architecture"]["fuelLocation"] == "front"
    x = l["layout"]["fuelX"]
    if front:
        y0, y1, w, d = 0.14, 0.44, 0.27, 0.42
    elif l["engine"]["position"] == "front-mid":
        y0, y1, w, d = 0.45, 0.72, 0.4, 0.34
    elif c.gt:
        y0, y1, w, d = 0.15, 0.6, 0.38, 0.32
    else:
        y0, y1, w, d = 0.11, min(0.64, c.top(x, 0.2) - 0.2), 0.3, 0.215
    k.mark("fuel", "fuel cell", (x, y0 + (y1 - y0) * 0.6, w))
    k.mark("fuel", "collector", (x, y0 + 0.07, w - 0.06))
    k.mark("fuel", "refuelling", (x, y1 + 0.03, 0.05))
    with part(k, "fuel"):
        mid = (y0 + y1) / 2
        k.box((x, mid, 0), (d, y1 - y0, w * 2), spec.get("cell", "kevlar"), bevel=0.028, segments=4)
        for z in (-w * 0.55, 0, w * 0.55):
            k.loft([[(u, v, z + q) for u, v in sh.rounded([(x - d / 2 - 0.002, y0 - 0.002), (x + d / 2 + 0.002, y0 - 0.002), (x + d / 2 + 0.002, y1 + 0.002), (x - d / 2 - 0.002, y1 + 0.002)], 0.03)] for q in (-0.017, 0.017)], "fabric", caps=False)
        # Top plate with pumps, level sender and lines.
        k.plate(sh.rrect(x - 0.1, -0.13, x + 0.1, 0.13, 0.03), "top", y1 + 0.004, 0.009, "alloy", bevel=0.002)
        from .engine import around

        studs(k, [(u, y1 + 0.008, v) for u, v in around(sh.rrect(x - 0.09, -0.12, x + 0.09, 0.12, 0.025), 0.036)], (0, 1, 0), 0.004)
        for u, v, m in ((-0.045, -0.06, "anodised_blue"), (0.045, -0.06, "anodised_blue"), (0.0, 0.05, "anodised_red")):
            k.cyl((x + u, y1 + 0.008, v), (x + u, y1 + 0.03, v), 0.02, "alloy", n=20)
            k.fitting((x + u, y1 + 0.03, v), np.array((0, 1.0, 0)), 0.0085, m)
        plug(k, (x + 0.05, y1 + 0.008, 0.06), (0, 1, 0), 0.011, tail=(x - 0.03, y1 + 0.05, 0.0))
        end = 1 if front else -1  # the lines leave on the side away from the cabin
        braided(k, [(x - 0.045, y1 + 0.05, -0.06), (x + end * 0.06, y1 + 0.085, -0.08), (x + end * (d / 2 + 0.02), y1 + 0.05, -0.12), (x + end * (d / 2 + 0.05), y1 - 0.12, -0.14)], 0.0085, None)
        braided(k, [(x + 0.045, y1 + 0.05, -0.06), (x + end * -0.02, y1 + 0.1, -0.1), (x + end * (d / 2 + 0.02), y1 + 0.06, -0.15), (x + end * (d / 2 + 0.05), y1 - 0.12, -0.17)], 0.0085, None)
        # Filler: a hose from the dry-break coupling in the flank or roof.
        f = spec.get("filler")
        if f:
            fx, fy, fz = f
            out = np.array((0, 0.35, math.copysign(1, fz)))
            out /= np.linalg.norm(out)
            for q in (0.0, -0.095):
                p = np.array((fx + q, fy, fz))
                k.lathe([(-0.055, 0.03), (-0.055, 0.037), (-0.01, 0.04), (0.0, 0.043), (0.004, 0.038), (-0.004, 0.034), (-0.02, 0.0)], tuple(p), tuple(out), "anodised_black" if q else "alloy", n=28)
                s = math.copysign(1, fz)
                k.hose([tuple(p - out * 0.05), tuple(p - out * 0.12 + np.array((0, -0.02, 0))), (x + q * 0.4 + 0.02, y1 + 0.1, s * w * 0.62), (x + q * 0.4 + 0.02, y1 + 0.004, s * w * 0.55)], 0.031, "rubber", clamps="steel", n=16)
                k.ring((x + q * 0.4 + 0.02, y1, s * w * 0.55), (0, 1, 0), 0.052, 0.032, 0.01, "alloy", n=26)


# --- hybrid ---------------------------------------------------------------------------
def hybrid(c, spec):
    k, l = c.k, c.lay
    lay = l["layout"]
    lmh = l["hybrid"] == "LMH front axle"
    with part(k, "hybrid"):
        # The battery lies beside the driver, on the empty side of the tub.
        cab = l["cockpit"]
        side = -1 if cab["z"] > 0 else 1
        bx = cab["seatX"] - 0.08
        bz = side * 0.268
        top = 0.3
        # Battery: a finned composite case with service plug and cooling ports.
        w = spec.get("battery_w", 0.105)
        k.box((bx, 0.2, bz), (0.42, 0.2, w * 2), "carbon", bevel=0.014)
        k.box((bx, top + 0.004, bz), (0.4, 0.012, w * 2 - 0.03), "alloy", bevel=0.004)
        for i in range(9):
            k.box((bx - 0.16 + i * 0.04, top + 0.014, bz), (0.004, 0.014, w * 1.5), "alloy", bevel=0)
        k.box((bx + 0.02, 0.2, bz - side * (w + 0.001)), (0.09, 0.06, 0.002), "yellow", bevel=0)
        k.box((bx + 0.17, top + 0.03, bz), (0.05, 0.05, 0.07), "orange", bevel=0.008)
        for z in (-0.05, 0.05):
            k.fitting((bx - 0.21, 0.2, bz + z), np.array((-1.0, 0, 0)), 0.0095, "anodised_blue")
        if lmh:
            mx, my = c.front, spec.get("mgu_y", 0.3)
            # Motor across the car, reduction case and shafts to the front hubs.
            k.lathe([(-0.12, 0), (-0.12, 0.085), (-0.11, 0.096), (-0.1, 0.099), (0.1, 0.099), (0.11, 0.094), (0.12, 0.08), (0.12, 0)], (mx + 0.05, my + 0.02, 0), (0, 0, 1), "alloy", n=44)
            for i in range(22):
                t = TAU * i / 22
                k.box((mx + 0.05 + 0.101 * math.cos(t), my + 0.02 + 0.101 * math.sin(t), 0), (0.008, 0.004, 0.18), "alloy", bevel=0, rot=(0, 0, math.degrees(t)))
            case = hull([(mx + 0.05, my + 0.02, 0.075), (mx, my, 0.07), (mx - 0.05, my - 0.015, 0.05)], 26)
            k.plate(case, "side", -0.135, 0.05, "magnesium", bevel=0.008)
            studs(k, [(u, v, -0.16) for u, v in sh.along(case, 12)], (0, 0, -1), 0.005)
            for s in (1, -1):
                driveshaft(k, (mx, my, s * (0.165 if s < 0 else 0.125)), (c.front, c.wr, s * (c.wz - 0.1)), 0.0125, 0.037)
            term = np.array((mx - 0.03, my + 0.125, 0.04))
            inv = np.array((mx + 0.235, 0.27, 0.0))
            size = (0.11, 0.1, 0.24)
        else:
            mx = spec["mgu_x"]
            my = spec.get("mgu_y", lay["engineY"] + 0.15)
            mz = -0.02
            k.lathe([(-0.062, 0), (-0.062, 0.095), (-0.052, 0.104), (0.052, 0.104), (0.062, 0.095), (0.062, 0)], (mx, my, mz), (1, 0, 0), "alloy", n=44)
            for i in range(24):
                t = TAU * i / 24
                k.box((mx, my + 0.106 * math.sin(t), mz + 0.106 * math.cos(t)), (0.1, 0.004, 0.007), "alloy", bevel=0, rot=(-math.degrees(t) + 90, 0, 0))
            term = np.array((mx + 0.02, my + 0.12, 0.05))
            inv = np.array((bx - 0.06, top + 0.075, bz))
            size = (0.24, 0.09, 0.19)
        k.box(tuple(term), (0.07, 0.05, 0.1), "alloy", bevel=0.007)
        k.mark("hybrid", "battery", (bx, top + 0.01, bz))
        k.mark("hybrid", "motor-generator", (mx + (0.05 if lmh else 0.0), my + 0.1, 0.03))
        k.mark("hybrid", "inverter", inv + np.array((0, size[1] / 2, 0)))
        k.mark("hybrid", "high-voltage", ((term + inv) / 2 if lmh else np.array((bx + 0.17, top + 0.055, bz))))
        k.mark("hybrid", "control unit", (bx - 0.08, top + 0.05, bz) if lmh else inv + np.array((0.07, size[1] / 2 + 0.01, 0.04)))
        # Inverter with its cold plate and three phase leads.
        k.box(tuple(inv), size, "alloy", bevel=0.01)
        for i in range(8):
            f = (i - 3.5) / 8
            at, fin = ((0, 0, f * size[2]), (size[0] * 0.8, 0.012, 0.004)) if lmh else ((f * size[0], 0, 0), (0.004, 0.012, size[2] * 0.85))
            k.box((inv[0] + at[0], inv[1] + size[1] / 2 + 0.004, inv[2] + at[2]), fin, "alloy", bevel=0)
        for j in (-1, 0, 1):
            if lmh:
                a, b = term + np.array((0.03, 0.012, j * 0.028)), inv + np.array((-size[0] / 2, 0.02, j * 0.03))
                pts = [a, a + np.array((0.05, 0.0, 0)), b + np.array((-0.03, 0.02, 0)), b]
            else:
                # Out through the bulkheads and low along the engine's flank.
                a, b = term + np.array((0.03, 0.012, j * 0.028)), inv + np.array((-size[0] / 2, 0.0, j * 0.03))
                end = l["cabin"]["to"]
                z = side * 0.345
                pts = [a, a + np.array((0.05, 0.0, side * 0.05)), (a[0] + 0.14, 0.17 + j * 0.022, side * 0.235), (end - 0.2, 0.15 + j * 0.022, side * 0.25), (end - 0.02, 0.2 + j * 0.022, z), (b[0] - 0.12, 0.3 + j * 0.022, z), b + np.array((-0.05, 0, 0)), b]
            k.hose([tuple(p) for p in pts], 0.0095, "hv", fittings="anodised_black", n=10)
        # Direct-current pair to the battery.
        plus = np.array((bx + 0.196, top + 0.03, bz))
        for j in (-1, 1):
            e = np.array((0, 0, j * 0.018))
            if lmh:
                z = side * 0.17
                run = [inv + np.array((-0.01, -size[1] / 2, side * 0.08)) + e, inv + np.array((-0.03, -0.1, side * 0.1)) + e, (inv[0] - 0.42, 0.145, z + e[2]), (plus[0] + 0.45, 0.135, z + e[2]), (plus[0] + 0.12, 0.17, z + side * 0.04 + e[2]), plus + np.array((0.05, 0, 0)) + e, plus + e]
            else:
                run = [inv + np.array((size[0] / 2, 0.01, 0)) + e, inv + np.array((size[0] / 2 + 0.07, 0.01, 0)) + e, plus + np.array((0.05, 0.0, 0)) + e, plus + e]
            k.hose([tuple(p) for p in run], 0.0085, "hv", fittings="anodised_black", n=9)
        if lmh:
            # Control unit on the battery; the others carry the inverter there.
            k.box((bx - 0.08, top + 0.03, bz), (0.2, 0.034, 0.15), "anodised_black", bevel=0.004)
            for z in (-0.04, 0.0, 0.04):
                plug(k, (bx + 0.02, top + 0.03, bz + z), (1, 0, 0), 0.0105, "alloy", tail=(bx + 0.09, top + 0.03, bz + z * 0.4))
