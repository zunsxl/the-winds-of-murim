"""What each market and customs shop actually deals in.

The plan names a trade. Forty shops in D2 and D3 share nine of them, so neighbours of one trade used to be the same room twice.
Here every shop has its own line of that trade: what lies on the counter with a hand's width left to work in, what stands on
the shelf the street sees behind it, the job that was interrupted. None in a counter list is the keeper's elbow room.

The floor from the door to where a customer stands is reserved before anything is placed. Other districts keep recipes.shop.
"""
from __future__ import annotations

import math
import random

from tools.shuangjin.common import frame
from tools.shuangjin.dressing.compose import CELL, Item, K, box_of, info

ELBOW = .42
WALK = .55                                     # half the width of the customer's way in
STAND = .55                                    # clear floor round the place where the customer stops

# lot -> overrides of recipes.TRADES. counters holds one list per built-in counter, longest first.
LINES = {
    # tea: sold by the packet, blended and weighed, poured by the cup
    "D2-03": dict(line="packets for the road", counters=[["Counter_Balance", "Paper_Stack", None, "TeaPacket_Stack", "Cups_Two"]], small=["TeaPacket_Stack", "TeaPacket_Stack", "Bundles_Shelf"], work=["tea_pack", "taste"],
                  floor=["TeaChest_Full", "TeaChest_Empty", "TeaChest_Tipped"]),
    "D2-12": dict(line="weighed loose", counters=[["Counter_Balance", "TeaPacket_Stack", None, "Paper_Stack", "Tea_Set"]], as_was=True),
    "D2-24": dict(line="by the cup", counters=[["TeaCaddy_Row", None, "Counter_Balance"], ["Tea_Set", "Cups_Two", None, "Tea_Set"]], small=["TeaCaddy_Row", "Tea_Set", "TeaCaddy_Row", "Bowls_Stack"], work=["taste"],
                  floor=["TeaChest_Open", "Basket_Tall", "Jar_Water"]),
    # porcelain: household ware, vases, plates, export crates, wine jars
    "D2-04": dict(line="household bowls", counters=[["Plate_Stand", "Bowls_Stack", "Plates_Stack", None, "Bowls_Stack", "Vase_Tall"]], small=["Bowls_Stack", "Plates_Stack", "Bowls_Stack", "Porcelain_Mixed"], work=["unpack"], edge=.12, sill=True,
                  floor=["Crate_Porcelain", "Basket_Tall", "Jar_Lidded"]),
    "D2-09": dict(line="vases", counter=["Vase_Tall", "Vase_Bottle", "Vase_Tall", "Vase_Bottle"], sill=True, small=["Vase_Bottle", "Vase_Bottle", "Porcelain_Mixed"], work=["unpack"], floor=["Jar_Lidded", "Crate_Porcelain", "Jar_Lidded"],
                  wall=["Hanging_Painting", "Shelf_Wall"]),
    "D2-10": dict(line="plates by the set", counters=[["Plates_Stack", "Plate_Stand", None, "Plates_Stack", "Plate_Stand", "Cups_Two"]], small=["Plates_Stack", "Plates_Stack", "Plate_Stand"], work=["unpack"],
                  floor=["Crate", "Crate_Porcelain", "Basket_Tall"]),
    "D2-13": dict(line="crates for the boats", counters=[["Porcelain_Mixed", None, "Ledger_Open", "Tally_Bundle", "Bowls_Stack"], ["Plate_Stand", "Vase_Tall", "Paper_Stack"]], small=["Porcelain_Mixed", "Bowls_Stack", "Bundles_Shelf"],
                  work=["unpack_low", "unpack"], floor=["Crate_Porcelain", "Crate_Porcelain", "Crate"], wall=["Tallies_Wall"]),
    "D2-22": dict(line="wine jars and flasks", counters=[["Jar_Wine", "Jars_Squat", None, "Vase_Bottle", "Vase_Bottle", "Cups_Two"]], small=["Jars_Squat", "Vase_Bottle", "Jars_Squat", "Bottles_Shelf"], work=["unpack"],
                  floor=["Jar_Wine", "Jar_Pickle", "Jar_Water"], wall=["Shelf_Wall"]),
    # dyers: ochre, indigo, finished bolts, yarn, re-dyeing worn cloth
    "D2-05": dict(line="ochre", counters=[["Bolt_Open_Ochre", "Cloth_Folded_Flax", "Cups_Two"]], small=["Cloth_Folded_Flax", "Cloth_Folded_Flax", "Bolts_Shelf"], over=["Cloth_Wall_Ochre", "Cloth_Wall_Ochre"], work=["dye"],
                  floor=["Dye_Vat_Ochre", "Bolts_Upright", "Tub"]),
    "D2-11": dict(line="indigo", counters=[["Bolt_Open_Indigo", None, "Cloth_Folded", "Cloth_Folded"], ["Cloth_Folded", "Bolt_Open_Indigo"]], small=["Cloth_Folded", "Cloth_Folded", "Bolts_Shelf"], over=["Cloth_Wall_Indigo", "Cloth_Wall_Indigo"],
                  work=["dye", "fold"], floor=["Dye_Vat_Indigo", "Tub", "Bolts_Upright"]),
    "D2-14": dict(line="finished bolts", counters=[["Bolts_Stack", None, "Shears_Cloth", "Cloth_Folded"]], small=["Bolts_Shelf", "Bolts_Stack", "Bolts_Shelf"], work=["fold"], floor=["Bolts_Upright", "Bolts_Upright", "Basket_Lidded"],
                  wall=["Hanging_Painting"]),
    "D2-15": dict(line="yarn", counters=[["Cloth_Folded_Flax", "Counter_Balance", None, "Bolts_Shelf", "Cloth_Folded_Flax"]], small=["Cloth_Folded_Flax", "Baskets_Shelf", "Bundles_Shelf"], over=["Cloth_Wall_Indigo"], work=["spin", "fold"],
                  floor=["Basket_Cotton", "Basket_Cotton", "Tub"], wall=["Yarn_Rack", "Yarn_Rack"]),
    "D2-17": dict(line="worn cloth dyed again", counters=[["Cloth_Patched", None, "Bolt_Open_Ochre"], ["Bolt_Open_Indigo", "Cloth_Patched", "Tally_Bundle"]], small=["Cloth_Folded", "Cloth_Folded_Flax", "Baskets_Shelf"], work=["dye", "fold"],
                  floor=["Basket_Lidded", "Tub", "Basket_Round"], wall=["Yarn_Rack", "Pegs_One"]),
    # grain: wholesale, by the measure, beans in jars, meal in baskets
    "D2-07": dict(line="wholesale by the sack", counters=[["Grain_Measures", None, "Counter_Balance", "Ledger_Open", "Tally_Bundle"], ["Abacus", "Tally_Bundle"]], small=["Baskets_Shelf", "Tally_Bundle", "Baskets_Shelf"], work=["sacks"],
                  floor=["Sack_Pile", "Sack_Pile", "Sack_Patched"]),
    "D2-08": dict(line="by the measure", counters=[["Grain_Measures", None, "Counter_Balance", "Grain_Measures"]], work=["measure"], floor=["Sack_Standing", "Sack_Standing", "Sack_Standing"]),
    "D2-19": dict(line="beans and oil seed", counters=[["Jars_Squat", "Grain_Measures", None, "Counter_Balance"]], small=["Jars_Squat", "Grain_Measures", "Jars_Shelf"], work=["measure"], floor=["Jar_Lidded", "Barrel", "Jar_Lidded"]),
    "D2-20": dict(line="meal in baskets", counter=["Grain_Measures", "Counter_Balance"], small=["Baskets_Shelf", "Baskets_Shelf", "Boxes_Shelf"], work=["measure"], floor=["Basket_Tall", "Basket_Stack", "Sack_Full"]),
    # cookshops: buns, soup, dumplings, fish, wine, pickles
    "D2-02": dict(line="steamed buns", counters=[["Steamer_Open", "Steamer_Stack", None, "Plates_Stack", "Chopstick_Jar"]], small=["Plates_Stack", "Steamer_Stack", "Bowls_Stack"], work=["meal", "meal"], floor=["Sack_Standing", "Jar_Lidded", "Basket_Tall"]),
    "D2-06": dict(line="soup noodles", counters=[["Bowls_Stack", "Bowls_Served", None, "Chopstick_Jar", "Bowls_Stack"]], small=["Bowls_Stack", "Bowls_Stack", "Jars_Shelf"], work=["meal", "noodle"], floor=["Noodle_Rack", "Pot_Soup", "Jar_Lidded"]),
    "D2-16": dict(line="dumplings", counters=[["Dumpling_Tray", "Steamer_Open", None, "Chopstick_Jar", "Bowls_Stack"]], small=["Bowls_Stack", "Jars_Shelf", "Dumpling_Tray"], work=["meal", "cake"], floor=["Jar_Lidded", "Sack_Standing", "Basket_Greens"]),
    "D2-18": dict(line="fried fish", counters=[["Basket_Fish", None, "Plates_Stack", "Jars_Squat", "Chopstick_Jar"]], small=["Plates_Stack", "Bottles_Shelf", "Jars_Squat"], work=["meal", "meal"], floor=["Basket_Fish", "Tub", "Jar_Oil"]),
    "D2-21": dict(line="wine and cold plates", counters=[["Jar_Wine", "Cups_Two", "Cups_Two", None, "Plates_Stack", "Bottles_Shelf"]], small=["Bottles_Shelf", "Jars_Squat", "Plates_Stack"], work=["meal_round", "meal_round"], floor=["Jar_Wine", "Jar_Wine", "Jar_Wine"]),
    "D2-23": dict(line="pickles and rice", counters=[["Jars_Squat", "Bowls_Served", None, "Jars_Squat", "Chopstick_Jar"]], small=["Jars_Squat", "Bowls_Stack", "Jars_Squat"], work=["meal", "meal_round"], floor=["Jar_Pickle", "Basket_Greens", "Jar_Pickle"]),
    # customs street: seals and ink
    "D3-06": dict(line="name seals", counters=[["Seal_Set", "Writing_Set", None, "Seal_Set", "Paper_Stack", "Seal_Set"]], work=["seal"], floor=["Strongbox", "Scroll_Jar", "Chest_Small"], small=["Seal_Set", "Boxes_Shelf", "Seal_Set"], wall=["Hanging_Painting"]),
    "D3-21": dict(line="customs marks", counters=[["Writing_Set", "Tally_Bundle", "Seal_Set"]], as_was=True, also=[("Desk", "Seal_Set", "Tally_Bundle", .125, .1, 6)]),
    "D3-16": dict(line="ink cakes", counters=[["Mortar", "Writing_Set", None, "Boxes_Shelf"], ["Counter_Balance", "Writing_Set"]], small=["Writing_Set", "Boxes_Shelf", "Boxes_Shelf"], work=["grind_ink"], floor=["Jar_Lidded", "Firewood", "Basket_Lidded"]),
    "D3-44": dict(line="paper and ink for clerks", counters=[["Writing_Set", "Paper_Stack", "Seal_Set"]], small=["Paper_Stack", "Writing_Set", "Brush_Bundles"], work=["write", "grind_ink"], floor=["Paper_Reams", "Scroll_Jar", "Paper_Rolls"]),
}
# Thirteen courier houses. Each runs one kind of load, and no two within 25 m run the same.
_ROUND = {
    "letters": dict(counters=[["Letters_Tied", "Letters_Tied", "Letters_Tied", None, "Writing_Set", "Abacus", "Letters_Tied", "Letters_Tied"], ["Letters_Tied", "Writing_Set", "Letters_Tied", "Abacus"]], small=["Letters_Tied", "Letters_Tied", "Scroll_Pile"], floor=["Satchel", "Scroll_Jar"], wall=["Hanging_Map"]),
    "parcels": dict(counters=[["Parcel_Sealed", "Counter_Balance", None, "Paper_Stack", "Parcel_Sealed", "Abacus"], ["Parcel_Sealed", "Letters_Tied", "Parcel_Sealed", "Letters_Tied"]], small=["Parcel_Sealed", "Bundles_Shelf", "Parcel_Sealed"], floor=["Crate", "Basket_Lidded"], wall=["Rope_Hank", "Rope_Hank"]),
    "relay": dict(counters=[["Satchel", "Letters_Tied", None, "Abacus", "Letters_Tied", "Letters_Tied", "Hat_Straw"], ["Letters_Tied", "Satchel", "Letters_Tied"]], small=["Satchel", "Cloth_Folded_Flax", "Bundles_Shelf"], floor=["Sandal_Rack", "Bedding_Roll", "Staffs_Leaning"], wall=["Raingear_Hooks", "Hanging_Map", "Raingear_Hooks"]),
    "bonded": dict(counters=[["Seal_Set", "Ledger_Open", None, "Tally_Bundle", "Parcel_Sealed", "Abacus", "Tally_Bundle"], ["Ledger_Open", None, "Tally_Bundle"]], small=["Ledger_Stack", "Tally_Bundle", "Boxes_Shelf"], floor=["Strongbox", "Strongbox", "TeaChest_Full"], wall=["Tallies_Wall"]),
    "fragile": dict(counters=[["Vase_Bottle", "Paper_Stack", None, "Parcel_Sealed", "Letters_Tied", "Abacus"], ["Parcel_Sealed", None, "Vase_Bottle"]], small=["Bundles_Shelf", "Parcel_Sealed", "Porcelain_Mixed"], floor=["Crate_Porcelain", "Basket_Tall", "Crate"], wall=["Hanging_Map"]),
}
for _lot, _load in {"D3-09": "parcels", "D3-19": "relay", "D3-25": "fragile", "D3-26": "parcels", "D3-27": "letters", "D3-29": "bonded", "D3-35": "parcels", "D3-38": "bonded", "D3-39": "relay", "D3-40": "fragile",
                    "D3-46": "relay", "D3-48": "letters", "D3-52": "letters"}.items():
    LINES[_lot] = dict(_ROUND[_load], line=_load)


