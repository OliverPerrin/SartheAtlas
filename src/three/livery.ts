import * as THREE from "three";
import type { Car } from "../data/cars.ts";
import type { Entry, Livery } from "../data/entries.ts";
import { classPanel, surname } from "../data/entries.ts";
import { decalsFor } from "../data/carModels.ts";

export type PaintMode = "livery" | "carbon" | "clay";

/**
 * Paints a modelled car in metres. The livery texture holds two charts per
 * side: the flank (station from the nose by height) and the plan view above
 * the shoulder (station by distance from the centreline). tools/blender's
 * livery_side and livery_top put the same layout in the shell's UVs, so
 * lettering keeps its proportions and stripes run straight.
 */
const FLANK = 0.8;
const PLAN = 1.08;
/** Paint runs this far past the centreline, so mipmaps find it there too. */
const MARGIN = 0.03;

type P = [number, number];

class Chart {
  ctx: CanvasRenderingContext2D;
  right: boolean;
  L: number;
  w: number;
  h: number;
  top: number;
  constructor(ctx: CanvasRenderingContext2D, right: boolean, length: number) {
    this.ctx = ctx;
    this.right = right;
    this.L = length;
    this.w = ctx.canvas.width;
    this.h = ctx.canvas.height / 2;
    this.top = right ? this.h : 0;
  }
  private x(s: number) {
    const t = s / this.L;
    return (this.right ? 1 - t : t) * this.w;
  }
  /** Flank: station and height. */
  side(s: number, y: number): P {
    return [this.x(s), this.top + this.h * (1 - (0.5 * y) / FLANK)];
  }
  /** Plan: station and distance from the centreline. */
  plan(s: number, z: number): P {
    return [this.x(s), this.top + (this.h * 0.5 * (z + MARGIN)) / PLAN];
  }
  private edge(s: number, z: number) {
    return this.plan(s, z || -MARGIN);
  }
  private path(points: P[], close = true) {
    const c = this.ctx;
    c.beginPath();
    points.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)));
    if (close) c.closePath();
  }
  fillSide(points: P[], fill: string | CanvasGradient) {
    this.path(points.map(([s, y]) => this.side(s, y)));
    this.ctx.fillStyle = fill;
    this.ctx.fill();
  }
  fillPlan(points: P[], fill: string | CanvasGradient) {
    this.path(points.map(([s, z]) => this.edge(s, z)));
    this.ctx.fillStyle = fill;
    this.ctx.fill();
  }
  /**
   * A band from the sill to the spine. Edges are given as stations at the sill,
   * the shoulder and the spine; between the charts they run straight on.
   */
  band(front: [number, number, number], back: [number, number, number], fill: string | CanvasGradient) {
    const edge = ([sill, shoulder, spine]: [number, number, number]) => [this.side(sill, 0), this.side(shoulder, 0.72), this.plan(shoulder, 0.95), this.edge(spine, 0)];
    this.path([...edge(front), ...edge(back).reverse()]);
    this.ctx.fillStyle = fill;
    this.ctx.fill();
  }
  fade(s0: number, s1: number, stops: [number, string][]) {
    const g = this.ctx.createLinearGradient(this.x(s0), 0, this.x(s1), 0);
    for (const [at, colour] of stops) g.addColorStop(at, colour);
    return g;
  }
  /** Runs `draw` in millimetres about a point on the flank, upright as seen. */
  onSide(s: number, y: number, draw: (c: CanvasRenderingContext2D) => void, lean = 0) {
    const c = this.ctx;
    const [x, v] = this.side(s, y);
    c.save();
    c.translate(x, v);
    c.scale(this.w / this.L / 1000, (this.h * 0.5) / FLANK / 1000);
    c.rotate(lean);
    draw(c);
    c.restore();
  }
  /** The same on the plan view. angle 0 reads from the car's right-hand side. */
  onPlan(s: number, z: number, angle: number, draw: (c: CanvasRenderingContext2D) => void) {
    const c = this.ctx;
    // The left chart is the plan turned half round.
    const [x, v] = this.plan(s, this.right ? z : -z);
    c.save();
    c.translate(x, v);
    c.scale(this.w / this.L / 1000, (this.h * 0.5) / PLAN / 1000);
    c.rotate(angle + (this.right ? 0 : Math.PI));
    draw(c);
    c.restore();
  }
  clip() {
    this.ctx.save();
    this.ctx.beginPath();
    this.ctx.rect(0, this.top, this.w, this.h);
    this.ctx.clip();
  }
}

