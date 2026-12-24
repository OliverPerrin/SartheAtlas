"""Fifteen shots, from the start at 16:00 round to the flag at 16:00.

`hours` are race hours; the film's clock runs straight between them. Distances
round the lap (`s`) and across the road (`o`, right positive) are in metres.
A camera returns where it stands, where it looks, its lens in mm (for a picture
36 mm wide) and what is sharp. `cars` are (model, class, place at the start, lane).
`start` drops that many frames from the beginning and adds them at the end.
A lane may be a pair, for a car that changes from one to the other. `room` is how
near a car's middle may come to the road's edge: under a metre it uses the kerb.
`aside` slides the picture right, clear of the page's title, by a part of its width.
"""
import math

from mathutils import Vector

FPS, SECONDS = 24, 4.5


def ease(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


# ---- the start: the whole front of the field through a long lens
def pits(v, k, t):
    at = v.glide(0, k, mix(23.0, 15.5, ease(t)), mix(2.6, 0.9, ease(t)), mix(1.15, 0.85, t))
    return at, v.car(0, k, 0, 0, 0.72) * 0.72 + v.car(1, k, 0, 0, 0.72) * 0.28, mix(84, 76, ease(t)), v.car(0, k, 1.6)


def pits_extras(x, v):
    x.boards(1, 0, 440, ["atlas", "atlas", "red", "blue", "orange"])
    x.boards(-1, 0, 440, ["white", "hypercar", "lmp2", "lmgt3"])


# ---- low beside the kerb as they come out from under the bridge
def chicane(v, k, t):
    at = v.spot(1004, -5.75, 0.5)
    look = v.car(1, k, 0.3, 0, 0.66)
    far = (look - at).length
    return at, look, min(135, max(30, far * 3.3)), far


def chicane_extras(x, v):
    x.arch(960)
    x.boards(1, 820, 1010, ["atlas", "red", "white", "blue"])


# ---- beside the leader on the Mulsanne straight, the sun going down behind
def sunset(v, k, t):
    at = v.glide(0, k, mix(6.6, 3.4, ease(t)), mix(-6.4, -7.0, ease(t)), mix(0.78, 1.05, t))
    return at, v.car(0, k, mix(0.7, 0.15, t), 0, 0.72), 36, v.car(0, k, 1.4, -0.9)


# ---- on the brakes for Indianapolis
def dusk(v, k, t):
    at = v.glide(0, k, mix(-13.5, -9.5, ease(t)), mix(3.4, 1.7, ease(t)), mix(1.5, 1.15, t))
    return at, v.car(0, k, 5.0, 0.2, 0.75), 50, v.car(0, k, -2)


# ---- through the trees by the light of the lamps, past a slower car
def straight(v, k, t):
    at = v.glide(0, k, mix(-13.0, -10.0, ease(t)), mix(-3.0, -2.2, ease(t)), mix(1.75, 1.35, t))
    return at, v.car(0, k, 14, 0.5, 0.95), 46, v.car(0, k, -1.5)


# ---- past the garages at night
def floodlit(v, k, t):
    at = v.glide(0, k, mix(6.2, 0.6, ease(t)), mix(-6.4, -7.0, ease(t)), 0.92)
    return at, v.car(0, k, mix(0.5, 0.0, t), 0, 0.68), mix(38, 32, t), v.car(0, k, 0.6, -0.9)


def floodlit_extras(x, v):
    x.masts(-1, range(-60, 620, 45), away=24.0, tall=20, power=62000)
    x.masts(1, range(-80, 620, 45), away=3.0, power=21000)
    x.boards(1, -20, 560, ["atlas", "red", "atlas", "blue", "atlas", "orange"])
    x.panels(1, (110, 230, 350))


# ---- behind the field into the sunrise, through the Porsche Curves
def dawn(v, k, t):
    at = v.glide(0, k, mix(-22, -16, ease(t)), mix(-1.8, 1.2, ease(t)), mix(3.1, 2.2, ease(t)))
    return at, v.car(0, k, 16.0, 0, 2.2), mix(68, 60, t), v.car(0, k)


# ---- down through the Esses in the morning, nose to tail
def esses(v, k, t):
    at = v.glide(0, k, mix(8.4, 10.6, ease(t)), mix(-2.0, 1.4, ease(t)), mix(0.5, 0.72, t))
    return at, v.car(0, k, 0, 0, 0.66) * 0.8 + v.car(1, k, 0, 0, 0.66) * 0.2, mix(50, 60, ease(t)), v.car(0, k, 1.8)


def esses_extras(x, v):
    x.boards(-1, 1466, 1600, ["atlas", "white", "red", "blue"])


# ---- the flag: the pack crosses the line and streams past
def flag(v, k, t):
    at = v.spot(52, 6.6, 1.15)
    look = v.car(0, k, 0, -0.5, 0.95)
    far = (look - at).length
    return at, look, min(900, max(38, far * 3.4)), far


def flag_extras(x, v):
    x.line_gantry(0)
    x.boards(1, -330, 90, ["atlas", "red", "atlas", "blue", "atlas", "orange"])
    x.boards(-1, -330, 90, ["white", "hypercar", "lmp2", "lmgt3"])


# ---- full spray: down to Indianapolis in the rain, a long lens on the outside of the bend
def spray(v, k, t):
    at = v.spot(9600, -9.5, 2.1)
    look = v.car(0, k, -0.6, 0, 1.0)
    far = (look - at).length
    return at, look, min(420, max(60, far * 2.9)), far


# ---- behind the windscreen: blind in a slower car's spray, out to the left, and on the brakes
def screen(v, k, t):
    """Where the race's own camera sits in this car: behind the driver's right ear, looking past the helmet.
    cockpit.py is laid out for this place, turn and lens."""
    return v.inside(0, k, -0.28, 0.145, 0.81), v.inside(0, k, 2.72, 0.145 - 3 * math.tan(math.radians(7.5)), 0.81), 30, 2.2


# ---- a hand above the road out of Tertre Rouge: the car goes by at walking pace, wheel by wheel, until its own
# water takes the picture
def wake(v, k, t):
    at = v.glide(0, k, mix(6.6, -6.4, 0.45 * t + 0.55 * ease(t)), mix(2.75, 2.45, t) + 0.4 * math.sin(math.pi * t), mix(0.42, 0.50, t))
    return at, v.car(0, k, mix(0.6, -0.9, ease(t)), 0.1, mix(0.55, 0.62, t)), mix(27, 25, ease(t)), v.car(0, k, mix(2.0, -2.2, ease(t)), 0.9, 0.5)


# ---- the replay, from above: a slide on the way out of the Dunlop chicane
def above(v, k, t):
    at = v.glide(0, k, mix(13, -9, ease(t)), mix(-17, -12, t), mix(24, 21, t))
    return at, v.glide(0, k, mix(1.0, -3.0, t), 0.3, 0), mix(50, 46, ease(t)), v.car(0, k)


def above_extras(x, v):
    x.boards(1, 700, 1240, ["atlas", "red", "white", "blue"])
    x.boards(-1, 700, 1240, ["white", "hypercar", "lmp2", "lmgt3"])


# ---- night and rain: out of the dark under the lights of the pit straight
def glow(v, k, t):
    at = v.spot(330, 5.3, 1.55)
    look = v.car(0, k, 0, 0, 0.9)
    far = (look - at).length
    return at, look, min(600, max(40, far * 3.1)), far


def glow_extras(x, v):
    x.masts(-1, range(-60, 620, 45), away=24.0, tall=20, power=62000)
    x.masts(1, range(-80, 620, 45), away=3.0, power=21000)
    x.line_gantry(0)
    x.boards(1, -260, 560, ["atlas", "red", "atlas", "blue", "atlas", "orange"])
    x.boards(-1, -260, 560, ["white", "hypercar", "lmp2", "lmgt3"])
    x.panels(1, (60,))


# ---- last light and rain: on the nose of the car behind, a red lamp to follow down the Mulsanne straight
def tail(v, k, t):
    at = v.inside(1, k, 0.35, 0.0, 1.26)
    return at, v.inside(1, k, 20, 0.0, 0.75), 30, v.car(0, k, -2)


# ---- people: full stands along the pits, marshals and a recovery truck behind the rail
def pit_crowd(p, v, eyes, wet):
    p.crowd(p.stands(v.circuit, eyes, 420), wet)


def post(s, side, truck=None):
    """A marshals' post: three of them behind the rail, and perhaps the truck."""
    def stand(p, v, eyes, wet):
        for along, by, kind in ((0, 0.47, "rail"), (1.5, 0.9, "watch"), (4.6, 1.1, "radio"), (-2.2, 1.0, "fold")):
            place, turn = v.behind(s + along, side, by)
            p.marshal(kind, place, turn + 0.25 * math.sin(along * 7), wet)
        if truck is not None:
            place, turn = v.behind(s + truck, side, 3.6)
            p.truck(place, turn + math.pi / 2, wet)
    return stand


SHOTS = {
    "pits": {
        "people": pit_crowd,
        "hours": (0.33, 2.2), "eyes": [160, 280, 400, 510], "road": (-250, 760), "camera": pits, "extras": pits_extras, "stop": 2.8, "aside": 0.08,
        "cars": [("ferrari-50", "Hypercar", 120, -1.9), ("toyota-8", "Hypercar", 115, 2.2), ("cadillac-12", "Hypercar", 105, -1.5),
                 ("bmw-15", "Hypercar", 99, 2.4), ("peugeot-93", "Hypercar", 88, -2.1), ("aston-009", "Hypercar", 81, 1.8),
                 ("oreca-25", "LMP2", 69, -1.4), ("oreca-25", "LMP2", 60, 2.0)],
    },
    "chicane": {
        "hours": (2.2, 4.3), "eyes": [1000, 930], "road": (560, 1330), "camera": chicane, "extras": chicane_extras, "stop": 4, "aside": 0.05, "room": 0.7, "shutter": 0.3,
        "cars": [("toyota-8", "Hypercar", 894, 0.0), ("ferrari-50", "Hypercar", 883, 0.3), ("cadillac-12", "Hypercar", 871, 0.1), ("corvette-33", "LMGT3", 856, -0.2), ("porsche-92", "LMGT3", 840, 0.0)],
    },
    "sunset": {
        "hours": (4.3, 5.85), "eyes": [2600, 2760, 2920], "road": (2100, 3900), "camera": sunset, "stop": 2.8, "aside": 0.12, "cloud": 0.62,
        "cars": [("ferrari-50", "Hypercar", 2550, -0.4), ("toyota-8", "Hypercar", 2536, 0.2), ("mclaren-10", "LMGT3", 2587, 2.9)],
    },
    "dusk": {
        "hours": (5.85, 7.1), "eyes": [9560, 9680, 9800], "road": (9300, 10250), "camera": dusk, "stop": 2.8, "aside": 0.17, "cloud": 0.62,
        "cars": [("cadillac-12", "Hypercar", 9520, 0.0), ("porsche-92", "LMGT3", 9606, 0.5), ("bmw-15", "Hypercar", 9548, -0.4)],
    },
    "straight": {
        "hours": (7.1, 10.3), "eyes": [4700, 4850, 5000, 5150], "road": (4500, 6000), "camera": straight, "stop": 2.8,
        "cars": [("ferrari-50", "Hypercar", 4700, (0.6, -1.4)), ("corvette-33", "LMGT3", 4752, 1.9), ("oreca-25", "LMP2", 4880, 0.2)],
    },
    "floodlit": {
        "hours": (10.3, 13.2), "eyes": [60, 180, 300, 420], "road": (-250, 700), "camera": floodlit, "extras": floodlit_extras, "stop": 2.8, "aside": 0.11, "shutter": 0.3,
        "cars": [("ferrari-50", "Hypercar", 40, 0.6), ("mclaren-10", "LMGT3", 62, 3.2), ("bmw-15", "Hypercar", 22, 0.2)],
    },
    "dawn": {
        "hours": (13.2, 15.2), "eyes": [11540, 11660, 11790], "road": (11300, 12500), "camera": dawn, "stop": 4, "aside": 0.06, "cloud": 0.6,
        "cars": [("bmw-15", "Hypercar", 11530, 0.0), ("ferrari-50", "Hypercar", 11551, 0.3), ("oreca-25", "LMP2", 11590, -0.3), ("porsche-92", "LMGT3", 11645, 0.4)],
    },
    "esses": {
        "hours": (15.2, 19.0), "eyes": [1550, 1660, 1770], "road": (1150, 2050), "camera": esses, "extras": esses_extras, "stop": 2.8, "aside": 0.07, "room": 0.8,
        "cars": [("peugeot-93", "Hypercar", 1538, 0.0), ("cadillac-12", "Hypercar", 1527, 0.3), ("oreca-25", "LMP2", 1511, 0.3), ("mclaren-10", "LMGT3", 1494, -0.3)],
    },
    "flag": {
        "people": pit_crowd,
        "hours": (19.046, 24.046), "start": 1,  # the frame at 19:00 sharp comes out at half its light
        "eyes": [-220, -110, 0, 40], "road": (-900, 260), "camera": flag, "extras": flag_extras, "stop": 5.6, "aside": 0.08, "shutter": 0.4,
        "cars": [("ferrari-50", "Hypercar", -217, 0.6), ("toyota-8", "Hypercar", -224, -1.9), ("cadillac-12", "Hypercar", -236, 1.2), ("bmw-15", "Hypercar", -243, -1.4),
                 ("oreca-25", "LMP2", -256, 0.9), ("corvette-33", "LMGT3", -264, -2.0), ("porsche-92", "LMGT3", -278, 0.4)],
    },
    # Rain. `pace` is how fast they go in it, `slide` how many degrees the tail steps out, `chase` how
    # stiffly the camera follows and `late` how far its focus lags; `rain` holds the settings of wet.py.
    "spray": {
        "people": post(9466, -1, 17),
        "hours": (17.6, 18.6), "eyes": [9440, 9520, 9600], "road": (9000, 9900), "camera": spray, "stop": 4, "shutter": 0.26, "aside": 0.05,
        "pace": 0.80, "slide": 1.1, "chase": 2.3, "late": 0.10, "shake": 1.5, "rain": {"fine": [0, 1]},
        "cars": [("ferrari-50", "Hypercar", 9432, 0.0), ("toyota-8", "Hypercar", 9406, 0.5)],
    },
    "screen": {
        "hours": (18.6, 19.4), "eyes": [3420, 3560, 3700], "road": (3250, 4300), "camera": screen, "stop": 22, "shutter": 0.3, "mount": 0, "cockpit": "ferrari", "shake": 0.5,
        "pace": 0.80, "slide": 0.8, "rain": {"fine": [1, 0]},
        "cars": [("ferrari-50", "Hypercar", 3428, (0.4, -2.4)), ("corvette-33", "LMGT3", 3458, 1.2), ("cadillac-12", "Hypercar", 3590, 0.0)],
    },
    "wake": {
        "people": post(2150, 1, -9),
        "hours": (19.4, 20.0), "eyes": [1996, 2060, 2130, 2200, 2260], "road": (1650, 2700), "camera": wake, "ears": "along", "stop": 5.6, "shutter": 0.24,
        "pace": 0.80, "slide": 1.8, "shake": 1.0, "rain": {"water": 1.1, "fine": [0, 1]}, "room": 0.8,
        "cars": [("cadillac-12", "Hypercar", 1996, 0.2), ("bmw-15", "Hypercar", 1977, -1.4), ("porsche-92", "LMGT3", 2078, 0.4)],
    },
    "above": {
        "hours": (20.0, 20.8), "eyes": [860, 920, 1000, 1060], "road": (560, 1450), "camera": above, "extras": above_extras, "stop": 5.6, "shutter": 0.26, "replay": True,
        "pace": 0.80, "slide": 3.2, "shake": 1.6, "rain": {"fine": [0, 1]}, "room": 0.8,
        "cars": [("ferrari-50", "Hypercar", 822, 0.3), ("toyota-8", "Hypercar", 812, 0.5), ("mclaren-10", "LMGT3", 862, 0.9)],
    },
    "glow": {
        "people": pit_crowd,
        "hours": (10.6, 11.6), "eyes": [80, 200, 330], "road": (-350, 700), "camera": glow, "extras": glow_extras, "stop": 2.8, "shutter": 0.34,
        "pace": 0.80, "chase": 2.0, "late": 0.12, "shake": 1.4, "rain": {"fine": [0, 1]},
        "cars": [("cadillac-12", "Hypercar", 78, 0.4), ("ferrari-50", "Hypercar", 50, -0.6), ("bmw-15", "Hypercar", 20, 0.9)],
    },
    "tail": {
        "hours": (6.45, 6.60), "eyes": [4700, 4850, 5000], "road": (4500, 5900), "camera": tail, "stop": 4, "shutter": 0.36, "rides": 1,
        "pace": 0.80, "slide": 0.6, "shake": 1.0, "rain": {"water": 0.75, "fine": [0, 1]}, "cars": [("ferrari-50", "Hypercar", 4720, -0.9), ("bmw-15", "Hypercar", 4707.5, 0.6), ("corvette-33", "LMGT3", 4800, 1.6)],
    },
}
for name, shot in SHOTS.items():
    shot["name"] = name
