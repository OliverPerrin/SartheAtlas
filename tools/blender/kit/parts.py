"""Things bolted to the body that many cars share. Positions are car stations:
(s from the nose, y up, z out). Everything on the right is mirrored."""
import math

import numpy as np

from . import shapes2d as sh
from .surface import catmull, pchip


def _curve(keys):
    keys = sorted(keys)
    return pchip([k[0] for k in keys], [k[1] for k in keys])


def airfoil(chord, thick=0.1, camber=0.06, n=14, te=0.004):
    """An inverted section (lift points down): (x back from the nose, y) loop."""
    xs = [(1 - math.cos(math.pi * i / n)) / 2 for i in range(n + 1)]
    yt = [5 * thick * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x**3 - 0.1036 * x**4) + te / chord / 2 * x for x in xs]
    yc = [-4 * camber * x * (1 - x) for x in xs]
    top = [(x * chord, (c + t) * chord) for x, c, t in zip(xs, yc, yt)]
    low = [(x * chord, (c - t) * chord) for x, c, t in zip(xs, yc, yt)]
    return top + low[::-1][:-1]


def blade(b, span, material="carbon", part="wing", n=14, thick=0.1, camber=0.06, mirror=True, sub=6):
    """A wing element. span = [(z, s, y, chord, angle)] from the centre out;
    s, y is the leading edge, angle in degrees nose down."""
    rings = []
    for z, s, y, chord, angle in span:
        a = math.radians(angle)
        ring = []
        for u, v in airfoil(chord, thick, camber, n):
            ring.append(b.xyz(s + u * math.cos(a) - v * math.sin(a), y + u * math.sin(a) + v * math.cos(a), z))
        rings.append(ring)
    b.kit.loft(rings, material, part=part, sub=sub if len(rings) > 2 else 0, mirror=mirror, angle=50)


def panel(b, poly, z, thick=0.006, material="carbon", part="wing", bend=None, bevel=0.0015, mirror=True):
    """A vertical plate in side view: [(s, y)], standing at z. bend(s, y) adds to z."""
    pts = [(b.L / 2 - s, y) for s, y in poly]
    b.kit.plate(pts, "side", z, thick, material, part=part, mirror=mirror, bevel=bevel, bend=(lambda u, v: bend(b.L / 2 - u, v)) if bend else None)


def shelf(b, poly, y, thick=0.006, material="carbon", part="floor", bend=None, bevel=0.0015, mirror=True):
    """A horizontal plate in plan: [(s, z)], at height y. bend(s, z) adds to y."""
    pts = [(b.L / 2 - s, z) for s, z in poly]
    b.kit.plate(pts, "top", y, thick, material, part=part, mirror=mirror, bevel=bevel, bend=(lambda u, v: bend(b.L / 2 - u, v)) if bend else None)


def outline_band(b, s0, s1, out=0.0, back=0.1):
    """Plan polygon of a strip that follows the body outline between two
    stations (or nose-face keys): out beyond it on the outside, back inside."""
    o = b.surface.o
    w0, w1 = o.key(s0), o.key(s1)
    w = np.linspace(w0, w1, max(8, int((w1 - w0) / 0.03)))
    fs = lambda f: (lambda q: float(f(q)) if callable(f) else f)
    fo, fb = fs(out), fs(back)
    a, c = [], []
    for q in w:
        i = int(np.clip(round(q / o.step), 0, len(o.w) - 1))
        t = (q - w0) / (w1 - w0)
        a.append((float(o.s[i] - o.ns[i] * fo(t)), float(max(0, o.z[i] - o.nz[i] * fo(t)))))
        c.append((float(o.s[i] + o.ns[i] * fb(t)), float(max(0, o.z[i] + o.nz[i] * fb(t)))))
    return a + c[::-1]


def splitter(b, end, y=0.075, out=0.05, back=0.3, thick=0.018, rise=None, material="carbon", trim=None, start=("f", 0.0)):
    """The front blade, following the nose outline from the centre to station end."""
    shelf(b, outline_band(b, start, end, out, back), y, thick, material, bend=rise, bevel=0.005)
    if trim:
        shelf(b, outline_band(b, start, end, (lambda t: (out(t) if callable(out) else out) + 0.003), (lambda t: -(out(t) if callable(out) else out) + 0.035)), y + 0.0005, thick + 0.002, trim, bend=rise, bevel=0.005)


