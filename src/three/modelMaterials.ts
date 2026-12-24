import * as THREE from "three";
import { surfaces, SURFACE_GLSL } from "./surfaceDetail.ts";
import type { Surface } from "./surfaceDetail.ts";

/**
 * How each material named by the Blender kit looks in the app. Colours are the
 * real thing under white light: cast aluminium, anodised fittings, heat-tinted
 * exhaust, twill carbon under lacquer.
 */
export type Look = {
  color: string;
  metal?: number;
  rough?: number;
  coat?: number;
  coatRough?: number;
  emissive?: string;
  /** Emission by day and after dark. */
  glow?: [number, number];
  opacity?: number;
  pattern?: "twill" | "aramid" | "grille" | "cloth" | "crinkle" | "fins";
  /** Cycles of the pattern per metre. */
  scale?: number;
  bump?: number;
  shadow?: boolean;
  sheen?: number;
  /** Share of the studio's reflections it picks up; broad flat panels take less. */
  env?: number;
  /** Strength of its sheen at a glancing angle, 1 by default. */
  spec?: number;
  /** How its surface is worked, drawn in the shader (surfaceDetail.ts). */
  finish?: Surface;
};

export const looks: Record<string, Look> = {
  glass: { color: "#1b2529", rough: 0.05, opacity: 0.5, shadow: false },
  frit: { color: "#08090b", rough: 0.12, coat: 1 },
  trim: { color: "#0f1113", rough: 0.55 },
  carbon: { color: "#ffffff", rough: 0.46, coat: 0.35, coatRough: 0.12, env: 0.7, spec: 0.35, pattern: "twill", scale: 20, finish: "lacquer" },
  dark: { color: "#050607", rough: 0.95, shadow: false },
  mesh: { color: "#ffffff", metal: 0.35, rough: 0.5, pattern: "grille", scale: 60, shadow: false },
  chrome: { color: "#c9ced4", metal: 1, rough: 0.12, finish: "machined" },
  steel: { color: "#a9adb1", metal: 1, rough: 0.32, finish: "machined" },
  alloy: { color: "#c0c4c7", metal: 1, rough: 0.34, finish: "machined" },
  cast: { color: "#a6a9ab", metal: 0.85, rough: 0.56, finish: "cast" },
  magnesium: { color: "#7d7a71", metal: 0.8, rough: 0.58, finish: "cast" },
  titanium: { color: "#b3ada6", metal: 1, rough: 0.28, finish: "warm" },
  exhaust: { color: "#b9b3aa", metal: 1, rough: 0.26, finish: "hot" },
  inconel: { color: "#9d958c", metal: 1, rough: 0.36, finish: "hot" },
  gold: { color: "#b58a4a", metal: 0.95, rough: 0.3, finish: "machined" },
  foil: { color: "#cdcfd1", metal: 1, rough: 0.24, finish: "foil" },
  goldfoil: { color: "#cda866", metal: 1, rough: 0.24, finish: "foil" },
  anodised_blue: { color: "#234a9c", metal: 0.95, rough: 0.3, finish: "machined" },
  anodised_red: { color: "#9c2228", metal: 0.95, rough: 0.3, finish: "machined" },
  anodised_black: { color: "#212326", metal: 0.9, rough: 0.36, finish: "machined" },
  silicone_blue: { color: "#1b3f86", rough: 0.42, coat: 0.2, finish: "soft" },
  silicone_black: { color: "#17181a", rough: 0.45, coat: 0.2, finish: "soft" },
  rubber: { color: "#17181a", rough: 0.8, finish: "soft" },
  braid: { color: "#5d6165", metal: 0.6, rough: 0.55, pattern: "cloth", scale: 120, bump: 0.6 },
  plastic: { color: "#1b1c1f", rough: 0.42, finish: "soft" },
  heads: { color: "#86201b", rough: 0.46, finish: "crackle" },
  white: { color: "#b1b3b5", rough: 0.42, coat: 0.25, finish: "paint" },
  cage: { color: "#9a9da1", rough: 0.4, coat: 0.3, finish: "paint" },
  red: { color: "#a4211f", rough: 0.42, finish: "paint" },
  yellow: { color: "#c89a24", rough: 0.45, finish: "paint" },
  orange: { color: "#cc5a1b", rough: 0.45, finish: "paint" },
  green: { color: "#1f9a4a", rough: 0.45 },
  blue: { color: "#1f56c0", rough: 0.45 },
  wire: { color: "#26282b", rough: 0.6 },
  hv: { color: "#d9691c", rough: 0.44, finish: "soft" },
  board: { color: "#9b7748", rough: 0.85 },
  kevlar: { color: "#ffffff", rough: 0.5, coat: 0.35, coatRough: 0.25, pattern: "aramid", scale: 38 },
  fins: { color: "#4c5054", metal: 0.7, rough: 0.6, pattern: "fins", scale: 90, bump: 0.8 },
  water: { color: "#1f5fae", rough: 0.35, coat: 0.4 },
  cutface: { color: "#b3261c", rough: 0.55 },
  led_green: { color: "#0d5f1d", rough: 0.3, emissive: "#2cff5a", glow: [0.9, 1.6], shadow: false },
  led_red: { color: "#6b0d10", rough: 0.3, emissive: "#ff2a2a", glow: [0.9, 1.6], shadow: false },
  led_blue: { color: "#0e2a80", rough: 0.3, emissive: "#3a6bff", glow: [0.9, 1.6], shadow: false },
  lens: { color: "#dfe9f0", rough: 0.03, opacity: 0.16, shadow: false },
  lamp_black: { color: "#0a0b0d", metal: 0.1, rough: 0.28 },
  reflector: { color: "#e2e6ea", metal: 1, rough: 0.12 },
  lamp_front: { color: "#eaf4ff", rough: 0.2, emissive: "#d3e7ff", glow: [1.6, 6], shadow: false },
  lamp_rear: { color: "#d50f22", rough: 0.2, emissive: "#ff1428", glow: [0.9, 3.2], shadow: false },
  lens_rear: { color: "#3a0509", rough: 0.08, coat: 1 },
  amber: { color: "#f08a12", rough: 0.3, emissive: "#f08a12", glow: [0.4, 1.6] },
  sidewall: { color: "#ffffff", rough: 0.78 },
  tyre: { color: "#121315", rough: 0.92 },
  rim: { color: "#2a2c30", metal: 0.85, rough: 0.32, coat: 0.3 },
  rim_dark: { color: "#1c1e21", metal: 0.7, rough: 0.42 },
  nut: { color: "#b3202a", metal: 0.95, rough: 0.28 },
  disc: { color: "#a3a6a9", metal: 1, rough: 0.34, finish: "machined" },
  carbon_disc: { color: "#33353a", metal: 0.25, rough: 0.5 },
  bell: { color: "#24262a", metal: 0.85, rough: 0.38 },
  caliper: { color: "#96201f", metal: 0.1, rough: 0.34, coat: 0.5, finish: "paint" },
  pad: { color: "#2c2a27", rough: 0.85 },
  fabric: { color: "#1b1c1f", rough: 0.95, pattern: "cloth", scale: 80, bump: 0.5, sheen: 0.4 },
  suede: { color: "#17181b", rough: 1, sheen: 0.7 },
  belt: { color: "#a01a22", rough: 0.85, pattern: "cloth", scale: 90, bump: 0.5 },
  screen: { color: "#ffffff", rough: 0.2, coat: 0.6, emissive: "#ffffff", glow: [0.7, 1.1], shadow: false },
  /** The small second screen beside a mirror, standing by. */
  repeater: { color: "#3a3010", rough: 0.2, coat: 0.6, emissive: "#c79a26", glow: [0.14, 0.2], shadow: false },
};

