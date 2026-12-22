import * as THREE from "three";
import type { CircuitGround, WoodKind } from "../data/circuitGround.ts";
import type { PreparedBuildings, PreparedMeshSection } from "../data/preparedBuildings.ts";
import {
  clamp,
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
import { terrainElevationAt } from "../data/trackGeo.ts";
import type { TrackGeo } from "../data/trackGeo.ts";

/**
 * The circuit as a scale model: a cut block of the real ground with its woods,
 * roads and buildings, the lap laid into it, and the light of the hour.
 *
 * One unit is one metre, x east and z south of the track's origin, y up from
 * the lowest track elevation. Ground, woods, roads and buildings are sourced;
 * single trees stand where the woods are mapped, not where each tree grows, and
 * the asphalt has one nominal width.
 */
export const ROAD_HALF = 7;
const RAD = Math.PI / 180;
const random = (seed: number) => () => {
  seed = (seed * 1664525 + 1013904223) >>> 0;
  return seed / 4294967296;
};
const colour = (c: RGB, target: THREE.Color) => target.setRGB(...toLinear(c));

function heightField(track: TrackGeo, box: CircuitGround["box"], step: number) {
  const [west, north, east, south] = box;
  const columns = Math.round((east - west) / step) + 1,
    rows = Math.round((south - north) / step) + 1;
  const dx = (east - west) / (columns - 1),
    dz = (south - north) / (rows - 1);
  const heights = new Float32Array(columns * rows);
  for (let r = 0; r < rows; r++)
    for (let c = 0; c < columns; c++) {
      const y = terrainElevationAt(track, west + c * dx, north + r * dz);
      heights[r * columns + c] = (y ?? track.elevationBase) - track.elevationBase;
    }
  // The 50 m ground grid and the 10 m road profile disagree by a metre or two.
  // Near the track the ground takes the road's height, so nothing pokes through.
  const near = new Float32Array(columns * rows).fill(Infinity),
    level = new Float32Array(columns * rows);
  const reach = 130;
  track.points.forEach(([x, z], i) => {
    const elevation = track.elevations[i];
    if (elevation === null || !Number.isFinite(elevation)) return;
    const c0 = Math.max(0, Math.floor((x - reach - west) / dx)),
      c1 = Math.min(columns - 1, Math.ceil((x + reach - west) / dx));
    const r0 = Math.max(0, Math.floor((z - reach - north) / dz)),
      r1 = Math.min(rows - 1, Math.ceil((z + reach - north) / dz));
    for (let r = r0; r <= r1; r++)
      for (let c = c0; c <= c1; c++) {
        const d = Math.hypot(west + c * dx - x, north + r * dz - z),
          k = r * columns + c;
        if (d < near[k]) {
          near[k] = d;
          level[k] = elevation - track.elevationBase;
        }
      }
  });
  for (let k = 0; k < heights.length; k++)
    if (near[k] < reach)
      heights[k] = mix(level[k] - 0.4, heights[k], smooth(34, reach, near[k]));
  const at = (x: number, z: number) => {
    const c = clamp((x - west) / dx, 0, columns - 1.001),
      r = clamp((z - north) / dz, 0, rows - 1.001);
    const ci = Math.floor(c),
      ri = Math.floor(r),
      u = c - ci,
      v = r - ri,
      k = ri * columns + ci;
    return mix(mix(heights[k], heights[k + 1], u), mix(heights[k + columns], heights[k + columns + 1], u), v);
  };
  return { columns, rows, dx, dz, heights, at };
}
type Field = ReturnType<typeof heightField>;

/** Woods, roads and contour lines, painted once on the block's top. */
function paintGround(ground: CircuitGround, field: Field, long: number) {
  const [west, north, east, south] = ground.box;
  const k = long / (south - north);
  const canvas = document.createElement("canvas");
  canvas.height = long;
  canvas.width = Math.round((east - west) * k);
  const c = canvas.getContext("2d")!;
  const next = random(7);
  c.fillStyle = "#8b9563";
  c.fillRect(0, 0, canvas.width, canvas.height);
  // A little unevenness, as on painted card. It stands for nothing.
  for (let i = 0; i < 520; i++) {
    const r = (60 + next() * 260) * k,
      x = next() * canvas.width,
      y = next() * canvas.height;
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    const tone = next() > 0.5 ? "190 178 118" : "98 118 76";
    g.addColorStop(0, `rgb(${tone} / 0.16)`);
    g.addColorStop(1, `rgb(${tone} / 0)`);
    c.fillStyle = g;
    c.fillRect(x - r, y - r, r * 2, r * 2);
  }
  c.setTransform(k, 0, 0, k, -west * k, -north * k);
  // Contours every 5 m of height, from the same ground as the block.
  for (let level = 5; level < 60; level += 5) {
    c.beginPath();
    for (let r = 0; r < field.rows - 1; r++)
      for (let q = 0; q < field.columns - 1; q++) {
        const i = r * field.columns + q;
        const corner = [field.heights[i], field.heights[i + 1], field.heights[i + field.columns + 1], field.heights[i + field.columns]];
        const x = west + q * field.dx,
          z = north + r * field.dz;
        const spots = [[x, z], [x + field.dx, z], [x + field.dx, z + field.dz], [x, z + field.dz]];
        const cut: [number, number][] = [];
        for (let e = 0; e < 4; e++) {
          const a = corner[e] - level,
            b = corner[(e + 1) % 4] - level;
          if (a < 0 === b < 0) continue;
          const t = a / (a - b),
            f = (e + 1) % 4;
          cut.push([mix(spots[e][0], spots[f][0], t), mix(spots[e][1], spots[f][1], t)]);
        }
        if (cut.length >= 2) {
          c.moveTo(...cut[0]);
          c.lineTo(...cut[1]);
        }
      }
    c.lineWidth = level % 10 ? 2.2 : 3.6;
    c.strokeStyle = "rgb(74 78 48 / 0.34)";
    c.stroke();
  }
  const tones: Record<WoodKind, string> = {
    pine: "#4c5c40",
    broad: "#5c6d45",
    mixed: "#546542",
    heath: "#8f9566",
    hedge: "#62734a",
  };
  for (const { kind, rings } of ground.woods) {
    trace(c, rings);
    c.fillStyle = tones[kind];
    c.fill("evenodd");
  }
  c.lineCap = c.lineJoin = "round";
  for (const [extra, style] of [[5, "rgb(82 80 58 / 0.42)"], [1.5, "#ece5d4"]] as const)
    for (const { width, line } of ground.roads) {
      c.beginPath();
      line.forEach(([x, z], i) => (i ? c.lineTo(x, z) : c.moveTo(x, z)));
      c.lineWidth = width + extra;
      c.strokeStyle = style;
      c.stroke();
    }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.flipY = false;
  texture.anisotropy = 8;
  return texture;
}
function trace(c: CanvasRenderingContext2D, rings: [number, number][][]) {
  c.beginPath();
  for (const ring of rings) {
    ring.forEach(([x, z], i) => (i ? c.lineTo(x, z) : c.moveTo(x, z)));
    c.closePath();
  }
}

/** Where trees stand: inside the mapped woods and hedges, clear of any road. */
function plantTrees(ground: CircuitGround, track: TrackGeo, spacing: number) {
  const [west, north, east, south] = ground.box;
  const cell = 4;
  const canvas = document.createElement("canvas");
  canvas.width = Math.ceil((east - west) / cell);
  canvas.height = Math.ceil((south - north) / cell);
  const c = canvas.getContext("2d", { willReadFrequently: true })!;
  c.setTransform(1 / cell, 0, 0, 1 / cell, -west / cell, -north / cell);
  const code: Record<WoodKind, string> = {
    pine: "#ff0000",
    broad: "#00ff00",
    mixed: "#ffff00",
    heath: "#000000",
    hedge: "#0000ff",
  };
  for (const { kind, rings } of ground.woods) {
    trace(c, rings);
    c.fillStyle = code[kind];
    c.fill("evenodd");
  }
  c.strokeStyle = "#000";
  c.lineJoin = "round";
  for (const { width, line } of ground.roads) {
    c.beginPath();
    line.forEach(([x, z], i) => (i ? c.lineTo(x, z) : c.moveTo(x, z)));
    c.lineWidth = width + 9;
    c.stroke();
  }
  c.beginPath();
  track.points.forEach(([x, z], i) => (i ? c.lineTo(x, z) : c.moveTo(x, z)));
  c.closePath();
  c.lineWidth = 46;
  c.stroke();
  const mask = c.getImageData(0, 0, canvas.width, canvas.height).data;
  const pine: number[] = [],
    broad: number[] = [];
  const next = random(41);
  const sow = (gap: number, want: (r: number, g: number, b: number) => number) => {
    for (let z = north + gap / 2; z < south - 12; z += gap)
      for (let x = west + gap / 2; x < east - 12; x += gap) {
        const px = x + (next() - 0.5) * gap * 0.9,
          pz = z + (next() - 0.5) * gap * 0.9;
        if (px < west + 9 || pz < north + 9) continue;
        const i = (Math.floor((pz - north) / cell) * canvas.width + Math.floor((px - west) / cell)) * 4;
        const kind = want(mask[i], mask[i + 1], mask[i + 2]);
        if (kind) (kind === 1 ? pine : broad).push(px, pz);
      }
  };
  sow(spacing, (r, g) => (r > 200 && g < 60 ? 1 : g > 200 && r < 60 ? 2 : r > 200 && g > 200 ? (next() > 0.5 ? 1 : 2) : 0));
  sow(spacing * 0.6, (r, g, b) => (b > 150 && r < 80 && g < 80 && next() > 0.45 ? 2 : 0));
  return { pine, broad };
}

function treeMesh(spots: number[], field: Field, pine: boolean) {
  const shape: THREE.BufferGeometry = pine
    ? new THREE.ConeGeometry(0.62, 2, 6, 1, true).translate(0, 1, 0).toNonIndexed()
    : new THREE.IcosahedronGeometry(1, 0).scale(0.92, 0.86, 0.92).translate(0, 0.8, 0);
  shape.computeVertexNormals();
  const mesh = new THREE.InstancedMesh(
    shape,
    new THREE.MeshLambertMaterial({ side: pine ? THREE.DoubleSide : THREE.FrontSide }),
    spots.length / 2,
  );
  const next = random(pine ? 3 : 9);
  const place = new THREE.Matrix4(),
    turn = new THREE.Quaternion(),
    up = new THREE.Vector3(0, 1, 0),
    at = new THREE.Vector3(),
    size = new THREE.Vector3(),
    tone = new THREE.Color();
  for (let i = 0; i < spots.length / 2; i++) {
    const x = spots[i * 2],
      z = spots[i * 2 + 1];
    const s = 0.75 + next() * 0.6;
    at.set(x, field.at(x, z) - 0.5, z);
    size.set(8.6 * s, 7.6 * s * (0.85 + next() * 0.35), 8.6 * s);
    mesh.setMatrixAt(i, place.compose(at, turn.setFromAxisAngle(up, next() * 6.28), size));
    tone.setHSL(
      pine ? 0.31 + next() * 0.05 : 0.235 + next() * 0.06,
      pine ? 0.2 + next() * 0.08 : 0.3 + next() * 0.12,
      pine ? 0.2 + next() * 0.07 : 0.29 + next() * 0.1,
    );
    mesh.setColorAt(i, tone);
  }
  mesh.castShadow = mesh.receiveShadow = true;
  mesh.frustumCulled = false;
  return mesh;
}

function block(field: Field, ground: CircuitGround, top: THREE.Texture) {
  const [west, north] = ground.box;
  const { columns, rows, dx, dz, heights } = field;
  const position = new Float32Array(columns * rows * 3),
    uv = new Float32Array(columns * rows * 2);
  const index: number[] = [];
  for (let r = 0; r < rows; r++)
    for (let c = 0; c < columns; c++) {
      const i = r * columns + c;
      position.set([west + c * dx, heights[i], north + r * dz], i * 3);
      uv.set([c / (columns - 1), r / (rows - 1)], i * 2);
      if (r < rows - 1 && c < columns - 1)
        index.push(i, i + columns, i + 1, i + 1, i + columns, i + columns + 1);
    }
  const surface = new THREE.BufferGeometry();
  surface.setAttribute("position", new THREE.BufferAttribute(position, 3));
  surface.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  surface.setIndex(index);
  surface.computeVertexNormals();
  const soil = new THREE.MeshStandardMaterial({ map: top, roughness: 1 });
  // Fine grain, so the painted top still reads as ground from the road.
  soil.onBeforeCompile = (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec2 vGround;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvGround = position.xz;");
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        `#include <common>
        varying vec2 vGround;
        float speck(vec2 p) { return fract(sin(dot(floor(p), vec2(127.1, 311.7))) * 43758.5453); }
        float grain(vec2 p) {
          vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
          return mix(mix(speck(i), speck(i + vec2(1, 0)), f.x), mix(speck(i + vec2(0, 1)), speck(i + vec2(1, 1)), f.x), f.y);
        }`,
      )
      .replace(
        "#include <map_fragment>",
        `#include <map_fragment>
        float far = clamp(length(fwidth(vGround)) * 0.8, 0.0, 1.0);
        diffuseColor.rgb *= 0.82 + 0.16 * grain(vGround / 31.0) + 0.12 * grain(vGround / 7.0)
          + (1.0 - far) * (0.22 * grain(vGround / 0.9) + 0.16 * grain(vGround / 0.22) - 0.19);`,
      );
  };
  const land = new THREE.Mesh(surface, soil);
  land.receiveShadow = true;

  // The cut sides, with a few beds of earth across them.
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
  return { land, edge, low };
}

