"""ARCH-015. Martial academy, weapon court and South Lantern Cross (cm)."""
from __future__ import annotations

import math

SUBZONE_ID = "c"
SPAN = "SM_Conn_OverheadSpan_10"
GUARDIAN = "SM_Conn_CivicFocal_04"
OWNED_CONNECTIVES = (SPAN, GUARDIAN)
OWNED_LANDMARKS = ("SM_Landmark_MartialHall_Ext", "SM_Landmark_MartialHall_Int")
HALL = "LM_MartialHall"


def _span(m):
    """Paired saddle frames, a three-bolt awning and five split-tail streamers."""
    from build_shuangjin_connectives import WOOD, cloth, series

    for hand in (-1, 1):
        y = hand * 376
        m.box(WOOD, (0, y, 249), (17, 18, 498), 1.6, solid=True)
        m.box(WOOD, (0, y, 23), (32, 28, 46), 2, solid=True)
        for z, width, depth in ((48, 30, 26), (58, 24, 22), (402, 28, 24),
                                (417, 42, 26), (469, 72, 25), (493, 180, 28)):
            m.box(WOOD, (0, y, z), (width, depth, 16 if z == 493 else 9), 1.2)
        for s in (-1, 1):
            m.beam(WOOD, (0, y, 416), (s*73, y, 486), 9)
            m.beam(WOOD, (0, y, 456), (s*32, y, 470), 6)
            for dx in (0, 6, 12):
                m.box(WOOD, (s*(71+dx), y, 492), (3, 28, 18), .5)
        # Bracket arms and through pegs for two under-slung paper lamps.
        m.box(WOOD, (0, hand*329, 385), (14, 118, 12), 1, solid=True)
        m.beam(WOOD, (0, y, 323), (0, hand*320, 380), 9)
        m.box(WOOD, (0, hand*292, 392), (20, 15, 5), 1)

    def cable(x, y):
        return x, y, 488 - 24*(1-(y/376)**2)

    for x in (-72, 72):
        m.tube(WOOD, [cable(x, y) for y in series(-376, 376, 60)], 2.2)
    for left, right, sag, phase in ((-353, -136, 30, .15), (-119, 95, 44, .52), (112, 353, 35, .8)):
        def shade(s, t):
            y = left + (right-left)*s
            drop = math.sin(math.pi*t) * (sag + 4*math.sin(18*s + phase))
            return 144*t-72, y, cable(0, y)[2]-drop

        cloth(m, shade, phase, False, horizontal=True)
    for center, drop in ((-282, 80), (-134, 92), (0, 101), (134, 87), (282, 75)):
        def streamer(s, t):
            y = center + (s-.5)*(86-18*t)
            hem = drop - 21*(1-abs(2*s-1))
            return -72+t*(6*math.sin(15*s)+4), y, cable(0, y)[2]-hem*t

        cloth(m, streamer, (center+350)/700, False)
    m.block((0, 0, 453), (148, 712, 82))
    m.eye = ((-525, 138, 173), (0, 0, 312))
    m.inside = ((-200, 45, 175), (0, 0, 418))


def _tablet(m, y, base, scale, timber, ink):
    """Raised brush strokes for 武德. Local coordinates measured from lower left."""
    wu = (
        ((14, 79), (42, 81)), ((3, 61), (88, 64)), ((29, 60), (29, 18)),
        ((30, 41), (48, 43)), ((12, 45), (12, 14)), ((2, 10), (52, 24)),
        ((56, 91), (60, 52), (69, 24), (86, 6), (91, 23)), ((72, 87), (82, 76)),
    )
    de = (
        ((23, 91), (4, 73)), ((25, 68), (2, 45)), ((15, 57), (15, 4)),
        ((32, 79), (89, 82)), ((61, 93), (57, 66)),
        ((34, 43), (34, 64), (87, 66), (87, 44), (34, 43)),
        ((51, 64), (51, 44)), ((69, 65), (69, 44)), ((29, 34), (91, 35)),
        ((36, 23), (28, 9)), ((47, 25), (49, 8), (72, 6), (76, 16)),
        ((58, 27), (66, 19)), ((83, 26), (93, 12)),
    )
    with m.at(0, y, base):
        m.box(timber, 0, 0, 0, 260*scale, 10, 130*scale)
        for s in (-1, 1):
            m.box(timber, s*127*scale, -5, 0, 8*scale, 7, 130*scale)
        for z in (0, 123):
            m.box(timber, 0, -5, z*scale, 278*scale, 9, 8*scale)
        # Viewed from the entrance in UE, screen right is local -X.
        for left, glyph in ((-106, wu), (12, de)):
            for line in glyph:
                pts = [(-(left+x)*scale, -5.7, (16+z)*scale) for x, z in line]
                for a, b in zip(pts, pts[1:]):
                    m.beam(ink, a, b, 2, 5*scale)


