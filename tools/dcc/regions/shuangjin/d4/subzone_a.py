"""North Lantern Cross and Grand Teahouse forecourt (D4 A, ARCH-013).

Dimensions are local centimetres. Assembly owns NightMarket's four hanging
lamps and the two tea tables. Keep their suspension rails and street bed.
"""
from __future__ import annotations

import math
from functools import partial

from . import cross_shops

SUBZONE_ID = "a"
OWNED_CONNECTIVES = ("SM_Conn_MasonryRetain_04", "SM_Conn_OverheadSpan_04")
OWNED_LANDMARKS = ()


def _ridge_wall(m, c):
    """Battered ashlar, pierced lozenge parapet, scuppers and street-side drain.

    CONN_D4_042 sits on the east curb of LNK_D4_TeahouseRidgeLane (yaw 95 deg),
    where local +Y faces west onto the street and local -Y backs into the east
    D5 hillside. Keep the battered face, carved scuppers, pierced balustrade
    and raised stone runnel facing +Y while dressing -Y cleanly for upper views.
    """
    stone, relief = c.PLAIN, c.SCROLL
    m.block((0, -19, 152.5), (680, 230, 305))
    # Recessed mortar core behind the top battered course keeps daylight out of broken bond.
    m.box(c.BED, (0, -33.5, 98), (678, 199, 196))
    courses = (
        (-240, -95, 41, 180, 277),
        (-201, -52, 93, 224),
        (-264, -130, 6, 152, 285),
        (-209, -78, 52, 189),
        (-271, -136, -9, 120, 246),
        (-224, -88, 45, 184),
    )
    for i, joints in enumerate(courses):
        edges = (-340, *joints, 340)
        front = 96 - i * 5
        for a, b in zip(edges, edges[1:]):
            m.box(stone, ((a+b)/2, (front-134)/2, 16.5+33*i),
                  (b-a-.28, front+134, 32.8), 1.45)
    # Six piers on the street crest, each with stepped plinth, relief neck and lotus bud.
    for x in (-320, -192, -64, 64, 192, 320):
        for z, width, height, mat in (
            (222, 38, 10, stone), (231, 32, 8, relief), (256, 24, 42, stone),
            (280, 30, 6, relief), (286, 36, 6, stone),
        ):
            m.box(mat, (x, 52, z), (width, width, height), 1.2)
        m.tube(stone, [(x, 52, z) for z in (289, 292, 296, 301, 305)],
               (10, 13, 12, 8, 2), 8)
    for x in (-256, -128, 0, 128, 256):
        m.box(c.BED, (x, -29, 207.5), (127.8, 210, 19), 2, cap=c.FLAG)
        m.box(relief, (x, 52, 230), (96, 19, 10), .9)
        m.box(stone, (x, 52, 273), (104, 22, 8), 1.3)
        for side in (-1, 1):
            m.box(stone, (x+side*37, 52, 252), (7, 12, 34), .7)
            m.box(stone, (x+side*30, 52, 252), (21, 10, 6), .6)
            for end in (-1, 1):
                m.beam(stone, (x, 52, 252+end*17), (x+side*22, 52, 252), (9, 6))
    for sign in (-1, 1):
        m.box(c.BED, (sign*330, -29, 207.5), (20, 210, 19), 1.5, cap=c.FLAG)
    # Stepped stone scuppers project west over the street channel. A separate
    # bed, cheeks and brow leave the weep holes open in silhouette.
    for x in (-256, 0, 256):
        m.box(relief, (x, 78, 134), (62, 16, 52), 2)
        m.box(stone, (x, 100, 121), (40, 52, 9), 1.4)
        m.box(relief, (x, 99, 145), (46, 50, 10), 1.6)
        for side in (-1, 1):
            m.box(stone, (x+side*15, 99, 133), (10, 46, 15), 1)
            m.tube(stone, [(x+side*u, 107, 139) for u in (20, 25, 28)], (10, 9, 5))
            m.beam(stone, (x+side*12, 82, 96), (x+side*12, 116, 118), 9)
    # Street-edge raised drainage runnel with paired kerbs and transverse covers.
    m.box(c.BED, (0, 115, 12), (680, 38, 24), .7, solid=True)
    m.box(stone, (0, 127, 16), (680, 14, 32), .8, solid=True)
    m.box(stone, (0, 101, 16), (680, 10, 32), .8, solid=True)
    for x in range(-320, 321, 32):
        m.box(c.FLAG, (x, 115, 27.5), (20, 26, 7), .9)
    m.eye = ((-376, 490, 172), (0, 38, 154))
    m.inside = ((285, -475, 365), (0, 0, 217))


