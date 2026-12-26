"""Probe saved Crossings collision with `python tools/shuangjin/engine/run.py traversal`.

This is a centreline clearance screen in the editor. It cannot prove locomotion,
moving doors, room circulation, shoulder or load clearance, or cooked collision.
Nothing in the level is moved, opened, saved or excluded from a query.
"""
from __future__ import annotations

import hashlib
import math
import traceback

from tools.shuangjin.common.frame import ROOT, SOURCE, load_city, plan, ue as world_cm, write_json
from tools.shuangjin.engine.district_views import (
    DISTRICT_APPROACH_TURNS, DISTRICT_OPEN_DOORS, DISTRICT_ROOM_TURNS, _ROOMS,
)

PROFILE = "MurimGhostCamera"  # Blocks WorldStatic, WorldDynamic and the closed door leaves.
PITCH, FOOT, STEP = 12., 4., 18.  # cm, less than half a 26 cm going between probes
RADIUS, HEAD = 40., 180.  # AC-010 width. 180 cm is a screening height.
REPORT = ROOT / "Saved/Crossings/traversal.json"


def haul(tread):
    """Distance from the lip in goings along the bank normal in infra/banks.py."""
    t = tread * .28 / math.hypot(7.2, 2.2)
    return (52.1 - t * 7.2, 294.2 - t * 2.2, 2. - max(0, tread) * 2.8 / 17)


def routes(city):
    """Use the actual grade breaks, including level rests and the offset court entry."""
    streets = {s["id"]: s["points"] for s in city["streets"]}

    def join(*ids):
        path = streets[ids[0]].copy()
        for sid in ids[1:]:
            if path[-1] != streets[sid][0]:
                raise ValueError(f"Broken route to {sid}")
            path.extend(streets[sid][1:])
        return path

    # ST-40a shares the final four flights of ST-05b. The two public exits
    # leave the practice floor without ever going through the hall.
    paths = {s["id"]: s["points"] for s in city["streets"]
             if s["kind"] == "stair" and s["id"] not in {"ST-05b", "ST-05d", "ST-40a"}}
    court = (291, 259, 10)
    edge, landing, nose = next(p["line"] for p in city["piers"] if p["id"] == "East quay pier")
    paths.update({
        "pilgrim-to-beacon": join("ST-05a", "ST-05b", "ST-05c", "ST-05d"),
        "freight-to-customs": join("ST-00b", "ST-00c") + streets["ST-00d"][1:3],
        "arch-to-hall": join("ST-58a", "ST-26") + [court, (302, 259, 10), (304, 259, 10.9), (305, 259, 10.9)],
        "hall-to-sliders": [(314, 259, 10.9), (307, 259, 10.9)],
        "court-to-tea": [court, *streets["ST-43"]],
        "court-to-high-street": [court, (285, 266, 10), (285, 273, 10), *reversed(streets["ST-58d"])],
        "west-walk": streets["ST-44"],
        "east-quay": [(206, 263, 4), edge, landing, (nose[0] - .6, *nose[1:])],
        "haul-steps-dry": [haul(-1.5), haul(0), haul(10.5)],  # turn on tread 11, 19 cm above water
    })
    for district, (room, street, inside, opening, yaw) in _ROOMS.items():
        turns = DISTRICT_APPROACH_TURNS.get(room, ())
        if yaw is None:
            paths[room] = [street, (*opening, inside[2]), *turns, inside]  # open sling shed
        else:
            x, y = DISTRICT_OPEN_DOORS[f"district-{district}-room-in"][0][:2]
            paths[room] = [street, *turns, (*plan(x, y)[:2], inside[2])]  # porch, outside the shut leaf
            if room in DISTRICT_ROOM_TURNS:
                paths[room + "-inside"] = [*DISTRICT_ROOM_TURNS[room], inside]  # crossing the door needs play
    return paths


def samples(path):
    points = [world_cm(*p) for p in path]
    yield points[0]
    for a, b in zip(points, points[1:]):
        n = math.ceil(math.dist(a[:2], b[:2]) / PITCH)
        if not n:
            raise ValueError(f"Zero run at {a}")
        for i in range(1, n + 1):
            yield tuple(x + (y - x) * i / n for x, y in zip(a, b))


