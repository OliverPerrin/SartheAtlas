"""The pictures from portraits.py, as the site shows them.

  python tools/film/portraits_avif.py <png folder> public/studies

`front` becomes entry-<number>.avif, `side` becomes side-<number>.avif and `wide`
becomes wide-<car>.avif, with a copy of half the size. Needs numpy and Pillow with AVIF.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def faded(picture):
    """The floor's light runs out before the edges, so the picture has none."""
    a = np.asarray(picture.convert("RGB"), np.float32)
    h, w = a.shape[:2]
    y, x = (np.arange(h) + 0.5) / h, (np.arange(w) + 0.5) / w
    across = smooth(0, 0.13, x) * smooth(0, 0.13, 1 - x)
    down = smooth(0, 0.08, y) * smooth(0, 0.24, 1 - y)
    a = np.clip((a - 3) * (255 / 252), 0, 255) * (across[None, :, None] * down[:, None, None])
    # A little noise, or the dark would show its steps.
    a += np.random.default_rng(3).normal(0, 0.6, (h, w, 1))
    return Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8))


def save(job):
    source, target, name = job
    design, number, view = name[:-4].rsplit("-", 2)
    picture = Image.open(f"{source}/{name}")
    if view == "side":
        picture.resize((960, 285), Image.LANCZOS).save(f"{target}/side-{number}.avif", quality=62, speed=3)
    elif view == "front":
        faded(picture).resize((1200, 750), Image.LANCZOS).save(f"{target}/entry-{number}.avif", quality=60, speed=3)
    else:
        whole = faded(picture)
        whole.save(f"{target}/wide-{design}.avif", quality=62, speed=3)
        whole.resize((whole.width // 2, whole.height // 2), Image.LANCZOS).save(f"{target}/wide-{design}-small.avif", quality=62, speed=3)


if __name__ == "__main__":
    source, target = sys.argv[1:3]
    os.makedirs(target, exist_ok=True)
    names = sorted(n for n in os.listdir(source) if n.endswith(".png") and ".part" not in n)
    with ProcessPoolExecutor(6) as pool:
        list(pool.map(save, [(source, target, n) for n in names]))
    print(len(names), "pictures,", sum(os.path.getsize(f"{target}/{n}") for n in os.listdir(target)) // 1000, "KB in all")
