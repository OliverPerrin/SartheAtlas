"""Builds one car: Blender -b -P make.py -- <id> [--out dir] [--only parts] [--render dir] [--views a,b] [--cams file.json] [--shell 1]

--out writes four models: the exterior, its distant copy (.lod), the cabin that
shows through the glass (.cabin) and everything under the skin (.inside).
"""
import importlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
sys.dont_write_bytecode = True

import insides  # noqa: E402
from kit import output  # noqa: E402
from kit.build import Body, reset  # noqa: E402


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    car = args[0]
    opt = dict(zip(args[1::2], args[2::2]))
    t = time.time()
    reset()
    module = importlib.import_module(f"models.{car}")
    detail = float(opt.get("--detail", 1))
    groups = module.build(detail, shell_only=opt.get("--shell") == "1")
    only = opt.get("--only")
    if only:
        groups = {k: v for k, v in groups.items() if k[0] in only.split(",")}
    tris = {k: len(v["i"]) for k, v in groups.items()}
    print(f"{car}: {sum(tris.values())} triangles, {time.time() - t:.1f} s")
    print("  " + ", ".join(f"{p}/{m} {n}" for (p, m), n in sorted(tris.items(), key=lambda x: -x[1])[:24]))
    if "--out" in opt:
        output.bake_all(groups)
        output.save(groups, os.path.join(opt["--out"], car))
        output.save(output.lighten(groups, module.LIGHT if hasattr(module, "LIGHT") else {}), os.path.join(opt["--out"], car + ".lod"))
        exhausts = list(Body.last.exhausts)
        for name, (some, marks) in zip((".cabin", ".inside"), insides.split(insides.build(car, module.SPEC, exhausts, detail))):
            output.bake_inside(some)
            output.save(some, os.path.join(opt["--out"], car + name), marks)
    if "--render" in opt:
        views = [v for v in opt.get("--views", "f34,r34").split(",") if v]
        if "--cams" in opt:
            with open(opt["--cams"]) as f:
                views += [tuple(v) for v in json.load(f)[car]]
        size = tuple(int(v) for v in opt.get("--size", "1200x750").split("x"))
        output.render(output.stand(groups, module.SPEC), opt["--render"], views, size=size)
    print(f"{car}: done in {time.time() - t:.1f} s")


main()
