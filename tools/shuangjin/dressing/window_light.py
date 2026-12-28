"""Cool skylight through surveyed openings, in lot-local metres."""
from __future__ import annotations

import math

from tools.shuangjin.common import frame
from tools.shuangjin.dressing import lampfit, shells


def _outside(room, opening, rooms):
    # A transom between two rooms is recorded as a window on both sides.
    # Look through the jamb. An intervening porch or gallery still admits sky.
    x, y = opening["at"]
    dx, dy = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}[opening["side"]]
    for other in rooms:
        if other["storey"] != room["storey"] or other["id"] == room["id"] or lampfit.outdoors(other):
            continue
        a, b, c, d = other["rect"]
        if a <= x + .35 * dx <= c and b <= y + .35 * dy <= d:
            return False
    return True


def _beam(room, opening, goal, stride):
    """Fit the whole cone between the walls. A short, steep pool suits a narrow bay or an upstairs room."""
    x0, y0, x1, y1 = room["rect"]
    x, y = opening["at"]
    side = opening["side"]
    # Start just inside the clear face of the wall, between sill and lintel.
    if side in "NS":
        y = y0 + .16 if side == "N" else y1 - .16
    else:
        x = x0 + .16 if side == "W" else x1 - .16
    if not (x0 < x < x1 and y0 < y < y1):
        return None
    h = (opening["sill"] + min(room["ceiling"], opening["head"])) / 2
    if h <= opening["sill"] or h < .5:
        return None
    # Aim towards the stair or the way through the room. Keep some inward
    # incidence even when the exit and window share the same wall.
    tx, ty = goal
    depth = {"N": y1 - y, "S": y - y0, "E": x - x0, "W": x1 - x}[side]
    run = min(.55 * depth, stride)
    if side in "NS":
        dx, dy = max(-.6 * run, min(.6 * run, tx - x)), run if side == "N" else -run
    else:
        dx, dy = (run if side == "W" else -run), max(-.6 * run, min(.6 * run, ty - y))
    distance = math.hypot(dx, dy, h)
    # The thinnest surveyed floor/ceiling separation is 36 cm. The falloff
    # may go into the boards but must end before the room beneath them.
    radius = math.floor(100 * (h + .34 if room["storey"] else min(1.42 * distance, h + .42 * depth)))
    reach = radius / 100
    if distance >= reach:
        return None
    pitch = math.degrees(math.atan2(-h, math.hypot(dx, dy)))
    angle = min(36.0, -pitch)
    # At the attenuation sphere, the directions crossing a wall form a cap
    # centred on its normal. Stop at that cap, allowing for cm rounding.
    for clearance, dot in ((x - x0, -dx), (x1 - x, dx), (y - y0, -dy), (y1 - y, dy)):
        if clearance < reach:
            margin = math.acos(dot / distance) - math.acos((clearance - .01) / reach)
            angle = min(angle, math.degrees(margin))
    angle = math.floor(angle)
    if angle < 9:
        return None
    # Invert the spot's solid angle and the assembler's .24 lumen scale.
    # Keep a small cone from becoming a white pin on pale boards.
    solid_angle = math.tau * (1 - math.cos(math.radians(angle)))
    falloff = (1 - (distance / reach) ** 4) ** 2
    lux = .09 if opening.get("paper") else .15
    lumens = lux * solid_angle * distance ** 3 / (.24 * h * falloff)
    if lumens > 25:
        return None
    yaw = math.degrees(math.atan2(dy, dx))
    score = angle + 6 * run - 2 * math.hypot(tx - x - dx, ty - y - dy)
    return score, (x, y, h), yaw, pitch, angle, radius, round(lumens, 2)