def _lantern_yoke(m, side, wood):
    y = side * 376
    # Exact legacy post, shoe and tie collision. Keep the 287 cm soffits
    # on both projecting lamp bearers clear of the central through lane.
    m.box(wood, (0, y, 235.5), (16, 19, 471), 1.3, solid=True)
    m.box(wood, (0, y, 17), (29, 27, 34), 1.6, solid=True)
    m.box(wood, (0, y, 465), (320, 28, 12), 1, solid=True)
    for z, width, depth, height in (
        (37, 24, 25, 6), (44, 20, 22, 8), (303, 22, 24, 6),
        (316, 24, 27, 20), (329, 22, 24, 6), (425, 23, 25, 10),
        (435, 50, 22, 10), (446, 78, 18, 12), (455.5, 112, 22, 7),
    ):
        m.box(wood, (0, y, z), (width, depth, height), .9)
    m.box(wood, (0, side*315, 323), (13, 148, 13), 1.2)
    m.beam(wood, (0, y, 268), (0, side*310, 321), 9)
    m.box(wood, (0, side*269, 316), (208, 12, 12), 1)
    for hand in (-1, 1):
        m.beam(wood, (0, y, 386), (hand*132, y, 462), 9)
        m.beam(wood, (0, side*269, 326), (hand*76, side*269, 316), 6)
        x = hand * 83
        m.tube(wood, [(x, side*269, z) for z in (310, 305, 300, 293)], (5, 3, 3, 5))
        m.box(wood, (x, side*269, 290), (48, 10, 6), .7)
        for u, z in ((25, 445), (57, 419), (92, 439), (127, 458)):
            m.tube(wood, [(hand*u, y+j, z) for j in (-12, 12)], 2.4)
        for u in (132, 138, 144):
            m.box(wood, (hand*u, y, 462), (3, 28, 17), .5)


def _silk_shade(m, c):
    """Three separately tensioned bolts, separated by narrow slots of sky."""
    wood = c.WOOD
    for side in (-1, 1):
        _lantern_yoke(m, side, wood)

    def height(y):
        return 464 - 24 * (1 - (y/376)**2)

    for hand in (-1, 1):
        m.tube(wood, [(hand*137.6, y, height(y)) for y in c.series(-376, 376, 48)], 1.8)
    for start, end, sag, phase in ((-353, -138, 29, .12), (-123, 103, 40, .45), (125, 352, 32, .76)):
        def silk(s, t):
            y = start + (end-start)*s
            wave = math.sin(math.pi*t)
            fold = 4*math.cos(8*math.pi*s+phase) + 2*math.sin(17*s+9*t)
            return (t-.5)*275.2, y, height(y)-wave*(sag+fold)

        # The shared loft closes the skins around the hem and pins both
        # cable edges. Stay on the plain LD2 bolt, away from the formal band.
        c.cloth(m, silk, phase, False, horizontal=True)
        for y in (start, start+7, end-7, end):
            for hand in (-1, 1):
                x = hand*137.6
                m.tube(wood, [(x, y+j, height(y+j)) for j in (-1.6, 1.6)], 3)
    m.block((0, 0, 428), (275.2, 720, 68))
    # TimberWeathered has vertical fibres. Turn the chart on long rails.
    cursor = 0
    for ids, slot in zip(m.faces, m.indices, strict=True):
        stop = cursor + len(ids)
        if m.row["slots"][slot] == wood:
            chart = m.uvs[cursor:stop]
            u, v = zip(*chart)
            if max(u)-min(u) > max(v)-min(v):
                m.uvs[cursor:stop] = [(-b, a) for a, b in chart]
        cursor = stop
    m.eye = ((-475, 37, 175), (0, 0, 330))
    m.inside = ((-165, 45, 175), (0, 0, 421))


def build_meshes(ctx):
    if ctx["stem"] not in OWNED_CONNECTIVES:
        return False
    import build_shuangjin_connectives as conn

    builder = _ridge_wall if ctx["stem"] == OWNED_CONNECTIVES[0] else _silk_shade
    builder(ctx["mesh"], conn)
    return True


