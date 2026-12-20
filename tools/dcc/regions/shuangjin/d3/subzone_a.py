"""Guild West Cross and Customs rim. Dimensions in cm, placement in support space."""

from __future__ import annotations

import math

SUBZONE_ID = "a"
OWNED_CONNECTIVES = ("SM_Conn_CivicFocal_03", "SM_Conn_OverheadSpan_03")
OWNED_LANDMARKS = ()


def _seal_house(m):
    """A miniature archive for the guild tally. The projecting desk bears the seal kit."""
    from build_shuangjin_connectives import BED, PLAIN, SCROLL, BRASS, WOOD, SIDES, series

    # Three courses, with a recessed carved skirt and returned coping.
    m.box(BED, (0, 0, 6), (135, 140, 12), 2.2, solid=True)
    for z, w, d, h, finish in (
        (15, 127, 130, 6, PLAIN), (21, 117, 120, 6, SCROLL),
        (41, 109, 112, 34, BED), (61, 118, 120, 6, SCROLL),
        (66, 124, 126, 4, PLAIN), (72, 130, 132, 8, SCROLL),
    ):
        m.box(finish, (0, 0, z), (w, d, h), 1.1)
    m.block((0, 0, 44), (117, 120, 64))
    for side in SIDES:
        for x in (-45, -15, 15, 45):
            m.box(PLAIN, (x, side*56, 41), (12, 5, 34), 1)
        for y in (-45, -15, 15, 45):
            m.box(PLAIN, (side*54, y, 41), (5, 12, 34), 1)
        for u in (-30, 0, 30):
            for a, b in zip(((0, 11), (8, 0), (0, -11), (-8, 0)),
                            ((8, 0), (0, -11), (-8, 0), (0, 11))):
                m.beam(SCROLL, (u+a[0], side*57, 41+a[1]), (u+b[0], side*57, 41+b[1]), 2.7)
                m.beam(SCROLL, (side*55, u+a[0], 41+a[1]), (side*55, u+b[0], 41+b[1]), 2.7)

    # Lower work surface, open at the front, with a pierced return on both sides.
    m.box(WOOD, (0, -3, 79), (118, 120, 6), .9, solid=True)
    for side in SIDES:
        x = side*46
        for y in (-15, 45):
            m.tube(WOOD, [(x, y, z) for z in (82, 91, 144, 151)], [5, 4.7, 4, 5], 12)
            for z in (85, 90, 143):
                m.tube(BRASS, [(x, y, z), (x, y, z+2)], 5.1, 12)
            for z, width, depth in ((150, 14, 15), (154, 29, 11), (158, 16, 28)):
                m.box(WOOD, (x, y, z), (width, depth, 4), .55)
        for z in (95, 105, 130, 140):
            m.box(WOOD, (x, 15, z), (4, 57, 3), .45)
        for y in (-4, 5, 15, 25, 34):
            m.box(WOOD, (x, y, 117.5), (3, 2, 44), .25)
        m.block((x, 15, 121), (10, 70, 78))
        m.box(WOOD, (0, 15+side*39, 162), (122, 8, 6), .7)

    # A cast roundel framing a raised, square labyrinth seal above tidal scrolls.
    m.box(WOOD, (0, 45, 121), (85, 6, 78), .9, solid=True)
    for x in range(-36, 37, 9):
        m.box(SCROLL, (x, 41, 119), (8.7, 2, 72), .45)
    for y, sign in ((40, -1), (48, 1)):
        m.tube(PLAIN, [(0, y, 122), (0, y+sign*3, 122)], 27, 40)
        for radius in (23, 25.5):
            m.tube(BRASS, [(radius*math.cos(t), y+sign*3, 122+radius*math.sin(t))
                           for t in series(0, math.tau, 48)], .95)
        for s in SIDES:
            path = ((-14, 1), (-14, 14), (14, 14), (14, 1), (4, 1), (4, 7), (9, 7))
            for a, b in zip(path, path[1:]):
                m.beam(BRASS, (s*a[0], y+sign*4, 122+s*a[1]),
                       (s*b[0], y+sign*4, 122+s*b[1]), 2.8)
            m.tube(BRASS, [(s*(8+u), y+sign, 89+3*math.sin(u*.34))
                           for u in series(-7, 30, 24)], 1.25)

    # Swept stone gable, individually rounded ribs and dished eave ends.
    m.box(WOOD, (0, 15, 166), (118, 87, 5), .6, solid=True)
    for s in SIDES:
        def roof(t, y):
            return (s*66*t, y, 195-40*t+17*t*t+5*t*(abs(y-15)/53)**3)

        for y in series(-36, 66, 13):
            m.tube(PLAIN, [roof(t, y) for t in series(0, 1, 10)], 1.45, 8)
            m.tube(SCROLL, [(s*x, y, roof(1, y)[2]-2) for x in (63, 67)], 3.2, 12)
        for a, b in zip(series(0, 1, 8), series(0, 1, 8)[1:]):
            def profile(y):
                u, v = sorted((roof(a, y), roof(b, y)))
                return [u, v, (v[0], y, v[2]-6), (u[0], y, u[2]-6)]
            m.loft([profile(y) for y in series(-38, 68, 10)], SCROLL)
    m.tube(PLAIN, [(0, y, 197+4*(abs(y-15)/51)**4) for y in series(-36, 66, 20)], 4, 12)
    m.eye = ((170, -290, 161), (0, 0, 105))
    m.inside = ((-65, -190, 155), (0, 12, 110))