def _exterior(m, lm, layout, x, y):
    style = lm.HALLS["MartialHall"]
    peak = m.row["boundsCm"][5]
    door = next(d for d in layout["Doors"] if d["doorId"] == HALL + "_Door_01")
    m.entrance = layout["DoorsIndex"]["variants"][door["variant"]]
    # Use the shared open-backed tile courses on the continuous roof skin.
    m.headland = True
    lm.perimeter(m, x, y, peak, style)
    lm.hall_shell(m, x, y, peak, style)
    m.headland = False
    _tablet(m, -1202, 302, .49, lm.WOOD, lm.STONE)
    for s in (-1, 1):
        for u in (207, 461):
            m.turned(lm.STONE, s*u, -1183, -38, [(25, 0), (25, 52), (20, 58), (21, 68)])
            m.beam(lm.WOOD, (s*u, -1183, 269), (s*(u+59), -1183, 342), 10, 11)
        m.box(lm.WOOD, s*335, -1180, 331, 254, 12, 16)
        m.box("pine", s*335, -1187, 331, 242, 4, 15)
        # Return the tiled veranda over the waiting racks, with exposed
        # rafter ends and knee braces beneath its swept drip line.
        with m.at(s*1342, -675, 0, s*math.pi/2):
            for u in (-375, -125, 125, 375):
                lm.teahouse_post(m, u, 278, 0, 333, 12, lm.WOOD)
                for hand in (-1, 1):
                    m.beam(lm.WOOD, (u, 278, 276), (u+hand*55, 278, 332), 8, 10)
            m.box(lm.WOOD, 0, 278, 329, 936, 16, 18)
            for i in range(-20, 21):
                lift = 22*(abs(i)/20)**6
                m.beam(lm.WOOD, (23*i, 79, 368), (23*i, 323, 337+lift), 7, 8)
                m.beam(lm.TILE, (23*i, 72, 381), (23*i, 328, 350+lift), 24, 18)
                m.beam(lm.TILE, (23*i, 70, 394), (23*i, 336, 363+lift), 8, 9)
            m.hull(0, 225, 343, 940, 208, 29)
    for u in range(-1300, 1301, 50):
        m.beam(lm.WOOD, (u, -204, 822), (u, -273, 805), 8, 10)
    m.box(lm.WOOD, 0, -225, 778, 2680, 19, 23)


def _rack(m, lm, spears):
    """Mortised stands with ferrules, bound grips and scabbard slides."""
    wood = lm.DRY
    cross = 140 if spears else 84
    for x in (-132, 132):
        m.box(wood, x, 0, 0, 24, 68, 9)
        m.box(wood, x, 9, 9, 12, 13, cross+17)
        m.beam(wood, (x, -27, 8), (x, 8, 60), 8, 7)
        m.turned("lotus", x, 9, cross+26, [(6, 0), (8, 6), (3, 13)], 10)
    m.box(wood, 0, 0, 9, 280, 34, 12)
    m.box("pine", 0, 8.5, cross, 281, 9, 13)
    m.hull(0, 0, 0, 282, 41, cross+13)
    for x in (-102, -68, -34, 0, 34, 68, 102):
        m.box(wood, x, -3, cross-2, 18, 20, 6)
        if spears:
            top = 254-abs(x)*.24
            m.turned(wood, x, -6, 21, [(4, 0), (3, top-21)], 10)
            m.turned("grip", x, -6, 71, [(4.5, 0), (4.5, 38)], 10)
            m.turned("lacquer", x, -6, top-22, [(9, 0), (4, 17), (5, 21.5)])
            m.turned(lm.STONE, x, -6, top, [(3, 0), (6, 9), (.45, 39)], 4)
        else:
            m.box("lacquer", x, -6, 21, 9, 6, 90)
            for z in (21, 59, 104):
                m.box("stock", x, -6, z, 10, 7, 5)
            m.box("lotus", x, -6, 111, 21, 8, 5)
            m.turned("grip", x, -6, 116, [(3, 0), (3, 25), (6, 28), (4, 32)], 10)


