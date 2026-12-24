"""What the film's captions say: who is in each shot, who is ahead, and by how much.

  python tools/film/graphics.py <folder with cues-*.json> src/data/filmGraphics.json

The gap is the film's own: the way between two cars of one class over the speed of the one behind,
twice a second. A car being lapped has no gap to anybody.
"""
import glob
import json
import sys

import numpy as np

folder, target = sys.argv[1:3]
out = {}
for path in sorted(glob.glob(f"{folder}/cues-*.json")):
    c = json.load(open(path))
    cars = [{**car, "p": np.array(car["place"])[:, :2], "v": np.array(car["speed"])[:, 0]} for car in c["cars"]]
    first = cars[0]
    way = np.gradient(first["p"], axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    others = [car for car in cars[1:] if car["class"] == first["class"]]
    shot = {"cars": [first["file"].split("-")[-1]]}
    if others:
        ahead = lambda car: ((car["p"] - first["p"]) * way).sum(1)
        near = min(others, key=lambda car: np.abs(ahead(car)).mean())
        far = ahead(near)
        lead, chase = (near, first) if far.mean() > 0 else (first, near)
        every = max(1, c["fps"] // 2)
        shot = {"cars": [lead["file"].split("-")[-1], chase["file"].split("-")[-1]],
                "gap": [round(float(g), 2) for g in (np.abs(far) / np.maximum(chase["v"], 5))[::every]]}
    if c.get("replay"):
        shot["replay"] = True
    out[c["shot"]] = shot
json.dump(out, open(target, "w"), indent=2)
print(json.dumps(out)[:600])
