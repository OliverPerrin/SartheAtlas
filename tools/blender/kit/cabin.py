"""What the driver sits in: the safety structure and the cockpit.

GT cars get a steel cage inside a production shell, prototypes a carbon tub.
Both follow the car's own skin, so the cage hugs the roof and the tub fills the
nose. Placed in the car's frame; the driver's side comes from the layout.
"""
import math

import numpy as np

from . import shapes2d as sh
from .engine import TAU, braided, hull, loom, part, plug, studs
from .surface import catmull

BUTTONS = ("red", "yellow", "green", "blue", "white", "orange")


def display(k, c, w, h, view="dash"):
    """A lit screen facing the driver (-x). The app draws both views on one
    canvas: instruments on its left half, the rear camera on its right."""
    import bmesh

    from .build import bl

    u0, u1 = (0.0, 0.5) if view == "dash" else (0.5, 1.0)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    vs = [bm.verts.new(bl(c[0], c[1] + v * h / 2, c[2] + u * w / 2)) for u, v in corners]
    f = bm.faces.new(vs)
    f.normal_update()
    if f.normal.x > 0:
        f.normal_flip()
    for loop in f.loops:
        u, v = corners[vs.index(loop.vert)]
        loop[uv].uv = (u0 + (u1 - u0) * (u + 1) / 2, (v + 1) / 2)
    k.add(bm, "screen", angle=0)


# --- structure ------------------------------------------------------------------
def tube_net(k, pts, r=0.019, material="cage", mirror=False, bend=0.05, **kw):
    """A cage tube: straight runs with bent corners."""
    pts = [np.array(p, float) for p in pts]
    line = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u, v = a - b, c - b
        q = min(bend, np.linalg.norm(u) * 0.45, np.linalg.norm(v) * 0.45)
        u, v = u / np.linalg.norm(u), v / np.linalg.norm(v)
        p0, p1 = b + u * q, b + v * q
        for t in (0, 0.25, 0.5, 0.75, 1):
            line.append(p0 * (1 - t) ** 2 + b * 2 * t * (1 - t) + p1 * t**2)
    line.append(pts[-1])
    k.tube([tuple(p) for p in line], r, material, n=12, smooth=False, mirror=mirror, **kw)


def rail(k, pts, w, h, material, **kw):
    """A box-section member running fore and aft, w wide and h high."""
    line = catmull([tuple(p) for p in pts], 4)
    k.loft([[(x, v, u) for u, v in sh.rrect(z - w / 2, y - h / 2, z + w / 2, y + h / 2, 0.012, 3)] for x, y, z in line], material, angle=40, **kw)


def gusset(k, p, a, b, size=0.06, material="cage", **kw):
    """The folded plate in the corner of two tubes."""
    p, a, b = (np.array(q, float) for q in (p, a, b))
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    n = np.cross(a, b)
    n /= np.linalg.norm(n)
    tri = [p + a * 0.012 + b * 0.012, p + a * size + b * 0.014, p + a * 0.014 + b * size]
    k.loft([[tuple(q + n * h) for q in tri] for h in (-0.007, 0.007)], material, **kw)


def bow(c, x, end, gap, n=9, rise=0.05):
    """Points across the car under the roof between two rail points at one x."""
    z0 = end[2]
    lift = lambda z: min(max(c.top(x, abs(z)) - gap - end[1], 0), rise) * (1 - (z / z0) ** 4)
    return [(x, end[1] + lift(z), z) for z in np.linspace(-z0, z0, n)]


def cage(c, spec):
    """Main hoop, roof, screen pillars, door bars, back stays and the diagonals."""
    k = c.k
    mat = spec.get("cage", "cage")
    q = c.lay["cockpit"]
    f, r = c.lay["cabin"]["from"], c.lay["cabin"]["roof"]
    main = spec.get("hoop_x", r - 0.43)
    head = spec.get("header_x", min(f - 0.32, r + 0.38))
    wall = q["pedals"][0] + 0.2
    base = 0.14
    gap = 0.05

    def rail(x):
        """Under the edge of the roof."""
        top = c.top(x, 0.0)
        for z in np.arange(0.72, 0.3, -0.01):
            h = c.top(x, z)
            if h > top - 0.11 and h > 0.7:
                return np.array((x, h - gap, z - 0.03))
        return np.array((x, top - gap - 0.02, 0.45))

    with part(k, "chassis"):
        a_top, b_top = rail(head), rail(main)
        half = max(0.5, min(0.74, (c.side(main, 0.6) or 0.9) - 0.15))
        dash = min(f - 0.02, wall - 0.07)
        fronthalf = max(0.5, min(0.7, (c.side(dash, 0.6) or 0.85) - 0.18))
        screen = np.array((dash, min(0.8, c.top(dash, fronthalf) - gap - 0.01), fronthalf))
        foot = np.array((min(dash + 0.06, wall - 0.05), base, fronthalf))
        # Main hoop in one bend, then roof rails down the screen pillars.
        tube_net(k, [(main - 0.03, base, half), (main, 0.62, half), tuple(b_top)], 0.021, mat, True, 0.09)
        k.tube(bow(c, main, b_top, gap), 0.021, mat, n=12)
        tube_net(k, [tuple(b_top), tuple(a_top), tuple(screen), tuple(foot)], 0.02, mat, True, 0.09)
        k.tube(bow(c, head, a_top, gap), 0.019, mat, n=12)
        bar = (min(dash - 0.02, q["dash"][0] + 0.13), min(screen[1] - 0.05, q["dash"][1] - 0.1))
        k.tube([(*bar, -fronthalf + 0.01), (*bar, fronthalf - 0.01)], 0.019, mat, n=12, smooth=False)
        # Roof cross, hoop diagonals.
        for s in (1, -1):
            mid = min(c.top((head + main) / 2, 0) - gap - 0.012, (a_top[1] + b_top[1]) / 2 + 0.035)
            k.tube([(a_top[0], a_top[1], s * a_top[2]), ((head + main) / 2, mid - 0.016 * (s > 0), 0), (main, b_top[1], -s * b_top[2])], 0.0165, mat, n=10)
            k.tube([(main - 0.01, 0.2, s * half), (main - 0.012 * (1 + s), b_top[1] - 0.02, -s * b_top[2] * 0.95)], 0.0175, mat, n=10, smooth=False)
        # Door bars: a cross and a sill tube.
        lo, hi = 0.2, 0.58
        for a, b in ((lo, hi), (hi, lo)):
            tube_net(k, [(main, a, half + 0.006), ((main + dash) / 2, (a + b) / 2, half + 0.045), (dash + 0.02, b, fronthalf + 0.008)], 0.019, mat, True, 0.2)
        tube_net(k, [(main, 0.4, half + 0.006), ((main + dash) / 2, 0.4, half + 0.04), (dash + 0.03, 0.4, fronthalf + 0.008)], 0.0175, mat, True, 0.2)
        # Back stays to the rear towers.
        sx = min(main - 0.55, c.rear + 0.05) if main - c.rear > 0.75 else c.rear + 0.02
        sy = min(0.62, c.top(sx, 0.42) - 0.12)
        tube_net(k, [tuple(b_top + np.array((-0.005, -0.03, -0.02))), (sx, sy, 0.44)], 0.02, mat, True)
        for s in (1, -1):
            k.tube([(main - 0.01, b_top[1] - 0.05, s * b_top[2] * 0.9), (sx + 0.02, sy, -s * 0.42)], 0.0165, mat, n=10, smooth=False)
        k.tube([(sx + 0.01, sy, -0.44), (sx + 0.01, sy, 0.44)], 0.0165, mat, n=10, smooth=False)
        # Harness bar behind the seats.
        k.tube([(main + 0.02, 0.7, -half * 0.99), (main + 0.02, 0.7, half * 0.99)], 0.0175, mat, n=12, smooth=False)
        # Gussets and foot plates.
        for p, a, b in ((b_top, (0, -1, 0.15), (1, 0, 0)), (np.array((main, 0.62, half)), (0, 1, -0.2), (0.4, -0.2, 0.1))):
            gusset(k, p, a, b, 0.085, mat, mirror=True)
        for p in ((main - 0.03, base, half), tuple(foot), (sx, sy - 0.02, 0.44)):
            k.box((p[0], p[1] - 0.004, p[2]), (0.11, 0.008, 0.09), mat, bevel=0.002, mirror=True)
        k.mark("chassis", "survival cell", ((main + dash) / 2, 0.17, half + 0.11))
        k.mark("chassis", "safety cage", ((a_top + b_top) / 2))
        k.mark("chassis", "side-impact", ((main + dash) / 2, 0.4, half + 0.05))
        k.mark("chassis", "crash structures", (c.L / 2 - 0.45, 0.33, 0.45))
        padding(k, [(main, 0.74, half), (main, b_top[1] - 0.12, b_top[2] + 0.02)], q["z"])
        body_in_white(c, spec, wall, main, half)


