"""Frontages, courts and working grounds.

  python -m tools.shuangjin.dressing.streets [site ids...]    with ids: reports only
  python -m tools.shuangjin.dressing.streets --reseat [--dry-run]    refit the current dressed sites after FBX changes
  python -m tools.shuangjin.dressing.streets --update [site ids...] [--dry-run]    the same, and compose again what no longer holds:
        sites in a probed route, fronts that no longer fit a changed shell, the named sites (Yard_Quay, D1-08_Front, Ground_8_10)

Frontages are composed in the lot's own frame. Courts and yards are written by hand in plan metres.
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")


import math
import random
import sys
from functools import lru_cache

import numpy as np

from tools.shuangjin.common import cache_data, frame
from tools.shuangjin.dressing import compose, infill, library, night, recipes as R, shells, sites
from tools.shuangjin.dressing.compose import Item, K, info
from tools.shuangjin.dressing.landmark_rooms import SHOP, Set

OUT = frame.ROOT / "Saved/dressing/streets.sjc"
SIDE = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}
FACE = {"S": 0.0, "W": 90.0, "N": 180.0, "E": 270.0}


# -- rays against a shell --------------------------------------------------------------------------------------------------------
@lru_cache(28)
def shell_tris(lot_id):
    from tools.shuangjin.dressing.quick import Tris
    m = shells.mesh(lot_id)
    return None if m is None else Tris(m).p * [1, -1, 1]


def ray(lot_id, o, d, far=6.0):
    """Distance from o along d to the shell, in the lot frame (east, south, up)."""
    t = shell_tris(lot_id)
    if t is None:
        return None
    o, d = np.asarray(o, float), np.asarray(d, float)
    e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    h = np.cross(d, e2)
    a = (e1 * h).sum(1)
    ok = np.abs(a) > 1e-10
    f = np.where(ok, 1 / np.where(ok, a, 1), 0)
    s = o - t[:, 0]
    u = f * (s * h).sum(1)
    q = np.cross(s, e1)
    v = f * (q @ d)
    w = f * (e2 * q).sum(1)
    hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (w > 1e-4) & (w < far)
    return float(w[hit].min()) if hit.any() else None


# -- frontages ---------------------------------------------------------------------------------------------------------------------
def front_rect(q, depth):
    """Strip of ground outside the door wall."""
    w, d = q["w"] / 2, q["d"] / 2
    return {"S": [-w, d + .02, w, d + depth], "N": [-w, -d - depth, w, -d - .02], "E": [w + .02, -d, w + depth, d], "W": [-w - depth, -d, -w - .02, d]}[q["door"]]


def solid_spans(q):
    """Where the front is wall and where it is open porch, as window openings the composer keeps tall things away from."""
    n = np.array(SIDE[q["door"]], float)
    t = np.array([-n[1], n[0]])
    half, depth = (q["w"] / 2, q["d"] / 2) if q["door"] in "NS" else (q["d"] / 2, q["w"] / 2)
    hs = [h * [1, -1, 1] for h in shells.mesh(q["id"]).hulls]
    ab = [(h.min(0), h.max(0)) for h in hs]
    side = {"N": "S", "S": "N", "E": "W", "W": "E"}[q["door"]]
    out = []
    for x in np.arange(-half + .15, half, .3):
        p = t * x + n * (depth - .2)
        if not any(a[0] < p[0] < b[0] and a[1] < p[1] < b[1] and a[2] < 1.2 < b[2] for a, b in ab):
            out.append({"kind": "window", "side": side, "at": [float(v) for v in t * x + n * depth], "width": .3, "sill": .55, "head": 9, "keepout": [0, 0, 0, 0]})
    return out, side


GOODS = {   # what spills out of the door, by trade family. Each entry is one cluster with a reason to be there.
    "Tea": ["empties", "carry_chests", "nested"], "Porcelain": ["crates", "jars", "straw"], "Dye": ["dye_rack", "vats"], "Cook": ["eat_out", "fuel", "jars"], "Noodle": ["eat_out", "jars"], "Dumpling": ["eat_out", "fuel"],
    "Cake": ["eat_out", "greens"], "Grain": ["sacks", "cart", "sacks"], "Lantern": ["lanterns", "poles"], "Frame": ["split_out", "poles"], "Wick": ["jars", "cotton"], "Silk": ["frames_out", "poles"], "Shears": ["paper_out", "poles"],
    "Brush": ["paper_out", "seat"], "Ink": ["jars", "seat"], "Book": ["paper_out", "seat"], "Parasol": ["parasols", "poles"], "Fan": ["paper_out", "seat"], "Guard": ["grind_out", "water"], "Gourd": ["herbs_out", "seat"],
    "Incense": ["offer_out", "seat"], "Tailor": ["line", "seat"], "Sandal": ["reeds", "seat"], "Boot": ["reeds", "seat"], "Seal": ["seat", "pots"], "Coin": ["seat", "carry_chests"], "Account": ["seat", "pots"], "Survey": ["poles", "seat"],
    "Ship": ["rope", "anchor"], "Scale": ["freight", "carry_chests"], "Tally": ["freight", "poles"], "Paper": ["paper_out", "cart"], "Courier": ["carry_chests", "seat", "water"], "Inn": ["seat", "water", "pots"], "Sword": ["staffs", "seat"],
    "Rope": ["rope", "cart"], "Net": ["nets", "crab"], "Teahouse": ["seat", "fuel"]}
HOMES = {"Weaver": ["line", "dry", "pots"], "Loom": ["line", "seat"], "Silk": ["trays", "line"], "Dyers": ["dye_rack", "vats"], "Silk dyer": ["dye_rack", "vats"], "Reed": ["reeds", "dry"], "Potter": ["jars", "clay", "fuel"],
         "Orchard": ["dry", "baskets", "ladder", "trays"], "Family": ["line", "pots", "greens"], "Courtyard": ["pots", "seat"], "Guide": ["seat", "staffs"], "Keeper": ["fuel", "water", "line"], "Watch": ["fish", "fuel", "nets"], "Tea shelter": ["seat", "water"]}
REPAIR = ["tiles", "plaster", "duckboard", "boards", "ladder", "planks"]


def cluster(name, r, rng):
    k = K(name, 3.0)
    if name == "empties":
        a = k.w("TeaChest_Empty", -.75, rng.uniform(-5, 5))
        b = k.w("TeaChest_Tipped", 0, rng.uniform(-6, 6))
        k.on(b, "TeaChest_Nested", 0, 0, 4)
        k.w("TeaChest_Empty", .74, rng.uniform(-8, 8))
        del a
    elif name == "carry_chests":
        k.w("Carry_Pole_Chests", 0, rng.uniform(-3, 3), gap=.1)
    elif name == "nested":
        k.w("TeaChest_Nested", 0, 2)
        k.w("Broom", .6)
    elif name == "crates":
        a = k.w("Crate", -.5, rng.uniform(-4, 4))
        k.on(a, "Basket_Round", 0, 0, 0)
        k.w("Crate", .5, rng.uniform(-4, 4))
    elif name == "straw":
        k.w("Basket_Tall", 0)
        k.w("Reed_Bundle", .9, 90, y=-.35)
    elif name == "jars":
        k.w("Jar_Water", -.5)
        k.w("Rain_Barrel" if rng.random() < .5 else "Tub", .42)
    elif name == "dye_rack":
        k.w("Dye_Rack", gap=.25)
    elif name == "vats":
        k.w("Dye_Vat_Indigo", -.65, gap=.08)
        k.w("Dye_Vat_Ochre", .65, gap=.08)
    elif name == "eat_out":
        t = k.w("Table_Square", 0, gap=.55)
        k.on(t, "Bowls_Served", .05, -.15, 10)
        k.on(t, "Chopstick_Jar", -.3, .25, 0)
        k.w("Bench", 0, gap=.1)
        k.f("Bench", .1, -2.0, 4)
    elif name == "fuel":
        k.w("Firewood")
    elif name == "greens":
        k.w("Basket_Greens", -.35)
        k.w("Basket_Persimmon", .35)
    elif name == "sacks":
        k.w("Sack_Pile")
    elif name == "cart":
        k.w("Handcart", 0, 90)
    elif name == "lanterns":
        k.w("Splints_Bamboo", -.4)
        k.w("Basket_Tall", .4)
    elif name == "split_out":
        k.w("Splint_Bench", 0, gap=.3)
        k.f("Stool_Work", .1, -1.15)
    elif name == "poles":
        k.w("Poles_Bamboo", gap=0)
    elif name == "cotton":
        k.w("Basket_Cotton", -.32)
        k.w("Basket_Lidded", .36)
    elif name == "frames_out":
        k.w("Rack_Clothes", gap=.1)
    elif name == "paper_out":
        k.w("Crate", 0, rng.uniform(-4, 4))
        k.w("Shutters_Stacked", .75, gap=0)
    elif name == "parasols":
        k.w("Parasol_Open" if rng.random() < .6 else "Parasol_Red", 0, gap=.05)
    elif name == "grind_out":
        k.w("Grindstone", 0, 90, gap=.1)
        k.w("Bucket", .7)
    elif name == "herbs_out":
        t = k.w("Trestle_Low")
        k.on(t, "Tray_Tea", 0, 0, 20)
    elif name == "offer_out":
        t = k.w("Trestle_Low")
        k.on(t, "Basket_Persimmon", 0, .0, 0) if rng.random() < .5 else k.on(t, "Tray_Empty", 0, 0, 0)
    elif name == "line":
        k.w("Laundry_Line", gap=.35)
    elif name == "reeds":
        k.w("Reed_Bundle", 0, 90, gap=.05)
        k.w("Reed_Bundle", .15, 88, gap=.55)
    elif name == "marked":                                         # the customs tag has arrived: chest at the door, tallies on the lid
        c = k.w("TeaChest_Full", -.55, 3)
        k.on(c, "Tally_Bundle", 0, 0, 64)
        k.w("Bench", .5)
    elif name == "seat":
        b = k.w("Bench_Stone" if rng.random() < .35 else "Bench", gap=.08)
        if rng.random() < .55:
            k.on(b, rng.choice(("Hat_Straw", "Cups_Two", "Basket_Round")), rng.uniform(-.25, .25), 0, rng.uniform(-15, 15))
    elif name == "pots":
        k.w("Flowerpot", -.3)
        k.w("Flowerpot", .28, y=-.42)
    elif name == "water":
        k.w("Rain_Barrel", 0)
        k.w("Bucket", .65)
    elif name == "rope":
        k.w("Rope_Coil_Heavy", 0, 180)
    elif name == "anchor":
        k.w("Anchor", 0)
    elif name == "freight":
        k.w("Pallet_Freight", 0)
        k.on(0, "TeaChest_Full", -.35, 0, 2)
        k.on(0, "Crate", .34, 0, 90)
    elif name == "staffs":
        k.w("Bench", 0)
        k.on(0, "Coat_On_Seat", .2, 0, 0)
    elif name == "nets":
        k.w("Net_Heap", 0, gap=.1)
        k.f("Stool_Work", .9, -.45)
    elif name == "crab":
        k.w("Crab_Pots")
    elif name == "dry":
        b = k.w("Rack_Drying", gap=.12)
        for t in (0, 1):
            for x in (-.5, .48):
                k.on(b, rng.choice(("Tray_Persimmon", "Tray_Chilli", "Tray_Persimmon", "Tray_Empty")), x, 0, rng.uniform(0, 90), t)
    elif name == "trays":
        t = k.w("Trestle_Low", gap=.1)
        k.on(t, "Tray_Persimmon", 0, 0, 15)
        k.f("Tray_Chilli", 1.05, -.5)
    elif name == "baskets":
        k.w("Basket_Stack", -.4)
        k.w("Basket_Tall", .4)
    elif name == "ladder":
        k.w("Ladder", gap=0)
        k.w("Bucket", .5)
    elif name == "clay":
        k.w("Planks_Stack", gap=.1)
        k.on(0, "Clay_Drying", -.3, 0, 0)
    elif name == "fish":
        k.w("Fish_Rack", gap=.15)
    elif name == "tiles":
        k.w("Repair_Tiles")
    elif name == "plaster":
        k.w("Repair_Plaster", gap=.12)
    elif name == "duckboard":
        k.w("Mat_Drain", gap=.05)
    elif name == "boards":
        k.w("Shutters_Stacked", gap=0)
    elif name == "planks":
        k.w("Trestle", 0, gap=.2)
        k.w("Sack_Patched", 1.1, 80)
    else:
        raise ValueError(name)
    return k


SPARE = 40                                     # generated pieces, of some eight thousand, that may be dropped after seating
LOW = {"ladder": "duckboard", "boards": "planks", "poles": "seat"}      # what to do where there is no wall to lean on


def frontage(q, rng):
    """One trade, one repair, one interrupted task. Then stop: the wall between is worth more empty."""
    T = R.trade(q["use"])
    use = q["use"].replace("\u2019", "'")
    margin = q["pad"]["margin"]["NSEW".index(q["door"])]
    depth = min(3.6, max(1.6, margin + .9))
    spans, side = solid_spans(q)
    L = shells.published()[q["id"]]
    keep = [L["steps"]["rect"]] if L.get("steps") else []
    r = sites.Site(q, f"{q['id']}_Front", front_rect(q, depth), rng, "front", 2.7, spans, keep)
    more = {"D1": ["sacks", "crates", "rope", "jars", "freight"], "D2": ["empties", "crates", "greens", "jars", "seat", "sacks"], "D3": ["freight", "seat", "crates", "pots"], "D4": ["pots", "seat", "crates", "water", "poles"],
            "D5": ["pots", "water", "greens", "baskets", "fuel"], "D6": ["fuel", "water", "pots", "seat"]}[q["id"][:2]]
    want = list(GOODS.get(T.get("sign"), [])) if T["kind"] not in ("home", "watch") else list(next(v for k, v in HOMES.items() if k in use))
    rng.shuffle(want)
    if q["id"] == "D3-21":
        want.insert(0, "marked")                                   # end of the walk that starts on the pan in y_scale
    want += [g for g in rng.sample(more, len(more)) if g not in want]
    n = 0
    loud = {"D1": 5, "D2": 6, "D3": 4, "D4": 5, "D5": 4, "D6": 3}[q["id"][:2]]
    for g in want:
        if n < loud and r.wall(cluster(g, r, rng), sides=side, corner=1.2):
            n += 1
    if T.get("sign") and T["kind"] != "office" and rng.random() < .55:     # a banner at the lane edge says what the sign says, from further off
        k = K("banner", 5.0)
        k.f(rng.choice(("Banner_Pole_Indigo", "Banner_Pole_Ochre", "Banner_Pole_Flax")), 0, 0, 0)
        r.ceiling = 5.2
        r.free(k, clear=.0, reach=9, yaws=(FACE[q["door"]] + 90, FACE[q["door"]] - 90))
        r.ceiling = 2.7
    if n == 0:                                                     # a strip too narrow or too steep for a job: the small signs of a household
        for g in ("Flowerpot", "Broom", "Bucket", "Basket_Round", "Flowerpot"):
            k = K(g, 3.0)
            k.f(g, 0, 0, rng.uniform(-20, 20))
            n += info(g)["mount"] != "lean" and r.free(k, clear=.0, reach=9)
    fix = REPAIR[(int(q["id"][-2:]) * 5 + ord(q["id"][1])) % len(REPAIR)]
    for g in (fix, LOW.get(fix, "duckboard"), "tiles", "duckboard"):
        if r.wall(cluster(g, r, rng), sides=side, corner=.6):
            break
    if n < loud - 1:                                               # the front is short: the job goes round the corner of the steps
        for g in rng.sample(["pots", "water", "seat", "nested" if q["id"][:2] in ("D1", "D2", "D3") else "greens"], 4)[:1 if n else 3]:
            if r.wall(cluster(g, r, rng), sides=side):
                break
    r.fails.clear()
    if q["id"][:2] in ("D1", "D2") or q["id"][:2] == "D4" and rng.random() < .4:
        r.items += awning(q, spans, rng)
    cloth = infill.beam_cloth(q, L, T, rng, ray, SIDE) if q["family"] != "shed" else []
    hung = hooks(q, L, T, rng)
    lamp = [it for it in hung if it.role == "threshold"]           # the bay that carries the lantern has no curtain or blind
    r.items += [it for it in cloth if not any(clash(it, o) for o in lamp)] + hung
    return r


def clash(a, b, gap=.04):
    """Whether the boxes of two hung pieces meet."""
    p, q = a.corners(), b.corners()
    (a0, a1), (b0, b1) = a.zr(), b.zr()
    return bool((p.max(0) > q.min(0) - gap).all() and (q.max(0) > p.min(0) - gap).all() and a1 > b0 - gap and b1 > a0 - gap)


def awning(q, spans, rng):
    """Cloth over the goods where the front is solid wall wide enough to carry the rail."""
    n = np.array(SIDE[q["door"]], float)
    t = np.array([-n[1], n[0]])
    half, depth = (q["w"] / 2, q["d"] / 2) if q["door"] in "NS" else (q["d"] / 2, q["w"] / 2)
    names = ["Awning_Flax", "Awning_Flax_Patched", "Awning_Paper", "Awning_Indigo"]
    rng.shuffle(names)
    for name in names[:3]:
        w = info(name)["max"][0] + .05
        for x in rng.sample(list(np.arange(-half + w, half - w, .3)), k=min(6, max(0, int((2 * half - 2 * w) / .3)))):
            hit = []
            for u in (-w * .9, 0, w * .9):
                p = t * (x + u) + n * (depth + 1.6)
                hit.append(ray(q["id"], (p[0], p[1], 2.42), (-n[0], -n[1], 0), 2.6))
            if None in hit or max(hit) - min(hit) > .03 or max(hit) > 1.9:
                continue
            c = t * x + n * (depth + 1.6 - max(hit))
            drop = c + n * 1.15
            if float(sites.street_gap(*frame.lot_to_plan(q, *drop))) < .1 or ray(q["id"], (c[0] + n[0] * .6, c[1] + n[1] * .6, 1.75), (0, 0, 1), .75) is not None:
                continue
            return [Item(name, float(c[0]), float(c[1]), 2.42, FACE[q["door"]], None, None, "hook")]
    return []


def hooks(q, L, T, rng):
    """Signs on arms, lanterns only at lit thresholds, blinds and cloth on upper rails."""
    out = []
    home, lit = night.plan()
    n = np.array(SIDE[q["door"]], float)
    yaw = FACE[q["door"]]
    seen, lamp = False, False
    rails = 0
    for h in L.get("hooks", []):
        e, s, z = h["at"]
        if h["kind"] == "sign" and T.get("sign") and not seen:
            o = np.array([e, s, z]) + np.array([n[0], n[1], 0]) * 1.2
            d = ray(q["id"], o, (-n[0], -n[1], 0), 2.0)
            if d is None:
                continue
            p = o - np.array([n[0], n[1], 0]) * d
            out.append(Item("Sign_Arm", p[0], p[1], z, yaw, None, None, "hook"))
            c = p + np.array([n[0], n[1], 0]) * .45
            out.append(Item(f"Sign_{T['sign']}", c[0], c[1], z - .03, yaw + 90, -1, None, "hook"))
            seen = True
        elif h["kind"] == "lantern" and q["id"] in lit and not lamp:
            kind = lit[q["id"]]
            up = ray(q["id"], (e, s, z), (0, 0, 1), 1.6)
            if up is None:
                continue
            if kind == "Red_Pair":
                z = z + up - .06
                up = .06
            out.append(Item(f"Lantern_{kind}", e, s, z, yaw, None, "threshold", "hook"))
            if up > .02:
                out.append(Item("Hook_Cord", e, s, z, 0, len(out) - 1, None, "cord", (1, 1, round(up, 3))))
            lamp = True
        elif h["kind"] == "rail" and rails < 2 and rng.random() < .7:
            up = ray(q["id"], (e, s, z), (0, 0, 1), 1.5) or 0.0
            p = "Cloth_Wall_Indigo" if T.get("sign") == "Dye" or "dye" in str(T.get("craft")) else rng.choice(("Blind_Rolled", "Blind_Rolled", "Blind_Bamboo", "Cloth_Wall_Ochre"))
            low = -info(p)["min"][2]
            zz = z + up - .03
            if zz - low > z - 2.35 + .75:                          # stays clear of the rail and of heads
                out.append(Item(p, e, s, zz, yaw, None, None, "hook"))
                rails += 1
    return out


# -- courts and yards, plan metres --------------------------------------------------------------------------------------------------------
class Yard(Set):
    """Helpers in plan metres on a yaw-0 site whose origin is the envelope corner."""

    def free(self, k, e, s, yaw=0.0, near=2.2):
        r = self.r
        n = len(r.fails)
        if r.at(k, e, s, yaw) or r.free(k, near=(e, s), yaws=(yaw, yaw + 90), clear=.2, reach=near):
            del r.fails[n:]
            return True
        return False

    def set(self, k, e, s, yaw=0.0):
        """Exactly here or not at all. A handoff has a direction, so none of its stations may wander."""
        return self.free(k, e, s, yaw, near=0)

    def many(self, prop, spots, **kw):
        for q in spots:
            self.thing(prop, *q, **kw)

    def thing(self, prop, e, s, yaw=0.0, on=(), near=1.6, gap=None):
        k = self.k(prop)
        i = k.f(prop, 0, 0, 0)
        for q in on:
            k.on(i, *q)
        return self.free(k, e, s, yaw, near)


    def fill(self, names, spots, near=2.6):
        """Second pass along the working edges: whole clusters from the frontage library, each near a named point."""
        for i, (e, s, yaw) in enumerate(spots):
            n = len(self.r.fails)
            k = cluster(names[i % len(names)], self.r, self.r.rng)
            if any(info(p["prop"])["mount"] == "lean" for p in k.parts):
                continue
            my = np.mean([p["y"] for p in k.parts if p["base"] is None])
            for p in k.parts:
                p["y"] -= my
            if not self.free(k, e, s, yaw, near):
                del self.r.fails[n:]


def ring(x0, y0, x1, y1, step, inset=.9):
    """Points round the inside of a rectangle, each turned to face the middle."""
    out = [(x, y0 + inset, 0) for x in np.arange(x0 + 1.4, x1 - 1, step)] + [(x1 - inset, y, 90) for y in np.arange(y0 + 1.6, y1 - 1, step)]
    return out + [(x, y1 - inset, 180) for x in np.arange(x1 - 1.4, x0 + 1, -step)] + [(x0 + inset, y, 270) for y in np.arange(y1 - 1.6, y0 + 1, -step)]


def y_hoist(q, r):
    """Sling to pallet to cart. The chest that has just landed still has the sling under it."""
    q.thing("Pallet_Freight", 41.8, 222.4, 15, [("TeaChest_Full", -.36, .05, 0), ("TeaChest_Full", .36, .02, 3)])
    q.thing("Sling_Empty", 40.6, 220.6, 40)
    q.thing("Handcart_Loaded", 46.8, 222.6, 80)
    q.free(R.stack(r, "TeaChest_Full", 5), 45.0, 230.6, 180)
    q.thing("Pallet_Freight", 49.6, 230.6, 0, [("Crate", -.3, 0, 90), ("Barrel", .4, 0, 0)])
    q.thing("Rope_Coil_Heavy", 39.6, 235.6)
    q.thing("Sack_Pile", 45.8, 236.2, 90)
    q.thing("Trestle", 48.6, 227.6, 90)
    q.thing("Rope_Coil", 44.4, 219.4, 60)
    q.thing("Rain_Barrel", 51.4, 231.8)
    q.fill(["sacks", "rope", "crates", "freight", "nested", "cart"], [(50.4, 219.2, 0), (52.4, 224.0, 90), (52.6, 229.4, 90), (51.8, 236.6, 90), (42.6, 238.2, 180), (47.4, 238.4, 180)])
    q.free(R.stack(r, "TeaChest_Full", 5), 47.2, 219.0, 0)                                  # the day's landing, waiting for carts
    q.free(R.stack(r, "Crate", 5), 50.6, 226.0, 90, 3)
    q.free(R.stack(r, "TeaChest_Full", 3), 49.6, 234.8, 180, 3)
    q.fill(["jars", "sacks", "baskets", "crates"], [(43.6, 218.6, 0), (52.4, 233.2, 90), (44.8, 239.0, 180), (40.4, 238.0, 180)], 3.2)


def y_freight(q, r):
    """Freight court: loads sorted into three lanes for the island road."""
    q.free(R.stack(r, "TeaChest_Full", 5), 74.6, 224.2, 0)
    q.free(R.stack(r, "TeaChest_Full", 5), 77.2, 224.0, 0)
    q.free(R.stack(r, "Crate", 5), 80.2, 223.2, 0)
    q.thing("Handcart", 86.6, 223.6, 250)
    q.thing("Pallet_Freight", 72.2, 232.4, 0, [("Sack_Full", -.3, .24, 0), ("Sack_Patched", -.3, -.25, 0), ("Barrel", .45, 0, 0)])
    q.thing("Pallet_Freight", 70.0, 233.4, 90, [("TeaChest_Full", 0, 0, 4)])
    q.thing("Weights_Stone", 73.9, 233.4)
    k = q.k("wharf tally")
    t = k.f("Table_Long", 0, 0, 0)
    k.on(t, "Ledger_Open", -.35, 0, 0)
    k.on(t, "Tally_Bundle", .25, .05, 80)
    k.on(t, "Counter_Balance", .65, 0, 0)
    k.f("Stool_Square", -.2, .75, 10)
    q.free(k, 85.0, 220.6, 342)
    q.thing("Bench_Long", 66.0, 222.4, 0, [("Hat_Straw", .5, 0, 0)])
    q.free(R.stack(r, "Crate", 3), 58.6, 220.6, 0)
    q.thing("Barrel", 56.9, 221.8, near=2.5)
    q.thing("Barrel", 61.4, 221.0)
    q.thing("Carry_Pole_Chests", 63.2, 224.6, 8)
    q.fill(["sacks", "crates", "nested", "jars", "freight", "rope", "sacks", "empties"], [(64.8, 219.6, 0), (68.6, 218.6, 0), (78.4, 219.0, 0), (89.8, 221.8, 90), (76.8, 234.4, 180), (80.2, 233.8, 180), (66.4, 235.0, 180), (58.2, 234.4, 180), (90.4, 227.0, 90)])


def y_haul(q, r):
    """Boat haul and repair yard: a skiff in frame, planks seasoning, pitch warm on three stones, the caulker's stool."""
    q.thing("Boat_Ribs", 62.4, 276.2, 68, near=5)
    q.thing("Planks_Stack", 58.6, 287.8, 80, near=4)
    q.thing("Planks_Stack", 60.4, 288.6, 82, near=4)
    q.thing("Trestle", 64.0, 281.4, 20, near=3)
    q.thing("Trestle", 64.6, 283.0, 24, near=3)
    q.thing("Pitch_Pot", 59.8, 280.8, near=3)
    q.thing("Bucket", 60.9, 281.2)
    q.thing("Stool_Work", 60.9, 278.9)
    k = q.k("caulker's bench")
    t = k.f("Table_Work", 0, 0, 0)
    k.on(t, "Tools_Bench", .1, 0, 0, 0)
    k.f("Stool_Work", -.5, -.8)
    q.free(k, 60.6, 268.6, 30, 3)
    q.thing("Net_Heap", 55.8, 291.2, 20, near=4)
    q.thing("Anchor", 53.4, 300.2, 60, near=4)
    q.thing("Rope_Coil_Heavy", 54.6, 296.4, near=3)
    q.thing("Sail_Folded", 59.0, 297.4, 85, near=3)
    q.thing("Crab_Pots", 52.0, 303.6, near=3)
    q.thing("Fish_Rack", 58.4, 303.4, 80, near=4)
    q.thing("Basket_Fish", 60.0, 304.8, near=3)
    q.thing("Bench_Stone", 66.6, 310.6, 0, near=3)
    k = q.k("trade awning, yard")
    t = k.f("Table_Long", 0, 0, 0)
    k.on(t, "Basket_Fish", -.5, 0, 0)
    k.on(t, "Counter_Balance", .3, 0, 0)
    k.f("Tub", 1.4, .1)
    q.free(k, 66.0, 303.2, 10, 1.5)
    q.fill(["planks", "rope", "crab", "fuel", "nets", "crates", "jars", "anchor"], [(56.8, 283.6, 270), (66.6, 288.0, 90), (54.2, 288.0, 270), (67.4, 294.6, 90), (51.4, 297.4, 270), (56.6, 309.8, 180), (52.6, 308.4, 180), (68.0, 306.8, 90), (62.2, 298.0, 0)])
    q.fill(["planks", "crates", "rope", "sacks", "baskets", "nets", "fish", "fuel"], [(64.8, 272.4, 0), (56.4, 279.2, 270), (60.8, 284.4, 0), (56.2, 294.4, 270), (63.4, 288.6, 0), (60.4, 292.8, 0), (57.4, 300.6, 270), (63.8, 307.0, 180)], 3.4)
    q.free(R.stack(r, "Crate", 3), 66.8, 283.4, 90, 3)


