"""Fine grain of asphalt (red), grass (green) and gravel (blue) in one picture.

    python tools/scenery/grain.py <poly haven folder> <folder for the PNG>

Only what is finer than about half a metre is kept, around a middle grey, so it
can be laid over the aerial photograph without changing its colours.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

source, out = sys.argv[1:3]
layers = []
for name in ("asphalt_track", "grass_ground", "gravel_ground_01"):
    picture = Image.open(os.path.join(source, name, "Diffuse.jpg")).convert("L").resize((1024, 1024), Image.LANCZOS)
    v = np.asarray(picture, np.float32) / 255
    v = v - gaussian_filter(v, 70, mode="wrap")
    layers.append(np.clip(0.5 + v / v.std() * 0.13, 0, 1))
Image.fromarray((np.stack(layers, -1) * 255).astype(np.uint8)).save(os.path.join(out, "grain.png"))
