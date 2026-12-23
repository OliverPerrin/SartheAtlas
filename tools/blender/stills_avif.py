"""The path-traced stills as the site serves them.

  python tools/blender/stills_avif.py <folder of PNGs> [public/stills]     (needs Pillow with AVIF)

Each at full size, and 960 pixels wide as `-small` for cards.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

from PIL import Image


def save(job):
    source, out = job
    picture = Image.open(source).convert("RGB")
    picture.save(f"{out}.avif", quality=56, speed=3)
    small = picture.resize((960, round(picture.height * 960 / picture.width)), Image.LANCZOS)
    small.save(f"{out}-small.avif", quality=58, speed=2)
    return os.path.getsize(f"{out}.avif"), os.path.getsize(f"{out}-small.avif")


if __name__ == "__main__":
    source, target = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "public/stills"
    os.makedirs(target, exist_ok=True)
    names = sorted(f[:-4] for f in os.listdir(source) if f.endswith(".png"))
    with ProcessPoolExecutor(4) as pool:
        sizes = list(pool.map(save, [(f"{source}/{n}.png", f"{target}/{n}") for n in names]))
    big, small = (sum(s[k] for s in sizes) / max(len(sizes), 1) / 1000 for k in (0, 1))
    print(f"{len(names)} stills, {big:.0f} KB each and {small:.0f} KB small")
