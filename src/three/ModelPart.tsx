import { useContext, useMemo } from "react";
import * as THREE from "three";
import type { SystemId } from "../data/systems.ts";
import { PressureContext } from "./pressure.ts";
import { partOf } from "./carGlb.ts";
import type { CarMesh } from "./carGlb.ts";
import { looks, patternFor, surfaceOf } from "./modelMaterials.ts";
import type { Look } from "./modelMaterials.ts";
import { usePartLook, useView } from "./primitives.tsx";

const plain: Look = { color: "#8a8f95", rough: 0.5 };

export function ModelMaterial({
  name,
  system,
  tint,
  map,
  dim,
}: {
  name: string;
  system: SystemId;
  /** Replaces the table's colour, e.g. a car's own wheel finish. */
  tint?: string;
  map?: THREE.Texture | null;
  dim?: number;
}) {
  const view = useView();
  const { rule, selected, hovered, ghost } = usePartLook(system);
  const look = looks[name] ?? plain;
  const pattern = useMemo(() => patternFor(look), [look]);
  const clear = look.opacity !== undefined;
  const seeThrough = ghost || clear;
  // Glass takes the selection's tint with the paint around it (ModelledCar).
  const tinted = selected && clear && !look.glow;
  const lit = hovered ? "#6f9bff" : tinted ? "#3d7bff" : look.emissive;
  return (
    <meshPhysicalMaterial
      key={`${name}${rule ? "-rule" : ""}${map ? "-map" : ""}`}
      {...surfaceOf(look)}
      color={rule ?? tint ?? look.color}
      map={rule ? null : (map ?? pattern.map ?? null)}
      bumpMap={rule ? null : (pattern.bump ?? null)}
      bumpScale={look.bump ?? 1}
      metalness={rule ? 0.05 : (look.metal ?? 0)}
      roughness={rule ? 0.55 : (look.rough ?? 0.5)}
      specularIntensity={look.spec ?? 1}
      clearcoat={rule ? 0 : (look.coat ?? 0)}
      clearcoatRoughness={look.coatRough ?? 0.08}
      sheen={look.sheen ?? 0}
      sheenColor="#5a5f68"
      envMapIntensity={(dim ?? 1) * (look.env ?? 1)}
      emissiveMap={!rule && map && look.emissive ? map : null}
      emissive={lit ?? "#000000"}
      emissiveIntensity={hovered ? 0.05 : tinted ? 0.12 : look.glow ? look.glow[view.night ? 1 : 0] : 0}
      transparent={seeThrough}
      opacity={ghost ? 0.1 : rule && clear ? 0.8 : (look.opacity ?? 1)}
      depthWrite={!seeThrough}
      side={THREE.DoubleSide}
    />
  );
}

/** Draws one part of a modelled car with the shared material table. */
export function ModelPart({
  mesh,
  part,
  system,
  tints,
  maps,
  dim,
  skip,
}: {
  mesh: CarMesh;
  part: string;
  /** Which system the part lights up with; defaults to the part's own name. */
  system?: SystemId;
  tints?: Record<string, string>;
  maps?: Record<string, THREE.Texture | null>;
  dim?: number;
  skip?: readonly string[];
}) {
  const pieces = useMemo(() => partOf(mesh, part), [mesh, part]);
  const id = system ?? (part as SystemId);
  const { ghost } = usePartLook(id);
  const pressure = useContext(PressureContext);
  const mapped = ["body", "wing", "floor", "wheels"].includes(id);
  return pieces
    .filter(({ material }) => !skip?.includes(material))
    .map(({ material, geometry }) => {
      if (mapped && pressure && (id !== "wheels" || material === "tyre"))
        return <mesh key={`pressure-${material}`} geometry={geometry} material={pressure} castShadow receiveShadow />;
      const look = looks[material] ?? plain;
      return (
        <mesh
          key={material}
          geometry={geometry}
          castShadow={look.shadow !== false && !ghost}
          receiveShadow={look.shadow !== false}
          renderOrder={look.opacity !== undefined ? 2 : 0}
          raycast={ghost ? () => null : undefined}
        >
          <ModelMaterial name={material} system={id} tint={tints?.[material]} map={maps?.[material]} dim={dim} />
        </mesh>
      );
    });
}
