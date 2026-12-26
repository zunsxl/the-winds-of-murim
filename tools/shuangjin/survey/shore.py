"""Banks. Splits the drawn shoreline into quays, cliffs, slopes and landings, and continues it past the drawn sheet."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.survey.drawing import shores
from tools.shuangjin.survey.geom import inside, simplify

EXTENT = (-275.0, -225.0, 725.0, 775.0)
# Bank steepness inland of the waterline (rise per metre) and the bed level at the foot.
SLOPE = {"quay": 60.0, "landing": 60.0, "cliff": 2.3, "slope": 0.34, "flat": 0.10}
FOOT = {"quay": -1.8, "landing": -0.6, "cliff": -0.7, "slope": -0.1, "flat": -0.05}
# Continuation outside the sheet. Goldrice levee coast to the north-west, open shore to the south-east.
NORTHWEST = [(-52, 27), (-80, 14), (-118, -14), (-168, -31), (-232, -36), (-300, -58), (-420, -90)]
SOUTHEAST = [(640, 920), (598, 815), (540, 742), (478, 690), (418, 655), (376, 624)]


def _round(points, n=3):
    p = np.asarray(points, float)
    for _ in range(n):
        q = np.empty((2 * len(p) - 2, 2))
        q[0::2], q[1::2] = p[:-1] * .75 + p[1:] * .25, p[:-1] * .25 + p[1:] * .75
        p = np.vstack([p[:1], q, p[-1:]])
    return p


def land_rings() -> dict[str, np.ndarray]:
    raw = shores(1.5)
    main = raw["mainland"]
    if math.dist(main[0], main[-1]) < 1e-6:
        main = main[:-1]
    # drawn coast runs from (350, 598) round to (-36, 29); replace the sheet frame by the far land
    start = int(np.argmin(np.hypot(main[:, 0] - 350, main[:, 1] - 598)))
    drawn = main[start:]
    nw = _round([drawn[-1], *NORTHWEST])[1:]
    se = _round([*SOUTHEAST, drawn[0]])[:-1]
    far = np.array([(-420, -400), (1000, -400), (1000, 920)], float)
    ring = np.vstack([simplify(drawn, 0.03), nw, far, se])
    return {"mainland": ring, "island": simplify(raw["island"], 0.03), "inlet": raw["inlet"]}


def kind_at(ring: str, e: float, s: float) -> str:
    if ring == "island":
        return "quay"
    if ring == "inlet":
        return "quay"
    if e < -36 or s < 40 and e < 30 or e > 350 or s > 598:
        return "flat" if e < 30 else "slope"
    if s < 137.5 and e < 75:
        return "cliff" if s > 66 else "slope"
    if s < 170 and 75 <= e < 214 and s < 160:
        return "quay"
    if 205.8 <= s <= 210.2 and e > 230:
        return "landing"
    if s > 548:
        return "slope"
    return "cliff"


def coast_segments(rings) -> dict[str, np.ndarray]:
    """Shoreline as segments with interpolated steepness and foot. The mouth of the inlet replaces the bank it cuts."""
    a, b, sa, sb, fa, fb, ka = [], [], [], [], [], [], []
    inlet = rings["inlet"]
    main = rings["mainland"]
    for name in ("mainland", "island", "inlet"):
        p = rings[name]
        n = len(p)
        fine = []
        for i in range(n):
            q0, q1 = p[i], p[(i + 1) % n]
            if max(abs(q0).max(), abs(q1).max()) >= 900 or math.dist(q0, q1) > 400:
                continue
            landing = 200 < (q0[1] + q1[1]) / 2 < 216 and q0[0] > 230
            m = max(1, int(math.ceil(math.dist(q0, q1) / (0.7 if landing else 3.0))))
            for k in range(m):
                fine.append((q0 + (q1 - q0) * k / m, q0 + (q1 - q0) * (k + 1) / m))
        for q0, q1 in fine:
            mid = (q0 + q1) / 2
            if name == "mainland" and inside(inlet, mid[0], mid[1]):
                continue
            if name == "inlet" and not inside(main, mid[0], mid[1]):
                continue
            k0, k1 = kind_at(name, *q0), kind_at(name, *q1)
            k = kind_at(name, *mid)
            if "landing" in (k, k0, k1) or "quay" in (k, k0, k1):
                k0 = k1 = k
            a.append(q0), b.append(q1), ka.append(k)
            sa.append(math.log(SLOPE[k0])), sb.append(math.log(SLOPE[k1])), fa.append(FOOT[k0]), fb.append(FOOT[k1])
    return {"a": np.array(a), "b": np.array(b), "sa": np.array(sa), "sb": np.array(sb), "fa": np.array(fa),
            "fb": np.array(fb), "kind": np.array(ka)}


def steepen(coast, places):
    """Raise the cliff grade where a building or street stands close to the edge, so rock carries it and not a tall wall.

    places: rows of (e, s, level). The grade eases out along the shore on both sides."""
    p = np.asarray(places, float)
    mid = (coast["a"] + coast["b"]) / 2
    need = np.full(len(mid), 0.0)
    for i in np.flatnonzero(coast["kind"] == "cliff"):
        d = np.maximum(np.hypot(p[:, 0] - mid[i, 0], p[:, 1] - mid[i, 1]) - 0.8, 0.7)
        need[i] = min(9.0, float((p[:, 2] / d)[d < 16].max(initial=0)) * 1.15)
    grade = np.maximum(need, SLOPE["cliff"])
    dist = np.hypot(mid[:, None, 0] - mid[None, :, 0], mid[:, None, 1] - mid[None, :, 1])
    same = coast["kind"] == "cliff"
    w = np.exp(-(dist / 3.5) ** 2) * same[None, :]
    smooth = np.where(same, (w @ grade) / np.maximum(w.sum(1), 1e-9), 0)
    lg = np.log(np.maximum(smooth, 0.01))
    for i in np.flatnonzero(same):
        for end, other in (("sa", i - 1), ("sb", i + 1)):
            nb = other % len(mid)
            j = nb if same[nb] and dist[i, nb] < 8 else i
            coast[end][i] = (lg[i] + lg[j]) / 2
    return coast


def on_land(rings, e, s) -> np.ndarray:
    return (inside(rings["mainland"], e, s) & ~inside(rings["inlet"], e, s)) | inside(rings["island"], e, s)
