"""The east walk, from the manifest desk to the council chamber.

Positions are in room coordinates. Small articles use local coordinates
on the supporting piece, so moving a counter keeps the whole task together.
"""

from __future__ import annotations


def _print(r):
    """059. Receive a manifest, pull the impression, peg it under the rear light."""
    counter = r.place("Counter", "R10", 203, -18)
    r.on(counter, "SealTray", "R2", 39, 9, "Functional")
    r.on(counter, "Copy", "B15", -11, -11)
    r.on(counter, "Fees", "B8", -53, -15)
    r.on(counter, "HandRest", "P6", -48, 17)
    press = r.place("WorkBench", "F31", -244, 62, 90)
    r.on(press, "Woodblock", "R11", 4, -7, "Functional")
    r.on(press, "Blanks", "B5", -52, 11)
    r.on(press, "InkWater", "C17", 55, -24)
    r.on(press, "Brushes", "R7", 55, 13, "Functional")
    r.place("SettersSeat", "F8", -145, 59, -90)
    r.place("DryingRail", "R12", 205, 209)
    supply = r.place("PaperChest", "F50", -207, 200)
    r.on(supply, "Wrapper", "T5", -24, 0)
    r.on(supply, "Docket", "B12", 19, -5)
    r.on(supply, "Twine", "P7", 42, 11)
    r.place("Shelves", "F40", 260, 101, -90)
    r.place("ProofRunner", "W36", 0, 45, layer="Incidental")
    r.lamp()


def _vault(r):
    """060. A porter can take a chest straight off the cart into the empty berth."""
    r.place("LoadingRack", "R13", 212, 426)
    r.place("TeaStock", "F28", -291, 444)
    r.place("Crate", "R14", 323, -189, -90, "Functional")
    r.place("PortersStool", "F26", 182, -174, 90)
    shelf = r.place("RepackBench", "F37", 389, 43, -90)
    r.on(shelf, "LooseTea", "R17", 19, -6, "Functional")
    r.on(shelf, "Label", "B20", -49, -19)
    r.on(shelf, "Thread", "P11", -54, 14)
    r.on(shelf, "Samples", "P5", -20, 25)
    r.place("StockJars", "F16", 405, 237, -90)
    r.place("Barrel", "D31", 319, 285, layer="Functional")
    r.place("SackJar", "D37", 339, 245, layer="Functional")
    r.place("HandBasket", "D8", 328, 167, layer="Functional")
    desk = r.place("TallyDesk", "F35", -194, 32, 90)
    r.on(desk, "Count", "D29", -27, 0, "Functional")
    r.on(desk, "StockBook", "B13", 25, 8)
    r.on(desk, "FreshBatch", "B18", 30, -11)
    r.place("DragMark", "W15", 180, 293, 90, "Incidental")


def _study(r):
    """060. A ledger left open to the light and one seat for a visitor."""
    desk = r.place("AccountDesk", "F19", 232, -262)
    r.place("Clerk", "F20", 214, -176, 180)
    r.place("Visitor", "F14", 288, -349)
    r.on(desk, "OpenAccounts", "B11", 9, -8)
    r.on(desk, "Abacus", "D29", -39, 16, "Functional")
    r.on(desk, "BrushStand", "R7", 49, 20, "Functional")
    r.on(desk, "WaterCup", "C25", 59, -18)
    r.on(desk, "Receipts", "B10", -43, -21)
    r.place("Reference", "F40", 402, -230, -90)
    r.place("Screen", "F18", -255, -371)
    r.place("Archive", "R18", -185, -67, 90)
    bench = r.place("DocumentChest", "R9", 297, 435)
    r.on(bench, "Record", "B1", 34, 12)
    r.on(bench, "Supper", "D17", -32, 4, "Functional")
    r.on(bench, "LastCup", "C1", 13, -18)
    # The return of the screen gives the bed a private side away from
    # the visitor's stool. Keep the middle of the gallery open to the stair.
    r.place("BedScreen", "F6", 263, 54, 180)
    ledge = r.place("FileLedge", "F11", 393, -51, -90)
    r.on(ledge, "Waybills", "D22", -17, 6, "Functional")
    r.on(ledge, "Lease", "B22", 34, -12)
    r.place("Daybed", "F15", 381, 219, -90)
    r.place("Lamp", "D45", 383, 85, layer="Functional")
    r.place("Mending", "D14", 156, 401, layer="Functional")


