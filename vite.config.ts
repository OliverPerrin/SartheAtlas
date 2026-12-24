import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

/** A short sum of all that is in a public folder: src/data/files.ts puts it into the addresses. */
function sumOf(folder: string) {
  const sum = createHash("sha1");
  for (const file of readdirSync(`public/${folder}`).sort()) sum.update(file).update(readFileSync(`public/${folder}/${file}`));
  return sum.digest("hex").slice(0, 10);
}
process.env.VITE_FILM_SUM = sumOf("film");
process.env.VITE_MODELS_SUM = sumOf("models");
process.env.VITE_STILLS_SUM = sumOf("stills");

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  build: { manifest: true },
});
