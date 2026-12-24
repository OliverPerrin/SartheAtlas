import { useEffect, useMemo, useSyncExternalStore } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { useTeardown } from "./teardownLayout.ts";
import type { LayoutTag, LayoutZone } from "./teardown.ts";
import { systems } from "../data/systems.ts";

const noRaycast = () => null;

/** Advances build playback while it runs; the scene renders on demand otherwise. */
export function BuildDriver() {
  const { clock, mode } = useTeardown();
  const invalidate = useThree((s) => s.invalidate);
  useEffect(() => clock.subscribe(() => invalidate()), [clock, invalidate]);
  useFrame((_, dt) => {
    if (mode === "build" && clock.tick(Math.min(dt, 0.05))) invalidate();
  });
  return null;
}

function zoneLabel(
  text: string,
  color = "rgba(243, 241, 234, 0.92)",
  weight = 600,
) {
  const c = document.createElement("canvas");
  const ctx = c.getContext("2d")!;
  const font = `${weight} 56px Saira, 'Arial Narrow', sans-serif`;
  ctx.font = font;
  const w = Math.ceil(ctx.measureText(text).width) + 24;
  c.width = w;
  c.height = 84;
  ctx.font = font;
  ctx.fillStyle = color;
  ctx.textBaseline = "middle";
  ctx.fillText(text, 12, 44);
  const texture = new THREE.CanvasTexture(c);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return { texture, aspect: w / 84 };
}

function Zone({ zone }: { zone: LayoutZone }) {
  const outline = useMemo(() => {
    const y = 0.004;
    const pts = [
      [zone.x0, y, zone.z0],
      [zone.x1, y, zone.z0],
      [zone.x1, y, zone.z1],
      [zone.x0, y, zone.z1],
      [zone.x0, y, zone.z0],
    ].map((p) => new THREE.Vector3(...(p as [number, number, number])));
    const line = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(pts),
      new THREE.LineBasicMaterial({
        color: "#b9b6ad",
        transparent: true,
        opacity: 0.75,
      }),
    );
    line.raycast = noRaycast;
    return line;
  }, [zone]);
  const label = useMemo(
    () => (zone.label ? zoneLabel(zone.label) : null),
    [zone.label],
  );
  useEffect(
    () => () => {
      outline.geometry.dispose();
      (outline.material as THREE.Material).dispose();
      label?.texture.dispose();
    },
    [outline, label],
  );
  const h = 0.4;
  return (
    <group>
      <primitive object={outline} />
      {label && (
        <mesh
          position={[zone.x0 + (h * label.aspect) / 2, 0.006, zone.z0 - 0.28]}
          rotation={[-Math.PI / 2, 0, 0]}
          raycast={noRaycast}
        >
          <planeGeometry args={[h * label.aspect, h]} />
          <meshBasicMaterial
            map={label.texture}
            transparent
            depthWrite={false}
            toneMapped={false}
          />
        </mesh>
      )}
    </group>
  );
}

function floorTexture() {
  const c = document.createElement("canvas");
  c.width = c.height = 512;
  const ctx = c.getContext("2d")!;
  ctx.fillStyle = "#20262d";
  ctx.fillRect(0, 0, 512, 512);
  // Fine speckle, like a sealed epoxy garage floor.
  for (let i = 0; i < 2600; i++) {
    const v = 26 + Math.random() * 14;
    ctx.fillStyle = `rgba(${v + 10},${v + 16},${v + 22},0.5)`;
    ctx.fillRect(Math.random() * 512, Math.random() * 512, 1.4, 1.4);
  }
  ctx.strokeStyle = "rgba(160,176,196,0.16)";
  ctx.lineWidth = 2;
  ctx.strokeRect(1, 1, 510, 510);
  const texture = new THREE.CanvasTexture(c);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  return texture;
}

/** Pit-garage floor with taped zones for each row of the layout. */
function Tag({ tag }: { tag: LayoutTag }) {
  const name = systems.find((s) => s.id === tag.system)?.name ?? tag.system;
  const label = useMemo(
    () =>
      zoneLabel(
        tag.count > 1 ? `${name} ×${tag.count}` : name,
        "rgba(214, 224, 236, 0.85)",
        600,
      ),
    [name, tag.count],
  );
  useEffect(() => () => label.texture.dispose(), [label]);
  const h = 0.2;
  return (
    <mesh
      position={[tag.x, 0.006, tag.z + h / 2]}
      rotation={[-Math.PI / 2, 0, 0]}
      raycast={noRaycast}
    >
      <planeGeometry args={[h * label.aspect, h]} />
      <meshBasicMaterial
        map={label.texture}
        transparent
        depthWrite={false}
        toneMapped={false}
      />
    </mesh>
  );
}

export function GarageFloor() {
  const { garage } = useTeardown();
  useSyncExternalStore(garage.subscribe, garage.getVersion);
  const layout = garage.current();
  const texture = useMemo(() => floorTexture(), []);
  useEffect(() => () => texture.dispose(), [texture]);
  const { bounds } = layout;
  const size: [number, number] = [
    bounds.x1 - bounds.x0 + 4,
    bounds.z1 - bounds.z0 + 4,
  ];
  texture.repeat.set(size[0], size[1]);
  return (
    <group>
      <mesh
        rotation={[-Math.PI / 2, 0, 0]}
        position={[
          (bounds.x0 + bounds.x1) / 2,
          -0.002,
          (bounds.z0 + bounds.z1) / 2,
        ]}
        receiveShadow
        raycast={noRaycast}
      >
        <planeGeometry args={size} />
        <meshStandardMaterial
          map={texture}
          roughness={0.55}
          metalness={0.05}
          envMapIntensity={0.35}
        />
      </mesh>
      {layout.tags.map((tag) => (
        <Tag
          key={`${tag.system}/${tag.x.toFixed(2)}/${tag.z.toFixed(2)}`}
          tag={tag}
        />
      ))}
      {layout.zones.map((zone, i) => (
        <Zone
          key={`${i}/${zone.label}/${zone.x0.toFixed(2)}/${zone.z0.toFixed(2)}`}
          zone={zone}
        />
      ))}
    </group>
  );
}
