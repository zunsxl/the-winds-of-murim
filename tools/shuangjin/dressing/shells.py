"""Building shells as the dresser needs them: rooms from the published tables, posts and walls from the builders' hulls.

  python -m tools.shuangjin.dressing.shells [lot ids...]    rebuilds the ordinary shells into Saved/dressing/shells
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np

from tools.shuangjin.common import cache_data, frame
from tools.shuangjin.dressing.inputs import folder

CACHE = frame.ROOT / "Saved/dressing/shells"


def one(job):
    lot, joined, canopy = job
    try:
        from tools.shuangjin.arch.houses import House
        h = House(lot, canopy, joined)
        m = h.build()
        (CACHE / f"{lot['id']}.sjc").write_bytes(cache_data.dumps({"mesh": m, "rooms": h.rooms_out}))
        return lot["id"], h.rooms_out, None
    except Exception as e:
        return lot["id"], None, repr(e)[:200]


def rebuild(ids=()):
    from tools.shuangjin.arch.houses import context
    city = frame.load_city()
    ctx = context(city)
    CACHE.mkdir(parents=True, exist_ok=True)
    jobs = [(q, *ctx[q["id"]]) for q in city["lots"] if q["family"] != "landmark" and (not ids or q["id"] in ids)]
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(one, jobs))
    p = CACHE.parent / "rooms_local.json"
    old = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    old.update({r[0]: r[1] for r in res if r[1]})
    p.write_text(json.dumps(old), encoding="utf-8")
    print(len(jobs), "shells,", [r for r in res if r[2]][:5], "failed")


LANDMARKS = {"D1-01": "den", "D2-01": "warehouse", "D3-01": "customs", "D3-02": "guildhall", "D4-01": "teahouse", "D4-02": "hall", "D6-01": "shrine", "D6-02": "tower"}


@lru_cache(None)
def published():
    """{lot id: rooms entry} from both teammates' tables, or the local rebuild while a table is still missing."""
    out = {}
    for name in ("rooms_houses", "rooms_landmarks"):
        p = folder("Placements") / f"{name}.json"
        if p.is_file():
            out.update({r["lot"]: r for r in json.loads(p.read_text(encoding="utf-8"))["lots"]})
    p = CACHE.parent / "rooms_local.json"
    if len(out) < 213 and p.is_file():
        out = {**json.loads(p.read_text(encoding="utf-8")), **out}
    return out


SWING = {"DoubleHinged": 105.0, "CourtyardGate": 100.0}      # degrees a pair opens inward. Sliding leaves sweep no floor


@lru_cache(1)
def door_rows():
    """{lot id: rows} of both door tables: the same rows the engine hangs its leaves from."""
    out = {}
    for name in ("doors_houses", "doors_landmarks"):
        p = folder("Placements") / f"{name}.json"
        for q in json.loads(p.read_text(encoding="utf-8"))["rows"] if p.is_file() else ():
            out.setdefault(q["lot"], []).append(q)
    return out


def swings(lot):
    """Floor swept by every hinged leaf of a lot, in its own frame: [(door id, floor, hinge, along the shut leaf, inward, length, degrees)].
    Read from hinge line, width and facing of the row, so a door that moves takes its keep-out along."""
    from tools.shuangjin.common.frame import plan
    out = []
    for q in door_rows().get(lot["id"], ()):
        if q["variant"] not in SWING:
            continue
        e, s, h = plan(*q["at"])
        a = np.radians(-lot["yaw"])
        turn = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        c = turn @ [e - lot["e"], s - lot["s"]]
        b = np.radians(q["yaw"] - lot["yaw"])
        inward, along = -np.array([np.cos(b), np.sin(b)]), np.array([-np.sin(b), np.cos(b)])
        half = q["width"] / 200
        out += [(q["id"], h - lot["floor"], c + sg * along * half, -sg * along, inward, half, SWING[q["variant"]]) for sg in (-1, 1)]
    return out


def swept(leaf, e, s, pad=0.0):
    """Which points lie under the leaf somewhere between shut and fully open."""
    _, _, hinge, shut, inward, length, degrees = leaf
    x, y = np.asarray(e) - hinge[0], np.asarray(s) - hinge[1]
    a, b = x * shut[0] + y * shut[1], x * inward[0] + y * inward[1]
    r, t = np.hypot(a, b), np.degrees(np.arctan2(b, a))
    edge = np.radians(degrees)
    past = a * -np.sin(edge) + b * np.cos(edge)                  # distance beyond the open leaf
    return (r <= length + pad) & (((t >= 0) & (t <= degrees)) | (r <= pad) | (b < 0) & (b > -pad) & (a > 0) | (t > degrees) & (past < pad) & (past >= 0) & (b > 0))


@lru_cache(64)
def mesh(lot_id):
    """The shell mesh in its own Blender frame (origin on the ground floor), or None."""
    name = LANDMARKS.get(lot_id)
    if name:
        p = folder("landmarks") / f"{name}.sjc"
        if not p.is_file():
            return None
        from tools.shuangjin.common.meshkit import Mesh
        out = Mesh(name)
        for part in cache_data.loads(p.read_bytes())["meshes"]:
            out.merge(part)
        return out
    for p in (folder("shells") / f"{lot_id}.sjc", CACHE / f"{lot_id}.sjc"):
        if p.is_file():
            m = cache_data.loads(p.read_bytes())
            return m["mesh"] if isinstance(m, dict) else m
    return None


if __name__ == "__main__":
    rebuild(sys.argv[1:])
