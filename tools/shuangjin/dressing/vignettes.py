"""Outdoor jobs as groups of five to fifteen pieces: one tall mass, a working surface, the small things a hand has just left.

A vignette is written round its own centre, front to -y (the lane). `at` tries fit them to real ground.
"""
from __future__ import annotations

from tools.shuangjin.dressing.compose import K, info


def tower(k, prop, x, y, heights, rng, yaw=0.0, gap=.05, deep=1):
    """Columns of the same case, each as high as its number. Nobody stacks them level."""
    lo, hi = info(prop)["min"], info(prop)["max"]
    w, d = hi[0] - lo[0] + gap, hi[1] - lo[1] + gap
    turned = yaw % 180 == 90
    for r in range(deep):
        for i, n in enumerate(heights):
            u = (i - (len(heights) - 1) / 2) * w
            cx, cy = (x + r * d, y + u) if turned else (x + u, y + r * d)
            b = k.f(prop, cx + rng.uniform(-.015, .015), cy + rng.uniform(-.015, .015), yaw + rng.uniform(-1.4, 1.4))
            for _ in range(max(0, n - 1 - r)):
                b = k.on(b, prop, rng.uniform(-.02, .02), rng.uniform(-.015, .015), rng.uniform(-3, 3))
    return k


# -- wharf ---------------------------------------------------------------------------------------------------------------------
def freight_wall(k, g):
    tower(k, "TeaChest_Full", -.9, .55, (3, 4, 2), g, deep=2)
    tower(k, "Crate", 1.15, .5, (3, 2), g)
    k.f("Sack_Pile", -.7, -.85, g.uniform(-6, 6))
    k.f("Barrel", 1.0, -.55)
    k.f("Barrel", 1.65, -.6)
    k.f("Rope_Coil", .68, -1.35, 40)


def covered(k, g):
    k.f("Freight_Covered", -.4, .3, g.uniform(-4, 4))
    k.f("Freight_Covered_Low", 2.7, .5, 92)
    k.f("Barrel", 1.35, -.5)
    k.f("Rope_Coil_Heavy", -.2, -1.35, 180)
    k.f("Carry_Pole_Chests", 1.5, -1.5, 4)


def cases(k, g):
    k.f("Freight_Cases", -.6, .4, g.uniform(-3, 3))
    tower(k, "Crate", 1.5, .5, (2, 3), g)
    k.f("Bales_Stack", 3.2, .4, 88)
    k.f("Pallet_Freight", .2, -1.2, 3)
    k.on(len(k.parts) - 1, "TeaChest_Full", -.35, 0, 0)
    k.on(len(k.parts) - 2, "TeaChest_Full", .34, .02, 3)


def bales(k, g):
    """One stack still open for counting, the rest already roped under sailcloth."""
    b = k.f("Bales_Stack", -.9, .4, 0)
    k.on(b, "Tally_Bundle", .1, -.2, 30)
    k.f("Freight_Covered_Low", 1.95, .5, 3)
    c = k.f("Handcart", -.5, -1.35, 84)
    k.on(c, "Sack_Full", 0, .1, 90)


def casks(k, g):
    """Casks on their heads, close enough to hold each other, a second tier only on the back row. One is out for its hoop."""
    for i in range(3):
        b = k.f("Barrel", -.72 + .66 * i, .75 + g.uniform(-.02, .02), g.uniform(0, 360))
        if i < 2:
            k.on(b, "Barrel", 0, 0, g.uniform(0, 360))
    for i in range(2):
        k.f("Barrel", -.4 + .66 * i, .1 + g.uniform(-.02, .02), g.uniform(0, 360))
    k.f("Barrel", 1.5, -.35, 40)
    k.f("Stool_Work", .95, -.75)
    k.f("Bucket", 1.75, -1.0, 30)


def spar(k, g):
    k.f("Mast_Trestles", 0, .2, 0)
    k.f("Trestle", -1.6, -1.35, 8)
    k.f("Rope_Coil_Heavy", 1.2, -1.2)
    k.f("Bucket", 2.2, -1.0)
    k.f("Stool_Work", .3, -1.0)
    k.f("Planks_Stack", -.4, 1.5, 0)