def of(r):
    """The line of a shop room, or None where the general recipe still applies."""
    return LINES.get(r.lot["id"]) if r.purpose == "shop" else None


def stands(lot_id):
    """Surveyed places inside the shop, plan metres: the shop study's stop and, where there is one, the district walk's."""
    from tools.shuangjin.engine import district_views as d
    out = [getattr(d, "SHOP_VIEWS", {}).get(f"shop-{lot_id}-inside")]
    out += [d.DISTRICT_VIEWS[f"district-{k}-room-out"] for k, q in d._ROOMS.items() if q[0].startswith(lot_id + "_")]
    return [q[:2] for q in out if q]


def way_in(r, counters=()):
    """Reserve the customer's floor from the door leaf to each stop and on to the keeper's place behind the counter, a metre wide."""
    import numpy as np
    q = r.lot
    a = math.radians(-q["yaw"])
    door = r.opening("door")
    if not door:
        return
    e0, s0 = door[0]["at"]
    ds = {"N": 1, "S": -1}.get(door[0]["side"], 0)
    de = {"W": 1, "E": -1}.get(door[0]["side"], 0)
    ends = [(e0 + de * 2.0, s0 + ds * 2.0)]
    for e, s in stands(q["id"]):
        u, v = e - q["e"], s - q["s"]
        ends.append((u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)))
    for c in sorted((c for c in counters if c["room"] == r.id), key=lambda c: -math.dist(c["from"], c["to"]))[:1]:
        dx, dy = {"N": (0, 1), "S": (0, -1), "E": (-1, 0), "W": (1, 0)}[c["faces"]]
        ends.insert(1, ((c["from"][0] + c["to"][0]) / 2 + dx * .95, (c["from"][1] + c["to"][1]) / 2 + dy * .95))
    n = r.keep.shape
    yy, xx = np.mgrid[0:n[0], 0:n[1]]
    cx, cy = r.rect[0] + (xx + .5) * CELL, r.rect[1] + (yy + .5) * CELL
    for i, (e1, s1) in enumerate(ends):
        L = max((e1 - e0) ** 2 + (s1 - s0) ** 2, 1e-9)
        t = np.clip(((cx - e0) * (e1 - e0) + (cy - s0) * (s1 - s0)) / L, 0, 1)
        r.keep |= np.hypot(cx - e0 - t * (e1 - e0), cy - s0 - t * (s1 - s0)) < WALK
        if i:
            r.keep |= np.hypot(cx - e1, cy - s1) < STAND


