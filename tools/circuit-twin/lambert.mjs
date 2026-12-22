/** Longitude and latitude to Lambert-93 (EPSG:2154), metres east and north. */
const N = 0.725607765053267,
  C = 11754255.426096,
  XS = 700000,
  YS = 12655612.049876,
  E = 0.0818191910428158,
  RAD = Math.PI / 180;
export function lambert93(longitude, latitude) {
  const sine = Math.sin(latitude * RAD);
  const l = Math.log(Math.tan(Math.PI / 4 + (latitude * RAD) / 2) * ((1 - E * sine) / (1 + E * sine)) ** (E / 2));
  const r = C * Math.exp(-N * l),
    g = N * (longitude - 3) * RAD;
  return [XS + r * Math.sin(g), YS - r * Math.cos(g)];
}