const face = "'Barlow Condensed', 'Arial Narrow', sans-serif";

function text(
  c: CanvasRenderingContext2D,
  s: string,
  size: number,
  fill: string,
  { weight = 800, italic = false, align = "center" as CanvasTextAlign, x = 0, y = 0, max = 0 } = {},
) {
  c.font = `${italic ? "italic " : ""}${weight} ${size}px ${face}`;
  c.fillStyle = fill;
  c.textAlign = align;
  c.textBaseline = "middle";
  if (max) c.fillText(s, x, y, max);
  else c.fillText(s, x, y);
}

function design(k: Chart, l: Livery) {
  const { second, accent } = l;
  const L = k.L;
  switch (l.pattern) {
    case "stripe":
      k.fillPlan([[0, 0], [L, 0], [L, 0.17], [0, 0.17]], second);
      k.fillPlan([[0, 0.195], [L, 0.195], [L, 0.215], [0, 0.215]], accent);
      k.fillSide([[0, 0], [L, 0], [L, 0.2], [L * 0.62, 0.17], [0, 0.17]], second);
      k.fillSide([[0, 0.185], [L * 0.62, 0.185], [L, 0.215], [L, 0.235], [L * 0.62, 0.2], [0, 0.2]], accent);
      break;
    case "split":
      k.fillSide([[0, 0], [0, 0.34], [L * 0.2, 0.33], [L * 0.45, 0.3], [L * 0.62, 0.42], [L * 0.76, 0.8], [L, 0.8], [L, 0]], second);
      k.fillPlan([[L * 0.72, 1.05], [L * 0.8, 0.6], [L * 0.9, 0], [L, 0], [L, 1.05]], second);
      k.fillSide([[0, 0.34], [L * 0.2, 0.33], [L * 0.45, 0.3], [L * 0.62, 0.42], [L * 0.76, 0.8], [L * 0.735, 0.8], [L * 0.605, 0.455], [L * 0.45, 0.335], [L * 0.2, 0.36], [0, 0.37]], accent);
      k.fillPlan([[L * 0.697, 1.05], [L * 0.782, 0.6], [L * 0.885, 0], [L * 0.9, 0], [L * 0.8, 0.6], [L * 0.72, 1.05]], accent);
      break;
    case "fade": {
      k.band([0, 0, 0], [L, L, L], k.fade(L * 0.42, L * 0.9, [[0, "rgba(0,0,0,0)"], [1, second]]));
      // Speed lines thin out toward the nose.
      for (let i = 0; i < 9; i++) {
        const y = 0.2 + i * 0.055,
          start = L * (0.4 + ((i * 37) % 11) * 0.018);
        k.fillSide([[start, y], [L, y - 0.004], [L, y + 0.012], [start, y + 0.004]], k.fade(start, L, [[0, "rgba(0,0,0,0)"], [0.6, i % 3 ? second : accent], [1, i % 3 ? second : accent]]));
      }
      k.fillPlan([[0, 0], [L * 0.3, 0], [L * 0.27, 0.1], [0, 0.1]], accent);
      break;
    }
    case "slash":
      k.band([L * 0.44, L * 0.6, L * 0.78], [L * 0.6, L * 0.76, L * 0.96], second);
      k.band([L * 0.615, L * 0.775, L * 0.975], [L * 0.635, L * 0.795, L], accent);
      k.band([L * 0.405, L * 0.565, L * 0.745], [L * 0.425, L * 0.585, L * 0.765], accent);
      k.fillSide([[0, 0], [L, 0], [L, 0.14], [0, 0.14]], second);
      break;
    case "mstripes": {
      ["#4aa3e8", "#27336f", "#d9262b"].forEach((colour, i) => {
        const o = i * 0.105;
        k.band([L * 0.05 + o, L * 0.14 + o, L * 0.25 + o], [L * 0.05 + o + 0.1, L * 0.14 + o + 0.1, L * 0.25 + o + 0.1], colour);
        k.fillSide([[L * 0.5, 0.16 + i * 0.03], [L, 0.24 + i * 0.045], [L, 0.28 + i * 0.045], [L * 0.5, 0.187 + i * 0.03]], colour);
      });
      k.fillSide([[0, 0], [L, 0], [L, 0.12], [0, 0.12]], second);
      break;
    }
    case "claw":
      for (let i = 0; i < 3; i++) {
        const o = i * 0.17;
        k.band([L * 0.6 + o, L * 0.69 + o, L * 0.8 + o], [L * 0.615 + o, L * 0.715 + o, L * 0.8 + o + 0.02], accent);
      }
      k.fillSide([[0, 0], [L, 0], [L, 0.19], [L * 0.5, 0.13], [0, 0.13]], second);
      k.fillPlan([[0, 0], [L * 0.24, 0], [L * 0.1, 0.34], [0, 0.4]], second);
      break;
    case "shards":
      k.fillSide([[L * 0.05, 0], [L * 0.4, 0], [L * 0.27, 0.62]], second);
      k.fillSide([[L * 0.4, 0], [L * 0.44, 0], [L * 0.31, 0.62], [L * 0.27, 0.62]], accent);
      k.band([L * 0.58, L * 0.72, L * 0.7], [L, L * 0.9, L * 0.86], second);
      k.band([L * 0.54, L * 0.695, L * 0.68], [L * 0.57, L * 0.712, L * 0.693], accent);
      k.fillPlan([[L * 0.05, 0], [L * 0.32, 0], [L * 0.16, 0.55]], second);
      k.fillPlan([[L * 0.32, 0], [L * 0.36, 0], [L * 0.17, 0.62], [L * 0.16, 0.55]], accent);
      break;
    case "wave": {
      const line = (off: number) => Array.from({ length: 49 }, (_, i) => [(L * i) / 48, 0.33 + off + Math.sin((i / 48) * Math.PI * 2.7 + 0.5) * 0.12] as P);
      k.fillSide([[0, 0], ...line(0.045), [L, 0]], accent);
      k.fillSide([[0, 0], ...line(0.02), [L, 0]], second);
      k.fillPlan([[0, 0], [L, 0], ...Array.from({ length: 25 }, (_, i) => [L * (1 - i / 24), 0.12 + 0.08 * Math.sin((i / 24) * Math.PI * 2)] as P)], second);
      break;
    }
    case "chevron":
      for (let i = 0; i < 4; i++) {
        const s = L * (0.56 + i * 0.085),
          w = L * 0.04;
        const fill = i ? second : accent;
        k.fillSide([[s, 0.05], [s + w, 0.05], [s - L * 0.03 + w, 0.4], [s + L * 0.03 + w, 0.8], [s + L * 0.03, 0.8], [s - L * 0.03, 0.4]], fill);
        k.fillPlan([[s + L * 0.03, 1.05], [s + L * 0.03 + w, 1.05], [s + L * 0.1 + w, 0], [s + L * 0.1, 0]], fill);
      }
      k.fillSide([[0, 0], [L * 0.52, 0], [L * 0.5, 0.15], [0, 0.15]], second);
      break;
  }
}

