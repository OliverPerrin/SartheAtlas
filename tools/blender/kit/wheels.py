"""Wheels, tyres and brakes. Built about the origin: the axle is z, outboard is
+z and forward is +x. The app places one copy at each corner."""
import math

import numpy as np

from . import shapes2d as sh
from .surface import catmull


def _ring(k, profile, material, n, **kw):
    """Turns (z, r) points about the axle."""
    return k.lathe(profile, (0, 0, 0), (0, 0, 1), material, n=n, **kw)


def _planar_uv(obj, radius, sign=1):
    me = obj.data
    layer = me.uv_layers.active or me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        c = me.vertices[loop.vertex_index].co
        layer.data[loop.index].uv = (0.5 + sign * c.x / (2 * radius), 0.5 + c.z / (2 * radius))


def tyre(k, R=0.35, w=0.31, rim_r=0.2286, part="wheel", n=72):
    """A racing slick: flat tread, square shoulder, short bulging wall with a
    protector rib at the bead."""
    h = w / 2
    bead = h - 0.022
    wall = [(bead - 0.004, rim_r + 0.004), (bead + 0.012, rim_r + 0.013), (bead + 0.017, rim_r + 0.02), (bead + 0.0145, rim_r + 0.025)]
    reach = R - rim_r
    side = catmull([(bead + 0.0145, rim_r + 0.025), (h + 0.001, rim_r + reach * 0.42), (h + 0.004, rim_r + reach * 0.62), (h - 0.001, R - 0.022)], 5).tolist()
    shoulder = catmull([(h - 0.001, R - 0.022), (h - 0.006, R - 0.009), (h - 0.017, R - 0.0022)], 4).tolist()
    tread = [(h * f, R - 0.0022 + 0.0022 * (1 - (f / 0.9) ** 2)) for f in (0.88, 0.6, 0.3, 0, -0.3, -0.6, -0.88)]
    for sign in (1, -1):
        prof = [(z * sign, r) for z, r in wall + side[1:]]
        _planar_uv(_ring(k, prof, "sidewall", n, part=part, angle=50), R, sign)
    prof = [(z, r) for z, r in shoulder] + tread + [(-z, r) for z, r in shoulder[::-1]]
    _ring(k, prof, "tyre", n, part=part, angle=60)


