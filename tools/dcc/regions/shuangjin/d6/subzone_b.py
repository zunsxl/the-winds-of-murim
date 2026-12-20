"""West sea-cliff pilgrimage loop, incense kiln and watch cottages (ARCH-019)."""

from __future__ import annotations

SUBZONE_ID = "b"
OWNED_CONNECTIVES = ()
OWNED_LANDMARKS = ()


def build_meshes(ctx):
    """Leave the shared pavilion and balustrade to their respective builders."""
    return False


# Each entry is a fitted room's furnishing seed and a setting in table-local cm.
# Keep the shrine Tools socket for M12 and the walk-in shops' Kettle and Counter.
_SETTINGS = {
    "BLD_D6_001_Sp_01": (13, "prayer"),
    "BLD_D6_001_Sp_02": (26, "guest"),
    "BLD_D6_004_Sp_01": (9, "tribute"),
    "BLD_D6_004_Sp_02": (41, "tally"),
    "BLD_D6_005_Sp_01": (32, (
        ("D43", -14, 9), ("D45", 38, 15), ("M10", -51, 11),
        ("B18", -23, -21), ("C9", 49, -19), ("M7", 12, -18))),
    "BLD_D6_005_Sp_02": (7, "sewing"),
    "BLD_D6_006_Sp_01": (23, (
        ("D43", 32, 9), ("D46", -35, 21), ("C15", -47, -11),
        ("M11", -7, -17), ("C17", 54, -21))),
    "BLD_D6_006_Sp_02": (38, "prep"),
    # Open kiln shop. Leave a divided batch of cedar powder at the mortar.
    "BLD_D6_020_Sp_01": (17, (
        ("D43", 44, 9), ("D28", -36, 20), ("M15", -48, -17),
        ("C18", -5, -15), ("C6", 39, -19), ("M1", 5, 19))),
    "BLD_D6_020_Sp_02": (12, "supper"),
    # A cold meal beside the watch log downstairs, spare wick and tools above.
    "BLD_D6_021_Sp_01": (27, (
        ("D1", -47, 9), ("B19", 14, 10), ("C25", 54, 13),
        ("E7", -34, -19), ("C22", 14, -19), ("M4", 50, -16))),
    "BLD_D6_021_Sp_02": (6, (
        ("D34", 0, 21), ("P19", -50, 13), ("P14", -30, -14),
        ("M18", 54, 11), ("C8", 42, -16), ("P3", 6, -15))),
    "BLD_D6_022_Sp_01": (35, (
        ("D17", -35, 9), ("C28", 41, 13), ("C9", 6, 12),
        ("C25", -51, -22), ("E10", 11, -17), ("C30", 51, -18))),
}


def _furnish(space, lot, catalog):
    import build_shuangjin_interiors as rooms

    seed, setting = _SETTINGS[space["id"]]
    if space["hasOpenFrontCounter"]:
        items = rooms.storefront(space, lot, catalog, seed)
        rooms.trade_lamp(lot, items)
        surface = "WorkBench"
    else:
        preset = rooms.template(space["purpose"], space["layout"])
        berths = rooms.fit_bay(preset, space, lot, [], catalog, seed)
        # Replace the main table setting, retaining fitted secondary surfaces
        # and their children in the standard room compiler's local frame.
        surface = "F0"
        base = [obj for obj in preset["items"] if obj["supportId"] != surface]
        items = rooms.apply_task({"items": base}, {"berths": berths, "additional": []})

    table = next(i for i in items if i["id"] == surface)
    items = [i for i in items if i["supportId"] != surface]
    if isinstance(setting, str):
        setting = rooms.SERVICE[setting]
    for n, (code, x, y) in enumerate(setting):
        layer = "Functional" if code.startswith("D") else "Incidental"
        items.append(rooms.on_top(table, f"Work{n}" if n else "Tools", rooms.model(code), (x, y), layer))
    return items


