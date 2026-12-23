/** Shader pieces for the circuit model. Kept apart from the code that fills them. */

/** The aerial photograph, sharp where this tile has its own picture. */
export const photo = /* glsl */ `
  uniform sampler2D uAll; uniform vec4 uAllBox;
  uniform sampler2D uSharp; uniform vec4 uSharpBox; uniform float uSharpOn;
  vec3 photograph(vec2 at) {
    vec3 all = texture2D(uAll, (at - uAllBox.xy) / uAllBox.zw).rgb;
    if (uSharpOn <= 0.0) return all;
    return mix(all, texture2D(uSharp, (at - uSharpBox.xy) / uSharpBox.zw).rgb, uSharpOn);
  }`;

/**
 * Close to, a photograph from the air runs out of detail. Fine grain of what
 * the colour says is there (asphalt, grass, gravel) takes over by distance.
 */
export const grain = /* glsl */ `
  uniform sampler2D uGrain; uniform float uGrainOn;
  // How much of this colour is grass (x) and how much is gravel (y); the rest is asphalt.
  vec2 groundKind(vec3 c) {
    float high = max(c.r, max(c.g, c.b)), low = min(c.r, min(c.g, c.b));
    float coloured = smoothstep(0.22, 0.42, (high - low) / (high + 0.01));
    float warm = smoothstep(1.02, 1.22, c.r / (c.g + 0.001)) * step(c.b, c.g);
    return vec2(coloured * (1.0 - warm) * step(c.b, c.g * 0.92), coloured * warm);
  }
  vec3 withGrain(vec3 c, vec2 at, float away) {
    float near = uGrainOn * (1.0 - smoothstep(25.0, 130.0, away));
    if (near <= 0.0) return c;
    vec3 fine = texture2D(uGrain, at / 2.4).rgb - 0.5, broad = texture2D(uGrain, at.yx / 9.7).rgb - 0.5;
    vec3 g = fine * 1.1 + broad * 0.8;
    vec2 kind = groundKind(c);
    float d = mix(mix(g.r * 0.55, g.b, kind.y), g.g * 1.7, kind.x);
    return c * (1.0 + near * d * 1.5);
  }`;

/**
 * Which wall tile a bay shows. The sheet's order is that of
 * tools/scenery/facades.py.
 */
export const facades = /* glsl */ `
  uniform highp sampler2DArray uWalls; uniform float uDark; uniform vec3 uSkyLight;
  flat varying int vCode; varying vec2 vBay; float wallGlow;
  float dice(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  int wallTile(int style, int storey, int storeys, float h, float own) {
    if (style == 5) return h < 0.86 ? 19 : 18;
    if (style == 7) return 23;
    // The pits: garages, a glazed floor, and the stand above them.
    if (style == 6) return storey >= storeys - 1 ? 22 : storey <= 0 ? 20 : storey == 1 ? 21 : 19;
    bool wall = storey < 0 || storey >= storeys;
    if (style == 4) return !wall && h < 0.45 ? 17 : 16;
    if (style == 2) return !wall && storey == 0 && h < 0.3 ? 11 : 7;
    if (style == 3) {
      if (wall) return 12;
      if (storey == 0) return h < 0.16 ? 14 : h < 0.3 + own * 0.3 ? 15 : 12;
      return h < 0.35 ? 13 : 12;
    }
    if (style == 1) return wall ? 0 : storey == 0 && h < 0.2 ? 10 : h < 0.6 ? 8 : 9;
    if (wall) return 0;
    int shutters = own < 0.6 ? 1 : 2;
    if (storey == 0) return h < 0.13 ? 4 : h < 0.25 ? 5 : h < 0.4 ? 6 : h < 0.72 ? shutters : 0;
    return h < 0.62 ? shutters : h < 0.72 ? 3 : 0;
  }
  vec3 wallTint(int style, float own) {
    if (style == 5 || style == 6 || style == 7) return vec3(1.0);
    if (style == 4) return vec3(0.96, 0.92, 0.84);
    if (style == 3) return own < 0.4 ? vec3(0.94, 0.95, 0.96) : own < 0.62 ? vec3(0.62, 0.66, 0.70)
      : own < 0.74 ? vec3(0.42, 0.50, 0.60) : own < 0.84 ? vec3(0.66, 0.62, 0.54) : own < 0.92 ? vec3(0.45, 0.52, 0.44) : vec3(0.52, 0.27, 0.23);
    return own < 0.35 ? vec3(1.12, 1.07, 0.98) : own < 0.6 ? vec3(1.07, 0.99, 0.86) : own < 0.8 ? vec3(1.02, 0.92, 0.77) : own < 0.92 ? vec3(1.0, 0.99, 0.97) : vec3(0.95, 0.80, 0.66);
  }
  vec3 wall(vec2 bay) {
    int style = vCode & 15, storeys = (vCode >> 4) & 15;
    float own = float(vCode >> 8) / 255.0;
    if (style == 5) bay /= vec2(6.0, 5.0);
    vec2 cell = floor(bay), at = bay - cell;
    float h = dice(cell + own * 91.7);
    int layer = wallTile(style, int(cell.y), storeys, h, own);
    vec4 c = textureGrad(uWalls, vec3(at.x, 1.0 - at.y, float(layer)), dFdx(bay) * vec2(1.0, -1.0), dFdy(bay) * vec2(1.0, -1.0));
    float someone = dice(cell * 1.7 + own * 37.0);
    wallGlow = c.a * (style == 6 ? 1.0 : step(style == 3 ? 0.72 : 0.5, someone) * (0.5 + 0.5 * someone));
    // Glass by day holds a little of the sky.
    return c.rgb * wallTint(style, own) + uSkyLight * c.a * 0.10 * (style == 6 && layer == 20 ? 0.0 : 1.0);
  }`;

