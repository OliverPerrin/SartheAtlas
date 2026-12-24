import { useEffect, useMemo } from "react";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import type { Car } from "../data/cars.ts";
import type { CarMesh } from "./carGlb.ts";
import { partOf } from "./carGlb.ts";
import { coverLayer, engineCoverPhase } from "./engineTeardown.ts";
import { ModelSystem } from "./ModelledCar.tsx";
import { screenTexture } from "./modelScreens.ts";
import { useView } from "./primitives.tsx";
import type { V3 } from "./primitives.tsx";
import { refreshShadows } from "./shadowRefresh.ts";

/** Seat, wheel, dash and belts, with the displays lit. */
export function CockpitModel({ car, cabin, accent, dim }: { car: Car; cabin: CarMesh; accent: string; dim?: number }) {
  const gt = car.category === "LMGT3";
  const screen = useMemo(() => screenTexture(accent, gt), [accent, gt]);
  useEffect(() => () => screen.dispose(), [screen]);
  return (
    <>
      <ModelSystem mesh={cabin} part="cockpit" car={car} maps={{ screen }} dim={dim} />
      <ModelSystem mesh={cabin} part="cockpit.wheel" system="cockpit" car={car} maps={{ screen }} dim={dim} />
    </>
  );
}

/** Middle of a part, used to tell which way it comes off. */
function centreOf(mesh: CarMesh, part: string) {
  const box = new THREE.Box3();
  for (const { geometry } of partOf(mesh, part)) {
    geometry.computeBoundingBox();
    box.union(geometry.boundingBox!);
  }
  return box.isEmpty() ? null : box.getCenter(new THREE.Vector3());
}

/**
 * How far each removable part of the engine travels (metres) and when, as the
 * driveline opens. Cam covers leave along their own bank, exhausts and turbos
 * to the side they hang on, or up out of a hot valley.
 */
function engineMoves(car: Car, inside: CarMesh): { part: string; to: V3; delay: number }[] {
  const lean = car.engine.config === "F" ? Math.PI / 2 : car.engine.config === "I" ? 0 : (car.engine.bankAngle * Math.PI) / 360;
  const moves: { part: string; to: V3; delay: number }[] = [];
  const add = (part: string, delay: number, way: (at: THREE.Vector3) => V3) => {
    const at = centreOf(inside, part);
    if (at) moves.push({ part, delay, to: way(at) });
  };
  for (const part of ["engine.cover1", "engine.cover2"])
    add(part, 0.1, (at) => [0, 0.17 * Math.cos(lean), 0.17 * Math.sin(lean) * Math.sign(at.z)]);
  add("engine.intake", 0, () => [0, 0.26, 0]);
  add("engine.sump", 0.25, () => [0, -0.09, 0]);
  for (const part of ["engine.hot1", "engine.hot2"])
    add(part, 0.05, (at) => (Math.abs(at.z) < 0.09 ? [-0.02, 0.24, 0.03 * Math.sign(at.z)] : [0, 0, 0.17 * Math.sign(at.z)]));
  return moves;
}

/** The engine. Opening it lifts the covers off a complete set of moving parts;
 * the section view swaps the castings for their halves. */
export function EngineModel({ car, inside }: { car: Car; inside: CarMesh }) {
  const view = useView();
  const gl = useThree((state) => state.gl);
  const sectioned = view.sectioned ?? false;
  const phase = engineCoverPhase(view.exploded ?? 0, sectioned);
  const moves = useMemo(() => engineMoves(car, inside), [car, inside]);
  useEffect(() => refreshShadows(gl), [gl, phase]);
  return (
    <>
      <ModelSystem mesh={inside} part={sectioned ? "engine.cut" : "engine"} system="engine" car={car} />
      {phase > 0 && <ModelSystem mesh={inside} part="engine.core" system="engine" car={car} />}
      {moves.map(({ part, to, delay }) => {
        const go = coverLayer(phase, delay);
        return (
          <group key={part} name={part} position={[to[0] * go, to[1] * go, to[2] * go]}>
            <ModelSystem mesh={inside} part={part} system="engine" car={car} />
          </group>
        );
      })}
    </>
  );
}

export function GearboxModel({ car, inside }: { car: Car; inside: CarMesh }) {
  const sectioned = useView().sectioned ?? false;
  if (!sectioned) return <ModelSystem mesh={inside} part="gearbox" car={car} />;
  return (
    <>
      <ModelSystem mesh={inside} part="gearbox.cut" system="gearbox" car={car} />
      <ModelSystem mesh={inside} part="gearbox.core" system="gearbox" car={car} />
    </>
  );
}
