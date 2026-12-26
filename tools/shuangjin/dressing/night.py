"""Who is home after dark, and which thresholds carry a lamp. One dominant doorway per view, dark intervals between."""
from __future__ import annotations

import math
import random
from functools import lru_cache

from tools.shuangjin.common import frame

HOME = {"D1": .45, "D2": .55, "D3": .4, "D4": .7, "D5": .62, "D6": .7}
LATE = ("Guest", "lodg", "hostel", "Pilgrim", "Watch", "Keeper", "Cook", "Noodle", "Dumpling", "Tea room", "Physician", "Tea shelter")
EARLY = ("Registry", "Archive", "Clerk", "Exchange", "store", "shed", "Weigh", "Boatwright", "Net loft", "Survey")
DUTY = ("D1-03", "D2-04", "D3-21")             # the quay's duty door facing the water, the porcelain counter at the market turn, the cutter of customs marks
# Shops at half past six in the rain. A courier takes letters until the gates close, supper, medicine and incense are sold after work: they
# keep a lamp in the room, not one more on the street. The dry trades have put up their shutters, so their rooms are dark on purpose.
OPEN = ("Courier house", "Tea shop", "Cake shop", "Herb shop", "Incense shop")
SHUT = ("Dyer", "Grain factor", "Bookbinder", "Tailor", "Parasol shop", "Sandal maker", "Boot repair")
GAP = 17.0                                     # metres between two lit thresholds
RED = {"D6-18"}                                # the pilgrims' turn. The teahouse and the landing hang their own.
# Doorstep lanterns that cast a real shadow. Each stands before a room or an eave that is seen from the walk and would be lit through the wall.
CASTS = ("D2-04", "D2-13", "D2-21", "D3-21", "D4-10", "D4-19", "D4-24", "D5-02", "D6-05", "D6-30")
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
    return frozenset(home | {q["id"] for q in lots if q["use"] in OPEN}), lit