/** Shared by the trees and by their shadows. */
export const treeVertex = /* glsl */ `
  attribute vec4 aPlace; attribute vec4 aSize; attribute vec4 aTint;
  uniform vec4 uTreeSize[8]; uniform vec2 uCorner; uniform float uSideOn; uniform float uGrown;
  varying vec2 vFrame; varying float vSide; varying vec3 vTone;
  varying vec3 vRight; varying vec3 vUp; varying vec3 vWay;
  vec3 treePoint(vec2 corner) {
    float seed = aPlace.w / 65535.0;
    int kind = int(aSize.z + 0.5);
    float pick = fract(seed * 7.31);
    int which = kind == 0 ? int(pick * 3.0) : kind == 1 ? 3 + int(pick * 2.0) : kind == 2 ? 5 : 6 + int(pick * 2.0);
    vec4 model = uTreeSize[which];
    float high = aSize.x * 0.2, wide = aSize.y * 0.05;
    float sy = high / model.x, sx = clamp(wide / model.y, sy * 0.62, sy * 1.75);
    vec3 foot = vec3(uCorner.x + aPlace.x * 0.01, aPlace.y * 0.01 - 100.0, uCorner.y + aPlace.z * 0.01);
    vec3 middle = foot + vec3(0.0, high * 0.5, 0.0);
    vec3 way = normalize(cameraPosition - middle);
    float lean = degrees(asin(clamp(way.y, -1.0, 1.0)));
    float turn = atan(way.x, way.z), own = seed * 6.2832;
    float away = distance(cameraPosition, middle);
    vSide = uSideOn * step(lean + seed * 8.0, 28.0) * step(away, 190.0 + seed * 50.0);
    vec2 frame; vec3 up;
    vec3 right = vec3(cos(turn), 0.0, -sin(turn));
    if (vSide > 0.5) {
      float view = mod(floor((turn - own) / 1.5708 + 0.5), 4.0);
      float i = float(which) * 4.0 + view;
      frame = vec2(mod(i, 8.0), floor(i / 8.0)) / vec2(8.0, 4.0);
      vFrame = frame + (corner * vec2(0.5, -0.5) + 0.5) / vec2(8.0, 4.0);
      up = vec3(0.0, 1.0, 0.0);
    } else {
      float l = lean + (seed - 0.5) * 16.0;
      float row = l < 24.0 ? 0.0 : l < 49.0 ? 1.0 : l < 76.0 ? 2.0 : 3.0;
      float view = row > 2.5 ? 0.0 : mod(floor((turn - own) / 1.0472 + 0.5), 6.0);
      frame = vec2(row * 6.0 + view, float(which)) / vec2(19.0, 8.0);
      vFrame = frame + (corner * vec2(0.5, -0.5) + 0.5) / vec2(19.0, 8.0);
      up = cross(way, right);
    }
    float flat_ = length(vec2(sy * up.y, sx * (1.0 - up.y)));
    vRight = right; vUp = up; vWay = way;
    vTone = aTint.rgb * 2.0;
    return middle + (right * corner.x * sx + up * corner.y * flat_) * model.z * 0.5 * uGrown;
  }`;

export const treeCover = /* glsl */ `
  uniform sampler2D uFarColour, uFarShape, uSideColour, uSideShape;
  varying vec2 vFrame; varying float vSide; varying vec3 vTone;
  varying vec3 vRight; varying vec3 vUp; varying vec3 vWay;
  vec3 treeShape() {
    vec3 s = vSide > 0.5 ? texture2D(uSideShape, vFrame).rgb : texture2D(uFarShape, vFrame).rgb;
    // Leaves average away in the smaller copies of a picture: hold their cover.
    vec2 px = fwidth(vFrame) * (vSide > 0.5 ? vec2(4096.0, 2048.0) : vec2(3040.0, 1280.0));
    s.z *= 1.0 + 0.32 * clamp(log2(max(px.x, px.y)), 0.0, 3.0);
    return s;
  }`;

