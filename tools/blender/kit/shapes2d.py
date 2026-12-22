"""Outlines in a view plane: plain lists of (u, v) points in metres."""
import math


def area(poly):
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))


def ccw(poly):
    return list(poly) if area(poly) > 0 else list(poly)[::-1]


def rounded(poly, r=0.02, n=4):
    """Rounds the corners of a polygon. r is one radius or one per corner."""
    poly = [tuple(p) for p in poly]
    rs = r if isinstance(r, (list, tuple)) else [r] * len(poly)
    out = []
    for i, p in enumerate(poly):
        a, b, rad = poly[i - 1], poly[(i + 1) % len(poly)], rs[i]
        va, vb = (a[0] - p[0], a[1] - p[1]), (b[0] - p[0], b[1] - p[1])
        la, lb = math.hypot(*va) or 1e-9, math.hypot(*vb) or 1e-9
        ua, ub = (va[0] / la, va[1] / la), (vb[0] / lb, vb[1] / lb)
        cosine = max(-1, min(1, ua[0] * ub[0] + ua[1] * ub[1]))
        half = math.acos(cosine) / 2
        if rad <= 1e-6 or half > 1.5 or half < 0.02:
            out.append(p)
            continue
        cut = min(rad / math.tan(half), la * 0.49, lb * 0.49)
        p0 = (p[0] + ua[0] * cut, p[1] + ua[1] * cut)
        p1 = (p[0] + ub[0] * cut, p[1] + ub[1] * cut)
        for k in range(n + 1):
            t = k / n
            out.append(tuple((1 - t) ** 2 * p0[c] + 2 * t * (1 - t) * p[c] + t * t * p1[c] for c in (0, 1)))
    return out


def rrect(u0, v0, u1, v1, r=0.02, n=4):
    return rounded([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], r, n)


def oval(cu, cv, ru, rv, n=28, turn=0.0):
    c, k = math.cos(turn), math.sin(turn)
    pts = [(ru * math.cos(2 * math.pi * i / n), rv * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return [(cu + x * c - y * k, cv + x * k + y * c) for x, y in pts]


def arc(cu, cv, r, a0, a1, n=24):
    """Points on a circle from angle a0 to a1 in degrees."""
    return [(cu + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cv + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def smooth(poly, per=8, closed=True):
    """A closed (or open) Catmull-Rom curve through the points."""
    from .surface import catmull

    pts = [tuple(p) for p in poly]
    if not closed:
        return [tuple(p) for p in catmull(pts, per)]
    n = len(pts)
    line = catmull([pts[-2], pts[-1]] + pts + [pts[0], pts[1]], per)
    return [tuple(p) for p in line[2 * per : (2 + n) * per]]


def inset(poly, d):
    """Moves every edge inward by d (outward when negative), mitred."""
    p = ccw(poly)
    clean = [q for i, q in enumerate(p) if math.hypot(q[0] - p[i - 1][0], q[1] - p[i - 1][1]) > 1e-6]
    n = len(clean)
    out = []
    for i in range(n):
        a, b, c = clean[i - 1], clean[i], clean[(i + 1) % n]
        e0, e1 = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        l0, l1 = math.hypot(*e0), math.hypot(*e1)
        n0, n1 = (-e0[1] / l0, e0[0] / l0), (-e1[1] / l1, e1[0] / l1)
        m = (n0[0] + n1[0], n0[1] + n1[1])
        k = m[0] * n0[0] + m[1] * n0[1]
        k = d / max(0.35, k)
        out.append((b[0] + m[0] * k, b[1] + m[1] * k))
    return out


def stroke(points, width=0.006, closed=False):
    """A polyline drawn with a pen of the given width, as one polygon."""
    pts = [tuple(p) for p in points]
    n = len(pts)

    def offset(sign):
        out = []
        for i in range(n):
            a = pts[i - 1] if i or closed else None
            c = pts[(i + 1) % n] if i < n - 1 or closed else None
            dirs = []
            for p, q in ((a, pts[i]), (pts[i], c)):
                if p is None or q is None:
                    continue
                d = (q[0] - p[0], q[1] - p[1])
                length = math.hypot(*d) or 1e-9
                dirs.append((-d[1] / length, d[0] / length))
            m = (sum(d[0] for d in dirs), sum(d[1] for d in dirs))
            k = m[0] * dirs[0][0] + m[1] * dirs[0][1]
            w = sign * width / 2 / max(0.4, k)
            out.append((pts[i][0] + m[0] * w, pts[i][1] + m[1] * w))
        return out

    return offset(1) + offset(-1)[::-1]


def move(poly, du=0, dv=0, scale=1.0, turn=0.0):
    c, k = math.cos(math.radians(turn)) * scale, math.sin(math.radians(turn)) * scale
    return [(du + u * c - v * k, dv + u * k + v * c) for u, v in poly]


def along(points, n):
    """n points evenly spaced along a polyline."""
    d = [0.0]
    for a, b in zip(points, points[1:]):
        d.append(d[-1] + math.dist(a, b))
    out = []
    for i in range(n):
        t = d[-1] * i / max(1, n - 1)
        k = 0
        while k < len(d) - 2 and d[k + 1] < t:
            k += 1
        f = (t - d[k]) / max(1e-9, d[k + 1] - d[k])
        out.append(tuple(points[k][c] + (points[k + 1][c] - points[k][c]) * f for c in range(len(points[0]))))
    return out


def sym(half):
    """A half outline given from the centreline outward and back to it, made whole.
    Only the right half of the body exists, so running past z = 0 is enough."""
    first, last = half[0], half[-1]
    axis = 1 if abs(first[1]) < 1e-9 and abs(last[1]) < 1e-9 and not (abs(first[0]) < 1e-9 and abs(last[0]) < 1e-9) else 0
    ext = lambda p: (p[0], -0.05) if axis else (-0.05, p[1])
    return [ext(first)] + list(half) + [ext(last)]


def half_smooth(points, per=5):
    """Smooths an open half outline between its two centreline ends."""
    from .surface import catmull as _catmull

    mirrored = [(a, -z) for a, z in points[1:3]][::-1]
    tail = [(a, -z) for a, z in points[-3:-1]][::-1]
    line = [tuple(p) for p in _catmull(mirrored + list(points) + tail, per)]
    i0, i1 = 2 * per, (len(points) + 1) * per
    return [(s, max(0.0, z)) for s, z in line[i0 : i1 + 1]]


def through(points, per=5):
    """A smooth open line through the points."""
    from .surface import catmull as _catmull

    return [tuple(float(v) for v in p) for p in _catmull(points, per)]
