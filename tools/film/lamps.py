"""Finds frames in which a piece of the spray is missing, in a shot lit by lamps that ride with the camera.

  python tools/film/lamps.py <light> <spray> <shot> [--without <cloud> <frame>]

holes.py takes the spray to be lit evenly, and at night it is not: near water in the headlights is
bright, far water dark. But the lamps keep their place before the camera, so how strongly each distance
is lit is the same in every frame. This learns it, for every ray, from the simulated water and the
other frames, forecasts each frame and compares. `--without` takes a cloud (0, 1, wide) out of one
frame first, to see that the loss would be found. Exit code 1 if a frame falls short.
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import OpenEXR
from scipy.ndimage import label
from scipy.optimize import nnls

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import holes

W, H = 48, 27
RINGS = np.array([0.3, 1.5, 3, 5, 8, 12, 18, 28, 45, 80.0])  # distances that are lit alike, in metres
STEPS = 25
AT = np.concatenate([np.linspace(a, b, STEPS + 1)[:-1] + (b - a) / STEPS / 2 for a, b in zip(RINGS, RINGS[1:])])
STEP = np.repeat(np.diff(RINGS) / STEPS, STEPS)
PART, SHORT = 0.026, 0.65  # of the picture; of the light forecast


def seen(there):
    """The share of light each sample sends to the camera, dimmed by the water before it."""
    return there * np.exp(-np.cumsum(there * STEP, 1)) * STEP


def look(light, spray, shot, k, without):
    cues = json.load(open(f"{light}/cues-{shot}.json"))
    eye, way, lens = (np.array(cues[n][k], float) for n in ("eye", "way", "lens"))
    right = np.array([way[1], -way[0], 0]) / np.hypot(way[0], way[1])
    x, y = np.meshgrid((np.arange(W) + 0.5) / W - 0.5, (0.5 - (np.arange(H) + 0.5) / H) * 9 / 16)
    rays = (way + (x[..., None] * right + y[..., None] * np.cross(right, way)) * 36 / lens[0]).reshape(-1, 3)
    with OpenEXR.File(f"{light}/{shot}-{k:04d}.exr", separate_channels=True) as f:
        found = {n[-1]: c.pixels for p in f.parts for n, c in p.channels.items() if n.endswith(("Volume Direct.G", "Depth.Z"))}
    h, w = found["G"].shape[0] // H, found["G"].shape[1] // W
    split = lambda a: a[: H * h, : W * w].astype(np.float32).reshape(H, h, W, w).transpose(0, 2, 1, 3).reshape(H * W, -1)
    given, far = split(found["G"]).mean(-1), np.median(np.minimum(split(found["Z"]), 1e4), -1)
    points, near = eye + rays[:, None] * AT[None, :, None], AT[None] < far[:, None]
    names = sorted(n for n in os.listdir(spray) if n.startswith(f"{k:04d}-") and n.endswith(".blocks"))
    clouds = {n[5:-7]: holes.density(f"{spray}/{n}", points) * near for n in names}
    there = sum(clouds.values())
    whole = np.maximum(seen(there).sum(1), 1e-9)
    share = {n: 1 - seen(there - c).sum(1) / whole for n, c in clouds.items()}
    if without and int(without[1]) == k:
        given = given * (1 - share[without[0]])
    return given, seen(there).reshape(W * H, -1, STEPS).sum(-1), share


if __name__ == "__main__":
    args = sys.argv[1:]
    without = args[args.index("--without") + 1 :][:2] if "--without" in args else None
    light, spray, shot = args[:3]
    have = [k for k in range(108) if os.path.exists(f"{light}/{shot}-{k:04d}.exr")]
    if len(have) < 24:
        sys.exit(f"{shot}: {len(have)} frames are too few to learn the light from")
    with ThreadPoolExecutor(3) as pool:
        given, rings, share = zip(*pool.map(lambda k: look(light, f"{spray}/{shot}", shot, k, without), have))
    given, rings, fold = np.stack(given), np.stack(rings), np.arange(len(have)) % 6
    hoped = np.zeros_like(given)
    for r in range(W * H):
        for f in range(6):  # no frame helps to forecast itself
            hoped[fold == f, r] = rings[fold == f, r] @ nnls(rings[fold != f, r], given[fold != f, r])[0]
    ratio, bright = given / np.maximum(hoped, 1e-9), hoped > np.percentile(hoped, 40)
    print(f"{shot}: {len(have)} frames, picture and forecast agree to {np.corrcoef(hoped[bright], given[bright])[0, 1]:.3f}")
    short = set()
    for i, k in enumerate(have):
        parts, _ = label(((ratio[i] < SHORT) & bright[i]).reshape(H, W))
        biggest = max(np.bincount(parts.ravel())[1:], default=0) / (W * H)
        if biggest >= PART:
            short.add(k)
            print("SHORT", f"{shot}-{k:04d}.exr", f"{biggest:.1%} of the picture")
    for cloud in sorted(set().union(*share)):  # each cloud where the picture hangs on it, faint edges too
        judged = {}
        for i, k in enumerate(have):
            on = (share[i].get(cloud, np.zeros(W * H)) > 0.5) & (hoped[i] > np.percentile(hoped[i], 8))
            if on.sum() >= 20:
                judged[k] = float(np.median(ratio[i][on]))
        low = {k: v for k, v in judged.items() if v < SHORT}
        short |= set(low)
        print(f"cloud {cloud}: can be judged in {len(judged)} frames" + (f", least {min(judged.values()):.2f} of the forecast" if judged else ""))
        for k in low:
            print("SHORT", f"{shot}-{k:04d}.exr", f"cloud {cloud} gives {low[k]:.2f} of the forecast")
    sys.exit(1 if short else 0)