/** Number board: a panel in the class colour with the car's number. */
function board(c: CanvasRenderingContext2D, n: string, colour: string, w: number, h: number) {
  c.fillStyle = "#f4f4f2";
  c.beginPath();
  c.roundRect(-w / 2 - 6, -h / 2 - 6, w + 12, h + 12, 12);
  c.fill();
  c.fillStyle = colour;
  c.beginPath();
  c.roundRect(-w / 2, -h / 2, w, h, 8);
  c.fill();
  text(c, n, h * (n.length > 2 ? 0.86 : 1), "#ffffff", { weight: 800, italic: true, y: h * 0.045, max: w * 0.9 });
}

function inkOn(hex: string) {
  const c = new THREE.Color(hex);
  return 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b > 0.45 ? "#101216" : "#ffffff";
}

/** Black or white, whichever reads against the paint already under a w x h box. */
function inkUnder(c: CanvasRenderingContext2D, w: number, h: number) {
  const m = c.getTransform();
  const corners = [-1, 1].flatMap((u) => [-1, 1].map((v) => m.transformPoint({ x: (u * w) / 2, y: (v * h) / 2 })));
  const xs = corners.map((p) => p.x);
  const ys = corners.map((p) => p.y);
  const x = Math.max(0, Math.floor(Math.min(...xs)));
  const y = Math.max(0, Math.floor(Math.min(...ys)));
  const { data } = c.getImageData(x, y, Math.max(1, Math.ceil(Math.max(...xs)) - x), Math.max(1, Math.ceil(Math.max(...ys)) - y));
  const mean = [0, 0, 0];
  for (let i = 0; i < data.length; i += 4) for (const k of [0, 1, 2]) mean[k] += data[i + k];
  return inkOn(`#${mean.map((v) => Math.round(v / (data.length / 4)).toString(16).padStart(2, "0")).join("")}`);
}

