"""How far a room lamp or a hearth without a shadow may reach.

A lamp that throws no shadow shines through walls. Ending every reach at the wall stops that and leaves rooms dark, so this asks what a
player outside would actually see: the brightest unmotivated light on street, court, porch, wall foot or neighbour. A lamp nobody would
notice keeps its reach. Any other gets the widest pool of light whose leak stays under LIMIT, and may stand up to 1.2 m from its lamp.
Where an open-fronted shop loses most by that, the lamp is given a real shadow instead (CAST of them, the city may hold 32).

Lux are in the engine's own scale: lumens x .24 / 4 pi, inverse square, times (1 - (d / r)^4)^2. Moonlit paving has about .25, and SEEN is
a fifth of that. The rule and its numbers are the lighting worker's (round 2, table v3b).

Judged on the frames of 26 December 2026: 72 directions missed slivers at a wall foot, 96 find them. An open shop front is open only above
its counter, so light at the foot of the closed counter counts as a leak too (FOOT). So does light through the floorboards (BELOW):
over the 88 walk views most of the light behind solid walls came from a lamp upstairs.
"""
from __future__ import annotations

import math
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.dressing import shells

SEEN, LIMIT, CAST, WALL = .05, .045, 2, .23
LEAST = 1.39                                   # no pool of light is worth less, metres
RAYS = 96                                      # directions tried round a lamp
TOP, FOOT = .95, .12                           # a counter's height, and the light allowed on the ground right behind it
BELOW = .07                                    # light on the walls of the room below that nobody there would question
MORE = {"foot": FOOT, "below": BELOW}
STRONGER = (1.3, 1.15, 1.0)                    # a shortened lamp may burn a little brighter
QUARTER = .25                                  # of the floor of a lamplit room must be lit
# Lamplit rooms that stay below a quarter, and why that is right. dark() lists any other.
_LARGE = "too large for its one lamp or fire: under a quarter lit even at the full reach"
_FIRE = "a kitchen after hours, lit by its fire alone. The fire stands at an outer wall and a wider glow would show outside"
_WALL = "its lamps stand near walls seen from the street. Every wider pool shows outside, only a shadow could light more"
DIM = {**dict.fromkeys(("D3-01_Weighing", "D3-01_Archive", "D3-09_R3", "D3-20_R3", "D3-35_R3", "D4-01_View", "D4-03_R3", "D4-15_R3", "D4-24_R3", "D4-40_R3"), _LARGE),
       **dict.fromkeys(("D2-02_R3", "D2-23_R3", "D4-17_R3", "D4-23_R3", "D4-35_R3", "D4-46_R3", "D5-22_R3", "D5-32_R3", "D5-37_R3", "D5-41_R3"), _FIRE),
       **dict.fromkeys(("D3-01_Ledgers",), _WALL)}


# Entry rooms of occupied houses that miss the standard of unlit(), and why.
SHY = {}


@lru_cache(1)
def _lots():
    return {q["id"]: q for q in frame.load_city()["lots"]}


@lru_cache(None)
def _near(lot_id):
    q = _lots()[lot_id]
    return [o for o in _lots().values() if o["id"] != lot_id and math.hypot(o["e"] - q["e"], o["s"] - q["s"]) < 22]


@lru_cache(1)
def _ways():
    city = frame.load_city()
    legs = [(a[:2], b[:2], s["width"] / 2) for s in city["streets"] for a, b in zip(s["points"], s["points"][1:])]
    return np.array([x[0] for x in legs], float), np.array([x[1] for x in legs], float), np.array([x[2] for x in legs]), [(c["e"], c["s"], c["w"], c["d"]) for c in city["courts"]]


def public(e, s):
    """Metres to the nearest street or court edge, 0 on it."""
    a, b, w, courts = _ways()
    p, ab = np.array([e, s]), b - a
    t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
    m = max(0, (np.hypot(*(p - a - ab * t[:, None]).T) - w).min())
    for x, y, cw, cd in courts:
        m = min(m, math.hypot(max(x - e, 0, e - x - cw), max(y - s, 0, s - y - cd)))
    return m


