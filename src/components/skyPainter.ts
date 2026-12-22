import { raceHour } from "../data/racePhase.ts";
import {
  clamp,
  cssRGB,
  darkness,
  mixRGB,
  moonBearing,
  moonHeight,
  skyAt,
  smooth,
  sunBearing,
  sunHeight,
} from "../data/sky.ts";
import type { RGB } from "../data/sky.ts";

/**
 * The sky behind a tilted map. Sun, moon and stars each have a bearing and a
 * height, so they stay put in the world while the camera turns under them.
 */
const RAD = Math.PI / 180;
/** The map camera's focal length, in heights of the picture. */
const FOCAL = 1.5;
/** How far down the picture the sky canvas reaches. */
export const SKY_SHARE = 0.6;

const random = (seed: number) => {
  let a = seed;
  return () => {
    a = (a * 1664525 + 1013904223) >>> 0;
    return a / 4294967296;
  };
};
const stars = (() => {
  const next = random(24);
  return Array.from({ length: 1500 }, () => ({
    bearing: next() * 360,
    height: Math.asin(next() * 0.62) / RAD,
    size: 0.6 + next() ** 6 * 1.5,
    light: 0.25 + next() ** 2 * 0.75,
    warm: next(),
  }));
})();
// A wooded skyline, as a height in degrees for every half degree of bearing.
const skyline = (seed: number, low: number, high: number) => {
  const next = random(seed);
  const waves = Array.from({ length: 9 }, (_, i) => ({
    n: [3, 7, 13, 29, 53, 97, 151, 211, 307][i],
    a: 1 / (i + 1.6),
    p: next() * Math.PI * 2,
  }));
  return Array.from({ length: 721 }, (_, i) => {
    const t = (i / 720) * Math.PI * 2;
    const v = waves.reduce((sum, w) => sum + Math.sin(t * w.n + w.p) * w.a, 0);
    return low + (high - low) * clamp(0.5 + v / 3.4);
  });
};
const ridges = [skyline(5, 0.55, 1.35), skyline(11, 0.12, 0.85)];