def sail_yard(k, g):
    k.f("Sail_Stand", 0, .8, 0)
    k.f("Sail_Folded", -1.0, -.4, 4)
    k.f("Sail_Bolt", .9, -.25, -8)
    k.f("Stool_Work", 0, -.75)
    k.f("Rope_Coil", 1.4, -1.0)


def nets(k, g):
    k.f("Net_Stand", 0, .6, 0)
    k.f("Net_Heap", -.6, -.6, 10)
    k.f("Crab_Pots", 1.6, -.2, 0)
    k.f("Stool_Work", .4, -.8)
    k.f("Basket_Round", .95, -1.0)


def fishery(k, g):
    k.f("Fish_Rack", -.4, .7, 0)
    k.f("Fish_Rack", -.4, -.35, 0)
    k.f("Tub", 1.2, .5)
    k.f("Basket_Fish", 1.25, -.35)
    k.f("Stool_Work", .9, -1.0)
    k.f("Bucket", 1.75, .0)


# -- market -------------------------------------------------------------------------------------------------------------------------
def packing_tent(k, g):
    k.f(g.choice(("Leanto_Sail", "Leanto_Flax")), 0, .3, 0)
    t = k.f("Table_Long", -.2, .15, 0)
    k.on(t, "TeaPacket_Stack", -.55, .05, 0)
    k.on(t, "Counter_Balance", .05, 0, 0)
    k.on(t, "Paper_Stack", .6, 0, -5)
    k.f("TeaChest_Open", 1.25, .55, 6)
    k.f("Stool_Work", -.1, -.5)
    k.f("TeaChest_Full", -1.2, .75, 90)
    k.f("TeaChest_Tipped", 2.6, .1, 80)
    k.f("TeaChest_Empty", 2.65, -.75, 12)


def ware_tent(k, g):
    k.f("Leanto_Flax", 0, .3, 0)
    t = k.f("Table_Long", -.05, .1, 0)
    k.on(t, "Bowls_Stack", -.55, .05, 0)
    k.on(t, "Plate_Stand", .02, .06, 0)
    k.on(t, "Vase_Tall", .5, 0, 0)
    k.f("Crate_Porcelain", -.95, -.85, 80)
    k.f("Jars_Bank", 2.6, .4, 92)
    k.f("Basket_Tall", 1.0, .75)


def dye_field(k, g):
    k.f("Dye_Rack", 0, .9, 0)
    k.f("Dye_Rack", .15, -.6, 0)
    k.f("Dye_Vat_Indigo", 2.4, .7, 10)
    k.f("Dye_Vat_Ochre", 2.45, -.6, 40)
    k.f("Tub", -2.1, .2)
    k.f("Basket_Round", -2.15, -.6)


def empties(k, g):
    for i, x in enumerate((-1.1, -.42)):
        b = k.f("TeaChest_Nested", x, .5, g.uniform(-4, 4))
        for _ in range(4 - i):
            b = k.on(b, "TeaChest_Nested", 0, 0, g.uniform(-5, 5))
    k.f("TeaChest_Empty", .32, .5, 4)
    k.f("TeaChest_Tipped", 1.05, .45, -6)
    k.f("TeaChest_Empty", .7, -.35, 30)
    k.f("Basket_Tower", 1.95, .4)
    k.f("Stool_Work", -.4, -.35)


def porters(k, g):
    """The water-stair porters: poles down, hats off, loads in a row."""
    k.f("Basket_Tower", -1.5, .6)
    k.f("Basket_Tower", -.65, .65)
    b = k.f("Bench_Long", .9, .65, 0)
    k.on(b, "Hat_Straw", -.5, 0, 0)
    k.on(b, "Hat_Straw", .4, 0, 40)
    k.f("Carry_Pole_Chests", -.2, -.45, 3)
    k.f("Carry_Pole", 1.7, -.45, 80)


