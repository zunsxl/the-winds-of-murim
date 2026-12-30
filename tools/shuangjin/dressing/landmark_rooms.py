"""Hand-written furnishing for the eight landmark footprints. Positions are lot-local metres [east, south] read from the
architects' published rooms. A piece that no longer fits its wall is reported, never forced.

p(cluster, e, s, yaw)     cluster origin at (e, s). For wall clusters that is the wall line, yaw 0 on a north wall,
                          90 on an east wall, 180 on a south wall, 270 on a west wall.
"""
from __future__ import annotations

from tools.shuangjin.dressing import recipes as R
from tools.shuangjin.dressing.compose import Item, K, Room, info

SHOP = {"kind": "shop", "small": ["Jars_Shelf"], "counter": [], "floor": []}


class Set:
    """Shorthand for one room."""

    def __init__(self, r: Room, L: dict):
        self.r, self.L = r, L

    def k(self, name="set"):
        return K(name, self.r.ceiling)

    def p(self, k, e, s, yaw=0.0, slide=1.2):
        """At the drawn place, or as near along the wall as the posts allow."""
        r, n = self.r, len(self.r.fails)
        for d in (0, .12, -.12, .25, -.25, .4, -.4, .6, -.6, .9, -.9, 1.2, -1.2):
            if abs(d) > slide:
                break
            de, ds = (d, 0) if yaw % 180 == 0 else (0, d)
            if r.at(k, e + de, s + ds, yaw):
                del r.fails[n:]
                return True
        for ds in () if yaw_on_wall(r, e, s, yaw) else (.2, -.2, .4, -.4):
            de, dd = (0, ds) if yaw % 180 == 0 else (ds, 0)
            if r.at(k, e + de, s + dd, yaw):
                del r.fails[n:]
                return True
        side = {0: "N", 90: "E", 180: "S", 270: "W"}[int(yaw) % 360]    # the drawn wall is taken: nearest free length of it
        if r.wall(k, near=(e, s), sides=side) if yaw_on_wall(r, e, s, yaw) else r.free(k, near=(e, s), reach=2.5, clear=.3):
            del r.fails[n:]
            return True
        del r.fails[n + 1:]
        return False

    def one(self, prop, e, s, yaw=0.0, on=(), role=None, wall=True, gap=.03, turn=0.0):
        k = self.k(prop)
        i = (k.w(prop, gap=gap, yaw=turn, role=role) if wall else k.f(prop, 0, 0, turn, role=role))
        for q in on:
            k.on(i, *q)
        return self.p(k, e, s, yaw)

    def hung(self, prop, e, s, yaw, z=None, role=None):
        k = self.k(prop)
        k.hang(prop, 0, z or R.HANG_Z[prop], role)
        return self.p(k, e, s, yaw)

    def above(self, prop, e, s, z, yaw=0.0, cords=(-.6, .6)):
        k = self.k(prop)
        k.drop(prop, 0, 0, z, yaw, cords)
        return self.r.at(k, e, s, 0) or self.r.at(k, e + .3, s, 0) or self.r.at(k, e - .3, s, 0)

    def rest(self, prop, e, s, z, yaw=0.0, role=None, kind="built"):
        """On something the architects built: a rack, a counter, an altar. verify.py checks the contact against the shell."""
        self.r.items.append(Item(prop, e, s, self.r.floor + z, yaw, None, role, kind, 1.0, "built"))

    def put(self, prop, e, s, yaw=0.0, role=None, kind="floor", z=0.0):
        """Exactly here, although the composer's coarse grid would object: between pegs, on the open boards. verify.py still judges it."""
        self.r.items.append(Item(prop, e, s, self.r.floor + z, yaw, None, role, kind, 1.0, "put"))

    def tea(self, e, s, yaw=0.0, seats=3, kind="Stool_Drum", rug=None):
        k = R.table(self.r, "Table_Tea", kind, seats, [("Tea_Set", 0, 0, 0)])
        if rug:
            R.rugged(self.r, k, which=rug)
        return self.p(k, e, s, yaw, .4)


def yaw_on_wall(r, e, s, yaw):
    x0, y0, x1, y1 = r.rect
    return abs({0: s - y0, 90: x1 - e, 180: y1 - s, 270: e - x0}[int(yaw) % 360]) < .12


KEEPS = ("Shelf", "Chest", "Cabinet", "Rack", "Pegs", "Jar", "Basket", "Strongbox", "Crate", "TeaChest", "Sack")
WORKS = ("Table", "Bench", "Stool", "Step", "Ladder", "Dummy", "Rack", "Bucket", "Bedding", "Desk")


def jobs(r):
    """Name what already does the work the purpose asks for, so nobody adds a token crate to a robing room."""
    from tools.shuangjin.dressing import verify
    for need in verify.ROLES.get(r.purpose, ()):
        if not {it.role for it in r.items} & set(verify.SAME[need]):
            for it in r.items:
                if it.role is None and it.kind != "cord" and it.prop.startswith(WORKS if need in ("handling", "desk", "workstation", "sleep") else KEEPS):
                    it.role = need
                    break


def dress(r: Room, L: dict):
    if r.id in FN:
        FN[r.id](Set(r, L), r)
        jobs(r)
    else:
        r.fails.append("no layout written")


# -- D1-01 Black-Market Den ---------------------------------------------------------------------------------------------------------
def den_repair(q, r):
    """An honest sail loft. The sail on the bench is really being mended. The net partition is what it hides."""
    q.p(R.j_sail(r, SHOP)[1], -3.6, 4.4, 0)
    q.one("Sail_Folded", -8.9, 1.6, 270, turn=90)
    q.p(R.stack(r, "Crate", 3), -7.6, .1, 0)
    q.hung("Rope_Hank", -8.4, 6.2, 180)
    q.hung("Rope_Hank", -9.2, 5.2, 270)
    q.one("Sail_Bolt", -7.2, 6.2, 180)
    k = q.k("screen")                                              # the turn behind the nets starts here
    k.f("Screen_Net", 0, 0, 0)
    q.p(k, -7.55, 2.75, 0)
    q.above("Net_Hung", -3.2, 1.0, 2.75, 0, (-1.0, 0, 1.0))
    q.one("Table_Work", 3.2, .1, 0, [("Tools_Bench", 0, 0, 0, 0)], role="workstation")
    q.hung("Tools_Wall", 3.2, .1, 0, 2.1)
    q.p(R.shelf(r, ["Cloth_Folded_Flax", "Jars_Shelf"], "Shelf_Low"), 4.1, 6.2, 180)
    q.one("Rope_Coil_Heavy", 2.9, 4.9, 0, wall=False)
    q.one("Net_Heap", -5.4, 5.35, 0, wall=False)
    q.one("Broom", -9.2, 3.1, 270, gap=0)


def den_slip(q, r):
    """Unlit. One coil to step round, wet floor boards, nothing that catches a sleeve."""
    q.hung("Rope_Hank", -8.0, -2.2, 0)
    q.hung("Net_Floats", -8.6, -.2, 180)
    q.one("Bucket", -9.2, -1.2, 270)


def den_rope(q, r):
    q.p(R.heavy(r, ["Rope_Coil_Heavy", "Sail_Folded", "Crate", "Barrel"], ["Jars_Shelf", "Cloth_Folded_Flax"]), 7.1, .7, 0)
    q.one("Hemp_Bundle", 7.4, 6.2, 180)
    q.one("Rope_Coil_Heavy", 8.4, 3.2, 0, wall=False)
    q.one("Barrel", 9.2, 5.6, 90)
    q.p(R.stack(r, "TeaChest_Empty", 1), 5.0, 5.4, 270)            # empties with the ochre tie cut off
    q.hung("Rope_Hank", 5.9, 6.2, 180)
    q.one("Ladder", 9.2, 2.1, 90, gap=0)


