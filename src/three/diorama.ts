import * as THREE from "three";
import {
  darkness,
  hourTint,
  mix,
  mixRGB,
  moonBearing,
  moonHeight,
  skyAt,
  smooth,
  sunBearing,
  sunHeight,
  toLinear,
} from "../data/sky.ts";
import type { RGB } from "../data/sky.ts";
import { sections } from "../data/track.ts";
import type { TrackGeo } from "../data/trackGeo.ts";
import { roadHeight } from "../data/twin.ts";
import type { TwinData } from "../data/twin.ts";
import { createTwin } from "./twin.ts";
import type { TwinModel } from "./twin.ts";

/**
 * The circuit as a scale model: a cut block of the real ground, with the lap
 * laid into it and the light of the hour.
 *
 * One unit is one metre, x east and z south of the track's origin, y up from
 * the lowest track elevation. Ground, road, trees and buildings come from the
 * national laser scan and photographs, see tools/circuit-twin.
 */
export const ROAD_HALF = 7;
const RAD = Math.PI / 180;
const random = (seed: number) => () => {
  seed = (seed * 1664525 + 1013904223) >>> 0;
  return seed / 4294967296;
};
const colour = (c: RGB, target: THREE.Color) => target.setRGB(...toLinear(c));

/** The sides of the cut, with a few beds of earth across them. */
function cutSides({ grid }: TwinModel) {
  const { heights, across: columns, down: rows, dx, dz, west, north } = grid;
  const low = heights.reduce((a, b) => Math.min(a, b), Infinity) - 62;
  const rim: [number, number, number][] = [];
  for (let c = 0; c < columns - 1; c++) rim.push([0, c, 0]);
  for (let r = 0; r < rows - 1; r++) rim.push([1, columns - 1, r]);
  for (let c = columns - 1; c > 0; c--) rim.push([2, c, rows - 1]);
  for (let r = rows - 1; r > 0; r--) rim.push([3, 0, r]);
  const beds = [0, 0.06, 0.1, 0.42, 0.46, 0.8, 1],
    tones = ["#6d6a48", "#6a553c", "#54422f", "#4c3d2e", "#40342a", "#362d26", "#2a2420"];
  const sides: number[] = [],
    paint: number[] = [],
    sideIndex: number[] = [];
  const tone = new THREE.Color();
  rim.forEach(([, c, r]) => {
    const y = heights[r * columns + c];
    beds.forEach((depth, b) => {
      sides.push(west + c * dx, mix(y, low, depth), north + r * dz);
      tone.set(tones[b]);
      paint.push(tone.r, tone.g, tone.b);
    });
  });
  for (let i = 0; i < rim.length; i++) {
    const a = i * beds.length,
      b = ((i + 1) % rim.length) * beds.length;
    for (let k = 0; k < beds.length - 1; k++)
      sideIndex.push(a + k, b + k, a + k + 1, b + k, b + k + 1, a + k + 1);
  }
  const wall = new THREE.BufferGeometry();
  wall.setAttribute("position", new THREE.Float32BufferAttribute(sides, 3));
  wall.setAttribute("color", new THREE.Float32BufferAttribute(paint, 3));
  wall.setIndex(sideIndex);
  const flat = wall.toNonIndexed();
  flat.computeVertexNormals();
  wall.dispose();
  const edge = new THREE.Mesh(
    flat,
    new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 1, side: THREE.DoubleSide }),
  );
  return { edge, low };
}

