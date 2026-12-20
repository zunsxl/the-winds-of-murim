"""ARCH-014. Mid-alley lantern makers, tea rooms and the ridge stair."""

from __future__ import annotations

import math
from functools import partial

SUBZONE_ID = "b"
OWNED_CONNECTIVES = (
    "SM_Conn_CivicFocal_13",
    "SM_Conn_CivicFocal_10",
    "SM_Conn_MasonryRetain_10",
)
OWNED_LANDMARKS = ()


def _fork(m, sj, c):
    """Keep the three original UBX per course, including the 1 cm curb lap."""
    bottom = m.row["boundsCm"][2]
    for j, z in enumerate(sj.STAIR_LEVELS[10]):
        left, right = sj.FORK_EDGES[j:j + 2]
        x, run = (left + right) / 2, right - left
        crown = z + sj.FORK_CURB
        m.block((x, 0, (bottom + z) / 2), (run, 374, z - bottom))
        m.box(c.BED, (x, 0, (bottom + z - 11) / 2), (run, 374, z - bottom - 11))
        # Dressed nosings with alternating headers and a recessed mortar bed.
        m.box(c.PLAIN, (x, 0, z - 8), (run - 1, 374, 13))
        cuts = (-187, -105, -24, 51, 122, 187) if j % 2 else (-187, -136, -61, 25, 89, 187)
        for a, b in zip(cuts, cuts[1:]):
            mid = (a + b) / 2
            m.box(c.FLAG, (x, mid, z - 6), (run - .3, b - a - .36, 12), .78)
            # Two chisel runs cut into the vertical riser below the arris.
            for depth in (4, 7):
                m.box(c.PLAIN, (left + .15, mid, z - depth), (.3, b - a - 5, .7), .12)
        for side in (-1, 1):
            y = side * 193
            m.block((x, y, (bottom + crown) / 2), (run, 14, crown - bottom))
            m.box(c.BED, (x, y, (bottom + crown - 10) / 2), (run, 12, crown - bottom - 10))
            courses = math.ceil((crown - 12 - bottom) / 24)
            rise = (crown - 12 - bottom) / courses
            for tier in range(courses):
                seams = [left, right]
                if run > 90:
                    seams.insert(1, x + (-1 if tier % 2 else 1) * run * .14)
                for a, b in zip(seams, seams[1:]):
                    m.box(c.PLAIN, ((a + b) / 2, y, bottom + (tier + .5) * rise),
                          (b - a - .4, 13.7, rise - .3), .64)
            m.box(c.SCROLL, (x, y, crown - 9), (run - .24, 14, 6), .58)
            m.box(c.PLAIN, (x, y, crown - 3), (run - .24, 14, 6), .86)
    m.eye = ((-773, 50, 165), (-105, 0, 48))
    m.inside = ((490, -560, 251), (95, 0, 58))


def _turned(m, mat, x, y, profile, sides=16):
    m.tube(mat, [(x, y, z) for z, radius in profile], [r for z, r in profile], sides)


def _roof(m, c, cy, half, reach, top):
    """Swept grey pan tiles, cylindrical cover rolls and fish-tail ridge ends."""
    def p(u, v):
        return (half * u, cy + reach * v,
                top - 15 - 29 * abs(v) + 10 * v * v + (4 + 6 * v * v) * u ** 4)

    for sign in (-1, 1):
        for i in range(-7, 7):
            for j in range(4):
                u, v = i / 7, sign * j / 4
                patch = [p(u, v), p(u + 1/7, v), p(u + 1/7, v + sign/4), p(u, v + sign/4)]
                if sign < 0:
                    patch.reverse()
                m.loft([[(x, y, z + dz) for x, y, z in patch] for dz in (-5, 0)], c.BED)
        for i in range(-7, 8):
            u = i * .95 / 7
            line = [p(u, sign * j / 8) for j in range(9)]
            m.tube(c.PLAIN, line, 1.72, 8)
            x, y, z = line[-1]
            m.tube(c.SCROLL, [(x, y - sign, z), (x, y + sign, z)], 2.3, 10)
            m.tube(c.BRASS, [(x, y + sign, z), (x, y + 1.4 * sign, z)], .86, 8)
        # Upright shoe with a turned bronze pearl on each ridge end.
        x = sign * (half - 6)
        _turned(m, c.BRASS, x, cy, [(top - 12, 4), (top - 7, 2), (top - 4, 3.6), (top, 1)])
    m.tube(c.SCROLL, [(x, cy, top - 12 + 4 * (x / half) ** 4)
                      for x in c.series(-half + 2, half - 2, 14)], 4.7, 12)


