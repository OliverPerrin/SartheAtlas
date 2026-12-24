"""The race from cues written by film.py. All sound is made here, from pulses and noise.

python tools/film/sound.py cues out --order spray,straight,floodlit
Writes <shot>.wav and film.wav (48 kHz stereo), film.opus and film.m4a.
Needs numpy, scipy and ffmpeg. Optional cues: ears (trackside, beside, along,
onboard or helicopter), night and replay (a more distant, muffled feed). A car may
supply kerb contact (0 to 1 per frame). Onboard rides with the first car.
"""
import argparse
import json
import re
import subprocess
import zlib
from pathlib import Path

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

RATE = 48000
AIR = 343
TAU = 2 * np.pi

# Bank of each successive firing over 720 degrees. The two headers on a
# cross-plane V8 each get a double and a long rest. These are acoustic models,
# with estimated gearing, pipe modes (Hz) and bank imbalance, not factory maps.
SIX, FLAT, CROSS = "LR" * 3, "LR" * 4, "LRRLRLLR"
#               banks   shift rpm  bass  bark  right  turbo  electric
CARS = {
    "ferrari":  (SIX,       8370,  194, 1580, 0.38, True,  True),
    "toyota":   (SIX,       7950,  170, 1150, 0.58, True,  True),
    "cadillac": (CROSS,     7750,  119,  810, 0.32, False, False),
    "bmw":      (CROSS,     8050,  148, 1280, 0.55, True,  False),
    "peugeot":  (SIX,       8620,  218, 1780, 0.66, True,  True),
    "aston":    ("LR" * 6,  8700,  398, 2200, 0.70, False, False),
    "oreca":    (FLAT,      8580,  279, 1640, 0.57, False, False),
    "porsche":  (SIX,       9000,  220, 2030, 0.72, False, False),
    "corvette": (FLAT,      8600,  263, 1390, 0.47, False, False),
    "mclaren":  (FLAT,      8250,  245, 1240, 0.64, True,  False),
}


def unit(x):
    return x / max(np.sqrt(np.mean(x * x)), 1e-8)


def band(x, low, high, order=2):
    sos = signal.butter(order, [low, high], fs=RATE, btype="bandpass", output="sos")
    return signal.sosfilt(sos, x).astype("f")


def ring(x, hz, q):
    return signal.lfilter(*signal.iirpeak(hz, q, fs=RATE), x).astype("f")


def wave(hz):
    return np.sin(np.cumsum(hz, dtype=float) * (TAU / RATE)).astype("f")


def sample(t, times, values):
    return np.interp(t, times, values).astype("f")


def smooth(x, width):
    return ndimage.gaussian_filter1d(x, width, mode="nearest")


def scatter(rng, n, rate):
    """Leave room for the ear to pick out a few big drops."""
    x = np.zeros(n, "f")
    k = rng.integers(n, size=rng.poisson(n * rate / RATE))
    x[k] = rng.uniform(-1, 1, len(k)) ** 3
    return x


def tops(cls):
    """Metres a second at which each gear runs out."""
    if cls == "Hypercar":
        return np.array([29, 36, 44, 53, 63, 75, 91])
    return np.array([31, 39, 48, 59, 71, 87]) * (0.94 if cls == "LMGT3" else 1)


def gears(v, limit, cls):
    """Change a little later on the way down, with a cut or a heel-and-toe blip."""
    top = tops(cls)
    gear = min(int(np.searchsorted(top, v[0])), len(top) - 1)
    rpm, power, blip = np.empty_like(v), np.ones_like(v), np.zeros_like(v)
    for i, speed in enumerate(v):
        if gear < len(top) - 1 and speed > top[gear]:
            gear += 1
            power[max(0, i - 4):i + 11] = 0.04
        elif gear and speed < 0.905 * top[gear - 1]:
            gear -= 1
            blip[max(0, i - 7):i + 16] = 1
        rpm[i] = limit * speed / top[gear]
    return smooth(np.clip(rpm, 4850, limit * 1.018), 3.5), smooth(power, 1), smooth(blip, 3)