/** The lap: asphalt of one width close up, a broad coloured line from afar. */
function ribbon(track: TrackGeo, speeds: (fraction: number) => RGB) {
  const n = track.points.length;
  const position: number[] = [],
    out: number[] = [],
    side: number[] = [],
    part: number[] = [],
    speed: number[] = [],
    index: number[] = [];
  const tint = new THREE.Color();
  let last = 0;
  for (let i = 0; i <= n; i++) {
    const [x, z] = track.points[i % n];
    const [ax, az] = track.points[(i - 1 + n) % n],
      [bx, bz] = track.points[(i + 1) % n];
    const long = Math.hypot(bx - ax, bz - az) || 1;
    const elevation = track.elevations[i % n];
    const y = elevation === null ? last : elevation - track.elevationBase;
    last = y;
    const fraction = track.cum[i % n] / track.length;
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
        void main() {
          vec3 d = normalize(way);
          vec3 c = mix(horizon, zenith, pow(clamp(d.y * 1.9, 0.0, 1.0), 0.72));
          float near = max(0.0, dot(d, sun));
          c += glow * low * (pow(near, 18.0) * 0.55 + pow(near, 180.0) * 0.8);
          c += vec3(1.0, 0.92, 0.75) * smoothstep(0.99972, 0.99985, near) * step(-0.02, sun.y) * 6.0;
          gl_FragColor = vec4(c, shown);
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
  ground: CircuitGround,
  speeds: (fraction: number) => RGB,
  light: boolean,
) {
  const field = heightField(track, ground.box, light ? 26 : 16);
  const top = paintGround(ground, field, light ? 2048 : 4096);
  const trees = plantTrees(ground, track, light ? 27 : 18);
  const [west, north, east, south] = ground.box;
  const centre = new THREE.Vector3((west + east) / 2, 0, (north + south) / 2);
  const reach = Math.hypot(east - west, south - north) / 2;

  /** Everything the exaggerated height applies to. */
  const relief = new THREE.Group();
  const { land, edge, low } = block(field, ground, top);
  const lap = ribbon(track, speeds);
  relief.add(land, edge, treeMesh(trees.pine, field, true), treeMesh(trees.broad, field, false), lap.lap, lap.glow);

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
  const group = new THREE.Group().add(sky.group, relief, sun, sun.target, fill, lamps, lamps.target);
  const windows = { value: 0 };

  const c1 = new THREE.Color(),
    way = new THREE.Vector3(),
    moonWay = new THREE.Vector3();

  return {
    group,
    relief,
    fog,
    centre,
    low,
    heightAt: field.at,
    lapUniforms: lap.uniforms,
    /** Buildings follow later: they are a separate download. */
    addBuildings(data: PreparedBuildings) {
      const geometry = (section: PreparedMeshSection) =>
        new THREE.BufferGeometry()
          .setAttribute("position", new THREE.BufferAttribute(section.positions, 3))
          .setAttribute("normal", new THREE.BufferAttribute(section.normals, 3))
          .setIndex(new THREE.BufferAttribute(section.indices, 1));
      const material = new THREE.MeshStandardMaterial({ color: "#ded7c8", roughness: 0.9, side: THREE.DoubleSide });
      // After dark a scatter of lit windows on the walls. Decoration.
      material.onBeforeCompile = (shader) => {
        shader.uniforms.uWindows = windows;
        shader.vertexShader = shader.vertexShader
          .replace("#include <common>", "#include <common>\nvarying vec3 vSpot; varying float vWall;")
          .replace("#include <begin_vertex>", "#include <begin_vertex>\nvSpot = position * 10.0; vWall = 1.0 - abs(normal.y);");
        shader.fragmentShader = shader.fragmentShader
          .replace("#include <common>", "#include <common>\nuniform float uWindows; varying vec3 vSpot; varying float vWall;")
          .replace(
            "#include <emissivemap_fragment>",
            `#include <emissivemap_fragment>
            vec3 room = floor(vec3((vSpot.x + vSpot.z) / 4.5, vSpot.y / 3.2, (vSpot.x - vSpot.z) / 40.0));
            float lit = step(0.7, fract(sin(dot(room, vec3(12.9898, 78.233, 37.719))) * 43758.5453));
            vec2 pane = abs(fract(vec2((vSpot.x + vSpot.z) / 4.5, vSpot.y / 3.2)) - 0.5);
            float glass = step(pane.x, 0.27) * step(pane.y, 0.24);
            totalEmissiveRadiance += vec3(1.0, 0.62, 0.26) * uWindows * smoothstep(0.7, 0.95, vWall) * (0.03 + lit * glass);`,
          );
      };
      for (const section of [data.solid, data.footprint]) {
        if (!section.indices.length) continue;
        const mesh = new THREE.Mesh(geometry(section), material);
        mesh.scale.setScalar(1 / data.manifest.sceneScale);
        mesh.castShadow = section === data.solid;
        mesh.receiveShadow = true;
        relief.add(mesh);
      }
      sun.shadow.needsUpdate = true;
    },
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
        sun.intensity = mix(4.3, 3.1, smooth(6, 40, height)) * bright;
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
      fill.color.lerp(c1.setRGB(1, 1, 1), 0.25 * bright);
      fill.groundColor.copy(fill.color).multiplyScalar(0.4);
      fill.intensity = mix(0.75, 1.15, bright) + 1.3 * dark;

      lap.uniforms.uLit.value = mix(0.42, 0.95, dark) * mix(1, 0.6, open);
      lap.uniforms.uHalo.value = mix(0.1, 0.5, dark) * (1 - open);
      windows.value = 2.4 * smooth(-5, 4, -height);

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
      fog.color.copy(sky.uniforms.horizon.value);
      fog.near = open > 0.5 ? 160 : 1e5;
      fog.far = open > 0.5 ? 2400 : 1e6;
    },
    /** Put the headlamps on a car, or switch them off with `power` 0. */
    aimLamps(x: number, y: number, z: number, heading: number, power: number) {
      lamps.intensity = power * 900;
      if (!power) return;
      lamps.position.set(x + Math.cos(heading) * 1.2, y + 1.1, z + Math.sin(heading) * 1.2);
      lamps.target.position.set(x + Math.cos(heading) * 40, y - 0.6, z + Math.sin(heading) * 40);
    },
    /** The sky keeps its distance from the eye. */
    follow(eye: THREE.Vector3) {
      sky.group.position.copy(eye);
      sky.group.scale.setScalar(9000);
    },
    dispose() {
      group.traverse((object) => {
        const mesh = object as THREE.Mesh;
        mesh.geometry?.dispose?.();
        for (const m of [mesh.material].flat()) m?.dispose?.();
        if (object instanceof THREE.InstancedMesh) object.dispose();
      });
      top.dispose();
      sky.moon.material.map?.dispose();
      sun.shadow.map?.dispose();
    },
  };
}
export type Diorama = ReturnType<typeof createDiorama>;
