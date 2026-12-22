"""Reads public/data/twin the way src/data/twin.ts does, for Blender."""
import gzip
import json

import numpy as np

KINDS = {"u8": np.uint8, "i8": np.int8, "u16": np.uint16, "i16": np.int16, "f32": np.float32}


def unfolded(v):
    v = np.asarray(v, np.int64)
    return (v >> 1) ^ -(v & 1)


def column(raw, kind, offset, count, steps):
    kind = np.dtype(KINDS[kind])
    cells = np.frombuffer(raw, np.uint8, count * kind.itemsize, offset).reshape(kind.itemsize, count).T.copy()
    values = cells.view(kind if not steps else f"u{kind.itemsize}").ravel()
    if steps:
        rows = unfolded(values).reshape(-1, steps)
        values = np.cumsum(rows, 0).ravel().astype(f"u{kind.itemsize}").view(kind)
    return values


def ground(folded, across):
    """Heights in metres, from what each differs from a guess by its neighbours."""
    rest = unfolded(folded).reshape(-1, across).tolist()
    above = [0] * across
    rows = []
    for r, row in enumerate(rest):
        west = corner = 0
        for c, more in enumerate(row):
            north = above[c]
            plane = west + north - corner if r and c else west + north
            west = more + min(max(plane, min(west, north)), max(west, north))
            row[c] = west
            corner = north
        above = row
        rows.append(row)
    return np.array(rows) / 25


def corners(d, runs):
    """Every corner of every building: x, y, z, code and its place on the wall; and the triangles."""
    same, under, level, storey = (d[k].tolist() for k in ("same", "under", "level", "storey"))
    xs, ys, zs, tops = (iter(d[k].tolist()) for k in ("x", "y", "z", "top"))
    points, place, up = [], [], []
    for i, back in enumerate(same):
        if back:
            place.append(place[i - back])
        else:
            k = len(points)
            x, z = (points[k - under[k]][0], points[k - under[k]][2]) if under[k] else (next(xs), next(zs))
            points.append((x, points[k - level[k]][1] if level[k] else next(ys), z))
            place.append(points[k])
        up.append(up[i - storey[i]] if storey[i] else next(tops))
    sides = d["sides"].astype(int)
    first = np.cumsum(sides) - sides
    start = np.zeros(len(same), int)
    for run in runs:
        start[run["start"]:run["start"] + run["count"]] = run["start"]
    fans = [np.stack([first, first + i, first + i + 1], 1)[sides > i + 1] for i in range(1, sides.max() - 1)]
    order = np.argsort(np.concatenate([f[:, 0] * 8 + i for i, f in enumerate(fans)]))
    index = np.concatenate(fans)[order]
    return {
        "place": np.column_stack([np.array(place), np.repeat(d["code"], sides)]),
        "uv": np.column_stack([d["bay"], up]),
        "index": index - start[index[:, :1]],
    }


def load(folder):
    """The manifest, and its columns in metres where they are heights or places of trees."""
    info = json.load(open(f"{folder}/twin.json"))
    data = {}
    for part in ("ground", "road", "trees", "buildings"):
        raw = gzip.open(f"{folder}/{info[part]['file']}").read()
        data[part] = {name: column(raw, **c) for name, c in info[part]["columns"].items()}
    tiles, trees = info["tiles"], data["trees"]
    data["ground"] = ground(data["ground"]["height"], tiles["columns"] * tiles["cells"] + 1)
    data["buildings"] = corners(data["buildings"], info["corner_runs"])
    trees["x"], trees["z"] = (trees[k] * 0.16 + 0.08 for k in ("x", "z"))
    trees["y"] = trees["y"] * 0.16 - 99.92
    green = trees["green"].astype(float)
    trees["red"], trees["green"], trees["blue"] = (green + trees["red"]) * 2, green * 2, (green + trees["blue"]) * 2
    trees["high"], trees["wide"] = trees["high"] * 0.4, trees["wide"] * 0.1
    return info, data
