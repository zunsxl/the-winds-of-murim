"""DEC-167 survey pairs for the six districts, in the same plan metres as views.py.

Keep the two ends of a walk fixed across presets, hours and weather. These are
inspection stops. The stills alone cannot establish continuous passage.
"""
from __future__ import annotations

import math

from tools.shuangjin.common.frame import ue

# Existing weak approach and the reverse from its destination. The aim height
# is absolute, while the camera height is the surface before the eye offset.
_LANES = {
    "D1": ("lane-D1-packing", (105, 237, 3.04, 98.8, 254.6, 4.55)),        # ST-10
    "D2": ("lane-D2-south", (145, 318, 3.98, 149.4, 281.9, 5.4)),          # ST-12
    "D3": ("lane-D3-west", (98, 81, 8.0, 103.3, 108.3, 9.22)),             # ST-15
    "D4": ("lane-D4-back", (302, 306, 9.98, 339.8, 311.3, 14.35)),         # ST-28
    "D5": ("lane-D5-upper", (366, 58, 29.62, 384.5, 79.1, 33.11)),         # ST-30
    "D6": ("lane-D6-climb", (248, 420, 10.75, 219.0, 449.9, 15.56)),       # ST-38
}

# Dressed room ID, surveyed street approach, clear floor position, centre
# of the opening and its outward yaw. The sling shed has an open bay.
_ROOMS = {
    "D1": ("D1-02_R1", (88, 227, 2.0), (90.991, 208.040, 2.15), (89.354, 214.166), None),
    "D2": ("D2-12_R2", (131.74, 251.71, 3.738), (131.946, 241.481, 4.138), (130.112, 245.145), 81.09),
    "D3": ("D3-21_R2", (102.9, 54.34, 8.642), (105.266, 63.949, 9.042), (102.281, 60.764), -95.6),
    "D4": ("D4-24_R2", (352.03, 227.46, 14.931), (358.491, 236.590, 15.331), (355.369, 233.488), -120.65),
    "D5": ("D5-05_R2", (337.94, 125.99, 23.434), (334.760, 117.389, 24.134), (335.496, 120.534), 76.83),
    "D6": ("D6-08_R2", (187.23, 392.39, 5.99), (180.081, 400.315, 6.54), (184.114, 397.378), -43.92),
}

# Route bends between the fixed camera stops. The sling shed turns
# east inside the central bay, between the chest and the posts. The tea
# room turns off ST-04d below the stair cheek, then faces its porch steps.
DISTRICT_APPROACH_TURNS = {
    "D1-02_R1": ((89.128, 213.471, 2.15), (92.409, 212.405, 2.15)),
    "D4-24_R2": ((351.043, 228.043, 14.904), (352.427, 230.477, 15.031), (353.845, 230.916, 15.031)),
}

# Begin 60 cm inside the closed tea room. Turn left beyond the leaf's
# reach, follow the window aisle and round the tables by the tea chest.
DISTRICT_ROOM_TURNS = {
    "D4-24_R2": ((355.675, 234.004, 15.331), (356.037, 234.615, 15.331), (359.310, 232.676, 15.331),
                 (360.625, 234.895, 15.331), (360.063, 235.810, 15.331)),
}

# Turn in place to see the worker's task. An open door and the work surface
# can be more than a horizontal field of view apart, particularly at the loom.
_WORK = {
    "D1": (88.343, 209.857, 2.773),    # Open ledger on the freight chest
    "D2": (131.712, 244.715, 5.288),   # Balance at the tea counter
    "D3": (103.422, 63.791, 9.926),    # Seal set on the desk
    "D4": (353.586, 234.732, 16.428),  # Tea caddies on the serving counter
    "D5": (336.582, 117.386, 25.134),  # Loom, one metre above its base
    "D6": (184.795, 399.476, 7.364),   # Open watch scroll
}

# Both banks of the freight crossing are separate decisions. At the south
# crossing the existing crown view already looks back toward the landing.
_EDGES = {
    "D1": ((98, 257, 3.16), (132.3, 251.620, 3.748)),                  # ST-02 freight to tea
    "D2": ((140.052, 181, 6.429), (140.896, 132.008, 7.982)),          # ST-00c north deck
    "D3": ((141, 126, 8.0), (169.03, 101, 8.0)),                       # ST-00d customs yard
    "D4": ((300.5, 228.33, 10.942), (341, 234, 14.63)),                # ST-22a gallery to well branch
    "D5": ((323.2, 156.5, 17.328), (279, 165, 13.58)),                 # ST-03a downhill supplies
    "D6": ((183, 388, 5.6), (168.634, 344.902, 8.0)),                  # ST-58a south landing
}


def _door_pose(opening, floor, yaw):
    """Stand on the porch, 1.15 m outside the inward-swinging pair, facing its centre."""
    x, y, z = ue(*opening, floor + 1.6)
    angle = math.radians(yaw)
    return (round(x + 115 * math.cos(angle), 1), round(y + 115 * math.sin(angle), 1),
            round(z, 1), round((yaw + 180) % 360, 2), 0.0)


def _toward(start, end):
    return (*start, *end[:2], round(end[2] + 1.4, 3))


DISTRICT_VIEWS = {}
DISTRICT_WORK_VIEWS = {}
DISTRICT_OPEN_DOORS = {}
DISTRICT_DOOR_IDS = {}
DISTRICT_PAIRS = {}  # Weak approach, ordinary room, working connection. Each is (out, back).

for district, (lane, reverse) in _LANES.items():
    prefix = f"district-{district}-"
    back = prefix + "return"
    DISTRICT_VIEWS[back] = reverse

    room, street, inside, opening, yaw = _ROOMS[district]
    entry, exit_view, work = prefix + "room-in", prefix + "room-out", prefix + "work"
    for name, position in ((entry, street), (exit_view, inside)):
        DISTRICT_VIEWS[name] = (*position, *opening, round(inside[2] + 1.2, 3))
    DISTRICT_WORK_VIEWS[work] = (*inside, *_WORK[district])
    if yaw is not None:
        poses = (_door_pose(opening, inside[2], yaw),)
        for name in (entry, exit_view, work):
            DISTRICT_OPEN_DOORS[name] = poses
            DISTRICT_DOOR_IDS[name] = room.split("_")[0] + "_Door_01"

    a, b = _EDGES[district]
    edge = prefix + "edge-out"
    return_edge = "SJ-01-crown" if district == "D6" else prefix + "edge-back"
    DISTRICT_VIEWS[edge] = _toward(a, b)
    if district != "D6":
        DISTRICT_VIEWS[return_edge] = _toward(b, a)
    DISTRICT_PAIRS[district] = ((lane, back), (entry, exit_view), (edge, return_edge))