@lru_cache(None)
def _public(a, b):
    return public(a / 4, b / 4)


def local(lot, e, s):
    a = math.radians(-lot["yaw"])
    u, v = e - lot["e"], s - lot["s"]
    return u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)


def lux(lumens, reach, d2, cos):
    d = np.sqrt(d2)
    return lumens * .24 / (4 * math.pi) / np.maximum(d2, .04) * np.maximum(cos, 0) * np.clip(1 - (d / reach) ** 4, 0, 1) ** 2


def outdoors(room):
    return room["purpose"] in ("porch", "gallery")


def room_of(lot, row):
    """-> (room record, east, south, height above the lot floor) of a lamp row."""
    e, s, z = frame.plan(*row["at"])
    x, y = local(lot, e, s)
    h = z - lot["floor"]
    every = shells.published()[lot["id"]]["rooms"]
    rooms = [r for r in every if r["floor"] - .1 <= h <= r["floor"] + r["ceiling"] + .1 and not outdoors(r)] or every
    return min(rooms, key=lambda r: max(r["rect"][0] - x, 0, x - r["rect"][2]) + max(r["rect"][1] - y, 0, y - r["rect"][3])), x, y, h


def _opening_kinds(room, side, along):
    """Light-transmitting openings at the point where a ray crosses the wall."""
    axis = 0 if side in "NS" else 1
    return {
        o["kind"] for o in room["openings"]
        if o["side"] == side
        and (o["kind"] in ("counter", "open") or (o["kind"] == "window" and not o.get("paper")))
        and abs(along - o["at"][axis]) < o["width"] / 2
    }


def trace(lot, room, x, y, reach, rays=RAYS):
    """[(angle, (distance, side) at which the ray leaves the house through a closed outer wall, or None)]. Open fronts, counters and
    unpapered windows let light out on purpose. A counter does so only above its top, so its rays carry a third value, True. Rooms of one storey count as one space, a porch as outdoors."""
    rooms = [r for r in shells.published()[lot["id"]]["rooms"] if r["storey"] == room["storey"] and not outdoors(r)]
    out = []
    for a in np.arange(rays) * 2 * math.pi / rays:
        cx, cy = math.cos(a), math.sin(a)
        here, been, d, res = room, set(), 0., None
        while d < reach:
            x0, y0, x1, y1 = here["rect"]
            tx = ((x1 if cx > 0 else x0) - x) / cx if abs(cx) > 1e-9 else 1e9
            ty = ((y1 if cy > 0 else y0) - y) / cy if abs(cy) > 1e-9 else 1e9
            d, side = min((tx, "E" if cx > 0 else "W"), (ty, "S" if cy > 0 else "N"))
            d = max(d, 0)
            been.add(here["id"])               # a ray never returns to a room, so overlapping records cannot hold it
            px, py = x + cx * (d + .31), y + cy * (d + .31)
            n = next((r for r in rooms if r["id"] not in been and r["rect"][0] - .06 <= px <= r["rect"][2] + .06 and r["rect"][1] - .06 <= py <= r["rect"][3] + .06), None)
            if n:
                here = n
                continue
            along = x + cx * d if side in "NS" else y + cy * d
            free = _opening_kinds(here, side, along)
            if d < reach and free <= {"counter"}:
                res = (d, side, bool(free))
            break
        out.append((a, res))
    return out


def _ground_kind(porch, public_distance, wall_distance):
    """Classify visible ground, including the wider view of a wall's foot."""
    if porch:
        return "porch"
    if public_distance < 1:
        return "street"
    if wall_distance < .6 and public_distance < 12:
        return "base"
    if public_distance < 5:
        return "street"
    return None