def bench_repair(k, g):
    k.f("Leanto_Sail", 0, .3, 0)
    t = k.f("Table_Work", -.4, .35, 0)
    k.on(t, "Tools_Bench", .1, 0, 0, 0)
    k.f("Trestle", 1.0, .3, 90)
    k.f("Stool_Work", -.5, -.55)
    k.f("Planks_Stack", .1, 2.1, 0)
    k.f("Handcart", 3.1, .1, 188)


def grain(k, g):
    """Open sacks and the measures under cloth, closed ones outside."""
    k.f("Leanto_Sail", 0, .2, 0)
    for i, x in enumerate((-1.3, -.75, -.2)):
        k.f("Sack_Standing", x, .55, i * 50)
    t = k.f("Table_Low", .75, .45, 0)
    k.on(t, "Grain_Measures", 0, 0, 0)
    k.f("Stool_Work", .5, -.3)
    k.f("Sack_Pile", -.8, -1.75, 0)
    k.f("Sack_Pile", 2.95, .3, 88)
    k.f("Barrel", 1.3, -1.65)


def cook_corner(k, g):
    k.f("Stall_Flax" if g.random() < .5 else "Stall_Indigo", 0, .5, 0)
    k.on(0, "Steamer_Stack", -.5, .05, 0)
    k.on(0, "Bowls_Stack", .15, .05, 0)
    k.on(0, "Steamer_Open", .6, .0, 0)
    k.f("Bench", -.4, -.85, 3)
    k.f("Bench", 1.0, -.85, -4)
    k.f("Stove_Clay", 1.75, .4)
    k.f("Jar_Water", -1.85, .5)
    k.f("Firewood", 2.6, .6, 90)


def greens_stall(k, g):
    b = k.f("Stall_Indigo" if g.random() < .5 else "Stall_Flax", 0, .4, 0)
    k.on(b, "Stall_Goods_Greens", -.2, .02, 0)
    k.f("Basket_Greens", -.72, .5)
    k.f("Basket_Persimmon", .0, .55)
    k.f("Basket_Greens", .72, .5)
    k.f("Basket_Stack", 1.7, .4)
    k.f("Bucket", -1.55, .3)
    k.f("Bench", .2, 1.7, 4)


def cloth_stall(k, g):
    k.f("Leanto_Indigo", 0, .3, 0)
    t = k.f("Table_Long", 0, .1, 0)
    k.on(t, "Bolts_Stack", -.45, .05, 0)
    k.on(t, "Cloth_Folded", .3, .05, 5)
    k.f("Bolts_Upright", .2, .85, 0)
    k.f("Stool_Square", -.8, -.6)
    k.f("Banner_Pole_Ochre", 2.45, -.6)


def cartload(k, g):
    k.f("Handcart_Loaded", 0, .2, 90)
    k.f("Carry_Pole_Chests", -.4, -1.1, 3)
    k.f("Basket_Tall", 1.7, .6)
    k.f("Basket_Tall", 1.75, -.15)
    k.f("Sack_Patched", 1.6, -.9, 10)


def reed_corner(k, g):
    k.f("Screen_Reed", 0, .9, 0)
    k.f("Screen_Reed", 1.35, -.35, 96)
    b = k.f("Bench", -.2, .45, 0)
    k.on(b, "Cups_Two", .2, 0, 0)
    k.f("Basket_Stack", .85, .4)
    k.f("Reed_Bundle", -.4, -.55, 82)
    k.f("Stool_Work", .5, -.5)


# -- civic --------------------------------------------------------------------------------------------------------------------------------
def clerks(k, g):
    """The queue is called from here: ledger open, seal wet, the tally stick for the next load already cut."""
    k.f("Leanto_Sail", 0, .3, 0)
    t = k.f("Desk", -.6, .1, 0)
    k.on(t, "Ledger_Open", -.1, 0, 0)
    k.on(t, "Seal_Set", .42, .05, 0)
    k.f("Chair_Yoke", -.6, .85, 0)
    s = k.f("Table_Side", .8, .5, 0)
    k.on(s, "Ledger_Stack", 0, 0, 8)
    k.f("Stool_Square", -.4, -.65, 15)
    k.f("Scroll_Jar", .45, .85)
    k.f("Strongbox", 1.3, .2, 90)