def _dummy(m, lm):
    m.turned(lm.STONE, 0, 0, 0, [(43, 0), (43, 9), (35, 18), (30, 25)], 12)
    m.turned(lm.DRY, 0, 0, 25, [(18, 0), (21, 43), (21, 155), (18, 165)], 20)
    for z in (40, 95, 158):
        for dz in range(0, 15, 3):
            m.turned(lm.BAMBOO, 0, 0, z+dz, [(21, 0), (22, 1.5), (21, 3)])
    for s in (-1, 1):
        with m.at(angle=s*.52):
            m.turned(lm.DRY, 0, 0, 134+s*8, [(7, 0), (6, 52), (4, 79)], 12, True)
    m.beam(lm.DRY, (0, 0, 83), (0, -58, 66), 11, 10)
    m.beam(lm.DRY, (0, -58, 66), (0, -68, 14), 10, 10)
    m.hull(0, -12, 0, 80, 110, 190)


def _sanctum(m, lm):
    wood = lm.DRY
    # Three recessed bays, a cloud frieze and a hanging tablet over the censer.
    for x in (-352, 0, 352):
        m.box(wood, x, 1092, 0, 352, 16, 764)
        m.box("pine", x, 1082, 126, 287, 6, 464)
        for z in (88, 607, 692):
            m.box("cloud", x, 1074, z, 340, 12, 26)
        for dx in (-152, 152):
            m.box(wood, x+dx, 1072, 0, 14, 18, 745)
        if x:
            lm.drape(m, x, 1056, 168, 130, 380, 7)
            m.box("stock", x, 1056, 548, 163, 9, 9)
            for dx in (-70, 70):
                m.box(wood, x+dx, 1072, 546, 8, 32, 12)
    _tablet(m, 1061, 341, 1.66, "lacquer", lm.PAPER)
    for x in (-185, 185):
        for y in (920, 980):
            m.box(wood, x, y, 0, 16, 16, 102)
            m.box("stock", x, y, 4, 19, 19, 14)
        m.box(wood, x, 950, 18, 14, 70, 12)
    m.box("vine", 0, 920, 72, 370, 12, 29)
    m.box(wood, 0, 950, 102, 424, 92, 12)
    m.hull(0, 950, 0, 424, 92, 114)
    m.turned("stock", 0, 950, 114, [(29, 0), (24, 7), (37, 19), (33, 34), (39, 39)], 24)
    for x in (-9, 0, 9):
        m.turned(wood, x, 950, 153, [(1, 0), (1, 52)], 8)
        m.turned("lacquer", x, 950, 205, [(1, 0), (1, 3)], 8)
    for s in (-1, 1):
        m.turned(lm.PAPER, 91*s, 949, 114, [(12, 0), (19, 18), (10, 32), (11, 43)])
        m.box("lacquer", s*192, 950, 114, 11, 93, 9)