# Ground floor first. Each room gets its own work in progress and a fixed
# berth choice for the shared stair/door solver. Protected HUB_D4_01 west
# strip (013..016), CONN_D4_048 fork (037/038), LM_GrandTeahouse, and
# D4_SubZone_B reseated ridge lot BLD_D4_040 remain untouched.
ROOMS = {
    1: (("supper", 14),),
    2: (("prep", 9), ("tally", 19)),
    3: (cross_shops.hawthorn, ("tribute", 21)),
    4: (("scrolls", 12),),
    5: (("supper", 28), ("clerk", 6)),
    6: (("tea", 10), ("council", 20)),
    7: (("prep", 22), ("prayer", 11)),
    8: (("weigh", 24), ("sewing", 14)),
    9: (("tea", 19), ("prep", 30)),
    10: (("supper", 11), ("tally", 21), ("tribute", 9)),
    11: (("guest", 27), ("prayer", 12)),
    12: (("supper", 8), ("guest", 22)),
    36: (("supper", 30), ("tea", 24), ("guest", 10)),
    39: (cross_shops.flower, ("clerk", 28)),
    41: (("tea", 21), ("guest", 19), ("weigh", 9)),
    42: (("prep", 29), ("supper", 24)),
    43: (("tea", 6), ("tally", 30)),
    44: (("scrolls", 12), ("clerk", 7)),
    53: (cross_shops.parcels, ("sewing", 27)),
    54: (cross_shops.carp, ("weigh", 12)),
    55: (("clerk", 29), ("guest", 21)),     # musician's scores and guest bay
    56: (cross_shops.noodles,),
}


def _furnish(setting, space, lot, catalog):
    import build_shuangjin_interiors as interior

    if callable(setting):
        room = interior.FittedRoom(lot, catalog)
        setting(room)
        return room.items
    service, berth = setting
    if space["hasOpenFrontCounter"]:
        items = interior.storefront(space, lot, catalog, berth)
        interior.trade_lamp(lot, items)
        desk = next(o for o in items if o["id"] == "WorkBench")
    else:
        preset = interior.template(space["purpose"], space["layout"])
        mark = interior.contact_mark(preset, preset["items"][0], berth)
        app = dict(additional=[mark], useVariant=preset["items"][-1]["variant"],
                   berths=interior.fit_bay(preset, space, lot, [mark], catalog, berth))
        items = interior.apply_task(preset, app)
        desk = items[0]
    # Keep the structural fit, shelf lighting and Counter sockets. Replace
    # the generic work surface in its local frame, including rotated bays.
    items = [o for o in items if o["supportId"] != desk["id"]]
    top = dict(desk, topCm=catalog[desk["variant"]]["spanCm"][2])
    for i, (code, x, y) in enumerate(interior.SERVICE[service]):
        layer = "Functional" if code.startswith("D") else "Incidental"
        # Plan.dressing binds incense to the ritual tool by ID.
        key = "Tools" if code == "D43" else f"North_{service}_{i}"
        items.append(interior.on_top(top, key, interior.model(code), (x, y), layer))
    return items


def build_room_specs(layout, bounds_probe=None):
    from . import court_rooms

    return {f"BLD_D4_{lot:03d}_Sp_{index:02d}": partial(_furnish, setting)
            for lot, rooms in ROOMS.items()
            for index, setting in enumerate(rooms, 1)} | court_rooms.room_specs(layout)


