"""Six rooms on the shipyard cross. Centimetres, in each room's own axes.

A working piece on the floor followed by its articles, in tabletop space.
Both doors have separate routes. Leave the sailmaker's rear landing and the
side of the net maker's outward-opening pair clear of the working benches.
"""

ROOMS = {
    "BLD_D1_066_Sp_01": (
        ("Counter", "F29", -150, -95, 90, (
            ("Fid", "D57", 10, 0), ("SpliceOrder", "B4", -41, 0),
        )),
        ("Seat", "F2", -230, -61, 0, ()),
        ("RopeJack", "F60", -218, 115, 90, ()),
        ("WorkBench", "F1", 208, -89, -90, (
            ("Basket", "D49", -31, 0), ("Tags", "B2", 22, -6), ("Seal", "P2", 52, 11),
        )),
        ("Shelves", "F16", 231, 140, -90, ()),
    ),
    "BLD_D1_067_Sp_01": (
        ("Counter", "F19", 186, -142, -90, (
            ("Joint", "D52", 23, -3), ("Plans", "B3", -37, -18),
            ("Marking", "P2", -41, 11),
        )),
        ("Seat", "F8", 279, -109, 180, ()),
        ("WorkBench", "F61", -257, 138, 90, (
            ("Scarf", "D58", 26, 0), ("Size", "D6", -73, -14),
            ("Index", "B4", -79, 18),
        )),
        ("Shelves", "F22", 272, 168, -90, ()),
        ("Chest", "F50", -261, -71, 90, (
            ("Cloth", "T4", -25, 3), ("Knife", "P3", 27, 5),
        )),
        ("Stool", "F14", -168, 122, -90, ()),
        ("Rack", "F6", -245, -192, 0, ()),
    ),
    "BLD_D1_068_Sp_01": (
        ("Counter", "F1", -176, -295, 90, (
            ("Palm", "D59", 14, 0), ("Basting", "T4", -48, -12),
            ("Notes", "B4", -45, 21),
        )),
        ("Seat", "F2", 201, -294, -90, ()),
        ("Bolts", "F62", 211, -119, -90, ()),
        ("WorkBench", "F11", 213, 88, -90, (
            ("Cut", "D52", -8, 0), ("Needles", "P2", 43, 0),
        )),
        ("Shelves", "F4", 215, 327, -90, ()),
    ),
    "BLD_D1_068_Sp_02": (
        ("BoxBed", "F65", -186, 340, 90, ()),
        ("Desk", "F50", 193, 393, 0, (
            ("NeedleCase", "D62", -13, 0), ("Letter", "B4", 39, -12),
            ("Seal", "P3", 40, 12),
        )),
        ("Seat", "F14", 194, 301, 180, ()),
        ("Clothes", "F4", 218, 54, -90, ()),
        ("Tea", "F5", 218, -281, -90, (
            ("Flask", "D1", 30, 0), ("Cup", "C3", -11, 4),
            ("Bowl", "C1", -36, -2),
        )),
    ),
    "BLD_D1_069_Sp_01": (
        ("Stretcher", "F63", -242, 123, 90, ()),
        ("Seat", "F2", -144, 123, -90, ()),
        ("WorkBench", "F13", 192, 175, 0, (
            ("Shuttles", "D60", -17, 0), ("Line", "P1", 53, 18),
            ("Earthenware", "C1", 54, -14),
        )),
        ("Stool", "F20", 194, 73, 180, ()),
        ("Screen", "F18", 272, -80, -90, ()),
        ("Bag", "F49", -231, -77, 90, (
            ("Flask", "D13", 21, -9), ("Rag", "T4", -25, 6),
        )),
    ),
    "BLD_D1_070_Sp_01": (
        ("Counter", "F64", -177, -87, 90, (
            ("Blocks", "D61", 25, 4), ("Bill", "B2", -40, 13),
            ("Brush", "P2", -46, -19),
        )),
        ("Seat", "F14", -277, -51, 0, ()),
        ("Shelves", "F28", -237, 150, 0, ()),
        ("Rack", "F54", 264, 116, -90, ()),
        ("WorkBench", "F25", 238, -91, -90, (
            ("Samples", "D50", -31, 4), ("Wrap", "T4", 41, -8),
            ("Weights", "P3", 36, 22),
        )),
    ),
}


def furnish(space, lot, catalog):
    import build_shuangjin_interiors as interiors

    items = []
    for name,code,x,y,turn,stock in ROOMS[space["id"]]:
        items.extend(interiors.furnished_station(catalog,name,code,(x,y),turn,*stock))
    if not space["floor"]:
        interiors.trade_lamp(lot,items)
    return items


def clearances(space):
    _,front,_,w,_,_ = space["clearBoxCm"]
    if space["buildingId"]=="BLD_D1_068":
        # West flight, inside of newel, two full turns and screen travel.
        yield -w,-214,0,-53,192,340
        yield -59,-322,0,156,245 if space["floor"] else 404,340
        if space["floor"]:
            yield -w,front,0,156,-196,340
            yield -w,195,0,w,245,340
        else:
            yield -w,front,0,w,-380,340
            yield -w,174,0,156,402,340
    else:
        # Behind the forward weather return, clear of all sloping braces.
        limit = {"BLD_D1_066":-186, "BLD_D1_067":-225,
                 "BLD_D1_069":-192, "BLD_D1_070":-176}
        yield -w,front,0,w,limit[space["buildingId"]],340
