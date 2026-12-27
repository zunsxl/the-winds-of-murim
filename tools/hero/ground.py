"""Where a body may be put down: paving and floors, never props. Read from the placement tables, without Unreal.

Furniture, goods, street dressing and boats are props, by the flat outline of their bounds in the manifest. That is wider
than the piece itself, so a clear answer here is a safe one. Trees and cliffs are left out, because their bounds reach far
over open ground. Walls are not known here either: the game itself reports a body that finds no floor.
"""
from __future__ import annotations

import math
from collections import defaultdict

from tools.shuangjin.engine import tables

PROPS = {"Furniture", "Trade", "Street", "Boats"}
CELL = 500.0
BODY_CM = 34.0   # the capsule
CLEAR_CM = 2.0   # and a little air, the same 36 cm that measure.py asks of the real collision
STEP_CM = 8.0    # anything flatter than this is walked over


class Ground:
    def __init__(self):
        known, self.cells = tables.manifest_rows(), defaultdict(list)
        self.rows = tables.read()[0]["mesh"]  # every placed piece. Reading the tables takes seconds, so once is enough
        for row in self.rows:
            info = known[row["mesh"]]
            if info["group"] not in PROPS or info["collision"] == "none" or row.get("solid", True) is False:
                continue
            scale = row.get("scale", 1)
            scale = scale if isinstance(scale, list) else [scale] * 3
            low, high = ([info[key][i] * 100 * scale[i] for i in range(3)] for key in ("min", "max"))
            low[1], high[1] = -high[1], -low[1]  # manifest metres have y to the north
            x, y, z = row["at"]
            piece = (x, y, z + low[2], z + high[2], math.radians(row.get("yaw", 0.0)), low, high, row["mesh"])
            reach = math.hypot(max(abs(low[0]), abs(high[0])), max(abs(low[1]), abs(high[1]))) + 150
            for i in range(int((x - reach) // CELL), int((x + reach) // CELL) + 1):
                for j in range(int((y - reach) // CELL), int((y + reach) // CELL) + 1):
                    self.cells[i, j].append(piece)

    def nearest(self, at, low=STEP_CM, high=175.0, but=None, only=None):
        """(cm to the nearest prop between these heights above the feet, its mesh). 150 and nothing when it is further.
        `but` leaves out the piece at that place, which is the one under test. `only` looks at these meshes alone."""
        px, py, floor = at
        best = (150.0, "")
        for x, y, bottom, top, yaw, least, most, mesh in self.cells.get((int(px // CELL), int(py // CELL)), ()):
            if top < floor + low or bottom > floor + high or (but and math.dist((x, y, bottom), but) < 6) \
                    or (only and mesh not in only):
                continue
            dx, dy, c, s = px - x, py - y, math.cos(yaw), math.sin(yaw)
            u, v = dx * c + dy * s, dy * c - dx * s
            gap = math.hypot(max(least[0] - u, 0, u - most[0]), max(least[1] - v, 0, v - most[1]))
            best = min(best, (gap, mesh))
        return best

    def is_clear(self, at):
        return self.nearest(at)[0] >= BODY_CM + CLEAR_CM

    def line_is_clear(self, a, b, radius, low, high):
        """True when a sphere of this radius slides from a to b between these heights without meeting a prop."""
        count = max(1, math.ceil(math.dist(a, b) / 15))
        return all(self.nearest([p + (q - p) * i / count for p, q in zip(a, b)], low, high)[0] >= radius
                   for i in range(count + 1))
