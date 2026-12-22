import { useEffect, useRef, useState } from "react";
import { onRaceHour, raceHour } from "../data/racePhase.ts";
import { clamp, mix, skyAt, smooth, toLinear } from "../data/sky.ts";
import type { RGB } from "../data/sky.ts";

/**
 * One picture of the circuit in the light of any hour.
 *
 * tools/hero renders the same frame once per light: open sky, the glow left
 * and right, the sun in eight places, the cars' lamps and the floodlights.
 * Light adds up, so this mixes them for the hour and draws the sky behind.
 */
type Frame = {
  name: "wide" | "tall";
  width: number;
  height: number;
  /** Camera, in degrees. */
  yaw: number;
  pitch: number;
  fovX: number;
  fovY: number;
  /** The point kept in view when the frame is cropped. */
  focus: [number, number];
};
const frames: Record<Frame["name"], Frame> = {
  wide: { name: "wide", width: 2048, height: 1152, yaw: 1.5, pitch: 2.7, fovX: 56, fovY: 33.29, focus: [0.62, 0.62] },
  tall: { name: "tall", width: 972, height: 1728, yaw: 7.5, pitch: 6.5, fovX: 45.94, fovY: 74, focus: [0.5, 0.6] },
};
const frameFor = (width: number, height: number) =>
  width / height > 0.95 ? frames.wide : frames.tall;

const base = `${import.meta.env.BASE_URL}hero/`;
export const heroPoster = (phase: string, frame: "wide" | "tall") =>
  `${base}${frame}-${phase}.avif`;

/** The sun renders, by race hour. The last is the first again. */
const suns: [number, string][] = [
  [0, "sun1600"],
  [2.5, "sun1830"],
  [4.25, "sun2015"],
  [5.5, "sun2130"],
  [14.333, "sun0620"],
  [15.5, "sun0730"],
  [18, "sun1000"],
  [21.833, "sun1350"],
  [24, "sun1600"],
];
/** The sun's bearing in the picture, by race hour. It sets through the wheel and
 * rises over the bridge; in between it passes just under the horizon ahead,
 * which is why a June night there never goes quite black. */
const bearings: [number, number][] = [
  [0, -138], [2.5, -100], [4.25, -46], [5, -21], [5.5, -15.5], [6.05, -12],
  [14, -5], [15, -1.5], [15.3, 6], [15.9, 56], [18, 108], [21.833, 165], [24, 222],
];
function along(keys: [number, number][], x: number) {
  let i = 1;
  while (i < keys.length - 1 && keys[i][0] < x) i++;
  const [a, from] = keys[i - 1],
    [b, to] = keys[i];
  return mix(from, to, clamp((x - a) / (b - a)));
}
const RAD = Math.PI / 180;
const towards = (bearing: number, height: number): RGB => [
  Math.sin(bearing * RAD) * Math.cos(height * RAD),
  Math.sin(height * RAD),
  Math.cos(bearing * RAD) * Math.cos(height * RAD),
];
const scale = (c: RGB, k: number): RGB => [c[0] * k, c[1] * k, c[2] * k];

/** Renders are stored with this much headroom above white. */
const HEADROOM: Record<string, number> = { dome: 1, west: 1, east: 1, lamps: 6, track: 6 };

