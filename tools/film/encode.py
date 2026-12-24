"""The graded frames as the film and the stills the home page shows.

  python tools/film/encode.py <png folder> [public/film] [--only wide|tall]

Needs numpy, Pillow with AVIF, and ffmpeg with SVT-AV1, x265 and x264. The
upright film for phones is cut from the same frames; ACROSS says where, shot by
shot. AV1 is the film most browsers play; HEVC is for Apple's without it, and
H.264 for whatever is left.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FPS, FRAMES = 24, 108
ORDER = ["pits", "chicane", "sunset", "dusk", "tail", "glow", "straight", "floodlit", "dawn", "esses", "spray", "screen", "wake", "above", "flag"]
SIZE = {"wide": (2560, 1440), "tall": (972, 1440)}
POSTER = {"wide": (1920, 1080), "tall": (972, 1440)}
# Middle of the upright picture, from 0 (left) to 1, at even steps through the shot.
ACROSS = {
    "pits": (0.66, 0.67, 0.685, 0.71, 0.73, 0.745),
    "chicane": (0.52, 0.56, 0.54, 0.60, 0.70, 0.32),
    "sunset": (0.55, 0.56, 0.55, 0.54, 0.54, 0.50),
    "dusk": (0.52, 0.53, 0.54, 0.54, 0.55, 0.56),
    "straight": (0.60, 0.61, 0.62, 0.63, 0.64, 0.66),
    "floodlit": (0.52, 0.53, 0.53, 0.50, 0.50, 0.48),
    "dawn": (0.60, 0.63, 0.64, 0.61, 0.54, 0.54),
    "esses": (0.50, 0.52, 0.53, 0.58, 0.64, 0.68),
    "flag": (0.58, 0.60, 0.60, 0.60, 0.57, 0.56),
    "tail": (0.39, 0.39, 0.38, 0.38, 0.38, 0.37),
    "glow": (0.50, 0.50, 0.50, 0.50, 0.50, 0.50, 0.50, 0.50, 0.55, 0.48, 0.34),
    "spray": (0.55, 0.55, 0.55, 0.55, 0.54, 0.51, 0.53, 0.58, 0.49, 0.48, 0.50),
    "screen": (0.50, 0.50),
    "wake": (0.52, 0.53, 0.55, 0.50, 0.45, 0.47),
    "above": (0.55, 0.52, 0.49, 0.45, 0.42, 0.39),
}
# Measured on trees, night, a fast pan and spray: about VMAF 98 for AV1 and HEVC, 96 for H.264. At AV1 43
# the leaves and the spray turned to mush; below 31 nobody sees where the bytes went.
CRF = {"wide": ("35", "28", "24"), "tall": ("35", "28", "25")}
# Leaves tearing past in the dark took four times the bytes of any other shot. This much is added there:
# the leaves grow a little softer, the cars stay as they are.
LEAVES, SOFTER = ("dusk", "straight"), (5, 3, 3)
# The frame that stands for the shot while the film loads.
STILL = {"pits": 72, "chicane": 36, "sunset": 74, "dusk": 66, "straight": 60, "floodlit": 60, "dawn": 60, "esses": 84, "flag": 60,
         "tail": 60, "glow": 74, "spray": 36, "screen": 60, "wake": 30, "above": 54}


def cut(shot, frame, look):
    picture = Image.open(f"{source}/{shot}-{frame:04d}.png").convert("RGB")
    if look == "wide":
        return picture
    keys, t = ACROSS[shot], frame / (FRAMES - 1) * (len(ACROSS[shot]) - 1)
    k = min(int(t), len(keys) - 2)
    part = t - k
    part = part * part * (3 - 2 * part) if len(keys) > 2 else part
    w, h = SIZE["tall"]
    left = round((keys[k] + (keys[k + 1] - keys[k]) * part) * picture.width - w / 2)
    left = min(max(left, 0), picture.width - w)
    return picture.crop((left, 0, left + w, h))


def press(look, shots, files, softer):
    """Some shots in all three formats."""
    w, h = SIZE[look]
    crf = [str(int(a) + b) for a, b in zip(CRF[look], softer)]
    # A key frame at every cut and each second, so that winding the film is quick.
    keys = ",".join(f"{(s * FRAMES + k) / FPS:.4f}" for s in range(len(shots)) for k in range(0, FRAMES, 27))
    base = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
            "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-force_key_frames", keys, "-an"]
    # A little grain is laid back on by the AV1 player: it costs nothing and hides banding.
    av1 = ["-c:v", "libsvtav1", "-preset", "3", "-crf", crf[0], "-svtav1-params", "tune=0:film-grain=5:film-grain-denoise=0", "-pix_fmt", "yuv420p10le"]
    hevc = ["-c:v", "libx265", "-preset", "slow", "-crf", crf[1], "-x265-params", "log-level=error:open-gop=0", "-tag:v", "hvc1", "-pix_fmt", "yuv420p10le"]
    h264 = ["-c:v", "libx264", "-preset", "slow", "-refs", "4", "-profile:v", "high", "-crf", crf[2], "-pix_fmt", "yuv420p"]
    small = ["-vf", "scale=-2:1080:flags=lanczos:out_color_matrix=bt709:out_range=tv"] * (look == "wide")
    runs = [subprocess.Popen(base + out, stdin=subprocess.PIPE) for out in (av1 + files[:1], hevc + files[1:2], small + h264 + files[2:])]
    jobs = [(shot, f) for shot in shots for f in range(FRAMES)]
    with ThreadPoolExecutor(4) as pool:
        for i in range(0, len(jobs), 24):
            for picture in pool.map(lambda job: np.asarray(cut(*job, look)).tobytes(), jobs[i : i + 24]):
                for run in runs:
                    run.stdin.write(picture)
    for run in runs:
        run.stdin.close()
    if any([run.wait() for run in runs]):
        sys.exit("ffmpeg failed")


def film(look):
    """The film in runs of shots that are pressed alike, joined without pressing them again."""
    runs = []
    for shot in ORDER:
        if runs and (runs[-1][-1] in LEAVES) == (shot in LEAVES):
            runs[-1].append(shot)
        else:
            runs.append([shot])
    kinds = ("av1.mp4", "hevc.mp4", "mp4")
    with tempfile.TemporaryDirectory() as parts:
        for i, shots in enumerate(runs):
            press(look, shots, [f"{parts}/{i}.{kind}" for kind in kinds], SOFTER if shots[0] in LEAVES else (0, 0, 0))
        for kind in kinds:
            with open(f"{parts}/list", "w") as f:
                f.writelines(f"file '{parts}/{i}.{kind}'\n" for i in range(len(runs)))
            tag = ["-tag:v", "hvc1"] if kind.startswith("hevc") else []
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{parts}/list", "-c", "copy", *tag, "-movflags", "+faststart", f"{target}/race-{look}.{kind}"], check=True)
    for shot in ORDER:
        cut(shot, STILL[shot], look).resize(POSTER[look], Image.LANCZOS).save(f"{target}/{shot}-{look}.avif", quality=58, speed=3)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    args = [a for a in args if a != only]
    source, target = args[0], args[1] if len(args) > 1 else "public/film"
    os.makedirs(target, exist_ok=True)
    for look in ("wide", "tall"):
        if only in (None, look):
            film(look)
    for name in sorted(os.listdir(target)):
        print(name, os.path.getsize(f"{target}/{name}") // 1000, "KB")
