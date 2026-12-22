"""Nine shots, from the start at 16:00 round to the flag at 16:00.

`hours` are race hours; the film's clock runs straight between them. Distances
round the lap (`s`) and across the road (`o`, right positive) are in metres.
A camera returns where it stands, where it looks, its lens in mm (for a picture
36 mm wide) and what is sharp. `cars` are (model, class, place at the start, lane).
`start` drops that many frames from the beginning and adds them at the end.
"""
import math

from mathutils import Vector

FPS, SECONDS = 24, 4.5


def ease(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


# ---- the field comes down the pit straight
def pits(v, k, t):
    at = v.spot(562, -9.6, 4.6)
    look = v.car(0, k, 0, 0, 0.8) * 0.75 + v.car(2, k, 0, 0, 0.8) * 0.25
    return at, look, mix(560, 150, t ** 0.8), v.car(0, k)


def pits_extras(x, v):
    x.boards(1, 60, 330, ["atlas", "atlas", "red", "blue", "orange"])
    x.boards(-1, 200, 440, ["white", "hypercar", "lmp2", "lmgt3"])


# ---- low on the kerb in the chicane, under the bridge
def chicane(v, k, t):
    e = v.circuit.edge[int(v.circuit.index(880)[0]) % v.circuit.n]
    at = v.spot(880, -e[0] - 2.4, 0.55)
    return at, v.car(0, k, mix(0.8, -0.8, t), 0, 0.6), mix(40, 30, ease(t)), v.car(0, k)


def chicane_extras(x, v):
    x.arch(960)
    x.boards(1, 820, 950, ["atlas", "red", "white", "blue"])


# ---- beside the leader on the Mulsanne straight, the sun going down behind
def sunset(v, k, t):
    at = v.car(0, k, mix(7.4, 4.6, ease(t)), mix(-4.4, -5.6, ease(t)), mix(0.7, 1.05, t))
    return at, v.car(0, k, mix(0.9, 0.3, t), 0, 0.72), 34, v.car(0, k, 1.6, -0.6)


# ---- on the brakes for Indianapolis
def dusk(v, k, t):
    r = v.cars[0]
    s = r["s"][k]
    at = v.spot(s - mix(9.5, 7.2, ease(t)), v.line.off(s - 8)[0] + mix(2.4, 0.6, ease(t)), mix(1.5, 1.15, t))
    return at, v.car(0, k, 4.0, 0, 0.75), 30, v.car(0, k, -2)


# ---- headlamps out of the dark on the straight
def straight(v, k, t):
    at = v.spot(5752, -6.2, 1.25)
    look = v.car(0, k, 0, 0, 0.8) * 0.7 + v.car(1, k, 0, 0, 0.8) * 0.3
    return at, look, mix(420, 120, t), v.car(0, k)


# ---- past the garages, before first light
def floodlit(v, k, t):
    at = v.spot(250, -26, 9.0)
    return at, v.car(0, k, mix(1.5, -1.0, t), 0, 0.6), mix(64, 170, abs(2 * t - 1) ** 1.5), v.car(0, k)


def floodlit_extras(x, v):
    x.masts(-1, range(-60, 620, 45), away=24.0, tall=20, power=110000)
    x.masts(1, range(-80, 620, 45), away=3.0)
    x.boards(1, 60, 440, ["atlas", "red", "atlas", "blue", "atlas", "orange"])
    x.panels(1, (110, 230, 350))


# ---- behind the field into the sunrise, through the Porsche Curves
def dawn(v, k, t):
    s = v.cars[0]["s"][k]
    at = v.spot(s - mix(17, 12, ease(t)), v.line.off(s - 14)[0] + mix(-1.5, 1.2, ease(t)), mix(4.6, 2.6, ease(t)))
    return at, v.car(0, k, 6.0, 0, 0.8), 34, v.car(0, k)


# ---- down through the Esses in the morning
def esses(v, k, t):
    at = v.spot(1812, -8.6, 2.6)
    look = v.car(0, k, 0, 0, 0.8) * 0.7 + v.car(1, k, 0, 0, 0.8) * 0.3
    return at, look, mix(420, 150, t), v.car(0, k)


def esses_extras(x, v):
    x.boards(-1, 1466, 1600, ["atlas", "white", "red", "blue"])


# ---- from a crane over the line, as they come out of the last corner
def flag(v, k, t):
    at = v.spot(95, mix(-7.5, -5.0, ease(t)), mix(3.2, 7.5, ease(t)))
    return at, v.car(0, k, mix(2, 0, t), 0, mix(1.6, 0.6, t)), mix(260, 58, t ** 0.7), v.car(0, k)


def flag_extras(x, v):
    x.line_gantry(0)
    x.boards(1, -260, 70, ["atlas", "red", "atlas", "blue", "atlas", "orange"])
    x.boards(-1, -200, 40, ["white", "hypercar", "lmp2", "lmgt3"])


SHOTS = {
    "pits": {
        "hours": (0.33, 2.53), "start": 16, "eyes": [550, 440], "road": (-700, 680), "camera": pits, "extras": pits_extras, "stop": 8, "shake": 0.7,
        "cars": [("ferrari-50", "Hypercar", 150, -2.2), ("toyota-8", "Hypercar", 136, 1.8), ("cadillac-12", "Hypercar", 120, -0.8),
                 ("bmw-15", "Hypercar", 106, 2.6), ("peugeot-93", "Hypercar", 90, -2.6), ("aston-009", "Hypercar", 74, 0.6),
                 ("oreca-25", "LMP2", 54, -1.4), ("oreca-25", "LMP2", 36, 2.0)],
    },
    "chicane": {
        "hours": (2.2, 4.3), "eyes": [880], "road": (480, 1300), "camera": chicane, "extras": chicane_extras, "stop": 5.6,
        "cars": [("toyota-8", "Hypercar", 822, 0.0), ("ferrari-50", "Hypercar", 808, 0.3), ("corvette-33", "LMGT3", 796, -0.2), ("porsche-92", "LMGT3", 778, 0.2)],
    },
    "sunset": {
        "hours": (4.3, 5.85), "eyes": [2600, 2760, 2920], "road": (2100, 3900), "camera": sunset, "stop": 4, "shutter": 0.5, "cloud": 0.62,
        "cars": [("ferrari-50", "Hypercar", 2550, 0.8), ("toyota-8", "Hypercar", 2536, -0.6), ("mclaren-10", "LMGT3", 2690, 2.0)],
    },
    "dusk": {
        "hours": (5.85, 7.1), "eyes": [9560, 9680, 9800], "road": (9300, 10250), "camera": dusk, "stop": 4, "cloud": 0.62,
        "cars": [("cadillac-12", "Hypercar", 9520, 0.0), ("porsche-92", "LMGT3", 9606, 0.5), ("bmw-15", "Hypercar", 9552, -0.4)],
    },
    "straight": {
        "hours": (7.1, 10.3), "eyes": [5740, 5620], "road": (4900, 5900), "camera": straight, "stop": 5.6, "shake": 0.7,
        "cars": [("ferrari-50", "Hypercar", 5308, -0.6), ("aston-009", "Hypercar", 5268, 1.8), ("corvette-33", "LMGT3", 5322, 2.6), ("oreca-25", "LMP2", 5268, -1.0),
                 ("peugeot-93", "Hypercar", 5228, 0.4)],
    },
    "floodlit": {
        "hours": (10.3, 13.2), "eyes": [140, 250, 360], "road": (-150, 640), "camera": floodlit, "extras": floodlit_extras, "stop": 4,
        "cars": [("ferrari-50", "Hypercar", 78, 0.0), ("mclaren-10", "LMGT3", 104, 2.4), ("bmw-15", "Hypercar", 44, -0.8)],
    },
    "dawn": {
        "hours": (13.2, 15.2), "eyes": [11560, 11680, 11800], "road": (11300, 12500), "camera": dawn, "stop": 5.6, "cloud": 0.6,
        "cars": [("bmw-15", "Hypercar", 11530, 0.0), ("ferrari-50", "Hypercar", 11556, 0.3), ("oreca-25", "LMP2", 11582, -0.3), ("porsche-92", "LMGT3", 11610, 0.4)],
    },
    "esses": {
        "hours": (15.2, 19.0), "eyes": [1800, 1690], "road": (1150, 1900), "camera": esses, "extras": esses_extras, "stop": 8, "shake": 0.7,
        "cars": [("peugeot-93", "Hypercar", 1538, 0.0), ("cadillac-12", "Hypercar", 1524, 0.3), ("mclaren-10", "LMGT3", 1508, -0.3), ("oreca-25", "LMP2", 1492, 0.3)],
    },
    "flag": {
        "hours": (19.046, 24.046), "start": 1,  # the frame at 19:00 sharp comes out at half its light
        "eyes": [80, -40], "road": (-900, 260), "camera": flag, "extras": flag_extras, "stop": 8,
        "cars": [("ferrari-50", "Hypercar", -196, -1.0), ("toyota-8", "Hypercar", -214, 2.2), ("oreca-25", "LMP2", -170, 2.6), ("bmw-15", "Hypercar", -236, -1.6),
                 ("corvette-33", "LMGT3", -234, 2.8), ("porsche-92", "LMGT3", -264, 0.2)],
    },
}
for name, shot in SHOTS.items():
    shot["name"] = name
