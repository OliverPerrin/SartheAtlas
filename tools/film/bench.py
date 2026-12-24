"""Which settings make a frame cheaper, and whether the picture pays for it.

  Blender ... film.py -- <assets> <out> --shot spray --scale 0.5 --samples 32 --bench plan.json
  python tools/film/bench.py <out> <log> [reference]

plan.json: {"frames": [40], "variants": [{"name": "base"}, {"name": "tile", "set": {"cycles.tile_size": 4096}}, ...]}.
`hide.tree` and the like leave objects out, to see what they cost. The variant called `reference`
(many samples) is the truth; every other is measured by how far its finished picture is from it,
in steps of 256. Two renders of the same settings with other seeds show how much of that is chance.
"""
import json
import os
import re
import sys

import numpy as np
from grade import LUMA, agx, read


def seen(path):
    """A frame as it would look, all at one exposure."""
    light, _, sky, _, whole = read(path, 0.45)
    return agx((light if whole else light + sky) * LEVEL, 1.5, 1.42) * 255


out, log = sys.argv[1:3]
truth = sys.argv[3] if len(sys.argv) > 3 else "reference"
runs = [(m[1], int(m[2]), json.loads(m[3])) for m in re.finditer(r"^BENCH (\S+) (\d+) (\[.*\])$", open(log).read(), re.M)]
for k in sorted({k for _, k, _ in runs}):
    if not os.path.exists(f"{out}/{truth}-{k:04d}.exr"):
        # Only how long, then.
        base = min(t[-1] for n, f, t in runs if f == k and n == "base")
        print(f"frame {k}   " + ", ".join(f"{n} {t[-1]} s ({t[-1] / base:.2f}x)" for n, f, t in runs if f == k))
        continue
    light = read(f"{out}/{truth}-{k:04d}.exr")[0]
    LEVEL = 0.30 / np.exp(np.log(np.maximum(light @ LUMA, 1e-4)).mean())
    best = seen(f"{out}/{truth}-{k:04d}.exr")
    base = min(t[-1] for n, f, t in runs if f == k and n == "base")
    print(f"frame {k}   seconds  against base   error  worst 0.1%  lighter by")
    for name, f, times in runs:
        if f != k or not os.path.exists(f"{out}/{name}-{k:04d}.exr"):
            continue
        off = seen(f"{out}/{name}-{k:04d}.exr") - best
        far = np.abs(off).max(2)
        print(f"  {name:<12}{min(times[-1:]):7.1f}{times[-1] / base:12.2f}x{np.sqrt((off**2).mean()):10.2f}{np.quantile(far, 0.999):10.1f}{(off @ LUMA).mean():+12.2f}")