def y_west_awning(q, r):
    k = q.k("chandler's awning")
    t = k.f("Table_Long", 0, 0, 0)
    k.on(t, "Cloth_Folded_Flax", -.5, 0, 0)
    k.on(t, "Tools_Bench", .3, 0, 0)
    k.f("Rope_Coil", -1.6, .2)
    k.f("Sail_Bolt", 1.4, .7, 80)
    q.free(k, 59.0, 266.5, 300, 1.5)
    q.thing("Barrel", 56.6, 268.4, near=2)


def stall(q, e, s, yaw, kind, goods, near=7.0):
    k = q.k(f"stall {kind}")
    b = k.f(kind, 0, 0, 0)
    x = -.75
    for g in goods:
        lo, hi = info(g)["min"], info(g)["max"]
        w = hi[0] - lo[0]
        k.on(b, g, x + w / 2 - (lo[0] + hi[0]) / 2, 0 if hi[1] - lo[1] > .5 else .05, 0)
        x += w + .1
    r, n = q.r, len(q.r.fails)                                     # the lanes cut the court into triangles: stalls line up with them
    if r.at(k, e, s, yaw) or r.free(k, near=(e, s), yaws=(yaw, yaw + 50, yaw - 17, yaw + 90), clear=.35, reach=near):
        del r.fails[n:]
        return True
    return False


