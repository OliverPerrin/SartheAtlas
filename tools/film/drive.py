"""How the cars move: along the lap at the speeds of the site's lap model, each
wheel on the road or the kerb, the body on its springs above them.

Angles are Blender's: x ahead, y left, z up. Turning left is positive, a nose
that dips is positive pitch, a car that leans to its right is positive roll.
Needs only numpy and a place.Circuit.
"""
import numpy as np

G = 9.81
RATE = 480  # steps a second
# From the edge of the road outwards: how high a kerb is. place.py builds the same.
KERB = np.array([[-0.02, -0.03], [0.0, 0.004], [0.12, 0.028], [0.55, 0.055], [1.0, 0.062], [1.1, 0.03], [1.14, -0.09]])
KERBED = 0.42


def run_soft(a, sigma):
    """A gaussian along an open run of evenly spaced values."""
    r = int(sigma * 3.5) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    # Past its ends the run goes on as straight as it left.
    head = 2 * a[:1] - a[r:0:-1]
    tail = 2 * a[-1:] - a[-2 : -r - 2 : -1]
    return np.convolve(np.concatenate([head, a, tail]), k, "valid")


def spring(u, hertz, damping):
    """What rides on a spring over `u`: it follows slow changes and rounds off quick ones."""
    w = 2 * np.pi * hertz
    du = np.gradient(u) * RATE
    x, v, out = u[0], du[0], np.empty_like(u)
    for i in range(len(u)):
        v += (w * w * (u[i] - x) + 2 * damping * w * (du[i] - v)) / RATE
        x += v / RATE
        out[i] = x
    return out


def chase(seen, step, hertz, late):
    """What a camera operator makes of a perfect pan. `seen` holds (place, aim, lens, focus) at
    even times. The aim hangs on a spring of `hertz` that knows most of the car's speed; the focus
    starts wrong, comes round in half a second and then follows `late` seconds behind."""
    way = np.array([(look - at).normalized()[:] for at, look, _, _ in seen])
    far = np.array([(look - at).length for at, look, _, _ in seen])
    sharp = np.array([f if isinstance(f, (int, float)) else (f - at).length for at, _, _, f in seen])
    turn, lift = np.unwrap(np.arctan2(way[:, 1], way[:, 0])), np.arcsin(way[:, 2])
    fine, t = 10, np.arange(len(seen))
    many = np.arange((len(seen) - 1) * fine + 1) / fine
    out = []
    for q in (turn, lift):
        goal = np.interp(many, t, q)
        speed = run_soft(np.gradient(goal), 1.2 * fine)
        w, dt, x, v = 2 * np.pi * hertz * step, 1 / fine, goal[0], speed[0] * fine
        for i in range(len(goal)):
            v += (w * w * (goal[i] - x) + 1.5 * w * (0.985 * speed[i] * fine - v)) * dt
            x += v * dt
            goal[i] = x
        out.append(goal[::fine])
    ago = np.interp(t - late / step, t, sharp)
    ago = ago * (1 + 0.16 * np.exp(-((t * step / 0.32) ** 2)) - 0.03 * np.exp(-(((t * step - 0.62) / 0.16) ** 2)))
    done = []
    for (at, look, lens, _), a, e, d, f in zip(seen, *out, far, ago):
        aim = type(look)((np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)))
        done.append((at, at + aim * d, lens, float(f)))
    return done