def canard(b, keys, out=0.055, thick=0.004, lift=0.015, material="carbon", part="body", sink=0.01):
    """A dive plane along the flank: keys = [(s, y)], front to back."""
    line = catmull(keys, 6)
    rings = []
    n = len(line)
    for i, (s, y) in enumerate(line):
        h = b.hit("side", s, y)
        z = h[0][2] if h else 0.9
        t = i / (n - 1)
        w = out * (math.sin(min(1, t * 1.9) * math.pi / 2) ** 0.7) * (0.6 + 0.4 * min(1, (1 - t) * 6)) + 0.002
        rings.append([b.xyz(s, y - thick / 2, z - sink), b.xyz(s, y + thick / 2, z - sink), b.xyz(s, y + thick / 2 + lift * 0.3, z + w * 0.8), b.xyz(s, y + thick / 2 + lift, z + w), b.xyz(s, y - thick / 2 + lift, z + w + thick * 0.4), b.xyz(s, y - thick / 2 + lift * 0.2, z + w * 0.8)])
    b.kit.loft(rings, material, part=part, mirror=True, angle=30)


def skirt(b, s0, s1, out, y=(0.045, 0.1), top=0.17, inner=0.05, material="carbon", blend="shell", part="floor", ends=0.12):
    """The sill: painted flare from the flank to a floor blade. out = half width keys."""
    zf = _curve(out)
    n = max(8, int((s1 - s0) / 0.12))
    rings = []
    for i in range(n + 1):
        s = s0 + (s1 - s0) * i / n
        z = float(zf(s))
        h = b.hit("side", s, top)
        zt = h[0][2] if h else z - 0.05
        rings.append([b.xyz(s, top, zt - 0.004), b.xyz(s, (top + y[1]) / 2 + 0.012, (zt + z) / 2 - 0.012), b.xyz(s, y[1] + 0.012, z - 0.006), b.xyz(s, y[1], z), b.xyz(s, y[1] - 0.006, z - 0.004), b.xyz(s, y[1] - 0.006, zt - 0.1)])
    if blend:
        b.kit.loft(rings, blend, part=part, mirror=True, angle=30, caps=True)
    pts = [(s0 + 0.0, zf(s0) - ends)] + [(s0 + (s1 - s0) * i / n, float(zf(s0 + (s1 - s0) * i / n)) + 0.004) for i in range(n + 1)] + [(s1, zf(s1) - ends)]
    pts = [(float(a), float(c)) for a, c in pts]
    shelf(b, pts, (y[0] + y[1]) / 2 - 0.005, 0.022, material, part=part, bevel=0.005)


def floor(b, s0, s1, half, y=0.05, thick=0.02, material="carbon"):
    """The flat bottom, front wheel to rear wheel; half = [(s, z)] keys."""
    zf = _curve(half)
    n = 24
    pts = [(s0, 0)] + [(s0 + (s1 - s0) * i / n, float(zf(s0 + (s1 - s0) * i / n))) for i in range(n + 1)] + [(s1, 0)]
    shelf(b, pts, y, thick, material)


def diffuser(b, s0, s1, half, y0=0.05, y1=0.2, strakes=(0.18, 0.38), depth=None, material="carbon", power=1.5, endplate=True, lip=0.012):
    """The rising tunnel under the tail with its strakes."""
    n = 12
    line = [(s0 + (s1 - s0) * i / n, y0 + (y1 - y0) * (i / n) ** power) for i in range(n + 1)]
    rings = [[b.xyz(s, y, 0), b.xyz(s, y, half), b.xyz(s, y + lip, half), b.xyz(s, y + lip, 0)] for s, y in line]
    b.kit.loft(rings, material, part="floor", mirror=True, angle=30)
    bottom = lambda s: 0.045 if depth is None else depth
    for z in list(strakes) + ([half] if endplate else []):
        poly = line + [(s1 + 0.01, y1), (s1 + 0.01, max(bottom(s1), y1 - 0.16)), (s0 + (s1 - s0) * 0.35, bottom(s0))]
        panel(b, poly, z, 0.006, material, part="floor")