/** The lap: asphalt of one width close up, a broad coloured line from afar. */
function ribbon(track: TrackGeo, twin: TwinData, speeds: (fraction: number) => RGB) {
  const n = track.points.length;
  const position: number[] = [],
    out: number[] = [],
    side: number[] = [],
    part: number[] = [],
    speed: number[] = [],
    index: number[] = [];
  const tint = new THREE.Color();
  for (let i = 0; i <= n; i++) {
    const [x, z] = track.points[i % n];
    const [ax, az] = track.points[(i - 1 + n) % n],
      [bx, bz] = track.points[(i + 1) % n];
    const long = Math.hypot(bx - ax, bz - az) || 1;
    const fraction = track.cum[i % n] / track.length;
    const y = roadHeight(twin, fraction);
    const section = sections.find((s) => fraction >= s.from && fraction < s.to) ?? sections[0];
    for (const s of [-1, 1]) {
      position.push(x, y, z);
      out.push((-(bz - az) / long) * s, 0, ((bx - ax) / long) * s);
      side.push(s);
      tint.set(section.color);
      part.push(tint.r, tint.g, tint.b);
      const [r, g, b] = speeds(fraction);
      tint.setRGB(r / 255, g / 255, b / 255, THREE.SRGBColorSpace);
      speed.push(tint.r, tint.g, tint.b);
    }
    if (i < n) index.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(position, 3));
  geometry.setAttribute(
    "normal",
    new THREE.Float32BufferAttribute(new Float32Array(position.length).map((_, i) => (i % 3 === 1 ? 1 : 0)), 3),
  );
  geometry.setAttribute("aOut", new THREE.Float32BufferAttribute(out, 3));
  geometry.setAttribute("aSide", new THREE.Float32BufferAttribute(side, 1));
  geometry.setAttribute("aPart", new THREE.Float32BufferAttribute(part, 3));
  geometry.setAttribute("aSpeed", new THREE.Float32BufferAttribute(speed, 3));
  geometry.setIndex(index);
  const uniforms = {
    uHalf: { value: ROAD_HALF },
    uLift: { value: 0 },
    uSpeed: { value: 0 },
    uFar: { value: 1 },
    uLit: { value: 0.4 },
    uHalo: { value: 0 },
  };
  const road = new THREE.MeshStandardMaterial({
    roughness: 0.82,
    side: THREE.DoubleSide,
    polygonOffset: true,
    polygonOffsetFactor: -4,
    polygonOffsetUnits: -8,
  });
  const declare = `attribute vec3 aOut; attribute float aSide; attribute vec3 aPart; attribute vec3 aSpeed;
    uniform float uHalf; uniform float uLift; uniform float uSpeed; varying float vSide; varying vec3 vLine;`;
  road.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", `#include <common>\n${declare}`)
      .replace(
        "#include <begin_vertex>",
        `#include <begin_vertex>
        transformed += aOut * uHalf; transformed.y += uLift; vSide = aSide; vLine = mix(aPart, aSpeed, uSpeed);`,
      );
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        `#include <common>
        uniform float uFar; uniform float uLit; varying float vSide; varying vec3 vLine; float lapCore;`,
      )
      .replace(
        "#include <color_fragment>",
        `#include <color_fragment>
        float across = abs(vSide), soft = fwidth(vSide);
        vec3 asphalt = vec3(0.045, 0.046, 0.05);
        float edge = smoothstep(0.90 - soft, 0.90 + soft, across) * (1.0 - smoothstep(0.96 - soft, 0.96 + soft, across));
        lapCore = mix(edge, 1.0 - smoothstep(0.62 - soft, 0.62 + soft, across), uFar);
        vec3 close = mix(asphalt, mix(vec3(0.72), vLine, 0.8), edge);
        diffuseColor.rgb = mix(close, mix(asphalt * 0.5, vLine, lapCore), uFar);`,
      )
      .replace(
        "#include <emissivemap_fragment>",
        `#include <emissivemap_fragment>
        totalEmissiveRadiance += vLine * lapCore * uLit * mix(0.55, 1.0, uFar);`,
      );
  };
  const halo = new THREE.ShaderMaterial({
    uniforms,
    transparent: true,
    depthWrite: false,
    depthTest: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    vertexShader: `${declare}
      void main() {
        vSide = aSide; vLine = mix(aPart, aSpeed, uSpeed);
        vec3 p = position + aOut * uHalf * 4.6; p.y += uLift;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
      }`,
    fragmentShader: `uniform float uHalo; varying float vSide; varying vec3 vLine;
      void main() { gl_FragColor = vec4(vLine * uHalo * exp(-vSide * vSide * 5.0) * (1.0 - abs(vSide)), 1.0); }`,
  });
  // Where trees or a rise hide the line from afar, it shows through softly,
  // so that the lap never breaks into dashes.
  const through = new THREE.ShaderMaterial({
    uniforms,
    transparent: true,
    depthWrite: false,
    depthFunc: THREE.GreaterDepth,
    side: THREE.DoubleSide,
    vertexShader: `${declare}
      void main() {
        vSide = aSide; vLine = mix(aPart, aSpeed, uSpeed);
        vec3 p = position + aOut * uHalf; p.y += uLift;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
      }`,
    fragmentShader: `uniform float uFar; varying float vSide; varying vec3 vLine;
      void main() {
        float soft = fwidth(vSide);
        gl_FragColor = vec4(vLine * 0.8, uFar * 0.62 * (1.0 - smoothstep(0.62 - soft, 0.62 + soft, abs(vSide))));
        #include <colorspace_fragment>
      }`,
  });
  const lap = new THREE.Mesh(geometry, road),
    glow = new THREE.Mesh(geometry, halo),
    hidden = new THREE.Mesh(geometry, through);
  hidden.frustumCulled = false;
  lap.add(hidden);
  lap.receiveShadow = true;
  lap.frustumCulled = glow.frustumCulled = false;
  lap.renderOrder = 2;
  glow.renderOrder = 1;
  return { lap, glow, uniforms };
}