def den_den(q, r):
    """Behind bars: scales, sealed goods without tags, one stool on the wrong side of the counter."""
    q.rest("Ledger_Open", 2.4, -4.86, 1.0, 180, "records")          # behind the bars, on the broker's half of the slab
    q.rest("Letters_Tied", 3.4, -4.86, 1.0, 90)
    q.one("Strongbox", 1.6, -6.2, 0)
    q.p(R.shelf(r, ["TeaPacket_Stack", "Jars_Shelf", "Parcel_Sealed", "Chest_Small"]), 3.0, -6.2, 0)
    q.one("Stool_Work", 2.4, -5.45, 0, wall=False)
    q.p(R.stack(r, "TeaChest_Full", 5), 8.0, -6.2, 0)
    q.one("Crate", 9.2, -4.9, 90, turn=0)
    k = R.table(r, "Table_Square", "Bench", 2, [("Cups_Two", .1, 0, 20), ("Lamp_Oil", -.28, .24, 0), ("Abacus", -.05, -.25, 8)])
    q.p(k, 7.6, -3.45, 90)
    q.one("Jar_Wine", -4.7, -6.2, 0)
    q.one("Jar_Wine", -4.2, -6.2, 0)
    q.one("Sack_Pile", -2.6, -6.2, 0)
    q.hung("Rope_Hank", -.9, -6.2, 0)
    q.one("Basket_Lidded", -1.0, -6.2, 0)


def den_quay(q, r):
    """The way out: capes that are always wet and a lantern nobody lights."""
    q.hung("Raingear_Hooks", -7.2, -6.2, 0)
    q.one("Bench", -7.3, -2.4, 180, [("Hat_Straw", .25, 0, 0)])
    q.one("Oars_Leaning", -6.0, -6.2, 0, gap=0)
    q.one("Barrel", -8.8, -6.2, 0)
    q.one("Rope_Coil", -8.7, -2.75, 0, wall=False)


def den_loft(q, r):
    q.p(R.j_net(r, SHOP)[1], 1.5, 2.8, 0)
    q.p(R.stack(r, "TeaChest_Full", 5), -2.2, -6.2, 0)
    q.p(R.stack(r, "Crate", 5), .6, -6.2, 0)
    q.one("Sack_Pile", -7.9, -5.6, 0, wall=False)
    q.p(R.heavy(r, ["Crate", "Barrel", "Jar_Lidded", "Sack_Full"], ["Jars_Shelf"]), -4.9, -6.2, 0)
    q.one("Sail_Folded", 5.3, -4.2, 90, turn=0)  # north of the tally office opening at -1.95
    q.one("Sail_Bolt", -5.7, -6.2, 0)  # along the rear wall, out of the turn by the door
    q.above("Sail_Hung", -.4, -1.6, 2.9, 0, (-1.0, 1.0))
    q.above("Net_Hung", -2.5, 3.6, 2.85, 0, (-1.1, 0, 1.1))
    q.one("Rope_Coil_Heavy", -4.8, 1.6, 0, wall=False)
    q.one("Planks_Stack", -2.6, 6.2, 180)
    q.one("Ladder", -9.2, 4.9, 270, gap=0)
    q.one("Pallet", 4.0, 1.4, 90, wall=False)                      # someone sleeps up here
    q.one("Broom", 5.3, 4.9, 90, gap=0)


def den_tally(q, r):
    q.p(R.j_desk(r, SHOP)[1], 7.6, -6.2, 0)
    q.p(R.shelf(r, ["Tally_Bundle", "Ledger_Stack", "Scroll_Pile"]), 9.2, -3.6, 90)
    q.hung("Tallies_Wall", 7.6, -.7, 180)
    q.one("Chest_Small", 8.6, -.7, 180)
    q.one("Lamp_Floor", 5.5, -5.4, 270, gap=.12)


# -- D2-01 Canal Warehouse --------------------------------------------------------------------------------------------------------------
def wh_queue(q, r):
    """The dry side bay: two benches, a carrier's load set down in turn."""
    q.one("Bench_Long", -11.5, 6.3, 270)
    q.one("Carry_Pole_Chests", -9.4, 6.4, 0, wall=False)
    q.hung("Raingear_Hooks", -11.5, 5.0, 270)
    q.one("Broom", -7.2, 5.1, 90, gap=0)


def wh_inspection(q, r):
    """The west end is the carriers' way from the loft stair to the bay door: 1.2 m along the north wall stays empty."""
    q.p(R.j_check_chest(r, SHOP)[1], 5.6, 5.0, 0)
    q.p(R.j_check_chest(r, SHOP)[1], -4.5, 5.0, 90, .4)
    q.p(R.stack(r, "TeaChest_Full", 5), 4.6, 2.7, 0)
    q.p(R.stack(r, "TeaChest_Full", 3), 10.9, 7.2, 180)
    q.one("Handcart", 9.6, 5.4, 90, wall=False)
    k = q.k("tally desk")
    t = k.w("Table_Long", role="desk")
    k.on(t, "Ledger_Open", -.35, 0, 0)
    k.on(t, "Tally_Bundle", .2, .05, 70)
    k.on(t, "Counter_Balance", .62, 0, 0)
    k.f("Stool_Square", -.2, -1.0, 10)
    q.p(k, -4.4, 7.2, 180)
    q.one("Weights_Stone", 2.9, 7.2, 180)
    q.one("TeaChest_Nested", 6.4, 7.2, 180)
    q.hung("Tallies_Wall", 4.6, 2.7, 0, 2.3)
    q.one("Crate", 7.9, 7.2, 180)


def wh_storage(q, r):
    """Racks by the well: chests in, jars out, one bay stripped for the count."""
    for side, y in ((180, -1.45), (0, 1.45)):
        for x0, x1, tiers in ((-8.6, -2.9, (.18, 1.35)), (2.9, 6.4, (.18, 1.7 if y > 0 else 1.35))):
            for t, z in enumerate(tiers):
                x, i = x0 + .1, 0
                while x < x1 - .3:
                    goods = ("TeaChest_Full", "TeaChest_Full", "Jar_Wine", "Crate", "Sack_Full", "Barrel", "Basket_Lidded")
                    p = goods[(i * 3 + t + (y > 0) * 2) % 7]
                    lo, hi = info(p)["min"], info(p)["max"]
                    w = hi[0] - lo[0]
                    post = [a for a in (-8.9, -6.8, -4.7, -2.6, 2.6, 4.65, 6.7) if x - .1 < a < x + w + .1]
                    if post:
                        x = post[0] + .12
                        i += 1
                        continue
                    if r.rng.random() < .84 and x + w < x1 + .1:
                        q.rest(p, x + w / 2 - (lo[0] + hi[0]) / 2, y, z, side + r.rng.uniform(-3, 3), "cargo")
                    x += w + .1
                    i += 1
    q.p(R.stack(r, "TeaChest_Full", 5), 11.6, 1.2, 90)
    q.p(R.stack(r, "Crate", 3), 11.6, -1.3, 90)
    q.one("Sack_Pile", 9.0, .0, 90, wall=False)
    q.one("Step_Stool", -5.4, 0, 0, wall=False, role="handling")
    q.one("Ladder", 7.6, 2.3, 180, gap=0, role="handling")