export function createSky(canvas: HTMLCanvasElement, haze: HTMLElement) {
  const ctx = canvas.getContext("2d");
  const moon = new Image();
  let last = "";
  moon.onload = () => (last = "");
  moon.src = `${import.meta.env.BASE_URL}hero/moon.webp`;

  return function draw(bearing: number, pitch: number, width: number, height: number) {
    if (!ctx) return;
    const race = raceHour();
    const focal = FOCAL * height;
    const level = height / 2 - focal * Math.tan((90 - pitch) * RAD);
    const shown = level > -2;
    const key = shown
      ? `${bearing.toFixed(2)} ${pitch.toFixed(2)} ${width} ${height} ${race.toFixed(2)} ${moon.complete}`
      : "none";
    if (key === last) return;
    last = key;
    canvas.style.visibility = haze.style.visibility = shown ? "visible" : "hidden";
    if (!shown) return;

    const ratio = Math.min(devicePixelRatio || 1, 1.5);
    const w = Math.round(width * ratio),
      h = Math.round(height * SKY_SHARE * ratio);
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const sky = skyAt(race);
    const dark = darkness(race);
    const up = Math.sin((90 - pitch) * RAD),
      flat = Math.cos((90 - pitch) * RAD);
    // Where a bearing and height fall in the picture, or null behind it.
    const at = (azimuth: number, altitude: number): [number, number] | null => {
      const side = (azimuth - bearing) * RAD,
        rise = altitude * RAD;
      const forward = Math.cos(side) * Math.cos(rise),
        right = Math.sin(side) * Math.cos(rise),
        top = Math.sin(rise);
      const depth = forward * flat - top * up;
      if (depth < 0.2) return null;
      return [
        width / 2 + (focal * right) / depth,
        height / 2 - (focal * (top * flat + forward * up)) / depth,
      ];
    };

    const air = ctx.createLinearGradient(0, level, 0, level - focal * 0.42);
    air.addColorStop(0, cssRGB(sky.horizon));
    air.addColorStop(0.16, cssRGB(mixRGB(sky.horizon, sky.zenith, 0.3)));
    air.addColorStop(0.5, cssRGB(mixRGB(sky.horizon, sky.zenith, 0.75)));
    air.addColorStop(1, cssRGB(sky.zenith));
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = air;
    ctx.fillRect(0, 0, width, height);

    // The glow round a low sun, and the sun itself.
    const sun = sunHeight(race);
    const low = smooth(-9, -1, sun) * (1 - smooth(8, 24, sun));
    const sunAt = at(sunBearing(race), sun);
    ctx.globalCompositeOperation = "lighter";
    if (low > 0.01) {
      const centre = at(sunBearing(race), Math.max(sun, -1.5));
      if (centre) {
        for (const [reach, strength] of [
          [0.75, 0.5],
          [0.24, 0.75],
        ]) {
          const r = focal * reach;
          const glow = ctx.createRadialGradient(...centre, 0, ...centre, r);
          glow.addColorStop(0, cssRGB(sky.glow, 0.999 * strength * low));
          glow.addColorStop(0.4, cssRGB(sky.glow, 0.34 * strength * low));
          glow.addColorStop(1, cssRGB(sky.glow, 0.001));
          ctx.fillStyle = glow;
          ctx.fillRect(centre[0] - r, centre[1] - r, r * 2, r * 2);
        }
      }
    }
    if (sunAt && sun > -1.2) {
      const r = focal * 0.014;
      const disc = ctx.createRadialGradient(...sunAt, r * 0.7, ...sunAt, r * 1.15);
      disc.addColorStop(0, "rgb(255 250 232)");
      disc.addColorStop(1, "rgb(255 220 160 / 0.001)");
      ctx.fillStyle = disc;
      ctx.beginPath();
      ctx.arc(...sunAt, r * 1.15, 0, 7);
      ctx.fill();
    }

    if (dark > 0.02) {
      for (const star of stars) {
        const p = at(star.bearing, star.height);
        if (!p || p[0] < 0 || p[0] > width || p[1] < 0) continue;
        const fade = dark * star.light * smooth(0.3, 2.6, star.height);
        ctx.fillStyle = star.warm > 0.8 ? `rgb(255 226 196 / ${fade})` : `rgb(214 226 255 / ${fade})`;
        ctx.beginPath();
        ctx.arc(p[0], p[1], star.size, 0, 7);
        ctx.fill();
      }
      const place = at(moonBearing(race), moonHeight(race));
      if (place && moon.complete && moon.naturalWidth) {
        const r = focal * 0.021;
        const halo = ctx.createRadialGradient(...place, r * 0.8, ...place, r * 7);
        halo.addColorStop(0, `rgb(170 195 255 / ${0.5 * dark})`);
        halo.addColorStop(0.3, `rgb(120 150 240 / ${0.1 * dark})`);
        halo.addColorStop(1, "rgb(120 150 240 / 0.001)");
        ctx.fillStyle = halo;
        ctx.beginPath();
        ctx.arc(...place, r * 7, 0, 7);
        ctx.fill();
        ctx.globalCompositeOperation = "source-over";
        ctx.globalAlpha = smooth(0.05, 0.6, dark);
        ctx.drawImage(moon, place[0] - r * 1.04, place[1] - r * 1.04, r * 2.08, r * 2.08);
        ctx.globalAlpha = 1;
      }
    }

    // Two lines of woods close the horizon.
    ctx.globalCompositeOperation = "source-over";
    ridges.forEach((ridge, i) => {
      const deep: RGB = [0.05 * (1 - dark), 0.075 * (1 - dark), 0.06 * (1 - dark)];
      ctx.fillStyle = cssRGB(mixRGB(sky.horizon, deep, i ? 0.72 : 0.46));
      ctx.beginPath();
      ctx.moveTo(0, level + 60);
      const from = Math.floor((bearing - 48) * 2);
      for (let k = from; k <= from + 192; k++) {
        const p = at(k / 2, ridge[((k % 720) + 720) % 720]);
        if (p) ctx.lineTo(p[0], p[1]);
      }
      ctx.lineTo(width, level + 60);
      ctx.fill();
    });

    // The ground fades into the same air.
    haze.style.setProperty("--air", cssRGB(mixRGB(sky.horizon, sky.zenith, 0.12 + 0.45 * dark)));
    haze.style.transform = `translateY(${level.toFixed(1)}px)`;
  };
}
export type Sky = ReturnType<typeof createSky>;