def sill(r):
    """Pale ware along the front edge of the porch, where the daylight falls: a low table of show pieces and pots set down beside it. The
    way from the steps to the door and a metre in front of the counter stay open. It stands under the eave, so rain leaves it there."""
    x0, y0, x1, y1 = r.rect
    door = r.opening("door")[0]
    south = door["side"] == "N"                                    # the street lies opposite the door wall
    west = door["at"][0] > (x0 + x1) / 2                           # start at the end away from the door
    k = K("ware at the sill", 3.0)
    t = k.f("Table_Low", 0, 0, 0, role="stock")
    k.on(t, "Plate_Stand", -.2, .03, 0)
    k.on(t, "Vase_Bottle", .14, .06, 0)
    k.on(t, "Cups_Two", .22, -.14, 0)
    k.f("Vase_Tall", .82, .03, 0, role="stock")
    k.f("Jar_Pickle", 1.28, .0, 30, role="stock")
    k.f("Vase_Tall", 1.72, .05, 90)
    if not west:
        k.flip()
    a = 0.0 if south else 180.0
    s = y1 - .34 if south else y0 + .34
    for step in (.62, .75, .9, 1.1):
        e = x0 + step if west else x1 - step
        if r.at(k if south else k.flip(), e, s, a):
            r.fails.clear()
            return True
        if not south:
            k.flip()
    return False


