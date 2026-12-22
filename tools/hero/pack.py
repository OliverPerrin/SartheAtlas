"""Turns the lights rendered by scene.py into the page's pictures.

  Blender -b -P tools/hero/pack.py -- <renders> <png folder> [wide|tall]

Values are stored as (x / headroom) ^ (1 / 2.2); the page undoes it
(HEADROOM in src/components/HeroScene.tsx). Lamps get their glare here, so it
is light spreading in the lens and not a sprite laid on top.
"""
import os
import sys

import bpy
import numpy as np

src, dst, *frames = sys.argv[sys.argv.index("--") + 1 :]
os.makedirs(dst, exist_ok=True)


def load(path):
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "Non-Color"
    w, h = im.size
    p = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(p)
    bpy.data.images.remove(im)
    return p.reshape(h, w, 4)


def save(name, rgb):
    h, w = rgb.shape[:2]
    if rgb.ndim == 2:
        rgb = np.repeat(rgb[..., None], 3, -1)
    im = bpy.data.images.new("out", w, h)
    im.colorspace_settings.name = "Non-Color"
    # Half a step of noise keeps the smooth road and sky from banding.
    noise = np.random.default_rng(1).uniform(-0.5, 0.5, rgb.shape) / 255
    x = np.clip(rgb + noise, 0, 1)
    im.pixels.foreach_set(np.concatenate([x, np.ones((h, w, 1))], -1).astype(np.float32).ravel())
    im.filepath_raw = os.path.join(dst, name + ".png")
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def half(x):
    h, w = x.shape[0] // 2 * 2, x.shape[1] // 2 * 2
    x = x[:h, :w]
    return (x[::2, ::2] + x[1::2, ::2] + x[::2, 1::2] + x[1::2, 1::2]) / 4


def soften(x):
    k = np.array([1, 4, 6, 4, 1], np.float32) / 16
    for axis in (0, 1):
        pad = np.pad(x, [(2, 2) if a == axis else (0, 0) for a in range(3)], mode="edge")
        x = sum(k[i] * np.take(pad, range(i, i + x.shape[axis]), axis) for i in range(5))
    return x


def grow(x, shape):
    ys = (np.arange(shape[0]) + 0.5) * x.shape[0] / shape[0] - 0.5
    xs = (np.arange(shape[1]) + 0.5) * x.shape[1] / shape[1] - 0.5
    y0, x0 = np.clip(np.floor(ys).astype(int), 0, x.shape[0] - 1), np.clip(np.floor(xs).astype(int), 0, x.shape[1] - 1)
    y1, x1 = np.minimum(y0 + 1, x.shape[0] - 1), np.minimum(x0 + 1, x.shape[1] - 1)
    fy, fx = np.clip(ys - y0, 0, 1)[:, None, None], np.clip(xs - x0, 0, 1)[None, :, None]
    return (x[y0][:, x0] * (1 - fx) + x[y0][:, x1] * fx) * (1 - fy) + (x[y1][:, x0] * (1 - fx) + x[y1][:, x1] * fx) * fy


def glare(x, strength):
    """Bright points bleed over several widths, as they do in glass."""
    level, out = np.clip(x, 0, 60), 0
    for i, share in enumerate((0, 0.32, 0.26, 0.2, 0.14, 0.1, 0.07)):
        level = soften(half(level))
        if share:
            out = out + share * grow(level, x.shape)
    return x + out * strength


for frame in frames or ["wide", "tall"]:
    for file in sorted(os.listdir(src)):
        if not file.startswith(frame + "-") or not file.endswith(".exr"):
            continue
        name = file[:-4]
        light = name.split("-")[1]
        p = load(os.path.join(src, file))
        if light == "matte":
            a = np.clip(p[..., 3], 0, 1)
            far = np.where(a > 0.05, p[..., 0] / np.maximum(a, 0.05), 1)
            save(f"{frame}-depth", np.clip(far, 0, 1))
            continue
        x = p[..., :3]
        room = 1.0 if light in ("dome", "west", "east") else 3.0
        if light in ("lamps", "track"):
            room = 6.0
            x = glare(x, 0.2 if light == "lamps" else 0.15)
        if light == "dome":
            save(f"{frame}-matte", np.clip(p[..., 3], 0, 1))
        save(name, (np.clip(x, 0, room) / room) ** (1 / 2.2))
        print("PACKED", name, "peak", float(x.max()), flush=True)