def _interior(m, lm, x, y):
    stone, wood = lm.STONE, lm.DRY
    m.box(stone, 0, 0, -40, 2*x, 2*y, 25, hit=True)
    # Flush thresholds and staggered court flags over a continuous mortar bed.
    m.box(stone, 0, -661, -15, 2*x, 958, 14.6)
    m.hull(0, -661, -15, 2*x, 958, 15)
    for row in range(10):
        cuts = [-x, *range(-1260+66*(row & 1), 1340, 134), x]
        for a, b in zip(cuts, cuts[1:]):
            m.box(stone, (a+b)/2, -1140+(row+.5)*95.8, -.4, b-a-.32, 95.5, .4)
    lm.teahouse_boards(m, -x, x, -182, y, 0, 15)
    lm.interior_gate(m, x-2, 440, "pine")
    m.box(stone, 0, y-12, -38, 2*x, 24, 65)
    m.box(wood, 0, y-24, 27, 2*x, 10, 10)
    for s in (-1, 1):
        m.box(stone, s*(x-12), 0, -38, 24, 2*y, 65)
        m.box(wood, s*(x-24), 0, 27, 10, 2*y, 10)
        m.box(stone, s*(x+170)/2, -y+12, -38, x-170, 24, 65)
        m.box(wood, s*(x+170)/2, -y+24, 27, x-170, 10, 10)
        for side in (-1, 1):
            m.box(stone, s*(x+270)/2, -200+side*15, -30, x-270, 13, 56)
        with m.at(s*814, -464, 0, -s*.17):
            _rack(m, lm, s > 0)
        with m.at(s*681, -819, 0, -s*1.85):
            _dummy(m, lm)

    # Upper study is at y=30..490. Keep its deck continuous and open the
    # double-height space over the far end of the practice floor instead.
    deck = lm.teahouse_boards
    deck(m, -1336, 1336, -198, 38, 440)
    deck(m, -1336, 1050, 38, 525, 440)
    deck(m, -1336, -560, 525, 890, 440)
    deck(m, 560, 1050, 525, 890, 440)
    deck(m, -1336, -560, 890, 1136, 440)
    deck(m, 560, 1336, 890, 1136, 440)
    with m.at(1188, 38, 0, math.pi/2):
        lm.teahouse_grand_stair(m, 852, 440, 224)
    with m.at(1044, 464, 440, math.pi/2):
        lm.teahouse_rail(m, 0, 0, 0, 852)
    lm.teahouse_rail(m, 0, 517, 440, 1120, accent=True)
    for s in (-1, 1):
        with m.at(568*s, 825, 440, math.pi/2):
            lm.teahouse_rail(m, 0, 0, 0, 600, accent=True)
        for v in (-99, 505, 1025):
            lm.teahouse_post(m, s*585, v, 0, 421, 17)
            lm.bracket(m, s*585, v, 424, 3)
            lm.teahouse_post(m, s*585, v, 440, 360, 14, shoe=False)
            lm.bracket(m, s*585, v, 799, 2)
        with m.at(s*881, 219, 440, -s*math.pi/2):
            _rack(m, lm, s < 0)
        for v in range(580, 1100, 83):
            m.box(wood, s*562, v, 772, 1124, 14, 28)
        m.box(wood, s*585, 502, 770, 26, 1210, 28)
        m.box(wood, 570*s, 780, 395, 26, 680, 29)
    for v in (-91, 497):
        m.box(wood, 0, v, 400, 2080, 32, 24)
    # Tie beams over the study leave 332 cm above the boards. The open
    # fretwork returns stop short of the overlook and both access bays.
    for v in (-92, 209, 497):
        m.box(wood, 0, v, 772, 2060, 18, 28)
        for s in (-1, 1):
            m.beam(wood, (s*577, v, 706), (s*496, v, 778), 9, 11)
    for s in (-1, 1):
        with m.at(s*380, 263, 440, math.pi/2):
            m.box(wood, 0, 0, 0, 199, 12, 67, hit=True)
            m.box("key", 0, -7, 19, 186, 3, 32)
            lm.lattice(m, 0, 67, 199, 182, 2)
            m.box(wood, 0, 0, 249, 220, 17, 11)
            for edge in (-1, 1):
                m.turned("lotus", 96*edge, 0, 260, [(8, 0), (9, 7), (3, 16)], 12)
        lm.teahouse_post(m, s*585, 209, 440, 360, 14, shoe=False)
        lm.bracket(m, s*585, 209, 799, 2)
    _sanctum(m, lm)


def build_meshes(ctx):
    m, stem = ctx["mesh"], ctx["stem"]
    if stem == SPAN:
        _span(m)
    elif stem == GUARDIAN:
        from .guardian import carve
        carve(m)
    elif stem in OWNED_LANDMARKS:
        import build_shuangjin_landmarks as lm

        layout = ctx["layout"]
        lot = next(r for r in layout["Lots"] if r["id"] == HALL)
        x, y = map(max, zip(*lot["footprintCm"]))
        if m.dry:
            _interior(m, lm, x-10, y-10)
        else:
            _exterior(m, lm, layout, x, y)
    else:
        return False
    return True