def lay(r, c, goods, edge=0.0):
    """Set one counter: goods in order, the slack shared between them, the elbow room kept even when something has to go."""
    a, b = c["from"], c["to"]
    L = math.dist(a, b)
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    face = {"S": 0.0, "W": 90.0, "N": 180.0, "E": 270.0}[c["faces"]]
    rng = random.Random(f"{r.id}:counter:{a}")
    wide = lambda p: ELBOW if p is None else box_of(p)[1][0] - box_of(p)[0][0]  # noqa: E731
    goods = [p for p in goods if p is not None or L > 2.2]     # behind a short counter the keeper works beside it
    room = L - .30
    while sum(map(wide, goods)) + .05 * (len(goods) - 1) > room and len(goods) > 1:
        goods.pop(max(i for i, p in enumerate(goods) if p is not None))
    gap = min(.22, max(.05, (room - sum(map(wide, goods))) / max(1, len(goods) - 1)))
    t, out = .18, []
    for p in goods:
        w = wide(p)
        if p is not None:
            lo, hi = box_of(p)
            m = t + w / 2 - (lo[0] + hi[0]) / 2
            y = 0.0 if info(p).get("drape") else -(lo[1] + hi[1]) / 2 - (edge if out else 0.0)      # the first piece is a registered camera's mark and stays
            sn, cs = math.sin(math.radians(face)), math.cos(math.radians(face))
            out.append(Item(p, a[0] + d[0] * m + y * sn, a[1] + d[1] * m - y * cs, r.floor + c["top"], face + rng.uniform(-3, 3), None, "counter" if out else "service", "counter", 1.0, "counter"))
        t += w + gap
    r.items += out