def treads(city):
    """Expected support at tread centres. A bare bank can have the right grade."""
    for f in city["stairs"]:
        sid = f["street"]
        if sid == "ST-40a":  # built once as the wider ST-05b
            continue
        route = "pilgrim-to-beacon" if sid in {"ST-05b", "ST-05d"} else sid
        a, b = sorted((f["from"], f["to"]), key=lambda q: q[2])
        yield route, f["id"], "SM_Stair_" + sid.replace("-", ""), a, b, f["risers"], f["risers"]
    south = next(c for c in city["crossings"] if c["id"] == "South")
    for i, f in enumerate(south["flights"], 1):
        # The final rise is onto the arch landing, so n-1 intermediate treads.
        yield "arch-to-hall", f"arch-{i}", "SM_SouthArch_Deck", f["from"], f["to"], f["risers"], f["risers"] - 1
    pier = next(p for p in city["piers"] if p["id"] == "East quay pier")
    yield "east-quay", pier["id"], "SM_Pier_Eastquaypier", *pier["line"][:2], pier["risers"], pier["risers"]
    yield "haul-steps-dry", "wharf", "SM_HaulSteps", haul(0), haul(11), 11, 11


def check_treads(city, rows, trace):
    for route, name, mesh, a, b, rises, count in treads(city):
        row = rows[route]
        row["treads"] = row.get("treads", 0) + count
        for i in range(count):
            e, s = (p + (q - p) * (i + .5) / count for p, q in zip(a[:2], b[:2]))
            x, y, h = world_cm(e, s, a[2] + (b[2] - a[2]) * (i + 1) / rises)
            hit = trace((x, y, h + 50), (x, y, h - 30), FOOT)
            if not hit or hit["overlap"] or hit["mesh"] != mesh or abs(hit["z"] - FOOT - h) > 4:
                row["faults"] += 1
                row["examples"].append(dict(reason=f"{name} tread {i + 1} expected {mesh} within 4 cm",
                                            atCm=[round(v, 1) for v in (x, y, h)], hit=hit))


def check(path, trace):
    """A small sphere bridges paving joints. A second finds where the rounded
    base of a 40 cm capsule must lift over a nosing. Keep the head at 180 cm
    above measured footing even when the base has to clear the next tread.
    """
    result = dict(pointsM=path, stations=0, sweeps=0, maxRiseCm=0., faults=0, examples=[])
    previous = None

    def fault(reason, hit=None, **details):
        result["faults"] += 1
        result["examples"].append(dict(reason=reason, atCm=[round(v, 1) for v in point], hit=hit, **details))

    for point in samples(path):
        result["stations"] += 1
        x, y, z = point
        contacts = []
        for radius in (FOOT, RADIUS):
            hit = trace((x, y, z + radius + 60), (x, y, z + radius - 60), radius)
            if not hit or hit["overlap"]:
                fault(f"missing or overlapping support r={radius}", hit)
                break
            contacts.append(hit)
        if len(contacts) < 2:
            previous = None
            continue
        foot, body = contacts
        floor, base = foot["z"] - FOOT, body["z"] - RADIUS
        # On the steepest stair a 40 cm round base reaches two treads
        # ahead. Flag larger lifts instead of riding over an obstruction.
        lift = max(0., base - floor)
        if lift > 28:
            fault("obstruction below capsule", body, foot=foot, liftCm=round(lift, 3))
        if previous:
            a, b, h, last_lift, last_foot = previous
            rise = abs(floor - h)
            result["maxRiseCm"] = max(result["maxRiseCm"], round(rise, 3))
            if rise > STEP + .01:  # 0.1 mm query tolerance
                fault(f"support jump {rise:.3f} cm", foot, previous=last_foot, deltaCm=round(floor - h, 3))
            half = (HEAD - min(28., max(lift, last_lift)) - 3.) / 2  # 3 cm sweep skin
            start, end = (a, b, h + HEAD - half), (x, y, floor + HEAD - half)
            for direction, p, q in (("out", start, end), ("back", end, start)):
                result["sweeps"] += 1
                obstruction = trace(p, q, RADIUS, half)
                if obstruction:
                    fault(f"blocked {direction}", obstruction)
        previous = (x, y, floor, lift, foot)
    if not result["sweeps"]:
        fault("no supported segments")
    return result