def _weigh(r):
    """061. Test the sample while the client waits behind the brass threads."""
    counter = r.place("Counter", "R16", 226, -314)
    r.on(counter, "Balance", "R15", -12, 1, "Functional")
    r.on(counter, "SampleBook", "B4", 78, -12)
    r.on(counter, "ScoopCup", "C9", 78, 17)
    bench = r.place("WorkBench", "F25", 362, -74, -90)
    r.on(bench, "Sample", "R17", 19, -7, "Functional")
    r.on(bench, "Ledger", "B23", -43, -17)
    r.on(bench, "Copy", "B12", -60, 21)
    r.on(bench, "Stamp", "P1", -31, 17)
    r.place("Seat", "F32", 260, -82, 90)
    r.place("TaggedLots", "R13", -236, 415)
    r.place("Shelves", "F28", 341, 436)
    r.place("TeaCakes", "R14", 270, 280, layer="Functional")
    r.place("Screen", "F12", 392, 167, -90)
    files = r.place("ExaminersDesk", "F41", -163, 62, 90)
    r.on(files, "Disputes", "B21", -37, 5)
    r.on(files, "TradeSeal", "R2", 15, 0, "Functional")
    r.on(files, "Twine", "P3", 50, -11)
    r.place("WeightsCase", "D48", -157, -99, layer="Functional")
    r.place("WeighingMat", "W37", 0, -62, layer="Incidental")
    r.lamp()


def _archive(r):
    """061. Sign the receipt outside the screen, collect the two halves inside."""
    r.place("Return", "R6", 258, 424)
    r.place("Lockbox", "F49", 369, 286, -90)
    r.place("CaneBasket", "D20", 206, 366, layer="Functional")
    r.place("Tallies", "R18", 372, -78, -90)
    r.place("Scrolls", "F40", -165, -34, 90)
    r.place("ParcelScreen", "F30", -298, -356)
    desk = r.place("RegisterBench", "F1", 268, -319)
    r.on(desk, "Claim", "R2", 37, 6, "Functional")
    r.on(desk, "Notes", "B7", -13, -15)
    r.on(desk, "Ink", "R7", -52, 19, "Functional")
    r.on(desk, "Rinse", "C5", -52, -15)
    r.on(desk, "TablePolish", "W6", -8, 20)
    r.place("ReadersStool", "F2", 200, -220, 180)
    r.place("Box", "D30", 390, -361, layer="Functional")


def _courier(r):
    """062. Store the pole in its rack and sign for a case at the south door."""
    r.place("Panniers", "R19", -221, 104, 90)
    desk = r.place("ReceiptDesk", "F19", 182, 10)
    r.on(desk, "BrushStand", "R7", 52, 14, "Functional")
    r.on(desk, "Roll", "B2", -36, 17)
    r.on(desk, "Receipt", "B19", -8, -14)
    r.on(desk, "Lockbox", "P9", -59, -19)
    r.on(desk, "Wax", "C8", 52, -23)
    r.place("Chair", "F38", 171, 101, 180)
    r.place("DispatchPress", "R3", 191, 185)
    r.place("TransitBox", "D24", -135, 170, layer="Functional")
    r.place("TarredCord", "P19", -129, 47, layer="Incidental")
    r.place("Wear", "W13", -136, 108, 90, "Incidental")


def _meeting(r):
    """063. Four people can settle an amended chart without closing the passage."""
    table = r.place("CouncilTable", "R20", 245, 4, -90)
    r.on(table, "HarborChart", "R21", -5, 0, "Functional")
    r.on(table, "LastDispatch", "B6", 69, -22)
    r.on(table, "Weights", "P17", 73, 12)
    r.on(table, "ClerksTea", "C17", -79, -17)
    r.on(table, "Chop", "C24", -78, 21)
    for index, (x, y) in enumerate(((143,-57), (145,53), (338,-37), (335,61)), 1):
        r.place(f"Seat{index}", "F2" if index % 2 else "F20", x, y, 90 if index < 3 else -90)
    r.place("CouncilScreen", "F6", 248, 409)
    r.place("HostSeat", "F44", 232, 318)
    court = r.place("TeaReturn", "F17", -139, 40, 90)
    r.on(court, "Service", "D17", 11, 0, "Functional")
    r.on(court, "Kettle", "D13", -37, 0, "Functional")
    r.place("CouncilRecords", "F4", -236, 429)
    r.place("Arrivals", "R6", 240, -222)
    r.place("ShoeBox", "D42", -133, 186, 90, "Functional")
    r.place("GuildRunner", "W38", 0, -7, layer="Incidental")


def _family(r):
    """063. Leave the gallery open beside a mending table and curtained bed."""
    r.place("CedarBed", "R22", 310, 244, -90)
    r.place("Partition", "F12", 275, 101)
    box = r.place("ClothesPress", "F49", 177, 418)
    r.on(box, "Blanket", "T14", 8, 1)
    r.place("ClothesCabinet", "F22", 345, -143, -90)
    sewing = r.place("MendingTable", "F1", 191, -302)
    r.place("LowSeat", "F8", 167, -202, 180)
    r.on(sewing, "Coat", "T17", -22, -13)
    r.on(sewing, "ThreadDish", "P12", 21, 12, "Functional")
    r.on(sewing, "Spool", "P23", 49, 14)
    r.on(sewing, "Tools", "P14", 43, -14)
    r.on(sewing, "ColdTea", "C1", -42, 23)
    r.place("ThreadBasket", "D8", 312, -302, 90, "Functional")
    low = r.place("Bedside", "F5", -135, -26, 90)
    r.on(low, "Teapot", "D17", 2, 0, "Functional")
    r.on(low, "Spoon", "C6", -39, -12)
    r.place("DayCouch", "F15", -239, -338)