def lay_all(r, line, counters):
    mine = sorted((c for c in counters if c["room"] == r.id), key=lambda c: -math.dist(c["from"], c["to"]))
    sets = line.get("counters") or [line["counter"]]
    for i, c in enumerate(mine):
        lay(r, c, sets[min(i, len(sets) - 1)], line.get("edge", 0.0))
    return mine


def behind(r, mine):
    """The wall a passer-by sees over the counter: its side and the point opposite the counter's middle."""
    if not mine:
        return None
    c = mine[0]
    e, s = (c["from"][0] + c["to"][0]) / 2, (c["from"][1] + c["to"][1]) / 2
    x0, y0, x1, y1 = r.rect
    side = {"N": "S", "S": "N", "E": "W", "W": "E"}[c["faces"]]
    return side, {"N": (e, y0), "S": (e, y1), "W": (x0, s), "E": (x1, s)}[side]


def wall_table(r):
    """A table pushed to the wall with one bench, a meal broken off."""
    k = K("table at the wall", r.ceiling)
    t = k.w("Table_Square", role="service")
    k.on(t, "Bowls_Served", -.05, -.2, 4)
    k.on(t, "Chopstick_Jar", .3, .28, 0)
    k.f("Bench", .06, -1.24, 5, role="seating")
    return k


