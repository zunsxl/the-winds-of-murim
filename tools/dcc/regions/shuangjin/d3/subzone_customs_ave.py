"""Z2_CustomsAvenue — Customs Avenue Spine & Protected Weighing Yard Rim (DEC-153).

Owns 19 modular lots (BLD_D3_001..007, 009..017, 037, 044, 050),
2 stalls (STL_D3_019, 029), 4 scenes (SCN_D3_08, 17, 28, 32), and SM_Conn_OverheadSpan_03.
Strictly preserves protected HUB_D3_01 odd stalls & LM_CustomsHouse zero-drift.
"""

from __future__ import annotations

import math

SUBZONE_ID = "customs_ave"
OWNED_CONNECTIVES = ("SM_Conn_OverheadSpan_03",)
OWNED_LANDMARKS = ()


def _customs_span(m):
    """Split sun sails with a slot of daylight between cuts and two hanging tallies."""
    from build_shuangjin_connectives import CLOTH, SIDES, WOOD, cloth, series

    flax = (CLOTH, (.12, .12, .87, .42))
    for side in SIDES:
        y = side * 396
        rise = 10 if side > 0 else 0
        m.box(WOOD, (0, y, 236 + rise / 2), (18, 19, 472 - rise), 1.3, solid=True)
        for z, w, d, h in (
            (6, 32, 28, 12), (30, 27, 26, 36), (52, 30, 28, 8),
            (60, 24, 23, 8), (420, 27, 26, 12), (463, 31, 25, 12),
        ):
            m.box(WOOD, (0, y, z + rise if z < 65 else z), (w, d, h), 1)
        m.block((0, y, 32 + rise), (30, 28, 64))
        m.box(WOOD, (0, y, 477.5), (285, 24, 17), 1.3, solid=True)
        for s in SIDES:
            m.beam(WOOD, (s * 6, y, 411), (s * 86, y, 472), 11, solid=True)
            m.box(WOOD, (s * 51, y, 457), (95, 14, 8), .9)
            for x in (35, 74, 109):
                m.box(WOOD, (s * x, y, 465), (15, 19, 8), .8)
            for x, z in ((81, 477), (132, 477)):
                m.tube(WOOD, [(s * x, y + off, z) for off in (-13.5, 13.5)], 2.5, 10)
            m.box(WOOD, (s * 92, side * 359, 449), (10, 88, 9), .7, solid=True)
            m.beam(WOOD, (s * 92, side * 384, 471), (s * 92, side * 345, 452), 6)
            for i in range(4):
                x = s * (123 + 3 * i)
                m.tube(
                    flax,
                    [(x, y + dy, z) for dy, z in ((-12, 470), (-12, 484), (12, 484), (12, 470), (-12, 470))],
                    1.4,
                )
        for z in (80, 84, 88, 389, 393, 397):
            m.box(flax, (0, y, z), (21, 22, 3.5), .85)
        for x in (-51, 51):
            def drop(s, t, x=x, side=side):
                return x + 34 * (s - .5), side * (380 - 3 * t * math.cos(10 * s)), 467 - t * (67 + 10 * abs(2 * s - 1))

            m.tube(WOOD, [drop(s, 0) for s in (-.1, 1.1)], 1.8)
            for u in (-14, 14):
                m.tube(flax, [(x + u, side * 396, 471), (x + u, side * 380, 467)], 1.25)
            cloth(m, drop, .31 if x < 0 else .64, False, along_x=True)

    def stay(y):
        return 476 - 32 * (1 - (y / 396) ** 2)

    for side in SIDES:
        m.tube(flax, [(side * 126, y, stay(y)) for y in series(-396, 396, 48)], 1.75)
    for phase, left, right, sag in (
        (.13, (-365, -152), (-361, -110), 45),
        (.46, (-128, 83), (-92, 143), 49),
        (.82, (108, 353), (166, 366), 35),
    ):
        def sail(s, t, phase=phase, left=left, right=right, sag=sag):
            a, b = (u + (v - u) * t for u, v in zip(left, right))
            tension = math.sin(math.pi * t)
            y = a + (b - a) * s + 9 * (1 - 2 * s) * tension
            fold = 3 * math.cos(19 * s + phase) + 2 * math.sin(34 * s + t * 2)
            return 240 * t - 120, y, stay(y) - 2 - tension * (sag + fold - 12 * (2 * s - 1) ** 2)

        cloth(m, sail, phase, False, horizontal=True)
        for edge in (0, 1):
            m.tube(WOOD, [sail(s, edge) for s in series(0, 1, 20)], 1.55)
            for s in (.02, .33, .7, .98):
                x, y, z = sail(s, edge)
                u = 252 * edge - 126
                m.tube(flax, [(x, y - 2, z), (u, y - 2, z + 4), (u, y + 2, z + 4), (x, y + 2, z)], 1)
    m.block((0, 0, 435), (244, 734, 102))
    m.eye = ((-510, 110, 175), (0, 0, 319))
    m.inside = ((200, 5, 162), (0, 0, 440))


