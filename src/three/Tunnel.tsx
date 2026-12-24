import { useEffect, useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import type { AirStudy, Streamline } from "./aeroField.ts";

function ribbonGeometry(lines: Streamline[], compact: boolean) {
  const vertices: number[] = [];
  const tangent: number[] = [];
  const smoke: number[] = [];
  const indices: number[] = [];
  // Thin the rake in pairs, retaining the jets aimed at the wing and wheels.
  let lane = 0;
  let previous: Float32Array | undefined;
  for (const line of lines) {
    const { points, time, kind } = line;
    if (previous !== time) lane++;
    previous = time;
    const fine = kind === "tip" || kind === "wheel" || kind === "inlet";
    if (kind === "over" && lane % (compact ? 3 : 2) !== 1) continue;
    if (kind !== "over" && (compact || kind === "side" || kind === "inlet") && lane % 2 === 0) continue;
    const phase = lane * 2.39996 + (points[2] < 0 ? 1.3 : 0);
    const n = time.length;
    for (let j = 0; j < n; j++) {
      const a = Math.max(0, j - 1) * 3;
      const b = Math.min(n - 1, j + 1) * 3;
      const k = vertices.length / 3;
      const fade = Math.min(1, j / 9, (n - 1 - j) / 12);
      for (const side of [-1, 1]) {
        for (let axis = 0; axis < 3; axis++) {
          vertices.push(points[3 * j + axis]);
          tangent.push(points[b + axis] - points[a + axis]);
        }
        smoke.push(side, time[j], phase, fade * (fine ? 0.7 : 1));
      }
      if (j) indices.push(k - 2, k - 1, k, k, k - 1, k + 1);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(vertices, 3));
  geometry.setAttribute("axis", new THREE.Float32BufferAttribute(tangent, 3));
  geometry.setAttribute("jet", new THREE.Float32BufferAttribute(smoke, 4));
  geometry.setIndex(indices);
  return geometry;
}

// A single draw. Time is integrated along the streamline at bake-file load,
// so all the GPU moves each frame is a scalar, even in the slower wake.
export function Smoke({ study, compact, animate }: { study: AirStudy; compact: boolean; animate: boolean }) {
  const instance = useRef<THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>>(null);
  const invalidate = useThree((s) => s.invalidate);
  const geometry = useMemo(() => ribbonGeometry(study.lines, compact), [study, compact]);
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        lights: true,
        uniforms: {
          ...THREE.UniformsUtils.clone(THREE.UniformsLib.lights),
          elapsed: { value: 0 },
        },
        transparent: true,
        side: THREE.DoubleSide,
        forceSinglePass: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        vertexShader: `
      attribute vec3 axis;
      attribute vec4 jet;
      varying vec4 plume;
      varying vec3 along;
      uniform float elapsed;
      void main(){
        vec4 eye = modelViewMatrix * vec4(position, 1.);
        along = normalize(mat3(modelViewMatrix) * axis);
        vec3 across = normalize(cross(along, normalize(-eye.xyz)) + vec3(1.e-6));
        float wake = smoothstep(2., 5., -position.x);
        float travel = jet.y - elapsed;
        float width = (.042 + .075 * wake) * (1. + .12 * sin(5.*travel + jet.z));
        eye.xyz += across * jet.x * width;
        plume = vec4(jet.x, travel, jet.z, jet.w * (1. - .83 * wake));
        gl_Position = projectionMatrix * eye;
      }`,
        fragmentShader: `
      #include <common>
      #include <lights_pars_begin>
      varying vec4 plume;
      varying vec3 along;
      void main(){
        float s = plume.x;
        float t = plume.y;
        float phase = plume.z;
        float density = .61 + .23 * sin(2.8*t + phase) + .14 * sin(5.7*t - phase)
                           + .08 * sin(14.*t + phase + 2.*s);
        float cloud = exp(-5.*s*s) + .52 * exp(-28.*s*s);
        vec3 light = vec3(.38,.46,.52);
        #if NUM_DIR_LIGHTS > 0
          for(int i=0; i<NUM_DIR_LIGHTS; ++i){
            float angle = dot(along,directionalLights[i].direction);
            light += directionalLights[i].color * (.065 + .045*angle*angle);
          }
        #endif
        gl_FragColor = vec4(light, .19 * cloud * density * plume.w);
        #include <colorspace_fragment>
      }`,
      }),
    [],
  );
  useEffect(() => () => geometry.dispose(), [geometry]);
  useEffect(() => () => material.dispose(), [material]);
  useFrame((_, dt) => {
    if (!animate || document.hidden || !instance.current) return;
    instance.current.material.uniforms.elapsed.value += Math.min(dt, 0.05) * 1.85;
    invalidate();
  });
  return (
    <mesh ref={instance} geometry={geometry} material={material} raycast={() => null} renderOrder={20} />
  );
}
