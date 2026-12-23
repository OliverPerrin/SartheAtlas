import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import {
  buildTrack,
  pointAt,
  acrossBridges,
  profileElevationAt,
  projectLngLat,
  unprojectXZ,
} from "../src/data/trackGeo.ts";

const geography = JSON.parse(
  await readFile(
    new URL("../public/data/sarthe.geojson", import.meta.url),
    "utf8",
  ),
);
const base = buildTrack(geography.features);
const origin = [base.origin.longitude, base.origin.latitude];
const syntheticContext = () => ({
  schemaVersion: 1,
  origin,
  elevation: {
    source: "Synthetic interpolation fixture",
    verticalDatum: "NGF-IGN69",
    samples: [
      {
        fraction: 0,
        distance: 0,
        lng: origin[0],
        lat: origin[1],
        elevation: 50,
      },
      {
        fraction: 0.25,
        distance: base.length / 4,
        lng: origin[0],
        lat: origin[1],
        elevation: null,
      },
      {
        fraction: 0.5,
        distance: base.length / 2,
        lng: origin[0],
        lat: origin[1],
        elevation: 60,
      },
      {
        fraction: 1,
        distance: base.length,
        lng: origin[0],
        lat: origin[1],
        elevation: 50,
      },
    ],
  },
});

test("the real circuit outline round-trips through metric scene coordinates without moving its geographic position", () => {
  assert.equal(base.points.length, base.lngLat.length);
  assert.equal(base.points.length, base.elevations.length);
  assert.equal(base.cum.length, base.points.length + 1);
  for (let index = 0; index < base.points.length; index += 13) {
    const [longitude, latitude] = base.lngLat[index];
    const [x, z] = projectLngLat(base, longitude, latitude);
    assert.ok(Math.abs(x - base.points[index][0]) < 1e-7);
    assert.ok(Math.abs(z - base.points[index][1]) < 1e-7);
    const restored = unprojectXZ(base, x, z);
    assert.ok(Math.abs(restored[0] - longitude) < 1e-10);
    assert.ok(Math.abs(restored[1] - latitude) < 1e-10);
  }
  const [east] = projectLngLat(
    base,
    base.origin.longitude + 0.001,
    base.origin.latitude,
  );
  const [, north] = projectLngLat(
    base,
    base.origin.longitude,
    base.origin.latitude + 0.001,
  );
  assert.ok(east > 0, "positive scene x points east");
  assert.ok(north < 0, "positive scene z points south");
});

test("the lap stays closed and geographic interpolation agrees with its scene location", () => {
  assert.ok(base.length > 13000 && base.length < 14500);
  assert.ok(
    base.cum.every(
      (distance, index) => index === 0 || distance > base.cum[index - 1],
    ),
  );
  const start = pointAt(base, 0),
    finish = pointAt(base, 1),
    repeated = pointAt(base, 2);
  assert.deepEqual(finish, start);
  assert.deepEqual(repeated, start);
  for (const fraction of [0, 0.07, 0.25, 0.57, 0.82, 0.9999]) {
    const point = pointAt(base, fraction);
    assert.ok(
      [point.x, point.z, point.heading, point.longitude, point.latitude].every(
        Number.isFinite,
      ),
    );
    const projected = projectLngLat(base, point.longitude, point.latitude);
    assert.ok(
      Math.hypot(projected[0] - point.x, projected[1] - point.z) < 1e-6,
    );
  }
});

test("an unavailable elevation source does not turn into a measured zero-height lap", () => {
  assert.equal(base.contextStatus, "unavailable");
  assert.ok(base.elevations.every((elevation) => elevation === null));
  assert.equal(pointAt(base, 0.35).elevation, null);
  assert.equal(
    pointAt(base, 0.35).y,
    0,
    "flat fallback is only a neutral scene offset",
  );
});

test("known profile anchors remain valid, and interpolation never bridges a missing source segment", () => {
  const context = syntheticContext();
  assert.equal(profileElevationAt(context, 0), 50);
  assert.equal(profileElevationAt(context, 0.25), null);
  assert.equal(profileElevationAt(context, 0.1), null);
  assert.equal(profileElevationAt(context, 0.4), null);
  assert.equal(profileElevationAt(context, 0.5), 60);
  assert.equal(profileElevationAt(context, 0.75), 55);
  assert.equal(profileElevationAt(context, 1), 50);
});