function canvas(size: number, draw: (c: CanvasRenderingContext2D, n: number) => void) {
  const el = document.createElement("canvas");
  el.width = el.height = size;
  draw(el.getContext("2d")!, size);
  const texture = new THREE.CanvasTexture(el);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.anisotropy = 8;
  return texture;
}

/** A repeatable random sequence, so textures are the same on every visit. */
function noise(seed: number) {
  let s = seed;
  return () => {
    s = (s * 16807) % 2147483647;
    return s / 2147483647;
  };
}

type Pattern = { map?: THREE.Texture; bump?: THREE.Texture };
const patterns = new Map<string, Pattern>();

function pattern(kind: NonNullable<Look["pattern"]>): Pattern {
  const known = patterns.get(kind);
  if (known) return known;
  let made: Pattern;
  if (kind === "twill" || kind === "aramid") {
    // 2 x 2 twill: each tow passes over two and under two, one step on per row.
    const map = canvas(256, (c, n) => {
      const cells = 8,
        w = n / cells;
      for (let y = 0; y < cells; y++)
        for (let x = 0; x < cells; x++) {
          const warp = (x + y) % 4 < 2;
          const g = warp
            ? c.createLinearGradient(x * w, 0, (x + 1) * w, 0)
            : c.createLinearGradient(0, y * w, 0, (y + 1) * w);
          // Aramid is woven in with the carbon, as in a crash-tested tank skin.
          const [edge, mid] = warp
            ? kind === "aramid" ? ["#54421f", "#846a3a"] : ["#1c1d1e", "#3b3c3f"]
            : ["#0c0d0e", "#1c1d1e"];
          g.addColorStop(0, edge);
          g.addColorStop(0.5, mid);
          g.addColorStop(1, edge);
          c.fillStyle = g;
          c.fillRect(x * w, y * w, w, w);
        }
    });
    map.colorSpace = THREE.SRGBColorSpace;
    made = { map };
  } else if (kind === "grille") {
    // Woven wire over a dark duct.
    const map = canvas(64, (c, n) => {
      c.fillStyle = "#030405";
      c.fillRect(0, 0, n, n);
      c.lineWidth = n * 0.2;
      for (const [x0, y0, x1, y1] of [
        [0, n / 2, n, n / 2],
        [n / 2, 0, n / 2, n],
      ]) {
        const g = c.createLinearGradient(x0 ? x0 - 7 : 0, y0 ? y0 - 7 : 0, x0 ? x0 + 7 : 0, y0 ? y0 + 7 : 0);
        g.addColorStop(0, "#101214");
        g.addColorStop(0.5, "#4a4f55");
        g.addColorStop(1, "#101214");
        c.strokeStyle = g;
        c.beginPath();
        c.moveTo(x0, y0);
        c.lineTo(x1, y1);
        c.stroke();
      }
    });
    map.colorSpace = THREE.SRGBColorSpace;
    made = { map };
  } else if (kind === "fins") {
    // Louvred fins between the tubes of a radiator core.
    made = {
      bump: canvas(64, (c, n) => {
        for (let x = 0; x < n; x += 8) {
          const g = c.createLinearGradient(x, 0, x + 8, 0);
          g.addColorStop(0, "#202020");
          g.addColorStop(0.5, "#f0f0f0");
          g.addColorStop(1, "#202020");
          c.fillStyle = g;
          c.fillRect(x, 0, 8, n);
        }
      }),
    };
  } else if (kind === "cloth") {
    made = {
      bump: canvas(64, (c, n) => {
        c.fillStyle = "#808080";
        c.fillRect(0, 0, n, n);
        const w = n / 8;
        for (let y = 0; y < 8; y++)
          for (let x = 0; x < 8; x++) {
            c.fillStyle = (x + y) % 2 ? "#b8b8b8" : "#505050";
            c.fillRect(x * w + 1, y * w + 1, w - 2, w - 2);
          }
      }),
    };
  } else {
    made = {
      bump: canvas(256, (c, n) => {
        const r = noise(11);
        c.fillStyle = "#808080";
        c.fillRect(0, 0, n, n);
        for (let i = 0; i < 900; i++) {
          const x = r() * n,
            y = r() * n,
            s = 4 + r() * 26;
          const g = c.createRadialGradient(x, y, 0, x, y, s);
          const tone = r() > 0.5 ? 255 : 0;
          g.addColorStop(0, `rgba(${tone},${tone},${tone},0.16)`);
          g.addColorStop(1, `rgba(${tone},${tone},${tone},0)`);
          c.fillStyle = g;
          for (const dx of [-n, 0, n]) for (const dy of [-n, 0, n]) {
            c.setTransform(1, 0, 0, 1, dx, dy);
            c.fillRect(x - s, y - s, s * 2, s * 2);
          }
        }
        c.setTransform(1, 0, 0, 1, 0, 0);
      }),
    };
  }
  patterns.set(kind, made);
  return made;
}