def y_market(q, r):
    """Market court: a ring of stalls round an empty middle. One is shut, one seller has stepped away."""
    stall(q, 153.6, 248.0, 0, "Stall_Flax", ["Stall_Goods_Greens"])
    stall(q, 157.3, 248.2, 0, "Stall_Indigo", ["Basket_Fish", "Counter_Balance"])
    stall(q, 153.6, 259.6, 180, "Stall_Bare", [])
    q.thing("Bench", 154.6, 257.4, 180, [("Coat_On_Seat", .1, 0, 0)], near=5)
    stall(q, 156.0, 252.6, 0, "Stall_Indigo", ["Bolts_Stack", "Cloth_Folded"])          # an island of two, back to back
    stall(q, 156.0, 254.9, 180, "Stall_Flax", ["Bowls_Stack", "Porcelain_Mixed"])
    stall(q, 158.4, 259.8, 180, "Stall_Flax", ["Steamer_Open", "Steamer_Stack"])
    q.thing("Bench", 158.6, 257.4, 0, near=1.5)
    q.thing("Crate_Porcelain", 153.6, 255.6, 80, near=1.5)
    q.thing("TeaChest_Tipped", 160.2, 255.8, 30, near=2)
    k = q.k("ceramics counter under the awning")
    t = k.f("Table_Long", 0, 0, 0)
    k.on(t, "Bowls_Stack", -.55, .05, 0)
    k.on(t, "Plate_Stand", .05, .08, 0)
    k.on(t, "Vase_Tall", .5, 0, 0)
    k.f("Crate_Porcelain", 1.5, .1, 80)
    q.free(k, 163.2, 258.6, 90, 1.2)
    k = q.k("tea by the packet")
    t = k.f("Table_Long", 0, 0, 0)
    k.on(t, "TeaPacket_Stack", -.5, .02, 0)
    k.on(t, "Counter_Balance", .1, 0, 0)
    k.f("TeaChest_Open", 1.35, .1, 8)
    k.f("TeaChest_Empty", -1.4, .15, -6)
    q.free(k, 163.5, 249.5, 90, 1.2)
    k = q.k("ground seller")
    m = k.f("Spread_Ochre", 0, 0, 0)
    k.f("Basket_Persimmon", -.42, .1)
    k.f("Basket_Greens", .3, .15)
    k.f("Stool_Work", .0, .85)
    del m
    q.free(k, 160.2, 253.6, 90, 2.5)
    q.thing("Carry_Pole", 161.0, 261.0, 20, near=2.5)
    q.thing("Rain_Barrel", 147.9, 259.8, near=2)
    q.thing("Basket_Stack", 160.4, 247.4, near=2)
    q.fill(["greens", "jars", "empties", "seat", "crates", "baskets", "carry_chests", "nested"], ring(146, 245, 165.5, 262.4, 3.6))


