/**
 * The light over Le Mans through the 24 hours, from 16:00 to 16:00.
 *
 * The sun's height is calculated for the circuit in race week. Its bearing is
 * laid out for the picture on the home page, which looks towards the evening
 * and morning horizon. Colours are keyed to the sun's height, the way the sky
 * itself changes.
 */
export type RGB = [number, number, number];

/** Local time at the start, in hours. */
export const RACE_START = 16;
const RAD = Math.PI / 180;
const LATITUDE = 47.95 * RAD;
const DECLINATION = 23.2 * RAD; // mid-June
const SOLAR_NOON = 13.99; // Le Mans on summer time

export const wallClock = (race: number) => (((RACE_START + race) % 24) + 24) % 24;

/** "21:40" for a race hour, or a wall-clock hour with `wall`. */
export function clockText(race: number, wall = false) {
  const minutes = Math.round((wall ? race : wallClock(race)) * 60) % 1440;
  return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
}

/** Degrees above the horizon at a race hour. */
export function sunHeight(race: number) {
  const h = (wallClock(race) - SOLAR_NOON) * 15 * RAD;
  return (
    Math.asin(
      Math.sin(LATITUDE) * Math.sin(DECLINATION) +
        Math.cos(LATITUDE) * Math.cos(DECLINATION) * Math.cos(h),
    ) / RAD
  );
}

/** Degrees clockwise from north at a race hour. */
export function sunBearing(race: number) {
  const h = (wallClock(race) - SOLAR_NOON) * 15 * RAD;
  return (
    180 +
    Math.atan2(
      Math.sin(h),
      Math.cos(h) * Math.sin(LATITUDE) - Math.tan(DECLINATION) * Math.cos(LATITUDE),
    ) /
      RAD
  );
}

/**
 * The moon crosses the south of the sky each night here. It is part of the
 * picture, not the moon of a particular race.
 */
export const moonBearing = (race: number) => 180 + (race - 10) * 11;
export const moonHeight = (race: number) =>
  -3 + 6.8 * Math.sin((Math.PI * clamp((race - 4.2) / 12)));
/** How much of the night has arrived: 0 in daylight, 1 once it is dark. */
export const darkness = (race: number) => smooth(-1, -10, sunHeight(race));

const halfDay =
  Math.acos(
    (Math.sin(-0.833 * RAD) - Math.sin(LATITUDE) * Math.sin(DECLINATION)) /
      (Math.cos(LATITUDE) * Math.cos(DECLINATION)),
  ) /
  RAD /
  15;
/** Race hours of sunset and sunrise. */
export const SUNSET = SOLAR_NOON + halfDay - RACE_START;
export const SUNRISE = SOLAR_NOON - halfDay + 24 - RACE_START;

export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mix = (a: number, b: number, k: number) => a + (b - a) * k;
export const smooth = (a: number, b: number, x: number) => {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
export const mixRGB = (a: RGB, b: RGB, k: number): RGB => [
  mix(a[0], b[0], k),
  mix(a[1], b[1], k),
  mix(a[2], b[2], k),
];

const hex = (h: string): RGB => [
  parseInt(h.slice(1, 3), 16) / 255,
  parseInt(h.slice(3, 5), 16) / 255,
  parseInt(h.slice(5, 7), 16) / 255,
];
const linear = (c: RGB): RGB => [c[0] ** 2.2, c[1] ** 2.2, c[2] ** 2.2];
export const cssRGB = (c: RGB, alpha = 1) =>
  `rgb(${c.map((v) => Math.round(clamp(v) * 255)).join(" ")}${alpha < 1 ? ` / ${alpha.toFixed(3)}` : ""})`;

type Key = { at: number; zenith: RGB; horizon: RGB; glow: RGB };
const key = (at: number, zenith: string, horizon: string, glow: string): Key => ({
  at,
  zenith: hex(zenith),
  horizon: hex(horizon),
  glow: hex(glow),
});
// By the sun's height in degrees. Dawn is cooler and pinker than dusk.
const evening = [
  key(-19, "#050817", "#0e1630", "#1b2a52"),
  key(-12, "#080e24", "#1a2547", "#3a3a68"),
  key(-7, "#101c42", "#3d3f70", "#a5575a"),
  key(-3, "#1c356c", "#8a6a8c", "#ff7a3d"),
  key(0, "#2b4f90", "#e08a68", "#ff8a38"),
  key(4, "#3a68ad", "#f3a566", "#ffa23c"),
  key(10, "#3f79c4", "#f5c8a0", "#ffc07a"),
  key(22, "#3a80d0", "#cfe1ee", "#fff1d2"),
  key(65, "#2c6fc8", "#bddaf2", "#ffffff"),
];
const morning = [
  key(-19, "#050817", "#0e1630", "#1b2a52"),
  key(-12, "#080f27", "#1c2a50", "#3c4478"),
  key(-7, "#132450", "#4a5684", "#b07a80"),
  key(-3, "#25457f", "#94899f", "#ffa088"),
  key(0, "#3863a2", "#d9ada2", "#ffb086"),
  key(4, "#477cbd", "#f6b9a2", "#ffb487"),
  key(10, "#4a88cb", "#f3d3bd", "#ffd6a0"),
  key(22, "#3f86d2", "#cfe1ee", "#fff4dc"),
  key(65, "#2c6fc8", "#bddaf2", "#ffffff"),
];

/** Colours of the sky at a race hour, in display (sRGB) values. */
export function skyAt(race: number) {
  const height = sunHeight(race);
  const keys = race > 10 && race < 22 ? morning : evening;
  let i = 1;
  while (i < keys.length - 1 && keys[i].at < height) i++;
  const a = keys[i - 1],
    b = keys[i];
  const k = clamp((height - a.at) / (b.at - a.at));
  return {
    height,
    zenith: mixRGB(a.zenith, b.zenith, k),
    horizon: mixRGB(a.horizon, b.horizon, k),
    glow: mixRGB(a.glow, b.glow, k),
  };
}
export const toLinear = linear;

/** The one colour the interface takes from the hour. */
export function hourTint(race: number): RGB {
  const height = sunHeight(race);
  const early = race > 10 && race < 22;
  const stops: [number, RGB][] = [
    [-14, hex("#7b9cff")],
    [-6, hex(early ? "#b59bff" : "#a58bff")],
    [-1, hex(early ? "#ff9fc0" : "#ff7a4a")],
    [5, hex(early ? "#ffb59a" : "#ff9a3d")],
    [16, hex("#ffcf7a")],
    [65, hex("#ffe2a0")],
  ];
  let i = 1;
  while (i < stops.length - 1 && stops[i][0] < height) i++;
  const [a, from] = stops[i - 1],
    [b, to] = stops[i];
  return mixRGB(from, to, clamp((height - a) / (b - a)));
}

/** A CSS gradient of the sky along the 24 hours, lifted so that midnight still shows. */
export function dayGradient(steps = 48) {
  const stops = Array.from({ length: steps + 1 }, (_, i) => {
    const race = (i / steps) * 24;
    const { zenith, horizon, height } = skyAt(race);
    const c = mixRGB(zenith, horizon, height > 12 ? 0.5 : 0.8);
    const light = Math.max(0.01, ...c),
      least = 0.5;
    const shown = c.map((v) => v * Math.max(1, least / light)) as RGB;
    return `${cssRGB(shown)} ${((i / steps) * 100).toFixed(1)}%`;
  });
  return `linear-gradient(90deg, ${stops.join(", ")})`;
}
