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
import { ModelPart } from "./ModelPart.tsx";
import { ghostShell, occludedShell } from "./modelMaterials.ts";
import { usePartLook, useView } from "./primitives.tsx";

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
  if (!geometry) return null;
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

/** One tyre sidewall texture per brand: raised lettering on black rubber. */
export function sidewallTexture(brand: string) {
  const n = 1024;
  const el = document.createElement("canvas");
  el.width = el.height = n;
  const c = el.getContext("2d")!;
  c.fillStyle = "#17181a";
  c.fillRect(0, 0, n, n);
  c.translate(n / 2, n / 2);
  c.strokeStyle = "#202225";
  c.lineWidth = 3;
  for (const r of [0.7, 0.725, 0.93, 0.95]) {
    c.beginPath();
    c.arc(0, 0, (r * n) / 2, 0, Math.PI * 2);
    c.stroke();
  }
  const ring = (words: string, r: number, size: number, colour: string, at: number, track: number) => {
    c.font = `italic 800 ${size}px 'Barlow Condensed', Arial, sans-serif`;
    c.fillStyle = colour;
    c.textAlign = "center";
    c.textBaseline = "middle";
    const widths = [...words].map((ch) => c.measureText(ch).width + track);
    const total = widths.reduce((a, b) => a + b, 0);
    let run = -total / 2;
    [...words].forEach((ch, i) => {
      const a = at + (run + widths[i] / 2) / r;
      run += widths[i];
      c.save();
      c.rotate(a);
      c.translate(0, -r);
      c.fillText(ch, 0, 0);
      c.restore();
    });
  };
  const goodyear = brand !== "MICHELIN";
  const colour = goodyear ? "#f0c21a" : "#f1f1ee";
  for (const a of [0, Math.PI]) {
    ring(brand, n * 0.413, 74, colour, a, 6);
    ring(goodyear ? "EAGLE RACING" : "PILOT SPORT", n * 0.413, 40, "#c9c9c4", a + Math.PI / 2, 4);
  }
  const t = new THREE.CanvasTexture(el);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}
