import type { Map as GeoMap } from "maplibre-gl";
import { carById, classOrder } from "../data/cars.ts";
import type { Car, ClassName } from "../data/cars.ts";
import { entries } from "../data/entries.ts";
import type { Entry } from "../data/entries.ts";
import {
  brakeAt,
  fractionAtTime,
  lineAt,
  speedAt,
  speedModel,
  timeAtFraction,
} from "../data/lapModel.ts";
import type { SpeedModel } from "../data/lapModel.ts";
import { unprojectXZ } from "../data/trackGeo.ts";
import type { TrackGeo } from "../data/trackGeo.ts";
import type { Phase } from "../data/racePhase.ts";
import type { DroneCarState } from "../three/lightCars.ts";

/**
 * The drone shared by the home page lap and the circuit atlas: where the three
 * class cars are at a race time, and a chase camera that flies behind one.
 */

/** One car per class: the entry whose colour study each 3D model wears. */
const CAST: Record<ClassName, string> = {
  Hypercar: "50",
  LMP2: "22",
  LMGT3: "92",
};
export function droneCast(): { car: Car; entry: Entry }[] {
  return classOrder.map((cls) => {
    const entry = entries.find((e) => e.number === CAST[cls])!;
    return { car: carById(entry.carId)!, entry };
  });
}

export const droneLighting: Record<
  Phase,
  { brightness: number; saturation: number; contrast: number; hue: number }
> = {
  day: { brightness: 1, saturation: 0.1, contrast: 0.06, hue: 0 },
  dusk: { brightness: 0.74, saturation: 0.05, contrast: 0.2, hue: -8 },
  night: { brightness: 0.6, saturation: -0.4, contrast: 0.24, hue: 0 },
  dawn: { brightness: 0.7, saturation: -0.2, contrast: 0.12, hue: 6 },
};
/** How strongly the circuit's own lighting shows: 0 by day, 1 at night. */
export const droneLit = (phase: Phase) =>
  phase === "night" ? 1 : phase === "dusk" ? 0.55 : phase === "dawn" ? 0.3 : 0;

/** Paint the aerial photograph for the hour. `layer` is the raster layer id. */
export function lightDroneMap(m: GeoMap, layer: string, phase: Phase) {
  const look = droneLighting[phase];
  m.setPaintProperty(layer, "raster-brightness-max", look.brightness);
  m.setPaintProperty(layer, "raster-saturation", look.saturation);
  m.setPaintProperty(layer, "raster-contrast", look.contrast);
  m.setPaintProperty(layer, "raster-hue-rotate", look.hue);
}

const smooth = (x: number) => x * x * (3 - 2 * x);
const deg = (radians: number) => (radians * 180) / Math.PI;

export type DroneFrame = {
  cls: ClassName;
  /** Lap fraction of the followed car, along the mapped centreline. */
  fraction: number;
  /** Modelled speed, km/h. */
  kmh: number;
  /** Seconds into the followed car's lap, and its lap time. */
  elapsed: number;
  lap: number;
  /** The followed car on the driving line, metres from the track origin. */
  x: number;
  z: number;
  longitude: number;
  latitude: number;
  heading: number;
  /** How its path bends there, 1/m, positive to the right. */
  bend: number;
  /** 0 to 1: how hard it is braking. */
  brake: number;
};

/** A camera over the lap: the point it looks at, metres from the track origin, and from where. */
export type Shot = { x: number; z: number; bearing: number; zoom: number; pitch: number; distance: number };

