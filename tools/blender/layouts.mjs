// Writes the app's own packaging (axles, engine and gearbox positions, cockpit)
// to .build/layouts.json, so the modelled insides sit where the app expects them.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { cars } from "../../src/data/cars.ts";
import { engineeringLayoutFor } from "../../src/data/engineeringDetails.ts";
import { Body } from "../../src/three/body.ts";
import { cockpitLayout } from "../../src/three/cockpitLayout.ts";
import { inspectionFrame } from "../../src/three/inspectionCamera.ts";
import { mechanicalLayout } from "../../src/three/mechanicalGeometry.ts";
import { shapes } from "../../src/three/shapes.ts";

export function layouts() {
  return Object.fromEntries(
    cars.map((car) => {
      const shape = shapes[car.id];
      const body = new Body(shape.body);
      const { from, to, roof } = shape.cockpit;
      return [
        car.id,
        {
          category: car.category,
          platform: car.platform,
          engine: car.engine,
          hybrid: car.hybrid?.kind ?? null,
          gears: /seven[-\s]speed/i.test(car.gearbox) ? 7 : 6,
          frontX: body.frontX,
          rearX: body.rearX,
          wheelZ: body.wheelZ,
          wheelR: body.spec.wheelR,
          tyreW: body.spec.tyreW,
          layout: mechanicalLayout(car, body, shape),
          cockpit: cockpitLayout(car, body, shape),
          cabin: { from: body.x(from), to: body.x(to), roof: body.x(roof) },
          architecture: engineeringLayoutFor(car),
          tyres: car.tyres,
          // Where the app's inside views stand, for the stills that open them.
          cameras: Object.fromEntries(["cockpit", "pedals", "powertrain", "running"].map((view) => [view, inspectionFrame(car, body, shape, view, 0)])),
        },
      ];
    }),
  );
}

export function writeLayouts(dir) {
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, "layouts.json"), JSON.stringify(layouts()));
}

if (process.argv[1] === new URL(import.meta.url).pathname) writeLayouts(join(new URL(".", import.meta.url).pathname, ".build"));