def wh_dispatch(q, r):
    q.p(R.j_break_bulk(r, SHOP)[1], -6.2, -4.9, 0)
    q.p(R.stack(r, "TeaChest_Empty", 1), -10.9, -7.2, 0)
    q.p(R.stack(r, "TeaChest_Empty", 1), -10.2, -7.2, 0)
    q.one("TeaChest_Nested", -8.0, -7.2, 0)
    q.one("Table_Work", -4.6, -2.7, 180, [("Tally_Bundle", -.5, 0, 0, 0), ("Tools_Bench", .2, 0, 0, 0)], role="workstation")
    q.p(R.stack(r, "Crate", 5), -4.4, -7.2, 0)
    q.one("Barrel", -11.6, -4.3, 270)
    q.one("Barrel", -11.6, -3.6, 270)
    q.one("Handcart_Loaded", -9.6, -4.4, 270, wall=False)
    q.one("Rope_Coil_Heavy", -2.9, -6.6, 0, wall=False)
    q.hung("Rope_Hank", 3.0, -2.7, 180)
    q.one("Broom", 2.3, -7.2, 0, gap=0)


def wh_clerk(q, r):
    """The clerk stands: every load from the loft passes behind their back."""
    q.one("Scroll_Jar", -11.6, 3.7, 270)
    q.rest("Ledger_Open", -9.4, 4.4, 1.105, 0, "records")
    q.rest("Writing_Set", -8.9, 4.4, 1.105, 4, "desk")


def wh_loft_s(q, r):
    q.p(R.stack(r, "TeaChest_Full", 5), -9.8, 7.2, 180)
    q.p(R.stack(r, "TeaChest_Full", 5), -8.9, 3.1, 0)
    q.p(R.stack(r, "Crate", 5), 4.4, 3.1, 0)
    q.p(R.heavy(r, ["Jar_Wine", "Crate", "Jar_Lidded"], ["TeaPacket_Stack", "Jars_Shelf"]), 9.9, 3.1, 0)
    q.one("Sack_Pile", 5.0, 7.2, 180)
    q.one("Basket_Tall", 11.6, 5.4, 90)
    q.one("Basket_Tall", 11.6, 4.7, 90)
    q.one("Paper_Reams", -3.6, 7.2, 180)
    q.one("Ladder", -11.6, 4.6, 270, gap=0)


def wh_loft_e(q, r):
    q.p(R.stack(r, "TeaChest_Full", 5), 6.6, -7.2, 0)
    q.p(R.stack(r, "TeaChest_Full", 5), 11.6, -4.6, 90)
    q.p(R.heavy(r, ["Crate_Porcelain", "Crate", "Jar_Pickle"], ["Porcelain_Mixed", "Bowls_Stack"]), 9.0, 3.0, 180)
    q.p(R.j_unpack_low(r, SHOP)[1], 7.8, -2.4, 0)
    q.one("Bolts_Stack", 4.0, -7.2, 0)
    q.one("Basket_Stack", 11.6, 2.5, 90)


def wh_samples(q, r):
    """Tea by the pinch: caddies in a row and a tasting set, all on the strip the stairhead leaves free."""
    q.one("Table_Side", -7.6, -7.2, 0, [("Tea_Set", 0, 0, 0)], role="desk")
    q.p(R.shelf(r, ["TeaCaddy_Row", "TeaPacket_Stack", "Jars_Shelf"], "Shelf_Low", role="records"), -10.8, -7.2, 0)
    q.one("Chest_Small", -7.2, -6.5, 90)
    q.one("Scroll_Jar", -11.3, -6.9, 0, wall=False)


# -- D3-01 Customs House ------------------------------------------------------------------------------------------------------------------
def cu_porch(q, r):
    q.one("Notice_Board", -4.1, 5.1, 0)
    q.one("Bench", 3.6, 5.1, 0, [("Letters_Tied", -.2, 0, 10)])


def cu_weighing(q, r):
    """The great scale owns the middle. Everything else waits against the walls in the order it will be called."""
    q.p(R.stack(r, "TeaChest_Full", 5), -3.4, -7.1, 0)
    q.p(R.stack(r, "TeaChest_Full", 3), 2.3, -7.1, 0)
    q.one("Pallet_Freight", 4.6, -5.4, 90, [("TeaChest_Full", -.35, 0, 0), ("Crate", .3, .05, 90)], wall=False)
    q.p(R.j_petition(r, SHOP)[1], 4.5, -.6, 90)
    q.one("Bench_Long", 5.7, -2.6, 90)
    q.rest("Seal_Set", -5.72, -.55, 1.08, 90, "ritual")
    q.rest("Tally_Bundle", -5.72, 2.4, 1.08, 40)
    q.one("Bench", 3.4, 4.7, 180)
    q.one("Bench", -3.6, 4.7, 180, [("Hat_Straw", .2, 0, 0)])
    q.one("Lamp_Floor", 4.0, .9, 0, wall=False)                    # a step into the hall, or its light ends in a hard ring on the east wall


def cu_ledgers(q, r):
    q.p(R.j_copy(r, SHOP)[1], -9.3, 4.3, 0, .4)                   # clear of the place where carriers set down, south of the teller
    q.p(R.j_teller(r, SHOP)[1], -8.1, r.rect[1] + 2.1, 90)          # clear of the opening to the weighing hall
    for s in (3.6, 5.0):
        k = q.k("records")
        k.w("Shelf_Books", role="records")
        q.p(k, -13.6, s, 270)
    q.p(R.shelf(r, ["Ledger_Stack", "Tally_Bundle", "Scroll_Pile"]), -12.6, r.rect[1], 0)
    q.one("Desk", -11.9, 6.95, 180, [("Ledger_Open", 0, 0, 0), ("Writing_Set", .4, 0, 0), ("Lamp_Oil", -.5, .1, 0)], role="desk")
    q.one("Stool_Square", -11.9, 5.75, 0, wall=False)
    q.one("Strongbox", -13.6, r.rect[1] + .78, 270)
    # Over the strong-room lintel, clear of both open leaves and the people walking between them.
    q.hung("Tallies_Wall", -11.35, r.rect[1], 0, 3.4)
    q.one("Lamp_Floor", -6.2, 5.3, 90, gap=.12)


def cu_strong(q, r):
    """A closet since the stair passage was cut behind it: one box, one chest, samples on a wall shelf clear of the leaves."""
    q.one("Strongbox", -13.6, r.rect[1] + .42, 270, role="cargo")
    q.one("Chest_Small", -12.2, r.rect[1], 0)
    q.p(R.wall_piece(r, "Shelf_Wall", ("TeaPacket_Stack", "Bottles_Shelf")), -10.8, r.rect[1], 0)


def cu_passage(q, r):
    """The way behind the strong room to the archive stair. Nothing on its floor. One lamp on a bracket, on the passage side of the
    strong room wall, shows the turn."""
    q.hung("Lantern_Bracket", -11.9, r.rect[3], 180, 2.42 - info("Lantern_Bracket")["min"][2])      # a carried load passes under it


def cu_waiting(q, r):
    """Porters doze here. A meal left on the table, hats, a load by the door."""
    q.p(R.j_meal(r, SHOP)[1], 9.6, 1.4, 0)
    q.p(R.j_meal_round(r, SHOP)[1], 10.0, 4.4, 0)
    q.one("Bench_Long", 6.2, .2, 270, [("Hat_Straw", .5, 0, 0), ("Cloth_Folded_Flax", -.4, 0, 0)])
    q.one("Carry_Pole", 11.3, 5.9, 0, wall=False)
    q.p(R.kitchen_corner(r), 9.0, -3.3, 0)
    q.hung("Raingear_Hooks", 6.2, 5.2, 270)
    q.one("Jar_Water", 13.1, 6.2, 90)
    q.hung("Hanging_Map", 7.6, -3.3, 0)


