"""Remove the standing cast, working thresholds and cart tracks from ordinary walks.

Each door gets one guarded link. Cart crossings join opposite verges along the street normal.
"""
from __future__ import annotations

import json
import math

import numpy as np

from tools.shuangjin.common.frame import ROOT, lot_to_plan, ue
from .survey import PITCH, SIZE, doors, residents

# The long rows of wheel stones in infra/streets.py end at ±100 cm. On the north bridge
# infra/bridges.py lays the wheel runs at ±78 cm with a 19 cm half width and 2 cm wear.
WHEEL_CM = 100
RADIUS_CM = 30
VERGE_CM = WHEEL_CM + RADIUS_CM + PITCH  # allow for rounding to the nearest sample


def cart_way(city):
    way = []
    for street in city["streets"]:
        if street["cart"]:
            points = [ue(*point) for point in street["points"]]
            if way and not np.allclose(way[-1], points[0]):
                raise ValueError(f"Gap in the cart way before {street['id']}")
            way.extend(points[1:] if way else points)
    return np.asarray(way)


def track_mask(ground, way):
    tracks = np.zeros_like(ground.open)
    for a, b in zip(way, way[1:]):
        delta = b - a
        length = np.linalg.norm(delta[:2])
        nearby = ground.window((a + b) / 2, length / 2 + VERGE_CM, abs(delta[2]) / 2 + 100)
        offset = ground.xyz[nearby] - a
        t = np.clip(offset[:, :2] @ delta[:2] / length ** 2, 0, 1)
        dist = offset - t[:, None] * delta
        keep = (np.linalg.norm(dist[:, :2], axis=1) < VERGE_CM) & (abs(dist[:, 2]) < 100)
        tracks[nearby[keep]] = True
    return tracks


def trace(ground, a, b, tolerance=25):
    line = np.linspace(ground.xyz[a], ground.xyz[b],
                       1 + math.ceil(np.linalg.norm(ground.xyz[a] - ground.xyz[b]) / (PITCH / 2)))
    x, y = np.rint(line[:, :2] / PITCH).astype(np.int32).T + SIZE // 2
    return ground.find(x + y * SIZE, line[:, 2], tolerance)


def sides(ground, door):
    center = np.array(door["at"])
    theta = math.radians(door["yaw"])
    normal = np.array([math.cos(theta), math.sin(theta)])
    tangent = np.array([-normal[1], normal[0]])
    half = door["width"] / 2
    nearby = ground.window(center, half + 90, 46)
    rel = ground.xyz[nearby, :2] - center[:2]
    outward = rel @ normal
    off = abs(rel @ tangent)
    # The passage must be reserved before meeting the closed leaf, from either side.
    guard = (abs(outward) < 48) & (off < half + RADIUS_CM)
    ground.open[nearby[guard]] = False
    return nearby, outward, off


def passage(ground, door, approach):
    nearby, outward, off = approach
    half = door["width"] / 2
    clear = ground.open[nearby] & (off < half - 32)
    if door["variant"] != "Sliding":
        # End beyond the arc of both closing leaves even on the inward side.
        clear &= (outward > 0) | (np.hypot(outward, half - off) >= half + 39)
    rank = off * 3 + abs(outward) + 2 * abs(ground.xyz[nearby, 2] - door["at"][2])

    def choices(which):
        take = np.flatnonzero(clear & which)
        return nearby[take[np.argsort(rank[take])[:12]]]

    for a in choices(outward < -48):
        for b in choices(outward > 48):
            if (trace(ground, a, b) >= 0).all():
                return a, b
    if door["variant"] != "Sliding":
        # A worktable can leave less than one grid interval beyond the swing. Try the exact
        # centre line before giving up. As with all runs, this is checked in the saved level.
        distance = math.sqrt((half + 39) ** 2 - half ** 2)
        angle = math.radians(door["yaw"])
        spot = np.array(door["at"][:2]) - distance * np.array([math.cos(angle), math.sin(angle)])
        error = np.linalg.norm(ground.xyz[nearby, :2] - spot, axis=1)
        i = error.argmin()
        a = nearby[i]
        if error[i] <= PITCH * .75 and ground.open[a]:
            for b in choices(outward > 48):
                if (trace(ground, a, b) >= 0).all():
                    ground.xyz[a, :2] = spot
                    return a, b
    raise ValueError(f"No clear passage at {door['id']}")