NARROWER = {"Hanging_Map": ("Pegs_One", "Rope_Hank"), "Raingear_Hooks": ("Pegs_One", "Rope_Hank"), "Shelf_Wall": ("Hanging_Painting", "Rope_Hank"), "Tallies_Wall": ("Hanging_Painting",), "Yarn_Rack": ("Pegs_One", "Rope_Hank")}


def on_the_wall(r, prop, small):
    """The piece its trade wants, or a narrower one with the same reason to hang there."""
    from tools.shuangjin.dressing import recipes as R
    return r.first(*((r.wall, R.wall_piece(r, p, small), dict(near=r.mid())) for p in (prop, *NARROWER.get(prop, ()))))


def reach(r, before):
    """Whoever takes the cape off its hook reaches over a bench but not through a rack: nothing above a metre stands in front of it."""
    for it in r.items[before:]:
        if it.kind == "wall":
            c = it.corners()
            de, ds = -math.sin(math.radians(it.yaw)), math.cos(math.radians(it.yaw))
            e, s = [*c[:, 0], *(c[:, 0] + de * .5)], [*c[:, 1], *(c[:, 1] + ds * .5)]
            r.occ[(1, *r._slice((min(e), min(s), max(e), max(s))))] = True


THIN = 27                                      # pieces. A stairwell counts as used floor, so top_up stops early beside one
SECOND = {"relay": ("cobble", "waiting"), "bonded": ("check_chest", "waiting"), "letters": ("write",), "fragile": ("unpack_low", "waiting"), "parcels": ("waiting",)}


def second_job(r, T, kind):
    """A house that still looks half empty shows what else it does: riders' boots are mended, a bonded chest is opened and counted."""
    from tools.shuangjin.dressing import recipes as R
    for n in SECOND[kind]:
        if len(r.items) >= THIN:
            break
        if n == "waiting":
            r.wall(R.waiting(r), near=r.door())
        else:
            how, k = R.JOBS[n](r, T)
            r.first((r.free, k, dict(clear=.3)), (r.wall, k, dict(near=r.mid())))


def finish(r, line):
    """Small things laid on furniture that is already there: (furniture, its neighbour on top, prop, u, v, yaw)."""
    for base, mate, prop, u, v, yaw in line.get("also", ()):
        for i, it in enumerate(r.items):
            if it.prop == base and any(q.base == i and q.prop == mate for q in r.items):
                a = math.radians(it.yaw)
                r.items.append(Item(prop, it.e + u * math.cos(a) + v * math.sin(a), it.s + u * math.sin(a) - v * math.cos(a), it.z + info(base)["tops"][-1][4], it.yaw + yaw, i, "records", "on", 1.0, line["line"]))
                break
        else:
            r.fails.append(f"{prop} for {line['line']}")