def cu_porters(q, r):
    q.p(R.stack(r, "TeaChest_Full", 5), 7.4, -3.5, 180)
    q.one("Handcart", 9.2, -5.6, 90, wall=False)
    q.one("Pallet_Freight", 6.95, -5.6, 90, wall=False)
    q.one("Rope_Coil", 13.0, -5.4, 0, wall=False)
    q.one("Poles_Bamboo", 13.6, -4.3, 90, gap=0)
    q.hung("Rope_Hank", 9.6, -3.5, 180)
    q.one("Weights_Stone", 10.2, -7.1, 0)


def cu_archive(q, r):
    for s in (4.8, 3.3, .6, 6.2):
        k = q.k("records")
        k.w("Shelf_Books", role="records")
        q.p(k, -13.6, s, 270)
    q.p(R.j_read(r, SHOP)[1], -9.4, 3.6, 0)
    q.p(R.j_copy(r, SHOP)[1], -10.2, .2, 0)
    q.one("Desk", -8.4, 6.95, 180, [("Scroll_Open", 0, 0, 0), ("Writing_Set", .45, 0, 0)], role="desk")
    q.one("Scroll_Jar", -6.9, 6.6, 0, wall=False)
    q.one("Chair_Yoke", -8.4, 5.8, 180, wall=False)
    q.one("Step_Stool", -12.6, 2.0, 0, wall=False)
    q.one("Lamp_Floor", -11.6, 6.6, 0, wall=False)


def cu_bridge(q, r):
    pass


def cu_assessor(q, r):
    q.p(R.j_petition(r, SHOP)[1], 9.9, 3.0, 0)
    q.p(R.j_deal(r, SHOP)[1], 11.2, -1.1, 0)
    k = q.k("records")
    k.w("Shelf_Books", role="records")
    q.p(k, 13.6, 4.4, 90)
    q.p(R.shelf(r, ["Seal_Set", "Scroll_Pile", "Ledger_Stack"]), 13.6, .1, 90)
    q.one("Screen_Standing", 7.0, 5.8, 0, wall=False)
    q.one("Scroll_Jar", 13.2, 6.5, 0, wall=False)
    q.one("Lamp_Floor", 6.2, -.4, 270, gap=.12)


def cu_tide(q, r):
    """Tide and berth desk: the chart, the lead lines, the table everyone argues over."""
    q.p(R.j_survey(r, SHOP)[1], 10.8, -4.2, 0)
    q.p(R.j_desk(r, SHOP)[1], 11.6, -7.1, 0)
    q.hung("Hanging_Map", 11.2, -1.3, 180)
    q.p(R.shelf(r, ["Scroll_Pile", "Tally_Bundle", "Ledger_Stack"]), 13.6, -2.6, 90)
    q.hung("Rope_Hank", 13.6, -5.4, 90)
    q.one("Bench", 6.2, -3.2, 270, [("Hat_Straw", .2, 0, 0)])
    q.one("Lamp_Floor", 13.0, -6.6, 0, wall=False)


# -- D3-02 Port Guildhall ------------------------------------------------------------------------------------------------------------------------
def gu_empty(q, r):
    """Controlled threshold: nothing to hide behind."""


def gu_lodge(q, r):
    q.p(R.j_guard(r, SHOP)[1], -3.9, 6.2, 90)
    q.one("Rack_Staffs", -4.6, 4.4, 0, gap=0)
    q.hung("Raingear_Hooks", -5.6, 7.6, 270)
    q.one("Bench", -3.7, 8.5, 180)


def gu_clerk(q, r):
    q.p(R.j_desk(r, SHOP)[1], 3.8, 8.5, 180) or q.one("Desk", 3.8, 8.45, 180, [("Ledger_Open", 0, 0, 0), ("Abacus", .45, 0, 0)], role="desk")
    q.p(R.shelf(r, ["Letters_Tied", "Ledger_Stack"], "Shelf_Low"), 3.0, 4.4, 0)
    q.one("Scroll_Jar", 5.2, 4.8, 0, wall=False)


def gu_court(q, r):
    """Open sky: two pots and a wet flagstone."""
    q.one("Flowerpot", -4.2, .5, 0, wall=False)
    q.one("Flowerpot", 4.2, .5, 0, wall=False)
    q.one("Jar_Water", 4.2, 2.6, 0, wall=False)


def gu_exchange(q, r):
    """Prices are called here. Long tables face each other across a runner, a teller sits at the end."""
    q.p(R.j_copy(r, SHOP)[1], -2.6, -5.0, 0)
    q.p(R.j_teller(r, SHOP)[1], 2.6, -6.6, 0)
    q.p(R.j_deal(r, SHOP)[1], -3.6, -8.7, 0)
    q.one("Chair_Elder", 5.9, -5.4, 90)
    q.one("Table_Side", 5.9, -6.2, 90, [("Vase_Bottle", 0, 0, 0)])
    q.one("Chair_Elder", 5.9, -7.0, 90)
    q.one("Screen_Standing", -5.1, -7.6, 270, wall=False)
    q.hung("Tallies_Wall", 3.6, -8.7, 0)
    q.one("Lamp_Floor", -5.9, -2.3, 270, gap=.12)
    q.one("Lamp_Floor", 4.6, -7.4, 0, wall=False)


def gu_seals(q, r):
    q.p(R.j_seal(r, SHOP)[1], 8.1, -8.7, 0)
    q.one("Strongbox", 6.1, -5.2, 270)
    q.p(R.shelf(r, ["Seal_Set", "Scroll_Pile"], "Shelf_Low"), 10.1, -5.4, 90)
    q.one("Stool_Square", 8.4, -5.6, 0, wall=False)


def gu_records(q, r):
    for e in (-10.6, -9.2, -6.9):
        k = q.k("records")
        k.w("Shelf_Books", role="records")
        q.p(k, e, -8.7, 0)
    for s in (-5.4, -6.8):
        k = q.k("records")
        k.w("Shelf_Books", role="records")
        q.p(k, -14.7, s, 270)
    q.p(R.j_read(r, SHOP)[1], -10.4, -4.8, 0)
    q.p(R.j_copy(r, SHOP)[1], -9.6, -2.6, 0)
    q.one("Step_Stool", -8.0, -6.6, 0, wall=False)
    q.one("Rack_Pigeon", -6.1, -7.2, 90)
    q.one("Lamp_Floor", -6.1, -2.2, 90, gap=.12)


def gu_agents(q, r):
    q.p(R.j_survey(r, SHOP)[1], -10.6, .9, 0)
    q.p(R.j_desk(r, SHOP)[1], -10.8, 3.3, 180)
    q.hung("Hanging_Map", -9.2, -1.2, 0)
    q.p(R.j_deal(r, SHOP)[1], -7.6, -1.2, 0)
    q.one("Strongbox", -14.7, 2.6, 270)
    q.p(R.shelf(r, ["Ledger_Stack", "Scroll_Pile"]), -13.4, 3.3, 180)


def gu_guests(q, r):
    q.tea(-8.6, 6.4, rug="Rug_Indigo")
    q.tea(-12.2, 6.5, 90, rug="Rug_Flax")
    q.p(R.j_deal(r, SHOP)[1], -11.0, 3.5, 0)
    q.one("Cabinet_Low", -13.4, 3.5, 0, [("Porcelain_Mixed", 0, 0, 0)])
    q.one("Screen_Folding", -13.4, 8.4, 180, gap=.12)
    q.one("Stove_Clay", -8.6, 8.6, 180)
    q.one("Lamp_Floor", -5.9, 7.7, 90, gap=.12)


