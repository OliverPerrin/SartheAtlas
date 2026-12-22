/**
 * What gives a machine's surfaces away as real: sand grain in a casting, tool
 * lines on turned metal, heat colours along an exhaust, oil and dust where a
 * cloth never reaches. Parts have no texture coordinates, so all of it is
 * worked out in the shader from the place on the car. Fine grain fades out
 * before it gets smaller than a pixel.
 *
 * tools/blender/kit/finish.py holds the path-traced versions of the same.
 */
export type Surface = "cast" | "machined" | "hot" | "warm" | "foil" | "crackle" | "soft" | "paint" | "lacquer";

export const SURFACE_GLSL = /* glsl */ `
float cell(vec3 p) {
  p = fract(p * 0.1031);
  p += dot(p, p.zyx + 31.32);
  return fract((p.x + p.y) * p.z);
}
float lump(vec3 p) {
  vec3 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(mix(cell(i), cell(i + vec3(1, 0, 0)), f.x), mix(cell(i + vec3(0, 1, 0)), cell(i + vec3(1, 1, 0)), f.x), f.y),
    mix(mix(cell(i + vec3(0, 0, 1)), cell(i + vec3(1, 0, 1)), f.x), mix(cell(i + vec3(0, 1, 1)), cell(i + vec3(1, 1, 1)), f.x), f.y),
    f.z);
}
float lumps(vec3 p) {
  return lump(p) * 0.55 + lump(p * 2.13 + 7.1) * 0.29 + lump(p * 4.37 + 3.7) * 0.16;
}
/* Scattered points: distances to the nearest two, and a number for the nearest. */
vec3 facets(vec3 p) {
  vec3 i = floor(p), f = fract(p);
  vec3 d = vec3(8.0, 8.0, 0.0);
  for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) for (int z = -1; z <= 1; z++) {
    vec3 g = i + vec3(x, y, z);
    vec3 o = vec3(cell(g), cell(g + 17.3), cell(g + 41.9)) + g - i - f;
    float q = dot(o, o);
    d = q < d.x ? vec3(q, d.x, cell(g + 77.7)) : vec3(d.x, min(d.y, q), d.z);
  }
  return vec3(sqrt(d.xy), d.z);
}
/* Creased sheet: sharp folds between soft swells, and which way they lean. */
float folds(vec3 p) {
  return abs(lump(p) * 2.0 - 1.0) + 0.45 * abs(lump(p * 2.6 + 4.0) * 2.0 - 1.0);
}
vec3 crumple(vec3 n, vec3 p, float by) {
  float h = folds(p);
  vec3 lean = vec3(folds(p + vec3(0.09, 0.0, 0.0)), folds(p + vec3(0.0, 0.09, 0.0)), folds(p + vec3(0.0, 0.0, 0.09))) - h;
  return normalize(n - lean / 0.09 * by);
}
/* 1 while a pattern with this many cycles a metre can still be drawn. */
float drawn(float scale) {
  return 1.0 - smoothstep(0.22, 0.75, length(fwidth(vPlace)) * scale);
}
vec3 relief(vec3 n, float h, float face) {
  vec3 sx = dFdx(-vViewPosition), sy = dFdy(-vViewPosition);
  vec3 r1 = cross(sy, n), r2 = cross(n, sx);
  float det = dot(sx, r1) * face;
  return normalize(abs(det) * n - sign(det) * (dFdx(h) * r1 + dFdy(h) * r2));
}
/* Old oil and dust, thickest in the baked shade. */
float grime(float amount) {
  return clamp((0.92 - vBaked) * 1.5, 0.0, 1.0) * mix(0.35, 1.0, lumps(vPlace * 34.0)) * amount;
}
vec3 heat(float t, vec3 bare) {
  vec3 c = mix(bare, vec3(0.50, 0.41, 0.27), smoothstep(0.36, 0.44, t));
  c = mix(c, vec3(0.34, 0.23, 0.155), smoothstep(0.44, 0.49, t));
  c = mix(c, vec3(0.215, 0.155, 0.17), smoothstep(0.49, 0.525, t));
  c = mix(c, vec3(0.155, 0.185, 0.25), smoothstep(0.525, 0.56, t));
  c = mix(c, vec3(0.31, 0.305, 0.30), smoothstep(0.56, 0.62, t));
  return mix(c, bare * 0.72, smoothstep(0.64, 0.76, t));
}
`;

const DIRT = "vec3(0.030, 0.024, 0.018)";

/** GLSL for each surface: `colour` may change diffuseColor, roughnessFactor and
 * metalnessFactor; `relief` the normal. */
