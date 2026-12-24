import * as THREE from "three";
import { finishFor, modelUrl } from "../data/carModels.ts";
import type { Car, ClassName } from "../data/cars.ts";
import type { Entry } from "../data/entries.ts";
import { loadCarMesh, marksOf, partOf } from "./carGlb.ts";
import type { CarMesh } from "./carGlb.ts";
import { Body } from "./body.ts";
import { paintModel, toTexture } from "./livery.ts";
import { looks, occludedShell, patternFor, surfaceOf } from "./modelMaterials.ts";
import { shapes } from "./shapes.ts";
import { sidewallTexture } from "./sidewall.ts";

/**
 * Close to one car: from the driver's seat, or from a camera towed behind it.
 *
 * In the seat the car's cabin and bodywork are drawn over the circuit in a
 * second pass, with a depth range that begins a few centimetres from the eye.
 * The steering wheel turns with the road, its display and lamps are live, and
 * the mirror shows what a camera on the tail sees. From behind, the same car
 * stands in the circuit itself, under its light and in the shade of its trees.
 */
export type Place = "behind" | "cockpit";
export type SeatState = {
  from: Place;
  /** Where the car stands, metres from the track origin, and how it lies. */
  x: number;
  y: number;
  z: number;
  heading: number;
  pitch: number;
  /** Bend of its path, 1/m, to the right. */
  bend: number;
  kmh: number;
  brake: number;
  /** Seconds into the lap, and the lap's length in seconds. */
  elapsed: number;
  lap: number;
  /** How far panels over the picture push its middle left and up, as parts of its size. */
  aside: [number, number];
};