def _customs_span(m):
    """Split sun sails with a slot of daylight between cuts and two hanging tallies."""
    from build_shuangjin_connectives import CLOTH, SIDES, WOOD, cloth, series

    flax = (CLOTH, (.12, .12, .87, .42))
    for side in SIDES:
        y = side*396
        # North and south curb differ by 10 cm. Keep a common level header.
        rise = 10 if side > 0 else 0
        m.box(WOOD, (0, y, 236+rise/2), (18, 19, 472-rise), 1.3, solid=True)
        for z, w, d, h in ((6, 32, 28, 12), (30, 27, 26, 36), (52, 30, 28, 8),
                            (60, 24, 23, 8), (420, 27, 26, 12), (463, 31, 25, 12)):
            m.box(WOOD, (0, y, z+rise if z < 65 else z), (w, d, h), 1)
        m.block((0, y, 32+rise), (30, 28, 64))
        m.box(WOOD, (0, y, 477.5), (285, 24, 17), 1.3, solid=True)
        for s in SIDES:
            m.beam(WOOD, (s*6, y, 411), (s*86, y, 472), 11, solid=True)
            m.box(WOOD, (s*51, y, 457), (95, 14, 8), .9)
            for x in (35, 74, 109):
                m.box(WOOD, (s*x, y, 465), (15, 19, 8), .8)
            for x, z in ((81, 477), (132, 477)):
                m.tube(WOOD, [(s*x, y+off, z) for off in (-13.5, 13.5)], 2.5, 10)
            # Cantilever with a short tenon beneath each lantern hook.
            m.box(WOOD, (s*92, side*359, 449), (10, 88, 9), .7, solid=True)
            m.beam(WOOD, (s*92, side*384, 471), (s*92, side*345, 452), 6)
            for i in range(4):
                x = s*(123+3*i)
                m.tube(flax, [(x, y+dy, z) for dy, z in
                              ((-12, 470), (-12, 484), (12, 484), (12, 470), (-12, 470))], 1.4)
        for z in (80, 84, 88, 389, 393, 397):
            m.box(flax, (0, y, z), (21, 22, 3.5), .85)
        # A pair of narrow cut-end hangings tied to the crosshead.
        for x in (-51, 51):
            def drop(s, t):
                return x+34*(s-.5), side*(380-3*t*math.cos(10*s)), 467-t*(67+10*abs(2*s-1))
            m.tube(WOOD, [drop(s, 0) for s in (-.1, 1.1)], 1.8)
            for u in (-14, 14):
                m.tube(flax, [(x+u, side*396, 471), (x+u, side*380, 467)], 1.25)
            cloth(m, drop, .31 if x < 0 else .64, False, along_x=True)

    def stay(y):
        return 476-32*(1-(y/396)**2)

    for side in SIDES:
        m.tube(flax, [(side*126, y, stay(y)) for y in series(-396, 396, 48)], 1.75)
    for phase, left, right, sag in (
        (.13, (-365, -152), (-361, -110), 45),
        (.46, (-128, 83), (-92, 143), 49),
        (.82, (108, 353), (166, 366), 35),
    ):
        def sail(s, t):
            a, b = (u+(v-u)*t for u, v in zip(left, right))
            tension = math.sin(math.pi*t)
            y = a+(b-a)*s+9*(1-2*s)*tension
            fold = 3*math.cos(19*s+phase)+2*math.sin(34*s+t*2)
            return 240*t-120, y, stay(y)-2-tension*(sag+fold-12*(2*s-1)**2)

        cloth(m, sail, phase, False, horizontal=True)
        for edge in (0, 1):
            m.tube(WOOD, [sail(s, edge) for s in series(0, 1, 20)], 1.55)
            for s in (.02, .33, .7, .98):
                x, y, z = sail(s, edge)
                u = 252*edge-126
                m.tube(flax, [(x, y-2, z), (u, y-2, z+4), (u, y+2, z+4), (x, y+2, z)], 1)
    m.block((0, 0, 435), (244, 734, 102))
    m.eye = ((-510, 110, 175), (0, 0, 319))
    m.inside = ((200, 5, 162), (0, 0, 440))


