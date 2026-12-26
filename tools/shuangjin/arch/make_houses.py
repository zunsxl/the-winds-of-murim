"""Build all ordinary shells in parallel, then export them in Blender.

  python tools/shuangjin/arch/make_houses.py build [lot ids...]    meshes to Saved/arch/shells, JSON tables to Staging
  python tools/shuangjin/arch/make_houses.py export [lot ids...]   queues Blender jobs for the shells that changed, writes FBX and manifest
  python tools/shuangjin/arch/make_houses.py status                lists shells whose FBX is out of date
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import hashlib
import json
import subprocess
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.arch.houses import House, context  # noqa: E402
from tools.shuangjin.common import cache_data, frame  # noqa: E402

CACHE = ROOT / os.environ.get("SJ_SHELLS", "Saved/arch/shells")     # set SJ_SHELLS to work beside a set others are reading


def one(job):
    lot, joined, canopy = job
    try:
        h = House(lot, canopy, joined)
        mesh = h.build()
        path, data = CACHE / f"{lot['id']}.sjc", cache_data.dumps(mesh)
        if not path.is_file() or path.read_bytes() != data:      # other builders read these: never half-written, untouched when equal
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
        e = {"lot": lot["id"], "name": mesh.name, "tris": mesh.triangles, "hulls": len(mesh.hulls), "rooms": h.rooms_out, "doors": h.door_rows(frame.lot_to_plan, frame.ue),
             "smoke": [list(map(float, p)) for p in h.smoke], "ridge": h.roof.ridge_z, "joints": getattr(h, "joints", 0)}
        return e
    except Exception:
        return {"lot": lot["id"], "error": traceback.format_exc()}


def build(ids):
    city = frame.load_city()
    ctx = context(city)
    lots = [q for q in city["lots"] if q["family"] != "landmark" and (not ids or q["id"] in ids)]
    CACHE.mkdir(parents=True, exist_ok=True)
    t = time.time()
    with ProcessPoolExecutor(10) as ex:
        res = list(ex.map(one, [(q, *ctx[q["id"]]) for q in lots]))
    bad = [r for r in res if "error" in r]
    for r in bad[:4]:
        print(r["lot"], "\n".join(r["error"].splitlines()[-5:]))
    good = [r for r in res if "error" not in r]
    tris = sorted(r["tris"] for r in good)
    print(f"{len(good)} shells, {len(bad)} failed, {time.time() - t:.0f} s, triangles {tris[0]}..{tris[len(tris) // 2]}..{tris[-1]}, hulls up to {max(r['hulls'] for r in good)}")
    print("shells with two skins meeting on one wall, joints covered:", " ".join(r["lot"] for r in good if r["joints"]))
    if not ids and not bad:
        by = {q["id"]: q for q in lots}
        P = frame.STAGE / "Placements"
        frame.write_json(P / "rooms_houses.json", {"schemaVersion": 1, "lots": [r["rooms"] for r in good]})
        frame.write_json(P / "doors_houses.json", {"schemaVersion": 1, "table": "doors_houses", "rows": [d for r in good for d in r["doors"]]})
        rows = [{"mesh": r["name"], "at": [round(v, 2) for v in frame.ue(by[r["lot"]]["e"], by[r["lot"]]["s"], by[r["lot"]]["floor"])], "yaw": by[r["lot"]]["yaw"], "owner": r["lot"], "cull": 0} for r in good]
        frame.write_json(P / "houses.json", {"schemaVersion": 1, "table": "houses", "rows": rows})
        fx = []
        for r in good:
            for h in r["rooms"]["hooks"]:
                if h["kind"] == "smoke":
                    q = by[r["lot"]]
                    e, s = frame.lot_to_plan(q, h["at"][0], h["at"][1])
                    fx.append({"kind": "Chimney", "at": [round(v, 2) for v in frame.ue(e, s, q["floor"] + h["at"][2])], "owner": r["lot"]})
        frame.write_json(P / "effects_houses.json", {"schemaVersion": 1, "table": "effects_houses", "rows": fx})
        print("tables written:", len(rows), "shells,", sum(len(r["doors"]) for r in good), "doors,", len(fx), "flues")
    return 1 if bad else 0


def stale():
    """Shells whose FBX was not written from the cached mesh, by the digest kept in the manifest."""
    path = frame.STAGE / "Manifest/Houses.json"
    rows = {r["owner"]: r for r in json.loads(path.read_text(encoding="utf-8"))["meshes"]} if path.is_file() else {}
    return [p.stem for p in sorted(CACHE.glob("*.sjc")) if rows.get(p.stem, {}).get("source") != hashlib.md5(p.read_bytes()).hexdigest()
            or not (frame.STAGE / rows[p.stem]["file"]).is_file()]


def status(_):
    if not any(CACHE.glob("*.sjc")):
        raise RuntimeError("Build the house caches before checking or exporting them")
    old = stale()
    print(f"{len(list(CACHE.glob('*.sjc')))} shells, {len(old)} not exported from the current mesh:", " ".join(old))
    return 1 if old else 0


def export(ids):
    ids = ids or set(stale())
    if not ids:
        return status(ids)
    names = sorted(p.stem for p in CACHE.glob("*.sjc") if not ids or p.stem in ids)
    if set(ids) - set(names):
        raise RuntimeError(f"Missing house caches: {sorted(set(ids) - set(names))}")
    step = 52
    for i in range(0, len(names), step):
        rc = subprocess.run([sys.executable, str(ROOT / "tools/shuangjin/common/dcc.py"), "blender", str(ROOT / "tools/shuangjin/arch/export_job.py"), "houses", *names[i:i + step]]).returncode
        if rc:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit({"build": build, "export": export, "status": status}[sys.argv[1]](set(sys.argv[2:])))
