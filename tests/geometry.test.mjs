import { test } from "node:test";
import assert from "node:assert/strict";
import { cars } from "../src/data/cars.ts";
import { Body } from "../src/three/body.ts";
import { shapes } from "../src/three/shapes.ts";

test("car families retain distinct silhouette parameters and the wheel arches clear slick tyres", () => {
  assert.equal(
    new Set(cars.map((car) => JSON.stringify(shapes[car.id].body))).size,
    cars.length,
  );
  for (const car of cars) {
    const body = new Body(shapes[car.id].body);
    for (const axle of [body.frontX, body.rearX]) {
      const floor = body.f.floorY(body.t(axle));
      assert.ok(
        body.archY(axle, floor) > body.spec.wheelR * 2,
        `${car.id}: wheel clearance`,
      );
    }
  }
});

test("GT bodies carry a full-width greenhouse, a waist between flared arches and rounded bumpers", () => {
  for (const car of cars.filter((c) => c.category === "LMGT3")) {
    const shape = shapes[car.id];
    const body = new Body(shape.body);
    const { from, roof, to } = shape.cockpit;
    assert.ok(from < roof && roof < to, `${car.id}: cabin stations in order`);
    const pillar = roof + 0.06;
    // The glass base stands close to the door skin, not on a wide shelf.
    const door = body.pointAt(pillar, 0.32).z;
    const glassBase = body.pointAt(pillar, 0.72).z;
    assert.ok(door - glassBase < 0.3, `${car.id}: shelf ${(door - glassBase).toFixed(2)} m`);
    assert.ok(glassBase > 0.58, `${car.id}: cabin width`);
    // The roof stands well clear of the belt line.
    assert.ok(
      body.pointAt(roof, 1).y - body.pointAt(pillar, 0.72).y > 0.22,
      `${car.id}: greenhouse height`,
    );
    // Fenders are the widest points; the doors sit inside them.
    const front = body.halfWidthAt(body.t(body.frontX));
    const rear = body.halfWidthAt(body.t(body.rearX));
    assert.ok(body.halfWidthAt(pillar) <= Math.max(front, rear) + 1e-9, `${car.id}: waist`);
    // Both bumpers turn their corners in plan.
    assert.ok(body.halfWidthAt(0) < body.halfWidthAt(0.08) - 0.1, `${car.id}: nose corner`);
    assert.ok(body.halfWidthAt(1) < body.halfWidthAt(0.93) - 0.1, `${car.id}: tail corner`);
  }
});
