"""Twin-Ford central freight alley. Local X follows the quay, Z in cm."""

from __future__ import annotations

SUBZONE_ID = "b"
OWNED_CONNECTIVES = ("SM_Conn_MarketArcade_11",)
OWNED_LANDMARKS = ()


def _pier(m, kit, x, y):
    """Scalloped granite drum, tapered mast and splayed carved knees."""
    wood = kit.WOOD
    m.box(kit.BED, (x, y, -16), (56, 56, 48), 2, solid=True)
    m.tube(kit.SCROLL, [(x, y, z) for z in (8, 12, 17, 24, 28, 32, 35)],
           (25, 25, 19, 21, 23, 21, 17), 20)
    m.block((x, y, 21.5), (42, 42, 27))
    m.tube(wood, [(x, y, z) for z in (35, 42, 55, 301, 322, 335)],
           (16, 17, 14, 12, 14, 16), 20)
    m.block((x, y, 185), (28, 28, 300))
    for z, radius in ((42, 17.5), (51, 15.6), (316, 14.3), (328, 16.6)):
        m.tube(wood, [(x, y, z - 2), (x, y, z + 2)], radius, 24)
    for hand in (-1, 1):
        length = 44 if hand*x > 0 else 90
        ribs = []
        for t in kit.series(0, 1, 9):
            high = 314 + 45*t
            rib = kit.section(x + hand*(10 + length*t), y, 10,
                              high - 11 - 46*(1-t)**3, high)
            ribs.append(rib if hand > 0 else rib[::-1])
        m.loft(ribs, wood)
        m.tube(kit.PLAIN, [(x + hand*(10 + length*.58), y + v, 332)
                           for v in (-6, 6)], 2.4, 12)
    kit.bracket(m, x, y, 334, .87)


def _tally_bay(m, kit, x, y, top):
    """Stone ledger sill and a pegged plank return, outside the through route."""
    wood = kit.WOOD
    m.box(kit.BED, (x, y, -18), (238, 82, 44), 1.4, solid=True)
    for dx in (-86, 86):
        m.box(kit.PLAIN, (x+dx, y, 11), (26, 70, 14), 1.2)
        m.box(wood, (x+dx, y, 18+(top-25)/2), (14, 60, top-25), 1)
        m.box(wood, (x+dx, y, top-10), (26, 72, 6), .8)
    m.box(wood, (x, y, 28), (208, 10, 11), .7)
    for dy in (-34, 34):
        m.box(wood, (x, y+dy, top-14), (221, 5, 14), .6)
    m.box(wood, (x, y, top-3.5), (236, 80, 7), .8)
    m.block((x, y, (top+4)/2), (236, 80, top-4))


def _gable(m, kit, end):
    # Short half-lapped struts below the rising verge. A lime triangle
    # is framed separately from the outer bargeboard on both returns.
    wood = kit.WOOD
    m.loft([[(x, -175, 397), (x, 175, 397), (x, 0, 504)]
            for x in (end*355-4, end*355+4)], kit.LIME)
    for side in (-1, 1):
        for y in (44, 90, 136):
            h = 106 - y*.60
            m.box(wood, (end*363, side*y, 397+h/2), (9, 6, h), .6)
        m.beam(wood, (end*363, 0, 509), (end*363, side*183, 398), 12)
    m.box(wood, (end*363, 0, 451), (11, 16, 114), 1)
    m.box(wood, (end*359, 0, 394), (23, 424, 16), 1.5)
    m.box(wood, (end*370, 0, 442), (6, 104, 9), .8)