export function lightAt(race: number) {
  const sky = skyAt(race);
  const h = sky.height;
  const early = race > 10 && race < 22;
  const zenith = toLinear(sky.zenith),
    horizon = toLinear(sky.horizon),
    glow = toLinear(sky.glow);
  const day = smooth(-6, 14, h);
  const mixes: Record<string, RGB> = {};
  const add = (name: string, c: RGB) => {
    const now = mixes[name];
    mixes[name] = now ? [now[0] + c[0], now[1] + c[1], now[2] + c[2]] : c;
  };
  // The open sky lights everything a little, in its own colour.
  const open: RGB = [
    zenith[0] * 0.55 + horizon[0] * 0.45,
    zenith[1] * 0.55 + horizon[1] * 0.45,
    zenith[2] * 0.55 + horizon[2] * 0.45,
  ];
  add("dome", scale(open, mix(0.9, 1.0, day)));
  // Afterglow, on the side the sun went down or will come up.
  const after = smooth(-11, -2, h) * (1 - smooth(7, 20, h));
  if (after > 0.004) add(early ? "east" : "west", scale(glow, after * 0.85));
  // Direct sun, redder the lower it stands.
  const direct = smooth(-0.9, 9, h);
  if (direct > 0.003) {
    const warm = smooth(0, 24, h);
    const colour: RGB = early
      ? [1.5, mix(0.62, 1.42, warm), mix(0.36, 1.28, warm)]
      : [1.6, mix(0.52, 1.42, warm), mix(0.18, 1.24, warm)];
    let i = 1;
    while (i < suns.length - 1 && suns[i][0] < race) i++;
    const k = clamp((race - suns[i - 1][0]) / (suns[i][0] - suns[i - 1][0]));
    const night = suns[i - 1][1] === "sun2130";
    // Across the night the two low suns do not mix: each belongs to its end.
    const share = night ? (race < 10 ? 0 : 1) : k * k * (3 - 2 * k);
    if (share < 0.998) add(suns[i - 1][1], scale(colour, direct * (1 - share) * 0.95));
    if (share > 0.002) add(suns[i][1], scale(colour, direct * share * 0.95));
  }
  const dark = 1 - smooth(-7, 1, h);
  const moon = 1 - smooth(-9, -3, h);
  if (moon > 0.003) add("sun1830", scale([0.36, 0.52, 1], moon * 0.03));
  const lamps = mix(0.045, 0.6, 1 - smooth(-4, 9, h));
  add("lamps", scale([1, 0.98, 0.95], lamps));
  const track = 1 - smooth(-4.5, 1.5, h);
  if (track > 0.003) add("track", scale([1, 0.93, 0.82], track * 0.8));
  const at = along(bearings, race);
  return {
    mixes,
    zenith,
    horizon,
    glow,
    height: h,
    sun: towards(at, h),
    // The moon crosses the clear sky between the wheel and the wood.
    moon: towards(-9.5 + (race - 6) * 1.65, 7 + 9.5 * Math.sin(clamp((race - 5.4) / 9.4) * Math.PI)),
    moonlight: moon,
    stars: 1 - smooth(-11, -5, h),
    haze: early ? mix(0.0003, 0.0012, smooth(-9, 1, h) * (1 - smooth(4, 24, h))) : mix(0.0003, 0.0005, 1 - smooth(4, 26, h)),
    mist: early ? smooth(-9, 0, h) * (1 - smooth(5, 20, h)) : 0.12 * dark,
    exposure: mix(1.5, 1.0, smooth(-8, 5, h)),
    turn: ((race - 10) * 15 * Math.PI) / 180,
  };
}

const vertex = `#version 300 es
in vec2 p; out vec2 screen;
void main(){ screen = p * 0.5 + 0.5; gl_Position = vec4(p, 0.0, 1.0); }`;

