import { createContext, useContext, useEffect, useMemo } from "react";
import type { ReactNode } from "react";
import * as THREE from "three";
import type { Car } from "../data/cars.ts";
import type { Entry } from "../data/entries.ts";
import type { SystemId } from "../data/systems.ts";
import { finishFor } from "../data/carModels.ts";
import type { CarMesh } from "./carGlb.ts";
import type { PaintMode } from "./livery.ts";
import { paintModel, toTexture } from "./livery.ts";
import { PressureContext } from "./pressure.ts";
import { ModelPart } from "./ModelPart.tsx";
import { ghostShell, occludedShell } from "./modelMaterials.ts";
import { usePartLook, useView } from "./primitives.tsx";
import { sidewallTexture } from "./sidewall.ts";

type Paint = { map: THREE.Texture; emissive: THREE.Texture; mode: PaintMode };
const PaintCtx = createContext<Paint | null>(null);

/** Paints the livery once for every part of a car that wears it. */
export function ModelPaint({
  car,
  entry,
  mode,
  length,
  fontsReady,
  children,
}: {
  car: Car;
  entry: Entry;
  mode: PaintMode;
  length: number;
  fontsReady: boolean;
  children: ReactNode;
}) {
  const paint = useMemo<Paint>(() => {
    void fontsReady;
    const art = paintModel(car, entry, mode, length);
    const map = toTexture(art.map);
    map.anisotropy = 16;
    return { map, emissive: toTexture(art.emissive), mode };
  }, [car, entry, mode, length, fontsReady]);
  useEffect(
    () => () => {
      paint.map.dispose();
      paint.emissive.dispose();
    },
    [paint],
  );
  return <PaintCtx.Provider value={paint}>{children}</PaintCtx.Provider>;
}

/** The painted panels of one part. */
export function PaintedPanels({ mesh, part, system }: { mesh: CarMesh; part: string; system: SystemId }) {
  const geometry = mesh[`${part}/shell`];
  const paint = useContext(PaintCtx)!;
  const view = useView();
  const { rule, selected, hovered, ghost } = usePartLook(system);
  const pressure = useContext(PressureContext);
  if (!geometry) return null;
  if (pressure) return <mesh key="pressure" geometry={geometry} material={pressure} castShadow receiveShadow />;
  const see = view.xray || ghost;
  return (
    <mesh geometry={geometry} castShadow={!see} receiveShadow raycast={see ? () => null : undefined}>
      <meshPhysicalMaterial
        key={`${rule ? "rule" : "paint"}${see ? "-ghost" : ""}`}
        {...(see ? ghostShell : occludedShell)}
        color={rule ?? "#ffffff"}
        map={rule ? null : paint.map}
        emissiveMap={selected || hovered ? null : paint.emissive}
        emissive={selected ? "#3d7bff" : hovered ? "#6f9bff" : "#ffffff"}
        emissiveIntensity={selected ? 0.12 : hovered ? 0.04 : view.night ? 0.8 : 0}
        roughness={paint.mode === "clay" ? 0.62 : paint.mode === "carbon" ? 0.4 : 0.34}
        metalness={paint.mode === "livery" ? 0.12 : 0}
        // The lacquer makes the reflections; colour under it has almost none of its own.
        specularIntensity={paint.mode === "clay" ? 1 : 0.25}
        clearcoat={paint.mode === "clay" ? 0 : 1}
        clearcoatRoughness={0.04}
        transparent={see}
        opacity={see ? (ghost ? 0.08 : 0.2) : 1}
        depthWrite={!see}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
}

/** Everything one system owns in a model file, painted panels included. */
export function ModelSystem({
  mesh,
  part,
  system,
  car,
  maps,
  dim,
}: {
  mesh: CarMesh;
  part: string;
  system?: SystemId;
  car: Car;
  maps?: Record<string, THREE.Texture | null>;
  /** How much of the studio's light reaches it, 1 by default. */
  dim?: number;
}) {
  const view = useView();
  const id = system ?? (part as SystemId);
  if (view.xray && part === "body") return <PaintedPanels mesh={mesh} part={part} system={id} />;
  return (
    <>
      <PaintedPanels mesh={mesh} part={part} system={id} />
      <ModelPart mesh={mesh} part={part} system={id} tints={finishFor(car.id)} maps={maps} dim={dim} skip={["shell"]} />
    </>
  );
}

export function ModelWheel({ car, mesh, side }: { car: Car; mesh: CarMesh; side: number }) {
  const brand = car.tyres.toUpperCase();
  const sidewall = useMemo(() => sidewallTexture(brand), [brand]);
  useEffect(() => () => sidewall.dispose(), [sidewall]);
  // Turned half round for the left, so the lettering still reads.
  return (
    <group rotation={[0, side > 0 ? 0 : Math.PI, 0]}>
      <ModelSystem mesh={mesh} part="wheel" system="wheels" car={car} maps={{ sidewall }} />
    </group>
  );
}

export function ModelBrake({ car, mesh, position, side }: { car: Car; mesh: CarMesh; position: [number, number, number]; side: number }) {
  return (
    <group position={position} scale={[1, 1, side]}>
      <ModelSystem mesh={mesh} part="brakes" car={car} />
    </group>
  );
}

/** Where a modelled car's lamps are, for the glow drawn after dark. */
export function modelLamps(mesh: CarMesh) {
  const centre = (geometry: THREE.BufferGeometry | undefined, rear: boolean) => {
    if (!geometry) return null;
    const p = geometry.getAttribute("position");
    const box = new THREE.Box3();
    const point = new THREE.Vector3();
    for (let i = 0; i < p.count; i++)
      if (p.getZ(i) > 0.02) box.expandByPoint(point.fromBufferAttribute(p, i));
    if (box.isEmpty()) return null;
    const at = box.getCenter(new THREE.Vector3());
    // A light bar spans the tail: glow from its outer third, not its middle.
    if (rear) at.z = box.max.z * 0.7;
    return at;
  };
  return {
    front: centre(mesh["lights/lamp_front"] ?? mesh["lights/lens"], false),
    rear: centre(mesh["lights/lamp_rear"], true),
  };
}