def y_quay(q, r):
    """East quay: what the lighters bring up. Packing tables under the big awnings, baskets going back empty."""
    k = q.k("packing table, large awning")
    t = k.f("Table_Long", 0, .3, 0)
    k.on(t, "TeaPacket_Stack", -.55, 0, 0)
    k.on(t, "Paper_Stack", .1, 0, 5)
    k.f("TeaChest_Open", 1.5, .35, 4)
    k.f("TeaChest_Empty", 1.6, -.45, -8)
    k.f("Stool_Work", -.1, -.55, 0)
    q.free(k, 204.1, 262.5, 90, 1.5)
    k = q.k("fish under the awning")
    t = k.f("Table_Long", 0, 0, 0)
    k.on(t, "Basket_Fish", -.45, 0, 0)
    k.on(t, "Tray_Fish", .35, 0, 0)
    k.f("Tub", 1.35, .1)
    q.free(k, 203.2, 250.6, 90, 1.5)
    k = q.k("cloth seller")
    t = k.f("Table_Long", 0, 0, 0)
    k.on(t, "Bolts_Stack", -.4, 0, 0)
    k.on(t, "Cloth_Folded", .5, 0, 0)
    q.free(k, 192.0, 264.0, 0, 1.2)
    q.free(R.stack(r, "Crate", 5), 199.4, 249.6, 0)
    q.thing("Pallet_Freight", 199.6, 257.4, 90, [("Crate", -.3, 0, 90), ("Sack_Full", .4, 0, 90)], near=3)
    q.thing("Handcart", 196.6, 260.4, 15, near=3)
    q.thing("Basket_Stack", 201.4, 255.0, near=2)
    q.thing("Basket_Tall", 202.0, 256.2, near=2)
    q.thing("Rope_Coil", 207.2, 254.0, near=2)
    q.thing("Rope_Coil_Heavy", 206.6, 260.0, near=2)
    q.thing("Net_Heap", 207.0, 276.4, 80, near=4)
    q.thing("Crab_Pots", 205.8, 279.6, near=4)
    q.fill(["sacks", "crates", "empties", "rope", "nested", "jars", "crab", "baskets"], [(189.6, 262.0, 270), (190.4, 249.0, 0), (194.0, 247.0, 0), (209.6, 252.6, 90), (209.4, 267.0, 90), (208.8, 273.6, 90), (199.0, 266.4, 180), (203.4, 270.0, 0), (201.6, 274.8, 270), (207.4, 282.0, 180), (196.2, 266.0, 180)])
    q.fill(["sacks", "crates", "empties", "greens", "jars", "freight"], [(193.0, 251.6, 0), (196.8, 247.6, 0), (206.4, 268.6, 90), (200.8, 279.4, 270), (205.2, 246.6, 0), (199.0, 271.4, 270)], 3.2)
    q.free(R.stack(r, "TeaChest_Full", 5), 207.6, 258.2, 90, 3)


def y_south_turn(q, r):
    """The market turn: a rope pulled taut over a wet sill, the porcelain packer just out of the way."""
    k = q.k("last counter before the bridge")
    t = k.f("Table_Long", 0, 0, 0)
    k.on(t, "Bowls_Stack", -.4, 0, 0)
    k.on(t, "Jars_Shelf", .45, 0, 0)
    k.f("Crate_Porcelain", 1.35, .0, 90)
    q.free(k, 170.2, 319.0, 162, 1.5)
    q.thing("Rope_Coil", 175.6, 316.4, near=4)
    q.thing("Bench_Stone", 171.4, 322.4, 340, near=3)
    q.thing("Carry_Pole", 167.4, 322.6, 100, near=4)
    q.fill(["empties", "jars", "greens", "rope"], [(172.4, 314.4, 0), (177.6, 319.4, 90), (170.6, 326.4, 180), (174.6, 321.4, 90)])


def y_scale(q, r):
    """The chest the whole queue is waiting for, on the pan of the yard scale."""
    r.items.append(Item("TeaChest_Full", 165.1, 86.4, .345, 4, None, "service", "built"))
    r.items.append(Item("Tally_Bundle", 165.08, 86.42, .345 + info("TeaChest_Full")["tops"][-1][4], 64, 0, None, "on"))
    r.items.append(Item("Ledger_Open", 167.55, 84.85, .89, 0, None, "records", "built"))            # the steelyard's own tally shelf
    r.items.append(Item("Tally_Bundle", 168.1, 84.86, .89, 78, None, "records", "built"))
    r.items.append(Item("Weights_Stone", 167.9, 87.95, 0, 0))                                        # along the south side, out of the bearers' way


def y_inspection(q, r):
    """One consignment, read from east to west. The queue waits north of the street with its shafts toward the scale. A weighed
    chest gets a bundle of tallies on its lid. The same chest is set down again at the inspector's table, where the ledger is open
    and the seal wet, and leaves by the west end for the cutter's counter at D3-21. Only tagged chests stand past the scale.

    Kept open: the freight road, the way to the Customs House door at E158, the dry strip under its eaves, and two metres south
    of the street for whoever is not waiting."""
    q.set(tagged(q, "next on the scale", "Handcart_Loaded"), 160.6, 87.6, 270)                  # shafts to the pan
    q.set(tagged(q, "carrier in the queue", "Carry_Pole_Chests"), 155.1, 88.3, 2)
    q.set(tagged(q, "cart in the queue", "Handcart", ("Barrel", 0, -.24), ("Barrel", 0, .46)), 151.2, 88.0, 270)
    q.set(tagged(q, "asleep on the sacks", "Sack_Pile"), 147.5, 88.2, 4)

    k = q.k("inspector's table")                                   # the clerk sits west and watches the scale over the ledger
    t = k.f("Table_Square", 0, 0, 0)
    k.on(t, "Ledger_Open", -.22, .19, 90, role="records")
    k.on(t, "Seal_Set", -.2, -.24, 90)
    k.on(t, "Tally_Bundle", .24, .1, 12)
    k.f("Stool_Square", -.78, 0, 90)
    q.set(k, 146.0, 97.5)
    q.set(tagged(q, "waiting for the seal", "TeaChest_Full", ("Tally_Bundle", 0, 0, 64)), 148.6, 97.9, 4)
    q.set(tagged(q, "second carrier", "Carry_Pole_Chests"), 151.4, 98.0, 176)
    q.set(tagged(q, "on its way to the seal cutter", "Handcart", ("TeaChest_Full", 0, -.2, 90), ("Parcel_Sealed", 0, .42, 80)), 139.8, 95.4, 88)

    k = q.k("cleared, not collected")                              # east of the scale, tags on
    c = k.f("TeaChest_Full", -.36, 0, 2)
    k.f("TeaChest_Full", .36, .02, -2)
    k.on(k.on(c, "TeaChest_Full", .01, 0, 3), "Tally_Bundle", 0, 0, 70)
    q.free(k, 171.4, 83.4, 0, 1.0)
    k = q.k("pallet for the freight road")
    p = k.f("Pallet_Freight", 0, 0, 0)
    k.on(k.on(p, "TeaChest_Full", -.35, 0, 2), "Tally_Bundle", 0, 0, 60)
    k.on(p, "Crate", .34, 0, 90)
    k.f("Rope_Coil", .1, -1.0, 20)
    q.free(k, 173.7, 86.3, 90, 1.0)
    q.thing("Notice_Board", 148.0, 82.6, 0, near=3)
    q.thing("Bench_Long", 170.1, 94.7, 0, [("Hat_Straw", .5, 0, 0)], near=1.5)
    q.thing("Bench", 144.0, 100.2, 270, near=1)
    q.thing("Trough_Stone", 172.2, 98.8, 0, near=4)


