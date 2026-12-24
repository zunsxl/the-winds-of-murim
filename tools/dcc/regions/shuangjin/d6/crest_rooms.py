"""Four sills on Shrine East Cross. All offsets are room-local centimetres.

A station comprises a ground piece (name, design, x, y, heading), then
any number of articles described in worktop coordinates. R refers to the
individual commissions in crest_craft. Other codes use the city inventory.
"""
from __future__ import annotations

# Fixed light and hearth assignments. Both braziers have a clear
# approach from the aisle and room to kneel on the work side.
LIGHTS = {
    "BLD_D6_034_Sp_01": ("SM_Light_HearthEmbers_03", (193, -97, 0)),
    "BLD_D6_035_Sp_01": ("SM_Light_HearthEmbers_03", (-148, -38, 0)),
    "BLD_D6_036_Sp_01": ("SM_Light_InteriorLamp_01", (-240, 44, 0)),
    "BLD_D6_037_Sp_01": ("SM_Light_InteriorLamp_04", (144, -206, 0)),
}

SETTINGS = {
    "BLD_D6_034_Sp_01": (
        # Turn behind the counter from the shutter side. Leave space for
        # the turn around its front corner as well as the straight run.
        ("Counter", "R1", -147, -32, 90,
         ("Block", "R2", -18, 0), ("Wear", "W2", 50, -17),
         ("Work", "B6", 50, 6), ("Seal", "P5", 54, 24)),
        ("Shelves", "R12", -197, 188, 0),
        ("WorkBench", "F25", 186, 166, 0,
         ("BrushRest", "D23", -40, 4), ("Stock", "D22", 28, 22),
         ("Pot", "C12", 42, -16), ("Pattern", "B9", 5, -22)),
        ("FlatFile", "F50", -230, 73, 90,
         ("Blanks", "B13", -34, 6), ("Binding", "T21", 14, 0)),
        ("Seat", "F20", 223, 61, 0),
    ),
    "BLD_D6_035_Sp_01": (
        # Keep the entry and the floor around the hearth empty. A cup
        # remains on the low table next to the visitor's wrapped bundle.
        # Face both the handle and the stack of cups into the aisle.
        ("TeaRange", "R3", -227, 174, 90),
        ("Seat", "R4", 196, 200, 0),
        ("Table", "F49", 202, 92, 0,
         ("Tea", "D17", -23, 8), ("Cup", "C9", 16, -17),
         ("Work", "C18", 27, 8), ("Wear", "W4", -23, -19)),
        ("Spare", "F8", -235, 77, 0),
        ("Pack", "R13", 242, -10, -90),
    ),
    "BLD_D6_036_Sp_01": (
        # Keep the side lights above the press and the inkstone below
        # the taller sash. Seat the scribe by the page, leaving space
        # for another reader to reach the ink and the upper shelves.
        ("Press", "R5", -178, 60, 90),
        ("Shelves", "R6", 189, 181, 0),
        ("Case", "F50", -191, 179, 0,
         ("Register", "B17", -34, -6), ("Cord", "P21", -9, 10),
         ("Folds", "T1", 29, 0)),
        ("WorkBench", "F1", 216, 50, -90,
         ("Ink", "D23", -36, 10), ("Work", "B19", 23, 2),
         ("Copy", "B2", 43, 26), ("Wear", "W26", -41, -22),
         ("Cup", "C25", 14, -28)),
        ("Seat", "F14", 139, -2, 90),
    ),
    "BLD_D6_037_Sp_01": (
        # Pack beside the open arcade, then measure a fresh portion in
        # front of the round light. A 92.5 cm lane runs between
        # the packing rail and the stock case. Leave both ends open.
        ("Counter", "R9", -145, -25, 90,
         ("Mixing", "R10", -29, 4), ("Wrap", "T9", 48, 13),
         ("Work", "M17", 70, -23), ("Case", "P16", 45, -21),
         ("Wear", "W31", -38, -31)),
        ("Shelves", "R8", -306, -54, 90),
        ("WorkBench", "R7", 204, 201, 0),
        ("Drying", "R11", -211, 203, 0),
        ("Packing", "F25", 269, -124, -90,
         ("Ink", "D23", 39, 8), ("Slips", "B22", 34, -22),
         ("Bundle", "D8", -34, 8), ("Drawstring", "P14", -32, -21)),
        ("Chest", "F16", 297, 78, -90),
        ("Samples", "F5", 144, 69, -90,
         ("Scoop", "C6", -32, 6), ("Powder", "M8", 28, -9),
         ("Piece", "M9", 28, 8), ("Saucer", "C2", 1, 1)),
        ("Stool", "F32", 216, 89, 90),
    ),
}


def furnish(space, lot, catalog):
    import build_shuangjin_interiors as room

    def variant(code):
        if code[0] == "R":
            return room.stem("CrestCraft", int(code[1:]))
        return room.model(code)

    items = []
    for name, code, x, y, heading, *articles in SETTINGS[space["id"]]:
        design = variant(code)
        parent = room.item(name, design, (x, y, 0), heading, "Primary")
        items.append(parent)
        surface = dict(parent, topCm=catalog[design]["spanCm"][2])
        for key, piece, u, v in articles:
            layer = "Functional" if piece[0] in ("D", "R") else "Incidental"
            items.append(room.on_top(surface, key, variant(piece), (u, v), layer))
    if space["hasOpenFrontCounter"]:
        room.trade_lamp(lot, items)
    return items
