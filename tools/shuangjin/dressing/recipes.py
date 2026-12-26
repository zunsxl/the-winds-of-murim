"""What people do in each kind of room, written as clusters. Every cluster is one job: its surface, its stock, its tools and
the thing left half done. Rooms choose among real variants with the lot's own seed.
"""
from __future__ import annotations

import math

from tools.shuangjin.dressing.compose import K, Room, info

# trade -> goods. small: shelf stock under 0.36 m. floor: stands on the floor. counter: what a customer sees first.
TRADES = {
    "Tea shop": dict(kind="shop", sign="Tea", small=["TeaCaddy_Row", "TeaPacket_Stack", "TeaCaddy_Row", "Tea_Set"], floor=["TeaChest_Full", "TeaChest_Open", "Basket_Lidded", "TeaChest_Full"],
                     counter=["Counter_Balance", "TeaPacket_Stack", "Tea_Set"], wall=["Hanging_Painting"], over=[], work=["taste", "tea_pack"], front=["TeaChest_Empty", "Basket_Lidded", "TeaChest_Tipped"]),
    "Porcelain shop": dict(kind="shop", sign="Porcelain", small=["Porcelain_Mixed", "Bowls_Stack", "Plates_Stack", "Vase_Bottle", "Bowls_Stack"], floor=["Crate_Porcelain", "Crate", "Jar_Pickle"],
                           counter=["Plate_Stand", "Bowls_Stack", "Vase_Tall"], wall=["Shelf_Wall"], over=[], work=["unpack", "unpack_low"], front=["Jar_Pickle", "Crate_Porcelain", "Jar_Water"]),
    "Dyer": dict(kind="shop", sign="Dye", small=["Cloth_Folded", "Cloth_Folded_Flax", "Cloth_Folded"], floor=["Bolts_Upright", "Tub", "Basket_Cotton"],
                 counter=["Bolt_Open_Indigo", "Cloth_Folded", "Bolt_Open_Ochre"], wall=["Yarn_Rack"], over=["Cloth_Wall_Indigo", "Cloth_Wall_Ochre"], work=["dye", "fold"], front=["Dye_Vat_Indigo", "Tub", "Basket_Round"]),
    "Cookshop": dict(kind="eat", sign="Cook", small=["Bowls_Stack", "Jars_Shelf", "Plates_Stack"], floor=["Jar_Wine", "Jar_Pickle", "Jar_Lidded"],
                     counter=["Steamer_Open", "Bowls_Stack", "Chopstick_Jar"], wall=["Wok_Hung"], over=[], work=["meal", "meal_round"], front=["Steamer_Stack", "Jar_Wine", "Bench"]),
    "Noodle counter": dict(kind="eat", sign="Noodle", small=["Bowls_Stack", "Jars_Shelf"], floor=["Noodle_Rack", "Jar_Lidded"], counter=["Noodle_Board", "Bowls_Stack", "Chopstick_Jar"], wall=["Wok_Hung"], over=[],
                           work=["meal", "noodle"], front=["Bench", "Jar_Pickle"]),
    "Dumpling kitchen": dict(kind="eat", sign="Dumpling", small=["Plates_Stack", "Bowls_Stack", "Jars_Shelf"], floor=["Jar_Lidded", "Jar_Wine"], counter=["Steamer_Stack", "Dumpling_Tray", "Steamer_Open"], wall=["Wok_Hung"], over=[],
                             work=["meal_round", "meal"], front=["Steamer_Open", "Bench"]),
    "Cake shop": dict(kind="shop", sign="Cake", small=["Plates_Stack", "Jars_Shelf", "TeaPacket_Stack"], floor=["Jar_Lidded", "Basket_Persimmon"], counter=["Steamer_Open", "Plates_Stack", "TeaPacket_Stack"], wall=["Hanging_Painting"], over=[],
                      work=["cake", "taste"], front=["Basket_Persimmon", "Bench"]),
    "Grain factor": dict(kind="shop", sign="Grain", small=["Grain_Measures", "Baskets_Shelf", "Grain_Measures"], floor=["Sack_Pile", "Sack_Standing", "Sack_Standing", "Sack_Patched", "Barrel"], counter=["Grain_Measures", "Counter_Balance", "Abacus"], wall=["Tallies_Wall"], over=[],
                         work=["measure", "sacks"], front=["Sack_Standing", "Sack_Standing", "Sack_Patched"]),
    "Lantern maker": dict(kind="shop", sign="Lantern", small=["Paper_Stack", "Jars_Shelf", "Brush_Bundles"], floor=["Splints_Bamboo", "Paper_Rolls"], counter=["Lantern_Half", "Paper_Stack"], wall=["Wick_Bundles"], over=["Lanterns_Finished_Hung", "Lantern_Frames_Hung"],
                          work=["lantern", "lantern"], front=["Splints_Bamboo", "Paper_Rolls"]),
    "Frame workshop": dict(kind="shop", sign="Frame", small=["Jars_Shelf", "Paper_Stack"], floor=["Splints_Bamboo", "Basket_Tall"], counter=["Lantern_Half", "Tools_Bench"], wall=["Tools_Wall"], over=["Lantern_Frames_Hung", "Lantern_Frames_Hung"],
                           work=["split", "lantern"], front=["Splints_Bamboo", "Basket_Tall"]),
    "Wick shop": dict(kind="shop", sign="Wick", small=["Jars_Shelf", "Candlesticks_Pair", "TeaPacket_Stack"], floor=["Jar_Oil", "Basket_Cotton"], counter=["Candlesticks_Pair", "Counter_Balance"], wall=["Wick_Bundles", "Wick_Bundles"], over=[],
                      work=["dip", "wick"], front=["Basket_Cotton", "Jar_Lidded"]),
    "Silk painter": dict(kind="shop", sign="Silk", small=["Bolts_Stack", "Brush_Bundles", "Jars_Shelf"], floor=["Bolts_Upright", "Paper_Rolls"], counter=["Bolt_Open_Flax", "Brush_Rack"], wall=["Hanging_Painting", "Hanging_Painting"], over=["Cloth_Wall_Ochre"],
                         work=["paint", "paint"], front=["Paper_Rolls", "Bench"]),
    "Paper cutter": dict(kind="shop", sign="Shears", small=["Paper_Stack", "Paper_Stack", "Jars_Shelf"], floor=["Paper_Rolls", "Paper_Reams"], counter=["Paper_Stack", "Fan_Folding"], wall=["Kites_Wall", "Hanging_Painting"], over=["Paper_Drying"],
                         work=["cut", "cut"], front=["Paper_Rolls", "Stool_Work"]),
    "Lamp oil merchant": dict(kind="shop", sign="Wick", small=["Jars_Shelf", "Lamp_Oil", "Lamp_Oil", "Lamp_Oil", "Jars_Shelf"], floor=["Jar_Oil", "Jar_Oil", "Jar_Lidded"], counter=["Lamp_Oil", "Counter_Balance", "Lamp_Oil"], wall=["Wick_Bundles"], over=[],
                              work=["decant", "wick"], front=["Jar_Oil", "Barrel"]),
    "Brush shop": dict(kind="shop", sign="Brush", small=["Brush_Bundles", "Writing_Set", "Brush_Rack", "Paper_Stack"], floor=["Scroll_Jar", "Splints_Bamboo"], counter=["Brush_Rack", "Writing_Set", "Brush_Bundles"], wall=["Hanging_Painting"], over=[],
                       work=["brushes", "write"], front=["Scroll_Jar", "Bench"]),
    "Ink merchant": dict(kind="shop", sign="Ink", small=["Writing_Set", "Jars_Shelf", "Paper_Stack", "Medicine_Jars"], floor=["Jar_Lidded", "Scroll_Jar"], counter=["Writing_Set", "Mortar", "Counter_Balance"], wall=["Hanging_Painting", "Tallies_Wall"], over=[],
                         work=["grind_ink", "write"], front=["Jar_Lidded", "Barrel"]),
    "Bookbinder": dict(kind="shop", sign="Book", small=["Ledger_Stack", "Scroll_Pile", "Ledger_Stack", "Paper_Stack"], floor=["Paper_Reams", "Paper_Rolls"], counter=["Ledger_Stack", "Ledger_Open"], wall=["Shelf_Wall"], over=["Paper_Drying"],
                       work=["bind", "write"], front=["Paper_Reams", "Bench"]),
    "Parasol shop": dict(kind="shop", sign="Parasol", small=["Paper_Stack", "Jars_Shelf"], floor=["Parasols_Closed", "Parasol_Open", "Parasol_Red"], counter=["Paper_Stack", "Brush_Bundles"], wall=["Fans_Wall"], over=["Parasols_Hung"],
                         work=["ribs", "split"], front=["Parasols_Closed", "Parasol_Open"]),
    "Fan shop": dict(kind="shop", sign="Fan", small=["Paper_Stack", "Fan_Folding", "Fan_Folding"], floor=["Splints_Bamboo", "Paper_Rolls"], counter=["Fan_Folding", "Fans_Round", "Fan_Folding"], wall=["Fans_Wall", "Fans_Wall"], over=[],
                     work=["cut", "paint"], front=["Paper_Rolls", "Bench"]),
    "Sword fittings": dict(kind="shop", sign="Guard", small=["Fittings_Tray", "Jars_Shelf", "Fittings_Tray"], floor=["Jar_Lidded", "Strongbox"], counter=["Fittings_Tray", "Counter_Balance"], wall=["Tools_Wall"], over=[],
                           work=["grind", "smith"], front=["Grindstone", "Bucket"]),
    "Physician": dict(kind="shop", sign="Gourd", small=["Medicine_Jars", "Jars_Shelf", "Mortar", "Medicine_Jars"], floor=["Jar_Pickle", "Basket_Lidded"], counter=["Medicine_Papers", "Mortar", "Medicine_Jars"], wall=["Hanging_Painting"], over=["Herb_Bundles", "Herb_Bundles"],
                      work=["consult", "pound"], front=["Tray_Tea", "Bench"], cabinet="Cabinet_Medicine"),
    "Incense shop": dict(kind="shop", sign="Incense", small=["Offering_Paper", "Jars_Shelf", "Candlesticks_Pair", "Medicine_Jars"], floor=["Basket_Lidded", "Paper_Rolls", "Jar_Lidded"], counter=["Incense_Burner", "Offering_Paper", "Candlesticks_Pair"], wall=["Wick_Bundles"], over=["Herb_Bundles"],
                         work=["roll_incense", "pound"], front=["Basket_Lidded", "Basket_Persimmon"]),
    "Tailor": dict(kind="shop", sign="Tailor", small=["Cloth_Folded", "Cloth_Folded_Flax", "Bolts_Stack"], floor=["Bolts_Upright", "Robe_Stand"], counter=["Bolt_Open_Indigo", "Cloth_Folded"], wall=["Pegs_Robes", "Yarn_Rack"], over=[],
                   work=["sew", "sew"], front=["Bench", "Basket_Cotton"]),
    "Sandal maker": dict(kind="shop", sign="Sandal", small=["Jars_Shelf", "Cloth_Folded_Flax"], floor=["Sandal_Rack", "Reed_Bundle"], counter=["Tools_Bench", "Cloth_Folded_Flax"], wall=["Rope_Hank", "Rope_Hank"], over=[], work=["cobble", "reed"], front=["Reed_Bundle", "Stool_Work"]),
    "Seal cutter": dict(kind="shop", sign="Seal", small=["Seal_Set", "Paper_Stack", "Jars_Shelf"], floor=["Strongbox", "Scroll_Jar"], counter=["Seal_Set", "Writing_Set"], wall=["Hanging_Painting"], over=[], work=["seal", "write"], front=["Bench", "Scroll_Jar"]),
    # offices
    "Broker": dict(kind="office", sign="Coin", small=["Ledger_Stack", "Scroll_Pile"], work=["desk", "deal"], wall=["Tallies_Wall", "Hanging_Painting"], floor=["Strongbox", "Scroll_Jar"], front=["Bench", "TeaChest_Full"]),
    "Exchange": dict(kind="office", sign="Coin", small=["Ledger_Stack", "Scroll_Pile"], work=["teller", "deal"], wall=["Tallies_Wall"], floor=["Strongbox", "Chest_Small"], front=["Bench"]),
    "Accountant": dict(kind="office", sign="Account", small=["Ledger_Stack", "Ledger_Stack", "Scroll_Pile"], work=["desk", "desk"], wall=["Hanging_Painting", "Tallies_Wall"], floor=["Scroll_Jar", "Strongbox"], front=["Bench"]),
    "Copyist": dict(kind="office", sign="Brush", small=["Paper_Stack", "Ledger_Stack", "Writing_Set"], work=["copy", "copy"], wall=["Hanging_Painting"], over=["Paper_Drying"], floor=["Paper_Rolls", "Scroll_Jar"], front=["Paper_Rolls", "Bench"]),
    "Registry": dict(kind="office", sign="Seal", small=["Ledger_Stack", "Scroll_Pile", "Ledger_Stack"], work=["teller", "desk"], wall=["Tallies_Wall", "Tallies_Wall"], floor=["Scroll_Jar", "Strongbox"], front=["Bench"]),
    "Archive": dict(kind="office", sign="Book", small=["Ledger_Stack", "Scroll_Pile"], work=["read", "copy"], wall=["Hanging_Map"], floor=["Scroll_Jar", "Chest_Small"], front=["Bench"], books=True),
    "Clerk's court": dict(kind="office", sign="Seal", small=["Ledger_Stack", "Scroll_Pile"], work=["petition", "desk"], wall=["Tallies_Wall", "Hanging_Painting"], floor=["Scroll_Jar"], front=["Bench"]),
    "Surveyor": dict(kind="office", sign="Survey", small=["Scroll_Pile", "Paper_Stack"], work=["survey", "desk"], wall=["Hanging_Map", "Hanging_Map"], floor=["Paper_Rolls", "Rope_Coil"], front=["Poles_Bamboo", "Bench"]),
    "Ship agent": dict(kind="office", sign="Ship", small=["Ledger_Stack", "Scroll_Pile"], work=["survey", "deal"], wall=["Hanging_Map", "Tallies_Wall"], floor=["Rope_Coil_Heavy", "Strongbox"], front=["Anchor", "Bench"]),
    "Freight office": dict(kind="office", sign="Scale", small=["Ledger_Stack", "Tally_Bundle", "Tally_Bundle"], work=["check_chest", "desk"], wall=["Tallies_Wall", "Hanging_Map"], floor=["TeaChest_Full", "Crate"], front=["TeaChest_Full", "Crate"]),
    "Tally workshop": dict(kind="office", sign="Tally", small=["Tally_Bundle", "Tally_Bundle", "Jars_Shelf"], work=["tally", "tally"], wall=["Tallies_Wall", "Tallies_Wall"], floor=["Splints_Bamboo", "Basket_Tall"], front=["Splints_Bamboo", "Bench"]),
    "Weigh house": dict(kind="office", sign="Scale", small=["Ledger_Stack", "Tally_Bundle"], work=["check_chest", "check_chest"], wall=["Tallies_Wall"], floor=["TeaChest_Full", "Sack_Full"], front=["TeaChest_Full", "Weights_Stone"]),
    "Bonded store": dict(kind="office", sign="Tally", small=["Ledger_Stack", "Tally_Bundle"], work=["check_chest", "desk"], wall=["Tallies_Wall"], floor=["TeaChest_Full", "Crate", "Barrel"], front=["Crate", "Barrel"]),
    "Paper store": dict(kind="office", sign="Paper", small=["Paper_Stack", "Paper_Stack", "Scroll_Pile"], work=["cut", "desk"], wall=["Kites_Wall", "Hanging_Painting"], over=["Paper_Drying"], floor=["Paper_Reams", "Paper_Rolls", "Paper_Reams"], front=["Paper_Reams", "Paper_Rolls"]),
    "Courier house": dict(kind="courier", sign="Courier", small=["Letters_Tied", "Letters_Tied", "Parcel_Sealed", "Scroll_Pile"], counter=["Letters_Tied", "Parcel_Sealed", "Abacus"], work=["sort_mail", "sort_mail_long"], wall=["Hanging_Map", "Raingear_Hooks"], floor=["Satchel", "Basket_Lidded", "Crate"], over=[], front=["Basket_Lidded", "Bench"]),
    # working sheds
    "Sail repair": dict(kind="shed", sign="Ship", small=["Cloth_Folded_Flax", "Jars_Shelf"], work=["sail"], wall=["Rope_Hank", "Rope_Hank"], over=["Sail_Hung"], floor=["Sail_Bolt", "Sail_Folded", "Rope_Coil"], front=["Sail_Folded", "Rope_Coil"]),
    "Rope shed": dict(kind="shed", sign="Rope", small=["Jars_Shelf"], work=["ropewalk"], wall=["Rope_Hank", "Rope_Hank"], over=[], floor=["Hemp_Bundle", "Rope_Coil_Heavy", "Rope_Coil"], front=["Rope_Coil_Heavy", "Hemp_Bundle"]),
    "Boatwright": dict(kind="shed", sign="Ship", small=["Jars_Shelf"], work=["boat_bench"], wall=["Tools_Wall", "Rope_Hank"], over=[], floor=["Planks_Stack", "Trestle"], front=["Planks_Stack", "Trestle"]),
    "Net loft": dict(kind="shed", sign="Net", small=["Jars_Shelf"], work=["net"], wall=["Net_Floats", "Rope_Hank"], over=["Net_Hung"], floor=["Net_Heap", "Basket_Round", "Rope_Coil"], front=["Net_Heap", "Crab_Pots"]),
    "Sling shed": dict(kind="shed", sign="Scale", small=["Tally_Bundle"], work=["check_chest", "break_bulk"], wall=["Rope_Hank", "Rope_Hank"], over=[], floor=["TeaChest_Full", "Crate", "Sack_Pile", "Barrel"], front=["TeaChest_Full"]),
    # households
    "Family home": dict(kind="home", craft=["mend", "spin"], front=["Bench", "Flowerpot"]),
    "Courtyard home": dict(kind="home", craft=["write", "mend"], front=["Flowerpot", "Bench"]),
    "Orchard house": dict(kind="home", craft=["fruit", "baskets"], front=["Basket_Persimmon", "Basket_Tall"]),
    "Weaver": dict(kind="home", craft=["loom", "loom"], front=["Basket_Cotton", "Spinning_Wheel"]),
    "Loom house": dict(kind="home", craft=["loom", "loom"], front=["Basket_Cotton", "Bench"]),
    "Silk workshop": dict(kind="home", craft=["silk", "loom"], front=["Tray_Empty", "Basket_Lidded"]),
    "Silk dyer": dict(kind="home", craft=["dye", "silk"], front=["Dye_Vat_Ochre", "Bucket"]),
    "Dyers' court": dict(kind="home", craft=["dye", "dye"], front=["Dye_Vat_Indigo", "Tub"]),
    "Reed weaver": dict(kind="home", craft=["reed", "reed"], front=["Reed_Bundle", "Basket_Stack"]),
    "Potter's home": dict(kind="home", craft=["throw", "throw"], front=["Jar_Lidded", "Jar_Pickle"]),
    "Guide's home": dict(kind="watch", craft=["mend", "guide"], front=["Bench", "Staffs_Leaning"]),
    "Keeper's house": dict(kind="watch", craft=["guide", "mend"], front=["Firewood", "Bench"]),
    "Watch cottage": dict(kind="watch", craft=["guard", "guard"], front=["Bench", "Firewood"]),
    "Tea shelter": dict(kind="shelter", sign="Teahouse", craft=["taste", "taste"], front=["Bench", "Jar_Water"]),
    # lodging and schools
    "Guesthouse": dict(kind="inn", sign="Inn", front=["Bench", "Flowerpot"]),
    "Pilgrim lodge": dict(kind="inn", sign="Inn", front=["Bench", "Staffs_Leaning"], pilgrim=True),
    "Courier lodging": dict(kind="inn", sign="Inn", front=["Bench", "Satchel"]),
    "Courier hostel": dict(kind="inn", sign="Inn", front=["Bench", "Basket_Lidded"]),
    "Training lodge": dict(kind="school", sign="Sword", front=["Staffs_Leaning", "Bench"]),
    "Sword school": dict(kind="school", sign="Sword", front=["Bench", "Staffs_Leaning"]),
}
for _a, _b in (("Tea seller", "Tea shop"), ("Tea roaster", "Tea shop"), ("Herb shop", "Physician"), ("Boot repair", "Sandal maker"), ("North sling shed", "Sling shed"), ("South sling shed", "Sling shed")):
    TRADES[_a] = dict(TRADES[_b])
