"""Find visible walls, screens, rails and fittings that a walker can pass through because they have no collision.

  python -m tools.shuangjin.arch.landmarks.solidity [names]

At every storey the render triangles between shin and shoulder are drawn in plan. A fault is a place where the hulls would let the centre of a
walker stand inside them. Trim close to a solid wall therefore never counts, and a thin screen without a hull does. Built in memory.
"""
from __future__ import annotations

import importlib
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import binary_dilation, find_objects, label

from tools.shuangjin.arch.landmarks import doorways, stairways
from tools.shuangjin.arch.landmarks.build import NAMES
from tools.shuangjin.arch.landmarks.check import blocked

BODY = .3                   # half the width of a walker
BAND = (.45, 1.7)           # above a step, below a lintel
CELL = stairways.CELL
REACH = .8                  # walls between rooms and porches stand within this of a room record
SOFT = ("Cloth", "Rope", "Paper_Lantern", "Straw")     # hangings and nets give way
SPECK = .10, .0125            # length and area in metres. Smaller remains are lamp tassels, props and rope ends


def survey(place):
    """Every fault as (storey level, plan rectangle x0, y0, x1, y1, part names), in and just around the recorded rooms."""
    out = []
    both = np.concatenate(list(place["parts"].values()))
    lo, hi = both.min((0, 1))[:2] - .5, both.max((0, 1))[:2] + .5
    window = (*lo, *hi)
    for z in place["levels"]:
        seen = {n: stairways.draw(t, z + BAND[0], z + BAND[1], window) for n, t in place["parts"].items()}
        any_ = np.logical_or.reduce(list(seen.values()))
        x = lo[0] + (np.arange(any_.shape[1]) + .5) * CELL
        y = lo[1] + (np.arange(any_.shape[0]) + .5) * CELL
        flat = np.ptp(both[..., 2], axis=1) < .02
        floor = binary_dilation(stairways.draw(both[flat], z - .13, z + .13, window), iterations=4)
        inside = np.zeros_like(floor)
        for r in place["rooms"]:
            if abs(r["floor"] - z) < .3:
                e0, s0, e1, s1 = r["rect"]
                inside |= ((x > e0 - REACH) & (x < e1 + REACH))[None] & ((y > -s1 - REACH) & (y < -s0 + REACH))[:, None]
        through = any_ & floor & inside
        ys, xs = np.nonzero(through)
        through[ys, xs] = ~blocked(place["hulls"], z, x[xs], y[ys], BODY, BAND)
        marks, _ = label(binary_dilation(through, iterations=4))
        for i, box in enumerate(find_objects(marks)):
            mine = (marks[box] == i + 1) & through[box]
            sy, sx = np.nonzero(mine)
            x0, x1, y0, y1 = x[box[1].start + sx.min()], x[box[1].start + sx.max()], y[box[0].start + sy.min()], y[box[0].start + sy.max()]
            if max(x1 - x0, y1 - y0) > SPECK[0] and mine.sum() * CELL ** 2 > SPECK[1]:
                out.append((z, tuple(round(float(v), 2) for v in (x0, y0, x1, y1)), [n for n, m in seen.items() if (m[box] & mine).any()]))
    return out


def measured(name):
    L = importlib.import_module(f"tools.shuangjin.arch.landmarks.{name}").build()
    parts = {}
    for m in L.parts.values():
        faces = [f for f, k in zip(m.faces, m.fmat) if not m.slots[k].startswith(SOFT)]
        parts[m.name] = doorways.triangles(faces, np.vstack(m.v))
    return survey({"parts": parts, "hulls": [h for m in L.parts.values() for h in m.hulls], "rooms": L.rooms,
                   "levels": sorted({round(r["floor"], 3) if r["floor"] > .3 else 0.0 for r in L.rooms})})


def main(args):
    names = args or list(NAMES)
    with ProcessPoolExecutor(4) as ex:
        found = list(ex.map(measured, names))
    for name, rows in zip(names, found):
        print(f"{name}: {len(rows) or 'solid'}")
        for z, box, parts in rows:
            print(f"    z {z:.2f} x {box[0]:.2f}..{box[2]:.2f} y {box[1]:.2f}..{box[3]:.2f} {' '.join(parts)}")
    return 1 if any(found) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
