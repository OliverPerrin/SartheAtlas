"""What is written and lit in the cabin of the onboard car: the steering wheel's display frame by
frame, with speed and gear from the film's own cues, and what is stuck to the roof.

  Blender ... film.py -- <assets> <cues> --shot screen --cues
  python tools/film/dials.py <cues>/cues-screen.json <assets>

Writes <assets>/dials/<shot>/NNNN.png, revs.json, map.png and drill.png. What the mirror shows is
rendered (film.py --rear) and then made into rear-NNNN.png beside them:

  python tools/film/dials.py --rear <folder of rear-NNNN.exr> <assets>/dials/screen
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sound  # noqa: E402

WHITE, DIM, LINE = "#f2f5f5", "#8d999c", "#59656a"


def sheet(size, ground, font):
    im = Image.new("RGBA", size, ground)
    d = ImageDraw.Draw(im)

    def say(text, x, y, height, colour=WHITE, anchor="ms", bold=0):
        d.text((x, y), text, colour, ImageFont.truetype(font, height), anchor, stroke_width=bold, stroke_fill=colour)

    return im, d, say


def draw(speed, gear, position, frame, font):
    """The display on the wheel: white on black, thin lines, the gear in the middle."""
    im, d, say = sheet((1120, 700), "#010203", font)
    d.rectangle([0, 0, 1120, 74], "#10171a")
    d.rectangle([0, 0, 190, 74], "#1759b8")
    say("WET 2", 95, 56, 52)
    t = 137.42 + frame / 24
    say(f"{int(t // 60)}:{t % 60:05.2f}", 560, 57, 54)
    say(f"P{position}", 1096, 57, 54, WHITE, "rs")
    for x in (352, 768):
        d.line([x, 74, x, 566], LINE, 4)
    for y in (238, 402):
        d.line([0, y, 352, y], LINE, 4)
        d.line([768, y, 1120, y], LINE, 4)
    d.line([0, 566, 1120, 566], LINE, 4)

    def cell(x, y, name, value, tone=WHITE):
        say(name, x + 16, y + 38, 30, DIM, "ls")
        say(value, x + 336, y + 142, 104 if len(value) < 6 else 84, tone, "rs")

    cell(0, 74, "KM/H", str(round(speed)))
    # The gap to his best: he loses a little in the other car's spray.
    cell(0, 238, "DELTA", f"+{1.42 + 0.0021 * frame:.2f}", "#ff7a62")
    cell(0, 402, "LAST", "4:08.3")
    cell(768, 74, "ENERGY", f"{41.6 - 0.0035 * frame:.1f}")
    cell(768, 238, "BIAS", "50.5")
    cell(768, 402, "TYRE °C", f"{61 + 0.01 * frame:.0f}")
    say(str(gear), 560, 512, 500, WHITE, "ms", 6)
    for i, (name, value, colour) in enumerate(zip(("TC", "CUT", "SLIP", "MGU", "MAP", "DIFF"), "964352", ("#1759b8", "#1759b8", "#1759b8", "#b3202a", "#b87a10", "#1c7a42"))):
        x = 8 + i * 186
        d.rectangle([x, 580, x + 174, 692], "#0c1214")
        d.rectangle([x, 580, x + 74, 692], colour)
        say(name, x + 37, 648, 30)
        say(value, x + 124, 676, 92)
    return im


def circuit(laps, font):
    """A paper map of the lap, as crews tape it to the roof: a black line and the corners' numbers."""
    im, d, say = sheet((1100, 620), (0, 0, 0, 0), font)
    d.rounded_rectangle([6, 6, 1094, 614], 60, "#e9e4d6")
    p = np.stack([laps["x"], laps["z"]], -1)
    p = p - p.mean(0)
    # Laid out along its longest side.
    way = np.linalg.eigh(np.cov(p.T))[1][:, 1]
    p = p @ np.array([[way[0], -way[1]], [way[1], way[0]]])
    p = p - (p.max(0) + p.min(0)) / 2
    p = p * min(930 / np.ptp(p[:, 0]), 440 / np.ptp(p[:, 1])) + (550, 310)
    for x, y in p:
        d.ellipse([x - 6, y - 6, x + 6, y + 6], "#15171a")
    middle, last = p.mean(0), None
    for corner in laps["corners"]:
        k = int(corner["fraction"] * len(p)) % len(p)
        along = p[(k + 8) % len(p)] - p[k - 8]
        out = np.array([along[1], -along[0]]) / (np.linalg.norm(along) + 1e-9)
        at = p[k] + out * (np.sign(out @ (p[k] - middle)) or 1) * 40
        if last is None or np.linalg.norm(at - last) > 46:
            say(str(corner["number"]), *(at + (0, 13)), 38, "#15171a")
            last = at
    a, b = p[0], p[12] - p[0]
    side = np.array([b[1], -b[0]]) / np.linalg.norm(b) * 22
    d.line([tuple(a - side), tuple(a + side)], "#b3202a", 12)
    return im