class Line:
    """The driving line, and how fast each class of car is along it."""

    def __init__(self, circuit, laps, between, soften):
        self.c, self.between = circuit, between
        self.length = laps["length"]
        self.x, self.z = np.array(laps["x"]), np.array(laps["z"])
        self.n = len(self.x)
        # Its place across the scanned road, which has its own middle.
        s = np.arange(self.n) / self.n * circuit.length
        i = circuit.index(s)
        c, d = between(circuit.middle, i), between(circuit.side, i)
        self.offset = soften(((self.x - c[:, 0]) * d[:, 0] + (self.z - c[:, 1]) * d[:, 1])[:, None], 2.0)[:, 0]
        self.cars = {k: {q: np.array(v) for q, v in car.items()} for k, car in laps["cars"].items()}

    def off(self, s, room=1.1):
        """Metres right of the road's middle, and no nearer its edges than `room`."""
        i = np.atleast_1d(np.asarray(s, float)) / self.c.length * self.n
        o = self.between(self.offset[:, None], i)[:, 0]
        e = self.between(self.c.edge, self.c.index(s))
        return np.clip(o, -e[:, 0] + room, e[:, 1] - room)

    def travel(self, cls, start, t):
        """Metres round the lap `t` seconds after `start`."""
        car = self.cars[cls]
        grid = np.arange(self.n + 1) / self.n * self.c.length
        lap = car["time"][-1]
        now = np.interp(start % self.c.length, grid, car["time"]) + t
        first = np.floor(start / self.c.length) * self.c.length
        return np.interp(now % lap, car["time"], grid) + np.floor(now / lap) * self.c.length + first

    def at(self, key, cls, s):
        car = self.cars[cls][key][: self.n]
        return self.between(car[:, None], np.atleast_1d(np.asarray(s, float) / self.c.length * self.n))[:, 0]


