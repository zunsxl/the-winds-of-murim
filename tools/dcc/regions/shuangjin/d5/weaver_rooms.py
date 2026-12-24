"""The two rooms on either side of the spool counter at the middle well."""

# Either side of the recessed opening, under the flat purlin between
# the short braces. Sink the straps 3.5 mm into the underside at 321 cm.
BANNERS = {
    "BLD_D5_103": (1, (290.5, -410, 321.35)),
    "BLD_D5_054": (2, (-290.5, -410, 321.35)),
}


def arrange(space_id, items, catalog):
    """Set the issued articles back on their tables after arranging the trade bays."""
    import build_shuangjin_interiors as rooms

    by_id = {obj["id"]: obj for obj in items}
    workshop = space_id == "BLD_D5_103_Sp_01"
    family = "Weaving" if workshop else "SilkShop"

    def set_out(key, x, y, yaw=0, design=None, support=None):
        existing = by_id.get(key)
        variant = existing["variant"] if existing else rooms.stem(family, design)
        if support:
            top = by_id[support]
            table = dict(top, topCm=catalog[top["variant"]]["spanCm"][2])
            layer = existing["layer"] if existing else "Functional"
            row = rooms.on_top(table, key, variant, (x, y), layer)
            row["yawDeg"] += yaw
        else:
            row = rooms.item(key, variant, (x, y, 0), yaw, "Primary")
        if existing:
            existing.update(row)
        else:
            by_id[key] = row
            items.append(row)

    if workshop:
        # Feed the loom from the return by the window. The original stool
        # faces the treadles. Leave room behind it for the weaver to turn.
        set_out("Counter", 194, -274, 180)
        set_out("TradeWares", 37, 0, support="Counter")
        set_out("Spools", -20, 0, design=3, support="Counter")
        set_out("Wheel", 312, -201, -90, 2)
        set_out("Loom", 258, -47, -90, 1)
        set_out("Seat", 140, -47, 90)
        set_out("Skeins", 146, 106, 0, 6)
        # Keep the wall lamp on the shelf, clear of the rotating swift.
        # The far bay under the landing is reserved for tending the fire.
        set_out("Shelves", 315, 166, -90)
        set_out("WorkBench", 193, 300)
        set_out("WorkNote", 47, -23, -9, support="WorkBench")
        set_out("WorkTools", 47, 14, support="WorkBench")
        set_out("Swift", -24, 0, design=4, support="WorkBench")
        set_out("Hanks", -128, 16, 90, 5)
    else:
        # Keep the sheltered entry free across the full sweep of the
        # sliding leaf. Customers face the counter from the sill.
        # Keep the rear table feet off the 2 mm joint between floorboards.
        # The tea service and the merchant's tools travel with the top.
        for obj in items:
            if obj["id"] == "MainTable" or obj["supportId"] == "MainTable":
                x, y, z = obj["offsetCm"]
                obj["offsetCm"] = [x-2, y, z]
        set_out("Draper", 183, -116, 0, 1)
        set_out("Lengths", -28, 0, design=2, support="Draper")
        set_out("Measure", 46, -1, design=3, support="Draper")
        set_out("Silks", 312, -76, -90, 4)
        set_out("Samples", -128, 38, 90, 5)
        set_out("SideStation", 319, 156, -90)
        set_out("SideTools", -34, 0, support="SideStation")
        set_out("Hoop", 26, 0, design=6, support="SideStation")
        set_out("Packing", -188, 304, 0, 7)
