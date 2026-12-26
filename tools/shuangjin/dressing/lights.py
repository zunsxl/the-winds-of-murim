"""Lights and effects that belong to the props:  python -m tools.shuangjin.dressing.lights

Each light follows a placed lantern, lamp or fire. Run after rooms.py and streets.py.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.common import cache_data, frame
from tools.shuangjin.dressing import compose, night, rooms, shells, sites, streets

MAX_SHADOW = 18
FILL = [   # Low preset only: the places a player must be able to read without Lumen
    (293, 226, 10.8), (293, 240, 10.2), (280, 256, 10.0), (291, 262, 10.0), (268, 281, 9.6), (240, 322, 7.8), (214, 361, 6.5), (186, 385, 5.7), (168.6, 338, 7.4), (170, 312, 4.0), (156, 254, 4.0), (178, 270, 4.0),
    (160, 92, 8.0), (92, 226, 2.2), (355, 291, 13.8), (176, 445, 18.0)]


def at(lot, e, s, z):
    q = frame.lot_to_plan(lot, e, s)
    return [round(v, 1) for v in frame.ue(*q, lot["floor"] + z)]


def light(lot, e, s, z, kind, lumens, radius, kelvin, shadow=False, source=16, push=None):
    """Lumens are relative weights on the agreed scale (threshold 560). The engine applies one factor to every lamp.
    push = (yaw, metres): the light point stands off the wall in front of its lamp, so plaster never takes a hot spot."""
    if push:
        a = math.radians(push[0])
        e, s = e - math.sin(a) * push[1], s + math.cos(a) * push[1]
    return {"at": at(lot, e, s, z), "kind": kind, "lumens": lumens, "radius": radius, "kelvin": kelvin, "shadow": shadow, "owner": lot["id"], "sourceRadius": source}


WALL = .23                                     # lime wall between posts, metres
SHIFT = 1.2                                    # how far a light point may stand from its own lamp
SPILL = ("counter", "open")                    # what lets light out on purpose. Doors are shut after dark and paper keeps its glow


def ways_out(lot, rooms_, room, e, s, reach, rays=72):
    """Where light from (e, s) leaves the enclosed rooms of its storey, ray by ray: the distances at which it would have to pass a closed
    outer wall. A porch and a gallery are outdoors. Leaving through an open front is no fault, and neither is a party wall."""
    shut = [q for q in rooms_ if q["storey"] == room["storey"] and q["purpose"] not in ("porch", "gallery")]
    joined = {side for side, key in (("W", "left"), ("E", "right")) if (lot.get("joined") or {}).get(key)} if lot["door"] in "NS" else set()
    if lot["door"] == "N":                     # left and right are seen from the street
        joined = {{"W": "E", "E": "W"}[q] for q in joined}
    out = []
    for a in np.arange(rays) * 2 * math.pi / rays:
        x, y = math.cos(a), math.sin(a)
        d, here, been = 0.0, room, []
        while d < reach:
            x0, y0, x1, y1 = here["rect"]
            tx = ((x1 if x > 0 else x0) - e) / x if abs(x) > 1e-9 else 1e9
            ty = ((y1 if y > 0 else y0) - s) / y if abs(y) > 1e-9 else 1e9
            d, side = min((tx, "E" if x > 0 else "W"), (ty, "S" if y > 0 else "N"))
            px, py = e + x * (d + WALL + .08), s + y * (d + WALL + .08)
            been.append(here["id"])                # a ray never comes back into a room: records may overlap at a corner
            nxt = next((q for q in shut if q["id"] not in been and q["rect"][0] - .06 <= px <= q["rect"][2] + .06 and q["rect"][1] - .06 <= py <= q["rect"][3] + .06), None)
            if nxt:
                here = nxt
                continue
            along = e + x * d if side in "NS" else s + y * d
            free = any(o["side"] == side and (o["kind"] in SPILL or o["kind"] == "window" and not o.get("paper")) and abs(along - o["at"][0 if side in "NS" else 1]) < o["width"] / 2 for o in here["openings"])
            if not free and side not in joined and d < reach:
                out.append(d)
            break
    return out


def contain(lot, rooms_, room, q):
    """Keep an unshadowed lamp inside its house: shift its point a step into the room, then end its reach at the outer face of the nearest
    closed wall. Returns metres of (shift, old reach, new reach), or None where nothing leaked."""
    if q["shadow"] or q["kind"] not in ("Room", "Hearth"):
        return None
    reach = q["radius"] / 100
    e, s, z = frame.plan(*q["at"])
    a = math.radians(-lot["yaw"])
    u, v = e - lot["e"], s - lot["s"]
    e, s = u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a)
    x0, y0, x1, y1 = room["rect"]
    e, s = min(max(e, x0 + .1), x1 - .1), min(max(s, y0 + .1), y1 - .1)
    near = min(ways_out(lot, rooms_, room, e, s, reach), default=reach)
    if near + WALL >= reach:
        return None
    best = (near, 0.0, e, s)
    for r in (.4, .8, SHIFT):                  # the shortest shift that wins real room
        for b in np.arange(16) * math.pi / 8:
            x, y = e + r * math.cos(b), s + r * math.sin(b)
            if x0 + .4 < x < x1 - .4 and y0 + .4 < y < y1 - .4:
                d = min(ways_out(lot, rooms_, room, x, y, reach, 36), default=reach)
                if d > best[0] + .15:
                    best = (d, r, x, y)
    near = min(ways_out(lot, rooms_, room, best[2], best[3], reach), default=reach)
    new = min(reach, near + WALL)
    q["at"] = at(lot, best[2], best[3], z - lot["floor"])
    q["radius"] = int(round(new * 100))
    # The engine fades a lamp to nothing at its reach. Give back what that takes from the middle of the room, never at the wall.
    fade = lambda d, r: (1 - (d / r) ** 4) ** 2  # noqa: E731
    q["lumens"] = int(round(q["lumens"] * fade(.6 * new, reach) / fade(.6 * new, new)))
    return best[1], reach, new


def off(it, key):
    """A prop's own point (lamp flame, steam, smoke) in lot-local metres."""
    p = compose.info(it.prop)[key]
    if getattr(it, "pitch", 0) or getattr(it, "roll", 0):
        from tools.shuangjin.dressing.footing import rotation
        return rotation(it).apply(np.asarray(p) * it.scale * [1, -1, 1]) + [it.e, it.s, it.z]
    a = math.radians(it.yaw)
    return it.e + p[0] * math.cos(a) + p[1] * math.sin(a), it.s + p[0] * math.sin(a) - p[1] * math.cos(a), it.z + p[2]


