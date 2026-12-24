"""Engines, running gear and cabins of every car, fitted under its own skin.

Bore, stroke, bank angle and the turbochargers' place are published figures
where the makers give them; colours and pipe runs follow photographs. Anything
not listed takes the kit's defaults for that kind of car.
"""
import json
import os

from kit import cabin, drive
from kit.build import Body, Kit
from kit.engine import Engine, part

CARS = {
    # Hypercars and LMP2
    "ferrari": {
        "engine": dict(bore=0.088, stroke=0.082, turbo="valley", cover="heads", wrap="goldfoil", gap=0.02),
        "cabin": dict(
            controls="diamond", aux=True, console=0.565, trim_edge="yellow",
        ),
    },
    "toyota": {
        "engine": dict(bore=0.095, stroke=0.082, turbo="outboard", cover="anodised_black", wrap="goldfoil", sleeve="silicone_blue"),
        "suspension": dict(damper="alloy"),
        "cabin": dict(
            controls="solid", console=0.577, rise=0.05, trim_edge="titanium", panel="anodised_black",
            keys=("red", "white", "blue", "green", "yellow", "red"),
            bank=("yellow", "green", "white"),
            dials=("red", "blue", "yellow"),
        ),
    },
    "aston": {
        "engine": dict(bore=0.102, stroke=0.0663, gap=0.012, cover="magnesium", mouth="up"),
        "suspension": dict(damper="alloy"),
        "cabin": dict(
            controls="row", console=0.49, rise=0.065, rake=20,
            bank=("blue", "white", "green"),
            keys=("blue", "green", "white", "blue", "red", "yellow"),
            dials=("anodised_blue", "white", "red"),
        ),
    },
    "cadillac": {
        "engine": dict(bore=0.10425, stroke=0.080, gap=0.0075, cover="anodised_black", mouth="up"),
        "cabin": dict(
            controls="rings", console=0.561, rise=0.105, pod=True, panel="anodised_black",
            bank=("red", "white", "green"),
            keys=("blue", "red", "yellow", "white", "green", "blue"),
            dials=("red", "yellow", "blue"),
        ),
    },
    "bmw": {
        "engine": dict(bore=0.093, stroke=0.0736, gap=0.009, turbo="outboard", cover="magnesium", sleeve="silicone_blue"),
        "cabin": dict(
            controls="rings", head_drop=0.03, console=0.542, rise=0.06, pod=True,
            keys=("red", "green", "orange", "blue", "yellow", "white"),
            bank=("blue", "red", "white"),
            dials=("blue", "green", "red"),
        ),
    },
    "genesis": {
        "engine": dict(bore=0.083, stroke=0.0739, gap=0.013, turbo="outboard", cover="anodised_black", wrap="foil"),
        "cabin": dict(
            controls="row", console=0.532, rise=0.072,
            bank=("white", "orange", "blue"),
            dials=("orange", "white", "blue"),
        ),
    },
    "alpine": {
        "engine": dict(bore=0.095, stroke=0.080, turbo="single", cover="magnesium", wrap="goldfoil", sleeve="silicone_blue"),
        "cabin": dict(
            controls="rings", console=0.58, rise=0.122, pod=True, trim_edge="rim_dark",
            keys=("blue", "white", "blue", "green", "white", "blue", "yellow", "blue", "white", "blue", "green", "green"),
            bank=("blue", "white", "yellow"),
            dials=("white", "blue", "green"),
        ),
    },
    "peugeot": {
        "engine": dict(bore=0.084, stroke=0.0782, gap=0.018, turbo="outboard", cover="anodised_black", wrap="goldfoil"),
        "cabin": dict(
            controls="row", console=0.524, rise=0.055, pod=True, rake=15,
            keys=("yellow", "blue", "white", "blue", "green", "white"),
            bank=("white", "blue", "green"),
            dials=("yellow", "blue", "white"),
        ),
    },
    "oreca": {
        "engine": dict(bore=0.093, stroke=0.077, cover="magnesium", mouth="up"),
        "cooling": dict(rad_h=0.32, rad_y=0.295),
        "cabin": dict(
            tub=0.425, head_drop=0.074, controls="solid", console=0.51, rise=0.108, panel="plastic",
            keys=("red", "green", "yellow", "blue", "white", "green"),
            dials=("yellow", "red", "blue"),
        ),
    },
    # LMGT3
    "porsche": {"engine": dict(bore=0.1045, stroke=0.0815, cover="anodised_black", header="titanium")},
    "296": {"engine": dict(bore=0.088, stroke=0.082, turbo="valley", cover="heads", wrap="goldfoil", gap=0.02)},
    "corvette": {"engine": dict(bore=0.10425, stroke=0.080, gap=0.0075, cover="heads", mouth="front")},
    "mclaren": {"engine": dict(bore=0.093, stroke=0.0735, turbo="outboard", cover="anodised_black", wrap="goldfoil")},
    "vantage": {"engine": dict(bore=0.083, stroke=0.092, turbo="valley", cover="anodised_black", wrap="goldfoil", size=0.034)},
    "m4": {"engine": dict(bore=0.084, stroke=0.090, gap=0.007, turbo="outboard", cover="carbon", wrap="goldfoil", sleeve="silicone_blue")},
    "mercedes": {"engine": dict(bore=0.1022, stroke=0.0946, gap=0.0068, cover="magnesium", mouth="front"), "cabin": dict(hub="gold")},
    "ford": {"engine": dict(bore=0.095, stroke=0.095, cover="anodised_black", mouth="front"), "cooling": dict(hose="silicone_blue")},
    "lexus": {"engine": dict(bore=0.094, stroke=0.097, cover="alloy", mouth="front")},
}


