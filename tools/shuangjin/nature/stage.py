"""Stand-in town for Nature reviews only: survey ground, paving, water masses and plain gabled volumes. Never exported."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.common.frame import CENTRE, load_city
from tools.shuangjin.nature.geo import Flora


def build():
    from tools.shuangjin.survey import ground
    city = load_city()
    out = []
    for name, step, box in (("Review_Ground_Far", 5.0, ground.EXTENT), ("Review_Ground", 1.0, (-20, -30, 470, 600))):
        e, s = np.meshgrid(np.arange(box[0], box[2] + .1, step), np.arange(box[1], box[3] + .1, step))
        h = ground.subgrade(e, s) if step < 2 else ground.height(e, s)
        m = Flora(name)
        i = np.arange(e.size).reshape(e.shape)
        q = np.stack([i[1:, :-1], i[1:, 1:], i[:-1, 1:], i[:-1, :-1]], -1).reshape(-1, 4)
        v = np.stack([e - CENTRE[0], CENTRE[1] - s, h], -1).reshape(-1, 3)
        if step > 2:
            c = v[q].mean(1)
            q = q[~((c[:, 0] > -243) & (c[:, 0] < 243) & (c[:, 1] > -323) & (c[:, 1] < 303))]
        m.raw(v, q, "Turf", v[q][:, :, :2], np.stack([.3 + 0 * v[:, 0], .2 + 0 * v[:, 0], .3 + 0 * v[:, 0], 0 * v[:, 0]], 1))
        out.append(m)
    m = Flora("Review_Town")
    for st in city["streets"]:
        p = np.array(st["points"], float)
        t = np.gradient(p[:, :2], axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-6)
        n = np.stack([-t[:, 1], t[:, 0]], 1) * st["width"] / 2
        g = np.stack([np.stack([p[:, 0] + n[:, 0] * k - CENTRE[0], CENTRE[1] - p[:, 1] - n[:, 1] * k, p[:, 2]], 1) for k in (-1, 1)], 0)
        m.grid(g, "Stone_Paver", thickness=.0)
    for c in city["courts"]:
        m.box((c["e"] + c["w"] / 2 - CENTRE[0], CENTRE[1] - c["s"] - c["d"] / 2, c["h"] - .1), (c["w"], c["d"], .2), "Stone_Paver")
    for b in city["banks"] + city["retaining"]:
        if b.get("kind") in (None, "quay"):
            L = np.array(b["line"], float)
            if len(L) > 1:
                g = np.stack([np.stack([L[:, 0] - CENTRE[0], CENTRE[1] - L[:, 1], L[:, k]], 1) for k in (3, 2)], 0)
                m.grid(g, "Stone_Rubble")
    for l in city["lots"]:
        yaw, w, d, z0 = -l["yaw"], l["w"], l["d"], l.get("floor", 0)
        H = 4.0 * l["storeys"] - .3
        o = np.array([l["e"] - CENTRE[0], CENTRE[1] - l["s"], z0])
        c, sn = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        R = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1]])
        m.box(o + [0, 0, H / 2 - 1.2], (w, d, H + 2.4), "Plaster_Lime" if hash(l["id"]) % 3 else "Timber_Dark", yaw)
        a, b = (w, d) if w >= d else (d, w)
        Q = R if w >= d else R @ np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])
        r = b * .3
        v = np.array([[x * (a / 2 + .7), y * (b / 2 + .8), H + (r if y == 0 else -.25)] for y in (-1, 0, 1) for x in (-1, 1)]) @ Q.T + o
        m.add(v, [(0, 1, 3, 2), (2, 3, 5, 4), (0, 4, 5, 1)], "Tile_Roof")
        g = np.array([[x * a / 2, y * b / 2, H + (r if y == 0 else 0)] for x in (-1, 1) for y in (-1, 0, 1)]) @ Q.T + o
        m.add(g, [(0, 2, 1), (3, 4, 5)], "Plaster_Lime")
    out.append(m)
    return out
