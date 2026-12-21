"""Z4_EastGuildQuarter — Eastern Notary/Archive Lanes & Retaining Terrace (DEC-153).

Owns 6 modular lots (BLD_D3_018..020, 047..049),
4 stalls (STL_D3_024..026, 032), and 6 scenes (SCN_D3_24..27, 35, 36).
"""

from __future__ import annotations

SUBZONE_ID = "east_quarter"
OWNED_CONNECTIVES = ()
OWNED_LANDMARKS = ()


def build_meshes(ctx):
    return False


_BAYS = {
    18: ((2, 23), (13, 17)),
    19: ((17, 22), (9, 24)),
    20: ((2, 20), (16, 3)),
    47: ((14, 19), (6, 26), (4, 32)),
    48: ((21, 3), (8, 7)),
    49: ((10, 27), (2, 17)),
}


from regions.shuangjin.d3._shared import bay_room as _shared_bay_room


def _east_room(space, lot, catalog):
    return _shared_bay_room(_BAYS, space, lot, catalog)


def build_room_specs(layout, bounds_probe=None):
    lots = {f"BLD_D3_{n:03}" for n in _BAYS}
    return {s["id"]: _east_room for s in layout["Spaces"] if s["buildingId"] in lots}


_STALLS = {
    24: ("NestPorcelainInStraw S10 G23", "F16"),
    25: ("MeasureCaravanSpice S11 G42 G25", "A5:G5,H4,O8"),
    26: ("CarveJadeSeals S36 G43 G26", "A10:O4,I3,I10"),
    32: ("StampNotaryArchiveSeals S35 G33 G15", "A10:O4,I3,I10"),
}

_COUNTERS = {
    24: (("G52", -51, 3, 6), ("C1", 4, 16, 0), ("C9", -3, -16, 17), ("G49", 52, -12, -8)),
}

_SCENES = {
    24: "D3GradeSilkTariffBolts G17 A10:C10,O15,I12 D5",
    25: "D3LogEastRimManifest F19 A13 F20",
    26: "D3SteepRimCourierTea P11 A14:C10,M7,H2 P12",
    27: "D3AirGuildClerkSashes D6 A17:T8,I14,O6 D7 P13",
    35: "D3ArchiveCustomsAnnexBoxes F18 A9:I11,O14,T6,I1 D4",
    36: "D3JoinEastTerraceShutters F15 A10:C10,O15,I12 D5",
}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    """Z4_EastGuildQuarter stall and outdoor scene recipes (4 stalls, 6 scenes)."""
    stalls = {
        f"STL_D3_{n:03}": {"recipe": recipe, "back_stock": stock}
        for n, (recipe, stock) in _STALLS.items()
    }
    for n, settings in _COUNTERS.items():
        row = stalls[f"STL_D3_{n:03}"]
        row["place_settings"] = {row["recipe"].split()[1]: settings}
    scenes = {f"SCN_D3_{n:02}": {"recipe": recipe} for n, recipe in _SCENES.items()}
    scenes["SCN_D3_25"]["place_settings"] = {
        "A13": (("O16", -50, 5, 7), ("I13", -26, -7, 6), ("G18", 9, 0, 0), ("O2", 51, 2, -13))
    }
    return {"stalls": stalls, "scenes": scenes, "ground_bearings": {}}


def build_site_items(plan):
    return None


def get_cycles_cameras():
    return {}
