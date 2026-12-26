"""Write cached Nature meshes to Staging. python tools/shuangjin/common/dcc.py blender tools/shuangjin/nature/export_bl.py [name-substring ...]

Unchanged meshes are skipped by content hash. Stops cleanly after about 200 seconds and exits 0 with a "remaining" count,
so the shared Blender queue keeps moving. Run it again until remaining is 0.
"""
from __future__ import annotations

import json
import sys
import time
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import numpy as np  # noqa: E402

from tools.shuangjin.common.frame import STAGE  # noqa: E402
from tools.shuangjin.common.meshkit import write_manifest  # noqa: E402
from tools.shuangjin.nature.geo import CACHE, load  # noqa: E402

SMALL = ("SM_Grass", "SM_Fern", "SM_Weed", "SM_Joint", "SM_Moss", "SM_Litter", "SM_Reed", "SM_Rush", "SM_Algae", "SM_Pot")


def digest(m) -> int:
    c = zlib.crc32(np.vstack(m.v).astype("f4").tobytes())
    c = zlib.crc32((np.vstack(m.c) * 255).astype("u1").tobytes(), c)
    c = zlib.crc32(np.vstack(m.fuv).astype("f4").tobytes(), c)
    c = zlib.crc32("|".join(m.slots).encode() + np.asarray(m.fmat, "u1").tobytes(), c)
    for h in m.hulls:
        c = zlib.crc32(np.asarray(h, "f4").tobytes(), c)
    return c


def main(want):
    prune = want == ["--prune"]
    if prune:
        want = []
    t0 = time.time()
    old = {}
    for g in ("Plants", "Rocks", "Vista"):
        p = STAGE / f"Manifest/{g}.json"
        if p.is_file():
            old.update({r["name"]: r for r in json.loads(p.read_text(encoding="utf-8"))["meshes"]})
    names = sorted(p.stem for p in CACHE.glob("SM_*.sjc") if not want or any(w in p.stem for w in want))
    if not names:
        raise RuntimeError("Build the requested nature caches before exporting")
    rows = {"Plants": [], "Rocks": [], "Vista": []}
    left = 0
    for n in names:
        if time.time() - t0 > 200:
            left += 1
            continue
        m = load(n)
        meta = dict(m.meta)
        group = meta.pop("group")
        crc = digest(m)
        o = old.get(n)
        if o and o.get("crc") == crc and (STAGE / o["file"]).is_file():
            continue
        leafy = any(s.startswith(("Leaf_", "Grass", "Reed")) for s in m.slots)
        extra = {k: v for k, v in meta.items() if k in ("crown", "inPlace", "vista", "night", "at")}
        if leafy:
            extra["foliage"] = True
        if getattr(m, "nrm", None):
            extra["normals"] = "import"
        col = meta.get("collision")
        rows[group].append(m.export(group, nanite=not n.startswith(SMALL), collision=col, crc=crc, **extra))
    for g, r in rows.items():
        if r:
            write_manifest(g, r, partial=True)
    # Keep staged assets during partial rebuilds and format changes.
    if not prune or left:
        print(f"[nature] wrote {sum(map(len, rows.values()))}, remaining {left}, {time.time() - t0:.0f}s", flush=True)
        return
    have = set(names)
    for g in rows:              # retired meshes leave the manifest and the staging folder
        p = STAGE / f"Manifest/{g}.json"
        if p.is_file():
            all_ = json.loads(p.read_text(encoding="utf-8"))["meshes"]
            gone = [q for q in all_ if q["name"] not in have]
            if gone:
                write_manifest(g, [q for q in all_ if q["name"] in have])
                for q in gone:
                    (STAGE / q["file"]).unlink(missing_ok=True)
                print(f"[nature] retired from {g}: {[q['name'] for q in gone]}", flush=True)
    print(f"[nature] wrote {sum(map(len, rows.values()))}, remaining {left}, {time.time() - t0:.0f}s", flush=True)


main(sys.argv[sys.argv.index("--") + 1:])