def _behind(lot, room, x, y, h, reach, rays, skip=None):
    """Points outside a closed wall that a player would see lit: (kind, squared distance, cosine)."""
    porch = [r for r in shells.published()[lot["id"]]["rooms"] if outdoors(r) and r["floor"] <= h]
    for a, res in trace(lot, room, x, y, reach, rays):
        if not res:
            continue
        d0, sill = res[0] + WALL, room["floor"] + TOP
        cx, cy = math.cos(a), math.sin(a)
        ground = lot["grade"][res[1]] - lot["floor"]
        for d in np.arange(d0 + .08, reach, .25):
            px, py = x + cx * d, y + cy * d
            pe, ps = frame.lot_to_plan(lot, px, py)
            m = _public(round(pe * 4), round(ps * 4))
            if not res[2] and any(abs((q := local(o, pe, ps))[0]) < o["w"] / 2 and abs(q[1]) < o["d"] / 2 for o in _near(lot["id"])):
                if d - d0 > .35 and m < 8:     # the neighbour's face, seen only from outside
                    yield "neighbour", d * d + .04, .8
                break
            p = next((r for r in porch if r["rect"][0] <= px <= r["rect"][2] and r["rect"][1] <= py <= r["rect"][3]), None)
            dz = h - (p["floor"] if p else ground)
            e2 = d * d + dz * dz
            if res[2]:
                if h - dz * d0 / d > sill:         # over the counter top: the shop's own light on its porch
                    break
                yield "foot", e2, dz / math.sqrt(e2)
                continue
            kind = _ground_kind(p, m, d - d0)
            if kind:
                yield kind, e2, dz / math.sqrt(e2)


