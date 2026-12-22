// Builds the modelled cars: Blender writes raw arrays, pack.mjs compresses
// them into public/models. Cars build side by side.
//
//   npm run models:build [-- ids...] [--jobs 3]
//
// Set BLENDER to the Blender executable if it is not in the default place.
import { existsSync, readdirSync, rmSync } from "node:fs";
import { spawn, spawnSync } from "node:child_process";
import { join } from "node:path";
import { writeLayouts } from "./layouts.mjs";

const here = new URL(".", import.meta.url).pathname;
const blender =
  process.env.BLENDER ??
  ["/Applications/Blender.app/Contents/MacOS/Blender", "/usr/bin/blender", "/usr/local/bin/blender"].find(existsSync) ??
  "blender";
const args = process.argv.slice(2);
const at = args.indexOf("--jobs");
const jobs = at >= 0 ? Number(args[at + 1]) : 3;
const named = args.filter((a, i) => !a.startsWith("--") && args[i - 1] !== "--jobs");
const ids = named.length ? named : readdirSync(join(here, "models")).filter((f) => /^[a-z0-9]+\.py$/.test(f)).map((f) => f.slice(0, -3));
const raw = join(here, ".build");
if (!named.length) rmSync(raw, { recursive: true, force: true });
writeLayouts(raw);

const build = (id) =>
  new Promise((done) => {
    let log = "";
    const child = spawn(blender, ["-b", "-P", join(here, "make.py"), "--", id, "--out", raw]);
    child.stdout.on("data", (d) => (log += d));
    child.stderr.on("data", (d) => (log += d));
    child.on("close", () => {
      const lines = log.split("\n").filter((l) => /^WARNING|Error|Traceback|^\s+File "|: done in|triangles/.test(l));
      console.log(lines.join("\n"));
      done(log.includes(`${id}: done in`));
    });
  });

const queue = [...ids];
const failed = [];
await Promise.all(
  Array.from({ length: Math.min(jobs, queue.length) }, async () => {
    for (let id = queue.shift(); id; id = queue.shift()) if (!(await build(id))) failed.push(id);
  }),
);
if (failed.length) {
  console.error(`Failed: ${failed.join(", ")}`);
  process.exit(1);
}
process.exit(spawnSync(process.execPath, [join(here, "pack.mjs"), ...named], { stdio: "inherit" }).status ?? 1);
