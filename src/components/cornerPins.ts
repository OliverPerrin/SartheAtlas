import { pointAt } from "../data/trackGeo.ts";
import type { Corner, TrackGeo } from "../data/trackGeo.ts";
import { namedCorners } from "./TrackMap.tsx";

/**
 * The numbered corner signs shared by the aerial map and the scale model. Each
 * stands on the outside of the track, and gives up its name, never its number,
 * when two would overlap.
 */
type Box = [number, number, number, number];
export type Pin = {
  corner: Corner;
  element: HTMLButtonElement;
  /** Which way is outside, metres east and south. */
  out: [number, number];
  height: number;
  /** Width with and without the name, measured once the fonts are in. */
  wide: number;
  narrow: number;
  /** Where the sign is on screen, or null while it is not shown. */
  box: Box | null;
};
// Which names stay when there is no room for all of them.
const rank = [9, 6, 12, 10, 2, 14, 7, 8, 18, 17, 1, 16];

export function createPins(track: TrackGeo, onPick: (name: string) => void): Pin[] {
  const seen = new Set<string>();
  // The lap runs clockwise or not: the sign of its area says where outside is.
  const area = track.points.reduce((sum, [x, z], i) => {
    const [nx, nz] = track.points[(i + 1) % track.points.length];
    return sum + x * nz - nx * z;
  }, 0);
  const pins = track.corners.flatMap((corner) => {
    if (!namedCorners.includes(corner.number) || seen.has(corner.name)) return [];
    seen.add(corner.name);
    const a = pointAt(track, corner.fraction - 90 / track.length),
      b = pointAt(track, corner.fraction + 90 / track.length);
    const long = Math.hypot(b.x - a.x, b.z - a.z) || 1;
    const turn = area > 0 ? 1 : -1;
    const element = document.createElement("button");
    element.className = "pin";
    element.innerHTML = "<i></i><span><b></b><em></em></span>";
    element.querySelector("b")!.textContent = String(corner.number);
    element.querySelector("em")!.textContent = corner.name;
    element.setAttribute("aria-label", `Turn ${corner.number}, ${corner.name}`);
    element.addEventListener("click", () => onPick(corner.name));
    return [
      {
        corner,
        element,
        out: [((b.z - a.z) / long) * turn, (-(b.x - a.x) / long) * turn] as [number, number],
        height: 0,
        wide: 0,
        narrow: 0,
        box: null,
      },
    ];
  });
  return pins.sort((a, b) => rank.indexOf(a.corner.number) - rank.indexOf(b.corner.number));
}

const REACH = 24;
const clash = (a: Box, b: Box) =>
  a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];

/**
 * Turn every sign to face outwards and decide which show their name.
 * `at` gives a sign's foot on screen; `side` its outward direction there.
 */
export function settlePins(
  pins: Pin[],
  at: (pin: Pin) => { x: number; y: number } | null,
  side: (pin: Pin) => [number, number],
  active: string | null,
  room: { right: number; names: boolean },
) {
  const taken: Box[] = [];
  for (const pin of pins) {
    const foot = at(pin);
    if (foot) taken.push([foot.x - 5, foot.y - 5, foot.x + 5, foot.y + 5]);
  }
  const order = active
    ? [...pins].sort((a, b) => Number(b.corner.name === active) - Number(a.corner.name === active))
    : pins;
  for (const pin of order) {
    if (!pin.wide && pin.element.isConnected) {
      const sign = pin.element.lastElementChild as HTMLElement;
      pin.element.classList.remove("short");
      pin.wide = sign.offsetWidth;
      pin.height = sign.offsetHeight;
      pin.narrow = (sign.firstElementChild as HTMLElement).offsetWidth;
    }
    const foot = at(pin);
    pin.box = null;
    if (!foot) continue;
    const [sx, sy] = side(pin);
    const long = Math.hypot(sx, sy) || 1;
    const dx = sx / long,
      dy = sy / long;
    const box = (width: number): Box => {
      // The sign sits past the end of its stalk, growing away from the track.
      const cx = foot.x + dx * (REACH + width / 2),
        cy = foot.y + dy * (REACH + pin.height / 2);
      return [cx - width / 2 - 3, cy - pin.height / 2 - 3, cx + width / 2 + 3, cy + pin.height / 2 + 3];
    };
    const on = pin.corner.name === active;
    let long_ = (room.names || on) && pin.wide > 0;
    let mine = box(long_ ? pin.wide : pin.narrow);
    if (long_ && !on && (taken.some((other) => clash(mine, other)) || mine[0] < 6 || mine[2] > room.right)) {
      long_ = false;
      mine = box(pin.narrow);
    }
    const hidden = !on && taken.some((other) => clash(mine, other));
    if (!hidden) {
      taken.push(mine);
      pin.box = mine;
    }
    const width = long_ ? pin.wide : pin.narrow;
    const { style, classList } = pin.element;
    classList.toggle("short", !long_);
    classList.toggle("on", on);
    classList.toggle("crowded", hidden);
    style.setProperty("--sx", `${(dx * (REACH + width / 2)).toFixed(1)}px`);
    style.setProperty("--sy", `${(dy * (REACH + pin.height / 2)).toFixed(1)}px`);
    style.setProperty("--turn", `${Math.atan2(dy, dx).toFixed(3)}rad`);
  }
}

const sides = ["above", "below", "right", "left"] as const;

/**
 * Put each car's plate on the first side of its arrow that is clear of the
 * corner signs and the other plates. It stays there until the side it left is
 * clear with room to spare, so it does not flicker.
 */
export function settlePlates(plates: { element: HTMLElement; at: { x: number; y: number } }[], pins: Pin[]) {
  const taken = pins.flatMap((pin) => (pin.box ? [pin.box] : []));
  for (const { element, at } of plates) {
    const followed = element.classList.contains("followed");
    const w = followed ? 40 : 32,
      h = followed ? 28 : 22,
      // As --gap in CircuitPins.css and TrackScene.css.
      gap = element.classList.contains("close") ? 34 : 17;
    const box = (side: (typeof sides)[number], spare: number): Box => {
      const across = side === "right" ? gap + w / 2 : side === "left" ? -gap - w / 2 : 0;
      const down = side === "above" ? -gap - h / 2 : side === "below" ? gap + h / 2 : 0;
      const x = at.x + across,
        y = at.y + down;
      return [x - w / 2 - spare, y - h / 2 - spare, x + w / 2 + spare, y + h / 2 + spare];
    };
    const now = element.dataset.side ?? "above";
    const side =
      sides.find((side) => !taken.some((other) => clash(box(side, side === now ? 0 : 5), other))) ?? "above";
    element.dataset.side = side;
    taken.push(box(side, 0));
  }
}
