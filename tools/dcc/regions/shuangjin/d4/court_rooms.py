"""Work, lessons and lodgings around the lantern makers' court, D4 A.

Ground-floor articles are set out in the order of the trade. Allow a turn
from the entry to the west flight and from its head to the upper screens.
The narrow painter's house has the opposite stair direction.
"""

from __future__ import annotations


def _shade_maker(r):
    counter = r.place("Counter", "A1", 216, -225)
    r.on(counter, "FinishedShade", "A2", -46, 3, "Functional")
    r.on(counter, "Receipt", "B3", 2, -8)
    r.on(counter, "Tally", "D29", 46, 13, "Functional")
    r.on(counter, "Tie", "P2", 41, -23)
    bench = r.place("WorkBench", "F31", 354, -39, -90)
    r.on(bench, "SplittingJig", "A3", -6, 8, "Functional")
    r.on(bench, "Silk", "P3", -61, -19)
    r.on(bench, "Blade", "P6", 8, -26)
    r.on(bench, "Cords", "D3", 54, 13, "Functional")
    r.on(bench, "Paste", "C2", 54, -19)
    r.place("MakersBench", "A5", 235, -28, -90)
    r.place("Shelves", "F40", 370, 165, -90)
    r.place("CloudRail", "A4", -235, 356)
    stock = r.place("SilkChest", "F49", 181, 342)
    r.on(stock, "Brocade", "T1", -19, 0)
    r.on(stock, "MarkingCase", "P1", 25, -9)
    r.on(stock, "String", "P7", 39, 11)
    cutting = r.place("CuttingTable", "F37", 322, 325)
    r.on(cutting, "PressDelivery", "A18", -34, 11, "Functional")
    r.on(cutting, "Offcuts", "D2", 41, 11, "Functional")
    r.on(cutting, "Measure", "P6", -39, -24)
    r.on(cutting, "Pattern", "B4", 10, -24)
    r.on(cutting, "YellowThread", "P11", 51, -23)
    # Offset the binding from the low edge of the west capital.
    r.place("LotusBinding", "W39", 16, 0, layer="Incidental")
    r.lamp()


def _evening_rice(r):
    table = r.place("RiceTable", "A6", 353, -17, -90)
    r.on(table, "TwoSettings", "A7", 3, -5, "Functional")
    r.on(table, "Water", "C4", -66, 14)
    r.on(table, "SideDish", "E1", -63, -16)
    r.on(table, "Spoons", "C6", 63, -20)
    r.on(table, "Steamer", "D7", 62, 12, "Functional")
    r.place("NearSeat", "A25", 246, -94, -90)
    r.place("FarSeat", "A25", 240, 56, -90)
    r.place("AugustBed", "A13", 288, 339)
    case = r.place("FamilyChest", "F49", 341, 238)
    r.on(case, "SmallLamp", "D45", -30, 1, "Functional")
    r.on(case, "Needles", "P8", 13, -9)
    r.on(case, "Wrap", "P5", 25, 13)
    r.on(case, "Mending", "P3", 40, -12)


def _writer(r):
    counter = r.place("Counter", "A8", 215, -141)
    r.on(counter, "Album", "A9", -35, 0, "Functional")
    r.on(counter, "BrushRack", "A10", 47, 10, "Functional")
    r.on(counter, "Order", "B6", 32, -20)
    r.on(counter, "Stamp", "P9", 64, -19)
    r.place("Cubbies", "A12", 307, 13, -90)
    r.place("ShopSeat", "F26", 180, 13, 180)
    r.place("BambooScreen", "A11", 318, 183, -90)
    desk = r.place("WritingBench", "R9", 195, 333)
    r.on(desk, "Scroll", "B2", 47, -17)
    r.on(desk, "Ink", "C9", 3, 11)
    r.on(desk, "Brushes", "R7", -51, 5, "Functional")
    r.on(desk, "Petition", "B11", 3, -13)
    r.on(desk, "Weights", "P12", 50, 10)
    r.place("WritingSeat", "A25", 181, 215, 180)
    bundles = r.place("StoreChest", "F50", -242, 330)
    r.on(bundles, "BoundStack", "A18", -15, 0, "Functional")
    r.on(bundles, "Twine", "P11", 38, -13)
    r.on(bundles, "Rate", "B4", 38, 13)
    r.place("ReedBinding", "W40", 0, 60, layer="Incidental")
    r.lamp()