def build_meshes(ctx):
    if ctx["stem"] not in OWNED_CONNECTIVES:
        return False
    import build_shuangjin_connectives as kit

    m = ctx["mesh"]
    m.eye = ((-730, -440, 172), (0, 0, 250))
    m.inside = ((-298, 8, 170), (167, -166, 239))
    wood = kit.WOOD
    for side in (-1, 1):
        y = side*199
        for x in (-344, 344):
            _pier(m, kit, x, y)
        # Paired girders with open diamond fretwork above the lamp rail.
        for z, height in ((358, 16), (396, 14)):
            m.box(wood, (0, y, z), (798, 18, height), 1.3)
        for x in range(-264, 265, 48):
            for sign in (-1, 1):
                m.beam(wood, (x, y, 365), (x + sign*24, y, 390), 4)
        _gable(m, kit, side)
        # Short stone returns at the east posts leave a 276 cm cross aisle.
        m.box(kit.BED, (269, y, -11), (86, 88, 58), 1.2, solid=True)
        m.box(kit.SCROLL, (269, y, 22), (88, 90, 8), 1, solid=True)
        for x in (side*344, side*112):
            m.box(wood, (x, 0, 375), (18, 443, 20), 1.2)
            m.box(wood, (x, 0, 446), (14, 16, 122), 1)
            for sign in (-1, 1):
                m.beam(wood, (x, sign*175, 385), (x, 0, 490), 11)
    m.box(wood, (0, 0, 508), (779, 17, 14), 1.2)
    _tally_bay(m, kit, -169, -200, 48)
    _tally_bay(m, kit, -169, 200, 91)
    # Concave tiled roof and a raised, stepped ridge with folded end caps.
    # The rolled verge projects 0.72 cm beyond each tile bed.
    kit.roof(m, 840, 518.553, 423, 553)
    for side in (-1, 1):
        m.tube(kit.TILE, [(side*x, 0, z) for x, z in
                          ((350, 531), (385, 539), (403, 548), (413, 551))],
               (8, 8, 6, 4), 12)
        m.box(kit.TILE, (side*410, 0, 552), (12, 9, 6), .9)
    # The common projector assumes U runs along X on horizontal faces.
    # Weathered timber has longitudinal grain in V. Rotate horizontal runs.
    cursor = 0
    for i, face in enumerate(m.faces):
        stop = cursor + len(face)
        if m.row["slots"][m.indices[i]] == wood:
            uv = m.uvs[cursor:stop]
            u, v = zip(*uv)
            if max(u)-min(u) > max(v)-min(v):
                m.uvs[cursor:stop] = [(-b, a) for a, b in uv]
        cursor = stop
    return True


# Per floor: the work left in progress and its fitted berth preference.
# Keep the pier bench and original arrival frontage out of this dispatch.
_ROOMS = {
    "BLD_D1_003": (("weigh", 11), ("sewing", 8)),
    "BLD_D1_004": (("clerk", 6), ("tea", 5), ("chart", 13)),
    "BLD_D1_005": (("prep", 4), ("guest", 2)),
    "BLD_D1_006": (("supper", 7),),
    "BLD_D1_030": (("tea", 16),),
    "BLD_D1_031": (("chart", 3), ("weigh", 10)),
    "BLD_D1_032": (("tally", 14), ("clerk", 11)),
    "BLD_D1_061": (("tally", 7), ("prayer", 1)),
    "BLD_D1_062": (("sewing", 12), ("guest", 6)),
}


def _room(setting, preference):
    def furnish(space, lot, catalog):
        import build_shuangjin_interiors as rooms

        if space["hasOpenFrontCounter"]:
            items = rooms.storefront(space, lot, catalog, preference)
            rooms.trade_lamp(lot, items)
            table = next(o for o in items if o["id"] == "WorkBench")
        else:
            preset = rooms.template(space["purpose"], space["layout"])
            marks = [rooms.contact_mark(preset, preset["items"][0], preference)]
            berths = rooms.fit_bay(preset, space, lot, marks, catalog, preference)
            items = rooms.apply_task(preset, dict(berths=berths, additional=marks,
                                                 useVariant=preset["items"][-1]["variant"]))
            table = items[0]
        # Replace the whole working surface. All attachments rotate with it.
        items = [o for o in items if o["supportId"] != table["id"]]
        for index, (code, x, y) in enumerate(rooms.SERVICE[setting]):
            layer = "Functional" if code.startswith("D") else "Incidental"
            name = "Tools" if setting == "prayer" and code == "D43" else f"Quay_{setting}_{index}"
            items.append(rooms.on_top(table, name, rooms.model(code), (x, y), layer))
        return items
    return furnish