def drill(font):
    """What to do when the car has stopped, in three columns of yellow on black."""
    im, d, say = sheet((1900, 520), (0, 0, 0, 0), font)
    d.rounded_rectangle([4, 4, 1896, 516], 26, "#050505")
    columns = [
        ("START", ["Car still, foot on brake", "Master ON, wait 10 s", "Dash check: no alarm", "Neutral, then START", "Oil pressure > 3 bar", "First gear, go on green"]),
        ("PIT STOP", ["Limiter ON at the board", "Neutral, engine OFF", "Belts, radio, drink", "Display to page 3", "Car down: START", "Limiter OFF at the line"]),
        ("STUCK", ["Reverse: hold OK + N", "No drive: pump to 2", "Reset: OFF, wait 5 s, ON", "Lights and wiper ON", "Tell the pit, then go", "No change: box, box"]),
    ]
    for i, (head, lines) in enumerate(columns):
        say(head, 50 + i * 632, 76, 50, "#a99a35", "ls", 1)
        for j, line in enumerate(lines[:6]):
            say("•  " + line, 50 + i * 632, 148 + j * 66, 43, "#8f832f", "ls")
    return im


def mirror(folder, to):
    """The roof camera's light as its screen shows it: a flat picture, cool, and the wrong way round."""
    import glob

    import OpenEXR

    for path in sorted(glob.glob(f"{folder}/rear-[0-9]*.exr")):
        with OpenEXR.File(path, separate_channels=True) as f:
            found = {".".join(n.split(".")[-2:]): c.pixels.astype(np.float32) for part in f.parts for n, c in part.channels.items()}
        a = np.stack([found[f"Combined.{c}"] for c in "RGB"], -1).clip(0, 1e4)
        level = np.quantile(a @ np.array([0.2126, 0.7152, 0.0722]), 0.9)
        a = 1 - np.exp(-a / level * 1.05 * np.array([0.90, 1.02, 0.98]))
        a = 0.012 + 0.988 * a**1.12
        a = np.where(a < 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)
        name = os.path.basename(path)[:-4]
        Image.fromarray((a[:, ::-1] * 255 + 0.5).astype(np.uint8)).save(f"{to}/{name}.png")


if __name__ == "__main__":
    if sys.argv[1] == "--rear":
        mirror(sys.argv[2], sys.argv[3])
        sys.exit()
    cues, assets = json.load(open(sys.argv[1])), sys.argv[2]
    car, to, font = cues["cars"][0], f"{assets}/dials/{cues['shot']}", f"{assets}/font.ttf"
    os.makedirs(to, exist_ok=True)
    circuit(json.load(open(f"{assets}/laps.json")), font).save(f"{to}/map.png")
    drill(font).save(f"{to}/drill.png")
    v = np.array([s[0] for s in car["speed"]])
    top = sound.tops(car["class"])
    # Where he lies in the race is what the page's caption says of him.
    graphics = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../src/data/filmGraphics.json")))
    position = graphics[cues["shot"]]["cars"].index(car["file"].split("-")[-1]) + 1
    # The gears change when one hears them change.
    gear = [int(np.searchsorted(top, v[0]))]
    for x in v[1:]:
        g = gear[-1]
        gear.append(g + 1 if x > top[g] and g < len(top) - 1 else g - 1 if g and x < 0.905 * top[g - 1] else g)
    for k, (x, g) in enumerate(zip(v, gear)):
        draw(x * 3.6, g + 1, position, k, font).convert("RGB").save(f"{to}/{k:04d}.png")
    json.dump([round(float(x / top[g]), 4) for x, g in zip(v, gear)], open(f"{to}/revs.json", "w"))
    print(len(v), "pictures,", f"{v.min() * 3.6:.0f}-{v.max() * 3.6:.0f} km/h, gears {sorted({g + 1 for g in gear})}")
