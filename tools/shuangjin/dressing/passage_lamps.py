"""Bracket lanterns for the Guildhall stair, the inn landing and the warehouse aisle."""
from tools.shuangjin.common import frame
from tools.shuangjin.dressing import lights


def placements():
    """Pair each bracket with a warm pool on the passage side of its support."""
    lots = {lot["id"]: lot for lot in frame.load_city()["lots"]}
    meshes, rows = [], []

    def bracket(room, mount, cone, lumens, radius, south_shift=0):
        lot = lots[room.split("_")[0]]
        east, south, height, yaw = mount
        meshes.append({"mesh": "SM_Lantern_Bracket", "at": lights.at(lot, east, south, height),
                       "yaw": lot["yaw"] + yaw, "owner": lot["id"], "room": room,
                       "role": "passage-lantern", "dry": True, "solid": False, "shadow": False, "cull": 5000})
        # The shade hangs 46 cm out from the plate. Start the cone below its lower rim.
        row = lights.light(lot, east, south + south_shift, height - .55, "Room", lumens, radius,
                           3000, source=14, push=(yaw, .46))
        rows.append(dict(row, room=room, cone=cone))

    # Mount in lot metres (east, south, height, yaw), cone in world degrees.
    # The newel stands just inside the flight. Bring the spill south over the first approach.
    bracket("D3-02_StairFoot", (12.455, -3.20, 3.86, 90), [140, -76, 9], 4.32, 415, south_shift=.15)
    bracket("D4-01_Landing", (5.127, -4.92, 11.80, 90), [-180, -80, 16], 17.23, 277)
    bracket("D2-01_Storage", (-6.80, .835, 3.03, 180), [-90, -83, 29], 11.55, 360)
    return meshes, rows
