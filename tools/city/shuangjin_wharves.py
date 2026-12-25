"""The five D1 lanes between the shipyard, north canal and freight quay.

Coordinates are UE centimetres. Keep entrance positions and room assignments
explicit so fitting a new household does not re-roll an occupied street.
"""

from __future__ import annotations


# Freight crosses the seawall to these two sheltered work bays. Both
# serve the same quay as the older tally arcade, with opposite returns.
RECEIVING_BAYS = (
    ("CONN_D1_132", "MarketArcade", 11, "LNK_D1_WharfQuaySouth", (-16112,-21638,195), 90, 360),
    ("CONN_D1_133", "MarketArcade", 11, "LNK_D1_WharfQuaySouth", (-16130,-14936,195), 270, 360),
    # Inland drying hall on the east side of the shipyard square.
    ("CONN_D1_134", "MarketArcade", 12, "LNK_D1_RibWalk", (-12870,-16975,203), 270, 360),
)


def _lane(name, kind, width, grade, *knots):
    return {
        "id": "LNK_D1_" + name, "district": 1, "kind": kind,
        "widthCm": width, "headroomMinCm": 340, "gradePct": grade,
        "pointsCm": list(knots),
    }


# The north return skirts the drying racks. Rib Walk shares a raised
# junction with Ferry Row, then lands on the last timber bridge tread.
# Chandler Cross meets Tally Lane behind the arrival court.
WHARF_ROADS = (
    _lane("ShipwrightLane", "alley", 340, 0.5,
          (-11935, -26469, 215), (-11920, -26000, 214), (-11530, -25225, 216),
          (-11945, -23000, 214), (-11950, -21100, 214), (-12005, -19300, 213)),
    _lane("RibWalk", "street", 360, 3.0,
          (-12005, -19300, 213), (-11990, -17350, 214), (-12035, -14700, 213),
          (-12245, -13450, 212), (-12431, -11000, 211), (-12431, -8550, 211),
          (-12431, -7460, 232), (-12431, -7150, 241)),
    _lane("FerryRow", "quay", 360, 2.0,
          (-15700, -7525, 191), (-14400, -7550, 199), (-12431, -7460, 232),
          (-10400, -7480, 223), (-9080, -7440, 231)),
    _lane("TallyLane", "alley", 276, 1.0,
          (-12431, -4779, 211), (-12465, -3200, 211), (-12565, -2750, 210),
          (-12725, -2040, 209), (-12863, -900, 208), (-12870, 316, 206)),
    _lane("ChandlerCross", "street", 300, 0.8,
          (-15380, -2915, 193), (-13300, -2750, 205), (-12565, -2750, 210),
          (-11525, -2790, 216), (-10010, -2820, 226)),
)


def _premise(number, kit, center, yaw, street, use, frame, layout, ground, upper=None, third=None):
    return {
        "id": f"BLD_D1_{number:03d}", "d_idx": kit,
        "centerCm": list(center), "yawDeg": yaw,
        "streetLinkId": "LNK_D1_" + street, "use": use,
        "apertureKind": "OpenStorefront" if frame else "WorkingDoor",
        "storefrontFrame": frame, "groundLayout": layout,
        "groundPurpose": ground, "upperPurpose": upper, "thirdPurpose": third,
    }


_SHUTTER = "SM_Storefront_FoldedShutter_01"
_ARCADE = "SM_Storefront_ArcadeBay_01"