/** Metres a second at which each gear runs out: the same as in the film's sound. */
const GEARS: Record<ClassName, number[]> = {
  Hypercar: [29, 36, 44, 53, 63, 75, 91],
  LMP2: [31, 39, 48, 59, 71, 87],
  LMGT3: [29, 37, 45, 55, 67, 82],
};
/** Turns of the steering wheel for one of the front wheels, and the wheelbase in metres. */
const RATIO = 11,
  BASE = 3.1;
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
const time = (s: number) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, "0")}`;

/** White on black with the gear in the middle, as on the wheels of these cars. */
function drawDisplay(c: CanvasRenderingContext2D, w: number, h: number, seat: SeatState, gear: number, accent: string, gt: boolean) {
  const say = (text: string, x: number, y: number, size: number, colour = "#f3f6f7", align: CanvasTextAlign = "center") => {
    c.font = `700 ${size}px 'Barlow Condensed', 'Arial Narrow', Arial, sans-serif`;
    c.fillStyle = colour;
    c.textAlign = align;
    c.fillText(text, x, y);
  };
  c.fillStyle = "#020304";
  c.fillRect(0, 0, w, h);
  c.fillStyle = "#10171a";
  c.fillRect(0, 0, w, h * 0.13);
  c.fillStyle = accent;
  c.fillRect(0, 0, w * 0.17, h * 0.13);
  say(gt ? "GT3" : "RACE", w * 0.085, h * 0.107, h * 0.105);
  say(time(seat.elapsed), w * 0.5, h * 0.108, h * 0.115);
  say(`${Math.round((seat.elapsed / seat.lap) * 100)}%`, w * 0.985, h * 0.108, h * 0.115, "#c9d2d6", "right");
  c.fillStyle = "#4d585d";
  for (const x of [0.32, 0.68]) c.fillRect(w * x - 1, h * 0.13, 2, h * 0.7);
  for (const y of [0.48]) {
    c.fillRect(0, h * y - 1, w * 0.32, 2);
    c.fillRect(w * 0.68, h * y - 1, w * 0.32, 2);
  }
  const cell = (x: number, y: number, name: string, value: string, tone?: string) => {
    say(name, w * (x + 0.02), h * (y + 0.09), h * 0.07, "#8d999c", "left");
    say(value, w * (x + 0.3), h * (y + 0.3), h * 0.235, tone, "right");
  };
  cell(0, 0.14, "KM/H", String(Math.round(seat.kmh)));
  cell(0, 0.49, "LAP", time(seat.lap).replace(/\.\d$/, ""));
  cell(0.68, 0.14, "BRAKE", `${Math.round(seat.brake * 100)}`, seat.brake > 0.1 ? "#ff7a62" : undefined);
  cell(0.68, 0.49, "BIAS", gt ? "53.0" : "50.5");
  say(String(gear), w * 0.5, h * 0.76, h * 0.74);
  (gt ? ["TC", "ABS", "MAP", "DIFF"] : ["TC", "MGU", "MAP", "DIFF"]).forEach((name, i) => {
    const x = (i * w) / 4 + 2;
    c.fillStyle = "#0c1214";
    c.fillRect(x, h * 0.85, w / 4 - 4, h * 0.14);
    c.fillStyle = ["#1759b8", "#b3202a", "#b87a10", "#1c7a42"][i];
    c.fillRect(x, h * 0.85, w * 0.1, h * 0.14);
    say(name, x + w * 0.05, h * 0.945, h * 0.07);
    say(["6", "3", "5", "2"][i], x + w * 0.17, h * 0.967, h * 0.13);
  });
}

/** Splits a mesh of screens at a place in their shared picture, and gives one side that picture to itself. */
function screens(geometry: THREE.BufferGeometry | undefined, split: number, right: boolean, mirrored: boolean) {
  if (!geometry) return null;
  const uv = geometry.getAttribute("uv"),
    index = geometry.getIndex()!;
  const kept: number[] = [];
  for (let i = 0; i < index.count; i += 3) {
    const tri = [index.getX(i), index.getX(i + 1), index.getX(i + 2)];
    const middle = tri.reduce((sum, v) => sum + uv.getX(v), 0) / 3;
    if (middle > split === right) kept.push(...tri);
  }
  if (!kept.length) return null;
  const out = geometry.clone();
  out.setIndex(kept);
  const place = new Float32Array(uv.count * 2);
  for (let i = 0; i < uv.count; i++) {
    const u = right ? (uv.getX(i) - split) / (1 - split) : uv.getX(i) / split;
    place[i * 2] = mirrored ? 1 - u : u;
    place[i * 2 + 1] = uv.getY(i);
  }
  out.setAttribute("uv", new THREE.BufferAttribute(place, 2));
  return out;
}

/** Which triangles of a mesh hang together, as lists of their corners. */
function pieces(geometry: THREE.BufferGeometry) {
  const at = geometry.getAttribute("position"),
    index = geometry.getIndex()!;
  const known = new Map<string, number>(),
    over = Array.from({ length: at.count }, (_, i) => i);
  const root = (i: number): number => (over[i] === i ? i : (over[i] = root(over[i])));
  for (let i = 0; i < at.count; i++) {
    const key = [at.getX(i), at.getY(i), at.getZ(i)].map((v) => Math.round(v * 2000)).join();
    const same = known.get(key);
    if (same === undefined) known.set(key, i);
    else over[i] = same;
  }
  for (let i = 0; i < index.count; i += 3) for (const j of [1, 2]) over[root(index.getX(i + j))] = root(index.getX(i));
  const found = new Map<number, number[]>();
  for (let i = 0; i < index.count; i++) {
    const v = index.getX(i),
      set = root(v);
    if (!found.has(set)) found.set(set, []);
    found.get(set)!.push(v);
  }
  return [...found.values()];
}

/**
 * The black borders of the windows as a driver sees them: without the foot of a
 * prototype's windscreen, which lies on the bodywork below the line of sight,
 * and with a band along every edge that closes the slit to the roof.
 */
function borders(geometry: THREE.BufferGeometry, eye: THREE.Vector3) {
  const at = geometry.getAttribute("position");
  const place: number[] = [];
  const point = (i: number) => new THREE.Vector3().fromBufferAttribute(at, i);
  const all = pieces(geometry).map((corners) => ({
    corners,
    ahead: corners.some((v) => at.getX(v) > eye.x + 0.6),
    low: corners.every((v) => at.getY(v) < eye.y + 0.06),
    aside: corners.every((v) => Math.abs(at.getZ(v)) > 0.1),
  }));
  // The LMP2's screen is bare along the roof: strips up its sides alone would end in the air.
  const whole = all.some((p) => !p.low && !p.aside);
  for (const { corners, ahead, low, aside } of all) {
    if (ahead && (low || (aside && !whole))) continue;
    // Where the foot was joined to the strips up the sides, they end level.
    const floor = ahead && aside ? eye.y + 0.03 : -1;
    const put = (...points: THREE.Vector3[]) => {
      const poly = points.flatMap((p, i) => {
        const q = points[(i + 1) % points.length];
        const out = p.y >= floor ? [p] : [];
        if (p.y >= floor !== q.y >= floor) out.push(p.clone().lerp(q, (floor - p.y) / (q.y - p.y)));
        return out;
      });
      for (let i = 2; i < poly.length; i++) for (const p of [poly[0], poly[i - 1], poly[i]]) place.push(p.x, p.y, p.z);
    };
    const edges = new Map<string, [number, number] | null>();
    for (let i = 0; i < corners.length; i += 3) {
      const tri = corners.slice(i, i + 3);
      put(point(tri[0]), point(tri[1]), point(tri[2]));
      tri.forEach((v, k) => {
        const w = tri[(k + 1) % 3];
        const [p, q] = [v, w].map((n) => [at.getX(n), at.getY(n), at.getZ(n)].map((x) => Math.round(x * 2000)).join());
        const key = p < q ? `${p}/${q}` : `${q}/${p}`;
        edges.set(key, edges.has(key) ? null : [v, w]);
      });
    }
    for (const edge of edges.values()) {
      if (!edge) continue;
      const [a, b] = edge.map(point);
      const along = b.clone().sub(a).normalize();
      const across = along.clone().cross(a.clone().sub(eye)).normalize().multiplyScalar(0.009);
      a.addScaledVector(along, -0.004);
      b.addScaledVector(along, 0.004);
      const [p, q, r, s] = [a.clone().add(across), b.clone().add(across), b.clone().sub(across), a.clone().sub(across)];
      put(p, q, r);
      put(p, r, s);
    }
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute("position", new THREE.Float32BufferAttribute(place, 3));
  return out;
}

/** A soft dark patch in the outline of a car. */
function blot() {
  const el = document.createElement("canvas");
  el.width = 256;
  el.height = 128;
  const c = el.getContext("2d")!;
  c.filter = "blur(11px)";
  c.fillStyle = "rgba(0, 0, 0, 0.92)";
  c.beginPath();
  c.roundRect(34, 27, 188, 74, 20);
  c.fill();
  return new THREE.CanvasTexture(el);
}

export function createOnboard(car: Car, entry: Entry, light: boolean, lap: [number, number][], onReady: () => void) {
  const gt = car.category === "LMGT3";
  const body = new Body(shapes[car.id].body, "light");
  const scene = new THREE.Scene();
  const root = new THREE.Group();
  scene.add(root);
  const outside = new THREE.Group(),
    inside = new THREE.Group(),
    wheel = new THREE.Group();
  root.add(outside, inside);
  const sun = new THREE.DirectionalLight(0xffffff, 1),
    fill = new THREE.HemisphereLight(0xffffff, 0x404040, 1),
    glow = new THREE.PointLight(0xbfd4ff, 0, 1.4, 1.6);
  scene.add(sun, sun.target, fill);
  if (!light) {
    // The sun comes in past the roof and the pillars, and moves over the cabin in a corner.
    sun.castShadow = true;
    sun.shadow.mapSize.setScalar(2048);
    sun.shadow.bias = -0.0006;
    sun.shadow.normalBias = 0.006;
    Object.assign(sun.shadow.camera, { left: -1.7, right: 1.7, top: 1.7, bottom: -1.7, near: 1, far: 12 });
  }
  root.add(glow);
  const camera = new THREE.PerspectiveCamera(56, 1, 0.03, 30);
  const back = new THREE.PerspectiveCamera(16, 4, 0.4, light ? 600 : 14000);
  // A phone gets a smaller picture, and a new one less often.
  const mirror = new THREE.WebGLRenderTarget(light ? 384 : 768, light ? 96 : 192, { samples: light ? 0 : 2 });
  const pause = light ? 10 : 2;

  const face = document.createElement("canvas");
  face.width = 512;
  face.height = gt ? 288 : 320;
  const ink = face.getContext("2d")!;
  const picture = toTexture(face);

  // The shadow on the road: the car's outline as the sun sees it, laid back on
  // the ground along the light.
  const outline = new THREE.Scene();
  const black = new THREE.MeshBasicMaterial({ color: 0x000000, side: THREE.DoubleSide });
  const fromSun = new THREE.OrthographicCamera(-3, 3, 3, -3, 1, 20);
  const cast = new THREE.WebGLRenderTarget(light ? 256 : 512, light ? 256 : 512, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  const patch = new THREE.PlaneGeometry(22, 22, 1, 1).rotateX(-Math.PI / 2);
  const shade = new THREE.Mesh(
    patch,
    // Pulled towards the eye, so that no bump or kerb hides it.
    new THREE.MeshBasicMaterial({ map: cast.texture, color: 0x000000, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -16000 }),
  );
  shade.position.y = 0.02;
  shade.renderOrder = 1;
  const sunSeen = new THREE.Vector3();

  // The lap, fitted into the little screen; the cars go on top as they move.
  const board = document.createElement("canvas");
  board.width = 280;
  board.height = 160;
  const pen = board.getContext("2d")!;
  const chart = toTexture(board);
  const xs = lap.map((p) => p[0]),
    zs = lap.map((p) => p[1]);
  const [west, north] = [Math.min(...xs), Math.min(...zs)];
  const long = Math.max(...xs) - west,
    deep = Math.max(...zs) - north;
  // Turned on its side when the lap is taller than it is wide.
  const turned = deep > long;
  const zoom = Math.min((board.width - 36) / (turned ? deep : long), (board.height - 36) / (turned ? long : deep));
  const spotOn = (x: number, z: number): [number, number] => {
    const [u, v] = turned ? [z - north - deep / 2, -(x - west - long / 2)] : [x - west - long / 2, z - north - deep / 2];
    return [board.width / 2 + u * zoom, board.height / 2 + v * zoom];
  };
  function drawChart(cars: { x: number; z: number }[], who: number) {
    pen.fillStyle = "#141104";
    pen.fillRect(0, 0, board.width, board.height);
    pen.strokeStyle = "#c9a02c";
    pen.lineWidth = 5;
    pen.lineJoin = "round";
    pen.beginPath();
    lap.forEach(([x, z], i) => (i ? pen.lineTo(...spotOn(x, z)) : pen.moveTo(...spotOn(x, z))));
    pen.closePath();
    pen.stroke();
    cars.forEach((it, i) => {
      pen.beginPath();
      pen.arc(...spotOn(it.x, it.z), i === who ? 9 : 6, 0, Math.PI * 2);
      pen.fillStyle = i === who ? "#ffffff" : "#e8562f";
      pen.fill();
    });
    chart.needsUpdate = true;
  }

  const owned: { dispose(): void }[] = [picture, chart, black, cast, patch, shade.material];
  const keep = <T extends { dispose(): void }>(item: T) => (owned.push(item), item);
  const corners: THREE.Group[] = [],
    tyres: THREE.Group[] = [];
  // What differs between the two places: panes, borders and the lamps on the tail.
  const panes: { material: THREE.MeshPhysicalMaterial; clear: number }[] = [],
    tail: THREE.MeshPhysicalMaterial[] = [],
    solid: THREE.Mesh[] = [],
    mirrored: { material: THREE.MeshPhysicalMaterial; share: number }[] = [];
  const rims: Record<Place, THREE.Object3D[]> = { behind: [], cockpit: [] };
  const lamps: { material: THREE.MeshPhysicalMaterial; from: number }[] = [];
  const tints = finishFor(car.id);

  function paint(name: string, map?: THREE.Texture) {
    const look = looks[name] ?? { color: "#8a8f95", rough: 0.5 };
    const pattern = patternFor(look);
    const material = keep(
      new THREE.MeshPhysicalMaterial({
        ...surfaceOf(look),
        color: tints[name] ?? look.color,
        map: map ?? pattern.map ?? null,
        bumpMap: pattern.bump ?? null,
        bumpScale: look.bump ?? 1,
        metalness: look.metal ?? 0,
        roughness: look.rough ?? 0.5,
        specularIntensity: look.spec ?? 1,
        clearcoat: look.coat ?? 0,
        clearcoatRoughness: look.coatRough ?? 0.08,
        envMapIntensity: look.env ?? 1,
        side: THREE.DoubleSide,
      }),
    );
    if (look.emissive) {
      material.emissive.set(look.emissive);
      material.emissiveIntensity = look.glow?.[0] ?? 0;
    }
    if (look.opacity !== undefined) {
      material.transparent = true;
      material.depthWrite = false;
      material.opacity = look.opacity;
      if (name === "glass") panes.push({ material, clear: look.opacity });
    }
    if (name === "lamp_rear") tail.push(material);
    mirrored.push({ material, share: look.env ?? 1 });
    return material;
  }
  const lit = (map: THREE.Texture | null, strength: number) =>
    keep(new THREE.MeshBasicMaterial({ map, color: new THREE.Color(strength, strength, strength), side: THREE.DoubleSide, toneMapped: false }));

  function add(to: THREE.Object3D, mesh: CarMesh, part: string, skip: string[] = [], offset?: THREE.Vector3) {
    for (const { material, geometry } of partOf(mesh, part)) {
      if (skip.includes(material)) continue;
      const it = new THREE.Mesh(geometry, paint(material));
      if (offset) it.position.copy(offset);
      if (material === "glass") it.renderOrder = 2;
      else solid.push(it);
      const from = { led_green: 0.8, led_red: 0.88, led_blue: 0.96 }[material];
      if (from && (gt || part.endsWith("wheel"))) lamps.push({ material: it.material as THREE.MeshPhysicalMaterial, from });
      to.add(it);
    }
  }

  const hub = new THREE.Vector3(),
    axis = new THREE.Vector3(1, -0.3, 0).normalize(),
    eye = new THREE.Vector3();
  let ready = false,
    left = false;
  void Promise.all([loadCarMesh(modelUrl(car.id, "cabin")), loadCarMesh(modelUrl(car.id))]).then(([cabin, skin]) => {
    if (left || !cabin || !skin) return;
    const steering = marksOf(cabin)?.steering;
    if (steering) {
      hub.fromArray(steering.hub);
      axis.fromArray(steering.axis).sub(hub).normalize();
    }
    // A driver looks over the wheel's upper edge, half a metre behind it.
    eye.set(hub.x - (gt ? 0.64 : 0.58), hub.y + (gt ? 0.315 : 0.215), hub.z);
    const split = gt ? 0.5 : 512 / 1792;
    add(inside, cabin, "chassis");
    add(inside, cabin, "cockpit", ["screen", "repeater", "belt"]);
    wheel.position.copy(hub);
    inside.add(wheel);
    const from = hub.clone().negate();
    add(wheel, cabin, "cockpit.wheel", ["screen"], from);
    const screen = lit(picture, 0.85);
    const pieces: [THREE.Object3D, THREE.BufferGeometry | null, THREE.Material, THREE.Vector3?][] = [
      [wheel, screens(cabin["cockpit.wheel/screen"], split, false, false), screen, from],
      [inside, screens(cabin["cockpit/screen"], split, false, false), screen],
      [inside, screens(cabin["cockpit/screen"], split, true, true), lit(mirror.texture, 1)],
    ];
    for (const [to, geometry, material, offset] of pieces) {
      if (!geometry) continue;
      const it = new THREE.Mesh(keep(geometry), material);
      if (offset) it.position.copy(offset);
      to.add(it);
    }

    // The small screen beside the mirror follows the race on a map.
    const second = cabin["cockpit/repeater"];
    if (second) inside.add(new THREE.Mesh(second, lit(chart, 0.8)));

    // Bonnet, wings and lamps as one sees them through the screen, and the tail for the mirror.
    const art = paintModel(car, entry, "livery", body.spec.length, light ? 1024 : 2048);
    const livery = keep(toTexture(art.map));
    const shell = keep(
      new THREE.MeshPhysicalMaterial({ ...occludedShell, map: livery, roughness: 0.34, metalness: 0.12, specularIntensity: 0.25, clearcoat: 1, clearcoatRoughness: 0.04, side: THREE.DoubleSide }),
    );
    mirrored.push({ material: shell, share: 0.6 });
    for (const [name, geometry] of Object.entries(skin)) if (name.endsWith("/shell")) {
      const panel = new THREE.Mesh(geometry, shell);
      solid.push(panel);
      outside.add(panel);
    }
    for (const part of ["body", "wing", "lights"]) add(outside, skin, part, ["shell", "frit"]);
    const frit = skin["body/frit"];
    if (frit) {
      rims.cockpit.push(new THREE.Mesh(keep(borders(frit, eye)), keep(new THREE.MeshBasicMaterial({ color: 0x030304, side: THREE.DoubleSide }))));
      rims.behind.push(new THREE.Mesh(frit, paint("frit")));
      outside.add(...rims.cockpit, ...rims.behind);
    }
    const letters = keep(sidewallTexture(car.tyres.toUpperCase()));
    for (const [x, side] of [[body.frontX, 1], [body.frontX, -1], [body.rearX, 1], [body.rearX, -1]]) {
      const corner = new THREE.Group();
      corner.position.set(x, body.spec.wheelR, side * body.wheelZ);
      const turned = new THREE.Group();
      turned.rotation.y = side > 0 ? 0 : Math.PI;
      for (const { material, geometry } of partOf(skin, "wheel")) turned.add(new THREE.Mesh(geometry, paint(material, material === "sidewall" ? letters : undefined)));
      const spun = new THREE.Group();
      spun.add(turned);
      const brakes = new THREE.Group();
      brakes.scale.z = side;
      add(brakes, skin, "brakes");
      corner.add(spun, brakes);
      tyres.push(spun);
      if (x === body.frontX) corners.push(corner);
      outside.add(corner);
    }
    glow.position.set(hub.x - 0.12, hub.y + 0.1, hub.z);
    // The road is darkest right under a car, whatever the light.
    const under = new THREE.Mesh(
      keep(new THREE.PlaneGeometry(body.spec.length + 1.3, body.spec.width + 1.3).rotateX(-Math.PI / 2)),
      keep(new THREE.MeshBasicMaterial({ map: keep(blot()), color: 0x000000, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 })),
    );
    under.position.y = 0.012;
    under.renderOrder = 1;
    rims.behind.push(under, shade);
    root.add(under, shade);
    outside.updateMatrixWorld(true);
    outside.traverse((it) => {
      const mesh = it as THREE.Mesh;
      if (!mesh.isMesh || rims.behind.includes(mesh) || rims.cockpit.includes(mesh)) return;
      const flat = new THREE.Mesh(mesh.geometry, black);
      flat.matrixAutoUpdate = false;
      flat.matrix.copy(mesh.matrixWorld);
      outline.add(flat);
    });
    ready = true;
    onReady();
  });

  // What the bodywork and the gauges mirror: the sky of the hour over dark ground.
  const dome = new THREE.Mesh(
    keep(new THREE.SphereGeometry(10, 24, 16)),
    keep(
      new THREE.ShaderMaterial({
        side: THREE.BackSide,
        uniforms: { up: { value: new THREE.Color() }, down: { value: new THREE.Color() } },
        vertexShader: "varying float h; void main() { h = normalize(position).y; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
        fragmentShader: "varying float h; uniform vec3 up, down; void main() { gl_FragColor = vec4(mix(down, up, smoothstep(-0.05, 0.12, h)), 1.0); }",
      }),
    ),
  );
  const surround = new THREE.Scene().add(dome);
  let env: THREE.WebGLRenderTarget | null = null,
    hour = "";

  let steer = 0,
    lean = 0,
    dive = 0,
    look = 0,
    clock = 0,
    drawn = -1,
    turn = 0,
    gear = 1,
    trail = 0,
    pull = 0,
    from: Place | null = null;
  const forward = new THREE.Vector3(),
    spot = new THREE.Vector3(),
    quaternion = new THREE.Quaternion();

  return {
    /** Whether the cabin is there; until then only the road is seen. */
    get ready() {
      return ready;
    },
    camera,
    /** Takes the car to where it is seen from: into the circuit, or into a picture of its own. */
    enter(place: Place, world: THREE.Object3D) {
      if (!ready || from === place) return;
      from = place;
      const seated = place === "cockpit";
      (seated ? scene : world).add(root);
      for (const it of rims.behind) it.visible = !seated;
      for (const it of rims.cockpit) it.visible = seated;
      // From inside a clean screen is hardly there.
      for (const { material, clear } of panes) material.opacity = seated ? 0.07 : clear;
      // The circuit's own shadows are drawn now and then only: a car would leave its shadow behind.
      for (const it of solid) {
        it.castShadow = seated && !light;
        it.receiveShadow = !light;
      }
      glow.visible = seated;
      hour = "";
    },
    /** Takes the car out of the picture until it is entered again. */
    leave() {
      root.removeFromParent();
      from = null;
    },
    /** Puts the car and whoever looks at it where they are now. */
    place(seat: SeatState, dt: number, aspect: number, cars: { x: number; z: number }[], who: number) {
      // After a jump round the lap nothing is left of the last corner.
      const gone = Math.hypot(seat.x - root.position.x, seat.z - root.position.z);
      const jumped = gone > 60;
      const ease = (rate: number) => (jumped ? 1 : 1 - Math.exp(-dt * rate));
      clock += dt;
      root.position.set(seat.x, seat.y, seat.z);
      root.rotation.set(0, -seat.heading, seat.pitch, "YXZ");
      const v = seat.kmh / 3.6;
      const side = clamp(seat.bend * v * v, -28, 28);
      steer += (Math.atan(BASE * seat.bend) * RATIO * 1.15 - steer) * ease(12);
      wheel.quaternion.setFromAxisAngle(axis, steer);
      for (const corner of corners) corner.rotation.y = -steer / RATIO;
      for (const tyre of tyres) tyre.rotation.z -= (v * dt) / body.spec.wheelR;
      // The head gives way a little to what the car does, and looks into the corner.
      lean += (side * 0.0011 - lean) * ease(5);
      dive += (seat.brake * 0.016 - dive) * ease(6);
      look += (clamp(seat.bend * 9, -0.3, 0.3) - look) * ease(3);
      const tremor = Math.min(1, v / 70) * 0.0011;
      const shake = (a: number, b: number) => (Math.sin(clock * a) + Math.sin(clock * b)) * tremor;
      camera.aspect = aspect;
      for (const material of tail) material.emissiveIntensity = 0.9 + seat.brake * 7;
      if (seat.from === "behind") {
        // Towed: it swings round with the metres driven, whatever the playback speed.
        const swing = Math.atan2(Math.sin(seat.heading - trail), Math.cos(seat.heading - trail));
        trail += swing * (jumped ? 1 : 1 - Math.exp(-gone / 13));
        pull += (v / 90 - seat.brake * 0.55 - pull) * ease(2.2);
        const far = 5.6 + pull * 1.5,
          high = 1.72;
        camera.fov = clamp((44 + pull * 10) / Math.sqrt(Math.min(1, aspect / 1.6)), 40, 78);
        camera.setViewOffset(aspect, 1, seat.aside[0] * aspect, seat.aside[1], aspect, 1);
        camera.updateProjectionMatrix();
        root.updateMatrixWorld();
        const slope = Math.tan(seat.pitch);
        camera.position.set(
          seat.x - Math.cos(trail) * far,
          seat.y + high - slope * far + shake(23, 31) * 6,
          seat.z - Math.sin(trail) * far,
        );
        camera.lookAt(spot.set(seat.x + Math.cos(seat.heading) * 5, seat.y + 0.72 + slope * 5, seat.z + Math.sin(seat.heading) * 5));
        camera.updateMatrixWorld();
        return;
      }
      // As wide as a picture needs to show both the road and the wheel.
      camera.fov = clamp(52 / Math.sqrt(Math.min(1, aspect / 1.6)), 52, 84);
      camera.setViewOffset(aspect, 1, seat.aside[0] * aspect, seat.aside[1], aspect, 1);
      camera.updateProjectionMatrix();
      root.updateMatrixWorld();
      camera.position.copy(spot.set(eye.x + dive, eye.y + shake(61, 83) - dive * 0.3, eye.z - lean * 0.9)).applyMatrix4(root.matrixWorld);
      quaternion.setFromEuler(new THREE.Euler((gt ? -0.115 : -0.075) - dive * 1.4 + shake(47, 71) * 0.6, -Math.PI / 2 - look, lean * 0.6, "YXZ"));
      camera.quaternion.copy(root.quaternion).multiply(quaternion);
      camera.updateMatrixWorld();

      const tops = GEARS[car.category];
      while (gear < tops.length && v > tops[gear - 1]) gear++;
      while (gear > 1 && v < tops[gear - 2] * 0.9) gear--;
      const revs = clamp(v / tops[gear - 1], 0, 1);
      for (const { material, from: at } of lamps) material.emissiveIntensity = revs > at ? 3 : 0.04;
      if (clock - drawn > 0.09 || clock < drawn) {
        drawn = clock;
        drawDisplay(ink, face.width, face.height, seat, gear, "#1759b8", gt);
        picture.needsUpdate = true;
        drawChart(cars, who);
      }
    },
    /** Draws the car's shadow afresh when the light has moved round it. */
    shadow(renderer: THREE.WebGLRenderer, day: THREE.DirectionalLight) {
      if (!ready || from !== "behind") return;
      forward.copy(day.position).sub(day.target.position).normalize().applyQuaternion(quaternion.copy(root.quaternion).invert());
      forward.y = Math.max(forward.y, 0.12);
      forward.normalize();
      shade.material.opacity = 0.62 * clamp(day.intensity / 3, 0, 1);
      if (forward.distanceToSquared(sunSeen) < 2e-5) return;
      sunSeen.copy(forward);
      fromSun.position.set(0, 0.45, 0).addScaledVector(forward, 10);
      fromSun.lookAt(0, 0.45, 0);
      fromSun.updateMatrixWorld();
      const at = patch.getAttribute("position"),
        uv = patch.getAttribute("uv") as THREE.BufferAttribute;
      for (let i = 0; i < 4; i++) {
        spot.set(at.getX(i), shade.position.y, at.getZ(i)).project(fromSun);
        uv.setXY(i, spot.x / 2 + 0.5, spot.y / 2 + 0.5);
      }
      uv.needsUpdate = true;
      const clear = renderer.getClearColor(new THREE.Color()).clone(),
        alpha = renderer.getClearAlpha();
      renderer.setRenderTarget(cast);
      renderer.setClearColor(0x000000, 0);
      renderer.clear();
      renderer.render(outline, fromSun);
      renderer.setRenderTarget(null);
      renderer.setClearColor(clear, alpha);
    },
    /** Lets in the light of the hour: the circuit's own lamps, dimmed by the roof. */
    light(renderer: THREE.WebGLRenderer, day: THREE.DirectionalLight, sky: THREE.HemisphereLight, dark: number, key: string) {
      sun.color.copy(day.color);
      sun.intensity = day.intensity * (light ? 0.4 : 1);
      forward.copy(day.position).sub(day.target.position).normalize();
      sun.target.position.copy(eye).applyMatrix4(root.matrixWorld);
      sun.position.copy(sun.target.position).addScaledVector(forward, 6);
      fill.color.copy(sky.color);
      fill.groundColor.copy(sky.groundColor).multiplyScalar(0.5);
      fill.intensity = sky.intensity * 0.55;
      glow.intensity = 0.02 + 0.07 * dark;
      if (key === hour) return;
      hour = key;
      const u = (dome.material as THREE.ShaderMaterial).uniforms;
      (u.up.value as THREE.Color).copy(sky.color).multiplyScalar(sky.intensity * 0.55);
      (u.down.value as THREE.Color).copy(sky.groundColor).multiplyScalar(sky.intensity * 0.14);
      const maker = new THREE.PMREMGenerator(renderer);
      env?.dispose();
      env = maker.fromScene(surround, 0.03);
      maker.dispose();
      for (const { material, share } of mirrored) {
        material.envMap = env.texture;
        material.envMapIntensity = share * (from === "cockpit" ? 0.75 : 1);
      }
    },
    /** The picture for the mirror, every other frame or less. */
    behind(renderer: THREE.WebGLRenderer, world: THREE.Scene, haze: THREE.Color) {
      if (!ready || from !== "cockpit" || turn++ % pause) return;
      back.position.set(gt ? 0.06 - body.spec.length / 2 : 0.9 - body.spec.length / 2, gt ? 0.92 : 1.16, 0).applyMatrix4(root.matrixWorld);
      back.quaternion.copy(root.quaternion).multiply(quaternion.setFromEuler(new THREE.Euler(-0.05, Math.PI / 2, 0, "YXZ")));
      back.updateMatrixWorld();
      const clear = renderer.getClearColor(new THREE.Color()).clone(),
        alpha = renderer.getClearAlpha();
      renderer.setRenderTarget(mirror);
      renderer.setClearColor(haze, 1);
      renderer.clear();
      renderer.render(world, back);
      inside.visible = false;
      renderer.render(scene, back);
      inside.visible = true;
      renderer.setRenderTarget(null);
      renderer.setClearColor(clear, alpha);
    },
    /** The seat's own pass, over the circuit. */
    draw(renderer: THREE.WebGLRenderer) {
      if (!ready || from !== "cockpit") return;
      if (sun.castShadow) renderer.shadowMap.needsUpdate = true;
      renderer.render(scene, camera);
    },
    dispose() {
      left = true;
      root.removeFromParent();
      for (const item of owned) item.dispose();
      env?.dispose();
      mirror.dispose();
    },
  };
}
export type Onboard = ReturnType<typeof createOnboard>;