def tagged(q, name, prop, *on):
    """One piece with what lies on it: (prop, u, v, yaw)."""
    k = q.k(name)
    i = k.f(prop, 0, 0, 0)
    for p in on:
        k.on(i, *p)
    return k


def y_west_lane(q, r):
    """The west lane's job: chests the customs has cleared are broken down into sealed parcels for the couriers. Tagged chests come
    in at the north end, one stands open with half its packets gone, the parcel under the packer's hand is not tied yet, and the
    cart beyond is part loaded. The work is under sailcloth, so it goes on in rain."""
    k = q.k("breaking down cleared chests")
    k.f("Leanto_Sail", 0, .3, 0)
    t = k.f("Table_Long", -.1, .15, 0, role="workstation")
    k.on(t, "TeaPacket_Stack", -.63, .05, 0)
    k.on(t, "Paper_Stack", -.1, 0, 4)
    k.on(t, "Parcel_Sealed", .38, .02, -8)
    k.on(t, "Seal_Set", .7, .02, 0)
    k.f("TeaChest_Open", -1.42, .2, -6, role="materials")
    k.f("TeaChest_Empty", 1.38, .5, 12)
    k.f("Stool_Work", -.1, -.5, 0)
    q.free(k, 102.5, 87.4, 79, .8)
    q.free(tagged(q, "from the customs table", "TeaChest_Full", ("Tally_Bundle", 0, 0, 64)), 104.6, 85.4, 74, .8)
    q.free(tagged(q, "for the courier houses", "Handcart", ("Crate", 0, -.25, 90), ("Parcel_Sealed", 0, .45, 6)), 103.0, 92.2, 169, 1.2)


def y_council(q, r):
    """A clerk's court. Two benches, two pots, and a sealed parcel somebody forgot."""
    q.thing("Bench_Stone", 192.0, 80.6, 0, near=3)
    q.thing("Bench_Stone", 217.4, 69.6, 90, [("Parcel_Sealed", .2, 0, 10)], near=3)
    q.thing("Flowerpot", 190.6, 68.6, near=2)
    q.thing("Flowerpot", 218.6, 74.6, near=2)
    q.thing("Notice_Board", 189.6, 73.6, 270, near=3)


def y_terrace(q, r):
    """Teahouse terrace: parasol, two tables, a stove pulled out of the rain."""
    for e, s, y in ((282.2, 211.2, 0), (298.6, 211.0, 90)):
        q.free(R.table(r, "Table_Tea", "Stool_Drum", 3, [("Tea_Set", 0, 0, 0)]), e, s, y, 3)
    q.free(R.table(r, "Table_Tea", "Stool_Square", 2, [("Cups_Two", 0, 0, 30)]), 285.4, 214.2, 0, 3)
    q.thing("Stove_Clay", 280.4, 213.0, near=2.5)
    q.thing("Bench_Stone", 302.4, 214.6, 0, near=3)
    q.thing("Flowerpot", 287.4, 206.4, near=2.5)
    q.thing("Flowerpot", 300.6, 206.6, near=2.5)
    q.thing("Parasol_Open", 299.8, 214.6, 30, near=3)


def y_gallery(q, r):
    """Tea gallery, the dry strip beside the public lane. The recurring chests end here as empties, waiting for the boat stair."""
    q.thing("TeaChest_Empty", 294.6, 221.4, 90, near=4)
    q.thing("TeaChest_Tipped", 294.6, 222.3, 90, near=4)
    q.thing("TeaChest_Empty", 294.6, 223.2, 88, near=4)
    q.thing("TeaChest_Empty", 294.6, 224.1, 94, near=4)
    q.thing("TeaChest_Nested", 294.6, 225.0, 90, near=4)
    q.thing("Basket_Stack", 294.6, 225.8, near=4)
    q.thing("Carry_Pole", 294.4, 215.0, 90, near=2)
    q.thing("Bench", 294.8, 219.4, 90, [("Cups_Two", .2, 0, 0)], near=2)
    q.thing("Bench_Long", 294.8, 230.4, 90, near=2)
    q.thing("Jar_Water", 294.7, 233.4, near=1.6)
    q.thing("Bench", 294.8, 240.4, 90, [("Coat_On_Seat", 0, 0, 0)], near=2)
    q.thing("Sandals_Muddy", 294.3, 239.2, 90, near=1.5)
    q.thing("Bucket", 294.9, 244.4, near=1.5)


def y_yard_edge(q, r):
    """Practice yard: floor clear. What was carried here leans outside the line."""
    q.thing("Bench_Stone", 300.95, 249.2, 90, near=2)
    q.thing("Bench", 300.95, 269.2, 90, [("Coat_On_Seat", .1, 0, 0)], near=2)
    q.thing("Post_Training", 301.6, 251.6, near=2)
    q.thing("Post_Training", 301.4, 266.6, near=2)
    q.thing("Rack_Staffs", 302.6, 248.2, 90, near=2.5)
    q.thing("Water_Set", 302.6, 270.4, 90, near=2)
    q.thing("Mats_Rolled", 303.0, 250.6, near=2)
    q.thing("Bucket", 300.9, 267.7, near=1)
    q.thing("Jar_Water", 303.0, 272.6, near=2)
    q.thing("Broom", 303.4, 268.6, near=2)
    q.thing("Mat_Practice", 300.95, 265.0, 91, near=.3)                # dragged off the floor when the pairs changed over
    q.thing("Staff_On_Floor", 300.75, 254.6, 88, near=.6)
    q.thing("Sandals_Muddy", 301.5, 249.0, 80, near=.8)


def y_yard_corner(q, r):
    """The open corner of the practice yard, outside the line: where pupils drop what they came in with. Low, so the beacon and the
    way out stay clear."""
    k = q.k("water and a wrung cloth")
    k.f("Water_Set", 0, 0, 0)
    k.f("Bucket", .62, -.02, 30)
    q.free(k, 287.9, 272.9, 0, .7)
    q.thing("Bench", 288.2, 271.8, 0, [("Coat_On_Seat", -.2, 0, 0), ("Cups_Two", .32, 0, 10)], near=.6)


def y_turn_gate(q, r):
    """One small paper lantern tight under the tiled beam at the gallery's return turn (infra/walls.py turn_gate, 2.7 m clear). It marks the
    way on for someone coming back from the yard after dark. No cord: its foot keeps the 2.4 m a carried load needs."""
    from tools.shuangjin.infra.walls import GATE, GATE_CLEAR
    scale = .84
    beam = float(sites.height()(274.0, GATE[2])) + GATE_CLEAR - r.lot["floor"]
    r.items.append(Item("Lantern_Small", 272.45, GATE[2], beam - info("Lantern_Small")["max"][2] * scale, 0, None, "waymark", "built", scale))


def y_yard_north(q, r):
    """Under the north wall of the yard: a rack brought out for the class, two posts, the drum that starts the class."""
    q.thing("Rack_Staffs", 285.6, 245.4, 180, near=2)
    q.thing("Bench", 287.0, 245.2, 180, [("Cloth_Folded_Flax", .2, 0, 0)], near=2)
    q.thing("Post_Training", 283.0, 246.0, near=2.5)
    q.thing("Drum_Stand", 288.4, 245.8, 180, near=2)
    q.thing("Post_Training", 298.0, 245.8, near=2)
    q.thing("Rack_Staffs", 296.8, 245.4, 180, near=2)
    q.thing("Banner_Pole_Flax", 299.4, 245.6, 90, near=2)


def y_landing(q, r):
    q.thing("Carry_Pole_Chests", 189.6, 390.4, 20, near=3)
    q.thing("Bench_Stone", 180.0, 383.2, 100, [("Hat_Straw", .2, 0, 0)], near=4)
    q.thing("Shrine_Wayside", 178.4, 390.2, 60, near=4)


def y_well(q, r):
    """Well court: washing stopped half way, a bolt opened to the daylight, a trough for the carriers' mules."""
    q.thing("Tub", 360.0, 157.4, near=2)
    q.thing("Stool_Work", 359.4, 158.4, near=2)
    q.thing("Bucket", 363.4, 156.0, near=2)
    q.thing("Basket_Cotton", 358.6, 156.6, near=2)
    q.thing("Laundry_Line", 355.6, 147.4, 0, near=4)
    k = q.k("cloth under the awning")
    t = k.f("Table_Long", 0, 0, 0)
    k.on(t, "Bolt_Open_Ochre", -.3, 0, 0)
    k.on(t, "Cloth_Patched", .5, 0, 5)
    k.f("Stool_Square", .1, .72, 0)
    q.free(k, 351.0, 148.8, 90, 1.2)
    q.thing("Trough_Stone", 363.6, 158.8, 20, near=3)
    q.thing("Bench_Stone", 352.6, 158.4, 0, near=3)
    q.thing("Rack_Drying", 364.6, 147.2, 90, [("Tray_Persimmon", -.5, 0, 0, 1), ("Tray_Chilli", .48, 0, 0, 1), ("Tray_Persimmon", .3, 0, 0, 0)], near=4)
    q.fill(["pots", "water", "baskets", "seat"], [(366.6, 151.4, 90), (353.0, 146.0, 0), (358.4, 160.0, 180), (351.6, 153.6, 270)])


def y_watch(q, r):
    """Watch court: fish in the wind, wood under a cape, one bench turned to the sea."""
    q.thing("Fish_Rack", 168.0, 450.4, 0, near=5)
    q.thing("Bench_Stone", 154.6, 460.0, 80, near=3)
    q.thing("Rope_Coil_Heavy", 163.6, 461.2, near=3)  # clear the lower cheek of ST-05d
    q.thing("Barrel", 170.6, 455.2, near=4)
    q.thing("Rain_Barrel", 169.4, 462.0, near=3)
    q.fill(["nets", "fuel"], [(166.4, 459.0, 90), (170.6, 458.4, 90)])


