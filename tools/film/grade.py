"""Turns the rendered light into pictures: haze, glow, exposure, film.

  python grade.py <exr folder> <png folder> [names...]     (needs numpy, OpenEXR, Pillow, scipy)

A shot's exposure is measured from its own frames and follows the light slowly,
the way a camera operator would; `KEY` says how bright each hour should feel.
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def read(path):
    """The scene, how much of each pixel it covers, the sky behind it, and distance."""
    import OpenEXR

    with OpenEXR.File(path, separate_channels=True) as f:
        found = {}
        for part in f.parts:
            for name, channel in part.channels.items():
                found[".".join(name.split(".")[-2:])] = channel.pixels.astype(np.float32)
    colour = lambda name: np.stack([found[f"{name}.{k}"] for k in "RGB"], -1)
    env = next(k.split(".")[0] for k in found if k.lower().startswith("env"))
    mist = next(found[k] for k in found if k.startswith("Mist"))
    return colour("Combined"), np.clip(found["Combined.A"], 0, 1), colour(env), mist


def measure(path):
    """How bright a frame is, and what colour: the middle of its tones, lamps left out.
    Then the colour of its sky, if it shows any."""
    light, cover, sky, _ = read(path)
    open_ = cover[::4, ::4] < 0.02
    air = np.median(sky[::4, ::4][open_], 0).tolist() if open_.sum() > 400 else [np.nan] * 3
    x = (light + sky)[::4, ::4].reshape(-1, 3)
    y = np.maximum(x @ LUMA, 1e-6)
    top = np.quantile(y, 0.97)
    return [float(np.exp(np.log(np.minimum(y, top)).mean())), *x[y <= top].mean(0).tolist(), *air]


def airs(rows):
    """The colour of the air through a shot. It follows the sky slowly, and frames
    that show none take it from the nearest that do: haze must not come and go
    with a glimpse of sky."""
    from scipy.ndimage import gaussian_filter1d

    sky, at = rows[:, 4:7], np.arange(len(rows))
    known = ~np.isnan(sky[:, 0])
    if not known.any():
        return rows[:, 1:4]
    held = np.stack([np.interp(at, at[known], np.log(np.maximum(sky[known, k], 1e-7))) for k in range(3)], -1)
    return np.exp(gaussian_filter1d(held, 8, axis=0, mode="nearest"))


def blur(a, sigma):
    from scipy.ndimage import gaussian_filter

    return np.stack([gaussian_filter(a[..., k], sigma, mode="nearest") for k in range(3)], -1)


def shrink(a, k):
    h, w = a.shape[0] // k * k, a.shape[1] // k * k
    return a[:h, :w].reshape(h // k, k, w // k, k, -1).mean((1, 3))


def bloom(light, white, amount):
    """Light spreads in the lens, more of it the brighter it is."""
    from scipy.ndimage import zoom

    h, w = light.shape[:2]
    over = np.pad(np.minimum(light, white * 260), ((0, -h % 8), (0, -w % 8), (0, 0)), mode="edge")
    over = over * np.clip((over @ LUMA) / white - 0.75, 0, 1)[..., None]
    out = np.zeros_like(light)
    for k, sigma, weight in ((2, 1.0, 0.46), (4, 2.4, 0.30), (8, 4.5, 0.17), (8, 13, 0.07)):
        s = blur(shrink(over, k), sigma * w / 1600)
        big = zoom(s, (k, k, 1), order=1, grid_mode=True, mode="nearest")
        out += big[:h, :w] * weight
    return light + out * amount


INSET = np.array([[0.856627153315983, 0.0951212405381588, 0.0482516061458583],
                  [0.137318972929847, 0.761241990602591, 0.101439036467562],
                  [0.11189821299995, 0.0767994186031903, 0.811302368396859]], np.float32)
OUTSET = np.array([[1.1271005818144368, -0.11060664309660323, -0.016493938717834573],
                   [-0.1413297634984383, 1.157823702216272, -0.016493938717834257],
                   [-0.14132976349843826, -0.11060664309660294, 1.2519364065950405]], np.float32)
TO2020 = np.array([[0.6274, 0.3293, 0.0433], [0.0691, 0.9195, 0.0113], [0.0164, 0.0880, 0.8956]], np.float32)
FROM2020 = np.array([[1.6605, -0.5876, -0.0728], [-0.1246, 1.1329, -0.0083], [-0.0182, -0.1006, 1.1187]], np.float32)


def agx(x, contrast=1.16, colour=1.22):
    """Blender's AgX, as three.js writes it, with a little more contrast."""
    x = np.maximum(x @ TO2020.T, 1e-10) @ INSET.T
    x = np.clip((np.log2(np.maximum(x, 1e-10)) + 12.47393) / 16.5, 0, 1)
    x2 = x * x
    x4 = x2 * x2
    x = 15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + 0.4298 * x2 + 0.1191 * x - 0.00232
    x = np.maximum(x, 0) ** contrast
    grey = (x @ LUMA)[..., None]
    x = grey + (x - grey) * colour
    x = np.maximum(x @ OUTSET.T, 0) ** 2.2
    x = np.clip(x @ FROM2020.T, 0, 1)
    return np.where(x < 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def picture(job):
    from PIL import Image

    from scipy.ndimage import gaussian_filter

    path, out, exposure, cast, air, look = job
    light, cover, sky, mist = read(path)
    # Air: what is far away takes the colour of the sky above the horizon.
    air = np.array(air, np.float32)
    far = np.clip((mist - (1 - cover)) / np.maximum(cover, 0.05), 0, 1) * 4000
    # Leaves leave gaps in what is known of the distance: fill them from around.
    sure = cover * (far > 1)
    thick = gaussian_filter((1 - np.exp(-far / look["clear"])) * sure, 1.6) / np.maximum(gaussian_filter(sure, 1.6), 1e-3)
    thick = np.clip(thick, 0, 1)[..., None]
    light = light * (1 - thick) + air * look.get("air", 0.75) * thick * cover[..., None] + sky
    light = np.maximum(light, 0) * exposure * np.array(cast, np.float32) * np.array(look.get("tint", (1, 1, 1)), np.float32)
    light = bloom(light, 1.6, look.get("bloom", 0.10))
    x = agx(light, look.get("contrast", 1.42), look.get("colour", 1.38))
    h, w = x.shape[:2]
    v, u = np.mgrid[-1:1:h * 1j, -1:1:w * 1j].astype(np.float32)
    x = x * (1 - 0.07 * np.clip(u * u * 0.8 + v * v * 0.6 - 0.35, 0, 1))[..., None]
    rng = np.random.default_rng(int(path[-8:-4]))
    x = x + rng.normal(0, 0.0035, (h, w, 1)).astype(np.float32)
    Image.fromarray((np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)).save(out)


DAY = {"contrast": 1.6, "colour": 1.42, "tint": (1.03, 1.0, 0.96)}
LOOKS = {
    # key: how light the middle of the picture is, at the first and the last frame;
    # clear: metres one can see; air: how much of the sky's light the haze carries;
    # eye: how far the camera's white follows the light, as an operator would set it.
    "pits": {"key": (0.25, 0.25), "clear": 9000, **DAY},
    "chicane": {"key": (0.25, 0.23), "clear": 9000, **DAY},
    "sunset": {"key": (0.15, 0.115), "clear": 3200, "bloom": 0.16, "tint": (1.08, 1.0, 0.86), "colour": 1.4, "contrast": 1.2, "eye": 0.1},
    "dusk": {"key": (0.09, 0.045), "clear": 3200, "bloom": 0.12, "colour": 1.1, "contrast": 1.2, "eye": 0.45},
    "straight": {"key": (0.030, 0.034), "clear": 5000, "bloom": 0.09, "colour": 0.95, "eye": 0.22},
    "floodlit": {"key": (0.095, 0.10), "clear": 5000, "bloom": 0.12, "colour": 1.15},
    "dawn": {"key": (0.08, 0.14), "clear": 900, "bloom": 0.14, "colour": 1.2, "contrast": 1.2, "eye": 0.4},
    "esses": {"key": (0.23, 0.25), "clear": 6000, **DAY},
    "flag": {"key": (0.22, 0.23), "clear": 9000, "air": 0.45, **DAY},
}

if __name__ == "__main__":
    source, target = sys.argv[1:3]
    os.makedirs(target, exist_ok=True)
    files = sorted(f for f in os.listdir(source) if f.endswith(".exr") and ".part" not in f)
    if sys.argv[3:]:
        files = [f for f in files if any(f.startswith(n + "-") for n in sys.argv[3:])]
    with ProcessPoolExecutor(6) as pool:
        levels = dict(zip(files, pool.map(measure, [f"{source}/{f}" for f in files], chunksize=2)))
        jobs = []
        for shot in sorted({f[:-9] for f in files}):
            mine = [f for f in files if f[:-9] == shot]
            look = LOOKS[shot.replace("-tall", "")]
            at = np.array([int(f[-8:-4]) for f in mine], float) / 107
            rows = np.array([levels[f] for f in mine])
            seen = np.log(np.maximum(rows[:, :4], 1e-7))
            # A smooth curve through the shot's own brightness: no pumping.
            if len(mine) > 12:
                seen = np.stack([np.polyval(np.polyfit(at, seen[:, k], 3), at) for k in range(4)], -1)
            for f, t, row, air in zip(mine, at, seen, airs(rows)):
                key = look["key"][0] ** (1 - t) * look["key"][1] ** t
                level, rgb = np.exp(row[0]), np.exp(row[1:])
                cast = (rgb / (rgb @ LUMA)) ** -look.get("eye", 0.2)
                jobs.append((f"{source}/{f}", f"{target}/{f[:-4]}.png", key / level, (cast / (cast @ LUMA)).tolist(), air.tolist(), look))
        list(pool.map(picture, jobs, chunksize=2))
    print("graded", len(jobs), {k: round(v[0], 4) for k, v in list(levels.items())[:: max(1, len(levels) // 9)]})
