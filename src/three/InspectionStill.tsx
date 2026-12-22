import { useEffect, useMemo, useRef, useState } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import type { OrbitControls as OrbitImpl } from "three-stdlib";
import { stillUrl } from "../data/stills.ts";

const vertex = /* glsl */ `
varying vec2 vAt;
void main() {
  vAt = position.xy;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}`;

// The still was taken with this camera, so the two agree at the same height.
// Wider than the picture, its sides melt into the live model.
const fragment = /* glsl */ `
uniform sampler2D map;
uniform float opacity, wide;
varying vec2 vAt;
void main() {
  float x = vAt.x * wide;
  float edge = wide > 1.0 ? 1.0 - smoothstep(0.86, 1.0, abs(x)) : 1.0;
  gl_FragColor = vec4(texture2D(map, vec2(x, vAt.y) * 0.5 + 0.5).rgb, opacity * edge);
  #include <colorspace_fragment>
}`;

/**
 * The same view, path traced. It fades in over the live model once the camera
 * has come to rest on an inspection view, and leaves as soon as someone takes
 * hold of the car. `view` is null whenever the car no longer matches the still.
 */
export function InspectionStill({
  car,
  view,
  nonce,
  onShown,
}: {
  car: string;
  view: string | null;
  nonce: number;
  onShown?: (shown: boolean) => void;
}) {
  const controls = useThree((s) => s.controls) as unknown as OrbitImpl | null;
  const camera = useThree((s) => s.camera);
  const size = useThree((s) => s.size);
  const invalidate = useThree((s) => s.invalidate);
  const [map, setMap] = useState<{ of: string; texture: THREE.Texture } | null>(null);
  const held = useRef(false);
  const last = useRef({ at: new THREE.Vector3(), still: 0 });
  const mesh = useRef<THREE.Mesh>(null);
  const shown = useRef(false);
  const wanted = view && `${car}-${view}`;

  useEffect(() => {
    if (!view || !wanted) return;
    let gone = false;
    new THREE.TextureLoader().load(
      stillUrl(car, view),
      (texture) => {
        if (gone) return texture.dispose();
        texture.colorSpace = THREE.SRGBColorSpace;
        texture.generateMipmaps = false;
        texture.minFilter = THREE.LinearFilter;
        setMap((before) => {
          before?.texture.dispose();
          return { of: wanted, texture };
        });
        invalidate();
      },
      undefined,
      // Without its still a view is simply the live model.
      () => {},
    );
    return () => {
      gone = true;
    };
  }, [car, view, wanted, invalidate]);

  // Choosing the view again brings the still back.
  useEffect(() => {
    held.current = false;
    last.current.still = 0;
    invalidate();
  }, [nonce, wanted, invalidate]);

  useEffect(() => {
    if (!controls) return;
    const take = () => {
      held.current = true;
      invalidate();
    };
    controls.addEventListener("start", take);
    return () => controls.removeEventListener("start", take);
  }, [controls, invalidate]);

  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: vertex,
        fragmentShader: fragment,
        uniforms: { map: { value: null }, opacity: { value: 0 }, wide: { value: 1 } },
        transparent: true,
        depthTest: false,
        depthWrite: false,
        toneMapped: false,
      }),
    [],
  );
  useEffect(() => () => material.dispose(), [material]);

  useFrame((_, dt) => {
    const u = material.uniforms;
    const l = last.current;
    l.still = l.at.distanceTo(camera.position) < 0.0002 ? l.still + 1 : 0;
    l.at.copy(camera.position);
    const ready = !!wanted && map?.of === wanted && !held.current;
    const goal = ready && l.still > 1 ? 1 : 0;
    if (map && u.map.value !== map.texture && u.opacity.value === 0) u.map.value = map.texture;
    const step = Math.min(dt, 0.05) / (goal ? 0.6 : 0.22);
    u.opacity.value = goal ? Math.min(1, u.opacity.value + step) : Math.max(0, u.opacity.value - step);
    u.wide.value = size.width / Math.max(1, size.height) / (16 / 9);
    if (mesh.current) mesh.current.visible = u.opacity.value > 0;
    if ((ready && u.opacity.value < 1) || (!ready && u.opacity.value > 0)) invalidate();
    if (shown.current !== goal > 0) {
      shown.current = goal > 0;
      onShown?.(shown.current);
    }
  });

  return (
    <mesh ref={mesh} material={material} renderOrder={25} frustumCulled={false} visible={false} raycast={() => null}>
      <planeGeometry args={[2, 2]} />
    </mesh>
  );
}
