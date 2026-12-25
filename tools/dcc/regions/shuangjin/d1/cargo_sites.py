"""Receiving at Twin-Ford. Positions on the new platforms are world cm.

The centres are those of the complete assets, including the projecting
jib, spare hoist and tapering grips. Keep shelves and hanging lights
in the local frame of each arcade when shifting the cover on land.
"""

# Name, Quayside variant, bottom centre, bearing in degrees.
TRANSFER = (
    # First pier. Working wheel on the near cheek of the crane, with
    # a clear middle carriageway towards the light by the balance.
    ("Crane", 1, (-17492.141, -23361, 176), 180),
    ("Shrouds", 11, (-17361, -23821, 176), 180),
    ("Hawser", 10, (-17402, -22889, 176), 180),
    ("Bales", 4, (-17403.054, -22075.004, 176), 4),
    ("Shade", 2, (-17392.536, -21615, 176), 0),
    ("LampOil", 6, (-17440, -21186, 176), -6),
    ("Carrier", 3, (-15867.698, -22278.064, 195), -12),
    ("OilQuay", 6, (-16321, -21120, 195), 90),
    # Second pier. Battens, cordage and mast timber travel first to
    # the rigging bench and then to the building berth on the right.
    ("Sail", 9, (-17300.038, -15165, 176), 180),
    ("Capstan", 7, (-17334, -14668, 176), 4),
    ("Bollard", 10, (-17479, -13586, 176), -90),
    ("Spars", 8, (-17301, -13499.778, 176), 90),
    ("Floats", 11, (-17082, -13486, 176), 90),
)


def _receipts(bay):
    bay("ScaleLamp", "Light_StreetLantern_01", (64, -199, 350))
    bay("ClerkLamp", "Light_StreetLantern_05", (-166, 199, 350))
    bay("Case", "Trade_Freight_05", (-223, -200, 48))
    bay("Tray", "Trade_Goods_32", (-105, -197, 48), 6)
    bay("Ledger", "Trace_Document_13", (-251, 190, 91), 11)
    bay("Manifest", "Trace_Document_11", (-204, 187, 91), -6)
    bay("Bills", "Trace_Document_10", (-205, 221, 91), 8)
    bay("Tokens", "Trade_Goods_04", (-148, 204, 91), -4)
    bay("Teapot", "Trace_Ceramic_12", (-99, 218, 91), -11)
    bay("ClerkCup", "Trace_Ceramic_09", (-93, 188, 91), 21)
    bay("CustodianCup", "Trace_Ceramic_01", (-73, 179, 91), 8)
    bay("Canister", "Trade_Goods_33", (270, 209, 26))
    bay("Basket", "Trade_Fishing_04", (269, -199, 26), -5)


def _loft(bay):
    bay("MendingLamp", "Light_StreetLantern_05", (45, 199, 350))
    bay("LineLamp", "Light_StreetLantern_01", (-183, -199, 350))
    bay("SoundingPole", "Trade_Fishing_15", (-168, -207, 48), 5)
    bay("Block", "Trade_Fishing_08", (-229, 196, 91), 7)
    bay("Order", "Trace_Document_19", (-151, 189, 91), 7)
    bay("Drawing", "Trace_Document_22", (-152, 221, 91), -4)
    bay("Spool", "Trade_Goods_09", (-88, 201, 91))
    bay("Creel", "Trade_Fishing_06", (269, 195, 26), 16)
    bay("Line", "Trade_Fishing_20", (269, -199, 26), -4)


def fit(plan):
    street = plan.site_items(1, "Receiving", "Street_D1", "Street_D1_Connections")
    for label, number, here, yaw in TRANSFER:
        street(label, f"Trade_Quayside_{number:02}", here, yaw)
    # The arcade has two benches and a clear central crossing. The
    # freestanding scale and rigger's bench bear on the flagstones,
    # while lamps and tools depend directly on the covered structure.
    for key, outfit, item in (
        ("CONN_D1_132", _receipts, ("Balance", "Trade_Quayside_05", (90, -198, 0))),
        ("CONN_D1_133", _loft, ("Deadeyes", "Trade_Quayside_12", (82, 195.925, 0))),
    ):
        if key in plan.rows:
            floor = plan.site_items(1, "Receiving", key, "Conn_MarketArcade_11",
                                    bed="Street_D1", dry=True)
            floor(*item)
            outfit(plan.site_items(1, "Receiving", key, "Conn_MarketArcade_11", dry=True))