test("explicit missing indexed heights are preserved even when a second profile could supply a value", () => {
  const context = syntheticContext();
  context.elevation.samples = [
    { ...context.elevation.samples[0], elevation: 50 },
    { ...context.elevation.samples.at(-1), elevation: 50 },
  ];
  context.elevation.trackSamples = Array(base.points.length + 1).fill(50);
  context.elevation.trackSamples[5] = null;
  const track = buildTrack(geography.features, context);
  assert.equal(track.elevations[5], null);
  assert.equal(track.elevations[6], 50);
  assert.equal(track.contextStatus, "partial");
  const middleOfMissingSegment =
    (track.cum[4] + track.cum[5]) / 2 / track.length;
  assert.equal(pointAt(track, middleOfMissingSegment).elevation, null);
  assert.equal(pointAt(track, track.cum[6] / track.length).elevation, 50);
});

const context = JSON.parse(
  await readFile(
    new URL("../public/data/circuit-context.json", import.meta.url),
    "utf8",
  ),
);
const sourcedTrack = buildTrack(geography.features, context);
test("the frozen IGN samples retain a genuine non-flat NGF-IGN69 profile and align with the mapped outline", () => {
  const elevation = context.elevation;
  assert.equal(elevation.source, "IGN RGE ALTI");
  assert.equal(elevation.resource, "ign_rge_alti_wld");
  assert.equal(elevation.verticalDatum, "NGF-IGN69");
  assert.equal(elevation.verticalCrs, "EPSG:5720");
  assert.equal(elevation.units, "m");
  assert.equal(elevation.samples.length, 801);
  assert.equal(
    elevation.trackSamples.length,
    geography.features.find((feature) => feature.properties.role === "outline")
      .geometry.coordinates.length,
  );
  assert.equal(elevation.samples[0].fraction, 0);
  assert.equal(elevation.samples.at(-1).fraction, 1);
  assert.equal(
    elevation.samples[0].elevation,
    elevation.samples.at(-1).elevation,
  );
  assert.ok(
    elevation.samples.every(
      (sample, index) =>
        Number.isFinite(sample.elevation) &&
        (index === 0 ||
          sample.fraction > elevation.samples[index - 1].fraction),
    ),
  );
  const heights = elevation.samples.map((sample) => sample.elevation);
  assert.equal(Math.min(...heights), elevation.minimum);
  assert.equal(Math.max(...heights), elevation.maximum);
  assert.equal(elevation.missingCount, 0);
  assert.ok(
    elevation.maximum - elevation.minimum > 30 &&
      elevation.maximum - elevation.minimum < 50,
    "Sarthe's observed ground relief is retained, not flattened",
  );
  assert.ok(elevation.minimum > 40 && elevation.maximum < 90);
  assert.equal(sourcedTrack.contextStatus, "ready");
  assert.equal(sourcedTrack.elevations.length, sourcedTrack.points.length);
  for (let index = 0; index < sourcedTrack.points.length; index += 17) {
    assert.equal(sourcedTrack.elevations[index], elevation.trackSamples[index]);
  }
  // The graph carries the road over the three underpasses and changes nothing else.
  const road = acrossBridges(heights);
  const lifted = heights.flatMap((height, index) => (road[index] === height ? [] : [index]));
  assert.deepEqual(lifted, [116, 143, 692]);
  assert.deepEqual(acrossBridges([50, null, 50, 44, 50]), [50, null, 50, 50, 50]);
  for (const fraction of [0, 0.12, 0.37, 0.63, 0.86, 0.99]) {
    const point = pointAt(sourcedTrack, fraction);
    assert.ok(Number.isFinite(point.elevation));
    assert.ok(
      Math.abs(point.y + sourcedTrack.elevationBase - point.elevation) < 1e-8,
      "scene height is a relative offset, not a changed source datum",
    );
  }
  assert.ok(
    typeof elevation.accuracy === "string" && elevation.accuracy.length > 10,
    "source accuracy description survives the snapshot",
  );
});

test("the frozen source register keeps provider attribution and licences separate from numerical precision", async () => {
  assert.ok(Number.isFinite(Date.parse(context.fetchedAt)));
  assert.match(context.source.attribution, /IGN/);
  assert.equal(new URL(context.source.license).hostname, "www.etalab.gouv.fr");
  assert.equal(context.source.trackGeometry.license, "ODbL-1.0");
  assert.match(context.source.trackGeometry.source, /OpenStreetMap/);
  assert.match(context.source.trackGeometry.sha256, /^[0-9a-f]{64}$/);
  const sourceBytes = await readFile(
    new URL("../public/data/sarthe.geojson", import.meta.url),
  );
  assert.equal(
    createHash("sha256").update(sourceBytes).digest("hex"),
    context.source.trackGeometry.sha256,
  );
  assert.equal(
    new URL(context.source.elevationResource).hostname,
    "data.geopf.fr",
  );
  assert.match(
    context.elevation.limitation,
    /precision is not measurement accuracy/i,
  );
});