def exhaust(rng, rpm, banks, bass, bark, right):
    """Fire individual cylinders with slightly different runners and imperfect burns."""
    angle = np.cumsum(rpm, dtype=float) * (len(banks) / (120 * RATE))
    strikes = np.arange(1, angle[-1])
    k = np.searchsorted(angle, strikes)
    which = np.arange(len(k)) % len(banks)
    other = np.array(list(banks))[which] == "R"
    timing = rng.normal(0, 2, len(banks))[which] + rng.normal(0, 2.1, len(k))
    strength = rng.uniform(0.87, 1.13, len(banks))[which] * rng.normal(1, 0.21, len(k))
    # Different paths to the mic keep the half firing order audible.
    at = k - (angle[k] - strikes) / (angle[k] - angle[k - 1]) + timing + other * 17
    x = np.zeros(len(rpm), "f")
    for bank, gain, tune in ((False, 1, 1), (True, right, 0.89)):
        pulses = np.zeros_like(x)
        j = other == bank
        i = np.clip(at[j], 0, len(x) - 2)
        a = i.astype(int)
        pulses[a] = strength[j] * (1 - (i - a))
        pulses[a + 1] += strength[j] * (i - a)
        pipe = 5.3 * ring(pulses, bass * tune, 1.45) + 1.32 * ring(pulses, bark * tune, 2.2)
        if banks == CROSS:
            # Let the fourth order cut through the uneven beat of the two banks.
            pipe += 1.65 * ring(pulses, 465 * tune, 1.8) + 4.6 * ring(pulses, 93, 1.2)
        x += gain * pipe
    return unit(band(x, 82, 3750))


def whine(speed):
    """Motor and reduction gears follow the road through the downshifts."""
    return wave(112 * speed) + 0.64 * wave(56 * speed) + 0.43 * wave(28 * speed)


def motor(rng, car, frames, t, wet, inside):
    """Make the pressure at the car before its trip through the air."""
    make = car["file"].split("-")[0]
    banks, limit, bass, bark, right, turbo, electric = CARS[make]
    tick = np.arange(t[0], t[-1] + 1 / 240, 1 / 240)
    read = lambda key: sample(tick, frames, np.ravel(car[key]))
    full = lambda x: sample(t, tick, x)
    v, brake, side = read("speed"), read("brake"), abs(read("side"))
    rpm, cut, blip = gears(v, limit, car["class"])
    gas = np.clip(0.32 + 0.9 * (v / 90) ** 2 + 0.82 * read("pull") - 1.1 * brake, 0, 1)
    load = full(np.maximum(smooth(gas, 4), blip))
    boost = smooth(gas * rpm / limit, 23)
    rpm = full(rpm * (1 + 0.006 * smooth(rng.normal(size=len(tick)), 2)) + blip * 260)
    speed = full(v)
    fire = exhaust(rng, rpm, banks, bass, bark, right)
    white = rng.standard_normal(len(t), dtype="f")
    wind = unit(band(white, 55, 440))
    roar = unit(band(white, 810, 2690))
    grit = unit(band(white, 350, 1100))
    hiss = unit(band(white, 2100, 5700))
    # Turbulence follows the pressure wave, including on the overrun.
    body = fire + (0.26 * grit + 0.44 * roar) * (0.48 + 0.55 * abs(fire))
    x = np.tanh(0.87 * body * (0.31 + 0.93 * load) * full(cut))
    x += 0.102 * wave(rpm * 16 / 60) * (0.42 + load)
    x += 0.065 * wave(rpm * 10 / 60) * (0.25 + load)
    if turbo:
        vent = full(np.maximum(0, boost - gas * cut))
        spool = full(boost)
        x += (0.044 * wave(1250 + spool * 2600 + 13 * wind) + 0.085 * hiss) * spool
        x += vent * (0.31 * hiss + 0.16 * roar)
    if electric and not inside:
        x += (0.009 * load + 0.088 * full(smooth(brake, 8))) * whine(speed)
    tyre = (speed / 85) ** 2
    x += tyre * (0.13 * wind + 0.09 * grit + 0.07 * hiss)
    if wet:
        x += tyre * (0.33 * hiss + 0.22 * roar + 0.08 * unit(ring(scatter(rng, len(t), 700), 590, 4)))
    x += full(np.clip((side - 1.3) / 2, 0, 1)) * (0.095 * grit + 0.065 * hiss)
    # Without wheel contacts, listen for a sharp bump under cornering load.
    if "kerb" in car:
        kerb = read("kerb")
    elif len(frames) > 2:
        z = np.array(car["place"])[:, 2]
        bump = abs(np.diff(z, 2)) / frames[1]**2
        kerb = sample(tick, frames[1:-1], np.clip((bump - 5) / 5, 0, 1)) * np.minimum(1, side)
    else:
        kerb = np.zeros_like(v)
    if kerb.any():
        # The rear axle hits the same ripple one wheelbase later.
        touches = smooth(kerb, 3)
        touches += 0.7 * sample(tick - 3 / np.maximum(v, 5), tick, touches)
        x += full(touches) * (0.23 * wind + 0.21 * wave(speed / 0.62) * (1 + 0.5 * grit))
    if inside:
        x += 0.12 * wind + 0.16 * grit + (0.31 - 0.16 * full(brake)) * roar
        x += 0.044 * unit(ring(scatter(rng, len(t), 155), 920, 10)) * (0.5 + full(side))
    return x


