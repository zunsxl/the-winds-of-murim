"""Atlas cells from tools/shuangjin/surface/ATLASES.md as (u at left, v at root, u at right, v at tip) and card metres."""
from __future__ import annotations

INSET = .004


def cell(row, col, w=1, h=1, hang=False):
    u0, u1 = col / 4 + INSET, (col + w) / 4 - INSET
    v0, v1 = 1 - (row + h) / 4 + INSET, 1 - row / 4 - INSET
    return (u0, v1, u1, v0) if hang else (u0, v0, u1, v1)


def strip(row, col, k):
    """One of four single blades sharing a cell."""
    u = col / 4 + k / 16
    return (u + .002, 1 - (row + 1) / 4 + INSET, u + 1 / 16 - .002, 1 - row / 4 - INSET)


BROAD = {"full": [cell(r, c) for r in (0, 1) for c in range(4)], "edge": [cell(2, c) for c in range(4)],
         "ivy": [cell(3, 0)], "cabbage": [cell(3, 1)], "bean": [cell(3, 2)], "litter": [cell(3, 3)]}
PERSIMMON = {"full": BROAD["full"], "edge": BROAD["edge"], "small": [cell(3, c) for c in (1, 2, 3)]}    # col 0 carries the fruit's colour swatch in its corner
MAPLE = {**PERSIMMON, "small": [cell(3, c) for c in range(4)]}
PINE = {"full": [cell(r, c) for r in range(3) for c in range(4)], "radial": [cell(3, c) for c in range(4)]}
BAMBOO = {"full": BROAD["full"], "edge": BROAD["edge"], "blade": [cell(3, c) for c in range(4)]}
WILLOW = {"strand": [cell(0, c, 1, 3, True) for c in range(4)], "end": [cell(3, c, 1, 1, True) for c in range(4)]}
GRASS = {"tall": [cell(0, c, 1, 2) for c in range(4)], "short": [cell(2, c) for c in range(4)],
         "blade": [strip(3, 0, k) for k in range(4)], "fern": [cell(3, 1)], "weed": [cell(3, 2)], "seed": [cell(3, 3)]}
REED = {"plume": [cell(0, c, 1, 3) for c in (0, 1)], "leaf": [cell(0, c, 1, 3) for c in (2, 3)],
        "blade": [strip(3, 0, k) for k in range(4)], "tip": [cell(3, 1)], "low": [cell(3, c) for c in (2, 3)]}
