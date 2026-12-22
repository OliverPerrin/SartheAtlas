import * as THREE from "three";

/**
 * The cabin's displays share one canvas: instruments on the left half, the
 * rear camera on the right. The car is parked, so that is what they show:
 * neutral, no speed, and dashes where a running car would have a reading.
 */
export function screenTexture(accent: string, gt: boolean) {
  const el = document.createElement("canvas");
  el.width = 1024;
  el.height = 288;
  const c = el.getContext("2d")!;
  const font = (size: number, weight = 700) =>
    `${weight} ${size}px 'Barlow Condensed', 'Arial Narrow', Arial, sans-serif`;
  const say = (text: string, x: number, y: number, size: number, colour: string, align: CanvasTextAlign = "center") => {
    c.font = font(size);
    c.fillStyle = colour;
    c.textAlign = align;
    c.textBaseline = "alphabetic";
    c.fillText(text, x, y);
  };
  c.fillStyle = "#020406";
  c.fillRect(0, 0, 512, 288);
  // Gear, speed and the bar over them.
  c.fillStyle = "#10161b";
  c.fillRect(8, 8, 496, 30);
  c.fillStyle = accent;
  c.fillRect(8, 8, 118, 30);
  say("PIT", 67, 32, 27, "#ffffff");
  say("IGN ON", 492, 31, 23, "#8d99a3", "right");
  c.fillStyle = "#e9b91c";
  c.fillRect(196, 50, 120, 150);
  say("N", 256, 184, 168, "#050608");
  const cell = (x: number, y: number, w: number, name: string, value: string, tone: string) => {
    c.fillStyle = "#0b1116";
    c.fillRect(x, y, w, 70);
    c.strokeStyle = "#26313a";
    c.lineWidth = 2;
    c.strokeRect(x, y, w, 70);
    say(name, x + 8, y + 20, 18, "#7d8a94", "left");
    say(value, x + w - 10, y + 60, 44, tone, "right");
  };
  cell(8, 50, 180, "KM/H", "0", "#ffffff");
  cell(8, 130, 180, "LAP", "-:--.---", "#7fe0a0");
  cell(324, 50, 180, gt ? "FUEL L" : "ENERGY %", "--", "#ffffff");
  cell(324, 130, 180, "BRAKE BAL", "--.-", "#ffffff");
  ["TC", "TC2", "ABS", "MAP", "DIFF"].forEach((name, i) => {
    const label = !gt && name === "ABS" ? "MGU" : name;
    c.fillStyle = ["#1c6bd0", "#1c6bd0", "#c0202a", "#c98a12", "#1f8a4a"][i];
    c.fillRect(8 + i * 100, 210, 94, 24);
    say(label, 55 + i * 100, 229, 21, "#ffffff");
    c.fillStyle = "#0b1116";
    c.fillRect(8 + i * 100, 234, 94, 46);
    say("-", 55 + i * 100, 272, 40, "#ffffff");
  });
  // Rear camera: the garage behind a parked car, with the radar's lane guides.
  const x0 = 512;
  const sky = c.createLinearGradient(0, 0, 0, 130);
  sky.addColorStop(0, "#3b444b");
  sky.addColorStop(1, "#8d979c");
  c.fillStyle = sky;
  c.fillRect(x0, 0, 512, 130);
  const ground = c.createLinearGradient(0, 118, 0, 288);
  ground.addColorStop(0, "#5a6063");
  ground.addColorStop(1, "#1f2325");
  c.fillStyle = ground;
  c.fillRect(x0, 118, 512, 170);
  c.fillStyle = "#23282b";
  c.fillRect(x0 + 40, 60, 130, 62);
  c.fillRect(x0 + 210, 74, 90, 46);
  c.fillRect(x0 + 340, 56, 150, 66);
  c.fillStyle = "#c9ced1";
  c.fillRect(x0 + 40, 52, 130, 8);
  c.fillRect(x0 + 340, 48, 150, 8);
  c.lineWidth = 5;
  for (const [a, b, colour] of [
    [150, 20, "#2fd06a"],
    [362, 492, "#2fd06a"],
  ] as const) {
    c.strokeStyle = colour;
    c.beginPath();
    c.moveTo(x0 + a, 140);
    c.lineTo(x0 + b, 280);
    c.stroke();
  }
  say("REAR", x0 + 256, 32, 24, "#eef2f4");
  const texture = new THREE.CanvasTexture(el);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}