export const surfaces: Record<Surface, { colour: string; relief: string }> = {
  cast: {
    colour: /* glsl */ `
      float patchy = smoothstep(0.3, 0.7, lumps(vPlace * 11.0));
      float dirty = grime(0.85);
      diffuseColor.rgb *= mix(0.72, 1.14, patchy) * mix(1.0, 0.86 + 0.28 * lump(vPlace * 640.0), drawn(640.0));
      diffuseColor.rgb = mix(diffuseColor.rgb, ${DIRT}, dirty);
      roughnessFactor = clamp(roughnessFactor + 0.08 - patchy * 0.12 + dirty * 0.25, 0.05, 1.0);
      metalnessFactor *= 1.0 - dirty * 0.7;`,
    relief: /* glsl */ `
      normal = relief(normal, lumps(vPlace * 130.0) * 0.0016 * drawn(260.0) + lump(vPlace * 700.0) * 0.0005 * drawn(700.0), faceDirection);`,
  },
  machined: {
    colour: /* glsl */ `
      float patchy = smoothstep(0.3, 0.72, lumps(vPlace * 26.0));
      float dirty = grime(0.6);
      float lines = lump(vPlace * vec3(60.0, 1700.0, 1700.0)) - 0.5;
      diffuseColor.rgb = mix(diffuseColor.rgb * mix(0.86, 1.04, patchy), ${DIRT}, dirty);
      roughnessFactor = clamp(roughnessFactor + patchy * 0.1 + dirty * 0.3 + lines * 0.24 * drawn(1700.0), 0.05, 1.0);
      metalnessFactor *= 1.0 - dirty * 0.7;`,
    relief: "",
  },
  hot: {
    colour: /* glsl */ `
      float cooked = lumps(vPlace * 7.5) * 0.88 + lump(vPlace * 80.0) * 0.12;
      float dirty = grime(0.5);
      diffuseColor.rgb = mix(heat(cooked, diffuseColor.rgb), vec3(0.05, 0.035, 0.025), dirty);
      roughnessFactor = clamp(roughnessFactor + 0.2 * smoothstep(0.35, 0.75, lumps(vPlace * 40.0)) - 0.04, 0.05, 1.0);`,
    relief: "",
  },
  warm: {
    colour: /* glsl */ `
      float cooked = lumps(vPlace * 7.5) * 0.88 + lump(vPlace * 80.0) * 0.12;
      diffuseColor.rgb = mix(mix(diffuseColor.rgb, heat(cooked, diffuseColor.rgb), 0.4), ${DIRT}, grime(0.5));
      roughnessFactor = clamp(roughnessFactor + 0.16 * lumps(vPlace * 40.0) - 0.05, 0.05, 1.0);`,
    relief: "",
  },
  foil: {
    colour: /* glsl */ `
      diffuseColor.rgb = mix(diffuseColor.rgb * mix(0.72, 1.05, lumps(vPlace * 22.0)), vec3(0.09, 0.055, 0.03), grime(0.55));
      roughnessFactor = clamp(roughnessFactor + 0.16 * (lump(vPlace * 260.0) - 0.4), 0.05, 1.0);`,
    relief: /* glsl */ `
      normal = crumple(normal, vPlace * 46.0, 0.2);
      normal = crumple(normal, vPlace * 150.0, 0.1 * drawn(150.0));`,
  },
  crackle: {
    colour: /* glsl */ `
      vec3 near = facets(vPlace * 330.0);
      float ridge = mix(0.8, smoothstep(0.0, 0.22, near.y - near.x), drawn(330.0));
      float dirty = grime(0.6);
      diffuseColor.rgb = mix(diffuseColor.rgb * mix(0.3, 1.0, ridge) * mix(0.8, 1.1, lumps(vPlace * 18.0)), ${DIRT}, dirty);
      roughnessFactor = clamp(roughnessFactor + dirty * 0.3, 0.05, 1.0);`,
    relief: /* glsl */ `
      normal = relief(normal, ridge * 0.0006, faceDirection);`,
  },
  soft: {
    colour: /* glsl */ `
      vec3 upward = normalize(cross(dFdx(vPlace), dFdy(vPlace)));
      float dust = smoothstep(0.25, 0.95, abs(upward.y)) * smoothstep(0.3, 0.7, lumps(vPlace * 18.0)) * vBaked;
      diffuseColor.rgb = mix(diffuseColor.rgb * mix(0.75, 1.2, lumps(vPlace * 24.0)), vec3(0.42, 0.39, 0.34), dust * 0.05);
      roughnessFactor = clamp(roughnessFactor + 0.16 * (lumps(vPlace * 90.0) - 0.3), 0.05, 1.0);`,
    relief: "",
  },
  paint: {
    colour: /* glsl */ `
      float dirty = grime(0.6);
      diffuseColor.rgb = mix(diffuseColor.rgb * mix(0.9, 1.03, lumps(vPlace * 8.0)), vec3(0.05, 0.042, 0.034), dirty);
      roughnessFactor = clamp(roughnessFactor + dirty * 0.25 + 0.08 * lumps(vPlace * 24.0), 0.05, 1.0);`,
    relief: /* glsl */ `
      normal = relief(normal, lump(vPlace * 300.0) * 0.00006 * drawn(300.0), faceDirection);`,
  },
  lacquer: {
    colour: /* glsl */ `
      diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.30, 0.27, 0.23), smoothstep(0.42, 0.8, lumps(vPlace * 5.0)) * 0.03 + grime(0.05));
      roughnessFactor = clamp(roughnessFactor + 0.14 * (lumps(vPlace * 16.0) - 0.4), 0.05, 1.0);`,
    relief: "",
  },
};
