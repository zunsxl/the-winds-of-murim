"""Give non-blocking cloth, signs and other visible props room even where the physics sweep is clear."""
from __future__ import annotations

import json
import math

import numpy as np
from scipy.spatial.transform import Rotation

from tools.shuangjin.arch.landmarks import den
from tools.shuangjin.common.frame import STAGE, lot_to_plan, ue
from .passages import RADIUS_CM
from .survey import PITCH


def dressing():
    meshes = {}
    for group in ("Furniture", "Street", "Trade"):
        table = json.loads((STAGE / f"Manifest/{group}.json").read_bytes())
        meshes.update((row["name"], row) for row in table["meshes"])
    for district in range(1, 7):
        for group in ("rooms_dressing", "dressing"):
            table = json.loads((STAGE / f"Placements/{group}_D{district}.json").read_bytes())
            for row in table["rows"]:
                if row.get("solid") is False:
                    yield row, meshes[row["mesh"]]


def bounds(row, mesh):
    """Local render bounds in metres to an upright box in world cm. Keep the yaw for thin panels."""
    corners = np.array([mesh["min"], mesh["max"]]) * row.get("scale", 1) * [100., -100., 100.]
    half = np.ptp(corners, axis=0) * .5
    tilt = Rotation.from_euler("YX", (-row.get("pitch", 0), -row.get("roll", 0)), degrees=True)
    yaw = (row["yaw"] + 180) % 360 - 180
    center = tilt.apply(corners.mean(axis=0))
    center = row["at"] + Rotation.from_euler("Z", yaw, degrees=True).apply(center)
    return center, abs(tilt.as_matrix()) @ half, yaw


def sails(city):
    # The den has two cloth panels baked into the fixture mesh in addition to the dressed sail and net.
    # kit.banner ripples by up to 3.5 cm. Only its lower batten has a hull.
    lot = next(lot for lot in city["lots"] if lot["id"] == "D1-01")
    for x, y, width, height, yaw, _ in den.DRYING_SAILS:
        at = ue(*lot_to_plan(lot, x, -y), lot["floor"] + den.PLATE - .3 - height / 2)
        yield np.array(at), np.array([50 * width, 4, 50 * height]), lot["yaw"] - yaw


def clearance_boxes(city):
    # In feet coordinates the moving body occupies 22..172 cm above the floor, as in FMurimFooting.
    # Expand once here so the same boxes can protect unscripted joins at runtime.
    for center, half, yaw in sails(city):
        yield expanded(center, half, yaw)
    for row, mesh in dressing():
        yield expanded(*bounds(row, mesh))


def expanded(center, half, yaw):
    return np.r_[center - [0, 0, 97], half + [RADIUS_CM, RADIUS_CM, 75], yaw].round(2)


def exclude_dressing(ground, boxes):
    for box in boxes:
        center, half = box[:3], box[3:6]
        xy = half[:2] + PITCH  # rounding a diagonal to the nearest grid column
        # The measured floor can differ from the straight line between endpoints by up to
        # the 3 cm contact tolerance, especially beside goods laid directly on sloping paving.
        rows = ground.window(center, np.linalg.norm(xy), half[2] + 3)
        if len(rows):
            c, s = math.cos(math.radians(box[6])), math.sin(math.radians(box[6]))
            local = (ground.xyz[rows, :2] - center[:2]) @ [[c, -s], [s, c]]
            ground.open[rows[(abs(local) <= xy).all(axis=1)]] = False