def shop(r, T, counters):
    """One of the forty. Order matters: the customer's way in, what the street sees, the job, then stock along the walls."""
    from tools.shuangjin.dressing import recipes as R
    line = LINES[r.lot["id"]]
    if line.get("as_was"):                     # a room with registered work views and a clear floor: same furniture, a fuller counter
        n = len(r.items)
        if not any(c["room"] == r.id for c in counters):          # the front was built without a counter: a free-standing one, same goods
            way_in(r)
            R.shop(r, {**T, "counter": [p for p in line["counters"][0] if p]}, counters)
            return finish(r, line)
        R.shop(r, T, counters)
        gone = [i for i, it in enumerate(r.items) if it.kind == "counter"]
        assert gone == list(range(n, n + len(gone))), "the counter is dressed first"
        for it in r.items:
            if it.base is not None:
                it.base -= len(gone)
        del r.items[n:n + len(gone)]
        lay_all(r, line, counters)
        return finish(r, line)
    way_in(r, counters)
    T = {**T, **{k: v for k, v in line.items() if k in ("small", "floor", "wall", "over", "work", "counter")}}
    if T["kind"] == "courier":
        return courier(r, T, counters, line)
    mine = lay_all(r, line, counters)
    if not mine:
        k = K("counter", r.ceiling)
        b = k.f("Counter_Shop", 0, 0, 0, role="counter")
        k.fill(b, T["counter"], r.rng, 0, gap=.1)
        r.free(k, near=r.light(), yaws=(0, 180, 90, 270))
    for p in T.get("over", [])[:2]:
        r.first((r.free, R.overhead(r, p), dict(yaws=(0, 90), clear=0)))
    seen = behind(r, mine)
    stock = R.shelf(r, T["small"])
    r.first(*([(r.wall, stock, dict(near=seen[1], sides=seen[0], tries=30))] if seen else []), (r.wall, stock, dict(away=r.door())))
    r.wall(R.lamp_floor(r), near=R.counter_mid(r, counters), corner=0)
    jobs = T["work"]
    if T["kind"] == "eat":
        n = sum(R.job(r, T, [jobs[i % len(jobs)]]) for i in range(3))
        for _ in range(2 - n):                 # the way in takes the middle of a small room: eat along the wall
            r.wall(wall_table(r), near=r.mid())
    else:
        R.job(r, T, jobs)
    for p in T["floor"][:3]:
        r.wall(R.single(r, p, role="stock", gap=0 if info(p)["mount"] == "lean" else .03), corner=1.5, near=r.mid())
    r.wall(R.shelf(r, T["small"], r.rng.choice(("Shelf_Tall", "Shelf_Low"))), near=r.mid())
    for p in T["wall"]:
        on_the_wall(r, p, T["small"])
    R.top_up(r, .36, [("wall", R.shelf(r, T["small"], "Shelf_Low")), ("wall", R.waiting(r)), *T["floor"], *jobs[1:], *T["floor"]])
    r.first((r.wall, R.single(r, "Broom", gap=0), dict(corner=2.0)), (r.wall, R.single(r, "Stool_Square"), {}))
    finish(r, line)


# -- courier houses: five kinds of load ------------------------------------------------------------------------------------------
def pack_table(r):
    """Half a chest of small parcels wrapped, paper and cord still out."""
    k = K("wrapping parcels", r.ceiling)
    t = k.f("Table_Long", 0, 0, 0, role="desk")
    k.on(t, "Paper_Stack", -.52, 0, 4)
    k.on(t, "Parcel_Sealed", .0, .02, -6, role="records")
    k.on(t, "Parcel_Sealed", .5, .04, 5)
    k.f("TeaChest_Open", 1.3, .1, 0, role="stock")
    k.f("Stool_Square", -.35, .75, 8)
    return k


def bond_desk(r):
    """The ledger is open at the line for the chest with the tally on its lid."""
    k = K("goods under bond", r.ceiling)
    t = k.w("Desk", gap=.75, yaw=180, role="desk")
    k.on(t, "Ledger_Open", -.05, -.02, 0, role="records")
    k.on(t, "Seal_Set", .45, .02, 0)
    k.on(t, "Ledger_Stack", -.5, .06, 8)
    k.w("Stool_Square", 0, gap=.2)
    c = k.w("TeaChest_Full", 1.28, 2, gap=.1, role="stock")
    k.on(c, "Tally_Bundle", .0, 0, 70)
    return k


def relay_bench(r):
    """The next rider's bag half filled on the bench, the hat laid by."""
    k = K("rider's bench", r.ceiling)
    b = k.w("Bench_Long", role="desk")
    k.on(b, "Satchel", -.45, 0, 4, role="records")
    k.on(b, "Letters_Tied", .02, 0, 80)
    k.on(b, "Cloth_Folded_Flax", .5, 0, 5)
    k.f("Sandals_Muddy", .1, -.62, 160)
    return k