const LIGHTS = 8;
const fragment = `#version 300 es
precision highp float;
in vec2 screen; out vec4 colour;
uniform vec4 crop;            // offset, scale from the canvas to the frame
uniform vec4 view;            // yaw, pitch, tan half fov x, y
uniform vec2 nudge;
uniform float time, stars, turn, haze, mist, exposure, moonlight, moonSize, sunUp, grain;
uniform vec3 zenith, horizon, glow, sun, moon;
uniform sampler2D lights[${LIGHTS}];
uniform vec3 tint[${LIGHTS}];
uniform sampler2D matte, depth, moonMap;

float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float hash3(vec3 p){ p = fract(p * vec3(127.1, 311.7, 74.7)); p += dot(p, p.yzx + 33.33); return fract((p.x + p.y) * p.z); }
float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p){ float s = 0.0, a = 0.5; for (int i = 0; i < 6; i++) { s += a * noise(p); p = mat2(1.62, 1.18, -1.18, 1.62) * p + 7.3; a *= 0.5; } return s; }
vec3 light(sampler2D t, vec2 uv){ return pow(texture(t, uv).rgb, vec3(2.2)); }

vec3 skyColour(vec3 ray, out float cover){
  float up = max(ray.y, 0.0);
  vec2 flatRay = normalize(ray.xz + 1e-5), flatSun = normalize(sun.xz + 1e-5);
  float side = dot(flatRay, flatSun) * 0.5 + 0.5;
  float near = clamp(dot(ray, sun), 0.0, 1.0);
  vec3 c = mix(horizon, zenith, 1.0 - pow(1.0 - clamp(up * 1.5, 0.0, 1.0), 2.4));
  // Warm light gathers low, towards the sun.
  float low = exp(-up * mix(5.2, 2.6, sunUp));
  c = mix(c, glow, low * pow(side, 7.0) * 0.85 * (1.0 - sunUp * 0.75));
  c += glow * pow(near, 48.0) * 0.5 + glow * pow(near, 700.0) * 1.4;
  c += (glow + 0.35) * smoothstep(0.99972, 0.99985, near) * 9.0 * smoothstep(-0.02, 0.0, ray.y);
  // Stars turn about the pole as the hours pass.
  if (stars > 0.01) {
    float pole = 0.837; // 48 degrees up, due north
    vec3 axis = vec3(0.0, sin(pole), cos(pole));
    float ct = cos(turn), st = sin(turn);
    vec3 r = ray * ct + cross(axis, ray) * st + axis * dot(axis, ray) * (1.0 - ct);
    for (int i = 0; i < 2; i++) {
      float grid = i == 0 ? 70.0 : 150.0;
      vec3 q = r * grid, cell = floor(q);
      float h = hash3(cell + float(i) * 17.0);
      if (h > (i == 0 ? 0.985 : 0.975)) {
        vec3 at = cell + 0.5 + (vec3(hash3(cell + 3.1), hash3(cell + 5.7), hash3(cell + 9.2)) - 0.5) * 0.6;
        float d = length(q - normalize(at) * length(q));
        float size = i == 0 ? 0.13 : 0.16;
        float bright = pow(fract(h * 731.0), 3.0) * (i == 0 ? 1.8 : 0.55) + 0.12;
        float blink = 0.8 + 0.2 * sin(time * (1.0 + fract(h * 91.0) * 3.0) + h * 400.0);
        vec3 hue = mix(vec3(1.0, 0.84, 0.7), vec3(0.75, 0.86, 1.0), fract(h * 53.0));
        c += hue * bright * blink * smoothstep(size, 0.0, d) * stars * smoothstep(0.02, 0.2, up);
      }
    }
  }
  // The moon: a photograph-true disc, with a soft ring of light.
  if (moonlight > 0.01) {
    vec3 right = normalize(cross(vec3(0, 1, 0), moon)), top = cross(moon, right);
    vec2 m = vec2(dot(ray, right), dot(ray, top)) / moonSize;
    float d = length(m);
    c += vec3(0.42, 0.55, 0.9) * (0.075 * exp(-d * 0.55) + 0.05 * exp(-max(d - 1.0, 0.0) * 2.6)) * moonlight * step(0.0, dot(ray, moon));
    if (d < 1.02 && dot(ray, moon) > 0.0) {
      vec4 t = texture(moonMap, m * 0.5 / 1.01 + 0.5);
      float disc = smoothstep(1.0, 0.975, d);
      vec3 lit = t.rgb * t.rgb * vec3(1.02, 1.0, 0.94) * 1.55;
      c = mix(c, c * 0.35 + lit, disc * moonlight);
    }
  }
  // High thin cloud, lit from underneath when the sun is low.
  vec2 plane = ray.xz / (up + 0.16);
  vec2 drift = vec2(time * 0.006 + turn * 0.9, time * 0.002);
  float body = fbm(plane * vec2(0.62, 1.25) + drift);
  float wisp = fbm(plane * vec2(1.7, 4.6) + drift * 1.7 + body * 1.6);
  cover = smoothstep(0.47, 0.86, body * 0.62 + wisp * 0.42) * smoothstep(0.015, 0.16, up);
  vec3 lit = mix(mix(horizon, glow, 0.35 + 0.65 * pow(side, 2.0)) * 1.18, vec3(1.0), sunUp * 0.86);
  lit = mix(lit, zenith * 1.6 + vec3(0.012, 0.016, 0.028) * moonlight, 1.0 - smoothstep(-0.16, -0.02, sun.y));
  c = mix(c, lit + glow * pow(near, 12.0) * 0.35, cover * mix(0.72, 0.62, sunUp));
  return c;
}

vec3 film(vec3 x){ x *= 0.86; return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); }

void main(){
  vec2 uv = crop.xy + vec2(screen.x, 1.0 - screen.y) * crop.zw;
  float far = texture(depth, uv).r;
  uv += nudge * (0.16 - far * 0.22);
  far = texture(depth, uv).r;
  float solid = smoothstep(0.03, 0.97, texture(matte, uv).r);
  vec2 ndc = vec2(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0);
  float cp = cos(view.y), sp = sin(view.y), cy = cos(view.x), sy = sin(view.x);
  vec3 r = vec3(ndc.x * view.z, ndc.y * view.w, 1.0);
  r = vec3(r.x, r.y * cp + r.z * sp, r.z * cp - r.y * sp);
  r = normalize(vec3(r.x * cy + r.z * sy, r.y, r.z * cy - r.x * sy));

  vec3 sky = vec3(0.0); float cover = 0.0;
  if (solid < 0.995) sky = skyColour(r, cover);
  vec3 c = vec3(0.0);
${Array.from({ length: LIGHTS }, (_, i) => `  if (tint[${i}].r + tint[${i}].b > 0.0) c += light(lights[${i}], uv) * tint[${i}];`).join("\n")}
  // Air between here and there takes the colour of the horizon behind it.
  float metres = far * far * 1000.0;
  float side = pow(dot(normalize(r.xz), normalize(sun.xz + 1e-5)) * 0.5 + 0.5, 4.0);
  vec3 air = mix(horizon, glow, side * 0.6 * (1.0 - sunUp));
  float veil = 1.0 - exp(-metres * haze);
  float ground = 1.0 - exp(-max(metres - 14.0, 0.0) * 0.0085 * mist);
  ground *= smoothstep(0.62, 0.46, screen.y + 0.05 * sin(screen.x * 9.0 + time * 0.11)) * (0.75 + 0.5 * fbm(vec2(screen.x * 5.0 - time * 0.02, metres * 0.02)));
  c = mix(c, air * solid, clamp(max(veil, ground * 0.5), 0.0, 0.94) * min(1.0, solid * 4.0));
  c += sky * (1.0 - solid);
  // The sun's flare spills over whatever stands in front of it.
  float near = clamp(dot(r, sun), 0.0, 1.0);
  c += glow * (pow(near, 26.0) * 0.16 + pow(near, 180.0) * 0.3) * smoothstep(-0.05, 0.04, sun.y);
  c = film(c * exposure);
  c = pow(c, vec3(1.0 / 2.2));
  c += (hash(gl_FragCoord.xy + fract(time) * 61.0) - 0.5) * grain;
  colour = vec4(c, 1.0);
}`;