TRADES["Boot repair"]["sign"] = "Boot"
TRADES["Tea room"] = dict(TRADES["Tea shop"], kind="eat", sign="Teahouse", work=["taste", "taste"], counter=["Tea_Set", "TeaCaddy_Row", "Plates_Stack"], front=["Bench", "Jar_Water"])
TRADES["Tea roaster"].update(work=["wither", "tea_pack"], floor=["TeaChest_Open", "Sack_Standing", "Basket_Tall"])


def trade(use: str) -> dict:
    return TRADES[use.replace("\u2019", "'")]


# -- furniture groups --------------------------------------------------------------------------------------------------------
ALIKE = {"Jars_Shelf": ["Jars_Shelf", "Jars_Squat", "Bottles_Shelf", "Boxes_Shelf"], "Cloth_Folded": ["Cloth_Folded", "Bolts_Shelf"], "Cloth_Folded_Flax": ["Cloth_Folded_Flax", "Bolts_Shelf"],
         "TeaPacket_Stack": ["TeaPacket_Stack", "Bundles_Shelf"], "Medicine_Jars": ["Medicine_Jars", "Jars_Squat", "Baskets_Shelf"], "Ledger_Stack": ["Ledger_Stack", "Ledger_Stack", "Boxes_Shelf"],
         "Offering_Paper": ["Offering_Paper", "Bundles_Shelf"], "Paper_Stack": ["Paper_Stack", "Bundles_Shelf"], "Tally_Bundle": ["Tally_Bundle", "Tally_Bundle", "Baskets_Shelf"], "Parcel_Sealed": ["Parcel_Sealed", "Bundles_Shelf"]}


def shelf(r: Room, goods, kind="Shelf_Tall", role="stock", sold=.12, name=None):
    k = K(name or kind, r.ceiling)
    goods = [r.rng.choice(ALIKE.get(g, [g])) for g in list(goods) * (2 if len(goods) < 3 else 1)]
    b = k.w(kind, role=role)
    tops = info(kind)["tops"]
    for i, t in enumerate(tops):
        room = (tops[i + 1][4] - t[4] - .06) if i + 1 < len(tops) else 9
        fit = [g for g in goods if info(g)["max"][2] <= room and info(g)["max"][1] - info(g)["min"][1] <= t[3] - t[1] + .14]
        if fit:
            k.fill(b, r.rng.sample(fit, len(fit)), r.rng, i, chance=1 - sold)
    return k


