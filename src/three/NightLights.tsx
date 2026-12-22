import { useEffect, useMemo } from "react";
import * as THREE from "three";
import type { Body } from "./body.ts";
import type { CarMesh } from "./carGlb.ts";
import { modelLamps } from "./ModelledCar.tsx";
import { useView } from "./primitives.tsx";

function glowTexture(draw: (c: CanvasRenderingContext2D, size: number) => void) {
  const size = 256;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  draw(canvas.getContext("2d")!, size);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

const noRaycast = () => null;

/**
 * At night the lamps actually light the scene: a flare at each headlight, two
 * beams thrown along the ground ahead, and a red wash behind the tail.
 */
export function NightLights({ body, mesh }: { body: Body; mesh: CarMesh | null }) {
  const anchors = useMemo(() => (mesh ? modelLamps(mesh) : null), [mesh]);
  const view = useView();
  const on =
    view.night &&
    !view.xray &&
    !view.bodyRemoved &&
    !view.inspection &&
    (view.exploded ?? 0) < 0.02;
  const textures = useMemo(() => {
    if (!on) return null;
    const flare = glowTexture((c, n) => {
      const g = c.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
      g.addColorStop(0, "rgba(255,255,255,1)");
      g.addColorStop(0.12, "rgba(225,238,255,0.85)");
      g.addColorStop(0.4, "rgba(150,190,255,0.16)");
      g.addColorStop(1, "rgba(120,160,255,0)");
      c.fillStyle = g;
      c.fillRect(0, 0, n, n);
    });
    // Canvas x runs away from the car; the beam widens and fades with distance.
    const beam = glowTexture((c, n) => {
      const g = c.createLinearGradient(0, 0, n, 0);
      g.addColorStop(0, "rgba(235,242,255,0.9)");
      g.addColorStop(0.25, "rgba(215,228,255,0.42)");
      g.addColorStop(1, "rgba(200,220,255,0)");
      c.fillStyle = g;
      c.beginPath();
      c.moveTo(0, n * 0.42);
      c.lineTo(n, n * 0.04);
      c.lineTo(n, n * 0.96);
      c.lineTo(0, n * 0.58);
      c.closePath();
      c.filter = "blur(14px)";
      c.fill();
    });
    const wash = glowTexture((c, n) => {
      const g = c.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
      g.addColorStop(0, "rgba(255,40,60,0.75)");
      g.addColorStop(0.5, "rgba(255,20,40,0.2)");
      g.addColorStop(1, "rgba(255,0,30,0)");
      c.fillStyle = g;
      c.fillRect(0, 0, n, n);
    });
    return { flare, beam, wash };
  }, [on]);
  useEffect(
    () => () => {
      if (textures) Object.values(textures).forEach((t) => t.dispose());
    },
    [textures],
  );
  if (!on || !textures) return null;
  const L = body.spec.length;
  const reach = 7.5;
  return (
    <group>
      {[1, -1].map((side) => {
        const lamp =
          anchors?.front?.clone().multiply(new THREE.Vector3(1, 1, side)).add(new THREE.Vector3(0.03, 0, 0)) ??
          body.surfaceAt(0.068, 0.58, side, 0.03);
        return (
          <group key={side}>
            <sprite position={lamp} scale={[0.62, 0.62, 1]} raycast={noRaycast}>
              <spriteMaterial
                map={textures.flare}
                blending={THREE.AdditiveBlending}
                depthWrite={false}
                toneMapped={false}
                transparent
              />
            </sprite>
            <mesh
              position={[L / 2 + reach / 2 - 0.35, 0.006, lamp.z * 0.92]}
              rotation={[-Math.PI / 2, 0, 0]}
              raycast={noRaycast}
            >
              <planeGeometry args={[reach, 3.4]} />
              <meshBasicMaterial
                map={textures.beam}
                blending={THREE.AdditiveBlending}
                depthWrite={false}
                toneMapped={false}
                transparent
                opacity={0.5}
              />
            </mesh>
          </group>
        );
      })}
      {[1, -1].map((side) => (
        <sprite
          key={side}
          position={
            anchors?.rear
              ? [-L / 2 - 0.03, anchors.rear.y, side * anchors.rear.z]
              : [
                  -L / 2 - 0.03,
                  body.topAt(1) - 0.1,
                  side * Math.min(body.spec.width * 0.34, body.halfWidthAt(1) * 0.8),
                ]
          }
          scale={[0.5, 0.5, 1]}
          raycast={noRaycast}
        >
          <spriteMaterial
            map={textures.wash}
            blending={THREE.AdditiveBlending}
            depthWrite={false}
            toneMapped={false}
            transparent
          />
        </sprite>
      ))}
      <mesh
        position={[-L / 2 - 0.9, 0.006, 0]}
        rotation={[-Math.PI / 2, 0, 0]}
        raycast={noRaycast}
      >
        <planeGeometry args={[3.2, 3]} />
        <meshBasicMaterial
          map={textures.wash}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
          toneMapped={false}
          transparent
          opacity={0.55}
        />
      </mesh>
    </group>
  );
}

