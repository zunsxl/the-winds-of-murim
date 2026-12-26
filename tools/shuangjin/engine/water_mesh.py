"""Blender step: the city water sheet. Fine cells near the city carry vertex waves, wide cells reach the horizon.

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/engine/water_mesh.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.meshkit import Mesh, write_manifest  # noqa: E402

CELL, HALF_X, HALF_Y, REACH = 3.0, 330.0, 330.0, 6000.0


def axis(half):
    """Even spacing inside the city, then cells that grow by a third."""
    inner = np.arange(0, half + CELL / 2, CELL)
    outer, step = [inner[-1]], CELL
    while outer[-1] < REACH:
        step *= 1.33
        outer.append(outer[-1] + step)
    side = np.concatenate([inner, outer[1:]])
    return np.concatenate([-side[:0:-1], side])


xs, ys = axis(HALF_X), axis(HALF_Y)
gx, gy = np.meshgrid(xs, ys)
points = np.stack([gx, gy, np.zeros_like(gx)], axis=2)
rows, cols = gx.shape
faces, uvs = [], []
for r in range(rows - 1):
    for c in range(cols - 1):
        quad = ((r, c), (r, c + 1), (r + 1, c + 1), (r + 1, c))
        faces.append([a * cols + b for a, b in quad])
        uvs.append(np.array([[xs[b], ys[a]] for a, b in quad]))  # metres, continuous over the whole sheet
m = Mesh("SM_CityWater")
m.add(points.reshape(-1, 3), faces, "Water", uvs=uvs, jitter=False)
write_manifest("Engine", [m.export("Engine", nanite=False, collision="none")])
print(f"WATER MESH OK {m.triangles} triangles")
