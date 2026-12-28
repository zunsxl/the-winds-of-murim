"""T_SJ_Lamps: where the lamp of the nearest street lantern hangs, for every cell of a grid over the city.

The light of a lantern is a point in the open beside its paper, so a blind or a tassel can be a hand's breadth from it.
Materials with a LampReach look the lamp up here. Rebuild after lights_dressing.json changes:
  python tools/shuangjin/surface/build_textures.py SJ_Lamps
A cell of 1.17 m holds the lamp's offset from its centre in R and G, and its height in B (high byte) and A (low byte).
"""
from __future__ import annotations

import json

SPAN, PX = 60000.0, 512             # cm across, as in T_SJ_Shelter
STEP, RISE, FLOOR = 1.5, .25, -6000.0
REACH = 130.0                       # cm. No slot may ask for more than this
SHADER = {"LAMP_SPAN": SPAN, "LAMP_PX": float(PX), "LAMP_STEP": STEP, "LAMP_RISE": RISE, "LAMP_FLOOR": FLOOR}


def table(points) -> np.ndarray:
    """(PX, PX, 4) bytes. A cell takes the nearest lamp in plan, if any part of the cell lies within REACH of it."""
    import numpy as np                                             # the editor reads only the constants above
    out = np.zeros((PX, PX, 4), np.uint8)
    out[..., 3] = 1                                                # an importer may wipe the colour where alpha is 0
    cell = SPAN / PX
    best = np.full((PX, PX), np.inf)
    mid = (np.arange(PX) + .5) * cell - SPAN / 2
    for x, y, z in points:
        dx, dy = x - mid[None, :], y - mid[:, None]
        near = np.hypot(np.maximum(np.abs(dx) - cell / 2, 0), np.maximum(np.abs(dy) - cell / 2, 0)) <= REACH
        d = np.hypot(dx, dy)
        take = near & (d < best)
        best[take] = d[take]
        high = int(round((z - FLOOR) / RISE))
        out[take, 0] = np.broadcast_to(np.round(dx / STEP) + 128, take.shape)[take]
        out[take, 1] = np.broadcast_to(np.round(dy / STEP) + 128, take.shape)[take]
        out[take, 2], out[take, 3] = high >> 8, max(high & 255, 1)
    return out


def find(tab, p) -> np.ndarray:
    """The lamp a surface at p would read, as in the shader."""
    import numpy as np
    cell = SPAN / PX
    at = np.clip(((np.asarray(p[:2]) / SPAN + .5) * PX).astype(int), 0, PX - 1)
    q = tab[at[1], at[0]].astype(float)
    return np.array([*((at + .5) * cell - SPAN / 2 + (q[:2] - 128) * STEP), (q[2] * 256 + q[3]) * RISE + FLOOR])


def street_lamps():
    from tools.shuangjin.common.frame import STAGE
    rows = json.loads((STAGE / "Placements/lights_dressing.json").read_text(encoding="utf-8"))["rows"]
    return [r["at"] for r in rows if r["kind"] == "Threshold"]


def lamps():
    from PIL import Image
    from tools.shuangjin.surface.tex import OUT
    points = street_lamps()
    Image.fromarray(table(points), "RGBA").save(OUT / "T_SJ_Lamps.png", optimize=True)
    print(f"T_SJ_Lamps {len(points)} lamps", flush=True)
