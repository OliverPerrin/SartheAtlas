"""Finds frames in which Blender left out a piece of the spray.

  python tools/film/holes.py <light> <spray> <shot>... [--sheets <folder>] [--from 0 --to 108]

A block of the cloud that is not drawn is a hole with straight sides, for one frame. wet.py keeps the
clouds a few millimetres apart, which took away its cause; this is how one would know if it came back.
The light in a hole is quite possible, so grade.py cannot tell. This sends its own few rays
through the simulated water, up to whatever stands in the way, and compares: where there is as much
water as in the frames before and after but clearly less light from it, a piece is missing.
Prints those frames, for rendering again; exit code 1 if there are any. Moving cars leave ragged
marks of up to two per cent of the picture; a sheet of all frames shows smaller holes to the eye:
blocks with straight sides. It takes the spray to be lit evenly: for a chase at night use lamps.py.
"""
import json
import os
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import OpenEXR
from PIL import Image
from scipy.ndimage import label

W, H, REACH = 160, 90, 260.0
BLOCK = 32
PART = 0.026  # of the picture


def density(path, points):
    """The water at each of `points`, rays x samples x 3."""
    raw = np.fromfile(path, np.uint8)
    count, cell = int(raw[:4].view(np.uint32)[0]), float(raw[4:8].view(np.float32)[0])
    if not count:
        return np.zeros(points.shape[:2], np.float32)
    b = raw[8:].reshape(count, 12 + 2 * BLOCK**3)
    at = b[:, :12].copy().view(np.int32) // BLOCK
    low = at.min(0) - 1
    where = np.zeros(at.max(0) - low + 2, np.int32)
    where[tuple((at - low).T)] = np.arange(1, count + 1)
    full = np.concatenate([np.zeros((1, BLOCK**3), np.uint16), b[:, 12:].copy().view(np.uint16)])
    i = np.rint(points / cell).astype(np.int32)
    block = i // BLOCK - low
    inside = ((block >= 0) & (block < where.shape)).all(-1)
    block, i = block[inside], i[inside] % BLOCK
    there = np.zeros(points.shape[:2], np.float32)
    there[inside] = full[where[tuple(block.T)], (i[:, 0] * BLOCK + i[:, 1]) * BLOCK + i[:, 2]] * (8 / 65535)
    return there


def water(path, points, step):
    """How much water lies on each ray."""
    return density(path, points) @ step


def shares(light, spray, shot, k):
    """For each part of the picture: the share of light the spray should take, and what it gave."""
    cues = json.load(open(f"{light}/cues-{shot}.json"))
    eye, way, lens = (np.array(cues[n][k], float) for n in ("eye", "way", "lens"))
    with OpenEXR.File(f"{light}/{shot}-{k:04d}.exr", separate_channels=True) as f:
        all_ = {n: c.pixels for p in f.parts for n, c in p.channels.items() if n.endswith(("Volume Direct.G", "Depth.Z"))}
    v = next(p for n, p in all_.items() if n.endswith(".G")).astype(np.float32)
    z = next(p for n, p in all_.items() if n.endswith(".Z")).astype(np.float32)
    h, w = v.shape[0] // H, v.shape[1] // W
    split = lambda a: a[: H * h, : W * w].reshape(H, h, W, w).transpose(0, 2, 1, 3).reshape(H, W, -1)
    given, far = split(v).mean(-1), np.minimum(split(z), REACH)
    far = np.median(far, -1)
    right = np.array([way[1], -way[0], 0]) / np.hypot(way[0], way[1])
    up = np.cross(right, way)
    x, y = np.meshgrid((np.arange(W) + 0.5) / W - 0.5, (0.5 - (np.arange(H) + 0.5) / H) * 9 / 16)
    rays = way + (x[..., None] * right + y[..., None] * up) * 36 / lens[0]
    # Closer steps near the camera, where a little water covers much of the picture.
    t = REACH * np.linspace(0, 1, 420) ** 1.5
    step, t = np.diff(t).astype(np.float32), (t[1:] + t[:-1]) / 2
    long = np.linalg.norm(rays, axis=-1)
    points = eye + rays.reshape(-1, 1, 3) * t[None, :, None]
    deep = 0
    for name in sorted(os.listdir(spray)):
        if name.startswith(f"{k:04d}-") and name.endswith(".blocks"):
            deep = deep + column(f"{spray}/{name}", points, step, t, far.ravel())
    return 1 - np.exp(-deep.reshape(H, W) * long), given


def column(path, points, step, t, far):
    """Water along each ray as far as it goes."""
    out = np.zeros(len(points), np.float32)
    for a in range(0, len(points), 3600):
        part = points[a : a + 3600]
        out[a : a + 3600] = water(path, part, step) if (far[a : a + 3600] >= REACH).all() else stopped(path, part, step, t, far[a : a + 3600])
    return out


def stopped(path, points, step, t, far):
    # Beyond what stands in the way there is no water for this ray: move those samples out of the world.
    points = np.where((t[None, :] < far[:, None])[..., None], points, 1e6)
    return water(path, points, step)


if __name__ == "__main__":
    args = sys.argv[1:]
    opt = {n: int(args.pop(args.index(n) + 1)) for n in ("--from", "--to") if n in args}
    sheets = args.pop(args.index("--sheets") + 1) if "--sheets" in args else None
    light, spray, *shots = [a for a in args if not a.startswith("-")]
    found = 0
    for shot in shots:
        have = [k for k in range(opt.get("--from", 0), opt.get("--to", 108)) if os.path.exists(f"{light}/{shot}-{k:04d}.exr")]
        with ThreadPoolExecutor(3) as pool:
            rows = dict(zip(have, pool.map(lambda k: shares(light, f"{spray}/{shot}", shot, k), have)))
        # What a full share of spray gives, everywhere and in every frame.
        rate = {k: np.where(s > 0.25, g / np.maximum(s, 0.05), np.nan) for k, (s, g) in rows.items()}
        # Through a windscreen the depth ends at the glass, and next to nothing is judged.
        judged = np.mean([np.isfinite(r).mean() for r in rate.values()]) if rate else 0
        print(f"{shot}: {len(have)} frames, {judged:.0%} of the picture judged" + ("" if judged > 0.1 else ", too little to say anything"), flush=True)
        maps = {}
        for k in have:
            near = [rate[j] for j in (k - 2, k - 1, k + 1, k + 2) if j in rate]
            if len(near) < 2:
                continue
            with np.errstate(all="ignore"), warnings.catch_warnings(action="ignore"):
                other = np.nanmedian(np.stack(near), 0)
                less = rate[k] / other
            parts, n = label(np.nan_to_num(less, nan=1.0) < 0.82)
            biggest = max(np.bincount(parts.ravel())[1:], default=0)
            maps[k] = np.nan_to_num(less, nan=0.0)
            if biggest >= PART * W * H:
                found += 1
                y, x = np.argwhere(parts == np.bincount(parts.ravel())[1:].argmax() + 1).mean(0)
                print("HOLE", f"{shot}-{k:04d}.exr", f"{biggest / (W * H):.1%} of the picture, about {x / W:.2f} across and {y / H:.2f} down", flush=True)
        if sheets:
            across = 9
            sheet = np.zeros((H * -(-len(have) // across), W * across))
            for i, k in enumerate(have):
                sheet[i // across * H : (i // across + 1) * H, i % across * W : (i % across + 1) * W] = maps.get(k, 0)
            Image.fromarray((np.clip(sheet - 0.4, 0, 1) * 255).astype(np.uint8)).save(f"{sheets}/{shot}.png")
    sys.exit(1 if found else 0)
