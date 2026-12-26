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

# Move these after scattering so the rest of the planting stays put. The first willow clears the round opening.
# The others frame the water through the two aligned court windows, yaw 151.5 to 154.5 from the same eye.
# The quay willow turns away from the shop sign and handcart. The new roots are all on level ground.
# Mesh, original position, new position, changes to the individual plant.
MOVED = (
    ("SM_Tree_Willow_C", (195.0, 221.5), (195.0, 212.5), {}),
    ("SM_Tree_Willow_B", (176.0, 315.5), (170.9, 312.0), {"yaw": 329.0, "scale": .77}),
    ("SM_Shrub_A", (261.834, 273.237), (269.2, 267.6), {"scale": .82}),
    ("SM_Grass_Patch_A", (267.989, 270.555), (265.2, 268.6), {"scale": .82}),
    ("SM_Grass_Patch_A", (268.158, 271.813), (264.1, 270.0), {"scale": .83}),
    ("SM_Grass_Tall_B", (264.663, 271.462), (264.3, 275.3), {}),
    ("SM_Grass_Tall_B", (262.311, 272.742), (263.6, 270.9), {}),
)

# The revised retaining walls moved the terrace edges. Keep the original clumps on flat soil beside them.
RESEATED = (
    # Below the bank walk the finished cliff and terrain meet at +7.17 m, below the survey crest.
    ("SM_Grass_Tall_A", (229.226, 332.786), (229.75, 332.95, 7.13), {"scale": .60}),
    ("SM_Grass_Mid_A", (155.756, 498.209), (155.756, 498.834), {}),
    ("SM_Grass_Mid_B", (233.296, 499.590), (232.796, 499.34), {}),
    ("SM_Grass_Patch_B", (214.401, 489.655), (212.276, 489.28), {}),
    ("SM_Grass_Tall_B", (136.791, 480.004), (137.416, 478.504), {}),
    ("SM_Grass_Short_A", (196.3, 293.392), (200.05, 292.142), {}),
    ("SM_Shrub_D", (213.663, 491.263), (215.05, 491.8), {"scale": .62}),
    # Make room for the freight, sail, stool and plank stack added to the yard and orchard.
    ("SM_Grass_Turf_B", (54.855, 83.579), (56.28, 83.58), {}),
    ("SM_Weed_Broad_B", (316.589, 9.685), (317.339, 9.185), {}),
    ("SM_Weed_Broad_B", (374.022, 82.249), (374.147, 82.624), {}),
    ("SM_Grass_Mid_A", (362.004, 129.281), (364.129, 131.031), {}),
)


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
