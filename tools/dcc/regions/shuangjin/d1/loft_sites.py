"""Mending, winding, laying new ribs. All positions are cm in the loft frame."""

HALL = "CONN_D1_134"
MODEL = "Conn_MarketArcade_12"


# x, y, underside, lantern variant. Two lower pendants put light on
# the planking and knots. Their yokes are built into the same frame.
LAMPS = (
    (-750, -209, 436, "01"),
    (-750, 209, 436, "01"),
    (-155, -176, 320, "05"),
    (155, 217, 436, "05"),
    (450, -156, 319, "05"),
    (750, 209, 436, "01"),
)


def fit(plan):
    if HALL not in plan.rows:
        return
    # The six stands bear on the finished flags, including the fall
    # towards the old depot. Keep the cross aisle as well as the long one.
    stand = plan.site_items(1, "NetLoft", HALL, MODEL, bed="Street_D1", dry=True)
    stand("Seine", "Trade_NetLoft_01", (-600, -392, -.85))
    stand("Drift", "Trade_NetLoft_02", (600, 389, 1.49), 180)
    stand("Tender", "Trade_NetLoft_03", (462, -229, -.85))
    stand("Shuttles", "Trade_NetLoft_04", (-300, -246, -.07))
    stand("Reel", "Trade_NetLoft_05", (-304, 305, .71))
    stand("Creels", "Trade_NetLoft_06", (-603, 266, -.07), 180)

    # Suspension points on the underside of the transverse girders.
    hook = plan.site_items(1, "NetLoft", HALL, MODEL, dry=True)
    for i,(x,y,z,lamp) in enumerate(LAMPS, 1):
        hook("Light"+str(i), "Light_StreetLantern_"+lamp, (x,y,z), 90)
