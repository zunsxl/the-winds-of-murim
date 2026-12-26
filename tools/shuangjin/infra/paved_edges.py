"""Faces, kerbs and rails where one paved level ends above another.

A road that climbs across a flat apron, or a lane beside a court, leaves its own edge standing over the lower floor. The
survey records walls against soil only, so these edges had neither a face nor a kerb. Each one gets a low dressed wall
outside the paving, a kerb that a wheel cannot ride over, and a rail where the fall is dangerous. The levels stay as
surveyed. Stairs keep their own cheeks and rails, and an edge that already has a surveyed wall is left alone.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.common.meshkit import Mesh
from tools.shuangjin.infra import forks
from tools.shuangjin.infra import stone as st
from tools.shuangjin.infra.kit import save

DROP = .18            # one public riser; anything lower is a kerb stone that the paving already has
KERB = .12            # upstand above the upper paving
RAIL = .90            # the fall that needs a rail, as on the retaining walls
STAND = .27           # wall line outside the paved edge, so the road keeps its width
STEP = .25
HOUSE, DOOR = .45, 1.4
# Edges the general rule leaves out: beside a door path, or shorter than it looks for. Name, then the wall line with the
# fall on its left as (east, south, upper paving, lower paving). Every one stands outside the path it guards.
GAPS = (
    ("Well court at the foot of ST-53", ((365.90, 158.85, 24.0, 21.85), (365.90, 159.85, 24.0, 21.85))),
    ("D1-01 door ramp, west", ((65.63, 256.80, 2.21, 2.0), (65.63, 252.90, 2.21, 2.0))),
    ("D1-01 door ramp, east", ((68.37, 253.30, 2.21, 2.0), (68.37, 256.65, 2.21, 2.0))),
    ("D1-08 door path", ((92.73, 230.10, 2.31, 2.0), (92.69, 229.40, 2.31, 2.0), (92.43, 228.75, 2.31, 2.0))),
    ("Market loop at the apron", ((74.24, 273.97, 2.205, 2.0), (73.29, 273.76, 2.165, 2.0))),
)


def _sides(c, stairs=False):
    """Edges worth measuring: both sides of every street, and the rims of courts and paved terraces.

    Yields sample points, the unit normal away from the upper paving at each, and the owner's name."""
    for t in c["streets"]:
        if t["kind"] == "deck" or t["kind"] == "stair" and not stairs:
            continue
        p = np.array(t["points"], float)
        for a, b in zip(p, p[1:]):
            fall, a, b = abs(a[2] - b[2]), a[:2], b[:2]
            run = math.dist(a, b)
            if run < .5 or t["kind"] == "stair" and fall > .15 * run:  # a flight has its cheeks
                continue
            u = (b - a) / run
            d = np.linspace(0, run, max(2, math.ceil(run / STEP) + 1))
            for side in (-1, 1):
                n = np.array([-u[1], u[0]]) * side
                yield a + u * d[:, None] + n * t["width"] / 2, np.tile(n, (len(d), 1)), t["id"]
    rims = [(np.array([(q["e"], q["s"]), (q["e"] + q["w"], q["s"]), (q["e"] + q["w"], q["s"] + q["d"]), (q["e"], q["s"] + q["d"])], float),
             "court " + q["id"]) for q in c["courts"]]
    rims += [(np.array(q["poly"], float), q["id"]) for q in c["terraces"]]
    for poly, name in rims:
        x, y = poly.T
        out = 1 if np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) > 0 else -1
        for a, b in zip(poly, np.roll(poly, -1, axis=0)):
            run = math.dist(a, b)
            u = (b - a) / run
            d = np.linspace(0, run, max(2, math.ceil(run / STEP) + 1))
            yield a + u * d[:, None], np.tile(np.array([u[1], -u[0]]) * out, (len(d), 1)), name