def _sanctum(m, c, large):
    cy, base, top = (35, 88, 245) if large else (0, 58, 205)
    half, reach = (71, 51) if large else (56.5, 58)
    lintel = top - 44
    # Raised altar on a narrower dado with incised running bands.
    for z, h, w, d, mat in (
        (24, 12, 104, 95, c.PLAIN) if large else (0, 12, 113, 121, c.BED),
        (36 if large else 12, base - (46 if large else 22), 90, 82, c.BED),
        (base - 10, 4, 98, 89, c.SCROLL), (base - 6, 6, 106, 96, c.PLAIN),
    ):
        m.box(mat, (0, cy, z + h/2), (w, d, h), 1.3, solid=True)
    m.box(c.WOOD, (0, cy + 33, (base + lintel)/2), (78, 6, lintel - base), .8, solid=True)
    for side in (-1, 1):
        x = side * 38
        for y in (cy - 33, cy + 33):
            _turned(m, c.PLAIN, x, y, [(base, 7), (base + 5, 7), (base + 8, 5)], 12)
            m.tube(c.WOOD, [(x, y, base + 8), (x, y, lintel)], 4.5, 12)
            for z in (base + 8, lintel - 14):
                m.tube(c.BRASS, [(x, y, z), (x, y, z + 3)], 5, 12)
            for dz, w, d in ((-8, 14, 10), (-4, 11, 22), (0, 24, 12)):
                m.box(c.WOOD, (x, y, lintel + dz), (w, d, 4), .6)
        for z in (base + 11, base + 56, lintel - 5):
            m.box(c.WOOD, (x, cy, z), (5, 66, 6), .8)
        for j in range(-3, 4):
            m.box(c.WOOD, (x, cy + 8*j, base + 33), (2.5, 2.5, 42))
        z_bot, z_top = base + 58, lintel - 7
        z_mid = (z_bot + z_top) / 2
        for j in (-1, 0, 1):
            y = cy + 20 * j
            for dy in (-1, 1):
                m.beam(c.BRASS, (x, y, z_bot), (x, y + 10 * dy, z_mid), 1.6)
                m.beam(c.BRASS, (x, y, z_top), (x, y + 10 * dy, z_mid), 1.6)
        m.box(c.WOOD, (0, cy + side*33, lintel + 4), (94, 10, 8), .64)
        m.beam(c.WOOD, (x, cy - 38, lintel + 6), (x, cy, top - 18), 6)
        m.beam(c.WOOD, (x, cy + 38, lintel + 6), (x, cy, top - 18), 6)
    m.block((0, cy, (base + lintel)/2), (84, 74, lintel - base))
    m.box(c.WOOD, (0, cy, top - 22), (94, 9, 8), .75)
    # Narrow returned rafters under the outer tile courses and transverse
    # rails across the alley-facing back of the cabinet.
    for dz in (12, 51, 85):
        m.box(c.WOOD, (0, cy + 37, base + dz), (77, 4, 5), .65)
        for x in (-30, 30):
            m.tube(c.BRASS, [(x, cy + 39, base + dz), (x, cy + 40, base + dz)], 1.5)
    for x in c.series(-half + 8, half - 8, 10):
        lift = 7 * (x / half) ** 4
        for side in (-1, 1):
            m.beam(c.WOOD, (x, cy, top - 21 + lift),
                   (x, cy + side * (reach - 2), top - 41 + lift), (4, 5))
    _roof(m, c, cy, half, reach, top)


