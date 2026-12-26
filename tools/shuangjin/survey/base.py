"""Smooth hillside under the city: a plate fitted through streets, pads and the drawn form lines, plus the far land."""
from __future__ import annotations

import numpy as np

from tools.shuangjin.survey import shore
from tools.shuangjin.survey.drawing import form_lines
from tools.shuangjin.survey.geom import resample
from tools.shuangjin.survey.noise import fbm, ridged

CELL = 2.5
FORM_LEVELS = (13.5, 18.5, 25.0, 32.0)
E0, S0, E1, S1 = shore.EXTENT


def far_hills(e, s):
    """Believable land beyond the plan. East and south-east climb to ridges, the north-west falls to field levees."""
    rise = 33 + 0.135 * np.maximum(e - 455, 0) + 0.02 * np.maximum(e - 300, 0)
    bump = lambda x, y, h, r, q=1.0: h * np.exp(-(((e - x) / r) ** 2 + ((s - y) / (r * q)) ** 2))
    h = rise + bump(640, 395, 44, 95, 1.3) + bump(760, 160, 52, 130) + bump(560, 610, 26, 80) + bump(735, 640, 40, 110)
    h += bump(520, -60, 24, 90) + bump(640, -190, 38, 110) - bump(560, 250, 9, 70, .6) - bump(600, 520, 10, 60, .5)
    low = np.clip((90 - s) / 90, 0, 1) * np.clip((400 - e) / 260, 0, 1)      # Goldrice fields and levees
    low = low * low * (3 - 2 * low)
    h = h * (1 - low) + (5.5 + 0.035 * np.maximum(e, 0) + 0.015 * np.maximum(-s, 0)) * low
    south = np.clip((s - 560) / 150, 0, 1) * np.clip((590 - e) / 160, 0, 1)
    h = h * (1 - south) + 7 * south
    grow = np.clip((h - 14) / 40, 0, 1.3)                          # spurs and re-entrants cut into the higher hills
    return h + 4.0 * fbm(e, s, 120, 3, 5) + grow * (11 * fbm(e, s, 170, 4, 15) - 15 * np.clip(ridged(e, s, 190, 2, 25) - .62, 0, 1))


