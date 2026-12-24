import * as THREE from "three";

/** One tyre sidewall texture per brand: raised lettering on black rubber. */
export function sidewallTexture(brand: string) {
  const n = 1024;
  const el = document.createElement("canvas");
  el.width = el.height = n;
  const c = el.getContext("2d")!;
  c.fillStyle = "#17181a";
  c.fillRect(0, 0, n, n);
  c.translate(n / 2, n / 2);
  c.strokeStyle = "#202225";
  c.lineWidth = 3;
  for (const r of [0.7, 0.725, 0.93, 0.95]) {
    c.beginPath();
    c.arc(0, 0, (r * n) / 2, 0, Math.PI * 2);
    c.stroke();
  }
  const ring = (words: string, r: number, size: number, colour: string, at: number, track: number) => {
    c.font = `italic 800 ${size}px 'Barlow Condensed', Arial, sans-serif`;
    c.fillStyle = colour;
    c.textAlign = "center";
    c.textBaseline = "middle";
    const widths = [...words].map((ch) => c.measureText(ch).width + track);
    const total = widths.reduce((a, b) => a + b, 0);
    let run = -total / 2;
    [...words].forEach((ch, i) => {
      const a = at + (run + widths[i] / 2) / r;
      run += widths[i];
      c.save();
      c.rotate(a);
      c.translate(0, -r);
      c.fillText(ch, 0, 0);
      c.restore();
    });
  };
  const goodyear = brand !== "MICHELIN";
  const colour = goodyear ? "#f0c21a" : "#f1f1ee";
  for (const a of [0, Math.PI]) {
    ring(brand, n * 0.413, 74, colour, a, 6);
    ring(goodyear ? "EAGLE RACING" : "PILOT SPORT", n * 0.413, 40, "#c9c9c4", a + Math.PI / 2, 4);
  }
  const t = new THREE.CanvasTexture(el);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}