def rim(k, w=0.31, r=0.2286, style="y", count=7, face=0.0, dish=0.05, hub=0.062, width=0.02, part="wheel", nut="nut", colour="rim", pocket=0.0):
    """A centre-lock wheel. styles: "y" forks near the rim, "twin" pairs of
    parallel spokes, "mesh" crossed thin spokes, "plain" straight spokes,
    "split" pairs that join at the rim."""
    h = w / 2
    lip = r + 0.013
    # Barrel: outer flange, step, drop centre, inner flange.
    out = [(h - 0.013, lip - 0.003), (h - 0.009, lip), (h - 0.005, lip - 0.002), (h - 0.006, lip - 0.008), (h - 0.02, r - 0.006), (h - 0.034, r - 0.011), (h - 0.06, r - 0.013), (h - 0.075, r - 0.024), (0.02, r - 0.028), (-h + 0.06, r - 0.016), (-h + 0.02, r - 0.008), (-h + 0.008, lip - 0.006), (-h + 0.008, lip), (-h + 0.014, lip - 0.001)]
    _ring(k, out[:7], colour, 72, part=part, angle=35)
    _ring(k, out[6:], "rim_dark", 56, part=part, angle=35)
    r1 = r - 0.0115
    z_rim, z_hub = h - 0.03 + face, h - 0.03 + face - dish

    def spoke(a0, r_from, a1, r_to, w0, w1, t0=0.03, t1=0.022, z0=None, z1=None, sub=5):
        """A tapering beam from (angle, radius) to (angle, radius) in the wheel face."""
        p0 = np.array((r_from * math.cos(a0), r_from * math.sin(a0)))
        p1 = np.array((r_to * math.cos(a1), r_to * math.sin(a1)))
        rings = []
        for i in range(sub + 1):
            t = i / sub
            p = p0 + (p1 - p0) * t
            d = (p1 - p0) / np.linalg.norm(p1 - p0)
            q = np.array((-d[1], d[0]))
            rad = np.linalg.norm(p)
            f = np.clip((rad - hub) / (r1 - hub), 0, 1)
            za = z_hub if z0 is None else z0
            zb = z_rim if z1 is None else z1
            z = za + (zb - za) * f ** 1.5
            ww = w0 + (w1 - w0) * t
            if i in (0, sub):
                ww *= 1.12
            tt = t0 + (t1 - t0) * t
            c = min(0.004, ww * 0.25)
            sec = [(-ww / 2 + c, 0), (ww / 2 - c, 0), (ww / 2, -c), (ww * 0.42, -tt), (-ww * 0.42, -tt), (-ww / 2, -c)]
            rings.append([(p[0] + q[0] * u, p[1] + q[1] * u, z + v) for u, v in sec])
        k.loft(rings, colour, part=part, caps=False, angle=32)

    step = 2 * math.pi / count
    r0 = hub * 0.8
    for i in range(count):
        a = step * i + math.pi / 2
        if style == "y":
            rf = r0 + (r1 - r0) * 0.42
            spoke(a, r0, a, rf + 0.006, width * 1.35, width * 1.15)
            for s in (-1, 1):
                spoke(a + s * 0.02, rf - 0.004, a + s * step * 0.26, r1 + 0.002, width * 0.85, width * 0.8, 0.026, 0.02)
        elif style == "twin":
            for s in (-1, 1):
                spoke(a + s * step * 0.2, r0, a + s * step * 0.17, r1 + 0.002, width * 0.85, width * 0.75)
        elif style == "split":
            for s in (-1, 1):
                spoke(a + s * step * 0.28, r0, a + s * 0.028, r1 + 0.002, width * 0.8, width * 0.75)
        elif style == "mesh":
            for s in (-1, 1):
                spoke(a, r0, a + s * step * 0.5, r1 + 0.002, width * 0.7, width * 0.62, 0.024, 0.018)
        else:
            spoke(a, r0, a, r1 + 0.002, width * 1.2, width)
    # Centre: hub pad, nut and its safety clip.
    _ring(k, [(z_hub - 0.05, hub - 0.004), (z_hub - 0.004, hub), (z_hub + 0.001, hub - 0.004), (z_hub + 0.002, hub * 0.76), (z_hub - 0.004, hub * 0.72), (z_hub - 0.012, hub * 0.7)], colour, 40, part=part, angle=30)
    z = z_hub - 0.006
    _ring(k, [(z, hub * 0.66), (z + 0.01, hub * 0.66), (z + 0.016, hub * 0.6), (z + 0.018, hub * 0.5)], nut, 36, part=part, angle=30)
    for i in range(12):
        a = 2 * math.pi * i / 12
        k.box((hub * 0.57 * math.cos(a), hub * 0.57 * math.sin(a), z + 0.021), (0.0095, 0.0085, 0.013), nut, bevel=0.0015, rot=(0, 0, math.degrees(a)), part=part, segments=1)
    _ring(k, [(z + 0.018, hub * 0.5), (z + 0.03, hub * 0.45), (z + 0.031, hub * 0.34), (z + 0.02, hub * 0.32), (z + 0.012, 0)], "steel", 28, part=part, angle=30)
    _ring(k, [(z + 0.012, hub * 0.2), (z + 0.03, hub * 0.18), (z + 0.033, 0)], "rim_dark", 20, part=part, angle=30)
    # Valve.
    a = math.pi / 2 + step * 0.5
    k.cyl(((r1 - 0.004) * math.cos(a), (r1 - 0.004) * math.sin(a), z_rim - 0.012), ((r1 - 0.03) * math.cos(a), (r1 - 0.03) * math.sin(a), z_rim + 0.0), 0.0045, "steel", n=8, part=part)