class Ride:
    """One car through one shot.

    `lane` is metres right of the driving line, or (before, after) for a car
    that changes lanes in the middle of the shot. `room` is how near the car's
    middle may come to the road's edge: less than a metre puts wheels on a kerb.
    `hubs` holds x, y, z of the front left, front right, rear left, rear right.
    `pace` is how fast it goes, as a part of a dry lap. `whole` are the seconds of
    the shot, when `seconds` are other moments of the same ride. `slide` is how many
    degrees the tail steps out on a wet road, for the driver to catch.
    """

    def __init__(self, line, cls, start, lane, seconds, hubs, seed=0, room=1.05, pace=1.0, whole=None, slide=0.0):
        c, between = line.c, line.between
        t = np.arange(seconds[0] - 1.2, seconds[-1] + 0.3, 1 / RATE)
        whole = seconds if whole is None else whole
        s = run_soft(line.travel(cls, start, t * pace), 0.10 * RATE)
        v = np.gradient(s) * RATE
        pull = run_soft(np.gradient(v) * RATE, 0.05 * RATE)

        # The path, a point every quarter of a metre.
        step = 0.25
        d = np.arange(s[0] - 45, s[-1] + 45, step)
        a, b = lane if isinstance(lane, tuple) else (lane, lane)
        when = np.clip((np.interp(d, s, t) - whole[0]) / (whole[-1] - whole[0]), 0, 1)
        when = np.clip((when - 0.15) / 0.7, 0, 1)
        o = line.off(d) + a + (b - a) * when * when * (3 - 2 * when)
        e = between(c.edge, c.index(d))
        o = run_soft(np.clip(o, -e[:, 0] + room, e[:, 1] - room), 6 / step)
        flat = c.spot(d, o)
        x, y = run_soft(flat[:, 0], 3 / step), run_soft(flat[:, 1], 3 / step)
        way = np.unwrap(np.arctan2(np.gradient(y), np.gradient(x)))
        bend = run_soft(np.gradient(way) / np.hypot(np.gradient(x), np.gradient(y)), 3 / step)
        self.d, self.path_x, self.path_y, self.path_o = d, x, y, o
        self.calm = run_soft(flat[:, 2], 5 / step)

        on = lambda q, at: np.interp(at, d, q)
        k, theta = on(bend, s), on(way, s)
        side = v * v * k  # sideways, positive to the left
        # Slowly round a hairpin the nose points out of the circle; at speed the tyres slip and it points in.
        turn = theta - 1.5 * k + 0.0095 * run_soft(side, 0.06 * RATE) / G

        # The tail lets go a little, comes back, and lets go again; the front wheels answer it.
        rng = np.random.default_rng(seed + 91)
        clock = np.arange(-8, 16, 0.05)  # its own clock: the same ride asked for at other moments slides the same
        loose = np.interp(t, clock, run_soft(rng.normal(size=len(clock)), 3.0) * np.sqrt(3.0 * 3.54))
        slip = np.radians(slide) * (0.35 + loose) * run_soft(np.tanh(side / G * 1.6), 0.10 * RATE)
        turn = turn + slip

        # Where each wheel meets the road.
        middle = between(c.side, c.index(s))
        track = np.unwrap(np.arctan2(-middle[:, 1], middle[:, 0]) + np.pi / 2)
        track += np.round((turn - track) / (2 * np.pi)) * 2 * np.pi
        skew = turn - track
        rng = np.random.default_rng(seed + 11)
        grain = [0.0011 * run_soft(rng.normal(size=len(d)), 2.2) / 0.36 + 0.0016 * run_soft(rng.normal(size=len(d)), 14) / 0.142 for _ in "lr"]
        ripple = 0.0035 * np.sin(d * 2 * np.pi / 0.62)
        here = on(o, s)
        touch, self.kerbs = [], 0.0
        for w, (hx, hy, _) in enumerate(hubs):
            sw = s + hx * np.cos(skew) - hy * np.sin(skew)
            ow = here - hx * np.sin(skew) - hy * np.cos(skew)
            z = c.spot(sw, ow)[:, 2] + on(grain[0 if hy > 0 else 1], sw)
            edge = between(c.edge, c.index(sw))
            kerb = between(c.kerb, c.index(sw))
            for j, sign in ((0, -1), (1, 1)):
                over = sign * ow - edge[:, j] + 0.12  # the tyre is as wide as this on each side of its middle
                up = np.interp(over, KERB[:, 0], KERB[:, 1], left=0.0) + on(ripple, sw)
                there = np.clip((kerb[:, j] - KERBED) * 12, 0, 1) * (over > 0) * (over < 1.05)
                z = z + run_soft(np.maximum(up, 0) * there, 0.004 * RATE)
                self.kerbs = max(self.kerbs, float((np.maximum(up, 0) * there).max()))
            touch.append(run_soft(z, 0.003 * RATE))
        touch = np.array(touch)
        fl, fr, rl, rr = touch
        long, wide = hubs[0][0] - hubs[2][0], hubs[0][1] - hubs[1][1]
        level = lambda f, r: r + (f - r) * (0 - hubs[2][0]) / long
        heave = spring(level((fl + fr) / 2, (rl + rr) / 2), 4.2, 0.5) - 0.012 * (v / 90) ** 2
        pitch = spring(((rl + rr) - (fl + fr)) / 2 / long, 4.8, 0.5) + spring(np.radians(-0.30) * pull / G, 2.6, 0.8)
        roll = spring(((fl + rl) - (fr + rr)) / 2 / wide, 4.8, 0.5) + spring(np.radians(0.34) * side / G, 2.4, 0.8)

        # The wheels stay on the road while the body moves above them.
        gap = np.array([touch[w] - (heave - hx * pitch + hy * roll) for w, (hx, hy, _) in enumerate(hubs)])
        # A driver's hands are never quite still.
        hands = 0.0035 * run_soft(rng.normal(size=len(t)), 0.13 * RATE) * np.sqrt(0.13 * RATE * 3.54)
        steer = long * k + 0.006 * side / G + hands - 1.25 * run_soft(slip, 0.02 * RATE)

        at = lambda q: np.interp(seconds, t, q)
        self.s, self.v, self.turn, self.pitch, self.roll = at(s), at(v), at(turn), at(pitch), at(roll)
        self.way, self.pull, self.side = at(theta), at(pull) / G, at(side) / G
        self.p = np.stack([at(on(x, s)), at(on(y, s)), at(heave)], -1)
        self.gap = np.clip(np.array([at(g) for g in gap]), -0.045, 0.045)
        self.steer = np.clip(at(run_soft(steer, 0.03 * RATE)), -0.4, 0.4)
        self.spin = np.array([at(np.cumsum(v / hub[2]) / RATE) for hub in hubs])
        self.brake = np.clip(at(run_soft(line.at("brake", cls, s), 0.03 * RATE)), 0, 1)

    def glide(self, k, ahead=0.0, right=0.0, up=0.0):
        """A point that travels with the car but not with its springs: for cameras."""
        s = self.s[k] + ahead
        on = lambda q: float(np.interp(s, self.d, q))
        x0, y0, x1, y1 = (np.interp(s + j, self.d, q) for j in (-2, 2) for q in (self.path_x, self.path_y))
        long = np.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / long, (y1 - y0) / long
        return np.array([on(self.path_x) + uy * right, on(self.path_y) - ux * right, on(self.calm) + up])