def choose(lot, room):
    """Return one inward-facing sky spot, or None for open air and windowless rooms."""
    if lot["family"] == "shed" or room.get("openAir") or lampfit.outdoors(room):
        return None
    rooms = shells.published()[lot["id"]]["rooms"]
    x0, y0, x1, y1 = room["rect"]
    centre = ((x0 + x1) / 2, (y0 + y1) / 2)
    route = next((o["at"] for kind in ("stair", "door", "open") for o in room["openings"] if o["kind"] == kind), centre)
    goal = [(a + b) / 2 for a, b in zip(centre, route)]
    candidates = []
    for opening in room["openings"]:
        if opening["kind"] not in ("window", "counter") or not _outside(room, opening, rooms):
            continue
        # Pull the patch back towards the sill where the opposite wall cuts off a longer throw.
        for stride in ((.7,) if room["storey"] else (2.0, 1.4, .95, .65, .4)):
            beam = _beam(room, opening, goal, stride)
            if beam:
                priority = (opening["kind"] == "window", not opening.get("paper"), beam[0])
                candidates.append((priority, beam))
    if not candidates:
        return None
    _, (x, y, h), yaw, pitch, angle, radius, lumens = max(candidates, key=lambda item: item[0])[1]
    pos = frame.ue(*frame.lot_to_plan(lot, x, y), lot["floor"] + room["floor"] + h)
    return {"at": [round(v, 1) for v in pos], "owner": lot["id"], "kind": "Window", "shadow": False,
            "kelvin": 9000, "sourceRadius": 14, "lumens": lumens, "radius": radius,
            "cone": [round((lot["yaw"] + yaw + 180) % 360 - 180, 2), round(pitch, 2), angle]}


def _reach(normal_dot, angle, clearance):
    """Maximum radius before any ray in the cone crosses a plane."""
    edge = max(0., math.acos(normal_dot) - angle)
    return (clearance - .01) / math.cos(edge) if edge < math.pi / 2 else math.inf


def reflected(lot, room, direct):
    """Diffuse return from the window reveal, bounded by the walls and adjoining floors."""
    e, s, _ = frame.plan(*direct["at"])
    x, y = lampfit.local(lot, e, s)
    x0, y0, x1, y1 = room["rect"]
    dx, dy = (x0 + x1) / 2 - x, (y0 + y1) / 2 - y
    run = math.hypot(dx, dy)
    if run < 1.1:
        return None
    # Keep the return on the aperture side. There is no specular image
    # of a second source. A low, broad patch describes the walking surface.
    t = min(.50, 2.4 / run)
    x, y = x + dx * t, y + dy * t
    # Aim along the reveal rather than grazing the short wall in a corner bay.
    h = min(2.25 if room["storey"] else 1.55, room["ceiling"] * .7)
    pitch, outer = -40, 57
    angle = math.radians(outer)
    vertical = math.sin(math.radians(pitch))
    forward = math.cos(math.radians(pitch))
    centre = math.atan2(dy, dx)

    def clearance(yaw):
        u, v = forward * math.cos(yaw), forward * math.sin(yaw)
        limits = ((-u, x - x0), (u, x1 - x), (-v, y - y0), (v, y1 - y),
                  (-vertical, h + .34 if room["storey"] else 5.), (vertical, room["ceiling"] - h + .34))
        return min(4.8, *(_reach(dot, angle, gap) for dot, gap in limits))

    heading = max((centre + math.radians(offset) for offset in (0, 15, -15, 30, -30)), key=clearance)
    reach = clearance(heading)
    if reach < 1.5:
        return None
    pos = frame.ue(*frame.lot_to_plan(lot, x, y), lot["floor"] + room["floor"] + h)
    yaw = lot["yaw"] + math.degrees(heading)
    return dict(owner=lot["id"], room=room["id"], at=[round(v, 1) for v in pos], kind="Window",
                kelvin=8200, sourceRadius=40, shadow=False, radius=math.floor(reach * 100),
                cone=[round((yaw + 180) % 360 - 180, 2), pitch, outer], diffuse=4 if room["storey"] else 1.15)