def mirror(b, c, size, root, material="shell", glass=True, stalk="carbon", power=2.8, rot=(0, 0, 0), taper=0.0, lower=None):
    """Door mirror: housing with a recessed glass at the back, on a stalk from root."""
    k = b.kit
    (s, y, z), (l, h, w) = c, size
    k.pod(b.xyz(s, y, z), (l, h, w), material, power=power, n=22, mirror=True, rot=rot, taper=taper)
    if glass:
        k.pod(b.xyz(s + l * 0.36, y, z), (l * 0.33, h * 0.88, w * 0.9), "dark", power=4, n=16, mirror=True, rot=rot)
        k.pod(b.xyz(s + l * 0.42, y, z), (l * 0.25, h * 0.8, w * 0.83), "chrome", power=5, n=16, mirror=True, rot=rot)
    if lower:
        k.pod(b.xyz(s - l * 0.03, y - h * 0.3, z), (l * 0.98, h * 0.42, w * 0.99), lower, power=power, n=20, mirror=True, rot=rot)
    if stalk:
        r = np.array(root)
        e = np.array((s, y - h * 0.3, z - w * 0.25))
        m = (r + e) / 2 + np.array((0.0, 0.01, 0.0))
        for ds in (-0.018, 0.018):
            k.tube([b.xyz(r[0] + ds * 2, r[1], r[2]), b.xyz(m[0] + ds * 1.4, m[1], m[2]), b.xyz(e[0] + ds, e[1], e[2])], 0.011, stalk, n=8, squash=0.6, mirror=True)


def wiper(b, base, length, material="trim", z=0.0, blade_len=0.42, both=False):
    """A single central arm lying up the screen from station base."""
    k = b.kit
    pts = []
    for i in range(6):
        s = base + length * i / 5
        h = b.hit("top", s, max(0.004, z))
        if h:
            pts.append((s, h[0][1] + 0.022 - 0.01 * i / 5))
    k.cyl(b.xyz(pts[0][0], pts[0][1] - 0.03, z), b.xyz(pts[0][0], pts[0][1] + 0.012, z), 0.018, material, n=16)
    k.tube([b.xyz(s, y, z) for s, y in pts], [0.011, 0.01, 0.008, 0.007, 0.006, 0.006], material, n=8)
    k.tube([b.xyz(s, y - 0.012, z + 0.006) for s, y in pts[1:]], 0.0045, "rubber", n=6)


def aerial(b, s, height=0.2, z=0.0, r=0.0035, puck=True):
    h = b.hit("top", s, max(0.004, z))
    y = h[0][1]
    if puck:
        b.kit.lathe([(-0.004, 0.0), (-0.004, 0.02), (0.006, 0.018), (0.012, 0.008), (0.012, 0)], b.xyz(s, y, z), (0, 1, 0), "trim", n=18)
    b.kit.tube([b.xyz(s, y, z), b.xyz(s, y + height * 0.95, z), b.xyz(s + 0.004, y + height, z)], [r, r * 0.6, r * 0.5], "trim", n=6, smooth=False)


def dome(b, s, z=0.0, r=0.035, h=0.018, material="plastic", mirror=False):
    hit = b.hit("top", s, max(0.004, z))
    b.kit.lathe([(-0.006, 0), (-0.006, r), (h * 0.4, r * 0.94), (h * 0.85, r * 0.6), (h, 0)], b.xyz(s, hit[0][1], z), (0, 1, 0), material, n=22, mirror=mirror)


def tow_strap(b, s, y, z, length=0.09, look=1, material="red", mirror=False):
    """A fabric towing loop: look 1 forward, -1 rearward."""
    d = -look
    pts = [b.xyz(s, y, z - 0.02), b.xyz(s + d * length * 0.8, y - 0.01, z - 0.018), b.xyz(s + d * length, y - 0.012, z), b.xyz(s + d * length * 0.8, y - 0.01, z + 0.018), b.xyz(s, y, z + 0.02)]
    b.kit.tube(pts, 0.012, material, n=8, squash=0.25, mirror=mirror)


