import * as THREE from "three";

/**
 * The cabin's displays share one canvas: instruments on the left, the
 * rear camera on the right. The car is parked, so that is what they show:
 * neutral, no speed, and dashes where a running car would have a reading.
 */
export function screenTexture(accent: string, gt: boolean) {
  const el = document.createElement("canvas");
  el.width = gt ? 1024 : 1792;
  el.height = gt ? 288 : 320;
  const c = el.getContext("2d")!;
  if (gt) gtScreens(c, accent);
  else prototypeScreens(c, accent);
  const texture = new THREE.CanvasTexture(el);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}

function gtScreens(c: CanvasRenderingContext2D, accent: string) {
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
  cell(324, 50, 180, "FUEL L", "--", "#ffffff");
  cell(324, 130, 180, "BRAKE BAL", "--.-", "#ffffff");
  ["TC", "TC2", "ABS", "MAP", "DIFF"].forEach((name, i) => {
    c.fillStyle = ["#1c6bd0", "#1c6bd0", "#c0202a", "#c98a12", "#1f8a4a"][i];
    c.fillRect(8 + i * 100, 210, 94, 24);
    say(name, 55 + i * 100, 229, 21, "#ffffff");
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
}

// The prototype atlas uses the same pixels per metre in both directions.
// The split at 512 / 1792 is also used by display() in kit/cabin.py.
function prototypeScreens(c: CanvasRenderingContext2D, accent: string) {
  const rect = (x: number, y: number, w: number, h: number, color: string | CanvasGradient) => {
    c.fillStyle = color;
    c.fillRect(x, y, w, h);
  };
  const text = (value: string, x: number, y: number, size: number, color = "#f7fafb") => {
    c.fillStyle = color;
    c.font = `bold ${size}px Arial, sans-serif`;
    c.textAlign = "center";
    c.fillText(value, x, y);
  };
  rect(0, 0, 512, 320, "#080c11");
  rect(6, 6, 102, 36, accent);
  text("PIT", 57, 33, 27);
  text("-:--.---", 180, 34, 32);
  text("DELTA", 300, 30, 19, "#a7b5c4");
  text("--.---", 419, 34, 31, "#66e49e");
  rect(164, 49, 184, 189, "#202730");
  text("GEAR", 256, 78, 22, "#adbdcc");
  text("N", 256, 212, 166);
  for (const [x, y, label, value] of [
    [6, 49, "KM/H", "0"], [6, 147, "LAP", "--"],
    [355, 49, "RPM", "0"], [355, 147, "BRAKE BAL", "--.-"],
  ] as const) {
    rect(x, y, 151, 91, "#181e25");
    text(label, x + 75, y + 25, 21, "#b7c8d6");
    text(value, x + 75, y + 79, 54);
  }
  ["TC", "TC2", "MAP", "DIFF", "BIAS"].forEach((label, i) => {
    const x = 6 + 100 * i;
    text(label, x + 50, 263, 20, "#bec7d1");
    text("--", x + 50, 297, 34);
    rect(x, 304, 99, 10, ["#ec4b37", "#ffbd41", "#edeaa2", "#95d952", "#34bc85"][i]);
  });

  // Rear camera looking across the apron at the opposite garages.
  c.translate(512, 0);
  const sky = c.createLinearGradient(0, 0, 0, 146);
  sky.addColorStop(0, "#658eaa");
  sky.addColorStop(1, "#e1e7df");
  rect(0, 0, 1280, 160, sky);
  const ground = c.createLinearGradient(0, 146, 0, 320);
  ground.addColorStop(0, "#949994");
  ground.addColorStop(1, "#383f42");
  rect(0, 146, 1280, 174, ground);
  rect(0, 50, 1280, 96, "#626a6c");
  rect(0, 43, 1280, 9, "#d4d8d6");
  rect(0, 57, 1280, 27, "#364654");
  for (let x = 0; x < 1280; x += 128) {
    rect(x + 4, 55, 5, 91, "#bbc2c2");
    rect(x + 14, 92, 108, 54, "#232a2d");
    rect(x + 20, 94, 95, 4, "#c3d3d7");
    rect(x + 4, 133, 5, 13, "#de6e35");
    if (x % 384 === 0) rect(x + 14, 92, 108, 50, "#858d90");
  }
  rect(0, 159, 1280, 4, "#e8e7d6");
  for (const side of [-1, 1]) {
    c.strokeStyle = "#68ec89";
    c.lineWidth = 5;
    c.beginPath();
    c.moveTo(640 + side * 130, 180);
    c.lineTo(640 + side * 420, 313);
    c.stroke();
  }
}