def path(eye, places, frames, now):
    """Solve emission time against the receiver's present position, even for a moving camera."""
    def move(points, at):
        if len(points) == 1:
            return np.broadcast_to(points[0], (len(at), 3))
        i = at / frames[1]
        k = np.clip(np.floor(i).astype(int), 0, len(points) - 2)
        return points[k] + (points[k + 1] - points[k]) * (i - k)[:, None]

    mic = move(eye, now)
    sent = now
    for _ in range(8):
        delta = move(places, sent) - mic
        distance = np.linalg.norm(delta, axis=1)
        sent = now - distance / AIR
    return sent, distance, delta


def listen(rng, cue, car, t, ears, inside):
    """A moving delay line supplies Doppler, including during a pan."""
    frames = np.arange(len(cue["eye"])) / cue["fps"]
    now = np.arange(0, t[-1] + 1 / 240, 1 / 240)
    full = lambda x: sample(t, now, x)
    eye, places = np.array(cue["eye"]), np.array(car["place"])
    sent, distance, delta = path(eye, places, frames, now)
    if inside:
        sent = now
    src = np.arange(round((sent[0] - 0.15) * RATE), round(sent[-1] * RATE) + 2) / RATE
    x = motor(rng, car, frames, src, cue["rain"], inside)
    if inside:
        cabin = band(sample(t, src, x), 37, 5250)
        # Structure-borne motor whine reaches the driver through the seat.
        if CARS[car["file"].split("-")[0]][-1]:
            speed = sample(t, frames, np.ravel(car["speed"]))
            brake = full(smooth(sample(now, frames, np.ravel(car["brake"])), 8))
            cabin += (0.013 + 0.24 * brake) * whine(speed)
        return np.repeat(cabin[:, None], 2, axis=1)

    # The road image is about 0.45 m below the tarmac.
    extra = np.sqrt(distance**2 + 1.8 * np.maximum(0.2, 0.45 - delta[:, 2])) - distance
    clock = np.interp(t, now, sent)
    direct = sample(clock, src, x)
    direct += (0.41 if cue["rain"] else 0.24) * sample(clock - full(extra) / AIR, src, x)
    dull = band(direct, 45, 1150)
    direct = dull + (direct - dull) * full(np.exp(-distance / 122))
    gain = (10 / np.hypot(distance, 6)) ** 0.93
    if ears == "helicopter":
        gain *= 2.2
    if ears == "onboard":
        gain *= 0.32
    way = np.array(cue["way"])
    right = np.stack([sample(now, frames, way[:, 1]), -sample(now, frames, way[:, 0])], axis=1)
    if ears == "trackside":
        right = 0.67 * right + 0.33 * right[0]
    pan = 0.8 * np.sum(delta[:, :2] * right, axis=1) / np.maximum(distance, 1)
    # Shade and delay the far ear. Keep the two channels in phase at low frequencies.
    out = np.empty((len(t), 2), "f")
    for sign, ch in zip((-1, 1), out.T):
        lag = full(np.maximum(0, -sign * pan)) * 0.00046
        ch[:] = sample(t - lag, t, direct) * full(gain * np.sqrt(1 + sign * pan))
    if cue["rain"] and ears == "trackside":
        # Suspended water stays behind at the microphone as the car recedes.
        speed = sample(sent, frames, np.ravel(car["speed"]))
        plume = (speed / 80) ** 2 * np.exp(-distance / 17)
        decay = np.exp((now - now[-1]) / 0.72)
        tail = full(np.maximum.accumulate(plume * decay) / decay)
        for ch in out.T:
            ch += 0.52 * tail * unit(band(rng.standard_normal(len(t)), 760, 4800))
    if cue["rain"] and ears == "along":
        # Travelling with the car: the water is loudest where a wheel goes by, front, then rear.
        ahead = np.stack([sample(now, frames, np.gradient(places[:, k])) for k in (0, 1)], axis=1)
        ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
        by, off = np.sum(delta[:, :2] * ahead, axis=1), np.abs(delta[:, 0] * ahead[:, 1] - delta[:, 1] * ahead[:, 0])
        wheels = sum(k / (1 + ((by + hub) ** 2 + off**2) / 5) for hub, k in ((1.5, 0.7), (-1.6, 1.0)))
        for ch in out.T:
            ch += 0.75 * full(wheels) * unit(band(rng.standard_normal(len(t)), 520, 5200))
    return out


