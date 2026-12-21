"""Shared read-only room and UV helpers for Shuangjin D3 four-zone plugin modules (DEC-153)."""

from __future__ import annotations


def align_timber_wrap_uvs(m) -> None:
    """Turn long horizontal grain into the vertical axis of the weathered connective timber atlas."""
    start = 0
    for face, slot in zip(m.faces, m.indices):
        end = start + len(face)
        if m.row["slots"][slot] == "TimberWrap":
            uv = m.uvs[start:end]
            u, v = zip(*uv)
            if max(u) - min(u) > max(v) - min(v):
                m.uvs[start:end] = [(-y, x) for x, y in uv]
        start = end


def desk_room(desks, space, lot, catalog):
    """Build a service-desk furnished room from a per-lot floor service table."""
    import build_shuangjin_interiors as rooms

    number = int(lot["id"][-3:])
    service = desks[number][space["floor"]]
    if space["hasOpenFrontCounter"]:
        items = rooms.storefront(space, lot, catalog, number)
        rooms.trade_lamp(lot, items)
        parent = "WorkBench"
    else:
        preset = rooms.template(space["purpose"], space["layout"])
        berths = rooms.fit_bay(preset, space, lot, [], catalog, number)
        items = [
            dict(obj, offsetCm=[x, y, 0], yawDeg=yaw)
            for obj in preset["items"]
            if obj["supportId"] == "Ground"
            for x, y, yaw in [berths[obj["id"]]]
        ]
        parent = "F0"
    table = next(obj for obj in items if obj["id"] == parent)
    items = [obj for obj in items if obj["supportId"] != parent]
    for index, (code, u, v) in enumerate(rooms.SERVICE[service]):
        if service == "council":
            if code == "D23":
                u, v = -37, 0
            elif code == "C1":
                u, v = -40, -27
        if service == "customs":
            if code == "D26":
                u, v = 42, 11
            elif code == "B7":
                v = -23
        layer = "Functional" if code.startswith("D") else "Incidental"
        items.append(rooms.on_top(table, f"{service}_{index}", rooms.model(code), (u, v), layer))
    return items


def bay_room(bays, space, lot, catalog):
    """Build a task-and-wear furnished room from a per-lot (sample, wear) bay table."""
    import build_shuangjin_interiors as rooms

    number = int(lot["id"][-3:])
    sample, wear = bays[number][space["floor"]]
    if space["hasOpenFrontCounter"]:
        items = rooms.storefront(space, lot, catalog, sample - 1)
        rooms.trade_lamp(lot, items)
        return items

    preset = rooms.template(space["purpose"], space["layout"])
    family = rooms.task_family(lot, space["purpose"])
    contact = rooms.contact_mark(preset, preset["items"][0], wear)
    berths = rooms.fit_bay(preset, space, lot, [contact], catalog, sample)
    return rooms.apply_task(
        preset,
        {"useVariant": rooms.stem(family, sample), "berths": berths, "additional": [contact]},
    )
