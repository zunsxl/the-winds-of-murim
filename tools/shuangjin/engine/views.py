"""Review cameras in plan metres. Eye height is 1.6 m above the surface given with each view.

Each entry: name -> (east, south, surface, look east, look south, look height). The first part of the name selects a
family, so `--views SJ-02` runs all twelve stops of that walk.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.frame import ue  # noqa: E402
from tools.shuangjin.engine.district_views import DISTRICT_OPEN_DOORS, DISTRICT_VIEWS, DISTRICT_WORK_VIEWS  # noqa: E402

EYE = 1.6
WALK = ((210, 367, 6.4), (250, 307, 8.4), (264, 286, 9.4), (274, 271, 10.0), (274, 259, 10.0), (280, 259, 10.0))
BEACON = (151, 470, 34.0)

VIEWS = {
    "SJ-01-crown": (168.634, 344.902, 8.0, 183, 388, 7.0),
    "SJ-01-landing": (183, 388, 5.6, 210, 367, 7.6),
    "SJ-01-arch": (190.0, 338.0, 0.35, 168.6, 345.1, 3.6),  # standing in the skiff
}
for index, (e, s, h) in enumerate(WALK):
    if index + 1 < len(WALK):
        ne, ns, nh = WALK[index + 1]
        VIEWS[f"SJ-02-{index}-out"] = (e, s, h, ne, ns, nh + 1.5)
    else:
        VIEWS[f"SJ-02-{index}-out"] = (e, s, h, 300, 259, 11.8)  # Turn toward the hall.
    if index:
        pe, ps, ph = WALK[index - 1]
        VIEWS[f"SJ-02-{index}-back"] = (e, s, h, pe, ps, ph + 1.4)
    else:
        VIEWS[f"SJ-02-{index}-back"] = (e, s, h, 183, 388, 6.6)
VIEWS |= {
    "SJ-03-centre": (291, 259, 10.0, *BEACON[:2], 24.0),
    "SJ-03-mid": (285, 259, 10.0, *BEACON[:2], 24.0),
    "SJ-03-west": (282, 259, 10.0, *BEACON[:2], 24.0),
    "SJ-03-water": (291, 259, 10.0, 276.44, 252.90, 11.6),  # toward the round opening in the slip screen
    "SJ-04-court": (297.5, 259, 10.0, 310, 259, 11.8),
    "SJ-04-hall": (308.0, 259, 10.9, 318, 256, 12.0),
    "SJ-04-exit": (314.0, 260, 10.9, 296, 259, 11.0),
    "SJ-04-open-court": (297.5, 259, 10.0, 310, 259, 11.8),
    "SJ-04-open-exit": (314.0, 259, 10.9, 296, 259, 11.0),
    "SJ-05-street": (301.0, 281.5, 10.7, 284, 275.5, 11.6),
    "SJ-05-ridge": (283.5, 272.8, 10.0, 303, 280.5, 12.0),
    "arrival-boat": (-34, 252, 0.4, 70, 250, 5.0),
    "arrival-gap": (6, 352, 0.4, 150, 347, 5.5),
    "wharf-hoist": (47.5, 247.5, 2.0, 35.7, 224.3, 6.5),
    "wharf-yard": (60, 236, 2.0, 82, 226, 5.0),
    "wharf-quay": (47, 246, 2.0, 66, 262, 4.0),
    "market-turn": (169.5, 306.5, 4.0, 179, 281, 5.6),
    "market-lane": (167, 306, 4.0, 158, 322, 5.4),
    "inspection-yard": (146, 99, 8.0, 172, 78, 11.0),
    "lantern-workshops": (347.2, 306, 13.45, 357, 279.5, 15.0),
    "teahouse-interior": (294, 201, 11.25, 292, 186, 13.4),
    "teahouse-upper": (286.5, 200, 15.65, 296, 188, 14.4),
    "well-court": (351.3, 158.3, 24.0, 366, 146, 26.0),
    "orchard-stair": (374, 163.5, 21.9, 396, 141, 28.0),
    "shrine": (160, 456, 20.0, 146, 446, 23.0),
    "tower": (170, 458.5, 20.0, 151, 470, 31.0),
    # Ordinary back lanes, two per district, so weak places are judged too.
    "lane-D1-packing": (98.8, 254.6, 3.15, 105, 237, 4.6), "lane-D1-freight": (116.4, 219.4, 3.53, 105, 237, 4.6),
    "lane-D2-north": (143.7, 217.8, 4.0, 148.5, 246, 5.4), "lane-D2-south": (149.4, 281.9, 4.0, 145, 318, 5.4),
    "lane-D3-west": (103.3, 108.3, 7.82, 98, 81, 9.5), "lane-D3-hill": (262.3, 63.2, 14.44, 301, 35, 20.2),
    "lane-D4-back": (339.8, 311.3, 12.95, 302, 306, 11.6), "lane-D4-south": (332.2, 376.7, 16.62, 319, 345, 15.1),
    "lane-D5-garden": (349.8, 202.3, 17.19, 341, 234, 16.2), "lane-D5-upper": (384.5, 79.1, 31.71, 366, 58, 31.2),
    "lane-D6-climb": (219.0, 449.9, 14.16, 248, 420, 12.4), "lane-D6-shore": (240.5, 383.5, 8.29, 249, 395, 11.0),
    "overview": (18, 512, 118.0, 210, 262, 4.0),
    "overview-north": (30, 40, 95.0, 230, 262, 6.0),
}
# Doors to open before a view and to close after it: Unreal poses in front of each leaf, within reach.
HALL_DOORS = ((7916.0, -1540.0, 1220.0, 0.0, 0.0), (7916.0, -1660.0, 1220.0, 0.0, 0.0))
BASE_VIEWS = tuple(VIEWS)  # also identifies the earlier 55-stop inspection run
VIEWS.update(DISTRICT_VIEWS)
VIEWS.update(DISTRICT_WORK_VIEWS)
OPEN_DOORS = {"SJ-04-open-court": HALL_DOORS, "SJ-04-open-exit": HALL_DOORS, **DISTRICT_OPEN_DOORS}
CONTROL_ONLY = ("SJ-03-water", *DISTRICT_WORK_VIEWS)  # detail studies outside the main walk
# Separate close studies. Don't silently change the numbered review walks.
STUDIES = {
    # The registered yard view is under the canopy, with its own sheltered paving below frame.
    "customs-canopy": (146, 104.3, 8.03, 146, 97.5, 9.3),
    "warehouse-climb": (165.40, 230.26, 6.76, 165.40, 227.42, 8.98),
    "warehouse-return": (165.40, 226.6, 8.70, 165.40, 230.26, 7.44),
    "customs-climb": (146.29, 65.88, 9.83, 150.58, 65.88, 13.16),
    "customs-return": (151.15, 65.88, 12.80, 146.29, 65.88, 10.40),
    "SJ-04-shadow": (293.5, 259, 10.0, 297.5, 259, 10.7),
    "SJ-04-south": (309, 259, 10.9, 314.4, 265.2, 12.8),
    # Same eye and pitch. Keep the striking post while the paper shade passes the right edge.
    "SJ-04-away": (309, 259, 10.9, 317.156, 260.04, 12.8),
    "tea-landing": (248.9, 208, .8, 255, 208, 2.4),
    "tea-descent": (271.6, 208, 10.8, 254.5, 208, 2.5),
}
HOME_VIEW = "SJ-01-crown"


def pose(name):
    """Unreal centimetres and degrees: x, y, z, yaw, pitch."""
    e, s, h, le, ls, lh = STUDIES[name] if name in STUDIES else VIEWS[name]
    x, y, z = ue(e, s, h + EYE)
    lx, ly, lz = ue(le, ls, lh)
    flat = math.hypot(lx - x, ly - y)
    return (round(x, 1), round(y, 1), round(z, 1), round(math.degrees(math.atan2(ly - y, lx - x)), 3),
            round(math.degrees(math.atan2(lz - z, flat)), 3))


HOME = pose(HOME_VIEW)


def select(spec):
    """Comma separated names or name prefixes. Empty or 'all' means every view."""
    if spec in ("", "all"):
        return list(VIEWS)
    chosen = []
    for part in spec.split(","):
        found = [part] if part in STUDIES else [n for n in VIEWS if n == part or n.startswith(part + "-")]
        if not found:
            raise SystemExit(f"unknown view {part}. Known: {', '.join(VIEWS)}")
        chosen += [n for n in found if n not in chosen]
    return chosen