def queue_load(k, g):
    k.f("Handcart_Loaded", -1.2, .2, 92)
    k.f("Handcart", 1.7, .3, 88)
    k.f("Sack_Pile", .3, -1.25, 5)
    k.f("Carry_Pole_Chests", 2.5, -1.2, 5)


def held_goods(k, g):
    k.f("Freight_Covered_Low", -.8, .6, 2)
    tower(k, "TeaChest_Full", 1.55, .6, (2, 3, 1), g)
    k.f("Pallet_Freight", 0, -.85, 0)
    k.on(len(k.parts) - 1, "Crate", -.3, 0, 90)
    k.on(len(k.parts) - 2, "Barrel", .4, 0, 0)
    k.f("Weights_Stone", 1.4, -.55)


def waiting(k, g):
    b = k.f("Bench_Long", 0, .4, 0)
    k.on(b, "Parcel_Sealed", .5, 0, 9)
    k.f("Flowerpot", -1.3, .4)
    k.f("Flowerpot", 1.35, .35)
    k.f("Rain_Barrel", 2.0, .5)


# -- lantern street ----------------------------------------------------------------------------------------------------------------------
def paper_yard(k, g):
    k.f("Paper_Racks_Yard", 0, .8, 0)
    k.f("Paper_Racks_Yard", .2, -.35, 3)
    k.f("Splints_Bamboo", -1.75, .5)
    k.f("Paper_Rolls", 1.8, .5)
    k.f("Stool_Work", 1.75, -.3)
    k.f("Bucket", -1.7, -.3)


def bamboo_yard(k, g):
    k.f("Splint_Bench", 0, 0, 4)
    k.f("Stool_Work", .1, -.75)
    k.f("Screen_Reed", 0, 1.2, 0)
    for x in (-1.1, -.55, 1.1):
        k.f("Splints_Bamboo", x, .75)
    k.f("Basket_Tall", 1.5, .1)
    k.f("Lanterns_Packed", -1.4, -.4, 85)


def parasol_yard(k, g):
    k.f("Parasol_Open", -.9, .5, 12)
    k.f("Parasol_Open", .35, .6, -10)
    k.f("Parasol_Red", 1.55, .35, 20)
    k.f("Parasol_Frame", -1.9, .0)
    k.f("Stool_Work", -.5, -.6)
    k.f("Splints_Bamboo", 2.3, .8)


def silk_lines(k, g):
    k.f("Dye_Rack", 0, .6, 0)
    k.f("Basket_Lidded", -1.0, -.45)
    k.f("Stool_Square", .1, -.5)
    k.f("Bench", 1.2, -.45, 5)
    k.on(len(k.parts) - 1, "Cloth_Folded", .1, 0, 0)


def tea_seats(k, g):
    for x, y in ((-1.2, .3), (1.25, .2)):
        t = k.f("Table_Tea", x, y, 0)
        k.on(t, "Tea_Set" if x < 0 else "Cups_Two", 0, 0, 0)
        for dx, dy in ((-.75, 0), (.75, .05), (0, -.8)):
            k.f("Stool_Drum" if x < 0 else "Stool_Square", x + dx, y + dy, g.uniform(-10, 10))
    k.f("Stove_Clay", 0, .95)
    k.f("Banner_Pole_Flax", 2.75, -.3)


# -- terraces ---------------------------------------------------------------------------------------------------------------------------------
def washing(k, g):
    """Fair days only for the lines. The tub, the wood and the full water butt stay."""
    k.f("Laundry_Line", 0, .8, 0)
    k.f("Laundry_Line", .3, -.2, 3)
    k.f("Tub", -1.0, -1.05)
    k.f("Stool_Work", -.4, -1.15)
    k.f("Basket_Round", .25, -1.1)
    k.f("Rain_Barrel", 1.3, -1.1)
    k.f("Firewood", 2.6, -.3, 88)