_FLOORS = {
    "BLD_D3_059": (_print,),
    "BLD_D3_060": (_vault, _study),
    "BLD_D3_061": (_weigh, _archive),
    "BLD_D3_062": (_courier,),
    "BLD_D3_063": (_meeting, _family),
}


def furnish(space, lot, catalog):
    from build_shuangjin_interiors import FittedRoom

    room = FittedRoom(lot, catalog)
    _FLOORS[lot["id"]][space["floor"]](room)
    return room.items


def room_specs(layout):
    return {s["id"]: furnish for s in layout["Spaces"] if s["buildingId"] in _FLOORS}


# These serve a particular room but bear on the kit. Keep their offsets
# in the building frame. Room assignment and installation use this same list.
WINDOW_FURNITURE = {
    "BLD_D3_059_Sp_01": ("Int_Registry_23", (260, -242, 102), 90),
}


def dress_aprons(plan):
    """Freight stays on the wide flags. Keep paper on the dry side of the drip line."""
    if "BLD_D3_059" in plan.rows:
        # The clerk takes receipts through the dry side window.
        apron = plan.site_items(3, "ManifestStep", "BLD_D3_059", "Kit_D3_02", "Street_D3")
        apron("ParcelRest", "Trade_Freight_05", (-231, -407, 0), -6)
        apron("Basket", "Trade_Goods_31", (-147, -422, 0), 9)
        apron("Foliage", "Trade_Garden_05", (282, -458, 0), 8)
        ledge = plan.site_items(3, "ManifestWindow", "BLD_D3_059", "Kit_D3_02", dry=True)
        slide = ledge("Slide", *WINDOW_FURNITURE["BLD_D3_059_Sp_01"])
        ledge("Receipt", "Trace_Document_08", (-58, 2, 10), -96, support=slide)
        ledge("Twine", "Trace_Personal_07", (49, -3, 10), -79, support=slide)

    if "BLD_D3_060" in plan.rows:
        # The cart's running gear is against the outside kerb. The next
        # chest comes down the centre of the ramp to a free receiving bay.
        apron = plan.site_items(3, "BondedStep", "BLD_D3_060", "Kit_D3_11", "Street_D3")
        apron("Cart", "Trade_Freight_36", (-283, -762, 14.5), -7)
        apron("Trunk", "Trade_Freight_26", (266, -750, 14.5), 4)
        apron("Carrier", "Trade_Goods_35", (188, -750, 14.5), -12)
        apron("Skid", "Trace_Wear_27", (70, -900, 14.57), 98)

    if "BLD_D3_061" in plan.rows:
        apron = plan.site_items(3, "AssayStep", "BLD_D3_061", "Kit_D3_12", "Street_D3")
        apron("SampleChest", "Trade_Freight_01", (252, -715, -8.5), -7)
        apron("ReturnedJar", "Trade_Goods_21", (162, -707, -8.5), 24)
        apron("Shrub", "Trade_Garden_06", (-286, -608, 0), -3)
        apron("Scuff", "Trace_Wear_21", (-58, -620, .08), -6)
    if "BLD_D3_061_Front" in plan.rows:
        ledge = plan.site_items(3, "AssayWindow", "BLD_D3_061_Front", "Storefront_ArcadeBay_01", dry=True)
        ledge("Bowl", "Trace_Ceramic_09", (-143, -12, 100), 4)
        ledge("Scoop", "Trace_Ceramic_06", (-146, 11, 100), 8)

    if "BLD_D3_062" in plan.rows:
        # A dispatch box waits on the lane side, outside the door swing.
        apron = plan.site_items(3, "CourierStep", "BLD_D3_062", "Kit_D3_01", "Street_D3")
        apron("Case", "Trade_Freight_30", (-194, -438, 3), 6)
        apron("Packets", "Trade_Goods_14", (199, -447, 3), -11)

    if "BLD_D3_063" in plan.rows:
        # Leave a place to sit facing the cloth screen across the road.
        apron = plan.site_items(3, "CouncilStep", "BLD_D3_063", "Kit_D3_13", "Street_D3")
        apron("Seat", "Trade_Amenity_09", (222, -690, 12.5))
        apron("PottedTree", "Trade_Garden_11", (-235, -685, 12.5), 11)
        apron("Footprints", "Trace_Wear_09", (190, -747, 12.58), 5)