def y_approach(q, r):
    """Shrine approach: wayside niches at the rests, offerings by the low shelter."""
    q.thing("Shrine_Wayside", 184.6, 432.6, 90, near=4)
    q.thing("Bench_Stone", 183.8, 428.0, 20, near=4)
    k = q.k("offering stall")
    t = k.f("Trestle_Low", 0, 0, 0)
    k.on(t, "Basket_Persimmon", 0, 0, 0)
    k.f("Stool_Work", .0, .8)
    q.free(k, 187.4, 430.6, 0, 4)


def y_shrine(q, r):
    """An open forecourt: a niche, a seat beside the way in, water to rinse the hands. infill.QUIET keeps every other job off it.
    The keeper's work is under the eave, see landmark_rooms.sh_porch."""
    q.thing("Shrine_Wayside", 136.4, 449.6, 0, near=4)
    q.set(tagged(q, "seat by the way in", "Bench_Stone"), 147.75, 449.6, 90)
    q.thing("Jar_Water", 149.6, 447.8, near=2)
    q.thing("Bucket", 150.4, 448.2, near=2)


def y_climb(q, r):
    q.thing("Shrine_Wayside", 212.6, 411.2, 220, near=4)
    q.thing("Bench_Stone", 206.4, 410.0, 320, [("Hat_Straw", 0, 0, 0)], near=4)
    q.thing("Carry_Pole", 212.0, 418.6, 40, near=4)


def y_porcelain_road(q, r):
    """Lantern street bend: the chain closes. Finished lanterns go out on the cart that brought bamboo in."""
    q.thing("Handcart", 350.6, 304.4, 200, [("Lanterns_Packed", 0, .3, 90)], near=3.5)
    q.thing("Lanterns_Packed", 353.0, 303.2, 20, near=3)
    q.thing("Splints_Bamboo", 361.0, 281.0, near=3)
    q.thing("Trestle", 360.2, 283.6, 20, near=3)
    q.fill(["lanterns", "split_out", "crates", "empties"], [(355.2, 300.6, 0), (359.0, 287.8, 0), (362.8, 279.4, 0), (351.0, 309.0, 0)])


def y_awn_mid(q, r):
    k = q.k("fruit under the awning")
    t = k.f("Table_Long", 0, 0, 0)
    k.on(t, "Basket_Persimmon", -.5, 0, 0)
    k.on(t, "Basket_Greens", .3, 0, 0)
    q.free(k, 237.3, 386.5, 60, 1.5)
    q.thing("Basket_Lidded", 238.6, 388.4, near=2)


YARDS = [   # id, rect in plan metres, layout, street names that share the ground, neighbours' pieces that are roofs only
    ("Hoist", (38, 217, 54, 240), y_hoist, (), ("CargoHoist",)), ("Freight", (56, 217, 92, 236), y_freight, (), ("AwningFrame",)), ("Haul", (49, 264, 72, 312), y_haul, (), ("AwningFrame",)),
    ("WestAwning", (54, 262, 64, 272), y_west_awning, (), ("AwningFrame",)), ("Market", (144, 240, 172, 268), y_market, (), ("AwningFrame",)), ("Quay", (188, 245, 212, 284), y_quay, (), ("AwningFrame",)),
    ("SouthTurn", (163, 312, 182, 328), y_south_turn, (), ("AwningFrame",)), ("Inspection", (137.6, 80, 176, 102), y_inspection, (), ("AwningFrame",)), ("Scale", (163, 84, 170, 89), y_scale, (), ("Weighing",)), ("Council", (187, 66, 222, 84), y_council, (), ()),
    ("WestLane", (100, 83, 107, 95.5), y_west_lane, (), ()), ("TurnGate", (272.0, 261.2, 273.2, 262.4), y_turn_gate, (), ()), ("YardCorner", (286.4, 271, 289, 274), y_yard_corner, (), ()),
    ("TeaTerrace", (276, 204, 306, 219), y_terrace, (), ("AwningFrame",)), ("TeaGallery", (289.6, 204, 295.4, 247), y_gallery, (), ()), ("YardEdge", (300.1, 246, 304, 274), y_yard_edge, (), ()), ("YardNorth", (281.5, 244.4, 300.4, 247), y_yard_north, (), ()),
    ("Landing", (174, 378, 196, 398), y_landing, (), ()),
    ("Well", (350, 144, 368, 161), y_well, (), ("AwningFrame",)), ("Watch", (152, 448, 173, 465), y_watch, (), ()), ("Approach", (174, 424, 192, 440), y_approach, (), ()), ("ShrineFront", (132, 446.5, 158, 452), y_shrine, (), ()),
    ("Climb", (200, 404, 218, 422), y_climb, (), ()), ("LanternBend", (346, 276, 366, 312), y_porcelain_road, (), ()), ("AwningEast", (232, 381, 243, 392), y_awn_mid, (), ("AwningFrame",))]


def awn_top(e, s):
    """Under a neighbour's awning cloth, or the tiled roof of the weighing scale?"""
    return any(("Awning" in w[7] or "WeighingScale" in w[7]) and abs((e - w[0]) * math.cos(w[4]) + (s - w[1]) * math.sin(w[4])) < w[2] * .85 and abs(-(e - w[0]) * math.sin(w[4]) + (s - w[1]) * math.cos(w[4])) < w[3] * .85 for w in sites.works())


def build(only=(), again=False):
    library.catalog()
    out = []
    sites.TAKEN.clear()
    lots = [q for q in sites.city()["lots"]]
    for sid, rect, fn, over, roofs in YARDS:
        if only and sid not in only:
            continue
        lot = {"id": f"Yard-{sid}", "e": 0.0, "s": 0.0, "yaw": 0.0, "floor": 0.0, "use": sid}
        h = float(np.median(sites.height()(np.linspace(rect[0], rect[2], 7), np.linspace(rect[1], rect[3], 7))))
        lot["floor"] = h
        r = sites.Site(lot, f"Yard_{sid}", rect, random.Random(f"yard:{sid}"), "yard", 3.4, over=over, avoid=roofs)
        fn(Yard(r, None), r)
        sites.remember(r)
        out.append(r)
        print(f"  {sid:12s} {len(r.items):3d} pieces", ("missing: " + ", ".join(r.fails)) if r.fails else "", flush=True)
    stage = OUT.with_name("fronts.sjc")
    if again and stage.is_file():
        fronts = [Done(*row) for row in cache_data.loads(stage.read_bytes())]
        return finish(out, fronts)
    todo = [q["id"] for q in lots if q["family"] != "landmark" and (not only or q["id"] in only)]
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(7, initializer=_start, initargs=(list(sites.TAKEN),)) as ex:
        fronts = list(ex.map(_front, todo, chunksize=6))
    # Done can be local to __main__ when run as a module. Cache only its data.
    stage.write_bytes(cache_data.dumps([(r.lot, r.id, r.rect, r.items, r.fails) for r in fronts]))
    if only and "ground" not in only:
        return out + fronts
    return finish(out, fronts)


def finish(out, fronts):
    """Open ground and the lines overhead, once every yard and front has claimed its place."""
    from concurrent.futures import ProcessPoolExecutor
    for r in fronts:
        sites.remember(r)
    out += fronts
    print(f"  frontages {sum(len(r.items) for r in fronts)} pieces", flush=True)
    with ProcessPoolExecutor(7, initializer=_start, initargs=(list(sites.TAKEN),)) as ex:
        rest = [r for r in ex.map(_tile, infill.tiles(), chunksize=2) if r]
    out += rest
    print(f"  open ground {len(rest)} tiles, {sum(len(r.items) for r in rest)} pieces", flush=True)
    over = infill.spans(ray)
    out += [Done(lot, lot["id"], [0, 0, 0, 0], [it]) for lot, it in over]
    print(f"  across the lanes {len(over)}", flush=True)
    return out


class Done:
    """What is kept of a finished site."""

    def __init__(self, lot, sid, rect, items, fails=()):
        self.lot, self.id, self.rect, self.items, self.fails = lot, sid, rect, items, list(fails)


def _start(taken):
    sites.TAKEN[:] = taken


def _front(lot_id):
    q = next(x for x in sites.city()["lots"] if x["id"] == lot_id)
    r = frontage(q, random.Random(lot_id + ":front"))
    sites.remember(r)
    return Done(r.lot, r.id, r.rect, r.items, r.fails)


def _tile(key):
    r = infill.fill_tile(key)
    return Done(r.lot, r.id, r.rect, r.items, r.fails) if r else None


# What nobody leaves out in the rain. Under cloth, tile or an eave the same thing is `dry` and stays.
FAIR = {"Laundry_Line", "Laundry_Wall", "Span_Laundry", "Span_Dyed", "Dye_Rack", "Rack_Clothes", "Paper_Racks_Yard", "Tray_Persimmon", "Tray_Chilli", "Tray_Tea", "Tray_Fish", "Fish_Rack", "Basket_Persimmon", "Basket_Greens",
        "Basket_Fish", "Basket_Cotton", "Stall_Goods_Greens", "Spread_Ochre", "Sack_Standing", "Grain_Measures", "TeaChest_Open", "Spinning_Wheel", "Clay_Drying", "Lanterns_Packed", "Parasol_Open", "Parasol_Red", "Parasol_Frame",
        "Coat_On_Seat", "Cloth_Patched", "Cloth_Folded", "Cloth_Folded_Flax", "Bolts_Stack", "Bolts_Upright", "Paper_Rolls", "Paper_Stack", "Parcel_Sealed", "Letters_Tied", "TeaPacket_Stack", "Steamer_Open", "Steamer_Stack",
        "Bowls_Served", "Bowls_Stack", "Tea_Set", "Cups_Two", "Ledger_Open", "Ledger_Stack", "Seal_Set", "Scroll_Jar", "Mats_Rolled", "Drum_Stand", "Chair_Yoke", "Desk", "Table_Tea", "Stool_Drum", "Offering_Fruit", "Counter_Balance",
        # grain in cloth sacks, cloth in bales, matting, paper and prepared food
        "Sack_Pile", "Sack_Full", "Sack_Patched", "Bales_Stack", "Cloth_Wall_Indigo", "Cloth_Wall_Ochre", "Bolt_Flax", "Bolt_Indigo", "Bolt_Ochre", "Bolt_Open_Flax", "Bolt_Open_Indigo", "Bolt_Open_Ochre", "Bolts_Shelf",
        "Bundles_Shelf", "Rug_Indigo", "Rug_Flax", "Cushion", "Mat_Practice", "Mat_Reed", "Reed_Weaving", "Bedding_Roll", "Satchel", "Robe_Stand", "Hemp_Bundle", "Paper_Reams", "Scroll_Open", "Scroll_Pile", "Writing_Set", "Brush_Bundles", "Brush_Rack",
        "Offering_Paper", "Medicine_Papers", "Medicine_Jars", "Herb_Bundles", "Dumpling_Tray", "Noodle_Board", "Noodle_Rack", "TeaCaddy_Row", "Candlesticks_Pair", "Lamp_Oil", "Silk_Stretcher", "Lantern_Half", "Fans_Round", "Fan_Folding"}