/** Lettering in whichever ink reads against the paint it lands on. */
function words(c: CanvasRenderingContext2D, copy: string, size: number, options: { weight?: number; italic?: boolean; max?: number; ink?: string }) {
  const w = Math.min(options.max ?? Infinity, copy.length * size * 0.48);
  text(c, copy, size, options.ink ?? inkUnder(c, w, size * 0.7), options);
}

/** The marshals' marks every car carries: extinguisher, kill switch, towing eye. */
function safety(k: Chart, at: P) {
  k.onSide(at[0], at[1], (c) => {
    c.fillStyle = "#ffffff";
    c.strokeStyle = "#d3161c";
    c.lineWidth = 6;
    c.beginPath();
    c.arc(0, 0, 26, 0, Math.PI * 2);
    c.fill();
    c.stroke();
    text(c, "E", 42, "#d3161c", { y: 3 });
    c.translate(72, 0);
    c.fillStyle = "#1f5fc4";
    c.beginPath();
    c.moveTo(0, -30);
    c.lineTo(32, 26);
    c.lineTo(-32, 26);
    c.closePath();
    c.fill();
    c.fillStyle = "#ff3a2a";
    c.beginPath();
    c.moveTo(6, -16);
    c.lineTo(-9, 8);
    c.lineTo(1, 7);
    c.lineTo(-5, 22);
    c.lineTo(11, 0);
    c.lineTo(1, 1);
    c.closePath();
    c.fill();
  });
}

export function paintModel(car: Car, entry: Entry, mode: PaintMode, length: number, width = 4096) {
  const map = document.createElement("canvas");
  map.width = width;
  map.height = width / 2;
  const ctx = map.getContext("2d")!;
  const emissive = document.createElement("canvas");
  emissive.width = width / 4;
  emissive.height = width / 8;
  const glow = emissive.getContext("2d")!;
  glow.fillStyle = "#000";
  glow.fillRect(0, 0, emissive.width, emissive.height);
  const gt = car.category === "LMGT3";
  const base = mode === "carbon" ? "#1d2024" : mode === "clay" ? "#d9dbe0" : entry.livery.base;
  const places = decalsFor(car.id, gt, length);
  const panel = classPanel[car.category];
  for (const right of [false, true]) {
    const k = new Chart(ctx, right, length);
    k.clip();
    ctx.fillStyle = base;
    ctx.fillRect(0, k.top, k.w, k.h);
    if (mode === "livery") {
      design(k, entry.livery);
      const [bs, by, bw, bh] = places.board;
      k.onSide(bs, by, (c) => board(c, entry.number, panel, bw * 1000, bh * 1000));
      const make = car.make.toUpperCase();
      const [ms, my, mh] = places.make;
      k.onSide(ms, my, (c) => words(c, make, mh * 1000, { weight: 800, italic: true }));
      const [ts, ty, th] = places.team;
      k.onSide(ts, ty, (c) => words(c, entry.team.toUpperCase(), th * 1000, { weight: 700, max: 900 }));
      if (places.drivers) k.onSide(places.drivers[0], places.drivers[1], (c) => words(c, entry.drivers.map(surname).join("  ·  ").toUpperCase(), 44, { weight: 700, max: 900 }));
      safety(k, places.safety);
      if (places.nose) k.onPlan(places.nose[0], 0, -Math.PI / 2, (c) => board(c, entry.number, panel, places.nose![1] * 1000, places.nose![1] * 720));
      if (places.roof) {
        const [rs, rh] = places.roof;
        // The number spans both charts, so its ink is chosen from one side only.
        let ink = "";
        k.onPlan(rs, 0.06, 0, (c) => (ink = inkUnder(c, rh * 600, 40)));
        k.onPlan(rs, 0, -Math.PI / 2, (c) => words(c, entry.number, rh * 1000, { weight: 800, italic: true, ink }));
      }
    } else if (mode === "carbon") {
      const [ts, ty] = places.team;
      k.onSide(ts, ty, (c) => text(c, `${car.make} ${car.name}`.toUpperCase(), 70, "#8b939c", { weight: 700 }));
    }
    ctx.restore();
    if (mode === "livery") {
      const e = new Chart(glow, right, length);
      e.clip();
      const [bs, by, bw, bh] = places.board;
      e.onSide(bs, by, (c) => {
        c.fillStyle = "#4a4038";
        c.fillRect(-bw * 500, -bh * 500, bw * 1000, bh * 1000);
      });
      glow.restore();
    }
  }
  return { map, emissive };
}

export function toTexture(c: HTMLCanvasElement) {
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}