def build_room_specs(layout, bounds_probe=None):
    return {s["id"]: _room(*_ROOMS[s["buildingId"]][s["floor"]])
            for s in layout["Spaces"] if s["buildingId"] in _ROOMS}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    return {
        "stalls": {
            "STL_D1_041": dict(recipe="ClamPorridgePorterCart S5 G33", back_stock="A2:M6,C4,C9"),
            "STL_D1_042": dict(recipe="QuaysideHawserWinder S8 N20 N4", back_stock="N16"),
            "STL_D1_043": dict(recipe="SaltedFishDryingRacks S10 N10", back_stock="F3",
                               place_settings={"S10": (("G51", -62, 7, -7),
                                                       ("G50", 0, -10, 4),
                                                       ("G37", 60, 10, -8))}),
        },
        "scenes": {
            "SCN_D1_30": "TransferTeaChests F1 A10:O7,O6,C9 F9",
            "SCN_D1_31": "SilkCrateManifest F5 A14:O3,O4,I5 F13",
            "SCN_D1_32": "SpliceNetByReel N9 A13:T4,I3 N24",
        },
        "ground_bearings": {},
    }


_SHOP_FRONTS = (
    ("TallyHouseFront", "BLD_D1_061_Front", "Storefront_FoldedShutter_01", 95),
    ("OilclothFront", "BLD_D1_062_Front", "Storefront_ArcadeBay_01", 100),
)

# Non-modulo curb-skirt micro-detail hugging BLD_D1_061 & BLD_D1_062 wall wings
# outside the 200+ cm alley lane, seated <= 1.0 cm on measured H16/paving ground.
_CURB_SKIRT = (
    ("TallySkirt_Crock", "BLD_D1_061", "SM_Trade_Goods_09", (-12525.0, 4.0, 209.69), 14),
    ("TallySkirt_Planter", "BLD_D1_061", "SM_Trade_Garden_09", (-12595.0, 6.0, 209.45), -11),
    ("TallySkirt_Cask", "BLD_D1_061", "SM_Trade_Freight_03", (-11885.0, -4.0, 213.09), 12),
    ("TallySkirt_Hamper", "BLD_D1_061", "SM_Trade_Goods_31", (-11810.0, -14.0, 214.18), 19),
    ("TallySkirt_Basket", "BLD_D1_061", "SM_Trade_Goods_35", (-11755.0, -18.0, 214.35), -14),
    ("OilclothSkirt_Planter", "BLD_D1_062", "SM_Trade_Garden_19", (-12536.0, 750.0, 209.75), -18),
    ("OilclothSkirt_Creel", "BLD_D1_062", "SM_Trade_Fishing_02", (-12538.0, 832.0, 209.89), 24),
    ("OilclothSkirt_Crock", "BLD_D1_062", "SM_Trade_Goods_33", (-11852.0, 748.0, 213.06), 22),
)


