"""Structural checks on the cached shells: envelope, eaves limits, clear doors, stairs, rooms.  python tools/shuangjin/arch/check.py

Exits 1 on any finding that is not listed in ACCEPTED, and on an entry there that no longer applies.
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import collections
import itertools
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.arch.houses import ORNAMENT  # noqa: E402
from tools.shuangjin.common import cache_data, frame  # noqa: E402


# Bays narrower than the 1.1 m this check asks for, with the least width each may have. They are not rooms or routes: each is a
# single flush bay beside the entrance porch, open to the room behind across its whole width, and used from that room to store
# or display goods. A 0.8 m body can step in. Widening one would move the porch and the street door.
ACCEPTED = {"D3-08_R3": .88, "D3-31_R3": .91, "D3-41_R3": 1.05, "D3-43_R4": 1.01, "D3-47_R4": .90, "D3-49_R4": 1.04, "D3-49_R5": 1.04}


def planes(p):
    p = np.unique(np.round(p, 5), axis=0)
    t = np.array(list(itertools.combinations(range(len(p)), 3)))
    n = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    k = np.linalg.norm(n, axis=1)
    n, t = n[k > 1e-7] / k[k > 1e-7, None], t[k > 1e-7]
    d = np.sum(n * p[t[:, 0]], 1)
    s = n @ p.T - d[:, None]
    a, b = (s < 1e-4).all(1), (s > -1e-4).all(1)
    return np.concatenate([n[a], -n[b]]), np.concatenate([d[a], -d[b]])


def obstructions(v, room):
    """Parts standing in a gallery walk between ankle and head height. Rail, posts and wall face stay within 10 cm of its edge."""
    x0, y0, x1, y1 = room["rect"]
    z = v[:, 2] - room["floor"]
    return v[(v[:, 0] > x0 + .10) & (v[:, 0] < x1 - .10) & (-v[:, 1] > y0 + .10) & (-v[:, 1] < y1 - .10) & (z > .10) & (z < 1.8)]


_leaves = {}


def struck(mesh, q, doors):
    """Doors whose leaves touch the shell anywhere between shut and fully open: [(door, first angle)]."""
    from tools.shuangjin.arch.landmarks import doorways

    if not _leaves:
        _leaves.update(doorways.built_leaves())
    tri, out = doorways.of_mesh(mesh), []
    for d in doors:
        at, axes = doorways.door_frame({"lot": q, "floor": q["floor"]}, d)
        near = ((tri.min(1) < at + (3, 3, 3.5)) & (tri.max(1) > at - (3, 3, .5))).all(1)
        hits = doorways.swing(d, doorways.leaf_frame(_leaves[d["leaf"]]), (tri[near] - at) @ axes)
        if hits:
            out.append((d["id"], min(deg for _, deg, _ in hits)))
    return out


def check(job):
    q, rm, doors = job
    return findings(cache_data.loads((ROOT / os.environ.get("SJ_SHELLS", "Saved/arch/shells") / f"{q['id']}.sjc").read_bytes()), q, rm, doors)


def findings(mesh, q, rm, doors):
    """Findings on one lot, listed by kind."""
    lot, bad = q["id"], collections.defaultdict(list)
    v = np.vstack(mesh.v)
    if not np.isfinite(v).all():
        bad["nan"].append(lot)
    hi = v[v[:, 2] > .3]
    for s, a, sg, half in (("E", 0, 1, q["w"] / 2), ("W", 0, -1, q["w"] / 2), ("N", 1, 1, q["d"] / 2), ("S", 1, -1, q["d"] / 2)):
        out = (hi[:, a] * sg).max() - half - q["eaves"][s]
        if out > (ORNAMENT if q["eaves"][s] > .05 else .03):
            bad["overhang"].append((lot, s, round(float(out), 2)))
    H = [planes(h) for h in mesh.hulls]
    B = [(h.min(0), h.max(0)) for h in mesh.hulls]

    def blocked(e, s, z):
        p = np.array([e, -s, z])
        return any((p > lo).all() and (p < up).all() and (n @ p - d < -.01).all() for (n, d), (lo, up) in zip(H, B))
    for d in doors:
        x, y, z = d["at"]
        e, s, _ = frame.plan(x, y)
        r = math.radians(-q["yaw"])
        de, ds = e - q["e"], s - q["s"]
        le, ls = de * math.cos(r) - ds * math.sin(r), de * math.sin(r) + ds * math.cos(r)
        a = math.radians(d["yaw"] - q["yaw"])
        f = np.array([math.cos(a), math.sin(a)])
        g = np.array([-f[1], f[0]])
        for t in (-.9, -.45, 0, .45, .9):
            for k in (-.6, 0, .6):
                c = np.array([le, ls]) + f * t + g * k * d["width"] / 200
                if any(blocked(*c, z / 100 - q["floor"] + h) for h in (.35, 1.2, 1.9)):
                    bad["door blocked"].append((d["id"], t, k))
    if hit := struck(mesh, q, doors):
        bad["door leaf strikes the building"] += hit
    for st in rm["stairs"]:
        a, b = np.array(st["foot"]), np.array(st["top"])
        u = (b - a) / np.linalg.norm(b - a)
        w = np.array([-u[1], u[0]])
        for t in np.linspace(-.8, np.linalg.norm(b - a) + .8, 24):
            z = min(max(t / np.linalg.norm(b - a), 0), 1) * 4.0
            for k in (-.7, 0, .7):
                if any(blocked(*(a + u * t + w * k), z + h) for h in (.5, 1.2, 1.95)):
                    bad["stair blocked"].append((lot, round(float(t), 2), k))
    for r in rm["rooms"]:
        e0, s0, e1, s1 = r["rect"]
        if min(e1 - e0, s1 - s0) < (1.1 if r["purpose"] in ("porch", "gallery", "alcove") else 2.2):
            bad["narrow"].append((r["id"], r["purpose"], round(min(e1 - e0, s1 - s0), 2)))
        if r["ceiling"] < 3.2 and r["purpose"] not in ("porch", "gallery"):
            bad["low"].append((r["id"], r["purpose"], r["ceiling"]))
        if not r["lit"] and r["purpose"] not in ("porch", "gallery"):
            bad["dark"].append((r["id"], r["purpose"]))
        if not any(o["kind"] in ("door", "open", "stair") for o in r["openings"]):
            bad["no way in"].append((r["id"], r["purpose"], [o["kind"] for o in r["openings"]]))
        if r["purpose"] == "gallery" and len(p := obstructions(v, r)):
            bad["gallery blocked"].append((r["id"], len(p), "parts from", round(float(p[:, 2].min() - r["floor"]), 2), "m"))
        if blocked((e0 + e1) / 2, (s0 + s1) / 2, r["floor"] + 1.2):
            bad["centre blocked"].append((r["id"], r["purpose"]))
    return dict(bad)


def faults(bad, rooms):
    """What is left after the accepted bays, plus accepted bays that are gone, closed to their room or no longer narrow."""
    out = {k: v for k, v in bad.items() if k != "narrow"}
    narrow = {i: (purpose, width) for i, purpose, width in bad.get("narrow", [])}
    opens = {r["id"] for q in rooms for r in q["rooms"] if any(o["kind"] == "open" and o["width"] + .02 >= narrow.get(r["id"], (0, 9))[1] for o in r["openings"])}
    fits = {i for i, (purpose, width) in narrow.items() if purpose == "alcove" and i in opens and width >= ACCEPTED.get(i, 9)}
    if set(narrow) - fits:
        out["narrow"] = [(i, *narrow[i]) for i in narrow if i not in fits]
    if set(ACCEPTED) - set(narrow):
        out["accepted but not found"] = sorted(set(ACCEPTED) - set(narrow))
    return out


def main():
    city = {q["id"]: q for q in frame.load_city()["lots"]}
    P = frame.STAGE / "Placements"
    rooms = {r["lot"]: r for r in json.loads((P / "rooms_houses.json").read_text(encoding="utf-8"))["lots"]}
    doors = collections.defaultdict(list)
    for d in json.loads((P / "doors_houses.json").read_text(encoding="utf-8"))["rows"]:
        doors[d["lot"]].append(d)
    bad = collections.defaultdict(list)
    with ProcessPoolExecutor(4) as ex:
        for found in ex.map(check, [(city[k], r, doors[k]) for k, r in rooms.items()], chunksize=4):
            for k, v in found.items():
                bad[k] += v
    left = faults(bad, rooms.values())
    for k, v in left.items():
        print("FAULT", k, len(v), v)
    print("accepted narrow bays:", len(bad["narrow"]) - len(left.get("narrow", [])), "of", len(ACCEPTED))
    print("checked", len(rooms), "shells,", sum(map(len, doors.values())), "doors,", sum(len(r["rooms"]) for r in rooms.values()), "rooms,",
          sum(map(len, left.values())), "faults")
    return 1 if left else 0


if __name__ == "__main__":
    raise SystemExit(main())
