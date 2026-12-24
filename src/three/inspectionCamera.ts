import type { Car } from "../data/cars.ts";
import type { Body } from "./body.ts";
import type { Shape } from "./shapes.ts";
import type { Preset } from "./cameraPresets.ts";
import type { V3 } from "./primitives.tsx";
import * as THREE from "three";
import { cockpitLayout } from "./cockpitLayout.ts";
import { layerWeights } from "./layerPlan.ts";
import { mechanicalLayout } from "./mechanicalGeometry.ts";

export function setCameraProjection(
  camera: THREE.PerspectiveCamera,
  fov: number,
  near: number,
) {
  camera.fov = fov;
  camera.near = near;
  camera.updateProjectionMatrix();
}

export function inspectionFrame(
  car: Car,
  body: Body,
  shape: Shape,
  preset: Preset,
  lift: number,
) {
  const layers = layerWeights(lift);
  const cabinRise = 0.72 * layers.cabin;
  const cockpit = cockpitLayout(car, body, shape);
  // From the prototype driver's eye, or over the GT driver's shoulder.
  if (preset === "cockpit") {
    const [x, y, z] = cockpit.wheel;
    const frame = cockpit.prototype
      ? { from: [-0.56, 0.28, 0], at: [0, 0.085, 0.045], fov: 65 }
      : { from: [-0.52, 0.33, 0.36], at: [0.12, -0.03, 0.14], fov: 66 };
    // Low roofs have the cage just above the driver's eyes: stay under it.
    const at = x + frame.from[0];
    const roof = body.topAt((body.spec.length / 2 - at) / body.spec.length) - 0.23;
    const eye = cockpit.prototype ? y + frame.from[1] : Math.min(y + frame.from[1], roof);
    return {
      position: [at, eye + cabinRise, z + frame.from[2]] as V3,
      target: [x + frame.at[0], y + frame.at[1] + cabinRise, z + frame.at[2]] as V3,
      fov: frame.fov,
    };
  }
  // Under the wheel, looking down the footwell. A prototype's is a closed
  // carbon cell, so nothing outside it can see the pedals.
  if (preset === "pedals") {
    const [x, y, z] = cockpit.pedals;
    const eyeX = cockpit.prototype ? Math.max(x - 0.34, cockpit.wheel[0] + 0.04) : x - 0.34;
    return {
      position: [eyeX, y + 0.27 + cabinRise, z + 0.02] as V3,
      target: [x + 0.06, y + 0.06 + cabinRise, z] as V3,
      fov: 62,
    };
  }
  // Ahead of the front corner and level with the wheel arch: disc, upright,
  // arms and spring all show, and the cage stays behind them.
  if (preset === "running")
    return {
      position: [
        body.frontX + 1.05,
        1.05 + 0.05 * layers.bodywork,
        body.wheelZ + 0.1 + 0.35 * layers.cabin,
      ] as V3,
      target: [
        body.frontX - 0.05,
        0.36 + 0.04 * layers.cabin,
        body.wheelZ * 0.6 + 0.5 * layers.cabin,
      ] as V3,
      fov: 36,
    };
  const engine = mechanicalLayout(car, body, shape).engineX;
  const engineRise = 0.5 * layers.cabin;
  const frontQuarter = {
    position: [
      engine + 1.15 - 0.08 * layers.cabin,
      1.48 + engineRise,
      1.15,
    ] as V3,
    target: [engine - 0.08 * layers.cabin, 0.47 + engineRise, 0] as V3,
    fov: 42,
  };
  if (preset === "powertrain") {
    // Front-mid cars present the engine bay towards the nose. Cars with the
    // engine amidships or in the tail have the tub, fuel cell and roll hoop
    // packed ahead of it, so look in from the rear quarter; sit level with the
    // deck so the near bank crowns read over the plenum and the hoop only
    // crosses the far edge of the frame.
    if (car.engine.position === "front-mid") return frontQuarter;
    if (car.engine.position === "rear")
      return {
        position: [engine - 0.9, 1.12 + engineRise, 0.98] as V3,
        target: [engine + 0.04, 0.45 + engineRise, 0] as V3,
        fov: 46,
      };
    // Mid cars hide the engine behind the tub, fuel cell and roll hoop. Sit
    // level with the deck so the near-bank crowns read over the plenum: GT
    // machinery packs lower and tighter, prototype pipework sits squarer and
    // needs a touch more stand-off to clear the lifted covers.
    const gt = car.category === "LMGT3";
    return {
      position: [
        engine - (gt ? 0.44 : 0.8),
        (gt ? 1.4 : 1.55) + engineRise,
        gt ? 1.4 : 1.2,
      ] as V3,
      target: [engine, 0.4 + engineRise, 0] as V3,
      fov: 46,
    };
  }
  return frontQuarter;
}