def _wayside(m, c):
    for z, h, size, mat in ((-20, 23, 188, c.BED), (3, 5, 184, c.PLAIN),
                            (8, 10, 177, c.SCROLL), (18, 6, 184, c.PLAIN)):
        m.box(mat, (0, 0, z + h/2), (size, size, h), 1.6, solid=True)
    _sanctum(m, c, True)
    # Moon halo mortised onto the back wall behind the votive tablet and censer.
    arc = [(30*math.cos(t), 64, 151 + 30*math.sin(t)) for t in c.series(0, math.tau, 32)]
    m.tube(c.BRASS, arc, 2, 8)
    for z in (132, 160):
        m.box(c.BRASS, (0, 58.5, z), (4, 15, 3))
    m.box(c.SCROLL, (0, 48, 132), (26, 8, 88), 1.6)
    m.box(c.PLAIN, (0, 43, 138), (17, 3, 66), 1)
    for z, width in ((160, 7), (151, 11), (144, 5), (128, 9), (122, 5)):
        m.box(c.BRASS, (0, 41, z), (width, 1.3, 1.8))
    _turned(m, c.BRASS, 0, 12, [(88, 10), (92, 7), (96, 14), (103, 15),
                                 (106, 12), (108, 16), (110, 16)])
    for side in (-1, 1):
        m.tube(c.BRASS, [(side*x, 12, z) for x, z in ((12, 98), (20, 103), (18, 112), (14, 110))], 1.5)
    for x in (-4, 0, 4):
        m.tube(c.WOOD, [(x, 12, 106), (1.7*x, 12, 136)], .48, 6)

    # West lantern has an open light chamber. Light_InteriorLamp_04 bears at 111.
    x, y = -58, -52
    _turned(m, c.PLAIN, x, y, [(24, 28), (30, 28), (33, 24), (36, 24),
                               (43, 15), (49, 12), (91, 12), (96, 16), (99, 20)], 8)
    for z in (47, 87):
        _turned(m, c.SCROLL, x, y, [(z, 14), (z + 2, 15), (z + 5, 14)], 12)
    m.box(c.PLAIN, (x, y, 105), (46, 46, 12), 1.2)
    for u in (-18, 18):
        for v in (-18, 18):
            m.box(c.PLAIN, (x + u, y + v, 136), (6, 6, 50), .72)
    for side in (-1, 1):
        for z in (115, 156):
            m.box(c.BRASS, (x, y + 18*side, z), (34, 2, 2))
            m.box(c.BRASS, (x + 18*side, y, z), (2, 34, 2))
        for i in (-8, 0, 8):
            m.box(c.BRASS, (x + 18*side, y + i, 136), (1.5, 1.5, 41))
    m.box(c.SCROLL, (x, y, 164), (52, 52, 6), 1)
    _turned(m, c.BED, x, y, [(167, 34), (170, 34), (174, 22), (184, 9)], 8)
    _turned(m, c.PLAIN, x, y, [(184, 9), (187, 6), (194, 8), (202, 1)])
    m.block((x, y, 95), (42, 42, 142))

    # Scalloped stone planter, with a flat seat for the potted garden insert.
    x = 56
    _turned(m, c.PLAIN, x, y, [(24, 28), (28, 28), (31, 22), (37, 22),
                               (54, 29), (56, 31), (61, 31)], 24)
    for t in c.series(0, math.tau, 18)[:-1]:
        m.tube(c.SCROLL, [(x + r*math.cos(t), y + r*math.sin(t), z)
                          for z, r in ((34, 22), (41, 24), (49, 28), (55, 29))], [1, 3, 3, 1])
    m.block((x, y, 42.5), (48, 48, 37))
    m.eye = ((65, -319, 166), (0, 0, 115))
    m.inside = ((-214, -154, 172), (-20, 0, 129))