def layout(car):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".build", "layouts.json")) as f:
        return json.load(f)[car]


def build(car, spec, exhausts=(), detail=1.0):
    """All inside parts of a car as (part, material) groups."""
    lay = layout(car)
    own = CARS.get(car, {})
    skin = Body(spec, 0.5)
    k = Kit(car + ".inside", x0=spec["L"] / 2, detail=detail)
    c = drive.Fit(k, skin, lay)
    e, l = lay["engine"], lay["layout"]
    way = -1 if e["position"] == "rear" else 1  # towards the front of the engine
    flange = l["engineX"] - way * l["engineLength"] * l["engineScale"] / 2

    eng = dict(kind=e["config"], cylinders=e["cylinders"], angle=e["bankAngle"], **own.get("engine", {}))
    probe = Engine(k, eng)
    ex = flange - way * (probe.x0 - 0.016)
    local = lambda p: ((p[0] - ex) * way, p[1] - l["engineY"], p[2] * way)
    world = lambda p: (ex + p[0] * way, p[1] + l["engineY"], p[2] * way)
    tips = [(spec["L"] / 2 - s, y, z) for s, y, z, _ in exhausts]
    if not tips:
        tips = [own.get("tip", (-spec["L"] / 2 + 0.3, 0.42, 0.11) if not c.gt else (-spec["L"] / 2 + 0.2, 0.3, 0.3))]
    eng["tips"] = [local((x, y, z)) if way > 0 else tuple(v * f for v, f in zip(local((x, y, z)), (1, 1, -1))) for x, y, z in tips[:1]][0]
    if e["position"] == "front-mid":
        # Down behind the engine and along under the cabin floor.
        x, _, z = tips[0]
        run = min(z, 0.27)
        wall = lay["cockpit"]["pedals"][0] + 0.2
        eng["merge"] = local((wall + 0.2, 0.15, 0.3))  # ahead of the firewall, not in the footwell
        path = [(wall + 0.02, 0.09, run), (wall - 0.16, 0.082, run), ((flange + x) / 2 - 0.1, 0.082, run)]
        if x < c.rear + 0.3:
            path += [(c.rear + 0.5, 0.084, run), (c.rear + 0.1, 0.16, max(0.24, run))]
        elif z > 0.7:
            # Out through the sill: across under the floor, then up inside it.
            path = path + [(x + 0.3, 0.076, run), (x + 0.07, 0.072, 0.46)] if x < flange - 0.6 else [(x + 0.12, 0.13, 0.4)]
            eng["lead"] = (0.0, max(0.0, tips[0][1] - 0.074), 0.15)
        else:
            path += [(x + 0.3, 0.084, run)]
        eng["via"] = [local(p) for p in path]
    blown = bool(e["turbo"])
    if blown and not c.gt:
        eng.setdefault("cooler", local(drive.pod_port(c, own.get("cooling", {}))))

    engine = Engine(k, eng)
    with part(k, "engine"), k.at(x=ex, y=l["engineY"], ry=0 if way > 0 else 180):
        engine.build()

    gear = {"gears": lay["gears"], "transverse": l["gearboxTransverse"], **own.get("gearbox", {})}
    x_in = flange - way * 0.002
    if l["rearTransaxle"]:
        # Behind the cabin: the box hangs ahead of the axle on the torque tube.
        x_box = c.rear + 0.36
        drive.torque_tube(c, x_in, x_box, l["engineY"], 0.29)
        drive.gearbox(c, {**gear, "x_in": x_box, "x_out": c.rear - 0.16, "on_engine": False})
    elif e["position"] == "front-mid":
        x_out = x_in - 0.56
        drive.gearbox(c, {**gear, "x_in": x_in, "x_out": x_out, "no_diff": True})
        drive.propshaft(c, x_out, c.rear + 0.13, 0.28, 0.3)
        drive.final_drive(c)
    elif e["position"] == "rear":
        drive.gearbox(c, {**gear, "x_in": x_in, "x_out": x_in + 0.6})
    elif c.gt:
        drive.gearbox(c, {**gear, "x_in": x_in, "x_out": min(x_in - 0.5, c.rear - 0.16)})
    else:
        drive.gearbox(c, {**gear, "x_in": x_in, "x_out": min(x_in - 0.55, c.rear - 0.12)})

    for front in (True, False):
        drive.suspension(c, front, {**_springs(lay, front), **own.get("suspension", {})})
    port = world(engine.coolant)
    (drive.cooling_gt if c.gt else drive.cooling_proto)(c, own.get("cooling", {}), port)
    drive.fuel(c, own.get("fuel", {}))
    if lay["hybrid"]:
        drive.hybrid(c, {"mgu_x": flange - 0.075, **own.get("hybrid", {})})
    trim = own.get("cabin", {})
    (cabin.cage if c.gt else cabin.monocoque)(c, trim)
    cabin.cockpit(c, trim)
    build.marks = k.marks
    return k.finish()


def _springs(lay, front):
    a = lay["architecture"]
    out = {}
    if lay["category"] != "LMGT3":
        out["kind"] = "pushrod"
        out["torsion"] = a["springMedium"] != "coil"
    return out


CABIN = ("chassis", "cockpit", "cockpit.wheel", "steering")


def split(groups):
    """The cabin shows through the glass, so it ships apart from the rest. Each
    lot comes with the points its labels lead to."""
    lots = {k: v for k, v in groups.items() if k[0] in CABIN}, {k: v for k, v in groups.items() if k[0] not in CABIN}
    return [(lot, {s: w for s, w in build.marks.items() if (s in CABIN) == (i == 0)}) for i, lot in enumerate(lots)]