def build_meshes(ctx):
    builder = dict(zip(OWNED_CONNECTIVES, (_seal_house, _customs_span))).get(ctx["stem"])
    if builder is None:
        return False
    m = ctx["mesh"]
    builder(m)
    # PortMesh normally aligns only WharfTimberWrap. Turn the long horizontal
    # grain into the vertical axis of the weathered connective timber atlas.
    start = 0
    for face, slot in zip(m.faces, m.indices):
        end = start+len(face)
        if m.row["slots"][slot] == "TimberWrap":
            uv = m.uvs[start:end]
            u, v = zip(*uv)
            if max(u)-min(u) > max(v)-min(v):
                m.uvs[start:end] = [(-y, x) for x, y in uv]
        start = end
    return True


# One desk setting per floor in street order. The west bank ends at X=0.
# Reuse measured services (including lid margins) from the landmark halls.
_DESKS = {
    1: ("weigh",), 2: ("scrolls", "chart", "supper"),
    3: ("tally", "guest"), 4: ("customs", "tea"), 5: ("stock",),
    6: ("chart", "scrolls"), 7: ("clerk", "guest"), 8: ("watch", "tea", "freight"),
    9: ("tally", "customs"),
    21: ("guest",), 22: ("watch", "stock", "clerk"), 23: ("tea",),
    24: ("supper", "tally"), 25: ("tea", "freight"), 26: ("supper", "weigh"),
    27: ("scrolls", "chart"), 28: ("customs", "council"), 29: ("stock", "scrolls"),
    37: ("weigh", "tea"), 38: ("clerk", "chart"), 39: ("chart", "council"),
    40: ("tally", "scrolls"), 41: ("hospitality",),
}


def _room(space, lot, catalog):
    import build_shuangjin_interiors as rooms

    number = int(lot["id"][-3:])
    service = _DESKS[number][space["floor"]]
    if space["hasOpenFrontCounter"]:
        # Keep 5B's steaming kettle, returns, fitted shelf and joist suspension.
        items = rooms.storefront(space, lot, catalog, number)
        rooms.trade_lamp(lot, items)
        parent = "WorkBench"
    else:
        preset = rooms.template(space["purpose"], space["layout"])
        berths = rooms.fit_bay(preset, space, lot, [], catalog, number)
        items = [dict(obj, offsetCm=[x, y, 0], yawDeg=yaw)
                 for obj in preset["items"] if obj["supportId"] == "Ground"
                 for x, y, yaw in [berths[obj["id"]]]]
        parent = "F0"
    table = next(obj for obj in items if obj["id"] == parent)
    items = [obj for obj in items if obj["supportId"] != parent]
    for index, (code, u, v) in enumerate(rooms.SERVICE[service]):
        if service == "council":
            # Center the tray on the round half of the tea table and draw
            # the cup inboard of its curved lip.
            if code == "D23":
                u, v = -37, 0
            elif code == "C1":
                u, v = -40, -27
        if service == "customs":
            # Keep the open page below the scale on the narrower writing desk.
            if code == "D26":
                u, v = 42, 11
            elif code == "B7":
                v = -23
        layer = "Functional" if code.startswith("D") else "Incidental"
        items.append(rooms.on_top(table, f"{service}_{index}", rooms.model(code), (u, v), layer))
    return items


