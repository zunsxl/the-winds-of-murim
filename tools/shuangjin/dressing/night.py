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


OUT = {"Lamp_Floor": "Lamp_Floor_Out", "Lamp_Oil": "Lamp_Oil_Out", "Candle": "Candle_Out", "Candlesticks_Pair": "Candlesticks_Pair_Out"}
