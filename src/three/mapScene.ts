import * as THREE from "three";
import type { CustomLayerInterface, Map as GeoMap } from "maplibre-gl";
import { MercatorCoordinate } from "maplibre-gl";
import type { Car } from "../data/cars.ts";
import type { Entry } from "../data/entries.ts";
import { onRaceHour, phaseOf, raceHour } from "../data/racePhase.ts";
import { darkness, smooth, sunHeight } from "../data/sky.ts";
import type { RGB } from "../data/sky.ts";
import { projectLngLat, unprojectXZ } from "../data/trackGeo.ts";
import type { TrackGeo } from "../data/trackGeo.ts";
import type { TwinData } from "../data/twin.ts";
import { createDiorama } from "./diorama.ts";
import { createLightCars } from "./lightCars.ts";
import type { DroneCarState } from "./lightCars.ts";
import type { Onboard, SeatState } from "./onboard.ts";

/**
 * The scanned circuit and the cars, drawn by three.js inside the aerial map's
 * own picture: real ground, road, trees and buildings where the map has only a
 * flat photograph.
 */
export type MapSceneState = {
  /** The chase camera is flying behind a car. */
  chasing: boolean;
  /** The aerial photograph is showing, not the drawn map. */
  photo: boolean;
  /** Colour the lap by speed instead of by section. */
  speed: boolean;
  /** The followed car, metres from the track origin, and every car around it. */
  car: { x: number; z: number; heading: number } | null;
  cars: DroneCarState[];
  /** How much over life size the cars are drawn. */
  scale: number;
  /** Close to one of the cars, by its place in `cars`: in its cockpit or right behind it. */
  seat: (Omit<SeatState, "x" | "y" | "z" | "heading" | "pitch"> & { who: number }) | null;
};

const clamp = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x));