# Rooms whose floor lamp would stand by a wall that is seen from outside. Its light had to be cut to a small pool with a hard edge that left
# the door dark, so a paper lantern hangs over the room instead: {room: [(east, south)]} in the house's own metres. The places come from
#   python -m tools.shuangjin.dressing.lampfit [rooms]      which tries a grid of them, and lampfit.unlit() says what a room must reach
HUNG = {
    "D2-02_R2": [(-0.27, 0.44)], "D2-02_R4": [(0.53, -1.77)], "D2-03_R2": [(0.13, -0.53)], "D2-03_R5": [(-0.27, 0.28)], "D2-04_R2": [(-0.25, 0.06)],
    "D2-04_R5": [(0.13, 1.06)], "D2-06_R2": [(0.13, -0.94)], "D2-09_R2": [(0.13, 0.12)], "D2-09_R4": [(-1.36, 3.12)], "D2-10_R2": [(-1.47, -0.24)],
    "D2-10_R4": [(-0.67, 1.93)], "D2-11_R2": [(0.13, -0.94)], "D2-12_R2": [(-0.27, 0.4)], "D2-12_R4": [(-1.44, -4.26)], "D2-12_R5": [(-1.32, 1.61)],
    "D2-13_R2": [(0.93, -0.14)], "D2-15_R2": [(0.59, 0.51)], "D2-15_R4": [(-1.42, 3.37)], "D2-16_R2": [(-0.27, 0.47)], "D2-16_R4": [(-1.47, -4.16)],
    "D2-16_R5": [(-1.38, 1.05)], "D2-18_R2": [(-1.42, 0.02)], "D2-18_R4": [(-1.42, -4.25)], "D2-19_R2": [(-0.6, -0.26)], "D2-19_R5": [(-0.27, 1.07)],
    "D2-19_R6": [(-0.67, -1.86)], "D2-20_R2": [(-0.27, 0.31)], "D2-21_R2": [(0.13, -0.93)], "D2-21_R4": [(-0.27, -1.37)], "D2-21_R5": [(-1.43, 1.3)],
    "D2-22_R2": [(-0.27, -0.3)], "D2-22_R5": [(-0.48, 1.29)], "D2-23_R2": [(-1.03, -0.59)], "D2-23_R5": [(-0.67, -2.5)], "D2-23_R6": [(-0.67, 1.31)],
    "D2-24_R2": [(-1.47, -0.7)], "D3-03_R2": [(-0.97, 0.12)], "D3-03_R4": [(-2.93, -2.46)], "D3-04_R2": [(1.12, 1.28)], "D3-06_R2": [(0.23, -0.19)],
    "D3-07_R4": [(1.24, -1.81)], "D3-09_R2": [(0.24, -0.17)], "D3-12_R2": [(-0.56, 0.43)], "D3-12_R4": [(2.3, 3.39)], "D3-16_R2": [(0.24, -0.13)],
    "D3-16_R3": [(-1.11, -3.55)], "D3-16_R4": [(0.11, 0)], "D3-17_R2": [(-1.09, -0.3)], "D3-17_R4": [(0.17, 2.89)], "D3-19_R2": [(-1.06, 0.29)],
    "D3-20_R4": [(0.68, 0.97)], "D3-21_R2": [(0.1, 0.59)], "D3-24_R2": [(-0.87, 0.17)], "D3-25_R2": [(0.24, -0.1)], "D3-26_R2": [(0.45, 0.49)],
    "D3-27_R2": [(0.19, -0.32)], "D3-27_R3": [(-0.97, -2.53)], "D3-27_R5": [(-0.32, 2.7)], "D3-29_R2": [(-0.49, -1.29)], "D3-35_R2": [(-1.42, -0.97), (2.69, 0.4)],
    "D3-35_R5": [(-0.6, 0.68)], "D3-36_R2": [(2.02, 1.45)], "D3-38_R2": [(-1.44, 0.49)], "D3-38_R4": [(1.06, -2.92)], "D3-39_R2": [(1.38, -1.17)],
    "D3-39_R4": [(0.8, -1.53)], "D3-40_R2": [(0.68, 0.59)], "D3-40_R4": [(0.24, 1.77)], "D3-40_R5": [(-2.47, -0.71)], "D3-44_R2": [(1.62, -0.34)],
    "D3-44_R4": [(-0.45, -2.4)], "D3-46_R2": [(0.95, 0.08)], "D3-47_R6": [(-0.97, 1.41)], "D3-48_R2": [(-0.27, -0.8)], "D3-48_R3": [(0.13, -2.86)],
    "D3-52_R2": [(-0.67, -0.98)], "D4-03_R2": [(1.87, 0.28)], "D4-04_R2": [(-0.49, 0.22)], "D4-05_R4": [(2.7, -3.26)], "D4-06_R2": [(-0.35, -0.89)],
    "D4-06_R5": [(-0.12, -2.94)], "D4-06_R6": [(-0.86, 2.49)], "D4-08_R2": [(-1.03, 0.35)], "D4-10_R2": [(0.1, -0.16)], "D4-11_R2": [(0.23, -0.03)],
    "D4-12_R2": [(-1.33, -0.71)], "D4-13_R2": [(-1.55, -0.52)], "D4-13_R4": [(-0.53, 1.75)], "D4-13_R5": [(0.07, -1.87)], "D4-14_R2": [(-1.14, 0.26)],
    "D4-15_R5": [(-1.42, 2.14)], "D4-17_R5": [(0.05, 1.27)], "D4-18_R4": [(0.04, 2.8)], "D4-19_R2": [(0.98, 1.06)], "D4-19_R3": [(-1.51, 3.64)],
    "D4-20_R2": [(0.03, 0)], "D4-21_R2": [(-1.93, 0.74)], "D4-21_R4": [(0.68, -2.27)], "D4-21_R5": [(1.04, 1.19)], "D4-22_R4": [(-0.82, 2.25)],
    "D4-23_R2": [(0.58, 0.2)], "D4-23_R5": [(-1.56, 2.52)], "D4-23_R6": [(0.03, -2.57)], "D4-24_R2": [(0.1, 0.02)], "D4-27_R2": [(0.33, 0.33)],
    "D4-27_R4": [(0.67, -2.77)], "D4-28_R2": [(-0.04, -0.26)], "D4-28_R3": [(-1.42, -2.59)], "D4-30_R2": [(1.26, -0.1)], "D4-30_R4": [(3.11, -4.71)],
    "D4-31_R2": [(-0.78, 0.22)], "D4-31_R5": [(0.86, 1.87)], "D4-31_R6": [(-0.57, -2.98)], "D4-32_R2": [(0.83, 0.52)], "D4-32_R4": [(-0.33, 2.47)],
    "D4-32_R5": [(-1.33, -2.88)], "D4-33_R2": [(-0.81, 1.39)], "D4-33_R5": [(0.42, -0.74)], "D4-34_R2": [(0.23, -0.06)], "D4-34_R4": [(0.63, 2.16)],
    "D4-34_R5": [(1.54, -1.15)], "D4-35_R2": [(1.46, -0.04)], "D4-35_R4": [(-0.2, -2.88)], "D4-36_R2": [(0.07, -0.55)], "D4-37_R2": [(-0.56, -0.04)],
    "D4-38_R2": [(-0.94, -0.49)], "D4-38_R5": [(0.09, 2.03)], "D4-39_R2": [(2.04, 0.06)], "D4-39_R4": [(0.32, -1.97)], "D4-39_R5": [(0.09, 1.36)],
    "D4-40_R4": [(0.98, -2.64)], "D4-41_R2": [(-1.03, 0.13)], "D4-41_R4": [(-1.64, 2.37)], "D4-42_R4": [(-0.04, 2.84)], "D4-44_R5": [(-0.69, -1.53)],
    "D4-44_R6": [(-0.37, 1.47)], "D4-46_R2": [(-1.03, 0.21)], "D4-46_R4": [(-0.12, -2.41)], "D4-46_R5": [(0.1, 1.36)], "D4-47_R2": [(-0.27, -0.58)],
    "D4-48_R2": [(-0.03, 0.31)], "D4-48_R3": [(-0.37, -2.46)], "D5-04_R2": [(1.32, 0.76)], "D5-05_R2": [(-2.14, -1.04), (1.6, 1.6)], "D5-05_R5": [(-0.83, 1.39)],
    "D5-06_R2": [(-1.1, -0.95)], "D5-10_R2": [(-0.37, -0.56)], "D5-13_R2": [(0.43, 0.03)], "D5-14_R2": [(0.15, 0.42)], "D5-18_R2": [(0.83, -0.74)],
    "D5-19_R2": [(-0.28, -0.16)], "D5-19_R4": [(-1.51, 2.65)], "D5-21_R2": [(-0.46, -0.86)], "D5-25_R2": [(-0.27, 0.53)], "D5-28_R2": [(0.02, -0.65)],
    "D5-29_R2": [(-0.74, -0.85)], "D5-30_R2": [(1, -0.07)], "D5-30_R4": [(1.99, 1.5)], "D5-31_R5": [(1.12, 1.53)], "D5-32_R2": [(-0.25, 0.02)],
    "D5-32_R4": [(-1.11, -4.16)], "D5-35_R2": [(-1.5, -1.05)], "D5-37_R2": [(-0.77, 0.38)], "D5-39_R2": [(0.15, 0.43)], "D5-41_R2": [(0.37, -0.45)],
    "D5-41_R4": [(-0.81, -2.81)], "D6-03_R2": [(0.74, -1)], "D6-04_R2": [(0.05, 0.51)], "D6-06_R2": [(0, -0.59)], "D6-08_R2": [(0.78, -0.21)],
    "D6-09_R2": [(-0.27, -0.02)], "D6-10_R2": [(-0.79, -0.94)], "D6-11_R2": [(0.26, -0.42)], "D6-11_R5": [(-0.07, 1.89)], "D6-11_R6": [(-1.66, -1.66)],
    "D6-12_R3": [(1.25, 2.09)], "D6-13_R2": [(-1.86, 1.16)], "D6-14_R2": [(0.9, 0.47)], "D6-15_R2": [(1.65, -1.68)], "D6-16_R2": [(-1.31, -1.16)],
    "D6-17_R2": [(0.14, 0.9)], "D6-18_R2": [(-0.27, 0.61)], "D6-19_R2": [(0.63, -0.81)], "D6-20_R2": [(0.36, -0.21)], "D6-20_R3": [(-0.66, 1.62)],
    "D6-21_R2": [(-1.67, -0.41)], "D6-22_R2": [(0.24, -1.51)], "D6-23_R2": [(0, -0.08)], "D6-25_R2": [(0.56, 1.66)], "D6-26_R2": [(-1, 1.72)],
    "D6-27_R2": [(1.14, -0.75)], "D6-28_R2": [(-0.16, -0.5)], "D6-29_R2": [(0.04, -0.26)], "D6-29_R5": [(-0.67, 1.58)], "D6-30_R2": [(2.39, 0.57)],
    "D6-31_R2": [(0.27, 0.13)], "D6-32_R2": [(-0.51, -0.59)], "D6-33_R2": [(-1.09, 1.13)], "D6-34_R2": [(-2.72, 1.24), (1.38, 1.83)]}
HEAD = 2.05                                    # clear height under a lantern hung in a room, metres
OUT = {"Lamp_Floor": "Lamp_Floor_Out", "Lamp_Oil": "Lamp_Oil_Out", "Candle": "Candle_Out", "Candlesticks_Pair": "Candlesticks_Pair_Out"}