def _private_lessons(r):
    desk = r.place("LongDesk", "A28", 293, -204, -90)
    r.on(desk, "Lesson", "A9", -10, 1, "Functional")
    r.on(desk, "Paperweight", "P1", -67, -12)
    r.on(desk, "Cup", "C1", -66, 21)
    r.on(desk, "Brushes", "R7", 61, 11, "Functional")
    r.on(desk, "Practice", "B5", 54, -18)
    r.place("LessonBench", "A5", 167, -204, -90)
    r.place("Scrolls", "A29", 309, -14, -90)
    chest = r.place("StudentCase", "F50", 183, 235)
    r.on(chest, "TiedScroll", "B10", 31, -14)
    r.on(chest, "Primer", "B1", 25, 7)
    r.on(chest, "OilLamp", "D45", -31, 0, "Functional")
    r.place("FinishedSheets", "A11", 250, 336)


def _writing_family(r):
    r.place("Alcove", "A13", 277, -204, -90)
    r.place("WinterBox", "A12", 305, -9, -90)
    stand = r.place("DressingTable", "R9", 287, 156, -90)
    r.on(stand, "CombBox", "A14", 22, 4, "Functional")
    r.on(stand, "Powder", "P4", -37, -14)
    r.on(stand, "Clasp", "P5", -61, -8)
    r.on(stand, "Bud", "C5", -50, 13)
    r.place("DressingSeat", "F8", 166, 153, -90)
    trunk = r.place("Trunk", "F49", 201, 329)
    r.on(trunk, "Quilt", "T2", -15, 0)
    r.on(trunk, "Lamp", "D45", 33, -1, "Functional")
    r.place("NightBox", "D6", 149, -93, -90, "Functional")
    r.place("WashBasket", "D2", 158, -281, layer="Functional")


def _paper_mill(r):
    counter = r.place("Counter", "R10", -193, -72)
    r.on(counter, "PressedSheets", "A18", -30, 1, "Functional")
    r.on(counter, "Sample", "B1", 26, -17)
    r.on(counter, "Board", "B3", 38, 12)
    r.on(counter, "Binding", "P3", 58, -19)
    r.place("ScrewPress", "A16", -230, 46, 90)
    r.place("DryingRack", "A15", -190, 187)
    bench = r.place("WorkBench", "F37", 191, -73)
    r.on(bench, "Wrappings", "T4", -44, 8)
    r.on(bench, "Divider", "P2", -30, -24)
    r.on(bench, "Stirrer", "C6", 8, -24)
    r.on(bench, "Pulp", "D2", 36, 9, "Functional")
    r.on(bench, "Paste", "C9", 57, -26)
    r.place("LiftedDeckle", "A17", 239, 55, -90)
    r.place("Shelves", "F40", 192, 187)
    r.place("DryingMat", "W41", 0, 40, layer="Incidental")
    r.lamp()


def _rice_cakes(r):
    counter = r.place("CoolingBoard", "F37", 195, -28)
    r.on(counter, "RiceCakes", "A19", -30, -1, "Functional")
    r.on(counter, "Wrappings", "B1", 41, 15)
    r.on(counter, "Cutter", "P6", 37, -18)
    r.on(counter, "Cord", "P3", 59, -16)
    r.place("GrainStock", "A22", 239, 140, -90)
    table = r.place("DoughTable", "A6", -239, 19, 90)
    r.on(table, "Moulds", "A21", -35, -4, "Functional")
    r.on(table, "Steamer", "A20", 48, 3, "Functional")
    rack = r.place("SmallCase", "F50", -181, 216)
    r.on(rack, "Lids", "C7", 35, 0)
    r.on(rack, "Ladle", "C6", 1, -14)
    r.on(rack, "Flour", "E1", -33, -2)
    r.on(rack, "Scoop", "E3", 1, 11)
    r.place("FlowerKnots", "W42", 0, 85, layer="Incidental")