WHARF_LOTS = (
    # North cross. The western depot marks the turn to the quay.
    _premise(71, 3, (-14420, -27201, 199), 178, "NorthShipyardCross",
             "RopeMaker", _SHUTTER, "A", "Workshop", "Bedroom"),
    _premise(72, 1, (-13765, -27264, 203), 177, "NorthShipyardCross",
             "NetMending", _SHUTTER, "B", "DockWorkroom"),
    _premise(73, 4, (-11591, -27353, 216), 175, "NorthShipyardCross",
             "SailLoft", _ARCADE, "C", "MerchantShop", "Workshop"),
    _premise(74, 1, (-10939, -27133, 220), 180, "NorthShipyardCross",
             "Shipwright", _SHUTTER, "D", "Workshop"),
    _premise(75, 2, (-10190, -27308, 225), 159, "NorthShipyardCross",
             "CargoClerk", None, "B", "Archive"),
    _premise(76, 7, (-15695, -25722, 191), 357, "NorthShipyardCross",
             "FreightDepot", _SHUTTER, "D", "Warehouse", "AdminOffice", "Bedroom"),
    _premise(77, 3, (-14756, -25731, 197), 356, "NorthShipyardCross",
             "RopeMaker", _SHUTTER, "C", "Workshop", "StorageLoft"),
    _premise(78, 5, (-13345, -25607, 205), 3, "NorthShipyardCross",
             "Shipwright", _ARCADE, "A", "Workshop", "FamilyLiving"),
    _premise(79, 1, (-12498, -25864, 210), 2, "NorthShipyardCross",
             "Shipwright", _SHUTTER, "C", "DockWorkroom"),
    _premise(80, 10, (-9780, -25760, 227), 2, "NorthShipyardCross",
             "NetMending", None, "B", "DockWorkroom", "Kitchen"),
    # Shipyard sheds and the return through the two rope walks.
    _premise(81, 1, (-10869, -25518, 220), 259, "ShipwrightLane",
             "FreightDepot", _SHUTTER, "D", "DockWorkroom"),
    _premise(82, 2, (-11155, -24476, 219), 275, "ShipwrightLane",
             "WharfStore", _SHUTTER, "A", "MerchantShop"),
    _premise(83, 2, (-12312, -24167, 212), 99, "ShipwrightLane",
             "RopeMaker", _SHUTTER, "A", "Workshop"),
    _premise(84, 1, (-12473, -23466, 211), 95, "ShipwrightLane",
             "NetMending", None, "B", "Workshop"),
    _premise(85, 7, (-11261, -20602, 218), 269, "ShipwrightLane",
             "CargoClerk", _SHUTTER, "C", "AdminOffice", "Archive", "Bedroom"),
    _premise(86, 3, (-12570, -21450, 210), 87, "ShipwrightLane",
             "SailLoft", _ARCADE, "D", "Workshop", "StorageLoft"),
    _premise(87, 4, (-12605, -20861, 210), 87, "ShipwrightLane",
             "Shipwright", _SHUTTER, "B", "DockWorkroom", "Bedroom"),
    _premise(88, 3, (-13208, -20057, 206), 180, "ShipyardCrossAlley",
             "FreightDepot", _ARCADE, "D", "MerchantShop", "PrivateStudy"),
    _premise(89, 1, (-10942, -19785, 220), 182, "ShipyardCrossAlley",
             "WharfStore", None, "C", "MerchantShop"),
    _premise(90, 6, (-9375, -22620, 230), 266, "InlandMarketLane",
             "SailLoft", None, "A", "Warehouse", "Workshop"),
    _premise(91, 1, (-9370, -21765, 230), 265, "InlandMarketLane",
             "Shipwright", _SHUTTER, "C", "DockWorkroom"),
    _premise(92, 1, (-12477, -19944, 211), 88, "ShipwrightLane",
             "RopeMaker", _SHUTTER, "B", "Workshop"),
    # Rib Walk. Leave the west side open to the shipwrights’ yard.
    _premise(93, 1, (-11340, -18720, 218), 274, "RibWalk",
             "CargoClerk", None, "D", "AdminOffice"),
    _premise(94, 6, (-11326, -16258, 218), 271, "RibWalk",
             "Shipwright", _SHUTTER, "A", "Workshop", "PrivateStudy"),
    _premise(95, 5, (-11363, -15256, 217), 268, "RibWalk",
             "FreightDepot", _ARCADE, "A", "Warehouse", "StorageLoft"),
    _premise(96, 1, (-11389, -14440, 217), 272, "RibWalk",
             "RopeMaker", _SHUTTER, "B", "Workshop"),
    _premise(97, 3, (-9436, -16440, 229), 276, "InlandMarketLane",
             "SailLoft", _ARCADE, "C", "Workshop", "Bedroom"),
    _premise(98, 5, (-9955, -14503, 226), 278, "InlandMarketLane",
             "CargoClerk", None, "D", "AdminOffice", "FamilyLiving"),
    _premise(99, 2, (-12784, -13581, 209), 95, "RibWalk",
             "Shipwright", _SHUTTER, "B", "DockWorkroom"),
    _premise(100, 1, (-12804, -12636, 209), 96, "RibWalk",
             "RopeMaker", _ARCADE, "D", "Workshop"),
    _premise(101, 1, (-11580, -12440, 216), 276, "RibWalk",
             "NetMending", None, "C", "Workshop"),
    # Lofts step down to a clear view of the crossing.
    _premise(102, 7, (-11678, -11620, 215), 275, "RibWalk",
             "WharfStore", _SHUTTER, "A", "MerchantShop", "Dining", "FamilyLiving"),
    _premise(103, 4, (-11724, -10758, 215), 268, "RibWalk",
             "CargoClerk", _ARCADE, "C", "AdminOffice", "PrivateStudy"),
    _premise(104, 3, (-11736, -10120, 215), 268, "RibWalk",
             "FreightDepot", _SHUTTER, "B", "Warehouse", "StorageLoft"),
    _premise(105, 1, (-11895, -9350, 214), 271, "RibWalk",
             "SailLoft", None, "D", "Warehouse"),
    _premise(106, 3, (-13109, -11486, 207), 89, "RibWalk",
             "SailLoft", None, "A", "Workshop", "Bedroom"),
    _premise(107, 4, (-13136, -10878, 206), 89, "RibWalk",
             "NetMending", _SHUTTER, "A", "DockWorkroom", "FamilyLiving"),
    _premise(108, 2, (-13556, -10036, 204), 267, "WharfQuaySouth",
             "Shipwright", _SHUTTER, "B", "DockWorkroom"),
    _premise(109, 2, (-9969, -12036, 226), 264, "InlandMarketLane",
             "SailLoft", _SHUTTER, "C", "MerchantShop"),
    _premise(110, 8, (-9715, -10140, 227), 264, "InlandMarketLane",
             "WharfStore", _ARCADE, "D", "MerchantShop", "Kitchen"),
    _premise(111, 10, (-9475, -9168, 229), 289, "InlandMarketLane",
             "CargoClerk", None, "B", "AdminOffice", "Archive"),
    # Ferry Row. Gaps lead to both old quay heads.
    _premise(112, 7, (-15398, -8400, 193), 180, "FerryRow",
             "CargoClerk", _SHUTTER, "D", "AdminOffice", "PrivateStudy", "Archive"),
    _premise(113, 1, (-14641, -8055, 197), 180, "FerryRow",
             "Shipwright", _ARCADE, "C", "DockWorkroom"),
    _premise(114, 5, (-13266, -8109, 206), 182, "FerryRow",
             "NetMending", _SHUTTER, "A", "DockWorkroom", "StorageLoft"),
    _premise(115, 1, (-11819, -8142, 215), 178, "FerryRow",
             "WharfStore", _ARCADE, "C", "MerchantShop"),
    _premise(116, 2, (-9558, -8254, 228), 182, "FerryRow",
             "RopeMaker", _SHUTTER, "B", "Workshop"),
    # The fish curers back onto the freight court at the Tally Lane turn.
    _premise(117, 1, (-13051, -3250, 207), 91, "TallyLane",
             "CargoClerk", _SHUTTER, "D", "AdminOffice"),
    _premise(118, 2, (-11903, -3394, 214), 181, "ChandlerCross",
             "FreightDepot", None, "A", "Warehouse"),
    _premise(119, 5, (-11899, -2212, 214), 1, "ChandlerCross",
             "WharfStore", _ARCADE, "A", "MerchantShop", "FamilyLiving"),
    _premise(120, 2, (-12133, -1418, 213), 279, "TallyLane",
             "RopeMaker", _SHUTTER, "B", "Workshop"),
    _premise(121, 5, (-13403, -1913, 205), 101, "TallyLane",
             "FishCuring", None, "C", "DockWorkroom", "Kitchen"),
    _premise(122, 2, (-13525, -445, 204), 179, "CentralFreightAlley",
             "WharfStore", _SHUTTER, "D", "MerchantShop"),
    _premise(123, 7, (-11287, -526, 218), 180, "CentralFreightAlley",
             "CargoClerk", _ARCADE, "B", "MerchantShop", "AdminOffice", "PrivateStudy"),
    # Eastern merchants and the end of the quay at Loft Cross.
    _premise(124, 3, (-10891, 4221, 220), 183, "LoftCross",
             "RopeMaker", None, "D", "Workshop", "Bedroom"),
    _premise(125, 4, (-8900, -1095, 232), 271, "CenterMarketLane",
             "FreightDepot", _SHUTTER, "C", "MerchantShop", "StorageLoft"),
    _premise(126, 1, (-9227, -347, 230), 280, "CenterMarketLane",
             "FishCuring", _SHUTTER, "A", "DockWorkroom"),
    _premise(127, 4, (-9382, 2260, 230), 281, "CenterMarketLane",
             "Shipwright", _SHUTTER, "C", "DockWorkroom", "PrivateStudy"),
    _premise(128, 3, (-9448, 3005, 229), 281, "CenterMarketLane",
             "NetMending", _ARCADE, "B", "MerchantShop", "FamilyLiving"),
    _premise(129, 2, (-9516, 3766, 229), 262, "CenterMarketLane",
             "FreightDepot", None, "D", "Warehouse"),
    _premise(130, 3, (-15275, 3938, 193), 88, "WharfQuayCenter",
             "RopeMaker", _SHUTTER, "A", "Workshop", "Bedroom"),
    _premise(131, 2, (-13663, 4270, 203), 179, "LoftCross",
             "Shipwright", _ARCADE, "A", "DockWorkroom"),
    # Net menders and sail makers flank the north pier approach.
    _premise(132, 1, (-9216, 10309, 231), 257, "BlackMarketEastLane",
             "SailLoft", _SHUTTER, "B", "Workshop"),
    _premise(133, 7, (-9004, 11140, 232), 258, "BlackMarketEastLane",
             "FreightDepot", None, "C", "Warehouse", "StorageLoft", "Bedroom"),
    _premise(134, 6, (-8933, 12195, 232), 275, "BlackMarketEastLane",
             "WharfStore", _ARCADE, "D", "MerchantShop", "FamilyLiving"),
    _premise(135, 4, (-11285, 12668, 218), 182, "BlackMarketEastLane",
             "RopeMaker", _SHUTTER, "B", "Workshop", "Bedroom"),
    _premise(136, 5, (-10446, 12342, 221), 105, "BlackMarketEastLane",
             "FreightDepot", None, "D", "DockWorkroom", "AdminOffice"),
    _premise(137, 1, (-12349, 9296, 202), 5, "BlackMarketEastLane",
             "NetMending", _SHUTTER, "C", "DockWorkroom"),
    _premise(138, 1, (-14265, 9150, 200), 66, "WharfQuayNorth",
             "SailLoft", _SHUTTER, "A", "Workshop"),
)
