/** Red at 80 km/h, yellow in the middle, blue by 330: the same everywhere. */
export function speedRGB(kmh: number): [number, number, number] {
  const t = Math.max(0, Math.min(1, (kmh - 80) / 250));
  const a = t < 0.5 ? [255, 45, 74] : [255, 194, 26];
  const b = t < 0.5 ? [255, 194, 26] : [53, 209, 255];
  const u = t < 0.5 ? t * 2 : (t - 0.5) * 2;
  return [0, 1, 2].map((i) => Math.round(a[i] + (b[i] - a[i]) * u)) as [number, number, number];
}
export const speedColour = (kmh: number) => `rgb(${speedRGB(kmh).join(",")})`;