/** Rails and the fence above them, from one ribbon: `vRail` is metres along and up. */
export const rails = /* glsl */ `
  varying vec3 vRail; varying float vTall;
  float line(float v, float w) { float f = fwidth(v); return smoothstep(w + f, w - f, abs(v)); }
  vec4 railColour() {
    float s = vRail.x, y = vRail.y;
    float post = line(mod(s, 4.0) - 2.0, 0.05);
    if (y < 1.02) {
      // Three beams, each a shallow W.
      float beam = mod(y - 0.06, 0.32), on = smoothstep(0.0, 0.02, beam) * smoothstep(0.31, 0.28, beam);
      float shade = 0.72 + 0.28 * cos(beam * 39.0) + 0.1 * cos(beam * 19.6);
      float dirt = 0.9 + 0.1 * sin(s * 0.7) * sin(s * 0.23);
      return vec4(mix(vec3(0.10, 0.105, 0.11), vec3(0.50, 0.52, 0.54) * shade * dirt, on), 1.0);
    }
    if (y > vTall) return vec4(0.0);
    vec2 m = vec2(s + y, s - y) * 9.0;
    float wire = max(line(fract(m.x) - 0.5, 0.055), line(fract(m.y) - 0.5, 0.055));
    float away = clamp(length(fwidth(m)) * 0.9, 0.0, 1.0);
    float cover = max(mix(wire, 0.16, away), max(post, line(fract(y * 1.0) - 0.5, 0.018)));
    return vec4(vec3(0.30, 0.31, 0.32), cover);
  }`;

/**
 * The road from the air at 20 cm a pixel, made fit for a camera a metre above
 * it. `vEdge` holds where the track ends on either side and where it has a kerb,
 * both traced from the same photograph: line and kerb are drawn, not sampled.
 */
export const asphalt = /* glsl */ `
  float band(float v, float from, float to) {
    float f = max(fwidth(v), 0.004);
    return smoothstep(from - f, from + f, v) * (1.0 - smoothstep(to - f, to + f, v));
  }
  vec3 roadSurface(vec3 c, vec3 broad, vec2 at, float away) {
    vec3 bright = vec3(0.3, 0.59, 0.11);
    float out_ = at.y < 0.0 ? -at.y - vEdge.x : at.y - vEdge.y;
    float kerb = at.y < 0.0 ? vEdge.z : vEdge.w;
    float high = max(c.r, max(c.g, c.b)), low = min(c.r, min(c.g, c.b));
    float plain = 1.0 - smoothstep(0.2, 0.4, (high - low) / (high + 0.01));
    float light = dot(c, bright), calm = dot(broad, bright);
    float tar = clamp(calm * 0.42 + light * 0.10 + 0.008, 0.02, 0.11) * (1.0 - 0.14 * exp(-at.y * at.y * 0.2));
    // Markings on the public road, seen from the air as a soft bright streak.
    float mark = smoothstep(0.05, 0.13, light - calm) * plain;
    vec3 track = mix(vec3(tar) * vec3(1.0, 0.99, 0.97), vec3(0.46), mark * 0.8);
    float on = band(out_, -40.0, 0.0);
    // The photograph's own white line bleeds past the edge: hold it back there.
    vec3 beside = mix(c, min(c, broad * 1.15), band(out_, 0.0, 1.0) * plain);
    c = mix(beside, track, on);
    float block = step(0.5, fract(at.x / 4.0));
    vec3 stripe = mix(vec3(0.62, 0.62, 0.60), vec3(0.03, 0.12, 0.34), block);
    c = mix(c, stripe * (0.86 + 0.14 * cos(out_ * 24.0) * step(away, 60.0)), band(out_, 0.02, 1.15) * smoothstep(0.35, 0.65, kerb) * 0.95);
    float wide = max(0.09, away * 0.0006);
    return mix(c, vec3(0.66, 0.66, 0.64), band(out_, -0.09 - wide, -0.09 + wide) * 0.92);
  }`;

/** Blades of grass on the verge, coloured by the photograph under them. */
export const grassVertex = /* glsl */ `
  attribute vec4 aBlade; attribute vec2 aAt; uniform sampler2D uRoad; uniform float uRoadOn; varying vec3 vGrass;
  vec3 bladePoint(vec3 corner) {
    vec3 c = textureLod(uRoad, aAt, 1.0).rgb;
    float grown = uRoadOn * groundKind(c).x;
    float away = distance(cameraPosition, aBlade.xyz);
    grown *= 1.0 - smoothstep(45.0, 75.0, away);
    float seed = fract(aBlade.w * 7.13), turn = aBlade.w * 6.2832;
    float tall = (0.09 + 0.20 * seed * seed) * step(0.35, grown) * grown * uRoadOn;
    vGrass = c * (0.62 + corner.y * 0.95) * (0.85 + 0.3 * seed);
    float wide = 0.55 + 0.5 * seed;
    vec3 p = vec3(corner.x * wide, corner.y * tall, corner.z * wide);
    p.xz = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * p.xz;
    return aBlade.xyz + p * vec3(step(0.001, tall));
  }`;