# Everything else that is ever set outdoors can stand in the wet. verify_streets.py refuses a prop that is in neither list.
WETPROOF = {"Anchor", "Barrel", "Barrels_Bank", "Basket_Lidded", "Basket_Round", "Basket_Stack", "Basket_Tall", "Basket_Tower", "Bench", "Bench_Long", "Bench_Stone", "Boat_Ribs", "Broom", "Bucket", "Carry_Pole", "Carry_Pole_Chests", "Chopping_Block",
            "Chopstick_Jar", "Crab_Pots", "Crate", "Crate_Porcelain", "Dye_Vat_Indigo", "Dye_Vat_Ochre", "Firewood", "Flowerpot", "Freight_Cases", "Freight_Covered", "Freight_Covered_Low", "Grindstone", "Handcart", "Handcart_Loaded",
            "Hat_Straw", "Hook_Cord", "Jar_Lidded", "Jar_Pickle", "Jar_Water", "Jars_Bank", "Jars_Shelf", "Ladder", "Mast_Trestles", "Mat_Drain", "Net_Heap", "Net_Stand", "Notice_Board", "Pallet_Freight", "Pitch_Pot", "Planks_Stack",
            "Plate_Stand", "Poles_Bamboo", "Porcelain_Mixed", "Post_Training", "Rack_Drying", "Rack_Staffs", "Rain_Barrel", "Reed_Bundle", "Rope_Coil", "Rope_Coil_Heavy", "Sail_Bolt", "Sail_Folded", "Sail_Stand", "Sandals_Muddy", "Screen_Reed",
            "Shrine_Wayside", "Shutters_Stacked", "Sling_Empty", "Span_Shade", "Splint_Bench", "Splints_Bamboo", "Staff_On_Floor", "Stool_Square", "Stool_Work", "Stove_Clay", "Strongbox", "Table_Long", "Table_Low", "Table_Side", "Table_Square",
            "Table_Work", "Tally_Bundle", "TeaChest_Empty", "TeaChest_Full", "TeaChest_Nested", "TeaChest_Tipped", "Tools_Bench", "Tray_Empty", "Trestle", "Trestle_Low", "Trough_Stone", "Tub", "Vase_Tall", "Water_Set", "Weights_Stone"}
WET_KINDS = ("Awning_", "Banner_", "Blind_", "Lantern_", "Leanto_", "Noren_", "Repair_", "Sign_", "Stall_Bare", "Stall_Flax", "Stall_Indigo")


def spoils(prop):
    """True for goods that go in when it rains, False for what may stay, None when nobody has decided."""
    return True if prop in FAIR else False if prop in WETPROOF or prop.startswith(WET_KINDS) else None


COVER = {"Leanto_Sail": (1.9, 1.25), "Leanto_Flax": (1.6, 1.1), "Leanto_Indigo": (1.5, 1.05), "Stall_Flax": (1.25, .8), "Stall_Indigo": (1.25, .8)}


def covers(built):
    """Plan boxes of our own cloth roofs: (e, s, yaw, half width, half depth)."""
    out = []
    for r in built:
        for it in r.items:
            if it.prop in COVER:
                e, s = frame.lot_to_plan(r.lot, it.e, it.s)
                out.append((e, s, math.radians(r.lot["yaw"] + it.yaw), *COVER[it.prop]))
    return np.array(out, float).reshape(-1, 5)


def under_eave(e, s, h):
    """Tile or floor within five metres straight up, of any house close by."""
    for q in sites.near_lots(e, s, .4):
        a = math.radians(-q["yaw"])
        c, k = math.cos(a), math.sin(a)
        de, ds = e - q["e"], s - q["s"]
        x, y = de * c - ds * k, de * k + ds * c
        if abs(x) < q["w"] / 2 + 1.6 and abs(y) < q["d"] / 2 + 1.6 and ray(q["id"], (x, y, h - q["floor"] + .3), (0, 0, 1), 9.0) is not None:
            return True
    return False


def rows(built):
    by = {}
    from tools.shuangjin.dressing.rooms import row
    roofs, count = covers(built), [0, 0]
    for r in built:
        d = r.lot["id"][:2] if r.lot["id"][0] == "D" else r.lot["id"][5:7] if r.lot["id"].startswith("Span") else district(r)
        inside = []                                                # taken in with the rain, by index: what stands on them goes too
        for i, it in enumerate(r.items):
            q = row(r.lot, it)
            e, s, _ = frame.plan(*q["at"])
            if it.kind == "span":
                q["cull"] = 0
            q["dry"] = bool(r.id in ("Yard_TeaGallery",) or it.kind in ("hook", "cord", "built") and "Lantern" in it.prop or it.kind == "cord" or awn_top(e, s))
            if it.prop.startswith("Sign_"):
                q["cull"] = 12000
            if r.lot["id"] == "D1-03" and it.prop == "Lantern_Medium" and it.role == "threshold":
                q["cull"] = 10000  # visible from the wharf even at Low view distance
            if not q["dry"] and it.kind in ("floor", "on"):
                u, v = (e - roofs[:, 0]) * np.cos(roofs[:, 2]) + (s - roofs[:, 1]) * np.sin(roofs[:, 2]), -(e - roofs[:, 0]) * np.sin(roofs[:, 2]) + (s - roofs[:, 1]) * np.cos(roofs[:, 2])
                q["dry"] = bool(((np.abs(u) < roofs[:, 3]) & (np.abs(v) < roofs[:, 4])).any()) and it.prop not in COVER or under_eave(e, s, r.lot["floor"] + it.z)
            if it.kind == "hook" and it.prop in FAIR:              # cloth on an upper rail: is there an eave over its middle?
                lo, hi = compose.box_of(it.prop, it.scale)
                q["dry"] = under_eave(e, s, r.lot["floor"] + it.z + (lo[2] + hi[2]) / 2)
            if not q["dry"] and it.prop in FAIR or it.kind == "on" and it.base in inside:
                q["fair"] = True
                inside.append(i)
                count[0] += 1
            count[1] += q["dry"]
            by.setdefault(d, []).append(q)
    print(f"  fair weather only: {count[0]}, sheltered: {count[1]}")
    return by


def district(r):
    x0, y0, x1, y1 = r.rect
    c = ((x0 + x1) / 2, (y0 + y1) / 2)
    return min(sites.city()["lots"], key=lambda q: math.dist((q["e"], q["s"]), c))["id"][:2]


def remove(data, faults):
    """Take the named offenders away with everything that stands on them."""
    for k in {q[3][0] for q in faults}:                            # the grid is 10 cm, the check is 2 cm: take the offender away
        items = data[k][3]
        drop = {q[3][1] for q in faults if q[3][0] == k}
        while more := {i for i, it in enumerate(items) if it.base in drop} - drop:
            drop |= more
        keep = [i for i in range(len(items)) if i not in drop]
        at = {i: n for n, i in enumerate(keep)}
        for i in keep:
            if items[i].base is not None and items[i].base >= 0:
                items[i].base = at[items[i].base]
        items[:] = [items[i] for i in keep]


def shortlist(data):
    """Resolve conflicts in freshly composed candidates before the final seating pass."""
    from tools.shuangjin.dressing import verify_streets
    faults = verify_streets.check(data, seated=False)
    remove(data, faults)
    print(f"  {len(faults)} pieces refused by the fine check:", "; ".join(f"{q[0]} {q[2]}" for q in faults[:12]))
    lost = [q for q in faults if q[0].startswith("Yard_")]         # written by hand, each with a reason: never lose one quietly
    if lost:
        print(f"  HAND-PLACED PIECES LOST: {len(lost)}. Move them in streets.py.", *(f"    {q[0]} {q[1]}: {q[2]}" for q in lost), sep="\n", flush=True)
    return lost


def ease(data, faults):
    """Move each piece that stands in a tree or in its neighbour, with all that rests on it, to the nearest spot where it stands free.
    Composing its site again would cost the site its density, since the ground round it is full by now."""
    import copy

    from tools.shuangjin.dressing import verify_streets as vs
    height, done = sites.height(), []
    middle = [frame.lot_to_plan(row[0], (row[2][0] + row[2][2]) / 2, (row[2][1] + row[2][3]) / 2) for row in data]
    for sid, kind, text, (k, i) in faults:
        lot, _, rect, items = data[k]
        while items[i].kind == "on":
            i = items[i].base
        if kind not in ("tree", "overlap", "wall", "work") or items[i].kind != "floor":
            continue
        group = [i]
        for j, it in enumerate(items):
            if it.kind == "on" and it.base in group:
                group.append(j)
        here = np.array(frame.lot_to_plan(lot, items[i].e, items[i].s))
        near = [vs.plan_points(row[0], it) for n, row in enumerate(data) if math.dist(middle[n], here) < 40 for j, it in enumerate(row[3])
                if (n != k or j not in group) and it.kind not in ("cord", "span") and not compose.thin(it.prop) and math.dist(frame.lot_to_plan(row[0], it.e, it.s), here) < 6]
        size = max(np.ptp(vs.plan_points(lot, items[i])[:, :2], axis=0))
        for d, a in ((d, a) for d in (.06, .12, .2, .3, .45, .65, .9, 1.2, 1.6, 2.1) for a in np.arange(16) * math.pi / 8):
            trial = [copy.copy(items[j]) for j in group]
            for it in trial:
                it.e += d * math.cos(a)
                it.s += d * math.sin(a)
                it.base = group.index(it.base) if it.kind == "on" else it.base
            to = frame.lot_to_plan(lot, trial[0].e, trial[0].s)
            rise = float(height(*to)) - float(height(*here))
            for it in trial:
                it.z += rise
            if abs(rise) > .25 * max(d, .4) or vs.alone((0, (lot, sid, rect, trial)))[0]:
                continue
            mine = [vs.plan_points(lot, it) for it in trial]
            if any(vs.meets(p, q) for p in mine for q in near) or vs.set_in_stone(mine):
                continue
            for j, it in zip(group, trial):
                items[j].e, items[j].s, items[j].z = it.e, it.s, it.z
            done.append(f"{sid} {items[i].prop} {d:.2f} m")
            break
        else:
            done.append(f"{sid} {items[i].prop} ({size:.1f} m wide) found no free spot: {text}")
    print(f"  {len(done)} pieces eased:", "; ".join(done), flush=True)