def gu_pilots(q, r):
    """Tide tables. The chart is held down with sounding leads."""
    q.p(R.j_survey(r, SHOP)[1], 10.6, 1.0, 0)
    q.hung("Hanging_Map", 8.6, -1.2, 0)
    q.hung("Hanging_Map", 10.4, -1.2, 0)
    q.one("Paper_Rolls", 14.2, -.6, 0, wall=False)
    q.p(R.j_write(r, SHOP)[1], 13.2, 3.3, 180) or q.one("Bench_Long", 12.2, 3.3, 180)
    q.one("Rope_Coil", 9.0, 2.6, 0, wall=False)
    q.one("Bench", 10.2, 3.3, 180, [("Hat_Straw", 0, 0, 0)])
    q.one("Chest_Small", 14.7, 3.0, 90)


def gu_stewards(q, r):
    q.one("Stove_Range", 12.2, 3.5, 0, role="workstation")
    q.hung("Wok_Hung", 10.2, 3.5, 0)
    q.p(R._chop(r), 10.3, 8.6, 180)
    q.p(R.shelf(r, ["Bowls_Stack", "Plates_Stack", "Jars_Shelf"]), 14.7, 7.9, 90)
    q.one("Jar_Water", 13.6, 3.5, 0)
    q.one("Firewood", 14.7, 4.6, 90)
    q.p(R.j_meal_round(r, SHOP)[1], 10.6, 6.0, 0)
    q.one("Jar_Wine", 5.9, 8.2, 270)
    q.one("Basket_Greens", 13.4, 8.6, 180)
    q.one("Sack_Standing", 7.0, 8.6, 180)


def gu_council(q, r):
    """Upper council room: one long table made of three, elders' chairs, amended orders still drying."""
    for i, e in enumerate((-1.1, .7, 2.5)):                        # the dais stands off the wall, a carrier passes behind it
        k = q.k("council table")
        t = k.f("Table_Long", 0, 0, 0, role="service")
        if i == 0:
            k.on(t, "Scroll_Open", 0, 0, 0)
        elif i == 1:
            k.on(t, "Seal_Set", -.3, .02, 0)
            k.on(t, "Tea_Set", .35, 0, 0)
        else:
            k.on(t, "Letters_Tied", -.2, 0, 10)
            k.on(t, "Lamp_Oil", .45, .05, 0)
        for sd in (-1, 1):
            k.f("Chair_Yoke", r.rng.uniform(-.1, .1), sd * .72 + (0.16 if (i, sd) == (2, 1) else 0), 0 if sd > 0 else 180)
        q.p(k, e, -5.0, 0, .3)
    q.rest("Chair_Elder", -3.85, -5.0, .235, 270, kind="built")
    q.one("Cabinet_Low", -1.5, -8.7, 0, [("Vase_Tall", -.2, 0, 0), ("Scroll_Pile", .2, 0, 0)]) or q.one("Bench_Long", -1.5, -8.7, 0)
    q.one("Lamp_Floor", 5.4, -7.9, 0, wall=False)
    q.one("Bench_Long", 2.6, -1.5, 180)
    q.one("Bench_Long", -.9, -1.5, 180, [("Coat_On_Seat", .5, 0, 0)])
    q.one("Lamp_Floor", 4.0, -2.8, 0, wall=False)


def gu_cloaks(q, r):
    q.hung("Pegs_Robes", 9.0, -3.2, 180) or q.hung("Pegs_Robes", 10.1, -5.4, 90)
    q.hung("Pegs_Robes", 10.1, -7.2, 90)
    q.one("Bench", 8.1, -8.7, 0)
    q.one("Chest_Clothes", 10.1, -4.2, 90)


def gu_master(q, r):
    q.p(R.j_petition(r, SHOP)[1], -10.6, -5.4, 0)
    q.p(R.j_deal(r, SHOP)[1], -10.4, -1.5, 180)
    for e in (-10.4, -6.8):
        k = q.k("records")
        k.w("Shelf_Books", role="records")
        q.p(k, e, -8.7, 0)
    q.one("Screen_Folding", -13.4, -2.4, 0, wall=False)
    q.one("Bed_Plank", -14.7, -2.9, 270)
    q.one("Cabinet_Tall", -6.1, -2.8, 90)
    q.one("Lamp_Floor", -12.6, -5.4, 0, wall=False)
    q.one("Table_Side", -14.7, -5.2, 270, [("Flowers_Vase", 0, 0, 0)])


# -- D4-01 Grand Teahouse ---------------------------------------------------------------------------------------------------------------------------
def te_entry(q, r):
    q.rest("Abacus", 3.2, 10.3, .98, 90, "service")
    q.rest("Counter_Balance", 3.2, 9.45, .98, 90)
    q.rest("TeaPacket_Stack", 3.2, 8.5, .98, 94)
    q.one("Stool_Square", 4.6, 9.7, 0, wall=False)
    q.p(R.stack(r, "TeaChest_Full", 3), 5.4, 6.5, 0) or q.one("TeaChest_Open", 4.6, 7.2, 0, wall=False)


def te_quiet(q, r):
    q.tea(-9.9, 9.9, rug="Rug_Flax")
    q.tea(-6.3, 9.7, rug="Rug_Indigo", seats=2)
    q.p(R.j_deal(r, SHOP)[1], -9.4, 6.5, 0)
    q.one("Screen_Folding", -11.7, 7.2, 270, gap=.12, turn=0)
    q.one("Table_Side", -3.5, 11.2, 90, [("Flowers_Vase", 0, 0, 0)])
    q.one("Stove_Clay", -3.5, 7.7, 90)


def te_pit(q, r):
    """Round the stage: benches in front, tables behind, one bench tipped back where the crowd stood up."""
    for e, s, rug in ((-3.5, 2.1, None), (3.5, 2.1, None), (-3.3, 4.0, None), (3.3, 4.0, None)):
        k = R.table(r, "Table_Tea", "Stool_Drum" if s < 3 else "Stool_Square", 3, [("Tea_Set", 0, 0, 0)] if e < 0 else [("Cups_Two", 0, 0, 30), ("Plates_Stack", -.05, .2, 0)])
        q.p(k, e, s, 0, .4)
    for e in (-2.4, 2.4):
        q.one("Bench_Long", e, .35, 0, wall=False)


def te_booth(q, r):
    e0, s0, e1, s1 = r.rect
    m = (s0 + s1) / 2
    k = R.table(r, "Table_Square", "Bench", 2, [("Tea_Set", 0, .05, 0)] if r.id[-1] != "3" else [("Bowls_Served", .1, -.2, 0), ("Cups_Two", -.1, .25, 0)])
    q.p(k, e0 + .95, m, 0, .4)
    n = {"1": ("Flowers_Vase", "Hanging_Painting"), "2": ("Vase_Bottle", "Hanging_Painting"), "3": ("Lamp_Oil", "Shelf_Wall")}[r.id[-1]]
    q.one("Table_Side", e0 + .7, s0, 0, [(n[0], 0, 0, 0)])
    q.hung(n[1], e0 + 2.2, s1, 180) if n[1] != "Shelf_Wall" else q.p(R.wall_piece(r, "Shelf_Wall", ("Porcelain_Mixed",)), e0 + 2.2, s1, 180)
    if r.data["storey"] == 1:
        q.one("Stool_Drum", e0 + .6, s1 - .5, 0, wall=False)


def te_wings(q, r):
    """Performers dress here: costumes on the rail, a mirror table, a trunk open."""
    q.one("Rack_Clothes", 2.6, -4.1, 180, gap=.15)
    q.one("Chest_Open", .9, -6.3, 0)
    q.one("Table_Low", 2.3, -6.3, 0, [("Candle", -.3, 0, 0), ("Brush_Bundles", .1, 0, 0)])
    q.one("Cushion", 2.3, -5.55, 0, wall=False)
    q.hung("Fans_Wall", 1.0, -4.1, 180) or q.hung("Pegs_One", 3.8, -6.3, 0)
    q.one("Parasols_Closed", -4.4, -6.3, 0)