def edges(c, g):
    """[{id, line: [[e, s, top, foot] ...], guard}] with the low side on the left, like the surveyed walls."""
    from tools.shuangjin.survey.geom import door_point, lot_rect, seg_dist
    walls = [(np.array(p, float)[:2], np.array(q, float)[:2]) for r in c["retaining"] if r["kind"] in ("garden", "retaining")
             for p, q in zip(r["line"], r["line"][1:])]
    flights = [(np.array(f["from"], float)[:2], np.array(f["to"], float)[:2], f["width"] / 2) for f in c["stairs"]]
    doors = [(np.array(door_point(x), float), np.array(x["approach"]["to"][:2], float)) for x in c["lots"]]
    houses = [lot_rect(x) for x in c["lots"]]
    found = []
    for p, n, name in _sides(c):
        hi, zh = g.surface(*(p - n * .05).T)
        lo, zl = g.surface(*(p + n * .06).T)
        far = g.surface(*(p + n * (STAND + .1)).T)[1]
        ok = np.isin(zh, (3, 5)) & np.isin(zl, (3, 4, 5)) & np.isin(far, (3, 4, 5)) & (hi - lo >= DROP)
        for i in np.flatnonzero(ok):
            q = p[i] + n[i] * STAND
            near = lambda rows, reach: any(seg_dist(a, b, *p[i])[0] < reach for a, b, *_ in rows)
            ok[i] = not (near(walls, .5) or near(doors, DOOR)
                         or any(seg_dist(a, b, *p[i])[0] < w + .40 for a, b, w in flights)
                         or any(seg_dist(a, b, *q)[0] < HOUSE for r in houses for a, b in zip(r, np.roll(r, -1, axis=0))))
        i = 0
        while i < len(p):
            if not ok[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(p) and ok[j + 1]:
                j += 1
            if j > i and math.dist(p[i], p[j]) >= .5:
                line = np.column_stack([p[i:j + 1] + n[i:j + 1] * STAND, hi[i:j + 1] + KERB, lo[i:j + 1]])
                u = line[-1, :2] - line[0, :2]
                if u[1] * n[i][0] - u[0] * n[i][1] < 0:                # keep the fall on the left
                    line = line[::-1]
                found.append({"id": f"PE-{len(found) + 1:02d}", "edge": name, "line": line.round(3).tolist(),
                              "guard": bool((hi - lo)[i:j + 1].max() >= RAIL)})
            i = j + 1
    for name, line in GAPS:
        found.append({"id": f"PE-{len(found) + 1:02d}", "edge": name, "line": [[e, s, high + KERB, low] for e, s, high, low in line],
                      "guard": max(q[2] - q[3] for q in line) >= RAIL})
    for name, line in forks.rows():
        found.append({"id": f"PE-{len(found) + 1:02d}", "edge": name, "line": line, "guard": False})
    return found


def build(c, g):
    from tools.shuangjin.infra.walls import Run, coping, end_face, face, guard_rail
    rows = edges(c, g)
    if not rows:
        return []
    m = Mesh("SM_PavedEdges")
    for row in rows:
        r = Run(row["line"])
        rng = np.random.default_rng(int.from_bytes(row["id"].encode(), "little") % 2 ** 31)
        foot, top = lambda u, r=r: r.foot(u) - .35, lambda u, r=r: r.top(u) - .10
        face(m, r, foot, top, rng, "ashlar", 0, .02, size=(.18, .30), thick=.24)
        for u in (0.0, r.len):
            if float(top(u) - foot(u)) > .3:
                end_face(m, r, float(foot(u)), float(top(u)), rng, u, .03, -.24, size=(.18, .30))
        coping(m, r, lambda u, r=r: r.top(u), rng, .30, .12, .05)
        high = np.array([r.top(u) - KERB - r.foot(u) for u in np.linspace(0, r.len, 40)]) >= RAIL * .75
        if row["guard"]:
            at = np.linspace(0, r.len, 40)[high]
            if at[-1] - at[0] > .8:
                guard_rail(m, r, lambda u, r=r: r.top(u), rng, float(at[0]), float(at[-1]), "timber")
        for a in np.arange(0, r.len, 2.0):
            b = min(a + 2.0, r.len)
            rail = 1.0 if row["guard"] and high.any() and at[0] - .1 <= (a + b) / 2 <= at[-1] + .1 else 0.0
            m.hull_points([r.at(u, o, z) for u in (a, b) for o in (.05, -.25) for z in (float(r.foot(u)) - .3, float(r.top(u)) + rail)])
    forks.fill(m)
    from tools.shuangjin.infra.walls import weather
    st.tint(m, 0, weather(True, .35, 17, grime=.25))
    save(m.name, "Walls", m, collision="hulls")
    return [m.name]