def build_site_items(plan):
    if "LNK_Port_Embankment_02_02" in plan.rows:
        # BRTH_053. The two shoes sit on opposing capstones. The case is
        # out of the wet work area, on the runners of a chocked landward cart.
        quay = plan.site_items(1, "QuayLift", "LNK_Port_Embankment_02_02", "Port_Embankment_02")
        lift = quay("Derrick", "Trade_Freight_41", (225, 163.78, 190), 90)
        hanger = plan.catalog[lift["variant"]]["sockets"]["Lantern"]
        quay("Lamp", "Light_StreetLantern_03", hanger, 90, lift)
        cart = plan.add(1, "QuayLift_Cart", lift["ownerId"], "SM_Trade_Freight_42",
                        (-15934.808, 1148.662, 191.23), -23, layer="Functional",
                        connectors=lift["connectorIds"])
        deck = plan.catalog[cart["variant"]]["sockets"]["Top"]
        quay("Case", "Trade_Freight_43", deck, support=cart)
    if "CONN_D1_088" in plan.rows:
        bay = plan.site_items(1, "QuayTally", "CONN_D1_088", "Conn_MarketArcade_11", dry=True)
        bay("PortLamp", "Light_StreetLantern_01", (-179, -199, 350))
        bay("DeskLamp", "Light_StreetLantern_05", (-189, 199, 350))
        bay("Creel", "Trade_Fishing_02", (258, -213, 26), -6)
        bay("PickleJar", "Trade_Goods_09", (285, -172, 26), 3)
        bay("OilCrock", "Trade_Goods_33", (279, 216, 26), 11)
        bay("ReedTray", "Trade_Goods_31", (258, 175, 26), -8)
        bay("TeaChest", "Trade_Freight_01", (-222, -200, 48))
        bay("Cord", "Trade_Fishing_16", (-109, -199, 48), -9)
        bay("Manifest", "Trace_Document_07", (-208, 187, 91), -9)
        bay("Slips", "Trace_Document_06", (-204, 220, 91), 6)
        bay("Weights", "Trade_Goods_04", (-149, 204, 91), -5)
        bay("Cup", "Trace_Ceramic_09", (-102, 179, 91), 11)
        pot = bay("TeaPot", "Trace_Ceramic_04", (-84, 215, 91), -16)
        pot["motionIds"].append("M11")
        pot["sourceId"] = pot["id"]
        x, y, z = pot["locationCm"]
        height = plan.catalog[pot["variant"]]["spanCm"][2]
        pot["steamSourceCm"] = [round(x), round(y), round(z+height)]
    for prefix, frame_id, variant, span_x in _SHOP_FRONTS:
        if frame_id in plan.rows:
            shop = plan.site_items(1, prefix, frame_id, variant, dry=True)
            shop("EastLamp", "Light_StreetLantern_05", (span_x, 17, 311))
            shop("WestLamp", "Light_StreetLantern_01", (-span_x, 17, 311))
    for key, owner, variant, loc, yaw in _CURB_SKIRT:
        if owner in plan.rows:
            plan.add(1, key, owner, variant, loc, yaw, support="Ground",
                     layer="Functional", connectors=("LNK_D1_CentralFreightAlley",))


def get_cycles_cameras():
    return {
        "D1_B_Porridge": dict(locationCm=(-13300, 395, 377), targetCm=(-13140, 42, 333), lensMm=25),
        "D1_B_Hawser": dict(locationCm=(-11530, 267, 390), targetCm=(-11280, 569, 321), lensMm=24),
        "D1_B_Fish": dict(locationCm=(-10426, 2695, 401), targetCm=(-10127, 2537, 331), lensMm=30),
        "D1_B_Approach": dict(locationCm=(-13080, 285, 380), targetCm=(-12200, 350, 435), lensMm=26),
        "D1_B_Ledger": dict(locationCm=(-12610, 254, 380), targetCm=(-12470, 500, 338), lensMm=29),
        "D1_B_TallyHouse": dict(locationCm=(-12095, -55, 376), targetCm=(-12445, -230, 325), lensMm=24),
        "D1_B_Oilcloth": dict(locationCm=(-12290, 560, 378), targetCm=(-12020, 960, 325), lensMm=24),
        "D1_B_TeaChests": dict(locationCm=(-13740, 260, 375), targetCm=(-13485, 580, 282), lensMm=26),
        "D1_B_Manifest": dict(locationCm=(-11020, 340, 382), targetCm=(-10720, 80, 305), lensMm=26),
        "D1_B_NetSplice": dict(locationCm=(-14890, 2320, 368), targetCm=(-15200, 2465, 275), lensMm=26),
    }