# South of Martial North Alley (excluding BLD_D4_050, owned by D4_SubZone_B / ARCH-014).
# Entries follow published space order on each lot; every floor has its own service and mark.
SERVICES = {
    26: (("sewing", 12), ("tea", 6)),
    27: (("prep", 21),),
    28: (("supper", 19), ("tea", 27), ("sewing", 24)),
    29: (("supper", 20), ("guest", 22)),
    30: (("prep", 8),),
    31: (("council", 28), ("clerk", 10)),
    32: (("sewing", 10),),
    33: (("prep", 14), ("guest", 29)),
    34: (("tea", 7),),
    35: (("tea", 11), ("tally", 14)),
    49: (("guest", 6), ("clerk", 30)),
    51: (("prep", 22), ("sewing", 7), ("tally", 28)),
    52: (("supper", 11), ("clerk", 21)),
    61: (("tally", 4), ("tea", 20)),
    62: (("supper", 9), ("prep", 8)),
    63: (("council", 19), ("clerk", 29)),
    64: (("guest", 11),),
}


def _furnish(space, lot, catalog):
    import build_shuangjin_interiors as bi

    if lot["id"] == HALL:
        items = bi.landmark(space)
        # Preserve existing task anchors (including Tools for the altar).
        parent, service = {
            "LM_AncestralChamber": ("Bay0", "tea"),
            "LM_ChangingRooms": ("Bay1", "sewing"),
            "LM_MainHall": ("Bay2", "prayer"),
            "LM_TrainingCourt": ("Bay2", "robes"),
        }[space["layout"]]
        table = next(o for o in items if o["id"] == parent)
        items = [o for o in items if o["supportId"] != parent]
    else:
        service, mark = SERVICES[int(lot["id"][-3:])][space["floor"]]
        if space["hasOpenFrontCounter"]:
            items = bi.storefront(space, lot, catalog, mark)
            bi.trade_lamp(lot, items)
            table = next(o for o in items if o["id"] == "WorkBench")
            items = [o for o in items if o["supportId"] != "WorkBench"]
        else:
            plan = bi.template(space["purpose"], space["layout"])
            table = plan["items"][0]
            plan["items"] = [o for o in plan["items"] if o["supportId"] != table["id"]]
            contact = [bi.contact_mark(plan, table, mark)]
            berths = bi.fit_bay(plan, space, lot, contact, catalog, mark)
            items = bi.apply_task(plan, dict(additional=contact, berths=berths))
            table = items[0]
    for i, (code, u, v) in enumerate(bi.SERVICE[service]):
        if code == "D23" and table["variant"] == bi.model("F13"):
            # Inset the writing set from the curved edge of the twin tea tables.
            u, v = -38, 4
        layer = "Functional" if code.startswith("D") else "Incidental"
        key = "Tools" if code == "D43" else f"Practice{i}"
        items.append(bi.on_top(table, key, bi.model(code), (u, v), layer))
    return items


def build_room_specs(layout, bounds_probe=None):
    owners = {f"BLD_D4_{n:03}" for n in SERVICES} | {HALL}
    return {s["id"]: _furnish for s in layout["Spaces"] if s["buildingId"] in owners}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    return {
        "stalls": {
            "STL_D4_003": dict(recipe="LinimentAndBindings S3 G33 G3",
                               back_stock="A2:H3,C4,H9"),
            "STL_D4_006": dict(recipe="StreetDining S6:C6,M6,C13,M11 A5:C9,O1",
                               back_stock="A9:T4,C2"),
            "STL_D4_009": dict(recipe="SteamingGingerBroth S9 G39 A6:C4,M8,C1",
                               back_stock="A14:C3,M7,C9"),
            "STL_D4_050": dict(recipe="WhetstoneTrainingSword S27 G43 G32 A13:I20,O24",
                               back_stock="A23"),
            "STL_D4_051": dict(recipe="SkewerLanternCart S33 G44",
                               back_stock="A10:C3,M3,C10"),
            "STL_D4_052": dict(recipe="PlumTeaPeanuts S30:C3,M3,C10,M8 A9:C4,C1",
                               back_stock="A18:M8,C1,M9"),
        },
        "scenes": {
            "SCN_D4_37": "D4FitJianScabbardRack D22 A13:I20,O24,T13 D16",
            "SCN_D4_38": "D4MidnightNoodleBench A14:C4,M7,C2 A5:C22,M12,C1 P25",
            "SCN_D4_39": "D4StorytellerTeaTable G25 A17:C23,O1,M13 D17",
            "SCN_D4_40": "D4SparringPostLiniment P26 A18:C24,M14,H7 A23",
            "SCN_D4_41": "D4MartialHonorIncense R9 A21:C25,O2,H8 R10",
        },
        "ground_bearings": {"STL_D4_009": (799, 799, 798), "SCN_D4_38": (799, 799, 799)},
    }