export function createDroneRig(
  track: TrackGeo,
  gaps: Record<ClassName, number>,
) {
  const models = Object.fromEntries(
    classOrder.map((cls) => [cls, speedModel(track, cls)]),
  ) as Record<ClassName, SpeedModel>;
  const states: DroneCarState[] = classOrder.map(() => ({
    x: 0,
    z: 0,
    heading: 0,
    visible: false,
    brake: 0,
  }));
  // Geographic position of every car, for map markers.
  const points = classOrder.map(() => ({
    longitude: 0,
    latitude: 0,
    heading: 0,
  }));
  const fractions = classOrder.map(() => 0);
  // Camera memory: eased zoom and bearing, and a slow clock for the drift.
  let zoom: number | null = null,
    bearing = 0,
    drift = 0;

  const aheadBearing = (fraction: number, metres: number) => {
    const here = lineAt(track, fraction);
    const ahead = lineAt(track, fraction + metres / track.length);
    return 90 + deg(Math.atan2(ahead.z - here.z, ahead.x - here.x));
  };

  const bendAt = (fraction: number) => {
    const step = 7 / track.length;
    const turn = lineAt(track, fraction + step).heading - lineAt(track, fraction - step).heading;
    return Math.atan2(Math.sin(turn), Math.cos(turn)) / 14;
  };

  return {
    models,
    points: () => points,
    /** The race time at which a class reaches a lap fraction. */
    timeAt(cls: ClassName, fraction: number) {
      return timeAtFraction(models[cls], fraction) - gaps[cls];
    },
    /**
     * Put every car where it is at race time `t`, measured from the followed
     * car, and report that car's telemetry.
     */
    place(
      t: number,
      followed: ClassName,
      shown?: Record<ClassName, boolean>,
    ): DroneFrame {
      const model = models[followed];
      const fraction = fractionAtTime(model, t + gaps[followed], track.length);
      const car = lineAt(track, fraction);
      classOrder.forEach((cls, i) => {
        const f =
          cls === followed
            ? fraction
            : fractionAtTime(models[cls], t + gaps[cls], track.length);
        fractions[i] = f;
        const point = cls === followed ? car : lineAt(track, f);
        const state = states[i];
        state.x = point.x - car.x;
        state.z = point.z - car.z;
        state.heading = point.heading;
        state.brake = brakeAt(models[cls], f);
        state.visible =
          (shown?.[cls] ?? true) && Math.hypot(state.x, state.z) < 1400;
        points[i].longitude = point.longitude;
        points[i].latitude = point.latitude;
        points[i].heading = point.heading;
      });
      return {
        cls: followed,
        fraction,
        kmh: speedAt(model, fraction) * 3.6,
        elapsed:
          (((t + gaps[followed]) % model.lapTime) + model.lapTime) %
          model.lapTime,
        lap: model.lapTime,
        x: car.x,
        z: car.z,
        longitude: car.longitude,
        latitude: car.latitude,
        heading: car.heading,
        bend: bendAt(fraction),
        brake: brakeAt(model, fraction),
      };
    },
    /**
     * The cars of the last `place`, on their ground: metres from the track
     * origin, at the height and slope `roadAt` gives for the lap.
     */
    standing(frame: DroneFrame, roadAt: (fraction: number) => number): DroneCarState[] {
      return classOrder.map((_, i) => {
        const f = fractions[i],
          step = 10 / track.length;
        return {
          ...states[i],
          x: frame.x + states[i].x,
          z: frame.z + states[i].z,
          y: roadAt(f) + 0.03,
          pitch: Math.atan2(roadAt(f + step) - roadAt(f - step), 20),
        };
      });
    },
    /** Forget the camera's momentum, e.g. when the chase starts or jumps. */
    cut() {
      zoom = null;
      drift = 0;
    },
    /**
     * Move the chase camera on by one frame. `dt` is real seconds, so the camera
     * eases the same whatever the playback speed. A helicopter shot: tighter
     * in the slow corners, pulled back and flatter where the ground goes by
     * fastest, but never so close that a hairpin looks like a crawl.
     * `low` puts the car that far below the middle, as a part of the height.
     */
    shot(frame: DroneFrame, dt: number, height: number, low = 0.13): Shot {
      const pace = smooth(Math.min(1, Math.max(0, (frame.kmh - 80) / 250)));
      const goalZoom = 19.25 - pace * 0.55;
      // Look where the line goes over the next second or so.
      const goal = aheadBearing(
        frame.fraction,
        Math.max(45, (frame.kmh / 3.6) * 0.9),
      );
      if (zoom === null) {
        zoom = goalZoom;
        bearing = goal;
      }
      drift += dt;
      zoom += (goalZoom - zoom) * Math.min(1, dt * 0.8);
      bearing += (((goal - bearing + 540) % 360) - 180) * Math.min(1, dt * 1.8);
      const view = bearing + Math.sin(drift / 11) * 12;
      // Low enough for the sky, and what hangs in it, to be in the picture.
      const tilt = 74 + pace * 2.5 + Math.sin(drift / 13) * 1.5;
      // Frame the car in the lower part of the picture by aiming the camera
      // at the road ahead of it. (Map padding would do this too, but the sky
      // is drawn from the unpadded centre and leaves a blank band.)
      const metresPerPixel =
        (78271.517 * Math.cos((frame.latitude * Math.PI) / 180)) / 2 ** zoom;
      const lead =
        (height * low * metresPerPixel) / Math.cos((tilt * Math.PI) / 180);
      const rad = (view * Math.PI) / 180;
      return {
        x: frame.x + Math.sin(rad) * lead,
        z: frame.z - Math.cos(rad) * lead,
        bearing: view,
        zoom: zoom + Math.sin(drift / 9) * 0.1,
        pitch: tilt,
        distance: 1.5 * height * metresPerPixel,
      };
    },
    /** The same shot, taken by a map. */
    chase(m: GeoMap, frame: DroneFrame, dt: number, height: number, low?: number) {
      const { x, z, bearing, zoom, pitch } = this.shot(frame, dt, height, low);
      m.jumpTo({ center: unprojectXZ(track, x, z), bearing, zoom, pitch });
    },
  };
}
export type DroneRig = ReturnType<typeof createDroneRig>;