def scene(cue, n):
    """Cut the car microphones with the picture and leave the ambience running."""
    rng = np.random.default_rng(zlib.crc32(cue["shot"].encode()))
    eye = np.array(cue["eye"])
    ears = cue.get("ears", "trackside" if np.max(np.ptp(eye, axis=0)) < 2 else "beside")
    t = np.arange(n) / RATE
    mix = np.zeros((n, 2), "f")
    for i, car in enumerate(cue["cars"]):
        mix += listen(rng, cue, car, t, ears, ears == "onboard" and i == 0)
    stands = cue["shot"] in ("pits", "flag", "floodlit")
    for j, ch in enumerate(mix.T):
        echo = band(ch, 100, 2900)
        for ms, gain in [(18, 0.19), (73, 0.14 if stands else 0.05), (127, 0.09 if stands else 0.045), (218, 0.04)]:
            lag = int((ms + j * 3.3) * 48)
            ch[lag:] += gain * echo[:-lag] * (0.28 if ears == "onboard" else 1)
        if ears == "onboard":
            ch += 0.125 * unit(band(rng.normal(size=n), 235, 530))
            ch += 0.066 * unit(band(rng.normal(size=n), 4600, 11300))
            if cue["rain"]:
                sweep = np.sin(TAU * 0.96 * t)
                ch += 0.14 * abs(sweep) ** 4 * unit(band(rng.normal(size=n), 420, 2300))
                ch += 0.30 * np.exp(-95 * sweep**2) * unit(band(rng.normal(size=n), 95, 280))
                ch += 0.052 * unit(ring(scatter(rng, n, 510), 1950, 4))
        if ears == "helicopter":
            ch[:] = 0.73 * band(ch, 80, 2500)
        if cue.get("replay"):
            ch[:] = band(ch, 110, 3150)
    # Ride the fader on a whole shot, retaining the difference between approach and pass.
    blocks = mix[:n // 480 * 480].reshape(-1, 480, 2)
    level = np.percentile(np.sqrt(np.mean(blocks**2, axis=(1, 2))), 94)
    mix *= (0.40 if cue.get("replay") else 0.52) / np.clip(level, 0.25, 1.35)
    return mix, ears


def bed(cue, ears, n):
    """Two more cars somewhere on the lap, and the sounds around the microphone."""
    rng = np.random.default_rng(zlib.crc32(cue["shot"].encode()) + 1)
    t = np.arange(n) / RATE
    night = cue.get("night", cue["shot"] in ("straight", "floodlit", "night", "dusk"))
    air = np.zeros((n, 2), "f")
    for i, ch in enumerate(air.T):
        flutter = unit(band(rng.normal(size=n), 50, 420))
        ch += 0.022 * flutter
        phase = t * rng.uniform(0.8, 1.5) + rng.uniform(-3, 3)
        note = wave(275 + 86 * i + 48 * np.sin(phase) + flutter * 7)
        distant = (0.021 + 0.015 * np.cos(phase)) * (note + 0.38 * (2 * note**2 - 1))
        ch += distant
        air[:, 1 - i] += 0.53 * distant
        if cue["rain"]:
            ch += 0.046 * unit(band(rng.normal(size=n), 760, 5100))
            for rate, hz, gain in ((360, 3400, 0.017), (185, 1410, 0.016), (54, 475, 0.014)):
                ch += gain * unit(ring(scatter(rng, n, rate), hz, 6))
        if ears == "helicopter":
            ch += 0.063 * flutter * (1 + np.sin(TAU * 21 * t))
        if night:
            # Generator, crowd, a horn and a syllabic but wordless PA through the trees.
            ch += 0.013 * np.sin(TAU * 100 * t + i) + 0.031 * unit(band(rng.normal(size=n), 215, 950))
            ch += 0.017 * np.exp(-((t - t[-1] * 0.69) / 0.3) ** 4) * (np.sin(402 * TAU * t) + np.sin(505 * TAU * t))
            pa = wave(137 + 14 * np.sin(7 * t) + 9 * np.sin(21 * t))
            ch += 0.019 * unit(band(pa**7, 390, 1300)) * np.maximum(0, np.sin(24 * t) + np.cos(9 * t))
    return air * (0.25 if ears == "onboard" else 1)


def mixdown(cues):
    """Overlap the beds across every edit including the wrap back to the start."""
    lengths = [round(RATE * len(c["eye"]) / c["fps"]) for c in cues]
    edges = np.cumsum([0] + lengths)
    film = np.zeros((edges[-1], 2), "f")
    overlap = min(RATE // 5, min(lengths) // 2)
    fade = np.sin(np.linspace(0, np.pi / 2, 2 * overlap))[:, None]
    cut = np.sin(np.linspace(0, np.pi / 2, min(192, overlap)))[:, None] ** 2
    for cue, a, b in zip(cues, edges, edges[1:]):
        cars, ears = scene(cue, b - a)
        cars[:len(cut)] *= cut
        cars[-len(cut):] *= cut[::-1]
        film[a:b] += cars
        ambient = bed(cue, ears, b - a + 2 * overlap)
        ambient[:2 * overlap] *= fade
        ambient[-2 * overlap:] *= fade[::-1]
        film[a:b] += ambient[overlap:-overlap]
        end = a or len(film)
        film[end - overlap:end] += ambient[:overlap]
        start = b % len(film)
        film[start:start + overlap] += ambient[-overlap:]
        print(cue["shot"], ears, b - a, "samples", flush=True)
    for ch in film.T:
        ch[:] = band(ch, 46, 7550, 3)
    # A few ms of margin for lossy players that insert silence at the wrap.
    seam = np.pad(np.repeat(cut, 2, axis=0), ((480, 0), (0, 0)))
    film[:len(seam)] *= seam
    film[-len(seam):] *= seam[::-1]
    return film, edges


def loudness(film):
    stats = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(RATE), "-ac", "2",
                            "-i", "-", "-af", "ebur128=framelog=verbose", "-f", "null", "-"],
                           input=film.tobytes(), stderr=subprocess.PIPE, check=True)
    return float(re.findall(rb"I:\s+([-\d.]+) LUFS", stats.stderr)[-1])


