"""Wall lanterns at the foot and head of the Canal Warehouse freight stair."""
from tools.shuangjin.common import frame
from tools.shuangjin.dressing import lights


def placements():
    """The open stairwell has no floor in the room survey. Anchor both lights to its west posts."""
    lot = next(q for q in frame.load_city()["lots"] if q["id"] == "D2-01")
    meshes, lamps = [], []
    # Lot metres, south positive. Face east, with the spill just under each shade.
    for south, height in ((2.5, 4.90), (-2.5, 8.04)):
        meshes.append({"mesh": "SM_Lantern_Bracket", "at": lights.at(lot, -11.61, south, height),
                       "yaw": lot["yaw"] - 90, "owner": lot["id"], "role": "stair-lantern",
                       "dry": True, "solid": False, "shadow": False, "cull": 5000})
        lamps.append(lights.light(lot, -11.61 + .46, south, height - .55, "Room", 450, 640, 2950,
                                  shadow=True, source=14))
    # The west wall has barred openings in both storeys alongside the
    # unboxed flight (warehouse.build, west ground bay and loft gable).
    # Aim down the treads from inside the bars, away from the street.
    for south, height, yaw, pitch, outer, radius, lumens in (
        (1.8, 2.30, 17, -46, 36, 255, 6),
        (1.3, 5.95, -44, -63, 18, 435, 7.2),
        (-1.3, 5.95, -50, -47, 25, 375, 8.8),
    ):
        row = lights.light(lot, -11.54, south, height, "Window", lumens, radius, 8200, source=24)
        lamps.append(dict(row, cone=[lot["yaw"] + yaw, pitch, outer]))
    # Return from the open hoist well and the barred stair, along the rack aisle.
    for east, yaw in ((-1.65, -180), (-9.35, 0)):
        lamps.append(dict(owner=lot["id"], room="D2-01_Storage", kind="Window",
                          at=lights.at(lot, east, 0, 2.55), cone=[yaw, -33, 28], diffuse=.65,
                          radius=470, kelvin=8200, sourceRadius=40, shadow=False))
    return meshes, lamps