def crossings(ground, city, tracks):
    for street in city["streets"]:
        if not street["cart"]:
            continue
        count = 0
        points = np.array([ue(*p) for p in street["points"]])
        for a, b in zip(points, points[1:]):
            direction = b - a
            length = np.linalg.norm(direction[:2])
            side = np.array([-direction[1], direction[0], 0.0]) / length
            n = math.ceil(length / 850)
            for i in range(n):
                middle = a + direction * ((i + .5) / n)
                ends = []
                for sign in (-1, 1):
                    goal = middle + side * sign * (VERGE_CM + 35)
                    candidates = ground.around(goal, 38, 38)
                    candidates = candidates[ground.open[candidates]]
                    if len(candidates):
                        distance = np.linalg.norm(ground.xyz[candidates] - goal, axis=1)
                        ends.append(candidates[distance.argmin()])
                if len(ends) != 2:
                    continue
                way = trace(ground, *ends)
                if (way < 0).any() or not (ground.open[way] | tracks[way]).all():
                    continue
                walk = ground.xyz[ends[1], :2] - ground.xyz[ends[0], :2]
                if abs(walk @ direction[:2]) > .08 * np.linalg.norm(walk) * length:
                    continue
                count += 1
                yield tuple(ends), f"{street['id']}/cross{count}"
        if not count:
            raise ValueError(f"No crossing for {street['id']}")

    # The first tread of the boat stair is right at the elbow between ST-01a and ST-01b.
    # Cross along the bisector of the two verges, clearing both tracks before turning.
    head = next(st for st in city["streets"] if st["id"] == "ST-47")["points"][0]
    start, end = np.array(ue(*head)) + ((-160, 60, -95), (180, -70, 0))
    a, b = (ground.around(at, 6, 20).item() for at in (start, end))
    run = trace(ground, a, b, 80)
    if not (ground.open[a] and ground.open[b]) or (run < 0).any() or not (ground.open[run] | tracks[run]).all():
        raise ValueError("No crossing to the boat stair")
    yield (a, b), "ST-47/cross1"


def prepare(ground, city):
    hero = json.loads((ROOT / "Content/Data/HeroMovement.json").read_text(encoding="utf-8"))
    ground.open[ground.around(hero["startFeetCm"], hero["capsuleRadiusCm"] + RADIUS_CM + PITCH)] = False
    for resident in residents():
        ground.open[ground.around(resident["feetCm"], 2 * RADIUS_CM + PITCH)] = False
    tracks = track_mask(ground, cart_way(city))
    ground.open[tracks] = False
    approaches = [(door, sides(ground, door)) for door in doors()]
    links = {}
    for door, approach in approaches:
        pair = passage(ground, door, approach)
        links[pair] = door["id"]
    for pair, name in crossings(ground, city, tracks):
        links[pair] = name
    # The stair approach behind the desk has 65 cm between the desk and the back wall.
    # Resolve the centre in the lot frame. A 10 cm axis-aligned grid misses this slanted aisle.
    lot = next(lot for lot in city["lots"] if lot["id"] == "D3-04")
    aisle = []
    for x in (-1.35, .95):
        at = ue(*lot_to_plan(lot, x, -4.445), lot["floor"])
        rows = ground.around(at, PITCH, 5)
        a = rows[np.linalg.norm(ground.xyz[rows] - at, axis=1).argmin()]
        ground.xyz[a, :2] = at[:2]
        aisle.append(a)
    links[tuple(aisle)] = None
    return links
