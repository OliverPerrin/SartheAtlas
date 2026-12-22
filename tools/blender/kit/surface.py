"""Curves and the body surface: pure numpy, no Blender types.

A car body is described the way it is drawn: a plan outline, and rows that run
round it. Below the shoulder every row is an inset from the outline at some
height, so bumpers, corners and flanks are one continuous band from the middle
of the nose, along the side, to the middle of the tail. Above the shoulder the
rows are heights and half-widths at a station, up to the centreline.

All coordinates are metres: s runs from the nose to the tail, y up from the
ground and z out from the centreline. Only the right half is built.
"""
import numpy as np


def pchip(xs, ys):
    """Monotone cubic through the keys, flat beyond the ends."""
    xs = np.asarray(xs, float)
    ys = np.asarray(ys, float)
    n = len(xs)
    if n == 1:
        return lambda q: np.full_like(np.asarray(q, float), ys[0])
    h = np.diff(xs)
    d = np.diff(ys) / np.maximum(h, 1e-9)
    m = np.zeros(n)
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(q):
        q = np.clip(np.asarray(q, float), xs[0], xs[-1])
        i = np.clip(np.searchsorted(xs, q, side="right") - 1, 0, n - 2)
        t = (q - xs[i]) / h[i]
        t2, t3 = t * t, t * t * t
        return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i] + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * m[i + 1]

    return f


def curve(keys, sort=True):
    """A function through (x, value) keys. A key may be a bare number: constant."""
    if isinstance(keys, (int, float)):
        keys = [(0.0, keys)]
    if sort:
        keys = sorted(keys)
    return pchip([k[0] for k in keys], [k[1] for k in keys])


def gauss(values, sigma, step, reflect=True):
    """Smooths a uniformly sampled curve; ends are extended by odd reflection."""
    if sigma <= 0:
        return values
    r = int(np.ceil(3 * sigma / step))
    if r < 1:
        return values
    r = min(r, len(values) - 1)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) * step / sigma) ** 2)
    k /= k.sum()
    head = 2 * values[0] - values[r:0:-1]
    tail = 2 * values[-1] - values[-2 : -r - 2 : -1]
    return np.convolve(np.concatenate([head, values, tail]), k, "valid")


