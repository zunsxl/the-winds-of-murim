"""Structural checks on the cached shells: envelope, eaves limits, clear doors, stairs, rooms.  python tools/shuangjin/arch/check.py"""
from __future__ import annotations

import collections
import itertools
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.common import cache_data, frame  # noqa: E402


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


def main():
    city = {q["id"]: q for q in frame.load_city()["lots"]}
    P = frame.STAGE / "Placements"
    rooms = {r["lot"]: r for r in json.loads((P / "rooms_houses.json").read_text(encoding="utf-8"))["lots"]}
    doors = json.loads((P / "doors_houses.json").read_text(encoding="utf-8"))["rows"]
    bad = collections.defaultdict(list)
    for lot, rm in rooms.items():
        q = city[lot]
        mesh = cache_data.loads((ROOT / os.environ.get("SJ_SHELLS", "Saved/arch/shells") / f"{lot}.sjc").read_bytes())
        v = np.vstack(mesh.v)
        if not np.isfinite(v).all():
            bad["nan"].append(lot)
        hi = v[v[:, 2] > .3]
        for s, a, sg, half in (("E", 0, 1, q["w"] / 2), ("W", 0, -1, q["w"] / 2), ("N", 1, 1, q["d"] / 2), ("S", 1, -1, q["d"] / 2)):
            out = (hi[:, a] * sg).max() - half - q["eaves"][s]
            if out > (.16 if q["eaves"][s] > .05 else .03):
                bad["overhang"].append((lot, s, round(float(out), 2)))
        H = [planes(h) for h in mesh.hulls]
        B = [(h.min(0), h.max(0)) for h in mesh.hulls]

        def blocked(e, s, z):
            p = np.array([e, -s, z])
            return any((p > lo).all() and (p < up).all() and (n @ p - d < -.01).all() for (n, d), (lo, up) in zip(H, B))
        for d in (d for d in doors if d["lot"] == lot):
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
            for o in r["openings"]:
                if o["kind"] == "stair" and r["storey"] == 0:
                    pass
            if blocked((e0 + e1) / 2, (s0 + s1) / 2, r["floor"] + 1.2):
                bad["centre blocked"].append((r["id"], r["purpose"]))
    for k, v in bad.items():
        print(k, len(v), v[:14])
    print("checked", len(rooms), "shells,", len(doors), "doors,", sum(len(r["rooms"]) for r in rooms.values()), "rooms")


if __name__ == "__main__":
    main()