def padding(k, line, z):
    """High-density foam over the tubes next to the helmet."""
    s = -1 if z < 0 else 1
    a, b = (np.array((p[0], p[1], p[2] * s)) for p in line)
    d = (b - a) / np.linalg.norm(b - a)
    k.lathe([(0, 0.021), (0, 0.037), (np.linalg.norm(b - a), 0.037), (np.linalg.norm(b - a), 0.021)], tuple(a), tuple(d), "fabric", n=16)


def body_in_white(c, spec, front, main, half):
    """Floor, sills, firewalls, tunnel and the front and rear rails."""
    k, l = c.k, c.lay
    paint = spec.get("shell", "white")
    fy = l["cockpit"]["floor"] - 0.05
    nosed = l["architecture"]["fuelLocation"] == "front"
    # The rear wall closes the cabin off from the fuel cell, or the gearbox.
    rear = main - 0.12 if nosed else l["layout"]["fuelX"] + 0.19
    back = min(rear, main - 0.07)
    # A gearbox bolted to a front engine needs a tall tunnel round it.
    boxed = l["engine"]["position"] == "front-mid" and not l["layout"]["rearTransaxle"]
    # The footwell narrows ahead of the wheel arch, which needs the room.
    arch = min(front, c.front - 0.46)
    foot = half if front - arch < 0.02 else min(half, 0.5)
    k.box(((arch + back) / 2, fy, 0), (arch - back, 0.012, half * 2 + 0.1), paint, bevel=0.003)
    if foot < half:
        k.box(((front + arch) / 2, fy, 0), (front - arch, 0.012, foot * 2), paint, bevel=0.003)
        for s in (1, -1):
            k.plate([(arch, fy), (front, fy), (front, 0.6), (arch, 0.62)], "side", s * foot, 0.008, paint)
            k.plate([(s * foot, fy), (s * half, fy), (s * half * 0.98, 0.58), (s * foot, 0.62)], "front", arch, 0.008, paint)
    for i in range(7):
        x = back + (front - back) * (i + 0.5) / 7
        for s in (1, -1):
            k.box((x, fy + 0.008, s * foot * 0.55), ((front - back) / 7 * 0.7, 0.008, foot * 0.5), paint, bevel=0.003)
    for s in (1, -1):
        k.box(((arch + back) / 2 - 0.05, fy + 0.05, s * (half + 0.065)), (arch - back - 0.1, 0.13, 0.1), paint, bevel=0.018, segments=3)
    tunnel = ((front, 0.222, 0.47), (front - 0.34, 0.165, 0.37), (front - 0.62, 0.15, 0.27)) if boxed else ((front, 0.175, 0.23), (front - 0.34, 0.14, 0.207)) if not l["layout"]["rearTransaxle"] else ((front, 0.175, 0.25), (front - 0.34, 0.14, 0.245), (back + 0.3, 0.13, 0.242))
    k.loft([[(x, fy + 0.004 + v, u) for u, v in [(-w, 0), (-w * 0.82, h * 0.86), (-w * 0.5, h), (w * 0.5, h), (w * 0.82, h * 0.86), (w, 0)]] for x, w, h in (*tunnel, (front - (0.88 if boxed else 0.75), 0.125, 0.19), (back, 0.125, 0.19))], paint, caps=False, closed_ring=False)
    # Front firewall and the wall behind the seats, with grommets and seams.
    top = min(0.76, c.top(front, 0.3) - 0.05)
    edge = foot + 0.004 if foot < half else foot * 0.95
    k.plate([(-edge, fy), (edge, fy), (edge, top - 0.1), (edge * 0.66, top), (-edge * 0.66, top), (-edge, top - 0.1)], "front", front, 0.008, paint)
    hb = min(0.78, c.top(rear, 0.4) - 0.1)
    k.plate([(-half * 0.98, fy), (half * 0.98, fy), (half * 0.98, hb - 0.06), (half * 0.86, hb), (-half * 0.86, hb), (-half * 0.98, hb - 0.06)], "front", rear, 0.008, "carbon")
    for z, y in ((0.3, 0.52), (-0.28, 0.56), (0.12, 0.6)):
        k.lathe([(-0.01, 0.022), (-0.01, 0.03), (0.01, 0.03), (0.01, 0.022)], (front, y, z), (1, 0, 0), "rubber", n=18)
    # Chassis legs forward of the firewall and behind the cabin.
    nose = c.L / 2 - 0.5
    for s in (1, -1):
        for y in (0.24,):
            rail(k, [(front - 0.02, y, s * 0.42), ((front + c.front) / 2, y + 0.025, s * 0.43), (c.front + 0.05, y + 0.05, s * 0.44), (nose, y + 0.05, s * 0.46)], 0.05, 0.075, paint)
        k.tube([(front, min(top, 0.62) - 0.03, s * 0.56), (c.front - 0.05, min(0.7, c.top(c.front - 0.05, 0.5) - 0.1), s * 0.5), (nose, 0.42, s * 0.48)], 0.0175, spec.get("cage", "cage"), n=12)
        k.tube([(nose + 0.01, 0.42, s * 0.48), (nose + 0.01, 0.28, s * 0.46)], 0.0175, spec.get("cage", "cage"), n=12, smooth=False)
        tail = -c.L / 2 + 0.34
        rail(k, [(rear + 0.02, 0.28, s * 0.5), ((rear + c.rear) / 2, 0.33, s * 0.47), (c.rear + 0.05, 0.375, s * 0.45), (tail, 0.37, s * 0.44)], 0.045, 0.07, paint)
        k.box((tail - 0.004, 0.37, s * 0.44), (0.01, 0.1, 0.08), "alloy", bevel=0.002)
        studs(k, [(tail - 0.008, 0.37 + v, s * 0.44 + u) for u in (-0.03, 0.03) for v in (-0.038, 0.038)], (-1, 0, 0), 0.005)
        # Strut towers.
        y = min(0.76, c.top(c.front, 0.52) - 0.055)
        k.lathe([(0, 0.075), (0.012, 0.078), (0.03, 0.062), (0.034, 0.03)], (c.front, y - 0.03, s * 0.53), (0, 1, 0), "alloy", n=28)
        k.box((c.front, y - 0.06, s * 0.6), (0.24, 0.012, 0.16), paint, bevel=0.004)
    k.loft([[(nose + 0.1 + 0.03 * (1 - (z / 0.56) ** 2) + u, 0.29 + v, z) for u, v in sh.rrect(-0.02, -0.045, 0.02, 0.045, 0.008, 3)] for z in np.linspace(-0.56, 0.56, 9)], "alloy", angle=40)
    for s in (1, -1):
        k.box((nose + 0.05, 0.29, s * 0.46), (0.1, 0.085, 0.075), "alloy", bevel=0.006)
        k.box((nose - 0.004, 0.29, s * 0.46), (0.01, 0.12, 0.1), "alloy", bevel=0.002)