/** Pattern textures at a look's scale. Clones share the image, so are cheap. */
export function patternFor(look: Look): Pattern {
  if (!look.pattern) return {};
  const source = pattern(look.pattern);
  const key = `${look.pattern}@${look.scale ?? 1}`;
  const known = patterns.get(key);
  if (known) return known;
  const scaled: Pattern = {};
  for (const slot of ["map", "bump"] as const) {
    const texture = source[slot];
    if (!texture) continue;
    const copy = texture.clone();
    // The twill canvas holds two repeats of the weave.
    copy.repeat.setScalar(look.scale ?? 1);
    copy.needsUpdate = true;
    scaled[slot] = copy;
  }
  patterns.set(key, scaled);
  return scaled;
}

/**
 * Uses the occlusion baked into the model: it dims ambient light and
 * reflections in creases and cavities, which image-based lighting alone
 * leaves glowing. `inside` darkens the back of thin bodywork to bare carbon.
 */
export function bakedOcclusion(inside = false, surface?: Surface) {
  const worked = surface && surfaces[surface];
  const patch = (shader: { vertexShader: string; fragmentShader: string }) => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nattribute float _ao;\nvarying float vBaked;\nvarying vec3 vPlace;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvBaked = _ao;\nvPlace = position;");
    if (worked)
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", `#include <common>\nvarying vec3 vPlace;\n${SURFACE_GLSL}`)
        // The colour is worked out once the baked shade is known; the rest follows from it.
        .replace("#include <metalnessmap_fragment>", `#include <metalnessmap_fragment>\n${worked.colour}`)
        .replace("#include <normal_fragment_maps>", `#include <normal_fragment_maps>\n${worked.relief}`);
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying float vBaked;")
      .replace(
        "#include <color_fragment>",
        inside
          ? "#include <color_fragment>\nif (!gl_FrontFacing) diffuseColor.rgb = vec3(0.011, 0.012, 0.013);"
          : "#include <color_fragment>",
      )
      .replace(
        "#include <aomap_fragment>",
        `#include <aomap_fragment>
        reflectedLight.indirectDiffuse *= vBaked;
        reflectedLight.directDiffuse *= mix(0.45, 1.0, vBaked);
        float bakedSpecular = computeSpecularOcclusion(saturate(dot(geometryNormal, geometryViewDir)), vBaked, material.roughness);
        reflectedLight.indirectSpecular *= bakedSpecular;
        #ifdef USE_CLEARCOAT
          clearcoatSpecularIndirect *= bakedSpecular;
        #endif`,
      );
  };
  return { onBeforeCompile: patch, customProgramCacheKey: () => `baked-${inside}-${surface ?? ""}` };
}

/**
 * Bodywork seen through: nearly clear face on, solid where it turns away, so
 * the car keeps its outline without tinting everything under it.
 */
export const ghostShell = {
  onBeforeCompile(shader: { vertexShader: string; fragmentShader: string }) {
    shader.fragmentShader = shader.fragmentShader.replace(
      "#include <normal_fragment_maps>",
      `#include <normal_fragment_maps>
      diffuseColor.a *= mix(0.16, 3.4, pow(1.0 - abs(dot(normalize(normal), normalize(vViewPosition))), 2.4));`,
    );
  },
  customProgramCacheKey: () => "ghost-shell",
};

const worked = new Map<string, ReturnType<typeof bakedOcclusion>>();

/** The shader changes for a look: baked shade, and how its surface is worked. */
export function surfaceOf(look: Look) {
  const key = look.finish ?? "";
  let made = worked.get(key);
  if (!made) worked.set(key, (made = bakedOcclusion(false, look.finish)));
  return made;
}

export const occludedShell = bakedOcclusion(true);