def build_room_specs(layout, bounds_probe=None):
    return {s["id"]: _furnish for s in layout["Spaces"] if s["id"] in _SETTINGS}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    """Keep the measured street beds, including the cart's axle steam socket."""
    return {
        "stalls": {
            "STL_D6_015": {"recipe": "SteepCliffPineNeedleTea S9 G45",
                           "back_stock": "A22:C12,C17,M7,C9"},
            "STL_D6_016": "WeighBeeswaxVotiveCandles S3 R5",
        },
        "scenes": {
            "SCN_D6_02": {
                "recipe": "RakeIncenseKilnAsh R10 A6 G10 P23",
                "place_settings": {"A6": (("G31", -23, 8, -6), ("H11", 22, 16, 11),
                                          ("C18", 32, -10, 0), ("C6", -6, -19, 7),
                                          ("H5", 39, 11, 0))}},
            "SCN_D6_06": {
                "recipe": "DecantBeaconOil G39 A14 R5 R18",
                "place_settings": {"A14": (("C20", -31, 8, -9), ("H14", -9, 19, 0),
                                           ("I11", -4, -8, 0), ("I18", 23, -16, 8))}},
            "SCN_D6_07": {
                "pitch": (-1990, 17626, 311),
                "recipe": "RefillPilgrimTea G3 G6 R7 A9",
                "place_settings": {"A9": (("C28", -54, 3, 15), ("M12", -13, 1, -5),
                                          ("C9", 18, -8, 4), ("C17", 32, 9, 0),
                                          ("C23", 53, -5, 7))}},
            "SCN_D6_15": {
                "pitch": (-15609, 22027, 86),
                "recipe": "SiftCedarPowder R3 A26 R14",
                "place_settings": {"A26": (("G35", -24, 9, -7), ("C10", 15, -7, 0),
                                           ("C30", -21, -18, 9), ("H15", 17, 18, -8),
                                           ("H9", 41, 5, 0))}},
            "SCN_D6_16": {
                "recipe": "TurnSandalwoodDryingTrays R1 A29 D18",
                "place_settings": {"A29": (("G4", -48, 0, 0), ("I14", -8, -9, -6),
                                           ("H19", -7, 10, 10), ("H4", 12, 10, 0),
                                           ("H13", 15, -7, 0), ("G10", 48, 0, 0))}},
            "SCN_D6_17": {
                "recipe": "TrimFogBellWicks P30 A30 P1",
                "place_settings": {"A30": (("I19", -38, 8, 0), ("I14", -13, -15, 9),
                                           ("C8", -13, 15, 7), ("H18", 38, -14, 0),
                                           ("I3", 15, -18, 0))}},
        },
        "ground_bearings": {},
    }


def build_site_items(plan):
    """Use the exposed worktops beside the lookout, clear of the pavilion lane."""
    if "STL_D6_016_Item_0" in plan.rows:
        # The scale's raised board is below the hanging pans. Its actual
        # upper plane is 62.337 cm after FBX normalization, not the trestle.
        wax = plan.site_items(6, "WestWax", "STL_D6_016_Item_0", "Trade_Stall_03")
        wax("Candle", "Int_Decor_45", (-20, 12, 62.34))
        wax("Wick", "Trace_Personal_19", (21, -11, 62.34))

    if "STL_D6_015_Item_0" in plan.rows:
        tea = plan.site_items(6, "WestPine", "STL_D6_015_Item_0", "Trade_Stall_09")
        # Underside of the hood cross rail, offset from the steam column.
        tea("Lantern", "Light_StreetLantern_05", (14, 17.17, 230.37))
        tea("Cup", "Trace_Ceramic_17", (-23, 12, 88), -12)
        tea("Pour", "Trace_Ceramic_12", (4, 17, 88), 7)

    for frame, prefix, table, lamp, xyz in (
        ("SCN_D6_06_Item_1", "WestOil", "Trade_Amenity_14", "Light_InteriorLamp_04", (29, 12, 88)),
        ("SCN_D6_17_Item_1", "WestBell", "Trade_Amenity_30", "Light_InteriorLamp_01", (26, 13, 88)),
    ):
        if frame in plan.rows:
            place = plan.site_items(6, prefix, frame, table)
            place("Lantern", lamp, xyz)

    for frame in ("SCN_D6_15_Item_0", "SCN_D6_07_Item_2"):
        if frame in plan.rows:
            censer = plan.rows[frame]
            if "M12" not in censer["motionIds"]:
                censer["motionIds"].append("M12")
            censer["sourceId"] = frame


def get_cycles_cameras():
    """Survey overview and the west walk in UE world cm, 36 mm film gate."""
    views = {
        "D6_C1_OverviewNW": ((-8538.5, 10882.5, 8896.9), (1901.5, 21322.5, 2571.8), 26.686),
        "D6_B_Lookout": ((-15150, 22970, 2035), (-15100, 22400, 1940), 24),
        "D6_B_Reverse": ((-15210, 22125, 2040), (-15060, 22666, 1960), 28),
        "D6_B_Kiln": ((-15345, 21960, 2035), (-15608, 22025, 1950), 32),
        "D6_B_Threshold": ((-15375, 21160, 2154), (-15925, 21200, 2100), 23),
        "D6_B_Wick": ((-13046, 25415, 1843), (-13138, 25631, 1764), 32),
        "D6_B_Wax": ((-12428, 25555, 1849), (-12515, 25319, 1740), 34),
    }
    return {name: dict(locationCm=eye, targetCm=target, lensMm=lens)
            for name, (eye, target, lens) in views.items()}
