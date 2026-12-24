"""Takes the seams out of spray at night.

Where a ray crosses one cloud more than the ray beside it, Blender's light in the spray comes out up to a
sixth brighter: a faint upright line, somewhere else in every other frame. No water is missing. The
grain gives the line away, even on one side and sparse on the other; the step in the clean picture is
then spread over a tenth of its width, where no one can see it, and the line itself filled from both
sides wherever there is nothing but mist.
"""
import numpy as np

CELL, TALL, WIDE = 4, 16, 10  # pixels; a band is this many cells tall and looks this many to each side
SMOOTH = 0.006  # leaves behind mist are twice as rough
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def grain(path):
    """The light in the spray as it was rendered, before it was cleaned."""
    import OpenEXR

    with OpenEXR.File(path, separate_channels=True) as f:
        return next(c.pixels for p in f.parts for n, c in p.channels.items() if n.endswith("Volume Direct.G")).astype(np.float32)


def find(grain, down):
    """The column of a seam in the rows above `down`, and how sure that is."""
    a = np.minimum(grain[: down // CELL * CELL, : grain.shape[1] // CELL * CELL], 50)
    a = a.reshape(len(a) // CELL, CELL, -1, CELL).mean((1, 3))
    change = []
    for y in range(0, len(a) - TALL + 1, TALL // 2):
        part = np.lib.stride_tricks.sliding_window_view(a[y : y + TALL], WIDE, axis=1)
        even = np.log(np.maximum(np.quantile(part, 0.3, axis=(0, 2)), 1e-6) / np.maximum(part.mean((0, 2)), 1e-6))
        change.append(even[WIDE:] - even[:-WIDE])
    # It has to be there in two bands out of three.
    seen = np.sort(change, 0)[len(change) // 3 :].mean(0)
    return (int(seen.argmax()) + WIDE) * CELL, float(seen.max())


def mend(light, grain, down, sure=0.38):
    """`light` without its seam, and where that was; `down` is the row where the road begins."""
    x, much = find(grain, down)
    h, w, _ = light.shape
    wide, near = w // 20, 14
    if much < sure or not wide < x < w - wide:
        return light, None
    from scipy.ndimage import gaussian_filter1d

    tall, n, gap = 8, 40, 4
    rows = down // tall * tall
    g = np.log(np.maximum(light[:rows] @ LUMA, 1e-7))
    # The picture itself has the exact column: where most rows step up at once.
    jump = lambda c: np.median((g[:, c : c + 4] - g[:, c - 4 : c]).mean(1).reshape(-1, tall).mean(1))
    x = max(range(x - near, x + near + 1), key=jump)
    t = np.arange(-n - gap, n + gap) + 0.5
    bands = g[:, x - n - gap : x + n + gap].reshape(-1, tall, len(t)).mean(1)
    ends = []
    for side in (t < -gap, t > gap):
        fit = np.linalg.lstsq(np.stack([np.ones(side.sum()), t[side]], 1), bands[:, side].T, rcond=None)[0]
        ends.append(fit[0])
    step = gaussian_filter1d(np.clip(ends[1] - ends[0], 0, 0.25), 1.5, mode="nearest")
    step = np.interp(np.arange(h), np.arange(len(step)) * tall + tall / 2, step) * np.clip((down - np.arange(h)) / 80, 0, 1)
    d = np.arange(w) - x + 0.5
    fade = np.clip(1 - np.abs(d) / wide, 0, 1)
    fade = fade * fade * (3 - 2 * fade)
    share = -0.5 * np.clip(d / 3, -1, 1) * fade
    light = light * np.exp(step[:, None] * share)[..., None].astype(np.float32)
    # The strip along the line, in log light, from what stands 20 pixels to either side.
    b = 20
    part = np.log(np.maximum(light[:rows, x - 60 : x + 60], 1e-7))
    calm = lambda a, tall: gaussian_filter1d(a, tall, axis=0, mode="nearest")
    left, right = (calm(part[:, 60 + m - 5 : 60 + m + 5].mean(1), 5) for m in (-b, b))
    e = np.arange(-60, 60) + 0.5
    new = left[:, None] + (right - left)[:, None] * np.clip((e + b) / (2 * b), 0, 1)[None, :, None]
    # Leaves, lamps and rails stay as they are: only where both sides are smooth.
    tone = part @ LUMA
    rough = np.sqrt(calm(sum((np.diff(a, 2, axis=1) ** 2).mean(1) for a in (tone[:, :35], tone[:, 85:])) / 2, 8))
    mist = np.clip(2 - rough / SMOOTH, 0, 1) * np.clip((down - np.arange(rows)) / 80, 0, 1)
    how = np.clip((b - np.abs(e)) / 8, 0, 1)[None] * mist[:, None]
    light[:rows, x - 60 : x + 60] = np.exp(part + (new - part) * how[..., None])
    return light, (x, round(much, 2), round(float(step[:down].mean()), 3))
