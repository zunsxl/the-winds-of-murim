"""Positions agreed with Infrastructure for growth on their masonry."""
from __future__ import annotations

# Soil in the bank wall's planted ledges, from Infrastructure: centre e, s and soil height. 7.4 m long, 0.75 m deep.
LEDGES = ((216.03, 363.93, 9.10), (220.60, 357.08, 9.90), (225.17, 350.22, 9.70), (229.74, 343.36, 10.59), (234.31, 336.50, 10.24),
          (238.89, 329.65, 10.94), (243.46, 322.79, 10.49), (248.03, 315.93, 11.39), (252.60, 309.08, 11.20), (257.17, 302.22, 12.27))
# Tops of the masonry bastions at the bank toe: bank, from s, to s, coping height.
FOOTINGS = (("BK-02", 352, 366, 4.6), ("BK-02", 326, 340, 5.2), ("BK-02", 300, 314, 5.6), ("BK-02", 276, 288, 6.0), ("BK-03", 218, 236, 5.0),
            ("BK-05", 188, 200, 4.8), ("BK-05", 170, 178, 4.4))
# Round opening in the slip screen, from Infrastructure: the eye on the practice floor, the opening, its radius, and how far
# the water beyond must stay clear of growth.
MOON_VIEW = {"eye": (291.0, 259.0, 11.6), "gate": (276.4, 252.9), "radius": 1.1, "bottom": 10.9, "clear": 88.0}

# One quay willow stood in front of the water in that opening. Moved along the bank after everything else is placed, so no other
# plant shifts: mesh, where the rules put it, where it stands.
MOVED = (("SM_Tree_Willow_C", (195.0, 221.5), (195.0, 212.5)),)


def in_moon_view(e, s, top, wide):
    """True where something reaching height top, wide metres in radius, would show in the opening against the water."""
    import numpy as np
    v = MOON_VIEW
    a = np.array(v["eye"][:2])
    d = np.array(v["gate"]) - a
    reach = float(np.hypot(*d))
    d /= reach
    x, y = np.asarray(e, float) - a[0], np.asarray(s, float) - a[1]
    t, off = x * d[0] + y * d[1], np.abs(x * -d[1] + y * d[0])
    low = v["eye"][2] + (v["bottom"] - v["eye"][2]) * t / reach
    return (t > reach + .3) & (t < v["clear"]) & (off < v["radius"] * t / reach + wide) & (np.asarray(top) > low)