def build_site_items(plan):
    if "CONN_D4_036" in plan.rows:
        span = plan.site_items(4, "WudeSpan", "CONN_D4_036", "Conn_OverheadSpan_10")
        span("East", "Light_StreetLantern_01", (0, 292, 379), 90)
        span("West", "Light_StreetLantern_05", (0, -292, 379))
    if OWNED_LANDMARKS[0] in plan.rows:
        gate = plan.site_items(4, "WudeGate", OWNED_LANDMARKS[0], OWNED_LANDMARKS[0][3:])
        for s in (-1, 1):
            gate(f"Gate{s+1}", "Light_StreetLantern_01", (s*335, -1180, 331))
            gate(f"Court{s+1}", "Light_StreetLantern_05", (s*1064, -675, 329))
    if OWNED_LANDMARKS[1] in plan.rows:
        hall = plan.site_items(4, "Wude", OWNED_LANDMARKS[1], OWNED_LANDMARKS[1][3:], dry=True)
        for s in (-1, 1):
            hall(f"Offering{s+1}", "Light_InteriorLamp_04", (s*150, 950, 114))
            hall(f"Gallery{s+1}", "Light_StreetLantern_05", (s*405, 746, 772))
            hall(f"Hall{s+1}", "Light_StreetLantern_01", (s*385, 497, 400))
            hall(f"Study{s+1}", "Light_StreetLantern_05", (s*242, 209, 772))
        hall("Stair", "Light_StreetLantern_05", (1085, 580, 772))
        pot = hall("Tea", "Trace_Ceramic_04", (50, 925, 114))
        pot["motionIds"].append("M11")
        pot["sourceId"] = pot["id"]
        pot["steamSourceCm"] = [*pot["locationCm"][:2], pot["locationCm"][2] + 23]
        hall("Cup", "Trace_Ceramic_01", (70, 925, 114), 16)


def get_cycles_cameras():
    # The academy faces west. Local (u,v) maps to (11200+v,9200-u).
    shots = {
        "D4_C_Forecourt": ((8950, 9090, 973), (10050, 9200, 1160), 23),
        "D4_C_Span": ((7810, 8850, 963), (7713, 9459, 1100), 22),
        "D4_C_Veranda": ((10180, 9220, 1120), (10710, 8580, 1100), 20),
        "D4_C_Wude": ((11595, 9200, 1120), (12260, 9200, 1250), 19),
        "D4_C_Gallery": ((11730, 8730, 1560), (11410, 8305, 1540), 19),
        "D4_C_Study": ((11105, 9030, 1560), (11530, 9330, 1480), 21),
        "D4_C_Changing": ((11575, 9810, 1120), (11260, 9830, 1040), 17),
        "D4_C_Gate": ((9460, 9540, 1015), (10050, 9200, 1200), 20),
        "D4_C_Bindings": ((9030, 9100, 970), (9290, 8701, 890), 26),
        "D4_C_Hawker": ((9145, 9385, 970), (8870, 10055, 904), 27),
        "D4_C_Stair": ((11091, 8030, 1120), (11700, 8015, 1270), 20),
        "D4_C_Sparring": ((10370, 8840, 1120), (10450, 8510, 1055), 23),
    }
    return {name: dict(locationCm=eye, targetCm=target, lensMm=lens)
            for name, (eye, target, lens) in shots.items()}