def rain_light(b, s, y, z=0.0, w=0.11, h=0.07, rows=(4, 3, 4), look=1):
    """The FIA rear light: a box of LEDs."""
    k = b.kit
    k.box(b.xyz(s, y, z), (0.03, h, w), "lamp_black", bevel=0.004, part="lights")
    for i, n in enumerate(rows):
        v = y + h * 0.32 - i * h * 0.64 / max(1, len(rows) - 1)
        for j in range(n):
            u = z + (j - (n - 1) / 2) * w * 0.8 / max(rows)
            k.lathe([(0, 0.0), (0, 0.0088), (0.002, 0.0088), (0.004, 0.006), (0.0045, 0)], b.xyz(s + 0.015, v, u), (-1, 0, 0), "lamp_rear", n=10, part="lights")


def exhaust(b, s0, s1, y, z, r=0.045, wall=0.003, material="titanium", rise=0.0, mirror=True, part="engine"):
    """An open pipe end, dark inside. The engine's pipes are led to it."""
    b.exhausts.append((s0, y, z, r))
    a, c = b.xyz(s0, y, z), b.xyz(s1, y + rise, z)
    axis = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    h = math.dist(a, c)
    b.kit.lathe([(0, r), (h - 0.006, r), (h, r - wall * 0.4), (h, r - wall), (h - 0.012, r - wall * 1.4), (0.0, r - wall * 1.4)], a, axis, material, n=28, part=part, mirror=mirror)
    b.kit.lathe([(h * 0.3, 0), (h * 0.3, r - wall)], a, axis, "dark", n=20, part=part, mirror=mirror)


def slats(b, view, poly, count, material="shell", depth=0.012, width=0.5, turn=25, part=None, along="v"):
    """Louvres across an opening already cut: blades inset by depth, tilted."""
    view = b._view(view)
    us, vs = [p[0] for p in poly], [p[1] for p in poly]
    lo, hi = (min(vs), max(vs)) if along == "v" else (min(us), max(us))
    pitch = (hi - lo) / count
    for i in range(count):
        a, c = lo + pitch * (i + 0.5 - width / 2), lo + pitch * (i + 0.5 + width / 2)
        strip = [(-9, a), (9, a), (9, c), (-9, c)] if along == "v" else [(a, -9), (c, -9), (c, 9), (a, 9)]
        bm = b.patch(view, sh.inset(poly, 0.002))
        bm = b.trim_mesh(bm, view, strip, (-9, 9))
        if not bm.faces:
            bm.free()
            continue
        d = view.look
        mid = (a + c) / 2
        t = math.tan(math.radians(turn))
        for v in bm.verts:
            u, w = view.coords(v.co)
            q = w if along == "v" else u
            v.co += d * (depth + (q - mid) * t)
        solid = b.thicken(bm, d * 0.004)
        b.kit.add(solid, material, part, mirror=True, angle=30)


def swan_neck(b, front, rear, z, width=0.045, thick=0.012, part="wing", material="carbon"):
    for line in (front, rear):
        if line:
            panel(b, sh.stroke(catmull(line, 6).tolist(), width), z, thick, material, part=part, bevel=0.003)


def hoop(b, outer, holes, z, thick=0.012, part="wing", material="carbon"):
    """A plate with holes, drawn in side view (wing pylons)."""
    import bpy

    k = b.kit
    pts = [(b.L / 2 - s, y) for s, y in outer]
    obj = k.plate(pts, "side", z, thick, material, part=part, mirror=True, bevel=0)
    from .build import _boolean

    for hole in holes:
        view = b.views["side"]
        me = _boolean(obj.data, b._prism(view, hole, (z - 0.2, z + 0.2)), "DIFFERENCE")
        old = obj.data
        obj.data = me
        bpy.data.meshes.remove(old)
    obj.data.materials.clear()
    obj.data.set_sharp_from_angle(angle=math.radians(30))


def led_block(b, frame, u, v, w, h, depth, material="lamp_front", part="lights"):
    """A projector module set in a lamp: black body, chrome bezel, lit lens."""
    k = b.kit
    k.add(_box_on(frame, u, v, w * 1.25, h * 1.35, depth + 0.012, 0.024), "lamp_black", part, mirror=True, angle=40)
    k.add(_box_on(frame, u, v, w * 1.08, h * 1.12, depth + 0.004, 0.012), "chrome", part, mirror=True, angle=40)
    k.add(_box_on(frame, u, v, w, h, depth, 0.01), material, part, mirror=True, angle=40)