def te_store(q, r):
    q.p(R.stack(r, "TeaChest_Full", 5), 9.6, -.9, 0)
    q.p(R.stack(r, "TeaChest_Empty", 2), 11.7, 1.3, 90)
    q.p(R.heavy(r, ["TeaChest_Full", "Jar_Lidded", "Basket_Lidded"], ["TeaCaddy_Row", "TeaPacket_Stack"]), 9.8, 3.9, 180)
    q.one("TeaChest_Open", 9.7, 1.5, 0, wall=False)
    q.one("Step_Stool", 8.0, -.2, 0, wall=False)


def te_accounts(q, r):
    q.p(R.j_desk(r, SHOP)[1], 9.7, -6.2, 0)
    k = q.k("records")
    k.w("Shelf_Books", role="records")
    q.p(k, 9.6, -1.1, 180)
    q.one("Strongbox", 11.7, -1.9, 90)
    q.hung("Hanging_Painting", 11.7, -2.7, 90)
    q.one("Lamp_Floor", 7.5, -5.6, 270, gap=.12)
    q.one("Bench", 7.5, -2.2, 270)


def te_kitchen(q, r):
    """Kitchen for a hundred cups an hour: water, fuel, steam, cold work and washing up, left to right."""
    q.one("Jar_Water", -5.5, -11.7, 0, role="materials")
    q.one("Firewood", .5, -11.7, 0)
    q.hung("Wok_Hung", .6, -11.7, 0)
    q.p(R.j_cake(r, SHOP)[1], 3.2, -11.7, 0)
    k = R._chop(r, False)
    q.p(k, -1.2, -8.1, 0)
    q.one("Table_Long", 2.0, -8.0, 0, [("Dumpling_Tray", -.45, 0, 0), ("Bowls_Stack", .3, .05, 0)], wall=False, role="workstation")
    q.p(R.shelf(r, ["Bowls_Stack", "Plates_Stack", "Porcelain_Mixed"]), .6, -6.5, 180)
    q.p(R.shelf(r, ["Jars_Shelf", "TeaCaddy_Row"]), 3.2, -6.5, 180)
    q.one("Tub", -8.2, -9.1, 0, wall=False)
    q.one("Table_Side", -9.0, -11.7, 0, [("Steamer_Stack", 0, 0, 0)])
    q.one("Tub", -9.1, -9.1, 0, wall=False)
    q.p(R.shelf(r, ["Bowls_Stack", "Plates_Stack"], "Shelf_Low"), -11.7, -9.0, 270)
    q.one("Sack_Pile", -10.4, -6.5, 180)
    q.one("Jar_Wine", 11.7, -7.2, 90)
    q.one("Jar_Wine", 11.7, -7.8, 90)
    q.one("Jar_Pickle", 11.7, -8.5, 90)
    q.one("Basket_Greens", 11.7, -10.9, 90)
    q.one("Pot_Soup", -.6, -6.5, 180)
    q.one("Bucket", -5.2, -8.6, 0, wall=False)


def te_salon(q, r):
    for e, y, rug in ((-1.4, 90, "Rug_Indigo"), (1.6, 0, None), (4.6, 90, "Rug_Flax")):
        q.tea(e, 9.3, y, 4, "Stool_Drum", rug)
    q.one("Cabinet_Low", 7.3, 10.2, 90, [("Porcelain_Mixed", 0, 0, 0)])
    q.one("Stove_Clay", 6.9, 7.4, 0, wall=False)
    q.one("Chair_Yoke", -2.6, 11.2, 180, wall=False)
    q.one("Lamp_Floor", 6.4, 10.9, 0, wall=False)


def te_private(q, r):
    q.p(R.rugged(r, R.table(r, "Table_Square", "Chair_Yoke", 4, [("Tea_Set", 0, 0, 0), ("Seal_Set", .05, .28, 0)]), which="Rug_Indigo"), -8.2, 9.2, 0, .4)
    q.one("Screen_Standing", -5.4, 7.3, 0, wall=False)
    q.p(R.j_deal(r, SHOP)[1], -10.2, 6.5, 0)
    q.one("Table_Side", -3.5, 11.1, 90, [("Vase_Bottle", 0, 0, 0)])


def te_gallery(q, r):
    """A walkway round the void, kept clear end to end."""


def te_inn(q, r):
    """Quiet edge: each room a different guest."""
    e0, s0, e1, s1 = r.rect
    n = int(r.id[-1])
    guest = [("Satchel", "Raingear_Hooks"), ("Staffs_Leaning", "Pegs_One"), ("Basket_Lidded", "Hanging_Painting"), ("Scroll_Jar", "Hanging_Map"), ("Bedding_Roll", "Pegs_One")][n - 1]
    q.p(R.single(r, "Bed_Canopy" if n in (1, 4) else "Bed_Plank" if n % 2 else "Bed_Made", role="sleep"), (e0 + e1) / 2 + .4, s1, 180) or q.r.wall(R.single(r, "Bed_Plank", role="sleep"))
    r.wall(R.single(r, "Chest_Small", role="belongings"), near=(e0 + .8, s1 - .5))
    k = q.k("writing table")
    t = k.w("Table_Side")
    k.on(t, ("Lamp_Oil", "Writing_Set", "Vase_Bottle", "Lamp_Oil", "Tea_Set")[n - 1] if n != 2 else "Lamp_Oil", 0, 0, 0)
    k.w("Stool_Drum", -.5, gap=.1)
    r.wall(k, near=r.light())
    r.wall(R.single(r, "Washstand"), near=(e1, s0))
    r.wall(R.wall_piece(r, guest[1]), near=(e0, s0))
    r.wall(R.single(r, guest[0], gap=0 if "Staffs" in guest[0] else .03), near=r.door())


def te_view(q, r):
    """From here you see the market roof and the arch. Seats face the glassless side."""
    for e, s in ((-6.6, 6.6), (-6.6, 2.6), (-6.6, -1.0), (-2.4, 6.6)):
        q.tea(e, s, 90, 3, "Stool_Drum", "Rug_Flax" if s == 2.6 else None)
    q.one("Bench_Long", .9, 7.4, 90, wall=False)
    q.p(R.j_deal(r, SHOP)[1], -1.0, -3.9, 0)
    q.one("Screen_Folding", -2.2, 1.0, 90, wall=False)
    q.one("Cabinet_Low", 3.1, 4.6, 90, [("Porcelain_Mixed", 0, 0, 0)])
    q.one("Stove_Clay", 2.4, 3.2, 0, wall=False)
    q.one("Lamp_Floor", 2.5, 8.2, 0, wall=False)


def te_linen(q, r):
    q.p(R.shelf(r, ["Cloth_Folded_Flax", "Cloth_Folded"]), -8.0, -6.2, 0)
    q.p(R.shelf(r, ["Cloth_Folded_Flax"], "Shelf_Low"), -5.6, -6.2, 0)
    q.one("Bedding_Roll", -4.2, -5.7, 90, wall=False)
    q.one("Basket_Round", -8.4, -4.6, 0, wall=False)


def te_landing(q, r):
    """Stair head: clear."""