def monocoque(c, spec):
    """A carbon tub: closed footwell, open cockpit with high sides, seat and
    engine bulkheads round the fuel bay, roll structure and the crash box."""
    k, l = c.k, c.lay
    q = l["cockpit"]
    f, r = l["cabin"]["from"], l["cabin"]["roof"]
    motor = l["hybrid"] == "LMH front axle"
    front = spec.get("bulkhead", c.front - 0.14 if motor else c.front + 0.12)
    cowl = q["dash"][0] - 0.03
    back = q["seatX"] - 0.475
    end = l["cabin"]["to"] - 0.115
    wide = spec.get("tub", min(0.46, (c.side(cowl, 0.4) or 0.9) - 0.08))
    slim = 0.222

    def closed(x, w, y0, y1):
        y1 = min(y1, c.top(x, 0.1) - 0.035, max(c.top(x, w), 0.4) + 0.06)
        return [(x, v, u) for u, v in sh.rounded([(-w, y0 + 0.05), (-w * 0.7, y0), (w * 0.7, y0), (w, y0 + 0.05), (w, y1 - 0.1), (w * 0.66, y1), (-w * 0.66, y1), (-w, y1 - 0.1)], 0.03, 4)]

    with part(k, "chassis"):
        mid = (min(front, c.front - 0.2) + cowl) / 2
        # A shell, open towards the driver, so the pedals can be seen in it.
        def well(inset):
            st = [closed(front - inset, slim - inset, 0.105 + inset, 0.48 - inset)]
            if front > c.front:
                st.append(closed(c.front - 0.2, slim + 0.004 - inset, 0.09 + inset, 0.5 - inset))
            st += [closed(mid, (slim + wide) / 2 + 0.03 - inset, 0.08 + inset, 0.62 - inset), closed(cowl + 0.02, wide - inset, 0.07 + inset, 0.7 - inset)]
            st = np.array(st)
            if inset:
                st[:, :, 1] = np.minimum(st[:, :, 1], np.array(well(0)[::4])[:, :, 1].max(1)[:, None] - inset)
            return list(np.stack([catmull(st[:, i], 4) for i in range(st.shape[1])], 1))

        k.loft(well(0.018) + well(0)[::-1], "carbon", angle=30)
        # Open section: thick side walls up to the door sill, on past the fuel bay.
        sill = spec.get("sill", 0.55)
        lid = lambda x, y, w=wide: min([y] + [c.top(x, w + d) - 0.04 for d in (0, 0.02) if c.top(x, w + d) > 0.45])
        snug = lambda x, w: min(w, (c.side(x, 0.62) or w + 0.05) - 0.045)
        for s in (1, -1):
            wall = lambda x, w, y1: [(x, v, s * u) for u, v in sh.rounded([(w - 0.075, 0.1), (w - 0.01, 0.075), (w, 0.12), (w + 0.012, y1 - 0.03), (w - 0.012, y1), (w - 0.06, y1), (w - 0.07, y1 - 0.03)], 0.012, 3)]
            line = [(cowl + 0.03, wide, 0.66), (cowl - 0.12, wide + 0.01, sill + 0.03), ((cowl + back) / 2, wide + 0.02, sill), (back + 0.12, snug(back + 0.12, wide + 0.01), sill + 0.03), (back, snug(back, wide), 0.66), ((back + end) / 2, snug((back + end) / 2, wide - 0.01), 0.66), (end, snug(end, wide - 0.05), 0.56)]
            k.loft([wall(x, w, lid(x, y, w)) for x, w, y in line], "carbon", sub=4)
        k.box(((cowl + end) / 2, 0.085, 0), (cowl - end, 0.03, wide * 2 - 0.12), "carbon", bevel=0.006)
        # The seat's bulkhead lies back with the driver; the engine bolts to the rear one.
        w = wide - 0.066
        lean = lambda x, y, d: (x + (0.72 - y) * 0.32 + d, y)
        k.loft([[(*lean(back, v, d), u) for u, v in sh.rounded([(-w, 0.1), (w, 0.1), (w, 0.66), (w * 0.72, 0.76), (-w * 0.72, 0.76), (-w, 0.66)], 0.03, 3)] for d in (0.0, 0.016)], "carbon", angle=30)
        for z in (-0.07, 0.07):
            k.box((*lean(back, 0.62, 0.018), q["z"] + z), (0.004, 0.022, 0.07), "dark", bevel=0.002)
        w -= 0.045
        high = min(0.62, c.top(end, 0.1) - 0.08)
        k.plate(sh.rounded([(-w, 0.09), (w, 0.09), (w, high - 0.14), (w * 0.6, high), (-w * 0.6, high), (-w, high - 0.14)], 0.03), "front", end + 0.004, 0.022, "carbon", bevel=0.004)
        for y in (0.16, high - 0.1):
            for z in (-0.2, 0.2):
                k.cyl((end - 0.022, y, z), (end - 0.006, y, z), 0.027, "titanium", n=20)
                studs(k, [(end - 0.022, y, z)], (-1, 0, 0), 0.0125, 0.012)
        # Roll structure: the hoop behind the driver, and the roof's own frame.
        hoop = back + 0.01
        over = lambda x, z: min(c.top(x, z), c.top(r, z) + 0.01) - 0.058
        z0 = 0.3
        # Its shoulders stay under the valley between the cabin and the wheel pods.
        shoulder = next((z for z in np.arange(wide - 0.045, z0, -0.01) if min(c.top(hoop, z), c.top(hoop, z + 0.03)) > 0.74), z0 + 0.01)
        pts = [(hoop, 0.5, -wide + 0.036), (hoop, 0.66, -shoulder)] + [(hoop, min(over(hoop, abs(z)), c.top(hoop, abs(z) + 0.05) - 0.05), z) for z in np.linspace(-z0, z0, 7)] + [(hoop, 0.66, shoulder), (hoop, 0.5, wide - 0.036)]
        k.tube(pts, 0.03, "carbon", n=14, squash=1.4)
        for s in (1, -1):
            run = [(cowl + 0.03, lid(cowl, 0.63), s * (wide - 0.045))]
            for x, z in zip(np.linspace(f - 0.16, r, 5), np.linspace(wide - 0.09, z0, 5)):
                y = over(x, z)
                if y > 0.68:
                    run.append((x, y, s * z))
            run += [((r + hoop) / 2, over((r + hoop) / 2, z0), s * z0), (hoop, over(hoop, z0), s * z0)]
            k.tube(run, 0.022, "carbon", n=12, squash=1.5)
        x = r + 0.2
        k.tube([(x, over(x, abs(z)), z) for z in np.linspace(-z0, z0, 7)], 0.02, "carbon", n=12, squash=1.4)
        k.mark("chassis", "survival cell", ((cowl + back) / 2, 0.42, wide + 0.02))
        k.mark("chassis", "safety cage", (front, 0.42, slim))
        k.mark("chassis", "side-impact", (back + 0.15, 0.3, wide + 0.01))
        k.mark("chassis", "crash structures", (c.L / 2 - 0.35, 0.3, 0.1))
        # Front bulkhead with the master cylinders behind their cover.
        face = c.front + 0.3 if motor else front
        k.plate(sh.rrect(-slim + 0.01, 0.12, slim - 0.01, min(0.46, c.top(front, 0.1) - 0.06), 0.05), "front", front + 0.004, 0.012, "alloy", bevel=0.003)
        studs(k, [(front + 0.01, y, z) for y in (0.17, 0.27, 0.37) for z in (-0.19, 0.19)], (1, 0, 0), 0.006)
        if motor:
            # Side plates carry the arms past the motor to the crash box.
            top = min(0.45, c.top(c.front, 0.2) - 0.05)
            for s in (1, -1):
                side = [(front - 0.02, 0.11), (face, 0.13), (face, top - 0.07), (c.front + 0.16, top), (front - 0.02, top)]
                k.plate(sh.rounded(side, 0.02), "side", s * (slim - 0.008), 0.014, "carbon", bevel=0.003)
            k.box(((front + face) / 2, 0.115, 0), (face - front, 0.012, slim * 2 - 0.03), "carbon", bevel=0.003)
            k.plate(sh.rrect(-slim + 0.01, 0.12, slim - 0.01, top - 0.075, 0.04), "front", face, 0.016, "carbon", bevel=0.003)
            for x in (c.front - 0.1, c.front + 0.2):
                k.cyl((x, top - 0.02, -slim), (x, top - 0.02, slim), 0.011, "titanium", n=14)
        else:
            for z in (-0.075, 0.075, 0.0):
                k.cyl((front + 0.01, 0.3, z), (front + 0.11, 0.3, z), 0.017, "alloy", n=18)
                k.cyl((front + 0.05, 0.315, z), (front + 0.05, 0.36, z), 0.014, "plastic", n=16)
                k.cyl((front + 0.05, 0.36, z), (front + 0.05, 0.372, z), 0.0165, "anodised_red", n=16)
                braided(k, [(front + 0.11, 0.3, z), (front + 0.15, 0.29, z * 1.6), (front + 0.1, 0.24, z * 3)], 0.0045, "anodised_blue")
        if spec.get("crash", True):
            tip = c.ends(c.L / 2 - 0.12, 0.25, 0.1)
            half = (face + tip) / 2
            ytip = max(0.2, min(0.32, c.top(tip, 0.05) - 0.03))
            k.loft([[(x, v, u) for u, v in sh.rrect(-w, y0, w, y1, 0.03, 4)] for x, w, y0, y1 in ((face + 0.004, 0.2, 0.13, min(0.42, c.top(face, 0.12) - 0.06)), (half, 0.155, 0.14, min(0.37, c.top(half, 0.1) - 0.045)), (tip, 0.1, 0.15, ytip))], "carbon", sub=3)


