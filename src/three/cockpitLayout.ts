import type { Car } from "../data/cars.ts";
import type { Body } from "./body.ts";
import type { Shape } from "./shapes.ts";
import type { V3 } from "./primitives.tsx";

// World coordinates before the cockpit Part explosion offset. Front is +X.
export function cockpitLayout(car: Car, body: Body, shape: Shape) {
  const prototype = car.category !== "LMGT3";
  const x = body.x(shape.cockpit.roof);
  const z = prototype ? 0.08 : -0.36;
  const floor = prototype ? 0.12 : 0.17;
  // The wheel, a little ahead of the roof's peak; the rest follows the driver's
  // reach from it. Prototype drivers recline with their feet near the axle.
  const wheel = x + (prototype ? 0.6 : 0.4);
  const hip = wheel - (prototype ? 0.46 : 0.47);
  return {
    prototype,
    floor,
    z,
    seatX: hip,
    wheel: [wheel, prototype ? 0.5 : 0.62, z] as V3,
    dash: [wheel + 0.19, prototype ? 0.64 : 0.75, z] as V3,
    pedals: [wheel + 0.38, floor + 0.035, z] as V3,
    seat: [hip - 0.1, floor + 0.35, z] as V3,
    // Bounds exclude the separate chassis/roll cage and exploded offset.
    bounds: {
      min: [hip - 0.42, floor - 0.025, prototype ? -0.3 : -0.68] as V3,
      max: [wheel + 0.69, prototype ? 0.96 : 1.04, prototype ? 0.35 : 0.55] as V3,
    },
  };
}