def _under(lot, room, x, y, h, reach, rays):
    """Points of the storey below that a lamp would light through the floor: (kind, squared distance, cosine). The walls there take most
    of it, seen by whoever stands in that room."""
    if not room["storey"] or lot.get("family") == "landmark":      # a landmark has a few lamps, each judged in its views
        return
    for r in shells.published()[lot["id"]]["rooms"]:
        if r["storey"] != room["storey"] - 1:
            continue
        kind = "front" if outdoors(r) else "below"                 # over a porch it would light the house front
        x0, y0, x1, y1 = r["rect"]
        top, base = r["floor"] + r["ceiling"], r["floor"]
        if x0 < x < x1 and y0 < y < y1:
            yield kind, (h - base) ** 2, 1.0
        for a in np.arange(rays // 2) * 4 * math.pi / rays:
            cx, cy = math.cos(a), math.sin(a)
            tx = sorted(((x0 - x) / cx, (x1 - x) / cx)) if abs(cx) > 1e-9 else [-1e9, 1e9] if x0 < x < x1 else [1, 0]
            ty = sorted(((y0 - y) / cy, (y1 - y) / cy)) if abs(cy) > 1e-9 else [-1e9, 1e9] if y0 < y < y1 else [1, 0]
            near, far = max(tx[0], ty[0], 0), min(tx[1], ty[1])    # the ray leaves this room through the wall at `far`
            if far <= near or far > reach:
                continue
            face = abs(cx) if tx[1] <= ty[1] else abs(cy)
            for z in (top - .1, top - .5, top - 1.1, top - 2):
                d2 = far * far + (h - z) ** 2
                if d2 < reach * reach:
                    yield kind, d2, far * face / math.sqrt(d2)


def leaks(row, rays=RAYS):
    """Brightest light this lamp throws through closed walls, by what it lands on."""
    lot = _lots()[row["owner"]]
    out = dict(street=0., porch=0., neighbour=0., base=0., foot=0., below=0., front=0.)
    if row["shadow"]:
        return out
    room, x, y, h = room_of(lot, row)
    reach = row["radius"] / 100
    for kind, d2, cos in (*_behind(lot, room, x, y, h, reach, rays), *_under(lot, room, x, y, h, reach, rays)):
        out[kind] = max(out[kind], float(lux(row["lumens"], reach, d2, cos)))
    return out


def inside(room, x, y, h, lumens, reach):
    """Lux on a grid of the floor, of counter height and of the walls of a room."""
    x0, y0, x1, y1 = room["rect"]
    X, Y = np.meshgrid(np.arange(x0 + .2, x1, .3), np.arange(y0 + .2, y1, .3))
    f, out = room["floor"], {}
    for name, z in (("floor", f), ("counter", f + .9)):
        dz = h - z
        e2 = (X - x) ** 2 + (Y - y) ** 2 + dz * dz
        out[name] = lux(lumens, reach, e2, dz / np.sqrt(e2)).ravel()
    w = []
    for t in np.arange(x0, x1, .4):
        w += [((t - x) ** 2 + (q - y) ** 2 + (h - f - 1.4) ** 2, abs(q - y)) for q in (y0, y1)]
    for t in np.arange(y0, y1, .4):
        w += [((t - y) ** 2 + (q - x) ** 2 + (h - f - 1.4) ** 2, abs(q - x)) for q in (x0, x1)]
    w = np.array(w)
    out["wall"] = lux(lumens, reach, w[:, 0], w[:, 1] / np.sqrt(w[:, 0]))
    return out


def _lit(room, x, y, h, lumens, reach):
    got = inside(room, x, y, h, lumens, reach)
    return float(np.mean([(got[n] >= SEEN).mean() for n in ("floor", "counter", "wall")]))


def fit(row, shifts=(.4, .8, 1.2)):
    """-> (best, share of the room lit as asked for, purpose, open to the street). best is (score, shift, east, south, reach, lumens,
    leak, share lit), or None when no pool of light stays under the limit."""
    lot = _lots()[row["owner"]]
    room, x, y, h = room_of(lot, row)
    full = row["radius"] / 100
    x0, y0, x1, y1 = room["rect"]
    best = None
    spots = [(0., x, y)] + [(s, x + s * math.cos(b), y + s * math.sin(b)) for s in shifts for b in np.arange(8) * math.pi / 4]
    for shift, px, py in spots:
        if shift and not (x0 + .4 < px < x1 - .4 and y0 + .4 < py < y1 - .4):
            continue
        # The foot of a counter and the room below may hold more light than a street, so they are weighed down to the common limit.
        pts = np.array([(d2, cos * LIMIT / MORE.get(kind, LIMIT)) for kind, d2, cos in (*_behind(lot, room, px, py, h, full, RAYS), *_under(lot, room, px, py, h, full, RAYS))]).reshape(-1, 2)
        if shift == 0 and (not len(pts) or lux(row["lumens"], full, pts[:, 0], pts[:, 1]).max() <= LIMIT):
            best = (9., 0., px, py, full, row["lumens"], 0., _lit(room, px, py, h, row["lumens"], full))
            break
        for reach in np.arange(full, LEAST, -.2):
            for k in STRONGER:
                lm = row["lumens"] * (k if reach < full else 1)
                leak = float(lux(lm, reach, pts[:, 0], pts[:, 1]).max()) if len(pts) else 0.
                if leak > LIMIT:
                    continue
                lit = _lit(room, px, py, h, lm, reach)
                score = lit - .10 * shift - .005 * (k - 1)
                if best is None or score > best[0]:
                    best = (score, shift, px, py, reach, lm, leak, lit)
                break
            else:
                continue
            break
    return best, _lit(room, x, y, h, row["lumens"], full), room["purpose"], h, any(o["kind"] in ("counter", "open") for o in room["openings"])


def subject(row):
    return row["kind"] in ("Room", "Hearth") and not row["shadow"] and row["owner"] in shells.published()


def apply(rows, workers=7):
    """Fit every unshadowed room and hearth lamp of the table in place. -> a line for the build log."""
    mine = [i for i, r in enumerate(rows) if subject(r)]
    with ProcessPoolExecutor(workers) as ex:
        got = list(ex.map(fit, [rows[i] for i in mine], chunksize=8))
    loss = lambda j: (got[j][1] - (got[j][0][7] if got[j][0] else 0)) * (1.5 if got[j][4] and got[j][2] in ("shop", "hall") else 1)  # noqa: E731
    cast = set(sorted(range(len(mine)), key=lambda j: -loss(j))[:CAST])
    kept = moved = 0
    for j, i in enumerate(mine):
        row, (best, _, _, h, _) = rows[i], got[j]
        if j in cast:
            row["shadow"] = True
            continue
        if best is None:
            row["radius"] = 140
            continue
        if best[1] == 0 and best[4] >= row["radius"] / 100 - .01:
            kept += 1
            continue
        moved += best[1] > 0
        lot = _lots()[row["owner"]]
        row["at"] = [round(v, 1) for v in frame.ue(*frame.lot_to_plan(lot, best[2], best[3]), lot["floor"] + h)]
        row["radius"], row["lumens"] = int(round(best[4] * 100)), int(round(best[5]))
    return f"{len(mine)} room and hearth lamps: {kept} as they were, {moved} moved, casting a shadow {', '.join(sorted(rows[mine[j]]['owner'] for j in cast))}, median reach {np.median([rows[i]['radius'] for i in mine]) / 100:.1f} m"


def shares(rows):
    """{room id: share of its floor lit} for every room with a lamp, its lamps and hearth together."""
    sums = {}
    for r in rows:
        if r["kind"] in ("Room", "Hearth") and r["owner"] in shells.published():
            room, x, y, h = room_of(_lots()[r["owner"]], r)
            sums[room["id"]] = sums.get(room["id"], 0) + inside(room, x, y, h, r["lumens"], r["radius"] / 100)["floor"]
    return {k: float((v >= SEEN).mean()) for k, v in sums.items()}


def dark(rows):
    """Lamplit rooms under a quarter that nobody has accounted for."""
    return {k: round(v, 2) for k, v in shares(rows).items() if v < QUARTER and k not in DIM}


ROUTE, HALF = .05, .5                          # lux that reads as about 13 of 255 on Epic, and the share of an entry room's floor that must have it
WORK = ("shop", "hall", "living", "watch", "office", "workshop")


def entries():
    """{room id: (lot, room, [door spots])} of the room one steps into in every occupied house. Landmarks have their own lamps, and the open
    sheds of the wharf stand in moonlight."""
    from tools.shuangjin.dressing import night
    out = {}
    for k in sorted(night.plan()[0]):
        lot = _lots()[k]
        ground = [r for r in shells.published()[k]["rooms"] if not r["storey"] and r["purpose"] in WORK]
        if lot["family"] in ("landmark", "shed") or not ground:
            continue
        with_door = [r for r in ground if any(o["kind"] == "door" for o in r["openings"])]
        r = max(with_door or ground, key=lambda r: ((r["purpose"] != "workshop"), (r["rect"][2] - r["rect"][0]) * (r["rect"][3] - r["rect"][1])))
        x0, y0, x1, y1 = r["rect"]
        mid = lambda a, b, lo, hi: (max(a, lo) + min(b, hi)) / 2  # noqa: E731
        out[r["id"]] = lot, r, [(mid(q[0], q[2], x0, x1), mid(q[1], q[3], y0, y1)) for o in r["openings"] if o["kind"] == "door" for q in [o["keepout"]]]
    return out


def seen_from(lot, room, spots, lamps):
    """(share of the floor a player can read, lux inside each door) under lamps given as (x, y, height, lumens, reach)."""
    x0, y0, x1, y1 = room["rect"]
    X, Y = np.meshgrid(np.arange(x0 + .2, x1, .3), np.arange(y0 + .2, y1, .3))
    x, y = np.concatenate([X.ravel(), [p[0] for p in spots]]), np.concatenate([Y.ravel(), [p[1] for p in spots]])
    e = np.zeros(len(x))
    for a, b, h, lumens, reach in lamps:
        dz = h - room["floor"]
        if dz > 0:
            d2 = (x - a) ** 2 + (y - b) ** 2 + dz * dz
            e += lux(lumens, reach, d2, dz / np.sqrt(d2))
    return float((e[:X.size] >= ROUTE).mean()), e[X.size:].tolist()


def unlit(rows):
    """{entry room: why} where a player who comes in cannot read the floor or the way in."""
    lamps, out = {}, {}
    for q in rows:
        if q["kind"] in ("Room", "Hearth") and q["owner"] in shells.published():
            room, x, y, h = room_of(_lots()[q["owner"]], q)
            if not room["storey"]:
                lamps.setdefault(q["owner"], []).append((x, y, h, q["lumens"], q["radius"] / 100))
    for k, (lot, room, spots) in entries().items():
        share, door = seen_from(lot, room, spots, lamps.get(lot["id"], []))
        if share < HALF or min(door, default=1) < ROUTE:
            out[k] = f"{share:.0%} of the floor, " + " and ".join(f"{v:.3f}" for v in door) + " lux inside the door"
    return {k: v for k, v in out.items() if k not in SHY}


def faults(rows):
    """Everything that forbids writing a light table, as lines."""
    return [*(f"{k}: {v:.0%} of its floor lit and no reason in lampfit.DIM" for k, v in dark(rows).items()), *(f"{k}: entry room too dark, {v}" for k, v in unlit(rows).items())]


def stale(rows):
    """Entries of DIM that no longer hold: the room is lit well enough by now, or has no lamp at all."""
    got = shares(rows)
    return {k: round(got[k], 2) if k in got else "no lamp" for k in DIM if not got.get(k, 1.0) < QUARTER + .05}


def hang(room_id):
    """Best places for the lantern of night.HUNG in a room as it stands furnished without its floor lamp: [(score, share of the floor, lux
    inside the doors, places)]. Two lanterns are tried only in an entry room where one does not do."""
    import random

    from tools.shuangjin.dressing import compose, night, rooms
    lot = _lots()[room_id[:5]]
    room = next(r for r in shells.published()[lot["id"]]["rooms"] if r["id"] == room_id)
    entry = room_id in entries()
    spots = entries()[room_id][2] if entry else []
    known = night.HUNG.pop(room_id, None)
    items = [it for it in next(r[3] for r in rooms.dress_lot(lot["id"])[1] if r[0] == room_id) if it.prop != "Lamp_Floor" or it.base is not None]
    if known:
        night.HUNG[room_id] = known
    r = compose.Room(lot, room, random.Random(1), compose.blocks_from_shell(shells.mesh(lot["id"]), room))
    for it in items:
        it.base = None                             # only the space they take matters here
    r.rebuild(items)
    x0, y0, x1, y1 = room["rect"]
    lamp = rooms.lantern(r)
    h = room["floor"] + night.HEAD - compose.info("Lantern_Small")["min"][2] - .24
    single = []
    step = max(.4, math.sqrt((x1 - x0) * (y1 - y0) / 220))
    for x in np.round(np.arange(x0 + .7, x1 - .6, step), 2):       # tried exactly as the table will say it
        for y in np.round(np.arange(y0 + .6, y1 - .5, step), 2):
            if r._fits(r._place(lamp, x, y, 0)) is None:
                continue
            e, s = frame.lot_to_plan(lot, x, y)
            row = {"at": [round(v, 1) for v in frame.ue(e, s, lot["floor"] + h)], "kind": "Room", "lumens": 230, "radius": 640, "shadow": False, "owner": lot["id"]}
            best = fit(row)[0]
            if best and best[4] >= 2.6 - .2 * (not entry):
                single.append(((float(x), float(y)), (best[2], best[3], h, best[5], best[4])))

    def judge(some):
        share, door = seen_from(lot, room, spots, [q[1] for q in some])
        return min(share, .85) + 3 * min([.12, *door]) - .15 * (len(some) - 1), round(share, 2), [round(v, 3) for v in door], [q[0] for q in some]
    out = sorted((judge([q]) for q in single), key=lambda q: -q[0])
    if entry and (not out or out[0][1] < HALF or min(out[0][2], default=1) < ROUTE):
        few = sorted(single, key=lambda q: -judge([q])[0])[::max(1, len(single) // 40)]
        out = sorted(out + [judge([a, b]) for i, a in enumerate(few) for b in few[i + 1:] if math.dist(a[0], b[0]) > 2], key=lambda q: -q[0])
    return room_id, out[:3]


if __name__ == "__main__":                         # places for the lanterns of the named rooms, or of all entry rooms that are too dark
    import json
    import sys
    want = sys.argv[1:] or list(unlit(json.loads((frame.STAGE / "Placements/lights_dressing.json").read_text(encoding="utf-8"))["rows"]))
    with ProcessPoolExecutor(7) as ex:
        for name, got in ex.map(hang, want):
            print(name, *got, sep="\n    " if len(want) < 9 else "  ", flush=True)