# Work pitches are the surveyed curb frames, distinct from layout seeds:
# in particular 041's seed is inside the opera pavilion reservation.
STALLS = {
    35: ("UnwrapOperaFans S35 G41 G3", "A1:T4,O2"),
    38: ("StreetDining S2:C6,M18,C13,M3,O2 A5:O1", "G13"),
    41: ("SteamLotusBuns S5 G35", "G5"),
    43: ("FoldSilkParasols S15 G31 G27", "C1"),
    44: ("PackOsmanthusAlmonds S18:C2,M4,C8,M6,O3 G5", "G11"),
    45: ("MarkOperaLibrettos S1 G17", "G23"),
}
SCENES = {
    25: "D4CoolRoastedTea P14 A21:C12,M8,G19,C1 P15",
    26: "D4InkFanLeaves G20 A22:O18,I15,T12 D8",
    27: "D4WrapOsmanthusCakes P16 A25:C13,M9,C14,O2 P17",
    28: "D4AirOperaSleeves D9 A26:T10,I16 D10",
    29: "D4RestringPipa A22:I17,O19,C15",
    30: "D4TrimWestShrineWick R5 A30 R6",
}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    pitches = {
        "STL_D4_035": (8460, -3000, 100),
        "STL_D4_038": (9420, -4080, 10),
        "STL_D4_041": (8880, -1920, 10),
        "STL_D4_043": (9415, -11164, 0),
        "STL_D4_044": (12080, -11952, 180),
        "STL_D4_045": (9330, -1980, 186),
        "SCN_D4_25": (8109, -1872, 276),
        "SCN_D4_26": (8240, -3477, 276),
        "SCN_D4_27": (9240, -11638, 180),
        "SCN_D4_28": (11880, -10856, 0),
        "SCN_D4_29": (12926, -9466, 94),
        "SCN_D4_30": (7305, -6670, 96),
    }
    stalls = {f"STL_D4_{n:03d}": dict(recipe=recipe, back_stock=stock)
              for n, (recipe, stock) in STALLS.items()}
    scenes = {f"SCN_D4_{n}": dict(recipe=recipe) for n, recipe in SCENES.items()}
    for key, spec in (stalls | scenes).items():
        spec["pitch"] = pitches[key]
    scenes["SCN_D4_30"]["place_settings"] = {
        "A30": (("C16", -36, 11, -8), ("O20", -16, -12, 6), ("H4", 1, 14, 0))
    }
    # Survey the two H16 diagonals and both the rendered and collision
    # surfaces. The outer baskets stand on a different step from the carts.
    return dict(stalls=stalls, scenes=scenes, ground_bearings={
        "STL_D4_038_Stock": 758.32,
        "STL_D4_043_Stock": 662.08,
        "STL_D4_044_Stock": 850.05,
        "STL_D4_045": 771,
        "SCN_D4_27": (691.57, 691, 691),
        "SCN_D4_28": (880, 888.88, 897),
        "SCN_D4_29": 956.26,
        "SCN_D4_30": (683.9, 685, 685.41),
    })


def build_site_items(plan):
    if "BLD_D4_068" in plan.rows:
        ledge = plan.site_items(4, "CakeWindow", "BLD_D4_068", "Kit_D4_14", dry=True)
        ledge("Rice", "Int_Atelier_19", (244, -271, 104), 90)
    if "SCN_D4_30_Item_1" in plan.rows:
        niche = plan.site_items(4, "WestNiche", "SCN_D4_30_Item_1", "Trade_Amenity_30")
        niche("Lamp", "Light_InteriorLamp_04", (30, 2, 88))
    if "CONN_D4_042" in plan.rows:
        wall = plan.site_items(4, "RidgeWatch", "CONN_D4_042", "Conn_MasonryRetain_04")
        wall("Lamp", "Light_InteriorLamp_04", (-256, 8, 217))
        wall("Jar", "Trace_Ceramic_04", (-210, 4, 217), -11)
        wall("Cup", "Trace_Ceramic_01", (-225, -18, 217), 17)
    link = "LNK_D4_NorthLanternCross"
    for key, number, x, z in (("Fans", "02", 9730, 1180), ("Bakery", "01", 11060, 1250)):
        plan.add(4, "NorthCross_"+key, link, "SM_Light_LanternGarland_"+number,
                 (x, -11400, z), 90, layer="Fixture", connectors=("Left", "Right", link))


def get_cycles_cameras():
    def camera(eye, target, fov=68):
        return dict(locationCm=eye, targetCm=target, lensMm=18/math.tan(math.radians(fov/2)))

    return {
        "D4_C1_OverviewNW": camera((540.8, -9363.2, 7047.4), (10508.5, 604.5, 1017.6)),
        "D4_C4_SubZone_B": camera((7800, -3700, 1096), (9200, -2800, 936), 75),
        "D4_A_Wall": camera((13540, -1180, 1210), (13980, -761, 1185), 76),
        "D4_A_Span": camera((7670, -2110, 888), (7715, -1614, 1030), 84),
        "D4_A_Reverse": camera((7748, -1200, 895), (7715, -1614, 1040), 88),
        "D4_A_Cross": camera((10100, -11400, 884), (11060, -11400, 1000), 78),
        "D4_A_Fans": camera((11598, -13168, 995), (11430, -13430, 955), 84),
        "D4_A_Scupper": camera((13755, -765, 1190), (13945, -761, 1170), 62),
        "D4_A_Niche": camera((7540, -6650, 855), (7310, -6685, 780), 78),
    }
