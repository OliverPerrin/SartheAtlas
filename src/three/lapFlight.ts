import * as THREE from "three";
import { droneCast } from "../components/droneRig.ts";
import type { DroneFrame, Shot } from "../components/droneRig.ts";
import { phaseOf, raceHour } from "../data/racePhase.ts";
import { darkness, smooth, sunHeight } from "../data/sky.ts";
import type { TrackGeo } from "../data/trackGeo.ts";
import type { TwinData } from "../data/twin.ts";
import { createDiorama } from "./diorama.ts";
import { createLightCars } from "./lightCars.ts";
import type { DroneCarState } from "./lightCars.ts";

/** A flight over the scanned circuit behind one of the cars, on a canvas of its own. */
export function createLapFlight(canvas: HTMLCanvasElement, track: TrackGeo, data: TwinData, light: boolean, onChange: () => void) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;
  let lit = "";
  const redraw = () => {
    lit = "";
    onChange();
  };
  const diorama = createDiorama(track, data, () => [255, 255, 255], light, redraw);
  diorama.edge.visible = diorama.lapLine.visible = false;
  const cars = createLightCars(droneCast(), diorama.group, onChange);
  cars.showBeams(false);
  const scene = new THREE.Scene().add(diorama.group);
  scene.fog = diorama.fog;
  const camera = new THREE.PerspectiveCamera((2 * Math.atan(1 / 3) * 180) / Math.PI, 1, 2, 14000);
  const shadowAt = new THREE.Vector3(Infinity, 0, 0),
    at = new THREE.Vector3(),
    back = new THREE.Vector3();
  let level: number | null = null;
  diorama.twin.comeClose();

  return {
    ready: diorama.twin.ready,
    roadAt: diorama.roadAt,
    resize(width: number, height: number) {
      renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 1.5));
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    },
    /** Draw one frame; true while pictures are still arriving. */
    draw(frame: DroneFrame, states: DroneCarState[], shot: Shot, step: number) {
      const race = raceHour();
      const road = diorama.roadAt(frame.fraction);
      // A cut moves the camera at once; otherwise rises are taken gently.
      level = level === null || Math.abs(road - level) > 6 ? road : level + (road - level) * (1 - Math.exp(-step * 3));
      const turn = (shot.bearing * Math.PI) / 180,
        lean = (shot.pitch * Math.PI) / 180;
      camera.position.set(
        shot.x - Math.sin(turn) * Math.sin(lean) * shot.distance,
        level + Math.cos(lean) * shot.distance,
        shot.z + Math.cos(turn) * Math.sin(lean) * shot.distance,
      );
      camera.position.y = Math.max(camera.position.y, diorama.heightAt(camera.position.x, camera.position.z) + 12);
      camera.lookAt(shot.x, level, shot.z);
      camera.updateMatrixWorld();
      diorama.follow(camera.position);
      const fading = diorama.twin.update(camera.position, step, 4200);

      at.set(frame.x, level, frame.z);
      const now = race.toFixed(2);
      if (now !== lit || at.distanceTo(shadowAt) > 60) {
        lit = now;
        shadowAt.copy(at);
        diorama.setLight(race, 1, at);
        renderer.shadowMap.needsUpdate = true;
      }
      cars.update(step, phaseOf(race), states, 1.25, back.copy(camera.position).sub(at).normalize());
      diorama.aimLamps(frame.x, road, frame.z, frame.heading, Math.max(0.12 * smooth(-12, 2, -sunHeight(race)), darkness(race)));
      renderer.render(scene, camera);
      return fading;
    },
    dispose() {
      cars.dispose();
      diorama.dispose();
      renderer.dispose();
    },
  };
}
export type LapFlight = ReturnType<typeof createLapFlight>;
