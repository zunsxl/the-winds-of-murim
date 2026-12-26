"""Prepare Blender review plates:  python -m tools.shuangjin.dressing.plates room:D4-12_R2[:corner] street:name=D4-34,6 sheet:Trade:0 ..."""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import json
import math
import sys

import numpy as np

from tools.shuangjin.common import cache_data, frame
from tools.shuangjin.dressing import compose, library, rooms, shells, sites, streets, view, view_street

TMP = frame.ROOT / "Saved/dressing/plate_meshes"


def rel(p):
    return p.relative_to(frame.ROOT).as_posix()


def shell_path(lot_id):
    if lot_id in shells.LANDMARKS:
        TMP.mkdir(parents=True, exist_ok=True)
        p = TMP / f"{lot_id}.sjc"
        p.write_bytes(cache_data.dumps(shells.mesh(lot_id)))
        return rel(p)
    return rel(next(p for p in (shells.folder("shells") / f"{lot_id}.sjc", shells.CACHE / f"{lot_id}.sjc") if p.is_file()))


def prop(name):
    return rel(library.CACHE / f"{name}.sjc")


def room(rid, corner=None):
    lot_id = rid.split("_")[0]
    dressed = cache_data.loads(rooms.OUT.read_bytes())[lot_id]
    data = next(r for r in shells.published()[lot_id]["rooms"] if r["id"] == rid)
    items = [it for r in dressed for it in r[3]]
    here = next(r[3] for r in dressed if r[0] == rid)
    x0, y0, x1, y1 = data["rect"]
    c = int(corner) if corner else view._corner(data, here)
    p = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)][c])
    q = np.array([(x1, y1), (x0, y1), (x0, y0), (x1, y0)][c])
    d = (q - p) / np.linalg.norm(q - p)
    eye, tgt = p + d * min(.7, np.linalg.norm(q - p) * .15), p + (q - p) * .7
    z = data["floor"]
    parts = [["shell_" + lot_id, shell_path(lot_id), [0, 0, 0], 0, 1]] + [[it.prop, prop(it.prop), [it.e, -it.s, it.z], it.yaw, it.scale] for it in items]
    lamps = [[[it.e, -it.s, it.z + compose.info(it.prop)["light"][2]], 60] for it in here if "light" in compose.info(it.prop)][:5]
    lamps.append([[(x0 + x1) / 2, -(y0 + y1) / 2, z + data["ceiling"] - .35], 170])
    return {"name": rid, "parts": parts, "lamps": lamps, "eye": [eye[0], -eye[1], z + 1.6], "target": [tgt[0], -tgt[1], z + .85], "lens": 78, "sun": [38, 25]}


def street(spec):
    name, _, v = spec.partition("=")
    if v.startswith("D"):
        lot, _, back = v.partition(",")
        e, s, te, ts = view_street.door_view(lot, float(back or 5))
    else:
        e, s, te, ts = [float(q) for q in v.split(",")[:4]]
    H = sites.height()
    d = np.array([te - e, ts - s])
    d = d / np.linalg.norm(d)
    c = np.array([e, s]) + d * 18
    TMP.mkdir(parents=True, exist_ok=True)
    g = view_street.terrain_mesh(c[0], c[1], 38)
    p = TMP / f"ground_{name}.sjc"
    p.write_bytes(cache_data.dumps(g))
    parts, lamps = [["ground_" + name, rel(p), [0, 0, 0], 0, 1]], []
    see = lambda x, y, r, b: math.dist((x, y), (e, s)) < r and (np.array([x, y]) - (e, s)) @ d > -b  # noqa: E731
    dressed = cache_data.loads(rooms.OUT.read_bytes())
    for q in sites.city()["lots"]:
        if see(q["e"], q["s"], 55, 10):
            parts.append(["shell_" + q["id"], shell_path(q["id"]), [q["e"], -q["s"], q["floor"]], q["yaw"], 1])
            if see(q["e"], q["s"], 24, 8):
                for r in dressed[q["id"]]:
                    for it in r[3]:
                        if it.z < 3.2:
                            x, y = frame.lot_to_plan(q, it.e, it.s)
                            parts.append([it.prop, prop(it.prop), [x, -y, it.z + q["floor"]], q["yaw"] + it.yaw, it.scale])
    for lot, _, _, items in cache_data.loads(streets.OUT.read_bytes()):
        for it in items:
            x, y = frame.lot_to_plan(lot, it.e, it.s)
            if see(x, y, 45, 4):
                parts.append([it.prop, prop(it.prop), [x, -y, it.z + lot["floor"]], lot["yaw"] + it.yaw, it.scale])
                if it.role == "threshold":
                    lamps.append([[x, -y, it.z + lot["floor"] - .3], 60])
    local = set(view_street.city_parts(c[0], c[1], 26))
    for r in json.loads((frame.STAGE / "Placements/infra.json").read_text())["rows"]:
        path = next((frame.ROOT / "Saved/infra_cache").glob(f"*__{r['mesh']}.sjc"), None)
        if path is None:
            continue
        if r["at"][:2] == [0, 0]:
            if r["mesh"] in local:
                parts.append([r["mesh"], rel(path), [225, -275, 0], 0, 1])
            continue
        x, y, z = frame.plan(*r["at"])
        if see(x, y, 45, 5):
            parts.append([r["mesh"], rel(path), [x, -y, z], r["yaw"], 1])
    z = float(H(e, s))
    return {"name": "street_" + name, "parts": parts, "lamps": lamps[:8], "eye": [e, -s, z + 1.6], "target": [te, -ts, float(H(te, ts)) + 1.5], "lens": 75, "sun": [42, 200]}


def sheet(group, page):
    names = [n for n, r in library.catalog().items() if r["group"] == group][int(page) * 40:int(page) * 40 + 40]
    parts, x, y, row = [], 0.0, 0.0, 0.0
    for n in names:
        r = library.catalog()[n]
        w, d, h = np.array(r["max"]) - r["min"]
        if x + w > 13:
            x, y, row = 0.0, y + row + .5, 0.0
        lift = -r["min"][2] if r["mount"] in ("hang", "wall") or r.get("drape") else 0
        parts.append([n, prop(n), [x - r["min"][0], -(-y) - r["min"][1] + 0, lift], 0, 1])
        x += w + .35
        row = max(row, d)
    parts.append(["sheetground", rel(_plane()), [0, 0, 0], 0, 1])
    return {"name": f"sheet_{group}_{page}", "parts": parts, "lamps": [], "eye": [6.4, -9.5, 7.5], "target": [6.4, y * .45, 0], "lens": 62, "sun": [50, -35], "samples": 48}


def _plane():
    from tools.shuangjin.common.meshkit import Mesh
    TMP.mkdir(parents=True, exist_ok=True)
    m = Mesh("plane")
    m.box((6, 6, -.05), (60, 60, .1), "Stone_Paver")
    p = TMP / "plane.sjc"
    p.write_bytes(cache_data.dumps(m))
    return p


def main(args):
    out = {}
    for a in args:
        kind, _, rest = a.partition(":")
        out[a] = {"room": lambda q: room(*q.split(":")), "street": street, "sheet": lambda q: sheet(*q.split(":"))}[kind](rest)
    fix = lambda o: float(o) if isinstance(o, np.generic) else o  # noqa: E731
    (frame.ROOT / "Saved/dressing/plates.json").write_text(json.dumps(out, default=fix), encoding="utf-8")
    print(len(out), "plates,", [len(p["parts"]) for p in out.values()], "parts")


if __name__ == "__main__":
    main(sys.argv[1:])