def _crossing(m, c):
    _sanctum(m, c, False)
    # Hanging silk lamp between open fretwork returns. Paired altar cups.
    for side in (-1, 1):
        x = 21 * side
        _turned(m, c.BRASS, x, -32, [(58, 7), (60, 7), (62, 4), (70, 8), (72, 8)])
        for i in range(3):
            m.box(c.SCROLL, (side * (12 + i*9), 29, 105), (7, 4, 67 - i*6), .8)
    m.box(c.WOOD, (0, 0, 153), (78, 9, 8), .7)
    m.box(c.BRASS, (0, 0, 148), (38, 10, 2), .4)
    m.eye = ((95, -254, 172), (0, 0, 102))
    m.inside = ((-165, -168, 160), (0, -8, 110))


def build_meshes(ctx):
    if ctx["stem"] not in OWNED_CONNECTIVES:
        return False
    import build_shuangjin_connectives as c
    import shuangjin_common as sj

    m = ctx["mesh"]
    if m.variant == 13:
        _wayside(m, c)
    elif m.row["category"] == "MasonryRetain":
        _fork(m, sj, c)
    else:
        _crossing(m, c)
    # Align horizontal rails to the timber atlas's longitudinal V grain.
    if "TimberWrap" in m.row["slots"]:
        timber = m.row["slots"].index("TimberWrap")
        start = 0
        for face, slot in zip(m.faces, m.indices, strict=True):
            end = start + len(face)
            if slot == timber:
                uv = m.uvs[start:end]
                u, v = zip(*uv)
                if max(u) - min(u) > max(v) - min(v):
                    m.uvs[start:end] = [(-t, s) for s, t in uv]
            start = end
    return True


def build_site_items(plan):
    if "CONN_D4_058" in plan.rows:
        place = plan.site_items(4, "Crossing", "CONN_D4_058", "Conn_CivicFocal_10")
        place("Silk", "Light_StreetLantern_01", (0, 0, 147))
    for key, label, garden in (("CONN_D4_112", "TeaWayside", "01"), ("CONN_D4_113", "MartialWayside", "13")):
        if key in plan.rows:
            place = plan.site_items(4, label, key, "Conn_CivicFocal_13")
            place("Lamp", "Light_InteriorLamp_04", (-58, -52, 111))
            place("Planter", "Trade_Garden_" + garden, (56, -52, 61))
    # The two carts have integral steamers, a brazier and loaded hampers.
    # The free landing between the rear baskets is the 88 cm timber top.
    for frame, model, label, cup, turn in (
        ("STL_D4_047_Item_0", "Trade_Stall_29", "Baozi", "01", 17),
        ("STL_D4_049_Item_0", "Trade_Stall_05", "Dojo", "09", -12),
    ):
        if frame in plan.rows:
            place = plan.site_items(4, label, frame, model)
            place("Cup", "Trace_Ceramic_" + cup, (0, 24, 88), turn)
    # Outdoor() already provides the cart's steam. Add the north tea counter
    # outside the strip served by assemble_shuangjin's automatic kettle rule.
    kettle = plan.rows.get("BLD_D4_060_Sp_01_Kettle")
    if kettle and "M11" not in kettle["motionIds"]:
        kettle["motionIds"].append("M11")
        kettle["sourceId"] = kettle["id"]


