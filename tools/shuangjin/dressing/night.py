"""Who is home after dark, and which thresholds carry a lamp. One dominant doorway per view, dark intervals between."""
from __future__ import annotations

import math
import random
from functools import lru_cache

from tools.shuangjin.common import frame

HOME = {"D1": .45, "D2": .55, "D3": .4, "D4": .7, "D5": .62, "D6": .7}
LATE = ("Guest", "lodg", "hostel", "Pilgrim", "Watch", "Keeper", "Cook", "Noodle", "Dumpling", "Tea room", "Physician", "Tea shelter")
EARLY = ("Registry", "Archive", "Clerk", "Exchange", "store", "shed", "Weigh", "Boatwright", "Net loft", "Survey")
DUTY = ("D1-03", "D2-04")                      # the quay's duty door facing the water, the porcelain counter at the market turn
GAP = 17.0                                     # metres between two lit thresholds
RED = {"D6-18"}                                # the pilgrims' turn. The teahouse and the landing hang their own.
SHADOW = ("D4-10", "D4-07", "D4-34", "D4-13", "D4-09", "D2-03", "D2-06", "D2-22", "D2-16", "D3-07", "D3-10", "D5-06", "D5-02", "D6-18", "D6-05")


@lru_cache(1)
def plan() -> tuple[frozenset, dict]:
    """-> (occupied lots, {lot: lantern size} for lit thresholds)."""
    lots = [q for q in frame.load_city()["lots"]]
    home, want = set(), []
    for q in lots:
        r = random.Random(q["id"] + ":night").random()
        p = HOME[q["id"][:2]] + (.35 if any(w in q["use"] for w in LATE) else 0) - (.35 if any(w in q["use"] for w in EARLY) else 0)
        if r < p or q["id"] in SHADOW or q["id"] in DUTY or q["family"] == "landmark":
            home.add(q["id"])
        if q["family"] != "landmark":
            want.append((-9 if q["id"] in DUTY else (0 if q["id"] in SHADOW else 1) + (0 if any(w in q["use"] for w in LATE) else 1) + r, q))
    lit, at = {}, [(q["te"], q["ts"]) for q in lots if q["id"] in ("D4-01", "D4-02", "D3-01", "D2-01", "D1-01")]
    for score, q in sorted(want, key=lambda t: t[0]):
        if q["id"] in home and all(math.dist(a, (q["te"], q["ts"])) > GAP for a in at):
            at.append((q["te"], q["ts"]))
            lit[q["id"]] = "Red_Pair" if q["id"] in RED else "Large" if any(w in q["use"] for w in ("Guest", "Lantern", "Cook")) else "Medium" if score < 2.4 else "Small"
    return frozenset(home), lit


# Rooms whose floor lamp would stand by a wall that is seen from outside. Its light had to be cut to a small pool with a hard edge, so a paper
# lantern hangs over the room instead: {room: (east, south)} in the house's own metres. The places are the best of a grid under lampfit.fit.
HUNG = {
    "D3-06_R2": (.23, -.19), "D3-09_R2": (.24, -.17), "D3-16_R2": (.24, -.13), "D3-25_R2": (.24, -.10), "D3-44_R2": (1.62, -.34), "D4-13_R2": (1.44, -.02), "D4-20_R2": (.03, 0.),
    "D4-30_R2": (1.26, -.10), "D4-31_R2": (-.78, .22), "D4-33_R2": (1.44, .50), "D4-39_R2": (2.04, .06), "D6-13_R2": (-1.86, 1.16), "D6-14_R2": (-2.31, .59), "D6-16_R2": (-1.31, -1.16),
    "D6-17_R2": (.14, .90), "D6-27_R2": (-2.14, -.55), "D6-28_R2": (-.16, -.50), "D6-29_R2": (.04, -.26), "D6-30_R2": (2.39, .57), "D6-33_R2": (-1.09, 1.13)}
HEAD = 2.05                                    # clear height under a lantern hung in a room, metres
# Nobody is home, yet one lamp was left to burn low: {room: (prop, lumens, reach in cm)}. An occupied shop has 230 lumens.
LEFT = {"D3-21_R2": ("Lamp_Oil", 60, 360)}

OUT = {"Lamp_Floor": "Lamp_Floor_Out", "Lamp_Oil": "Lamp_Oil_Out", "Candle": "Candle_Out", "Candlesticks_Pair": "Candlesticks_Pair_Out"}