export function createMapScene(options: {
  track: TrackGeo;
  data: TwinData;
  speeds: (fraction: number) => RGB;
  light: boolean;
  cast: { car: Car; entry: Entry }[];
  state: () => MapSceneState;
}): CustomLayerInterface & {
  /** Height of what the map's flat plane stands for now, above the lap's lowest point. */
  level(): number;
  /** Where on the map's flat plane something at this height appears to stand. */
  flatten(x: number, z: number, height: number): [number, number];
  heightAt(x: number, z: number): number;
  /** Height of the road at a fraction of the lap. */
  roadAt(fraction: number): number;
  /** Lay the pit lane on the ground as a line. */
  setLane(line: [number, number][]): void;
  /** When everything the first picture needs has arrived. */
  ready: Promise<void>;
  dispose(): void;
} {
  const { track, data, light, state } = options;
  let host: GeoMap | null = null;
  const repaint = () => host?.triggerRepaint();
  const diorama = createDiorama(
    track,
    data,
    options.speeds,
    light,
    () => {
      lit = "";
      repaint();
    },
    ([west, north, east, south], pixels) => {
      const [w, n] = unprojectXZ(track, west, north),
        [e, s] = unprojectXZ(track, east, south);
      return `https://data.geopf.fr/wms-r/wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=HR.ORTHOIMAGERY.ORTHOPHOTOS&STYLES=&FORMAT=image/jpeg&CRS=EPSG:4326&BBOX=${s},${w},${n},${e}&WIDTH=${pixels}&HEIGHT=${pixels}`;
    },
  );
  diorama.edge.visible = false;
  const cars = createLightCars(options.cast, diorama.group, repaint);
  const scene = new THREE.Scene().add(diorama.group);
  scene.fog = diorama.fog;
  let lane: THREE.Mesh | null = null;
  const laneHalf = { value: 2 };

  const camera = new THREE.Camera();
  camera.matrixAutoUpdate = false;
  const lens = new THREE.PerspectiveCamera(56, 1, 0.4, 14000);
  let onboard: { who: number; view: Onboard | null } | null = null;
  const lap = track.points.filter((_, i) => i % 6 === 0);
  /** The view from a car's seat, fetched when it is first asked for. */
  function seatOf(who: number) {
    if (onboard?.who !== who) {
      onboard?.view?.dispose();
      const mine: { who: number; view: Onboard | null } = (onboard = { who, view: null });
      void import("./onboard.ts").then(({ createOnboard }) => {
        if (onboard !== mine) return;
        const { car, entry } = options.cast[who];
        mine.view = createOnboard(car, entry, light, lap, repaint);
      });
    }
    return onboard?.view?.ready ? onboard.view : null;
  }
  let renderer: THREE.WebGLRenderer | null = null;
  let last = 0,
    lit = "",
    level: number | null = null;
  const shadowAt = new THREE.Vector3(Infinity, 0, 0);
  const eye = new THREE.Vector3(0, 1e4, 0);
  const whole = new THREE.Matrix4(),
    local = new THREE.Matrix4(),
    inverse = new THREE.Matrix4(),
    upright = new THREE.Matrix4().makeRotationX(Math.PI / 2);
  const hom = new THREE.Vector4(),
    right = new THREE.Vector3(),
    up = new THREE.Vector3(),
    back = new THREE.Vector3(),
    scratch = new THREE.Vector3();
  const origin = MercatorCoordinate.fromLngLat([track.origin.longitude, track.origin.latitude], 0);
  const metre = origin.meterInMercatorCoordinateUnits();
  const stop = onRaceHour(repaint);

  /** A thin ribbon laid on the ground. */
  function ground(line: [number, number][]) {
    const position: number[] = [],
      out: number[] = [],
      index: number[] = [];
    const points = line.map((p) => projectLngLat(track, p[0], p[1]));
    points.forEach(([x, z], i) => {
      const [ax, az] = points[Math.max(0, i - 1)],
        [bx, bz] = points[Math.min(points.length - 1, i + 1)];
      const long = Math.hypot(bx - ax, bz - az) || 1;
      for (const s of [-1, 1]) {
        position.push(x, diorama.heightAt(x, z) + 0.8, z);
        out.push((-(bz - az) / long) * s, 0, ((bx - ax) / long) * s);
      }
      if (i) index.push(i * 2 - 2, i * 2, i * 2 - 1, i * 2 - 1, i * 2, i * 2 + 1);
    });
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(position, 3));
    geometry.setAttribute("aOut", new THREE.Float32BufferAttribute(out, 3));
    geometry.setIndex(index);
    const paint = new THREE.MeshBasicMaterial({
      color: 0xffe0a2, side: THREE.DoubleSide, toneMapped: false, transparent: true, depthTest: false, fog: false,
    });
    paint.onBeforeCompile = (shader) => {
      shader.uniforms.uHalf = laneHalf;
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\nattribute vec3 aOut; uniform float uHalf;")
        .replace("#include <begin_vertex>", "#include <begin_vertex>\ntransformed += aOut * uHalf;");
    };
    const mesh = new THREE.Mesh(geometry, paint);
    mesh.frustumCulled = false;
    mesh.renderOrder = 3;
    return mesh;
  }

  /** Ground around a point, without its small bumps. */
  const around = (x: number, z: number) => {
    let sum = 0;
    for (const [a, b] of [[0, 0], [40, 0], [-40, 0], [0, 40], [0, -40]]) sum += diorama.heightAt(x + a, z + b);
    return sum / 5;
  };

  return {
    id: "circuit-model",
    type: "custom",
    renderingMode: "3d",
    level: () => level ?? 0,
    heightAt: diorama.heightAt,
    roadAt: diorama.roadAt,
    ready: diorama.twin.ready.then(() => {}),
    setLane(line) {
      lane?.removeFromParent();
      lane?.geometry.dispose();
      diorama.group.add((lane = ground(line)));
      repaint();
    },
    flatten(x, z, height) {
      const over = height - (level ?? 0),
        far = eye.y - (level ?? 0);
      const k = far > over + 1 ? far / (far - over) : 1;
      return [eye.x + (x - eye.x) * k, eye.z + (z - eye.z) * k];
    },
    onAdd(map, gl) {
      host = map;
      renderer = new THREE.WebGLRenderer({ canvas: map.getCanvas(), context: gl as WebGL2RenderingContext, antialias: true });
      renderer.autoClear = false;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFShadowMap;
      renderer.shadowMap.autoUpdate = false;
    },
    render(gl, args) {
      if (!renderer || !host) return;
      const now = performance.now();
      const step = last ? Math.min(0.1, (now - last) / 1000) : 0.016;
      last = now;
      const { chasing, photo, speed, car, cars: around3, scale, seat } = state();
      const race = raceHour();

      // The map's plane is level with the ground at the middle of the picture,
      // so the camera never sinks into a rise.
      const [cx, cz] = projectLngLat(track, host.getCenter().lng, host.getCenter().lat);
      const goal = !photo ? 0 : chasing && car ? around(car.x, car.z) : around(cx, cz);
      level = level === null ? goal : level + (goal - level) * (1 - Math.exp(-step * 9));
      const settling = Math.abs(goal - level) > 0.05;

      // The map gives one matrix; three wants the eye and the lens apart.
      local
        .makeTranslation(origin.x, origin.y, 0)
        .scale(scratch.set(metre, -metre, metre))
        .multiply(upright)
        .multiply(inverse.makeTranslation(0, -level, 0));
      whole.fromArray(args.defaultProjectionData.mainMatrix as unknown as number[]).multiply(local);
      hom.set(0, 0, 1, 0).applyMatrix4(inverse.copy(whole).invert());
      eye.set(hom.x / hom.w, hom.y / hom.w, hom.z / hom.w);
      const e = whole.elements;
      back.set(-e[3], -e[7], -e[11]).normalize();
      up.set(e[1], e[5], e[9]);
      up.addScaledVector(back, -up.dot(back)).normalize();
      right.crossVectors(up, back);
      camera.matrixWorld.makeBasis(right, up, back).setPosition(eye);
      camera.matrix.copy(camera.matrixWorld);
      camera.matrixWorldInverse.copy(camera.matrixWorld).invert();
      // A depth range of our own: the map's is made for a flat plane.
      const span = whole.multiply(camera.matrixWorld).elements;
      const distance = eye.distanceTo(scratch.set(cx, level, cz));
      const near = clamp(distance * 0.02, 0.6, 200),
        far = chasing ? 14000 : 60000;
      const w = -span[11];
      for (let i = 0; i < 16; i++) span[i] /= w;
      span[2] = span[6] = 0;
      span[10] = -(far + near) / (far - near);
      span[14] = (-2 * far * near) / (far - near);
      camera.projectionMatrix.copy(whole);
      camera.projectionMatrixInverse.copy(whole).invert();

      // Close to a car the picture has a camera of its own; the map only keeps up behind it.
      const mine = seat && chasing ? around3[seat.who] : null;
      const cabin = mine ? seatOf(seat!.who) : null;
      if (cabin && mine) {
        cabin.enter(seat!.from, scene);
        cabin.place(
          { ...seat!, x: mine.x, y: mine.y ?? 0, z: mine.z, heading: mine.heading, pitch: mine.pitch ?? 0 },
          step,
          gl.drawingBufferWidth / gl.drawingBufferHeight,
          around3,
          seat!.who,
        );
        lens.fov = cabin.camera.fov;
        lens.aspect = cabin.camera.aspect;
        lens.setViewOffset(lens.aspect, 1, seat!.aside[0] * lens.aspect, seat!.aside[1], lens.aspect, 1);
        lens.updateProjectionMatrix();
        eye.copy(cabin.camera.position);
        camera.matrixWorld.copy(cabin.camera.matrixWorld);
        camera.matrix.copy(camera.matrixWorld);
        camera.matrixWorldInverse.copy(camera.matrixWorld).invert();
        camera.projectionMatrix.copy(lens.projectionMatrix);
        camera.projectionMatrixInverse.copy(lens.projectionMatrixInverse);
        mine.visible = false;
      } else onboard?.view?.leave();
      const { twin, lapLine, lapUniforms: u } = diorama;
      const fading = twin.update(eye, step, chasing ? 4200 : undefined, !chasing && photo);
      twin.ground.visible = twin.road.visible = photo;
      if (twin.trees.visible) twin.trees.children.forEach((c) => (c.visible &&= photo));
      twin.setFlat(!photo);
      diorama.follow(eye);
      const low = eye.y - diorama.heightAt(eye.x, eye.z) < 260;
      if (chasing || low) twin.comeClose();

      // The lap keeps a readable width on screen: broader than the road from
      // afar, a thin line along it from close by.
      const half = clamp(distance * 0.0036, 1.5, 34);
      laneHalf.value = half * 0.42;
      lapLine.visible = photo && !chasing;
      u.uHalf.value = half;
      u.uFar.value = 1;
      u.uLift.value = 0.3 + half * 0.05;
      const want = speed ? 1 : 0;
      u.uSpeed.value += (want - u.uSpeed.value) * (1 - Math.exp(-step * 7));
      if (Math.abs(u.uSpeed.value - want) < 0.01) u.uSpeed.value = want;
      if (lane) lane.visible = photo && !chasing;

      const open = chasing ? 1 : 0;
      const focus = chasing && car ? scratch.set(car.x, level, car.z) : undefined;
      const now_ = `${race.toFixed(2)} ${open}`;
      if (now_ !== lit || (focus && focus.distanceTo(shadowAt) > 60)) {
        lit = now_;
        if (focus) shadowAt.copy(focus);
        diorama.setLight(race, open, focus);
        renderer.shadowMap.needsUpdate = true;
      }

      back.copy(eye).sub(car ? scratch.set(car.x, level, car.z) : scratch.set(cx, level, cz)).normalize();
      cars.update(step, phaseOf(race), around3, cabin ? 1 : scale, back);
      cars.showBeams(!chasing);
      diorama.aimLamps(
        car?.x ?? 0,
        car ? level : 0,
        car?.z ?? 0,
        car?.heading ?? 0,
        chasing && car ? Math.max(0.12 * smooth(-12, 2, -sunHeight(race)), darkness(race)) : 0,
      );

      renderer.resetState();
      // The map keeps part of the depth range for itself and changes size on
      // its own; three knows of neither.
      gl.depthRange(0, 1);
      renderer.setViewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);
      if (cabin) {
        cabin.light(renderer, diorama.sun, diorama.fill, darkness(race), race.toFixed(1));
        cabin.behind(renderer, scene, diorama.fog.color);
        cabin.shadow(renderer, diorama.sun);
      }
      renderer.clearDepth();
      renderer.render(scene, camera);
      if (cabin) {
        renderer.clearDepth();
        cabin.draw(renderer);
      }
      renderer.resetState();
      if (settling || fading || (u.uSpeed.value !== want)) repaint();
    },
    onRemove() {
      this.dispose();
    },
    dispose() {
      stop();
      onboard?.view?.dispose();
      onboard = null;
      cars.dispose();
      diorama.dispose();
      // The WebGL context belongs to the map; only release three's state.
      renderer?.dispose();
      renderer = null;
      host = null;
    },
  };
}
export type MapScene = ReturnType<typeof createMapScene>;