function program(gl: WebGL2RenderingContext) {
  const made = gl.createProgram();
  for (const [type, source] of [
    [gl.VERTEX_SHADER, vertex],
    [gl.FRAGMENT_SHADER, fragment],
  ] as const) {
    const shader = gl.createShader(type)!;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS))
      throw new Error(gl.getShaderInfoLog(shader) ?? "shader");
    gl.attachShader(made, shader);
  }
  gl.linkProgram(made);
  if (!gl.getProgramParameter(made, gl.LINK_STATUS))
    throw new Error(gl.getProgramInfoLog(made) ?? "link");
  return made;
}

export default function HeroScene({ className = "" }: { className?: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const gl = canvas.getContext("webgl2", {
      alpha: false,
      antialias: false,
      depth: false,
      powerPreference: "high-performance",
    });
    if (!gl) return;
    let made: WebGLProgram;
    try {
      made = program(gl);
    } catch (error) {
      console.warn("The hero scene keeps its still picture.", error);
      return;
    }
    gl.useProgram(made);
    const at = new Map<string, WebGLUniformLocation | null>();
    const u = (name: string) => {
      if (!at.has(name)) at.set(name, gl.getUniformLocation(made, name));
      return at.get(name)!;
    };
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const p = gl.getAttribLocation(made, "p");
    gl.enableVertexAttribArray(p);
    gl.vertexAttribPointer(p, 2, gl.FLOAT, false, 0, 0);

    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame = frameFor(canvas.clientWidth, canvas.clientHeight);
    let dead = false,
      visible = false,
      raf = 0,
      last = 0,
      time = 0,
      quality = 1,
      slow = 0,
      shown = false;
    type Slot = { texture: WebGLTexture | null; level: number; asked: boolean };
    let textures = new Map<string, Slot>();
    const pointer = { x: 0, y: 0, tx: 0, ty: 0 };

    const blank = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, blank);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0, 0, 0, 255]));

    const fetchImage = (name: string, url: string) => {
      const slots = textures;
      const slot: Slot = { texture: null, level: 0, asked: true };
      slots.set(name, slot);
      const image = new Image();
      image.decoding = "async";
      image.src = url;
      return image
        .decode()
        .then(() => {
          if (dead || slots !== textures) return;
          const texture = gl.createTexture();
          gl.bindTexture(gl.TEXTURE_2D, texture);
          gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, name === "moon");
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
          const smoothed = name === "moon";
          if (smoothed) gl.generateMipmap(gl.TEXTURE_2D);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, smoothed ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
          slot.texture = texture;
          // Lights that were already part of the picture arrive at full strength.
          slot.level = shown ? 0 : 1;
          queue();
        })
        .catch(() => {});
    };
    const want = (name: string) => {
      if (!textures.has(name))
        void fetchImage(name, name === "moon" ? `${base}moon.webp` : `${base}${frame.name}-${name}.avif`);
    };
    /** Everything the hour needs, then the rest while the page is idle. */
    const load = () => {
      want("matte");
      want("depth");
      const now = lightAt(raceHour());
      Object.keys(now.mixes).forEach(want);
      if (now.moonlight > 0) want("moon");
    };
    let rest = 0;
    const loadRest = () => {
      for (const name of ["dome", "west", "sun2130", "lamps", "track", "moon", "sun2015", "sun1830", "east", "sun0620", "sun0730", "sun1600", "sun1000", "sun1350"])
        want(name);
    };

    const resize = () => {
      const width = canvas.clientWidth,
        height = canvas.clientHeight;
      if (!width || !height) return;
      const next = frameFor(width, height);
      if (next !== frame) {
        frame = next;
        for (const slot of textures.values()) gl.deleteTexture(slot.texture);
        textures = new Map();
        shown = false;
        load();
      }
      const ratio = Math.min(devicePixelRatio || 1, 2);
      const fit = Math.min(ratio, Math.sqrt(2.6e6 / (width * height)));
      canvas.width = Math.round(width * fit * quality);
      canvas.height = Math.round(height * fit * quality);
      queue();
    };

    const draw = (dt: number) => {
      const race = raceHour();
      const now = lightAt(race);
      Object.keys(now.mixes).forEach(want);
      if (now.moonlight > 0) want("moon");
      const matte = textures.get("matte")?.texture,
        depth = textures.get("depth")?.texture;
      const names = Object.keys(now.mixes)
        .sort((a, b) => Math.max(...now.mixes[b]) - Math.max(...now.mixes[a]))
        .slice(0, LIGHTS);
      const complete = names.every((name) => textures.get(name)?.texture);
      if (!matte || !depth || (!shown && !complete)) return;
      const { clientWidth: w, clientHeight: h } = canvas;
      const cover = Math.max(w / frame.width, h / frame.height);
      const sx = w / (frame.width * cover),
        sy = h / (frame.height * cover);
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.uniform4f(u("crop"), (1 - sx) * frame.focus[0], (1 - sy) * frame.focus[1], sx, sy);
      gl.uniform4f(
        u("view"),
        frame.yaw * RAD,
        frame.pitch * RAD,
        Math.tan((frame.fovX / 2) * RAD),
        Math.tan((frame.fovY / 2) * RAD),
      );
      const ease = Math.min(1, dt * 3.5);
      pointer.x += (pointer.tx - pointer.x) * ease;
      pointer.y += (pointer.ty - pointer.y) * ease;
      gl.uniform2f(u("nudge"), pointer.x * 0.03, pointer.y * 0.014);
      gl.uniform1f(u("time"), time);
      gl.uniform1f(u("stars"), now.stars);
      gl.uniform1f(u("turn"), now.turn);
      gl.uniform1f(u("haze"), now.haze);
      gl.uniform1f(u("mist"), now.mist);
      gl.uniform1f(u("exposure"), now.exposure);
      gl.uniform1f(u("moonlight"), textures.get("moon")?.texture ? now.moonlight : 0);
      gl.uniform1f(u("moonSize"), frame.name === "wide" ? 0.0265 : 0.034);
      gl.uniform1f(u("sunUp"), smooth(2, 26, now.height));
      gl.uniform1f(u("grain"), 0.018);
      for (const name of ["zenith", "horizon", "glow", "sun", "moon"] as const)
        gl.uniform3fv(u(name), now[name]);
      for (let i = 0; i < LIGHTS; i++) {
        const name = names[i];
        const slot = name ? textures.get(name) : undefined;
        if (slot?.texture && slot.level < 1) slot.level = Math.min(1, slot.level + dt * 2.5);
        const level = slot?.texture ? slot.level * (HEADROOM[name] ?? 3) : 0;
        gl.activeTexture(gl.TEXTURE0 + i);
        gl.bindTexture(gl.TEXTURE_2D, slot?.texture ?? blank);
        gl.uniform1i(u(`lights[${i}]`), i);
        const c = name ? now.mixes[name] : [0, 0, 0];
        gl.uniform3f(u(`tint[${i}]`), c[0] * level, c[1] * level, c[2] * level);
      }
      [matte, depth, textures.get("moon")?.texture ?? blank].forEach((texture, i) => {
        gl.activeTexture(gl.TEXTURE0 + LIGHTS + i);
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.uniform1i(u(["matte", "depth", "moonMap"][i]), LIGHTS + i);
      });
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (!shown) {
        shown = true;
        setReady(true);
        canvas.dataset.ready = "true";
        rest = window.setTimeout(loadRest, 1200);
      }
    };

    // Cloud and starlight only need a slow frame rate; the clock wants all of it.
    let moved = performance.now();
    const tick = (now: number) => {
      raf = 0;
      if (dead || !visible) return;
      const busy = now - moved < 400;
      const gap = now - last;
      if (busy || gap > 40) {
        const dt = Math.min(0.1, gap / 1000);
        last = now;
        if (!still) time += dt;
        draw(dt);
        // Hold the frame rate on slower graphics by drawing fewer pixels.
        if (busy && gap < 200) {
          slow = slow * 0.9 + gap * 0.1;
          if (slow > 30 && quality > 0.55) {
            quality *= 0.8;
            slow = 16;
            resize();
          }
        }
      }
      const fading = [...textures.values()].some((slot) => slot.texture && slot.level < 1);
      if (!still || busy || fading) queue();
    };
    function queue() {
      if (!raf && visible && !dead) raf = requestAnimationFrame(tick);
    }
    const off = onRaceHour(() => {
      moved = performance.now();
      queue();
    });
    const onPointer = (event: PointerEvent) => {
      if (event.pointerType !== "mouse" || still) return;
      pointer.tx = event.clientX / innerWidth - 0.5;
      pointer.ty = event.clientY / innerHeight - 0.5;
      moved = performance.now();
      queue();
    };
    addEventListener("pointermove", onPointer, { passive: true });
    const watcher = new IntersectionObserver(([record]) => {
      visible = record.isIntersecting;
      last = performance.now();
      if (visible) queue();
    });
    watcher.observe(canvas);
    const sizer = new ResizeObserver(resize);
    sizer.observe(canvas);
    const lost = (event: Event) => {
      event.preventDefault();
      dead = true;
      setReady(false);
    };
    canvas.addEventListener("webglcontextlost", lost);
    load();
    return () => {
      dead = true;
      off();
      clearTimeout(rest);
      cancelAnimationFrame(raf);
      watcher.disconnect();
      sizer.disconnect();
      removeEventListener("pointermove", onPointer);
      canvas.removeEventListener("webglcontextlost", lost);
      for (const slot of textures.values()) gl.deleteTexture(slot.texture);
      gl.deleteProgram(made);
    };
  }, []);
  return (
    <canvas ref={canvasRef} className={`${className}${ready ? " ready" : ""}`} aria-hidden="true" />
  );
}