def solve(city: dict, rings: dict) -> dict[str, np.ndarray]:
    import scipy.sparse as sp
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    from scipy.sparse.linalg import spsolve
    nx, ny = int((E1 - E0) / CELL) + 1, int((S1 - S0) / CELL) + 1
    ee, ss = np.meshgrid(E0 + CELL * np.arange(nx), S0 + CELL * np.arange(ny))
    n = nx * ny
    weight, value = np.zeros(n), np.zeros(n)

    def pin(e, s, h, w):
        i = np.rint((np.asarray(e, float) - E0) / CELL).astype(int)
        j = np.rint((np.asarray(s, float) - S0) / CELL).astype(int)
        ok = (i >= 0) & (i < nx) & (j >= 0) & (j < ny)
        k = (j * nx + i)[ok]
        h = np.broadcast_to(np.asarray(h, float), i.shape)[ok]
        np.add.at(value, k, w * h)
        np.add.at(weight, k, w)

    for st in city["streets"]:
        if st["kind"] == "deck":
            continue
        p = resample(st["points"], 1.5)
        pin(p[:, 0], p[:, 1], p[:, 2], 2.0)
    for lot in city["lots"]:
        pin([lot["e"]], [lot["s"]], lot["pad"]["h"], 2.0)
    for c in city["courts"]:
        x, y = np.meshgrid(np.arange(c["e"] + 1, c["e"] + c["w"], 2.0), np.arange(c["s"] + 1, c["s"] + c["d"], 2.0))
        pin(x.ravel(), y.ravel(), c["h"], 2.0)
    ray = city["sightline"]
    a, b = np.array(ray["from"][:2]), np.array(ray["to"][:2])
    for d, h in ray["horizon"]:
        if 40 < d < 226:
            q = a + (b - a) * d / ray["length"]
            pin([q[0]], [q[1]], h, 3.0)
    for lv, ln in zip(FORM_LEVELS, form_lines()):
        q = resample(ln, 4.0)
        pin(q[:, 0], q[:, 1], lv, 0.03)
    # quay heads: the west nose stays low, the market face is level, the freight ramp lifts the north-east corner
    for e, s in resample(np.vstack([rings["island"], rings["island"][:1]]), 3.0):
        t = 2.0 if e < 84 else 4.0 if e > 150 and s > 212 else None
        if t is not None:
            pin([e], [s], t, 1.0)
    # high banks reach full height close behind the waterline
    for x, y, h in ((150, 428, 17), (120, 432, 17), (100, 455, 17), (96, 484, 18), (130, 498, 19), (165, 498, 18),
                    (205, 505, 14.5), (245, 512, 12), (290, 535, 13), (258, 262, 9.6), (262, 230, 10.2), (262, 200, 11),
                    (244, 180, 11.4), (222, 160, 10.2), (60, 384, 6), (56, 412, 6), (110, 408, 7), (75, 135, 7),
                    (44, 100, 6), (120, 129, 7.6), (185, 143, 8.2), (400, 560, 24), (330, 560, 15), (0, 5, 5),
                    (120, -10, 9), (30, -20, 6)):
        pin([x], [y], h, 0.6)
    out = (ee < -20) | (ee > 470) | (ss < -45) | (ss > 575)
    far = far_hills(ee, ss)
    weight += (out * 0.004).ravel()
    value += (out * 0.004 * far).ravel()

    one = lambda m: sp.diags([-np.ones(m - 1), np.ones(m - 1)], [0, 1], (m - 1, m))
    gx, gy = sp.kron(sp.eye(ny), one(nx)), sp.kron(one(ny), sp.eye(nx))
    lap = lambda m: sp.diags([np.ones(m - 2), -2 * np.ones(m - 2), np.ones(m - 2)], [0, 1, 2], (m - 2, m))
    lx, ly = sp.kron(sp.eye(ny), lap(nx)), sp.kron(lap(ny), sp.eye(nx))
    A = 0.02 * (gx.T @ gx + gy.T @ gy) + 0.35 * (lx.T @ lx + ly.T @ ly) + sp.diags(weight + 1e-7)
    h = spsolve(A.tocsc(), value + 1e-7 * far.ravel()).reshape(ny, nx)

    # how strongly the open ground is cut into terraces
    mask = np.ones((ny, nx), bool)
    for st in city["streets"]:
        if st["kind"] != "deck":
            p = resample(st["points"], 1.5)
            mask[np.clip(np.rint((p[:, 1] - S0) / CELL).astype(int), 0, ny - 1),
                 np.clip(np.rint((p[:, 0] - E0) / CELL).astype(int), 0, nx - 1)] = False
    for lot in city["lots"]:
        mask[int(round((lot["s"] - S0) / CELL)), int(round((lot["e"] - E0) / CELL))] = False
    dist = distance_transform_edt(mask) * CELL
    smooth = gaussian_filter(h, 2.0)
    gs, ge = np.gradient(smooth, CELL)
    slope = np.hypot(ge, gs)
    ramp = lambda x, lo, hi: np.clip((x - lo) / (hi - lo), 0, 1) ** 2 * (3 - 2 * np.clip((x - lo) / (hi - lo), 0, 1))
    reach = np.where((ee > 300) & (ss < 420), 1.0, 0.0)
    reach = gaussian_filter(reach, 6.0)
    near = 1 - ramp(dist, 11 + 7 * reach, 24 + 20 * reach)
    terrace = near * ramp(slope, 0.045, 0.10)
    wild = ramp(dist, 7, 24)                         # noise and outcrops away from gardens
    return {"h": h.astype(np.float32), "terrace": gaussian_filter(terrace, 1.0).astype(np.float32),
            "wild": gaussian_filter(wild, 1.0).astype(np.float32)}