# -- D4-02 Martial Hall ----------------------------------------------------------------------------------------------------------------------------------
def ha_veranda(q, r):
    """Gear dry under the eave: staffs between the pegs of one rail, robes on the other, a coat on the seat of someone who has
    just stepped away. The middle eight metres stay clear."""
    q.put("Staffs_On_Rail", -5.1, -6.01, 90, "focus")
    for i, s in enumerate((4.65, 5.67, 6.69)):
        q.put("Robe_On_Peg" if i != 1 else "Robe_On_Peg_Dark", -5.1, s, 90, "belongings", "wall", 1.64)
    k = q.k("bench with a coat")
    b = k.w("Bench")
    k.on(b, "Coat_On_Seat", .2, 0, 0)
    q.p(k, -5.1, 5.3, 90, .6)
    q.one("Rack_Staffs", -5.1, -9.2, 90, gap=0)
    q.one("Bench_Long", -5.1, 9.0, 90, [("Cloth_Folded_Flax", -.4, 0, 6), ("Hat_Straw", .45, 0, 0)])
    q.one("Water_Set", -5.1, 10.7, 90)
    q.put("Staffs_Leaning", -5.1, 7.75, 90)
    q.one("Drum_Stand", -5.75, -10.85, 90, wall=False)
    q.put("Sandals_Muddy", -5.35, 4.42, 90)
    q.one("Broom", -5.1, -4.45, 90, gap=0)


def ha_training(q, r):
    """The room as the class left it a minute ago: mats down at the far end, a staff on the boards, tea still in one cup.
    The way from the door and the middle of the floor stay open."""
    q.one("Rack_Spears", .9, -7.9, 0, gap=0, role="focus")
    q.hung("Board_Strike", 4.4, -7.9, 0, 1.95)
    q.one("Drum_Stand", 6.1, -7.1, 0, wall=False)
    q.one("Rack_Staffs", 6.76, -4.7, 90, gap=0)
    q.one("Mats_Rolled", 6.76, -3.0, 90, turn=90)
    q.put("Mat_Practice", 2.7, -5.2, 2)
    q.put("Mat_Practice", .55, -5.1, -1)
    q.put("Staff_On_Floor", 2.5, -3.7, 14)
    q.put("Staff_On_Floor", .2, -3.6, 172)
    k = q.k("bench with a coat")
    b = k.w("Bench")
    k.on(b, "Coat_On_Seat", -.1, 0, 0)
    q.p(k, 6.76, 3.4, 90)
    q.one("Water_Set", 6.76, 4.9, 90)
    q.one("Rack_Staffs", 1.8, 7.9, 180, gap=0)
    q.one("Bench_Long", 4.6, 7.9, 180, [("Cloth_Folded_Flax", -.5, 0, 0), ("Cups_Two", .3, 0, 0)])
    q.one("Post_Training", 3.0, 6.9, 0, wall=False)
    q.put("Mat_Practice", 1.2, 5.5, 91)
    q.put("Staffs_On_Rail", -4.9, -6.01, 270)                       # inner rails, either side of the doorway
    for i, s in enumerate((4.65, 5.67, 6.69)):
        q.put("Robe_On_Peg" if i else "Robe_On_Peg_Dark", -4.9, s, 270, "belongings", "wall", 1.64)
    for s in (-4.3, 4.3):                                          # a lamp either side of the doors, or the way out, the robes and the staffs are black at night
        q.put("Lantern_Bracket", -4.9, s, 270, None, "wall", 2.1 - info("Lantern_Bracket")["min"][2])
    q.one("Bench", -4.9, -3.1, 270, [("Cloth_Folded", .2, 0, 0)])
    q.one("Bench", -4.9, 3.1, 270)
    q.one("Broom", -4.9, 7.6, 270, gap=0)
    q.rest("Cushion", 5.95, 0, .215, 0, "ritual")
    q.rest("Sword_Stand", 6.25, -1.45, .215, 90)
    q.rest("Incense_Burner", 5.95, 1.6, .215, 90)
    q.rest("Scroll_Pile", 5.75, .75, .215, 70)


def ha_staffs(q, r):
    q.one("Rack_Staffs", 1.2, -11.76, 0, gap=0, role="cargo")
    q.one("Rack_Staffs", -3.6, -11.76, 0, gap=0)
    q.one("Rack_Spears", 1.0, -8.1, 180, gap=0)
    q.p(R.j_grind(r, SHOP)[1], -1.0, -10.2, 0)
    q.one("Table_Work", -4.9, -8.9, 270, [("Fittings_Tray", -.2, 0, 0, 0)], role="workstation")
    q.one("Chest_Clothes", -4.9, -11.0, 270)


def ha_staffs_back(q, r):
    q.p(R.shelf(r, ["Cloth_Folded_Flax", "Jars_Shelf", "Boxes_Shelf"]), 5.0, -11.76, 0)
    q.one("Dummy_Wooden", 5.9, -9.4, 0, wall=False)
    q.one("Post_Training", 4.4, -10.3, 0, wall=False)
    q.one("Poles_Bamboo", 6.76, -10.9, 90, gap=0)
    q.one("Crate", 4.0, -8.1, 180)


def ha_robes(q, r):
    q.hung("Pegs_Practice", 1.3, 11.76, 180)
    q.hung("Pegs_Practice", 1.0, 8.1, 0)
    q.one("Bench_Long", 1.2, 10.0, 0, [("Cloth_Folded", .5, 0, 5), ("Cloth_Folded_Flax", -.3, 0, -4)], wall=False)
    q.one("Chest_Clothes", -3.6, 11.76, 180)
    q.one("Washstand", -4.9, 8.8, 270)
    q.one("Rack_Clothes", -3.4, 10.4, 0, wall=False)


def ha_robes_back(q, r):
    """The teacher's own corner: a bed roll, a lamp, letters."""
    q.one("Bed_Plank", 6.76, 10.5, 90)
    q.one("Table_Low", 4.6, 10.6, 90, [("Lamp_Oil", -.25, .1, 0), ("Letters_Tied", .1, 0, 0)], wall=False)
    q.one("Cushion", 3.9, 10.6, 0, wall=False)
    q.one("Cabinet_Tall", 4.8, 8.1, 0)
    q.hung("Hanging_Painting", 4.8, 11.76, 180)
    q.one("Basket_Lidded", 6.76, 8.6, 90)


# -- D6 Headland -------------------------------------------------------------------------------------------------------------------------------------------
def sh_porch(q, r):
    """Low shelter: staffs and hats of whoever is inside, a basket for the offerings. The keeper's duty is at the east end, out of
    the sea wind beside the oil store: the wick case, two lamps burnt out and cleaned for tonight, new wicks on the wall. A pale
    board is pegged over the rotten foot of the end wall and its chips are not swept yet."""
    q.one("Staffs_Leaning", -4.4, 1.9, 0, gap=0)
    q.one("Basket_Lidded", -6.9, 1.9, 0)
    q.one("Sandals_Muddy", 2.9, 1.9, 0)
    k = q.k("keeper's bench")
    t = k.w("Table_Work", role="workstation")
    k.on(t, "Chest_Small", -.5, .02, 0, top=0, role="materials")
    k.on(t, "Lamp_Oil_Out", -.06, .08, 0, top=0)
    k.on(t, "Lamp_Oil_Out", .14, -.06, 40, top=0)
    k.on(t, "Cloth_Patched", .5, 0, 6, top=0)
    q.p(k, 6.85, 1.9, 0, .25)
    q.hung("Wick_Bundles", 7.02, 1.9, 0)
    q.one("Shutters_Stacked", 10.5, 2.15, 90, gap=0)
    q.hung("Raingear_Hooks", 10.5, 3.2, 90)
    q.hung("Repair_Post", 10.5, 4.6, 90, .0001)
    q.one("Broom", 10.05, 1.9, 0, gap=0)
    q.one("Jar_Water", -9.95, 4.95, 0, wall=False)


