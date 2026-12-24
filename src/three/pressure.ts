import { createContext } from "react";
import * as THREE from "three";
import { pressureSize } from "./aeroField.ts";
import type { AirStudy } from "./aeroField.ts";

export const PressureContext = createContext<THREE.MeshStandardMaterial | null>(null);

export function pressureMaterial(study: AirStudy) {
  const volume = new THREE.Data3DTexture(study.pressure, ...pressureSize);
  volume.format = THREE.RedFormat;
  volume.minFilter = volume.magFilter = THREE.LinearFilter;
  volume.unpackAlignment = 1;
  volume.needsUpdate = true;
  const material = new THREE.MeshStandardMaterial({ roughness: 0.45, side: THREE.DoubleSide });
  material.customProgramCacheKey = () => "tunnel-pressure";
  material.onBeforeCompile = (shader) => {
    shader.uniforms.airPressure = { value: volume };
    shader.vertexShader =
      "attribute float _ao; varying float shade; varying vec3 skin;\n" +
      shader.vertexShader.replace(
        "#include <begin_vertex>",
        `#include <begin_vertex>
       shade = mix(.48, 1., _ao);
       skin = (modelMatrix * vec4(position + .026 * normal, 1.)).xyz;`,
      );
    shader.fragmentShader =
      "varying float shade; varying vec3 skin; uniform highp sampler3D airPressure;\n" +
      shader.fragmentShader.replace(
        "#include <color_fragment>",
        `
        vec3 uvw = vec3(skin.x / 5.5 + .5, skin.y / 1.6, abs(skin.z) / 1.25);
        float cp = (texture(airPressure, uvw).r * 255. - 128.) / 80.;
        vec3 neutral = vec3(.51,.53,.52);
        vec3 low = mix(vec3(.06,.49,.72), vec3(.016,.046,.25), smoothstep(.31,.93,-cp));
        vec3 high = mix(vec3(.84,.49,.17),vec3(.94,.25,.046),smoothstep(.45,1.35,cp));
        diffuseColor.rgb = shade * mix(neutral, cp < 0. ? low : high, smoothstep(.0,.41,abs(cp)));
        totalEmissiveRadiance = .2 * diffuseColor.rgb;
      `,
      );
  };
  material.addEventListener("dispose", () => volume.dispose());
  return material;
}