def brake(k, front=True, carbon=False, r=None, part="brakes", caliper="caliper", lead=True):
    """Ventilated disc on its bell, and the caliper with pads and lines.
    The caliper trails (rear of the disc) unless lead is False."""
    r = r or (0.195 if front else 0.185)
    thick = 0.036 if front else 0.032
    inner = r - (0.075 if front else 0.068)
    disc = "carbon_disc" if carbon else "disc"
    zc = -0.03
    for sign in (-1, 1):
        f = zc + sign * thick / 2
        g = f - sign * 0.009
        prof = [(g, inner), (f, inner), (f, r - 0.001), (f - sign * 0.001, r), (g, r)]
        _ring(k, prof, disc, 80, part=part, angle=30)
    # Curved vanes between the two faces.
    n = 40
    for i in range(n):
        a = 2 * math.pi * i / n
        rings = []
        for j in range(4):
            t = j / 3
            rad = inner + 0.002 + (r - inner - 0.004) * t
            b = a + 0.22 * t
            q = (-math.sin(b), math.cos(b))
            rings.append([(rad * math.cos(b) + q[0] * u, rad * math.sin(b) + q[1] * u, zc + v) for u, v in ((-0.0025, -thick / 2 + 0.008), (0.0025, -thick / 2 + 0.008), (0.0025, thick / 2 - 0.008), (-0.0025, thick / 2 - 0.008))])
        k.loft(rings, disc, part=part, caps=False, angle=30)
    if not carbon:
        # Shallow slots on the outer face.
        for i in range(8):
            a = 2 * math.pi * i / 8
            line = [((inner + 0.012 + (r - inner - 0.02) * t) * math.cos(a + 0.35 * t), (inner + 0.012 + (r - inner - 0.02) * t) * math.sin(a + 0.35 * t)) for t in (0, 0.33, 0.66, 1)]
            k.plate(sh.stroke(line, 0.0035), "side", zc + thick / 2 + 0.0002, 0.0008, "dark", bevel=0, part=part)
    # Bell and its drive bobbins.
    _ring(k, [(zc + 0.004, inner + 0.006), (zc + 0.012, inner + 0.004), (zc + 0.014, inner - 0.008), (zc + 0.05, inner - 0.022), (zc + 0.055, inner - 0.03), (zc + 0.055, 0.05)], "bell", 56, part=part, angle=30)
    _ring(k, [(zc + 0.004, inner + 0.006), (zc - 0.004, inner + 0.004), (zc - 0.004, inner - 0.012)], "bell", 56, part=part, angle=30)
    for i in range(12):
        a = 2 * math.pi * i / 12
        k.bolt(((inner - 0.001) * math.cos(a), (inner - 0.001) * math.sin(a), zc + 0.0135), (0, 0, 1), 0.0055, "steel", part=part)
    # Caliper: a monobloc bridge over the disc, six pistons, pads and bridges.
    s = 1 if not lead else -1
    span = 74 if front else 62
    c0 = 180 if s < 0 else 0
    ro, ri = r + 0.022, inner + 0.004
    for sign in (-1, 1):
        rings = []
        for j in range(9):
            t = j / 8
            a = math.radians(c0 - span / 2 + span * t)
            e = min(1, math.sin(math.pi * min(max(t, 0.03), 0.97)) * 3.2)
            rad0, rad1 = ri + 0.012 * (1 - e), ro - 0.014 * (1 - e)
            z0 = zc + sign * (thick / 2 + 0.004)
            z1 = zc + sign * (thick / 2 + 0.018 + 0.026 * e)
            sec = [(rad0, z0), (rad0 + 0.004, z1 - sign * 0.006), (rad0 + 0.014, z1), (rad1 - 0.014, z1), (rad1, z1 - sign * 0.012), (rad1, z0)]
            rings.append([(q * math.cos(a), q * math.sin(a), z) for q, z in sec])
        k.loft(rings, caliper, part=part, angle=38, sub=2)
        for a in (-0.3, 0, 0.3):
            b = math.radians(c0 + a * span)
            m = (ri + ro) / 2
            zf = zc + sign * (thick / 2 + 0.044)
            k.lathe([(0, 0.021), (0.003, 0.0205), (0.0035, 0.015), (0.001, 0.0145), (0.001, 0)], (m * math.cos(b), m * math.sin(b), zf), (0, 0, sign), caliper, n=22, part=part)
    for t in (0.06, 0.5, 0.94):
        a = math.radians(c0 - span / 2 + span * t)
        k.box((ro * math.cos(a), ro * math.sin(a), zc), (0.018, 0.026, thick + 0.05), caliper, bevel=0.005, rot=(0, 0, math.degrees(a)), part=part)
    for t in (0.25, 0.75):
        a = math.radians(c0 - span / 2 + span * t)
        k.cyl(((ro - 0.006) * math.cos(a), (ro - 0.006) * math.sin(a), zc - thick / 2 - 0.02), ((ro - 0.006) * math.cos(a), (ro - 0.006) * math.sin(a), zc + thick / 2 + 0.02), 0.004, "steel", n=8, part=part)
    pad = [((q) * math.cos(math.radians(a)), (q) * math.sin(math.radians(a))) for q, a in [(ri + 0.002, c0 - span * 0.42), (r - 0.004, c0 - span * 0.42), (r - 0.004, c0), (r - 0.004, c0 + span * 0.42), (ri + 0.002, c0 + span * 0.42), (ri + 0.002, c0)]]
    for sign in (-1, 1):
        k.plate(pad, "side", zc + sign * (thick / 2 + 0.0055), 0.009, "pad", part=part)
    # Crossover pipe and feed.
    a0, a1 = math.radians(c0 - span * 0.44), math.radians(c0 - span * 0.5)
    k.tube([((ro - 0.01) * math.cos(a0), (ro - 0.01) * math.sin(a0), zc - 0.05), ((ro + 0.012) * math.cos(a1), (ro + 0.012) * math.sin(a1), zc - 0.02), ((ro + 0.012) * math.cos(a1), (ro + 0.012) * math.sin(a1), zc + 0.02), ((ro - 0.01) * math.cos(a0), (ro - 0.01) * math.sin(a0), zc + 0.05)], 0.0028, "steel", n=6, part=part)
