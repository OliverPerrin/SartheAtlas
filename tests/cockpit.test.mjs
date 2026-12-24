import { test } from "node:test";
import assert from "node:assert/strict";
import { cars } from "../src/data/cars.ts";
import { shapes } from "../src/three/shapes.ts";
import { Body } from "../src/three/body.ts";
import { cockpitLayout } from "../src/three/cockpitLayout.ts";

test("prototype and GT cabins keep a recognisably different layout on every car", () => {
  for (const car of cars) {
    const shape = shapes[car.id];
    const body = new Body(shape.body);
    const layout = cockpitLayout(car, body, shape);
    const gt = car.category === "LMGT3";
    assert.equal(layout.prototype, !gt);
    assert.ok(
      [...layout.pedals, ...layout.wheel, ...layout.seat].every(Number.isFinite),
    );
    assert.ok(layout.pedals[0] > layout.seatX, "pedals sit ahead of the seat");
    assert.ok(layout.wheel[0] > layout.seatX, "wheel sits ahead of the seat");
    if (gt) {
      // GT cabins are offset toward the driver's side, wider and sit higher.
      assert.ok(layout.z < 0, "GT seat is offset from the centreline");
      assert.ok(layout.floor >= 0.17);
      const width = layout.bounds.max[2] - layout.bounds.min[2];
      assert.ok(width > 1.2, "GT cabin has a wider door-to-door surround");
      assert.ok(layout.bounds.min[2] < -0.6);
    } else {
      // Driver to the left, feet angled into the tapered nose.
      assert.ok(layout.z >= -0.2 && layout.z <= -0.17);
      assert.equal(layout.wheel[2], layout.z);
      assert.equal(layout.seat[2], layout.z);
      assert.ok(layout.pedals[2] >= -0.09 && layout.pedals[2] <= -0.06);
      assert.ok(layout.floor <= 0.12);
      const width = layout.bounds.max[2] - layout.bounds.min[2];
      assert.ok(width < 0.8, "seat and electronics fit a narrow prototype tub");
    }
  }
});
