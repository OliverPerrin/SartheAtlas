import type { Car } from "../data/cars.ts";
import type { Body } from "./body.ts";
import type { Shape } from "./shapes.ts";
import type { V3 } from "./primitives.tsx";

// World coordinates before the cockpit Part explosion offset. Front is +X.
export function cockpitLayout(car: Car, body: Body, shape: Shape) {
  const prototype = car.category !== "LMGT3";
  const x = body.x(shape.cockpit.roof);
  // Right is +Z. The LMP2 side wall is 35 mm farther inboard.
  const narrow = car.category === "LMP2";
  const z = prototype ? (narrow ? -0.17 : -0.185) : -0.36;
  const floor = prototype ? 0.12 : 0.17;
  // The wheel, a little ahead of the roof's peak; the rest follows the driver's
  // reach from it. Prototype drivers recline with their feet near the axle.
  const wheel = x + (prototype ? 0.6 : 0.4);
  const hip = wheel - (prototype ? 0.46 : 0.47);
  // Leave room for the master cylinders ahead of the pedals in short noses.
  const pedalX = prototype ? Math.min(wheel + 0.38, body.frontX - 0.155) : wheel + 0.38;
  return {
    prototype,
    floor,
    z,
    seatX: hip,
    wheel: [wheel, prototype ? 0.575 : 0.62, z] as V3,
    dash: [wheel + 0.19, prototype ? 0.64 : 0.75, z] as V3,
    pedals: [pedalX, floor + (prototype ? 0.045 : 0.035), prototype ? -0.063 : z] as V3,
    seat: [hip - 0.1, floor + 0.35, z] as V3,
    // Bounds exclude the separate chassis/roll cage and exploded offset.
    bounds: {
      min: [hip - 0.42, floor - 0.025, prototype ? (narrow ? -0.39 : -0.425) : -0.68] as V3,
      max: [prototype ? pedalX + 0.21 : wheel + 0.69, 1.04, prototype ? 0.365 : 0.55] as V3,
    },
  };
}
