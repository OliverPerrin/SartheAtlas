import * as THREE from "three";
import * as maplibregl from "maplibre-gl";
import type { CustomLayerInterface, Map as GeoMap } from "maplibre-gl";
import { createLightCars } from "./lightCars.ts";
import type { DroneCarState } from "./lightCars.ts";
import type { Car } from "../data/cars.ts";
import type { Entry } from "../data/entries.ts";
import type { Phase } from "../data/racePhase.ts";

export type { DroneCarState };

/** The light cars, drawn by three.js inside the map's own WebGL context. */
export function createDroneCars(
  cast: { car: Car; entry: Entry }[],
  getStates: () => DroneCarState[],
  getPhase: () => Phase,
  getOrigin: () => [number, number],
  getScale: () => number,
): CustomLayerInterface & { dispose(): void } {
  const scene = new THREE.Scene();
  const camera = new THREE.Camera();
  const sun = new THREE.DirectionalLight(0xffffff, 2);
  const sky = new THREE.HemisphereLight(0xffffff, 0x444444, 1);
  scene.add(sun, sky);
  let host: GeoMap | null = null;
  const cars = createLightCars(cast, scene, () => host?.triggerRepaint());

  let renderer: THREE.WebGLRenderer | null = null;
  const projection = new THREE.Matrix4();
  const local = new THREE.Matrix4();
  const upright = new THREE.Matrix4().makeRotationX(Math.PI / 2);
  const flip = new THREE.Vector3();
  const toCamera = new THREE.Vector3();
  const colour = { sun: new THREE.Color(), sky: new THREE.Color(), ground: new THREE.Color() };
  let last = 0;

  return {
    id: "drone-cars",
    type: "custom",
    renderingMode: "3d",
    onAdd(map, gl) {
      host = map;
      renderer = new THREE.WebGLRenderer({
        canvas: map.getCanvas(),
        context: gl as WebGL2RenderingContext,
        antialias: true,
      });
      renderer.autoClear = false;
    },
    render(_gl, args) {
      if (!renderer || !host) return;
      const now = performance.now();
      const dt = last ? Math.min(0.1, (now - last) / 1000) : 1;
      last = now;
      const goal = cars.goal(getPhase());
      const k = 1 - Math.exp(-dt * 1.6);
      sun.color.lerp(colour.sun.set(goal.sunColor), k);
      sky.color.lerp(colour.sky.set(goal.sky), k);
      sky.groundColor.lerp(colour.ground.set(goal.ground), k);
      sun.intensity = cars.look.sun;
      sky.intensity = cars.look.ambient;
      sun.position.set(...cars.look.sunDir).normalize();

      const bearing = (host.getBearing() * Math.PI) / 180;
      const pitch = (host.getPitch() * Math.PI) / 180;
      toCamera.set(
        -Math.sin(bearing) * Math.sin(pitch),
        Math.cos(pitch),
        Math.cos(bearing) * Math.sin(pitch),
      );
      cars.update(dt, getPhase(), getStates(), getScale(), toCamera);

      const origin = maplibregl.MercatorCoordinate.fromLngLat(getOrigin(), 0);
      const metre = origin.meterInMercatorCoordinateUnits();
      local
        .makeTranslation(origin.x, origin.y, origin.z)
        .scale(flip.set(metre, -metre, metre))
        .multiply(upright);
      camera.projectionMatrix = projection
        .fromArray(args.defaultProjectionData.mainMatrix)
        .multiply(local);
      renderer.resetState();
      renderer.render(scene, camera);
    },
    onRemove() {
      this.dispose();
    },
    dispose() {
      cars.dispose();
      // The WebGL context belongs to the map; only release three's state.
      renderer?.dispose();
      renderer = null;
      host = null;
    },
  };
}