def build_room_specs(layout, bounds_probe=None):
    lots = {f"BLD_D3_{n:03}" for n in _DESKS}
    return {s["id"]: _room for s in layout["Spaces"] if s["buildingId"] in lots}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    """Keep surveyed bay footprints. Let the street compiler resolve their bearings."""
    return {
        "stalls": {
            "STL_D3_017": {
                "recipe": "WaxSealCustomsScribe S34 G11",
                "place_settings": {"S34": (
                    ("O7", -57, -17, 7), ("I5", -18, -25, -12), ("O2", -49, 18, -6),
                    ("G31", 49, 18, 8), ("O4", 14, -9, 13), ("C1", 65, -23, 0),
                )},
                "back_stock": "A2:O3,O4",
            },
            "STL_D3_018": {"recipe": "CourierSatchelScrollStall S35 G33 G15", "back_stock": "A2:O6,I8,C1"},
            "STL_D3_019": {"recipe": "BondedTeaBrickSample S28 G35 G17", "back_stock": "A2:M4,C9,O4"},
        },
        "scenes": {
            "SCN_D3_08": {
                "recipe": "VerifyCustomsSeal F2 S2 P1 A16",
                "place_settings": {"S2": (
                    ("O11", -54, -12, -8), ("I5", -13, -20, 12), ("O14", -36, 22, 5),
                    ("O4", 19, -2, -14), ("C9", 48, -23, 0), ("G31", 55, 19, -4),
                )},
            },
            "SCN_D3_15": {
                "pitch": (-1805, -17720, 90),
                "recipe": "D3StampWestCustomsFolio F10 A25 F11",
                "place_settings": {"A25": (
                    ("O7", -49, -3, -8), ("I8", -11, 7, 4), ("G12", 44, -2, 7),
                    ("C1", 10, -11, 0),
                )},
            },
            "SCN_D3_16": {
                "recipe": "D3WeighBondedTeaCrates F12 A26 F13",
                "place_settings": {"A26": (
                    ("O8", -30, -14, 9), ("G13", 22, 9, -6), ("M3", -27, 13, 0),
                )},
            },
            "SCN_D3_17": {
                "recipe": "D3ServeCourierRelayTea P5 A29 P6",
                "place_settings": {"A29": (
                    ("C6", -52, -12, 5), ("M4", -5, 4, -9), ("O9", 51, -3, 11),
                    ("C1", -43, 11, 0), ("C9", 24, -9, 0),
                )},
            },
        },
        "ground_bearings": {"STL_D3_017_Stock": 534, "SCN_D3_15": 526},
    }


def build_site_items(plan):
    # Apply the measured Z corrections to the same records used by the district
    # writer. Preserve layout centres, yaw, street support and route connectors.
    for key, z in (("CONN_D3_051", 603), ("CONN_D3_029", 652)):
        if key in plan.rows:
            row = plan.rows[key]
            delta = z-row["locationCm"][2]
            row["locationCm"] = [*row["locationCm"][:2], z]
            row["offsetCm"][2] += delta
    # Curb stock is on the exterior apron, clear of the serving and door axes.
    if "BLD_D3_039" in plan.rows:
        bay = plan.site_items(3, "BrokerApron", "BLD_D3_039", "Kit_D3_06", "Street_D3")
        bay("Bamboo", "Trade_Garden_01", (-270, -445, -2))
        bay("Sample", "Trade_Goods_17", (-210, -445, -2))
        bay("Hamper", "Trade_Goods_15", (310, -550, 14))
    if "BLD_D3_041" in plan.rows:
        relay = plan.site_items(3, "CourierApron", "BLD_D3_041", "Kit_D3_02", "Street_D3")
        relay("Urn", "Trade_Garden_01", (260, -430, -9))
        relay("Pack", "Trade_Goods_15", (-240, -430, 6))
        relay("Parcel", "Trade_Goods_17", (-180, -430, 4))
    if "CONN_D3_051" in plan.rows:
        desk = plan.site_items(3, "GuildSeal", "CONN_D3_051", "Conn_CivicFocal_03")
        desk("Deed", "Trace_Document_03", (-21, -34, 82), -7)
        desk("Stamp", "Trace_Document_04", (15, -28, 82), 12)
        desk("Cup", "Trace_Ceramic_01", (36, -44, 82))
        desk("Roll", "Trace_Document_02", (-6, 12, 82), 6)
    if "CONN_D3_029" in plan.rows:
        hang = plan.site_items(3, "CustomsSpan", "CONN_D3_029", "Conn_OverheadSpan_03")
        hang("Approach", "Light_StreetLantern_01", (-92, -337, 444.5), 90)
        hang("Return", "Light_StreetLantern_05", (92, 326, 444.5))


def get_cycles_cameras():
    def view(role, eye, target, lens=24):
        return dict(role=role, locationCm=eye, targetCm=target, lensMm=lens)

    return {
        "D3_C1_OverviewNW": view("baseline_overview", (-4014.8, -28278.8, 5194.9),
                                 (3357.5, -20906.5, 787.2), 18/math.tan(math.radians(34))),
        "WestCross": view("approach", (-1350, -22000, 717), (-1350, -21300, 710)),
        "Return": view("reverse", (-1350, -20700, 711), (-1380, -21500, 750)),
        "Folio": view("detail_2_3m", (-1570, -17740, 690), (-1820, -17695, 586), 31),
        "Scribe": view("detail_2_3m", (-1375, -20110, 710), (-1650, -20010, 640), 31),
        "Seal": view("detail_2_3m", (1180, -23900, 745), (1050, -23650, 687), 36),
        "Broker": view("threshold", (-1870, -21460, 685), (-2100, -21220, 623), 19),
        "Canopy": view("dusk_1830", (5710, -16780, 829), (6258, -16760, 961), 19),
        "Lantern": view("night_2300", (6690, -16612, 835), (6260, -16565, 997), 20),
    }