function skyDome() {
  const uniforms = {
    zenith: { value: new THREE.Color() },
    horizon: { value: new THREE.Color() },
    glow: { value: new THREE.Color() },
    sun: { value: new THREE.Vector3(0, 1, 0) },
    low: { value: 0 },
    shown: { value: 0 },
  };
  const dome = new THREE.Mesh(
    new THREE.SphereGeometry(1, 48, 24),
    new THREE.ShaderMaterial({
      uniforms,
      side: THREE.BackSide,
      transparent: true,
      depthWrite: false,
      vertexShader: `varying vec3 way; void main() { way = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: `uniform vec3 zenith, horizon, glow, sun; uniform float low, shown; varying vec3 way;
        float speck(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float puff(vec2 p) {
          vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
          return mix(mix(speck(i), speck(i + vec2(1, 0)), f.x), mix(speck(i + vec2(0, 1)), speck(i + vec2(1, 1)), f.x), f.y);
        }
        float clouds(vec2 p) {
          float v = 0.0, a = 0.5;
          for (int k = 0; k < 5; k++) { v += a * puff(p); p = mat2(1.6, 1.2, -1.2, 1.6) * p; a *= 0.5; }
          return v;
        }
        void main() {
          vec3 d = normalize(way);
          vec3 c = mix(horizon, zenith, pow(clamp(d.y * 1.9, 0.0, 1.0), 0.72));
          float near = max(0.0, dot(d, sun));
          c += glow * low * (pow(near, 18.0) * 0.55 + pow(near, 180.0) * 0.8);
          // A few fair-weather clouds, lit from the sun's side.
          if (d.y > 0.02) {
            vec2 over = d.xz / (d.y + 0.12) * 1.5;
            float here = clouds(over), towards_ = clouds(over + sun.xz * 0.22);
            float cover = smoothstep(0.50, 0.74, here) * smoothstep(0.02, 0.2, d.y);
            vec3 lit = mix(horizon, vec3(max(horizon.r, max(horizon.g, horizon.b))) * 1.25, 0.55) + glow * low * 0.5;
            c = mix(c, lit * (1.0 - 0.45 * smoothstep(-0.05, 0.22, towards_ - 0.5)), cover * 0.75);
          }
          c += vec3(1.0, 0.92, 0.75) * smoothstep(0.99972, 0.99985, near) * step(-0.02, sun.y) * 6.0;
          // Below the horizon only the haze over the furthest ground.
          gl_FragColor = vec4(c, shown * smoothstep(-0.075, -0.004, d.y));
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    }),
  );
  dome.renderOrder = -10;
  dome.frustumCulled = false;
  const next = random(77);
  const spots: number[] = [],
    lights: number[] = [];
  for (let i = 0; i < 1400; i++) {
    const y = 0.02 + next() * 0.95,
      a = next() * 6.2832,
      r = Math.sqrt(1 - y * y);
    spots.push(Math.cos(a) * r, y, Math.sin(a) * r);
    const l = 0.2 + next() ** 3 * 0.8;
    lights.push(l * 0.95, l * 0.97, l);
  }
  const stars = new THREE.Points(
    new THREE.BufferGeometry()
      .setAttribute("position", new THREE.Float32BufferAttribute(spots, 3))
      .setAttribute("color", new THREE.Float32BufferAttribute(lights, 3)),
    new THREE.PointsMaterial({
      size: 2.4,
      sizeAttenuation: false,
      vertexColors: true,
      transparent: true,
      depthWrite: false,
      toneMapped: false,
      fog: false,
    }),
  );
  stars.renderOrder = -9;
  stars.frustumCulled = false;
  const moonMap = new THREE.TextureLoader().load(`${import.meta.env.BASE_URL}hero/moon.webp`);
  moonMap.colorSpace = THREE.SRGBColorSpace;
  const moon = new THREE.Sprite(
    new THREE.SpriteMaterial({ map: moonMap, transparent: true, depthWrite: false, toneMapped: false, fog: false }),
  );
  moon.scale.setScalar(0.052);
  moon.renderOrder = -8;
  const group = new THREE.Group().add(dome, stars, moon);
  return { group, uniforms, stars, moon };
}

/** A bearing and height as a direction in the model. */
const towards = (bearing: number, height: number, target: THREE.Vector3) =>
  target.set(
    Math.sin(bearing * RAD) * Math.cos(height * RAD),
    Math.sin(height * RAD),
    -Math.cos(bearing * RAD) * Math.cos(height * RAD),
  );

export function createDiorama(
  track: TrackGeo,
  data: TwinData,
  speeds: (fraction: number) => RGB,
  light: boolean,
  onChange: () => void,
  finer?: Parameters<typeof createTwin>[1]["finer"],
) {
  const twin = createTwin(data, { light, onChange, finer });
  const { west, north, width, depth, columns, rows } = data.tiles;
  const long = width * columns,
    deep = depth * rows;
  const centre = new THREE.Vector3(west + long / 2, 0, north + deep / 2);
  const reach = Math.hypot(long, deep) / 2;
  const { edge, low } = cutSides(twin);
  const lap = ribbon(track, data, speeds);
  const lapLine = new THREE.Group().add(lap.lap, lap.glow);

  const sun = new THREE.DirectionalLight(0xffffff, 3);
  sun.castShadow = true;
  sun.shadow.mapSize.setScalar(light ? 2048 : 4096);
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 2;
  sun.shadow.intensity = 0.92;
  const fill = new THREE.HemisphereLight(0xffffff, 0x444444, 1);
  const sky = skyDome();
  const fog = new THREE.Fog(0x000000, 1e5, 1e6);
  // The followed car's headlamps, as one real light on the road and the trees.
  const lamps = new THREE.SpotLight(0xe8efff, 0, 260, 0.5, 0.75, 1.1);
  const group = new THREE.Group().add(sky.group, twin.group, edge, lapLine, sun, sun.target, fill, lamps, lamps.target);

  const c1 = new THREE.Color(),
    way = new THREE.Vector3(),
    moonWay = new THREE.Vector3();

  return {
    group,
    twin,
    fog,
    centre,
    low,
    /** The cut sides of the block, for the model on its table. */
    edge,
    heightAt: twin.heightAt,
    /** Height of the road at a fraction of the lap. */
    roadAt: (fraction: number) => roadHeight(data, fraction),
    lapUniforms: lap.uniforms,
    lapLine,
    /** Sun or moon, and the light of the sky, as `setLight` left them. */
    sun,
    fill,
    /**
     * Light the model for an hour. `open` is 0 for the model in the studio and
     * 1 for the view from the road, under the sky; `focus` is what the shadows
     * should cover then.
     */
    setLight(race: number, open: number, focus?: THREE.Vector3) {
      const height = sunHeight(race),
        dark = darkness(race);
      const tones = skyAt(race);
      const bright = smooth(-1.6, 7, height);
      const moonlit = smooth(-3, -9, height);
      if (height > -2.4) {
        towards(sunBearing(race), Math.max(height, 5), way);
        colour(hourTint(race), sun.color).lerp(c1.setRGB(1, 1, 1), 0.35 * smooth(8, 40, height));
        sun.intensity = mix(4.3, 3.1, smooth(6, 40, height)) * bright * mix(1, 1.32, open);
      } else {
        towards(moonBearing(race) + 30, 42, way);
        sun.color.setRGB(0.42, 0.55, 1);
        sun.intensity = 1.35 * moonlit;
      }
      const from = focus ?? centre,
        size = focus ? 420 : reach;
      sun.target.position.copy(from);
      sun.position.copy(from).addScaledVector(way, reach * 2);
      const view = sun.shadow.camera;
      view.left = view.bottom = -size;
      view.right = view.top = size;
      view.near = reach * 0.6;
      view.far = reach * 3.4;
      view.updateProjectionMatrix();
      sun.shadow.normalBias = focus ? 0.4 : 3;
      sun.shadow.needsUpdate = true;

      colour(mixRGB(tones.zenith, tones.horizon, 0.45), fill.color);
      fill.color.lerp(c1.setRGB(1, 1, 1), 0.5 * bright);
      fill.groundColor.copy(fill.color).multiplyScalar(0.55);
      // Between day and night there is still light in the sky.
      const twilight = (1 - bright) * (1 - dark);
      fill.intensity = (mix(0.75, 1.15, bright) + 1.3 * dark + 1.5 * twilight) * mix(1.25, 1.36, open);

      twin.setNight(2.2 * smooth(-5, 4, -height), c1.copy(fill.color).multiplyScalar(fill.intensity));

      lap.uniforms.uLit.value = mix(0.42, 0.95, dark) * mix(1, 0.6, open);
      lap.uniforms.uHalo.value = mix(0.1, 0.5, dark) * (1 - open);

      colour(tones.zenith, sky.uniforms.zenith.value);
      colour(tones.horizon, sky.uniforms.horizon.value);
      colour(tones.glow, sky.uniforms.glow.value);
      towards(sunBearing(race), height, sky.uniforms.sun.value);
      sky.uniforms.low.value = smooth(-9, -1, height) * (1 - smooth(10, 30, height));
      sky.uniforms.shown.value = open;
      towards(moonBearing(race), moonHeight(race) * 1.6 + 2, moonWay);
      sky.moon.position.copy(moonWay);
      sky.moon.material.opacity = smooth(0.05, 0.6, dark) * open;
      (sky.stars.material as THREE.PointsMaterial).opacity = dark * open;
      sky.group.visible = open > 0.01;
      twin.country.visible = open > 0.5;
      fog.color.copy(sky.uniforms.horizon.value);
      fog.near = open > 0.5 ? 220 : 1e5;
      fog.far = open > 0.5 ? 3600 : 1e6;
    },
    /** Put the headlamps on a car, or switch them off with `power` 0. */
    aimLamps(x: number, y: number, z: number, heading: number, power: number) {
      lamps.intensity = power * 900;
      if (!power) return;
      // Higher than real lamps and dipped, so that it lights the road more than the trees.
      lamps.position.set(x + Math.cos(heading) * 1.2, y + 2.6, z + Math.sin(heading) * 1.2);
      lamps.target.position.set(x + Math.cos(heading) * 40, y - 9, z + Math.sin(heading) * 40);
    },
    /** The sky keeps its distance from the eye. */
    follow(eye: THREE.Vector3) {
      sky.group.position.copy(eye);
      sky.group.scale.setScalar(9000);
    },
    dispose() {
      twin.dispose();
      group.traverse((object) => {
        const mesh = object as THREE.Mesh;
        mesh.geometry?.dispose?.();
        for (const m of [mesh.material].flat()) m?.dispose?.();
      });
      sky.moon.material.map?.dispose();
      sun.shadow.map?.dispose();
    },
  };
}
export type Diorama = ReturnType<typeof createDiorama>;
