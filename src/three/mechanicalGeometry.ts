import type { Car } from "../data/cars.ts";
import { engineeringLayoutFor } from "../data/engineeringDetails.ts";
import type { Body } from "./body.ts";
import { cockpitLayout } from "./cockpitLayout.ts";
import type { Shape } from "./shapes.ts";

export type MechanicalLayout = {
  engineX: number;
  engineY: number;
  engineLength: number;
  engineScale: number;
  gearboxX: number;
  gearboxLength: number;
  gearboxY: number;
  gearboxTransverse: boolean;
  rearTransaxle: boolean;
  fuelX: number;
};

// Packaging for the educational assembly. These are deliberately not CAD
// dimensions. Verified architecture is separate from this representative layout.
export function mechanicalLayout(
  car: Car,
  body: Body,
  shape: Shape,
): MechanicalLayout {
  const prototype = car.category !== "LMGT3";
  const rearCabin = body.x(shape.cockpit.to);
  const engineLength =
    car.engine.cylinders >= 12
      ? 0.82
      : car.engine.cylinders >= 8
        ? 0.64
        : car.engine.config === "I"
          ? 0.72
          : 0.54;
  const architecture = engineeringLayoutFor(car);
  const rearTransaxle =
    car.engine.position === "front-mid" &&
    architecture.gearboxLocation === "rear";
  let engineX: number;
  let gearboxX: number;
  let gearboxLength: number;
  if (prototype) {
    engineX = rearCabin - 0.15 - engineLength / 2;
    const start = engineX - engineLength / 2 - 0.02;
    gearboxLength = Math.max(0.35, start - (body.rearX - 0.42));
    gearboxX = start - gearboxLength / 2;
  } else if (car.engine.position === "front-mid") {
    // Over the front axle, but never so far back that it stands in the footwell.
    const firewall = cockpitLayout(car, body, shape).pedals[0] + 0.2;
    engineX = Math.max(body.frontX - engineLength / 2 + 0.05, firewall + 0.04 + engineLength * 0.46);
    gearboxLength = 0.46;
    // Only catalogue architectures explicitly identifying a transaxle get one.
    gearboxX = rearTransaxle
      ? body.rearX - 0.05
      : engineX - engineLength / 2 - gearboxLength / 2;
  } else if (car.engine.position === "mid") {
    engineX = body.rearX + 0.2 + engineLength / 2;
    gearboxLength = 0.44;
    gearboxX = body.rearX - 0.28;
  } else {
    engineX = body.rearX - 0.12 - engineLength / 2;
    gearboxLength = 0.42;
    gearboxX = body.rearX + 0.25;
  }
  return {
    engineX,
    engineLength,
    // Crank height. Race engines sit as low as the sump and clutch allow; the
    // flat-six is held up by the exhaust beneath it.
    engineY: prototype
      ? 0.215
      : car.engine.position === "rear"
        ? 0.33
        : car.engine.position === "mid"
          ? 0.24
          : 0.26,
    engineScale: prototype ? 1 : 0.92,
    gearboxX,
    gearboxLength,
    gearboxY: 0.3,
    gearboxTransverse: car.platform === "LMDh" || car.id === "oreca",
    rearTransaxle,
    // Behind the driver and against the engine, over the torque tube when the
    // engine is in front, or in the nose where the maker puts it there.
    fuelX:
      architecture.fuelLocation === "front"
        ? body.frontX - 0.22
        : prototype
          ? rearCabin + 0.02
          : car.engine.position === "front-mid"
            ? body.x(shape.cockpit.roof) - 0.65
            : engineX + (engineLength * 0.92) / 2 + 0.2,
  };
}

export function engineBanks(car: Car, length: number) {
  const count =
    car.engine.config === "I" ? car.engine.cylinders : car.engine.cylinders / 2;
  const sides = car.engine.config === "I" ? [0] : [-1, 1];
  const halfAngle =
    car.engine.config === "F"
      ? Math.PI / 2
      : (car.engine.bankAngle * Math.PI) / 360;
  return sides.map((side) => ({
    side,
    angle: side * halfAngle,
    cylinders: Array.from(
      { length: count },
      (_, i) => -length * 0.38 + (i * length * 0.76) / Math.max(1, count - 1),
    ),
  }));
}

export function rotatedBankPoint(
  x: number,
  y: number,
  z: number,
  angle: number,
): [number, number, number] {
  return [
    x,
    y * Math.cos(angle) - z * Math.sin(angle),
    y * Math.sin(angle) + z * Math.cos(angle),
  ];
}

// The Porsche rear engine reverses the bellhousing interface; other assemblies
// deliver torque toward the tail. Long front-engine propshafts remain separate.
export function drivelineInterfaces(car: Car, layout: MechanicalLayout) {
  const direction = car.engine.position === "rear" ? -1 : 1;
  const casingLength = layout.gearboxTransverse ? 0.38 : layout.gearboxLength;
  const bellhousingX = layout.gearboxX + direction * (casingLength / 2 + 0.08);
  const engineOutputX =
    layout.engineX - (direction * layout.engineLength * layout.engineScale) / 2;
  return {
    direction,
    bellhousingX,
    engineOutputX,
    couplingLength: Math.abs(engineOutputX - bellhousingX),
  };
}