def eave(lot):
    """Tile lip over the door: (outward distance, height) in the lot frame, read from the shell."""
    n = np.array(streets.SIDE[lot["door"]], float)
    v = np.vstack(shells.mesh(lot["id"]).v) * [1, -1, 1]
    half = (lot["d"] if n[1] else lot["w"]) / 2
    out = v[:, :2] @ n
    m = (out > half + .2) & (v[:, 2] > 2.4) & (np.abs(v[:, :2] @ [-n[1], n[0]]) < 2.5)
    if m.sum() < 8:
        return None
    lo = v[m][:, 2].min()
    low = m & (v[:, 2] < lo + .5)
    r = float(np.percentile(out[low], 97))
    return r, float(v[low & (out > r - .15)][:, 2].min())


def main():
    lots = rooms.lots()
    home, lit = night.plan()
    dressed = cache_data.loads(rooms.OUT.read_bytes())
    street = cache_data.loads(streets.OUT.read_bytes())
    L, E = [], []
    casts, held = 0, []
    for lot, sid, _, items in street:
        for it in items:
            if it.role == "threshold":
                size = it.prop.split("_")[1]
                lm, rad, z = {"Small": (380, 520, -.24), "Medium": (560, 640, -.31), "Large": (760, 760, -.37), "Red": (620, 720, -.66)}[size]
                sh = lot["id"] in night.SHADOW and casts < MAX_SHADOW
                casts += sh
                push = (it.yaw, .35)
                if lot["id"] == "D4-10" and it.prop == "Lantern_Medium":
                    # The street-side offset lights the tea seller's paper face head-on from the tower walk.
                    # Keep the paper's own glow and cast the spill from the bottom of its tassel.
                    z = float(compose.box_of(it.prop, it.scale)[0][2])
                    push = None
                L.append(light(lot, it.e, it.s, it.z + z, "Threshold", lm, rad, 2700 if size == "Red" else 2850, sh, 18, push))
            if it.role == "waymark":                                # reads as paper and a small pool below it, and reaches no wall beyond the turn
                L.append(light(lot, it.e, it.s, it.z - .2, "Threshold", 150, 320, 2850, False, 12))
            info = compose.info(it.prop)
            if "steam" in info and lot["id"] in home:
                E.append({"kind": "Cooking", "at": at(lot, *off(it, "steam")), "extent": [11, 11, 3], "owner": lot["id"]})
            if it.prop == "Pitch_Pot":
                E.append({"kind": "Cooking", "at": at(lot, *off(it, "smoke")), "extent": [8, 8, 3], "owner": lot["id"]})
    for k, rs in dressed.items():
        lot = lots[k]
        mark = lot["family"] == "landmark"
        L0, seen = len(L), set()
        records = shells.published()[k]["rooms"]
        for rid, purpose, _, items, _ in rs:
            first = len(L)
            for it in items:
                info = compose.info(it.prop)
                busy = k in home
                if busy and "light" in info and not mark:
                    p = off(it, "light")
                    st = "Stove" in it.prop or it.prop == "Brazier"
                    if st and "hearth" not in seen:
                        seen.add("hearth")
                        L.append(light(lot, *p, "Hearth", 200, 340, 2650, source=18, push=(it.yaw, .3)))
                    elif it.prop == "Lamp_Floor" and ("lamp", it.z > 2) not in seen and len(L) - L0 < 4:
                        seen.add(("lamp", it.z > 2))
                        L.append(light(lot, *p, "Room", 230 if purpose in ("shop", "hall", "watch", "living") else 170, 640, 2900, source=20, push=(it.yaw, .5)))
                    elif it.prop in ("Lamp_Oil", "Candle", "Candlesticks_Pair") and len(L) == L0 and purpose in ("shop", "living", "office", "hall", "workshop"):
                        L.append(light(lot, *p, "Room", 120, 480, 2750, source=15, push=(it.yaw, .2)))
                if mark and it.prop == "Lamp_Floor":
                    L.append(light(lot, *off(it, "light"), "Room", 170, 600, 2900, source=20, push=(it.yaw, .5)))
                if mark and it.prop == "Lantern_Bracket":          # a working lamp on a wall, lit from its own paper body
                    a = math.radians(it.yaw)
                    L.append(light(lot, it.e + .46 * math.sin(a) * -1, it.s + .46 * math.cos(a), it.z - .24, "Room", 150, 460, 2850, source=14))
                if "steam" in info and busy and "steam" not in seen:
                    seen.add("steam")
                    E.append({"kind": "Cooking", "at": at(lot, *off(it, "steam")), "extent": [11, 11, 3], "owner": k})
                if "incense" in info and "incense" not in seen:
                    seen.add("incense")
                    E.append({"kind": "Incense", "at": at(lot, *off(it, "incense")), "extent": [2.5, 1, 1], "owner": k})
            for q in L[first:]:
                got = contain(lot, records, next(r for r in records if r["id"] == rid), q)
                if got:
                    held.append((k, q["kind"], *got))
        if lot["use"].lower().endswith("shed"):
            r = shells.published()[k]["rooms"][0]["rect"]
            E.append({"kind": "Dust", "at": at(lot, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, 2.2), "extent": [round((r[2] - r[0]) * 40), round((r[3] - r[1]) * 40), 140], "owner": k})
        if k[:2] in ("D2", "D4") and not mark and not lots[k]["family"] == "shed":
            q = eave(lot)
            if q:
                n = streets.SIDE[lot["door"]]
                span = (lot["w"] if n[1] else lot["d"]) * 46
                E.append({"kind": "Drip", "at": at(lot, n[0] * q[0], n[1] * q[0], q[1] - .02), "extent": [round(span), 10, 10] if n[1] else [10, round(span), 10], "yaw": lot["yaw"], "owner": k})
    H = sites.height()
    for e, s, _ in FILL:
        L.append({"at": [round(v, 1) for v in frame.ue(e, s, float(H(e, s)) + 2.8)], "kind": "Fill", "lumens": 420, "radius": 1100, "kelvin": 3600, "shadow": False, "owner": "City", "sourceRadius": 60})
    near = [(a, b) for i, a in enumerate(L) if a["kind"] == "Threshold" for b in L[:i] if b["kind"] == "Threshold" and math.dist(a["at"], b["at"]) < 1100]
    frame.write_json(frame.STAGE / "Placements/lights_dressing.json", {"schemaVersion": 1, "table": "lights_dressing", "rows": L})
    frame.write_json(frame.STAGE / "Placements/effects_dressing.json", {"schemaVersion": 1, "table": "effects_dressing", "rows": E})
    frame.write_json(frame.STAGE / "Placements/occupied.json", {"schemaVersion": 1, "table": "occupied", "lots": sorted(home), "rows": []})
    from collections import Counter
    print(len(L), "lights", dict(Counter(q["kind"] for q in L)), "shadow casters", sum(q["shadow"] for q in L), "| thresholds closer than 11 m:", len(near))
    print(f"{len(held)} room and hearth lamps kept behind their outer walls, reach {np.median([q[3] for q in held] or [0]):.1f} -> {np.median([q[4] for q in held] or [0]):.1f} m, shortest {min([q[4] for q in held] or [0]):.1f} m")
    print(len(E), "effects", dict(Counter(q["kind"] for q in E)), "|", len(home), "of", len(lots), "lots occupied,", len(lit), "lit thresholds")


if __name__ == "__main__":
    main()