def sh_sanctuary(q, r):
    q.rest("Offering_Fruit", -.72, -4.02, .99, 0, "ritual")
    q.rest("Incense_Burner", 0, -4.02, .99, 0, "ritual")
    q.rest("Offering_Paper", .68, -4.0, .99, 8)
    for e in (-3.6, 3.6):
        k = q.k("side altar")
        t = k.w("Table_Offering", role="focus" if e < 0 else None)
        k.on(t, "Candlesticks_Pair" if e < 0 else "Spirit_Tablets", 0, .05, 0)
        k.on(t, "Flowers_Vase", .0, -.1, 0) if e < 0 else None
        q.p(k, e, -5.6, 0)
    for i, (e, s) in enumerate(((-3.0, -1.6), (-3.0, -.6), (-4.0, -1.6), (3.0, -1.6), (3.0, -.6), (4.0, -1.6))):
        if i != 4:
            q.one("Cushion", e, s, 0, wall=False)
    q.one("Table_Low", -5.3, -2.9, 90, [("Wooden_Fish", -.2, 0, 0), ("Bell_Altar", .22, 0, 0)], wall=False)
    q.one("Bench_Long", 6.3, -1.4, 90)
    q.p(R.shelf(r, ["Offering_Paper", "Candlesticks_Pair", "Scroll_Pile"], "Shelf_Low"), 6.3, -3.9, 90)
    q.one("Candle_Stand", -2.5, -4.9, 0, wall=False)
    q.one("Candle_Stand", 2.5, -4.9, 0, wall=False)


def sh_vestry(q, r):
    """The keeper sleeps beside the shrine and not very long at a time."""
    q.one("Bed_Plank", -10.6, -2.0, 270, role="sleep")
    q.p(R.j_write(r, SHOP)[1], -8.9, -5.6, 0) or q.one("Table_Side", -9.8, -5.6, 0, [("Lamp_Oil", 0, 0, 0)])
    q.hung("Pegs_Robes", -6.7, -3.2, 90, role="belongings")
    q.one("Chest_Clothes", -6.7, -4.6, 90)
    q.one("Stove_Clay", -10.6, .4, 270)
    q.hung("Hanging_Painting", -6.7, -1.4, 90)
    q.one("Bench", -6.7, -1.2, 90)


def sh_oil(q, r):
    for i, s in enumerate((-4.9, -4.2, -3.5)):
        q.one("Jar_Oil", 6.7, s, 270, role="cargo")
    q.p(R.heavy(r, ["Jar_Oil", "Jar_Lidded", "Barrel", "Basket_Lidded"], ["Jars_Shelf", "Lamp_Oil", "Offering_Paper"]), 10.6, -1.0, 90)
    q.one("Firewood", 8.6, -5.6, 0)
    q.hung("Wick_Bundles", 6.7, -1.6, 270)
    q.one("Table_Side", 6.7, -1.6, 270, [("Lamp_Oil", 0, 0, 0)])
    q.one("Bucket", 10.1, 1.0, 0, wall=False)
    q.one("Ladder", 10.6, -5.0, 90, gap=0, role="handling")


def to_store(q, r):
    q.p(R.j_guard(r, SHOP)[1], .2, 1.9, 0)
    q.hung("Hanging_Map", 0, 4.15, 180)
    q.one("Stove_Clay", -3.9, 3.0, 270)
    q.one("Rack_Spears", 3.4, 4.15, 180, gap=0)
    q.hung("Raingear_Hooks", 4.15, 2.6, 90)
    q.one("Barrel", -3.7, 3.8, 0, wall=False)
    q.one("Firewood", -1.9, 4.15, 180)
    for e, p in ((-1.2, "Jar_Lidded"), (0, "Basket_Round"), (1.2, "Jar_Pickle")):
        q.rest(p, e, -3.9, .5, 0, "cargo")
    for e, p in ((-1.2, "Boxes_Shelf"), (0, "Rope_Coil"), (1.2, "Bottles_Shelf")):
        q.rest(p, e, -3.9, 1.25, 0)


def to_terrace(q, r):
    q.one("Firewood", -3.2, 3.6, 0, wall=False)
    q.one("Bucket", -2.0, 3.8, 0, wall=False)
    q.one("Rope_Coil", 1.0, 3.4, 0, wall=False)


FN = {"D1-01_Repair": den_repair, "D1-01_Slip": den_slip, "D1-01_Rope": den_rope, "D1-01_Den": den_den, "D1-01_QuayDoor": den_quay, "D1-01_Loft": den_loft, "D1-01_Tally": den_tally,
      "D2-01_Queue": wh_queue, "D2-01_Inspection": wh_inspection, "D2-01_Storage": wh_storage, "D2-01_Dispatch": wh_dispatch, "D2-01_Clerk": wh_clerk, "D2-01_LoftSouth": wh_loft_s,
      "D2-01_LoftEast": wh_loft_e, "D2-01_Samples": wh_samples,
      "D3-01_Porch": cu_porch, "D3-01_Weighing": cu_weighing, "D3-01_Ledgers": cu_ledgers, "D3-01_Strong": cu_strong, "D3-01_Passage": cu_passage, "D3-01_Waiting": cu_waiting, "D3-01_Porters": cu_porters,
      "D3-01_Archive": cu_archive, "D3-01_Bridge": cu_bridge, "D3-01_Assessor": cu_assessor, "D3-01_Tide": cu_tide,
      "D3-02_Gate": gu_empty, "D3-02_Lodge": gu_lodge, "D3-02_Clerk": gu_clerk, "D3-02_Court": gu_court, "D3-02_Exchange": gu_exchange, "D3-02_StairFoot": gu_empty, "D3-02_Seals": gu_seals,
      "D3-02_Records": gu_records, "D3-02_Agents": gu_agents, "D3-02_Guests": gu_guests, "D3-02_Pilots": gu_pilots, "D3-02_Stewards": gu_stewards, "D3-02_Council": gu_council,
      "D3-02_Ante": gu_empty, "D3-02_Cloaks": gu_cloaks, "D3-02_Master": gu_master,
      "D4-01_Entry": te_entry, "D4-01_Quiet": te_quiet, "D4-01_Pit": te_pit, "D4-01_Booth1": te_booth, "D4-01_Booth2": te_booth, "D4-01_Booth3": te_booth, "D4-01_Wings": te_wings,
      "D4-01_TeaStore": te_store, "D4-01_Accounts": te_accounts, "D4-01_Kitchen": te_kitchen, "D4-01_Salon": te_salon, "D4-01_PrivateSW": te_private, "D4-01_Gallery": te_gallery,
      "D4-01_Water1": te_booth, "D4-01_Water2": te_booth, "D4-01_Water3": te_booth, "D4-01_Inn1": te_inn, "D4-01_Inn2": te_inn, "D4-01_Inn3": te_inn, "D4-01_Inn4": te_inn, "D4-01_Inn5": te_inn,
      "D4-01_View": te_view, "D4-01_Linen": te_linen, "D4-01_Landing": te_landing,
      "D4-02_Veranda": ha_veranda, "D4-02_Training": ha_training, "D4-02_Staffs": ha_staffs, "D4-02_StaffsBack": ha_staffs_back, "D4-02_Robes": ha_robes, "D4-02_RobesBack": ha_robes_back,
      "D6-01_Porch": sh_porch, "D6-01_Sanctuary": sh_sanctuary, "D6-01_Vestry": sh_vestry, "D6-01_Oil": sh_oil, "D6-02_Store": to_store, "D6-02_Terrace": to_terrace, "D6-02_Fire": gu_empty}