def build_meshes(ctx):
    if ctx["stem"] != OWNED_CONNECTIVES[0]:
        return False
    from regions.shuangjin.d3._shared import align_timber_wrap_uvs

    m = ctx["mesh"]
    _customs_span(m)
    align_timber_wrap_uvs(m)
    return True


_DESKS = {
    1: ("weigh",),
    2: ("scrolls", "chart", "supper"),
    3: ("tally", "guest"),
    4: ("customs", "tea"),
    5: ("stock",),
    6: ("chart", "scrolls"),
    7: ("clerk", "guest"),
    9: ("tally", "customs"),
    37: ("weigh", "tea"),
}

_BAYS = {
    10: ((7, 2), (14, 9), (4, 18)),
    11: ((12, 11), (23, 26)),
    12: ((18, 3), (7, 16)),
    13: ((9, 14), (11, 6), (22, 10)),
    14: ((21, 18), (8, 30)),
    15: ((3, 1), (6, 29)),
    16: ((15, 4), (24, 27)),
    17: ((19, 13),),
    44: ((6, 11), (12, 20)),
    50: ((1, 25),),
}


from regions.shuangjin.d3._shared import bay_room as _shared_bay_room, desk_room as _shared_desk_room


def _desk_room(space, lot, catalog):
    return _shared_desk_room(_DESKS, space, lot, catalog)


def _bay_room(space, lot, catalog):
    return _shared_bay_room(_BAYS, space, lot, catalog)


def build_room_specs(layout, bounds_probe=None):
    desk_lots = {f"BLD_D3_{n:03}" for n in _DESKS}
    bay_lots = {f"BLD_D3_{n:03}" for n in _BAYS}
    specs = {}
    for s in layout["Spaces"]:
        bid = s["buildingId"]
        if bid in desk_lots:
            specs[s["id"]] = _desk_room
        elif bid in bay_lots:
            specs[s["id"]] = _bay_room
    return specs


def build_stall_and_scene_specs(layout, terrain_probe=None):
    """Z2_CustomsAvenue stall and outdoor scene recipes (2 stalls, 4 scenes)."""
    return {
        "stalls": {
            "STL_D3_019": {"recipe": "BondedTeaBrickSample S28 G35 G17", "back_stock": "A2:M4,C9,O4"},
            "STL_D3_029": {"recipe": "BrewArrivalPorterTea S25 G39", "back_stock": "A25:C9,M1,C1,M5"},
        },
        "scenes": {
            "SCN_D3_08": {
                "recipe": "VerifyCustomsSeal F2 S2 P1 A16",
                "place_settings": {
                    "S2": (
                        ("O11", -54, -12, -8),
                        ("I5", -13, -20, 12),
                        ("O14", -36, 22, 5),
                        ("O4", 19, -2, -14),
                        ("C9", 48, -23, 0),
                        ("G31", 55, 19, -4),
                    )
                },
            },
            "SCN_D3_17": {
                "recipe": "D3ServeCourierRelayTea P5 A29 P6",
                "place_settings": {
                    "A29": (
                        ("C6", -52, -12, 5),
                        ("M4", -5, 4, -9),
                        ("O9", 51, -3, 11),
                        ("C1", -43, 11, 0),
                        ("C9", 24, -9, 0),
                    )
                },
            },
            "SCN_D3_28": {"recipe": "D3OfferGuildShrineInk R3 A18:C11,O17,H3 R4"},
            "SCN_D3_32": {
                "pitch": (-6580, -21400, 90),
                "recipe": "D3UnloadWestBankCargo F16 A5:O13,C1,G15,C9 F17",
            },
        },
        "ground_bearings": {},
    }


def build_site_items(plan):
    if "CONN_D3_029" in plan.rows:
        row = plan.rows["CONN_D3_029"]
        delta = 652 - row["locationCm"][2]
        row["locationCm"] = [*row["locationCm"][:2], 652]
        row["offsetCm"][2] += delta
        hang = plan.site_items(3, "CustomsSpan", "CONN_D3_029", "Conn_OverheadSpan_03")
        hang("Approach", "Light_StreetLantern_01", (-92, -337, 444.5), 90)
        hang("Return", "Light_StreetLantern_05", (92, 326, 444.5))


def get_cycles_cameras():
    def view(role, eye, target, lens=24):
        return dict(role=role, locationCm=eye, targetCm=target, lensMm=lens)

    return {
        "Canopy": view("dusk_1830", (5710, -16780, 829), (6258, -16760, 961), 19),
        "Lantern": view("night_2300", (6690, -16612, 835), (6260, -16565, 997), 20),
    }
