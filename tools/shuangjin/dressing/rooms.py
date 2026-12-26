"""Furnish every published room and write the interior placement tables.

  python -m tools.shuangjin.dressing.rooms [lot ids...]     with ids: reports only, writes nothing
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import copy
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

from tools.shuangjin.common import cache_data, frame
from tools.shuangjin.dressing import compose, library, night, recipes, shells

OUT = frame.ROOT / "Saved/dressing/rooms.sjc"


@lru_cache(1)
def lots() -> dict:
    return {q["id"]: q for q in frame.load_city()["lots"]}


def dress_lot(lot_id: str, clean: bool = True):
    """-> (rooms: [(room id, purpose, fill, [Item...], misses)], counters are inside the items)."""
    lot = lots()[lot_id]
    L = dict(shells.published()[lot_id], storeys=lot["storeys"])
    m = shells.mesh(lot_id)
    from tools.shuangjin.dressing import verify
    out, done = [], []
    for data in L["rooms"]:
        r = compose.Room(lot, data, random.Random(f"{data['id']}:dress"), compose.blocks_from_shell(m, data))
        if L["family"] == "landmark":
            from tools.shuangjin.dressing import landmark_rooms
            landmark_rooms.dress(r, L)
        else:
            recipes.dress(r, L)
            recipes.ensure(r, verify.ROLES.get(r.purpose, ()), verify.SAME)
        out.append((r.id, r.purpose, round(r.fill_ratio(), 3), r.items, r.fails))
        r.n = len(r.items)
        done.append(r)
    for r, q in zip(done, out):
        if m is not None:
            clear_walls(lot_id, r, q[3])
    if clean and verify.prune(lot_id, out) and L["family"] != "landmark":
        for r, q in zip(done, out):
            if len(q[3]) != r.n:
                again(r, q[3], L)
    for r, q in zip(done, out):
        if r.id in night.HUNG:
            hang_lamp(r, q[3])
        if m is not None:
            clear_walls(lot_id, r, q[3])
    return lot_id, out


def clear_walls(lot_id, r, items):
    """Wall faces differ from the room record by up to 16 mm. What reaches into one comes out of it, with everything that rests on it."""
    from tools.shuangjin.dressing import verify
    for _ in range(4):                                             # a corner piece leaves two walls, and what it carries may reach further
        moved = set()
        for i, deep, out in sorted(verify.in_wall(lot_id, r.data, items), key=lambda q: -q[1]):
            while items[i].kind == "on":
                i = items[i].base
            if items[i].kind not in ("floor", "wall") or deep <= verify.WALL / 2 or (i, out) in moved:
                continue
            moved.add((i, out))
            group = {i}
            while more := {j for j, it in enumerate(items) if it.base in group} - group:
                group |= more
            for j in group:
                items[j].e += out[0] * (deep + .0005)
                items[j].s += out[1] * (deep + .0005)


def lantern(r):
    k = compose.K("hung lantern", r.ceiling)
    k.drop("Lantern_Small", 0, 0, night.HEAD - compose.info("Lantern_Small")["min"][2])
    return k


def hang_lamp(r, items):
    """The floor lamp of a room in night.HUNG goes, a paper lantern hangs over the room. Everything else stays as it is. Without a free
    place for the lantern the floor lamp stays, and the miss is reported like any other."""
    order = [i for i, it in enumerate(items) if it.prop != "Lamp_Floor"]
    new = {i: n for n, i in enumerate(order)}
    kept = [copy.copy(items[i]) for i in order]
    for it in kept:
        if it.base is not None:
            it.base = new[it.base]
    r = compose.Room(r.lot, r.data, random.Random(0), r.blocks)    # above every head: no aisle a recipe kept clear counts, only doors and things
    r.rebuild(kept)
    for at in night.HUNG[r.id]:
        hung = r._place(lantern(r), *at, 0)
        if r._fits(hung) is None:
            print(f"  {r.id}: no place for its lantern at {at[0]:.2f}, {at[1]:.2f}")
            return
        r._commit(hung)
    items[:] = r.items


def again(r, items, L):
    """A room that lost a piece it needs gets the plain version, on a grid that knows what is still there."""
    from tools.shuangjin.dressing import verify
    kept = list(items)
    r.rebuild(kept)
    recipes.ensure(r, verify.ROLES.get(r.purpose, ()), verify.SAME)
    items[:] = r.items


def _safe(lot_id):
    try:
        return dress_lot(lot_id)
    except Exception:
        import traceback
        return lot_id, traceback.format_exc()


def dress_all(ids=None):
    ids = ids or sorted(shells.published())
    library.catalog()
    with ProcessPoolExecutor(min(7, len(ids))) as ex:
        res = dict(ex.map(_safe, ids, chunksize=2))
    bad = {k: v for k, v in res.items() if isinstance(v, str)}
    for k, v in list(bad.items())[:4]:
        print(k, v[-900:])
    return {k: v for k, v in res.items() if k not in bad}, bad


def row(lot: dict, it: compose.Item, room: str | None = None) -> dict:
    e, s = frame.lot_to_plan(lot, it.e, it.s)
    x, y, z = frame.ue(e, s, lot["floor"] + it.z)
    prop = it.prop if lot["id"] in night.plan()[0] or lot["id"][0] != "D" else night.OUT.get(it.prop, it.prop)
    q = {"mesh": f"SM_{prop}", "at": [round(x, 2), round(y, 2), round(z, 2)], "yaw": round((lot["yaw"] + it.yaw + 180) % 360 - 180, 2), "owner": lot["id"], "dry": True}
    for angle in ("pitch", "roll"):
        if value := round(float(getattr(it, angle, 0)), 4):
            q[angle] = value
    lo, hi = compose.box_of(it.prop, it.scale)
    size = max(hi - lo)
    q["cull"] = 0 if size > 2.6 else 9000 if size > 1.0 else 5000 if size > .45 else 2800
    if size < .5:
        q["shadow"] = False
    if compose.info(it.prop)["hulls"] == 0 or compose.info(it.prop).get("flat"):
        q["solid"] = False
    if it.scale != 1.0:
        q["scale"] = list(it.scale) if isinstance(it.scale, tuple) else it.scale
    if room:
        q["room"] = room
    if it.role:
        q["role"] = it.role
    return q


def main(ids):
    res, bad = dress_all(ids)
    n = sum(len(r[3]) for rooms in res.values() for r in rooms)
    miss = [(r[0], f) for rooms in res.values() for r in rooms for f in r[4]]
    print(f"{len(res)} lots, {sum(map(len, res.values()))} rooms, {n} pieces, {len(miss)} clusters did not fit, {len(bad)} lots failed")
    fills = {}
    for rooms in res.values():
        for r in rooms:
            fills.setdefault(r[1], []).append((r[2], r[0], len(r[3])))
    for p, f in sorted(fills.items()):
        f.sort()
        print(f"  {p:9s} {len(f):4d}  floor use {f[0][0]:.2f} {f[len(f) // 2][0]:.2f} {f[-1][0]:.2f}  barest {f[0][1]}  pieces {sum(q[2] for q in f) / len(f):.0f}")
    if ids or bad:
        print("\n".join(f"  {a}: {b}" for a, b in miss[:30]))
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(cache_data.dumps(res))
    by = {}
    for k, rooms in res.items():
        for rid, _, _, items, _ in rooms:
            by.setdefault(k[:2], []).extend(row(lots()[k], it, rid) for it in items)
    for d, rows in sorted(by.items()):
        frame.write_json(frame.STAGE / "Placements" / f"rooms_dressing_{d}.json", {"schemaVersion": 1, "table": f"rooms_dressing_{d}", "rows": rows})
        print("  wrote", d, len(rows))


if __name__ == "__main__":
    main(sys.argv[1:])