# --- cockpit pieces -----------------------------------------------------------------
def seat(c, spec):
    """A carbon shell with foam, head restraint wings and six-point belts."""
    k = c.k
    q = c.lay["cockpit"]
    hx, z = q["seatX"], q["z"]
    proto = not c.gt
    y0 = q["floor"] - 0.015 if proto else q["floor"] + 0.035
    lean = 42 if proto else 19
    t = math.radians(lean)
    high = 0.6 if proto else 0.72
    base = np.array((hx - 0.075, y0 + 0.085))
    up, off = np.array((-math.sin(t), math.cos(t))), np.array((math.cos(t), math.sin(t)))
    along = lambda u: base + up * u
    knee = 0.1 if proto else 0.0
    # Profile of the seating surface in (x, y), thigh to head, evenly spaced.
    line = [(hx + 0.38, y0 + 0.165 + knee), (hx + 0.24, y0 + 0.13 + knee * 0.6), (hx + 0.08, y0 + 0.06), (hx - 0.01, y0 + 0.045)] + [tuple(along(u)) for u in (0.03, 0.14, 0.28, 0.42, 0.56, high)]
    line = np.array(catmull(line, 6))
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    m = 40
    even = np.linspace(0, d[-1], m)
    line = np.stack([np.interp(even, d, line[:, i]) for i in (0, 1)], 1)
    rest = d[-1] - high  # where the back begins
    at = (even - rest) / high
    if proto:
        widths = np.interp(at, [-0.75, -0.2, 0.2, 0.55, 0.72, 0.86, 1], [0.165, 0.185, 0.19, 0.215, 0.2, 0.16, 0.15])
        wall = np.interp(at, [-0.75, -0.3, 0.0, 0.3, 0.55, 0.7, 0.85, 1], [0.05, 0.12, 0.13, 0.11, 0.1, 0.07, 0.08, 0.05])
    else:
        widths = np.interp(at, [-0.65, -0.2, 0.2, 0.5, 0.62, 0.78, 0.86, 1], [0.175, 0.185, 0.185, 0.225, 0.23, 0.175, 0.165, 0.16])
        wall = np.interp(at, [-0.65, -0.3, 0.0, 0.3, 0.52, 0.66, 0.8, 0.93, 1], [0.06, 0.13, 0.15, 0.13, 0.14, 0.12, 0.2, 0.19, 0.13])
    for _ in range(3):
        widths, wall = (np.concatenate([a[:1], (a[:-2] + 2 * a[1:-1] + a[2:]) / 4, a[-1:]]) for a in (widths, wall))
    tangent = np.gradient(line, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    normal = np.stack([tangent[:, 1], -tangent[:, 0]], 1)

    def shell(grow, material, cut=1.0):
        rings = []
        for p, n, w, h in zip(line, normal, widths + grow, wall * cut):
            sec = [(-w - 0.01, h), (-w - 0.002, h * 0.7), (-w + 0.004, h * 0.36), (-w + 0.02, 0.028), (-w + 0.05, 0.006), (0, 0.0)]
            sec += [(-u, v) for u, v in sec[-2::-1]]
            rings.append([(p[0] + n[0] * (v - grow), p[1] + n[1] * (v - grow), z + u) for u, v in sec])
        k.loft(rings, material, caps=False, closed_ring=False, angle=50)
        return rings

    with part(k, "cockpit"):
        outer = shell(0.007, "carbon")
        shell(-0.004, spec.get("trim", "fabric"), 0.93)
        # The rolled edge, right round over the head.
        edge = [r[0] for r in outer] + [tuple(p) for p in outer[-1][1:-1]] + [r[-1] for r in reversed(outer)]
        k.tube(edge[::2] + [edge[-1]], 0.0075, "carbon", n=7)
        k.tube([tuple(p) for p in outer[0]], 0.0075, "carbon", n=7)
        # Cushions stand off the shell.
        for u0, u1, w, h in ((0.05, 0.2, 0.115, 0.026), (0.23, 0.38, 0.125, 0.026), (high - 0.15, high - 0.03, 0.1, 0.045)):
            p = (along(u0) + along(u1)) / 2 + off * h * 0.6
            for i in range(3):
                at = p + up * (u1 - u0) * (i - 1) / 3
                k.box((at[0], at[1], z), (h, (u1 - u0) / 3 - 0.002, w * 2), "fabric", bevel=0.011, segments=3, rot=(0, 0, lean))
            k.box((p[0], p[1], z), (h - 0.012, u1 - u0 - 0.008, w * 2 - 0.008), "fabric", bevel=0.005, rot=(0, 0, lean))
        for s in (1, -1):
            if not proto:
                p = along(high - 0.09) + off * 0.12
                k.box((p[0], p[1], z + s * 0.146), (0.13, 0.1, 0.02), "fabric", bevel=0.008, rot=(0, 0, lean))
            p = along(0.12) + off * 0.07
            k.box((p[0], p[1], z + s * 0.17), (0.09, 0.16, 0.018), "fabric", bevel=0.007, rot=(0, 0, lean))
            a, b = np.array((hx + 0.07, y0 + 0.13)), np.array((hx + 0.3, y0 + 0.2 + knee * 0.8))
            p, g = (a + b) / 2, math.degrees(math.atan2(*(b - a)[::-1]))
            k.box((p[0], p[1], z + s * 0.163), (0.2, 0.07, 0.016), "fabric", bevel=0.007, rot=(0, 0, g))
        a, b = np.array((hx + 0.06, y0 + 0.075)), np.array((hx + 0.33, y0 + 0.16 + knee * 0.9))
        p, g = (a + b) / 2, math.degrees(math.atan2(*(b - a)[::-1]))
        # The thigh pad, stitched into four rolls.
        run = np.linalg.norm(b - a) * 0.88
        for i in range(4):
            at = a + (b - a) * (0.06 + 0.88 * (i + 0.5) / 4)
            k.box((at[0], at[1], z), (run / 4 - 0.002, 0.03, 0.23), "fabric", bevel=0.011, segments=3, rot=(0, 0, g))
        k.box((p[0], p[1], z), (run - 0.01, 0.018, 0.222), "fabric", bevel=0.006, rot=(0, 0, g))
        if not proto:
            # Side brackets on their rails.
            for s in (1, -1):
                k.box((hx + 0.06, y0 - 0.02, z + s * 0.2), (0.44, 0.024, 0.034), "alloy", bevel=0.005)
                k.plate(sh.rounded([(hx - 0.13, y0 - 0.01), (hx + 0.24, y0 - 0.01), (hx + 0.2, y0 + 0.06), (hx + 0.02, y0 + 0.075), (hx - 0.1, y0 + 0.16), (hx - 0.13, y0 + 0.15)], 0.008), "side", z + s * 0.203, 0.006, "alloy", bevel=0.001)
                studs(k, [(hx - 0.09, y0 + 0.12, z + s * 0.207), (hx + 0.17, y0 + 0.04, z + s * 0.207)], (0, 0, s), 0.006)
        belts(k, hx, y0, z, along, off, lean, high, spec)
    k.mark("cockpit", "seat", (*(along(0.3) + off * 0.12), z + 0.2))
    k.mark("cockpit", "harness", (*(along(high * 0.55) + off * 0.09), z + 0.066))
    k.mark("cockpit", "wheel", (q["wheel"][0] - 0.02, q["wheel"][1] + 0.05, z + 0.13))
    k.mark("cockpit", "pedal box", (q["pedals"][0], q["pedals"][1] + 0.18, z + 0.09))


def belts(k, x, y0, z, along, off, lean, high, spec):
    mat = "belt"
    on = lambda u, h: along(u) + off * h
    buckle = on(0.1, 0.17)

    def strap(pts, w=0.0385):
        """A webbing strip along points (x, y, z) facing the driver's front."""
        q = catmull([tuple(p) for p in pts], 5)
        rings = []
        for i, p in enumerate(q):
            d = np.array(q[min(len(q) - 1, i + 1)]) - np.array(q[max(0, i - 1)])
            d /= np.linalg.norm(d) or 1
            side = np.cross(d, (off[0], off[1], 0))
            side /= np.linalg.norm(side) or 1
            out = np.cross(side, d)
            rings.append([tuple(np.array(p) + side * a * w + out * b) for a, b in ((-1, 0), (1, 0), (1, 0.0024), (-1, 0.0024))])
        k.loft(rings, mat, angle=40)

    top = high * 0.74
    for s in (1, -1):
        # Shoulder straps through the shell, down to the buckle on the lap.
        pts = [(*on(top + 0.02, -0.09), s * 0.062), (*on(top, 0.02), s * 0.066), (*on(top - 0.07, 0.07), s * 0.068), (*on(0.3, 0.11), s * 0.064), (*on(0.19, 0.145), s * 0.045), (*(buckle + up_of(lean) * 0.03), s * 0.022)]
        strap([(a, b, z + w) for a, b, w in pts], 0.025)
        p = on(0.3, 0.118)
        k.box((p[0], p[1], z + s * 0.064), (0.008, 0.036, 0.058), "steel", bevel=0.002, rot=(0, 0, lean + 8))
        strap([(x - 0.075, y0 + 0.07, z + s * 0.178), (x + 0.0, y0 + 0.15, z + s * 0.158), (buckle[0] + 0.004, buckle[1] - 0.012, z + s * 0.035)], 0.024)
        strap([(x + 0.09, y0 + 0.095, z + s * 0.045), (x + 0.08, y0 + 0.13, z + s * 0.03), (buckle[0] + 0.004, buckle[1] - 0.026, z + s * 0.012)], 0.018)
        k.box((x + 0.09, y0 + 0.094, z + s * 0.045), (0.05, 0.006, 0.055), "plastic", bevel=0.002, rot=(0, 0, 12))
    d = (off[0], off[1], 0)
    at = lambda h: (buckle[0] + d[0] * h, buckle[1] + d[1] * h, z)
    k.cyl(at(0), at(0.02), 0.032, "alloy", n=24)
    k.cyl(at(0.02), at(0.026), 0.021, "red", n=20)
    k.box(at(0.027), (0.006, 0.04, 0.012), "anodised_red", bevel=0.002, rot=(0, 0, lean))


def up_of(lean):
    t = math.radians(lean)
    return np.array((-math.sin(t), math.cos(t)))


def wheel(c, spec):
    """The steering wheel: a yoke with grips, buttons, rotaries and shift paddles."""
    k = c.k
    q = c.lay["cockpit"]
    p, rake = q["wheel"], spec.get("rake", 24 if c.gt else 16)
    w, h = spec.get("wheel_w", 0.142 if c.gt else 0.135), 0.095
    round_top = spec.get("wheel", "yoke") == "round"
    with part(k, "cockpit"), k.at(p[0], p[1], p[2], rz=-rake):
        # Built facing the driver (-x): u to the car's right, v up.
        at = lambda u, v, d=0.0: (-d, v, u)
        body = sh.smooth([(-0.085, 0.052), (0.085, 0.052), (0.104, 0.02), (0.1, -0.03), (0.07, -0.062), (-0.07, -0.062), (-0.1, -0.03), (-0.104, 0.02)], 4)
        k.plate(body, "front", 0, 0.024, "carbon", bevel=0.005)
        k.plate(sh.inset(sh.ccw([tuple(v) for v in body]), 0.007), "front", -0.0125, 0.003, "anodised_black", bevel=0.001)
        for s in (1, -1):
            grip = [(s * 0.098, 0.05), (s * w, 0.078), (s * (w + 0.012), 0.03), (s * (w + 0.008), -0.03), (s * (w - 0.012), -0.082), (s * 0.075, -0.07)]
            if round_top:
                grip = [(s * 0.02, h + 0.045), (s * 0.09, h + 0.028), (s * w, 0.05), (s * (w + 0.008), 0.0), (s * (w - 0.005), -0.06), (s * 0.075, -0.1)]
            k.tube([at(u, v) for u, v in grip], [0.012, 0.0155, 0.0165, 0.0165, 0.0155, 0.012], "suede", n=18, per=14, squash=1.15)
            # Shift and clutch paddles behind the rim.
            for v, m, dd in ((0.026, "carbon", -0.034), (-0.038, "carbon", -0.044)):
                k.plate(sh.rounded([(s * 0.05, v - 0.012), (s * 0.13, v - 0.022), (s * 0.145, v + 0.004), (s * 0.13, v + 0.026), (s * 0.05, v + 0.012)], 0.006), "front", -dd, 0.004, m)
        # Display with shift lights over it.
        k.box(at(0, 0.02, 0.0155), (0.008, 0.056, 0.092), "plastic", bevel=0.003)
        display(k, at(0, 0.02, 0.0205), 0.082, 0.047)
        for i in range(10):
            k.box(at(-0.043 + i * 0.0096, 0.0545, 0.0165), (0.003, 0.0045, 0.0055), ("led_green", "led_green", "led_green", "led_red", "led_red", "led_red", "led_red", "led_blue", "led_blue", "led_blue")[i], bevel=0)
        # Buttons in two columns and a row, rotaries along the bottom.
        col = 0
        for s in (1, -1):
            for v in (0.04, 0.018, -0.004, -0.026):
                u = s * (0.066 if v > 0.03 else 0.0745)
                k.lathe([(0, 0), (0, 0.0088), (0.004, 0.0088), (0.004, 0.0064), (0.0095, 0.006), (0.0105, 0.0045), (0.0105, 0)], at(u, v, 0.0135), (-1, 0, 0), BUTTONS[col % 6], n=14)
                col += 1
        for i, u in enumerate((-0.046, 0.0, 0.046)):
            k.lathe([(0, 0), (0, 0.0135), (0.003, 0.0135), (0.004, 0.0105), (0.013, 0.0092), (0.014, 0.008), (0.014, 0)], at(u, -0.036, 0.0135), (-1, 0, 0), ("anodised_blue", "anodised_red", "gold")[i], n=16)
            k.box(at(u, -0.031, 0.0278), (0.001, 0.008, 0.002), "white", bevel=0)
        # Quick-release hub and column.
        k.cyl(at(0, 0, -0.012), at(0, 0, -0.045), 0.027, spec.get("hub", "gold"), n=26)
        k.cyl(at(0, 0, -0.045), at(0, 0, -0.07), 0.033, "alloy", n=26)
        k.cyl(at(0, 0, -0.07), at(0, 0, -0.4 if c.gt else -0.3), 0.019, "steel", n=18)
        loom(k, [at(0.03, -0.02, -0.014), at(0.05, -0.05, -0.06), at(0.02, -0.03, -0.11)], 0.0045, 0)


def dash_gt(c, spec):
    """A moulded carbon dash from the screen's base, with its display, vents and
    a centre console that carries the switch panel."""
    k = c.k
    q = c.lay["cockpit"]
    x, y, zd = q["dash"]
    y = min(y, c.top(x + 0.06, 0.3) - 0.07)
    far = max(x + 0.14, min(c.lay["cabin"]["from"] - 0.05, q["pedals"][0] + 0.17))
    half = max(0.5, min(0.68, (c.side(x, 0.62) or 0.85) - 0.2))
    mat = spec.get("dash", "carbon")
    s = -1 if zd < 0 else 1
    with part(k, "cockpit"):
        rings = []
        for u in np.linspace(-1, 1, 17):
            z = u * half
            hood = 0.04 * math.exp(-(((z - zd) / 0.17) ** 4))
            bow = 0.045 * (1 - u * u)
            deep = min(y + 0.02, c.top(far, z) - 0.055)
            crown = min(y + 0.004 + hood * 0.5, c.top(x + 0.1, z) - 0.03)
            sec = [(far, deep), (x + 0.1, crown), (x + 0.01 - bow, y + hood), (x - 0.03 - bow, y - 0.008 + hood), (x - 0.034 - bow, y - 0.022 + hood * 0.8), (x - 0.02 - bow * 0.8, y - 0.075), (x + 0.03 - bow * 0.5, y - 0.1), (far - 0.04, y - 0.12)]
            rings.append([(a, b, z) for a, b in sec])
        k.loft(rings, mat, sub=2, angle=50)
        k.mark("cockpit", "display", (x - 0.095, y + 0.03, zd + 0.06))
        # Instrument display in its cowl.
        with k.at(x - 0.082, y - 0.005, zd, rz=-14):
            k.box((0, 0, 0), (0.024, 0.105, 0.2), "plastic", bevel=0.006)
            display(k, (-0.0128, 0, 0), 0.182, 0.088)
            for i in range(12):
                k.box((-0.0128, 0.048, -0.08 + i * 0.0145), (0.002, 0.005, 0.008), "led_green" if i < 5 else "led_red" if i < 9 else "led_blue", bevel=0)
        # Rear-view screen high in the middle and round vents.
        k.box((x - 0.02, y + 0.072, 0.0), (0.02, 0.07, 0.17), "plastic", bevel=0.006)
        display(k, (x - 0.0335, y + 0.0725, 0.0), 0.152, 0.056, "camera")
        k.cyl((x, y - 0.01, 0.0), (x - 0.01, y + 0.05, 0.0), 0.008, "anodised_black", n=12)
        for z in (zd + s * 0.2, -s * 0.2, -s * 0.44):
            f = 0.045 * (1 - (z / half) ** 2)
            p = (x - 0.034 - f, y - 0.046, z)
            k.lathe([(-0.008, 0.02), (-0.012, 0.028), (0.0, 0.031), (0.02, 0.031), (0.02, 0.024), (0.0, 0.022)], p, (1, 0, 0), "anodised_black", n=24)
            k.lathe([(0.004, 0), (0.004, 0.023)], p, (1, 0, 0), "dark", n=20)
        # Console: a folded carbon housing down to the tunnel.
        fl = q["floor"]
        a, b = np.array((x - 0.062, y - 0.085)), np.array((x - 0.175, y - 0.285))
        side = [tuple(a), tuple(b), (b[0] + 0.03, b[1] - 0.04), (x - 0.05, fl + 0.13), (x + 0.1, fl + 0.13), (x + 0.1, y - 0.095)]
        zc = -s * 0.02
        for e in (-0.112, 0.112):
            k.plate(side, "side", zc + e, 0.008, mat, bevel=0.002)
        k.loft([[(p[0], p[1], zc - 0.112), (p[0], p[1], zc + 0.112), (p[0] + 0.006, p[1] - 0.004, zc + 0.112), (p[0] + 0.006, p[1] - 0.004, zc - 0.112)] for p in side[:4]], mat, angle=20)
        g = math.degrees(math.atan2(a[0] - b[0], a[1] - b[1]))
        n = np.array((-math.cos(math.radians(g)), math.sin(math.radians(g))))
        p = (a + b) / 2 + n * 0.005
        switches(k, (p[0], p[1], zc), spec, -g)


def switches(k, p, spec, tilt=-38):
    """The centre switch panel: rocker keys, rotaries and guarded toggles."""
    x, y, z = p
    face = spec.get("panel", "carbon")
    with k.at(x, y, z, rz=tilt):
        k.plate(sh.rrect(-0.105, -0.1, 0.105, 0.1, 0.02), "front", 0, 0.008, face, bevel=0.002)
        i = 0
        for v in (0.068, 0.036, 0.004):
            for u in (-0.076, -0.0455, -0.015, 0.0155, 0.046, 0.0765):
                k.box((-0.007, v, u), (0.007, 0.022, 0.0225), "plastic", bevel=0.002)
                k.box((-0.0112, v + 0.005, u), (0.0008, 0.0035, 0.012), BUTTONS[(i * 5 + int(v * 100)) % 6], bevel=0)
                i += 1
        for u, m in ((-0.07, "anodised_red"), (-0.024, "anodised_blue"), (0.022, "gold")):
            k.lathe([(0, 0), (0, 0.0165), (0.004, 0.0165), (0.005, 0.0125), (0.018, 0.011), (0.019, 0)], (-0.004, -0.042, u), (-1, 0, 0), m, n=18)
            k.box((-0.0235, -0.036, u), (0.001, 0.009, 0.0025), "white", bevel=0)
        k.lathe([(0, 0), (0, 0.0165), (0.006, 0.0165), (0.016, 0.018), (0.02, 0.015), (0.02, 0)], (-0.004, -0.042, 0.072), (-1, 0, 0), "red", n=20)
        k.box((-0.006, -0.082, 0.0), (0.003, 0.012, 0.17), "yellow", bevel=0)


def pedals(c, spec):
    k = c.k
    q = c.lay["cockpit"]
    x, y, z = q["pedals"]
    with part(k, "cockpit"):
        k.box((x + 0.02, y - 0.012, z), (0.3, 0.012, 0.3), "alloy", bevel=0.003)
        for s in (-1, 1):
            k.box((x + 0.02, y - 0.002, z + s * 0.14), (0.3, 0.014, 0.012), "steel", bevel=0.002)
        for u, w, high, mat in ((0.095, 0.055, 0.2, "carbon"), (0.0, 0.08, 0.17, "alloy"), (-0.1, 0.06, 0.17, "alloy")):
            foot, top = np.array((x + 0.03, y + 0.012, z + u)), np.array((x - 0.005, y + high, z + u))
            k.tube([tuple(foot), tuple((foot + top) / 2 + np.array((0.012, 0, 0))), tuple(top)], [0.011, 0.0095, 0.009], "alloy", n=10)
            k.box(tuple(top + np.array((-0.008, -0.01, 0))), (0.007, 0.085, w), mat, bevel=0.003, rot=(0, 0, 14))
            for d in np.linspace(-0.026, 0.026, 4):
                k.box(tuple(top + np.array((-0.0125 - d * 0.25, -0.01 + d, 0))), (0.003, 0.004, w * 0.8), "rubber", bevel=0)
            k.cyl((foot[0], foot[1], foot[2] - 0.022), (foot[0], foot[1], foot[2] + 0.022), 0.012, "steel", n=14)
            if u < 0.05:
                k.cyl((x + 0.05, y + 0.055, z + u), (x + 0.16, y + 0.045, z + u), 0.0165, "anodised_black", n=18)
                k.cyl((x + 0.012, y + 0.058, z + u), (x + 0.05, y + 0.055, z + u), 0.005, "chrome", n=10)
                k.cyl((x + 0.12, y + 0.06, z + u), (x + 0.12, y + 0.1, z + u), 0.013, "plastic", n=14)
                braided(k, [(x + 0.16, y + 0.045, z + u), (x + 0.2, y + 0.05, z + u * 1.1), (x + 0.24, y + 0.1, z + u * 1.2)], 0.0045, "anodised_blue")
        k.box((x - 0.1, y + 0.005, z), (0.1, 0.035, 0.3), "alloy", bevel=0.006, rot=(0, 0, 16))


def boxes_gt(c, spec):
    """The passenger side: control units, extinguisher, looms and a driver's duct."""
    k = c.k
    q = c.lay["cockpit"]
    zs = -1 if q["z"] < 0 else 1
    zp = -zs * 0.38
    x, y = q["seatX"] - 0.08, q["floor"] - 0.03
    with part(k, "cockpit"):
        k.plate(sh.rrect(x - 0.12, zp - 0.2, x + 0.5, zp + 0.2, 0.03), "top", y + 0.008, 0.01, "carbon")
        for px, pz, size, mat in ((x + 0.36, zp + 0.08, (0.17, 0.045, 0.13), "alloy"), (x + 0.36, zp - 0.09, (0.15, 0.04, 0.12), "anodised_black"), (x + 0.16, zp + 0.1, (0.13, 0.035, 0.1), "anodised_blue")):
            k.box((px, y + 0.014 + size[1] / 2, pz), size, mat, bevel=0.005)
            for i in range(5):
                k.box((px - size[0] * 0.3 + i * size[0] * 0.15, y + 0.016 + size[1], pz), (0.004, 0.006, size[2] * 0.8), mat, bevel=0)
            for d in (-0.03, 0.03):
                plug(k, (px - size[0] / 2, y + 0.014 + size[1] / 2, pz + d), (-1, 0, 0), 0.0115, "alloy", tail=(px - size[0] / 2 - 0.09, y + 0.03, zp + d * 0.4))
        loom(k, [(x + 0.55, y + 0.05, zp - 0.17), (x + 0.3, y + 0.03, zp - 0.0), (x + 0.05, y + 0.032, zp - 0.02), (x - 0.12, y + 0.05, zp - 0.1), (x - 0.3, y + 0.2, zp - 0.16)], 0.0125, 0.055)
        loom(k, [(x + 0.2, y + 0.03, zp), (x + 0.05, y + 0.03, zp + 0.12), (x + 0.1, y + 0.05, zp + 0.2)], 0.008, 0.05)
        # Extinguisher lying across the car on two straps.
        a, b = (x - 0.02, y + 0.075, zp - 0.17), (x - 0.02, y + 0.075, zp + 0.13)
        k.lathe([(0, 0), (0.004, 0.035), (0.03, 0.057), (0.27, 0.057), (0.296, 0.04), (0.3, 0.017), (0.325, 0.017), (0.325, 0)], a, (0, 0, 1), "red", n=28)
        for z in (zp - 0.1, zp + 0.06):
            k.ring((x - 0.02, y + 0.075, z), (0, 0, 1), 0.0605, 0.0572, 0.022, "steel", n=28, bevel=0)
        k.fitting((x - 0.02, y + 0.075, zp + 0.16), np.array((0, 0, 1.0)), 0.008, "steel")
        k.tube([(x - 0.02, y + 0.075, zp + 0.175), (x + 0.0, y + 0.1, zp + 0.21), (x + 0.2, y + 0.05, zp + 0.215)], 0.005, "chrome", n=8)
        # Driver's cooling hose along the tunnel and up behind the seat.
        dx, dy, dz = q["dash"]
        k.hose([(dx + 0.04, dy - 0.2, -zs * 0.175), (dx - 0.12, y + 0.24, -zs * 0.16), (x + 0.2, y + 0.2, -zs * 0.12), (x - 0.06, y + 0.24, -zs * 0.11), (x - 0.17, y + 0.5, -zs * 0.1), (x - 0.15, y + 0.72, zs * 0.12)], 0.025, "rubber", ribs=0.012, n=12)
        # Brake bias and roll-bar levers on the tunnel.
        top = y + (0.23 if c.lay["layout"]["rearTransaxle"] else 0.18)
        for i, m in enumerate(("anodised_red", "anodised_blue")):
            k.lathe([(0, 0), (0, 0.019), (0.012, 0.019), (0.014, 0.015), (0.014, 0)], (x + 0.3 + i * 0.07, top, zs * 0.03), (0, 1, 0), m, n=20)


def door_net(c, spec):
    """The window net on the driver's side."""
    k = c.k
    q = c.lay["cockpit"]
    s = -1 if q["z"] < 0 else 1
    x = q["seatX"]
    x0, x1 = x - 0.24, x + 0.14
    y0, y1 = 0.7, min(0.98, c.top(x, 0.55) - 0.12)
    z0 = s * min(0.72, (c.side(x, 0.72) or 0.85) - 0.13)
    z1 = s * min(0.6, abs(z0) - 0.08)
    with part(k, "cockpit"):
        P = lambda f, g: (x0 + (x1 - x0) * f, y0 + (y1 - y0) * g, z0 + (z1 - z0) * g)
        for f in np.linspace(0, 1, 5):
            k.tube([P(f, 0), P(f, 1)], 0.01, "fabric", n=4, squash=0.2, smooth=False)
        for g in np.linspace(0, 1, 4):
            k.tube([P(0, g), P(1, g)], 0.01, "fabric", n=4, squash=0.2, smooth=False)
        k.box(P(1.0, 0.0), (0.03, 0.05, 0.012), "steel", bevel=0.003)


def cockpit_proto(c, spec):
    """The prototype's cell: display on the column, side pods of switches, a
    second seat's space filled with boxes, and lines along the floor."""
    k = c.k
    q = c.lay["cockpit"]
    x, y, z = q["dash"]
    fl = q["floor"]
    px = q["seatX"] - 0.08
    boxed = c.lay["hybrid"] is not None  # the battery rides beside the driver
    with part(k, "cockpit"):
        # Shroud under the screen with a camera display.
        rings = []
        w = 0.36
        for u in np.linspace(-1, 1, 11):
            zz = u * w
            top = min(y + 0.03, c.top(x + 0.02, abs(zz)) - 0.06)
            rings.append([(a, b, zz) for a, b in ((x + 0.15, top - 0.05), (x + 0.02, top), (x - 0.04, top - 0.012), (x - 0.045, top - 0.05), (x - 0.01, top - 0.1), (x + 0.15, top - 0.11))])
        k.loft(rings, "carbon", sub=2, angle=50)
        top = min(y + 0.03, c.top(x + 0.02, 0.05) - 0.06)
        k.mark("cockpit", "display", (x - 0.072, top - 0.02, z + 0.05))
        with k.at(x - 0.06, top - 0.03, z, rz=-10):
            k.box((0, 0, 0), (0.022, 0.085, 0.16), "plastic", bevel=0.005)
            display(k, (-0.0118, 0, 0), 0.143, 0.07)
        s = -1 if z > 0 else 1
        with k.at(x - 0.05, top - 0.035, s * 0.2, rz=-10, ry=s * -14):
            k.box((0, 0, 0), (0.018, 0.08, 0.14), "plastic", bevel=0.005)
            display(k, (-0.0098, 0, 0), 0.126, 0.066, "camera")
        switches(k, (q["wheel"][0] + 0.04, fl + 0.32, s * 0.27), spec)
        # Boxes and looms on the empty side, extinguisher in front of them.
        zz = s * 0.275
        for bx, by, size, m in (((px + 0.34, 0.03, (0.13, 0.06, 0.15), "alloy"),) if boxed else ((px + 0.16, 0.03, (0.2, 0.07, 0.17), "alloy"), (px - 0.06, 0.03, (0.18, 0.06, 0.16), "anodised_black"), (px + 0.05, 0.11, (0.16, 0.05, 0.13), "carbon"))):
            k.box((bx, fl + by, zz), size, m, bevel=0.006)
            for i in range(4):
                k.box((bx - size[0] * 0.3 + i * size[0] * 0.2, fl + by + size[1] / 2 + 0.003, zz), (0.004, 0.006, size[2] * 0.8), m, bevel=0)
            for d in (-0.035, 0.035):
                plug(k, (bx + size[0] / 2, fl + by, zz + d), (1, 0, 0), 0.0115, "alloy", tail=(bx + size[0] / 2 + 0.05, fl, zz + d * 0.5))
        loom(k, [(px - 0.2, fl + 0.06, s * 0.17), (px + 0.1, fl + 0.0, s * 0.17), (px + 0.4, fl + 0.0, s * 0.18), (x - 0.02, fl + 0.05, s * 0.22)], 0.011, 0.055)
        a = (px + (0.43 if boxed else 0.36), fl + 0.045, zz)
        k.lathe([(0, 0), (0.004, 0.03), (0.025, 0.05), (0.24, 0.05), (0.262, 0.034), (0.266, 0.015), (0.285, 0.015), (0.285, 0)], a, (1, 0, 0), "red", n=26)
        k.ring((a[0] + 0.09, a[1], zz), (1, 0, 0), 0.053, 0.0502, 0.02, "steel", n=26, bevel=0)
        # Knee and side pads beside the driver.
        for side in (1, -1):
            k.box((q["wheel"][0] - 0.02, fl + 0.24, z + side * 0.225), (0.22, 0.1, 0.026), "fabric", bevel=0.011, segments=3)


def cockpit(c, spec):
    seat(c, spec)
    wheel(c, spec)
    pedals(c, spec)
    if c.gt:
        dash_gt(c, spec)
        boxes_gt(c, spec)
        if spec.get("net", True):
            door_net(c, spec)
    else:
        cockpit_proto(c, spec)
