import { unprojectXZ } from "../data/trackGeo.ts";
import type { TrackGeo } from "../data/trackGeo.ts";

export type Frame = {
  width: number;
  height: number;
  bearing: number;
  pitch: number;
  padding: { top: number; bottom: number; left: number; right: number };
};

/**
 * The closest camera that keeps every point of the lap inside the padding.
 * MapLibre fits the box around the lap; this fits the lap itself, turned and
 * tilted, so it fills far more of the screen.
 */
export function fitLap(track: TrackGeo, { width, height, bearing, pitch, padding }: Frame) {
  const turn = (bearing * Math.PI) / 180,
    lean = (pitch * Math.PI) / 180;
  const points = track.points
    .filter((_, i) => i % 4 === 0)
    .map(([x, z]) => [
      x * Math.cos(turn) + z * Math.sin(turn),
      x * Math.sin(turn) - z * Math.cos(turn),
    ]);
  const distance = height * 1.5;
  const left = padding.left - width / 2,
    right = width / 2 - padding.right,
    top = height / 2 - padding.top,
    bottom = padding.bottom - height / 2;
  const spread = (u: number, v: number, scale: number) => {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (const [pu, pv] of points) {
      const dv = (pv - v) * scale;
      const k = distance / Math.max(1, distance + dv * Math.sin(lean));
      const x = (pu - u) * scale * k,
        y = dv * Math.cos(lean) * k;
      x0 = Math.min(x0, x); x1 = Math.max(x1, x);
      y0 = Math.min(y0, y); y1 = Math.max(y1, y);
    }
    return [x0, x1, y0, y1];
  };
  let u = 0, v = 0, low = 0.002, high = 2;
  let best = { u, v, scale: low };
  for (let i = 0; i < 26; i++) {
    const scale = Math.sqrt(low * high);
    // Slide the camera until the lap is centred between the margins.
    for (let k = 0; k < 14; k++) {
      const [x0, x1, y0, y1] = spread(u, v, scale);
      u += ((x0 + x1 - left - right) / 2 / scale) * 0.9;
      v += ((y0 + y1 - top - bottom) / 2 / scale / Math.cos(lean)) * 0.7;
    }
    const [x0, x1, y0, y1] = spread(u, v, scale);
    if (x1 - x0 <= right - left && y1 - y0 <= top - bottom) {
      best = { u, v, scale };
      low = scale;
    } else high = scale;
  }
  return {
    x: best.u * Math.cos(turn) + best.v * Math.sin(turn),
    z: best.u * Math.sin(turn) - best.v * Math.cos(turn),
    /** Pixels per metre at the centre of the picture. */
    scale: best.scale,
  };
}

/** The same camera in MapLibre's terms. */
export function frameTrack(track: TrackGeo, frame: Frame) {
  const { x, z, scale } = fitLap(track, frame);
  const center = unprojectXZ(track, x, z);
  return {
    center,
    zoom: Math.log2(scale * 78271.517 * Math.cos((center[1] * Math.PI) / 180)),
    bearing: frame.bearing,
    pitch: frame.pitch,
  };
}

/** How the lap lies on this screen: on its side when wide, upright when tall. */
export function lapFrame(width: number, height: number): Frame {
  const narrow = width < 821;
  return {
    width,
    height,
    // North to the left on a wide screen, up on a tall one.
    bearing: width > height * 1.05 ? 99 : 0,
    pitch: narrow ? 34 : 46,
    padding: narrow
      ? { top: 168, bottom: 312, left: 52, right: 60 }
      : { top: 104, bottom: 156, left: 70, right: width > 1180 ? 346 : 96 },
  };
}

/**
 * How far below the middle of the stage a chosen corner should stand, in pixels.
 * On a phone its card and the panels fill the stage up to about 480 px from the
 * foot and the title takes the top 90, so it goes above the middle, between them.
 */
export const cornerShift = (width: number) => (width > 820 ? 0 : -195);
