"""Finds one-sided or open geometry that can be seen. Unreal draws only front faces, Blender previews draw both.

  python tools/shuangjin/arch/backfaces.py [lot ids...]

Each cached shell is viewed from about 25 places: eye height on eight sides at 7 m, crouching at the wall, under the eaves looking
out and up, from above, and inside up to five rooms. A pixel counts when the nearest surface shows its back. Reports the share of building
pixels and the parts responsible. Exit status 1 when any view shows more than 0.1 %.
"""
from __future__ import annotations

import collections
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.common import cache_data  # noqa: E402
from tools.shuangjin.arch.softview import raster  # noqa: E402

LIMIT = .001
SHELLS = ROOT / os.environ.get("SJ_SHELLS", "Saved/arch/shells")


def look(P, eye, target, w=400, h=225, lens=80.0):
    f = target - eye
    f = f / np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    q = P - eye
    c = np.stack([q @ r, q @ u, q @ f], -1)
    near, z = .05, c[..., 2]
    front = (z > near).sum(1)
    ids = np.nonzero(front == 3)[0]
    out, who = [c[ids]], [ids]
    for i in np.nonzero((front == 1) | (front == 2))[0]:      # clip at the lens, a dropped wall would look like a hole
        poly, t = [], c[i]
        for p, q2 in zip(t, np.roll(t, -1, 0)):
            if p[2] > near:
                poly.append(p)
            if (p[2] > near) != (q2[2] > near):
                poly.append(p + (q2 - p) * (near - p[2]) / (q2[2] - p[2]))
        for j in range(1, len(poly) - 1):
            out.append(np.array([[poly[0], poly[j], poly[j + 1]]]))
            who.append(np.array([i]))
    c, ids = np.concatenate(out), np.concatenate(who)
    c[..., 2] = np.maximum(c[..., 2], near)
    k = w / 2 / math.tan(math.radians(lens) / 2)
    xy = np.stack([w / 2 + c[..., 0] / c[..., 2] * k, h / 2 - c[..., 1] / c[..., 2] * k], -1)
    _, ib, _ = raster(xy, -1 / c[..., 2], w, h)
    return ids[ib[ib >= 0]]


def audit(name):
    m = cache_data.loads((SHELLS / f"{name}.sjc").read_bytes())
    v = np.vstack(m.v)
    T, S = [], []
    for f, s in zip(m.faces, m.fmat):
        for i in range(1, len(f) - 1):
            T.append((f[0], f[i], f[i + 1]))
            S.append(s)
    P, S = v[np.array(T)], np.array(S)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    lot = next(q for q in json.loads((ROOT / "ArtSource/Shuangjin/Crossings/city.json").read_text(encoding="utf-8"))["lots"] if q["id"] == name)
    X, Y = lot["w"] / 2, lot["d"] / 2
    A = np.array
    shots = []
    for k in range(8):
        a = math.pi / 4 * k + .3
        d = A([math.cos(a), math.sin(a), 0])
        R = 7 + abs(d[0]) * X + abs(d[1]) * Y
        shots.append(("street", d * R + [0, 0, 1.2], A([0, 0, 2.8])))
        if k % 2:
            shots.append(("above", d * R + [0, 0, 11.0], A([0, 0, 3.0])))
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        side = A([sx * (X + 1.6), sy * (Y + 1.6), 0])
        along = A([sy, sx, 0]) * (Y if sx else X) * .8
        shots.append(("low", side - along + [0, 0, .5], side * .8 + along * .6 + [0, 0, .6]))
        wall = A([sx * (X + .42), sy * (Y + .42), 0]) * A([abs(sx), abs(sy), 0])
        shots.append(("eave", wall - along * .8 + [0, 0, 1.7], wall * 1.12 + along * .2 + [0, 0, 4.6]))
    rooms = json.loads((ROOT / "Staging/Crossings/Placements/rooms_houses.json").read_text(encoding="utf-8"))["lots"]
    info = next(q for q in rooms if q["lot"] == name)
    wells = [w["well"] for w in info["stairs"]]
    for r in info["rooms"][:5]:
        e0, s0, e1, s1 = r["rect"]
        if min(e1 - e0, s1 - s0) > 1.0:
            c = A([(e0 + e1) / 2, -(s0 + s1) / 2, r["floor"] + 1.6])
            for g in (1,):
                eye = c + A([e1 - e0, 0, 0]) * .3 * g
                if not any(w[0] - .1 < eye[0] < w[2] + .1 and w[1] - .1 < -eye[1] < w[3] + .1 for w in wells):    # not inside the closed flight
                    shots.append(("room", eye, eye - A([g, .25 * g, -.10])))
    worst, parts = {}, collections.Counter()
    for kind, eye, target in shots:
        hit = look(P, eye, target)
        back = np.einsum("ij,ij->i", n[hit], P[hit, 0] - eye) > 1e-9
        share = back.mean() if len(hit) else 0
        worst[kind] = max(worst.get(kind, 0), float(share))
        if share > LIMIT:
            for t in hit[back]:
                q = (n[t] / max(np.linalg.norm(n[t]), 1e-9)).round(0).astype(int)
                parts[(kind, m.slots[S[t]], "nxyz"[1 + int(np.argmax(np.abs(q)))] + "-0+"[1 + int(q[np.argmax(np.abs(q))])], *P[t].mean(0).round(0).astype(int).tolist())] += 1
    return name, worst, parts.most_common(12)


def main(ids):
    names = ids or sorted(p.stem for p in SHELLS.glob("*.sjc"))
    with ProcessPoolExecutor(14) as ex:
        res = []
        for r in ex.map(audit, names):
            res.append(r)
            if len(res) % 25 == 0:
                print(len(res), "of", len(names), flush=True)
    kinds = ("street", "above", "low", "eave", "room")
    bad = [r for r in res if max(r[1].values()) > LIMIT]
    for name, w, p in sorted(bad, key=lambda r: -max(r[1].values()))[:16]:
        print(name, {k: f"{v * 100:.2f}%" for k, v in w.items() if v > LIMIT}, p[:5])
    tally = collections.Counter()
    for _, _, p in res:
        for k, c in p:
            tally[k[:3] + (k[5],)] += c
    print("by view, material, height:", tally.most_common(16))
    print("checked", len(res), "shells, worst share per view:", {k: f"{max(r[1].get(k, 0) for r in res) * 100:.3f}%" for k in kinds}, "| over the limit:", len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