def get_cycles_cameras():
    import shuangjin_common as sj

    cameras = {}
    for name, origin, yaw, eye, target in (
        ("TeaWayside", (12450, 1750, 1005), 0, (65, -319, 166), (0, 0, 115)),
        ("MartialWayside", (9400, 5300, 762), 180, (-214, -154, 172), (-20, 0, 129)),
        ("Crossing", (9400, -3900, 719), 270, (95, -254, 172), (0, 0, 102)),
        ("Fork", (9650, -6380, 722), 12, (-773, 50, 165), (-105, 0, 48)),
    ):
        cameras[name] = dict(locationCm=sj.transform_cm(eye, origin, yaw),
                             targetCm=sj.transform_cm(target, origin, yaw), lensMm=30)
    return cameras


# Keep the surveyed ground stations on the split-level work beds. Place
# settings are in tabletop cm, with the customer's side at negative Y.
_STALLS = {
    "STL_D4_046": {
        "recipe": "LotusLanternPatternCounter S22 D9",
        "place_settings": {"S22": (("O7", -61, 13, -9), ("C1", -28, -22, 7),
                                    ("T3", 9, 7, -7), ("I9", 61, -14, 18))},
        "back_stock": "D3",
    },
    "STL_D4_047": {"recipe": "SteamBambooShootBuns S29", "back_stock": "A2:M3,C5,C7"},
    "STL_D4_048": {"recipe": "WeighMartialSalves S23 G1 G29", "back_stock": "A6:H1,H6,O2"},
    "STL_D4_049": {"recipe": "ServeDojoDumplings S5", "back_stock": "A1:T4,I4"},
}

_SCENES = {
    "SCN_D4_04": "CoolJasmineTea A10:C9,M1,C3 S16 G37 G39",
    "SCN_D4_05": "AirOperaSleeves D16 D22 A17:T13,I8,O4",
    "SCN_D4_08": "SellPaintedLanternPaper D10 S6:O16,T1,I6 D13",
    # SCN_D4_13 is the protected soup service on the 729 cm boards.
    # Its TeaService activity comes from the layout. Never override its pitch.
    "SCN_D4_16": "PackOperaSashes G21 S14:T6,I5,O15 A24",
    "SCN_D4_20": "SetTeaAndBuns S35 A14:M7,M2,C1 D1",
    "SCN_D4_21": "JointPracticeSwordGrips D14 A30:O4,I7,I12 P3",
    "SCN_D4_24": "ClearChrysanthemumTea S26:C31,M11,C26,M5 A17:O1,I2 P6",
    "SCN_D4_31": {
        "recipe": "PauseBetweenActs P19 A1 P23",
        "place_settings": {"A1": (("C17", -50, -9, 12), ("M10", -14, 3, -6),
                                   ("C18", 29, -3, 9), ("I1", 57, 8, -8))},
    },
    "SCN_D4_32": "FitPaintedLanternRibs A2:I18,O21,C12 D12",
    "SCN_D4_33": "TurnBrocadeOnLine D13 A5:T12,I19,O2 D14 P21",
    "SCN_D4_34": "GrindTrainingLiniment G22 A6:H5,C19,O22,H1 D9",
    "SCN_D4_35": "RefreshAlleyOolong P22 A9:C20,M11,G23,C9 P23",
    "SCN_D4_36": "TrimWaysideWicks R7 A10:C21,O23,H6 R8",
}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    from copy import deepcopy

    result = deepcopy({"stalls": _STALLS, "scenes": _SCENES, "ground_bearings": {}})
    # Local corrections to keep every foot on its surveyed terrace, clear
    # of the uphill terrain and adjacent courses. Angles are world degrees.
    for key, pitch in {
        "STL_D4_046": (9044, 1144, 0),
        "STL_D4_047": (11987, 1724, 0),
        "STL_D4_048": (9492, 5858, 176),
        "STL_D4_049": (11728, 5276, 270),
        "SCN_D4_05": (7812, -9008, 85),
        "SCN_D4_21": (8491, 4913, 275),
        "SCN_D4_31": (9024, 1694, 2),
        "SCN_D4_32": (11752, 1216, 180),
        "SCN_D4_34": (9115, 5366, 180),
        "SCN_D4_35": (11563, 5836, 358),
        "SCN_D4_36": (13671, 3186, 275),
    }.items():
        group = result["stalls" if key.startswith("STL") else "scenes"]
        if isinstance(group[key], str):
            group[key] = {"recipe": group[key]}
        group[key]["pitch"] = pitch
    result["ground_bearings"] = {"STL_D4_047": 953, "STL_D4_049": 1002, "SCN_D4_32": 963}
    return result