def straw_table(r):
    """One vase wrapped, one waiting, the crate and its straw beside the packer's foot."""
    k = K("packing fragile ware", r.ceiling)
    t = k.f("Table_Long", 0, 0, 0, role="desk")
    k.on(t, "Vase_Bottle", -.62, .02, 0, role="records")
    k.on(t, "Paper_Stack", -.18, 0, -5)
    k.on(t, "Bowls_Stack", .5, .04, 0)
    k.f("Crate_Porcelain", 1.45, .05, 88, role="stock")
    k.f("Stool_Work", -.1, .72, 0)
    return k


def courier(r, T, counters, line):
    from tools.shuangjin.dressing import recipes as R
    kind = line["line"]
    mine = lay_all(r, line, counters)
    if not mine:                               # the bag still has to be handed over somewhere
        k = K("counter", r.ceiling)
        b = k.f("Counter_Shop", 0, 0, 0, role="counter")
        k.fill(b, [p for p in line["counters"][1] if p], r.rng, 0, gap=.2)
        r.free(k, near=r.light(), yaws=(0, 180, 90, 270))
    seen = behind(r, mine)
    face = lambda k, **kw: r.first(*([(r.wall, k, dict(near=seen[1], sides=seen[0], tries=30))] if seen else []), (r.wall, k, kw or dict(near=r.mid())))  # noqa: E731
    if kind == "letters":
        rack = K("rack by the counter", r.ceiling)
        rack.w("Rack_Pigeon", role="records")
        face(R.j_sort_mail(r, T)[1]) or r.wall(rack, near=r.mid()) or r.wall(R.j_write(r, T)[1], near=r.light())
        r.free(R.j_sort_mail_long(r, T)[1])
        r.wall(R.shelf(r, T["small"]), near=r.mid())
    elif kind == "parcels":
        face(R.shelf(r, T["small"]))
        r.free(pack_table(r))
        r.free(R.parcels(r))
        r.wall(R.heavy(r, ["Crate", "Chest_Small", "Basket_Lidded"], T["small"]), near=r.mid())
    elif kind == "relay":
        n = len(r.items)
        face(R.wall_piece(r, "Raingear_Hooks"))
        reach(r, n)
        r.wall(relay_bench(r), near=r.light())
        r.wall(R.single(r, "Sandal_Rack", role="stock"), near=r.mid())
        r.wall(R.shelf(r, T["small"], "Shelf_Low"), near=r.mid())
    elif kind == "bonded":
        face(R.wall_piece(r, "Tallies_Wall"))
        r.first((r.wall, bond_desk(r), dict(near=r.light())), (r.wall, R.j_desk(r, T)[1], dict(near=r.light())))
        r.wall(R.stack(r, "TeaChest_Full", 3, role="stock"), near=r.mid())
        r.wall(R.shelf(r, T["small"]), near=r.mid())
    else:
        face(R.shelf(r, T["small"]))
        r.free(straw_table(r))
        r.wall(R.stack(r, "Crate", 3, role="stock"), near=r.mid())
    if kind != "letters":                      # every house keeps one rack for its own bag
        k = K("rack", r.ceiling)
        k.w("Rack_Pigeon", role="records")
        r.wall(k, near=r.mid())
    for p in T["wall"][1:] if kind in ("relay", "bonded") else T["wall"]:
        on_the_wall(r, p, ("Jars_Shelf",))
    for p in T["floor"]:
        r.wall(R.single(r, p, gap=0 if info(p)["mount"] == "lean" else .03), corner=1.0)
    more = {"letters": ["sort_mail", ("wall", R.j_write(r, T)[1])], "parcels": [("free", R.parcels(r)), ("wall", R.stack(r, "Crate", 3))], "relay": [("wall", relay_bench(r)), ("wall", R.shelf(r, T["small"])), "Bedding_Roll", "Satchel", "Basket_Lidded", "Chest_Small"],
            "bonded": [("wall", R.stack(r, "TeaChest_Full", 5, role="stock")), "Strongbox"], "fragile": [("wall", R.shelf(r, T["small"], "Shelf_Low")), "Crate_Porcelain", "Basket_Tall"]}[kind]
    second_job(r, T, kind)
    R.top_up(r, .33, [*more, ("wall", R.waiting(r)), *T["floor"]])
    r.wall(R.lamp_floor(r), corner=.6)
    finish(r, line)