def master(film):
    """Link both channels and duck only around peaks, reserving room for the codecs."""
    # EBU R128 needs a full 400 ms block even for a single test frame.
    level = loudness(film if len(film) >= RATE // 2 else np.tile(film, (RATE // len(film) + 1, 1)))
    film *= 10 ** ((-17.9 - level) / 20)
    peak = np.maximum.reduceat(abs(film).max(axis=1), np.arange(0, len(film), 48))
    gain = 0.66 / np.maximum(0.66, ndimage.maximum_filter1d(peak, 21))
    film *= sample(np.arange(len(film)) / 48, np.arange(len(gain)), smooth(gain, 3))[:, None]
    return np.rint(film * 32767).astype("<i2")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--order", required=True)
    args = parser.parse_args()
    names = [name.strip() for name in args.order.split(",")]
    cues = [json.loads((args.folder / f"cues-{name}.json").read_text()) for name in names]
    film, edges = mixdown(cues)
    pcm = master(film)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, a, b in zip(names, edges, edges[1:]):
        wavfile.write(args.out / f"{name}.wav", RATE, pcm[a:b])
    wavfile.write(args.out / "film.wav", RATE, pcm)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", args.out / "film.wav",
                    "-c:a", "libopus", "-b:a", "96k", "-vbr", "constrained", args.out / "film.opus",
                    "-c:a", "aac", "-aac_coder", "fast", "-b:a", "96k", "-movflags", "+faststart", args.out / "film.m4a"], check=True)


if __name__ == "__main__":
    main()