# Explicit first-use sample, contact atlas swatch and bay seed per floor.
# Ridge guests leave a cup or a folded letter. The lantern shop has a
# pattern book by the tools downstairs and binding thread upstairs.
_ROOMS = {
    "BLD_D4_040": (("P5", 3, 17), ("C21", 7, 26)),
    "BLD_D4_046": (("E3", 8, 31),),
    "BLD_D4_048": (("B9", 9, 24), ("P6", 11, 43)),
    "BLD_D4_050": (("C13", 12, 32), ("E9", 14, 18)),
    "BLD_D4_057": (("C17", 2, 53), ("C23", 19, 41), ("B4", 20, 27)),
    "BLD_D4_058": (("E5", 1, 62), ("B12", 21, 56)),
    "BLD_D4_059": (("B5", 22, 39), ("P12", 24, 16)),
    "BLD_D4_060": (("C29", 4, 36), ("B17", 28, 45)),
}


# The center of each private desk stays open for the interrupted task.
# A second article marks which side of the bench was last in use.
_DESK_DETAILS = {
    "BLD_D4_040_Sp_02": ("GuestCup", "C1", -2, -24),
    "BLD_D4_046_Sp_01": ("SweetTray", "E1", 0, -12),
    "BLD_D4_048_Sp_01": ("TravelKit", "P3", 5, 17),
    "BLD_D4_048_Sp_02": ("Inventory", "B2", 10, 33),
    "BLD_D4_050_Sp_01": ("HalfMeal", "E5", -5, -16),
    "BLD_D4_050_Sp_02": ("SpareBowl", "C2", -7, 14),
    "BLD_D4_057_Sp_02": ("SecondSetting", "C6", 0, -8),
    "BLD_D4_057_Sp_03": ("Seal", "P5", 2, 23),
    "BLD_D4_058_Sp_02": ("Tally", "B6", -2, -19),
    "BLD_D4_059_Sp_01": ("SampleCup", "C5", -3, 26),
    "BLD_D4_059_Sp_02": ("Pattern", "B1", 0, -21),
    "BLD_D4_060_Sp_02": ("NightCup", "C13", -8, -26),
}


def _room(profile, space, lot, catalog):
    import build_shuangjin_interiors as rooms

    sample, wear, seed = profile
    if space["hasOpenFrontCounter"]:
        items = rooms.storefront(space, lot, catalog, seed)
        rooms.trade_lamp(lot, items)
        for obj in items:
            if obj["id"] == "Work":
                obj["variant"] = rooms.model(sample)
            if obj["id"] == "Wear":
                obj["variant"] = rooms.model(f"W{wear}")
        return items

    preset = rooms.template(space["purpose"], space["layout"])
    label, code, x, y = _DESK_DETAILS[space["id"]]
    preset["items"].append(rooms.on_top(preset["items"][0], label, rooms.model(code), (x, y)))
    additions = [rooms.contact_mark(preset, preset["items"][0], wear)]
    berths = rooms.fit_bay(preset, space, lot, additions, catalog, seed)
    return rooms.apply_task(preset, dict(useVariant=rooms.model(sample), additional=additions, berths=berths))


def build_room_specs(layout, bounds_probe=None):
    return {space["id"]: partial(_room, _ROOMS[space["buildingId"]][space["floor"]])
            for space in layout["Spaces"] if space["buildingId"] in _ROOMS}
