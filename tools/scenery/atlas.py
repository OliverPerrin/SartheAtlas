"""Lay the renders from impostors.py out as the two sheets the site uses.

    python tools/scenery/atlas.py <folder of EXRs> <folder for PNGs>

`*-colour.png` holds the trees' own colour, already darker deep in the crown.
`*-shape.png` holds the normal across (red) and up (green) as seen by the eye,
and in blue what the tree covers. Needs numpy, pillow and OpenEXR.
"""
import json
import math
import os
import sys

import numpy as np
import OpenEXR
from PIL import Image

source, out = sys.argv[1:3]
sizes = json.load(open(os.path.join(source, "sizes.json")))
names = list(sizes)


def srgb(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055)


def read(path, up, turn, size):
    # Blender writes each pass as a part of its own.
    parts = {part.name().split(".")[-1]: part.channels for part in OpenEXR.File(path).parts}

    def get(name):
        found = {n.split(".")[-1]: np.asarray(c.pixels, np.float32) for n, c in parts[name].items()}
        return found[name] if name in found else np.stack([found[k] for k in "XYZ"], -1)

    alpha = np.clip(get("Combined")[..., 3], 0, 1)
    safe = np.maximum(alpha, 1e-3)[..., None]
    colour, normal = get("Diffuse Color")[..., :3] / safe, get("Normal")[..., :3]
    place, shut = get("Position")[..., :3], get("Ambient Occlusion")[..., :3].mean(-1) / safe[..., 0]
    # Leaves face every way; a crown is lit as a whole. Lean each normal
    # towards the shape of the crown it belongs to.
    crown = place - [0, 0, size["high"] * 0.55]
    crown = crown / [size["wide"], size["wide"], size["high"] * 0.55]
    unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-4)
    n = unit(unit(normal) * 0.55 + unit(crown) * 0.75)
    a, e = turn, math.radians(up)
    right = np.array([math.cos(a), math.sin(a), 0])
    way = np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])
    top = np.cross(way, right)
    deep = np.clip(np.linalg.norm(crown, axis=-1), 0, 1)
    shade = np.clip(0.35 + 0.65 * np.clip(shut, 0, 1), 0, 1) * (0.62 + 0.38 * deep)
    return np.clip(colour, 0, 1) * shade[..., None], np.stack([n @ right, n @ top], -1), alpha


def spread(colour, alpha):
    """Carry the leaves' colour outwards, so that no edge is ringed with black."""
    solid = alpha > 0.35
    total, weight = colour * solid[..., None], solid.astype(np.float32)
    result, done = np.where(solid[..., None], colour, 0), solid.copy()
    size = 1
    while size * 2 <= colour.shape[0]:
        size *= 2
        h, w = (s // size * size for s in alpha.shape)
        pool = lambda v: v[:h, :w].reshape(h // size, size, w // size, size, -1).sum((1, 3))
        c, n = pool(total), pool(weight[..., None])
        big = np.repeat(np.repeat(c / np.maximum(n, 1e-6), size, 0), size, 1)
        has = np.repeat(np.repeat(n[..., 0] > 0, size, 0), size, 1)
        fill = ~done[:h, :w] & has
        result[:h, :w][fill] = big[fill]
        done[:h, :w] |= fill
    return result


SHEETS = {
    "side": (512, 8, [("side", 0, t, 4) for t in range(4)]),
    "far": (160, 19, [("far", u, t, 6 if u < 90 else 1) for u in (12, 36, 62, 90) for t in range(6 if u < 90 else 1)]),
}
for sheet, (pixels, across, views) in SHEETS.items():
    frames = []
    for name in names:
        for kind, up, turn, count in views:
            path = os.path.join(source, f"{name}-{kind}-{up}-{turn}.exr")
            frames.append(read(path, up, math.tau * turn / count, sizes[name]))
    down = math.ceil(len(frames) / across)
    colours = np.zeros((down * pixels, across * pixels, 3), np.float32)
    shapes = np.zeros_like(colours)
    for i, (colour, normal, alpha) in enumerate(frames):
        r, c = i // across * pixels, i % across * pixels
        colours[r : r + pixels, c : c + pixels] = srgb(spread(colour, alpha))
        shapes[r : r + pixels, c : c + pixels] = np.concatenate([normal * 0.5 + 0.5, alpha[..., None]], -1)
    for kind, image in (("colour", colours), ("shape", shapes)):
        Image.fromarray((np.clip(image, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, f"trees-{sheet}-{kind}.png"))
    print(sheet, colours.shape, len(frames))
