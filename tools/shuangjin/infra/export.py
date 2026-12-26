"""Runs in Blender: writes cached meshes to FBX, updates manifests and renders the review views.

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/infra/export.py --export Bridges,Boats --shots crown,skiff
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from tools.shuangjin.common import meshkit  # noqa: E402
from tools.shuangjin.infra import kit, shots  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
opt = {args[i].lstrip("-"): args[i + 1] for i in range(0, len(args) - 1, 2)}
if opt.get("export"):
    rows, began, left = {}, time.time(), 0
    meshes = sorted(kit.CACHE.glob("*__*.sjc"))
    if not meshes:
        raise RuntimeError("Build infrastructure caches before exporting")
    want = opt["export"].split(",")
    for path in meshes:
        group, name = path.stem.split("__", 1)
        if "all" in want or group in want or name in want:
            _, mesh, kw = kit.load(group, name)
            stage = kit.frame.STAGE / "Meshes" / group / f"{name}.fbx"
            if opt.get("fresh") != "1" and stage.is_file() and stage.stat().st_mtime > path.stat().st_mtime:
                continue
            if time.time() - began > float(opt.get("budget", 200)):  # keep each queued job short, run again for the rest
                left += 1
                continue
            rows.setdefault(group, []).append(mesh.export(group, **kw))
    for group, items in rows.items():
        meshkit.write_manifest(group, items, partial=True)
    # An incomplete cache cannot prove an asset was retired.
    if not left and want == ["all"] and opt.get("prune") == "1":
        made = {p.stem for p in meshes}
        for group in {g for g in (m.split("__", 1)[0] for m in made)}:
            path = kit.frame.STAGE / "Manifest" / f"{group}.json"
            if not path.is_file():
                continue
            keep = [r for r in json.loads(path.read_text(encoding="utf-8"))["meshes"] if f"{group}__{r['name']}" in made]
            meshkit.write_manifest(group, keep)
            for f in (kit.frame.STAGE / "Meshes" / group).glob("SM_*.fbx"):
                if f"{group}__{f.stem}" not in made:
                    f.unlink()
    print(f"[infra] {sum(map(len, rows.values()))} exported in {time.time() - began:.0f} s, {left} left", flush=True)
for name in filter(None, opt.get("sheets", "").split(",")):
    items, gap, eye, target, lens, ground = shots.SHEETS[name]
    shots.sheet(items, name, gap, eye, target, lens, ground=ground)
if opt.get("shots"):
    shots.run(opt["shots"].split(","), size=tuple(int(v) for v in opt.get("size", "1280x720").split("x")), samples=int(opt.get("samples", 40)),
              mood=opt.get("mood", "overcast"))