def queries(ue, world):
    options = (PROFILE, False, [], ue.DrawDebugTrace.NONE, True)

    def trace(a, b, radius, half=None):
        args = (world, ue.Vector(*a), ue.Vector(*b), radius)
        hit = (ue.SystemLibrary.sphere_trace_single_by_profile(*args, *options) if half is None else
               ue.SystemLibrary.capsule_trace_single_by_profile(*args, half, *options))
        if hit is None:
            return None
        fields = hit.to_tuple()  # native BreakHitResult
        if not fields[0]:
            return None
        actor, component = fields[9:11]
        mesh = component.get_editor_property("static_mesh") if isinstance(component, ue.StaticMeshComponent) else None
        return dict(z=fields[4].z, overlap=fields[1], actor=actor.get_actor_label() if actor else "",
                    mesh=mesh.get_name() if mesh else "", impactCm=[round(v, 1) for v in fields[5].to_tuple()])
    return trace


def probe(trace, map_path, log):
    city = load_city()
    targets = routes(city)
    # On the first editor tick one can hit bare terrain through the ISMs.
    # Check known deck and tread meshes, not just a plausible elevation.
    controls = {"SM_SouthArch_Deck": (168.634, 344.902, 8.), "SM_NorthCrossing_Deck": (140.434, 158.827, 7.9),
                "SM_Stair_ST47": (270.87, 208, 10.8), "SM_Pier_Eastquaypier": (216.16, 263, 2.29)}
    stable = 0
    for _ in range(600):
        missing = {}
        for name, pos in controls.items():
            x, y, h = world_cm(*pos)
            hit = trace((x, y, h + 60), (x, y, h - 40), FOOT)
            if not hit or hit["mesh"] != name or hit["overlap"]:
                missing[name] = hit
        stable = 0 if missing else stable + 1
        if stable == 2:
            break
        yield
    else:
        raise RuntimeError(f"Unconfirmed collision after 600 ticks: {missing}")

    rows = {}
    for route, path in targets.items():
        rows[route] = check(path, trace)
        yield
    check_treads(city, rows, trace)
    for route, r in rows.items():
        if r["faults"]:
            log(f"traversal: {route} {r['faults']} faults, first {r['examples'][0]}")
    failed = [name for name, r in rows.items() if r["faults"]]
    write_json(REPORT, dict(mapSha256=hashlib.sha256(map_path.read_bytes()).hexdigest(),
                            surveySha256=hashlib.sha256((SOURCE / "city.json").read_bytes()).hexdigest(),
                            profile=PROFILE, pitchCm=PITCH, footRadiusCm=FOOT, maxStepCm=STEP, radiusCm=RADIUS,
                            headCm=HEAD, scope="Editor centrelines, closed doors, adaptive base, no movement simulation",
                            routes=rows, failed=failed))
    log(f"traversal: {len(rows)} routes, {sum(r['sweeps'] for r in rows.values())} sweeps, {REPORT.relative_to(ROOT)}")
    if failed:
        raise RuntimeError(f"Review blocked routes: {failed}")
    log("traversal: PASS")


def main():
    import unreal as ue
    from ue_util import MAP, log

    REPORT.unlink(missing_ok=True)
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError(f"Cannot open {MAP}")
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    run = probe(queries(ue, world), ROOT / "Content" / (MAP.removeprefix("/Game/") + ".umap"), log)

    def tick(_dt):
        if run.gi_running:
            return
        try:
            next(run)
            return
        except StopIteration:
            pass
        except Exception:
            ue.log_error("[SJX] traversal failed\n" + traceback.format_exc())
        ue.unregister_slate_post_tick_callback(handle)
        ue.EditorPythonScripting.set_keep_python_script_alive(False)

    handle = ue.register_slate_post_tick_callback(tick)
    ue.EditorPythonScripting.set_keep_python_script_alive(True)