def catmull(points, per=24, alpha=0.5):
    """Centripetal Catmull-Rom through points (any dimension), as a polyline."""
    p = np.asarray(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        t0 = 0.0
        t1 = t0 + max(1e-6, np.linalg.norm(p1 - p0)) ** alpha
        t2 = t1 + max(1e-6, np.linalg.norm(p2 - p1)) ** alpha
        t3 = t2 + max(1e-6, np.linalg.norm(p3 - p2)) ** alpha
        t = np.linspace(t1, t2, per, endpoint=False)[:, None]
        a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
        a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
        a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
        b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
        b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
        out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out.append(p[-2][None, :])
    return np.vstack(out)


class Outline:
    """The plan outline, from the middle of the nose to the middle of the tail."""

    STEP = 0.004

    def __init__(self, points, sigma=0.012):
        pts = [tuple(p) for p in points]
        # Mirror the first and last legs so the ends meet the centreline square.
        head = [(s, -z) for s, z in pts[1:3]][::-1]
        tail = [(s, -z) for s, z in pts[-3:-1]][::-1]
        line = catmull(head + pts + tail, 40)
        i0 = int(np.argmin(np.hypot(line[:, 0] - pts[0][0], line[:, 1] - pts[0][1])))
        i1 = int(np.argmin(np.hypot(line[:, 0] - pts[-1][0], line[:, 1] - pts[-1][1])))
        line = line[i0 : i1 + 1]
        w = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
        n = int(np.ceil(w[-1] / self.STEP)) + 1
        self.w = np.linspace(0, w[-1], n)
        self.step = self.w[1]
        s = np.interp(self.w, w, line[:, 0])
        z = np.interp(self.w, w, line[:, 1])
        self.s = gauss(s, sigma, self.step)
        self.z = np.maximum(0, gauss(z, sigma, self.step))
        self.z[0] = self.z[-1] = 0
        ds, dz = np.gradient(self.s), np.gradient(self.z)
        length = np.maximum(1e-9, np.hypot(ds, dz))
        # Inward: turn the direction of travel toward the car.
        self.ns, self.nz = gauss(dz / length, 0.02, self.step), gauss(-ds / length, 0.02, self.step)
        self.ns[0], self.nz[0] = 1, 0
        self.ns[-1], self.nz[-1] = -1, 0
        self.length = self.w[-1]
        self.widest = int(np.argmax(self.z))

    def key(self, k):
        """Arc length of a key: a station s, ("f", z) on the nose or ("r", z) on the tail."""
        if isinstance(k, (int, float)):
            mid = np.where(self.z > 0.55 * self.z.max())[0]
            lo, hi = mid[0], mid[-1]
            seg = np.maximum.accumulate(self.s[lo : hi + 1])
            if k <= seg[0]:
                return self.w[lo]
            if k >= seg[-1]:
                return self.w[hi]
            return float(np.interp(k, seg, self.w[lo : hi + 1]))
        end, z = k
        if end == "f":
            i = int(np.argmax(self.z >= min(z, self.z.max() - 1e-4)))
            return self.w[i]
        i = len(self.z) - 1 - int(np.argmax(self.z[::-1] >= min(z, self.z.max() - 1e-4)))
        return self.w[i]

    def curve(self, keys, sigma=0.03):
        """Values along the outline through keys, smoothed; sampled at self.w."""
        if isinstance(keys, (int, float)):
            return np.full_like(self.w, keys)
        pts = {}
        for k, v in keys:
            pts[round(self.key(k), 5)] = v
        xs = sorted(pts)
        return gauss(pchip(xs, [pts[x] for x in xs])(self.w), sigma, self.step)


def smoothmin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Surface:
    """Builds the half body as a structured grid.

    spec keys:
      outline   [(s, z), ...] nose centre to tail centre
      lower     rows from the bottom edge to the shoulder, each
                {"name", "inset": keys, "y": keys, "sharp": keys}
      upper     rows from the shoulder to the centreline, each
                {"name", "z": keys by s, "y": keys by s, "sharp": keys by s}
                the last one is the centreline (z = 0)
    Row keys: a station s, ("f", z) on the nose face, ("r", z) on the tail face.
    """

    def __init__(self, spec):
        self.spec = spec
        self.L = spec["L"]
        self.o = Outline(spec["outline"], spec.get("outline_sigma", 0.012))
        self._rows()

    def _rows(self):
        o = self.o
        sig = self.spec.get("sigma", 0.03)
        rows = []
        for r in self.spec["lower"]:
            inset = o.curve(r["inset"], sig)
            y = o.curve(r["y"], sig)
            s = o.s + o.ns * inset
            z = np.maximum(0, o.z + o.nz * inset)
            z[0] = z[-1] = 0
            rows.append((s, y, z, o.curve(r.get("sharp", 0.0), 0.01)))
        sh_s, sh_y, sh_z = rows[-1][0], rows[-1][1], rows[-1][2]
        n = len(self.spec["upper"])
        fine = np.linspace(0, self.L, int(self.L / 0.005) + 1)
        step = fine[1]

        def by_station(keys, sigma):
            return lambda q: np.interp(q, fine, gauss(curve(keys)(fine), sigma, step))

        for i, r in enumerate(self.spec["upper"]):
            last = i == n - 1
            rs = r.get("sigma", sig)
            y = by_station(r["y"], rs)(sh_s)
            if last:
                z = np.zeros_like(sh_z)
            else:
                # Where the shoulder narrows, at the nose and tail, the rows close
                # up in proportion. Elsewhere they only stay inside the shoulder.
                frac = (n - 1 - i) / n
                wide = smoothstep(0.55, 0.8, sh_z / sh_z.max())
                limit = sh_z * ((0.12 + 0.85 * frac) * (1 - wide) + (1 - 0.02 * (i + 1)) * wide)
                z = smoothmin(by_station(r["z"], rs)(sh_s), limit, 0.03)
                z = np.clip(z, 0, None)
                z[0] = z[-1] = 0
            blend = smoothstep(0, self.spec.get("tip", 0.2), sh_z)
            y = sh_y + (y - sh_y) * blend
            rows.append((sh_s, y, z, by_station(r.get("sharp", 0.0), 0.01)(sh_s)))
        self.rows = rows

    def columns(self, ds):
        """Indices into the outline samples: evenly spaced, closer at the corners."""
        o = self.o
        turn = np.abs(np.gradient(np.unwrap(np.arctan2(o.nz, o.ns)), o.step))
        density = 1 / ds * (1 + np.minimum(1.6, 0.22 * gauss(turn, 0.03, o.step)))
        c = np.concatenate([[0], np.cumsum((density[1:] + density[:-1]) / 2 * o.step)])
        n = int(round(c[-1]))
        return np.unique(np.round(np.interp(np.linspace(0, c[-1], n + 1), c, np.arange(len(c)))).astype(int))

    def grid(self, ds=0.022, dv=0.022):
        """(P, UV): P is columns x samples x (s, y, z); UV is (t, v)."""
        cols = self.columns(ds)
        pts = np.stack([np.stack([r[0][cols], r[1][cols], r[2][cols]], -1) for r in self.rows], 1)
        sharp = np.stack([np.clip(r[3][cols], 0, 1) for r in self.rows], 1)
        nrow = pts.shape[1]
        chord = np.linalg.norm(np.diff(pts, axis=1), axis=2)
        # Tangents: Catmull-Rom by chord length, limited so panels do not bulge.
        d = np.diff(pts, axis=1) / np.maximum(chord, 1e-6)[..., None]
        left = np.empty_like(pts)
        right = np.empty_like(pts)
        for k in range(nrow):
            if k == 0:
                left[:, k] = right[:, k] = d[:, 0]
                continue
            if k == nrow - 1:
                # Horizontal across the centreline.
                flat = np.zeros_like(d[:, 0])
                flat[:, 2] = -1
                left[:, k] = right[:, k] = flat
                continue
            h0, h1 = chord[:, k - 1, None], chord[:, k, None]
            m = (d[:, k - 1] * h1 + d[:, k] * h0) / np.maximum(h0 + h1, 1e-6)
            c = sharp[:, k, None]
            left[:, k] = m * (1 - c) + d[:, k - 1] * c
            right[:, k] = m * (1 - c) + d[:, k] * c
        out = [pts[:, 0]]
        r_out = [0.0]
        for k in range(nrow - 1):
            h = np.quantile(chord[:, k], 0.9)
            n = max(1, int(np.ceil(h / dv)))
            ts = list(np.linspace(0, 1, n + 1)[1:])
            # Tight pairs beside sharp rows keep the edge crisp.
            eps = min(0.2, 0.006 / max(h, 1e-3))
            if n > 1 and sharp[:, k].max() > 0.3:
                ts.append(eps)
            if n > 1 and sharp[:, k + 1].max() > 0.3:
                ts.append(1 - eps)
            for t in sorted(set(ts)):
                t2, t3 = t * t, t * t * t
                c = chord[:, k, None]
                p = (2 * t3 - 3 * t2 + 1) * pts[:, k] + (t3 - 2 * t2 + t) * c * right[:, k] + (-2 * t3 + 3 * t2) * pts[:, k + 1] + (t3 - t2) * c * left[:, k + 1]
                out.append(p)
                r_out.append(k + t)
        P = np.stack(out, 1)
        P[..., 2] = np.maximum(0, P[..., 2])
        P[:, -1, 2] = 0
        P[0, :, 2] = 0
        P[-1, :, 2] = 0
        # Livery layout, in metres on two charts: below the shoulder v follows the
        # height, above it the distance from the centreline (see livery_v).
        n_low = len(self.spec["lower"])
        w = np.clip(np.array(r_out) - (n_low - 1), 0, 1)[None, :]
        v = livery_side(P[..., 1]) * (1 - w) + livery_top(P[..., 2]) * w
        UV = np.stack([np.clip(P[..., 0] / self.L, 0, 1), v], -1)
        return P, UV


def livery_side(y):
    return np.clip(0.5 * y / 0.8, 0, 0.5)


def livery_top(z):
    # A 3 cm margin past the centreline keeps the two sides from bleeding together.
    return 1 - np.clip(0.5 * (z + 0.03) / 1.08, 0, 0.5)