def tie(data):
    """Bring both ends of every line across a lane to the wall as the shell has it now, by stretching it and moving its middle."""
    done = []
    for lot, sid, _, items in data:
        for it in items:
            if it.kind != "span":
                continue
            a, ends = math.radians(it.yaw), []
            for sign, who in zip((-1, 1), lot["ends"]):
                q = next(x for x in sites.city()["lots"] if x["id"] == who)
                b = math.radians(-q["yaw"])
                e, s = it.e + sign * 3 * it.scale[0] * math.cos(a) - q["e"], it.s + sign * 3 * it.scale[0] * math.sin(a) - q["s"]
                o = np.array([e * math.cos(b) - s * math.sin(b), e * math.sin(b) + s * math.cos(b), it.z + lot["floor"] - q["floor"]])
                t = np.array([math.cos(a + b), math.sin(a + b), 0.0]) * sign
                hit = ray(who, o - t * .8, t, 1.6)
                ends.append(None if hit is None else sign * (3 * it.scale[0] + hit - .8))
            if None in ends:
                done.append(f"{sid}: no wall at one end")
                continue
            if max(abs(ends[0] + 3 * it.scale[0]), abs(ends[1] - 3 * it.scale[0])) > .005:
                done.append(f"{sid} {ends[1] - ends[0] - 6 * it.scale[0]:+.2f} m")
                mid = (ends[0] + ends[1]) / 2
                it.e, it.s = it.e + mid * math.cos(a), it.s + mid * math.sin(a)
                it.scale = (round((ends[1] - ends[0]) / 6, 4), *it.scale[1:])
    print(f"  {len(done)} lines tied again:", "; ".join(done), flush=True)


def reshelled():
    """Houses whose shell is not the one the last checked outdoor set stood against, by the digests verify_streets.py kept. None when
    there is no such record."""
    import json
    from tools.shuangjin.dressing import evidence
    path = evidence.OUT / "verify_streets.json"
    if not path.is_file():
        return None
    old = {k.rsplit("/", 1)[1][:-4]: v for k, v in json.loads(path.read_text(encoding="utf-8"))["inputs"].items() if k.endswith(".sjc") and "/shells/" in k}
    return {p.stem for p in evidence.shells() if p.parent.name == "shells" and old.get(p.stem) != evidence.digest(p)}


def unfit(data, houses):
    """Fronts of rebuilt houses where something now stands in the wall, or hangs from nothing. A new shell alone is no reason: a front
    composed again among full ground gets less than it had."""
    from concurrent.futures import ProcessPoolExecutor

    from tools.shuangjin.dressing import verify_streets
    jobs = [(k, row) for k, row in enumerate(data) if row[1].endswith("_Front") and row[1][:-6] in houses]
    with ProcessPoolExecutor(min(int(os.environ.get("DRESSING_WORKERS", 7)), max(1, len(jobs)))) as ex:
        bad = [q for faults, _ in ex.map(verify_streets.alone, jobs, chunksize=4) for q in faults]
    print(f"  {len(jobs)} fronts at a new house shell, {len({q[0] for q in bad})} of them no longer fit", flush=True)
    return {q[0]: "no longer fits its new shell" for q in bad}


def stale(data):
    """Sites that have to be composed again although their feet still stand, because they block a route."""
    from tools.shuangjin.dressing import verify_streets, ways
    out = {}
    for lot, sid, _, items in data:
        for it in items:
            if it.kind == "cord" or not ways.stops_a_body(it.prop):
                continue
            c = np.array([frame.lot_to_plan(lot, *q) for q in it.corners()])
            edge = np.vstack([c + (np.roll(c, -1, 0) - c) * k for k in np.linspace(0, 1, 12)])
            if ways.inside(edge[:, 0], edge[:, 1]).any():
                p = verify_streets.plan_points(lot, it)
                if any(n > 3 for _, n in ways.names(p[:, 0], p[:, 1], p[:, 2])):
                    out[sid] = "stands in a route"
    return out


def recompose(data, redo):
    """Compose the named sites again among everything that stays. Order as in a full build: yards, fronts, open ground."""
    library.catalog()
    known = {row[1] for row in data}
    if missing := set(redo) - known - {f"Yard_{y[0]}" for y in YARDS}:
        raise SystemExit(f"Unknown sites: {sorted(missing)}")
    kept = [row for row in data if row[1] not in redo]
    sites.TAKEN.clear()
    for row in kept:
        if row[2] != [0, 0, 0, 0]:                                 # lines across a lane take no ground
            sites.remember(Done(*row))
    fresh = {}
    for sid, rect, fn, over, roofs in YARDS:
        if f"Yard_{sid}" in redo:
            lot = {"id": f"Yard-{sid}", "e": 0.0, "s": 0.0, "yaw": 0.0, "use": sid, "floor": float(np.median(sites.height()(np.linspace(rect[0], rect[2], 7), np.linspace(rect[1], rect[3], 7))))}
            r = sites.Site(lot, f"Yard_{sid}", rect, random.Random(f"yard:{sid}"), "yard", 3.4, over=over, avoid=roofs)
            fn(Yard(r, None), r)
            fresh[r.id] = Done(r.lot, r.id, r.rect, r.items, r.fails)
            sites.remember(r)
    for sid in sorted(q for q in redo if q.endswith("_Front")):
        fresh[sid] = _front(sid[:-6])
    for sid in sorted(q for q in redo if q.startswith("Ground_")):
        r = _tile(tuple(int(v) for v in sid.split("_")[1:]))
        if r:
            fresh[sid] = r
            sites.remember(r)
    new = [(r.lot, r.id, r.rect, r.items) for r in fresh.values()]
    if new:
        shortlist(new)
    at = {row[1]: row for row in new}
    print("  composed again:", ", ".join(f"{s} ({redo[s]}, {len(at[s][3]) if s in at else 0} pieces)" for s in sorted(redo)), flush=True)
    return [at.pop(row[1], None) if row[1] in redo else row for row in data if row[1] not in redo or row[1] in at] + list(at.values())


def main(ids):
    from tools.shuangjin.dressing import footing, verify_streets
    if "--update" in ids:
        names = [i for i in ids if i not in ("--update", "--dry-run")]
        data = [tuple(row) for row in cache_data.loads(OUT.read_bytes())]
        redo = {**stale(data), **{n: "named" for n in names}}
        shells_ = reshelled()
        if shells_ is None:
            raise SystemExit("No verify_streets evidence to compare the houses with. Run the full streets step.")
        redo.update(unfit(data, shells_))
        redo.update({f"Yard_{y[0]}": "new yard" for y in YARDS if f"Yard_{y[0]}" not in {row[1] for row in data}})
        data = recompose(data, redo)
        tie(data)
        ease(data, verify_streets.check(data, seated=False))
        built = [Done(*row) for row in data]
    elif "--reseat" in ids:
        if set(ids) - {"--reseat", "--dry-run"}:
            raise SystemExit("Use --reseat alone or with --dry-run")
        data = cache_data.loads(OUT.read_bytes())
        built = [Done(*row) for row in data]
    else:
        again = "again" in ids                                     # keep the frontages of the last run, redo yards and open ground
        ids = [i for i in ids if i != "again"]
        built = build(ids, again)
        n = sum(len(r.items) for r in built)
        bare = [r.lot["id"] for r in built if r.lot["id"][0] == "D" and not [i for i in r.items if i.kind in ("floor", "on")]]
        print(f"{len(built)} sites, {n} pieces, {len(bare)} frontages with nothing on the ground {bare[:20]}")
        if ids:
            return built
        data = [(r.lot, r.id, r.rect, r.items) for r in built]
        shortlist(data)
    pending = footing.reseat(data)
    faults = verify_streets.check(data)
    made = [q for q in faults if not q[0].startswith("Yard_")]
    if made and len(made) <= SPARE:                                # filler that found no footing on new ground is not worth the whole table
        print(f"  {len(made)} generated pieces dropped after seating:", *(f"    {q[0]} {q[1]}: {q[2]}" for q in made), sep="\n", flush=True)
        remove(data, made)
        pending = [q for q in pending if q[0].startswith("Yard_")]
        faults = verify_streets.check(data)
    if pending or faults:
        for fault in faults[:80]:
            print(fault)
        raise SystemExit(f"Outdoor seating failed: {len(pending)} unsupported, {len(faults)} faults. Tables unchanged.")
    if "--dry-run" in ids:
        print("Dry run passed. No placement tables written.")
        return built
    publish(data)
    return built


def publish(data):
    """Serialize the verified rows together, after all generated table content is ready."""
    tables = rows([Done(*record) for record in data])
    OUT.write_bytes(cache_data.dumps(data))
    for d, q in sorted(tables.items()):
        frame.write_json(frame.STAGE / "Placements" / f"dressing_{d}.json", {"schemaVersion": 1, "table": f"dressing_{d}", "rows": q})
        print("  wrote", d, len(q))


if __name__ == "__main__":
    main(sys.argv[1:])