def _tea_stop(r):
    counter = r.place("Counter", "A23", 205, -34)
    r.on(counter, "Teapot", "A24", -35, 4, "Functional")
    r.on(counter, "CakePlate", "E2", 33, -12)
    r.on(counter, "Chopsticks", "C6", 24, 14)
    r.on(counter, "Change", "P4", 64, 13)
    r.on(counter, "TeaBowl", "C9", 65, -15)
    r.place("Shelves", "A26", 299, 109, -90)
    r.place("Guest", "A25", 135, 157, 180)
    r.place("Companion", "A25", 216, 157, 180)
    table = r.place("WorkBench", "F19", 185, 260)
    r.on(table, "ServingTray", "D17", -3, 12, "Functional")
    r.on(table, "Water", "C4", -55, 18)
    r.on(table, "Sweet", "E1", 50, 9)
    r.on(table, "LeftCup", "C1", -41, -20)
    r.on(table, "RightCup", "C9", 36, -22)
    r.on(table, "Spoon", "C6", 0, -19)
    r.place("CeladonBinding", "W43", 0, 40, layer="Incidental")
    r.lamp()


def _tea_lodging(r):
    r.place("Bed", "F3", 216, 251)
    desk = r.place("WashTable", "F37", 278, -5, -90)
    r.on(desk, "Mirror", "A14", 19, 10, "Functional")
    r.on(desk, "Bowl", "C2", -45, -15)
    r.on(desk, "Jug", "C4", -63, 16)
    r.on(desk, "Pins", "P8", 37, -23)
    r.on(desk, "Comb", "P2", -6, -21)
    r.on(desk, "Lamp", "D45", -37, 17, "Functional")
    r.on(desk, "Bud", "C5", 66, 21)
    r.place("Seat", "F8", 159, -54, -90)


def _landscape(r):
    desk = r.place("PaintersTable", "A28", 201, -86, -90)
    r.on(desk, "Palette", "A30", 0, -1, "Functional")
    r.on(desk, "InkStand", "R7", 58, 8, "Functional")
    r.on(desk, "BrushCase", "P6", 55, -21)
    r.on(desk, "TestSheet", "B3", -58, -12)
    r.on(desk, "Rinse", "C9", -45, 20)
    r.on(desk, "Cloth", "P5", -71, 18)
    r.place("RiverScroll", "A27", 212, 78, -90)
    r.place("ScrollJars", "A29", 212, 276, -90)
    r.place("InkChest", "A12", -177, 344)
    chest = r.place("SizingCase", "F50", -171, -151)
    r.on(chest, "BoundSheets", "A18", -20, 2, "Functional")
    r.on(chest, "SpareBrushes", "R7", 35, -8, "Functional")
    r.on(chest, "StampCase", "P9", 31, 15)
    r.place("FernBinding", "W44", 65, 74, layer="Incidental")


def _painters_berth(r):
    r.place("DrawerBed", "A31", 201, -150, -90)
    trunk = r.place("Clothing", "F49", 205, 18, -90)
    r.on(trunk, "SummerWear", "T1", -20, 2)
    r.on(trunk, "Clasp", "P1", 24, -12)
    r.on(trunk, "Comb", "P10", 26, 13)
    r.place("Study", "A27", 207, 284, -90)
    desk = r.place("LowTable", "F50", -173, 329)
    r.on(desk, "Sketches", "B7", 12, -8)
    r.on(desk, "Case", "P2", 28, 15)
    r.on(desk, "NightLight", "D45", -34, 0, "Functional")
    r.place("Stool", "A25", -170, 234, 180)


_FLOORS = {
    "BLD_D4_065": (_shade_maker, _evening_rice),
    "BLD_D4_066": (_writer, _private_lessons, _writing_family),
    "BLD_D4_067": (_paper_mill,),
    "BLD_D4_068": (_rice_cakes,),
    "BLD_D4_069": (_tea_stop, _tea_lodging),
    "BLD_D4_070": (_landscape, _painters_berth),
}


def furnish(space, lot, catalog):
    from build_shuangjin_interiors import FittedRoom

    room = FittedRoom(lot, catalog)
    _FLOORS[lot["id"]][space["floor"]](room)
    return room.items


def room_specs(layout):
    return {s["id"]: furnish for s in layout["Spaces"] if s["buildingId"] in _FLOORS}