def drying(k, g):
    """One rack in the sun, one already carried under cloth."""
    k.f("Leanto_Flax", -.9, .6, 0)
    for x, ts in ((-.9, ("Tray_Persimmon", "Tray_Chilli", "Tray_Persimmon", "Tray_Tea")), (2.1, ("Tray_Chilli", "Tray_Persimmon", "Tray_Empty", "Tray_Empty"))):
        b = k.f("Rack_Drying", x, .6, 0 if x < 0 else 90)
        for i, t in enumerate(ts):
            k.on(b, t, -.5 if i % 2 else .48, 0, i * 25, i // 2)
    k.f("Basket_Persimmon", -1.55, -.35)
    k.f("Basket_Persimmon", -.9, -.3)
    k.f("Stool_Work", -.2, -.45)
    k.f("Basket_Tower", 3.3, .5)


def woodpile(k, g):
    k.f("Firewood", -.75, .6, 0)
    k.f("Firewood", .55, .62, 2)
    k.f("Chopping_Block", .1, -.45, 20)
    k.f("Basket_Tall", 1.6, .4)
    k.f("Rain_Barrel", -1.8, .5)


def yarn(k, g):
    """Spinning under a lean-to, the dyed lengths outside while the sun lasts."""
    k.f("Leanto_Indigo", -.6, .2, 0)
    k.f("Spinning_Wheel", -.9, .15, 10)
    k.f("Stool_Work", -.4, -.4)
    k.f("Basket_Cotton", .15, .35)
    k.f("Basket_Cotton", .2, -.3)
    b = k.f("Bench", -.7, .85, 0)
    k.on(b, "Cloth_Patched", 0, 0, 0)
    k.f("Dye_Rack", 3.0, .9, 90)


def garden(k, g):
    for i, (x, y) in enumerate(((-1.3, .6), (-.8, .75), (-1.0, .15), (1.1, .7), (1.5, .3))):
        k.f("Flowerpot", x, y, i * 70)
    k.f("Bench_Stone", .1, .55, 0)
    k.f("Bucket", -.4, -.1)
    k.f("Jar_Water", 2.2, .6)


def potter(k, g):
    k.f("Planks_Stack", 0, .7, 0)
    k.on(0, "Clay_Drying", -.5, 0, 0)
    k.on(0, "Clay_Drying", .7, 0, 2)
    k.f("Jars_Bank", -.4, -.5, 0)
    k.f("Tub", 1.4, -.4)


def offerings(k, g):
    t = k.f("Trestle_Low", 0, .3, 0)
    k.on(t, "Basket_Persimmon", 0, 0, 0)
    k.f("Shrine_Wayside", 1.2, .5, 0)
    k.f("Bench_Stone", -1.4, .4, 0)
    k.f("Basket_Lidded", .1, -.55)
    k.f("Banner_Pole_Ochre", 2.1, .3)


LIB = {
    "D1": [freight_wall, covered, cases, casks, bales, spar, sail_yard, nets, fishery, covered, freight_wall, cartload],
    "D2": [packing_tent, empties, dye_field, porters, cartload, bench_repair, grain, cook_corner, greens_stall, cloth_stall, ware_tent, reed_corner, covered, fishery, casks],
    "D3": [queue_load, held_goods, cases, clerks, waiting, cartload, porters],
    "D4": [bamboo_yard, paper_yard, parasol_yard, silk_lines, tea_seats, woodpile, reed_corner, empties, cook_corner, garden],
    "D5": [washing, drying, woodpile, yarn, garden, potter, dye_field, reed_corner],
    "D6": [woodpile, nets, fishery, offerings, garden, waiting],
}
WHARF = [freight_wall, covered, cases, spar, bales, casks, sail_yard, nets]


def make(fn, rng, ceiling=5.0):
    k = K(fn.__name__, ceiling)
    fn(k, rng)
    if rng.random() < .5:
        k.flip()
    return k
