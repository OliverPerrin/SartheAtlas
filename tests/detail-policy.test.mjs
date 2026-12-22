import { test } from "node:test";
import assert from "node:assert/strict";
import { studyDetailPolicy } from "../src/three/detailPolicy.ts";

const assembled = { xray: false, selected: null };

test("an opaque assembled study does not construct hidden detailed systems", () => {
  assert.deepEqual(studyDetailPolicy(assembled, 0), {
    internals: false,
    wheelEnds: false,
  });
  assert.deepEqual(studyDetailPolicy({ ...assembled, selected: "body" }, 0), {
    internals: false,
    wheelEnds: false,
  });
  assert.deepEqual(
    studyDetailPolicy({ ...assembled, wheelsRemoved: true }, 0),
    { internals: false, wheelEnds: true },
  );
});

test("all reveal controls and internal selection restore detailed assemblies", () => {
  for (const flag of ["xray", "bodyRemoved", "sectioned", "inspection"]) {
    assert.deepEqual(
      studyDetailPolicy({ ...assembled, [flag]: true }, 0),
      { internals: true, wheelEnds: true },
      flag,
    );
  }
  assert.deepEqual(studyDetailPolicy(assembled, 1), {
    internals: true,
    wheelEnds: true,
  });
  for (const selected of [
    "engine",
    "gearbox",
    "hybrid",
    "chassis",
    "fuel",
    "cooling",
    "cockpit",
  ])
    assert.equal(
      studyDetailPolicy({ ...assembled, selected }, 0).internals,
      true,
      selected,
    );
  for (const selected of ["brakes", "suspension"])
    assert.equal(
      studyDetailPolicy({ ...assembled, selected }, 0).wheelEnds,
      true,
      selected,
    );
  assert.deepEqual(
    studyDetailPolicy(assembled, 0),
    { internals: false, wheelEnds: false },
    "reset returns to assembled construction",
  );
});