def heavy(r: Room, goods, small):
    """Staging in a store: big things low, light things high."""
    k = K("Shelf_Heavy", r.ceiling)
    b = k.w("Shelf_Heavy", role="cargo")
    for i, lim in enumerate((.68, .68)):
        fit = [g for g in goods if info(g)["max"][2] < lim and info(g)["max"][1] - info(g)["min"][1] < .66 and not info(g).get("flat")]
        k.fill(b, r.rng.sample(fit, len(fit)) if fit else small, r.rng, i, gap=.06, chance=.85)
    k.fill(b, [r.rng.choice(ALIKE.get(g, [g])) for g in list(small) * 2], r.rng, 2, gap=.08, chance=.8)
    return k


def stack(r: Room, prop="TeaChest_Full", n=5, role="cargo"):
    """Chests against a wall, two or three wide, the top course one short."""
    k = K(f"stack {prop}", r.ceiling)
    lo, hi = info(prop)["min"], info(prop)["max"]
    w = hi[0] - lo[0] + .04
    wide = max(1, (n + 1) // 2)
    ids = [k.w(prop, (i - (wide - 1) / 2) * w, yaw=r.rng.uniform(-2, 2), gap=.05, role=role) for i in range(wide)]
    if info(prop)["tops"]:
        for i in range(n - wide):
            k.on(ids[i], prop, r.rng.uniform(-.03, .03), r.rng.uniform(-.02, .02), r.rng.uniform(-4, 4))
    return k


def table(r: Room, prop="Table_Square", seats="Stool_Square", n=4, top=(), role="service"):
    """Table with its seats: one is always pushed back at an angle."""
    k = K(f"table {prop}", r.ceiling)
    t = k.f(prop, 0, 0, role=role)
    hx, hy = info(prop)["max"][0], info(prop)["max"][1]
    d = {"Bench": .33, "Bench_Long": .36}.get(seats, .3)
    out = r.rng.randrange(max(1, n))
    spots = [(0, -hy - d, 180), (0, hy + d, 0), (-hx - d, 0, 270), (hx + d, 0, 90)][:n]
    for i, (x, y, a) in enumerate(spots):
        pull = .17 if i == out else .02
        s = 1 if x + y > 0 else -1
        k.f(seats, x + (s * pull if x else r.rng.uniform(-.05, .05)), y + (s * pull if y else r.rng.uniform(-.05, .05)), a + (r.rng.uniform(8, 20) if i == out else r.rng.uniform(-4, 4)), role="seating")
    for p, u, v, a in top:
        k.on(t, p, u, v, a)
    return k


def lamp_floor(r):
    k = K("floor lamp", r.ceiling)
    k.w("Lamp_Floor", gap=.12)
    return k


def single(r, prop, role=None, gap=.03, yaw=0.0):
    k = K(prop, r.ceiling)
    k.w(prop, gap=gap, yaw=yaw, role=role)
    return k


def on_wall(r, prop, z=1.9, role=None):
    k = K(prop, r.ceiling)
    k.hang(prop, 0, z, role)
    return k


HANG_Z = {"Hanging_Painting": 2.05, "Hanging_Map": 1.95, "Tallies_Wall": 1.95, "Tools_Wall": 1.95, "Yarn_Rack": 1.85, "Wick_Bundles": 1.8, "Rope_Hank": 1.8, "Net_Floats": 1.9, "Pegs_Robes": 1.75,
          "Pegs_One": 1.75, "Pegs_Practice": 1.75, "Fans_Wall": 2.1, "Kites_Wall": 2.2, "Raingear_Hooks": 1.8, "Wok_Hung": 1.75, "Shelf_Wall": 1.55}  # height of each wall piece's own origin


def wall_piece(r: Room, prop, small=("Jars_Shelf",), role=None):
    k = K(prop, r.ceiling)
    i = k.hang(prop, 0, HANG_Z[prop], role)
    if prop == "Shelf_Wall":
        k.fill(i, [s for s in small if info(s)["max"][1] - info(s)["min"][1] < .2] or ["Jars_Shelf"], r.rng, 0)
    return k


def overhead(r: Room, prop, z=None):
    """Hung on two cords well above head height."""
    k = K(prop, r.ceiling)
    lo, hi = info(prop)["min"], info(prop)["max"]
    low = 2.05 if r.ceiling > 3.0 else 1.95
    z = z or min(r.ceiling - .12, low - lo[2])
    cords = {"Parasols_Hung": (-.75, .1, .95)}.get(prop, (-(hi[0] - lo[0]) * .36, (hi[0] - lo[0]) * .36))
    k.drop(prop, 0, 0, z, cords=cords)
    return k


# -- jobs. Each returns ("wall"|"free", cluster). The first word of the docstring is the trade it belongs to. ------------------------
def j_taste(r, T):
    """Tea tasting: pot on the tray, one cup turned down, a stool pushed back."""
    pick = r.rng.random() < .5
    return "free", table(r, "Table_Tea", "Stool_Drum" if pick else "Stool_Square", 3, [("Tea_Set", 0, .02, 0)])


def j_tea_pack(r, T):
    k = K("tea packing", r.ceiling)
    t = k.w("Table_Long", role="workstation")
    k.on(t, "Counter_Balance", -.52, 0, 0)
    k.on(t, "TeaPacket_Stack", .1, .08, 4)
    k.on(t, "Paper_Stack", .55, .0, -6)
    k.f("TeaChest_Open", -1.35, -.38, 8, role="materials")
    k.f("Stool_Work", .1, -.95, 20)
    return "wall", k


def j_wither(r, T):
    k = K("withering rack", r.ceiling)
    b = k.w("Rack_Drying", role="workstation")
    for t in (0, 1):
        k.on(b, "Tray_Tea", -.5, 0, 20 * t, t, role="materials" if t else None)
        k.on(b, "Tray_Tea" if t == 0 else "Tray_Empty", .48, 0, 40, t)
    k.f("Basket_Tall", 1.55, -.45, 0)
    return "wall", k


def j_unpack(r, T):
    k = K("unpacking porcelain", r.ceiling)
    t = k.w("Table_Long", role="workstation")
    k.on(t, "Bowls_Stack", -.5, .05, 3)
    k.on(t, "Plates_Stack", .15, .08, -4)
    k.on(t, "Vase_Bottle", .68, .05, 0)
    k.f("Crate_Porcelain", .35, -1.05, 6, role="materials")
    k.f("Stool_Work", -.4, -.95, 0)
    return "wall", k


def j_unpack_low(r, T):
    k = K("crate on a mat", r.ceiling)
    k.f("Crate_Porcelain", 0, .0, 4, role="workstation")
    m = k.f("Table_Low", 1.05, .0, 92, role="materials")
    k.on(m, "Bowls_Stack", -.08, .02, 0)
    k.f("Cushion", .55, -.72, 0)
    return "free", k


def j_dye(r, T):
    k = K("dye vats", r.ceiling)
    a = r.rng.random() < .5
    k.w("Dye_Vat_Indigo", -.68, r.rng.uniform(-8, 8), gap=.08, role="workstation")
    k.w("Dye_Vat_Ochre" if a else "Dye_Vat_Indigo", .68, r.rng.uniform(-8, 8), gap=.08)
    k.f("Basket_Round", 1.65, -.42, 0, role="materials")
    k.f("Bucket", -.02, -1.35, 30)
    return "wall", k


def j_fold(r, T):
    k = K("folding table", r.ceiling)
    t = k.w("Table_Long", role="workstation")
    k.on(t, "Bolt_Open_Indigo", -.25, .02, 0)
    k.on(t, "Cloth_Folded", .52, .02, 5, role="materials")
    k.f("Basket_Cotton", 1.28, -.4, 0)
    k.f("Stool_Square", -.3, -1.2, 12)
    return "wall", k


def meal_top(r):
    return [("Bowls_Served", -.1, -.2, 0), ("Bowls_Served", .12, .22, 180), ("Chopstick_Jar", -.32, .28, 0)]


def j_meal(r, T):
    return "free", table(r, "Table_Square", "Bench", 4 if r.d > 4.4 else 2, meal_top(r) if r.rng.random() < .7 else [("Cups_Two", 0, 0, 20), ("Chopstick_Jar", .3, .3, 0)])


def j_meal_round(r, T):
    return "free", table(r, "Table_Tea", "Stool_Square", 4, [("Plates_Stack", -.05, .18, 0), ("Cups_Two", .02, -.2, 15)])


def j_noodle(r, T):
    k = K("noodle bench", r.ceiling)
    t = k.w("Table_Long", role="workstation")
    k.on(t, "Noodle_Board", -.3, 0, 0)
    k.on(t, "Bowls_Stack", .52, .08, 0, role="materials")
    return "wall", k


def j_cake(r, T):
    k = K("cake bench", r.ceiling)
    t = k.w("Table_Long", role="workstation")
    k.on(t, "Steamer_Open", -.5, 0, 0)
    k.on(t, "Dumpling_Tray", .42, 0, 0, role="materials")
    return "wall", k


def j_measure(r, T):
    k = K("measuring floor", r.ceiling)
    k.f("Sack_Standing", -.55, .28, 10, role="materials")
    k.f("Sack_Standing", -.62, -.35, 60)
    t = k.f("Table_Low", .35, 0, 90, role="workstation")
    k.on(t, "Grain_Measures", 0, .02, 0)
    k.f("Stool_Work", 1.0, .1, 0)
    return "free", k


def j_sacks(r, T):
    k = K("sack pile", r.ceiling)
    k.w("Sack_Pile", role="materials")
    k.f("Sack_Standing", 1.18, -.5, 10)
    k.f("Sack_Patched", -1.35, -.45, 80)
    return "wall", k


def j_lantern(r, T):
    k = K("papering bench", r.ceiling)
    t = k.w("Table_Work", role="workstation")
    k.on(t, "Lantern_Half", -.15, -.02, 0, top=0)
    k.on(t, "Brush_Bundles", .56, .14, 0, top=0)
    k.on(t, "Paper_Stack", -.2, .02, 0, top=1, role="materials")
    k.f("Stool_Work", -.1, -1.0, 15)
    k.f("Splints_Bamboo", 1.18, -.34, 0)
    return "wall", k


def j_split(r, T):
    k = K("splitting horse", r.ceiling)
    k.f("Splint_Bench", 0, 0, 0, role="workstation")
    k.f("Splints_Bamboo", -1.15, .3, 0, role="materials")
    k.f("Stool_Work", .1, -.62, 0)
    return "free", k


def j_dip(r, T):
    k = K("dipping rack", r.ceiling)
    k.w("Wick_Rack", gap=.1, role="workstation")
    k.f("Basket_Cotton", 1.05, -.45, 0, role="materials")
    k.f("Brazier", -1.12, -.5, 0)
    return "wall", k


def j_wick(r, T):
    k = K("wick bench", r.ceiling)
    t = k.w("Table_Long", role="workstation")
    k.on(t, "Counter_Balance", .5, 0, 0)
    k.on(t, "TeaPacket_Stack", -.1, .05, 0)
    k.f("Basket_Cotton", -.35, -.85, 0, role="materials")
    k.f("Stool_Square", .45, -.95, 10)
    return "wall", k


def j_paint(r, T):
    k = K("silk stretcher", r.ceiling)
    k.f("Silk_Stretcher", 0, 0, 0, role="workstation")
    s = k.f("Stool_Square", .1, -.85, 12)
    k.f("Basket_Lidded" if r.rng.random() < .4 else "Scroll_Jar", .95, .1, 0, role="materials")
    if r.rng.random() < .5:
        k.on(s, "Cloth_Folded_Flax", 0, 0, 10)
    return "free", k


def j_cut(r, T):
    k = K("cutting table", r.ceiling)
    k.f("Paper_Vat", 0, 0, 0, role="workstation")
    k.f("Stool_Square", -.2, .78, 0)
    k.f("Paper_Rolls", 1.12, .15, 0, role="materials")
    return "free", k


def j_decant(r, T):
    k = K("oil jars", r.ceiling)
    for i in range(3):
        k.w("Jar_Oil", -.72 + i * .72, i * 50, gap=.05, role="materials" if i else "workstation")
    k.f("Stool_Work", -.36, -1.0, 0)
    k.f("Bucket", .4, -.98, 40)
    return "wall", k


def j_brushes(r, T):
    k = K("brush bench", r.ceiling)
    t = k.w("Table_Work", role="workstation")
    k.on(t, "Brush_Bundles", -.42, .1, 0, top=0, role="materials")
    k.on(t, "Brush_Rack", .32, .12, 0, top=0)
    k.on(t, "Paper_Stack", 0, 0, 0, top=1)
    k.f("Stool_Square", .1, -1.0, 8)
    return "wall", k


def j_write(r, T):
    k = K("writing desk", r.ceiling)
    t = k.w("Desk", gap=.75, yaw=180, role="desk")
    k.on(t, "Writing_Set", .42, .02, 0)
    k.on(t, "Ledger_Open" if r.rng.random() < .5 else "Scroll_Open", -.08, -.02, 0, role="records")
    k.w("Chair_Yoke", 0, 0, gap=.08)
    return "wall", k


def j_grind_ink(r, T):
    k = K("ink grinding", r.ceiling)
    t = k.w("Table_Work", role="workstation")
    k.on(t, "Mortar", -.45, 0, 0, top=0)
    k.on(t, "Writing_Set", .1, .02, 0, top=0)
    k.on(t, "Medicine_Jars", 0, .05, 0, top=1, role="materials")
    k.f("Stool_Work", -.3, -1.0, 0)
    return "wall", k


def j_bind(r, T):
    k = K("book press", r.ceiling)
    t = k.w("Table_Work", role="workstation")
    k.on(t, "Book_Press", -.38, 0, 0, top=0)
    k.on(t, "Ledger_Stack", .3, .1, 10, top=0)
    k.on(t, "Paper_Stack", 0, 0, 4, top=1, role="materials")
    k.f("Stool_Square", .35, -.98, 0)
    return "wall", k


def j_ribs(r, T):
    k = K("parasol ribs", r.ceiling)
    k.f("Parasol_Frame", 0, 0, 0, role="workstation")
    k.f("Stool_Work", .0, -.82, 0)
    k.f("Splints_Bamboo", -.95, .15, 0, role="materials")
    return "free", k


def j_grind(r, T):
    k = K("grindstone", r.ceiling)
    k.f("Grindstone", 0, 0, 0, role="workstation")
    k.f("Stool_Work", .1, -.72, 0)
    k.f("Bucket", -.55, .1, 20, role="materials")
    return "free", k


def j_smith(r, T):
    k = K("fitting bench", r.ceiling)
    t = k.w("Table_Work", role="workstation")
    k.on(t, "Fittings_Tray", -.35, .0, 0, top=0, role="materials")
    k.on(t, "Tools_Bench", .4, .0, 0, top=0)
    k.f("Anvil_Small", 1.25, -.5, 0)
    k.f("Stool_Work", -.2, -1.0, 0)
    return "wall", k


def j_consult(r, T):
    k = K("consultation", r.ceiling)
    t = k.f("Table_Tea", 0, 0, 0, role="workstation")
    k.on(t, "Writing_Set", .1, .15, 0)
    k.on(t, "Cloth_Folded_Flax", -.1, -.15, 0)              # wrist rest for the pulse
    k.f("Stool_Drum", 0, -.78, 0)
    k.f("Chair_Yoke", 0, .8, 0)
    return "free", k


def j_pound(r, T):
    k = K("pounding bench", r.ceiling)
    t = k.w("Table_Work", role="workstation")
    k.on(t, "Mortar", -.4, -.02, 0, top=0)
    k.on(t, "Medicine_Papers", .3, 0, 0, top=0, role="materials")
    k.on(t, "Medicine_Jars", 0, .05, 0, top=1)
    k.f("Stool_Work", -.2, -1.0, 0)
    return "wall", k


def j_roll_incense(r, T):
    k = K("incense rolling", r.ceiling)
    t = k.w("Table_Long", role="workstation")
    k.on(t, "Mortar", -.6, .02, 0)
    k.on(t, "Offering_Paper", .55, .02, 0, role="materials")
    k.on(t, "Medicine_Papers", 0, 0, 0)
    k.f("Stool_Square", 0, -1.0, 5)
    return "wall", k


def j_sew(r, T):
    k = K("cutting cloth", r.ceiling)
    t = k.f("Table_Long", 0, 0, 0, role="workstation")
    k.on(t, "Shears_Cloth", -.28, .0, 0)
    k.on(t, "Cloth_Folded", .55, .02, 0, role="materials")
    k.f("Stool_Square", -.2, .72, 10)
    k.f("Robe_Stand", 1.75, .1, 90)
    return "free", k


def j_cobble(r, T):
    k = K("last and awl", r.ceiling)
    k.f("Cobbler_Bench", 0, 0, 0, role="workstation")
    k.f("Stool_Work", -.05, -.72, 0)
    k.f("Basket_Round", .98, .05, 0, role="materials")
    return "free", k


def j_reed(r, T):
    k = K("reed mat", r.ceiling)
    k.f("Reed_Weaving", 0, 0, 0, role="workstation")
    k.f("Cushion", -.1, -.78, 0)
    k.f("Reed_Bundle", -1.32, .0, 0, role="materials")
    return "free", k


def j_seal(r, T):
    k = K("seal bench", r.ceiling)
    t = k.w("Desk", gap=.75, yaw=180, role="desk")
    k.on(t, "Seal_Set", -.1, .05, 0, role="records")
    k.on(t, "Lamp_Oil", -.55, .18, 0)
    k.on(t, "Writing_Set", .4, 0, 0)
    k.w("Stool_Square", 0, 0, gap=.2)
    return "wall", k


# office jobs
def j_desk(r, T):
    k = K("accounts desk", r.ceiling)
    t = k.w("Desk", gap=.75, yaw=180, role="desk")
    k.on(t, "Ledger_Open", .0, -.04, 0, role="records")
    k.on(t, "Abacus", .44, -.05, 5)
    k.on(t, "Ledger_Stack", -.5, .08, 10)
    k.w("Chair_Yoke", 0, 0, gap=.08)
    return "wall", k


def j_deal(r, T):
    k = K("terms over tea", r.ceiling)
    t = k.w("Table_Side", role="desk")
    k.on(t, "Tea_Set", 0, 0, 0)
    k.w("Chair_Elder", -.68, 0)
    k.w("Chair_Elder", .68, 0)
    k.hang("Hanging_Painting", 0, 2.35)
    k.name = "terms over tea"
    return "wall", k


def j_teller(r, T):
    k = K("teller", r.ceiling)
    t = k.f("Counter_Teller", 0, 0, 0, role="desk")
    k.on(t, "Abacus", .3, .06, 0)
    k.on(t, "Ledger_Open", -.35, .06, 0, role="records")
    k.f("Stool_Square", .1, .78, 0)
    return "free", k


def j_copy(r, T):
    k = K("copy table", r.ceiling)
    t = k.f("Table_Long", 0, 0, 0, role="desk")
    k.on(t, "Scroll_Open", -.42, .0, 0, role="records")
    k.on(t, "Writing_Set", .1, .0, 0)
    k.on(t, "Paper_Stack", .62, .0, 3)
    k.f("Stool_Square", -.35, .7, 0)
    k.f("Stool_Square", .45, .72, 14)
    return "free", k


def j_read(r, T):
    k = K("reading table", r.ceiling)
    t = k.f("Table_Square", 0, 0, 0, role="desk")
    k.on(t, "Scroll_Pile", -.24, .16, 0, role="records")
    k.on(t, "Ledger_Open", .12, -.12, 0)
    k.on(t, "Lamp_Oil", .34, .34, 0)
    k.f("Chair_Yoke", .05, -.86, 180)
    return "free", k


def j_petition(r, T):
    k = K("petition table", r.ceiling)
    t = k.f("Desk", 0, 0, 0, role="desk")
    k.on(t, "Seal_Set", .42, .02, 0)
    k.on(t, "Scroll_Open", -.1, .02, 0, role="records")
    k.f("Chair_Elder", 0, .78, 0)
    k.f("Stool_Square", -.35, -.85, 0)
    k.f("Stool_Square", .4, -.95, 20)
    return "free", k


def j_survey(r, T):
    k = K("chart table", r.ceiling)
    t = k.f("Table_Square", 0, 0, 0, role="desk")
    k.on(t, "Scroll_Open", 0, .05, 0, role="records")
    k.on(t, "Writing_Set", .1, -.28, 0)
    k.f("Stool_Square", -.8, .1, 0)
    k.f("Stool_Square", .1, .85, 15)
    k.f("Paper_Rolls", .85, .42, 0)
    return "free", k


def j_check_chest(r, T):
    """The chest on the trestle: lid off, tally against it, the next one waiting."""
    k = K("opened consignment", r.ceiling)
    p = k.f("Pallet_Freight", 0, 0, 0, role="desk" if T.get("kind") == "office" else "workstation")
    k.on(p, "TeaChest_Open", -.33, .08, 5)
    c = k.on(p, "TeaChest_Full", .4, .1, -4)
    k.on(c, "Ledger_Open", 0, 0, 0, role="records")
    k.f("Stool_Work", -.4, -.95, 0)
    return "free", k


def j_break_bulk(r, T):
    k = K("breaking bulk", r.ceiling)
    p = k.f("Pallet_Freight", 0, 0, 0, role="workstation")
    k.on(p, "TeaChest_Full", -.36, .1, 0)
    k.on(p, "TeaChest_Tipped", .38, .1, 0)
    k.f("TeaChest_Nested", 1.25, .1, 0, role="materials")
    k.f("Rope_Coil", -1.35, -.1, 0)
    return "free", k


def j_tally(r, T):
    k = K("tally cutting", r.ceiling)
    t = k.w("Table_Work", role="desk")
    k.on(t, "Tally_Bundle", -.5, .05, 12, top=0, role="records")
    k.on(t, "Tools_Bench", .15, 0, 0, top=0)
    k.on(t, "Tally_Bundle", -.2, 0, 80, top=1)
    k.f("Stool_Work", .1, -1.0, 0)
    return "wall", k


def j_sort_mail(r, T):
    k = K("sorting mail", r.ceiling)
    k.w("Rack_Pigeon", role="records")
    t = k.f("Table_Side", -1.05, -.35, 0, role="desk")
    k.on(t, "Letters_Tied", 0, 0, 10)
    k.f("Satchel", .95, -.45, 15)
    k.f("Stool_Square", -.3, -1.05, 5)
    return "wall", k


def j_sort_mail_long(r, T):
    k = K("sorting mail, long table", r.ceiling)
    t = k.f("Table_Long", 0, 0, 0, role="desk")
    k.on(t, "Letters_Tied", -.55, .05, 8, role="records")
    k.on(t, "Letters_Tied", -.25, .02, -12)
    k.on(t, "Parcel_Sealed", .5, .02, 4)
    k.f("Satchel", .2, -.72, 0)
    k.f("Stool_Square", -.35, .75, 0)
    return "free", k


# shed jobs
def j_sail(r, T):
    k = K("sail bench", r.ceiling)
    k.f("Sail_Bench", 0, 0, 0, role="workstation")
    k.f("Stool_Work", .5, -.95, 0)
    k.f("Sail_Bolt", -.3, .82, 0, role="materials")
    return "free", k


def j_ropewalk(r, T):
    k = K("rope walk", r.ceiling)
    k.f("Rope_Jack", -1.6, 0, 0, role="workstation")
    k.f("Rope_Top", 1.35, 0, 0)
    k.f("Hemp_Bundle", -1.7, .95, 0, role="materials")
    return "free", k


def j_boat_bench(r, T):
    k = K("shipwright's bench", r.ceiling)
    t = k.w("Table_Work", role="workstation")
    k.on(t, "Tools_Bench", .1, 0, 0, top=0)
    k.hang("Tools_Wall", 0, 2.05)
    k.f("Trestle", .3, -1.45, 0)
    k.f("Bucket", -1.15, -.4, 0, role="materials")
    return "wall", k


def j_net(r, T):
    k = K("net mending", r.ceiling)
    k.f("Net_Heap", 0, 0, 0, role="workstation")
    k.f("Stool_Work", -.3, -.75, 0)
    k.f("Basket_Round", 1.1, .1, 0, role="materials")
    return "free", k


# household jobs
def j_loom(r, T):
    k = K("loom", r.ceiling)
    k.f("Loom", 0, 0, 0, role="dailyUse")
    k.f("Basket_Cotton", -1.12, -.75, 0)
    return "free", k


def j_spin(r, T):
    k = K("spinning", r.ceiling)
    k.f("Spinning_Wheel", 0, 0, 0, role="dailyUse")
    k.f("Stool_Work", .55, -.52, 0)
    k.f("Basket_Cotton", -.35, -.62, 0)
    return "free", k


def j_mend(r, T):
    k = K("mending", r.ceiling)
    t = k.f("Table_Low", 0, 0, 0, role="dailyUse")
    k.on(t, "Cloth_Patched", 0, 0, 6)
    k.f("Cushion", -.1, -.62, 0)
    k.f("Cushion", .1, .62, 0)
    k.f("Basket_Cotton", .88, .0, 0)
    return "free", k


def j_fruit(r, T):
    k = K("slicing fruit", r.ceiling)
    t = k.f("Table_Low", 0, 0, 0, role="dailyUse")
    k.on(t, "Tray_Persimmon", 0, 0, 0)
    k.f("Basket_Persimmon", .85, .05, 0)
    k.f("Cushion", -.1, -.66, 0)
    k.f("Stool_Work", .35, .72, 0)
    return "free", k


def j_baskets(r, T):
    k = K("harvest baskets", r.ceiling)
    k.w("Basket_Stack", -.6, role="dailyUse")
    k.w("Basket_Tall", .15)
    k.w("Basket_Greens", .88)
    return "wall", k


def j_silk(r, T):
    k = K("silk trays", r.ceiling)
    b = k.w("Rack_Drying", role="dailyUse")
    for t in (0, 1):
        for x in (-.5, .48):
            k.on(b, "Tray_Tea" if (t, x) != (1, .48) else "Tray_Empty", x, 0, 30 * t, t)
    k.f("Spinning_Wheel", .1, -1.25, 0)
    return "wall", k


def j_throw(r, T):
    k = K("potter's wheel", r.ceiling)
    k.f("Potter_Wheel", 0, 0, 0, role="dailyUse")
    k.f("Stool_Work", 0, -.72, 0)
    k.f("Bucket", -.75, .05, 0)
    k.f("Tub", .92, .1, 0)
    return "free", k


def j_guide(r, T):
    k = K("route table", r.ceiling)
    t = k.w("Table_Long", role="desk")
    k.on(t, "Scroll_Open", -.3, 0, 0, role="records")
    k.on(t, "Lamp_Oil", .4, .1, 0)
    k.on(t, "Tally_Bundle", .65, 0, 70)
    k.f("Bench", -.1, -.88, 4)
    k.hang("Hanging_Map", 0, 2.1)
    return "wall", k


def j_guard(r, T):
    k = K("watch table", r.ceiling)
    t = k.f("Table_Square", 0, 0, 0, role="desk")
    k.on(t, "Lamp_Oil", .28, .28, 0)
    k.on(t, "Scroll_Open", -.05, -.12, 0, role="records")
    k.on(t, "Cups_Two", -.1, .28, 0)
    s = k.f("Bench", 0, .86, 0)
    k.on(s, "Coat_On_Seat", .22, .02, 180)
    k.f("Stool_Square", .1, -.86, 15)
    return "free", k


JOBS = {n[2:]: f for n, f in list(globals().items()) if n.startswith("j_")}


def job(r: Room, T: dict, names, near=None, count=1):
    """Do the first `count` jobs that the room can hold."""
    done = 0
    for n in names:
        if done >= count:
            break
        how, k = JOBS[n](r, T)
        ok = r.wall(k, near=near or r.light()) if how == "wall" else r.free(k, near=near)
        if not ok and how == "wall" and not any(p["kind"] == "wall" for p in k.parts):
            my = min(p["y"] for p in k.parts) / 2                 # no wall long enough: the same bench stands in the room
            for p in k.parts:
                p["y"] -= my
            ok = r.free(k, clear=.35)
        done += bool(ok)
    return done


SIGNS_OF = {"dye": ("Yarn_Rack", "Cloth_Wall_Indigo", "Dye_Vat_Indigo", "Basket_Cotton"), "loom": ("Yarn_Rack", "Warp_Frame", "Spinning_Wheel", "Basket_Cotton"), "silk": ("Yarn_Rack", "Cloth_Wall_Ochre", "Basket_Lidded"),
            "reed": ("Reed_Bundle", "Basket_Stack", "Rope_Hank"), "throw": ("Jar_Pickle", "Jar_Lidded", "Jar_Water"), "fruit": ("Basket_Persimmon", "Basket_Tall", "Ladder"), "baskets": ("Basket_Stack", "Basket_Greens"),
            "mend": ("Rack_Clothes", "Basket_Cotton"), "spin": ("Yarn_Rack", "Basket_Cotton"), "write": ("Hanging_Painting", "Scroll_Jar")}


def evidence(r: Room, craft, n=2):
    """What the household lives by must show even when the big tool stands in another room."""
    for p in SIGNS_OF.get(craft, ())[:n + 1]:
        if p in HANG_Z:
            r.wall(wall_piece(r, p), near=r.light())
        elif info(p)["mount"] == "hang":
            r.free(overhead(r, p), clear=0, yaws=(0, 90), near=r.light())
        else:
            r.wall(single(r, p, gap=0 if info(p)["mount"] == "lean" else .03), near=r.light())


def rugged(r: Room, k: K, u=0.0, v=0.0, which=None):
    """The same cluster standing on a floor cloth."""
    k.f(which or r.rng.choice(("Rug_Indigo", "Rug_Flax")), u, v, r.rng.uniform(-3, 3))
    return k


def top_up(r: Room, target: float, extras):
    """Second pass: keep adding whole jobs and stock until the floor is used as hard as the trade needs."""
    q = list(extras)
    r.rng.shuffle(q)
    n = 0
    while q and r.fill_ratio() < target and n < 24:
        e = q.pop(0)
        n += 1
        if isinstance(e, str):
            if e in JOBS:
                how, k = JOBS[e](r, trade(r.lot["use"]))
                ok = r.wall(k, near=r.mid()) if how == "wall" else r.free(k)
            elif e in HANG_Z:
                ok = r.wall(wall_piece(r, e), near=r.mid())
            else:
                ok = r.wall(single(r, e), near=r.mid(), corner=.6)
        else:
            how, k = e
            ok = r.wall(k, near=r.mid()) if how == "wall" else r.free(k)
        if not ok:
            r.fails.pop()


# -- rooms -----------------------------------------------------------------------------------------------------------------------------
def on_counters(r: Room, T: dict, counters):
    """Goods on the built-in counter. The keeper keeps an elbow's width free where money changes hands."""
    from tools.shuangjin.dressing.compose import Item, box_of
    goods = T.get("counter") or T.get("small", [])
    for c in counters:
        if c["room"] != r.id:
            continue
        a, b = c["from"], c["to"]
        L = math.dist(a, b)
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        face = {"S": 0.0, "W": 90.0, "N": 180.0, "E": 270.0}[c["faces"]]
        t, i = .18, r.rng.randrange(len(goods)) if L < 2 else 0
        first = True
        while i < 12 and t < L - .15:
            p = goods[i % len(goods)]
            lo, hi = box_of(p)
            w = hi[0] - lo[0]
            if t + w > L - .12:
                break
            m = t + w / 2 - (lo[0] + hi[0]) / 2 * 1
            y = -(lo[1] + hi[1]) / 2
            sn, cs = math.sin(math.radians(face)), math.cos(math.radians(face))
            depth = 0.0 if info(p).get("drape") else y
            it = Item(p, a[0] + d[0] * m + depth * sn * 1.0, a[1] + d[1] * m - depth * cs * 1.0, r.floor + c["top"], face + r.rng.uniform(-3, 3), None, "service" if first else None, "counter", 1.0, "counter")
            r.items.append(it)
            first = False
            t += w + (.12 if i % 2 else .42)
            i += 1


def counter_mid(r, counters):
    c = [c for c in counters if c["room"] == r.id]
    return ((c[0]["from"][0] + c[0]["to"][0]) / 2, (c[0]["from"][1] + c[0]["to"][1]) / 2) if c else r.light()


def shop(r: Room, T: dict, counters=(), front=True):
    on_counters(r, T, counters)
    if front and not any(c["room"] == r.id for c in counters):
        k = K("counter", r.ceiling)
        b = k.f("Counter_Shop", 0, 0, 0, role="counter")
        k.fill(b, T["counter"], r.rng, 0, gap=.12, role=None)
        r.free(k, near=r.light(), yaws=(0, 180, 90, 270))
    for p in T.get("over", [])[:2]:
        r.first((r.free, overhead(r, p), dict(yaws=(0, 90), clear=0)))
    if T.get("cabinet"):
        r.wall(single(r, T["cabinet"], role="stock"), away=r.door())
    r.wall(shelf(r, T["small"]), away=r.door())
    r.wall(lamp_floor(r), near=counter_mid(r, counters), corner=0)          # behind the counter, so the shop has one dim source of its own
    if T["kind"] == "eat":
        n = 0
        for i in range(4):
            n += job(r, T, [T["work"][i % 2]])
        r.fails.clear() if n else None
    else:
        job(r, T, T["work"], count=1)
    r.wall(shelf(r, T["small"], r.rng.choice(("Shelf_Tall", "Shelf_Low"))), near=r.mid())
    for p in T["floor"][:3]:
        r.wall(single(r, p, role="stock"), corner=1.5, near=r.mid())
    for p in T["wall"]:
        r.wall(wall_piece(r, p, T["small"]), near=r.mid())
    top_up(r, .4, [("wall", shelf(r, T["small"], "Shelf_Low")), ("wall", shelf(r, T["small"])), ("free", island(r, T)), ("wall", waiting(r)), *T["floor"], *T["floor"], *T["work"][1:], "Bench"])
    r.first((r.wall, single(r, "Broom"), dict(corner=2.0)), (r.wall, single(r, "Stool_Square"), {}))


def island(r: Room, T: dict):
    """Low display table in the middle of the shop floor with goods a customer may handle."""
    k = K("display table", r.ceiling)
    t = k.f("Table_Long", 0, 0, 0, role="stock")
    k.fill(t, [g for g in T["counter"] + T["small"] if not info(g).get("drape")], r.rng, 0, gap=.08)
    for s in (-.45, .45):
        if T["floor"] and r.rng.random() < .6:
            k.f(T["floor"][0] if info(T["floor"][0])["max"][0] < .5 and info(T["floor"][0])["max"][2] < .9 and info(T["floor"][0])["max"][1] < .4 else "Basket_Lidded", s * 2.9, 0, 0)
    return k


def waiting(r: Room):
    """Somewhere to sit while the parcel is tied."""
    k = K("waiting bench", r.ceiling)
    b = k.w("Bench")
    if r.rng.random() < .5:
        k.on(b, r.rng.choice(("Hat_Straw", "Cups_Two", "Cloth_Folded_Flax")), .25, 0, 12)
    return k


def workshop(r: Room, T: dict, L: dict):
    big = r.w * r.d
    if T["kind"] == "shed":
        return shed(r, T)
    names = T.get("work") or T.get("craft") or ["mend"]
    if not job(r, T, names[::-1] if len(names) > 1 else names, count=2 if big > 26 else 1):
        k = K("small bench", r.ceiling)
        t = k.w("Table_Side", role="workstation")
        k.on(t, "Lamp_Oil", 0, 0, 0)
        r.first((r.wall, k, dict(near=r.light())), (r.wall, single(r, "Stool_Work", role="workstation"), {}))
    r.wall(shelf(r, T.get("small", ["Jars_Shelf"]), "Shelf_Tall", role="materials"), corner=.8)
    for p in T.get("wall", ["Rope_Hank"])[:2]:
        r.wall(wall_piece(r, p, T.get("small", ())), near=r.light())
    if T.get("over"):
        r.free(overhead(r, T["over"][-1]), yaws=(0, 90), clear=0)
    for p in T.get("floor", [])[::-1]:
        r.wall(single(r, p, role="materials"), corner=1.5)
    if big > 24:
        r.wall(heavy(r, T.get("floor", []) or ["Crate"], T.get("small", ["Jars_Shelf"])), away=r.door())
    top_up(r, .37, [*names, *T.get("floor", []), *T.get("floor", []), "Shelf_Wall", "Crate", "Basket_Tall", "Stool_Work", ("wall", shelf(r, T.get("small", ["Jars_Shelf"]), "Shelf_Low")), "Rope_Hank"])
    r.wall(single(r, "Broom"), corner=2.0)


def shed(r: Room, T: dict):
    """Working sheds: goods in bays along the long walls, the job under the best light, the middle left for the load."""
    A = r.w * r.d
    job(r, T, T["work"], near=r.light(), count=2 if A > 60 else 1)
    n = 3 if A < 60 else 7
    if any("sling" in q.lower() for q in (r.lot["use"],)):
        for i in range(5 if A > 100 else 3):
            stand(r, stack(r, "TeaChest_Full", r.rng.choice((3, 5, 5))))
        stand(r, stack(r, "TeaChest_Empty", 2, role="handling"))
        stand(r, single(r, "Handcart"))
        stand(r, single(r, "TeaChest_Nested", role="handling"))
    for i in range(n):
        p = T["floor"][i % len(T["floor"])]
        stand(r, single(r, p, role="materials"))
    for i in range(3 if A > 60 else 2):
        r.wall(wall_piece(r, T["wall"][i % len(T["wall"])]), near=r.light())
    for p in T.get("over", []):
        r.free(overhead(r, p, z=r.ceiling - .15 if p == "Sail_Hung" else None), clear=0, yaws=(0, 90), near=(r.rect[0] + r.w * .3, r.rect[1] + r.d * .3))
    stand(r, shelf(r, T["small"] + ["Jars_Shelf"], "Shelf_Low", role="materials"))
    top_up(r, .3, [*T["floor"], *T["floor"], *T["work"], "Rope_Coil", "Crate", "Barrel", "Sack_Pile", ("wall", stack(r, "Crate", 3)), "Rope_Hank", "Planks_Stack"])
    r.wall(single(r, "Broom"), corner=2)


def stand(r: Room, k: K):
    """Against a wall where the shed has one, else in the bay between two posts, square to the building."""
    x0, y0, x1, y1 = r.rect
    edge = r.rng.choice(((x0 + r.w * r.rng.random(), y0), (x0 + r.w * r.rng.random(), y1), (x0, y0 + r.d * r.rng.random()), (x1, y0 + r.d * r.rng.random())))
    return r.first((r.wall, k, dict(corner=.6, near=edge)), (r.free, k, dict(near=edge, clear=.3)))


def store(r: Room, T: dict):
    goods = [g for g in (T.get("floor") or ["Chest_Clothes", "Jar_Lidded", "Basket_Lidded"]) if g not in ("Robe_Stand", "Noodle_Rack", "Sandal_Rack")]
    small = T.get("small") or ["Jars_Shelf", "Cloth_Folded"]
    A = r.w * r.d
    for i in range(1 if A < 18 else 2 if A < 40 else 4):
        r.first((r.wall, heavy(r, goods + ["Chest_Small", "Basket_Lidded"], small), dict(away=r.door())), (r.wall, shelf(r, small, role="cargo"), dict(away=r.door())))
    tea = any("Tea" in g for g in goods) or T.get("sign") in ("Scale", "Tally")
    if tea:
        r.wall(stack(r, "TeaChest_Full", r.rng.choice((3, 5))), near=r.mid())
        r.wall(stack(r, "TeaChest_Empty", 1, role="handling"), near=r.door())
    for i in range(2 if A < 18 else 4):
        r.wall(single(r, (goods + ["Jar_Lidded", "Crate"])[i % (len(goods) + 2)], role="cargo"), corner=.8)
    r.first((r.wall, single(r, "Ladder", role="handling", gap=0), dict(near=r.mid())), (r.wall, single(r, "Step_Stool", role="handling"), {}), (r.wall, single(r, "Broom", role="handling"), {}))
    r.wall(wall_piece(r, "Rope_Hank"), near=r.door())
    top_up(r, .4, [*goods, *goods, ("wall", stack(r, "Crate", 3)), ("wall", shelf(r, small)), "Basket_Stack", "Sack_Pile" if A > 25 else "Sack_Full", "Barrel", "Chest_Clothes"])


def kitchen(r: Room, T: dict, L: dict):
    """Range at the flue. Water, fuel and the chopping bench within two steps of it."""
    h = [q for q in L.get("hearths") or [] if r.rect[0] - .2 < q[0] < r.rect[2] + .2 and r.rect[1] - .2 < q[1] < r.rect[3] + .2]
    k = K("range", r.ceiling)
    k.w("Stove_Range", role="workstation")
    hp = h[0] if h else r.light()
    if not r.wall(k, near=hp, tries=30):
        r.wall(single(r, "Stove_Clay", role="workstation"), near=hp)
    k = K("water jar", r.ceiling)
    k.w("Jar_Water", gap=.05, role="materials")
    r.wall(k, near=hp)
    r.first((r.wall, _chop(r), dict(near=r.light())), (r.free, _chop(r, False), {}))
    r.wall(single(r, "Firewood"), near=hp)
    r.wall(wall_piece(r, "Wok_Hung"), near=hp)
    small = {"Noodle": ["Bowls_Stack", "Jars_Shelf"], "Dumpling": ["Dumpling_Tray", "Bowls_Stack", "Jars_Shelf"]}.get(T.get("sign"), ["Jars_Shelf", "Bowls_Stack", "Plates_Stack"])
    r.wall(shelf(r, small, "Shelf_Low" if r.rng.random() < .5 else "Shelf_Tall", role="materials"), near=r.mid())
    busy = T["kind"] in ("eat", "inn") or T.get("sign") == "Cake"
    if busy:
        if T.get("sign") == "Noodle":
            r.wall(single(r, "Noodle_Rack"), near=r.light())
            job(r, T, ["noodle"])
        elif T.get("sign") in ("Dumpling", "Cake"):
            job(r, T, ["cake"])
        k = K("steamers", r.ceiling)
        t = k.w("Table_Side")
        k.on(t, "Steamer_Stack", 0, 0, 0)
        r.wall(k, near=hp)
        r.wall(single(r, "Pot_Soup"), near=hp)
        r.wall(single(r, "Jar_Wine"), corner=1)
        r.wall(single(r, "Sack_Standing"), corner=1)
        r.wall(single(r, "Basket_Greens"), near=r.light())
    else:
        r.wall(single(r, "Basket_Greens"), near=r.light())
        r.wall(single(r, "Jar_Pickle"), corner=1)
        if r.w * r.d > 20:
            r.free(table(r, "Table_Square", "Bench", 2, meal_top(r)))
        if T.get("craft"):
            if "dye" in T["craft"] and r.w * r.d > 18:
                job(r, T, ["dye"])
    if T.get("sign") == "Tea" and r.w * r.d > 18:
        job(r, T, ["wither", "tea_pack"])
    top_up(r, .32, ["Basket_Tall", "Jar_Lidded", "Jar_Pickle", "Shelf_Wall", "Tub", ("wall", shelf(r, small)), ("free", table(r, "Table_Square", "Bench", 2, meal_top(r))), "Barrel", "Sack_Full", ("wall", hanging_shelf(r))])
    r.wall(single(r, "Bucket", yaw=20), near=r.door())


def hanging_shelf(r):
    k = K("dresser", r.ceiling)
    t = k.w("Cabinet_Low")
    k.on(t, "Bowls_Stack", -.12, .02, 0)
    b = k.hang("Shelf_Wall", 0, 1.6)
    k.fill(b, r.rng.sample(["Jars_Shelf", "Jars_Squat", "Bottles_Shelf"], 3), r.rng, 0)
    return k


def _chop(r, wall=True):
    k = K("chopping bench", r.ceiling)
    t = (k.w if wall else k.f)("Table_Chopping", 0, **({} if wall else {"y": 0}))
    k.on(t, "Bowls_Stack", .38, .1, 0, top=0) if r.rng.random() < .6 else k.on(t, "Mortar", .38, .1, 0, top=0)
    k.on(t, "Jars_Shelf", 0, 0, 0, top=1)
    return k


def altar(r: Room, big=False):
    k = K("household altar", r.ceiling)
    t = k.w("Table_Altar", role="focus")
    k.on(t, "Spirit_Tablets", 0, .08, 0)
    k.on(t, "Offering_Fruit", -.66, 0, 0)
    k.on(t, "Flowers_Vase", .68, .02, 0)
    if r.ceiling > 2.9:
        k.hang("Hanging_Painting", 0, 2.8)
    return k


def living(r: Room, T: dict, L: dict, main=True, upper=False):
    if not main or r.w < 3.4 or r.d < 2.2:
        return alcove(r, T)
    if T["kind"] == "home":
        if not upper:
            got = job(r, T, T["craft"], near=r.light(), count=1)
            evidence(r, T["craft"][0], 1 if got else 3)
            if r.rng.random() < .75:
                r.wall(altar(r), away=r.door())
    elif T["kind"] in ("shop", "eat", "courier") and upper:
        r.wall(altar(r), away=r.light()) if r.rng.random() < .5 else None
        job(r, T, [r.rng.choice(("mend", "write", "spin"))], near=r.light())
    seats = r.rng.choice((("Table_Square", "Bench", 4), ("Table_Square", "Stool_Square", 4), ("Table_Tea", "Stool_Drum", 3)))
    top = r.rng.choice((meal_top(r), [("Tea_Set", 0, 0, 10)], [("Cups_Two", 0, -.1, 0), ("Cloth_Patched", .05, .22, 5)]))
    r.free((lambda k: rugged(r, k) if upper else k)(table(r, *seats, [t for t in top if seats[0] == "Table_Square" or t[0] != "Bowls_Served"] or [("Tea_Set", 0, 0, 0)], role="dailyUse")))
    r.wall(single(r, r.rng.choice(("Cabinet_Tall", "Cabinet_Ajar")), role="storage"), near=r.mid(), corner=.5)
    k = K("sideboard", r.ceiling)
    t = k.w("Cabinet_Low", role="storage")
    k.on(t, r.rng.choice(("Porcelain_Mixed", "Flowers_Vase", "Vase_Tall")), 0, 0, 0)
    r.wall(k, near=r.light())
    r.wall(wall_piece(r, r.rng.choice(("Hanging_Painting", "Shelf_Wall", "Pegs_One")), ("Bottles_Shelf", "Porcelain_Mixed", "Jars_Squat")), near=r.mid())
    r.wall(single(r, r.rng.choice(("Chest_Clothes", "Basket_Lidded", "Jar_Lidded")), role="storage"), corner=1.2)
    if T["kind"] == "home" and not upper:
        r.wall(single(r, r.rng.choice(("Cradle", "Basket_Stack", "Spinning_Wheel", "Chest_Small"))), near=r.light())
        if L["storeys"] == 1 and r.w * r.d > 26:
            r.wall(single(r, "Bed_Plank"), away=r.door())
    r.wall(lamp_floor(r), near=r.mid(), corner=.5)
    if r.rng.random() < .5:
        r.wall(wall_piece(r, "Raingear_Hooks"), near=r.door())
    top_up(r, .27, ["Chest_Open", "Shelf_Wall", "Pegs_One", ("free", rugged(r, j_mend(r, T)[1])), "Rack_Clothes", ("wall", j_write(r, T)[1]), "Chair_Elder", "Basket_Lidded", "Hanging_Painting",
                    ("wall", waiting(r)), ("wall", shelf(r, ["Cloth_Folded", "Jars_Shelf", "Porcelain_Mixed"], "Shelf_Low")), *(T["craft"] if T["kind"] == "home" else ["spin"])])
    r.wall(single(r, "Screen_Folding", gap=.1), corner=1.5) if r.rng.random() < .4 else None


def alcove(r: Room, T: dict):
    """Small side room of a one-storey house: someone sleeps here."""
    r.first((r.wall, single(r, "Bed_Plank", role="dailyUse"), dict(corner=1.0)), (r.wall, single(r, "Bed_Plank", yaw=90, role="dailyUse"), {}), (r.wall, single(r, "Pallet", role="dailyUse"), dict(corner=1.0)),
            (r.wall, single(r, "Bedding_Roll", role="dailyUse"), {}))
    r.first((r.wall, single(r, "Chest_Clothes", role="storage"), {}), (r.wall, single(r, "Chest_Small", role="storage"), {}), (r.wall, single(r, "Basket_Lidded", role="storage"), {}))
    r.first((r.wall, wall_piece(r, "Pegs_One"), {}), (r.wall, wall_piece(r, "Rope_Hank"), {}))
    k = K("night table", r.ceiling)
    t = k.w("Table_Side")
    k.on(t, "Lamp_Oil", 0, 0, 0)
    r.wall(k, near=r.light())
    if r.w * r.d > 9:
        r.wall(single(r, "Stool_Square"), near=r.light())


def nook(r: Room, T: dict):
    """The closed end of the porch. Homes put a bed there, traders a desk, stock takes whatever is left."""
    if T["kind"] in ("home", "watch", "shelter"):
        return alcove(r, T)
    small = T.get("small", ["Jars_Shelf"])
    if r.rng.random() < .55:
        k = K("side desk", r.ceiling)
        t = k.w("Table_Side", role="desk")
        k.on(t, r.rng.choice(("Ledger_Stack", "Lamp_Oil", "Letters_Tied")), 0, 0, 5)
        k.w("Stool_Square", .5, gap=.06)
        r.first((r.wall, k, dict(near=r.light())), (r.wall, single(r, "Stool_Square"), {}))
        r.wall(shelf(r, small, "Shelf_Low" if r.rng.random() < .5 else "Shelf_Tall", role="records"), near=r.mid())
    else:
        r.wall(shelf(r, small), near=r.mid())
        r.wall(single(r, (T.get("floor") or ["Chest_Small"])[0]), corner=1)
        r.wall(single(r, "Bedding_Roll"), corner=1)
    r.wall(wall_piece(r, r.rng.choice(("Hanging_Painting", "Pegs_One", "Shelf_Wall")), small), near=r.mid())
    top_up(r, .3, ["Chest_Small", "Basket_Lidded", "Scroll_Jar", "Stool_Square", "Jar_Lidded"])


def sleep(r: Room, T: dict, L: dict):
    A = r.w * r.d
    if T["kind"] == "inn" or T["kind"] == "school":
        pilgrim = T.get("pilgrim")
        n = max(2, min(6, int(A // 7)))
        for i in range(n):
            bed = "Pallet" if pilgrim and i % 2 else ("Bed_Plank" if i % 3 == 1 else "Bed_Made")
            r.first((r.wall, _bed_end(r, bed), dict(corner=.5)), (r.wall, single(r, bed, role="sleep"), {}))
        r.wall(single(r, "Screen_Folding", gap=.12), near=r.mid())
        r.wall(single(r, "Washstand"), near=r.light())
        r.wall(wall_piece(r, "Pegs_Robes" if not pilgrim else "Raingear_Hooks", role="belongings"), near=r.mid())
        r.wall(single(r, "Chest_Small", role="belongings"), near=r.mid())
        r.wall(single(r, r.rng.choice(("Satchel", "Bedding_Roll", "Staffs_Leaning"))), near=r.door())
        if A > 24:
            r.free(table(r, "Table_Tea", "Stool_Square", 2, [("Cups_Two", 0, 0, 0)]))
    else:
        r.first((r.wall, single(r, "Bed_Canopy", role="sleep"), dict(away=r.door())), (r.wall, single(r, "Bed_Plank", role="sleep"), {}))
        if A > 26:
            r.wall(single(r, "Bed_Plank"), away=r.door())
        r.wall(single(r, r.rng.choice(("Chest_Open", "Chest_Clothes")), role="belongings"), near=r.mid())
        r.wall(wall_piece(r, "Pegs_Robes"), near=r.mid())
        r.wall(single(r, r.rng.choice(("Cabinet_Ajar", "Cabinet_Tall")), role="belongings"), corner=.8)
        k = K("dressing table", r.ceiling)
        t = k.w("Table_Side")
        k.on(t, r.rng.choice(("Vase_Bottle", "Flowers_Vase", "Lamp_Oil")), 0, 0, 0)
        k.w("Stool_Drum", .5, 0, gap=.12)
        r.wall(k, near=r.light())
        r.wall(single(r, "Washstand"), near=r.light())
        r.wall(single(r, r.rng.choice(("Screen_Folding", "Rack_Clothes")), gap=.12), near=r.mid())
    top_up(r, .27, ["Chest_Clothes", "Pegs_One", "Hanging_Painting", "Chair_Yoke", "Bedding_Roll", "Chest_Small", ("wall", j_write(r, T)[1]), ("wall", waiting(r)),
                    *([("wall", _bed_end(r, "Bed_Made")), "Screen_Folding", "Chest_Small", ("free", rugged(r, j_taste(r, T)[1]))] if T["kind"] in ("inn", "school") else [("free", rugged(r, j_mend(r, T)[1])), "Cradle", "Rack_Clothes"])])
    r.wall(lamp_floor(r), near=r.mid(), corner=.5)


def _bed_end(r, bed):
    """Bed with its head to the wall."""
    k = K(bed, r.ceiling)
    k.w(bed, 0, yaw=90, role="sleep")
    return k


def office(r: Room, T: dict, L: dict, counters=()):
    A = r.w * r.d
    on_counters(r, T, counters)
    if A < 7:
        r.first((r.wall, shelf(r, T.get("small", ["Ledger_Stack", "Scroll_Pile"]), role="records"), {}), (r.wall, single(r, "Scroll_Jar", role="records"), {}))
        k = K("side desk", r.ceiling)
        t = k.w("Table_Side", role="desk")
        k.on(t, "Ledger_Stack", 0, 0, 5)
        r.wall(k, near=r.light())
        r.wall(single(r, "Stool_Square"), near=r.light())
        r.wall(wall_piece(r, "Hanging_Painting"), near=r.mid())
        return
    names = T.get("work", ["desk"])
    if T["kind"] not in ("office", "courier"):
        names = ["write", "desk"]
    if r.data["storey"] == 1:
        names = names[::-1]
    job(r, T, names, count=1 if A < 20 else 2)
    books = K("records", r.ceiling)
    books.w("Shelf_Books", role="records")
    r.wall(books, away=r.door())
    if T.get("books"):
        for _ in range(4 if A > 30 else 2):
            b = K("records", r.ceiling)
            b.w("Shelf_Books", role="records")
            r.wall(b, near=r.mid())
    r.wall(shelf(r, T.get("small", ["Ledger_Stack", "Scroll_Pile"]), role="records"), near=r.mid())
    for p in T.get("wall", ["Hanging_Painting"]):
        r.wall(wall_piece(r, p), near=r.mid())
    if A > 18:
        r.first((r.wall, j_deal(r, T)[1], dict(near=r.door())), (r.wall, single(r, "Bench_Long"), dict(near=r.door())))
    for p in T.get("floor", ["Scroll_Jar"]):
        r.wall(single(r, p), corner=1.2)
    if T.get("over"):
        r.free(overhead(r, T["over"][0]), yaws=(0, 90), clear=0)
    r.wall(lamp_floor(r), near=r.mid(), corner=.3)
    top_up(r, .3, ["copy", "desk", "read", "Screen_Standing", ("wall", shelf(r, T.get("small", ["Ledger_Stack"]))), "Bench", "Scroll_Jar", ("wall", books2(r)), "Chest_Small", "Cabinet_Low", "Hanging_Painting", ("free", rugged(r, j_taste(r, T)[1])), *T.get("floor", [])])


def books2(r):
    k = K("records", r.ceiling)
    k.w("Shelf_Books", role="records")
    return k


def hall(r: Room, T: dict, L: dict, counters=()):
    if T["kind"] == "school":
        r.wall(single(r, "Rack_Staffs", role="focus", gap=0), near=r.mid())
        r.wall(single(r, "Rack_Spears", gap=0), near=r.mid())
        r.wall(altar(r), away=r.door())
        r.wall(wall_piece(r, "Pegs_Practice"), near=r.mid())
        r.wall(single(r, "Post_Training", gap=.35), away=r.door())
        r.wall(single(r, "Dummy_Wooden", gap=.3), away=r.door())
        k = K("bench with a coat", r.ceiling)
        b = k.w("Bench")
        k.on(b, "Coat_On_Seat", .2, 0, 0)
        r.wall(k, near=r.door())
        r.wall(wall_piece(r, "Hanging_Painting"), near=r.mid())
        r.wall(single(r, "Jar_Water"), corner=1.5)
        r.wall(single(r, "Bench"), near=r.mid())
        return
    on_counters(r, dict(counter=["Abacus", "Ledger_Open", "Tea_Set", "Flowers_Vase"]), counters)
    k = K("key desk", r.ceiling)
    t = k.w("Desk", gap=.75, yaw=180, role="service")
    k.on(t, "Ledger_Open", 0, 0, 0)
    k.on(t, "Lamp_Oil", .5, .1, 0)
    k.w("Stool_Square", 0, gap=.2)
    k.hang("Tallies_Wall", 0, 2.1)
    r.wall(k, near=r.door())
    if T.get("pilgrim"):
        r.wall(altar(r), away=r.door())
    for i in range(3 if r.w * r.d > 36 else 2):
        how, kk = (j_taste if i % 2 else j_meal)(r, T)
        r.free(kk)
    r.wall(shelf(r, ["Bowls_Stack", "Porcelain_Mixed", "Jars_Shelf"]), away=r.door())
    r.wall(wall_piece(r, "Hanging_Painting"), near=r.mid())
    r.wall(wall_piece(r, "Raingear_Hooks"), near=r.door())
    r.wall(single(r, "Bench"), near=r.door())
    r.wall(single(r, r.rng.choice(("Satchel", "Bedding_Roll", "Basket_Lidded"))), near=r.door())
    r.wall(single(r, "Screen_Folding", gap=.12), near=r.mid())
    r.wall(lamp_floor(r), near=r.mid())
    top_up(r, .32, [("free", j_meal(r, T)[1]), ("free", rugged(r, j_taste(r, T)[1])), ("free", j_meal_round(r, T)[1]), ("wall", j_deal(r, T)[1]), "Jar_Wine", "Cabinet_Low", ("wall", waiting(r)), "Bedding_Roll", "Chest_Small", "Hanging_Painting", "Shelf_Wall", "Jar_Pickle"])


def watch(r: Room, T: dict, L: dict):
    """One room for a watch: eat, sleep, mend, look out."""
    keeper = "Keeper" in r.lot["use"]
    job(r, T, T["craft"], near=r.light(), count=2 if r.w * r.d > 50 else 1)
    h = L.get("hearths") or []
    if r.data["storey"] == 0:
        k = K("range", r.ceiling)
        k.w("Stove_Range" if keeper or r.w * r.d > 45 else "Stove_Clay", role="dailyUse")
        r.wall(k, near=h[0] if h else r.light())
        r.wall(single(r, "Firewood"), near=h[0] if h else r.light())
        r.wall(shelf(r, ["Jars_Shelf", "Bowls_Stack"], "Shelf_Low"), near=h[0] if h else r.mid())
        r.wall(single(r, "Jar_Water"), near=h[0] if h else r.mid())
    if T.get("sign"):
        for _ in range(2):
            how, kk = j_taste(r, T)
            r.free(kk)
        r.wall(shelf(r, ["TeaCaddy_Row", "Bowls_Stack"], "Shelf_Low"), near=r.light())
    else:
        r.wall(single(r, "Bed_Plank", role="sleep"), away=r.door())
    if "Watch" in r.lot["use"]:
        r.wall(single(r, "Rack_Spears", gap=0), near=r.door())
        r.wall(wall_piece(r, "Hanging_Map"), near=r.mid())
        r.wall(wall_piece(r, "Rope_Hank"), near=r.mid())
    elif keeper:
        r.wall(altar(r), away=r.door())
        r.wall(shelf(r, ["Offering_Paper", "Candlesticks_Pair", "Jars_Shelf"]), near=r.mid())
    else:
        r.wall(single(r, "Staffs_Leaning", gap=0), near=r.door())
        r.wall(single(r, "Basket_Tall"), corner=1)
    r.wall(wall_piece(r, "Raingear_Hooks"), near=r.door())
    r.wall(single(r, "Chest_Clothes", role="storage"), corner=1)
    top_up(r, .27, [("free", table(r, "Table_Tea", "Stool_Square", 3, [("Bowls_Served", 0, 0, 10)])), "Cabinet_Tall", ("free", rugged(r, j_mend(r, T)[1], which="Rug_Flax")), "Basket_Tall", "Jar_Lidded", ("wall", waiting(r)), "Barrel", "Rope_Hank", "Shelf_Wall",
                    "Pegs_One", "Bedding_Roll", ("wall", shelf(r, ["Jars_Shelf", "Cloth_Folded"])), "Chest_Small", "Crate", *([("wall", _bed_end(r, "Bed_Plank"))] if not T.get("sign") else [("free", j_taste(r, T)[1])])])
    r.wall(lamp_floor(r), near=r.mid(), corner=.4)


def porch(r: Room, T: dict, L: dict):
    """The dry strip at the door: the trade shown small, wet things left where they were dropped."""
    x0, y0, x1, y1 = r.rect
    side = _front(r)
    back = {"S": "N", "N": "S", "E": "W", "W": "E"}[side]
    ends = "EW" if side in "NS" else "NS"
    f = T.get("front", ["Bench"])
    from tools.shuangjin.dressing import lines
    if lines.LINES.get(r.lot["id"], {}).get("sill"):
        lines.sill(r)
    for i, p in enumerate(f[:3]):
        k = K(p, r.ceiling)
        b = k.w(p, role="materials" if i else "workstation", yaw=r.rng.uniform(-5, 5) if info(p)["mount"] == "floor" else 0)
        if p == "Bench" and r.rng.random() < .45:
            k.on(b, r.rng.choice(("Coat_On_Seat", "Hat_Straw", "Cups_Two", "Basket_Round")), .25, 0, r.rng.uniform(-10, 10))
        r.first((r.wall, k, dict(sides=ends + back, corner=1.0)), (r.wall, k, dict(sides=back)))
    task = r.rng.choice(("sweep", "carry", "wash", "sandals", "sandals"))
    if task == "sweep":
        r.wall(single(r, "Broom", gap=0), sides=back + ends)
        r.wall(single(r, "Bucket", yaw=30), sides=back + ends)
    elif task == "carry":
        r.wall(single(r, "Carry_Pole", gap=.05), sides=back + ends) or r.wall(single(r, "Broom", gap=0), sides=back + ends)
    elif task == "wash":
        k = K("wash tub", r.ceiling)
        k.w("Tub")
        k.w("Stool_Work", .55)
        r.wall(k, sides=back + ends)
    else:
        k = K("sandals", r.ceiling)
        k.w("Sandals_Muddy", gap=.03)
        r.wall(k, sides=back, near=r.door())
    if r.rng.random() < .45:
        r.wall(wall_piece(r, "Raingear_Hooks"), sides=back + ends)
    r.fails.clear()


def _front(r: Room):
    """Street side of a porch: opposite the wall that holds its doors."""
    d = r.opening("door", "counter", "window")
    s = d[0]["side"] if d else "N"
    return {"S": "N", "N": "S", "E": "W", "W": "E"}[s]


def gallery(r: Room, T: dict, L: dict):
    """An upper walkway a metre wide stays a walkway: something small at one end."""
    p = r.rng.choice(("Flowerpot", "Stool_Square", "Basket_Round", "Jar_Pickle"))
    r.wall(single(r, p), corner=3.0, sides="EW" if r.w > r.d else "NS")
    if r.rng.random() < .4:
        r.wall(wall_piece(r, "Rope_Hank"), corner=2.0)
    r.fails.clear()


SPARE = {"handling": ("Step_Stool", "Broom", "Bucket", "Rope_Coil"), "cargo": ("Chest_Small", "Sack_Full", "Basket_Lidded", "Jar_Lidded"), "workstation": ("Table_Side", "Stool_Work", "Trestle"), "desk": ("Table_Side", "Table_Low", "Stool_Square"),
         "belongings": ("Chest_Small", "Basket_Lidded", "Bedding_Roll"), "materials": ("Basket_Tall", "Jar_Lidded", "Bucket"), "records": ("Scroll_Jar", "Chest_Small"), "storage": ("Chest_Small", "Basket_Lidded", "Jar_Lidded"),
         "sleep": ("Pallet", "Bedding_Roll"), "dailyUse": ("Table_Low", "Stool_Square"), "stock": ("Basket_Lidded", "Jar_Lidded"), "counter": ("Counter_End", "Table_Side")}


def ensure(r: Room, needs, same):
    """A small room can refuse every cluster. It still gets the one plain thing its purpose cannot do without."""
    for n in needs:
        if not {it.role for it in r.items} & set(same[n]):
            r.first(*[q for p in SPARE[n] for q in ((r.wall, single(r, p, role=n, gap=0 if p == "Broom" else .03), {}), (r.free, single(r, p, role=n), dict(clear=.1)))],
                    *[(r.wall, wall_piece(r, p, role=n), {}) for p in ("Shelf_Wall", "Pegs_One", "Rope_Hank")])


def dress(r: Room, L: dict):
    """Entry point for one ordinary room. L is the published lot entry (counters, hearths) plus 'storeys'."""
    T = trade(L["trade"])
    p, st = r.purpose, r.data["storey"]
    C = L.get("counters", [])
    same = [q for q in L["rooms"] if q["purpose"] == p and q["storey"] == st]
    main = max(same, key=lambda q: (q["rect"][2] - q["rect"][0]) * (q["rect"][3] - q["rect"][1]))["id"] == r.id
    if p == "porch":
        porch(r, T, L)
    elif p == "gallery":
        gallery(r, T, L)
    elif p == "shop":
        from tools.shuangjin.dressing import lines
        if lines.of(r):
            lines.shop(r, T, C)
        else:
            shop(r, T, C) if T["kind"] != "courier" else courier(r, T, C)
        for it in r.items:
            if r.id == "D4-24_R2" and it.prop == "Hanging_Painting" and it.yaw == 0:
                # Once its wall is chosen, hang the 7 cm loop on the face of the north rail, 1.823 m above the tea room floor.
                it.s, it.z = r.rect[1] + .018, r.floor + 1.753
    elif p == "workshop":
        workshop(r, T, L)
    elif p == "store":
        store(r, T)
    elif p == "kitchen":
        kitchen(r, T, L)
    elif p == "living":
        living(r, T, L, main, st > 0) if T["kind"] != "watch" else alcove(r, T)
    elif p == "sleep":
        sleep(r, T, L)
    elif p == "alcove":
        nook(r, T)
    elif p == "office":
        office(r, T, L, C)
    elif p == "hall":
        hall(r, T, L, C)
    elif p == "watch":
        watch(r, T, L)
    else:
        raise ValueError(f"{r.id}: no recipe for {p}")


def parcels(r):
    """The next rider's load, sorted on a pallet but not yet roped."""
    k = K("parcels for the road", r.ceiling)
    p = k.f("Pallet_Freight", 0, 0, 0, role="stock")
    c = k.on(p, "Crate", -.3, .2, 2)
    k.on(c, "Parcel_Sealed", -.12, 0, 8)
    k.on(p, "Parcel_Sealed", .4, .25, -5)
    k.on(p, "Parcel_Sealed", .35, -.15, 12)
    k.on(p, "Satchel", -.35, -.33, 4)
    k.f("Rope_Coil", 1.35, -.1, 0)
    return k


def courier(r, T, C):
    on_counters(r, T, C)
    job(r, T, T["work"], count=1, near=r.light())
    r.wall(shelf(r, T["small"]), near=r.mid())
    job(r, T, ["sort_mail"], count=1)
    for p in T["wall"]:
        r.wall(wall_piece(r, p), near=r.mid())
    for p in T["floor"] + ["Crate"]:
        r.wall(single(r, p), corner=1.0)
    k = K("bench with a satchel", r.ceiling)
    b = k.w("Bench")
    k.on(b, "Satchel", .2, 0, 10)
    r.wall(k, near=r.door())
    r.free(parcels(r))
    top_up(r, .36, [("free", parcels(r)), "sort_mail_long", ("wall", heavy(r, ["Crate", "Chest_Small", "Basket_Lidded"], T["small"])), ("wall", j_deal(r, T)[1]), "Satchel", "Bench", "Basket_Lidded", "Crate", ("wall", stack(r, "Crate", 3))])
    r.wall(lamp_floor(r), corner=.6)


def kitchen_corner(r):
    """Tea kept hot for people who wait."""
    k = K("tea corner", r.ceiling)
    t = k.w("Cabinet_Low", role="storage")
    k.on(t, "Tea_Set", 0, 0, 0)
    k.f("Stove_Clay", .85, -.35, 0)
    return k