def _box_on(frame, u, v, w, h, depth, thick):
    import bmesh

    bm = bmesh.new()
    poly = sh.rrect(u - w / 2, v - h / 2, u + w / 2, v + h / 2, min(w, h) * 0.25, 3)
    a = [bm.verts.new(frame.point(p, q, depth)) for p, q in poly]
    c = [bm.verts.new(frame.point(p, q, depth + thick)) for p, q in poly]
    n = len(poly)
    for i in range(n):
        bm.faces.new([a[i], a[(i + 1) % n], c[(i + 1) % n], c[i]])
    bm.faces.new(a)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # An open box: outward is away from the look direction at the front face.
    bm.normal_update()
    f = [f for f in bm.faces if len(f.verts) == n][0]
    if f.normal.dot(frame.look) > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.normal_update()  # new faces have no normal, and concave ones need it
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    return bm


def filler(b, s, y, r, material="alloy", mirror=True, side=1):
    """A flush coupling in the flank: collar, dark throat and centre cap.
    With mirror False, side -1 puts it on the left."""
    (hs, hy, hz), n = b.hit("side", s, y)
    a = (-n[0], n[1], n[2] * side)
    p = b.xyz(s, y, hz * side)
    k = b.kit
    k.lathe([(-0.01, r * 0.72), (0.002, r * 0.74), (0.005, r * 0.8), (0.005, r * 0.95), (0.001, r)], p, a, material, n=28, mirror=mirror)
    k.lathe([(0.0005, 0), (0.0005, r * 0.74)], p, a, "dark", n=24, mirror=mirror)
    k.lathe([(0.001, r * 0.45), (0.004, r * 0.4), (0.004, 0)], p, a, "steel", n=20, mirror=mirror)


def led_dots(b, frame, points, r=0.012, material="lamp_front", depth=0.0, bezel=True, part="lights"):
    """Round LED modules on a lamp's inner face, each looking out of the frame."""
    look = frame.look
    a = (-look.x, -look.z, look.y)
    for u, v in points:
        h = b.hit(frame, u, v)
        if not h:
            continue
        s, y, z = h[0]
        p = np.array(b.xyz(s, y, z)) - np.array(a) * depth
        if bezel:
            b.kit.lathe([(-0.012, r * 1.35), (0.002, r * 1.35), (0.002, r * 1.05), (-0.002, r)], tuple(p), a, "chrome", n=14, part=part, mirror=True)
        b.kit.lathe([(-0.002, r), (0.001, r * 0.7), (0.002, 0)], tuple(p), a, material, n=12, part=part, mirror=True)


def spine(b, keys, material="carbon", part="body", n=7, power=2.4, sub=5):
    """An engine cover ridge standing on the body: keys = [(s, half width at the
    base, base height, top height)], nose to tail. Its section is a soft arch."""
    rings = []
    for s, half, base, top in keys:
        ring = []
        for i in range(n + 1):
            t = math.pi / 2 * i / n
            ring.append(b.xyz(s, base + (top - base) * math.sin(t) ** (2 / power), half * math.cos(t) ** (2 / power)))
        rings.append(ring)
    b.kit.loft(rings, material, caps=True, closed_ring=False, sub=sub, part=part, mirror=True, angle=40)


def rail(b, s0, s1, z, r=0.009, lift=0.02, material="trim", n=5):
    """A bar standing just off the roof, front to back."""
    pts = []
    for i in range(n + 1):
        s = s0 + (s1 - s0) * i / n
        pts.append(b.xyz(s, b.top(s, z) + (lift if 0 < i < n else 0.0), z))
    b.kit.tube(pts, r, material, n=8, mirror=True)


def ramp(b, outline, s0, s1, d0, d1, material="carbon"):
    """The closed front of a hole over a wheel, seen in plan: a floor that falls
    from depth d0 at station s0 to d1 at s1 and stops there."""
    depth = lambda s: d0 + (d1 - d0) * max(0.0, min(1.0, (s - s0) / (s1 - s0)))
    bm = b.trim_mesh(b.patch("top", outline), "top", [(s0 - 0.1, 0), (s1, 0), (s1, 1.2), (s0 - 0.1, 1.2)], (-9, 9))
    for v in bm.verts:
        v.co.z -= depth(b.views["top"].coords(v.co)[0])
    b.kit.add(bm, material, mirror=True, angle=40)
